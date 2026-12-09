# Kiểm tra bản chụp và lựa chọn chuỗi nhật ký cần phát lại

Khi ứng dụng khởi động sau sự cố, nó cần xác định hai điều trước khi dựng lại trạng thái: **bản chụp (snapshot/checkpoint) nào là bản hoàn chỉnh và đáng tin cậy**, và **chuỗi nhật ký (WAL) nào nối tiếp chính xác từ bản chụp đó**. Chọn snapshot mới nhất chỉ theo tên thư mục hoặc thời gian sửa file là không đủ. Một snapshot có thể mới nhưng chỉ ghi được một phần; một WAL segment có thể tồn tại nhưng thiếu đoạn trước, sai generation hoặc chứa record chưa commit.

Quy trình phục hồi an toàn xác minh manifest và mọi file thuộc snapshot, xác định LSN mà snapshot đã phản ánh, rồi tìm các WAL segment liên tục bắt đầu từ LSN kế tiếp. Với redo-only protocol, recovery chỉ redo record thuộc transaction đã commit. Với undo/redo protocol, recovery phải xử lý history và hoàn tác transaction chưa commit theo thuật toán tương ứng. Nếu snapshot mới nhất không hợp lệ hoặc WAL bị thiếu đoạn, ứng dụng phải thử một snapshot cũ hơn có chuỗi log đầy đủ, hoặc dừng và báo lỗi để phục hồi từ backup. Không được bỏ qua khoảng trống trong log rồi tiếp tục như thể dữ liệu vẫn nhất quán.

Bài học này trình bày cách kiểm tra snapshot và lựa chọn WAL chain cho hệ thống lưu trữ bền vững bằng tệp trong Java. Các ví dụ giả định log có LSN tăng đơn điệu và snapshot được tạo tại ranh giới transaction nhất quán. Nếu snapshot được tạo khi còn transaction đang chạy, metadata phải giữ thông tin transaction hoạt động và các log record cần thiết để hoàn tất hoặc hoàn tác chúng.

Ví dụ Java dùng record và Stream.toList(), vì vậy giả định Java 17 trở lên.

## 1. Snapshot và WAL giải quyết hai phần khác nhau của recovery

Snapshot lưu một trạng thái dữ liệu đã được dựng tới một mốc xác định. WAL lưu các thay đổi xảy ra sau mốc đó hoặc các thay đổi chưa được phản ánh đầy đủ vào snapshot.

~~~text
WAL:
  LSN 100  UPDATE A
  LSN 101  UPDATE B
  LSN 102  COMMIT txn-7
  LSN 103  UPDATE C
  LSN 104  COMMIT txn-8
  LSN 105  UPDATE D
  LSN 106  COMMIT txn-9

Snapshot:
  snapshot-42
  lastIncludedLsn = 104
  chứa trạng thái sau txn-8

Recovery:
  nạp snapshot-42
  replay WAL từ LSN 105
  kết quả gồm txn-9
~~~

Nếu snapshot đã phản ánh mọi thay đổi tới LSN 104, replay lại các record từ 100 có thể áp dụng giao dịch lần thứ hai. Nếu bắt đầu từ 107, giao dịch ở LSN 105-106 sẽ bị mất. Vì vậy ranh giới LSN của snapshot là dữ liệu thiết yếu, không phải thông tin trang trí.

### Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| Snapshot ID | Nhận diện một bản chụp cụ thể |
| Generation ID | Nhận diện bộ file dữ liệu thuộc cùng một phiên bản |
| Checkpoint LSN | Mốc log mà snapshot tuyên bố đã phản ánh |
| Last included LSN | LSN cuối đã được đưa vào trạng thái snapshot |
| Replay start LSN | LSN đầu tiên recovery cần đọc tiếp |
| Last durable LSN | Mốc log cuối đã được xác nhận bền vững theo WAL protocol |
| Segment range | Khoảng LSN mà một WAL segment chứa |
| Store ID | Nhận diện kho dữ liệu, tránh trộn snapshot/log của store khác |

Trong mô hình đơn giản, snapshot được tạo ở ranh giới transaction và lastIncludedLsn là LSN của commit cuối cùng đã phản ánh. Replay start LSN bằng lastIncludedLsn + 1. Nếu snapshot có thể chứa trạng thái giữa một transaction, công thức này không đủ; cần lưu active transaction table và giữ các record trước checkpoint cần thiết để recovery xử lý transaction đó.

### Ví dụ nếu chọn sai điểm bắt đầu

Giả sử snapshot đã phản ánh tới LSN 500:

- Bắt đầu replay từ 500: có thể áp dụng lại record cuối của snapshot.
- Bắt đầu replay từ 501: tiếp tục đúng sau snapshot.
- Bắt đầu replay từ 503: bỏ mất record 501 và 502.
- Chọn segment chỉ vì tên có số lớn nhất: chưa chứng minh segment chứa 501.

Recovery cần dựa trên metadata đã xác thực và nội dung segment, không suy luận từ tên file.

## 2. Tạo snapshot tại một ranh giới nhất quán

Snapshot phải đại diện cho một trạng thái có thể giải thích được. Nếu ứng dụng copy từng file trong khi writer vẫn cập nhật, snapshot có thể chứa file A ở version mới và file B ở version cũ. Mỗi file riêng lẻ có checksum hợp lệ nhưng cả bộ file không thuộc cùng một transaction boundary.

Có hai cách phổ biến để tạo snapshot nhất quán.

### Cách A: dừng writer tại checkpoint boundary

1. Ngăn transaction mới bắt đầu hoặc lấy checkpoint lock.
2. Chờ transaction đang chạy kết thúc hoặc xử lý theo protocol.
3. Xác định LSN cuối cùng đã commit và áp dụng đầy đủ.
4. Force các data file và index tương ứng.
5. Tạo snapshot từ đúng bộ file/version đó.
6. Ghi manifest và force.
7. Công bố snapshot bằng atomic replace của current pointer hoặc manifest.
8. Nhả checkpoint lock.

Cách này dễ hiểu và phù hợp với file store nhỏ, nhưng writer bị tạm dừng trong thời gian checkpoint.

### Cách B: snapshot từ immutable generation

Nếu writer luôn tạo generation mới thay vì sửa file đang được reader dùng, snapshot có thể tham chiếu một generation bất biến:

~~~text
store/
├── generations/
│   ├── gen-0041/
│   │   ├── data-a.bin
│   │   ├── data-b.bin
│   │   └── index.bin
│   └── gen-0042/
│       ├── data-a.bin
│       ├── data-b.bin
│       └── index.bin
├── snapshots/
│   ├── snapshot-0041.manifest
│   └── snapshot-0042.manifest
└── control/
    └── current.manifest
~~~

Snapshot manifest trỏ tới generation đã hoàn chỉnh và ghi rõ lastIncludedLsn. Reader mở manifest một lần rồi đọc mọi file trong cùng generation. Generation không được sửa tại chỗ sau khi publish.

### Snapshot phải đồng bộ với transaction

Một snapshot không nên cắt giữa transaction nhiều file. Ví dụ transaction cập nhật A và B có các WAL record:

~~~text
LSN 200: BEGIN txn-20
LSN 201: UPDATE A
LSN 202: UPDATE B
LSN 203: COMMIT txn-20
~~~

Snapshot lấy trạng thái sau LSN 201 nhưng trước 203 có thể chứa A mới và B cũ. Nếu không lưu active transaction metadata và log cần thiết, recovery không thể biết phải hoàn thành hoặc hoàn tác thay đổi nào.

Chính sách đơn giản cho file store là chỉ công bố snapshot sau khi transaction boundary đã hoàn tất và toàn bộ thay đổi thuộc các transaction trước boundary đã được force. Nếu muốn checkpoint khi transaction còn hoạt động, manifest cần ghi transaction ID, trạng thái, first LSN cần giữ và dữ liệu cần để recovery xử lý chúng.

## 3. Manifest snapshot: nguồn sự thật để xác minh

Không nên suy ra nội dung snapshot bằng cách liệt kê thư mục và chọn file có vẻ mới nhất. Một manifest được công bố sau cùng giúp xác định chính xác snapshot bao gồm file nào và thuộc checkpoint nào.

Ví dụ manifest logic:

~~~yaml
formatVersion: 2
storeId: file-store-main
logId: wal-main
snapshotId: snapshot-0042
generationId: gen-0042
checkpointLsn: 104
lastIncludedLsn: 104
createdAt: 2026-12-09T03:30:00Z
files:
  - path: data-a.bin
    size: 8192
    sha256: "..."
  - path: data-b.bin
    size: 16384
    sha256: "..."
  - path: index.bin
    size: 4096
    sha256: "..."
manifestChecksum: "..."
~~~

Đây là ví dụ cấu trúc khái niệm; định dạng thực tế có thể là binary hoặc JSON. Manifest cần được version hóa để recovery biết cách parse và xác minh. Trong mô hình đơn giản, checkpointLsn và lastIncludedLsn bằng nhau. Nếu implementation dùng hai mốc khác nhau, lastIncludedLsn phải mô tả chính xác dữ liệu nào đã được phản ánh trong snapshot; recovery tính replayStartLsn từ mốc này, không tự thay bằng checkpointLsn.

### Những gì cần kiểm tra

| Kiểm tra | Mục đích | Nếu thất bại |
|---|---|---|
| Manifest parse được | Định dạng không bị cắt hoặc sai schema | Loại candidate |
| Format version hỗ trợ | Recovery hiểu đúng encoding | Thử reader tương thích hoặc báo lỗi |
| Store ID khớp | Không trộn dữ liệu từ kho khác | Loại candidate |
| Snapshot/generation ID nhất quán | File thuộc đúng bộ snapshot | Loại candidate |
| Checkpoint LSN hợp lệ | Có ranh giới replay rõ ràng | Loại candidate |
| Danh sách file đầy đủ | Snapshot không thiếu thành phần bắt buộc | Loại candidate |
| Kích thước file khớp | Phát hiện file bị cắt hoặc thay đổi | Loại candidate |
| Checksum từng file khớp | Phát hiện hỏng nội dung | Loại candidate |
| Manifest checksum/signature hợp lệ | Metadata không bị thay đổi | Loại candidate |
| Đường dẫn nằm trong snapshot root | Tránh đọc nhầm file ngoài snapshot | Loại candidate |

Checksum nên được tính trên byte chính xác của file. Nếu manifest được serialize, cần quy định canonical encoding hoặc checksum bao phủ một representation xác định, tránh checksum thay đổi do thứ tự key hoặc whitespace.

SHA-256 phù hợp để phát hiện thay đổi nội dung ngoài ý muốn với xác suất rất cao. Nếu cần chống kẻ tấn công có thể sửa cả file và manifest, checksum không đủ; cần MAC hoặc chữ ký với khóa được bảo vệ riêng.

### Không theo đường dẫn tùy ý trong manifest

Mọi relative path trong manifest phải được resolve dưới snapshot root và kiểm tra vẫn nằm trong root sau normalize. Không cho phép path traversal như ../ hoặc đường dẫn tuyệt đối trỏ ra ngoài. File store có thể dùng symbolic link; nếu threat model có người dùng khác sửa thư mục, cần cân nhắc kiểm tra symlink và quyền truy cập theo nền tảng.

## 4. Kiểm tra snapshot bằng Java

Ví dụ sau minh họa cách xác minh kích thước và SHA-256 của file snapshot. Lớp manifest và SnapshotFile là record mô tả dữ liệu đã parse từ manifest.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record SnapshotFile(String relativePath, long size, String sha256) {}

static String sha256(Path path)
        throws IOException, NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[64 * 1024];
        int count;

        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return HexFormat.of().formatHex(digest.digest());
}

static Path resolveSnapshotFile(Path snapshotRoot, String relativePath)
        throws IOException {

    Path root = snapshotRoot.toRealPath();
    Path candidate = root.resolve(relativePath).normalize();

    if (!candidate.startsWith(root)) {
        throw new IOException("Snapshot path thoát khỏi snapshot root");
    }

    Path realCandidate = candidate.toRealPath();

    if (!realCandidate.startsWith(root)) {
        throw new IOException("Snapshot file trỏ ra ngoài snapshot root");
    }

    return realCandidate;
}

static void verifyFile(Path snapshotRoot, SnapshotFile file)
        throws IOException, NoSuchAlgorithmException {

    Path path = resolveSnapshotFile(snapshotRoot, file.relativePath());

    long actualSize = Files.size(path);
    if (actualSize != file.size()) {
        throw new IOException("Snapshot file size mismatch: "
            + file.relativePath());
    }

    String actualHash = sha256(path);
    if (!actualHash.equalsIgnoreCase(file.sha256())) {
        throw new IOException("Snapshot checksum mismatch: "
            + file.relativePath());
    }
}
~~~

Hàm này minh họa kiểm tra path, size và hash; nó không parse manifest, xác minh chữ ký hoặc bảo đảm file không bị thay đổi sau khi verify. Trong hệ thống có writer/attacker cùng quyền truy cập, cần khóa snapshot bất biến hoặc mở file handle và kiểm soát vòng đời để tránh time-of-check/time-of-use race.

## 5. WAL segment: nhận diện đúng log stream và khoảng LSN

WAL thường được chia thành nhiều segment để giới hạn kích thước file và thuận tiện cho checkpoint, backup hoặc cleanup. Mỗi segment cần metadata cho biết nó thuộc log stream nào và bao phủ khoảng LSN nào.

Ví dụ header của segment:

~~~text
storeId       = file-store-main
logId         = wal-main
formatVersion = 3
segmentId     = 000042
firstLsn      = 105
lastLsn       = 208
previousId    = 000041
previousHash  = ...
segmentHash   = ...
sealed        = true
~~~

Segment đang mở có thể chưa biết lastLsn cuối cùng cho tới khi đóng hoặc scan. Một segment sealed cần có metadata hoàn chỉnh và checksum xác thực. Segment header phải được ghi và force theo protocol trước khi writer dùng segment đó.

### Các thuộc tính cần khớp

- Store ID và log ID phải khớp snapshot manifest.
- Format version phải được recovery hỗ trợ.
- Segment ID và first/last LSN phải hợp lệ.
- Các segment phải nối tiếp đúng thứ tự.
- Nếu dùng hash chain, previousHash phải khớp hash của segment trước.
- Mỗi record phải có framing và checksum riêng.
- Segment không được bị sửa sau khi sealed.

Hash chain giúp phát hiện segment bị thay thế, thiếu hoặc đổi thứ tự nếu metadata chain được bảo vệ. Nó không thay thế checksum record và không xác thực chống sửa đổi có chủ đích nếu attacker có thể viết lại toàn bộ chain. Muốn xác thực chống sửa đổi cần MAC/chữ ký.

### Liên tục LSN

Trong ví dụ của bài, một log stream cấp LSN tăng liên tục cho từng WAL record. Nếu segment A kết thúc ở LSN 104, segment kế tiếp phải bắt đầu ở LSN 105. Một chuỗi có thể là:

~~~text
segment-000041: LSN 1   .. 104
segment-000042: LSN 105 .. 208
segment-000043: LSN 209 .. 310
~~~

Không được bỏ qua segment 000042 chỉ vì segment 000043 tồn tại. Nếu implementation dùng LSN theo byte offset hoặc có khoảng trống hợp lệ, hãy định nghĩa phép nối theo log position và previous pointer thay cho phép cộng 1. Điều cốt yếu là quy tắc nối phải được định nghĩa rõ và kiểm tra được.

## 6. Xác minh WAL segment trước khi replay

Mỗi segment cần được kiểm tra độc lập trước khi đưa vào chain:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Header parse được | Đủ byte, magic và version hợp lệ |
| Store ID/log ID khớp | Segment thuộc đúng kho và log |
| Segment ID hợp lệ | Không trùng hoặc xung đột |
| firstLsn/lastLsn hợp lệ | first không lớn hơn last |
| Record scan hợp lệ | Mọi frame hoàn chỉnh có checksum đúng |
| LSN tăng đúng quy tắc | Không lặp, không đảo thứ tự |
| Segment hash khớp | Nội dung khớp metadata |
| Previous segment link khớp | Chain không bị đứt hoặc đổi thứ tự |
| Seal marker hợp lệ | Segment đã đóng thực sự, nếu được đánh dấu sealed |

Nếu segment cuối cùng đang active và EOF xuất hiện giữa một record, đây có thể là incomplete tail do crash. Recovery dừng ở record hoàn chỉnh cuối cùng. Khi có exclusive recovery lock, có thể truncate phần đuôi chưa hoàn chỉnh rồi force segment. Nếu một segment sealed có frame không hợp lệ hoặc checksum mismatch, xem đó là corruption; không tự động truncate một segment đã được công bố hoàn chỉnh.

### Phân biệt thiếu segment với segment bị cắt

- Thiếu một segment ID ở giữa chain: log gap; dừng recovery.
- Segment có header nhưng thiếu phần record cuối ở active tail: incomplete tail có thể phục hồi bằng truncate.
- Segment sealed nhưng kích thước/hash sai: corruption.
- Segment trùng ID nhưng nội dung hoặc LSN range khác nhau: conflict/corruption.
- Segment có range overlap bất thường: cần xác minh duplicate hay fork; không tự chọn một bản.
- Segment có logId khác: không thuộc chain hiện tại, bỏ qua chỉ khi catalog xác nhận đó là log stream khác.

Không chọn WAL segment bằng cách sort tên file rồi nối tất cả. Tên file chỉ là nhãn; header và chain metadata mới là căn cứ.

## 7. Xác định replay start LSN và durable end LSN

Với snapshot transaction-consistent đã xác minh:

\[
replayStartLsn = lastIncludedLsn + 1
\]

Recovery cần xác định durable end LSN từ WAL protocol. Không nên lấy LSN lớn nhất của bất kỳ file nào trong thư mục, vì file đó có thể là segment orphan, bản copy cũ hoặc log chưa force.

Có thể lưu durable head trong một WAL catalog/manifest được công bố an toàn. Catalog có thể chứa:

~~~yaml
storeId: file-store-main
logId: wal-main
lastDurableLsn: 310
segments:
  - id: 000042
    firstLsn: 105
    lastLsn: 208
    checksum: "..."
  - id: 000043
    firstLsn: 209
    lastLsn: 310
    checksum: "..."
~~~

Catalog itself phải có version, checksum và quy tắc cập nhật atomic. Một phương án khác là xác định durable end bằng cách scan segment sealed đã force cùng active segment và commit records hợp lệ theo WAL protocol. Trong cả hai trường hợp, recovery phải phân biệt last appended, last forced và last committed LSN.

### Ba mốc không được đánh đồng

- **Last appended LSN:** record cuối đã được ghi vào buffer hoặc file API, chưa chắc durable.
- **Last forced LSN:** record cuối đã qua force thành công theo protocol.
- **Last committed LSN:** commit cuối cùng có thể được recovery xác minh là bền vững.

Với transaction nhiều record, một số UPDATE có LSN cao hơn commit cuối nhưng thuộc transaction chưa commit. Recovery không được áp dụng chúng. Nếu commit record đã force, các UPDATE của transaction phải có mặt trong WAL trước commit theo write-ahead ordering.

### Tìm chain cần thiết

Giả sử snapshot lastIncludedLsn=104 và durable end LSN=310. Recovery phải tìm một chuỗi segment liên tục bao phủ 105..310. Segment có range 1..104 không cần replay; segment có range 105..208 và 209..310 cần được xác minh.

Nếu segment đầu tiên có range 106..208, LSN 105 bị thiếu. Recovery không được bắt đầu ở 106. Nó phải tìm snapshot khác có mốc phù hợp với chain còn tồn tại hoặc dừng và yêu cầu backup/repair.

## 8. Lựa chọn snapshot và WAL chain như một cặp

Không chọn snapshot và WAL độc lập. Một snapshot hợp lệ có thể không có WAL cần thiết để đi tới durable end; một WAL chain hợp lệ có thể không nối được với snapshot do khác log ID hoặc thiếu LSN.

Quy trình lựa chọn candidate:

1. Liệt kê các snapshot manifest đã được công bố trong snapshot catalog.
2. Sắp xếp candidate theo lastIncludedLsn giảm dần, nhưng chưa tin candidate nào.
3. Với từng candidate, xác minh manifest, store ID, format version, file list, size, checksum và generation.
4. Tính replayStartLsn.
5. Tìm WAL chain cùng store/log ID bao phủ liên tục từ replayStartLsn tới durable end.
6. Xác minh record, checksum, sequence và commit boundary trong chain.
7. Nếu candidate hợp lệ và chain đủ, chọn cặp snapshot + WAL đó.
8. Nếu candidate lỗi, thử candidate cũ hơn nếu log còn đủ.
9. Nếu không có cặp nào hợp lệ, dừng recovery và báo lỗi; không tự bỏ qua gap.

~~~mermaid
flowchart TD
    A["Đọc snapshot catalog và WAL catalog"] --> B["Sắp xếp snapshot theo LSN giảm dần"]
    B --> C["Chọn candidate snapshot"]
    C --> D{"Manifest và mọi file hợp lệ?"}
    D -->|Không| H["Thử snapshot cũ hơn"]
    D -->|Có| E["Tính replayStartLsn"]
    E --> F["Tìm WAL chain cùng store/log"]
    F --> G{"Chain liên tục tới durable end?"}
    G -->|Không| H
    G -->|Có| I["Chọn snapshot + WAL chain"]
    H --> J{"Còn candidate?"}
    J -->|Có| C
    J -->|Không| K["Dừng; yêu cầu backup hoặc repair"]
~~~

### Vì sao chọn candidate mới nhất có chain hợp lệ?

Snapshot mới hơn thường làm giảm số record phải replay. Tuy nhiên, ưu tiên mới nhất chỉ áp dụng sau khi xác minh toàn bộ snapshot và chain. Một snapshot ở LSN 300 nhưng thiếu file index không thể dùng. Một snapshot ở LSN 250 có checksum đúng nhưng WAL từ 251 bị mất cũng không thể khôi phục tới durable end 310.

Nếu snapshot ở LSN 200 có file đầy đủ và WAL 201..310 còn liên tục, nó có thể là lựa chọn đúng dù phải replay nhiều hơn. Nếu snapshot mới hơn ở LSN 250 hợp lệ và WAL 251..310 cũng liên tục, chọn snapshot 250 vì ít công việc hơn.

### Khi nào fallback không giải quyết được?

Nếu WAL bị mất từ LSN 251 tới 280, một snapshot ở LSN 250 không thể replay tới 310. Snapshot cũ hơn ở LSN 200 còn cần nhiều log hơn và cũng không thể vượt qua gap đó. Recovery phải dừng ở durable state cuối cùng có thể chứng minh hoặc khôi phục từ backup/replica khác. Không tự hạ durable end để che giấu log đã mất nếu hệ thống đã xác nhận các transaction đó cho caller.

## 9. Phân tích transaction trước khi replay

WAL lưu record theo thứ tự LSN, nhưng các record của nhiều transaction có thể xen kẽ nhau. Recovery cần nhóm record theo transaction ID để không áp dụng một phần transaction chưa commit.

Ví dụ:

~~~text
LSN 201: BEGIN txn-A
LSN 202: UPDATE txn-A, file=A.dat
LSN 203: BEGIN txn-B
LSN 204: UPDATE txn-B, file=C.dat
LSN 205: COMMIT txn-B
LSN 206: UPDATE txn-A, file=B.dat
LSN 207: COMMIT txn-A
~~~

Transaction B commit trước transaction A dù bắt đầu sau. Recovery không được giả định transaction hoàn tất theo thứ tự BEGIN. Nó phải phân tích commit marker của từng transaction.

### Bảng trạng thái transaction

| Record | Trạng thái sau khi đọc | Xử lý |
|---|---|---|
| BEGIN | Active | Tạo transaction entry |
| UPDATE/DELETE/PUT | Active | Lưu hoặc tham chiếu record cần redo/undo |
| COMMIT | Committed | Đánh dấu transaction đủ điều kiện redo |
| ABORT | Aborted | Không redo; undo nếu protocol đã áp dụng thay đổi |
| END | Complete/retired theo protocol | Có thể bỏ khỏi active table khi an toàn |

Một transaction chỉ có BEGIN và UPDATE mà không có COMMIT là transaction chưa commit. Với redo-only protocol, bỏ qua các thay đổi của transaction đó vì data file chưa được phép nhận chúng. Với undo/redo protocol, recovery phải undo nếu các thay đổi chưa commit có thể đã được ghi ra data file.

Quy tắc chỉ redo transaction committed ở các ví dụ đơn giản trong bài giả định data file không nhận thay đổi trước COMMIT. Nếu storage engine cho phép ghi page chưa commit (steal), cần dùng undo/redo protocol đầy đủ. Một số thuật toán như ARIES redo lịch sử cần thiết rồi undo các transaction chưa commit; không áp dụng bộ lọc committed-only thay cho thuật toán đó.

### Thứ tự replay

Với redo-only protocol, recovery chỉ chọn các transaction committed và áp dụng record của chúng theo thứ tự LSN tăng dần để giữ thứ tự ghi. Với undo/redo protocol, engine có thể phải redo history cần thiết rồi undo loser transactions theo thuật toán riêng. Không sắp xếp lại record chỉ theo transaction ID hoặc file path.

Nếu một transaction có nhiều thay đổi cần giữ atomicity, recovery có thể áp dụng chúng vào một staging generation rồi công bố generation sau khi hoàn tất. Nếu recovery ghi trực tiếp vào data file, writer phải bị khóa độc quyền và mọi reader phải bị chặn cho tới khi recovery kết thúc.

### Transaction bắt đầu trước snapshot

Các ví dụ trước giả định snapshot được tạo tại transaction boundary, không có transaction active. Nếu snapshot được tạo khi txn-A đã ghi BEGIN/UPDATE nhưng chưa COMMIT, snapshot manifest phải lưu active transaction table và LSN đầu tiên cần giữ cho txn-A. Recovery cần đọc lại đủ log của txn-A để quyết định redo hoặc undo.

Không được chỉ lấy lastIncludedLsn + 1 rồi xóa mọi record cũ hơn nếu còn transaction bắt đầu trước checkpoint nhưng kết thúc sau checkpoint. Một checkpoint không transaction-consistent cần metadata bổ sung để recovery xử lý các transaction đang mở.

## 10. Quy trình recovery từ lúc khởi động tới khi publish

Một quy trình phục hồi có thể chia thành các bước tuần tự:

1. **Acquire recovery lock:** ngăn writer khác append hoặc thay đổi snapshot/WAL trong lúc scan.
2. **Read catalogs:** đọc snapshot catalog và WAL catalog; xác minh store ID, log ID và format version.
3. **Validate snapshots:** kiểm tra manifest, generation, file list, size và checksum.
4. **Validate WAL metadata:** xác minh segment header, range, chain link và seal state.
5. **Select recovery plan:** chọn snapshot mới nhất có WAL chain liên tục tới durable end.
6. **Scan WAL records:** xác minh framing, checksum, LSN và transaction boundary.
7. **Analyze transactions:** xác định committed, aborted và active transactions.
8. **Restore snapshot:** nạp hoặc copy snapshot vào staging directory/generation.
9. **Redo:** áp dụng record theo LSN và recovery protocol; với redo-only, chỉ replay transaction committed.
10. **Undo nếu protocol yêu cầu:** hoàn tác transaction chưa commit đã ghi dữ liệu ra, theo thứ tự undo của engine.
11. **Validate recovered state:** kiểm tra file count, checksum, index, sequence và các invariant bắt buộc.
12. **Publish recovered generation:** ghi/force manifest, công bố current pointer bằng cơ chế atomic phù hợp.
13. **Checkpoint:** ghi mốc phục hồi mới và chỉ reclaim WAL khi retention cho phép.
14. **Release lock:** mở lại writer và reader.

~~~mermaid
flowchart TD
    A["Acquire recovery lock"] --> B["Validate snapshot candidates"]
    B --> C["Validate WAL segments and chain"]
    C --> D["Select snapshot + WAL plan"]
    D --> E["Scan records and analyze transactions"]
    E --> F["Restore snapshot to staging"]
    F --> G["Redo theo recovery protocol"]
    G --> H["Undo incomplete transactions if required"]
    H --> I["Verify files, indexes and invariants"]
    I --> J{"Recovered state valid?"}
    J -->|No| K["Keep staging and evidence; report failure"]
    J -->|Yes| L["Force manifest and publish generation"]
    L --> M["Checkpoint and apply retention"]
    M --> N["Release recovery lock"]
~~~

### Vì sao dùng staging generation?

Nếu recovery ghi đè trực tiếp snapshot hoặc current data file rồi gặp lỗi giữa chừng, nguồn phục hồi ban đầu có thể bị hỏng thêm. Staging generation giữ nguyên snapshot và WAL nguồn; nếu redo thất bại, có thể xóa staging sau khi điều tra và thử candidate khác.

Với file store nhỏ, staging có thể tốn thêm dung lượng vì phải copy dữ liệu. Có thể dùng hard link hoặc copy-on-write nếu filesystem và quyền truy cập hỗ trợ, nhưng không được sửa file dùng chung với snapshot nguồn. Nếu không dùng staging, cần backup/rollback protocol đủ mạnh trước khi thay đổi data gốc.

## 11. Ví dụ Java: chọn WAL chain liên tục

Ví dụ sau minh họa việc chọn các segment cùng store/log và kiểm tra chain bao phủ từ replayStartLsn tới durableEndLsn. Nó giả định metadata segment đã được parse và checksum/hash của từng segment đã được xác minh riêng.

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

record WalSegment(
    String storeId,
    String logId,
    String segmentId,
    long firstLsn,
    long lastLsn
) {
    WalSegment {
        Objects.requireNonNull(storeId);
        Objects.requireNonNull(logId);
        Objects.requireNonNull(segmentId);

        if (firstLsn < 0 || lastLsn < firstLsn) {
            throw new IllegalArgumentException("LSN range không hợp lệ");
        }
    }
}

static List<WalSegment> selectWalChain(
        List<WalSegment> available,
        String expectedStoreId,
        String expectedLogId,
        long replayStartLsn,
        long durableEndLsn) throws IOException {

    if (replayStartLsn > durableEndLsn) {
        return List.of();
    }

    List<WalSegment> candidates = available.stream()
        .filter(segment ->
            segment.storeId().equals(expectedStoreId)
                && segment.logId().equals(expectedLogId)
                && segment.lastLsn() >= replayStartLsn
                && segment.firstLsn() <= durableEndLsn)
        .sorted(Comparator.comparingLong(WalSegment::firstLsn))
        .toList();

    for (int i = 1; i < candidates.size(); i++) {
        WalSegment previous = candidates.get(i - 1);
        WalSegment current = candidates.get(i);
        if (current.firstLsn() <= previous.lastLsn()) {
            throw new IOException(
                "WAL segment ranges overlap: " + previous.segmentId()
                    + " and " + current.segmentId()
            );
        }
    }

    List<WalSegment> selected = new ArrayList<>();
    long expectedLsn = replayStartLsn;

    while (expectedLsn <= durableEndLsn) {
        WalSegment match = null;

        for (WalSegment segment : candidates) {
            if (segment.firstLsn() <= expectedLsn
                    && segment.lastLsn() >= expectedLsn) {
                if (match != null) {
                    throw new IOException(
                        "WAL segment overlap tại LSN " + expectedLsn
                    );
                }
                match = segment;
            }
        }

        if (match == null) {
            throw new IOException(
                "Thiếu WAL segment bao phủ LSN " + expectedLsn
            );
        }

        if (!selected.isEmpty()) {
            WalSegment previous = selected.get(selected.size() - 1);
            long nextExpected = Math.addExact(previous.lastLsn(), 1);

            if (match.firstLsn() != nextExpected) {
                throw new IOException(
                    "WAL chain không liên tục trước segment "
                        + match.segmentId()
                );
            }
        }

        selected.add(match);
        expectedLsn = Math.addExact(match.lastLsn(), 1);
    }

    return List.copyOf(selected);
}
~~~

Đoạn code trên giả định các segment có range không overlap và LSN liên tục. Nếu segment đầu tiên bắt đầu trước replayStartLsn, nó vẫn có thể được chọn vì chứa LSN cần đọc; reader phải bỏ qua record trước replayStartLsn trong segment đó. Nếu segment sau có range overlap hoặc có hai bản cùng bao phủ một LSN, code dừng thay vì tự chọn một bản.

Trong production, cần xác minh thêm previousSegmentId/hash, segment seal marker, record checksums và log generation. Hàm chọn chain không tự chứng minh record bên trong segment hợp lệ.

## 12. Chọn snapshot candidate có WAL chain hợp lệ

Có thể biểu diễn việc chọn snapshot và log thành một vòng lặp candidate. Candidate được xếp theo lastIncludedLsn giảm dần để ưu tiên snapshot mới hơn, nhưng chỉ được chọn sau khi cả snapshot và WAL chain đều vượt qua kiểm tra.

~~~text
candidates = snapshots sorted by lastIncludedLsn descending

for snapshot in candidates:
    if not verifyManifest(snapshot):
        continue

    if not verifyAllSnapshotFiles(snapshot):
        continue

    replayStart = snapshot.lastIncludedLsn + 1

    try:
        chain = selectWalChain(
            storeId,
            logId,
            replayStart,
            durableEndLsn
        )
        verifyAllSegmentsAndRecords(chain)
        return RecoveryPlan(snapshot, chain)
    catch MissingSegment or CorruptChain:
        continue

fail recovery: no valid snapshot + WAL chain
~~~

Trong code production, không nên bắt mọi IOException rồi bỏ qua candidate. Phân loại lỗi rõ ràng:

- Snapshot candidate không hợp lệ: có thể thử candidate cũ hơn.
- WAL chain thiếu segment hoặc không nối được: có thể thử candidate khác nếu chain khác có thể bao phủ.
- Permission denied, disk I/O error hoặc lỗi thiết bị: không coi như candidate đơn giản bị loại; đây có thể là lỗi môi trường cần dừng.
- Corruption trong segment được cho là sealed: giữ bằng chứng và báo lỗi, không tự sửa.
- Không có candidate nào đưa trạng thái tới durable end đã xác nhận: dừng recovery và yêu cầu backup/replica/repair.

### Không dùng timestamp làm tiêu chí chính

File timestamp có thể thay đổi khi copy, restore hoặc đồng bộ. Một snapshot được copy hôm nay có thể chứa trạng thái cũ hơn snapshot được tạo hôm qua. Chọn theo lastIncludedLsn, generation, store ID và checksum đáng tin cậy hơn timestamp.

Nếu hai snapshot có cùng lastIncludedLsn nhưng khác generation hoặc checksum, không tự coi chúng giống nhau. Có thể là hai nhánh/fork của dữ liệu. Cần so sánh parent generation, log ID và manifest lineage; nếu không chứng minh được quan hệ, dừng và điều tra.

### Snapshot có thể mới hơn durable WAL không?

Không. Snapshot không thể tuyên bố đã phản ánh LSN lớn hơn last durable LSN của cùng log stream nếu không có protocol chứng minh các thay đổi đó đã được commit và dữ liệu snapshot đã bền vững. Nếu metadata cho thấy checkpoint vượt durable WAL head, có thể snapshot và WAL catalog thuộc các generation khác nhau hoặc metadata bị hỏng.

## 13. Replay an toàn và cập nhật trạng thái recovery

Sau khi chọn được RecoveryPlan, recovery scan WAL chain theo LSN. Với mỗi record:

1. Xác minh record framing và checksum.
2. Kiểm tra LSN nằm trong khoảng cần replay.
3. Parse transaction ID và record type.
4. Cập nhật transaction analysis table.
5. Với redo-only protocol, chỉ đưa thay đổi của transaction committed vào redo queue; với undo/redo protocol, xử lý cả history và loser transactions theo thuật toán đã chọn.
6. Áp dụng redo theo LSN tăng dần.
7. Ghi applied LSN hoặc version marker theo protocol.
8. Force staging data trước khi công bố generation.

### Applied LSN

Một data page hoặc record có thể lưu LSN cuối đã áp dụng. Khi replay một record có LSN nhỏ hơn hoặc bằng applied LSN, recovery có thể bỏ qua nếu applied LSN được lưu an toàn cùng dữ liệu.

Không lưu applied LSN riêng ở một file không liên quan nếu crash có thể ghi data bytes nhưng chưa ghi marker, hoặc ngược lại. Nếu marker không nhất quán với data, recovery có thể bỏ qua thay đổi cần thiết hoặc áp dụng sai thứ tự. Dùng page checksum/version, WAL idempotent after image hoặc generation manifest để xác định trạng thái đã áp dụng.

### Redo bằng after image

Ghi giá trị đích thường idempotent:

~~~java
static void applyBalance(Map<String, Long> balances,
                         String accountId,
                         long newBalance) {
    balances.put(accountId, newBalance);
}
~~~

Chạy lại lệnh đặt balance thành 80 vẫn cho kết quả 80. Một lệnh cộng -20 không idempotent nếu không có applied marker; replay hai lần sẽ trừ 40. Nếu WAL chứa operation tương đối, cần transaction ID/LSN và cơ chế đảm bảo thao tác chỉ áp dụng một lần.

### Không publish khi redo chưa hoàn tất

Reader không được đọc staging generation khi recovery còn đang áp dụng record. Chỉ publish sau khi:

- Tất cả transaction committed cần replay đã được xử lý.
- Các data file và index đã được force.
- Manifest mới ghi đúng generation và applied LSN.
- Kiểm tra checksum và invariant cần thiết đã pass.

Nếu bước validate thất bại, giữ snapshot/WAL nguồn và staging để điều tra. Không thay current pointer.

## 14. Crash matrix cho snapshot và WAL selection

| Điểm sự cố | Trạng thái quan sát được | Hành động recovery |
|---|---|---|
| Khi tạo snapshot, trước khi ghi manifest | Có file snapshot rời rạc nhưng chưa có manifest commit | Bỏ qua candidate chưa được công bố |
| Trong lúc ghi một file snapshot | Size/checksum không khớp | Loại candidate |
| Sau khi ghi đủ file, trước khi công bố manifest | Snapshot có thể đầy đủ nhưng chưa committed | Chỉ dùng nếu catalog/commit marker xác nhận publish |
| Sau khi công bố manifest nhưng trước khi cập nhật current pointer | Candidate có thể hợp lệ nhưng chưa active | Xác minh catalog/lineage; không đoán theo tên |
| WAL segment active bị cắt giữa record cuối | Incomplete tail | Dừng ở record hợp lệ cuối; truncate dưới exclusive lock nếu policy cho phép |
| WAL segment sealed bị checksum sai | Corruption | Dừng chain và giữ bằng chứng |
| Thiếu segment ở giữa chain | LSN gap | Thử snapshot khác có chain đầy đủ; nếu không có thì dừng |
| Có hai segment overlap khác nội dung | Fork/conflict | Dừng và điều tra |
| Snapshot hợp lệ nhưng khác store ID với WAL | Sai log lineage | Loại cặp candidate |
| Snapshot LSN lớn hơn durable WAL head | Metadata mâu thuẫn | Dừng và kiểm tra catalog/backup |
| Crash giữa redo nhiều file | Staging chưa hoàn tất | Bỏ staging dở hoặc tiếp tục redo idempotent từ snapshot/WAL |
| Crash sau khi publish generation mới | Current pointer có thể đã đổi | Đọc lại pointer và xác minh generation đã publish |
| Crash trong lúc checkpoint mới | Checkpoint metadata có thể chưa commit | Dùng checkpoint trước đó |
| Crash trong lúc cleanup WAL cũ | Một số segment đã xóa | Chỉ tiếp tục nếu checkpoint/retention chứng minh log còn lại đủ |

Bảng này giả định manifest/current pointer có commit protocol riêng. Một file manifest được ghi xong chưa chắc đã được công bố bền vững; recovery phải phân biệt candidate tạm, candidate đã commit và candidate đang active.

## 15. Kiểm thử snapshot và WAL selection

Kiểm thử recovery nên dùng temporary directory với nhiều snapshot và WAL segment được tạo theo fixture. Mỗi fixture cần có store ID, generation, LSN range, checksum và transaction records đã biết trước.

Các trường hợp nên kiểm tra:

- Snapshot mới nhất có đủ file và WAL chain liên tục: chọn snapshot mới nhất.
- Snapshot mới nhất thiếu một file: thử snapshot cũ hơn.
- Snapshot mới nhất hợp lệ nhưng thiếu segment sau checkpoint: thử candidate khác; nếu không có chain tới durable end thì fail.
- Hai snapshot cùng LSN nhưng khác generation: không tự gộp metadata.
- WAL chain có gap: recovery dừng.
- WAL chain có overlap: recovery dừng.
- Segment thuộc storeId/logId khác: không đưa vào chain.
- Segment active có incomplete tail: chỉ replay record hoàn chỉnh.
- Segment sealed có checksum sai: báo corruption.
- Transaction UPDATE không có COMMIT: không redo trong redo-only protocol.
- Transaction có COMMIT: redo toàn bộ thay đổi theo LSN.
- Crash giữa redo file A và B: lần recovery sau hoàn thành từ snapshot/WAL.
- Snapshot ở transaction boundary: replay bắt đầu từ lastIncludedLsn + 1.
- Snapshot có active transaction: yêu cầu active transaction metadata và log retention phù hợp.

### Test tính liên tục của chain

Với fixture có snapshot lastIncludedLsn=104, chain hợp lệ phải bao phủ 105..310. Có thể tạo:

~~~text
segment-41: 1..104
segment-42: 105..208
segment-43: 209..310
~~~

Các fixture lỗi:

~~~text
Gap:
  segment-42: 106..208
  segment-43: 209..310

Overlap:
  segment-42: 105..210
  segment-43: 209..310

Wrong log:
  segment-42: logId=wal-other, 105..208
~~~

Test cần xác minh chain hợp lệ được chọn và ba fixture lỗi đều bị từ chối. Không chỉ assert số segment trả về; hãy assert first LSN, last LSN, store ID, log ID và thứ tự segment.

### Test fallback snapshot

Tạo hai candidate:

- snapshot-10 tại LSN 100 có checksum sai.
- snapshot-20 tại LSN 200 hợp lệ nhưng thuộc logId wal-branch-B; chain của branch này thiếu segment bao phủ LSN 201.
- snapshot-15 tại LSN 150 hợp lệ và thuộc logId wal-main; WAL catalog xác nhận chain wal-main từ 151..300 liên tục tới durable end.

Recovery phải bỏ qua snapshot-20 vì branch của nó không có log chain đầy đủ, bỏ snapshot-10 vì checksum sai, rồi chọn snapshot-15 nếu catalog xác nhận wal-main là lineage hợp lệ tới durable end. Nếu không có candidate nào hợp lệ, recovery phải fail thay vì khởi động bằng trạng thái thiếu transaction.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn snapshot theo thời gian sửa file | Có thể chọn snapshot cũ hoặc chưa hoàn chỉnh | Dùng manifest, LSN, generation và checksum |
| Chọn WAL segment theo tên file | Bỏ sót segment hoặc nối nhầm log | Xác minh header, log ID và LSN chain |
| Replay từ lastIncludedLsn thay vì LSN kế tiếp | Áp dụng lặp record cuối snapshot | Dùng replayStartLsn đã định nghĩa |
| Replay từ LSN lớn hơn replayStartLsn | Mất transaction đã commit | Kiểm tra chain bao phủ liên tục |
| Chỉ xác minh manifest, không xác minh file con | Snapshot có file bị cắt hoặc hỏng | Kiểm tra size và checksum mọi file |
| Dùng snapshot cắt giữa transaction mà không lưu active table | Trạng thái nhiều file không nhất quán | Snapshot ở transaction boundary hoặc giữ active transaction metadata |
| Chỉ kiểm tra lastLsn của segment cuối | Không phát hiện gap ở giữa | Xác minh toàn bộ segment chain |
| Bỏ qua segment checksum lỗi | Replay dữ liệu không đáng tin cậy | Dừng và phục hồi từ candidate/backup khác |
| Coi last appended là last durable | Có thể nhận transaction chưa force | Theo dõi appended, forced và committed LSN riêng |
| Replay mọi UPDATE mà không xét COMMIT | Áp dụng transaction chưa commit | Phân tích transaction trước redo |
| Xóa WAL cũ ngay sau khi tạo snapshot | Mất log cần cho recovery nếu snapshot chưa bền vững | Công bố và force snapshot trước; áp dụng retention |
| Ghi recovery trực tiếp lên snapshot nguồn | Crash lần nữa có thể phá hủy nguồn phục hồi | Dùng staging generation hoặc rollback protocol |
| Publish trước khi validate | Reader thấy generation hỏng | Validate và force trước khi đổi current pointer |

## 17. Vận hành, retention và bảo vệ nguồn phục hồi

Recovery không chỉ là thuật toán lúc khởi động. Hệ thống cần giữ đủ snapshot và WAL để một candidate còn có thể được phục hồi trong suốt vòng đời dữ liệu.

Các mốc cần quan sát:

| Chỉ số | Ý nghĩa |
|---|---|
| Latest published snapshot LSN | Snapshot mới nhất đã công bố |
| Latest verified snapshot LSN | Snapshot mới nhất đã vượt qua kiểm tra |
| Last appended LSN | Record cuối đã append |
| Last forced LSN | Record cuối đã force thành công |
| Last committed LSN | Commit cuối đã được xác minh |
| Earliest retained LSN | LSN sớm nhất còn trong WAL |
| Active reader/snapshot watermark | Mốc cũ nhất reader còn cần |
| Recovery target LSN | Mốc dữ liệu cần khôi phục tới |
| Recovery duration | Thời gian chọn snapshot, scan và replay |
| WAL gap/corruption count | Số lần phát hiện thiếu hoặc hỏng log |

Không reclaim WAL chỉ vì snapshot mới đã xuất hiện. Chỉ xóa segment khi snapshot/manifest đã được công bố bền vững, mọi transaction cần thiết đã được áp dụng, không reader/replica/backup nào còn cần log cũ và policy retention cho phép.

### Giữ nhiều snapshot có chủ đích

Giữ ít nhất một snapshot đã xác minh trước snapshot hiện tại để có thể fallback nếu candidate mới bị hỏng. Với store quan trọng, giữ nhiều generation theo thời gian hoặc theo dung lượng, đồng thời kiểm tra định kỳ bằng cách restore thử.

Một backup không được xem là hợp lệ chỉ vì file đã được copy. Cần xác minh checksum, manifest, WAL range và khả năng khôi phục từ bộ backup đó. Snapshot và WAL backup phải thuộc cùng một recovery lineage; không ghép snapshot của store này với WAL của store khác.

### Bảo vệ catalog và manifest

Snapshot catalog, WAL catalog và current pointer quyết định recovery sẽ tin dữ liệu nào. Chúng cần:

- Version định dạng và store ID.
- Checksum hoặc chữ ký phù hợp threat model.
- Ghi tệp tạm, force, rồi atomic replace.
- Giữ bản trước đó cho tới khi bản mới được xác minh.
- Không cho process không được phép thay đổi metadata.
- Có quy tắc xử lý file tạm và manifest orphan sau crash.

Checksum phát hiện thay đổi ngoài ý muốn; MAC/chữ ký cần thiết nếu phải xác thực nguồn gốc chống sửa đổi có chủ đích.

## 18. Nguyên tắc cần nhớ

- Snapshot phải đại diện cho một trạng thái nhất quán và ghi rõ lastIncludedLsn.
- Snapshot nhiều file cần manifest liệt kê đủ file, size, checksum, store ID và generation.
- Replay bắt đầu từ LSN kế tiếp snapshot đã phản ánh, không suy ra từ tên file.
- WAL segment phải thuộc cùng store/log và nối liên tục theo LSN hoặc log position.
- Không bỏ qua gap, overlap hoặc corruption trong WAL chain.
- Phân biệt last appended, last forced và last committed LSN.
- Với redo-only, chỉ replay transaction có COMMIT hợp lệ; với undo/redo, xử lý cả history và loser transactions theo thuật toán đã chọn.
- Snapshot cắt giữa transaction cần active transaction metadata và giữ đủ log cũ.
- Chọn snapshot và WAL chain như một cặp; ưu tiên candidate mới nhất chỉ sau khi cả hai đã được xác minh.
- Dùng staging generation để giữ snapshot/WAL nguồn trong lúc recovery.
- Chỉ publish sau khi redo, force và validation hoàn tất.
- Chỉ reclaim WAL khi checkpoint, transaction, reader, replica và backup retention đều cho phép.
- Kiểm thử snapshot lỗi, WAL gap, overlap, incomplete tail, commit thiếu và crash giữa replay.
- Restore thử backup định kỳ để chứng minh khả năng phục hồi.

## Bài tập tự kiểm tra

1. Vì sao không thể chọn snapshot chỉ theo thời gian sửa file?
2. lastIncludedLsn và replayStartLsn khác nhau như thế nào?
3. Vì sao snapshot nhiều file cần manifest và checksum cho từng file?
4. Snapshot được tạo giữa một transaction nhiều file có thể gây lỗi gì?
5. Khi nào cần active transaction table trong checkpoint?
6. WAL segment header cần những metadata nào để xác minh lineage?
7. Vì sao phải kiểm tra cả gap và overlap trong segment chain?
8. Last appended, last forced và last committed LSN khác nhau ra sao?
9. Vì sao không được replay mọi UPDATE record?
10. Nếu snapshot mới nhất hợp lệ nhưng WAL sau checkpoint bị thiếu, recovery nên làm gì?
11. Vì sao không nên tự hạ durable end LSN để che giấu log bị mất?
12. Staging generation bảo vệ nguồn snapshot như thế nào?
13. Khi nào recovery được phép truncate incomplete tail?
14. Vì sao checksum mismatch trên segment sealed phải được xem là corruption?
15. Những điều kiện nào phải đạt trước khi reclaim WAL cũ?
16. Cần kiểm thử những điểm crash nào trong quá trình snapshot, replay và publish?

Khôi phục đáng tin cậy bắt đầu từ việc chứng minh snapshot và WAL thuộc cùng một lineage, có ranh giới LSN rõ ràng và không có khoảng trống. Khi không thể chứng minh chuỗi dữ liệu đầy đủ, dừng phục hồi và giữ nguyên bằng chứng sẽ an toàn hơn việc khởi động từ một trạng thái có vẻ hợp lệ nhưng đã mất giao dịch.
