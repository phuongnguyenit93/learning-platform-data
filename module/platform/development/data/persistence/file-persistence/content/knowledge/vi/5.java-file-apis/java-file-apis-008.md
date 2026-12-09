# Phân loại IOException và các lỗi truy cập thường gặp

Khi làm việc với tệp trong Java, nhiều thao tác có thể thất bại vì đường dẫn không tồn tại, quyền truy cập bị từ chối, tên đã được sử dụng, filesystem không hỗ trợ một thao tác hoặc thiết bị lưu trữ gặp lỗi. Các lỗi này thường xuất hiện dưới dạng `IOException` hoặc một lớp con của nó. Nếu bắt tất cả rồi trả về một thông báo chung như “không lưu được tệp”, ứng dụng sẽ khó quyết định có nên yêu cầu người dùng sửa đầu vào, chờ thử lại, phục hồi dữ liệu hay báo lỗi vận hành.

Thiết kế xử lý lỗi tốt bắt đầu bằng việc phân loại theo nguyên nhân và thao tác đang thực hiện. Java NIO cung cấp nhiều exception chuyên biệt như `NoSuchFileException`, `AccessDeniedException`, `FileAlreadyExistsException` và `AtomicMoveNotSupportedException`. Tuy vậy, provider và hệ điều hành có thể ánh xạ cùng một lỗi nền tảng thành các lớp khác nhau. Vì vậy, hãy dùng kiểu exception để nhận diện các trường hợp đã biết, lưu thông tin chẩn đoán, giữ nguyên nguyên nhân gốc và không dựa vào chuỗi thông báo để điều khiển logic.

## 1. IOException là gì?

`IOException` là checked exception trong Java, đại diện cho lỗi phát sinh khi thực hiện thao tác nhập/xuất. Với Java NIO, nhiều phương thức trong `Files`, `FileChannel`, `InputStream` và `OutputStream` khai báo có thể ném `IOException` hoặc lớp con.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] content = Files.readAllBytes(Path.of("data", "snapshot.dat"));
```

Lời gọi trên có thể thất bại vì nhiều lý do: tệp không tồn tại, không có quyền đọc, đường dẫn trỏ đến thư mục, lỗi thiết bị hoặc lỗi provider. `IOException` là lớp gốc để caller biết thao tác I/O thất bại; bản thân nó không nói đầy đủ cách khắc phục.

### 1.1. Exception, runtime exception và lỗi hệ thống

Không phải mọi lỗi liên quan đến đường dẫn đều là `IOException`:

| Loại | Ví dụ | Đặc điểm |
|---|---|---|
| Checked I/O exception | `IOException`, `NoSuchFileException`, `AccessDeniedException` | Caller phải bắt hoặc khai báo `throws`. |
| Runtime exception | `InvalidPathException`, `SecurityException`, `OverlappingFileLockException` | Không cần khai báo; thường phản ánh đầu vào hoặc trạng thái sử dụng API không hợp lệ, tùy trường hợp. |
| Lỗi JVM | `OutOfMemoryError`, `LinkageError` | Không phải lỗi I/O thông thường; không nên bắt `Throwable` để coi như lỗi tệp. |

Ví dụ, `Path.of(...)` có thể ném `InvalidPathException` nếu chuỗi không thể phân tích theo provider. Đây không phải `IOException`. Ngược lại, việc đường dẫn hợp lệ về cú pháp nhưng tệp không tồn tại thường được phát hiện khi truy cập filesystem và có thể tạo ra `NoSuchFileException`.

### 1.2. Lớp cha và lớp con

Nhiều exception chuyên biệt kế thừa từ `FileSystemException`, rồi từ `IOException`:

```text
IOException
└── FileSystemException
    ├── NoSuchFileException
    ├── AccessDeniedException
    ├── FileAlreadyExistsException
    ├── DirectoryNotEmptyException
    ├── NotDirectoryException
    ├── FileSystemLoopException
    └── AtomicMoveNotSupportedException
```

Sơ đồ chỉ nêu các lớp thường gặp, không phải toàn bộ cây exception trong Java. `EOFException`, `InterruptedIOException`, `ClosedByInterruptException` và `FileLockInterruptionException` là những ví dụ khác có quan hệ kế thừa riêng trong hệ thống I/O và NIO.

Khi dùng nhiều `catch`, phải bắt lớp cụ thể trước lớp tổng quát. Nếu bắt `IOException` trước, các nhánh dành cho `NoSuchFileException` hoặc `AccessDeniedException` phía sau sẽ không thể được thực thi.

## 2. Các exception thường gặp khi truy cập tệp

### 2.1. NoSuchFileException

`NoSuchFileException` cho biết một đối tượng cần thiết trong đường dẫn không được tìm thấy. Nguyên nhân có thể là:

- Tệp đích chưa được tạo.
- Một thư mục cha không tồn tại.
- Đường dẫn bị sai hoặc trỏ đến vị trí đã bị di chuyển.
- Symbolic link bị hỏng hoặc đích mà link trỏ tới không tồn tại.
- Một tiến trình khác đã xóa hoặc đổi tên đối tượng trước khi thao tác.

Ví dụ:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static byte[] readRequired(Path path) throws IOException {
    try {
        return Files.readAllBytes(path);
    } catch (NoSuchFileException missing) {
        throw new IOException("Required data file is missing: " + path,
                missing);
    }
}
```

Không nên tự động tạo tệp rỗng mỗi khi đọc gặp `NoSuchFileException`. Với snapshot hoặc journal, việc tệp biến mất có thể là lỗi nghiêm trọng; tạo tệp rỗng có thể khiến ứng dụng khởi động với trạng thái mặc định và làm mất dấu dữ liệu cũ. Chỉ tạo mới khi nghiệp vụ xác định rõ rằng “chưa từng có dữ liệu” là một trạng thái hợp lệ.

Nếu tệp là tùy chọn, có thể xử lý trường hợp thiếu như một kết quả nghiệp vụ riêng. Nhưng hãy phân biệt “không tồn tại” với “không xác định được vì lỗi quyền hoặc I/O”.

### 2.2. AccessDeniedException

`AccessDeniedException` thường xuất hiện khi tiến trình không có quyền thực hiện thao tác, ví dụ:

- Không có quyền đọc tệp.
- Không có quyền ghi vào thư mục cha.
- Tệp hoặc volume ở trạng thái chỉ đọc.
- Chính sách bảo mật hoặc filesystem từ chối thao tác.
- Một số nền tảng từ chối xóa hoặc thay thế tệp đang được tiến trình khác mở.

Ví dụ:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeConfig(Path path, byte[] bytes) throws IOException {
    try {
        Files.write(path, bytes);
    } catch (AccessDeniedException denied) {
        throw new IOException(
                "Cannot write configuration; check directory permissions",
                denied);
    }
}
```

Không nên tự động thử lại liên tục với `AccessDeniedException`. Nếu quyền hoặc chính sách không thay đổi, retry không giúp ích. Hãy kiểm tra quyền thư mục, owner, ACL, trạng thái read-only và tiến trình đang giữ tệp nếu nền tảng có cơ chế khóa tệp.

### 2.3. FileAlreadyExistsException

`FileAlreadyExistsException` thường gặp khi tạo mới một đường dẫn đã tồn tại:

```java
Files.createFile(path);
```

hoặc khi dùng `StandardOpenOption.CREATE_NEW`.

Trường hợp này có thể là xung đột bình thường, không nhất thiết là lỗi hệ thống. Ví dụ, hai tiến trình cùng muốn tạo một ID hoặc tên tệp. Ứng dụng nên quyết định:

- Nếu tên phải duy nhất: từ chối và yêu cầu chọn ID khác.
- Nếu thao tác idempotent: đọc đối tượng hiện có, kiểm tra nội dung/ID và trả kết quả đã tạo trước đó nếu khớp.
- Nếu cần thay thế: dùng giao thức ghi phiên bản mới và công bố nguyên tử, không tùy tiện ghi đè.

### 2.4. DirectoryNotEmptyException và NotDirectoryException

`DirectoryNotEmptyException` xuất hiện khi xóa một thư mục vẫn còn entry bên trong. Ứng dụng cần quyết định có dọn nội dung theo chính sách hay từ chối xóa; không nên tự động xóa đệ quy một thư mục dữ liệu quan trọng chỉ để làm cho thao tác thành công.

`NotDirectoryException` cho biết một thành phần đường dẫn được kỳ vọng là thư mục nhưng thực tế không phải thư mục. Ví dụ `data/archive/2026` không thể được tạo nếu `data/archive` đang là tệp thường.

### 2.5. FileSystemLoopException

`FileSystemLoopException` có thể xuất hiện khi phân giải symbolic link tạo thành vòng lặp. Khi duyệt cây thư mục, ứng dụng cần xác định có theo symbolic link hay không. Nếu theo link, nên có chính sách phát hiện vòng lặp và giới hạn phạm vi duyệt.

### 2.6. AtomicMoveNotSupportedException

`AtomicMoveNotSupportedException` cho biết provider không hỗ trợ thao tác di chuyển nguyên tử được yêu cầu. Trường hợp này thường gặp khi:

- Di chuyển giữa hai filesystem hoặc volume khác nhau.
- Provider không triển khai atomic move.
- Hệ thống lưu trữ không cung cấp ngữ nghĩa cần thiết.

Nếu ứng dụng dựa vào atomic move để công bố snapshot hoặc manifest, không nên âm thầm chuyển sang copy rồi delete mà vẫn tuyên bố thao tác nguyên tử. Hãy chọn chính sách rõ ràng: dừng và báo môi trường không hỗ trợ, hoặc dùng một giao thức phiên bản khác đã được thiết kế và kiểm thử.

### 2.7. EOFException và dữ liệu không đầy đủ

`EOFException` thường xuất hiện khi đọc dữ liệu có cấu trúc nhưng luồng kết thúc trước khi đọc đủ byte mong đợi. Với journal, điều này có thể chỉ ra bản ghi cuối bị cắt do tiến trình dừng giữa lúc ghi.

Không phải mọi EOF đều là lỗi. Khi đọc một stream, EOF bình thường có thể được biểu diễn bằng giá trị `-1`. Nhưng nếu parser đã đọc header khai báo payload dài 100 byte mà chỉ nhận được 60 byte, đó là bản ghi không đầy đủ.

Ứng dụng cần phân biệt EOF bình thường ở ranh giới bản ghi với EOF giữa một bản ghi. Với append-only log, chỉ chấp nhận các bản ghi có framing và checksum hợp lệ; không áp dụng phần đuôi chưa hoàn chỉnh.

## 3. FileSystemException cung cấp thông tin gì?

`FileSystemException` có thể chứa ba thông tin hữu ích:

- `getFile()`: đường dẫn liên quan đến lỗi.
- `getOtherFile()`: đường dẫn thứ hai, ví dụ đích trong một thao tác move.
- `getReason()`: mô tả nguyên nhân do provider cung cấp nếu có.

Ví dụ ghi log:

```java
import java.nio.file.FileSystemException;

static void logFileSystemFailure(FileSystemException error) {
    System.err.println("File: " + error.getFile());
    System.err.println("Other file: " + error.getOtherFile());
    System.err.println("Reason: " + error.getReason());
}
```

`reason` có thể là `null`, khác nhau giữa hệ điều hành hoặc provider, và có thể được bản địa hóa. Không dùng `getReason()` hay `getMessage()` để so khớp chuỗi rồi quyết định nhánh nghiệp vụ. Hãy dùng lớp exception, thao tác đang thực hiện và mã lỗi nền tảng nếu ứng dụng có tích hợp đặc thù.

Thông tin đường dẫn cũng có thể chứa dữ liệu nhạy cảm như tên người dùng, tên khách hàng hoặc cấu trúc thư mục nội bộ. Trong môi trường production, log theo chính sách bảo mật: có thể dùng object ID, loại thao tác và một đường dẫn đã rút gọn thay vì ghi toàn bộ đường dẫn tuyệt đối.

## 4. Phân loại theo thao tác Files

Cùng một exception có ý nghĩa khác nhau tùy thao tác. Bảng sau giúp định hướng điều tra; provider thực tế có thể ném lớp tổng quát hơn.

| Thao tác | Lỗi thường gặp | Câu hỏi cần kiểm tra |
|---|---|---|
| `Files.readAllBytes` | `NoSuchFileException`, `AccessDeniedException`, `IOException` | Tệp có tồn tại? Có phải tệp thường? Có quyền đọc? |
| `Files.newInputStream` | `NoSuchFileException`, `AccessDeniedException` | Đường dẫn có đổi giữa lúc kiểm tra và mở? |
| `Files.write` | `NoSuchFileException`, `AccessDeniedException`, `FileAlreadyExistsException`, `IOException` | Thư mục cha có tồn tại? Có quyền ghi? Đang dùng option nào? |
| `Files.createDirectories` | `FileAlreadyExistsException`, `AccessDeniedException`, `IOException` | Một thành phần đang là tệp thay vì thư mục? |
| `Files.delete` | `NoSuchFileException`, `DirectoryNotEmptyException`, `AccessDeniedException` | Đối tượng còn tồn tại? Có entry con? Có quyền xóa? |
| `Files.move` | `NoSuchFileException`, `FileAlreadyExistsException`, `AtomicMoveNotSupportedException` | Nguồn/đích ở đâu? Có khác filesystem? Đích đã tồn tại? |
| `Files.copy` | `NoSuchFileException`, `FileAlreadyExistsException`, `AccessDeniedException` | Chính sách replace đã rõ chưa? Có đủ dung lượng? |
| `FileChannel.force` | `IOException` | Lỗi đồng bộ xảy ra ở bước nào? Commit có còn chưa rõ không? |
| `FileChannel.lock` | `FileLockInterruptionException`, `OverlappingFileLockException` | Có luồng khác trong JVM giữ vùng khóa? Thread có bị ngắt? |

Đặc biệt, lỗi hết dung lượng thường không có một lớp `NoSpaceLeftException` portable trong Java NIO. Nó có thể xuất hiện dưới dạng `FileSystemException` hoặc `IOException` với reason do hệ điều hành/provider cung cấp. Không nên dựa vào một kiểu exception duy nhất để phát hiện mọi trường hợp đầy đĩa.

## 5. Kiểm tra trước không thay thế xử lý lỗi khi thao tác

Các phương thức như `Files.exists`, `Files.notExists`, `Files.isReadable` và `Files.isWritable` hữu ích để hiển thị trạng thái hoặc tối ưu luồng xử lý. Tuy nhiên, chúng không bảo đảm thao tác tiếp theo chắc chắn thành công.

Ví dụ:

```java
if (Files.exists(path)) {
    byte[] bytes = Files.readAllBytes(path);
}
```

Giữa `exists` và `readAllBytes`, một tiến trình khác có thể xóa, đổi tên hoặc thay thế tệp. Ngoài ra, `Files.exists(path)` trả về `false` cả khi tệp không tồn tại lẫn khi không thể xác định sự tồn tại vì lỗi truy cập hoặc lỗi I/O. `Files.notExists(path)` cũng có thể trả về `false` khi không xác định được. Vì thế hai phương thức có thể cùng trả `false`.

Nếu cần phân biệt “không tồn tại” với các lỗi truy cập, hãy thực hiện thao tác cần thiết và bắt `NoSuchFileException` riêng:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes inspectOptional(Path path) throws IOException {
    try {
        return Files.readAttributes(
                path, BasicFileAttributes.class);
    } catch (NoSuchFileException missing) {
        return null; // Chỉ phù hợp nếu thiếu file là trạng thái hợp lệ.
    }
}
```

Giá trị `null` trong ví dụ chỉ là cách minh họa. Trong mã production, có thể dùng `Optional`, kiểu kết quả riêng hoặc trả về trạng thái domain rõ ràng. Không bắt `IOException` chung rồi trả `null`, vì như vậy sẽ biến lỗi quyền, lỗi thiết bị và lỗi mạng thành “không có tệp”.

## 6. Bắt exception đúng cách

### 6.1. Bắt lớp cụ thể trước lớp tổng quát

Một mẫu xử lý có thể như sau:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static void load(Path path) throws IOException {
    try {
        byte[] bytes = java.nio.file.Files.readAllBytes(path);
        // Decode và validate bytes ở bước tiếp theo.
    } catch (NoSuchFileException missing) {
        // Chỉ xử lý như dữ liệu chưa tồn tại nếu nghiệp vụ cho phép.
        throw missing;
    } catch (AccessDeniedException denied) {
        // Báo lỗi quyền truy cập hoặc cấu hình vận hành.
        throw denied;
    } catch (IOException io) {
        // Lỗi I/O khác: giữ nguyên cause để tầng trên phân tích.
        throw io;
    }
}
```

Không cần bắt exception chỉ để ném lại nguyên trạng nếu không thêm ngữ cảnh hoặc không thực hiện xử lý. Khai báo `throws IOException` thường đơn giản và giữ nguyên thông tin tốt hơn.

### 6.2. Bọc exception ở ranh giới nghiệp vụ

Một tầng lưu trữ có thể chuyển exception kỹ thuật thành lỗi domain, nhưng phải giữ cause:

```java
final class StorageReadException extends RuntimeException {
    StorageReadException(String message, Throwable cause) {
        super(message, cause);
    }
}

static byte[] readSnapshot(Path path) {
    try {
        return Files.readAllBytes(path);
    } catch (IOException error) {
        throw new StorageReadException(
                "Unable to read account snapshot", error);
    }
}
```

Tầng gọi có thể xử lý `StorageReadException` theo ngữ cảnh nghiệp vụ, còn log và telemetry vẫn truy cập được nguyên nhân gốc qua `getCause()`. Không nên bỏ cause hoặc chỉ giữ một chuỗi message.

Nếu cần phân loại domain cụ thể hơn, hãy chuyển đổi có chọn lọc: ví dụ `NoSuchFileException` thành `SnapshotMissing`, `AccessDeniedException` thành `StoragePermissionFailure`, và các lỗi còn lại thành `StorageUnavailable`. Tránh tạo một taxonomy quá chi tiết nếu ứng dụng không có hành động khác nhau cho từng loại.

### 6.3. Không nuốt lỗi

Mẫu nguy hiểm:

```java
try {
    Files.write(path, bytes);
} catch (IOException ignored) {
    // tiếp tục như thể đã ghi thành công
}
```

Nếu ứng dụng tiếp tục sau lỗi ghi, bộ nhớ có thể chứa trạng thái mới trong khi đĩa vẫn chứa trạng thái cũ hoặc một phần dữ liệu. Khi đó caller nhận kết quả thành công giả và lần khởi động sau có thể đọc trạng thái khác.

Nếu lỗi có thể được xử lý tại chỗ, hãy xử lý rõ ràng và chỉ tiếp tục khi đã xác minh trạng thái. Nếu không, truyền lỗi lên tầng có đủ ngữ cảnh để quyết định.

## 7. Retry: lỗi nào có thể thử lại?

Không phải lỗi I/O nào cũng là tạm thời. Retry mù có thể làm tăng tải, che giấu cấu hình sai hoặc áp dụng một thao tác ghi nhiều lần.

| Nhóm lỗi | Chính sách thường phù hợp |
|---|---|
| Đường dẫn không hợp lệ (`InvalidPathException`) | Sửa đầu vào; không retry cùng dữ liệu. |
| Không tìm thấy tệp bắt buộc | Kiểm tra đường dẫn hoặc quy trình tạo dữ liệu; không tự tạo tệp rỗng. |
| Không có quyền truy cập | Sửa quyền hoặc cấu hình; không retry liên tục. |
| Tên đã tồn tại | Xử lý xung đột hoặc xác minh thao tác idempotent. |
| Atomic move không hỗ trợ | Chọn giao thức khác hoặc từ chối môi trường; retry cùng thao tác thường không giúp. |
| Hết dung lượng | Giải phóng dung lượng hoặc tăng volume; retry chỉ sau khi điều kiện thay đổi. |
| Lỗi mạng hoặc thiết bị tạm thời | Có thể retry có giới hạn nếu thao tác an toàn và provider có thể phục hồi. |
| Lỗi trong `force` hoặc append journal | Trạng thái commit có thể chưa rõ; phục hồi/đọc journal trước khi retry. |

### 7.1. Điều kiện để retry an toàn

Trước khi retry, hãy trả lời:

1. Lỗi có thực sự tạm thời không?
2. Thao tác có thể đã hoàn thành một phần không?
3. Nếu chạy lại, có ghi trùng, ghi đè hoặc xóa nhầm không?
4. Có thể xác minh trạng thái hiện tại trước khi thử lại không?
5. Có giới hạn số lần, thời gian chờ và jitter không?

Với thao tác đọc thuần túy trên storage mạng, retry có giới hạn có thể phù hợp. Với thao tác ghi, nên dùng tệp tạm, ID giao dịch ổn định, checksum và giao thức commit để xác định lần trước đã thành công đến đâu.

### 7.2. Backoff có giới hạn

Một chiến lược retry cho lỗi tạm thời có thể tăng thời gian chờ theo cấp số nhân và thêm jitter để nhiều tiến trình không đồng loạt thử lại:

```text
attempt 1: 100 ms + jitter
attempt 2: 200 ms + jitter
attempt 3: 400 ms + jitter
attempt 4: dừng và báo lỗi
```

Đây chỉ là ví dụ chính sách. Giá trị thực tế phụ thuộc latency, SLA và loại storage. Không retry vô hạn trong thread xử lý request. Nếu thread bị interrupt, hãy tôn trọng tín hiệu hủy và khôi phục trạng thái interrupt khi bắt `InterruptedException`:

```java
try {
    Thread.sleep(delayMillis);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IOException("Retry interrupted", interrupted);
}
```

## 8. Lỗi khi ghi: dữ liệu có thể đã thay đổi một phần

Một điểm quan trọng của I/O là exception không đồng nghĩa với rollback. Ví dụ `OutputStream.write` hoặc `FileChannel.write` có thể đã ghi một phần dữ liệu trước khi lần ghi tiếp theo thất bại. `FileChannel.write(ByteBuffer)` cũng không đảm bảo ghi hết buffer trong một lần gọi.

Với `FileChannel`, phải lặp đến khi buffer hết:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, byte[] bytes)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new IOException("Unexpected end while writing");
        }
    }
}
```

Với file channel blocking thông thường, vòng lặp xử lý trường hợp chỉ ghi được một phần. Nếu dùng non-blocking channel, giá trị ghi bằng 0 có thể xảy ra và cần cơ chế chờ readiness phù hợp thay vì quay vòng bận.

### 8.1. Ghi tệp tạm để tránh làm hỏng bản cũ

Đối với snapshot, một quy trình an toàn hơn là:

1. Tạo tệp tạm trong cùng thư mục với tệp đích.
2. Ghi toàn bộ nội dung vào tệp tạm.
3. Đồng bộ nội dung và metadata tệp bằng `FileChannel.force(true)` theo yêu cầu.
4. Đóng kênh và kiểm tra nội dung nếu giao thức cần.
5. Công bố bằng `Files.move` với `ATOMIC_MOVE` nếu provider hỗ trợ.
6. Đồng bộ metadata thư mục bằng cơ chế nền tảng nếu hợp đồng durability yêu cầu.
7. Chỉ xác nhận thành công sau khi các bước bắt buộc hoàn tất.

Nếu một bước thất bại, không được mặc định tệp đích cũ vẫn còn trong mọi tình huống. Hãy dựa vào giao thức đã thiết kế, tên generation, manifest và kiểm tra checksum để xác định trạng thái sau lỗi.

### 8.2. Lỗi khi force và trạng thái chưa rõ

Nếu `force(true)` ném `IOException`, ứng dụng không nên trả thành công. Tuy nhiên, cũng không thể luôn kết luận rằng không byte nào được ghi. Một phần dữ liệu có thể đã đến storage; kết quả thực tế phụ thuộc vị trí lỗi và provider.

Với journal, hãy khởi động lại hoặc quét lại phần đuôi, kiểm tra framing/checksum/sequence và xác định record có được xem là commit theo giao thức hay không. Caller retry bằng cùng transaction ID để tránh áp dụng hai lần.

## 9. Resource handling và suppressed exception

Dùng try-with-resources để đóng stream và channel ngay cả khi thao tác thất bại:

```java
try (var input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

Nếu phần thân ném exception và thao tác `close()` cũng ném exception, exception từ phần thân là primary exception; lỗi đóng được đính kèm trong `getSuppressed()`.

```java
try {
    // thao tác I/O
} catch (IOException primary) {
    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Close failure: " + suppressed);
    }
    throw primary;
}
```

Không tự đóng resource trong `finally` rồi ghi đè exception gốc bằng exception từ `close()`. Try-with-resources xử lý việc này rõ ràng và ít lỗi hơn.

## 10. Chẩn đoán lỗi có ích cho vận hành

Một log tốt cần trả lời được:

- Thao tác nào thất bại: read, write, create, move, delete, lock hay force?
- Đối tượng nghiệp vụ hoặc storage ID nào liên quan?
- Loại exception cụ thể là gì?
- `FileSystemException` có file, otherFile hoặc reason nào?
- Lỗi xảy ra trước hay sau điểm commit?
- Có retry không, đã thử bao nhiêu lần và kết quả xác minh trạng thái là gì?

Ví dụ cấu trúc log:

```text
operation=publish_snapshot
object_id=account-42
exception=AtomicMoveNotSupportedException
source_generation=18
target_generation=19
commit_state=not_published
retryable=false
```

Không ghi nội dung snapshot, token, thông tin cá nhân hoặc toàn bộ đường dẫn tuyệt đối nếu không cần. Message exception có thể chứa đường dẫn và thông tin hệ thống nhạy cảm. Nên giữ stack trace trong log kỹ thuật có kiểm soát truy cập, đồng thời trả lỗi gọn và không tiết lộ chi tiết nội bộ cho client.

## 11. Bảng quyết định xử lý nhanh

| Triệu chứng | Phân loại đầu tiên | Hành động tiếp theo |
|---|---|---|
| Đọc snapshot bắt buộc nhưng không thấy tệp | `NoSuchFileException` | Kiểm tra đường dẫn, generation và backup; không tự tạo snapshot rỗng. |
| Ghi bị từ chối | `AccessDeniedException` hoặc `FileSystemException` | Kiểm tra quyền, ACL, read-only, owner và trạng thái tệp. |
| Tạo ID đã tồn tại | `FileAlreadyExistsException` | Xác minh ID/nội dung hoặc tạo ID mới theo nghiệp vụ. |
| Xóa thư mục thất bại | `DirectoryNotEmptyException` | Kiểm tra nội dung và chính sách retention. |
| Đường dẫn trung gian là tệp | `NotDirectoryException` | Kiểm tra cấu trúc thư mục và tên đích. |
| Rename nguyên tử thất bại | `AtomicMoveNotSupportedException` | Chọn giao thức tương thích đã kiểm thử. |
| Journal cuối không đủ byte | `EOFException` hoặc parser báo thiếu dữ liệu | Dừng ở record hợp lệ cuối và xử lý phần đuôi theo chính sách. |
| `force` thất bại | `IOException` | Xem commit là chưa rõ; phục hồi và kiểm tra journal. |
| Hai luồng khóa chồng lấn | `OverlappingFileLockException` | Bổ sung khóa trong JVM hoặc điều chỉnh vùng khóa. |

Các ánh xạ trong bảng là điểm bắt đầu điều tra. Luôn xem exception thực tế, operation, provider và trạng thái dữ liệu; không suy luận toàn bộ nguyên nhân chỉ từ một triệu chứng.

## 12. Checklist thiết kế xử lý lỗi

- [ ] Bắt exception chuyên biệt trước `IOException` khi cần hành động khác nhau.
- [ ] Phân biệt lỗi đường dẫn, lỗi quyền, xung đột tên, lỗi dữ liệu và lỗi thiết bị.
- [ ] Không dùng chuỗi message hoặc reason để điều khiển logic.
- [ ] Không coi `Files.exists() == false` là bằng chứng chắc chắn tệp không tồn tại.
- [ ] Không nuốt `IOException` rồi tiếp tục báo thành công.
- [ ] Giữ nguyên cause khi bọc exception thành lỗi domain.
- [ ] Log thao tác, object ID, exception class và trạng thái commit theo chính sách bảo mật.
- [ ] Chỉ retry lỗi có khả năng tạm thời, với giới hạn và backoff.
- [ ] Bảo đảm thao tác ghi có thể phục hồi sau partial write hoặc lỗi force.
- [ ] Dùng try-with-resources và giữ thông tin suppressed exception.
- [ ] Kiểm thử lỗi quyền, thiếu tệp, đầy dung lượng, xung đột, move và lỗi storage trên môi trường đích.

## Kết luận

`IOException` là điểm bắt đầu để xử lý lỗi I/O, không phải một nguyên nhân duy nhất. Các lớp con như `NoSuchFileException`, `AccessDeniedException`, `FileAlreadyExistsException` và `AtomicMoveNotSupportedException` giúp nhận diện nhiều tình huống thường gặp. Các lỗi khác có thể chỉ được provider biểu diễn bằng `FileSystemException` hoặc `IOException` tổng quát.

Ứng dụng lưu trữ bền vững cần phân loại theo exception và thao tác, giữ nguyên cause, ghi log đủ chẩn đoán và chỉ retry khi thao tác an toàn. Đặc biệt, lỗi trong lúc ghi hoặc đồng bộ có thể để lại trạng thái một phần hoặc trạng thái commit chưa rõ. Journal có framing, checksum, sequence, transaction ID ổn định và quy trình phục hồi giúp ứng dụng xác định dữ liệu nào hợp lệ trước khi tiếp tục phục vụ.
