# Kiểm soát khóa nhận diện để ghép đúng các hàng kết quả

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ kết quả về Java. Một truy vấn join có thể trả nhiều hàng cho cùng đối tượng cha, đồng thời lặp lại một đối tượng con vì còn nối với một tập dữ liệu khác. Để dựng đúng đồ thị đối tượng, MyBatis cần nhận diện được đâu là cùng một đối tượng và đâu là những đối tượng khác nhau.

Bài học thuộc chương **resultMap**, tập trung vào việc kiểm soát các khóa nhận diện trong ánh xạ kết quả lồng nhau. Nội dung liên quan trực tiếp đến `<id>`, `collection`, `association`, alias, thứ tự kết quả và kiểm thử. Hiểu rõ phần này giúp dùng Mapper và SqlSession nhất quán, đồng thời tránh tối ưu truy vấn bằng những cách làm mất dữ liệu khi tích hợp vào ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt hàng SQL với đối tượng cha và phần tử con.
- Chọn khóa nhận diện ở từng tầng của resultMap.
- Giải thích cách một kết quả join có nhiều hàng được ghép thành một đồ thị.
- Phát hiện khóa quá hẹp làm gộp nhầm và khóa quá rộng làm tách sai.
- Xử lý khóa ghép, quan hệ vắng mặt và dữ liệu có tên/mã mô tả trùng nhau.
- Nhận biết giới hạn của việc ghép kết quả đối với phân trang, tổng hợp và hiệu năng.

## 2. Một hàng SQL không nhất thiết là một đối tượng cha

Một đơn hàng có hai dòng chi tiết:

```text
Đơn hàng 100
    Dòng 501
    Dòng 502
```

Khi join, SQL có thể trả:

```text
order_id    line_id
100         501
100         502
```

Nếu muốn `List<OrderView>`, kết quả Java thường cần một đơn hàng với hai dòng, không phải hai đơn hàng có cùng id.

Khi thêm hai nhãn của đơn hàng, dữ liệu có thể thành:

```text
order_id    line_id    tag_id
100         501        7
100         501        9
100         502        7
100         502        9
```

Bốn hàng SQL mô tả:

```text
Một đơn hàng
    Hai dòng chi tiết
    Hai nhãn
```

MyBatis cần ba hợp đồng nhận diện:

| Tầng đối tượng | Khóa nhận diện trong ví dụ |
| --- | --- |
| Đơn hàng | `order_id` |
| Dòng chi tiết | `line_id`, trong ngữ cảnh đơn hàng |
| Nhãn | `tag_id`, trong ngữ cảnh đơn hàng |

Những giá trị này được công bố bằng các phần tử `<id>` trong từng phạm vi resultMap.

## 3. Khóa nhận diện của ánh xạ là gì?

Khai báo:

```xml
<id property="id" column="order_id" />
```

vừa ánh xạ `order_id` vào thuộc tính `id`, vừa đánh dấu giá trị tham gia nhận diện đối tượng.

Trong xử lý nested results, MyBatis sử dụng các ánh xạ định danh để xây dựng khóa nội bộ và nhận biết các lần xuất hiện của đối tượng. Với đối tượng con, ngữ cảnh cha tham gia vào cách kết hợp khóa, giúp phân chia các phần tử thuộc từng cha.

Không cần biết chi tiết cấu trúc lớp khóa nội bộ để viết đúng Mapper. Cần xác định rõ:

1. Đối tượng đang mô tả là gì?
2. Bộ giá trị nào phân biệt nó với đối tượng khác trong mô hình và ngữ cảnh này?
3. SQL có trả đầy đủ, nhất quán các giá trị đó không?

Khóa nội bộ để ghép ResultSet không phải một ràng buộc mới trong cơ sở dữ liệu, không sinh khóa khi `INSERT` và không thay cho `equals`/`hashCode` của Java.

Nếu không khai báo `<id>` rõ ràng, MyBatis có thể dùng những ánh xạ khác để xây dựng nhận diện. Điều đó không có nghĩa mọi truy vấn lập tức sai, nhưng hợp đồng trở nên khó kiểm soát hơn. Hãy công bố những thành phần định danh thực sự cần thiết.

## 4. Ví dụ đầy đủ: đơn hàng, dòng chi tiết và nhãn

### 4.1. Schema

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);

CREATE TABLE tag (
    id BIGINT PRIMARY KEY,
    tag_name VARCHAR(80) NOT NULL
);

CREATE TABLE order_tag (
    order_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,
    PRIMARY KEY (order_id, tag_id),
    FOREIGN KEY (order_id) REFERENCES purchase_order(id),
    FOREIGN KEY (tag_id) REFERENCES tag(id)
);
```

Một đơn hàng có thể có nhiều dòng cùng SKU, chẳng hạn do nghiệp vụ tách lô hoặc điều kiện giao. Vì vậy, SKU không phải khóa của dòng chi tiết trong mô hình này.

### 4.2. Dữ liệu có thể làm lộ lỗi ghép

```sql
INSERT INTO purchase_order (id, order_number, status)
VALUES (100, 'ORD-100', 'PAID');

INSERT INTO purchase_order (id, order_number, status)
VALUES (101, 'ORD-101', 'PAID');

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (501, 100, 'KB-001', 2);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (502, 100, 'KB-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (503, 101, 'MS-001', 1);

INSERT INTO tag (id, tag_name) VALUES (7, 'VIP');
INSERT INTO tag (id, tag_name) VALUES (9, 'GIFT');

INSERT INTO order_tag (order_id, tag_id) VALUES (100, 7);
INSERT INTO order_tag (order_id, tag_id) VALUES (100, 9);
```

Các đặc điểm được chọn có chủ đích:

- Hai đơn hàng cùng trạng thái để phát hiện việc dùng trạng thái làm khóa cha.
- Hai dòng cùng SKU nhưng id khác để phát hiện việc dùng SKU làm khóa dòng.
- Một đơn hàng có nhiều dòng và nhiều nhãn để phát hiện phần tử lặp do join.
- Đơn hàng còn lại không có nhãn để kiểm tra quan hệ vắng mặt.

### 4.3. Các lớp Java

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String sku;
    private Integer quantity;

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

public class TagView {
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

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String orderNumber;
    private String status;
    private List<OrderLineView> lines = new ArrayList<>();
    private List<TagView> tags = new ArrayList<>();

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

    public List<TagView> getTags() {
        return tags;
    }

    public void setTags(List<TagView> tags) {
        this.tags = tags;
    }
}
```

### 4.4. Mapper

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderView> findAll();
}
```

### 4.5. ResultMap và SQL

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderViewMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id">
            <id property="id" column="line_id" />
            <result property="sku" column="line_sku" />
            <result property="quantity" column="line_quantity" />
        </collection>

        <collection property="tags"
                    ofType="com.example.order.TagView"
                    notNullColumn="tag_id">
            <id property="id" column="tag_id" />
            <result property="name" column="tag_name" />
        </collection>
    </resultMap>

    <select id="findAll" resultMap="orderViewMap">
        SELECT
            po.id AS order_id,
            po.order_number AS order_number,
            po.status AS order_status,
            ol.id AS line_id,
            ol.sku AS line_sku,
            ol.quantity AS line_quantity,
            t.id AS tag_id,
            t.tag_name AS tag_name
        FROM purchase_order po
        LEFT JOIN order_line ol
            ON ol.order_id = po.id
        LEFT JOIN order_tag ot
            ON ot.order_id = po.id
        LEFT JOIN tag t
            ON t.id = ot.tag_id
        ORDER BY
            po.id,
            ol.id,
            t.id
    </select>

</mapper>
```

Nhãn của từng vai trò là duy nhất. `<id column="order_id">` không tranh chấp với `<id column="line_id">` hoặc `<id column="tag_id">`.

## 5. Đi từng hàng để hiểu cách ghép

Với đơn hàng `100`, xét bốn hàng theo thứ tự SQL:

| Hàng | order_id | line_id | tag_id | Điều cần đạt trong đồ thị |
| --- | --- | --- | --- | --- |
| 1 | 100 | 501 | 7 | Tạo đơn hàng, thêm dòng 501 và nhãn 7 |
| 2 | 100 | 501 | 9 | Dùng lại đơn hàng, nhận ra dòng 501 đã có, thêm nhãn 9 |
| 3 | 100 | 502 | 7 | Dùng lại đơn hàng, thêm dòng 502, nhận ra nhãn 7 đã có |
| 4 | 100 | 502 | 9 | Các đối tượng tương ứng đều đã được nhận diện |

Kết quả mong đợi:

```text
OrderView id=100
    lines: [501, 502]
    tags:  [7, 9]
```

Không phải:

```text
lines: [501, 501, 502, 502]
tags:  [7, 9, 7, 9]
```

Với đơn hàng `101`, SQL vẫn trả một hàng vì có dòng `503`, nhưng phía nhãn là `NULL`. `notNullColumn="tag_id"` giúp thể hiện rằng không có một nhãn con cần tạo.

Toàn bộ kết quả có năm hàng SQL nhưng hai đối tượng cha, ba dòng chi tiết và hai phần tử nhãn trong đồ thị của dữ liệu mẫu.

## 6. Khóa quá hẹp làm gộp nhầm

### 6.1. Dùng trạng thái thay id đơn hàng

Nếu đánh dấu `order_status` là thành phần định danh duy nhất, hai đơn hàng `100`, `101` cùng `PAID` không còn được phân biệt theo mô hình mong muốn.

Các dòng có thể bị ghép vào cùng một đối tượng cha theo khóa ánh xạ đã khai báo, làm mất ranh giới giữa hai đơn hàng.

Một thuộc tính luôn có dữ liệu chưa chắc là khóa. Nó cần phân biệt đúng các đối tượng trong phạm vi của hợp đồng.

### 6.2. Dùng SKU thay id dòng chi tiết

Nếu collection dòng chỉ nhận diện bằng `line_sku`, hai dòng `501`, `502` cùng `KB-001` có thể bị coi như cùng một phần tử dù chúng là hai dòng nghiệp vụ riêng.

Kết quả chỉ còn một dòng chi tiết hoặc mất thông tin phân biệt. Cách sửa là dùng `line_id`, không phải đổi `List` sang `Set` hay lấy tên sản phẩm dài hơn làm khóa.

### 6.3. Bỏ một thành phần khóa ghép

Nếu định danh thật là `(tenant_id, order_id)`, chỉ dùng `order_id` không phân biệt được những đơn hàng cùng số ở hai tenant.

Cần trả và khai báo đủ các thành phần cần thiết. Dữ liệu thử chỉ có một tenant có thể không làm lộ lỗi.

## 7. Khóa quá rộng cũng làm ghép sai

Khóa nhận diện nên ổn định cho cùng một đối tượng qua mọi hàng mô tả nó.

Nếu đưa một giá trị thay đổi theo hàng con vào bộ định danh của đơn hàng, chẳng hạn id nhãn đang join qua một thuộc tính phụ, đơn hàng `100` có thể bị tách thành nhiều đối tượng theo từng nhãn.

Các ví dụ giá trị không nên dùng tùy tiện làm thành phần định danh cha:

- Số thứ tự của hàng trong ResultSet.
- Id của một dòng con không thuộc định danh cha.
- Một biểu thức phụ thuộc từng phần tử join.
- Một giá trị ngẫu nhiên hoặc thay đổi trên mỗi hàng.

Đánh dấu mọi trường bằng `<id>` không phải cách chắc chắn nhất để tránh gộp nhầm. Nó có thể làm bộ nhận diện phụ thuộc vào dữ liệu mô tả và các giá trị thay đổi không cần thiết.

Hãy chọn bộ giá trị **đủ phân biệt nhưng nhất quán** cho đối tượng đang mô tả.

## 8. Thuộc tính mô tả của cùng một đối tượng cũng phải nhất quán

Ngay cả khi khóa `order_id` đúng, các hàng cùng mô tả một đơn hàng vẫn cần thống nhất về các thuộc tính đơn trị như `orderNumber`, `status`.

Ví dụ một biểu thức phụ thuộc dòng chi tiết được đặt vào `OrderView.status` có thể làm các hàng cùng `order_id` mang những giá trị khác nhau. Khi đích chỉ có một thuộc tính scalar, mô hình chưa nói rõ giá trị nào đại diện cho đơn hàng.

Không dựa vào việc một hàng nào đó được xử lý trước để quyết định nghiệp vụ. Cần:

- Đưa dữ liệu thay đổi theo dòng vào đối tượng con.
- Hoặc tính toán một giá trị tổng hợp có ý nghĩa cho toàn bộ đơn hàng.
- Hoặc chọn một dòng cụ thể bằng quy tắc SQL rõ ràng nếu nghiệp vụ yêu cầu.

Khóa đúng giúp nhận diện cùng đối tượng; nó không tự giải quyết mâu thuẫn ngữ nghĩa giữa các giá trị mô tả đối tượng đó.

## 9. Khóa ghép và phạm vi cha–con

### 9.1. Nhiều phần tử id cho một định danh

Ví dụ đối tượng theo tenant:

```xml
<resultMap id="tenantOrderMap"
           type="com.example.order.TenantOrderView"
           autoMapping="false">
    <id property="tenantId" column="tenant_id" />
    <id property="orderId" column="order_id" />
    <result property="orderNumber" column="order_number" />
</resultMap>
```

Ví dụ giả định lớp Java và SQL trả đầy đủ những thuộc tính/cột đó.

Bộ nhận diện phân biệt:

```text
(tenant=1, order=100)
(tenant=2, order=100)
```

### 9.2. Khóa cục bộ của phần tử con

Một schema khác có thể dùng khóa chính dòng chi tiết là `(order_id, line_number)` thay vì một `line_id` toàn cục.

Trong collection lồng nhau, MyBatis kết hợp nhận diện con với ngữ cảnh cha. Vì vậy, một số định danh cục bộ có thể phân biệt được phần tử trong đúng collection cha của nó. Tuy nhiên, khi thiết kế một map có thể được tái sử dụng, cần xác định đầy đủ danh tính của đối tượng và phạm vi sử dụng thay vì dựa vào giả định ngầm.

Một khai báo đầy đủ cho mô hình khóa ghép có thể là:

```xml
<collection property="lines"
            ofType="com.example.order.CompositeLineView"
            notNullColumn="line_number">
    <id property="orderId" column="line_order_id" />
    <id property="lineNumber" column="line_number" />
    <result property="sku" column="line_sku" />
</collection>
```

SQL cần trả các nhãn tương ứng từ phía dòng chi tiết. `CompositeLineView` cần có các thuộc tính được khai báo trong cấu hình.

Điều cần tránh là một map chỉ đúng tình cờ trong một cha cụ thể nhưng bị dùng ở phạm vi khác mà không còn đủ thông tin phân biệt.

## 10. NULL và đối tượng con không tồn tại

Với `LEFT JOIN`, cột định danh phía con có thể là `NULL` khi không có quan hệ phù hợp. Không tạo một phần tử con chỉ vì phía cha vẫn có id.

Ví dụ sai ý nghĩa:

```sql
COALESCE(t.id, 0) AS tag_id
```

Nếu `tag_id` được dùng để kiểm tra sự hiện diện, thay `NULL` bằng `0` có thể tạo một nhãn giả. Tương tự, lấy `po.id` làm định danh cho một phần tử con không tồn tại cũng có thể làm mất ranh giới giữa dữ liệu cha và con.

Các nguyên tắc:

1. Dùng cột nhận diện từ đúng phía đối tượng con.
2. Giữ `NULL` thể hiện sự vắng mặt nếu đó là hợp đồng của join.
3. Chọn `notNullColumn` phù hợp với định danh quan hệ.
4. Dùng kiểu Java có thể biểu diễn trạng thái chưa có dữ liệu khi cần.

Không có dòng cha khác với có dòng cha nhưng collection rỗng. DTO và kiểm thử nên thể hiện rõ hai trường hợp đó.

## 11. resultOrdered là một cam kết về thứ tự

MyBatis có thuộc tính `resultOrdered` cho statement dùng nested results. Khi đặt `true`, người viết cam kết dữ liệu đã được sắp xếp sao cho các hàng của cùng một đối tượng cha nằm liên tiếp; sau khi chuyển sang nhóm cha khác, không còn quay lại nhóm trước.

Ví dụ của bài có:

```sql
ORDER BY po.id, ol.id, t.id
```

và `po.id` là khóa cha duy nhất trong schema minh họa. Nếu chọn tối ưu theo thứ tự này, có thể khai báo:

```xml
<select id="findAll"
        resultMap="orderViewMap"
        resultOrdered="true">
    <!-- Câu SQL giữ đúng thứ tự nhóm cha đã cam kết -->
</select>
```

Đây là phần minh họa thuộc tính, không phải statement hoàn chỉnh thay cho SQL trước đó.

`resultOrdered` không:

- Tự thêm `ORDER BY`.
- Tự sửa khóa nhận diện bị sai.
- Cho phép dữ liệu cùng cha xuất hiện rải rác mà vẫn giữ cam kết nhóm.

Với khóa cha ghép, thứ tự cần bảo đảm đúng nhóm theo toàn bộ hợp đồng nhận diện. Không bật thuộc tính này chỉ vì một lần chạy trông có vẻ đã được gom.

## 12. Ghép đúng đối tượng không sửa mọi vấn đề SQL

### 12.1. Không làm số hàng join nhỏ đi

Hai collection độc lập có thể nhân số hàng: số dòng chi tiết nhân số nhãn của từng cha. MyBatis có thể dựng đúng mỗi phần tử một lần trong đồ thị, nhưng cơ sở dữ liệu và mạng vẫn phải xử lý những hàng đã được tạo.

Nếu một cha có nhiều collection lớn, cân nhắc chiến lược lấy dữ liệu phù hợp thay vì chỉ dựa vào định danh để loại phần tử lặp trong bộ nhớ.

### 12.2. Không sửa phép tổng hợp bị nhân dòng

Trong dữ liệu mẫu, hai dòng có lượng `2`, `1`, tổng thật là `3`. Nếu join cả hai nhãn rồi `SUM(ol.quantity)` trực tiếp trên các hàng bị nhân, có thể nhận `6`.

Việc collection Java cuối cùng chỉ có hai dòng không sửa một giá trị `SUM` đã tính sai ở SQL. Cần tổng hợp trước ở phạm vi phù hợp hoặc thiết kế truy vấn đúng ý nghĩa.

### 12.3. Không phục hồi dữ liệu bị cắt khi phân trang hàng join

Nếu chỉ lấy hai hàng đầu của kết quả đơn hàng `100`, có thể nhận:

```text
100, 501, 7
100, 501, 9
```

Dòng `502` chưa được truy vấn trả về. Khóa nhận diện đúng cũng không thể tự bổ sung phần tử thiếu.

Khi muốn phân trang theo đối tượng cha, cần thiết kế phân trang ở tập cha rồi lấy đủ dữ liệu con cho các cha đó, hoặc dùng một truy vấn có cấu trúc tương đương theo dialect. Nếu lấy bằng nhiều statement, cần xét cả thứ tự kết quả và yêu cầu nhất quán giao dịch.

Không xem `LIMIT` trên các hàng join là một hợp đồng phân trang cha đầy đủ chỉ vì phương thức trả `List<OrderView>`.

## 13. Kiểm chứng khóa bằng số lượng và tương quan dữ liệu

Các đoạn mã dưới đây dành cho ứng dụng thực hành, giả định dữ liệu và framework kiểm thử đã được chuẩn bị. SQL của ví dụ có thứ tự rõ ràng.

```java
List<OrderView> orders = mapper.findAll();

assertEquals(2, orders.size());

OrderView first = orders.get(0);
assertEquals(Long.valueOf(100L), first.getId());
assertEquals("ORD-100", first.getOrderNumber());
assertEquals(2, first.getLines().size());
assertEquals(2, first.getTags().size());

assertEquals(Long.valueOf(501L), first.getLines().get(0).getId());
assertEquals("KB-001", first.getLines().get(0).getSku());
assertEquals(Integer.valueOf(2), first.getLines().get(0).getQuantity());

assertEquals(Long.valueOf(502L), first.getLines().get(1).getId());
assertEquals("KB-001", first.getLines().get(1).getSku());
assertEquals(Integer.valueOf(1), first.getLines().get(1).getQuantity());

OrderView second = orders.get(1);
assertEquals(Long.valueOf(101L), second.getId());
assertEquals(1, second.getLines().size());
assertEquals(Long.valueOf(503L), second.getLines().get(0).getId());
assertTrue(second.getTags().isEmpty());
```

Có thể đối chiếu nhãn bằng tập id thay vì gắn kỳ vọng vào thứ tự collection:

```java
java.util.Set<Long> tagIds = first.getTags().stream()
    .map(TagView::getId)
    .collect(java.util.stream.Collectors.toSet());

assertEquals(java.util.Set.of(7L, 9L), tagIds);
assertEquals(2, first.getTags().size());
```

Kiểm tra cả tập id lẫn kích thước giúp không bỏ qua phần tử lặp bị tập hợp che đi. Kiểm tra thêm tên nhãn nếu cần xác nhận ánh xạ dữ liệu mô tả.

Một kiểm thử chỉ có một cha, một con và không có trường hợp trùng giá trị mô tả sẽ khó phát hiện lỗi nhận diện. Hãy chọn dữ liệu làm lộ những giả định sai.

## 14. Quy trình chẩn đoán ghép sai

Khi thấy collection thiếu phần tử hoặc đối tượng cha bị tách/gộp bất thường, có thể lần theo:

1. Chạy hoặc quan sát đúng SQL để biết những hàng nào thực sự được trả về.
2. Liệt kê nhãn cột và loại bỏ nhãn trùng, alias sai.
3. Đánh dấu bộ `<id>` của cha và từng đối tượng con.
4. Với mỗi hàng, viết ra bộ giá trị nhận diện ở từng tầng.
5. Tìm hai đối tượng khác nhau nhưng có cùng bộ nhận diện, hoặc cùng một đối tượng nhưng bộ nhận diện lại thay đổi.
6. Kiểm tra `NULL`, điều kiện join, phân trang và các biểu thức phụ thuộc hàng.
7. Đối chiếu số cha, số con và dữ liệu cụ thể sau ánh xạ.

Đừng bắt đầu bằng cách thêm `DISTINCT`, đổi collection sang Set hoặc đánh dấu mọi trường là id. Những thay đổi đó có thể làm triệu chứng khác đi mà vẫn không công bố đúng mô hình dữ liệu.

## 15. Bài tập thực hành

### Bài tập 1: ghép theo từng hàng

Với bốn hàng của đơn hàng `100` trong bài, hãy vẽ đồ thị đối tượng sau mỗi hàng. Chỉ ra những bước cần dùng lại đối tượng đã nhận diện thay vì thêm phần tử mới.

### Bài tập 2: khóa dòng không phải SKU

Thay `<id column="line_id">` bằng định danh theo `line_sku` trong một bản cấu hình thử nghiệm của bạn. Dùng hai dòng cùng SKU, khác id và số lượng để xác định điều gì bị mất theo hợp đồng mong muốn, rồi sửa lại.

### Bài tập 3: tenant và khóa ghép

Tạo hai đơn hàng có cùng `order_id` ở hai tenant. Viết resultMap có đủ thành phần định danh và đề xuất dữ liệu kiểm thử có thể phát hiện việc bỏ `tenant_id`.

### Bài tập 4: phân trang

Một đơn hàng có ba dòng, mỗi dòng có thể kết hợp với hai nhãn trong kết quả join. Nếu SQL chỉ lấy bốn hàng đầu, hãy giải thích vì sao collection có thể chưa đủ và đề xuất cách phân trang theo tập cha.

### Bài tập 5: tách lỗi SQL khỏi lỗi ánh xạ

Tổng lượng hàng của đơn `100` là `3`, nhưng một truy vấn tổng hợp sau join nhãn trả `6`. Hãy giải thích vì sao thêm `<id>` đúng cho collection không sửa được kết quả tổng hợp này.

## 16. Ghi nhớ

Khóa nhận diện phải đủ để phân biệt các đối tượng khác nhau và phải ổn định qua mọi hàng mô tả cùng một đối tượng. Đặt đúng `<id>` ở từng tầng, trả đủ cột, giữ alias riêng và biểu diễn quan hệ vắng mặt bằng `NULL` phù hợp.

MyBatis có thể ghép nhiều hàng thành một đồ thị đúng, nhưng không khôi phục dữ liệu SQL chưa trả, không sửa phép tổng hợp sai và không tự làm join nhiều collection trở nên ít tốn kém. Kiểm chứng cả hình dạng đối tượng lẫn dữ liệu nguồn giúp xác định đúng ranh giới cần sửa.