# Xây luồng theo lô có điểm tiếp tục và nơi cách ly bản ghi lỗi

Một luồng xử lý dữ liệu theo lô (batch pipeline) thường đọc hàng nghìn đến hàng triệu bản ghi, chuẩn hóa, lọc, biến đổi, kết hợp thông tin tham chiếu rồi ghi kết quả. Với cách làm đơn giản, một lỗi giữa chừng có thể khiến phải chạy lại toàn bộ file; tệ hơn, nếu kết quả đã ghi nhưng chương trình chưa lưu tiến độ, chạy lại có thể tạo bản ghi trùng. Ngược lại, nếu đánh dấu tiến độ trước khi ghi thành công, dữ liệu có thể bị bỏ mất.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **DATA_PROCESSING**. Chúng ta sẽ tự thiết kế một pipeline Java theo lô, dùng **Collections/Stream API** ở bước xử lý phù hợp, có **checkpoint bền vững** để tiếp tục sau sự cố và **quarantine** (nơi cách ly) để giữ riêng bản ghi không hợp lệ. Bài thực hành cũng liên hệ đến giới hạn bộ nhớ, retry, backpressure, chất lượng dữ liệu và cách đối soát kết quả; các nguyên tắc này là nền tảng để chuyển sang streaming hoặc xử lý phân tán.

## 1. Kết quả mong đợi của bài thực hành

Sau khi hoàn thành, người học cần có khả năng:

1. Thiết kế một đơn vị công việc batch nhỏ, có giới hạn số dòng và dung lượng.
2. Phân biệt **lỗi dữ liệu của một bản ghi** với **lỗi hạ tầng của cả batch**.
3. Lưu bản ghi hợp lệ vào sink và bản ghi không hợp lệ vào quarantine.
4. Ghi checkpoint sao cho bản ghi đã được chấp nhận hoặc cách ly bền vững mới được coi là đã xử lý.
5. Khởi động lại từ checkpoint và chứng minh không mất hoặc ghi trùng tác động nghiệp vụ.
6. Đối soát số dòng đọc, số dòng hợp lệ, số dòng lỗi, số dòng đã ghi và số dòng đã xác nhận.

Trong bài này, **checkpoint là số dòng nguồn cuối cùng đã xử lý và commit thành công**, tính từ 1; giá trị 0 nghĩa là chưa commit dòng nào. Đây là quy ước của ví dụ. Với Kafka, offset đã commit thường đại diện cho **vị trí kế tiếp cần đọc**; không được sao chép nguyên quy ước số dòng của ví dụ sang một hệ thống nguồn khác mà không điều chỉnh.

## 2. Bối cảnh: nhập đơn hàng từ file CSV bất biến

Giả sử một job đọc file UTF-8, mỗi dòng có đúng ba cột theo thứ tự:

```text
orderId,region,amountCents
```

File không có header. Để tập trung vào checkpoint/quarantine, định dạng dữ liệu thử dùng dấu phẩy đơn giản, **không hỗ trợ dấu phẩy hoặc ký tự xuống dòng nằm trong trường có dấu nháy**. Với CSV thực tế, cần parser CSV hỗ trợ chuẩn escape/quoted field và giới hạn độ dài trường.

File `orders.csv` mẫu:

```csv
O-001,HN,1200
O-002,HCM,300
O-003,HN,-50
O-004,HCM,700
malformed
O-005,HN,0
```

Quy tắc nghiệp vụ của phiên bản `csv-v1`:

| Quy tắc | Hành vi |
|---|---|
| Có đúng ba cột | Thiếu/thừa cột → `BAD_FIELD_COUNT` |
| `orderId` gồm chữ in hoa, số hoặc dấu `-`, tối đa 32 ký tự | Chuẩn hóa chữ hoa; sai định dạng → `INVALID_ORDER_ID` |
| `region` là `HN` hoặc `HCM` | Chuẩn hóa chữ hoa; ngoài danh mục → `UNKNOWN_REGION` |
| `amountCents` là số nguyên `long` không âm | Không phải số → `INVALID_AMOUNT`; âm → `NEGATIVE_AMOUNT` |
| Một dòng nguồn tương ứng một sự kiện | Khóa kỹ thuật: `(source_id, line_no)` |

Kết quả cần đạt:

| Chỉ số | Giá trị | Giải thích |
|---|---:|---|
| Dòng nguồn | 6 | Bao gồm dòng hợp lệ và không hợp lệ |
| Dòng hợp lệ trong bảng kết quả | 4 | Dòng 1, 2, 4, 6 |
| Dòng được cách ly | 2 | Dòng 3: `NEGATIVE_AMOUNT`; dòng 5: `BAD_FIELD_COUNT` |
| Tổng tiền vùng `HN` | 1.200 | Dòng 1 + dòng 6 |
| Tổng tiền vùng `HCM` | 1.000 | Dòng 2 + dòng 4 |
| Checkpoint cuối | 6 | Mọi dòng 1–6 đã được ghi nhận bền vững |

Giả sử mỗi batch gồm tối đa **3 dòng**, job thực hiện hai giao dịch: batch thứ nhất chứa dòng 1–3, batch thứ hai chứa dòng 4–6.

## 3. Kiến trúc và ranh giới giao dịch

```mermaid
flowchart TD
    A[File nguồn bất biến + checksum] --> B[Reader có giới hạn]
    B --> C[Batch tối đa 3 dòng]
    C --> D[Chuẩn hóa / Validate]
    D -->|Hợp lệ| E[accepted_orders]
    D -->|Lỗi dữ liệu| F[quarantined_rows]
    E --> G[COMMIT cùng checkpoint]
    F --> G
    G --> H[batch_progress.last_line]
    H --> I{Còn dòng mới?}
    I -->|Có| B
    I -->|Hết| J[Đối soát & báo cáo]
```

Nguyên tắc quan trọng nhất: **ghi bản ghi hợp lệ, ghi bản ghi lỗi và cập nhật checkpoint phải có quan hệ commit rõ ràng**. Trong bản thực hành, ba loại dữ liệu nằm trong **cùng một database có giao dịch ACID**. Mỗi batch được xử lý trong một transaction: hoặc tất cả thay đổi và checkpoint cùng commit, hoặc tất cả cùng rollback.

Một cấu hình khác lưu output ở database nhưng checkpoint ở file hoặc broker bên ngoài **không tự nhiên có giao dịch chung**. Khi đó phải áp dụng khóa idempotency, bảng dedup, transactional outbox hoặc giao thức tương ứng; không được tuyên bố “exactly once” chỉ vì đặt lệnh ghi trước lệnh xác nhận.

### Định danh ổn định của nguồn

Mỗi lần nhập dùng một `source_id` xác định **một phiên bản dữ liệu bất biến**, ví dụ `orders-2026-11-29-v1`. Chương trình lưu thêm:

- `source_hash`: SHA-256 của nội dung file nguồn đã được đưa vào vùng staging bất biến.
- `parser_version`: phiên bản quy tắc chuẩn hóa/kiểm tra, chẳng hạn `csv-v1`.
- `last_line`: số dòng cuối đã commit, ban đầu bằng 0.

Khi resume, chương trình phải so sánh hash và phiên bản parser với metadata ở checkpoint. Nếu file nguồn bị thay thế hoặc quy tắc parse thay đổi, phải dừng và quyết định chiến lược chạy lại/migration; **không tiếp tục từ cùng số dòng trên một nguồn khác**.

Việc đọc checksum **trước khi chạy** không chống được file bị sửa đồng thời sau lúc kiểm tra. Bài thực hành giả định file đã được chuyển vào vùng staging chỉ đọc hoặc object storage có version ID được pin; không để một tác nhân khác thay đổi file khi job đang chạy.

## 4. Thiết kế lưu trữ kết quả, quarantine và checkpoint

Ví dụ dùng PostgreSQL. Ba bảng tối thiểu:

```sql
CREATE TABLE batch_progress (
    source_id      text PRIMARY KEY,
    source_hash    text NOT NULL,
    parser_version text NOT NULL,
    last_line      bigint NOT NULL DEFAULT 0 CHECK (last_line >= 0),
    updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE accepted_orders (
    source_id    text NOT NULL,
    line_no      bigint NOT NULL CHECK (line_no > 0),
    order_id     text NOT NULL,
    region       text NOT NULL,
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0),
    PRIMARY KEY (source_id, line_no)
);

CREATE TABLE quarantined_rows (
    source_id   text NOT NULL,
    line_no     bigint NOT NULL CHECK (line_no > 0),
    reason_code text NOT NULL,
    raw_line    text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_id, line_no)
);
```

Khóa `(source_id, line_no)` giúp phát hiện một dòng nguồn bị ghi lại. Với bài toán này, một dòng nguồn là một sự kiện riêng, kể cả khi `orderId` trùng nhau. Nếu nghiệp vụ quy định mỗi `orderId` phải xuất hiện đúng một lần trên **toàn bộ nguồn**, cần bổ sung kiểm tra trùng nghiệp vụ và quy tắc xử lý riêng; không nên mặc định chọn một dòng rồi bỏ dòng khác.

**Quarantine vẫn là dữ liệu thật.** `raw_line` có thể chứa thông tin cá nhân hoặc dữ liệu tài chính. Bảng này cần phân quyền đọc chặt, mã hóa khi lưu/truyền, thời gian giữ hữu hạn, audit truy cập và quy trình sửa rồi nạp lại được kiểm soát. Không in `raw_line` ra log hoặc gửi sang hệ thống metric/trace. Nếu việc lưu raw bị cấm, thay bằng tham chiếu đến đối tượng nguồn được bảo vệ và lý do lỗi, nhưng phải bảo đảm vẫn đủ khả năng xử lý lại.

### Vì sao lỗi dữ liệu đi vào quarantine còn lỗi hệ thống thì rollback?

| Tình huống | Phân loại | Hành vi |
|---|---|---|
| Dòng thiếu cột, vùng không hợp lệ, số âm | Lỗi dữ liệu xác định được | Ghi một bản vào quarantine cùng transaction với checkpoint |
| Mất kết nối database, transaction timeout | Lỗi hạ tầng tạm thời | Rollback, giữ checkpoint cũ, retry có backoff |
| Đọc file bị lỗi I/O hoặc file đã thay đổi | Lỗi nguồn/job | Dừng job, không xác nhận phần chưa commit |
| Bất biến/checkpoint không khớp | Lỗi điều phối hoặc chạy trùng | Dừng worker hiện tại, tải lại trạng thái chính xác |
| Bug logic, `NullPointerException` ngoài dự kiến | Lỗi chương trình | Báo lỗi và rollback; không đưa bừa vào quarantine |

Nếu bắt mọi `Exception` rồi phân loại thành “dòng lỗi”, hệ thống có thể âm thầm bỏ mất dữ liệu khi database hoặc code gặp sự cố. **Chỉ lỗi validation có mã đã biết** được chuyển vào quarantine tự động.

## 5. Xây thuật toán theo batch có kích thước hữu hạn

Quy trình mỗi lần chạy:

1. Đọc metadata nguồn và xác minh nguồn bất biến cùng checksum.
2. Khởi tạo trạng thái `batch_progress` nếu chưa có, hoặc đọc checkpoint nếu đã từng chạy.
3. Mở file nguồn, quét lần lượt các dòng; bỏ qua những dòng có `line_no <= last_line`.
4. Đưa các dòng chưa xử lý vào `List<RawRow>` tối đa `BATCH_SIZE`.
5. Đối với mỗi batch, mở transaction, **khóa hàng checkpoint** và xác minh checkpoint vẫn bằng mốc worker đã đọc.
6. Parse/validate từng dòng. Ghi vào `accepted_orders` hoặc `quarantined_rows`. Không ghi kết quả bên ngoài transaction.
7. Cập nhật `last_line` thành dòng cuối batch rồi `COMMIT`; sau khi commit thành công mới giải phóng batch và tiếp tục.
8. Khi hết file, flush batch cuối cùng, đối soát số dòng và kết quả nghiệp vụ.

```mermaid
sequenceDiagram
    participant R as Reader
    participant W as Worker
    participant DB as Database
    R->>W: Batch dòng 1..3
    W->>DB: BEGIN + SELECT progress FOR UPDATE
    W->>DB: INSERT accepted dòng 1,2
    W->>DB: INSERT quarantine dòng 3
    W->>DB: UPDATE checkpoint = 3
    W->>DB: COMMIT
    DB-->>W: Thành công bền vững
    Note over W: Chỉ lúc này tiến sang batch sau
    R->>W: Batch dòng 4..6
    W->>DB: BEGIN + write + checkpoint=6 + COMMIT
```

Nếu worker chết **trước COMMIT**, database rollback cả hai bảng đích lẫn checkpoint của batch. Nếu chết **sau COMMIT nhưng trước khi nhận phản hồi**, trạng thái ở database có thể đã hoàn tất; khi restart, worker **đọc lại checkpoint từ database** để quyết định có cần phát lại hay không, không tin vào một biến `boolean` của tiến trình cũ.

## 6. Java 17: reader, validate và chia batch

Đoạn mã dưới đây là lõi xử lý, dùng JDK 17 và một adapter `BatchStore` thực hiện giao dịch ở phần tiếp theo. Đầu vào thử được giới hạn: tối đa 8 MiB/file, 1.024 đơn vị ký tự UTF-16 trên mỗi dòng và 3 dòng/batch. Các giới hạn cần điều chỉnh sau khi đo tải thực tế.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class BatchImport {
    private static final long MAX_FILE_BYTES = 8L * 1024 * 1024;
    private static final int MAX_LINE_CHARS = 1024;
    private static final int BATCH_SIZE = 3;

    public record Job(
            String sourceId,
            String sourceHash,
            String parserVersion) {}

    public record RawRow(long lineNo, String raw) {}

    public record Order(
            String orderId,
            String region,
            long amountCents) {}

    public static final class BadRow extends Exception {
        private final String reasonCode;
        BadRow(String reasonCode) {
            super(reasonCode);
            this.reasonCode = reasonCode;
        }
        public String reasonCode() { return reasonCode; }
    }

    public interface BatchStore {
        long loadOrCreateCheckpoint(Job job) throws SQLException;
        void commitChunk(
                Job job,
                long expectedPreviousLine,
                List<RawRow> rows) throws SQLException;
    }

    public static Order parse(String raw) throws BadRow {
        String[] columns = raw.split(",", -1);
        if (columns.length != 3) {
            throw new BadRow("BAD_FIELD_COUNT");
        }
        String id = columns[0].trim().toUpperCase(Locale.ROOT);
        String region = columns[1].trim().toUpperCase(Locale.ROOT);

        if (!id.matches("[A-Z0-9-]{1,32}")) {
            throw new BadRow("INVALID_ORDER_ID");
        }
        if (!region.equals("HN") && !region.equals("HCM")) {
            throw new BadRow("UNKNOWN_REGION");
        }

        final long amount;
        try {
            amount = Long.parseLong(columns[2].trim());
        } catch (NumberFormatException ex) {
            throw new BadRow("INVALID_AMOUNT");
        }
        if (amount < 0) {
            throw new BadRow("NEGATIVE_AMOUNT");
        }
        return new Order(id, region, amount);
    }

    // Một dòng vật lý, kết thúc bằng LF; chấp nhận CRLF.
    // Ví dụ CSV này không hỗ trợ newline nằm trong quoted field.
    private static String readLimitedLine(
            BufferedReader reader, int maxChars) throws IOException {
        StringBuilder text = new StringBuilder(128);
        int ch;
        while ((ch = reader.read()) != -1) {
            if (ch == '\n') {
                return normalizedLine(text, maxChars);
            }
            if (text.length() >= maxChars + 1) {
                throw new IOException("LINE_TOO_LONG");
            }
            text.append((char) ch);
        }
        return text.length() == 0 ? null : normalizedLine(text, maxChars);
    }

    private static String normalizedLine(
            StringBuilder text, int maxChars) throws IOException {
        int n = text.length();
        if (n > 0 && text.charAt(n - 1) == '\r') {
            text.setLength(n - 1);
        }
        if (text.length() > maxChars) {
            throw new IOException("LINE_TOO_LONG");
        }
        return text.toString();
    }

    // Xác nhận đúng snapshot đã được đăng ký trong checkpoint;
    // không giữ toàn bộ nội dung file trong heap.
    private static String sourceSha256(Path input) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
        try (var stream = Files.newInputStream(input)) {
            byte[] buffer = new byte[8192];
            long totalBytes = 0;
            int n;
            while ((n = stream.read(buffer)) != -1) {
                if (n > MAX_FILE_BYTES - totalBytes) {
                    throw new IOException("SOURCE_FILE_TOO_LARGE");
                }
                totalBytes += n;
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void run(
            Path input, Job job, BatchStore store)
            throws IOException, SQLException {
        Objects.requireNonNull(input);
        Objects.requireNonNull(job);
        Objects.requireNonNull(store);

        // File phải là snapshot bất biến, đăng ký từ trước cùng hash.
        if (Files.size(input) > MAX_FILE_BYTES) {
            throw new IOException("SOURCE_FILE_TOO_LARGE");
        }
        if (!sourceSha256(input).equalsIgnoreCase(job.sourceHash())) {
            throw new IOException("SOURCE_HASH_MISMATCH");
        }

        long checkpoint = store.loadOrCreateCheckpoint(job);
        long initialCheckpoint = checkpoint;
        long lineNo = 0;
        List<RawRow> chunk = new ArrayList<>(BATCH_SIZE);

        try (BufferedReader reader =
                     Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = readLimitedLine(reader, MAX_LINE_CHARS)) != null) {
                lineNo++;
                if (lineNo <= checkpoint) continue;

                chunk.add(new RawRow(lineNo, line));
                if (chunk.size() == BATCH_SIZE) {
                    store.commitChunk(job, checkpoint, List.copyOf(chunk));
                    checkpoint = lineNo; // Chỉ sau khi commit trả về thành công.
                    chunk.clear();
                }
            }
        }

        if (lineNo < initialCheckpoint) {
            throw new IOException("CHECKPOINT_BEYOND_END_OF_FILE");
        }
        if (!chunk.isEmpty()) {
            store.commitChunk(job, checkpoint, List.copyOf(chunk));
        }
    }
}
```

**Giới hạn của lớp reader:** ví dụ tính SHA-256 bằng cách đọc tuần tự một lần trước khi chạy, rồi mở file lần nữa để xử lý. Cách này phát hiện file không khớp với hash đã đăng ký nhưng vẫn cần **snapshot nguồn bất biến** để tránh thay đổi giữa hai lượt đọc. Với dữ liệu nén, bổ sung giới hạn byte sau giải nén và giới hạn của parser. `readLimitedLine` chặn độ dài theo đơn vị ký tự Java; CSV thực tế cần parser hỗ trợ quote và giới hạn kích thước ngay trong parser.

Trong ví dụ, reader mở file từ đầu và bỏ qua các dòng đã checkpoint. Cách này đơn giản nhưng lần resume muộn vẫn mất thời gian quét lại `O(last_line)`. Với file rất lớn, có thể lưu thêm **byte offset tại ranh giới bản ghi** hoặc manifest chunk bất biến; phải kiểm chứng offset thuộc đúng phiên bản nguồn và không cắt giữa ký tự UTF-8 hay bản ghi CSV đa dòng.

`List.copyOf(chunk)` tạo danh sách không thể thay đổi cấu trúc để truyền cho store; batch có số phần tử nhỏ và hữu hạn. Đây là bản sao có chủ đích để giữ quyền sở hữu dữ liệu trong lúc commit. Nếu store luôn xử lý đồng bộ và không giữ tham chiếu, có thể dùng phương án khác sau khi đo hiệu năng, nhưng không để danh sách bị xóa trước khi transaction hoàn tất.

## 7. JDBC và PostgreSQL: commit dữ liệu, quarantine, checkpoint cùng lúc

Adapter dưới đây minh họa phần quan trọng nhất của phương án: **một transaction cho cả batch**. Để dễ theo dõi, phần SQL được ghi trực tiếp trong mã; ứng dụng thực nên tách cấu hình kết nối, migration, retry và metric.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Objects;

public final class JdbcBatchStore implements BatchImport.BatchStore {
    private final DataSource dataSource;

    public JdbcBatchStore(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    @Override
    public long loadOrCreateCheckpoint(BatchImport.Job job)
            throws SQLException {
        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                try (PreparedStatement init = db.prepareStatement(
                        "INSERT INTO batch_progress " +
                        "(source_id, source_hash, parser_version, last_line) " +
                        "VALUES (?, ?, ?, 0) " +
                        "ON CONFLICT (source_id) DO NOTHING")) {
                    init.setString(1, job.sourceId());
                    init.setString(2, job.sourceHash());
                    init.setString(3, job.parserVersion());
                    init.executeUpdate();
                }
                long checkpoint = readCheckpoint(db, job, false);
                db.commit();
                return checkpoint;
            } catch (SQLException | RuntimeException ex) {
                db.rollback();
                throw ex;
            }
        }
    }

    private static long readCheckpoint(
            Connection db, BatchImport.Job job, boolean lock)
            throws SQLException {
        String sql = "SELECT source_hash, parser_version, last_line " +
                "FROM batch_progress WHERE source_id = ?" +
                (lock ? " FOR UPDATE" : "");

        try (PreparedStatement stmt = db.prepareStatement(sql)) {
            stmt.setString(1, job.sourceId());
            try (ResultSet rs = stmt.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException("Missing checkpoint");
                }
                if (!job.sourceHash().equals(rs.getString("source_hash"))
                        || !job.parserVersion().equals(
                                rs.getString("parser_version"))) {
                    throw new IllegalStateException(
                            "Source or parser version changed");
                }
                return rs.getLong("last_line");
            }
        }
    }

    @Override
    public void commitChunk(
            BatchImport.Job job, long expectedPreviousLine,
            List<BatchImport.RawRow> rows) throws SQLException {
        if (rows.isEmpty()) return;

        long nextLine = expectedPreviousLine;
        for (var row : rows) {
            if (row.lineNo() != ++nextLine) {
                throw new IllegalArgumentException("Non-contiguous chunk");
            }
        }

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                // Chặn hai worker cùng tiến một source.
                long stored = readCheckpoint(db, job, true);
                if (stored != expectedPreviousLine) {
                    throw new IllegalStateException("Stale checkpoint");
                }

                try (PreparedStatement accepted = db.prepareStatement(
                        "INSERT INTO accepted_orders " +
                        "(source_id, line_no, order_id, region, amount_cents) " +
                        "VALUES (?, ?, ?, ?, ?) " +
                        "ON CONFLICT (source_id, line_no) DO NOTHING");
                     PreparedStatement quarantined = db.prepareStatement(
                        "INSERT INTO quarantined_rows " +
                        "(source_id, line_no, reason_code, raw_line) " +
                        "VALUES (?, ?, ?, ?) " +
                        "ON CONFLICT (source_id, line_no) DO NOTHING")) {

                    for (var row : rows) {
                        try {
                            BatchImport.Order order =
                                    BatchImport.parse(row.raw());
                            accepted.setString(1, job.sourceId());
                            accepted.setLong(2, row.lineNo());
                            accepted.setString(3, order.orderId());
                            accepted.setString(4, order.region());
                            accepted.setLong(5, order.amountCents());
                            accepted.executeUpdate();
                        } catch (BatchImport.BadRow validation) {
                            quarantined.setString(1, job.sourceId());
                            quarantined.setLong(2, row.lineNo());
                            quarantined.setString(3, validation.reasonCode());
                            quarantined.setString(4, row.raw());
                            quarantined.executeUpdate();
                        }
                    }
                }

                try (PreparedStatement progress = db.prepareStatement(
                        "UPDATE batch_progress SET last_line = ?, " +
                        "updated_at = now() " +
                        "WHERE source_id = ? AND last_line = ?")) {
                    progress.setLong(1, nextLine);
                    progress.setString(2, job.sourceId());
                    progress.setLong(3, expectedPreviousLine);
                    if (progress.executeUpdate() != 1) {
                        throw new IllegalStateException("Progress conflict");
                    }
                }
                db.commit();
            } catch (SQLException | RuntimeException ex) {
                db.rollback();
                throw ex;
            }
        }
    }
}
```

Phần mã này dựa trên `DataSource` được cấu hình từ bên ngoài và ba bảng SQL đã tạo. Một chương trình ứng dụng sẽ tạo `Job(sourceId, sourceHash, "csv-v1")`, `JdbcBatchStore(dataSource)` rồi gọi `BatchImport.run(path, job, store)`.

Để xác định `sourceHash`, có thể tính SHA-256 khi đưa file vào staging bất biến bằng `MessageDigest` và lưu giá trị đó cùng metadata công việc. Khi restart, cần tính/đối chiếu lại hash của snapshot hoặc xác thực version ID bất biến của object storage **trước** khi tiếp tục. Không tạo `source_id` mới cho mỗi lần retry cùng một nguồn.

**Các chi tiết quan trọng:**

- `SELECT ... FOR UPDATE` khóa hàng tiến độ trong transaction. Nếu hai worker cùng chạy một `source_id`, worker thứ hai phải kiểm tra checkpoint mới sau khi có khóa, rồi dừng nếu trạng thái không còn khớp.
- `ON CONFLICT DO NOTHING` là lớp phòng vệ với khóa kỹ thuật; tính đúng đắn chính dựa trên **nguồn bất biến + cùng giao dịch + checkpoint có khóa**. Nếu có yêu cầu phát hiện dữ liệu không nhất quán khi trùng key, có thể kiểm tra thêm nội dung và báo lỗi thay vì bỏ qua.
- `COMMIT` thất bại hoặc kết nối bị ngắt đúng lúc commit tạo ra kết quả **không chắc chắn từ phía client**. Không lập tức coi mọi transaction đã rollback; khi restart, hãy đọc checkpoint bền vững và kiểm tra kết quả.
- Một lần chạy thất bại vì `SQLException` **không được đưa dòng đó vào quarantine**. Toàn bộ batch rollback, giữ lại khả năng retry.
- Bộ mã lỗi validation phải ổn định và được kiểm soát. Không nhét stack trace, toàn bộ exception hoặc dữ liệu nhạy cảm vào log; `raw_line` chỉ được lưu ở quarantine theo quyền truy cập riêng.
- Mã JDBC minh họa không bao gồm timeout truy vấn, connection pool, metric, cancellation, quản trị khóa hoặc retry có backoff. Đây là phần phải bổ sung trong ứng dụng production.

**Giới hạn phạm vi atomicity:** ở thiết kế này, ba bảng đều thuộc một database. Nếu output còn gửi email, HTTP request, message broker hoặc file bên ngoài, các tác động đó **không nằm trong cùng transaction JDBC**. Hãy dùng outbox hoặc API hỗ trợ idempotency key khi cần, và kiểm thử thêm cửa sổ lỗi giữa hai hệ thống.

## 8. Theo dõi tiến độ và đối soát bằng SQL

Sau khi chạy xong file mẫu, dùng các truy vấn sau để kiểm tra trạng thái:

```sql
-- Checkpoint cho một nguồn bất biến.
SELECT source_id, source_hash, parser_version, last_line
FROM batch_progress
WHERE source_id = :source_id;

-- Bản ghi hợp lệ theo vùng.
SELECT region, COUNT(*) AS row_count,
       SUM(amount_cents) AS total_amount_cents
FROM accepted_orders
WHERE source_id = :source_id
GROUP BY region
ORDER BY region;

-- Bản ghi bị cách ly, chỉ lấy metadata an toàn.
SELECT line_no, reason_code
FROM quarantined_rows
WHERE source_id = :source_id
ORDER BY line_no;

-- Số dòng đã được ghi nhận ở cả hai nhánh.
SELECT
    (SELECT COUNT(*) FROM accepted_orders
     WHERE source_id = :source_id) AS valid_rows,
    (SELECT COUNT(*) FROM quarantined_rows
     WHERE source_id = :source_id) AS quarantined_rows;
```

Các placeholder `:source_id` mang tính minh họa; với JDBC `PreparedStatement` cần dùng dấu `?` và truyền tham số tương ứng. Không nối trực tiếp định danh nguồn vào chuỗi SQL.

Với file mẫu, kết quả cuối:

```text
batch_progress.last_line = 6

accepted_orders  = 4
quarantined_rows = 2

quarantine:
  line 3 -> NEGATIVE_AMOUNT
  line 5 -> BAD_FIELD_COUNT

aggregate:
  HN  -> 1200
  HCM -> 1000
```

Bất biến đếm dòng sau khi hoàn tất nguồn:

\[
\text{validRows} + \text{quarantinedRows}
= \text{lastLine} = 6
\]

Đối với một file trống, các số bằng 0. Bất biến này có ý nghĩa trong ví dụ vì **mỗi dòng được phân loại đúng một lần** và không có dòng nào bị cố ý loại khỏi cả hai nhánh. Với pipeline có bước `filter` bỏ qua dữ liệu hợp lệ theo quy tắc, cần thêm nhóm `filteredRows` hoặc một loại trạng thái đã xử lý khác để đối soát:

\[
\text{inputRows} =
\text{acceptedRows} + \text{quarantinedRows} + \text{filteredRows}
\]

Trong triển khai thật, kiểm tra luôn tính **đầy đủ theo danh tính dòng**, không chỉ so sánh tổng số đếm. Hai bảng có thể vô tình chứa cùng một `(source_id, line_no)` và thiếu một dòng khác nhưng tổng số vẫn đúng. Có thể dùng một bảng trạng thái duy nhất với ràng buộc một dòng một trạng thái, hoặc truy vấn phát hiện ID trùng/gap, rồi bổ sung constraint/kiểm thử.

## 9. Thử nghiệm lỗi giữa ghi kết quả và checkpoint

Để chứng minh checkpoint có tác dụng, phải **tiêm lỗi** ở ranh giới giao dịch và chạy lại bằng một worker mới. Không đủ nếu chỉ nhìn log “Đã ghi 3 bản ghi”.

### Ma trận lỗi bắt buộc

| Điểm lỗi | Trạng thái bền vững sau lỗi | Điều cần xảy ra khi restart |
|---|---|---|
| Trước khi mở transaction đầu | Chưa có kết quả, checkpoint 0 | Đọc lại từ dòng 1 |
| Sau khi insert dòng 1–3, **trước COMMIT** | Transaction rollback; checkpoint vẫn 0 | Xử lý lại 1–3, không để bản ghi mồ côi |
| **Sau COMMIT batch 1**, trước khi worker nhận xác nhận | Kết quả dòng 1–3 và checkpoint 3 đã bền vững | Đọc checkpoint 3 và bắt đầu từ dòng 4 |
| Giữa lúc ghi batch 2, trước COMMIT | Batch 1 đã commit, batch 2 rollback; checkpoint 3 | Chạy lại 4–6 |
| Sau COMMIT batch 2 | Tất cả kết quả và checkpoint 6 đã bền vững | Chạy lại trở thành no-op |
| Lỗi kết nối khi nhận phản hồi COMMIT | Client chưa biết commit thành công hay không | Truy vấn checkpoint trạng thái mới, sau đó quyết định phát lại |
| Hai worker đồng thời xử lý cùng source | Chỉ một worker được tiến checkpoint | Worker còn lại gặp stale checkpoint và dừng/reload |
| Parser từ chối dòng lỗi | Quarantine được commit cùng checkpoint | Dòng lỗi không làm kẹt job, không mất bằng chứng |

Với batch 1, một transaction hợp lệ **không bao giờ** để lộ trạng thái đã commit chỉ có `accepted_orders` nhưng thiếu `quarantined_rows` hoặc thiếu cập nhật checkpoint. Test integration nên truy vấn từ **kết nối khác** sau khi process chết để xem dữ liệu thực sự bền vững.

### Cách đặt điểm lỗi chính xác

Đừng tiêm lỗi bằng `Thread.sleep()` rồi hi vọng chương trình dừng đúng lúc. Thêm **fault hook chỉ trong môi trường test** tại các mốc:

```text
BEFORE_TRANSACTION
AFTER_FIRST_INSERT
AFTER_ALL_INSERTS_BEFORE_CHECKPOINT
AFTER_CHECKPOINT_UPDATE_BEFORE_COMMIT
AFTER_DATABASE_COMMIT_BEFORE_RETURN
```

Các hook nằm trong adapter transaction; test có thể kích hoạt ngoại lệ, đóng kết nối hoặc kết thúc process ở đúng mốc. Khi chỉ ném exception trong JVM, phần mã `catch` sẽ rollback, phù hợp để kiểm tra logic; muốn kiểm tra **crash thực sự**, phải khởi động tiến trình con, dừng nó và quan sát database độc lập. Cần có cả tình huống phản hồi commit bị mất, vì thời điểm đó không thể suy ra kết quả transaction từ ngoại lệ.

## 10. Bộ kiểm thử Java cho parser và đối soát

Ví dụ JUnit 5 kiểm tra tính đúng của phân loại. Đây là mã mẫu để đưa vào dự án kiểm thử; bài thực hành chưa chạy bộ test thật trong môi trường này.

```java
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class BatchImportTest {
    @Test
    void acceptsValidRowsAndNormalizesIdentifiers() throws Exception {
        BatchImport.Order a = BatchImport.parse("o-001,hn,1200");
        assertEquals("O-001", a.orderId());
        assertEquals("HN", a.region());
        assertEquals(1200, a.amountCents());

        BatchImport.Order zero = BatchImport.parse("O-005,HN,0");
        assertEquals(0, zero.amountCents());
    }

    @Test
    void classifiesOnlyKnownDataErrorsAsBadRows() {
        BatchImport.BadRow negative = assertThrows(
                BatchImport.BadRow.class,
                () -> BatchImport.parse("O-003,HN,-50"));
        assertEquals("NEGATIVE_AMOUNT", negative.reasonCode());

        BatchImport.BadRow malformed = assertThrows(
                BatchImport.BadRow.class,
                () -> BatchImport.parse("malformed"));
        assertEquals("BAD_FIELD_COUNT", malformed.reasonCode());

        BatchImport.BadRow badRegion = assertThrows(
                BatchImport.BadRow.class,
                () -> BatchImport.parse("O-004,UNKNOWN,5"));
        assertEquals("UNKNOWN_REGION", badRegion.reasonCode());
    }

    @Test
    void exampleCountsAndRevenueMatchExpectations() throws Exception {
        List<String> lines = List.of(
                "O-001,HN,1200",
                "O-002,HCM,300",
                "O-003,HN,-50",
                "O-004,HCM,700",
                "malformed",
                "O-005,HN,0");

        long valid = 0;
        long invalid = 0;
        long hn = 0;
        long hcm = 0;
        for (String line : lines) {
            try {
                var order = BatchImport.parse(line);
                valid++;
                if (order.region().equals("HN")) hn += order.amountCents();
                if (order.region().equals("HCM")) hcm += order.amountCents();
            } catch (BatchImport.BadRow expected) {
                invalid++;
            }
        }

        assertEquals(4, valid);
        assertEquals(2, invalid);
        assertEquals(1200, hn);
        assertEquals(1000, hcm);
        assertEquals(6, valid + invalid);
    }
}
```

**Phạm vi của các unit test trên:** chúng kiểm tra parser và số liệu mong đợi, **không** tự chứng minh transaction hay khả năng restart. Bài kiểm tra hoàn chỉnh cần có thêm integration test với PostgreSQL và test harness điều khiển điểm lỗi, đảm bảo checkpoint và hai nhánh dữ liệu có cùng ranh giới commit.

### Kịch bản integration test đề xuất

1. Tạo database test sạch, chạy schema, chuẩn bị file nguồn mẫu bất biến và hash tương ứng.
2. Chạy pipeline với `BATCH_SIZE=3` và fault hook `AFTER_DATABASE_COMMIT_BEFORE_RETURN` ở batch 1. Xác nhận từ một connection khác: checkpoint là 3, accepted 2 dòng, quarantine 1 dòng.
3. Khởi động worker mới với **cùng source ID/hash/parser version**, chạy tới EOF. Xác nhận checkpoint 6, accepted 4, quarantine 2 và tổng đúng.
4. Chạy lại lần thứ ba. Xác nhận tất cả kết quả, số lượng và checkpoint **không đổi**.
5. Tiêm lỗi ở `AFTER_ALL_INSERTS_BEFORE_CHECKPOINT` của batch 2. Xác nhận các insert của batch 2 không xuất hiện sau rollback; restart lại phải phục hồi đúng.
6. Sửa file nguồn nhưng giữ source ID: job phải từ chối do hash/version không khớp, không âm thầm bỏ qua những dòng đã checkpoint.
7. Chạy hai worker trên cùng source và gây tranh chấp checkpoint. Xác nhận không tiến lệch và không ghi đôi hiệu ứng.

Điều kiện “test pass” cần kiểm tra trạng thái **sau restart** và **sau một lần chạy lại nữa**, không chỉ kiểm tra rằng worker bị dừng thành công.

## 11. Vận hành an toàn: batch size, retry và quan sát

Đầu tiên chọn batch size dựa trên thực nghiệm, chẳng hạn 500–2.000 bản ghi cho workload thực, rồi đo: thời gian transaction, bộ nhớ đỉnh, throughput, số connection, độ trễ checkpoint và chi phí replay. Giá trị 3 trong bài chỉ để dễ đặt điểm lỗi và đối soát.

| Thành phần | Giới hạn/cơ chế | Lý do |
|---|---|---|
| Reader | Giới hạn byte/file, ký tự/dòng, parser hợp lệ | Tránh cạn bộ nhớ khi gặp đầu vào xấu |
| Batch buffer | Số dòng/byte tối đa | Không giữ toàn bộ file trong RAM |
| Database write | Transaction timeout, connection pool, batch hợp lý | Tránh khóa dài và tăng tải đột biến |
| Retry | Số lần, exponential backoff + jitter | Tránh retry storm khi sink lỗi |
| Quarantine | Phân quyền, TTL, dung lượng/tenant, audit truy cập | Bảo vệ dữ liệu lỗi và kiểm soát chi phí |
| Checkpoint | Khóa và compare-and-set | Tránh hai worker tiến cùng source |
| Observability | Log mã lỗi, metric theo loại, trace theo stage | Chẩn đoán mà không lộ payload |

Nếu một nguồn có nhiều bản ghi lỗi liên tục, quarantine có thể tăng rất nhanh. Cần quota, báo động và chính sách tạm dừng/quarantine file hoặc job khi vượt ngưỡng; không bỏ qua bản ghi lỗi rồi vẫn xác nhận tiến độ một cách âm thầm.

### Tên tín hiệu giám sát và ngữ nghĩa

| Tín hiệu | Định nghĩa | Gợi ý cảnh báo |
|---|---|---|
| `batch_input_rows_total` | Số dòng được worker thử đọc, có thể tăng lại sau retry | Throughput giảm bất thường |
| `batch_committed_rows_total` | Số dòng của batch đã commit được instrumentation ghi nhận | Không khớp đối soát DB kéo dài |
| `batch_quarantined_rows_total` | Số dòng lỗi theo mã, theo chính sách đếm đã định | Tỉ lệ lỗi vượt ngưỡng |
| `batch_checkpoint_line` | Checkpoint bền vững hiện tại của một nguồn | Đứng yên quá lâu trong khi còn input |
| `batch_commit_duration_seconds` | Histogram thời gian giao dịch | p95/p99 tăng |
| `batch_retry_total` | Số lần retry do lỗi tạm thời | Retry bùng phát |

Không thêm `source_id`, `order_id` hay `line_no` của từng dòng làm nhãn metric nếu số giá trị không giới hạn; dùng nhãn `pipeline`, `stage`, `outcome` và `reason_code` thuộc danh mục đã duyệt. Log có thể chứa `source_id` và số dòng khi đã được phân quyền phù hợp, nhưng tránh ghi `raw_line`.

Khi cần trace, tạo span theo **batch hoặc stage** (`read`, `validate`, `write`, `checkpoint`), không nhất thiết một span cho từng dòng. Với retry, giữ cùng `run_id` cho đơn vị công việc và tạo `attempt_id` mới, giúp điều tra mà không thay đổi khóa dedup.

### Chuyển từ bài thực hành sang streaming/phân tán

Pipeline file trong bài có thứ tự dòng cố định. Khi chuyển sang Kafka/streaming:

- Checkpoint thường là offset **theo partition**; tiến độ chỉ được xác nhận qua các bản ghi liên tiếp đã có kết quả bền vững. Xử lý song song có thể hoàn thành ngoài thứ tự.
- Quarantine (hoặc DLQ) cần một định danh sự kiện ổn định và chính sách ghi bền vững trước khi xác nhận tiến độ; bản thân DLQ cũng có nguy cơ gửi trùng khi retry.
- Với join/window, ngoài offset còn có **state**, watermark và dữ liệu đến muộn. Phục hồi state phải nhất quán với kết quả output đã công bố.
- Nhiều worker cần cơ chế sở hữu partition, fencing hoặc checkpoint compare-and-set để tránh worker cũ ghi muộn.
- Nếu sink, DLQ và checkpoint nằm ở các hệ thống khác nhau, giao dịch JDBC không còn bao phủ tất cả. Khi đó cần thiết kế lại điều kiện commit và idempotency end-to-end.

Những điểm này không làm thay đổi nguyên tắc cơ bản: **tiến độ phải phản ánh kết quả đã xử lý bền vững theo một hợp đồng cụ thể**, và replay phải có cách nhận diện tác động đã hoàn tất.

## 12. Bài tập mở rộng

Sau khi hoàn thành phiên bản cơ bản, nâng cấp pipeline theo từng mức:

1. **Có bước lọc hợp lệ:** bỏ qua các đơn hàng có `amountCents=0` theo quy tắc nghiệp vụ, nhưng vẫn ghi trạng thái `filtered` để đối soát mọi dòng.
2. **Có join danh mục:** thêm bảng tham chiếu vùng hoặc sản phẩm, xác định điều gì xảy ra khi khóa join không tồn tại; phân biệt lỗi dữ liệu với lỗi dịch vụ dimension.
3. **Có kiểm tra trùng nghiệp vụ:** hai dòng khác nhau cùng `orderId` nhưng khác số tiền; định nghĩa chính sách chọn, từ chối hoặc quarantine, và đưa vào kiểm thử.
4. **Có nơi cách ly ngoài database:** chuyển raw lỗi tới một kho có kiểm soát. Thiết kế outbox/dedup để bản ghi lỗi không bị mất khi crash giữa ghi DB và gửi quarantine.
5. **Có resume nhanh:** lưu byte offset hoặc manifest chunk để không cần quét lại các dòng cũ, nhưng vẫn bảo đảm offset gắn với source version và parser record boundary.
6. **Có nhiều file cùng job:** lưu checkpoint theo từng nguồn, tổng hợp báo cáo khi mọi file hoàn tất, định nghĩa chính sách đối soát khi một file lỗi.

**Tiêu chí hoàn thành bài thực hành:** chạy lần đầu cho kết quả 4 dòng hợp lệ, 2 dòng quarantine, tổng `HN=1200` và `HCM=1000`, checkpoint 6; sau các điểm crash và restart, kết quả cuối vẫn như vậy; source/parser khác bị từ chối resume; lỗi hạ tầng không bị biến thành lỗi dữ liệu; buffer và quarantine được quản lý tài nguyên; log và metric đủ để tìm nguyên nhân nhưng không làm lộ nội dung nhạy cảm.
