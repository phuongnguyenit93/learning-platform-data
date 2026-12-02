# Thiết kế hợp đồng khi không tìm thấy dữ liệu hoặc có kết quả trùng

## Mục tiêu bài học

Một Mapper tìm khách hàng theo email cần trả gì khi không có dữ liệu? Nếu có hai khách hàng cùng khớp điều kiện, có nên lấy phần tử đầu tiên? Câu trả lời không chỉ nằm ở kiểu trả về Java: nó liên quan đến số lượng kết quả mong đợi, cấu trúc SQL, ánh xạ kết quả, ràng buộc dữ liệu và ý nghĩa nghiệp vụ.

Bài thuộc chương **Mapper** của module **MYBATIS**. Mục tiêu là thiết kế hợp đồng truy vấn rõ ràng trong ứng dụng Java chủ động viết SQL, đồng thời kết nối với `SqlSession`, `resultMap`, giao dịch, cache, kiểm thử và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt truy vấn mong đợi một kết quả với truy vấn trả một tập kết quả.
- Chọn giữa đối tượng nullable, `Optional<T>` và `List<T>`.
- Giải thích khi nào MyBatis trả `null`, danh sách rỗng hoặc ném `TooManyResultsException`.
- Phân biệt dữ liệu vi phạm tính duy nhất với nhiều dòng do JOIN.
- Tránh dùng `LIMIT 1`, `DISTINCT` hoặc lấy phần tử đầu tiên để che một hợp đồng sai.
- Đặt đúng trách nhiệm cho Mapper, service và ràng buộc ở cơ sở dữ liệu.

## 1. Hợp đồng bắt đầu từ số lượng kết quả

Trước khi viết Mapper, trả lời câu hỏi: điều kiện truy vấn được phép khớp bao nhiêu đối tượng?

| Số lượng mong đợi | Ý nghĩa | Kiểu trả về thường phù hợp |
|---|---|---|
| 0 hoặc 1 | Có thể chưa tồn tại | `Optional<Customer>` hoặc `Customer` có thể null |
| Đúng 1 | Nghiệp vụ yêu cầu phải tồn tại | Mapper trả 0..1, service kiểm tra và báo lỗi nếu thiếu |
| 0 đến nhiều | Tập kết quả có thể rỗng | `List<Customer>` |
| 1 đến nhiều | Nghiệp vụ yêu cầu ít nhất một phần tử | Mapper trả danh sách, service kiểm tra không rỗng |
| Một kết quả được chọn theo thứ tự | Ví dụ bản ghi mới nhất | Truy vấn có thứ tự và giới hạn được định nghĩa rõ |

“Đúng 1” là kỳ vọng nghiệp vụ, không phải điều MyBatis tự bảo đảm chỉ vì phương thức có tên `getRequiredCustomer`.

Tương tự, `Optional<Customer>` diễn đạt một kết quả có thể vắng mặt. Nó không cho phép tùy tiện bỏ qua các kết quả bổ sung khi SQL trả nhiều đối tượng.

## 2. Hành vi truy vấn một kết quả trong MyBatis

Với một Mapper SELECT thông thường trả một đối tượng:

```java
Customer findById(@Param("id") long id);
```

MyBatis sử dụng cơ chế truy vấn một kết quả. Về nguyên tắc:

```text
Không có kết quả ánh xạ → trả null
Một kết quả ánh xạ      → trả kết quả đó
Nhiều kết quả ánh xạ    → ném TooManyResultsException
```

Ví dụ qua API `SqlSession`:

```java
Customer customer = session.selectOne(
    "example.CustomerMapper.findById",
    101L
);
```

Tên ngoại lệ trong MyBatis core là `org.apache.ibatis.exceptions.TooManyResultsException`. Khi qua Spring hoặc lớp ứng dụng, ngoại lệ có thể được bọc hoặc chuyển theo cơ chế tích hợp; cần đọc cả chuỗi nguyên nhân.

### 2.1. MyBatis không tự chọn phần tử đầu

Nếu truy vấn thông thường ánh xạ ra hai khách hàng, MyBatis không mặc định trả khách hàng đầu tiên cho phương thức trả một `Customer`.

Đây là tín hiệu hữu ích: điều kiện truy vấn, schema hoặc hợp đồng đang không khớp. Nuốt ngoại lệ rồi trả null làm mất khả năng phân biệt “không có khách hàng” với “dữ liệu hoặc truy vấn có vấn đề”.

### 2.2. Không tìm thấy khác với lỗi thực thi

| Tình huống | Ý nghĩa |
|---|---|
| Truy vấn thành công, không có kết quả | Trạng thái vắng mặt theo hợp đồng |
| Truy vấn thành công, có quá nhiều kết quả | Hợp đồng số lượng bị vi phạm |
| SQL sai, mất kết nối, timeout | Không có kết luận truy vấn đáng tin cậy |

Không chuyển cả ba trường hợp thành cùng một `Optional.empty()` hoặc cùng một phản hồi “không tìm thấy”. Một lỗi cơ sở dữ liệu không chứng minh bản ghi không tồn tại.

## 3. Chọn đối tượng nullable hay Optional

### 3.1. Trả đối tượng có thể null

```java
Customer findByTenantAndEmail(
    @Param("tenantId") long tenantId,
    @Param("email") String normalizedEmail
);
```

Bên gọi phải kiểm tra:

```java
Customer customer = mapper.findByTenantAndEmail(7L, "demo@example.test");
if (customer == null) {
    // Xử lý trạng thái không tìm thấy theo hợp đồng ứng dụng.
}
```

Cách này có thể phù hợp với mã hiện có, nhưng khả năng vắng mặt cần được tài liệu hóa hoặc thể hiện qua quy ước nullability của dự án. Nếu bên gọi truy cập `customer.getId()` ngay, lỗi có thể xuất hiện dưới dạng `NullPointerException` ở nơi xa nguồn truy vấn.

### 3.2. Trả Optional

```java
Optional<Customer> findByTenantAndEmail(
    @Param("tenantId") long tenantId,
    @Param("email") String normalizedEmail
);
```

Trong cơ chế Mapper thông thường hỗ trợ `Optional`, MyBatis truy vấn một kết quả rồi biểu diễn kết quả vắng mặt bằng `Optional.empty()`.

```java
Optional<Customer> result = mapper.findByTenantAndEmail(
    7L,
    "demo@example.test"
);
```

Quy tắc số lượng vẫn giữ nguyên:

| Kết quả | Đối tượng nullable | Optional |
|---|---|---|
| Không có đối tượng | `null` | `Optional.empty()` |
| Có một đối tượng | `Customer` | `Optional.of(customer)` |
| Có nhiều đối tượng | Ngoại lệ | Ngoại lệ |

`Optional` giúp bên gọi thấy trạng thái vắng mặt trong chữ ký. Nó không thay thế ràng buộc duy nhất và không xử lý lỗi kết nối.

### 3.3. Không dùng đối tượng rỗng để giả làm “không tìm thấy”

Tránh một hợp đồng ngầm như:

```java
return customer == null ? new Customer() : customer;
```

Bên gọi khó biết một `Customer` có ID null là không tìm thấy, dữ liệu thiếu hay một đối tượng mới chưa lưu. Nếu ứng dụng cần trạng thái riêng, hãy thể hiện rõ bằng `Optional`, kết quả nghiệp vụ có cấu trúc hoặc ngoại lệ phù hợp ở service.

## 4. Danh sách rỗng là kết quả hợp lệ của truy vấn nhiều dòng

```java
List<Customer> findAllByTenant(@Param("tenantId") long tenantId);
```

Trong luồng SELECT danh sách thông thường của MyBatis, không có kết quả được biểu diễn bằng danh sách rỗng. Không nên yêu cầu bên gọi kiểm tra cả `null` và `isEmpty()` chỉ để xử lý một tập không có phần tử, trừ khi chính lớp ứng dụng hoặc mở rộng riêng đã thay đổi hợp đồng đó.

```java
List<Customer> customers = mapper.findAllByTenant(7L);
if (customers.isEmpty()) {
    // Không có khách hàng thuộc phạm vi tìm kiếm.
}
```

`List<Customer>` giữ được nhiều kết quả. Nó không tự loại trùng theo ID, email hoặc `equals()`.

Không chọn `Optional<List<Customer>>` chỉ để thể hiện không có phần tử. Danh sách rỗng thường đã biểu đạt đầy đủ trạng thái đó. Nếu còn một trạng thái nghiệp vụ khác như “nguồn dữ liệu chưa được cấp quyền”, cần mô hình hóa trạng thái đó một cách có chủ đích.

## 5. Kiểu nguyên thủy và truy vấn scalar cần thận trọng

### 5.1. Một SELECT không có dòng không tự trở thành số 0

```java
int findScore(@Param("id") long id);
```

Nếu statement SELECT không tạo ra kết quả và cơ chế truy vấn một kết quả trả null, Mapper không thể trả null cho kiểu nguyên thủy `int`. Thay vì tự biến thành 0, lời gọi có thể bị báo lỗi binding.

Nếu thiếu dữ liệu là hợp lệ, cân nhắc:

```java
Integer findScore(@Param("id") long id);
```

hoặc một hợp đồng Optional phù hợp với phiên bản và cách tích hợp đang dùng.

### 5.2. COUNT và các phép tổng hợp không giống nhau

```sql
SELECT COUNT(*)
FROM customers
WHERE tenant_id = ?
```

Không có khách hàng khớp điều kiện vẫn tạo một dòng kết quả có count bằng 0. Đây không phải “không có dòng kết quả”.

Trong khi đó:

```sql
SELECT MAX(score)
FROM customer_scores
WHERE tenant_id = ?
```

có thể trả một dòng chứa SQL NULL khi không có giá trị phù hợp. Nếu thêm `GROUP BY`, điều kiện không khớp có thể tạo không có nhóm, từ đó không có dòng trả về.

Không áp quy tắc “aggregate luôn trả 0” cho mọi câu lệnh.

### 5.3. Một dòng có cột NULL và không có dòng là hai trạng thái khác nhau

Nếu truy vấn chỉ trả một cột nullable, kết quả Java null có thể không phân biệt được hai tình huống:

```text
Không có bản ghi
Có bản ghi nhưng giá trị cột là NULL
```

`Optional<String>` cũng không tự giữ được sự phân biệt đó nếu kết quả scalar null được biểu diễn là empty.

Khi cần phân biệt, truy vấn một đối tượng có khóa định danh không null cùng giá trị nullable:

```sql
SELECT id, nickname
FROM customers
WHERE id = ?
```

Đối tượng có ID xác nhận bản ghi tồn tại; thuộc tính `nickname` riêng có thể null. Cần cấu hình ánh xạ phù hợp, thay vì dựa vào một scalar nullable để suy ra sự tồn tại.

## 6. Ví dụ hợp đồng 0..1 theo tenant và email

### 6.1. Định nghĩa tính duy nhất ở cơ sở dữ liệu

Ví dụ PostgreSQL:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email_normalized VARCHAR(255) NOT NULL,
    UNIQUE (tenant_id, email_normalized)
);
```

Tính duy nhất thuộc cặp `(tenant_id, email_normalized)`, không phải email trên toàn hệ thống. Hai tenant khác nhau có thể có cùng email theo hợp đồng này.

`email_normalized` là giá trị được chuẩn hóa theo chính sách đã thống nhất của ứng dụng. Không tự giả định mọi hệ thống đều có cùng quy tắc chuyển chữ hoa/thường, Unicode hoặc so sánh email. Điều kiện truy vấn và ràng buộc phải nhất quán với chính sách đó.

`NOT NULL` ở các cột khóa nghiệp vụ giúp tránh nhập nhằng về cách ràng buộc UNIQUE xử lý NULL, vốn cần được hiểu theo hệ quản trị cụ thể.

### 6.2. JavaBean

```java
package example;

public class Customer {
    private Long id;
    private Long tenantId;
    private String emailNormalized;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public String getEmailNormalized() { return emailNormalized; }
    public void setEmailNormalized(String emailNormalized) {
        this.emailNormalized = emailNormalized;
    }
}
```

### 6.3. Mapper interface

```java
package example;

import java.util.List;
import java.util.Optional;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Optional<Customer> findByTenantAndEmail(
        @Param("tenantId") long tenantId,
        @Param("email") String normalizedEmail
    );

    List<Customer> findAllByTenant(@Param("tenantId") long tenantId);
}
```

### 6.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="emailNormalized" column="email_normalized"/>
    </resultMap>

    <select id="findByTenantAndEmail" resultMap="customerResultMap">
        SELECT id, tenant_id, email_normalized
        FROM customers
        WHERE tenant_id = #{tenantId}
          AND email_normalized = #{email}
    </select>

    <select id="findAllByTenant" resultMap="customerResultMap">
        SELECT id, tenant_id, email_normalized
        FROM customers
        WHERE tenant_id = #{tenantId}
        ORDER BY id
    </select>
</mapper>
```

`resultMap` trỏ đến kiểu phần tử `Customer`, không phải `Optional<Customer>` hoặc `List<Customer>`. Mapper xử lý cấu trúc trả về bên ngoài kết quả được ánh xạ.

Không thêm `LIMIT 1` vào truy vấn duy nhất chỉ để tránh nhìn thấy lỗi trùng. Schema cùng điều kiện SQL phải bảo vệ và thể hiện đúng tính duy nhất trước.

## 7. Service chuyển “không tìm thấy” thành yêu cầu nghiệp vụ

Cùng một Mapper 0..1 có thể phục vụ hai nhu cầu:

- Màn hình tìm kiếm chấp nhận không có dữ liệu.
- Nghiệp vụ xử lý một khách hàng bắt buộc phải tồn tại trong phạm vi được phép truy cập.

Mapper không cần biết ngay sẽ trả HTTP 404, bỏ qua công việc hay yêu cầu tạo mới. Quyết định thuộc tầng ứng dụng.

Ví dụ ngoại lệ nghiệp vụ:

```java
package example;

public class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException() {
        super("Không tìm thấy khách hàng trong phạm vi yêu cầu");
    }
}
```

Service dùng MyBatis thuần:

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory factory;

    public CustomerService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public Customer requireByEmail(long authorizedTenantId,
                                   String normalizedEmail) {
        if (normalizedEmail == null || normalizedEmail.trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }

        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);
            return mapper.findByTenantAndEmail(
                authorizedTenantId,
                normalizedEmail
            ).orElseThrow(CustomerNotFoundException::new);
        }
    }
}
```

Giả sử factory đã được cấu hình và Mapper đã đăng ký. `authorizedTenantId` phải đến từ ngữ cảnh đã được kiểm tra quyền, không chỉ được tin vì người gọi đặt tên biến như vậy.

Ví dụ dùng đối tượng phẳng, không có quan hệ tải lười cần session mở sau khi trả kết quả. Nếu mở rộng ánh xạ, phải xem thêm vòng đời dữ liệu và session.

Service chỉ chuyển trạng thái empty thành lỗi không tìm thấy. Nó không bắt mọi ngoại lệ rồi gán cùng ý nghĩa. Kết quả trùng, timeout hoặc lỗi kết nối phải được xử lý theo loại vấn đề thực tế.

Với Spring Boot, có thể dùng Mapper được inject và cơ chế giao dịch do Spring quản lý. Không tự mở session như ví dụ thuần bên trong một đường tích hợp khác mà chưa xác định chủ thể quản lý tài nguyên.

## 8. Kết quả trùng có thể bắt nguồn từ đâu?

### 8.1. Điều kiện truy vấn thiếu một phần khóa nghiệp vụ

Nếu tính duy nhất là `(tenant_id, email_normalized)` nhưng SQL chỉ có:

```sql
WHERE email_normalized = ?
```

thì hai kết quả từ hai tenant không phải dữ liệu sai theo schema. Chính truy vấn đang thiếu phạm vi mà hợp đồng 0..1 yêu cầu.

Cách sửa là bổ sung điều kiện đúng và kiểm tra quyền, không phải thêm `DISTINCT` hoặc lấy ngẫu nhiên một tenant.

### 8.2. Schema chưa bảo vệ tính duy nhất

Một hệ thống cũ có thể chỉ kiểm tra trước khi INSERT mà không có UNIQUE. Hai yêu cầu đồng thời đều thấy chưa có email rồi cùng thêm dữ liệu.

```text
A kiểm tra → chưa có
B kiểm tra → chưa có
A thêm
B thêm
```

Kiểm tra đọc trước không tự loại bỏ khoảng đua. Ràng buộc ở cơ sở dữ liệu bảo vệ tại thời điểm ghi, bao gồm các nguồn ghi khác ngoài ứng dụng hiện tại.

Nếu cần bổ sung UNIQUE trên dữ liệu đã có, phải có quy trình nhận diện và xử lý bản ghi trùng trước khi áp dụng ràng buộc. Không tự xóa một bản ghi chỉ vì nó xuất hiện thứ hai trong một truy vấn.

### 8.3. JOIN nhân số dòng

Một khách hàng có ba nhãn tạo ba dòng khi JOIN:

```sql
SELECT c.id, c.tenant_id, c.email_normalized, t.tag_text
FROM customers c
LEFT JOIN customer_tags t ON t.customer_id = c.id
WHERE c.id = ?
```

Ba dòng vật lý không nhất thiết là ba khách hàng khác nhau. Cần xem mục tiêu ánh xạ là một đối tượng phẳng cho mỗi dòng hay một đối tượng cha chứa collection.

### 8.4. Điều kiện hoặc dữ liệu lịch sử chưa được mô hình hóa rõ

Ví dụ, bảng lưu nhiều phiên bản khách hàng nhưng truy vấn không lọc bản đang hiệu lực. Nếu nghiệp vụ yêu cầu bản hiện tại, cần mô hình trạng thái hoặc phiên bản cùng ràng buộc thích hợp. Nếu cần toàn bộ lịch sử, kiểu trả về danh sách có thể mới đúng.

“Có nhiều dòng” chỉ là triệu chứng; phải xác định nhiều dòng đó là hợp lệ hay vi phạm hợp đồng.

## 9. Số dòng SQL và số đối tượng ánh xạ có thể khác nhau

Khi truy vấn dùng nested result mapping, MyBatis có thể kết hợp nhiều dòng thành một đối tượng cha có collection. Vì vậy, quy tắc của truy vấn một kết quả phải được hiểu theo kết quả đã ánh xạ, không chỉ đếm dòng SQL thô.

Giả sử:

```java
public class CustomerWithTags {
    private Long id;
    private java.util.List<String> tags;
    // Có constructor phù hợp và getter/setter cho id, tags.
}
```

Result map minh họa:

```xml
<resultMap id="customerWithTagsMap" type="example.CustomerWithTags">
    <id property="id" column="customer_id"/>
    <collection property="tags" ofType="java.lang.String"
                notNullColumn="tag_text">
        <result column="tag_text"/>
    </collection>
</resultMap>
```

Truy vấn:

```xml
<select id="findWithTags" resultMap="customerWithTagsMap">
    SELECT c.id AS customer_id, t.tag_text
    FROM customers c
    LEFT JOIN customer_tags t ON t.customer_id = c.id
    WHERE c.id = #{id}
    ORDER BY t.tag_text
</select>
```

Ví dụ giả định bảng nhãn có `customer_id`, `tag_text` và dữ liệu được tổ chức phù hợp. Các alias cùng phần tử `<id>` giúp mô tả định danh đối tượng cha, để nhiều dòng nhãn của cùng khách hàng được gom theo cấu trúc cần thiết.

Nếu truy vấn ánh xạ ra một cha, phương thức trả một `CustomerWithTags` có thể phù hợp dù SQL tạo nhiều dòng. Nếu có hai cha khác nhau, hợp đồng một kết quả vẫn có thể bị vi phạm.

Không dùng nested result mapping như thủ thuật gộp những bản ghi khách hàng khác nhau nhưng trùng email. Định danh cha phải đúng; cấu hình ID sai có thể che mất dữ liệu hoặc ghép sai collection.

Khi phân trang hoặc giới hạn dòng trên JOIN, cần thêm thiết kế riêng: giới hạn dòng vật lý có thể cắt mất một phần collection của cha. Không thêm `LIMIT 1` vào ví dụ này nếu mục tiêu là đọc đủ nhãn.

## 10. LIMIT 1 chỉ đúng khi hợp đồng là chọn một kết quả

### 10.1. Cách che lỗi duy nhất

```sql
SELECT id, tenant_id, email_normalized
FROM customers
WHERE email_normalized = ?
LIMIT 1
```

Nếu kỳ vọng email duy nhất nhưng SQL thiếu tenant hoặc dữ liệu đã trùng, giới hạn này chỉ làm kết quả trùng không còn lộ ra trong lần gọi. Không có `ORDER BY`, bản ghi được chọn còn không có thứ tự nghiệp vụ rõ ràng.

### 10.2. Trường hợp chọn bản ghi mới nhất

Một hợp đồng khác là:

> Trong các lần đăng nhập của khách hàng, chọn lần mới nhất; nếu chưa đăng nhập thì trả empty.

Với PostgreSQL:

```sql
SELECT id, customer_id, occurred_at
FROM login_events
WHERE customer_id = ?
ORDER BY occurred_at DESC, id DESC
LIMIT 1
```

Ở đây nhiều sự kiện là hợp lệ. `LIMIT 1` thực hiện đúng yêu cầu chọn một sự kiện theo thứ tự. Cột `id` bổ sung tiêu chí phân định khi nhiều sự kiện có cùng thời điểm; schema cần xác định ý nghĩa và khả năng null của thời gian phù hợp.

Tên Mapper nên thể hiện sự lựa chọn, chẳng hạn `findLatestLogin`, thay vì một tên ngụ ý khóa dữ liệu vốn duy nhất.

## 11. DISTINCT, Set và Map không tự bảo vệ hợp đồng duy nhất

### 11.1. DISTINCT chỉ áp dụng cho các cột được chọn

```sql
SELECT DISTINCT c.id, c.tenant_id, c.email_normalized
FROM customers c
JOIN customer_tags t ON t.customer_id = c.id
WHERE t.tag_text IN (?, ?)
```

Nếu mục tiêu là một danh sách khách hàng có nhãn phù hợp, việc loại các dòng cha giống hệt do JOIN có thể hợp lý.

Tuy nhiên, hai khách hàng khác ID nhưng cùng email vẫn là hai dòng khác nhau. Thêm cột nhãn vào SELECT cũng có thể khiến các dòng không còn trùng theo phép DISTINCT.

Cần quyết định cấu trúc kết quả trước rồi viết SQL phù hợp, không thêm DISTINCT ở mọi nơi để làm ngoại lệ biến mất.

### 11.2. Set có thể che hoặc không che trùng theo equals/hashCode

Nếu chuyển kết quả sang `Set`, cách loại phần tử phụ thuộc `equals()` và `hashCode()` của đối tượng. Nó không mặc nhiên loại theo khóa nghiệp vụ trong cơ sở dữ liệu.

Dù Set làm số phần tử giảm, bạn vẫn cần biết vì sao đầu vào có nhiều dòng và phần tử nào đã bị coi là giống nhau. Không dùng việc đổi collection để né kiểm tra tính duy nhất.

### 11.3. Map có thể ghi đè theo khóa

Mapper trả Map theo `@MapKey` là cơ chế tạo tập kết quả được đánh khóa, khác với phương thức trả một bản ghi dạng Map.

Nếu nhiều đối tượng có cùng giá trị khóa map, kết quả có thể bị ghi đè theo cách thu thập. Một Map có một phần tử không chứng minh truy vấn chỉ trả một đối tượng ban đầu.

Nếu ứng dụng yêu cầu phát hiện khóa trùng khi dựng Map, hãy thiết kế bước kiểm tra hoặc phép thu thập có chính sách báo lỗi rõ ràng; không mặc định `@MapKey` thay thế UNIQUE.

## 12. Ranh giới giao dịch và dữ liệu cạnh tranh

Ngay cả khi truy vấn vừa trả một khách hàng, bản ghi đó có thể bị thay đổi hoặc xóa trước thao tác tiếp theo nếu không có thiết kế đồng thời phù hợp.

Ví dụ:

```text
A đọc thấy khách hàng
B xóa khách hàng và commit
A cập nhật theo ID → count 0
```

Do đó, sau khi tìm thấy, thao tác ghi vẫn phải kiểm tra điều kiện và số dòng ảnh hưởng theo hợp đồng. Khóa lạc quan, khóa hàng hoặc mức cô lập thích hợp được chọn tùy nghiệp vụ.

Tương tự, truy vấn kiểm tra “chưa có email” không cấp cho ứng dụng quyền chắc chắn INSERT thành công sau đó. UNIQUE vẫn có thể từ chối do một lần ghi cạnh tranh hợp lệ.

Không giữ giao dịch dài chỉ để tránh suy nghĩ về trường hợp thiếu dữ liệu. Giao dịch dài có thể tăng thời gian giữ tài nguyên và tranh chấp. Cần chọn cơ chế bảo vệ đúng bất biến đang cần bảo vệ.

Cache cũng có thể ảnh hưởng kết quả quan sát. Một kết quả vắng mặt hoặc có mặt từ cache không tự chứng minh trạng thái mới nhất của mọi nguồn ghi. Phép kiểm tra phải xác định session, cache và nguồn đọc liên quan.

## 13. Xử lý lỗi mà vẫn giữ thông tin cần thiết

### Trạng thái không tìm thấy

Service có thể trả empty, bỏ qua một công việc theo chính sách hoặc ném ngoại lệ nghiệp vụ. Tầng API quyết định phản hồi phù hợp với hợp đồng và chính sách truy cập.

Không trả chi tiết rằng dữ liệu nằm ở tenant khác chỉ để giải thích vì sao truy vấn trong tenant hiện tại không tìm thấy. Phản hồi cần tôn trọng phạm vi thông tin người gọi được phép biết.

### Vi phạm hợp đồng nhiều kết quả

Cần ghi nhận statement, nhãn ngữ cảnh và điều kiện tái hiện ở mức phù hợp. Tránh log nguyên dữ liệu cá nhân hoặc toàn bộ email nếu không cần thiết.

Có thể chuyển lỗi thành một ngoại lệ ứng dụng mô tả vấn đề toàn vẹn hoặc truy vấn, nhưng giữ nguyên nguyên nhân để chẩn đoán. Không trả kết quả bất kỳ rồi coi thao tác thành công.

### Sự cố thực thi

Timeout, mất kết nối hoặc lỗi SQL cần được xử lý theo loại lỗi vận hành. Nếu thử lại, phải xét tính chất thao tác và chính sách đã xác định. Không biến chúng thành trạng thái không tồn tại.

Trong MyBatis–Spring, ngoại lệ có thể được tích hợp chuyển đổi. Khi viết xử lý lỗi theo loại, kiểm tra lớp ngoại lệ ở đúng ranh giới sử dụng thay vì chỉ dựa vào tên ngoại lệ core được đọc trong một ví dụ thuần.

## 14. Kiểm thử hợp đồng số lượng kết quả

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Không có bản ghi cho khóa tìm kiếm | Null hoặc Optional.empty theo chữ ký đã chọn |
| Có đúng một bản ghi | Đối tượng đúng ID, đúng tenant và đúng giá trị |
| Có nhiều kết quả ánh xạ ở truy vấn một kết quả | Báo vi phạm hợp đồng, không trả phần tử đầu |
| Danh sách không có phần tử | List rỗng theo hợp đồng thông thường |
| Cột scalar có SQL NULL | Phân biệt với dữ liệu vắng mặt nếu nghiệp vụ cần |
| Email giống nhau ở hai tenant | Truy vấn có tenant trả đúng phạm vi |
| JOIN một cha với nhiều con | Đủ collection, không nhân cha hoặc gộp sai cha |
| Truy vấn chọn mới nhất có thời điểm bằng nhau | Thứ tự phụ bảo đảm lựa chọn đúng hợp đồng |
| Ghi đồng thời cùng khóa duy nhất | Ràng buộc ngăn dữ liệu vi phạm |
| Mất kết nối hoặc SQL lỗi | Không bị chuyển thành not found |

Nếu schema đã có UNIQUE cho khóa nghiệp vụ, không cần phá ràng buộc đó trong database dùng chung chỉ để tạo test trùng. Có thể kiểm thử nhiều kết quả bằng một truy vấn hợp lệ có điều kiện rộng hơn trên dữ liệu riêng, hoặc bằng fixture/môi trường dành riêng cho trường hợp dữ liệu cũ chưa có ràng buộc.

Để kiểm tra hợp đồng cụ thể của truy vấn theo email, nên có bằng chứng riêng rằng điều kiện SQL và ràng buộc duy nhất khớp nhau. Mock Mapper trả empty giúp kiểm thử nhánh service, nhưng không chứng minh SQL đúng tenant, `resultMap` đúng hoặc ràng buộc hoạt động khi có cạnh tranh.

Kiểm thử trên hệ quản trị mục tiêu quan trọng với ngữ nghĩa NULL, phép so sánh chuỗi, collation, thứ tự và cú pháp giới hạn kết quả.

## 15. Những nhầm lẫn cần tránh

**“Optional tự xử lý dữ liệu trùng.”** Optional biểu đạt khả năng vắng mặt, không chọn một đối tượng trong nhiều kết quả.

**“Không tìm thấy luôn là lỗi.”** Điều này phụ thuộc nghiệp vụ. Một tìm kiếm có thể trả rỗng hợp lệ, trong khi một lệnh xử lý theo ID bắt buộc có thể cần báo lỗi.

**“List trả nhiều dòng thì dữ liệu bị trùng.”** Nhiều kết quả có thể là đúng hợp đồng. Cần xác định đơn vị kết quả và khóa định danh.

**“Có UNIQUE thì truy vấn một kết quả không thể trả nhiều.”** SQL có thể thiếu một phần khóa, JOIN có thể nhân dòng hoặc truy vấn có thể không thực sự dùng điều kiện mà bạn tưởng.

**“Đổi sang Map hoặc Set sẽ sửa tính duy nhất.”** Các cấu trúc này có chính sách thu thập riêng và có thể che mất kết quả, không thay thế thiết kế schema.

**“Thêm LIMIT 1 là cách xử lý TooManyResultsException.”** Chỉ đúng khi hợp đồng thật sự là chọn một bản ghi theo thứ tự được định nghĩa. Với hợp đồng duy nhất, cần tìm nguyên nhân nhiều kết quả.

## 16. Tự kiểm tra

1. Mapper trả `Optional<Customer>` có nhận hai khách hàng rồi chọn một không?
2. Vì sao một SELECT trả scalar nullable có thể không phân biệt được không có dòng với một dòng có NULL?
3. Ràng buộc duy nhất là `(tenant_id, email_normalized)`. SQL chỉ lọc email có hợp đồng 0..1 không?
4. JOIN tạo ba dòng cho một khách hàng. Điều đó có luôn gây `TooManyResultsException` không?
5. Khi nào `ORDER BY ... LIMIT 1` là đúng thiết kế?
6. Vì sao không nên bắt lỗi mất kết nối rồi trả `Optional.empty()`?
7. Một Map có một khóa có chứng minh dữ liệu đầu vào chỉ có một đối tượng không?

### Gợi ý trả lời

1. Không. Truy vấn một kết quả vẫn có thể báo lỗi khi có nhiều kết quả ánh xạ.
2. Cả hai có thể trở thành Java null. Nếu cần phân biệt, truy vấn đối tượng có định danh cùng cột nullable.
3. Không được bảo đảm. Nhiều tenant có thể có cùng email hợp lệ theo schema.
4. Không luôn. Nested result mapping có thể gom nhiều dòng thành một đối tượng cha; phải xem cấu trúc ánh xạ thực tế.
5. Khi yêu cầu là chọn một bản ghi theo tiêu chí, như sự kiện mới nhất, và thứ tự phân định được thiết kế rõ.
6. Vì lỗi thực thi không chứng minh dữ liệu vắng mặt; việc chuyển đổi đó làm sai hợp đồng và che sự cố.
7. Không. Những đối tượng có khóa trùng có thể đã ghi đè nhau trong quá trình thu thập.

Hợp đồng truy vấn rõ ràng phải nói được số lượng kết quả mong đợi, cách biểu diễn vắng mặt và cách xử lý khi số lượng vượt kỳ vọng. Kiểu trả về Java, điều kiện SQL, ánh xạ kết quả và ràng buộc cơ sở dữ liệu cần cùng thể hiện một quy tắc để ứng dụng xử lý dữ liệu nhất quán.