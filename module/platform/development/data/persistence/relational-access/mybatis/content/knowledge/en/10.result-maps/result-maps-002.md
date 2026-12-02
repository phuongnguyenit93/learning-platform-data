# Vai trò của id và result trong ánh xạ thuộc tính

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ dữ liệu từ kết quả truy vấn về đối tượng Java. Trong một `resultMap`, hai phần tử thường gặp nhất là `<id>` và `<result>`. Cả hai đều nối một cột kết quả với một thuộc tính, nhưng `<id>` còn công bố rằng giá trị đó tham gia định danh đối tượng trong quá trình ánh xạ.

Bài học thuộc chương **resultMap**, tập trung vào điểm giống và khác nhau giữa hai phần tử, cách chọn thuộc tính định danh và tác động khi ánh xạ các quan hệ từ kết quả join. Đây là nền tảng để tiếp tục dùng Mapper, SqlSession, SQL động và các mô hình đọc phức tạp trong ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Dùng `<id>` và `<result>` để ánh xạ cột sang thuộc tính Java.
- Phân biệt định danh của một resultMap với định danh của đối tượng được ánh xạ.
- Giải thích vì sao `<id>` có ý nghĩa rõ nhất khi ghép nhiều dòng thành đồ thị đối tượng.
- Khai báo nhiều phần tử `<id>` cho khóa ghép.
- Nhận biết lỗi khi chọn thuộc tính không duy nhất hoặc bỏ cột định danh khỏi SQL.
- Phân biệt `<id>` với sinh khóa, ràng buộc khóa chính và `equals`/`hashCode` của Java.

## 2. Cả id và result đều ánh xạ thuộc tính

Một ví dụ đơn giản:

```xml
<resultMap id="accountMap"
           type="com.example.account.AccountView"
           autoMapping="false">
    <id property="id" column="account_id" />
    <result property="email" column="account_email" />
    <result property="displayName" column="account_display_name" />
</resultMap>
```

Ý nghĩa của từng cặp:

```text
account_id           → AccountView.id
account_email        → AccountView.email
account_display_name → AccountView.displayName
```

Về việc gán giá trị, `<id>` vẫn là một khai báo ánh xạ cột–thuộc tính. Nó không đứng ngoài quá trình tạo và điền đối tượng.

Khác biệt nằm ở vai trò bổ sung:

| Phần tử | Vai trò cơ bản | Vai trò bổ sung |
| --- | --- | --- |
| `<result>` | Đưa dữ liệu cột vào thuộc tính | Mô tả thuộc tính thông thường |
| `<id>` | Đưa dữ liệu cột vào thuộc tính | Đánh dấu thành phần định danh đối tượng cho quá trình ánh xạ |

Không có quy tắc rằng `<id>` chỉ ánh xạ số còn `<result>` chỉ ánh xạ chuỗi. Thuộc tính định danh có thể có kiểu số, chuỗi hoặc kiểu phù hợp khác; dữ liệu vẫn cần TypeHandler và kiểu Java tương thích.

## 3. Bốn ý nghĩa khác nhau của chữ id

Trong một Mapper, chữ `id` có thể xuất hiện ở nhiều nơi:

```xml
<resultMap id="accountMap" type="com.example.account.AccountView">
    <id property="id" column="account_id" />
</resultMap>

<select id="findById" resultMap="accountMap">
    SELECT id AS account_id
    FROM user_account
    WHERE id = #{id}
</select>
```

Hãy phân biệt:

| Vị trí | Ý nghĩa |
| --- | --- |
| `resultMap id="accountMap"` | Tên của cấu hình ánh xạ để statement tham chiếu |
| `select id="findById"` | Tên statement trong namespace của Mapper |
| Phần tử `<id ... />` | Khai báo thuộc tính tham gia định danh đối tượng |
| `property="id"` | Tên thuộc tính Java được gán dữ liệu |
| `column="account_id"` | Tên/nhãn cột đọc từ kết quả SQL |
| `#{id}` | Tham số đầu vào dùng trong điều kiện truy vấn |

Các tên có thể khác nhau mà vẫn đúng. Ví dụ:

```xml
<id property="accountId" column="account_key" />
```

hoàn toàn có thể ánh xạ một thuộc tính định danh, miễn là lớp Java có thuộc tính nhận và SQL trả nhãn `account_key`.

Tên cột `id` không tự thay thế việc thiết kế định danh trong một resultMap tường minh. Cần đọc khai báo thực tế, không chỉ dựa vào tên phổ biến của cột.

## 4. Định danh đối tượng quan trọng nhất ở đâu?

### 4.1. Một truy vấn phẳng đơn giản

Giả sử mỗi dòng là một tài khoản độc lập. Nếu dùng:

```xml
<result property="id" column="account_id" />
```

thay cho:

```xml
<id property="id" column="account_id" />
```

thì thuộc tính `id` vẫn có thể nhận đúng dữ liệu trong một truy vấn phẳng. Không nên giải thích rằng thiếu `<id>` thì MyBatis hoàn toàn không đọc được khóa chính.

Tuy nhiên, `<id>` thể hiện rõ ý nghĩa của thuộc tính và trở nên quan trọng khi MyBatis cần nhận biết các lần xuất hiện của cùng một đối tượng trong một kết quả phức tạp.

### 4.2. Một đối tượng xuất hiện qua nhiều dòng join

Một đơn hàng có hai dòng chi tiết. SQL join trả:

```text
order_id  order_number  line_id  line_product_name
100       ORD-100       501      Bàn phím
100       ORD-100       502      Chuột
```

Đích Java mong muốn:

```text
Một OrderDetails id=100
    lines:
        OrderLineView id=501
        OrderLineView id=502
```

MyBatis cần biết hai dòng SQL cùng mô tả đơn hàng `100`, đồng thời `501` và `502` là hai dòng chi tiết khác nhau.

Các phần tử `<id>` giúp công bố những giá trị dùng để nhận diện đối tượng trong quá trình ghép kết quả. Khi ánh xạ quan hệ lồng nhau, MyBatis sử dụng thông tin định danh để tạo khóa nội bộ cho việc nhận biết và kết hợp các đối tượng theo ngữ cảnh ánh xạ.

Đây là vấn đề của việc dựng đồ thị đối tượng từ ResultSet. Không đồng nhất khóa nội bộ này với khóa của cache truy vấn ở cấp SqlSession hoặc cache cấp hai.

### 4.3. Có fallback không có nghĩa nên bỏ định danh

Khi không có khai báo `<id>` rõ ràng, MyBatis có thể phải dùng thông tin từ các ánh xạ khác để xây dựng nhận diện nội bộ. Điều đó không có nghĩa mọi kết quả sẽ lập tức sai, nhưng hợp đồng định danh kém rõ hơn và việc xử lý có thể phải dựa vào nhiều giá trị hơn cần thiết.

Khai báo những trường định danh ổn định, phù hợp giúp cả người đọc và MyBatis hiểu cấu trúc đối tượng. Nó không phải một tùy chọn tăng tốc thay thế việc thiết kế SQL đúng, nhưng có thể giúp quá trình ánh xạ kết quả phức tạp hiệu quả và dễ dự đoán hơn.

## 5. Ví dụ hoàn chỉnh với collection dòng chi tiết

### 5.1. Schema và dữ liệu

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);
```

```sql
INSERT INTO purchase_order (id, order_number, status)
VALUES (100, 'ORD-100', 'PAID');

INSERT INTO purchase_order (id, order_number, status)
VALUES (101, 'ORD-101', 'DRAFT');

INSERT INTO order_line (id, order_id, product_name, quantity)
VALUES (501, 100, 'Bàn phím', 2);

INSERT INTO order_line (id, order_id, product_name, quantity)
VALUES (502, 100, 'Chuột', 1);
```

### 5.2. Đối tượng Java

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String productName;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getProductName() {
        return productName;
    }

    public void setProductName(String productName) {
        this.productName = productName;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderDetails {
    private Long id;
    private String orderNumber;
    private String status;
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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }
}
```

### 5.3. Mapper interface

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderDetails> findAll();
}
```

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderDetailsMap"
               type="com.example.order.OrderDetails"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id">
            <id property="id" column="line_id" />
            <result property="productName" column="line_product_name" />
            <result property="quantity" column="line_quantity" />
        </collection>
    </resultMap>

    <select id="findAll" resultMap="orderDetailsMap">
        SELECT
            po.id AS order_id,
            po.order_number AS order_number,
            po.status AS order_status,
            ol.id AS line_id,
            ol.product_name AS line_product_name,
            ol.quantity AS line_quantity
        FROM purchase_order po
        LEFT JOIN order_line ol
            ON ol.order_id = po.id
        ORDER BY
            po.id,
            ol.id
    </select>

</mapper>
```

Có hai phạm vi định danh:

```text
OrderDetails:
    <id column="order_id"> → nhận diện đơn hàng

OrderLineView trong lines:
    <id column="line_id">  → nhận diện từng dòng chi tiết
```

Các thuộc tính `orderNumber`, `status`, `productName`, `quantity` là dữ liệu mô tả trong mô hình này, nên dùng `<result>`.

### 5.5. Kết quả mong đợi

SQL trả ba dòng: hai dòng cho đơn hàng `100`, một dòng có phần chi tiết `NULL` cho đơn hàng `101`.

Đối tượng trả về gồm:

```text
List<OrderDetails>
    OrderDetails(id=100, orderNumber=ORD-100, status=PAID)
        lines:
            OrderLineView(id=501, productName=Bàn phím, quantity=2)
            OrderLineView(id=502, productName=Chuột, quantity=1)

    OrderDetails(id=101, orderNumber=ORD-101, status=DRAFT)
        lines: []
```

`notNullColumn="line_id"` thể hiện rằng một dòng chi tiết chỉ hiện diện khi có giá trị định danh phía chi tiết. Điều này tránh tạo một phần tử giả từ dòng `LEFT JOIN` không có chi tiết.

Alias `order_id` và `line_id` cần duy nhất. Khai báo `<id>` không tự phân giải một ResultSet có hai nhãn cùng tên `id`.

## 6. Chọn sai id có thể làm mất tính phân biệt

### 6.1. Dùng trạng thái làm định danh đơn hàng

```xml
<id property="status" column="order_status" />
<result property="id" column="order_id" />
```

Nếu nhiều đơn hàng cùng trạng thái `PAID`, thuộc tính được đánh dấu định danh không đủ để phân biệt chúng trong một ánh xạ kết quả lồng nhau. Các dòng có thể bị nhận diện như cùng một đối tượng theo khóa ánh xạ đang tạo, dẫn tới gộp dữ liệu không đúng.

`status` không trở thành định danh tốt chỉ vì nó luôn khác `null`.

### 6.2. Dùng tên sản phẩm làm định danh dòng chi tiết

```xml
<id property="productName" column="line_product_name" />
```

Một đơn hàng có thể có hai dòng khác nhau cho cùng một sản phẩm, chẳng hạn khác lô hàng hoặc điều kiện bán. Nếu tên không duy nhất trong mô hình, đánh dấu nó là định danh có thể làm mất sự phân biệt giữa hai dòng.

Hãy dùng khóa ổn định của dòng, hoặc đầy đủ các thành phần khóa ghép theo thiết kế dữ liệu.

### 6.3. Đánh dấu mọi trường là id

```xml
<id property="id" column="order_id" />
<id property="status" column="order_status" />
<id property="orderNumber" column="order_number" />
```

Cách này có thể vẫn phân biệt được dữ liệu trong một số truy vấn, nhưng công bố sai ý nghĩa nếu chỉ `order_id` đã là định danh. Nó làm nhận diện nội bộ phụ thuộc thêm vào các giá trị mô tả không cần thiết.

Chỉ chọn những thuộc tính thực sự cần cho định danh đối tượng. Một thuộc tính có giá trị hữu ích không đồng nghĩa nó phải tham gia khóa.

## 7. Khóa ghép dùng nhiều phần tử id

Giả sử bảng tài khoản trong môi trường nhiều tenant có khóa chính:

```text
(tenant_id, account_id)
```

`account_id = 10` có thể tồn tại ở nhiều tenant. ResultMap nên thể hiện đầy đủ:

```xml
<resultMap id="tenantAccountMap"
           type="com.example.account.TenantAccountView"
           autoMapping="false">
    <id property="tenantId" column="tenant_id" />
    <id property="accountId" column="account_id" />
    <result property="email" column="email" />
    <result property="displayName" column="display_name" />
</resultMap>
```

Ví dụ giả định lớp Java có các thuộc tính tương ứng và SQL chọn đủ cột.

Định danh cần phân biệt:

```text
(tenant=1, account=10)
(tenant=2, account=10)
```

Nếu chỉ đánh dấu `accountId`, hai đối tượng trên không có đầy đủ thành phần nhận diện theo mô hình dữ liệu. Không chọn một phần khóa chỉ vì dữ liệu thử hiện tại chỉ có một tenant.

Với collection lồng nhau, MyBatis còn xét ngữ cảnh đối tượng cha khi kết hợp kết quả. Tuy vậy, một resultMap nên thể hiện định danh phù hợp cho đối tượng mà nó mô tả, đặc biệt khi được tái sử dụng ở nhiều truy vấn hoặc vị trí khác nhau.

## 8. Thuộc tính ánh xạ trên id và result

Cả hai có thể khai báo những thông tin về ánh xạ dữ liệu, chẳng hạn:

```xml
<id property="id"
    column="order_id"
    javaType="java.lang.Long" />

<result property="status"
        column="order_status"
        javaType="java.lang.String" />
```

Các thành phần thường gặp:

| Thuộc tính | Vai trò |
| --- | --- |
| `property` | Thuộc tính Java nhận giá trị |
| `column` | Tên/nhãn cột trong kết quả |
| `javaType` | Kiểu Java của giá trị nhận khi cần chỉ rõ |
| `jdbcType` | Thông tin kiểu JDBC khi cách ánh xạ cần đến |
| `typeHandler` | Bộ chuyển đổi cụ thể nếu kiểu dữ liệu yêu cầu |

Không cần thêm mọi thuộc tính vào mọi khai báo. Với JavaBean có kiểu rõ và các kiểu JDBC thông thường, MyBatis thường có đủ thông tin để chọn cách đọc. Chỉ khai báo bổ sung khi nó làm hợp đồng chính xác hơn hoặc đáp ứng một yêu cầu kiểu dữ liệu cụ thể.

Ví dụ cột định danh số lớn nên ánh xạ sang kiểu Java có miền giá trị phù hợp. Thẻ `<id>` không bảo vệ một thuộc tính `Integer` khỏi việc nhận giá trị vượt phạm vi của nó.

## 9. id không có những tác dụng nào?

### 9.1. Không tạo ràng buộc khóa chính trong cơ sở dữ liệu

```xml
<id property="id" column="order_id" />
```

không chạy DDL, không thêm `PRIMARY KEY`, không tạo index và không kiểm tra tính duy nhất ở schema. Những điều đó thuộc thiết kế và migration cơ sở dữ liệu.

Một resultMap có thể công bố một định danh sai so với dữ liệu; MyBatis không tự sửa schema để làm nó đúng.

### 9.2. Không sinh khóa khi INSERT

Phần tử `<id>` thuộc ánh xạ kết quả đọc. Nếu cần nhận khóa sinh sau thao tác ghi, các cấu hình như `useGeneratedKeys`, `keyProperty`, `keyColumn` hoặc `<selectKey>` giải quyết bài toán đó.

Không thêm `<id>` vào một resultMap rồi chờ đối tượng truyền vào `INSERT` tự nhận khóa nếu statement ghi chưa được cấu hình phù hợp.

### 9.3. Không tự thêm điều kiện WHERE

Đánh dấu thuộc tính id không khiến MyBatis tự tạo:

```sql
WHERE id = ?
```

SQL vẫn do người viết Mapper cung cấp. `resultMap` mô tả cách đọc kết quả, không thay thế điều kiện lọc của câu truy vấn.

### 9.4. Không tự sửa equals và hashCode

MyBatis dùng thông tin ánh xạ để xử lý kết quả theo cơ chế nội bộ. Điều đó không viết thêm `equals`/`hashCode` vào lớp Java.

Một `Set<OrderDetails>` dùng quy tắc bằng nhau của đối tượng Java, không tự biết rằng `<id property="id">` trong XML là hợp đồng `equals`. Nếu ứng dụng cần so sánh đối tượng theo định danh, thiết kế đó phải được thể hiện ở mô hình Java một cách phù hợp.

### 9.5. Không phải DISTINCT cho mọi truy vấn

Đừng hiểu rằng có `<id>` thì mọi dòng có cùng id sẽ tự bị loại trong mọi dạng kết quả. Việc kết hợp đối tượng theo định danh thể hiện rõ trong ánh xạ quan hệ lồng nhau; một truy vấn phẳng và một đồ thị đối tượng có cơ chế xử lý khác nhau.

Nếu SQL cần loại dòng trùng hoặc tổng hợp dữ liệu, hãy thiết kế truy vấn và hình dạng kết quả đúng mục đích. `<id>` không thay thế `DISTINCT`, `GROUP BY` hoặc điều kiện join.

## 10. Cột định danh phải thực sự có trong kết quả

ResultMap khai báo:

```xml
<id property="id" column="order_id" />
```

nhưng SQL chỉ chọn:

```sql
SELECT
    po.order_number AS order_number,
    po.status AS order_status
FROM purchase_order po;
```

thì hợp đồng ánh xạ định danh đã thiếu dữ liệu đầu vào. Một khai báo đúng tên trong XML không tự làm cột xuất hiện trong ResultSet.

Với một DTO phẳng, lỗi có thể lộ qua `id = null`. Với ánh xạ lồng nhau, thiếu thông tin nhận diện còn có thể ảnh hưởng cách dựng đồ thị đối tượng. Cần kiểm tra cả giá trị id, số đối tượng cha và số phần tử con mong đợi.

Các quy tắc thực dụng:

- SQL trả đủ các thành phần định danh đã khai báo.
- Alias trong SQL khớp `column` của resultMap.
- Cột định danh của các vai trò có nhãn khác nhau.
- Không biến `NULL` của phía không có quan hệ thành một giá trị giả như `0` nếu điều đó làm sai ý nghĩa đối tượng vắng mặt.
- Dùng định danh ổn định, phù hợp với tính duy nhất của đối tượng trong mô hình.

## 11. Kiểm chứng bằng dữ liệu có thể làm lộ lỗi định danh

Các đoạn kiểm tra sau dành cho ứng dụng thực hành, giả định schema, dữ liệu và Mapper đã được cấu hình, cùng các hàm assert từ framework kiểm thử.

```java
List<OrderDetails> orders = mapper.findAll();

assertEquals(2, orders.size());

OrderDetails first = orders.get(0);
assertEquals(Long.valueOf(100L), first.getId());
assertEquals("ORD-100", first.getOrderNumber());
assertEquals("PAID", first.getStatus());
assertEquals(2, first.getLines().size());

assertEquals(Long.valueOf(501L), first.getLines().get(0).getId());
assertEquals("Bàn phím", first.getLines().get(0).getProductName());
assertEquals(Integer.valueOf(2), first.getLines().get(0).getQuantity());

assertEquals(Long.valueOf(502L), first.getLines().get(1).getId());
assertEquals("Chuột", first.getLines().get(1).getProductName());
assertEquals(Integer.valueOf(1), first.getLines().get(1).getQuantity());

OrderDetails second = orders.get(1);
assertEquals(Long.valueOf(101L), second.getId());
assertNotNull(second.getLines());
assertTrue(second.getLines().isEmpty());
```

Thứ tự trong ví dụ được câu SQL xác định bằng `ORDER BY`. Nếu truy vấn không công bố thứ tự, kiểm thử nên tìm đối tượng theo id hoặc đối chiếu tập dữ liệu thay vì phụ thuộc vị trí.

Để phát hiện những lỗi khó hơn, bổ sung dữ liệu theo hợp đồng thực tế:

| Ca dữ liệu | Lỗi có thể phát hiện |
| --- | --- |
| Hai đơn hàng cùng trạng thái | Dùng trạng thái làm định danh cha |
| Hai dòng chi tiết cùng tên sản phẩm nhưng id khác | Dùng tên thay định danh dòng |
| Hai tenant có cùng account_id | Bỏ một phần khóa ghép |
| Đơn hàng không có chi tiết | Tạo phần tử con giả từ LEFT JOIN |
| Các cột id có giá trị khác nhau giữa cha và con | Lấy nhầm nhãn cột |

Một ca chỉ có một đơn hàng và một dòng chi tiết ít có khả năng làm lộ vấn đề nhận diện đối tượng.

## 12. Một cách đọc resultMap hiệu quả

Khi gặp một resultMap, có thể đọc theo thứ tự:

1. `type` cho biết đối tượng nào được tạo.
2. Các phần tử `<id>` cho biết những giá trị nào định danh đối tượng đó.
3. Các phần tử `<result>` cho biết dữ liệu mô tả được điền vào đâu.
4. `association` và `collection` cho biết các đối tượng liên quan được dựng như thế nào.
5. SQL cho biết các nhãn và giá trị đó thực sự đến từ đâu.

Nếu không giải thích được vì sao một thuộc tính được đặt trong `<id>`, hãy xem lại tính duy nhất, tính ổn định và phạm vi sử dụng của đối tượng. Không chọn theo tên field hoặc theo thứ tự cột đơn thuần.

Với các kiểu chỉ dùng cho thống kê không có khóa vật lý trực tiếp, cần xác định bộ giá trị nào đại diện cho một kết quả theo nghiệp vụ. Không bịa một định danh không có ý nghĩa chỉ để mọi resultMap đều trông giống bảng có cột `id`.

## 13. Bài tập thực hành

### Bài tập 1: phân loại thuộc tính

Cho `ProductView` có `id`, `sku`, `name`, `price`, `status`, trong đó khóa chính là `id` và `sku` có ràng buộc duy nhất. Hãy chọn một cách khai báo `<id>` và các `<result>` còn lại, rồi giải thích vì sao không cần đánh dấu mọi thuộc tính là định danh.

### Bài tập 2: sửa định danh sai

Một collection dòng chi tiết đang dùng:

```xml
<collection property="lines" ofType="com.example.order.OrderLineView">
    <id property="productName" column="line_product_name" />
    <result property="id" column="line_id" />
    <result property="quantity" column="line_quantity" />
</collection>
```

Mô hình cho phép hai dòng cùng tên sản phẩm nhưng khác id. Hãy sửa cấu hình và chọn dữ liệu kiểm thử có thể phát hiện lỗi trước khi sửa.

### Bài tập 3: khóa ghép

Cho đối tượng được định danh bằng `(tenantId, accountId)`. Viết resultMap và danh sách `SELECT` có alias tương ứng. Hãy chỉ ra ca dữ liệu cho thấy vì sao `accountId` một mình chưa đủ.

### Bài tập 4: giải thích các giới hạn

Với khai báo:

```xml
<id property="id" column="order_id" />
```

hãy giải thích vì sao nó không tự:

1. Sinh id khi thêm dữ liệu.
2. Tạo khóa chính trong schema.
3. Thêm điều kiện `WHERE`.
4. Ghi đè `equals`/`hashCode` của lớp Java.
5. Loại mọi dòng trùng trong một truy vấn SQL bất kỳ.

## 14. Ghi nhớ

`<result>` ánh xạ dữ liệu vào thuộc tính; `<id>` làm việc đó và còn đánh dấu thành phần định danh đối tượng trong quá trình ánh xạ. Sự khác biệt này đặc biệt quan trọng khi nhiều dòng join cần được ghép thành các đối tượng cha và collection con.

Hãy chọn bộ thuộc tính định danh đúng, trả đủ các cột tương ứng và giữ alias nhất quán. Kiểm tra số đối tượng, số phần tử con và dữ liệu của từng đối tượng để xác nhận cấu hình thể hiện đúng mô hình.