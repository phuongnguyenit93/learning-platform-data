# Phân biệt hoàn tất ghi nội dung và đổi tên công bố

Khi cập nhật một tệp dữ liệu quan trọng, ứng dụng thường cần hai thao tác khác nhau: **ghi hoàn chỉnh nội dung của phiên bản mới** và **công bố phiên bản đó dưới tên mà reader sử dụng**. Ghi xong byte vào tệp tạm chưa có nghĩa reader đã nhìn thấy phiên bản mới. Ngược lại, đổi tên tệp thành công cũng không tự chứng minh nội dung đã được ghi bền vững xuống thiết bị.

Một quy trình thay thế an toàn tách hai giai đoạn này. Writer tạo tệp tạm, ghi đủ byte, flush/force theo yêu cầu, đóng tài nguyên và kiểm tra nội dung. Sau đó writer mới đổi tên tệp tạm sang tên đích, thường bằng `Files.move` với `StandardCopyOption.ATOMIC_MOVE` khi filesystem hỗ trợ. Thời điểm đổi tên là điểm công bố (publication point) đối với các lần mở đường dẫn mới; việc bảo đảm dữ liệu còn tồn tại sau mất điện là một vấn đề durability riêng.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi, tổ chức thư mục, ghi nguyên tử và phục hồi sự cố. Các ví dụ dùng Java 11 trở lên. Những đoạn mã minh họa phần thân phương thức và có khai báo ngoại lệ cần thiết.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt hoàn tất ghi nội dung, đồng bộ dữ liệu và công bố tên tệp.
- Giải thích vai trò của buffer, `flush()`, `close()`, `FileChannel.force()` và atomic move.
- Thiết kế quy trình ghi vào tệp tạm cùng filesystem với tệp đích.
- Xác định điểm công bố và trạng thái reader quan sát trước/sau khi thay thế.
- Xử lý lỗi ghi, lỗi đóng, lỗi validation, lỗi move và dọn tệp tạm mà không che lỗi chính.
- Phân tích trạng thái còn lại khi tiến trình dừng ở từng bước.
- Phối hợp nhiều writer và thiết kế phục hồi khi atomic move không được hỗ trợ.

## 1. Hai giai đoạn với hai mục đích khác nhau

Giả sử ứng dụng đang lưu dữ liệu tại `data/current.json`. Reader mở đường dẫn này để lấy trạng thái hiện hành. Khi cần cập nhật, writer có thể ghi phiên bản mới vào một tệp tạm như `data/.current-<id>.tmp`, rồi thay thế `current.json` sau khi dữ liệu đã sẵn sàng.

Hai giai đoạn có mục đích riêng:

| Giai đoạn | Công việc | Kết quả cần đạt |
|---|---|---|
| Hoàn tất nội dung (content completion) | Ghi đủ byte vào tệp tạm, xử lý buffer, force theo yêu cầu, đóng tài nguyên và kiểm tra định dạng | Tệp tạm chứa một phiên bản hoàn chỉnh có thể đọc và xác minh. |
| Công bố (publication) | Di chuyển/đổi tên tệp tạm thành đường dẫn đích | Các lần mở mới theo đường dẫn đích có thể nhìn thấy phiên bản mới theo ngữ nghĩa filesystem. |

Không gộp hai khái niệm này thành một cờ `written=true`. Một tệp có thể đã ghi xong nhưng chưa được công bố; hoặc tên đích có thể đã được thay thế nhưng mức bền vững sau sự cố nguồn điện vẫn phụ thuộc filesystem và thiết bị.

### Minh họa vòng đời

```text
Đường dẫn đích đang chứa phiên bản cũ
                 |
                 v
        Tạo tệp tạm cùng filesystem
                 |
                 v
         Ghi đầy đủ nội dung mới
                 |
                 v
        Flush / force / close
                 |
                 v
       Kiểm tra định dạng và hash
                 |
                 v
       Atomic move sang tên đích
                 |
                 v
      Phiên bản mới được công bố
```

Trước bước move, reader dùng tên đích vẫn thấy phiên bản cũ. Sau khi atomic move thành công, các lần mở mới theo tên đích thấy phiên bản mới. Handle đã mở từ trước có thể tiếp tục tham chiếu đến đối tượng cũ tùy hệ điều hành; hành vi này được phân tích ở phần sau.

## 2. Hoàn tất ghi nội dung có nghĩa là gì?

Một lời gọi `write()` trả về bình thường chưa chắc đã có nghĩa toàn bộ nội dung đã rời khỏi buffer Java hoặc đã được ghi bền vững. Cần phân biệt các lớp đệm và tài nguyên:

1. **Buffer của ứng dụng**: ví dụ `BufferedWriter` giữ dữ liệu trong bộ nhớ Java trước khi chuyển xuống stream bên dưới.
2. **Stream/channel**: nhận byte từ ứng dụng và chuyển yêu cầu I/O đến provider/hệ điều hành.
3. **Page cache và cache thiết bị**: hệ điều hành hoặc thiết bị có thể tạm giữ dữ liệu trước khi ghi xuống phương tiện lưu trữ.
4. **Tệp trong namespace**: tên đường dẫn trỏ đến một đối tượng tệp. Đây là lớp được thay đổi khi rename/move.

Vì vậy, “ghi hoàn tất” cần được định nghĩa theo yêu cầu của ứng dụng. Với một tệp tạm dùng để công bố, quy trình thường yêu cầu:

- Tất cả byte dự kiến đã được chuyển qua các lần `write`.
- Buffer Java đã được flush hoặc tài nguyên writer đã được đóng bình thường.
- Nếu cần durability, gọi `FileChannel.force(true)` trước khi đóng channel.
- Tệp đã qua kiểm tra kích thước, checksum và cấu trúc định dạng.
- Không còn writer nào tiếp tục sửa tệp tạm.

Chỉ khi các điều kiện cần thiết đã đạt, writer mới chuyển sang giai đoạn công bố.

## 3. `write`, `flush`, `close` và `force` không giống nhau

| Thao tác | Vai trò | Điều không nên suy diễn |
|---|---|---|
| `write()` | Chuyển byte/ký tự vào lớp I/O tiếp theo | Không bảo đảm toàn bộ buffer đã được xử lý hoặc dữ liệu đã bền vững. |
| `flush()` | Đẩy dữ liệu đang đệm ở lớp Java xuống stream bên dưới | Không bảo đảm byte đã xuống thiết bị lưu trữ. |
| `close()` | Hoàn tất tài nguyên; writer/stream có buffer thường flush trước khi đóng | Không phải cam kết phổ quát chống mất điện. |
| `FileChannel.force(false)` | Yêu cầu đồng bộ nội dung tệp | Không yêu cầu đồng bộ mọi metadata của tệp. |
| `FileChannel.force(true)` | Yêu cầu đồng bộ nội dung và metadata của tệp | Không tự bảo đảm entry thư mục sau rename đã bền vững trên mọi nền tảng. |
| `Files.move(..., ATOMIC_MOVE)` | Thay đổi namespace trong một thao tác nguyên tử nếu provider hỗ trợ | Không tự force nội dung hoặc bảo đảm durability sau mất điện. |

Với `BufferedWriter`, `flush()` đẩy ký tự đang đệm xuống writer bên dưới. Nếu writer bên dưới là `OutputStreamWriter`, dữ liệu được encode thành byte rồi chuyển tiếp. `close()` thường thực hiện flush và đóng lớp bên dưới. Nếu flush/close thất bại, ứng dụng phải xem thao tác ghi là thất bại.

`FileChannel.force(true)` là yêu cầu đồng bộ mạnh hơn trong Java NIO.2. Nó phù hợp khi ứng dụng cần yêu cầu nội dung và metadata của tệp được cập nhật đến thiết bị lưu trữ. Tuy nhiên, hợp đồng thực tế còn phụ thuộc provider, filesystem, hệ điều hành, bộ điều khiển và cache của thiết bị. Đặc biệt, Java không cung cấp một API di động phổ quát để force entry thư mục sau thao tác rename.

## 4. Vì sao ghi trực tiếp lên tệp đích nguy hiểm?

Giả sử `current.json` chứa trạng thái hợp lệ. Nếu writer mở tệp với `TRUNCATE_EXISTING`, nội dung cũ bị cắt trước khi nội dung mới được ghi xong:

```java
Files.writeString(
        target,
        newContent,
        StandardCharsets.UTF_8,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

Nếu tiến trình dừng giữa lúc ghi, reader có thể thấy tệp rỗng hoặc chỉ có một phần nội dung mới. Phiên bản cũ đã bị mất ngay từ lúc truncate. Nếu dữ liệu không thể tái tạo, đây là rủi ro nghiêm trọng.

Ghi vào một tệp tạm giữ nguyên phiên bản cũ cho đến khi nội dung mới hoàn tất. Nếu ghi hoặc validation thất bại, ứng dụng bỏ tệp tạm và tiếp tục dùng tệp đích cũ. Chỉ bước công bố mới thay đổi tên đích.

## 5. Tạo tệp tạm cùng filesystem với đích

Atomic move thường chỉ có thể được hỗ trợ khi nguồn và đích nằm trên cùng filesystem. Vì vậy, cách đơn giản là tạo tệp tạm trong chính thư mục cha của tệp đích:

```java
Path target = Path.of("data", "current.json").toAbsolutePath().normalize();
Path parent = target.getParent();
Files.createDirectories(parent);

Path temporary = Files.createTempFile(parent, ".current-", ".tmp");
```

Tên tệp tạm nên:

- Không trùng với tên tệp được reader coi là dữ liệu hiện hành.
- Có phần nhận diện rõ để cleanup và giám sát.
- Được tạo duy nhất, tránh hai writer dùng chung một tệp tạm.
- Nằm cùng filesystem với đích nếu cần atomic move.
- Không được reader thông thường quét như một bản ghi đã công bố.

Không đặt tệp tạm trong thư mục `/tmp` chung nếu thư mục đó có thể nằm trên filesystem khác với thư mục dữ liệu. Move giữa hai filesystem có thể thất bại hoặc phải chuyển thành copy rồi delete, không còn bảo đảm atomic.

## 6. Ghi đầy đủ byte vào tệp tạm

`FileChannel.write(ByteBuffer)` có thể ghi ít byte hơn số byte còn lại trong buffer. Writer phải lặp đến khi buffer được tiêu thụ hết. Ví dụ sau ghi payload vào tệp tạm và yêu cầu force trước khi đóng channel:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeAndForce(Path temporary, byte[] payload) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(payload);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }

        channel.force(true);
    }
}
```

Khi thoát khối try-with-resources, `FileChannel` được đóng. Nếu `write` hoặc `force` ném lỗi và `close()` cũng thất bại, ngoại lệ đầu tiên vẫn là ngoại lệ chính, lỗi đóng được lưu trong `getSuppressed()`. Caller không được tiếp tục công bố tệp tạm khi phương thức này ném lỗi.

Với payload lớn, không cần giữ toàn bộ nội dung trong `byte[]`. Có thể đọc từ nguồn theo từng buffer và ghi tuần tự vào channel, đồng thời cập nhật checksum. Quy tắc vẫn như nhau: mọi byte dự kiến phải được ghi hết; sau đó force/close và kiểm tra trước khi move.

## 7. Kiểm tra nội dung trước khi công bố

Việc ghi đủ số byte chỉ xác nhận thao tác truyền byte đã hoàn tất theo các lần write. Tệp vẫn có thể sai định dạng, thiếu bản ghi, chứa length không hợp lệ hoặc không khớp checksum. Trước khi công bố, nên kiểm tra các điều kiện theo format:

- Kích thước bằng giá trị dự kiến hoặc nằm trong giới hạn cho phép.
- Magic number và format version được hỗ trợ.
- Các trường length/offset nằm trong phạm vi tệp và không gây overflow.
- Số bản ghi và ranh giới record hợp lệ.
- Checksum/hash khớp với giá trị được tính từ nội dung.
- Các bất biến nghiệp vụ quan trọng được thỏa mãn.

Với tệp nhỏ, có thể đọc lại toàn bộ để kiểm tra. Với tệp lớn, dùng stream hoặc channel để tính digest và parse tuần tự, tránh nạp toàn bộ payload vào heap. Nếu tệp đã được force và không còn writer nào sửa, việc đọc lại giúp phát hiện lỗi ở lớp ứng dụng trước khi publish.

Ví dụ kiểm tra kích thước tối thiểu và header:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void validateHeader(Path temporary) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary, StandardOpenOption.READ)) {
        if (channel.size() < 16) {
            throw new IOException("File is shorter than the header");
        }

        ByteBuffer header = ByteBuffer.allocate(16);
        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                throw new IOException("Truncated header");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }
        header.flip();
        validateMagicAndVersion(header);
    }
}
```

`validateMagicAndVersion` là hàm do ứng dụng định nghĩa. Validation phải đọc đúng định dạng và từ chối phiên bản không hỗ trợ; không nên tự đoán cấu trúc khi header sai.

## 8. Đổi tên để công bố phiên bản mới

Sau khi tệp tạm đã ghi, force, đóng và kiểm tra thành công, writer mới thực hiện move:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

void publish(Path temporary, Path target) throws IOException {
    Files.move(temporary, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
}
```

Nếu provider hỗ trợ atomic move, thay đổi tên được thực hiện như một thao tác nguyên tử trong namespace. Reader mở đường dẫn đích sẽ thấy phiên bản cũ hoặc phiên bản mới, thay vì nhìn thấy một tệp đích đang được ghi từng phần qua cùng tên đó.

### `ATOMIC_MOVE` có giới hạn

- Provider có thể ném `AtomicMoveNotSupportedException` nếu không hỗ trợ thao tác nguyên tử.
- Atomic move không tự đồng bộ nội dung tệp; cần hoàn tất ghi và force trước đó theo yêu cầu durability.
- Khi đích đã tồn tại, hợp đồng của `Files.move` với `ATOMIC_MOVE` để ngỏ cho implementation quyết định việc thay thế: provider có thể thay tệp đích hoặc ném `IOException`.
- Khi dùng `ATOMIC_MOVE`, các tùy chọn khác có thể bị bỏ qua theo hợp đồng API; không coi `REPLACE_EXISTING` là bảo đảm di động cho việc thay thế nguyên tử.
- Move giữa hai filesystem thường không thể được thực hiện nguyên tử.

Nếu atomic publication là yêu cầu bắt buộc, hãy xem `AtomicMoveNotSupportedException` hoặc lỗi thay thế đích là lỗi cần xử lý. Không tự động fallback sang move thường nếu chưa xác định rõ reader có thể nhìn thấy trạng thái trung gian nào và quy trình phục hồi sẽ xử lý ra sao.

### Điểm công bố

Trước khi `Files.move` hoàn tất, tên đích vẫn đại diện cho phiên bản cũ. Khi move atomic thành công, tên đích đại diện cho phiên bản mới theo namespace của filesystem. Đây là điểm công bố của phiên bản mới.

Điểm công bố không đồng nghĩa mọi reader đang chạy lập tức chuyển sang phiên bản mới. Reader đã mở tệp cũ có thể tiếp tục đọc đối tượng cũ; reader mở lại đường dẫn sau move sẽ phân giải tên mới. Nếu ứng dụng cần reader nhất quán trong suốt một phiên xử lý, reader nên mở một lần và dùng cùng handle đến khi hoàn tất.

## 9. Một phương thức thay thế an toàn

Ví dụ sau kết hợp tạo tệp tạm, ghi đủ byte, force, đóng, validation và atomic move. Nếu bất kỳ bước nào thất bại trước khi công bố, phương thức thử dọn tệp tạm nhưng vẫn giữ nguyên lỗi chính.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void safeReplace(Path requestedTarget, byte[] payload) throws IOException {
    Path target = requestedTarget.toAbsolutePath().normalize();
    if (target.getFileName() == null) {
        throw new IllegalArgumentException("Target must name a file");
    }

    Path parent = target.getParent();
    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".pending-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(payload);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        validatePayload(temporary);

        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (IOException | RuntimeException | Error failure) {
        if (!published) {
            try {
                Files.deleteIfExists(temporary);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}
```

`validatePayload` là hàm của ứng dụng, chịu trách nhiệm parse và kiểm tra định dạng, checksum hoặc bất biến nghiệp vụ. Ví dụ dùng `byte[]` để làm rõ luồng điều khiển; với dữ liệu lớn nên stream từ nguồn vào channel. Nếu đích đã tồn tại, hành vi thay thế với atomic move phụ thuộc provider như đã nêu. Phương thức cố ý không fallback khi atomic move không được hỗ trợ.

Nếu `Files.move` thành công, biến `published` được đặt thành `true` và tệp tạm không còn tên cũ. Nếu ghi, force, close, validation hoặc move thất bại, cleanup được thử. Nếu cleanup cũng thất bại, lỗi cleanup được gắn vào ngoại lệ chính dưới dạng suppressed để không che nguyên nhân ban đầu.

## 10. Trạng thái sau crash ở từng bước

Một quy trình an toàn cần dự đoán trạng thái còn lại nếu tiến trình dừng ở bất kỳ thời điểm nào:

| Thời điểm dừng | Tệp đích | Tệp tạm | Hành động khi khởi động lại |
|---|---|---|---|
| Trước khi tạo tệp tạm | Phiên bản cũ | Không có | Tiếp tục dùng phiên bản cũ. |
| Sau khi tạo tệp tạm | Phiên bản cũ | Tệp rỗng | Nhận diện là staging mồ côi; dọn theo chính sách. |
| Trong lúc ghi | Phiên bản cũ | Nội dung chưa đầy đủ | Không publish; kiểm tra tuổi/lock rồi dọn hoặc cách ly. |
| Sau write, trước force | Phiên bản cũ | Byte đã chuyển qua API nhưng durability chưa được xác nhận | Không publish; kiểm tra hoặc bỏ tệp tạm. |
| Sau force/close, trước validation | Phiên bản cũ | Nội dung đã hoàn tất theo quy trình writer | Chạy validation lại hoặc dọn theo trạng thái operation. |
| Sau validation, trước move | Phiên bản cũ | Tệp tạm hợp lệ | Có thể retry publication nếu manifest/operation xác nhận đây là bản hoàn chỉnh. |
| Trong/ ngay sau move | Tùy trạng thái namespace mà provider bảo đảm | Có thể còn hoặc không còn tên tạm | Đọc tên đích, kiểm tra version/hash; không suy đoán chỉ từ sự tồn tại của temp. |
| Sau move thành công | Phiên bản mới được công bố | Tên tạm không còn | Kiểm tra generation mới và tiếp tục. |

Atomic move giúp tránh trạng thái tên đích trỏ đến một bản ghi đang được copy từng phần trong điều kiện provider hỗ trợ. Nhưng nếu máy mất điện ngay sau move, việc tên mới có còn tồn tại sau khởi động hay không còn phụ thuộc durability của metadata thư mục và filesystem. Java NIO.2 không có API di động chung để force thư mục; hệ thống yêu cầu mức bảo đảm cao phải kiểm thử trên nền tảng triển khai và có backup/khôi phục.

### Không tự động publish mọi tệp tạm còn sót

Một tệp tạm còn tồn tại sau crash có thể là dữ liệu đã ghi xong nhưng chưa được kiểm tra, hoặc dữ liệu bị cắt giữa chừng. Không chỉ dựa vào kích thước hay tên file để quyết định publish. Có thể dùng manifest/operation marker ghi rõ generation, checksum, trạng thái validation và ID giao dịch. Startup recovery phải xác minh nội dung trước khi tiếp tục publication.

## 11. Nhiều writer cùng thay thế một tệp

Hai writer cùng cập nhật `current.json` có thể tạo ra hai tệp tạm hợp lệ rồi lần lượt move vào tên đích. Mỗi move có thể nguyên tử, nhưng chuỗi cập nhật không tự đảm bảo không mất cập nhật: writer chạy sau có thể ghi đè kết quả của writer chạy trước.

Một giao thức đơn giản dùng lock file ổn định:

1. Mở `locks/current.lock` và lấy `FileLock`.
2. Đọc lại phiên bản hiện hành sau khi đã lấy khóa.
3. Tạo dữ liệu mới dựa trên phiên bản mới nhất.
4. Ghi, force, đóng và kiểm tra tệp tạm.
5. Công bố bằng atomic move.
6. Nhả khóa khi hoàn tất.

Mọi tiến trình ghi phải tuân theo cùng giao thức. Không xóa rồi tạo lại lock file trong lúc có tiến trình khác giữ khóa; trên một số filesystem, các tiến trình có thể vô tình khóa hai đối tượng tệp khác nhau cùng tên. `FileLock` cũng có giới hạn phụ thuộc provider và filesystem mạng; cần kiểm thử trong môi trường triển khai.

Nếu dữ liệu có nhiều reader và writer, có thể dùng generation bất biến cùng pointer `CURRENT`. Writer tạo generation mới rồi atomically publish pointer; reader đọc pointer một lần và dùng generation đó trong toàn bộ phiên. Cơ chế này tránh reader ghép dữ liệu từ nhiều generation, nhưng retention phải giữ generation cũ cho đến khi reader hoàn tất.

## 12. Khi không thể atomic move

Nếu provider không hỗ trợ `ATOMIC_MOVE`, ứng dụng cần chọn chính sách rõ ràng:

### Yêu cầu nguyên tử là bắt buộc

Không công bố bằng move thường. Giữ phiên bản đích cũ, báo lỗi và để tệp tạm ở trạng thái có thể dọn/cách ly theo chính sách. Có thể chuyển sang thiết kế generation bất biến và cập nhật một pointer nhỏ nếu filesystem hỗ trợ atomic replacement cho pointer đó.

### Chấp nhận move không nguyên tử có kiểm soát

Chỉ dùng khi nghiệp vụ chấp nhận khả năng reader quan sát trạng thái trung gian hoặc ứng dụng có giao thức phục hồi đủ mạnh. Cần ghi rõ trạng thái có thể xuất hiện, cách reader phát hiện tệp chưa hoàn chỉnh và cách startup recovery chọn bản hợp lệ. Không giả định move thường luôn được triển khai bằng copy rồi delete hoặc luôn có một kiểu hành vi cụ thể; đó là chi tiết provider.

### Dùng generation và manifest

Với nhiều tệp liên quan, tạo một thư mục generation mới, ghi payload/index/manifest, kiểm tra toàn bộ rồi công bố một pointer như `CURRENT`. Reader chỉ dùng generation được pointer chỉ ra. Cách này giảm số đối tượng cần thay thế tại publication point và hỗ trợ rollback, nhưng vẫn cần atomic move hoặc một cơ chế công bố có bảo đảm tương ứng.

## 13. Reader quan sát phiên bản cũ và mới

Thay thế tên tệp không có nghĩa mọi handle đã mở tự chuyển sang đối tượng mới. Trên hệ thống kiểu POSIX, handle cũ thường tiếp tục truy cập đối tượng đã mở trước khi rename; các lần mở mới theo tên đích sẽ truy cập đối tượng mới. Trên Windows, rename/replace có thể bị từ chối nếu handle đang mở không cho phép chia sẻ quyền xóa/đổi tên.

Do đó:

- Reader nên mở tệp một lần cho một phiên xử lý và dùng cùng handle đến khi hoàn tất.
- Nếu reader cần dữ liệu mới nhất, mở lại đường dẫn sau khi publication thành công.
- Không xóa generation cũ ngay khi pointer đổi nếu reader có thể còn dùng handle hoặc chưa mở payload.
- Kiểm thử rename/replace khi reader đang giữ handle trên các hệ điều hành hỗ trợ.

Đường dẫn `Path` chỉ là tên được phân giải khi thao tác. Nó không phải một tham chiếu tự cập nhật đến nội dung mới sau khi move.

## 14. Phân biệt atomicity, visibility và durability

Ba thuộc tính thường bị nhầm lẫn:

| Thuộc tính | Câu hỏi | Cơ chế liên quan |
|---|---|---|
| Atomicity | Reader có thấy một phần của thao tác thay thế hay chỉ trạng thái trước/sau? | Atomic move trong phạm vi provider hỗ trợ. |
| Visibility | Từ thời điểm nào lần mở mới theo tên đích nhìn thấy phiên bản mới? | Publication point khi move thành công. |
| Durability | Sau khi hệ thống crash hoặc mất điện, phiên bản đã công bố có còn tồn tại không? | Force dữ liệu/metadata, độ bền của filesystem và thiết bị, đồng bộ namespace theo nền tảng, backup. |

Atomicity không tự kéo theo durability. `force(true)` cho tệp tạm không tự công bố tên mới. Move atomic không tự force nội dung. Một quy trình lưu trữ bền vững phải kết hợp các cơ chế theo yêu cầu và kiểm thử cả crash tiến trình lẫn mất điện/khởi động lại trên filesystem thật.

## 15. Những lỗi thường gặp

### Công bố trước khi đóng writer

Nếu writer vẫn còn buffer hoặc handle đang mở, reader có thể thấy nội dung chưa hoàn chỉnh hoặc writer tiếp tục sửa đối tượng sau khi rename. Đóng writer và xử lý lỗi close trước khi move.

### Coi `flush()` là force

Flush chỉ đẩy buffer Java xuống lớp bên dưới. Nếu cần durability, dùng `FileChannel.force` theo chính sách và hiểu giới hạn của provider.

### Move tệp tạm từ filesystem khác

Move có thể thất bại hoặc không atomic. Tạo tệp tạm trong cùng thư mục cha với đích.

### Tự fallback sang move thường

Fallback có thể làm thay đổi hợp đồng mà reader dựa vào. Chỉ cho phép khi ứng dụng đã định nghĩa trạng thái trung gian và phục hồi tương ứng.

### Dùng `REPLACE_EXISTING` như bảo đảm thay thế atomic trên mọi provider

Khi dùng `ATOMIC_MOVE`, hành vi với đích đã tồn tại phụ thuộc implementation. Kiểm thử provider thực tế và xác định cách xử lý lỗi.

### Để lỗi cleanup che lỗi ghi/move

Nếu xóa tệp tạm cũng thất bại, gắn lỗi cleanup vào suppressed list của lỗi chính. Không bỏ qua hoặc thay thế nguyên nhân ban đầu.

### Chỉ kiểm tra sự tồn tại của tệp tạm sau crash

Tệp còn tồn tại không có nghĩa nội dung đã hoàn chỉnh. Xác minh manifest, checksum, format version và trạng thái operation trước khi retry publication.

### Công bố nhiều tệp bằng nhiều lần move độc lập

Hai hoặc nhiều move không tạo một giao dịch. Dùng generation/manifest và một điểm công bố chung.

## 16. Quy trình kiểm thử thay thế an toàn

Thử nghiệm trên thư mục tạm và filesystem gần với production. Nên có các trường hợp:

1. Ghi thành công, force/close thành công, validation thành công và atomic move thành công.
2. Lỗi giữa lúc ghi payload; xác nhận tệp đích cũ không đổi.
3. Lỗi khi force hoặc close; xác nhận không công bố tệp tạm.
4. Validation thất bại do sai header, version, length hoặc checksum.
5. Atomic move không được hỗ trợ; xác nhận chính sách không tự fallback ngoài dự kiến.
6. Đích đã tồn tại; xác nhận hành vi thay thế trên provider mục tiêu.
7. Cleanup tệp tạm thất bại; xác nhận lỗi cleanup nằm trong suppressed list.
8. Hai writer cùng cập nhật; xác nhận lock hoặc version check ngăn mất cập nhật.
9. Reader giữ handle trong lúc thay thế; xác nhận hành vi trên Windows và POSIX.
10. Tiến trình dừng sau từng bước; khởi động lại và chạy recovery để chọn bản hợp lệ.
11. Kiểm thử backup/restore để xác nhận có thể khôi phục phiên bản trước.

Ghi nhận Java runtime, hệ điều hành, filesystem, loại volume, kích thước tệp, tùy chọn mở, kết quả move và ngoại lệ đầy đủ. Một bài test trên ổ cục bộ không chứng minh hành vi tương tự trên filesystem mạng hoặc volume container.

## 17. Nguyên tắc thực hành

- Ghi nội dung mới vào tệp tạm và giữ nguyên tệp đích cũ trong suốt giai đoạn chuẩn bị.
- Ghi đủ byte; xử lý partial write; flush/force và close theo yêu cầu.
- Kiểm tra định dạng, kích thước, checksum và bất biến trước khi công bố.
- Tạo tệp tạm cùng filesystem với tệp đích.
- Chỉ coi move là publication point khi thao tác hoàn tất theo hợp đồng provider.
- Không nhầm atomic move với durability; force tệp không tự đồng bộ entry thư mục.
- Giữ nguyên lỗi chính khi cleanup cũng thất bại bằng suppressed exception.
- Dùng lock hoặc giao thức generation khi có nhiều writer.
- Thiết kế recovery cho tệp tạm mồ côi và kiểm thử sau crash.

## Bài tập thực hành

Viết một phương thức `safeReplace(Path target, byte[] content)` tạo tệp tạm trong thư mục cha của `target`, ghi đủ byte bằng `FileChannel`, gọi `force(true)`, đóng channel, kiểm tra header và checksum, rồi công bố bằng `Files.move` với `ATOMIC_MOVE`. Nếu atomic move không được hỗ trợ, phương thức phải báo lỗi và giữ nguyên tệp đích cũ. Nếu cleanup tệp tạm thất bại, thêm lỗi đó vào suppressed list của ngoại lệ chính.

Tiếp theo, viết kiểm thử cho từng điểm dừng: sau khi tạo tệp tạm, giữa lúc ghi, sau force, sau validation và sau move. Khởi động lại chương trình từ các trạng thái còn lại để xác minh reader chỉ chấp nhận tệp đích hoặc generation đã được công bố và kiểm tra hợp lệ.

Cuối cùng, chạy thử với một reader đang giữ tệp đích mở và hai writer cạnh tranh. Ghi nhận khác biệt giữa visibility, atomicity và durability trên filesystem mục tiêu; bổ sung lock/generation nếu cần để bảo vệ cập nhật đồng thời.
