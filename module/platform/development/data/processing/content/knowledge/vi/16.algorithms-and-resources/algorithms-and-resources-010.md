# Quản lý tài nguyên và dọn dữ liệu tạm khi dừng hoặc lỗi

> **Chương:** Thuật toán và tài nguyên  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; xem xét batch, streaming và xử lý phân tán, cùng trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và khả năng kiểm chứng kết quả.

Một job nhận hàng triệu giao dịch, chuẩn hóa dữ liệu, ghi các phần đã sort vào thư mục tạm, join với bảng tham chiếu rồi tổng hợp doanh thu. Khi chạy bình thường, job cho ra báo cáo chính xác. Nhưng khi một tệp lỗi, người dùng hủy job hoặc máy mất kết nối, thư mục tạm không được dọn, kết nối cơ sở dữ liệu còn mở và thread pool tiếp tục giữ bộ nhớ. Sau nhiều lần retry, ổ đĩa đầy, số lượng file handle tăng, hoặc kết quả dở dang bị nhầm là kết quả hoàn chỉnh.

Đây là lỗi **quản lý vòng đời tài nguyên** (*resource lifecycle*), không nhất thiết là lỗi của thuật toán xử lý bản ghi. Một pipeline đáng tin cậy phải thiết kế không chỉ đường thành công (*happy path*) mà cả đường **lỗi, hủy, timeout, restart và dọn dẹp sau sự cố**.

Bài học tập trung vào nguyên tắc: **tài nguyên nào được tạo trong phạm vi nào thì phải có chủ sở hữu chịu trách nhiệm đóng hoặc bàn giao rõ ràng**. Dữ liệu tạm chưa được công bố có thể xóa sau khi dùng; checkpoint, log đối soát và kết quả đã commit lại có vòng đời khác, không được xóa chung chỉ vì một lượt xử lý kết thúc.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân loại tài nguyên theo phạm vi sở hữu: heap, luồng I/O, file handle, file/thư mục tạm, kết nối DB, executor, cache, state streaming và dữ liệu đầu ra.
2. Dùng `try-with-resources` và `AutoCloseable` để giải phóng đúng cả khi có exception; hiểu thứ tự đóng và *suppressed exceptions*.
3. Tạo vùng lưu dữ liệu tạm **riêng cho từng lần chạy**; bảo đảm dọn đúng vùng mà run sở hữu, không xóa dữ liệu của job khác.
4. Phân biệt **cleanup**, **rollback**, **commit**, **checkpoint** và **retention**; thiết kế đầu ra không bị công bố ở trạng thái nửa chừng.
5. Xử lý cancellation/interrupt, timeout, retry và lỗi cleanup theo cơ chế quan sát được, không che mất lỗi gốc.
6. Dự toán chi phí bộ nhớ, file tạm, backpressure và state còn sống khi chạy batch, streaming, phân tán.
7. Thiết kế kiểm thử dọn tài nguyên khi thành công, khi ném lỗi, khi dừng giữa chừng và khi khởi động lại.

## 2. Tài nguyên nào cần quản lý?

Không phải mọi đối tượng Java có cùng cách giải phóng hoặc cùng thời gian sống.

| Tài nguyên | Ví dụ trong DATA_PROCESSING | Cách quản lý chính | Rủi ro nếu bỏ quên |
| --- | --- | --- | --- |
| **Heap memory** | `List<Sale>`, `HashMap<Key, Acc>`, buffer, DTO | Giới hạn giữ tham chiếu; stream/aggregate theo phần; tránh cache không có TTL | GC áp lực cao, OOM, độ trễ tăng |
| **Stream/file handle** | `BufferedReader`, `BufferedWriter`, `Files.lines`, `FileChannel` | `try-with-resources`, đóng khi ra khỏi scope | Không mở được thêm file, file bị khóa, buffer chưa flush |
| **Dữ liệu tạm trên đĩa** | Spill file, chunk sort, hash partition, intermediate snapshot | Run sở hữu thư mục riêng; xóa sau khi hoàn tất hoặc abort theo policy | Đầy disk/inode, rò rỉ thông tin, kết quả cũ bị đọc nhầm |
| **Kết nối DB/transaction** | `Connection`, `PreparedStatement`, `ResultSet` | Đóng resource; commit/rollback rõ ràng | Cạn connection pool, khóa giao dịch, ghi một phần |
| **Mạng** | HTTP response body, socket, client kết nối | Đóng response/body theo API và lifecycle của client | Connection leak, timeout kéo dài |
| **Executor/task** | Worker pool, `Future`, hàng đợi xử lý | Quản lý shutdown, cancellation, chờ task kết thúc | Thread còn chạy sau khi job bị hủy |
| **Keyed/window state** | Dedup ID, tổng theo `(region, windowStart)` | Retention, watermark, TTL, checkpoint, cleanup có version | State tăng vô hạn hoặc xóa quá sớm |
| **Checkpoint/changelog** | Trạng thái phục hồi từ source offset | Quản lý bởi engine và retention riêng | Mất khả năng restart hoặc tạo double count |
| **Kết quả chính thức** | Báo cáo đã commit, object-store manifest, DB output | Commit/atomic publish hoặc protocol phù hợp | Người đọc thấy dữ liệu chưa hoàn tất |

**Phân biệt “bộ nhớ được GC” với “tài nguyên đã đóng”.** JVM có garbage collector để thu hồi bộ nhớ heap của object không còn reachable. Nhưng GC không phải cơ chế đóng file descriptor, rollback transaction, hủy network request hay xóa dữ liệu tạm đúng thời điểm. Tài nguyên ngoài heap thường cần lời gọi lifecycle chủ động.

### Sở hữu không đồng nghĩa với “ai cũng có thể close”

Nếu một `BufferedReader` được tạo bên trong hàm `readBatch`, hàm ấy thường phải đóng nó. Nhưng nếu hàm chỉ được truyền một `InputStream` do caller quản lý, hai bên phải thỏa thuận ai chịu trách nhiệm đóng. Tự động đóng một stream mượn từ bên ngoài có thể khiến phần còn lại của chương trình không đọc được nữa.

Một nguyên tắc thực hành:

- **Tạo trong scope nào, close trong scope ấy**, trừ khi giao quyền sở hữu tường minh.
- **Tài nguyên mượn** chỉ dùng trong giới hạn hợp đồng; không tự close nếu caller là owner.
- **Tài nguyên được bàn giao** phải có bằng chứng bàn giao/commit, không còn bị cleanup như dữ liệu tạm.
- **Tài nguyên chia sẻ** như pool hay bảng reference có thể sống lâu hơn một request; request chỉ đóng resource con mà nó sở hữu.

## 3. Thiết kế vòng đời trước khi viết thuật toán

Một run xử lý có thể được mô hình hóa bằng các trạng thái:

```mermaid
flowchart TD
    A["NEW: cấp runId và input snapshot"] --> B["ACQUIRE: cấp buffer, kết nối, scratch"]
    B --> C["PROCESS: parse / normalize / sort / join / aggregate"]
    C --> D["VALIDATE: kiểm tra output và invariant"]
    D --> E["COMMIT / PUBLISH: công bố kết quả"]
    E --> F["CLEANUP: đóng resource, xóa scratch"]
    F --> G["COMPLETED"]
    B -->|Lỗi| H["ABORT / ROLLBACK"]
    C -->|Lỗi hoặc cancel| H
    D -->|Kiểm chứng thất bại| H
    E -->|Commit thất bại| H
    H --> I["CLEANUP có báo cáo lỗi"]
    I --> J["FAILED / CANCELLED"]
```

Sơ đồ trên chỉ là mô hình logic: **cleanup phải chạy cả khi commit thành công và khi fail**. Trên Java, một số resource được close tự động nhờ `try-with-resources`; rollback/commit thường cần điều khiển nghiệp vụ riêng.

| Thời điểm | Điều kiện cần bảo đảm |
| --- | --- |
| **Trước xử lý** | Input/rule/reference version, runId, quota và quyền ghi scratch rõ |
| **Đang xử lý** | File/tạm chỉ có một owner; theo dõi dung lượng, cancellation và nguồn lỗi |
| **Trước công bố** | Kết quả đạt kiểm chứng; không chứa partial output bị người dùng hiểu nhầm là final |
| **Sau công bố** | Chỉ xóa artifact tạm; không xóa file đã commit hoặc checkpoint cần phục hồi |
| **Khi lỗi/hủy** | Đóng stream/connection, hủy task, rollback tác động chưa commit, ghi nhận lỗi cleanup |
| **Sau crash process** | Có cơ chế quét orphan scratch/checkpoint với chính sách tuổi, owner và trạng thái job |

### Hai nguyên tắc cần tách biệt

**Cleanup** trả lại tài nguyên như file handle, kết nối, bộ nhớ tạm. **Rollback** đảo tác động nghiệp vụ chưa được commit, chẳng hạn transaction DB. Gọi `close()` không có nghĩa mọi thay đổi đã ghi trong DB sẽ tự được đảo hoặc mọi thao tác ở remote service sẽ bị thu hồi.

Tương tự, **xóa file tạm** không phải **rollback output**: nếu pipeline đã gửi một số message ra queue hoặc ghi một số dòng vào hệ thống khác, xóa scratch local không rút các message ấy về. Cần giao thức commit, idempotency key, upsert/retraction hoặc compensation theo khả năng của sink.

## 4. `try-with-resources` và `AutoCloseable` trong Java

Cách tiêu chuẩn để quản lý resource scope là `try-with-resources`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonBlankLines(Path input) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
        return reader.lines()
            .filter(line -> !line.isBlank())
            .count();
    }
}
```

`reader` được đóng khi khối `try` kết thúc bình thường **hoặc ném exception**. Việc đóng được gọi trước khi caller tiếp tục xử lý lỗi hoặc kết quả.

Trong Java, `AutoCloseable.close()` được gọi theo **thứ tự ngược lại với thứ tự khai báo resource**. Ví dụ:

```java
try (
    InputStream input = openInput();
    BufferedReader reader = new BufferedReader(
        new InputStreamReader(input, StandardCharsets.UTF_8))
) {
    // Đọc dữ liệu.
}
// reader.close() chạy trước input.close().
```

Trong ví dụ này, `reader.close()` vốn thường đóng cả stream bên dưới; vì vậy khi chỉ sở hữu reader bọc stream, thường chỉ cần đóng reader. Nếu khai báo cả hai, thao tác đóng của stream bên dưới có thể được gọi lại. Thiết kế resource ownership và API quyết định cách viết phù hợp.

### Lỗi trong `close()` không được che lỗi xử lý

Giả sử body ném lỗi `ParseException` và quá trình đóng writer cũng ném `IOException`. Với `try-with-resources`, lỗi chính trong body được giữ làm exception chính; lỗi đóng được đính kèm trong `getSuppressed()`:

```java
try (Resource resource = acquire()) {
    parseAndProcess(); // Có thể ném lỗi nghiệp vụ.
} catch (Exception primary) {
    System.err.println("Primary: " + primary);
    for (Throwable secondary : primary.getSuppressed()) {
        System.err.println("Cleanup failure: " + secondary);
    }
    throw primary;
}
```

Các hàm `Resource`, `acquire` và `parseAndProcess` ở đây đại diện API của ứng dụng, không phải class dựng sẵn. Đây là mẫu giải thích cơ chế exception, không phải chương trình độc lập.

**Không nên làm điều này:**

```java
try {
    process();
} finally {
    closeResource(); // Nếu ném exception, có thể che lỗi process().
}
```

Trong một `finally` thủ công, exception từ `closeResource()` có thể thay thế exception đang được ném từ `process()`. Nếu phải tự quản lý nhiều bước cleanup, giữ lỗi chính và thêm lỗi cleanup bằng `addSuppressed` khi hợp lý, hoặc dùng `try-with-resources`.

### Tài nguyên không có `AutoCloseable`

Không phải mọi loại tài nguyên của Java 17 đều có thể đặt trực tiếp trong `try-with-resources`. Ví dụ, `ExecutorService` trên **Java 17** được quản lý qua `shutdown()/shutdownNow()` và `awaitTermination()` theo lifecycle do ứng dụng thiết kế. Đừng viết code Java 17 giả định có thể dùng `try (ExecutorService pool = ...)`; API lifecycle có thay đổi ở các JDK mới hơn.

## 5. Dữ liệu tạm phải có một phạm vi sở hữu rõ ràng

Trong pipeline lớn, dữ liệu tạm xuất hiện khi sort không đủ RAM, join cần hash partition, ghi trung gian để backfill hoặc tạo báo cáo trước khi publish.

Một anti-pattern:

```java
Path file = Path.of("tmp/result.csv"); // Tên chung cho mọi job.
Files.writeString(file, "partial result");
// Không cleanup; run khác có thể ghi đè hoặc đọc nhầm.
```

Nếu hai batch cùng chạy, chúng có thể đụng tên. Nếu run A bị lỗi, run B có thể đọc nhầm file cũ. Nếu cleanup dùng `deleteRecursively("tmp")`, run A thậm chí xóa scratch của B hoặc dữ liệu do người khác quản lý.

Hợp đồng tốt hơn:

1. Mỗi run có một **thư mục riêng được tạo mới**, không reuse tên cố định.
2. Chỉ ghi các artifact tạm được run sở hữu vào thư mục ấy.
3. Phân biệt **scratch** (xóa được) với **checkpoint/output đã commit** (phải giữ theo chính sách khác).
4. Không nhận một đường dẫn tùy ý từ input bên ngoài để xóa đệ quy.
5. Dùng tên file an toàn do hệ thống sinh, không đưa `customerId` hoặc ký tự path từ nguồn trực tiếp vào tên.
6. Đặt quota cho disk/number of files và giữ metric về scratch bytes, age, cleanup failures.
7. Dùng `try-with-resources` để dọn sau khi thành công hoặc lỗi có thể xử lý trong process.
8. Dùng cơ chế quét orphan riêng cho trường hợp **process chết đột ngột**, vì `finally` không được bảo đảm chạy khi JVM bị kill/crash hoặc máy mất điện.

## 6. Java 17: vùng scratch riêng, đóng file và dọn khi lỗi

Ví dụ hoàn chỉnh sau mô phỏng một batch có thể phải ghi dữ liệu trung gian ra đĩa trước khi tổng hợp. Nó có các đặc điểm:

- Tạo scratch bằng `Files.createTempDirectory(...)`, mỗi run có đường dẫn mới.
- File trung gian tạo bằng `Files.createTempFile(root, ...)` trong đúng vùng mà run sở hữu.
- Writer/reader được đóng bằng `try-with-resources`.
- `Scratch.close()` xóa mọi file và thư mục **bên trong vùng scratch do chính run tạo**.
- Việc duyệt dọn dùng `Files.walkFileTree` **không bật tùy chọn đi theo symbolic link**, nên không cố đi qua link tới một cây thư mục ngoài; ví dụ cũng không cho untrusted writer tạo/sửa file trong scratch.
- Kết quả chỉ gồm `Map` snapshot bất biến, không trả đường dẫn scratch cho consumer.
- Có kiểm tra ba tình huống: thành công, chạy lại với input khác và exception cố ý khi dữ liệu tạm còn tồn tại.

Ví dụ dùng số tiền minh họa, không có dedup/revision, xử lý nhiều currency hay checkpoint. Lưu thành `ScratchCleanupDemo.java` và chạy bằng Java 17+:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public class ScratchCleanupDemo {
    record RawSale(String regionRaw, String amountRaw) {}

    static final class Scratch implements AutoCloseable {
        private final Path root;
        private boolean closed;

        Scratch() throws IOException {
            // Hệ thống cấp một thư mục RIÊNG, không dùng
            // đường dẫn do người dùng nhập làm đích xóa.
            root = Files.createTempDirectory("dp-run-");
        }

        Path root() {
            return root;
        }

        Path newSpillFile() throws IOException {
            if (closed) {
                throw new IllegalStateException("Scratch is closed");
            }
            return Files.createTempFile(root, "part-", ".tsv");
        }

        @Override
        public void close() throws IOException {
            if (closed) return;

            // Không bật FOLLOW_LINKS: không đi theo symlink.
            Files.walkFileTree(
                root, new SimpleFileVisitor<Path>() {
                    @Override
                    public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs
                    ) throws IOException {
                        Files.deleteIfExists(file);
                        return FileVisitResult.CONTINUE;
                    }

                    @Override
                    public FileVisitResult postVisitDirectory(
                        Path dir, IOException error
                    ) throws IOException {
                        if (error != null) throw error;
                        Files.deleteIfExists(dir);
                        return FileVisitResult.CONTINUE;
                    }
                }
            );

            // Chỉ coi đã đóng khi cleanup thành công.
            closed = true;
        }
    }

    static String canonicalRegion(String raw) {
        String region = Objects.requireNonNull(
            raw, "region").strip().toUpperCase(Locale.ROOT);
        if (!region.matches("[A-Z]{2,10}")) {
            throw new IllegalArgumentException("Invalid region");
        }
        return region;
    }

    static BigDecimal parseAmount(String raw) {
        String amount = Objects.requireNonNull(
            raw, "amount").strip();
        if (!amount.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return new BigDecimal(amount);
    }

    static Map<String, BigDecimal> runBatch(
        List<RawSale> source
    ) throws IOException {
        Objects.requireNonNull(source, "source");

        // Hai run gọi đồng thời vẫn sở hữu hai vùng scratch.
        try (Scratch scratch = new Scratch()) {
            Path spill = scratch.newSpillFile();

            // Stage 1: parse và ghi dòng trung gian đã chuẩn hóa.
            try (BufferedWriter writer = Files.newBufferedWriter(
                    spill, StandardCharsets.UTF_8)) {
                for (RawSale raw : source) {
                    Objects.requireNonNull(raw, "sale");
                    String region = canonicalRegion(raw.regionRaw());
                    BigDecimal amount = parseAmount(raw.amountRaw());
                    writer.write(region);
                    writer.write('\t');
                    writer.write(amount.toPlainString());
                    writer.newLine();
                }
            }

            // Stage 2: đọc lại, tính tổng theo region.
            Map<String, BigDecimal> totals = new HashMap<>();
            try (BufferedReader reader = Files.newBufferedReader(
                    spill, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    int tab = line.indexOf('\t');
                    if (tab <= 0) {
                        throw new IOException("Corrupt spill record");
                    }
                    String region = line.substring(0, tab);
                    BigDecimal amount =
                        new BigDecimal(line.substring(tab + 1));
                    totals.merge(region, amount, BigDecimal::add);
                }
            }

            // Bản snapshot không tham chiếu file đã dọn.
            return Map.copyOf(totals);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        List<RawSale> batchA = List.of(
            new RawSale(" hcm ", "100.00"),
            new RawSale("HCM", "25.00"),
            new RawSale("HN", "20.00")
        );
        List<RawSale> batchB = List.of(
            new RawSale("HCM", "7.00")
        );

        Map<String, BigDecimal> a = runBatch(batchA);
        Map<String, BigDecimal> b = runBatch(batchB);

        check(a.get("HCM").compareTo(
                new BigDecimal("125.00")) == 0,
            "Wrong batch A total");
        check(b.get("HCM").compareTo(
                new BigDecimal("7.00")) == 0,
            "Run B inherited run A data");

        // Kiểm tra vùng scratch biến mất sau khi close.
        Path normalRoot;
        try (Scratch scratch = new Scratch()) {
            normalRoot = scratch.root();
            Path part = scratch.newSpillFile();
            Files.writeString(
                part, "temporary", StandardCharsets.UTF_8);
            check(Files.exists(part), "Temporary file not created");
        }
        check(!Files.exists(normalRoot),
            "Scratch was not removed after success");

        // Kiểm tra cleanup khi throw trong try body.
        Path failedRoot = null;
        try {
            try (Scratch scratch = new Scratch()) {
                failedRoot = scratch.root();
                Files.writeString(
                    scratch.newSpillFile(),
                    "partial", StandardCharsets.UTF_8);
                throw new IllegalStateException(
                    "Injected processing failure");
            }
        } catch (IllegalStateException expected) {
            // Lỗi chính vẫn được truyền ra và bắt tại đây.
        }
        check(failedRoot != null && !Files.exists(failedRoot),
            "Scratch was not removed after failure");

        // Parse lỗi cũng không bỏ qua cleanup của runBatch.
        try {
            runBatch(List.of(new RawSale("HN", "invalid")));
            throw new AssertionError("Expected validation failure");
        } catch (IllegalArgumentException expected) {
            // Trong ứng dụng thật: log lỗi có lý do và metric.
        }

        System.out.println("Batch A HCM: " + a.get("HCM"));
        System.out.println("Batch B HCM: " + b.get("HCM"));
        System.out.println("Scratch cleanup: PASS");
    }
}
```

Kết quả dự kiến:

```text
Batch A HCM: 125.00
Batch B HCM: 7.00
Scratch cleanup: PASS
```

### Những điều đã được bảo đảm trong phạm vi ví dụ

1. `runBatch` dùng `Scratch` mới cho từng lời gọi; không có file `result.csv` dùng chung giữa các run.
2. Writer và reader được đóng trước khi `Scratch.close()` cố xóa file. Điều này đặc biệt quan trọng trên hệ điều hành có chính sách khóa file khi một handle còn mở.
3. Nếu parse lỗi trong lúc ghi, `BufferedWriter` vẫn được đóng, sau đó `Scratch` vẫn được dọn trong chuỗi `try-with-resources`.
4. Nếu một bước phát sinh exception, cleanup vẫn được **thử thực hiện**. Khi cleanup cũng thất bại, lỗi cleanup được giữ trong thông tin exception suppressed; không nên tuyên bố cleanup luôn thành công.
5. `Files.walkFileTree` ở đây không follow symbolic link. Nhưng ví dụ chỉ phù hợp cho **thư mục riêng do ứng dụng sở hữu, không bị bên không tin cậy thay đổi đồng thời**. Không áp dụng nguyên mẫu này cho đường dẫn do người dùng nhập, shared workspace, hay thư mục chứa checkpoint/output.
6. `Map.copyOf` bảo vệ kết quả khỏi thay đổi map sau khi run kết thúc. Giá trị `BigDecimal` bất biến; kết quả không phụ thuộc sự tồn tại của scratch.
7. Kiểm tra lỗi parse minh họa một **fail-fast policy**. Pipeline thực có thể quarantine bản ghi không hợp lệ, nhưng dù chính sách nào thì file handle và scratch vẫn phải theo lifecycle rõ ràng.

### Giới hạn quan trọng

`try-with-resources` và `finally` **không bảo đảm** chạy nếu process bị kill ngay lập tức, JVM crash, OS crash hoặc máy mất điện. Khi đó, file tạm có thể còn trên đĩa; cần cơ chế dọn orphan ở lần khởi động sau hoặc một dịch vụ quản lý tài nguyên riêng.

Ngoài ra, nếu một process khác hoặc code không tin cậy có thể truy cập/thay đổi nội dung vùng scratch, câu chuyện an toàn xóa file trở nên phức tạp hơn: symbolic link, path traversal, mount point và race trên filesystem phải được phân tích theo môi trường. **Không dùng thao tác xóa đệ quy với một đường dẫn lấy từ cấu hình chưa xác minh hoặc payload sự kiện**.

## 7. Xử lý tài nguyên theo đúng thứ tự đóng

Tài nguyên thường phụ thuộc nhau:

```text
source stream
   ↓
decompress / decode wrapper
   ↓
BufferedReader / parser
   ↓
temporary spill writer
   ↓
aggregation state / result
   ↓
sink writer hoặc transaction
```

Một số nguyên tắc:

- Đóng **wrapper** trước resource bên dưới nếu wrapper sở hữu resource bên dưới.
- Đóng **writer** để flush/hoàn tất dữ liệu trước khi đọc lại spill; không cho rằng `writer.write` đã đưa mọi byte ra đĩa.
- Chỉ xóa scratch sau khi mọi reader/writer/file channel sử dụng nó đã dừng và đóng.
- Không đóng một **connection pool chia sẻ** chỉ vì một request kết thúc; đóng connection/session mượn theo hợp đồng của pool.
- Không gọi cleanup trước khi task background đã chấm dứt và vẫn còn dùng tài nguyên.
- Nếu được bàn giao file từ scratch sang output chính thức, loại file ấy khỏi phạm vi sẽ bị xóa và ghi nhận commit/publish.

### Flush, close và durability không đồng nghĩa

`BufferedWriter.close()` flush buffer theo API, nhưng **không cam kết dữ liệu đã được đồng bộ bền vững tới thiết bị lưu trữ** theo mọi giả định crash. Khi yêu cầu durability cao, cần phối hợp `FileChannel.force(...)` hoặc giao thức ghi bền của storage và commit phù hợp; ngay cả vậy vẫn cần hiểu semantics của filesystem/thiết bị.

Một file đã close thành công có thể vẫn là **file trung gian chưa kiểm chứng**. Đừng công bố dựa duy nhất vào việc close thành công; phải validate và commit rõ ràng.

## 8. Công bố kết quả: staging, kiểm chứng và commit

Một lỗi phổ biến là ghi thẳng vào `report.csv` mà consumer đang đọc. Khi job bị hủy giữa chừng, consumer thấy một file không đầy đủ.

Một hợp đồng an toàn hơn cho **file đầu ra đơn lẻ**:

1. Tạo file staging trong vùng **thích hợp với đích xuất bản** và chỉ owner được truy cập.
2. Ghi đầy đủ dữ liệu, đóng writer và kiểm chứng số dòng/checksum/schema.
3. Khi điều kiện storage cho phép, chuyển staging thành tên chính thức bằng thao tác publish thích hợp.
4. Chỉ sau commit thành công mới xem tên chính thức là output của run.
5. Nếu publish thất bại, giữ/truy vết lỗi và xóa hoặc giữ staging theo chính sách retry.

Ví dụ minh họa ý tưởng **atomic move** trên filesystem có hỗ trợ:

```java
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publish(Path staging, Path target) throws IOException {
    try {
        Files.move(
            staging, target,
            StandardCopyOption.ATOMIC_MOVE
        );
    } catch (AtomicMoveNotSupportedException unsupported) {
        // Không tự khẳng định fallback MOVE thông thường
        // có tính nguyên tử; chuyển sang policy rõ ràng.
        throw new IOException(
            "Atomic publish unavailable for this storage",
            unsupported
        );
    }
}
```

Đoạn này giả định `staging` và `target` nằm ở vị trí phù hợp và policy **không tự ghi đè một kết quả hiện có**. Hợp đồng ghi đè, quyền truy cập, đồng bộ dữ liệu trên đĩa và xử lý cạnh tranh giữa nhiều publisher phải được thiết kế riêng.

**Không thể suy ra mọi object store, DB hay hệ thống phân tán đều hỗ trợ `Files.move(... ATOMIC_MOVE)`.** Trên object store, một pattern thường dùng là ghi object có khóa bất biến rồi **publish manifest/pointer** theo cơ chế nhất quán do storage cung cấp. Với nhiều file đầu ra, di chuyển từng file một không tạo transaction nguyên tử trên **toàn tập**; cần manifest hoặc giao thức commit tương ứng.

### Xóa staging hay giữ để điều tra?

Nếu job fail do thiếu disk hoặc dữ liệu sai, staging có thể hữu ích để điều tra. Tuy nhiên việc giữ mọi staging vô hạn cũng gây tràn dung lượng và rò rỉ dữ liệu. Có thể định nghĩa trạng thái `FAILED_RETAINED_FOR_DEBUG` với retention ngắn, giới hạn truy cập và metadata runId/expiry; không nhầm với `COMMITTED`.

## 9. Transaction và kết nối dữ liệu

Một job ghi kết quả vào DB thường cần tách **đóng kết nối** với **commit/rollback**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void writeTotal(
    Connection connection, String region, long count
) throws SQLException {
    boolean committed = false;
    connection.setAutoCommit(false);

    try (PreparedStatement statement =
             connection.prepareStatement(
                 "UPDATE region_total SET event_count = ? " +
                 "WHERE region = ?"
             )) {
        statement.setLong(1, count);
        statement.setString(2, region);
        statement.executeUpdate();

        connection.commit();
        committed = true;
    } catch (SQLException original) {
        if (!committed) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                original.addSuppressed(rollbackFailure);
            }
        }
        throw original;
    }
}
```

Đoạn này **mượn** `Connection` do caller cung cấp nên không đóng connection trong hàm; caller chịu trách nhiệm trả nó cho pool hoặc đóng theo lifecycle. Nó minh họa transaction đơn giản, không phải toàn bộ giao thức ghi báo cáo: code thực tế cần xử lý lỗi runtime, điều kiện cạnh tranh, số dòng được update, retry idempotent và trạng thái transaction không chắc chắn khi mất kết nối lúc commit.

Khi `commit()` gặp lỗi mạng, không phải lúc nào client cũng biết chắc transaction đã commit hay chưa. **Retry mù** một lệnh cộng dồn có thể double count. Thiết kế key/output version và upsert theo `(runId, region)` hoặc transaction protocol phù hợp sẽ giúp xác định lại trạng thái thay vì ghi cộng thêm lần nữa.

### Đừng nuốt lỗi rollback/cleanup

Không nên:

```java
try {
    connection.rollback();
} catch (SQLException ignored) {
    // Sai: bỏ qua hoàn toàn lỗi rollback có thể rất nghiêm trọng.
}
```

Hãy ghi nhận với nguồn gốc transaction/runId và giữ lỗi cleanup/rollback như lỗi bổ sung để có thể điều tra. Đừng công bố `SUCCESS` nếu commit chưa được xác minh.

## 10. Hủy xử lý: cancellation cần mang tính hợp tác

Người dùng có thể dừng job khi thấy kết quả sai, hoặc hệ thống có thể hủy vì timeout, thiếu RAM, thiếu disk hay đổi phiên bản triển khai. “Hủy” nên dẫn đến:

1. Không nhận thêm công việc mới cho run đang hủy.
2. Yêu cầu các task đang chạy dừng ở những **điểm kiểm tra an toàn**.
3. Dừng các producer/consumer liên quan, giải quyết transaction đang mở.
4. Đóng resource mà run sở hữu.
5. Dọn scratch hoặc giữ theo policy điều tra; không xóa checkpoint/output đã commit.
6. Ghi nhận trạng thái `CANCELLED` chỉ sau khi hoàn tất những hành động có thể xác định được, cùng metric lỗi cleanup nếu có.

### Interruption trong Java

`Thread.interrupt()` là một tín hiệu hợp tác, **không phải lệnh giết thread an toàn**. Task phải tôn trọng tín hiệu đó và truyền nó qua các lời gọi blocking có hỗ trợ interruption:

```java
static long countUntilCancelled(
    List<String> records
) throws InterruptedException {
    long count = 0;
    for (String record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Run cancelled");
        }
        // Xử lý một bản ghi bằng một thao tác giới hạn.
        if (!record.isBlank()) {
            count++;
        }
    }
    return count;
}
```

Với các API ném `InterruptedException`, khi cấp xử lý không thể hoàn tất yêu cầu và muốn truyền trạng thái hủy lên cao, có thể khôi phục interrupt flag trong nhánh catch:

```java
try {
    queue.put(item);
} catch (InterruptedException cancelled) {
    Thread.currentThread().interrupt();
    throw new RuntimeException("Cancelled", cancelled);
}
```

Hai đoạn dùng `List`, `queue`, `item` theo ngữ cảnh và minh họa pattern, không phải class có thể biên dịch độc lập. Khi có cleanup I/O, chú ý một số API có thể phản ứng với thread interrupt; cần thiết kế thứ tự hủy/đóng phù hợp.

### ExecutorService trong Java 17

Đối với pool do **run sở hữu**, không được chỉ gọi `shutdown()` rồi trả kết quả ngay khi task vẫn đang ghi scratch. Một mẫu lifecycle:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopOwnedPool(ExecutorService pool)
    throws InterruptedException {

    pool.shutdown(); // Ngừng nhận công việc mới.

    try {
        if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
            pool.shutdownNow(); // Yêu cầu interrupt task còn chạy.
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Worker pool did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
```

Các mốc 10 giây chỉ là **giá trị minh họa**, phải chọn theo SLA, loại I/O và chính sách hủy của ứng dụng. `shutdownNow()` yêu cầu dừng nhưng **không bảo đảm** mọi task dừng tức thì; task không hợp tác có thể vẫn còn sử dụng scratch. Khi đó đừng xóa thư mục mà task vẫn có thể ghi, và đừng tuyên bố toàn job đã được giải phóng nếu resource chưa thực sự dừng.

**Pool dùng chung toàn service** có owner khác với pool tạo riêng cho run; không gọi `shutdown` trên pool dùng chung chỉ vì một request kết thúc. Run cần hủy các `Future`/task của mình và phối hợp lifecycle với owner của pool.

## 11. Resource cleanup trong Java Stream API

Các pipeline Stream thường nhìn ngắn gọn:

```java
List<Sale> valid = sales.stream()
    .map(this::normalize)
    .filter(this::isValid)
    .toList();
```

Nếu nguồn là `List` có sẵn, `sales.stream()` thường không sở hữu file handle. Nhưng một số stream **gắn với tài nguyên I/O**, như `Files.lines(path)`. Stream có `close()` và phải được đóng khi API yêu cầu:

```java
import java.nio.file.Files;
import java.util.stream.Stream;

static long countErrors(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(
            path, StandardCharsets.UTF_8)) {
        return lines.filter(
            line -> line.startsWith("ERROR")
        ).count();
    }
}
```

Terminal operation như `count()` không phải hợp đồng thay thế `close()` của stream mở từ file. Dùng `try-with-resources` ở **scope sở hữu stream nguồn**.

### Lazy pipeline và vòng đời nguồn

Một lỗi thường gặp:

```java
Stream<String> getLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank());
    }
}
// Sai: stream đã bị đóng trước khi caller dùng terminal operation.
```

Nếu muốn trả stream lazy ra caller, hợp đồng phải **chuyển ownership** và yêu cầu caller đóng; giải pháp đơn giản hơn là thực hiện terminal operation ngay trong scope hoặc trả collection/snapshot đã materialize khi phù hợp.

### Collector không thay thế resource lifecycle

`Collectors.groupingBy`, `toMap` và `reducing` giúp quản lý accumulator in-memory, nhưng không tự đóng `Connection` hay file handle mà lambda/collector đã mở bên ngoài. Không nhét DB write vào `peek` hoặc `map` rồi dựa vào việc Stream “tự biết rollback” khi downstream thất bại.

Trong parallel stream, side effect vào resource chung còn tạo race và làm việc dừng giữa chừng khó kiểm soát. Nên tách bước tính toán thuần/cục bộ khỏi bước sink có giao thức commit rõ ràng.

## 12. Batch lớn: spill, phân hoạch và giới hạn tài nguyên

Trong batch hữu hạn, một pipeline có thể có thời gian `O(N)` nhưng vẫn cần `O(N)` bộ nhớ nếu giữ mọi dòng trong `List`, hoặc `O(K)` accumulator theo số khóa. Khi RAM không đủ, **external sort** hoặc hash partition có thể ghi dữ liệu tạm ra disk.

| Thao tác | Tài nguyên cần dự toán | Yêu cầu cleanup |
| --- | --- | --- |
| Sắp N dòng lớn | RAM cho chunk, số spill file, dung lượng đĩa, I/O merge | Xóa chunk/merge file sau commit hoặc abort |
| Hash partition cho join | File phân vùng, buffer, index M reference | Dọn partition trung gian; giữ reference version đúng |
| Group theo K khóa | RAM/state theo K, có thể spill nếu K lớn | Dọn spill và accumulator không còn dùng |
| Sort top-T | Heap T ứng viên + nguồn vào | Giải phóng heap theo scope; close nguồn |
| Đọc file nén | Decompressor, input stream, buffer | Đóng wrapper và nguồn đúng thứ tự |
| Xuất báo cáo | Staging, checksum, sink transaction | Commit hoặc rollback theo giao thức |
| Backfill/replay | Input snapshot, checkpoint/reference/rule version | Không xóa checkpoint còn cần cho replay |

### Quota và kiểm soát khi thiếu đĩa

Nên có giới hạn như: tối đa bao nhiêu byte scratch/run, bao nhiêu file cùng mở, bao nhiêu run đồng thời, bao nhiêu kết nối DB, bao nhiêu item đang chờ trong queue. Khi vượt quota, hệ thống cần **fail hoặc backpressure có kiểm soát**, không cứ ghi tiếp tới khi ổ đĩa hệ thống đầy.

`Files.size` của từng file giúp quan sát kích thước sau khi ghi nhưng không thay thế quota filesystem hoặc kiểm soát ghi đồng thời. Khi nhiều run chia một mount, cần quota/giới hạn **toàn cục** và per-run; một run dọn đúng scratch của nó vẫn có thể gây ảnh hưởng các run khác nếu chiếm hết dung lượng trước khi dọn.

### Đừng giữ toàn bộ đầu ra nếu chỉ cần tổng

Nếu mục tiêu là tổng tiền theo `region`, collector `groupingBy(key, reducing(...))` có thể tránh giữ list của từng giao dịch. Nếu cần sort toàn bộ dữ liệu thì spill file có thể cần thiết; lựa chọn thuật toán quyết định lượng dữ liệu tạm phải dọn.

Nên đo `input_records`, `distinct_keys`, `temporary_bytes_written`, `peak_temp_bytes`, `open_file_handles`, `cleanup_duration`, `cleanup_failures` và `result_commit_status`.

## 13. Streaming: dọn state khác với xóa file tạm

Streaming thường là luồng không giới hạn, nên “job xong thì dọn hết state” không phải mô hình đủ để thiết kế state. Có hai nhóm khác nhau:

- **State nghiệp vụ cần sống qua nhiều event:** dedup `eventId`, accumulator theo `(key, window)`, reference history, checkpoint.
- **Dữ liệu trung gian có thể tái tạo:** buffer tạm, file spill cục bộ, batch đang flush, cache chưa cam kết.

Cần xử lý riêng thời hạn của từng nhóm.

### State theo event-time window

Ví dụ một cửa sổ 5 phút `[01:00, 01:05)` có thể cần giữ state sau 01:05 nếu allowed lateness cho phép sự kiện đến muộn. Nếu xóa state ngay khi đồng hồ xử lý đến 01:05, sự kiện có event time 01:04 đến lúc 01:07 sẽ bị mất hoặc được tính sai.

Một workflow khái niệm:

```text
event -> validate/normalize/dedup
      -> keyBy(region, windowStart)
      -> update keyed state
      -> watermark/trigger -> emit snapshot
      -> allowed lateness -> update/retraction nếu policy cho phép
      -> cleanup khi không còn cần state theo hợp đồng
```

TTL phải tương thích với event-time watermark, checkpoint, retry và retention. `TTL = 5 phút` không mặc nhiên đủ cho **cửa sổ 5 phút** nếu hệ thống cho phép late events nhiều giờ.

### Backpressure kéo dài vòng đời thực tế

Khi tốc độ sự kiện vào vượt tốc độ xử lý, backlog và state đang giữ có thể tăng. Dù mỗi cửa sổ có chính sách cleanup đúng, watermark tiến chậm và nhiều cửa sổ phải còn sống cùng lúc.

Cần giám sát số key-window đang mở, event-time lag, processing lag, bytes state, checkpoint time, queue depth và spilled bytes. Dọn state theo processing time tùy tiện có thể đánh đổi correctness để lấy RAM; điều đó chỉ chấp nhận được khi hợp đồng công bố rõ giới hạn late data.

### Checkpoint không phải scratch có thể tùy ý xóa

Checkpoint được dùng để khôi phục nguồn, offset và keyed state. Xóa checkpoint chưa hết retention có thể khiến job mất khả năng phục hồi hoặc phải replay từ đầu. Snapshot/changelog có thể có các bản không còn được tham chiếu; engine thường quản lý cleanup theo quan hệ checkpoint đã commit, savepoint và retention.

**Không viết một cron job xóa mọi file trong thư mục “temp” nếu cùng thư mục chứa checkpoint hoặc shared state.** Ranh giới ownership/manifest và trạng thái commit phải rõ từ đầu.

## 14. Xử lý phân tán: cleanup cần gắn với owner và runId

Trong hệ thống nhiều worker, một coordinator có thể phân job thành các task và retry. Task cũ có thể còn file tạm khi task mới bắt đầu. Nếu cả hai dùng chung tên thư mục `task-1`, task mới có thể ghi đè dữ liệu cũ, còn cleanup task cũ có thể xóa file của task mới.

Một thiết kế khả thi:

```text
jobId / attemptId / workerId / scratchFiles
               ↓
       task thực hiện stage
               ↓
   output tạm gắn attemptId/version
               ↓
  coordinator chọn attempt được commit
               ↓
  chỉ giữ artifact đã commit;
  cleanup artifact của attempt bị bỏ
```

Cần phân biệt **logical task ID** với **execution attempt ID**. Hai attempt của cùng task có thể chạy chồng lên nhau trong speculative execution hoặc sau timeout. Không cho cả hai ghi thẳng vào một tên output chính thức nếu chưa có giao thức commit/fencing.

### Ownership và fencing

- File tạm cần chứa/ghi nhận runId và attemptId để xác định owner, **không chỉ dựa vào tên file do payload gợi ý**.
- Khi một attempt cũ bị hủy, nó không được phép ghi đè output đã commit từ attempt mới; dùng version, fencing token hoặc ràng buộc transactional phù hợp.
- Cleanup của attempt cũ **chỉ được xóa dữ liệu attempt đó sở hữu**. Không xóa folder cấp job đang chứa output của attempt khác.
- Nếu storage phân tán có eventual consistency hoặc delete không ngay tức thì, phải chấp nhận trạng thái dọn dẹp có độ trễ và theo dõi orphan còn lại.
- Với reference snapshot broadcast, worker có thể dùng chung artifact bất biến; chỉ người quản lý vòng đời của reference version mới quyết định xóa khi không còn consumer.

### Exactly-once không đến từ việc xóa scratch

Dọn file đúng cách giúp tránh rò rỉ tài nguyên, nhưng không giải quyết toàn bộ duplicate sau retry. Nếu sink nhận lặp cùng `eventId`, cần cơ chế dedup/upsert/transaction và phối hợp source-state-sink. Một task có thể dọn sạch scratch mà vẫn đã gửi hai lần cùng giao dịch ra queue.

Khi output có correction (ví dụ đổi amount, region hoặc window), phải biết bản cũ để trừ đóng góp và cộng bản mới. Không được xóa state cần cho correction quá sớm chỉ để tiết kiệm dung lượng.

## 15. Cleanup sau crash: orphan reaper và chính sách an toàn

`finally` không chạy khi máy tắt đột ngột. Vì vậy một hệ thống lâu dài có thể cần **orphan reaper**: chương trình hoặc tác vụ định kỳ rà soát những scratch directory đã không còn owner hợp lệ.

Không triển khai bằng cách “xóa toàn bộ thư mục có tuổi hơn 1 giờ” mà không kiểm tra gì thêm. Một run lớn có thể hợp lệ và dùng scratch nhiều giờ.

Một chính sách an toàn nên yêu cầu:

1. Scratch nằm dưới một **root chuyên dụng**, chỉ dành cho tệp có thể tái tạo, không cùng checkpoint hay output chính thức.
2. Mỗi thư mục có runId/attemptId, dấu hiệu ownership và thời điểm tạo; metadata không chứa dữ liệu nhạy cảm không cần thiết.
3. Coordinator/registry có trạng thái run: `ACTIVE`, `COMPLETED`, `FAILED`, `CANCELLED`, `UNKNOWN`; không chỉ dựa vào mtime.
4. Có heartbeat/lease hoặc một cơ chế xác nhận owner đã chết/không còn được phép dùng scratch, kèm khoảng thời gian an toàn.
5. Reaper kiểm tra đường dẫn thuộc root dự định, không follow symlink ngoài phạm vi, không xử lý đường dẫn do payload người dùng cung cấp.
6. Thực thi cleanup theo giới hạn tốc độ, ghi log, metric và lỗi; không xóa diện rộng một lúc gây I/O storm.
7. Với trạng thái `UNKNOWN` hoặc checkpoint cần thiết, chọn **quarantine/giữ để điều tra** thay vì xóa mù.
8. Có retry cleanup cho các lỗi tạm thời (file còn mở, storage chưa sẵn sàng), nhưng tránh retry vô hạn mà không giám sát.

### Xóa an toàn trên filesystem có nhiều bên truy cập

Ngay cả khi kiểm tra đường dẫn bắt đầu bằng root về mặt chuỗi, vẫn có nguy cơ từ `..`, symbolic link, junction, mount point hoặc việc đường dẫn bị thay đổi giữa check và delete (*time-of-check/time-of-use race*). Các thao tác xóa đệ quy phải tuân thủ security model của filesystem, xác thực root thực và quyền sở hữu; trong môi trường có tác nhân không tin cậy, nên dùng API/OS facility chống race phù hợp thay vì chỉ so sánh chuỗi path.

Ví dụ `ScratchCleanupDemo` chỉ xóa một directory **mới tạo riêng**, không cho untrusted writer truy cập, và không follow symlink. Đây là mẫu an toàn theo **giả định môi trường đó**, không phải công cụ xóa thư mục tùy ý.

### Lưu dữ liệu nhạy cảm trong scratch

Spill file có thể chứa số tiền, thông tin giao dịch hoặc ID khách hàng. Dữ liệu tạm cần cùng mức bảo vệ như dữ liệu gốc khi phù hợp: phân quyền, mã hóa khi cần, tránh đưa dữ liệu nhạy cảm vào tên tệp/log, và retention có kiểm soát.

Xóa file logic không nhất thiết là **secure erase vật lý** trên SSD, snapshot hoặc object store. Nếu chính sách yêu cầu khả năng xóa dữ liệu nhạy cảm theo mức bảo đảm cụ thể, cần thiết kế vòng đời khóa mã hóa, storage retention và thủ tục xóa theo nền tảng, không chỉ gọi `Files.delete`.

## 16. Chi phí cleanup và giới hạn tài nguyên

Quản lý tài nguyên còn là một bài toán độ phức tạp:

| Thao tác | Chi phí tham khảo | Điều cần đo |
| --- | --- | --- |
| Đọc N bản ghi theo stream | Khoảng O(N) lượt xử lý, tùy chi phí parse/I/O | Throughput, p95 latency, bytes read |
| Ghi N dòng spill | Ít nhất theo số byte được ghi | Disk bytes, write latency |
| Cleanup F file trong scratch | Ít nhất O(F) thao tác xét/xóa file | Duration, errors, file count |
| Aggregate theo K khóa | Trạng thái thường O(K) với accumulator kích thước cố định | Heap/state bytes, key cardinality |
| Giữ Q cặp key-window | Trạng thái theo Q và payload/accumulator | Active windows, bytes, TTL |
| Retry A attempt | Có thể tạo A bộ scratch nếu attempt chồng nhau | Peak disk, attempted bytes |
| Broadcast reference M dòng cho P worker | Có thể cần P bản copy trong hệ thống | RSS/memory từng worker, network |
| Batch/job song song R lần | Peak scratch/buffer có thể tăng theo R | Global quota, per-run quota |

O(K) hoặc O(F) không nói chính xác bao nhiêu byte. Một file nhỏ và một file hàng gigabyte đều tính là một mục F, nhưng dung lượng rất khác. Đừng cấp quota chỉ theo số lượng file mà bỏ qua bytes thực tế.

Một mô hình ngân sách sơ bộ:

\[
\text{peakScratchBytes} \approx
\sum_{\text{active attempts }a}\text{scratchBytes}(a)
+ \text{safety margin}.
\]

Và nếu mỗi run giữ `K_a` accumulator kích thước trung bình `B_a`:

\[
\text{aggregateStateBytes} \approx
\sum_a K_a B_a + \text{map/JVM overhead}.
\]

Đây là mô hình dùng để thiết kế đo lường, không phải cam kết tài nguyên thực. Với external sort, một stage có thể giữ đồng thời nhiều merge run; với retry và speculative execution, số attempt thực có thể lớn hơn số logical job.

### Cleanup cũng có thể gây backpressure

Xóa hàng triệu file nhỏ có thể tốn nhiều I/O và metadata operation, ảnh hưởng job đang chạy. Reaper cần hạn chế tốc độ, ưu tiên đúng tài nguyên của run đã kết thúc và tránh cạnh tranh vô hạn với công việc chính. Nếu cleanup luôn chậm hơn tốc độ tạo scratch, tồn đọng sẽ tăng dù mỗi run đều “có gọi cleanup”.

Theo dõi:
- `scratch_bytes_live`, `scratch_files_live`, `oldest_orphan_age`;
- `cleanup_attempts_total`, `cleanup_failures_total`, `cleanup_duration`;
- `active_runs`, `active_attempts`, `staging_bytes`;
- `open_file_descriptors`, `db_connections_in_use`, `executor_active_tasks`;
- `window_state_bytes`, `checkpoint_bytes`, `event_time_lag`;
- `commit_success_total` và `partial_output_detected_total`.

## 17. Kiểm thử lifecycle: thành công chưa đủ

Một bộ kiểm thử tốt chủ động tạo lỗi ở các thời điểm khác nhau. Không chỉ chạy một batch bình thường rồi xem đúng doanh thu.

| Tình huống | Cách kiểm thử | Kết quả cần có |
| --- | --- | --- |
| Chạy thành công | Ghi/đọc spill rồi trả summary | Output đúng, đóng stream, scratch không còn |
| Lỗi parse giữa chừng | Bản ghi thứ N có amount sai | Không phát kết quả thành công; scratch được dọn hoặc giữ theo policy |
| Lỗi write | Disk đầy/quota vượt hoặc injected I/O failure | Lỗi được báo, file tạm không bị coi là output |
| Lỗi read spill | File trung gian bị hỏng | Không trả aggregate giả; cleanup được thử |
| Lỗi cleanup | Chặn xóa file theo tình huống thử phù hợp | Lỗi cleanup quan sát được; lỗi gốc không bị che |
| Hủy khi worker còn chạy | `Future.cancel(true)` rồi xác nhận dừng | Không xóa scratch đang được task sử dụng; có kết quả dừng có thể kiểm chứng |
| Timeout sink | Commit không chắc thành công | Có trạng thái chưa xác định và recovery/idempotency key |
| Retry cùng run | Chạy lại sau failure | Không nhân đôi doanh thu, staging cũ không bị đọc nhầm |
| Hai run song song | Run A/B ghi spill cùng lúc | Thư mục riêng; cleanup A không xóa dữ liệu B |
| Crash/restart | Mô phỏng tiến trình dừng giữa chừng | Reaper phát hiện orphan theo owner/lease; checkpoint vẫn nguyên |
| Checkpoint retention | Dọn run cũ | Không xóa checkpoint còn cần cho replay |
| Symlink/path traversal | Input cố yêu cầu xóa ngoài root | Từ chối; không chạm dữ liệu bên ngoài |
| Reference cache/version | Reload lúc batch đang xử lý | Run dùng snapshot/version nhất quán |
| Window late event | Event đến sau trigger trước khi hết lateness | State còn sống hoặc xử lý theo policy |
| Lỗi nhiều resource | Body và close cùng ném lỗi | Lỗi chính giữ lại, lỗi close được truy vết suppressed |
| Backpressure | Dữ liệu đến nhanh hơn throughput | Quota/state không tăng vô hạn không giám sát; chính sách giảm tải được kích hoạt |

### Bất biến có ích

1. **Run isolation:** hai run có cùng khóa nghiệp vụ nhưng khác input không được đọc/ghi cùng scratch mutable ngoài hợp đồng.
2. **No partial publish:** consumer không nhìn thấy một kết quả mang trạng thái `COMPLETED` trước khi validate và commit.
3. **Cleanup ownership:** chỉ những resource được run sở hữu hoặc đã được ủy quyền giải phóng mới bị close/delete.
4. **Output immutability:** sau khi commit, kết quả không đổi ngầm do một buffer/accumulator còn được sửa.
5. **Retry idempotency:** cùng event ID/version không tạo đóng góp mới nếu policy quy định duy nhất.
6. **Checkpoint safety:** cleanup scratch không làm mất checkpoint/savepoint còn có quyền lưu giữ.
7. **Error preservation:** lỗi chính và lỗi cleanup có thể truy được riêng rẽ.
8. **Resource bound:** số task, open file, disk bytes và state có giới hạn vận hành hoặc có metric/cảnh báo rõ.
9. **No stale artifact reuse:** không có attempt mới lấy nhầm spill/output chưa commit của attempt cũ.

### Kiểm thử lỗi cleanup trong Java

Có thể tạo một `AutoCloseable` giả cố tình ném lỗi để hiểu suppressed exception:

```java
class FailingClose implements AutoCloseable {
    @Override
    public void close() throws Exception {
        throw new Exception("close failed");
    }
}

try {
    try (FailingClose resource = new FailingClose()) {
        throw new IllegalStateException("process failed");
    }
} catch (IllegalStateException primary) {
    if (primary.getSuppressed().length != 1) {
        throw new AssertionError("Expected cleanup error");
    }
    System.out.println(primary.getMessage()); // process failed
    System.out.println(
        primary.getSuppressed()[0].getMessage()); // close failed
}
```

Đoạn này minh họa semantics của `try-with-resources`. Không dùng exception giả để thay thế kiểm thử thực tế các lỗi file handle, disk quota, network và DB trong một môi trường test được kiểm soát.

## 18. Checklist khi thiết kế một pipeline mới

Trước khi triển khai hoặc tối ưu, hãy trả lời:

1. **Tài nguyên nào được cấp phát?** Heap buffers, file handle, scratch, DB connection, thread, keyed state, checkpoint, output.
2. **Ai sở hữu?** Run, task attempt, stream operator, coordinator, service hoặc framework; ai có quyền close/delete?
3. **Sống tới khi nào?** Sau một record, cuối run, hết window lateness, sau commit hay theo retention?
4. **Khi lỗi thì sao?** Body exception, I/O failure, invalid record, timeout, cancellation, crash process, shutdown node.
5. **Có output nửa chừng không?** Staging/manifest/transaction nào bảo đảm người đọc chỉ nhận kết quả đã commit?
6. **Có xóa nhầm thứ cần giữ không?** Checkpoint, audit log, current reference, output của attempt khác.
7. **Có liên kết nguồn-state-sink không?** Retry có double count không; trạng thái commit không chắc được giải quyết thế nào?
8. **Có giới hạn tài nguyên không?** Disk quota, open-file limit, buffer size, max workers, TTL và retry budget.
9. **Có metric cleanup và orphan không?** Không nên coi job `SUCCESS` là bằng chứng mọi file handle và scratch đã được giải phóng.
10. **Có test fail/cancel/restart không?** Chỉ test đường thành công là chưa đủ.

Nếu chưa mô tả được ownership và vòng đời, thêm một `finally { delete(...) }` thường chỉ che lấp vấn đề thiết kế, không giải quyết được cleanup có thể tin cậy.

## 19. Bài tập vận dụng

Một nền tảng xử lý dữ liệu hóa đơn nhận 50 triệu `InvoiceEvent` mỗi đêm, chia 20 partition để chuẩn hóa, dedup, join với bảng tham chiếu, sort theo thời điểm, tính tổng theo `(region, day)` và ghi báo cáo lên object store. Khi thiếu RAM, worker spill dữ liệu thành file. Hệ thống cho phép retry khi worker lỗi, hủy job theo yêu cầu và backfill lịch sử khi reference version thay đổi.

Các hiện tượng cần giải quyết:

- Run A lỗi sau khi tạo 500 file spill; sáng hôm sau run B đọc nhầm một file của A.
- Worker cũ bị timeout, worker mới retry cùng logical task; cả hai cùng ghi `report-part-03`.
- Cleanup script xóa nhầm checkpoint cần cho recovery.
- Một task bị interrupt nhưng vẫn tiếp tục gửi kết quả ra remote sink.
- Mỗi lần job crash, lượng đĩa còn trống giảm dù báo cáo chưa bao giờ thành công.

Hãy thực hiện:

1. Vẽ sơ đồ vòng đời `NEW → ACQUIRE → PROCESS → VALIDATE → COMMIT → CLEANUP`, thêm nhánh `FAILED/CANCELLED` và xác định khi nào phải rollback.
2. Lập bảng ownership cho file input, file spill, buffer, connection, thread pool, checkpoint, reference snapshot và output. Chỉ rõ owner nào được quyền close/delete.
3. Thiết kế cấu trúc đường dẫn scratch theo `runId/attemptId/workerId` và cách tạo file không đụng tên; giải thích vì sao không được xóa chung root của job.
4. Viết một class Java `AutoCloseable` quản lý file tạm do chính nó tạo, dùng `try-with-resources` ở scope sử dụng, xử lý cleanup exception theo hợp đồng.
5. Thiết kế quá trình publish nhiều part với manifest/version để consumer không thấy báo cáo chưa đủ; nêu sự khác nhau với atomic move của **một file**.
6. Chọn chính sách khi interrupt/timeout: worker dừng ở điểm nào, coordinator xác định attempt nào được commit và ngăn attempt cũ ghi sau retry ra sao?
7. Đề xuất orphan reaper có lease/heartbeat, trạng thái owner, grace period, quota và cách bảo vệ checkpoint/output chính thức.
8. Ước lượng peak scratch khi có `R` run đồng thời và `A` attempt của một logical task bị chồng nhau; chỉ rõ các metric giúp xác minh.
9. Viết tối thiểu mười test gồm thành công, parse lỗi, disk full, close lỗi, interrupted worker, concurrent retry, crash/restart, replay, symlink/path injection và checkpoint retention.
10. Giải thích vì sao `try-with-resources`, `Files.delete`, `GC`, `rollback` và `exactly-once` không thể dùng thay cho nhau.

**Tiêu chí hoàn thành:** với mỗi resource và artifact, người đọc có thể biết **ai tạo, ai được dùng, ai đóng/xóa, lúc nào kết quả được công bố, và điều gì xảy ra nếu lỗi xuất hiện trước hoặc sau commit**.

## Ghi nhớ

**Quản lý tài nguyên là một phần của hợp đồng xử lý dữ liệu, không phải một khối `finally` thêm vào cuối cùng.** Trong Java, dùng `try-with-resources` cho resource có thể đóng, tạo vùng scratch riêng theo run, xuất snapshot bất biến, và công bố kết quả sau validate/commit. Khi lỗi hoặc hủy, giữ lỗi gốc, thử cleanup đúng ownership, không xóa checkpoint hay output đã commit.

Với batch, chú ý file spill, connection và staging; với streaming, chú ý keyed/window state, watermark, TTL, backpressure và checkpoint; với phân tán, cần runId/attemptId, fencing, manifest, retry và orphan reaper. **Cleanup đáng tin cậy phải đúng trên cả đường thành công lẫn đường lỗi, dừng và khởi động lại — đồng thời không làm mất dữ liệu cần để phục hồi hoặc kiểm chứng kết quả.**

