# Quy ước `snake_case` và `mapUnderscoreToCamelCase`

Trong cơ sở dữ liệu, tên cột thường có dạng `customer_id`, `full_name`, `created_at`. Trong Java, các thuộc tính tương ứng thường được đặt là `customerId`, `fullName`, `createdAt`. MyBatis có thể nối hai quy ước này khi tự ánh xạ kết quả truy vấn bằng cấu hình `mapUnderscoreToCamelCase`.

Bài này thuộc chương **Ánh xạ kết quả** của module **MYBATIS**. Mục tiêu là dùng SQL do bạn chủ động viết nhưng giữ việc đưa dữ liệu từ `ResultSet` về đối tượng Java nhất quán. Chúng ta sẽ phân biệt quy ước tên, alias SQL, auto mapping và `resultMap`, đồng thời nhận biết những trường hợp cấu hình chuyển tên không đủ để mô tả kết quả.

## 1. Hai quy ước tên giải quyết hai nhu cầu khác nhau

`snake_case` dùng dấu gạch dưới để ngăn các từ:

```text
customer_id
full_name
email_address
created_at
```

`camelCase` viết thường từ đầu và viết hoa chữ đầu các từ tiếp theo:

```text
customerId
fullName
emailAddress
createdAt
```

Đây là quy ước tên. Chúng không mang thông tin đầy đủ về quan hệ nghiệp vụ hoặc kiểu dữ liệu.

Ví dụ, `customer_id` có thể tương ứng với `customerId`, nhưng không tự có nghĩa phải đi vào thuộc tính `id`. Tương tự, `customer_name` không tự biến thành `fullName` vì hai tên có nghĩa gần nhau.

| Nhãn cột | Thuộc tính Java phù hợp theo quy ước | Có cần mô tả khác nếu đích là tên khác? |
| --- | --- | --- |
| `customer_id` | `customerId` | Có, nếu đích là `id` |
| `full_name` | `fullName` | Có, nếu đích là `name` |
| `email_address` | `emailAddress` | Có, nếu đích là `email` |
| `created_at` | `createdAt` | Có, nếu đích là `creationTime` |

Một quy ước nhất quán giảm số lượng cấu hình lặp. Nó không thay thế hợp đồng ánh xạ khi tên không tương ứng hoặc cấu trúc kết quả phức tạp hơn một đối tượng phẳng.

## 2. `mapUnderscoreToCamelCase` làm gì?

Cấu hình:

```xml
<setting name="mapUnderscoreToCamelCase" value="true"/>
```

cho phép cơ chế tự ánh xạ của MyBatis ghép các nhãn cột dạng có dấu gạch dưới với tên thuộc tính Java theo quy ước camel case.

Luồng khái niệm:

```text
SQL trả cột created_at
          |
          v
JDBC cung cấp nhãn cột cho MyBatis
          |
          v
Auto mapping tìm thuộc tính Java tương ứng
          |
          | mapUnderscoreToCamelCase = true
          v
Gán giá trị vào createdAt
```

Với một đối tượng JavaBean đơn giản, điều này giúp truy vấn như sau dùng được `resultType` mà không phải khai báo từng cột trong `resultMap`:

```xml
<select id="findById"
        resultType="com.example.customer.CustomerProfile">
    SELECT customer_id, full_name, email_address, created_at
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>
```

Điều kiện là đối tượng có những thuộc tính phù hợp và việc auto mapping đang được cho phép.

Trong cấu hình MyBatis nền tảng, mặc định của `mapUnderscoreToCamelCase` là `false`. Một dự án hoặc framework tích hợp có thể đã đặt lại giá trị này. Hãy xem cấu hình đang được sử dụng thay vì suy ra từ một ví dụ ở dự án khác.

## 3. Ví dụ đầy đủ với đối tượng phẳng

### 3.1. Schema và dữ liệu

```sql
CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

INSERT INTO customer_profile (
    customer_id,
    full_name,
    email_address,
    created_at
)
VALUES (
    101,
    'Nguyễn Linh',
    'linh@example.com',
    TIMESTAMP '2026-01-15 10:30:00'
);
```

Đây là schema minh họa dùng kiểu và cú pháp SQL được nhiều hệ quản trị hỗ trợ. Khi triển khai trên hệ quản trị khác, điều chỉnh cú pháp dữ liệu mẫu nếu cần.

### 3.2. JavaBean

```java
package com.example.customer;

import java.time.LocalDateTime;

public class CustomerProfile {
    private Long customerId;
    private String fullName;
    private String emailAddress;
    private LocalDateTime createdAt;

    public CustomerProfile() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmailAddress() {
        return emailAddress;
    }

    public void setEmailAddress(String emailAddress) {
        this.emailAddress = emailAddress;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

Ví dụ dùng kiểu tham chiếu `Long` để có thể nhận biết trạng thái chưa có giá trị. Một thuộc tính nguyên thủy giữ `0` có thể che giấu việc không được ánh xạ đúng nếu kiểm thử chỉ nhìn vào sự tồn tại của đối tượng.

Kiểu thời gian còn cần driver và MyBatis chuyển dữ liệu JDBC sang `LocalDateTime` phù hợp. Cấu hình chuyển tên không quyết định ý nghĩa múi giờ hoặc toàn bộ chính sách ánh xạ thời gian.

### 3.3. Mapper interface

```java
package com.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerProfileMapper {
    CustomerProfile findById(@Param("customerId") Long customerId);
}
```

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerProfileMapper">
    <select id="findById"
            resultType="com.example.customer.CustomerProfile">
        SELECT customer_id, full_name, email_address, created_at
        FROM customer_profile
        WHERE customer_id = #{customerId}
    </select>
</mapper>
```

`resultType` là kiểu của một phần tử kết quả. Nếu phương thức trả `List<CustomerProfile>`, vẫn dùng `resultType="com.example.customer.CustomerProfile"`, không dùng `java.util.List` làm kiểu ánh xạ từng hàng.

### 3.5. Cấu hình và kết quả mong đợi

Trong cấu hình MyBatis:

```xml
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true"/>
    </settings>
</configuration>
```

Đây là phần cấu hình liên quan tới bài học; DataSource, môi trường giao dịch và đăng ký Mapper cần được bổ sung trong cấu hình hoàn chỉnh của ứng dụng.

Sau lời gọi trong một `SqlSession` đã được cấu hình:

```java
CustomerProfile profile = mapper.findById(101L);

System.out.println(profile.getCustomerId());
System.out.println(profile.getFullName());
System.out.println(profile.getEmailAddress());
System.out.println(profile.getCreatedAt());
```

Các thuộc tính mong đợi tương ứng với dữ liệu của khách hàng `101`. Việc không có alias trong câu SQL vẫn phù hợp vì tên cột và tên thuộc tính tuân theo quy ước chuyển tên.

Nếu tắt tính năng, các tên có dấu gạch dưới không tự khớp với những thuộc tính camel case trên chỉ nhờ quy ước này. Những thuộc tính không được gán có thể giữ giá trị mặc định; trong một số trường hợp không có giá trị nào được ánh xạ, kết quả đối tượng còn phụ thuộc các cấu hình xử lý hàng rỗng của MyBatis. Vì vậy, cần kiểm tra giá trị cụ thể thay vì chỉ giả định truy vấn luôn tạo một đối tượng có đầy đủ trường.

## 4. Các cách đặt cấu hình

### 4.1. MyBatis XML

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

Phần này nằm đúng vị trí `<settings>` trong cấu hình MyBatis. Nó không được đặt tùy ý trong XML Mapper chứa `<select>`, `<insert>`.

### 4.2. Cấu hình Java

```java
org.apache.ibatis.session.Configuration configuration =
    new org.apache.ibatis.session.Configuration();

configuration.setMapUnderscoreToCamelCase(true);
```

Đối tượng `Configuration` phải thực sự được dùng để xây `SqlSessionFactory` của ứng dụng. Tạo một đối tượng rồi không gắn vào factory đang sử dụng không làm thay đổi kết quả ánh xạ.

Nếu ứng dụng có nhiều `SqlSessionFactory`, mỗi factory có cấu hình riêng. Đặt đúng giá trị ở factory của một DataSource không tự thay đổi factory của DataSource khác.

### 4.3. Spring Boot với MyBatis Spring Boot Starter

Khi dùng cấu hình của starter phù hợp:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

Dạng properties tương đương:

```properties
mybatis.configuration.map-underscore-to-camel-case=true
```

Nếu ứng dụng đã chọn một tệp cấu hình MyBatis qua `config-location`, hãy quản lý các setting tại tuyến cấu hình phù hợp đó. Không cấu hình chồng cả một đối tượng `configuration` và một `config-location` mà không xét quy tắc của bộ tích hợp.

Đây là cấu hình của MyBatis. Cấu hình naming strategy của một công cụ ORM khác không tự áp dụng cho Mapper MyBatis.

## 5. Auto mapping phải đang hoạt động

`mapUnderscoreToCamelCase` quyết định cách khớp tên trong quá trình tự ánh xạ. Nếu tự ánh xạ không được áp dụng cho kết quả đó, bật chuyển tên không đủ để tạo ra việc gán giá trị.

Setting liên quan là `autoMappingBehavior`:

| Giá trị | Hành vi khái quát khi không có thiết lập ghi đè ở `resultMap` |
| --- | --- |
| `NONE` | Không tự ánh xạ theo hành vi mặc định này |
| `PARTIAL` | Tự ánh xạ các kết quả phù hợp, nhưng thận trọng với ngữ cảnh ánh xạ lồng nhau |
| `FULL` | Cho phép tự ánh xạ rộng hơn, gồm các ngữ cảnh lồng nhau |

Mặc định nền tảng là `PARTIAL`. Với truy vấn phẳng như ví dụ `CustomerProfile`, đây thường là cấu hình đủ để áp dụng quy ước tên.

Không bật `FULL` chỉ vì có một trường đang `null`. Truy vấn join và cấu trúc lồng nhau có thể chứa những tên dễ khớp vào sai đối tượng. Trước hết hãy kiểm tra nhãn cột, tên thuộc tính và hợp đồng kết quả.

Một `resultMap` có thể quy định `autoMapping` riêng. Khi đọc cấu hình, cần xét cả setting toàn cục lẫn thuộc tính tại `resultMap` cụ thể.

## 6. Alias SQL là một lựa chọn độc lập

Bạn có thể đặt nhãn cột theo đúng tên thuộc tính Java ngay trong SQL:

```xml
<select id="findByIdWithAliases"
        resultType="com.example.customer.CustomerProfile">
    SELECT customer_id AS customerId,
           full_name AS fullName,
           email_address AS emailAddress,
           created_at AS createdAt
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>
```

Khi MyBatis dùng nhãn cột và auto mapping đang được áp dụng, các alias phù hợp giúp ánh xạ mà không cần dựa vào việc bỏ dấu gạch dưới.

JDBC có thể chuẩn hóa chữ hoa/thường của alias không đặt trong dấu nháy theo quy tắc hệ quản trị. MyBatis hỗ trợ đối chiếu tên thuộc tính không phân biệt hoa/thường trong cơ chế tìm thuộc tính thông thường, nhưng vẫn nên giữ quy ước rõ ràng và kiểm tra nhãn cột thực tế nếu gặp vấn đề.

`useColumnLabel` là setting liên quan tới việc sử dụng nhãn cột do driver cung cấp; mặc định MyBatis dùng nhãn cột. Nếu dự án thay đổi setting này, không nên mặc định rằng alias tiếp tục có cùng tác dụng như trước.

So sánh ba lựa chọn:

| Cách ánh xạ | Điểm phù hợp | Điều cần quản lý |
| --- | --- | --- |
| Tên snake case + bật chuyển tên | Đối tượng phẳng có tên theo cùng quy ước | Cấu hình auto mapping và tính nhất quán của tên |
| Alias theo tên Java | Một projection có tên khác với schema hoặc muốn làm rõ hợp đồng SQL | Danh sách alias trong từng truy vấn |
| `resultMap` tường minh | Tên không theo quy ước, chuyển kiểu riêng hoặc cấu trúc phức tạp | Khai báo từng ánh xạ cần thiết |

Không cần dùng cả ba cho mọi cột. Hãy chọn mức mô tả phù hợp với truy vấn, đồng thời tránh để những ánh xạ quan trọng phụ thuộc một giả định không được kiểm thử.

## 7. Khi tên không tương ứng, hãy dùng `resultMap`

Giả sử bạn muốn DTO có `id` và `name`, trong khi bảng vẫn dùng `customer_id` và `full_name`. Chuyển snake case sẽ hướng tới `customerId` và `fullName`, không phải hai tên mới này.

Một kiểu đích minh họa:

```java
public class CustomerSummary {
    private Long id;
    private String name;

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
}
```

Ánh xạ tường minh:

```xml
<resultMap id="customerSummaryResult"
           type="com.example.customer.CustomerSummary"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="full_name" property="name"/>
</resultMap>

<select id="findSummary"
        resultMap="customerSummaryResult">
    SELECT customer_id, full_name
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>
```

Ví dụ giả định lớp được đặt trong package `com.example.customer` và Mapper có phương thức tương ứng.

`autoMapping="false"` làm rõ rằng kết quả này chỉ dùng các ánh xạ đã khai báo. Cặp `column` và `property` đã mô tả trực tiếp quan hệ nên không cần quy tắc snake case để đoán.

Nếu không tắt auto mapping, MyBatis có thể kết hợp các ánh xạ khai báo với việc tự ánh xạ các cột còn lại khi phù hợp. Có `resultMap` không tự có nghĩa toàn bộ auto mapping đã bị vô hiệu hóa.

## 8. Truy vấn join: quy ước tên không giải quyết sự mơ hồ

Một truy vấn kiểu sau dễ có nhãn cột trùng nhau:

```sql
SELECT c.id, c.name, a.id, a.city
FROM customer c
LEFT JOIN address a ON a.customer_id = c.id;
```

Ở đây có hai cột `id`. Bật chuyển tên không cho MyBatis biết cái nào là ID khách hàng và cái nào là ID địa chỉ.

Nên chủ động đặt nhãn phân biệt trong projection:

```sql
SELECT c.id AS customer_id,
       c.name AS customer_name,
       a.id AS address_id,
       a.city AS address_city
FROM customer c
LEFT JOIN address a ON a.customer_id = c.id;
```

Ví dụ join sử dụng hai bảng minh họa riêng, nhằm làm rõ vấn đề nhãn cột.

Nếu kiểu đích phẳng có các thuộc tính:

```text
customerId
customerName
addressId
addressCity
```

thì quy ước snake case có thể giúp ánh xạ bốn nhãn trên.

Nhưng nếu kiểu đích là:

```text
Customer
└── address
    ├── id
    └── city
```

thì `address_id` không tự tạo một `Address` lồng bên trong chỉ vì có chữ `address` trong tên cột. Cấu trúc quan hệ cần được mô tả bằng `association`, `collection`, ánh xạ constructor hoặc thiết kế projection phù hợp.

Đặc biệt, đừng bật auto mapping rộng hơn rồi xem đó là cách thay thế thiết kế `resultMap` cho đồ thị đối tượng. Quy ước tên chỉ hỗ trợ khớp tên; nó không suy luận đầy đủ quan hệ một-một, một-nhiều hoặc cách gộp các hàng join.

## 9. Những gì tính năng này không làm

### 9.1. Không đổi tên bảng và cột trong SQL

Bảng có cột `customer_id` thì SQL vẫn cần tham chiếu đúng cột ấy:

```sql
WHERE customer_id = ?
```

Không viết `WHERE customerId = ?` rồi mong MyBatis tự dịch sang tên cột cơ sở dữ liệu. MyBatis không diễn giải mọi định danh SQL theo quy tắc tên Java này.

### 9.2. Không đổi đường dẫn tham số đầu vào

Với POJO có thuộc tính `fullName`, placeholder đọc thuộc tính vẫn là:

```xml
#{fullName}
```

không phải:

```xml
#{full_name}
```

Nếu Mapper dùng `@Param("profile")`, đường dẫn có thể là:

```xml
#{profile.fullName}
```

`mapUnderscoreToCamelCase` phục vụ tự ánh xạ kết quả; nó không đặt thêm tên thuộc tính snake case cho đầu vào Java.

### 9.3. Không tự đổi tên khóa trong `Map`

Nếu truy vấn trả `Map<String, Object>` thay vì một POJO, các key thường đi theo nhãn cột mà MyBatis/JDBC dùng cho kết quả. Bật chuyển tên không có nghĩa các key `customer_id` sẽ được đổi thành `customerId` như một phép đổi tên toàn bộ Map.

Nếu cần hợp đồng tên key rõ ràng, hãy dùng alias thích hợp, DTO cụ thể hoặc một bước chuyển dữ liệu chủ động. Khi kiểm tra Map, chú ý cả cách driver cung cấp chữ hoa/thường của nhãn cột.

### 9.4. Không chuyển tên JSON

Tên thuộc tính JSON khi trả API thuộc trách nhiệm lớp tuần tự hóa và cấu hình tương ứng. `mapUnderscoreToCamelCase` không tự định nghĩa tên trường JSON.

### 9.5. Không quyết định mọi chuyển đổi kiểu

`created_at -> createdAt` là khớp tên. Việc chuyển `TIMESTAMP` sang `LocalDateTime`, chuỗi sang enum hoặc một cột đặc thù sang kiểu miền còn phụ thuộc kiểu dữ liệu, JDBC driver và `TypeHandler`.

Một trường có tên đúng vẫn có thể lỗi chuyển kiểu. Ngược lại, có `TypeHandler` đúng cũng không giúp một cột có nhãn sai tự tìm được thuộc tính đích.

### 9.6. Không tự chọn cách tạo đối tượng bất biến

Các ví dụ nền dùng JavaBean có constructor không tham số và setter. Với record hoặc kiểu chỉ có constructor, còn phải xét cơ chế ánh xạ constructor, tên/thứ tự đối số và cấu hình liên quan.

Bật chuyển tên không tự bảo đảm MyBatis chọn đúng constructor hoặc biết đầy đủ ý nghĩa của từng đối số.

## 10. Xử lý những tên gần giống nhưng không thực sự tương ứng

Những lỗi khó thấy thường đến từ tên có ý nghĩa gần nhau:

```text
user_name       -> userName
username        -> username
user_full_name  -> userFullName
full_name       -> fullName
```

Không nên dựa vào quy ước để giải quyết những khác biệt về từ vựng như `first_name -> givenName` hoặc `amount -> totalAmount`.

Tương tự, cột biểu thức cần một nhãn rõ ràng:

```sql
SELECT COUNT(*) AS order_count
FROM purchase_order;
```

Nếu DTO có `orderCount`, nhãn `order_count` mô tả hợp đồng phù hợp. Không dựa vào tên biểu thức `COUNT(*)` do driver cung cấp để MyBatis đoán ra thuộc tính.

Với tổng hợp nhiều cột:

```sql
SELECT customer_id,
       COUNT(*) AS order_count,
       SUM(total_amount) AS total_spent
FROM purchase_order
GROUP BY customer_id;
```

DTO phẳng có `customerId`, `orderCount`, `totalSpent` có thể theo cùng quy ước. Kiểu của `COUNT` và `SUM`, cùng khả năng `SUM` trả `NULL`, vẫn phải được lựa chọn theo truy vấn và driver.

## 11. Chẩn đoán trường bị `null` hoặc giữ giá trị mặc định

Hãy kiểm tra theo luồng dữ liệu:

```text
SQL đã trả cột đó chưa?
       |
       v
Nhãn cột thực tế là gì?
       |
       v
Có cho phép auto mapping ở kết quả này không?
       |
       v
Có bật quy tắc khớp underscore không?
       |
       v
Tên thuộc tính và khả năng ghi có phù hợp không?
       |
       v
Kiểu dữ liệu và TypeHandler có phù hợp không?
```

| Hiện tượng | Điểm cần xem |
| --- | --- |
| Các cột snake case không vào thuộc tính camel case | Cấu hình thực tế của factory, `mapUnderscoreToCamelCase`, auto mapping |
| Một cột không vào thuộc tính dù các cột khác đúng | Alias, lỗi chính tả, tên từ vựng không tương ứng |
| Có `resultMap` nhưng thuộc tính không được gán | `column`, `property`, `autoMapping` và cột thực sự có trong projection |
| Chỉ lỗi ở một DataSource | Mapper đang dùng `SqlSessionFactory` nào và cấu hình của factory đó |
| Map trả key có dấu gạch dưới | Không xem tính năng này như bộ đổi tên key cho Map |
| Join gán nhầm ID | Nhãn cột trùng, auto mapping quá rộng, cần alias hoặc `resultMap` rõ ràng |
| Lỗi chuyển kiểu dù tên đúng | Kiểu Java, kiểu JDBC và `TypeHandler` |
| SQL báo không tồn tại cột camel case | Đã dùng tên Java thay cho tên cột thật trong SQL |

Có thể kiểm tra giá trị cấu hình trên factory thực tế:

```java
boolean enabled = sqlSessionFactory
    .getConfiguration()
    .isMapUnderscoreToCamelCase();

System.out.println(enabled);
```

Giá trị này hữu ích hơn việc chỉ nhìn một tệp cấu hình có thể chưa được ứng dụng nạp.

### Phát hiện cột không ánh xạ được

MyBatis có setting liên quan:

```xml
<setting name="autoMappingUnknownColumnBehavior" value="FAILING"/>
```

Trong ngữ cảnh auto mapping, nó có thể giúp phát hiện cột hoặc thuộc tính không ánh xạ được thay vì im lặng bỏ qua. Các giá trị cấu hình gồm `NONE`, `WARNING` và `FAILING`.

Đây không phải phép kiểm tra mọi yêu cầu dữ liệu của DTO. Một thuộc tính quan trọng không xuất hiện trong câu `SELECT` vẫn cần được kiểm thử riêng. Với truy vấn phức tạp và auto mapping rộng, cần đánh giá những cột cố ý không ánh xạ để tránh các lỗi ngoài ý định.

## 12. Giữ projection và hợp đồng DTO ổn định

Câu `SELECT *` khiến tập cột phụ thuộc trực tiếp vào thay đổi schema. Một cột được thêm sau này có thể làm xuất hiện ánh xạ tự động mới, cảnh báo cột lạ hoặc sự mơ hồ trong join.

Với Mapper trả DTO cụ thể, nên liệt kê những cột cần dùng:

```sql
SELECT customer_id,
       full_name,
       email_address,
       created_at
FROM customer_profile
WHERE customer_id = ?;
```

Điều này giúp người đọc đối chiếu ngay projection với `CustomerProfile`. Nó cũng làm rõ thay đổi hợp đồng khi truy vấn được chỉnh sửa.

Bật chuyển tên không tự tạo truy vấn mới, không quyết định lazy loading và không thay đổi ranh giới giao dịch. Cache cũng không sửa một mapping sai; cache có thể chỉ giữ lại kết quả đã được ánh xạ theo cấu hình đang dùng.

Khi điều chỉnh Mapper, hãy đọc lại kết quả của một truy vấn thật thay vì chỉ sửa tên trên lớp Java rồi giả định mọi đường đọc sẽ tự đổi theo.

## 13. Kiểm thử hành vi ánh xạ

Mock Mapper không kiểm tra được `mapUnderscoreToCamelCase`. Cần một kiểm thử tích hợp chạy statement thật với cấu hình thật và dữ liệu đã biết.

Với dữ liệu mẫu của bài, phần xác nhận JUnit có thể là:

```java
CustomerProfile profile = mapper.findById(101L);

assertNotNull(profile);
assertEquals(Long.valueOf(101L), profile.getCustomerId());
assertEquals("Nguyễn Linh", profile.getFullName());
assertEquals("linh@example.com", profile.getEmailAddress());
assertEquals(
    LocalDateTime.of(2026, 1, 15, 10, 30),
    profile.getCreatedAt()
);
```

Đoạn này cần fixture cơ sở dữ liệu, Mapper, `SqlSession` hoặc ngữ cảnh Spring của bộ kiểm thử. Nếu kiểm tra thời gian trên hệ quản trị khác, phải dùng kiểu và độ chính xác phù hợp schema thực tế.

Những ca kiểm thử có ích khi dự án sử dụng:

- Cột snake case ánh xạ vào một JavaBean camel case.
- Alias có tên khác cột gốc nhưng trùng tên thuộc tính.
- Một DTO có tên không theo quy ước và được ánh xạ tường minh.
- Một projection join có nhãn cột phân biệt rõ.
- Trường có thể `NULL`, để phân biệt dữ liệu `NULL` hợp lệ với lỗi không được ánh xạ.
- Một factory khác trong ứng dụng nhiều DataSource, nếu dự án có nhiều cấu hình.

Không chỉ kiểm tra kết quả khác `null` hoặc danh sách có đúng số phần tử. Một đối tượng có thể tồn tại nhưng thiếu một trường quan trọng. Hãy xác nhận các giá trị đại diện cho hợp đồng của truy vấn.

## 14. Bài thực hành

Dùng bảng `customer_profile` và JavaBean trong bài:

1. Tạo Mapper trả `CustomerProfile` bằng `resultType`.
2. Bật `mapUnderscoreToCamelCase` trên đúng factory và xác nhận bốn thuộc tính được gán.
3. Viết một truy vấn tương đương dùng alias theo tên Java.
4. Tạo `CustomerSummary` với `id`, `name`; viết `resultMap` ánh xạ từ `customer_id`, `full_name`.
5. Thử một truy vấn biểu thức có alias `order_count` và giải thích thuộc tính Java tương ứng.
6. Nếu dùng Map, quan sát key thực tế và đối chiếu với POJO.
7. Tạo một truy vấn join minh họa có hai cột ID, đặt alias phân biệt và giải thích vì sao bật chuyển tên không tự tạo quan hệ lồng nhau.

Bài thực hành đạt yêu cầu khi bạn phân biệt được ba thứ: tên cột thật, nhãn cột do truy vấn trả và tên thuộc tính Java. Bạn cũng cần chỉ ra lúc nào quy ước đủ dùng và lúc nào hợp đồng kết quả nên được khai báo tường minh.

## 15. Các điểm cần ghi nhớ

- `mapUnderscoreToCamelCase` hỗ trợ khớp tên trong auto mapping, chẳng hạn `created_at` với `createdAt`.
- Nó không đổi SQL, placeholder đầu vào, tên JSON hoặc tự đổi mọi key của Map.
- Auto mapping phải đang được áp dụng; setting toàn cục và `autoMapping` của từng `resultMap` đều có thể ảnh hưởng.
- Alias và `resultMap` là những cách mô tả hợp đồng kết quả khi tên không theo quy ước.
- Nhãn cột trùng trong join và quan hệ lồng nhau cần được thiết kế riêng.
- Khớp đúng tên chưa bảo đảm đúng kiểu; JDBC driver và `TypeHandler` vẫn có vai trò.
- Hãy kiểm tra giá trị từng trường quan trọng trên Mapper thật, với cấu hình factory thực sự đang dùng.