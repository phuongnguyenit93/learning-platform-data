# Đẩy lọc, lựa chọn cột hoặc tổng hợp tới nơi xử lý phù hợp

## 1. Tư duy thiết kế: xử lý ở đâu để dữ liệu phải di chuyển ít nhất?

Trong module **DATA_PROCESSING**, một pipeline có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API, cơ sở dữ liệu, hệ thống batch, streaming hoặc bộ máy xử lý phân tán. Những phép toán ấy có thể có ý nghĩa giống nhau nhưng **chi phí rất khác** tùy nơi thực hiện.

Ví dụ, một dịch vụ Java cần doanh thu thuần theo khu vực trong tuần. Có ít nhất ba cách:

1. Đọc toàn bộ bảng đơn hàng về ứng dụng, rồi dùng Java Stream lọc và gom nhóm.
2. Để nguồn dữ liệu **lọc theo thời gian và trạng thái, chỉ trả về các cột cần dùng**, rồi Java gom nhóm.
3. Yêu cầu cơ sở dữ liệu **lọc, lựa chọn cột và tổng hợp ngay tại nguồn**, sau đó chỉ trả về vài dòng kết quả.

Cách 3 thường giảm truyền dữ liệu qua mạng và bộ nhớ ứng dụng nếu đầu ra có ít nhóm. Tuy nhiên, không có quy tắc “luôn đẩy tất cả xuống cơ sở dữ liệu”. Nơi xử lý phù hợp phụ thuộc vào **ngữ nghĩa phép toán, khả năng nguồn dữ liệu, dung lượng dữ liệu, độ chọn lọc, chi phí vận hành, quyền truy cập và độ trễ yêu cầu**.

Ba khái niệm thường dùng:

| Tên kỹ thuật | Ý nghĩa | Điều có thể giảm |
| --- | --- | --- |
| **Predicate/filter pushdown** (đẩy điều kiện lọc) | Thực hiện `WHERE`, giới hạn phạm vi đọc hoặc loại bản ghi ngay gần nguồn | Số dòng phải đọc/chuyển sang bước tiếp theo |
| **Projection/column pruning** (đẩy lựa chọn cột) | Chỉ đọc/trả các cột thực sự được dùng | Kích thước bản ghi, I/O, dữ liệu nhạy cảm di chuyển |
| **Aggregation pushdown** (đẩy tổng hợp) | Thực hiện `COUNT`, `SUM`, `GROUP BY` hoặc tổng hợp từng phần gần nơi dữ liệu tồn tại | Số dòng cần truyền và lượng trạng thái giữ ở tầng nhận |

**Pushdown** là một quyết định trong *kế hoạch thực thi*. Viết `filter()` hay `map()` trong Java Stream **không có nghĩa** bộ máy lưu trữ sẽ tự động thực hiện chúng. Muốn biết phép toán thực sự chạy ở đâu, phải xem truy vấn, khả năng connector và kế hoạch thực thi.

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> F["Lọc sớm"]
    F --> P["Chỉ giữ cột cần dùng"]
    P --> A["Tổng hợp tại nguồn / partition nếu an toàn"]
    A --> T["Truyền dữ liệu ít hơn"]
    T --> V["Kiểm chứng và xuất kết quả"]

    S -. "Phương án tốn tài nguyên" .-> R["Tải toàn bộ về ứng dụng"]
    R --> L["Lọc + nhóm cục bộ"]
    L --> V
~~~

Sơ đồ thể hiện một **mục tiêu thiết kế**, không buộc mọi hệ thống phải thực thi đúng thứ tự vật lý ấy. Bộ tối ưu truy vấn có thể sắp xếp và kết hợp thao tác khác đi, miễn giữ nguyên nghĩa đầu ra.

## 2. Bắt đầu bằng hợp đồng kết quả và đơn vị dữ liệu

Trước khi đẩy phép toán về nguồn, phải biết chính xác **đang đếm gì**. Giả sử yêu cầu nghiệp vụ:

> Với mỗi khu vực, tính **số đơn đang ở trạng thái PAID** và **tổng doanh thu thuần** của những đơn có thời điểm thanh toán trong tuần 16–22/11/2026, theo múi giờ Việt Nam. Tính trên một snapshot đơn hàng đã được xác nhận tại mốc `as_of`.

Trong ví dụ, bảng `orders` đã **chuẩn hóa và khử trùng**, mỗi `order_id` xuất hiện đúng một lần ở snapshot đã chốt. Các trường:

- `order_id`: khóa đơn, duy nhất trong snapshot.
- `region`: khu vực hợp lệ, không null.
- `status`: trạng thái hiện hành trong snapshot; chỉ lấy `PAID`.
- `paid_at`: thời điểm thanh toán, lưu theo kiểu thời gian có ngữ nghĩa múi giờ; với `PAID` phải có giá trị.
- `net_amount_vnd`: số tiền VND của đơn sau quy tắc giảm trừ đã thống nhất, lưu dưới kiểu số thập phân chính xác; không null.

**Đơn vị đếm (grain)** ở đây là *một đơn hàng*, không phải một dòng hàng hay một lần cập nhật trạng thái. Nếu dữ liệu thô có nhiều sự kiện `PAID` của một đơn, phải xử lý dedup/trạng thái trước; việc đưa `COUNT(*)` xuống nguồn không sửa được lỗi đếm trùng.

Dữ liệu minh họa, các mốc thời gian thể hiện theo `Asia/Ho_Chi_Minh`:

| order_id | Khu vực | Trạng thái | paid_at | net_amount_vnd | Xử lý |
| --- | --- | --- | --- | ---: | --- |
| DH101 | Bắc | PAID | 16/11/2026 09:00 | 100.000 | Lấy |
| DH102 | Bắc | PAID | 17/11/2026 11:00 | 50.000 | Lấy |
| DH103 | Nam | PAID | 18/11/2026 08:00 | 80.000 | Lấy |
| DH104 | Nam | PENDING | — | 90.000 | Bỏ vì trạng thái |
| DH105 | Bắc | PAID | 23/11/2026 00:00 | 200.000 | Bỏ vì đúng mốc kết thúc |
| DH106 | Nam | PAID | 20/11/2026 17:00 | 20.000 | Lấy |
| DH107 | Bắc | REFUNDED | 21/11/2026 10:00 | 30.000 | Bỏ vì trạng thái |
| DH108 | Nam | PAID | 15/11/2026 23:00 | 10.000 | Bỏ vì trước tuần |

Khoảng thời gian là **[16/11/2026 00:00, 23/11/2026 00:00)** theo giờ Việt Nam. Dùng cận dưới bao gồm và cận trên loại trừ giúp xử lý nhất quán các bản ghi đúng ranh giới.

Kết quả kỳ vọng:

| Khu vực | paid_orders | net_revenue_vnd |
| --- | ---: | ---: |
| Bắc | 2 | 150.000 |
| Nam | 2 | 100.000 |
| **Toàn bộ** | **4** | **250.000** |

Cột “Toàn bộ” ở đây là dòng kiểm chứng được tính từ kết quả hai khu vực; nó chỉ là một dòng đầu ra thực tế nếu hợp đồng yêu cầu thêm nhóm tổng. Thay đổi thứ tự xử lý chỉ hợp lệ khi vẫn tạo **cùng số đơn và tổng tiền theo đúng nhóm**.

## 3. Đẩy lọc (filter pushdown)

### 3.1. Lọc ở nguồn thay vì tải toàn bộ bản ghi

Truy vấn nguồn:

~~~sql
SELECT order_id, region, net_amount_vnd
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :from_inclusive
  AND paid_at <  :to_exclusive;
~~~

Các placeholder biểu thị tham số; cú pháp tham số thực tế tùy driver/query engine. Điểm chính là nguồn chỉ trả những đơn thỏa điều kiện đã chốt. Nếu hệ thống có partition theo ngày thanh toán hoặc index phù hợp, điều kiện này còn có thể giúp **partition pruning / index access**, giảm cả lượng dữ liệu phải đọc, không chỉ lượng dữ liệu truyền đi.

So sánh với cách đọc `SELECT * FROM orders` rồi gọi:

~~~java
orders.stream()
    .filter(o -> o.status().equals("PAID"))
    .filter(o -> !o.paidAt().isBefore(from)
              && o.paidAt().isBefore(until));
~~~

Bộ lọc Java có thể cho **cùng ý nghĩa** nếu dữ liệu đã chuẩn hóa, nguồn được đọc từ **cùng snapshot** và các quy tắc null, múi giờ, đối chiếu giá trị giống nhau. Nhưng ứng dụng vẫn phải nhận mọi dòng trước khi lọc. Nếu nguồn ở xa hoặc bảng lớn, chi phí truyền dữ liệu, cấp phát object và GC có thể rất đáng kể.

### 3.2. Chọn điều kiện có thể đẩy một cách an toàn

Một điều kiện nên được đẩy khi thỏa đồng thời:

1. Nguồn hỗ trợ biểu thức và kiểu dữ liệu tương đương; ví dụ so sánh thời điểm, số, chuỗi.
2. Các phép chuyển đổi trước lọc (chuẩn hóa, diễn giải null, giải quyết phiên bản) đã được tính đến.
3. Điều kiện không làm mất bản ghi cần thiết cho **stateful processing**, join, cửa sổ hoặc xử lý sự kiện đính chính.
4. Quy tắc bảo mật và quyền truy cập dữ liệu vẫn được áp dụng đầy đủ.

**Những điểm dễ sai:**

- **Múi giờ:** `DATE(paid_at)` trong múi giờ mặc định của database có thể khác “ngày Việt Nam”. Hãy tính trước hai mốc thời gian chính xác và so sánh trực tiếp `paid_at >= from`, `paid_at < until`. Biểu thức bọc hàm quanh cột cũng có thể làm hạn chế index/partition pruning tùy engine.
- **Null:** so sánh với `NULL` trong SQL theo logic ba giá trị; `WHERE` chỉ giữ kết quả TRUE. Bộ lọc Java có thể ném lỗi khi gọi method trên null. Cần quy định trường hợp null được loại, được báo lỗi hay giữ để kiểm chứng.
- **Chuỗi và collation:** phép so sánh `status = 'PAID'` có thể khác Java `equals` nếu database có quy tắc hoa/thường, khoảng trắng hoặc collation đặc thù. Chuẩn hóa mã trạng thái hoặc dùng quy tắc so sánh rõ ràng.
- **Dữ liệu lịch sử:** nếu có nhiều revision/sự kiện cho mỗi đơn, lọc “chỉ sự kiện PAID” **trước** khi chọn trạng thái cuối có thể làm mất sự kiện `REFUNDED` hoặc `CANCELED`, dẫn đến đếm sai. Trước tiên phải giải quyết trạng thái hoặc đẩy cả phép chọn trạng thái vào nguồn một cách tương đương.

**Lưu ý:** đẩy điều kiện về gần nguồn không bắt buộc phải đẩy vào SQL. Với Parquet, công cụ đọc có thể bỏ qua row group theo thống kê; với streaming, một operator lọc không trạng thái có thể đứng ngay sau nguồn; với Spark, connector có thể nhận predicates để giảm dữ liệu scan.

## 4. Đẩy lựa chọn cột (projection pushdown)

Ngay cả sau khi lọc, một bản ghi có thể mang nhiều trường không cần thiết: địa chỉ, số điện thoại, ghi chú, metadata, thông tin thanh toán. Nếu kết quả chỉ cần `region` và `net_amount_vnd`, các cột khác không nên đi qua mạng nếu không cần cho xử lý còn lại.

**Ví dụ:** sau khi nguồn đã áp dụng điều kiện lọc, truy vấn lấy dữ liệu thô cho Java tổng hợp chỉ cần:

~~~sql
SELECT region, net_amount_vnd
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :from_inclusive
  AND paid_at <  :to_exclusive;
~~~

Trường `status` và `paid_at` vẫn được nguồn **sử dụng để lọc**, nhưng không bắt buộc phải xuất về ứng dụng. `order_id` cần có ở bước kiểm tra duy nhất/khử trùng nếu chưa có bảo đảm từ snapshot; chỉ được bỏ khỏi kết quả trung gian **sau khi** điều kiện đúng một dòng mỗi đơn đã được xác nhận.

Với định dạng lưu trữ theo cột như Parquet hoặc các column-store, bỏ các cột không dùng có thể giảm khối lượng I/O vật lý. Với bảng lưu theo dòng, lợi ích I/O vật lý phụ thuộc index và engine, nhưng thường vẫn giảm kích thước kết quả truyền về.

Không được bỏ các trường cần cho:

- Khóa join, khóa dedup, khóa groupBy hoặc phân vùng.
- So sánh thời gian, lọc ở bước sau, phân quyền hay kiểm chứng.
- Ghi log kiểm toán, đối chiếu nguồn hoặc tính toán mà hợp đồng bắt buộc.

**Projection pushdown** là chọn cột cần thiết trong từng giai đoạn. Một cột có thể cần ở nguồn để lọc nhưng không cần được chuyển sang giai đoạn sau. Việc loại cột cá nhân không cần dùng cũng giúp giảm phạm vi dữ liệu nhạy cảm được chia sẻ, với điều kiện không làm giảm khả năng kiểm chứng cần thiết.

## 5. Đẩy tổng hợp (aggregation pushdown)

Nếu chỉ cần số đơn và tổng tiền theo khu vực, có thể đặt phép tổng hợp tại database:

~~~sql
SELECT
    region,
    COUNT(*) AS paid_orders,
    SUM(net_amount_vnd) AS net_revenue_vnd
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :from_inclusive
  AND paid_at <  :to_exclusive
GROUP BY region;
~~~

Với hợp đồng ví dụ, nguồn trả **hai dòng** thay vì bốn đơn hợp lệ hay toàn bộ tám đơn đầu vào. Khi sản xuất có hàng triệu đơn và ít khu vực, số bản ghi phải truyền có thể giảm rất mạnh. Lợi ích thực tế còn phụ thuộc độ chọn lọc, số nhóm, chi phí CPU tại nguồn và cách thực thi của engine.

Tổng hợp tại nguồn chỉ an toàn khi:

- Đã xác nhận grain: một dòng cho một đơn; không có hiệu ứng nhân bản do join.
- Giá trị tiền là kiểu số chính xác, đơn vị và quy tắc làm tròn nhất quán.
- Điều kiện lọc, nhóm theo `region` và mốc dữ liệu tương đương với hợp đồng.
- Hàm tổng hợp được hỗ trợ với ngữ nghĩa giống yêu cầu. Ví dụ `COUNT(*)` đếm mọi dòng; `COUNT(amount)` không đếm dòng mà `amount` là SQL NULL.
- Không cần các dòng chi tiết cho phép kiểm tra hoặc phép toán phía sau mà bản tổng hợp không thể cung cấp.

### 5.1. Tổng hợp từng phần và tổng hợp cuối

Trong hệ phân tán, không nhất thiết dồn hết phép tính vào một máy. Các partition có thể tính **tổng hợp từng phần** rồi gộp kết quả:

~~~mermaid
flowchart TB
    P1["Partition 1"] --> A1["COUNT, SUM từng phần"]
    P2["Partition 2"] --> A2["COUNT, SUM từng phần"]
    P3["Partition 3"] --> A3["COUNT, SUM từng phần"]
    A1 --> F["Gộp theo khu vực"]
    A2 --> F
    A3 --> F
    F --> R["COUNT tổng; SUM tổng; tính tỷ lệ/trung bình sau"]
~~~

`COUNT` và `SUM` thường có thể gộp bằng cách cộng các trạng thái từng phần, với điều kiện các nhóm/partition không đếm trùng và các quy tắc số học phù hợp.

**Không lấy trung bình của các trung bình mà bỏ qua số lượng.** Ví dụ partition A có 1 đơn trị giá 100; partition B có 9 đơn, mỗi đơn trị giá 10. Trung bình toàn bộ là:

\[
\overline{x}=\frac{100+9\times10}{1+9}=19
\]

Trung bình đơn giản của hai giá trị trung bình từng partition là `(100 + 10)/2 = 55`, sai vì hai partition có số phần tử khác nhau. Trạng thái cần truyền cho một trung bình chính xác là **(sum, count)** rồi chia sau khi gộp.

Các phép như `COUNT(DISTINCT order_id)`, trung vị hoặc phân vị không phải lúc nào cũng gộp được bằng một số đơn giản. Đếm distinct chính xác có thể cần cấu trúc chứa các khóa hoặc chiến lược shuffle/dedup; dùng phác thảo xác suất (ví dụ HyperLogLog) chỉ khi hợp đồng cho phép **kết quả xấp xỉ và sai số**. `MIN` và `MAX` có thể gộp theo quy tắc riêng; các phép phụ thuộc thứ tự như “lấy sự kiện cuối cùng” cần một khóa thứ tự được định nghĩa.

### 5.2. Tổng hợp trước join có thể làm sai kết quả

Giả sử `orders` có một dòng mỗi đơn, còn `order_items` có nhiều dòng mỗi đơn. Nếu:

~~~sql
SELECT o.region, COUNT(*) AS order_count
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
GROUP BY o.region;
~~~

thì `COUNT(*)` đếm **dòng hàng sau join**, không phải số đơn. Đẩy `COUNT(*)` xuống một thời điểm bất kỳ cũng không khắc phục sai grain. Nếu cần số đơn, có thể dùng nguồn một dòng/đơn, khử trùng trước join, hoặc `COUNT(DISTINCT o.order_id)` nếu ngữ nghĩa và chi phí phù hợp.

Cần thận trọng với `LEFT JOIN`. Đặt điều kiện của bảng bên phải trong `WHERE` có thể loại những dòng không khớp và làm thay đổi kết quả:

~~~sql
-- Giữ tất cả khách hàng, kể cả khách chưa có đơn PAID.
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

Nếu chuyển `o.status = 'PAID'` sang `WHERE` thì các khách chưa có đơn PAID thường bị loại. Bởi vậy **không phải mọi phép lọc đều được phép hoán đổi qua join**; vị trí đặt điều kiện là một phần ngữ nghĩa truy vấn.

Tương tự, `HAVING COUNT(*) > 10` lọc **nhóm sau tổng hợp**, không thể tùy ý thay bằng một `WHERE` trên từng bản ghi. Phép pushdown cần bảo toàn **cấu trúc logic**, đặc biệt khi có outer join, window function, dedup hoặc aggregate phụ thuộc thứ tự.

## 6. Java: cùng mục tiêu, khác nơi thực thi

### 6.1. Tổng hợp cục bộ bằng Java Stream

Giả sử dữ liệu đã được đọc thành `List<Order>`, có schema hợp lệ và không trùng `orderId`. Ví dụ Java 17:

~~~java
import java.math.BigDecimal;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class PaidRevenueInMemory {
    public record Order(
            String orderId,
            String region,
            String status,
            Instant paidAt,
            BigDecimal netAmountVnd) {}

    public record Summary(long paidOrders, BigDecimal revenueVnd) {}

    public static SortedMap<String, Summary> summarize(
            List<Order> orders, LocalDate weekStart) {

        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("Week must start on Monday");
        }
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant from = weekStart.atStartOfDay(zone).toInstant();
        Instant until = weekStart.plusDays(7).atStartOfDay(zone).toInstant();

        Map<String, List<Order>> byRegion = orders.stream()
                .filter(o -> "PAID".equals(o.status()))
                .filter(o -> o.paidAt() != null
                          && !o.paidAt().isBefore(from)
                          && o.paidAt().isBefore(until))
                .collect(Collectors.groupingBy(
                        Order::region, TreeMap::new, Collectors.toList()));

        SortedMap<String, Summary> result = new TreeMap<>();
        byRegion.forEach((region, rows) -> {
            BigDecimal total = rows.stream()
                    .map(Order::netAmountVnd)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            result.put(region, new Summary(rows.size(), total));
        });
        return Collections.unmodifiableSortedMap(result);
    }
}
~~~

Code này biểu đạt rõ phép lọc và tổng hợp, rất hữu ích cho dữ liệu nhỏ và **kiểm chứng ngữ nghĩa**. Tuy nhiên, nếu `orders` được xây bằng cách kéo toàn bộ bảng nguồn về RAM, chi phí scan, mạng, heap và GC vẫn còn. Với tập lớn, việc gom trước vào `List<Order>` cũng tiêu thụ bộ nhớ theo số bản ghi; có thể cần streaming cursor hoặc nguồn tổng hợp.

Ví dụ dựa vào tiền điều kiện: `region` và `netAmountVnd` không null, `orderId` duy nhất, mã trạng thái đã được chuẩn hóa, snapshot và mốc thời gian rõ ràng. Nếu tiền điều kiện không đạt, phải kiểm tra/cách ly dữ liệu trước; không ngầm biến null thành 0 hoặc mất bản ghi để báo cáo trông đầy đủ.

### 6.2. Yêu cầu database tính trước và chỉ đọc kết quả

Đoạn JDBC dưới đây dùng đúng công thức tổng hợp tại nguồn. Giả sử `orders.paid_at` được lưu bằng kiểu thời gian có múi giờ hoặc kiểu tương đương có thể so với `OffsetDateTime` UTC, và driver hỗ trợ truyền `OffsetDateTime` cho tham số truy vấn.

~~~java
import java.math.BigDecimal;
import java.sql.*;
import java.time.*;
import java.util.*;

public final class PaidRevenueAtSource {
    public record Summary(long paidOrders, BigDecimal revenueVnd) {}

    public static SortedMap<String, Summary> summarize(
            Connection connection, LocalDate weekStart)
            throws SQLException {

        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("Week must start on Monday");
        }

        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant start = weekStart.atStartOfDay(businessZone).toInstant();
        Instant end = weekStart.plusDays(7)
                .atStartOfDay(businessZone).toInstant();

        String sql = """
                SELECT region,
                       COUNT(*) AS paid_orders,
                       SUM(net_amount_vnd) AS net_revenue_vnd
                  FROM orders
                 WHERE status = ?
                   AND paid_at >= ?
                   AND paid_at < ?
                 GROUP BY region
                """;

        SortedMap<String, Summary> result = new TreeMap<>();
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, "PAID");
            statement.setObject(2,
                    OffsetDateTime.ofInstant(start, ZoneOffset.UTC));
            statement.setObject(3,
                    OffsetDateTime.ofInstant(end, ZoneOffset.UTC));

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    String region = Objects.requireNonNull(
                            rows.getString("region"), "region");
                    long count = rows.getLong("paid_orders");
                    BigDecimal amount = Objects.requireNonNull(
                            rows.getBigDecimal("net_revenue_vnd"),
                            "net_revenue_vnd");

                    if (result.put(region, new Summary(count, amount)) != null) {
                        throw new SQLException("Duplicate group: " + region);
                    }
                }
            }
        }
        return Collections.unmodifiableSortedMap(result);
    }
}
~~~

Mã `PreparedStatement` truyền tham số, không ghép ngày hoặc giá trị người dùng thành chuỗi SQL. Việc lưu thời gian với/không có múi giờ và cách driver ánh xạ `OffsetDateTime` phụ thuộc DB cụ thể; phải kiểm thử trên schema thực tế để chắc chắn so sánh theo **cùng thời điểm tuyệt đối**. Một số hệ quản trị cần kiểu tham số hoặc phép chuyển đổi khác. Nếu cần snapshot nhất quán trong nhiều truy vấn, dùng cơ chế transaction/snapshot isolation tương ứng.

Hai phiên bản phải được so sánh trên **cùng snapshot**, cùng quy tắc status và cùng kỳ. Java Stream tính cục bộ không tự động chuyển thành SQL; đoạn JDBC là nơi hợp đồng pushdown được triển khai tường minh.

## 7. Chọn nơi xử lý: tiêu chí đánh giá và quyết định

Một phép toán có thể thực hiện ở tầng nguồn, ứng dụng, hoặc engine phân tán. Hãy đưa ra quyết định theo nhu cầu cụ thể:

| Tiêu chí | Có xu hướng đẩy gần nguồn khi… | Có thể giữ ở tầng sau khi… |
| --- | --- | --- |
| **Độ chọn lọc** (selectivity) | Lọc bỏ phần lớn bản ghi, giảm mạnh dữ liệu trả về | Hầu hết dòng đều cần hoặc dữ liệu đã ở tầng tính toán |
| **Độ rộng bản ghi** | Nhiều cột lớn nhưng chỉ dùng vài cột | Dữ liệu vốn nhỏ hoặc cần nhiều cột cho nghiệp vụ |
| **Số nhóm** (cardinality) | Hàng triệu dòng gộp thành ít nhóm | Số nhóm gần bằng số dòng, ít lợi ích truyền dữ liệu |
| **Khả năng nguồn** | Nguồn hỗ trợ đúng kiểu, hàm và pushdown | Nguồn không hỗ trợ hoặc connector làm sai khác ngữ nghĩa |
| **Tài nguyên** | CPU/I/O tại nguồn còn dư, giảm tải app và mạng | Nguồn là OLTP nhạy độ trễ, phép GROUP BY có thể cạnh tranh với giao dịch |
| **Dữ liệu phụ thuộc** | Filter/projection đủ trước join hoặc window | Cần đủ sự kiện/khóa để giải quyết trạng thái và đính chính |
| **Độ trễ và phân tán** | Di chuyển dữ liệu qua mạng hoặc vùng địa lý tốn kém | Dữ liệu đã nằm ở engine tính toán gần sink |
| **Quyền riêng tư** | Nguồn có thể loại sớm cột nhạy cảm không dùng | Trường nhạy cảm thực sự cần cho phép tính có thẩm quyền |

Một mô hình ước lượng đơn giản, chỉ để suy nghĩ về **khối lượng truyền**:

\[
B_{\text{raw}} \approx N \times W_{\text{row}}
\qquad
B_{\text{after aggregation}} \approx G \times W_{\text{group}}
\]

Trong đó `N` là số bản ghi đọc, `W_row` là kích thước bản ghi truyền, `G` là số nhóm đầu ra và `W_group` là kích thước một dòng tổng hợp. Đây không phải công thức đo thời gian chạy: còn nén, index, CPU, bộ nhớ, độ trễ mạng, spilling, cache và chi phí duy trì trạng thái.

**Ví dụ giả định để định hướng:** 10 triệu đơn với trung bình 500 byte mỗi dòng tương ứng khoảng 5 GB dữ liệu thô **trước các yếu tố nén và giao thức**. Nếu chỉ trả 20 nhóm nhỏ, lượng dữ liệu truyền có thể giảm nhiều bậc độ lớn. Dù vậy, cơ sở dữ liệu vẫn có thể phải quét lượng dữ liệu lớn để tạo tổng hợp. Phương án pushdown chỉ được chọn cuối cùng sau khi đo hoặc kiểm tra kế hoạch thực thi.

Một số lựa chọn thực tế:

- **Cơ sở dữ liệu OLTP:** đẩy điều kiện sargable và projection, nhưng cân nhắc không chạy GROUP BY nặng thường xuyên trên máy phục vụ giao dịch. Có thể sử dụng replica, materialized view, warehouse hoặc batch.
- **Data warehouse / SQL engine:** thường phù hợp cho scan theo cột, filter, group và join có optimizer; cần kiểm tra plan thay vì mặc định tin toàn bộ biểu thức đã được push.
- **Parquet / object storage:** tận dụng projection, predicate và partition pruning tại reader nếu connector hỗ trợ; các thống kê min/max chỉ giúp bỏ qua vùng dữ liệu khi điều kiện cho phép.
- **Java service:** phù hợp cho logic nghiệp vụ đặc thù mà nguồn không có, số liệu nhỏ, xử lý tương tác hoặc chuẩn hóa phức tạp có kiểm thử; phải tính chi phí nhận dữ liệu.
- **Spark/Flink và hệ phân tán:** đẩy filter/projection xuống connector; tổng hợp từng partition trước shuffle nếu phép gộp hợp lệ; quản lý state, memory và network.
- **Streaming:** filter sớm các sự kiện **thực sự không cần**, projection trường không dùng và tổng hợp cửa sổ theo event time khi hợp đồng cho phép; không làm mất sự kiện cần giải quyết trạng thái.

## 8. Lưu ý riêng cho streaming, batch và hệ phân tán

### 8.1. Batch: tối ưu nhưng phải tái lập được

Một batch report nên chốt `source_snapshot`, `contract_version`, khoảng thời gian, múi giờ và phiên bản dimension trước khi đẩy truy vấn. Chạy tại database hay Java chỉ được kỳ vọng cho kết quả tương đương nếu sử dụng **cùng tập bản ghi và quy tắc**. Khi nguồn được cập nhật trong lúc chạy, một truy vấn tổng hợp và một truy vấn kiểm tra theo thời điểm khác nhau có thể dùng hai ảnh dữ liệu khác nhau, làm việc đối chiếu vô nghĩa.

Nếu output được ghi xuống sink, retry phải dùng khóa kết quả hoặc commit phù hợp để tránh nhân bản. Đẩy aggregation xuống nguồn giúp giảm truyền dữ liệu, **không tự giải quyết** idempotency của đầu ra.

### 8.2. Streaming: lọc sớm không được xóa mất thông tin trạng thái

Giả sử nguồn gửi sự kiện `ORDER_CREATED`, `PAID`, `REFUNDED`, `CANCELED`. Nếu nghiệp vụ cần doanh thu của **trạng thái hiện tại**, việc chỉ giữ sự kiện PAID trước khi cập nhật state sẽ bỏ các sự kiện hoàn tiền/hủy sau đó. Phải tạo trạng thái theo `order_id` từ tất cả sự kiện cần thiết, xử lý out-of-order/duplicate, **rồi mới lọc các đơn hiện là PAID** hoặc dùng biến thể xử lý tăng/giảm tương đương.

Với tổng hợp theo cửa sổ thời gian, cần phân biệt event time và processing time, watermark, chính sách late event và cách công bố sửa đổi. Đẩy groupBy gần nguồn có thể giảm dữ liệu truyền nhưng tạo thêm **trạng thái theo key/window**, tiêu thụ bộ nhớ và cần checkpoint. Nếu sink chậm, backpressure vẫn phải điều tiết upstream; không mặc nhiên giảm độ trễ chỉ vì số dòng ra ít hơn.

### 8.3. Phân tán: tránh shuffle lớn nhưng giữ nguyên phép tính

Chỉ gửi các cột cần thiết và gộp sơ bộ trên từng partition có thể giảm dữ liệu shuffle. Tuy nhiên, để gộp chính xác cần bảo toàn:

- **Khóa nhóm:** cùng quy tắc normalize region trên mọi partition.
- **Dedup:** cùng một order_id không được đếm hai lần khi retry hoặc dữ liệu nằm trên nhiều partition.
- **Số học:** tổng tiền dùng số thập phân chính xác; tổng số thực có thể lệch do thứ tự cộng; nếu chấp nhận dung sai thì ghi rõ hợp đồng.
- **Dữ liệu đến muộn:** có chính sách cập nhật/retract cho kết quả cửa sổ đã công bố.
- **Lỗi:** sau checkpoint/restore phải xuất đúng một trạng thái kết quả có hiệu lực; không để gộp lại partial aggregate đã commit hai lần.

Đẩy tổng hợp từng phần trước một join chỉ an toàn nếu phép join không làm thay đổi grain hoặc có chứng minh tương đương. Với join một-nhiều hoặc outer join, kiểm tra cẩn thận nguồn nào có thể được tổng hợp sớm.

## 9. Cách kiểm chứng pushdown và hiệu quả thật

### 9.1. Xác nhận phép toán được đẩy thật

Không chỉ nhìn SQL hoặc code dự kiến. Tùy công nghệ, hãy xem:

- **SQL `EXPLAIN` / execution plan:** scan nào nhận điều kiện lọc, index/partition nào được dùng, aggregation chạy tại node nào, ước tính số dòng và chi phí. `EXPLAIN ANALYZE` ở một số DB thực sự thực thi truy vấn; chỉ chạy khi phù hợp với môi trường.
- **Connector hoặc distributed plan:** các trường được đọc, `PushedFilters`/`PushedAggregates` (nếu công cụ có báo cáo), partition pruning, số dòng sau mỗi operator, số byte shuffle.
- **Metrics runtime:** rows scanned, rows filtered, bytes read/transferred, peak memory, spill, CPU nguồn/ứng dụng, latency đầu-cuối, độ trễ đầu ra và lỗi/retry.
- **Tài nguyên đích:** số dòng sink, trạng thái transaction/commit, số duplicate/rejected/late events và phiên bản kết quả.

Một optimizer có thể **đẩy một phần** biểu thức: chẳng hạn nguồn xử lý `paid_at >= ?`, còn một điều kiện phức tạp phải thực thi ở Java. Đánh giá theo kế hoạch thực tế; nếu phép lọc bị chia ở nhiều tầng, giữ thứ tự tương đương và metadata đủ để kiểm chứng.

### 9.2. So sánh kết quả trước khi so tốc độ

Một quy trình xác minh có thể thực hiện trong môi trường dữ liệu thử:

1. Chốt cùng snapshot, phiên bản schema, phạm vi thời gian và logic nghiệp vụ. Xác nhận một bản ghi mỗi `order_id` ở đầu vào của ví dụ.
2. Tạo kết quả tham chiếu bằng xử lý cục bộ hoặc một truy vấn đã được xác nhận đúng; không dùng số liệu nguồn thay đổi liên tục.
3. Chạy phương án pushdown với cùng tập đầu vào. So sánh theo khóa `region`: tập nhóm, `paid_orders` và `net_revenue_vnd` phải bằng nhau chính xác theo kiểu dữ liệu đã chọn.
4. Kiểm tra bất biến: tổng số đơn theo khu vực bằng tổng số đơn hợp lệ; tổng doanh thu theo khu vực bằng tổng doanh thu hợp lệ; nhóm không có đơn xử lý theo đúng hợp đồng (vắng dòng hoặc có dòng với 0).
5. Sau khi kết quả tương đương, đo nhiều lần trong điều kiện tải thích hợp: lượng dữ liệu truyền, độ trễ, CPU/memory/IO của cả nguồn lẫn ứng dụng. Đánh giá thêm khi số nhóm nhiều và filter ít chọn lọc.
6. Ghi nhận quyết định đặt phép toán tại đâu, điều kiện khi nào cần đo lại và giới hạn của phương án.

**Các ca kiểm thử ranh giới nên có:**

| Tình huống | Kỳ vọng |
| --- | --- |
| `paid_at` đúng đầu tuần | Được tính |
| `paid_at` đúng cuối tuần (thứ Hai kế tiếp 00:00) | Không thuộc tuần trước |
| Đơn `PENDING`, `REFUNDED` dù có tiền | Không thuộc tập `PAID` theo hợp đồng ví dụ |
| Tiền bằng `0` nhưng đơn PAID | Vẫn tăng `paid_orders`; thêm 0 vào tổng |
| Một đơn có hai revision hoặc join ra hai dòng | Phát hiện, giải quyết theo grain trước khi tổng hợp |
| `net_amount_vnd` null dù hợp đồng cấm | Báo lỗi chất lượng, không tự coi null = 0 |
| Đổi timezone mặc định của DB hoặc app | Kết quả vẫn dựa trên khoảng Asia/Ho_Chi_Minh đã chốt |
| Đổi thứ tự dòng hoặc số partition | Tổng nguyên và tiền chính xác theo từng nhóm không đổi |
| Nguồn chưa hỗ trợ một predicate | Phép còn lại chạy ở tầng thích hợp mà vẫn bảo toàn ngữ nghĩa |
| Join `LEFT JOIN` rồi đẩy lọc từ `ON` sang `WHERE` | Kiểm thử phát hiện thay đổi tập khách không có đơn khớp |
| Cửa sổ streaming có sự kiện REFUNDED đến muộn | Được điều chỉnh theo chính sách trạng thái và phiên bản công bố |

### 9.3. Các dấu hiệu tối ưu sai

- Query trả ít dòng nhưng database phải giữ quá nhiều trạng thái, làm tăng độ trễ của giao dịch quan trọng.
- Tổng hợp sớm khiến không còn khóa dedup, trường kiểm chứng hoặc chi tiết cần cho bước join sau.
- Predicate dùng hàm trên cột làm mất khả năng pruning/index hoặc chuyển đổi ngày sai múi giờ.
- `SELECT *` lấy cả dữ liệu cá nhân dù báo cáo chỉ cần vài cột.
- Tổng hợp theo dòng sự kiện thay vì đơn hàng, làm `COUNT(*)` phình lên sau join.
- Phép đếm, làm tròn, null hoặc collation giữa Java và SQL cho kết quả khác nhau mà không được mô tả trong hợp đồng.
- Đẩy lọc ở streaming trước cập nhật trạng thái làm mất sự kiện hủy/hoàn tiền, khiến tổng cửa sổ không thể hiệu chỉnh.

## 10. Bài thực hành và câu hỏi tự kiểm tra

**Tình huống A — Chỉ chuyển dữ liệu cần thiết.** Bảng có 5 triệu đơn, gồm nhiều cột lớn, ứng dụng chỉ xuất `region` và số đơn PAID trong một tuần. Nguồn hỗ trợ lọc và groupBy chính xác. Nên cân nhắc **WHERE + GROUP BY ngay tại nguồn** và chỉ trả `region, COUNT(*)`, sau khi kiểm tra grain, snapshot và việc tính nguồn có làm quá tải hệ thống hay không. Không có cơ sở để khẳng định sẽ tăng tốc một con số cụ thể khi chưa đo.

**Tình huống B — Trung bình từ hai partition.** Partition A có 2 đơn, doanh thu lần lượt 100 và 100; partition B có 8 đơn, doanh thu mỗi đơn 10. Trung bình tổng thể là `(200 + 80) / 10 = 28`, không phải trung bình của 100 và 10 bằng 55. Cần truyền **sum và count** rồi chia sau gộp.

**Tình huống C — Lọc streaming.** Pipeline chỉ giữ sự kiện PAID trước khi dựng trạng thái hiện hành của đơn. Vài phút sau xuất hiện sự kiện REFUNDED cùng order_id. Nếu hợp đồng đo doanh thu các đơn **hiện PAID**, cách lọc sớm trên là **sai** vì mất thông tin đổi trạng thái. Giữ và xử lý các sự kiện có ảnh hưởng đến trạng thái trước khi lọc kết quả cuối.

**Tình huống D — Lựa chọn cột.** Một truy vấn cần join theo `order_id` trước khi groupBy theo `region`. Có thể loại `order_id` khỏi dữ liệu đưa tới join không? **Không**, nếu khóa này vẫn cần để ghép đúng đơn và kiểm chứng trùng. Có thể bỏ nó **sau khi** phép join và kiểm soát grain đã hoàn tất nếu các bước còn lại không cần.

Khi thiết kế luồng xử lý, hãy đặt câu hỏi theo thứ tự: **đầu ra cần bảo toàn ngữ nghĩa gì, phép toán nào làm giảm dữ liệu sớm, nguồn có thực thi tương đương hay không, và kế hoạch đo đạc cho biết lợi ích thực tế là bao nhiêu**. Lọc, lựa chọn cột và tổng hợp nên được đẩy tới nơi giúp giảm chi phí tổng thể mà vẫn giữ đúng kết quả, khả năng kiểm chứng và hành vi khi lỗi.
