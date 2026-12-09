# Phân biệt dữ liệu đang hoạt động và dữ liệu chờ công bố

Trong một hệ thống lưu trữ bằng tệp, không phải dữ liệu nào đã được ghi xuống đĩa cũng sẵn sàng cho ứng dụng khác sử dụng. Một lô dữ liệu đang được nhập, một bản xuất chưa kiểm tra xong hoặc một snapshot đang được xây dựng có thể còn thiếu tệp, sai checksum hay chưa hoàn tất metadata. Nếu consumer đọc những tệp đó quá sớm, nó có thể nhìn thấy trạng thái nửa chừng.

Cách tổ chức thư mục cần thể hiện rõ vòng đời dữ liệu. **Dữ liệu đang hoạt động (active)** là phiên bản đã được xác thực và công bố để consumer đọc. **Dữ liệu chờ công bố (pending)** là dữ liệu đang được tạo, kiểm tra hoặc chờ quyết định commit. Tách hai vùng này giúp kiểm soát thời điểm dữ liệu trở nên nhìn thấy, khôi phục sau sự cố và dọn dẹp phần việc dang dở an toàn.

## 1. Active và pending biểu thị hai trạng thái khác nhau

Active và pending là trạng thái trong vòng đời của dữ liệu, không chỉ là hai tên thư mục.

| Thuộc tính | Pending | Active |
|---|---|---|
| Mục đích | Tiếp nhận hoặc chuẩn bị một phiên bản mới | Cung cấp phiên bản đã được công bố |
| Ai được ghi | Tiến trình tạo hoặc cập nhật dữ liệu | Thông thường không ghi trực tiếp; tạo phiên bản mới rồi công bố |
| Ai được đọc | Chủ sở hữu giao dịch và tác vụ kiểm tra | Consumer được phép sử dụng |
| Tính hoàn chỉnh | Có thể còn thiếu tệp hoặc metadata | Đã qua kiểm tra bắt buộc |
| Khả năng thay đổi | Có thể tiếp tục ghi, sửa hoặc hủy | Nên bất biến sau khi công bố |
| Khi có lỗi | Có thể tiếp tục, thử lại, cách ly hoặc xóa sau khi xác minh | Giữ phiên bản đang dùng; khôi phục bằng phiên bản hợp lệ khác |

Một tệp tồn tại không có nghĩa nó đã được công bố. Tương tự, đổi tên thư mục thành active không tự chứng minh nội dung đã hoàn chỉnh. Việc công bố phải là một bước có quy tắc rõ ràng, sau khi dữ liệu và metadata đã sẵn sàng.

### Vì sao cần tách vùng?

Giả sử một ứng dụng tạo báo cáo gồm ba tệp: dữ liệu, chỉ mục và manifest. Nếu ứng dụng ghi thẳng vào thư mục consumer đang đọc, consumer có thể đọc dữ liệu mới nhưng chỉ mục cũ. Kết quả là một snapshot không nhất quán.

Với pending riêng, ứng dụng có thể ghi đủ ba tệp, kiểm tra quan hệ giữa chúng, rồi chuyển trạng thái công bố bằng một thao tác commit được thiết kế trước. Consumer chỉ theo dõi con trỏ phiên bản active và không phải đoán tiến trình ghi đang ở bước nào.

## 2. Thiết kế cấu trúc thư mục

Một cấu trúc tham khảo cho kho dữ liệu cục bộ:

~~~text
data-store/
├── pending/
│   ├── txn-7f3a.../
│   │   ├── payload/
│   │   └── manifest.json
│   └── txn-a91c.../
│       ├── payload/
│       └── manifest.json
├── generations/
│   ├── gen-000041/
│   │   ├── payload/
│   │   └── manifest.json
│   └── gen-000042/
│       ├── payload/
│       └── manifest.json
├── control/
│   └── current.manifest
├── locks/
│   └── publish.lock
├── quarantine/
└── backup/
~~~

Ý nghĩa từng vùng:

- **pending/** chứa các giao dịch đang chuẩn bị. Mỗi giao dịch có thư mục riêng để hai tiến trình không ghi đè lên cùng một bộ tệp.
- **generations/** chứa các phiên bản đã hoàn chỉnh. Sau khi công bố, nội dung của một generation được xem là bất biến.
- **control/current.manifest** là con trỏ nhỏ cho biết generation nào hiện được xem là active.
- **locks/** chứa tài nguyên khóa phối hợp giữa các tiến trình.
- **quarantine/** chứa dữ liệu bị lỗi hoặc không thể xác định trạng thái an toàn.
- **backup/** chứa bản sao được quản lý theo chính sách backup riêng.

Cấu trúc này dùng các generation bất biến để tránh sửa trực tiếp dữ liệu đang được consumer đọc. Nếu hệ thống đơn giản hơn, có thể dùng hai thư mục active và pending. Tuy nhiên, khi cần giữ phiên bản trước, rollback hoặc cho nhiều reader hoạt động trong lúc publisher tạo dữ liệu mới, generation bất biến cùng manifest con trỏ thường dễ quản lý hơn.

Không dùng tên thư mục làm nguồn sự thật duy nhất. Manifest phải mô tả rõ phiên bản, schema và trạng thái được công bố. Tên thư mục chỉ là định danh vật lý.

## 3. Mô hình vòng đời của một lô dữ liệu

Một lô dữ liệu có thể đi qua các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Validating: Ghi xong payload
    Validating --> Pending: Cần sửa hoặc bổ sung
    Validating --> Ready: Kiểm tra đạt
    Validating --> Quarantine: Dữ liệu không hợp lệ
    Ready --> Published: Commit con trỏ active
    Ready --> Pending: Hủy commit / thử lại
    Published --> Retired: Có generation mới
    Retired --> Deleted: Hết hạn retention
    Quarantine --> Deleted: Chính sách xử lý cho phép
~~~

Các bước thường gồm:

1. **Tạo giao dịch:** sinh transaction ID duy nhất và tạo thư mục pending mới.
2. **Ghi dữ liệu:** ghi payload cùng metadata cần thiết vào thư mục riêng.
3. **Hoàn tất ghi:** đóng stream/channel, flush bộ đệm và áp dụng yêu cầu đồng bộ bền vững nếu có.
4. **Xác thực:** kiểm tra cấu trúc, kích thước, checksum, schema version và các ràng buộc nghiệp vụ.
5. **Đánh dấu sẵn sàng:** tạo manifest hoàn chỉnh để mô tả generation có thể công bố.
6. **Commit:** đưa generation hoàn chỉnh vào vùng generations và cập nhật con trỏ current.
7. **Hậu kiểm:** xác nhận con trỏ active tham chiếu generation hợp lệ; ghi log và số liệu.
8. **Dọn dẹp:** giữ các generation cũ theo chính sách retention; xử lý pending mồ côi riêng.

Không phải hệ thống nào cũng cần đủ các trạng thái hoặc một journal riêng. Điều quan trọng là phải xác định trạng thái nào được consumer nhìn thấy và điểm nào là ranh giới commit.

## 4. Quy tắc đặt tên và định danh giao dịch

Tên thư mục pending nên duy nhất, dễ log và không phụ thuộc dữ liệu do người dùng nhập. UUID là lựa chọn phổ biến:

~~~java
import java.util.UUID;

String transactionId = "txn-" + UUID.randomUUID();
String generationId = "gen-" + UUID.randomUUID();
~~~

Một số quy tắc cần tuân thủ:

- Mỗi lần nhập hoặc tạo snapshot dùng một transaction ID riêng.
- Không dùng tên tệp do người dùng cung cấp làm đường dẫn trực tiếp.
- Không tái sử dụng transaction ID của một giao dịch đã hoàn tất.
- Không đặt tên generation bằng timestamp đơn lẻ nếu độ phân giải thời gian có thể tạo trùng.
- Nếu cần thứ tự tăng dần, cấp sequence dưới khóa đồng bộ hoặc dùng ID duy nhất kèm metadata thời gian.
- Ghi transaction ID vào log để truy vết toàn bộ vòng đời.

Tên như **txn-UUID** cũng giúp việc kiểm tra hợp lệ đơn giản hơn. Khi đọc ID từ manifest, chỉ chấp nhận định dạng đã quy định; không ghép chuỗi tùy ý vào đường dẫn filesystem.

## 5. Manifest mô tả phiên bản đã chuẩn bị

Manifest là metadata mô tả nội dung của một giao dịch hoặc generation. Một manifest có thể chứa:

~~~json
{
  "schemaVersion": 1,
  "generationId": "gen-7f3a9c2e",
  "transactionId": "txn-91ab24d0",
  "createdAt": "2026-12-09T03:30:00Z",
  "files": [
    {
      "path": "payload/records.bin",
      "size": 4096,
      "sha256": "..."
    }
  ]
}
~~~

Các trường nên có tùy nhu cầu:

- Phiên bản schema của manifest và dữ liệu.
- Generation ID và transaction ID.
- Thời điểm tạo theo ISO-8601 UTC.
- Danh sách tệp tương đối, kích thước và checksum.
- Số lượng bản ghi hoặc phạm vi dữ liệu.
- Phiên bản ứng dụng hoặc định dạng đã tạo dữ liệu.
- Trạng thái kiểm tra và thông tin cần thiết để phục hồi.

Manifest không nên chứa đường dẫn tuyệt đối phụ thuộc máy. Dùng đường dẫn tương đối trong generation và xác thực từng đường dẫn khi giải quyết từ thư mục gốc. Từ chối đường dẫn tuyệt đối, thành phần **..**, đường dẫn thoát khỏi root và symbolic link không được cho phép.

Checksum giúp phát hiện dữ liệu bị thay đổi hoặc hỏng ngoài dự kiến. Nó không thay thế chữ ký số hoặc cơ chế xác thực nguồn nếu cần chống sửa đổi có chủ đích. Nếu dùng checksum trong manifest, phải quy định thuật toán và cách tính trên đúng byte của từng tệp.

## 6. Ghi pending an toàn

Tạo thư mục giao dịch riêng bằng thao tác tạo mới để tránh vô tình ghi vào một giao dịch cũ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

Path root = Path.of("data-store");
Path pendingRoot = root.resolve("pending");
Files.createDirectories(pendingRoot);

String transactionId = "txn-" + UUID.randomUUID();
Path transactionDir = pendingRoot.resolve(transactionId);
Files.createDirectory(transactionDir);

Path payloadDir = Files.createDirectory(transactionDir.resolve("payload"));
~~~

**createDirectory** sẽ báo lỗi nếu tên đã tồn tại. Điều này giúp phát hiện va chạm ID thay vì âm thầm ghi đè dữ liệu cũ. Với nhiều tiến trình, thư mục riêng theo UUID và thao tác tạo mới là lớp bảo vệ hữu ích; khóa publish vẫn cần thiết ở bước cập nhật con trỏ active.

Khi ghi tệp payload:

- Dùng tên tệp do schema quy định, hoặc ánh xạ ID đã xác thực thành tên an toàn.
- Chỉ ghi bên trong thư mục pending của giao dịch hiện tại.
- Dùng CREATE_NEW khi không được phép ghi đè một tệp đã có.
- Ghi đủ dữ liệu, đóng tài nguyên và tính checksum trên byte đã lưu.
- Ghi manifest sau khi các tệp payload đã hoàn tất.
- Không cho consumer thông thường đọc thư mục pending.

Nếu tiến trình bị dừng giữa chừng, thư mục pending có thể chỉ chứa một phần dữ liệu. Đây là điều được dự kiến trong thiết kế. Consumer không coi nó là phiên bản active.

### Ví dụ ghi payload và đồng bộ nội dung tệp

Với dữ liệu quan trọng, có thể dùng FileChannel để ghi hết buffer và yêu cầu hệ điều hành đẩy nội dung cùng metadata tệp xuống thiết bị lưu trữ:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writePayload(Path target, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);

        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

**force(true)** yêu cầu đồng bộ các cập nhật nội dung và metadata của tệp theo khả năng của provider và hệ thống. Nó không tự đồng bộ mọi thư mục cha hoặc bảo đảm giống nhau trên mọi filesystem và thiết bị. Nếu yêu cầu chịu được mất điện nghiêm ngặt, cần xác định rõ nền tảng triển khai, cách đồng bộ directory entry và kiểm thử trên filesystem thực tế.

Không ghi đè tệp payload đã có trong một generation active. Hãy tạo generation mới trong pending, kiểm tra hoàn chỉnh rồi công bố phiên bản mới.

## 7. Xác thực trước khi công bố

Một giao dịch chỉ được chuyển sang ready khi mọi điều kiện bắt buộc đã đạt. Các kiểm tra thường gặp:

| Kiểm tra | Mục đích |
|---|---|
| Đủ tệp bắt buộc | Phát hiện thiếu payload hoặc index |
| Kích thước hợp lệ | Phát hiện tệp rỗng bất thường hoặc vượt giới hạn |
| Checksum | Phát hiện dữ liệu thay đổi hoặc hỏng |
| Schema version | Đảm bảo consumer biết cách giải mã |
| Số lượng bản ghi | Đối chiếu metadata với dữ liệu thực |
| Ràng buộc nghiệp vụ | Loại bản ghi trùng, thiếu khóa hoặc sai quan hệ |
| Đường dẫn an toàn | Ngăn manifest trỏ ra ngoài generation |
| Tài nguyên đã đóng | Tránh công bố khi writer vẫn còn giữ dữ liệu trong buffer |

Kiểm tra checksum nên đọc lại đúng byte đã ghi, hoặc tính checksum ngay trong lúc ghi rồi xác minh theo thiết kế. Nếu manifest chứa checksum, phải ghi manifest sau khi checksum đã được xác định.

Có thể lưu trạng thái ready trong manifest giao dịch. Chỉ publisher được phép tạo hoặc chấp nhận trạng thái này sau khi xác thực thành công. Không dùng một tệp marker rỗng làm bằng chứng duy nhất nếu chưa bảo đảm marker được tạo sau mọi payload và mọi metadata cần thiết.

## 8. Công bố bằng generation bất biến và con trỏ active

Một mẫu an toàn là giữ các generation đã hoàn tất bất biến và chỉ thay đổi một tệp con trỏ nhỏ. Quy trình khái quát:

1. Tạo dữ liệu trong thư mục pending.
2. Xác thực payload và manifest.
3. Đổi tên thư mục pending sang một tên generation mới trong cùng filesystem.
4. Ghi manifest con trỏ mới vào tệp tạm trong thư mục control.
5. Đồng bộ tệp con trỏ tạm nếu yêu cầu độ bền đòi hỏi.
6. Dùng atomic move để thay thế current manifest.
7. Consumer đọc current manifest và mở đúng generation được chỉ định.

Điểm commit logic là lúc con trỏ current được thay thế thành công. Trước thời điểm đó, consumer vẫn đọc generation cũ. Sau thời điểm đó, consumer mới có thể chọn generation mới. Generation mới đã được tạo và xác thực trước khi con trỏ trỏ tới nó.

~~~mermaid
flowchart TD
    A["Ghi payload vào pending"] --> B["Kiểm tra tệp và checksum"]
    B --> C["Đưa thư mục sang generations"]
    C --> D["Ghi current manifest tạm"]
    D --> E["Atomic move thay current manifest"]
    E --> F["Consumer đọc generation mới"]
    E --> G["Lỗi commit: current cũ vẫn được dùng"]
~~~

### Atomic move có điều kiện

Java NIO hỗ trợ **StandardCopyOption.ATOMIC_MOVE**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void moveAtomically(Path source, Path target) throws IOException {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

Atomic move phụ thuộc filesystem provider và điều kiện của hệ thống. Thông thường source và target phải ở cùng filesystem; không giả định di chuyển qua volume khác vẫn nguyên tử. Nếu provider không hỗ trợ, Java có thể ném **AtomicMoveNotSupportedException**.

Không tự động bỏ ATOMIC_MOVE rồi dùng copy-and-delete nhưng vẫn tuyên bố công bố nguyên tử. Nếu atomic move là yêu cầu bắt buộc, hãy dừng commit và giữ dữ liệu pending để retry hoặc báo lỗi. Nếu hệ thống chấp nhận fallback, cần thiết kế một giao thức riêng để consumer không đọc bản sao đang dang dở.

Khi thay thế current manifest đã tồn tại, hành vi với target cũ có thể phụ thuộc provider khi dùng ATOMIC_MOVE. Cần kiểm thử chính xác trên filesystem đích. Không để hai publisher đồng thời thay con trỏ nếu chưa có cơ chế khóa hoặc so sánh phiên bản.

## 9. Ví dụ cập nhật con trỏ current manifest

Đoạn mã sau minh họa việc ghi manifest tạm, đồng bộ nội dung tệp và thay thế con trỏ. Hàm được gọi sau khi generation đã tồn tại và đã được xác thực:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void publishPointer(
        Path controlDirectory,
        String generationId) throws IOException {

    Files.createDirectories(controlDirectory);

    // generationId phải được xác thực theo định dạng ID do ứng dụng sinh.
    String manifest = "generationId=" + generationId + "\n";
    Path current = controlDirectory.resolve("current.manifest");
    Path temporary = controlDirectory.resolve(
        "current-" + UUID.randomUUID() + ".tmp"
    );

    Files.writeString(
        temporary,
        manifest,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );

    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE)) {
        channel.force(true);
    }

    try {
        Files.move(
            temporary,
            current,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (IOException e) {
        Files.deleteIfExists(temporary);
        throw e;
    }
}
~~~

Đây là ví dụ rút gọn để giải thích giao thức. Ứng dụng thực tế cần:

- Giữ khóa publish trong suốt thao tác đọc phiên bản hiện tại, kiểm tra điều kiện và thay con trỏ.
- Kiểm tra generation đích đã tồn tại, có manifest hợp lệ và không bị thay đổi.
- Kiểm tra provider hỗ trợ thay thế nguyên tử trên filesystem triển khai.
- Xử lý trường hợp move thất bại nhưng generation đã được đưa vào generations; đó là generation mồ côi có thể được dọn theo quy trình recovery.
- Xem xét đồng bộ thư mục control sau khi thay directory entry nếu yêu cầu durability cần chịu mất điện.
- Không xóa generation cũ ngay sau commit nếu reader vẫn có thể đang sử dụng nó.

Nếu current manifest có cấu trúc JSON, hãy dùng serializer có schema rõ ràng và ghi đầy đủ nội dung trước khi move. Tệp con trỏ nên nhỏ để giảm thời gian commit và dễ xác thực.

## 10. Đọc một snapshot nhất quán

Consumer nên đọc con trỏ current một lần, lấy generation ID, rồi chỉ đọc dữ liệu trong generation đó. Không đọc lại current manifest giữa chừng cho từng tệp, vì publisher có thể công bố generation mới trong khi consumer đang xử lý.

Quy trình đọc:

1. Đọc toàn bộ current manifest.
2. Parse và xác thực generation ID theo định dạng cho phép.
3. Tìm thư mục generation tương ứng.
4. Xác thực manifest generation và các đường dẫn tương đối.
5. Đọc payload từ generation đã chọn.
6. Kiểm tra checksum nếu yêu cầu độ tin cậy của dữ liệu đòi hỏi.

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Pattern;

static Path resolvePublishedGeneration(
        Path storeRoot,
        Path currentManifest) throws IOException {

    String text = Files.readString(currentManifest).trim();
    String prefix = "generationId=";

    if (!text.startsWith(prefix)) {
        throw new IOException("Current manifest không hợp lệ");
    }

    String generationId = text.substring(prefix.length());
    if (!Pattern.matches("gen-[A-Za-z0-9-]{1,80}", generationId)) {
        throw new IOException("Generation ID không hợp lệ");
    }

    Path realRoot = storeRoot.toRealPath();
    Path generationsRoot = realRoot.resolve("generations").toRealPath();
    Path generation = generationsRoot.resolve(generationId).toRealPath();

    if (!generation.startsWith(generationsRoot)) {
        throw new IOException("Generation nằm ngoài vùng lưu trữ");
    }

    return generation;
}
~~~

Đoạn mã kiểm tra đường dẫn thực sau khi phân giải để ngăn generation đi ra ngoài thư mục gốc qua symbolic link. Với manifest có danh sách tệp, phải lặp lại kiểm tra tương tự cho từng đường dẫn payload. Nếu dữ liệu có thể bị tiến trình khác sửa đồng thời, cần giới hạn quyền ghi và bảo đảm generation active là bất biến.

Khi consumer đã chọn generation, nó tiếp tục dùng cùng generation cho toàn bộ thao tác. Nếu current manifest đổi ngay sau đó, snapshot đã chọn vẫn nhất quán miễn generation cũ chưa bị xóa.

## 11. Khóa khi công bố và cập nhật trạng thái

Hai publisher cùng cập nhật current manifest có thể ghi đè quyết định của nhau. Ví dụ, publisher A đọc generation 10, publisher B cũng đọc generation 10; A công bố generation 11, sau đó B công bố generation 12 dựa trên dữ liệu cũ. Nếu nghiệp vụ yêu cầu thứ tự hoặc không cho phép mất cập nhật, phải tuần tự hóa bước commit.

Java cung cấp FileLock qua FileChannel:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runWithPublishLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("Không lấy được publish lock hợp lệ");
        }

        // Đọc current manifest, kiểm tra điều kiện và commit tại đây.
    }
}
~~~

Một số lưu ý quan trọng:

- Khóa chỉ bao quanh đoạn cần tuần tự hóa. Có thể tạo và xác thực pending bên ngoài khóa để giảm thời gian chờ; chỉ bước quyết định và thay con trỏ cần khóa.
- Không xóa hoặc thay thế tệp lock trong khi các tiến trình có thể đang giữ khóa. Việc thay inode hoặc tệp khóa có thể làm các tiến trình khóa những đối tượng khác nhau.
- FileLock thường dựa trên khóa do hệ điều hành cung cấp và có thể mang tính advisory. Mọi publisher phải tuân thủ cùng giao thức.
- Trong cùng JVM, yêu cầu khóa chồng lấn trên cùng vùng tệp có thể ném OverlappingFileLockException thay vì chờ như một khóa Java thông thường. Có thể cần ReentrantLock trong tiến trình kết hợp với FileLock liên tiến trình.
- Hành vi khóa trên filesystem mạng phụ thuộc máy chủ và provider. Cần xác minh trước khi dùng như cơ chế đồng bộ duy nhất.

Nếu cần ngăn publisher ghi dựa trên phiên bản cũ, manifest nên có generation hiện tại hoặc sequence. Publisher đọc giá trị đó trong khóa rồi kiểm tra điều kiện trước khi công bố. Không dựa vào timestamp để giải quyết xung đột nếu đồng hồ hệ thống có thể lệch.

## 12. Phục hồi sau khi tiến trình dừng giữa chừng

Thiết kế pending và generation bất biến giúp phân loại các trạng thái sau crash:

| Điểm xảy ra lỗi | Trạng thái có thể còn lại | Hành động phục hồi |
|---|---|---|
| Trong lúc ghi payload | Thư mục pending thiếu tệp hoặc tệp chưa hoàn chỉnh | Giữ để retry nếu giao dịch còn hợp lệ; nếu quá hạn thì cách ly hoặc dọn |
| Sau khi ghi payload, trước validation | Pending đủ byte nhưng chưa được xác nhận | Chạy lại validation từ đầu |
| Sau validation, trước khi chuyển generation | Pending có manifest ready | Có thể tiếp tục commit sau khi xác minh lại |
| Sau khi chuyển sang generations, trước khi cập nhật current | Generation mồ côi, current vẫn trỏ phiên bản cũ | Giữ current cũ; xác minh rồi retry hoặc dọn generation mồ côi |
| Sau khi cập nhật current | Current trỏ generation mới | Xác minh generation và phục vụ reader; không suy đoán từ log đơn lẻ |

Recovery nên bắt đầu bằng việc đọc current manifest và xác minh generation mà nó trỏ tới. Đây là nguồn sự thật về phiên bản đang công bố. Không chọn generation có timestamp lớn nhất một cách tự động: generation mới nhất có thể chưa từng được commit hoặc dữ liệu của nó có thể hỏng.

Một quy trình phục hồi có thể:

1. Lấy publish lock.
2. Đọc và xác minh current manifest.
3. Xác minh generation hiện tại, manifest và checksum.
4. Liệt kê pending và generations để nhận diện giao dịch dở dang.
5. Đối chiếu transaction ID với journal hoặc metadata nếu có.
6. Tiếp tục giao dịch ready hợp lệ theo chính sách idempotent, hoặc đưa dữ liệu lỗi vào quarantine.
7. Xóa tệp tạm và dữ liệu mồ côi chỉ sau khi đã xác minh không còn reader hoặc publisher sử dụng.

Nếu current manifest bị hỏng hoặc generation hiện tại không còn hợp lệ, dừng phục vụ dữ liệu không đáng tin cậy và chuyển sang quy trình khôi phục từ bản backup hoặc generation trước đã được xác minh. Ghi log rõ quyết định phục hồi và generation được chọn.

### Tính idempotent cho thao tác retry

Một thao tác là idempotent khi chạy lại không tạo ra kết quả sai hoặc nhân đôi tác động. Có thể dùng transaction ID làm khóa idempotency:

- Nếu transaction đã công bố, trả về kết quả đã có.
- Nếu generation đã được tạo nhưng current chưa đổi, kiểm tra generation và tiếp tục commit.
- Nếu pending chỉ ghi một phần, không đánh dấu ready; tiếp tục ghi hoặc tạo transaction mới theo chính sách.
- Không tạo generation mới cho mỗi lần retry nếu transaction cũ đã có generation hợp lệ.

Lưu transaction ID trong manifest generation để recovery có thể nhận diện một giao dịch đã hoàn tất một phần.

## 13. Dọn pending, generation cũ và quarantine

Dọn dẹp là một thao tác có thể làm mất dữ liệu, vì vậy phải có điều kiện rõ ràng. Không xóa chỉ vì thư mục có tên pending hoặc không được current manifest tham chiếu ở một thời điểm ngắn.

### Dọn pending mồ côi

Một pending có thể thuộc tiến trình vẫn đang chạy. Có thể dùng lease hoặc metadata heartbeat để ghi nhận chủ sở hữu và thời điểm cập nhật cuối. Chỉ dọn khi:

- Giao dịch vượt quá thời hạn cho phép.
- Không có publisher hoặc worker còn giữ khóa tương ứng.
- Lease đã hết hạn theo chính sách.
- Dữ liệu không còn được quy trình retry hoặc điều tra cần đến.

Nếu không có lease, dùng một ngưỡng tuổi bảo thủ kết hợp khóa và xác minh tiến trình. Không chỉ dựa vào last-modified time vì đồng hồ có thể lệch hoặc thao tác ghi có thể không cập nhật timestamp như kỳ vọng.

### Retention generation cũ

Generation cũ có thể còn được reader sử dụng sau khi current đã chuyển sang generation mới. Vì vậy:

- Giữ ít nhất một số generation gần nhất hoặc một khoảng thời gian tối thiểu.
- Chỉ xóa generation không còn được current manifest tham chiếu.
- Nếu reader có thể chạy lâu, dùng lease theo generation hoặc khoảng retention lớn hơn thời gian đọc tối đa.
- Không xóa generation cần thiết cho rollback hoặc backup.
- Xác minh checksum và trạng thái backup trước khi xóa nếu chính sách yêu cầu.

### Quarantine

Dữ liệu có manifest sai, checksum không khớp, schema không hỗ trợ hoặc đường dẫn bất thường nên được chuyển sang vùng quarantine để điều tra. Quarantine nên có quyền truy cập hạn chế và thời hạn lưu riêng. Không đưa dữ liệu quarantine trở lại active chỉ bằng cách đổi tên; phải sửa nguyên nhân, xác thực lại và đi qua quy trình publish.

## 14. Backup và rollback

Backup cần chụp một snapshot nhất quán. Nếu sao chép từng tệp trong khi publisher đang thay đổi dữ liệu, bản backup có thể chứa các tệp thuộc nhiều generation khác nhau.

Với generation bất biến, quy trình backup đơn giản hơn:

1. Đọc current manifest một lần để xác định generation cần sao lưu.
2. Sao chép toàn bộ generation đó cùng manifest của nó.
3. Kiểm tra số lượng tệp, kích thước và checksum ở bản backup.
4. Ghi metadata backup, gồm generation ID và thời điểm tạo.
5. Chỉ đánh dấu backup hoàn tất sau khi mọi tệp đã được sao chép và xác minh.

Backup nên có thư mục riêng hoặc một đích lưu trữ độc lập. Nếu backup nằm cùng ổ đĩa với dữ liệu gốc, nó không bảo vệ được trước hỏng thiết bị hoặc mất toàn bộ volume. Tần suất và thời hạn giữ backup phải dựa trên mục tiêu khôi phục của ứng dụng.

Rollback nên được thực hiện bằng cách công bố lại một generation cũ đã xác minh, thông qua cùng quy trình cập nhật current manifest. Không sửa nội dung generation cũ và không copy dữ liệu trực tiếp vào vùng consumer đang đọc.

Nếu định dạng schema đã thay đổi, cần xác minh phiên bản ứng dụng hiện tại có thể đọc generation cũ trước khi rollback. Một bản backup còn nguyên byte nhưng không tương thích schema vẫn có thể không sử dụng được.

## 15. Quyền truy cập và an toàn đường dẫn

Phân vùng pending và active chỉ có ý nghĩa khi quyền truy cập cũng được giới hạn:

- Tiến trình tạo dữ liệu có quyền ghi pending.
- Publisher có quyền xác thực và commit.
- Consumer chỉ có quyền đọc generation đã công bố.
- Tác vụ cleanup chỉ có quyền xóa dữ liệu đáp ứng điều kiện retention.
- Quarantine và backup có chính sách truy cập riêng.

Không cho consumer quyền ghi vào generation active. Nếu mọi thành phần đều có thể sửa tệp, tính bất biến chỉ còn là quy ước trong mã.

Khi manifest chứa đường dẫn tệp, phải xác thực đường dẫn trước khi mở:

- Chỉ chấp nhận đường dẫn tương đối.
- Chuẩn hóa đường dẫn và kiểm tra nó nằm trong thư mục generation.
- Kiểm tra đường dẫn thực bằng toRealPath khi mục tiêu đã tồn tại.
- Từ chối symbolic link nếu định dạng không cho phép.
- Giới hạn độ sâu thư mục, kích thước tệp và tổng dung lượng để tránh tài nguyên bị sử dụng quá mức.

Không dùng tên tệp từ dữ liệu người dùng để ghép trực tiếp vào thư mục pending hoặc generation. Hãy tạo tên nội bộ từ UUID hoặc từ một mã đã được xác thực theo schema.

## 16. Theo dõi và vận hành

Tổ chức thư mục rõ ràng giúp vận hành nhận diện vấn đề nhanh hơn. Nên ghi log theo transaction ID và generation ID, đồng thời theo dõi các chỉ số:

| Chỉ số | Điều cần quan sát |
|---|---|
| Số pending đang mở | Giao dịch bị treo hoặc tăng bất thường |
| Tuổi pending lâu nhất | Giao dịch có thể đã bị bỏ dở |
| Thời gian validation | Dữ liệu lớn hoặc kiểm tra chậm |
| Thời gian publish | Tắc nghẽn ở bước commit |
| Số generation đang giữ | Dung lượng tăng và retention |
| Dung lượng quarantine | Tăng đột biến có thể báo lỗi nguồn |
| Lỗi checksum | Dữ liệu hỏng hoặc ghi chưa hoàn tất |
| Lỗi atomic move | Filesystem hoặc provider không hỗ trợ như mong đợi |
| Tuổi backup gần nhất | Rủi ro không có bản khôi phục mới |

Không ghi toàn bộ payload hoặc dữ liệu nhạy cảm vào log. Ghi ID giao dịch, đường dẫn tương đối đã chuẩn hóa, mã lỗi và thông tin đủ để truy vết.

Nên có giới hạn dung lượng cho pending và quarantine. Khi hết dung lượng, hệ thống cần từ chối giao dịch mới hoặc chuyển sang trạng thái suy giảm có kiểm soát, thay vì tiếp tục ghi dở dang rồi làm ảnh hưởng dữ liệu active.

## 17. Kiểm thử vòng đời active và pending

Kiểm thử cần chứng minh consumer chỉ nhìn thấy generation đã commit, và lỗi giữa các bước không làm mất phiên bản đang hoạt động.

Một số kịch bản quan trọng:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Ghi pending nhưng chưa ready | Consumer tiếp tục đọc current generation |
| Validation thất bại | Không cập nhật current manifest |
| Generation đã chuyển thư mục nhưng commit pointer lỗi | Current vẫn trỏ generation cũ |
| Commit thành công | Reader mới chọn generation mới |
| Reader đã chọn generation cũ trong lúc publish | Reader hoàn tất trên snapshot cũ nếu generation còn được giữ |
| Hai publisher cùng commit | Khóa hoặc kiểm tra phiên bản ngăn mất cập nhật |
| Pending bị bỏ dở sau crash | Recovery nhận diện và xử lý theo retention |
| Current manifest hỏng | Dừng phục vụ snapshot không hợp lệ; dùng quy trình khôi phục đã xác minh |
| Checksum không khớp | Generation không được công bố hoặc bị cách ly |
| Atomic move không được hỗ trợ | Commit thất bại rõ ràng theo chính sách, không giả vờ atomic |

### Ví dụ JUnit kiểm tra nguyên tắc pending không thay active

Bài kiểm thử sau mô phỏng con trỏ current. Dữ liệu pending được tạo trước, nhưng consumer chỉ đọc generation được current manifest chỉ định:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PublicationPointerTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void pendingDataIsInvisibleUntilPointerChanges() throws IOException {
        Path generations = Files.createDirectory(
            temporaryDirectory.resolve("generations")
        );
        Path pending = Files.createDirectory(
            temporaryDirectory.resolve("pending")
        );
        Path control = Files.createDirectory(
            temporaryDirectory.resolve("control")
        );

        Path oldGeneration = Files.createDirectory(
            generations.resolve("gen-old")
        );
        Files.writeString(
            oldGeneration.resolve("records.txt"),
            "old",
            StandardCharsets.UTF_8
        );

        Path newPending = Files.createDirectory(
            pending.resolve("txn-new")
        );
        Files.writeString(
            newPending.resolve("records.txt"),
            "new",
            StandardCharsets.UTF_8
        );

        Path current = control.resolve("current.manifest");
        Files.writeString(current, "generationId=gen-old");

        String activeBeforeCommit = Files.readString(current);
        assertEquals("generationId=gen-old", activeBeforeCommit);

        Path newGeneration = Files.move(
            newPending,
            generations.resolve("gen-new")
        );

        // Đến đây generation mới đã tồn tại, nhưng chưa được công bố.
        assertEquals("generationId=gen-old", Files.readString(current));

        // Mô phỏng commit pointer sau khi generation đã hoàn chỉnh.
        Files.writeString(current, "generationId=gen-new");

        assertEquals("generationId=gen-new", Files.readString(current));
        assertEquals(
            "new",
            Files.readString(newGeneration.resolve("records.txt"))
        );
    }
}
~~~

Đây là kiểm thử logic trạng thái, không chứng minh atomic move hoặc durability của filesystem. Cần có kiểm thử tích hợp riêng trên hệ điều hành và filesystem triển khai để xác minh atomic replacement, hành vi khóa, quyền truy cập và phục hồi sau khi tiến trình bị dừng.

### Kiểm thử sự cố theo từng điểm commit

Có thể tạo điểm dừng có chủ đích sau mỗi bước: sau khi ghi payload, sau khi force tệp, sau validation, sau khi chuyển generation và ngay trước hoặc sau khi thay current manifest. Khởi động lại tiến trình phục hồi rồi xác minh:

- Current manifest luôn trỏ tới một generation hợp lệ hoặc hệ thống từ chối phục vụ.
- Generation cũ không bị sửa trong quá trình publish.
- Generation mới chưa commit không xuất hiện với consumer.
- Retry không tạo bản ghi trùng.
- Pending và generation mồ côi được phân loại đúng.
- Không xóa generation còn có thể được reader sử dụng.

## 18. Nguyên tắc cần nhớ

- Pending là vùng chuẩn bị; active là phiên bản đã công bố và được consumer tin cậy.
- Mỗi giao dịch ghi vào thư mục riêng, có ID duy nhất.
- Chỉ công bố sau khi payload, manifest, checksum và schema đã được xác thực.
- Generation đã công bố nên bất biến; tạo phiên bản mới thay vì sửa tại chỗ.
- Dùng current manifest làm con trỏ phiên bản; reader đọc con trỏ một lần cho mỗi snapshot.
- Dùng atomic move khi filesystem hỗ trợ và kiểm tra điều kiện trên nền tảng thực tế.
- Không tuyên bố atomic nếu phải fallback sang copy-and-delete.
- Tuần tự hóa publisher bằng lock hoặc cơ chế kiểm tra phiên bản để tránh mất cập nhật.
- Recovery dựa vào current manifest đã xác minh, không chọn generation mới nhất theo tên hoặc timestamp.
- Chỉ dọn pending và generation cũ sau khi kiểm tra lease, lock, reader và retention.
- Backup theo snapshot generation bất biến và xác minh checksum.
- Phân quyền rõ giữa writer, publisher, consumer và cleanup.

## Bài tập tự kiểm tra

1. Vì sao một tệp đã xuất hiện trong thư mục không đồng nghĩa nó đã sẵn sàng cho consumer?
2. Pending và active khác nhau về quyền ghi, quyền đọc và khả năng thay đổi như thế nào?
3. Vì sao mỗi giao dịch cần một thư mục pending riêng?
4. Manifest nên chứa những metadata nào để xác minh một generation?
5. Tại sao nên công bố bằng generation bất biến cùng một con trỏ current nhỏ?
6. Nếu generation mới đã được chuyển vào generations nhưng current manifest chưa đổi, consumer nên đọc phiên bản nào?
7. Atomic move có thể thất bại trong những điều kiện nào? Ứng dụng nên phản ứng ra sao?
8. Vì sao reader nên đọc current manifest một lần thay vì đọc lại cho từng tệp?
9. Hai publisher đồng thời có thể gây ra mất cập nhật như thế nào?
10. Khi phục hồi sau crash, vì sao không nên tự chọn generation có timestamp mới nhất?
11. Khi nào một pending cũ được xem là mồ côi và có thể dọn?
12. Vì sao generation cũ cần được giữ lại sau khi publisher đã công bố generation mới?

Tổ chức active và pending là cách biến quy trình ghi dữ liệu thành một vòng đời có thể quan sát và phục hồi. Khi consumer chỉ đọc phiên bản đã commit, hệ thống tránh được trạng thái nửa chừng và có thể quản lý retry, rollback, backup cùng retention theo các quy tắc rõ ràng.






