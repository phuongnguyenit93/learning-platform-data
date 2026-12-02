# Phân trang đối tượng cha khi ánh xạ collection qua JOIN

Khi MyBatis dùng `resultMap` có `collection`, nhiều hàng SQL có thể được ghép thành một đối tượng cha với danh sách đối tượng con. Vì vậy, số hàng SQL và số đối tượng cha là hai đại lượng khác nhau.

Nếu đặt `LIMIT` trực tiếp lên kết quả join, một trang có thể thiếu cha hoặc chứa collection bị cắt giữa chừng. Cách thiết kế đúng thường là chọn trang cha trước, rồi mới tải các hàng con của những cha đó bằng join hoặc bằng một truy vấn theo lô.

## 1. Vì sao LIMIT trên JOIN không phải giới hạn số cha?

Giả sử có dữ liệu:

| Đơn hàng | Số dòng hàng |
|---|---:|
| 101 | 5 |
| 102 | 2 |
| 103 | 0 |

Truy vấn:

```sql
SELECT o.id AS order_id,
       l.id AS line_id,
       l.product_name
FROM order_header o
LEFT JOIN order_line l ON l.order_id = o.id
ORDER BY o.id, l.id
LIMIT 3;
```

Ba hàng SQL đầu tiên có thể đều thuộc đơn 101. Sau khi MyBatis ghép kết quả, ứng dụng nhận:

```text
Một đối tượng Order 101
  lines = ba dòng đầu trong tổng số năm dòng
```

Có hai lỗi cùng lúc:

- Trang chỉ có một cha, dù người viết có thể mong ba đơn hàng.
- Collection của cha 101 thiếu hai dòng.

Trang sau dùng `OFFSET 3` có thể bắt đầu bằng hai dòng còn lại của đơn 101, làm cùng một cha xuất hiện ở nhiều trang với các collection không đầy đủ.

`resultMap` chỉ ghép những hàng thực sự được SQL trả về. Nó không biết những hàng con đã bị `LIMIT` loại bỏ để tự truy vấn bù.

## 2. Định danh trong resultMap cần đúng nhưng chưa đủ

Một result map cha-con thường có `<id>` cho cả cha và con. Điều đó giúp MyBatis nhận diện các hàng thuộc cùng đối tượng và loại việc tạo lặp đối tượng khi xử lý kết quả join.

Tuy nhiên, định danh đúng không sửa được giới hạn SQL đặt sai tầng. Nếu một hàng không có trong result set, result mapping không thể khôi phục nó.

Cũng không thể sửa bằng `DISTINCT` một cách máy móc:

- `DISTINCT` trên cả cột cha và con vẫn giữ nhiều hàng vì mỗi con khác nhau.
- Chỉ `DISTINCT` cột cha thì không còn toàn bộ dữ liệu cần để dựng collection.

Cần tách rõ tập cha của trang và tập hàng join dùng để dựng đồ thị đối tượng.

## 3. Hai hướng triển khai chính

| Hướng | Cách làm | Điểm cần cân nhắc |
|---|---|---|
| Một SQL, hai giai đoạn logic | CTE/subquery phân trang cha, sau đó join con | Một statement, nhưng số hàng join vẫn có thể lớn |
| Hai truy vấn theo lô | Lấy trang cha, rồi lấy mọi con có cha trong trang | Tránh join lặp cột cha; cần ghép kết quả và xét snapshot giữa hai truy vấn |

Một hướng khác là phân trang cha rồi dùng nested select cho mỗi collection. Cách đó có thể đúng về tập cha nhưng dễ tạo N+1. Với trang có nhiều cha, truy vấn con theo một lô thường dễ kiểm soát số lượt SQL hơn.

Các ví dụ chính dùng PostgreSQL và `LIMIT/OFFSET`. Với hệ quản trị khác, cần điều chỉnh cú pháp giới hạn hàng, nhưng nguyên tắc chọn cha trước vẫn giữ nguyên.

## 4. Mô hình và schema minh họa

```sql
CREATE TABLE order_header (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES order_header(id)
);

CREATE INDEX idx_order_header_page
ON order_header (tenant_id, status, created_at DESC, id DESC);

CREATE INDEX idx_order_line_order_id
ON order_line (order_id, id);
```

Bean cha:

```java
package example.orders;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private long id;
    private OffsetDateTime createdAt;
    private String status;
    private List<OrderLineView> lines = new ArrayList<>();

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(OffsetDateTime createdAt) {
        this.createdAt = createdAt;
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

Bean con:

```java
package example.orders;

public class OrderLineView {
    private long id;
    private long orderId;
    private String productName;
    private int quantity;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public long getOrderId() {
        return orderId;
    }

    public void setOrderId(long orderId) {
        this.orderId = orderId;
    }

    public String getProductName() {
        return productName;
    }

    public void setProductName(String productName) {
        this.productName = productName;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

Ví dụ dùng ID cha và con duy nhất toàn bảng. Nếu định danh thực tế là khóa ghép, cần đưa đủ thành phần định danh vào SQL và result mapping tương ứng.

## 5. Một SQL: phân trang cha trong CTE rồi JOIN

Mapper interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderQueryMapper {
    List<OrderView> findPageWithLines(
            @Param("tenantId") long tenantId,
            @Param("status") String status,
            @Param("pageSize") int pageSize,
            @Param("offset") long offset);

    long countOrders(@Param("tenantId") long tenantId,
                     @Param("status") String status);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderQueryMapper">
    <resultMap id="lineResult" type="example.orders.OrderLineView">
        <id property="id" column="line_id"/>
        <result property="orderId" column="line_order_id"/>
        <result property="productName" column="line_product_name"/>
        <result property="quantity" column="line_quantity"/>
    </resultMap>

    <resultMap id="orderWithLines" type="example.orders.OrderView">
        <id property="id" column="order_id"/>
        <result property="createdAt" column="order_created_at"/>
        <result property="status" column="order_status"/>
        <collection property="lines"
                    resultMap="lineResult"
                    notNullColumn="line_id"/>
    </resultMap>

    <select id="findPageWithLines"
            resultMap="orderWithLines"
            resultOrdered="true"
            useCache="false">
        WITH page_orders AS (
            SELECT id, created_at, status
            FROM order_header
            WHERE tenant_id = #{tenantId}
              AND status = #{status}
            ORDER BY created_at DESC, id DESC
            LIMIT #{pageSize}
            OFFSET #{offset}
        )
        SELECT p.id AS order_id,
               p.created_at AS order_created_at,
               p.status AS order_status,
               l.id AS line_id,
               l.order_id AS line_order_id,
               l.product_name AS line_product_name,
               l.quantity AS line_quantity
        FROM page_orders p
        LEFT JOIN order_line l ON l.order_id = p.id
        ORDER BY p.created_at DESC, p.id DESC, l.id ASC
    </select>

    <select id="countOrders" resultType="long" useCache="false">
        SELECT COUNT(*)
        FROM order_header
        WHERE tenant_id = #{tenantId}
          AND status = #{status}
    </select>
</mapper>
```

### 5.1. LIMIT đặt ở tập cha

`page_orders` chọn tối đa `pageSize` đơn hàng trước. Phần ngoài lấy mọi dòng hàng của những đơn đã chọn, không có `LIMIT` cắt kết quả join lần nữa.

Nếu trang có ba đơn với 5, 2 và 0 dòng, SQL ngoài trả 5 + 2 + 1 hàng do `LEFT JOIN`. MyBatis ghép thành ba cha, trong đó cha không có dòng nhận collection rỗng theo mapping/bean trong ví dụ.

### 5.2. Cần ORDER BY ở cả hai tầng

`ORDER BY` trong CTE quyết định những cha thuộc trang. `ORDER BY` ngoài quyết định thứ tự kết quả cuối và bảo đảm các hàng của một cha nằm liền nhau.

Không mặc định thứ tự từ subquery sẽ tự được giữ sau join. ID được dùng làm khóa phụ để thời gian trùng nhau không tạo thứ tự phân trang mơ hồ.

### 5.3. resultOrdered là lời khẳng định về dữ liệu

`resultOrdered=true` cho MyBatis biết kết quả đã được nhóm theo thứ tự phù hợp với nested result mapping. Nó không tự thêm `ORDER BY` và không sửa một SQL có hàng của cùng cha bị xen kẽ.

Trong ví dụ, thứ tự `created_at`, ID cha rồi ID con làm mỗi nhóm cha liên tục. Cần giữ điều này khi sửa sort hoặc thêm join.

### 5.4. notNullColumn tránh tạo con giả

Với `LEFT JOIN`, cha không có con vẫn tạo một hàng có các cột con null. `notNullColumn="line_id"` thể hiện chỉ tạo đối tượng con khi khóa con có giá trị.

Nếu thiếu phân biệt này trong một mapping không phù hợp, ứng dụng có thể nhận phần tử con rỗng thay vì danh sách rỗng. Các alias riêng cho cột cha/con cũng giúp tránh nhầm hai cột cùng tên `id`.

## 6. Cùng nguyên tắc với subquery

Không bắt buộc dùng CTE. Có thể viết:

```sql
SELECT p.id AS order_id,
       p.created_at AS order_created_at,
       p.status AS order_status,
       l.id AS line_id,
       l.order_id AS line_order_id,
       l.product_name AS line_product_name,
       l.quantity AS line_quantity
FROM (
    SELECT id, created_at, status
    FROM order_header
    WHERE tenant_id = #{tenantId}
      AND status = #{status}
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize}
    OFFSET #{offset}
) p
LEFT JOIN order_line l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id ASC;
```

Chọn cú pháp phù hợp hệ quản trị và tiêu chuẩn dự án. Điểm cần kiểm tra là giới hạn áp dụng lên cha trước khi nhân số hàng qua quan hệ một-nhiều.

## 7. Nếu điều kiện lọc nằm ở bảng con

Giả sử cần các đơn có ít nhất một dòng hàng tên chứa từ khóa, nhưng khi trả đơn thì vẫn cần tất cả dòng hàng.

Đừng lọc trực tiếp các hàng con đang được dùng để dựng collection rồi kỳ vọng vẫn có toàn bộ con. Hãy dùng điều kiện tồn tại ở tầng chọn cha:

```sql
WITH page_orders AS (
    SELECT o.id, o.created_at, o.status
    FROM order_header o
    WHERE o.tenant_id = #{tenantId}
      AND o.status = #{status}
      AND EXISTS (
          SELECT 1
          FROM order_line matching_line
          WHERE matching_line.order_id = o.id
            AND matching_line.product_name LIKE #{namePattern}
      )
    ORDER BY o.created_at DESC, o.id DESC
    LIMIT #{pageSize}
    OFFSET #{offset}
)
SELECT ...
FROM page_orders p
LEFT JOIN order_line l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id;
```

Phần `SELECT ...` được rút gọn cho các cột đã trình bày ở truy vấn đầy đủ. Điều kiện `EXISTS` chọn cha đủ điều kiện; join ngoài lấy tất cả con của cha đó.

Nếu yêu cầu nghiệp vụ chỉ muốn trả các con khớp từ khóa, có thể lọc join ngoài có chủ đích. Khi đó collection là “các dòng khớp”, không phải “toàn bộ dòng hàng”. Cần đặt tên/hợp đồng DTO phù hợp để người dùng kết quả không hiểu nhầm.

### 7.1. Điều kiện loại cha phải được áp dụng trước phân trang

Nếu chỉ lấy cha trước rồi dùng `INNER JOIN` bên ngoài để loại các cha không có con phù hợp, trang cuối cùng có thể thiếu cha dù vẫn còn nhiều cha đủ điều kiện phía sau.

Muốn loại cha không có con, đưa `EXISTS` tương ứng vào tập cha trước `LIMIT`. Tập được phân trang phải chính là tập cha đủ điều kiện nghiệp vụ.

## 8. COUNT phải đếm cùng tập cha

Câu sau đếm hàng join:

```sql
SELECT COUNT(*)
FROM order_header o
JOIN order_line l ON l.order_id = o.id;
```

Một đơn năm dòng đóng góp năm vào count. Nếu giao diện cần tổng số đơn, đây không phải số lượng mong muốn.

Trong trường hợp chỉ lọc cột cha, đếm trực tiếp bảng cha với cùng điều kiện. Nếu lọc bằng sự tồn tại của con, count cũng phải có `EXISTS` tương ứng:

```sql
SELECT COUNT(*)
FROM order_header o
WHERE o.tenant_id = #{tenantId}
  AND o.status = #{status}
  AND EXISTS (
      SELECT 1
      FROM order_line l
      WHERE l.order_id = o.id
        AND l.product_name LIKE #{namePattern}
  );
```

`COUNT(DISTINCT o.id)` có thể tính số cha trong một số truy vấn join, nhưng cần đánh giá kế hoạch và chi phí. Nó cũng không sửa được truy vấn lấy trang đang cắt giữa collection.

Nếu count và dữ liệu trang chạy ở hai statement khác nhau trong lúc có cập nhật, hai kết quả có thể thuộc các thời điểm nhìn dữ liệu khác nhau. Một transaction không tự bảo đảm snapshot giống nhau ở mọi mức cô lập.

## 9. Hai truy vấn theo lô: trang cha rồi tải con

Cách này phù hợp khi muốn tránh lặp các cột cha trên mỗi hàng con hoặc khi một trang có nhiều collection.

Trình tự:

1. Truy vấn trang cha với `ORDER BY` và giới hạn.
2. Nếu không có cha, trả trang rỗng ngay.
3. Lấy danh sách ID của cha trong trang.
4. Truy vấn mọi con của các ID đó.
5. Ghép con theo `order_id`, giữ nguyên thứ tự cha từ truy vấn đầu.

SQL lấy con có thể dùng `foreach`:

```xml
<select id="findLinesForOrders" resultMap="lineResult">
    SELECT id AS line_id,
           order_id AS line_order_id,
           product_name AS line_product_name,
           quantity AS line_quantity
    FROM order_line
    WHERE order_id IN
    <foreach collection="orderIds"
             item="orderId"
             open="("
             separator=","
             close=")">
        #{orderId}
    </foreach>
    ORDER BY order_id, id
</select>
```

Interface tương ứng cần tên tham số:

```java
List<OrderLineView> findLinesForOrders(
        @Param("orderIds") List<Long> orderIds);
```

Không gọi query với danh sách rỗng nếu nó tạo `IN ()`. Cũng không xử lý danh sách rỗng bằng cách bỏ toàn bộ điều kiện `WHERE`, vì điều đó có thể tải mọi dòng hàng.

### 9.1. Ghép trong Java và giữ thứ tự

Giả định `parents` là danh sách `OrderView` từ truy vấn cha, mỗi collection đang rỗng, còn `lines` là kết quả tải con:

```java
Map<Long, OrderView> parentsById = new HashMap<>();
for (OrderView parent : parents) {
    parentsById.put(parent.getId(), parent);
}

for (OrderLineView line : lines) {
    OrderView parent = parentsById.get(line.getOrderId());
    if (parent == null) {
        throw new IllegalStateException("Dòng hàng không thuộc trang đã chọn");
    }
    parent.getLines().add(line);
}

return parents;
```

Trả lại chính danh sách `parents` để giữ thứ tự trang ban đầu. Không mặc định thứ tự khóa trong `IN (...)`, thứ tự trả của truy vấn con hoặc một `HashMap` sẽ giữ thứ tự sắp xếp cha.

Với một trang giới hạn số cha, danh sách `IN` cũng có giới hạn tương ứng. Nếu kích thước trang rất lớn, vẫn cần xét giới hạn số tham số của hệ quản trị và chi phí truy vấn.

### 9.2. Snapshot giữa hai truy vấn

Giữa lúc lấy cha và lấy con, dữ liệu có thể thay đổi. Một transaction với mức cô lập mặc định như PostgreSQL `READ COMMITTED` vẫn có thể dùng snapshot khác nhau cho hai statement.

Nếu cần ảnh chụp nhất quán, chọn mức cô lập/cơ chế snapshot phù hợp và kiểm thử với hệ quản trị thật. Một SQL dùng CTE/join tránh khoảng tách giữa hai statement trong ví dụ PostgreSQL, nhưng toàn bộ yêu cầu đồng thời vẫn cần được đánh giá theo nghiệp vụ.

## 10. Dùng keyset cho tập cha khi trang sâu

Phân trang cha trước sửa correctness của collection, nhưng `OFFSET` sâu vẫn có chi phí. Có thể dùng keyset ngay trong tập cha:

```sql
WITH page_orders AS (
    SELECT id, created_at, status
    FROM order_header
    WHERE tenant_id = #{tenantId}
      AND status = #{status}
      AND (
          created_at < #{lastCreatedAt}
          OR (created_at = #{lastCreatedAt} AND id < #{lastId})
      )
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize}
)
SELECT ...
FROM page_orders p
LEFT JOIN order_line l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id;
```

Trong mapper XML, dấu `<` phải được escape thành `&lt;`. Trang đầu dùng nhánh không có điều kiện anchor.

Cursor phân trang chứa khóa của cha cuối cùng đã trả, không phải khóa của hàng con cuối result set. Nếu một cha có nhiều dòng hàng, các dòng đó vẫn thuộc cùng một đơn vị phân trang.

Nếu lấy thêm một cha để xác định `hasMore`, hãy phân biệt giới hạn số cha với số hàng join. Có thể lấy `pageSize + 1` cha rồi loại cha dư sau khi ánh xạ; cách này vẫn tải con của cha dư, nên cần cân nhắc chi phí với collection lớn.

## 11. Nhiều collection có thể tạo tích Descartes

Nếu một đơn hàng có năm dòng và ba nhãn, join đồng thời cả hai collection có thể tạo 5 × 3 = 15 hàng cho cùng cha.

Result mapping có định danh đúng có thể tránh việc tạo lặp các phần tử con, nhưng không làm biến mất chi phí truyền và xử lý 15 hàng SQL. Với nhiều quan hệ một-nhiều, số hàng có thể tăng nhanh.

Trong trường hợp đó, cách tải cha rồi tải mỗi nhóm con theo lô thường dễ kiểm soát hơn:

```text
1 truy vấn trang cha
1 truy vấn tất cả dòng hàng của trang
1 truy vấn tất cả nhãn của trang
```

Đó là số lượt SQL theo số nhóm quan hệ, không phải một lượt cho từng cha. Vẫn cần ghép đúng khóa, giữ thứ tự và xem yêu cầu snapshot.

## 12. Những cấu hình không tự sửa được vấn đề

| Lựa chọn | Vì sao chưa giải quyết đúng bài toán? |
|---|---|
| Thêm `<id>` vào resultMap | Giúp nhận diện đối tượng, không lấy lại hàng con đã bị SQL cắt |
| `resultOrdered=true` | Khẳng định thứ tự nhóm, không đổi vị trí LIMIT |
| `fetchSize` lớn hơn | Điều khiển gợi ý fetch JDBC, không giới hạn theo cha |
| Cursor<T> | Thay cách tiêu thụ kết quả, không sửa SQL phân trang sai |
| RowBounds | Không thay thế tầng chọn cha trước; nested mapping còn có ràng buộc an toàn và chi phí riêng |
| Plugin tự thêm LIMIT cuối SQL | Có thể tiếp tục giới hạn hàng join thay vì cha |
| COUNT(DISTINCT parent_id) | Có thể sửa count, không sửa collection bị thiếu |

Nếu dùng plugin phân trang, cần xem SQL cuối cùng. Tự động thêm `LIMIT` vào statement ngoài cùng là cách phù hợp cho nhiều truy vấn phẳng nhưng không mặc định đúng cho một collection qua join.

## 13. Giới hạn số cha không giới hạn số con

Trang có 20 đơn hàng không có nghĩa result set chỉ có 20 hoặc vài chục hàng. Một đơn có 100.000 dòng vẫn có thể làm trang rất lớn.

Cần đánh giá:

- Số con trung bình và các trường hợp cực lớn.
- Tổng kích thước dữ liệu trả về và các cột lớn.
- Thời gian ánh xạ, serialization và truyền response.
- Bộ nhớ của đồ thị đối tượng cha-con.

Nếu nghiệp vụ không cần toàn bộ con trong danh sách, có thể trả DTO cha với số lượng/tổng hợp và tải chi tiết ở endpoint khác. Nếu cần phân trang con riêng, phải thể hiện rõ đó là collection có giới hạn, không giả vờ là toàn bộ quan hệ.

## 14. Kiểm thử để phát hiện lỗi cắt collection

Một bộ dữ liệu thử nên có ít nhất:

- Cha có số con lớn hơn page size.
- Cha có một con.
- Cha không có con.
- Nhiều cha có cùng thời gian sắp xếp.
- Các trang đầu, giữa và cuối.

Các kiểm tra quan trọng:

| Tình huống | Kỳ vọng |
|---|---|
| Một cha có năm con, pageSize=2 cha | Cha được chọn có đủ năm con |
| Cha không có con | Vẫn xuất hiện nếu tập cha cho phép, collection rỗng |
| Hai cha cùng created_at | ID khóa phụ làm thứ tự ổn định |
| Duyệt nhiều trang trên dữ liệu tĩnh | Không lặp hoặc bỏ cha do hàng con |
| Bộ lọc tồn tại ở con | Chọn đúng cha và trả đúng phạm vi collection theo hợp đồng |
| Count | Đếm cha đủ điều kiện, không đếm hàng join |
| Hai truy vấn theo lô | Giữ thứ tự cha và không truy vấn con khi trang rỗng |
| Nhiều collection | Không lặp phần tử và số hàng SQL được đánh giá |
| Cập nhật đồng thời | Hành vi phù hợp mức nhất quán đã chọn |

Nên so sánh tập ID con của từng cha với truy vấn kiểm chứng trực tiếp, không chỉ kiểm tra `parents.size()`. Một trang có đúng số cha vẫn có thể chứa collection thiếu.

Với một tập dữ liệu tĩnh, có thể duyệt hết các trang và kiểm tra mỗi cha xuất hiện đúng một lần, đồng thời mọi collection khớp dữ liệu nguồn.

## 15. Đánh giá kế hoạch thực thi

Theo dõi cả tầng chọn cha và tầng lấy con:

- Tầng cha có dùng chỉ mục phù hợp với tenant, trạng thái và thứ tự không?
- OFFSET sâu có làm đi qua quá nhiều hàng không?
- Điều kiện `EXISTS` có chỉ mục hỗ trợ không?
- Join con có dùng khóa `order_id` không?
- Số hàng vật lý tăng bao nhiêu so với số cha?
- Có sort hoặc truyền dữ liệu lặp quá lớn không?

Không chỉ đo thời gian trang đầu với các cha có ít con. Cần dữ liệu có phân bố tương tự môi trường thực tế, bao gồm những cha có collection lớn.

## 16. Nguyên tắc áp dụng

Xác định rõ một trang được tính theo đối tượng cha, rồi áp giới hạn lên chính tập cha đủ điều kiện trước khi join. Khai báo định danh, alias và thứ tự nhóm phù hợp để MyBatis dựng collection đầy đủ.

Khi dữ liệu con lớn hoặc có nhiều quan hệ một-nhiều, cân nhắc tải theo lô sau truy vấn cha và kiểm tra yêu cầu snapshot. Dù chọn CTE, subquery hay hai truy vấn, hãy kiểm chứng cả tập cha, toàn bộ collection và tổng count; đó mới là bằng chứng phân trang đúng cho đồ thị đối tượng.