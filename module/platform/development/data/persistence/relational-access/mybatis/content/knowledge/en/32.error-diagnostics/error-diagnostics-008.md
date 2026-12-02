# TooManyResultsException khi truy vấn kỳ vọng một bản ghi

Trong MyBatis, một phương thức mapper trả về một đối tượng thường thể hiện hợp đồng: truy vấn được phép tạo ra tối đa một kết quả. Khi truy vấn thực tế tạo ra nhiều kết quả, MyBatis có thể ném lỗi:

```text
org.apache.ibatis.exceptions.TooManyResultsException:
Expected one result (or null) to be returned by selectOne(), but found: 2
```

Lỗi này không có nghĩa database không thực thi được SQL. Database có thể đã trả dữ liệu hoàn toàn hợp lệ theo câu lệnh được gửi. Vấn đề nằm ở sự không khớp giữa **số kết quả truy vấn tạo ra** và **số kết quả mà mã gọi chấp nhận**.

Bài học thuộc chương **Chẩn đoán lỗi** của **MYBATIS**, tập trung vào cách xác định hợp đồng truy vấn, kiểm tra điều kiện SQL, dữ liệu, join và `resultMap`. Mục tiêu là sửa đúng nguyên nhân, giữ việc ánh xạ SQL về đối tượng Java nhất quán, đồng thời tránh che giấu dữ liệu không duy nhất bằng một giới hạn dòng tùy tiện.

## 1. selectOne thực sự yêu cầu điều gì?

Về mặt hành vi, `SqlSession.selectOne` xử lý kết quả theo quy tắc:

| Số kết quả sau ánh xạ | Hành vi |
|---|---|
| 0 | Trả về `null` |
| 1 | Trả về đối tượng đó |
| Từ 2 trở lên | Ném `TooManyResultsException` |

Có thể hình dung bằng mã giả:

```java
List<User> results = selectList(statementId, parameter);

if (results.size() == 1) {
    return results.get(0);
}
if (results.size() > 1) {
    throw new TooManyResultsException(...);
}
return null;
```

Đây là mô hình giải thích hành vi, không phải mã để sao chép vào service. Nó cho thấy `selectOne` không mặc nhiên lấy dòng đầu tiên và bỏ các dòng còn lại.

Mapper sau thường sử dụng đường thực thi một kết quả:

```java
User findByEmail(@Param("email") String email);
```

Nếu SQL trả hai đối tượng `User`, việc kiểu trả về là `User` không giúp MyBatis tự chọn một đối tượng.

`Optional<User>` cũng không chuyển truy vấn thành lấy phần tử đầu tiên. Nó biểu diễn khả năng không có kết quả ở phía API Java; trường hợp có nhiều kết quả vẫn vi phạm hợp đồng một kết quả.

### “Một bản ghi” cần hiểu ở tầng ánh xạ

Với ánh xạ phẳng bằng `resultType`, mỗi dòng SQL thường tạo một đối tượng kết quả. Khi đó hai dòng thường tương ứng hai kết quả.

Với `resultMap` có nested result mapping cho quan hệ một nhiều, nhiều dòng join có thể được gom thành một đối tượng gốc cùng collection con. Vì vậy, số trong thông báo lỗi là số kết quả cấp cao nhất mà `selectOne` nhận được, không phải luôn là số dòng vật lý của JDBC result set.

Phân biệt này đặc biệt quan trọng khi một người dùng có nhiều vai trò hoặc một đơn hàng có nhiều dòng hàng.

## 2. Tái hiện lỗi từ một truy vấn theo email

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findByEmail(@Param("email") String email);
}
```

XML:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findByEmail" resultType="example.domain.User">
        SELECT id,
               tenant_id AS tenantId,
               normalized_email AS normalizedEmail
        FROM app_user
        WHERE normalized_email = #{email}
    </select>
</mapper>
```

Dữ liệu:

| id | tenant_id | normalized_email |
|---:|---:|---|
| 101 | 7 | learner@example.test |
| 202 | 8 | learner@example.test |

Lời gọi:

```java
User user = mapper.findByEmail("learner@example.test");
```

SQL tìm được hai người dùng ở hai tenant khác nhau. Nếu quy tắc nghiệp vụ là email chỉ duy nhất **trong từng tenant**, truy vấn thiếu một phần của khóa nghiệp vụ.

Mapper sửa lại:

```java
User findActiveByEmail(
        @Param("tenantId") long tenantId,
        @Param("email") String normalizedEmail);
```

XML tương ứng:

```xml
<select id="findActiveByEmail" resultType="example.domain.User">
    SELECT id,
           tenant_id AS tenantId,
           normalized_email AS normalizedEmail
    FROM app_user
    WHERE tenant_id = #{tenantId}
      AND normalized_email = #{email}
      AND deleted_at IS NULL
</select>
```

Việc bổ sung tenant và trạng thái xóa chỉ đúng nếu đó là phạm vi duy nhất mà nghiệp vụ quy định. Nếu vẫn có hai tài khoản chưa xóa dùng cùng email trong cùng tenant, cần xử lý dữ liệu và ràng buộc, không tiếp tục thêm điều kiện tùy ý chỉ để truy vấn còn một dòng.

## 3. Bắt đầu bằng hợp đồng số lượng kết quả

Trước khi sửa SQL, cần xác định yêu cầu của phương thức:

| Hợp đồng nghiệp vụ | Hình dạng API phù hợp | Việc cần bảo đảm |
|---|---|---|
| Có tối đa một thực thể theo khóa | `User` hoặc `Optional<User>` | Khóa và điều kiện truy vấn phải xác định duy nhất |
| Bắt buộc có đúng một thực thể | Một đối tượng và xử lý rõ trường hợp không tồn tại | MyBatis cho phép 0 kết quả, nên tầng ứng dụng phải bổ sung quy tắc bắt buộc |
| Có nhiều thực thể phù hợp | `List<User>` hoặc API nhiều kết quả thích hợp | Mã gọi xử lý toàn bộ tập kết quả |
| Cần một thực thể được ưu tiên | Một đối tượng | SQL phải định nghĩa thứ tự chọn và giới hạn một cách có chủ đích |
| Chỉ cần biết có tồn tại hay không | Giá trị boolean hoặc số lượng theo SQL phù hợp | Không tải một danh sách thực thể chỉ để kiểm tra tồn tại |

Không đổi từ `User` sang `List<User>` chỉ để làm exception biến mất nếu nghiệp vụ vẫn yêu cầu duy nhất. Ngược lại, không ép một tìm kiếm tự nhiên có nhiều kết quả vào API một đối tượng.

Một `Map<String, Object>` biểu diễn các cột của một dòng cũng không tự biến phương thức thành API nhiều dòng. Trong mapper, cơ chế trả map được đánh chỉ mục bằng `@MapKey` là một trường hợp khác, cần được thiết kế theo hợp đồng nhiều kết quả riêng.

## 4. Nhóm nguyên nhân thứ nhất: thiếu hoặc sai điều kiện lọc

### 4.1 Thiếu thành phần của khóa nghiệp vụ

Các trường hợp thường gặp:

- Tìm theo `username` nhưng quy tắc duy nhất là `(tenant_id, username)`.
- Tìm theo mã sản phẩm nhưng cần thêm mã cửa hàng.
- Tìm theo số phiên bản nhưng cần thêm ID thực thể.
- Tìm theo email nhưng chưa thống nhất chính sách chuẩn hóa và so sánh.

Cần so sánh câu SQL với định nghĩa khóa nghiệp vụ, không chỉ với tên phương thức. Một tên như `findUniqueUser` không tạo ra tính duy nhất cho dữ liệu.

### 4.2 Điều kiện SQL động bị bỏ đi

Ví dụ nguy hiểm đối với API kỳ vọng một tài khoản:

```xml
<select id="findActiveByEmail" resultType="example.domain.User">
    SELECT id, normalized_email AS normalizedEmail
    FROM app_user
    <where>
        tenant_id = #{tenantId}
        <if test="email != null and email != ''">
            AND normalized_email = #{email}
        </if>
        AND deleted_at IS NULL
    </where>
</select>
```

Khi `email` rỗng, SQL trở thành tìm mọi tài khoản đang hoạt động trong tenant. Nếu mapper trả một `User`, lỗi nhiều kết quả là hệ quả tự nhiên.

Nếu email là điều kiện bắt buộc của phép tra cứu, nên kiểm tra đầu vào trước khi gọi mapper và để điều kiện luôn hiện diện:

```java
if (normalizedEmail == null || normalizedEmail.isBlank()) {
    throw new IllegalArgumentException("Email is required");
}

return mapper.findActiveByEmail(tenantId, normalizedEmail);
```

```xml
WHERE tenant_id = #{tenantId}
  AND normalized_email = #{email}
  AND deleted_at IS NULL
```

Nếu cần một màn hình tìm kiếm với các bộ lọc tùy chọn, tạo API tìm kiếm nhiều kết quả riêng. Một statement vừa dùng để tra cứu duy nhất, vừa dùng để tìm kiếm mở rộng thường dễ tạo ra sự mơ hồ về hợp đồng.

### 4.3 Thiếu dấu ngoặc khi kết hợp AND và OR

SQL sau có thể mở rộng phạm vi ngoài dự kiến:

```sql
WHERE tenant_id = ?
  AND username = ?
   OR normalized_email = ?
```

Do thứ tự ưu tiên của toán tử, điều kiện email không bị giới hạn bởi `tenant_id` như người viết có thể mong muốn.

Nếu ý định là tìm trong cùng tenant:

```sql
WHERE tenant_id = ?
  AND (username = ? OR normalized_email = ?)
```

Tuy vậy, ngay cả câu đã thêm ngoặc vẫn có thể tìm hai người: một người khớp username và người khác khớp email. Cần xác định cách xử lý tình huống này trong nghiệp vụ thay vì mặc định rằng `OR` vẫn duy trì tính duy nhất.

## 5. Nhóm nguyên nhân thứ hai: dữ liệu không còn duy nhất

Có những truy vấn đã có đầy đủ điều kiện nhưng dữ liệu vi phạm quy tắc nghiệp vụ.

Ví dụ kiểm tra các email chưa xóa bị trùng trong một tenant:

```sql
SELECT tenant_id,
       normalized_email,
       COUNT(*) AS duplicate_count
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id, normalized_email
HAVING COUNT(*) > 1;
```

Truy vấn này phục vụ chẩn đoán dữ liệu. Nó không quyết định bản ghi nào nên giữ lại. Việc hợp nhất hoặc loại bỏ bản ghi cần xét các quan hệ tham chiếu, lịch sử nghiệp vụ và quy tắc sở hữu dữ liệu.

### Tại sao kiểm tra trước khi insert vẫn có thể bị trùng?

Một quy trình có dạng:

```text
Request A: chưa có email này
Request B: chưa có email này
Request A: insert
Request B: insert
```

Nếu database không có ràng buộc phù hợp, cả hai request có thể tạo dữ liệu thành công. Kiểm tra ở service giúp thông báo sớm nhưng không thay thế ràng buộc duy nhất khi có cạnh tranh đồng thời.

Sau khi xử lý dữ liệu hiện có, bổ sung ràng buộc đúng với phạm vi nghiệp vụ. Ví dụ, nếu email phải duy nhất trong tenant cho toàn bộ lịch sử, có thể thiết kế unique constraint trên `(tenant_id, normalized_email)`.

Nếu email chỉ cần duy nhất đối với các tài khoản chưa xóa, PostgreSQL hỗ trợ partial unique index như sau:

```sql
-- Ví dụ dành cho PostgreSQL.
-- tenant_id và normalized_email được thiết kế NOT NULL.
CREATE UNIQUE INDEX uq_app_user_active_email
    ON app_user (tenant_id, normalized_email)
    WHERE deleted_at IS NULL;
```

Cú pháp và khả năng biểu diễn điều kiện duy nhất phụ thuộc hệ quản trị. Không chép nguyên partial index này sang mọi database.

Cũng cần định nghĩa rõ cách chuẩn hóa email và cách database so sánh chuỗi. Một unique constraint trên giá trị gốc có thể không tương ứng với phép tra cứu dùng hàm chuẩn hóa hoặc collation khác. Tính duy nhất ở database phải khớp với ý nghĩa mà mapper đang sử dụng.

## 6. Nhóm nguyên nhân thứ ba: join làm nhân dòng

Một tài khoản có nhiều vai trò. Câu SQL sau có thể trả nhiều dòng dù `u.id` là khóa chính:

```sql
SELECT u.id,
       u.display_name,
       r.name AS role_name
FROM app_user u
JOIN app_user_role ur ON ur.user_id = u.id
JOIN app_role r ON r.id = ur.role_id
WHERE u.id = ?;
```

Dữ liệu trả về:

| id | display_name | role_name |
|---:|---|---|
| 101 | Linh | READER |
| 101 | Linh | EDITOR |

Khóa chính của bảng `app_user` chỉ bảo đảm một dòng người dùng trong bảng đó. Nó không bảo đảm kết quả join chỉ có một dòng.

### 6.1 Nếu chỉ cần người dùng và một điều kiện tồn tại

Giả sử mục tiêu là lấy người dùng nếu họ có ít nhất một vai trò đang hoạt động. Thay vì join để đưa mỗi vai trò thành một dòng kết quả, có thể dùng `EXISTS`:

```xml
<select id="findUserWithActiveRole" resultType="example.domain.User">
    SELECT u.id,
           u.display_name AS displayName
    FROM app_user u
    WHERE u.id = #{userId}
      AND EXISTS (
          SELECT 1
          FROM app_user_role ur
          JOIN app_role r ON r.id = ur.role_id
          WHERE ur.user_id = u.id
            AND r.active = TRUE
      )
</select>
```

Ví dụ giả định database dùng kiểu boolean phù hợp với `TRUE`. Điều kiện tồn tại không đưa các dòng vai trò vào tập kết quả cấp ngoài. Với `u.id` duy nhất, truy vấn ngoài trả tối đa một dòng người dùng.

`DISTINCT` cũng có thể loại các dòng hoàn toàn trùng nhau trong phép chiếu phù hợp, nhưng phải hiểu dữ liệu đang chọn. Nếu vẫn chọn `role_name`, hai dòng ở ví dụ không giống nhau và không bị gộp bởi `DISTINCT`.

### 6.2 Nếu cần người dùng cùng danh sách vai trò

Lúc này nhiều dòng SQL là cần thiết để mô tả một đối tượng gốc có nhiều đối tượng con. Sử dụng `resultMap` tương ứng:

```xml
<resultMap id="userWithRolesMap" type="example.domain.User">
    <id property="id" column="user_id"/>
    <result property="displayName" column="display_name"/>

    <collection property="roles"
                ofType="example.domain.Role"
                notNullColumn="role_id">
        <id property="id" column="role_id"/>
        <result property="name" column="role_name"/>
    </collection>
</resultMap>

<select id="findWithRoles" resultMap="userWithRolesMap">
    SELECT u.id AS user_id,
           u.display_name,
           r.id AS role_id,
           r.name AS role_name
    FROM app_user u
    LEFT JOIN app_user_role ur ON ur.user_id = u.id
    LEFT JOIN app_role r ON r.id = ur.role_id
    WHERE u.id = #{userId}
</select>
```

Ví dụ giả định `User` có thuộc tính `id`, `displayName`, `roles` và `Role` có `id`, `name`, cùng cơ chế khởi tạo và truy cập thuộc tính tương thích với cấu hình MyBatis.

`user_id` nhận diện đối tượng gốc; `role_id` nhận diện phần tử con. Các dòng cùng người dùng có thể được gom vào một `User` với nhiều vai trò.

Không đưa `role_id` vào nhóm `<id>` của đối tượng `User` để phân biệt từng dòng join. Nếu khóa nhận diện đối tượng gốc thay đổi theo vai trò, MyBatis có thể tạo nhiều đối tượng gốc và `selectOne` vẫn thất bại.

Ngược lại, không tùy tiện làm khóa ánh xạ giống nhau để ép các thực thể khác nhau thành một đối tượng. `resultMap` phải mô tả đúng danh tính dữ liệu, không phải công cụ che giấu dữ liệu trùng.

## 7. Nhóm nguyên nhân thứ tư: scalar query vẫn trả nhiều dòng

Một kiểu trả về số không tự bảo đảm SQL chỉ có một dòng.

Ví dụ mapper kỳ vọng một số:

```java
long countActiveUsers();
```

SQL sau lại trả một dòng cho mỗi tenant:

```sql
SELECT COUNT(*)
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id;
```

Nếu có nhiều tenant, MyBatis nhận nhiều kết quả số và có thể ném `TooManyResultsException`.

Nếu muốn tổng số người dùng, bỏ `GROUP BY` khi điều đó đúng với yêu cầu:

```sql
SELECT COUNT(*)
FROM app_user
WHERE deleted_at IS NULL;
```

Nếu muốn thống kê theo tenant, mapper phải trả danh sách các đối tượng chứa `tenantId` và `userCount`:

```sql
SELECT tenant_id AS tenantId,
       COUNT(*) AS userCount
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id;
```

Các câu `UNION ALL` hoặc subquery được tổ chức không đúng cũng có thể làm một truy vấn tưởng như trả scalar thực tế trả nhiều dòng. Luôn chạy và quan sát hình dạng kết quả SQL, không chỉ nhìn kiểu Java.

## 8. Khi nào được phép giới hạn một dòng?

Nếu hợp đồng là “tìm đúng thực thể theo khóa duy nhất”, thêm `LIMIT 1` chỉ làm mất dấu hiệu dữ liệu trùng hoặc điều kiện thiếu. Nó có thể trả một tài khoản bất kỳ mà mã gọi vẫn hiểu là tài khoản duy nhất.

Nếu hợp đồng thực sự là “lấy sự kiện mới nhất”, giới hạn một dòng là một phần của yêu cầu. Khi đó phải định nghĩa thứ tự chọn rõ ràng.

Ví dụ PostgreSQL hoặc MySQL:

```sql
SELECT id, user_id, created_at, event_type
FROM user_event
WHERE user_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 1;
```

`id DESC` xử lý trường hợp nhiều sự kiện có cùng thời điểm tạo. Nếu `id` là khóa duy nhất, tổ hợp thứ tự này xác định được một dòng ưu tiên trong trạng thái dữ liệu hiện tại.

Tên mapper nên thể hiện ý định:

```java
UserEvent findLatestEvent(@Param("userId") long userId);
```

Cú pháp giới hạn phụ thuộc database, chẳng hạn `TOP` hoặc `FETCH FIRST` ở các hệ khác. Điều cần giữ nhất quán là hợp đồng chọn một phần tử theo thứ tự, không phải giả định tập dữ liệu vốn duy nhất.

Nếu cần lấy mới nhất theo từng người dùng, kết quả vẫn có thể gồm nhiều người dùng. Đó là bài toán “một dòng cho mỗi nhóm”, không phải một dòng cho toàn bộ truy vấn.

## 9. Quy trình chẩn đoán từ exception đến nguyên nhân

### Bước 1: Xác định đường gọi một kết quả

Tìm statement ID và phương thức mapper gây lỗi. Kiểm tra kiểu trả về là đối tượng đơn, `Optional`, scalar hay lời gọi trực tiếp `SqlSession.selectOne`.

Trong Spring Boot, exception có thể được bọc bởi tầng tích hợp MyBatis Spring. Tìm `TooManyResultsException` trong chuỗi nguyên nhân, thay vì chỉ đọc tên exception ngoài cùng.

### Bước 2: Lấy đúng SQL và đúng tham số của lần lỗi

Đối chiếu SQL sau khi áp dụng điều kiện động, tham số đã bind, tenant, schema và datasource thực tế. Cùng một mapper có thể tạo SQL khác nhau khi bộ lọc rỗng hoặc khi một nhánh `choose` được chọn.

Khi kiểm tra thủ công, dùng cùng phạm vi dữ liệu và điều kiện giao dịch có liên quan. Một câu truy vấn chạy trên database khác, tenant khác hoặc sau khi dữ liệu đã thay đổi không chứng minh lần gọi trước chỉ có một kết quả.

Chỉ thu thập những tham số cần thiết cho chẩn đoán theo cách ghi log của ứng dụng; tránh biến việc điều tra một lỗi số lượng kết quả thành việc ghi toàn bộ dữ liệu cá nhân.

### Bước 3: So sánh dòng SQL với đối tượng được ánh xạ

Nếu SQL phẳng trả hai dòng có hai ID thực thể khác nhau, kiểm tra điều kiện lọc và tính duy nhất.

Nếu SQL join trả nhiều dòng cùng ID gốc, xác định liệu chúng có phải các phần tử con hợp lệ và `resultMap` có mô tả đúng cấu trúc đó hay không.

Nếu SQL trả nhiều scalar, kiểm tra `GROUP BY`, `UNION` và các nhánh tổng hợp.

### Bước 4: Chọn cách sửa theo hợp đồng

```mermaid
flowchart TD
    A[Truy vấn tạo nhiều kết quả] --> B{Nghiệp vụ cho phép nhiều?}
    B -->|Có| C[Thiết kế API nhiều kết quả]
    B -->|Không| D{Cần chọn theo thứ tự ưu tiên?}
    D -->|Có| E[ORDER BY xác định và giới hạn phù hợp]
    D -->|Không| F[Kiểm tra khóa, điều kiện và dữ liệu duy nhất]
    F --> G{Nhiều dòng do quan hệ một nhiều?}
    G -->|Có| H[Sửa SQL hoặc resultMap theo cấu trúc mong muốn]
    G -->|Không| I[Sửa dữ liệu và ràng buộc nghiệp vụ]
```

### Bước 5: Kiểm thử trường hợp 0, 1 và nhiều kết quả

Không chỉ kiểm tra dữ liệu “đẹp” có đúng một bản ghi. Các trường hợp biên giúp xác nhận hợp đồng:

- Không tìm thấy: trả `null`, `Optional.empty()` hoặc lỗi nghiệp vụ theo thiết kế.
- Có đúng một thực thể phù hợp: trả đúng thực thể trong đúng tenant.
- Có nhiều thực thể khi đáng lẽ phải duy nhất: phát hiện lỗi hoặc bị ràng buộc database ngăn từ bước ghi.
- Có nhiều dòng con hợp lệ: vẫn tạo đúng một đối tượng gốc và đủ phần tử collection.

## 10. Ví dụ kiểm thử hồi quy bằng mapper thật

Ví dụ dưới đây dùng MyBatis Spring Boot Test, JUnit 5 và H2 trong database kiểm thử riêng. Mapper chỉ trả ID để tập trung vào số lượng kết quả, không phụ thuộc lớp domain.

```java
package example.persistence;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface UserLookupMapper {

    @Select("SELECT id FROM app_user "
            + "WHERE tenant_id = #{tenantId} "
            + "AND normalized_email = #{email} "
            + "AND deleted_at IS NULL")
    Long findActiveIdByEmail(
            @Param("tenantId") long tenantId,
            @Param("email") String normalizedEmail);
}
```

Kiểm thử tạo dữ liệu có chủ đích bao gồm trường hợp trùng trong cùng tenant:

```java
package example.persistence;

import org.apache.ibatis.exceptions.TooManyResultsException;
import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@MybatisTest
@Sql(statements = {
        "CREATE TABLE app_user ("
                + "id BIGINT PRIMARY KEY, "
                + "tenant_id BIGINT NOT NULL, "
                + "normalized_email VARCHAR(320) NOT NULL, "
                + "deleted_at TIMESTAMP)",
        "INSERT INTO app_user VALUES "
                + "(1, 7, 'shared@example.test', NULL)",
        "INSERT INTO app_user VALUES "
                + "(2, 7, 'shared@example.test', NULL)",
        "INSERT INTO app_user VALUES "
                + "(3, 8, 'shared@example.test', NULL)",
        "INSERT INTO app_user VALUES "
                + "(4, 7, 'unique@example.test', NULL)"
})
class UserLookupMapperTest {

    @Autowired
    private UserLookupMapper mapper;

    @Test
    void distinguishesZeroOneAndMultipleResults() {
        assertEquals(
                Long.valueOf(4L),
                mapper.findActiveIdByEmail(7L, "unique@example.test"));

        assertEquals(
                Long.valueOf(3L),
                mapper.findActiveIdByEmail(8L, "shared@example.test"));

        assertNull(
                mapper.findActiveIdByEmail(7L, "missing@example.test"));

        RuntimeException failure = assertThrows(
                RuntimeException.class,
                () -> mapper.findActiveIdByEmail(
                        7L, "shared@example.test"));

        assertTrue(hasCause(failure, TooManyResultsException.class));
    }

    private static boolean hasCause(
            Throwable failure,
            Class<? extends Throwable> expectedType) {
        for (Throwable current = failure;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Ví dụ giả định database kiểm thử sạch và mapper nằm trong vùng quét của cấu hình ứng dụng. Nếu dự án đã dùng migration để tạo schema, chuẩn bị fixture theo cơ chế đó thay vì tạo lại bảng cùng tên.

Việc duyệt chuỗi nguyên nhân giúp kiểm tra được `TooManyResultsException` dù tầng Spring đã bọc exception. Chỉ kiểm tra một `RuntimeException` bất kỳ là chưa đủ: một lỗi cú pháp SQL cũng có thể làm kiểm thử đó vượt qua nếu không kiểm tra nguyên nhân.

Fixture cố tình không có unique constraint để minh họa chẩn đoán dữ liệu cũ. Khi schema chính thức đã có ràng buộc duy nhất, nên kiểm thử thêm rằng thao tác ghi trùng bị database từ chối. Không gỡ ràng buộc trong schema sản phẩm để giữ một kiểm thử tái hiện exception này.

Mock một mapper rồi cấu hình nó trả về một `User` sẽ không kiểm tra được hành vi `selectOne`, SQL hay `resultMap`. Với lỗi này, cần ít nhất một kiểm thử đi qua mapper và MyBatis thật.

## 11. Những cách xử lý dễ che giấu lỗi

| Cách xử lý | Vấn đề bị che giấu | Cách sửa theo nguyên nhân |
|---|---|---|
| Thêm `LIMIT 1` vào truy vấn theo khóa | Dữ liệu trùng hoặc điều kiện thiếu | Sửa khóa, điều kiện và ràng buộc |
| Đổi mapper thành `List` rồi lấy phần tử đầu | Hợp đồng duy nhất không còn được kiểm tra | Chỉ trả danh sách nếu nghiệp vụ cho phép nhiều |
| Bắt exception rồi trả `null` | Nhầm dữ liệu không nhất quán với không tìm thấy | Giữ lỗi và xử lý nguyên nhân dữ liệu hoặc SQL |
| Thêm `DISTINCT` bất kỳ | Có thể làm mất dấu hiệu join sai; có thể không giảm dòng | Xác định phép chiếu và quan hệ trước khi sửa SQL |
| Xóa cache như cách sửa chính | Không thay đổi hợp đồng hoặc tính duy nhất | Kiểm tra SQL, dữ liệu và ánh xạ ở đúng phạm vi |
| Sửa `<id>` để mọi dòng cùng khóa | Gộp nhầm các thực thể khác nhau | Ánh xạ đúng danh tính thực thể gốc và con |
| Tăng timeout hoặc đổi connection pool | Không liên quan đến số kết quả được ánh xạ | Theo dõi nguyên nhân `TooManyResultsException` |

`selectOne` không phải một ràng buộc duy nhất ở database, cũng không phải một phép tối ưu chỉ tải một dòng. Nếu SQL sai điều kiện và trả tập dữ liệu lớn, lỗi chỉ xuất hiện sau quá trình tạo danh sách kết quả ở đường thực thi tương ứng. Sửa điều kiện càng sớm càng giúp cả tính đúng đắn lẫn chi phí truy vấn.

Khi gặp `TooManyResultsException`, hãy xác định rõ **vì sao lời gọi được phép kỳ vọng một kết quả**. Nếu câu trả lời là một khóa nghiệp vụ, kiểm tra khóa đó trong SQL và schema. Nếu câu trả lời là cần chọn bản ghi ưu tiên, thể hiện quy tắc trong SQL. Nếu nhiều dòng chỉ biểu diễn các phần tử con của cùng một thực thể, thiết kế `resultMap` để ánh xạ đúng cấu trúc đó.