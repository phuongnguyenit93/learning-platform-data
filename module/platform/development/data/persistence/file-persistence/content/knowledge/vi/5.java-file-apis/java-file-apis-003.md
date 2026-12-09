# Lựa chọn tùy chọn mở để đọc, ghi, tạo và cắt ngắn tệp

Trong Java, mở một tệp không chỉ là chọn đường dẫn. Ứng dụng còn phải quyết định có quyền đọc hay ghi, có tạo tệp khi chưa tồn tại hay không, có được phép ghi nối tiếp, có cắt nội dung cũ hay phải giữ nguyên, và khi nào dữ liệu cần được đồng bộ. Những quyết định này được biểu diễn bằng các tùy chọn mở (*open options*) như `READ`, `WRITE`, `CREATE`, `CREATE_NEW`, `APPEND` và `TRUNCATE_EXISTING`.

Chọn sai tùy chọn có thể gây mất dữ liệu ngay tại thời điểm mở tệp. Ví dụ, `TRUNCATE_EXISTING` làm tệp rỗng khi mở để ghi; `CREATE_NEW` giúp tạo tên tệp độc quyền và tránh ghi đè một tệp đã tồn tại; `APPEND` hướng các lần ghi đến cuối tệp. Trong Java, các tùy chọn này được dùng với `Files.newByteChannel`, `FileChannel.open`, `Files.newOutputStream`, `Files.newBufferedWriter` và các API liên quan.

## 1. Open option là gì?

Các tùy chọn mở là những giá trị triển khai `OpenOption`, được truyền cho API mở tệp để mô tả cách ứng dụng muốn truy cập tệp. Nhóm tùy chọn chuẩn phổ biến nhất là enum `StandardOpenOption` trong `java.nio.file`.

```java
import java.nio.file.StandardOpenOption;

StandardOpenOption.READ;
StandardOpenOption.WRITE;
StandardOpenOption.CREATE;
```

Một lời gọi có thể nhận nhiều tùy chọn:

```java
FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND
);
```

Các tùy chọn được kết hợp để tạo ra chế độ mở. Chúng không phải tất cả đều tương thích với nhau; một số tổ hợp có ý nghĩa mâu thuẫn hoặc phụ thuộc provider hệ thống tệp. Vì vậy, hãy chọn theo mục đích thao tác, kiểm tra hợp đồng API và xử lý lỗi khi mở.

## 2. Các tùy chọn chuẩn thường dùng

| Tùy chọn | Ý nghĩa | Lưu ý quan trọng |
|---|---|---|
| `READ` | Mở để đọc | Thường là mặc định của `FileChannel.open` và `Files.newByteChannel` khi không truyền tùy chọn |
| `WRITE` | Mở để ghi | Nếu tệp chưa tồn tại, thường cần thêm `CREATE` hoặc `CREATE_NEW` |
| `APPEND` | Ghi dữ liệu ở cuối tệp | Dùng cùng quyền ghi; không đồng nghĩa với một giao dịch nhiều bản ghi là nguyên tử |
| `CREATE` | Tạo tệp nếu chưa tồn tại | Nếu tệp đã tồn tại, nội dung cũ được giữ trừ khi có thêm `TRUNCATE_EXISTING` |
| `CREATE_NEW` | Chỉ tạo tệp mới; thất bại nếu tên đã tồn tại | Kiểm tra tồn tại và tạo được thực hiện nguyên tử theo hợp đồng của tùy chọn |
| `TRUNCATE_EXISTING` | Cắt tệp về độ dài 0 khi mở để ghi | Chỉ có tác dụng khi mở với quyền ghi; có thể làm mất toàn bộ nội dung cũ ngay lúc mở |
| `DELETE_ON_CLOSE` | Yêu cầu xóa tệp khi đóng | Hữu ích cho tệp tạm; không phải cơ chế xóa an toàn hoặc ghi đè dữ liệu |
| `SPARSE` | Gợi ý tạo tệp thưa (*sparse file*) | Chỉ là gợi ý; hệ thống tệp có thể bỏ qua nếu không hỗ trợ |
| `SYNC` | Yêu cầu cập nhật nội dung và metadata được ghi đồng bộ | Có thể tăng đáng kể độ trễ ghi |
| `DSYNC` | Yêu cầu đồng bộ nội dung và metadata cần thiết để đọc lại dữ liệu | Thường ít yêu cầu hơn `SYNC`, nhưng vẫn có chi phí I/O |

`StandardOpenOption` không phải là danh sách duy nhất có thể truyền vào API. Ví dụ, `LinkOption.NOFOLLOW_LINKS` cũng triển khai `OpenOption` và có thể dùng với những API hỗ trợ nó để yêu cầu không đi theo symbolic link cuối đường dẫn. Các provider cũng có thể định nghĩa tùy chọn riêng; khả năng hỗ trợ phải được kiểm tra theo môi trường triển khai.

## 3. Quyền đọc và quyền ghi: `READ`, `WRITE`

`READ` cho phép đọc byte từ tệp. `WRITE` cho phép ghi byte. Một kênh có thể mở với cả hai để đọc và cập nhật tại các vị trí khác nhau.

### Chỉ đọc

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readFile(Path path) throws IOException {
    try (SeekableByteChannel channel = Files.newByteChannel(
            path, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(4096);

        while (channel.read(buffer) != -1) {
            buffer.flip();
            while (buffer.hasRemaining()) {
                byte value = buffer.get();
                process(value);
            }
            buffer.clear();
        }
    }
}
```

`SeekableByteChannel` cho phép đọc tuần tự và thay đổi vị trí trong tệp. Vòng lặp kiểm tra `-1` để nhận biết cuối tệp; sau mỗi lần đọc, `flip()` chuyển bộ đệm sang chế độ tiêu thụ byte, rồi `clear()` chuẩn bị vùng nhớ cho lượt đọc tiếp theo. Hàm `process` trong ví dụ đại diện cho logic xử lý byte của ứng dụng.

### Đọc và ghi cùng một tệp

```java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE)) {
    // Đọc tại vị trí hiện tại, sau đó có thể seek và ghi.
}
```

Tổ hợp này giữ nội dung hiện có. `WRITE` tự nó không có nghĩa là cắt ngắn tệp. Nếu muốn ghi đè một vùng, hãy đặt `position()` đến vị trí cần ghi rồi ghi đúng số byte. Nếu dữ liệu mới ngắn hơn nội dung cũ và muốn bỏ phần đuôi cũ, cần gọi `truncate(newSize)` một cách có chủ đích.

Với `FileChannel`, vị trí đọc/ghi là trạng thái của kênh. Khi cần truy cập ngẫu nhiên, hãy quản lý `position(long)` và kích thước tệp rõ ràng. `truncate(size)` chỉ làm ngắn tệp khi `size` nhỏ hơn kích thước hiện tại; nó không mở rộng tệp khi `size` lớn hơn.

## 4. Tạo tệp: phân biệt `CREATE` và `CREATE_NEW`

Hai tùy chọn này đều có thể tạo tệp khi chưa tồn tại, nhưng hành vi khi tên tệp đã được dùng khác nhau.

### `CREATE`: mở hoặc tạo

```java
try (SeekableByteChannel channel = Files.newByteChannel(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {
    // Ghi vào tệp; nếu tệp đã tồn tại thì giữ nguyên nội dung ban đầu.
}
```

`CREATE` yêu cầu tạo tệp nếu chưa có. Nếu tệp đã tồn tại, ứng dụng mở tệp hiện tại; nội dung không bị cắt chỉ vì có `CREATE`. Nếu muốn cắt tệp cũ, phải kết hợp thêm `TRUNCATE_EXISTING`.

`CREATE` phù hợp khi ứng dụng chấp nhận mở một tệp đã có và có logic riêng để cập nhật nó. Nó không phải cơ chế giành một tên tệp độc quyền.

### `CREATE_NEW`: chỉ tạo nếu chưa tồn tại

```java
try (SeekableByteChannel channel = Files.newByteChannel(
        path,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    // Tệp vừa được tạo mới; bắt đầu ghi nội dung.
}
```

`CREATE_NEW` thất bại nếu tệp hoặc symbolic link tại đường dẫn đã tồn tại. Kiểm tra sự tồn tại và tạo mới được thực hiện như một thao tác nguyên tử theo hợp đồng của tùy chọn, giúp tránh lỗi tranh chấp kiểu “kiểm tra chưa có, tiến trình khác tạo, rồi mình ghi đè”.

Khi tạo tệp tạm có tên duy nhất, `CREATE_NEW` là lựa chọn phù hợp. Trong thực tế, `Files.createTempFile` cũng cung cấp API chuyên dụng để tạo tệp tạm với tên không trùng.

### Tạo thư mục cha

`CREATE` và `CREATE_NEW` chỉ tạo tệp cuối cùng; chúng không tự tạo toàn bộ thư mục cha còn thiếu. Nếu thư mục cha có thể chưa tồn tại, cần chuẩn bị trước:

```java
Path parent = path.toAbsolutePath().normalize().getParent();
if (parent != null) {
    Files.createDirectories(parent);
}
```

`Files.createDirectories` tạo các thư mục cha còn thiếu và không báo lỗi chỉ vì thư mục đã tồn tại. Dù vậy, ứng dụng vẫn cần kiểm tra quyền và bảo đảm đường dẫn nằm trong vùng lưu trữ được phép.

## 5. Cắt ngắn tệp: `TRUNCATE_EXISTING`

`TRUNCATE_EXISTING` làm tệp rỗng khi mở với quyền ghi nếu tệp đã tồn tại. Nếu tệp chưa tồn tại, tùy chọn này không tự tạo tệp; cần kết hợp `CREATE` hoặc `CREATE_NEW`.

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;

static void replaceText(Path path, String text) throws IOException {
    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (OutputStream out = Files.newOutputStream(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        out.write(bytes);
    }
}
```

Trong ví dụ, nội dung mới được chuẩn bị thành byte trước khi mở tệp. Điều này giúp tránh cắt tệp rồi mới phát hiện lỗi ở bước tạo nội dung. Tuy nhiên, nếu quá trình ghi thất bại sau khi tệp đã bị cắt, nội dung cũ vẫn có thể mất và tệp mới có thể chỉ chứa một phần. Với dữ liệu quan trọng, hãy ghi vào tệp tạm, xác minh, đồng bộ rồi công bố bằng thao tác đổi tên phù hợp.

Không nên kết hợp `APPEND` và `TRUNCATE_EXISTING`: một tùy chọn yêu cầu ghi ở cuối, tùy chọn kia yêu cầu xóa nội dung hiện tại. Hãy chọn một chính sách ghi rõ ràng.

## 6. Ghi nối tiếp: `APPEND`

`APPEND` yêu cầu dữ liệu ghi được đặt ở cuối tệp. Nếu tệp chưa tồn tại, thường kết hợp với `CREATE`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendBytes(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
```

`APPEND` hữu ích cho nhật ký sự kiện, log và tệp dữ liệu ghi nối tiếp. Mỗi lần ghi qua kênh ở chế độ append sẽ hướng vị trí ghi về cuối tệp theo ngữ nghĩa của provider.

Tuy nhiên, không nên suy ra rằng một giao dịch gồm nhiều lần gọi `write` luôn được ghi nguyên tử. Hợp đồng Java nêu rõ việc cập nhật vị trí và ghi dữ liệu trong chế độ append có thể phụ thuộc hệ thống và không được bảo đảm là một thao tác nguyên tử trên mọi provider. Nếu nhiều tiến trình cùng ghi, cần một giao thức khóa hoặc một writer duy nhất; nếu bản ghi có nhiều phần, hãy đóng khung bằng độ dài, sequence và checksum để phục hồi nhận biết bản ghi dở.

`APPEND` cũng không thay thế `force`. Nếu ứng dụng chỉ cần ghi log có thể mất một phần khi mất điện, có thể chấp nhận đồng bộ theo lô. Nếu cần xác nhận một giao dịch đã bền vững, hãy gọi `FileChannel.force(false)` hoặc `force(true)` tại ranh giới commit phù hợp.

## 7. Các tổ hợp mở thường gặp

Bảng sau tóm tắt những tổ hợp có ý nghĩa phổ biến:

| Mục tiêu | Tùy chọn | Hành vi |
|---|---|---|
| Đọc tệp có sẵn | `READ` | Mở đọc; lỗi nếu không tìm thấy tệp |
| Ghi vào tệp có sẵn mà giữ nội dung | `WRITE` | Ghi tại vị trí kênh; không tự cắt tệp |
| Đọc và cập nhật tệp có sẵn | `READ`, `WRITE` | Cho phép đọc và ghi theo vị trí |
| Mở hoặc tạo rồi ghi, giữ nội dung cũ | `CREATE`, `WRITE` | Tạo nếu thiếu; nếu đã có thì giữ nội dung |
| Tạo tệp mới độc quyền | `CREATE_NEW`, `WRITE` | Lỗi nếu tên đã tồn tại |
| Ghi thay toàn bộ nội dung | `CREATE`, `WRITE`, `TRUNCATE_EXISTING` | Tạo nếu thiếu; nếu có thì cắt về 0 trước khi ghi |
| Ghi nối tiếp | `CREATE`, `WRITE`, `APPEND` | Tạo nếu thiếu; ghi ở cuối tệp |
| Ghi và yêu cầu đồng bộ nội dung | `CREATE`, `WRITE`, `DSYNC` | Yêu cầu đồng bộ dữ liệu và metadata cần thiết |
| Ghi và yêu cầu đồng bộ nội dung cùng metadata | `CREATE`, `WRITE`, `SYNC` | Yêu cầu đồng bộ cả dữ liệu và metadata |

Đây là các mẫu thường dùng, không phải danh sách tổ hợp hợp lệ cho mọi provider. Đọc tài liệu API của phương thức cụ thể và thử trên hệ thống tệp mục tiêu, đặc biệt khi dùng tùy chọn đồng bộ hoặc tùy chọn riêng của provider.

## 8. Mặc định khác nhau giữa các API

Một nguồn lỗi phổ biến là cho rằng mọi API mở tệp đều có cùng mặc định. Trên thực tế, một số API mặc định đọc, trong khi API xuất dữ liệu mặc định tạo và cắt tệp.

| API khi không truyền tùy chọn | Mặc định chính |
|---|---|
| `Files.newInputStream(path)` | `READ` |
| `Files.newBufferedReader(path, charset)` | `READ` |
| `Files.newByteChannel(path)` | `READ` |
| `FileChannel.open(path)` | `READ` |
| `Files.newOutputStream(path)` | `CREATE`, `TRUNCATE_EXISTING`, `WRITE` |
| `Files.newBufferedWriter(path, charset)` | `CREATE`, `TRUNCATE_EXISTING`, `WRITE` |
| `Files.write(path, bytes)` | `CREATE`, `TRUNCATE_EXISTING`, `WRITE` |

Điều này có nghĩa là một lời gọi đơn giản như `Files.write(path, bytes)` sẽ thay nội dung tệp cũ. Nếu mục đích là nối tiếp, phải truyền rõ `CREATE`, `WRITE`, `APPEND`. Nếu muốn tạo độc quyền, hãy dùng `CREATE_NEW` với API hỗ trợ tùy chọn đó.

Khi viết thư viện hoặc lớp persistence, nên truyền tùy chọn tường minh để người đọc mã có thể thấy chính sách mở tệp ngay tại chỗ gọi. Cũng nên viết kiểm thử xác nhận hành vi khi tệp đã tồn tại và khi chưa tồn tại.

## 9. `SYNC` và `DSYNC`: đồng bộ ngay khi ghi

`SYNC` và `DSYNC` là các tùy chọn yêu cầu cập nhật được ghi đồng bộ theo ngữ nghĩa của hệ thống tệp:

- `SYNC` yêu cầu đồng bộ nội dung và metadata của tệp.
- `DSYNC` yêu cầu đồng bộ nội dung cùng metadata cần thiết để đọc lại dữ liệu.

Chúng khác với `flush()` của luồng có đệm. `flush()` đẩy dữ liệu ra khỏi bộ đệm ứng dụng; `SYNC` và `DSYNC` yêu cầu cơ chế mở tệp thực hiện đồng bộ ở tầng lưu trữ theo cam kết của provider.

Có thể dùng `FileChannel.force(boolean)` khi muốn chọn thời điểm đồng bộ rõ ràng:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {
    ByteBuffer buffer = ByteBuffer.wrap(payload);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }

    channel.force(false); // Đồng bộ nội dung tệp.
}
```

`force(false)` yêu cầu đồng bộ nội dung; `force(true)` yêu cầu đồng bộ cả nội dung và metadata của tệp. Mức bảo đảm thực tế còn phụ thuộc hệ điều hành, hệ thống tệp, thiết bị và việc phần cứng thực hiện đúng lệnh flush. Metadata của thư mục cha sau thao tác tạo hoặc đổi tên tệp là một vấn đề riêng, không nên mặc nhiên cho rằng `force` trên tệp đã đồng bộ thư mục.

Không nên bật `SYNC` hoặc gọi `force` sau từng byte nếu ứng dụng không cần cam kết đó. Chi phí đồng bộ có thể lớn. Hãy đặt ranh giới đồng bộ theo giao dịch hoặc nhóm bản ghi và chỉ xác nhận thành công sau khi thao tác đồng bộ đã hoàn tất.

## 10. `DELETE_ON_CLOSE` và `SPARSE`

### `DELETE_ON_CLOSE`

`DELETE_ON_CLOSE` yêu cầu provider xóa tệp khi kênh hoặc luồng tương ứng được đóng. Nó có thể hữu ích cho dữ liệu tạm mà ứng dụng không cần giữ sau khi hoàn tất.

```java
try (SeekableByteChannel channel = Files.newByteChannel(
        tempPath,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        StandardOpenOption.DELETE_ON_CLOSE)) {
    // Dùng tệp tạm trong phạm vi tài nguyên này.
}
```

Hành vi cụ thể có thể khác theo provider và hệ điều hành; có nền tảng có thể xóa mục tên tệp sớm trong khi handle vẫn mở. Nếu cần bảo đảm dọn tệp tạm sau lỗi, vẫn nên có quy trình cleanup rõ ràng. `DELETE_ON_CLOSE` không ghi đè an toàn dữ liệu trên thiết bị và không thay thế chính sách xóa dữ liệu nhạy cảm.

### `SPARSE`

`SPARSE` là gợi ý cho provider rằng tệp mới có thể được tạo theo dạng thưa. Tệp thưa có các vùng chưa cấp phát vật lý nhưng khi đọc vẫn được quan sát như byte 0. Hệ thống tệp có thể bỏ qua gợi ý nếu không hỗ trợ.

Tùy chọn này chỉ hữu ích với loại dữ liệu có vùng trống lớn, chẳng hạn ảnh đĩa hoặc tệp có cấu trúc truy cập theo vị trí. Không nên dựa vào `SPARSE` để dự đoán chính xác dung lượng vật lý được cấp phát; cần đo và kiểm tra trên hệ thống tệp mục tiêu.

## 11. Ngăn mở symbolic link khi cần

Một `Path` có thể trỏ đến symbolic link. Nếu ứng dụng chỉ được phép thao tác trên tệp thực trong một thư mục gốc, việc tự động đi theo link có thể khiến thao tác đọc, ghi hoặc xóa chạm đến vị trí ngoài dự kiến.

`LinkOption.NOFOLLOW_LINKS` triển khai `OpenOption` và có thể được truyền vào các API mở hỗ trợ nó:

```java
import java.nio.channels.SeekableByteChannel;
import java.nio.file.LinkOption;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (SeekableByteChannel channel = Files.newByteChannel(
        path,
        StandardOpenOption.READ,
        LinkOption.NOFOLLOW_LINKS)) {
    // Yêu cầu không đi theo symbolic link cuối đường dẫn.
}
```

Tùy chọn này không thay thế việc kiểm tra đường dẫn. Nếu thư mục cha có thể bị thay đổi bởi tác nhân khác, vẫn có thể xuất hiện race condition giữa bước kiểm tra và bước mở. Với dữ liệu không tin cậy, hãy chuẩn hóa đường dẫn, kiểm tra nó nằm dưới thư mục gốc được phép, giới hạn quyền ghi thư mục và cân nhắc API/biện pháp nền tảng phù hợp để chống thay đổi đường dẫn đồng thời.

## 12. Lỗi khi mở tệp và cách xử lý

Việc mở tệp có thể thất bại vì tệp không tồn tại, quyền không đủ, tổ hợp tùy chọn không hợp lệ hoặc provider không hỗ trợ tùy chọn.

| Lỗi | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `NoSuchFileException` | Mở đọc hoặc ghi mà tệp chưa tồn tại, không có `CREATE` | Kiểm tra đường dẫn hoặc chọn chính sách tạo phù hợp |
| `FileAlreadyExistsException` | Dùng `CREATE_NEW` nhưng tên đã tồn tại | Sinh tên khác hoặc xử lý xung đột rõ ràng |
| `AccessDeniedException` | Thiếu quyền hoặc tệp đang bị hạn chế truy cập | Kiểm tra quyền, ACL, trạng thái tệp và tài khoản chạy ứng dụng |
| `UnsupportedOperationException` | Provider không hỗ trợ tùy chọn yêu cầu | Chọn hành vi thay thế có chủ đích hoặc báo lỗi cấu hình |
| `IllegalArgumentException` | Tổ hợp tùy chọn không hợp lệ hoặc tham số sai | Sửa tổ hợp và kiểm thử trường hợp biên |
| `IOException` | Lỗi I/O, thiết bị hoặc hệ thống tệp | Ghi nhận ngữ cảnh, không đánh dấu giao dịch thành công |

Không nên bắt mọi lỗi rồi thử lại với một tổ hợp tùy chọn yếu hơn mà không hiểu tác động. Ví dụ, nếu `CREATE_NEW` thất bại vì tệp đã tồn tại, chuyển sang `CREATE` có thể khiến chương trình mở nhầm dữ liệu của tiến trình khác. Nếu `SYNC` không được hỗ trợ, tự bỏ tùy chọn đó có thể làm giảm mức bảo đảm độ bền mà ứng dụng đã hứa.

## 13. Chọn tổ hợp theo tình huống thực tế

### Đọc cấu hình hiện có

Chọn `READ`. Nếu tệp thiếu, trả lỗi cấu hình hoặc áp dụng giá trị mặc định theo nghiệp vụ. Không tự tạo tệp rỗng nếu điều đó có thể che giấu lỗi triển khai.

### Ghi đè một tệp xuất

Chọn `CREATE`, `WRITE`, `TRUNCATE_EXISTING` nếu chấp nhận tệp cũ bị thay thế ngay lúc mở. Nếu cần giữ bản cũ cho đến khi bản mới hoàn chỉnh, hãy ghi tệp tạm và công bố sau.

### Tạo một tệp mới mà không ghi đè

Chọn `CREATE_NEW`, `WRITE`. Nếu tên đã tồn tại, sinh tên khác hoặc báo xung đột. Đây là mẫu thích hợp cho tệp có ID duy nhất, tệp lock hoặc tệp tạm được tạo bằng tên cụ thể.

### Ghi log nối tiếp

Chọn `CREATE`, `WRITE`, `APPEND`. Đóng khung bản ghi để phục hồi phát hiện phần đuôi ghi dở. Nếu nhiều tiến trình cùng ghi, sử dụng khóa hoặc một tiến trình ghi duy nhất và xác định rõ ranh giới commit.

### Cập nhật một vùng trong tệp

Chọn `READ`, `WRITE`, đặt `position` đến vùng cần cập nhật và ghi byte. Nếu kích thước cuối phải giảm, gọi `truncate` sau khi xác định kích thước mới. Nếu cập nhật nhiều trường phải nhất quán với nhau, cân nhắc ghi tệp tạm thay vì sửa tại chỗ.

### Ghi dữ liệu cần xác nhận bền vững

Chọn `WRITE` cùng `FileChannel`, ghi hết bộ đệm rồi gọi `force` ở ranh giới giao dịch. Nếu cần đồng bộ trên từng lần ghi, cân nhắc `SYNC` hoặc `DSYNC` sau khi đo hiệu năng và xác minh provider.

## 14. Checklist trước khi mở tệp

Trước mỗi thao tác, hãy tự kiểm tra:

- Tệp phải tồn tại hay được phép tạo mới?
- Nếu tên đã tồn tại, cần mở lại, từ chối hay thay thế?
- Nội dung cũ phải được giữ, ghi nối tiếp hay cắt về 0?
- Ứng dụng cần đọc, ghi hay cả hai?
- Có nhiều luồng hoặc tiến trình cùng ghi không?
- Có cần ngăn symbolic link hoặc giới hạn đường dẫn trong thư mục gốc không?
- Có cần đồng bộ nội dung/metadata trước khi báo thành công không?
- Nếu mở hoặc ghi thất bại, trạng thái tệp có thể đã thay đổi đến đâu và cách phục hồi là gì?

Một lựa chọn mở rõ ràng giúp người đọc mã hiểu ngay chính sách truy cập tệp. `READ` và `WRITE` xác định quyền; `CREATE` và `CREATE_NEW` xác định cách tạo; `APPEND` và `TRUNCATE_EXISTING` xác định vị trí và ảnh hưởng lên nội dung cũ; `SYNC`, `DSYNC` và `force` xác định yêu cầu đồng bộ. Kết hợp chúng theo đúng mục tiêu nghiệp vụ, kiểm thử cả trường hợp tệp tồn tại lẫn chưa tồn tại, và xử lý lỗi mở tệp một cách tường minh để tránh mất dữ liệu ngoài ý muốn.
