# Khởi động lại từ điểm đã hoàn thành

Một tác vụ xử lý theo lô (*batch processing*) có thể kéo dài nhiều giờ: đọc hàng trăm file, chuẩn hóa mã danh mục, lọc bản ghi lỗi, khử trùng lặp, join bảng tham chiếu rồi tổng hợp doanh thu. Nếu máy chủ bị dừng khi đã xử lý 80% dữ liệu, khởi chạy lại toàn bộ có thể lãng phí tài nguyên. Nhưng chỉ ghi lại rằng “đã chạy đến 80%” cũng không đủ: một phần kết quả có thể mới nằm trong file tạm, chưa được xác nhận ở kho dữ liệu đích hoặc chưa đồng bộ với vị trí nguồn.

**Khởi động lại từ điểm đã hoàn thành** (*restart/resume from completed work*) là khả năng nhận biết chính xác phần công việc **đã hoàn tất và được commit**, bỏ qua phần ấy một cách an toàn, rồi tiếp tục phần chưa hoàn tất hoặc phải chạy lại. Cơ chế này cần đồng bộ **ranh giới dữ liệu, trạng thái xử lý, kết quả đầu ra và bằng chứng hoàn thành**.

Bài học thuộc chương **Xử lý theo lô** của module **DATA_PROCESSING**. Chúng ta sẽ thiết kế các đơn vị công việc, checkpoint/manifest, chiến lược ghi idempotent, khôi phục Java 17 với Collections/Stream API; sau đó xét tác động đến chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp, xử lý phân tán, streaming, state, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **khởi chạy lại từ đầu**, **retry một tác vụ**, **resume từ checkpoint** và **chạy bù dữ liệu lịch sử**.
2. Chia batch thành các đơn vị công việc có định danh và phạm vi đầu vào ổn định.
3. Định nghĩa tiêu chí **COMPLETED/COMMITTED** có thể kiểm chứng, thay vì chỉ dựa vào progress bar hoặc file tạm.
4. Thiết kế manifest, fingerprint nguồn, phiên bản logic, checkpoint state và điểm xác nhận đầu ra.
5. Triển khai ví dụ Java 17 ghi kết quả từng đơn vị bằng file tạm và công bố nguyên tử trên hệ thống file hỗ trợ.
6. Giải thích các tình huống crash giữa đọc, tính toán, ghi kết quả và cập nhật tiến độ, cùng cách retry an toàn.
7. Xử lý chạy song song, kết quả phụ thuộc công đoạn trước, dedup/join xuyên đơn vị và giới hạn tài nguyên.
8. Kiểm chứng kết quả sau resume tương đương chạy một lần trên cùng dữ liệu và cùng phiên bản xử lý.

## 2. Vì sao không thể chỉ lưu “đã xử lý bao nhiêu phần trăm”?

Giả sử một batch có bốn đơn vị dữ liệu:

| Đơn vị | Phạm vi | Tiến độ quan sát | Tình trạng thật |
|---|---|---|---|
| U-01 | Ngày 27/11, shard A | Worker báo 100% | Đầu ra đã được commit và xác minh |
| U-02 | Ngày 27/11, shard B | Worker báo 100% | Đã ghi file tạm, chưa commit |
| U-03 | Ngày 28/11, shard A | Worker báo 60% | Đang xử lý, state trong RAM |
| U-04 | Ngày 28/11, shard B | Chưa chạy | Chưa có kết quả |

Khi job chết, **chỉ U-01 được phép bỏ qua** nếu đầu ra của nó vẫn hợp lệ. U-02 cần khôi phục hoặc chạy lại theo giao thức ghi; U-03 cần chạy lại từ ranh giới an toàn gần nhất hoặc khôi phục state đã checkpoint; U-04 xử lý lần đầu.

```text
U-01  [COMMITTED]  --> SKIP sau khi xác minh
U-02  [TEMP ONLY]  --> RETRY / RECOVER
U-03  [RUNNING]    --> RETRY / RESUME từ checkpoint hợp lệ
U-04  [PENDING]    --> PROCESS
```

**“Worker chạy xong” không đồng nghĩa “kết quả đã commit”.** Nếu worker ghi ra database nhưng chết trước khi ghi cờ hoàn thành, lần retry có thể ghi trùng. Ngược lại, nếu cờ hoàn thành được ghi trước khi kết quả bền vững, restart có thể bỏ qua dữ liệu chưa từng được xuất thành công.

### Ba mô hình tiến độ

| Mô hình | Dấu mốc | Phù hợp | Rủi ro |
|---|---|---|---|
| **Con trỏ tuần tự** | `nextOffset` hoặc `nextRow` | Một nguồn ổn định, xử lý đúng thứ tự | State và con trỏ phải cùng một ranh giới |
| **Danh sách đơn vị đã commit** | `unitId -> COMMITTED` | Nhiều file, partition hoặc task song song | Cần commit từng đơn vị, chống ghi trùng |
| **Checkpoint trạng thái đầy đủ** | Accumulator + source positions + metadata | Dedup, join, window, phép tính có state | Cần serializer/version và khôi phục nhất quán |

Trong hệ song song, một số đơn vị có thể hoàn thành **không theo thứ tự**. Không được đặt `lastCompleted = max(unitId)` rồi bỏ qua mọi unit nhỏ hơn.

Ví dụ:

```text
U-01 COMMITTED
U-02 FAILED
U-03 COMMITTED

max completed = U-03
Nhưng U-02 vẫn phải chạy lại.
```

Chỉ dùng con trỏ “đã hoàn tất đến đâu” nếu đó là **tiền tố liên tiếp đã commit**, không phải số thứ tự lớn nhất có kết quả.

## 3. Định nghĩa “đơn vị công việc” và đầu vào bất biến

Một đơn vị công việc (*work unit*) là phạm vi dữ liệu mà hệ thống có thể xử lý, kiểm chứng và commit theo một giao thức rõ ràng.

Ví dụ:

- Một file với `path + objectVersion/ETag` tin cậy.
- Một khoảng byte/record trong **phiên bản file cố định**.
- Một ngày nghiệp vụ và một shard hash trong snapshot dữ liệu.
- Một partition nguồn cùng khoảng offset/sequence không chồng lấn.
- Một partition báo cáo cần tính lại bằng phiên bản quy tắc đã chốt.

Một unit có thể được định danh bằng:

```text
unitId = (sourceSnapshotId, day, shardId, logicVersion)
```

Tùy kiến trúc, `logicVersion` có thể là thành phần của unitId hoặc nằm trong manifest; dù cách nào, khi logic thay đổi cũng **không được dùng nhầm kết quả đã tạo bởi logic cũ**.

### Yêu cầu đối với ranh giới

1. **Không mất dữ liệu:** mọi bản ghi thuộc phạm vi batch phải được phân cho ít nhất một unit hoặc được xử lý qua cơ chế overlap có quy tắc.
2. **Không nhân bội ngoài hợp đồng:** một bản ghi chỉ đóng góp đúng số lần mà nghiệp vụ cho phép; nếu ranh giới overlap, phải loại đóng góp trùng khi gộp.
3. **Ổn định qua retry:** cùng `unitId` phải trỏ đến cùng snapshot đầu vào, cùng mapping/reference version và cùng logic.
4. **Có thể xác nhận kết quả:** unit có output/checksum/row count và bằng chứng commit riêng.
5. **Có thể làm lại:** nếu worker thất bại giữa chừng, job có cách ghi đè/khôi phục idempotent hoặc loại phần chưa commit.

Ví dụ chia thời gian bằng các khoảng **nửa mở**:

```text
U-27: [2026-11-27T00:00Z, 2026-11-28T00:00Z)
U-28: [2026-11-28T00:00Z, 2026-11-29T00:00Z)
```

Nếu nghiệp vụ dùng ngày theo `Asia/Ho_Chi_Minh`, phải lấy ranh giới ngày theo múi giờ nghiệp vụ trước khi đổi sang `Instant`. Ở các khu vực có daylight-saving time, một ngày theo giờ địa phương không luôn dài 24 giờ.

**Quan trọng:** snapshot phải đủ ổn định. Nếu file nguồn bị ghi lại dưới cùng tên nhưng nội dung khác, “file A đã xử lý” không còn là bằng chứng phù hợp. Nên dùng version/ETag, snapshot ID hoặc fingerprint xác định rõ **những byte nào** và **quy tắc nào** đã được xử lý.

## 4. Manifest: bằng chứng hoàn thành có thể kiểm chứng

Manifest là bảng/file/metadata ghi tiến độ các đơn vị đã được xác nhận theo một phiên bản job.

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `jobId` / `runId` | `sales-202611` / `attempt-04` | Phân biệt job logic và lần chạy |
| `unitId` | `2026-11-27-shard-A` | Định danh đơn vị ổn định |
| `sourceSnapshotId` | `snapshot-451` | Xác nhận nguồn bất biến |
| `inputFingerprint` | SHA-256 của bytes/canonical input | Phát hiện input đổi |
| `logicVersion` | `aggregate-v3` | Không reuse kết quả khác logic |
| `referenceVersion` | `product-map-v7` | Tái lập join/chuẩn hóa |
| `status` | `PENDING/RUNNING/COMMITTED/FAILED` | Trạng thái điều phối |
| `outputLocation` | Đường dẫn file/bảng partition | Nơi kiểm chứng kết quả |
| `outputChecksum` | Digest/ETag của output | Phát hiện file ghi dở hoặc thay đổi |
| `rowsRead` / `rowsWritten` | `10.000 / 224` | Đối soát chất lượng |
| `attempt` / `committedAt` | `3` / timestamp | Theo dõi retry và vận hành |

**COMMITTED** chỉ có ý nghĩa khi marker được công bố theo cách gắn chặt với output thực sự. Với một số hệ thống, có thể dùng **file kết quả bất biến tự mô tả** làm đơn vị commit, không cần file marker riêng. Với database, nên ghi output và commit marker **trong cùng transaction**, nếu hệ hỗ trợ.

### Máy trạng thái đơn vị

```mermaid
flowchart TD
    A[PENDING] --> B[RUNNING]
    B --> C{Output đã ghi và kiểm chứng?}
    C -->|Chưa| D[FAILED hoặc INTERRUPTED]
    D --> B
    C -->|Rồi| E[COMMIT output và metadata]
    E --> F[COMMITTED]
    F --> G[SKIP khi restart sau xác minh]
    B -->|Crash| D
```

`RUNNING` hoặc `FAILED` **không** phải lý do để bỏ qua. Một file tạm tồn tại cũng không chứng minh đã hoàn tất. Trong thực tế có thể dùng thêm trạng thái `LEASED`, `VALIDATING`, `PUBLISHING` hoặc `QUARANTINED`; bản chất vẫn là chỉ nhận **commit hoàn chỉnh**.

## 5. Ranh giới commit và idempotency

**Idempotent** nghĩa là lặp lại cùng một thao tác hợp lệ có tác dụng cuối giống như thực hiện một lần, theo một khóa và hợp đồng xác định.

Ví dụ đích lưu tổng doanh thu theo `(jobVersion, unitId, category)`:

- **Không an toàn:** retry gọi `UPDATE report SET amount = amount + 1000` thêm lần nữa.
- **Có thể idempotent:** ghi `amount = 1000` cho cùng khóa kết quả đã được tính từ snapshot cố định, bằng thao tác replace/upsert có điều kiện.
- **Có thể an toàn hơn khi cần xuất nhiều dòng:** xây dựng bảng/partition staging cho unit, xác minh rồi publish nguyên tử thành phiên bản đích.

Tuy nhiên, **upsert tự thân không bảo đảm end-to-end exactly-once**. Cần xét giao dịch với manifest, kết quả của các phép join/aggregate, schema version và consumer downstream.

### Một unit, một artifact đã commit

Đơn giản nhất là mỗi unit tạo một file kết quả **bất biến** và chuyển file hoàn chỉnh sang tên cuối qua thao tác rename/move nguyên tử nếu hệ thống file hỗ trợ. Tệp cuối chứa unit ID, fingerprint input, phiên bản logic, số dòng và checksum nội dung.

Nếu crash **trước rename**, file tạm không được dùng làm kết quả; unit được chạy lại. Nếu crash **sau rename nhưng trước khi worker in “success”**, tệp cuối đã có, lần restart kiểm tra rồi bỏ qua. Trong mô hình này, tệp cuối **đồng thời là output và bằng chứng commit**.

**Giới hạn:** mô hình file đơn giản chỉ phù hợp khi mỗi unit có **một artifact** và chỉ có **một writer sở hữu unit**. Nếu cần nhiều file hoặc commit giữa nhiều worker, phải dùng **manifest chung được công bố nguyên tử** (ví dụ commit protocol của hệ lưu trữ) hoặc transaction phù hợp. Nếu ghi thêm tác dụng phụ ở database, API hoặc message broker ngoài file này, phải có cơ chế idempotency/transaction riêng.

## 6. Ví dụ Java 17: ghi tệp kết quả theo unit để khởi động lại

Ví dụ Java sau minh họa một **batch tuần tự trong một JVM**. Mỗi `WorkUnit` giữ danh sách sự kiện với `eventId` và `category` đã chuẩn hóa. Mỗi unit chỉ tính **số bản ghi** và **tổng cent** để giữ ví dụ tập trung vào việc resume.

Hợp đồng minh họa:

1. Input là snapshot bất biến, mỗi unit có ID dạng chữ/số/gạch nối/gạch dưới.
2. Thứ tự bản ghi trong unit và nội dung đầu vào không đổi khi retry.
3. Trong unit, `eventId` không trùng. Bản ghi xuyên unit phải được phân vùng/dedup theo hợp đồng ở tầng khác.
4. Mỗi unit tạo **một** file `<unitId>.committed`; không có nhiều writer cùng sở hữu unit.
5. File kết quả ghi `FORMAT_VERSION`, `LOGIC_VERSION`, unit ID, input fingerprint, count, total và SHA-256 của payload.
6. Chỉ file cuối cùng được công bố bằng `ATOMIC_MOVE` mới có thể được xem là đã commit. File tạm bị bỏ qua khi khôi phục.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;

public class ResumableBatchDemo {
    private static final String FORMAT_VERSION = "UNIT_V1";
    private static final String LOGIC_VERSION = "sum-cents-v1";

    record Event(String eventId, String category, long amountCents) {}

    record WorkUnit(String unitId, List<Event> events) {
        WorkUnit {
            events = List.copyOf(events);
        }
    }

    record Result(
            String unitId,
            String inputFingerprint,
            int count,
            long totalCents
    ) {}

    // Giới hạn ký tự để ID không chèn được separator,
    // không tạo path traversal và có serialization đơn giản.
    static void checkToken(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Token không hợp lệ");
        }
    }

    static String sha256(String content) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(content.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("Thiếu SHA-256", e);
        }
    }

    // Dữ liệu được mã hóa theo quy tắc cố định trong demo.
    // Production nên dùng identity/version nguồn và serializer version rõ.
    static String fingerprint(WorkUnit unit) {
        checkToken(unit.unitId());
        StringBuilder text = new StringBuilder(unit.unitId())
                .append('\n');
        for (Event event : unit.events()) {
            checkToken(event.eventId());
            checkToken(event.category());
            text.append(event.eventId()).append('\t')
                    .append(event.category()).append('\t')
                    .append(event.amountCents()).append('\n');
        }
        return sha256(text.toString());
    }

    static Result compute(WorkUnit unit) {
        Set<String> seenIds = new HashSet<>();
        long totalCents = 0L;
        for (Event event : unit.events()) {
            checkToken(event.eventId());
            checkToken(event.category());
            if (!seenIds.add(event.eventId())) {
                throw new IllegalArgumentException(
                        "eventId trùng trong unit " + unit.unitId());
            }
            totalCents = Math.addExact(
                    totalCents, event.amountCents());
        }
        return new Result(unit.unitId(), fingerprint(unit),
                unit.events().size(), totalCents);
    }

    static String encode(Result result) {
        String payload = String.join("\n",
                FORMAT_VERSION,
                LOGIC_VERSION,
                result.unitId(),
                result.inputFingerprint(),
                Integer.toString(result.count()),
                Long.toString(result.totalCents())
        ) + "\n";
        return payload + sha256(payload) + "\n";
    }

    // Chỉ cho phép skip khi đúng version, input và checksum.
    static Result readCommitted(Path finalFile, WorkUnit unit)
            throws IOException {
        String raw = Files.readString(
                finalFile, StandardCharsets.UTF_8);
        String[] lines = raw.split("\n", -1);
        if (lines.length != 8 || !lines[7].isEmpty()
                || !FORMAT_VERSION.equals(lines[0])
                || !LOGIC_VERSION.equals(lines[1])
                || !unit.unitId().equals(lines[2])) {
            throw new IOException("Commit file sai định dạng/phiên bản");
        }

        String payload = String.join("\n",
                lines[0], lines[1], lines[2],
                lines[3], lines[4], lines[5]) + "\n";
        if (!sha256(payload).equals(lines[6])) {
            throw new IOException("Checksum output không hợp lệ");
        }
        if (!fingerprint(unit).equals(lines[3])) {
            throw new IOException(
                    "Input đã thay đổi; cần job/version mới");
        }

        try {
            int count = Integer.parseInt(lines[4]);
            long total = Long.parseLong(lines[5]);
            if (count < 0 || count != unit.events().size()) {
                throw new IOException("Số dòng không hợp lệ");
            }
            return new Result(unit.unitId(), lines[3], count, total);
        } catch (NumberFormatException e) {
            throw new IOException("Số liệu commit không hợp lệ", e);
        }
    }

    static Result runUnit(Path directory, WorkUnit unit)
            throws IOException {
        checkToken(unit.unitId());
        Files.createDirectories(directory);
        Path committed = directory.resolve(
                unit.unitId() + ".committed");

        if (Files.exists(committed)) {
            Result saved = readCommitted(committed, unit);
            System.out.println("SKIP  " + unit.unitId());
            return saved;
        }

        Result calculated = compute(unit);
        Path temp = Files.createTempFile(
                directory, unit.unitId() + "-", ".tmp");
        try {
            Files.writeString(temp, encode(calculated),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING);

            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            // Nếu ATOMIC_MOVE không được hỗ trợ, thất bại rõ ràng.
            // Demo giả định chỉ một writer cho mỗi unit.
            Files.move(temp, committed,
                    StandardCopyOption.ATOMIC_MOVE);

            Result saved = readCommitted(committed, unit);
            System.out.println("COMMIT " + unit.unitId());
            return saved;
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    public static void main(String[] args) throws IOException {
        List<WorkUnit> units = List.of(
                new WorkUnit("day27", List.of(
                        new Event("E-01", "PHONE", 1200),
                        new Event("E-02", "LAPTOP", 2500)
                )),
                new WorkUnit("day28", List.of(
                        new Event("E-03", "PHONE", 300),
                        new Event("E-04", "PHONE", -100)
                ))
        );

        Path directory = Path.of("batch-results-v1");
        long totalCents = 0L;
        long totalEvents = 0L;

        for (WorkUnit unit : units) {
            Result result = runUnit(directory, unit);
            totalCents = Math.addExact(
                    totalCents, result.totalCents());
            totalEvents = Math.addExact(
                    totalEvents, result.count());
        }

        System.out.println("events=" + totalEvents);
        System.out.println("totalCents=" + totalCents);
    }
}
```

Kết quả lần chạy đầu (nếu thư mục chưa có kết quả):

```text
COMMIT day27
COMMIT day28
events=4
totalCents=3900
```

Khi chạy lại với **cùng dữ liệu và cùng phiên bản**, các file `day27.committed` và `day28.committed` hợp lệ nên được đọc lại:

```text
SKIP  day27
SKIP  day28
events=4
totalCents=3900
```

Nếu chương trình chết ngay sau khi commit `day27` nhưng trước khi xử lý xong `day28`, lần chạy tiếp theo bỏ qua `day27`, xử lý lại `day28` rồi tạo tổng cuối. Nếu file `day27.committed` bị sửa hoặc input ngày 27 thay đổi, code **báo lỗi thay vì âm thầm skip**.

### Giới hạn và điều kiện áp dụng

- Đây là ví dụ **một tiến trình, một writer cho mỗi unit và một output artifact/unit**. Không dùng trực tiếp khi có nhiều worker cạnh tranh cùng unit; cần lock/lease và fencing token hoặc commit protocol của hệ đích.
- `ATOMIC_MOVE` phụ thuộc khả năng của filesystem; nên kiểm thử ngay trên hệ lưu trữ thực tế. Việc `FileChannel.force(true)` không tự bảo đảm metadata thư mục đã được fsync, cũng không tạo transaction với database hay object storage.
- File tạm có thể tồn tại sau crash, nhưng chỉ file `.committed` hợp lệ mới được dùng để skip. Cần quy trình dọn temp mồ côi không còn writer sở hữu.
- Ví dụ dùng `List` trong RAM để đơn giản hóa đầu vào; production nên stream từ **snapshot nguồn bất biến**, có source ID/version và định dạng serialization được quản lý.
- SHA-256 trong ví dụ phát hiện khác biệt nội dung trong mô hình hash tin cậy; **không** tự chứng minh dữ liệu đã được xử lý đúng nghiệp vụ. Sự thay đổi phiên bản JVM/serializer hoặc trật tự record có thể làm fingerprint khác; cần hợp đồng canonical data chính thức.
- Ví dụ kiểm tra trùng ID **trong từng unit**, không giải quyết trùng xuyên unit. Nếu nghiệp vụ yêu cầu dedup toàn batch, hãy phân vùng theo khóa dedup hoặc giữ state đã checkpoint chung.
- Ví dụ có khoản điều chỉnh `-100` cent để cho thấy các phép cộng cần xử lý dấu theo nghiệp vụ; **không phải** mọi số âm đều hợp lệ trong dữ liệu bán hàng.
- File unit không liên kết với tác dụng phụ ngoài như insert SQL, gửi message hoặc gọi API. Vì vậy ví dụ **không tuyên bố exactly-once toàn hệ thống**.

## 7. Crash ở từng thời điểm: cần làm gì khi khôi phục?

| Thời điểm sự cố | Dữ liệu còn lại | Hành động an toàn |
|---|---|---|
| Trước khi đọc unit | Chưa có commit | Chạy unit lần đầu |
| Đang biến đổi/lọc/join trong RAM | Có thể chỉ có state tạm | Retry từ ranh giới unit hoặc checkpoint tương thích |
| Sau khi ghi một phần file temp | Temp có thể bị cắt | Bỏ qua temp; chạy lại unit |
| Sau khi ghi đủ temp nhưng trước publish | Temp hoàn chỉnh nhưng chưa commit | Retry hoặc xác minh theo giao thức, không tự xem temp là hoàn thành |
| Sau atomic publish tệp unit | Tệp cuối xuất hiện đầy đủ theo giả định filesystem | Xác minh metadata/checksum rồi skip |
| Worker báo success nhưng coordinator chưa xác nhận | Tùy hệ thống, có thể đã commit output | Đọc trạng thái commit thực tế; không chỉ tin thông báo worker |
| Đã ghi sink ngoài nhưng chưa commit marker | Sink có thể đã có side effect | Cần idempotency/transaction/đối soát trước khi retry |
| Manifest báo COMMITTED nhưng output thiếu/hỏng | Dữ liệu mâu thuẫn | Dừng/quarantine hoặc khôi phục checkpoint khác; không skip mù |

**Quy tắc fail-safe:** khi không chứng minh được unit đã hoàn tất, không được tự báo COMMITTED; nhưng cũng không được retry một tác vụ có side effect **không idempotent** mà không có cơ chế phát hiện tác dụng đã xảy ra.

## 8. Khi output có nhiều file hoặc nằm trong database

Một unit có thể sinh hàng trăm file và bảng tổng hợp. Nếu commit lần lượt từng file, người đọc có thể nhìn thấy một phần kết quả.

### 8.1. Staging + manifest công bố

Một thiết kế phù hợp:

```text
staging/job-v3/U-27/part-000...
staging/job-v3/U-27/part-001...
staging/job-v3/U-27/metadata...
            |
            | ghi đủ, đối soát, publish theo commit protocol
            v
manifest job-v3/U-27 -> {paths, hashes, row counts, source version}
```

Chỉ khi manifest đã công bố **với tính nhất quán mà storage hỗ trợ**, downstream mới coi các part là hoàn tất. Nếu một phần bị thiếu, manifest không được công bố. Khi retry, có thể tạo một **attempt ID mới** trong staging, tránh ghi đè các file mà một attempt khác đang sử dụng.

Đối với object storage, không mặc định việc đổi tên “thư mục” là nguyên tử hoặc có ý nghĩa như trên local filesystem. Cần dùng cơ chế commit của hệ phân tán/bảng dữ liệu (manifest, transaction log, snapshot table) thực sự được hỗ trợ.

### 8.2. Database transaction

Nếu output và marker đều được quản lý trong **cùng database có transaction**, có thể thực hiện:

```text
BEGIN TRANSACTION
  giành quyền commit duy nhất cho (jobVersion, unitId)
  xác minh sourceFingerprint và ruleVersion
  thay thế/upsert tập output của unit theo khóa ổn định
  ghi marker COMMITTED và checksum/count
COMMIT
```

Nếu transaction thất bại thì output/marker phải cùng rollback. Retry kiểm tra marker đã commit rồi bỏ qua hoặc hoàn tất một cách idempotent. Cần unique constraint và cơ chế đồng bộ tránh hai worker commit cùng `(jobVersion, unitId)`; isolation level, lock và fencing phải được lựa chọn theo hệ quản trị.

Đừng triển khai hai câu lệnh độc lập “ghi output” rồi “ghi trạng thái COMMITTED” nếu không có giao thức phục hồi tình huống giữa hai lệnh. Việc commit trong database cũng **không** tự làm giao dịch nguyên tử với một message broker hoặc API ngoài DB.

## 9. Checkpoint state trong một unit: khi nào cần?

Nếu mỗi unit chỉ có vài nghìn dòng, **retry toàn unit** có thể đơn giản hơn chụp state giữa chừng. Với unit xử lý hàng tỷ dòng, chạy lại từ đầu có thể quá đắt; có thể thêm checkpoint nội bộ.

Giả sử đơn vị U-27 đọc tuần tự một nguồn ổn định:

```text
Sau record 0..999:
  nextRecord = 1000
  sumCents = 2.500.000
  acceptedIds = { ... }  // nếu dùng dedup
  mappingVersion = v7
```

Checkpoint cần giữ **cùng một ranh giới** giữa `nextRecord` và các state đã cập nhật. Nếu snapshot chứa `sumCents` đến record 1000 nhưng con trỏ vẫn chỉ đến record 999, replay có thể cộng trùng. Nếu con trỏ nhảy tới record 1001 còn state chưa nhận record 1000, có thể mất đóng góp.

### State cần có tùy công đoạn

| Công đoạn | State/checkpoint khi cần resume giữa unit |
|---|---|
| Parse/filter/biến đổi thuần | Vị trí nguồn và version quy tắc có thể đủ nếu output chưa commit |
| Dedup | Tập ID đã thấy và thời gian hết hạn, hoặc storage chính xác tương đương |
| GroupBy/SUM/COUNT | Accumulator theo khóa, overflow policy và nhóm đã nhận đóng góp |
| Join hai nguồn | Cursor **của cả hai** nguồn, bản ghi chờ ghép và state/index |
| Top-k/sort | Heap/run files/trạng thái merge và vị trí của các nguồn |
| Window theo event time | State theo cửa sổ, watermark/timer/lateness và tiến độ nguồn |
| Ghi sink | Thông tin transaction/idempotency hoặc trạng thái output đã commit |

Một snapshot của `HashMap` đơn lẻ không đủ bảo đảm khôi phục nếu output hoặc con trỏ đã tiến ở mốc khác. Với xử lý nhiều partition, cần một **checkpoint nhất quán xuyên các thành phần liên quan**, không chỉ một số `lastOffset` toàn cục.

### Chọn giữa checkpoint và đơn vị nhỏ hơn

Trong nhiều batch pipeline, chia unit nhỏ hơn và commit độc lập dễ vận hành hơn tạo checkpoint sâu trong mỗi worker. Nhưng unit quá nhỏ lại làm tăng số file, transaction và chi phí scheduling. Nên đo chi phí:

```text
Chi phí kỳ vọng của retry
  ≈ lượng xử lý cần làm lại sau sự cố
     × chi phí mỗi bản ghi
```

So sánh với overhead của việc tạo manifest, ghi snapshot, đồng bộ state và kiểm chứng mỗi unit. Không có kích thước unit tối ưu chung cho mọi workload.

## 10. Phụ thuộc giữa các đơn vị và tính đúng của phép tổng hợp

**Không phải mọi phép toán có thể chia tùy ý thành các unit độc lập.**

### 10.1. Tổng hợp có thể gộp

Với `SUM` và `COUNT`, có thể cho từng unit tạo partial aggregate rồi gộp:

```text
U-27 -> Summary(count=2, sum=3700)
U-28 -> Summary(count=2, sum= 200)

GRAND -> Summary(count=4, sum=3900)
```

**Chỉ gộp các partial đã commit**, mỗi unit đúng một lần. Nếu dùng một global sum mutable và cộng kết quả ngay sau mỗi worker, crash trước khi ghi manifest có thể khiến retry cộng lại lần nữa. Tốt hơn là tạo global report từ **tập artifact commit bất biến**, hoặc dùng giao dịch/idempotency cho phép gộp partial.

### 10.2. Trung bình, distinct, phân vị và top-k

- `AVG`: lưu `sum` và `count` từng unit; **không** lấy trung bình không trọng số của các AVG unit.
- `COUNT(DISTINCT customerId)`: cộng distinct từng unit **sai** nếu khách xuất hiện ở nhiều unit; cần exact set toàn batch, phân vùng theo khóa hoặc cấu trúc distinct có hợp đồng sai số nếu được phép.
- Top-k: các candidate từ unit phải được merge đúng comparator; đừng nối danh sách rồi lấy k dòng đầu theo thứ tự worker hoàn thành.
- Phân vị chính xác: thường cần merge sorted runs hoặc cấu trúc có đủ dữ liệu; không thể lấy trung bình các median unit.
- Dedup toàn batch: nếu một `eventId` có thể nằm hai unit, dedup cục bộ không đủ để bảo đảm một đóng góp trên toàn bộ báo cáo.

### 10.3. Join và thứ tự dữ liệu

Join một-nhiều có thể nhân số dòng nguồn. Nếu bảng tham chiếu bị trùng khóa ngoài hợp đồng, dù mỗi unit được commit đúng một lần, tổng doanh thu sau join vẫn bị nhân bội. Cần kiểm tra cardinality, khóa và version của bảng mapping.

Một thuật toán `groupingBy`, `Stream.sorted()` hoặc `parallelStream()` không tạo ra giao thức resume. Java Collections/Stream API xử lý dữ liệu trong JVM; khả năng khôi phục phải được thiết kế ở tầng job, storage và coordinator.

## 11. Xử lý song song và phân tán

Khi nhiều worker nhận unit đồng thời, hệ điều phối cần tránh hai worker cùng publish một unit:

1. Coordinator cấp **lease** hoặc quyền sở hữu tạm thời cho một worker/attempt.
2. Worker tính kết quả tại đường dẫn staging riêng, ví dụ `(unitId, attemptId)`.
3. Khi ghi xong, worker đối soát count/checksum/fingerprint.
4. Coordinator hoặc storage thực hiện **compare-and-set/transaction/commit protocol** để chỉ một attempt thắng.
5. Worker cũ hết lease không được ghi đè kết quả mới; sử dụng **fencing token** nếu hệ thống có writer chậm trở lại.

**Lease đơn thuần chưa đủ** nếu worker cũ có thể tiếp tục ghi sau khi lease hết hạn. Cần cơ chế ở sink/commit path thực sự ngăn attempt hết hạn làm hỏng kết quả hợp lệ.

### Checkpoint không liên tiếp

| Unit | Worker | Trạng thái |
|---|---|---|
| A | W1 | COMMITTED |
| B | W2 | FAILED |
| C | W3 | COMMITTED |
| D | W4 | RUNNING |

Khi khởi động lại, hệ thống phải **skip A và C**, retry B, kiểm tra D có commit thật hay không. Một biến chung `lastUnit = C` không đại diện cho trạng thái này.

### Các rủi ro tài nguyên

- **Hot partition:** một unit có số record rất lớn làm worker chạy lâu; cần shard hoặc kỹ thuật chia việc mà vẫn giữ hợp đồng dedup/join.
- **Output fanout:** join nhiều-nhiều có thể tạo kết quả lớn hơn đầu vào nhiều lần.
- **Nhiều file nhỏ:** quá nhiều unit làm tăng chi phí metadata, mở file và scheduling.
- **Contention:** nhiều worker cùng quét database, tải cùng mapping hoặc ghi sink có thể làm throughput giảm.
- **State pressure:** checkpoint thường xuyên trên `HashMap` khổng lồ tăng RAM, GC và I/O.
- **Backpressure:** downstream không theo kịp thì giới hạn số unit in-flight, kích thước batch và write concurrency.

Giới hạn số worker và ưu tiên tài nguyên cho luồng live nếu batch chạy trong môi trường dùng chung. Restart an toàn không có nghĩa tự động retry vô hạn với tốc độ tối đa khi storage đang lỗi.

## 12. Khác nhau giữa batch resume, streaming checkpoint và backfill

| Tình huống | Ranh giới chính | Cơ chế đáng chú ý |
|---|---|---|
| Batch từ tập file bất biến | File/unit/partition đã commit | Manifest, fingerprint, output idempotent |
| Batch đọc một nguồn tuần tự | Offset/con trỏ + state | Checkpoint nhất quán với prefix dữ liệu |
| Streaming liên tục | Source positions + operator state + sink | Framework checkpoint, timer, watermark, replay |
| Backfill lịch sử trong lúc live vẫn cập nhật | Snapshot nguồn + CDC position + phiên bản logic | Staging, catch-up, revision/upsert, publish có kiểm soát |

Batch có tập input hữu hạn và có thể kết thúc, nên thường có thể xây dựng **final report chỉ sau khi tất cả unit cần thiết commit**. Streaming không có điểm kết thúc tự nhiên; nếu dùng cửa sổ event time, checkpoint có thể cần thêm state cửa sổ/timer và chính sách late event.

Một ngày nghiệp vụ đã được batch công bố nhưng sau đó có correction hoặc late event không phải lúc nào cũng nên “resume” cùng job cũ. Có thể cần **recompute/backfill có phiên bản mới** cho partition liên quan, hoặc áp các delta idempotent có kiểm chứng. Không tự sửa một artifact đã commit mà không cập nhật version, fingerprint và các bảng downstream.

### Trường hợp cùng bản ghi xuất hiện lại

Nếu batch đầu đã commit unit A và streaming sau đó gửi lại một event thuộc A, phải có **hợp đồng về identity và dedup** xuyên hai đường xử lý. Việc mỗi đường riêng lẻ có checkpoint không tự bảo đảm một event chỉ góp một lần vào tổng liên hợp.

## 13. Quy trình restart thực tế

```mermaid
flowchart TD
    A[Restart job với jobId và phiên bản] --> B[Đọc manifest và danh sách unit cần làm]
    B --> C{Unit có commit hợp lệ?}
    C -->|Có| D[Đọc/xác minh output; SKIP]
    C -->|Không| E[Chọn retry hoặc restore checkpoint]
    E --> F[Kiểm tra source/version và quyền ghi]
    F --> G[Xử lý vào staging/temporary output]
    G --> H[Đối soát count/checksum/schema]
    H --> I{Valid?}
    I -->|Không| J[FAILED; báo lỗi và giữ output cũ]
    I -->|Có| K[Publish output + marker theo commit protocol]
    K --> L[COMMITTED]
    D --> M{Tất cả unit đã commit?}
    L --> M
    M -->|Chưa| C
    M -->|Rồi| N[Merge từ artifact đã commit]
    N --> O[Đối soát và công bố kết quả toàn batch]
```

Sơ đồ thể hiện luồng logic; với hàng nghìn unit, việc lựa chọn và chạy unit diễn ra qua scheduler/worker pool thay vì vòng lặp một đơn vị mỗi lần.

### Tại sao phải xác minh trước khi skip?

Một manifest ghi COMMITTED nhưng output file đã bị xóa sau lỗi storage. Một file vẫn tồn tại nhưng được tạo từ `mappingVersion=v2` trong khi job hiện tại yêu cầu v3. Một unit cùng tên nhưng nguồn bị thay bằng nội dung khác. Trong các trường hợp đó, **chỉ kiểm tra `Files.exists()` không đủ**.

Kiểm tra nên bao gồm: danh tính nguồn, phiên bản logic/reference, schema, checksum hoặc transaction snapshot ID, số dòng/giá trị tổng quan, trạng thái commit và sự đầy đủ các part.

## 14. Kiểm chứng kết quả sau resume

### Bất biến cốt lõi

Đối với một tập input cố định và cùng phiên bản xử lý:

```text
Result(run từ đầu một lần)
  = Result(restart qua nhiều lần lỗi rồi resume)
```

Quan hệ bằng nhau phải xác định theo **hợp đồng đầu ra**. Với bảng tổng hợp, có thể so từng khóa và giá trị. Với kết quả có thứ tự, cần so thứ tự theo comparator đã định nghĩa. Với output không có thứ tự, so **đa tập** bản ghi thay vì so thứ tự file tùy lịch worker.

Với các phép SUM/COUNT được phân hoạch độc lập:

```text
sum(all committed unit totals) = sum(valid input contributions)
count(all committed unit counts) = count(valid input records)
```

Điều kiện “phân hoạch độc lập” phải được kiểm chứng: bản ghi không bị tính hai lần giữa unit, không bị thiếu, không bị join nhân sai và cùng quy tắc lọc/dedup.

### Ma trận kiểm thử sự cố

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Không có output ban đầu | Mọi unit chạy và được commit |
| Chạy lần hai không đổi input | Mọi unit hợp lệ được skip, output tương đương |
| Chết trước khi tạo temp | Unit được chạy lại |
| Chết khi đang ghi temp | Temp không được dùng để skip |
| Chết sau khi ghi temp, trước publish | Retry không tạo hai output hợp lệ |
| Chết ngay sau atomic publish | Resume nhận ra unit đã commit |
| Commit file bị cắt/sửa checksum | Không skip; báo lỗi có kiểm soát |
| Logic version thay đổi | Không reuse kết quả của version cũ |
| Source snapshot/fingerprint thay đổi | Không reuse kết quả cũ; cần chọn run/version mới |
| Hai worker chạy cùng unit | Chỉ một attempt có thể commit |
| A và C xong nhưng B thất bại | Retry B, không bỏ B do max progress |
| Batch có unit rỗng | Có thể commit kết quả count=0 và sum=0 hợp lệ |
| Overflow khi cộng tổng | Báo lỗi; không công bố số bị wrap |
| Bản ghi trùng xuyên unit | Phát hiện qua đối soát hoặc dùng dedup chung |
| Join mapping bị nhân bội | Row count/tổng tiền phải được kiểm chứng |
| Sink ghi xong nhưng commit marker chưa có | Retry tuân thủ idempotency/transaction |
| Restart khi source đã hết retention | Báo không thể replay, không giả định thành công |

### Bài kiểm tra chất lượng về nguồn và logic

Hãy ghi lại khi chạy: `inputFiles`, phiên bản/ETag/snapshot ID, `rowsRead`, `rowsRejected`, `rowsAccepted`, danh sách unit, `mappingVersion`, `schemaVersion`, checksum, tổng tiền theo currency và số event dedup. Các con số này giúp phân biệt lỗi resume với lỗi nghiệp vụ.

Trong trường hợp source lỗi hoặc input thay đổi, **không chỉ sửa metadata để ép skip**. Phải tạo lại kết quả theo version đúng, từ nguồn còn kiểm chứng được, rồi xuất bản theo một giao thức phù hợp.

## 15. Metric và quan sát vận hành

| Metric | Câu hỏi cần trả lời |
|---|---|
| `units_total` / `units_committed` | Còn bao nhiêu unit chưa hoàn tất? |
| `units_retried` / `attempts_failed` | Lỗi tập trung ở nguồn, phép biến đổi hay sink? |
| `committed_output_bytes` | Dung lượng output đang tăng bao nhiêu? |
| `last_successful_checkpoint_age` | Bao lâu chưa có mốc khôi phục hợp lệ? |
| `resume_skipped_units` | Đã tránh được bao nhiêu xử lý lặp an toàn? |
| `resume_replayed_rows` | Khi lỗi, phải làm lại bao nhiêu đầu vào? |
| `input_fingerprint_mismatch` | Dữ liệu nguồn đã đổi so với manifest? |
| `output_integrity_failures` | File/partition kết quả bị hỏng hoặc mất? |
| `unit_duration_p95` / `bytes_per_unit` | Có unit quá lớn/hot không? |
| `inflight_units` / `write_queue_depth` | Hệ thống có bị backpressure không? |
| `final_reconciliation_diff` | Kết quả tổng cuối có lệch nguồn kiểm chứng không? |

Đặt cảnh báo cho unit liên tục thất bại, checkpoint quá cũ, storage thiếu dung lượng và số lần retry tăng. Không đưa `eventId` hoặc mỗi khóa duy nhất vào nhãn metric vì cardinality quá lớn; log/audit các ca lỗi riêng theo chính sách.

## 16. Những sai lầm thường gặp

1. **Dùng phần trăm tiến độ hoặc max unit ID thay cho tập commit.** Các unit hoàn tất không theo thứ tự có thể che mất lỗ hổng.
2. **Đánh dấu COMPLETED trước khi ghi output bền vững.** Restart bỏ qua dữ liệu chưa tồn tại.
3. **Ghi output trước marker nhưng không có idempotency.** Crash giữa hai thao tác gây trùng khi retry.
4. **Xem temp file là output hợp lệ.** File có thể bị cắt hoặc chưa kiểm chứng.
5. **Chỉ kiểm tra file tồn tại.** Không xác minh source fingerprint, version, checksum và đầy đủ các part.
6. **Chia unit theo file/ngày nhưng dedup chỉ bên trong unit.** Bản trùng xuyên unit lọt vào tổng.
7. **Cộng partial aggregate trực tiếp vào global counter mỗi lần retry.** Một unit có thể đóng góp hai lần.
8. **Không giữ schema/mapping/FX version.** Resume từ kết quả cũ nhưng dùng quy tắc mới, báo cáo không thể tái lập.
9. **Dùng một con trỏ cho nhiều partition song song.** Offset không đại diện cho cùng prefix dữ liệu.
10. **Tin rằng atomic rename local file tạo transaction với database.** Tác dụng phụ ngoài vẫn cần bảo vệ.
11. **Dùng lease mà không có fencing.** Worker cũ có thể commit muộn sau khi quyền sở hữu đã chuyển.
12. **Quét nguồn mutable mà không chốt snapshot.** Cùng một unit đọc lại có thể thấy dữ liệu khác.
13. **Tối đa hóa số worker mà bỏ qua backpressure.** Sink và nguồn bị nghẽn khiến job chậm hoặc lỗi thêm.
14. **Chỉ chạy thử trên đường đi không có sự cố.** Không kiểm chứng crash trước/sau mỗi bước commit.
15. **Cho rằng checkpoint state làm phép tính đúng nghiệp vụ.** Join fanout, số tiền đa currency và lỗi mapping vẫn cần QA/đối soát.

## 17. Bài tập vận dụng

**Bài 1 — Lỗ hổng tiến độ.** Job có U-01 và U-03 đã COMMITTED, U-02 FAILED, U-04 PENDING. Hãy lập danh sách unit cần chạy sau restart và giải thích vì sao dùng `lastCompleted=U-03` là sai.

**Bài 2 — Crash giữa các thao tác.** Worker đã ghi output database nhưng chưa ghi marker COMMITTED, sau đó chết. Nếu retry bằng lệnh `amount = amount + delta`, điều gì có thể xảy ra? Thiết kế một chiến lược idempotent hoặc transaction để tránh lỗi.

**Bài 3 — Kiểm tra fingerprint.** Một file nguồn có cùng đường dẫn nhưng byte nội dung thay đổi sau lần chạy trước. Giải thích vì sao unitId dựa trên tên file là chưa đủ; đề xuất cách ràng buộc source version/ETag và logic version.

**Bài 4 — Java.** Mở rộng `ResumableBatchDemo` để mỗi unit tạo `Map<category, sumCents>` thay vì một số tổng; lưu kết quả theo thứ tự khóa cố định, thêm checksum và kiểm tra rằng cộng các nhóm bằng tổng unit.

**Bài 5 — Resume giữa unit.** Một unit phải xử lý 10 triệu record. Hãy đề xuất snapshot `(nextOffset, mapAccumulator, dedupState, ruleVersion)`, cách lưu atomic và điều kiện để khi replay không cộng trùng.

**Bài 6 — Dedup xuyên unit.** Hai unit ngày 27 và 28 có cùng `eventId` vì nguồn gửi lại. Hãy nêu khi nào hai bản ghi là trùng thật, và hai cách phân vùng/state giúp đếm đúng mà vẫn resume từng phần.

**Bài 7 — Nhiều worker.** Hai worker cùng được giao unit A vì lease của worker đầu hết hạn. Worker đầu xử lý rất chậm nhưng sau đó quay lại. Thiết kế lease + fencing hoặc commit CAS để chỉ một kết quả được publish.

**Bài 8 — Tổng hợp cuối.** Mỗi unit có `count`, `sum` và `average`. Tại sao không được lấy trung bình đơn giản của các average unit? Cần giữ những accumulator nào khi merge?

**Bài 9 — Tính đúng.** Một job chạy hết 100 unit không sự cố tạo 1.000 dòng kết quả. Sau khi cố ý kill/restart tại 10 vị trí khác nhau, job vẫn tạo đúng 1.000 dòng. Vì sao chỉ so số dòng chưa đủ? Nêu cách so nội dung, khóa, số lần xuất hiện, source version và tổng tiền.

**Bài 10 — Vận hành.** Batch cần xử lý 2 TB và chia thành 50.000 unit. Hãy cân đối kích thước unit, số worker, phí metadata, tần suất checkpoint, dung lượng staging và tốc độ ghi để giảm chi phí retry mà không làm nghẽn hệ thống.

### Gợi ý bài 1

Chỉ **U-01 và U-03** được skip sau khi xác minh artifact và metadata commit. U-02 phải retry, U-04 phải xử lý lần đầu. “ID đã hoàn tất lớn nhất” không phản ánh những unit bị thiếu ở giữa.

## 18. Ghi nhớ

**Khởi động lại batch từ điểm đã hoàn thành là bài toán về commit và tính nhất quán**, không chỉ về ghi tiến độ. Chọn unit có ranh giới ổn định, lưu source identity/logic version, tạo output tại staging, kiểm chứng rồi công bố **output cùng bằng chứng hoàn thành** theo giao thức phù hợp. Khi restart, chỉ skip các unit đã commit **và còn xác minh được**; các phần chưa commit phải retry/restore an toàn.

Trong DATA_PROCESSING, cơ chế resume cần bảo toàn khóa, bản ghi dedup, state gom nhóm/join, quy tắc thời gian và phiên bản mapping, đồng thời tránh gộp partial aggregate nhiều lần. Với batch tuần tự có thể dùng checkpoint offset + state; với nhiều unit song song nên quản lý manifest theo unit; với sink ngoài phải có transaction hoặc idempotency thực sự. Chỉ coi job hoàn tất khi **mọi unit bắt buộc đã commit, tổng kết quả được dựng từ các phần hợp lệ và đối soát bằng dữ liệu nguồn** — kể cả sau một hoặc nhiều lần lỗi.
