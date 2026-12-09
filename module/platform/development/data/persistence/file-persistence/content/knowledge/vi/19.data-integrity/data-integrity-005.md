# Đối chiếu số lượng bản ghi và tổng kiểm soát

Một kho dữ liệu dạng tệp có thể vẫn mở được sau sự cố nhưng đã mất, lặp hoặc thay đổi một số bản ghi. Việc kiểm tra từng tệp có tồn tại và checksum của từng frame có hợp lệ hay không chưa đủ để xác nhận toàn bộ tập dữ liệu nhất quán. Hệ thống còn cần đối chiếu số lượng bản ghi và một tổng kiểm soát được tính trên tập dữ liệu theo quy tắc xác định.

Đối chiếu số lượng và tổng kiểm soát giúp trả lời hai câu hỏi khác nhau: **có đủ đúng số bản ghi hay không**, và **nội dung của tập bản ghi có giống trạng thái được mong đợi hay không**. Hai phép kiểm tra bổ sung cho nhau. Số lượng có thể phát hiện thiếu hoặc thừa record; digest tổng thể có thể phát hiện thay đổi nội dung, thay thế hoặc sai thứ tự mà số lượng không nhận ra.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Với kho file, cần định nghĩa đơn vị đếm, cách mã hóa canonical, nguồn số liệu kỳ vọng, cách tính checksum/digest, snapshot nhất quán và quy trình xử lý khi đối chiếu không khớp. Mục tiêu là phát hiện sai lệch bằng bằng chứng có thể tái lập, không sửa dữ liệu chỉ dựa trên một con số tổng.

Các ví dụ sử dụng API có từ Java 11 trở lên; cú pháp record cần Java 16 và HexFormat cần Java 17. Với Java 11, thay record bằng lớp bất biến và dùng helper mã hóa byte sang hex.

## 1. Vì sao cần đối chiếu cả số lượng và tổng kiểm soát?

Giả sử một snapshot có 10.000 bản ghi khách hàng. Sau một lần crash hoặc lỗi sao chép, một số record có thể bị mất hoặc bị ghi lặp.

- Nếu chỉ đếm, hai record bị thay đổi nội dung nhưng số lượng vẫn là 10.000 sẽ không bị phát hiện.
- Nếu chỉ kiểm tra từng frame, tất cả frame còn lại có thể hợp lệ nhưng một frame đã bị mất hoàn toàn.
- Nếu chỉ kiểm tra kích thước tệp, hai tập record khác nhau có thể có cùng tổng số byte.
- Nếu chỉ so sánh timestamp, đồng hồ hoặc thao tác copy có thể làm kết quả sai lệch.

Kết hợp count và digest tạo ra một kiểm soát mạnh hơn:

| Kết quả | Dấu hiệu có thể xảy ra | Cần điều tra |
|---|---|---|
| Count khớp, digest khớp | Tập dữ liệu có vẻ trùng với kỳ vọng | Kiểm tra snapshot và nguồn kỳ vọng độc lập |
| Count lệch, digest lệch | Thiếu, thừa hoặc thay đổi record | Xác định partition và sequence bị ảnh hưởng |
| Count khớp, digest lệch | Nội dung bị sửa, thay record hoặc thứ tự khác | So sánh theo partition/record ID |
| Count lệch, digest khớp | Cách tính digest có thể không bao phủ count hoặc có lỗi triển khai | Kiểm tra canonicalization và phạm vi hash |
| Không tính được digest | I/O error, parser hoặc version không hỗ trợ | Đánh dấu UNKNOWN, không coi là khớp |

Count và digest chỉ có ý nghĩa khi được tính trên cùng một phạm vi dữ liệu, cùng generation và cùng quy tắc chuẩn hóa.

## 2. Xác định chính xác thứ cần đếm

Trước khi viết code, phải định nghĩa “một bản ghi” là gì. Trong một kho file, có thể tồn tại nhiều đơn vị:

- **Physical frame:** một frame byte trong log.
- **Logical record:** một thực thể nghiệp vụ được biểu diễn bởi một hoặc nhiều frame.
- **Active record:** record hiện còn hiệu lực sau khi áp dụng tombstone hoặc update.
- **Committed record:** record thuộc giao dịch đã commit.
- **Unique key:** số khóa thực thể duy nhất.
- **Event:** một sự kiện trong append-only log; nhiều event có thể cập nhật cùng một logical record.

Không dùng lẫn các số này. Ví dụ log có 50.000 event nhưng chỉ tạo ra 8.000 logical record hiện hành. Nếu manifest lưu logical count mà scanner đếm physical frame, kết quả sẽ lệch dù dữ liệu hoàn toàn đúng.

Một summary nên ghi rõ loại count:

~~~text
snapshotGeneration: 84
physicalFrameCount: 52000
committedEventCount: 50000
activeRecordCount: 8000
tombstoneCount: 1200
uniqueKeyCount: 8000
~~~

Các quan hệ giữa count cũng có thể là bất biến nghiệp vụ. Ví dụ, nếu mỗi logical record hoặc là active hoặc là tombstone, thì tổng active và tombstone phải bằng số logical key theo quy tắc đã chọn. Không áp dụng công thức này nếu format cho phép nhiều version hoặc nhiều tombstone cho cùng key.

### 2.1. Xác định phạm vi dữ liệu

Mỗi phép đối chiếu cần có phạm vi:

- Store hoặc tenant nào.
- Partition, shard hoặc segment nào.
- Generation/snapshot nào.
- Khoảng sequence nào.
- Loại record nào được tính.
- Có bao gồm tombstone, record bị hủy hoặc record chưa commit không.
- Có lọc theo trạng thái nghiệp vụ hay không.

Ví dụ, “count = 500” chưa đủ thông tin. “Có 500 committed event thuộc partition P3, generation 84, sequence 1001 đến 1500” là một mô tả có thể kiểm tra.

## 3. Nguồn nào cung cấp số liệu kỳ vọng?

Đối chiếu chỉ có giá trị nếu số liệu kỳ vọng được lưu hoặc tạo ra độc lập với số liệu đang kiểm tra.

Nguồn kỳ vọng có thể là:

- Manifest snapshot đã commit.
- Journal/transaction log có sequence và commit state.
- Checkpoint được tạo sau khi xác minh.
- Bản backup hoặc replica độc lập.
- Hệ thống nguồn có thẩm quyền, nếu dữ liệu được đồng bộ từ hệ thống khác.

Không nên tính expected count bằng cách quét cùng tập file rồi gán nó vào cả hai phía. Khi đó phép so sánh luôn khớp vì cùng một lỗi có mặt ở cả expected và observed.

Một manifest có thể lưu:

~~~text
snapshotGeneration: 84
partition: customers-03
recordType: CUSTOMER
expectedCount: 12500
canonicalDigestAlgorithm: SHA-256
canonicalDigest: 6f...
firstSequence: 400001
lastSequence: 412500
~~~

Manifest phải được commit và bảo vệ theo giao thức lưu trữ. Nếu manifest bị ghi dở hoặc chưa commit, nó không thể làm nguồn kỳ vọng đáng tin cậy.

## 4. Phân biệt checksum, hash và MAC

Các cơ chế kiểm tra có mục đích khác nhau:

| Cơ chế | Ví dụ | Phù hợp với | Không bảo đảm |
|---|---|---|---|
| Checksum phát hiện lỗi | CRC32C | Phát hiện byte bị lật hoặc frame bị hỏng ngẫu nhiên | Không chống sửa dữ liệu có chủ đích |
| Hash mật mã | SHA-256 | Fingerprint nội dung, so sánh artifact và snapshot | Không xác thực ai đã tạo dữ liệu |
| MAC | HMAC-SHA-256 | Phát hiện thay đổi khi khóa bí mật được bảo vệ | Không xác thực nếu khóa bị lộ |
| Chữ ký số | Ed25519, ECDSA | Xác minh dữ liệu do chủ thể giữ private key ký | Cần quản lý khóa và chính sách tin cậy |

Trong file store, có thể dùng CRC32C cho từng frame để phát hiện lỗi đọc/ghi thông thường, và SHA-256 cho digest của tập record hoặc artifact. Nếu cần phát hiện kẻ có thể sửa cả nội dung và checksum, dùng HMAC hoặc chữ ký số với khóa nằm ngoài thư mục dữ liệu.

Không gọi CRC32C là bằng chứng xác thực. Một người có thể thay payload rồi tính lại CRC32C mới.

## 5. Vì sao phải canonicalize dữ liệu trước khi hash?

Hai object Java có cùng ý nghĩa nghiệp vụ vẫn có thể được serialize thành byte khác nhau:

- Thứ tự field trong JSON thay đổi.
- Khoảng trắng hoặc cách escape chuỗi khác nhau.
- Locale làm số thập phân hoặc ngày tháng thay đổi.
- Map được duyệt theo thứ tự không xác định.
- Charset khác nhau.
- Giá trị null và field bị bỏ qua được biểu diễn khác nhau.
- Timestamp hoặc metadata không thuộc nghiệp vụ thay đổi.

Nếu hash trực tiếp chuỗi hiển thị hoặc kết quả toString(), digest có thể thay đổi dù record logic giống nhau.

**Canonical encoding** định nghĩa duy nhất cách chuyển một record thành chuỗi byte. Quy tắc phải cố định:

1. Charset, thường là UTF-8.
2. Byte order, ví dụ big-endian.
3. Thứ tự field.
4. Cách biểu diễn null, empty và giá trị mặc định.
5. Cách biểu diễn số nguyên, số thập phân, ngày giờ.
6. Cách mã hóa độ dài chuỗi/byte array.
7. Những field được đưa vào digest và những field bị loại trừ.
8. Version của canonical format.

Không hash dữ liệu đã parse rồi serialize lại bằng một thư viện có cấu hình mặc định khác nhau giữa các phiên bản.

### 5.1. Mã hóa độ dài để tránh nhập nhằng

Không nên nối chuỗi trực tiếp:

~~~text
record 1: "AB" + "C"
record 2: "A" + "BC"
~~~

Hai cách ghép đều tạo byte tương đương ABC nếu không có ranh giới field. Hãy ghi length trước mỗi trường hoặc dùng định dạng có framing rõ ràng:

~~~text
[length key][key bytes][length value][value bytes]
~~~

Nếu field có kiểu dữ liệu, thêm type tag hoặc version để tránh hai kiểu khác nhau tạo cùng biểu diễn byte.

## 6. Digest tổng thể phải có thứ tự xác định

SHA-256 của một tập byte phụ thuộc thứ tự byte. Nếu scanner duyệt file theo thứ tự không ổn định, cùng một tập record có thể tạo digest khác nhau ở mỗi lần chạy.

Cần chọn một thứ tự canonical, chẳng hạn:

- Sequence tăng dần của append-only log.
- Record ID theo thứ tự byte UTF-8.
- Composite key theo từng thành phần được định nghĩa.
- Thứ tự partition rồi tới sequence trong partition.

Không dựa vào thứ tự trả về của Files.list hoặc Files.walkFileTree. Filesystem không bảo đảm thứ tự liệt kê ổn định.

Với dữ liệu quá lớn để sort trong heap, nên thiết kế dữ liệu vật lý đã có thứ tự ổn định hoặc dùng external sort. Không tải toàn bộ kho vào bộ nhớ chỉ để tạo digest.

## 7. Tính count và SHA-256 trên canonical record

Ví dụ dưới đây minh họa accumulator cho một danh sách record đã được sắp xếp theo khóa canonical. Mỗi record được mã hóa theo thứ tự field cố định, sau đó đưa vào MessageDigest.

~~~java
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.List;

record CustomerRecord(String id, long version, String name) {}

record DataSummary(long count, String sha256) {}

static DataSummary summarize(List<CustomerRecord> records)
        throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 không khả dụng", ex);
    }

    try (DataOutputStream out = new DataOutputStream(
            new java.security.DigestOutputStream(
                OutputStream.nullOutputStream(), digest))) {

        out.writeInt(0x43555354); // Domain tag cho CUSTOMER
        out.writeInt(2);           // Canonical format version
        long count = 0;

        for (CustomerRecord record : records) {
            byte[] id = record.id().getBytes(StandardCharsets.UTF_8);
            byte[] name = record.name().getBytes(StandardCharsets.UTF_8);

            out.writeInt(id.length);
            out.write(id);
            out.writeLong(record.version());
            out.writeInt(name.length);
            out.write(name);

            count++;
        }

        out.writeLong(count);
        out.flush();
        return new DataSummary(
            count,
            HexFormat.of().formatHex(digest.digest())
        );
    }
}
~~~

Ví dụ dùng record có từ Java 16 và HexFormat có từ Java 17. Nếu dự án dùng Java 11, thay record bằng lớp bất biến và dùng helper chuyển byte sang hex; cách mã hóa canonical không đổi.

Ví dụ giả định danh sách đã được sắp xếp theo thứ tự ổn định và id/name không null. Trong triển khai thực tế, cần quy định null bằng marker riêng hoặc từ chối record thiếu field bắt buộc. Cũng cần kiểm tra duplicate ID nếu định danh phải duy nhất.

### 7.1. Vì sao dùng DataOutputStream?

DataOutputStream ghi các số nguyên theo big-endian và giúp tạo biểu diễn có độ dài rõ ràng. Nó không tự biến mọi object thành canonical; ứng dụng vẫn phải định nghĩa chính xác field, thứ tự và null semantics.

Nếu schema thay đổi, tăng canonical format version và lưu version đó trong manifest. Không âm thầm thay cách hash giữa các phiên bản ứng dụng.

## 8. CRC32C cho từng frame và SHA-256 cho toàn snapshot

Hai cấp kiểm tra có vai trò khác nhau:

- CRC32C trong frame giúp xác định record/frame cụ thể bị hỏng.
- SHA-256 tổng hợp giúp so sánh toàn bộ tập record với summary kỳ vọng.

Ví dụ CRC32C cho một payload:

~~~java
import java.util.zip.CRC32C;

static long crc32c(byte[] bytes) {
    CRC32C crc = new CRC32C();
    crc.update(bytes, 0, bytes.length);
    return crc.getValue();
}
~~~

CRC32C trả về giá trị 32-bit được biểu diễn dưới dạng long. Khi lưu vào frame, quy định rõ byte order và độ rộng trường checksum. Với checksum của frame, truyền vào helper toàn bộ phần byte được bảo vệ (header và payload theo format), loại trừ trường checksum đang lưu.

Nếu digest tổng thể không khớp, CRC32C của từng frame vẫn có thể đều đúng. Điều đó thường chỉ ra record bị thiếu/thừa, thay đổi thứ tự hoặc tập record khác với manifest. Ngược lại, nếu một frame CRC sai, digest tổng thể cũng thường lệch nhưng scanner nên báo lỗi frame cụ thể trước.

## 9. Đối chiếu expected và observed

Một summary kỳ vọng và một summary quan sát được cần cùng schema:

~~~text
Expected:
  generation = 84
  partition = customers-03
  recordType = CUSTOMER
  count = 12500
  digestAlgorithm = SHA-256
  canonicalVersion = 2
  digest = 6f...

Observed:
  generation = 84
  partition = customers-03
  recordType = CUSTOMER
  count = 12498
  digestAlgorithm = SHA-256
  canonicalVersion = 2
  digest = 91...
~~~

Khi so sánh, kiểm tra metadata trước:

1. Generation có giống nhau không?
2. Partition và record type có giống nhau không?
3. Canonical version có tương thích không?
4. Digest algorithm có giống nhau không?
5. Phạm vi sequence có giống nhau không?
6. Sau đó mới so count và digest.

Không so digest được tạo bằng hai canonical version khác nhau rồi kết luận dữ liệu bị thay đổi. Kết quả phải là INCOMPARABLE_FORMAT cho tới khi có cách chuyển đổi chuẩn.

### 9.1. Phân loại chênh lệch

| Count | Digest | Phân loại gợi ý | Điều tra |
|---|---|---|---|
| Khớp | Khớp | MATCH | Kiểm tra thêm commit metadata |
| Khác | Khác | COUNT_AND_DIGEST_MISMATCH | Thiếu/thừa record hoặc thay đổi tập |
| Khớp | Khác | CONTENT_OR_ORDER_MISMATCH | Nội dung, thứ tự hoặc canonicalization |
| Khác | Khớp | SUMMARY_SCOPE_OR_IMPLEMENTATION_ERROR | Digest có thể không bao phủ record/count |
| Không tính được | Bất kỳ | SCAN_INCOMPLETE | I/O, parser hoặc version không hỗ trợ |
| Bất đồng generation | Bất kỳ | SNAPSHOT_MISMATCH | Chụp lại cùng snapshot |

Count và digest phải được so sánh cùng snapshot. Không lấy expected count của generation 84 nhưng observed digest từ generation 85.

## 10. Đối chiếu theo partition hoặc segment

Một digest toàn kho chỉ cho biết có khác biệt; nó không nói chênh lệch nằm ở đâu. Có thể chia dữ liệu thành partition, segment hoặc bucket và lưu summary cho từng phần.

Ví dụ:

| Partition | Expected count | Observed count | Expected digest | Observed digest |
|---|---:|---:|---|---|
| P0 | 10.000 | 10.000 | a1... | a1... |
| P1 | 10.000 | 9.998 | b2... | c3... |
| P2 | 8.500 | 8.500 | d4... | d4... |

Kết quả cho thấy P1 cần điều tra. Scanner có thể tiếp tục chia P1 thành segment nhỏ hơn để tìm vùng sai lệch.

Partition key phải ổn định và có quy tắc phân phối rõ. Nếu hash key để chọn partition, cần cố định thuật toán hash, seed và số partition trong metadata. Thay số partition có thể làm cùng record chuyển bucket và khiến summary cũ không thể so trực tiếp.

## 11. Merkle tree để định vị khác biệt

Với kho lớn, có thể xây Merkle tree từ digest của các partition hoặc segment:

~~~text
                 Root hash
                /         \
           Hash A          Hash B
           /   \           /   \
         A0     A1       B0     B1
~~~

Mỗi leaf đại diện cho một segment summary. Node cha được tính từ digest của hai node con theo một encoding có domain tag và độ dài rõ ràng.

Khi root khác nhau, so sánh node con để tìm nhánh sai. Không cần tải toàn bộ record về một nơi để tìm partition khác biệt.

Quy tắc Merkle cần cố định:

- Cách tạo leaf hash.
- Domain separation giữa leaf và internal node.
- Thứ tự node trái/phải.
- Cách xử lý số leaf lẻ.
- Cách biểu diễn empty tree.
- Version thuật toán và partition layout.

Ví dụ: leaf hash = SHA-256(byte 0x00 || canonical partition summary); internal hash = SHA-256(byte 0x01 || left hash || right hash). Domain tag khác nhau giúp tránh nhầm leaf bytes với node bytes.

Merkle tree hỗ trợ định vị sai khác, nhưng không tự xác minh dữ liệu nguồn là đúng. Root hash kỳ vọng vẫn phải đến từ manifest hoặc nguồn độc lập đáng tin cậy.

## 12. Count theo loại record và trạng thái

Một tổng count duy nhất có thể che giấu lỗi phân loại. Ví dụ tổng số vẫn là 1.000 nhưng 20 record CUSTOMER bị thay bằng 20 record ORDER.

Có thể lưu summary theo chiều:

- Record type.
- Partition.
- Trạng thái active/deleted/tombstone.
- Tenant hoặc namespace.
- Generation.
- Khoảng sequence.

Ví dụ:

~~~text
generation: 84
counts:
  CUSTOMER:
    active: 12000
    tombstone: 300
  ORDER:
    active: 54000
    tombstone: 120
  PAYMENT:
    committed: 80000
    rejected: 4
~~~

Các tổng này cần định nghĩa quan hệ rõ. Ví dụ active + tombstone chỉ bằng tổng logical key nếu mỗi key có đúng một trạng thái cuối trong snapshot. Với event log, count event không bằng count trạng thái cuối.

## 13. Count và checksum tăng dần

Với append-only log, có thể cập nhật count và digest khi append record. Điều này giảm chi phí quét toàn bộ kho mỗi lần.

Tuy nhiên, summary tăng dần chỉ đáng tin nếu update summary và record commit được phối hợp. Nếu record được ghi nhưng summary chưa được cập nhật, hoặc summary được cập nhật trước khi record commit, hai bên có thể lệch sau crash.

Một số lựa chọn:

1. Summary được ghi trong cùng journal transaction với record.
2. Summary là dữ liệu dẫn xuất và có thể rebuild từ committed log.
3. Checkpoint lưu sequence cuối đã bao phủ; khi restart, replay các record sau checkpoint.
4. Mỗi segment bất biến có summary riêng; manifest commit segment và summary cùng generation.

Nếu summary là dữ liệu dẫn xuất, nguồn record committed là nguồn sự thật. Khi phát hiện mismatch, có thể rebuild summary từ log thay vì sửa record để ép count khớp.

Không cập nhật một file counter riêng bằng cách đọc số cũ rồi ghi số mới mà không khóa và không có journal. Hai writer có thể ghi đè mất increment; crash giữa hai file làm count không khớp record.

## 14. Snapshot nhất quán khi quét

Một lần đối chiếu chỉ có ý nghĩa nếu expected và observed cùng biểu diễn một trạng thái logic.

Nếu writer vẫn append trong lúc scanner đếm:

- Count có thể được lấy trước khi append.
- Digest có thể được tính sau khi append.
- Một số partition có thể thuộc generation mới, phần khác thuộc generation cũ.

Kết quả có thể báo mismatch giả.

Các cách tạo snapshot nhất quán:

- Tạm dừng writer trong lúc chốt high-water mark.
- Lấy khóa đọc/ghi theo giao thức.
- Dùng manifest trỏ tới artifact bất biến theo generation.
- Chụp sequence cuối đã commit và chỉ quét tới sequence đó.
- Dùng filesystem snapshot nếu môi trường hỗ trợ và đã kiểm thử.

Với multi-process, khóa JVM không đủ. Cần FileLock hoặc cơ chế điều phối liên tiến trình trên một sidecar ổn định. Với artifact bất biến, reader có thể đọc generation cũ trong khi writer chuẩn bị generation mới.

## 15. Tính digest trên stream thay vì nạp cả file

Không nên dùng Files.readAllBytes cho file lớn. Có thể tính digest theo block:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256File(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 không khả dụng", ex);
    }

    byte[] buffer = new byte[64 * 1024];

    try (InputStream in = Files.newInputStream(path)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return HexFormat.of().formatHex(digest.digest());
}
~~~

Ví dụ dùng HexFormat có từ Java 17. Nếu dự án dùng Java 11, có thể dùng helper chuyển từng byte sang hai ký tự hex hoặc thư viện đã được phê duyệt.

Hash toàn bộ file byte khác với hash tập record canonical. Hai cách có mục đích riêng:

- Hash file byte phát hiện mọi thay đổi vật lý trong file, kể cả padding hoặc metadata nằm trong nội dung.
- Hash record canonical so sánh nội dung logic theo schema, không phụ thuộc cách đóng gói vật lý nếu format cho phép.

Manifest cần nói rõ digest đang đại diện cho raw file bytes hay logical record stream.

## 16. Tránh các cách tổng hợp yếu

Một số cách tổng hợp đơn giản có thể tạo false match hoặc không phát hiện thay đổi:

- Cộng các ID hoặc checksum rồi lấy tổng: hoán đổi hoặc bù trừ có thể giữ nguyên tổng.
- XOR checksum của các record: hai record giống nhau có thể triệt tiêu nhau.
- Chỉ cộng kích thước file: nhiều nội dung khác nhau có cùng kích thước.
- Hash các record theo thứ tự filesystem trả về: thứ tự không ổn định.
- Hash chuỗi nối không có length prefix: ranh giới field mơ hồ.
- Hash payload nhưng bỏ ID/type/version: record có thể bị gắn nhầm danh tính mà digest vẫn khớp.
- Dùng CRC32C làm xác thực chống sửa có chủ đích: checksum có thể được tính lại.

Chọn SHA-256 hoặc thuật toán mật mã được chính sách hỗ trợ cho digest tổng hợp. Dùng CRC32C ở lớp frame nếu mục tiêu là phát hiện lỗi ngẫu nhiên và cần tốc độ.

## 17. Kiểm tra uniqueness và duplicate record

Count có thể khớp nhưng tập khóa không còn duy nhất. Ví dụ một record bị nhân đôi và một record khác bị mất; tổng số vẫn không đổi.

Nếu schema yêu cầu ID duy nhất, scanner cần kiểm tra:

- Số record vật lý.
- Số key duy nhất.
- Số duplicate key.
- Số key thiếu hoặc rỗng.
- Quy tắc xử lý version cũ và tombstone.
- Tính nhất quán giữa index và dữ liệu nguồn.

Với dữ liệu lớn, không nhất thiết giữ toàn bộ ID trong heap. Có thể dùng sort theo key, partition theo hash, external sort hoặc cấu trúc kiểm tra có giới hạn. Nếu dùng Bloom filter, kết quả “có thể đã thấy” chỉ là tín hiệu xác suất; cần bước xác minh chính xác trước khi loại record.

Không tự xóa duplicate dựa trên thứ tự đọc file. Phải có quy tắc chọn phiên bản theo sequence hoặc transaction commit và lưu lại quyết định.

## 18. Khi count khớp nhưng digest không khớp

Đây là tình huống quan trọng. Nó thường có nghĩa số lượng record giống nhau nhưng nội dung hoặc thứ tự khác.

Cách điều tra:

1. Xác minh expected và observed dùng cùng generation.
2. Xác minh cùng canonical version và digest algorithm.
3. So sánh count và digest theo partition.
4. Chia partition sai thành segment nhỏ hơn.
5. So sánh record theo stable ID và version.
6. Kiểm tra duplicate ID, missing ID và unexpected ID.
7. Kiểm tra field bị thay đổi và cách canonicalize.
8. Đối chiếu journal để xác định transaction gây thay đổi.

Không sửa toàn bộ partition chỉ vì root digest khác. Tìm vùng sai lệch nhỏ nhất và giữ bằng chứng trước khi repair.

## 19. Khi count lệch nhưng digest lại khớp

Nếu digest được tính trên toàn bộ record với length prefix và thuật toán mạnh, count khác nhưng digest khớp là dấu hiệu cần kiểm tra cách triển khai summary.

Nguyên nhân có thể:

- Count và digest dùng hai bộ lọc record khác nhau.
- Digest không bao gồm ranh giới hoặc số record.
- Digest được tính trên file cũ nhưng count trên file mới.
- Một nhánh code quên tăng count.
- Summary manifest bị ghi dở hoặc trộn generation.
- Digest được lưu/copy nhầm.

Để giảm lỗi, đưa count vào metadata được kiểm tra độc lập và có thể thêm count vào canonical summary root. Tuy nhiên, không dùng count thay thế digest.

## 20. Quy trình reconciliation an toàn

Một quy trình đối chiếu có thể thực hiện:

1. Lấy khóa hoặc chốt snapshot generation.
2. Đọc manifest kỳ vọng và xác minh manifest đã commit.
3. Xác định rõ partition, record type và sequence range.
4. Quét các artifact thuộc snapshot.
5. Parse và xác minh từng frame.
6. Bỏ qua record chưa commit theo giao thức, nhưng ghi nhận số lượng riêng.
7. Kiểm tra duplicate key và bất biến nghiệp vụ.
8. Tính observed count theo đúng định nghĩa.
9. Tính digest trên canonical record stream có thứ tự ổn định.
10. So sánh metadata, count và digest với expected summary.
11. Nếu khớp, ghi kết quả MATCH cùng scan ID/generation.
12. Nếu lệch, tạo mismatch report và giữ nguyên dữ liệu nguồn.
13. Chỉ repair khi có nguồn dữ liệu tin cậy và quy trình được phê duyệt.
14. Sau repair, quét lại và tính summary mới.
15. Ghi audit trail về kết quả trước/sau và transaction ID.

Không cập nhật expected summary để “làm cho khớp” với observed nếu chưa xác định observed là dữ liệu đúng. Làm vậy có thể hợp thức hóa corruption.

## 21. Ví dụ đối chiếu hai summary

~~~java
import java.security.MessageDigest;

record Summary(
    long generation,
    String partition,
    String recordType,
    long count,
    long firstSequence,
    long lastSequence,
    String canonicalVersion,
    String digestAlgorithm,
    byte[] digest
) {}

enum ReconciliationStatus {
    MATCH,
    COUNT_MISMATCH,
    DIGEST_MISMATCH,
    COUNT_AND_DIGEST_MISMATCH,
    SNAPSHOT_MISMATCH,
    INCOMPARABLE_FORMAT
}

static ReconciliationStatus compare(
        Summary expected, Summary observed) {

    if (expected.generation() != observed.generation()
            || !expected.partition().equals(observed.partition())
            || !expected.recordType().equals(observed.recordType())
            || expected.firstSequence() != observed.firstSequence()
            || expected.lastSequence() != observed.lastSequence()) {
        return ReconciliationStatus.SNAPSHOT_MISMATCH;
    }

    if (!expected.canonicalVersion().equals(observed.canonicalVersion())
            || !expected.digestAlgorithm().equals(observed.digestAlgorithm())) {
        return ReconciliationStatus.INCOMPARABLE_FORMAT;
    }

    boolean countMatches = expected.count() == observed.count();
    boolean digestMatches = MessageDigest.isEqual(
        expected.digest(), observed.digest()
    );

    if (!countMatches && !digestMatches) {
        return ReconciliationStatus.COUNT_AND_DIGEST_MISMATCH;
    }
    if (!countMatches) return ReconciliationStatus.COUNT_MISMATCH;
    if (!digestMatches) return ReconciliationStatus.DIGEST_MISMATCH;

    return ReconciliationStatus.MATCH;
}
~~~

Ví dụ dùng record có từ Java 16. Trong Java 11, thay bằng lớp bất biến. So sánh byte array bằng MessageDigest.isEqual giúp tránh lỗi so sánh tham chiếu; đối với digest không bí mật, constant-time không phải yêu cầu bắt buộc nhưng vẫn là cách so sánh phù hợp.

Trong triển khai thực tế, nên trả về mismatch chi tiết hơn thay vì dừng ở trạng thái đầu tiên. Ví dụ count và digest đều có thể lệch; report nên ghi cả hai để hỗ trợ điều tra.

Vì Summary chứa byte array, lớp lưu summary trong ứng dụng nên sao chép mảng khi nhận và khi trả về để caller không thể thay đổi digest sau khi đối chiếu.

## 22. Xử lý mismatch và quyết định repair

Một mismatch có thể đến từ nhiều nguyên nhân:

- Record mất do tail bị cắt.
- Record trùng do retry không idempotent.
- Một frame bị sửa hoặc hỏng.
- Một partition chưa được copy đầy đủ.
- Manifest kỳ vọng thuộc generation khác.
- Index hoặc count cache bị lỗi.
- Canonicalization giữa hai phiên bản khác nhau.
- Writer chưa được dừng khi scan.
- Journal và artifact không được đồng bộ theo cùng commit protocol.

Repair phụ thuộc nguồn sự thật:

| Thành phần sai | Nguồn có thể dùng để rebuild | Hành động |
|---|---|---|
| Index dẫn xuất | Log/snapshot committed | Rebuild index |
| Count cache | Scan record committed | Tính lại count |
| Partition digest cache | Canonical records | Tính lại digest |
| Artifact thiếu của snapshot committed | Backup/replica đã xác minh | Restore theo transaction/generation |
| Duplicate record | Journal, sequence, idempotency key | Chọn record theo quy tắc commit |
| Canonical version không khớp | Schema migration đã định nghĩa | Recompute digest bằng version tương ứng |

Không sửa file nguồn chỉ để count và digest khớp. Nếu không có nguồn dữ liệu đáng tin cậy để xác định bản đúng, giữ trạng thái NEEDS_REVIEW hoặc RECOVERY_REQUIRED.

## 23. Lưu summary bền vững

Summary có thể được lưu trong manifest hoặc một file riêng. Nó cần có:

- Format version.
- Snapshot generation.
- Partition và record type.
- Count theo định nghĩa rõ.
- Canonical version.
- Digest algorithm và digest bytes.
- Sequence range hoặc high-water mark.
- Transaction ID/commit sequence.
- Checksum của chính summary record.

Nếu summary được ghi trong giao dịch snapshot, nó phải được force và commit cùng generation. Nếu summary là cache dẫn xuất, cần ghi rõ có thể rebuild và không dùng nó làm nguồn sự thật.

Dùng atomic replace cho summary file nếu cần cập nhật một file. Ghi tệp tạm, force, xác minh và move theo khả năng filesystem. Nếu cập nhật nhiều summary partition, dùng manifest generation để công bố tập summary nhất quán.

## 24. Kiểm thử reconciliation

Kiểm thử cần xác nhận cả phép tính và quy trình phát hiện sai lệch.

| Tình huống | Cách tạo | Kết quả mong đợi |
|---|---|---|
| Tập record hợp lệ | Tạo snapshot và expected summary | Count/digest khớp |
| Mất một record | Bỏ một frame committed trong bản test | Count và digest lệch |
| Thêm record trùng | Append cùng ID hai lần | Count có thể tăng; duplicate check phát hiện |
| Thay payload, giữ count | Sửa nội dung và cập nhật frame CRC | Count khớp, digest tổng lệch |
| Đổi thứ tự record | Sắp xếp stream khác | Digest lệch nếu order thuộc canonical format |
| Khác generation | Expected g84, observed g85 | SNAPSHOT_MISMATCH |
| Khác canonical version | Expected v1, observed v2 | INCOMPARABLE_FORMAT |
| Sai frame CRC | Thay byte mà không sửa CRC | Frame bị từ chối |
| Sửa có chủ đích | Thay payload và tính lại CRC32C | CRC qua nhưng SHA-256 expected khác |
| Null/empty encoding | Dùng record có field null và empty | Canonical encoding phân biệt rõ |
| Duplicate key | Tạo hai record cùng ID | Unique count và duplicate count phát hiện |
| Writer đang hoạt động | Append trong lúc scan | Snapshot/lock ngăn hoặc scan báo không nhất quán |
| Summary cache bị cũ | Dùng checkpoint generation thấp hơn | Phát hiện sequence/high-water mismatch |
| Repair rồi scan lại | Rebuild index/count/digest | Summary mới khớp nguồn đã xác minh |

Dùng dữ liệu tổng hợp và thư mục thử nghiệm. Không sửa trực tiếp kho production để kiểm tra checksum hoặc count.

## 25. Theo dõi vận hành

Các metric hữu ích:

- Expected count và observed count theo generation/partition.
- Expected digest version và observed digest version.
- Số partition MATCH và MISMATCH.
- Số duplicate key.
- Số frame CRC lỗi.
- Số artifact thiếu hoặc không đọc được.
- Thời gian scan và thời gian tính digest.
- Số byte đã đọc.
- Số lần mismatch do generation không nhất quán.
- Số lần rebuild summary/index.
- Số mismatch chưa được giải quyết.

Log cần có scan ID, generation, partition và mã mismatch. Không ghi payload hoặc secret vào log.

Nếu reconciliation chạy định kỳ, cần chọn cadence phù hợp với kích thước kho và chi phí I/O. Có thể kiểm tra summary segment thường xuyên và chạy full scan theo lịch hoặc sau sự cố. Một summary tăng dần không thay thế hoàn toàn việc kiểm tra độc lập định kỳ.

## 26. Checklist trước khi công bố dữ liệu có thể sử dụng

- Định nghĩa rõ logical record, frame, event, active record và tombstone.
- Chốt phạm vi partition, generation, sequence và record type.
- Lấy expected summary từ manifest/journal hoặc nguồn độc lập đã commit.
- Dùng canonical encoding có version, charset, byte order và length prefix.
- Chọn thứ tự record ổn định trước khi hash.
- Dùng CRC32C cho frame và SHA-256 hoặc cơ chế phù hợp cho summary.
- Không dùng checksum yếu làm xác thực chống sửa có chủ đích.
- Tính count và digest trên cùng snapshot nhất quán.
- Kiểm tra duplicate key và bất biến nghiệp vụ.
- So sánh generation và canonical version trước khi so digest.
- Phân loại mismatch chi tiết, không gộp thành một boolean.
- Giữ dữ liệu nguồn khi mismatch; chỉ repair từ nguồn tin cậy.
- Rebuild summary dẫn xuất thay vì sửa dữ liệu gốc để ép khớp.
- Quét lại sau repair và lưu audit trail.
- Kiểm thử mất record, duplicate, thay payload, sai version và concurrent writer.

## 27. Những nguyên tắc cần giữ trong mã nguồn

- Count phải có định nghĩa và phạm vi rõ ràng.
- Count vật lý, logical, committed, active và unique không được dùng thay nhau.
- Expected summary phải đến từ nguồn kiểm soát độc lập với dữ liệu đang quét.
- Checksum từng frame và digest toàn snapshot phục vụ các mục tiêu khác nhau.
- Canonical encoding phải ổn định giữa các lần chạy và phiên bản tương thích.
- Digest tổng thể phải bao phủ record boundary, ID, type, version và payload cần thiết.
- Thứ tự record khi hash phải được xác định.
- Không dùng tổng cộng hoặc XOR checksum làm bằng chứng duy nhất.
- So sánh summary chỉ khi cùng generation, partition, range và canonical version.
- Snapshot cần được chốt bằng lock, manifest bất biến hoặc high-water mark.
- Duplicate key phải được kiểm tra riêng với record count.
- Mismatch cần có báo cáo và bằng chứng, không tự động sửa theo phỏng đoán.
- Summary dẫn xuất có thể rebuild từ committed source.
- Sau repair phải tính lại count và digest để xác minh kết quả.
- Ghi lại scan ID, generation và kết quả đối chiếu để audit.

Đối chiếu số lượng bản ghi và tổng kiểm soát là một lớp kiểm tra toàn vẹn ở cấp tập dữ liệu. Count phát hiện sai lệch về số lượng; digest canonical phát hiện thay đổi nội dung hoặc thứ tự; partition summary và Merkle tree giúp định vị vùng sai khác. Khi expected summary có nguồn gốc độc lập, scan đọc một snapshot nhất quán và mọi mismatch đều được phân loại trước khi repair, hệ thống có thể xác định phần dữ liệu thực sự đáng tin cậy sau sự cố.


