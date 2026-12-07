# Đọc dữ liệu ngoài hệ thống qua lớp tích hợp và giữ lõi biến đổi thuần

Một chương trình phân tích doanh thu thường phải lấy dữ liệu từ bên ngoài: tệp CSV, cơ sở dữ liệu, HTTP API, hàng đợi thông điệp hoặc dịch vụ của đối tác. Đây là **những tác dụng phụ không thể loại bỏ** trong một ứng dụng thật. Vấn đề là ta có để những thao tác ấy len lỏi vào từng hàm tính toán, hay tạo một **lớp tích hợp có trách nhiệm rõ ràng** rồi truyền **giá trị đã chuẩn bị** vào lõi biến đổi thuần.

Trong bài thực hành này, chúng ta xây một công cụ Java 17 đọc báo cáo giao dịch từ CSV UTF-8 và tổng hợp doanh thu theo SKU. Mã sẽ được chia thành ba phần:

1. **Gateway/adapter đọc dữ liệu:** mở và đóng tệp, xử lý lỗi I/O, giới hạn kích thước dữ liệu được tiếp nhận.
2. **Bộ giải mã thuần:** nhận các dòng văn bản, kiểm tra định dạng, chuyển thành những `Sale` bất biến hoặc trả danh sách lỗi có số dòng.
3. **Lõi tổng hợp thuần:** nhận danh sách `Sale`, tính số lượng bán và số tiền theo SKU, trả `SalesReport` bất biến.

Phần điều phối ở ngoài kết nối các bước với nhau và quyết định cách in kết quả hoặc báo lỗi. Thiết kế này vận dụng mục tiêu module **`FUNCTIONAL_PROGRAMMING`**: hàm thuần, dữ liệu bất biến, hợp thành hàm, suy luận về tác dụng phụ và đánh đổi khi dùng phong cách hàm vào phần mềm thực tế. Ta cũng sẽ thấy tại sao **không cần biến mọi lớp thành một chuỗi `map`/`flatMap`** mới có thể duy trì tư duy lập trình hàm.

> **Phạm vi ví dụ:** CSV đơn giản, có đúng bốn cột và không có trường đặt trong dấu nháy chứa dấu phẩy/xuống dòng. Với CSV tổng quát từ đối tác, hãy dùng parser chuẩn có chính sách escape/quote/BOM rõ ràng. Bài tập trung vào ranh giới I/O và tính thuần, không triển khai đầy đủ chuẩn CSV.

## 1. Kết quả học tập

Sau khi hoàn thành bài, bạn có thể:

- Nhận diện **tác dụng phụ** của việc đọc file, kết nối mạng, truy vấn database và thời điểm một `Stream` thực sự tiêu thụ dữ liệu.
- Định nghĩa một **port** như `RawLinesGateway` để lõi xử lý không phụ thuộc `Path`, HTTP client hoặc JDBC.
- Viết adapter dùng `Files.lines` với **try-with-resources**, giới hạn đầu vào và chuyển lỗi đọc thành lỗi I/O có thể nhận biết.
- Viết hàm **`List<String> → DecodeResult`** có thể kiểm thử bằng dữ liệu trong bộ nhớ, không cần mở file.
- Viết hàm **`List<Sale> → SalesReport`** với đầu vào/đầu ra bất biến, phát hiện tràn số bằng `Math.addExact` và `Math.multiplyExact`.
- Phân biệt **dòng dữ liệu sai**, **lỗi đọc nguồn**, **lỗi tổng hợp số học** và **kết quả hợp lệ nhưng không có dữ liệu**.
- Viết unit test cho parser/core, test riêng adapter với tệp tạm và dùng fake gateway trong test điều phối.
- Giải thích khi nào nên vật chất hóa dữ liệu bằng `toList()` và khi nào cần một pipeline streaming được quản lý tài nguyên chặt chẽ.

## 2. Đề bài thực tế

Một đối tác xuất giao dịch thành tệp văn bản `sales.csv`:

```csv
date,sku,quantity,unitPriceVnd
2026-12-01,BOOK,2,100000
2026-12-01,PEN,1,40000
2026-12-02,BOOK,1,100000
```

Quy tắc của bài:

- `date` theo ISO `yyyy-MM-dd`.
- `sku` viết hoa, bắt đầu bằng chữ cái Latin, có thể có chữ số, dấu gạch dưới hoặc dấu gạch nối, tối đa 16 ký tự.
- `quantity` phải là số nguyên dương.
- `unitPriceVnd` là số nguyên không âm, đơn vị **VND**, không phải `double`.
- Mỗi dòng có doanh thu bằng `quantity × unitPriceVnd`.
- Báo cáo gồm số dòng giao dịch, số đơn vị bán, tổng doanh thu và doanh thu theo SKU.
- Nếu có **bất kỳ dòng không hợp lệ**, từ chối **toàn bộ lô** thay vì âm thầm bỏ dòng lỗi.
- Nếu tính toán vượt `long`, phát hiện lỗi thay vì chấp nhận số âm do overflow.

Kết quả kỳ vọng cho dữ liệu trên:

| Chỉ tiêu | Giá trị |
| --- | ---: |
| Số dòng giao dịch | 3 |
| Số đơn vị bán | 4 |
| Tổng doanh thu | 340.000 VND |
| Doanh thu BOOK | 300.000 VND |
| Doanh thu PEN | 40.000 VND |

Cố ý **không** thêm thuế, giảm giá hay làm tròn phức tạp. Phần quan trọng là đường đi của dữ liệu và trách nhiệm xử lý lỗi.

### 2.1. Nguồn dữ liệu bên ngoài khác dữ liệu tin cậy

Nội dung file có thể bị thiếu header, chứa ngày sai, số âm, SKU không hợp lệ hoặc số vượt `long`. Bởi vậy:

- **Adapter không mặc nhiên tin nội dung file.**
- **Parser thuần** kiểm tra hợp đồng biểu diễn và dữ liệu miền.
- **Lõi tính toán** chỉ làm việc với kiểu `Sale` đã vượt qua các bất biến cơ bản.
- **Application shell** giữ trách nhiệm thông báo lỗi đúng loại.

Đặc biệt, `unitPriceVnd` trong file là số do nguồn bên ngoài cung cấp. Ở hệ thống tính tiền thật, cần xác định nguồn giá có thẩm quyền và đối soát với catalog hoặc chính sách ký số; ví dụ này chỉ làm **báo cáo từ dữ liệu đầu vào được chỉ định**, không thay hệ thống xác nhận giao dịch.

## 3. Phân tầng dữ liệu và tác dụng phụ

Sơ đồ kiến trúc:

```mermaid
flowchart TD
    A["File CSV / API / Database"] --> B["Adapter: RawLinesGateway"]
    B --> C["List<String> snapshot"]
    C --> D["CsvDecoder.decode: pure"]
    D --> E{"DecodedSales hay RejectedSales?"}
    E -->|Rejected| F["Lỗi có số dòng"]
    E -->|Decoded| G["List<Sale> bất biến"]
    G --> H["SalesCore.summarize: pure"]
    H --> I["SalesReport bất biến"]
    I --> J["CLI / HTTP / Batch output"]
    B -. "IOException" .-> K["I/O error boundary"]
    H -. "ArithmeticException" .-> L["Numeric error boundary"]
```

Phân biệt rõ ba phạm vi:

| Phần | Đầu vào | Đầu ra | Có đọc thế giới ngoài? |
| --- | --- | --- | --- |
| `CsvFileLines.readLines()` | `Path` và cấu hình giới hạn | `List<String>` hoặc `IOException` | **Có** |
| `CsvDecoder.decode(...)` | Danh sách chuỗi đã có | `DecodedSales` hoặc `RejectedSales` | **Không** |
| `SalesCore.summarize(...)` | Danh sách `Sale` | `SalesReport` hoặc lỗi số học | **Không** |
| `main`/use case | Cấu hình, gateway | In báo cáo / báo lỗi | **Có** |

Điều kiện quan trọng: dữ liệu được đưa vào lõi phải ổn định về giá trị. `String` và các trường của `Sale` trong ví dụ là bất biến. Những list/Map được công bố từ mô hình cũng được tạo bản sao phòng vệ.

**Functional core / imperative shell** không có nghĩa toàn bộ luồng từ file đến màn hình là thuần. Nó có nghĩa **ta biết chính xác phần nào thuần để suy luận và phần nào có hiệu ứng để kiểm soát vòng đời**.

## 4. Bước 1 — Thiết kế hợp đồng dữ liệu trước khi đọc file

Hãy xác định những loại dữ liệu đi qua từng ranh giới:

```text
Tệp/HTTP body
    ↓
List<String>             // Văn bản chưa tin cậy
    ↓ decode
DecodeResult
    ├─ RejectedSales     // Lỗi theo dòng
    └─ DecodedSales      // Dữ liệu Sale hợp lệ
            ↓ summarize
        SalesReport      // Giá trị tổng hợp
```

Một `Sale` chứa:

```java
record Sale(
        LocalDate date,
        String sku,
        int quantity,
        long unitPriceVnd
) {}
```

Với các bất biến:

```text
date != null
sku matches [A-Z][A-Z0-9_-]{0,15}
quantity > 0
unitPriceVnd >= 0
```

Ta sẽ thực thi kiểm tra ngay trong constructor của record. Khi có một đối tượng `Sale` hợp lệ, phép tính doanh thu không cần kiểm tra lại từng dấu phẩy trong CSV.

### 4.1. Vì sao không để hàm tổng hợp nhận List<String>?

Một chữ ký:

```java
long total(List<String> rawLines);
```

buộc hàm tổng hợp phải biết cách tách CSV, xử lý ngày sai và số âm, đồng thời tính tổng. Nó mang quá nhiều lý do để thay đổi:

- Format đối tác thay từ CSV sang JSON.
- Quy tắc kiểm tra SKU thay đổi.
- Thuật toán tổng hợp thay đổi.
- Cách trình bày lỗi thay đổi.

Tách thành:

```java
DecodeResult decodeCsv(List<String> lines);
SalesReport summarize(List<Sale> sales);
```

cho phép thay adapter/định dạng mà vẫn giữ **một mô hình Sale và một quy tắc tổng hợp**. Đó là giá trị tái sử dụng thực tế, không chỉ là tách file cho nhiều.

## 5. Bước 2 — Đặt cổng tích hợp RawLinesGateway

Một **port** mô tả dữ liệu mà use case cần, không mô tả tất cả chi tiết filesystem:

```java
@FunctionalInterface
interface RawLinesGateway {
    List<String> readLines() throws IOException;
}
```

Lợi ích:

- Use case có thể nhận dữ liệu từ tệp, HTTP hoặc một fake trong test.
- Mỗi adapter chịu trách nhiệm **mở/đóng nguồn và phân loại lỗi I/O**.
- Parser và core không cần biết `Path`, `Files.lines` hay cơ chế truyền tải.
- Một interface có **một method trừu tượng** có thể được hiện thực bằng lambda trong test.

Không nhất thiết mọi ứng dụng đều cần interface như vậy. Nếu chương trình chỉ có một method đọc file một lần, thêm port có thể là abstraction thừa. Trong bài thực hành, port có vai trò rõ ràng: **thay nguồn ngoài hệ thống mà không thay phép biến đổi thuần và không cần file trong unit test**.

### 5.1. Không dùng kiểu trả về chứa tài nguyên chưa rõ chủ sở hữu

Cân nhắc hai chữ ký:

```java
List<String> readLines() throws IOException;
Stream<String> streamLines() throws IOException;
```

Chữ ký `List<String>` nói rằng adapter **đã đọc và materialize** dữ liệu trước khi trả về. Sau khi trả, use case không cần giữ một file handle.

Chữ ký `Stream<String>` có thể biểu diễn một pipeline đang giữ file handle. Bên gọi phải biết:

- Ai **đóng Stream**?
- Khi nào terminal operation chạy?
- Có thể gọi terminal operation nhiều lần không?
- Nếu consumer dừng sớm thì file handle có được đóng không?

Bài chọn `List<String>` cho tệp nhỏ có giới hạn, để **đơn giản hóa hợp đồng vòng đời**. Phần nâng cao sẽ thảo luận phương án streaming cho dữ liệu rất lớn.

## 6. Bước 3 — Adapter đọc CSV UTF-8 có quản lý tài nguyên

Một adapter filesystem có nhiệm vụ **thực hiện hiệu ứng đọc**, không tính doanh thu. Phác họa:

```java
record CsvFileLines(Path path) implements RawLinesGateway {

    @Override
    public List<String> readLines() throws IOException {
        try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
            return lines.toList();
        }
    }
}
```

Dùng `try-with-resources` vì `Files.lines` tạo một Stream gắn với nguồn I/O. Gọi `toList()` không có nghĩa mọi Stream tự được đóng; **khối try** mới là nơi đảm bảo việc đóng khi rời scope theo đường bình thường hoặc khi ném exception.

### 6.1. Chặn đầu vào trước khi materialize

Bản phác họa trên đọc toàn bộ file vào bộ nhớ. Với dữ liệu đối tác, cần ít nhất một ngân sách tiếp nhận. Trong ví dụ chạy độc lập ở phần sau, adapter dùng:

```java
private static final long MAX_BYTES = 1_048_576L;
private static final int MAX_LINES = 10_000;
```

Trước khi đọc, kiểm tra kích thước file bằng `Files.size`, sau đó chỉ lấy tối đa `MAX_LINES + 1` dòng để biết nguồn vượt giới hạn hay không.

Cần hiểu giới hạn:

- `Files.size(path)` chỉ kiểm tra kích thước **ở thời điểm gọi**. File có thể đổi trong lúc đọc.
- Một dòng rất dài có thể tốn bộ nhớ đáng kể trước khi được trả về từ `Files.lines`.
- `limit(n)` là giới hạn số **dòng**, không phải giới hạn số byte trong lúc giải mã.
- Một hệ thống đối mặt đầu vào thù địch cần cách đọc **giới hạn byte liên tục**, giới hạn độ dài từng dòng và chính sách xử lý thay đổi file nhất quán.

Những hạn chế đó không phủ nhận giá trị của adapter; chúng chỉ nhắc rằng **bảo vệ tài nguyên thuộc ranh giới I/O**, không thuộc hàm tính tổng.

### 6.2. Lỗi I/O không phải dòng CSV sai

Phải phân biệt:

- Không mở được file, lỗi quyền đọc, lỗi lưu trữ → **`IOException`**.
- Có đọc được file, nhưng hàng ngày không đúng định dạng → **`RejectedSales`** với số dòng.
- Có các dòng hợp lệ nhưng tổng vượt `long` → **`ArithmeticException`** hoặc một kết quả lỗi số học được mô hình hóa theo nghiệp vụ.

Không nên:

```java
try {
    return Files.readAllLines(path);
} catch (IOException error) {
    return List.of(); // Sai nếu che lỗi đọc thành "file rỗng".
}
```

Việc này khiến bên gọi không biết hệ thống **không thể đọc file** hay **đã đọc file rỗng thật**. Lỗi hạ tầng và giá trị dữ liệu là hai trạng thái khác nhau.

## 7. Bước 4 — Giải mã dữ liệu bằng một phép biến đổi thuần

Bộ giải mã nhận **nội dung đã có sẵn trong bộ nhớ**, không tự mở file. Nó trả kết quả có tên:

```text
DecodedSales(List<Sale>)
RejectedSales(List<RowIssue>)
```

Một `RowIssue` có:

```text
lineNumber: số dòng của file (bắt đầu từ 1)
code: mã lỗi ổn định để phân loại
message: mô tả an toàn cho người đọc
```

Ta chọn chiến lược **tích lũy lỗi theo dòng**: nếu có nhiều dòng sai, parser trả một danh sách lỗi, không dừng ở lỗi đầu tiên. Nhưng **không tạo báo cáo một phần** khi còn lỗi.

### 7.1. Tại sao không trả null hoặc Optional<List<Sale>>?

Nếu trả `null` hoặc `Optional.empty()`, bên gọi không biết vì:

- Thiếu header.
- Không có giao dịch.
- Sai ngày tháng.
- Sai số lượng.
- Thiếu cột.
- SKU không hợp lệ.

Với yêu cầu cần thông báo người gửi sửa file, kiểu lỗi có cấu trúc có giá trị nghiệp vụ. `DecodedSales` và `RejectedSales` là dạng **sum type** bằng `sealed interface` và `record` của Java 17.

Chúng có vai trò gần với `Either<Error, Value>` hoặc `Result<Value, Error>` trong lập trình hàm, nhưng **JDK 17 không có generic `Result` chuẩn** để tự động dùng. Ở đây tên riêng giúp thông điệp rõ hơn.

### 7.2. Sửa format không được làm thay quy tắc tổng hợp

Nếu sau này đối tác gửi JSON, adapter/decoder mới có thể trả cùng `List<Sale>`. `SalesCore.summarize` không phải sửa.

Điểm cốt lõi là **hợp đồng giá trị giữa boundary và core**, không phải chương trình chỉ được có một decoder.

## 8. Bước 5 — Lõi tổng hợp chỉ nhận Sale bất biến

Phép tính chính:

\[
\operatorname{lineAmount}(s)=s.quantity\times s.unitPriceVnd
\]

\[
\operatorname{totalVnd}(sales)=
\sum_{s\in sales}\operatorname{lineAmount}(s)
\]

Với từng SKU:

\[
\operatorname{totalBySku}(k)=
\sum_{s\in sales,\ s.sku=k}\operatorname{lineAmount}(s)
\]

Hàm có thể viết bằng vòng lặp cục bộ:

```java
long total = 0L;
Map<String, Long> perSku = new TreeMap<>();

for (Sale sale : sales) {
    long amount = Math.multiplyExact(
            sale.unitPriceVnd(), (long) sale.quantity()
    );

    total = Math.addExact(total, amount);
    perSku.merge(sale.sku(), amount, Math::addExact);
}
```

**Vòng lặp không phá tính thuần** khi các đối tượng mutable như `total` và `perSku` được tạo riêng cho lời gọi, không được chia sẻ với thế giới ngoài, và kết quả công bố là snapshot bất biến.

### 8.1. Vì sao không dùng Double cho tiền?

`double` có sai số biểu diễn với nhiều phân số thập phân. Ví dụ dùng **số nguyên VND** nên mỗi phép cộng/nhân có kết quả chính xác trong miền `long` hợp lệ.

Khi số tiền vượt giới hạn, `Math.addExact` và `Math.multiplyExact` báo lỗi số học xác định. Nếu nghiệp vụ cần số tiền lớn hơn hoặc đơn vị có phần lẻ, có thể dùng `BigInteger` hoặc `BigDecimal` với quy tắc scale, rounding và đơn vị tiền rõ ràng.

### 8.2. Tránh để Map mutable thoát ra ngoài

Nếu `SalesReport` chứa chính `TreeMap` mutable, bên gọi có thể sửa số tiền sau khi hàm trả về:

```java
Map<String, Long> totals = new TreeMap<>();
// ... tính toán ...
return new SalesReport(total, totals);
```

Một record **không tự tạo bất biến sâu**. Constructor của `SalesReport` phải tạo một bản sao không cho sửa, hoặc dùng `Map.copyOf` nếu không cần bảo đảm thứ tự lặp.

Trong ví dụ hoàn chỉnh, dùng:

```java
amountBySku = Collections.unmodifiableMap(
        new TreeMap<>(amountBySku)
);
```

Nó giữ thứ tự SKU tăng dần cho CLI, đồng thời không để người gọi sửa map đã công bố.

## 9. Chương trình Java 17 chạy độc lập

Đây là ví dụ hoàn chỉnh của bài thực hành. Lưu tất cả mã bên dưới vào tệp `ExternalSalesReportDemo.java`. Không cần Spring hoặc thư viện parser CSV bên ngoài.

Chương trình nhận **một đường dẫn file** từ command line, đọc bằng adapter, giải mã thuần, tính tổng thuần rồi in kết quả.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Stream;

public final class ExternalSalesReportDemo {

    private ExternalSalesReportDemo() {}

    // =========================================================
    // 1. Giá trị domain: không phụ thuộc filesystem hay HTTP.
    // =========================================================

    public record Sale(
            LocalDate date,
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public Sale {
            Objects.requireNonNull(date, "date");
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z][A-Z0-9_-]{0,15}") ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid sale value"
                );
            }
        }
    }

    public record RowIssue(
            int lineNumber,
            String code,
            String message
    ) {
        public RowIssue {
            if (lineNumber <= 0) {
                throw new IllegalArgumentException(
                        "lineNumber must be positive"
                );
            }
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
        }
    }

    public sealed interface DecodeResult
            permits DecodedSales, RejectedSales {}

    public record DecodedSales(List<Sale> sales)
            implements DecodeResult {
        public DecodedSales {
            sales = List.copyOf(sales);
        }
    }

    public record RejectedSales(List<RowIssue> issues)
            implements DecodeResult {
        public RejectedSales {
            issues = List.copyOf(issues);
        }
    }

    public record SalesReport(
            int rowsProcessed,
            long unitsSold,
            long totalVnd,
            Map<String, Long> amountBySku
    ) {
        public SalesReport {
            Objects.requireNonNull(amountBySku, "amountBySku");

            // Snapshot độc lập và không sửa được từ bên ngoài.
            amountBySku = Collections.unmodifiableMap(
                    new TreeMap<>(amountBySku)
            );
        }
    }

    // =========================================================
    // 2. Port và file adapter: chỉ nơi này làm I/O.
    // =========================================================

    @FunctionalInterface
    public interface RawLinesGateway {
        List<String> readLines() throws IOException;
    }

    public record CsvFileLines(Path path)
            implements RawLinesGateway {

        private static final long MAX_BYTES = 1_048_576L;
        private static final int MAX_LINES = 10_000;

        public CsvFileLines {
            Objects.requireNonNull(path, "path");
        }

        @Override
        public List<String> readLines() throws IOException {
            if (Files.size(path) > MAX_BYTES) {
                throw new IOException("CSV exceeds byte limit");
            }

            try (Stream<String> stream =
                         Files.lines(path, StandardCharsets.UTF_8)) {

                // Đọc thêm một dòng để nhận biết vượt ngưỡng.
                List<String> loaded =
                        stream.limit(MAX_LINES + 1L).toList();

                if (loaded.size() > MAX_LINES) {
                    throw new IOException("CSV exceeds line limit");
                }

                return loaded;

            } catch (UncheckedIOException wrapped) {
                // Files.lines có thể gói lỗi đọc phát sinh
                // trong terminal operation thành UncheckedIOException.
                throw wrapped.getCause();
            }
        }
    }

    // =========================================================
    // 3. Pure decoder: List<String> -> DecodeResult.
    // =========================================================

    public static final class CsvDecoder {
        private static final String HEADER =
                "date,sku,quantity,unitPriceVnd";

        private CsvDecoder() {}

        public static DecodeResult decode(List<String> source) {
            Objects.requireNonNull(source, "source");
            List<String> lines = List.copyOf(source);

            if (lines.isEmpty()) {
                return new RejectedSales(List.of(
                        new RowIssue(
                                1,
                                "MISSING_HEADER",
                                "The input is empty"
                        )
                ));
            }

            if (!HEADER.equals(lines.get(0).strip())) {
                return new RejectedSales(List.of(
                        new RowIssue(
                                1,
                                "INVALID_HEADER",
                                "Expected: " + HEADER
                        )
                ));
            }

            List<Sale> parsed = new ArrayList<>();
            List<RowIssue> issues = new ArrayList<>();

            // Index 0 là header; số dòng báo lỗi bắt đầu từ 1.
            for (int i = 1; i < lines.size(); i++) {
                int lineNumber = i + 1;
                String row = lines.get(i);

                // -1 giữ cả trường rỗng ở cuối dòng.
                String[] fields = row.split(",", -1);

                if (fields.length != 4) {
                    issues.add(new RowIssue(
                            lineNumber,
                            "COLUMN_COUNT",
                            "Expected exactly 4 columns"
                    ));
                    continue;
                }

                try {
                    LocalDate date =
                            LocalDate.parse(fields[0].strip());

                    String sku = fields[1].strip();

                    int quantity = Integer.parseInt(
                            fields[2].strip()
                    );

                    long unitPrice = Long.parseLong(
                            fields[3].strip()
                    );

                    parsed.add(new Sale(
                            date, sku, quantity, unitPrice
                    ));

                } catch (DateTimeParseException |
                         IllegalArgumentException invalid) {
                    // Chỉ lỗi định dạng/giá trị được chuyển
                    // thành lỗi dòng, không nuốt mọi RuntimeException.
                    issues.add(new RowIssue(
                            lineNumber,
                            "INVALID_ROW",
                            "Invalid date, SKU, quantity or price"
                    ));
                }
            }

            if (parsed.isEmpty() && issues.isEmpty()) {
                issues.add(new RowIssue(
                        2,
                        "NO_DATA_ROWS",
                        "At least one sale row is required"
                ));
            }

            // Không trả dữ liệu một phần nếu có bất kỳ lỗi.
            if (!issues.isEmpty()) {
                return new RejectedSales(issues);
            }

            return new DecodedSales(parsed);
        }
    }

    // =========================================================
    // 4. Functional core: List<Sale> -> SalesReport.
    // =========================================================

    public static final class SalesCore {
        private SalesCore() {}

        public static SalesReport summarize(
                List<Sale> source
        ) {
            Objects.requireNonNull(source, "source");

            // Sale là giá trị bất biến.
            List<Sale> sales = List.copyOf(source);

            long totalVnd = 0L;
            long unitsSold = 0L;
            Map<String, Long> bySku = new TreeMap<>();

            for (Sale sale : sales) {
                long lineAmount = Math.multiplyExact(
                        sale.unitPriceVnd(),
                        (long) sale.quantity()
                );

                totalVnd = Math.addExact(
                        totalVnd, lineAmount
                );

                unitsSold = Math.addExact(
                        unitsSold, (long) sale.quantity()
                );

                bySku.merge(
                        sale.sku(),
                        lineAmount,
                        Math::addExact
                );
            }

            return new SalesReport(
                    sales.size(),
                    unitsSold,
                    totalVnd,
                    bySku
            );
        }
    }

    // =========================================================
    // 5. Imperative shell: kết nối và hiển thị.
    // =========================================================

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java ExternalSalesReportDemo <csv-path>"
            );
            return;
        }

        RawLinesGateway gateway =
                new CsvFileLines(Path.of(args[0]));

        try {
            List<String> rawLines = gateway.readLines();

            DecodeResult decoded =
                    CsvDecoder.decode(rawLines);

            if (decoded instanceof RejectedSales rejected) {
                for (RowIssue issue : rejected.issues()) {
                    System.err.printf(
                            "line=%d code=%s message=%s%n",
                            issue.lineNumber(),
                            issue.code(),
                            issue.message()
                    );
                }
                return;
            }

            DecodedSales accepted = (DecodedSales) decoded;

            SalesReport report =
                    SalesCore.summarize(accepted.sales());

            System.out.println(
                    "rows=" + report.rowsProcessed()
            );
            System.out.println(
                    "units=" + report.unitsSold()
            );
            System.out.println(
                    "totalVnd=" + report.totalVnd()
            );

            report.amountBySku().forEach(
                    (sku, amount) ->
                            System.out.println(
                                    sku + "=" + amount
                            )
            );

        } catch (IOException sourceFailure) {
            System.err.println(
                    "SOURCE_IO_ERROR: " +
                    sourceFailure.getClass().getSimpleName()
            );
        } catch (ArithmeticException overflow) {
            System.err.println(
                    "AMOUNT_OVERFLOW: cannot represent the report"
            );
        }
    }
}
```

### 9.1. Điểm chú ý khi đọc chương trình

**`CsvFileLines` không biết `Sale` là gì.** Nó chỉ chịu trách nhiệm tạo một snapshot các dòng UTF-8 với hợp đồng giới hạn.

**`CsvDecoder` không biết `Path` hay HTTP là gì.** Một danh sách chuỗi giống nhau cho kết quả decode giống nhau, với những điều kiện về dữ liệu đầu vào đã nêu.

**`SalesCore` không biết CSV là gì.** Nó chỉ tính trên các record `Sale` bất biến. Ta có thể gọi nó từ file, JSON, một fake hoặc trực tiếp trong unit test.

**`main` không phải hàm thuần.** Nó tạo gateway, đọc file, phân nhánh kết quả, in stdout/stderr. Đó là nơi có hiệu ứng được tổ chức rõ, không phải một lỗi thiết kế.

### 9.2. Tại sao dùng vòng lặp trong core vẫn hợp lý?

Một số người cho rằng lập trình hàm buộc phải viết:

```java
sales.stream().collect(...);
```

Thực tế, mục tiêu là **hành vi quan sát được**. Trong `SalesCore.summarize`:

- `totalVnd`, `unitsSold` và `bySku` được tạo mới cho mỗi lần gọi.
- Không một đối tượng mutable nào của phép tính bị chia sẻ ra ngoài.
- Dữ liệu nguồn `Sale` không bị sửa.
- `SalesReport` chụp một bản sao Map không sửa được.

Vì vậy, theo mô hình giá trị đã nêu, phép tổng hợp **thuần**, dù hiện thực dùng biến cục bộ mutable. Dùng một custom collector có thể phù hợp ở bài toán khác, nhưng sẽ làm ví dụ này khó theo dấu hơn nếu chỉ để tránh `for`.

### 9.3. Chính sách lỗi được chủ động lựa chọn

`CsvDecoder.decode` tích lũy mọi lỗi có thể phát hiện **ở mức dòng**, rồi trả `RejectedSales` nếu có ít nhất một lỗi. Nó không xuất dữ liệu parse một phần cho core.

`SalesCore.summarize` dùng phép toán `Exact` nên lỗi số học được thể hiện bằng `ArithmeticException`. `main` nhận biết lỗi này riêng, không đổi thành lỗi định dạng CSV.

Lỗi mở file/đọc giữa chừng được giữ là `IOException`. Cách phân loại này giúp người dùng và hệ thống giám sát biết **cần sửa dữ liệu**, **cần sửa nguồn tích hợp** hay **cần tăng miền biểu diễn số tiền**.

## 10. Bước 6 — Chạy ví dụ trên dữ liệu minh họa

Tạo `sales.csv` với nội dung ở mục 2, đặt cạnh `ExternalSalesReportDemo.java`.

Trên môi trường có JDK 17 trở lên, biên dịch và chạy:

```bash
javac -encoding UTF-8 ExternalSalesReportDemo.java
java ExternalSalesReportDemo sales.csv
```

Nếu đường dẫn chứa khoảng trắng, đặt trong dấu nháy:

```text
java ExternalSalesReportDemo "D:\Data Files\sales.csv"
```

Kết quả minh họa:

```text
rows=3
units=4
totalVnd=340000
BOOK=300000
PEN=40000
```

Đây là hướng dẫn cho người học chạy trong dự án thực hành của họ. Các ví dụ mã được thiết kế cho Java 17; việc biên dịch/kiểm thử thực tế cần JDK, đường dẫn và dependency phù hợp ở môi trường chạy.

### 10.1. Thử các trường hợp lỗi

**Thiếu header:**

```csv
2026-12-01,BOOK,2,100000
```

Kỳ vọng: `line=1`, mã `INVALID_HEADER`. File không được diễn giải nhầm dòng dữ liệu đầu thành header hợp lệ.

**Dòng có số lượng âm:**

```csv
date,sku,quantity,unitPriceVnd
2026-12-01,BOOK,-2,100000
```

Kỳ vọng: `line=2`, mã `INVALID_ROW`; không có báo cáo thành công.

**Sai số cột và sai ngày trên hai dòng:**

```csv
date,sku,quantity,unitPriceVnd
2026-13-01,BOOK,2,100000
PEN,1,40000
```

Kỳ vọng: ít nhất hai `RowIssue` cho dòng 2 và 3, vì decoder **tích lũy lỗi**, không dừng ngay ở dòng sai đầu tiên.

**Không đọc được file:**

```text
java ExternalSalesReportDemo file-khong-ton-tai.csv
```

Kỳ vọng: một thông báo `SOURCE_IO_ERROR`. Nó không được đổi thành `NO_DATA_ROWS` vì khác biệt giữa *không đọc được nguồn* và *đã đọc tệp chỉ có header* là quan trọng.

**Tính tiền tràn:**

```csv
date,sku,quantity,unitPriceVnd
2026-12-01,BIG,2,9223372036854775807
```

Dòng hợp lệ về hình dạng và giá trị đơn lẻ, nhưng `2 × Long.MAX_VALUE` vượt `long`. Kỳ vọng: `AMOUNT_OVERFLOW`, không phải số tổng âm hoặc lỗi SKU.

### 10.2. Lưu ý với exit code

`main` trên chỉ in thông báo và `return`. Nó **chưa thiết kế mã thoát (exit code) cho batch scheduler**. Trong một CLI dùng ở production, cần quy ước trạng thái thoát khác nhau khi thành công, lỗi dữ liệu, lỗi I/O hoặc lỗi tính toán, rồi viết integration test cho hợp đồng ấy.

Không nên coi việc in một dòng lỗi lên stderr là toàn bộ chính sách vận hành.

## 11. Bước 7 — Unit test decoder không mở file

Lõi biến đổi thuần đặc biệt hữu ích vì có thể test bằng chuỗi trong bộ nhớ.

Đặt `ExternalSalesReportDemo.java` trong nguồn chính của dự án JUnit 5; ví dụ test dưới đây có thể lưu thành `ExternalSalesReportDemoTest.java` trong nguồn kiểm thử.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

class ExternalSalesReportDemoTest {

    @Test
    void decodesValidRowsWithoutFileAccess() {
        List<String> raw = List.of(
                "date,sku,quantity,unitPriceVnd",
                "2026-12-01,BOOK,2,100000",
                "2026-12-01,PEN,1,40000",
                "2026-12-02,BOOK,1,100000"
        );

        var decoded =
                ExternalSalesReportDemo.CsvDecoder.decode(raw);

        var accepted = assertInstanceOf(
                ExternalSalesReportDemo.DecodedSales.class,
                decoded
        );

        assertEquals(3, accepted.sales().size());

        var report = ExternalSalesReportDemo.SalesCore
                .summarize(accepted.sales());

        assertEquals(3, report.rowsProcessed());
        assertEquals(4L, report.unitsSold());
        assertEquals(340_000L, report.totalVnd());

        assertEquals(
                Map.of("BOOK", 300_000L, "PEN", 40_000L),
                report.amountBySku()
        );
    }

    @Test
    void rejectsAllRowsWhenAnyRowIsInvalid() {
        List<String> raw = List.of(
                "date,sku,quantity,unitPriceVnd",
                "2026-13-01,BOOK,2,100000",
                "2026-12-02,PEN,-1,40000",
                "2026-12-02,BOOK,1,100000"
        );

        var decoded =
                ExternalSalesReportDemo.CsvDecoder.decode(raw);

        var rejected = assertInstanceOf(
                ExternalSalesReportDemo.RejectedSales.class,
                decoded
        );

        assertEquals(2, rejected.issues().size());
        assertEquals(2, rejected.issues().get(0).lineNumber());
        assertEquals(3, rejected.issues().get(1).lineNumber());
    }

    @Test
    void reportsInvalidHeaderSeparately() {
        var decoded =
                ExternalSalesReportDemo.CsvDecoder.decode(
                        List.of("WRONG,HEADER")
                );

        var rejected = assertInstanceOf(
                ExternalSalesReportDemo.RejectedSales.class,
                decoded
        );

        assertEquals(
                "INVALID_HEADER",
                rejected.issues().get(0).code()
        );
    }

    @Test
    void pureCoreDoesNotChangeInputList() {
        var date = LocalDate.parse("2026-12-01");

        List<ExternalSalesReportDemo.Sale> mutable =
                new ArrayList<>(List.of(
                        new ExternalSalesReportDemo.Sale(
                                date, "BOOK", 2, 100_000L
                        )
                ));

        List<ExternalSalesReportDemo.Sale> before =
                List.copyOf(mutable);

        var report = ExternalSalesReportDemo.SalesCore
                .summarize(mutable);

        assertEquals(before, mutable);
        assertEquals(200_000L, report.totalVnd());

        assertThrows(
                UnsupportedOperationException.class,
                () -> report.amountBySku()
                        .put("OTHER", 10L)
        );
    }

    @Test
    void multiplicationOverflowFailsExplicitly() {
        var one = new ExternalSalesReportDemo.Sale(
                LocalDate.parse("2026-12-01"),
                "BIG",
                2,
                Long.MAX_VALUE
        );

        assertThrows(
                ArithmeticException.class,
                () -> ExternalSalesReportDemo.SalesCore
                        .summarize(List.of(one))
        );
    }

    @Test
    void reorderingSalesDoesNotChangeTotals() {
        var date = LocalDate.parse("2026-12-01");

        List<ExternalSalesReportDemo.Sale> source =
                List.of(
                        new ExternalSalesReportDemo.Sale(
                                date, "BOOK", 2, 100_000L
                        ),
                        new ExternalSalesReportDemo.Sale(
                                date, "PEN", 1, 40_000L
                        )
                );

        List<ExternalSalesReportDemo.Sale> reversed =
                new ArrayList<>(source);

        java.util.Collections.reverse(reversed);

        assertEquals(
                ExternalSalesReportDemo.SalesCore
                        .summarize(source),
                ExternalSalesReportDemo.SalesCore
                        .summarize(reversed)
        );
    }
}
```

### 11.1. Unit test chứng minh điều gì?

- Decoder phân biệt dữ liệu hợp lệ và dữ liệu sai.
- Lõi tổng hợp trả đúng giá trị đã biết.
- Dữ liệu nguồn không bị sửa.
- Map kết quả không cho sửa.
- Overflow lộ ra thay vì âm thầm tạo số sai.
- Đảo thứ tự dòng không đổi báo cáo trong bài toán tổng hợp này.

Các test **không tự chứng minh toàn bộ chương trình tuyệt đối thuần**: vẫn cần review xem code có thêm logger, clock hoặc biến toàn cục nào không. Nhưng việc không cần file hay database khi test decoder và core cho thấy ranh giới giữa logic và I/O đã được tách hợp lý.

### 11.2. Quan hệ biến hình và tiền đề

Quy luật:

\[
summarize(permutation(sales))=summarize(sales)
\]

đúng vì phép tính hiện tại chỉ cộng tổng theo SKU, không giữ thứ tự giao dịch và sử dụng số học nguyên trong miền không tràn. Nếu ngày/giờ đầu vào quyết định chính sách khuyến mãi hoặc bộ tổng hợp trả **danh sách top-N có tie-break theo thứ tự**, quan hệ có thể cần điều chỉnh.

Đừng áp dụng một MR chỉ vì nó “trông hợp lý”; hãy chứng minh nó từ **hợp đồng nghiệp vụ**.

## 12. Test lớp tích hợp riêng với tệp tạm

Kiểm thử parser thuần không chứng minh việc mở/đóng file đúng. Chúng ta cần **integration test nhỏ ở adapter**, không cần khởi động toàn bộ ứng dụng.

JUnit 5 cung cấp `@TempDir` để tạo thư mục tạm trong phạm vi test.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CsvFileLinesIntegrationTest {

    @TempDir
    Path tempDir;

    @Test
    void readsUtf8LinesFromRealFile() throws IOException {
        Path input = tempDir.resolve("sales.csv");

        Files.writeString(
                input,
                "date,sku,quantity,unitPriceVnd\n" +
                "2026-12-01,BOOK,2,100000\n",
                StandardCharsets.UTF_8
        );

        var gateway =
                new ExternalSalesReportDemo.CsvFileLines(input);

        assertEquals(
                List.of(
                        "date,sku,quantity,unitPriceVnd",
                        "2026-12-01,BOOK,2,100000"
                ),
                gateway.readLines()
        );
    }

    @Test
    void missingFileIsAnIoFailure() {
        Path absent = tempDir.resolve("missing.csv");

        var gateway =
                new ExternalSalesReportDemo.CsvFileLines(absent);

        assertThrows(
                IOException.class,
                gateway::readLines
        );
    }
}
```

Hai test này kiểm tra **cụ thể adapter filesystem**. Chúng không thay thế unit test của decoder hay tổng hợp. Một lỗi như BOM UTF-8, encoding không hợp lệ hoặc file đang bị sửa trong lúc đọc cần thêm test nếu nằm trong hợp đồng sản phẩm.

### 12.1. Vì sao không mock Files.lines trong core test?

Nếu một test muốn kiểm tra phép cộng `unitPrice × quantity` mà phải mock `Files.lines`, có thể lõi đã phụ thuộc I/O không cần thiết. Đặt **IO test tại adapter**, đặt **value test tại core** giúp bộ kiểm thử nhanh hơn và có nguồn lỗi rõ hơn.

## 13. Test điều phối bằng fake gateway

Một port duy nhất có thể hiện thực bằng lambda:

```java
ExternalSalesReportDemo.RawLinesGateway fake = () ->
        List.of(
                "date,sku,quantity,unitPriceVnd",
                "2026-12-01,BOOK,2,100000"
        );

List<String> input = fake.readLines();

var decoded =
        ExternalSalesReportDemo.CsvDecoder.decode(input);
```

Không cần tạo file thật để kiểm tra pipeline **đọc từ port → giải mã → tổng hợp** ở mức application service.

Để test sự phân biệt giữa lỗi hạ tầng và lỗi dữ liệu, fake có thể ném `IOException`:

```java
ExternalSalesReportDemo.RawLinesGateway failing = () -> {
    throw new IOException("Simulated source failure");
};
```

Một test có thể gọi use case với fake này và xác nhận lỗi nguồn **không được đổi thành `RejectedSales(NO_DATA_ROWS)`**.

### 13.1. Vì sao chưa tạo một generic framework cho pipeline?

Một cách dễ lạm dụng là tạo `Pipeline<I,O,E,F>`, nhiều adapter và bộ compose tổng quát chỉ để chạy ba bước. Điều đó có thể khiến bài toán trở nên khó gỡ lỗi hơn.

Trong bài này:

- `RawLinesGateway` có mục tiêu rõ: **thay nguồn dữ liệu**.
- `CsvDecoder.decode` có mục tiêu rõ: **giải mã với lỗi theo dòng**.
- `SalesCore.summarize` có mục tiêu rõ: **tổng hợp thuần**.

Ba tên miền này đủ thể hiện workflow. Khi ứng dụng thật có nhiều luồng xử lý lặp lại và cần policy chung, lúc đó mới cân nhắc trừu tượng hóa điều phối.

## 14. Phân biệt lỗi đọc, lỗi dữ liệu và lỗi nghiệp vụ

Một lỗi phổ biến trong hệ thống tích hợp là đưa tất cả kết quả thất bại vào một giá trị rỗng:

```java
// Không nên:
// try { return loadAndParse(path); }
// catch (Exception e) { return List.of(); }
```

Điều này khiến “file không tồn tại”, “file không có giao dịch” và “dữ liệu bị lỗi” trông giống nhau. Một báo cáo bằng `0` có thể là **thành công giả**.

Bảng phân loại:

| Sự kiện | Lớp phát hiện | Phản ứng bài thực hành | Có nên coi là danh sách rỗng? |
| --- | --- | --- | --- |
| File không tồn tại | Adapter | `IOException` | Không |
| Không đọc được vì quyền | Adapter | `IOException` | Không |
| File quá lớn theo giới hạn minh họa | Adapter | `IOException` với thông điệp giới hạn | Không |
| Header thiếu hoặc sai | Decoder thuần | `RejectedSales` | Không |
| Sai ngày hoặc số lượng âm | Decoder thuần | `RowIssue` với số dòng | Không |
| Chỉ có header | Decoder thuần | `NO_DATA_ROWS` | Không theo chính sách của bài |
| Dòng đúng, tổng vượt `long` | Core thuần | `ArithmeticException` | Không |
| Dữ liệu hợp lệ và tính được | Core thuần | `SalesReport` | Có thể có tổng 0 nếu các dòng giá 0 |

Một hệ thống sản xuất có thể chọn **cho phép báo cáo rỗng** hoặc **cho phép nhập một phần dữ liệu**. Nếu đổi chính sách ấy, hãy thay hợp đồng và test tương ứng; không thay bằng cách bỏ qua mọi exception.

### 14.1. Hai kiểu lỗi có những lý do khác nhau

`RejectedSales` biểu diễn lỗi **do nội dung input đã đọc thành công**. Đây là kết quả dạng dữ liệu mà người dùng/đối tác có thể sửa.

`IOException` là lỗi **giao tiếp với nguồn**. Nó có thể yêu cầu retry, kiểm tra quyền, kiểm tra kết nối hoặc cảnh báo hệ thống.

`ArithmeticException` là lỗi **miền biểu diễn/thuật toán**. Một ứng dụng có thể chuyển nó thành trạng thái miền như `AMOUNT_OVERFLOW`, nhưng không nên bắt mọi exception rồi gắn nhãn “dòng CSV sai”.

Chính việc giữ nguyên nguyên nhân lỗi giúp điều phối retry và thông báo đáng tin hơn.

## 15. Không để lỗi hoặc trạng thái từ adapter rò vào core

Không nên biến một hàm tổng hợp thành:

```java
// Phác họa không khuyến nghị.
static SalesReport summarize(
        Path path,
        Clock clock,
        HttpClient http,
        DataSource database
) {
    // Đọc file + đọc thời gian + gọi HTTP/DB + tính toán.
}
```

Chữ ký như vậy khiến quy tắc tổng hợp phụ thuộc vào những tài nguyên không cần thiết.

Cách phù hợp:

```java
SalesReport report = SalesCore.summarize(validatedSales);
```

Trong đó `validatedSales` là các giá trị đã được adapter và decoder chuẩn bị. Lõi không cần biết **tệp ở ổ đĩa nào**, **API được gọi lúc nào** hoặc **transaction nào đang mở**.

### 15.1. Một hàm có thể thuần dù dùng Stream hay vòng lặp

Hai hiện thực:

```java
long totalByLoop(List<Sale> rows) { /* local loop */ }

long totalByStream(List<Sale> rows) {
    return rows.stream()
            .mapToLong(row -> Math.multiplyExact(
                    row.unitPriceVnd(), (long) row.quantity()
            ))
            .reduce(0L, Math::addExact);
}
```

có thể có cùng ngữ nghĩa giá trị. Điều quyết định là **callback không có tác dụng phụ**, nguồn ổn định và phép gộp đáp ứng hợp đồng.

Không nên đưa logging, ghi database hoặc chỉnh biến static vào `map` rồi kết luận pipeline vẫn thuần vì nó dùng Stream.

## 16. Thực hành mở rộng: đổi nguồn file thành HTTP

Giả sử sau này đối tác cung cấp cùng nội dung CSV qua một HTTP endpoint. Mô hình mới:

```mermaid
flowchart LR
    A["CsvFileLines"] --> C["RawLinesGateway"]
    B["HttpCsvLines"] --> C
    C --> D["CsvDecoder"]
    D --> E["SalesCore"]
    E --> F["SalesReport"]
```

Trong Java 17, có thể dùng `java.net.http.HttpClient` để xây adapter. Một đoạn phác họa:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

final class HttpCsvLines
        implements ExternalSalesReportDemo.RawLinesGateway {

    private final HttpClient client;
    private final URI uri;

    HttpCsvLines(HttpClient client, URI uri) {
        this.client = java.util.Objects.requireNonNull(client);
        this.uri = java.util.Objects.requireNonNull(uri);
    }

    @Override
    public List<String> readLines() throws IOException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8
                    )
            );

            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: " +
                        response.statusCode()
                );
            }

            return response.body().lines().toList();

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException(
                    "HTTP request interrupted",
                    interrupted
            );
        }
    }
}
```

**Đây chỉ là adapter minh họa, chưa đủ bảo vệ production.** `BodyHandlers.ofString` nhận toàn bộ body vào bộ nhớ trước khi `lines()` chạy. Một phiên bản thực tế cần giới hạn response bytes trong lúc nhận, xử lý status/redirect/authentication, backpressure, retry và deadline tổng. Không dùng `completeOnTimeout` hoặc một fallback rỗng để che lỗi mạng thành “không có giao dịch”.

Điều quan trọng: **`CsvDecoder.decode` và `SalesCore.summarize` không cần sửa một dòng nào** khi thay `CsvFileLines` bằng `HttpCsvLines`, miễn là adapter trả các dòng theo cùng hợp đồng.

### 16.1. Tách thời gian và xác thực khỏi phép tính

Nếu API yêu cầu token, thiết lập token ở adapter/HTTP boundary, không truyền token vào `SalesCore`. Nếu báo cáo cần chọn giao dịch theo khoảng ngày, truyền rõ khoảng ngày vào một hàm lọc thuần hoặc chính sách giá trị.

Đừng gọi `Instant.now()` trong lõi để tự quyết định ngày hiện tại. Application shell có thể đọc một `Clock` được inject rồi truyền `LocalDate` cần tính vào core.

## 17. Streaming dữ liệu lớn: đánh đổi giữa dễ test và bộ nhớ

Bản minh họa materialize toàn bộ tệp thành `List<String>` rồi `List<Sale>`. Điều đó có chi phí:

- Giữ các dòng chuỗi trong heap.
- Giữ thêm danh sách record được giải mã.
- Có thể cần cấp phát Map tổng hợp.
- Nếu file lớn, tăng GC pressure và có nguy cơ `OutOfMemoryError`.

Với dữ liệu lớn, có thể xử lý từng phần:

```text
Open input resource
   ↓
Read one line / bounded chunk
   ↓
Pure decode one row or chunk
   ↓
Update bounded accumulator
   ↓
Close resource in finally / try-with-resources
   ↓
Publish immutable final report
```

Điểm khó là vừa muốn **tích lũy toàn bộ lỗi**, vừa muốn **không giữ mọi dòng**. Có thể giới hạn số lỗi được lưu và báo “còn lỗi khác”, hoặc ghi lỗi vào một sink được quản lý riêng. Khi có I/O ghi lỗi, nó thuộc shell, **không còn là phần lõi thuần**.

### 17.1. Collector không tự giải quyết lifecycle

Một cách viết:

```java
try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    return lines
            .skip(1)
            .map(this::parse)
            .collect(myCollector);
}
```

vẫn cần định nghĩa:

- Parser trả giá trị hay lỗi?
- Lỗi một dòng có dừng pipeline hay tích lũy?
- Collector có sửa trạng thái dùng chung không?
- Stream có được đóng khi lỗi xảy ra không?
- Có thể gộp song song mà vẫn giữ số dòng nguồn và thứ tự lỗi không?

`myCollector` và `parse` ở đây là phác họa. Không phải mọi pipeline có `collect` đều tự nhiên thuần ở mức triển khai; thuần hay không phụ thuộc **ngữ nghĩa quan sát được, ownership và callback**.

### 17.2. Xử lý theo trang

Với database hoặc API phân trang, một chiến lược là:

1. Adapter đọc trang `N`.
2. Chuyển thành DTO giá trị.
3. Lõi thuần tính kết quả từng trang.
4. Gộp các kết quả bằng phép toán có **tính kết hợp phù hợp**.
5. Tiếp tục tới khi đủ dữ liệu.
6. Đóng/giải phóng từng tài nguyên đúng lúc.

Đối với tổng theo SKU, có thể gộp Map bằng cộng doanh thu theo khóa với `Math.addExact`. Nhưng nếu chính sách cần **trung vị**, **top-K** hoặc phụ thuộc thứ tự, không thể gộp kết quả từng trang bằng cách cộng đơn giản.

## 18. Lazy evaluation và tài nguyên ngoài hệ thống

Java Stream cho phép hoãn tính toán. Nhưng nguồn đọc từ file và các tài nguyên I/O khác có **vòng đời hữu hạn**.

Cách dễ gây lỗi:

```java
Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}
```

Nếu method trả Stream mà bên gọi quên đóng, file handle có thể bị giữ lâu. Nếu một service trả Stream gắn với database transaction nhưng bên gọi tiêu thụ sau khi transaction kết thúc, lỗi có thể xuất hiện muộn.

Cách an toàn cho nguồn nhỏ:

```java
List<String> loadLines(Path path) throws IOException {
    try (Stream<String> stream =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return stream.toList();
    }
}
```

Đây là một hàm adapter **không thuần** vì mở file, nhưng nó có **hợp đồng lifecycle dễ hiểu**: trước khi trả, nguồn đã được tiêu thụ và đóng. Bộ giải mã nhận list bình thường.

Đối với nguồn lớn, có thể thiết kế API nhận callback bên trong scope tài nguyên:

```java
void withLines(
        Path path,
        java.util.function.Consumer<Stream<String>> consumer
) throws IOException {
    try (Stream<String> stream =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        consumer.accept(stream);
    }
}
```

Cách này giữ ownership tại adapter, nhưng **không cho phép consumer giữ Stream rồi sử dụng sau khi callback trả về**. Cũng cần xác định policy exception, backpressure và thread. Một API callback như vậy có thể thêm độ phức tạp; chỉ dùng khi thật sự cần.

## 19. Bộ dữ liệu bất biến và giới hạn của List.copyOf

`List.copyOf` tạo một danh sách không cho sửa qua API List. Nhưng có hai điều cần lưu ý.

### 19.1. Bản sao container không nhất thiết là deep copy

`Sale` trong ví dụ gồm `LocalDate`, `String` và primitive, nên có thể coi là giá trị bất biến. Nếu `Sale` chứa:

```java
record Attachment(byte[] content) {}
```

thì mảng vẫn có thể bị sửa. Muốn thuần theo giá trị nội dung, cần defensive copy trong constructor và accessor, hoặc chọn một kiểu immutable phù hợp.

### 19.2. Không có snapshot nguyên tử của một nguồn bị sửa đồng thời

Nếu một thread khác sửa `ArrayList` khi `List.copyOf` đang sao chép, kết quả không được bảo đảm là một snapshot nhất quán. Sự thuần của phép tính từ một danh sách giá trị **không làm biến mất yêu cầu quản lý quyền sở hữu và đồng bộ** ở ranh giới nhận dữ liệu.

Do đó:

- Adapter cần đảm bảo snapshot đầu vào nhất quán.
- Core không nên nhận trực tiếp một collection mutable đang bị hệ thống khác sửa.
- Data records được thiết kế theo ngữ nghĩa giá trị sẽ làm hợp đồng đồng thời đơn giản hơn.

## 20. Tính xác định và khả năng tái hiện lỗi

Một lợi ích lớn của lõi thuần là có thể tái hiện một lỗi bằng **giá trị đầu vào**, không cần dựng lại trạng thái file server tại một thời điểm.

Ví dụ báo cáo sai:

```text
Input sales:
  Sale(2026-12-01, "BOOK", 2, 100000)
  Sale(2026-12-01, "PEN",  1,  40000)

Policy:
  sum by SKU, no discount

Expected total:
  240000
```

Ta có thể gọi `SalesCore.summarize` trực tiếp trong test với các record ấy. Nếu lỗi xảy ra ở CSV decoder, tái hiện bằng hai dòng văn bản. Nếu lỗi xảy ra do filesystem, test riêng gateway bằng file tạm hoặc nguồn giả lập lỗi.

### 20.1. Lỗi được khoanh vùng theo ranh giới

```mermaid
flowchart TD
    A["Báo cáo sai / không có báo cáo"] --> B{"Gateway đọc được dữ liệu?"}
    B -->|Không| C["Kiểm tra file/HTTP/DB, quyền, timeout"]
    B -->|Có| D{"Decoder chấp nhận?"}
    D -->|Không| E["Kiểm tra RowIssue và hợp đồng format"]
    D -->|Có| F{"Core tính theo invariant?"}
    F -->|Không| G["Tái hiện bằng List<Sale> và unit test"]
    F -->|Có| H["Kiểm tra hiển thị, mapping và snapshot nguồn"]
```

Một chương trình vừa đọc nguồn vừa tính tiền trong một callback dài sẽ khiến các đường lỗi bị trộn lẫn. Việc phân tầng giúp biết **bước nào cần breakpoint và loại dữ liệu nào cần giữ lại**.

### 20.2. Không log dữ liệu nhạy cảm tùy tiện

Để tái hiện, lưu **mã lỗi, số dòng, số lượng và dữ liệu mẫu đã ẩn danh** thay vì nguyên file chứa thông tin người dùng hoặc thông tin thương mại nhạy cảm. Các thông báo `RowIssue` trong demo cố ý không in toàn bộ dòng đầu vào.

## 21. Từ pure decoder đến hợp thành hàm

`CsvDecoder.decode` có hình dạng:

```text
List<String> → DecodeResult
```

`SalesCore.summarize` có hình dạng:

```text
List<Sale> → SalesReport
```

Chúng **không thể** nối trực tiếp bằng `andThen` của `Function` nếu bỏ qua trường hợp giải mã thất bại: kết quả của decoder không đơn thuần là `List<Sale>`.

Có thể diễn đạt phép hợp thành theo kiểu dữ liệu:

```text
decode(rawLines) =
    RejectedSales(issues)  → giữ nguyên lỗi
    DecodedSales(sales)    → summarize(sales)
```

Đây là trực giác của `flatMap`/`bind` trên một ngữ cảnh kiểu `Result/Either`: chỉ chạy bước tiếp khi có giá trị thành công, nếu lỗi thì giữ lỗi.

Nhưng **không cần xây ngay một Monad framework** cho ba bước của bài tập. Dùng `instanceof` để phân nhánh một kiểu sealed có thể rõ hơn. Nếu dự án có nhiều workflow cùng cách hợp thành lỗi, khi đó một abstraction `Result<T,E>` được chuẩn hóa có thể đáng giá.

### 21.1. Phân biệt hai loại “thành công”

- `DecodedSales`: **dữ liệu đã hợp lệ về biểu diễn và invariant**.
- `SalesReport`: **tổng hợp thành công về mặt số học**.

Một lô có giá trị từng dòng hợp lệ nhưng tổng vượt `long`. Không được suy ra decode thành công nghĩa là report chắc chắn tính được trong mọi miền.

## 22. Những lỗi thiết kế thường gặp

**“Đọc file chỉ là helper, cứ gọi trong mọi hàm cần dữ liệu.”** Điều này làm logic phụ thuộc nguồn ngoài, khó test và khó quản lý tài nguyên.

**“Adapter trả list rỗng khi lỗi I/O để code đỡ phải catch.”** Cách đó che lỗi nguồn thành dữ liệu hợp lệ rỗng.

**“Dùng `Files.lines(...).toList()` là tự động đóng file.”** Không. Phải quản lý Stream bằng try-with-resources hoặc hợp đồng đóng tương đương.

**“`Stream` luôn tiết kiệm RAM ngay cả khi kết thúc bằng `toList()`.”** Không. `toList()` materialize kết quả vào bộ nhớ.

**“Đọc CSV rồi dùng `split(",")` là parser CSV tổng quát.”** Không. Field quoted chứa dấu phẩy/xuống dòng, escape và BOM cần parser đúng chuẩn.

**“Đổi toàn bộ lỗi thành `Optional.empty()` là functional.”** Không. Nó có thể làm mất nguyên nhân và dẫn đến báo cáo thành công giả.

**“Một dòng sai cứ lọc bỏ, tổng các dòng còn lại vẫn tốt.”** Chỉ khi nghiệp vụ có chính sách cho phép partial import. Trong bài này, cả lô bị từ chối.

**“Record tự bất biến sâu.”** Không. Nếu record chứa List/map/mảng mutable, cần defensive copy phù hợp.

**“Dùng vòng lặp trong SalesCore khiến nó không thuần.”** Không. Mutation cục bộ đóng kín không tạo side effect quan sát từ ngoài.

**“`Math.multiplyExact` đủ bảo đảm báo cáo đúng.”** Nó chỉ phát hiện overflow. Vẫn phải kiểm tra SKU, số lượng, đơn vị tiền, nguồn giá và chính sách.

**“Chỉ test CSV có file thật mới kiểm tra được nghiệp vụ.”** Không. Core và decoder được test bằng dữ liệu trong bộ nhớ; file test dành cho adapter.

**“Có port thì không cần kiểm tra adapter.”** Không. Interface tạo ranh giới, không chứng minh kết nối thật đúng encoding, status, timeout hoặc resource lifecycle.

**“Thay File bằng HTTP nghĩa là phải sửa hàm tổng hợp.”** Không nếu cả hai adapter/decoder đưa vào cùng một kiểu `Sale`.

**“Lỗi HTTP timeout nghĩa là thao tác phía đối tác chắc chắn chưa chạy.”** Không. Nếu có side effect, timeout có thể để trạng thái ngoài chưa xác định; cần retry/idempotency phù hợp.

**“Mỗi kiểu dữ liệu đều phải là một abstraction generic.”** Không. Hợp đồng có tên rõ như `Sale`, `RowIssue`, `SalesReport` thường đủ.

**“Hàm thuần tự bảo đảm thread-safe cho mọi input.”** Chỉ khi nguồn và các dependency được quản lý theo ngữ nghĩa giá trị, không bị sửa đồng thời; phải xét cả ownership.

## 23. Checklist hoàn thành bài thực hành

Trước khi xem một pipeline tích hợp là hoàn chỉnh, hãy rà soát:

- [ ] Có **port/adapter** cho nguồn ngoài, không để domain trực tiếp mở tệp/kết nối.
- [ ] Có **chủ sở hữu tài nguyên** và cách đóng rõ ràng.
- [ ] Chọn charset, định dạng ngày và đơn vị tiền có hợp đồng.
- [ ] Có giới hạn kích thước đầu vào và chiến lược xử lý nguồn lớn.
- [ ] Decoder **không làm I/O** và kiểm tra dữ liệu sai.
- [ ] Lỗi nguồn **khác** lỗi dữ liệu và lỗi số học.
- [ ] Core chỉ nhận **kiểu giá trị** đã xác thực.
- [ ] Không có trạng thái mutable dùng chung trong phép tổng hợp.
- [ ] List/Map công bố có defensive copy, phần tử cũng bất biến theo hợp đồng.
- [ ] Không âm thầm nuốt lỗi hoặc bỏ dòng sai nếu chưa có chính sách.
- [ ] Unit test core và decoder không cần file hay network.
- [ ] Test adapter với file tạm và lỗi nguồn.
- [ ] Khi thay adapter, chữ ký và test của core **không cần sửa**.
- [ ] Người đọc phân biệt được **dòng dữ liệu** và **dòng hiệu ứng** trong ứng dụng.

## 24. Bài tập vận dụng

### Bài 1 — Vẽ lại ranh giới

Từ chương trình `ExternalSalesReportDemo`, vẽ sơ đồ ba vùng: adapter, decoder, core. Nêu mỗi vùng sở hữu dữ liệu/tài nguyên nào và những ngoại lệ hoặc kết quả lỗi nào có thể xuất hiện.

### Bài 2 — Thay File adapter bằng fake

Tạo một `RawLinesGateway` bằng lambda trả `List<String>` cố định. Dùng nó để chạy decoder và core, chứng minh test **không chạm filesystem**. Tạo một fake thứ hai ném `IOException` và giải thích vì sao không nên trả `List.of()` trong nhánh lỗi.

### Bài 3 — Giải thích lỗi CSV có nhiều dòng

Sửa CSV có hai dòng sai khác nhau. Kiểm tra `RejectedSales.issues()` có số dòng tương ứng. Vì sao `split(",", -1)` hữu ích khi một trường cuối rỗng? Tại sao cách tách này vẫn chưa đủ cho CSV có field quoted?

### Bài 4 — Phân biệt header-only và file rỗng

Tạo hai source: `List.of()` và `List.of("date,sku,quantity,unitPriceVnd")`. So sánh mã lỗi decoder. Nếu nghiệp vụ cho phép một báo cáo hợp lệ với zero sale, bạn cần đổi hợp đồng ở đâu và sửa test nào?

### Bài 5 — Kiểm thử defensive copy

Tạo `ArrayList<Sale>`, gọi `SalesCore.summarize` rồi sửa list gốc. Kết quả báo cáo đã trả có đổi không? Thử `report.amountBySku().put(...)` và giải thích ý nghĩa của `Collections.unmodifiableMap(new TreeMap<>(...))`.

### Bài 6 — Bắt overflow trong từng bước

Tạo hai tình huống:

1. Một dòng có `quantity × unitPriceVnd` vượt `Long.MAX_VALUE`.
2. Mỗi dòng riêng lẻ không tràn, nhưng **tổng nhiều dòng** vượt giới hạn.

Xác nhận cả hai ném `ArithmeticException`. Vì sao không được tự ý thay `Math.addExact` bằng `+` để “chạy qua” lỗi?

### Bài 7 — Metamorphic testing cho tổng theo SKU

Tạo một danh sách `Sale` hợp lệ và một bản hoán vị. Kiểm tra hai `SalesReport` bằng `assertEquals`. Phát biểu tiền đề của quan hệ và giải thích khi nào việc đổi thứ tự có thể trở nên quan trọng trong một nghiệp vụ khác.

### Bài 8 — Thêm lọc theo khoảng ngày

Viết hàm thuần:

```java
List<Sale> selectByDateRange(
        List<Sale> source,
        LocalDate fromInclusive,
        LocalDate toExclusive
);
```

Hãy kiểm tra `fromInclusive.isBefore(toExclusive)`, bảo vệ input bằng kiểu giá trị bất biến và trả một snapshot không cho sửa. Không đọc `LocalDate.now()` trong hàm. Viết test cho trường hợp đúng tại biên ngày.

### Bài 9 — Thêm nguồn HTTP

Viết adapter dùng `HttpClient` theo hợp đồng `RawLinesGateway`. Phân biệt HTTP non-200, timeout, lỗi parse, BOM/encoding và phản hồi body quá lớn. Nêu cách **giới hạn body trước khi giữ toàn bộ trong RAM** thay vì chỉ cắt list sau khi nhận body.

### Bài 10 — Kết hợp database

Thay nguồn file bằng repository đọc giao dịch từ database. Có nên trả JPA entity có lazy fields trực tiếp vào core không? Thiết kế DTO `Sale` bất biến tại ranh giới transaction, xác định lúc nào materialize và đóng tài nguyên.

### Bài 11 — Nhập một phần hay từ chối toàn bộ

Bài đang từ chối cả lô khi một dòng sai. Hãy đề xuất một kiểu kết quả mới nếu muốn cho phép partial import nhưng vẫn phải báo số dòng hợp lệ, số dòng sai và danh sách lỗi. Mô tả rủi ro nghiệp vụ khi silently dropping rows.

### Bài 12 — Thiết kế pipeline streaming

Cho file rất lớn không thể materialize toàn bộ. Đề xuất cách đọc theo chunk, decode từng chunk, gộp doanh thu theo SKU, giới hạn số lỗi và đóng file khi có exception. Nêu vì sao một collector song song không tự giải quyết line number, error ordering và resource ownership.

### Bài 13 — Tách chính sách giá khỏi dữ liệu

Đối tác gửi `unitPriceVnd` trong file. Nếu dùng dữ liệu để thu tiền, phải xác thực/đối soát giá thế nào? Nêu vị trí thích hợp để đọc catalog giá có thẩm quyền và cách đưa giá đã xác thực thành `Sale` hoặc `PricedSale` cho lõi thuần.

### Bài 14 — Truy vết lỗi production

Một báo cáo có doanh thu 0 trong khi file thực tế chứa nhiều dòng. Hãy thiết kế checklist điều tra: gateway có đọc được không, decoder có từ chối không, số dòng/chỉ số đầu vào thế nào, core có tính nhầm không, kết quả có bị mapping sai ở đầu ra không. Chỉ rõ dữ liệu nào được log mà không làm lộ thông tin nhạy cảm.

### Bài 15 — Đánh đổi khi tăng số tầng

Một developer đề xuất tạo `FileReaderProviderFactory<S, T, R>`, `GenericTransformerExecutor` và `UniversalResultAdapter` để thực hiện đúng ba bước của bài. Hãy đánh giá abstraction nào thực sự che biến thể, bảo vệ bất biến hoặc giảm trùng lặp; những tầng nào làm khó debugging mà không tăng giá trị.

### Câu hỏi tự kiểm tra

**Nếu `SalesCore.summarize` không tự đọc file, liệu toàn bộ ứng dụng có trở thành hàm thuần không?**

**Không.** Ứng dụng vẫn có tác dụng phụ tại `RawLinesGateway` và lúc in/lưu kết quả. Điều đạt được là **đã khoanh vùng hiệu ứng**: adapter đọc và đóng tài nguyên, decoder/core chuyển đổi dữ liệu bằng đầu vào tường minh, shell xử lý lỗi và đầu ra. Nhờ đó phần tính toán dễ suy luận, tái sử dụng và test độc lập.

## 25. Tổng kết

Bài thực hành cho thấy cách kết hợp **đọc dữ liệu ngoài hệ thống** với **lõi biến đổi thuần** mà không cần giả vờ rằng file, HTTP hay database là hàm thuần.

Ba nguyên tắc cần giữ:

1. **Đưa I/O vào lớp tích hợp có hợp đồng rõ.** Adapter sở hữu việc mở/đóng tài nguyên, giới hạn đầu vào và giữ nguyên lỗi đọc thay vì biến thành dữ liệu rỗng.
2. **Biến dữ liệu ngoài thành giá trị có kiểm tra.** Decoder nhận văn bản, trả danh sách `Sale` bất biến hoặc lỗi theo dòng; không bỏ qua lỗi hoặc mất thông tin nguyên nhân.
3. **Giữ phép tính độc lập nguồn.** `SalesCore.summarize` chỉ nhận giá trị và trả `SalesReport` bất biến; nó không biết tệp CSV, API, thread hay transaction là gì.

Đó là ranh giới thực dụng của functional programming: **không loại bỏ tác dụng phụ cần thiết, mà đặt chúng ở nơi có thể quản lý; không ép mọi bước thành lambda, mà giúp những phép biến đổi quan trọng trở nên xác định, hợp thành được và kiểm thử được**. Khi thay file bằng API hoặc database, phần tích hợp thay đổi — còn lõi nghiệp vụ vẫn có thể giữ nguyên.
