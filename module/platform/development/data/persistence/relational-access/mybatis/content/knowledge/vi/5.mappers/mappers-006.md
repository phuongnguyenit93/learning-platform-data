# Kiểu trả về của thao tác insert, update và delete

## Mục tiêu bài học

Một phương thức Mapper ghi dữ liệu có thể trả về `int`, `long`, `boolean` hoặc `void`, nhưng các kiểu này không có nghĩa giống nhau. Đặc biệt, giá trị trả về của một `INSERT` thông thường không tự trở thành khóa chính của bản ghi mới, và số dòng ảnh hưởng không chứng minh giao dịch đã commit.

Bài thuộc chương **Mapper** của module **MYBATIS**, tập trung vào hợp đồng trả về của thao tác ghi khi lập trình viên chủ động viết SQL. Nội dung liên hệ với ánh xạ tham số, `SqlSession`, khóa sinh tự động, giao dịch, batch, kiểm thử và cách đưa kết quả dữ liệu lên tầng nghiệp vụ.

Sau bài học, bạn có thể:

- Chọn kiểu trả về phù hợp cho `insert`, `update`, `delete` thông thường.
- Phân biệt số dòng ảnh hưởng, khóa được sinh và đối tượng dữ liệu trả về từ SQL.
- Diễn giải đúng các trường hợp 0, 1 và nhiều dòng ảnh hưởng.
- Dùng số dòng ảnh hưởng để kiểm tra cập nhật có điều kiện và khóa lạc quan.
- Tránh áp dụng quy tắc trả về của executor thông thường cho batch.
- Thiết kế kiểm thử xác nhận cả giá trị trả về lẫn trạng thái dữ liệu.

## 1. Kết quả cơ bản của thao tác ghi là số dòng ảnh hưởng

Xét Mapper:

```java
public interface CustomerMapper {
    int insert(Customer customer);
    int updateEmail(Customer customer);
    int deleteById(long id);
}
```

Trong đường thực thi DML thông thường, MyBatis nhận update count từ JDBC rồi chuyển nó sang kiểu trả về mà phương thức Mapper hỗ trợ.

```mermaid
flowchart TD
    A[Gọi phương thức Mapper] --> B[MappedStatement INSERT / UPDATE / DELETE]
    B --> C[Thực thi qua JDBC]
    C --> D[Update count]
    D --> E[int hoặc Integer]
    D --> F[long hoặc Long]
    D --> G[boolean hoặc Boolean: count lớn hơn 0]
    D --> H[void: bỏ giá trị trả về]
    C --> K[Cơ chế lấy khóa sinh nếu được cấu hình]
    K --> P[Gán khóa vào đối tượng tham số]
```

Sơ đồ áp dụng cho thao tác ghi thông thường, chẳng hạn dùng `ExecutorType.SIMPLE`. Batch và SQL có result set cần được xem riêng ở các mục sau.

Ba câu hỏi cần tách biệt:

1. Câu lệnh đã tác động bao nhiêu dòng theo cách JDBC/hệ quản trị báo cáo?
2. Nếu có khóa sinh, khóa đó được lấy và đưa vào đâu?
3. Giao dịch chứa câu lệnh đã được commit hay chưa?

Không dùng một giá trị trả về để trả lời thay cho cả ba câu hỏi.

## 2. Các kiểu trả về được hỗ trợ cho DML thông thường

| Kiểu phương thức | Ý nghĩa trong đường trả về DML thông thường | Ví dụ |
|---|---|---|
| `int`, `Integer` | Số dòng ảnh hưởng | 0, 1, 5 |
| `long`, `Long` | Số đếm được chuyển sang kiểu long | 0L, 1L, 5L |
| `boolean`, `Boolean` | `true` khi số đếm lớn hơn 0; ngược lại `false` | Có ít nhất một dòng ảnh hưởng |
| `void` | Vẫn thực thi câu lệnh nhưng bỏ số đếm | Bên gọi không nhận count |

Đối với Mapper DML thông thường, đây là tập kiểu cần nhớ. Không tự thay bằng `short`, `double`, `String`, `Customer`, `Optional<Customer>` hoặc `Optional<Integer>` rồi kỳ vọng MyBatis chuyển đổi số đếm tùy ý.

### 2.1. `int` và `Integer`

```java
int deleteById(@Param("id") long id);
```

hoặc:

```java
Integer deleteById(@Param("id") long id);
```

Ở đường thực thi thành công thông thường, cả hai biểu diễn số đếm. Wrapper `Integer` không làm cho “không xóa được dòng nào” trở thành `null`: số đếm 0 vẫn được đóng hộp thành `Integer` có giá trị 0.

Nếu driver hoặc hệ quản trị báo lỗi, phương thức có thể ném ngoại lệ. Không coi `null` hoặc 0 là cơ chế thay thế mọi lỗi SQL.

### 2.2. `long` không phải một API đếm lớn khác

```java
long deleteExpired(@Param("cutoff") java.time.LocalDateTime cutoff);
```

MyBatis hỗ trợ kiểu trả về này bằng cách chuyển số đếm trong đường thực thi Mapper sang `long`. Chỉ đổi chữ ký từ `int` sang `long` không có nghĩa MyBatis tự chuyển sang API JDBC large update hoặc bảo đảm đếm được vượt giới hạn của đường số đếm gốc.

Chọn `long` có thể phù hợp với hợp đồng của ứng dụng, nhưng không dùng nó làm bằng chứng đã có cơ chế xử lý số dòng cực lớn.

### 2.3. `boolean` làm mất thông tin

```java
boolean deleteById(@Param("id") long id);
```

Với số đếm 0, kết quả là `false`; với 1 hoặc nhiều hơn, kết quả là `true`.

Điều này thuận tiện nếu bên gọi chỉ quan tâm có dòng nào bị tác động. Nó không phân biệt:

```text
1 dòng bị xóa
10 dòng bị xóa
10.000 dòng bị xóa
```

Nếu nghiệp vụ yêu cầu đúng một dòng, nên trả số đếm và kiểm tra `affected == 1`. `boolean` không phát hiện trường hợp SQL vô tình tác động nhiều dòng theo cách đó.

### 2.4. `void` không có nghĩa bỏ qua lỗi

```java
void insertAudit(AuditEntry entry);
```

Câu lệnh vẫn được thực thi. Lỗi kết nối, lỗi cú pháp hoặc vi phạm ràng buộc vẫn có thể truyền ra dưới dạng ngoại lệ. `void` chỉ bỏ giá trị count, không tự commit, không tự rollback và không làm thao tác trở thành bất đồng bộ.

Khi cần kiểm tra “đã ghi đúng một bản ghi kiểm toán”, `int` thường thể hiện hợp đồng rõ hơn `void`.

## 3. Chữ ký Java phải khớp loại statement thực tế

Tên phương thức không quyết định loại thao tác. Với XML:

```xml
<update id="changeEmail">
    UPDATE customers
    SET email = #{email}
    WHERE id = #{id}
</update>
```

MyBatis nhận diện đây là statement UPDATE vì cấu hình, không vì tên có chữ `update` hay `change`.

Ví dụ hợp lệ:

```java
int changeEmail(Customer customer);
```

Ví dụ không phù hợp với hợp đồng DML thông thường:

```java
Customer changeEmail(Customer customer);
```

Không thêm `resultType="example.Customer"` vào `<update>` hoặc `<insert>` để cố đổi update count thành đối tượng. Những phần tử ghi thông thường không được dùng như một `<select>` ánh xạ result set theo cách đó.

Muốn có đối tượng sau khi ghi, ứng dụng có thể:

- Đọc lại dữ liệu bằng một truy vấn riêng.
- Trả đối tượng đã được tầng service quản lý, với phạm vi dữ liệu được xác định rõ.
- Dùng một câu SQL ghi có trả result set và cấu hình phù hợp, nếu hệ quản trị cùng phiên bản MyBatis hỗ trợ.

Ba cách có hợp đồng và số lần truy cập dữ liệu khác nhau.

## 4. Hiểu đúng số đếm 0, 1 và nhiều dòng

### 4.1. Giá trị 1

Với một câu `INSERT` một dòng hoặc `UPDATE` theo khóa chính, số đếm 1 thường là điều bên gọi mong đợi.

```java
int affected = mapper.updateEmail(customer);
if (affected != 1) {
    throw new IllegalStateException("Không cập nhật được đúng một khách hàng");
}
```

Tuy nhiên, 1 chỉ mô tả số đếm của câu lệnh. Nó không tự chứng minh:

- Cập nhật đúng khách hàng theo quyền của người dùng.
- Mọi trường dữ liệu đã được lưu đúng.
- Các thao tác khác trong cùng nghiệp vụ thành công.
- Commit đã hoàn tất.

Một câu SQL thiếu điều kiện tenant vẫn có thể tác động đúng một dòng và vi phạm yêu cầu phân quyền.

### 4.2. Giá trị 0

Số đếm 0 có thể xuất hiện vì:

- Không có bản ghi khớp điều kiện.
- Bản ghi đã bị xóa trước đó.
- Trạng thái hiện tại không thỏa điều kiện cập nhật.
- Phiên bản khóa lạc quan đã thay đổi.
- Cách hệ quản trị/driver báo cáo update count phân biệt dòng khớp với dòng thực sự thay đổi.

Do đó, “0 luôn có nghĩa bản ghi không tồn tại” là kết luận quá mạnh.

Ví dụ:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = ?
  AND status = 'NEW'
```

Số đếm 0 chưa phân biệt được đơn không tồn tại với đơn đã chuyển trạng thái. Tầng nghiệp vụ cần quyết định có thật sự cần phân biệt hay chỉ trả thông báo “không thể hủy trong trạng thái hiện tại”.

### 4.3. Giá trị lớn hơn 1

Với một thao tác theo tập hợp, nhiều dòng có thể hoàn toàn hợp lệ:

```sql
DELETE FROM login_tokens
WHERE expires_at < ?
```

Với thao tác đáng lẽ chỉ sửa một đối tượng, count lớn hơn 1 là tín hiệu cần kiểm tra điều kiện SQL, khóa và thiết kế schema.

Trong giao dịch không auto-commit, ứng dụng có thể phát hiện điều kiện count không đạt rồi rollback toàn bộ đơn vị công việc. Nếu đã auto-commit từng lệnh, kiểm tra count sau đó không tự hoàn tác các thay đổi đã commit.

## 5. Ví dụ xuyên suốt: tạo và sửa khách hàng

Ví dụ dùng PostgreSQL, MyBatis thuần và executor thông thường. Giả sử `SqlSessionFactory` đã được cấu hình, Mapper đã được đăng ký, driver tương thích có trên runtime classpath.

### 5.1. Bảng dữ liệu

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    version INTEGER NOT NULL DEFAULT 0
);
```

Đây là SQL cho PostgreSQL của ví dụ. Với hệ quản trị khác, cú pháp sinh khóa và khả năng trả khóa cần được cấu hình tương ứng.

### 5.2. JavaBean

```java
package example;

public class Customer {
    private Long id;
    private String email;
    private int version;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public int getVersion() { return version; }
    public void setVersion(int version) { this.version = version; }
}
```

### 5.3. Mapper interface

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insert(Customer customer);

    int updateEmail(
        @Param("id") long id,
        @Param("expectedVersion") int expectedVersion,
        @Param("email") String email
    );

    int deleteById(@Param("id") long id);

    Customer findById(@Param("id") long id);
}
```

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
        <result property="version" column="version"/>
    </resultMap>

    <insert id="insert"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="id">
        INSERT INTO customers (email)
        VALUES (#{email})
    </insert>

    <update id="updateEmail">
        UPDATE customers
        SET email = #{email},
            version = version + 1
        WHERE id = #{id}
          AND version = #{expectedVersion}
    </update>

    <delete id="deleteById">
        DELETE FROM customers
        WHERE id = #{id}
    </delete>

    <select id="findById" resultMap="customerResultMap">
        SELECT id, email, version
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

Trong ví dụ:

- `insert` trả count và đồng thời có thể gán khóa sinh vào `customer.id`.
- `updateEmail` trả count để bên gọi kiểm tra điều kiện phiên bản.
- `deleteById` trả count để phân biệt có dòng khớp hay không.
- `findById` là SELECT nên trả đối tượng được ánh xạ, có hợp đồng khác với ba thao tác ghi.

## 6. Khóa sinh tự động không phải giá trị count

### 6.1. Hai đường kết quả tách biệt

```java
Customer customer = new Customer();
customer.setEmail("demo@example.test");

int affected = mapper.insert(customer);
Long generatedId = customer.getId();
```

Có thể nhận:

```text
affected = 1
generatedId = 847
```

Không có mâu thuẫn: một bản ghi được thêm và khóa của nó là 847.

Nếu đổi chữ ký thành:

```java
Long insert(Customer customer);
```

thì trong đường DML thông thường, kết quả vẫn là số đếm được chuyển thành `Long`, chẳng hạn `1L`; không tự trở thành `847L`.

`keyProperty` chỉ nơi MyBatis gán khóa trong đối tượng tham số. `useGeneratedKeys` yêu cầu dùng khả năng lấy khóa của JDBC, còn cách sinh khóa thực tế thuộc schema và hệ quản trị.

### 6.2. Khi tham số được đặt tên bằng @Param

Nếu chữ ký đổi thành:

```java
int insert(@Param("customer") Customer customer);
```

thì XML cần tham chiếu theo cấu trúc tham số tương ứng:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customers (email)
    VALUES (#{customer.email})
</insert>
```

Đây là một biến thể thay cho phương thức `insert(Customer customer)` ban đầu. Không khai báo hai phương thức overload cùng tên chỉ để dùng cả hai mẫu.

### 6.3. selectKey cũng là cơ chế gán khóa

`selectKey` có thể dùng để lấy hoặc chuẩn bị khóa theo cách phù hợp hệ quản trị. Nó không đổi ý nghĩa count trả về của phương thức DML thông thường.

Nếu khóa được gán trước khi câu INSERT chạy, đối tượng có thể đã mang ID dù INSERT về sau thất bại. Nếu khóa được trả sau khi thực thi, đối tượng cũng có thể giữ ID dù giao dịch sau đó rollback.

Do vậy:

```text
customer.id khác null
```

không chứng minh:

```text
bản ghi đã tồn tại bền vững sau commit
```

Rollback cơ sở dữ liệu không tự xóa giá trị ID đã được gán vào đối tượng Java.

## 7. Để service trả ID, Mapper vẫn có thể trả count

Tầng service có thể tạo một hợp đồng khác phù hợp ứng dụng:

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory factory;

    public CustomerService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public long create(String email) {
        if (email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }

        Customer customer = new Customer();
        customer.setEmail(email.trim());

        try (SqlSession session = factory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affected = mapper.insert(customer);
                if (affected != 1) {
                    throw new IllegalStateException("Không thêm được đúng một dòng");
                }
                if (customer.getId() == null) {
                    throw new IllegalStateException("Không nhận được khóa sinh");
                }
                session.commit();
                return customer.getId();
            } catch (RuntimeException ex) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
                throw ex;
            }
        }
    }
}
```

Service trả ID sau khi commit thành công; Mapper vẫn trả count. Hai hợp đồng tồn tại ở hai tầng khác nhau.

Ví dụ chỉ kiểm tra đầu vào bắt buộc. Ứng dụng thực tế cần bổ sung quyền truy cập, quy tắc email và xử lý lỗi ràng buộc. Nếu email trùng, không mặc định Mapper trả 0; hệ quản trị thường báo vi phạm ràng buộc và MyBatis truyền lỗi qua ngoại lệ thích hợp.

Nếu commit bị lỗi do mất kết nối, kết quả phía máy chủ có thể chưa xác định đối với ứng dụng. Việc gọi rollback tiếp theo không đủ để bảo đảm lần ghi chưa được commit. Chính sách thử lại phải xét tính lặp an toàn của nghiệp vụ.

Khi tích hợp Spring, transaction manager thường điều phối commit/rollback theo cấu hình. Không sao chép nguyên cách tự mở session và commit trên vào một phương thức đang dùng Mapper do Spring quản lý mà chưa xác định quyền sở hữu giao dịch.

## 8. Khóa lạc quan: count thể hiện điều kiện cập nhật

Câu SQL trong ví dụ:

```sql
UPDATE customers
SET email = ?, version = version + 1
WHERE id = ? AND version = ?
```

Mục tiêu là chỉ cập nhật khi phiên bản hiện tại vẫn bằng phiên bản mà người gọi đã đọc.

```java
int affected = mapper.updateEmail(customerId, expectedVersion, newEmail);
if (affected == 0) {
    throw new IllegalStateException("Dữ liệu không còn ở phiên bản mong đợi");
}
if (affected != 1) {
    throw new IllegalStateException("Số dòng cập nhật ngoài dự kiến");
}
```

Giả sử hai yêu cầu cùng đọc `version = 3`:

```text
Yêu cầu A: UPDATE ... WHERE version = 3 → count 1, version thành 4
Yêu cầu B: UPDATE ... WHERE version = 3 → count 0
```

B phải xử lý xung đột, chẳng hạn yêu cầu tải lại dữ liệu hoặc thực hiện chính sách nghiệp vụ thích hợp. Không tự thử lại bằng cách bỏ điều kiện version, vì điều đó loại bỏ cơ chế phát hiện thay đổi cạnh tranh.

Count 0 cũng có thể do bản ghi không còn tồn tại. Nếu nghiệp vụ cần phân biệt, có thể cần đọc lại với điều kiện truy cập phù hợp, đồng thời hiểu dữ liệu vẫn có thể thay đổi giữa các thao tác.

Việc tăng version trong cùng câu UPDATE giúp diễn đạt rõ rằng một bản ghi thỏa điều kiện phải được thay đổi. Không dựa vào việc gán lại cùng một email để suy ra ngữ nghĩa update count giống nhau trên mọi driver và hệ quản trị.

## 9. DELETE, tính lặp và kết quả nghiệp vụ

```java
int affected = mapper.deleteById(id);
```

Lần đầu có thể trả 1, lần sau trả 0 vì không còn bản ghi. Một API nghiệp vụ vẫn có thể coi cả hai lần là đạt mục tiêu “bản ghi không còn tồn tại”, tùy hợp đồng.

| Hợp đồng nghiệp vụ | Cách có thể diễn giải count |
|---|---|
| Phải xóa một bản ghi đang tồn tại | Yêu cầu count bằng 1 |
| Bảo đảm bản ghi không còn tồn tại | Count 0 hoặc 1 có thể đều chấp nhận được |
| Xóa một nhóm theo điều kiện | Trả hoặc ghi nhận tổng số dòng để báo cáo |
| Xóa có điều kiện trạng thái | Count 0 báo điều kiện không được thỏa, cần xử lý theo nghiệp vụ |

Không để Mapper quyết định toàn bộ ý nghĩa HTTP hoặc thông báo nghiệp vụ chỉ dựa trên kiểu `boolean`. Tầng service/API cần giữ hợp đồng rõ ràng, bao gồm quyền truy cập và cách xử lý các lần gọi lặp.

Count của câu DELETE cũng không nên được coi là số lượng tất cả thay đổi gián tiếp do trigger hoặc cascade trên mọi hệ quản trị. Phạm vi báo cáo update count phải được hiểu theo JDBC, driver và cơ sở dữ liệu đang dùng.

## 10. Batch: giá trị trả về ngay không phải count cuối cùng

Khi mở session với `ExecutorType.BATCH`, lệnh ghi có thể được xếp vào batch và chỉ gửi/thực hiện theo các thời điểm flush thích hợp. MyBatis sử dụng giá trị đánh dấu trong đường trả về tức thời của thao tác batch.

Vì vậy, đoạn sau không còn là cách kiểm tra đúng:

```java
int affected = mapper.insert(customer);
if (affected != 1) {
    throw new IllegalStateException("INSERT thất bại");
}
```

Nó có thể hoạt động theo mong đợi ở executor thông thường nhưng kết luận sai khi Mapper đang chạy trong batch.

### 10.1. Đọc kết quả sau flush

```java
import java.sql.Statement;
import java.util.List;

import org.apache.ibatis.executor.BatchResult;

List<BatchResult> results = session.flushStatements();
for (BatchResult result : results) {
    for (int count : result.getUpdateCounts()) {
        if (count == Statement.SUCCESS_NO_INFO) {
            System.out.println("Thành công nhưng không có số đếm cụ thể");
        } else if (count == Statement.EXECUTE_FAILED) {
            System.out.println("Driver báo phần tử thực thi thất bại");
        } else {
            System.out.println("Update count: " + count);
        }
    }
}
```

Đoạn này minh họa cách diễn giải các giá trị JDBC trong kết quả batch khi có kết quả trả về. Batch cũng có thể ném ngoại lệ ở lúc flush; không giả định mọi lỗi đều xuất hiện dưới dạng một phần tử `EXECUTE_FAILED` trong vòng lặp bình thường.

`SUCCESS_NO_INFO` không phải số âm để cộng trực tiếp vào tổng số dòng. Không phải driver nào cũng cung cấp số đếm chính xác cho từng câu lệnh trong mọi chế độ batch.

### 10.2. Flush không phải commit

`flushStatements()` thực hiện các lệnh đang chờ theo cơ chế batch, nhưng không tự đồng nghĩa giao dịch đã commit. Ứng dụng vẫn phải commit hoặc rollback theo cơ chế quản lý giao dịch đã chọn.

Khóa sinh trong batch có thể chỉ được gán sau khi các lệnh thực sự được thực hiện, tùy hỗ trợ driver và cấu hình. Không giả định mỗi lời gọi `insert` trong vòng lặp đã có ID ngay lập tức như executor thông thường.

### 10.3. Boolean cũng không giải quyết batch

Đổi kiểu Mapper từ `int` thành `boolean` không biến giá trị đánh dấu batch thành kết quả cuối của cơ sở dữ liệu. Tương tự, `void` chỉ che đi giá trị trả về, không chứng minh từng bản ghi đã được ghi thành công.

Khi thiết kế API dùng batch, hợp đồng phải chỉ rõ kết quả được xác nhận sau flush hay sau commit, và xử lý lỗi theo đơn vị nào.

## 11. SQL ghi có trả result set: trường hợp khác với DML count

Một số hệ quản trị hỗ trợ câu ghi trả dữ liệu, chẳng hạn PostgreSQL có `RETURNING`.

Nếu mục tiêu là nhận một `Customer` từ result set của câu INSERT, cần dùng cách cấu hình dành cho câu lệnh trả dữ liệu, thay vì mong `<insert>` tự ánh xạ count thành đối tượng.

Ví dụ với MyBatis có hỗ trợ thuộc tính `affectData` trên SELECT:

```java
Customer insertReturning(Customer customer);
```

```xml
<select id="insertReturning"
        resultMap="customerResultMap"
        affectData="true"
        flushCache="true"
        useCache="false">
    INSERT INTO customers (email)
    VALUES (#{email})
    RETURNING id, email, version
</select>
```

Đặt statement này trong namespace `example.CustomerMapper` của ví dụ, đồng thời thêm đúng phương thức vào interface. `customerResultMap` đã được định nghĩa ở mục 5.

Ở đây:

- SQL thực hiện ghi và trả result set.
- Statement được khai báo theo đường xử lý kết quả để ánh xạ thành `Customer`.
- `affectData="true"` thông báo đây là một câu lệnh có ảnh hưởng dữ liệu cho cơ chế theo dõi giao dịch phù hợp.
- Cấu hình cache thể hiện việc đây là thao tác ghi, không phải một truy vấn đọc thông thường.

Cần xác nhận phiên bản MyBatis đang dùng hỗ trợ cú pháp cấu hình này và kiểm thử với driver/hệ quản trị mục tiêu. Không sao chép `RETURNING` sang mọi cơ sở dữ liệu.

Phương thức `insertReturning` trả đối tượng nhận từ result set, không áp quy tắc “Customer là kiểu trả về hợp lệ cho mọi `@Insert`”. Nó cũng không tự commit chỉ vì đã trả dữ liệu.

Tương tự, một số hệ quản trị có cơ chế khác để trả kết quả từ thao tác ghi. Cần thiết kế Mapper theo loại kết quả thực tế và khả năng tích hợp, không chỉ theo tên động từ SQL.

## 12. Những trường hợp cần đọc ngữ nghĩa của hệ quản trị

Không phải mọi câu ghi đều có một quy tắc count phổ quát như “mỗi đối tượng đầu vào luôn bằng một dòng”.

| Trường hợp | Điều phải xác định |
|---|---|
| UPDATE gán lại cùng giá trị | Driver/server báo số dòng khớp hay thực sự thay đổi |
| INSERT nhiều dòng | Số đếm của câu lệnh khác số lần gọi Mapper; generated keys cần kiểm tra riêng |
| Upsert | Nhánh thêm, sửa hoặc không thay đổi có thể có quy tắc count riêng |
| Bỏ qua xung đột khi thêm | Count 0 có thể là kết quả hợp lệ theo cú pháp, không phải lỗi kết nối |
| Trigger hoặc cascade | Count trực tiếp không mặc nhiên là tổng tất cả thay đổi gián tiếp |
| Stored procedure | Update count, result set và tham số OUT có thể là các kênh kết quả riêng |
| Batch | Kết quả cuối đến từ flush và quy tắc JDBC batch, có thể không có số đếm cụ thể |

Ví dụ, không thiết kế báo cáo “đã tạo thành công N khách hàng mới” bằng cách cộng count của một upsert nếu chưa hiểu count báo cáo điều gì trong hệ quản trị đang sử dụng.

Với stored procedure, đừng suy rằng số nguyên trả về từ một Mapper DML tự động là mã nghiệp vụ của procedure. Mã nghiệp vụ có thể được trả qua tham số OUT hoặc result set cần được cấu hình riêng.

## 13. Lỗi không được chuyển hết thành 0 hoặc false

Một số tình huống có thể làm phương thức ném ngoại lệ:

- Vi phạm khóa chính, khóa ngoại, NOT NULL hoặc UNIQUE.
- SQL không hợp lệ hoặc sai tên cột.
- Không tìm thấy statement hay tham số Mapper.
- Kết nối bị lỗi, chờ khóa hoặc timeout.
- Kiểu trả về không được hỗ trợ cho đường thực thi.

Không bắt mọi ngoại lệ rồi trả `false` nếu điều đó làm mất thông tin cần thiết để xử lý giao dịch hoặc phân biệt sự cố vận hành với kết quả nghiệp vụ hợp lệ.

Ví dụ:

```text
Không có bản ghi khớp điều kiện → count 0 có thể là kết quả hợp lệ

Không kết nối được database → thao tác chưa có kết quả count đáng tin cậy
```

Hai trường hợp này cần cách phản hồi và theo dõi khác nhau.

Nếu tầng service chuyển ngoại lệ thành kết quả nghiệp vụ, phải bảo đảm giao dịch được rollback theo chính sách đã chọn và không làm lộ chi tiết nhạy cảm của cơ sở dữ liệu.

## 14. Kiểm thử hợp đồng trả về

Kiểm thử nên đối chiếu cả count lẫn dữ liệu, với đúng executor, driver và hệ quản trị mục tiêu.

| Tình huống | Điều cần xác nhận |
|---|---|
| INSERT một dòng | Count đúng dự kiến, dữ liệu được lưu sau commit |
| INSERT có generated keys | Count và thuộc tính ID được kiểm tra riêng |
| UPDATE bản ghi khớp | Giá trị mới và count phù hợp |
| UPDATE không khớp | Count 0, không có thay đổi ngoài dự kiến |
| Khóa lạc quan | Hai lần dùng cùng expected version không cùng thành công |
| DELETE lặp lại | Lần sau có count phù hợp và hợp đồng service đúng |
| SQL đáng lẽ tác động một dòng | Kiểm tra không tác động các dòng khác, không chỉ kiểm tra boolean |
| Rollback | Dữ liệu không còn thay đổi ngoài dự kiến khi đọc lại ở phiên mới |
| Batch | Kiểm tra sau flush, xử lý số đếm đặc biệt và ngoại lệ |
| DML trả result set | Đối tượng được ánh xạ đúng và giao dịch vẫn hoàn tất đúng |

Khi kiểm tra commit hoặc rollback, đọc lại bằng một session mới sau khi giao dịch ghi đã kết thúc. Không dùng dữ liệu nhìn thấy trong cùng session làm bằng chứng duy nhất cho trạng thái đã commit.

Mock Mapper có thể kiểm tra nhánh service khi nhận 0 hoặc 1, nhưng không chứng minh driver báo count như dự kiến, generated keys được gán đúng hay câu UPDATE có điều kiện khóa lạc quan đúng.

## 15. Tự kiểm tra

1. Mapper khai báo `Long insert(Customer customer)` và bảng sinh ID bằng 900. Vì sao kết quả vẫn có thể là `1L`?
2. `boolean update(...)` trả true có chứng minh chỉ một dòng bị cập nhật không?
3. Một UPDATE trả 0 có luôn chứng minh bản ghi không tồn tại không?
4. Đối tượng đã có ID nhưng giao dịch rollback. ID trong Java có tự trở thành null không?
5. Vì sao không kiểm tra `insert(...) == 1` ngay trong từng vòng lặp khi dùng executor BATCH?
6. `flushStatements()` thành công có đồng nghĩa commit thành công không?
7. Khi cần trả đối tượng từ PostgreSQL `INSERT ... RETURNING`, vì sao phải thiết kế Mapper khác với DML count thông thường?

### Gợi ý trả lời

1. `Long` ở đường DML thông thường là count được chuyển kiểu; generated ID được gán qua cơ chế khóa riêng.
2. Không. True chỉ thể hiện count lớn hơn 0 trong đường trả về thông thường.
3. Không. Có thể điều kiện trạng thái/phiên bản không khớp hoặc ngữ nghĩa count phụ thuộc driver/hệ quản trị.
4. Không. Rollback dữ liệu không tự hoàn tác giá trị đã gán trong đối tượng Java.
5. Lời gọi batch có thể trả giá trị đánh dấu; kết quả JDBC thực tế cần xem khi flush và có thể không có count cụ thể.
6. Không. Flush và commit là hai bước khác nhau.
7. Câu lệnh trả result set cần đường ánh xạ kết quả và cấu hình ảnh hưởng dữ liệu phù hợp; count không tự được chuyển thành entity.

Khi chọn kiểu trả về cho Mapper ghi dữ liệu, trước tiên hãy xác định bạn cần số dòng ảnh hưởng, khóa sinh hay dữ liệu từ result set. Sau đó kiểm tra executor, giao dịch và ngữ nghĩa của driver/hệ quản trị để hợp đồng Java phản ánh đúng điều ứng dụng thực sự biết sau thao tác.