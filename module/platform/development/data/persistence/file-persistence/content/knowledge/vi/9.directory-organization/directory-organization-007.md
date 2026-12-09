# Quản lý tệp không còn được tham chiếu

Ứng dụng lưu dữ liệu bằng tệp thường tạo ra nhiều tệp hơn số tệp đang được người dùng nhìn thấy. Một lần cập nhật có thể tạo phiên bản mới; một lần ghi bị crash có thể để lại tệp tạm; một bản ghi bị xóa khỏi chỉ mục có thể khiến tệp dữ liệu cũ không còn ai sử dụng. Nếu không có quy trình dọn dẹp, thư mục lưu trữ sẽ tăng dần và chiếm dung lượng dù nhiều tệp không còn phục vụ nghiệp vụ.

Tuy nhiên, **tệp không được nhìn thấy trong màn hình hiện tại chưa chắc là tệp không còn được tham chiếu**. Nó có thể vẫn được một snapshot, backup, giao dịch đang chạy, reader hoặc quy trình phục hồi sử dụng. Muốn xóa an toàn, ứng dụng phải xác định các gốc tham chiếu, tìm những tệp còn có thể truy cập từ các gốc đó, rồi mới xử lý phần còn lại theo một giao thức có phối hợp và có thể phục hồi.

Trong hệ thống lưu trữ bền vững bằng tệp trong Java, công việc này thường được gọi là garbage collection cho tệp, orphan cleanup hoặc mark-and-sweep.

## 1. Tệp không còn được tham chiếu là gì?

Một tệp được coi là **không còn được tham chiếu (unreferenced file)** khi không còn bất kỳ gốc dữ liệu hợp lệ nào cần tới nó theo quy tắc lưu trữ đã định nghĩa.

Ví dụ, ứng dụng lưu đối tượng theo ID và dùng manifest để liên kết dữ liệu:

```text
store/
  manifests/
    current.json
    snapshots/
      snapshot-100.json
  objects/
    01/ab/01ab...bin
    72/c0/72c0...bin
    a9/31/a931...bin
  transactions/
    tx-204.pending
  quarantine/
```

`current.json` có thể tham chiếu hai object; snapshot cũ tham chiếu object thứ ba; một giao dịch đang chạy có thể đang chuẩn bị tham chiếu object thứ tư. Một tệp trong `objects/` chỉ có thể được dọn khi không còn manifest, snapshot được giữ, giao dịch, lease hoặc nguồn tham chiếu hợp lệ nào cần tới nó.

Các ví dụ thường tạo ra tệp mồ côi:

- Ứng dụng ghi xong object nhưng crash trước khi cập nhật manifest.
- Người dùng xóa một bản ghi nhưng object cũ vẫn nằm trên đĩa.
- Một phiên bản mới thay thế phiên bản cũ, nhưng dữ liệu cũ không được dọn.
- Tác vụ import thất bại giữa chừng và để lại tệp trung gian.
- Một giao dịch bị hủy nhưng các payload đã ghi vẫn còn.
- Chỉ mục được xây dựng lại, khiến một số object không còn được tham chiếu.

Không phải mọi tệp không xuất hiện trong manifest hiện tại đều là rác. Snapshot lịch sử, backup, journal và giao dịch đang hoạt động có thể là gốc tham chiếu hợp lệ.

## 2. Xác định gốc tham chiếu trước khi dọn

Quy trình dọn tệp chỉ đúng khi tập hợp **gốc tham chiếu (root set)** được xác định đầy đủ. Root set là những tài liệu hoặc trạng thái được xem là điểm bắt đầu để tìm các object còn cần thiết.

Tùy kiến trúc, root set có thể gồm:

- Manifest hoặc chỉ mục của phiên bản dữ liệu hiện hành.
- Snapshot lịch sử còn trong thời hạn lưu giữ.
- Backup dạng snapshot vẫn tham chiếu tới object dùng chung.
- Journal hoặc write-ahead log cần cho recovery.
- Giao dịch đang chạy, upload đang tiếp diễn hoặc batch chưa commit.
- Reader lease, pin hoặc phiên đọc snapshot chưa kết thúc.
- Tác vụ export, replication hoặc đồng bộ đang sử dụng dữ liệu.
- Phiên bản dữ liệu được giữ lại để rollback theo chính sách.

Hãy viết root set thành một phần của hợp đồng lưu trữ. Nếu một loại tham chiếu bị bỏ sót, garbage collector có thể xóa dữ liệu vẫn cần thiết.

### Mô hình đồ thị tham chiếu

Có thể hình dung manifest và object như một đồ thị có hướng:

```mermaid
flowchart TD
    A[Root set] --> B[Manifest hiện hành]
    A --> C[Snapshot còn hạn]
    A --> D[Giao dịch đang hoạt động]
    B --> E[Object A]
    B --> F[Object B]
    C --> F
    C --> G[Object C]
    D --> H[Object D]
    I[Object E] -. không có đường tham chiếu .-> J[Ứng viên dọn dẹp]
```

Một object được giữ nếu có đường đi từ ít nhất một root hợp lệ tới nó. Tập hợp các object có thể đi tới được gọi là tập **reachable**. Các object không reachable là ứng viên để xem xét dọn dẹp; trước khi xóa vẫn cần xử lý đồng thời và thời gian lưu giữ.

## 3. Hai cách theo dõi tham chiếu

### Reference counting

Reference counting lưu số lượng tham chiếu đang trỏ tới một object. Khi thêm một tham chiếu, bộ đếm tăng; khi xóa tham chiếu, bộ đếm giảm. Object có bộ đếm bằng 0 trở thành ứng viên dọn dẹp.

Ví dụ metadata:

```json
{
  "objectId": "01ab...",
  "referenceCount": 2
}
```

Ưu điểm là có thể phát hiện nhanh object không còn tham chiếu. Tuy nhiên, bộ đếm chỉ đáng tin khi cập nhật bộ đếm và metadata tham chiếu được phối hợp nhất quán.

Các rủi ro:

- Crash sau khi thêm tham chiếu nhưng trước khi tăng count có thể làm count thấp hơn thực tế, dẫn tới xóa nhầm.
- Crash sau khi giảm count nhưng trước khi xóa tham chiếu có thể làm count không khớp.
- Retry một thao tác tăng/giảm không idempotent có thể đếm trùng hoặc giảm hai lần.
- Một tham chiếu bị bỏ sót khi import hoặc phục hồi khiến count không chính xác.
- Nếu metadata count bị hỏng, ứng dụng khó biết giá trị đúng chỉ từ con số hiện tại.

Vì vậy, reference counting thường cần transaction hoặc journal để bảo đảm cập nhật có thể phục hồi. Nó có thể hữu ích để tối ưu việc phát hiện object ít được dùng, nhưng nên có quy trình mark-and-sweep định kỳ để đối chiếu lại với các gốc tham chiếu thực tế.

### Mark-and-sweep

Mark-and-sweep không tin hoàn toàn vào bộ đếm. Nó duyệt từ root set để đánh dấu object còn sống, sau đó quét vùng object và tìm tệp chưa được đánh dấu.

Quy trình khái quát:

1. Chụp một phiên bản nhất quán của root set.
2. Duyệt manifest, snapshot, journal và các tham chiếu cần giữ.
3. Đánh dấu ID hoặc đường dẫn tương đối của từng object được tham chiếu.
4. Quét thư mục object để tìm tệp không có trong tập đã đánh dấu.
5. Loại các tệp mới, tệp tạm, tệp đang được pin hoặc tệp chưa qua thời gian chờ.
6. Đánh dấu ứng viên để dọn, sau đó xác minh lại trước khi đưa vào quarantine.
7. Xóa vĩnh viễn sau thời gian cách ly và lần kiểm tra cuối.

Mark-and-sweep phù hợp khi manifest hoặc metadata là nguồn sự thật. Chi phí là phải duyệt nhiều metadata và có thể quét số lượng tệp lớn. Có thể phân vùng object theo thư mục, shard hoặc generation để chia nhỏ công việc.

## 4. Snapshot root set và xử lý writer đang hoạt động

Một vấn đề khó là root set có thể thay đổi trong lúc garbage collector đang quét. Ví dụ:

1. GC đọc manifest và thấy object `A` chưa được tham chiếu.
2. Một writer vừa tạo object `A` và chuẩn bị publish manifest mới trỏ tới nó.
3. GC quét thư mục, thấy `A` chưa được đánh dấu và xóa nó.
4. Writer publish manifest tham chiếu tới một tệp đã bị xóa.

Đây là race condition giữa tạo tham chiếu và thu gom. Chỉ chụp manifest một lần không đủ nếu writer có thể publish tham chiếu mới trong khi GC đang chạy.

Một số chiến lược phối hợp:

| Chiến lược | Cách hoạt động | Điều kiện cần |
|---|---|---|
| Dừng writer trong lúc mark/sweep | GC lấy khóa độc quyền; writer phải chờ | Phù hợp khi thời gian dọn ngắn và có thể tạm dừng ghi |
| Khóa phối hợp writer/GC | Writer giữ khóa chia sẻ từ lúc tạo object tới khi publish; GC lấy khóa độc quyền khi đánh dấu và quarantine | Mọi writer phải tuân thủ cùng giao thức; kiểm thử ngữ nghĩa khóa trên file store |
| Generation hoặc epoch | Writer ghi vào generation; GC chỉ thu gom generation đã đóng và không còn reader/transaction | Cần quản lý generation, reader lease và thời điểm hết hạn |
| Pin/lease object | Reader hoặc writer đăng ký đang sử dụng object; GC không thu gom object còn pin | Lease phải có thời hạn, heartbeat và quy tắc phục hồi khi tiến trình chết |
| Grace period | Chỉ thu gom object không được tham chiếu và đã tồn tại lâu hơn khoảng chờ | Chỉ là lớp bảo vệ bổ sung; không thay thế đồng bộ nếu writer có thể bị treo lâu |

Với `FileLock`, cần nhớ khóa có ngữ nghĩa phụ thuộc hệ điều hành và provider; trên một số hệ thống khóa mang tính advisory. Khóa chia sẻ có thể không được hỗ trợ đúng như mong đợi. Nếu yêu cầu phối hợp nghiêm ngặt, hãy kiểm thử nhiều JVM độc lập trên đúng file store triển khai hoặc dùng một dịch vụ điều phối phù hợp.

## 5. Grace period không phải bằng chứng rằng tệp đã mồ côi

Một quy tắc thường dùng là chỉ xét tệp có tuổi lớn hơn một khoảng thời gian, ví dụ vài giờ hoặc vài ngày. Điều này giúp tránh xóa object vừa được tạo nhưng chưa kịp xuất hiện trong manifest do writer còn đang chạy.

Tuy nhiên, tuổi tệp chỉ là tín hiệu bổ sung:

- Writer có thể bị treo lâu hơn khoảng chờ.
- Đồng hồ hệ thống có thể thay đổi hoặc lệch.
- `lastModifiedTime` có thể được giữ lại khi copy hoặc restore.
- Tệp có thể là một phần của snapshot lịch sử vẫn cần giữ.
- Reader có thể giữ handle hoặc lease lâu hơn dự kiến.

Vì vậy, không nên xóa chỉ vì `Files.getLastModifiedTime(path)` cũ hơn một ngưỡng. Cần đồng thời chứng minh tệp không thuộc root set, không có pin/lease hợp lệ, không thuộc giao dịch đang hoạt động và đã qua quy trình xác minh trước khi xóa.

## 6. Quy trình hai giai đoạn: retire, quarantine rồi delete

Xóa ngay một object không được đánh dấu làm tăng rủi ro nếu metadata tham chiếu chưa đồng bộ hoặc reader vẫn đang dùng nó. Một quy trình thận trọng chia thành hai giai đoạn:

**Giai đoạn 1 — retire và quarantine**

1. Xác định object không reachable từ snapshot root set.
2. Chờ grace period theo chính sách.
3. Lấy khóa hoặc xác minh epoch để ngăn writer tạo tham chiếu đồng thời.
4. Đọc lại root set mới nhất và kiểm tra pin/lease.
5. Ghi tombstone hoặc trạng thái `RETIRING` kèm object ID và generation.
6. Di chuyển object sang thư mục quarantine bằng atomic move nếu cùng file store và provider hỗ trợ.
7. Ghi nhận thời điểm cách ly và generation đã xác minh.

**Giai đoạn 2 — xóa vĩnh viễn**

1. Chờ hết thời hạn quarantine.
2. Xác minh lại object không được tham chiếu và không có yêu cầu restore hợp lệ.
3. Xóa tệp trong quarantine.
4. Ghi nhận kết quả và dọn metadata tombstone khi hết thời hạn lưu audit.

```mermaid
stateDiagram-v2
    [*] --> LIVE
    LIVE --> CANDIDATE: Không reachable
    CANDIDATE --> LIVE: Tham chiếu xuất hiện lại
    CANDIDATE --> RETIRING: Qua grace period và recheck
    RETIRING --> QUARANTINED: Atomic move thành công
    QUARANTINED --> LIVE: Restore theo chính sách
    QUARANTINED --> DELETED: Hết retention và recheck
    DELETED --> [*]
```

Quarantine nên nằm trên cùng file store với object nếu muốn dùng rename nguyên tử. Nếu chuyển sang một volume khác, thao tác có thể trở thành copy/delete hoặc không được hỗ trợ atomic. Có thể tạo thư mục `.quarantine` bên trong root lưu trữ nhưng phải bảo đảm các công cụ phục hồi và người dùng thông thường không coi nó là dữ liệu đang hoạt động.

## 7. Tombstone và generation giúp phục hồi sau crash

Một tombstone ghi nhận ý định loại bỏ object nhưng chưa xóa ngay. Ví dụ:

```json
{
  "objectId": "01ab...",
  "state": "QUARANTINED",
  "observedGeneration": 482,
  "retireAfter": "2026-12-16T00:00:00Z",
  "quarantineName": "gc-482-01ab....bin"
}
```

Generation cho biết root set nào đã được dùng khi đánh giá object. Tên quarantine có thể gắn transaction ID hoặc generation để recovery đối chiếu được nếu tiến trình dừng giữa lúc move và lúc cập nhật metadata.

Các tình huống cần định nghĩa:

- Crash sau khi ghi tombstone nhưng trước move: object vẫn ở vị trí cũ; lần chạy sau có thể tiếp tục hoặc hủy retire nếu tham chiếu xuất hiện lại.
- Crash sau move nhưng trước khi ghi trạng thái `QUARANTINED`: recovery tìm tên quarantine theo transaction ID và hoàn tất cập nhật metadata.
- Crash trong lúc xóa: tệp có thể đã biến mất hoặc vẫn còn; `deleteIfExists` giúp thao tác retry idempotent.
- Restore yêu cầu object đang quarantine: quy trình phải xác minh quyền, checksum và đưa object trở lại vị trí hoạt động trước khi publish tham chiếu mới.

Không dựa vào timestamp đơn lẻ để xác định object nào mới nhất. Hãy dùng generation, transaction ID và trạng thái được ghi theo một thứ tự có thể phục hồi.

## 8. Reader lease và vòng đời của dữ liệu đang được sử dụng

Một object có thể không còn nằm trong manifest hiện hành nhưng vẫn đang được reader sử dụng. Ví dụ, một request mở snapshot cũ rồi đọc nhiều tệp trong vài phút. Nếu GC xóa object giữa lúc đọc, hành vi sẽ khác nhau theo hệ điều hành: handle đã mở có thể vẫn đọc được trên một số nền tảng, nhưng thao tác mở tiếp một tệp khác trong snapshot có thể thất bại.

Có thể quản lý reader bằng lease:

- Reader đăng ký snapshot hoặc object ID trước khi bắt đầu đọc.
- Lease có thời hạn và được gia hạn khi reader còn hoạt động.
- GC coi lease còn hiệu lực là root tạm thời.
- Khi reader kết thúc, lease được giải phóng.
- Nếu tiến trình chết, lease hết hạn sau thời gian chờ; GC kiểm tra generation và heartbeat trước khi thu gom.

Lease cần tránh hai lỗi: lease hết hạn trong khi reader vẫn đang hoạt động, hoặc lease bị rò rỉ vĩnh viễn sau khi reader chết. Thời hạn và heartbeat phải phù hợp với thời gian xử lý tối đa, độ trễ hệ thống và cách phục hồi sau crash.

Nếu ứng dụng chỉ có một tiến trình và không có reader sống lâu, có thể dùng khóa đọc/ghi hoặc snapshot immutable thay cho lease riêng. Dù chọn cách nào, quy tắc bảo vệ reader phải được tích hợp vào root set.

## 9. Backup, snapshot và retention cũng là tham chiếu

Một object không được manifest hiện hành sử dụng vẫn có thể cần thiết cho snapshot hoặc backup còn hạn. Ví dụ, snapshot tuần trước trỏ tới object `A`; phiên bản hiện tại đã thay bằng object `B`. Nếu xóa `A` ngay, khả năng restore snapshot tuần trước bị phá vỡ.

Hãy phân biệt:

- **Snapshot dùng chung object:** snapshot giữ tham chiếu trực tiếp tới object trong kho. Object phải được giữ đến khi snapshot hết retention và tham chiếu được gỡ.
- **Backup độc lập:** backup đã sao chép dữ liệu sang kho riêng và được xác minh. Khi đó bản backup độc lập có thể không cần object nguồn nữa, tùy chính sách và yêu cầu khôi phục.
- **Journal/recovery log:** có thể còn tham chiếu object cho đến khi checkpoint hoặc transaction hoàn tất.
- **Bản sao replication chưa xác nhận:** không xóa nguồn nếu quy trình yêu cầu chờ xác nhận từ replica.

Khi retention hết hạn, cần cập nhật metadata tham chiếu trước hoặc trong cùng giao thức commit với việc loại bỏ snapshot. GC chỉ thu gom sau khi snapshot không còn thuộc root set.

## 10. Java: quét object và tạo danh sách ứng viên

Java NIO có thể duyệt cây thư mục bằng `Files.walkFileTree`. Mặc định visitor không theo symbolic link thư mục; đây là hành vi hữu ích cho GC vì tránh vô tình đi ra ngoài vùng lưu trữ. Khi xử lý object, nên chỉ xét regular file và bỏ qua symlink.

Ví dụ sau chỉ tạo danh sách ứng viên dựa trên snapshot `markedRelativePaths` và grace period. Nó **không xóa tệp**; bước quarantine cần khóa phối hợp và kiểm tra lại root set mới nhất.

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

static List<Path> findCandidates(
        Path objectRoot,
        Set<Path> markedRelativePaths,
        Instant olderThan) throws IOException {
    Path root = objectRoot.toRealPath();
    List<Path> candidates = new ArrayList<>();

    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) {
            if (!attrs.isRegularFile() || attrs.isSymbolicLink()) {
                return FileVisitResult.CONTINUE;
            }

            Path relative = root.relativize(file);
            boolean unmarked = !markedRelativePaths.contains(relative);
            boolean oldEnough = !attrs.lastModifiedTime().toInstant()
                .isAfter(olderThan);

            if (unmarked && oldEnough) {
                candidates.add(relative);
            }
            return FileVisitResult.CONTINUE;
        }
    });

    return List.copyOf(candidates);
}
```

Tập `markedRelativePaths` phải được tạo từ một root set nhất quán và dùng cùng quy tắc chuẩn hóa đường dẫn với quá trình ghi. Ví dụ dùng ID object hoặc relative path chuẩn hóa thay vì so sánh chuỗi đường dẫn tùy ý. Nếu object ID là hash nội dung, cần xác minh tên và nội dung tương ứng theo định dạng.

### Recheck rồi mới quarantine

Sau khi có danh sách ứng viên, mỗi ứng viên phải được kiểm tra lại dưới cơ chế phối hợp writer/GC. Pseudocode:

```text
acquire GC coordination lock
load latest root generation
rebuild or update mark set
for each candidate:
    verify candidate is still unmarked
    verify no active transaction or reader lease pins it
    verify it is still a regular file inside object root
    write RETIRING tombstone
    atomically move it into same-file-store quarantine
    record QUARANTINED state
release GC coordination lock
```

Không dùng danh sách ứng viên tạo trước đó để xóa trực tiếp sau một khoảng thời gian dài. Trong khoảng đó, writer có thể đã publish một tham chiếu mới. Recheck là điều kiện bắt buộc; khóa/epoch/lease mới là cơ chế ngăn race, còn grace period chỉ bổ sung thời gian an toàn.

## 11. Xóa tệp trong quarantine theo cách có thể retry

Khi object đã nằm trong quarantine và hết thời hạn lưu giữ, có thể xóa bằng `Files.deleteIfExists`. Nếu tiến trình dừng sau khi xóa tệp nhưng trước khi cập nhật metadata, lần chạy sau gọi lại sẽ nhận `false` và có thể hoàn tất trạng thái.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteQuarantinedObject(Path quarantinedFile) throws IOException {
    return Files.deleteIfExists(quarantinedFile);
}
```

Phương thức này chỉ nên được gọi sau khi đã xác minh tombstone, retention, generation, lease và trạng thái restore. `deleteIfExists` giúp retry thao tác xóa một mục; nó không tự xác minh rằng tệp không còn tham chiếu.

Nếu quarantine chứa thư mục con, hãy xóa hậu thứ tự bằng `Files.walkFileTree` và không bật `FOLLOW_LINKS`. Với object store dạng flat directory, nên giữ cấu trúc đơn giản để việc xóa, thống kê và phục hồi dễ kiểm soát.

## 12. Symbolic link, hard link và ranh giới vùng lưu trữ

GC nên thao tác trong root dữ liệu do ứng dụng sở hữu. Không theo symbolic link khi quét hoặc xóa đệ quy, vì một link có thể trỏ ra ngoài root hoặc tạo vòng lặp. Dùng `BasicFileAttributes` với hành vi không theo link khi kiểm tra mục cuối và chỉ thu gom các regular file đã được định dạng lưu trữ quản lý.

Hard link là trường hợp khó hơn vì nhiều tên có thể trỏ tới cùng đối tượng dữ liệu. Nếu ứng dụng không chủ động dùng hard link, nên quy định chúng không được tạo trong vùng object. Nếu có dùng, không thể suy luận số tham chiếu chỉ bằng cách đếm manifest path; cần hiểu semantics của hệ thống tệp và kiểm tra link count bằng API phù hợp với nền tảng.

Tệp quarantine nên nằm cùng file store nếu quy trình dựa vào atomic move. Nếu object root và quarantine khác volume, move có thể không nguyên tử. Hãy kiểm tra `FileStore` khi cần xác minh cấu trúc triển khai, đồng thời kiểm thử trên đúng provider.

## 13. Các lỗi thiết kế thường gặp

**Xóa mọi tệp không nằm trong manifest hiện hành.** Cách này có thể xóa dữ liệu của snapshot, backup, journal hoặc giao dịch đang chạy. Hãy định nghĩa đầy đủ root set.

**Dùng reference count bằng 0 làm bằng chứng duy nhất.** Bộ đếm có thể sai sau crash hoặc retry. Cần transaction/journal và quy trình mark-and-sweep đối chiếu.

**Dựa vào tuổi tệp để xóa.** Một tệp cũ có thể vẫn được snapshot tham chiếu. Tuổi chỉ là điều kiện phụ sau khi đã xác minh không reachable.

**Quét một lần rồi xóa sau.** Writer có thể tạo tham chiếu mới giữa hai bước. Cần khóa/epoch/pin và recheck ngay trước quarantine.

**Xóa vĩnh viễn ngay khi phát hiện orphan.** Sai sót metadata khó đảo ngược. Quarantine và retention tạo cơ hội khôi phục.

**Không tính reader đang hoạt động.** Snapshot cũ có thể đang được đọc dù manifest hiện tại đã đổi. Cần lease, pin hoặc khóa đọc.

**Theo symbolic link khi quét.** Có thể đi ra ngoài root, quét trùng dữ liệu hoặc gặp link loop. Mặc định không theo link.

**Xóa backup dùng chung.** Snapshot hoặc backup dạng tham chiếu là root hợp lệ cho đến khi hết retention và được gỡ đúng cách.

## 14. Kiểm thử garbage collection

Một bộ kiểm thử cần xác nhận cả những tệp được giữ và những tệp đủ điều kiện dọn:

| Tình huống | Kết quả mong đợi |
|---|---|
| Object được manifest hiện hành tham chiếu | Được đánh dấu và giữ lại |
| Object chỉ được snapshot còn hạn tham chiếu | Được giữ lại |
| Object thuộc transaction đang hoạt động | Được giữ hoặc pin |
| Object có reader lease còn hiệu lực | Không quarantine |
| Object không reachable và đã qua grace period | Trở thành ứng viên sau recheck |
| Object mới tạo nhưng chưa publish manifest | Không bị xóa khi writer đang giữ pin/khóa |
| Tham chiếu xuất hiện lại trước quarantine | Hủy trạng thái candidate hoặc retire |
| Crash sau tombstone trước move | Recovery tiếp tục hoặc hủy theo generation |
| Crash sau move trước metadata update | Recovery nhận diện tệp trong quarantine |
| Crash trong lúc delete | Retry bằng `deleteIfExists` |
| Symlink trỏ ra ngoài root | Không theo link, không xóa đích |
| Backup retention chưa hết | Giữ object được backup tham chiếu |
| Hai GC worker chạy đồng thời | Khóa/lease ngăn xử lý trùng hoặc xung đột |

Nên có chế độ **dry run** chỉ báo cáo số lượng và dung lượng ứng viên mà không di chuyển hoặc xóa. Trước khi bật xóa thật, so sánh kết quả dry run qua nhiều chu kỳ, kiểm tra log và xác minh root set bằng dữ liệu mẫu.

## 15. Quan sát và vận hành

GC cần có metric để người vận hành biết nó đang dọn đúng và không xóa quá mức:

- Số object được quét, được đánh dấu và không được đánh dấu.
- Số candidate bị loại do còn mới hoặc có lease.
- Số object được chuyển vào quarantine và số object bị xóa vĩnh viễn.
- Tổng byte được giải phóng và dung lượng quarantine còn giữ.
- Số lỗi permission, I/O, atomic move và cleanup.
- Thời gian giữ trung bình trong quarantine.
- Số lần restore hoặc hủy retire do tham chiếu xuất hiện lại.
- Generation/root snapshot được dùng cho mỗi lần chạy GC.

Ghi log theo object ID và transaction/generation ID. Tránh chỉ ghi đường dẫn tuyệt đối vì đường dẫn có thể thay đổi theo môi trường. Không log payload nhạy cảm.

GC nên chạy theo batch có giới hạn để tránh chiếm hết I/O, làm chậm reader/writer hoặc tạo quá nhiều thao tác metadata. Có thể phân vùng theo shard và lưu checkpoint để tiếp tục sau crash. Mỗi batch phải idempotent và có trạng thái rõ ràng.

## 16. Checklist trước khi bật xóa tự động

- Root set đã bao gồm manifest, snapshot, backup, journal, transaction và reader lease chưa?
- Có một nguồn sự thật nhất quán cho generation hoặc metadata tham chiếu không?
- Writer có giao thức pin/lock trong khoảng từ tạo object tới publish reference không?
- GC có chụp root set, mark, recheck và phối hợp writer trước quarantine không?
- Grace period có phù hợp với thời gian transaction và reader tối đa không?
- Tệp được chuyển vào quarantine cùng file store không?
- Tombstone có transaction ID/generation để recovery sau crash không?
- Restore có thể hủy retire hoặc phục hồi object trong retention không?
- GC có tránh theo symbolic link và giới hạn trong trusted root không?
- Có dry run, metric, log và giới hạn batch không?
- Đã kiểm thử crash tại từng ranh giới tombstone/move/delete chưa?
- Đã thử restore backup sau khi GC hoàn tất chưa?

## Kết luận

Quản lý tệp không còn được tham chiếu bắt đầu từ việc xác định đầy đủ root set, không phải từ việc tìm tệp cũ hoặc tệp không có trong manifest hiện tại. Mark-and-sweep giúp xác định object còn reachable; reference counting có thể hỗ trợ nhưng cần đối chiếu vì dễ sai sau crash. Để tránh xóa nhầm khi writer và reader đang hoạt động, cần khóa, generation, pin/lease, grace period và recheck. Quy trình retire qua tombstone và quarantine tạo cơ hội phục hồi trước khi xóa vĩnh viễn. Khi triển khai trong Java, hãy duyệt bằng NIO không theo symbolic link, giữ mọi thao tác trong trusted root, làm GC idempotent và kiểm thử trên đúng file store vận hành.
