# Thiết kế truy vấn phục vụ đọc theo hình dạng dữ liệu cần dùng

Một màn hình danh sách đơn hàng có thể chỉ cần mã đơn, tên khách hàng, tổng tiền và trạng thái. Trang chi tiết lại cần các dòng hàng. Báo cáo theo ngày cần các giá trị tổng hợp. Cả ba cùng đọc dữ liệu đơn hàng nhưng không có cùng hình dạng kết quả.

Với MyBatis, có thể viết SQL và mapping trực tiếp cho từng nhu cầu đó. Cách tiếp cận hữu ích là bắt đầu từ **dữ liệu nơi sử dụng thực sự cần**, sau đó thiết kế projection, truy vấn và `resultMap` tương ứng, thay vì luôn tải một đối tượng đầy đủ rồi cắt bỏ phần thừa trong Java.

Mục tiêu là làm hợp đồng đọc rõ ràng, tránh truy vấn thừa và giữ được khả năng giải thích dữ liệu, phân trang và chi phí SQL.

## 1. “Hình dạng dữ liệu” bao gồm những gì?

Hình dạng không chỉ là danh sách field của DTO. Nó còn bao gồm:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Trường dữ liệu | Nơi sử dụng cần chính xác những giá trị nào? |
| Kiểu và null | Giá trị có thể vắng mặt không, dùng kiểu Java nào? |
| Đơn vị một kết quả | Một phần tử đại diện đơn hàng, dòng hàng hay nhóm thống kê? |
| Quan hệ | Kết quả phẳng hay có collection lồng nhau? |
| Thứ tự | Sắp xếp theo tiêu chí nào, có khóa phá hòa không? |
| Phạm vi | Thuộc tenant, người dùng hoặc nhóm quyền nào? |
| Kích thước | Một hàng, một trang hay một luồng dữ liệu lớn? |
| Ngữ nghĩa | Tên khách hiện tại hay tên chụp tại lúc đặt hàng? Tổng tiền nào? |

Ví dụ hợp đồng cho danh sách:

```text
Mỗi phần tử = một đơn hàng.
Trả: id, mã đơn, tên khách hiện tại, số tiền phải trả, trạng thái, thời điểm tạo.
Có thể thiếu tên khách nếu quan hệ không còn hiển thị được theo chính sách.
Chỉ lấy đơn thuộc tenant đã xác thực.
Sắp xếp mới nhất trước; nếu trùng thời điểm thì id lớn hơn trước.
Tối đa một trang có kích thước đã kiểm soát.
```

Một hợp đồng như vậy giúp phát hiện lỗi sớm hơn câu mô tả “lấy danh sách Order”.

## 2. Phân biệt mô hình đọc và mô hình ghi

Mô hình ghi thường phục vụ kiểm tra invariant và thay đổi trạng thái nghiệp vụ. Mô hình đọc phục vụ trình bày, tìm kiếm hoặc tổng hợp dữ liệu.

| Nhu cầu | Kiểu dữ liệu có thể phù hợp |
|---|---|
| Đổi trạng thái đơn theo quy tắc nghiệp vụ | Mô hình và command phục vụ thao tác ghi |
| Hiển thị một dòng danh sách | `OrderListRow` |
| Hiển thị chi tiết kèm dòng hàng | `OrderDetailView` |
| Báo cáo tổng theo trạng thái | `OrderStatusSummary` |
| Xuất dữ liệu từng dòng | `OrderExportRow` |

Không bắt buộc mô hình đọc phải có cùng field, constructor hoặc cấu trúc quan hệ với entity dùng cho ghi. Một DTO chỉ đọc có thể chứa cột từ nhiều bảng hoặc giá trị tính toán, miễn là hợp đồng của nó rõ.

Việc tách DTO và mapper đọc không bắt buộc có database riêng, hệ thống sự kiện hoặc một kiến trúc CQRS đầy đủ. Có thể bắt đầu trong cùng ứng dụng và cùng database, chỉ tách trách nhiệm ở mã nguồn và truy vấn.

## 3. Tổ chức mã theo nhóm nhu cầu đọc

Một cách tổ chức đơn giản theo tính năng:

```text
order/
  command/
    OrderCommandService
    ...
  query/
    OrderReadService
    OrderSearchCriteria
    OrderListRow
    OrderDetailView
    OrderStatusSummary
  persistence/
    OrderQueryMapper
    OrderQueryMapper.xml
```

Đây là ví dụ, không phải cấu trúc bắt buộc. Điều quan trọng là người sửa màn hình hoặc truy vấn biết tìm projection, mapper và mapping ở đâu.

Có thể tách mapper đọc theo nhóm chức năng khi một mapper trở nên quá lớn. Không cần một mapper cho mỗi DTO rất nhỏ, cũng không nên gom mọi truy vấn toàn hệ thống vào `CommonQueryMapper`.

Tên phương thức nên mô tả kết quả hoặc use case:

```java
List<OrderListRow> searchOrders(...);
OrderDetailView findOrderDetail(...);
List<OrderStatusSummary> summarizeOrdersByStatus(...);
```

Tên như `selectAllData` hoặc `queryGeneric` che mất hình dạng và phạm vi của lời gọi.

Service đọc phụ trách kiểm tra đầu vào, giới hạn kích thước trang, lấy ngữ cảnh quyền hợp lệ và ghép kết quả khi cần. Mapper phụ trách SQL và mapping. Không đưa quy tắc quyền chỉ vào controller rồi để cùng mapper được gọi từ các đường khác mà thiếu phạm vi cần thiết.

## 4. Ví dụ danh sách: bắt đầu từ projection nhỏ

Giả sử sử dụng Java 17 trở lên, có thể biểu diễn một dòng danh sách bằng record:

```java
package example.order.query;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderListRow(
    Long id,
    String orderCode,
    String customerName,
    BigDecimal payableAmount,
    String status,
    LocalDateTime createdAt
) {
}
```

Ví dụ này giả định `created_at` là giá trị thời gian phù hợp với `LocalDateTime` theo quy ước dữ liệu của ứng dụng. Trong hệ thống thật, cần xác định rõ ý nghĩa múi giờ và chọn kiểu SQL/Java tương ứng; không tự coi `LocalDateTime` là một thời điểm UTC.

Dùng `BigDecimal` cho giá trị tiền có quy tắc thập phân. Không chuyển tiền sang `double` chỉ để thuận tiện cho một bảng hiển thị.

`status` ở đây là chuỗi để ví dụ tập trung vào truy vấn. Nếu dùng enum hoặc kiểu nghiệp vụ, cần TypeHandler và chính sách xử lý giá trị database không được nhận diện phù hợp.

Với Java hoặc quy ước dự án không dùng record, có thể dùng class bất biến có constructor hoặc JavaBean có getter/setter. Hình dạng dữ liệu vẫn giữ nguyên.

## 5. Mapping constructor tường minh

Có thể ánh xạ record bằng constructor có các đối số tương ứng:

```xml
<resultMap id="orderListRowMap"
           type="example.order.query.OrderListRow"
           autoMapping="false">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="order_code" javaType="java.lang.String"/>
    <arg column="customer_name" javaType="java.lang.String"/>
    <arg column="payable_amount" javaType="java.math.BigDecimal"/>
    <arg column="status" javaType="java.lang.String"/>
    <arg column="created_at" javaType="java.time.LocalDateTime"/>
  </constructor>
</resultMap>
```

Mapping này diễn đạt thứ tự và kiểu constructor thay vì phụ thuộc ngầm vào việc tự suy luận. Phải giữ constructor và `javaType` tương thích; primitive và wrapper là các kiểu reflection khác nhau.

Alias SQL cũng cần rõ. Nếu hai bảng đều có cột `id`, đừng trả hai cột cùng nhãn rồi hy vọng mapper tự chọn đúng.

`autoMapping="false"` hữu ích khi muốn hợp đồng projection được khai báo đầy đủ. Nó không phải yêu cầu bắt buộc cho mọi mapper, nhưng giúp tránh việc một cột mới vô tình được gán vào thuộc tính ngoài dự kiến.

## 6. Truy vấn danh sách chỉ lấy các cột cần dùng

Các ví dụ phân trang sau dùng cú pháp `LIMIT`/`OFFSET` phù hợp với PostgreSQL. Khi dùng vendor khác, cần điều chỉnh phần cú pháp và kiểm tra kế hoạch truy vấn tương ứng.

```xml
<sql id="orderSearchPredicate">
  <where>
    o.tenant_id = #{tenantId}
    <if test="status != null and status != ''">
      AND o.status = #{status}
    </if>
    <if test="customerName != null and customerName != ''">
      AND c.display_name LIKE CONCAT('%', #{customerName}, '%')
    </if>
  </where>
</sql>

<select id="searchOrders" resultMap="orderListRowMap">
  SELECT
    o.id,
    o.order_code,
    c.display_name AS customer_name,
    o.payable_amount,
    o.status,
    o.created_at
  FROM purchase_order o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  <include refid="orderSearchPredicate"/>
  ORDER BY o.created_at DESC, o.id DESC
  LIMIT #{limit}
  OFFSET #{offset}
</select>
```

Mapper tương ứng có thể là:

```java
public interface OrderQueryMapper {
    List<OrderListRow> searchOrders(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("customerName") String customerName,
        @Param("limit") int limit,
        @Param("offset") long offset
    );
}
```

Ví dụ giả định cặp `(tenant_id, id)` của khách hàng là duy nhất, nên join không làm một đơn hàng thành nhiều dòng. `LEFT JOIN` giữ đơn hàng khi không có hàng khách tương ứng; khi có điều kiện lọc tên, những hàng không khớp tên sẽ bị loại theo nghĩa của điều kiện đó.

Cần chọn dữ liệu tên có chủ đích. `c.display_name` là tên hiện tại. Nếu màn hình cần tên tại lúc đặt đơn, thường nên đọc trường snapshot trên đơn hàng nếu mô hình dữ liệu có lưu nó.

`#{...}` bind giá trị qua JDBC. Với tìm kiếm `LIKE`, ký tự `%` và `_` trong đầu vào vẫn có nghĩa wildcard, dù đã bind an toàn. Nếu hợp đồng cần tìm chuỗi literal, phải escape theo quy tắc SQL của vendor và khai báo `ESCAPE` phù hợp.

Không dùng `SELECT *` cho projection chỉ cần sáu cột. Cột tải thừa có thể làm tăng truyền dữ liệu, chuyển đổi JDBC và cấp phát đối tượng, đặc biệt với cột văn bản hoặc JSON lớn.

## 7. Kiểm soát filter và sort như một phần hợp đồng

Service cần kiểm tra:

- `tenantId` lấy từ ngữ cảnh đã xác thực, không tin một giá trị tùy ý từ request.
- `limit` nằm trong khoảng cho phép và không bằng hoặc nhỏ hơn 0.
- `offset` không âm và phép tính offset không tràn số.
- `status` nằm trong tập giá trị được hỗ trợ nếu API quy định như vậy.
- Trường sort và hướng sort được chọn từ danh sách cho phép.

Tên cột và hướng sort không bind bằng placeholder JDBC như một giá trị thông thường. Có thể dùng SQL động chọn các nhánh tĩnh:

```xml
<choose>
  <when test="sort == 'AMOUNT_DESC'">
    ORDER BY o.payable_amount DESC, o.id DESC
  </when>
  <when test="sort == 'OLDEST_FIRST'">
    ORDER BY o.created_at ASC, o.id ASC
  </when>
  <otherwise>
    ORDER BY o.created_at DESC, o.id DESC
  </otherwise>
</choose>
```

Không chèn trực tiếp chuỗi sort do client gửi bằng `${sort}`. Danh sách cho phép cũng giúp API có ngữ nghĩa ổn định và có thể thiết kế index cho những cách sắp xếp thật sự hỗ trợ.

Mỗi sort phải có khóa phá hòa đủ để tạo thứ tự xác định. Chỉ `ORDER BY created_at DESC` chưa xác định vị trí giữa hai đơn có cùng thời điểm.

## 8. Count và trang dữ liệu phải dùng cùng phạm vi

Nếu nơi sử dụng cần tổng số đơn, tạo truy vấn count theo cùng tập điều kiện:

```xml
<select id="countOrders" resultType="long">
  SELECT COUNT(*)
  FROM purchase_order o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  <include refid="orderSearchPredicate"/>
</select>
```

Fragment dùng chung ở đây bao gồm alias `o` và `c`, vì vậy các truy vấn sử dụng phải cung cấp đúng ngữ cảnh alias. Fragment không phải hàm độc lập có thể chèn tùy ý ở mọi nơi.

Count phải đếm đúng đơn vị một phần tử. Nếu query dữ liệu join sang bảng dòng hàng và tạo nhiều dòng cho một đơn, `COUNT(*)` trên join đó đang đếm dòng join, không tự trở thành số đơn hàng.

Không phải màn hình nào cũng cần tổng chính xác. Một API chỉ cần biết còn trang sau có thể lấy `limit + 1` phần tử rồi trả cờ `hasNext`, tránh chi phí count. Khi đó cần kiểm soát kích thước tối đa và chỉ trả số phần tử theo hợp đồng.

Count và dữ liệu thường là hai câu SQL. Khi có ghi đồng thời, chúng có thể nhìn thấy trạng thái khác nhau theo mức cô lập và môi trường chạy. Chỉ thêm `@Transactional` không tự bảo đảm hai statement luôn dùng cùng một snapshot trong mọi database/cấu hình.

Hãy chọn yêu cầu nhất quán phù hợp: tổng mang tính thời điểm để hiển thị, hoặc snapshot đủ nhất quán cho một nghiệp vụ cần chặt hơn. Kiểm thử theo mức cô lập thật thay vì giả định.

## 9. Chi tiết một đối tượng có hình dạng khác danh sách

Trang chi tiết có thể cần:

```text
OrderDetailView
  id
  orderCode
  payableAmount
  items[]
    id
    productName
    quantity
    unitPrice
```

Với một đơn hàng, có thể dùng join và nested result mapping. Ví dụ các view dưới đây được giả định là JavaBean có thuộc tính và collection phù hợp:

```xml
<resultMap id="orderDetailMap"
           type="example.order.query.OrderDetailView"
           autoMapping="false">
  <id property="id" column="order_id"/>
  <result property="orderCode" column="order_code"/>
  <result property="payableAmount" column="payable_amount"/>

  <collection property="items"
              ofType="example.order.query.OrderItemView"
              notNullColumn="item_id">
    <id property="id" column="item_id"/>
    <result property="productName" column="product_name"/>
    <result property="quantity" column="quantity"/>
    <result property="unitPrice" column="unit_price"/>
  </collection>
</resultMap>

<select id="findOrderDetail" resultMap="orderDetailMap">
  SELECT
    o.id AS order_id,
    o.order_code,
    o.payable_amount,
    i.id AS item_id,
    i.product_name_snapshot AS product_name,
    i.quantity,
    i.unit_price
  FROM purchase_order o
  LEFT JOIN order_item i
    ON i.tenant_id = o.tenant_id
   AND i.order_id = o.id
  WHERE o.tenant_id = #{tenantId}
    AND o.id = #{orderId}
  ORDER BY i.line_no, i.id
</select>
```

`<id>` ở cấp parent và child giúp MyBatis nhận diện các đối tượng lặp qua nhiều hàng join. `notNullColumn="item_id"` diễn đạt rằng chỉ có child khi khóa dòng hàng hiện diện, tránh tạo một phần tử giả cho đơn không có item.

Không có nghĩa mọi view bất biến đều dùng được nguyên cách mapping collection này. Nếu dùng record hoặc constructor bất biến cho cấu trúc lồng nhau, cần thiết kế cách dựng kết quả phù hợp thay vì giả định setter/collection mutable vẫn tồn tại.

Một truy vấn join cho chi tiết đơn lẻ không buộc danh sách cũng phải tải toàn bộ items. Hai use case có thể dùng hai mapper method và hai result map riêng.

## 10. Phân trang theo parent trước khi tải children

Sai lầm phổ biến là thêm `LIMIT` trực tiếp vào join một-nhiều:

```sql
SELECT ...
FROM purchase_order o
JOIN order_item i ON i.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
```

Ở đây giới hạn áp dụng cho hàng kết quả join. Nếu một đơn có 20 items, trang có thể chỉ chứa một đơn. Tệ hơn, collection của một đơn có thể bị cắt giữa chừng.

Một cách rõ ràng để trả trang đơn kèm items là:

1. Query các parent thuộc trang theo filter, sort và quyền truy cập.
2. Lấy danh sách ID của các parent đã chọn.
3. Query toàn bộ children cần dùng cho danh sách ID đó bằng một lời gọi theo lô.
4. Ghép children vào parent bằng khóa, đồng thời giữ thứ tự trang ban đầu.

Query children có thể dùng:

```xml
<select id="findItemsForOrders" resultMap="orderItemRowMap">
  SELECT
    i.id,
    i.order_id,
    i.product_name_snapshot AS product_name,
    i.quantity,
    i.unit_price
  FROM order_item i
  WHERE i.tenant_id = #{tenantId}
    AND i.order_id IN
    <foreach collection="orderIds"
             item="orderId"
             open="(" separator="," close=")">
      #{orderId}
    </foreach>
  ORDER BY i.order_id, i.line_no, i.id
</select>
```

`orderItemRowMap` cần giữ `order_id` để service ghép chính xác. Khi trang parent rỗng, service trả ngay và không gọi query children. Không để một danh sách ID rỗng làm biến mất điều kiện `IN` rồi vô tình đọc mọi item của tenant.

Điều kiện tenant vẫn cần ở query children. Các ID phải đến từ tập parent đã được kiểm tra quyền theo thiết kế, không chỉ từ một danh sách client tùy ý gửi.

Cách này thường dùng hai query cho dữ liệu, hoặc ba nếu cần count. Số query không tăng theo số parent như mô hình một query child cho mỗi parent. Với trang lớn hoặc nhiều tham số, vẫn phải xét giới hạn bind và quy tắc chia lô của database/driver.

Một lựa chọn khác là phân trang parent trong CTE/subquery rồi join children. Chọn phương án theo độ rõ ràng, khả năng tối ưu và kết quả đo; điều cần giữ là giới hạn trang áp dụng cho parent, không phải hàng join cuối.

## 11. Tránh N+1 bằng cách đo số query thực tế

Một nested select như “đọc một danh sách đơn, sau đó đọc items cho từng đơn” có thể tạo:

```text
1 query danh sách
+ N query items
```

Lazy loading có thể trì hoãn các query phụ, nhưng khi quá trình serialize hoặc hiển thị truy cập tất cả collection, chi phí vẫn có thể xuất hiện.

Các lựa chọn gồm:

| Nhu cầu | Cách cân nhắc |
|---|---|
| Danh sách chỉ cần tóm tắt | Không tải children |
| Trang cần children cho mọi parent | Query parent rồi query children theo lô, hoặc join sau khi phân trang parent |
| Chi tiết một parent | Join có mapping lồng hoặc một số query tường minh |
| Chỉ một phần nhỏ quan hệ thực sự được truy cập | Cân nhắc tải trì hoãn với vòng đời session và số query đã kiểm chứng |

Một join rất rộng cũng có thể lặp nhiều dữ liệu parent và tạo số hàng lớn. Không mặc định “một query luôn nhanh hơn hai query”. Đo số hàng, lượng dữ liệu truyền và tổng chi phí cho hình dạng đang dùng.

## 12. Đọc tổng hợp cần một projection riêng

Giả sử màn hình thống kê số đơn và tổng số tiền phải trả theo trạng thái. Không cần tải mọi `OrderListRow` rồi cộng trong Java:

```sql
SELECT
    o.status,
    COUNT(*) AS order_count,
    SUM(o.payable_amount) AS payable_total
FROM purchase_order o
WHERE o.tenant_id = #{tenantId}
GROUP BY o.status
ORDER BY o.status;
```

Kết quả có thể ánh xạ vào:

```java
public record OrderStatusSummary(
    String status,
    Long orderCount,
    BigDecimal payableTotal
) {
}
```

Cần thống nhất nghĩa của số tiền: `payable_amount` trong ví dụ là số tiền phải trả theo dữ liệu đơn, không tự có nghĩa doanh thu đã thu hoặc giá trị sau hoàn tiền. Báo cáo tài chính/nghiệp vụ cần công thức và phạm vi trạng thái được xác định riêng.

Khi join order sang items, tổng tiền của parent có thể bị nhân lên theo số dòng hàng. `SUM(DISTINCT payable_amount)` không phải cách sửa chung: hai đơn khác nhau có thể có cùng số tiền và bị gộp sai.

Giải pháp thường là tổng hợp children về đúng một hàng trên mỗi parent trước khi join, dùng `EXISTS` khi chỉ cần kiểm tra sự tồn tại, hoặc tính các tổng ở những tầng query phù hợp.

## 13. Dùng EXISTS khi chỉ cần điều kiện tồn tại

Nếu danh sách cần “các đơn có ít nhất một item của sản phẩm X”, không nhất thiết join items vào tập kết quả:

```sql
SELECT o.id, o.order_code, o.payable_amount
FROM purchase_order o
WHERE o.tenant_id = #{tenantId}
  AND EXISTS (
    SELECT 1
    FROM order_item i
    WHERE i.tenant_id = o.tenant_id
      AND i.order_id = o.id
      AND i.product_id = #{productId}
  )
ORDER BY o.created_at DESC, o.id DESC;
```

`EXISTS` diễn đạt trực tiếp điều kiện tồn tại và giữ đơn vị một hàng là một đơn. Nó tránh phải thêm `DISTINCT` chỉ để loại hàng nhân lên do join dùng cho filter.

Khả năng tối ưu cụ thể vẫn phụ thuộc database, dữ liệu và index. Cách viết đúng nghĩa trước, sau đó kiểm tra query plan ở môi trường phù hợp.

## 14. Offset và keyset phục vụ những hợp đồng khác nhau

Offset tiện khi cần chuyển tới trang theo số. Tuy nhiên, offset lớn có thể làm database phải đi qua nhiều hàng bị bỏ và kết quả giữa các lần gọi dễ dịch chuyển khi có thêm dữ liệu.

Với luồng “xem tiếp các đơn cũ hơn”, có thể dùng keyset theo cặp khóa sort:

```xml
<select id="findNextOrders" resultMap="orderListRowMap">
  SELECT
    o.id,
    o.order_code,
    c.display_name AS customer_name,
    o.payable_amount,
    o.status,
    o.created_at
  FROM purchase_order o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  WHERE o.tenant_id = #{tenantId}
    AND (
      o.created_at &lt; #{cursorCreatedAt}
      OR (
        o.created_at = #{cursorCreatedAt}
        AND o.id &lt; #{cursorId}
      )
    )
  ORDER BY o.created_at DESC, o.id DESC
  LIMIT #{limit}
</select>
```

Ví dụ này là query trang tiếp theo và giả định `created_at` không null. Trang đầu có query không chứa điều kiện cursor hoặc một nhánh động được kiểm tra rõ.

Cursor cần chứa đủ `createdAt` và `id`, đồng thời gắn với filter và sort tương ứng. Không dùng cursor của một bộ lọc để tiếp tục một bộ lọc khác rồi kỳ vọng kết quả đúng nghĩa.

Keyset không tự cung cấp snapshot bất biến qua nhiều request. Nếu khóa sort của hàng cũ thay đổi, vẫn phải xác định hành vi mong muốn. Chọn khóa phù hợp với use case và yêu cầu nhất quán thay vì coi keyset là giải pháp chung cho mọi phân trang.

## 15. Null và giá trị mặc định phải có nghĩa rõ ràng

Một số ví dụ cần quyết định ở tầng query/projection:

| Tình huống | Quyết định cần ghi rõ |
|---|---|
| Không có khách hàng tương ứng | `customerName=null` hay một nhãn trình bày ở tầng giao diện? |
| Không có dòng hàng | Collection rỗng hay null? |
| Không có hàng cho phép tổng | `SUM` trả null có được chuyển thành 0 không? |
| Trạng thái chưa nhận diện | Giữ giá trị, báo lỗi hay dùng một trạng thái dự phòng có chủ đích? |
| Số đếm lớn | Dùng kiểu đủ miền giá trị, thường là `Long` cho count |

`COALESCE` hữu ích khi hợp đồng thật sự định nghĩa giá trị thiếu bằng 0 hoặc một giá trị khác. Không dùng nó để che dữ liệu thiếu mà nghiệp vụ cần phân biệt.

Với `LEFT JOIN`, `COUNT(*)` đếm cả hàng parent còn lại khi child không có. Nếu cần số child thực tế, thường dùng `COUNT(child.id)` với khóa child không null.

Các quy tắc này thuộc hình dạng dữ liệu đọc, nên cần được kiểm tra cùng mapper thay vì để mỗi nơi hiển thị tự suy diễn khác nhau.

## 16. Chỉ lấy ít cột chưa đủ để truy vấn hiệu quả

Projection nhỏ giúp giảm dữ liệu truyền và mapping, nhưng query còn chịu ảnh hưởng bởi filter, join, sort và tập dữ liệu phải xử lý.

Với truy vấn đơn theo tenant, trạng thái và thời gian, có thể cân nhắc index bắt đầu từ các cột phù hợp với mẫu lọc và sắp xếp, chẳng hạn một index liên quan tới:

```text
tenant_id, status, created_at, id
```

Đây là hướng phân tích, không phải index tối ưu mặc định. Khi trạng thái không được lọc, khi độ chọn lọc thay đổi hoặc khi sort khác, kế hoạch có thể khác. Cần xem plan và dữ liệu đại diện trước khi chốt.

Tìm kiếm tên với `LIKE '%...%'` cũng không mặc nhiên dùng hiệu quả một B-tree thông thường. Nếu đây là nhu cầu chính, cần chọn cơ chế tìm kiếm và index phù hợp với database, đồng thời giữ hợp đồng tìm kiếm rõ ràng.

Đo ít nhất:

- Số query cho một use case.
- Số hàng database đọc và số hàng trả về.
- Thời gian database và thời gian mapping/toàn luồng.
- Lượng dữ liệu truyền, bộ nhớ và cấp phát khi kết quả lớn.
- Tác động của cache, kích thước trang và tải đồng thời.

Không dựa vào một truy vấn chạy nhanh trên vài chục hàng để kết luận thiết kế phù hợp với dữ liệu triển khai.

## 17. Giữ hợp đồng đọc riêng với hợp đồng API khi cần

DTO từ mapper có thể đã phù hợp trực tiếp với API đơn giản. Tuy nhiên, không bắt buộc công khai nguyên cấu trúc SQL ra ngoài.

Có thể có bước chuyển từ projection sang response khi cần:

- Định dạng tiền hoặc thời gian theo quy tắc giao diện.
- Ẩn trường nội bộ và giới hạn thông tin được trả cho người dùng.
- Ghép metadata phân trang.
- Giữ ổn định API khi cách query hoặc tên cột thay đổi.

Đừng để mỗi tầng sao chép dữ liệu chỉ vì một quy tắc hình thức. Khi hai kiểu có cùng mục đích và cùng hợp đồng ổn định, có thể dùng chung theo quy ước dự án. Khi trách nhiệm khác nhau, một bước chuyển tường minh giúp tránh phụ thuộc ngoài ý muốn.

Đối tượng chỉ đọc cũng không nên được tái sử dụng làm input cập nhật hàng loạt. Một projection thường thiếu dữ liệu và invariant của thao tác ghi; việc có trường `id` không biến nó thành command hợp lệ.

## 18. Kiểm thử theo hình dạng và số lượng phần tử

Kiểm thử mapper cần đối chiếu nhiều hơn việc một field có giá trị:

| Kịch bản | Điều cần xác nhận |
|---|---|
| Danh sách một-nhiều | Mỗi phần tử vẫn là một parent, không bị nhân bản |
| Hai đơn cùng thời điểm | Sort có khóa phá hòa và trang đúng thứ tự |
| Parent không có child | Không tạo item giả, không làm mất parent ngoài ý định |
| Nhiều child trên một parent | Collection đầy đủ, không bị cắt do LIMIT hàng join |
| Trang rỗng | Không gọi query children mở rộng ngoài ý định |
| Hai tenant có ID gần giống hoặc trùng trong phạm vi riêng | Không đọc chéo parent/child |
| Filter tên/trạng thái | Count và dữ liệu dùng cùng nghĩa điều kiện |
| Giá trị null và tiền thập phân | Kiểu Java và quy tắc mặc định đúng |
| Tổng hợp có join | Không nhân tổng hoặc dùng DISTINCT sai |
| Trang tiếp theo | Cursor dùng đúng cặp khóa và filter |
| Dữ liệu đủ lớn | Không có N+1 hoặc lượng dữ liệu vượt hình dạng cần dùng |

Dữ liệu kiểm thử nên có ít nhất một parent nhiều children hơn kích thước trang thử nghiệm để làm lộ lỗi phân trang trên join. Với count và tổng tiền, dùng nhiều parent có cùng số tiền để phát hiện cách sửa sai bằng `SUM(DISTINCT ...)`.

Nếu dùng query parent rồi query children, kiểm tra thứ tự parent sau khi ghép. `IN (...)` không bảo đảm database trả theo thứ tự ID được truyền vào; cần giữ danh sách parent ban đầu và thêm children theo khóa.

## 19. Những dấu hiệu cần đổi thiết kế truy vấn đọc

| Dấu hiệu | Hướng điều chỉnh |
|---|---|
| Màn hình chỉ dùng vài field nhưng tải cả cây đối tượng | Tạo projection nhỏ cho màn hình |
| DTO có hàng chục field luôn null theo từng API | Tách theo nhóm nhu cầu có hợp đồng khác nhau |
| Số query tăng theo số dòng danh sách | Kiểm tra nested select và thay bằng truy vấn theo lô hoặc hình dạng khác |
| Trang có số parent không ổn định | Kiểm tra LIMIT trên join một-nhiều |
| Count và dữ liệu lệch vì filter khác nhau | Dùng điều kiện cùng nghĩa và kiểm tra join/phạm vi quyền |
| Tổng tiền lớn bất thường | Kiểm tra nhân hàng do join |
| Đổi tên khách làm báo cáo lịch sử đổi theo | Xác định lại dữ liệu hiện tại và dữ liệu snapshot |
| Một mapper phục vụ mọi màn hình bằng nhiều cờ | Tách use case hoặc projection khi hợp đồng đã khác rõ |
| Bộ lọc/sort tùy ý tạo SQL khó kiểm soát | Thu hẹp các lựa chọn được hỗ trợ và bind giá trị đúng cách |

Không cần viết lại toàn bộ lớp truy cập dữ liệu cùng lúc. Có thể bắt đầu từ một use case có chi phí hoặc hợp đồng đang khó hiểu, tạo projection và mapper riêng, rồi đối chiếu hành vi trước khi chuyển nơi sử dụng.

## 20. Nguyên tắc áp dụng

Bắt đầu từ đơn vị một phần tử và những dữ liệu nơi sử dụng cần, sau đó chọn projection, SQL và mapping tương ứng. Danh sách, chi tiết, tổng hợp và xuất dữ liệu có thể dùng những hình dạng khác nhau dù đọc cùng bảng.

Giữ phạm vi quyền, null, thứ tự và phân trang trong hợp đồng đọc. Chỉ tải quan hệ khi use case cần; khi tải theo trang, phân trang parent trước và kiểm tra số query thực tế. MyBatis phát huy lợi thế khi SQL và đối tượng Java cùng diễn đạt một nhu cầu đọc cụ thể, có thể kiểm chứng bằng dữ liệu và kế hoạch truy vấn.