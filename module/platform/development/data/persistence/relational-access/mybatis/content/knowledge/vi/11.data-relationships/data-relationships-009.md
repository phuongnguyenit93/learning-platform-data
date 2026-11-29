# Nhận diện truy vấn N+1 do nested select

Một phương thức mapper đọc danh sách đơn hàng chỉ được gọi một lần, nhưng cơ sở dữ liệu lại nhận hàng chục câu truy vấn. Nguyên nhân có thể nằm trong resultMap: mỗi đơn hàng kéo theo một nested select để lấy các dòng hàng của riêng đơn đó.

Trong chương **Quan hệ dữ liệu** của MYBATIS, nhận diện N+1 cần nhìn xuyên qua lời gọi mapper đến những câu SQL thực sự chạy. MyBatis giúp ứng dụng Java chủ động viết SQL và ánh xạ kết quả về đối tượng, nhưng một khai báo `collection select="..."` cũng là một quyết định về số lần truy cập dữ liệu.

Bài học xây dựng một ví dụ đơn hàng–dòng hàng, quan sát dấu vết eager và lazy, sau đó xác định những yếu tố có thể che hoặc làm tăng số truy vấn. Ví dụ SQL dùng PostgreSQL; các đoạn XML sử dụng executor thông thường `SIMPLE` để dễ đối chiếu log.

## 1. N+1 nghĩa là gì?

Mẫu cơ bản là:

```text
1 truy vấn đọc N bản ghi cha
    + 1 truy vấn lấy con cho cha thứ nhất
    + 1 truy vấn lấy con cho cha thứ hai
    ...
    + 1 truy vấn lấy con cho cha thứ N
```

Với một quan hệ cần được tải cho mọi cha và không được đáp ứng từ cache:

```text
Q = 1 + N
```

Trong đó:

- `N` là số cha thực sự được trả về và có quan hệ cần tải, không phải số dòng con.
- `Q` là số câu truy vấn của luồng đọc đang xét.
- Các truy vấn khác như đếm tổng để phân trang chưa được tính trong công thức này.

Nếu trang có 50 đơn, mỗi đơn cần một truy vấn riêng lấy dòng hàng, luồng có thể thực hiện 51 câu SQL. Một đơn không có dòng hàng vẫn có thể cần một câu truy vấn để xác định collection rỗng.

N+1 không yêu cầu số truy vấn phải luôn khớp đúng một công thức trong mọi lần chạy. Cache, số quan hệ, khóa lặp và việc chỉ truy cập một phần dữ liệu có thể làm tổng thay đổi. Dấu hiệu cốt lõi là công việc truy vấn quan hệ lặp lại theo số lượng bản ghi hoặc khóa được xử lý.

## 2. Dấu hiệu không nằm ở số phương thức mapper trong mã gọi

Đoạn mã:

```java
List<OrderView> orders = mapper.findPageEager(20, 0);
```

chỉ có một lời gọi trực tiếp. Nhưng resultMap của `findPageEager` có thể chứa:

```xml
<collection property="items"
            column="{orderId=order_id}"
            select="findItemsByOrderId"
            fetchType="eager"/>
```

Khi đó MyBatis tự thực hiện statement phụ cho các hàng cha. Không cần một vòng lặp Java hiện rõ trong tầng dịch vụ để N+1 xuất hiện.

Ngược lại, một câu SQL có subquery tương quan không tự có nghĩa ứng dụng đã gửi N+1 câu qua JDBC. Cơ sở dữ liệu có thể thực hiện nhiều bước bên trong một kế hoạch của một câu SQL. Đó là vấn đề cần xem ở execution plan, khác với số lần ứng dụng gửi truy vấn quan hệ riêng biệt.

Cần phân biệt:

| Đại lượng | Có chứng minh trực tiếp số SQL vật lý không? |
|---|---|
| Số lời gọi mapper từ tầng dịch vụ | Không, một lời gọi có thể kéo theo nested select |
| Số phương thức có chữ SELECT trong interface | Không, điều quan trọng là số lần thực thi |
| Số hàng trả về | Không, một truy vấn có thể trả nhiều hàng |
| Số lần vào một API MyBatis | Không luôn, cache có thể tránh JDBC |
| Số lần thực thi JDBC được gắn đúng với yêu cầu | Là dữ liệu quan trọng để xác định số truy vấn thực tế |

## 3. Schema có cả cha có con và cha không có con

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
    (5002, 1001, 'SKU-B', 2),
    (5003, 1002, 'SKU-C', 1);
```

Trang có ba đơn:

```text
1001 → dòng 5001, 5002
1002 → dòng 5003
1003 → không có dòng hàng
```

Dù tổng số dòng con là ba, N trong công thức của ví dụ là số đơn được tải, cũng là ba ở trang đầy đủ. Hai con số tình cờ bằng nhau không làm chúng trở thành cùng một đại lượng.

## 4. Mô hình Java

### OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private Long orderId;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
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

Bean cha có collection phù hợp cho cả dữ liệu đã tải và ví dụ lazy phía dưới. Với lazy, không xem trực tiếp giá trị khởi tạo của field như bằng chứng truy vấn quan hệ đã hoàn tất; getter được proxy can thiệp mới là đường truy cập cần quan sát.

## 5. Mapper tạo mẫu N+1 ở chế độ eager

### 5.1. Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderView> findPageEager(
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    List<OrderView> findPageLazy(
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    List<OrderItemView> findItemsByOrderId(
        @Param("orderId") Long orderId
    );
}
```

### 5.2. Các resultMap và truy vấn phụ

```xml
<resultMap id="orderBaseMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>
</resultMap>

<resultMap id="itemMap"
           type="example.orders.OrderItemView"
           autoMapping="false">
    <id property="id" column="item_id"/>
    <result property="orderId" column="order_id"/>
    <result property="sku" column="sku"/>
    <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="orderEagerMap"
           type="example.orders.OrderView"
           extends="orderBaseMap"
           autoMapping="false">
    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="eager"/>
</resultMap>

<select id="findItemsByOrderId" resultMap="itemMap" useCache="false">
    SELECT item_id, order_id, sku, quantity
    FROM order_item
    WHERE order_id = #{orderId}
    ORDER BY item_id
</select>
```

`useCache="false"` ở đây không sử dụng cache cấp hai cho statement. Nó không tắt cache cục bộ của SqlSession. Để quan sát lượt đọc đầu, ví dụ còn cần session chưa có kết quả tương ứng và không có những truy cập trước làm thay đổi trạng thái.

### 5.3. Truy vấn trang cha

```xml
<sql id="orderPageSql">
    SELECT order_id, order_code
    FROM purchase_order
    ORDER BY order_id
    LIMIT #{limit} OFFSET #{offset}
</sql>

<select id="findPageEager" resultMap="orderEagerMap" useCache="false">
    <include refid="orderPageSql"/>
</select>
```

Các phần tử XML của bài đặt trong:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- Các resultMap, SQL fragment và statement đặt ở đây. -->
</mapper>
```

Khi gọi `findPageEager(3, 0)`, SQL chính trả ba đơn. MyBatis dùng từng `order_id` làm tham số gọi `findItemsByOrderId`.

Câu SQL con có chỉ mục hỗ trợ tra theo `order_id`, nhưng vẫn có ba lượt thực thi riêng. Chỉ mục làm mỗi lượt đọc có thể nhanh hơn; nó không thay đổi cấu trúc gọi thành một truy vấn theo lô.

## 6. Nhận diện mẫu trong dấu vết SQL

Với executor `SIMPLE`, lượt đọc chưa có dữ liệu cache và không có truy cập ngoài ý muốn, log có thể có dạng rút gọn:

```text
Preparing: SELECT order_id, order_code
           FROM purchase_order
           ORDER BY order_id LIMIT ? OFFSET ?
Parameters: 3(Integer), 0(Integer)

Preparing: SELECT item_id, order_id, sku, quantity
           FROM order_item WHERE order_id = ? ORDER BY item_id
Parameters: 1001(Long)
Total: 2

Preparing: SELECT item_id, order_id, sku, quantity
           FROM order_item WHERE order_id = ? ORDER BY item_id
Parameters: 1002(Long)
Total: 1

Preparing: SELECT item_id, order_id, sku, quantity
           FROM order_item WHERE order_id = ? ORDER BY item_id
Parameters: 1003(Long)
Total: 0
```

Bốn dấu hiệu cùng xuất hiện:

1. Một truy vấn đầu lấy tập cha.
2. Cùng một mẫu SQL lấy con được thực hiện lặp lại.
3. Tham số thay đổi theo khóa trong tập cha vừa đọc.
4. Số lần gọi mẫu SQL con tăng khi số cha cần quan hệ tăng.

`Total: 0` ở câu cuối không có nghĩa không phát sinh truy vấn. Cơ sở dữ liệu vẫn nhận và xử lý câu SQL để xác định không có dòng hàng.

Nhãn log và thứ tự xuất hiện cụ thể tùy bộ ghi log, executor và cách framework xuất thông tin. Cần đếm việc thực thi, không chỉ tìm một chuỗi văn bản bất kỳ.

Với executor tái sử dụng statement, số lần chuẩn bị statement không nhất thiết bằng số lần thực thi. Khi cần đo chính xác, dữ liệu từ JDBC hoặc một lớp quan sát data source phải phân biệt prepare và execute.

## 7. Thay đổi kích thước trang để xác nhận sự tăng trưởng

Đo nhiều kích thước trang giúp phân biệt một truy vấn phụ cố định với một truy vấn phụ theo từng cha.

Với dữ liệu mẫu, eager loading và mỗi lượt bắt đầu bằng session phù hợp chưa có kết quả cache:

| Số đơn thực sự trả về N | Truy vấn cha | Truy vấn dòng hàng | Tổng Q |
|---|---|---|---|
| 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 2 |
| 2 | 1 | 2 | 3 |
| 3 | 1 | 3 | 4 |

Dòng N bằng 0 có thể quan sát ở một trang không còn dữ liệu. Nó không yêu cầu hệ thống phải cho phép kích thước trang bằng 0.

Nếu ứng dụng còn có một câu `COUNT` lấy tổng số đơn, tổng của API có thể là:

```text
Q = 1 truy vấn COUNT + 1 truy vấn trang + N truy vấn con
```

Cần ghi rõ phạm vi trước khi so sánh. Một số truy vấn cố định khác cho phân quyền hoặc metadata cũng không nên bị nhầm thành quan hệ N+1 của dòng hàng.

Đừng chỉ thử với một đơn. Hai truy vấn cho một trang một đơn trông có thể hoàn toàn hợp lý và chưa thể hiện rõ tác động khi trang tăng lên 20 hoặc 50 đơn.

## 8. Lazy loading có thể chuyển N+1 sang thời điểm khác

Thêm mapping và statement sau vào cùng mapper:

```xml
<resultMap id="orderLazyMap"
           type="example.orders.OrderView"
           extends="orderBaseMap"
           autoMapping="false">
    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="lazy"/>
</resultMap>

<select id="findPageLazy" resultMap="orderLazyMap" useCache="false">
    <include refid="orderPageSql"/>
</select>
```

Có thể dùng cấu hình:

```xml
<settings>
    <setting name="lazyLoadingEnabled" value="true"/>
    <setting name="aggressiveLazyLoading" value="false"/>
</settings>
```

`fetchType="lazy"` thể hiện lựa chọn riêng của quan hệ và có thể ghi đè mặc định toàn cục. Khả năng proxy của các bean cũng phải phù hợp với cơ chế tải lười.

Nếu mới đọc danh sách rồi chỉ dùng `id`, `code`, số SQL con có thể vẫn bằng 0. Nhưng đoạn:

```java
for (OrderView order : orders) {
    int itemCount = order.getItems().size();
    System.out.println(itemCount);
}
```

có thể kích hoạt một truy vấn con cho từng đơn. Với lượt đọc đầu của ví dụ, sau khi duyệt hết, tổng vẫn là `1 + N`.

### Đo đến hết hành trình sử dụng dữ liệu

Một phép đo chỉ bao quanh lời gọi mapper có thể kết thúc trước các truy vấn lazy. Cần quan sát cả:

- Quá trình tạo DTO trong dịch vụ.
- Vòng lặp tính toán dựa trên collection.
- Chuyển đối tượng thành JSON hoặc dạng phản hồi khác.
- Những getter bị gọi bởi mapper dữ liệu khác.

Logger hoặc debugger cũng có thể gọi getter hay các phương thức kích hoạt tải như `toString()`. Khi đang xác định thời điểm SQL, chính công cụ quan sát có thể thay đổi hành vi.

Lazy giúp tránh lấy quan hệ thật sự không dùng. Nó không tự biến các lần tải quan hệ riêng lẻ thành một lần tải theo tập.

## 9. Cache và số khóa khác nhau làm công thức thay đổi

### 9.1. Quan hệ một–nhiều theo từng khóa cha

Mỗi đơn có một `order_id` khác nhau, nên truy vấn dòng hàng của đơn `1001` không thay thế được truy vấn cho đơn `1002`. Lần đọc đầu vẫn có thể cần một kết quả riêng cho mỗi khóa.

Trong cùng session, gọi lại cùng một statement với cùng tham số có thể được đáp ứng từ cache cục bộ. Khi đo N+1, việc tái sử dụng session đã đọc dữ liệu trước đó có thể làm số SQL thấp hơn lượt đọc đầu.

### 9.2. Quan hệ nhiều–một có khóa lặp

Giả sử 50 đơn cùng tham chiếu 5 khách hàng. Một nested select lấy khách hàng có thể được đáp ứng lại từ cache cho các khóa đã có, nên không nhất thiết tạo 50 câu SQL khách hàng.

Trong một phạm vi đơn giản, có thể nghĩ tới:

```text
Q ≈ 1 truy vấn đơn + D lượt lấy khách hàng chưa có kết quả phù hợp
```

`D` gắn với các khóa và cache miss thực tế, không chỉ số đơn. Cần tránh biến công thức này thành một bảo đảm chung: phạm vi session, cache key, statement, tham số, cache invalidation và cấu hình còn ảnh hưởng kết quả.

Dữ liệu thực tế có thể chuyển từ ít khách hàng dùng chung sang nhiều khách hàng khác nhau. Một phép đo với toàn đơn của cùng một khách hàng có thể che chi phí khi số khóa phân biệt tăng.

### 9.3. useCache=false chưa có nghĩa là không có mọi cache

Thuộc tính này trên select kiểm soát việc dùng cache cấp hai cho statement. Cache cục bộ có phạm vi và thiết lập riêng.

Không thay đổi toàn bộ chiến lược cache như một phản ứng đầu tiên chỉ để nhìn thấy N+1. Có thể thiết kế lượt quan sát bằng session mới, dữ liệu chưa được đọc và cấu hình rõ ràng, sau đó đối chiếu thêm luồng có cache theo nhu cầu vận hành.

## 10. Nhiều quan hệ và nhiều tầng có thể làm số truy vấn lớn hơn

Nếu mỗi đơn cần cả một truy vấn items và một truy vấn lịch sử xử lý, một lượt không được cache có thể có dạng:

```text
1 + N + N = 1 + 2N
```

Nếu mỗi dòng hàng còn nested select lấy dữ liệu sản phẩm, số truy vấn có thể tăng theo tổng số dòng hàng và các khóa sản phẩm chưa có kết quả phù hợp.

Ví dụ tổng quát:

```text
Q = truy vấn cha
    + các lần tải quan hệ cấp một
    + các lần tải quan hệ cấp hai
    + các truy vấn khác thuộc hành trình đang đo
```

Không dừng kiểm tra khi đã tìm được một collection select. Association ở cấp con cũng có thể là nguồn truy vấn lặp.

Khi đọc cấu hình, hãy vẽ đường phụ thuộc đơn giản:

```text
findPage
    → findItemsByOrderId
        → findProductById
    → findHistoryByOrderId
```

Mỗi mũi tên là nơi cần xác định số lần kích hoạt, tập khóa, chính sách eager/lazy và khả năng được đáp ứng từ cache.

## 11. Một quy trình nhận diện có thể thực hành

### 11.1. Xác định hành vi người dùng cần dữ liệu

Ghi rõ yêu cầu như “trả trang 20 đơn kèm toàn bộ dòng hàng” thay vì chỉ tên phương thức mapper. Nếu phản hồi không cần items, việc tải chúng eager đã là dữ liệu thừa; nếu cần mọi items, lazy chỉ trì hoãn thời điểm.

### 11.2. Gắn SQL với đúng một yêu cầu hoặc tác vụ

Trong ứng dụng có nhiều request đồng thời, log của những người dùng khác nhau có thể xen kẽ. Cần một cách liên kết statement với cùng yêu cầu, luồng xử lý hoặc tác vụ đang quan sát.

Nếu chỉ đếm toàn bộ SQL của ứng dụng trong một khoảng thời gian, các health check, tác vụ nền hoặc retry có thể làm kết luận sai.

### 11.3. Nhóm theo mẫu SQL và đối chiếu tham số

Một dấu vết có nhiều câu:

```sql
SELECT ... FROM order_item WHERE order_id = ?
```

với tham số trùng tập `order_id` của trang là bằng chứng tốt để lần về collection nested select tương ứng.

Đừng chỉ tìm các chuỗi SQL giống hoàn toàn sau khi đã ghép literal. Mẫu truy vấn là một, còn tham số thay đổi theo bản ghi.

### 11.4. Đọc mapper để tìm nguồn kích hoạt

Tìm các quan hệ có `select="..."` rồi xác định:

- Cột cha nào trở thành tham số.
- Statement nào được gọi.
- Quan hệ tải ngay hay tải lười.
- Những thao tác Java nào đã truy cập nó.
- Có quan hệ sâu hơn tiếp tục gọi truy vấn không.

Không coi số lượng file XML hoặc số dòng mapping là số lượng SQL. Tần suất thực thi mới quyết định chi phí.

### 11.5. Thử nhiều kích thước và mẫu khóa

Đối chiếu trang nhỏ, trang lớn, cha không có con và trường hợp khóa quan hệ dùng chung hoặc phân biệt. Nếu số lượt cùng mẫu truy vấn con tăng theo số cha hoặc khóa cần tải, mẫu truy vấn đã được nhận diện rõ hơn.

## 12. Vì sao N+1 có thể chậm dù mỗi truy vấn rất nhanh?

Chi phí không chỉ là thời gian cơ sở dữ liệu tìm hàng. Mỗi lượt còn có thể gồm xử lý JDBC, gửi/nhận qua mạng, lập lịch và chuyển dữ liệu.

Một mô hình đơn giản:

```text
Thời gian đọc ≈ tổng thời gian thực thi và trao đổi của các truy vấn
               + thời gian ánh xạ và xử lý dữ liệu
```

Nếu mỗi lượt có một phần độ trễ cố định khoảng 3 ms, 101 lượt đã có thể tích lũy khoảng 303 ms cho riêng phần giả định đó. Đây là ví dụ tính toán để hiểu sự tích lũy, không phải số đo của hệ thống cụ thể.

Chỉ mục hỗ trợ câu con có thể giảm chi phí tìm kiếm. Tăng pool có thể thay đổi cách nhiều yêu cầu cùng sử dụng connection. Hai việc đó không tự loại bỏ số lượt đọc theo từng cha trong một chuỗi nested select.

Cũng không nên chỉ tối ưu theo số câu SQL. Một JOIN duy nhất có thể trả rất nhiều dữ liệu lặp, nhất là khi join nhiều collection độc lập. Cần xem cả số lượt, tổng số hàng, kích thước dữ liệu và kết quả nghiệp vụ.

## 13. Hướng xử lý sau khi xác định đúng nguồn

### 13.1. Chỉ chọn dữ liệu mà màn hình cần

Nếu trang chỉ hiển thị mã đơn và số dòng, có thể dùng một truy vấn tổng hợp phù hợp thay vì đọc toàn bộ từng dòng hàng. DTO cho danh sách không nhất thiết phải chứa cùng đồ thị quan hệ với màn hình chi tiết.

Khi tổng hợp sau LEFT JOIN, cần phân biệt đếm hàng join với đếm khóa con. Không để một cách giảm SQL lại tạo số liệu sai cho cha không có con.

### 13.2. Dùng nested result từ JOIN

Nếu cần đầy đủ cha–con trong một tập nhỏ phù hợp, có thể join rồi dựng collection bằng resultMap. Cần giữ:

- Alias không mơ hồ giữa cha và con.
- Mapping `<id>` phù hợp ở mỗi cấp.
- Điều kiện tồn tại con, như `notNullColumn` khi cần.
- Tập cha của trang được chọn đúng trước khi dữ liệu con mở rộng thành nhiều hàng.

LIMIT trực tiếp trên hàng join có thể cắt collection hoặc làm số cha của trang khác kỳ vọng. Giảm N+1 không được đánh đổi bằng thiếu dữ liệu.

### 13.3. Tải con theo tập khóa của trang

Một hướng khác là hai truy vấn có chủ đích:

```text
1. Lấy trang đơn thuần.
2. Lấy toàn bộ dòng hàng thuộc các ID trong trang.
3. Nhóm theo orderId và gán cho từng đơn.
```

Đây là một thiết kế tải theo lô riêng. MyBatis không tự chuyển collection nested select thành cách này chỉ vì các truy vấn con có cùng văn bản SQL.

## 14. Ví dụ tải theo lô để đối chiếu số lượt

Giữ `orderBaseMap`, `itemMap` và fragment trang của ví dụ. Thêm vào interface:

```java
List<OrderView> findPagePlain(
    @Param("limit") int limit,
    @Param("offset") int offset
);

List<OrderItemView> findItemsByOrderIds(
    @Param("orderIds") List<Long> orderIds
);
```

Các statement:

```xml
<select id="findPagePlain" resultMap="orderBaseMap" useCache="false">
    <include refid="orderPageSql"/>
</select>

<select id="findItemsByOrderIds" resultMap="itemMap" useCache="false">
    SELECT item_id, order_id, sku, quantity
    FROM order_item
    WHERE order_id IN
    <foreach collection="orderIds"
             item="orderId"
             open="(" separator="," close=")">
        #{orderId}
    </foreach>
    ORDER BY order_id, item_id
</select>
```

`findPagePlain` không có collection nested select, nên không âm thầm giữ lại các truy vấn từng đơn trước khi chạy truy vấn theo lô.

Mã ghép dữ liệu bên trong một luồng đã có mapper và ranh giới session/giao dịch phù hợp:

```java
List<OrderView> orders = mapper.findPagePlain(20, 0);

if (!orders.isEmpty()) {
    List<Long> orderIds = orders.stream()
        .map(OrderView::getId)
        .collect(java.util.stream.Collectors.toList());

    List<OrderItemView> items = mapper.findItemsByOrderIds(orderIds);

    java.util.Map<Long, List<OrderItemView>> itemsByOrder =
        items.stream().collect(
            java.util.stream.Collectors.groupingBy(OrderItemView::getOrderId)
        );

    for (OrderView order : orders) {
        List<OrderItemView> found = itemsByOrder.getOrDefault(
            order.getId(), java.util.Collections.emptyList()
        );
        order.setItems(new java.util.ArrayList<>(found));
    }
}
```

Đoạn mã sử dụng các lớp trong package ví dụ và `java.util.List`. Không gọi câu IN với danh sách rỗng; trang không có đơn chỉ cần truy vấn cha.

Với trang không rỗng và danh sách khóa nằm trong giới hạn phù hợp của môi trường, luồng này có hai truy vấn dữ liệu. Với danh sách khóa lớn cần chia nhóm, số truy vấn còn phụ thuộc số nhóm; không coi hai là một hằng số cho mọi kích thước.

Đơn không có dòng vẫn nhận collection rỗng. Kiểu `orderId` trong kết quả con là thông tin để nhóm; nếu quên ánh xạ nó, việc giảm số SQL vẫn có thể làm dữ liệu bị gán sai hoặc thiếu.

Các bộ lọc nghiệp vụ, tenant và quyền đọc của câu con cũng phải được giữ nhất quán khi thay cách tải. Một câu IN không tự bổ sung những điều kiện bị bỏ quên.

## 15. Đối chiếu cả chi phí lẫn tính đúng đắn

Sau một thay đổi chiến lược, cần trả lời hai nhóm câu hỏi:

| Nhóm | Cần quan sát |
|---|---|
| Hình dạng dữ liệu | Đủ cha, đủ ID con, không trùng ngoài ý muốn, collection rỗng đúng, thứ tự đúng yêu cầu |
| Chi phí đọc | Số lần thực thi, mẫu SQL lặp, kích thước trang, cache, tổng hàng và thời gian trọn luồng |

Một cách giảm số truy vấn nhưng làm mất đơn `1003` do đổi LEFT JOIN thành INNER JOIN là sai với hợp đồng ban đầu. Một cách dùng JOIN và LIMIT cắt mất dòng `5002` cũng không phải kết quả tối ưu hợp lệ.

Ngược lại, cache làm tổng số câu thấp ở lượt thứ hai chưa chứng minh lượt đầu hoặc trường hợp nhiều khóa phân biệt đã được cải thiện.

Nếu luồng dùng nhiều statement, cần giữ rõ ranh giới giao dịch và mức cô lập. Tải theo lô giúp giảm lượt đọc nhưng không tự bảo đảm hai statement luôn quan sát cùng snapshot ở mọi hệ quản trị và cấu hình.

## 16. Bài tập thực hành

Với schema và mapper của bài, thực hiện các lượt quan sát riêng:

1. Đọc trang ba đơn bằng eager và đối chiếu bốn lần thực thi dự kiến với từng khóa cha.
2. Xác định vì sao truy vấn cho đơn `1003` vẫn được tính dù trả không có dòng hàng.
3. Đọc trang một, hai và ba đơn trong điều kiện cache đã được kiểm soát; so sánh mức tăng của số truy vấn con.
4. Đọc bằng lazy nhưng chưa truy cập items, rồi đọc lại trong lượt mới và duyệt items của mọi đơn; xác định thời điểm N+1 xuất hiện.
5. Phân tích một mapper có thêm nested select lấy sản phẩm cho từng dòng hàng; vẽ đường phụ thuộc và xác định đại lượng làm số lượt tăng.
6. Dùng cách tải theo lô để trả cùng tập cha–con, đối chiếu đủ các ID cùng số truy vấn dữ liệu.
7. Thiết kế một projection cho màn hình chỉ cần mã đơn và số dòng, rồi chỉ ra dữ liệu chi tiết nào không cần đọc.

Nhận diện N+1 cần liên kết SQL lặp với tập khóa cha, quan sát toàn bộ hành trình sử dụng dữ liệu và kiểm soát ảnh hưởng của cache. Khi nguồn kích hoạt đã rõ, có thể chọn projection, JOIN hoặc tải theo lô phù hợp mà vẫn giữ nguyên ý nghĩa của kết quả Java.