# Ranh giới bảo đảm của ứng dụng, hệ điều hành và thiết bị lưu trữ

Khi một ứng dụng Java ghi dữ liệu vào tệp, lời gọi ghi thành công chưa đủ để kết luận dữ liệu đã an toàn trước mọi sự cố. Dữ liệu có thể mới nằm trong bộ đệm của Java, bộ đệm trang của hệ điều hành hoặc bộ nhớ đệm dễ mất điện của thiết bị. Một lần đổi tên tệp có thể giúp người đọc tránh thấy nội dung ghi dở, nhưng bản thân thao tác đó cũng chưa chắc đã bền vững sau khi máy mất điện.

Muốn thiết kế lưu trữ tệp đáng tin cậy, cần xác định rõ mỗi lớp chịu trách nhiệm gì, thao tác nào tạo ra bảo đảm nào và giới hạn nào vẫn nằm ngoài quyền kiểm soát của ứng dụng. Bài học này tập trung vào bốn lớp: ứng dụng, JVM và thư viện Java, hệ điều hành cùng hệ thống tệp, và thiết bị lưu trữ. Các khái niệm này là nền tảng để lựa chọn định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, đồng bộ dữ liệu, khóa liên tiến trình, kiểm tra toàn vẹn và khôi phục sau sự cố.

## 1. Phân biệt các loại bảo đảm

Từ “đã lưu” thường bị dùng cho nhiều trạng thái khác nhau. Khi thiết kế, hãy tách ít nhất năm thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tính nhìn thấy (visibility) | Tiến trình khác có đọc được nội dung mới không? | Sau khi ghi, lần đọc tiếp theo trả về phiên bản mới. |
| Tính nguyên tử (atomicity) | Người đọc có thể thấy trạng thái ghi dở không? | Người đọc thấy toàn bộ phiên bản cũ hoặc toàn bộ phiên bản mới. |
| Tính bền vững (durability) | Dữ liệu có còn sau khi tiến trình hoặc máy bị dừng đột ngột không? | Bản ghi đã xác nhận vẫn tồn tại sau khi khởi động lại. |
| Tính toàn vẹn (integrity) | Có phát hiện được dữ liệu bị thiếu hoặc hỏng không? | Độ dài và checksum của bản ghi khớp với nội dung. |
| Khả năng khôi phục (recoverability) | Ứng dụng có thể trở lại một trạng thái hợp lệ sau sự cố không? | Phát hiện bản ghi cuối bị cắt và khôi phục đến bản ghi hợp lệ gần nhất. |

Một thao tác có thể cung cấp một thuộc tính mà không cung cấp các thuộc tính còn lại. Ví dụ, `Files.move` với `ATOMIC_MOVE` có thể giúp thay thế tên tệp nguyên tử trên một hệ thống tệp hỗ trợ thao tác đó. Điều này không tự động chứng minh dữ liệu đã được đẩy khỏi bộ đệm của thiết bị. Tương tự, `FileChannel.force(true)` yêu cầu đồng bộ nội dung và metadata của tệp theo hợp đồng API, nhưng không biến nhiều tệp thành một giao dịch nguyên tử.

Vì vậy, yêu cầu nên được viết thành những câu có thể kiểm chứng, chẳng hạn:

- Sau khi hàm `save` trả về thành công, tiến trình khác đọc được một phiên bản hoàn chỉnh.
- Nếu tiến trình chết giữa lúc ghi, phiên bản cũ vẫn còn hoặc lần khởi động sau phát hiện được tệp tạm.
- Nếu máy mất điện sau khi ứng dụng xác nhận giao dịch, dữ liệu đã xác nhận phải được giữ lại trong phạm vi hệ điều hành và phần cứng triển khai hỗ trợ.
- Nếu một byte bị thay đổi ngoài dự kiến, ứng dụng phát hiện được trước khi dùng dữ liệu.

## 2. Bốn lớp và ranh giới trách nhiệm

### 2.1. Lớp ứng dụng

Ứng dụng quyết định ý nghĩa của dữ liệu và thời điểm một thay đổi được xem là đã cam kết. Ứng dụng phải:

- Xác định cấu trúc bản ghi, phiên bản định dạng, thứ tự ghi và điều kiện hợp lệ.
- Chọn ranh giới giao dịch: một bản ghi, một snapshot hay một nhóm tệp liên quan.
- Không công bố trạng thái thành công trước khi hoàn tất các bước đồng bộ mà hợp đồng của ứng dụng yêu cầu.
- Xử lý lỗi một cách tường minh; không bỏ qua `IOException` rồi tiếp tục coi dữ liệu là đã lưu.
- Điều phối các tiến trình ghi đồng thời bằng khóa hoặc giao thức phối hợp.
- Kiểm tra dữ liệu khi đọc và xây dựng quy trình phục hồi khi phát hiện trạng thái dở dang.
- Tạo và kiểm tra bản sao lưu theo chính sách lưu giữ đã chọn.

Ứng dụng không thể tự suy ra dữ liệu đã nằm trên môi trường lưu trữ không mất điện chỉ từ việc một lời gọi `write` trả về. Nó cũng không thể bảo đảm tính nhất quán giữa nhiều tệp nếu chỉ cập nhật lần lượt từng tệp mà không có giao thức giao dịch.

### 2.2. JVM và thư viện Java

Lớp Java cung cấp API để thao tác với đường dẫn, luồng byte, bộ đệm và kênh tệp:

- `Path` biểu diễn đường dẫn và hỗ trợ ghép, chuẩn hóa đường dẫn. Nó không chứng minh tệp tồn tại, có quyền truy cập hay nằm trên thiết bị cục bộ.
- `Files` cung cấp thao tác tạo, đọc, ghi, di chuyển, xóa và truy vấn metadata.
- `BufferedOutputStream`, `BufferedWriter` và các bộ đệm tương tự có thể giữ dữ liệu trong bộ nhớ tiến trình trước khi chuyển xuống hệ điều hành. Cần `flush()` để đẩy bộ đệm của lớp đó xuống luồng bên dưới; `flush()` vẫn không đồng nghĩa với đồng bộ vật lý.
- `FileChannel.force(boolean)` yêu cầu hệ điều hành đồng bộ cập nhật của tệp với thiết bị lưu trữ theo hợp đồng Java. Tham số `true` yêu cầu đồng bộ cả metadata của tệp; `false` chỉ yêu cầu đồng bộ nội dung.
- `FileLock` cung cấp khóa vùng tệp. Hành vi và mức cưỡng chế phụ thuộc hệ điều hành; thiết kế nên coi đây là cơ chế phối hợp mà mọi tiến trình ghi đều phải tuân thủ.

API Java chuẩn cố gắng cung cấp giao diện thống nhất, nhưng không thể làm cho mọi hệ thống tệp, thiết bị và nền tảng có cùng một mức bảo đảm. Một thao tác có thể được hỗ trợ trên hệ thống này nhưng bị từ chối hoặc có ngữ nghĩa khác trên hệ thống khác.

### 2.3. Hệ điều hành và hệ thống tệp

Hệ điều hành nhận yêu cầu từ tiến trình, quản lý bộ đệm trang, lịch ghi, metadata và thứ tự cập nhật trên hệ thống tệp. Một lời gọi ghi có thể hoàn tất khi dữ liệu mới được sao chép vào bộ đệm của kernel. Kernel có thể ghi dữ liệu xuống thiết bị sau đó.

Hệ thống tệp còn quyết định cách thực hiện đổi tên, cấp phát block, cập nhật thư mục và phục hồi metadata sau sự cố. Một số hệ thống tệp có journal cho metadata; một số cấu hình có thể journal cả dữ liệu hoặc dùng cơ chế copy-on-write. Những cơ chế này giúp bảo vệ cấu trúc hệ thống tệp theo phạm vi riêng của chúng, nhưng không nhất thiết bảo vệ tính nhất quán logic của định dạng ứng dụng.

Các bảo đảm còn phụ thuộc loại hệ thống tệp, tùy chọn mount, giao thức mạng, driver, phiên bản hệ điều hành và cách thiết bị báo hoàn tất lệnh ghi. Không nên suy rộng kết quả kiểm thử trên một máy sang mọi môi trường triển khai.

### 2.4. Thiết bị lưu trữ và bộ điều khiển

Ổ SSD, HDD, bộ điều khiển RAID, thiết bị USB, volume ảo hóa và dịch vụ lưu trữ từ xa có thể có các lớp cache riêng. Thiết bị có thể báo hoàn tất trước khi dữ liệu thực sự nằm trên môi trường không mất điện, tùy giao thức và cấu hình. Bộ nhớ đệm có pin hoặc cơ chế bảo vệ mất điện có thể tăng độ an toàn; cache dễ mất điện có thể làm giảm bảo đảm.

Ngay cả khi một lần đồng bộ hoàn tất, thiết bị vẫn có thể gặp lỗi firmware, lỗi controller, bad block, hỏng cáp, hỏng toàn bộ volume hoặc lỗi vận hành. Một bản sao trên cùng thiết bị không bảo vệ được trước mọi trường hợp đó. Bản sao lưu độc lập và quy trình khôi phục đã thử nghiệm vẫn cần thiết.

## 3. Một lần ghi đi qua những đâu?

Hãy xem luồng ghi đơn giản:

```mermaid
flowchart TD
    A[Ứng dụng tạo bản ghi] --> B[Bộ đệm Java]
    B --> C[System call / kernel]
    C --> D[Bộ đệm trang và hệ thống tệp]
    D --> E[Driver và bộ điều khiển]
    E --> F[Cache của thiết bị]
    F --> G[Môi trường lưu trữ]
```

Các lớp này không phải lúc nào cũng là các bước tách biệt theo cùng một thứ tự trên mọi nền tảng. Sơ đồ chỉ mô tả những nơi dữ liệu có thể đi qua và nơi dữ liệu có thể còn nằm trong bộ đệm.

| Thời điểm | Điều ứng dụng có thể biết | Điều chưa thể kết luận |
|---|---|---|
| Ghi vào bộ đệm Java | Byte đã được chép vào bộ nhớ tiến trình. | Kernel hoặc thiết bị đã nhận dữ liệu. |
| `flush()` bộ đệm Java | Bộ đệm của lớp Java đã chuyển dữ liệu xuống luồng bên dưới. | Dữ liệu đã bền vững sau mất điện. |
| Lời gọi ghi hệ điều hành trả về | Kernel đã chấp nhận số byte được báo ghi thành công. | Dữ liệu đã rời bộ đệm trang hoặc cache thiết bị. |
| `FileChannel.force(true)` trả về | Yêu cầu đồng bộ nội dung và metadata của tệp đã hoàn tất theo hợp đồng nền tảng. | Mọi tầng phần cứng hoặc dịch vụ lưu trữ đều thực thi trung thực yêu cầu đó. |
| Đồng bộ metadata thư mục sau đổi tên | Trên nền tảng hỗ trợ, thay đổi tên trong thư mục được yêu cầu ghi bền vững. | Tất cả tệp liên quan trong nhiều thư mục đã được giao dịch cùng nhau. |

Ứng dụng nên đặt tên cho các mức xác nhận của chính nó. Ví dụ, `BUFFERED` có nghĩa dữ liệu mới chỉ được ghi qua API thông thường; `FILE_FORCED` có nghĩa đã gọi `force`; `PUBLISHED` có nghĩa tên tệp mới đã được công bố; `DURABLE_COMMIT` chỉ nên được dùng khi toàn bộ giao thức đồng bộ cần thiết đã hoàn tất và môi trường triển khai đáp ứng các giả định đã công bố.

## 4. Ghi nguyên tử một tệp bằng tệp tạm

Nếu ứng dụng ghi đè trực tiếp lên tệp đang dùng, một lần dừng đột ngột có thể để lại tệp bị cắt cụt hoặc chứa một phần nội dung mới. Mẫu phổ biến để tránh công bố bản ghi dở là:

1. Tạo tệp tạm trong cùng thư mục với tệp đích.
2. Ghi toàn bộ nội dung vào tệp tạm.
3. Gọi `force(true)` trên kênh của tệp tạm.
4. Di chuyển tệp tạm sang tên đích bằng `ATOMIC_MOVE` nếu hệ thống tệp hỗ trợ.
5. Trên nền tảng cần bảo đảm bền vững của thao tác đổi tên, đồng bộ metadata thư mục bằng cơ chế phù hợp với nền tảng đó.
6. Chỉ xác nhận giao dịch theo mức bảo đảm mà các bước đã thực sự đạt được.

Ví dụ Java:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

public final class AtomicFileWriter {
    private AtomicFileWriter() {}

    public static void replace(Path target, byte[] content) throws IOException {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path directory = absoluteTarget.getParent();
        if (directory == null) {
            throw new IOException("Target must have a parent directory");
        }

        Files.createDirectories(directory);
        Path temporary = Files.createTempFile(
                directory,
                "." + absoluteTarget.getFileName() + ".",
                ".tmp");

        boolean published = false;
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

            try {
                Files.move(
                        temporary,
                        absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException(
                        "File system does not support atomic replacement", unsupported);
            }
            published = true;

            // Directory metadata durability is platform/provider-specific.
            // Apply the platform's directory-sync operation here when required.
        } finally {
            if (!published) {
                Files.deleteIfExists(temporary);
            }
        }
    }
}
```

Mẫu này có một số giới hạn cần hiểu rõ:

- Tệp tạm được tạo trong cùng thư mục để tránh việc di chuyển qua hai hệ thống tệp khác nhau. Một lần move qua filesystem khác thường không thể là rename nguyên tử.
- `ATOMIC_MOVE` có thể không được hỗ trợ. Ví dụ trên chọn báo lỗi để bên gọi quyết định chính sách dự phòng; không âm thầm đổi sang copy rồi move và vẫn tuyên bố nguyên tử.
- Theo đặc tả Java, khi dùng `ATOMIC_MOVE`, các tùy chọn khác có thể bị bỏ qua và hành vi khi đích đã tồn tại phụ thuộc provider. Cần kiểm tra hành vi thay thế trên hệ điều hành và filesystem thực tế. Nếu không thể chứng minh thao tác thay thế nguyên tử, hãy thiết kế giao thức phiên bản hoặc con trỏ riêng thay vì dựa vào giả định.
- `force(true)` áp dụng cho tệp tạm. Để bảo vệ việc đổi tên qua sự cố mất điện, một số nền tảng cần đồng bộ thư mục cha sau move. Java chuẩn không cung cấp một cơ chế directory fsync hoạt động đồng nhất trên mọi nền tảng; có thể cần mã riêng theo hệ điều hành hoặc provider. Nếu bước đó không được thực hiện, hãy mô tả mức bảo đảm thấp hơn.
- Sau khi move thành công nhưng trước khi metadata thư mục bền vững, trạng thái sau mất điện có thể phụ thuộc filesystem. Có thể thấy tên cũ, tên mới hoặc kết quả khác theo đặc tính nền tảng.

Ghi nguyên tử một tệp cũng không tạo giao dịch nguyên tử cho hai hay nhiều tệp. Nếu dữ liệu và chỉ mục được cập nhật riêng, sự cố giữa hai lần cập nhật có thể làm chúng lệch nhau. Khi đó cần một manifest được công bố sau cùng, journal ghi trước, hoặc cấu trúc dữ liệu cho phép tái tạo phần dẫn xuất.

## 5. Chọn định dạng bản ghi và tổ chức thư mục

Định dạng lưu trữ nên giúp ứng dụng nhận diện được phiên bản, phát hiện dữ liệu dở dang và khôi phục có kiểm soát.

### 5.1. Định dạng bản ghi

Với tệp snapshot, có thể dùng JSON, CBOR hoặc định dạng nhị phân có header. Dù chọn định dạng nào, nên cân nhắc lưu:

- Magic bytes để nhận diện đúng loại tệp.
- Số phiên bản schema để biết cách giải mã.
- ID hoặc số thế hệ snapshot.
- Độ dài payload để phát hiện tệp bị cắt.
- Checksum hoặc hash để phát hiện thay đổi ngoài dự kiến.
- Thời điểm tạo và thông tin nguồn nếu nghiệp vụ cần.

Với tệp nhật ký nối tiếp (append-only log), mỗi bản ghi nên có ranh giới rõ ràng, ví dụ `length | sequence | payload | checksum`. Khi đọc, ứng dụng kiểm tra độ dài, số thứ tự và checksum trước khi chấp nhận bản ghi. Nếu bản ghi cuối chưa hoàn chỉnh do tiến trình chết giữa lúc append, ứng dụng có thể dừng ở bản ghi hợp lệ cuối cùng và cắt phần đuôi lỗi theo chính sách đã định.

Checksum như CRC32C phù hợp để phát hiện nhiều lỗi ngẫu nhiên, nhưng không chống được người cố ý sửa dữ liệu. Nếu cần phát hiện giả mạo, dùng MAC có khóa như HMAC hoặc chữ ký số; cần quản lý khóa riêng và xác định mô hình đe dọa. Hash không có khóa chỉ chứng minh nội dung khớp với giá trị hash được lưu cùng, chứ không xác thực người tạo.

### 5.2. Snapshot và nhật ký

Snapshot lưu trạng thái hiện tại và thường được thay thế bằng quy trình tệp tạm. Nhật ký append lưu các thay đổi theo thứ tự và phù hợp khi cần lịch sử hoặc phục hồi tuần tự.

| Kiểu lưu | Ưu điểm | Rủi ro cần xử lý |
|---|---|---|
| Snapshot | Đọc trạng thái nhanh, dễ thay thế nguyên tử một tệp. | Ghi lại nhiều dữ liệu; cần bảo vệ tệp tạm và phiên bản cũ. |
| Append-only log | Ghi tuần tự, có thể phục hồi bằng cách phát lại bản ghi. | Bản ghi cuối có thể bị cắt; cần framing, checksum và chính sách đồng bộ. |
| Snapshot + log | Phục hồi nhanh hơn log dài, giữ được các cập nhật gần nhất. | Phải xác định chính xác log nào thuộc snapshot nào và thời điểm cắt log. |

Khi ghi log, gọi `force` sau mỗi bản ghi cho độ bền cao hơn nhưng tăng độ trễ và giảm thông lượng. Có thể gom nhiều bản ghi thành một batch, nhưng khi đó hợp đồng phải nói rõ cửa sổ dữ liệu có thể mất nếu sự cố xảy ra. Không nên xác nhận từng giao dịch là bền vững nếu chúng mới chỉ nằm trong batch chưa đồng bộ.

### 5.3. Cấu trúc thư mục

Một cấu trúc có thể dùng:

```text
data/
  current/
    snapshot-000042.dat
    manifest.json
  journal/
    segment-000043.log
    segment-000044.log
  tmp/
  backup/
    snapshot-000039.dat
```

Tên và phân vùng thực tế phụ thuộc quy mô ứng dụng. Các nguyên tắc quan trọng là:

- Dùng đường dẫn gốc cấu hình rõ ràng; tránh phụ thuộc ngầm vào working directory của tiến trình.
- Tạo tệp tạm gần tệp đích nếu cần rename nguyên tử.
- Giữ tên tệp ổn định, có quy tắc phiên bản hoặc số thứ tự có thể sắp xếp.
- Không dùng tên do người dùng cung cấp trực tiếp làm đường dẫn mà không kiểm tra. Chuẩn hóa đường dẫn và xác định rõ cách xử lý symlink, quyền thư mục và đường dẫn thoát khỏi thư mục gốc.
- Tách dữ liệu chính, nhật ký, tệp tạm và bản sao lưu để quy trình dọn dẹp không xóa nhầm dữ liệu đang hoạt động.
- Không xóa tệp khóa dùng chung khi vẫn có tiến trình có thể đang giữ khóa trên tệp đó.

## 6. Khóa liên tiến trình và nhiều người ghi

Ghi nguyên tử giúp người đọc không thấy một số trạng thái ghi dở, nhưng không tự giải quyết xung đột giữa hai tiến trình. Nếu hai tiến trình cùng đọc phiên bản 10, mỗi tiến trình sửa riêng rồi ghi lại, tiến trình ghi sau có thể ghi đè thay đổi của tiến trình ghi trước.

Java có thể dùng `FileChannel.lock()` để phối hợp qua tệp khóa:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public static void updateUnderLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock ignored = channel.lock()) {
        // Đọc phiên bản mới nhất, kiểm tra điều kiện và ghi bản cập nhật.
    }
}
```

Đoạn mã chỉ minh họa cách giữ khóa trong phạm vi `try`. Một triển khai thực tế cần lưu ý:

- Khóa tệp thường mang tính phối hợp. Mọi tiến trình có quyền ghi phải tuân thủ cùng giao thức.
- `FileLock` khóa một vùng của tệp; nó không tự biến chuỗi đọc-sửa-ghi thành giao dịch nếu một nhánh mã khác bỏ qua khóa.
- Hai luồng trong cùng JVM có thể gặp `OverlappingFileLockException` khi xin vùng khóa chồng lấn thay vì chờ nhau. Có thể cần thêm `ReentrantLock` trong tiến trình.
- Nên dùng một đường dẫn khóa ổn định riêng, chẳng hạn `store.lock`. Nếu khóa chính tệp dữ liệu rồi thay thế tệp bằng rename, tiến trình khác có thể mở inode hoặc đối tượng tệp mới trong khi khóa cũ vẫn gắn với tệp đã bị thay thế.
- Hệ thống tệp mạng có thể có ngữ nghĩa khóa và lỗi kết nối riêng. Phải thử nghiệm trên đúng môi trường triển khai.
- Nếu tiến trình chết, hệ điều hành thường giải phóng khóa do tiến trình giữ; ứng dụng vẫn cần kiểm tra dữ liệu dở dang khi khởi động lại.

Khóa ngăn cập nhật đồng thời theo giao thức, còn số thế hệ hoặc sequence number giúp phát hiện cập nhật dựa trên phiên bản cũ. Với hệ thống có nhiều máy ghi qua mạng, cần xem xét một dịch vụ điều phối hoặc kho dữ liệu có giao dịch thay vì giả định mọi filesystem đều cung cấp khóa phân tán đáng tin cậy.

## 7. Khôi phục sau sự cố

Khôi phục phải là một phần của định dạng và giao thức ghi, không phải một đoạn xử lý ngẫu hứng sau khi có lỗi. Khi khởi động, ứng dụng có thể thực hiện các bước:

1. Lấy khóa độc quyền hoặc bảo đảm không có writer khác đang hoạt động.
2. Đọc manifest và xác định snapshot được công bố gần nhất.
3. Kiểm tra magic bytes, phiên bản, độ dài và checksum của snapshot.
4. Xác định các đoạn journal thuộc snapshot đó bằng sequence hoặc generation.
5. Đọc tuần tự từng bản ghi; chỉ áp dụng bản ghi có framing, checksum và thứ tự hợp lệ.
6. Nếu phần đuôi bị cắt, áp dụng chính sách đã định: bỏ phần đuôi chưa hoàn chỉnh, giữ nguyên tệp để điều tra hoặc chuyển nó sang khu vực cách ly.
7. Ghi snapshot phục hồi bằng quy trình tệp tạm và công bố manifest sau khi snapshot đã được kiểm tra.
8. Chỉ dọn các tệp tạm hoặc đoạn journal cũ sau khi trạng thái mới đã được công bố và có thể phục hồi.

Hãy thiết kế các bước phục hồi có thể chạy lại an toàn. Nếu ứng dụng chết trong lúc phục hồi, lần khởi động tiếp theo không được làm hỏng snapshot tốt đang có. Các thao tác phát lại nên idempotent hoặc có sequence number để tránh áp dụng cùng một thay đổi hai lần.

Các trạng thái sau sự cố cần được dự liệu:

| Điểm sự cố | Trạng thái có thể còn lại | Hướng xử lý |
|---|---|---|
| Trước khi tạo tệp tạm | Tệp đích cũ còn nguyên. | Dùng phiên bản cũ. |
| Trong khi ghi tệp tạm | Tệp tạm thiếu hoặc có nội dung dở; tệp đích cũ thường vẫn còn. | Kiểm tra và dọn/cách ly tệp tạm. |
| Sau `force` nhưng trước move | Tệp tạm đã được yêu cầu đồng bộ; tên đích vẫn là phiên bản cũ. | Xác minh tệp tạm rồi quyết định tiếp tục hoặc bỏ. |
| Sau move nhưng trước đồng bộ thư mục | Kết quả sau mất điện phụ thuộc filesystem và nền tảng. | Kiểm tra manifest và checksum sau khởi động. |
| Trong khi append log | Bản ghi cuối có thể không đầy đủ. | Dừng ở bản ghi hợp lệ cuối cùng theo framing. |
| Giữa cập nhật hai tệp | Hai tệp có thể thuộc hai thế hệ khác nhau. | Dùng manifest/journal để xác định thế hệ đã cam kết. |

Không nên tự động xóa mọi tệp có hậu tố `.tmp` ngay khi khởi động. Trước hết cần bảo đảm không có tiến trình đang ghi, sau đó phân loại theo tên, thời gian, generation và nội dung. Một tệp tạm có thể chứa dữ liệu cần điều tra hoặc là phần của giao thức phục hồi.

## 8. Bản sao lưu và khả năng khôi phục thực tế

Độ bền của một tệp và khả năng khôi phục của cả hệ thống là hai mục tiêu khác nhau. Đồng bộ tệp không bảo vệ trước xóa nhầm, lỗi logic ghi đè dữ liệu tốt, mã độc, mất thiết bị hoặc sự cố toàn vùng.

Một chính sách backup nên xác định:

- **Phạm vi:** snapshot, journal, manifest, cấu hình và khóa cần thiết để giải mã dữ liệu.
- **Tính nhất quán:** backup phải đại diện cho một generation hợp lệ. Có thể tạm dừng writer, lấy khóa snapshot, dùng cơ chế snapshot của filesystem hoặc sao chép từ một bản snapshot bất biến.
- **Độc lập:** giữ ít nhất một bản sao trên thiết bị hoặc miền lỗi khác. Nếu mọi bản sao cùng volume, lỗi volume có thể làm mất tất cả.
- **Lưu giữ:** số phiên bản, thời gian giữ, chính sách xóa và yêu cầu lưu trữ ngoài máy.
- **Bảo mật:** quyền truy cập, mã hóa khi lưu trữ và quản lý khóa mã hóa.
- **Khôi phục:** tài liệu hóa các bước restore, kiểm tra checksum sau khi khôi phục và đo thời gian phục hồi.

Sao chép thư mục đang có writer hoạt động có thể tạo backup không nhất quán: snapshot đến từ thời điểm này nhưng journal đến từ thời điểm khác. Cần dùng một giao thức tạo điểm nhất quán hoặc sao lưu từ một snapshot đã đóng băng. Backup chỉ được xem là hữu ích khi đã thử khôi phục định kỳ trên môi trường riêng.

## 9. Kiểm thử đúng ranh giới bảo đảm

Unit test cho hàm serialize/deserialize là cần thiết nhưng chưa đủ để kiểm chứng độ bền. Nên kiểm thử theo các lớp:

| Loại kiểm thử | Cách thực hiện | Điều cần xác nhận |
|---|---|---|
| Định dạng | Cắt byte, đổi checksum, đổi version, tạo bản ghi quá dài. | Parser từ chối hoặc phục hồi đúng theo hợp đồng. |
| Lỗi I/O | Dùng filesystem giả hoặc wrapper để ném lỗi ở từng lần ghi, force, move và delete. | Ứng dụng không xác nhận thành công khi giao thức chưa hoàn tất. |
| Dừng tiến trình | Dừng tiến trình ở các điểm giữa ghi tạm, force, move và cập nhật manifest. | Lần chạy sau tìm được trạng thái hợp lệ. |
| Đồng thời | Chạy nhiều thread và nhiều process cùng cập nhật. | Không mất cập nhật ngoài chính sách; khóa được giải phóng sau khi process chết. |
| Nền tảng | Chạy trên filesystem, hệ điều hành và loại volume thực tế. | Atomic move, lock và force có hành vi như giả định. |
| Khôi phục backup | Khôi phục sang thư mục hoặc máy riêng. | Dữ liệu đọc được, checksum đúng và ứng dụng tiếp tục hoạt động. |

Dừng tiến trình không tương đương với mất điện. Khi tiến trình bị kill, kernel và thiết bị vẫn hoạt động và có thể tiếp tục ghi các dirty page. Muốn đánh giá tình huống mất điện cần môi trường thử nghiệm có khả năng cắt nguồn hoặc mô phỏng tầng lưu trữ phù hợp; việc mô phỏng vẫn không thay thế xác nhận từ nhà cung cấp phần cứng và cấu hình triển khai.

Ghi lại các giả định trong tài liệu vận hành: hệ điều hành và phiên bản, filesystem, mount options, loại ổ, cache controller, loại volume, giao thức mạng và phiên bản Java. Khi một trong các yếu tố này thay đổi, cần xem xét chạy lại kiểm thử liên quan.

## 10. Checklist thiết kế trước khi đưa vào vận hành

- [ ] Đã xác định rõ thời điểm ứng dụng trả về thành công và mức bảo đảm tương ứng.
- [ ] Định dạng có version, framing và cách phát hiện dữ liệu thiếu hoặc hỏng.
- [ ] Ghi snapshot qua tệp tạm cùng filesystem và kiểm tra hỗ trợ atomic move.
- [ ] Có chính sách rõ ràng nếu `ATOMIC_MOVE` hoặc thao tác đồng bộ không được hỗ trợ.
- [ ] Đã phân biệt `flush`, ghi hệ điều hành, `force` và đồng bộ metadata thư mục.
- [ ] Các tiến trình ghi dùng chung một giao thức khóa và kiểm soát phiên bản.
- [ ] Quy trình khởi động có thể phát hiện và xử lý trạng thái dở dang một cách an toàn.
- [ ] Backup tạo từ trạng thái nhất quán, nằm ngoài miền lỗi chính và đã thử restore.
- [ ] Đã kiểm thử lỗi I/O, dừng tiến trình, ghi đồng thời và môi trường filesystem đích.
- [ ] Tài liệu vận hành nêu rõ các giả định phần cứng, hệ điều hành và filesystem.

## Kết luận

Ứng dụng kiểm soát cấu trúc dữ liệu, thứ tự cập nhật, giao thức commit và phục hồi. Java cung cấp API để ghi, khóa và yêu cầu đồng bộ. Hệ điều hành cùng filesystem quyết định cách các yêu cầu đó được thực thi và lưu lại metadata. Thiết bị lưu trữ quyết định phần cuối của đường đi dữ liệu, bao gồm cache và khả năng chống mất điện. Không lớp nào tự mình bảo đảm toàn bộ hệ thống.

Thiết kế đáng tin cậy bắt đầu bằng một hợp đồng cụ thể: dữ liệu nào được xem là đã commit, sự cố nào phải chịu được, trạng thái nào có thể phục hồi và môi trường nào đã được kiểm chứng. Khi hợp đồng đó được phản ánh trong định dạng bản ghi, giao thức ghi nguyên tử, khóa, kiểm tra toàn vẹn, backup và bài kiểm thử, ứng dụng mới có thể đưa ra cam kết lưu trữ rõ ràng và có căn cứ.
