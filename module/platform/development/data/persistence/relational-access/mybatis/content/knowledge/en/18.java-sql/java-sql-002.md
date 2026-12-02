# Tạo SELECT, JOIN, WHERE và ORDER BY bằng SQL builder

Lớp `org.apache.ibatis.jdbc.SQL` của MyBatis giúp xây dựng một câu SQL theo từng phần. Thay vì tự ghép dấu phẩy, thêm từ khóa `WHERE` hoặc nối `AND`, ứng dụng gọi các phương thức như `SELECT`, `LEFT_OUTER_JOIN`, `WHERE`, `ORDER_BY` rồi lấy chuỗi cuối cùng bằng `toString()`.

Builder tổ chức **cấu trúc SQL**, không tự mở kết nối, đọc schema hay bind tham số. Câu lệnh tạo ra vẫn cần được MyBatis hoặc cơ chế thực thi thích hợp phân tích và chạy. Bài học dùng builder trong SQL Provider để giữ rõ mối quan hệ giữa truy vấn Java, placeholder và đối tượng nhận kết quả.

## 1. Bắt đầu bằng một SELECT đơn giản

```java
import org.apache.ibatis.jdbc.SQL;

String sql = new SQL()
        .SELECT("o.id", "o.status", "o.total")
        .FROM("purchase_order o")
        .WHERE("o.tenant_id = #{tenantId}")
        .ORDER_BY("o.id ASC")
        .toString();
```

Kết quả có ý nghĩa tương đương:

```sql
SELECT o.id, o.status, o.total
FROM purchase_order o
WHERE o.tenant_id = #{tenantId}
ORDER BY o.id ASC
```

Ở bước này, `#{tenantId}` vẫn là placeholder của MyBatis. Chỉ khi statement được MyBatis xử lý, nó mới trở thành dấu `?` cùng một giá trị bind trong prepared statement.

Không gửi trực tiếp chuỗi còn `#{...}` vào JDBC rồi kỳ vọng driver hiểu cú pháp MyBatis. Nếu dùng JDBC thuần, cần một hợp đồng dấu `?` và gán tham số riêng.

Các ví dụ dùng lớp `SQL` dạng instance, không dùng các API cũ `SqlBuilder`/`SelectBuilder` đã bị đánh dấu deprecated. Xem [tài liệu SQL Builder của MyBatis](https://mybatis.org/mybatis-3/statement-builders.html).

## 2. SELECT thêm cột, không tự ánh xạ đối tượng

Có thể thêm danh sách cột bằng một lần hoặc nhiều lần gọi:

```java
SQL sql = new SQL()
        .SELECT("o.id AS order_id", "o.status AS order_status")
        .SELECT("o.total AS order_total")
        .FROM("purchase_order o");
```

`SELECT` lần sau bổ sung vào danh sách đã có, không thay toàn bộ danh sách trước. Không thêm dấu phẩy cuối fragment chỉ để chuẩn bị cho lần gọi tiếp theo; builder quản lý phần phân cách giữa các mục.

Alias cột giúp tạo hợp đồng kết quả rõ ràng:

```text
order_id     -> orderId
order_status -> status
order_total  -> total
```

Builder không tự biết các tên Java phía bên phải. Nếu trả DTO, Mapper vẫn cần auto-mapping phù hợp hoặc result mapping tường minh.

Với truy vấn có nhiều bảng, nên nêu tên cột cần lấy thay vì `SELECT *`. Cách đó giúp tránh tên cột trùng và giảm phụ thuộc vào thay đổi schema. Biểu thức tính toán cũng có thể được đưa vào `SELECT`, nhưng ý nghĩa và cú pháp của biểu thức vẫn do người viết chịu trách nhiệm.

Nếu cần `DISTINCT`, có thể dùng `SELECT_DISTINCT`. Tuy nhiên, thêm `DISTINCT` để che các dòng nhân lên do join sai không thay thế việc hiểu quan hệ và cardinality của truy vấn.

## 3. JOIN cần khai báo đầy đủ bảng và điều kiện ON

Giả sử dữ liệu thuộc nhiều tenant:

```text
purchase_order
  tenant_id, id, customer_id, status, total, created_at

customer
  tenant_id, id, name
```

Trong ví dụ, định danh khách hàng được phân biệt trong từng tenant. Điều kiện join phải giữ cả tenant và customer ID:

```java
SQL sql = new SQL()
        .SELECT("o.id AS order_id", "c.name AS customer_name")
        .FROM("purchase_order o")
        .LEFT_OUTER_JOIN(
            "customer c ON c.tenant_id = o.tenant_id "
            + "AND c.id = o.customer_id")
        .WHERE("o.tenant_id = #{tenantId}");
```

Nếu chỉ viết `c.id = o.customer_id`, một khách hàng cùng ID ở tenant khác có thể làm kết quả sai hoặc nhân số dòng. Builder không suy ra điều kiện khóa ngoại để bổ sung phần thiếu.

| Phương thức | Fragment quan hệ được tạo |
|---|---|
| `JOIN(...)` | `JOIN` thông thường |
| `INNER_JOIN(...)` | `INNER JOIN` |
| `LEFT_OUTER_JOIN(...)` | `LEFT OUTER JOIN` |
| `RIGHT_OUTER_JOIN(...)` | `RIGHT OUTER JOIN` |

Đối số chứa phần sau từ khóa join, ví dụ `customer c ON ...`; không cần tự thêm `LEFT OUTER JOIN` vào chính đối số của `LEFT_OUTER_JOIN`.

Chọn loại join theo ý nghĩa dữ liệu:

- `INNER_JOIN` chỉ giữ đơn hàng có bản ghi khách hàng khớp.
- `LEFT_OUTER_JOIN` giữ đơn hàng ngay cả khi không có khách hàng khớp, và các cột khách hàng có thể là null.

Cú pháp join còn phải được database đích hỗ trợ. Builder không chuyển một loại join thành một phương án tương đương cho hệ quản trị không hỗ trợ nó.

### Điều kiện trên bảng bên phải nằm ở ON hay WHERE?

Hai câu sau không có cùng ý nghĩa:

```sql
-- Giữ đơn hàng; chỉ ghép khách hàng có tên phù hợp.
LEFT JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
 AND c.name = ?
```

```sql
-- Lọc kết quả sau join; các đơn hàng không có c.name phù hợp bị loại.
LEFT JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE c.name = ?
```

Không chuyển một điều kiện từ `ON` sang `WHERE` chỉ để đặt mọi bộ lọc vào cùng một phương thức builder. Vị trí điều kiện là một phần logic của SQL.

## 4. WHERE liên tiếp được kết hợp bằng AND

```java
SQL sql = new SQL()
        .SELECT("o.id")
        .FROM("purchase_order o")
        .WHERE("o.tenant_id = #{tenantId}")
        .WHERE("o.status = #{status}")
        .WHERE("o.total >= #{minimumTotal}");
```

Có ý nghĩa:

```sql
WHERE o.tenant_id = ?
  AND o.status = ?
  AND o.total >= ?
```

Không viết fragment bắt đầu bằng `WHERE` hoặc `AND` trong từng lời gọi:

```java
// Không nên: builder đã quản lý từ khóa và phép nối.
sql.WHERE("AND o.status = #{status}");
```

Để thêm điều kiện động, dùng logic Java:

```java
if (query.getStatus() != null) {
    sql.WHERE("o.status = #{query.status}");
}
if (query.getMinimumTotal() != null) {
    sql.WHERE("o.total >= #{query.minimumTotal}");
}
```

Kiểm tra null quyết định điều kiện có xuất hiện. Nó không có nghĩa SQL so sánh `= NULL`. Nếu nghiệp vụ cần tìm các dòng có một cột null, phải sinh điều kiện `IS NULL` tương ứng và có đầu vào biểu đạt rõ yêu cầu đó.

Với điều kiện phạm vi như tenant, không biến nó thành bộ lọc tùy chọn. Đầu vào tenant không hợp lệ phải bị từ chối thay vì tạo một truy vấn thiếu điều kiện.

## 5. Nhóm AND/OR phải theo đúng ý định nghiệp vụ

Builder có `OR()` để phân tách các nhóm điều kiện, nhưng nó không tự biết nhóm nào phải nằm trong ngoặc.

Giả sử cần tìm các đơn hàng của một tenant có trạng thái `NEW` hoặc `PAID`. Ý định là:

```sql
WHERE o.tenant_id = ?
  AND (o.status = 'NEW' OR o.status = 'PAID')
```

Cách rõ ràng với nhóm cố định:

```java
sql.WHERE("o.tenant_id = #{tenantId}");
sql.WHERE("(o.status = 'NEW' OR o.status = 'PAID')");
```

Một cách viết dễ làm sai là thêm tenant và trạng thái đầu, gọi `OR()` rồi thêm trạng thái sau:

```java
sql.WHERE("o.tenant_id = #{tenantId}");
sql.WHERE("o.status = 'NEW'");
sql.OR();
sql.WHERE("o.status = 'PAID'");
```

Cách phân nhóm đó mang ý nghĩa dạng:

```sql
WHERE (o.tenant_id = ? AND o.status = 'NEW')
   OR (o.status = 'PAID')
```

Nó có thể nhận đơn hàng `PAID` của tenant khác. Đây là lỗi logic, không phải lỗi dấu phẩy hay từ khóa mà builder có thể tự sửa.

Với nhóm nhỏ, fragment có ngoặc cùng placeholder là lựa chọn dễ kiểm tra:

```java
sql.WHERE("(o.status = #{firstStatus} OR o.status = #{secondStatus})");
```

Không ghép trực tiếp giá trị trạng thái từ đầu vào vào fragment. Với logic Boolean phức tạp hơn, hãy kiểm chứng kết quả theo các tổ hợp dữ liệu và cân nhắc cách biểu đạt khác nếu chuỗi ngoặc đã khó theo dõi.

## 6. ORDER BY bổ sung mục sắp xếp, không bind tên cột

```java
sql.ORDER_BY("o.created_at DESC");
sql.ORDER_BY("o.id DESC");
```

Hai lần gọi tạo danh sách sắp xếp tương đương:

```sql
ORDER BY o.created_at DESC, o.id DESC
```

Cột `id` đóng vai trò phân biệt khi nhiều bản ghi có cùng thời điểm tạo. Điều này đặc biệt hữu ích khi cần kết quả có thứ tự xác định hoặc chuẩn bị phân trang.

Không dùng placeholder giá trị làm tên cột:

```java
// Không tạo ORDER BY theo identifier mà người gọi truyền vào.
sql.ORDER_BY("#{sortColumn}");
```

Cũng không đưa một chuỗi sắp xếp tùy ý từ request thẳng vào `ORDER_BY`. Builder nhận fragment SQL, không tự kiểm tra đó có phải một tên cột được phép hay không.

Một enum là hợp đồng dễ kiểm soát:

```java
package com.example.orders;

public enum OrderSort {
    NEWEST,
    TOTAL_DESC,
    CUSTOMER_NAME
}
```

Provider chuyển lựa chọn này thành các fragment cố định. Nếu muốn thêm chiều tăng/giảm tùy chọn, cũng cần ánh xạ lựa chọn đó sang `ASC`/`DESC` được mã nguồn kiểm soát, không nối nguyên văn chuỗi từ request.

Thứ tự của null khác nhau giữa các database. Khi sắp xếp theo tên khách hàng có thể bị thiếu sau `LEFT JOIN`, hãy chọn chính sách rõ, chẳng hạn dùng biểu thức `CASE` cố định để đưa null xuống cuối như ví dụ đầy đủ tiếp theo.

## 7. Ví dụ đầy đủ: tìm đơn hàng với join, bộ lọc và sắp xếp

### 7.1. Đối tượng đầu vào

```java
package com.example.orders;

import java.math.BigDecimal;

public final class OrderSearch {
    private final Long tenantId;
    private final String status;
    private final BigDecimal minimumTotal;
    private final OrderSort sort;

    public OrderSearch(Long tenantId, String status,
                       BigDecimal minimumTotal, OrderSort sort) {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        if (minimumTotal != null && minimumTotal.signum() < 0) {
            throw new IllegalArgumentException("Tổng tiền tối thiểu không hợp lệ");
        }
        this.tenantId = tenantId;
        this.status = status;
        this.minimumTotal = minimumTotal;
        this.sort = sort == null ? OrderSort.NEWEST : sort;
    }

    public Long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public BigDecimal getMinimumTotal() { return minimumTotal; }
    public OrderSort getSort() { return sort; }
}
```

### 7.2. Provider

```java
package com.example.orders;

import java.util.Objects;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class OrderSqlProvider {
    private OrderSqlProvider() {}

    public static String search(@Param("query") OrderSearch query) {
        Objects.requireNonNull(query, "Thiếu điều kiện tìm kiếm");

        SQL sql = new SQL()
                .SELECT("o.id AS order_id")
                .SELECT("o.status AS order_status")
                .SELECT("o.total AS order_total")
                .SELECT("c.name AS customer_name")
                .FROM("purchase_order o")
                .LEFT_OUTER_JOIN(
                    "customer c ON c.tenant_id = o.tenant_id "
                    + "AND c.id = o.customer_id")
                .WHERE("o.tenant_id = #{query.tenantId}");

        if (query.getStatus() != null) {
            sql.WHERE("o.status = #{query.status}");
        }
        if (query.getMinimumTotal() != null) {
            sql.WHERE("o.total >= #{query.minimumTotal}");
        }

        switch (query.getSort()) {
            case TOTAL_DESC:
                sql.ORDER_BY("o.total DESC", "o.id DESC");
                break;
            case CUSTOMER_NAME:
                sql.ORDER_BY(
                    "CASE WHEN c.name IS NULL THEN 1 ELSE 0 END",
                    "c.name ASC",
                    "o.id ASC");
                break;
            case NEWEST:
                sql.ORDER_BY("o.created_at DESC", "o.id DESC");
                break;
            default:
                throw new IllegalArgumentException("Cách sắp xếp chưa được hỗ trợ");
        }
        return sql.toString();
    }
}
```

Trong phương thức này, dữ liệu người dùng chỉ tác động tới việc nhánh lọc có xuất hiện và lựa chọn sắp xếp nào được dùng. Giá trị lọc vẫn ở trong placeholder. Các tên bảng, tên cột và fragment `ORDER BY` đều do mã nguồn xác định.

### 7.3. Mô hình kết quả

```java
package com.example.orders;

import java.math.BigDecimal;

public class OrderRow {
    private Long orderId;
    private String status;
    private BigDecimal total;
    private String customerName;

    public OrderRow() {}

    public Long getOrderId() { return orderId; }
    public void setOrderId(Long orderId) { this.orderId = orderId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) { this.customerName = customerName; }
}
```

`customerName` được phép null vì truy vấn giữ đơn hàng không có khách hàng khớp.

### 7.4. Mapper

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface OrderMapper {
    @SelectProvider(type = OrderSqlProvider.class, method = "search")
    @Results(id = "orderRowMap", value = {
        @Result(column = "order_id", property = "orderId", id = true),
        @Result(column = "order_status", property = "status"),
        @Result(column = "order_total", property = "total"),
        @Result(column = "customer_name", property = "customerName")
    })
    List<OrderRow> search(@Param("query") OrderSearch query);
}
```

Provider nhận đối tượng nằm dưới tên `query`, còn các placeholder dùng `query.tenantId`, `query.status`, `query.minimumTotal`. Tên phải thống nhất với cấu trúc tham số của Mapper. Builder không tự thêm hay bỏ tiền tố này.

Cách gọi:

```java
OrderSearch query = new OrderSearch(
        10L, "PAID", new BigDecimal("500000"), OrderSort.TOTAL_DESC);
List<OrderRow> rows = orderMapper.search(query);
```

SQL sau MyBatis phân tích có dạng:

```sql
SELECT o.id AS order_id,
       o.status AS order_status,
       o.total AS order_total,
       c.name AS customer_name
FROM purchase_order o
LEFT OUTER JOIN customer c
  ON c.tenant_id = o.tenant_id AND c.id = o.customer_id
WHERE o.tenant_id = ?
  AND o.status = ?
  AND o.total >= ?
ORDER BY o.total DESC, o.id DESC
```

## 8. Builder không tự giải quyết cardinality của JOIN

Ví dụ chính giả định một đơn hàng chỉ khớp tối đa một khách hàng theo cặp khóa tenant/id. Nếu đổi sang join `order_line`, một đơn hàng có ba dòng hàng có thể xuất hiện ba lần trong tập kết quả SQL.

`SELECT` và `JOIN` không tự gom ba dòng đó thành một `OrderRow` có danh sách con. Có thể cần:

- Projection phù hợp với từng dòng kết quả.
- Tổng hợp theo đúng nghiệp vụ.
- Result map lồng nhau có định danh cha/con.
- Truy vấn theo tập khóa rồi nhóm kết quả ở tầng ứng dụng.

Không thêm `DISTINCT` một cách máy móc. Nếu có các cột con khác nhau, các dòng vẫn có thể khác nhau; nếu bỏ cột con để DISTINCT, truy vấn lại mang một hợp đồng khác.

Tương tự, nếu thêm giới hạn số dòng vào một truy vấn join một-nhiều, số dòng SQL không mặc nhiên bằng số đối tượng cha cần trả. Cần thiết kế phân trang theo đúng đơn vị dữ liệu.

## 9. Các giới hạn cần nhớ khi dùng builder

| Builder hỗ trợ | Ứng dụng vẫn phải quyết định |
|---|---|
| Tập hợp các cột SELECT | Cột nào cần lấy, alias nào đúng với mapping |
| Tạo fragment JOIN | Loại join, khóa ghép và cardinality |
| Nối các điều kiện WHERE | Quy tắc null, điều kiện bắt buộc, nhóm AND/OR |
| Ghép danh sách ORDER BY | Tập cách sắp xếp được phép và thứ tự phân biệt khi bằng nhau |
| Trả chuỗi SQL | Cách bind, thực thi, giao dịch và mapping kết quả |

Lớp `SQL` không phải một ORM tự suy ra quan hệ và cũng không phải trình xác minh schema. Gõ sai `o.totla` thay cho `o.total` vẫn có thể biên dịch Java thành công rồi lỗi khi database chạy statement.

Builder core này cũng khác thư viện MyBatis Dynamic SQL có DSL riêng. Không nên kỳ vọng mọi fragment viết bằng chuỗi trong `org.apache.ibatis.jdbc.SQL` được kiểm tra kiểu như một mô hình cột có cấu trúc.

Không dùng một builder mutable làm field dùng chung hoặc tái sử dụng sau khi đã bổ sung điều kiện cho request trước. Tạo instance cục bộ giúp mỗi truy vấn giữ đúng tập cột, join, điều kiện và sắp xếp của lần gọi đó.

## 10. Kiểm chứng bằng dữ liệu và SQL thật

Các tình huống nên được kiểm chứng với Mapper đăng ký thật:

| Tình huống | Điều cần xác nhận |
|---|---|
| Không có bộ lọc tùy chọn | Vẫn có tenant, đúng sort mặc định |
| Chỉ status | Không thêm điều kiện tổng tiền ngoài ý muốn |
| Chỉ minimumTotal | Dùng đúng phép `>=` và kiểu số thập phân |
| Cả hai bộ lọc | Kết hợp bằng AND đúng hợp đồng |
| Hai tenant có customer cùng id | JOIN không ghép sang tenant khác |
| Đơn hàng không có customer khớp | LEFT JOIN vẫn giữ dòng, customerName là null |
| Hai đơn hàng có total bằng nhau | Mục sắp xếp id làm kết quả phân biệt rõ |
| Chọn CUSTOMER_NAME | Null theo chính sách đã chọn, các mục cùng tên có tie-breaker |
| Nhóm NEW hoặc PAID | Không nhận đơn hàng tenant khác vì nhóm OR sai |
| Alias bị thay đổi | Kiểm thử mapping phát hiện thuộc tính không được nạp đúng |

Có thể xem chuỗi SQL do Provider trả về để kiểm tra cấu trúc, rồi xem `BoundSql` để xác nhận placeholder đã được MyBatis phân tích. Tuy nhiên, chỉ so sánh chuỗi không chứng minh ngữ nghĩa join hay thứ tự kết quả đúng. Dữ liệu kiểm thử cần có tenant khác, giá trị bằng nhau và trường hợp thiếu quan hệ để bộc lộ lỗi.

Về hiệu năng, hãy quan sát execution plan, index trên các cột join/lọc, số dòng đọc và lượng dữ liệu trả về. Builder giúp viết câu lệnh có cấu trúc, nhưng không tự chọn index hoặc làm một join sai trở nên hiệu quả.

Mục tiêu khi dùng SQL builder là làm lộ cấu trúc truy vấn: cột nào được chọn, bảng nào được ghép, điều kiện nào luôn tồn tại và thứ tự nào được áp dụng. Khi các quyết định ấy rõ ràng, MyBatis có thể đảm nhiệm binding và mapping một cách nhất quán mà người viết vẫn kiểm soát đầy đủ SQL.