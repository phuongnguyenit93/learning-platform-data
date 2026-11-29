# Ánh xạ cấu trúc lồng nhau bằng association

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách đưa kết quả về đối tượng Java. Nhiều mô hình đọc không chỉ gồm các thuộc tính phẳng: một đơn hàng có khách hàng, một nhân viên có phòng ban hoặc một hồ sơ có địa chỉ. Phần tử `<association>` trong `resultMap` giúp mô tả một thuộc tính nhận **một đối tượng liên quan**.

Bài học thuộc chương **resultMap**, tập trung vào ánh xạ cấu trúc lồng nhau bằng `association`, hai cách lấy dữ liệu quan hệ và cách biểu diễn quan hệ tùy chọn. Các nguyên tắc này liên quan trực tiếp đến Mapper, SqlSession, giao dịch, kiểm thử và tối ưu số lần truy vấn khi dùng MyBatis trong ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt một thuộc tính đối tượng dùng `association` với một danh sách dùng `collection`.
- Ánh xạ dữ liệu join vào một đối tượng con.
- Tái sử dụng resultMap con với `columnPrefix`.
- Giữ đúng ý nghĩa `NULL` khi dùng `LEFT JOIN`.
- Phân biệt nested results với nested select.
- Nhận biết nguy cơ N+1 và lựa chọn cách lấy dữ liệu theo mục đích đọc.

## 2. association mô tả một thuộc tính đối tượng

Giả sử đích Java có hình dạng:

```text
OrderView
    id
    orderNumber
    status
    customer: CustomerView
        id
        fullName
        email
```

`customer` là một thuộc tính có kiểu `CustomerView`, không phải một id vô hướng và cũng không phải danh sách khách hàng.

Khai báo tương ứng có dạng:

```xml
<association property="customer" ... />
```

Các kiểu quan hệ thường gặp:

| Hình dạng thuộc tính Java | Cách biểu diễn thường dùng |
| --- | --- |
| `Long customerId` | `<result>` cho một giá trị khóa tham chiếu |
| `CustomerView customer` | `<association>` cho một đối tượng liên quan |
| `List<OrderLineView> lines` | `<collection>` cho nhiều đối tượng |

`association` phù hợp với quan hệ một–một hoặc nhiều–một xét từ đối tượng đang được ánh xạ. Một khách hàng có thể có nhiều đơn hàng, nhưng mỗi `OrderView.customer` trong mô hình này vẫn nhận tối đa một khách hàng.

Collection bao ngoài của phương thức Mapper là chuyện khác. `List<OrderView>` có thể chứa nhiều đơn hàng, và mỗi phần tử vẫn có một association `customer`.

## 3. Hai cách cung cấp dữ liệu cho association

MyBatis hỗ trợ hai hướng chính:

```text
Nested results
    SQL join trả dữ liệu cha và con trong cùng ResultSet
        → resultMap phân chia cột và dựng đối tượng lồng nhau

Nested select
    SQL ngoài trả dữ liệu cha và khóa tham chiếu
        → association gọi một statement khác để lấy đối tượng con
```

| Tiêu chí | Nested results | Nested select |
| --- | --- | --- |
| Nguồn dữ liệu con | Các cột trong cùng ResultSet | Kết quả một truy vấn khác |
| Cấu hình nổi bật | `resultMap` hoặc khai báo ánh xạ con trực tiếp | `select` và `column` |
| Số lần truy vấn | Có thể lấy bằng một statement join | Có thể tăng theo số đối tượng cần quan hệ |
| Việc cần kiểm soát | Alias, định danh, số dòng join | Tham số truyền, thời điểm tải, số truy vấn |

Không có một cách tối ưu cho mọi tình huống. Trước hết cần biết phía đọc có luôn dùng đối tượng con hay không, dữ liệu có lớn không và một lần gọi sẽ trả bao nhiêu đối tượng cha.

## 4. Ví dụ hoàn chỉnh với dữ liệu join

### 4.1. Schema và dữ liệu

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    customer_id BIGINT,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

```sql
INSERT INTO customer (id, full_name, email, status)
VALUES (20, 'Nguyễn An', 'an.nguyen@example.test', 'ACTIVE');

INSERT INTO purchase_order (id, order_number, status, customer_id)
VALUES (100, 'ORD-100', 'PAID', 20);

INSERT INTO purchase_order (id, order_number, status, customer_id)
VALUES (101, 'ORD-101', 'DRAFT', NULL);
```

Quan hệ khách hàng trong ví dụ là tùy chọn để làm rõ cách xử lý `NULL`. Ứng dụng thật có thể yêu cầu mọi đơn hàng phải có khách hàng và dùng ràng buộc chặt hơn.

### 4.2. JavaBean cho khách hàng

```java
package com.example.order;

public class CustomerView {
    private Long id;
    private String fullName;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 4.3. JavaBean cho đơn hàng

```java
package com.example.order;

public class OrderView {
    private Long id;
    private String orderNumber;
    private String status;
    private CustomerView customer;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public CustomerView getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerView customer) {
        this.customer = customer;
    }
}
```

Hai lớp có thuộc tính ghi được để MyBatis tạo và điền dữ liệu. Không cần phía gọi tự `new CustomerView()` trước khi chạy truy vấn join này; ánh xạ lồng nhau chịu trách nhiệm dựng đối tượng con khi có dữ liệu phù hợp.

### 4.4. Mapper interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);
}
```

### 4.5. Mapper XML với resultMap con

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="customerViewMap"
               type="com.example.order.CustomerView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="fullName" column="full_name" />
        <result property="email" column="email" />
    </resultMap>

    <resultMap id="orderViewMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />

        <association property="customer"
                     resultMap="customerViewMap"
                     columnPrefix="cust_"
                     notNullColumn="id" />
    </resultMap>

    <select id="findById" resultMap="orderViewMap">
        SELECT
            po.id AS order_id,
            po.order_number AS order_number,
            po.status AS order_status,
            c.id AS cust_id,
            c.full_name AS cust_full_name,
            c.email AS cust_email
        FROM purchase_order po
        LEFT JOIN customer c
            ON c.id = po.customer_id
        WHERE po.id = #{id}
    </select>

</mapper>
```

## 5. Đọc cấu hình theo đường đi của dữ liệu

### 5.1. Thuộc tính property ở association

```xml
property="customer"
```

là tên thuộc tính của `OrderView`. Nó không phải tên bảng, tên alias SQL hoặc tên statement.

Khi dựng kết quả, MyBatis gán một `CustomerView` vào `OrderView.customer`.

### 5.2. resultMap xác định cách tạo đối tượng con

```xml
resultMap="customerViewMap"
```

tham chiếu cấu hình mô tả `CustomerView`. Map con khai báo `type` và các cặp `column`–`property` tương ứng.

Nhờ tách map con, những truy vấn khác cần cùng hình dạng khách hàng có thể dùng lại nó, miễn là hợp đồng nhãn và ý nghĩa dữ liệu phù hợp.

### 5.3. columnPrefix chia vùng nhãn kết quả

Map con dùng các tên tương đối:

```text
id
full_name
email
```

Khi association có `columnPrefix="cust_"`, các nhãn thực tế được đọc là:

```text
cust_id        → customer.id
cust_full_name → customer.fullName
cust_email     → customer.email
```

`columnPrefix` không sửa SQL hoặc tự thêm alias. Câu `SELECT` phải công bố đúng những nhãn đó.

Không viết `column="cust_id"` trong map con rồi tiếp tục truyền prefix `cust_` như thể hai lần tiền tố sẽ tự bù cho nhau. Hãy thống nhất dùng tên tương đối trong map dùng chung.

### 5.4. id của cha và con có phạm vi riêng

`order_id` định danh đơn hàng, còn `cust_id` định danh khách hàng trong cấu trúc lồng nhau. Khai báo `<id>` giúp MyBatis nhận biết các đối tượng khi xử lý kết quả phức tạp.

Không dùng cùng một nhãn `id` cho cả hai rồi trông chờ association tự biết cột thuộc bảng nào. `resultMap.column` đọc tên/nhãn trong kết quả, không diễn giải lại biểu thức như `po.id` hoặc `c.id`.

## 6. Quan hệ tùy chọn và notNullColumn

### 6.1. LEFT JOIN giữ đối tượng cha khi thiếu con

Với đơn hàng `101`, các cột `cust_id`, `cust_full_name`, `cust_email` là `NULL`. Hợp đồng mong muốn:

```text
OrderView
    id = 101
    orderNumber = ORD-101
    status = DRAFT
    customer = null
```

Một `CustomerView` có id bằng `0` hoặc mọi trường rỗng không đại diện cho khách hàng thật.

### 6.2. Điều kiện hiện diện của đối tượng con

```xml
notNullColumn="id"
```

trong association có prefix `cust_` kiểm tra cột định danh tương ứng `cust_id`. Đây là một cách công bố rõ rằng phải có dữ liệu nhận diện khách hàng thì đối tượng con mới hiện diện theo ánh xạ này.

Khi khai báo nhiều cột trong `notNullColumn`, điều kiện xét sự hiện diện dựa trên việc có ít nhất một cột trong danh sách không null. Với mô hình có khóa định danh rõ, dùng cột khóa phù hợp thường dễ hiểu hơn việc dựa vào tên hoặc email.

### 6.3. Không xóa mất tín hiệu NULL

Cách viết:

```sql
COALESCE(c.id, 0) AS cust_id
```

có thể biến quan hệ vắng mặt thành một giá trị id giả. Nếu cấu hình kiểm tra `cust_id` để quyết định tạo đối tượng con, phép biến đổi này làm thay đổi hợp đồng.

Chỉ chuẩn hóa `NULL` khi ý nghĩa nghiệp vụ cho phép. Với định danh của một quan hệ tùy chọn, giữ `NULL` thường thể hiện rõ sự vắng mặt hơn.

### 6.4. Điều kiện ở WHERE có thể thay đổi ý nghĩa LEFT JOIN

Ví dụ:

```sql
FROM purchase_order po
LEFT JOIN customer c
    ON c.id = po.customer_id
WHERE c.status = 'ACTIVE'
```

điều kiện `WHERE` loại cả những dòng không có khách hàng vì phía `c.status` là `NULL`. Nếu mục tiêu là giữ mọi đơn hàng và chỉ gắn khách hàng đang hoạt động, điều kiện có thể cần thuộc phần `ON`:

```sql
FROM purchase_order po
LEFT JOIN customer c
    ON c.id = po.customer_id
   AND c.status = 'ACTIVE'
```

Hai cách có ý nghĩa khác nhau. Association không tự khôi phục đối tượng cha đã bị điều kiện SQL loại khỏi kết quả.

## 7. Khai báo association trực tiếp trong resultMap

Khi phần ánh xạ con chỉ dùng ở một nơi và ngắn, có thể khai báo trực tiếp thay vì tham chiếu map riêng:

```xml
<association property="customer"
             javaType="com.example.order.CustomerView"
             notNullColumn="cust_id">
    <id property="id" column="cust_id" />
    <result property="fullName" column="cust_full_name" />
    <result property="email" column="cust_email" />
</association>
```

Đây là phương án thay thế cho association dùng `resultMap` và `columnPrefix` trong ví dụ trước. Ở cách này, các `column` đã viết đầy đủ prefix, nên không thêm lại `columnPrefix="cust_"`.

`javaType` mô tả lớp của đối tượng con. MyBatis có thể suy ra kiểu trong những cấu trúc JavaBean đủ rõ, nhưng khai báo tường minh giúp ví dụ dễ đọc.

Chọn cách khai báo theo mức tái sử dụng:

- Khai báo trực tiếp khi ánh xạ ngắn và chỉ có một nơi sở hữu.
- Tách resultMap khi cần dùng lại, có nhiều vai trò hoặc cấu trúc con phức tạp.
- Tránh tách quá nhiều map nhỏ khiến phải mở nhiều nơi mới hiểu một cấu trúc đơn giản.

## 8. Nested select: lấy đối tượng con bằng statement khác

Một phương án khác là câu truy vấn ngoài chỉ đọc dữ liệu đơn hàng cùng khóa tham chiếu. Association dùng khóa đó làm tham số cho câu truy vấn khách hàng.

Giữ `customerViewMap` đã khai báo ở phần trước, rồi dùng cấu hình thay thế:

```xml
<resultMap id="orderWithCustomerSelectMap"
           type="com.example.order.OrderView"
           autoMapping="false">
    <id property="id" column="order_id" />
    <result property="orderNumber" column="order_number" />
    <result property="status" column="order_status" />

    <association property="customer"
                 column="customer_id"
                 select="selectCustomerById"
                 fetchType="eager" />
</resultMap>

<select id="findById" resultMap="orderWithCustomerSelectMap">
    SELECT
        po.id AS order_id,
        po.order_number AS order_number,
        po.status AS order_status,
        po.customer_id AS customer_id
    FROM purchase_order po
    WHERE po.id = #{id}
</select>

<select id="selectCustomerById"
        parameterType="java.lang.Long"
        resultMap="customerViewMap">
    SELECT
        id,
        full_name,
        email
    FROM customer
    WHERE id = #{id}
</select>
```

Đây là phương án thay thế cho statement `findById` dùng join, không khai báo đồng thời hai statement có cùng id.

Điểm khác biệt cần đọc đúng:

| Thuộc tính | Trong ví dụ nested select |
| --- | --- |
| `property="customer"` | Nơi nhận đối tượng khách hàng |
| `column="customer_id"` | Cột từ kết quả ngoài dùng làm đầu vào cho truy vấn con |
| `select="selectCustomerById"` | Statement lấy dữ liệu khách hàng |
| `fetchType="eager"` | Yêu cầu tải quan hệ theo cách eager cho association này |

Ở đây `column` không phải tên thuộc tính bên trong `CustomerView`. Nó là cột của kết quả ngoài được dùng để chuẩn bị tham số cho statement con.

Statement con có thể chỉ được dùng nội bộ bởi association; không bắt buộc phải có một phương thức public riêng trong interface cho mọi statement được tham chiếu theo cách này.

Khi khóa tham chiếu là `NULL`, không có một khách hàng cần tra theo khóa đó trong hợp đồng này. Cần kiểm chứng rằng thuộc tính `customer` giữ đúng trạng thái vắng mặt thay vì tự thay bằng đối tượng mặc định.

### 8.1. Truyền nhiều thành phần khóa

Nếu truy vấn con cần khóa ghép, `column` có thể mô tả nhiều giá trị đầu vào:

```xml
<association property="customer"
             column="{tenantId=tenant_id, customerId=customer_id}"
             select="selectCustomerByTenantAndId" />
```

Statement con khi đó dùng các tham số có tên tương ứng như `#{tenantId}`, `#{customerId}`. Ví dụ này giả định kết quả ngoài có các cột đó và schema dùng định danh theo tenant.

Không chỉ truyền một phần khóa khi mô hình yêu cầu nhiều thành phần để xác định duy nhất khách hàng.

## 9. N+1, tải trễ và vòng đời session

### 9.1. Vì sao nested select có thể tăng số truy vấn?

Nếu truy vấn ngoài trả 100 đơn hàng và mỗi đơn hàng cần một khách hàng khác nhau, việc tải ngay từng association có thể dẫn đến một truy vấn ngoài cộng nhiều truy vấn con, thường gọi là vấn đề N+1.

Số truy vấn thực tế còn phụ thuộc dữ liệu, cache và cách tải. Nhiều đơn hàng cùng tham chiếu một khách hàng có thể được hưởng lợi từ cơ chế cache phù hợp; không nên khẳng định mọi trường hợp luôn có đúng N+1 câu SQL.

### 9.2. Lazy loading thay đổi thời điểm, không xóa chi phí

MyBatis có hỗ trợ tải trễ cho các ánh xạ phù hợp. Nếu chọn `fetchType="lazy"`, thời điểm lấy dữ liệu quan hệ có thể được trì hoãn đến lúc đối tượng được truy cập theo cơ chế proxy và cấu hình liên quan.

Điều đó có thể hữu ích khi nhiều quan hệ không được dùng. Nhưng nếu phía gọi cuối cùng truy cập mọi khách hàng, tổng chi phí truy vấn vẫn cần được đánh giá.

Cần làm rõ vòng đời SqlSession/giao dịch và những thao tác có thể kích hoạt tải, gồm cả việc chuyển đối tượng sang dạng phản hồi. Không để một thay đổi ở bước serialize vô tình quyết định hàng loạt lần truy vấn mà hợp đồng đọc chưa dự kiến.

### 9.3. Chọn chiến lược theo nhu cầu

| Nhu cầu | Hướng cần cân nhắc |
| --- | --- |
| Luôn hiển thị khách hàng cho mọi đơn hàng trong danh sách | Join với nested results hoặc cách lấy theo tập phù hợp |
| Chỉ đôi lúc cần một quan hệ, dữ liệu con lớn | Nested select/tải trễ nếu vòng đời và chi phí phù hợp |
| Nhiều cha dùng chung một tập con | Lấy theo tập khóa và ghép có chủ đích có thể phù hợp |
| Cần quan sát nhất quán qua nhiều truy vấn | Thiết kế giao dịch và mức cô lập thích hợp |

Không dùng association như một lý do để bỏ qua SQL. Cấu trúc đối tượng giống nhau vẫn có thể được tạo bằng các chiến lược truy vấn với chi phí rất khác nhau.

## 10. Mở rộng sang nhiều association hoặc nhiều tầng

### 10.1. Cùng một kiểu con ở nhiều vai trò

Một đơn hàng có thể có người mua và người nhận, đều dùng cùng hình dạng `CustomerView`:

```xml
<association property="buyer"
             resultMap="customerViewMap"
             columnPrefix="buyer_"
             notNullColumn="id" />

<association property="recipient"
             resultMap="customerViewMap"
             columnPrefix="recipient_"
             notNullColumn="id" />
```

Ví dụ mở rộng giả định DTO có các thuộc tính tương ứng và SQL trả đầy đủ các nhãn theo vai trò. Mỗi association dùng một vùng nhãn riêng; dùng chung resultMap không có nghĩa dùng chung nhãn trong cùng ResultSet.

### 10.2. Một đối tượng con lại có đối tượng con

Nếu `CustomerView` có `address`, có thể tiếp tục cấu hình một association bên trong map khách hàng. Khi dùng nhiều tầng prefix, tên đầy đủ phải phù hợp với cách các prefix được ghép qua các tầng.

Ví dụ, prefix ngoài `cust_` và prefix địa chỉ `address_` có thể dẫn đến những nhãn như `cust_address_id`. Hãy lập bảng nhãn đầy đủ trước khi viết SQL để tránh việc mỗi map nhìn riêng đều đúng nhưng khi ghép lại không tìm được cột.

Chỉ mở rộng đồ thị đến mức use case cần. Một màn hình danh sách không nhất thiết phải tải khách hàng, địa chỉ, khu vực và mọi quan hệ sâu hơn chỉ vì mô hình Java cho phép biểu diễn chúng.

## 11. Association không làm những việc gì?

### 11.1. Không tự tạo join

Khai báo `association` dùng nested results không làm MyBatis tự thêm bảng vào SQL. Truy vấn phải trả đủ cột cho đối tượng con.

### 11.2. Không tự chọn một dòng khi dữ liệu có nhiều ứng viên

Nếu một quan hệ được mô hình hóa thành một đối tượng nhưng SQL join tạo nhiều dòng con khác nhau cho một cha, association không phải chỉ dẫn “chọn bản ghi mới nhất”.

Cần ràng buộc dữ liệu hoặc SQL để xác định duy nhất dòng liên quan theo nghiệp vụ. Nếu quan hệ thật sự có nhiều phần tử, có thể cần `collection`.

### 11.3. Không tự ghi lan truyền

`association` trong resultMap mô tả cách đọc và dựng đối tượng. Nó không tự thêm/cập nhật khách hàng khi gọi một Mapper ghi đơn hàng, và không cung cấp cơ chế cascade ghi dữ liệu chỉ từ cấu hình này.

### 11.4. Không thay thế ràng buộc schema

Một khóa ngoại và một hợp đồng nhiều–một cần được thiết kế ở dữ liệu nếu ứng dụng yêu cầu. ResultMap không tự tạo khóa ngoại hoặc bảo đảm tính duy nhất của bảng được join.

## 12. Kiểm chứng cấu trúc lồng nhau

Các đoạn mã dưới đây là hướng dẫn thực hành, giả định dữ liệu và framework kiểm thử đã được chuẩn bị.

### 12.1. Có khách hàng

```java
OrderView order = mapper.findById(100L);

assertNotNull(order);
assertEquals(Long.valueOf(100L), order.getId());
assertEquals("ORD-100", order.getOrderNumber());
assertEquals("PAID", order.getStatus());

assertNotNull(order.getCustomer());
assertEquals(Long.valueOf(20L), order.getCustomer().getId());
assertEquals("Nguyễn An", order.getCustomer().getFullName());
assertEquals("an.nguyen@example.test", order.getCustomer().getEmail());
```

Id cha và id con khác nhau giúp phát hiện nhầm nhãn. Không chỉ kiểm tra `order.getCustomer() != null` vì đối tượng con có thể được tạo nhưng điền sai thuộc tính.

### 12.2. Không có khách hàng

```java
OrderView order = mapper.findById(101L);

assertNotNull(order);
assertEquals(Long.valueOf(101L), order.getId());
assertNull(order.getCustomer());
```

### 12.3. Không có đơn hàng

```java
assertNull(mapper.findById(999L));
```

Với phương thức chọn một đối tượng trong ví dụ, không có dòng cha là trường hợp khác với có dòng cha nhưng association tùy chọn vắng mặt.

### 12.4. Kiểm tra số truy vấn khi chọn nested select

Nếu hiệu năng của danh sách phụ thuộc số lần truy vấn, hãy quan sát SQL trong một ca tích hợp có dữ liệu đại diện. Xác định rõ cache/session đang ở trạng thái nào và quan hệ nào thực sự được truy cập.

Một ca chỉ có một đơn hàng không làm lộ chi phí lấy quan hệ cho hàng trăm đơn hàng. Ngược lại, chỉ đếm câu SQL mà không kiểm tra dữ liệu cũng chưa xác nhận association được ánh xạ đúng.

## 13. Bài tập thực hành

### Bài tập 1: dựng quan hệ nhân viên–phòng ban

Cho `EmployeeView` có `id`, `fullName`, `DepartmentView department`. Viết:

1. JavaBean cho đối tượng phòng ban.
2. ResultMap con và association trong map nhân viên.
3. Câu SQL join có alias không trùng.
4. Kỳ vọng khi nhân viên chưa thuộc phòng ban.

### Bài tập 2: chuyển từ join sang nested select

Với ví dụ đơn hàng trong bài, thay cách join bằng một statement lấy khách hàng riêng. Chỉ ra vai trò của `column` và `select` trong association, rồi giải thích khi nào phương án này có thể làm số truy vấn tăng mạnh.

### Bài tập 3: tìm lỗi prefix

Map con dùng cột `cust_id`, nhưng association cũng khai báo `columnPrefix="cust_"`. Hãy sửa để map con dùng tên tương đối và liệt kê các alias SQL cần trả.

### Bài tập 4: đánh giá quan hệ thật sự

Một nhân viên có nhiều địa chỉ giao nhận nhưng DTO chỉ có `AddressView address`. Hãy xác định cần chọn một địa chỉ theo quy tắc nghiệp vụ hay đổi sang collection. Vì sao `association` không tự quyết định địa chỉ nào là địa chỉ chính?

## 14. Ghi nhớ

`association` ánh xạ một thuộc tính đối tượng liên quan. Với nested results, SQL join trả dữ liệu con trong cùng ResultSet; với nested select, một statement khác lấy dữ liệu con từ khóa của kết quả ngoài.

Hãy giữ nhãn cột duy nhất, định danh đúng và ý nghĩa `NULL` rõ ràng. Chọn cách lấy quan hệ theo mục đích đọc, rồi kiểm chứng cả cấu trúc dữ liệu lẫn số lần truy vấn khi điều đó ảnh hưởng đến ứng dụng.