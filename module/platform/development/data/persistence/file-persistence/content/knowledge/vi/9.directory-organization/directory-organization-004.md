# Đặt tên tệp dữ liệu, tệp tạm, tệp khóa và tệp chỉ mục

Trong một ứng dụng lưu trữ bằng tệp, tên tệp là một phần của giao thức vận hành. Ứng dụng cần phân biệt tệp dữ liệu chính, journal, snapshot, bản tạm đang ghi, tệp khóa liên tiến trình và chỉ mục có thể dựng lại. Nếu các loại tệp dùng tên tùy tiện hoặc cùng một quy ước không rõ ràng, ứng dụng dễ ghi đè nhầm dữ liệu, đọc nhầm phiên bản, xóa nhầm tệp đang được sử dụng hoặc không biết phải phục hồi từ đâu sau sự cố.

Một quy ước tên tốt phải giúp trả lời được: tệp thuộc đối tượng nào, chứa loại dữ liệu gì, thuộc định dạng và generation nào, có phải tệp hoàn chỉnh đã công bố hay chỉ là artefact tạm thời. Quy ước này cần nhất quán giữa mọi tiến trình, an toàn với filesystem mục tiêu, có thể kiểm tra bằng code và hỗ trợ cleanup mà không làm mất dữ liệu còn cần thiết.

## 1. Bắt đầu từ vai trò của từng loại tệp

Không nên chọn tên trước khi xác định vòng đời và vai trò dữ liệu. Trong một hệ thống ví dụ quản lý tài khoản, thư mục có thể chứa:

| Loại tệp | Vai trò | Có phải nguồn sự thật? | Có thể dựng lại? |
|---|---|---:|---:|
| Journal | Lưu các thay đổi đã commit theo thứ tự. | Có, nếu được chọn làm nguồn sự thật. | Không nên phụ thuộc vào bản dựng lại khác. |
| Snapshot | Lưu trạng thái tại một sequence/checkpoint để khởi động nhanh. | Thường không; là checkpoint của journal. | Có thể dựng lại từ journal. |
| Data segment | Lưu dữ liệu bất biến hoặc một partition dữ liệu. | Tùy thiết kế. | Tùy nguồn dữ liệu. |
| Manifest | Công bố generation và tập tệp thuộc một phiên bản nhất quán. | Là điểm công bố phiên bản hiện hành. | Có thể tạo lại chỉ khi biết chắc generation hợp lệ. |
| Temporary file | Chứa nội dung đang được tạo trước khi publish. | Không. | Có thể xóa nếu xác minh không còn được sử dụng. |
| Lock file | Cung cấp một đối tượng ổn định để các tiến trình khóa chung. | Không chứa trạng thái nghiệp vụ. | Không nên xóa khi ứng dụng đang chạy. |
| Index | Ánh xạ khóa tra cứu tới vị trí hoặc ID dữ liệu. | Thường không. | Thường có thể dựng lại. |
| Backup | Bản sao phục hồi tại một thời điểm/generation. | Bản sao dự phòng. | Không thay thế việc kiểm chứng restore. |

Phân loại này quyết định cách đặt tên, quyền ghi, quy tắc thay thế và chính sách dọn dẹp. Ví dụ, snapshot có thể thay thế bằng generation mới; journal thường append; index có thể bị xóa và dựng lại; lock file cần giữ nguyên đường dẫn trong suốt thời gian các tiến trình phối hợp.

## 2. Một cấu trúc thư mục có thể nhận diện bằng mắt

Ví dụ layout cho một ứng dụng lưu trữ theo tài khoản:

```text
store/
  accounts/
    2f/
      account-2f8a....dat
      account-2f8a....journal
      account-2f8a....snapshot-0000000042.snap
      account-2f8a....index-v3.idx
      account-2f8a....lock
  manifests/
    accounts.current
  tmp/
    account-2f8a....snapshot-0000000043.<random>.tmp
  backup/
    generation-0000000042/
      manifest.json
      ...
```

Đây chỉ là một ví dụ. Ứng dụng nhỏ có thể không cần chia shard hoặc tách thư mục `tmp`; ứng dụng lớn có thể chia theo tenant, partition hoặc hash prefix. Điều quan trọng là mọi tiến trình dùng cùng một phép ánh xạ ID sang đường dẫn và cùng một quy tắc phân loại file.

### 2.1. Tách theo loại dữ liệu hay theo đối tượng?

Hai cách tổ chức thường gặp:

**Theo đối tượng:** mọi tệp liên quan đến một account nằm gần nhau. Cách này thuận tiện khi đọc, backup hoặc khóa một đối tượng. Nhược điểm là thư mục có thể có rất nhiều file nếu số đối tượng lớn.

**Theo loại dữ liệu:** journal, snapshot, index và lock nằm ở các thư mục riêng. Cách này thuận tiện áp dụng quyền, quota, cleanup và giám sát theo loại. Đổi lại, thao tác một đối tượng phải truy cập nhiều thư mục.

Có thể kết hợp cả hai: shard theo hash ID, sau đó đặt các file theo loại trong thư mục shard. Tránh tạo một thư mục chứa hàng triệu entry nếu filesystem và công cụ vận hành không được thiết kế cho quy mô đó.

### 2.2. Đặt tên thư mục có ý nghĩa ổn định

Tên thư mục nên phản ánh partition hoặc loại dữ liệu ổn định, ví dụ `accounts`, `journals`, `snapshots`, `indexes`, `locks`, `tmp` và `backup`. Không nên dùng tên phụ thuộc ngôn ngữ giao diện hoặc tên người dùng có thể đổi làm thành phần gốc của storage path.

Nếu cần chia shard, dùng một phép ánh xạ ổn định như hai ký tự đầu của hash ID. Không dùng `String.hashCode()` làm định danh shard lâu dài nếu hợp đồng lưu trữ đòi hỏi ổn định qua các phiên bản hoặc thuật toán có thể thay đổi. Hãy định nghĩa thuật toán hash, encoding đầu vào và số shard trong schema hoặc cấu hình có version.

## 3. Quy ước tên cho tệp dữ liệu chính

Tên dữ liệu chính nên được tạo từ ID ổn định của đối tượng, loại dữ liệu và phần mở rộng mô tả format. Ví dụ:

```text
account-<storage-id>.dat
account-<storage-id>.journal
account-<storage-id>.snapshot-<sequence>.snap
```

Một quy ước có thể gồm các thành phần:

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Prefix loại đối tượng | Giúp nhận diện domain. | `account-`, `order-`. |
| Storage ID | Xác định đối tượng ổn định, không phụ thuộc tên hiển thị. | UUID hoặc ID ngẫu nhiên. |
| Vai trò | Phân biệt dữ liệu chính, journal, snapshot, index. | `.journal`, `.snap`, `.idx`. |
| Generation/sequence | Phân biệt phiên bản bất biến. | `snapshot-0000000042`. |
| Format version | Chọn parser phù hợp. | Header version hoặc suffix `-v3`. |
| Extension | Gợi ý loại nội dung cho công cụ vận hành. | `.dat`, `.json`, `.idx`. |

Không cần nhồi tất cả metadata vào tên tệp. Những thông tin ảnh hưởng đến cách parse và tính nhất quán nên được lưu trong header hoặc manifest. Tên tệp giúp tìm và phân loại; header/manifest xác nhận nội dung thực sự là gì.

### 3.1. Dùng ID thay vì tên hiển thị

Tên hiển thị có thể chứa dấu cách, Unicode, dấu phân cách, chữ hoa/thường hoặc thay đổi theo thời gian. Nếu dùng trực tiếp làm tên vật lý, ứng dụng phải giải quyết collision, normalization, ký tự không portable và path traversal.

Một cách ổn định hơn:

- Sinh `storageId` khi tạo đối tượng.
- Dùng `storageId` làm tên vật lý.
- Lưu tên hiển thị trong nội dung hoặc metadata.
- Dùng index để ánh xạ tên nghiệp vụ sang `storageId` nếu cần tìm theo tên.

Nếu ID có thể chứa ký tự không an toàn, mã hóa hoặc ánh xạ nó sang một dạng filename-safe. Với ID do hệ thống sinh, có thể dùng UUID dạng hex/hyphen; với ID bên ngoài, cân nhắc hash có namespace hoặc encoding URL-safe, đồng thời giữ ID gốc trong metadata để xác minh.

Không đưa email, số điện thoại, tên khách hàng hoặc bí mật vào tên tệp nếu không cần thiết. Tên file thường xuất hiện trong log, bản backup, màn hình quản trị và thông báo lỗi; dùng ID ngẫu nhiên giảm rò rỉ thông tin cá nhân.

### 3.2. Không tái sử dụng ID đã xóa

Nếu một đối tượng bị xóa rồi một đối tượng mới nhận lại cùng ID vật lý, file journal, snapshot hoặc backup cũ có thể bị gắn nhầm với đối tượng mới. Nếu nghiệp vụ cho phép tái sử dụng ID, cần thêm generation/epoch hoặc tombstone để phân biệt vòng đời. Tốt hơn là dùng ID không tái sử dụng trong phạm vi lưu trữ.

## 4. Quy ước tên cho tệp tạm

Tệp tạm là nội dung chưa được công bố. Nó thường xuất hiện trong quy trình ghi snapshot hoặc manifest:

1. Tạo tên tạm duy nhất trong cùng thư mục hoặc cùng filesystem với đích.
2. Ghi toàn bộ nội dung.
3. Đồng bộ nội dung bằng `FileChannel.force(true)` theo hợp đồng durability.
4. Kiểm tra checksum hoặc đọc lại nếu giao thức yêu cầu.
5. Đổi tên sang tên generation chính thức bằng `ATOMIC_MOVE` nếu được hỗ trợ.
6. Cập nhật manifest/metadata công bố phiên bản.

Ví dụ tên:

```text
snapshot-0000000043.8d0f4c...tmp
manifest.current.2a9b...tmp
index-v3.4d11...tmp
```

### 4.1. Tên tạm phải duy nhất

Không dùng một tên cố định như `snapshot.tmp` nếu nhiều thread hoặc process có thể cùng ghi. Hai writer có thể cùng mở, truncate hoặc ghi đè file của nhau.

Trong Java, `Files.createTempFile` tạo file tạm với tên duy nhất trong thư mục được chọn:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path createSnapshotTemp(Path target) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    String prefix = target.getFileName().toString() + ".";
    return Files.createTempFile(parent, prefix, ".tmp");
}
```

Nếu cần kiểm soát quyền truy cập hoặc thuộc tính file khi tạo, dùng overload nhận `FileAttribute<?>...` và thiết lập quyền phù hợp với nền tảng. Không tạo file tạm ở thư mục hệ thống tạm nếu sau đó cần atomic move sang filesystem khác: thao tác move liên filesystem thường không thể atomic.

### 4.2. Tệp tạm nên nằm cùng filesystem với đích

Atomic move thường yêu cầu nguồn và đích nằm trên cùng filesystem/provider hỗ trợ. Vì vậy, cách đơn giản là tạo tệp tạm ngay trong thư mục cha của tệp đích:

```java
Path parent = target.toAbsolutePath().getParent();
Path temp = Files.createTempFile(parent, target.getFileName() + ".", ".tmp");
```

Sau khi ghi và force:

```java
import java.nio.file.StandardCopyOption;

Files.move(temp, target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
```

Provider có thể ném `AtomicMoveNotSupportedException`. Hãy xác định chính sách rõ ràng khi không hỗ trợ atomic move. Không âm thầm thay bằng copy/delete rồi tuyên bố snapshot được publish nguyên tử. Cũng cần kiểm tra ngữ nghĩa replace khi dùng `ATOMIC_MOVE`: hành vi nếu đích tồn tại có thể phụ thuộc provider.

### 4.3. Tên tạm không phải trạng thái commit

Đuôi `.tmp` chỉ là quy ước đặt tên. Không được kết luận một file hợp lệ chỉ vì tên không còn `.tmp`, hoặc file vô dụng chỉ vì có `.tmp`. Điểm commit phải được định nghĩa bởi giao thức publish: rename, manifest, generation hoặc record commit đã đồng bộ.

Nếu dùng manifest làm điểm công bố, tệp dữ liệu có thể đã tồn tại nhưng chưa được manifest tham chiếu. Reader phải bỏ qua generation chưa công bố. Khi khởi động lại, ứng dụng có thể kiểm tra các file tạm và generation mồ côi rồi dọn theo chính sách.

## 5. Quy ước tên cho lock file

Lock file giúp nhiều tiến trình phối hợp khi cập nhật cùng dữ liệu. Một đường dẫn lock phải ổn định trong suốt thời gian các tiến trình có thể cùng truy cập. Ví dụ:

```text
locks/account-<storage-id>.lock
```

Hoặc đặt cạnh dữ liệu:

```text
account-<storage-id>.lock
```

Chọn một vị trí duy nhất và đảm bảo mọi writer dùng đúng cùng một đường dẫn sau khi chuẩn hóa root và ID.

### 5.1. Lock file là điểm khóa ổn định, không phải cờ đang khóa

Một lỗi phổ biến là tạo file `.lock` khi bắt đầu thao tác rồi xóa file khi kết thúc. Nếu process A đang giữ lock trên file và xóa đường dẫn, process B có thể tạo một file mới cùng tên rồi khóa inode/file object khác. Khi đó A và B tưởng rằng đã khóa cùng tài nguyên nhưng thực tế đang giữ hai đối tượng khác nhau.

Với `FileLock`, thường nên giữ lock file tồn tại ổn định và chỉ mở/khóa nó. File có thể có kích thước 0 byte; sự tồn tại của file không có nghĩa tài nguyên đang bị khóa. Trạng thái khóa do hệ điều hành/provider quản lý trên đối tượng file đang mở.

Không xóa hoặc thay thế lock file trong khi ứng dụng đang chạy. Việc giải phóng khóa diễn ra khi `FileLock.release()` hoặc channel đóng; nếu process chết, hệ điều hành thường giải phóng khóa, còn file tên `.lock` vẫn có thể còn lại. Đây là trạng thái bình thường, không phải stale lock cần xóa.

### 5.2. Ví dụ khóa bằng FileChannel

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withProcessLock(Path lockPath, IoAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
```

Ví dụ trên dùng khóa độc quyền blocking. Nếu cần thử khóa không chờ, có thể dùng `tryLock()` và xử lý kết quả `null`. Trong cùng JVM, yêu cầu vùng khóa chồng lấn có thể ném `OverlappingFileLockException`; do đó ứng dụng nhiều thread có thể cần thêm khóa trong tiến trình, chẳng hạn `ReentrantLock`, trước khi xin `FileLock`.

`FileLock` là khóa phối hợp (advisory) trên nhiều hệ thống: mọi tiến trình ghi cùng dữ liệu phải tuân thủ cùng giao thức. Không nên giả định khóa có cùng ngữ nghĩa trên mọi network filesystem, container volume hoặc provider. Hãy kiểm thử trên môi trường triển khai thực tế.

### 5.3. Tên lock phải khớp đúng phạm vi khóa

Nếu khóa theo tài khoản, tên lock nên được tạo từ storage ID tài khoản. Nếu cập nhật manifest toàn kho, cần một lock riêng cho manifest, ví dụ `locks/store-manifest.lock`. Không dùng một lock chung cho mọi thao tác nếu điều đó làm giảm khả năng song song không cần thiết; cũng không chia nhỏ khóa đến mức một giao dịch cập nhật nhiều tệp không còn được bảo vệ như một đơn vị.

Quy tắc ánh xạ resource sang lock path phải là một-một theo phạm vi khóa. Hai ID khác nhau không được vô tình chuẩn hóa thành cùng tên lock; hai cách viết của cùng ID cũng không được tạo ra hai lock khác nhau.

## 6. Quy ước tên cho index file

Index là dữ liệu hỗ trợ tra cứu nhanh, ví dụ ánh xạ transaction ID sang offset trong journal hoặc account key sang storage ID. Index thường là dữ liệu dẫn xuất; journal hoặc data segment mới là nguồn sự thật.

Tên index nên thể hiện:

- Đối tượng hoặc partition mà index phục vụ.
- Loại khóa được lập chỉ mục.
- Version của cấu trúc index.
- Generation/checkpoint mà index tương ứng.

Ví dụ:

```text
account-<id>.transaction-index-v2.idx
account-<id>.name-index-v1.idx
partition-03.order-index-v4.idx
```

Nếu index phụ thuộc vào journal đến sequence 42, metadata bên trong index hoặc manifest cần ghi checkpoint 42. Không chỉ dựa vào tên file để xác định tính tương thích; header cần có magic, format version, source generation/checkpoint và checksum.

### 6.1. Index phải chỉ rõ nguồn dữ liệu

Giả sử journal đã phát triển đến sequence 120 nhưng index mới chỉ được xây dựng đến sequence 100. Ứng dụng có thể:

- Dùng index tại sequence 100 rồi replay journal từ 101 đến 120 để dựng index mới.
- Dựng lại toàn bộ index từ journal nếu chi phí chấp nhận được.
- Từ chối index nếu checkpoint không khớp và không thể replay an toàn.

Không được dùng index cũ như thể nó phản ánh dữ liệu mới nhất. Index stale có thể trả về sai offset, bỏ sót record hoặc dẫn tới đọc nhầm dữ liệu.

### 6.2. Publish index theo generation

Một cách an toàn là ghi index generation bất biến:

```text
transaction-index-v2-gen-0000000042.idx
transaction-index-v2-gen-0000000043.idx
```

Sau khi ghi và kiểm tra index generation mới, manifest tham chiếu generation đó. Reader chỉ mở index được manifest hiện hành chỉ định. Index cũ được giữ lại cho đến khi không còn reader cần nó và chính sách retention cho phép xóa.

Nếu index hỏng, có thể dựng lại từ journal/data source. Khi tạo lại, ghi vào tệp tạm, force, publish và cập nhật manifest theo cùng giao thức. Không ghi đè index đang được reader sử dụng nếu filesystem hoặc thiết kế không bảo đảm reader thấy một phiên bản nhất quán.

## 7. Manifest và generation: tên tệp không thay thế metadata

Khi nhiều file tạo thành một snapshot nhất quán, manifest mô tả generation đã công bố. Ví dụ:

```json
{
  "generation": 43,
  "formatVersion": 2,
  "checkpointSequence": 120,
  "files": [
    {
      "name": "account-2f8a.snapshot-0000000120.snap",
      "length": 8192,
      "sha256": "..."
    },
    {
      "name": "transaction-index-v2-gen-0000000043.idx",
      "length": 4096,
      "sha256": "..."
    }
  ]
}
```

Tên generation giúp người vận hành nhận diện nhanh. Manifest mới là nơi xác định chính xác tập file, kích thước, checksum, format version và checkpoint được công bố cùng nhau.

Tên manifest hiện hành nên ổn định, ví dụ `manifest.current`; khi thay đổi, ghi `manifest.current.<random>.tmp`, force, rồi atomic move thay thế manifest. Nếu cần giữ lịch sử, có thể lưu thêm manifest bất biến `manifest-gen-0000000043.json` và để một pointer nhỏ xác định generation hiện hành.

Không suy ra generation hiện hành bằng cách chọn file có tên lớn nhất nếu quy trình publish có thể thất bại giữa chừng. File generation lớn nhất có thể là file tạm hoặc generation chưa được commit. Manifest/pointer là nguồn xác định phiên bản đã công bố.

## 8. Extension và header format

Extension như `.dat`, `.journal`, `.snap`, `.idx`, `.lock` hoặc `.tmp` giúp người vận hành phân loại file, nhưng không đủ để xác thực nội dung. Một file tên `.idx` có thể bị ghi sai byte hoặc bị đổi nhầm tên.

Các file dữ liệu nên có header hoặc metadata xác nhận:

```text
magic | formatVersion | flags | generation | payloadLength
```

Khi mở file, kiểm tra magic, version, length và checksum trước khi dùng nội dung. Nếu format version không hỗ trợ, báo lỗi tương thích thay vì thử parse bằng format gần giống.

Không đổi extension để “nâng cấp” định dạng nếu không có migration và quy tắc tương thích. Nếu schema đổi không tương thích, hãy tạo generation mới hoặc suffix version mới, cập nhật manifest rồi mới dọn phiên bản cũ theo retention.

## 9. Tạo tên tệp an toàn trong Java

Không nối chuỗi tùy tiện từ dữ liệu đầu vào. Tên vật lý nên được sinh từ thành phần đã xác thực, còn đường dẫn nên được ghép bằng `Path.resolve`.

```java
import java.nio.file.Path;
import java.util.UUID;

static String newStorageId() {
    return UUID.randomUUID().toString();
}

static Path accountDataPath(Path root, String storageId) {
    if (storageId == null) {
        throw new IllegalArgumentException("Invalid storage ID");
    }

    final UUID id;
    try {
        id = UUID.fromString(storageId);
    } catch (IllegalArgumentException invalidId) {
        throw new IllegalArgumentException("Invalid storage ID", invalidId);
    }
    if (!id.toString().equalsIgnoreCase(storageId)) {
        throw new IllegalArgumentException("Non-canonical storage ID");
    }

    return root.resolve("accounts")
            .resolve("account-" + id + ".dat");
}
```

Đây là ví dụ cho UUID dạng chuỗi canonical. Nếu ID có định dạng khác, định nghĩa một validator tương ứng. Không dùng tên hiển thị làm `storageId`.

### 9.1. Chuẩn hóa thư mục gốc

Root directory nên được cấu hình một lần, tạo và xác minh lúc khởi động. Mọi đường dẫn dữ liệu phải được resolve dưới root đó. Với dữ liệu quan trọng, cần bảo vệ quyền trên thư mục cha và xử lý symbolic link; `Path.normalize()` chỉ xử lý thành phần `.` và `..` theo từ vựng, không tự ngăn symlink trỏ ra ngoài.

Ví dụ kiểm tra lexical containment:

```java
Path root = configuredRoot.toAbsolutePath().normalize();
Path target = root.resolve(relativeName).normalize();
if (!target.startsWith(root)) {
    throw new IllegalArgumentException("Path escapes storage root");
}
```

Kiểm tra này chỉ là một lớp bảo vệ. Nếu thư mục có thể bị tiến trình không tin cậy thay đổi, cần kiểm soát quyền thư mục, kiểm tra real path khi phù hợp và cân nhắc `SecureDirectoryStream` nếu provider hỗ trợ để giảm race condition.

### 9.2. Dùng CREATE_NEW khi tên phải duy nhất

Không làm mẫu `if (!Files.exists(path)) Files.createFile(path)` để bảo đảm uniqueness; tiến trình khác có thể tạo file giữa hai thao tác. Dùng `CREATE_NEW` hoặc `Files.createFile` để filesystem kiểm tra và tạo như một thao tác:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (var out = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    out.write(bytes);
}
```

Nếu tên đã tồn tại, xử lý collision theo nghiệp vụ. Không tự động truncate file có sẵn chỉ vì tên được tạo từ cùng ID.

## 10. Quy ước đặt tên và collision

Tên file có thể va chạm vì:

- Hai writer sinh cùng tên tạm cố định.
- Hai ID khác nhau trở thành cùng tên sau chuyển chữ thường hoặc normalization.
- Filesystem không phân biệt hoa thường.
- Tên bị cắt do giới hạn độ dài.
- Một phép hash bị rút ngắn quá nhiều hoặc không có kiểm tra collision.
- Một ID bị tái sử dụng sau khi xóa.

Biện pháp:

1. Dùng ID ổn định, có entropy đủ lớn hoặc ID do hệ thống quản lý duy nhất.
2. Dùng `CREATE_NEW` khi tạo đối tượng mới.
3. Dùng tên tạm ngẫu nhiên và tạo bằng API atomic.
4. Giữ quy tắc chuẩn hóa và case policy nhất quán.
5. Nếu dùng hash rút gọn làm shard, vẫn lưu ID đầy đủ trong nội dung và kiểm tra collision.
6. Có generation/epoch nếu đối tượng có vòng đời và ID có thể tái sử dụng.
7. Xử lý `FileAlreadyExistsException` như xung đột có thể dự kiến, không ghi đè tự động.

Không dựa vào timestamp đơn lẻ để tạo tên duy nhất. Độ phân giải đồng hồ có thể không đủ, đồng hồ có thể lùi và nhiều process có thể tạo file trong cùng một khoảng thời gian. Timestamp có thể bổ sung thông tin dễ đọc, nhưng cần ID ngẫu nhiên hoặc bộ cấp số thứ tự được khóa để bảo đảm uniqueness.

## 11. Cleanup tệp tạm và file mồ côi

Sau crash, thư mục có thể còn `.tmp`, snapshot generation chưa publish hoặc index được tạo dở. Không nên xóa tất cả file có đuôi `.tmp` ngay khi khởi động mà không kiểm tra quyền sở hữu và giao thức.

Một quy trình cleanup an toàn có thể:

1. Lấy khóa bảo trì hoặc khóa của partition liên quan.
2. Đọc manifest hiện hành để biết generation/file nào đang được tham chiếu.
3. Xác định file tạm theo prefix, suffix và naming version đã quy định.
4. Kiểm tra tuổi file, trạng thái tiến trình/lease nếu giao thức dùng lease, và chắc chắn không có writer hợp lệ đang tạo file.
5. Giữ lại file cần cho phục hồi hoặc điều tra.
6. Xóa file mồ côi theo retention và ghi log kết quả.

Không dùng tuổi file làm bằng chứng duy nhất rằng file không còn được sử dụng. Một tác vụ dài có thể giữ file tạm lâu hơn ngưỡng; clock có thể lệch; một process khác có thể đang chạy. Cleanup nên chạy dưới khóa phù hợp hoặc dựa vào manifest/lease có giao thức rõ ràng.

### 11.1. Phân biệt stale lock file và stale lock

File `.lock` tồn tại sau khi process chết là bình thường nếu dùng `FileLock`; khóa hệ điều hành được giải phóng khi channel đóng hoặc process kết thúc. Không xóa lock file chỉ vì nó cũ hoặc còn trên đĩa. Xóa và tạo lại có thể làm các process khóa những đối tượng file khác nhau.

Nếu ứng dụng dùng lock bằng nội dung file hoặc lease tự quản, cần protocol riêng với owner ID, thời hạn, heartbeat, clock assumptions và quy trình takeover. Đó là cơ chế khác với `FileLock`; không trộn hai khái niệm.

## 12. Backup và tên generation

Backup nên có tên thể hiện generation hoặc thời điểm tạo theo UTC, nhưng metadata bên trong phải ghi rõ checkpoint và danh sách tệp. Ví dụ:

```text
backup/
  generation-0000000042/
  generation-0000000084/
  backup-20261209T031500Z/
```

Nếu tên dùng timestamp, chọn định dạng có thứ tự từ điển và múi giờ rõ ràng như `yyyyMMdd'T'HHmmss'Z'`. Timestamp chỉ giúp nhận diện; ID backup hoặc generation vẫn cần duy nhất.

Một backup nhất quán phải chứa manifest và tất cả file được manifest tham chiếu, hoặc một snapshot đã được đóng băng theo giao thức. Không sao chép từng file đang thay đổi rồi gọi đó là backup nhất quán. Hãy khóa, snapshot filesystem hoặc dùng generation bất biến và kiểm tra checksum.

Không ghi đè backup cũ có cùng tên. Dùng `CREATE_NEW` hoặc tạo thư mục generation duy nhất; nếu collision xảy ra, dừng và điều tra thay vì thay thế bản backup trước đó.

## 13. Ví dụ tổng hợp quy ước tên

Một hệ thống có thể công bố quy ước sau:

| Loại | Mẫu tên | Quy tắc vòng đời |
|---|---|---|
| Dữ liệu tài khoản | `account-<id>.dat` | Chỉ thay qua generation/publish đã định nghĩa. |
| Journal | `account-<id>.journal` | Append dưới khóa; sequence tăng đơn điệu. |
| Snapshot | `account-<id>.snapshot-<seq>.snap` | Bất biến sau publish; checkpoint nằm trong header. |
| Temporary snapshot | `account-<id>.snapshot-<seq>.<random>.tmp` | Chưa commit; chỉ writer sở hữu mới được ghi. |
| Lock | `account-<id>.lock` | Đường dẫn ổn định; không xóa trong lúc vận hành. |
| Transaction index | `account-<id>.transaction-index-v2-gen-<g>.idx` | Dẫn xuất; checkpoint và source generation nằm trong header. |
| Manifest | `manifest.current` | Pointer ổn định tới generation đã công bố. |
| Temporary manifest | `manifest.current.<random>.tmp` | Chỉ dùng trước atomic publish. |
| Backup | `backup-generation-<g>/` | Bất biến; có manifest và checksum. |

Quy ước cần được triển khai trong một nơi duy nhất, ví dụ `StoragePaths` hoặc `FileNamingPolicy`, thay vì mỗi service tự ghép tên theo cách riêng. Khi đổi quy tắc, tăng version hoặc có migration rõ ràng.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Dùng một tên `.tmp` cố định | Writer có thể ghi đè file của nhau. | Dùng tên ngẫu nhiên và `createTempFile`. |
| Đặt temp ở filesystem khác | Atomic move có thể không được hỗ trợ. | Tạo temp cùng thư mục/filesystem với đích. |
| Xóa lock file sau khi unlock | Process khác có thể khóa một file object khác. | Giữ lock path ổn định, không xóa khi chạy. |
| Coi file `.lock` tồn tại là đang khóa | File cũ vẫn còn sau khi process chết. | Dùng trạng thái FileLock hoặc protocol lease rõ ràng. |
| Dùng tên người dùng làm filename | Path traversal, collision và rò rỉ PII. | Dùng storage ID và lưu display name trong metadata. |
| Dùng index như nguồn sự thật | Index stale/hỏng có thể làm mất khả năng tra cứu đúng. | Có thể dựng lại từ journal/data source. |
| Chọn file có sequence lớn nhất làm hiện hành | Có thể chọn generation chưa commit. | Dùng manifest/pointer làm điểm công bố. |
| Xóa mọi `.tmp` khi startup | Có thể xóa file của writer đang chạy hoặc file cần recovery. | Cleanup dưới khóa và dựa trên manifest/ownership. |
| Dùng timestamp làm ID duy nhất | Collision khi clock trùng hoặc lùi. | Dùng ID ngẫu nhiên hoặc sequence được đồng bộ. |
| Đổi extension để đổi schema | Reader có thể parse nhầm format. | Dùng header version và migration. |

## 15. Checklist thiết kế naming convention

- [ ] Mỗi loại file có vai trò và vòng đời được xác định.
- [ ] Tên vật lý dùng storage ID ổn định, không dùng display name.
- [ ] Tên dữ liệu, journal, snapshot, manifest, temp, lock, index và backup phân biệt rõ.
- [ ] Tên tạm duy nhất và được tạo bằng API không ghi đè.
- [ ] Tệp tạm nằm cùng filesystem với đích khi cần atomic move.
- [ ] Lock path ổn định và không bị xóa/tạo lại trong lúc process có thể giữ khóa.
- [ ] Mọi writer tuân thủ cùng giao thức khóa.
- [ ] Index ghi rõ format version và source checkpoint/generation.
- [ ] Manifest xác định generation đã publish; không suy luận chỉ từ tên lớn nhất.
- [ ] Header/checksum xác minh nội dung, không chỉ dựa vào extension.
- [ ] Có quy tắc collision, case sensitivity, Unicode và độ dài tên.
- [ ] Cleanup phân biệt file tạm đang hoạt động với file mồ côi.
- [ ] Backup chứa một generation nhất quán và có thể restore.
- [ ] Quy ước tên được tập trung trong một module và có version/migration.

## Kết luận

Quy ước tên tệp cần phản ánh vai trò và vòng đời dữ liệu. Tệp dữ liệu dùng ID ổn định; tệp tạm có tên duy nhất và nằm cùng filesystem với đích; lock file giữ đường dẫn ổn định trong suốt thời gian phối hợp; index nêu rõ version và checkpoint; manifest xác định generation đã công bố; backup đại diện cho một tập dữ liệu nhất quán.

Tên tệp hỗ trợ nhận diện và vận hành, còn header, checksum, manifest, khóa và giao thức commit mới xác nhận nội dung nào hợp lệ. Khi các quy tắc này được triển khai tập trung và dùng nhất quán bởi mọi tiến trình, ứng dụng Java có thể tránh ghi đè nhầm, phục hồi file dở dang và duy trì khả năng tra cứu ngay cả khi index hoặc snapshot cần được dựng lại.
