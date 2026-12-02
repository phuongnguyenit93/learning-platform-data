# Ánh xạ tập phần tử bằng `collection`

Một truy vấn quan hệ một-nhiều thường trả nhiều hàng SQL cho cùng một đối tượng cha. Ví dụ, khách hàng có hai đơn hàng sẽ xuất hiện hai lần trong kết quả join. Phần tử `<collection>` trong `resultMap` cho MyBatis biết các giá trị của đối tượng con cần được đưa vào một tập phần tử thuộc đối tượng cha.

Bài này thuộc chương **resultMap** của module **MYBATIS**. Chúng ta sẽ chủ động viết SQL, khai báo định danh cha và con, xử lý khách hàng không có đơn, tái sử dụng resultMap con và so sánh hai cách nạp collection: từ kết quả join hoặc từ truy vấn lồng. Nội dung cũng liên hệ `SqlSession`, giao dịch, kiểm thử và tối ưu truy vấn để đồ thị đối tượng đúng cả dữ liệu lẫn chi phí đọc.

## 1. Collection bên trong khác danh sách bên ngoài

Giả sử Mapper trả:

```java
List<CustomerWithOrders> findAllWithOrders();
```

Mỗi `CustomerWithOrders` lại có:

```java
private List<OrderSummary> orders;
```

Hai danh sách có vai trò khác nhau:

```text
List<CustomerWithOrders>        danh sách kết quả của Mapper
├── Customer A
│   └── orders                  collection thuộc khách hàng A
│       ├── Order 1
│       └── Order 2
└── Customer B
    └── orders                  collection thuộc khách hàng B
        └── rỗng
```

- Kiểu trả về Mapper mô tả danh sách khách hàng bên ngoài.
- `<collection property="orders">` mô tả tập đơn hàng bên trong mỗi khách hàng.
- Kiểu phần tử của collection là `OrderSummary`, không phải `List`.

`resultType="java.util.List"` không thay thế được cấu trúc ánh xạ này. Với một đồ thị cha-con, hãy dùng `resultMap` phù hợp.

## 2. Schema và dữ liệu thực hành

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

INSERT INTO customer (id, name)
VALUES (101, 'Nguyễn Linh');

INSERT INTO customer (id, name)
VALUES (102, 'Trần An');

INSERT INTO customer (id, name)
VALUES (103, 'Lê Bình');

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1001, 101, 100.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1002, 101, 100.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1003, 103, 250.00);
```

Dữ liệu cố ý có:

- Khách hàng `101` có hai đơn khác ID nhưng cùng số tiền.
- Khách hàng `102` chưa có đơn.
- Khách hàng `103` có một đơn.

Hai đơn cùng số tiền giúp kiểm chứng rằng định danh phần tử là ID đơn, không phải một giá trị hiển thị có thể trùng nhau.

## 3. Mô hình Java của cha và con

### 3.1. Một phần tử đơn hàng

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

### 3.2. Khách hàng chứa collection

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerWithOrders {
    private Long id;
    private String name;
    private List<OrderSummary> orders = new ArrayList<>();

    public CustomerWithOrders() {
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

    public List<OrderSummary> getOrders() {
        return orders;
    }

    public void setOrders(List<OrderSummary> orders) {
        this.orders = orders;
    }
}
```

Collection được khởi tạo bằng một danh sách có thể thay đổi. MyBatis cần một đối tượng phù hợp để thêm các phần tử hoặc thiết lập collection trong quá trình ánh xạ.

Không dùng một danh sách bất biến rỗng rồi giả định bộ ánh xạ luôn có thể gọi `add`. Với một mô hình bất biến, cần một thiết kế ánh xạ và khởi tạo khác phù hợp thay vì sao chép nguyên ví dụ JavaBean này.

## 4. Viết SQL với nhãn cột phân biệt rõ

```sql
SELECT c.id AS customer_id,
       c.name AS customer_name,
       o.id AS order_id,
       o.total_amount AS order_total_amount
FROM customer c
LEFT JOIN purchase_order o ON o.customer_id = c.id
ORDER BY c.id, o.id;
```

Kết quả SQL khái niệm:

| `customer_id` | `customer_name` | `order_id` | `order_total_amount` |
| --- | --- | --- | --- |
| 101 | Nguyễn Linh | 1001 | 100.00 |
| 101 | Nguyễn Linh | 1002 | 100.00 |
| 102 | Trần An | `NULL` | `NULL` |
| 103 | Lê Bình | 1003 | 250.00 |

Có bốn hàng SQL nhưng chỉ có ba khách hàng. MyBatis cần nhận ra hai hàng đầu thuộc cùng một đối tượng cha và chứa hai đối tượng con khác nhau.

Alias giúp tránh nhầm hai cột cùng tên `id`. Không nên dùng `SELECT c.*, o.*` rồi để ánh xạ quan hệ phụ thuộc vào các nhãn cột bị trùng.

`LEFT JOIN` giữ khách hàng chưa có đơn. Nếu dùng `INNER JOIN`, khách hàng `102` sẽ không xuất hiện; `<collection>` không tự tạo lại đối tượng cha bị SQL loại khỏi kết quả.

## 5. Ánh xạ collection trực tiếp từ kết quả join

### 5.1. Mapper interface

```java
package com.example.customer;

import java.util.List;

public interface CustomerMapper {
    List<CustomerWithOrders> findAllWithOrders();
}
```

### 5.2. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerWithOrdersResult"
               type="com.example.customer.CustomerWithOrders"
               autoMapping="false">
        <id column="customer_id" property="id"/>
        <result column="customer_name" property="name"/>

        <collection property="orders"
                    ofType="com.example.customer.OrderSummary"
                    notNullColumn="order_id"
                    autoMapping="false">
            <id column="order_id" property="id"/>
            <result column="order_total_amount" property="totalAmount"/>
        </collection>
    </resultMap>

    <select id="findAllWithOrders"
            resultMap="customerWithOrdersResult">
        SELECT c.id AS customer_id,
               c.name AS customer_name,
               o.id AS order_id,
               o.total_amount AS order_total_amount
        FROM customer c
        LEFT JOIN purchase_order o ON o.customer_id = c.id
        ORDER BY c.id, o.id
    </select>
</mapper>
```

### 5.3. Vai trò của các thuộc tính

| Thành phần | Vai trò |
| --- | --- |
| `resultMap.type` | Kiểu đối tượng cha được xây dựng |
| `collection.property` | Thuộc tính collection bên trong đối tượng cha |
| `collection.ofType` | Kiểu một phần tử con khi mô tả ánh xạ con trực tiếp |
| `<id>` của cha | Các giá trị định danh đối tượng cha trong kết quả |
| `<id>` của con | Các giá trị định danh đối tượng con trong ngữ cảnh ánh xạ |
| `notNullColumn` | Điều kiện hiện diện để xét tạo đối tượng con từ hàng join |

Nếu cần chỉ rõ kiểu collection cụ thể, `javaType` của `<collection>` mô tả chính collection, chẳng hạn `java.util.ArrayList`. Nó khác `ofType`, vốn mô tả `OrderSummary` bên trong.

Với JavaBean có thuộc tính `List<OrderSummary>` và cấu hình thông thường, MyBatis thường có đủ thông tin để tạo collection phù hợp. Không cần ghi lặp `javaType` ở mọi nơi nếu kiểu đã rõ.

## 6. Vì sao định danh cha và con quan trọng?

Hai khai báo:

```xml
<id column="customer_id" property="id"/>
```

và:

```xml
<id column="order_id" property="id"/>
```

giúp MyBatis xây các khóa nhận diện trong quá trình xử lý kết quả lồng nhau.

Khái niệm xử lý hai hàng đầu:

```text
Hàng 1: customer_id = 101, order_id = 1001
    -> tạo khách hàng 101
    -> thêm đơn 1001

Hàng 2: customer_id = 101, order_id = 1002
    -> nhận diện lại khách hàng 101
    -> thêm đơn 1002 vào collection của khách hàng đó
```

Đừng dùng tên khách hàng hoặc số tiền làm định danh nếu những giá trị ấy không duy nhất. Hai đơn khác nhau cùng `100.00` vẫn phải là hai phần tử.

MyBatis có các cơ chế xây khóa kết quả khi không khai báo `<id>`, nhưng trong ánh xạ quan hệ, định danh tường minh làm ý định rõ ràng và tránh phụ thuộc vào các cột không phù hợp.

Với khóa ghép, hãy khai báo đủ các thành phần cần phân biệt đối tượng:

```xml
<id column="tenant_id" property="tenantId"/>
<id column="customer_id" property="id"/>
```

Đoạn này là ví dụ cho mô hình đa tenant có hai thuộc tính tương ứng. Không được bỏ một phần khóa nếu cùng ID có thể xuất hiện ở nhiều tenant.

Việc gộp đối tượng trong nested result mapping không đơn giản là đưa mọi POJO vào một Java Set rồi dựa vào `equals`/`hashCode`. Các cột định danh trong resultMap có vai trò riêng ở tầng ánh xạ.

## 7. Khách hàng không có đơn: tránh phần tử con giả

Hàng của khách hàng `102` có:

```text
customer_id = 102
order_id = NULL
order_total_amount = NULL
```

Khai báo:

```xml
notNullColumn="order_id"
```

cho MyBatis một cột đại diện để nhận biết có hàng con hay không. Với ví dụ này, không có `order_id` thì không có đơn cần thêm vào collection.

Kết quả mong muốn:

```text
Customer 102
└── orders = []
```

không phải:

```text
Customer 102
└── orders
    └── OrderSummary(id = null, totalAmount = null)
```

Chọn một cột hiện diện đáng tin cậy như khóa chính phía con. Một cột nghiệp vụ nullable không phù hợp để quyết định đối tượng con có tồn tại hay không.

Không thay khóa con `NULL` bằng `0` trong SQL chỉ để tránh null. Điều đó có thể làm ứng dụng hoặc mapping hiểu nhầm có một đối tượng con với ID giả.

Nếu khai báo nhiều cột trong `notNullColumn`, cần hiểu điều kiện hiện diện của MyBatis là xét có giá trị không null trong tập cột được cấu hình, không tự có nghĩa là mọi cột đều bắt buộc khác null. Với trường hợp đơn giản, dùng một khóa con không null khi có hàng thường dễ hiểu hơn.

## 8. Tái sử dụng resultMap con bằng `columnPrefix`

Khi nhiều truy vấn cùng trả `OrderSummary`, có thể tách ánh xạ con:

```xml
<resultMap id="orderSummaryResult"
           type="com.example.customer.OrderSummary"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="total_amount" property="totalAmount"/>
</resultMap>

<resultMap id="customerWithOrdersReusableResult"
           type="com.example.customer.CustomerWithOrders"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="customer_name" property="name"/>

    <collection property="orders"
                resultMap="orderSummaryResult"
                columnPrefix="order_"
                notNullColumn="id"/>
</resultMap>
```

Với `columnPrefix="order_"`, các tên tương đối trong resultMap con được dùng để tìm:

```text
id            -> order_id
total_amount  -> order_total_amount
```

`notNullColumn="id"` trong cấu hình này cũng được xét cùng prefix, nên cột hiện diện tương ứng là `order_id`.

Đừng ghi `column="order_id"` bên trong resultMap con rồi lại thêm `columnPrefix="order_"` nếu bạn không muốn nó tìm một nhãn bị lặp tiền tố như `order_order_id`.

Câu SQL join vẫn phải cung cấp các alias phù hợp. Prefix không tự đổi tên cột của SQL và không tự tạo thêm các cột bị thiếu.

Với nested resultMap tham chiếu như trên, kiểu phần tử đã được mô tả tại `orderSummaryResult`; không cần lặp lại mọi thuộc tính của con ngay trong `<collection>`.

## 9. Cách khác: nạp collection bằng nested select

`<collection>` cũng có thể gọi một statement khác để nạp các phần tử cho từng đối tượng cha.

Ví dụ các khai báo bổ sung trong cùng namespace, dùng resultMap con ở phần trước:

```xml
<resultMap id="customerWithOrdersBySelect"
           type="com.example.customer.CustomerWithOrders"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="customer_name" property="name"/>

    <collection property="orders"
                column="{customerId=customer_id}"
                select="selectOrdersForCustomer"
                fetchType="eager"/>
</resultMap>

<select id="findAllByNestedSelect"
        resultMap="customerWithOrdersBySelect">
    SELECT id AS customer_id, name AS customer_name
    FROM customer
    ORDER BY id
</select>

<select id="selectOrdersForCustomer"
        parameterType="map"
        resultMap="orderSummaryResult">
    SELECT id, total_amount
    FROM purchase_order
    WHERE customer_id = #{customerId}
    ORDER BY id
</select>
```

Mapper có thể thêm:

```java
List<CustomerWithOrders> findAllByNestedSelect();
```

Statement `selectOrdersForCustomer` được tham chiếu theo ID để nạp phần con. Trong ví dụ, nó nhận một ngữ cảnh tham số có key `customerId` lấy từ nhãn `customer_id` của hàng cha.

Ý nghĩa của cấu hình:

```xml
column="{customerId=customer_id}"
```

là ánh xạ giá trị cột của cha sang tên tham số cho truy vấn con. Nó không phải khai báo cột ID của `OrderSummary`.

Phân biệt hai mô hình:

| Thuộc tính/cấu trúc | Tác dụng |
| --- | --- |
| `<collection>` chứa mapping con hoặc `resultMap` con | Xây phần tử từ các hàng đã có trong kết quả join |
| `<collection select="..." column="...">` | Dùng dữ liệu hàng cha để gọi truy vấn khác |

Với nested select, kiểu đối tượng con được quyết định bởi mapping của statement con. Statement con vẫn dùng `OrderSummary` làm kiểu mỗi phần tử, không dùng `List` làm `resultType`.

## 10. Hiểu chi phí N+1 và lazy loading

Với nested select eager và N khách hàng phân biệt, một kiểu chi phí thường gặp là:

```text
1 truy vấn lấy khách hàng
N truy vấn lấy đơn theo từng khách hàng
```

Cache và cách tái sử dụng tham số có thể ảnh hưởng số truy vấn thực tế, nhưng không nên xem đó là lý do bỏ kiểm tra chi phí của thiết kế.

Join thường dùng một truy vấn cho phần dữ liệu cha-con, nhưng lặp lại các cột của cha trên nhiều hàng. Nested select có SQL tách biệt hơn nhưng có nguy cơ N+1.

Nếu đặt `fetchType="lazy"` trong môi trường hỗ trợ lazy loading phù hợp, truy vấn con có thể được trì hoãn. Tuy nhiên:

- Truy cập collection có thể kích hoạt truy vấn.
- Việc serialize, ghi log hoặc gọi các phương thức khác có thể dẫn tới truy cập theo cấu hình proxy và trigger thực tế.
- Phải quản lý vòng đời `SqlSession` và giao dịch đúng với thời điểm nạp dữ liệu.
- Lazy loading không tự biến N truy vấn riêng thành một truy vấn theo lô.

Trong Spring Boot, nếu cần dựng DTO hoàn chỉnh từ dữ liệu lazy, nên thực hiện trong phạm vi giao dịch/phiên được quản lý phù hợp. Không trả về một đồ thị chưa nạp rồi mặc định mọi truy cập phía ngoài luôn hoạt động.

Một lựa chọn khác là lấy các cha, lấy các con bằng một hoặc vài truy vấn `IN` theo lô, sau đó nhóm và gán rõ ràng. Cách đó cần được triển khai có chủ đích; `<collection select="...">` không tự suy ra một cơ chế gom tất cả ID cha thành batch query.

## 11. Phân trang cha-con cần giữ đúng đơn vị

Nếu đặt giới hạn trực tiếp lên các hàng join, một khách hàng nhiều đơn có thể chiếm nhiều hàng của trang.

Ví dụ giới hạn hai hàng đầu của kết quả join nền có thể chỉ chứa khách hàng `101` với hai đơn, dù phía gọi muốn hai khách hàng.

Một hướng thường dùng là phân trang đối tượng cha trước, sau đó join lấy đầy đủ con. Ví dụ với hệ quản trị hỗ trợ `LIMIT`/`OFFSET` và CTE:

```sql
WITH customer_page AS (
    SELECT id, name
    FROM customer
    ORDER BY id
    LIMIT #{limit} OFFSET #{offset}
)
SELECT p.id AS customer_id,
       p.name AS customer_name,
       o.id AS order_id,
       o.total_amount AS order_total_amount
FROM customer_page p
LEFT JOIN purchase_order o ON o.customer_id = p.id
ORDER BY p.id, o.id;
```

Cú pháp phân trang phải được điều chỉnh theo hệ quản trị và Mapper cần có các tham số tương ứng.

Cần kiểm thử riêng:

- Số khách hàng trong trang.
- Các đơn của khách hàng ở ranh giới trang có bị cắt dở không.
- Tổng số dùng để phân trang đang đếm khách hàng hay đếm hàng join.

Một collection đúng cú pháp không tự giải quyết được lỗi chọn sai đơn vị phân trang.

## 12. Nhiều collection và dữ liệu bị nhân

Giả sử một khách hàng có hai đơn và ba nhãn. Nếu join đồng thời cả hai quan hệ, có thể tạo sáu tổ hợp hàng cho khách hàng đó.

Các `<id>` phù hợp giúp MyBatis nhận diện lại các phần tử trong quá trình xây đồ thị, nhưng không loại bỏ chi phí sáu hàng đã được cơ sở dữ liệu xử lý và truyền về.

Không mặc định một truy vấn join lớn luôn nhanh hơn nhiều truy vấn nhỏ có kiểm soát. Hãy xét:

- Số phần tử trung bình và lớn nhất của từng collection.
- Số cột bị lặp trên mỗi hàng.
- Kích thước dữ liệu truyền về.
- Kế hoạch thực thi và chỉ mục.
- Nhu cầu thực sự của màn hình hoặc API.

Nếu chỉ cần số đơn hoặc tổng tiền, một projection tổng hợp có thể phù hợp hơn việc nạp toàn bộ collection rồi tính trong Java.

## 13. Lọc dữ liệu con và giữ đúng hợp đồng

Với `LEFT JOIN`, đặt điều kiện phía con trong `WHERE` có thể loại những cha không có con phù hợp:

```sql
WHERE o.total_amount > 100
```

Nếu mục tiêu là giữ mọi khách hàng và chỉ đưa các đơn phù hợp vào collection, điều kiện thường cần được thiết kế tại phần join hoặc truy vấn con theo ý nghĩa đó.

Một yêu cầu khác là “chỉ lấy khách hàng có ít nhất một đơn phù hợp, nhưng trả toàn bộ đơn của những khách hàng ấy”. Nó khác với “collection chỉ chứa các đơn phù hợp”. Có thể cần một điều kiện `EXISTS` để chọn cha và một đường lấy con riêng, thay vì lọc cùng một join theo cách làm mất các phần tử cần trả.

Hãy ghi rõ collection là đầy đủ hay đã được lọc. Đừng để một thuộc tính tên `orders` trông như toàn bộ đơn hàng nhưng thực tế chỉ chứa một tập con mà nơi sử dụng không biết.

## 14. Thứ tự và `resultOrdered`

Với ví dụ nền:

```sql
ORDER BY c.id, o.id
```

giúp các hàng của cùng khách hàng nằm liền nhau và xác định thứ tự đơn trong dữ liệu đọc.

MyBatis có thuộc tính statement `resultOrdered` để khai báo giả định về các nhóm kết quả lồng nhau đã được sắp phù hợp. Chỉ dùng khi SQL thật sự bảo đảm các hàng của một đối tượng cha không xuất hiện lại sau khi chuyển sang nhóm cha khác.

Ví dụ không an toàn để suy ra tính liên tiếp theo cha là chỉ sắp xếp toàn cục theo một cột con, khi các con của nhiều cha có thể xen kẽ.

Không bật một tùy chọn tối ưu trước khi kiểm chứng hợp đồng thứ tự. Dù có dùng `resultOrdered` hay không, `ORDER BY` vẫn cần được thiết kế nếu thứ tự là yêu cầu của phía gọi.

Nếu đổi collection sang `Set`, thứ tự và cách coi các phần tử là trùng còn liên quan tới kiểu Set cùng `equals`/`hashCode`. Đừng thay List bằng Set như một cách chữa một mapping định danh sai.

## 15. Kiểm thử hình dạng collection

Với fixture của bài, phần xác nhận JUnit có thể là:

```java
List<CustomerWithOrders> customers = mapper.findAllWithOrders();

assertEquals(3, customers.size());

CustomerWithOrders linh = customers.get(0);
assertEquals(Long.valueOf(101L), linh.getId());
assertNotNull(linh.getOrders());
assertEquals(2, linh.getOrders().size());
assertEquals(Long.valueOf(1001L), linh.getOrders().get(0).getId());
assertEquals(Long.valueOf(1002L), linh.getOrders().get(1).getId());

CustomerWithOrders an = customers.get(1);
assertEquals(Long.valueOf(102L), an.getId());
assertNotNull(an.getOrders());
assertTrue(an.getOrders().isEmpty());

CustomerWithOrders binh = customers.get(2);
assertEquals(Long.valueOf(103L), binh.getId());
assertEquals(1, binh.getOrders().size());
assertEquals(Long.valueOf(1003L), binh.getOrders().get(0).getId());
```

Đoạn này cần Mapper thật, fixture, JUnit và vòng đời `SqlSession` hoặc ngữ cảnh Spring đã được thiết lập. Các xác nhận theo vị trí dựa trên SQL có `ORDER BY` như ví dụ.

Các ca quan trọng khác:

- Không có khách hàng: danh sách ngoài rỗng theo hợp đồng truy vấn nhiều kết quả thông thường.
- Một khách hàng có nhiều con cùng giá trị hiển thị nhưng khác ID.
- Khách hàng không có con: collection rỗng, không có phần tử giả.
- Join thêm quan hệ khác: không mất hoặc lặp phần tử ngoài ý định.
- Khóa ghép: không gộp các đối tượng khác nhau.
- Phân trang: không cắt dở tập con của một cha.
- Nested select: số truy vấn thực tế phù hợp ngân sách hiệu năng.

Mock Mapper không chứng minh `<collection>` đã được cấu hình đúng. Kiểm thử tích hợp mới thực thi SQL, đọc JDBC và xây đồ thị qua MyBatis.

## 16. Các lỗi thường gặp

| Hiện tượng | Điểm cần kiểm tra |
| --- | --- |
| Một khách hàng xuất hiện nhiều lần ngoài ý định | Mapping định danh cha, alias và cấu trúc resultMap |
| Hai đơn khác nhau bị gộp hoặc thiếu | Định danh con, khóa ghép và các cột thực sự có trong projection |
| Khách chưa có đơn chứa một phần tử toàn null | `LEFT JOIN`, `notNullColumn` và điều kiện hiện diện con |
| Thuộc tính `orders` không có dữ liệu | Tên property, khả năng ghi/thêm vào collection, mapping con |
| ResultMap con không tìm đúng cột | `columnPrefix` và alias, tránh lặp tiền tố |
| Nested select không nhận đúng tham số | Ý nghĩa `column` và placeholder của statement con |
| Đọc danh sách làm phát sinh rất nhiều truy vấn | Nested select eager hoặc truy cập nhiều collection lazy |
| Một trang có ít cha hơn mong đợi | Đang phân trang hàng join thay vì đối tượng cha |
| Collection bị thiếu một phần sau khi lọc | Điều kiện SQL đang làm đổi tập con hoặc loại cha |

Auto mapping, cache hoặc TypeHandler không thay thế khai báo định danh và cấu trúc quan hệ. TypeHandler xử lý chuyển một giá trị cột; `<collection>` xử lý cách các phần tử tham gia đồ thị kết quả.

## 17. Bài thực hành

1. Tạo schema, dữ liệu và hai JavaBean trong bài.
2. Viết join với alias phân biệt cha và con.
3. Ánh xạ collection trực tiếp, xác nhận ba khách hàng và số đơn lần lượt là `2`, `0`, `1`.
4. Tách resultMap con và dùng `columnPrefix`, giữ kết quả không đổi.
5. Viết phiên bản nested select và đo số truy vấn với cùng dữ liệu.
6. Thử thêm giới hạn trực tiếp lên hàng join rồi giải thích vì sao nó khác phân trang cha.
7. Viết một trường hợp lọc đơn và ghi rõ collection trả về là toàn bộ hay một tập con.

Bạn hoàn thành bài khi giải thích được vai trò của `<id>` ở cả hai cấp, vì sao `notNullColumn` cần một dấu hiệu hiện diện đáng tin cậy, và khi nào join hoặc nested select phù hợp với nhu cầu đọc.

## 18. Các điểm cần ghi nhớ

- `<collection>` mô tả tập phần tử bên trong đối tượng cha, khác danh sách kết quả bên ngoài Mapper.
- `ofType` là kiểu phần tử; `javaType` là kiểu collection khi cần chỉ định.
- Định danh cha và con giúp MyBatis xây đồ thị đúng từ các hàng join.
- Dùng alias rõ ràng và `notNullColumn` phù hợp để xử lý `LEFT JOIN`.
- ResultMap con cùng `columnPrefix` giúp tái sử dụng mà vẫn giữ nhãn cột phân biệt.
- Nested select có thể tạo N+1; lazy loading không tự biến nó thành truy vấn theo lô.
- Phân trang, nhiều collection và điều kiện lọc phải được thiết kế theo đúng hợp đồng dữ liệu.
- Kiểm thử cần xác nhận cả số cha, số con và ID của từng phần tử quan trọng.