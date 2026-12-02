# Kiểm thử resultMap, JOIN và kết quả có quan hệ lồng nhau

Một hàng SQL không luôn tương ứng một object gốc trong MyBatis. Khi JOIN đơn hàng với dòng hàng và nhãn, database có thể trả nhiều hàng cho cùng một đơn; `resultMap` cần ghép chúng thành một object có association và các collection đúng.

Test chỉ kiểm tra “query không lỗi” hoặc “list có một phần tử” dễ bỏ qua con bị thiếu, dữ liệu bị lặp, association giả ở LEFT JOIN và đối tượng bị ghép nhầm. Cần kiểm chứng hình dạng toàn bộ kết quả: định danh, thuộc tính, số lượng, quan hệ giữa các object và cách truy vấn được thực thi.

## 1. Phân biệt hàng SQL và object graph

Giả sử đơn hàng 100 có hai dòng hàng và hai nhãn:

```text
Order 100
    customer: Customer 10
    items: Item 1001, Item 1002
    tags: Tag 501, Tag 502
```

JOIN đồng thời hai collection có thể tạo bốn hàng:

| order_id | item_id | tag_id |
|---|---|---|
| 100 | 1001 | 501 |
| 100 | 1001 | 502 |
| 100 | 1002 | 501 |
| 100 | 1002 | 502 |

Kết quả Java mong đợi vẫn là một Order, hai Item và hai Tag. Không phải bốn Order, bốn Item hoặc bốn Tag.

```mermaid
flowchart LR
    A[4 hàng JOIN] --> B[resultMap và định danh cha/con]
    B --> C[1 Order]
    C --> D[1 Customer]
    C --> E[2 Item]
    C --> F[2 Tag]
```

Một test tốt cố tình tạo dữ liệu có hiện tượng nhân hàng này thay vì chỉ dùng một cha và một con.

## 2. Hợp đồng graph cần được định nghĩa trước

Ví dụ mô hình trả về:

```text
OrderView
    tenantId: Long
    id: Long
    orderNumber: String
    customer: CustomerView hoặc null
    items: List<ItemView>
    tags: List<TagView>

CustomerView
    id: Long
    name: String

ItemView
    id: Long
    sku: String
    quantity: Integer

TagView
    id: Long
    label: String
```

Các lớp là JavaBean có constructor và getter/setter tương thích MyBatis. `items` và `tags` được khởi tạo thành collection rỗng cho từng instance; `customer` mặc định là null.

Hợp đồng ví dụ:

- Một hàng cha được nhận diện bằng tenant và ID cục bộ.
- Không có customer thì `customer == null`.
- Không có dòng hàng hoặc nhãn thì collection rỗng.
- Các con khác ID phải tồn tại riêng dù thuộc tính khác giống nhau.
- Các hàng lặp do JOIN không tạo bản sao trùng con.
- Thứ tự cha/con được xác định theo SQL nếu API cam kết có thứ tự.

Không nên đòi hỏi hai association trỏ cùng customer ID phải là cùng một Java reference, trừ khi ứng dụng có một hợp đồng riêng như vậy. Bình đẳng dữ liệu và đồng nhất object reference là hai điều khác nhau.

## 3. SQL dùng alias rõ cho từng nhóm cột

Schema minh họa:

```text
orders(tenant_id, id, order_number, customer_id)
customer(tenant_id, id, name)
order_item(tenant_id, id, order_id, sku, quantity)
order_tag(tenant_id, id, order_id, label)
```

SQL:

```xml
<select id="findGraphs" resultMap="orderGraph">
  SELECT
    o.tenant_id AS order_tenant_id,
    o.id AS order_id,
    o.order_number AS order_number,
    c.id AS customer_id,
    c.name AS customer_name,
    i.id AS item_id,
    i.sku AS item_sku,
    i.quantity AS item_quantity,
    t.id AS tag_id,
    t.label AS tag_label
  FROM orders o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  LEFT JOIN order_item i
    ON i.tenant_id = o.tenant_id
   AND i.order_id = o.id
  LEFT JOIN order_tag t
    ON t.tenant_id = o.tenant_id
   AND t.order_id = o.id
  WHERE o.tenant_id = #{tenantId}
  ORDER BY o.tenant_id, o.id, i.id, t.id
</select>
```

Không dùng `SELECT *` cho một graph gồm nhiều bảng có cùng cột `id`, `name` hoặc `status`. Alias tường minh làm hợp đồng giữa SQL và `resultMap` nhìn thấy được và giảm phụ thuộc vào thứ tự/cách driver trả các cột trùng tên.

Điều kiện JOIN có cả tenant và ID vì trong ví dụ ID là cục bộ theo tenant. Nếu chỉ nối `order_id`, dữ liệu con ở tenant khác có thể bị gắn nhầm vào cha dù WHERE của bảng cha đã lọc tenant.

## 4. resultMap dùng định danh và columnPrefix có chủ đích

Các map dưới đây nằm cùng namespace với statement:

```xml
<resultMap id="customer" type="com.example.view.CustomerView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="name" column="name"/>
</resultMap>

<resultMap id="item" type="com.example.view.ItemView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="sku" column="sku"/>
  <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="tag" type="com.example.view.TagView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="label" column="label"/>
</resultMap>

<resultMap id="orderGraph" type="com.example.view.OrderView"
           autoMapping="false">
  <id property="tenantId" column="order_tenant_id"/>
  <id property="id" column="order_id"/>
  <result property="orderNumber" column="order_number"/>

  <association property="customer"
               resultMap="customer"
               columnPrefix="customer_"
               notNullColumn="id"/>

  <collection property="items"
              resultMap="item"
              columnPrefix="item_"
              notNullColumn="id"/>

  <collection property="tags"
              resultMap="tag"
              columnPrefix="tag_"
              notNullColumn="id"/>
</resultMap>
```

### Vai trò của id

`<id>` giúp MyBatis nhận diện các object khi ghép nhiều hàng thành graph. Định danh cha và con cần đúng với mô hình dữ liệu.

Nếu không khai báo `<id>`, MyBatis có thể dùng các mapping khác để tạo khóa ghép; không phải mọi trường hợp đều lập tức sinh bản sao. Nhưng cách dựa vào thuộc tính thông thường có thể tốn hơn và không biểu diễn đúng danh tính nghiệp vụ. Hai con có cùng sku và quantity vẫn có thể là hai hàng khác nhau nếu ID khác.

Khi identity có nhiều thành phần, khai báo các `<id>` cần thiết. Nếu một graph thật sự có thể chứa nhiều tenant với ID cục bộ trùng nhau, chỉ một `<id>` theo order ID có thể không đủ để phân biệt cha. Quyền đọc nhiều tenant vẫn là chính sách riêng, không được cấp chỉ vì resultMap hỗ trợ định danh ghép.

### Vai trò của prefix

Map `item` khai báo các tên cột cục bộ `id`, `sku`, `quantity`. `columnPrefix="item_"` khiến chúng khớp với `item_id`, `item_sku`, `item_quantity` của query ngoài.

`notNullColumn="id"` trong cấu hình này được xét cùng prefix, nghĩa là kiểm tra cột `item_id`. Không tự thêm prefix lần nữa thành một cấu hình yêu cầu `item_item_id`.

Alias và prefix nên được kiểm tra qua kết quả thật, không chỉ bằng việc XML parse thành công.

### Vai trò của notNullColumn

LEFT JOIN có thể tạo hàng mà toàn bộ cột của con đều null. `notNullColumn` xác định dấu hiệu tồn tại của con theo khóa phù hợp, tránh object con giả.

Điều này đặc biệt quan trọng khi SQL có `COALESCE`, giá trị mặc định hoặc biểu thức khiến một cột không phải khóa vẫn non-null dù con không tồn tại. Không dùng một cột hiển thị có thể mặc định thành chuỗi rỗng làm bằng chứng tồn tại của con.

## 5. Fixture phải có khả năng làm lộ sai mapping

Một bộ dữ liệu nhỏ nhưng có chủ đích:

| Tenant | Order | Customer | Item | Tag | Mục đích |
|---|---|---|---|---|---|
| 7 | 100 | 10 | 1001, 1002 | 501, 502 | Nhân hàng giữa hai collection |
| 7 | 101 | 10 | Không có | Không có | Cha vẫn tồn tại khi LEFT JOIN không có con |
| 7 | 102 | Không có | Không có | 503 | Association null nhưng collection khác vẫn có dữ liệu |
| 8 | 100 | 10 | 9001 | 9501 | Phát hiện JOIN thiếu tenant |

Thêm các thuộc tính:

- Item 1001 và 1002 có cùng sku và quantity nhưng khác ID.
- Tag 501 và 502 có thể có cùng label nhưng khác ID nếu schema cho phép.
- Customer 10 của tenant 8 có tên khác customer 10 của tenant 7.
- Item 9001 và Tag 9501 có dữ liệu dễ nhận biết là ngoài tenant 7.

Nếu schema cấm hai tag có cùng label trong một đơn, không tạo dữ liệu vi phạm chỉ để test. Có thể dùng hai con bằng nhau ở những thuộc tính khác được phép, hoặc tập trung vào trường hợp item phù hợp ràng buộc thật.

Query tenant 7 trong cấu trúc này trả ba Order. Với các quan hệ đúng, các hàng JOIN của tenant 7 gồm bốn hàng cho Order 100 và một hàng cho mỗi Order 101, 102. Số hàng SQL và số object gốc khác nhau có chủ ý.

## 6. Assert toàn bộ quan hệ quan trọng

Một test JUnit 5 cho integration fixture đã chuẩn bị dữ liệu:

```java
@Test
void mapsJoinedRowsIntoTheExpectedOrderGraphs() {
    List<OrderView> orders = mapper.findGraphs(7L);

    assertEquals(3, orders.size());
    assertEquals(
        List.of(100L, 101L, 102L),
        orders.stream().map(OrderView::getId).toList()
    );

    OrderView first = orders.get(0);
    assertEquals(Long.valueOf(7L), first.getTenantId());
    assertNotNull(first.getCustomer());
    assertEquals(Long.valueOf(10L), first.getCustomer().getId());
    assertEquals("Customer A", first.getCustomer().getName());

    assertEquals(2, first.getItems().size());
    assertEquals(
        List.of(1001L, 1002L),
        first.getItems().stream().map(ItemView::getId).toList()
    );
    assertEquals("SAME-SKU", first.getItems().get(0).getSku());
    assertEquals("SAME-SKU", first.getItems().get(1).getSku());

    assertEquals(2, first.getTags().size());
    assertEquals(
        List.of(501L, 502L),
        first.getTags().stream().map(TagView::getId).toList()
    );

    OrderView withoutChildren = orders.get(1);
    assertNotNull(withoutChildren.getCustomer());
    assertTrue(withoutChildren.getItems().isEmpty());
    assertTrue(withoutChildren.getTags().isEmpty());

    OrderView withoutCustomer = orders.get(2);
    assertNull(withoutCustomer.getCustomer());
    assertTrue(withoutCustomer.getItems().isEmpty());
    assertEquals(
        List.of(503L),
        withoutCustomer.getTags().stream().map(TagView::getId).toList()
    );
}
```

Ví dụ dùng Java 17 cho `Stream.toList()`. Kiểu DTO và fixture phải có đúng các tên và giá trị đã nêu.

Các assertion này kiểm tra nhiều loại lỗi cùng phát sinh từ một hợp đồng graph:

- Sai số lượng cha.
- Mất con có thuộc tính bằng nhau.
- Lặp con vì nhân hàng JOIN.
- Association không tồn tại lại thành object rỗng.
- Cha không có con bị loại khỏi kết quả.
- Dữ liệu tenant khác lọt vào graph.
- Thứ tự không còn theo hợp đồng.

Nếu API không cam kết thứ tự, có thể so sánh theo tập hoặc map theo ID. Không phụ thuộc vào thứ tự tình cờ của database khi query chưa có ORDER BY.

## 7. LEFT JOIN có thể bị biến nghĩa bởi WHERE

Giả sử muốn giữ mọi đơn, kể cả đơn không có item. Câu:

```sql
LEFT JOIN order_item i ON ...
WHERE i.active = TRUE
```

có thể loại các hàng không có item vì điều kiện ở WHERE không đúng cho giá trị null của phía JOIN.

Nếu ý định là chỉ đưa item active vào collection nhưng vẫn giữ cha, điều kiện có thể cần nằm trong ON theo hợp đồng cụ thể:

```sql
LEFT JOIN order_item i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.id
 AND i.active = TRUE
```

Test có cha không có con và cha chỉ có con không thỏa bộ lọc giúp phát hiện khác biệt đó. Không chỉ assert danh sách item của một cha đang có nhiều item hợp lệ.

Association tùy chọn cũng cần các test tương tự. Một fixture mọi đơn đều có customer không phát hiện được việc vô tình đổi LEFT JOIN thành INNER JOIN.

## 8. Hai collection và định danh không đầy đủ

Với hai collection, dữ liệu vật lý có thể tăng theo tích số lượng con. Các vấn đề thường gặp:

| Sai lệch | Biểu hiện có thể thấy | Fixture cần có |
|---|---|---|
| Không nhận diện con đúng | Collection có bản sao lặp hoặc ghép mất hàng | Hai collection cùng nhiều phần tử |
| Dùng thuộc tính hiển thị làm identity | Hai con khác ID bị nhập thành một | Hai con có cùng các thuộc tính hiển thị |
| Sai alias/prefix | ID hoặc field con null/sai | Các bảng có cột trùng tên với giá trị khác nhau |
| Sai JOIN | Con thuộc cha/tenant khác xuất hiện | ID cục bộ trùng và dữ liệu ngoài phạm vi |
| Thiếu id cha cần thiết | Các cha bị ghép hoặc tách không đúng | Các thành phần định danh có thể trùng ở phạm vi khác |

Đừng chỉ dùng collection kiểu Set để che dữ liệu lặp. Nếu SQL hoặc mapping đang ghép sai, đổi cấu trúc collection có thể làm mất dấu hiệu mà không giải quyết nguyên nhân.

`<id>` trong `resultMap` cũng không phải ràng buộc duy nhất ở database. Schema vẫn cần các khóa và constraint phù hợp; test graph không thay thế kiểm tra toàn vẹn dữ liệu.

## 9. Phân trang trên hàng JOIN có thể cắt mất collection

Nếu thêm `LIMIT 2` vào query đang JOIN Order 100 với hai item và hai tag, database giới hạn hàng kết quả JOIN, không tự hiểu cần hai Order hoàn chỉnh.

Một trang có thể chứa một cha với collection bị cắt. Thậm chí số cha trả về có thể ít hơn kích thước trang mà người dùng mong đợi.

Cần test khi:

- Cha đầu tiên có nhiều con hơn số hàng được giới hạn.
- Một cha nằm sát ranh giới trang.
- Có hai collection gây nhân hàng.
- Query count cần đếm cha, không đếm hàng JOIN.

Các thiết kế thường gặp là phân trang cha trước rồi tải dữ liệu con, hoặc giới hạn tập cha trong subquery/CTE phù hợp trước khi JOIN. Lựa chọn phụ thuộc database và use case.

Không chỉ kiểm tra `orders.size()` của trang. Phải xác nhận các collection của từng cha đầy đủ theo hợp đồng. Một trang trả đúng một cha nhưng thiếu một nửa item vẫn là kết quả sai.

Nếu dùng `RowBounds` hoặc plugin phân trang với nested result, cần kiểm tra cấu hình và giới hạn của đường đó thay vì suy luận từ một query không có quan hệ.

## 10. resultOrdered chỉ phù hợp khi thứ tự hàng đáp ứng giả định

MyBatis có tùy chọn `resultOrdered` cho một số cách xử lý nested results. Nó dựa vào giả định các hàng của một object gốc được nhóm liên tiếp theo thứ tự phù hợp.

Nếu dùng tùy chọn này để quản lý bộ nhớ hoặc vòng đời xử lý, query cần bảo đảm nhóm hàng cha đúng. Một ORDER BY chủ yếu theo thuộc tính con có thể làm các hàng của cùng cha xuất hiện tách rời.

Test nên tạo dữ liệu khiến thứ tự của nhiều cha và con dễ xen kẽ, rồi xác nhận graph vẫn đúng theo cấu hình. Không bật một tùy chọn tối ưu chỉ vì tên gọi gợi ý nó sẽ tự sắp xếp dữ liệu.

`<id>` nhận diện đối tượng; nó không tự tạo ORDER BY. `resultOrdered` cũng không thay thế SQL sắp xếp.

## 11. Nested result và nested select cần chiến lược kiểm thử khác

### Nested result từ JOIN

Dữ liệu được lấy trong result set của query JOIN, rồi ghép bằng association/collection như ví dụ. Test tập trung vào alias, identity, null, cardinality và ranh giới phân trang.

### Nested select

Một association hoặc collection có thể dùng một statement khác để lấy dữ liệu. Khi đó ngoài graph cần kiểm tra:

- Tham số nào được truyền sang statement con.
- Tenant hoặc thành phần khóa ghép có được giữ không.
- Số lần truy vấn thực tế.
- Session và transaction còn phù hợp khi dữ liệu được tải không.
- Cache ảnh hưởng thế nào đến số lượt truy cập.

Một danh sách cha có thể gây thêm nhiều truy vấn, thường được gọi là vấn đề N+1. Tuy nhiên, số câu không luôn bằng một cộng số cha: local cache, khóa lặp lại và cấu hình tải có thể làm số thực tế khác. Hãy đo và đặt kỳ vọng dựa trên hợp đồng đã thiết kế.

### Lazy loading

Test trả về graph rồi không bao giờ truy cập association lazy chưa chứng minh dữ liệu con có thể dùng đúng ở luồng thực tế.

Cần chủ động xác định thời điểm truy cập:

```text
Lấy danh sách cha
    → truy cập collection/association
    → chuyển DTO hoặc serialize theo luồng ứng dụng
    → đóng tài nguyên theo hợp đồng.
```

Một số lời gọi như `toString`, kiểm tra equality hoặc serializer có thể kích hoạt tải tùy cấu hình. Đo số query trước và sau các bước này để biết công việc thực sự xảy ra ở đâu.

Không mặc định mọi lazy access ngoài transaction đều chắc chắn lỗi hoặc chắc chắn an toàn. Cần kiểm tra cơ chế của phiên bản/cấu hình đang dùng và tính nhất quán dữ liệu mà use case yêu cầu.

## 12. Đếm truy vấn ở đúng tầng

Nếu mục tiêu là số câu JDBC thật, nên quan sát ở datasource/JDBC hoặc một cơ chế kiểm thử phù hợp. Đếm số lần `Executor.query(...)` không luôn bằng số SQL gửi database vì cache hoặc đường gọi nội bộ.

Một số điểm cần giữ:

- Reset bộ đếm trước phần hành vi cần đo, sau khi fixture đã được tạo.
- Không tính các câu migration hoặc dọn dữ liệu vào số query của use case.
- Phân biệt query chính với nested query và công việc do serializer kích hoạt.
- Không ghi toàn bộ tham số nhạy cảm chỉ để đếm.
- Xác định cấu hình cache trong test, không để kết quả phụ thuộc thứ tự các test.

Test hiệu năng ở mức query count giúp phát hiện N+1, nhưng không chứng minh một JOIN lớn là nhanh. Hai collection có cardinality lớn vẫn có thể tạo rất nhiều hàng dù chỉ dùng một SQL statement.

## 13. Các nhánh mapping khác cần fixture riêng

Nếu `resultMap` có thêm constructor mapping, discriminator hoặc kiểu dữ liệu đặc biệt, hãy kiểm tra các nhánh đó theo hợp đồng:

- Constructor nhận đúng cột, kiểu và nullability.
- Mỗi giá trị discriminator tạo đúng kiểu hoặc cấu trúc.
- Mã enum và `TypeHandler` của con được áp dụng đúng.
- Một trường có thể null không biến thành giá trị mặc định ngoài ý muốn.
- Alias khi map cùng một loại đối tượng ở hai vai trò không bị tráo.

Ví dụ một đơn có `billingAddress` và `shippingAddress` cùng kiểu Java cần hai prefix riêng. Fixture nên làm hai địa chỉ khác nhau; nếu dùng cùng nội dung, test có thể không phát hiện bị tráo mapping.

Đối với dữ liệu tổng hợp, kiểm tra kiểu của COUNT/SUM và giá trị null khi không có dữ liệu. Một alias đúng nhưng kiểu Java không đủ lớn vẫn là lỗi mapping.

## 14. Tổ chức test để đọc được nguyên nhân thất bại

Có thể chia theo các hợp đồng:

```text
OrderGraphMapperTest
    → alias và thuộc tính cơ bản
    → một cha nhiều con
    → hai collection nhân hàng
    → không có association/collection
    → tenant và khóa ghép
    → thứ tự và phân trang

OrderLazyLoadingTest
    → thời điểm tải
    → số truy vấn
    → vòng đời session/transaction
```

Không cần tách mỗi assertion thành một test riêng nếu chúng cùng chứng minh một graph có ý nghĩa. Ngược lại, một test khổng lồ bao mọi chế độ eager, lazy, cache và phân trang có thể khó xác định lỗi.

Fixture nên nhỏ, có tên và ID dễ hiểu, đồng thời tuân theo constraint thật. Database đích hoặc một môi trường đủ tương ứng giúp kiểm tra alias, kiểu JDBC và cú pháp query chính xác hơn một mock Mapper.

## 15. Tiêu chí đánh giá một test graph

Một test có chiều sâu cần trả lời:

1. Có đúng những cha mong đợi không?
2. Mỗi cha có đúng association và tập con theo ID không?
3. Con khác identity nhưng giống thuộc tính có bị nhập nhầm không?
4. Hàng lặp do JOIN có tạo bản sao không?
5. LEFT JOIN không có dữ liệu tạo null/collection rỗng đúng hợp đồng không?
6. Thứ tự, tenant, phân trang và số query có được bảo đảm theo thiết kế không?

`resultMap` là hợp đồng chuyển từ tập hàng quan hệ sang cấu trúc Java. Kiểm thử hợp đồng đó cần dữ liệu có nhiều cha, nhiều con, giá trị trùng và quan hệ vắng mặt có chủ ý, để kết quả đúng được chứng minh bằng graph thực tế thay vì chỉ bằng việc câu SQL chạy thành công.