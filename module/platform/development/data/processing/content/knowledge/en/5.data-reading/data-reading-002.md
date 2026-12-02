# Phân biệt nạp toàn bộ với đọc theo dòng hoặc theo lô

> **Chương:** Đọc dữ liệu  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; mở rộng tư duy sang batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ba cách **nạp toàn bộ (load all)**, **đọc lần lượt từng dòng/bản ghi (row-by-row)** và **đọc, xử lý theo lô (chunk/batch)**.
2. Ước lượng dấu chân bộ nhớ, độ trễ, thông lượng và chi phí xử lý của từng chiến lược.
3. Triển khai ba cách đọc trên cùng một tệp bằng Java 17, `Files.readAllLines`, `BufferedReader`, Java Collections và Stream API.
4. Nhận biết thao tác nào vô tình lưu toàn bộ dữ liệu dù nguồn đang được đọc tuần tự.
5. Chọn ranh giới batch, xử lý bản ghi lỗi, quản lý tài nguyên và thiết kế việc đọc lại an toàn khi pipeline thất bại.
6. Liên hệ cách đọc dữ liệu với các công đoạn chuẩn hóa, lọc, join, tổng hợp, cũng như batch, streaming và môi trường phân tán.

## 2. Ba chiến lược đọc: khác nhau ở đơn vị giữ trong bộ nhớ

Hình dung một nguồn gồm nhiều triệu bản ghi. Nhu cầu nghiệp vụ là tính doanh thu các đơn hàng đã thanh toán:

```mermaid
flowchart LR
    S[(Nguồn dữ liệu)] --> R[Đọc dữ liệu]
    R --> V[Kiểm tra và chuẩn hóa]
    V --> F[Lọc trạng thái PAID]
    F --> A[Tổng hợp doanh thu]
    A --> K[(Sink kết quả)]
    V --> E[(Sink lỗi)]
```

Sơ đồ logic **không bắt buộc** phải giữ mọi bản ghi trong bộ nhớ. Ba cách đọc khác nhau chủ yếu ở cách tổ chức việc *cấp dữ liệu cho các công đoạn phía sau*.

| Chiến lược | Cách hoạt động | Lượng dữ liệu nguồn giữ cùng lúc | Khi nào phù hợp? |
|---|---|---|---|
| **Nạp toàn bộ** | Đọc hết nguồn thành `List`, mảng hoặc cấu trúc tương đương; xử lý sau | Tăng theo tổng số bản ghi `N` | Tập nhỏ, giới hạn kích thước rõ, cần truy cập lặp lại nhiều lần |
| **Theo dòng/bản ghi** | Lấy một bản ghi, xử lý rồi lấy bản ghi kế | Thường gần một bản ghi và bộ đệm đọc | Nguồn lớn, có thể xử lý tuần tự, cần phát hiện lỗi sớm |
| **Theo lô (batch/chunk)** | Gom tối đa `B` bản ghi, xử lý/ghi lô đó, rồi chuyển lô tiếp | Tăng theo kích thước lô `B` | Muốn giảm số lần gọi database/API/sink hoặc xử lý vector hóa |

`N` là tổng số bản ghi, `B` là kích thước lô đã chọn. Bảng chỉ nói về **bộ nhớ dành cho dữ liệu đang đọc**; bộ nhớ cho trạng thái tổng hợp, cache, bảng join và kết quả vẫn phải tính riêng.

### Hình ảnh khái niệm

```mermaid
flowchart TB
    subgraph X["Nạp toàn bộ"]
      X1[(Toàn bộ nguồn)] --> X2["Danh sách N bản ghi trong RAM"]
      X2 --> X3["Xử lý"]
    end
    subgraph Y["Theo dòng"]
      Y1[(Nguồn)] --> Y2["Một bản ghi / bộ đệm nhỏ"]
      Y2 --> Y3["Xử lý ngay"]
      Y3 -. "Đọc bản ghi tiếp" .-> Y1
    end
    subgraph Z["Theo lô"]
      Z1[(Nguồn)] --> Z2["Bộ đệm tối đa B bản ghi"]
      Z2 --> Z3["Xử lý và ghi lô"]
      Z3 -. "Lô tiếp theo" .-> Z1
    end
```

**Đọc theo lô không nhất thiết đồng nghĩa với “hệ thống batch”.** Một chương trình batch chạy mỗi đêm vẫn có thể đọc theo dòng; ngược lại, ứng dụng nhận sự kiện liên tục có thể gom thành các **micro-batch** trước khi ghi. Tương tự, Java `Stream<T>` là một API xử lý chuỗi phần tử; sự tồn tại của `Stream` không tự biến chương trình thành hệ thống streaming phân tán.

## 3. So sánh kỹ về bộ nhớ, độ trễ và thông lượng

Đặt `S` là kích thước dữ liệu nguồn sau khi được biểu diễn thành đối tượng Java; `r` là kích thước trung bình của một bản ghi trong bộ nhớ; `Mstate` là bộ nhớ cho trạng thái xử lý:

| Đặc tính | Nạp toàn bộ | Theo dòng | Theo lô |
|---|---|---|---|
| Bộ nhớ đọc, xấp xỉ | `O(S)` hay `O(N × r)` | `O(maxLine + buffer)` | `O(B × r)` |
| Bộ nhớ tổng | Bộ nhớ đọc + `Mstate` | Bộ nhớ đọc + `Mstate` | Bộ nhớ đọc + `Mstate` |
| Thời điểm bắt đầu xử lý | Thường sau khi tải xong | Sau dòng đầu hợp lệ | Sau khi đủ lô hoặc hết nguồn |
| Gọi tới sink | Có thể ghi một lần hoặc thành nhiều lô | Dễ rơi vào ghi từng dòng tốn chi phí | Có thể ghi nhiều bản ghi trong một lần gọi |
| Dừng sớm khi sai dữ liệu | Đã đọc nhiều dữ liệu trước khi xử lý | Có thể phát hiện khi đọc tới dòng sai | Có thể phát hiện khi xây lô |
| Xử lý nguồn lớn hơn RAM | Không phù hợp nếu giữ toàn bộ trong RAM | Phù hợp nếu trạng thái xử lý có giới hạn | Phù hợp khi chọn `B` trong ngân sách bộ nhớ |
| Chạy lại sau lỗi | Thường chạy lại tập hữu hạn | Cần lưu điểm tiến độ nếu muốn tiếp tục | Có ranh giới lô thuận tiện, nhưng vẫn cần checkpoint |

Các độ phức tạp trong bảng là ước lượng cho phần đọc, **không phải bảo đảm bộ nhớ tuyệt đối**. Ví dụ, đọc từng dòng rồi `collect(Collectors.toList())` khiến bộ nhớ trở lại `O(N)`; `groupingBy(customerId)` tạo bản đồ có kích thước phụ thuộc **số khóa phân biệt**.

Đối với nạp toàn bộ, kích thước tệp trên ổ đĩa **không bằng** mức sử dụng heap: `String`, mảng, object, cấu trúc collection và phiên bản dữ liệu sau parse đều có chi phí. Một tệp vài trăm MB có thể tạo lượng đối tượng lớn hơn đáng kể khi giải mã và chuyển kiểu.

### Độ trễ khác thông lượng

- **Độ trễ đến kết quả đầu tiên (time-to-first-result):** đọc từng dòng thường cho phép tạo kết quả sớm nhất; đọc theo lô cần chờ gom lô; nạp toàn bộ thường phải chờ đọc xong.
- **Thông lượng (records/second):** đọc theo lô có thể tốt hơn khi sink có chi phí cố định lớn mỗi lần gọi, nhưng một lô quá lớn lại tăng thời gian chờ, chi phí GC và nguy cơ phải xử lý lại nhiều bản ghi.
- **Tổng thời gian hoàn thành:** phụ thuộc cả băng thông đọc, CPU parse, tốc độ sink, cấu trúc dữ liệu và cache; không thể kết luận cách nào luôn nhanh nhất mà không đo trên tải thực tế.

## 4. Ví dụ nguồn dữ liệu dùng chung

Giả sử nguồn là tệp `orders.tsv` UTF-8, phân tách bằng ký tự **tab**, có một dòng tiêu đề và bốn bản ghi:

```text
eventId	customerId	status	amountVnd
evt-01	c-01	PAID	120000
evt-02	c-02	PENDING	50000
evt-03	c-01	PAID	30000
evt-04	c-02	PAID	70000
```

Yêu cầu: cộng `amountVnd` của các bản ghi có `status = PAID`. Kết quả đúng là **220000 VND**; bản ghi `PENDING` không được tính. Để so sánh cách đọc, ba ví dụ dưới đây dùng **cùng quy tắc parse, kiểm tra và lọc**.

Đây là định dạng TSV tối giản chỉ để minh họa. Chưa hỗ trợ trường chứa tab, xuống dòng trong trường, escape/quote, BOM hoặc nhiều phiên bản schema. Với CSV/TSV thực tế, cần parser phù hợp với hợp đồng dữ liệu; `String.split` không đủ để thay thế parser CSV đầy đủ.

## 5. Java 17: triển khai cả ba chiến lược

Đoạn mã dưới đây có thể lưu thành `ReadModesExample.java` bên cạnh `orders.tsv` và chạy với Java 17. Mỗi chiến lược tính một tổng doanh thu độc lập; `main` in ra ba kết quả để đối chiếu.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class ReadModesExample {
    private static final String HEADER =
        "eventId\tcustomerId\tstatus\tamountVnd";

    record Order(
        String eventId,
        String customerId,
        String status,
        BigDecimal amountVnd
    ) {}

    static Order parse(String line) {
        String[] p = line.split("\t", -1);
        if (p.length != 4) {
            throw new IllegalArgumentException("Sai số cột: " + line);
        }

        String eventId = p[0].strip();
        String customerId = p[1].strip();
        String status = p[2].strip().toUpperCase(Locale.ROOT);
        if (eventId.isEmpty() || customerId.isEmpty()
                || (!"PAID".equals(status) && !"PENDING".equals(status))) {
            throw new IllegalArgumentException("Dữ liệu không hợp lệ: " + line);
        }

        // Ném NumberFormatException nếu amountVnd không phải số hợp lệ.
        BigDecimal amount = new BigDecimal(p[3].strip());
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Số tiền âm: " + line);
        }
        return new Order(eventId, customerId, status, amount);
    }

    static void checkHeader(String header) throws IOException {
        if (!HEADER.equals(header)) {
            throw new IOException("Thiếu hoặc sai header của orders.tsv");
        }
    }

    static BigDecimal sumPaid(List<Order> orders) {
        return orders.stream()
            .filter(o -> "PAID".equals(o.status()))
            .map(Order::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    // CÁCH A: giữ toàn bộ dòng và đối tượng sau parse trong bộ nhớ.
    static BigDecimal loadAll(Path path) throws IOException {
        List<String> rawLines =
            Files.readAllLines(path, StandardCharsets.UTF_8);
        if (rawLines.isEmpty()) {
            throw new IOException("Tệp rỗng, không có header");
        }
        checkHeader(rawLines.get(0));
        List<Order> orders = rawLines.stream()
            .skip(1)
            .filter(line -> !line.isBlank())
            .map(ReadModesExample::parse)
            .toList();
        return sumPaid(orders);
    }

    // CÁCH B: xử lý ngay từng dòng; không tích lũy danh sách.
    static BigDecimal lineByLine(Path path) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            checkHeader(reader.readLine());
            BigDecimal total = BigDecimal.ZERO;
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    continue;
                }
                Order order = parse(line);
                if ("PAID".equals(order.status())) {
                    total = total.add(order.amountVnd());
                }
            }
            return total;
        }
    }

    // CÁCH C: gom tối đa batchSize bản ghi rồi xử lý mỗi lô.
    static BigDecimal inBatches(Path path, int batchSize)
            throws IOException {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize phải > 0");
        }
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            checkHeader(reader.readLine());
            List<Order> batch = new ArrayList<>(batchSize);
            BigDecimal total = BigDecimal.ZERO;
            String line;

            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    continue;
                }
                batch.add(parse(line));
                if (batch.size() == batchSize) {
                    total = total.add(sumPaid(batch));
                    batch.clear(); // Giải phóng tham chiếu sau xử lý thành công.
                }
            }
            if (!batch.isEmpty()) { // Bắt buộc xử lý lô cuối chưa đủ B.
                total = total.add(sumPaid(batch));
            }
            return total;
        }
    }

    public static void main(String[] args) throws IOException {
        Path source = Path.of("orders.tsv");
        System.out.println("Load all:   " + loadAll(source));
        System.out.println("By line:    " + lineByLine(source));
        System.out.println("By batch:   " + inBatches(source, 2));
    }
}
```

Kết quả mong đợi:

```text
Load all:   220000
By line:    220000
By batch:   220000
```

Trong ví dụ:

- `loadAll` giữ `List<String>` chứa toàn bộ nội dung cùng `List<Order>` sau parse; tại một thời điểm cả hai collection có thể cùng tồn tại.
- `lineByLine` chỉ cần `BufferedReader`, bản ghi hiện tại và một biến cộng dồn `BigDecimal`. Nếu thay một biến tổng bằng một `Map` tổng theo khách hàng, bộ nhớ sẽ tăng theo số khách hàng phân biệt.
- `inBatches` xử lý lô hai bản ghi và vẫn xử lý lô cuối nếu số bản ghi không chia hết cho hai. Trong ví dụ, “xử lý lô” chỉ là cộng vào tổng trong RAM; đây **chưa phải** thao tác ghi database có commit.
- `try-with-resources` bảo đảm đóng `BufferedReader` kể cả khi parse ném ngoại lệ. `Files.readAllLines` tự đóng tài nguyên đọc trước khi trả về danh sách.
- Ví dụ chọn **fail-fast** khi gặp dòng sai định dạng hoặc số tiền âm, còn bỏ qua dòng trắng theo chính sách minh họa. Pipeline sản xuất thường cần ghi bản ghi lỗi vào quarantine cùng vị trí nguồn và lý do lỗi để đối soát.

### Java Stream API có thể đọc lười nhưng vẫn tích lũy dữ liệu

`Files.lines` trả về một `Stream<String>` đọc dần từ tệp. Nó có thể thay vòng lặp `BufferedReader` khi các thao tác tiếp theo phù hợp với xử lý tuần tự:

```java
import java.util.stream.Stream;

try (Stream<String> lines =
        Files.lines(Path.of("orders.tsv"), StandardCharsets.UTF_8)) {
    BigDecimal paid = lines
        .skip(1) // Bỏ header
        .filter(line -> !line.isBlank())
        .map(ReadModesExample::parse)
        .filter(o -> "PAID".equals(o.status()))
        .map(ReadModesExample.Order::amountVnd)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
    System.out.println(paid); // 220000
}
```

Ở đây `reduce` giữ một tổng; nó không cần lưu mọi đơn hàng. Tuy nhiên:

```java
// Nguồn đọc dần, nhưng terminal operation lại giữ toàn bộ kết quả.
try (var lines = Files.lines(Path.of("orders.tsv"),
        StandardCharsets.UTF_8)) {
    List<ReadModesExample.Order> allOrders = lines
        .skip(1)
        .map(ReadModesExample::parse)
        .toList(); // Bộ nhớ vẫn tăng theo toàn bộ số bản ghi.
}
```

Vì `Files.lines` mở tài nguyên hệ điều hành, cần **đóng stream** bằng `try-with-resources`. `filter` và `map` thường xử lý phần tử lần lượt, nhưng `sorted`, `distinct`, `collect(toList())`, `groupingBy` hoặc join tra cứu có thể phải giữ trạng thái lớn. Đọc lười không đồng nghĩa với toàn bộ pipeline có bộ nhớ hằng số.

## 6. Chọn kích thước lô: cân bằng bộ nhớ và chi phí gọi sink

Đọc từng dòng rất phù hợp khi mỗi bản ghi được tiêu thụ ngay; nhưng giả sử phải ghi 100.000 đơn hàng xuống database. Gọi `INSERT` 100.000 lần qua mạng có thể chậm vì mỗi lần có chi phí round-trip. Gom 500 hoặc 1.000 bản ghi rồi dùng batch insert có thể giảm nhiều lần gọi, tùy driver và database.

Một mô hình thời gian rất đơn giản:

\[
T \approx T_{\text{đọc}} + T_{\text{parse}} + \left\lceil \frac{N}{B} \right\rceil C_{\text{gọi sink}} + T_{\text{ghi dữ liệu}}.
\]

Trong đó `C_gọi sink` là chi phí cố định mỗi lần gọi. Tăng `B` làm giảm số lần gọi nhưng tăng bộ nhớ và thường làm tăng độ trễ ghi của bản ghi đầu tiên trong lô. Đây chỉ là mô hình tham khảo; driver, index, transaction, mạng và database có thể thay đổi đáng kể kết quả.

Khi chọn `batchSize`, xét đồng thời **số bản ghi và tổng byte**, vì 1.000 bản ghi nhỏ và 1.000 bản ghi chứa payload lớn có thể dùng bộ nhớ rất khác nhau. Có thể bắt đầu bằng một lô vừa phải, đo thực tế rồi điều chỉnh theo:

| Yếu tố | Nếu `B` quá nhỏ | Nếu `B` quá lớn |
|---|---|---|
| Số lần gọi sink | Cao, tốn round-trip | Thấp, có thể hiệu quả hơn |
| Bộ nhớ | Thấp | Tăng, dễ gây GC hoặc hết heap |
| Độ trễ đến sink | Thường thấp | Có thể phải chờ đủ lô |
| Khi ghi thất bại | Ít bản ghi trong mỗi lô cần xử lý lại | Nhiều bản ghi có thể phải thử lại |
| Giao dịch/lock | Nhiều transaction nhỏ | Transaction lớn, có thể giữ lock lâu |

Với luồng ít dữ liệu, cần thêm **ngưỡng thời gian**: ví dụ ghi khi đủ `B` bản ghi *hoặc* khi quá thời gian chờ cho phép, tùy hệ thống. Với lô lớn, cần giới hạn tổng kích thước payload và biết giới hạn của API/driver.

### Ranh giới đọc, xử lý và ghi không nhất thiết trùng nhau

Ba con số thường dễ bị gọi chung là “batch size” nhưng có ý nghĩa riêng:

1. **Read batch:** mỗi lần gọi source trả về bao nhiêu bản ghi.
2. **Processing batch:** mỗi lần xử lý nghiệp vụ giữ bao nhiêu bản ghi.
3. **Write batch:** mỗi lần gửi đến sink bao nhiêu bản ghi.

Một JDBC driver có thể fetch nhiều hàng từ database trong mỗi lượt mạng; mã Java vẫn xử lý `ResultSet.next()` từng hàng. Ngược lại, mã có thể đọc từng dòng từ file rồi gom 500 đối tượng để ghi JDBC batch. Các ranh giới này nên được thiết kế và đo độc lập.

## 7. Đọc database, API và message broker: cùng ý tưởng, khác cơ chế

| Source | Nạp toàn bộ | Theo bản ghi | Theo lô / phân trang |
|---|---|---|---|
| File | `Files.readAllLines`, `readAllBytes` | `BufferedReader.readLine`, `Files.lines` | Tích lũy đủ `B` dòng hoặc đọc khối bằng parser |
| JDBC | `ResultSet` → `List` toàn bộ | Lặp `ResultSet.next()` và xử lý ngay | `setFetchSize` gợi ý số hàng fetch từ server; hoặc truy vấn phân trang |
| HTTP API | Tải và giữ toàn bộ response | Đọc response dạng streaming nếu API hỗ trợ | Cursor, page token, `limit/offset` hoặc keyset pagination |
| Message broker | Chỉ phù hợp nếu có tập snapshot hữu hạn | Xử lý từng message | Đọc đợt message từ poll và xử lý/commit theo chính sách |

Ví dụ mô hình duyệt JDBC:

```java
// Minh họa: connection đã được tạo và quản lý vòng đời.
try (var statement = connection.prepareStatement(
        "SELECT order_id, amount_vnd FROM orders ORDER BY order_id")) {
    statement.setFetchSize(500);
    try (var rs = statement.executeQuery()) {
        while (rs.next()) {
            String orderId = rs.getString("order_id");
            BigDecimal amount = rs.getBigDecimal("amount_vnd");
            // Validate và chuyển dữ liệu cho stage kế tiếp.
        }
    }
}
```

`setFetchSize(500)` là **gợi ý** cho JDBC driver, không bảo đảm driver luôn fetch chính xác 500 hàng hay sử dụng server-side cursor. Khả năng streaming thực tế còn phụ thuộc driver, transaction/autocommit, loại `ResultSet` và cấu hình database. Kiểm tra tài liệu của driver và đo bộ nhớ khi dùng với nguồn lớn.

Với API phân trang, xử lý từng page rồi nhường bộ nhớ cho page kế tiếp. Phải lưu cursor đúng lúc, phát hiện page trùng và hiểu việc dữ liệu thay đổi giữa các lần gọi. Offset pagination có thể lặp hoặc bỏ sót bản ghi nếu tập nguồn thay đổi; keyset/cursor theo thứ tự ổn định thường dễ kiểm soát hơn.

Với message broker, một lần poll có thể trả nhiều message, nhưng thời điểm xác nhận offset và khôi phục trạng thái quan trọng hơn tên phương thức “batch”. Đọc và xử lý một lô **không tự tạo bảo đảm exactly-once** cho sink bên ngoài.

## 8. Cách đọc ảnh hưởng các công đoạn sau như thế nào?

Trong `DATA_PROCESSING`, đọc dữ liệu chỉ là đầu pipeline. Một pipeline có thể gồm chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp:

| Công đoạn | Có thể xử lý tuần tự? | Trạng thái cần chú ý |
|---|---|---|
| Validate, normalize, map, filter | Thường có | Chỉ cần bản ghi hiện tại nếu quy tắc độc lập |
| Đếm hoặc tính tổng chung | Có | Một vài biến cộng dồn, bộ nhớ gần hằng số |
| Tổng theo khóa khách hàng | Có | Bản đồ có số phần tử tăng theo số khóa |
| Loại trùng sự kiện | Có, nhưng cần nhớ khóa đã thấy | `Set` có thể tăng theo tất cả ID, cần TTL/store hoặc chiến lược khác |
| Join với dữ liệu tham chiếu | Có nếu reference nhỏ hoặc tra cứu ngoài | Dung lượng bảng lookup/cache, độ trễ gọi ra ngoài, phiên bản dữ liệu |
| Sort toàn cục | Không thể hoàn tất nếu chưa biết hết dữ liệu | Có thể cần external sort hoặc lưu toàn bộ |
| Gom nhóm theo cửa sổ thời gian | Có với chiến lược streaming phù hợp | Trạng thái theo khóa + cửa sổ, watermark, dữ liệu đến trễ |

Ví dụ: `Files.lines(...).filter(...).collect(groupingBy(...))` đọc file dần nhưng bản đồ kết quả vẫn có thể tăng đến số khách hàng có trong file. Việc đổi từ nạp toàn bộ sang đọc theo dòng **chỉ giải quyết bộ nhớ đọc**, chưa giải quyết mọi dạng trạng thái phát sinh từ phép biến đổi.

### Batch, streaming và phân tán

- **Batch định kỳ:** Có điểm kết thúc đầu vào rõ ràng; thường đọc file theo dòng/lô để tránh giới hạn RAM. Có thể tính lại một partition hoặc kỳ báo cáo khi nguồn được cập nhật.
- **Streaming liên tục:** Không thể đợi “đọc hết toàn bộ” nguồn vô hạn. Cần xử lý từng event hoặc micro-batch, quy định watermark/cửa sổ, trạng thái, checkpoint và chính sách đến trễ.
- **Phân tán:** Mỗi worker có thể đọc partition riêng theo dòng hoặc lô; tổng bộ nhớ là tổng bộ nhớ từng worker, và join/group-by có thể phát sinh shuffle. Batch size là cấu hình cục bộ; khi cần tổng theo khóa, phải bảo đảm cùng khóa được hợp nhất đúng cách.

Các khái niệm này là **hai trục lựa chọn khác nhau**: mô hình chạy (batch/streaming/phân tán) và chiến lược nạp dữ liệu vào từng tác vụ (toàn bộ/dòng/lô).

## 9. Lỗi, checkpoint và xử lý lại một cách nhất quán

Đọc được `B` dòng không có nghĩa đã xử lý và ghi thành công `B` dòng. Ví dụ job vừa ghi 500 dòng xuống database thì bị lỗi trước khi lưu checkpoint. Khi chạy lại, 500 dòng đó có thể được đọc lần nữa. Nếu sink chỉ dùng phép “cộng thêm doanh thu” thì kết quả bị nhân đôi.

Một quy trình logic cần mô tả:

```mermaid
flowchart TD
    A[Đọc bản ghi hoặc lô] --> B{Parse / validate hợp lệ?}
    B -->|Không| Q[(Quarantine kèm vị trí và lý do)]
    B -->|Có| C[Biến đổi và ghi sink]
    C --> D{Ghi được xác nhận?}
    D -->|Có| E[Lưu tiến độ / checkpoint theo hợp đồng]
    D -->|Lỗi tạm thời| R[Retry có giới hạn và backoff]
    R --> C
    D -->|Không phục hồi| H[(Ghi lỗi và cảnh báo)]
    E --> F[Đọc tiếp]
```

Sơ đồ thể hiện quyết định theo thứ tự logic; thứ tự commit/checkpoint cụ thể phụ thuộc vào source, transaction của sink và khả năng replay. Với sink có transaction, có thể dùng khóa idempotency hoặc upsert theo khóa ổn định. Với sự kiện thanh toán, cần khóa giao dịch nghiệp vụ; chỉ có `eventId` của message vẫn có thể chưa đủ nếu hai message khác nhau biểu thị cùng giao dịch.

### Cần lưu những gì để resume?

- **Tập nguồn cố định:** tên/phiên bản/checksum file, mã job, vị trí đã hoàn tất; tránh resume theo số dòng nếu file có thể bị sửa nội dung trong khi chạy.
- **Database:** truy vấn, snapshot/cursor hoặc khóa phân trang và phiên bản dữ liệu; kết quả có thể thay đổi nếu cùng câu SQL đọc lúc khác.
- **API:** cursor/page token đã hoàn thành, request scope, cách nhận diện trùng và kết thúc.
- **Broker:** partition, offset, checkpoint của state; chính sách retry và ghi sink.

**Bản ghi lỗi** nên giữ metadata đủ để phân tích: file/partition, số dòng hoặc offset, mã lỗi, phiên bản schema và một tham chiếu có kiểm soát đến payload. Với pipeline thực, không nên log vô hạn dữ liệu đầu vào có thông tin nhạy cảm.

**Batch cuối:** khi gặp EOF và số phần tử còn lại ít hơn `B`, vẫn phải flush lô này. Nếu chỉ xử lý khi `batch.size() == B`, dữ liệu cuối sẽ bị mất. Khi ghi ra ngoài, chỉ xóa buffer hoặc tiến checkpoint sau khi thao tác ghi đã được xác nhận theo cơ chế đã chọn.

## 10. Điều tiết tải và quản lý tài nguyên

Đọc quá nhanh so với khả năng của các stage sau sẽ tạo **backpressure**. Ví dụ source đọc 20.000 bản ghi/giây nhưng sink chỉ xử lý 3.000 bản ghi/giây; nếu mã liên tục thêm vào queue không giới hạn, bộ nhớ sẽ tăng dù reader ban đầu đọc từng dòng.

Các biện pháp thiết kế:

1. Dùng **queue có giới hạn** hoặc pipeline đồng bộ để tốc độ đọc có thể giảm khi sink chậm.
2. Giới hạn cả **số bản ghi và số byte** trong batch; theo dõi độ dài dòng lớn bất thường.
3. Điều chỉnh số luồng và số partition dựa trên CPU, I/O, khả năng chịu tải của database và skew theo khóa.
4. Giải phóng buffer và đóng tài nguyên đúng thời điểm bằng `try-with-resources`; không duy trì hàng nghìn tệp hoặc cursor mở cùng lúc.
5. Ghi nhận thời gian đọc, parse, xử lý, ghi sink; theo dõi heap, GC, queue depth, consumer lag và lỗi retry.

Tránh tạo `parallelStream()` chỉ để “đọc nhanh hơn”: mỗi tệp hoặc source có ràng buộc thứ tự, số lượng I/O và mức an toàn của hàm xử lý. Với dữ liệu có trạng thái và sink không thread-safe, song song hóa thiếu thiết kế còn có thể gây lỗi dữ liệu.

## 11. Cách chọn trong các tình huống thực tế

| Tình huống | Cách đọc khởi đầu nên xem xét | Lý do |
|---|---|---|
| Danh sách cấu hình vài trăm dòng, dùng lại nhiều lần | Nạp toàn bộ | Kích thước nhỏ và cần truy cập ngẫu nhiên |
| File log hàng chục GB, chỉ đếm lỗi | Theo dòng | Biến đếm nhỏ; không cần giữ tất cả sự kiện |
| File hàng triệu đơn, ghi vào database | Theo dòng + gom lô ghi | Kiểm soát RAM và giảm round-trip |
| API phân trang hàng nghìn trang | Đọc từng page/lô | Hạn chế bộ nhớ, quản lý cursor và rate limit |
| Tính tổng theo hàng triệu khóa | Theo dòng/lô + state store | Bộ nhớ trạng thái khóa lớn dù reader tuần tự |
| Luồng Kafka không có điểm kết thúc | Theo event/micro-batch | Cần checkpoint, cửa sổ thời gian, điều tiết tải |
| Dữ liệu tham chiếu nhỏ phục vụ join | Có thể nạp toàn bộ reference; đọc nguồn chính theo dòng/lô | Giảm số lần lookup; phải biết mức cập nhật reference |

**Quy trình ra quyết định** có thể bắt đầu từ năm câu hỏi: (1) nguồn hữu hạn không, (2) kích thước tối đa so với heap, (3) có cần truy cập lại hoặc sắp xếp toàn cục không, (4) sink ghi từng bản ghi hay hiệu quả hơn khi ghi lô, và (5) khi bị lỗi có thể đọc lại an toàn từ đâu?

Nếu nguồn nhỏ và kích thước đã biết, nạp toàn bộ có thể làm code đơn giản. Khi kích thước chưa rõ hoặc có xu hướng tăng, đọc theo dòng/lô giúp kiểm soát bộ nhớ hơn. Tuy vậy, kết quả cuối cùng còn phụ thuộc trạng thái của các phép nhóm, join và tổng hợp.

## 12. Kiểm chứng và đo hiệu năng

Kiểm chứng mỗi chiến lược ở cả **tính đúng đắn** lẫn **đặc tính vận hành**:

| Ca kiểm tra | Điều cần xác minh |
|---|---|
| File chỉ có header | Tổng bằng 0; không phát sinh bản ghi ảo |
| File có 4 dòng, `B = 2` | Cả hai lô được xử lý; tổng là 220000 |
| File có 5 dòng, `B = 2` | Lô thứ ba có một dòng vẫn được xử lý |
| Dòng thiếu cột, số không hợp lệ | Lỗi được báo rõ hoặc đưa vào quarantine theo hợp đồng |
| Bản ghi `PENDING` | Không góp vào doanh thu nhưng được phân loại là đã lọc |
| Ghi sink lỗi giữa lô | Không checkpoint sai; retry không nhân đôi kết quả |
| Dòng rất dài hoặc nhiều khóa khác nhau | Không vượt giới hạn bộ nhớ dự kiến |
| Dữ liệu tăng 10 lần | Đo heap, thời gian, GC và thông lượng |

Khi benchmark, dùng **cùng bộ dữ liệu, cùng phép xử lý và cùng sink** cho các chiến lược. Ghi ít nhất thời gian đến bản ghi/kết quả đầu tiên, tổng thời gian, records/second, peak heap, GC pause, số lượt gọi sink và lỗi. Đo cả trường hợp nguồn nhỏ và nguồn lớn hơn giới hạn bộ nhớ dành cho dữ liệu đọc.

Không dùng duy nhất chỉ số “chạy nhanh nhất trên file mẫu” để chọn thiết kế. Một chiến lược nhanh với 1.000 dòng có thể hết RAM khi dữ liệu tăng lên hàng chục triệu dòng.

## 13. Bài tập vận dụng

**Bài tập 1 — Chọn chiến lược.** Một file đơn hàng 12 GB được xử lý mỗi đêm trên máy có heap 512 MB. Mỗi bản ghi cần parse, lọc trạng thái, rồi tổng theo `customerId`. Hãy đề xuất cách đọc, vị trí giữ trạng thái theo khách hàng và các chỉ số cần đo. Vì sao chỉ thay `readAllLines` bằng `Files.lines` chưa chắc giải quyết toàn bộ vấn đề bộ nhớ?

**Bài tập 2 — Thiết kế batch an toàn.** Một API nhận tối đa 2.000 bản ghi mỗi request. Đầu vào có khoảng 2 triệu bản ghi; request có thể timeout sau khi server đã nhận dữ liệu. Hãy thiết kế kích thước lô, khóa idempotency, giới hạn retry, backoff, checkpoint và cách xử lý lô cuối. Giải thích tác động của request timeout tới việc tránh ghi trùng.

**Bài tập 3 — Đọc dữ liệu liên tục.** Sự kiện thanh toán đến từ broker liên tục; cần tổng doanh thu theo cửa sổ ngày. Hãy phân biệt giới hạn kích thước poll/micro-batch với độ dài cửa sổ thời gian, rồi trình bày cách quản lý dữ liệu đến muộn, state, watermark và backpressure.

**Bài tập 4 — Thử nghiệm Java.** Từ chương trình `ReadModesExample`, tạo bộ dữ liệu nhiều dòng hơn, chạy với `batchSize` bằng 1, 2, 100 và 1.000; kiểm tra các tổng luôn bằng nhau. Sau đó thêm một dòng sai định dạng để quan sát fail-fast, rồi phác thảo cách chuyển bản ghi lỗi sang danh sách quarantine **có giới hạn hoặc sink bên ngoài** thay vì giữ vô hạn trong RAM.

### Ghi nhớ

Nạp toàn bộ giúp thao tác thuận tiện khi **nguồn nhỏ và có giới hạn**. Đọc theo dòng giúp xử lý **dữ liệu lớn với bộ nhớ đọc nhỏ**. Đọc theo lô giúp **cân bằng bộ nhớ và hiệu suất tương tác với sink**. Dù chọn cách nào, pipeline vẫn phải thiết kế riêng trạng thái của phép biến đổi, điểm tiến độ, bảo đảm ghi kết quả và cơ chế khôi phục.
