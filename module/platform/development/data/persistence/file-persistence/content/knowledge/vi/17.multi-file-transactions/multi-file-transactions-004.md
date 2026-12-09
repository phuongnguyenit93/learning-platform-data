# Thiết kế bản ghi chuẩn bị và dấu xác nhận hoàn tất

Một giao dịch lưu trữ có thể phải cập nhật nhiều tệp: segment chứa record, index trỏ tới record, manifest mô tả generation và metadata phụ trợ. Filesystem thường cung cấp atomic rename cho một thao tác đổi tên, nhưng không có một lệnh Java portable để thay thế nhiều tệp như một transaction nguyên tử. Nếu ứng dụng cập nhật lần lượt từng tệp rồi crash giữa chừng, kho dữ liệu có thể chứa một phần trạng thái cũ và một phần trạng thái mới.

Để phục hồi được tình huống đó, ứng dụng cần ghi lại ý định và quyết định commit bằng journal. **Bản ghi PREPARE** mô tả giao dịch, generation nền, các artifact mới và checksum của chúng. **Dấu COMMIT** xác nhận rằng giao dịch đã vượt qua điều kiện commit và recovery phải hoàn tất việc công bố nó. Hai bản ghi này cần được ghi theo thứ tự và đồng bộ bền vững.

Bài này thiết kế một giao thức nhiều tệp dựa trên immutable generation files và một active manifest pointer. Các tệp mới được chuẩn bị, force và kiểm tra trước; PREPARE được ghi vào journal; các artifact được cài đặt dưới tên generation riêng; COMMIT được ghi và force; cuối cùng active pointer được thay nguyên tử. Nhờ vậy reader nhìn thấy một generation hoàn chỉnh, còn recovery có thể phân biệt giao dịch chưa commit với giao dịch đã có quyết định commit.

Các ví dụ dùng record và String.formatted(), phù hợp với Java 16 trở lên. CRC32C có từ Java 9.

## 1. Vì sao cần PREPARE và COMMIT?

Giả sử một lần cập nhật cần thay đổi ba thành phần:

~~~text
store/
  segments/
    segment-000120.dat
  index/
    records.idx
  metadata/
    current.manifest
~~~

Nếu writer ghi segment mới, rồi index mới, rồi manifest mới, crash có thể xảy ra giữa bất kỳ hai bước nào. Khi đó:

- Segment mới có thể đã tồn tại nhưng index vẫn trỏ tới offset cũ.
- Index mới có thể trỏ tới segment chưa được ghi bền vững.
- Manifest có thể mô tả generation mới trong khi một số artifact vẫn thuộc generation cũ.
- Reader có thể kết hợp các tệp từ nhiều generation.

Journal lưu dấu vết đủ để quyết định giao dịch phải được bỏ đi hay hoàn tất. PREPARE và COMMIT có vai trò khác nhau:

| Bản ghi | Ý nghĩa | Hành vi recovery |
|---|---|---|
| PREPARE | Giao dịch đã chuẩn bị đầy đủ artifact và khai báo ý định cập nhật | Chưa được coi là commit; có thể hủy nếu chưa có COMMIT |
| COMMIT | Quyết định commit đã được ghi bền vững | Phải hoàn tất công bố giao dịch nếu active pointer chưa trỏ tới nó |
| ABORT (tùy chọn) | Giao dịch đã bị hủy có chủ đích | Dọn artifact chưa được tham chiếu theo retention |

Không suy ra commit chỉ từ việc tệp mới đã xuất hiện. Tệp có thể đã được cài đặt nhưng COMMIT chưa được ghi; khi đó giao dịch vẫn chưa có quyết định commit.

## 2. Chọn điểm commit cho nhiều tệp

Một thiết kế dễ phục hồi là ghi mỗi generation vào các tên bất biến rồi dùng một active pointer làm điểm công bố:

~~~text
store/
  generations/
    generation-000041/
      manifest.json
      segments/
      index/
    generation-000042/
      manifest.json
      segments/
      index/
  CURRENT
  journal/
    transactions.log
  transaction.lock
~~~

Reader đọc CURRENT một lần, lấy generation và manifest tương ứng, sau đó chỉ mở các file trong generation đó. Writer không sửa file của generation đang active. Nó tạo generation mới, xác minh mọi artifact, rồi thay CURRENT bằng một lần atomic move.

Điểm công bố là việc thay CURRENT. Nhiều file dữ liệu có thể đã được cài đặt dưới tên mới nhưng vẫn chưa được reader nhìn thấy vì CURRENT còn trỏ tới generation cũ.

Lợi ích:

- Reader chỉ thấy generation cũ hoặc generation mới.
- Không cần thay nhiều file đang active theo kiểu lần lượt.
- Recovery có thể tiếp tục publish generation đã COMMIT.
- Generation cũ vẫn tồn tại cho reader đang mở hoặc đang giữ snapshot.
- Cleanup có thể thực hiện sau theo lease và retention.

Thiết kế này yêu cầu reader tuân thủ giao thức: đọc CURRENT một lần cho mỗi snapshot và không tự tìm file mới nhất bằng cách scan thư mục.

## 3. Vòng đời của một giao dịch

State machine của giao dịch:

~~~mermaid
stateDiagram-v2
    [*] --> STAGING
    STAGING --> PREPARED: artifacts written, forced, verified
    PREPARED --> INSTALLED: immutable generation files installed
    INSTALLED --> COMMITTED: COMMIT record forced
    COMMITTED --> PUBLISHED: CURRENT pointer replaced
    PUBLISHED --> CLEANED: retention permits cleanup
    PREPARED --> ABORTED: abort before commit decision
    INSTALLED --> ABORTED: abort before commit decision
    ABORTED --> CLEANED
~~~

Ý nghĩa:

- **STAGING:** đang tạo artifact tạm; chưa có giao dịch được ghi vào journal.
- **PREPARED:** mọi artifact mới đã được ghi, force và xác minh; PREPARE đã bền vững.
- **INSTALLED:** artifact đã được chuyển sang tên generation bất biến.
- **COMMITTED:** COMMIT marker đã được force vào journal.
- **PUBLISHED:** CURRENT đã trỏ tới generation mới và directory metadata được đồng bộ theo yêu cầu nền tảng.
- **CLEANED:** artifact tạm và generation cũ đã được dọn khi không còn reader/backup tham chiếu.
- **ABORTED:** giao dịch chưa commit và đã được hủy.

Không chuyển từ PREPARED hoặc INSTALLED sang trạng thái đã commit chỉ vì writer muốn kết thúc nhanh. Commit phải có một record rõ ràng trong journal.

## 4. Thứ tự ghi an toàn

Giao thức đề xuất:

1. Đọc active pointer và xác định base generation.
2. Tạo artifact mới trong staging riêng của transaction.
3. Ghi đầy đủ từng artifact, gọi force và xác minh size/checksum.
4. Đồng bộ directory entry của staging nếu recovery sau mất điện cần tìm được tên artifact.
5. Lấy transaction lock, đọc lại CURRENT và xác nhận base generation vẫn khớp; nếu đã đổi, dừng và rebase candidate.
6. Ghi PREPARE vào journal, rồi force journal.
7. Chuyển artifact sang tên generation bất biến; force/đồng bộ directory theo yêu cầu nền tảng.
8. Kiểm tra lại manifest và mọi artifact dưới tên cuối.
9. Ghi COMMIT marker tham chiếu transaction ID, PREPARE sequence và manifest digest; force journal.
10. Ghi CURRENT tạm, force, atomic move sang CURRENT.
11. Đồng bộ thư mục chứa CURRENT theo cơ chế nền tảng nếu cần durability sau mất điện.
12. Đọc lại CURRENT và xác minh; sau đó mới báo caller thành công.
13. Dọn staging và generation cũ theo retention/reader lease.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant S as Staging
    participant J as Journal
    participant G as Generation store
    participant C as CURRENT
    participant L as Transaction lock
    participant R as Reader
    W->>S: Ghi các artifact mới
    W->>S: force + checksum + validate
    W->>L: Lấy lock và recheck base generation
    W->>J: Append PREPARE
    W->>J: force journal
    W->>G: Install immutable generation
    W->>G: Verify installed files
    W->>J: Append COMMIT
    W->>J: force journal
    R->>C: Đọc pointer hiện tại (generation cũ)
    W->>C: Atomic replace CURRENT
    W->>C: Đồng bộ directory metadata
    W->>L: Nhả transaction lock
    R->>C: Lần đọc mới nhận generation mới
~~~

PREPARE được force sau khi artifact staging đã được force và tên file staging cần thiết đã được làm bền vững. COMMIT chỉ được force sau khi tất cả file generation cuối đã được cài đặt và xác minh. CURRENT chỉ được thay sau COMMIT.

Nếu một lần cài đặt đổi tên file giữa hai thư mục, rename làm thay đổi entry ở cả thư mục nguồn và thư mục đích. Với yêu cầu power-loss durability, adapter cần đồng bộ mọi parent directory bị thay đổi, không chỉ thư mục generation gốc.

Nếu hệ thống không cần bảo đảm qua mất điện mà chỉ cần phục hồi sau process crash, một số bước directory sync có thể không nằm trong mục tiêu. Phải ghi rõ mức durability thực tế; không đánh đồng process crash với power loss.

## 5. Nội dung của PREPARE record

PREPARE phải chứa đủ thông tin để recovery biết giao dịch định làm gì mà không cần suy đoán:

- Transaction ID duy nhất.
- Journal sequence.
- Base generation.
- New generation.
- Manifest path/ID và SHA-256.
- Danh sách artifact: staging path, final generation path, size và checksum.
- Loại thao tác hoặc transaction type.
- Schema/format version.
- Số lượng record hoặc thống kê cần đối chiếu.
- Thông tin idempotency/source sequence nếu giao dịch đến từ batch bên ngoài.

Ví dụ payload logic:

~~~json
{
  "transactionId": "tx-9f2a...",
  "baseGeneration": 41,
  "newGeneration": 42,
  "manifest": {
    "finalPath": "generations/generation-000042/manifest.json",
    "sha256": "..."
  },
  "artifacts": [
    {
      "stagingPath": "staging/tx-9f2a/segment-000120.dat",
      "finalPath": "generations/generation-000042/segments/segment-000120.dat",
      "size": 1048576,
      "sha256": "..."
    },
    {
      "stagingPath": "staging/tx-9f2a/records.idx",
      "finalPath": "generations/generation-000042/index/records.idx",
      "size": 81920,
      "sha256": "..."
    }
  ]
}
~~~

Các path trong journal phải là path tương đối có grammar giới hạn. Recovery phải xác minh chúng nằm trong root được cấu hình trước khi mở hoặc xóa. Không tin path tùy ý trong một journal hỏng.

PREPARE không nhất thiết chứa toàn bộ payload dữ liệu nếu artifact staging đã được force và giữ nguyên cho recovery. Nếu artifact có thể bị xóa trước khi recovery, PREPARE phải chứa đủ redo data hoặc chỉ tới một nguồn bền vững khác.

## 6. Nội dung của COMMIT marker

COMMIT nên nhỏ và tham chiếu chính xác PREPARE đã được chấp nhận:

~~~json
{
  "transactionId": "tx-9f2a...",
  "prepareSequence": 8812,
  "newGeneration": 42,
  "manifestSha256": "...",
  "decision": "COMMIT"
}
~~~

Recovery chỉ chấp nhận COMMIT nếu:

- Transaction ID khớp một PREPARE hợp lệ.
- Prepare sequence khớp record đã parse.
- New generation và manifest digest khớp.
- COMMIT record có framing và checksum hợp lệ.
- Transaction không có ABORT hợp lệ trước đó theo protocol.

Không chấp nhận một COMMIT record mồ côi hoặc tham chiếu PREPARE khác. Điều đó có thể là journal corruption, duplicate sequence hoặc bug writer.

COMMIT marker phải được force trước khi writer báo commit thành công. Sau khi COMMIT đã bền vững, recovery có trách nhiệm hoàn tất publish kể cả khi writer chết trước khi cập nhật CURRENT.

Phân biệt hai thời điểm: COMMIT là quyết định bền vững rằng giao dịch phải được hoàn tất; thay CURRENT là thời điểm generation mới được công bố cho reader. Trong khoảng giữa hai bước, reader vẫn có thể đọc generation cũ. Writer chỉ trả thành công sau khi pointer đã được publish và bước durability cần thiết đã hoàn tất; nếu process chết trong khoảng này, recovery sẽ redo việc publish.

## 7. Framing của journal record

Journal là tệp append-only. Mỗi record cần framing để recovery có thể scan tuần tự và dừng đúng tại tail không hoàn chỉnh:

| Trường | Kích thước ví dụ | Mục đích |
|---|---:|---|
| Magic | 4 byte | Nhận diện journal |
| Format version | 2 byte | Phiên bản framing |
| Record type | 1 byte | PREPARE, COMMIT hoặc ABORT |
| Flags | 1 byte | Dành cho mở rộng |
| Sequence | 8 byte | Thứ tự record tăng đơn điệu |
| Transaction ID | 16 byte | Định danh giao dịch |
| Payload length | 4 byte | Số byte payload |
| Payload | Biến đổi | Nội dung PREPARE/COMMIT |
| CRC32C | 4 byte | Phát hiện hỏng record |

Header cố định ví dụ có 36 byte. Record length bằng 36 + payload length + 4 byte checksum. Format phải quy định byte order, giới hạn payload và cách xử lý record type không biết.

CRC32C giúp phát hiện lỗi ngẫu nhiên. Nếu journal có thể bị sửa bởi tác nhân không tin cậy, cần bảo vệ quyền truy cập và cân nhắc MAC/chữ ký; checksum không chống giả mạo.

## 8. Append journal và force

Các writer phải tuần tự hóa việc cấp sequence và append journal. Ví dụ dưới đây giả định caller đã giữ transaction lock độc quyền, record đã được encode và checksum:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long appendDurableRecord(Path journal, byte[] encodedRecord)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        long start = channel.size();
        ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
        long position = start;

        while (buffer.hasRemaining()) {
            int count = channel.write(buffer, position);
            if (count == 0) {
                throw new IOException("Journal write made no progress");
            }
            position = Math.addExact(position, count);
        }
        channel.force(true);
        return start;
    } catch (ArithmeticException overflow) {
        throw new IOException("Journal offset overflow", overflow);
    }
}
~~~

Hàm này không tự cấp sequence, encode record hay lấy khóa. Các phần đó phải thuộc cùng transaction coordinator. Không mở nhiều channel và append đồng thời mà không có khóa; hai writer có thể cùng đọc size hoặc cấp sequence trùng.

Sau khi force trả về, Java đã yêu cầu đồng bộ nội dung và metadata của journal file. Bảo đảm cuối cùng còn phụ thuộc filesystem, controller và thiết bị. Nếu journal file mới được tạo, directory entry của journal cũng có thể cần được đồng bộ theo nền tảng.

## 9. Vì sao phải force artifact trước PREPARE?

PREPARE nói với recovery rằng các artifact được liệt kê đã sẵn sàng để hoàn tất hoặc dọn dẹp. Nếu PREPARE bền vững nhưng file staging chưa bền vững, recovery có thể tìm thấy một transaction đã chuẩn bị nhưng artifact bị mất hoặc bị truncate sau mất điện.

Thứ tự cần giữ:

1. Ghi artifact staging.
2. Force từng artifact.
3. Kiểm tra size/checksum.
4. Làm bền vững directory entry của các tên staging nếu mục tiêu là power-loss durability.
5. Ghi PREPARE và force journal.

Nếu crash trước PREPARE, staging file là orphan và có thể dọn sau khi xác minh không có journal record tham chiếu. Nếu crash sau PREPARE, recovery có thể dựa vào danh sách artifact đã khai báo.

## 10. Vì sao COMMIT phải đến sau khi cài đặt artifact?

COMMIT là quyết định không thể đảo ngược theo giao thức redo. Khi recovery thấy COMMIT, nó phải có đủ artifact để hoàn tất generation mới.

Do đó:

- Tất cả artifact phải được cài đặt dưới tên generation bất biến.
- Mỗi artifact cuối phải được xác minh lại bằng size/checksum.
- Manifest phải mô tả đúng các artifact cuối.
- Các directory entry cần thiết phải được làm bền vững theo yêu cầu triển khai.
- Chỉ sau đó mới append COMMIT và force journal.

Nếu COMMIT được ghi trước khi artifact cuối sẵn sàng, recovery có thể buộc phải publish một generation thiếu file. Đó là lỗi thứ tự commit.

## 11. Active pointer là điểm công bố duy nhất

CURRENT nên chứa snapshot ID, generation và manifest digest. Ví dụ:

~~~text
snapshot=generation-000042
generation=42
manifestSha256=...
~~~

Reader:

1. Mở CURRENT và đọc hết nội dung.
2. Parse generation và manifest digest.
3. Mở manifest của generation đó.
4. Xác minh digest và file references.
5. Mở các segment/index trong cùng generation.

Reader không được đọc CURRENT lại giữa lúc mở các artifact của cùng một snapshot, nếu không nó có thể lấy manifest generation 42 rồi mở segment generation 43. Lưu pointer đã parse trong một snapshot handle và dùng nó xuyên suốt request.

CURRENT phải được ghi vào file tạm cùng thư mục, force, rồi atomic move. Directory sync sau move phụ thuộc adapter của hệ điều hành và filesystem. Không coi nhiều thao tác rename riêng lẻ là một transaction.

## 12. Ví dụ ghi active pointer

Đoạn code sau minh họa ghi pointer sau khi COMMIT đã bền vững. Caller phải giữ process lock và JVM lock từ lúc recheck base generation cho đến sau directory sync:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

static void publishCurrent(
        Path storeRoot,
        Path pointerTemp,
        Path currentPointer,
        byte[] pointerBytes,
        DirectorySync directorySync) throws IOException {
    Path normalizedRoot = storeRoot.toAbsolutePath().normalize();
    Path pointerParent = currentPointer.toAbsolutePath().normalize().getParent();
    if (!normalizedRoot.equals(pointerParent)) {
        throw new IOException("CURRENT must be directly inside storeRoot");
    }
    if (!pointerTemp.toAbsolutePath().normalize().getParent()
            .equals(currentPointer.toAbsolutePath().normalize().getParent())) {
        throw new IOException("Pointer temp must be in the same directory");
    }

    try (FileChannel channel = FileChannel.open(
            pointerTemp,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Pointer write made no progress");
            }
        }
        channel.force(true);
    }

    Files.move(
        pointerTemp,
        currentPointer,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);

    directorySync.sync(storeRoot);
}
~~~

Đây là ví dụ về phần ghi pointer; việc serialize và validate nội dung pointer thuộc codec riêng. Không dùng đường dẫn do request bên ngoài truyền vào mà chưa xác thực. Nếu provider không hỗ trợ atomic move, dừng giao dịch và báo lỗi rõ ràng; không fallback copy/delete rồi tuyên bố atomic.

Theo hợp đồng NIO, khi yêu cầu `ATOMIC_MOVE`, các tùy chọn khác có thể bị bỏ qua; nếu target đã tồn tại, provider quyết định thay thế hay báo lỗi. Vì CURRENT thường đã tồn tại, phải xác minh hành vi atomic replacement trên provider/filesystem mục tiêu bằng integration test. Nếu provider không hỗ trợ thay thế nguyên tử target hiện hữu, dùng adapter nền tảng đã được kiểm thử hoặc một thiết kế pointer khác; không giả định `REPLACE_EXISTING` luôn được áp dụng cùng `ATOMIC_MOVE`.

Nếu directory sync thất bại sau move, pointer mới có thể đã hiển thị trong tiến trình nhưng durability sau mất điện chưa được xác nhận. Caller không nên báo thành công đầy đủ; recovery phải đọc lại pointer và journal để xác định generation.

## 13. Recovery dựa trên PREPARE và COMMIT

Khi khởi động, recovery scan journal theo sequence:

1. Đọc record header và kiểm tra magic/version/type/length.
2. Đọc đủ payload và checksum.
3. Dừng tại tail không hoàn chỉnh; không parse phần byte dang dở thành record.
4. Ghép PREPARE, COMMIT và ABORT theo transaction ID.
5. Kiểm tra sequence, checksum, digest và trạng thái hợp lệ.
6. Đối chiếu từng transaction với CURRENT.
7. Redo transaction đã COMMIT nhưng chưa publish.
8. Bỏ artifact của transaction chưa COMMIT theo chính sách.
9. Chỉ mở reader/writer bình thường sau khi recovery hoàn tất.

Recovery phải chạy dưới exclusive transaction lock để không có process khác đọc hoặc publish trong lúc trạng thái đang được sửa chữa.

## 14. Bảng quyết định recovery

| Journal | Artifact generation | CURRENT | Hành động |
|---|---|---|---|
| Không có PREPARE | Chỉ có staging file | Cũ | Xem staging là orphan sau khi xác minh không có transaction khác tham chiếu |
| PREPARE, không COMMIT | Staging hoặc generation file mới một phần | Cũ | Hủy transaction; dọn artifact chưa được tham chiếu |
| PREPARE, không COMMIT | Generation file mới đã cài đủ | Cũ | Vẫn chưa commit; không publish, dọn theo policy |
| PREPARE và COMMIT hợp lệ | Generation file đầy đủ | Cũ | Redo publish CURRENT tới generation mới |
| PREPARE và COMMIT hợp lệ | Generation file đầy đủ | Mới | Giao dịch đã publish; xác minh pointer và tiếp tục cleanup |
| COMMIT nhưng thiếu PREPARE | Bất kỳ | Bất kỳ | Journal corruption; dừng và yêu cầu điều tra |
| CURRENT mới nhưng không có COMMIT | Bất kỳ | Mới | Vi phạm protocol hoặc corruption; không tự động chấp nhận |
| PREPARE trùng transaction ID nhưng payload khác | Bất kỳ | Bất kỳ | Corruption hoặc ID collision; dừng recovery |

Một PREPARE không có COMMIT không được tự động nâng thành commit chỉ vì artifact mới còn tồn tại. Nếu muốn tiếp tục một transaction chưa commit, cần một quyết định mới có audit hoặc một protocol coordinator khác ghi commit decision.

## 15. Redo phải idempotent

Recovery có thể chạy nhiều lần nếu máy tiếp tục crash. Vì vậy, redo cần idempotent:

- Tên generation là deterministic và gắn với transaction/generation duy nhất.
- Nếu artifact đích đã tồn tại, xác minh size/checksum thay vì ghi đè mù quáng.
- Nếu CURRENT đã trỏ đúng generation và digest, không publish lại không cần thiết.
- Nếu CURRENT trỏ generation cũ đúng base, thực hiện publish.
- Nếu CURRENT trỏ một generation khác, không ghi đè; cần reconcile hoặc báo conflict.
- Commit marker trùng cùng transaction và cùng digest có thể được nhận diện là duplicate hợp lệ; nội dung khác là lỗi.

Không dùng timestamp để quyết định artifact nào mới hơn. Dùng generation và sequence được ghi bền vững.

## 16. ABORT và dọn giao dịch chưa commit

ABORT record có thể giúp audit biết transaction bị hủy có chủ đích:

- Transaction ID.
- PREPARE sequence.
- Lý do hủy hoặc mã lỗi.
- Sequence của ABORT.

ABORT không bắt buộc nếu protocol quy định PREPARE không có COMMIT sau recovery được xem là chưa commit. Nếu dùng ABORT, nó cũng phải được append và force trước khi xóa artifact được PREPARE tham chiếu.

Cleanup không được xóa:

- Artifact của transaction có COMMIT chưa publish.
- Artifact thuộc CURRENT.
- Snapshot còn reader lease.
- Snapshot còn nằm trong backup retention.
- Artifact được transaction khác tham chiếu.

Trước khi xóa, đối chiếu journal, manifest, active pointer và retention state. Không dựa vào tuổi tệp hoặc prefix tên tệp một mình.

## 17. Giao dịch trực tiếp thay thế nhiều file đang dùng

Một số hệ thống buộc phải giữ tên file cố định và không thể chuyển reader sang manifest generation. Khi đó có thể dùng undo/redo log và khóa reader/writer:

1. Ghi before-image hoặc backup cho từng file cần thay.
2. Force backup và directory entry.
3. Ghi PREPARE liệt kê target, before-image, after-image và checksum; force journal.
4. Giữ exclusive lock trong lúc thay lần lượt các target.
5. Force từng target và directory liên quan.
6. Ghi COMMIT và force journal.
7. Nhả khóa.

Nếu crash trước COMMIT, recovery dùng before-image để khôi phục tất cả file cũ. Nếu crash sau COMMIT, recovery dùng after-image để redo các file chưa hoàn tất. Reader phải lấy shared lock để không quan sát trạng thái giữa các lần thay.

Reader phải lấy shared lock trước khi mở bất kỳ target file nào và giữ khóa tới khi đọc xong snapshot cần thiết. Nếu reader đã mở handle trước khi lấy khóa, hoặc một công cụ bên ngoài bỏ qua lock, nó vẫn có thể quan sát trạng thái không nhất quán.

Thiết kế này phức tạp hơn vì cần lưu đủ before/after image, quản lý file handle và đảm bảo mọi reader tuân thủ lock. Reader hoặc công cụ bên ngoài bỏ qua lock vẫn có thể thấy trạng thái một phần. Với dữ liệu có thể tổ chức thành generation bất biến, active pointer thường dễ kiểm chứng và phục hồi hơn.

## 18. Tránh deadlock và xử lý nhiều transaction

Nếu một transaction cập nhật nhiều shard hoặc nhiều lock file, phải định nghĩa thứ tự lấy khóa toàn cục. Ví dụ mọi transaction lấy lock theo thứ tự tăng dần của shard ID. Nếu process A lấy shard 2 rồi chờ shard 5, trong khi process B lấy shard 5 rồi chờ shard 2, cả hai có thể deadlock.

Các nguyên tắc:

- Chuẩn hóa thứ tự lock key.
- Không gọi callback tùy ý khi đang giữ transaction lock.
- Chuẩn bị và validate staging trước khi lấy lock nếu có thể.
- Recheck base generation dưới lock trước khi ghi PREPARE.
- Giữ lock tới sau COMMIT và active pointer publish.
- Dùng timeout hoặc interruptible acquisition theo SLA.
- Không để nhiều writer append journal mà không tuần tự hóa sequence.

Một coordinator có thể kết hợp khóa trong JVM với `FileLock` trên lock file ổn định:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface TransactionAction {
    void run() throws IOException;
}

final class TransactionGate {
    private final Path lockPath;
    private final ReentrantLock jvmGate = new ReentrantLock();

    TransactionGate(Path lockPath) {
        this.lockPath = lockPath;
    }

    void execute(TransactionAction action) throws IOException {
        jvmGate.lock();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock processLock = channel.lock()) {
            if (!processLock.isValid() || processLock.isShared()) {
                throw new IOException("Exclusive transaction lock unavailable");
            }
            action.run();
        } finally {
            jvmGate.unlock();
        }
    }
}
~~~

Mọi thread trong JVM phải dùng chung coordinator cho cùng lock key; nếu tạo nhiều instance độc lập, chúng có thể gặp `OverlappingFileLockException`. Mọi process cũng phải mở đúng lock file ổn định và giữ khóa từ lúc recheck base generation tới khi COMMIT và publish hoàn tất. Không xóa hoặc thay thế lock file trong lúc kho đang hoạt động.

Nếu transaction lớn làm lock giữ quá lâu, chia thành các generation hoặc batch nhỏ có commit point riêng thay vì cố gắng giảm lock bằng cách bỏ qua kiểm tra base generation.

## 19. Idempotency khi caller retry

Caller có thể timeout sau khi COMMIT đã force nhưng trước khi nhận phản hồi. Caller retry cùng yêu cầu có thể tạo duplicate nếu storage không nhận diện transaction cũ.

Dùng transaction ID ổn định từ caller hoặc idempotency key:

- Cùng transaction ID và cùng request digest: trả kết quả đã commit trước đó.
- Cùng transaction ID nhưng request digest khác: từ chối vì conflict.
- Transaction chưa có PREPARE: có thể bắt đầu mới.
- Transaction có PREPARE nhưng chưa COMMIT: recovery hoặc policy abort trước khi retry.
- Transaction có COMMIT: không áp dụng lại nghiệp vụ; chỉ hoàn tất publish nếu cần.

Idempotency key cần được giữ trong journal hoặc metadata lâu hơn khoảng retry tối đa. Không xóa dấu vết ngay khi CURRENT đổi.

## 20. Kiểm thử crash ở từng ranh giới

Kiểm thử phải tiêm lỗi sau mỗi bước có ý nghĩa:

| Điểm dừng | Điều cần xác minh |
|---|---|
| Giữa lúc ghi artifact | Không có PREPARE hợp lệ; staging có thể được dọn |
| Sau force artifact, trước PREPARE | Artifact mồ côi không được publish |
| Sau PREPARE force | Recovery nhận diện transaction chưa commit |
| Giữa install generation files | CURRENT vẫn cũ; recovery không publish nếu thiếu COMMIT |
| Sau install đủ file, trước COMMIT | CURRENT vẫn cũ; candidate chưa commit |
| Sau COMMIT force, trước CURRENT move | Recovery redo publish generation mới |
| Sau CURRENT move, trước directory sync | Recovery xác minh pointer và reconcile durability |
| Sau directory sync, trước response | Retry cùng transaction ID không tạo duplicate |
| Trong cleanup | Không xóa active generation hoặc artifact còn được tham chiếu |
| Journal tail bị truncate | Scanner dừng ở record cuối hợp lệ và xử lý tail theo protocol |

Unit test kiểm tra codec, CRC và state machine. Integration test phải chạy nhiều process nếu có interprocess lock. Power-loss test trên môi trường đại diện mới cung cấp bằng chứng cho hành vi khi mất điện; kill JVM chỉ kiểm tra process crash.

## 21. Kiểm tra journal khi khởi động

Journal scanner cần giới hạn tài nguyên:

- Giới hạn payload length tối đa trước khi cấp phát.
- Dùng checked arithmetic cho record end offset.
- Kiểm tra sequence tăng đúng quy tắc.
- Xác minh CRC32C và record type.
- Từ chối transaction ID rỗng hoặc sai độ dài.
- Dừng tại tail không đầy đủ và ghi nhận vị trí byte cuối hợp lệ.
- Không tự bỏ qua corruption ở giữa journal rồi tiếp tục áp dụng record phía sau.

Nếu record giữa journal sai checksum, có thể đã mất thông tin commit. Cần dừng startup hoặc chuyển sang quy trình recovery có backup; không tự cắt bỏ tùy tiện phần journal sau lỗi.

## 22. Checkpoint và rút gọn journal

Journal append-only sẽ tăng dần. Có thể checkpoint khi generation mới đã publish và mọi giao dịch trước một sequence đã được phản ánh vào snapshot bền vững:

1. Tạo snapshot/checkpoint generation.
2. Force và validate tất cả artifact.
3. Publish checkpoint manifest.
4. Ghi checkpoint marker vào journal và force.
5. Chỉ sau đó mới archive hoặc truncate phần journal cũ theo protocol.

Không truncate journal chỉ vì CURRENT đã đổi. Cần bảo đảm recovery không còn cần các PREPARE/COMMIT cũ để xác định transaction, idempotency hoặc redo.

Nếu giữ journal segment theo rotation, manifest journal phải cho biết sequence đầu/cuối và segment nào còn cần. Xóa journal segment cũ cũng là một thay đổi directory metadata cần được tính vào durability/backup policy.

## 23. Quan sát vận hành

Theo dõi:

- Số transaction đang STAGING, PREPARED, INSTALLED, COMMITTED và PUBLISHED.
- Thời gian từ PREPARE tới COMMIT và từ COMMIT tới publish.
- Số PREPARE không có COMMIT.
- Số COMMIT cần redo khi startup.
- Journal size, tail truncation và checksum errors.
- Số artifact staging mồ côi.
- Số lần base-generation conflict.
- Số lần caller retry cùng idempotency key.
- Số transaction bị abort và lý do.
- Thời gian recovery và checkpoint.

Log cần transaction ID, sequence, base/new generation, artifact count, manifest digest và state transition. Tránh ghi payload nhạy cảm hoặc secret vào journal diagnostic.

## 24. Checklist trước khi dùng PREPARE/COMMIT

- Transaction ID có duy nhất và hỗ trợ retry idempotent?
- PREPARE mô tả đầy đủ base/new generation và tất cả artifact?
- Artifact đã được ghi, force, kiểm tra và directory entry cần thiết đã bền vững trước PREPARE?
- PREPARE đã được force trước khi cài artifact cuối?
- Artifact cuối dùng tên generation bất biến?
- Mọi artifact cuối đã được xác minh trước COMMIT?
- COMMIT tham chiếu đúng PREPARE sequence và manifest digest?
- COMMIT đã được force trước khi publish active pointer?
- CURRENT là điểm công bố duy nhất và được thay atomic?
- Reader đọc pointer một lần và dùng cùng generation xuyên suốt snapshot?
- Publish lock bảo vệ recheck base generation và commit sequence?
- Recovery redo COMMIT chưa publish và không publish PREPARE chưa COMMIT?
- Redo/cleanup idempotent khi recovery crash lần nữa?
- Snapshot cũ được giữ cho reader, backup và rollback?
- Có crash test ở mọi ranh giới và kiểm thử đúng filesystem triển khai?

## Kết luận

PREPARE ghi lại ý định cùng danh sách artifact đã chuẩn bị; COMMIT ghi quyết định giao dịch phải được hoàn tất. Hãy force dữ liệu staging trước PREPARE, cài đặt và xác minh generation files trước COMMIT, rồi mới publish active pointer bằng một lần atomic move. Reader chỉ theo active pointer để luôn đọc một generation nhất quán. Khi crash, PREPARE không có COMMIT được xem là chưa commit; COMMIT đã bền vững phải được recovery redo cho tới khi pointer trỏ đúng generation. Dùng transaction ID, sequence, checksum và thao tác idempotent để recovery có thể chạy lại an toàn. Nếu phải thay trực tiếp nhiều tên file đang dùng, cần before/after image cùng khóa reader/writer; đó là protocol phức tạp hơn và chỉ an toàn khi mọi actor tuân thủ.
