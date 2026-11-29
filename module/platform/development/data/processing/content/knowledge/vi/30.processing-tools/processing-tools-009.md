# Chọn SQL hoặc công cụ xử lý dữ liệu theo vị trí tính toán

Trong chương **Công cụ xử lý** của module **DATA_PROCESSING**, một pipeline có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu bằng **SQL**, **Java Collections và Stream API**, một công cụ batch như **Spring Batch**, hoặc nền tảng streaming/phân tán. Chọn công cụ không chỉ là chọn ngôn ngữ lập trình: điều quan trọng là **phép tính nên diễn ra ở đâu, dữ liệu đang nằm ở đâu và cần di chuyển bao nhiêu dữ liệu**.

Một quy tắc khởi đầu hữu ích là **đẩy phép lọc, chiếu cột, join và tổng hợp phù hợp đến gần nơi lưu dữ liệu**, sau đó đưa phần dữ liệu thật sự cần thiết sang ứng dụng Java để xử lý nghiệp vụ hoặc tích hợp dịch vụ ngoài. Quy tắc này không tuyệt đối: database cũng có giới hạn tài nguyên, một số bước rất khó biểu đạt bằng SQL, và pipeline đôi khi phải xử lý sự kiện liên tục hoặc dữ liệu nằm trên nhiều máy.

Sau bài này, bạn sẽ:

- Phân biệt **compute locality** (vị trí thực thi phép tính) và **data locality** (vị trí dữ liệu).
- Chọn SQL, Java, công cụ batch hay nền tảng phân tán dựa trên chi phí truyền dữ liệu, tài nguyên, độ trễ, tính đúng và khả năng phục hồi.
- Biết khi nào nên thực hiện **predicate pushdown**, **projection pushdown**, **aggregation pushdown** hoặc **join pushdown**.
- So sánh một phép lọc và tổng hợp bằng SQL với Java Stream API trên cùng tập dữ liệu.
- Thiết kế pipeline lai giữa DB, Java và dịch vụ ngoài, có giới hạn đồng thời, transaction và kiểm chứng kết quả.
- Nhận diện những khác biệt về `NULL`, kiểu số, múi giờ, thứ tự, snapshot và xử lý lỗi có thể khiến hai cách triển khai cho kết quả khác nhau.

## 1. Vị trí tính toán ảnh hưởng thế nào đến pipeline?

Giả sử bảng `orders` trong PostgreSQL có 20 triệu giao dịch. Một job chỉ cần tổng doanh thu theo vùng cho một ngày. Có hai hướng triển khai:

**Cách A — Chuyển nhiều dữ liệu về Java rồi tính:**

```mermaid
flowchart LR
    DB1[("Database: bảng orders")] -->|Nhiều dòng qua mạng| APP1["Ứng dụng Java"]
    APP1 --> F1["Stream filter / map / groupBy"]
    F1 --> OUT1["Báo cáo theo vùng"]
```

**Cách B — Để database lọc và tổng hợp:**

```mermaid
flowchart LR
    DB2[("Database: bảng orders")] --> SQL2["SQL WHERE + GROUP BY"]
    SQL2 -->|Ít dòng kết quả| APP2["Ứng dụng Java"]
    APP2 --> OUT2["Kiểm tra / xuất báo cáo"]
```

Cách B thường giảm đáng kể số dòng truyền qua mạng và bộ nhớ cần giữ trong ứng dụng. Tuy nhiên, nó tiêu thụ CPU, I/O và bộ nhớ bên DB. Nếu truy vấn tổng hợp quá nặng, chạy vào giờ cao điểm có thể ảnh hưởng các giao dịch trực tuyến. Khi đó, một read replica, hệ thống phân tích dữ liệu hoặc batch engine đọc dữ liệu từ một bản sao có thể phù hợp hơn.

**Điểm cốt lõi:** Tối ưu toàn pipeline, bao gồm cả nguồn, mạng, ứng dụng, hệ thống đích và yêu cầu vận hành; không chỉ tối ưu thời gian của một hàm Java hay một câu SQL.

## 2. Các nơi có thể thực thi phép tính

| Vị trí tính toán | Công cụ tiêu biểu | Thế mạnh | Giới hạn chính |
| --- | --- | --- | --- |
| **Trong database** | SQL, view, stored query, analytic SQL | Lọc, join, tổng hợp gần bảng và index; giảm dữ liệu trả về | Có thể gây tải DB; một số logic nghiệp vụ khó diễn đạt |
| **Trong JVM của ứng dụng** | Java Collections, Stream API, JDBC | Biến đổi tùy biến, tích hợp thư viện, kiểm thử nghiệp vụ, kiểm soát luồng | Phải chuyển dữ liệu về; RAM và CPU ứng dụng hữu hạn |
| **Trong batch worker** | Spring Batch: Reader/Processor/Writer | Chunk, restart, transaction, skip/retry, quản lý job | Cần thiết kế đọc/ghi, checkpoint và idempotency |
| **Trong engine xử lý phân tán** | Spark, Flink, engine phân tán khác | Xử lý tập lớn hoặc trạng thái phân tán vượt năng lực một máy | Chi phí shuffle, network, điều phối, checkpoint |
| **Trong streaming pipeline** | Kafka Streams, Flink, hệ thống stream tương đương | Sự kiện liên tục, xử lý incremental, cửa sổ thời gian và trạng thái | Event time, dữ liệu đến trễ, ordering, state recovery phức tạp |

Trong thực tế, **một pipeline có thể kết hợp nhiều vị trí**: DB lọc nhanh theo thời gian; Java gọi API làm giàu; batch worker chuẩn hóa và lưu staging; SQL tổng hợp trên dữ liệu đã chuẩn hóa; một job khác xuất báo cáo.

### "Đặt tính toán gần dữ liệu" không có nghĩa "mọi thứ phải viết bằng SQL"

Chỉ nên đẩy phép tính xuống database khi nó phù hợp với khả năng thực thi và tài nguyên của DB. Ví dụ, một quy tắc phát hiện gian lận cần gọi mô hình ML nội bộ hoặc HTTP API thường phù hợp với worker Java hơn việc gọi dịch vụ ngoài từ stored procedure trong database. Ngược lại, tải toàn bộ bảng lên JVM chỉ để `WHERE status = 'PAID'` là bỏ qua khả năng lọc ngay tại nguồn.

## 3. Bốn kỹ thuật đẩy phép tính về nguồn dữ liệu

### 3.1. Predicate pushdown: lọc càng sớm càng tốt

Thay vì chạy:

```sql
SELECT order_id, status, amount_vnd, region, created_at
FROM orders;
```

rồi dùng `stream().filter(...)` để chọn một ngày và trạng thái thanh toán, hãy gửi điều kiện lọc xuống DB:

```sql
SELECT order_id, amount_vnd, region
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00';
```

Đây là ví dụ cú pháp **PostgreSQL**. Khoảng thời gian **[bắt đầu, kết thúc)** giúp không trùng bản ghi tại ranh giới hai ngày. Một ngày nghiệp vụ theo múi giờ Việt Nam cần chuyển chính xác hai mốc ngày tại `Asia/Ho_Chi_Minh` sang `Instant`/UTC trước khi truy vấn; không được mặc định "ngày ở Việt Nam" chính là "ngày UTC".

Không phải mọi điều kiện đều được thực thi sớm: database optimizer sẽ quyết định kế hoạch thực tế. Có thể kiểm tra bằng `EXPLAIN` và chỉ số I/O.

### 3.2. Projection pushdown: chỉ lấy cột cần thiết

Nếu pipeline chỉ cần `order_id`, `amount_vnd` và `region`, tránh `SELECT *`. Dù số hàng không đổi, giảm số cột giúp giảm dữ liệu truyền, chi phí giải mã JDBC và lượng dữ liệu giữ trong bộ nhớ JVM.

```sql
SELECT order_id, amount_vnd, region
FROM orders
WHERE status = 'PAID';
```

Điều này còn giúp tránh vô tình đưa dữ liệu nhạy cảm như địa chỉ, số điện thoại hoặc thông tin thanh toán không phục vụ mục tiêu xử lý sang ứng dụng khác.

### 3.3. Aggregation pushdown: tổng hợp ở nơi dữ liệu đang nằm

Khi cần số giao dịch và doanh thu theo vùng, hãy để DB thực hiện `GROUP BY`:

```sql
SELECT region,
       COUNT(*) AS order_count,
       SUM(amount_vnd) AS revenue_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

DB có thể sử dụng thuật toán hash aggregation hoặc sort aggregation, chọn cách truy cập phù hợp với thống kê và index. Kết quả chuyển về chỉ còn số dòng tương ứng các nhóm, thay vì toàn bộ giao dịch. Nhưng nếu số nhóm gần bằng số dòng (ví dụ group theo ID duy nhất) thì lợi ích giảm dữ liệu sẽ nhỏ hơn.

### 3.4. Join pushdown: ghép bảng tại nơi có thể truy cập cả hai phía

Ví dụ DB lưu `orders` và `customers`:

```sql
SELECT o.order_id, o.amount_vnd, c.segment
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

Khi hai bảng cùng nằm trong DB và có khóa join phù hợp, SQL cho optimizer cơ hội chọn join strategy và giảm số vòng đi mạng. So sánh với Java thực hiện một truy vấn `SELECT customer ...` cho **mỗi đơn hàng** có thể tạo vấn đề **N+1 queries**.

Nếu phía cần join nằm trong HTTP API khác, không thể giả định SQL có quyền hoặc khả năng truy cập. Khi ấy nên cân nhắc **bulk lookup**, cache có thời hạn, đồng bộ bảng tra cứu về kho dữ liệu, hoặc bước làm giàu chuyên dụng trong Java.

**Không pushdown bằng mọi giá:** Nếu join tạo bùng nổ số hàng do quan hệ một-nhiều, hoặc việc join qua DB khác gây truyền dữ liệu phân tán rất lớn, hãy xét lại thứ tự lọc, cardinality và nơi thực thi.

## 4. Ví dụ đầy đủ: tính doanh thu theo vùng bằng SQL

Giả sử bài toán thống kê đơn đã thanh toán trong ngày **28/11/2026 theo UTC**. Dữ liệu mẫu có năm đơn:

| order_id | region | status | amount_vnd | created_at (UTC) |
| ---: | --- | --- | ---: | --- |
| 1 | HN | PAID | 100000 | 2026-11-28 02:00 |
| 2 | HCM | PAID | 120000 | 2026-11-28 03:00 |
| 3 | HCM | PAID | 30000 | 2026-11-28 18:00 |
| 4 | HN | CANCELLED | 40000 | 2026-11-28 19:00 |
| 5 | HN | PAID | 60000 | 2026-11-29 00:00 |

### 4.1. Tạo dữ liệu thử bằng PostgreSQL

```sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    region      VARCHAR(12) NOT NULL,
    status      VARCHAR(16) NOT NULL,
    amount_vnd  NUMERIC(18, 0) NOT NULL CHECK (amount_vnd >= 0),
    created_at  TIMESTAMPTZ NOT NULL
);

INSERT INTO orders
    (order_id, region, status, amount_vnd, created_at)
VALUES
    (1, 'HN',  'PAID',      100000, '2026-11-28 02:00:00+00'),
    (2, 'HCM', 'PAID',      120000, '2026-11-28 03:00:00+00'),
    (3, 'HCM', 'PAID',       30000, '2026-11-28 18:00:00+00'),
    (4, 'HN',  'CANCELLED',  40000, '2026-11-28 19:00:00+00'),
    (5, 'HN',  'PAID',       60000, '2026-11-29 00:00:00+00');
```

Ví dụ này giả định bảng `orders` chưa tồn tại trong môi trường thực hành. Đối với database sản xuất, cần chạy truy vấn đọc trên dữ liệu có thật và tuân thủ cách quản lý schema của hệ thống.

### 4.2. Truy vấn tổng hợp tại DB

```sql
SELECT
    region,
    COUNT(*) AS order_count,
    SUM(amount_vnd) AS revenue_vnd
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00'
GROUP BY region
ORDER BY region;
```

Kết quả:

```text
region | order_count | revenue_vnd
-------+-------------+------------
HCM    | 2           | 150000
HN     | 1           | 100000
```

Đơn số 4 bị loại vì trạng thái `CANCELLED`, đơn số 5 bị loại vì nằm đúng thời điểm bắt đầu ngày kế tiếp. Tổng phải là **3 đơn, 250.000 VND**.

**Ưu điểm:** Ứng dụng chỉ nhận hai dòng tổng hợp. DB đảm nhiệm lọc thời gian, nhóm và cộng số tiền với kiểu `NUMERIC` chính xác cho nghiệp vụ tiền tệ.

**Giới hạn:** Nếu DB đang chịu tải OLTP nặng, toàn bộ scan/aggregation có thể tiêu thụ CPU và I/O đáng kể. Cần đánh giá execution plan và chọn thời điểm chạy hoặc hệ thống đọc phù hợp.

### 4.3. Tham số hóa khi thực thi từ JDBC

Không nối `from`/`to` hoặc giá trị đầu vào người dùng trực tiếp vào SQL. Dùng `PreparedStatement`:

```java
String sql = """
    SELECT region, COUNT(*) AS order_count,
           SUM(amount_vnd) AS revenue_vnd
    FROM orders
    WHERE status = ?
      AND created_at >= ?
      AND created_at < ?
    GROUP BY region
    ORDER BY region
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");
    statement.setTimestamp(2, Timestamp.from(fromInstant));
    statement.setTimestamp(3, Timestamp.from(toInstant));

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            String region = rs.getString("region");
            long count = rs.getLong("order_count");
            BigDecimal revenue = rs.getBigDecimal("revenue_vnd");
            System.out.printf(
                "%s: %d đơn, %s VND%n",
                region, count, revenue.toPlainString()
            );
        }
    }
}
```

Đoạn JDBC này nằm trong một phương thức có biến `dataSource`, `fromInstant`, `toInstant`, xử lý `SQLException` và các import `java.sql.*`, `java.math.BigDecimal`, `javax.sql.DataSource`. Khi thực thi `TIMESTAMPTZ`, cần làm rõ cách JDBC driver ánh xạ `Timestamp` và múi giờ; đối với thời điểm tuyệt đối, nên kiểm thử hai đầu mốc bằng `Instant` và dùng cơ chế bind kiểu thời gian phù hợp driver. Trong ứng dụng thực, không mở connection chỉ để giữ chờ HTTP API; đọc kết quả cần thiết rồi trả connection về pool.

## 5. Cùng bài toán bằng Java Stream API

Khi toàn bộ dữ liệu đã ở trong bộ nhớ JVM, quy tắc nghiệp vụ còn tùy biến hoặc cần phối hợp các đối tượng Java khác, có thể lọc và tổng hợp với Stream API. Ví dụ **chạy được với JDK 17**, dùng cùng năm đơn hàng như SQL:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class RevenueByRegionExample {
    record Order(
        long id,
        String region,
        String status,
        BigDecimal amountVnd,
        Instant createdAt
    ) {}

    record Revenue(long orderCount, BigDecimal revenueVnd) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(1, "HN", "PAID",
                new BigDecimal("100000"),
                Instant.parse("2026-11-28T02:00:00Z")),
            new Order(2, "HCM", "PAID",
                new BigDecimal("120000"),
                Instant.parse("2026-11-28T03:00:00Z")),
            new Order(3, "HCM", "PAID",
                new BigDecimal("30000"),
                Instant.parse("2026-11-28T18:00:00Z")),
            new Order(4, "HN", "CANCELLED",
                new BigDecimal("40000"),
                Instant.parse("2026-11-28T19:00:00Z")),
            new Order(5, "HN", "PAID",
                new BigDecimal("60000"),
                Instant.parse("2026-11-29T00:00:00Z"))
        );

        Instant from = Instant.parse("2026-11-28T00:00:00Z");
        Instant to = Instant.parse("2026-11-29T00:00:00Z");

        Map<String, Revenue> byRegion = orders.stream()
            .filter(o -> "PAID".equals(o.status()))
            .filter(o -> !o.createdAt().isBefore(from)
                && o.createdAt().isBefore(to))
            .collect(Collectors.groupingBy(
                Order::region,
                TreeMap::new,
                Collectors.teeing(
                    Collectors.counting(),
                    Collectors.mapping(
                        Order::amountVnd,
                        Collectors.reducing(
                            BigDecimal.ZERO, BigDecimal::add
                        )
                    ),
                    Revenue::new
                )
            ));

        byRegion.forEach((region, revenue) ->
            System.out.printf(
                "%s: %d đơn, %s VND%n",
                region,
                revenue.orderCount(),
                revenue.revenueVnd().toPlainString()
            )
        );
    }
}
```

Kết quả:

```text
HCM: 2 đơn, 150000 VND
HN: 1 đơn, 100000 VND
```

Trong mã Java:

- `filter` tương ứng với `WHERE` của SQL; mốc `from` được lấy, còn mốc `to` bị loại.
- `groupingBy` tương ứng với `GROUP BY`; `Collectors.counting()` đếm phần tử mỗi nhóm.
- `Collectors.mapping` trích số tiền, `reducing` cộng từng `BigDecimal`; `teeing` kết hợp count và sum thành một `Revenue`.
- `TreeMap` chỉ giúp in tên vùng theo thứ tự; bản thân SQL cũng cần `ORDER BY` nếu muốn thứ tự đầu ra xác định.
- Các record và danh sách dùng `List.of` giúp trình bày một phép biến đổi thuần túy, không sửa trạng thái chia sẻ.

**Chọn Java ở đây khi nào?** Khi đơn hàng đã nằm trong RAM (ví dụ đã nhận từ một service hoặc là một chunk nhỏ), cần viết logic nghiệp vụ không thuận tiện biểu đạt bằng SQL, hoặc cần phối hợp nhiều nguồn không cùng DB. Nếu để chạy phép tổng hợp này mà trước tiên phải tải hàng triệu dòng từ DB sang JVM, cần so sánh chi phí truyền dữ liệu và bộ nhớ với truy vấn `GROUP BY` ở DB.

### Đặc tính khác nhau về phép tính

Hai cách có thể trả kết quả như nhau trên dữ liệu mẫu nhưng vẫn có ngữ nghĩa khác trong dữ liệu thật:

| Khía cạnh | SQL | Java Stream API |
| --- | --- | --- |
| `NULL` | `SUM` bỏ qua `NULL`, `COUNT(*)` đếm mọi dòng; logic `WHERE` có ba trạng thái đúng/sai/unknown | Có `null` thực sự; truy cập sai có thể ném `NullPointerException` |
| Số tiền | `NUMERIC/DECIMAL` thích hợp phép tính chính xác | Dùng `BigDecimal`; tránh `double` cho tiền |
| Chuỗi | Phụ thuộc collation, kiểu cột và quy tắc so sánh DB | `String.equals` phân biệt chữ hoa/thường trừ khi chuẩn hóa |
| Thời gian | Phụ thuộc kiểu `TIMESTAMP`/`TIMESTAMPTZ`, timezone phiên kết nối | `Instant` là thời điểm UTC; timezone phải chọn rõ khi tạo mốc |
| Thứ tự | Không mặc định bảo đảm; cần `ORDER BY` | Stream có thứ tự duyệt nếu nguồn có encounter order, nhưng `groupingBy` không mặc nhiên tạo thứ tự nhóm |
| Lỗi / transaction | Query chạy trong transaction DB theo cấu hình isolation | Stream không tự cung cấp transaction hay checkpoint |

Ví dụ khi không có dòng phù hợp: truy vấn `GROUP BY region` trả **không dòng nào**, còn Java trả **map rỗng**. Nhưng một truy vấn chỉ có `SELECT SUM(amount_vnd)` mà không `GROUP BY` có thể trả **một hàng chứa `NULL`** khi tập lọc rỗng; nếu muốn 0, cân nhắc `COALESCE(SUM(amount_vnd), 0)`. Việc đối soát phải kiểm tra đúng cấu trúc kết quả và quy tắc mặc định.

## 6. Cân nhắc chi phí truyền dữ liệu, CPU, RAM và I/O

Giả sử bảng có **2 triệu dòng**, mỗi dòng trả về từ DB trung bình khoảng **600 byte** khi truyền. Nếu tải hết sang Java, lượng dữ liệu thô ước tính:

```text
2.000.000 dòng × 600 byte ≈ 1.200.000.000 byte ≈ 1,2 GB
```

Nếu một điều kiện chọn chỉ giữ **10.000 dòng**, mỗi dòng chỉ cần ba cột với trung bình **120 byte**, phép lọc và chiếu cột ngay trong DB có thể giảm phần dữ liệu gửi về xuống:

```text
10.000 dòng × 120 byte ≈ 1.200.000 byte ≈ 1,2 MB
```

Đây là con số **minh họa để so sánh bậc độ lớn**, chưa tính protocol, encoding, compression, representation của JDBC hay chi phí đọc dữ liệu trên đĩa. Nếu chỉ cần tổng hợp thành vài chục nhóm, truyền dữ liệu có thể ít hơn nữa.

Một cách phân tích chi phí hữu ích:

```text
Tổng thời gian pipeline ≈
  thời gian đọc tại nguồn
  + thời gian truyền qua mạng
  + thời gian CPU/biến đổi
  + thời gian ghi xuống đích
  + thời gian chờ hàng đợi / tài nguyên
```

Các công đoạn có thể chồng lấp nhờ streaming hoặc bất đồng bộ, vì vậy công thức là mô hình tư duy, **không phải phương trình dự báo chính xác**. Cần đo throughput, p95/p99 latency, số byte truyền, peak memory, CPU, số lượt truy vấn và thời gian chờ connection.

### Khi pushdown có thể gây hại

- DB đang phục vụ giao dịch trực tuyến, còn truy vấn group/join lớn có thể làm thiếu CPU/I/O cho request quan trọng.
- Query dùng biểu thức hoặc `JOIN` khiến optimizer không tận dụng được index, phải scan hoặc tạo kết quả trung gian rất lớn.
- Dữ liệu liên quan được phân tán giữa nhiều database/cluster; kéo dữ liệu qua liên kết DB-to-DB có thể tốn hơn một bước staging có kiểm soát.
- Logic yêu cầu gọi API ngoài cho từng item, biến đổi file nhị phân hoặc dùng thư viện Java đặc thù.
- Có yêu cầu cách ly workload phân tích với DB giao dịch, ví dụ cần read replica, kho phân tích hoặc worker xử lý định kỳ.

**Tiêu chí thực tế:** Đẩy xuống DB phần có thể thực thi hiệu quả và an toàn; chuyển sang worker phần phù hợp với đặc tính nghiệp vụ hoặc năng lực tài nguyên khác.

## 7. Chia pipeline lai theo ranh giới tính toán

Một pipeline thường gồm nhiều công đoạn. Ví dụ **làm giàu báo cáo giao dịch bằng phân khúc khách hàng từ API ngoài**:

```mermaid
flowchart TD
    A[("DB giao dịch")] --> B["SQL: lọc ngày + trạng thái, chọn cột"]
    B --> C["Java batch reader: đọc theo chunk"]
    C --> D["Processor: chuẩn hóa + kiểm tra"]
    D --> E["API lookup: rate/concurrency limit"]
    E --> F["Writer: staging / upsert có transaction"]
    F --> G[("Bảng kết quả")]
    G --> H["SQL: group/join/aggregate"]
    H --> I["Đối soát và xuất báo cáo"]
```

Tại mỗi ranh giới, hãy đặt câu hỏi:

1. **Dữ liệu ở đâu?** DB chính, read replica, object storage, cache, topic sự kiện hay ứng dụng.
2. **Phép tính cần gì?** Lọc/join SQL, parse tài liệu, thuật toán Java, gọi API, stateful window.
3. **Phải chuyển bao nhiêu byte?** Có thể lọc, chọn cột, aggregate hoặc nén trước khi gửi không?
4. **Ai giữ trạng thái?** Cursor, offset, chunk checkpoint, watermark, bảng staging.
5. **Nếu lỗi ở giữa?** Có thể retry/restart mà không ghi trùng hoặc làm mất dữ liệu không?
6. **Tài nguyên nào có hạn mức?** DB connection, API request/giây, CPU, RAM, executor queue.

Một cách phân bổ hợp lý:

| Công đoạn | Vị trí gợi ý | Lý do |
| --- | --- | --- |
| Lọc ngày, trạng thái, cột đầu vào | SQL tại DB | Giảm lượng dữ liệu cần đọc sang worker |
| Join hai bảng lớn cùng DB | SQL nếu kế hoạch truy vấn phù hợp | Tránh N+1, tận dụng optimizer |
| Parse JSON tùy biến, quy tắc nghiệp vụ phức tạp | Java processor | Dễ dùng thư viện, kiểm thử, quản lý version quy tắc |
| Lookup khách hàng qua API ngoài | Worker Java có rate/concurrency limiter | Chủ động timeout, retry, backpressure, cache |
| Ghi kết quả từng chunk | Batch writer vào staging/DB | Có thể quản lý transaction, restart, idempotency |
| Tổng hợp từ dữ liệu staging đã chuẩn hóa | SQL | Kết quả nhỏ, tận dụng `GROUP BY` |
| Ghép dữ liệu khổng lồ trên nhiều máy | Engine phân tán | Chia partition, dùng shuffle có kiểm soát |

### Hạn chế N+1 queries và ranh giới giao dịch

Tránh phương án Java xử lý 1 triệu item và gọi DB từng lần để lấy cùng một bảng tra cứu nếu có thể join trực tiếp hoặc prefetch theo batch. Nếu dữ liệu tham chiếu nhỏ và ít đổi, nạp thành `Map<K,V>` không thể sửa rồi tra cứu trong processor thường giảm lượt đi mạng. Nếu bảng tra cứu rất lớn, cần chọn query bulk, phân trang, staging hoặc join gần nơi dữ liệu đang lưu.

Không giữ một DB transaction mở suốt thời gian chờ HTTP API bên ngoài: điều này có thể kéo dài khóa và chiếm connection. Nên chia rõ bước đọc/ghi và việc làm giàu bên ngoài, rồi lưu kết quả với khóa idempotency hoặc cơ chế giao dịch phù hợp. Một transaction SQL **không thể tự rollback** request HTTP đã gửi.

## 8. SQL + JDBC: kéo dữ liệu về Java mà vẫn kiểm soát bộ nhớ

Khi cần chuyển đổi chuyên biệt trong Java nhưng nguồn chứa hàng triệu item, không nên gọi `getResultList()` hoặc `toList()` cho toàn bộ nguồn nếu kích thước vượt khả năng RAM. Có thể đọc `ResultSet` từng dòng, xử lý từng chunk rồi ghi kết quả.

Ví dụ ý tưởng:

```java
String sql = """
    SELECT order_id, region, amount_vnd, created_at
    FROM orders
    WHERE status = ?
      AND created_at >= ?
      AND created_at < ?
    ORDER BY order_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setString(1, "PAID");
    statement.setTimestamp(2, Timestamp.from(fromInstant));
    statement.setTimestamp(3, Timestamp.from(toInstant));
    statement.setFetchSize(500);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            long id = rows.getLong("order_id");
            String region = rows.getString("region");
            BigDecimal amount = rows.getBigDecimal("amount_vnd");

            // Chuyển từng item hoặc thêm vào buffer chunk có giới hạn.
            processOne(id, region, amount);
        }
    }
}
```

Đoạn mã giả định đã có `DataSource`, `processOne`, hai mốc `Instant` cùng import JDBC; nó mô tả **cách dùng** chứ không phải một chương trình đầy đủ. `setFetchSize(500)` là gợi ý cho driver, **không bảo đảm** driver sẽ streaming với 500 bản ghi ở mọi chế độ. Với PostgreSQL JDBC, cơ chế cursor fetch còn phụ thuộc cấu hình transaction/autocommit, forward-only result set và các yêu cầu cụ thể của driver. Cần kiểm tra tài liệu driver đang dùng, số byte mạng và peak heap.

Nếu cần restart, không nên chỉ nhớ vị trí dòng trong kết quả SQL đang mở. Một hướng thường dễ phục hồi là **keyset pagination** theo khóa ổn định:

```sql
SELECT order_id, region, amount_vnd
FROM orders
WHERE order_id > :last_successful_order_id
  AND order_id <= :snapshot_max_order_id
ORDER BY order_id
LIMIT :page_size;
```

Cú pháp placeholder `:name` thuộc phong cách named parameter của thư viện hỗ trợ (ví dụ Spring JDBC), không phải placeholder của `java.sql.PreparedStatement` thuần. Để restart an toàn, cần lưu `last_successful_order_id` **cùng ranh giới commit thành công của output**, định nghĩa phạm vi dữ liệu snapshot và kiểm soát trường hợp đơn hàng có ID cũ bị thêm/sửa trong khi job đang chạy. Keyset chỉ dựa vào ID không tạo ra snapshot nhất quán.

## 9. SQL, batch, streaming và phân tán: chọn theo khối lượng và dạng dữ liệu

### 9.1. Batch hữu hạn trong một DB

Nếu dữ liệu có sẵn trong DB và yêu cầu là báo cáo định kỳ, SQL phù hợp để lọc, join và aggregate. Khi phải qua nhiều bước với logic Java đặc thù, có thể chọn **Spring Batch** để quản lý `ItemReader`, `ItemProcessor`, `ItemWriter` theo chunk và cơ chế restart.

Ví dụ:

```text
JdbcPagingItemReader
    → ItemProcessor<RawRow, NormalizedRow>
    → JdbcBatchItemWriter
    → SQL GROUP BY từ bảng normalized
```

Một chunk thành công có thể commit độc lập; khi lỗi, cần biết phần nào đã ghi bền vững để không lặp/thiếu khi chạy lại. Trong writer có tương tác DB, phải dùng transaction manager phù hợp với connection và schema.

### 9.2. Dữ liệu phân tán hoặc vượt khả năng một máy

Khi hàng TB/PB dữ liệu nằm trong object storage hoặc nhiều partition, dùng engine phân tán có thể hợp lý. Nguyên tắc đặt phép tính gần dữ liệu vẫn giữ nguyên:

- **Partition pruning**: chỉ quét các partition theo ngày/vùng cần thiết.
- **Column pruning / filter pushdown**: chỉ đọc cột và row group thỏa điều kiện khi format/engine hỗ trợ.
- **Partial aggregation**: gộp cục bộ trên worker trước khi gửi kết quả qua mạng.
- **Broadcast join**: gửi bảng nhỏ tới các worker khi đúng ngưỡng, thay vì shuffle cả hai phía.
- **Shuffle join / repartition**: dùng khi các dữ liệu lớn phải phân phối lại theo khóa; cần theo dõi skew và network.

Một câu SQL chạy trong engine phân tán (Spark SQL, Trino, v.v.) **không nhất thiết chạy trong database nguồn**. Cần xem execution plan để biết filter/join được đẩy xuống connector hay data được kéo về cluster để tính. "Dùng SQL" và "tính tại DB" là hai khái niệm khác nhau.

### 9.3. Streaming và tính toán theo thời gian

Với sự kiện đến liên tục, tải toàn bộ lịch sử rồi tính lại định kỳ có thể không đạt yêu cầu độ trễ. Một streaming engine có thể tăng/giảm các bộ đếm theo sự kiện mới, quản lý **keyed state**, **window**, **watermark** và dữ liệu đến trễ:

```text
Sự kiện thanh toán
    → partition theo customerId/region
    → validate/normalize
    → window aggregate theo event time
    → cập nhật state + checkpoint
    → sink có idempotency/upsert
```

Ví dụ tổng doanh thu theo cửa sổ 5 phút phải làm rõ dùng **event time** hay processing time, xử lý sự kiện đến trễ thế nào và có cho phép cập nhật lại kết quả đã phát hành hay không. SQL truyền thống có thể xử lý snapshot; một số streaming SQL engine có thể xử lý thay đổi liên tục, nhưng khả năng phụ thuộc nền tảng.

Khi xử lý phân tán, phải chọn đúng ranh giới partition và cơ chế trạng thái. Không giả định việc dùng `parallelStream()` hoặc `CompletableFuture` trong một JVM tự mang lại checkpoint, exactly-once hay khả năng tính trên nhiều máy.

## 10. Cách chọn theo các yêu cầu thực tế

| Bài toán | Lựa chọn khởi đầu | Khi nào đổi hướng? |
| --- | --- | --- |
| Đếm, lọc, tổng hợp dữ liệu trong một DB | SQL với `WHERE`/`GROUP BY` | DB quá tải, query không phù hợp, dữ liệu phân tán |
| Join hai bảng cùng DB | SQL join, đo execution plan | Join nổ cardinality hoặc nguồn nằm ở nhiều hệ thống |
| Chuẩn hóa chuỗi, parse định dạng đặc thù đã có trong RAM | Java Collections / Stream API | Dữ liệu vượt RAM hoặc cần quản lý checkpoint |
| Đọc nhiều triệu hàng, cần biến đổi Java và ghi có restart | Spring Batch + JDBC paging/cursor + chunk writer | Tải vượt một worker, cần partition hoặc engine phân tán |
| Gọi API cho từng item | Worker Java, bulk/cache, timeout, rate limit | Cần phối hợp quota và khả năng chịu lỗi ở nhiều instance |
| Tổng hợp liên tục theo cửa sổ thời gian | Streaming engine có state/window | Chỉ cần báo cáo batch định kỳ từ snapshot |
| Join/aggregate dữ liệu cực lớn trên nhiều máy | Engine SQL/phân tán với partitioning | Dữ liệu nhỏ, chi phí cluster lớn hơn lợi ích |
| Báo cáo nặng nhưng DB giao dịch phải giữ độ trễ ổn định | Read replica / data warehouse + SQL | Replica không đủ độ mới hoặc hệ thống phân tích không đáp ứng |

Quyết định tối ưu còn phụ thuộc SLA: cùng một phép tổng hợp có thể chạy SQL trên DB lúc nửa đêm, nhưng cần kho phân tích hoặc streaming engine để phục vụ dashboard cập nhật mỗi giây.

### Một chuỗi câu hỏi ra quyết định

1. **Đầu ra là gì?** Vài tổng số, hàng nghìn dòng chi tiết, sự kiện theo thời gian hay dữ liệu đã làm giàu?
2. **Nguồn có thể tính trực tiếp không?** DB có hỗ trợ filter, join, aggregate và index phù hợp?
3. **Cần chuyển bao nhiêu dữ liệu?** So sánh bytes sau pushdown với bytes khi đọc toàn bộ.
4. **Phép tính có side effect không?** Gọi API, viết file, ghi DB phụ hay gửi sự kiện?
5. **Có cần checkpoint/restart và đối soát không?** Một câu SQL đọc đơn giản khác một pipeline ghi nhiều đích.
6. **Khả năng phục vụ tải?** Quota API, connection pool, CPU/RAM của DB và worker, hàng đợi.
7. **Cần nhất quán tới mức nào?** Snapshot, read replica lag, late event, cập nhật dữ liệu trong lúc chạy.

## 11. Đo trước khi tối ưu

Với PostgreSQL, có thể xem kế hoạch:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT region,
       COUNT(*) AS order_count,
       SUM(amount_vnd) AS revenue_vnd
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00'
GROUP BY region;
```

`EXPLAIN (ANALYZE)` **thực thi câu SELECT thật**, nên vẫn tốn tài nguyên; chạy trên môi trường và thời điểm thích hợp. Quan sát:

- Số dòng dự kiến/đọc thực tế và mức độ chính xác của statistics.
- `Seq Scan`, `Index Scan`, `Index Only Scan`, filter và số dòng bị loại.
- `HashAggregate`/`GroupAggregate`, memory và disk spill khi dữ liệu lớn.
- Thời gian đọc DB, network round trip, bytes truyền, thời gian transform Java và ghi đích.
- Tải database dưới thời điểm chạy (CPU, I/O, cache hit, connection wait), đặc biệt khi có request online.

Index không phải câu trả lời tự động. Ví dụ PostgreSQL có thể cân nhắc một partial index nếu phần lớn truy vấn lọc đơn đã thanh toán theo thời gian:

```sql
CREATE INDEX idx_orders_paid_time_region
ON orders (created_at, region)
INCLUDE (amount_vnd)
WHERE status = 'PAID';
```

Đây là **phương án minh họa**, không phải index mặc định luôn tốt. Index chiếm dung lượng, làm tăng chi phí ghi và chỉ có ích nếu optimizer thấy phù hợp với phân bố dữ liệu, độ chọn lọc, thống kê và truy vấn cụ thể. Cần đo trước/sau; với bảng lớn, việc tạo index cũng cần kế hoạch vận hành thích hợp.

Để so sánh công bằng SQL và Java, hãy đo **cùng dữ liệu, cùng thời điểm snapshot, cùng logic lọc và cùng kiểu dữ liệu**. Đừng so sánh riêng thời gian `stream().collect()` trong RAM với thời gian SQL phải đọc từ đĩa/qua mạng; thời gian lấy dữ liệu vào RAM cũng là chi phí của phương án Java.

## 12. Kiểm chứng tính đúng ở các ranh giới tính toán

Đưa logic từ SQL sang Java (hoặc ngược lại) có thể thay đổi kết quả nếu không giữ cùng ngữ nghĩa. Những tình huống cần thử:

| Tình huống | Rủi ro | Cách kiểm chứng |
| --- | --- | --- |
| Không có bản ghi phù hợp | `SUM` trong SQL có thể là `NULL` hoặc query `GROUP BY` không trả hàng | Định nghĩa kết quả rỗng, kiểm tra cả hai cách |
| Tiền có phần thập phân | `double` làm mất độ chính xác | Dùng SQL `NUMERIC` và Java `BigDecimal`, kiểm tra rounding |
| Bản ghi chứa `NULL` | SQL bỏ qua `NULL` ở `SUM`; Java có thể ném lỗi | Định nghĩa kiểm tra dữ liệu đầu vào hoặc giá trị mặc định rõ ràng |
| Múi giờ / ranh giới ngày | Lệch ngày khi quy đổi local time sang UTC | Dùng khoảng [from, to), test đúng giờ chuyển ngày |
| Join một-nhiều | Nhân số dòng và tính trùng doanh thu | Kiểm tra cardinality, khóa duy nhất, số dòng sau join |
| Thay đổi dữ liệu lúc chạy | Hai lượt đọc không cùng snapshot | Cấu hình isolation, snapshot hoặc watermark thích hợp |
| Retry / restart | Ghi lại hoặc bỏ sót item | Transaction, checkpoint và idempotency theo batch ID |
| Dữ liệu phân tán | Duplicate/late event, thứ tự không ổn định | Định nghĩa khóa, chính sách watermark/upsert và đối soát |

### Đối soát kết quả mẫu

Với bảng mẫu ở mục 4, các bất biến cần đạt:

```text
Tổng đơn đầu vào                         = 5
Đơn PAID trong [2026-11-28, 2026-11-29) = 3
Tổng order_count theo region            = 2 + 1 = 3
Tổng revenue_vnd theo region            = 150000 + 100000 = 250000
Không có đơn CANCELLED / đơn ngày sau trong kết quả.
```

Một kiểm chứng đối chiếu:

```sql
SELECT
    COUNT(*) AS paid_count,
    COALESCE(SUM(amount_vnd), 0) AS paid_total
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00';
```

Khi chuyển kết quả SQL sang Java, cũng cần đếm số dòng đã nhận, ghi batch ID và kiểm tra tổng item thành công + lỗi + đang chờ. Nếu kết quả tổng hợp là tài chính hoặc báo cáo quan trọng, lỗi một chunk không nên âm thầm biến thành báo cáo thiếu dữ liệu.

## 13. Những sai lầm thường gặp

1. **`SELECT *` rồi lọc trong Java:** Truyền nhiều cột và dòng không dùng đến; nên cân nhắc đẩy `WHERE` và projection xuống DB.
2. **Một query cho mỗi item:** Tạo N+1 và làm cạn connection pool; ưu tiên SQL join, bulk lookup hoặc cache theo quy mô.
3. **Đẩy mọi phép tính xuống DB:** DB giao dịch bị nghẽn bởi UDF/aggregate nặng; cần đo tải và cân nhắc kho phân tích hoặc worker.
4. **Tải mọi thứ vào `List` rồi `parallelStream()`:** Dễ tăng peak heap, GC và không tự tạo giới hạn I/O hay checkpoint.
5. **Cho mọi worker chia sẻ một JDBC connection/ResultSet:** Dễ gây race condition và lỗi đọc; mỗi tác vụ phải có cách sử dụng tài nguyên phù hợp với pool, transaction và thread safety.
6. **Dựa vào `LIMIT/OFFSET` khi nguồn đang thay đổi:** Dễ bỏ sót hoặc đọc trùng; dùng snapshot hoặc chiến lược keyset theo khóa ổn định có checkpoint.
7. **So sánh kết quả mà quên `NULL`/timezone/collation:** Hai cách có vẻ dùng cùng điều kiện nhưng thực chất khác semantics.
8. **Retry writer mà không có idempotency:** Có thể ghi trùng hoặc nhân đôi side effect, đặc biệt khi đích là API ngoài.
9. **Tăng số luồng khi downstream chậm:** Làm đầy queue/connection; cần concurrency limit, rate limit và backpressure.
10. **Chỉ đo CPU của ứng dụng:** Bỏ qua network, scan DB, I/O, shuffle, GC, lỗi và chi phí vận hành toàn hệ thống.

## 14. Bài tập tự thực hành

**Bài 1 — Hai cách tổng hợp.** Tạo bảng và dữ liệu ở mục 4, chạy SQL và Java 17. Thêm một đơn ở đúng mốc `2026-11-29T00:00:00Z`, một đơn `CANCELLED` và một đơn số tiền lớn. Kiểm chứng mọi nhóm có count và tổng giống nhau.

**Bài 2 — Đo pushdown.** Với ít nhất 100.000 dòng mô phỏng, so sánh (a) tải toàn bảng về Java rồi lọc, (b) `WHERE` và chỉ lấy ba cột cần thiết, (c) `GROUP BY` tại DB. Ghi lại số dòng và byte truyền, thời gian query, thời gian JVM xử lý, peak heap và tải DB.

**Bài 3 — N+1 và bulk lookup.** Có bảng giao dịch và bảng khách hàng. Viết ba cách làm giàu: một query/customer, SQL `JOIN`, và bulk lookup theo nhóm ID. Đối chiếu kết quả, số query và khả năng chịu tải.

**Bài 4 — Thiết kế pipeline lai.** Giả sử có 500.000 đơn/ngày, API ngoài cho 20 request/giây và tối đa 5 request đồng thời. Chỉ ra công đoạn nào dùng SQL, Java worker, batch chunk, rate limiter và staging. Tính thời gian tối thiểu lý thuyết nếu **mỗi đơn thật sự cần một request riêng**: `500000 / 20 = 25000 giây`, chưa tính lỗi và overhead. Đề xuất cache/bulk API để giảm số request thực tế.

**Bài 5 — Chịu lỗi và restart.** Sau khi một batch ghi được hai chunk, giả lập lỗi ở chunk thứ ba. Thiết kế checkpoint, transaction, retry và khóa duy nhất để chạy lại không làm mất hoặc nhân đôi dữ liệu. Giải thích vì sao rollback DB không hoàn tác được API ngoài đã gọi.

**Bài 6 — Streaming.** Chuyển bài toán doanh thu theo ngày thành dashboard doanh thu theo cửa sổ 5 phút cập nhật liên tục. Xác định event time, window, watermark, late event, keyed state, checkpoint và chính sách cập nhật lại kết quả; so sánh với SQL batch chạy cuối ngày.

## Ghi nhớ

Chọn SQL hay công cụ xử lý dữ liệu là một quyết định về **vị trí tính toán và ranh giới dữ liệu**. SQL thường phù hợp để lọc, chọn cột, join và tổng hợp tại nơi dữ liệu đang lưu; Java Collections/Stream API phù hợp với biến đổi nghiệp vụ trên dữ liệu đã sẵn có trong JVM; công cụ batch giúp tổ chức reader–processor–writer, chunk, transaction và restart; engine phân tán hoặc streaming xử lý những yêu cầu về khối lượng, trạng thái và thời gian phức tạp hơn.

Với **DATA_PROCESSING**, hãy thiết kế pipeline bằng cách phân bổ đúng trách nhiệm cho từng tầng, giảm lượng dữ liệu di chuyển, bảo vệ DB/API khỏi quá tải và đối soát tính đúng ở từng ranh giới. Cần kiểm chứng bằng dữ liệu, execution plan và chỉ số thực tế, thay vì quyết định chỉ dựa trên việc quen SQL hay quen Java.
