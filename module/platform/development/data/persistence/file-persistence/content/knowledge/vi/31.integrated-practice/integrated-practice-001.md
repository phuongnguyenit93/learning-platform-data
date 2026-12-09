# Thiết kế kho hồ sơ trên tệp với yêu cầu lưu trữ rõ ràng

Bài thực hành này yêu cầu thiết kế một kho hồ sơ nghiệp vụ chạy trên Java, lưu dữ liệu bền vững bằng file và có thể phục hồi sau lỗi. Người học phải đưa ra một thiết kế hoàn chỉnh từ yêu cầu đến cấu trúc thư mục, định dạng record, commit protocol, đồng thời hóa, index, snapshot, backup, bảo mật, triển khai và kiểm thử.

Mục tiêu không phải tạo một lớp CRUD chỉ gọi Files.writeString. Một kho hồ sơ đáng tin cậy phải trả lời được: khi nào một thay đổi được coi là đã commit, điều gì xảy ra nếu process dừng giữa lúc ghi, làm sao ngăn hai writer ghi đè nhau, index được dựng lại thế nào, backup đại diện cho thời điểm nào và bằng chứng nào cho thấy dữ liệu đã ACK vẫn tồn tại.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, bài tập kết hợp Path và Files, record framing, charset, append-only log, atomic replace, force, khóa liên tiến trình, kiểm soát toàn vẹn, crash recovery, backup, kiểm thử và triển khai đa môi trường. Các con số trong đề là mục tiêu thiết kế của bài lab; khi triển khai thật cần benchmark và xác nhận trên hạ tầng đích.

## 1. Bối cảnh bài toán

Một đơn vị vận hành cần lưu hồ sơ của các đối tượng dịch vụ. Mỗi hồ sơ có mã định danh, tên hiển thị, nhóm, trạng thái, thời điểm tạo/cập nhật và một tập thuộc tính nghiệp vụ. Ứng dụng cần tạo, đọc, cập nhật, ngừng hiệu lực và tìm hồ sơ theo trạng thái.

Hệ thống chạy như một Java service trên một máy chủ hoặc một VM có persistent volume. Nhiều request có thể đến đồng thời qua nhiều thread. Chỉ một process được quyền ghi vào store tại một thời điểm; các instance khác phải dùng cùng cơ chế điều phối đã được xác minh hoặc truy cập qua writer service.

Phiên bản đầu không lưu file đính kèm lớn. Nội dung hồ sơ được giới hạn kích thước và serialize thành UTF-8 JSON. Nếu bổ sung attachment, phải thiết kế blob store bất biến và protocol commit tham chiếu blob riêng; không ghi attachment trực tiếp vào đường dẫn do client gửi.

## 2. Yêu cầu chức năng

| ID | Yêu cầu | Kết quả quan sát được |
|---|---|---|
| FR-01 | Tạo hồ sơ | Trả về ID, revision và sequence đã commit |
| FR-02 | Đọc theo ID | Trả hồ sơ mới nhất chưa bị xóa |
| FR-03 | Cập nhật hồ sơ | Tăng revision nếu expected revision còn đúng |
| FR-04 | Xóa logic | Ghi tombstone, không xóa record vật lý ngay |
| FR-05 | Tìm theo trạng thái | Trả kết quả từ index có thể rebuild |
| FR-06 | Idempotent retry | Cùng request ID không tạo hai lần thay đổi |
| FR-07 | Audit | Có thể truy vết transaction theo sequence và request ID |
| FR-08 | Export/backup | Tạo bản sao nhất quán tại một sequence |
| FR-09 | Recovery | Dựng lại trạng thái sau process crash |
| FR-10 | Kiểm tra integrity | Phát hiện frame bị cắt, checksum sai hoặc format không tương thích |

## 3. Yêu cầu phi chức năng và giả định

Đề bài dùng các mục tiêu tham chiếu sau để người học có tiêu chí thiết kế:

| Thuộc tính | Mục tiêu của bài lab |
|---|---|
| Quy mô | Tối đa 250.000 hồ sơ |
| Kích thước payload | Tối đa 256 KiB cho một hồ sơ |
| Tải đọc | 300 request/giây trong benchmark đại diện |
| Tải ghi | 30 request/giây trong benchmark đại diện |
| Concurrency | Nhiều reader thread, một writer process |
| Durability sau ACK | Không mất transaction đã ACK sau process crash; host reboot trên volume đã được xác minh |
| Volume loss | RPO mục tiêu không quá 5 phút nhờ backup/WAL archive ngoài máy |
| Khôi phục | RTO mục tiêu không quá 60 phút trong restore drill |
| Integrity | Mọi record được kiểm tra framing và SHA-256 |
| Portability | Hỗ trợ Windows và Linux sau khi kiểm thử provider tương ứng |
| Bảo mật | Root chỉ service identity và administrator được phép truy cập |

Các mục tiêu throughput và latency cần được đo trên cấu hình CPU, RAM, filesystem, volume và JVM được ghi lại. Không xem con số mục tiêu là bảo đảm chung cho mọi máy.

## 4. Failure model và cam kết ACK

Thiết kế phải nêu rõ những lỗi được hỗ trợ:

- Request validation thất bại hoặc caller bị timeout.
- IOException khi mở, đọc, ghi hoặc force file.
- Thread bị interrupt hoặc process bị kill.
- JVM crash trước hoặc sau commit point.
- Host reboot trên storage đã được xác minh.
- Volume bị mất hoàn toàn, cần restore từ backup.

Phiên bản lab cam kết: khi API trả ACK thành công, WAL frame của transaction đã được ghi đầy đủ và force thành công theo contract của local persistent storage được hỗ trợ. Sau process crash, recovery phải giữ mọi transaction đã ACK. Volume loss được xử lý bằng backup ngoài failure domain, với RPO/RTO mục tiêu ở trên.

Không tuyên bố Java force bảo đảm mọi network filesystem hoặc cloud volume. Nếu môi trường không đáp ứng contract, service phải từ chối khởi động ở chế độ durability bắt buộc hoặc hiển thị rõ chế độ degraded theo policy.

## 5. Chốt phạm vi và điều không thuộc phiên bản đầu

Phiên bản đầu có một store, một writer process, nhiều thread, record JSON có giới hạn kích thước và index có thể tái tạo. Không hỗ trợ multi-writer phân tán, giao dịch nhiều hồ sơ nguyên tử, full-text search, attachment tùy ý hoặc chỉnh sửa trực tiếp file bằng công cụ bên ngoài.

Mọi thay đổi hồ sơ là một transaction đơn record. Nếu cần cập nhật nhiều hồ sơ nguyên tử, phải mở rộng WAL frame thành transaction có nhiều operation và commit marker, sau đó định nghĩa recovery cho transaction nhiều record.

## 6. Mô hình dữ liệu

Một hồ sơ tham chiếu có thể gồm:

~~~json
{
  "id": "c1d3f7b2-7f1c-4f6d-ae9b-9b12f7f3a100",
  "revision": 4,
  "status": "ACTIVE",
  "displayName": "Thiết bị đo nhiệt độ kho A",
  "groupCode": "WAREHOUSE-A",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-09T03:30:00Z",
  "attributes": {
    "serialNumber": "TH-2048",
    "location": "Zone-A"
  }
}
~~~

Quy tắc dữ liệu:

- ID là UUID do service sinh; không lấy trực tiếp làm path từ input tùy ý.
- Revision bắt đầu từ 1 và tăng đúng một sau mỗi lần cập nhật thành công.
- Status thuộc enum đã định nghĩa.
- createdAt không thay đổi sau khi tạo.
- updatedAt được cập nhật theo clock policy của ứng dụng.
- Attributes có schema, giới hạn số field và kích thước.
- Delete là tombstone có revision mới, để replay và audit không nhầm với record chưa từng tồn tại.

## 7. API và ngữ nghĩa cập nhật

Một API tối thiểu:

| Operation | Input | Kết quả |
|---|---|---|
| create | requestId, hồ sơ mới | ID, revision 1, commit sequence |
| get | profileId | hồ sơ hiện hành hoặc not found |
| update | requestId, profileId, expectedRevision, patch | revision mới hoặc conflict |
| delete | requestId, profileId, expectedRevision | tombstone revision mới |
| findByStatus | status, page token | danh sách ID/hồ sơ |
| getOperation | requestId | kết quả đã commit nếu request trước có outcome chưa rõ |

Update phải kiểm tra expectedRevision trong writer critical section. Nếu revision hiện tại khác expectedRevision, trả conflict và không append transaction. Cách này ngăn lost update khi hai caller cùng sửa một hồ sơ.

Request ID là idempotency key. Nếu caller timeout sau khi transaction đã commit nhưng trước khi nhận ACK, retry cùng request ID phải trả lại kết quả cũ thay vì tạo revision thứ hai.

## 8. Kiến trúc tổng thể

~~~text
HTTP / Application API
        |
        v
Validation and Domain Service
        |
        v
Repository / Transaction Coordinator
        |
        +---- In-process writer lock
        |
        +---- Inter-process FileLock
        |
        v
Append-only WAL  <---- authoritative committed history
        |
        +---- In-memory current-state index
        |
        +---- Rebuildable secondary indexes
        |
        +---- Snapshot / backup pipeline
~~~

WAL là nguồn commit chuẩn. Index và trạng thái trong RAM là derived state. Snapshot là checkpoint đã xác minh; khi các WAL segment cũ được retire an toàn, snapshot trở thành recovery base cho sequence của nó và WAL mới hơn tiếp tục lịch sử. Nếu index hỏng, service rebuild từ snapshot hợp lệ và WAL.

## 9. Cấu trúc thư mục

Root do cấu hình ứng dụng cung cấp và được xác minh lúc startup:

~~~text
profile-store/
  store.meta
  locks/
    writer.lock
  wal/
    segment-0000000000000001.log
    segment-0000000000004096.log
  snapshots/
    snapshot-0000000000004000.bin
  index/
    status-index.cache
  tmp/
  quarantine/
~~~

Ý nghĩa:

- store.meta: store UUID, format version và thông tin khởi tạo.
- writer.lock: lock file ổn định, không xóa hoặc thay thế khi service chạy.
- wal: các segment append-only, segment đã đóng là bất biến.
- snapshots: checkpoint trạng thái tại một sequence.
- index: cache có thể xóa và rebuild.
- tmp: file tạm cùng filesystem với đích cần atomic move.
- quarantine: artifact nghi lỗi được giữ để điều tra.

Backup hoàn chỉnh phải được lưu ở storage khác hoặc failure domain khác. Không xem thư mục backup-staging trong cùng volume là backup độc lập.

## 10. Cấu hình root và khởi động

Ứng dụng chỉ đọc cấu hình root tại composition root. Resolve relative path từ config directory đã biết, chuyển thành absolute normalized path, tạo thư mục nếu policy cho phép, lấy real path và kiểm tra quyền.

Không dùng working directory làm fallback production. Nếu volume không mount hoặc root không truy cập được, fail startup thay vì âm thầm tạo store rỗng ở một vị trí khác.

Sau khi xác minh, tạo StorageLayout bất biến rồi inject vào repository, WAL manager, snapshot manager và backup service. Không để mỗi component tự đọc environment variable.

## 11. Định dạng WAL frame

Mỗi thay đổi được mã hóa thành một frame có cấu trúc:

| Field | Kích thước | Ý nghĩa |
|---|---:|---|
| Magic | 4 byte | Nhận diện file format |
| Format version | 2 byte | Phiên bản encoding |
| Record type | 1 byte | 1=CREATE, 2=UPDATE, 3=TOMBSTONE |
| Flags | 1 byte | Dành cho tùy chọn format |
| Frame length | 4 byte | Tổng kích thước frame, gồm checksum |
| Sequence | 8 byte | Thứ tự commit tăng đơn điệu |
| Request ID | 16 byte | Idempotency key |
| Profile ID | 16 byte | UUID của hồ sơ |
| Revision | 8 byte | Revision của hồ sơ |
| Payload length | 4 byte | Số byte payload |
| Payload | N byte | JSON UTF-8, tối đa 256 KiB |
| SHA-256 | 32 byte | Checksum header và payload |

Các số nguyên dùng big-endian. Frame length phải bằng header + payload + checksum. Reader kiểm tra giới hạn trước khi cấp phát buffer. Checksum phát hiện hỏng byte; nó không xác thực chống attacker có thể sửa cả file và checksum.

## 12. Record framing và checksum

Reader phải đọc đủ header, xác minh magic/version/length, sau đó đọc payload và checksum. Không giả định một lần FileChannel.read lấp đầy buffer. Nếu EOF xuất hiện giữa header hoặc payload, frame cuối bị cắt.

Phân loại:

- EOF trước byte đầu của frame mới: kết thúc segment bình thường.
- EOF giữa header/payload/checksum: tail không hoàn chỉnh.
- Frame đủ chiều dài nhưng checksum sai: corruption.
- Version không hỗ trợ hoặc length vượt giới hạn: format error, không tự bỏ qua.

Chỉ incomplete tail cuối cùng của active segment mới có thể được truncate theo recovery policy sau khi đã lấy exclusive writer lock. Checksum sai ở một frame đủ chiều dài hoặc lỗi nằm giữa segment phải dừng và quarantine/điều tra, không tự truncate để che corruption.

## 13. Ví dụ tạo frame

Ví dụ sau minh họa phần encode binary header và checksum. Hàm nhận payload đã serialize, đã validate và có kích thước giới hạn:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

static final int MAGIC = 0x50524631;
static final short FORMAT_VERSION = 1;
static final int HEADER_BYTES = 64;
static final int CHECKSUM_BYTES = 32;
static final int MAX_PAYLOAD_BYTES = 256 * 1024;

static byte[] encodeFrame(
        byte recordType,
        long sequence,
        UUID requestId,
        UUID profileId,
        long revision,
        byte[] payload) throws IOException {

    if (requestId == null || profileId == null || payload == null
            || recordType < 1 || recordType > 3
            || sequence <= 0 || revision <= 0
            || payload.length > MAX_PAYLOAD_BYTES) {
        throw new IOException("Frame metadata hoặc payload không hợp lệ");
    }

    int frameLength;
    try {
        frameLength = Math.addExact(
                Math.addExact(HEADER_BYTES, payload.length),
                CHECKSUM_BYTES);
    } catch (ArithmeticException exception) {
        throw new IOException("Frame length overflow", exception);
    }

    ByteBuffer frame = ByteBuffer.allocate(frameLength)
            .order(ByteOrder.BIG_ENDIAN);
    frame.putInt(MAGIC);
    frame.putShort(FORMAT_VERSION);
    frame.put(recordType);
    frame.put((byte) 0);
    frame.putInt(frameLength);
    frame.putLong(sequence);
    frame.putLong(requestId.getMostSignificantBits());
    frame.putLong(requestId.getLeastSignificantBits());
    frame.putLong(profileId.getMostSignificantBits());
    frame.putLong(profileId.getLeastSignificantBits());
    frame.putLong(revision);
    frame.putInt(payload.length);
    frame.put(payload);

    byte[] covered = new byte[frame.position()];
    System.arraycopy(frame.array(), 0, covered, 0, covered.length);
    try {
        byte[] checksum = MessageDigest.getInstance("SHA-256")
                .digest(covered);
        frame.put(checksum);
    } catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException("JDK thiếu SHA-256", exception);
    }
    return frame.array();
}
~~~

Header trong ví dụ có 64 byte. Production codec cần có decoder đối xứng, kiểm tra frameLength tối thiểu/tối đa, payloadLength, sequence continuity, record type và checksum trước khi tạo domain object.

## 14. Append và commit protocol

Với một transaction đơn hồ sơ:

1. Validate request và serialize payload.
2. Lấy in-process writer lock.
3. Lấy inter-process FileLock.
4. Kiểm tra idempotency key và expectedRevision.
5. Cấp sequence tiếp theo.
6. Encode frame.
7. Append frame vào active WAL bằng write loop.
8. Gọi force(true) trên WAL theo durability policy.
9. Chỉ sau force thành công mới áp dụng thay đổi vào in-memory index.
10. Trả ACK cùng sequence và revision.

Một frame hoàn chỉnh, checksum hợp lệ và xuất hiện trong WAL là commit record theo protocol này. Force thành công là điều kiện để trả ACK. Nếu force ném IOException, kết quả có thể chưa xác định: frame có thể đã được lưu một phần hoặc toàn bộ. Service không ACK, chuyển writer sang trạng thái cần recovery và yêu cầu retry cùng request ID sau khi reconcile.

## 15. Write loop và force

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void appendAndForce(
        FileChannel wal,
        byte[] encodedFrame) throws IOException {

    wal.position(wal.size());
    ByteBuffer source = ByteBuffer.wrap(encodedFrame);
    while (source.hasRemaining()) {
        int count = wal.write(source);
        if (count <= 0) {
            throw new IOException("WAL write không tiến triển");
        }
    }
    wal.force(true);
}
~~~

Hàm giả định caller đã giữ writer lock và chỉ có một writer. FileChannel.write có thể ghi một phần buffer nên phải lặp. Nếu lỗi xảy ra sau partial write, không đoán offset rồi append tiếp; đánh dấu store cần recovery.

force(true) không tự bảo đảm directory entry của một WAL segment mới bền vững trên mọi nền tảng. Khi tạo segment, cần đồng bộ file và directory metadata theo platform durability adapter đã được kiểm chứng. Java NIO không cung cấp directory fsync portable đồng nhất.

## 16. Idempotency và outcome chưa xác định

Ví dụ caller gửi request R, service append và force thành công nhưng process chết trước khi gửi ACK. Caller không biết transaction đã commit hay chưa.

Khi retry:

- Caller gửi lại cùng request ID.
- Service tìm request ID trong index đã rebuild từ snapshot/WAL.
- Nếu đã commit, trả lại kết quả cũ.
- Nếu chưa có commit record, thực hiện transaction mới với cùng ID.
- Không tạo transaction ID mới chỉ vì request trước timeout.

Nếu force trả lỗi, không được kết luận transaction chắc chắn chưa commit. Cần restart/recovery hoặc kiểm tra WAL dưới exclusive lock trước khi xử lý retry.

## 17. Đồng thời trong một JVM và giữa các process

Thiết kế có hai lớp khóa:

- ReentrantLock hoặc mutex tương đương để các thread trong cùng JVM không đồng thời gọi FileChannel.lock trên cùng lock file.
- FileLock trên writer.lock để phối hợp các process cùng tuân theo protocol.

Lock file là file ổn định; không xóa hoặc atomic-replace file này khi service đang chạy. FileLock thường là advisory, nên mọi writer và recovery process phải tuân thủ.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class WriterCoordinator {
    private final ReentrantLock localLock = new ReentrantLock();
    private final Path lockPath;

    WriterCoordinator(Path lockPath) {
        this.lockPath = lockPath;
    }

    void executeLocked(IoAction action) throws IOException {
        localLock.lock();
        try (FileChannel lockChannel = FileChannel.open(
                     lockPath,
                     StandardOpenOption.CREATE,
                     StandardOpenOption.WRITE);
             FileLock ignored = lockChannel.lock()) {
            action.run();
        } finally {
            localLock.unlock();
        }
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
~~~

Ví dụ minh họa scope khóa; production cần dùng một coordinator singleton cho mỗi lock path đã chuẩn hóa trong cùng JVM. Nếu mỗi repository tự tạo ReentrantLock riêng, các thread vẫn có thể tranh cùng FileLock và gặp OverlappingFileLockException. Mọi thao tác sửa WAL, recovery, rotation và compaction đều phải đi qua coordinator. Kiểm tra lock semantics trên filesystem đích. Không coi FileLock là distributed lock có fencing trên mọi network filesystem.

## 18. Optimistic concurrency bằng revision

Giả sử hai caller cùng đọc revision 7. Caller A cập nhật trước, tạo revision 8. Caller B gửi expectedRevision=7 sau đó.

Writer phải đọc revision hiện tại dưới writer lock. Nếu không còn là 7, trả conflict; không append record của B. Không kiểm tra revision trước khi lấy lock rồi dùng kết quả cũ sau đó, vì một writer khác có thể commit giữa hai bước.

Revision bảo vệ cập nhật một hồ sơ. Sequence toàn store xác định thứ tự WAL. Hai giá trị này có vai trò khác nhau.

## 19. Index có thể tái tạo

Khi replay WAL, service dựng:

- Map profile ID đến trạng thái hiện hành.
- Map request ID đến transaction result để idempotent retry.
- Map status đến tập profile ID.
- Sequence cuối cùng đã áp dụng.

Index là derived state. Nếu cache index hỏng checksum hoặc format, bỏ cache và rebuild từ snapshot/WAL. Không coi file index là bằng chứng commit.

Với 250.000 hồ sơ, cần benchmark bộ nhớ của in-memory index. Nếu index quá lớn, dùng index segment hoặc B-tree file có protocol riêng; không mở rộng tùy tiện trước khi đo.

## 20. Snapshot và checkpoint

Snapshot lưu trạng thái hiện hành tại sequence S. Khi tạo:

1. Lấy writer coordinator (khóa trong JVM và FileLock), rồi chốt immutable view cùng sequence S.
2. Ghi snapshot vào file temp trong snapshots directory.
3. Ghi đầy đủ header, store UUID, format version, S, số record và checksum.
4. Force file snapshot.
5. Atomic move sang tên snapshot duy nhất chứa S.
6. Đồng bộ directory metadata theo platform contract nếu cần.
7. Verify snapshot bằng cách đọc lại.
8. Chỉ sau đó mới xem xét retire WAL segment đã được snapshot bao phủ.

Nếu snapshot lỗi, WAL vẫn là nguồn khôi phục. Không xóa WAL cũ chỉ vì file snapshot đã xuất hiện; phải xác minh snapshot và dependency.

## 21. WAL rotation và compaction

Đóng segment khi đạt ngưỡng, ví dụ 64 MiB hoặc theo thời gian. Trước khi chuyển sang segment mới:

- Force segment hiện tại.
- Đóng segment và ghi nhận sequence range.
- Tạo segment mới với sequence bắt đầu rõ ràng.
- Force file và directory metadata theo platform adapter.
- Chỉ sau đó cho writer append vào segment mới.

Compaction tạo snapshot mới và chỉ retire segment có sequence range được snapshot bao phủ. Nếu durability của directory entry không được xác minh, giữ lại WAL hoặc bản sao backup cho đến khi có bằng chứng an toàn. Không xóa segment chỉ dựa trên tên file hoặc mtime.

## 22. Recovery khi khởi động

Recovery chạy trước khi nhận write:

1. Lấy exclusive writer lock.
2. Đọc và xác minh store.meta, store UUID và format version.
3. Chọn snapshot mới nhất có checksum hợp lệ.
4. Nạp snapshot state và sequence S.
5. Scan WAL segment theo thứ tự.
6. Bỏ qua frame đã được snapshot bao phủ.
7. Validate framing, checksum, sequence và request ID.
8. Áp dụng frame hợp lệ sau S.
9. Phân biệt incomplete tail với corruption.
10. Truncate incomplete tail cuối active segment theo policy.
11. Rebuild secondary index và idempotency map.
12. Chỉ mở writer khi recovery hoàn tất.

Recovery phải idempotent: chạy lại không tạo thêm revision, duplicate record hoặc sequence mới.

## 23. Phân biệt tail bị cắt và corruption

Một frame cuối thiếu byte do crash có thể được nhận diện bằng frameLength vượt quá số byte còn lại. Sau khi lấy exclusive lock và xác minh đây là active tail, recovery có thể truncate về offset cuối cùng hợp lệ.

Nếu frame đủ chiều dài nhưng SHA-256 sai, đó là corruption, không phải truncated tail thông thường. Nếu sequence bị lặp, nhảy không hợp lệ hoặc format version lạ, dừng và đưa store vào trạng thái cần điều tra. Không tự bỏ qua record hỏng rồi tiếp tục ghi.

## 24. Snapshot, WAL và index có vai trò khác nhau

| Artifact | Vai trò | Khi bị hỏng |
|---|---|---|
| WAL | Lịch sử commit chuẩn | Dừng, quarantine và phục hồi từ backup |
| Snapshot | Giảm thời gian replay | Dùng snapshot cũ hơn nếu WAL tương ứng còn giữ; nếu không, restore từ backup |
| Index cache | Tăng tốc truy vấn | Xóa cache và rebuild |
| store.meta | Nhận diện store và format | Fail startup; không tự khởi tạo store mới |
| writer.lock | Coordination | Không thay/xóa khi process có thể đang chạy |

Phân loại rõ artifact authoritative và derived giúp recovery biết dữ liệu nào được phép tái tạo.

## 25. Backup nhất quán

Backup phải chứa snapshot tại sequence S và WAL cần thiết sau S đến high-water mark H. Quy trình đơn giản cho lab:

1. Lấy writer coordinator (khóa trong JVM và FileLock).
2. Force active WAL.
3. Rotate segment để segment vừa đóng trở thành immutable.
4. Chốt H và pin snapshot cùng các segment cần backup.
5. Mở segment mới để writer tiếp tục.
6. Copy artifact đã pin sang staging trên backup destination.
7. Tính lại size và SHA-256.
8. Ghi backup manifest có store UUID, S, H, file list và format version.
9. Verify toàn bộ dependency.
10. Publish COMPLETE marker.
11. Release pin sau khi backup được công bố hoặc abort an toàn.

Không copy active WAL đang thay đổi mà không có high-water mark và boundary. Backup chưa có COMPLETE marker hoặc chưa verify không được tính là backup thành công.

## 26. Restore và mục tiêu RPO/RTO

Restore:

1. Xác minh backup manifest và checksum.
2. Kiểm tra store UUID, format version và encryption metadata.
3. Khôi phục vào thư mục cô lập.
4. Load snapshot tại S.
5. Replay WAL đến H.
6. Rebuild index.
7. Chạy integrity scan và kiểm tra số record.
8. Kiểm tra các request ID gần nhất và sequence cuối.
9. Chạy smoke test read/write.
10. Đo thời gian và xác định RPO thực tế.

RPO mục tiêu 5 phút chỉ đạt nếu WAL archive ngoài máy có độ trễ không quá giới hạn và backup đã verify. RTO 60 phút phải được chứng minh bằng restore drill với dữ liệu gần quy mô mục tiêu.

## 27. Bảo mật và tính toàn vẹn

- Root, WAL, snapshot và backup chỉ cho service identity cùng administrator được phép truy cập.
- Dùng UUID/opaque ID, không dùng tên file từ client.
- Giới hạn kích thước payload, field count và string length.
- Không deserialize Java native object từ dữ liệu không tin cậy.
- SHA-256 phát hiện hỏng byte; dùng MAC/chữ ký nếu cần chống sửa dữ liệu có chủ ý.
- Mã hóa backup và dữ liệu nhạy cảm theo policy; quản lý key ngoài backup.
- Không ghi payload hoặc thông tin nhạy cảm vào log.
- Giữ artifact hỏng trong quarantine với quyền truy cập hạn chế.

## 28. Kiểm thử cần có

| Nhóm | Kịch bản | Điều kiện đạt |
|---|---|---|
| Codec | Payload rỗng, tối đa, quá giới hạn, checksum sai | Reject chính xác, không cấp phát vô hạn |
| I/O | Short read/write, IOException sau N byte | Loop đúng hoặc chuyển writer sang recovery |
| Crash | Dừng trước/sau force, trước/sau ACK | Mọi ACK tồn tại; outcome chưa ACK được reconcile |
| Recovery | Tail bị cắt, frame corruption, sequence gap | Tail policy rõ; corruption không bị che |
| Concurrency | Hai update cùng expectedRevision | Một commit, một conflict |
| Idempotency | Retry cùng request ID sau timeout | Không tạo duplicate |
| Lock | Hai process cùng mở writer | Chỉ một writer giữ lock |
| Snapshot | Crash khi ghi temp hoặc sau move | Snapshot cũ/WAL vẫn phục hồi được |
| Backup | Copy lỗi, checksum sai, thiếu WAL | Không publish COMPLETE |
| Restore | Restore full backup và replay WAL | Record, revision và sequence đúng |
| Deployment | Windows/Linux, volume mục tiêu | Lock, force và atomic move theo contract |
| Security | Path traversal, quyền sai, symlink | Không truy cập ngoài root |

Test power-loss cần lab/VM/storage fault environment phù hợp. Process kill trong unit test không chứng minh dữ liệu sống sót qua mất điện.

## 29. Acceptance criteria

Bài thực hành chỉ được coi là đạt khi có bằng chứng:

- Tạo, đọc, cập nhật, tombstone và tìm theo trạng thái hoạt động đúng.
- Revision ngăn lost update.
- Request ID ngăn duplicate khi retry.
- Mọi ACK transaction được tìm thấy sau process crash test.
- Incomplete tail cuối được xử lý theo policy.
- Frame corruption hoặc sequence gap làm store dừng an toàn.
- Index rebuild cho kết quả giống trước crash.
- Snapshot được verify trước khi retire WAL.
- Backup có manifest và COMPLETE marker.
- Restore drill đạt RPO/RTO mục tiêu đã đặt.
- Lock ngăn hai writer process đồng thời trên filesystem hỗ trợ.
- Metrics ghi read/write/force/lock wait và recovery duration.
- Deployment inventory ghi OS, JVM, filesystem, mount, volume và durability contract.

## 30. Lộ trình triển khai theo giai đoạn

**Giai đoạn 1 — Yêu cầu và domain model**

- Viết functional requirements và failure model.
- Chốt Profile schema, ID, revision, status và giới hạn payload.
- Định nghĩa API, conflict và idempotency behavior.

**Giai đoạn 2 — Root và format**

- Resolve storage root từ config.
- Tạo StorageLayout và kiểm tra quyền.
- Viết codec, frame header, length validation và checksum.

**Giai đoạn 3 — WAL và commit**

- Implement writeFully và readFully.
- Append frame theo sequence.
- Force trước ACK.
- Xử lý outcome unknown và idempotency.

**Giai đoạn 4 — Concurrency và recovery**

- Thêm local lock và FileLock.
- Scan segment, validate frame và rebuild state.
- Fault injection tại từng operation boundary.

**Giai đoạn 5 — Index và snapshot**

- Dựng index từ WAL.
- Persist snapshot có checksum.
- Rotate WAL và xác định điều kiện compaction.

**Giai đoạn 6 — Backup và vận hành**

- Pin snapshot/WAL boundary.
- Copy và verify backup.
- Restore drill, metrics, alert và runbook.

**Giai đoạn 7 — Deployment qualification**

- Test trên filesystem/volume mục tiêu.
- Xác minh force, atomic move, lock và directory durability.
- Ghi deployment inventory và ký acceptance criteria.

## 31. Deliverables của người học

Nộp một bộ thiết kế và bằng chứng:

1. Tài liệu requirements gồm FR, NFR, failure model và ACK boundary.
2. Sơ đồ thư mục và mô tả vòng đời từng artifact.
3. Đặc tả WAL frame và snapshot format.
4. API contract cho create/get/update/delete/find.
5. Mô tả commit, lock, idempotency và recovery protocol.
6. Java implementation hoặc prototype cho codec, append, force và replay.
7. Test matrix có fault point, input, expected state và kết quả thực tế.
8. Backup manifest mẫu và kết quả restore drill.
9. Deployment inventory của môi trường thử nghiệm.
10. Runbook startup, recovery, backup, restore và xử lý corruption.

## 32. Câu hỏi thiết kế cần giải trình

1. Vì sao WAL là nguồn dữ liệu chuẩn còn index chỉ là derived state?
2. Commit point nằm ở đâu và tại sao ACK chỉ được gửi sau force?
3. Nếu force ném IOException, caller retry thế nào để không tạo duplicate?
4. Vì sao cần cả ReentrantLock và FileLock?
5. Điều gì xảy ra nếu process crash sau khi WAL commit nhưng trước khi cập nhật index?
6. Khi nào được truncate WAL tail và khi nào phải dừng vì corruption?
7. Snapshot được xác minh ra sao trước khi xóa segment cũ?
8. Backup cần ghi sequence S và high-water mark H để làm gì?
9. Hệ thống bảo vệ thế nào trước path traversal và sửa file trái phép?
10. Bằng chứng nào xác nhận storage production đáp ứng durability contract?

## 33. Các quyết định thiết kế cần ghi thành ADR

| Quyết định | Lựa chọn của lab | Lý do cần ghi nhận |
|---|---|---|
| Nguồn dữ liệu chuẩn | Append-only WAL | Có thứ tự commit và replay |
| Serialization | JSON UTF-8 trong binary frame | Dễ kiểm tra payload, framing rõ |
| Integrity | SHA-256 trên header + payload | Phát hiện hỏng byte |
| Concurrency | Một writer process, nhiều reader thread | Giới hạn coordination |
| Update conflict | Expected revision | Ngăn lost update |
| Retry | Request ID bền vững trong WAL | Xử lý ACK bị mất |
| Index | Derived/rebuildable | Không là nguồn commit |
| Snapshot | Checkpoint tại sequence | Giảm thời gian recovery |
| Backup | Snapshot + WAL range | Restore đến high-water mark |
| Multi-host | Không hỗ trợ mặc định | FileLock không phải distributed lock |

Nếu thay đổi một lựa chọn, phải cập nhật failure model, format, test và runbook tương ứng.

## 34. Những lỗi thiết kế cần tránh

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Mỗi hồ sơ ghi đè trực tiếp một file mà không có protocol | Crash có thể để file dở | WAL và commit point rõ |
| ACK ngay sau write | Dữ liệu chưa chắc durable | Force theo contract trước ACK |
| Index là nguồn dữ liệu duy nhất | Index hỏng làm mất trạng thái | Rebuild từ WAL/snapshot |
| Coi IOException nghĩa là chưa commit | Retry tạo duplicate | Outcome unknown và idempotency |
| Chỉ dùng synchronized trong JVM | Không phối hợp process khác | FileLock hoặc coordinator |
| Cắt bỏ mọi frame checksum sai | Che corruption giữa log | Chỉ xử lý incomplete tail theo policy |
| Xóa WAL ngay sau khi snapshot xuất hiện | Snapshot chưa chắc durable/restore được | Verify snapshot và directory semantics |
| Backup active log không có boundary | Backup có thể thiếu hoặc thừa transaction | Rotate/pin và ghi high-water mark |
| Lưu client path trực tiếp | Path traversal | ID opaque và resolve dưới root |
| Test chỉ trên máy dev | Không chứng minh storage production | Qualification trên volume đích |

## 35. Tự đánh giá cuối bài

Hãy tự chấm từng tiêu chí bằng ba trạng thái: chưa làm, đã làm nhưng thiếu bằng chứng, hoặc đã kiểm chứng:

- [ ] Yêu cầu và failure model có thể kiểm tra.
- [ ] Commit point và ACK boundary được mô tả chính xác.
- [ ] WAL frame có giới hạn length, version và checksum.
- [ ] Partial read/write được xử lý.
- [ ] Concurrency và idempotency được kiểm chứng.
- [ ] Recovery phân biệt tail truncation và corruption.
- [ ] Index có thể rebuild.
- [ ] Snapshot/compaction không xóa mất nguồn phục hồi.
- [ ] Backup được verify và restore thử.
- [ ] Root, permission và path được bảo vệ.
- [ ] Durability được test trên hạ tầng đích.
- [ ] RPO/RTO và runbook có bằng chứng.

Một kho hồ sơ trên file chỉ đáng tin khi yêu cầu lưu trữ được chuyển thành protocol có commit point, format có thể kiểm tra, recovery có quy tắc và test có thể tái lập. WAL cung cấp lịch sử commit; snapshot và index tăng tốc truy cập; backup bảo vệ trước volume loss; khóa ngăn writer xung đột; còn deployment qualification xác nhận các bảo đảm của Java thực sự được storage bên dưới thực hiện. Hãy hoàn thành bài lab bằng bằng chứng sau crash và restore, không chỉ bằng việc các API CRUD chạy thành công.
