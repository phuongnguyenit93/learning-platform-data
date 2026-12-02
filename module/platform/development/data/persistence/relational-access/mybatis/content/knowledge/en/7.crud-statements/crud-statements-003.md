# Đọc theo khóa và trả về trường hợp không có dữ liệu

## 1. Đọc theo khóa là truy vấn không quá một kết quả

Một thao tác CRUD thường gặp là lấy một đối tượng bằng khóa của nó: khách hàng theo ID, đơn hàng theo mã hoặc cấu hình theo một khóa nghiệp vụ duy nhất.

Trong chương **Câu lệnh CRUD** của module **MYBATIS**, thao tác này cần được thiết kế ở cả hai phía:

- SQL phải xác định đúng đối tượng, dựa trên một khóa và những điều kiện hiển thị liên quan.
- Kiểu trả về phải thể hiện được trường hợp không có kết quả phù hợp.

Khóa chính bảo đảm không có hai hàng cùng khóa, nhưng không bảo đảm hàng ứng với khóa đầu vào luôn tồn tại. Vì vậy, hợp đồng dữ liệu thông thường của truy vấn theo khóa là **0–1 kết quả**.

MyBatis cho phép ứng dụng Java chủ động viết SQL và ánh xạ tham số, kết quả về object. Ứng dụng cần quyết định rõ “không tìm thấy” là một kết quả bình thường, một lỗi nghiệp vụ hay một nhánh xử lý khác.

## 2. Ba trạng thái phải phân biệt

| Trạng thái | Ý nghĩa | Cách xử lý điển hình |
| --- | --- | --- |
| Có một kết quả | Hàng thỏa khóa và các điều kiện truy vấn | Trả object đã ánh xạ |
| Không có kết quả | Không hàng nào thỏa toàn bộ điều kiện | Trả null/Optional rỗng rồi áp dụng quy tắc nghiệp vụ |
| Không thực hiện được truy vấn | Lỗi kết nối, SQL, binding, ánh xạ hoặc hệ thống | Giữ lỗi để tầng phù hợp xử lý, không giả thành không tìm thấy |

Ngoài ra, nếu truy vấn được thiết kế cho một kết quả nhưng MyBatis tạo ra nhiều object kết quả, đó là lỗi hợp đồng cardinality. Không chọn ngẫu nhiên một object để biến nó thành thành công.

```mermaid
flowchart TD
    A[Nhận khóa đầu vào] --> B[Kiểm tra hợp đồng khóa]
    B --> C[Thực thi statement đọc theo khóa]
    C --> D{Kết quả thực thi?}
    D -->|Một object| E[Trả dữ liệu]
    D -->|Không có object| F[Trả Optional rỗng hoặc null]
    D -->|Lỗi| G[Truyền lỗi thực thi]
    D -->|Nhiều object ngoài hợp đồng| H[Bộc lộ lỗi truy vấn hoặc ánh xạ]
    F --> I[Tầng nghiệp vụ quyết định nhánh xử lý]
```

## 3. SQL phải dùng đầy đủ khóa cần thiết

### 3.1. Khóa đơn

Nếu bảng có khóa chính là `id`:

```sql
SELECT id, email, display_name
FROM customer
WHERE id = ?
```

Điều kiện này chọn không quá một hàng của bảng đó. Trong Mapper XML, giá trị được gán bằng placeholder:

```xml
WHERE id = #{id, jdbcType=BIGINT}
```

Không nối trực tiếp ID hoặc chuỗi người dùng vào SQL. `#{...}` biểu diễn một giá trị tham số, không phải một đoạn cú pháp SQL tùy ý.

### 3.2. Khóa ghép

Trong hệ thống nhiều tenant, ID có thể chỉ duy nhất bên trong từng tenant. Nếu khóa chính là `(tenant_id, id)`, chỉ lọc `id` là chưa đủ.

```sql
SELECT tenant_id, id, email, display_name
FROM customer
WHERE tenant_id = ?
  AND id = ?
```

Hai hàng cùng `id=101` ở hai tenant khác nhau là dữ liệu hợp lệ trong schema này. Đổi kiểu trả về sang một object không làm câu SQL thiếu tenant trở nên đúng.

### 3.3. Khóa nghiệp vụ phải có ràng buộc tương ứng

Một phương thức tìm theo email chỉ có hợp đồng 0–1 đáng tin cậy nếu phạm vi email thực sự duy nhất theo thiết kế, chẳng hạn unique trong mỗi tenant.

Một lần chạy trên dữ liệu ít chưa đủ chứng minh tính duy nhất. Đặt ràng buộc phù hợp ở cơ sở dữ liệu để hợp đồng được duy trì cả khi có nhiều luồng ghi đồng thời.

## 4. Hai cách biểu diễn không có dữ liệu

### 4.1. Trả object nullable

```java
Customer findById(@Param("id") long id);
```

Với đường truy vấn một object thông thường của MyBatis:

- Có một object thì trả object đó.
- Không có object thì trả null.
- Có nhiều object thì phát sinh lỗi như TooManyResultsException.

Caller cần kiểm tra null trước khi dùng:

```java
Customer customer = mapper.findById(101L);
if (customer == null) {
    return;
}
System.out.println(customer.getEmail());
```

Đây là lựa chọn hợp lệ khi quy ước của dự án sử dụng null để biểu diễn không tìm thấy và caller tuân thủ quy ước đó.

### 4.2. Trả Optional

```java
Optional<Customer> findById(@Param("id") long id);
```

Trong MyBatis 3 có hỗ trợ Optional cho Mapper, không có kết quả được biểu diễn bằng `Optional.empty()`, còn có một object được bọc trong Optional.

XML vẫn ánh xạ Customer, không đặt resultType thành Optional. Optional là cách thể hiện khả năng vắng mặt ở ranh giới Java.

```java
Optional<Customer> result = mapper.findById(101L);
result.ifPresent(customer -> System.out.println(customer.getEmail()));
```

Nếu nghiệp vụ yêu cầu đối tượng phải tồn tại:

```java
Customer customer = mapper.findById(101L)
    .orElseThrow(() -> new IllegalStateException("Không tìm thấy khách hàng"));
```

Hai chữ ký ở trên là các phương án thay thế. Không thể khai báo cả hai trong cùng interface chỉ khác kiểu trả về.

### 4.3. Optional không che lỗi nhiều kết quả

Optional thể hiện 0–1, không có nghĩa MyBatis tự lấy phần tử đầu nếu SQL trả nhiều object. Nếu điều kiện không duy nhất hoặc join tạo hình dạng kết quả sai, phải sửa truy vấn/ánh xạ hoặc đổi hợp đồng thực sự sang danh sách.

## 5. Ví dụ: đọc khách hàng theo tenant và ID

### 5.1. Quy tắc của ví dụ

Truy vấn chỉ trả khách hàng chưa xóa mềm trong tenant được chỉ định. Trường hợp vắng mặt có thể là:

- Khóa chưa từng tồn tại.
- ID tồn tại nhưng thuộc tenant khác.
- Hàng đã được đánh dấu xóa mềm.

Tất cả đều là “không có kết quả phù hợp với truy vấn”, chứ không nhất thiết chứng minh không có một hàng vật lý nào với ID đó trong toàn cơ sở dữ liệu.

Tenant đầu vào phải được lấy từ ngữ cảnh có quyền phù hợp trong ứng dụng thật. Điều kiện SQL không tự xác thực quyền của caller.

### 5.2. Schema và fixture

```sql
CREATE TABLE customer (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(100),
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, email)
);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (7, 101, 'lan@example.test', 'Lan Nguyễn', FALSE);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (8, 101, 'mai@example.test', 'Mai Trần', FALSE);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (7, 102, 'an@example.test', NULL, FALSE);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (7, 103, 'old@example.test', 'Khách hàng cũ', TRUE);
```

Ví dụ sử dụng SQL cơ bản có BOOLEAN như H2 hoặc PostgreSQL. Với hệ quản trị biểu diễn boolean khác, điều chỉnh kiểu cột và biểu thức theo driver/schema thực tế.

Bảng kỳ vọng:

| Tenant | ID | Kết quả |
| --- | --- | --- |
| 7 | 101 | Khách hàng Lan |
| 8 | 101 | Khách hàng Mai |
| 7 | 102 | Có khách hàng, nhưng displayName null |
| 7 | 103 | Optional rỗng do đã xóa mềm |
| 7 | 999 | Optional rỗng do không có hàng phù hợp |
| 9 | 101 | Optional rỗng trong tenant 9 |

### 5.3. Đối tượng kết quả

```java
package com.example.domain;

public class Customer {
    private Long tenantId;
    private Long id;
    private String email;
    private String displayName;

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
}
```

Đối tượng chứa khóa không-null khi hàng tồn tại. Điều này cũng làm ví dụ phân biệt rõ hàng có tên null với việc không có khách hàng.

### 5.4. Mapper interface

```java
package com.example.persistence;

import java.util.Optional;
import com.example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Optional<Customer> findVisibleByKey(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );
}
```

Tên phương thức nhắc tới phạm vi “visible” để người dùng Mapper biết đây không phải truy vấn mọi hàng vật lý, kể cả hàng đã xóa mềm.

### 5.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="customerResult" type="com.example.domain.Customer">
    <id property="tenantId" column="tenant_id"/>
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="displayName" column="display_name"/>
  </resultMap>

  <select id="findVisibleByKey" resultMap="customerResult">
    SELECT tenant_id, id, email, display_name
    FROM customer
    WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
      AND id = #{customerId, jdbcType=BIGINT}
      AND deleted = FALSE
  </select>
</mapper>
```

ResultMap mô tả Customer, còn Optional được xử lý ở ranh giới Mapper. Hai annotation `@Param` giữ tên XML tường minh và không phụ thuộc vào việc compiler lưu tên biến Java.

Truy vấn chọn rõ các cột cần dùng, bao gồm toàn bộ khóa. Không cần `LIMIT 1` vì khóa chính đã giới hạn không quá một hàng của bảng này.

## 6. Nạp Mapper và gọi truy vấn trong MyBatis thuần

Đăng ký XML trong cấu hình:

```xml
<mappers>
  <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

Giả định `mybatis-config.xml` còn có data source và transaction manager phù hợp, các phụ thuộc MyBatis/JDBC driver đã có và schema được chuẩn bị trong cơ sở dữ liệu kiểm tra.

Mã dựng factory có thể dùng:

```java
SqlSessionFactory factory;
try (InputStream input =
        Resources.getResourceAsStream("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder().build(input);
}
```

`InputStream` thuộc `java.io`, `Resources` thuộc `org.apache.ibatis.io`, còn các kiểu factory/phiên thuộc `org.apache.ibatis.session`.

Lời gọi đọc giữ phiên ngắn hạn:

```java
Optional<Customer> result;
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    result = mapper.findVisibleByKey(7L, 101L);
}

if (result.isPresent()) {
    Customer customer = result.get();
    System.out.println(customer.getDisplayName());
} else {
    System.out.println("Không có khách hàng phù hợp");
}
```

Ví dụ trả một object phẳng đã được nạp đầy đủ, nên caller có thể dùng các thuộc tính đó sau khi phiên đóng. Nếu object có quan hệ lazy hoặc kết quả cần đọc dần, phải xem xét vòng đời riêng thay vì áp dụng máy móc mẫu này.

Đây là truy vấn chỉ đọc thông thường; không cần commit sau mọi lần tra cứu chỉ để nhận object. Truy vấn khóa hoặc đọc có tác dụng thay đổi dữ liệu là trường hợp khác cần ranh giới giao dịch phù hợp.

## 7. Đặt quy tắc “bắt buộc tồn tại” ở tầng nghiệp vụ

Mapper trả Optional rỗng giúp tầng trên chủ động quyết định. Có nơi cần hiển thị “chưa có”, nơi khác phải dừng công việc.

Ví dụ ngoại lệ nghiệp vụ:

```java
package com.example.service;

public class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException(long tenantId, long customerId) {
        super("Không tìm thấy khách hàng trong phạm vi yêu cầu: tenantId="
            + tenantId + ", customerId=" + customerId);
    }
}
```

Service MyBatis thuần:

```java
package com.example.service;

import java.util.Objects;
import java.util.Optional;
import com.example.domain.Customer;
import com.example.persistence.CustomerMapper;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerReader {
    private final SqlSessionFactory factory;

    public CustomerReader(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public Optional<Customer> findVisible(long tenantId, long customerId) {
        validateKey(tenantId, customerId);
        try (SqlSession session = factory.openSession()) {
            return session.getMapper(CustomerMapper.class)
                .findVisibleByKey(tenantId, customerId);
        }
    }

    public Customer requireVisible(long tenantId, long customerId) {
        return findVisible(tenantId, customerId)
            .orElseThrow(() ->
                new CustomerNotFoundException(tenantId, customerId));
    }

    private static void validateKey(long tenantId, long customerId) {
        if (tenantId <= 0 || customerId <= 0) {
            throw new IllegalArgumentException("Khóa phải là số dương");
        }
    }
}
```

Điều kiện khóa dương là quy ước đầu vào của ví dụ, không phải một quy tắc tự động của MyBatis cho mọi ID số. Nếu miền dữ liệu cho phép 0, số âm hoặc khóa chuỗi, phải kiểm tra theo hợp đồng tương ứng.

`findVisible` dành cho caller chấp nhận vắng mặt. `requireVisible` dành cho công việc không thể tiếp tục khi thiếu khách hàng. Cả hai dùng cùng một truy vấn, giữ quy tắc SQL ở một nơi.

Nếu ID đầu vào là Long có thể null, kiểm tra null trước khi unbox sang long. Không để NullPointerException do unboxing bị nhầm thành một kết quả “không tìm thấy”.

## 8. Không tạo object giả để thay kết quả thiếu

Một cách xử lý dễ gây lỗi là:

```java
Customer customer = mapper.findById(999L);
if (customer == null) {
    customer = new Customer();
}
```

Object trống có thể bị tầng sau hiểu là khách hàng có thật nhưng chưa đủ dữ liệu. Các ID null, email null hoặc giá trị mặc định sẽ xuất hiện muộn, làm nguyên nhân khó tìm hơn.

Nếu giao diện cần một trạng thái hiển thị mặc định, biểu diễn trạng thái đó ở tầng phù hợp. Không tự tạo entity giả để làm mất thông tin rằng truy vấn không tìm thấy dữ liệu.

Tương tự, trả một Optional rỗng trong `catch (Exception)` cho mọi lỗi là sai ngữ nghĩa:

```java
// Mẫu sai: lỗi thực thi bị biến thành vắng mặt.
try {
    return mapper.findVisibleByKey(tenantId, customerId);
} catch (Exception failure) {
    return Optional.empty();
}
```

Nếu mất kết nối hoặc SQL lỗi, caller cần biết việc đọc thất bại. Biến lỗi thành “không có khách hàng” có thể khiến ứng dụng tạo dữ liệu trùng, hiển thị sai hoặc bỏ qua một công việc đáng lẽ phải thử lại theo chính sách.

## 9. Không có hàng khác với một cột có giá trị NULL

Với dữ liệu mẫu:

- `(7, 102)` có một hàng và có ID/email, nhưng `display_name` là SQL NULL.
- `(7, 999)` không có hàng phù hợp.

Mapper trả cả Customer giúp phân biệt hai trường hợp:

```java
Optional<Customer> result = mapper.findVisibleByKey(7L, 102L);
if (result.isPresent()) {
    Customer customer = result.get();
    // customer tồn tại; displayName có thể null.
    System.out.println(customer.getId());
}
```

Nếu chỉ viết truy vấn lấy một cột nullable:

```java
String findDisplayNameByKey(...);
```

thì null có thể biểu diễn cả “không có hàng” lẫn “có hàng nhưng cột tên null”, tùy đường ánh xạ tương ứng. `Optional<String>` cũng không tự bảo toàn sự khác nhau giữa hai tình huống khi giá trị được ánh xạ là null.

Khi nghiệp vụ cần phân biệt sự tồn tại của hàng, trả một projection có khóa hoặc một object đủ thông tin. Không dùng một cột nullable làm bằng chứng duy nhất về sự tồn tại.

Với resultMap phức tạp, hành vi cho một hàng mà mọi giá trị được ánh xạ đều null còn chịu các thiết lập về tạo object rỗng. Ví dụ theo khóa nên chọn ít nhất khóa không-null và kiểm tra trên dữ liệu thực tế để tránh mơ hồ đó.

## 10. Đọc theo khóa không nên làm hai truy vấn không cần thiết

Một mẫu thường thấy:

```text
SELECT COUNT(*) theo khóa
nếu count > 0:
    SELECT dữ liệu theo khóa
```

Nếu mục tiêu là lấy Customer, truy vấn trả Optional đã cho biết cả dữ liệu lẫn khả năng vắng mặt. Thêm COUNT làm tăng số lần truy cập và không tạo bảo đảm rằng hàng vẫn tồn tại giữa hai câu SQL trong mọi mức cô lập.

Nếu chỉ cần câu trả lời có tồn tại hay không, có thể thiết kế truy vấn tồn tại riêng phù hợp hệ quản trị. Nhưng đừng thực hiện một phép kiểm tra tồn tại chỉ để ngay sau đó lấy lại cùng object mà không có yêu cầu rõ ràng.

Tương tự, không lấy toàn bộ danh sách rồi gọi phần tử đầu để giả lập truy vấn theo khóa. SQL phải thể hiện đúng điều kiện, còn hợp đồng một kết quả giúp bộc lộ sai sót khi có nhiều object ngoài dự kiến.

## 11. Đọc trước rồi ghi sau vẫn có thể gặp cạnh tranh

Một truy vấn tìm thấy khách hàng không bảo đảm khách hàng đó sẽ giữ nguyên trạng thái tới lúc một câu ghi sau đó chạy. Một giao dịch khác có thể cập nhật, xóa mềm hoặc xóa hàng giữa các bước tùy isolation và khóa đang dùng.

Các hệ quả cần xét:

- Câu UPDATE sau khi đọc vẫn phải có điều kiện đúng và kiểm tra kết quả theo hợp đồng của driver/statement.
- Nếu dùng optimistic locking, đưa version hoặc trạng thái kỳ vọng vào điều kiện ghi.
- Nếu cần khóa hàng, chọn `SELECT ... FOR UPDATE` theo hệ quản trị và giữ trong ranh giới giao dịch thích hợp.
- Không giả định truy vấn khóa luôn khóa được sự vắng mặt của một hàng theo cùng cách ở mọi cơ sở dữ liệu.

Một mẫu khác có rủi ro là “không thấy thì insert”. Hai luồng có thể cùng nhận kết quả vắng mặt rồi cùng thử tạo hàng. Cần ràng buộc unique và cách xử lý cạnh tranh hoặc upsert phù hợp; Optional rỗng không phải một khóa đồng bộ.

Bài học tập trung vào đọc theo khóa. Các lựa chọn khóa và ghi có điều kiện cần được thiết kế theo nghiệp vụ, không thêm FOR UPDATE vào mọi truy vấn chỉ để tránh phải xác định ranh giới.

## 12. Cache ảnh hưởng cách quan sát trường hợp vắng mặt

Trong cùng một phiên có local cache SESSION, MyBatis có thể dùng lại kết quả của truy vấn cùng khóa và cùng thông tin thực thi. Kết quả rỗng cũng có thể được tái sử dụng trong cơ chế cache tương ứng.

Ví dụ một phiên đọc chưa thấy khách hàng, trong khi một kết nối khác vừa tạo khách hàng đó. Gọi lại Mapper trong phiên cũ không nên được hiểu mặc định là đã đọc mới từ database.

Để chẩn đoán, xác định:

1. Local cache có phục vụ kết quả không.
2. Namespace có cache cấp hai và statement có sử dụng nó không.
3. Giao dịch cơ sở dữ liệu có snapshot khiến lần đọc mới vẫn thấy trạng thái cũ không.

`session.clearCache()` chỉ xóa local cache, không đổi isolation và không xóa mọi cache cấp hai. Mở phiên mới giúp tách local cache nhưng vẫn cần xét các lớp còn lại.

Khi kiểm thử “tạo xong thì đọc thấy”, hoàn tất giao dịch tạo và dùng phạm vi xác minh phù hợp. Đừng coi một object trong cùng phiên là bằng chứng rằng dữ liệu đã được commit và có thể đọc từ giao dịch khác.

## 13. Khi có JOIN, kiểm tra số object gốc

Một SELECT theo khóa có thể được mở rộng bằng join để lấy quan hệ con. Nếu một khách hàng có nhiều đơn hàng, SQL có thể trả nhiều hàng dù chỉ có một khách hàng gốc.

Khi đó có hai thiết kế khác nhau:

- Trả Customer với collection đơn hàng, dùng resultMap phù hợp để MyBatis lắp nhiều hàng thành một object gốc.
- Trả danh sách projection phẳng nếu caller thực sự muốn từng hàng join.

Không chọn một hàng ngẫu nhiên hoặc thêm DISTINCT chỉ để làm phương thức một object chạy qua. Cần hiểu số hàng SQL và số object sau ánh xạ không luôn giống nhau.

Với luồng đọc theo khóa tối thiểu, nên hoàn tất truy vấn một bảng trước. Sau đó mở rộng quan hệ và kiểm tra riêng việc định danh `<id>`, collection và cardinality.

## 14. Tích hợp Spring Boot và tầng trả kết quả

Trong ứng dụng dùng MyBatis–Spring, service thường inject Mapper do framework quản lý thay vì tự mở phiên như ví dụ Java thuần.

```java
@Service
public class CustomerQueryService {
    private final CustomerMapper mapper;

    public CustomerQueryService(CustomerMapper mapper) {
        this.mapper = mapper;
    }

    public Optional<Customer> findVisible(long tenantId, long customerId) {
        return mapper.findVisibleByKey(tenantId, customerId);
    }
}
```

Đoạn trích giả định Mapper được quét và gắn đúng factory/data source. Áp dụng kiểm tra đầu vào và ranh giới giao dịch theo quy ước dự án, nhất là nếu truy vấn có quan hệ lazy hoặc nằm trong một công việc nhiều bước.

Nếu đây là một API HTTP, tầng giao tiếp có thể chuyển kết quả vắng mặt thành phản hồi phù hợp, chẳng hạn 404 cho tài nguyên không được tìm thấy theo hợp đồng API. Quyết định đó không nằm trong SQL Mapper và phải thống nhất với cách ứng dụng xử lý quyền truy cập, xóa mềm và thông tin được phép công bố.

Không bắt mọi ngoại lệ truy vấn để trả phản hồi “không tìm thấy”. Lỗi thực thi cần được xử lý riêng với trường hợp truy vấn hợp lệ nhưng không có dữ liệu.

## 15. Kiểm chứng bằng fixture có khả năng phát hiện sai phạm vi

Các tình huống cần kiểm tra cho Mapper ví dụ:

| Trường hợp | Điều phải khẳng định |
| --- | --- |
| Khóa `(7,101)` | Có Customer, ID/tenant/email và tên khớp Lan |
| Khóa `(8,101)` | Có Customer của tenant 8, không lẫn dữ liệu tenant 7 |
| Khóa không tồn tại | Optional rỗng, không tạo object giả |
| Khóa đã xóa mềm | Optional rỗng theo điều kiện visible |
| Tên hiển thị null | Customer vẫn tồn tại, riêng displayName null |
| Đầu vào không hợp lệ | Bị từ chối theo hợp đồng đầu vào trước khi truy vấn nếu service quy định |
| SQL hoặc data source lỗi | Lỗi được bộc lộ, không chuyển thành Optional rỗng |

Một đoạn kiểm tra kết quả có thể là:

```java
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    Customer lan = mapper.findVisibleByKey(7L, 101L)
        .orElseThrow(() -> new IllegalStateException("Thiếu Lan trong fixture"));
    if (!"lan@example.test".equals(lan.getEmail())) {
        throw new IllegalStateException("Sai khách hàng theo khóa");
    }

    Customer an = mapper.findVisibleByKey(7L, 102L)
        .orElseThrow(() -> new IllegalStateException("Thiếu An trong fixture"));
    if (an.getDisplayName() != null) {
        throw new IllegalStateException("Tên của An phải null");
    }

    if (mapper.findVisibleByKey(7L, 103L).isPresent()
            || mapper.findVisibleByKey(7L, 999L).isPresent()
            || mapper.findVisibleByKey(9L, 101L).isPresent()) {
        throw new IllegalStateException("Sai hợp đồng không có dữ liệu");
    }
}
```

Để kiểm tra trường hợp trả nhiều object, dùng một truy vấn cố ý có điều kiện không duy nhất trong môi trường kiểm tra. Không phá ràng buộc khóa chính của bảng thật để tạo hai hàng cùng khóa rồi coi đó là fixture bình thường.

Với kiểm thử tích hợp, quản lý dữ liệu và giao dịch rõ ràng để mỗi trường hợp có trạng thái ban đầu biết trước. Mock Mapper trả Optional rỗng chỉ kiểm tra logic của caller, không chứng minh SQL theo khóa hoặc ánh xạ MyBatis đã đúng.

## 16. Các lỗi thiết kế thường gặp

| Mẫu thiết kế | Vấn đề | Cách sửa theo hợp đồng |
| --- | --- | --- |
| Trả Customer nhưng caller không xử lý null | Lỗi xuất hiện muộn khi gọi getter | Kiểm tra vắng mặt hoặc dùng Optional nhất quán |
| Dùng primitive cho kết quả có thể thiếu | Không biểu diễn được null | Dùng wrapper/object hoặc kiểu mô tả vắng mặt phù hợp |
| Chọn một cột nullable để suy ra tồn tại | Nhầm cột null với không có hàng | Trả projection có khóa không-null |
| Bắt mọi Exception rồi trả empty | Che lỗi hệ thống thành dữ liệu thiếu | Tách lỗi thực thi khỏi kết quả vắng mặt |
| Thêm LIMIT 1 vào truy vấn thiếu khóa | Che lỗi cardinality và phạm vi | Bổ sung đầy đủ khóa hoặc đổi hợp đồng truy vấn |
| Tạo object rỗng khi không có hàng | Mất thông tin vắng mặt | Giữ null/Optional hoặc lỗi nghiệp vụ rõ ràng |
| Bỏ tenant hoặc điều kiện xóa mềm | Đọc sai phạm vi dữ liệu | Thể hiện đầy đủ điều kiện trong SQL |
| COUNT rồi SELECT chỉ để lấy object | Thêm truy vấn và vẫn có thể có cạnh tranh | Đọc trực tiếp theo hợp đồng 0–1 |

Với truy vấn tổng hợp như COUNT hoặc SUM, “không có hàng nguồn” còn có ngữ nghĩa khác với truy vấn entity theo khóa. Không áp dụng máy móc cách diễn giải null của truy vấn entity cho mọi loại SQL.

## 17. Bài tập củng cố

### Bài tập 1: Đọc khóa ghép

Bảng có khóa `(tenant_id, id)`, hai tenant cùng có ID 101. Phương thức trả một Customer nhưng SQL chỉ lọc id có đáp ứng hợp đồng đọc theo khóa không?

**Gợi ý:** không. Thiếu một phần khóa; kiểu trả về không sửa được điều kiện SQL.

### Bài tập 2: Hiểu Optional rỗng

Trong Mapper visible, ID 103 có một hàng vật lý nhưng đã xóa mềm. Optional rỗng có đồng nghĩa hàng không tồn tại trong toàn bộ bảng không?

**Gợi ý:** không. Nó chỉ cho biết không có kết quả thỏa toàn bộ điều kiện truy vấn visible.

### Bài tập 3: Phân biệt null

Tìm `(7,102)` và `(7,999)` có gì khác trong dữ liệu trả về?

**Gợi ý:** trường hợp đầu có object Customer với tên null; trường hợp sau không có object trong Optional.

### Bài tập 4: Xử lý lỗi database

Vì sao mất kết nối không nên được chuyển thành Optional.empty trong repository?

**Gợi ý:** hệ thống chưa xác nhận dữ liệu vắng mặt, mà chưa đọc được dữ liệu. Hai trạng thái dẫn tới quyết định nghiệp vụ và chính sách phục hồi khác nhau.

### Bài tập 5: Kiểm tra tồn tại trước khi tạo

Hai luồng cùng nhận Optional rỗng rồi cùng insert một khóa nghiệp vụ. Optional có bảo đảm chỉ một luồng tạo được không?

**Gợi ý:** không. Cần ràng buộc unique và chiến lược xử lý ghi cạnh tranh; kết quả đọc không phải một cơ chế khóa.

### Bài tập 6: Đọc lại sau thay đổi

Một phiên đọc không thấy hàng, kết nối khác insert và commit, phiên cũ đọc lại vẫn không thấy. Cần kiểm tra những lớp nào trước khi sửa WHERE?

**Gợi ý:** local cache, cache cấp hai nếu có và isolation/snapshot của giao dịch.

## 18. Những nguyên tắc cần giữ

Truy vấn theo khóa thường có hợp đồng 0–1: dùng đầy đủ khóa, chọn các cột cần thiết và mô tả vắng mặt rõ ràng bằng null hoặc Optional. Nếu nghiệp vụ bắt buộc có dữ liệu, chuyển vắng mặt thành lỗi ở tầng có trách nhiệm quyết định.

Phân biệt không có hàng, có hàng với cột null và không thực hiện được truy vấn. Kiểm chứng bằng fixture có khóa không tồn tại, khóa khác phạm vi và dữ liệu null để tránh một đường thành công duy nhất che các lỗi quan trọng.