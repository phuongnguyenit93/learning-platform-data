# Khai báo resultMap và tái sử dụng bằng định danh

Một ứng dụng thường có nhiều câu truy vấn cùng trả về một cấu trúc Java: tìm khách hàng theo ID, liệt kê khách hàng đang hoạt động và đọc toàn bộ khách hàng cho một tác vụ nội bộ. Điều kiện SQL khác nhau, nhưng quan hệ giữa cột kết quả và thuộc tính Java có thể giống nhau.

Trong chương **resultMap** của MYBATIS, cách biểu đạt quan hệ đó là khai báo một `resultMap` có định danh rồi để các mapped statement tham chiếu đến nó. Ứng dụng vẫn chủ động viết SQL; MyBatis dùng cấu hình đã chọn để chuyển dữ liệu JDBC thành đối tượng Java một cách nhất quán.

Bài học xây dựng một mapping phẳng hoàn chỉnh, sử dụng lại trong cùng namespace và tham chiếu từ namespace khác. Các nội dung như quan hệ lồng nhau hoặc constructor mapping có thể được bổ sung vào một resultMap, nhưng ở đây trọng tâm là định danh, phạm vi và hợp đồng dùng chung.

## 1. resultMap mô tả điều gì?

Một khai báo đơn giản:

```xml
<resultMap id="customerSummaryMap"
           type="example.customers.CustomerSummary"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>
</resultMap>
```

mô tả:

- Tên để tham chiếu cấu hình là `customerSummaryMap` trong namespace hiện tại.
- Kiểu đối tượng đích là `CustomerSummary`.
- Cột kết quả `customer_id` được gán vào thuộc tính `id`.
- Cột kết quả `customer_name` được gán vào thuộc tính `name`.
- Các thuộc tính khác không được tự động bổ sung theo quy ước ở mapping này.

Nó không chứa điều kiện truy vấn, không tự chạy `SELECT`, không sinh khóa và không tạo ràng buộc cho bảng. Một câu SQL chỉ sử dụng mapping này khi được cấu hình tham chiếu đến nó.

```text
Mapped statement
    → thực hiện SQL
    → nhận bộ kết quả JDBC
    → tìm resultMap theo định danh
    → ánh xạ các cột thành đối tượng đích
```

Trong thực tế MyBatis chuẩn bị cấu hình trước khi xử lý kết quả; sơ đồ trên biểu diễn vai trò dữ liệu, không yêu cầu ứng dụng tự thực hiện từng bước.

## 2. Phân biệt các loại tên trong mapper

Xét cấu trúc:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerSummaryMap"
               type="example.customers.CustomerSummary">
        <id property="id" column="customer_id"/>
    </resultMap>

    <select id="findById" resultMap="customerSummaryMap">
        SELECT customer_id FROM customer WHERE customer_id = #{id}
    </select>
</mapper>
```

Các tên có vai trò riêng:

| Thành phần | Ý nghĩa |
|---|---|
| `namespace="example.customers.CustomerMapper"` | Không gian định danh của mapper |
| `resultMap id="customerSummaryMap"` | Tên của cấu hình ánh xạ kết quả |
| `select id="findById"` | Tên mapped statement, thường trùng phương thức mapper |
| `resultMap="customerSummaryMap"` trên select | Tham chiếu từ statement đến cấu hình kết quả |
| `property="id"` | Thuộc tính của đối tượng Java |
| `column="customer_id"` | Cột hoặc nhãn cột trong kết quả JDBC theo cấu hình đọc metadata |
| `#{id}` | Giá trị tham số Java truyền vào điều kiện SQL |

Đặc biệt, thuộc tính `id` trên `<resultMap>` khác với phần tử `<id>` bên trong nó. Một cái đặt tên cấu hình; một cái đánh dấu một thuộc tính định danh trong mô hình ánh xạ.

## 3. Dữ liệu và lớp Java cho ví dụ

### 3.1. Bảng customer

DDL sau dùng các kiểu SQL thông dụng, ví dụ có thể thực hành trên PostgreSQL:

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    contact_email VARCHAR(200),
    credit_limit DECIMAL(15, 2),
    enabled BOOLEAN
);

INSERT INTO customer (
    customer_id, customer_name, contact_email, credit_limit, enabled
)
VALUES (
    101, 'Nguyễn An', 'an@example.test', 5000000.00, TRUE
);

INSERT INTO customer (
    customer_id, customer_name, contact_email, credit_limit, enabled
)
VALUES (
    102, 'Trần Bình', NULL, 2000000.00, FALSE
);
```

### 3.2. Lớp CustomerSummary

```java
package example.customers;

import java.math.BigDecimal;

public class CustomerSummary {
    private Long id;
    private String name;
    private String email;
    private BigDecimal creditLimit;
    private Boolean enabled;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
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
}
```

Bean có constructor không tham số mặc định và setter rõ ràng. MyBatis có thể suy ra các kiểu đích như `Long`, `String`, `BigDecimal`, `Boolean` từ mô hình Java để dùng handler thích hợp.

Các tên `customer_name`, `contact_email` không trùng `name`, `email`. Vì vậy khai báo cặp cột–thuộc tính giúp hợp đồng không phụ thuộc vào việc suy đoán tên nghiệp vụ.

### 3.3. Interface mapper

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerSummary findById(@Param("id") Long id);

    List<CustomerSummary> findByEnabled(
        @Param("enabled") boolean enabled
    );

    List<CustomerSummary> findAll();
}
```

Ba phương thức có điều kiện và số lượng kết quả khác nhau nhưng cùng dùng kiểu của một hàng là `CustomerSummary`.

## 4. Khai báo một lần và tham chiếu trong nhiều statement

XML mapper hoàn chỉnh:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerSummaryMap"
               type="example.customers.CustomerSummary"
               autoMapping="false">
        <id property="id" column="customer_id"/>
        <result property="name" column="customer_name"/>
        <result property="email" column="contact_email"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="enabled" column="enabled"/>
    </resultMap>

    <select id="findById" resultMap="customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        WHERE customer_id = #{id}
    </select>

    <select id="findByEnabled" resultMap="customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        WHERE enabled = #{enabled}
        ORDER BY customer_id
    </select>

    <select id="findAll" resultMap="customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        ORDER BY customer_id
    </select>
</mapper>
```

Mỗi statement chỉ cần `resultMap="customerSummaryMap"`. Khi cần sửa tên thuộc tính `email` hoặc cách ánh xạ `creditLimit`, có một định nghĩa dùng chung để đối chiếu.

Việc dùng chung không làm các câu truy vấn trở thành cùng một câu SQL. `findById` vẫn có điều kiện theo ID; `findByEnabled` vẫn có điều kiện trạng thái; `findAll` vẫn đọc toàn bộ tập phù hợp với truy vấn của nó.

### resultMap mô tả từng đối tượng, không mô tả List

`type="example.customers.CustomerSummary"` là kiểu của một đối tượng được ánh xạ. Interface quyết định mapper trả một đối tượng hay `List<CustomerSummary>`.

Không đổi `type` thành `java.util.List` chỉ vì một statement được gọi qua phương thức trả danh sách. Cũng không cần tạo ba resultMap giống nhau chỉ vì ba phương thức có số lượng kết quả khác nhau.

## 5. Ý nghĩa của id, result và autoMapping

### 5.1. Phần tử id

```xml
<id property="id" column="customer_id"/>
```

Đánh dấu thuộc tính định danh trong cấu hình kết quả. Thông tin định danh đặc biệt quan trọng khi mở rộng sang ánh xạ kết quả lồng nhau, nơi MyBatis cần phân biệt các đối tượng từ nhiều hàng SQL.

Nó không:

- Tạo `PRIMARY KEY` trong bảng.
- Tạo ID mới khi insert.
- Thay điều kiện `WHERE` bằng một truy vấn theo khóa.
- Tự thêm `DISTINCT` vào câu SQL.

### 5.2. Phần tử result

```xml
<result property="email" column="contact_email"/>
```

Khai báo một cặp nguồn–đích cho giá trị thông thường. `property` là tên Java; `column` mô tả cột kết quả mà MyBatis đọc.

Trong cấu hình thông thường với `useColumnLabel=true`, alias của SQL là một phần của hợp đồng này. Nếu đổi truy vấn thành:

```sql
SELECT contact_email AS email_address
FROM customer;
```

mapping cần tương ứng với nhãn `email_address` nếu dùng kết quả đó.

### 5.3. autoMapping=false

Khai báo này tắt phần tự bổ sung mapping theo quy ước tại resultMap đó. Những thuộc tính cần điền phải được khai báo bằng cấu hình thích hợp.

Nó không buộc SQL chỉ được trả đúng những cột đã liệt kê. Cột thừa có thể không được sử dụng. Nó cũng không tự chứng minh rằng mọi thuộc tính bắt buộc đã có dữ liệu.

Một resultMap tường minh vẫn cần được đối chiếu với danh sách cột thực tế của mỗi truy vấn sử dụng nó.

## 6. Định danh đầy đủ gồm namespace và tên cục bộ

Với mapper của ví dụ, tên đầy đủ là:

```text
example.customers.CustomerMapper.customerSummaryMap
```

Tên đầy đủ được tạo từ:

```text
namespace + "." + id của resultMap
```

Trong cùng namespace, tham chiếu ngắn là đủ:

```xml
resultMap="customerSummaryMap"
```

Cũng có thể viết tham chiếu đầy đủ:

```xml
resultMap="example.customers.CustomerMapper.customerSummaryMap"
```

Quy tắc cần giữ:

- ID resultMap phải duy nhất trong namespace của nó.
- Hai namespace khác nhau có thể có cùng một tên cục bộ.
- Tham chiếu phải khớp đúng định danh đã khai báo.
- Dùng tên cục bộ khi khai báo `id`; dùng tên đầy đủ khi tham chiếu sang namespace khác.

Tên file XML không phải namespace. Đổi tên file không tự đổi định danh mapping; đổi thuộc tính `namespace` thì ảnh hưởng đến những tham chiếu đầy đủ.

## 7. Tham chiếu resultMap từ namespace khác

Giả sử một mapper báo cáo cũng cần trả `CustomerSummary`.

Interface:

```java
package example.reports;

import example.customers.CustomerSummary;
import java.util.List;

public interface CustomerReportMapper {
    List<CustomerSummary> listEnabledCustomers();
}
```

XML của mapper báo cáo:

```xml
<mapper namespace="example.reports.CustomerReportMapper">
    <select id="listEnabledCustomers"
            resultMap="example.customers.CustomerMapper.customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        WHERE enabled = TRUE
        ORDER BY customer_id
    </select>
</mapper>
```

Ở đây cần tên đầy đủ vì `customerSummaryMap` được khai báo trong namespace khác.

### Điều kiện để tái sử dụng được

Cả định nghĩa gốc và mapper tham chiếu cần được nạp vào cùng một cấu hình MyBatis. Đặt file XML trên đĩa không tự chứng minh nó đã được ứng dụng đăng ký hoặc tìm thấy.

Nếu ứng dụng có nhiều `SqlSessionFactory`, không mặc định rằng một mapping đã nạp vào factory này sẽ có mặt trong factory khác. Mỗi factory sử dụng cấu hình của nó.

Khi dùng Spring Boot, cần kiểm tra cơ chế đăng ký mapper và vị trí tài nguyên XML đang được cấu hình. Việc interface có mặt không tự chứng minh mọi tài nguyên chứa resultMap đã được nạp đúng nơi.

### Tái sử dụng tạo một phụ thuộc có chủ đích

Mapper báo cáo phụ thuộc vào cả định danh lẫn hợp đồng của `customerSummaryMap`. Nếu mapping gốc đổi kiểu `type`, đổi nhãn cột cần đọc hoặc đổi thuộc tính đích, mapper báo cáo cũng cần được xem xét.

Không dùng chung chỉ vì hai mapping hôm nay có vài trường giống nhau. Nên dùng chung khi chúng cùng đại diện một cấu trúc kết quả với ý nghĩa tương thích.

## 8. Tái sử dụng mapping khác với tái sử dụng danh sách cột

Trong ví dụ đầy đủ, danh sách cột được lặp ở ba truy vấn. Có thể tách phần SQL này bằng `<sql>` và `<include>`:

```xml
<sql id="customerSummaryColumns">
    customer_id,
    customer_name,
    contact_email,
    credit_limit,
    enabled
</sql>

<select id="findAll" resultMap="customerSummaryMap">
    SELECT <include refid="customerSummaryColumns"/>
    FROM customer
    ORDER BY customer_id
</select>
```

Đây là phương án thay nội dung `findAll` trong ví dụ, không thêm một statement trùng ID.

Hai dạng tái sử dụng độc lập:

| Cơ chế | Nội dung dùng chung |
|---|---|
| `resultMap="customerSummaryMap"` | Quy tắc ánh xạ cột kết quả sang Java |
| `<include refid="customerSummaryColumns"/>` | Đoạn văn bản SQL được chèn vào statement |

Một resultMap không tự chọn cột cho SQL. Một fragment SQL không tự quyết định đối tượng Java nhận kết quả.

Nếu fragment dùng một alias bảng như `c.customer_id`, những statement tái sử dụng phải cung cấp alias phù hợp. Nếu resultMap kỳ vọng nhãn `customer_id`, fragment hoặc câu SQL cũng cần giữ hợp đồng nhãn đó.

## 9. Mỗi statement dùng chung phải cung cấp hợp đồng tương thích

### 9.1. Cùng kiểu đối tượng

`customerSummaryMap` có `type="CustomerSummary"`. Nó không tự trở thành một kiểu Java khác chỉ vì một interface khai báo phương thức trả kiểu khác.

Nếu hai API cần cấu trúc khác nhau, hãy khai báo mapping và DTO phù hợp. Việc cố dùng một mapping rồi dựa vào ép kiểu hoặc các trường tình cờ giống nhau làm hợp đồng khó kiểm soát.

### 9.2. Cùng nhãn cột có ý nghĩa

Hai truy vấn có thể đọc từ bảng khác nhau hoặc từ view, nhưng vẫn tái sử dụng mapping nếu chúng trả các nhãn và kiểu dữ liệu tương thích.

Ngược lại, một truy vấn vẫn đọc bảng `customer` nhưng đổi `contact_email AS mail` thì không còn giữ nguyên nhãn mà mapping hiện tại kỳ vọng.

### 9.3. Không đánh đồng không chọn cột với cột NULL

Nếu một truy vấn chỉ chọn `customer_id`, `customer_name` nhưng dùng mapping năm thuộc tính, các thuộc tính còn lại có thể không được điền. Việc đó không chứng minh những cột tương ứng trong cơ sở dữ liệu là NULL.

Nếu đây là một truy vấn tóm tắt có chủ đích, một DTO hoặc resultMap phù hợp với dữ liệu được chọn sẽ diễn đạt rõ hơn việc dùng một đối tượng đầy đủ nhưng thiếu phần dữ liệu.

### 9.4. Tương thích kiểu dữ liệu

Một cột `credit_limit` đọc từ `DECIMAL` khác một biểu thức trả chuỗi đã định dạng như `'5.000.000 đ'`. Giữ cùng alias không làm hai kiểu trở nên tương đương.

Các trường hợp đặc biệt có thể cần `javaType`, `jdbcType` hoặc `typeHandler` tương ứng, nhưng không nên thay đổi hợp đồng dùng chung mà bỏ qua những statement đang tham chiếu.

## 10. Mở rộng một định nghĩa bằng extends

Ngoài việc nhiều statement dùng cùng một resultMap, có thể cho một resultMap kế thừa các mapping từ một định nghĩa khác.

Ví dụ bổ sung các định nghĩa có tên riêng:

```xml
<resultMap id="customerBaseMap"
           type="example.customers.CustomerSummary"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>
</resultMap>

<resultMap id="customerExpandedMap"
           type="example.customers.CustomerSummary"
           extends="customerBaseMap"
           autoMapping="false">
    <result property="email" column="contact_email"/>
    <result property="creditLimit" column="credit_limit"/>
    <result property="enabled" column="enabled"/>
</resultMap>
```

`customerExpandedMap` kế thừa các mapping ID và tên, rồi bổ sung các mapping còn lại.

`extends` ở đây là quan hệ giữa các **cấu hình ánh xạ**. Nó không tự tạo quan hệ kế thừa giữa các lớp Java, không sao chép câu SQL và không sinh phương thức mapper.

Dùng `extends` khi có một tập mapping nền có ý nghĩa dùng chung. Với một cấu trúc duy nhất được nhiều statement sử dụng, tham chiếu trực tiếp một resultMap thường đã đủ; không cần tạo một chuỗi kế thừa chỉ để giảm vài dòng XML.

Cũng như tham chiếu từ statement, tham chiếu `extends` sang namespace khác cần định danh đầy đủ và định nghĩa gốc phải nằm trong cấu hình đang dùng.

## 11. Gọi mapper và kiểm tra giá trị thực tế

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và đăng ký mapper XML:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    CustomerSummary customer = mapper.findById(101L);
    java.util.List<CustomerSummary> enabledCustomers =
        mapper.findByEnabled(true);
    java.util.List<CustomerSummary> allCustomers = mapper.findAll();

    if (customer == null) {
        throw new IllegalStateException("Không tìm thấy khách hàng mẫu");
    }

    System.out.println(customer.getName());
    System.out.println(customer.getEmail());
    System.out.println(enabledCustomers.size());
    System.out.println(allCustomers.size());
}
```

Ba phương thức dùng cùng một cấu hình để đọc từng hàng. Điều cần đối chiếu là các trường như `name`, `email`, `creditLimit`, không chỉ việc mapper trả một đối tượng khác NULL.

Với phương thức trả một bean:

- Không có hàng thì trả `null` trong trường hợp truy vấn thông thường này.
- Một hàng thì ánh xạ một đối tượng.
- Nhiều hơn một hàng là lỗi về số lượng kết quả, không tự chọn hàng đầu.

Với phương thức trả danh sách, mỗi hàng được ánh xạ theo cùng resultMap thành một phần tử. Việc tái sử dụng định danh không thay đổi các quy tắc số lượng này.

## 12. Chẩn đoán lỗi định danh và lỗi dữ liệu

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không tìm thấy resultMap được tham chiếu | Tên cục bộ, namespace, tên đầy đủ và việc nạp XML |
| Trùng định nghĩa khi khởi tạo | Có hai resultMap cùng ID trong cùng namespace hoặc cùng tài nguyên bị đăng ký không phù hợp không |
| Tham chiếu chéo namespace không hoạt động | Định nghĩa gốc có ở cùng cấu hình/factory và tên tham chiếu có đầy đủ không |
| Đối tượng có nhiều trường NULL | SQL có trả đủ cột với nhãn đúng không; `autoMapping` đang được cấu hình thế nào |
| Cùng mapping nhưng một truy vấn sai dữ liệu | Truy vấn đó có đổi alias, kiểu biểu thức hoặc ý nghĩa cột không |
| Kiểu trả về không tương thích | `type` của resultMap và kiểu đối tượng mà interface nhận có thống nhất không |
| Sau khi đổi tên namespace, mapper báo cáo lỗi | Các tham chiếu đầy đủ có được cập nhật cùng thay đổi không |

Lỗi không tìm thấy định danh là vấn đề cấu hình. Thuộc tính `email` bị thiếu dù statement chạy là vấn đề hợp đồng kết quả. Cần phân biệt hai nhóm để tránh sửa namespace trong khi nguyên nhân thật là alias hoặc danh sách cột.

Tắt tự động ánh xạ không tự tạo cơ chế báo lỗi cho mọi cột thiếu. Một mapping có thể được nạp hợp lệ nhưng truy vấn vẫn không cung cấp đủ dữ liệu mà ứng dụng cần.

## 13. Thực hành tái sử dụng có kiểm soát

Với schema và mapper của bài:

1. Đọc khách hàng `101` bằng `findById`, rồi tìm cùng khách hàng trong `findAll`; đối chiếu năm thuộc tính.
2. Gọi `findByEnabled(true)` và xác định phần nào thuộc SQL, phần nào thuộc resultMap dùng chung.
3. Đọc khách hàng `102` để phân biệt email NULL với một mapping không nhận được cột email.
4. Tách danh sách cột thành `<sql>` và giữ nguyên tham chiếu resultMap; giải thích hai cơ chế dùng chung khác nhau thế nào.
5. Tạo mapper báo cáo tham chiếu định danh đầy đủ và bảo đảm cả hai XML được nạp vào cùng cấu hình thực hành.
6. Trong một lượt thay đổi riêng, đổi alias `contact_email` thành `mail` ở một truy vấn; chỉ ra hợp đồng nào bị lệch trước khi sửa cấu hình cho nhất quán.

Một resultMap có thể tái sử dụng tốt khi định danh ổn định, kiểu đích rõ ràng và mọi statement tham chiếu cung cấp dữ liệu tương thích. Khi thay đổi SQL hoặc mô hình Java, cần nhìn lại toàn bộ những nơi sử dụng định nghĩa đó để giữ kết quả nhất quán.