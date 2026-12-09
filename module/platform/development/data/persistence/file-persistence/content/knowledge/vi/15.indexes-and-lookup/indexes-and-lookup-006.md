# Cập nhật chỉ mục khi bản ghi đổi vị trí hoặc bị xóa

Chỉ mục (index) giúp ứng dụng tìm bản ghi theo khóa mà không phải quét toàn bộ tệp dữ liệu. Với kho lưu trữ dạng tệp, một entry của index thường ánh xạ khóa logic sang vị trí vật lý như tên segment, offset và độ dài. Khi bản ghi được chuyển sang segment khác, bị dời offset do compaction hoặc bị xóa, entry chỉ mục phải được cập nhật theo một quy tắc nhất quán.

Nếu dữ liệu đã chuyển nhưng index vẫn trỏ vị trí cũ, ứng dụng có thể đọc nhầm, báo mất bản ghi hoặc trả về nội dung cũ. Nếu index bị xóa trước khi thay đổi dữ liệu được commit, ứng dụng có thể làm bản ghi biến mất dù thao tác xóa chưa hoàn tất. Vì index và data thường nằm ở các tệp riêng, Java NIO không cung cấp transaction nguyên tử cho cả hai. Cần một giao thức commit và recovery rõ ràng.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, index là một phần của thiết kế lưu trữ bền vững cùng Path, Files, FileChannel, record framing, khóa và backup. Bài học này tập trung vào cập nhật index khi record đổi vị trí hoặc bị xóa, đồng thời giữ khả năng phục hồi sau crash.

## 1. Index ánh xạ khóa logic sang vị trí vật lý

Giả sử kho có các segment:

~~~text
data/
  segment-0001.dat
  segment-0002.dat
  segment-0003.dat
  index.dat
~~~

Index có thể chứa:

~~~text
customer-17 -> segment-0001.dat, offset 4096, length 128
customer-22 -> segment-0002.dat, offset 8192, length 256
customer-31 -> segment-0003.dat, offset 1024, length 96
~~~

Khóa như customer-17 là định danh logic. Segment và offset mô tả vị trí vật lý hiện tại. Khi compaction chuyển record customer-17 từ segment 0001 sang segment 0003, khóa logic không đổi nhưng location thay đổi. Nếu index vẫn giữ offset cũ, lookup có thể đọc một record khác hoặc vùng dữ liệu đã được thu hồi.

Một entry chỉ mục thường cần các trường:

| Trường | Vai trò |
|---|---|
| key | Định danh logic duy nhất của record |
| segmentId | Segment chứa record |
| offset | Byte offset bắt đầu record |
| length | Kích thước frame hoặc payload theo định dạng |
| version | Phiên bản logic của record |
| sequence | Sequence của thay đổi đã commit gần nhất |
| checksum | Giá trị kiểm tra entry hoặc record, nếu định dạng yêu cầu |
| state | Trạng thái live, deleted hoặc tombstone nếu mô hình cần |

Không nhất thiết mọi index phải lưu tất cả trường. Nhưng phải có đủ thông tin để xác định record, kiểm tra tính hợp lệ và phát hiện entry cũ.

## 2. Những tình huống khiến record đổi vị trí

Record có thể thay đổi location trong nhiều thao tác bảo trì:

- **Segment rotation:** record mới được ghi vào segment mới; index cần trỏ đến segment đó.
- **Compaction:** record còn hiệu lực được sao chép từ nhiều segment sang segment gọn hơn.
- **Relocation:** một tệp hoặc segment được chuyển sang volume hay thư mục khác.
- **Repacking:** các record được ghi lại liên tục để giảm khoảng trống.
- **Sửa chữa dữ liệu:** record hợp lệ được phục hồi từ backup hoặc bản sao khác rồi công bố ở vị trí mới.
- **Thay đổi layout:** định dạng hoặc kích thước frame mới khiến record được mã hóa lại.

Không phải mọi lần cập nhật nội dung đều làm thay đổi vị trí. Nếu record có kích thước cố định và được cập nhật tại chỗ, location có thể giữ nguyên nhưng version hoặc checksum phải thay đổi. Nếu payload biến độ dài và được ghi lại ở cuối log, location thường thay đổi.

## 3. Vì sao cập nhật index và data là một bài toán nhất quán?

Data và index thường là hai đối tượng lưu trữ riêng:

~~~text
records.dat  -> nội dung record
index.dat    -> key -> offset
~~~

Không có một thao tác Files.write(...) hay Files.move(...) nào cập nhật nguyên tử cả hai tệp cùng lúc. Nếu ứng dụng thực hiện hai bước riêng, crash có thể xảy ra giữa chúng:

| Thứ tự thao tác | Trạng thái có thể gặp |
|---|---|
| Ghi data mới, crash trước cập nhật index | Record mới tồn tại nhưng index vẫn trỏ vị trí cũ |
| Cập nhật index, crash trước khi data mới bền vững | Index trỏ đến record chưa hoàn chỉnh hoặc không tồn tại |
| Xóa data cũ trước khi index đổi | Index trỏ vào vị trí đã bị xóa hoặc tái sử dụng |
| Xóa index trước khi tombstone/commit được ghi | Replay có thể làm record xuất hiện trở lại |

Do đó, cần một nguồn xác định thao tác nào đã commit. Một thiết kế phổ biến là xem log thay đổi hoặc journal là nguồn sự thật, còn index là projection có thể dựng lại.

## 4. Chọn nguồn sự thật: log/journal hay index?

Có hai cách tổ chức chính:

**Index là dữ liệu dẫn xuất:** log hoặc journal chứa các thay đổi đã commit; index được cập nhật từ các thay đổi đó và có thể rebuild bằng replay. Cách này giúp recovery xác định trạng thái sau crash mà không cần transaction nhiều tệp.

**Index là nguồn dữ liệu chính:** mọi thay đổi phải được commit vào index và data theo một giao thức nhiều bước, thường cần journal, generation hoặc commit marker. Cách này có thể phù hợp với cấu trúc lưu trữ khác, nhưng recovery phức tạp hơn.

Với kho append-only hoặc segment-based, xem index là dữ liệu dẫn xuất thường dễ vận hành hơn:

~~~text
Committed change log / journal
             |
             v
       Replay changes
             |
             v
        Current index
             |
             v
     Locate record data
~~~

Nếu index bị mất hoặc hỏng, ứng dụng có thể dựng lại từ log và header segment, miễn là log cùng dữ liệu nguồn vẫn còn đủ.

## 5. Entry cần version và sequence

Chỉ lưu key và offset có thể chưa đủ để phát hiện stale entry. Thêm version hoặc sequence giúp xác minh entry có phản ánh thay đổi mới nhất hay không.

Ví dụ:

~~~text
key: order-900
location: segment-0004.dat @ 8192
version: 7
sequence: 1201
~~~

Sau khi record được chuyển vị trí:

~~~text
key: order-900
location: segment-0008.dat @ 2048
version: 7
sequence: 1450
~~~

Version có thể đại diện cho phiên bản nội dung logic; sequence đại diện cho thứ tự thay đổi trong log. Compaction chỉ di chuyển byte mà không đổi nội dung có thể giữ version logic nhưng vẫn phát sinh sequence relocation mới. Nếu thiết kế dùng một trường version duy nhất, phải định nghĩa rõ nó tăng khi nào.

Khi cập nhật index, so sánh expected version/sequence với entry hiện tại để tránh một worker compaction cũ ghi đè location mới hơn.

## 6. Cập nhật index khi record được di chuyển

Một giao thức an toàn có thể đi theo thứ tự:

1. Lấy khóa phù hợp cho key hoặc partition.
2. Đọc entry hiện tại và xác minh record cũ.
3. Ghi bản sao record vào location mới.
4. Xác minh nội dung mới bằng length, version và checksum.
5. Force segment đích theo durability policy.
6. Ghi một sự kiện RecordMoved vào journal/log và force nó; sự kiện chứa key, old location, new location, version và transaction/sequence.
7. Cập nhật index projection để trỏ đến location mới.
8. Chỉ thu hồi location cũ sau khi commit đã rõ ràng và không còn reader cần nó.

Trong mô hình log là nguồn sự thật, bước 6 xác định thao tác move đã commit. Nếu crash sau bước 6 nhưng trước bước 7, recovery replay RecordMoved và dựng lại index. Nếu crash trước bước 6, location cũ vẫn là bản đã commit; bản sao mới là dữ liệu mồ côi và có thể được dọn sau khi xác minh.

Không xóa record cũ ngay sau khi bắt đầu copy. Cần giữ nó cho đến khi vị trí mới đã được commit và mọi reader cũ đã ngừng sử dụng.

## 7. Ví dụ mô hình entry trong Java

Ví dụ dùng record, yêu cầu Java 16 trở lên:

~~~java
import java.util.Objects;

record RecordLocation(String segmentId, long offset, int length) {
    RecordLocation {
        Objects.requireNonNull(segmentId, "segmentId");
        if (segmentId.isBlank() || offset < 0 || length <= 0) {
            throw new IllegalArgumentException("Location không hợp lệ");
        }
    }
}

record IndexEntry(
        String key,
        RecordLocation location,
        long version,
        long sequence) {
    IndexEntry {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(location, "location");
        if (key.isBlank() || version < 0 || sequence < 0) {
            throw new IllegalArgumentException("Index entry không hợp lệ");
        }
    }
}
~~~

segmentId nên là ID nội bộ đã được xác thực, không phải đường dẫn tùy ý do người dùng cung cấp. Khi tạo Path từ segment ID, cần xác minh nó là một thành phần tên hợp lệ và đường dẫn sau normalize() vẫn nằm dưới storage root.

Ví dụ cập nhật projection trong bộ nhớ sau khi đã có sự kiện move được commit:

~~~java
import java.util.Map;
import java.util.Objects;

static IndexEntry applyMove(
        Map<String, IndexEntry> index,
        String key,
        long expectedSequence,
        RecordLocation newLocation,
        long newSequence) {

    Objects.requireNonNull(index);
    Objects.requireNonNull(key);
    Objects.requireNonNull(newLocation);

    synchronized (index) {
        IndexEntry current = index.get(key);
        if (current == null) {
            throw new IllegalStateException("Không tìm thấy key: " + key);
        }
        if (current.sequence() != expectedSequence) {
            throw new IllegalStateException("Index đã thay đổi; cần đọc lại");
        }
        if (newSequence <= current.sequence()) {
            throw new IllegalArgumentException("Sequence mới phải lớn hơn");
        }

        IndexEntry updated = new IndexEntry(
                key,
                newLocation,
                current.version(),
                newSequence);
        index.put(key, updated);
        return updated;
    }
}
~~~

Đây chỉ là cập nhật index projection trong heap. Nó không ghi index xuống đĩa và không thay thế journal, force hoặc khóa liên tiến trình. Trong ứng dụng thật, mọi thao tác cập nhật projection phải chạy theo thứ tự sequence và được tuần tự hóa bởi writer hoặc lock phù hợp.

## 8. Ghi index snapshot an toàn

Index có thể được lưu thành snapshot riêng. Để tránh ghi đè trực tiếp làm hỏng index hiện tại, tạo snapshot mới trong tệp tạm:

~~~text
index.dat          <- generation hiện tại
index.dat.tmp      <- snapshot đang được tạo
~~~

Quy trình khái quát:

1. Chụp một trạng thái index nhất quán tại sequence N.
2. Serialize index theo định dạng có version, length và checksum.
3. Ghi vào tệp tạm cùng thư mục.
4. Force tệp tạm.
5. Move tệp tạm sang tên generation mới hoặc tên index chính theo semantics đã kiểm thử.
6. Công bố generation trong manifest/commit record.
7. Giữ snapshot cũ cho đến khi snapshot mới đã được xác minh và recovery không cần bản cũ.

Nếu dùng tên generation bất biến như index-000042.dat, có thể tránh việc thay thế trực tiếp một tệp đang được reader mở. Manifest hoặc pointer xác định generation đang hoạt động. Manifest cũng phải được commit an toàn; nhiều tệp không tự trở thành một transaction chỉ vì mỗi lần move riêng lẻ là atomic.

## 9. Xóa logic bằng tombstone

Khi người dùng xóa một record, không nhất thiết xóa byte vật lý ngay. Thay vào đó, ghi một tombstone:

~~~text
sequence: 1502
type: RecordDeleted
key: order-900
previousVersion: 7
~~~

Tombstone nói rằng key đã bị xóa tại sequence 1502. Khi replay, index bỏ entry live hoặc chuyển nó sang trạng thái deleted. Vì tombstone là một thay đổi có thứ tự, lần rebuild index sau crash sẽ không vô tình đưa record cũ trở lại.

Nếu chỉ xóa entry khỏi index mà không ghi tombstone hoặc dấu xóa bền vững, quá trình rebuild từ segment cũ có thể tìm thấy record và khôi phục nó như thể chưa từng bị xóa.

Tombstone cần có key, sequence và thông tin version đủ để phân biệt với một record mới có thể tái sử dụng cùng key. Nếu hệ thống cho phép tạo lại key, quy tắc generation/version phải ngăn tombstone cũ xóa nhầm record mới.

## 10. Ví dụ áp dụng tombstone vào index

~~~java
import java.util.Map;
import java.util.Objects;

record Tombstone(String key, long deletedVersion, long sequence) {}

static void applyDelete(
        Map<String, IndexEntry> index,
        Tombstone tombstone) {

    Objects.requireNonNull(index);
    Objects.requireNonNull(tombstone);

    synchronized (index) {
        IndexEntry current = index.get(tombstone.key());
        if (current == null) {
            return; // Xóa lặp lại có thể được xử lý idempotent.
        }
        if (current.version() != tombstone.deletedVersion()) {
            throw new IllegalStateException(
                    "Tombstone không khớp version hiện tại");
        }
        if (tombstone.sequence() <= current.sequence()) {
            throw new IllegalArgumentException("Tombstone sequence không hợp lệ");
        }
        index.remove(tombstone.key());
    }
}
~~~

Hàm trên cập nhật index trong bộ nhớ sau khi tombstone đã được commit. Nó giả định cùng một writer hoặc lock bảo vệ map và thứ tự sequence. Trong một hệ thống có thể tái tạo key, nên lưu trạng thái tombstone hoặc sequence xóa trong projection thay vì chỉ remove map entry, để phát hiện record cũ khi replay hoặc merge segment.

## 11. Xóa vật lý và thu hồi dung lượng

Xóa logic và xóa vật lý là hai bước khác nhau:

- **Logical delete:** ghi tombstone và làm key không còn được lookup như record live.
- **Physical reclamation:** loại bỏ byte cũ khỏi segment bằng compaction, truncate hoặc xóa segment không còn cần.

Giữ byte cũ một thời gian giúp recovery, snapshot và reader đang chạy tiếp tục hoạt động. Một record đã bị xóa logic có thể còn nằm trong segment cũ cho đến khi compaction tạo segment mới chỉ chứa record còn hiệu lực.

Trước khi thu hồi dữ liệu cũ, cần xác minh:

1. Tombstone đã commit và được force theo policy.
2. Index/manifest mới đã được công bố hoặc có thể rebuild từ log.
3. Snapshot cần thiết đã bao phủ sequence xóa nếu segment cũ sắp bị loại.
4. Không còn reader giữ generation cũ hoặc lease chưa hết hạn.
5. Backup và retention policy cho phép xóa vật lý.

Không nên xóa tệp segment ngay sau khi remove key khỏi map trong heap. Reader khác có thể đã lấy location cũ và đang đọc; tiến trình khác cũng có thể đang sử dụng segment.

## 12. Compaction làm thay đổi nhiều entry

Compaction thường di chuyển nhiều record cùng lúc. Ví dụ:

~~~text
Trước:
  segment-A: key-1, key-2, key-3, key-4
  segment-B: key-5, key-6

Sau compaction:
  segment-C: key-1, key-3, key-5, key-6
~~~

Index phải đổi location của các key còn hiệu lực. Key-2 và key-4 có thể đã bị xóa logic hoặc được thay thế bằng version mới.

Không nên cập nhật index từng entry rồi xóa segment cũ ngay khi compaction đang chạy. Nếu crash giữa chừng, một phần key có thể trỏ segment mới và phần còn lại trỏ segment cũ. Có thể dùng generation:

1. Đọc snapshot index hiện tại tại sequence N.
2. Tạo segment mới và copy record live; ghi bảng mapping key → new location.
3. Xác minh record và checksum.
4. Force segment mới.
5. Ghi sự kiện/manifest commit cho generation mới.
6. Công bố index generation mới như một đơn vị logic.
7. Giữ segment cũ đến khi reader không còn dùng và recovery không cần nó.

Nếu index là projection từ journal, commit record có thể chứa generation mới và vị trí segment; sau crash, replay hoặc rebuild index theo generation đã commit.

## 13. Tránh stale update bằng version và compare-and-set

Giả sử compaction worker đọc entry ở sequence 100. Trong lúc nó đang copy, writer chính cập nhật record và index lên sequence 105. Nếu worker cũ ghi lại location mới dựa trên snapshot sequence 100, nó có thể ghi đè location mới hơn.

Trước khi áp dụng relocation, hãy kiểm tra entry hiện tại vẫn khớp expected version/sequence. Nếu không khớp, hủy relocation cho key đó hoặc đọc lại trạng thái mới rồi xử lý lại.

Mẫu điều kiện:

~~~text
current.sequence == expectedSequence
AND newSequence > current.sequence
THEN apply new location
ELSE reject stale update
~~~

Kiểm tra này cần được thực hiện bên trong vùng khóa hoặc trong một cơ chế compare-and-set nguyên tử của index store. Kiểm tra ngoài khóa rồi cập nhật sau đó vẫn có race condition.

## 14. Đường dẫn an toàn cho segment

Index chứa location vật lý; nếu segment ID bị biến thành đường dẫn mà không xác thực, dữ liệu lỗi có thể dẫn đến path traversal. Không dùng key do người dùng nhập làm tên tệp trực tiếp.

~~~java
import java.nio.file.Path;

static Path resolveSegment(Path root, String segmentId) {
    if (root == null || !root.isAbsolute()) {
        throw new IllegalArgumentException("root phải tuyệt đối");
    }
    if (segmentId == null || !segmentId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IllegalArgumentException("segmentId không hợp lệ");
    }

    Path normalizedRoot = root.normalize();
    Path segment = normalizedRoot.resolve(segmentId + ".dat").normalize();
    if (!segment.startsWith(normalizedRoot)) {
        throw new SecurityException("Segment nằm ngoài storage root");
    }
    return segment;
}
~~~

Đoạn code giả định segment ID là một thành phần tên đã được giới hạn ký tự. normalize() và startsWith() kiểm tra đường dẫn theo cú pháp; nếu thư mục có thể bị thay bằng symbolic link bởi tác nhân không tin cậy, cần kiểm soát quyền truy cập và xử lý symlink/TOCTOU theo môi trường.

## 15. Recovery khi crash giữa move hoặc delete

Nếu journal là nguồn sự thật, recovery có thể phát lại các thay đổi đã commit:

| Điểm crash | Trạng thái có thể có | Cách recovery |
|---|---|---|
| Trước khi ghi record đích | Chỉ location cũ hợp lệ | Dùng index cũ |
| Sau khi ghi record đích nhưng trước commit move | Có bản sao mới chưa commit | Giữ location cũ; coi bản sao mới là orphan |
| Sau commit move nhưng trước cập nhật index | Journal chỉ location mới đã commit | Replay move để cập nhật index |
| Sau cập nhật index nhưng trước thu hồi location cũ | Index trỏ mới, dữ liệu cũ còn | Xác minh generation rồi dọn cũ sau |
| Sau commit tombstone nhưng trước remove index | Journal nói key đã xóa | Replay tombstone và loại entry live |
| Sau remove index nhưng trước commit tombstone | Index tạm thời thiếu key nhưng log chưa có xóa | Rebuild từ log để khôi phục entry live |
| Sau tombstone nhưng trước xóa segment | Key đã xóa logic, byte còn | Giữ byte đến compaction/retention |

Recovery cần phân biệt thay đổi đã commit và thay đổi mới chỉ được chuẩn bị. Một tệp đích tồn tại không đủ để kết luận move đã commit; phải đối chiếu journal, manifest hoặc commit marker.

Nếu index bị hỏng nhưng data và journal còn nguyên, có thể rebuild. Nếu journal cũng hỏng, cần dùng snapshot/backup và quy trình repair; không tự đoán vị trí record.

## 16. Đọc đồng thời khi index được cập nhật

Reader có thể lấy entry cũ ngay trước khi writer công bố location mới. Nếu writer xóa segment cũ quá sớm, reader có thể gặp NoSuchFileException hoặc đọc không đủ dữ liệu.

Một số chiến lược:

- Dùng immutable segment và giữ generation cũ cho đến khi không còn reader.
- Dùng read lock/shared lock trong khi reader resolve và đọc record.
- Dùng lease/reference count cho từng generation.
- Retry lookup nếu location cũ không còn hợp lệ, sau đó xác minh version mới.

Không nên giữ một khóa toàn cục quá lâu trong lúc reader xử lý payload lớn nếu điều đó làm writer bị chặn không cần thiết. Có thể lấy entry dưới lock, sau đó dùng generation/lease để bảo vệ vòng đời segment trong lúc đọc.

## 17. Kiểm tra và rebuild index

Vì index có thể là dữ liệu dẫn xuất, ứng dụng nên có công cụ xác minh:

- Mỗi entry trỏ đến segment tồn tại.
- Offset và length nằm trong kích thước tệp.
- Frame tại offset có key/version phù hợp.
- Checksum của record hợp lệ.
- Không có hai entry live cùng key với sequence xung đột.
- Sequence của index không vượt quá commit sequence của log.
- Tombstone mới nhất không bị entry cũ ghi đè.

Rebuild có thể quét segment theo framing, đọc header record và áp dụng các sự kiện theo sequence. Nếu segment đã được compaction, cần biết generation và checkpoint để không replay record đã bị thay thế theo cách sai. Manifest và snapshot phải chỉ rõ phạm vi sequence đã bao phủ.

Không nên rebuild bằng cách duyệt thư mục rồi chọn tệp có timestamp mới nhất. Thứ tự filesystem listing không được bảo đảm và timestamp có thể thay đổi khi copy/restore. Dùng sequence, generation và checksum đã lưu trong định dạng.

## 18. Kiểm thử cập nhật index

Các trường hợp nên kiểm tra:

1. Di chuyển một record sang segment khác; lookup trả về đúng payload mới.
2. Di chuyển record sang offset khác trong cùng segment.
3. Compaction di chuyển nhiều record và cập nhật index generation.
4. Worker compaction stale không ghi đè entry có sequence mới hơn.
5. Xóa logic bằng tombstone; lookup không còn trả record live.
6. Rebuild index không làm sống lại record đã tombstone.
7. Crash sau ghi destination nhưng trước commit move.
8. Crash sau commit move nhưng trước index snapshot mới.
9. Crash sau commit tombstone nhưng trước cập nhật projection.
10. Crash trước commit tombstone nhưng sau khi index tạm thời bị sửa.
11. Reader giữ location cũ trong lúc compaction công bố generation mới.
12. Segment cũ chỉ được thu hồi sau khi không còn reader và recovery không cần.
13. Index entry trỏ offset ngoài file hoặc checksum sai.
14. Manifest trỏ đến generation không tồn tại.
15. Nhiều process cập nhật cùng key và cùng index.
16. Retry move/delete sau timeout không tạo duplicate hoặc làm xóa record mới.

Test crash nên đặt hook tại từng ranh giới commit và khởi động lại store để chạy recovery. Kill một thread không mô phỏng được crash của process hoặc mất điện; nếu cần durability vật lý, phải kiểm thử filesystem và thiết bị mục tiêu.

## 19. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Di chuyển record nhưng không cập nhật index | Lookup trỏ vị trí cũ | Commit move event và cập nhật/rebuild projection |
| Cập nhật index trước khi data đích hợp lệ | Index trỏ dữ liệu chưa hoàn chỉnh | Ghi, xác minh và force đích trước commit |
| Xóa index mà không ghi tombstone | Rebuild có thể làm record sống lại | Ghi tombstone bền vững |
| Xóa segment cũ ngay sau copy | Reader hoặc recovery có thể còn cần dữ liệu cũ | Giữ generation cũ đến khi an toàn |
| Compaction stale ghi đè entry mới | Index trỏ bản copy cũ | Kiểm tra expected version/sequence trong vùng khóa |
| Cho rằng atomic move hai tệp tạo transaction | Data và index vẫn có thể lệch nhau sau crash | Journal, manifest hoặc generation commit |
| Dùng timestamp để chọn location mới nhất | Sai khi clock hoặc metadata thay đổi | Dùng sequence và generation |
| Dùng key tùy ý làm path | Path traversal hoặc tên không portable | Dùng ID an toàn và resolve dưới root |
| Xóa vật lý trước khi snapshot/backup | Không còn nguồn để phục hồi | Commit snapshot và retention policy trước |

## 20. Checklist thiết kế

- [ ] Xác định index là dữ liệu dẫn xuất hay nguồn sự thật.
- [ ] Lưu key, location và version/sequence đủ để phát hiện stale entry.
- [ ] Khi move, ghi và xác minh record đích trước khi commit location mới.
- [ ] Dùng journal/commit event hoặc generation để phối hợp data và index.
- [ ] Chỉ cập nhật projection theo sequence đã commit.
- [ ] Kiểm tra expected version/sequence để chống stale compaction worker.
- [ ] Ghi tombstone bền vững trước khi xem record là đã xóa.
- [ ] Không thu hồi byte vật lý khi reader hoặc recovery còn cần.
- [ ] Công bố index snapshot bằng temp file và protocol an toàn.
- [ ] Rebuild index từ nguồn sự thật khi index hỏng hoặc lỗi thời.
- [ ] Dùng segment ID an toàn; không biến key người dùng thành path tùy ý.
- [ ] Kiểm thử crash ở từng ranh giới giữa data, journal, index và manifest.
- [ ] Backup và xác minh generation/checksum trước compaction hoặc retention.

## 21. Tự kiểm tra

1. Vì sao index cần lưu location thay vì chỉ lưu key?
2. Những thao tác nào có thể làm offset hoặc segment của record thay đổi?
3. Vì sao cập nhật data và index bằng hai lệnh ghi riêng không tạo transaction?
4. Khi nào nên xem index là projection có thể rebuild?
5. Vì sao cần ghi record đích và force trước khi commit RecordMoved?
6. Tombstone ngăn record đã xóa xuất hiện lại sau replay như thế nào?
7. Vì sao không nên xóa segment cũ ngay sau khi index trỏ sang segment mới?
8. Expected version/sequence giúp ngăn compaction stale ra sao?
9. Nếu crash sau commit move nhưng trước cập nhật index, recovery phải làm gì?
10. Vì sao timestamp filesystem không phải căn cứ đáng tin cậy để chọn location mới nhất?

Khi record đổi vị trí, index phải phản ánh location mới chỉ sau khi dữ liệu đích đã được ghi, xác minh và thay đổi đã commit. Khi record bị xóa, tombstone giúp replay giữ đúng trạng thái logic; việc thu hồi byte vật lý được thực hiện sau khi snapshot, reader và recovery không còn phụ thuộc dữ liệu cũ. Vì data và index không được cập nhật như một transaction nhiều tệp bằng Java NIO, journal, generation hoặc manifest commit là nền tảng để phục hồi nhất quán sau crash.
