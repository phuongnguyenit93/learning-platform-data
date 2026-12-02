# Phân biệt xử lý trong bộ nhớ với xử lý qua hệ thống lưu trữ

> **Định hướng · DATA_PROCESSING** — Khi thiết kế pipeline dữ liệu, không chỉ cần biết **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp như thế nào**, mà còn phải quyết định **thực hiện các phép đó ở đâu**. Có thể đưa dữ liệu vào bộ nhớ ứng dụng Java và dùng Collections/Stream API; cũng có thể để cơ sở dữ liệu hoặc một hệ thống lưu trữ có khả năng tính toán thực hiện phần lớn công việc. Lựa chọn này ảnh hưởng đến bộ nhớ, I/O, tốc độ, khả năng mở rộng, xử lý lỗi và độ tin cậy của kết quả.

## 1. Bạn sẽ học được gì?

Sau bài này, bạn có thể:

1. Giải thích rõ sự khác nhau giữa **xử lý trong bộ nhớ ứng dụng** (*in-memory processing*) và **xử lý tại hoặc thông qua hệ thống lưu trữ** (*storage-backed processing*).
2. Thiết kế cùng một pipeline báo cáo bằng Java Collections/Stream API và bằng truy vấn SQL; giải thích dữ liệu được di chuyển qua từng ranh giới.
3. Ước lượng yếu tố quyết định tài nguyên: số dòng đầu vào, số nhóm, kích thước bộ nhớ, lượng dữ liệu truyền qua mạng, đĩa và số lần quét.
4. Chọn vị trí thực thi phù hợp cho chuẩn hóa, lọc, join, tổng hợp; hiểu khi nào cần kết hợp cả hai phương án.
5. Liên hệ cách xử lý với batch, streaming, xử lý phân tán, quản lý trạng thái, backpressure, khôi phục sau lỗi và kiểm chứng kết quả.

## 2. Hai cách đặt cùng một phép tính

Giả sử công ty có hàng triệu đơn hàng trong database và muốn biết **doanh thu của đơn đã thanh toán theo ngày và khu vực**. Mỗi đơn có `orderId`, `customerId`, `day`, `amount`, `status`; bảng khách hàng ánh xạ `customerId` sang `region`. Các phép tính nghiệp vụ giống nhau: lọc `PAID`, join khu vực, nhóm theo `(day, region)`, đếm đơn và cộng tiền.

**Cách A — xử lý trong bộ nhớ ứng dụng:** ứng dụng Java đọc các dòng dữ liệu cần thiết vào `List`/`Map`, thực hiện phép `filter`, `map`, `groupingBy`, `reduce` và có thể ghi kết quả trở lại hệ thống lưu trữ. Các đối tượng trung gian tồn tại trong vùng nhớ của tiến trình Java.

**Cách B — xử lý thông qua hệ thống lưu trữ:** ứng dụng gửi một truy vấn có `WHERE`, `JOIN`, `GROUP BY`, `SUM` đến cơ sở dữ liệu. Bộ máy database đọc trang dữ liệu, dùng chỉ mục hoặc thực hiện quét, tính toán trong tài nguyên của chính nó, rồi trả về **các dòng đã tổng hợp**. Ứng dụng không cần nạp mọi đơn hàng vào `List`.

```mermaid
flowchart TB
    S[("Nguồn lưu trữ: orders, customers")]
    subgraph A["Cách A: tính trong ứng dụng Java"]
        A1["Đọc bản ghi qua JDBC / tệp"] --> A2["List / Map trong RAM của JVM"]
        A2 --> A3["Stream API: lọc, join, nhóm, cộng"]
        A3 --> A4["Kết quả"]
    end
    subgraph B["Cách B: đẩy phép tính xuống database"]
        B1["SQL: WHERE, JOIN, GROUP BY, SUM"] --> B2["Bộ máy database tính toán"]
        B2 --> B3["Chỉ trả các dòng kết quả"]
    end
    S --> A1
    S --> B1
```

Điểm cần phân biệt là **nơi thực hiện phép tính và nơi giữ trạng thái trung gian**. Cả hai cách đều có thể sử dụng RAM và đĩa. Database thường có bộ đệm RAM, bảng băm, khu vực sắp xếp và vùng tạm trên đĩa; ứng dụng Java vẫn có thể đọc từ đĩa, ghi file và gọi database. Vì vậy, “xử lý qua hệ thống lưu trữ” **không có nghĩa mọi phép tính đều diễn ra trực tiếp trên đĩa**, và “trong bộ nhớ” **không có nghĩa dữ liệu không được lưu bền vững ở đâu đó**.

### So sánh các đặc tính chính

| Tiêu chí | Xử lý trong bộ nhớ ứng dụng | Xử lý qua hệ thống lưu trữ có engine tính toán |
|---|---|---|
| **Nơi thực hiện** | Tiến trình Java (heap, CPU của ứng dụng) | Database/engine truy vấn trên dữ liệu lưu trữ |
| **Đường đi dữ liệu** | Đọc bản ghi về ứng dụng trước khi tính phần lớn phép toán | Đẩy điều kiện và phép tính vào engine; trả phần kết quả cần thiết |
| **Trạng thái trung gian** | `List`, `Map`, đối tượng, nhóm và accumulator trong JVM | Buffer, index, hash/sort/aggregate, có thể spill ra lưu trữ tạm |
| **Chi phí đáng chú ý** | RAM của JVM, tạo đối tượng, GC, truyền nhiều dòng qua mạng | I/O của nguồn, CPU/database memory, truy vấn, khóa hoặc cạnh tranh tài nguyên |
| **Dữ liệu lớn** | Dễ vượt heap nếu nạp toàn bộ; có thể đọc cuốn chiếu/phân mảnh | Có cơ chế quét, lập kế hoạch, chỉ mục, phân trang, spill; vẫn có giới hạn |
| **Tính linh hoạt** | Thuận tiện với logic Java phức tạp, cấu trúc dữ liệu riêng | Mạnh với lọc, join, sort, aggregate mà engine hỗ trợ |
| **Tính nhất quán** | Phụ thuộc thời điểm đọc, nhiều lần truy vấn và cách đồng bộ | Có thể dùng transaction/snapshot theo khả năng và mức cô lập của database |
| **Độ bền** | RAM của tiến trình có thể mất khi dừng hoặc crash | Dữ liệu đã commit theo cơ chế lưu trữ bền vững của hệ thống |
| **Kiểm chứng** | Dễ kiểm tra các bước trung gian trên tập nhỏ | Dễ đối chiếu bằng truy vấn COUNT/SUM và execution plan; cần quan sát dữ liệu bị bỏ qua |

**Không có quy tắc “cách nào luôn nhanh hơn”.** Một `HashMap` trên vài nghìn dòng đã nạp trong RAM có thể rất nhanh; một truy vấn có chỉ mục tốt có thể nhanh hơn nhiều so với tải hàng triệu dòng qua mạng; một truy vấn `GROUP BY` không có bộ nhớ đủ vẫn có thể chậm vì phải dùng đĩa tạm. Cần đo **toàn bộ thời gian từ đọc đến có kết quả**, không chỉ thời gian gọi `stream()` hay thời gian của riêng câu SQL.

## 3. Ví dụ đối chiếu: tính cùng một báo cáo

Đặt quy tắc chung để kết quả của hai cách có thể so sánh công bằng:

- Đầu vào đã **chuẩn hóa**: mã khách hàng viết hoa, ngày có kiểu `LocalDate`/`DATE`, tiền không âm được lưu kiểu số thập phân chính xác, trạng thái chỉ sử dụng giá trị thống nhất.
- Chỉ lấy đơn có `status = PAID`; một mã đơn ứng với một đơn duy nhất.
- **Inner join** với bảng khách hàng có `customerId` duy nhất: đơn không tìm được khu vực sẽ không có trong báo cáo và phải được thống kê riêng.
- Mỗi nhóm `(day, region)` cho ra `orderCount` và `revenue`; số tiền được cộng bằng số thập phân, không dùng `double`.

| orderId | customerId | day | amount | status |
|---|---|---|---:|---|
| O-001 | C01 | 2026-11-01 | 150000 | PAID |
| O-002 | C02 | 2026-11-01 | 80000 | PAID |
| O-003 | C01 | 2026-11-01 | 100000 | CANCELLED |
| O-004 | C01 | 2026-11-01 | 50000 | PAID |
| O-005 | C99 | 2026-11-01 | 45000 | PAID |
| O-006 | C02 | 2026-11-01 | 10000 | PAID |

Bảng khách hàng có `C01 → Bắc` và `C02 → Nam`; không có `C99`.

Kết quả đúng theo quy tắc trên:

| day | region | orderCount | revenue |
|---|---|---:|---:|
| 2026-11-01 | Bắc | 2 | 200000 |
| 2026-11-01 | Nam | 2 | 90000 |

### 3.1. Cách A: nạp dữ liệu, dùng Collections và Stream API

Ví dụ Java 17+ có thể lưu thành `MemoryReportDemo.java` và chạy độc lập. Dữ liệu được giả lập trong bộ nhớ; trong ứng dụng thực tế, nó thường được đọc từ file, JDBC hoặc API trước đó.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import java.util.stream.Collectors;

public class MemoryReportDemo {
    record Order(String id, String customerId, LocalDate day,
                 BigDecimal amount, String status) {}
    record Sale(LocalDate day, String region, BigDecimal amount) {}
    record Key(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.parse("2026-11-01");
        List<Order> orders = List.of(
            new Order("O-001", "C01", day, money("150000"), "PAID"),
            new Order("O-002", "C02", day, money("80000"), "PAID"),
            new Order("O-003", "C01", day, money("100000"), "CANCELLED"),
            new Order("O-004", "C01", day, money("50000"), "PAID"),
            new Order("O-005", "C99", day, money("45000"), "PAID"),
            new Order("O-006", "C02", day, money("10000"), "PAID")
        );
        Map<String, String> customerRegions = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // Lọc, sau đó inner join bằng tra cứu Map trong bộ nhớ.
        List<Order> paid = orders.stream()
            .filter(o -> "PAID".equals(o.status()))
            .toList();
        List<Sale> joined = paid.stream()
            .flatMap(o -> Optional.ofNullable(customerRegions.get(o.customerId()))
                .map(region -> new Sale(o.day(), region, o.amount()))
                .stream())
            .toList();

        // Gom nhóm theo (ngày, khu vực), đếm và cộng tiền cùng lúc.
        Map<Key, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                s -> new Key(s.day(), s.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    s -> new Totals(1L, s.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf("input=%d paid=%d joined=%d groups=%d%n",
            orders.size(), paid.size(), joined.size(), report.size());
        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<Key, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(), e.getValue().count(),
                e.getValue().revenue().toPlainString()));
    }
}
```

Kết quả dự kiến:

```text
input=6 paid=5 joined=4 groups=2
2026-11-01 | Bắc | 2 | 200000
2026-11-01 | Nam | 2 | 90000
```

Ở đây, `List<Order>` giữ toàn bộ sáu đơn; `List<Order> paid`, `List<Sale> joined` và `Map<Key, Totals>` là các kết quả trung gian. `Stream API` giúp diễn đạt các phép biến đổi nhưng không tự làm cho dữ liệu được lưu bền vững hoặc tự phân phối công việc ra nhiều máy.

**Đặc tính tài nguyên:** nếu có `N` đơn, việc nạp `List<Order>` thường cần bộ nhớ tăng theo `N` (*O(N)*); các `List` trung gian cũng có thể chiếm thêm *O(N)* tham chiếu/đối tượng. `Map` khách hàng dùng bộ nhớ theo số khách, bảng nhóm dùng bộ nhớ theo số cặp `(ngày, khu vực)` khác nhau. Việc tạo `Stream` không xóa chi phí các cấu trúc đã được nạp.

### 3.2. Cách B: để database lọc, join và tổng hợp

Với một database quan hệ hỗ trợ SQL tiêu chuẩn, ta có thể tạo dữ liệu tương đương như sau:

```sql
CREATE TABLE customers (
    customer_id VARCHAR(16) PRIMARY KEY,
    region VARCHAR(40) NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(16) PRIMARY KEY,
    customer_id VARCHAR(16) NOT NULL,
    order_day DATE NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    status VARCHAR(16) NOT NULL
);

INSERT INTO customers (customer_id, region) VALUES
    ('C01', 'Bắc'), ('C02', 'Nam');

INSERT INTO orders (order_id, customer_id, order_day, amount, status) VALUES
    ('O-001', 'C01', '2026-11-01', 150000, 'PAID'),
    ('O-002', 'C02', '2026-11-01', 80000, 'PAID'),
    ('O-003', 'C01', '2026-11-01', 100000, 'CANCELLED'),
    ('O-004', 'C01', '2026-11-01', 50000, 'PAID'),
    ('O-005', 'C99', '2026-11-01', 45000, 'PAID'),
    ('O-006', 'C02', '2026-11-01', 10000, 'PAID');

SELECT o.order_day AS day,
       c.region,
       COUNT(*) AS order_count,
       SUM(o.amount) AS revenue
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY o.order_day, c.region
ORDER BY o.order_day, c.region;
```

Truy vấn tạo **hai dòng kết quả**, tương ứng bảng báo cáo ở trên. Database chọn cách thực thi các phép lọc, đọc bảng, join và tổng hợp; ứng dụng chỉ nhận những dòng cuối. Nếu đơn hàng đã nằm trong database, cách này thường tránh việc truyền từng đơn đến Java chỉ để cộng số tiền. `DECIMAL(18,2)` thể hiện tiền tới hai chữ số thập phân; kết quả hiển thị có thể là `200000.00` và `90000.00` tùy hệ quản trị.

**Chú ý tính đúng:** ví dụ cố ý không khai báo khóa ngoại từ `orders.customer_id` để giữ được đơn `C99` thiếu tham chiếu và minh họa inner join. Trong hệ thống thật, có thể đặt ràng buộc khóa ngoại, kiểm tra dữ liệu nhập hoặc sử dụng cách xử lý khác cho đơn chưa khớp. Nếu bảng tham chiếu có nhiều bản ghi trên một khóa khách hàng, cả SQL join và join Java dựa trên danh sách nhiều giá trị đều có nguy cơ nhân bản đơn và tổng tiền; `PRIMARY KEY` trong bảng `customers` giúp loại nguy cơ này.

Khi yêu cầu ngày hoặc trạng thái đến từ người dùng, ứng dụng nên dùng **prepared statement và tham số**, thay vì ghép chuỗi vào SQL. Có thể thêm điều kiện phạm vi ngày ngay trong `WHERE` để chỉ đọc đúng dữ liệu cần thiết. Câu lệnh `EXPLAIN`/execution plan, thống kê bảng và chỉ mục phù hợp giúp đánh giá database thực sự quét bao nhiêu dữ liệu.

### 3.3. Đối chiếu đầu ra và số bản ghi

| Chặng | Cả hai cách đều cần giải thích |
|---|---|
| Đầu vào | 6 đơn |
| `status = PAID` | 5 đơn; `O-003` bị loại |
| Inner join theo `customerId` | 4 đơn; `O-005` thiếu khách hàng `C99` |
| Gom nhóm | 2 nhóm `(day, region)` |
| Tổng tiền đã join | `200000 + 90000 = 290000` |
| Tổng tiền trước join của 5 đơn PAID | `335000`; chênh lệch `45000` là đơn không khớp |

Hai cách **chỉ thực sự tương đương** khi cùng đọc một phiên bản đầu vào, cùng quy tắc lọc, chuẩn hóa, join, xử lý `NULL`, số trùng và độ chính xác số tiền. Đừng so sánh chỉ hai con số cuối rồi bỏ qua những bản ghi biến mất ở bước trung gian.

## 4. Không nhất thiết phải nạp tất cả dữ liệu vào RAM

Giữa hai cách trên còn nhiều thiết kế kết hợp. Việc đọc dữ liệu từ file hoặc database **từng dòng** giúp giảm bộ nhớ dù phép tính vẫn chạy trong Java:

```text
Tệp / ResultSet / message source
          │ đọc theo phần nhỏ
          ▼
   chuẩn hóa → lọc → tra cứu hoặc join → cập nhật Map<khóa, tổng>
                                        │
                                        ▼
                               ghi các nhóm kết quả
```

Nếu chỉ cần cộng theo từng nhóm, không cần giữ toàn bộ bản ghi trong một `List`. Thay vào đó, ứng dụng giữ một accumulator cho mỗi khóa nhóm. Ví dụ cách cập nhật một nhóm trong Java:

```java
// rows là luồng bản ghi đã được chuẩn hóa, lọc và gắn khu vực.
// Map<Key, Totals> totals = new HashMap<>();
// for (Sale sale : rows) {
//     Key key = new Key(sale.day(), sale.region());
//     totals.merge(key,
//         new Totals(1L, sale.amount()),
//         (oldValue, newValue) -> new Totals(
//             oldValue.count() + newValue.count(),
//             oldValue.revenue().add(newValue.revenue())));
// }
```

Đoạn mã trên minh họa phép cập nhật state, sử dụng các `record` đã định nghĩa ở ví dụ trước; `rows` là nguồn bản ghi có thể đọc tuần tự, **không nhất thiết là một `List`**. Với cách này, lượng bộ nhớ cho phần tổng hợp tỷ lệ với **số nhóm đang tồn tại**, không trực tiếp tỷ lệ với tổng số bản ghi đã đi qua. Tuy nhiên, nếu mỗi bản ghi có khóa khác nhau thì số nhóm cũng có thể tăng gần bằng số dòng. Join với bảng khách hàng lớn có thể cần bộ nhớ riêng, tra cứu database theo khóa, hoặc đưa phép join xuống hệ thống lưu trữ.

Đối với file, `Files.lines(path)` hay `BufferedReader` có thể đọc cuốn chiếu; phải đóng stream/reader đúng cách. Đối với JDBC, fetch size, cursor, transaction và hành vi nạp dữ liệu phụ thuộc driver/database: gọi `ResultSet.next()` không tự bảo đảm toàn bộ kết quả luôn được stream với bộ nhớ nhỏ. Trước khi thiết kế, cần kiểm tra cấu hình và quan sát mức dùng heap thực tế.

**Phân biệt ba ý dễ nhầm:**

| Thuật ngữ | Nghĩa trong bài | Không nên suy ra |
|---|---|---|
| `Stream API` trong Java | Chuỗi toán tử trên một nguồn dữ liệu, có thể xử lý phần tử theo yêu cầu | Tự động là hệ thống sự kiện thời gian thực |
| Đọc file/JDBC từng dòng | Hạn chế số bản ghi giữ cùng lúc trong ứng dụng | Không cần bộ nhớ cho nhóm, sắp xếp hoặc join |
| Streaming system | Xử lý luồng sự kiện liên tục, có thể quản lý state, window và checkpoint | Mọi phép tính đều chạy chỉ trong RAM hay không bao giờ dùng đĩa |

## 5. Đặt phép biến đổi ở đâu trong một pipeline?

Một pipeline thực tế thường đi qua nhiều tầng: đọc dữ liệu từ storage, tính toán một phần ở engine truy vấn, chuyển phần nhỏ sang Java để xử lý nghiệp vụ riêng, rồi ghi kết quả vào storage.

| Công việc | Vị trí thường phù hợp | Câu hỏi trước khi chọn |
|---|---|---|
| **Lọc theo ngày/trạng thái/cột** | Đẩy xuống SQL `WHERE` hoặc công cụ đọc file hỗ trợ predicate pushdown | Có giảm được số dòng đọc/truyền không? |
| **Chỉ lấy trường cần dùng** | SQL `SELECT` hoặc projection pushdown | Có đang truyền các cột lớn mà báo cáo không dùng? |
| **Chuẩn hóa đơn giản** | SQL expression hoặc Java `map()` | Quy tắc có nhất quán, có dùng chung với hệ thống khác? |
| **Join bảng lớn** | Database/query engine hoặc distributed engine gần nơi lưu dữ liệu | Khóa có duy nhất? Phân phối dữ liệu và chỉ mục ra sao? |
| **Gom nhóm và `SUM`/`COUNT`** | `GROUP BY` tại database nếu dữ liệu nằm ở đó | Engine có đủ tài nguyên và trả ít dòng hơn không? |
| **Logic Java đặc thù** | Java sau khi giảm tập dữ liệu, hoặc UDF nếu có kiểm soát | Có thể biểu diễn đúng, kiểm thử và tái sử dụng ở engine không? |
| **Ghi báo cáo** | Storage đích, có khóa duy nhất và cập nhật idempotent | Chạy lại có tạo bản ghi trùng không? |

### Vì sao giảm dữ liệu trước khi chuyển qua mạng?

Giả sử 10 triệu đơn, mỗi bản ghi truyền về Java tốn trung bình 200 byte. Chỉ riêng dữ liệu thô đã khoảng **2 GB** trước overhead của giao thức và đối tượng. Nếu truy vấn gom nhóm thành 200 dòng, lượng dữ liệu trả về ứng dụng có thể nhỏ hơn rất nhiều. Dù vậy, **database vẫn phải thực hiện công việc đọc/tính trên dữ liệu gốc**; ta đang tiết kiệm truyền tải và bộ nhớ ứng dụng, không làm biến mất toàn bộ chi phí xử lý.

Ngược lại, nếu ứng dụng cần chạy mô hình tính toán Java phức tạp trên vài nghìn bản ghi được lọc sẵn, tải tập dữ liệu nhỏ về RAM rồi xử lý có thể dễ phát triển và kiểm thử hơn. Cần đo thực tế theo quy mô và mục tiêu độ trễ, thay vì chọn chỉ theo thói quen.

### Đừng tạo truy vấn cho từng phần tử

Một bẫy phổ biến: đọc `N` đơn về Java, rồi gọi SQL một lần **cho mỗi đơn** để lấy khu vực khách hàng (*N+1 queries*). Khi `N` lớn, chi phí vòng mạng và query lặp có thể rất cao. Nếu phù hợp, hãy dùng SQL join, nạp bảng tham chiếu nhỏ một lần vào `Map`, hoặc truy vấn nhiều khóa theo lô và có chính sách cache rõ ràng.

## 6. Bộ nhớ, I/O, tính bền vững và tính nhất quán

### 6.1. Độ lớn dữ liệu và lượng trạng thái

Cần phân biệt **khối lượng đầu vào `N`** với **số nhóm/khóa đang giữ `K`**:

- `List` toàn bộ dữ liệu: bộ nhớ thường tăng theo `N`; overhead Java object, chuỗi và mảng có thể lớn hơn kích thước file gốc.
- Đọc cuốn chiếu + tổng hợp: không cần giữ mọi đơn, nhưng cần bộ nhớ cho `K` accumulator; `K` có thể rất lớn nếu khóa quá chi tiết.
- Sort hoặc join lớn: thường cần buffer, bảng băm hoặc dữ liệu tạm; database và các engine phân tán có thể dùng cơ chế **spill** từ RAM xuống đĩa khi không đủ bộ nhớ.
- Khi làm việc với dữ liệu lớn, cần quan sát peak memory, GC, bytes read/written, dữ liệu shuffle, độ trễ và số lượng nhóm; không suy luận từ tên API.

### 6.2. Độ bền và khả năng chạy lại

`Map` được cập nhật trong RAM sẽ mất khi tiến trình chết nếu chưa được lưu/checkpoint. Database lưu dữ liệu đã commit theo cơ chế bền vững của nó, nhưng điều đó **không tự bảo đảm** một pipeline đọc → tính → ghi ở nhiều hệ thống sẽ hoàn thành trọn vẹn hoặc đúng một lần.

Ví dụ: tác vụ tính xong doanh thu ngày 1/11 rồi ghi kết quả, nhưng bị mất kết nối trước khi nhận xác nhận. Chạy lại bằng thao tác `INSERT` có thể tạo hai dòng báo cáo. Một cách xử lý là dùng **khóa báo cáo duy nhất** `(day, region)` và `UPSERT`/thay thế kết quả của lần chạy theo hợp đồng dữ liệu; khi cần lịch sử, thêm `snapshotId` hoặc `runId` phù hợp.

### 6.3. Snapshot và dữ liệu thay đổi trong khi đọc

Nếu ứng dụng truy vấn trang 1 lúc 10:00 và trang 2 lúc 10:05, dữ liệu nguồn có thể đã bị cập nhật. Hai lần đọc khác thời điểm có thể tạo báo cáo không nhất quán hoặc bỏ/sao chép bản ghi khi phân trang theo offset. Database có thể hỗ trợ **transaction isolation**, snapshot hoặc truy vấn có mốc phiên bản; cơ chế và mức bảo đảm tùy hệ thống. Nếu xử lý từ file, nên xác định phiên bản/manifest của tập file. Để kiểm chứng, ghi lại nguồn và phạm vi dữ liệu thực sự đã sử dụng.

### 6.4. Chuẩn hóa phải nhất quán giữa Java và storage

Một số khác biệt có thể khiến hai cách cho kết quả khác nhau dù công thức nhìn giống hệt:

- **Chuỗi:** quy tắc `trim`, chữ hoa/chữ thường, collation và so sánh ký tự có thể khác nhau; mã `" c01 "` phải được chuẩn hóa theo hợp đồng chung.
- **`NULL`:** `SUM` thường bỏ qua giá trị `NULL`, còn `COUNT(*)` đếm số dòng; Java cần quyết định rõ null có hợp lệ và được tính hay không.
- **Tiền:** dùng `BigDecimal`/`DECIMAL` và quy tắc làm tròn, scale phù hợp; `double` dễ tạo sai số nhị phân.
- **Thời gian:** `Instant` và `LocalDate` không tương đương; khi tạo ngày báo cáo từ timestamp, phải chỉ rõ múi giờ nghiệp vụ.
- **Khóa join:** duplicate, mất khóa, khác định dạng và thời điểm cập nhật bảng tham chiếu đều có thể làm đổi doanh thu.

## 7. Liên hệ batch, streaming và xử lý phân tán

**Batch hay streaming mô tả cách dữ liệu đến và khi nào xử lý**; **trong bộ nhớ hay storage-backed mô tả vị trí thực thi và lưu trạng thái**. Hai cặp khái niệm này có thể phối hợp với nhau.

| Mô hình | Ví dụ đặt phép tính và trạng thái |
|---|---|
| **Batch trong Java** | Mỗi đêm đọc một tập đơn hữu hạn, đưa vào `List`, `groupingBy` và ghi báo cáo |
| **Batch qua storage** | Chạy `INSERT INTO report ... SELECT ... GROUP BY ...` trong database hoặc data warehouse |
| **Streaming với state trong RAM** | Nhận sự kiện `PAID`, cập nhật tổng trong `Map` cho từng khu vực và cửa sổ; cần checkpoint nếu muốn khôi phục |
| **Streaming với state backend** | Bộ xử lý liên tục duy trì state ở một backend có khả năng checkpoint, lưu ngoài RAM hoặc phân vùng theo khóa |
| **Batch/streaming phân tán** | Nhiều nút chia dữ liệu theo khóa, tính phần cục bộ và kết hợp kết quả; phải quản lý shuffle, lỗi nút và tính nhất quán |

Trong streaming, một luồng sự kiện **không có điểm kết thúc tự nhiên**. Không thể chờ toàn bộ sự kiện rồi mới báo cáo; ta thường nhóm theo **cửa sổ thời gian** (ví dụ năm phút), giữ state theo `(region, window)` và xác định quy tắc cho sự kiện đến trễ. **Event time** là thời điểm nghiệp vụ xảy ra; **processing time** là lúc hệ thống xử lý; **watermark** giúp quyết định khi nào một cửa sổ có thể công bố với mức trễ đã chọn.

Khi nguồn đến nhanh hơn năng lực xử lý hoặc lưu trạng thái, cần cơ chế **backpressure/điều tiết tải**, batching phù hợp, giới hạn đồng thời, quan sát độ trễ và kích thước hàng đợi. Streaming engine có thể checkpoint và phục hồi state, nhưng vẫn phải xác định cách xử lý sự kiện trùng, ghi lại đầu ra và sự kiện sửa/hủy. Cách dùng Java `Stream API` trên một `List` không tự giải quyết những yêu cầu này.

## 8. Chọn phương án cho tình huống cụ thể

| Tình huống | Hướng bắt đầu hợp lý | Lý do |
|---|---|---|
| Vài nghìn bản ghi từ API, cần quy tắc Java phức tạp | Xử lý trong bộ nhớ Java | Dữ liệu vừa bộ nhớ, logic dễ viết, dễ kiểm thử |
| Vài chục triệu dòng đang nằm trong database, cần `WHERE + JOIN + GROUP BY` | Đẩy tính toán vào database | Giảm dữ liệu truyền về ứng dụng, tận dụng query engine |
| File lớn hơn RAM nhưng tổng chỉ theo vài chục khóa | Đọc cuốn chiếu, giữ accumulator theo khóa | Bộ nhớ phụ thuộc số nhóm, không cần `List` toàn bộ |
| Dữ liệu nằm ở nhiều nguồn, cần enrich và kiểm tra nghiệp vụ riêng | Thiết kế pipeline kết hợp, chia rõ từng ranh giới | Mỗi phép tính ở nơi có dữ liệu và công cụ phù hợp |
| Báo cáo cập nhật mỗi vài giây từ sự kiện liên tục | Streaming có state/window và nơi lưu kết quả | Cần tính tăng dần, xử lý trễ/trùng và khôi phục |
| Dữ liệu lớn vượt một máy và deadline ngắn | Engine xử lý phân tán, có đo lường | Có thể chia tính toán, chấp nhận chi phí phối hợp/shuffle |

Trước khi ra quyết định, hãy xác định **quy mô `N`, số nhóm `K`, tính chọn lọc của filter, vị trí dữ liệu, SLA độ trễ, yêu cầu consistency và khả năng chạy lại**. Sau đó thử với dữ liệu đại diện và đo cả chi phí đọc, truyền, tính, ghi. Một giải pháp lai thường hiệu quả: **lọc/join/tổng hợp phần lớn ở database → lấy kết quả nhỏ về Java xử lý quy tắc đặc thù → ghi báo cáo có thể chạy lại an toàn**.

## 9. Kiểm chứng pipeline bất kể thực thi ở đâu

Một kết quả tính nhanh vẫn vô nghĩa nếu thiếu dữ liệu hoặc đếm trùng. Khi chuyển từ Java sang SQL (hoặc ngược lại), hãy giữ bộ kiểm tra sau:

1. **Đầu vào cố định:** dùng cùng snapshot/phạm vi ngày, cùng bảng khách hàng, ghi lại số bản ghi nguồn và khóa trùng.
2. **Chuẩn hóa và kiểm tra:** thống kê dòng sai kiểu, thiếu trường, sai định dạng ngày/tiền; không im lặng bỏ qua.
3. **Sau filter:** đếm đơn `PAID`, so với số đơn giữ lại; trong ví dụ là 5.
4. **Sau join:** đếm số khóa không khớp, số khóa có nhiều kết quả; trong ví dụ có 1 đơn `C99` không khớp, còn lại 4 đơn.
5. **Sau aggregate:** `SUM(orderCount)=4`, `SUM(revenue)=290000`; từng nhóm khớp giữa Java và SQL.
6. **Khi ghi kết quả:** kiểm tra khóa duy nhất, chạy lại cùng snapshot cho kết quả tương đương và không nhân đôi dòng.
7. **Khi vận hành:** quan sát peak heap, GC, số dòng truyền, truy vấn chậm, disk spill, số lần retry; streaming thêm lag, watermark và kích thước state.

Nếu đổi sang **left join**, đơn `C99` có thể được giữ ở nhóm `UNKNOWN` tùy quy tắc đã định nghĩa; doanh thu tổng có thể tăng thành `335000`. Đó là **đổi hợp đồng nghiệp vụ**, không phải lỗi của SQL hay Java. Tương tự, việc khử trùng theo `orderId`, thay đổi cách gán ngày hoặc đổi tập khách hàng tham chiếu đều có thể làm thay đổi báo cáo hợp lệ.

## 10. Tự luyện tập

1. Có 8 triệu đơn trong database, chỉ 1% thuộc ngày cần báo cáo. Bạn sẽ thực hiện lọc ở database hay sau khi nạp vào Java? Bạn cần đo số liệu nào để xác minh lựa chọn?
2. Bạn có file 100 GB nhưng chỉ cần cộng doanh thu theo ba khu vực. Có bắt buộc tạo `List<Order>` chứa toàn bộ file không? Những cấu trúc dữ liệu nào vẫn phải tồn tại trong bộ nhớ?
3. Giả sử bản ghi `C99` được bổ sung vào bảng khách hàng trong lúc pipeline chạy. Làm sao để hai lần chạy có thể đối chiếu đúng nguồn dữ liệu?
4. Bảng khách hàng có hai hàng cho `C01`. Điều gì xảy ra với `SUM(amount)` sau join? Dùng kiểm tra gì để tìm nguyên nhân?
5. Trong streaming, vì sao state ở RAM mà không có checkpoint có thể làm mất kết quả sau khi tiến trình dừng? Khôi phục state và ghi đầu ra cần phối hợp ra sao để hạn chế đếm trùng?

**Ghi nhớ:** Mọi pipeline đều chuyển dữ liệu qua các bước **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp → kiểm chứng**. Xử lý **trong bộ nhớ** và xử lý **thông qua hệ thống lưu trữ** là hai cách tổ chức nơi thực hiện các bước đó. Chọn dựa trên tính đúng của hợp đồng dữ liệu, kích thước đầu vào và state, chi phí I/O, yêu cầu thời gian, khả năng chịu lỗi và đặc tính thực tế của hệ thống; không chọn chỉ theo tên công nghệ.
