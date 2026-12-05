# Xử lý mở tệp thất bại hoặc thao tác đọc ghi chỉ hoàn tất một phần

Thao tác với tệp không phải lúc nào cũng thành công trọn vẹn trong một lần gọi API. Việc mở có thể thất bại do đường dẫn, quyền truy cập, giới hạn file descriptor hoặc filesystem không khả dụng. Sau khi mở thành công, lần đọc có thể trả ít byte hơn số byte yêu cầu; lần ghi qua channel cũng có thể chỉ ghi một phần buffer. Lỗi còn có thể xuất hiện ở giữa quá trình, khi flush hoặc lúc đóng tài nguyên.

Ứng dụng cần phân biệt lỗi mở tệp với lỗi I/O sau khi mở, phân biệt EOF với partial read, và theo dõi chính xác offset đã đọc/ghi. Retry phải dựa trên loại lỗi và trạng thái dữ liệu; retry mù toàn bộ thao tác sau một lần ghi một phần có thể tạo dữ liệu trùng hoặc làm hỏng file.

## 1. Vòng đời của một thao tác file I/O

Một thao tác đọc/ghi thường có các giai đoạn:

1. Xác thực đường dẫn và lựa chọn chế độ mở.
2. Mở file, tạo channel hoặc stream.
3. Đọc/ghi dữ liệu theo từng phần.
4. Kiểm tra số byte đã xử lý và điều kiện kết thúc.
5. Flush dữ liệu buffer nếu API yêu cầu.
6. Đóng channel/stream và xử lý lỗi khi close.
7. Xác nhận tính toàn vẹn hoặc trạng thái commit nếu nghiệp vụ yêu cầu.

Mở thành công chỉ xác nhận rằng runtime đã có được handle cho thao tác tại thời điểm đó. Nó không bảo đảm các lần read/write sau sẽ thành công. Thiết bị có thể hết dung lượng, filesystem có thể mất kết nối, quyền có thể thay đổi hoặc lỗi I/O có thể được phát hiện muộn.

~~~text
Validate path and options
          |
          v
       Open file
       /      \
   failure   success
     |          |
 classify     read/write loop
 and handle       |
                  v
             flush/force
                  |
                  v
                close
                  |
                  v
        verify result / commit
~~~

Mỗi giai đoạn cần có chính sách lỗi riêng. Không gom tất cả thành một catch IOException rồi retry toàn bộ mà không biết thao tác đã đi đến đâu.

## 2. Phân loại lỗi khi mở tệp

Java NIO thường biểu diễn lỗi file bằng các subtype của IOException. Bắt subtype giúp phân biệt lỗi có thể khắc phục bằng cách sửa input với lỗi có thể tạm thời.

| Exception | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| NoSuchFileException | File hoặc thành phần thư mục không tồn tại | Kiểm tra path; tạo thư mục/file nếu đúng nghiệp vụ |
| AccessDeniedException | Không đủ quyền đọc/ghi hoặc policy từ chối | Kiểm tra owner, permission, ACL và identity của process |
| FileAlreadyExistsException | Tạo file với CREATE_NEW nhưng đích đã tồn tại | Xử lý xung đột tên hoặc chọn hành vi idempotent |
| NotDirectoryException | Một thành phần path được kỳ vọng là thư mục nhưng không phải | Sửa cấu trúc path |
| FileSystemException | Lỗi filesystem cụ thể, ví dụ mount hoặc thiết bị | Đọc reason, file và otherFile; đánh giá retry có giới hạn |
| IOException | Lỗi I/O tổng quát | Ghi nhận nguyên nhân và trạng thái; không mặc định là transient |

### 2.1. Kiểm tra đúng path và working directory

Path tương đối được phân giải theo working directory của process, có thể khác giữa máy phát triển, service manager và container. Khi lỗi, ghi path đã chuẩn hóa và working directory theo chính sách logging phù hợp; tránh ghi dữ liệu nhạy cảm trong tên file hoặc query.

~~~java
Path path = Path.of("data", "input.bin").toAbsolutePath().normalize();
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

Không giả định path tương đối luôn trỏ vào thư mục project. Trong production, nên dùng cấu hình path tuyệt đối hoặc một base directory được xác định rõ.

### 2.2. Không dùng exists rồi mới open như một bảo đảm

Mẫu sau có race condition:

~~~java
if (Files.exists(path)) {
    return Files.newInputStream(path);
}
~~~

File có thể bị xóa hoặc quyền có thể thay đổi giữa exists và open. Thao tác mở mới là điểm quyết định. Hãy thực hiện open trực tiếp và xử lý exception tương ứng.

Nếu cần tạo mới độc quyền, dùng CREATE_NEW để filesystem thực hiện kiểm tra tồn tại và tạo file trong một thao tác. Tránh tự kiểm tra trước rồi tạo vì một process khác có thể tạo file ở giữa hai bước.

### 2.3. Tạo thư mục cha

Nếu nghiệp vụ cho phép tạo thư mục cha, dùng createDirectories:

~~~java
Files.createDirectories(path.getParent());
try (OutputStream output = Files.newOutputStream(
        path, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
    writeContent(output);
}
~~~

createDirectories tạo cả các thư mục cha còn thiếu. Nếu path đã tồn tại dưới dạng thư mục, thao tác không nhất thiết là lỗi. Tuy nhiên, nếu thành phần path là file thường hoặc permission không đủ, thao tác sẽ thất bại.

Không tự động tạo thư mục cho mọi lỗi NoSuchFileException nếu path có thể là input bắt buộc; tạo thư mục sai có thể che giấu lỗi cấu hình.

## 3. Chọn OpenOption đúng với mục đích

Các option khi mở ảnh hưởng trực tiếp đến dữ liệu hiện có. Chọn sai có thể làm mất nội dung hoặc tạo file ngoài ý muốn.

| Option | Ý nghĩa |
| --- | --- |
| READ | Mở để đọc |
| WRITE | Mở để ghi |
| CREATE | Tạo file nếu chưa tồn tại |
| CREATE_NEW | Chỉ tạo nếu chưa tồn tại; thất bại nếu đã có |
| TRUNCATE_EXISTING | Xóa nội dung hiện có khi mở để ghi |
| APPEND | Ghi ở cuối file theo semantics của provider |
| DELETE_ON_CLOSE | Yêu cầu xóa file khi đóng nếu provider hỗ trợ |
| SYNC / DSYNC | Yêu cầu đồng bộ cập nhật dữ liệu hoặc metadata theo semantics của provider |

### 3.1. Tránh truncate nhầm dữ liệu

~~~java
Files.newOutputStream(path); 
~~~

Các option mặc định của newOutputStream có thể tạo file mới hoặc truncate file hiện có. Nếu cần append, ghi rõ APPEND. Nếu cần không ghi đè, dùng CREATE_NEW. Nếu muốn thay thế file an toàn, nên ghi file tạm rồi thực hiện bước replace riêng.

Không dùng TRUNCATE_EXISTING trước khi đã xác nhận file đích có thể bị thay thế. Nếu bước ghi sau đó thất bại, file cũ đã bị mất nội dung.

### 3.2. Tạo file mới không ghi đè

~~~java
try (SeekableByteChannel channel = Files.newByteChannel(
        path,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    writeAll(channel, source);
}
~~~

CREATE_NEW phù hợp cho file có tên duy nhất, marker hoặc output cần tránh đè dữ liệu khác. Nếu nhận FileAlreadyExistsException, xử lý như xung đột hoặc kiểm tra trạng thái công việc trước đó; không đổi sang truncate một cách tự động.

### 3.3. Append không tự tạo transaction

APPEND đặt dữ liệu ở cuối file theo hỗ trợ của provider. Nó không bảo đảm một record lớn luôn được ghi nguyên tử trong mọi môi trường, cũng không bảo đảm hai writer không xen kẽ dữ liệu nếu cùng ghi file. Nếu nhiều writer cần ghi chung, dùng một owner/queue ghi duy nhất, lock phù hợp hoặc định dạng log có framing và recovery.

## 4. File descriptor và lỗi không mở được file

Trên hệ điều hành, file descriptor hoặc handle là tài nguyên dùng để truy cập file, socket, pipe và một số đối tượng I/O khác. JVM có thể giữ descriptor cho stream, channel, socket, directory watcher và thư viện native.

Nếu ứng dụng mở tài nguyên nhưng không đóng, số descriptor tăng dần. Khi chạm giới hạn, open file mới hoặc tạo socket có thể thất bại dù heap vẫn còn nhiều.

### 4.1. Dấu hiệu cạn file descriptor

Trên Linux, lỗi thường có thông báo như Too many open files. Một số API Java có thể bọc lỗi trong FileSystemException hoặc IOException với nguyên nhân hệ điều hành tương ứng.

Nguyên nhân thường gặp:
- Stream hoặc channel không được đóng ở nhánh exception.
- Mỗi request tạo file/socket mới nhưng quên cleanup.
- DirectoryStream hoặc WatchService sống lâu hơn owner.
- Connection pool hoặc HTTP client mở quá nhiều socket.
- Log rotation hoặc file watcher giữ handle cũ.
- Giới hạn nofile của process/container thấp hơn nhu cầu thực tế.

### 4.2. Kiểm tra descriptor trên Linux

Một số lệnh chẩn đoán phổ biến:

~~~text
cat /proc/<pid>/limits
ls -l /proc/<pid>/fd
lsof -p <pid>
ulimit -n
~~~

Các lệnh cần chạy trong môi trường có quyền xem process. /proc/<pid>/fd cho thấy descriptor của process; lsof giúp phân loại file, socket và pipe. ulimit -n phản ánh giới hạn của shell hiện tại, không nhất thiết là giới hạn đã áp dụng cho process service được systemd hoặc container runtime khởi chạy.

### 4.3. Không chỉ tăng ulimit

Tăng giới hạn descriptor có thể cần thiết nếu workload hợp lệ vượt mức mặc định, nhưng không sửa được leak. Trước tiên, đo số descriptor theo loại và theo thời gian. Nếu số lượng tăng sau mỗi request hoặc không giảm sau khi tải kết thúc, tìm owner chưa đóng tài nguyên.

Ngân sách descriptor cần chừa chỗ cho log, socket inbound/outbound, file dữ liệu, thư viện, health check và thao tác vận hành. Không đặt giới hạn đúng bằng mức peak trung bình; cần headroom cho burst và rollout.

## 5. Quản lý ownership và đóng file đúng cách

Stream và channel thường triển khai AutoCloseable. Dùng try-with-resources để đóng cả khi đọc/ghi ném exception.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    readContent(channel);
}
~~~

Nếu nhiều resource được mở cùng scope, khai báo cùng try-with-resources. Java đóng theo thứ tự ngược với thứ tự khởi tạo. Nếu thân try ném exception và close cũng ném exception, exception từ close được ghi nhận là suppressed exception.

### 5.1. Ai là owner?

Component mở stream/channel thường là owner và phải đóng nó. Nếu component nhận stream từ caller, hợp đồng API cần nói rõ nó có sở hữu và đóng stream đó hay chỉ mượn để đọc.

Không đóng tài nguyên do caller sở hữu nếu hợp đồng không chuyển ownership. Ngược lại, caller không được giữ tài nguyên sau khi owner đã đóng.

### 5.2. Close cũng có thể thất bại

Không bỏ qua lỗi close khi dữ liệu cần được ghi đầy đủ. Với buffered output, lỗi có thể chỉ xuất hiện khi flush hoặc close vì dữ liệu còn nằm trong buffer. Với file channel, lỗi ghi có thể xuất hiện ở write hoặc force.

Try-with-resources bảo đảm close được gọi; nó không bảo đảm close thành công. Hãy ghi nhận IOException khi đóng và xác định kết quả file có được xem là hoàn tất hay cần phục hồi.

### 5.3. Không nuốt exception

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    writeData(output);
} catch (IOException ignored) {
    // Không làm như vậy với dữ liệu cần bảo đảm.
}
~~~

Nuốt exception khiến hệ thống báo thành công dù file có thể chỉ chứa một phần dữ liệu. Nếu lỗi được xử lý tại boundary, hãy ghi log có ngữ cảnh, cập nhật trạng thái công việc và trả kết quả thất bại rõ ràng.

## 6. Partial read: đọc ít byte hơn yêu cầu

Một lần read không phải lúc nào cũng lấp đầy buffer. Với InputStream, read(byte[], off, len) trả về số byte thực đọc, có thể nhỏ hơn len. Giá trị -1 báo EOF; nó không có nghĩa là lỗi.

Với ReadableByteChannel hoặc FileChannel:
- Giá trị dương là số byte đã đọc.
- -1 báo end-of-stream.
- 0 có thể xuất hiện khi không có byte nào được đọc trong lần gọi đó hoặc buffer không còn chỗ; cần xét loại channel và trạng thái buffer.

Không giả định một lần read sẽ lấy đủ kích thước record hoặc đủ dung lượng buffer.

### 6.1. Đọc InputStream theo vòng lặp

~~~java
byte[] buffer = new byte[8192];
int count;

try (InputStream input = Files.newInputStream(path)) {
    while ((count = input.read(buffer)) != -1) {
        process(buffer, 0, count);
    }
}
~~~

Vòng lặp xử lý đúng số byte thực tế. Không truyền toàn bộ buffer cho process nếu count nhỏ hơn buffer.length, vì phần còn lại có thể chứa dữ liệu cũ hoặc giá trị mặc định.

### 6.2. Đọc đúng số byte mong muốn

Nếu protocol hoặc file format yêu cầu chính xác N byte, cần lặp cho đến đủ N hoặc EOF:

~~~java
static void readFully(InputStream input, byte[] target)
        throws IOException {
    int offset = 0;

    while (offset < target.length) {
        int count = input.read(target, offset, target.length - offset);
        if (count < 0) {
            throw new EOFException("Unexpected end of input");
        }
        if (count == 0) {
            throw new IOException("FileChannel made no read progress");
        }
        offset += count;
    }
}
~~~

Với InputStream chuẩn và length dương, read thường cố gắng đọc ít nhất một byte hoặc trả EOF; trường hợp trả 0 không nên trở thành vòng lặp bận trong một implementation tùy biến. Nếu dùng stream do thư viện tự định nghĩa, kiểm tra hợp đồng của implementation và có chính sách phát hiện không tiến triển.

Java cũng có DataInputStream.readFully để đọc đủ số byte hoặc ném EOFException. Hãy dùng API phù hợp thay vì tự giả định một lần read lấp đầy mảng.

### 6.3. EOF khác với partial read

EOF chỉ được xác định khi API báo -1. Một lần read trả 300 byte dù caller yêu cầu 1.024 byte không có nghĩa file đã kết thúc; lần gọi tiếp theo có thể trả phần còn lại.

Nếu file chứa record có độ dài cố định, EOF trước khi đủ record thường là dữ liệu bị cắt cụt hoặc format sai. Nếu file là stream có độ dài biến đổi, EOF có thể là kết thúc hợp lệ. Quyết định dựa trên protocol và framing.

### 6.4. Đọc bằng ByteBuffer

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(8192);

    while (true) {
        int count = channel.read(buffer);
        if (count < 0) {
            break;
        }
        if (count == 0) {
            continue;
        }

        buffer.flip();
        consume(buffer);
        buffer.compact();
    }

    buffer.flip();
    consumeRemaining(buffer);
}
~~~

Sau read, buffer ở write mode với position tại cuối dữ liệu mới đọc. flip chuyển sang read mode để consumer đọc từ đầu đến position. compact giữ lại phần chưa tiêu thụ và đưa position về sau dữ liệu còn lại để lần read tiếp tục ghi.

Với FileChannel trên file thông thường, thao tác blocking thường có tiến triển khi buffer còn chỗ và dữ liệu có sẵn. Vòng lặp zero-progress cần được cân nhắc nếu code được tổng quát hóa sang channel khác; không spin vô hạn trên non-blocking channel.

## 7. Partial write: ghi chưa hết buffer

WritableByteChannel.write(ByteBuffer) có thể ghi ít byte hơn số byte còn lại trong buffer. Sau lần gọi, position của buffer tăng theo số byte đã ghi. Caller phải tiếp tục từ position hiện tại cho đến khi buffer hết dữ liệu.

~~~java
static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("FileChannel made no write progress");
        }
    }
}
~~~

Ví dụ minh họa cho FileChannel blocking với nguồn buffer hữu hạn. Nếu code tổng quát cho non-blocking channel, không nên dùng Thread.onSpinWait như chiến lược chờ; cần đăng ký readiness với Selector hoặc cơ chế event loop. Với channel không tiến triển, cần có timeout hoặc giới hạn để tránh busy loop.

### 7.1. Không reset position sau partial write

Giả sử buffer có 1.000 byte và lần write đầu ghi 400 byte. Position của buffer lúc này là 400. Lần tiếp theo phải ghi 600 byte còn lại.

Nếu gọi rewind hoặc đặt position về 0, 400 byte đầu có thể bị ghi lặp. Nếu tạo buffer mới từ toàn bộ payload và retry từ đầu, file có thể chứa prefix trùng lặp.

Theo dõi position/offset là điều kiện để tiếp tục ghi đúng phần còn thiếu.

### 7.2. Ghi đầy đủ bằng OutputStream

OutputStream.write(byte[], off, len) không trả về số byte đã ghi. Hợp đồng API yêu cầu ghi các byte được chỉ định hoặc ném IOException, nhưng nếu exception xảy ra, caller không có offset chính xác cho biết bao nhiêu byte đã thực sự tới đích bên dưới.

Vì vậy, sau lỗi OutputStream.write, không nên retry toàn bộ payload vào cùng file append nếu không có cơ chế framing/idempotency. Có thể đã ghi một phần trước khi lỗi được phát hiện. Với dữ liệu cần phục hồi chính xác, dùng giao thức ghi có offset hoặc file tạm có thể thay thế nguyên tử.

### 7.3. transferTo và transferFrom cũng có thể một phần

FileChannel.transferTo và transferFrom có thể chuyển ít byte hơn số byte yêu cầu. Caller cần cập nhật offset và lặp cho đến khi đủ, EOF hoặc có điều kiện dừng. Không giả định một lần transfer luôn chuyển hết vùng dữ liệu.

Nếu transfer trả 0, xác định nguyên nhân và loại channel. Với non-blocking socket channel, có thể cần chờ readiness; với file channel, zero progress cần được kiểm tra để tránh vòng lặp vô hạn.

## 8. Không tiến triển và vòng lặp vô hạn

Vòng lặp đọc/ghi phải có điều kiện kết thúc rõ:
- Đủ số byte cần xử lý.
- EOF.
- Exception.
- Deadline hết hạn.
- Cancellation được chấp nhận.
- Không tiến triển vượt ngưỡng cho phép.

Nếu code chỉ lặp khi buffer còn dữ liệu mà không xử lý trường hợp write trả 0, có thể tạo busy loop. Nếu code coi 0 là EOF, dữ liệu có thể bị bỏ sót.

Với non-blocking channel, 0 thường có nghĩa hiện tại chưa thể đọc/ghi thêm. Dùng Selector để đợi OP_READ hoặc OP_WRITE thay vì quay vòng liên tục.

~~~java
// Ý tưởng với non-blocking channel:
// 1. Gọi write(buffer).
// 2. Nếu buffer còn dữ liệu, đăng ký OP_WRITE.
// 3. Chờ selector báo writable.
// 4. Tiếp tục từ position hiện tại.
// 5. Hủy interest khi buffer đã hết.
~~~

FileChannel là blocking channel và không được chuyển sang non-blocking mode. Selector thường được dùng với SelectableChannel như SocketChannel, không phải FileChannel.

## 9. File bị cắt cụt hoặc record chỉ ghi một phần

Nếu process dừng giữa lúc ghi, file có thể chứa prefix nhưng chưa có phần còn lại. Một file tồn tại và có kích thước lớn hơn 0 không chứng minh nội dung hợp lệ.

Với định dạng record:
- Ghi length/header trước payload theo format đã định.
- Có checksum hoặc hash để phát hiện payload thiếu/hỏng.
- Xác định marker commit hoặc footer nếu cần.
- Khi đọc, xác nhận đủ length và checksum trước khi sử dụng record.
- Bỏ qua hoặc phục hồi trailing partial record theo semantics của format.

Không xử lý partial record như dữ liệu hoàn chỉnh. Với log append, cần định dạng cho phép nhận diện record chưa hoàn tất sau crash.

### 9.1. Ghi file tạm rồi thay thế

Để tránh làm hỏng file cũ khi tạo phiên bản mới, có thể ghi ra file tạm cùng filesystem rồi move sang đích:

~~~java
Path temp = Files.createTempFile(target.getParent(), "write-", ".tmp");

try {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writeFully(channel, ByteBuffer.wrap(payload));
        channel.force(true);
    }

    Files.move(
            temp,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);

} catch (IOException failure) {
    try {
        Files.deleteIfExists(temp);
    } catch (IOException cleanupFailure) {
        failure.addSuppressed(cleanupFailure);
    }
    throw failure;
}
~~~

Trong ví dụ, move nằm trong cùng try để lỗi move cũng kích hoạt cleanup file tạm.

Mẫu này minh họa chiến lược write-then-replace. ATOMIC_MOVE chỉ được hỗ trợ khi filesystem/provider cho phép; nếu không hỗ trợ, move có thể ném AtomicMoveNotSupportedException. Khi dùng ATOMIC_MOVE, các option khác có thể bị provider bỏ qua; nếu target đã tồn tại, hành vi replace hay fail phụ thuộc implementation. Hãy kiểm tra semantics của provider và không tự động bỏ ATOMIC_MOVE rồi tuyên bố thao tác vẫn nguyên tử.

Một số filesystem hoặc storage network có semantics durability khác nhau. force(true) yêu cầu force cập nhật file metadata/content theo API, nhưng không nên xem đó là bảo đảm phổ quát rằng mọi tầng cache phần cứng hoặc metadata của thư mục đã được commit như nhau trên mọi nền tảng.

### 9.2. Không xóa nhầm file đích khi cleanup

Trong ví dụ, chỉ xóa file tạm khi thao tác thất bại. Không xóa target trong finally vì target có thể là bản dữ liệu hợp lệ trước đó. Khi cleanup file tạm cũng thất bại, ghi nhận lỗi cleanup mà không làm mất exception gốc.

### 9.3. Idempotency khi retry

Nếu một thao tác có thể đã ghi một phần trước khi báo lỗi, retry phải biết:
- Ghi vào file mới hay append vào file cũ?
- Có thể xác định offset đã commit không?
- Có record ID để phát hiện bản ghi trùng không?
- Có thể thay thế toàn bộ bằng file tạm không?
- Có cần truncate về checkpoint đã xác minh không?

Không retry từ byte 0 vào cùng file append trừ khi format và protocol bảo đảm việc đó an toàn.

## 10. Phân biệt lỗi mở, lỗi đọc/ghi và lỗi đóng

| Giai đoạn | Ví dụ lỗi | Điều cần giữ lại |
| --- | --- | --- |
| Open | NoSuchFileException, AccessDeniedException, Too many open files | Path, option, process identity, descriptor usage |
| Read | IOException, thiết bị/mount lỗi, EOF trước record hoàn chỉnh | Offset, bytes đã nhận, expected length |
| Write | Disk full, quota exceeded, IOException | Offset/position, bytes đã ghi nếu API cung cấp |
| Flush | Buffer chưa đẩy được xuống tầng dưới | Trạng thái buffer và nội dung chưa flush |
| Force/sync | Lỗi khi yêu cầu đồng bộ dữ liệu | File có thể chưa durable theo yêu cầu |
| Close | IOException khi giải phóng/flush resource | Kết quả cuối cùng có thể chưa hoàn chỉnh |

Lỗi có thể xảy ra sau khi đã xử lý một phần. Ghi log cần thể hiện giai đoạn, path đã chuẩn hóa, operation, offset/length và nguyên nhân. Tránh log nội dung file hoặc dữ liệu nhạy cảm.

## 11. Retry có điều kiện

Retry chỉ phù hợp khi lỗi có khả năng tạm thời và thao tác có thể lặp lại an toàn.

### 11.1. Các trường hợp không nên retry ngay

- AccessDeniedException: thường cần sửa quyền hoặc identity.
- NoSuchFileException: nếu file là input bắt buộc, cần sửa path hoặc provisioning.
- FileAlreadyExistsException với CREATE_NEW: cần xử lý conflict.
- Disk full hoặc quota exceeded: retry ngay không tạo thêm dung lượng.
- Too many open files: cần đóng descriptor hoặc điều chỉnh giới hạn sau khi tìm nguyên nhân.
- Invalid path hoặc option: cần sửa cấu hình/code.

### 11.2. Trường hợp có thể retry

Một số lỗi I/O trên network filesystem hoặc storage tạm thời có thể hồi phục. Khi retry:
- Dùng số lần tối đa.
- Exponential backoff và jitter.
- Tôn trọng deadline tổng.
- Đóng resource cũ trước khi mở lại.
- Xác định trạng thái dữ liệu đã ghi.
- Ghi metric cho attempt và kết quả.
- Không retry đồng thời nhiều bản sao của cùng một operation nếu không idempotent.

### 11.3. Không retry lỗi một phần như thể chưa có gì xảy ra

Nếu FileChannel đã ghi 400 byte trên tổng 1.000 byte, tiếp tục từ position hiện tại có thể an toàn trong cùng channel nếu file state còn đáng tin cậy. Nếu channel bị lỗi và phải mở lại, cần xác minh file size/offset hoặc dùng temp file/checkpoint. Không đoán rằng không có byte nào được ghi chỉ vì write cuối cùng ném exception.

## 12. Buffered I/O và flush

BufferedOutputStream và BufferedWriter giữ dữ liệu tạm trong memory để giảm số lần gọi I/O. write có thể chỉ ghi vào buffer; lỗi có thể xuất hiện khi buffer đầy, flush hoặc close.

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writer.write("record");
    writer.newLine();
    writer.flush();
}
~~~

flush yêu cầu đẩy dữ liệu từ buffer của Java xuống stream/underlying writer. Nó không đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ. Nếu cần yêu cầu durability, cần API phù hợp như FileChannel.force và hiểu semantics của filesystem.

### 12.1. Flush không thay thế close

Close giải phóng resource và thường flush buffer trước khi đóng. Nếu flush hoặc close thất bại, phải coi output là chưa chắc hoàn chỉnh. Không bỏ qua exception chỉ vì write trước đó không báo lỗi.

### 12.2. Không flush sau từng byte

Flush quá thường xuyên làm giảm hiệu quả buffering và tăng syscall/I/O overhead. Chọn ranh giới flush theo record, batch, checkpoint hoặc yêu cầu durability. Với log cần giảm mất dữ liệu khi crash, chọn chính sách flush dựa trên trade-off latency và durability.

## 13. Đọc file lớn và quản lý memory

Files.readAllBytes hoặc readString tiện lợi cho file nhỏ và kích thước đã được kiểm soát. Với file lớn hoặc input không đáng tin cậy, đọc toàn bộ vào heap có thể gây allocation lớn hoặc OutOfMemoryError.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[64 * 1024];
    int count;

    while ((count = input.read(buffer)) != -1) {
        processChunk(buffer, count);
    }
}
~~~

Streaming giúp giới hạn bộ nhớ ứng dụng theo buffer và state cần thiết. Tuy nhiên, processChunk không nên giữ reference đến buffer sau khi vòng lặp ghi đè dữ liệu tiếp theo; nếu cần giữ, copy đúng phần count hoặc chuyển ownership của buffer.

### 13.1. Giới hạn kích thước input

Trước khi đọc file do người dùng hoặc hệ thống bên ngoài cung cấp, xác định maximum size hợp lệ. Files.size có thể hữu ích để kiểm tra sơ bộ nhưng file có thể thay đổi sau khi kiểm tra; vẫn cần giới hạn trong lúc đọc thực tế.

Không cấp phát byte array theo kích thước do input không tin cậy khai báo mà không kiểm tra giới hạn và overflow. Khi cộng offset/length, dùng phép kiểm tra tràn số và xác nhận kích thước nằm trong budget.

## 14. Charset và dữ liệu văn bản bị cắt

Với text, partial read có thể kết thúc giữa một ký tự nhiều byte trong UTF-8. Không decode từng chunk độc lập nếu có thể chia giữa byte sequence. Dùng Reader/decoder giữ trạng thái hoặc CharsetDecoder để xử lý dữ liệu theo chunk.

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

BufferedReader quản lý việc đọc ký tự và line boundary. Nếu dùng ByteBuffer và CharsetDecoder trực tiếp, phải giữ lại các byte chưa đủ tạo thành ký tự hoàn chỉnh giữa các lần decode.

Không dùng charset mặc định của máy cho file trao đổi. Chỉ định UTF-8 hoặc charset theo format để tránh khác biệt giữa môi trường.

## 15. Đồng thời nhiều writer và reader

Nhiều thread/process cùng đọc một file thường có thể thực hiện song song nếu file không bị thay đổi theo cách làm sai semantics. Nhiều writer cùng sửa một file cần phối hợp.

Các rủi ro:
- Hai writer append record xen kẽ.
- Một writer truncate trong khi reader đang đọc.
- Reader nhìn thấy file tạm chưa hoàn tất.
- Hai process cùng replace target và ghi đè kết quả của nhau.
- File lock advisory không được mọi process tuân thủ.

Nếu nhiều writer, cân nhắc một writer owner duy nhất với queue bounded, file rotation hoặc format log có record framing. FileLock có thể giúp phối hợp giữa process trong phạm vi provider/OS hỗ trợ, nhưng không thay thế protocol nhất quán và không phải mọi filesystem đều có semantics giống nhau.

## 16. Quan sát và chẩn đoán

Theo dõi cả lỗi, số lượng resource và tiến độ I/O:

| Nhóm | Metrics/log | Mục đích |
| --- | --- | --- |
| Open | Open success/failure, exception type, latency | Tìm lỗi path, permission và filesystem |
| Descriptor | Open FD count, FD limit, socket/file breakdown | Phát hiện leak hoặc cạn giới hạn |
| Read | Bytes read, EOF, short read, read latency | Phân biệt file nhỏ, EOF và lỗi |
| Write | Bytes requested/written, partial write count, failure offset | Xác định tiến độ và khả năng retry |
| Flush/close | Flush/force/close failure | Phát hiện lỗi xuất hiện cuối vòng đời |
| Storage | Free space, quota, inode, mount health | Tìm nguyên nhân filesystem |
| Integrity | Record length, checksum, temp file age | Phát hiện dữ liệu bị cắt hoặc chưa commit |
| Application | Task retry, timeout, rejected, end-to-end latency | Liên kết lỗi I/O với tải runtime |

Ghi byte count và offset giúp điều tra partial I/O. Tránh log mỗi lần read/write nhỏ ở mức INFO trong workload lớn; dùng metric tổng hợp và log chi tiết khi lỗi.

## 17. Quy trình xử lý sự cố

Khi mở, đọc hoặc ghi file thất bại:

1. Xác định operation và giai đoạn: open, read, write, flush, force hay close.
2. Ghi exception class, cause, path đã chuẩn hóa và option mở.
3. Kiểm tra permission, path, file type và working directory.
4. Kiểm tra free space, quota, mount health và descriptor limit.
5. Xác định API đã xử lý bao nhiêu byte và offset hiện tại.
6. Nếu đọc, phân biệt EOF hợp lệ với record bị cắt.
7. Nếu ghi, xác định phần dữ liệu đã được ghi và trạng thái file.
8. Đóng resource cũ; không tiếp tục dùng channel đã lỗi nếu hợp đồng không cho phép.
9. Chọn retry có giới hạn chỉ khi thao tác idempotent và lỗi có thể tạm thời.
10. Nếu file output cần toàn vẹn, ghi temp và replace theo semantics đã xác minh.
11. Kiểm tra checksum/length hoặc đọc lại output theo yêu cầu nghiệp vụ.
12. Ghi metric và cảnh báo nếu lỗi lặp lại hoặc descriptor/storage tiến gần ngưỡng.

## 18. Ví dụ tổng hợp: sao chép file theo chunk

~~~java
static void copyFile(Path source, Path target) throws IOException {
    Path parent = target.toAbsolutePath().normalize().getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "copy-", ".tmp");
    try {
        try (FileChannel input = FileChannel.open(
                     source, StandardOpenOption.READ);
             FileChannel output = FileChannel.open(
                     temp,
                     StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

            while (true) {
                buffer.clear();
                int count = input.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    throw new IOException("FileChannel made no read progress");
                }

                buffer.flip();
                while (buffer.hasRemaining()) {
                    int written = output.write(buffer);
                    if (written == 0) {
                        throw new IOException("FileChannel made no write progress");
                    }
                }
            }

            output.force(true);
        }

        Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ minh họa các nguyên tắc:
- Tạo file tạm cùng thư mục đích để tăng khả năng move trong cùng filesystem.
- Đọc từng chunk thay vì tải toàn bộ file vào heap.
- Xử lý buffer theo position và limit.
- Lặp ghi cho đến khi buffer được tiêu thụ.
- Force trước khi move theo yêu cầu durability ở mức API.
- Chỉ thay target sau khi copy hoàn tất.

Đoạn mã vẫn cần xử lý quyền file, metadata, atomic move không được hỗ trợ và durability của thư mục theo nền tảng. Với FileChannel trên file blocking thông thường, read/write thường tiến triển; ví dụ ném IOException nếu không có tiến triển để tránh vòng lặp vô hạn. Nếu dùng non-blocking channel, cần Selector thay cho cách xử lý zero-progress này. Nếu move atomic không được hỗ trợ, quyết định fallback phải phù hợp yêu cầu tính toàn vẹn thay vì âm thầm hạ bảo đảm.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cho rằng open thành công nghĩa là I/O sau đó luôn thành công | Bỏ sót lỗi xuất hiện ở read/write/close | Xử lý lỗi ở từng giai đoạn |
| Dùng exists rồi mới open | Race giữa kiểm tra và thao tác | Open trực tiếp và xử lý exception |
| Dùng TRUNCATE_EXISTING không kiểm tra | Mất file cũ trước khi ghi mới thành công | Ghi temp rồi replace |
| Giả định một read lấp đầy buffer | Bỏ sót phần dữ liệu còn lại | Lặp theo số byte thực đọc |
| Coi read trả ít byte là EOF | Cắt dữ liệu | Chỉ coi -1 là EOF theo hợp đồng API |
| Giả định một write ghi hết buffer | Mất phần dữ liệu chưa ghi | Lặp theo position/hasRemaining |
| Reset buffer sau partial write | Ghi lặp prefix | Tiếp tục từ position hiện tại |
| Retry toàn bộ sau lỗi append | Record trùng hoặc file hỏng | Theo dõi offset, checkpoint và idempotency |
| Nuốt lỗi flush/close | Báo thành công khi output chưa hoàn chỉnh | Ghi nhận và truyền lỗi |
| Mở stream mà không close | Cạn file descriptor | try-with-resources và owner rõ |
| Đọc file lớn bằng readAllBytes không giới hạn | Heap pressure/OOM | Streaming và size budget |
| Spin khi non-blocking write trả 0 | CPU tăng và event loop bị chiếm | Selector/readiness và deadline |
| Cho rằng force(true) bảo đảm giống nhau trên mọi filesystem | Đánh giá quá mức durability | Kiểm tra semantics của provider/storage |

## 20. Checklist thực hành

- [ ] Chọn rõ READ/WRITE/CREATE/CREATE_NEW/APPEND/TRUNCATE_EXISTING theo nghiệp vụ.
- [ ] Không dùng exists làm bảo đảm trước open.
- [ ] Phân biệt lỗi path, permission, descriptor exhaustion và storage.
- [ ] Mỗi stream/channel có owner và được đóng bằng try-with-resources hoặc lifecycle tương đương.
- [ ] Xử lý exception cả ở open, read/write, flush/force và close.
- [ ] Đọc theo số byte thực tế; chỉ coi -1 là EOF.
- [ ] Ghi đầy đủ buffer bằng vòng lặp theo position/hasRemaining.
- [ ] Không reset buffer hoặc retry từ đầu khi chưa biết offset đã ghi.
- [ ] Có deadline/no-progress policy cho channel có thể trả 0.
- [ ] Dùng Selector cho non-blocking selectable channel thay vì busy loop.
- [ ] Giới hạn kích thước file/input và đọc streaming cho dữ liệu lớn.
- [ ] Dùng charset rõ ràng và xử lý text theo chunk đúng decoder.
- [ ] Dùng temp file/atomic move khi cần thay thế output an toàn.
- [ ] Kiểm tra descriptor count, free space, quota và mount health.
- [ ] Retry có giới hạn, backoff và chỉ khi operation an toàn để lặp.
- [ ] Kiểm tra length/checksum hoặc format framing để phát hiện partial record.

Xử lý file I/O tin cậy đòi hỏi quản lý cả trạng thái tài nguyên lẫn tiến độ dữ liệu. Open có thể thất bại vì path, permission, descriptor hoặc filesystem; read có thể trả một phần và chỉ -1 mới báo EOF; write qua channel có thể cần nhiều lần để tiêu thụ hết buffer. Khi owner đóng resource đúng cách, theo dõi offset, phân loại lỗi và chỉ retry theo semantics idempotent, ứng dụng tránh được leak descriptor, dữ liệu bị cắt, ghi trùng và trạng thái thành công giả.
