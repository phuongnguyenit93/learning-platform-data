# Đọc, biến đổi và ghi theo khối

> **Chương:** Xử lý theo lô  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một job batch nên **đọc – biến đổi – ghi theo khối (chunk)** thay vì giữ toàn bộ tập nguồn trong bộ nhớ.
2. Phân biệt **batch nghiệp vụ**, **chunk trong bộ nhớ**, **micro-batch theo thời gian** và **transaction/commit batch**; biết vì sao chúng không mặc nhiên trùng ranh giới.
3. Thiết kế pipeline theo luồng: đọc tuần tự, validate/normalize, filter/map trên một khối có giới hạn, ghi tăng dần, giải phóng tham chiếu.
4. Viết chương trình **Java 17** với `BufferedReader`, `BufferedWriter`, `record`, `Stream API` và `Math.addExact` để xử lý tệp lớn mà không gọi `readAllLines` trên toàn nguồn.
5. Kiểm soát **chunk size**, kích thước bản ghi, số khối đồng thời, buffer, heap/RSS và throughput.
6. Phân biệt việc **ghi được một khối** với việc **đã công bố đầu ra hoàn chỉnh**; xử lý staging, lỗi giữa chừng, replay và idempotency.
7. Nhận diện giới hạn của xử lý theo khối đối với **group-by, sort, distinct, join, dedup, window và incremental update**.
8. Đối soát số dòng, số bản bị lọc, tổng tiền, phiên bản nguồn/đích và kết quả khi đổi kích thước chunk hoặc thứ tự thực thi.

## 2. Bài toán: xử lý file lớn hơn heap

Một hệ thống DATA_PROCESSING nhận tệp CSV chứa sự kiện thanh toán. Job phải:

- Chỉ giữ sự kiện `CAPTURED` hợp lệ bằng **VND**.
- Chuẩn hóa `occurredAt` có offset về **phút UTC**.
- Ghi các sự kiện được giữ vào tệp CSV mới.
- Báo số bản ghi đọc, số bản bị lọc, số bản ghi và tổng tiền đã thu.
- Không nạp toàn bộ file vào heap và không công bố output dở dang khi lỗi.

Giả sử tệp sản xuất là **40 GiB**, trong khi Java heap chỉ **512 MiB**. Một cách làm không phù hợp:

~~~java
// Ví dụ phản diện: giữ mọi dòng nguồn trong RAM.
List<String> lines = Files.readAllLines(inputPath);

// Tiếp tục giữ thêm các object đã phân tích.
List<Payment> payments = lines.stream()
    .skip(1)
    .map(MyCsvParser::parse)
    .toList();
~~~

Ở đoạn minh họa này, `MyCsvParser` là thành phần ứng dụng giả định. Vấn đề không phải parser cụ thể mà là `readAllLines` và `toList` đang giữ tất cả dòng và object trong RAM. Bộ nhớ thực còn có chuỗi, object header, mảng, tham chiếu và buffer; kích thước file trên đĩa **không phải** kích thước heap cần dùng.

Hướng thay thế:

~~~text
Mở reader cho nguồn
Mở writer cho tệp staging
Lặp:
    đọc tối đa C dòng hợp lệ vào một chunk
    validate, filter, transform trong chunk
    ghi từng kết quả của chunk xuống writer
    xóa tham chiếu đến dữ liệu chunk
Khi hoàn thành:
    đóng writer/reader
    kiểm tra kết quả và trạng thái
    publish staging file thành output hoàn chỉnh
~~~

Nếu `C` là số bản ghi tối đa trong mỗi chunk và độ dài mỗi bản ghi được giới hạn, lượng dữ liệu đầu vào sống cùng lúc sẽ tỷ lệ với `C`, **không tỷ lệ với tổng số dòng N**. Nhưng nếu còn một `HashMap`, queue hoặc list toàn cục giữ kết quả của mọi chunk thì bộ nhớ vẫn có thể tăng theo N.

### 2.1. Bộ dữ liệu dùng xuyên suốt

Đầu vào `payments.csv` gồm bảy bản ghi (hai sự kiện `FAILED`):

~~~csv
eventId,accountId,eventType,occurredAt,amountVnd,currency
EVT-01,A,CAPTURED,2026-11-29T10:00:05Z,100000,VND
EVT-02,A,FAILED,2026-11-29T10:00:22Z,30000,VND
EVT-03,B,CAPTURED,2026-11-29T10:00:40Z,70000,VND
EVT-04,A,CAPTURED,2026-11-29T10:01:02Z,50000,VND
EVT-05,B,CAPTURED,2026-11-29T10:01:20Z,40000,VND
EVT-06,A,FAILED,2026-11-29T10:01:30Z,0,VND
EVT-07,A,CAPTURED,2026-11-29T10:02:10Z,20000,VND
~~~

Đầu ra mong muốn:

~~~csv
eventId,accountId,minuteStartUtc,amountVnd
EVT-01,A,2026-11-29T10:00:00Z,100000
EVT-03,B,2026-11-29T10:00:00Z,70000
EVT-04,A,2026-11-29T10:01:00Z,50000
EVT-05,B,2026-11-29T10:01:00Z,40000
EVT-07,A,2026-11-29T10:02:00Z,20000
~~~

Các số đối soát phải đúng:

| Chỉ số | Kết quả |
| --- | ---: |
| Dòng dữ liệu đã đọc, không tính header | 7 |
| Dòng `FAILED` hợp lệ bị lọc | 2 |
| Dòng `CAPTURED` đã ghi | 5 |
| Tổng `amountVnd` của các dòng ghi | **280000 VND** |
| Số chunk với `chunkSize = 3` | **3**: [3, 3, 1] |

**Giới hạn nghiệp vụ:** ví dụ coi `CAPTURED` là sự kiện thu đã được nguồn xác nhận. Nó không tự xử lý hoàn tiền, chargeback, CDC cập nhật/xóa, nhiều tiền tệ, trùng `eventId` hoặc báo cáo kế toán; các yêu cầu đó cần contract và bước xử lý riêng.

## 3. Phân biệt bốn loại “lô”

### 3.1. Batch nghiệp vụ

Batch nghiệp vụ là **tập dữ liệu trong phạm vi đã chốt**: ví dụ mọi giao dịch đã xác nhận trong ngày 29/11 theo một snapshot nguồn. Nó có danh tính (run ID, source snapshot, ngày/cửa sổ, version) và điều kiện hoàn tất.

Batch có thể chứa hàng tỷ dòng nên **không phải** một `List` trong heap.

### 3.2. Chunk trong bộ nhớ

Chunk là một **đơn vị xử lý kỹ thuật có kích thước giới hạn**, ví dụ tối đa 3.000 bản ghi. Chọn kích thước chunk để quản lý cấp phát, overhead đọc/ghi và throughput.

Một batch nghiệp vụ có thể gồm nhiều nghìn chunk. Ranh giới giữa chunk 1 và chunk 2 thường **không có ý nghĩa nghiệp vụ**.

### 3.3. Micro-batch

Micro-batch là một lô dữ liệu được thu thập/xử lý **theo nhịp thời gian hoặc nguồn vào liên tục**, ví dụ cứ 5 giây lấy một tập sự kiện mới rồi cập nhật state. Một micro-batch có thể tiếp tục được chia thành nhiều chunk trong RAM.

Nếu cùng khóa tổng hợp xuất hiện ở hai micro-batch, cần duy trì hoặc hợp nhất **trạng thái xuyên lô**. Không được xem kết quả từng micro-batch là tổng cuối toàn kỳ khi không có cơ chế merge.

### 3.4. Transaction/commit batch

Transaction batch là một nhóm thay đổi được **commit nguyên tử** (nếu hệ thống đích hỗ trợ) hoặc được quản lý bằng một **idempotency/commit protocol**.

Đây **không tự động** là chunk đang nằm trong RAM. Với file ở mục 2, ta có thể ghi ba chunk vào staging file, nhưng **chỉ công bố cả file sau khi mọi chunk hoàn thành**. Không có nghĩa mỗi chunk đã là một output cuối được commit độc lập.

| Đơn vị | Phạm vi | Mục đích | Có mặc nhiên atomic? |
| --- | --- | --- | --- |
| Batch nghiệp vụ | Toàn run/snapshot/kỳ | Định nghĩa dữ liệu cần xử lý | Không |
| Chunk | Tối đa C record trong RAM | Giới hạn bộ nhớ, tối ưu throughput | Không |
| Micro-batch | Tập sự kiện theo lần/nhịp | Xử lý liên tục có trạng thái | Không |
| Transaction batch | Các thay đổi đích cùng commit | Tính nhất quán, retry | Tùy sink/transaction |

## 4. Hợp đồng dữ liệu trước khi chia khối

Một pipeline chunked vẫn cần định nghĩa **hạt dữ liệu (grain)**, kiểu và điều kiện đầu vào.

### 4.1. Schema đầu vào

| Trường | Kiểu sau parse | Yêu cầu của ví dụ |
| --- | --- | --- |
| `eventId` | `String` | Không rỗng, chỉ chữ/số/gạch nối/gạch dưới |
| `accountId` | `String` | Không rỗng, cùng quy ước mã |
| `eventType` | Enum | Chỉ `CAPTURED` hoặc `FAILED` |
| `occurredAt` | `Instant` | Chuỗi ISO-8601 có offset hợp lệ |
| `amountVnd` | `long` | Không âm; `CAPTURED` phải dương |
| `currency` | String | Chính xác `VND` trong phạm vi ví dụ |

Quy tắc chuẩn hóa thời gian:

\[
minuteStartUtc = \operatorname{truncateToMinute}
(\operatorname{toInstant}(occurredAt)).
\]

Hai biểu diễn `2026-11-29T10:00:05Z` và `2026-11-29T17:00:05+07:00` phải cho cùng mốc phút UTC. Không dùng timezone mặc định của máy hoặc thời điểm đọc bản ghi để suy event time.

### 4.2. Validate trước hay sau filter?

Có hai chính sách khác nhau:

- **Validate toàn bộ bản ghi rồi filter:** mọi dòng nguồn, kể cả `FAILED`, phải parse được schema, thời gian, currency và amount theo hợp đồng.
- **Filter sớm theo một số trường:** có thể bỏ qua việc parse những cột không cần cho `FAILED`, nhưng phải ghi rõ trường nào vẫn bắt buộc và cách phát hiện dữ liệu hỏng.

Bài này chọn **validate trước, filter sau**. Nếu một dòng `FAILED` sai timestamp, job vẫn báo lỗi thay vì im lặng bỏ qua. Đây là **chính sách minh họa**, không phải quy tắc bắt buộc cho mọi pipeline.

### 4.3. Chọn cách xử lý lỗi

| Trường hợp | Chính sách minh họa | Phương án production có thể cân nhắc |
| --- | --- | --- |
| Header khác schema | Fail run | Hỗ trợ schema version/mapping đã phê duyệt |
| Dòng có 7 cột thay vì 6 | Fail run | Parser CSV đúng chuẩn + quarantine |
| Timestamp sai | Fail run | Quarantine kèm line number và lý do |
| Currency không phải VND | Fail run | Route sang pipeline cho tiền tệ khác |
| `FAILED` hợp lệ | Filter, tăng bộ đếm | Phân nhánh sang monitoring nếu cần |
| Số tiền tràn `long` | Fail run | Dùng kiểu số chính xác hơn |
| Sink hết dung lượng | Fail, không publish staging | Retry có giới hạn/điều phối lại |
| Replay cùng event | Không được demo tự dedup | Dùng upstream dedup hoặc state store bền vững |

**Đừng dùng kích thước chunk để “che” bản ghi sai:** chunk nhỏ chỉ giúp sớm phát hiện lỗi hoặc giảm lượng công việc phải làm lại, không tự làm dữ liệu hợp lệ.

## 5. Thiết kế pipeline theo các ranh giới rõ ràng

~~~mermaid
flowchart LR
    S["Source snapshot / CSV"] --> R["BufferedReader"]
    R --> C["Chunk tối đa C dòng"]
    C --> V["Validate + parse"]
    V --> F["Filter CAPTURED"]
    F --> M["Normalize + map"]
    M --> W["BufferedWriter tới staging"]
    W --> Q["Kiểm tra read/filter/write/sum"]
    Q --> P["Publish phiên bản hoàn chỉnh"]
    V -. "Lỗi -> không publish" .-> E["Fail/quarantine theo contract"]
~~~

### 5.1. Nguồn

Nguồn cần **đủ và có thể đọc nhất quán**: file bất biến, snapshot object storage, transaction snapshot hoặc danh sách file từ manifest. Nếu nguồn bị ghi thêm/sửa giữa lúc quét, kết quả có thể thay đổi ngay trong một run.

Nên pin thông tin **source snapshot/URI, kích thước, checksum/ETag hoặc commit version** theo khả năng hạ tầng. Không ghi đè nguồn trong lúc chạy nếu mục tiêu là tái lập.

### 5.2. Bộ đọc

`BufferedReader` giúp giảm số lần gọi I/O so với đọc từng byte không buffer. Mỗi lần xử lý chỉ giữ **tối đa chunkSize bản ghi**. Nếu record có thể cực dài, cần giới hạn **độ dài dòng/byte**, vì `readLine()` có thể phải cấp phát một chuỗi dài bất thường.

### 5.3. Bộ biến đổi

Những bước chỉ dùng bản ghi hiện tại — parse, validate, normalize, filter, projection — có thể chạy **từng dòng hoặc trong chunk** mà không phải giữ trạng thái nghiệp vụ toàn tập.

`Stream API` có thể xử lý một `List` **chỉ chứa một chunk**, khác với gọi `toList` trên cả file. Nếu `chunkSize=C`, list kết quả tạm chứa nhiều nhất `C` bản ghi (trước khi tính thêm fan-out).

### 5.4. Bộ ghi

`BufferedWriter` ghi từng dòng sau biến đổi. Việc gọi `write` thành công **không đồng nghĩa dữ liệu đã được công bố bền vững**; buffer, filesystem cache và cơ chế commit là các tầng khác nhau.

Chương trình minh họa ghi tới **tệp tạm cùng thư mục output**, đóng reader/writer, sau đó dùng thao tác rename/move nguyên tử **nếu filesystem hỗ trợ**. Không tự fallback sang copy một phần rồi công bố.

### 5.5. Đối soát trước công bố

Với chính sách validate toàn bộ rồi filter:

\[
rowsRead = rowsFiltered + rowsWritten.
\]

Trong tập ví dụ: \(7 = 2+5\). Với các dòng được ghi:

\[
sumWritten = 100000+70000+50000+40000+20000
=280000\ \text{VND}.
\]

Tổng chỉ tính **các sự kiện CAPTURED đã giữ**, không cộng hai dòng FAILED. Nếu có bước `flatMap` làm một input thành nhiều output, phương trình hàng phải được điều chỉnh bằng số output thực tế và quy tắc fan-out.

## 6. Java 17: đọc, biến đổi và ghi theo khối

### 6.1. Quyết định của ví dụ

Chương trình sau có những giới hạn **công khai**:

1. Chạy trong **một JVM**, xử lý **một file nguồn**, không chạy đa luồng.
2. `chunkSize` từ 1 đến 10.000; demo dùng **3**.
3. Để giữ cận bộ nhớ khi đọc, **mỗi dòng tối đa 4.096 ký tự UTF-16**, kiểm tra *trước khi* xây chuỗi dòng hoàn chỉnh. Đây là giới hạn **ký tự**, không phải quota byte chính xác.
4. CSV đơn giản đúng **6 cột**, không có dấu phẩy/nháy trong giá trị. Production có quoted fields, newline trong ô hoặc encoding phức tạp phải dùng parser CSV streaming có giới hạn byte/record và schema phù hợp.
5. Kiểu `InputPayment` đại diện một sự kiện đã được định danh; **không có dedup xuyên chunk**. Nguồn cần đã dedup hoặc phải thêm một bước có trạng thái đúng.
6. Đầu ra là **các dòng sau filter/map**, **không phải kết quả group-by**. Do đó ranh giới chunk không làm mất đóng góp vào một nhóm nghiệp vụ.
7. Lưu và in bộ đếm `rowsRead`, `rowsFiltered`, `rowsWritten`, `chunks` và `totalVnd`; tổng có kiểm tra tràn số.
8. Tệp output chỉ được công bố **sau toàn bộ run**, không sau mỗi chunk. Nếu rename nguyên tử không được hỗ trợ thì fail.

### 6.2. Chương trình đầy đủ

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public class ChunkedBatchPipeline {

    private static final int MAX_LINE_CHARS = 4096;
    private static final int MAX_CHUNK_SIZE = 10_000;

    private static final String HEADER =
        "eventId,accountId,eventType,occurredAt,amountVnd,currency";

    private static final Pattern ID =
        Pattern.compile("[A-Za-z0-9_-]+");

    enum EventType { CAPTURED, FAILED }

    record InputPayment(
        String eventId,
        String accountId,
        EventType type,
        Instant occurredAt,
        long amountVnd
    ) {}

    record OutputPayment(
        String eventId,
        String accountId,
        Instant minuteStartUtc,
        long amountVnd
    ) {
        String asCsv() {
            return eventId + "," + accountId + ","
                + minuteStartUtc + "," + amountVnd;
        }
    }

    static final class Metrics {
        long rowsRead;
        long rowsFiltered;
        long rowsWritten;
        long chunks;
        long totalVnd;
    }

    // Không giữ chuỗi quá MAX_LINE_CHARS ký tự cùng lúc.
    // Hỗ trợ LF và CRLF, không hỗ trợ newline bên trong field.
    static String readBoundedLine(
        BufferedReader reader
    ) throws IOException {
        StringBuilder text = new StringBuilder();

        while (true) {
            int next = reader.read();

            if (next == -1) {
                if (text.length() == 0) {
                    return null;
                }
                if (text.charAt(text.length() - 1) == '\r') {
                    text.setLength(text.length() - 1);
                }
                return text.toString();
            }

            if (next == '\n') {
                if (text.length() > 0
                        && text.charAt(text.length() - 1) == '\r') {
                    text.setLength(text.length() - 1);
                }
                return text.toString();
            }

            text.append((char) next);
            if (text.length() > MAX_LINE_CHARS) {
                throw new IOException(
                    "Input line exceeds character limit"
                );
            }
        }
    }

    static InputPayment parse(
        String line, long lineNumber
    ) {
        String[] f = line.split(",", -1);

        if (f.length != 6
                || !ID.matcher(f[0]).matches()
                || !ID.matcher(f[1]).matches()) {
            throw new IllegalArgumentException(
                "Invalid columns/IDs at line " + lineNumber
            );
        }

        try {
            EventType type = EventType.valueOf(f[2]);
            Instant time = OffsetDateTime.parse(f[3])
                .toInstant();
            long amount = Long.parseLong(f[4]);

            if (!"VND".equals(f[5])
                    || amount < 0
                    || (type == EventType.CAPTURED
                        && amount == 0)) {
                throw new IllegalArgumentException(
                    "Invalid payment fields"
                );
            }

            return new InputPayment(
                f[0], f[1], type, time, amount
            );
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Invalid row at line " + lineNumber, ex
            );
        }
    }

    static OutputPayment transform(InputPayment row) {
        return new OutputPayment(
            row.eventId(),
            row.accountId(),
            row.occurredAt().truncatedTo(ChronoUnit.MINUTES),
            row.amountVnd()
        );
    }

    static void writeChunk(
        List<InputPayment> chunk,
        BufferedWriter writer,
        Metrics metrics
    ) throws IOException {
        // Đầu vào của stream chỉ là một chunk, KHÔNG phải file.
        List<OutputPayment> output = chunk.stream()
            .filter(row -> row.type() == EventType.CAPTURED)
            .map(ChunkedBatchPipeline::transform)
            .toList();

        for (OutputPayment row : output) {
            writer.write(row.asCsv());
            writer.newLine();

            metrics.rowsWritten =
                Math.addExact(metrics.rowsWritten, 1L);
            metrics.totalVnd =
                Math.addExact(metrics.totalVnd, row.amountVnd());
        }

        metrics.rowsFiltered = Math.addExact(
            metrics.rowsFiltered,
            chunk.size() - output.size()
        );

        metrics.chunks = Math.addExact(metrics.chunks, 1L);
    }

    static void process(
        Path input,
        Path staging,
        int chunkSize,
        Metrics metrics
    ) throws IOException {
        try (
            BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8
            );
            BufferedWriter writer = Files.newBufferedWriter(
                staging, StandardCharsets.UTF_8
            )
        ) {
            String header = readBoundedLine(reader);
            if (!HEADER.equals(header)) {
                throw new IllegalArgumentException(
                    "Unsupported input header"
                );
            }

            writer.write(
                "eventId,accountId,minuteStartUtc,amountVnd"
            );
            writer.newLine();

            List<InputPayment> chunk = new ArrayList<>(
                Math.min(chunkSize, 1024)
            );

            long lineNumber = 1L;
            String line;
            while ((line = readBoundedLine(reader)) != null) {
                lineNumber = Math.addExact(lineNumber, 1L);

                // Validate mọi dòng, kể cả FAILED.
                InputPayment row = parse(line, lineNumber);
                chunk.add(row);
                metrics.rowsRead = Math.addExact(
                    metrics.rowsRead, 1L
                );

                if (chunk.size() == chunkSize) {
                    writeChunk(chunk, writer, metrics);
                    chunk.clear();
                }
            }

            // Ghi nốt chunk cuối có ít hơn chunkSize dòng.
            if (!chunk.isEmpty()) {
                writeChunk(chunk, writer, metrics);
                chunk.clear();
            }
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: java ChunkedBatchPipeline"
                + " <input.csv> <output.csv> <chunkSize>"
            );
        }

        Path input = Path.of(args[0])
            .toAbsolutePath().normalize();
        Path output = Path.of(args[1])
            .toAbsolutePath().normalize();

        int chunkSize = Integer.parseInt(args[2]);
        if (chunkSize < 1 || chunkSize > MAX_CHUNK_SIZE) {
            throw new IllegalArgumentException(
                "chunkSize must be in [1, 10000]"
            );
        }

        if (!Files.isRegularFile(input)
                || input.equals(output)
                || (Files.exists(output)
                    && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "Input must be distinct from output"
            );
        }

        Path outputDirectory = output.getParent();
        if (!Files.isDirectory(outputDirectory)) {
            throw new IllegalArgumentException(
                "Output directory does not exist"
            );
        }

        Path staging = Files.createTempFile(
            outputDirectory, "batch-", ".part"
        );

        Metrics metrics = new Metrics();
        try {
            process(input, staging, chunkSize, metrics);

            if (metrics.rowsRead !=
                Math.addExact(
                    metrics.rowsFiltered, metrics.rowsWritten
                )) {
                throw new IllegalStateException(
                    "Read/filter/write reconciliation failed"
                );
            }

            // Fail nếu filesystem không hỗ trợ atomic move.
            Files.move(
                staging, output,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            throw new IOException(
                "Atomic output publish unavailable", ex
            );
        } finally {
            Files.deleteIfExists(staging);
        }

        System.out.println(
            "rowsRead=" + metrics.rowsRead
            + ", rowsFiltered=" + metrics.rowsFiltered
            + ", rowsWritten=" + metrics.rowsWritten
        );
        System.out.println(
            "chunks=" + metrics.chunks
            + ", totalVnd=" + metrics.totalVnd
        );
    }
}
~~~

### 6.3. Chạy chương trình

Lưu code thành `ChunkedBatchPipeline.java`, lưu dữ liệu mục 2.1 thành `payments.csv`, sau đó:

~~~text
javac ChunkedBatchPipeline.java
java ChunkedBatchPipeline payments.csv processed.csv 3
~~~

Đầu ra console mong đợi:

~~~text
rowsRead=7, rowsFiltered=2, rowsWritten=5
chunks=3, totalVnd=280000
~~~

Tệp `processed.csv` chứa **5 dòng CAPTURED** đúng như mục 2.1. Chunk 1 có 3 dòng và giữ EVT-01, EVT-03; chunk 2 có 3 dòng và giữ EVT-04, EVT-05; chunk 3 có EVT-07. Không có chunk nào **bị coi là một cửa sổ thời gian** hoặc **một lần commit riêng**.

### 6.4. Vì sao ví dụ không giữ toàn bộ input?

- `readBoundedLine` giới hạn số ký tự dòng trước khi tạo cả bản ghi, giảm rủi ro một dòng cực dài gây cấp phát không kiểm soát. Giới hạn này **không thay** quota số byte hoặc parser CSV hoàn chỉnh ở production.
- `chunk` chứa tối đa `chunkSize` object `InputPayment`.
- `output` của `writeChunk` chứa tối đa `chunkSize` object `OutputPayment`; hai list có thể tồn tại đồng thời trong lúc ghi.
- Sau khi ghi thành công, `chunk.clear()` giải phóng các tham chiếu đến bản ghi đã xử lý; JVM có thể giữ **dung lượng mảng bên trong** để tái sử dụng, điều này không đồng nghĩa rò rỉ.
- `BufferedWriter` ghi kết quả vào staging thay vì tích lũy một `List` toàn bộ output.
- Bộ đếm metric có kích thước cố định. Không có một `Map` giữ mọi account hay `Set` giữ toàn bộ ID.
- Nếu parse, cộng số, ghi file hoặc publish thất bại, staging không được đổi thành tên output cuối.

Với `C=chunkSize` và giới hạn kích thước bản ghi, mức bộ nhớ cho chunk là **\(O(C)\) bản ghi**, không phải \(O(N)\) cho N dòng nguồn. Thực tế còn có reader/writer buffer, object trung gian, JVM runtime và output state; không nên suy ra một số byte cố định chỉ từ ký hiệu \(O(C)\).

### 6.5. Giới hạn về bảo đảm công bố

`ATOMIC_MOVE` chỉ khả dụng trên một số filesystem và cấu hình đích. Bài học minh họa **không fallback** sang copy rồi xóa source vì có thể công bố file ghi dở. Trong môi trường thật cần chú ý:

- Atomic rename không thay thế **fsync/durability** khi máy hoặc filesystem gặp sự cố.
- Không đảm bảo **giao dịch nguyên tử của nhiều output file** hay cập nhật database cùng file.
- Nếu nhiều run ghi **cùng đường dẫn output**, cần khóa, versioned path hoặc cơ chế phát hành manifest.
- Trên một số nền tảng, atomic replace với đích đã tồn tại có hành vi riêng; nên ưu tiên **tên output có version và con trỏ/manifest công bố** khi yêu cầu nghiêm ngặt.
- Tệp staging phải có quyền truy cập và thời gian lưu phù hợp dữ liệu nhạy cảm; khi lỗi có thể cần giữ log lỗi nhưng không công bố dữ liệu chưa kiểm chứng.

## 7. Chọn kích thước chunk bằng đo đạc

### 7.1. Chunk quá nhỏ

Khi `chunkSize=1`:

- Số lần tạo/flush chunk tăng.
- Overhead thao tác cho từng chunk cao hơn.
- Có ít cơ hội amortize chi phí map/filter/ghi, đặc biệt với database/network sink.
- Nhưng bộ nhớ giữ record trong chunk thấp và thời gian phát hiện lỗi theo chunk ngắn.

`chunkSize=1` vẫn có thể phù hợp cho phép biến đổi rất đơn giản hoặc dữ liệu record lớn; không phải mặc định là tệ.

### 7.2. Chunk quá lớn

Khi chunk có hàng trăm nghìn bản ghi:

- List input và list output cùng sống trong heap.
- Record dài và object metadata khiến peak heap tăng.
- Nếu writer/codec còn batch buffer, có thể tạo **nhiều bản sao của dữ liệu**.
- GC pause và thời gian chờ trước khi ghi chunk có thể tăng.
- Khi lỗi, lượng xử lý lại của một đơn vị commit có thể lớn, tùy cách giao dịch.

Không chọn chunk chỉ theo tổng số hàng. Một triệu dòng ngắn và một triệu JSON lồng nhau có **nhu cầu bộ nhớ rất khác**.

### 7.3. Mô hình ước lượng

Gọi:

- \(C\): số bản ghi tối đa trong chunk;
- \(s_\text{in}\): bộ nhớ trung bình cho object input và chuỗi;
- \(s_\text{out}\): bộ nhớ trung bình cho object output;
- \(p\): tỷ lệ bản ghi được giữ;
- \(Q\): số chunk/record đang chờ ở queue;
- \(B\): tổng buffer của reader, writer, codec và runtime.

Một ước lượng khái niệm:

\[
M_\text{working} \approx
C\,s_\text{in}+pC\,s_\text{out}
+M_\text{queue}(Q)+B+M_\text{other state}.
\]

Đây không phải phép đo byte chính xác. Với parser/transform làm fan-out, output có thể **lớn hơn C**; cần cận trên cho số phần tử do một input sinh ra hoặc chuyển sang ghi tuần tự.

### 7.4. Quy trình benchmark

Thử một số cấu hình như `C=100`, `C=1000`, `C=5000` trên tập dữ liệu đại diện:

| Đo lường | Cần ghi gì? |
| --- | --- |
| Throughput | Records/s, bytes/s |
| Latency | Thời gian xử lý chunk, p95/p99 nếu có |
| Bộ nhớ | Peak heap, RSS, direct/off-heap |
| GC | Số lần, tổng pause, allocation rate |
| I/O | Read/write throughput, fsync, file descriptors |
| Đích | Batch/API latency, retry, throttling |
| Chính xác | Input/filter/output count và sum |
| Khôi phục | Thời gian chạy lại khi lỗi gần cuối |

Giữ **cùng snapshot, rule version và tài nguyên** khi so sánh. Chọn giá trị có **headroom** cho dữ liệu biến thiên, checkpoint và lỗi hạ tầng, thay vì tối đa throughput trong một test nhỏ.

## 8. Ghi theo khối vào database hoặc API

### 8.1. Batch insert/upsert

Khi sink là database, ta có thể xây **một nhóm tối đa C thao tác** rồi dùng JDBC batching:

~~~java
// Minh họa trong phạm vi đã có connection và chunk.
try (var statement = connection.prepareStatement(
        "INSERT INTO normalized_payments"
        + " (event_id, account_id, minute_start_utc, amount_vnd)"
        + " VALUES (?, ?, ?, ?)"
    )) {
    for (OutputPayment p : chunk) {
        statement.setString(1, p.eventId());
        statement.setString(2, p.accountId());
        statement.setObject(3, p.minuteStartUtc());
        statement.setLong(4, p.amountVnd());
        statement.addBatch();
    }
    statement.executeBatch();
}
~~~

Đoạn này là **ví dụ riêng**, trong phạm vi đã có `connection` và `OutputPayment`; cần kiểm tra JDBC driver hỗ trợ kiểu thời gian, auto-commit, transaction và giới hạn batch. `executeBatch` **không tự đảm bảo** toàn bộ batch được commit atomic trên mọi driver/configuration.

### 8.2. Retry không được nhân bản bản ghi

Giả sử DB đã ghi thành công chunk 1, ứng dụng mất kết nối trước khi biết kết quả. Nếu retry cùng chunk bằng `INSERT` không có khóa duy nhất, có thể ghi hai lần.

Thiết kế thường cần:

- **Khóa nghiệp vụ/đầu ra ổn định**, ví dụ `eventId` nếu thực sự định danh duy nhất một event trong phạm vi.
- **Unique constraint**, idempotent upsert hoặc một cơ chế transaction/batch ledger.
- **Batch ID/source position** để xác định phạm vi đã áp dụng.
- Phân biệt **retry cùng payload** với **UPDATE revision hợp lệ**.
- Cơ chế xử lý kết quả batch không xác định do timeout — không coi timeout chắc chắn là thất bại hoặc chắc chắn thành công.

Đối với một chunk có nhiều thao tác, nếu sink cho phép **partial success**, retry phải xét từng bản ghi hoặc dùng giao dịch/chuẩn idempotency thích hợp, không giả định tất cả hoặc không có gì.

### 8.3. Không đồng nhất chunk với transaction

Có thể chọn `commit` mỗi chunk nếu sink hỗ trợ transaction và hợp đồng cho phép, nhưng khi đó:

- Chunk 1 commit thành công còn chunk 2 fail: output có thể bị **một phần**.
- Consumer phải biết kết quả đang ở trạng thái **IN_PROGRESS** thay vì xem là báo cáo hoàn chỉnh.
- Có thể ghi vào **bảng staging theo runId**, xác minh tất cả chunk rồi **publish marker/version**.
- Nếu dữ liệu ở nhiều sink, cần giao thức công bố nhất quán; một DB transaction không bảo vệ file/object storage hoặc API khác nếu chúng không tham gia cùng giao thức.

## 9. Trạng thái và phép biến đổi vượt qua ranh giới chunk

### 9.1. Group-by: nhóm có thể nằm trong nhiều chunk

Ví dụ dữ liệu theo thứ tự nguồn:

~~~text
Chunk 1: A@10:00 100000; B@10:00 70000
Chunk 2: A@10:00 50000; A@10:01 30000
~~~

Nếu tính `groupingBy` riêng từng chunk rồi **công bố luôn như tổng cuối**, sẽ có hai dòng tổng cho `A@10:00`.

Các phương án đúng:

1. **Giữ state xuyên chunk:** `Map<GroupKey,Accumulator>`, rồi flush khi đủ điều kiện; bộ nhớ tăng theo số khóa.
2. **Input đã sort theo khóa:** giữ một nhóm hiện tại, flush khi khóa đổi; bộ nhớ nghiệp vụ gần `O(1)` ngoài buffer.
3. **External sort/partition + merge:** xử lý input chưa sort lớn hơn RAM.
4. **Partial aggregate → merge:** ghi tổng bộ phận của từng chunk rồi có bước tổng hợp thứ hai theo cùng khóa.

**Không được ngầm cho rằng ranh giới chunk là ranh giới group hoặc time window.**

### 9.2. Dedup qua chunk

Nếu `EVT-01` xuất hiện ở chunk 1 và chunk 3, dedup chỉ bằng một `HashSet` **tạo mới cho từng chunk** sẽ không phát hiện bản lặp xuyên chunk.

Cần xác định grain/ID, phạm vi thời gian và cơ chế:

- Dedup từ **snapshot nguồn đã chốt** trước khi vào bài toán.
- Dedup chính xác toàn tập bằng **external sort theo ID, partition hoặc state store**.
- Dedup xuyên chunk với một set toàn run khi cardinality đủ nhỏ.
- Idempotency ở sink nếu phù hợp loại dữ liệu; không dùng sink làm “máy sửa dữ liệu” thiếu hợp đồng.

Bloom filter có false positive; không nên dùng để bỏ sự kiện thanh toán cần chính xác tuyệt đối nếu chưa được nghiệp vụ chấp nhận.

### 9.3. Sorting và Top-K

`sorted` trên một chunk chỉ tạo **thứ tự trong chunk**, không biến toàn bộ output thành sorted toàn cục. Để sort toàn tập, có thể tạo các **sorted runs** rồi merge theo khóa.

Top-K đúng K phần tử theo thứ tự toàn phần có thể duy trì **min-heap kích thước K** xuyên các chunk. Nếu yêu cầu **bao gồm toàn bộ người đồng điểm tại vị trí K**, số dòng kết quả có thể lớn hơn K; cần chính sách giữ/đọc lại ứng viên và nguồn có thể replay.

### 9.4. Join và dữ liệu tham chiếu

Enrichment bằng dimension nhỏ có thể dùng `Map` tham chiếu được **pin phiên bản** rồi quét fact theo chunk. Nhưng:

- Bộ nhớ phải tính thêm kích thước dimension map.
- Khóa dimension phải duy nhất theo phạm vi/version để không nhân fact.
- Nếu dimension đổi trong lúc job chạy, mỗi chunk có thể dùng phiên bản khác nhau; cần **pinned snapshot** hoặc temporal join theo contract.
- Nếu cả hai phía lớn, dùng partitioned hash/sort-merge join hoặc lookup được kiểm soát; không nạp cả hai tập vào `List`.

### 9.5. Incremental UPDATE/DELETE

Nếu đầu vào là **CDC change log**, một `UPDATE` có thể mang before/after, còn `DELETE` cần rút đóng góp cũ. Không thể chỉ áp dụng `sum += newAmount` lên summary của mỗi chunk.

Ví dụ P2 sửa 50000 thành 80000:

\[
newSum = oldSum-50000+80000.
\]

Để sửa đúng nhóm khi thay account hoặc event time, phải rút khỏi **khóa cũ** rồi cộng vào **khóa mới**. Cần state/ledger theo business key và version, bất kể chunk size.

## 10. Song song, thứ tự và backpressure

### 10.1. Pipeline nhiều công đoạn

Một triển khai nâng cao có thể có ba nhóm worker:

~~~text
Reader -> bounded queue -> Transform workers
       -> bounded queue -> Writer
~~~

Các queue **có giới hạn** là điều kiện cần để producer không đẩy vô hạn bản ghi vào RAM khi writer chậm. Nếu có P chunk cùng xử lý, tổng dữ liệu in-flight có thể tỷ lệ khoảng `P × chunkSize`, chưa tính mỗi worker có input/output riêng.

### 10.2. Thứ tự kết quả

Chương trình mục 6 là **tuần tự** nên bảo toàn thứ tự các dòng CAPTURED theo nguồn. Nếu transform song song:

- Chunk 2 có thể xử lý nhanh hơn chunk 1.
- Writer có thể nhận chunk hoàn thành không theo thứ tự.
- Nếu consumer yêu cầu thứ tự nguồn, phải gắn `chunkSequence` hoặc `sourceOffset` và có bộ sắp xếp kết quả **có giới hạn**.
- Nếu không yêu cầu thứ tự, có thể ghi theo partition nhưng vẫn cần idempotency và đối soát.

Không suy ra `parallelStream` luôn nhanh hơn: cùng lúc có thể nhân đôi buffer/GC, và side effect lên map hoặc writer dùng chung có thể gây race.

### 10.3. Bài toán producer nhanh hơn consumer

Giả sử nguồn cung cấp 15.000 dòng/giây nhưng sink chỉ ghi 10.000 dòng/giây. Backlog tăng:

\[
15000-10000=5000\ \text{dòng/giây}.
\]

Sau 60 giây, lượng chờ tăng 300.000 dòng nếu không điều tiết. Việc chia nhỏ chunk **không tự làm biến mất backlog**.

Giải pháp:

- Bounded queues và cơ chế pause/pull từ nguồn.
- Hạn chế số chunk đang bay, batch/API calls và số connection.
- Durable broker/spooling nếu nguồn không thể tạm ngừng.
- Đo queue depth, input/output throughput, lag, heap/RSS, GC và sink latency.
- Khi chạm giới hạn, không âm thầm bỏ bản ghi nghiệp vụ hợp lệ để giảm RAM.

Một queue giới hạn **số phần tử** nhưng không giới hạn byte nếu mỗi record có kích thước khác nhau; cần giới hạn **kích thước bản ghi** và buffer theo byte khi có yêu cầu cứng.

## 11. Khả năng phục hồi và công bố an toàn

### 11.1. Ba loại lỗi khác nhau

| Lỗi | Ví dụ | Tác động và hướng xử lý |
| --- | --- | --- |
| **Dữ liệu** | Header khác, timestamp sai | Fail/quarantine theo hợp đồng, không publish bản dở |
| **Tài nguyên** | OOM, disk full, too many open files | Giảm concurrent/chunk size, spill, retry có kiểm soát |
| **Hạ tầng** | DB timeout, worker crash | Restore/replay theo checkpoint và idempotent sink |
| **Ngữ nghĩa** | Chunk group riêng không merge | Sửa thiết kế state, không chỉ retry |
| **Tham chiếu** | Dimension snapshot đổi giữa run | Pin version hoặc temporal join |
| **Công bố** | Rename/manifest thất bại | Giữ output cũ, không báo hoàn tất |

### 11.2. Chạy lại từ đầu

Với batch hữu hạn và nguồn bất biến, phương án đơn giản là:

1. Mỗi run dùng một **snapshot ID/manifest** và một output version.
2. Ghi vào staging.
3. Nếu lỗi, hủy staging, **chạy lại toàn bộ snapshot**.
4. Chỉ publish sau khi đối soát và hoàn thành.
5. Consumer chỉ thấy output có **trạng thái PUBLISHED**.

Ưu điểm là không cần checkpoint chi tiết theo từng chunk. Nhược điểm là nếu lỗi gần cuối file rất lớn, phải xử lý lại nhiều dữ liệu.

### 11.3. Resume theo chunk/offset

Để tiếp tục giữa chừng cần lưu đồng bộ:

- Danh tính nguồn bất biến: file checksum/version, snapshot ID.
- **Byte offset hoặc record position** có cách xác minh sau khi giải mã; với UTF-8/compressed stream không được tùy tiện dùng `lineNumber` như byte offset.
- Thứ tự/chunk ID đã xử lý và bộ biến đổi/rule version.
- State nghiệp vụ xuyên chunk nếu có, ví dụ tổng theo nhóm.
- Phạm vi output đã ghi, cơ chế truncate/rollback hoặc output có khóa idempotent.
- Commit/checkpoint chỉ đánh dấu **chunk đã ghi an toàn**, không chỉ đã đọc khỏi nguồn.

Một checkpoint ghi “đã đọc xong chunk 3” nhưng writer chưa commit chunk 3 có thể làm mất dữ liệu. Ngược lại, writer commit xong nhưng checkpoint chưa tăng có thể làm **ghi trùng** khi replay.

### 11.4. File output nhiều shard

Khi dữ liệu quá lớn, có thể ghi **một file đầu ra cho mỗi partition/chunk** với tên bất biến (gắn runId + partition/chunk ID), rồi publish **manifest cuối**:

~~~text
staging/run-123/part-0001.csv
staging/run-123/part-0002.csv
staging/run-123/part-0003.csv
staging/run-123/manifest.json

Sau khi kiểm chứng:
  published/run-123/manifest.json
  trỏ tới đúng ba phần đã chốt
~~~

Cần bảo đảm manifest tham chiếu đúng nội dung (checksum, row count), không công bố khi thiếu part và không cho consumer coi mọi file staging đã tồn tại là kết quả cuối. Cơ chế đổi trạng thái/manifest phụ thuộc filesystem, object store hoặc database, không tự đồng nhất với atomic rename một file.

## 12. Quan sát và tối ưu quy trình batch

### 12.1. Metric nên ghi

| Nhóm | Metric |
| --- | --- |
| Nguồn | Input files, bytes, `sourceSnapshotId`, `rowsRead` |
| Lọc/chuyển đổi | `rowsValidated`, `rowsFiltered`, `rowsWritten`, count theo lỗi |
| Đúng đắn | Input/output count, sum, duplicate key, unmatched, checksum |
| Chunk | `chunkSize`, `chunks`, thời gian/chunk, p95, max record length |
| Bộ nhớ | Heap live/peak, RSS, allocation rate, GC pause |
| I/O | Read/write MiB/s, disk free, retry count |
| Sink | Batch latency, success/partial failure, upsert conflict |
| Song song | In-flight chunks, queue depth, worker lag |
| Công bố | Staging/final path, run ID, rule version, publish status |

Nếu dữ liệu chứa thông tin cá nhân/tài chính, log nên ghi **ID được bảo vệ, mã lỗi, số dòng và thông tin phiên bản**, không mặc định sao chép cả payload nhạy cảm.

### 12.2. Phân tích nghẽn hiệu năng

- **CPU cao, I/O nhàn:** parser, transform hoặc encode có thể là nút thắt; profile trước khi tăng threads.
- **Đọc nhanh, ghi chậm:** sink là bottleneck; tăng chunk size có thể giảm overhead nhưng không khắc phục quota/IOPS.
- **GC nhiều, RSS cao:** chunk/queue quá lớn, nhiều worker hoặc state lưu quá nhiều object.
- **Tốc độ không đều:** hot key, file nén, lock contention, disk throttling, checkpoint hoặc network.
- **Thời gian publish dài:** có thể còn thao tác checksum, validate, fsync hoặc nhiều file part.
- **RowsRead đúng nhưng tổng sai:** xem filter, currency, trùng ID, schema, overflow và join fan-out; không kết luận là lỗi buffer.

Thay đổi chunk size chỉ là một đòn bẩy. Đôi khi cần **sửa thuật toán** (streaming group scan, external sort), **sửa hợp đồng** hoặc **sửa sink** thay vì tăng RAM.

## 13. Kiểm thử và đối soát

### 13.1. Bất biến cốt lõi

**Bất biến 1 — Không mất/nhân bản khi chia chunk.** Với cùng nguồn, rule version, thứ tự xử lý như ví dụ, đổi `chunkSize` từ 1 sang 3 hoặc 100 phải cho **cùng các dòng output**.

**Bất biến 2 — Bảo toàn số dòng qua filter.** Khi mọi dòng đều parse được và mỗi input tạo tối đa một output:

\[
rowsRead = rowsFiltered + rowsWritten.
\]

**Bất biến 3 — Tổng tiền đúng phạm vi.** Tổng `amountVnd` đầu ra bằng tổng số tiền của **những bản ghi CAPTURED đã được giữ**, không phải tổng tất cả dòng nguồn.

**Bất biến 4 — Chuẩn hóa thời gian thống nhất.** Hai timestamp khác offset nhưng cùng instant cho cùng phút UTC; chunk boundary không ảnh hưởng quy tắc thời gian.

**Bất biến 5 — Không công bố file dở.** Fail ở parse, write hoặc trước publish không được làm người đọc thấy output nửa chừng qua tên đã công bố.

**Bất biến 6 — Giới hạn bộ nhớ theo chunk.** Với output 1:1 và record size có giới hạn, peak memory của input/output chunk không tăng tuyến tính với tổng N. Nếu global map/state/queue còn tăng theo N thì phải tính riêng.

**Bất biến 7 — Replay có ngữ nghĩa rõ.** Khi sink dùng transaction/idempotency, cùng run/chunk được phát lại không được tạo kết quả nghiệp vụ trùng; bài mẫu file chọn chiến lược staging + publish nguyên run.

### 13.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| Tập 7 record, chunk=3 | 3 chunk, giữ 5, lọc 2, sum 280000 | Sai số đếm/tổng |
| Cùng input, chunk=1 | 7 chunk, output nghiệp vụ không đổi | Kết quả phụ thuộc ranh giới chunk |
| Cùng input, chunk=100 | 1 chunk, output nghiệp vụ không đổi | Quên flush chunk cuối |
| Input chỉ có header | Output chỉ có header, chunks=0 | Ghi nhóm/chunk rỗng sai |
| Input có đúng 6 record, chunk=3 | Hai chunk, không tạo chunk rỗng cuối | Sai điều kiện EOF |
| Input có 4 record, chunk=3 | Chunk thứ hai 1 record vẫn được ghi | Quên flush phần dư |
| Timestamp `+07:00` và `Z` cùng instant | Cùng phút UTC | Dùng giờ local máy |
| Dòng `FAILED` có schema hợp lệ | Được lọc và đếm, không cộng tiền | Cộng cả FAILED |
| Dòng `FAILED` có timestamp sai | Fail theo policy validate trước filter | Bỏ qua lỗi dữ liệu |
| ID có dấu phẩy/quote | Parser demo báo lỗi | Tách sai cột |
| Dòng dài >4096 ký tự | Reader báo lỗi trước khi giữ cả dòng | `readLine` không hạn mức |
| Chunk size 0 hoặc >10000 | Bị từ chối | Khởi tạo buffer sai/áp lực RAM |
| Amount âm hoặc CAPTURED=0 | Bị từ chối theo contract | Tiền âm/0 đi vào KPI |
| Tổng vượt `Long.MAX_VALUE` | Phát hiện tràn, không publish | Tổng số nguyên sai |
| Đích trùng file nguồn | Từ chối, không ghi đè input | Phá hủy dữ liệu |
| Input parse lỗi ở chunk cuối | Không thay final output cũ | Công bố staging dở |
| Filesystem không hỗ trợ atomic move | Báo lỗi, không fallback âm thầm | Consumer thấy file dở |
| Duplicate ID nằm ở hai chunk | Cần upstream dedup/state store | Tưởng chunk filter tự dedup |
| Cùng group nằm ở hai chunk | Phải có state/merge nếu aggregate | Hai tổng cuối cho một khóa |
| Writer/API timeout sau batch | Retry idempotent/transaction phù hợp | Ghi trùng hoặc mất |
| Tăng parallelism | Correctness không đổi, peak memory được đo | Race và nhiều buffer đồng thời |
| Dataset lớn hơn heap | Không giữ toàn input, RSS trong budget | `readAllLines`/`toList` toàn tập |

### 13.3. Đối soát dữ liệu mẫu

~~~text
Input:
    7 dòng dữ liệu, 1 dòng header

Chunk khi C=3:
    chunk-1: EVT-01, EVT-02, EVT-03
       kept: EVT-01, EVT-03
       filtered: EVT-02

    chunk-2: EVT-04, EVT-05, EVT-06
       kept: EVT-04, EVT-05
       filtered: EVT-06

    chunk-3: EVT-07
       kept: EVT-07
       filtered: none

Kết quả:
    rowsRead     = 7
    rowsFiltered = 2
    rowsWritten  = 5
    chunks       = 3

Tổng tiền CAPTURED:
    100000 + 70000 + 50000 + 40000 + 20000
    = 280000 VND

Kiểm chứng:
    7 = 2 + 5
~~~

### 13.4. Kiểm thử lỗi giữa các bước

Một test có giá trị hơn việc chỉ cho dữ liệu đẹp:

1. Tạo một output cuối phiên bản `v1` hợp lệ.
2. Chạy lại với input `v2` chứa một dòng sai ở **chunk cuối**.
3. Xác minh chương trình fail, staging bị dọn theo policy và output `v1` vẫn còn nguyên.
4. Sửa dữ liệu `v2` rồi chạy lại với cùng snapshot mới.
5. Đối chiếu output v2 với phép tính đối chứng độc lập; sau đó thử chunk size khác.
6. Mô phỏng filesystem không hỗ trợ atomic move và xác minh không có fallback publish một phần.
7. Với database sink, thử timeout **sau khi commit** rồi retry: cùng ID không được sinh hai lần.
8. Thử record độ dài cực đại, số lượng chunk lớn và writer chậm để đo heap/RSS/queue.

Đối với bài toán tài chính, test nên có **dữ liệu âm, sai currency, trùng event, revision/update/delete** và kiểm tra chính sách của từng loại, ngay cả khi ví dụ chỉ minh họa pipeline CAPTURED đơn giản.

## 14. Bài tập vận dụng

**Bài 1 — Chọn chunk size.** Một file có 23 bản ghi, `chunkSize=10`. Có bao nhiêu chunk?

**Đáp án:** Ba chunk với kích thước `[10,10,3]`. Chunk cuối phải được flush dù chưa đủ 10 dòng.

**Bài 2 — Chunk không phải window.** Sự kiện của cùng tài khoản và phút xuất hiện ở chunk 1 và chunk 4. Có thể tính tổng cuối độc lập từng chunk không?

**Đáp án:** Không. Phải giữ state xuyên chunk hoặc merge các partial aggregates theo khóa; chunk không phải ranh giới nghiệp vụ.

**Bài 3 — Đếm và lọc.** Trong 12 dòng hợp lệ có 8 CAPTURED và 4 FAILED. Nếu mỗi CAPTURED tạo đúng một output, phương trình đếm nào cần đúng?

**Đáp án:** `rowsRead=12`, `rowsFiltered=4`, `rowsWritten=8` và `12=4+8`.

**Bài 4 — Bộ nhớ.** Đổi từ `readAllLines` sang `Files.lines(...).toList()` có giải quyết yêu cầu không giữ toàn input không?

**Đáp án:** Không. `Files.lines` là nguồn lazy, nhưng `toList()` lại giữ mọi dòng. Cần terminal xử lý tuần tự hoặc giới hạn số record trong mỗi chunk.

**Bài 5 — CSV lớn bất thường.** Đã giới hạn chunk ở 500 dòng nhưng mỗi dòng có thể dài tới 100 MiB. Đã có cận bộ nhớ đáng tin chưa?

**Đáp án:** Chưa. Cần giới hạn kích thước **mỗi record/field**, số worker, số chunk đồng thời và cả buffer; chunk size chỉ giới hạn số dòng.

**Bài 6 — Ghi tệp dở.** Tại sao không ghi thẳng vào tên output được consumer đọc rồi chờ xử lý xong?

**Đáp án:** Nếu lỗi giữa chừng, consumer có thể thấy dữ liệu chưa đầy đủ. Ghi staging, kiểm tra và publish atomically/manifest giúp phân biệt kết quả hoàn tất với dữ liệu đang xây dựng.

**Bài 7 — Database retry.** Chunk 1 đã commit nhưng producer nhận timeout. Retry có thể gây gì?

**Đáp án:** Có thể nhân bản bản ghi nếu không có unique key/upsert hoặc batch ledger. Timeout không chứng minh commit thất bại; phải thiết kế idempotency.

**Bài 8 — Nhóm và phân trang.** Bạn `GROUP BY` riêng từng chunk rồi xuất các hàng tổng ngay. Vì sao có thể báo sai số tổng một nhóm?

**Đáp án:** Cùng khóa có thể xuất hiện ở nhiều chunk. Phải giữ trạng thái chung, sắp trước rồi quét nhóm hoặc merge tổng bộ phận ở pha thứ hai.

**Bài 9 — Đồng thời.** Mỗi chunk có 5.000 record, hệ thống cho 20 chunk xử lý đồng thời. Chỉ tính 5.000 record cho memory budget có đúng không?

**Đáp án:** Không. Có thể có tới 100.000 record input in-flight, chưa tính output, queue và per-worker buffer. Phải tính theo concurrency và giới hạn byte.

**Bài 10 — Event time.** `2026-11-29T17:00:05+07:00` và `2026-11-29T10:00:05Z` có khác nhóm phút UTC không?

**Đáp án:** Không. Chúng là cùng instant, cùng minuteStartUtc 10:00 UTC. Cần parse offset, không nhóm theo chuỗi gốc.

**Bài 11 — Output trong micro-batch.** Hai micro-batch gửi cùng `eventId` do retry. Việc mỗi micro-batch xử lý theo chunk có tự loại trùng không?

**Đáp án:** Không. Cần dedup theo ID và horizon/offset hoặc idempotent sink, giữ state xuyên các micro-batch phù hợp với replay policy.

**Bài 12 — Tối ưu sai chỗ.** Worker CPU và heap nhàn nhưng database sink thường xuyên chặn ghi. Nên tăng chunk/threads vô hạn không?

**Đáp án:** Không. Cần đo giới hạn/latency của sink, cấu hình batch và retry phù hợp, dùng backpressure để giới hạn backlog; tăng concurrency có thể làm áp lực bộ nhớ và quota tăng.

---

**Ghi nhớ:** **Đọc, biến đổi và ghi theo khối** không chỉ là vòng lặp lấy C dòng rồi xử lý; đó là cách **giới hạn dữ liệu đang sống trong RAM, chuẩn hóa đầu vào, ghi tăng dần và công bố kết quả an toàn**. Chọn chunk size theo đo đạc, giới hạn độ lớn record và số chunk đồng thời. Với group-by, distinct, join, sort, window hoặc CDC, vẫn phải quản lý **trạng thái xuyên chunk** hoặc dùng external sort/partition/merge. Quan trọng nhất, **chunk boundary không phải ranh giới nghiệp vụ hay commit**, và một run chỉ hoàn thành khi dữ liệu đích đã được đối soát và công bố theo hợp đồng.
