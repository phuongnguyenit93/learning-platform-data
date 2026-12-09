# Lưu trữ bền vững trên tệp là gì và giải quyết vấn đề nào

Một ứng dụng Java thường giữ dữ liệu đang xử lý trong bộ nhớ: đối tượng, danh sách, bản đồ hoặc bộ đệm. Cách này nhanh, nhưng dữ liệu trong RAM thường biến mất khi tiến trình kết thúc. Nếu người dùng tạo đơn hàng, cập nhật cấu hình hoặc ghi nhận một giao dịch, ứng dụng cần lưu kết quả ở nơi có thể đọc lại sau khi khởi động. Lưu trữ bền vững trên tệp giải quyết nhu cầu đó bằng cách tổ chức dữ liệu thành các tệp và thư mục trên hệ thống tệp.

Trong module này, lưu trữ tệp không chỉ là gọi một lệnh ghi. Một giải pháp đáng tin cậy còn phải xác định định dạng bản ghi, cách đặt đường dẫn, cách cập nhật mà không làm hỏng dữ liệu, cách phối hợp nhiều tiến trình, cách phát hiện hỏng dữ liệu và cách khôi phục sau sự cố.

## 1. Lưu trữ bền vững trên tệp là gì?

Lưu trữ bền vững trên tệp là cách ghi dữ liệu của ứng dụng thành nội dung có cấu trúc trong các tệp, đặt chúng dưới một thư mục dữ liệu được xác định rõ. Khi ứng dụng cần dùng lại dữ liệu, nó đọc tệp, phân tích nội dung và tái tạo trạng thái cần thiết.

Ví dụ, ứng dụng quản lý công việc có thể lưu:

- Mỗi công việc thành một bản ghi JSON.
- Các thay đổi gần đây vào một tệp nhật ký.
- Một ảnh chụp trạng thái đầy đủ vào thư mục snapshot.
- Các bản sao lưu theo ngày vào một vùng lưu trữ riêng.

Đường dẫn xác định vị trí của dữ liệu; định dạng xác định cách diễn giải byte trong tệp; quy tắc ghi và đọc xác định cách ứng dụng bảo vệ dữ liệu qua các lần chạy.

Trong Java, hai API nền tảng thường dùng là:

- **Path** biểu diễn đường dẫn đến tệp hoặc thư mục. Có thể ghép đường dẫn bằng phương thức **resolve**, chuẩn hóa bằng **normalize** và lấy thư mục cha bằng **getParent**.
- **Files** cung cấp thao tác tạo thư mục, đọc, ghi, sao chép, di chuyển, xóa và kiểm tra thuộc tính tệp.

Ví dụ tạo đường dẫn và thư mục:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path dataRoot = Path.of("data", "task-manager");
Path taskFile = dataRoot.resolve("tasks").resolve("task-42.json");

try {
    Files.createDirectories(taskFile.getParent());
} catch (IOException e) {
    throw new IllegalStateException("Không thể tạo thư mục dữ liệu", e);
}
~~~

**Path.of** tạo đường dẫn theo quy tắc của hệ điều hành đang chạy. **resolve** nối các thành phần đường dẫn mà không cần tự ghép dấu gạch chéo. **createDirectories** tạo cả các thư mục cha còn thiếu và không báo lỗi chỉ vì thư mục đã tồn tại.

Đường dẫn tương đối thường được tính từ thư mục làm việc của tiến trình. Vì thư mục làm việc có thể thay đổi giữa môi trường phát triển, kiểm thử và triển khai, ứng dụng thực tế nên lấy thư mục dữ liệu từ cấu hình hoặc một vị trí đã được quy định rõ. Không nên mặc định rằng thư mục chạy ứng dụng luôn là nơi phù hợp để lưu dữ liệu lâu dài.

## 2. Vấn đề mà lưu trữ tệp giải quyết

### Giữ dữ liệu qua các lần khởi động

Biến Java và đối tượng trong heap chỉ tồn tại trong vòng đời tiến trình. Ghi dữ liệu ra tệp giúp ứng dụng nạp lại trạng thái sau khi khởi động lại, sau khi người dùng đóng ứng dụng hoặc sau khi máy chủ được thay thế.

### Tổ chức dữ liệu có thể kiểm tra và di chuyển

Tệp có thể được sao chép, lưu trữ, kiểm tra bằng công cụ hệ thống và chuyển giữa các môi trường. Một định dạng văn bản như JSON hoặc CSV còn giúp người vận hành quan sát dữ liệu khi xử lý sự cố. Khả năng đọc trực tiếp này hữu ích, nhưng cần đi cùng kiểm soát quyền truy cập và bảo vệ thông tin nhạy cảm.

### Lưu dữ liệu cho ứng dụng nhỏ hoặc thành phần độc lập

Một công cụ dòng lệnh, ứng dụng desktop, bộ đệm cục bộ hoặc dịch vụ chỉ có một tiến trình ghi có thể dùng tệp để lưu cấu hình, trạng thái, bản xuất dữ liệu hay snapshot. Với phạm vi nhỏ và quy tắc truy cập đơn giản, giải pháp này giảm nhu cầu vận hành một hệ quản trị cơ sở dữ liệu riêng.

### Tạo dấu vết để phục hồi

Tệp nhật ký hoặc journal có thể ghi lại các thay đổi theo thứ tự. Nếu ứng dụng dừng giữa chừng, nó có thể đọc lại những bản ghi hợp lệ để dựng lại trạng thái gần nhất. Đây là nền tảng của một số cơ chế khôi phục, nhưng phải thiết kế rõ ràng thứ tự ghi, điểm xác nhận và cách xử lý bản ghi bị cắt cụt.

### Những vấn đề tệp không tự giải quyết

Hệ thống tệp cung cấp thao tác trên tệp và thư mục, nhưng không tự tạo ra giao dịch nhiều bản ghi, ràng buộc dữ liệu, truy vấn phức tạp hay đồng bộ giữa nhiều máy. Một lệnh ghi thành công cũng không đồng nghĩa dữ liệu đã chắc chắn tồn tại sau khi mất điện.

Khi nhiều người dùng hoặc nhiều tiến trình cùng cập nhật dữ liệu, ứng dụng phải tự thiết kế khóa và quy tắc xung đột. Khi dữ liệu lớn, quan hệ phức tạp hoặc cần truy vấn đồng thời, cơ sở dữ liệu thường phù hợp hơn.

## 3. Chọn cách tổ chức tệp và bản ghi

Trước khi viết mã, hãy xác định đơn vị dữ liệu, cách tìm bản ghi và phạm vi cập nhật. Có ba kiểu tổ chức thường gặp:

1. **Một tệp cho toàn bộ trạng thái:** dễ đọc và dễ thay thế nguyên khối; phù hợp khi dữ liệu nhỏ. Mỗi lần cập nhật thường phải đọc, sửa và ghi lại toàn bộ tệp.
2. **Một tệp cho mỗi thực thể:** dễ đọc hoặc thay thế riêng từng bản ghi; phù hợp khi số lượng bản ghi vừa phải. Cần quy tắc đặt tên và xử lý việc tạo, xóa, đổi tên.
3. **Tệp nhật ký nối tiếp:** mỗi thay đổi được ghi thêm vào cuối tệp. Cách này giảm việc ghi lại toàn bộ trạng thái, nhưng cần số thứ tự, cách nhận diện bản ghi hoàn chỉnh và quy trình tạo snapshot để nhật ký không tăng vô hạn.

Ví dụ cấu trúc thư mục:

~~~text
data/
└── task-manager/
    ├── records/
    │   ├── task-42.json
    │   └── task-43.json
    ├── journal/
    │   └── changes.log
    ├── snapshots/
    │   └── snapshot-000120.json
    └── backups/
        └── backup-2026-12-01/
~~~

Cấu trúc này tách bản ghi hiện hành, lịch sử thay đổi, snapshot và bản sao lưu. Tên thư mục chỉ là ví dụ; ứng dụng nên chọn một cấu trúc nhất quán, có thể giải thích và có thể di chuyển.

Không ghép dữ liệu đầu vào tùy ý thành đường dẫn. Nếu một mã định danh đến từ người dùng, hãy kiểm tra định dạng hoặc chuyển nó thành tên an toàn như UUID. Với dữ liệu nhạy cảm, cần xét cả liên kết tượng trưng (symbolic link): **normalize** loại bỏ thành phần **.** và **..** về mặt cú pháp, nhưng không ngăn một symbolic link dẫn ra ngoài thư mục dữ liệu.

### Chọn định dạng bản ghi

| Định dạng | Điểm mạnh | Điểm cần cân nhắc |
|---|---|---|
| JSON | Dễ đọc, hỗ trợ cấu trúc lồng nhau, phù hợp với cấu hình và bản ghi độc lập | Cần kiểm tra schema; ghi lại toàn bộ tài liệu có thể tốn kém |
| JSON Lines (mỗi dòng một JSON) | Dễ nối thêm bản ghi và xử lý tuần tự | Dòng cuối có thể bị ghi dở; cần xử lý bản ghi không hoàn chỉnh |
| CSV | Dễ trao đổi với bảng tính và công cụ phân tích | Khó biểu diễn dữ liệu lồng nhau; phải xử lý dấu phẩy, dấu nháy và mã hóa |
| Nhị phân có cấu trúc | Có thể nhỏ gọn và nhanh | Khó kiểm tra bằng mắt; phải quản lý phiên bản định dạng và tương thích |

Dù chọn định dạng nào, nên lưu phiên bản schema hoặc định dạng. Ví dụ, trường **formatVersion: 2** cho phép chương trình biết cách diễn giải tệp và quyết định có cần chuyển đổi dữ liệu cũ hay không. Đừng suy luận phiên bản chỉ từ tên tệp hoặc vị trí thư mục.

## 4. Đọc và ghi tệp bằng Path và Files

Với dữ liệu nhỏ, API cấp cao của **Files** giúp mã ngắn gọn:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "settings.json");
String settings = """
        {"theme":"dark","refreshSeconds":30}
        """;

try {
    Files.createDirectories(file.getParent());
    Files.writeString(
        file,
        settings,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );

    String loaded = Files.readString(file, StandardCharsets.UTF_8);
    System.out.println(loaded);
} catch (IOException e) {
    throw new IllegalStateException("Không thể lưu hoặc đọc cấu hình", e);
}
~~~

Các tùy chọn có ý nghĩa khác nhau:

- **CREATE** tạo tệp nếu chưa có.
- **TRUNCATE_EXISTING** làm rỗng nội dung cũ trước khi ghi.
- **APPEND** ghi thêm vào cuối tệp.
- **WRITE** mở tệp để ghi.

Đoạn mã trên phù hợp để minh họa API hoặc lưu dữ liệu có thể tạo lại. Khi dùng **TRUNCATE_EXISTING** cho dữ liệu quan trọng, nếu tiến trình gặp lỗi giữa lúc ghi, tệp cũ có thể đã bị xóa một phần hoặc toàn bộ. Đóng tệp cũng không tự đảm bảo nội dung đã được đẩy xuống thiết bị lưu trữ.

Với bản ghi lớn, có thể dùng **newBufferedReader**, **newBufferedWriter** hoặc **FileChannel** để kiểm soát luồng đọc ghi. Khi dùng bộ đệm, phải **flush** trước khi yêu cầu đồng bộ dữ liệu xuống thiết bị.

## 5. Cập nhật tệp an toàn bằng ghi nguyên tử

Một cách phổ biến để tránh để lộ tệp đang ghi dở là ghi nội dung mới vào một tệp tạm nằm cùng thư mục, đồng bộ nội dung, sau đó di chuyển tệp tạm thành tệp đích bằng thao tác nguyên tử nếu hệ thống tệp hỗ trợ.

Luồng xử lý:

~~~mermaid
flowchart TD
    A["Tạo thư mục cha"] --> B["Tạo tệp tạm cùng thư mục"]
    B --> C["Ghi toàn bộ nội dung vào tệp tạm"]
    C --> D["force dữ liệu và metadata"]
    D --> E["Di chuyển nguyên tử sang tên đích"]
    E --> F["Hoàn tất"]
    C --> G["Lỗi khi ghi"]
    D --> H["Lỗi khi đồng bộ hoặc di chuyển"]
    G --> I["Xóa tệp tạm nếu còn"]
    H --> I
~~~

Ví dụ dưới đây dùng **FileChannel** để ghi hết bộ đệm và gọi **force(true)** trước khi di chuyển:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    if (parent == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, "pending-", ".tmp");
    boolean committed = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        committed = true;
    } finally {
        if (!committed) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Các điểm cần hiểu trước khi dùng:

- Tệp tạm được tạo trong cùng thư mục để giảm nguy cơ hai đường dẫn nằm trên hai hệ thống tệp khác nhau.
- Người đọc chỉ nên mở tệp đích; họ sẽ thấy phiên bản cũ hoặc phiên bản mới nếu thao tác thay thế nguyên tử được hệ thống tệp hỗ trợ.
- **ATOMIC_MOVE** có thể không được hỗ trợ bởi một số provider hoặc hệ thống tệp. Khi đó Java ném **AtomicMoveNotSupportedException**. Với dữ liệu quan trọng, hãy xử lý trường hợp này theo chính sách rõ ràng thay vì âm thầm chuyển sang cách ghi yếu hơn.
- Khi dùng **ATOMIC_MOVE**, hành vi nếu tệp đích đã tồn tại phụ thuộc vào implementation. Cần kiểm tra trên hệ điều hành và hệ thống tệp triển khai thực tế.
- Nếu ghi hoặc di chuyển thất bại, tệp tạm có thể được dọn trong **finally**. Khi tiến trình bị dừng đột ngột, khối **finally** có thể không chạy; lúc khởi động ứng dụng cần có quy tắc nhận diện và dọn tệp tạm cũ.
- Ví dụ này minh họa thay thế một tệp. Nó không tạo giao dịch nguyên tử cho nhiều tệp cùng lúc.

Ghi nguyên tử chủ yếu bảo vệ tính toàn vẹn khi người đọc quan sát một lần thay thế. Nó không tự bảo đảm dữ liệu sống sót sau mọi tình huống mất điện. Việc đồng bộ thư mục chứa mục nhập mới sau thao tác đổi tên còn phụ thuộc hệ điều hành và không có cách portable hoàn toàn bằng Java chuẩn.

## 6. Phân biệt tính nguyên tử và độ bền

Hai khái niệm này thường bị nhầm lẫn:

- **Tính nguyên tử (atomicity):** một thao tác được quan sát như đã xảy ra trọn vẹn hoặc chưa xảy ra. Với thay thế tệp, người đọc tránh nhìn thấy trạng thái ghi dở nếu thao tác đổi tên nguyên tử được hỗ trợ.
- **Độ bền (durability):** dữ liệu đã xác nhận vẫn tồn tại sau sự cố thuộc phạm vi cam kết, chẳng hạn tiến trình dừng hoặc hệ điều hành khởi động lại.

**FileChannel.force(true)** yêu cầu hệ điều hành ghi nội dung và metadata của tệp xuống thiết bị lưu trữ theo hợp đồng của API. Mức bảo đảm cuối cùng còn phụ thuộc filesystem, thiết bị, bộ điều khiển và môi trường lưu trữ. Trên ổ đĩa mạng hoặc thiết bị có bộ nhớ đệm riêng, hành vi có thể khác.

Vì vậy, cần xác định rõ ứng dụng phải chịu được loại sự cố nào. Nếu chỉ cần tránh tệp bị ghi dở khi tiến trình lỗi, ghi tệp tạm rồi đổi tên có thể đủ. Nếu phải bảo vệ dữ liệu trước mất điện, cần thiết kế thứ tự đồng bộ, kiểm tra hành vi trên nền tảng triển khai và có bản sao lưu. Không nên tuyên bố “đã bền vững” chỉ vì **writeString** hoặc **close** không ném lỗi.

## 7. Phối hợp nhiều luồng và nhiều tiến trình

Hai luồng trong cùng JVM hoặc hai tiến trình có thể cùng đọc và cập nhật một tệp. Nếu cả hai cùng đọc phiên bản cũ rồi lần lượt ghi phiên bản mới, cập nhật của bên ghi sau có thể ghi đè cập nhật của bên ghi trước. Đây là lỗi mất cập nhật (lost update).

Với nhiều luồng trong cùng ứng dụng, có thể dùng cơ chế đồng bộ trong JVM. Khi nhiều tiến trình cùng truy cập, có thể dùng khóa tệp qua **FileChannel**:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.nio.file.StandardOpenOption.CREATE;
import static java.nio.file.StandardOpenOption.WRITE;

Path lockPath = Path.of("data", "task-manager", "records.lock");
Files.createDirectories(lockPath.getParent());

try (FileChannel channel = FileChannel.open(lockPath, CREATE, WRITE);
     FileLock lock = channel.lock()) {
    // Đọc trạng thái mới nhất, kiểm tra, cập nhật và ghi trong vùng khóa.
    // Gọi hàm thay thế nguyên tử cho tệp dữ liệu tại đây.
} catch (IOException e) {
    throw new IllegalStateException("Không thể khóa hoặc cập nhật dữ liệu", e);
}
~~~

Khóa nên bao phủ toàn bộ chu trình đọc, kiểm tra và ghi. Chỉ khóa riêng lệnh ghi vẫn có thể để xảy ra mất cập nhật. Nên dùng một tệp khóa ổn định riêng; nếu khóa chính tệp dữ liệu rồi thay thế tệp đó bằng rename, khóa có thể đang gắn với đối tượng tệp cũ.

Khóa tệp Java phụ thuộc hệ điều hành và filesystem, thường có tính chất advisory: mọi tiến trình ghi phải tuân thủ cùng giao thức khóa. Hai vùng khóa chồng lấn trong cùng JVM có thể gây **OverlappingFileLockException**. Hãy kiểm tra hành vi khóa trên môi trường đích và quy định thời gian chờ hoặc cách xử lý khi tiến trình giữ khóa bị treo.

## 8. Kiểm soát toàn vẹn và khôi phục sau sự cố

Một tệp tồn tại chưa chắc chứa dữ liệu hợp lệ. Tệp có thể bị cắt cụt, ghi sai mã hóa, thiếu trường bắt buộc hoặc bị sửa ngoài ứng dụng. Khi đọc, nên kiểm tra theo nhiều lớp:

1. **Kiểm tra cấu trúc:** nội dung có phân tích được theo định dạng không?
2. **Kiểm tra schema:** các trường bắt buộc, kiểu dữ liệu và giới hạn có hợp lệ không?
3. **Kiểm tra phiên bản:** ứng dụng có hiểu phiên bản định dạng này không?
4. **Kiểm tra toàn vẹn:** checksum hoặc mã kiểm tra có khớp không?
5. **Kiểm tra ngữ nghĩa:** các giá trị có thỏa quy tắc nghiệp vụ không?

Checksum như CRC32 hoặc SHA-256 có thể phát hiện hỏng dữ liệu ngoài ý muốn. Nếu cần chống sửa đổi có chủ đích, checksum lưu cạnh dữ liệu không đủ; cần cơ chế xác thực có khóa hoặc chữ ký số và bảo vệ khóa riêng.

Với dữ liệu quan trọng, hãy thiết kế quy trình khởi động và phục hồi trước khi triển khai:

- Đọc snapshot gần nhất và xác minh định dạng, phiên bản, checksum.
- Nếu dùng journal, phát lại các bản ghi có số thứ tự hợp lệ sau snapshot.
- Dừng tại bản ghi cuối bị thiếu hoặc không hợp lệ; không tự coi phần dữ liệu dở là một cập nhật đã xác nhận.
- Nếu dữ liệu chính hỏng, tìm bản sao lưu đã xác minh và ghi rõ trạng thái phục hồi.
- Ghi log chẩn đoán để người vận hành biết ứng dụng đã phục hồi đến phiên bản nào.

Một bản ghi journal có thể chứa số thứ tự, loại thao tác, dữ liệu và checksum. Khi phát lại, ứng dụng kiểm tra số thứ tự để phát hiện thiếu hoặc lặp bản ghi. Định kỳ tạo snapshot để giảm lượng journal phải đọc. Chỉ xóa hoặc rút gọn journal sau khi snapshot mới đã được ghi và xác minh thành công.

## 9. Sao lưu và khôi phục

Sao lưu là một phần của thiết kế lưu trữ, không phải công việc tùy chọn sau khi ứng dụng đã chạy ổn định. Một quy trình hữu ích cần trả lời:

- Sao lưu những tệp nào và theo lịch nào?
- Bản sao lưu được đặt ở đâu, có tách khỏi thiết bị hoặc máy chủ gốc không?
- Làm thế nào để biết bản sao lưu hoàn chỉnh và có thể đọc?
- Giữ bao nhiêu phiên bản và xóa bản cũ theo quy tắc nào?
- Ai có quyền đọc hoặc khôi phục dữ liệu?
- Thời gian và mức mất dữ liệu tối đa chấp nhận được là bao nhiêu?

Không nên sao chép một thư mục đang được cập nhật mà không có giao thức nhất quán. Có thể khóa trong lúc tạo bản sao, hoặc tạo snapshot bất biến trước rồi sao chép snapshot đó. Sau khi sao lưu, hãy kiểm tra checksum và định kỳ diễn tập khôi phục vào một thư mục thử nghiệm. Một bản sao lưu chưa từng được khôi phục thử chưa chứng minh được rằng nó dùng được.

## 10. Kiểm thử hành vi khi có lỗi

Kiểm thử lưu trữ phải quan sát trạng thái trên đĩa, kể cả sau khi tạo lại đối tượng hoặc khởi động lại tiến trình. Với Java, có thể dùng thư mục tạm của JUnit (**@TempDir**) để mỗi bài kiểm thử có vùng dữ liệu riêng.

Các tình huống quan trọng gồm:

| Tình huống | Điều cần xác minh |
|---|---|
| Tệp chưa tồn tại | Ứng dụng tạo đúng thư mục và tệp |
| Ghi rồi đọc lại | Nội dung và kiểu dữ liệu được giữ nguyên |
| Ghi đè phiên bản cũ | Người đọc không thấy nội dung thay thế bị ghi dở |
| Lỗi giữa lúc ghi | Tệp chính vẫn ở trạng thái hợp lệ; tệp tạm được xử lý khi phục hồi |
| Tệp rỗng, bị cắt cụt hoặc sai schema | Ứng dụng báo lỗi rõ và không nạp dữ liệu sai như dữ liệu hợp lệ |
| Hai tiến trình cùng cập nhật | Giao thức khóa ngăn mất cập nhật |
| Không có quyền ghi hoặc hết dung lượng | Lỗi được truyền lên và trạng thái không bị báo thành công |
| Snapshot hoặc backup bị hỏng | Quy trình phát hiện và chọn phương án phục hồi có kiểm soát |
| Định dạng cũ | Ứng dụng từ chối có giải thích hoặc chuyển đổi theo quy tắc đã định |

Ngoài kiểm thử tự động, nên thử trên hệ điều hành và filesystem giống môi trường triển khai. Đặc biệt, kiểm tra **ATOMIC_MOVE**, khóa tệp, quyền truy cập và hành vi khi tiến trình bị dừng ở từng giai đoạn. Không thể mô phỏng đầy đủ mất điện chỉ bằng một bài kiểm thử đơn vị; các cam kết về độ bền cần được kiểm chứng ở cấp môi trường lưu trữ.

## 11. Khi nào nên dùng lưu trữ tệp?

Lưu trữ tệp phù hợp khi dữ liệu có cấu trúc đơn giản, phạm vi truy cập rõ, số lượng người ghi nhỏ và ứng dụng có thể tự quản lý quy trình đọc ghi. Các ví dụ thường gặp là cấu hình, trạng thái cục bộ, snapshot, bản xuất dữ liệu, nhật ký sự kiện hoặc bộ đệm có thể tái tạo.

Hãy cân nhắc cơ sở dữ liệu khi cần nhiều người ghi đồng thời, giao dịch cập nhật nhiều bản ghi, truy vấn linh hoạt, ràng buộc quan hệ, phân quyền chi tiết hoặc đồng bộ giữa nhiều máy. Có thể tiếp tục dùng tệp cho backup và export ngay cả khi dữ liệu chính đã chuyển sang cơ sở dữ liệu.

## 12. Các nguyên tắc cần nhớ

- Chọn thư mục dữ liệu rõ ràng và xây dựng đường dẫn bằng **Path**.
- Chọn định dạng bản ghi có phiên bản; xác thực dữ liệu khi đọc.
- Dùng **Files** cho thao tác cơ bản và **FileChannel** khi cần kiểm soát ghi hoặc đồng bộ.
- Với cập nhật quan trọng, ghi tệp tạm cùng thư mục rồi thay thế bằng thao tác nguyên tử nếu nền tảng hỗ trợ.
- Hiểu sự khác nhau giữa tính nguyên tử và độ bền; **force(true)** là một phần của giao thức, không phải lời hứa tuyệt đối cho mọi thiết bị.
- Dùng khóa ổn định và một giao thức chung nếu nhiều tiến trình có thể ghi.
- Có cách phát hiện dữ liệu hỏng, phục hồi từ snapshot hoặc journal và kiểm thử backup.
- Chọn cơ sở dữ liệu nếu yêu cầu giao dịch và truy cập vượt quá khả năng mà ứng dụng có thể quản lý an toàn bằng tệp.

## Bài tập tự kiểm tra

1. Một ứng dụng lưu cấu hình bằng **Files.writeString** với **TRUNCATE_EXISTING**. Nếu tiến trình dừng giữa lúc ghi, điều gì có thể xảy ra? Hãy đề xuất cách cập nhật an toàn hơn.
2. Vì sao tệp tạm nên được tạo trong cùng thư mục với tệp đích khi dùng **ATOMIC_MOVE**?
3. **FileChannel.force(true)** và **ATOMIC_MOVE** bảo vệ hai khía cạnh nào khác nhau?
4. Hai tiến trình cùng đọc một bản ghi, mỗi tiến trình sửa một trường rồi ghi lại. Vì sao có thể mất cập nhật? Khóa cần bao phủ những bước nào?
5. Nếu dòng cuối của journal bị cắt cụt sau sự cố, ứng dụng nên xử lý dòng đó như thế nào?
6. Hãy nêu một dấu hiệu cho thấy bài toán đã vượt quá phạm vi phù hợp của lưu trữ tệp và nên chuyển sang cơ sở dữ liệu.

Khi trả lời, hãy giải thích cả trạng thái mà người dùng quan sát được và trạng thái thực tế của tệp trên đĩa. Đó là cách phân biệt một thao tác ghi có vẻ thành công với một cơ chế lưu trữ có thể phục hồi sau lỗi.

