# Kiểm soát đầu vào lớn, độ sâu cấu trúc và chi phí tính toán

Một pipeline xử lý dữ liệu có thể vượt giới hạn tài nguyên dù dữ liệu đầu vào **đúng cú pháp**. File CSV dài hàng chục gigabyte, JSON lồng nhau quá sâu, một khóa join xuất hiện hàng triệu lần hoặc biểu thức chính quy tốn CPU có thể khiến hệ thống chậm, cạn bộ nhớ, nghẽn hàng đợi và không phục vụ được các yêu cầu khác. Trong nhiều trường hợp, kẻ tấn công không cần quyền ghi mã nguồn: chỉ cần điều khiển nội dung hoặc kích thước dữ liệu đi vào pipeline.

Trong chương **Bảo mật** của module **DATA_PROCESSING**, ta học cách giới hạn tài nguyên khi chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng **Java Collections, Stream API** và các công cụ xử lý batch, streaming hoặc phân tán. Mục tiêu là bảo vệ tính sẵn sàng của hệ thống, kiểm soát mức sử dụng CPU/RAM/I/O và vẫn xác định rõ kết quả nào được chấp nhận, từ chối hoặc cần xử lý lại.

## 1. Mô hình rủi ro: đầu vào nhỏ vẫn có thể gây công việc rất lớn

Không thể đánh giá độ an toàn chỉ bằng kích thước file đầu vào. Chi phí xử lý còn phụ thuộc vào **cấu trúc** và **thuật toán**.

| Loại đầu vào | Cách chi phí tăng bất thường | Hậu quả có thể xảy ra |
|---|---|---|
| File CSV/JSON cực lớn | Đọc toàn bộ bằng `readAllLines()`, `toList()` hoặc parse thành cây | Cạn heap, GC kéo dài, làm nghẽn worker |
| Một dòng hoặc một trường cực dài | Parser tạo một `String` hay buffer khổng lồ | Giữ bộ nhớ vượt ngân sách dù số dòng ít |
| JSON/XML lồng nhau quá sâu | Parser hoặc hàm xử lý đệ quy đi sâu theo từng node | `StackOverflowError` hoặc tốn CPU |
| JSON có quá nhiều node/key hoặc key trùng | Hash map, cây object và kiểm tra schema tăng theo số phần tử | Bộ nhớ lớn, logic ghi đè trường không mong muốn |
| Dữ liệu nén có tỉ lệ bung nén cao | Một payload nén nhỏ thành dữ liệu giải nén rất lớn | “Decompression bomb”, cạn RAM/đĩa |
| Join many-to-many | Một khóa xuất hiện `n` lần ở trái và `m` lần ở phải tạo `n × m` cặp | Bùng nổ số bản ghi trung gian và output |
| `groupBy` theo khóa không giới hạn | Mỗi sự kiện chứa một key khác nhau | State hoặc map tăng liên tục |
| Regex có đường xử lý xấu | Backtracking lặp lại với chuỗi do người dùng gửi | CPU bị chiếm lâu, nghẽn thread |
| Nhiều yêu cầu đồng thời | Mỗi yêu cầu “hợp lệ” tiêu thụ một phần heap/CPU | Quá tải toàn hệ thống, mất công bằng giữa tenant |

Đây là các hình thức **resource exhaustion**. Chúng có thể xuất hiện trong dữ liệu độc hại, dữ liệu lỗi hoặc nguồn hợp lệ tăng đột biến. Cơ chế bảo vệ phải hoạt động bất kể nguyên nhân.

### Các bất biến bảo mật cần giữ

1. **Không có bước xử lý nào được phép sử dụng tài nguyên vô hạn** theo quy mô dữ liệu không đáng tin cậy.
2. **Giới hạn được áp dụng trước khi cấp phát lớn hoặc nhân bản dữ liệu**, không chỉ kiểm tra sau khi đã dựng toàn bộ cấu trúc.
3. **Dữ liệu bị từ chối không được xác nhận là đã xử lý thành công**, trừ khi chính sách cho phép loại bỏ có kiểm soát và đã ghi nhận kết quả loại bỏ.
4. **Một yêu cầu hoặc một tenant không thể chiếm hết ngân sách chung**, kể cả khi từng sự kiện riêng lẻ vẫn dưới ngưỡng.
5. **Lỗi giới hạn phải có thể quan sát và kiểm thử**, không làm lộ toàn bộ payload, token hoặc thông tin cá nhân trong log.

## 2. Thiết lập ngân sách ở nhiều chiều

Một ngưỡng `maxRequestBytes` không đủ. Cần ngân sách riêng cho **dữ liệu đầu vào, cấu trúc đã parse, số bước tính toán, trạng thái đang giữ và lưu lượng đầu ra**.

| Giới hạn | Vị trí thực thi | Ví dụ giá trị để thảo luận |
|---|---|---|
| Số byte nhận | API gateway, consumer, reader | Tối đa 8 MiB mỗi thông điệp |
| Số byte sau giải nén | Stream giải nén trước parser | Tối đa 32 MiB mỗi thông điệp |
| Độ sâu cấu trúc | Cấu hình trực tiếp trên parser | Tối đa 32 mức object/array |
| Độ dài chuỗi, số chữ số, tên trường | Parser/schema validator | 8 Ki ký tự/trường; số chữ số có giới hạn |
| Số node/token/phần tử | Bộ đếm trong parser | Tối đa 100.000 token |
| Số dòng và độ dài mỗi dòng | CSV/NDJSON reader | Tối đa 100.000 dòng, 16 Ki ký tự/dòng |
| Số khóa nhóm/cửa sổ mở | State store/aggregator | Tối đa 20.000 khóa đồng thời |
| Số cặp join/output | Trước và trong bước join | Tối đa 1 triệu bản ghi đầu ra mỗi batch |
| Tổng thời gian/đơn vị công việc | Scheduler/worker | Deadline 10 giây và ngân sách phép toán |
| Số tác vụ song song/buffer | Bounded queue, thread pool, quota tenant | Tối đa 4 tác vụ/tenant, queue hữu hạn |

**Các con số chỉ là ví dụ thiết kế, không phải cấu hình mặc định phù hợp cho mọi hệ thống.** Cần chọn theo SLA, kích thước dữ liệu thực, cấu hình JVM, yêu cầu nghiệp vụ và thử nghiệm tải. Đặt mức quá thấp có thể loại bỏ dữ liệu hợp lệ; quá cao có thể làm giới hạn mất tác dụng.

Nên ghi mỗi giới hạn bằng một **đơn vị rõ ràng**: byte trước hay sau giải nén, ký tự Java UTF-16 hay ký tự Unicode, số token JSON hay số object, số output mỗi message hay mỗi batch. Mơ hồ về đơn vị có thể khiến hai thành phần tưởng đang thực thi cùng một chính sách nhưng thực tế khác nhau.

### Sơ đồ kiểm soát theo tầng

```mermaid
flowchart TD
    A[Nguồn dữ liệu không đáng tin cậy] --> B{Kích thước, tốc độ, quota}
    B -->|Vượt ngưỡng| R[Từ chối hoặc cách ly có kiểm soát]
    B -->|Hợp lệ| C[Giải nén với giới hạn byte và entry]
    C --> D[Parser có max depth, string, token]
    D --> E[Validate schema và số lượng record]
    E --> F[Filter / map / join với ngân sách công việc]
    F --> G[Group/window state có giới hạn]
    G --> H[Sink: output quota và backpressure]
    H --> I[Commit kết quả và xác nhận tiến độ]
    C -->|Vượt ngưỡng| R
    D -->|Vượt ngưỡng| R
    E -->|Vượt ngưỡng| R
    F -->|Vượt ngưỡng| R
    G -->|Vượt ngưỡng| R
```

Giới hạn không chỉ kiểm tra lúc nhận dữ liệu. Sau bước `flatMap` hoặc `join`, số bản ghi có thể lớn gấp nhiều lần đầu vào; sau bước `groupBy`, số nhóm có thể bằng số sự kiện; khi ghi kết quả, bộ đệm cũng có thể tăng nếu sink chậm.

## 3. Giới hạn byte và số dòng **trước khi** materialize

Trong xử lý batch, các cách sau rất dễ gây cấp phát không kiểm soát khi file do bên ngoài cung cấp:

```java
// Không phù hợp cho file đầu vào không tin cậy, kích thước không giới hạn:
List<String> lines = Files.readAllLines(path);
List<Row> rows = lines.stream().map(this::parse).toList();
```

Ngay cả `BufferedReader.readLine()` cũng có thể tạo chuỗi rất lớn nếu một dòng không có ký tự xuống dòng. Chuyển sang đọc tuần tự nhưng không khống chế **độ dài mỗi dòng** vẫn chưa an toàn.

Ví dụ Java 17 dưới đây chỉ cấp phát tối đa một dòng có giới hạn, đặt ngưỡng cho số byte đã đọc và số dòng. Stream được đóng sau khi kết thúc, nguồn đầu vào được xử lý theo từng dòng.

```java
import java.io.BufferedReader;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.function.Consumer;

final class SafeLineReader {
    private SafeLineReader() {}

    static final class InputLimitExceeded extends IOException {
        InputLimitExceeded(String message) { super(message); }
    }

    // Dùng trực tiếp với reader; tránh dùng skip/mark/reset qua lớp bọc này.
    static final class BoundedBytes extends FilterInputStream {
        private final long limit;
        private long consumed;

        BoundedBytes(InputStream source, long limit) {
            super(Objects.requireNonNull(source));
            if (limit < 1) throw new IllegalArgumentException("limit");
            this.limit = limit;
        }

        private void add(long n) throws IOException {
            if (n > limit - consumed) {
                throw new InputLimitExceeded("Input byte limit exceeded");
            }
            consumed += n;
        }

        @Override public int read() throws IOException {
            int value = in.read();
            if (value >= 0) add(1);
            return value;
        }

        @Override public int read(byte[] buf, int off, int len)
                throws IOException {
            int count = in.read(buf, off, len);
            if (count > 0) add(count);
            return count;
        }

        @Override public long skip(long n) throws IOException {
            long skipped = in.skip(n);
            add(skipped);
            return skipped;
        }

        @Override public boolean markSupported() { return false; }
        @Override public synchronized void mark(int readlimit) { }
        @Override public synchronized void reset() throws IOException {
            throw new IOException("reset unsupported");
        }
    }

    static void readLines(
            InputStream source,
            long maxBytes,
            int maxLineChars,
            long maxRows,
            Consumer<String> rowHandler) throws IOException {
        Objects.requireNonNull(rowHandler);
        if (maxLineChars < 1 || maxRows < 1) {
            throw new IllegalArgumentException("Invalid limits");
        }

        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        // Đóng reader cũng đóng InputStream được truyền vào.
        try (var reader = new BufferedReader(new InputStreamReader(
                new BoundedBytes(source, maxBytes), decoder))) {
            StringBuilder line = new StringBuilder(
                    Math.min(maxLineChars, 256));
            long rows = 0;
            boolean previousCR = false;
            int ch;

            while ((ch = reader.read()) != -1) {
                if (previousCR) {
                    previousCR = false;
                    if (ch == '\n') continue; // CRLF là một dấu xuống dòng.
                }
                if (ch == '\n' || ch == '\r') {
                    if (++rows > maxRows) {
                        throw new InputLimitExceeded("Too many rows");
                    }
                    rowHandler.accept(line.toString());
                    line.setLength(0);
                    previousCR = ch == '\r';
                    continue;
                }
                if (line.length() >= maxLineChars) {
                    throw new InputLimitExceeded("Line too long");
                }
                line.append((char) ch);
            }

            if (line.length() > 0) {
                if (++rows > maxRows) {
                    throw new InputLimitExceeded("Too many rows");
                }
                rowHandler.accept(line.toString());
            }
        }
    }
}
```

Ví dụ:

```java
try (InputStream source = Files.newInputStream(path)) {
    SafeLineReader.readLines(
            source,
            8L * 1024 * 1024,    // 8 MiB byte đọc từ nguồn.
            16 * 1024,           // 16 Ki UTF-16 code unit mỗi dòng.
            100_000,             // 100.000 dòng.
            line -> processOneLine(line));
}
```

Thêm các import `java.nio.file.Files` và `java.io.InputStream` trong lớp sử dụng. `rowHandler` phải **xử lý theo luồng**, không tích lũy mọi dòng vào một list mới. Nếu callback tự ném exception, hãy thống nhất chính sách rollback, ghi lỗi và checkpoint; đoạn mã chỉ minh họa **chặn đầu vào**, không tự bảo đảm tính nguyên tử khi ghi kết quả.

Điểm cần hiểu:

- Bộ giới hạn byte áp dụng cho dữ liệu đi qua lớp `BoundedBytes`. Parser có buffering có thể đọc trước một ít dữ liệu; nếu kích thước nguồn vượt ngưỡng, toàn bộ thông điệp bị từ chối theo chính sách.
- `maxLineChars` đo số **UTF-16 code unit** của chuỗi Java, không phải byte UTF-8 và không nhất thiết bằng số ký tự hiển thị. Vì vậy cần **cả hai** giới hạn byte và độ dài trường/dòng.
- Nếu đọc từ stream nén, phải đặt bộ đếm ở **cả trước và sau khi giải nén**. Một ngưỡng 8 MiB đối với file nén không bảo vệ được bộ nhớ trước dữ liệu giải nén hàng gigabyte.
- Khi giới hạn một thông điệp bị vượt, không được xác nhận tiến độ như thể đã xử lý thành công nếu nghiệp vụ yêu cầu giữ hoặc xử lý lại nó.

## 4. Chặn độ sâu và số lượng node ngay trong parser

JSON, XML, YAML và các cấu trúc dạng cây có thể gây vấn đề ngay cả khi kích thước file chưa lớn. Ví dụ, một mảng lồng nhau hàng nghìn mức có thể khiến trình duyệt đệ quy hoặc serializer gặp `StackOverflowError`.

```json
{"level1": {"level2": {"level3": {"value": 42}}}}
```

Mức sâu trong ví dụ là hữu hạn và nhỏ, nhưng kiểu lồng nhau có thể lặp không giới hạn. Một đối tượng JSON có **hàng triệu trường ở một mức** lại ít sâu nhưng rất rộng; do đó phải kiểm soát **cả depth và token/node count**.

### Vì sao kiểm tra sau khi parse là quá muộn?

```java
// Không đủ bảo vệ với input không đáng tin cậy:
Object document = mapper.readValue(input, Object.class);
validateDepth(document); // Toàn bộ cây đã được tạo trước khi validate.
```

Parser có thể đã cấp phát lượng bộ nhớ rất lớn hoặc đệ quy quá sâu trước khi `validateDepth` chạy. Cần dùng **giới hạn ở tầng parser**, bao gồm độ sâu object/array, độ dài chuỗi/tên trường, độ dài số, tổng token và kích thước đầu vào. Nếu thư viện hỗ trợ cấu hình hạn mức, cấu hình **trước khi parse**; nếu không, cân nhắc parser streaming hoặc thay thư viện phù hợp.

Pseudocode với parser sự kiện:

```text
parse(input, limits):
    parser = createParserWithNativeLimits(
        maxDepth,
        maxStringLength,
        maxNameLength,
        maxNumberLength
    )
    depth = 0
    tokens = 0
    while (token = parser.nextToken()) != EOF:
        tokens += 1
        if tokens > maxTokens: REJECT("TOO_MANY_TOKENS")

        if token is START_OBJECT or START_ARRAY:
            depth += 1
            if depth > maxDepth: REJECT("TOO_DEEP")

        if token is END_OBJECT or END_ARRAY:
            depth -= 1

        validateAllowedTypeAndField(token)

    if depth != 0: REJECT("INVALID_STRUCTURE")
```

Việc tự kiểm tra `token.text().length()` **sau khi parser đã tạo String rất lớn** chưa chắc bảo vệ được memory. Ngưỡng độ dài chuỗi/number/name phải thực thi càng sớm càng tốt trong parser. Cần kiểm tra phiên bản thư viện thực tế vì tên API cấu hình giới hạn khác nhau theo parser.

Với XML, ngoài depth và số phần tử, cần cấu hình parser an toàn để **chặn external entity** và các hình thức mở rộng thực thể không cần thiết, tránh đọc tài nguyên nội bộ hoặc khuếch đại nội dung. Với YAML có alias/anchor, cần giới hạn khả năng mở rộng tham chiếu và cấu trúc khi thư viện hỗ trợ; xử lý theo cây vẫn phải xét chiều rộng và số phần tử.

### Kiểm soát số phần tử và tính hợp lệ

Một schema an toàn thường quy định:

- Danh sách có tối đa bao nhiêu phần tử; object có tối đa bao nhiêu field.
- Field nào được phép xuất hiện; cách xử lý field lạ và tên field trùng.
- String dài tối đa bao nhiêu; ký tự điều khiển hoặc escape nào được phép.
- Giá trị số có khoảng hợp lệ ra sao; số chữ số/thang mũ tối đa bao nhiêu.
- Số mối quan hệ hoặc tham chiếu chéo tối đa; có phát hiện vòng lặp không.

Với cấu trúc đã parse là đồ thị có tham chiếu, một hàm đệ quy thiếu phát hiện cycle có thể lặp vô hạn. Trong môi trường cần duyệt sâu, ưu tiên thuật toán lặp với stack có giới hạn và theo dõi node đã thăm khi phù hợp; tuy nhiên vẫn cần giới hạn ngay ở bước parse đầu tiên.

## 5. Ngăn khuếch đại do join, flatMap và groupBy

Giới hạn file không đảm bảo giới hạn **số phép toán**. Xét hai tập dữ liệu, cùng một `productId` xuất hiện 20.000 lần ở trái và 30.000 lần ở phải. Join many-to-many sinh:

\[
20\,000 \times 30\,000 = 600\,000\,000 \text{ cặp}
\]

Một thiết kế `flatMap` sinh hàng triệu bản sao mỗi bản ghi cũng có nguy cơ tương tự. Dù nguồn chỉ có vài chục nghìn dòng, việc tạo toàn bộ `List<JoinedRow>` có thể vượt heap hoặc ổ đĩa.

### Ước lượng và chặn số bản ghi join

Nếu đã có thống kê tần suất khóa ở hai phía, số cặp join dự kiến là:

\[
\text{joinPairs}=\sum_{k} \text{leftCount}(k)\times\text{rightCount}(k)
\]

Ví dụ Java 17 bảo vệ phép nhân và tổng khỏi overflow mà không dựng output:

```java
import java.util.Map;

final class JoinBudget {
    private JoinBudget() {}

    static long estimatedPairs(
            Map<String, Long> leftCounts,
            Map<String, Long> rightCounts,
            long maxPairs) {
        if (maxPairs < 0) throw new IllegalArgumentException("maxPairs");

        long total = 0;
        for (var entry : leftCounts.entrySet()) {
            long left = entry.getValue();
            long right = rightCounts.getOrDefault(entry.getKey(), 0L);
            if (left < 0 || right < 0) {
                throw new IllegalArgumentException("Negative count");
            }

            // Kiểm tra trước phép nhân để tránh overflow và vượt budget.
            if (right > 0 && left > (maxPairs - total) / right) {
                throw new IllegalStateException("Join output too large");
            }
            total += left * right;
        }
        return total;
    }
}
```

Code trên giả định các map tần suất đã có và các giá trị đếm đáng tin cậy. **Bản thân bước tạo map cũng cần giới hạn số khóa**, số lượng bản ghi và bộ nhớ; không nên xây dựng hai map không giới hạn chỉ để ước lượng. Nếu không thể ước lượng trước, kiểm tra bộ đếm output **trong vòng lặp trước khi emit**, kèm ngân sách tổng và ngân sách theo key.

Đối với `groupBy`, cần giới hạn cardinality của key và thời gian sống của state. Trong streaming, bộ đếm theo từng `(key, window)` chỉ giữ được bộ nhớ hữu hạn khi số key, số cửa sổ mở và thời gian giữ dữ liệu đến muộn đều có ràng buộc. Nếu không thể chấp nhận giới hạn cứng, chuyển state sang storage có quản lý dung lượng, spill-to-disk hoặc partition hợp lý, cùng quota và backpressure.

### Giữ đúng semantics khi giới hạn

Đừng tự động cắt output ở bản ghi thứ một triệu rồi công bố như thể join đã hoàn tất. Việc cắt đó có thể làm sai tổng doanh thu, số lượng đơn hàng và tính đúng của báo cáo. Chọn rõ chính sách:

1. **Từ chối toàn bộ đơn vị công việc** trước khi commit, ghi mã lỗi có kiểm soát.
2. **Chia nhỏ thành các phần có thể tiếp tục** với điểm khôi phục và kết quả cuối có thể đối soát.
3. **Thay thuật toán hoặc kiến trúc** (partition, pre-aggregate, bounded state, database join) nếu dữ liệu lớn là nghiệp vụ bình thường.
4. **Xấp xỉ có chủ đích** chỉ khi hợp đồng sản phẩm cho phép và sai số được công bố rõ.

Không coi phép tính không đầy đủ là kết quả thành công nếu hợp đồng yêu cầu tính chính xác.

## 6. Kiểm soát thời gian CPU và độ phức tạp thuật toán

Một số thuật toán có chi phí gần `O(n)` hoặc `O(n log n)`, số khác có thể lên tới `O(n²)` hoặc tệ hơn tùy cấu trúc đầu vào. Ví dụ, so sánh mỗi dòng với mọi dòng trong cùng batch có thể tăng từ một triệu lên hàng trăm triệu lần khi kích thước đầu vào tăng.

**Ví dụ cần rà soát:**

- Join bằng hai vòng lặp lồng nhau trong khi có thể dùng index hoặc sort-merge.
- Sắp xếp lại toàn bộ collection sau mỗi bản ghi đến.
- Chuẩn hóa chuỗi bằng nhiều lần `replaceAll` với mẫu regex có backtracking khó kiểm soát.
- Đệ quy phân tích cây hoặc join đồ thị mà không giới hạn độ sâu hoặc số node.
- Gọi API bên ngoài cho từng bản ghi với retry không giới hạn hoặc timeout quá dài.

### Deadline và ngân sách công việc

Chỉ đặt một timeout ở tầng HTTP chưa đủ: request có thể hết hạn ở gateway nhưng worker vẫn tiếp tục chạy và đốt CPU. Cần kết hợp:

- **Deadline end-to-end:** thời gian tối đa từ lúc nhận đến lúc hoàn tất.
- **Ngân sách bước:** tối đa bao nhiêu phần tử, phép so sánh, kết quả phát ra hoặc lần retry.
- **Kiểm tra hủy hợp tác:** xử lý theo chunk và kiểm tra `Thread.currentThread().isInterrupted()` hoặc tín hiệu hủy phù hợp ở ranh giới có thể dừng an toàn.
- **Giới hạn đồng thời:** thread pool/queue hữu hạn và quota per-tenant; giảm tải từ nguồn khi tài nguyên bão hòa.

Ví dụ lớp budget nhỏ dùng cho vòng lặp do ứng dụng kiểm soát:

```java
import java.time.Duration;

final class WorkBudget {
    private final long started = System.nanoTime();
    private final long timeoutNanos;
    private long remainingSteps;

    WorkBudget(long maxSteps, Duration timeout) {
        if (maxSteps < 1 || timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("Invalid budget");
        }
        timeoutNanos = timeout.toNanos();
        remainingSteps = maxSteps;
    }

    void consume(long steps) {
        if (steps <= 0 || steps > remainingSteps) {
            throw new IllegalStateException("Work budget exceeded");
        }
        remainingSteps -= steps;
        if (System.nanoTime() - started >= timeoutNanos) {
            throw new IllegalStateException("Processing deadline exceeded");
        }
        if (Thread.currentThread().isInterrupted()) {
            throw new IllegalStateException("Processing interrupted");
        }
    }
}
```

Sử dụng:

```java
WorkBudget budget = new WorkBudget(1_000_000, Duration.ofSeconds(10));
for (Row row : inputRows) {
    budget.consume(1);
    validateAndTransform(row);
}
```

**Giới hạn của ví dụ:** một lời gọi `validateAndTransform` có thể tự thực hiện công việc rất đắt hoặc bị kẹt. Phải áp dụng budget ở **đúng các phép toán tốn kém**, đặt timeout I/O cho dịch vụ phụ thuộc và không dùng callback có thời gian chạy không giới hạn. `CompletableFuture.orTimeout` hoặc timeout ở caller có thể hoàn tất future với lỗi nhưng không nhất thiết dừng phép tính nền; không nên coi đó là bảo vệ CPU đầy đủ.

Đối với regex, hãy giới hạn input và độ dài mẫu, tránh mẫu có lượng backtracking bùng nổ, dùng bộ parser/biểu thức có đặc tính thời gian phù hợp khi cần. Cố ngắt một thread Java đang chạy regex bằng timeout ngoại vi không bảo đảm dừng phép tính. Với các phép toán không thể hủy tin cậy, cân nhắc chạy trong môi trường cô lập có quota và khả năng kết thúc tiến trình.

## 7. Dữ liệu nén và định dạng có khả năng khuếch đại

Một file nén nhỏ có thể bung thành lượng dữ liệu lớn, hoặc chứa rất nhiều entry/file. Do đó cần kiểm soát đồng thời:

| Giới hạn | Đối tượng bảo vệ |
|---|---|
| Tổng byte nén | Băng thông và mức tải đầu vào |
| Tổng byte giải nén | RAM, đĩa và parser downstream |
| Byte tối đa của một entry | Tránh một file bất thường chiếm hết ngân sách |
| Số entry và độ sâu thư mục | Tránh tạo quá nhiều file hoặc path |
| Tỉ lệ giải nén tối đa (phụ trợ) | Phát hiện trường hợp khuếch đại bất thường |
| Deadline giải nén | Giới hạn CPU và thời gian giữ worker |

Tỉ lệ nén là tín hiệu hữu ích nhưng không thay thế **ngưỡng tuyệt đối cho byte giải nén**. Một số file hợp lệ nén rất tốt; một file không có tỉ lệ đáng ngờ vẫn có thể cực lớn. Với archive có đường dẫn file, phải kiểm soát đường dẫn đích sau khi chuẩn hóa để chặn ghi ra ngoài thư mục cho phép; không tự giải nén entry bất kỳ vào filesystem khi chưa kiểm tra.

Đặt quota **trong khi đọc dữ liệu giải nén**, trước khi đưa nó cho parser tạo object. Nếu stream bị từ chối giữa chừng, xóa tài nguyên tạm có kiểm soát và không để lại một phần kết quả được công bố như thể đầy đủ.

## 8. Batch, streaming và xử lý phân tán cần chính sách riêng

### Batch: giới hạn theo file, job và tenant

Với batch đọc CSV, không chỉ tính kích thước từng file. Một job có thể nhận hàng nghìn file nhỏ và vẫn vượt tổng ngân sách. Đặt ngưỡng cho:

- Số file, tổng byte, tổng dòng và thời lượng của **toàn job**.
- Bộ nhớ tối đa dành cho tập trung gian, index join và aggregate.
- Số job chạy đồng thời trên mỗi tenant và trên toàn worker pool.
- Số lần retry, dung lượng output tạm và số lần ghi tới sink.

Nếu file quá lớn là tình huống hợp lệ, chia thành các chunk độc lập với thông tin định danh và checkpoint bền vững. Không nên đọc toàn bộ file rồi chia nhỏ sau khi đã cấp phát hết RAM.

### Streaming: giới hạn theo thông điệp, cửa sổ và thời gian

Với dòng sự kiện không kết thúc, luôn phân biệt:

- **Per-message budget:** byte, depth, token, field length, chi phí xử lý từng event.
- **Per-window budget:** số khóa, số sự kiện, tổng state và độ dài cửa sổ.
- **Per-consumer budget:** số thông điệp in-flight, buffer, tốc độ đọc, số tác vụ song song.
- **Global budget:** tài nguyên toàn cụm và công bằng giữa các tenant.

Sự kiện đến muộn phải tuân thủ chính sách watermark và retention. TTL của state phải thống nhất với thời gian cho phép nhận late events; xóa state sớm chỉ để giảm RAM có thể làm sai kết quả.

Khi quá tải, dùng **backpressure** hoặc từ chối có kiểm soát. Không nên tiếp tục nhận rồi xếp vào queue vô hạn. Cần xác định rõ khi nào consumer được phép commit offset: lỗi transient như sink chậm thường yêu cầu retry; dữ liệu vi phạm chính sách vĩnh viễn có thể đưa vào dead-letter/quarantine sau khi ghi bền vững quyết định xử lý. Nếu việc ghi DLQ thất bại, không tự xác nhận offset dẫn tới mất thông tin.

### Distributed: chi phí cộng dồn và skew

Một partition bị dồn quá nhiều bản ghi cùng key có thể chậm hoặc OOM dù tổng kích thước toàn cụm dưới ngưỡng. Cần quan sát **skew** theo partition, giới hạn join fan-out, số bản ghi sau `flatMap` và dung lượng shuffle/network.

Partial aggregation trước khi shuffle thường làm giảm dữ liệu truyền nếu phép toán kết hợp được và không thay đổi semantics. Broadcast dữ liệu dimension nhỏ có thể có ích nhưng nhân bản lên nhiều worker khiến chi phí RAM tăng theo số worker. Vì vậy ngân sách **per-worker** và ngân sách **toàn cụm** phải cùng được kiểm soát.

## 9. Phản ứng khi vượt ngưỡng: fail an toàn và dễ vận hành

Một sự kiện quá lớn hoặc một cấu trúc bất thường cần kết quả xử lý xác định, tránh lặp retry vô hạn hoặc làm sai báo cáo.

| Tình huống | Hành vi khuyến nghị | Điều cần tránh |
|---|---|---|
| HTTP request vượt byte cap | Từ chối sớm với mã phù hợp (thường `413`) | Đọc hết payload rồi mới kiểm tra |
| JSON quá sâu hoặc field quá dài | Trả lỗi validation có mã cố định | Gửi lại toàn bộ payload trong thông báo lỗi |
| Join vượt output budget | Hủy/gắn lỗi cho đơn vị công việc; rollback nếu cần | Công bố báo cáo bị cắt mà không nói rõ |
| Stream gặp message không xử lý được | Quarantine/DLQ theo chính sách, ghi bền vững rồi mới tiến checkpoint | Retry vô hạn một poison message |
| Sink bị chậm hoặc đầy | Giảm tốc, retry có giới hạn và circuit breaker phù hợp | Queue tăng không giới hạn |
| Tenant vượt quota liên tục | Điều tiết/từ chối theo quota và ưu tiên công bằng | Để một tenant chiếm toàn bộ worker |

Cần phân biệt **lỗi vĩnh viễn của dữ liệu** (quá lớn, sai schema) và **lỗi tạm thời** (hết tài nguyên do tải nền, mạng/sink chậm). Lỗi vĩnh viễn không nên được retry vô tận với cùng payload; lỗi tạm thời cần retry có backoff và ngân sách, không phát lại bão tải. Không gộp tất cả thành một `RuntimeException` không phân loại.

**Quan sát tối thiểu:** ghi `pipeline`, `stage`, mã lỗi (chẳng hạn `INPUT_TOO_LARGE`, `MAX_DEPTH_EXCEEDED`, `JOIN_FANOUT_EXCEEDED`), loại giới hạn, ngưỡng, giá trị đo được nếu không nhạy cảm, thời điểm và ID lần chạy. Không ghi toàn bộ chuỗi hoặc object bị từ chối. Cần giới hạn kích thước chính log, cardinality của nhãn metric và thời gian lưu dữ liệu lỗi.

## 10. Kiểm thử giới hạn và kiểm chứng kết quả

Kiểm thử input limits hiệu quả phải có **boundary tests**, **adversarial tests** và **resource/load tests**. Không chỉ kiểm thử với dữ liệu hợp lệ nhỏ.

| Ca kiểm thử | Dữ liệu thử | Kỳ vọng |
|---|---|---|
| Ngay dưới/trên ngưỡng byte | `maxBytes - 1`, `maxBytes`, `maxBytes + 1` | Hai trường hợp đầu được xử lý nếu hợp lệ; trường hợp cuối bị từ chối |
| Một dòng không xuống dòng | Chuỗi dài hơn `maxLineChars` | Dừng đọc, không tạo String vô hạn |
| UTF-8 nhiều byte | Chuỗi chứa ký tự tiếng Việt, emoji | Byte cap và char cap áp dụng đúng đơn vị |
| JSON cực sâu | Mảng lồng `maxDepth + 1` mức | Parser từ chối trước khi tạo cây lớn |
| JSON rất rộng | Rất nhiều phần tử/field ở độ sâu nhỏ | Token/field count chặn đúng |
| Tập nén bất thường | Kích thước giải nén vượt cap | Dừng đọc và giải phóng dữ liệu tạm |
| Join nhiều bản ghi cùng khóa | `leftCount × rightCount > maxPairs` | Không dựng hoặc công bố output quá ngưỡng |
| Cardinality groupBy lớn | Mỗi sự kiện có key riêng | State được chặn/spill theo chính sách |
| Regex/điều kiện tính toán đắt | Đầu vào hợp lệ nhưng thời gian xử lý tăng mạnh | Work budget/deadline được áp dụng |
| Đồng thời nhiều tenant | Một tenant gửi nhiều job liên tiếp | Quota đảm bảo các tenant khác vẫn được phục vụ |
| Sink chậm, queue đầy | Writer bị trì hoãn/không phản hồi | Backpressure hoặc lỗi có kiểm soát, không OOM |
| Retry sau lỗi giữa chừng | Một phần kết quả đã ghi rồi worker dừng | Không mất dữ liệu hoặc công bố kết quả bị cắt như hoàn chỉnh |

### Ví dụ JUnit 5 kiểm thử giới hạn Java

Kiểm thử nhỏ dưới đây sử dụng lớp `SafeLineReader` và `JoinBudget` phía trên. Nó chứng minh hành vi từ chối sát ngưỡng và không tạo output join khổng lồ.

```java
import org.junit.jupiter.api.Test;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class ResourceLimitsTest {
    @Test
    void acceptsAtLimitAndRejectsOneByteOver() throws Exception {
        byte[] input = "abc\n".getBytes(StandardCharsets.UTF_8);
        var accepted = new ArrayList<String>();
        SafeLineReader.readLines(
                new ByteArrayInputStream(input),
                4, 3, 1, accepted::add);
        assertEquals(java.util.List.of("abc"), accepted);

        assertThrows(SafeLineReader.InputLimitExceeded.class,
                () -> SafeLineReader.readLines(
                        new ByteArrayInputStream(input),
                        3, 3, 1, line -> {}));
    }

    @Test
    void rejectsTooLongLineBeforeBuildingIt() {
        byte[] input = "abcdef\n".getBytes(StandardCharsets.UTF_8);
        assertThrows(SafeLineReader.InputLimitExceeded.class,
                () -> SafeLineReader.readLines(
                        new ByteArrayInputStream(input),
                        100, 5, 10, line -> {}));
    }

    @Test
    void catchesJoinFanoutWithoutOverflow() {
        assertThrows(IllegalStateException.class,
                () -> JoinBudget.estimatedPairs(
                        Map.of("x", 20_000L),
                        Map.of("x", 30_000L),
                        1_000_000L));

        assertEquals(6, JoinBudget.estimatedPairs(
                Map.of("x", 2L, "y", 1L),
                Map.of("x", 3L),
                100L));
    }
}
```

Đây là **ví dụ mã kiểm thử để áp dụng**, chưa phải kết quả từ một lần chạy bộ kiểm thử thực tế. Với pipeline production, cần thêm integration test khởi động worker mới, đo bộ nhớ đỉnh và thời gian chạy trên tập đầu vào sát ngưỡng, kiểm tra file tạm/queue được dọn, checkpoint đúng và sink chỉ chứa kết quả hoàn chỉnh.

Để có tín hiệu hiệu năng đáng tin cậy, thử nhiều kích thước và tỷ lệ dữ liệu khác nhau, đo `allocation`, peak heap/RSS, p95/p99 latency, throughput, GC pause và số message bị từ chối theo lý do. Một ngưỡng đúng về mặt logic vẫn có thể đặt quá cao, khiến hệ thống hết tài nguyên **trước khi chạm ngưỡng** dưới tải đồng thời.

## 11. Tình huống thực tế: CSV → normalize → join → groupBy

Giả sử API nhập CSV để tính doanh thu theo danh mục sản phẩm. Người gửi có thể kiểm soát số dòng, độ dài trường, giá trị `productId` và số lượng bản ghi trùng.

Thiết kế an toàn theo từng bước:

1. **Tiếp nhận:** giới hạn byte của upload, số job đồng thời và quota tenant; từ chối sớm khi vượt ngưỡng.
2. **Đọc:** xử lý từng dòng CSV/NDJSON, giới hạn tổng dòng và độ dài dòng/trường; parser CSV thực tế phải xử lý đúng quoted field có xuống dòng, không dùng ví dụ line reader như parser CSV hoàn chỉnh.
3. **Chuẩn hóa:** kiểm tra độ dài `productId`, số lượng ký tự và quy tắc mã hóa trước các phép biến đổi; tránh regex có chi phí bùng nổ.
4. **Join:** dimension có index theo key; kiểm soát duplicate key, tính/đếm fan-out và chặn trước khi xuất số cặp vượt budget.
5. **Aggregate:** cập nhật tổng theo danh mục bằng accumulator giới hạn số key; nếu key lớn theo nghiệp vụ, chọn spill/partition thay vì giữ map vô hạn.
6. **Ghi kết quả:** ghi theo batch bounded, công bố output khi hoàn tất; lỗi giữa commit và checkpoint phải có quy tắc retry/idempotency.
7. **Giám sát:** đo byte/dòng/token, số output, key cardinality, thời gian, tốc độ reject, bộ nhớ và độ trễ để hiệu chỉnh budget.

Một file lớn hợp lệ có thể chuyển sang luồng batch riêng có quota và checkpoint; điều này tốt hơn việc nâng `maxBytes` của mọi request lên một mức gây rủi ro cho toàn hệ thống.

## 12. Bài tập tự kiểm tra

Thiết kế một pipeline nhận JSON đơn hàng, join với bảng giá, groupBy theo `(region, category)` rồi xuất báo cáo. Chọn chính sách giới hạn cho **một message**, **một batch**, **một tenant** và **toàn worker pool**.

1. Định nghĩa giới hạn byte đầu vào/giải nén, depth, token, độ dài chuỗi, số khóa groupBy và số cặp join; nêu đơn vị, nơi kiểm tra và hành vi khi vượt ngưỡng.
2. Viết một bộ test gồm JSON sâu, JSON rộng, chuỗi dài, payload nén có tỉ lệ khuếch đại cao và join fan-out lớn; tất cả phải bị từ chối trước khi cấp phát dữ liệu không giới hạn.
3. Chứng minh worker không tăng bộ nhớ vô hạn khi sink chậm và nhiều tenant gửi đồng thời; xác định queue/backpressure và quota dùng để bảo vệ.
4. Tạo một lỗi ở giữa ghi kết quả và cập nhật checkpoint rồi cho replay; kiểm tra kết quả cuối đúng, không mất hoặc nhân đôi dữ liệu hợp lệ.
5. Giải thích trường hợp nào nên từ chối đầu vào, trường hợp nào nên chuyển sang job phân lô có checkpoint, và khi nào phép tổng hợp xấp xỉ được chấp nhận.

**Tiêu chí hoàn thành:** mọi giai đoạn đều có ngân sách tài nguyên kiểm chứng được; dữ liệu vượt ngưỡng bị xử lý minh bạch và an toàn; kết quả hợp lệ giữ nguyên tính đúng đắn; hệ thống chịu được đầu vào xấu, dữ liệu lớn và tải đồng thời mà không phụ thuộc vào việc cấp phát hoặc tính toán vô hạn.
