# Vai trò của `id` trong loại bỏ đối tượng trùng khi ghép kết quả

Khi một truy vấn JOIN trả nhiều hàng cho cùng đối tượng cha hoặc con, MyBatis cần biết những hàng nào đại diện cho cùng một đối tượng. Trong nested result mapping, các phần tử `<id>` cung cấp những giá trị định danh để MyBatis nhận diện lại đối tượng và xây đồ thị thay vì thêm lại cùng phần tử cho mỗi hàng SQL.

Bài này thuộc chương **Quan hệ dữ liệu** của module **MYBATIS**. Trọng tâm là phân biệt hàng SQL với đối tượng Java, chọn định danh đúng ở từng cấp `resultMap`, xử lý khóa ghép và hiểu giới hạn của việc gộp. Đây là một phần của cách chủ động viết SQL nhưng vẫn ánh xạ kết quả về đối tượng một cách nhất quán.

## 1. Một đối tượng có thể xuất hiện trên nhiều hàng JOIN

Giả sử một đơn hàng có:

- Hai dòng hàng.
- Hai nhãn.

JOIN đồng thời cả hai quan hệ có thể trả bốn tổ hợp:

```text
Đơn 101, dòng 1001, nhãn 201
Đơn 101, dòng 1001, nhãn 202
Đơn 101, dòng 1002, nhãn 201
Đơn 101, dòng 1002, nhãn 202
```

Ứng dụng thường muốn:

```text
OrderDetail 101
├── lines
│   ├── Line 1001
│   └── Line 1002
└── tags
    ├── Tag 201
    └── Tag 202
```

Không muốn có bốn đơn hàng, bốn dòng hàng hay bốn nhãn chỉ vì có bốn hàng SQL.

Câu hỏi cốt lõi là: **giá trị nào xác định rằng đây vẫn là cùng một đơn, cùng một dòng hoặc cùng một nhãn?**

## 2. `<id>` trong resultMap là gì?

Ví dụ:

```xml
<id column="order_id" property="id"/>
```

Phần tử này vừa ánh xạ giá trị cột vào thuộc tính Java, vừa đánh dấu giá trị ấy là một thành phần định danh của kết quả.

Trong nested result mapping, MyBatis dùng các giá trị định danh để xây khóa nhận diện nội bộ. Khi xử lý thêm một hàng có cùng định danh trong ngữ cảnh phù hợp, nó có thể dùng lại đối tượng đã xây và tiếp tục bổ sung quan hệ con.

Phân biệt các khái niệm có chữ “khóa”:

| Khái niệm | Nằm ở đâu? | Mục đích |
| --- | --- | --- |
| Khóa chính/khóa duy nhất | Schema cơ sở dữ liệu | Ràng buộc tính duy nhất của hàng |
| `<id>` trong resultMap | Cấu hình ánh xạ kết quả | Đánh dấu thành phần nhận diện đối tượng kết quả |
| `keyProperty` của `INSERT` | Cấu hình nhận khóa sinh | Gán khóa vừa sinh vào tham số Java |
| Key của cache truy vấn | Cơ chế cache | Nhận diện một yêu cầu/kết quả truy vấn theo cấu hình |

Khai báo `<id>` không tạo primary key trong cơ sở dữ liệu. Nó cũng không bật cache cấp hai hoặc cấu hình nhận khóa sinh cho câu `INSERT`.

## 3. Schema và dữ liệu để quan sát việc gộp

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(30) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);

CREATE TABLE order_tag (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    label VARCHAR(50) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);

INSERT INTO purchase_order (id, order_number)
VALUES (101, 'ORD-101');

INSERT INTO purchase_order (id, order_number)
VALUES (102, 'ORD-102');

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (1001, 101, 'BOOK-JAVA', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (1002, 101, 'BOOK-JAVA', 1);

INSERT INTO order_tag (id, order_id, label)
VALUES (201, 101, 'PRIORITY');

INSERT INTO order_tag (id, order_id, label)
VALUES (202, 101, 'GIFT');
```

Hai dòng hàng có cùng SKU và số lượng nhưng khác ID. Đây có thể là hai dòng độc lập theo nghiệp vụ, và mapping phải giữ cả hai.

Đơn `102` chưa có dòng hàng hoặc nhãn. Nó giúp kiểm tra việc có đối tượng cha nhưng không có phần tử con.

## 4. Các JavaBean dùng trong ví dụ

### 4.1. Dòng hàng

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String sku;
    private Integer quantity;

    public OrderLineView() {
    }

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

### 4.2. Nhãn

```java
package com.example.order;

public class OrderTagView {
    private Long id;
    private String label;

    public OrderTagView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getLabel() {
        return label;
    }

    public void setLabel(String label) {
        this.label = label;
    }
}
```

### 4.3. Đơn hàng gốc

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderDetail {
    private Long id;
    private String orderNumber;
    private List<OrderLineView> lines = new ArrayList<>();
    private List<OrderTagView> tags = new ArrayList<>();

    public OrderDetail() {
    }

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

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }

    public List<OrderTagView> getTags() {
        return tags;
    }

    public void setTags(List<OrderTagView> tags) {
        this.tags = tags;
    }
}
```

Các collection có thể được bổ sung phần tử trong quá trình ánh xạ. Ví dụ không dùng `equals` hoặc `hashCode` tùy chỉnh để quyết định việc gộp các hàng JOIN.

## 5. SQL và resultMap có định danh ở từng cấp

Mapper:

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderDetail> findAllDetails();
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">
    <resultMap id="orderDetailResult"
               type="com.example.order.OrderDetail"
               autoMapping="false">
        <id column="order_id" property="id"/>
        <result column="order_number" property="orderNumber"/>

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id"
                    autoMapping="false">
            <id column="line_id" property="id"/>
            <result column="line_sku" property="sku"/>
            <result column="line_quantity" property="quantity"/>
        </collection>

        <collection property="tags"
                    ofType="com.example.order.OrderTagView"
                    notNullColumn="tag_id"
                    autoMapping="false">
            <id column="tag_id" property="id"/>
            <result column="tag_label" property="label"/>
        </collection>
    </resultMap>

    <select id="findAllDetails"
            resultMap="orderDetailResult">
        SELECT o.id AS order_id,
               o.order_number AS order_number,
               l.id AS line_id,
               l.sku AS line_sku,
               l.quantity AS line_quantity,
               t.id AS tag_id,
               t.label AS tag_label
        FROM purchase_order o
        LEFT JOIN order_line l ON l.order_id = o.id
        LEFT JOIN order_tag t ON t.order_id = o.id
        ORDER BY o.id, l.id, t.id
    </select>
</mapper>
```

Tập định danh cần đọc:

| Cấp | Cột định danh | Đối tượng |
| --- | --- | --- |
| Gốc | `order_id` | `OrderDetail` |
| Collection dòng hàng | `line_id` | `OrderLineView` |
| Collection nhãn | `tag_id` | `OrderTagView` |

Các nhãn cột phân biệt giúp MyBatis không nhầm ID của đơn với ID của con. `SELECT *` từ nhiều bảng có cùng cột `id` làm hợp đồng này khó kiểm soát hơn.

## 6. Diễn giải quá trình ghép bốn hàng

Với đơn `101`:

| Hàng SQL | ID đơn | ID dòng | ID nhãn | Hiệu ứng khái niệm |
| --- | --- | --- | --- | --- |
| 1 | 101 | 1001 | 201 | Tạo đơn, thêm dòng 1001, thêm nhãn 201 |
| 2 | 101 | 1001 | 202 | Nhận diện lại đơn và dòng 1001, thêm nhãn 202 |
| 3 | 101 | 1002 | 201 | Thêm dòng 1002, nhận diện lại nhãn 201 |
| 4 | 101 | 1002 | 202 | Nhận diện lại các đối tượng đã có |

Đây là mô hình khái niệm để hiểu kết quả. Cài đặt nội bộ còn xét resultMap và ngữ cảnh cha khi tạo khóa nhận diện.

Kết quả cuối có một đơn `101`, hai dòng và hai nhãn. Danh sách ngoài còn có đơn `102` với hai collection rỗng.

Điểm quan trọng: các hàng SQL khác nhau vẫn có thể đóng góp vào cùng một đồ thị. Chúng không cần giống hệt mọi cột mới được nhận diện lại ở từng cấp.

## 7. Định danh sai có thể làm mất dữ liệu hợp lệ

Giả sử đánh dấu SKU làm ID của dòng:

```xml
<collection property="lines"
            ofType="com.example.order.OrderLineView"
            notNullColumn="line_id">
    <id column="line_sku" property="sku"/>
    <result column="line_id" property="id"/>
    <result column="line_quantity" property="quantity"/>
</collection>
```

Hai dòng `1001` và `1002` đều có `line_sku = BOOK-JAVA`. Nếu SKU được dùng làm định danh duy nhất trong ngữ cảnh này, chúng có thể bị xem như cùng một phần tử dù nghiệp vụ yêu cầu hai dòng độc lập.

`line_id` có mặt như `<result>` không tự làm nó trở thành thành phần định danh khi mapping đã chỉ ra các `<id>` khác.

Hướng sửa là khai báo ID thật của dòng:

```xml
<id column="line_id" property="id"/>
```

Không chọn định danh chỉ vì một giá trị đang khác nhau trong dữ liệu thử hiện tại. Cần xét tính duy nhất và ổn định theo hợp đồng dữ liệu.

Cũng không dùng một biểu thức thay đổi theo từng hàng JOIN, chẳng hạn một số thứ tự hàng không đại diện cho đối tượng, làm ID để gộp. Nếu ID thay đổi ở mỗi tổ hợp, MyBatis không còn nhìn thấy cùng một đối tượng con được lặp lại.

## 8. Nếu không khai báo `<id>` thì sao?

Không khai báo `<id>` không có nghĩa MyBatis chắc chắn bỏ toàn bộ cơ chế nhận diện. Trong những đường nested result mapping phù hợp, nó có thể dùng các mapping còn lại để tạo khóa kết quả.

Điều này dẫn tới hai vấn đề:

1. Khóa nhận diện có thể phụ thuộc nhiều cột hơn cần thiết.
2. Việc thêm, bớt hoặc thay đổi một trường hiển thị có thể ảnh hưởng cách phân biệt kết quả ngoài ý định.

Nếu một con chỉ được mô tả bằng SKU và số lượng, hai dòng khác nhau nhưng có cùng hai giá trị có thể không được phân biệt đúng theo nhu cầu nghiệp vụ. Nếu các cột không ổn định được đưa vào việc nhận diện, cùng một đối tượng có thể bị tách ra thành nhiều đối tượng.

Ngược lại, một mapping không có `<id>` nhưng đã chứa đủ các cột duy nhất có thể vẫn cho ra kết quả mong đợi trong một trường hợp cụ thể. Không nên kết luận “thiếu `<id>` là luôn luôn lặp” hoặc “thêm `<id>` là tự sửa mọi lỗi”.

Hãy khai báo rõ tập định danh nhỏ nhất nhưng đủ phân biệt đối tượng trong ngữ cảnh truy vấn.

## 9. Khóa ghép cần được mô tả đủ

Trong hệ thống đa tenant, ID đơn có thể chỉ duy nhất bên trong tenant:

```text
Tenant 1, order 101
Tenant 2, order 101
```

Nếu query trả cả hai tenant mà resultMap gốc chỉ dùng `order_id`, hai đối tượng khác nhau có thể bị nhận diện như cùng một đối tượng.

Khai báo phù hợp cho mô hình có hai thuộc tính tương ứng:

```xml
<id column="tenant_id" property="tenantId"/>
<id column="order_id" property="id"/>
```

Các phần tử `<id>` cùng nhau tạo thông tin nhận diện, không phải khai báo nhiều phương án thay thế nhau.

Với đối tượng con, MyBatis còn kết hợp ngữ cảnh cha trong việc nhận diện nested result. Ví dụ một số thứ tự dòng chỉ duy nhất trong từng đơn có thể được phân biệt theo đơn cha và số dòng. Dù vậy, mapping phải phản ánh đúng phạm vi duy nhất đó; đừng suy ra rằng mọi ID cục bộ đều đủ cho mọi query.

Nếu cùng kiểu con được đọc ở một truy vấn phẳng xuyên nhiều cha, phạm vi định danh và hợp đồng kết quả có thể khác với lúc nó nằm trong collection của một cha.

## 10. SQL `NULL` và điều kiện hiện diện của con

Đơn `102` không có dòng hoặc nhãn. `LEFT JOIN` tạo một hàng có:

```text
order_id = 102
line_id = NULL
tag_id = NULL
```

Các thuộc tính:

```xml
notNullColumn="line_id"
notNullColumn="tag_id"
```

cho mapping điều kiện đáng tin cậy để không tạo phần tử con không tồn tại.

`<id>` và `notNullColumn` liên quan nhưng không thay thế nhau:

- `<id>` mô tả cách nhận diện một đối tượng kết quả.
- `notNullColumn` hỗ trợ quyết định có dữ liệu con để tạo đối tượng trong hàng join hay không.

Một cột nullable về nghiệp vụ như mô tả hoặc ghi chú không phù hợp để làm dấu hiệu hiện diện nếu đối tượng con có thể tồn tại khi cột đó null.

Không thay ID null bằng `0` chỉ để tránh null. Việc đó có thể tạo ra một định danh giả và làm đối tượng con xuất hiện ngoài ý định.

## 11. `<id>` không phải `DISTINCT` và không giảm số hàng SQL

Với hai dòng và hai nhãn, bốn tổ hợp SQL đều khác nhau theo cặp `(line_id, tag_id)`. Thêm `DISTINCT` cho toàn projection không nhất thiết giảm còn hai hàng.

MyBatis vẫn phải đọc các hàng cần thiết rồi xây đồ thị. Các `<id>` không viết lại câu SQL để chỉ lấy mỗi cha một lần.

Do đó:

- Dữ liệu cha có thể vẫn lặp trên đường truyền.
- JOIN nhiều collection vẫn có thể tạo số hàng rất lớn.
- Chi phí cơ sở dữ liệu và băng thông không biến mất nhờ collection Java đã được gộp đẹp.

Nếu SQL đã tính một tổng trên tập hàng bị nhân, việc gộp đối tượng về sau cũng không tự sửa tổng ấy. Tính đúng đắn của phép tổng hợp phải được xử lý trong thiết kế SQL.

Khi chỉ cần tổng số dòng, một projection tổng hợp phù hợp có thể tốt hơn việc nạp cả đồ thị. Khi nhiều collection lớn, cân nhắc tách query hoặc lấy con theo lô thay vì một JOIN khổng lồ.

## 12. Không áp dụng suy luận gộp cho mọi truy vấn phẳng

Một điểm dễ nhầm: thêm `<id>` vào resultMap phẳng không tự biến mọi `selectList` thành một phép loại hàng trùng.

Ví dụ mapping không có quan hệ lồng nhau:

```xml
<resultMap id="flatLineResult"
           type="com.example.order.OrderLineView"
           autoMapping="false">
    <id column="line_id" property="id"/>
    <result column="line_sku" property="sku"/>
    <result column="line_quantity" property="quantity"/>
</resultMap>

<select id="findFlatLines"
        resultMap="flatLineResult">
    SELECT l.id AS line_id,
           l.sku AS line_sku,
           l.quantity AS line_quantity
    FROM order_line l
    JOIN order_tag t ON t.order_id = l.order_id
    WHERE l.order_id = #{orderId}
    ORDER BY l.id, t.id
</select>
```

Nếu thêm phương thức:

```java
List<OrderLineView> findFlatLines(@Param("orderId") Long orderId);
```

thì với đơn `101`, SQL vẫn có bốn hàng do hai nhãn. Một ánh xạ phẳng thông thường không được xem như chế độ tự loại các hàng có cùng ID chỉ vì có `<id>`.

Nếu mục tiêu truy vấn là lấy mỗi dòng hàng một lần, hãy sửa SQL theo mục tiêu đó, chẳng hạn không JOIN bảng nhãn nếu không cần, hoặc dùng một điều kiện tồn tại phù hợp khi chỉ cần kiểm tra có nhãn.

Vai trò nhận diện khi ghép kết quả lồng nhau không phải lời hứa rằng MyBatis sẽ tự loại trùng cho mọi hình dạng trả về.

## 13. Không nhầm với `equals`, Set hoặc identity map toàn ứng dụng

MyBatis không cần JavaBean trong ví dụ phải override `equals`/`hashCode` để nhận ra dòng `1001` lặp trong nested result mapping.

Nếu đổi collection sang Set, Set vẫn có quy tắc riêng về cách coi hai phần tử bằng nhau. Đó là tầng khác với khóa kết quả nội bộ của MyBatis.

Không dùng Set để che một `<id>` sai. Một Set cũng có thể không bỏ trùng theo ID nếu POJO vẫn dùng định nghĩa mặc định của `Object`, hoặc có thể gộp quá rộng nếu `equals` được viết theo một trường không duy nhất.

Cũng không nên suy ra rằng mọi lần đọc cùng một ID ở bất kỳ query hay phiên nào đều trả đúng cùng một tham chiếu Java. Việc nhận diện đối tượng khi xây một đồ thị kết quả không phải cam kết identity map toàn ứng dụng.

Trong quan hệ có nhiều vai trò hoặc nhiều cha, hãy kiểm tra nội dung và mối liên hệ theo hợp đồng. Chỉ kiểm tra `assertSame` khi danh tính tham chiếu thực sự là điều bạn đã thiết kế và cần bảo đảm.

## 14. Các trường không phải ID phải nhất quán trên các hàng lặp

Giả sử cùng `order_id = 101` nhưng các hàng JOIN lại trả hai giá trị `order_number` khác nhau do projection hoặc điều kiện join sai.

Định danh không biến MyBatis thành một bộ đối chiếu và hòa giải dữ liệu mâu thuẫn. Không nên dựa vào một giả định về hàng nào sẽ thắng để làm đúng nghiệp vụ.

Với cùng một đối tượng, các cột mô tả trực tiếp của nó cần nhất quán trên những hàng lặp. Nếu bạn thực sự muốn nhiều phiên bản của một đối tượng, cần mô tả định danh phiên bản hoặc projection khác rõ ràng.

Tương tự, một `TypeHandler` chuyển ID theo cách làm mất thông tin có thể ảnh hưởng việc phân biệt kết quả. Kiểu ID và quy tắc chuyển đổi phải giữ được miền giá trị mà schema sử dụng.

## 15. Thứ tự, phân trang và `resultOrdered`

Query mẫu có:

```sql
ORDER BY o.id, l.id, t.id
```

để các hàng của cùng đơn nằm liền nhau và phần tử được đọc theo một thứ tự có chủ đích.

Thuộc tính statement `resultOrdered` liên quan tới giả định các nhóm kết quả lồng nhau đã được sắp phù hợp. Nếu bật, SQL phải bảo đảm rằng sau khi chuyển sang cha khác sẽ không gặp lại hàng của cha cũ.

Không bật `resultOrdered="true"` khi các hàng của nhiều cha có thể xen kẽ. Tối ưu sai giả định có thể làm kết quả không còn được ghép như mong đợi.

Phân trang cũng cần xét đơn vị:

```text
LIMIT theo hàng JOIN
không đồng nghĩa
LIMIT theo số OrderDetail
```

Một đơn nhiều con có thể chiếm nhiều hàng của trang hoặc bị cắt dở collection. Nếu yêu cầu là trang đơn hàng, hãy chọn tập đơn trước rồi nạp các quan hệ theo một thiết kế phù hợp.

## 16. Kiểm thử đúng định danh và số phần tử

Với fixture nền, phần xác nhận JUnit có thể là:

```java
List<OrderDetail> orders = mapper.findAllDetails();

assertEquals(2, orders.size());

OrderDetail first = orders.get(0);
assertEquals(Long.valueOf(101L), first.getId());
assertEquals("ORD-101", first.getOrderNumber());
assertEquals(2, first.getLines().size());
assertEquals(Long.valueOf(1001L), first.getLines().get(0).getId());
assertEquals(Long.valueOf(1002L), first.getLines().get(1).getId());
assertEquals("BOOK-JAVA", first.getLines().get(0).getSku());
assertEquals("BOOK-JAVA", first.getLines().get(1).getSku());

assertEquals(2, first.getTags().size());
assertEquals(Long.valueOf(201L), first.getTags().get(0).getId());
assertEquals(Long.valueOf(202L), first.getTags().get(1).getId());

OrderDetail second = orders.get(1);
assertEquals(Long.valueOf(102L), second.getId());
assertTrue(second.getLines().isEmpty());
assertTrue(second.getTags().isEmpty());
```

Đoạn này cần Mapper thật, fixture, JUnit và vòng đời `SqlSession` hoặc ngữ cảnh Spring. Các xác nhận theo vị trí dựa trên `ORDER BY` của SQL mẫu.

Ca hai dòng cùng SKU rất quan trọng. Nó làm lộ việc chọn SKU làm định danh, trong khi fixture mọi SKU khác nhau có thể vẫn chạy qua.

Các ca nên bổ sung khi mô hình có nhu cầu tương ứng:

- ID trùng giữa hai tenant nhưng cặp khóa khác nhau.
- Số dòng cục bộ trùng giữa hai cha khác nhau.
- Hai đối tượng khác ID có toàn bộ trường hiển thị giống nhau.
- Cha không có con.
- Nhiều quan hệ con làm hàng bị nhân.
- Mapping phẳng cần giữ hoặc chủ động loại những hàng trùng theo hợp đồng SQL.
- Thứ tự nhóm khi dùng `resultOrdered`.

Mock Mapper không chứng minh MyBatis đã gộp các hàng thật. Kiểm thử tích hợp mới đi qua SQL, JDBC và thuật toán xây đồ thị từ resultMap.

## 17. Các lỗi thường gặp

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Cha xuất hiện nhiều lần trong đồ thị JOIN | ID cha, alias, mapping lồng nhau và giả định thứ tự |
| Hai con hợp lệ bị mất một | ID con dùng trường không duy nhất hoặc thiếu thành phần khóa |
| Con lặp ngoài ý định | Định danh con có ổn định, đúng nguồn và đúng ngữ cảnh không? |
| Thêm một trường hiển thị làm đổi số đối tượng | Mapping đang phụ thuộc khóa suy ra thay vì ID rõ ràng |
| Hai tenant bị gộp vào một đối tượng | Khóa ghép chưa được khai báo đủ |
| Cha không có con nhưng xuất hiện con giả | `notNullColumn`, ID null và giá trị thay thế trong SQL |
| `<id>` có mặt nhưng query phẳng vẫn trả hàng lặp | Đang nhầm nested result mapping với SQL DISTINCT |
| Đồ thị nhỏ nhưng query vẫn chậm | Số hàng JOIN, kích thước projection, chỉ mục và kế hoạch thực thi |

Khi chẩn đoán, hãy ghi ra ID của cha và từng cấp con trên một vài hàng SQL đại diện. Đối chiếu những giá trị đó với phần tử bạn muốn có trong đồ thị, thay vì sửa `equals`, cache hoặc loại collection trước khi hiểu định danh đang dùng.

## 18. Bài thực hành

1. Tạo schema và fixture hai dòng hàng, hai nhãn như ví dụ.
2. Quan sát bốn tổ hợp hàng của đơn `101` trong SQL.
3. Dùng resultMap có `<id>` ở ba cấp, xác nhận một đơn có hai dòng và hai nhãn.
4. Trong một bản thử, đổi ID dòng thành SKU rồi giải thích vì sao có thể mất phần tử hợp lệ.
5. Tạo một ví dụ khóa ghép có ID trùng giữa hai tenant, khai báo đủ các thành phần.
6. So sánh với một truy vấn phẳng có `<id>` để thấy nó không tự thay `DISTINCT`.
7. Ghi lại số hàng SQL và số đối tượng cuối cùng, phân biệt tính đúng của đồ thị với chi phí đọc.

Bạn hoàn thành bài khi giải thích được MyBatis đang nhận diện đối tượng nào ở từng cấp, dựa trên những giá trị nào, và vì sao số hàng JOIN không bằng số phần tử của mỗi collection.

## 19. Các điểm cần ghi nhớ

- `<id>` cung cấp thông tin định danh quan trọng khi ghép kết quả lồng nhau.
- Cần định danh đúng ở cha và từng cấp con; trường hiển thị trùng không phải lỗi dữ liệu nếu các đối tượng có ID khác nhau.
- Khóa ghép phải phản ánh đủ phạm vi duy nhất của đối tượng.
- Không có `<id>` không đồng nghĩa MyBatis luôn bỏ gộp; nó có thể dùng các mapping khác với những hệ quả cần kiểm soát.
- `<id>` không phải SQL `DISTINCT`, không giảm số hàng JOIN và không bảo đảm loại trùng trong mọi truy vấn phẳng.
- Định danh kết quả khác `equals`/`hashCode`, Set, khóa sinh và cache truy vấn.
- Kiểm thử cần có dữ liệu cùng giá trị hiển thị nhưng khác ID để phát hiện việc gộp quá mức.