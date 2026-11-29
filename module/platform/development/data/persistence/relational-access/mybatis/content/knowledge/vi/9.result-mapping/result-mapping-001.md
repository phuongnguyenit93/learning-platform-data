# Chuyển cột SQL sang thuộc tính Java

Khi một câu `SELECT` chạy thành công, cơ sở dữ liệu trả về các hàng và cột, chưa phải những đối tượng nghiệp vụ của ứng dụng. MyBatis cần xác định cột nào đi vào thuộc tính Java nào, chuyển giá trị qua kiểu dữ liệu thích hợp và tạo đối tượng kết quả.

Trong chương **Ánh xạ kết quả** của MYBATIS, đây là hợp đồng cơ bản giữa SQL và Java. Ứng dụng chủ động viết truy vấn; MyBatis hỗ trợ chuyển dữ liệu của JDBC sang đối tượng một cách nhất quán. Một truy vấn đúng về mặt SQL vẫn có thể trả đối tượng thiếu dữ liệu nếu tên cột, nhãn kết quả hoặc cấu hình ánh xạ không khớp.

Bài học tập trung vào một hàng kết quả có cấu trúc phẳng. Ví dụ SQL sử dụng PostgreSQL để thể hiện rõ cú pháp alias có phân biệt chữ hoa, chữ thường. Các nguyên tắc về `resultType`, `resultMap` và ánh xạ thuộc tính vẫn áp dụng khi đổi hệ quản trị, nhưng cú pháp SQL và khả năng chuyển kiểu phải phù hợp môi trường thực tế.

## 1. Từ ResultSet đến đối tượng Java

Giả sử cơ sở dữ liệu trả một hàng:

```text
customer_id | full_name     | email_address
------------+---------------+----------------------
101         | Nguyễn An     | an@example.test
```

Ứng dụng muốn nhận:

```text
CustomerView {
    id          = 101
    displayName = "Nguyễn An"
    email       = "an@example.test"
}
```

Con người dễ thấy các trường tương ứng, nhưng tên gọi ở hai phía khác nhau. MyBatis không tự hiểu rằng `full_name` có nghĩa nghiệp vụ là `displayName`.

Luồng xử lý có thể hình dung như sau:

```text
SQL được thực thi
    → JDBC trả ResultSet cùng thông tin cột
    → MyBatis chọn ánh xạ và kiểu Java đích
    → TypeHandler đọc, chuyển giá trị
    → đối tượng Java nhận dữ liệu
    → mapper trả một đối tượng hoặc tập kết quả
```

Có hai câu hỏi riêng:

1. **Ánh xạ tên:** cột nào tương ứng với thuộc tính nào?
2. **Ánh xạ kiểu:** giá trị JDBC được đọc và chuyển sang kiểu Java nào?

Đổi alias chỉ giải quyết quan hệ tên. Nó không tự biến mọi chuỗi thành ngày tháng hoặc mọi mã số thành một enum theo quy tắc nghiệp vụ.

## 2. Tên cột gốc và nhãn cột kết quả

Trong câu SQL:

```sql
SELECT customer_id AS id
FROM customer;
```

`customer_id` là tên cột trong bảng. `id` là nhãn của cột trong kết quả truy vấn.

Theo cấu hình thông thường với `useColumnLabel=true`, MyBatis sử dụng nhãn cột mà JDBC cung cấp. Vì vậy, nếu đã đặt alias, ánh xạ kết quả cần quan tâm đến alias đó, không chỉ tên vật lý trong bảng.

| SQL | Nhãn kết quả mong muốn | Thuộc tính có thể ánh xạ tự động |
|---|---|---|
| `customer_id AS id` | `id` | `id` |
| `full_name AS "displayName"` | `displayName` | `displayName` |
| `credit_limit` | `credit_limit` | `creditLimit` nếu bật quy tắc bỏ dấu gạch dưới |
| `COUNT(*) AS customer_count` | `customer_count` | Tùy kiểu kết quả hoặc ánh xạ đã khai báo |

Trong PostgreSQL, dấu nháy kép ở `AS "displayName"` giữ nguyên cách viết alias. Hệ quản trị khác có thể có quy tắc trích dẫn tên khác. Không coi nháy đơn dùng cho chuỗi ký tự là cách đặt tên cột có thể sao chép tùy ý giữa mọi cơ sở dữ liệu.

`useColumnLabel` là một thiết lập toàn cục có ảnh hưởng đến cách đọc metadata. Trước khi chẩn đoán một cấu hình đã dùng alias, cần biết ứng dụng có thay đổi thiết lập này hay không.

## 3. Dữ liệu thực hành và lớp đích

### 3.1. Bảng customer

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(200),
    credit_limit DECIMAL(15, 2),
    is_active BOOLEAN,
    registered_at TIMESTAMP
);

INSERT INTO customer (
    customer_id, full_name, email_address,
    credit_limit, is_active, registered_at
)
VALUES (
    101, 'Nguyễn An', 'an@example.test',
    5000000.00, TRUE, TIMESTAMP '2026-01-15 09:30:00'
);

INSERT INTO customer (
    customer_id, full_name, email_address,
    credit_limit, is_active, registered_at
)
VALUES (
    102, 'Trần Bình', NULL,
    NULL, NULL, TIMESTAMP '2026-01-16 10:00:00'
);
```

Tên cột phản ánh quy ước SQL dùng dấu gạch dưới. Lớp Java dưới đây dùng tên thuộc tính phục vụ màn hình và có một số tên khác hẳn tên cột.

### 3.2. Lớp CustomerView

```java
package example.customers;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public class CustomerView {
    private Long id;
    private String displayName;
    private String email;
    private BigDecimal creditLimit;
    private Boolean enabled;
    private LocalDateTime registeredAt;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public LocalDateTime getRegisteredAt() {
        return registeredAt;
    }

    public void setRegisteredAt(LocalDateTime registeredAt) {
        this.registeredAt = registeredAt;
    }
}
```

Đây là JavaBean có constructor không tham số mặc định và các setter rõ ràng. MyBatis còn có thể ánh xạ theo constructor hoặc những cơ chế truy cập khác, nhưng một bean đơn giản giúp quan sát quan hệ cột–thuộc tính trước khi đi vào các mô hình bất biến.

Các trường nullable dùng kiểu tham chiếu như `Long`, `Boolean`, `BigDecimal`. Điều này cho phép biểu diễn sự khác biệt giữa `NULL`, số `0` và giá trị `false`.

## 4. Cách thứ nhất: resultType kết hợp alias rõ ràng

`resultType` chỉ lớp của một đối tượng kết quả. Nếu các nhãn cột khớp tên thuộc tính, MyBatis có thể tự động điền dữ liệu mà không cần khai báo từng cặp bằng XML.

Interface:

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerView findByIdWithAliases(@Param("id") Long id);

    List<CustomerView> findAllWithAliases();

    CustomerView findByIdWithResultMap(@Param("id") Long id);
}
```

Mapped statement thứ nhất:

```xml
<select id="findByIdWithAliases"
        resultType="example.customers.CustomerView">
    SELECT
        customer_id AS id,
        full_name AS "displayName",
        email_address AS email,
        credit_limit AS "creditLimit",
        is_active AS enabled,
        registered_at AS "registeredAt"
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Các phần tử mapper của bài được đặt trong một phần tử gốc có namespace tương ứng:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <!-- Các resultMap và mapped statement đặt trong phần tử này. -->
</mapper>
```

Ở phương án alias, hợp đồng ánh xạ nằm trực tiếp trong danh sách cột của truy vấn:

```text
customer_id  AS id             → setId(...)
full_name    AS "displayName"  → setDisplayName(...)
email_address AS email        → setEmail(...)
```

Không cần bật `mapUnderscoreToCamelCase` để xử lý những cột đã được đặt alias trùng với thuộc tính Java.

### resultType là kiểu của từng hàng

Phương thức trả danh sách dùng cùng kiểu phần tử:

```xml
<select id="findAllWithAliases"
        resultType="example.customers.CustomerView">
    SELECT
        customer_id AS id,
        full_name AS "displayName",
        email_address AS email,
        credit_limit AS "creditLimit",
        is_active AS enabled,
        registered_at AS "registeredAt"
    FROM customer
    ORDER BY customer_id
</select>
```

Dù interface trả `List<CustomerView>`, `resultType` vẫn là `CustomerView`. Không khai báo `resultType="java.util.List"` để yêu cầu MyBatis tự hiểu từng phần tử phải là `CustomerView`.

## 5. Cách thứ hai: quy ước dấu gạch dưới sang camelCase

Một quy ước phổ biến là tên cột `credit_limit` tương ứng thuộc tính `creditLimit`. Có thể bật quy tắc này trong cấu hình MyBatis:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

Khi cơ chế ánh xạ tự động đang hoạt động, quy tắc giúp tìm thuộc tính tương ứng:

```text
credit_limit   → creditLimit
registered_at  → registeredAt
customer_id    → customerId
full_name      → fullName
```

Hai dòng cuối cho thấy giới hạn quan trọng. Lớp `CustomerView` của bài có `id` và `displayName`, không có `customerId` và `fullName`. Bật quy tắc đặt tên không làm MyBatis tự suy ra quan hệ nghiệp vụ đó.

Có thể kết hợp alias cho tên khác ý nghĩa và quy ước cho các tên chỉ khác hình thức:

```sql
SELECT
    customer_id AS id,
    full_name AS "displayName",
    email_address AS email,
    credit_limit,
    is_active AS enabled,
    registered_at
FROM customer
WHERE customer_id = ?;
```

Trong ví dụ này:

- `id`, `displayName`, `email`, `enabled` được làm rõ bằng alias.
- `credit_limit` và `registered_at` dựa vào quy tắc dấu gạch dưới.

Thiết lập `mapUnderscoreToCamelCase` mặc định không được bật. Không dựa vào việc một dự án khác đã bật nó để kết luận mọi ứng dụng MyBatis đều có cùng hành vi.

Đây cũng là thiết lập toàn cục, có thể ảnh hưởng nhiều mapper. Nếu chỉ một truy vấn có cách đặt tên đặc biệt, alias hoặc `resultMap` cục bộ có thể biểu đạt yêu cầu rõ hơn.

## 6. Cách thứ ba: resultMap khai báo từng cặp cột–thuộc tính

Khi muốn quan hệ ánh xạ tường minh, đặt tên khác nhau hoặc tái sử dụng cấu hình giữa nhiều truy vấn, có thể dùng `resultMap`.

```xml
<resultMap id="customerViewMap"
           type="example.customers.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="displayName" column="full_name"/>
    <result property="email" column="email_address"/>
    <result property="creditLimit" column="credit_limit"/>
    <result property="enabled" column="is_active"/>
    <result property="registeredAt" column="registered_at"/>
</resultMap>
```

Truy vấn dùng bản đồ này:

```xml
<select id="findByIdWithResultMap" resultMap="customerViewMap">
    SELECT
        customer_id,
        full_name,
        email_address,
        credit_limit,
        is_active,
        registered_at
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Ý nghĩa các tên:

| Vị trí | Đang chỉ đến điều gì? |
|---|---|
| `id="customerViewMap"` | Tên định danh của cấu hình ánh xạ trong mapper |
| `type="example.customers.CustomerView"` | Lớp Java đích |
| `property="displayName"` | Thuộc tính Java |
| `column="full_name"` | Nhãn cột MyBatis đọc từ kết quả truy vấn trong cấu hình thông thường |
| `resultMap="customerViewMap"` | Tham chiếu cấu hình ánh xạ mà statement sử dụng |

`autoMapping="false"` giúp ví dụ chỉ dựa trên các cặp đã khai báo. Nếu truy vấn thêm một cột mới, cột đó không tự điền vào một thuộc tính khác ngoài danh sách này.

Không đặt cả `resultType` và `resultMap` trên cùng một statement để mong hai cấu hình bổ sung cho nhau. Hãy chọn một cách mô tả kết quả cho statement đó.

### id trong resultMap không tạo khóa cho bảng

Phần tử `<id>` biểu diễn thuộc tính định danh trong mô hình ánh xạ và đặc biệt hữu ích khi xử lý kết quả có cấu trúc lồng nhau. Nó không tạo `PRIMARY KEY`, không sinh giá trị mới và không thay thế ràng buộc trong cơ sở dữ liệu.

Trong một kết quả phẳng, khai báo `<id>` cũng không có nghĩa MyBatis sẽ tự thêm `DISTINCT` hoặc tùy ý gộp mọi hàng có cùng ID. Số hàng và cấu trúc kết quả trước hết đến từ truy vấn SQL và cách ánh xạ đã thiết kế.

### Nếu SQL có alias, resultMap phải dùng đúng nhãn

Giả sử sửa truy vấn thành:

```sql
SELECT customer_id AS customer_key
FROM customer;
```

Khi dùng nhãn cột, ánh xạ tương ứng là:

```xml
<id property="id" column="customer_key"/>
```

Giữ `column="customer_id"` trong khi bộ kết quả chỉ cung cấp nhãn `customer_key` có thể làm ánh xạ không còn khớp. Không sửa riêng SQL rồi bỏ qua hợp đồng kết quả.

## 7. Kiểu dữ liệu được chuyển như thế nào?

Sau khi tìm được quan hệ tên, MyBatis dùng thông tin kiểu và `TypeHandler` để đọc giá trị từ JDBC rồi gán vào Java.

Trong ví dụ:

| Cột SQL | Thuộc tính Java | Lý do lựa chọn |
|---|---|---|
| `BIGINT` | `Long` | Biểu diễn giá trị nguyên và trạng thái chưa có dữ liệu nếu cần |
| `VARCHAR` | `String` | Chuỗi ký tự |
| `DECIMAL(15, 2)` | `BigDecimal` | Giữ đặc tính số thập phân cần cho hạn mức tiền |
| `BOOLEAN` | `Boolean` | Biểu diễn `true`, `false` và `NULL` |
| `TIMESTAMP` không kèm múi giờ | `LocalDateTime` | Phù hợp dữ liệu ngày giờ không mang offset trong ví dụ |

Thông thường MyBatis có thể suy ra kiểu đích từ thuộc tính bean. Khi cần làm rõ, một mapping có thể khai báo `javaType` hoặc `typeHandler` phù hợp. Không cần thêm mọi thuộc tính cấu hình cho mọi cột chỉ để câu XML dài hơn.

`TypeHandler` tùy chỉnh có ích khi dữ liệu có quy ước riêng, chẳng hạn mã trạng thái dạng chuỗi cần chuyển thành enum. Trong tình huống đó, việc đặt alias trùng tên thuộc tính chỉ giải quyết bước tìm đích; quy tắc chuyển mã vẫn cần được thiết kế.

Không dùng `double` cho một giá trị tiền chỉ vì JDBC có thể chuyển số sang kiểu đó. Cần chọn kiểu theo miền dữ liệu và yêu cầu tính toán, không chỉ theo khả năng gán giá trị.

## 8. NULL và thiếu dữ liệu có những nghĩa khác nhau

Với khách hàng `102` trong dữ liệu mẫu:

```text
email_address = NULL
credit_limit  = NULL
is_active     = NULL
```

Một đối tượng Java có thể nhận:

```text
email       = null
creditLimit = null
enabled     = null
```

Nếu dùng `boolean enabled`, đối tượng không biểu diễn được trạng thái thứ ba. Giá trị mặc định `false` khi thuộc tính chưa được điền có thể bị nhầm với dữ liệu `FALSE` thực sự trong bảng.

Tương tự, một thuộc tính `id == null` có thể xuất hiện do nhiều nguyên nhân:

- Cột nguồn thực sự là `NULL` trong một kết quả như outer join.
- Cột không được chọn trong truy vấn.
- Nhãn cột không khớp mapping.
- Thuộc tính không được ánh xạ hoặc không nhận được giá trị.

Không kết luận ngay rằng cơ sở dữ liệu lưu `NULL` chỉ từ việc xem đối tượng Java.

### Setter có luôn được gọi cho NULL không?

Theo thiết lập thông thường, `callSettersOnNulls` không bật, nên không nên giả định setter luôn được gọi với `null`. Với bean trong bài không có giá trị khởi tạo riêng, thuộc tính tham chiếu mặc định vẫn là `null`.

Nếu một lớp tự đặt sẵn giá trị như `enabled = true`, việc cột trả về `NULL` nhưng setter không được gọi có thể để lại giá trị khởi tạo đó. Cần xác định chính sách NULL của mô hình và cấu hình, thay vì dùng giá trị mặc định trong Java để che một ánh xạ chưa rõ.

Cũng cần phân biệt **không có hàng** với **có hàng nhưng một cột là NULL**. Phương thức tìm một đối tượng theo khóa trả `null` khi truy vấn không có hàng; còn một hàng khách hàng hợp lệ vẫn có thể chứa email `NULL`.

## 9. Kiểu trả về của mapper thể hiện số lượng kết quả

Với một truy vấn trả đối tượng:

```java
CustomerView findByIdWithResultMap(@Param("id") Long id);
```

Hợp đồng thông thường là:

- Không có hàng: trả `null`.
- Có một hàng: trả một `CustomerView`.
- Có nhiều hơn một hàng: phát sinh lỗi về số lượng kết quả, không tự chọn hàng đầu.

Với:

```java
List<CustomerView> findAllWithAliases();
```

Mỗi hàng được ánh xạ thành một phần tử. Không có hàng thì nhận danh sách rỗng.

Nếu chỉ cần một giá trị tổng hợp, có thể dùng kiểu đơn:

```java
Long countAll();
```

```xml
<select id="countAll" resultType="java.lang.Long">
    SELECT COUNT(*) FROM customer
</select>
```

Không cần tạo bean sáu thuộc tính cho một truy vấn chỉ trả số lượng. Ngược lại, một truy vấn trả nhiều cột nghiệp vụ nên có cấu trúc đích phù hợp, thay vì dùng kiểu scalar rồi mong các cột còn lại được lưu ở đâu đó.

## 10. Trả Map có thay thế được một bean không?

Một phương án linh hoạt là trả một hàng dưới dạng `Map<String, Object>`:

```java
java.util.Map<String, Object> findAsMap(
    @Param("id") Long id
);
```

```xml
<select id="findAsMap" resultType="map">
    SELECT customer_id, full_name, credit_limit
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Khi đó khóa của map dựa trên tên hoặc nhãn cột mà cơ chế ánh xạ sử dụng; kiểu giá trị phụ thuộc dữ liệu JDBC và cách đọc kết quả. Không có một lớp đích với setter `setCreditLimit` để kiểm tra hợp đồng rõ như bean.

`mapUnderscoreToCamelCase` không phải công cụ đổi mọi khóa của `Map` từ `credit_limit` thành `creditLimit`. Nếu muốn khóa map cụ thể, hãy kiểm soát nhãn cột và xác minh hình dạng kết quả thay vì suy ra từ quy tắc tìm thuộc tính bean.

Một `Map` có thể phù hợp với dữ liệu báo cáo thay đổi cấu trúc. Với dữ liệu ổn định được dùng qua nhiều tầng, DTO hoặc bean có kiểu thường giúp việc thay đổi SQL, phát hiện sai tên và sử dụng dữ liệu rõ ràng hơn.

## 11. Join cần tên cột kết quả không mơ hồ

Giả sử có thêm bảng:

```text
account(account_id, customer_id, account_name)
```

Một truy vấn join nên chọn và đặt tên các cột có mục đích rõ ràng:

```sql
SELECT
    c.customer_id AS customer_id,
    c.full_name AS customer_name,
    a.account_id AS account_id,
    a.account_name AS account_name
FROM customer c
JOIN account a ON a.customer_id = c.customer_id;
```

Với một DTO phẳng có các thuộc tính `customerId`, `customerName`, `accountId`, `accountName`, có thể dùng quy tắc đặt tên đã bật hoặc một `resultMap` khai báo rõ từng cặp.

Tránh `SELECT *` trên nhiều bảng rồi mong MyBatis phân biệt được các cột trùng nhãn. Nếu kết quả có hai cột cùng được gọi là `id` hoặc `name`, việc đọc theo nhãn có thể lấy giá trị không như dự kiến.

Join một–nhiều còn tạo một vấn đề khác: một khách hàng có thể xuất hiện ở nhiều hàng do có nhiều tài khoản. Đó là vấn đề hình dạng dữ liệu, không chỉ tên cột. Muốn tạo một khách hàng chứa danh sách tài khoản cần mô hình và mapping quan hệ thích hợp; đổi alias hoặc thêm một `<id>` đơn lẻ không tự chuyển mọi kết quả phẳng thành cấu trúc đó.

## 12. Đọc cấu hình theo hai chiều vào và ra

Trong cùng một statement có thể xuất hiện:

```xml
WHERE customer_id = #{id}
```

và:

```xml
<id property="id" column="customer_id"/>
```

Hai đoạn cùng dùng từ `id` nhưng hoạt động ở hai chiều khác nhau:

| Thành phần | Chiều dữ liệu |
|---|---|
| `#{id}` | Lấy giá trị tham số Java để truyền vào SQL |
| `column="customer_id"` | Chọn cột trong kết quả JDBC |
| `property="id"` | Chọn thuộc tính Java nhận dữ liệu kết quả |

Một giá trị tham số được truyền đúng không chứng minh rằng kết quả được ánh xạ đúng. Ngược lại, một `resultMap` đúng không sửa được điều kiện SQL đang lấy sai bản ghi.

Không dùng placeholder giá trị như `#{...}` để thay cho việc khai báo tên cột kết quả hoặc quan hệ cột–thuộc tính. Binding tham số và mapping kết quả là hai công việc riêng của mapper.

## 13. Cách xác định nguyên nhân khi thuộc tính bị thiếu

Khi `displayName` là `null` dù bảng có tên khách hàng, nên lần theo đường dữ liệu:

1. Xem truy vấn có chọn `full_name` hay không và điều kiện có lấy đúng bản ghi không.
2. Xác định nhãn cột mà truy vấn trả về, đặc biệt khi có alias hoặc biểu thức.
3. Kiểm tra statement đang dùng `resultType` hay `resultMap` nào.
4. Đối chiếu tên thuộc tính thực tế và đường gán dữ liệu của lớp Java.
5. Kiểm tra kiểu dữ liệu, giá trị NULL và quy tắc chuyển đổi nếu tên đã khớp.

Một số tình huống thường gặp:

| Hiện tượng | Nguyên nhân có thể gặp | Hướng sửa |
|---|---|---|
| Mọi trường đều thiếu dữ liệu | Kiểu đích hoặc nhãn cột không khớp; cấu hình tự động khác dự kiến | Xem lại `resultType`, alias và cấu hình ánh xạ |
| Chỉ `displayName` bị `null` | Mong quy tắc camelCase tự hiểu `full_name` là `displayName` | Dùng alias hoặc mapping tường minh |
| `creditLimit` bị thiếu | Chưa bật quy tắc gạch dưới và chưa có mapping | Bổ sung alias, `resultMap` hoặc quy ước phù hợp |
| Đổi alias rồi mapper cũ không nhận dữ liệu | `resultMap.column` vẫn dùng nhãn cũ | Cập nhật hợp đồng kết quả cùng SQL |
| Dữ liệu số hoặc thời gian bị lỗi chuyển đổi | Kiểu Java và giá trị JDBC không phù hợp | Chọn kiểu đúng hoặc thiết kế `TypeHandler` |
| Join trả nhầm ID | Nhiều cột cùng nhãn | Chọn cột và alias phân biệt rõ |
| Truy vấn nhiều hàng nhưng interface trả một bean | Sai hợp đồng số lượng | Điều chỉnh truy vấn hoặc kiểu trả về |

Cột không được ánh xạ không phải lúc nào cũng gây ngoại lệ theo cấu hình mặc định. Một đối tượng trông hợp lệ nhưng thiếu trường có thể là kết quả của một ánh xạ bị bỏ qua. Vì vậy, việc xác minh cần nhìn giá trị cụ thể của các trường quan trọng, không chỉ kiểm tra rằng mapper không ném lỗi.

## 14. Thực hành với cùng một hợp đồng dữ liệu

Dùng dữ liệu mẫu để thực hiện:

1. Đọc khách hàng `101` bằng phương án alias và phương án `resultMap`. Đối chiếu sáu thuộc tính trong hai đối tượng.
2. Đọc khách hàng `102` và phân biệt `enabled == null` với `enabled == false`.
3. Thử một khóa không tồn tại và quan sát sự khác nhau giữa không có đối tượng kết quả với một đối tượng có email `NULL`.
4. Bỏ alias của `full_name` trong phương án `resultType`, rồi giải thích vì sao bật quy tắc camelCase chưa đủ để điền `displayName`.
5. Thay alias của một cột trong truy vấn dùng `resultMap` và xác định mapping nào phải được cập nhật.
6. Gọi phương thức trả danh sách và xác định vì sao `resultType` vẫn là kiểu của từng hàng.

Với mỗi thuộc tính cần dùng, hãy chỉ ra được nhãn cột nguồn, kiểu dữ liệu JDBC, kiểu Java đích và cách MyBatis tìm đích gán. Khi bốn yếu tố này rõ ràng, việc phát triển Mapper, resultMap, TypeHandler và các truy vấn phức tạp hơn sẽ có một nền tảng nhất quán.