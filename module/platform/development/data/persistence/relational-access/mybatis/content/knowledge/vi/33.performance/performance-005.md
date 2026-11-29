# So sánh JOIN, nested select và nhiều truy vấn theo lô

Khi một màn hình cần danh sách đơn hàng cùng các dòng hàng, MyBatis có thể lấy dữ liệu bằng một truy vấn `JOIN`, bằng nested select cho từng đơn hàng, hoặc bằng một truy vấn lấy cha rồi một vài truy vấn lấy con theo tập khóa. Cả ba có thể trả về cùng cấu trúc Java, nhưng số lần giao tiếp database, lượng dữ liệu truyền và chi phí ánh xạ khác nhau đáng kể.

Không có lựa chọn nhanh nhất cho mọi quan hệ. `JOIN` giảm số truy vấn nhưng có thể nhân số hàng; nested select dễ diễn đạt nhưng có nguy cơ N+1; tải theo lô giữ dữ liệu cha và con tách biệt nhưng cần ghép kết quả và xác định tính nhất quán giữa nhiều statement.

Bài này dùng quan hệ `orders` và `order_item` để so sánh ba cách, chỉ ra cách ánh xạ bằng MyBatis và lựa chọn dựa trên đặc điểm dữ liệu thực tế.

## 1. Xác định đúng bài toán trước khi chọn cách tải

Giả sử một trang cần:

```text
OrderView
  id
  code
  createdAt
  items: List<OrderItemView>
```

Mỗi dòng hàng có `id`, `orderId`, `sku`, `quantity`. Các lớp ví dụ là JavaBean có thuộc tính và getter/setter phù hợp; `items` được khởi tạo thành danh sách có thể thêm phần tử.

Ứng dụng lấy dữ liệu cho một tenant trong mỗi lần gọi. Mọi truy vấn con đều phải giữ điều kiện tenant tương ứng; không bỏ điều kiện phân quyền chỉ vì đã có danh sách order id.

Các đại lượng cần biết:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `P` | Số đơn hàng cha trong trang |
| `c_i` | Số dòng hàng của đơn thứ `i` |
| `C` | Tổng số dòng hàng của các đơn trong trang |
| `B` | Số khóa cha tối đa trong một truy vấn con theo lô |
| `L` | Độ trễ đại diện của một lượt truy vấn tuần tự |

Cũng cần biết màn hình có thực sự dùng toàn bộ `items` không. Nếu màn hình chỉ cần tổng số dòng hoặc tổng tiền, một projection/aggregate có thể phù hợp hơn cả ba cách tải đầy đủ đối tượng con.

## 2. Cách 1: JOIN và nested result mapping

### 2.1. SQL trả về một hàng cho mỗi kết hợp cha-con

Ví dụ:

```sql
SELECT o.id AS order_id,
       o.code AS order_code,
       o.created_at AS order_created_at,
       i.id AS item_id,
       i.sku AS item_sku,
       i.quantity AS item_quantity
FROM orders o
LEFT JOIN order_item i
       ON i.tenant_id = o.tenant_id
      AND i.order_id = o.id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.id DESC, i.id ASC
```

Một order có 8 item xuất hiện trên 8 hàng vật lý. Các cột order bị lặp lại dù kết quả Java cuối cùng chỉ có một `OrderView`.

`LEFT JOIN` giữ lại order không có item. Dùng `INNER JOIN` sẽ loại order đó nếu không có dòng con phù hợp, nên hai câu không tương đương về nghiệp vụ.

### 2.2. MyBatis ghép nhiều hàng thành cấu trúc đối tượng

```xml
<resultMap id="orderJoinMap"
           type="com.example.order.OrderView"
           autoMapping="false">
  <id property="id" column="order_id"/>
  <result property="code" column="order_code"/>
  <result property="createdAt" column="order_created_at"/>

  <collection property="items"
              ofType="com.example.order.OrderItemView"
              notNullColumn="item_id">
    <id property="id" column="item_id"/>
    <result property="sku" column="item_sku"/>
    <result property="quantity" column="item_quantity"/>
  </collection>
</resultMap>
```

`<id>` cho cha và con giúp MyBatis nhận diện các đối tượng khi ghép kết quả. Với khóa ghép, cần khai báo đủ các thành phần định danh liên quan; không dùng một thuộc tính không duy nhất làm id chỉ vì nó có mặt trong SELECT.

`notNullColumn="item_id"` giúp tránh tạo một item giả từ phần cột null của `LEFT JOIN`. Alias riêng cho cha và con tránh cột `id` hoặc `code` bị hiểu nhầm.

Ghép đúng đối tượng Java không làm mất chi phí của các hàng vật lý mà database và JDBC đã xử lý. MyBatis có thể trả về 50 order trong khi driver phải đọc hàng trăm hoặc hàng nghìn hàng JOIN.

### 2.3. Phân trang cha trước khi JOIN collection

Câu sau phân trang hàng JOIN, không phải phân trang order:

```sql
SELECT ...
FROM orders o
LEFT JOIN order_item i ON ...
ORDER BY o.created_at DESC, o.id DESC, i.id
LIMIT 50
```

Nếu order đầu có nhiều item, 50 hàng có thể chỉ chứa vài order; collection của order cuối còn có thể bị cắt. MyBatis gom hàng không khôi phục những item chưa được database trả về.

Một cách rõ nghĩa là chọn trang cha trước rồi JOIN con. Ví dụ PostgreSQL:

```xml
<select id="findPageWithItems" resultMap="orderJoinMap">
  WITH page_orders AS (
    SELECT tenant_id, id, code, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
  )
  SELECT p.id AS order_id,
         p.code AS order_code,
         p.created_at AS order_created_at,
         i.id AS item_id,
         i.sku AS item_sku,
         i.quantity AS item_quantity
  FROM page_orders p
  LEFT JOIN order_item i
         ON i.tenant_id = p.tenant_id
        AND i.order_id = p.id
  ORDER BY p.created_at DESC, p.id DESC, i.id ASC
</select>
```

Cú pháp phân trang và cách optimizer xử lý CTE phụ thuộc hệ quản trị. Điều cần giữ là giới hạn tập cha trước khi mở rộng collection, đồng thời giữ thứ tự ổn định bằng khóa phụ như `id`.

Nếu dùng plugin phân trang, kiểm tra SQL cuối cùng do plugin tạo. Không mặc định một plugin tự hiểu rằng giới hạn cần áp dụng lên đối tượng cha của nested result map.

## 3. Cách 2: nested select cho từng cha

Nested select để MyBatis gọi một statement khác nhằm lấy thuộc tính hoặc collection của mỗi đối tượng.

### 3.1. Khai báo resultMap và truy vấn con

```xml
<resultMap id="orderNestedMap"
           type="com.example.order.OrderView"
           autoMapping="false">
  <id property="id" column="order_id"/>
  <result property="code" column="order_code"/>
  <result property="createdAt" column="order_created_at"/>

  <collection property="items"
              column="{tenantId=order_tenant_id,orderId=order_id}"
              select="findItemsByOrderId"
              fetchType="lazy"/>
</resultMap>

<resultMap id="itemMap"
           type="com.example.order.OrderItemView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="orderId" column="order_id"/>
  <result property="sku" column="sku"/>
  <result property="quantity" column="quantity"/>
</resultMap>

<select id="findPageNested" resultMap="orderNestedMap">
  SELECT tenant_id AS order_tenant_id,
         id AS order_id,
         code AS order_code,
         created_at AS order_created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
  ORDER BY created_at DESC, id DESC
  LIMIT #{limit}
</select>

<select id="findItemsByOrderId" resultMap="itemMap">
  SELECT id, order_id, sku, quantity
  FROM order_item
  WHERE tenant_id = #{tenantId}
    AND order_id = #{orderId}
  ORDER BY id
</select>
```

Các phần tử nằm trong cùng Mapper XML nên tên statement con có thể được phân giải trong namespace đó. Nếu tham chiếu sang Mapper khác, dùng statement id đầy đủ.

Cú pháp `column="{tenantId=...,orderId=...}"` chuyển các giá trị cột của cha thành tham số cho truy vấn con. Trong ví dụ không khai báo `parameterType` scalar cho statement con vì nó cần một cấu trúc chứa hai giá trị.

### 3.2. Lazy loading có thể chỉ dời thời điểm phát sinh N+1

Với tải eager, một trang có `P` cha thường cần:

```text
1 truy vấn cha + P truy vấn con
```

Với tải lazy, truy vấn con phát sinh khi thuộc tính được truy cập. Nếu chỉ dùng items của hai order, có thể chỉ có hai lượt tải con. Nhưng nếu serializer gọi getter của mọi order để tạo JSON, cuối cùng vẫn có thể phát sinh đủ `P` truy vấn con.

Việc truy cập qua debugger, logging hoặc các method được cấu hình kích hoạt lazy load cũng cần được chú ý. Đo toàn bộ luồng sử dụng kết quả, không chỉ thời điểm method Mapper ban đầu trả về.

Hành vi lazy còn phụ thuộc proxy và mô hình session của ứng dụng. Tải muộn có thể xảy ra sau ranh giới giao dịch ban đầu, dùng một ngữ cảnh khác hoặc gặp lỗi tùy môi trường. Không dựa vào việc tự nạp sau khi session đã kết thúc để bảo đảm tính nhất quán của response.

### 3.3. Cache có thể giảm số truy vấn, nhưng không xóa cấu trúc N+1

Với quan hệ nhiều-một, nhiều cha có thể cùng trỏ tới một customer. Các nested select có cùng statement, SQL và tham số có thể được local cache tái sử dụng trong phạm vi session phù hợp.

Vì vậy, số truy vấn thực tế có thể phụ thuộc số khóa truy vấn con khác nhau, không luôn bằng số cha. Với collection theo order id riêng biệt, cơ hội tái sử dụng thường ít hơn.

Đừng lấy một lần đo có cache nóng làm bằng chứng nested select không gây vấn đề. Cần đo cả điều kiện đại diện khi cache không có sẵn và đúng vòng đời session của ứng dụng.

## 4. Cách 3: lấy cha rồi lấy con theo tập khóa

Cách này thường gọi là batch fetching hoặc tải quan hệ theo lô:

```text
Truy vấn 1: lấy trang order
          |
          v
Tập order id: [10, 11, 12, ...]
          |
          v
Truy vấn 2: lấy item WHERE order_id IN (...)
          |
          v
Nhóm item theo order_id và gắn vào từng order
```

Nếu tập khóa lớn, chia thành nhiều truy vấn con có kích thước hữu hạn.

Đây không phải `ExecutorType.BATCH`. Executor batch của MyBatis chủ yếu phục vụ gom thao tác cập nhật qua JDBC batch; nó không tự biến nhiều nested select thành một truy vấn `IN`.

### 4.1. Truy vấn trang cha

```xml
<resultMap id="orderPageMap"
           type="com.example.order.OrderView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="code" column="code"/>
  <result property="createdAt" column="created_at"/>
</resultMap>

<select id="findOrderPage" resultMap="orderPageMap">
  SELECT id, code, created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
  ORDER BY created_at DESC, id DESC
  LIMIT #{limit}
</select>
```

### 4.2. Truy vấn con theo lô

Dùng lại `itemMap` từ phần trên:

```xml
<select id="findItemsByOrderIds" resultMap="itemMap">
  SELECT id, order_id, sku, quantity
  FROM order_item
  WHERE tenant_id = #{tenantId}
  <choose>
    <when test="orderIds != null and orderIds.size() > 0">
      AND order_id IN
      <foreach collection="orderIds"
               item="orderId"
               open="(" separator="," close=")">
        #{orderId}
      </foreach>
    </when>
    <otherwise>
      AND 1 = 0
    </otherwise>
  </choose>
  ORDER BY order_id, id
</select>
```

Nhánh danh sách rỗng bảo đảm không vô tình lấy toàn bộ item của tenant. Mã gọi vẫn nên dừng sớm khi không có cha để tránh truy vấn thừa.

Interface liên quan:

```java
List<OrderView> findOrderPage(
    @Param("tenantId") long tenantId,
    @Param("limit") int limit
);

List<OrderItemView> findItemsByOrderIds(
    @Param("tenantId") long tenantId,
    @Param("orderIds") List<Long> orderIds
);
```

### 4.3. Ghép kết quả trong Java

```java
List<OrderView> orders = mapper.findOrderPage(tenantId, limit);
if (orders.isEmpty()) {
    return orders;
}

Map<Long, OrderView> byId = new LinkedHashMap<>();
for (OrderView order : orders) {
    order.setItems(new ArrayList<>());
    byId.put(order.getId(), order);
}

List<Long> orderIds = new ArrayList<>(byId.keySet());
int chunkSize = 200; // Giá trị minh họa, cần chọn theo môi trường.

for (int start = 0; start < orderIds.size(); start += chunkSize) {
    int end = Math.min(start + chunkSize, orderIds.size());
    List<Long> chunk = orderIds.subList(start, end);

    List<OrderItemView> items =
        mapper.findItemsByOrderIds(tenantId, chunk);

    for (OrderItemView item : items) {
        OrderView owner = byId.get(item.getOrderId());
        if (owner == null) {
            throw new IllegalStateException(
                "Received an item outside the selected order page"
            );
        }
        owner.getItems().add(item);
    }
}

return orders;
```

Đoạn mã nằm trong method service trả về `List<OrderView>`; các kiểu collection thuộc `java.util`. Nó giữ thứ tự cha từ truy vấn trang và thứ tự con từ SQL, đồng thời để danh sách rỗng cho order không có item.

Map theo `Long` phù hợp vì một lần gọi chỉ chứa một tenant và order id là duy nhất trong tập đó. Nếu ghép nhiều tenant hoặc dùng khóa nghiệp vụ ghép, khóa map Java cũng phải thể hiện đủ định danh.

Không cần quét lại toàn bộ danh sách cha cho mỗi item. Dùng map tra cứu giúp bước ghép có chi phí gần tuyến tính theo `P + C`, thay vì một vòng lặp lồng có thể tăng theo `P × C`.

## 5. So sánh số truy vấn và dữ liệu truyền

Với một collection, không tính truy vấn count cho phân trang và không có cache hit:

| Cách | Số truy vấn thường gặp | Số hàng trả về ở tầng JDBC |
| --- | --- | --- |
| JOIN | `1` | `Σ max(1, c_i)` với `LEFT JOIN` |
| Nested select dùng hết collection | `1 + P` | `P + C` qua nhiều kết quả |
| Tải theo lô | `1 + ceil(P / B)` khi `P > 0` | `P + C` qua các kết quả |

Khi không có cha, tải theo lô chỉ cần truy vấn cha. Nếu lazy loading chỉ truy cập một số collection hoặc cache tái sử dụng được, nested select có thể phát sinh ít truy vấn hơn công thức dùng hết collection.

### Ví dụ 50 order, mỗi order có 8 item

Giả sử mọi collection đều được dùng và một lô chứa đủ 50 khóa:

| Cách | Truy vấn | Hàng JDBC | Phần độ trễ ước tính nếu mỗi truy vấn tuần tự tốn 8 ms |
| --- | --- | --- | --- |
| JOIN | 1 | 400 | Khoảng 8 ms |
| Nested select | 51 | 450 | Khoảng 408 ms |
| Tải theo lô | 2 | 450 | Khoảng 16 ms |

Đây là mô hình đơn giản để hình dung tác động round trip, không phải benchmark hay dự báo thời gian tổng. Chưa tính thực thi database, fetch nhiều đợt, mạng, parse/prepare, cache và ánh xạ.

JOIN có ít hàng hơn tổng hai tập cha-con trong ví dụ, nhưng mỗi hàng mang lại các cột cha bị lặp. Nếu cha rộng hoặc chứa nội dung lớn, lượng byte truyền có thể cao hơn phương án tách truy vấn.

Nếu `W_p` là độ rộng phần cha và `W_c` là độ rộng phần con, với dữ liệu chủ yếu có con, có thể ước lượng:

```text
JOIN:        xấp xỉ C × (W_p + W_c)
Tách truy vấn: xấp xỉ P × W_p + C × W_c
```

Đây là ước lượng payload để so sánh, không bao gồm mọi overhead giao thức. Nó cho thấy tại sao chỉ đếm số truy vấn hoặc số hàng là chưa đủ.

## 6. JOIN nhiều collection có thể nhân hàng theo tích

Giả sử một order có:

```text
8 items
3 payments
```

JOIN cả hai collection độc lập có thể tạo 24 hàng cho một order:

```text
item 1 × payment 1
item 1 × payment 2
item 1 × payment 3
...
item 8 × payment 3
```

Với các `LEFT JOIN`, số hàng mỗi cha có thể gần:

```text
max(1, số items) × max(1, số payments)
```

MyBatis có thể ghép lại collection đúng khi định danh và mapping đúng, nhưng database vẫn phải xử lý và JDBC vẫn phải đọc tập kết hợp đó.

Trong trường hợp này, lấy trang cha rồi tải từng collection theo lô thường tránh được tích nhân hàng:

```text
1 truy vấn cha
+ các lô lấy items
+ các lô lấy payments
```

Không dùng `DISTINCT` như một cách chữa chung. Nếu các cột con khác nhau, các hàng JOIN vẫn khác nhau; nếu loại bớt cột chỉ để `DISTINCT` giảm hàng, có thể làm mất dữ liệu hoặc định danh cần thiết.

## 7. Tính nhất quán giữa một và nhiều statement

Một JOIN đọc dữ liệu trong một statement. Với hệ quản trị có cơ chế snapshot theo statement, các thành phần của kết quả được đọc trong bối cảnh của statement đó.

Tải cha rồi tải con bằng nhiều statement mở ra khoảng thời gian dữ liệu có thể thay đổi:

```text
T1: lấy danh sách order
T2: giao dịch khác thêm hoặc xóa item
T3: lấy item cho các order đã chọn
```

Kết quả có thể không đại diện cho một ảnh chụp duy nhất tại thời điểm T1. Nested select lazy còn kéo dài khoảng cách này đến lúc thuộc tính được truy cập.

Đặt các truy vấn trong cùng một giao dịch giúp quản lý connection và ranh giới đọc, nhưng `@Transactional(readOnly=true)` không tự bảo đảm mọi statement dùng cùng một snapshot. Điều đó còn phụ thuộc isolation và hệ quản trị. Chẳng hạn, ở mô hình `READ COMMITTED` dùng snapshot theo statement, hai câu SELECT trong cùng giao dịch vẫn có thể nhìn thấy dữ liệu khác nhau.

Nếu nghiệp vụ cần ảnh chụp nhất quán giữa nhiều truy vấn, chọn isolation/snapshot phù hợp với database và kiểm thử yêu cầu đó. Đồng thời cân nhắc thời gian giữ giao dịch, tài nguyên và tác động concurrency.

Trong MyBatis Spring, transaction manager phải quản lý đúng datasource mà các Mapper sử dụng. Một annotation trên service không ghép các factory/datasource độc lập thành một giao dịch nguyên tử chung.

## 8. Chọn kích thước lô theo ràng buộc thật

Một danh sách `IN` quá lớn có thể gặp:

- Giới hạn số bind parameter hoặc số biểu thức của hệ quản trị/driver.
- SQL và gói tin quá lớn.
- Chi phí parse hoặc lập kế hoạch tăng.
- Độ chọn lọc và kế hoạch khác với tập khóa nhỏ.
- Một lô trả quá nhiều item khiến bộ nhớ và thời gian phản hồi tăng.

Không có một kích thước lô chung cho mọi database. `200` trong ví dụ chỉ là điểm cấu hình minh họa. Cần tính cả tham số cố định như tenant, các phần của khóa ghép và giới hạn của môi trường đang dùng.

Nếu cần xử lý tập khóa rất lớn, cân nhắc cơ chế phù hợp với database như bảng tạm, bảng tham số hoặc array parameter có hỗ trợ tương ứng, rồi đo so sánh. Những cách đó cần SQL và TypeHandler phù hợp, không chỉ thay một con số trong `<foreach>`.

Giới hạn số cha không tự giới hạn số con. Một trang 50 order vẫn có thể chứa một order với hàng trăm nghìn item. Khi kích thước collection không có giới hạn hợp lý, thiết kế endpoint/projection hoặc phân trang con riêng có thể cần thiết hơn việc đổi JOIN sang IN.

## 9. Index và projection ảnh hưởng cả ba cách

Các lựa chọn tải đều cần đường truy cập phù hợp:

```text
Truy vấn trang cha:
    lọc tenant, sắp xếp created_at và id

Truy vấn con:
    lọc tenant và order_id, thường sắp xếp id
```

Các index có tiền tố tương ứng với điều kiện lọc và nhu cầu sắp xếp là ứng viên cần đánh giá bằng kế hoạch thực thi. Không tạo index chỉ từ tên cột trong bài; còn phải xét phân bố dữ liệu, thứ tự cột, các truy vấn khác và chi phí ghi.

Chỉ chọn các cột cần cho response. Một `JOIN` kéo theo cột văn bản lớn không sử dụng có thể rất tốn băng thông; nhiều truy vấn theo lô lấy đúng projection có thể hiệu quả hơn dù có thêm round trip.

Ngược lại, một JOIN có index tốt và chỉ trả một số cột nhỏ có thể nhanh hơn việc tách truy vấn rồi ghép đối tượng. Đo trên dữ liệu đại diện thay vì suy ra kết quả chỉ từ hình thức SQL.

## 10. Khi nào mỗi cách thường phù hợp?

| Tình huống | Hướng ưu tiên để đánh giá | Lý do |
| --- | --- | --- |
| Quan hệ một-một hoặc nhiều-một, cần dùng ngay | JOIN | Thường không tăng số hàng như collection độc lập |
| Một collection nhỏ, số cha nhỏ, payload hẹp | JOIN hoặc tải theo lô | Cân bằng round trip và dữ liệu cha lặp |
| Nhiều collection độc lập | Tải theo lô từng collection | Tránh tích nhân hàng |
| Danh sách cha lớn và mọi collection đều được dùng | Tải theo lô | Giảm nhiều round trip so với N+1 |
| Chỉ thỉnh thoảng truy cập một quan hệ của một đối tượng | Nested select lazy có kiểm soát | Có thể tránh tải dữ liệu không dùng |
| API luôn serialize toàn bộ collection | Tránh dựa vào lazy để tối ưu | Getter có thể kích hoạt toàn bộ truy vấn con |
| Yêu cầu một statement đọc nhất quán và tập kết quả nhỏ | JOIN phù hợp | Hạn chế khoảng cách giữa nhiều lần đọc |
| Collection rất lớn | Projection hoặc phân trang con | Không nên luôn tải toàn bộ bằng bất kỳ cách nào |

Có thể kết hợp: JOIN quan hệ customer nhiều-một, tải items và payments theo lô. Không cần chọn một chiến lược duy nhất cho toàn bộ đồ thị đối tượng.

## 11. Kiểm thử đúng dữ liệu trước khi đo tốc độ

Ba cách chỉ được so sánh như những phương án thay thế khi cùng giữ hợp đồng kết quả:

- Cùng số cha và thứ tự phân trang.
- Không mất item ở cuối trang JOIN.
- Order không có con vẫn hiện diện nếu nghiệp vụ yêu cầu.
- Không có item giả từ cột null của `LEFT JOIN`.
- Không nhân bản child trong collection do khai báo định danh sai.
- Giữ cùng điều kiện tenant và phân quyền ở mọi truy vấn.
- Thứ tự con ổn định nếu API yêu cầu.
- Cùng chính sách khi dữ liệu thay đổi giữa các statement.

Dữ liệu kiểm thử nên có order không có item, một item, nhiều item, giá trị thuộc tính giống nhau nhưng id khác nhau và một trường hợp lệch phân bố có số con rất lớn.

Với JOIN nhiều collection, kiểm tra số phần tử từng collection theo id thay vì chỉ nhìn JSON “có vẻ đúng”. Một response chứa dữ liệu lặp có thể làm benchmark nhanh hoặc chậm theo cách không còn tương đương nghiệp vụ.

## 12. Đo hiệu năng trong đúng luồng sử dụng

Với mỗi phương án, ghi nhận:

| Số đo | Ý nghĩa |
| --- | --- |
| Số statement thực thi thật | Phát hiện N+1 và truy vấn do lazy load |
| Thời gian database và kế hoạch | Chi phí scan, join, sort và số hàng ước lượng/thực tế |
| Hàng JDBC và byte truyền | Nhìn thấy tác động nhân hàng, projection rộng |
| Thời gian Mapper/service | Chi phí ghép đối tượng, handler và logic Java |
| Bộ nhớ, allocation và GC | Tác động kết quả lớn hoặc nhiều đối tượng tạm |
| Thời gian lấy connection | Tránh quy lỗi cho SQL khi pool đang nghẽn |
| Độ trễ theo phân vị | Nhìn thấy trường hợp chậm do order nhiều con hoặc tenant lớn |

Nếu response được serialize, phép đo phải bao gồm thời điểm serializer truy cập các collection. Đo riêng `findPageNested()` rồi dừng trước khi đụng `items` sẽ làm lazy loading trông nhanh nhưng không phản ánh độ trễ của API.

Giữ điều kiện cache, số connection, tải đồng thời, dữ liệu và độ trễ mạng tương đương. Chạy trên database nằm cùng máy có thể che nhược điểm round trip mà môi trường triển khai mới bộc lộ.

Đo cả trang thường và trang có số con bất thường. Giá trị trung bình không đủ khi một nhóm nhỏ đơn hàng tạo ra phần lớn số hàng JOIN hoặc kích thước response.

## 13. Quy trình lựa chọn thực tế

1. Chốt dữ liệu nào thực sự cần trả về, gồm phân trang cha và chính sách collection.
2. Ước lượng số cha, số con và độ rộng cột từ dữ liệu đại diện.
3. Viết một phương án đơn giản giữ đúng hợp đồng, thường là JOIN cho quan hệ nhỏ hoặc tải theo lô cho nhiều collection.
4. Xác nhận resultMap, định danh, null và phân quyền bằng kiểm thử dữ liệu.
5. Đếm truy vấn trong toàn bộ luồng, gồm lazy load và serialize.
6. Đo database, mạng và mapping riêng đủ để biết phần chi phí chính.
7. Điều chỉnh projection, index hoặc kích thước lô dựa trên bằng chứng.
8. Kiểm tra lại concurrency và tính nhất quán trước khi chọn phương án cuối.

JOIN tối ưu số statement, nested select tối ưu sự biểu đạt và khả năng tải khi cần, còn tải theo lô thường cân bằng số round trip với việc tránh lặp dữ liệu cha. Lựa chọn phù hợp là lựa chọn giữ đúng dữ liệu nghiệp vụ và giảm phần chi phí đã được đo trong luồng sử dụng thực tế.