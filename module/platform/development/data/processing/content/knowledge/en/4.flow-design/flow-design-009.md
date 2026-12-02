# Thiết kế điểm kiểm tra và ranh giới công bố kết quả

Một pipeline **DATA_PROCESSING** có thể chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp dữ liệu hoàn toàn chính xác trong bộ nhớ, nhưng vẫn tạo ra kết quả sai khi tiến trình dừng giữa chừng. Nếu lưu tiến độ đọc đầu vào trước khi ghi kết quả, khởi động lại có thể **bỏ sót** bản ghi. Nếu ghi kết quả rồi mới lưu tiến độ, khởi động lại có thể **xử lý lặp**. Nếu công bố một phần dữ liệu của batch trước khi hoàn tất toàn bộ lô, người đọc có thể thấy báo cáo không nhất quán.

Vì vậy, trong chương **Thiết kế luồng**, phải thiết kế đồng thời hai ranh giới:

1. **Điểm kiểm tra (checkpoint):** trạng thái đủ nhất quán và bền vững để pipeline có thể khôi phục hoặc phát lại dữ liệu sau sự cố.
2. **Ranh giới công bố kết quả (publication/commit boundary):** thời điểm kết quả được xác nhận hợp lệ và trở thành dữ liệu chính thức mà hệ thống khác được phép đọc.

Hai ranh giới này có liên hệ chặt chẽ, nhưng không phải cùng một hành động. Bài học tập trung vào cách xác định, triển khai và kiểm chứng chúng trong **batch, streaming và xử lý phân tán**, kết hợp Java Collections, Stream API và nguyên tắc điều tiết tải, quản lý trạng thái, cửa sổ thời gian, khôi phục lỗi.

## 1. Điểm kiểm tra khác công bố kết quả như thế nào?

| Khía cạnh | Checkpoint | Công bố kết quả |
|---|---|---|
| Mục đích | Cho phép tiếp tục hoặc phát lại từ một vị trí/trạng thái an toàn | Cho phép consumer sử dụng một kết quả nhất quán |
| Trả lời câu hỏi | “Nếu tiến trình chết ngay bây giờ, bắt đầu lại từ đâu?” | “Từ thời điểm nào người khác được coi kết quả là hoàn tất?” |
| Dữ liệu điển hình | Source offset, snapshot ID, operator state, window state, watermark, metadata phiên bản | Phiên bản output, manifest, transaction commit, marker hoàn thành, con trỏ kết quả hiện hành |
| Đối tượng sử dụng | Engine điều phối, worker phục hồi, job replay | API, dashboard, báo cáo, downstream consumer |
| Điều kiện hợp lệ | Trạng thái cùng vị trí nguồn phải thuộc cùng một lát cắt nhất quán | Output đã qua kiểm tra và được công bố theo một thao tác có semantics rõ ràng |
| Rủi ro nếu đặt sai | Mất hoặc xử lý lặp dữ liệu | Lộ dữ liệu dở dang, kết quả bị trùng hoặc nửa mới nửa cũ |

**Checkpoint thành công không tự động đồng nghĩa output đã công bố.** Một checkpoint có thể ghi nhận trạng thái trung gian chưa được xuất ra; một output đã ghi ở sink cũng có thể chưa được phép đọc bởi consumer.

Một luồng tổng quát:

```mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[Chuẩn hóa / lọc / biến đổi]
    B --> C[Join / gom nhóm / tổng hợp]
    C --> D[Trạng thái + vị trí nguồn]
    D --> E[Checkpoint bền vững]
    C --> F[Ghi output vào vùng staging]
    F --> G[Đối soát / kiểm tra chất lượng]
    G --> H[Commit hoặc chuyển phiên bản công bố]
    H --> I[Consumer đọc phiên bản đã commit]
```

Sơ đồ mô tả **các trách nhiệm**, không yêu cầu checkpoint luôn xảy ra trước staging hay tất cả engine dùng một thứ tự duy nhất. Với streaming, hệ thống có thể phải phối hợp một checkpoint nhất quán với transaction của sink; với batch, checkpoint các chunk trung gian và công bố kết quả toàn lô có thể xảy ra rất xa nhau.

### Bốn trạng thái nên phân biệt

- **RECEIVED:** đầu vào đã được hệ thống nhận và có thể được xử lý; chưa khẳng định có kết quả.
- **PROCESSED:** thao tác tính toán hoàn tất, có thể mới nằm trong RAM hoặc staging.
- **CHECKPOINTED:** trạng thái khôi phục đã được lưu bền vững và có thể kiểm chứng.
- **PUBLISHED:** kết quả hợp lệ đã qua ranh giới công bố; consumer có thể truy cập theo hợp đồng.

Một bản ghi có thể được tính xong và nằm trong checkpoint nhưng chưa xuất hiện ở báo cáo; ngược lại, một output đã ghi có thể cần được đối soát và commit trước khi cho phép đọc. Không tự suy luận trạng thái sau chỉ từ trạng thái trước.

## 2. Định nghĩa “đã hoàn tất” từ góc nhìn consumer

Trước khi đặt checkpoint, phải chốt **đơn vị công bố**. Đây có thể là:

| Đơn vị | Ví dụ | Điều consumer mong đợi |
|---|---|---|
| Một bản ghi | Kết quả chuẩn hóa của event có ID xác định | Một event không bị mất hoặc ghi trùng do retry |
| Một micro-batch | 10.000 bản ghi trong một lô xử lý | Đọc được toàn lô hoặc chưa đọc phần nào, nếu hợp đồng yêu cầu atomic batch |
| Một cửa sổ | Tổng doanh thu theo từng phút event time | Kết quả có trạng thái sơ bộ/cuối cùng, rõ chính sách cập nhật muộn |
| Một ngày/partition | Báo cáo doanh thu ngày 29/11 | Đọc cùng một phiên bản, không lẫn dữ liệu cũ và mới |
| Một snapshot gồm nhiều bảng | Orders và payments đã join, kết quả tổng hợp | Các bảng/công đoạn tương thích về phiên bản và phạm vi dữ liệu |

Ví dụ, “batch hoàn thành” nên có nghĩa: đầu vào của lần chạy được xác định, các bản ghi hợp lệ được xử lý theo quy tắc, số liệu đã đối soát, output được commit và con trỏ phiên bản hiện hành trỏ đến kết quả đó. “Đã thực thi xong `collect()`” hoặc “đã ghi file CSV lên đĩa” chưa đủ.

Một hợp đồng công bố cần nêu **ai** có quyền nhìn thấy output, **khi nào** có quyền nhìn thấy, **đơn vị nào** phải nguyên vẹn, **phiên bản** được xác định thế nào, **lỗi** được báo ra sao và **chính sách cập nhật/thu hồi** kết quả đã công bố.

## 3. Checkpoint phải chứa những gì?

Checkpoint có thể là một tập tệp, snapshot trạng thái hoặc giao dịch metadata. Dù cơ chế cụ thể khác nhau, thông tin cần được tái lập nhất quán.

| Nhóm thông tin | Ví dụ | Vì sao cần |
|---|---|---|
| **Định danh job** | `pipelineId`, `jobRunId`, phiên bản logic | Tránh dùng nhầm checkpoint của job hoặc phiên bản xử lý khác |
| **Vị trí nguồn** | Kafka partition + offset kế tiếp, cursor, file + byte offset, snapshot ID | Biết phần đầu vào đã được đưa vào trạng thái |
| **Trạng thái toán tử** | Tổng theo khóa, hash join state, bộ đếm, khóa dedup | Không tính lại từ số 0 nếu đã lưu trạng thái hợp lệ |
| **Trạng thái cửa sổ** | Window start/end, watermark, bộ gom nhóm, timer | Khôi phục event-time logic và quyết định lúc đóng cửa sổ |
| **Liên hệ đến sink** | Transaction ID, epoch, output version, staging manifest | Phát hiện output nào được chuẩn bị/commit sau crash |
| **Tính toàn vẹn** | Schema version, checksum, kích thước, checkpoint ID | Nhận diện dữ liệu checkpoint thiếu/hỏng hoặc không tương thích |
| **Thông tin khôi phục** | Retry generation, source snapshot fingerprint, config hash | Chống đọc lại bằng quy tắc đã đổi nhưng không có kế hoạch migration |

Các trường cần thiết phụ thuộc đặc thù engine: batch thuần có thể chỉ cần snapshot ID và tập chunk hoàn thành; stream có trạng thái cần offset **theo từng partition** và state tương ứng; xử lý phân tán cần trạng thái của nhiều worker/partition theo một lát cắt có tính nhất quán.

**Đặc biệt:** Không được lưu “đã đọc đến offset 1.000” trong khi state tổng hợp mới phản ánh đến offset 900 rồi coi checkpoint hợp lệ. Sau khôi phục từ offset 1.001, dữ liệu 901–1.000 sẽ mất khỏi kết quả.

### Ví dụ metadata checkpoint

```yaml
checkpointId: cp-0042
pipelineId: order-aggregation
jobRunId: orders-2026-11-29
logicVersion: v3
inputSnapshotId: orders-snapshot-6f3d
sourcePositions:
  - partition: 0
    nextOffset: 12001
  - partition: 1
    nextOffset: 18550
operatorState:
  version: 2
  location: durable-store://checkpoints/cp-0042/state
  checksum: sha256:<computed-checksum>
windowState:
  watermark: "2026-11-29T03:05:00Z"
sink:
  outputVersion: orders-summary-2026-11-29-v4
  publicationState: STAGED
status: COMPLETED
```

Đây là **mẫu cấu trúc minh họa**, không phải schema mặc định của Java hay một streaming engine. Đường dẫn trạng thái, checksum, offset, watermark và sink transaction phải được quản lý bởi một cơ chế có đảm bảo nhất quán. Đặc biệt, `status: COMPLETED` trong metadata chỉ mô tả **checkpoint**, còn `publicationState: STAGED` cho biết output vẫn chưa được công bố.

Phần bền vững của checkpoint cần nằm ngoài tài nguyên tạm thời của worker; ghi snapshot vào RAM của chính worker rồi coi đó là checkpoint phục hồi là không có tác dụng nếu worker chết. Khi lưu lên object storage hay hệ lưu trữ phân tán, phải kiểm tra các đảm bảo về atomicity, ordering, durability và khả năng đọc sau khi ghi của backend cụ thể.

## 4. Lát cắt nhất quán và thứ tự hành động

Một checkpoint an toàn phải thể hiện đồng thời **dữ liệu đầu vào đã tiêu thụ** và **trạng thái sinh ra từ dữ liệu đó**.

```text
Input log:    ... E97 E98 E99 E100 E101 E102 ...
                         |      |
                         |      +-- checkpoint position = nextOffset(E101)
                         +--------- state đã gộp đến E100

State:        aggregate(E1 ... E100)
Checkpoint:   { state(E1 ... E100), nextOffset(E101) }
Recovery:     restore state + đọc lại bắt đầu từ E101
```

Nếu state chỉ đến E99, vị trí đọc lại phải bao gồm E100. Nếu checkpoint không đủ tin cậy, an toàn hơn là khôi phục checkpoint **cũ hơn** và đọc lại với cơ chế chống trùng so với tiếp tục từ vị trí vượt quá state.

Trong pipeline nhiều toán tử, dữ liệu có thể đang **in flight** giữa các công đoạn khi chụp checkpoint. Một số engine dùng checkpoint barrier để phối hợp, có thể phải ghi lại in-flight data; một số khác dừng/đồng bộ giai đoạn trong batch. Không thể ghép tùy tiện “offset mới nhất” của nguồn với “state mới nhất” từ các worker độc lập mà giả định đây là một snapshot nhất quán.

**Nguyên tắc:** checkpoint ID phải đại diện một mốc logic chung có quy tắc khôi phục rõ ràng. Nếu có nhiều sink, cần thể hiện sink nào đã chuẩn bị và sink nào đã commit, tránh khôi phục rồi công bố một nửa bảng.

## 5. Ranh giới công bố trong batch: staging rồi chuyển phiên bản

Giả sử batch hằng ngày thực hiện: đọc snapshot đơn hàng → chuẩn hóa → lọc đơn không hợp lệ → join danh mục → tổng hợp theo nhóm → xuất báo cáo doanh thu.

Một quy trình khả thi:

1. **Đóng băng phạm vi đầu vào:** xác định snapshot ID hoặc danh sách phiên bản file. Không đọc một tập file đang thay đổi mà không ghi nhận chính xác phạm vi.
2. **Tính toán ở vùng chưa công bố:** ghi dữ liệu vào thư mục/tập bảng staging theo `jobRunId`, không ghi đè ngay kết quả hiện hành.
3. **Checkpoint các đoạn có thể khôi phục:** sau mỗi chunk đã xử lý thành công, ghi marker gồm phiên bản nguồn, chunk ID và state/đầu ra tương ứng; chỉ khôi phục chunk có dữ liệu bền vững, kiểm tra được.
4. **Kiểm tra chất lượng:** số lượng input và filtered/rejected, khóa join không khớp, tổng trước/sau biến đổi, checksum/schema, giới hạn giá trị, dữ liệu trùng.
5. **Hoàn tất phiên bản mới:** đóng toàn bộ file/transaction, ghi manifest chứa danh sách output, version và checksum.
6. **Công bố:** thực hiện một thao tác commit hoặc đổi con trỏ `CURRENT`/partition version nguyên tử **theo đảm bảo của backend**.
7. **Cho consumer đọc:** consumer luôn lấy phiên bản đã công bố và đọc nhất quán trong suốt truy vấn.
8. **Dọn dẹp theo chính sách:** xóa các tệp staging bỏ dở sau khi đối chiếu checkpoint và thời gian lưu an toàn.

Ví dụ cấu trúc phiên bản:

```text
reports/
├── versions/
│   ├── run-20261128/
│   │   ├── part-000.csv
│   │   ├── part-001.csv
│   │   └── manifest.json
│   └── run-20261129/
│       ├── part-000.csv
│       ├── part-001.csv
│       └── manifest.json
├── CURRENT                # chứa ID phiên bản đã công bố
└── staging/
    └── run-20261130/      # chưa cho reader xem
```

Nếu công bố bằng con trỏ, reader cần **đọc `CURRENT` một lần** cho mỗi lần truy vấn rồi dùng cùng một version; không tra lại `CURRENT` giữa các file, nếu không reader có thể lẫn hai phiên bản. Việc đổi con trỏ cần nguyên tử với người đọc và chỉ thực hiện khi tất cả file của version mới đã bền vững, có thể truy cập.

Không phải filesystem, object store hoặc catalog nào cũng hỗ trợ atomic rename hay compare-and-swap như nhau. Trên object store, thường cần **manifest, transaction log hoặc catalog** có semantics công bố được xác minh, thay vì coi thao tác đổi tên nhiều file là một transaction.

### Không để checkpoint theo chunk tự động công bố cả báo cáo

Một chunk đã checkpoint cho biết pipeline có thể không cần xử lý lại chunk đó. Nó không khẳng định toàn bộ báo cáo đã sẵn sàng. Ví dụ batch có 10 chunk, 9 chunk xong rồi job thất bại: hệ thống có thể tận dụng checkpoint của 9 chunk để chạy lại, nhưng consumer vẫn thấy báo cáo phiên bản trước cho đến khi chunk thứ 10 hoàn tất và version mới được commit.

Nếu nghiệp vụ cho phép công bố từng phần, cần chọn **đơn vị công bố nhỏ hơn**, như từng partition/ngày hoặc micro-batch, kèm cờ completeness và yêu cầu nhất quán phù hợp. Không được âm thầm thay đổi hợp đồng từ “toàn lô hoặc không có gì” thành “thấy từng phần”.

## 6. Ví dụ Java: tính toán bằng Stream API và công bố một phiên bản file

Đoạn Java 17 dưới đây minh họa hai phần độc lập: tính tổng theo nhóm bằng Collections/Stream API, sau đó ghi dữ liệu của một phiên bản vào file riêng và **đổi con trỏ `CURRENT` bằng atomic move**. Ví dụ giả định một writer duy nhất, filesystem cục bộ hỗ trợ `ATOMIC_MOVE` trên cùng volume, các khóa nhóm đã được kiểm tra và dữ liệu đầu vào là snapshot ổn định.

```java
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

public class VersionedReport {
    record Order(String group, BigDecimal amount, boolean valid) {}

    static Map<String, BigDecimal> summarize(List<Order> snapshot) {
        return snapshot.stream()
                .filter(Order::valid)
                .collect(Collectors.groupingBy(
                        Order::group,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Order::amount,
                                BigDecimal::add)));
    }

    static void publish(Path root, String version, String serializedReport)
            throws IOException {

        // Version được xác định từ jobRunId/snapshot và kiểm tra trước khi dùng làm tên file.
        if (!version.matches("[A-Za-z0-9_-]{1,100}")) {
            throw new IllegalArgumentException("Invalid version");
        }
        Path versionsDir = root.resolve("versions");
        Files.createDirectories(versionsDir);

        // Ghi vào file tạm cùng filesystem, không công bố khi ghi dở.
        Path tmpData = versionsDir.resolve(version + "." + UUID.randomUUID() + ".tmp");
        Path finalData = versionsDir.resolve(version + ".txt");
        Files.writeString(tmpData, serializedReport, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);

        // Một version là bất biến: không ghi đè phiên bản đã tồn tại.
        if (Files.exists(finalData)) {
            Files.deleteIfExists(tmpData);
            throw new IllegalStateException("Version already exists: " + version);
        }

        try {
            Files.move(tmpData, finalData, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            Files.deleteIfExists(tmpData);
            throw new IOException("Atomic publish not supported by filesystem", e);
        }

        // Chỉ sau khi version đã ghi xong mới thay đổi con trỏ công bố.
        Path tmpPointer = root.resolve("CURRENT." + UUID.randomUUID() + ".tmp");
        Files.writeString(tmpPointer, version + "\n", StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
        try {
            Files.move(tmpPointer, root.resolve("CURRENT"),
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException e) {
            Files.deleteIfExists(tmpPointer);
            throw new IOException("Atomic pointer update not supported", e);
        }
    }

    public static void main(String[] args) throws IOException {
        List<Order> snapshot = List.of(
                new Order("books", new BigDecimal("100.00"), true),
                new Order("books", new BigDecimal("50.00"), true),
                new Order("games", new BigDecimal("200.00"), true),
                new Order("games", new BigDecimal("999.00"), false));

        Map<String, BigDecimal> totals = summarize(snapshot);
        String report = totals.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(e -> e.getKey() + "\t" + e.getValue())
                .collect(Collectors.joining("\n", "", "\n"));

        publish(Path.of("reports"), "run-20261129", report);
    }
}
```

Nếu thành công, report chỉ gồm `books=150.00` và `games=200.00`; mục `games=999.00` bị lọc vì `valid=false`. Reader đọc version được ghi trong `CURRENT` rồi mở file `versions/<version>.txt` tương ứng.

**Giới hạn cần hiểu rõ trước khi đưa vào production:**

- Đây là minh họa **công bố phiên bản trên local filesystem**, không phải một transaction phân tán. `Files.move(..., ATOMIC_MOVE)` yêu cầu backend hỗ trợ atomic rename; không mặc định áp dụng cho object storage, volume khác hoặc hệ thống file ảo.
- Mã giả định **một writer duy nhất** và tên version mới; việc kiểm tra `Files.exists` không thay thế được khóa phân tán hay compare-and-swap nếu nhiều writer cạnh tranh. Khi restart với cùng version cần quy trình đối chiếu nội dung/checksum và phục hồi idempotent thay vì ghi đè.
- Để đảm bảo **durability sau mất điện**, cần cơ chế flush dữ liệu và metadata thích hợp với filesystem (chẳng hạn `FileChannel.force` và đồng bộ thư mục theo khả năng hệ điều hành), cùng thử nghiệm crash thực tế. Atomic rename và durability là hai thuộc tính khác nhau.
- Demo nối chuỗi tab chỉ phù hợp khi giá trị khóa không chứa ký tự phân cách; production nên dùng serializer/CSV chuẩn với escaping hoặc định dạng có schema, checksum và manifest.
- Mã chưa lưu checkpoint, chưa quản lý nguồn/offset, chưa tự retry hay dọn rác. Mục tiêu là tách rõ **tính toán** khỏi **thao tác công bố** và ngăn reader nhìn thấy file đang được ghi dở.

Nếu output nằm trong cơ sở dữ liệu quan hệ, có thể thay cơ chế con trỏ file bằng giao dịch: ghi/upsert vào bảng phiên bản, đối soát, rồi trong một transaction đổi bản ghi “active version” và commit. Trường hợp cần commit nhiều bảng/hệ thống độc lập, phải dùng phương án có cam kết liên hệ giữa các sink thay vì giả định mỗi thao tác riêng lẻ tạo ra atomicity toàn cục.

## 7. Streaming: vị trí đọc, trạng thái và kết quả phải phối hợp

Một consumer streaming có thể đọc log bất biến, cập nhật trạng thái tổng hợp theo khóa/window rồi ghi xuống sink. Sau mỗi lỗi, engine cần khôi phục sao cho output không mất hoặc trùng ngoài hợp đồng.

Hãy xét một sự kiện `E100`:

```text
A. Nhận E100
B. Cập nhật tổng doanh thu trong state
C. Ghi/commit kết quả vào sink
D. Lưu checkpoint hoặc commit offset
```

Các điểm chết điển hình:

| Vị trí xảy ra lỗi | Điều còn lại | Rủi ro khi restart |
|---|---|---|
| Trước B | E100 chưa được phản ánh trong state | Cần đọc lại E100 |
| Sau B, trước checkpoint | State mới chỉ trong RAM | Phục hồi từ snapshot cũ và đọc lại |
| Sau C, trước D | Sink có thể đã chứa tác động của E100, offset cũ | Đọc lại E100 có thể ghi **trùng** |
| Sau D nhưng chưa có C bền vững | Offset có thể đã tiến nhưng output còn thiếu | E100 có thể **bị mất** khỏi sink |
| Khi checkpoint đang ghi dở | Có snapshot một phần | Phải bỏ checkpoint chưa hoàn tất và khôi phục từ checkpoint hợp lệ trước đó |

Vì thế chỉ “commit offset định kỳ” không đủ để bảo đảm xử lý chính xác. Với stateful streaming, checkpoint phải gắn **vị trí nguồn với state**, đồng thời phối hợp sink commit hoặc yêu cầu sink xử lý trùng một cách an toàn.

### Ba mức cam kết thường gặp

- **At-most-once:** có thể mất dữ liệu sau lỗi nhưng không chủ động phát lại; phù hợp một số đo đạc không quan trọng, không phù hợp đối soát tài chính.
- **At-least-once:** bản ghi đã tiếp nhận được xử lý lại nếu cần, có thể tạo hiệu ứng trùng tại sink. Cần **idempotency/dedup** để có kết quả nghiệp vụ đúng.
- **Exactly-once effect:** một sự kiện hợp lệ tạo đúng một hiệu ứng quan sát được trên output trong phạm vi ranh giới đã khai báo. Cần checkpoint/state nhất quán **và** transaction/idempotency ở mọi sink liên quan; khái niệm “exactly once” của một engine không tự động bảo đảm cho API, email, database hay file bên ngoài nó.

Một sink upsert theo khóa ổn định (`eventId`, `windowKey+version` hoặc khóa kết quả nghiệp vụ phù hợp) có thể khiến việc xử lý lại cùng sự kiện trở nên an toàn. Nhưng **upsert tổng đã tính** khác với **cộng thêm vào tổng**: chạy lại câu lệnh `total = total + amount` vẫn có thể đếm hai lần nếu không có khóa idempotency/transaction. Cần quyết định semantics theo dạng output.

### Phối hợp checkpoint và transaction của sink

Một engine có thể sử dụng quy trình khái niệm:

```text
[Tiêu thụ input & cập nhật state]
             |
             v
[Chuẩn bị snapshot và transaction sink cho checkpoint k]
             |
             v
[Checkpoint k hoàn tất bền vững trên toàn pipeline]
             |
             v
[Commit transaction/phiên bản output liên quan k]
             |
             v
[Reader thấy output đã commit; nguồn được ghi nhận tiến độ an toàn]
```

Vị trí chính xác của sink commit, source acknowledgement và các bước phục hồi transaction phụ thuộc engine/connector. Trong hai-phase commit, nếu checkpoint hoàn tất nhưng sink transaction chưa commit vì crash, khi restart hệ thống cần metadata để **hoàn tất hoặc hủy giao dịch đúng cách**; nếu không, output có thể thiếu hoặc xuất hiện hai lần.

Không thực hiện “đánh dấu checkpoint hoàn tất” bằng cách chỉ kiểm tra từng worker đã tự ghi file. Phải bảo đảm tất cả operator và vị trí nguồn thuộc **cùng checkpoint ID**, đồng thời lỗi giữa các bước có đường phục hồi xác định.

## 8. Cửa sổ thời gian và kết quả sơ bộ/cuối cùng

Trong streaming event-time, tổng theo phút có thể phải chờ watermark vượt qua thời điểm kết thúc cửa sổ. Có thể xuất **kết quả sơ bộ (provisional)** sớm, sau đó xuất **bản điều chỉnh** khi sự kiện đến muộn.

Ví dụ cửa sổ doanh thu `[10:00,10:01)`:

| Thời điểm quan sát | Sự kiện đã nhận | Kết quả | Trạng thái |
|---|---|---:|---|
| 10:01:02 | E1 = 100 | 100 | Sơ bộ |
| 10:01:15 | E2 = 200 (event time 10:00:58) | 300 | Cập nhật |
| Sau khi watermark và chính sách lateness cho phép chốt | Không còn late event được chấp nhận theo hợp đồng | 300 | Cuối cùng theo chính sách |

Ví dụ không hàm ý hệ thống chắc chắn đã nhận tất cả sự kiện trên đời; trạng thái **FINAL** chỉ có nghĩa là dữ liệu đã được kết thúc theo **chính sách tiến độ và lateness đã công bố**. Nếu có điều chỉnh lịch sử ngoài khoảng lateness, phải phát phiên bản sửa/đối soát riêng.

Một khóa output hữu ích có thể là `(metric, windowStart, windowEnd, dimensionKey)` với `version` tăng dần. Reader có thể dùng:

- **Last-write-wins theo version có thứ tự hợp lệ**, chỉ khi cơ chế so sánh phiên bản và concurrency được bảo đảm.
- **Upsert giá trị tổng mới**, tránh cộng chồng mỗi lần cửa sổ phát lại.
- **Changelog/retraction**, nếu downstream hỗ trợ thu hồi giá trị cũ rồi áp dụng giá trị mới.
- **Snapshot theo version**, khi consumer cần một bản báo cáo đã chốt và không muốn thấy cập nhật từng phần.

Checkpoint phải giữ lại state và timer liên quan đến cửa sổ còn hoạt động; không dọn state trước khi chính sách late data và phiên bản output hoàn tất. Nếu giữ quá lâu, số khóa và cửa sổ tăng khiến RAM/đĩa checkpoint phình to. Thiết kế **watermark, state TTL, allowed lateness, backpressure** cần thống nhất với đơn vị công bố.

## 9. Join và aggregate: nơi dễ bị mất nhất quán

### Join có trạng thái

Giả sử hai stream `orders` và `payments` đến lệch thứ tự. Pipeline join theo `orderId` để tính doanh thu đã thanh toán. Nếu checkpoint chỉ giữ phía `orders` mà không lưu các payment đang chờ, restart có thể làm thiếu ghép cặp.

Một checkpoint hợp lệ cần bảo toàn trạng thái hai phía (hoặc cho phép replay nguồn dữ liệu của cả hai), giới hạn thời gian lưu bản ghi đang chờ, quy tắc late join, trạng thái dedup và watermark/offset tương ứng.

### Aggregate tăng dần

Nếu state đang là `sum=100` sau E1 và E2 có `amount=200`:

- Sau xử lý E2, state = 300.
- Nếu sink đã cộng thêm 200 nhưng checkpoint chưa tiến, E2 sẽ được phát lại.
- Nếu code tiếp tục `sum += 200` trên state đã được phục hồi chứa 300, hoặc sink lại cộng 200, kết quả thành 500.

Giải pháp phụ thuộc nơi lưu state và sink: khôi phục state/offset nhất quán, chống trùng theo event ID, hoặc ghi **giá trị tuyệt đối được gắn version** của aggregate theo cửa sổ thay vì phát lệnh cộng không idempotent. Đặt checkpoint sau `collect` nhưng trước khi output hoàn tất không tự giải quyết bài toán này.

### Java Collections/Stream API là công cụ tính toán, không tự tạo commit boundary

`stream().filter(...).map(...).collect(...)` không cung cấp transaction, checkpoint phân tán hay cam kết đúng một lần. Với batch nhỏ, có thể tính aggregate trong RAM rồi công bố nguyên phiên bản. Với dữ liệu lớn hoặc streaming liên tục, cần quản lý snapshot/chunk, state bền vững, sink và nguồn độc lập với Java Stream API.

Cần tránh collector có side effect trên hệ thống ngoài ngay trong `map`/`peek`, ví dụ gửi request ghi dữ liệu đến database khi đang tính toán: nếu pipeline thất bại giữa chừng, khó xác định output nào đã ghi để replay. Nên tách **pure transformation** khỏi **stage/commit side effect** có định danh và retry policy.

## 10. Điểm kiểm tra với xử lý phân tán

Khi một pipeline có nhiều worker, mỗi worker có thể đang xử lý các partition và tốc độ khác nhau. Checkpoint phải xử lý đồng thời:

- **Partition ownership:** worker nào đang sở hữu partition tại checkpoint; cân bằng lại partition sau khôi phục có được phép không?
- **State theo khóa:** state nào nằm trên worker cũ và chuyển sang worker mới như thế nào; metadata schema/serializer version có tương thích không?
- **In-flight records:** record đang ở giữa hai toán tử khi chụp checkpoint được replay hay được lưu vào snapshot?
- **Shuffle và skew:** partition có khóa nóng làm checkpoint/barrier đến trễ; timeout checkpoint xử lý ra sao?
- **Sink nhiều đích:** nếu cần công bố đồng thời vào database và object storage, thứ tự commit nào bảo đảm consumer không nhìn thấy phiên bản nửa mới nửa cũ?
- **Quyền commit:** dùng epoch, fencing token hoặc coordinator phù hợp để ngăn worker cũ (zombie) commit output sau khi một worker mới đã nhận trách nhiệm.

Tăng số worker có thể giúp throughput nhưng cũng tăng chi phí checkpoint state, mạng, coordinator và lượng dữ liệu in-flight. Nếu một worker chậm kéo dài barrier alignment, hệ thống có thể sinh backlog và trễ cửa sổ. Đó là lý do kiểm thử phải bao gồm **mất worker, rebalance, checkpoint thất bại và sink chậm**, không chỉ đo throughput bình thường.

Với nhiều sink không hỗ trợ transaction chung, có thể áp dụng **logical publish manifest** chỉ chuyển trạng thái thành PUBLISHED khi tất cả sink đã chuẩn bị xong, và buộc consumer chỉ đọc dữ liệu theo manifest/version. Nếu consumer tự đọc thẳng từng sink mà không kiểm tra phiên bản, manifest sẽ không đủ để bảo đảm tính nhất quán toàn cục.

## 11. Các kiểu lỗi và cách phục hồi

| Tình huống lỗi | Phục hồi an toàn | Điều phải kiểm tra |
|---|---|---|
| Worker chết trước khi ghi checkpoint | Khôi phục checkpoint hoàn tất trước đó và replay input | Không bỏ qua record chưa được phản ánh trong state |
| Ghi checkpoint chỉ được một phần | Bỏ bản checkpoint chưa hoàn tất, dùng snapshot hợp lệ cũ | Metadata/checksum và trạng thái completion rõ ràng |
| Output ghi staging nhưng chưa commit | Tiếp tục/kiểm tra version staging hoặc xóa theo retention | Consumer không nhìn thấy bản dở dang |
| Output đã commit, source offset chưa cập nhật | Replay nhưng sink idempotent hoặc transaction recovery | Không tạo hai hiệu ứng nghiệp vụ |
| Source offset đã tiến, output chưa bền | Thiết kế lại thứ tự/coordination; khôi phục từ checkpoint đúng | Không để mất dữ liệu sau vị trí đã ack |
| Sink commit thành công nhưng client bị timeout | Truy vấn trạng thái commit bằng transaction/version ID trước khi retry | Retry không tạo bản sao khác |
| Retry liên tục vì dependency hỏng | Backoff giới hạn, circuit breaker/backpressure, dead-letter theo hợp đồng | Queue không tăng vô hạn, lỗi vẫn quan sát được |
| Schema state đổi giữa hai bản deploy | Migration hoặc chọn checkpoint tương thích, có rollback rõ ràng | Không giải mã state cũ bằng định dạng sai |
| Worker cũ hoạt động lại sau failover | Fencing/epoch và quyền commit mới | Worker cũ không được công bố output lỗi thời |
| Checkpoint store không truy cập được | Dừng tiến độ ack/commit khi không có cơ chế an toàn | Không tự tiếp tục với trạng thái vô căn cứ |

**Khả năng replay là điều kiện của nhiều kế hoạch phục hồi.** Nếu nguồn chỉ là một socket không lưu lịch sử, checkpoint offset không giúp đọc lại những bản ghi đã biến mất. Phải xem xét log lưu bền vững, lưu trữ raw event hoặc cơ chế at-most-once có chấp nhận mất dữ liệu. Đồng thời, retention của nguồn phải lớn hơn thời gian dừng và độ lùi cần replay theo hợp đồng.

## 12. Chọn tần suất checkpoint và giới hạn tài nguyên

Checkpoint mỗi sự kiện thường làm tăng I/O và overhead; checkpoint quá thưa khiến phải replay nhiều dữ liệu sau lỗi, tăng thời gian khôi phục.

Ví dụ giả định nguồn ổn định **2.000 sự kiện/giây**:

| Chu kỳ checkpoint | Số sự kiện có thể cần replay nếu lỗi ngay trước checkpoint tiếp theo, chỉ xét phần thời gian |
|---|---:|
| 5 giây | Xấp xỉ 10.000 |
| 30 giây | Xấp xỉ 60.000 |
| 2 phút | Xấp xỉ 240.000 |

Đây chỉ là **ước lượng tối đa theo công suất đầu vào và khoảng checkpoint** trong mô hình đơn giản, không bao gồm in-flight, bản checkpoint bị bỏ và thời gian restart. Chi phí replay thực tế phụ thuộc vị trí ghi snapshot, throughput khi catch-up, join state, sink và khả năng đọc lại input.

Các quyết định tài nguyên thường cần cân bằng:

| Tham số | Giảm giá trị | Tăng giá trị |
|---|---|---|
| Checkpoint interval | Ít replay hơn nhưng nhiều I/O, CPU và write amplification | Ít I/O hơn nhưng recovery lâu hơn, rủi ro chậm backlog |
| State retention/TTL | Tiết kiệm RAM/đĩa nhưng có thể không xử lý late event | Khả năng sửa dữ liệu muộn tốt hơn, state phình ra |
| Số snapshot lưu lại | Ít chi phí lưu trữ nhưng ít khả năng fallback | Có nhiều điểm phục hồi nhưng tốn storage |
| Số task đồng thời | Ít tranh chấp, throughput có thể thấp | Có thể tăng throughput nhưng cũng tăng contention và checkpoint overhead |
| Queue/buffer giới hạn | Áp dụng backpressure sớm | Hấp thu burst tốt hơn nhưng tăng RAM và thời gian chờ |

Chọn checkpoint frequency theo **recovery point objective (RPO)** và **recovery time objective (RTO)** mà hệ thống cần đạt, đồng thời đo độ trễ xử lý ở tải bình thường và burst. Với nguồn có replay và sink idempotent, mục tiêu RPO có thể hướng tới không mất dữ liệu đã xác nhận nhưng RTO vẫn tăng do replay lớn.

Khi checkpoint không theo kịp tốc độ trạng thái sinh ra, không nên tăng buffer vô hạn. Giảm tốc độ nhận, điều chỉnh kích thước batch/checkpoint, dùng incremental snapshot, chia state theo partition hoặc tối ưu serializer/storage dựa trên đo đạc. Nếu checkpoint thất bại liên tục, phải có ngưỡng cảnh báo và chính sách ngừng ack/nhận dữ liệu an toàn.

## 13. Hợp đồng thiết kế: nguồn, state, checkpoint và publication

Mẫu diễn đạt dưới đây là **hợp đồng kiến trúc tham khảo**, không phải cú pháp chạy trực tiếp của thư viện Java:

```yaml
pipeline: order-revenue-summary
mode: streaming
processing:
  stages: [normalize, validate, join-category, aggregate-window]
source:
  identity: orders-topic
  position: partition_and_next_offset
  replayable: true
  retention: aligned_with_recovery_objectives
state:
  keyed_by: category_and_event_time_window
  includes: [aggregate, dedup_ids, watermark, timers]
  version: 3
checkpoint:
  interval_seconds: 30
  storage: durable_checkpoint_store
  completion: consistent_source_positions_and_operator_state
  incomplete_snapshot: reject
sink:
  output_key: [category, window_start, window_end]
  write_mode: versioned_upsert
  retries: bounded_and_idempotent
publication:
  reader_visibility: committed_versions_only
  provisional_window_updates: allowed_with_version
  finalization: after_watermark_and_lateness_policy
  checkpoint_sink_coordination: required
failure_policy:
  restart_from: last_complete_compatible_checkpoint
  replay: from_checkpointed_source_positions
  unknown_sink_commit: reconcile_before_retry
observability:
  report: [checkpoint_success, replay_count, publish_lag, late_events]
```

Cần xác nhận thêm thời gian cho phép trễ, số bản ghi/trạng thái tối đa, retention cụ thể, quyền ghi, bản sao, giao dịch sink, các bộ đọc hiện hữu và khả năng rollback. Nếu sink không hỗ trợ versioned upsert hoặc transaction phối hợp, phải đổi thiết kế publication và mô tả mức bảo đảm thực tế. Không gắn nhãn “exactly once” chỉ vì có từ khóa đó trong cấu hình engine.

## 14. Quan sát, cảnh báo và kiểm thử

### Chỉ số vận hành cần ghi

| Metric | Ý nghĩa |
|---|---|
| `checkpoint_duration_seconds` | Thời gian tạo và hoàn tất checkpoint |
| `checkpoint_success_total` / `checkpoint_failure_total` | Tỷ lệ thành công, lỗi checkpoint |
| `last_successful_checkpoint_age_seconds` | Độ cũ của điểm phục hồi an toàn nhất |
| `checkpoint_state_bytes` | Kích thước state và mức tăng theo thời gian |
| `replayed_records_total` | Khối lượng phải xử lý lại sau sự cố |
| `sink_commit_failures_total` / `unknown_commit_total` | Các trường hợp commit lỗi hoặc không xác định |
| `published_version` / `publication_lag_seconds` | Phiên bản và độ trễ công bố kết quả |
| `unpublished_staging_bytes` | Dung lượng output dở dang, nguy cơ rò rỉ tài nguyên |
| `source_lag` / `queue_depth` | Backlog, dấu hiệu downstream hoặc checkpoint chậm |
| `duplicate_input_total` / `deduplicated_total` | Khả năng replay và chống xử lý trùng |
| `window_revision_total` / `late_event_total` | Mức độ công bố lại do dữ liệu muộn |
| `recovery_duration_seconds` | Thời gian từ lúc khởi động lại đến khi bắt kịp tiến độ |

Cần đo **end-to-end latency đến lúc kết quả được công bố**, không chỉ đo thời gian toán tử hoàn tất. Nếu checkpoint chạy đều nhưng publication lag tăng liên tục, pipeline vẫn có thể không đáp ứng hợp đồng độ trễ.

### Các kịch bản nghiệm thu nên thực hiện

1. **Happy path:** nhập dữ liệu mẫu đã biết, tính tổng bằng thuật toán chuẩn, kiểm tra output và manifest/version đúng.
2. **Crash trước checkpoint:** dừng sau khi cập nhật state trong RAM, khôi phục, bảo đảm không mất bản ghi.
3. **Crash trong checkpoint:** cố ý cắt ngang khi ghi snapshot; engine bỏ checkpoint chưa hoàn tất và chọn checkpoint hợp lệ trước đó.
4. **Crash sau sink commit, trước offset ack:** replay và xác nhận không cộng hai lần; đối soát số sự kiện input/output.
5. **Crash sau staging, trước công bố:** reader chỉ thấy phiên bản trước, staging không lộ.
6. **Crash ngay lúc đổi phiên bản:** reader phải thấy một phiên bản nhất quán; sau recovery trạng thái commit phải được tra cứu chính xác.
7. **Sink trả timeout sau khi thực tế đã commit:** kiểm tra giao dịch/version ID trước khi retry.
8. **Nhiều writer cạnh tranh:** fencing hoặc compare-and-swap ngăn writer cũ ghi đè kết quả mới.
9. **Late event và replay cửa sổ:** kết quả sơ bộ/điều chỉnh/cuối cùng có version và không bị cộng lặp.
10. **State lớn, partition lệch và backpressure:** đo checkpoint duration, RAM, disk, I/O, queue lag và phục hồi khi tải tăng.
11. **Thay đổi schema/state serializer:** thử restore checkpoint cũ bằng phiên bản mới có migration xác định.
12. **Khôi phục toàn bộ cluster:** thử nhiều worker chết cùng lúc để xác nhận checkpoint nhất quán và output bền vững.

**Phép đối soát quan trọng:** với mỗi snapshot/chunk/window, phân loại đầu vào thành accepted, filtered, quarantined, duplicate và processed; đối chiếu với khóa đầu ra, checksum, tổng/đếm đã biết và phiên bản công bố. Chỉ đếm “số request ghi sink thành công” không phát hiện được output đã ghi hai lần theo cùng một giao dịch nghiệp vụ.

## 15. Những lỗi thiết kế thường gặp

1. **Cập nhật offset trước khi bảo đảm state/output có thể phục hồi.** Crash có thể làm mất record đã được ack.
2. **Cho consumer đọc trực tiếp file đang ghi.** Consumer có thể thấy nửa batch, file dở dang hoặc dữ liệu chưa qua kiểm tra.
3. **Coi checkpoint là công bố.** Checkpoint chỉ chứng minh có trạng thái phục hồi; visibility của output phải có hợp đồng riêng.
4. **Ghi nhiều file rồi coi toàn bộ là atomic.** Cần manifest/transaction/con trỏ phiên bản có semantics rõ ràng.
5. **Replay bằng phép cộng không idempotent.** Retry có thể nhân đôi số liệu; cần dedup, transaction hoặc upsert giá trị có version.
6. **Chụp state từng worker mà không đồng bộ vị trí nguồn.** Checkpoint có thể trộn trạng thái từ những mốc logic khác nhau.
7. **Không phân biệt provisional và final.** Bản ghi muộn thay đổi tổng đã công bố nhưng consumer không biết số liệu đang được điều chỉnh.
8. **Giữ state/checkpoint/staging vô hạn.** Chi phí bộ nhớ và đĩa tăng không kiểm soát; phải đặt retention dựa trên khả năng replay và yêu cầu nghiệp vụ.
9. **Bỏ qua commit trạng thái không xác định.** Timeout sau gửi lệnh commit không nói được thao tác đã thất bại hay thành công; cần reconciliation trước khi retry.
10. **Tin rằng Java Stream API tự mang lại exactly-once.** Stream API cung cấp toán tử tính toán, còn cơ chế snapshot, giao dịch và công bố thuộc kiến trúc pipeline.

## 16. Checklist trước khi đưa pipeline vào vận hành

- [ ] Đã xác định **đơn vị công bố** (record, chunk, window, partition hay toàn báo cáo) và consumer chỉ nhìn thấy dữ liệu hoàn tất theo hợp đồng.
- [ ] Mỗi checkpoint gắn với source snapshot/offset, operator state, window/dedup state, phiên bản logic và checksum thích hợp.
- [ ] Checkpoint chỉ được coi hoàn tất khi ghi bền vững, nhất quán; snapshot ghi dở bị loại.
- [ ] Có chiến lược giữ staging riêng, kiểm tra chất lượng, công bố atomically bằng cơ chế backend thực sự hỗ trợ.
- [ ] Có cơ chế chống trùng/transaction/fencing phù hợp khi replay, retry, rebalance và khi sink commit không rõ kết quả.
- [ ] Đã định nghĩa xử lý late event, watermark, cập nhật cửa sổ, provisional/final và phiên bản output.
- [ ] Có retry/backpressure/retention giới hạn để checkpoint và state không làm cạn RAM/CPU/disk.
- [ ] Có phép đo checkpoint age, duration, failure, replay, publication lag, dữ liệu trùng và dữ liệu còn staging.
- [ ] Đã kiểm tra crash ở các ranh giới quan trọng, khôi phục nhiều worker, rollback schema và khôi phục sau lỗi lưu trữ.
- [ ] Người vận hành và consumer có cách xác nhận phiên bản nào đang PUBLISHED, phiên bản nào mới STAGED, và cách đối soát khi thất bại.

**Ghi nhớ:** **Checkpoint là nơi pipeline có thể khôi phục một cách nhất quán; ranh giới công bố là nơi consumer được phép tin và sử dụng kết quả.** Thiết kế tốt phải gắn hai nơi ấy với vị trí đầu vào, trạng thái xử lý và hiệu ứng của sink; sau crash hoặc replay vẫn cho ra kết quả đúng, trong giới hạn độ trễ và tài nguyên đã cam kết.
