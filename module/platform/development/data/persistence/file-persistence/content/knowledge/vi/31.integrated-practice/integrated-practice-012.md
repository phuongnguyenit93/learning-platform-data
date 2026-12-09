# Nghiệm thu bằng bất biến dữ liệu và bằng chứng phục hồi

Một hệ thống lưu trữ file chỉ được xem là đáng tin cậy khi có thể chứng minh dữ liệu vẫn đúng sau cập nhật đồng thời, lỗi I/O, process bị dừng đột ngột và quá trình khôi phục. Bài thực hành này ghép các kỹ thuật của module DATA_PERSISTENCE_FILE_PERSISTENCE thành một repository nhỏ, sau đó nghiệm thu bằng **bất biến dữ liệu có thể kiểm tra tự động** và **bằng chứng phục hồi có thể tái lập**.

Bạn sẽ xây dựng sổ kho vật tư chạy trên một filesystem local. Hệ thống hỗ trợ nhập hàng, xuất hàng và chuyển hàng giữa các vị trí. Mỗi thao tác được ghi vào journal append-only; trạng thái hiện hành được lưu thành các record có revision; snapshot giúp rút ngắn recovery; lock bảo vệ read-check-write; checksum và hash chain giúp phát hiện record bị hỏng hoặc bị sửa. Khi process chết giữa lúc cập nhật hai vị trí, recovery phải đưa repository về trạng thái phản ánh đầy đủ giao dịch đã commit.

Bài học thuộc chương **Thực hành tổng hợp**. Mục tiêu là làm cho chất lượng lưu trữ trở nên quan sát và kiểm chứng được: mỗi invariant phải có oracle, mỗi điểm crash phải có kịch bản, mỗi lần recovery phải tạo ra evidence và một kết quả nghiệm thu rõ ràng.

## 1. Kết quả cần đạt

Sau bài lab, bạn có thể:

- Chuyển yêu cầu nghiệp vụ thành invariant định lượng.
- Thiết kế key, record envelope, revision và operation ID ổn định.
- Ghi một giao dịch nhiều record bằng append-only journal và write-ahead protocol.
- Phân biệt thời điểm giao dịch được commit với thời điểm materialized record được cập nhật xong.
- Dùng lock trong JVM và file lock để tuần tự hóa writer.
- Tạo snapshot có checksum và checkpoint sequence.
- Khôi phục trạng thái từ snapshot cùng journal, kể cả khi crash giữa các lần ghi record.
- Kiểm tra corruption, truncated tail, sequence gap, duplicate operation và revision conflict.
- Thực hiện backup/restore drill và lưu bằng chứng đủ để người khác chạy lại.
- Ra quyết định PASS/FAIL dựa trên invariant và evidence thay vì chỉ nhìn log “application started”.

### Sản phẩm bàn giao

Khi hoàn thành, repository cần có:

1. Mã nguồn **InventoryRepository** và domain model.
2. Journal append-only có framing, sequence và integrity check.
3. Snapshot và materialized record files.
4. Recovery command chạy độc lập sau restart.
5. Bộ test happy path, concurrency, fault injection và restore.
6. Một test report có commit sequence, invariant results, failpoint, recovery outcome và checksum của evidence.

Bài tập dùng Java 17 trở lên để thống nhất cú pháp **record**, **HexFormat** và các API được minh họa. Nếu project dùng Java thấp hơn, thay cú pháp/API tương ứng nhưng giữ nguyên protocol và tiêu chí nghiệm thu.

## 2. Bối cảnh nghiệp vụ và phạm vi

Một kho có nhiều vị trí lưu trữ. Mỗi vị trí chứa số lượng của một SKU. Hệ thống hỗ trợ ba lệnh:

| Lệnh | Ý nghĩa | Thay đổi tồn kho |
|---|---|---|
| **RECEIVE** | Nhập hàng vào một vị trí | Vị trí đích tăng |
| **SHIP** | Xuất hàng khỏi một vị trí | Vị trí nguồn giảm |
| **TRANSFER** | Chuyển hàng giữa hai vị trí | Nguồn giảm, đích tăng |

Ví dụ, SKU **PART-42** có 12 đơn vị ở **BIN-A** và 5 đơn vị ở **BIN-B**. Chuyển 4 đơn vị từ A sang B phải tạo kết quả A = 8, B = 9. Tổng tồn kho của SKU vẫn là 17. Nếu process chết sau khi record của A đã được ghi nhưng trước khi record của B được ghi, trạng thái nhìn thấy trên hai file có thể tạm thời lệch nhau; lần recovery kế tiếp phải hoàn tất giao dịch đã commit để cả hai vị trí trở về kết quả hợp lệ.

Bài lab dùng số lượng nguyên dương để tránh sai số làm tròn. Không cho phép tồn kho âm. Mọi lệnh có **operationId** do caller tạo trước khi gửi; nếu caller timeout và gửi lại cùng lệnh, repository phải nhận diện lần retry.

### Phạm vi triển khai

- Một repository root trên local filesystem.
- Nhiều thread trong một JVM và có thể có nhiều JVM cùng truy cập root.
- Một writer protocol dùng global exclusive lock để đơn giản hóa transaction nhiều vị trí.
- Một journal append-only và snapshot current.
- Các file record theo từng cặp **(sku, bin)** là materialized view có thể dựng lại từ journal.
- Không giả định filesystem cung cấp transaction đa file.
- Không giả định **FileLock** có semantics distributed lock trên NFS/SMB hoặc cloud mount.

Trong production, có thể phân vùng lock theo SKU hoặc aggregate để tăng throughput, nhưng chỉ sau khi đã chứng minh protocol không tạo deadlock và vẫn bảo vệ invariant liên record.

## 3. Mô hình dữ liệu và bất biến nghiệm thu

Đây là phần quan trọng nhất của bài. Trước khi viết storage code, hãy ghi các invariant dưới dạng công thức và xác định nguồn dữ liệu độc lập dùng để kiểm tra chúng.

### 3.1. Invariant nghiệp vụ

Với mỗi SKU **s** và vị trí **b**:

\[
stock(s,b) \geq 0
\]

Với mỗi SKU, tổng tồn kho hiện tại phải bằng tồn đầu kỳ cộng nhập trừ xuất:

\[
\sum_b stock(s,b)
=
opening(s) + received(s) - shipped(s)
\]

Giao dịch **TRANSFER** chỉ di chuyển hàng giữa các vị trí, vì vậy không làm thay đổi tổng của SKU. Với mỗi lần chuyển từ A sang B số lượng **q**:

\[
stock'(s,A)=stock(s,A)-q
\]

\[
stock'(s,B)=stock(s,B)+q
\]

và:

\[
\sum_b stock'(s,b)=\sum_b stock(s,b)
\]

Một lệnh **SHIP** chỉ hợp lệ nếu vị trí nguồn có đủ số lượng trước khi commit. Một lệnh **TRANSFER** yêu cầu nguồn và đích khác nhau, **q > 0**, cả hai key hợp lệ và nguồn có ít nhất **q** đơn vị.

### 3.2. Invariant lưu trữ và giao dịch

| ID | Invariant | Oracle kiểm tra |
|---|---|---|
| I-01 | Không có số lượng âm | Duyệt toàn bộ state theo SKU/bin |
| I-02 | Tổng tồn = opening + receive - ship | Tính lại từ transaction ledger |
| I-03 | Transfer bảo toàn tổng SKU | So sánh tổng trước/sau từng transfer |
| I-04 | Mỗi operationId chỉ đại diện một command | Idempotency index từ journal |
| I-05 | Sequence giao dịch liên tục, không trùng | Scan journal từ sequence đầu |
| I-06 | Hash chain nối đúng transaction trước/sau | Tính lại SHA-256 theo canonical bytes |
| I-07 | Revision của mỗi record tăng theo mutation đã commit | So sánh materialized record với replay state |
| I-08 | Mỗi transaction có tất cả mutation hoặc không mutation nào | Replay transaction frame nguyên vẹn |
| I-09 | Snapshot khớp journal tới checkpoint sequence | So sánh checkpoint hash và state digest |
| I-10 | Materialized records khớp state sau replay | Rebuild độc lập rồi so sánh digest |
| I-11 | Retry cùng operation ID không nhân đôi thay đổi | Gửi lại command và so sánh sequence/state |
| I-12 | Corruption không bị diễn giải thành NotFound | Test lỗi phải nhận đúng typed error |

Không chỉ kiểm tra I-01 sau khi chạy xong. Một hệ thống có thể có số lượng không âm nhưng đã làm mất một giao dịch. Cần kiểm tra cả cân bằng tồn kho, sequence, hash chain, idempotency và tính đầy đủ của transaction.

### 3.3. Invariant về commit

Một transaction được xem là committed khi toàn bộ transaction frame hợp lệ đã được append và **FileChannel.force(true)** trên journal hoàn tất thành công. Sau mốc này, recovery phải giữ giao dịch, kể cả khi process chết trước khi ghi xong các record view.

API chỉ trả kết quả thành công sau khi commit durable và bước materialization theo contract đã hoàn tất. Nếu journal đã force nhưng materialization gặp lỗi, giao dịch đã commit; repository phải báo trạng thái cần recovery hoặc kết quả chưa xác định cho caller, tuyệt đối không giả vờ rollback. Caller retry cùng **operationId** để nhận lại kết quả đã commit.

Một lỗi xảy ra trước khi **force** trả về có thể tạo kết quả chưa xác định: sau restart, frame hoàn chỉnh có thể còn trên filesystem và được replay, hoặc frame cuối có thể bị truncate. Idempotency key giúp caller truy vấn/retry an toàn khi không biết commit đã xảy ra hay chưa.

## 4. Cấu trúc repository và ranh giới dữ liệu

Tạo một root riêng cho mỗi môi trường chạy. Không trộn file dữ liệu với source code, log ứng dụng hoặc file tạm của hệ điều hành.

~~~text
inventory-store/
  repository.lock
  journal/
    inventory.wal
  snapshots/
    current.snapshot
    previous.snapshot
  records/
    3a/
      7f/
        <stock-storage-id>.record
  staging/
  quarantine/
  backups/
~~~

| Thành phần | Vai trò | Nguồn sự thật? |
|---|---|---|
| **repository.lock** | Tuần tự hóa writer giữa các process | Không |
| **inventory.wal** | Transaction đã commit và lịch sử thay đổi | Có |
| **current.snapshot** | State tại checkpoint sequence | Có, cho prefix đã checkpoint |
| **previous.snapshot** | Bản snapshot dự phòng | Có thể dùng khi current hỏng |
| **records/** | Record hiện hành theo SKU/bin để đọc nhanh | Không, có thể rebuild |
| **staging/** | Temp file chưa publish | Không |
| **quarantine/** | Bytes/file lỗi được giữ để điều tra | Không |
| **backups/** | Bản backup theo manifest | Là bản sao phục hồi |

Journal là nguồn sự thật cho các transaction đã commit. Snapshot là một checkpoint của state được dựng từ journal. Record trong **records/** là materialized view; nếu crash làm một record mới và một record cũ cùng tồn tại, recovery có thể dựng lại cả cây record từ snapshot và journal.

Bài lab giữ toàn bộ journal trong thời gian nghiệm thu để việc replay và dựng idempotency index đơn giản. Không truncate journal ngay sau khi tạo snapshot. Nếu mở rộng sang WAL segment rotation, chỉ xóa segment sau khi snapshot mới và metadata rotation đã durable, có backup phù hợp và recovery biết chính xác segment đầu tiên còn cần đọc.

### 4.1. Storage key và path

Storage key của một record là cặp canonical **(sku, bin)**. Không dùng tên file do caller truyền vào. Tạo canonical bytes có length-prefix hoặc delimiter không thể xuất hiện trong component, sau đó băm SHA-256 để sinh storage ID. Record vẫn lưu đầy đủ SKU và bin để xác minh identity khi đọc.

~~~java
import java.text.Normalizer;
import java.util.Objects;

final class KeyCanonicalizer {
    private KeyCanonicalizer() {}

    static String canonicalPart(String value) {
        Objects.requireNonNull(value, "Key component không được null");
        String canonical = Normalizer.normalize(value.strip(), Normalizer.Form.NFC);
        if (canonical.isEmpty() || canonical.codePoints().anyMatch(Character::isISOControl)
                || canonical.contains("/") || canonical.contains("\\")
                || canonical.contains(":")) {
            throw new IllegalArgumentException("Key component không hợp lệ");
        }
        return canonical;
    }
}

record StockKey(String sku, String bin) {
    StockKey {
        sku = KeyCanonicalizer.canonicalPart(sku);
        bin = KeyCanonicalizer.canonicalPart(bin);
        if (sku.isBlank() || bin.isBlank()) {
            throw new IllegalArgumentException("SKU/bin không được rỗng");
        }
    }
}
~~~

Quy tắc canonicalization phải được dùng thống nhất ở command validation, path mapping, record envelope và journal. Thư mục root phải do service account quản lý. Kiểm tra normalize/startsWith chỉ ngăn path traversal ở mức lexical; nó không tự chống symbolic link độc hại hoặc TOCTOU.

## 5. Domain model và transaction envelope

Một command mang đủ thông tin để repository có thể xác thực, thực hiện và nhận diện retry.

~~~java
import java.util.Objects;
import java.util.Map;
import java.util.UUID;

enum MovementType {
    RECEIVE, SHIP, TRANSFER
}

record InventoryCommand(
    UUID operationId,
    MovementType type,
    String sku,
    String fromBin,
    String toBin,
    long quantity,
    Map<StockKey, Long> expectedRevisions
) {
    InventoryCommand {
        Objects.requireNonNull(operationId);
        Objects.requireNonNull(type);
        Objects.requireNonNull(sku);
        Objects.requireNonNull(expectedRevisions);
        expectedRevisions = Map.copyOf(expectedRevisions);
    }
}
~~~

Quy tắc validation:

- **operationId** bắt buộc và được caller giữ nguyên qua mọi retry.
- **sku** và các bin được canonicalize trước khi tạo key.
- **quantity** phải lớn hơn 0.
- **RECEIVE** chỉ có toBin; **SHIP** chỉ có fromBin; **TRANSFER** cần cả hai bin và fromBin khác toBin.
- **expectedRevisions** phải có đúng các key bị tác động. Revision của một key chưa có record được xem là 0.
- Không nhận revision âm hoặc giá trị vượt giới hạn.
- Không cho phép một command tự khai báo schema/format version hoặc storage path.

Một transaction đã serialize có thể chứa nhiều mutation. Transfer tạo hai mutation trong cùng frame:

~~~text
transaction:
  sequence: 104
  operationId: 2e2...9a
  commandHash: sha256(canonical-command)
  changes:
    - key: (PART-42, BIN-A)
      expectedRevision: 8
      newRevision: 9
      delta: -4
      newQuantity: 8
    - key: (PART-42, BIN-B)
      expectedRevision: 3
      newRevision: 4
      delta: +4
      newQuantity: 9
  previousHash: ...
  transactionHash: ...
~~~

Đây là một transaction frame duy nhất. Recovery chỉ áp dụng toàn bộ frame khi framing, checksum, sequence, hash chain và các revision trước/sau đều hợp lệ. Không serialize hai mutation thành hai journal entry độc lập vì crash giữa hai entry sẽ làm transfer chỉ được áp dụng một nửa.

### 5.1. Phân biệt các loại version

| Trường | Tăng/thay đổi khi nào |
|---|---|
| Journal format version | Cách đóng gói frame thay đổi |
| Snapshot format version | Cách serialize snapshot thay đổi |
| Record format version | Envelope của materialized record thay đổi |
| Payload schema version | Cấu trúc dữ liệu nghiệp vụ thay đổi |
| Transaction sequence | Mỗi transaction commit tăng 1 |
| Record revision | Mỗi transaction tác động tới key đó tăng 1 |
| Key normalization version | Quy tắc chuẩn hóa SKU/bin thay đổi |

Không dùng timestamp làm sequence hoặc revision. Đồng hồ có thể lệch, trùng millisecond hoặc lùi. Sequence là thứ tự commit toàn repository; revision là thứ tự thay đổi của từng StockKey.

### 5.2. Record hiện hành

Mỗi record có thể chứa:

~~~json
{
  "recordFormatVersion": 1,
  "schemaVersion": 1,
  "keyNormalizationVersion": 1,
  "sku": "PART-42",
  "bin": "BIN-A",
  "revision": 9,
  "quantity": 8,
  "lastAppliedSequence": 104,
  "checksumAlgorithm": "SHA-256",
  "checksum": "..."
}
~~~

Checksum phải được tính trên canonical envelope bytes và các field quan trọng như key, revision, quantity, lastAppliedSequence. Nếu threat model có actor có thể sửa cả record và checksum, dùng HMAC hoặc chữ ký với secret/key được bảo vệ bên ngoài record. Hash không tự xác thực nguồn tạo file.

## 6. Write protocol: từ command tới commit

Dùng một global writer lock cho phiên bản lab. Lock này giữ trọn quá trình kiểm tra revision, append journal và materialize record để hai process không thể cùng quyết định dựa trên một state cũ.

~~~mermaid
flowchart TD
    A[Nhận command] --> B[Validate và canonicalize]
    B --> C[Lấy JVM lock]
    C --> D[Lấy OS file lock]
    D --> E[Refresh state từ journal]
    E --> F{operationId đã tồn tại?}
    F -- Cùng command hash --> G[Trả kết quả cũ]
    F -- Cùng ID, khác hash --> H[Idempotency conflict]
    F -- Chưa có --> I[Kiểm tra revision và invariant]
    I --> J[Tạo transaction frame]
    J --> K[Append đầy đủ frame]
    K --> L[force(true) journal]
    L --> M[Commit durable]
    M --> N[Atomic replace các record view]
    N --> O[Kiểm tra view và trả kết quả]
    G --> P[Nhả lock]
    H --> P
    O --> P
~~~

Thứ tự các bước là một phần của correctness contract:

1. Validate command và tính canonical command hash.
2. Lấy JVM lock dùng chung cho mọi repository instance cùng root.
3. Lấy OS file lock trên **repository.lock**.
4. Đọc/replay phần journal mới kể từ sequence hiện tại để refresh state.
5. Tra cứu **operationId**. Nếu đã có cùng command hash, trả lại kết quả cũ; nếu payload khác, báo idempotency conflict.
6. Kiểm tra expected revision của mọi StockKey bị tác động.
7. Tạo state candidate trong memory và kiểm tra quantity không âm, tổng kho và các domain invariant.
8. Tạo sequence tiếp theo, transaction hash và frame checksum.
9. Append toàn bộ frame vào journal và gọi **force(true)**.
10. Từ đây transaction được xem là committed.
11. Atomic replace các materialized record bị tác động.
12. Kiểm tra record view có revision, quantity và lastAppliedSequence khớp candidate.
13. Trả kết quả thành công rồi nhả lock.

Không trả success trước bước 9. Không sửa record view trước bước 9. Nếu bước 11 thất bại sau khi journal đã force, transaction vẫn committed; đánh dấu projection cần recovery và trả lỗi có ngữ nghĩa “commit đã durable nhưng view chưa cập nhật”. Không cố xóa journal frame để giả vờ rollback.

### 6.1. Append một frame hoàn chỉnh

Ví dụ cấu trúc frame nhị phân:

~~~text
+----------------------+----------------------+
| Magic (4 bytes)      | "IWAL"               |
| Format version       | unsigned short       |
| Payload length       | bounded integer      |
| Transaction payload  | length bytes         |
| CRC32C               | 4 bytes              |
+----------------------+----------------------+
~~~

Parser phải kiểm tra payload length không âm, không vượt **MAX_FRAME_BYTES** và tổng độ dài không overflow trước khi cấp phát buffer. Nếu EOF xảy ra trước khi đủ số bytes của frame cuối, phân loại là incomplete tail; không cấp phát theo một length không giới hạn lấy từ file.

Payload chứa sequence, operationId, command hash, mutation list, previous hash và transaction hash. CRC32C giúp phát hiện frame bị xé hoặc hỏng ngẫu nhiên; SHA-256 chain nối các transaction. Nếu cần chống sửa có chủ đích, dùng HMAC với key quản lý ngoài journal.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class WalAppender {
    static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written < 0) {
                throw new IOException("Channel đóng khi đang ghi");
            }
            if (written == 0) {
                Thread.onSpinWait();
            }
        }
    }

    static void appendAndForce(Path wal, byte[] frame) throws IOException {
        try (FileChannel channel = FileChannel.open(
                wal,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE)) {

            channel.position(channel.size());
            writeFully(channel, ByteBuffer.wrap(frame));
            channel.force(true);
        }
    }
}
~~~

Đoạn code chỉ là skeleton cho single writer đã giữ repository lock. **encodeFrame** phải giới hạn payload length, encode theo byte order cố định và thêm CRC32C. Không dùng **Files.write(..., APPEND)** từ nhiều writer không khóa rồi giả định một transaction frame lớn luôn được ghi như một thao tác nguyên tử.

**FileChannel.force(true)** được đặc tả để yêu cầu ghi các cập nhật file ra storage theo semantics của provider; phạm vi bảo đảm khác nhau giữa local device và network/virtual provider. Bài lab phải ghi rõ filesystem/provider đã dùng và không suy rộng kết quả local sang NFS, SMB hoặc cloud mount.

Khi tạo journal lần đầu, việc tạo file cũng tạo directory entry. Nếu durability contract bao gồm mất nguồn ngay sau khởi tạo, cần pre-create journal trong bước provisioning và force metadata thư mục theo khả năng của platform/provider. **FileChannel.force(true)** trên file không tự chứng minh directory entry của file mới đã durable.

### 6.2. Hash chain và canonical bytes

Transaction hash được tính theo quy tắc cố định:

\[
H_n = SHA256(H_{n-1} \; || \; Canonical(Transaction_n))
\]

Canonical transaction bytes phải có:
- Byte order cố định cho integer.
- UTF-8 và length-prefix cho string.
- UUID theo thứ tự byte được tài liệu hóa.
- Danh sách mutation được sort theo StockKey canonical.
- Timestamp dùng đơn vị được xác định rõ.
- Không dùng toString mặc định hoặc thứ tự iteration của HashMap.

Hash chain phát hiện transaction bị thay đổi hoặc bị bỏ khỏi giữa journal nếu checkpoint hash được tin cậy. Nó không thay thế checksum framing và không ngăn attacker có quyền viết lại toàn bộ journal nếu không có HMAC/signature hoặc anchor độc lập.

## 7. Recovery protocol sau process crash

Recovery chạy dưới cùng global lock như writer. Không cho request mới ghi dữ liệu khi repository đang replay hoặc rebuild record views.

### 7.1. Chọn snapshot có thể đọc

1. Đọc **current.snapshot** với giới hạn kích thước.
2. Kiểm tra magic, snapshot format version, framing và checksum.
3. Kiểm tra key, revision, quantity, sequence và state invariants bên trong snapshot.
4. Nếu current snapshot hỏng, thử **previous.snapshot**.
5. Nếu không có snapshot hợp lệ, có thể dựng từ opening state và journal đầy đủ.
6. Nếu journal đã được rotate mà không còn prefix cần thiết, phải có snapshot/anchor hợp lệ; nếu không, dừng và báo recovery failure.

Snapshot chứa **lastSequence**, **lastJournalHash**, state map và digest của canonical state. Không chấp nhận snapshot có sequence lớn hơn journal hoặc hash checkpoint không khớp.

### 7.2. Scan journal theo frame

Với lab giữ nguyên journal từ sequence đầu, recovery scan từ đầu để kiểm tra toàn bộ chain và dựng idempotency index. Khi gặp transaction có sequence lớn hơn snapshot checkpoint, apply vào state bắt đầu từ snapshot. Với các transaction trước hoặc bằng checkpoint, vẫn xác minh sequence/hash chain và xác nhận frame tại checkpoint có hash bằng **lastJournalHash** của snapshot.

Để kiểm tra snapshot stateDigest độc lập, test harness replay prefix từ opening fixture tới checkpoint và so sánh state digest; không chỉ tin checksum tự chứa trong snapshot.

Quy tắc xử lý lỗi:

| Tình trạng khi scan | Xử lý |
|---|---|
| EOF đúng ranh giới frame | Journal kết thúc bình thường |
| EOF giữa header hoặc body của frame cuối | Copy tail vào quarantine/evidence và force bản evidence trước; sau đó truncate về offset frame hợp lệ cuối cùng dưới lock, force journal |
| Frame đầy đủ nhưng CRC32C sai | Corruption; fail closed |
| Magic hoặc format version không hỗ trợ | Fail closed và báo lỗi rõ |
| Sequence gap/trùng hoặc previousHash sai | Corruption; không bỏ qua frame |
| Revision trước không khớp hoặc quantity âm | Transaction không hợp lệ; fail closed |
| operationId trùng với command hash khác | Idempotency/integrity conflict |
| operationId trùng dù command hash giống nhau | Journal vi phạm uniqueness; điều tra, không âm thầm replay lần hai |

Chỉ truncated tail ở cuối file mới có thể được xử lý như một lần ghi chưa hoàn tất. Một frame đầy đủ nhưng checksum sai có thể là corruption thật; tự động cắt bỏ frame đó sẽ che giấu mất dữ liệu.

### 7.3. Replay một transaction

Đối với từng transaction frame hợp lệ:

1. Xác minh sequence bằng last sequence + 1.
2. Xác minh previousHash khớp hash của transaction trước.
3. Tính lại transactionHash và CRC.
4. Xác minh operationId chưa được dùng.
5. Kiểm tra expectedRevision của từng StockKey.
6. Tính state candidate bằng toàn bộ mutation.
7. Kiểm tra quantity không âm và invariant tổng kho.
8. Chấp nhận candidate cùng sequence/hash mới.

Vì transfer là một frame chứa hai mutation, replay áp dụng cả hai trong một bước logic. Không cập nhật source rồi mới kiểm tra destination; candidate phải hợp lệ toàn bộ trước khi thay state hiện tại.

### 7.4. Rebuild materialized records

Sau replay, tính digest của state cuối và kiểm tra toàn bộ invariant. Chỉ khi state hợp lệ mới rebuild **records/**:

- Dựng một record cho mỗi StockKey có tồn kho hoặc tombstone theo policy.
- Ghi key đầy đủ, revision, quantity và lastAppliedSequence.
- Tính checksum trên canonical record envelope.
- Ghi vào staging file cùng filesystem với record đích.
- Force file, atomic replace từng record.
- Ghi recovery report gồm sequence cuối, journal hash, snapshot được chọn, tail bytes đã xử lý và số record được rebuild.

Recovery có thể chết giữa lúc rebuild. Lần chạy kế tiếp vẫn đọc snapshot+journal và dựng lại toàn bộ view; vì record view là dữ liệu dẫn xuất, thao tác rebuild có thể lặp lại. Không dựa vào record view một phần từ lần recovery trước làm nguồn sự thật.

## 8. Snapshot, checkpoint và backup/restore

Snapshot là ảnh chụp state tại một transaction sequence. Nó giúp recovery không phải áp dụng lại mọi mutation khi journal lớn, đồng thời cung cấp điểm kiểm tra độc lập cho record state.

### 8.1. Nội dung snapshot

~~~text
snapshot:
  magic: "ISNP"
  snapshotFormatVersion: 1
  lastSequence: 104
  lastJournalHash: <H104>
  keyNormalizationVersion: 1
  records:
    (PART-42, BIN-A): { revision: 9, quantity: 8 }
    (PART-42, BIN-B): { revision: 4, quantity: 9 }
  stateDigest: <sha256(canonical-state)>
  checksum: <sha256(canonical-snapshot-without-checksum)>
~~~

Snapshot cần lưu đủ dữ liệu để phục hồi state và đối chiếu journal: key, revision, quantity, sequence checkpoint và journal hash. Nếu journal được rotate, snapshot còn là anchor để xác minh segment tiếp theo.

### 8.2. Tạo snapshot an toàn

Tạo snapshot dưới global writer lock để state và lastSequence cùng thuộc một commit boundary:

1. Copy state hiện tại sang immutable snapshot model trong memory.
2. Tính stateDigest và snapshot checksum.
3. Serialize với format version rõ ràng.
4. Tạo temp file trong **snapshots/**.
5. Ghi đầy đủ và gọi **force(true)** trên temp.
6. Nếu current snapshot tồn tại, atomic move current sang **previous.snapshot** và force directory metadata.
7. Atomic move temp thành **current.snapshot** và force directory metadata.
8. Chỉ dọn snapshot cũ hơn sau khi current mới đã được xác minh và retention policy cho phép.

Nếu crash giữa bước 6 và 7, current có thể tạm thời vắng mặt nhưng previous vẫn là snapshot hợp lệ; recovery dùng previous và replay journal. Không ghi đè trực tiếp current snapshot đang được dùng. Không xóa journal prefix chỉ vì snapshot file đã xuất hiện; phải chứng minh snapshot đã durable, checkpoint hash hợp lệ và protocol rotation có thể recovery.

### 8.3. Backup nhất quán

Cách đơn giản nhất cho bài lab là cold backup:

1. Dừng nhận command mới.
2. Lấy repository lock và đợi writer đang chạy kết thúc.
3. Tạo snapshot/checkpoint.
4. Copy current/previous snapshot, journal và metadata cần thiết vào một backup directory mới.
5. Ghi manifest gồm relative path, size, SHA-256, lastSequence và lastJournalHash.
6. Verify lại mọi file backup bằng manifest.
7. Nhả lock và mở lại nhận command.

Nếu muốn live backup, cần protocol boundary rõ: chụp snapshot ở sequence N rồi giữ/copy toàn bộ journal suffix bắt đầu từ N+1; hoặc dùng filesystem snapshot có semantics đã kiểm chứng. Không copy tùy ý snapshot và journal trong lúc writer đang cập nhật.

### 8.4. Restore drill

Restore vào một repository root trống, tách biệt với root đang chạy:

- Verify manifest, kích thước và digest của từng file.
- Kiểm tra snapshot format, checkpoint sequence và journal anchor.
- Replay journal suffix theo protocol.
- Rebuild materialized records.
- Chạy toàn bộ invariant oracle.
- So sánh state digest sau restore với state digest được ghi trong backup report.
- Ghi thời gian restore và số transaction được replay.

Không restore đè lên repository đang hoạt động. Nếu backup thiếu file, digest sai hoặc journal chain không nối với snapshot, đánh dấu FAIL và giữ nguyên evidence để điều tra.

### 8.5. Snapshot và idempotency retention

Trong bài lab, giữ toàn bộ journal để có thể dựng operationId index từ đầu. Nếu production xóa WAL segment cũ, snapshot phải mang theo idempotency registry còn trong retention window hoặc một durable index tương đương. Xóa journal mà không giữ idempotency metadata có thể khiến retry cũ bị xử lý như command mới.

## 9. Khóa, revision và idempotency

Global lock làm cho toàn bộ bài lab dễ kiểm chứng. Nó giảm throughput vì mọi command cùng chờ một khóa, nhưng giúp transaction thay đổi nhiều StockKey có một thứ tự tuần tự duy nhất.

### 9.1. Một lock file ổn định cho repository

Dùng **repository.lock** nằm ngay dưới root. Không khóa journal file hoặc record file vì các file này có thể được thay thế, rotate hoặc mở bằng file descriptor khác.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class RepositoryLock {
    private final Path lockPath;
    private final ReentrantLock jvmLock;

    RepositoryLock(Path root, ReentrantLock sharedJvmLock) {
        Path absoluteRoot = root.toAbsolutePath().normalize();
        this.lockPath = absoluteRoot.resolve("repository.lock");
        this.jvmLock = sharedJvmLock;
    }

    <T> T withLock(IoCallable<T> work) throws IOException {
        jvmLock.lock();
        try {
            Files.createDirectories(lockPath.getParent());
            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = channel.lock()) {
                return work.call();
            }
        } finally {
            jvmLock.unlock();
        }
    }
}

@FunctionalInterface
interface IoCallable<T> {
    T call() throws IOException;
}
~~~

**sharedJvmLock** phải được chia sẻ bởi mọi repository instance cùng JVM và cùng root. Nếu mỗi instance tự tạo ReentrantLock, hai instance có thể cùng gọi FileChannel.lock trên một file và gặp OverlappingFileLockException. Có thể inject một lock manager singleton theo normalized root path.

Mọi writer phải tuân thủ cùng protocol. FileLock thường là advisory lock; kiểm chứng semantics trên đúng OS/filesystem. Nếu nhiều host ghi cùng một network share, cần một cơ chế distributed coordination đã được kiểm chứng thay vì mặc định tin local file lock.

### 9.2. Optimistic concurrency

Command chứa expected revision của mọi key bị tác động. Khi giữ lock, repository đọc revision hiện tại và so sánh:

~~~java
final class RevisionChecks {
    static void requireExpectedRevision(
            StockKey key,
            long expected,
            StockRecord current) {

        long actual = current == null ? 0 : current.revision();

        if (actual != expected) {
            throw new VersionConflictException(expected, actual);
        }
    }
}
~~~

Với transfer, kiểm tra cả source lẫn destination trước khi append journal. Nếu một key không khớp revision, toàn bộ command bị từ chối. Không được ghi mutation cho source rồi mới phát hiện destination stale.

### 9.3. Idempotency key và retry

Tạo canonical command hash từ type, SKU, source, destination, quantity và expected revisions. Không đưa timestamp xử lý hoặc dữ liệu ngẫu nhiên vào command hash.

- Chưa thấy operationId: xử lý command mới.
- Đã thấy operationId và command hash giống: trả kết quả commit ban đầu, không append thêm frame.
- Đã thấy operationId nhưng command hash khác: báo IdempotencyConflict.
- Không tìm thấy operationId sau restart: tiếp tục xử lý theo state hiện tại và expected revision.

Tra cứu operationId trước khi kiểm tra expected revision. Nếu request đã commit nhưng response bị mất, revision hiện tại đã tăng; retry cùng operationId vẫn phải trả kết quả cũ thay vì bị báo conflict.

### 9.4. Xử lý lỗi sau commit

Có hai lớp trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa | Hành động caller |
|---|---|---|
| Rejected before append | Command chưa được ghi vào journal | Sửa input hoặc refresh revision |
| Append outcome unknown | Không biết frame cuối có tồn tại/durable hay không | Query/retry cùng operationId |
| Commit durable, view pending | Journal đã force, materialized record chưa hoàn tất | Chờ recovery, query/retry cùng operationId |
| Committed and materialized | Journal và record views đã hoàn tất | Nhận kết quả thành công |

Một IOException sau khi append bắt đầu không luôn chứng minh command chưa commit. API cần biểu diễn trạng thái chưa xác định hoặc commit đã durable nhưng projection pending. Không xóa frame đã force để cố hoàn tác.

Các lỗi này cần kiểu riêng để caller không nhầm conflict với lỗi lưu trữ:

~~~java
import java.io.IOException;
import java.util.UUID;

final class VersionConflictException extends RuntimeException {
    VersionConflictException(long expected, long actual) {
        super("Expected revision " + expected + ", actual " + actual);
    }
}

final class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(UUID operationId) {
        super("operationId đã được dùng với command khác: " + operationId);
    }
}

final class CommitDurableButViewPendingException extends IOException {
    private final long sequence;
    private final UUID operationId;

    CommitDurableButViewPendingException(
            long sequence, UUID operationId, IOException cause) {
        super("Transaction đã commit; record view cần recovery", cause);
        this.sequence = sequence;
        this.operationId = operationId;
    }

    long sequence() { return sequence; }
    UUID operationId() { return operationId; }
}
~~~

## 10. Pseudocode cho command và state transition

Tách domain transition khỏi I/O để có thể kiểm thử invariant bằng state thuần. Hàm apply nhận state hiện tại, command đã validate và trả state candidate cùng danh sách mutation.

~~~java
record StockRecord(
    StockKey key,
    long revision,
    long quantity,
    long lastAppliedSequence
) {}

record StockChange(
    StockKey key,
    long expectedRevision,
    long newRevision,
    long delta,
    long newQuantity
) {}

record TransactionResult(
    long sequence,
    String transactionHash,
    boolean replayed
) {}
~~~

Pseudo-implementation cho command:

~~~java
TransactionResult execute(InventoryCommand command) throws IOException {
    validate(command);
    byte[] commandHash = canonicalCommandHash(command);

    return repositoryLock.withLock(() -> {
        RepositoryState current = refreshFromSnapshotAndJournal();

        TransactionResult prior = current.findOperation(command.operationId());
        if (prior != null) {
            if (!current.sameCommandHash(command.operationId(), commandHash)) {
                throw new IdempotencyConflictException(command.operationId());
            }
            return new TransactionResult(
                prior.sequence(),
                prior.transactionHash(),
                true
            );
        }

        verifyExpectedRevisions(current, command);

        StateTransition transition = reducer.apply(current, command);
        verifyAllInvariants(transition.candidate());

        InventoryTransaction tx = transactionFactory.create(
            current.lastSequence() + 1,
            command,
            commandHash,
            transition.changes(),
            current.lastHash()
        );

        byte[] frame = frameCodec.encode(tx);
        appendAndForce(walPath, frame);

        current.installCommitted(tx, transition.candidate());

        try {
            materializer.replaceChangedRecords(transition.candidate(), tx.sequence());
        } catch (IOException projectionFailure) {
            throw new CommitDurableButViewPendingException(
                tx.sequence(),
                command.operationId(),
                projectionFailure
            );
        }

        verifyMaterializedRecords(transition.candidate(), tx.sequence());
        return new TransactionResult(tx.sequence(), tx.hashHex(), false);
    });
}
~~~

Đây là pseudocode ghép các thành phần của bài lab; reducer, frame codec, transaction factory, materializer và các exception cần được triển khai riêng. **refreshFromSnapshotAndJournal** phải bảo đảm state phản ánh mọi commit trước đó từ process khác trước khi kiểm tra revision.

### 10.1. Reducer cho RECEIVE, SHIP và TRANSFER

Reducer tạo bản copy candidate, xác định các key bị tác động, kiểm tra số lượng và cập nhật revision:

~~~text
RECEIVE:
  key = (sku, toBin)
  quantity[key] += q
  revision[key] += 1

SHIP:
  require quantity[(sku, fromBin)] >= q
  quantity[(sku, fromBin)] -= q
  revision[(sku, fromBin)] += 1

TRANSFER:
  source = (sku, fromBin)
  target = (sku, toBin)
  require source.quantity >= q
  source.quantity -= q
  target.quantity += q
  source.revision += 1
  target.revision += 1
~~~

Một transaction tăng revision đúng một lần cho mỗi key bị tác động, dù quantity thay đổi bao nhiêu. Sequence toàn repository tăng một lần cho mỗi transaction. Nếu reducer phát hiện overflow khi cộng quantity hoặc revision đạt giới hạn, từ chối trước khi append.

### 10.2. Materialization phải lặp lại an toàn

Sau khi journal commit, materializer ghi record mới cho từng key bị tác động. Mỗi record có **lastAppliedSequence**.

- Nếu record có sequence thấp hơn transaction cần áp dụng, có thể cập nhật theo transition hợp lệ.
- Nếu record đã có sequence bằng transaction, xác minh payload/checksum khớp.
- Nếu record có sequence cao hơn nhưng không khớp state hiện hành, đánh dấu stale/corrupt và rebuild từ nguồn sự thật.
- Nếu record thiếu hoặc hỏng, recovery tạo lại từ replay state.

Không dùng timestamp để quyết định record nào mới hơn. Sequence và revision là metadata thứ tự có thể kiểm tra.

## 11. Fault injection và kiểm thử crash

Một test reliability tốt phải điều khiển được điểm dừng, tái khởi động repository trong process mới và kiểm tra state từ một oracle độc lập.

### 11.1. Failpoint cần có

~~~java
enum FailPoint {
    AFTER_FRAME_HEADER,
    AFTER_PARTIAL_FRAME,
    AFTER_FRAME_WRITE_BEFORE_FORCE,
    AFTER_JOURNAL_FORCE,
    AFTER_FIRST_RECORD_REPLACE,
    AFTER_ALL_RECORDS_BEFORE_RESPONSE,
    DURING_SNAPSHOT_WRITE,
    AFTER_SNAPSHOT_FORCE_BEFORE_RENAME
}
~~~

Failpoint được bật bằng test configuration riêng. Production build không nên nhận failpoint từ request không tin cậy.

| Failpoint | Trạng thái mong đợi sau restart |
|---|---|
| Sau frame header hoặc partial frame | Frame cuối không hoàn chỉnh; giữ evidence rồi loại phần tail chưa hợp lệ |
| Sau write đủ frame, trước force | Kết quả có thể chưa xác định; nếu frame hợp lệ còn tồn tại thì replay và retry bằng operationId |
| Sau journal force | Transaction phải được replay đầy đủ |
| Sau replace record thứ nhất | Recovery rebuild tất cả record views để hoàn tất transaction |
| Sau mọi replace, trước response | Transaction vẫn commit; retry trả lại kết quả cũ |
| Trong snapshot write trước rename | Snapshot temp không được xem là current |
| Sau force snapshot, trước rename | Chọn snapshot hợp lệ cũ; replay journal, bỏ temp chưa publish |

Để test parser truncated-tail một cách xác định, có thể tạo fixture bằng cách ghi một phần frame rồi force chính fixture đó trước recovery. Đây là test xử lý bytes thiếu; nó không chứng minh process crash hoặc power loss sẽ lưu đúng cùng số bytes.

### 11.2. Dừng process thật

Dùng child JVM để mô phỏng process crash. Child chạy command qua repository thật, chạm failpoint rồi dừng đột ngột:

~~~java
final class CrashTestHooks {
    static void haltAtFailPoint(FailPoint actual, FailPoint expected) {
        if (actual == expected) {
            Runtime.getRuntime().halt(73);
        }
    }
}
~~~

**Runtime.halt()** không chạy shutdown hook hoặc finally block, vì vậy phù hợp để kiểm tra cleanup không được giả định sẽ chạy. Parent test phải xác minh exit code 73, sau đó khởi động một JVM mới để chạy recovery.

Không mô phỏng crash chỉ bằng cách ném RuntimeException trong cùng process; cách đó vẫn chạy finally và đóng channel, không tái hiện hành vi process bị dừng đột ngột.

### 11.3. Phân biệt process crash và power loss

Process crash giữ nguyên kernel và page cache của OS. **Runtime.halt()** không cắt nguồn thiết bị, không xóa cache của controller và không chứng minh **force(true)** vượt qua mọi lớp cache.

Do đó, test child JVM chứng minh protocol phục hồi sau process termination. Muốn nghiệm thu power-loss durability phải có lab riêng: máy/VM và storage target được phép reset nguồn, quy trình an toàn, workload đã ghi nhận, số lần lặp, kiểm tra sau boot và bằng chứng về cache/PLP/flush semantics. Không gọi process crash test là power-cut test.

### 11.4. Fault injection cho lỗi I/O

Ngoài process halt, bọc các điểm I/O sau bằng interface có thể thay thế trong test:

- Append WAL: ném IOException sau N bytes.
- Force WAL: trả lỗi giả lập trước khi xác nhận commit.
- Atomic move record: ném lỗi trước hoặc sau publish theo provider test double.
- Ghi snapshot: trả lỗi khi temp còn dở.
- Đọc record: trả lỗi permission, truncated bytes hoặc checksum mismatch.

Test double kiểm tra nhánh xử lý lỗi; test child process và filesystem thật kiểm tra crash boundary. Hai loại test cung cấp bằng chứng khác nhau và không thay thế nhau.

## 12. Oracle độc lập và ma trận test nghiệm thu

Không dùng chính hàm reducer của production làm oracle duy nhất. Nếu reducer có bug, test gọi lại cùng reducer sẽ lặp lại bug và vẫn báo PASS.

Tạo một **ReferenceModel** nhỏ trong test:
- Đọc fixture opening balances cố định.
- Parse transaction ledger theo codec test hoặc dùng transaction objects đã decode.
- Tự áp dụng RECEIVE/SHIP/TRANSFER bằng code đơn giản, độc lập với repository reducer.
- Tự tính total per SKU, expected revision, sequence và operationId registry.
- Tính state digest từ canonical key/value đã sort.
- So sánh reference state với snapshot, materialized records và API result.

ReferenceModel không cần tối ưu. Nó cần dễ đọc, xác định và không dùng lại implementation path đang được kiểm tra.

### 12.1. Bộ fixture happy path

Bắt đầu với:

| SKU | BIN-A | BIN-B | Tổng |
|---|---:|---:|---:|
| PART-42 | 12 | 5 | 17 |

Chạy ba command theo thứ tự:

| Sequence | Command | Kết quả A | Kết quả B | Tổng |
|---:|---|---:|---:|---:|
| 1 | RECEIVE 3 vào BIN-A | 15 | 5 | 20 |
| 2 | TRANSFER 4 từ BIN-A sang BIN-B | 11 | 9 | 20 |
| 3 | SHIP 2 từ BIN-B | 11 | 7 | 18 |

Kết quả cuối phải thỏa:

- Tổng tồn = 17 opening + 3 received - 2 shipped = 18.
- Transfer không làm thay đổi tổng.
- Revision BIN-A = 2; revision BIN-B = 2.
- Last transaction sequence = 3.
- Ba operationId khác nhau và xuất hiện đúng một lần.
- Record views, snapshot và reference model có cùng state digest.

### 12.2. Ma trận kiểm thử

| Nhóm | Kịch bản | Kết quả bắt buộc |
|---|---|---|
| Happy path | RECEIVE → TRANSFER → SHIP | Đúng số lượng, revision và sequence |
| Validation | Quantity bằng 0/âm, bin sai, source = target | Từ chối trước append |
| Insufficient stock | SHIP nhiều hơn tồn | Từ chối; journal không có transaction mới |
| Revision conflict | Expected revision cũ | Conflict; không mutation nào được commit |
| Idempotency | Retry cùng ID và cùng payload | Trả cùng sequence, journal không tăng |
| Idempotency conflict | Cùng ID nhưng payload khác | Từ chối và giữ state |
| Concurrency | Hai writer cùng dùng expected revision | Tối đa một command commit |
| No oversell | Hai lệnh cùng xuất 7 từ tồn 10 | Một lệnh thành công, lệnh còn lại conflict hoặc thiếu tồn |
| Crash after force | Dừng trước khi ghi record views | Recovery áp dụng toàn bộ transaction |
| Crash mid materialize | Dừng sau record đầu tiên của transfer | Recovery sửa cả source và destination |
| Crash before response | Dừng sau materialize | Retry cùng ID trả kết quả cũ |
| Truncated tail | Cắt frame cuối | Giữ evidence, loại tail không hoàn chỉnh |
| Middle corruption | Sửa byte trong frame hợp lệ ở giữa | Fail closed |
| Snapshot fallback | Làm hỏng current snapshot | Chọn previous hợp lệ và replay suffix |
| Backup/restore | Restore sang root mới | State digest và invariant khớp |

### 12.3. Test concurrency cụ thể

Khởi tạo BIN-A có 10 đơn vị ở revision 5. Tạo hai command SHIP 7, cả hai cùng expectedRevision = 5 và có operationId khác nhau. Cho hai thread hoặc hai JVM bắt đầu đồng thời.

Kết quả hợp lệ:
- Chỉ một command commit ở sequence tiếp theo.
- Command còn lại nhận VersionConflict vì revision đã tăng, hoặc được kiểm tra lại rồi nhận InsufficientStock theo API contract.
- Quantity cuối là 3, không âm.
- Journal có đúng một transaction mới.
- Không có record view phản ánh một nửa command.

Chạy thêm test hai repository instance trong cùng JVM cùng root. Cả hai phải dùng chung local lock manager; nếu không, test có thể lộ OverlappingFileLockException.

### 12.4. Test truncated tail và corruption

Với truncated tail, tạo một journal hợp lệ rồi thêm một phần header/body frame cuối và đóng test fixture. Recovery phải:
- Copy bytes tail vào evidence/quarantine, force bản evidence và chỉ sau đó truncate.
- Xác định offset cuối của frame hợp lệ.
- Truncate đúng offset đó dưới exclusive lock.
- Force journal sau truncate.
- Replay toàn bộ frame hợp lệ trước đó.
- Báo số bytes tail bị loại trong recovery report.

Với corruption ở frame đầy đủ giữa journal, sửa một byte payload nhưng giữ nguyên file length. Recovery phải phát hiện CRC/hash mismatch và dừng. Không bỏ qua frame lỗi để tiếp tục sequence sau.

## 13. Bằng chứng phục hồi và test report

Một test report tốt phải cho người review biết: dữ liệu bắt đầu từ đâu, thao tác nào đã chạy, process chết tại đâu, recovery chọn snapshot nào, journal được replay tới sequence nào, invariant nào pass/fail và state cuối có khớp oracle không.

### 13.1. Evidence tối thiểu

Mỗi run cần lưu:

- Run ID và thời điểm bắt đầu/kết thúc.
- Java runtime, OS, filesystem/provider và vị trí test root.
- Opening fixture và danh sách command với operationId.
- Sequence/hash trước và sau mỗi command.
- Failpoint được bật, child exit code và log child.
- Snapshot được chọn, checkpoint sequence/hash.
- Journal frame count, last valid offset và số tail bytes xử lý.
- Số record được rebuild.
- Kết quả từng invariant I-01 đến I-12.
- State digest từ ReferenceModel và repository.
- Backup manifest digest, restore duration và restored state digest.
- Kết quả tổng: PASS/FAIL và lý do.

Không chỉ giữ log ứng dụng. Log có thể nói “recovery complete” trong khi quantity vẫn sai. Cần giữ dữ liệu đầu vào, transaction sequence, digest và kết quả oracle để tái lập kết luận.

### 13.2. Ví dụ recovery report

~~~json
{
  "runId": "recovery-transfer-004",
  "scenario": "AFTER_FIRST_RECORD_REPLACE",
  "childExitCode": 73,
  "snapshotSequence": 0,
  "recoveredSequence": 1,
  "journalHash": "sha256:...",
  "replayedTransactions": 1,
  "rebuiltRecords": 2,
  "tailBytesDiscarded": 0,
  "stock": {
    "PART-42/BIN-A": {
      "revision": 1,
      "quantity": 8
    },
    "PART-42/BIN-B": {
      "revision": 1,
      "quantity": 9
    }
  },
  "invariants": {
    "nonNegativeStock": "PASS",
    "transferConservation": "PASS",
    "sequenceContinuous": "PASS",
    "hashChainValid": "PASS",
    "idempotencyUnique": "PASS",
    "materializedViewsMatchReplay": "PASS"
  },
  "referenceStateDigest": "sha256:...",
  "repositoryStateDigest": "sha256:...",
  "result": "PASS"
}
~~~

Đây là ví dụ cấu trúc, không phải output của một lần chạy thực tế. Trong bài nộp, thay các digest giả bằng digest được test harness tính từ bytes thực tế.

### 13.3. Bằng chứng phải được bảo vệ

- Không ghi secret key, token hoặc dữ liệu nhạy cảm vào test report.
- Ghi digest của evidence files để phát hiện thay đổi sau khi test.
- Giữ nguyên journal và tail hỏng trước khi chạy bước truncate/recovery.
- Mỗi lần retry test dùng operationId đã ghi trong fixture.
- Đặt retention cho evidence và xóa dữ liệu test theo policy.
- Không copy dữ liệu production vào test fixture nếu chưa được phép và khử nhạy cảm.

## 14. Runbook thực hành theo từng chặng

Thực hiện theo thứ tự để mỗi giai đoạn tạo ra evidence có thể dùng ở giai đoạn tiếp theo.

### Chặng A — Khởi tạo repository

1. Cấu hình một root trống dành riêng cho test.
2. Tạo thư mục journal, snapshots, records, staging, quarantine và backups.
3. Tạo **repository.lock** ổn định.
4. Provision file journal nếu durability contract yêu cầu journal tồn tại trước lần commit đầu.
5. Ghi opening fixture cho PART-42: BIN-A = 12, BIN-B = 5.
6. Chạy validator và xác nhận sequence ban đầu bằng 0.
7. Lưu digest của opening fixture.

Nghiệm thu chặng A: root nằm trong vùng test, permission phù hợp, không có file production, state ban đầu khớp fixture.

### Chặng B — Hoàn thiện domain và repository

1. Viết StockKey canonical và command validation.
2. Viết reducer thuần cho RECEIVE, SHIP và TRANSFER.
3. Viết record envelope có key, revision, quantity, lastAppliedSequence và checksum.
4. Viết transaction frame codec với magic, format version, length và CRC32C.
5. Viết hash chain và command hash trên canonical bytes.
6. Viết appendAndForce dưới repository lock.
7. Viết materializer dùng temp + force + atomic replace.
8. Viết recovery scanner và ReferenceModel độc lập.

Nghiệm thu chặng B: unit test key/codec/reducer pass; parser từ chối length vượt giới hạn; không có API nào nhận path từ command.

### Chặng C — Happy path và idempotency

1. Chạy RECEIVE 3 vào BIN-A với operationId cố định.
2. Chạy TRANSFER 4 từ BIN-A sang BIN-B với expected revisions mới nhất.
3. Chạy SHIP 2 từ BIN-B.
4. So sánh state với bảng fixture ở mục 12.1.
5. Gửi lại command TRANSFER cùng operationId và cùng payload.
6. Gửi một command khác payload nhưng dùng lại operationId đó.

Nghiệm thu chặng C:
- State cuối A = 11, B = 7, tổng = 18.
- Expected revision lần lượt: RECEIVE dùng A=0; TRANSFER dùng A=1 và B=0; SHIP dùng B=1.
- Sequence cuối = 3.
- Retry giống nhau trả sequence 2 và không tăng journal.
- Dùng lại ID với payload khác bị từ chối.
- Mọi invariant I-01 đến I-12 đều PASS.

### Chặng D — Concurrency và crash recovery

1. Khởi tạo BIN-A = 10 ở revision 5.
2. Chạy hai SHIP 7 với expected revision 5 đồng thời từ hai writer.
3. Xác minh chỉ một transaction commit.
4. Khởi tạo lại fixture A = 12, B = 5.
5. Chạy TRANSFER 4 với failpoint AFTER_JOURNAL_FORCE.
6. Xác minh child process exit code 73.
7. Khởi động JVM mới, chạy recovery và kiểm tra A = 8, B = 9.
8. Lặp lại với AFTER_FIRST_RECORD_REPLACE.
9. Lặp lại với AFTER_ALL_RECORDS_BEFORE_RESPONSE rồi retry cùng operationId.

Nghiệm thu chặng D: không có quantity âm, không mất hoặc nhân đôi transfer, sequence/hash chain liên tục, retry không tạo transaction thứ hai.

### Chặng E — Snapshot và backup/restore

1. Tạo snapshot tại một sequence đã biết.
2. Chạy thêm một số transaction để tạo journal suffix.
3. Tạo cold backup dưới repository lock.
4. Verify backup manifest.
5. Copy backup sang root trống.
6. Chạy recovery trên root restore.
7. So sánh state digest với root nguồn tại backup boundary.
8. Làm hỏng current snapshot của một bản test riêng để kiểm tra previous snapshot fallback.
9. Chạy lại invariant oracle và lưu report.

Nghiệm thu chặng E: backup được xác minh trước restore; root restore có cùng state tại boundary; snapshot fallback replay đúng suffix; không cần record views cũ để dựng lại dữ liệu.

### Chặng F — Corruption và evidence

1. Tạo một bản copy journal.
2. Cắt một phần frame cuối và kiểm tra truncated-tail handling.
3. Tạo một bản copy khác, sửa byte trong một frame đầy đủ ở giữa.
4. Xác minh recovery fail closed với corruption giữa journal.
5. Kiểm tra tail bytes được lưu evidence trước khi truncate.
6. Tạo report cho từng run và hash các evidence files.
7. Tổng hợp PASS/FAIL theo từng invariant và scenario.

Nghiệm thu chặng F: không bỏ qua corruption giữa journal; truncated tail chỉ được cắt sau khi evidence đã được giữ; mọi run có report và digest.

## 15. Tiêu chí nghiệm thu cuối cùng

Một run chỉ được đánh dấu PASS khi đáp ứng tất cả nhóm sau:

| Nhóm | Điều kiện PASS |
|---|---|
| Domain | Không âm; tổng kho cân bằng; transfer bảo toàn tổng |
| Identity | Key canonical ổn định; operationId unique |
| Journal | Frame hợp lệ; sequence liên tục; CRC/hash chain đúng |
| Concurrency | Không lost update; không oversell; revision conflict rõ |
| Atomicity | Transfer được replay toàn bộ hoặc không có transaction |
| Durability | Chỉ ack sau commit boundary; commit durable không bị rollback |
| Recovery | Replay đúng snapshot+journal; rebuild views idempotent |
| Snapshot | Checkpoint hash/state digest khớp |
| Backup/restore | Manifest verify; restored digest khớp |
| Evidence | Có report, failpoint, exit code, invariant results và digest |

Nếu một invariant FAIL, không được đổi thành PASS chỉ vì lần chạy tiếp theo thành công. Giữ lại run thất bại, xác định nguyên nhân, sửa implementation, tăng test coverage và chạy lại toàn bộ scenario bị ảnh hưởng.

### 15.1. Những lỗi thường gặp

| Lỗi | Vì sao sai | Hướng xử lý |
|---|---|---|
| Ghi source record rồi mới ghi destination, không có WAL | Crash tạo transfer nửa chừng | Commit transaction frame trước rồi materialize |
| Force record view trước journal | View có thể chứa dữ liệu chưa commit | WAL force trước mọi view update |
| Ack trước force | Caller tưởng dữ liệu durable khi chưa có commit boundary | Chỉ ack sau force và materialization theo contract |
| Dùng hai WAL entry cho một transfer | Có thể commit một nửa giao dịch | Một transaction frame chứa mọi mutation |
| Coi IOException sau append là rollback | Frame có thể đã tồn tại hoặc đã durable | Outcome unknown/commit pending + idempotency |
| Truncate mọi frame CRC sai ở cuối | Có thể che giấu corruption thật | Chỉ tự xử lý frame bị thiếu bytes ở tail; full bad frame fail closed |
| Bỏ qua sequence gap | Có thể mất transaction | Dừng recovery và giữ evidence |
| Dùng record view làm nguồn sự thật | Crash giữa hai replace làm state lệch | Rebuild view từ snapshot và journal |
| Snapshot không lưu journal hash | Không chứng minh checkpoint nối đúng history | Lưu sequence, hash và state digest |
| Xóa WAL ngay sau snapshot | Có thể mất idempotency history hoặc không còn đường recovery | Rotation protocol và idempotency retention |
| Dùng Runtime.halt để tuyên bố đã test power loss | Kernel/page cache vẫn còn | Tách process crash và physical power-cut lab |
| Dùng cùng reducer làm oracle | Bug có thể lặp ở cả code và test | ReferenceModel độc lập |
| Dùng timestamp thay sequence | Không bảo đảm thứ tự duy nhất | Sequence tăng đơn điệu |
| Mỗi repository instance tạo lock riêng | Thread trong cùng JVM vẫn có thể overlap file lock | Chia sẻ lock registry theo root |
| Khôi phục đè lên root đang chạy | Writer có thể tiếp tục ghi vào state bị thay | Restore vào root mới rồi chuyển traffic theo cutover plan |

## 16. Checklist trước khi ký nghiệm thu

**Domain và identity**
- [ ] Mọi command có operationId ổn định.
- [ ] Key SKU/bin được canonicalize và không trở thành path tùy ý.
- [ ] Quantity, expected revision và command type được validate.
- [ ] Transfer source/destination là hai key khác nhau.

**Journal và commit**
- [ ] Frame có magic, format version, bounded length và CRC.
- [ ] Transaction chứa tất cả mutation của một command.
- [ ] Canonical bytes được định nghĩa, không phụ thuộc map iteration.
- [ ] Hash chain và sequence được kiểm tra.
- [ ] WAL được append và force trước materialized views.
- [ ] API xử lý rõ outcome unknown và commit durable/view pending.

**Concurrency**
- [ ] JVM lock được chia sẻ theo repository root.
- [ ] OS file lock dùng lock file ổn định.
- [ ] Expected revisions được kiểm tra cho mọi key trước append.
- [ ] Test hai writer đồng thời không tạo lost update hoặc oversell.

**Recovery và snapshot**
- [ ] Recovery giữ exclusive lock.
- [ ] Snapshot có sequence, journal hash, state digest và checksum.
- [ ] Truncated tail được lưu evidence trước khi truncate.
- [ ] Full-frame corruption và sequence gap fail closed.
- [ ] Materialized records có thể rebuild và rebuild lặp lại an toàn.
- [ ] Idempotency registry còn hiệu lực sau snapshot/rotation.

**Backup và evidence**
- [ ] Backup manifest ghi size và SHA-256 của từng file.
- [ ] Restore chạy trên root trống.
- [ ] ReferenceModel độc lập xác nhận state.
- [ ] Report chứa failpoint, exit code, invariant results và state digest.
- [ ] Run FAIL vẫn giữ evidence để điều tra.

## Bài tập tự kiểm tra và mở rộng

1. Vì sao tổng tồn kho của SKU là invariant mạnh hơn việc chỉ kiểm tra quantity không âm?
2. Nếu transfer được ghi thành hai journal frame riêng, crash giữa hai frame có thể tạo trạng thái nào?
3. Vì sao transaction frame cần cả length framing, CRC và hash chain?
4. Tại sao phải force WAL trước khi cập nhật materialized records?
5. Điều gì xảy ra nếu journal đã force nhưng atomic replace destination record thất bại?
6. Vì sao caller phải retry bằng operationId cũ khi kết quả commit chưa xác định?
7. Tại sao phải tra cứu idempotency trước expected revision?
8. Vì sao một frame cuối bị thiếu bytes có thể được xử lý khác frame đầy đủ nhưng CRC sai?
9. Snapshot cần lưu lastJournalHash để làm gì?
10. Nếu WAL được rotate, idempotency registry phải được giữ theo cách nào?
11. Vì sao record view không thể là nguồn sự thật sau crash giữa hai lần replace?
12. Test nào phân biệt process crash với power loss?
13. Vì sao ReferenceModel phải độc lập với reducer production?
14. Những file nào cần có trong cold backup để recovery có thể tái lập?
15. Evidence nào giúp reviewer phân biệt một lần recovery thật với log thành công do ứng dụng tự ghi?

### Bài mở rộng

- Thay global lock bằng lock theo SKU và chứng minh hai SKU khác nhau có thể cập nhật song song.
- Thêm WAL segment rotation với snapshot checkpoint và idempotency retention.
- Thêm HMAC key rotation và kiểm thử đọc record được ký bằng key cũ.
- Thêm immutable record versions để hỗ trợ rollback có kiểm soát.
- Xây một power-loss test campaign trên storage được phép thử và ghi rõ giới hạn của từng lớp cache.

Một repository chỉ đạt nghiệm thu khi state cuối khớp reference model, mọi invariant đều được kiểm tra, và các điểm crash đã chọn đều có bằng chứng phục hồi. Log thành công là một tín hiệu vận hành; invariant, journal integrity, state digest và restore drill mới tạo thành bằng chứng rằng dữ liệu đã được bảo vệ đúng theo contract.
