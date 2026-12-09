# Ghi và công bố bản chụp như một thế hệ dữ liệu mới

Khi kho dữ liệu bằng tệp phát triển lớn, ứng dụng thường cần gom nhiều bản ghi, segment hoặc thay đổi nhỏ thành một bản chụp hoàn chỉnh. Bản chụp (snapshot) đại diện cho một trạng thái dữ liệu tại một generation xác định. Thay vì sửa trực tiếp hàng loạt tệp mà reader đang sử dụng, writer tạo một generation mới, ghi và kiểm tra đầy đủ nội dung, sau đó công bố một manifest hoặc con trỏ để reader chuyển sang generation mới.

Điểm quan trọng là **công bố snapshot chỉ diễn ra sau khi toàn bộ dữ liệu của generation mới đã sẵn sàng**. Reader phải nhìn thấy một generation hoàn chỉnh, không nhìn thấy thư mục đang ghi dở hoặc trộn các segment thuộc hai generation khác nhau. Nếu process dừng trước khi công bố, generation mới chỉ là dữ liệu chưa được tham chiếu và có thể được phục hồi hoặc dọn sau.

Bài học này trình bày cách tổ chức generation bất biến, cách ghi segment và manifest, cách công bố con trỏ CURRENT, cách phối hợp nhiều writer, cách reader giữ một snapshot nhất quán và cách phục hồi sau crash. Nội dung áp dụng cho lưu trữ bền vững bằng tệp trong Java, nơi Path, Files, FileChannel, checksum, khóa và atomic move phối hợp với nhau.

## 1. Snapshot và generation là gì?

Snapshot là tập hợp dữ liệu được xác định như một trạng thái nhất quán. Generation là mã phiên bản của snapshot đó. Một generation thường chứa:

- Các tệp dữ liệu hoặc segment.
- Manifest mô tả danh sách tệp, kích thước, checksum và số bản ghi.
- Thông tin generation, schema version và generation cha.
- Watermark hoặc sequence cho biết snapshot đã bao gồm các thay đổi tới đâu.
- Trạng thái hoàn tất để phân biệt snapshot đã xác minh với thư mục đang xây dựng.

Ví dụ, ứng dụng có các file giao dịch và muốn tạo snapshot gộp:

~~~text
storage/
├── generations/
│   ├── gen-000041/
│   │   ├── records-0001.dat
│   │   ├── records-0002.dat
│   │   └── manifest.json
│   └── gen-000042/
│       ├── records-0001.dat
│       ├── records-0002.dat
│       ├── records-0003.dat
│       └── manifest.json
└── CURRENT
~~~

CURRENT chỉ ra generation đang được công bố. Reader đọc CURRENT một lần, xác định generation, rồi chỉ đọc các tệp được manifest của generation đó liệt kê. Writer có thể xây gen-000043 trong lúc reader vẫn sử dụng gen-000042; cho tới khi CURRENT được công bố lại, gen-000043 chưa phải snapshot hiện hành.

Generation đã công bố nên được xem là bất biến. Nếu cần thay đổi dữ liệu, tạo generation mới thay vì sửa segment của generation đang được reader sử dụng.

## 2. Vì sao cần tách ghi dữ liệu và công bố?

Giả sử ứng dụng ghi snapshot mới trực tiếp vào thư mục đang hoạt động:

~~~text
Reader mở records-0001.dat
Writer ghi đè records-0001.dat
Writer tạo records-0002.dat
Reader mở records-0002.dat
~~~

Reader có thể nhận một phần dữ liệu cũ và một phần dữ liệu mới. Nếu writer bị dừng giữa chừng, thư mục hoạt động có thể chứa một tập tệp không hoàn chỉnh.

Thiết kế theo generation tách hai giai đoạn:

1. **Prepare:** tạo generation mới và ghi toàn bộ nội dung trong vùng chưa được tham chiếu.
2. **Publish:** cập nhật một điểm công bố nhỏ để chuyển reader sang generation mới.

Sơ đồ:

~~~text
Generation 41 đang hoạt động
          |
          v
Tạo generation 42 riêng
          |
          v
Ghi segment + manifest
          |
          v
Force và xác minh nội dung
          |
          v
Công bố CURRENT -> generation 42
          |
          v
Reader mới sử dụng generation 42
Reader cũ hoàn tất với generation 41
~~~

Nếu process dừng trước bước công bố, CURRENT vẫn trỏ tới generation 41. Generation 42 có thể còn trên đĩa nhưng không được reader coi là hiện hành. Đây là điểm giúp recovery phân biệt dữ liệu đã commit với dữ liệu chuẩn bị dở.

## 3. Cấu trúc thư mục đề xuất

Một layout có thể tổ chức như sau:

~~~text
storage/
├── .locks/
│   └── publish.lck
├── generations/
│   ├── gen-000041/
│   │   ├── data-0001.bin
│   │   ├── data-0002.bin
│   │   └── manifest.json
│   └── gen-000042/
│       ├── data-0001.bin
│       ├── data-0002.bin
│       └── manifest.json
├── pointers/
│   └── CURRENT.prev
└── CURRENT
~~~

Vai trò của từng vùng:

| Thành phần | Vai trò |
|---|---|
| generations/ | Chứa các snapshot bất biến theo generation |
| .locks/publish.lck | Khóa ổn định để phối hợp publisher |
| CURRENT | Con trỏ tới generation đang hoạt động |
| pointers/CURRENT.prev | Bản con trỏ trước đó để hỗ trợ recovery nếu chính sách dùng backup pointer |
| manifest.json | Mô tả nội dung của một generation |

Tất cả vùng cần nằm trong phạm vi filesystem đã được chọn và kiểm thử. Nếu cần atomic move cho CURRENT, tệp tạm của CURRENT phải nằm cùng thư mục với CURRENT. Nếu cần đổi tên thư mục generation, thư mục tạm và đích cũng phải ở cùng filesystem; tuy nhiên, có thể tránh phụ thuộc vào atomic directory rename bằng cách ghi generation vào một thư mục riêng chưa được tham chiếu và chỉ công bố sau khi hoàn tất.

Lock file không được thay thế cùng generation. Nó có vòng đời ổn định, tách biệt với dữ liệu có thể được ghi mới.

## 4. Thiết kế manifest của generation

Manifest là mô tả có thẩm quyền về những tệp thuộc snapshot:

~~~json
{
  "manifestVersion": 1,
  "generation": 42,
  "parentGeneration": 41,
  "createdAt": "2026-12-09T04:00:00Z",
  "schemaVersion": 3,
  "normalizationVersion": 2,
  "includedThroughSequence": 981250,
  "recordCount": 125000,
  "segments": [
    {
      "path": "data-0001.bin",
      "size": 8388608,
      "recordCount": 50000,
      "sha256": "..."
    },
    {
      "path": "data-0002.bin",
      "size": 12582912,
      "recordCount": 75000,
      "sha256": "..."
    }
  ]
}
~~~

Các trường quan trọng:

- manifestVersion: version của cấu trúc manifest.
- generation: định danh snapshot mới.
- parentGeneration: snapshot nguồn hoặc generation trước đó.
- schemaVersion: version định dạng dữ liệu.
- includedThroughSequence: watermark của log hoặc luồng thay đổi đã được đưa vào snapshot.
- recordCount: số bản ghi dự kiến.
- segments: danh sách tệp, kích thước, số bản ghi và checksum.

Manifest nên được serialize theo định dạng ổn định, có encoding rõ ràng như UTF-8. Checksum của từng segment giúp phát hiện file thiếu hoặc hỏng. Nếu cần xác minh cả manifest, có thể lưu checksum bên ngoài hoặc dùng framing có checksum riêng; không đặt một checksum tự tham chiếu vào chính nội dung mà nó đang băm nếu không định nghĩa rõ quy tắc loại trừ trường đó.

Không chỉ dựa vào tên thư mục để kết luận generation hợp lệ. Reader phải xác minh manifest, các segment được liệt kê và các ràng buộc giữa chúng.

## 5. Chọn generation ID và tránh trùng tên

Generation ID phải duy nhất trong phạm vi kho dữ liệu và có thể so sánh theo quy tắc đã định. Có thể dùng:

- Sequence tăng dần được cấp dưới khóa publish.
- Sequence kết hợp UUID để tránh trùng khi có nhiều máy hoặc nhiều writer.
- ID ngẫu nhiên duy nhất và một trường logical sequence trong manifest.

Không lấy thời gian hệ thống làm định danh duy nhất nếu có thể có hai lần tạo trong cùng độ phân giải timestamp hoặc đồng hồ bị chỉnh lùi.

Ví dụ tên generation:

~~~text
gen-000042-op-7f3a9c
~~~

Sequence 42 cho thứ tự logic; operation ID giúp nhận diện lần xây cụ thể. Manifest phải ghi cả hai giá trị. Không tái sử dụng tên generation đã tồn tại, kể cả khi thư mục có vẻ rỗng hoặc chưa được CURRENT tham chiếu.

## 6. Chọn nguồn dữ liệu nhất quán để tạo snapshot

Snapshot thường được tạo bằng cách hợp nhất generation trước với các thay đổi mới. Cần xác định rõ tập đầu vào:

- Generation nền (base generation).
- Journal hoặc append log được áp dụng.
- Sequence bắt đầu và kết thúc.
- Quy tắc xử lý tombstone/xóa.
- Quy tắc xử lý bản ghi trùng khóa hoặc xung đột.

Ví dụ, nếu base generation là 41 và log đã có sequence tới 981250, snapshot 42 phải ghi rõ nó đã bao gồm các thay đổi tới sequence 981250. Các entry có sequence lớn hơn phải tiếp tục nằm trong log hoặc được đưa vào snapshot kế tiếp.

Nếu writer tiếp tục append trong lúc snapshot đang được tạo, cần một watermark rõ ràng. Có thể:

1. Lấy khóa ngắn để chụp base generation và log watermark.
2. Xây snapshot từ dữ liệu bất biến tới watermark đó.
3. Trước publish, lấy khóa độc quyền và kiểm tra generation hiện hành cùng trạng thái log.
4. Nếu có thay đổi mới, replay phần log sau watermark hoặc hủy và build lại theo chính sách.
5. Chỉ công bố khi mọi thay đổi cần thiết đã được bao phủ hoặc được bảo đảm tiếp tục phát lại sau snapshot.

Nếu không có journal sequence hoặc cơ chế chụp đầu vào bất biến, không thể chứng minh snapshot đại diện cho một thời điểm nhất quán chỉ bằng cách quét thư mục.

## 7. Xử lý xung đột khi merge

Khi nhiều nguồn có thể chứa cùng một khóa bản ghi, quy tắc merge phải xác định trước. Một số chiến lược:

| Chiến lược | Cách xử lý | Điều kiện |
|---|---|---|
| Last sequence wins | Chọn bản ghi có sequence cao hơn | Sequence đáng tin và duy nhất |
| Version compare | So sánh generation/version của bản ghi | Có quy tắc xử lý version bằng nhau |
| Reject conflict | Dừng build nếu cùng key có nội dung khác | Cần xử lý thủ công hoặc repair |
| Domain merge | Hợp nhất trường theo quy tắc nghiệp vụ | Các trường có phép merge xác định |
| Tombstone wins | Xóa có version/sequence rõ ràng | Phải ngăn bản ghi cũ hồi sinh dữ liệu đã xóa |

Không dùng thứ tự đọc file hoặc thứ tự iteration của HashMap làm quy tắc chọn bản ghi cuối. Thứ tự filesystem không phải thứ tự nghiệp vụ ổn định.

Manifest nên ghi watermark và chính sách merge version. Nếu merge không xác định hoặc gặp hai bản ghi cùng sequence nhưng khác nội dung, dừng và báo conflict thay vì chọn ngẫu nhiên.

## 8. Ghi segment vào generation mới

Tạo thư mục generation mới với tên chưa từng dùng. Vì thư mục này chưa được CURRENT tham chiếu, reader không mở nó. Có thể ghi trực tiếp segment cuối cùng bên trong thư mục generation mới, miễn là mọi writer tuân thủ lock/generation ID và không công bố sớm.

Ví dụ ghi một segment và force:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeForced(Path file, byte[] content)
        throws IOException {
    Path parent = file.getParent();
    if (parent == null) {
        throw new IOException("Segment không có thư mục cha");
    }
    Files.createDirectories(parent);

    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Ghi segment không tiến triển");
            }
        }
        channel.force(true);
    }
}
~~~

CREATE_NEW tránh vô tình ghi đè một segment đã tồn tại. Nếu tên đã có, hãy coi đó là collision hoặc một lần build cũ cần recovery, không tự truncate. Hàm trên giả định content đã được serialize; với dữ liệu lớn, nên ghi theo luồng hoặc theo batch thay vì tạo toàn bộ byte[] trong heap.

Force từng segment trước khi đưa nó vào manifest. Nếu dùng buffered stream, phải flush buffer trước khi force channel tương ứng; đóng stream không thay thế cho chính sách force.

## 9. Tính checksum và xác minh segment

Sau khi ghi segment, tính checksum trên nội dung thực tế từ tệp hoặc trong lúc ghi bằng digest đã được cập nhật đúng thứ tự. Với dữ liệu quan trọng, đọc lại tệp và tính digest độc lập giúp phát hiện lỗi trong bước serialize hoặc write.

Ví dụ SHA-256 theo luồng:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return digest.digest();
}
~~~

Checksum không xác thực nguồn gốc nếu kẻ tấn công có thể sửa cả segment và manifest. Nếu cần chống sửa đổi có chủ đích, dùng MAC hoặc chữ ký số và bảo vệ khóa riêng.

Ngoài checksum, cần kiểm tra:

- Kích thước thực tế bằng kích thước manifest.
- Số bản ghi giải mã được bằng recordCount.
- Mọi record có schema và checksum hợp lệ.
- Không có ID trùng ngoài quy tắc.
- Watermark của record không vượt phạm vi snapshot.
- Mọi relative path đều nằm trong thư mục generation.

## 10. Ghi manifest sau khi tất cả segment hoàn tất

Manifest nên được ghi cuối cùng trong generation. Trình tự:

1. Ghi toàn bộ segment.
2. Force từng segment.
3. Đọc lại hoặc xác minh checksum và record count.
4. Serialize manifest.
5. Ghi manifest vào tệp mới bằng CREATE_NEW.
6. Force manifest.
7. Đọc lại manifest và xác minh cấu trúc.
8. Chỉ sau đó đánh dấu generation là candidate sẵn sàng công bố.

Nếu process dừng trước bước 6, thư mục generation có thể có segment nhưng thiếu manifest hoàn chỉnh. Recovery không được coi thư mục đó là snapshot hợp lệ.

Manifest là hợp đồng giữa writer và reader. Reader không nên tự liệt kê mọi file trong generation rồi coi chúng là dữ liệu; nó chỉ đọc danh sách segment đã được manifest xác thực. Nhờ vậy, file tạm hoặc artifact chẩn đoán không bị diễn giải nhầm thành bản ghi.

## 11. Công bố snapshot bằng CURRENT

CURRENT là điểm công bố nhỏ. Nó có thể chứa generation ID, manifest path, sequence và checksum của manifest:

~~~json
{
  "pointerVersion": 1,
  "publishSequence": 42,
  "generation": "gen-000042-op-7f3a9c",
  "manifest": "generations/gen-000042-op-7f3a9c/manifest.json",
  "manifestSha256": "..."
}
~~~

Writer tạo CURRENT.tmp trong cùng thư mục với CURRENT, ghi đầy đủ nội dung, force, rồi yêu cầu atomic move để thay thế CURRENT. Reader mở CURRENT một lần và dùng pointer đã đọc cho toàn bộ request hoặc lần mở snapshot.

~~~text
CURRENT -> generation 41

Writer chuẩn bị generation 42
  - segments đã ghi
  - manifest đã force
  - checksum đã xác minh

Writer ghi CURRENT.tmp -> force
Writer atomic move CURRENT.tmp -> CURRENT

CURRENT -> generation 42
~~~

Điểm commit logic là thời điểm pointer mới được công bố theo giao thức. Trước thời điểm đó, reader tiếp tục dùng generation cũ. Sau đó, reader mới dùng generation mới.

## 12. Ghi và thay thế CURRENT bằng Java

Ví dụ sau ghi pointer vào tệp tạm và yêu cầu atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishPointer(Path current, byte[] pointerBytes)
        throws IOException {
    Path absolute = current.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("CURRENT không có thư mục cha");
    }
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(
            parent, ".CURRENT-", ".tmp");
    boolean moveAttempted = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi CURRENT tạm không tiến triển");
                }
            }
            channel.force(true);
        }

        moveAttempted = true;
        Files.move(
                temp,
                absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Filesystem không hỗ trợ atomic move cho CURRENT", e);
    } finally {
        if (!moveAttempted) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Ví dụ minh họa thứ tự ghi và công bố. Với ATOMIC_MOVE, các tùy chọn move khác bị bỏ qua theo hợp đồng Java NIO và provider quyết định hành vi khi target đã tồn tại. Vì vậy, phải kiểm thử thay thế CURRENT trên đúng provider. Nếu atomic move không được hỗ trợ, không tự động chuyển sang copy/delete rồi vẫn coi đó là công bố nguyên tử.

Nếu move đã được thử nhưng ném IOException khác, trạng thái có thể cần reconciliation. Không xóa temp hoặc đánh dấu thất bại ngay khi chưa kiểm tra CURRENT thực tế. Đối chiếu nội dung pointer, publishSequence và manifest digest để xác định pointer mới đã được công bố hay chưa.

## 13. Atomicity không đồng nghĩa durability

Atomic move bảo vệ cách namespace chuyển từ một tên sang nội dung mới theo ngữ nghĩa provider hỗ trợ. Nó không tự chứng minh mọi metadata đã bền vững sau mất điện.

Phải phân biệt:

- Force các segment: yêu cầu nội dung và metadata tệp được đồng bộ theo hợp đồng API.
- Force manifest: yêu cầu manifest được đồng bộ trước khi công bố.
- Atomic move CURRENT: giúp reader không nhìn thấy một pointer bị ghi nửa chừng nếu provider hỗ trợ.
- Durability của directory entry: metadata thư mục sau tạo/rename cần được lưu bền vững; Java NIO không có API portable để force directory trên mọi nền tảng.

Nếu cần đảm bảo mạnh qua power loss, phải kiểm chứng filesystem, mount options, thiết bị và cơ chế đồng bộ nền tảng. Có thể cần native API hoặc storage engine chuyên dụng để đồng bộ metadata thư mục. Không tuyên bố power-loss durability chỉ vì FileChannel.force(true) và ATOMIC_MOVE đã trả về bình thường.

## 14. Reader mở snapshot nhất quán

Reader nên:

1. Đọc CURRENT đúng một lần.
2. Xác minh pointer version và checksum.
3. Xác định generation và manifest path.
4. Kiểm tra manifest path nằm dưới root được phép.
5. Đọc và xác minh manifest.
6. Mở các segment được liệt kê trong manifest.
7. Giữ generation ID trong context của request cho tới khi hoàn tất.

Không đọc CURRENT lại giữa một truy vấn nhiều segment. Nếu reader lấy CURRENT lần đầu được generation 41, rồi lấy lần hai được generation 42, nó có thể kết hợp segment của hai snapshot.

Một cách đơn giản là tạo đối tượng SnapshotHandle:

~~~java
record SnapshotHandle(
        long publishSequence,
        String generation,
        Path generationDirectory,
        SnapshotManifest manifest) {
}
~~~

SnapshotHandle đại diện cho một generation cụ thể. Mọi thao tác đọc trong một request dùng cùng handle. Nếu reader cần giữ dữ liệu lâu, hệ thống phải có chính sách giữ generation cũ cho tới khi không còn reader sử dụng.

## 15. Phối hợp nhiều publisher

Hai writer cùng tạo snapshot có thể đọc cùng base generation và cùng sequence tiếp theo. Nếu cả hai công bố mà không phối hợp, writer thứ hai có thể ghi đè pointer của writer thứ nhất hoặc publish snapshot dựa trên base đã cũ.

Dùng lock file ổn định riêng cho publisher:

~~~text
.locks/publish.lck
        |
        +--> Publisher A lấy khóa
        |       đọc CURRENT = generation 41
        |       xây và publish generation 42
        |       nhả khóa
        |
        +--> Publisher B lấy khóa
                đọc CURRENT = generation 42
                xây và publish generation 43
                nhả khóa
~~~

Nếu build snapshot tốn thời gian, có thể xây candidate ngoài khóa sau khi chụp base generation và watermark. Trước khi publish, lấy khóa độc quyền, đọc lại CURRENT và kiểm tra base/watermark. Nếu chúng đã thay đổi, phải rebase candidate, replay log mới hoặc hủy và build lại.

Không chỉ khóa đoạn move CURRENT. Nếu hai publisher cùng tính generation ID, merge input hoặc watermark ngoài khóa, khóa publish ngắn có thể không đủ. Giao thức phải xác định rõ phần nào được phép chạy song song và phần nào phải được xác nhận lại dưới khóa.

## 16. Kết hợp local lock và FileLock

Trong một JVM, dùng ReentrantLock hoặc synchronized để tránh nhiều thread cùng gọi FileChannel.lock trên vùng chồng lấn. Giữa các JVM, dùng FileLock trên lock file ổn định:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class SnapshotPublisher {
    private final Path lockPath;
    private final ReentrantLock localLock = new ReentrantLock();

    SnapshotPublisher(Path lockPath) {
        this.lockPath = lockPath.toAbsolutePath().normalize();
    }

    void publish(IOAction action) throws IOException {
        localLock.lock();
        try {
            Files.createDirectories(lockPath.getParent());
            try (FileChannel channel = FileChannel.open(
                         lockPath,
                         StandardOpenOption.CREATE,
                         StandardOpenOption.WRITE);
                 FileLock processLock = channel.lock()) {
                action.run();
            }
        } finally {
            localLock.unlock();
        }
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

Trong hệ thống nhiều resource, localLock phải được chia sẻ hoặc quản lý theo registry/striping; không tạo một ReentrantLock riêng cho mỗi instance truy cập cùng publish lock. Không rename hoặc xóa lock file khi process có thể đang giữ channel.

FileLock là cơ chế phối hợp dựa trên provider và hệ điều hành. Trên nhiều nền tảng nó có tính advisory; mọi publisher phải tuân thủ cùng lock protocol. Network filesystem cần được kiểm thử riêng.

## 17. Phục hồi sau crash trước khi publish

Nếu process dừng khi đang tạo generation, CURRENT vẫn trỏ tới snapshot trước đó. Khi khởi động lại:

1. Đọc CURRENT và xác minh pointer.
2. Đọc manifest của generation đang được tham chiếu.
3. Xác minh segment và checksum.
4. Nếu hợp lệ, dùng generation đó làm active snapshot.
5. Tìm các generation không được CURRENT hoặc pointer backup tham chiếu.
6. Đánh dấu chúng là orphan candidate; không tự động công bố chỉ vì sequence lớn hơn.
7. Chỉ cleanup orphan sau khi xác nhận không có operation đang chạy và retention cho phép.

Generation có sequence cao hơn không đồng nghĩa đã commit. Nó có thể là candidate bị dừng giữa lúc ghi hoặc một publisher đã build xong nhưng chưa công bố.

## 18. Phục hồi khi CURRENT bị thiếu hoặc hỏng

CURRENT là điểm điều khiển quan trọng, vì vậy nên có chiến lược fallback:

- Giữ bản pointer trước đó theo một giao thức an toàn.
- Dùng hai slot pointer luân phiên, mỗi slot có sequence và checksum.
- Giữ manifest của generation bất biến và xác minh được.
- Có quy trình recovery thủ công nếu không còn pointer hợp lệ.

Với hai slot pointer, reader kiểm tra cả hai, xác minh checksum và generation được tham chiếu, rồi chọn publishSequence cao nhất trong số các slot hợp lệ. Nếu hai slot có cùng sequence nhưng nội dung khác nhau, dừng và báo conflict.

Không quét thư mục rồi chọn generation có tên lớn nhất làm active nếu không có bằng chứng rằng nó đã được publish. Chỉ pointer/commit record hợp lệ mới xác định snapshot được công bố.

Nếu CURRENT hỏng nhưng CURRENT.prev hợp lệ, có thể phục hồi về generation trước, sau khi xác minh toàn bộ manifest và segment. Ghi log rằng đã rollback pointer và giữ artifact hỏng để điều tra.

## 19. Ma trận trạng thái sau sự cố

| CURRENT | Generation mới | Diễn giải | Hành động |
|---|---|---|---|
| Trỏ generation cũ, hợp lệ | Chưa tồn tại | Crash trước khi tạo | Dùng generation cũ |
| Trỏ generation cũ, hợp lệ | Có thư mục thiếu segment/manifest | Build dở | Dùng cũ; quarantine hoặc cleanup candidate sau |
| Trỏ generation cũ, hợp lệ | Generation mới đầy đủ | Candidate chưa publish | Dùng cũ; chỉ tiếp tục publish nếu operation record còn hợp lệ |
| Trỏ generation mới, hợp lệ | Generation mới đầy đủ | Publish đã commit | Dùng generation mới |
| Trỏ generation mới, manifest sai | Generation mới hỏng | Pointer không trỏ tới snapshot dùng được | Thử pointer backup hợp lệ; nếu không có thì dừng và recovery |
| CURRENT thiếu/hỏng | Có pointer backup hợp lệ | Pointer chính lỗi | Xác minh backup rồi phục hồi theo chính sách |
| CURRENT và backup đều hỏng | Có nhiều generation | Không xác định được commit point | Dừng, không tự chọn generation lớn nhất |

Không cleanup dữ liệu cũ trước khi xác nhận pointer mới và manifest mới có thể được đọc lại. Giữ generation trước là một phần của khả năng rollback.

## 20. Giữ generation cũ cho reader đang hoạt động

Sau khi CURRENT chuyển sang generation mới, reader đã mở generation cũ có thể vẫn đang đọc. Xóa thư mục cũ ngay lập tức có thể khiến reader thất bại khi nó mở segment tiếp theo.

Các chiến lược:

- Reader giữ shared FileLock trên lock file trong toàn bộ vòng đời SnapshotHandle; publisher dùng exclusive lock khi cleanup.
- Reference counting trong một JVM kết hợp với cơ chế liên tiến trình nếu nhiều process đọc.
- Grace period: giữ generation cũ lâu hơn thời gian đọc tối đa đã xác định.
- Snapshot pin file có ID riêng và cleanup chỉ xóa generation không còn pin hợp lệ.

Reference counting chỉ trong heap không đủ nếu reader nằm ở process khác. Nếu dùng pin file, cần xử lý process crash để pin stale không giữ dữ liệu mãi. Nếu dùng FileLock, cần nhớ khóa gắn với lock file ổn định, không phải data generation có thể bị xóa.

## 21. Cleanup và retention an toàn

Cleanup chỉ được xóa generation khi:

1. Không phải generation đang được CURRENT tham chiếu.
2. Không phải generation fallback cần giữ.
3. Không có reader hoặc process nào còn pin generation.
4. Đã qua retention window theo chính sách.
5. Manifest và backup cần thiết đã được lưu ở nơi an toàn.
6. Có lock hoặc cơ chế coordination ngăn publisher/reader tạo tham chiếu mới trong lúc xóa.

Không xóa một thư mục chỉ vì tên có hậu tố .tmp nếu chưa kiểm tra operation record và tuổi của nó. Một process khác có thể vẫn đang xây candidate. Có thể ghi trạng thái BUILDING/READY/ORPHAN trong metadata, nhưng metadata đó cũng phải có quy tắc ghi và recovery.

## 22. Công bố snapshot và cập nhật index

Nếu ứng dụng có in-memory index, index phải gắn với generation:

~~~text
CURRENT -> generation 42
             |
             +--> build in-memory index for 42
             |
             +--> publish IndexSnapshot(generation=42)
~~~

Không publish index generation 42 trước khi CURRENT và dữ liệu generation 42 được xác nhận commit. Nếu process dừng sau khi CURRENT được công bố nhưng trước khi index mới được publish, startup tiếp theo có thể rebuild index từ generation 42.

Trong lúc cập nhật, reader cần dùng một cặp snapshot nhất quán: data generation và index generation phải giống nhau. Nếu index vẫn ở generation 41 trong khi data pointer đã chuyển sang 42, ứng dụng nên tiếp tục dùng snapshot 41 nếu dữ liệu đó còn được giữ, hoặc tạm thời chưa READY cho các truy vấn phụ thuộc index mới.

## 23. Kiểm thử quá trình build và publish

Một bộ test nên tạo lỗi tại từng ranh giới:

- Dừng sau khi tạo thư mục generation.
- Dừng giữa lúc ghi segment.
- Dừng sau khi force segment nhưng trước manifest.
- Dừng giữa lúc ghi manifest.
- Dừng sau manifest force nhưng trước CURRENT.tmp.
- Dừng sau khi force CURRENT.tmp nhưng trước move.
- Move CURRENT trả về lỗi; restart và probe trạng thái pointer.
- Dừng sau move nhưng trước ghi nhận operation COMMITTED.
- Hai publisher cùng bắt đầu từ một base generation.
- Writer append log trong lúc snapshot đang build.
- Reader giữ generation cũ trong khi publisher chuyển CURRENT.
- Cleanup chạy khi reader còn mở snapshot.
- CURRENT hỏng, thiếu hoặc checksum sai.
- Một segment bị thiếu, sai size hoặc sai digest.
- Manifest trỏ ra ngoài thư mục generation.
- Filesystem không hỗ trợ ATOMIC_MOVE.

Với mỗi test, xác minh reader chỉ thấy generation hoàn chỉnh, snapshot đã commit có thể phục hồi và generation chưa publish không bị chọn nhầm.

## 24. Kiểm tra manifest và path an toàn

Manifest là dữ liệu đầu vào, vì vậy phải validate:

- generation ID đúng định dạng và không chứa path separator.
- segment path là relative path, không có thành phần ..
- Đường dẫn resolve vẫn nằm trong generation directory.
- Không đi theo symbolic link ngoài chính sách.
- Số lượng segment, record count và kích thước nằm trong giới hạn.
- Checksum có đúng thuật toán và độ dài.
- Schema version được hỗ trợ.
- Watermark không lùi hoặc vượt sequence hợp lệ.

Không nối trực tiếp chuỗi từ manifest vào path mà không xác minh. Ví dụ:

~~~java
Path generationRoot = generationDir.toAbsolutePath().normalize();
Path segment = generationRoot.resolve(relativeSegment).normalize();

if (!segment.startsWith(generationRoot)) {
    throw new IOException("Segment path thoát khỏi generation");
}
~~~

Đoạn kiểm tra containment phải đi kèm chính sách symbolic link và quyền thư mục. Path.startsWith kiểm tra thành phần đường dẫn sau normalize; nó không tự ngăn TOCTOU nếu đối tượng bị thay đổi sau kiểm tra.

## 25. Quan sát tiến trình snapshot

Ghi metric và log theo generation:

| Metric | Mục đích |
|---|---|
| snapshot_build_duration | Thời gian tạo snapshot |
| snapshot_publish_duration | Thời gian công bố pointer |
| snapshot_generation | Generation mới |
| snapshot_parent_generation | Generation nguồn |
| snapshot_record_count | Số bản ghi |
| snapshot_bytes_written | Tổng byte đã ghi |
| snapshot_segments | Số segment |
| snapshot_checksum_failures | Số lỗi checksum |
| snapshot_retries | Số lần rebase/retry |
| snapshot_orphans | Số generation chưa được tham chiếu |
| active_readers_by_generation | Số reader/pin theo generation |

Log nên có operation ID, generation, parent generation, watermark, trạng thái publish và nguyên nhân failure. Không ghi payload nhạy cảm của bản ghi vào log.

## 26. Những sai lầm thường gặp

- **Ghi đè snapshot đang hoạt động:** reader có thể thấy tập dữ liệu nửa cũ nửa mới. Ghi generation mới riêng.
- **Công bố CURRENT trước khi segment hoàn tất:** reader có thể trỏ tới file thiếu. Force và xác minh toàn bộ generation trước.
- **Chỉ dựa vào tên thư mục để chọn generation:** candidate chưa publish có thể có sequence lớn nhất. Dựa vào pointer/commit record.
- **Đọc CURRENT nhiều lần trong một request:** request có thể trộn hai generation. Đọc một lần và giữ SnapshotHandle.
- **Hai publisher không khóa:** có thể ghi đè pointer hoặc publish candidate từ base cũ. Dùng stable publish lock và revalidate base.
- **Xóa generation cũ ngay sau publish:** reader cũ có thể còn sử dụng. Dùng pin, shared lock hoặc grace period.
- **Coi atomic move là power-loss durability:** namespace atomicity và persistence sau mất điện là hai thuộc tính khác nhau.
- **Tự động copy/delete khi atomic move không hỗ trợ:** thay đổi ngữ nghĩa công bố mà không có giao thức recovery tương ứng.
- **Không ghi watermark:** không biết snapshot đã bao gồm log tới đâu, dễ bỏ sót hoặc áp dụng lặp thay đổi.
- **Merge theo thứ tự filesystem:** kết quả không ổn định. Dùng sequence/version và quy tắc xung đột rõ ràng.
- **Cleanup orphan ngay khi khởi động:** có thể xóa candidate còn thuộc một operation đang tiếp tục. Xác minh trạng thái và khóa trước.

## 27. Quy trình vận hành đề xuất

Một quy trình snapshot generation có thể thực hiện:

1. Lấy stable publish lock hoặc chụp base generation và watermark theo giao thức.
2. Tạo generation ID duy nhất và thư mục chưa được tham chiếu.
3. Đọc base snapshot cùng các thay đổi tới watermark đã chọn.
4. Merge theo sequence/version và quy tắc conflict đã định.
5. Ghi từng segment bằng CREATE_NEW.
6. Force segment, đọc lại và xác minh checksum/record count.
7. Ghi manifest cuối cùng, force và xác minh.
8. Nếu build ngoài khóa, lấy publish lock và kiểm tra base generation/watermark vẫn hợp lệ.
9. Ghi CURRENT.tmp trong cùng thư mục với CURRENT, force nội dung.
10. Công bố CURRENT bằng atomic move đã được kiểm thử.
11. Nếu kết quả move không rõ, reconciliation CURRENT và manifest trước khi retry.
12. Reader mới đọc CURRENT một lần và mở đúng generation.
13. Giữ generation cũ cho reader đang hoạt động và pointer fallback.
14. Cleanup generation không còn được tham chiếu sau retention và kiểm tra pin.

Nếu filesystem không hỗ trợ atomic move hoặc yêu cầu durability vượt quá những gì Java NIO portable cung cấp, phải dùng cơ chế công bố phù hợp với nền tảng đã kiểm chứng hoặc một storage engine khác. Không hạ cấp âm thầm mà vẫn tuyên bố cùng mức bảo đảm.

## Kết luận

Ghi snapshot như một generation mới giúp tách việc chuẩn bị dữ liệu khỏi thời điểm công bố. Hãy ghi segment vào thư mục generation chưa được tham chiếu, force và xác minh từng tệp, ghi manifest hoàn chỉnh, rồi công bố một pointer nhỏ như CURRENT bằng giao thức atomic move đã được kiểm chứng. Reader đọc pointer một lần và giữ cùng generation trong suốt thao tác; publisher phối hợp bằng lock file ổn định; recovery chỉ chọn generation được pointer hợp lệ tham chiếu; cleanup giữ lại snapshot cũ cho tới khi không còn reader sử dụng. Cách tổ chức này làm cho crash trước publish để lại candidate chưa commit, còn crash sau publish có thể được phục hồi bằng cách xác minh pointer và manifest.
