# Dùng thế hệ dữ liệu và manifest để công bố một tập tệp

Một thao tác nghiệp vụ có thể cần thay đổi nhiều tệp cùng lúc. Ví dụ, khi chuyển tiền giữa hai tài khoản, ứng dụng phải giảm số dư của tài khoản nguồn, tăng số dư tài khoản đích và cập nhật sổ giao dịch. Nếu mỗi tệp được thay thế độc lập, process có thể dừng sau khi chỉ một phần thay đổi đã được công bố. Sau restart, kho dữ liệu có thể chứa trạng thái mà nghiệp vụ chưa từng cho phép.

Hệ thống tệp thông thường không cung cấp một transaction nguyên tử portable bao trùm nhiều đường dẫn. Một cách tổ chức là ghi các nội dung mới thành một **thế hệ dữ liệu bất biến**, tạo manifest mô tả toàn bộ tập tệp thuộc thế hệ đó, rồi công bố một con trỏ duy nhất tới manifest. Reader luôn bắt đầu từ một con trỏ và chỉ đọc các tệp được manifest chỉ định. Khi con trỏ chuyển sang thế hệ mới, toàn bộ tập thay đổi được nhìn nhận như một đơn vị logic.

Bài học này trình bày cách dùng generation và manifest để xây dựng giao dịch nhiều tệp trong Java. Trọng tâm là staging dữ liệu, xác minh write set, commit point, phát hiện xung đột, recovery sau crash và thu hồi dữ liệu cũ mà không làm hỏng snapshot đang được reader sử dụng.

## 1. Vấn đề khi cập nhật nhiều tệp độc lập

Giả sử một giao dịch cập nhật hai tài khoản và một sổ giao dịch:

~~~text
accounts/A.json
accounts/B.json
ledger/transactions.log
~~~

Nếu ứng dụng thay từng tệp theo thứ tự:

1. Ghi tài khoản A mới.
2. Ghi tài khoản B mới.
3. Append giao dịch vào ledger.

Process có thể dừng sau bước 1. Khi khởi động lại, tài khoản A đã thay đổi nhưng B và ledger vẫn ở trạng thái cũ. Mỗi lần thay thế riêng lẻ có thể đã nguyên tử, nhưng toàn bộ nghiệp vụ không nguyên tử.

Một manifest generation tạo ra một điểm công bố chung:

~~~text
CURRENT -> generation 10

Tạo generation 11:
  accounts/A.json       phiên bản mới
  accounts/B.json       phiên bản mới
  ledger/segment-11.log phiên bản mới
  manifest.json         mô tả cả ba tệp

Xác minh generation 11
Atomic replace CURRENT -> generation 11
~~~

Trước khi CURRENT được công bố, reader tiếp tục dùng generation 10. Sau khi CURRENT được công bố, reader mới dùng generation 11. Không có trạng thái logic trong đó chỉ một phần write set đã được công bố.

## 2. Mô hình generation và manifest

Một generation đại diện cho toàn bộ namespace dữ liệu tại một phiên bản. Manifest là danh sách có thẩm quyền về nội dung và đường dẫn thuộc generation:

~~~text
store/
├── .locks/
│   └── commit.lck
├── generations/
│   ├── gen-000010/
│   │   └── manifest.json
│   └── gen-000011/
│       └── manifest.json
├── blobs/
│   ├── 1a/
│   │   └── 1a...e9
│   └── 8f/
│       └── 8f...22
└── CURRENT
~~~

Manifest có thể ánh xạ đường dẫn logic sang blob bất biến:

~~~json
{
  "manifestVersion": 1,
  "generation": 11,
  "parentGeneration": 10,
  "transactionId": "tx-7d1f",
  "commitSequence": 11,
  "entries": {
    "accounts/A.json": {
      "blob": "1a/1a...e9",
      "size": 256,
      "sha256": "1a...e9"
    },
    "accounts/B.json": {
      "blob": "8f/8f...22",
      "size": 264,
      "sha256": "8f...22"
    }
  },
  "deleted": [
    "tmp/obsolete.json"
  ]
}
~~~

Các trường cốt lõi:

- generation: phiên bản logic của toàn bộ namespace.
- parentGeneration: generation nền mà transaction dựa vào.
- transactionId: định danh duy nhất cho lần commit.
- commitSequence: thứ tự commit đã được cấp.
- entries: các đường dẫn logic và nội dung tương ứng.
- deleted: các đường dẫn đã bị xóa khỏi namespace.
- blob, size và sha256: định danh nội dung bất biến và thông tin xác minh.

Manifest phải có schema version và encoding xác định. Reader không được tự liệt kê thư mục blobs để suy ra dữ liệu nghiệp vụ; nó chỉ đọc các entry được manifest tham chiếu.

## 3. Vì sao manifest là commit point?

Giả sử toàn bộ nội dung mới đã được ghi và xác minh, nhưng chưa có manifest hoặc con trỏ mới. Các tệp đó chưa thuộc snapshot hiện hành. Khi con trỏ được thay thế, manifest mới trở thành điểm bắt đầu cho mọi reader mới.

~~~text
             PREPARE
                |
                v
      Ghi blobs / generation
                |
                v
      Xác minh checksum và schema
                |
                v
        Ghi manifest bất biến
                |
                v
      Force nội dung theo chính sách
                |
                v
              COMMIT
                |
                v
      Thay CURRENT bằng atomic move
                |
                v
       Reader mới dùng generation mới
~~~

Điểm commit logic là lúc pointer hiện hành được chuyển sang manifest mới theo giao thức đã chọn. Tất cả tệp mà manifest tham chiếu phải sẵn sàng trước thời điểm đó. Nếu process dừng trong giai đoạn prepare, CURRENT vẫn trỏ tới generation cũ và các blob mới chưa được công bố.

Manifest chỉ là commit point khi reader tuân thủ quy tắc: đọc pointer một lần, xác minh manifest, rồi chỉ sử dụng các entry thuộc manifest đó. Nếu reader tự dò thư mục và lấy cả tệp chưa được manifest tham chiếu, ranh giới transaction bị phá vỡ.

## 4. Chọn cách lưu nội dung của generation

Có hai mô hình chính:

### Mô hình A: Mỗi generation chứa bản sao đầy đủ

~~~text
generations/
├── gen-10/
│   ├── accounts/A.json
│   ├── accounts/B.json
│   └── manifest.json
└── gen-11/
    ├── accounts/A.json
    ├── accounts/B.json
    └── manifest.json
~~~

Ưu điểm là dễ đọc và dễ cleanup theo generation. Nhược điểm là mỗi lần commit phải sao chép cả những tệp không thay đổi, tốn dung lượng và I/O.

### Mô hình B: Manifest tham chiếu tới blob bất biến

~~~text
blobs/
├── 1a...e9
├── 8f...22
└── c4...10

generation 10 manifest:
  accounts/A.json -> blob 1a...e9
  accounts/B.json -> blob 8f...22

generation 11 manifest:
  accounts/A.json -> blob c4...10
  accounts/B.json -> blob 8f...22
~~~

Blob không thay đổi sau khi tạo. Generation mới chỉ cần ghi blob cho nội dung thay đổi và tạo manifest mới tham chiếu cả blob cũ lẫn blob mới. Mô hình này tiết kiệm dung lượng khi phần lớn dữ liệu không đổi, nhưng cần garbage collection dựa trên khả năng truy cập từ mọi manifest còn được giữ.

Không trộn hai mô hình mà thiếu quy tắc sở hữu. Nếu manifest tham chiếu blob ở generation cũ, cleanup generation cũ không được xóa blob đó chỉ vì thư mục generation cũ đã hết retention.

## 5. Thiết kế transaction record

Mỗi transaction nên có định danh và tập thay đổi rõ ràng:

| Trường | Ý nghĩa |
|---|---|
| transactionId | UUID hoặc ID duy nhất cho lần cập nhật |
| baseGeneration | Generation mà transaction đã đọc |
| expectedCommitSequence | Sequence dự kiến nếu commit |
| readSet | Các entry được đọc để ra quyết định |
| writeSet | Các đường dẫn sẽ tạo hoặc thay thế |
| deleteSet | Các đường dẫn sẽ xóa khỏi namespace |
| stagedBlobs | Blob mới đã được ghi và xác minh |
| candidateManifest | Manifest generation mới |
| state | Trạng thái prepare, commit, abort hoặc conflict |

Write set mô tả dữ liệu được thay đổi. Read set mô tả dữ liệu đã ảnh hưởng tới quyết định nghiệp vụ. Chỉ kiểm tra write set có thể chưa đủ: transaction có thể đọc một tài khoản hoặc cấu hình rồi ghi một tệp khác dựa trên giá trị đó. Nếu dữ liệu được đọc thay đổi trước commit, transaction có thể không còn hợp lệ.

Transaction record cũng cần version và checksum nếu được lưu bền vững. Nếu ứng dụng có thể phục hồi sau crash, trạng thái transaction không được chỉ tồn tại trong heap.

## 6. Ghi blob bất biến

Với content-addressed storage, tên blob được tính từ nội dung, thường bằng SHA-256. Cùng một nội dung tạo cùng một ID; nội dung khác tạo ID khác với xác suất va chạm rất thấp.

Quy trình:

1. Serialize nội dung mới.
2. Tính SHA-256.
3. Xác định đường dẫn blob từ digest.
4. Nếu blob đã tồn tại, xác minh size và digest rồi tái sử dụng.
5. Nếu chưa có, ghi bằng CREATE_NEW vào vị trí staging.
6. Force file theo chính sách.
7. Xác minh lại nội dung.
8. Công bố blob bất biến vào blob store.

Ví dụ tạo tên blob từ digest:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256Hex(byte[] content) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(content);
        return HexFormat.of().formatHex(digest);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("JDK thiếu SHA-256", e);
    }
}
~~~

HexFormat có từ Java 17. Với Java 8 hoặc Java 11, có thể dùng một hàm chuyển byte array sang chuỗi hex. Không dùng tên do caller cung cấp làm blob ID; tên phải được tạo từ digest đã tính.

Khi hai transaction đồng thời tạo cùng blob, CREATE_NEW giúp một writer thắng việc tạo tên. Writer còn lại có thể đọc lại blob đã tồn tại và xác minh nội dung. Không được giả định file tồn tại là đúng chỉ vì tên của nó khớp digest.

## 7. Ghi blob an toàn bằng FileChannel

Ví dụ ghi một blob mới:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeBlob(Path blobPath, byte[] content)
        throws IOException {
    Path parent = blobPath.getParent();
    if (parent == null) {
        throw new IOException("Blob path không có thư mục cha");
    }
    Files.createDirectories(parent);

    try (FileChannel channel = FileChannel.open(
            blobPath,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Ghi blob không tiến triển");
            }
        }
        channel.force(true);
    }
}
~~~

Đoạn mã giả định blobPath là đường dẫn duy nhất bên trong staging directory riêng của transaction, không phải đường dẫn blob cuối cùng được manifest tham chiếu. Với dữ liệu lớn, dùng streaming writer để không giữ toàn bộ nội dung trong byte array. Sau khi force và xác minh digest, publisher chuyển blob staging sang content-addressed path trên cùng filesystem. Nếu đích đã tồn tại do transaction khác tạo cùng nội dung, xác minh size và digest của đích rồi bỏ bản staging; nếu đích không khớp, dừng và báo corruption thay vì ghi đè.

Blob chỉ được manifest tham chiếu sau khi đã ghi đủ và xác minh. Không sửa blob đã được manifest cũ tham chiếu; mọi thay đổi tạo blob mới.

## 8. Xây dựng manifest mới từ base generation

Transaction đọc manifest hiện hành làm base. Sau đó tạo bản đồ candidate:

1. Sao chép logical entries của base manifest.
2. Áp dụng write set: thay entry bằng blob mới.
3. Áp dụng delete set: loại entry khỏi namespace.
4. Kiểm tra ràng buộc giữa các tệp.
5. Gán generation mới và parentGeneration.
6. Ghi manifest bất biến.

Ví dụ:

~~~text
Base generation 20:
  accounts/A.json -> blob A1
  accounts/B.json -> blob B1
  ledger/current  -> blob L1

Transaction tx-21:
  write accounts/A.json -> blob A2
  write accounts/B.json -> blob B2
  write ledger/current  -> blob L2

Candidate generation 21:
  accounts/A.json -> blob A2
  accounts/B.json -> blob B2
  ledger/current  -> blob L2
~~~

Nếu transaction chỉ thay đổi accounts/A.json, manifest mới vẫn tham chiếu blob cũ của B và ledger. Không cần sao chép các blob bất biến đó.

Delete set phải được thể hiện trong manifest mới bằng việc bỏ entry khỏi namespace hoặc ghi tombstone theo schema. Nếu chỉ bỏ entry, cần giữ thông tin tombstone trong log hoặc transaction record khi replication, audit hay merge cần biết việc xóa đã xảy ra.

## 9. Kiểm tra ràng buộc giữa nhiều tệp

Một transaction nhiều tệp thường có các ràng buộc xuyên tệp:

- Tài khoản nguồn và đích đều tồn tại.
- Tổng số dư thay đổi cân bằng.
- Index trỏ tới các bản ghi có thật.
- Manifest tham chiếu mọi blob cần thiết.
- Quan hệ cha-con không tạo tham chiếu mồ côi.
- ID duy nhất không bị trùng.
- Schema của các tệp liên quan tương thích.

Các ràng buộc này phải được kiểm tra trên candidate generation trước khi công bố. Không chỉ kiểm tra từng file riêng lẻ, vì hai file có thể đều hợp lệ về cú pháp nhưng mâu thuẫn nghiệp vụ với nhau.

Ví dụ một chuyển tiền phải xác minh:

~~~text
source.balance_after = source.balance_before - amount
target.balance_after = target.balance_before + amount
ledger.amount = amount
ledger.source = source.id
ledger.target = target.id
~~~

Chỉ khi tất cả quan hệ cùng đúng trong candidate manifest, transaction mới đủ điều kiện commit.

## 10. Công bố manifest như một transaction

Manifest mới nên được ghi vào một tệp bất biến theo generation:

~~~text
generations/gen-000021/manifest.json
~~~

Sau khi manifest và mọi blob được xác minh, ghi pointer tạm:

~~~json
{
  "pointerVersion": 1,
  "commitSequence": 21,
  "generation": 21,
  "manifest": "generations/gen-000021/manifest.json",
  "manifestSha256": "..."
}
~~~

Pointer CURRENT là điểm công bố chung cho toàn bộ tập tệp. Thay thế CURRENT bằng atomic move đã được kiểm chứng trên filesystem triển khai. Vì manifest tham chiếu tất cả tệp trong transaction, reader mới nhìn thấy toàn bộ write set cùng lúc theo namespace logic.

Nếu atomic move không được hỗ trợ, không âm thầm dùng copy/delete rồi giữ nguyên tuyên bố atomic. Cần chọn một cơ chế công bố khác đã được thiết kế và kiểm chứng, hoặc từ chối transaction.

## 11. Reader phải mở một generation duy nhất

Reader thực hiện:

1. Đọc CURRENT đúng một lần.
2. Xác minh pointer và checksum.
3. Đọc manifest generation được chỉ ra.
4. Xác minh manifest và các blob cần dùng.
5. Giữ manifest/generation trong suốt request.
6. Mở các logical path thông qua blob reference trong manifest.

Không để mỗi lần đọc một file lại đọc CURRENT mới. Nếu reader đọc A từ generation 20, sau đó CURRENT đổi, rồi đọc B từ generation 21, nó có thể thấy một trạng thái chưa từng tồn tại như một transaction.

Một SnapshotHandle có thể giữ manifest đã nạp:

~~~java
record SnapshotHandle(
        long generation,
        String manifestDigest,
        TransactionManifest manifest) {
}
~~~

Mọi thao tác trong cùng request nhận cùng SnapshotHandle. Manifest và blob bất biến giúp reader tiếp tục dùng snapshot cũ ngay cả khi CURRENT đã chuyển sang generation mới.

## 12. Khóa và phối hợp nhiều transaction

Hai transaction có thể cùng đọc base generation 20:

~~~text
Transaction A                     Transaction B
-------------                     -------------
Read generation 20                Read generation 20
Build candidate 21-A              Build candidate 21-B
Acquire commit lock                Wait
Publish generation 21-A
Release lock
                                  Acquire commit lock
                                  Read CURRENT = 21-A
                                  Detect base mismatch
                                  Rebase, retry or abort
~~~

Nếu B vẫn publish candidate dựa trên generation 20, nó có thể xóa mất thay đổi của A. Vì vậy, publisher phải kiểm tra base generation ngay trước commit.

Một cách là xây candidate ngoài khóa để giảm thời gian chặn, sau đó:

1. Lấy local lock trong JVM.
2. Lấy FileLock trên lock file ổn định giữa các process.
3. Đọc CURRENT hiện hành.
4. So sánh với baseGeneration của transaction.
5. Kiểm tra read set và write set.
6. Nếu hợp lệ, cấp commitSequence và publish pointer.
7. Nhả FileLock và local lock.

Lock file phải riêng biệt với CURRENT và không bị rename, replace hoặc xóa trong vận hành.

## 13. Phát hiện xung đột bằng read set và write set

Chỉ kiểm tra base generation bằng nhau là chính sách đơn giản nhưng có thể từ chối cả những transaction không xung đột. Có thể dùng read set và write set:

| Tình huống | Quyết định |
|---|---|
| A và B sửa cùng logical path | Conflict |
| A sửa path mà B đã đọc để tính kết quả | Conflict nếu kết quả phụ thuộc giá trị cũ |
| A và B sửa hai path độc lập, không có ràng buộc chéo | Có thể rebase B |
| A xóa path mà B sửa | Conflict |
| A sửa path mà B xóa | Conflict |
| Hai transaction thêm cùng unique key | Conflict |

Rebase không chỉ là thay parentGeneration. Phải đọc manifest mới nhất, áp dụng lại thay đổi trên base mới và chạy lại các invariant nghiệp vụ. Nếu transaction đã tính số dư dựa trên tài khoản cũ, không thể chỉ ghép blob mới vào manifest mới mà bỏ qua phép tính.

Nếu không thể chứng minh hai transaction độc lập, từ chối transaction cũ và yêu cầu caller đọc lại rồi tính lại là lựa chọn an toàn hơn.

## 14. Trình tự transaction đầy đủ

Một giao dịch nhiều tệp có thể theo các bước:

~~~text
BEGIN
  |
  v
Read base manifest
  |
  v
Collect read set / write set / delete set
  |
  v
Write immutable blobs
  |
  v
Build candidate manifest
  |
  v
Validate cross-file invariants
  |
  v
Force and verify blobs + manifest
  |
  v
Acquire commit lock
  |
  v
Revalidate base / read set
  |
  +---- conflict ----> ABORT or REBASE
  |
  v
Publish CURRENT
  |
  v
COMMITTED
~~~

Các trạng thái có thể lưu trong transaction journal:

| State | Ý nghĩa |
|---|---|
| NEW | Transaction vừa được tạo |
| PREPARING | Đang ghi blob và candidate manifest |
| PREPARED | Candidate đã hoàn chỉnh và được xác minh |
| COMMITTING | Đang yêu cầu công bố pointer |
| COMMITTED | CURRENT đã được xác minh trỏ tới generation mới |
| ABORTED | Transaction bị hủy trước commit |
| CONFLICT | Base hoặc invariant không còn hợp lệ |

Nếu journal dừng ở COMMITTING, recovery phải đọc CURRENT và manifest để xác định kết quả. Không kết luận thất bại chỉ vì process chưa ghi trạng thái COMMITTED.

## 15. Java: ghi pointer bằng tệp tạm và atomic move

Ví dụ sau minh họa điểm công bố:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(Path current, byte[] pointerBytes)
        throws IOException {
    Path target = current.toAbsolutePath().normalize();
    Path parent = target.getParent();
    if (parent == null) {
        throw new IOException("CURRENT không có thư mục cha");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(
            parent, ".CURRENT-", ".pending");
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
                    throw new IOException("Ghi pointer không tiến triển");
                }
            }
            channel.force(true);
        }

        moveAttempted = true;
        Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } finally {
        if (!moveAttempted) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Tệp tạm nằm cùng thư mục với CURRENT để tránh yêu cầu move xuyên filesystem. Khi move đã được thử nhưng ném lỗi, temp được giữ lại để reconciliation. Caller phải đọc lại CURRENT và đối chiếu transaction ID, commit sequence, generation và manifest digest trước khi retry hoặc cleanup.

Khi dùng ATOMIC_MOVE, các tùy chọn move khác bị bỏ qua theo hợp đồng Java NIO; provider quyết định hành vi khi đích đã tồn tại. Vì vậy, phải kiểm thử replace CURRENT trên đúng provider. FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo hợp đồng API, nhưng không phải API portable để force metadata thư mục sau rename. Không suy rộng thành bảo đảm power-loss trên mọi thiết bị.

## 16. Recovery sau crash

Recovery bắt đầu từ CURRENT, không bắt đầu bằng cách chọn thư mục generation mới nhất:

1. Đọc và xác minh CURRENT.
2. Đọc manifest được CURRENT tham chiếu.
3. Xác minh các blob mà manifest cần.
4. Nếu tất cả hợp lệ, generation đó là snapshot hiện hành.
5. Đọc transaction journal để xác định các candidate đang dở.
6. Candidate chưa được CURRENT tham chiếu không được coi là đã commit.
7. Nếu journal ở COMMITTING, đối chiếu transaction ID và commit sequence với CURRENT.
8. Chỉ ghi COMMITTED khi pointer thực tế xác nhận transaction đã công bố.
9. Cleanup blob thừa theo chính sách GC sau khi xác nhận không còn transaction hoặc generation nào cần chúng.

Các tình huống:

| Trạng thái sau restart | Cách xử lý |
|---|---|
| Blob mới chưa ghi đủ, CURRENT cũ | Dùng generation cũ; bỏ hoặc quarantine staging |
| Blob đủ, manifest chưa hoàn tất | Dùng generation cũ; candidate chưa publish |
| Manifest đủ, CURRENT vẫn cũ | Transaction chưa commit; có thể retry sau khi revalidate |
| CURRENT trỏ generation mới, manifest hợp lệ | Transaction đã commit |
| CURRENT mới nhưng manifest hoặc blob thiếu | Dừng và recovery từ pointer backup/backup dữ liệu |
| Không đọc được CURRENT do lỗi I/O/quyền | UNKNOWN; không tự chọn generation |

Nếu move CURRENT trả về lỗi, không dùng exception làm kết luận cuối. Đọc lại pointer và xác minh transaction identity. Có thể move đã được thực hiện trước khi caller nhận lỗi.

## 17. Rollback và bù trừ

Trước commit, transaction có thể abort bằng cách bỏ candidate manifest và đánh dấu blob không còn được tham chiếu để GC sau. Dữ liệu hiện hành không thay đổi vì CURRENT vẫn trỏ tới generation cũ.

Sau commit, không nên rollback bằng cách sửa trực tiếp các blob hoặc manifest đã công bố. Có thể tạo một generation mới có nội dung bù trừ hoặc trỏ lại tới một manifest trước đó nếu nghiệp vụ cho phép. Việc rollback cũng là một transaction mới và phải có commit sequence riêng.

Đối với nghiệp vụ có side effect ngoài filesystem, chẳng hạn gửi thông báo hoặc gọi dịch vụ thanh toán, manifest commit không tự rollback side effect đó. Cần outbox, idempotency key hoặc saga/compensation theo thiết kế nghiệp vụ.

## 18. Garbage collection cho blob và generation

Với content-addressed blobs, nhiều generation có thể tham chiếu cùng một blob. Không thể xóa blob chỉ vì generation cũ đã hết retention.

Mark-and-sweep:

1. Xác định root set: CURRENT, pointer backup, generation được pin bởi reader và transaction đang hoạt động.
2. Đọc manifest của mọi root generation.
3. Đánh dấu tất cả blob được tham chiếu.
4. Lặp lại nếu manifest có tham chiếu tới manifest hoặc segment khác.
5. Chỉ xóa blob không được đánh dấu và đã qua grace period.
6. Ghi log số blob đã giữ, xóa và lỗi cleanup.

Nếu reader có thể giữ generation cũ trong thời gian dài, cần pin hoặc grace period đủ lớn. Reference count chỉ trong heap không đủ khi có nhiều process.

GC phải phối hợp với publisher để không xóa blob mới vừa được ghi nhưng chưa kịp đưa vào manifest. Có thể:

- Giữ blob staging trong vùng riêng và chỉ chuyển sang blob store sau khi xác minh.
- Dùng lock hoặc epoch để ngăn GC quét một transaction đang prepare.
- Chỉ xóa blob không được manifest nào tham chiếu trong nhiều chu kỳ GC liên tiếp.
- Dùng generation watermark để xác định dữ liệu đủ cũ.

Không xóa blob ngay trong đường commit. Commit nên tập trung vào publish; cleanup chạy sau và có thể retry.

## 19. Bảo vệ manifest và path

Manifest là dữ liệu đầu vào có thể hỏng hoặc bị sửa. Reader phải kiểm tra:

- Schema version được hỗ trợ.
- Generation ID và transaction ID đúng định dạng.
- Logical path không thoát khỏi root.
- Blob ID có đúng định dạng digest.
- Kích thước và số entry nằm trong giới hạn.
- Checksum của manifest và blob khớp.
- Không có duplicate logical path.
- Mọi tham chiếu bắt buộc đều tồn tại.
- Các quan hệ giữa nhiều tệp thỏa invariant.

Ví dụ kiểm tra đường dẫn:

~~~java
Path root = dataRoot.toAbsolutePath().normalize();
Path resolved = root.resolve(relativePath).normalize();

if (!resolved.startsWith(root)) {
    throw new IOException("Logical path thoát khỏi data root");
}
~~~

Kiểm tra normalize và startsWith không tự xử lý mọi rủi ro symbolic link hoặc TOCTOU. Với dữ liệu nhạy cảm, hạn chế quyền sửa thư mục, không đi theo symbolic link ngoài chính sách và phối hợp lock/snapshot.

## 20. Kiểm thử transaction nhiều tệp

Một bộ test nên bao phủ:

- Transaction ghi một tệp và nhiều tệp.
- Transaction thêm, thay thế và xóa cùng lúc.
- Process dừng sau khi ghi một blob.
- Process dừng sau khi ghi đủ blob nhưng trước manifest.
- Process dừng sau manifest force nhưng trước CURRENT.
- CURRENT move trả về lỗi hoặc kết quả không rõ ràng.
- Hai transaction cùng base generation và cùng write set.
- Hai transaction có read/write set giao nhau.
- Hai transaction độc lập có thể rebase.
- Manifest trùng logical path hoặc tham chiếu blob thiếu.
- Checksum sai hoặc kích thước không khớp.
- Reader đọc nhiều tệp trong khi transaction mới commit.
- GC chạy trong lúc reader giữ generation cũ.
- Recovery chạy nhiều lần sau khi bị dừng giữa chừng.
- Backup/restore khôi phục đúng manifest và toàn bộ blob cần thiết.

Invariant quan trọng: một reader chỉ được thấy toàn bộ generation cũ hoặc toàn bộ generation mới. Không được thấy một tập con write set của transaction đã commit.

## 21. Quan sát và vận hành

Ghi metric theo transaction:

| Metric | Ý nghĩa |
|---|---|
| transaction_prepare_duration | Thời gian tạo blob và manifest |
| transaction_commit_duration | Thời gian chờ khóa và publish pointer |
| transaction_conflicts | Số transaction bị từ chối do base/read/write conflict |
| transaction_retries | Số lần rebase hoặc retry |
| transaction_blob_bytes | Số byte blob mới |
| transaction_manifest_entries | Số entry trong manifest |
| transaction_recovery_count | Số transaction được reconciliation sau restart |
| transaction_orphan_blobs | Số blob chưa được tham chiếu |
| gc_blobs_deleted | Số blob được thu hồi |
| active_generation | Generation đang được công bố |

Log cần có transactionId, baseGeneration, candidateGeneration, commitSequence, trạng thái và nguyên nhân conflict. Không ghi nội dung nhạy cảm của tệp vào log.

## 22. Những sai lầm thường gặp

- **Thay từng tệp đang hoạt động:** process crash có thể để lại một phần write set. Công bố manifest duy nhất.
- **Công bố manifest trước khi blob hoàn tất:** reader có thể trỏ tới nội dung thiếu. Ghi, force và xác minh blob trước.
- **Reader đọc CURRENT nhiều lần:** có thể trộn các generation. Đọc pointer một lần và giữ SnapshotHandle.
- **Chọn generation lớn nhất trong thư mục:** candidate chưa commit có thể có sequence cao nhất. Dựa vào pointer hợp lệ.
- **Không kiểm tra base generation:** transaction cũ có thể ghi đè thay đổi mới. Revalidate dưới commit lock.
- **Chỉ kiểm tra write set:** transaction có thể dựa trên dữ liệu đã đọc nhưng không ghi. Xem xét read set và invariant.
- **Sửa blob bất biến:** có thể làm hỏng mọi generation đang tham chiếu. Ghi blob mới.
- **GC chỉ dựa vào generation hiện hành:** blob dùng chung bởi generation cũ hoặc reader đang hoạt động có thể bị xóa. Mark từ mọi root còn sống.
- **Cleanup trong đường commit:** kéo dài khóa và tăng nguy cơ lỗi. Commit trước, GC sau.
- **Coi atomic move là transaction filesystem hoàn chỉnh:** atomic pointer publication không tự đảm bảo durability qua mọi power loss.
- **Tự động retry sau IOException:** pointer có thể đã được công bố. Reconcile trạng thái thực trước.

## 23. Quy trình triển khai đề xuất

Một transaction nhiều tệp theo manifest có thể thực hiện:

1. Đọc CURRENT và nạp base manifest.
2. Tạo transactionId, ghi nhận base generation, read set, write set và delete set.
3. Serialize nội dung mới và tạo blob bất biến.
4. Force và xác minh mọi blob mới.
5. Tạo candidate manifest bằng cách áp dụng write/delete set lên base.
6. Kiểm tra uniqueness, reference integrity và invariant xuyên tệp.
7. Ghi manifest generation mới, force và xác minh.
8. Lấy local lock và FileLock trên commit lock file ổn định.
9. Đọc lại CURRENT; kiểm tra base generation, read set và write set.
10. Nếu có conflict, abort hoặc rebase rồi kiểm tra lại.
11. Cấp commit sequence và ghi pointer tạm.
12. Force pointer tạm và công bố CURRENT bằng atomic move đã được kiểm thử.
13. Reconcile nếu kết quả move không rõ ràng.
14. Chỉ ghi COMMITTED khi CURRENT trỏ tới manifest đúng transaction.
15. Nhả khóa; GC blob thừa sau theo retention và pin policy.

Nếu cần cập nhật nhiều tệp như một đơn vị, manifest generation tạo ra một điểm công bố logic duy nhất. Độ tin cậy của mô hình phụ thuộc vào việc mọi reader tuân thủ manifest, blob bất biến, writer phối hợp commit và recovery có thể xác định pointer đã commit hay chưa.

## Kết luận

Dùng generation và manifest giúp công bố nhiều thay đổi tệp như một transaction logic. Writer ghi blob bất biến, tạo manifest mô tả toàn bộ namespace mới, kiểm tra write set/read set và các invariant xuyên tệp, rồi thay một pointer duy nhất để commit. Reader đọc pointer một lần và sử dụng đúng generation trong toàn bộ thao tác. Stable lock cùng base-generation validation ngăn publisher ghi đè lẫn nhau; recovery đối chiếu CURRENT thay vì suy đoán từ thư mục; garbage collection đánh dấu blob còn được tham chiếu trước khi xóa. Cách làm này tạo ra một ranh giới commit rõ ràng cho nhiều tệp mà không cần sửa trực tiếp snapshot đang hoạt động.
