# Ánh xạ quan hệ bằng @One và @Many

Một dòng kết quả SQL thường chỉ chứa các giá trị vô hướng, nhưng đối tượng Java có thể chứa đối tượng khác hoặc một danh sách. Ví dụ, chi tiết đơn hàng có một khách hàng và nhiều dòng hàng. Với Mapper dùng annotation, MyBatis cho phép mô tả những thuộc tính này qua `@Result(one = @One(...))` và `@Result(many = @Many(...))`.

Cách triển khai nền tảng trong bài là **nested select**: đọc bản ghi cha, lấy một hoặc nhiều giá trị cột của bản ghi đó làm tham số, rồi thực thi statement khác để nạp thuộc tính liên quan. Người viết Mapper vẫn chủ động quyết định SQL, thời điểm tải dữ liệu và chi phí truy vấn.

## 1. Phân biệt quan hệ trong cơ sở dữ liệu với hình dạng thuộc tính Java

Giả sử có ba bảng:

```text
customer
  id          khóa chính
  name

purchase_order
  id          khóa chính
  customer_id khóa ngoại tới customer.id
  status

order_line
  id          khóa chính
  order_id    khóa ngoại tới purchase_order.id
  sku
  quantity
```

Hình dạng cần trả về:

```text
OrderDetail
  id
  status
  customer: Customer
  lines: List<OrderLine>
```

| Thuộc tính | Hình dạng Java | Annotation quan hệ |
|---|---|---|
| `customer` | Một đối tượng `Customer` | `@One` |
| `lines` | Một collection các `OrderLine` | `@Many` |

Một đơn hàng có một khách hàng theo hướng nhìn của `OrderDetail`, nhưng nhiều đơn hàng có thể cùng tham chiếu một khách hàng. Vì thế, `@One` không có nghĩa schema bắt buộc là quan hệ một-một. Nó diễn đạt rằng **thuộc tính đang ánh xạ nhận một đối tượng**. Tương tự, `@Many` diễn đạt thuộc tính collection, không tự tạo ràng buộc khóa ngoại hay bảng liên kết.

Hai annotation này phục vụ đọc kết quả. Chúng không tự cascade `INSERT`, `UPDATE`, `DELETE`, không tự lưu các dòng hàng khi ứng dụng sửa danh sách, và không thay thế các statement ghi mà Mapper cần khai báo.

## 2. Chuẩn bị các lớp nhận kết quả

Các lớp dưới đây đặt trong package `com.example.orders`. Ví dụ dùng JavaBean có constructor không tham số cùng getter/setter để tập trung vào quan hệ. `OrderDetail` không khai báo `final`, thuận tiện nếu sau này đổi sang lazy loading dựa trên proxy.

```java
package com.example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderDetail {
    private Long id;
    private String status;
    private Customer customer;
    private List<OrderLine> lines = new ArrayList<>();

    public OrderDetail() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }
    public List<OrderLine> getLines() { return lines; }
    public void setLines(List<OrderLine> lines) { this.lines = lines; }
}
```

```java
package com.example.orders;

public class Customer {
    private Long id;
    private String name;

    public Customer() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

```java
package com.example.orders;

public class OrderLine {
    private Long id;
    private Long orderId;
    private String sku;
    private Integer quantity;

    public OrderLine() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getOrderId() { return orderId; }
    public void setOrderId(Long orderId) { this.orderId = orderId; }
    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

Tên `lines`, kiểu `List<OrderLine>` và getter/setter của nó phải thống nhất với thuộc tính trong `@Result`. Annotation không tự tạo ra một thuộc tính còn thiếu trong mô hình Java.

## 3. Khai báo các statement nạp dữ liệu liên quan

Mapper khách hàng:

```java
package com.example.orders;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select("SELECT id, name FROM customer WHERE id = #{customerId}")
    Customer findById(@Param("customerId") Long customerId);
}
```

Mapper dòng hàng:

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface OrderLineMapper {
    @Select({
        "SELECT id, order_id, sku, quantity",
        "FROM order_line",
        "WHERE order_id = #{orderId}",
        "ORDER BY id"
    })
    @Results(id = "orderLineMap", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(column = "order_id", property = "orderId"),
        @Result(column = "sku", property = "sku"),
        @Result(column = "quantity", property = "quantity")
    })
    List<OrderLine> findByOrderId(@Param("orderId") Long orderId);
}
```

`ORDER BY id` quyết định thứ tự các phần tử trả về. Một collection không tự có thứ tự ổn định nếu SQL không quy định thứ tự.

Cả ba Mapper trong bài phải được đăng ký với MyBatis. Với MyBatis thuần, có thể đăng ký từng interface vào `Configuration`; với Spring Boot, có thể dùng cơ chế quét Mapper thích hợp, chẳng hạn `@MapperScan` cho package chứa chúng. Chỉ có một chuỗi tên statement trong `@One` không đồng nghĩa Mapper chứa statement đó đã được đăng ký.

## 4. Gắn @One và @Many vào kết quả của đơn hàng

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Many;
import org.apache.ibatis.annotations.One;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.FetchType;

public interface OrderMapper {
    @Select({
        "SELECT id, customer_id, status",
        "FROM purchase_order",
        "WHERE id = #{orderId}"
    })
    @Results(id = "orderDetailMap", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(column = "status", property = "status"),
        @Result(
            column = "customer_id",
            property = "customer",
            one = @One(
                select = "com.example.orders.CustomerMapper.findById",
                fetchType = FetchType.EAGER
            )
        ),
        @Result(
            column = "id",
            property = "lines",
            many = @Many(
                select = "com.example.orders.OrderLineMapper.findByOrderId",
                fetchType = FetchType.EAGER
            )
        )
    })
    OrderDetail findById(@Param("orderId") Long orderId);

    @Select({
        "SELECT id, customer_id, status",
        "FROM purchase_order",
        "WHERE status = #{status}",
        "ORDER BY id"
    })
    @ResultMap("orderDetailMap")
    List<OrderDetail> findByStatus(@Param("status") String status);
}
```

Cách đọc cấu hình `customer`:

1. Đọc cột `customer_id` từ dòng đơn hàng.
2. Dùng giá trị cột làm tham số cho mapped statement `CustomerMapper.findById`.
3. Chuyển kết quả statement đó thành đối tượng `Customer`.
4. Gán đối tượng vào thuộc tính `customer` của `OrderDetail`.

Cách đọc cấu hình `lines` tương tự, nhưng lấy cột `id` của đơn hàng và nhận một danh sách từ statement `OrderLineMapper.findByOrderId`.

| Thành phần | Ý nghĩa |
|---|---|
| `column` | Cột hoặc alias trong kết quả của truy vấn cha dùng để cung cấp đầu vào |
| `property` | Thuộc tính nhận kết quả trong đối tượng cha |
| `select` | ID của mapped statement thực hiện nested select |
| `fetchType` | Chính sách tải sớm hoặc tải lười của quan hệ |
| `@Results(id = ...)` | Đặt tên cho bộ ánh xạ kết quả để có thể tái sử dụng |
| `@ResultMap(...)` | Dùng lại bộ ánh xạ đã được khai báo |

`column` không phải tên tham số của truy vấn con. Ví dụ cột `customer_id` của truy vấn cha vẫn có thể cấp giá trị cho placeholder `#{customerId}` của truy vấn con. Với một giá trị scalar được truyền vào, MyBatis bind giá trị đó theo cơ chế tham số đơn.

`select` trỏ tới mapped statement, không phải một lời gọi Java mà ứng dụng tự thực hiện trên Mapper con. Viết ID đầy đủ theo namespace giúp tránh nhầm khi nhiều Mapper có cùng tên phương thức. Xem [Java API về @One và @Many](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

`@One` và `@Many` được đặt bên trong `@Result`. Chúng không phải annotation độc lập gắn lên field `customer` hay field `lines`. Cũng không cấu hình đồng thời `one` và `many` cho cùng một `@Result`.

## 5. Quan sát SQL thực sự được thực thi

Giả sử đơn hàng `1000` thuộc khách hàng `100` và có hai dòng hàng. Với cấu hình `EAGER`, khi gọi:

```java
OrderDetail detail = orderMapper.findById(1000L);
```

Luồng truy vấn có thể quan sát ở mức khái niệm:

```sql
-- Truy vấn cha, tham số 1000
SELECT id, customer_id, status
FROM purchase_order
WHERE id = ?;

-- Quan hệ customer, tham số 100
SELECT id, name
FROM customer
WHERE id = ?;

-- Quan hệ lines, tham số 1000
SELECT id, order_id, sku, quantity
FROM order_line
WHERE order_id = ?
ORDER BY id;
```

Trong trường hợp không được đáp ứng từ cache, đây là ba lần thực thi truy vấn. `@One` và `@Many` không tự biến ba statement thành một câu `JOIN`.

Những trường hợp biên cần thống nhất:

- Không có đơn hàng: phương thức trả một đối tượng không tạo ra `OrderDetail` giả để chứa các quan hệ; kết quả thông thường là `null`.
- Có đơn hàng nhưng không có dòng hàng: nested select collection trả danh sách rỗng.
- `customer_id` là SQL `NULL`: với khóa đơn này, MyBatis không có giá trị để nạp khách hàng; thuộc tính mặc định là `null` trong lớp ví dụ.
- Có khóa khách hàng nhưng truy vấn không tìm thấy: không có đối tượng khách hàng phù hợp; ứng dụng cần quyết định đó là dữ liệu hợp lệ hay lỗi toàn vẹn.
- Statement dùng cho `@One` trả nhiều bản ghi cho một giá trị khóa: không được âm thầm coi là lấy bản ghi đầu tiên; cần sửa điều kiện hoặc ràng buộc dữ liệu để bảo đảm kết quả đơn.

Điều kiện và constraint trong cơ sở dữ liệu vẫn là nền tảng để giữ đúng quan hệ. Một annotation khai báo một đối tượng không tự làm cho dữ liệu truy vấn trở nên duy nhất.

## 6. Chọn EAGER, LAZY hay DEFAULT

| FetchType | Hành vi mong đợi với nested select |
|---|---|
| `EAGER` | Nạp quan hệ trong quá trình dựng kết quả cha |
| `LAZY` | Trì hoãn nạp đến khi quan hệ được truy cập hoặc một trigger tải được kích hoạt |
| `DEFAULT` | Dựa vào cấu hình lazy loading chung của MyBatis |

Mặc định của thuộc tính annotation là `FetchType.DEFAULT`. Có thể thay từng quan hệ trong ví dụ thành:

```java
one = @One(
    select = "com.example.orders.CustomerMapper.findById",
    fetchType = FetchType.LAZY
)
```

```java
many = @Many(
    select = "com.example.orders.OrderLineMapper.findByOrderId",
    fetchType = FetchType.LAZY
)
```

Cấu hình chung cần được hiểu khi đánh giá hành vi:

```xml
<settings>
    <setting name="lazyLoadingEnabled" value="true"/>
    <setting name="aggressiveLazyLoading" value="false"/>
</settings>
```

`fetchType` tại quan hệ ghi đè lựa chọn tải lười chung cho quan hệ đó. `aggressiveLazyLoading` và `lazyLoadTriggerMethods` ảnh hưởng những lời gọi nào có thể kích hoạt nạp dữ liệu; chẳng hạn thao tác `toString()` có thể làm thay đổi số truy vấn quan sát được. Xem [cấu hình lazy loading của MyBatis](https://mybatis.org/mybatis-3/configuration.html#settings).

Với tải theo nhu cầu và chưa có trigger khác, luồng có thể là:

```java
OrderDetail detail = orderMapper.findById(1000L); // Đọc đơn hàng.
Long id = detail.getId();                        // Chỉ cần thuộc tính đã có.
Customer customer = detail.getCustomer();        // Có thể nạp khách hàng lúc này.
List<OrderLine> lines = detail.getLines();       // Có thể nạp dòng hàng lúc này.
```

Đừng kiểm tra lazy loading bằng cách in cả đối tượng rồi kết luận tất cả quan hệ đều eager. Logger, debugger, serializer JSON hoặc phương thức `equals`/`hashCode` có thể truy cập đối tượng và kích hoạt tải.

Lazy loading thường cần proxy có thể can thiệp lời gọi phương thức. Lớp hoặc phương thức `final`, cách tạo đối tượng và cấu hình proxy có thể hạn chế khả năng này. Các JavaBean mở rộng được trong ví dụ giúp tránh một nguồn vướng mắc khi thử nghiệm.

Không để hợp đồng API phụ thuộc ngầm vào việc proxy còn nạp được dữ liệu sau khi rời giao dịch. Tùy cấu hình, tải muộn có thể cần tài nguyên bổ sung, tạo truy vấn ngoài giao dịch ban đầu hoặc thất bại. Cách dễ kiểm soát là nạp các dữ liệu cần thiết trong phạm vi service rồi chuyển sang DTO phản hồi không chứa quan hệ chưa tải.

## 7. Truyền khóa ghép cho nested select

Trong hệ thống nhiều tenant, `customer_id` có thể chỉ duy nhất trong phạm vi `tenant_id`. Nếu truy vấn khách hàng chỉ lọc bằng `id`, quan hệ có thể trỏ nhầm dữ liệu của tenant khác.

MyBatis hỗ trợ cú pháp nhiều cột trong `column`:

```java
@Result(
    column = "{tenantId=tenant_id,customerId=customer_id}",
    property = "customer",
    one = @One(
        select = "com.example.orders.CustomerMapper.findByTenantAndId",
        fetchType = FetchType.EAGER
    )
)
```

Truy vấn cha phải trả cả `tenant_id` và `customer_id`:

```sql
SELECT id, tenant_id, customer_id, status
FROM purchase_order
WHERE tenant_id = ? AND id = ?;
```

Statement con:

```java
@Select({
    "SELECT id, name FROM customer",
    "WHERE tenant_id = #{tenantId}",
    "  AND id = #{customerId}"
})
Customer findByTenantAndId(
        @Param("tenantId") Long tenantId,
        @Param("customerId") Long customerId);
```

Trong biểu thức `{tenantId=tenant_id,customerId=customer_id}`:

- Bên trái dấu `=` là tên thuộc tính tham số chuyển cho statement con.
- Bên phải dấu `=` là tên cột hoặc alias trong kết quả cha.

Nested select nhận cấu trúc tham số chứa hai giá trị đó. Các placeholder của statement con cần khớp các tên bên trái. Khai báo `@Param` vẫn hữu ích khi gọi trực tiếp Mapper con, nhưng không thể bù cho việc thiếu `tenant_id` trong kết quả truy vấn cha.

Cú pháp này thuộc cơ chế nested select của result mapping; xem [tài liệu association và composite column](https://mybatis.org/mybatis-3/sqlmap-xml.html#association).

Đây là ví dụ mở rộng trên schema có tenant. Nếu áp dụng, phải thêm tenant vào schema, điều kiện truy vấn cha và mọi quan hệ liên quan một cách nhất quán; không chỉ sửa riêng annotation.

## 8. Nhận diện N+1 và giới hạn của lazy loading

Một truy vấn chi tiết cho một đơn hàng thường có chi phí dễ dự đoán. Vấn đề rõ hơn khi `findByStatus` trả nhiều đơn hàng và mỗi đơn hàng nạp tiếp quan hệ.

Giả sử có `N` đơn hàng, tất cả quan hệ đều được đọc, khóa khách hàng khác nhau và không có cache đáp ứng:

```text
1 truy vấn danh sách đơn hàng
N truy vấn khách hàng
N truy vấn dòng hàng
--------------------------------
Tổng cộng: 1 + 2N truy vấn
```

Với 100 đơn hàng, có thể thành 201 truy vấn. Đây là một dạng N+1 trên hai quan hệ.

Lazy loading chỉ tránh truy vấn cho những quan hệ không được dùng. Nếu serializer cuối cùng truy cập cả `customer` và `lines` của mọi đơn hàng, việc đổi từ `EAGER` sang `LAZY` chủ yếu dời thời điểm chạy SQL. Nó không tự gom các truy vấn con thành một truy vấn theo danh sách khóa.

Cache có thể giảm số truy vấn khi nhiều đơn hàng dùng cùng khóa khách hàng và cùng statement trong phạm vi thích hợp. Tuy nhiên, không nên thiết kế hiệu năng dựa trên giả định mọi lần truy cập đều trúng cache.

Các lựa chọn khi màn hình cần nhiều bản ghi:

| Nhu cầu | Hướng triển khai phù hợp để cân nhắc |
|---|---|
| Chi tiết một đơn hàng, số quan hệ ít | Nested select bằng `@One`/`@Many` khá trực tiếp |
| Danh sách chỉ cần tên khách hàng | Truy vấn projection có `JOIN`, không dựng cả đồ thị |
| Danh sách cần toàn bộ dòng hàng | Đọc tập đơn hàng, đọc con bằng `IN`, nhóm và gắn ở lớp ứng dụng |
| Đồ thị nhiều tầng, cần gom các dòng join | Thiết kế nested result map, thường dễ quản lý bằng XML |
| Chỉ một số thao tác thật sự cần quan hệ | Lazy loading có thể giảm dữ liệu không cần dùng |

Đọc theo tập khóa có thể gồm ba truy vấn: đơn hàng, các khách hàng liên quan, các dòng hàng theo danh sách đơn hàng. Số lượt truy vấn giảm nhưng ứng dụng phải quản lý việc nhóm dữ liệu, danh sách khóa rỗng, giới hạn số bind parameter và chiến lược phân trang.

Khi join quan hệ một-nhiều, một đơn hàng có thể xuất hiện trên nhiều dòng SQL. Cần ánh xạ định danh cha/con đúng và kiểm tra phân trang; không mặc định `LIMIT` trên các dòng join tương đương giới hạn số đơn hàng.

Ngoài số lượt truy vấn, hãy xem execution plan của truy vấn con và index trên các cột dùng để lọc, như `order_line.order_id`. Giảm số lượt gọi không bù được cho truy vấn con quét dữ liệu quá lớn.

## 9. Phân biệt select với resultMap trong annotation quan hệ

Các ví dụ chính dùng `select` để tải quan hệ bằng statement riêng. API MyBatis còn có `resultMap` và `columnPrefix` trên `@One`/`@Many` từ phiên bản 3.5.5. Chúng phục vụ tham chiếu mapping kết quả lồng nhau và phân biệt nhóm alias cột. Xem [API @One](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/One.html) và [API @Many](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/Many.html).

Cần tách hai ý tưởng:

```text
select    -> Chạy statement khác để lấy dữ liệu liên quan.
resultMap -> Dùng mapping đã đặt tên để dựng đối tượng từ dữ liệu kết quả.
```

Không nên kết luận mọi quan hệ dùng annotation bắt buộc có nested select; cũng không nên cho rằng đổi một thuộc tính sang `resultMap` sẽ tự tạo SQL join. Câu SQL phải cung cấp đúng các cột mà mapping yêu cầu.

Với kết quả join phức tạp, XML thường giúp đọc cấu trúc `<association>`, `<collection>`, định danh và prefix rõ ràng hơn. Có thể giữ SQL annotation ở những truy vấn đơn giản và chọn XML cho phần mapping cần cấu trúc sâu. Cách lựa chọn nên dựa trên khả năng kiểm soát mapping và truy vấn, không chỉ số lượng file.

## 10. Giao dịch, vòng tham chiếu và ranh giới đối tượng

Một đồ thị được nạp bằng nhiều statement không đương nhiên là ảnh chụp nguyên tử của dữ liệu. Trong lúc đọc đơn hàng rồi đọc dòng hàng, một giao dịch khác có thể thay đổi dữ liệu. Nếu ca sử dụng yêu cầu tính nhất quán giữa các phần, cần chọn phạm vi giao dịch và mức cô lập thích hợp; việc đánh dấu `@One` hoặc `EAGER` không tự quyết định yêu cầu này.

Cũng nên tránh ánh xạ hai chiều không giới hạn:

```text
OrderDetail -> Customer -> List<OrderDetail> -> Customer -> ...
```

MyBatis có cơ chế xử lý tải và cache nội bộ, nhưng mô hình trả ra ngoài vẫn có thể gặp truy vấn khó dự đoán hoặc vòng lặp khi serialize. Một DTO chi tiết thường chỉ cần hướng quan hệ phục vụ màn hình đó. Nếu cần đường quay lại đối tượng cha, cân nhắc chỉ giữ định danh hoặc quy tắc rõ ràng cho serialization.

Sửa `detail.getLines()` trong bộ nhớ không phát sinh SQL ghi. Nếu nghiệp vụ thêm hoặc xóa dòng hàng, service phải gọi statement tương ứng, kiểm tra điều kiện và quản lý giao dịch. Đồ thị đọc và quy trình cập nhật là hai hợp đồng riêng.

## 11. Những tình huống cần kiểm chứng

Nên kiểm chứng với Mapper thật và cơ sở dữ liệu phù hợp để quan sát cả dữ liệu lẫn SQL:

| Tình huống | Điều cần xác nhận |
|---|---|
| Một đơn hàng có khách hàng và hai dòng hàng | `customer` đúng khóa, `lines` đúng hai phần tử và đúng thứ tự |
| Một đơn hàng không có dòng hàng | Collection rỗng theo hợp đồng, không có phần tử giả |
| Khóa khách hàng null hoặc không tìm thấy | Hành vi null phù hợp với schema và yêu cầu nghiệp vụ |
| Statement `@One` vô tình trả nhiều dòng | Không che giấu lỗi cardinality bằng cách lấy tùy ý một dòng |
| Truy vấn cha thiếu `customer_id` hoặc alias không khớp | Phát hiện mapping sai trước khi phát hành |
| Sai ID statement trong `select` | Phát hiện Mapper chưa đăng ký hoặc namespace sai |
| Hai tenant có cùng `customer_id` | Khóa ghép chỉ nạp dữ liệu đúng tenant |
| Cấu hình LAZY | Ghi nhận SQL trước và sau khi truy cập từng quan hệ |
| Log hoặc serialize đối tượng LAZY | Nhận biết việc tải quan hệ do trigger bên ngoài |
| Danh sách nhiều đơn hàng | Đo số truy vấn để phát hiện N+1 |
| Nạp dữ liệu trong giao dịch | Đáp ứng mức nhất quán mà ca sử dụng thực sự yêu cầu |

Khi đếm truy vấn, cần chủ động kiểm soát cache và tránh vô tình gọi `toString()` trước thời điểm đo. So sánh các chiến lược trên cùng một lượng dữ liệu và cùng tập thuộc tính được truy cập.

`@One` và `@Many` làm rõ cách một thuộc tính Java nhận dữ liệu liên quan. Giá trị của chúng nằm ở hợp đồng mapping cụ thể: cột nào cung cấp khóa, statement nào được gọi, kết quả có dạng đơn hay collection và khi nào dữ liệu được tải. Kiểm soát được bốn điểm đó giúp sử dụng annotation nhất quán mà vẫn nhìn thấy chi phí SQL phía sau.