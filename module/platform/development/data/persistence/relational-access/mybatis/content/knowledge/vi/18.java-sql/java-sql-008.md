# Dựng điều kiện, phép JOIN và các thao tác ghi bằng DSL

Trong bài này, DSL là API của thư viện **MyBatis Dynamic SQL**: bảng, cột, điều kiện và statement được biểu diễn bằng các đối tượng Java. Thư viện này khác lớp builder chuỗi `org.apache.ibatis.jdbc.SQL` trong MyBatis core. Dự án cần khai báo dependency MyBatis Dynamic SQL và chọn phiên bản tương thích với JDK cùng MyBatis đang dùng.

DSL giúp ghép truy vấn bằng những thành phần có cấu trúc, rồi render thành SQL cùng tham số phù hợp với MyBatis. Nó không tự thực thi truy vấn, không tạo bảng và không thay thế việc thiết kế khóa, index, giao dịch hoặc mapping kết quả. Bài học đi từ mô hình bảng/cột đến điều kiện, JOIN và các thao tác `INSERT`, `UPDATE`, `DELETE`.

## 1. Luồng từ DSL tới Mapper

```text
Đối tượng bảng/cột + giá trị nghiệp vụ
    -> DSL tạo mô hình statement
    -> build()
    -> render(RenderingStrategies.MYBATIS3)
    -> StatementProvider chứa SQL và dữ liệu cần bind
    -> Mapper dùng SqlProviderAdapter
    -> MyBatis thực thi và ánh xạ kết quả
```

Các kiểu kết quả thường gặp:

| Thao tác | Kiểu statement đã render |
|---|---|
| SELECT | `SelectStatementProvider` |
| INSERT một dòng | `InsertStatementProvider<T>` |
| UPDATE | `UpdateStatementProvider` |
| DELETE | `DeleteStatementProvider` |

Đừng chỉ lấy chuỗi SQL từ statement rồi bỏ phần đối tượng tham số. Những placeholder được render cần dữ liệu đi cùng để MyBatis bind đúng.

Các hàm DSL trong ví dụ được import từ:

```java
import static org.mybatis.dynamic.sql.SqlBuilder.*;
```

Các ví dụ chọn cú pháp Java rõ ràng và không dùng các tiện ích CRUD được sinh sẵn, để người học quan sát trực tiếp các thành phần của truy vấn.

## 2. Mô hình hóa bảng và cột

Giả sử có hai bảng:

```text
purchase_order
  tenant_id, id, customer_id, status, note, total, version

customer
  tenant_id, id, name
```

Định danh đơn hàng và khách hàng được phân biệt trong phạm vi tenant. Khi join cần giữ cả tenant lẫn customer ID.

```java
package com.example.orders;

import java.math.BigDecimal;
import java.sql.JDBCType;
import org.mybatis.dynamic.sql.AliasableSqlTable;
import org.mybatis.dynamic.sql.SqlColumn;

public final class OrderSqlSupport {
    public static final Orders orders = new Orders();
    public static final Customers customers = new Customers();

    private OrderSqlSupport() {}

    public static final class Orders extends AliasableSqlTable<Orders> {
        public final SqlColumn<Long> tenantId = column("tenant_id", JDBCType.BIGINT);
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<Long> customerId = column("customer_id", JDBCType.BIGINT);
        public final SqlColumn<String> status = column("status", JDBCType.VARCHAR);
        public final SqlColumn<String> note = column("note", JDBCType.VARCHAR);
        public final SqlColumn<BigDecimal> total = column("total", JDBCType.DECIMAL);
        public final SqlColumn<Long> version = column("version", JDBCType.BIGINT);

        public Orders() {
            super("purchase_order", Orders::new);
        }
    }

    public static final class Customers extends AliasableSqlTable<Customers> {
        public final SqlColumn<Long> tenantId = column("tenant_id", JDBCType.BIGINT);
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<String> name = column("name", JDBCType.VARCHAR);

        public Customers() {
            super("customer", Customers::new);
        }
    }
}
```

`SqlColumn<Long>` mang kiểu Java của cột, tên cột SQL và thông tin JDBC. Những đối tượng này giúp tránh lặp tên cột ở mọi truy vấn, nhưng không tự kiểm tra database thật đã có cột tương ứng hay chưa. Khai báo sai tên hoặc kiểu vẫn cần được phát hiện qua kiểm chứng tích hợp.

Cách mô hình hóa này dựa trên [tài liệu bảng và cột của MyBatis Dynamic SQL](https://mybatis.org/mybatis-dynamic-sql/docs/databaseObjects.html).

Ở các đoạn DSL sau, dùng thêm:

```java
import static com.example.orders.OrderSqlSupport.orders;
import static com.example.orders.OrderSqlSupport.customers;
import org.mybatis.dynamic.sql.render.RenderingStrategies;
```

## 3. Điều kiện có cấu trúc và điều kiện tùy chọn

Một truy vấn theo tenant và trạng thái:

```java
SelectStatementProvider statement = select(orders.id, orders.status, orders.total)
        .from(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualTo("PAID"))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Trong đoạn này, `tenantId` là giá trị đã được kiểm tra khác null và hợp lệ. DSL phân biệt đối tượng cột `orders.tenantId` với giá trị `tenantId`, rồi renderer tạo placeholder.

Một số điều kiện phổ biến:

| Nhu cầu | Cách biểu đạt |
|---|---|
| Bằng một giá trị | `isEqualTo(value)` |
| Lớn hơn hoặc bằng | `isGreaterThanOrEqualTo(value)` |
| Nằm trong khoảng | `isBetween(from).and(to)` |
| Nằm trong tập | `isIn(values)` |
| Tìm theo mẫu | `isLike(pattern)` |
| Cột là null | `isNull()` |
| Cột khác null | `isNotNull()` |

Với bộ lọc tùy chọn, dùng các hàm `WhenPresent` theo đúng hợp đồng:

```java
SelectStatementProvider statement = select(orders.id, orders.status, orders.total)
        .from(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualToWhenPresent(statusFilter))
        .and(orders.total, isGreaterThanOrEqualToWhenPresent(minimumTotal))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Nếu `statusFilter` null, điều kiện trạng thái không render. Điều đó khác với yêu cầu tìm các dòng có `status IS NULL`. Điều kiện tenant không được dùng `WhenPresent`, vì nó là phạm vi bắt buộc.

`isLike` không tự thêm `%` theo ý định tìm kiếm. Có thể truyền pattern đã chuẩn bị hoặc dùng phép `map` của điều kiện để tạo pattern theo chính sách tìm kiếm. Nếu muốn `%` và `_` được hiểu như ký tự thường, cần xử lý escape wildcard phù hợp.

Chi tiết các điều kiện và optionality được mô tả trong [tài liệu Where Conditions](https://mybatis.org/mybatis-dynamic-sql/docs/conditions.html).

## 4. Nhóm AND/OR để không làm rộng phạm vi truy vấn

Yêu cầu tìm đơn hàng của tenant có trạng thái `NEW` hoặc `PAID` cần nhóm:

```sql
WHERE tenant_id = ?
  AND (status = ? OR status = ?)
```

DSL có thể biểu đạt nhóm đó bằng điều kiện con:

```java
SelectStatementProvider statement = select(orders.id, orders.status)
        .from(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualTo("NEW"),
                or(orders.status, isEqualTo("PAID")))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Không biến nó thành một nhánh `OR` cấp ngoài khiến trạng thái `PAID` của tenant khác cũng được nhận. DSL giúp mô tả cấu trúc nhóm, nhưng người viết vẫn chịu trách nhiệm về logic Boolean.

Khi kiểm chứng, cần dữ liệu tenant khác có trạng thái trùng để phát hiện việc nhóm sai. Một bộ dữ liệu chỉ có một tenant không bộc lộ được lỗi này.

Các cấu trúc điều kiện kết hợp được trình bày trong [tài liệu WHERE clause](https://mybatis.org/mybatis-dynamic-sql/docs/whereClauses.html).

## 5. JOIN: so sánh cột với cột và giữ khóa ghép

Truy vấn lấy đơn hàng cùng tên khách hàng:

```java
SelectStatementProvider statement = select(
            orders.id.as("order_id"),
            orders.status.as("order_status"),
            orders.total.as("order_total"),
            customers.name.as("customer_name"))
        .from(orders, "o")
        .leftJoin(customers, "c")
        .on(orders.customerId, isEqualTo(customers.id))
        .and(orders.tenantId, isEqualTo(customers.tenantId))
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualToWhenPresent(statusFilter))
        .orderBy(sortColumn("order_id").descending())
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Có hai loại so sánh trong một truy vấn:

```text
ON    : cột customer_id = cột id
WHERE : cột tenant_id = giá trị tenantId
```

Cột dùng trong JOIN không trở thành một giá trị bind. Giá trị nghiệp vụ trong WHERE vẫn được bind. Renderer dùng alias `o`, `c` theo bảng mà từng cột thuộc về.

`leftJoin` giữ đơn hàng dù không có khách hàng khớp. Nếu chỉ muốn giữ đơn hàng có khách hàng, dùng `join`, tức INNER JOIN. Còn nếu thêm điều kiện trên tên khách hàng vào WHERE, những dòng không có khách hàng phù hợp có thể bị loại; vị trí ON/WHERE vẫn có ý nghĩa SQL thông thường.

Alias `order_id` được dùng khi sắp xếp để tránh mơ hồ vì cả hai bảng đều có cột `id`. Với các cách sắp xếp khác, hãy chọn từ các cột/alias được mã nguồn kiểm soát, không nhận nguyên fragment từ request.

DSL sinh JOIN không tự gom nhiều dòng SQL thành một đồ thị Java. Join với bảng con một-nhiều có thể nhân dòng cha; muốn có collection cần mapping hoặc quy trình nhóm dữ liệu phù hợp. Xem [tài liệu SELECT và JOIN](https://mybatis.org/mybatis-dynamic-sql/docs/select.html).

## 6. Kết nối statement đã render với MyBatis Mapper

Một DTO đọc đơn giản:

```java
package com.example.orders;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String status;
    private BigDecimal total;
    private String customerName;

    public OrderSummary() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) { this.customerName = customerName; }
}
```

Mapper đọc và ghi:

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.DeleteProvider;
import org.apache.ibatis.annotations.InsertProvider;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.apache.ibatis.annotations.UpdateProvider;
import org.mybatis.dynamic.sql.delete.render.DeleteStatementProvider;
import org.mybatis.dynamic.sql.insert.render.InsertStatementProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.update.render.UpdateStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface OrderDslMapper {
    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results(id = "orderSummaryMap", value = {
        @Result(column = "order_id", property = "id", id = true),
        @Result(column = "order_status", property = "status"),
        @Result(column = "order_total", property = "total"),
        @Result(column = "customer_name", property = "customerName")
    })
    List<OrderSummary> selectMany(SelectStatementProvider statement);

    @InsertProvider(type = SqlProviderAdapter.class, method = "insert")
    int insert(InsertStatementProvider<OrderRecord> statement);

    @UpdateProvider(type = SqlProviderAdapter.class, method = "update")
    int update(UpdateStatementProvider statement);

    @DeleteProvider(type = SqlProviderAdapter.class, method = "delete")
    int delete(DeleteStatementProvider statement);
}
```

`SqlProviderAdapter` là adapter của thư viện để đưa SQL đã render vào MyBatis. Các phương thức nhận nguyên statement provider, không nhận một chuỗi SQL tùy ý do người gọi gửi từ ngoài ứng dụng.

Không thêm tiền tố `@Param` tùy ý vào các chữ ký này nếu chưa điều chỉnh cơ chế tương ứng. Các statement provider đã có hợp đồng tham số của thư viện; việc bọc chúng khác đi có thể làm các placeholder không còn trỏ đúng.

Phần result mapping vẫn là trách nhiệm riêng. Với đồ thị phức tạp, có thể tham chiếu result map XML bằng `@ResultMap`; việc chọn DSL để sinh SQL không bắt buộc mọi cấu trúc kết quả đều nằm trong annotation.

## 7. INSERT: ánh xạ cột sang thuộc tính của bản ghi

Ví dụ dùng Java 17 và một record bất biến cho đầu vào đã có khóa:

```java
package com.example.orders;

import java.math.BigDecimal;

public record OrderRecord(
        Long tenantId,
        Long id,
        Long customerId,
        String status,
        String note,
        BigDecimal total,
        Long version) {
}
```

Tạo statement chèn một dòng:

```java
OrderRecord row = new OrderRecord(
        10L, 1001L, 200L, "DRAFT", null,
        new BigDecimal("450000"), 0L);

InsertStatementProvider<OrderRecord> statement = insert(row)
        .into(orders)
        .map(orders.tenantId).toProperty("tenantId")
        .map(orders.id).toProperty("id")
        .map(orders.customerId).toProperty("customerId")
        .map(orders.status).toProperty("status")
        .map(orders.note).toProperty("note")
        .map(orders.total).toProperty("total")
        .map(orders.version).toProperty("version")
        .build()
        .render(RenderingStrategies.MYBATIS3);

int rows = mapper.insert(statement);
```

Ở đây khóa do ứng dụng cung cấp, không kỳ vọng framework sửa record để gán khóa mới. Nếu schema dùng khóa tự sinh và cần ghi lại vào đầu vào, phải chọn mô hình có thể nhận khóa cùng cấu hình generated keys phù hợp, thường có đường dẫn dạng `row.id` đối với single-row insert provider.

`toProperty("note")` bind giá trị của thuộc tính, kể cả null nếu schema cho phép. Nếu muốn bỏ cột khi giá trị null để database dùng default, có thể dùng mapping khi có giá trị như `toPropertyWhenPresent("note", row::note)`. Hai cách đó không có cùng ý nghĩa.

Các tên thuộc tính trong `toProperty` vẫn là chuỗi cần khớp mô hình bản ghi. DSL giảm lặp tên cột, không loại bỏ mọi lỗi tên Java. Xem [tài liệu INSERT](https://mybatis.org/mybatis-dynamic-sql/docs/insert.html).

## 8. UPDATE: đặt giá trị có bind và giữ điều kiện định danh

Giả sử đã kiểm tra các đầu vào sau: `tenantId`, `orderId` khác null và hợp lệ; `expectedVersion` không âm; `nextStatus` là trạng thái được nghiệp vụ chấp nhận.

```java
UpdateStatementProvider statement = update(orders)
        .set(orders.status).equalTo(nextStatus)
        .set(orders.version).equalToConstant("version + 1")
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.id, isEqualTo(orderId))
        .and(orders.version, isEqualTo(expectedVersion))
        .build()
        .render(RenderingStrategies.MYBATIS3);

int rows = mapper.update(statement);
```

`equalTo(nextStatus)` bind dữ liệu. `equalToConstant("version + 1")` chèn một biểu thức SQL cố định do mã nguồn định nghĩa. Không thay biểu thức cố định bằng chuỗi tùy ý từ request, vì phương thức constant không phải cơ chế bind giá trị.

SQL có ý nghĩa:

```sql
UPDATE purchase_order
SET status = ?, version = version + 1
WHERE tenant_id = ? AND id = ? AND version = ?
```

Với cập nhật thực thi thông thường, `rows == 1` cho biết một dòng phù hợp được sửa. `rows == 0` có thể do bản ghi không tồn tại, khác tenant hoặc version đã thay đổi; service cần chọn cách phản hồi theo nghiệp vụ.

Một số lựa chọn SET khác nhau:

| Cách đặt giá trị | Ý nghĩa |
|---|---|
| `equalTo(value)` | Gán giá trị bằng tham số bind |
| `equalToWhenPresent(value)` | Chỉ thêm phép gán khi giá trị khác null |
| `equalToNull()` | Chủ động ghi SQL NULL |
| `equalToConstant(fragment)` | Chèn fragment SQL cố định |

`equalToWhenPresent(null)` không xóa giá trị của cột. Với PATCH có ba trạng thái, cần phân biệt trường vắng mặt, trường có giá trị và trường chủ động được xóa. Cũng cần từ chối yêu cầu cập nhật rỗng nếu hợp đồng không cho phép, kể cả khi statement còn một phép tăng version.

Chi tiết UPDATE được trình bày trong [tài liệu Update Statements](https://mybatis.org/mybatis-dynamic-sql/docs/update.html).

## 9. DELETE: luôn nêu phạm vi tác động của thao tác

Ví dụ xóa một đơn hàng còn DRAFT tại đúng phiên bản:

```java
DeleteStatementProvider statement = deleteFrom(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.id, isEqualTo(orderId))
        .and(orders.version, isEqualTo(expectedVersion))
        .and(orders.status, isEqualTo("DRAFT"))
        .build()
        .render(RenderingStrategies.MYBATIS3);

int rows = mapper.delete(statement);
```

Định danh bắt buộc phải được kiểm tra trước. Không thay `isEqualTo(orderId)` bằng `isEqualToWhenPresent(orderId)` chỉ để tránh xử lý đầu vào null: nếu điều kiện id bị bỏ nhưng tenant vẫn còn, statement có thể tác động mọi bản ghi còn phù hợp trong tenant đó.

Thư viện có cơ chế phát hiện một WHERE đã được khai báo nhưng toàn bộ điều kiện không render, thường báo `NonRenderingWhereClauseException` theo cấu hình mặc định. Tuy nhiên, nó không chứng minh những điều kiện còn lại đủ giới hạn nghiệp vụ. Nếu chỉ mất điều kiện id mà WHERE tenant vẫn tồn tại, không nên kỳ vọng cơ chế này chặn thay cho ứng dụng.

Một statement không khai báo WHERE ngay từ đầu còn có thể là thao tác trên toàn bảng có chủ đích. Vì thế, không coi DSL là bộ bảo vệ tự động cho mọi thao tác ghi. Xem [tài liệu ngoại lệ của thư viện](https://mybatis.org/mybatis-dynamic-sql/docs/exceptions.html) và [DELETE](https://mybatis.org/mybatis-dynamic-sql/docs/delete.html).

Constraint, cascade và quyền truy cập vẫn do schema cùng quy trình nghiệp vụ quyết định. Gọi `delete` không tự lần theo đồ thị Java để xóa các đối tượng con.

## 10. Danh sách rỗng, null và điều kiện không render

Với điều kiện IN, cần phân biệt rõ hợp đồng:

```java
.where(orders.id, isIn(orderIds))
```

khác với:

```java
.where(orders.id, isInWhenPresent(orderIds))
```

Ở các phiên bản hiện đại, một tập rỗng truyền cho điều kiện IN cơ sở bị từ chối thay vì tự tạo `IN ()`. Điều kiện `WhenPresent` có thể không render khi đầu vào null hoặc rỗng. Việc bỏ điều kiện có thể phù hợp với bộ lọc tìm kiếm tùy chọn nhưng sai với tập bản ghi mục tiêu của một thao tác ghi.

Nếu một danh sách rỗng có nghĩa “không có bản ghi nào cần xử lý”, có thể trả kết quả rỗng hoặc không gọi Mapper tại tầng ứng dụng. Không tự đổi ý nghĩa thành “không lọc theo id”.

Với null, chọn rõ một trong các ý nghĩa:

- Null là đầu vào không hợp lệ: từ chối trước khi dựng statement.
- Null là không yêu cầu bộ lọc: dùng điều kiện `WhenPresent`.
- Null là giá trị cần tìm: dùng `isNull()`.
- Null là giá trị cần ghi: dùng phép gán null phù hợp.

Các quyết định này thuộc hợp đồng dữ liệu, không thể suy ra chỉ từ kiểu cột hoặc tên phương thức DSL.

## 11. Giữ quyền kiểm soát SQL, giao dịch và kết quả

DSL cung cấp mô hình có kiểu cho nhiều thao tác, nhưng vẫn có các ranh giới:

- Nó không chứng minh một JOIN có cardinality đúng với mô hình trả về.
- Nó không tự thêm điều kiện tenant, version hoặc quyền người gọi.
- Nó không tự sinh index hay chọn execution plan.
- Nó không tự bảo đảm mọi cú pháp được render đều được database đích hỗ trợ.
- Nó không thay transaction manager của Spring hoặc vòng đời `SqlSession`.

Các statement ghi thuộc cùng một ca sử dụng cần được điều phối trong giao dịch thích hợp. Với `ExecutorType.BATCH`, thời điểm thực thi và nhận kết quả có thể chuyển đến flush; không áp dụng trực tiếp logic kiểm tra số dòng ngay sau từng lời gọi như executor thông thường.

Khi truy vấn join một-nhiều, phân trang theo số dòng SQL có thể khác phân trang theo số đối tượng cha. Nếu cần một đồ thị kết quả, thiết kế result map hoặc cách đọc theo tập khóa phải được xem cùng SQL.

## 12. Kiểm chứng statement DSL trước và sau khi thực thi

Nên kiểm tra hai lớp:

```text
Statement đã render
  -> Cấu trúc SQL, tham số, tập cột và điều kiện đúng ý định.

Thực thi Mapper thật
  -> Database chấp nhận cú pháp, bind đúng kiểu, trả/ghi đúng dữ liệu.
```

Các tình huống có ý nghĩa:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Bộ lọc tùy chọn null | Điều kiện tương ứng được bỏ, tenant vẫn còn |
| Nhóm NEW hoặc PAID | Không lấy đơn hàng tenant khác |
| Hai tenant có customer cùng id | JOIN chỉ ghép đúng tenant |
| Không có customer khớp | LEFT JOIN giữ đơn hàng và tên khách hàng null |
| INSERT note null | Phân biệt bind null với bỏ cột để dùng default |
| UPDATE đúng version | Sửa đúng dòng, version tăng |
| UPDATE version cũ | Không ghi đè dữ liệu mới |
| DELETE thiếu id | Bị từ chối trước khi dựng thao tác có phạm vi rộng hơn |
| IN rỗng | Hành vi đúng chính sách của ca sử dụng |
| Giá trị chứa dấu nháy | Vẫn là dữ liệu bind |
| Giao dịch bị rollback | Không có thay đổi đã commit ngoài ý muốn |

Không phụ thuộc vào tên tham số tự sinh như `p1`, `p2` ở một ví dụ cụ thể. Hãy kiểm tra tương ứng giữa giá trị và placeholder của statement provider, đồng thời xác nhận hành vi trên database thật. Chỉ nhìn chuỗi SQL có vẻ đúng không bảo đảm binding và result mapping cũng đúng.

DSL có ích khi bảng, cột và các phép ghép được biểu đạt thành những thành phần Java dễ tái sử dụng. Giá trị thực tế đến từ việc giữ đúng ý nghĩa của điều kiện, khóa JOIN và phạm vi ghi, rồi kết nối statement đã render với cơ chế tham số, giao dịch và mapping nhất quán của MyBatis.