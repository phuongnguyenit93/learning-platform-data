# Ranh giới giữa flush, close và yêu cầu bền vững dữ liệu

## 1. Ba thao tác giải quyết ba vấn đề khác nhau

Trong Java file I/O, **flush**, **close** và **force/sync** thường xuất hiện gần nhau nhưng không có cùng ý nghĩa:

- **flush:** đẩy dữ liệu đang nằm trong buffer của lớp I/O xuống lớp bên dưới theo contract của API.
- **close:** kết thúc việc sử dụng stream, channel hoặc file descriptor; wrapper có buffer thường flush trước khi đóng tài nguyên bên dưới.
- **force/sync:** yêu cầu hệ điều hành đưa thay đổi của file xuống storage theo mức bảo đảm mà API và nền tảng cung cấp.

Gọi **flush()** không đồng nghĩa dữ liệu đã nằm an toàn trên thiết bị lưu trữ. Gọi **close()** cũng không tự động tương đương **fsync**. Nếu ứng dụng phải xác nhận một giao dịch đã bền vững trước khi trả success, cần xác định rõ điểm durability và dùng API phù hợp.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, file descriptor và file channel là tài nguyên có vòng đời. Ứng dụng phải đóng chúng để tránh rò rỉ handle, đồng thời phải chọn cơ chế đồng bộ dữ liệu phù hợp với yêu cầu mất dữ liệu có thể chấp nhận.

## 2. Đường đi của dữ liệu từ Java xuống storage

Khi ghi file, dữ liệu có thể đi qua nhiều tầng:

~~~mermaid
flowchart TD
    A[Application tạo bytes/chars] --> B[Java Writer hoặc OutputStream buffer]
    B --> C[System call write qua file descriptor]
    C --> D[Kernel page cache]
    D --> E[Filesystem và writeback]
    E --> F[Device/controller cache]
    F --> G[Storage media]
    H[flush] -. đẩy buffer Java .-> C
    I[close] -. đóng stream/channel/descriptor .-> C
    J[force/sync] -. yêu cầu đồng bộ .-> E
~~~

Mỗi tầng có buffer và quy tắc riêng:

1. **Buffer của ứng dụng:** byte/character có thể vẫn nằm trong **BufferedOutputStream**, **BufferedWriter**, encoder hoặc buffer do ứng dụng tự quản lý.
2. **Kernel page cache:** sau system call ghi, dữ liệu thường đã được kernel nhận nhưng có thể chưa được ghi xuống thiết bị.
3. **Filesystem:** metadata, journal và dirty pages có thể được ghi theo lịch writeback.
4. **Controller/device cache:** thiết bị lưu trữ có thể có cache riêng; mức bảo đảm phụ thuộc việc thiết bị và hệ thống có thực thi đúng yêu cầu flush/barrier hay không.
5. **Storage media:** nơi dữ liệu cần tồn tại qua sự cố nguồn điện nếu yêu cầu durability ở mức đó.

Vì vậy, câu hỏi “đã ghi file chưa?” cần được làm rõ: đã ghi vào Java buffer, đã được kernel nhận, đã được filesystem đồng bộ, hay đã được storage xác nhận theo semantics của nền tảng?

## 3. flush() làm gì?

Contract của **OutputStream.flush()** là yêu cầu ghi các byte đang được buffer bởi stream xuống underlying output stream. Với **Writer.flush()**, các ký tự đang được buffer được đẩy qua encoder/stream bên dưới.

Ví dụ:

~~~java
try (var output = new BufferedOutputStream(
        Files.newOutputStream(path))) {
    output.write(payload);
    output.flush();
    // Buffer của BufferedOutputStream đã được đẩy xuống stream bên dưới.
}
~~~

**flush()** hữu ích khi:

- Ứng dụng cần dữ liệu rời khỏi buffer Java trước một thời điểm cụ thể.
- Nhiều thao tác ghi được gom trong buffer và cần chuyển xuống lớp I/O bên dưới.
- Writer cần hoàn tất việc encode các ký tự đang chờ.
- Giao thức yêu cầu đẩy dữ liệu xuống socket/stream bên dưới để bên nhận có thể tiếp tục.

Tuy nhiên, **flush()** không hứa rằng dữ liệu đã được ghi xuống thiết bị lưu trữ. Với file, underlying stream có thể chuyển dữ liệu cho kernel, còn kernel tiếp tục giữ dữ liệu trong page cache.

### 3.1. Buffer lồng nhau

Một pipeline có thể có nhiều lớp buffer:

~~~text
BufferedWriter
    -> OutputStreamWriter (character encoding)
        -> BufferedOutputStream
            -> FileOutputStream
                -> kernel
                    -> filesystem/page cache
~~~

Khi gọi flush ở lớp ngoài, dữ liệu được đẩy qua các lớp bên dưới theo contract của chúng. Nếu có lớp buffer do ứng dụng tự viết hoặc wrapper không chuyển tiếp flush đúng cách, dữ liệu có thể vẫn bị giữ lại.

Nên flush ở lớp ngoài cùng mà ứng dụng sở hữu. Không cần gọi flush lặp lại trên mọi wrapper nếu wrapper ngoài đã chuyển tiếp đúng; điều quan trọng là hiểu chuỗi lớp đang dùng.

### 3.2. Flush của stream không buffer

Một số stream không giữ buffer riêng. Chẳng hạn, **FileOutputStream** ghi qua native I/O và phương thức flush kế thừa có thể không làm thêm công việc đáng kể. Gọi flush trên stream như vậy không tạo ra bảo đảm durability mới.

Nếu ứng dụng dùng **BufferedOutputStream**, flush sẽ đẩy buffer Java xuống **FileOutputStream**; kernel vẫn có thể giữ dữ liệu trong page cache.

### 3.3. Flush của PrintWriter

**PrintWriter** có các overload ghi tiện lợi nhưng thường không ném **IOException** trực tiếp từ các phương thức ghi/flush. Khi cần phát hiện lỗi, kiểm tra **checkError()**:

~~~java
try (PrintWriter writer = new PrintWriter(
        Files.newBufferedWriter(path, StandardCharsets.UTF_8))) {
    writer.println("record");
    writer.flush();

    if (writer.checkError()) {
        throw new IOException("PrintWriter reported an I/O error");
    }
}
~~~

**checkError()** giúp phát hiện lỗi mà PrintWriter đã ghi nhận. Nó không xác nhận dữ liệu đã bền vững trên storage. Nếu cần durability, vẫn phải dùng một API đồng bộ file phù hợp sau khi buffer ở tầng ứng dụng đã được flush.

## 4. close() làm gì?

**close()** kết thúc việc sử dụng stream hoặc channel và giải phóng tài nguyên hệ điều hành mà đối tượng sở hữu, chẳng hạn file descriptor. Đối với các lớp buffered như **BufferedOutputStream** và **BufferedWriter**, thao tác close thông thường flush phần buffer còn lại trước khi đóng stream bên dưới.

Ví dụ:

~~~java
try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("first line");
    writer.newLine();
    writer.write("second line");
}
~~~

Khi thoát try-with-resources, writer được đóng. Với implementation buffered thông thường, dữ liệu còn trong buffer được flush trước khi stream được đóng. Nếu flush/close gặp lỗi, **close()** có thể ném **IOException**; không nên bỏ qua lỗi này.

### 4.1. Close giải phóng descriptor, không phải cam kết durability

Đóng **FileOutputStream**, **FileChannel** hoặc writer thường giải phóng file descriptor/handle do đối tượng sở hữu. Kernel vẫn có thể tiếp tục ghi dirty pages xuống storage sau khi descriptor đã đóng.

Do đó:

- Close quan trọng để không rò rỉ file descriptor.
- Close thường làm các buffer thuộc wrapper được flush theo contract cụ thể.
- Close không thay thế **FileChannel.force()** hoặc **FileDescriptor.sync()**.
- Không thể suy ra “dữ liệu đã bền vững” chỉ từ việc try-with-resources kết thúc bình thường.

Cần xem tài liệu của lớp cụ thể vì wrapper và provider khác nhau có thể có hành vi flush/close khác nhau. Đừng giả định mọi abstraction đều tự flush hoặc đóng cùng một tài nguyên bên dưới.

### 4.2. Close có thể thất bại

Đóng file cũng là một thao tác I/O và có thể báo lỗi. Ví dụ, lỗi ghi trễ có thể chỉ xuất hiện khi flush hoặc close đẩy dữ liệu còn lại xuống lớp dưới. Vì vậy, try-with-resources có giá trị: nó đảm bảo close được gọi và giữ lỗi cleanup dưới dạng exception chính hoặc suppressed exception theo quy tắc Java.

Nếu ứng dụng ghi dữ liệu quan trọng, phải xử lý **IOException** từ write, flush, force và close. Không trả success trước khi các bước cần thiết theo durability contract đã hoàn tất.

## 5. FileChannel.force() và FileDescriptor.sync()

Java cung cấp API yêu cầu đồng bộ dữ liệu file:

- **FileChannel.force(boolean metaData)** yêu cầu thay đổi của file được thực hiện qua channel được đẩy tới storage theo semantics của API.
- **FileDescriptor.sync()** yêu cầu đồng bộ các buffer hệ thống liên quan tới file descriptor xuống thiết bị lưu trữ.

Trên local storage, **FileChannel.force()** bảo đảm các thay đổi được thực hiện qua channel kể từ lúc channel được tạo hoặc lần force gần nhất được đẩy tới thiết bị theo hợp đồng của API. Với file không nằm trên thiết bị local, Java không đưa ra cùng bảo đảm; filesystem mạng, provider và storage server có thể có semantics riêng.

### 5.1. force(false) và force(true)

Tham số **metaData** điều khiển metadata:

| Lời gọi | Yêu cầu |
|---|---|
| **channel.force(false)** | Yêu cầu đồng bộ nội dung file |
| **channel.force(true)** | Yêu cầu đồng bộ nội dung file cùng metadata liên quan |

Metadata có thể gồm thông tin như kích thước file hoặc metadata filesystem cần thiết để truy cập dữ liệu. Nếu ứng dụng tạo file mới, truncate, mở rộng hoặc thay đổi metadata, cần xem xét **force(true)** theo yêu cầu durability.

Không nên coi tham số này là bảo đảm portable rằng mọi directory entry hoặc mọi metadata của filesystem đều đã được commit theo một thứ tự cụ thể. Các chi tiết đó còn phụ thuộc filesystem và nền tảng.

### 5.2. Ví dụ ghi bytes rồi force

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeDurably(Path path, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);

        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

Ví dụ thực hiện các bước:

1. Encode nội dung thành UTF-8 bytes.
2. Mở channel với quyền tạo, ghi và truncate.
3. Ghi cho đến khi ByteBuffer đã được tiêu thụ hết. Một lần **FileChannel.write()** không nhất thiết ghi toàn bộ buffer.
4. Gọi **force(true)** để yêu cầu đồng bộ nội dung và metadata.
5. Đóng channel để giải phóng descriptor.

Nếu **write()** hoặc **force()** ném **IOException**, method không được báo thành công. Close vẫn được thực hiện bởi try-with-resources.

### 5.3. Ví dụ với FileDescriptor.sync()

Nếu đang dùng **FileOutputStream**, có thể flush buffer Java trước rồi gọi sync:

~~~java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

void writeAndSync(Path path, byte[] payload) throws IOException {
    FileOutputStream file = new FileOutputStream(path.toFile());

    try (BufferedOutputStream output = new BufferedOutputStream(file)) {
        output.write(payload);
        output.flush();       // Đẩy buffer Java xuống FileOutputStream.
        file.getFD().sync();  // Yêu cầu đồng bộ buffer hệ thống.
    }
}
~~~

Thứ tự quan trọng: flush wrapper trước, sau đó sync descriptor. Nếu gọi sync khi dữ liệu vẫn nằm trong **BufferedOutputStream**, những byte đó chưa được gửi xuống file descriptor nên sync không thể đồng bộ chúng.

Ví dụ này dùng **FileOutputStream** ở chế độ ghi mới/truncate theo constructor mặc định. Với append hoặc file hiện có, chọn constructor/open option phù hợp và xem xét concurrency với process khác.

## 6. flush, close, force và sync so sánh trực tiếp

| Thao tác | Đẩy Java buffer? | Đóng descriptor? | Yêu cầu đồng bộ storage? |
|---|---|---|---|
| **BufferedOutputStream.flush()** | Có, xuống stream bên dưới | Không | Không |
| **BufferedWriter.flush()** | Có, qua encoder/stream bên dưới | Không | Không |
| **BufferedOutputStream.close()** | Thông thường có, theo contract của lớp | Đóng stream bên dưới | Không tự tạo bảo đảm force |
| **FileOutputStream.close()** | Không có Java buffer riêng cần flush | Có | Không phải fsync |
| **FileChannel.close()** | Không phải thao tác force | Có | Không |
| **FileChannel.force(false)** | Không thay thế flush của wrapper bên ngoài | Không | Yêu cầu đồng bộ nội dung file |
| **FileChannel.force(true)** | Không thay thế flush của wrapper bên ngoài | Không | Yêu cầu đồng bộ nội dung và metadata |
| **FileDescriptor.sync()** | Không flush buffer của wrapper Java chưa được đẩy xuống descriptor | Không | Yêu cầu đồng bộ buffer hệ thống |

Cột “yêu cầu đồng bộ storage” mô tả yêu cầu của API, không phải cam kết tuyệt đối cho mọi filesystem, thiết bị, remote storage hoặc phần cứng. Cần đọc contract nền tảng và kiểm tra đường đi storage thực tế.

## 7. Phân biệt process crash, OS crash và mất điện

Durability phụ thuộc loại sự cố mà ứng dụng muốn chịu được.

| Sự cố | Điều có thể còn tồn tại | Rủi ro chính |
|---|---|---|
| Ứng dụng/process crash | Kernel và page cache vẫn chạy | Dữ liệu chưa flush khỏi Java buffer có thể mất |
| JVM bị kill nhưng OS còn sống | Kernel có thể tiếp tục writeback dữ liệu đã nhận | Dữ liệu chỉ nằm trong buffer của process có thể mất |
| OS/kernel crash | Chỉ dữ liệu đã được filesystem/storage commit phù hợp mới có cơ hội tồn tại | Dirty page hoặc metadata chưa commit có thể mất |
| Mất điện hoặc reset thiết bị | Phụ thuộc flush/barrier, controller cache và storage media | Cache không được bảo vệ có thể mất dữ liệu đã được báo ghi thành công |

Một lần **write()** thành công thường chỉ cho biết kernel đã nhận dữ liệu, không chứng minh dữ liệu đã qua được sự cố mất điện. **force()/sync()** làm rõ yêu cầu đồng bộ hơn, nhưng mức bảo đảm cuối cùng phụ thuộc filesystem, storage driver, thiết bị và remote storage.

Không nên dùng một câu “đã ghi thành công” cho mọi mức durability. Hãy định nghĩa chính xác hệ thống cần chịu được process crash, OS crash hay power loss.

## 8. Vì sao phải flush trước force?

Giả sử ứng dụng dùng **BufferedOutputStream**:

~~~text
Application
  -> BufferedOutputStream buffer
  -> FileOutputStream
  -> Kernel page cache
  -> Storage
~~~

Nếu ứng dụng gọi **FileDescriptor.sync()** trong khi payload vẫn còn trong buffer Java, kernel chưa nhận những byte đó. Sync chỉ có thể đồng bộ dữ liệu đã được chuyển xuống descriptor.

Thứ tự đúng:

1. Ghi dữ liệu vào wrapper.
2. Flush wrapper để đẩy byte xuống file stream.
3. Gọi force/sync trên channel/descriptor phù hợp.
4. Xử lý lỗi nếu force/sync thất bại.
5. Close tài nguyên.

Nếu ghi trực tiếp qua **FileChannel**, không có wrapper buffer ở phía trên thì gọi force sau khi các lần write đã hoàn tất. Nếu dùng **Channels.newOutputStream(channel)** hoặc writer wrapper, vẫn phải flush wrapper trước khi force channel.

## 9. Metadata, file mới và rename nguyên tử

Durability của nội dung file và durability của tên file trong thư mục là hai vấn đề liên quan nhưng khác nhau.

Giả sử ứng dụng ghi một file tạm rồi rename thành file chính:

1. Tạo file tạm trong cùng filesystem với file đích.
2. Ghi đầy đủ nội dung vào file tạm.
3. Force nội dung và metadata của file tạm.
4. Đóng file.
5. Rename/move file tạm sang tên đích bằng atomic move nếu filesystem hỗ trợ.
6. Nếu cần bảo đảm tên mới tồn tại sau sự cố hệ thống, đồng bộ metadata của thư mục cha bằng cơ chế phù hợp với nền tảng.

**Files.move(..., StandardCopyOption.ATOMIC_MOVE)** yêu cầu thao tác move nguyên tử nếu provider hỗ trợ; nếu không hỗ trợ, API có thể ném **AtomicMoveNotSupportedException**. Atomic visibility không tự động có nghĩa rename đã bền vững qua mất điện.

Java NIO tiêu chuẩn không cung cấp một API portable, phổ quát để force directory metadata trên mọi hệ điều hành/provider. Trên một số hệ thống Unix, ứng dụng cần mở directory và gọi fsync qua API native hoặc thư viện phù hợp để đạt bảo đảm về directory entry. Cần kiểm tra filesystem và platform contract trước khi xây dựng protocol crash-safe.

### 9.1. Không ghi đè file chính bằng nội dung chưa force

Nếu cập nhật file cấu hình hoặc manifest quan trọng, ghi file mới, force dữ liệu, rồi mới chuyển tên có thể giảm rủi ro file chính bị ghi dở. Tuy nhiên, để bảo đảm crash consistency hoàn chỉnh, cần xét cả metadata directory, filesystem, thiết bị và khả năng khôi phục sau crash.

Atomic move giúp tránh trạng thái mà reader nhìn thấy file đích bị ghi dở trong lúc move được hỗ trợ. Nó không thay thế force và không phải transaction tổng thể.

## 10. Durability trong log và database

Một số ứng dụng ghi log hoặc journal theo kiểu append. Chúng có thể chọn force mỗi record, theo batch hoặc theo chu kỳ.

| Chính sách | Độ trễ ghi | Cửa sổ có thể mất dữ liệu |
|---|---|---|
| Force sau mỗi record | Thường cao hơn | Nhỏ hơn, theo contract storage |
| Force theo batch | Amortize chi phí I/O | Có thể mất batch chưa force |
| Force theo chu kỳ | Throughput tốt hơn trong một số workload | Dữ liệu từ lần force gần nhất có thể mất |
| Chỉ flush/close | Không có cam kết durability từ force | Có thể mất dirty data khi OS/power failure |

Database thường dùng write-ahead log (WAL): log record phải được ghi theo thứ tự và đồng bộ trước khi transaction được xác nhận durable theo cấu hình database. Data page có thể được ghi muộn hơn vì recovery sẽ replay WAL.

Không tự xây dựng WAL bằng cách chỉ gọi **flush()** rồi trả success. Cần định nghĩa record framing, checksum, sequence number, commit marker, write ordering, force policy, recovery scan và xử lý partial/torn write.

### 10.1. Group commit

Nếu force mỗi transaction quá tốn kém, database hoặc log writer có thể gom nhiều commit vào một lần force. Khi đó, nhiều transaction cùng chờ một điểm durability chung.

Group commit tăng hiệu quả nhưng làm tăng độ trễ của transaction đầu tiên trong batch và tạo một khoảng thời gian mà transaction chưa được xác nhận. Hệ thống chỉ nên trả success sau khi lần force bao phủ transaction đó hoàn tất theo protocol.

## 11. Các tùy chọn synchronous I/O

Java NIO có các open option liên quan đến đồng bộ ghi:

- **StandardOpenOption.DSYNC:** yêu cầu mỗi lần cập nhật nội dung được ghi đồng bộ theo semantics tương ứng, không nhất thiết đồng bộ mọi metadata.
- **StandardOpenOption.SYNC:** yêu cầu cập nhật nội dung và metadata được ghi đồng bộ.

Các option này có thể ảnh hưởng đáng kể đến throughput và latency. Hiệu lực cụ thể phụ thuộc provider, filesystem và hệ điều hành. Không bật chúng cho mọi file chỉ vì muốn an toàn; hãy chọn theo yêu cầu durability và benchmark.

Có thể dùng **FileChannel.open(path, WRITE, DSYNC)** hoặc **SYNC** khi API/provider hỗ trợ. Dù vậy, các option này không thay thế việc xử lý lỗi I/O và không tự giải quyết protocol nhiều file hoặc directory rename.

## 12. Xử lý lỗi ở write, flush, force và close

Một thao tác ghi bền vững có nhiều điểm có thể thất bại:

- **write()** có thể ghi một phần rồi ném lỗi.
- **flush()** có thể phát hiện lỗi khi đẩy buffer Java xuống stream bên dưới.
- **force()** hoặc **sync()** có thể thất bại khi hệ thống không đồng bộ được dữ liệu.
- **close()** có thể báo lỗi khi đóng hoặc flush phần còn lại.

Nếu force thất bại, không trả success cho transaction yêu cầu durability. Nếu close thất bại sau khi force đã thành công, cần phân tích contract và lỗi cụ thể; không tự động kết luận dữ liệu chắc chắn mất hoặc chắc chắn an toàn.

Với **PrintWriter**, kiểm tra **checkError()** vì lỗi ghi có thể không được ném trực tiếp. Với các API khác, để IOException lan truyền hoặc chuyển thành trạng thái lỗi có thể quan sát.

Không retry mù quáng một write sau lỗi nếu không biết bao nhiêu byte đã được ghi. Với file format có cấu trúc, cần position, length, checksum hoặc record framing để xác định vùng hợp lệ và recovery.

## 13. Ví dụ: append record và force theo batch

Ví dụ sau minh họa một writer đơn giản ghi nhiều record vào file và force sau một batch. Đây không phải WAL production hoàn chỉnh; record framing và recovery cần được thiết kế riêng.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

void appendBatch(Path path, List<String> records) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {

        for (String record : records) {
            byte[] bytes = (record + "\n").getBytes(StandardCharsets.UTF_8);
            ByteBuffer buffer = ByteBuffer.wrap(bytes);

            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
        }

        channel.force(false);
    }
}
~~~

Ở đây, **force(false)** yêu cầu đồng bộ nội dung file; nếu protocol cần bảo đảm metadata như kích thước file, đánh giá **force(true)**. Nếu nhiều thread/process cùng append, cần một cơ chế phối hợp và record framing an toàn; không giả định chuỗi nhiều lần write của một record tự động là một transaction nguyên tử.

Batch force có nghĩa caller chỉ nên xác nhận các record trong batch sau khi force hoàn tất. Nếu force thất bại, kết quả của batch không được báo durable; recovery phải xác định record nào hợp lệ khi khởi động lại.

## 14. Quan sát và kiểm chứng durability

Chỉ đo thời gian **write()** là chưa đủ. Nếu yêu cầu durability, cần đo cả force/sync và kiểm tra khả năng phục hồi.

Các chỉ số hữu ích:

| Metric | Ý nghĩa |
|---|---|
| write_bytes_total | Tổng byte ứng dụng gửi ghi |
| flush_duration | Thời gian flush buffer ứng dụng |
| force_duration | Thời gian force/sync |
| force_failures_total | Số lần force/sync thất bại |
| close_failures_total | Số lỗi close |
| pending_dirty_bytes | Ước lượng dữ liệu đang chờ đồng bộ nếu hệ thống cung cấp |
| fsync_latency | Latency đồng bộ ở tầng hệ điều hành nếu đo được |
| durable_commit_latency | Thời gian từ khi nhận request đến điểm durability |
| recovery_truncated_records | Số record không đầy đủ được phát hiện khi recovery |

Cần phân biệt metric ứng dụng và metric hệ điều hành. **flush_duration** thấp không chứng minh storage nhanh; **force_duration** mới phản ánh phần lớn chi phí yêu cầu đồng bộ, nhưng vẫn phải đọc trong bối cảnh filesystem/device.

### 14.1. Kiểm thử crash recovery

Đối với file quan trọng, kiểm thử theo các điểm dừng khác nhau:

1. Sau write nhưng trước flush.
2. Sau flush nhưng trước force.
3. Sau force nhưng trước close.
4. Sau close.
5. Sau khi rename nhưng trước khi đồng bộ directory metadata nếu protocol có bước đó.

Dùng môi trường test có khả năng mô phỏng process crash hoặc hệ thống crash phù hợp. Kill process không mô phỏng đầy đủ mất điện vì kernel vẫn có thể writeback page cache. Không dùng test process kill để tuyên bố đã chứng minh power-loss durability.

Sau restart, kiểm tra record framing, checksum, sequence và recovery policy. Một file có thể chứa phần cuối bị ghi dở; reader cần nhận diện và xử lý vùng không hoàn chỉnh.

## 15. Những lỗi thường gặp

- **Coi flush là fsync:** flush chỉ đẩy buffer của lớp I/O xuống lớp dưới.
- **Coi close là durability:** close giải phóng tài nguyên, không thay thế force/sync.
- **Gọi sync trước flush:** byte còn trong Java buffer chưa tới file descriptor.
- **Bỏ qua lỗi close:** lỗi flush/close có thể chỉ xuất hiện ở cuối pipeline.
- **Dùng PrintWriter mà không checkError():** lỗi I/O có thể bị giữ lại.
- **Ghi một lần rồi giả định FileChannel.write tiêu thụ hết buffer:** cần lặp khi buffer còn dữ liệu.
- **Dùng force(false) dù cần metadata durability:** nội dung và metadata có thể cần mức đồng bộ khác nhau.
- **Giả định atomic move đồng nghĩa durable rename:** atomic visibility và durability là hai thuộc tính khác nhau.
- **Giả định mọi storage remote có semantics như local disk:** NFS, SMB, object store và provider có thể có bảo đảm khác nhau.
- **Force mỗi record mà không đo:** có thể làm throughput giảm mạnh.
- **Batch force nhưng trả success trước force:** ứng dụng báo durable trước khi protocol hoàn tất.
- **Chỉ test kill process:** chưa mô phỏng kernel crash hoặc power loss.
- **Không có recovery protocol:** force không tự xử lý partial record, checksum hoặc transaction ordering.

## 16. Checklist chọn flush, close và force

- [ ] Xác định dữ liệu đang nằm ở buffer nào: writer, stream, library hay kernel.
- [ ] Flush lớp buffer ngoài cùng trước khi yêu cầu đồng bộ descriptor/channel.
- [ ] Dùng try-with-resources để đóng stream/channel và xử lý IOException.
- [ ] Không coi close bình thường là cam kết dữ liệu bền vững.
- [ ] Dùng **FileChannel.force(false/true)** hoặc **FileDescriptor.sync()** khi durability yêu cầu.
- [ ] Chọn force metadata phù hợp với việc tạo, truncate, mở rộng hoặc cập nhật file.
- [ ] Xử lý partial write và lặp đến khi ByteBuffer được tiêu thụ hết.
- [ ] Xử lý lỗi write, flush, force, sync và close.
- [ ] Kiểm tra **PrintWriter.checkError()** nếu dùng PrintWriter.
- [ ] Với atomic replacement, xem xét cả file data, rename và directory metadata.
- [ ] Ghi rõ semantics khi dùng network filesystem hoặc storage provider.
- [ ] Đo force latency và chọn batch/group commit theo cửa sổ mất dữ liệu chấp nhận được.
- [ ] Kiểm thử recovery sau các điểm crash khác nhau.

## 17. Nguyên tắc áp dụng

- **flush()** đẩy buffer của Java I/O xuống stream bên dưới; nó không tự bảo đảm dữ liệu đã xuống storage.
- **close()** kết thúc vòng đời stream/channel/descriptor và thường flush buffer của wrapper theo contract; nó không tương đương force.
- **FileChannel.force()** và **FileDescriptor.sync()** là các API yêu cầu đồng bộ dữ liệu file xuống storage.
- Flush buffer Java trước khi force/sync descriptor hoặc channel.
- Dùng **force(true)** khi protocol cần đồng bộ cả nội dung và metadata; đánh giá **force(false)** khi chỉ cần nội dung.
- Kiểm tra semantics của filesystem, storage provider và thiết bị; không giả định mọi nền tảng có cùng durability guarantee.
- Atomic move bảo vệ tính nguyên tử của namespace khi được hỗ trợ, không tự bảo đảm rename bền vững qua crash.
- Xác nhận transaction sau điểm durability được định nghĩa; xử lý lỗi và recovery một cách tường minh.
- Đóng tài nguyên trong mọi đường đi, kể cả khi write/flush/force thất bại.
- Đo latency và kiểm thử crash recovery theo đúng loại sự cố cần chịu được.

**flush**, **close** và **force/sync** tạo thành các ranh giới khác nhau trong vòng đời ghi file. Khi biết dữ liệu đang ở tầng buffer nào, descriptor nào thuộc ownership của component và điểm nào mới đáp ứng durability contract, ứng dụng có thể vừa giải phóng file handle đúng lúc vừa tránh báo thành công trước khi dữ liệu được đồng bộ theo yêu cầu.
