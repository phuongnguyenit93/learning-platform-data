# Phân vùng dữ liệu theo thời gian hoặc phạm vi nghiệp vụ

Khi dữ liệu được lưu lâu dài bằng tệp, việc đặt tất cả tệp vào một thư mục duy nhất thường chỉ phù hợp với ứng dụng nhỏ. Khi số bản ghi tăng, ứng dụng cần một cách chia dữ liệu thành các vùng để tìm kiếm, sao lưu, khôi phục, áp dụng chính sách lưu giữ và quản lý đồng thời dễ hơn. Hai chiều phân vùng thường gặp là **thời gian** và **phạm vi nghiệp vụ**; nhiều hệ thống kết hợp cả hai.

Ví dụ, nhật ký có thể được chia theo ngày tạo sự kiện, còn tài liệu có thể được chia theo khách hàng hoặc dự án. Một hệ thống đa khách hàng có thể đặt dữ liệu trong thư mục của từng khách hàng rồi chia tiếp theo năm, tháng và ngày. Cách tổ chức này tạo ra ranh giới vật lý dễ quản lý, nhưng cũng ảnh hưởng đến cách truy vấn, cách xử lý dữ liệu đến muộn và chi phí tạo quá nhiều thư mục hoặc tệp nhỏ.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, `Path` và `Files` được dùng để xây dựng cấu trúc thư mục, ghi bản ghi, quản lý metadata, backup và phục hồi. Partition là một quyết định về tổ chức kho dữ liệu: cần chọn khóa phân vùng ổn định, quy tắc đặt tên có thể tái tạo và cách bảo đảm mọi thành phần của một bản ghi nằm trong đúng vùng.

## 1. Partition giải quyết vấn đề gì?

Giả sử ứng dụng lưu 50 triệu sự kiện vào một thư mục:

```text
data/
  event-00000001.bin
  event-00000002.bin
  event-00000003.bin
  ...
```

Khi số lượng tệp tăng, việc liệt kê, sao lưu, dọn dữ liệu cũ và tìm dữ liệu theo khoảng thời gian hoặc khách hàng trở nên khó kiểm soát. Hệ thống tệp có giới hạn và đặc tính hiệu năng riêng đối với số lượng mục trong một thư mục; một thư mục có hàng triệu mục cũng gây khó cho vận hành và công cụ quản trị.

Partition chia kho thành các vùng có tên và quy tắc xác định:

```text
data/
  events/
    2026/
      12/
        08/
        09/
        10/
```

Ứng dụng có thể tìm vùng dữ liệu theo ngày mà không phải quét toàn bộ kho. Quản trị viên cũng có thể áp dụng chính sách backup hoặc retention theo từng vùng.

Partition có thể giúp:

- Giới hạn số lượng tệp hoặc bản ghi trong một vùng.
- Thu hẹp phạm vi quét khi truy vấn theo thời gian hoặc nghiệp vụ.
- Backup, restore hoặc archive một khoảng dữ liệu cụ thể.
- Xóa dữ liệu hết hạn theo chính sách có kiểm soát.
- Phân phối dữ liệu lên nhiều volume hoặc thiết bị khi kiến trúc yêu cầu.
- Cô lập một phần dữ liệu để sửa chữa hoặc phục hồi mà không cần thao tác toàn kho.

Partition không tự tạo index, không bảo đảm an toàn đồng thời và không làm cho thao tác ghi trở thành nguyên tử. Những trách nhiệm đó vẫn cần được thiết kế riêng.

## 2. Phân vùng theo thời gian

Với time-based partitioning, ứng dụng chọn một mốc thời gian của bản ghi rồi ánh xạ nó thành thư mục hoặc tên tệp. Các mức thường dùng:

| Độ hạt | Ví dụ cấu trúc | Trường hợp phù hợp |
|---|---|---|
| Năm | `events/2026/` | Dữ liệu ít, thời gian lưu dài |
| Tháng | `events/2026/12/` | Log hoặc báo cáo có lượng vừa phải |
| Ngày | `events/2026/12/09/` | Sự kiện phát sinh thường xuyên, truy vấn theo ngày |
| Giờ | `events/2026/12/09/14/` | Luồng dữ liệu lớn, cần giới hạn kích thước vùng |
| Segment theo kích thước | `events/2026/12/09/segment-0007.dat` | Một ngày có thể tạo nhiều tệp lớn |

Độ hạt càng nhỏ thì việc truy vấn và dọn một khoảng thời gian càng chính xác, nhưng số lượng thư mục và metadata filesystem càng lớn. Độ hạt càng lớn thì số thư mục giảm, nhưng một truy vấn nhỏ có thể phải quét nhiều dữ liệu hơn.

### Chọn thời điểm nào để phân vùng?

Một bản ghi có thể có nhiều mốc thời gian:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nghiệp vụ.
- **Ingestion time:** thời điểm ứng dụng nhận dữ liệu.
- **Persistence time:** thời điểm ứng dụng ghi dữ liệu ra tệp.
- **Update time:** thời điểm bản ghi được sửa lần cuối.

Hãy chọn một mốc có ý nghĩa với truy vấn và chính sách lưu giữ. Với nhật ký nghiệp vụ, event time thường phù hợp để truy vấn sự kiện theo ngày xảy ra. Với hàng đợi nhập liệu hoặc nhật ký tiếp nhận, ingestion time có thể hợp lý hơn. Không nên dùng `Files.getLastModifiedTime()` làm khóa phân vùng vì timestamp filesystem có thể thay đổi khi sao chép, restore hoặc cập nhật tệp.

### Dữ liệu đến muộn và ghi lại dữ liệu cũ

Một sự kiện xảy ra ngày 8 nhưng chỉ đến hệ thống ngày 10. Nếu partition theo event time, sự kiện phải được ghi vào vùng ngày 8, dù ứng dụng đang chạy ngày 10. Nếu partition theo ingestion time, nó nằm trong vùng ngày 10. Hai lựa chọn tạo ra hành vi truy vấn và retention khác nhau.

Đối với event time, ứng dụng cần cho phép ghi vào partition cũ trong giới hạn chính sách. Nếu partition cũ đã archive hoặc chỉ đọc, cần quy trình reopen, late-arrival segment hoặc khu vực correction riêng. Không nên âm thầm chuyển dữ liệu đến muộn sang ngày hiện tại nếu điều đó làm sai ý nghĩa thời gian nghiệp vụ.

## 3. Múi giờ và ranh giới ngày

Một ngày lịch không có ý nghĩa duy nhất nếu chưa xác định múi giờ. `2026-12-09` theo UTC có thể khác ngày tại một múi giờ địa phương. Khi phân vùng theo ngày, phải quy định timezone rõ ràng và dùng cùng quy tắc trong writer, reader, báo cáo, retention và backup.

Với hệ thống trao đổi dữ liệu giữa nhiều vùng, UTC thường là lựa chọn đơn giản vì ranh giới ngày ổn định. Nếu nghiệp vụ yêu cầu ngày theo địa phương, hãy dùng một `ZoneId` cụ thể, ví dụ `Asia/Ho_Chi_Minh`, thay vì timezone mặc định của máy.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static LocalDate partitionDate(Instant eventTime, ZoneId partitionZone) {
    return eventTime.atZone(partitionZone).toLocalDate();
}
```

Không nên gọi `ZoneId.systemDefault()` ở nhiều nơi trong logic phân vùng. Cấu hình timezone nên được chọn một lần và truyền vào thành phần lưu trữ. Nếu timezone thay đổi theo cấu hình, dữ liệu cũ vẫn phải được diễn giải theo timezone đã dùng lúc ghi; vì vậy cần lưu timezone hoặc quy tắc partition trong metadata của kho.

Ở những vùng có giờ mùa hè (DST), một ngày địa phương có thể dài 23 hoặc 25 giờ. Dùng `LocalDate` với `ZoneId` giúp Java áp dụng quy tắc lịch của timezone; không nên tự tính ngày bằng cách cộng cố định 24 giờ vào epoch.

## 4. Phân vùng theo phạm vi nghiệp vụ

Business-based partitioning chia dữ liệu theo một khóa nghiệp vụ có ý nghĩa, ví dụ:

- tenant hoặc khách hàng trong hệ thống đa khách hàng;
- dự án, workspace hoặc tổ chức;
- tài khoản, thiết bị hoặc nhóm thiết bị;
- loại dữ liệu hoặc miền nghiệp vụ;
- khu vực vận hành hoặc đơn vị chịu trách nhiệm.

Ví dụ:

```text
data/
  tenants/
    2f1a.../
      records/
      metadata/
    9b73.../
      records/
      metadata/
  projects/
    project-a/
    project-b/
```

Ưu điểm:

- Các thao tác theo khách hàng hoặc dự án chỉ cần truy cập vùng tương ứng.
- Có thể backup, export hoặc xóa dữ liệu của một phạm vi nghiệp vụ.
- Dễ áp dụng giới hạn dung lượng, chính sách retention hoặc quyền vận hành riêng.
- Có thể di chuyển một tenant hoặc project sang volume khác nếu có quy trình manifest và cập nhật vị trí.

Hạn chế:

- Một khách hàng lớn có thể tạo ra partition quá lớn trong khi nhiều khách hàng nhỏ tạo ra rất nhiều partition rỗng hoặc nhỏ.
- Truy vấn tổng hợp toàn hệ thống phải duyệt nhiều vùng hoặc dựa vào index/manifest tổng.
- Nếu khóa nghiệp vụ thay đổi, di chuyển dữ liệu giữa partition có thể phức tạp.
- Tên nghiệp vụ do người dùng nhập có thể chứa ký tự không hợp lệ hoặc gây path traversal.

Khóa phân vùng nên ổn định trong suốt vòng đời dữ liệu. Nếu tên khách hàng đổi, không nên buộc đổi tên thư mục theo tên hiển thị; hãy dùng ID nội bộ bất biến và lưu tên hiển thị trong metadata.

## 5. Kết hợp thời gian và phạm vi nghiệp vụ

Nhiều hệ thống cần cả hai chiều. Ví dụ hệ thống đa tenant lưu sự kiện theo tenant rồi theo ngày:

```text
data/
  tenants/
    <tenant-id>/
      events/
        2026/
          12/
            08/
            09/
            10/
```

Mô hình này giúp truy vấn sự kiện của một tenant trong một khoảng thời gian mà không quét dữ liệu tenant khác. Nó cũng cho phép backup một tenant hoặc archive một khoảng ngày của tenant.

Tuy nhiên, thêm chiều phân vùng làm tăng số lượng thư mục. Nếu có 100.000 tenant và mỗi tenant có một thư mục cho mỗi ngày, số thư mục có thể tăng rất nhanh. Khi đó cần chọn độ hạt phù hợp, dùng segment theo kích thước hoặc chia shard tenant theo một tiền tố ID.

Ví dụ cấu trúc kết hợp có shard:

```text
data/
  tenants/
    2f/
      2f1a7d.../
        events/2026/12/09/
    9b/
      9b73c4.../
        events/2026/12/09/
```

Shard theo tiền tố ID giúp giới hạn số thư mục tenant ở một cấp. Đây là kỹ thuật tổ chức không gian tên; nó không thay thế partition theo thời gian hoặc index truy vấn.

## 6. Chọn partition key

Partition key quyết định dữ liệu sẽ nằm ở đâu. Một khóa tốt cần:

- **Ổn định:** không thay đổi theo tên hiển thị hoặc cấu hình tạm thời.
- **Có thể tái tạo:** reader có thể tính lại đường dẫn từ dữ liệu bản ghi hoặc metadata.
- **Phân phối hợp lý:** tránh dồn toàn bộ dữ liệu vào một partition nóng.
- **Phù hợp truy vấn:** truy vấn thường xuyên nên có thể xác định một số partition nhỏ.
- **An toàn khi dùng làm tên:** không cho dữ liệu đầu vào tùy ý trở thành đường dẫn.
- **Có phiên bản hoặc quy tắc rõ ràng:** thay đổi thuật toán partition cần có kế hoạch di chuyển.

Ví dụ, nếu hầu hết truy vấn tìm dữ liệu theo tenant và khoảng thời gian, khóa kết hợp `(tenantId, eventDate)` có thể hợp lý. Nếu truy vấn chủ yếu theo ngày cho toàn hệ thống, partition theo ngày ở cấp đầu có thể giúp quét nhanh hơn. Thứ tự các cấp thư mục nên phản ánh truy vấn phổ biến và chính sách vận hành.

## 7. Tạo đường dẫn partition bằng Path trong Java

Không nối chuỗi separator thủ công. Hãy dùng `Path.resolve(...)` và các thành phần đã được xác thực. Ví dụ sau dùng Java 17, `Instant` và `ZoneId` để tạo partition theo ngày:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

final class TimePartitionLayout {
    private static final DateTimeFormatter YEAR =
            DateTimeFormatter.ofPattern("uuuu", Locale.ROOT);
    private static final DateTimeFormatter MONTH =
            DateTimeFormatter.ofPattern("MM", Locale.ROOT);
    private static final DateTimeFormatter DAY =
            DateTimeFormatter.ofPattern("dd", Locale.ROOT);

    private final Path root;
    private final ZoneId zone;

    TimePartitionLayout(Path root, ZoneId zone) {
        if (root == null || !root.isAbsolute()) {
            throw new IllegalArgumentException("root phải là đường dẫn tuyệt đối");
        }
        this.root = root.normalize();
        this.zone = Objects.requireNonNull(zone, "zone không được null");
    }

    Path directoryFor(Instant eventTime) {
        LocalDate date = Objects.requireNonNull(eventTime, "eventTime không được null")
                .atZone(zone).toLocalDate();
        Path partition = root.resolve("events")
                .resolve(YEAR.format(date))
                .resolve(MONTH.format(date))
                .resolve(DAY.format(date))
                .normalize();

        if (!partition.startsWith(root)) {
            throw new SecurityException("Partition nằm ngoài storage root");
        }
        return partition;
    }

    Path createDirectoryFor(Instant eventTime) throws IOException {
        Path partition = directoryFor(eventTime);
        Files.createDirectories(partition);
        if (!Files.isDirectory(partition)) {
            throw new IOException("Partition không phải thư mục: " + partition);
        }
        return partition;
    }
}
```

Lớp nhận một root tuyệt đối và một timezone tường minh. `directoryFor(...)` chỉ tính đường dẫn; `createDirectoryFor(...)` mới thực hiện I/O để tạo thư mục. Tách hai trách nhiệm giúp kiểm thử quy tắc partition mà không cần tạo thư mục thật.

`normalize()` chỉ chuẩn hóa cú pháp. Nếu thư mục con có thể bị tác nhân không tin cậy thay bằng symbolic link trỏ ra ngoài root, kiểm tra `startsWith` chưa đủ. Hãy giới hạn quyền ghi trên storage root và xác minh đường dẫn thực theo chính sách triển khai; trong môi trường có đối thủ thay đổi thư mục đồng thời, cần API thao tác tương đối theo thư mục và xử lý TOCTOU phù hợp.

## 8. Tạo partition kết hợp tenant và thời gian

ID tenant nên là ID nội bộ có định dạng được kiểm soát, ví dụ UUID. Không dùng trực tiếp tên khách hàng, email hoặc chuỗi do người dùng nhập làm thành phần thư mục.

```java
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

static Path tenantDayPartition(
        Path root,
        UUID tenantId,
        Instant eventTime,
        ZoneId zone) {

    if (root == null || !root.isAbsolute()) {
        throw new IllegalArgumentException("root phải tuyệt đối");
    }
    Objects.requireNonNull(tenantId, "tenantId không được null");
    Objects.requireNonNull(eventTime, "eventTime không được null");
    Objects.requireNonNull(zone, "zone không được null");

    LocalDate date = eventTime.atZone(zone).toLocalDate();
    String year = DateTimeFormatter.ofPattern("uuuu", Locale.ROOT).format(date);
    String month = DateTimeFormatter.ofPattern("MM", Locale.ROOT).format(date);
    String day = DateTimeFormatter.ofPattern("dd", Locale.ROOT).format(date);

    Path normalizedRoot = root.normalize();
    Path partition = normalizedRoot.resolve("tenants")
            .resolve(tenantId.toString())
            .resolve("events")
            .resolve(year)
            .resolve(month)
            .resolve(day)
            .normalize();

    if (!partition.startsWith(normalizedRoot)) {
        throw new SecurityException("Partition nằm ngoài storage root");
    }
    return partition;
}
```

UUID được chuyển thành chuỗi chuẩn có tập ký tự an toàn cho tên thư mục thông dụng. Nếu dùng ID khác, hãy xác thực theo định dạng cụ thể trước khi gọi `resolve`. Không nên dùng `Path.of(userInput)` như một thành phần con mà không kiểm tra nó có phải đường dẫn tuyệt đối hoặc chứa `..` hay không.

## 9. Từ partition đến tệp dữ liệu và metadata

Partition xác định vùng chứa, còn tên tệp xác định một segment hoặc một đối tượng trong vùng đó. Không nhất thiết tạo một tệp cho mỗi sự kiện; hàng triệu tệp nhỏ có thể làm tăng metadata và chi phí quản lý. Với log append-only, có thể gom nhiều bản ghi vào các segment theo ngày hoặc theo kích thước:

```text
data/
  tenants/
    <tenant-id>/
      events/2026/12/09/
        segment-000001.dat
        segment-000002.dat
        segment-000003.dat
        segment-000003.meta
```

Tệp segment chứa nhiều bản ghi theo một framing đã định nghĩa, chẳng hạn length prefix hoặc delimiter. Metadata có thể lưu generation, khoảng sequence, checksum, số bản ghi và thời điểm bắt đầu/kết thúc. Tên segment nên ổn định và không tái sử dụng sau khi đã công bố.

Khi tạo segment mới, nên ghi vào tệp tạm trong cùng partition, hoàn tất payload và metadata, đồng bộ theo yêu cầu durability, rồi công bố qua rename/manifest/commit marker. `ATOMIC_MOVE` áp dụng cho một thao tác move đơn lẻ nếu provider hỗ trợ; nó không biến việc cập nhật segment, sidecar và manifest thành một giao dịch nhiều tệp.

## 10. Truy vấn dữ liệu qua nhiều partition

Partition giúp định vị dữ liệu khi truy vấn có chứa partition key. Ví dụ:

- Truy vấn tenant A trong ngày 9: xác định một thư mục tenant/ngày.
- Truy vấn toàn hệ thống trong tháng 12: duyệt các tenant hoặc dùng manifest tổng để tìm segment thuộc tháng đó.
- Truy vấn một khách hàng trong 90 ngày: tính danh sách partition ngày hoặc tháng nằm trong khoảng thời gian.

Truy vấn không chứa partition key có thể phải quét nhiều hoặc toàn bộ kho. Nếu đây là truy vấn quan trọng, cân nhắc một index riêng hoặc thay đổi thứ tự partition để phù hợp hơn.

Không nên chỉ dùng `Files.list(root)` rồi giả định thứ tự kết quả là thứ tự thời gian. Thứ tự liệt kê không được bảo đảm theo thứ tự nghiệp vụ. Reader phải phân tích tên partition hoặc đọc manifest và sắp xếp theo khóa đã định nghĩa.

Một manifest có thể lưu danh sách segment:

```json
{
  "partition": "tenant/2f1a7d/events/2026/12/09",
  "generation": 17,
  "segments": [
    {"name": "segment-000001.dat", "firstSequence": 1, "lastSequence": 500},
    {"name": "segment-000002.dat", "firstSequence": 501, "lastSequence": 900}
  ]
}
```

Manifest cần được cập nhật theo một quy trình commit nhất quán với segment. Nếu manifest chỉ là index dẫn xuất, hãy có khả năng rebuild bằng cách quét segment đã commit. Nếu manifest là nguồn duy nhất để tìm dữ liệu, phải backup và xác minh nó như dữ liệu quan trọng.

## 11. Retention và archive theo partition

Partition theo thời gian hỗ trợ retention rõ ràng: ví dụ giữ dữ liệu nóng 90 ngày, sau đó chuyển các partition cũ sang archive. Tuy nhiên, trước khi xóa một partition, ứng dụng cần xác minh:

1. Partition đã qua thời hạn lưu giữ theo timezone và mốc thời gian được quy định.
2. Không còn writer đang ghi hoặc reader đang sử dụng segment trong partition.
3. Backup hoặc archive cần thiết đã hoàn tất và được xác minh.
4. Manifest/index đã được cập nhật hoặc có thể tái tạo.
5. Việc xóa không làm mất dữ liệu thuộc một tenant hoặc phạm vi nghiệp vụ khác.

Với dữ liệu đến muộn, retention phải xét chính sách cho phép nhận dữ liệu cũ sau thời hạn hay không. Một sự kiện có event time rất cũ nhưng mới được tiếp nhận có thể rơi vào partition đã archive. Cần quy định từ chối, đưa vào late-data area hoặc reopen partition.

Không nên xóa thư mục chỉ dựa vào tên ngày nếu đồng hồ hệ thống, timezone hoặc quy tắc partition đã thay đổi. Hãy xác định ngày từ quy tắc lưu trữ và metadata của partition.

## 12. Backup và restore theo vùng

Partition tạo ranh giới thuận tiện cho backup từng khoảng thời gian hoặc từng tenant. Nhưng một backup chỉ hợp lệ khi dữ liệu, metadata, manifest và index thuộc cùng một snapshot logic.

Các nguyên tắc:

- Chỉ backup segment đã commit hoặc dùng snapshot nhất quán do filesystem/storage hỗ trợ.
- Ghi nhận partition key, generation, số lượng segment và checksum trong backup catalog.
- Nếu backup một tenant, kiểm tra mọi metadata và manifest tham chiếu đều nằm trong phạm vi cần sao lưu.
- Khi restore, xác minh checksum và generation trước khi công bố dữ liệu vào storage root đang hoạt động.
- Kiểm thử restore định kỳ vào một thư mục riêng; không chỉ xác nhận tệp backup tồn tại.
- Nếu di chuyển partition sang volume khác, cập nhật manifest hoặc registry vị trí theo một giao thức có thể khôi phục.

Với mô hình kết hợp tenant/thời gian, hãy quyết định backup theo tenant, theo khoảng ngày hay theo snapshot toàn kho. Cần đảm bảo một manifest tổng không còn trỏ đến segment đã xóa hoặc chưa restore.

## 13. Quản lý đồng thời trong một partition

Nhiều writer có thể cùng ghi vào một partition nóng, ví dụ tenant lớn hoặc ngày hiện tại. Nếu tất cả cùng append vào một segment mà không phối hợp, bản ghi có thể xen kẽ hoặc index bị sai.

Một số cách tổ chức:

- **Single writer theo partition:** một thành phần nhận các yêu cầu và tuần tự hóa việc ghi vào segment.
- **Nhiều segment theo writer hoặc shard:** mỗi writer ghi vào segment riêng; một bước hợp nhất hoặc manifest tổng hợp chúng.
- **Khóa liên tiến trình:** các writer lấy khóa trước khi cấp sequence, ghi frame và cập nhật manifest.
- **Segment bất biến:** sau khi đóng và commit, segment chỉ đọc; writer chuyển sang segment mới.

`FileLock` có thể hỗ trợ phối hợp giữa tiến trình nhưng không tự tạo transaction cho nhiều tệp. Cần quy định khóa bảo vệ những thao tác nào, cách xử lý tiến trình chết và cách reader xác định segment đã hoàn tất. Nếu partition key có phân bố lệch, một tenant có thể trở thành hotspot; khi đó cần shard hoặc tách segment theo luồng ghi.

## 14. Thay đổi quy tắc partition và di chuyển dữ liệu

Khi ứng dụng đổi từ partition theo tháng sang ngày, đổi timezone hoặc thêm chiều tenant, đường dẫn của dữ liệu cũ sẽ khác. Không nên chỉ đổi hàm tạo `Path` rồi kỳ vọng reader tìm thấy dữ liệu cũ.

Một kế hoạch migration cần:

1. Ghi nhận phiên bản layout trong manifest của kho.
2. Xác định mapping từ partition cũ sang partition mới.
3. Di chuyển hoặc sao chép dữ liệu theo từng vùng, xác minh checksum sau mỗi vùng.
4. Cập nhật index/manifest theo generation và giữ khả năng quay lại trong thời gian chuyển đổi.
5. Hỗ trợ reader nhận biết cả layout cũ và mới trong giai đoạn migration nếu cần.
6. Chỉ xóa dữ liệu cũ sau khi đã xác minh restore và hoàn tất chuyển đổi.

Không nên dùng tên thư mục làm phiên bản layout ngầm định. Hãy lưu version rõ ràng để ứng dụng biết cách tìm và diễn giải dữ liệu.

## 15. Kiểm thử partition

Các trường hợp kiểm thử nên bao gồm:

1. Hai bản ghi cùng ngày phải được ánh xạ vào cùng partition theo timezone đã chọn.
2. Bản ghi ở hai phía ranh giới ngày phải vào hai partition đúng.
3. Cùng một `Instant` với hai timezone khác nhau có thể cho ngày partition khác nhau; xác minh đây là hành vi có chủ ý.
4. Thời điểm gần chuyển DST nếu dùng timezone có DST.
5. Dữ liệu đến muộn phải đi vào partition theo event time hoặc ingestion time đúng hợp đồng.
6. Tenant ID không hợp lệ, rỗng hoặc chứa path traversal phải bị từ chối.
7. Root tương đối phải bị từ chối nếu storage layout yêu cầu root tuyệt đối.
8. Thư mục partition đã tồn tại, chưa tồn tại hoặc là một tệp thông thường.
9. Một partition nóng có nhiều writer và segment được commit đồng thời.
10. Manifest thiếu, lỗi thời hoặc trỏ đến segment không tồn tại.
11. Retention không xóa partition còn reader/writer sử dụng.
12. Backup và restore một tenant hoặc một khoảng thời gian, sau đó xác minh checksum.
13. Migration layout cũ sang layout mới và khả năng đọc lại dữ liệu.

Trong unit test, dùng thư mục tạm và timezone được truyền tường minh. Không dựa vào timezone mặc định hoặc ngày hiện tại của máy vì kết quả sẽ thay đổi theo môi trường và thời điểm chạy test.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chọn độ hạt quá nhỏ | Quá nhiều thư mục và tệp nhỏ | Đo số bản ghi/segment mỗi vùng rồi chọn ngày, tháng hoặc giờ phù hợp |
| Chọn độ hạt quá lớn | Truy vấn và retention phải quét nhiều dữ liệu | Thu hẹp partition hoặc bổ sung index |
| Dùng timezone mặc định của máy | Cùng sự kiện có thể vào partition khác nhau giữa môi trường | Cấu hình `ZoneId` rõ ràng |
| Dùng persistence time khi nghiệp vụ cần event time | Báo cáo theo thời điểm sự kiện bị sai | Chọn đúng timestamp làm partition key |
| Dùng tên khách hàng làm thư mục | Đổi tên gây migration và có nguy cơ path traversal | Dùng ID nội bộ ổn định |
| Tạo một tệp cho mỗi sự kiện | Tăng metadata và chi phí filesystem | Gom bản ghi vào segment có framing |
| Không xử lý late-arriving data | Dữ liệu bị ghi sai ngày hoặc bị từ chối âm thầm | Định nghĩa late-data policy |
| Xóa partition khi còn reader/writer | Mất dữ liệu hoặc lỗi truy cập | Dùng khóa, lease hoặc trạng thái archive rõ ràng |
| Backup dữ liệu và manifest ở hai thời điểm khác nhau | Snapshot không nhất quán | Backup generation đã commit hoặc snapshot nhất quán |
| Đổi layout mà không versioning | Reader không tìm thấy dữ liệu cũ | Lưu layout version và migration plan |

## 17. Checklist thiết kế

- [ ] Xác định truy vấn phổ biến và chọn partition key theo nhu cầu đó.
- [ ] Chọn time-based, business-based hoặc hybrid partitioning.
- [ ] Quy định event time, ingestion time hay persistence time là mốc phân vùng.
- [ ] Chọn timezone rõ ràng; không dựa vào timezone mặc định.
- [ ] Chọn độ hạt phù hợp với số lượng bản ghi, kích thước segment và giới hạn filesystem.
- [ ] Dùng ID nghiệp vụ ổn định, an toàn làm tên thư mục.
- [ ] Dùng `Path.resolve(...)`, xác minh đường dẫn nằm dưới storage root.
- [ ] Có chính sách late-arriving data và partition đã archive.
- [ ] Gom bản ghi vào segment nếu số lượng tệp nhỏ sẽ quá lớn.
- [ ] Version hóa layout và manifest.
- [ ] Thiết kế single-writer, khóa hoặc segment bất biến cho partition nóng.
- [ ] Backup/restore dữ liệu cùng metadata từ một snapshot logic.
- [ ] Chỉ xóa partition sau khi retention, backup và trạng thái reader/writer được xác minh.
- [ ] Kiểm thử ranh giới thời gian, timezone, path validation, concurrency và migration.

## 18. Tự kiểm tra

1. Partition giúp giải quyết những vấn đề vận hành nào khi số lượng tệp tăng lớn?
2. Khi nào nên phân vùng theo event time và khi nào nên dùng ingestion time?
3. Vì sao phải chọn timezone tường minh khi tạo partition theo ngày?
4. Lợi ích và chi phí của mô hình kết hợp tenant và ngày là gì?
5. Vì sao không nên dùng tên khách hàng do người dùng nhập làm tên thư mục?
6. Partition có thay thế index hoặc khóa liên tiến trình không? Giải thích.
7. Cần làm gì để backup một partition cùng manifest và metadata nhất quán?
8. Khi đổi từ partition theo tháng sang ngày, vì sao cần layout version và migration plan?

Phân vùng theo thời gian giúp giới hạn phạm vi truy vấn, archive và retention; phân vùng theo phạm vi nghiệp vụ giúp quản lý dữ liệu theo tenant, dự án hoặc đối tượng chịu trách nhiệm. Mô hình kết hợp có thể phục vụ tốt truy vấn thực tế nhưng làm tăng số lượng thư mục và yêu cầu phối hợp chặt chẽ hơn. Một thiết kế bền vững cần partition key ổn định, timezone rõ ràng, tên thư mục an toàn, manifest có phiên bản và quy trình backup, migration, recovery có thể kiểm thử.
