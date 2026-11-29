# JOIN nhiều bảng và ghép kết quả về đồ thị đối tượng

Trong MYBATIS, ứng dụng chủ động viết SQL và cấu hình cách ánh xạ tham số, kết quả về Java. Một truy vấn join nhiều bảng trả về một bảng dữ liệu phẳng, trong khi phía Java có thể cần một đồ thị gồm đối tượng cha, đối tượng liên quan và các collection con. Nhiệm vụ của `resultMap` là mô tả rõ cách chuyển từ các hàng SQL sang cấu trúc đó.

Bài học thuộc chương **Quan hệ dữ liệu**, tập trung vào việc thiết kế phép join, nhãn cột và ánh xạ lồng nhau nhất quán. Những kiến thức này nối trực tiếp với Mapper, SqlSession, kiểm thử, giao dịch và tối ưu truy vấn trong ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Vẽ đồ thị đối tượng cần trả trước khi viết SQL.
- Dùng `JOIN` phù hợp để lấy dữ liệu cho từng nhánh quan hệ.
- Phân biệt số hàng SQL với số đối tượng cha và phần tử con.
- Kết hợp `association`, `collection`, `<id>`, `columnPrefix`.
- Giữ đối tượng cha khi một quan hệ tùy chọn không có dữ liệu.
- Nhận biết lỗi lọc dòng con, phân trang hàng join và nhân số hàng do nhiều collection.

## 2. Bắt đầu từ đồ thị mà phía đọc cần

Giả sử màn hình chi tiết đơn hàng cần:

```text
OrderDetails
    id
    orderNumber
    customer: CustomerView
        id
        fullName
    lines: List<OrderLineView>
        id
        quantity
        product: ProductView
            id
            sku
            name
```

Có ba quan hệ:

| Từ đối tượng | Thuộc tính | Số đối tượng ở thuộc tính | Cấu hình |
| --- | --- | --- | --- |
| Đơn hàng | `customer` | Tối đa một | `association` |
| Đơn hàng | `lines` | Nhiều | `collection` |
| Dòng chi tiết | `product` | Một trong dữ liệu hợp lệ của ví dụ | `association` |

Đây là mô hình đọc cho một use case. Không cần biến nó thành toàn bộ mô hình dữ liệu có mọi quan hệ hai chiều, chẳng hạn khách hàng lại có danh sách mọi đơn hàng rồi quay về khách hàng.

Hãy lấy đúng nhánh mà phía đọc sử dụng. Một đồ thị có thể biểu diễn được trong Java không có nghĩa mọi truy vấn đều nên tải toàn bộ đồ thị đó.

## 3. Schema và dữ liệu minh họa

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    customer_id BIGINT,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id),
    FOREIGN KEY (product_id) REFERENCES product(id)
);
```

Dữ liệu:

```sql
INSERT INTO customer (id, full_name)
VALUES (20, 'Nguyễn An');

INSERT INTO product (id, sku, product_name)
VALUES (31, 'KB-001', 'Bàn phím');

INSERT INTO product (id, sku, product_name)
VALUES (32, 'MS-001', 'Chuột');

INSERT INTO purchase_order (id, order_number, customer_id)
VALUES (100, 'ORD-100', 20);

INSERT INTO purchase_order (id, order_number, customer_id)
VALUES (101, 'ORD-101', NULL);

INSERT INTO order_line (id, order_id, product_id, quantity)
VALUES (501, 100, 31, 2);

INSERT INTO order_line (id, order_id, product_id, quantity)
VALUES (502, 100, 32, 1);
```

Ví dụ cho phép đơn hàng chưa có khách hàng hoặc chưa có dòng chi tiết. Đây là giả định mô hình để minh họa quan hệ tùy chọn; ứng dụng thật cần chọn ràng buộc theo nghiệp vụ.

Id cha, khách hàng, dòng và sản phẩm được chọn khác nhau để kiểm thử có thể phát hiện lấy nhầm cột.

## 4. Thiết kế SQL trước khi cấu hình ánh xạ

### 4.1. Chọn loại join theo dữ liệu cần giữ

Bắt đầu từ `purchase_order` vì đây là tập đối tượng cha cần trả. Dùng `LEFT JOIN` cho những nhánh không được làm mất đơn hàng khi chưa có quan hệ:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    c.id AS customer_id,
    c.full_name AS customer_full_name,
    ol.id AS line_id,
    ol.quantity AS line_quantity,
    p.id AS line_product_id,
    p.sku AS line_product_sku,
    p.product_name AS line_product_name
FROM purchase_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
LEFT JOIN order_line ol
    ON ol.order_id = o.id
LEFT JOIN product p
    ON p.id = ol.product_id
ORDER BY
    o.id,
    ol.id;
```

Mặc dù `order_line.product_id` bắt buộc trong schema, nhánh `order_line` vẫn có thể không hiện diện khi một đơn hàng chưa có dòng. Nếu đổi đoạn cuối thành `INNER JOIN product` mà không xét toàn bộ chuỗi join, đơn hàng không có dòng có thể bị loại khỏi kết quả.

Cần đọc join theo đồ thị đang lấy, không chỉ theo việc một khóa ngoại ở bảng con có `NOT NULL` hay không.

### 4.2. Mỗi vai trò có một vùng nhãn

Danh sách alias phản ánh cấu trúc đích:

```text
order_...        → đơn hàng
customer_...     → khách hàng của đơn hàng
line_...         → dòng chi tiết
line_product_... → sản phẩm của dòng chi tiết
```

Không dùng `SELECT *` hoặc chọn nhiều cột cùng tên `id` rồi trông chờ MyBatis tự suy ra nguồn. Bí danh bảng như `o`, `ol`, `p` giúp SQL phân biệt cột nguồn; alias cột công bố tên trong ResultSet.

### 4.3. Quan sát số hàng thực sự trả về

Dữ liệu mẫu tạo ra:

```text
order_id  customer_id  line_id  line_product_id
100       20           501      31
100       20           502      32
101       NULL         NULL     NULL
```

Ba hàng SQL cần được ghép thành hai đơn hàng. Khách hàng `20` xuất hiện lặp vì đơn hàng `100` có hai dòng, không phải vì ứng dụng muốn hai bản ghi khách hàng trong đơn hàng.

## 5. Các đối tượng Java

### 5.1. CustomerView

```java
package com.example.order;

public class CustomerView {
    private Long id;
    private String fullName;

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
}
```

### 5.2. ProductView

```java
package com.example.order;

public class ProductView {
    private Long id;
    private String sku;
    private String name;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### 5.3. OrderLineView

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private Integer quantity;
    private ProductView product;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public ProductView getProduct() {
        return product;
    }

    public void setProduct(ProductView product) {
        this.product = product;
    }
}
```

### 5.4. OrderDetails

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderDetails {
    private Long id;
    private String orderNumber;
    private CustomerView customer;
    private List<OrderLineView> lines = new ArrayList<>();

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

    public CustomerView getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerView customer) {
        this.customer = customer;
    }

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }
}
```

Các lớp có thuộc tính ghi được. `Long` và `Integer` biểu diễn được trạng thái chưa có giá trị khi cần; collection được khởi tạo rỗng để hợp đồng phía gọi rõ ràng.

## 6. Mapper và resultMap nhiều tầng

### 6.1. Interface

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderDetails> findAllDetails();
}
```

### 6.2. XML đầy đủ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="customerMap"
               type="com.example.order.CustomerView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="fullName" column="full_name" />
    </resultMap>

    <resultMap id="productMap"
               type="com.example.order.ProductView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="sku" column="sku" />
        <result property="name" column="name" />
    </resultMap>

    <resultMap id="orderLineMap"
               type="com.example.order.OrderLineView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="quantity" column="quantity" />

        <association property="product"
                     resultMap="productMap"
                     columnPrefix="product_"
                     notNullColumn="id" />
    </resultMap>

    <resultMap id="orderDetailsMap"
               type="com.example.order.OrderDetails"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />

        <association property="customer"
                     resultMap="customerMap"
                     columnPrefix="customer_"
                     notNullColumn="id" />

        <collection property="lines"
                    resultMap="orderLineMap"
                    columnPrefix="line_"
                    notNullColumn="id" />
    </resultMap>

    <select id="findAllDetails" resultMap="orderDetailsMap">
        SELECT
            o.id AS order_id,
            o.order_number AS order_number,
            c.id AS customer_id,
            c.full_name AS customer_full_name,
            ol.id AS line_id,
            ol.quantity AS line_quantity,
            p.id AS line_product_id,
            p.sku AS line_product_sku,
            p.product_name AS line_product_name
        FROM purchase_order o
        LEFT JOIN customer c
            ON c.id = o.customer_id
        LEFT JOIN order_line ol
            ON ol.order_id = o.id
        LEFT JOIN product p
            ON p.id = ol.product_id
        ORDER BY
            o.id,
            ol.id
    </select>

</mapper>
```

## 7. Theo dõi cách ghép từ ResultSet đến đồ thị

### 7.1. Nhận diện đơn hàng

Map ngoài đọc `order_id` và dùng nó làm định danh đơn hàng. Hai hàng có `order_id = 100` cùng đóng góp vào một `OrderDetails` trong ánh xạ lồng nhau này.

`orderNumber` là thuộc tính mô tả được lấy từ `order_number`.

### 7.2. Gắn khách hàng

Association `customer` dùng map con với prefix `customer_`:

```text
customerMap.id        → customer_id
customerMap.full_name → customer_full_name
```

Trong ví dụ, `full_name` là tên cột tương đối trong map con, còn thuộc tính Java là `fullName`.

`notNullColumn="id"` được áp dụng trong ngữ cảnh prefix để kiểm tra sự hiện diện của `customer_id`. Đơn hàng không có khách hàng giữ `customer = null`.

### 7.3. Ghép collection dòng chi tiết

Collection `lines` dùng prefix `line_`, nên map dòng đọc:

```text
id       → line_id
quantity → line_quantity
```

Hai id `501`, `502` tạo hai phần tử khác nhau trong collection của đơn hàng `100`. Nếu cùng một dòng xuất hiện lại do một phép join khác, thông tin định danh giúp MyBatis nhận biết nó trong ngữ cảnh cha.

Không dùng SKU hoặc số lượng làm định danh dòng nếu mô hình cho phép nhiều dòng có cùng các giá trị đó.

### 7.4. Gắn sản phẩm vào mỗi dòng

Map dòng có association `product` với prefix `product_`. Vì bản thân map dòng đang ở dưới prefix `line_`, tên đầy đủ cho sản phẩm là:

```text
line_ + product_ + id   → line_product_id
line_ + product_ + sku  → line_product_sku
line_ + product_ + name → line_product_name
```

Đây là lý do thiết kế alias theo đường đi của đồ thị rất hữu ích. Prefix không tự sửa SQL; câu `SELECT` phải trả đúng các nhãn đầy đủ.

### 7.5. Đồ thị cuối cùng

```text
List<OrderDetails>
    OrderDetails(id=100, orderNumber=ORD-100)
        customer = CustomerView(id=20, fullName=Nguyễn An)
        lines:
            OrderLineView(id=501, quantity=2)
                product = ProductView(id=31, sku=KB-001, name=Bàn phím)
            OrderLineView(id=502, quantity=1)
                product = ProductView(id=32, sku=MS-001, name=Chuột)

    OrderDetails(id=101, orderNumber=ORD-101)
        customer = null
        lines = []
```

Không yêu cầu các lần xuất hiện của cùng định danh ở những vị trí hoặc truy vấn khác nhau phải luôn là cùng một tham chiếu Java. Hợp đồng cần kiểm tra trước hết là định danh, dữ liệu và cấu trúc đúng; resultMap không phải cam kết về một identity map toàn cục của ứng dụng.

## 8. Điều kiện lọc có thể thay đổi đồ thị được trả

### 8.1. Lọc phía con trong WHERE có thể loại cha

Câu:

```sql
LEFT JOIN customer c
    ON c.id = o.customer_id
WHERE c.full_name = ?
```

không còn giữ mọi đơn hàng: những hàng không có khách hàng hoặc không khớp tên bị loại bởi điều kiện `WHERE`.

Nếu nghiệp vụ thực sự chỉ muốn đơn hàng của khách hàng đó, đây có thể là hành vi đúng. Nếu muốn giữ đơn hàng nhưng chỉ gắn một nhóm khách hàng đủ điều kiện, điều kiện có thể cần thuộc phần `ON`. Hãy chọn theo ý nghĩa mong muốn, không chỉ theo việc truy vấn có chạy.

### 8.2. Lọc dòng con có thể làm collection không đầy đủ

Giả sử cần “đơn hàng có chứa sản phẩm KB-001, kèm toàn bộ dòng của đơn hàng”. Nếu đặt điều kiện:

```sql
WHERE p.sku = #{sku}
```

trên nhánh join đang dùng để dựng `lines`, chỉ những dòng có SKU khớp được trả về. Collection sau ánh xạ có thể mất những sản phẩm khác của cùng đơn hàng.

Một hướng là tách điều kiện chọn cha khỏi dữ liệu con được tải, chẳng hạn dùng `EXISTS`:

```sql
WHERE EXISTS (
    SELECT 1
    FROM order_line filter_line
    JOIN product filter_product
        ON filter_product.id = filter_line.product_id
    WHERE filter_line.order_id = o.id
      AND filter_product.sku = #{sku}
)
```

Đoạn này là điều kiện mở rộng cho một phương thức có tham số `sku` tương ứng. Các join chính vẫn phục vụ việc lấy toàn bộ dòng chi tiết.

Cần phân biệt hai hợp đồng:

```text
“Đơn hàng phù hợp, chứa toàn bộ dòng”
“Đơn hàng phù hợp, chỉ chứa các dòng phù hợp”
```

Cả hai đều có thể hợp lệ, nhưng tên phương thức, DTO và kiểm thử phải công bố đúng hợp đồng.

## 9. Nhân số hàng khi join nhiều collection

Một đơn hàng có 10 dòng và 4 lần thanh toán. Nếu join cả hai collection độc lập vào cùng ResultSet, có thể tạo 40 hàng cho một đơn hàng.

Các `<id>` đúng có thể giúp đồ thị cuối cùng chỉ chứa 10 dòng và 4 thanh toán, nhưng không loại chi phí tạo, truyền và đọc 40 hàng SQL.

Những điều cần xem xét:

- Số lượng con trung bình và lớn nhất cho mỗi cha.
- Độ rộng mỗi hàng sau khi lặp các cột cha và các nhánh.
- Một use case có thực sự cần mọi collection cùng lúc không?
- Có nên lấy dữ liệu con theo tập khóa cha bằng truy vấn riêng rồi ghép không?

Không thay thế phép đo bằng một quy tắc “một câu SQL luôn tốt hơn nhiều câu”. Một join rất lớn và một thiết kế N+1 đều có thể không phù hợp.

Nếu chọn nhiều statement, cần quản lý giao dịch và mức cô lập theo yêu cầu nhất quán của dữ liệu. SqlSession không tự biến mọi chuỗi truy vấn thành cùng một ảnh chụp dữ liệu bất kể cơ sở dữ liệu và cấu hình giao dịch.

## 10. Phân trang theo đối tượng cha

Một trang gồm 20 đơn hàng khác với 20 hàng của một join đơn hàng–dòng chi tiết.

Nếu cắt trực tiếp số hàng join:

- Có thể nhận ít hơn số đơn hàng mong muốn.
- Một đơn hàng ở ranh giới trang có thể chỉ được trả một phần dòng.
- ResultMap không thể tự lấy lại những dòng đã bị SQL cắt bỏ.

Một hướng thiết kế thường dùng:

1. Chọn tập id cha của trang theo điều kiện và thứ tự ổn định.
2. Lấy đầy đủ đồ thị cho tập id đó, bằng cấu trúc truy vấn phù hợp hoặc truy vấn bổ sung.
3. Giữ lại thứ tự cha đúng với hợp đồng trang.
4. Tính tổng số cha theo đúng điều kiện, tránh đếm nhầm số hàng join.

Một truy vấn `IN` trên danh sách id không tự bảo đảm thứ tự giống danh sách đầu vào. Cần có chiến lược sắp xếp hoặc ghép lại theo thứ tự đã công bố.

Các kỹ thuật SQL cụ thể phụ thuộc dialect. Nguyên tắc là phân trang đối tượng cha ở đúng tầng, thay vì suy ra từ kiểu trả về `List<OrderDetails>`.

## 11. Những lỗi thường gặp khi ghép nhiều bảng

| Lỗi | Hậu quả dễ thấy |
| --- | --- |
| Chọn nhiều cột cùng nhãn `id` | Cha và con có thể nhận nhầm định danh |
| Không khai báo định danh phù hợp ở collection | Phần tử có thể bị gộp hoặc lặp không đúng hợp đồng |
| Dùng tên/mã mô tả không duy nhất làm id | Những đối tượng khác nhau mất tính phân biệt |
| Prefix trong SQL và resultMap không khớp | Đối tượng con thiếu trường hoặc không được dựng đúng |
| Dùng INNER JOIN ở nhánh cần giữ cha khi thiếu con | Mất đối tượng cha khỏi kết quả |
| Lọc dòng con trong WHERE nhưng kỳ vọng toàn bộ collection | Collection chỉ còn các dòng đã lọc |
| Đổi NULL của id con thành giá trị giả | Tạo đối tượng con không thực sự tồn tại |
| LIMIT hàng join rồi xem là trang cha đầy đủ | Thiếu cha hoặc thiếu phần tử con |

Không bắt đầu sửa bằng cách thêm `DISTINCT` cho mọi trường hợp. `DISTINCT` xử lý những hàng trùng theo phép chiếu; nó không công bố cách dựng đồ thị và không sửa nhãn cột trùng.

Tương tự, đổi `List` thành `Set` không thay thế định danh của nested result mappings và không tự xác nhận số lượng đúng theo nghiệp vụ.

## 12. Kiểm chứng đồ thị qua Mapper

Các đoạn mã dưới đây là hướng dẫn thực hành, giả định schema, dữ liệu và framework kiểm thử đã được chuẩn bị.

```java
List<OrderDetails> orders = mapper.findAllDetails();

assertEquals(2, orders.size());

OrderDetails first = orders.get(0);
assertEquals(Long.valueOf(100L), first.getId());
assertEquals("ORD-100", first.getOrderNumber());

assertNotNull(first.getCustomer());
assertEquals(Long.valueOf(20L), first.getCustomer().getId());
assertEquals("Nguyễn An", first.getCustomer().getFullName());

assertEquals(2, first.getLines().size());

OrderLineView firstLine = first.getLines().get(0);
assertEquals(Long.valueOf(501L), firstLine.getId());
assertEquals(Integer.valueOf(2), firstLine.getQuantity());
assertNotNull(firstLine.getProduct());
assertEquals(Long.valueOf(31L), firstLine.getProduct().getId());
assertEquals("KB-001", firstLine.getProduct().getSku());
assertEquals("Bàn phím", firstLine.getProduct().getName());

OrderLineView secondLine = first.getLines().get(1);
assertEquals(Long.valueOf(502L), secondLine.getId());
assertEquals(Long.valueOf(32L), secondLine.getProduct().getId());
assertEquals("Chuột", secondLine.getProduct().getName());

OrderDetails second = orders.get(1);
assertEquals(Long.valueOf(101L), second.getId());
assertNull(second.getCustomer());
assertNotNull(second.getLines());
assertTrue(second.getLines().isEmpty());
```

Ví dụ dựa vào `ORDER BY` đã khai báo. Nếu không yêu cầu thứ tự, kiểm thử nên tìm theo id hoặc đối chiếu tập dữ liệu phù hợp.

Một bộ ca có giá trị nên bao gồm:

- Cha có nhiều con để kiểm tra ghép hàng.
- Cha không có con để kiểm tra collection rỗng và association `null`.
- Các id khác nhau giữa mọi tầng để phát hiện lấy nhầm cột.
- Hai dòng có cùng thuộc tính mô tả nhưng khác id để kiểm tra nhận diện.
- Điều kiện lọc theo con, với kỳ vọng rõ về collection đầy đủ hay đã lọc.
- Nếu có phân trang, cha nằm sát ranh giới với nhiều dòng con.

Không chỉ assert kết quả khác `null`. Một đồ thị có đủ nút nhưng dữ liệu bị gắn nhầm vẫn không đáp ứng hợp đồng.

## 13. Đọc và chẩn đoán theo ba tầng

Khi kết quả sai, hãy tách ba câu hỏi:

### Tầng SQL

Cơ sở dữ liệu thực sự trả những hàng nào? Join có đúng khóa, đúng loại và đúng điều kiện không? Có hàng bị cắt hoặc bị nhân ngoài dự kiến không?

### Tầng nhãn và nhận diện

Mỗi cột có alias duy nhất chưa? Prefix đầy đủ có khớp không? `<id>` ở mỗi tầng có đủ phân biệt đối tượng và giữ ổn định qua các hàng không?

### Tầng hình dạng Java

Thuộc tính là một đối tượng hay collection? Kiểu phần tử có đúng không? Quan hệ tùy chọn được biểu diễn bằng `null` hay rỗng theo hợp đồng nào? Mỗi trường mô tả có giá trị như mong muốn không?

Cách tách này giúp tránh sửa một lỗi SQL bằng thay đổi resultMap hoặc che một lỗi nhận diện bằng xử lý trùng lặp ở lớp gọi.

Có thể chọn cách trả DTO phẳng rồi tự ghép bằng Java nếu đó là thiết kế có chủ đích. Khi làm vậy, bước ghép vẫn phải giải quyết cùng các vấn đề định danh, phạm vi cha–con và dữ liệu vắng mặt. Không nên để MyBatis ghép một phần rồi lớp dịch vụ lại ghép lại theo một quy tắc khác mà chưa xác định trách nhiệm.

## 14. Bài tập thực hành

### Bài tập 1: khoa học hóa danh sách alias

Vẽ đồ thị `DepartmentView → employees → EmployeeProfile`. Lập bảng cho từng cột nguồn, nhãn kết quả và thuộc tính Java trước khi viết resultMap. Chọn prefix thể hiện rõ đường đi qua các tầng.

### Bài tập 2: kiểm tra loại join

Với ví dụ đơn hàng, phân tích điều gì xảy ra với đơn `101` nếu:

1. Đổi join dòng chi tiết thành `INNER JOIN`.
2. Giữ join dòng là `LEFT JOIN` nhưng đổi join sản phẩm thành `INNER JOIN`.
3. Giữ toàn bộ nhánh tùy chọn bằng `LEFT JOIN`.

Chọn phương án phù hợp với hợp đồng phải giữ đơn hàng chưa có dòng.

### Bài tập 3: lọc cha, giữ đủ con

Viết truy vấn lấy các đơn hàng có sản phẩm `KB-001` nhưng vẫn trả toàn bộ các dòng của những đơn đó. Dùng dữ liệu có thêm một dòng `MS-001` để xác nhận collection không bị cắt ngoài ý muốn.

### Bài tập 4: nhiều collection và phân trang

Một đơn hàng có 5 dòng, 3 nhãn và 2 thanh toán. Hãy ước lượng số hàng khi join ba collection độc lập, rồi đề xuất một cách lấy dữ liệu phù hợp nếu màn hình chỉ cần một trang 20 đơn hàng.

## 15. Ghi nhớ

JOIN trả các hàng phẳng; resultMap mô tả cách dựng chúng thành đồ thị đối tượng. Hãy thiết kế đồ thị theo mục đích đọc, viết alias theo vai trò, khai báo nhận diện ở từng tầng và giữ ý nghĩa của quan hệ tùy chọn.

Một cấu hình ánh xạ đúng vẫn cần SQL đúng về lọc, số hàng và phân trang. Kiểm tra cả dữ liệu nguồn lẫn số lượng, định danh và thuộc tính của các nút trong đồ thị để xác nhận kết quả cuối cùng.