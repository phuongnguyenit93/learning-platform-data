# So sánh nested select với nested result

Một đơn hàng có nhiều dòng hàng. Ứng dụng cần nhận một `OrderView` chứa `List<OrderItemView>`, nhưng cơ sở dữ liệu lưu chúng trong hai bảng. Với MyBatis, có thể đọc đơn trước rồi gọi truy vấn phụ lấy các dòng hàng, hoặc join dữ liệu rồi dùng resultMap để dựng lại cấu trúc đối tượng.

Trong chương **Quan hệ dữ liệu** của MYBATIS, hai cách này được gọi là **nested select** và **nested result**. Cả hai hỗ trợ ánh xạ quan hệ, nhưng có chi phí truy vấn, lượng dữ liệu truyền và cách phân trang khác nhau. Ứng dụng vẫn chủ động viết SQL, lựa chọn cấu hình Mapper và ranh giới SqlSession phù hợp với nhu cầu đọc dữ liệu.

Bài học triển khai cùng một quan hệ đơn hàng–dòng hàng bằng cả hai cách. Ví dụ SQL dùng PostgreSQL; phần phân trang sử dụng cú pháp `LIMIT` và `OFFSET` của môi trường này.

## 1. Hai cách dựng cùng một cấu trúc Java

### Nested select

```text
SELECT các đơn hàng
    → với từng đơn, lấy order_id
    → chạy SELECT các dòng của đơn đó
    → gán danh sách vào order.items
```

`association` hoặc `collection` tham chiếu một statement khác bằng thuộc tính `select`.

### Nested result

```text
SELECT đơn hàng LEFT JOIN dòng hàng
    → nhận các hàng phẳng có thông tin cha lặp lại
    → nhận diện cha và con theo mapping định danh
    → gộp các dòng hàng vào order.items
```

`association` hoặc `collection` mô tả cách đọc các cột trong cùng bộ kết quả, thường qua một `resultMap` con.

“Nested” ở đây mô tả cấu trúc mapping. Nested select không có nghĩa là bắt buộc viết một subquery lồng trong văn bản SQL; nested result cũng không có nghĩa cơ sở dữ liệu đã trả một đối tượng Java hoặc JSON lồng nhau.

## 2. Schema và dữ liệu thực hành

```sql
CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);

CREATE TABLE order_item (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id)
);

CREATE INDEX idx_order_item_order_id ON order_item(order_id);

INSERT INTO purchase_order (order_id, order_code)
VALUES
    (1001, 'ORD-1001'),
    (1002, 'ORD-1002'),
    (1003, 'ORD-1003');

INSERT INTO order_item (item_id, order_id, sku, quantity)
VALUES
    (5001, 1001, 'SKU-A', 1),
    (5002, 1001, 'SKU-A', 2),
    (5003, 1002, 'SKU-B', 1);
```

Có hai dòng khác nhau cùng mang SKU `SKU-A`. Vì vậy `sku` không phải định danh của dòng hàng; `item_id` mới phân biệt hai phần tử.

Kết quả Java mong muốn:

```text
Order 1001 → items [5001, 5002]
Order 1002 → items [5003]
Order 1003 → items []
```

## 3. Lớp Java dùng chung cho hai phương án

### OrderItemView

```java
package example.orders;

public class OrderItemView {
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

### OrderView

```java
package example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String code;
    private List<OrderItemView> items = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public List<OrderItemView> getItems() {
        return items;
    }

    public void setItems(List<OrderItemView> items) {
        this.items = items;
    }
}
```

### Interface mapper

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderView> findAllWithNestedSelect();

    List<OrderView> findAllWithNestedResult();

    List<OrderItemView> findItemsByOrderId(
        @Param("orderId") Long orderId
    );
}
```

Hai phương thức đọc đơn cùng trả `List<OrderView>`. Sự khác nhau nằm trong SQL và resultMap, không bắt buộc tầng gọi phải nhận hai mô hình dữ liệu khác nhau.

## 4. Phương án A: nested select với collection select

Các phần tử XML sau đặt trong namespace:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- Các resultMap và statement của hai phương án đặt ở đây. -->
</mapper>
```

Mapping dòng hàng:

```xml
<resultMap id="orderItemMap"
           type="example.orders.OrderItemView"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="sku" column="sku"/>
    <result property="quantity" column="quantity"/>
</resultMap>
```

Statement lấy dòng hàng theo một đơn:

```xml
<select id="findItemsByOrderId" resultMap="orderItemMap">
    SELECT item_id AS id, sku, quantity
    FROM order_item
    WHERE order_id = #{orderId}
    ORDER BY item_id
</select>
```

Mapping đơn hàng:

```xml
<resultMap id="orderSelectMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="eager"/>
</resultMap>

<select id="findAllWithNestedSelect" resultMap="orderSelectMap">
    SELECT order_id, order_code
    FROM purchase_order
    ORDER BY order_id
</select>
```

Ý nghĩa của khai báo collection:

| Thuộc tính | Vai trò |
|---|---|
| `property="items"` | Danh sách đích trên đối tượng đơn hàng |
| `select="findItemsByOrderId"` | Statement phụ lấy dữ liệu con |
| `column="{orderId=order_id}"` | Lấy cột `order_id` của hàng cha, đưa vào tham số có tên `orderId` cho statement phụ |
| `fetchType="eager"` | Tải quan hệ ngay trong luồng đọc, không chờ lần truy cập getter sau đó |

Cú pháp gán tên trong `column` làm rõ quan hệ tham số. Với một scalar đơn, còn có thể dùng dạng `column="order_id"` cùng statement đích được thiết kế nhận giá trị đơn tương ứng; không nên đổi qua lại mà bỏ qua hợp đồng tham số.

Nested select thực thi mapped statement phụ trong ngữ cảnh MyBatis. Không cần ứng dụng tự viết vòng lặp gọi `findItemsByOrderId` để collection này hoạt động.

### Số truy vấn của ví dụ

Với dữ liệu chưa được cache, ba đơn khác ID và eager loading:

```text
1. SELECT các đơn hàng
2. SELECT dòng hàng cho order 1001
3. SELECT dòng hàng cho order 1002
4. SELECT dòng hàng cho order 1003
```

Đơn `1003` không có dòng hàng nhưng truy vấn phụ vẫn có thể cần chạy để biết danh sách rỗng. Với `N` đơn theo giả định này, tổng số là `1 + N`.

## 5. Phương án B: nested result từ một LEFT JOIN

Dùng lại `orderItemMap`, nhưng cung cấp prefix cho các cột phía dòng hàng:

```xml
<resultMap id="orderJoinMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <collection property="items"
                resultMap="orderItemMap"
                columnPrefix="item_"
                notNullColumn="id"/>
</resultMap>

<select id="findAllWithNestedResult" resultMap="orderJoinMap">
    SELECT
        o.order_id AS order_id,
        o.order_code AS order_code,
        i.item_id AS item_id,
        i.sku AS item_sku,
        i.quantity AS item_quantity
    FROM purchase_order o
    LEFT JOIN order_item i ON i.order_id = o.order_id
    ORDER BY o.order_id, i.item_id
</select>
```

`columnPrefix="item_"` làm các tên trong mapping con tương ứng:

```text
id       → item_id
sku      → item_sku
quantity → item_quantity
```

`notNullColumn="id"` được xét với prefix, nên kiểm tra `item_id`. Khi đơn không có dòng hàng, không tạo một phần tử giả từ hàng join phía con toàn NULL.

### Bộ kết quả phẳng trước khi MyBatis gộp

```text
order_id | order_code | item_id | item_sku | item_quantity
---------+------------+---------+----------+--------------
1001     | ORD-1001   | 5001    | SKU-A    | 1
1001     | ORD-1001   | 5002    | SKU-A    | 2
1002     | ORD-1002   | 5003    | SKU-B    | 1
1003     | ORD-1003   | NULL    | NULL     | NULL
```

MyBatis nhận diện đối tượng cha qua mapping `order_id`, đối tượng con qua `item_id`, rồi dựng ba đơn với các collection tương ứng.

Hai dòng cùng SKU vẫn là hai phần tử vì chúng có `item_id` khác nhau. Dùng SKU làm `<id>` trong ví dụ này sẽ mô tả sai định danh của phần tử.

### Một truy vấn, nhiều hàng vật lý

Phương án này thực hiện một câu join, nhưng trả bốn hàng vật lý trong dữ liệu mẫu. Một đối tượng `OrderView` không luôn tương ứng một hàng JDBC khi có collection từ join.

`<id>` ở cha và con giúp MyBatis nhận diện các đối tượng khi dữ liệu lặp. Nó không làm cơ sở dữ liệu ngừng truyền các cột cha lặp lại trên đường mạng.

## 6. Đối chiếu trực tiếp hai cơ chế

| Khía cạnh | Nested select | Nested result |
|---|---|---|
| Cách lấy dữ liệu con | Statement phụ qua thuộc tính `select` | Các cột trong cùng bộ kết quả |
| Hình dạng SQL | Truy vấn cha và các truy vấn quan hệ | Thường là truy vấn join |
| Số truy vấn trong ví dụ eager, cache chưa có dữ liệu | `1 + N` với `N` đơn khác nhau | Một truy vấn |
| Dữ liệu cha truyền lặp | Thường chỉ đọc cha ở truy vấn chính | Lặp trên các hàng join có nhiều con |
| Lazy loading quan hệ | Có thể cấu hình cho truy vấn phụ | Dữ liệu đã nằm trong bộ kết quả, không trì hoãn được chi phí SQL đó |
| Phân trang cha | Có thể áp dụng trực tiếp trên truy vấn cha | Cần tránh giới hạn các hàng join trước khi có đủ con |
| Tái sử dụng truy vấn lấy con | Statement phụ có thể được dùng riêng | ResultMap con có thể được dùng lại trong những projection phù hợp |
| Điều kiện định danh | Tham số quan hệ và mapping từng truy vấn cần đúng | Mapping `<id>`, alias, prefix và quan hệ cần đúng |

Không chọn chỉ bằng tiêu chí “một truy vấn luôn nhanh hơn nhiều truy vấn”. Cần xem lượng dữ liệu, độ trễ mạng, số lượng cha–con, chỉ mục và mục đích sử dụng của màn hình hoặc tác vụ.

## 7. N+1, lazy loading và cache

### 7.1. Lazy loading trì hoãn việc lấy quan hệ

Có thể thay collection nested select thành:

```xml
<collection property="items"
            ofType="example.orders.OrderItemView"
            column="{orderId=order_id}"
            select="findItemsByOrderId"
            fetchType="lazy"/>
```

Nếu không truy cập `items`, ứng dụng có thể chưa cần chạy truy vấn phụ cho quan hệ đó. Nhưng khi duyệt toàn bộ danh sách và gọi `getItems()` cho từng đơn, chi phí truy vấn có thể lại trở thành N+1.

Các thiết lập như `lazyLoadingEnabled`, `aggressiveLazyLoading` và những phương thức kích hoạt tải lười cần được hiểu trong cấu hình hiện tại. `fetchType` trên quan hệ cho phép thể hiện lựa chọn tại chỗ.

Việc ghi log đối tượng, gọi một số phương thức hoặc serialize dữ liệu có thể làm quan hệ được truy cập ngoài dự tính. Không xem getter của một đối tượng lazy là một thao tác chắc chắn không có I/O.

### 7.2. Vòng đời giao dịch cần được giữ rõ

Không dựa vào giả định rằng truy cập quan hệ sau khi kết thúc tầng dịch vụ vẫn giữ cùng connection hoặc cùng ảnh chụp dữ liệu của giao dịch ban đầu.

MyBatis có cơ chế tải quan hệ phụ thuộc môi trường và cấu hình; việc tải sau đó không phải bảo đảm tiếp tục ngữ cảnh đọc trước đó. Nếu một API cần đầy đủ items, nên chuẩn bị dữ liệu cần dùng trong ranh giới dịch vụ/giao dịch được kiểm soát.

### 7.3. Cache không tự biến nested select thành truy vấn theo lô

Cache có thể tránh một số lần đọc lặp cùng statement và tham số. Với quan hệ nhiều–một, nhiều bản ghi có thể tham chiếu cùng một khách hàng, nên việc dùng lại khóa có thể tạo lợi ích.

Trong ví dụ đơn–dòng hàng, các `orderId` khác nhau là các tham số khác nhau. Không nên kỳ vọng cache của một đơn tránh truy vấn dòng hàng cho mọi đơn còn lại.

MyBatis không tự gom tất cả nested select thành một câu `WHERE order_id IN (...)` chỉ vì chúng dùng cùng statement phụ. Muốn có cách tải theo lô đó, cần thiết kế truy vấn và bước ghép dữ liệu riêng.

Khi đo chi phí, cần quan sát cả luồng dữ liệu chưa có trong cache và mẫu truy cập thực tế. Một lần chạy có cache sẵn có thể che số lượng truy vấn ở lần đọc đầu.

## 8. Nested result tránh N+1 nhưng có thể tăng dữ liệu truyền

Giả sử đơn thứ `i` có `k_i` dòng hàng. Với một `LEFT JOIN` đơn–dòng hàng, số hàng trả về thường tương ứng:

```text
tổng max(1, k_i)
```

Đơn không có con vẫn có một hàng do left join. Những cột lớn của đơn bị lặp theo số dòng hàng tương ứng.

Nếu tiếp tục join hai collection độc lập, chẳng hạn dòng hàng và lịch sử xử lý, số hàng của một đơn có thể tăng theo tích số phần tử của hai phía. MyBatis có thể gộp các đối tượng theo mapping định danh phù hợp, nhưng chi phí join, truyền dữ liệu và xử lý các hàng lặp vẫn tồn tại.

Vì vậy, với nhiều collection lớn, một phương án khác có thể là:

1. Đọc tập cha cần thiết.
2. Đọc một tập con theo danh sách khóa cha.
3. Nhóm và gán con cho cha bằng quy tắc rõ ràng.

Đó là một thiết kế truy vấn theo lô riêng, không đồng nhất với nested select tự động cho từng hàng.

## 9. Phân trang: đơn vị cần giới hạn là cha hay hàng join?

### 9.1. Nested select dễ giữ trang cha

Nếu truy vấn chính lấy 20 đơn bằng điều kiện và thứ tự ổn định, nested select có thể lấy đầy đủ dòng hàng cho từng đơn trong trang đó.

Đơn vị phân trang là bản ghi cha. Chi phí còn lại có thể là một truy vấn cha cộng nhiều truy vấn con, nên vẫn cần kiểm soát kích thước trang và cách tải quan hệ.

### 9.2. LIMIT trên join có thể cắt collection

Câu SQL sau giới hạn hàng join:

```sql
SELECT ...
FROM purchase_order o
LEFT JOIN order_item i ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id
LIMIT 1;
```

Với đơn `1001` có hai dòng, kết quả chỉ có thể chứa một hàng của đơn đó. Sau mapping, đối tượng có thể thiếu một phần collection.

Ngay cả `LIMIT 2` trong dữ liệu mẫu cũng có thể chỉ trả một đơn thay vì hai đơn, vì hai hàng đầu đều thuộc đơn `1001`.

### 9.3. Lấy trang cha trước rồi mới join

Một phương án PostgreSQL là CTE:

```xml
<select id="findPageWithNestedResult" resultMap="orderJoinMap">
    WITH order_page AS (
        SELECT order_id, order_code
        FROM purchase_order
        ORDER BY order_id
        LIMIT #{limit} OFFSET #{offset}
    )
    SELECT
        p.order_id AS order_id,
        p.order_code AS order_code,
        i.item_id AS item_id,
        i.sku AS item_sku,
        i.quantity AS item_quantity
    FROM order_page p
    LEFT JOIN order_item i ON i.order_id = p.order_id
    ORDER BY p.order_id, i.item_id
</select>
```

Nếu sử dụng, thêm phương thức tương ứng:

```java
List<OrderView> findPageWithNestedResult(
    @Param("limit") int limit,
    @Param("offset") int offset
);
```

Truy vấn giới hạn đơn trước, sau đó mới mở rộng mỗi đơn thành đủ các hàng con. Tầng dịch vụ cần kiểm soát giá trị phân trang hợp lệ.

Khi dùng plugin phân trang, vẫn cần xác định plugin đang giới hạn SQL ở lớp nào và truy vấn đếm đang đếm đơn hay đếm hàng join. ResultMap không tự sửa được một phép phân trang sai đơn vị.

## 10. Tính nhất quán dữ liệu giữa nhiều câu đọc

Nested select thực hiện nhiều statement, nên có khoảng thời gian giữa lúc đọc cha và lúc đọc các tập con. Nếu dữ liệu thay đổi đồng thời, kết quả cuối cùng có thể chịu ảnh hưởng của mức cô lập giao dịch.

Cùng một transaction không luôn có nghĩa mọi statement đều đọc cùng một snapshot. Ví dụ ở những môi trường dùng mức cô lập theo snapshot từng statement, các câu đọc sau có thể quan sát dữ liệu mới hơn câu trước.

Nested result đọc quan hệ qua cùng một câu SQL, giúp tránh khoảng cách giữa các statement trong luồng đó. Tuy nhiên, vẫn phải hiểu mức cô lập và ngữ nghĩa đọc của hệ quản trị; một câu join không thay thế mọi yêu cầu nhất quán nghiệp vụ.

Nếu cần một cấu trúc phản ánh cùng một trạng thái nghiệp vụ, hãy thiết kế cả truy vấn lẫn ranh giới giao dịch, thay vì chỉ chọn một thuộc tính XML.

## 11. Thứ tự hàng và xử lý kết quả lớn

Ví dụ join có:

```sql
ORDER BY o.order_id, i.item_id
```

để thứ tự cha và con có thể dự đoán. Không dựa vào thứ tự vật lý của bảng để bảo đảm thứ tự collection.

MyBatis có tùy chọn `resultOrdered` cho một số luồng nested result. Chỉ dùng khi SQL bảo đảm các hàng của cùng đối tượng cha xuất hiện liên tục theo hợp đồng đó. Đặt tùy chọn như một cách tối ưu mà không bảo đảm thứ tự có thể làm việc dựng kết quả sai.

Với tập lớn, trả `List` vẫn phải giữ cấu trúc cuối cùng trong bộ nhớ. Đọc từng hàng, cursor hoặc result handler còn cần xét việc một đối tượng cha có thể chưa đủ con cho đến khi đọc hết nhóm hàng tương ứng.

Không suy ra rằng nested result một câu SQL tự động giải quyết giới hạn bộ nhớ hoặc thích hợp để đọc toàn bộ hệ thống trong một lần.

## 12. Gọi hai phương án và đối chiếu cấu trúc

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và các statement của ví dụ được đăng ký:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    java.util.List<OrderView> selected = mapper.findAllWithNestedSelect();
    java.util.List<OrderView> joined = mapper.findAllWithNestedResult();

    for (OrderView order : selected) {
        System.out.println(
            "select: " + order.getId() + " → " + order.getItems().size()
        );
    }

    for (OrderView order : joined) {
        System.out.println(
            "join: " + order.getId() + " → " + order.getItems().size()
        );
    }
}
```

Với cấu hình eager và dữ liệu mẫu, cả hai cần cho cùng các cặp:

```text
1001 → 2
1002 → 1
1003 → 0
```

Khi so sánh, cần kiểm tra cả ID dòng hàng, SKU, số lượng và trường hợp collection rỗng. Chỉ so số đơn hoặc việc không ném ngoại lệ chưa đủ phát hiện một mapping làm mất phần tử.

Để đo số truy vấn, hãy quan sát SQL thực tế và giữ rõ trạng thái cache, cách truy cập lazy cùng phạm vi session. Không chỉ đếm số phương thức mapper xuất hiện trong mã gọi.

## 13. Chọn phương án theo mẫu truy cập

| Tình huống | Điều cần ưu tiên khi lựa chọn |
|---|---|
| Đọc một cha, ít quan hệ nhỏ | Cả hai có thể phù hợp; xem độ rõ SQL và số lượt đi tới cơ sở dữ liệu |
| Danh sách cha cần đầy đủ con ngay | Tránh N+1, đồng thời xét kích thước kết quả join |
| Quan hệ ít được truy cập | Nested select có tải lười có thể trì hoãn phần dữ liệu chưa cần |
| Nhiều collection lớn | Xem nguy cơ nhân số hàng khi join, cân nhắc tải theo lô riêng |
| Cần phân trang cha | Giữ trang ở mức cha; với join cần cấu trúc SQL phù hợp |
| Cần giảm số round trip trên mạng | Đo nested result hoặc cách tải theo lô, không chỉ nhìn số dòng XML |
| Cần nhất quán qua toàn bộ cấu trúc | Kết hợp chiến lược truy vấn với ranh giới và mức cô lập giao dịch |

Nested select và nested result là hai công cụ. Có thể dùng chúng cho các quan hệ khác nhau trong cùng một ứng dụng, nhưng mỗi mapper cần có hợp đồng hiệu năng và hình dạng kết quả có thể giải thích được.

## 14. Bài tập thực hành

Với schema và mapper của bài:

1. Đọc cùng dữ liệu bằng hai phương án và đối chiếu toàn bộ tập ID của cha, con.
2. Quan sát SQL của nested select eager trong một session chưa có dữ liệu cache; giải thích công thức `1 + N` của ví dụ.
3. Đổi một quan hệ nested select sang lazy, rồi so sánh luồng không truy cập items với luồng duyệt items của mọi đơn.
4. Phân tích vì sao hai dòng `SKU-A` phải được phân biệt bằng `item_id` trong nested result.
5. Áp dụng giới hạn một hàng trên join trong một lượt thực hành riêng; xác định collection nào bị cắt.
6. Dùng phương án lấy trang cha trước rồi join và đối chiếu số cha cùng độ đầy đủ của con.
7. Thiết kế cách tải theo lô hai truy vấn cho một trang đơn, chỉ rõ nơi nhóm dòng hàng theo `orderId`.

Lựa chọn cần dựa trên cấu trúc đối tượng mong muốn, số câu SQL thực sự chạy, lượng hàng truyền và đơn vị phân trang. Mapper, resultMap, SqlSession và giao dịch phải cùng giữ được hợp đồng đó khi số lượng dữ liệu và cách truy cập thay đổi.