# Xây dựng mệnh đề IN với tham số được ràng buộc

Trong MYBATIS, ứng dụng chủ động viết SQL và ánh xạ tham số, kết quả về Java. Khi cần lấy dữ liệu theo một tập id, trạng thái hoặc mã nghiệp vụ, mệnh đề `IN` giúp biểu đạt điều kiện thành viên. Tuy nhiên, một collection Java không tự biến thành danh sách các giá trị SQL chỉ bằng một placeholder.

Bài học thuộc chương **SQL động**, tập trung vào cách dùng `<foreach>` để tạo nhiều placeholder và liên kết từng giá trị qua JDBC. Nội dung cũng làm rõ hợp đồng cho danh sách rỗng, phần tử null, thứ tự kết quả và giới hạn kích thước, giúp viết Mapper nhất quán khi dùng SqlSession, kiểm thử hoặc tích hợp Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Viết `IN` bằng `<foreach>` với `#{item}` cho từng phần tử.
- Phân biệt mở rộng cấu trúc SQL với chèn văn bản đầu vào.
- Giữ tên collection khớp với `@Param` và đối tượng tham số.
- Chọn rõ hành vi khi danh sách null hoặc rỗng.
- Giải thích tác động của phần tử null, giá trị trùng và `NOT IN`.
- Kiểm tra dữ liệu trả về, phạm vi tenant và xử lý tập tham số lớn.

## 2. Vì sao IN (#{ids}) không mở rộng một List?

Giả sử phía gọi có:

```java
List<Long> ids = List.of(10L, 20L, 30L);
```

Nếu viết:

```xml
WHERE id IN (#{ids})
```

cấu trúc SQL về mặt placeholder chỉ là:

```sql
WHERE id IN (?)
```

Đây là một vị trí giá trị JDBC, không phải ba vị trí cho ba id. MyBatis không mặc nhiên biến một `List<Long>` thành chuỗi `10, 20, 30` rồi coi đó là cấu trúc SQL.

Với cách dùng `IN` thông thường, cần:

```sql
WHERE id IN (?, ?, ?)
```

và liên kết ba giá trị riêng. Số placeholder phụ thuộc số phần tử; giá trị mỗi phần tử vẫn được truyền như dữ liệu.

Một số hệ quản trị hỗ trợ tham số mảng hoặc kiểu dữ liệu dạng bảng với cú pháp riêng. Đó là chiến lược khác, cần SQL và ánh xạ kiểu tương ứng, không phải ý nghĩa tự động của `IN (#{ids})`.

## 3. foreach tạo cấu trúc lặp, placeholder ràng buộc giá trị

Một fragment cơ bản:

```xml
p.id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Các thuộc tính:

| Thuộc tính | Vai trò |
| --- | --- |
| `collection="ids"` | Collection trong đối tượng tham số cần duyệt |
| `item="id"` | Tên biến đại diện phần tử hiện tại trong thân vòng lặp |
| `open="("` | Phần mở đầu danh sách khi có nội dung được sinh |
| `separator=","` | Dấu phân cách giữa các phần lặp |
| `close=")"` | Phần kết thúc danh sách |

MyBatis dùng biến lặp để tạo những ánh xạ tham số riêng cho từng phần tử. Người viết không cần tự đánh số placeholder thành `id1`, `id2`, `id3`.

Với `ids = [10, 20, 30]`, kết quả khái niệm:

```text
SQL:        p.id IN (?, ?, ?)
Giá trị:    10, 20, 30
```

Thân vòng lặp dùng `#{id}`, không dùng `${id}`. Phần cấu trúc do Mapper kiểm soát; phần dữ liệu được ràng buộc qua cơ chế tham số.

## 4. Ví dụ hoàn chỉnh: đọc tài khoản theo tập id

### 4.1. Schema và hợp đồng

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

Hợp đồng ví dụ:

```text
tenantId bắt buộc, đến từ ngữ cảnh ứng dụng phù hợp.
ids null là đầu vào không hợp lệ ở lớp dịch vụ.
ids rỗng nghĩa là không có tài khoản nào được chọn.
Không chấp nhận phần tử null.
Id trùng không làm một tài khoản xuất hiện thêm lần nữa.
Id không tồn tại hoặc thuộc tenant khác không được trả về.
Kết quả được sắp xếp theo id tăng dần.
```

Đây là thao tác “tìm theo tập được chọn”, khác với một bộ lọc tìm kiếm mà danh sách vắng mặt có nghĩa không giới hạn id.

### 4.2. JavaBean phần tử kết quả

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String email;
    private String displayName;
    private String status;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

### 4.3. Mapper interface

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    List<AccountView> findByIds(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );
}
```

`@Param("ids")` đặt tên collection một cách rõ ràng. `collection="ids"` trong XML phải khớp tên này.

### 4.4. Mapper XML với nhánh danh sách rỗng

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <resultMap id="accountViewMap"
               type="com.example.account.AccountView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="email" column="email" />
        <result property="displayName" column="display_name" />
        <result property="status" column="status" />
    </resultMap>

    <select id="findByIds" resultMap="accountViewMap">
        SELECT
            a.id,
            a.email,
            a.display_name,
            a.status
        FROM user_account a
        WHERE a.tenant_id = #{tenantId}
        <choose>
            <when test="ids != null and ids.size() > 0">
                AND a.id IN
                <foreach collection="ids"
                         item="id"
                         open="("
                         separator=","
                         close=")">
                    #{id}
                </foreach>
            </when>
            <otherwise>
                AND 1 = 0
            </otherwise>
        </choose>
        ORDER BY a.id
    </select>

</mapper>
```

Nhánh `AND 1 = 0` giữ hành vi “không có phần tử được chọn thì không có kết quả” nếu statement nhận danh sách rỗng hoặc null trực tiếp. Nó không thay thế việc báo null là lỗi ở lớp dịch vụ; hai lớp có mục đích riêng.

Điều kiện tenant không nằm trong nhánh tùy chọn. Việc chọn id không tự xác nhận người gọi có quyền truy cập một tenant bất kỳ; giá trị tenant và quyền truy cập cần được kiểm soát ở ứng dụng.

### 4.5. Chuẩn bị đầu vào ở lớp dịch vụ

```java
package com.example.account;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

public class AccountService {
    private final AccountMapper mapper;

    public AccountService(AccountMapper mapper) {
        this.mapper = mapper;
    }

    public List<AccountView> findSelected(
        Long tenantId,
        List<Long> ids
    ) {
        if (tenantId == null) {
            throw new IllegalArgumentException("Thiếu tenantId");
        }
        if (ids == null) {
            throw new IllegalArgumentException("Thiếu danh sách id");
        }
        if (ids.stream().anyMatch(java.util.Objects::isNull)) {
            throw new IllegalArgumentException("Danh sách có id null");
        }
        if (ids.isEmpty()) {
            return List.of();
        }

        List<Long> normalized = new ArrayList<>(new LinkedHashSet<>(ids));
        return mapper.findByIds(tenantId, normalized);
    }
}
```

Loại id trùng giúp giảm số placeholder không cần thiết. `LinkedHashSet` giữ thứ tự xuất hiện khi chuẩn hóa, nhưng không làm SQL tự trả theo thứ tự đầu vào; statement vẫn công bố `ORDER BY a.id`.

Ví dụ dùng `List.of()` và giả định phiên bản Java hỗ trợ. Có thể thay bằng cách tạo danh sách rỗng phù hợp với phiên bản của dự án.

## 5. Không ghép chuỗi dấu phẩy từ đầu vào vào SQL

Cách cần tránh:

```xml
WHERE a.id IN (${idsCsv})
```

nếu `idsCsv` là văn bản từ yêu cầu, chẳng hạn `"10,20,30"`. `${...}` đưa văn bản trực tiếp vào SQL; nó không tạo các giá trị tham số JDBC riêng.

Tương tự:

```xml
<foreach collection="ids" item="id" separator=",">
    ${id}
</foreach>
```

đã có vòng lặp nhưng vẫn chèn văn bản thay vì liên kết giá trị.

Cách đúng cho ví dụ:

```xml
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

Nếu API nhận chuỗi CSV, hãy phân tích và xác thực thành `List<Long>` ở ranh giới ứng dụng, rồi đưa collection có kiểu vào Mapper. Không dùng SQL như một bộ phân tích danh sách văn bản.

Cũng không bọc placeholder trong dấu nháy:

```xml
IN ('#{id}')
```

Với tham số chuỗi, vẫn dùng `#{value}`; JDBC chịu trách nhiệm truyền giá trị đúng kiểu. Dấu nháy thủ công quanh placeholder không phải cách tạo một giá trị ràng buộc hợp lệ.

## 6. Tên collection và kiểu phần tử

### 6.1. Collection có tên bằng @Param

```java
List<AccountView> findByIds(@Param("ids") List<Long> ids);
```

thì XML dùng `collection="ids"`, dù tên biến Java có được đổi thành `accountIds` hay không. Tên annotation mới là hợp đồng đã công bố với XML.

### 6.2. Collection trong một JavaBean

Nếu Mapper nhận một JavaBean trực tiếp:

```java
class AccountSearch {
    private List<Long> accountIds;
    // Getter/setter tương ứng
}
```

thì có thể dùng `collection="accountIds"`. Nếu JavaBean được bọc bằng `@Param("search")`, đường dẫn trở thành `search.accountIds`.

Các tên mặc định như `list`, `collection`, `array` xuất hiện trong những hình dạng tham số MyBatis tương ứng. Với Mapper cần dễ đọc hoặc nhiều tham số, đặt tên rõ bằng `@Param` tránh phụ thuộc vào việc người bảo trì phải nhớ từng quy tắc bao bọc.

### 6.3. Phần tử là đối tượng

Vòng lặp không chỉ dùng cho giá trị vô hướng:

```xml
<foreach collection="accounts"
         item="account"
         open="("
         separator=","
         close=")">
    #{account.id}
</foreach>
```

Ví dụ này giả định tham số `accounts` là collection đối tượng có thuộc tính `id` ghi nhận rõ. Cần xác nhận cả phần tử không null lẫn thuộc tính id không null theo hợp đồng.

Nếu chỉ cần id để truy vấn, truyền `List<Long>` thường làm đầu vào hẹp và dễ kiểm tra hơn truyền toàn bộ mô hình tài khoản.

## 7. Danh sách rỗng phải có ý nghĩa được quyết định trước

Một vòng lặp không có phần tử không tạo ra danh sách placeholder hợp lệ cho mọi câu SQL. Viết sẵn `AND a.id IN` bên ngoài vòng lặp rồi bỏ nội dung có thể tạo SQL thiếu toán hạng; tự viết `IN ()` cũng không phải một cú pháp có thể dùng như nhau trên mọi cơ sở dữ liệu.

Ba hợp đồng thường gặp:

| Nhu cầu | Danh sách rỗng nên được hiểu thế nào? |
| --- | --- |
| Đọc các tài khoản đã chọn | Không có tài khoản, trả rỗng hoặc điều kiện sai |
| Bộ lọc id tùy chọn trong tìm kiếm | Có thể là không áp dụng bộ lọc, nếu API công bố rõ |
| Cập nhật/xóa tập được chọn | Từ chối hoặc không thực thi, theo hợp đồng thao tác |

Không sao chép fragment từ tìm kiếm tùy chọn sang lệnh xóa mà không xem lại hành vi rỗng.

Ví dụ nguy hiểm về hợp đồng:

```xml
DELETE FROM user_account
WHERE tenant_id = #{tenantId}
<if test="ids != null and ids.size() > 0">
    AND id IN
    <foreach collection="ids" item="id" open="(" separator="," close=")">
        #{id}
    </foreach>
</if>
```

Nếu danh sách rỗng, điều kiện id biến mất và câu lệnh còn phạm vi toàn tenant. Đây không phải ý nghĩa thông thường của “xóa những dòng đã chọn”.

### 7.1. nullable của foreach không xác định hợp đồng nghiệp vụ

Ở các phiên bản MyBatis hỗ trợ thuộc tính `nullable` trên `<foreach>`, nó liên quan tới cách xử lý biểu thức collection null. Cho phép bỏ qua một collection null không tự có nghĩa trả rỗng, không tự tạo `1 = 0` và không bảo đảm phần `IN` xung quanh còn hợp lệ.

Hãy xử lý null/rỗng ở đúng mức hợp đồng và cấu trúc statement, không dùng một tùy chọn vòng lặp để thay thế quyết định đó.

## 8. Phần tử null và logic SQL ba giá trị

Với:

```sql
WHERE category_id IN (5, NULL)
```

một dòng có `category_id = 5` có thể khớp, nhưng dòng có `category_id IS NULL` không được coi là khớp chỉ vì danh sách chứa `NULL`.

Muốn lấy cả danh mục 5 và các dòng chưa có danh mục, cần biểu đạt rõ:

```sql
WHERE (
    category_id IN (?)
    OR category_id IS NULL
)
```

Các giá trị không null của danh sách và lựa chọn “bao gồm null” nên được chuẩn bị rõ ở đầu vào. Nếu có điều kiện tenant hoặc trạng thái ngoài nhóm, cần dấu ngoặc để giữ phạm vi cho toàn bộ `OR`.

Trong ví dụ lấy tài khoản theo khóa chính, không có lý do nghiệp vụ để dùng id null, nên lớp dịch vụ từ chối nó. Chỉ thêm `jdbcType=BIGINT` cho một phần tử null không làm thay đổi ý nghĩa so sánh SQL; kiểu tham số và ngữ nghĩa null là hai việc khác nhau.

## 9. NOT IN cần thận trọng riêng

Ví dụ:

```sql
WHERE id NOT IN (10, NULL)
```

có thể làm những dòng bạn kỳ vọng được giữ lại không đáp ứng điều kiện vì kết quả so sánh có trạng thái không xác định. Không mở rộng trực giác “không thuộc những id được chọn” sang danh sách có null mà bỏ qua logic SQL.

Những câu hỏi cần trả lời trước khi dùng `NOT IN`:

1. Có cho phép phần tử null trong danh sách không?
2. Cột đang so sánh có thể null không và các dòng đó có cần được giữ không?
3. Danh sách rỗng nghĩa là không loại dòng nào hay thao tác không hợp lệ?
4. Nếu đây là lệnh ghi, phạm vi còn lại khi bỏ điều kiện có đúng mong muốn không?

Với nguồn loại trừ từ một bảng hoặc truy vấn khác, `NOT EXISTS` có thể biểu đạt nhu cầu phù hợp hơn, nhưng điều kiện tương quan và cách xử lý null vẫn phải được thiết kế rõ. Không thay một toán tử bằng toán tử khác mà chưa kiểm tra ý nghĩa.

## 10. Giá trị trùng, id thiếu và thứ tự kết quả

### 10.1. IN không nhân số hàng theo số lần lặp giá trị

Với một truy vấn đơn giản trên bảng khóa chính:

```sql
WHERE id IN (10, 10, 20)
```

không có nghĩa dòng id 10 xuất hiện hai lần vì danh sách chứa hai lần số 10. `IN` là điều kiện thành viên.

Nếu truy vấn còn join một–nhiều, nhiều hàng cho cùng tài khoản có thể đến từ phép join. Không dùng việc loại trùng danh sách đầu vào để che vấn đề hình dạng kết quả hoặc cách ghép resultMap.

### 10.2. Kết quả không nhất thiết bằng số đầu vào

`ids = [10, 20, 999]` có thể chỉ trả hai dòng vì 999 không tồn tại. Một id thuộc tenant khác cũng không được trả theo điều kiện của ví dụ.

Nếu nghiệp vụ yêu cầu mọi id đều phải được tìm thấy, hãy so sánh tập id hợp lệ đầu vào với tập id trả về trong cùng phạm vi dữ liệu. Không mặc định `result.size() == ids.size()` khi đầu vào có trùng hoặc khi hợp đồng cho phép thiếu.

### 10.3. IN không công bố thứ tự theo danh sách

```sql
WHERE id IN (30, 10, 20)
```

không buộc kết quả đi theo thứ tự 30, 10, 20. Ví dụ chính dùng `ORDER BY id`, nên kết quả có thứ tự tăng dần.

Nếu API cần giữ thứ tự lựa chọn, có thể lấy dữ liệu rồi ánh xạ theo id và dựng kết quả theo thứ tự danh sách đầu vào, đồng thời chọn chính sách cho id thiếu và id trùng. Cũng có thể dùng cấu trúc SQL theo dialect mang theo thứ tự; cần thiết kế và ràng buộc tham số tương ứng.

Không dựa vào thứ tự một lần chạy tình cờ để quyết định hợp đồng.

## 11. IN với khóa ghép cần giữ đúng từng cặp

Giả sử định danh là `(tenant_id, account_number)` và cần chọn hai khóa:

```text
(1, 10)
(2, 20)
```

Viết:

```sql
tenant_id IN (1, 2)
AND account_number IN (10, 20)
```

còn cho phép các tổ hợp `(1, 20)`, `(2, 10)`. Đây không phải cùng tập khóa.

Ở dialect hỗ trợ so sánh tuple, có thể xây dựng:

```xml
(tenant_id, account_number) IN
<foreach collection="keys" item="key" open="(" separator="," close=")">
    (#{key.tenantId}, #{key.accountNumber})
</foreach>
```

Ví dụ mở rộng giả định `keys` là collection các đối tượng khóa có những thuộc tính tương ứng, không null, và bộ khóa không rỗng.

Cú pháp tuple và khả năng tối ưu phụ thuộc hệ quản trị. Một phương án khác là nhóm các cặp bằng `OR`, hoặc join với nguồn khóa có cấu trúc. Dù chọn cách nào, phải giữ quan hệ giữa các thành phần của từng khóa, không tách thành hai tập độc lập.

## 12. Tập tham số lớn và giới hạn của môi trường

Mỗi phần tử tạo thêm placeholder. Cơ sở dữ liệu hoặc driver có thể có giới hạn số tham số trong statement, số phần tử của biểu thức `IN`, độ dài SQL hoặc kích thước gói tin.

Không chọn một con số giới hạn chung cho mọi hệ quản trị. Cần xét dialect, phiên bản, driver, các tham số khác trong statement và cấu hình đang dùng.

Các hướng xử lý gồm:

- Chặn kích thước đầu vào theo hợp đồng API.
- Chia truy vấn thành những nhóm vừa với môi trường và ghép kết quả có chủ đích.
- Đưa tập khóa vào một nguồn dữ liệu dạng bảng/bảng tạm rồi join, nếu phù hợp.
- Dùng tham số mảng hoặc cơ chế đặc thù được cơ sở dữ liệu và driver hỗ trợ.
- Giữ dữ liệu dưới dạng truy vấn con nếu tập khóa vốn đã ở trong cơ sở dữ liệu, thay vì kéo hết về Java rồi gửi lại.

Một statement có số placeholder thay đổi cũng tạo các hình dạng SQL khác nhau. Hiệu năng parse, kế hoạch thực thi và cache statement cần được quan sát theo workload thực tế, không chỉ theo việc câu lệnh hợp lệ.

### 12.1. Chia nhiều nhóm trong cùng SQL chưa giảm tổng tham số

Viết:

```sql
WHERE tenant_id = ?
  AND (
      id IN (?, ?, ?)
      OR id IN (?, ?, ?)
  )
```

có thể xử lý một giới hạn tính theo từng biểu thức `IN` trong một số môi trường, nhưng tổng statement vẫn có tất cả các placeholder. Nó không tự giải quyết giới hạn tổng số tham số.

Với các nhóm `IN`, phép nối tương ứng hợp tập là `OR`, và cần dấu ngoặc để điều kiện tenant áp dụng cho mọi nhóm.

Với `NOT IN` theo nhiều nhóm không chứa null, logic loại trừ thường đòi hỏi `AND` giữa các nhóm. Không sao chép nguyên cấu trúc `OR` của `IN` sang loại trừ.

### 12.2. Chia thành nhiều statement thay đổi cách quan sát dữ liệu

Khi đọc nhiều nhóm:

- Một id chỉ nên được xử lý theo chính sách trùng đã chọn.
- Kết quả của từng nhóm cần được hợp và sắp xếp lại theo hợp đồng toàn cục.
- Áp dụng `LIMIT` riêng cho mỗi nhóm không mặc nhiên tạo một trang đúng trên toàn tập.
- Các truy vấn có thể thấy thay đổi dữ liệu xen giữa nếu mức nhất quán không được thiết kế phù hợp.

Khi ghi theo nhiều nhóm, ranh giới giao dịch quyết định yêu cầu toàn bộ thành công hay có thể chấp nhận từng phần. Chia danh sách không tự biến thao tác thành executor batch và không tự tạo tính nguyên tử cho mọi nhóm.

## 13. Kiểm thử SQL và tập kết quả

Các đoạn dưới đây là hướng dẫn thực hành, giả định framework kiểm thử, Mapper và fixture đã được chuẩn bị.

Dữ liệu nền:

```sql
INSERT INTO user_account (id, tenant_id, email, display_name, status)
VALUES (10, 7, 'an@example.test', 'Nguyễn An', 'ACTIVE');

INSERT INTO user_account (id, tenant_id, email, display_name, status)
VALUES (20, 7, 'binh@example.test', 'Trần Bình', 'ACTIVE');

INSERT INTO user_account (id, tenant_id, email, display_name, status)
VALUES (30, 8, 'chi@example.test', 'Lê Chi', 'ACTIVE');
```

### 13.1. Nhiều id, có id ngoài phạm vi và không tồn tại

```java
List<AccountView> accounts = service.findSelected(
    7L,
    List.of(20L, 10L, 30L, 999L)
);

assertEquals(2, accounts.size());
assertEquals(Long.valueOf(10L), accounts.get(0).getId());
assertEquals(Long.valueOf(20L), accounts.get(1).getId());
assertEquals("Nguyễn An", accounts.get(0).getDisplayName());
assertEquals("Trần Bình", accounts.get(1).getDisplayName());
```

Kỳ vọng theo vị trí dựa vào `ORDER BY a.id`, không dựa vào thứ tự danh sách đầu vào.

### 13.2. Danh sách rỗng và giá trị trùng

```java
assertTrue(service.findSelected(7L, List.of()).isEmpty());

List<AccountView> accounts = service.findSelected(
    7L,
    List.of(10L, 10L, 20L)
);
assertEquals(2, accounts.size());
```

Ca dịch vụ rỗng xác nhận không cần thực hiện statement khi không có phần tử. Nếu muốn kiểm tra nhánh phòng vệ trong XML, gọi trực tiếp Mapper với danh sách rỗng trong một ca tích hợp riêng và xác nhận kết quả rỗng.

### 13.3. null không được nhập nhằng với rỗng

```java
assertThrows(
    IllegalArgumentException.class,
    () -> service.findSelected(7L, null)
);

assertThrows(
    IllegalArgumentException.class,
    () -> service.findSelected(
        7L,
        java.util.Arrays.asList(10L, null)
    )
);
```

Dùng một collection cho phép chứa null để tạo ca thử phần tử null; `List.of(...)` không nhận phần tử null.

### 13.4. Ma trận ca có giá trị

| Ca | Điều cần kiểm tra |
| --- | --- |
| Một id | Có một placeholder và đúng dòng |
| Nhiều id | Mỗi giá trị được ràng buộc, đúng tập kết quả |
| Rỗng | Không có SQL IN thiếu nội dung và không mở rộng phạm vi |
| Collection null | Hành vi đúng hợp đồng lớp gọi/Mapper |
| Phần tử null | Bị xử lý theo chính sách đã công bố |
| Id trùng | Không làm sai tập đầu ra hoặc số lượng kỳ vọng |
| Id tenant khác | Không lọt qua phạm vi bắt buộc |
| Chuỗi có dấu nháy trong một truy vấn theo chuỗi | Vẫn được xử lý như dữ liệu tham số |
| Tập lớn sát giới hạn đang hỗ trợ | Không vượt giới hạn statement của môi trường |
| Khóa ghép | Không xuất hiện những tổ hợp không được chọn |

Mock Mapper không xác nhận số placeholder, cách JDBC truyền kiểu hoặc cú pháp IN thực tế. Những phần đó cần kiểm thử tích hợp với cơ sở dữ liệu và driver phù hợp.

Có thể quan sát BoundSql/SQL log để chẩn đoán cấu trúc và danh sách tham số. Không in các giá trị nhạy cảm không cần thiết chỉ để kiểm tra số lượng placeholder.

## 14. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xem |
| --- | --- |
| IN (?) nhận cả một List | Chưa mở rộng thành placeholder cho từng phần tử |
| SQL chứa nguyên chuỗi CSV | Dùng chèn văn bản hoặc truyền sai kiểu đầu vào |
| Không tìm được collection | Tên không khớp @Param/JavaBean |
| Dấu phẩy thừa, thiếu ngoặc | Ghép tay thay vì dùng separator/open/close nhất quán |
| Danh sách rỗng làm đọc hoặc sửa quá rộng | Điều kiện id bị bỏ mà chưa quyết định hợp đồng rỗng |
| Danh sách có null nhưng không lấy được dòng null | Nhầm IN có null với IS NULL |
| NOT IN trả tập bất ngờ | Chưa xét logic null của SQL |
| Kết quả không theo thứ tự ids | Chưa có hợp đồng ORDER BY/ghép lại |
| Tập đầu vào lớn bị lỗi | Giới hạn phần tử/tham số/độ dài SQL của môi trường |
| Khóa ghép trả dư dòng | Đã tách các thành phần thành hai tập IN độc lập |

Cách sửa nên giữ phần cấu trúc trong Mapper và phần dữ liệu qua placeholder. Không thay `#{...}` bằng `${...}` để làm một lỗi kiểu hoặc lỗi tên tham số biến mất.

## 15. Bài tập thực hành

### Bài tập 1: tìm theo tập trạng thái

Viết Mapper nhận `tenantId` và `List<String> statuses`. Dùng foreach để ràng buộc từng trạng thái, chọn rõ danh sách rỗng nghĩa là không có kết quả hay không lọc, rồi kiểm thử theo hợp đồng đó.

### Bài tập 2: so sánh ba đầu vào

Giải thích sự khác nhau giữa `IN (#{ids})`, `IN (${idsCsv})` và foreach với `#{id}`. Với danh sách ba phần tử, chỉ ra cấu trúc SQL và cách truyền giá trị của phương án mong muốn.

### Bài tập 3: phạm vi lệnh xóa

Thiết kế lệnh xóa các id đã chọn trong tenant. Chặn null/rỗng theo chính sách của bạn và bảo đảm điều kiện id không thể âm thầm biến mất thành xóa toàn tenant.

### Bài tập 4: null và NOT IN

Dùng cột nullable để đối chiếu `IN (5, NULL)`, `NOT IN (5, NULL)` và điều kiện rõ ràng có `IS NULL`. Viết hợp đồng cho các dòng không có giá trị thay vì suy ra từ collection Java.

### Bài tập 5: khóa ghép và tập lớn

Cần chọn `(tenant=1, number=10)` và `(tenant=2, number=20)`. Hãy giữ đúng từng cặp trong truy vấn phù hợp với dialect, rồi nêu cách xử lý khi tập khóa vượt kích thước statement mà môi trường hỗ trợ.

## 16. Ghi nhớ

Với `IN` thông thường, `<foreach>` tạo số placeholder phù hợp còn `#{item}` ràng buộc từng giá trị. Một collection không tự trở thành nhiều tham số chỉ nhờ đặt trong một placeholder.

Hãy xác định hợp đồng null/rỗng, kiểm soát phần tử, giữ phạm vi bắt buộc và chọn thứ tự đầu ra rõ ràng. Khi tập dữ liệu lớn hoặc khóa có nhiều thành phần, tiếp tục bảo toàn ý nghĩa tập khóa thay vì chỉ làm cho câu SQL dài hơn nhưng khó kiểm chứng.