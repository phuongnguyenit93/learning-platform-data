# Ánh xạ quan hệ một–một và một–nhiều

Dữ liệu quan hệ được lưu thành các hàng trong nhiều bảng, còn ứng dụng Java thường muốn đọc một cấu trúc có đối tượng lồng nhau và danh sách con. MyBatis nối hai hình dạng đó bằng SQL do bạn viết và `resultMap` mô tả cách xây đối tượng.

Với một quan hệ có một đối tượng liên quan, dùng `association`. Với một quan hệ có nhiều phần tử liên quan, dùng `collection`. Hai phần tử này không tạo ràng buộc cơ sở dữ liệu và không tự quyết định truy vấn cần chạy; chúng mô tả cách kết quả được đưa về Java.

Bài này mở đầu chương **Quan hệ dữ liệu** của module **MYBATIS**. Chúng ta sẽ đi từ schema một–một và một–nhiều đến Mapper, SQL JOIN, `resultMap`, truy vấn lồng, giao dịch và kiểm thử. Mục tiêu là giữ việc viết SQL chủ động nhưng ánh xạ tham số và kết quả nhất quán, đồng thời kiểm soát số truy vấn và kích thước dữ liệu đọc.

## 1. Phân biệt quan hệ trong schema và hình dạng Java

Ví dụ:

```text
Khách hàng
├── Một hồ sơ mở rộng, có thể chưa được tạo
└── Nhiều đơn hàng, có thể chưa có đơn nào
```

Ở phía Java:

```java
private ProfileView profile;
private List<OrderSummary> orders;
```

Ở phía MyBatis:

```xml
<association property="profile" .../>
<collection property="orders" .../>
```

Ở phía cơ sở dữ liệu, ràng buộc mới là thứ bảo đảm số lượng quan hệ hợp lệ:

- Khóa ngoại bảo đảm giá trị tham chiếu trỏ tới hàng cha phù hợp.
- Khóa duy nhất hoặc khóa chính trên khóa ngoại có thể giới hạn mỗi cha chỉ có tối đa một hàng hồ sơ.
- Khóa ngoại không duy nhất ở bảng đơn cho phép một khách hàng có nhiều đơn.

`association` không tự biến một bảng có nhiều hàng cùng khách hàng thành quan hệ một–một. Nếu dữ liệu hoặc SQL vi phạm giả định đó, kết quả có thể mơ hồ hoặc không đúng hợp đồng.

## 2. Một–một không chỉ là một khóa ngoại

Giả sử bảng hồ sơ chỉ có:

```sql
customer_id BIGINT REFERENCES customer(id)
```

Nếu không có ràng buộc duy nhất phù hợp, nhiều hàng hồ sơ vẫn có thể cùng tham chiếu một khách hàng. Đây chưa đủ để bảo đảm mỗi khách hàng có tối đa một hồ sơ.

Trong ví dụ của bài, bảng hồ sơ dùng khóa chính chia sẻ với khách hàng:

```sql
CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY,
    phone VARCHAR(30) NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

Vì `customer_id` là khóa chính, một khách hàng không thể có hai hàng hồ sơ cùng khóa đó.

Tuy nhiên, ràng buộc này không bắt buộc mọi khách hàng phải có hồ sơ. Quan hệ theo hướng khách hàng sang hồ sơ là **không hoặc một**, thường được biểu diễn bằng `profile == null` khi chưa có hồ sơ.

Hãy phân biệt:

```text
Tối đa một hồ sơ: được giới hạn bởi khóa duy nhất/khóa chính phù hợp
Bắt buộc có hồ sơ: còn cần một chính sách dữ liệu và nghiệp vụ tương ứng
```

## 3. Schema và dữ liệu đầy đủ

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY,
    phone VARCHAR(30) NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE INDEX idx_purchase_order_customer
    ON purchase_order(customer_id);
```

Sơ đồ quan hệ:

```mermaid
erDiagram
    CUSTOMER ||--o| CUSTOMER_PROFILE : has
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    CUSTOMER {
        bigint id PK
        varchar name
    }
    CUSTOMER_PROFILE {
        bigint customer_id PK,FK
        varchar phone
    }
    PURCHASE_ORDER {
        bigint id PK
        bigint customer_id FK
        decimal total_amount
    }
```

Dữ liệu thực hành:

```sql
INSERT INTO customer (id, name)
VALUES (101, 'Nguyễn Linh');

INSERT INTO customer (id, name)
VALUES (102, 'Trần An');

INSERT INTO customer (id, name)
VALUES (103, 'Lê Bình');

INSERT INTO customer_profile (customer_id, phone)
VALUES (101, '0901000001');

INSERT INTO customer_profile (customer_id, phone)
VALUES (103, NULL);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1001, 101, 100.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1002, 101, 150.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1003, 103, 250.00);
```

Các trường hợp được tạo ra:

| Khách hàng | Hồ sơ | Đơn hàng |
| --- | --- | --- |
| `101` | Có hồ sơ và số điện thoại | Hai đơn |
| `102` | Chưa có hồ sơ | Chưa có đơn |
| `103` | Có hồ sơ nhưng số điện thoại null | Một đơn |

Khách hàng `103` giúp phân biệt “không có hồ sơ” với “có hồ sơ nhưng một thuộc tính chưa có giá trị”.

## 4. Mô hình Java cho kết quả đọc

### 4.1. Hồ sơ

```java
package com.example.customer;

public class ProfileView {
    private Long customerId;
    private String phone;

    public ProfileView() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }
}
```

### 4.2. Một đơn hàng

```java
package com.example.customer;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private BigDecimal totalAmount;

    public OrderSummary() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 4.3. Khách hàng chứa một đối tượng và một tập phần tử

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerDetail {
    private Long id;
    private String name;
    private ProfileView profile;
    private List<OrderSummary> orders = new ArrayList<>();

    public CustomerDetail() {
    }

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

    public ProfileView getProfile() {
        return profile;
    }

    public void setProfile(ProfileView profile) {
        this.profile = profile;
    }

    public List<OrderSummary> getOrders() {
        return orders;
    }

    public void setOrders(List<OrderSummary> orders) {
        this.orders = orders;
    }
}
```

Đây là mô hình đọc theo nhu cầu truy vấn, không phải yêu cầu phải sao chép toàn bộ schema vào một đồ thị Java duy nhất. Một màn hình chỉ cần tên và tổng số đơn có thể dùng projection nhỏ hơn.

## 5. Viết JOIN với nhãn cột rõ ràng

```sql
SELECT c.id AS customer_id,
       c.name AS customer_name,
       p.customer_id AS profile_customer_id,
       p.phone AS profile_phone,
       o.id AS order_id,
       o.total_amount AS order_total_amount
FROM customer c
LEFT JOIN customer_profile p ON p.customer_id = c.id
LEFT JOIN purchase_order o ON o.customer_id = c.id
ORDER BY c.id, o.id;
```

Kết quả khái niệm:

| Khách hàng | ID hồ sơ | Điện thoại | ID đơn |
| --- | --- | --- | --- |
| 101 | 101 | 0901000001 | 1001 |
| 101 | 101 | 0901000001 | 1002 |
| 102 | `NULL` | `NULL` | `NULL` |
| 103 | 103 | `NULL` | 1003 |

Có bốn hàng SQL nhưng chỉ có ba khách hàng. Thông tin hồ sơ của khách hàng `101` lặp lại vì khách hàng ấy có hai đơn.

Alias phân biệt vai trò của từng ID. Không dùng những cột cùng nhãn `id` rồi mong tên bảng SQL tự giúp MyBatis biết dữ liệu nào thuộc đối tượng nào.

`LEFT JOIN` giữ khách hàng không có quan hệ con. Đổi sang `INNER JOIN` là thay đổi ý nghĩa tập kết quả, không chỉ là một lựa chọn cú pháp.

## 6. Ánh xạ một–một bằng `association`, một–nhiều bằng `collection`

Mapper:

```java
package com.example.customer;

import java.util.List;

public interface CustomerMapper {
    List<CustomerDetail> findAllDetails();
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerDetailResult"
               type="com.example.customer.CustomerDetail"
               autoMapping="false">
        <id column="customer_id" property="id"/>
        <result column="customer_name" property="name"/>

        <association property="profile"
                     javaType="com.example.customer.ProfileView"
                     notNullColumn="profile_customer_id"
                     autoMapping="false">
            <id column="profile_customer_id" property="customerId"/>
            <result column="profile_phone" property="phone"/>
        </association>

        <collection property="orders"
                    ofType="com.example.customer.OrderSummary"
                    notNullColumn="order_id"
                    autoMapping="false">
            <id column="order_id" property="id"/>
            <result column="order_total_amount" property="totalAmount"/>
        </collection>
    </resultMap>

    <select id="findAllDetails"
            resultMap="customerDetailResult">
        SELECT c.id AS customer_id,
               c.name AS customer_name,
               p.customer_id AS profile_customer_id,
               p.phone AS profile_phone,
               o.id AS order_id,
               o.total_amount AS order_total_amount
        FROM customer c
        LEFT JOIN customer_profile p ON p.customer_id = c.id
        LEFT JOIN purchase_order o ON o.customer_id = c.id
        ORDER BY c.id, o.id
    </select>
</mapper>
```

Các vai trò chính:

| Khai báo | Ý nghĩa |
| --- | --- |
| `resultMap.type` | Kiểu khách hàng gốc |
| `association.property` | Thuộc tính giữ một đối tượng liên quan |
| `association.javaType` | Kiểu đối tượng liên quan khi cần chỉ rõ |
| `collection.property` | Thuộc tính giữ tập phần tử |
| `collection.ofType` | Kiểu một phần tử trong tập |
| `<id>` tại mỗi cấp | Định danh đối tượng ở cấp ánh xạ đó |

Danh sách `List<CustomerDetail>` ngoài cùng được mô tả ở kiểu trả về Mapper. Nó khác `orders` bên trong mỗi khách hàng.

## 7. MyBatis xây đồ thị như thế nào?

Với hai hàng đầu:

```text
Hàng 1
customer_id = 101
profile_customer_id = 101
order_id = 1001

Hàng 2
customer_id = 101
profile_customer_id = 101
order_id = 1002
```

Các định danh cho MyBatis thông tin để nhận diện lại cùng khách hàng và cùng hồ sơ, đồng thời thêm hai đơn khác nhau.

Kết quả mong muốn:

```text
CustomerDetail 101
├── name = Nguyễn Linh
├── profile
│   ├── customerId = 101
│   └── phone = 0901000001
└── orders
    ├── OrderSummary 1001
    └── OrderSummary 1002
```

Không dùng tên khách hàng hoặc số tiền làm định danh thay cho khóa nếu các giá trị ấy có thể trùng.

MyBatis có cơ chế suy ra khóa kết quả trong các trường hợp không khai báo `<id>`, nhưng với nested result mapping, định danh tường minh giúp hợp đồng rõ ràng và tránh phụ thuộc vào những cột không phù hợp.

Với khóa ghép, khai báo đủ những thành phần cần để phân biệt đối tượng. Một `customer_id` chỉ duy nhất bên trong một tenant không phải định danh đầy đủ cho truy vấn đi qua nhiều tenant.

## 8. Phân biệt không có đối tượng với thuộc tính null

Với khách hàng `102`:

```text
profile_customer_id = NULL
profile_phone = NULL
```

nên:

```text
profile = null
orders = []
```

Với khách hàng `103`:

```text
profile_customer_id = 103
profile_phone = NULL
```

nên:

```text
profile != null
profile.customerId = 103
profile.phone = null
```

Đó là lý do `notNullColumn` của hồ sơ dùng khóa `profile_customer_id`, không dùng cột `profile_phone` có thể null dù hồ sơ tồn tại.

Với collection, `notNullColumn="order_id"` giúp tránh thêm một phần tử con toàn null cho khách hàng chưa có đơn.

Đừng dùng `COALESCE` để thay ID con null thành `0` chỉ để làm các trường khác null ít hơn. Một giá trị thay thế ở cột định danh có thể khiến mapping hoặc mã nghiệp vụ hiểu nhầm rằng quan hệ tồn tại.

## 9. Tách resultMap con để tái sử dụng

Khi hồ sơ hoặc đơn hàng được đọc ở nhiều truy vấn, có thể tách mapping con và dùng `columnPrefix`.

Ví dụ phần hồ sơ:

```xml
<resultMap id="profileResult"
           type="com.example.customer.ProfileView"
           autoMapping="false">
    <id column="customer_id" property="customerId"/>
    <result column="phone" property="phone"/>
</resultMap>
```

Trong resultMap cha:

```xml
<association property="profile"
             resultMap="profileResult"
             columnPrefix="profile_"
             notNullColumn="customer_id"/>
```

Các nhãn hiệu lực là:

```text
customer_id + profile_ -> profile_customer_id
phone + profile_       -> profile_phone
```

Prefix được ghép vào tên cột tương đối của mapping con. Nó không tự viết alias trong SQL; projection vẫn phải cung cấp những nhãn đó.

Cơ chế tương tự dùng được cho `<collection>` tham chiếu resultMap phần tử. Không ghi prefix cả trong tên cột con lẫn nơi tham chiếu nếu điều đó làm tiền tố bị lặp.

## 10. Truy vấn lồng là một lựa chọn khác

Thay vì JOIN mọi dữ liệu trong một ResultSet, có thể lấy khách hàng trước rồi dùng statement khác nạp từng quan hệ.

Ví dụ một resultMap khác trong cùng namespace:

```xml
<resultMap id="customerDetailBySelect"
           type="com.example.customer.CustomerDetail"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="customer_name" property="name"/>

    <association property="profile"
                 column="{customerId=customer_id}"
                 select="selectProfile"
                 fetchType="eager"/>

    <collection property="orders"
                column="{customerId=customer_id}"
                select="selectOrders"
                fetchType="eager"/>
</resultMap>

<select id="findAllDetailsBySelect"
        resultMap="customerDetailBySelect">
    SELECT id AS customer_id, name AS customer_name
    FROM customer
    ORDER BY id
</select>

<select id="selectProfile"
        parameterType="map"
        resultType="com.example.customer.ProfileView">
    SELECT customer_id AS customerId, phone
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>

<select id="selectOrders"
        parameterType="map"
        resultType="com.example.customer.OrderSummary">
    SELECT id, total_amount AS totalAmount
    FROM purchase_order
    WHERE customer_id = #{customerId}
    ORDER BY id
</select>
```

Mapper có thể thêm:

```java
List<CustomerDetail> findAllDetailsBySelect();
```

`column="{customerId=customer_id}"` chuyển giá trị cột của hàng cha thành tham số có tên `customerId` cho statement con.

Đừng nhầm `column` ở nested select với một `<id>` của đối tượng con. Ở đây nó mô tả đầu vào của truy vấn khác.

Statement con của collection vẫn dùng `OrderSummary` làm kiểu mỗi kết quả. Nó không khai báo `resultType="List"`.

## 11. Chọn JOIN, nested select hay lấy theo lô

| Cách đọc | Điểm phù hợp | Chi phí cần quản lý |
| --- | --- | --- |
| JOIN và nested resultMap | Cần đồ thị đầy đủ, quan hệ có kích thước phù hợp | Lặp cột cha, số hàng tăng theo số con |
| Nested select eager | Truy vấn con tách rõ, cần quan hệ ngay | Có thể tạo N+1 |
| Nested select lazy | Chỉ một số nơi cần truy cập quan hệ | Truy vấn phát sinh lúc truy cập, vòng đời phiên |
| Lấy cha rồi lấy con theo lô | Trang cha có nhiều đối tượng, muốn tránh N truy vấn riêng | Cần nhóm và gán kết quả rõ ràng |

Với N khách hàng và hai quan hệ eager qua nested select, một kiểu chi phí thường gặp là một truy vấn cha cộng hai truy vấn cho mỗi khách hàng. Cache và dữ liệu tham số có thể ảnh hưởng số lần thực thi thật, nhưng không nên mặc định cache sẽ che chi phí thiết kế.

Lazy loading chỉ trì hoãn, không tự gom các truy vấn riêng thành truy vấn theo lô. Truy cập collection, serialize đối tượng hoặc ghi log có thể dẫn tới nạp dữ liệu theo cấu hình proxy và trigger thực tế.

Khi lấy theo lô, một thiết kế có thể:

1. Lấy trang khách hàng.
2. Lấy các hồ sơ theo tập ID khách hàng.
3. Lấy các đơn theo tập ID khách hàng.
4. Nhóm và gán chúng vào đúng đối tượng cha.

Cần xử lý danh sách ID rỗng và giới hạn số tham số của hệ quản trị. Đây là một chiến lược được triển khai có chủ đích, không phải hành vi tự động của `<collection select="...">`.

## 12. Phân trang và nhiều quan hệ một–nhiều

### 12.1. Phân trang đúng đơn vị

Nếu giới hạn trực tiếp số hàng của truy vấn JOIN, một khách hàng nhiều đơn có thể chiếm nhiều hàng. Trang có thể thiếu khách hàng hoặc chỉ có một phần collection con.

Nếu mục tiêu là trang khách hàng, hãy thiết kế việc chọn trang cha trước rồi lấy các quan hệ cần thiết, bằng một truy vấn dẫn xuất/CTE phù hợp hệ quản trị hoặc bằng các truy vấn riêng có kiểm soát.

Tổng số dùng cho phân trang cũng phải đếm khách hàng, không vô tình đếm các hàng join.

### 12.2. Join nhiều tập con có thể nhân dữ liệu

Một khách hàng có hai đơn và ba nhãn có thể tạo sáu tổ hợp hàng nếu join cả hai quan hệ một–nhiều trong một câu lệnh.

Các `<id>` phù hợp giúp nhận diện phần tử khi xây đồ thị, nhưng không loại bỏ chi phí các hàng được cơ sở dữ liệu xử lý và truyền về.

Nếu chỉ cần tổng số đơn hoặc tổng tiền, dùng projection tổng hợp có thể phù hợp hơn việc nạp toàn bộ đồ thị rồi tính trong Java.

## 13. Điều kiện lọc cần khớp ý nghĩa quan hệ trả về

Với `LEFT JOIN`, điều kiện phía con đặt trong `WHERE` có thể loại các cha không có con:

```sql
WHERE o.total_amount > 100
```

Nếu yêu cầu là giữ mọi khách hàng nhưng chỉ đưa các đơn thỏa điều kiện vào collection, điều kiện cần được thiết kế theo mục tiêu đó ở JOIN hoặc truy vấn con.

Một yêu cầu khác là “chỉ lấy khách hàng có ít nhất một đơn trên 100, nhưng trả toàn bộ đơn của họ”. Nó không giống “collection chỉ có các đơn trên 100”. Có thể cần `EXISTS` để lọc cha và một đường lấy toàn bộ con riêng.

Hãy xác định liệu `orders` là toàn bộ đơn hay chỉ là tập đã lọc. Tên thuộc tính và hợp đồng phía gọi cần phản ánh điều đó, tránh để một collection không đầy đủ được dùng như toàn bộ lịch sử.

## 14. Giao dịch và thao tác ghi không tự đi theo đồ thị

Khai báo `association` và `collection` chủ yếu mô tả cách đọc kết quả. Nó không tự tạo cascade insert/update/delete hoặc tự ghi những thay đổi trên các đối tượng con.

Ví dụ sửa:

```java
customer.getOrders().add(newOrder);
```

không tự phát sinh `INSERT` chỉ vì `orders` đã được khai báo bằng `<collection>`. Ứng dụng cần gọi các statement ghi được thiết kế tương ứng.

Nếu thêm khách hàng, hồ sơ và đơn trong cùng một nghiệp vụ, hãy quản lý giao dịch để các thao tác cần nguyên tử cùng commit hoặc cùng rollback. Khi khóa cha do cơ sở dữ liệu sinh, phải nhận được khóa trước khi dùng làm khóa ngoại ở các lệnh con.

Với cách đọc bằng nhiều truy vấn, mức nhất quán giữa các lần đọc phụ thuộc giao dịch và mức cô lập. Một annotation chỉ định đọc không tự bảo đảm mọi hệ quản trị luôn cung cấp cùng một snapshot theo mọi cấu hình.

Trong Spring Boot, Mapper cần dùng đúng DataSource và transaction manager. Với lazy loading, nên hoàn thành việc nạp hoặc chuyển sang DTO trong phạm vi phiên/giao dịch được quản lý phù hợp, thay vì dựa vào một phiên đã đóng.

## 15. Kiểm thử cả cấu trúc và dữ liệu

Với fixture nền, phần xác nhận JUnit có thể là:

```java
List<CustomerDetail> customers = mapper.findAllDetails();

assertEquals(3, customers.size());

CustomerDetail linh = customers.get(0);
assertEquals(Long.valueOf(101L), linh.getId());
assertNotNull(linh.getProfile());
assertEquals(Long.valueOf(101L), linh.getProfile().getCustomerId());
assertEquals("0901000001", linh.getProfile().getPhone());
assertEquals(2, linh.getOrders().size());
assertEquals(Long.valueOf(1001L), linh.getOrders().get(0).getId());
assertEquals(Long.valueOf(1002L), linh.getOrders().get(1).getId());

CustomerDetail an = customers.get(1);
assertEquals(Long.valueOf(102L), an.getId());
assertNull(an.getProfile());
assertNotNull(an.getOrders());
assertTrue(an.getOrders().isEmpty());

CustomerDetail binh = customers.get(2);
assertEquals(Long.valueOf(103L), binh.getId());
assertNotNull(binh.getProfile());
assertEquals(Long.valueOf(103L), binh.getProfile().getCustomerId());
assertNull(binh.getProfile().getPhone());
assertEquals(1, binh.getOrders().size());
```

Đoạn kiểm tra cần fixture, Mapper thật, JUnit và vòng đời `SqlSession` hoặc ngữ cảnh Spring đã được cấu hình. Kiểm tra theo vị trí dựa trên `ORDER BY` của SQL mẫu.

Những ca có giá trị khác:

- Không có khách hàng: danh sách gốc rỗng.
- Nhiều khách hàng có cùng tên nhưng khác ID.
- Hai con khác ID nhưng có giá trị hiển thị giống nhau.
- Dữ liệu nullable trong đối tượng con vẫn hiện diện.
- Khóa ghép trong mô hình đa tenant.
- Phân trang không cắt dở collection con.
- Nested select có số truy vấn đúng ngân sách đọc.

Mock Mapper không kiểm tra SQL, định danh hay `notNullColumn`. Kiểm thử tích hợp mới chứng minh đồ thị được tạo đúng qua MyBatis và JDBC.

## 16. Các lỗi thường gặp

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Một khách hàng bị lặp ở danh sách gốc | Định danh cha, alias và cấu trúc nested resultMap |
| Hồ sơ không null khi thật sự không tồn tại | Cột hiện diện, giá trị thay thế trong SQL và `notNullColumn` |
| Hồ sơ mất khi chỉ số điện thoại null | Đang dùng cột nghiệp vụ nullable làm điều kiện hiện diện |
| Collection có một phần tử toàn null | `LEFT JOIN` và điều kiện hiện diện của con |
| Con bị thiếu hoặc gộp nhầm | ID con, khóa ghép và projection |
| SQL có nhiều hồ sơ cho cùng khách hàng | Ràng buộc schema hoặc điều kiện JOIN không giữ quan hệ một–một |
| Nạp danh sách làm phát sinh nhiều truy vấn | Nested select eager hoặc truy cập nhiều quan hệ lazy |
| Trang có ít cha hơn mong muốn | Phân trang trên hàng join thay vì đối tượng cha |
| Sửa đồ thị Java nhưng cơ sở dữ liệu không thay đổi | Chưa gọi các statement ghi tương ứng |

Cache không sửa một mapping sai hoặc một schema thiếu ràng buộc. `TypeHandler` có thể giải quyết chuyển kiểu của một cột, nhưng không thay thế cách mô tả quan hệ và định danh đối tượng.

## 17. Bài thực hành

1. Tạo schema có hồ sơ dùng khóa chính chia sẻ và bảng đơn có khóa ngoại không duy nhất.
2. Viết SQL JOIN với alias riêng cho từng cấp.
3. Tạo resultMap dùng `association` cho hồ sơ và `collection` cho đơn.
4. Xác nhận ba khách hàng có cấu trúc đúng theo fixture.
5. Tách một resultMap con để tái sử dụng với `columnPrefix`.
6. Viết một phiên bản nested select và quan sát số truy vấn thực tế.
7. Thử một điều kiện lọc đơn, ghi rõ bạn đang lọc cha hay lọc phần tử trong collection.
8. Mô tả cách thêm một khách hàng cùng hồ sơ và đơn trong một giao dịch, nêu những statement ghi cần gọi.

Bạn hoàn thành bài khi có thể phân biệt ràng buộc quan hệ trong schema, hình dạng đối tượng Java và chiến lược SQL dùng để nạp dữ liệu.

## 18. Các điểm cần ghi nhớ

- Một–một cần ràng buộc duy nhất phù hợp, không chỉ một khóa ngoại.
- `association` ánh xạ một đối tượng; `collection` ánh xạ tập phần tử bên trong cha.
- Alias và `<id>` tại các cấp giúp xây đồ thị đúng từ các hàng JOIN.
- Dùng cột hiện diện đáng tin cậy để phân biệt không có con với con có thuộc tính null.
- JOIN, nested select và lấy theo lô có chi phí khác nhau; lazy loading chỉ trì hoãn việc đọc.
- Phân trang và lọc phải theo đúng đơn vị, đúng mức đầy đủ của quan hệ cần trả.
- Mapping đọc không tự thực hiện cascade ghi; ứng dụng vẫn chủ động SQL và giao dịch.
- Kiểm thử cần xác nhận số cha, số con, định danh và dữ liệu của từng quan hệ quan trọng.