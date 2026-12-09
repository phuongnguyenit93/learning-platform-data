# Phân biệt flush, close và yêu cầu độ bền dữ liệu

Khi ghi dữ liệu vào tệp trong Java, ba khái niệm thường bị nhầm lẫn là **flush**, **close** và **độ bền dữ liệu**. Chúng liên quan đến nhau nhưng giải quyết các vấn đề khác nhau:

- **flush** đẩy dữ liệu đang nằm trong bộ đệm của luồng xuống lớp bên dưới.
- **close** kết thúc việc sử dụng luồng và giải phóng tài nguyên; các luồng ghi có bộ đệm thường xả phần dữ liệu còn lại trước khi đóng.
- **Độ bền dữ liệu** là khả năng dữ liệu vẫn còn sau khi tiến trình hoặc hệ thống gặp sự cố. Muốn yêu cầu hệ điều hành đồng bộ dữ liệu tệp xuống thiết bị, cần dùng cơ chế như **FileChannel.force** hoặc **FileDescriptor.sync**.

Một lời gọi flush() thành công không chứng minh dữ liệu đã nằm an toàn trên thiết bị lưu trữ. Một lời gọi close() thành công cũng không tự động tạo ra cam kết đó. Khi thiết kế lưu trữ bền vững bằng tệp, cần hiểu từng lớp đệm và chọn đúng điểm đồng bộ.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ bằng Path, Files, định dạng bản ghi và tổ chức thư mục trong Java. Việc phân biệt ba khái niệm này giúp ứng dụng không xác nhận lưu thành công quá sớm và có thể xây dựng quy trình ghi, phục hồi dữ liệu phù hợp với mức độ quan trọng của bản ghi.

## 1. Dữ liệu đi qua nhiều lớp trước khi tới thiết bị

Khi ứng dụng ghi văn bản, dữ liệu thường đi qua nhiều lớp:

1. Mã ứng dụng gọi Writer.write.
2. BufferedWriter có thể giữ ký tự trong bộ đệm ký tự.
3. OutputStreamWriter mã hóa ký tự thành byte theo charset.
4. BufferedOutputStream có thể giữ byte trong bộ đệm byte.
5. Luồng hoặc channel bên dưới chuyển byte cho hệ điều hành.
6. Hệ điều hành và thiết bị lưu trữ có thể tiếp tục giữ dữ liệu trong cache trước khi ghi xuống môi trường lưu trữ ổn định.

Sơ đồ khái quát:

~~~text
Ứng dụng
   |
   v
BufferedWriter          Bộ đệm ký tự
   |
   v
OutputStreamWriter      Mã hóa ký tự thành byte
   |
   v
BufferedOutputStream    Bộ đệm byte
   |
   v
FileOutputStream / FileChannel
   |
   v
Cache của hệ điều hành
   |
   v
Bộ điều khiển và thiết bị lưu trữ
~~~

Không phải ứng dụng nào cũng dùng đủ mọi lớp. Chẳng hạn, Files.writeString có thể quản lý luồng bên trong; một ứng dụng khác có thể ghi byte trực tiếp qua FileChannel. Điều quan trọng là xác định lớp nào đang giữ dữ liệu và thao tác nào đẩy dữ liệu qua lớp đó.

Nếu chỉ gọi write, một phần dữ liệu có thể vẫn nằm trong bộ đệm của Java. Nếu gọi flush, dữ liệu được đẩy qua các lớp đệm của luồng theo hợp đồng của chúng, nhưng hệ điều hành vẫn có thể giữ dữ liệu trong cache. Nếu cần yêu cầu đồng bộ tệp, ứng dụng phải dùng cơ chế đồng bộ của API tệp.

## 2. flush() làm gì?

flush() yêu cầu luồng ghi đẩy dữ liệu đang được giữ trong bộ đệm của nó xuống đích bên dưới. Với các lớp bọc nhau, việc flush thường được truyền xuống lớp bên dưới.

Ví dụ với BufferedWriter:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndFlush(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {

        writer.write(text);
        writer.flush();

        // Các ký tự đang được đệm đã được chuyển xuống lớp bên dưới.
        // Điều này chưa chứng minh dữ liệu đã bền vững trên thiết bị.
    }
}
~~~

BufferedWriter.flush() xả bộ đệm ký tự và yêu cầu writer bên dưới flush. Nếu writer bên dưới là OutputStreamWriter, nó chuyển các byte đã mã hóa xuống luồng byte. Nếu luồng byte bên dưới cũng có bộ đệm, lệnh flush tiếp tục yêu cầu lớp đó xả dữ liệu.

Các luồng như BufferedOutputStream, BufferedWriter, DataOutputStream và OutputStreamWriter có hành vi flush theo hợp đồng của lớp. Với một lớp luồng tùy biến, cần xem tài liệu hoặc mã triển khai để biết flush thực hiện điều gì.

flush() hữu ích khi ứng dụng cần dữ liệu đã ghi được chuyển xuống lớp bên dưới trước khi tiếp tục một bước khác, ví dụ:

- Gửi phản hồi qua một luồng mạng đang mở.
- Ghi log để một tiến trình giám sát có thể đọc phần mới hơn.
- Đẩy dữ liệu khỏi bộ đệm ứng dụng trước khi một bước đồng bộ khác diễn ra.
- Ghi từng phần dữ liệu trong một phiên làm việc dài mà chưa muốn đóng luồng.

Không cần gọi flush() sau mọi lần write(). Việc flush liên tục có thể làm giảm hiệu năng vì mất cơ hội gom nhiều lần ghi thành các khối lớn. Hãy chọn ranh giới flush theo yêu cầu quan sát dữ liệu và độ trễ của ứng dụng.

## 3. flush() không đồng nghĩa với fsync

Khi flush() hoàn tất, dữ liệu đã được chuyển khỏi bộ đệm của các lớp luồng liên quan. Nhưng dữ liệu có thể vẫn nằm trong cache của hệ điều hành hoặc bộ điều khiển thiết bị.

Có thể hình dung các mốc như sau:

| Mốc | Điều đã được yêu cầu | Điều chưa được bảo đảm |
|---|---|---|
| write() | Chuyển dữ liệu vào luồng ghi | Dữ liệu có thể còn nằm trong bộ đệm Java |
| flush() | Xả bộ đệm của luồng xuống lớp bên dưới | Chưa có cam kết dữ liệu đã xuống thiết bị ổn định |
| close() | Kết thúc luồng và giải phóng tài nguyên; luồng ghi có bộ đệm thường xả dữ liệu còn lại | Không tự tạo cam kết đồng bộ vật lý |
| FileChannel.force(...) | Yêu cầu đồng bộ các cập nhật của tệp theo hợp đồng API | Không vượt qua mọi giới hạn phần cứng, provider hoặc thiết bị từ xa |
| FileDescriptor.sync() | Yêu cầu đồng bộ dữ liệu và thuộc tính đã sửa của file descriptor | Không thay thế thiết kế giao dịch, rename nguyên tử hoặc backup |

fsync là tên của một cơ chế đồng bộ ở cấp hệ điều hành trên các nền tảng POSIX. Trong Java NIO, thao tác gần với mục tiêu này là FileChannel.force. Với java.io, có thể dùng FileDescriptor.sync().

Vì vậy, nếu yêu cầu nghiệp vụ là “đẩy dữ liệu ra khỏi bộ đệm của Java”, flush() có thể đáp ứng. Nếu yêu cầu là “yêu cầu hệ điều hành đồng bộ dữ liệu tệp”, cần một API đồng bộ tệp. Hai yêu cầu không thể thay thế cho nhau.

## 4. close() làm gì?

close() kết thúc việc sử dụng luồng và giải phóng tài nguyên liên quan, ví dụ file descriptor hoặc handle hệ điều hành. Sau khi đóng, ứng dụng không được tiếp tục sử dụng luồng đó.

Đối với các lớp ghi có bộ đệm như BufferedWriter và BufferedOutputStream, quá trình đóng sẽ xả phần dữ liệu còn lại trước khi đóng luồng bên dưới. Writer.close() có hợp đồng flush trước khi đóng. Hành vi cụ thể của các lớp luồng khác phụ thuộc hợp đồng lớp đó; không nên tự giả định mọi lớp tùy biến đều xả dữ liệu theo cùng cách.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeAndClose(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write(text);
        // Không gọi flush riêng vẫn có thể ghi phần còn lại khi close.
    }
    // writer đã đóng tại đây.
}
~~~

try-with-resources tự gọi close() khi rời khỏi khối, kể cả khi thân khối phát sinh ngoại lệ. Cách viết này giúp tránh rò rỉ handle khi ứng dụng có nhiều nhánh lỗi.

Đóng luồng sớm cũng có ích khi ứng dụng đã hoàn tất một giai đoạn xử lý và muốn giải phóng tài nguyên để hệ điều hành có thể cho tiến trình khác mở, xóa hoặc đổi tên tệp. Điều này đặc biệt quan trọng trên môi trường mà việc xóa hoặc thay thế tệp đang mở bị hạn chế.

Tuy nhiên, đóng luồng không có nghĩa là mọi byte chắc chắn đã được ghi xuống thiết bị vật lý. Việc đóng giải phóng tài nguyên và hoàn tất hợp đồng của luồng; độ bền sau sự cố cần được yêu cầu riêng.

## 5. Vì sao phải xử lý lỗi khi flush và close?

flush() và close() có thể ném IOException. Ví dụ, thiết bị có thể đầy, ổ đĩa bị ngắt kết nối hoặc hệ thống tệp gặp lỗi trong lúc xả dữ liệu. Một lần write() trước đó không phát sinh lỗi không có nghĩa phần dữ liệu đã được ghi thành công hoàn toàn.

~~~java
try (var output = Files.newOutputStream(file)) {
    output.write(bytes);
    output.flush();
} catch (IOException ex) {
    // Ghi nhận thao tác lưu thất bại và xử lý theo chính sách phục hồi.
}
~~~

Khi dùng try-with-resources, nếu thân khối đã ném ngoại lệ và close() cũng ném ngoại lệ, ngoại lệ từ lúc đóng được lưu dưới dạng **suppressed exception**. Ngoại lệ chính vẫn được ném ra. Có thể xem các ngoại lệ phụ bằng getSuppressed() khi cần chẩn đoán.

~~~java
try {
    writeRecord(file);
} catch (IOException ex) {
    logPrimaryFailure(ex);

    for (Throwable suppressed : ex.getSuppressed()) {
        logCloseFailure(suppressed);
    }
}
~~~

Trong ứng dụng thực tế, log cần có tên thao tác, đường dẫn đã được che thông tin nhạy cảm nếu cần, mã bản ghi và nguyên nhân lỗi. Không nên bắt IOException rồi bỏ qua, cũng không nên trả về trạng thái thành công nếu flush hoặc close thất bại.

### 5.1. Lưu ý với PrintWriter

PrintWriter có hành vi đặc biệt: nhiều lỗi I/O không được ném ra ngoài dưới dạng IOException; chúng được ghi vào trạng thái lỗi nội bộ. Nếu dùng PrintWriter, cần gọi checkError() để kiểm tra trạng thái lỗi.

~~~java
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeWithPrintWriter(Path file, String text) throws Exception {
    try (PrintWriter writer = new PrintWriter(
            Files.newBufferedWriter(file, StandardCharsets.UTF_8))) {
        writer.println(text);
        writer.flush();

        if (writer.checkError()) {
            throw new java.io.IOException("Không ghi được nội dung");
        }
    }
}
~~~

Với mã lưu trữ quan trọng, BufferedWriter hoặc OutputStream thường giúp việc truyền lỗi rõ ràng hơn. Nếu dùng PrintWriter, đừng quên kiểm tra lỗi trước khi xác nhận thao tác thành công.

## 6. Độ bền dữ liệu là gì?

Độ bền dữ liệu (durability) là khả năng dữ liệu đã được xác nhận ghi vẫn tồn tại sau các sự cố như:

- Tiến trình bị dừng đột ngột.
- Máy ảo hoặc hệ điều hành bị dừng.
- Mất điện.
- Thiết bị lưu trữ gặp lỗi trong lúc ghi.
- Máy chủ hoặc hệ thống tệp mạng bị mất kết nối.

Một ứng dụng có thể ghi xong vào bộ đệm Java, gọi flush() và đóng luồng mà dữ liệu vẫn chưa được đồng bộ xuống thiết bị. Nếu máy mất điện trước khi cache được ghi ổn định, dữ liệu gần nhất có thể mất.

Độ bền còn phụ thuộc phần cứng và cấu hình: cache có pin bảo vệ, bộ điều khiển, firmware, filesystem journal, cấu hình mount, thiết bị lưu trữ và giao thức mạng. Java có thể yêu cầu đồng bộ thông qua API, nhưng không thể bảo đảm mọi lớp phần cứng đều thực hiện đúng cam kết trong mọi sự cố.

Vì vậy, hãy mô tả yêu cầu theo mức cụ thể:

- **Ghi xong ở tầng ứng dụng:** lời gọi ghi đã hoàn tất.
- **Xả bộ đệm Java:** các luồng liên quan đã được flush hoặc close thành công.
- **Yêu cầu đồng bộ tệp:** gọi force hoặc sync sau khi dữ liệu đã được chuyển xuống channel/descriptor.
- **Ghi an toàn khi cập nhật:** kết hợp tệp tạm, đồng bộ, đổi tên nguyên tử và quy trình phục hồi.
- **Bảo vệ trước mất thiết bị hoặc xóa nhầm:** cần backup, bản sao độc lập và kiểm tra phục hồi.

## 7. FileChannel.force() trong Java NIO

FileChannel.force(boolean metaData) yêu cầu đồng bộ các cập nhật của tệp được đại diện bởi channel với thiết bị lưu trữ. Tham số quyết định có yêu cầu đồng bộ cả metadata của tệp hay không:

- force(false): yêu cầu đồng bộ nội dung tệp; metadata không bắt buộc phải đồng bộ cùng, trừ khi cần để bảo đảm nội dung.
- force(true): yêu cầu đồng bộ cả nội dung và metadata của tệp.

Ví dụ ghi byte trực tiếp rồi yêu cầu đồng bộ:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path file, String text) throws IOException {
    Path absoluteFile = file.toAbsolutePath().normalize();
    Files.createDirectories(absoluteFile.getParent());
    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            absoluteFile,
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

Vòng lặp ghi cho đến khi ByteBuffer hết dữ liệu vì một lần channel.write() không nhất thiết ghi hết toàn bộ buffer. force(true) được gọi sau khi dữ liệu đã được chuyển vào channel và trước khi đóng channel.

Ví dụ này minh họa đồng bộ tệp, nhưng đang cắt tệp đích trước khi ghi nội dung mới. Nếu tiến trình dừng giữa chừng, phiên bản cũ có thể đã mất và tệp mới có thể chỉ chứa một phần. Với bản ghi quan trọng, cần ghi vào tệp tạm rồi thay thế tệp chính theo quy trình an toàn hơn.

Theo hợp đồng Java, bảo đảm mạnh nhất của force áp dụng khi tệp nằm trên thiết bị lưu trữ cục bộ. Với tệp nằm trên thiết bị từ xa, không có cùng mức bảo đảm. Cũng không nên suy luận rằng force(true) vượt qua được mọi cache hoặc lỗi của bộ điều khiển và firmware.

## 8. FileDescriptor.sync() trong java.io

Nếu ứng dụng dùng FileOutputStream, có thể lấy FileDescriptor bằng getFD() rồi gọi sync():

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeAndSync(Path file, String text) throws IOException {
    Files.createDirectories(file.toAbsolutePath().normalize().getParent());
    try (FileOutputStream output = new FileOutputStream(file.toFile())) {
        output.write(text.getBytes(StandardCharsets.UTF_8));
        output.flush();
        output.getFD().sync();
    }
}
~~~

flush() đẩy dữ liệu khỏi bộ đệm của luồng nếu có. sync() yêu cầu đồng bộ dữ liệu và thuộc tính đã sửa của file descriptor với thiết bị lưu trữ theo khả năng nền tảng.

FileOutputStream trong ví dụ mở tệp theo chế độ ghi mới nội dung từ đầu, nên có thể cắt nội dung cũ. Nếu cần giữ bản cũ khi cập nhật, không dùng ví dụ này trực tiếp trên tệp chính; hãy áp dụng quy trình tệp tạm.

FileDescriptor.sync() có thể ném SyncFailedException, một lớp con của IOException, nếu hệ thống không thể đồng bộ. Không được bỏ qua lỗi này nếu yêu cầu nghiệp vụ coi đồng bộ là điều kiện để xác nhận lưu thành công.

Với Java NIO, thường nên dùng FileChannel.force vì channel cung cấp cách ghi theo buffer và điều khiển vị trí rõ ràng. FileDescriptor.sync() vẫn hữu ích trong mã đang dùng API java.io.

## 9. Flush một Writer trước khi yêu cầu đồng bộ tệp

Khi dùng Writer, dữ liệu ban đầu là ký tự. Trước khi yêu cầu đồng bộ ở cấp tệp, các ký tự cần được mã hóa thành byte và chuyển xuống channel hoặc descriptor.

Một cách rõ ràng là dùng FileChannel để ghi byte đã mã hóa:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "records", "user-1001.dat")
               .toAbsolutePath()
               .normalize();
Files.createDirectories(file.getParent());

String text = "Bản ghi người dùng";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

try (FileChannel channel = FileChannel.open(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
~~~

Nếu cần ghi theo luồng ký tự, hãy bảo đảm writer đã chuyển hết dữ liệu và hoàn tất mã hóa trước khi gọi force. Có thể dùng một lớp bọc OutputStream mà close() chỉ flush, không đóng channel, để đóng writer trước rồi force channel:

~~~java
import java.io.BufferedWriter;
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.channels.Channels;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTextAndForce(Path file, String text) throws IOException {
    Path absoluteFile = file.toAbsolutePath().normalize();
    Files.createDirectories(absoluteFile.getParent());

    try (FileChannel channel = FileChannel.open(
            absoluteFile,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        OutputStream channelOutput = Channels.newOutputStream(channel);
        OutputStream nonClosingOutput = new FilterOutputStream(channelOutput) {
            @Override
            public void close() throws IOException {
                flush();
            }
        };

        try (Writer writer = new BufferedWriter(
                new OutputStreamWriter(nonClosingOutput, StandardCharsets.UTF_8))) {
            writer.write(text);
        }

        // Writer đã đóng và hoàn tất việc mã hóa; channel vẫn còn mở.
        channel.force(true);
    }
}
~~~

Lớp bọc nonClosingOutput giữ channel mở khi writer đóng. Nhờ đó, Writer.close() có thể hoàn tất mã hóa và xả dữ liệu, sau đó channel.force(true) mới yêu cầu đồng bộ tệp. Đây là kỹ thuật hữu ích khi cần kết hợp API ký tự và channel; với nội dung đã có sẵn trong một chuỗi, mã hóa thành byte rồi ghi trực tiếp thường đơn giản hơn.

## 10. flush, close và force trong cùng một quy trình

Với một luồng ghi có bộ đệm, trình tự phụ thuộc vào việc writer có sở hữu channel/descriptor bên dưới hay không:

1. Ghi dữ liệu vào writer hoặc output stream.
2. Gọi flush() khi cần xả bộ đệm Java ở một ranh giới rõ ràng.
3. Hoàn tất mã hóa ký tự trước khi yêu cầu đồng bộ. Nếu đóng writer sẽ đóng luôn channel/descriptor, hãy dùng lớp bọc không đóng tài nguyên bên dưới hoặc mã hóa thành byte trước.
4. Gọi force hoặc sync khi channel/descriptor vẫn còn mở.
5. Đóng channel/descriptor và chỉ xác nhận lưu thành công sau khi mọi thao tác bắt buộc hoàn tất.

Nếu dùng writer bọc channel, ví dụ ở phần trước dùng lớp bọc không đóng channel để writer có thể đóng và hoàn tất mã hóa trước khi gọi force. Nếu dùng FileChannel ghi byte trực tiếp, không có bộ đệm ký tự cần đóng; có thể gọi force sau vòng lặp ghi và trước khi đóng channel. Với FileOutputStream ghi byte trực tiếp, gọi sync sau khi ghi/flush và trước khi luồng đóng.

Không có quy trình chung cho mọi loại stream vì một số đích ghi không phải tệp, ví dụ socket, pipe hoặc luồng tùy biến. force chỉ áp dụng cho channel hỗ trợ thao tác đó, còn sync chỉ có ý nghĩa với file descriptor của tệp.

## 11. Tại sao force vẫn chưa đủ cho cập nhật an toàn?

Giả sử ứng dụng đang có bản ghi user-1001.dat. Nó mở tệp chính, cắt nội dung cũ, ghi dữ liệu mới và gọi force(true). Nếu tiến trình bị dừng giữa lúc ghi trước khi force hoàn tất, tệp chính có thể chứa nội dung dở dang. Force không thể khôi phục phiên bản cũ đã bị cắt.

Để bảo vệ bản ghi, thường dùng quy trình ghi tệp tạm:

1. Tạo tệp tạm trong cùng thư mục với tệp chính.
2. Ghi toàn bộ nội dung mới vào tệp tạm.
3. Flush các lớp ghi và gọi force(true) trên channel của tệp tạm.
4. Đóng tệp tạm.
5. Di chuyển tệp tạm sang tên chính bằng ATOMIC_MOVE nếu provider hỗ trợ.
6. Có chính sách phục hồi cho tệp tạm còn sót sau sự cố.

Ví dụ phần ghi tệp tạm và thay thế:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceRecord(Path target, String content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "record-", ".tmp");
    boolean moved = false;

    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temp,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        moved = true;
    } catch (AtomicMoveNotSupportedException ex) {
        throw new IOException(
            "Hệ thống tệp không hỗ trợ thay thế nguyên tử", ex
        );
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Đây là ví dụ minh họa; hành vi thay thế tệp đích khi kết hợp ATOMIC_MOVE còn phụ thuộc provider và cần kiểm thử trên hệ thống tệp triển khai. Nếu tính nguyên tử là yêu cầu bắt buộc, không nên tự động chuyển sang thao tác move thông thường khi provider không hỗ trợ. Cần giữ lại bản cũ và báo lỗi.

Ngay cả khi tệp tạm đã được force và rename nguyên tử thành công, độ bền của mục thư mục sau rename vẫn phụ thuộc hệ điều hành và filesystem. Java NIO không cung cấp cách đồng bộ metadata thư mục hoạt động đồng nhất trên mọi nền tảng. Với yêu cầu chịu được mất điện nghiêm ngặt, phải xác định môi trường triển khai, xem xét giải pháp nền tảng chuyên biệt và kiểm thử phục hồi thực tế.

## 12. Đóng luồng và thay thế tệp đang mở

Trên một số hệ thống, tệp đang mở có thể bị xóa hoặc đổi tên; trên môi trường khác, thao tác đó có thể thất bại tùy chế độ chia sẻ handle. Vì vậy, trước khi thay thế hoặc xóa tệp, hãy đóng các luồng do ứng dụng mở.

~~~java
try (var reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    // Đọc và xử lý bản ghi.
}
// Reader đã đóng tại đây; có thể tiến hành bước thay thế theo quy trình.
~~~

Không giữ Reader, InputStream hoặc FileChannel sống lâu hơn cần thiết. Nếu nhiều thread cùng đọc và ghi, phối hợp bằng khóa ở tầng ứng dụng để reader không tiếp tục dựa vào trạng thái cũ trong lúc writer thay thế bản ghi.

Đóng luồng cũng giúp giải phóng handle khi có lỗi. Nếu ứng dụng bỏ qua close, có thể gặp lỗi không xóa hoặc đổi tên được tệp, cạn tài nguyên hệ thống hoặc dữ liệu còn nằm trong bộ đệm của Java.

## 13. Những giới hạn cần hiểu khi yêu cầu độ bền

Các API đồng bộ rất quan trọng nhưng không tạo ra một bảo đảm tuyệt đối độc lập với môi trường:

- FileChannel.force có bảo đảm mạnh nhất trên thiết bị lưu trữ cục bộ; với thiết bị từ xa, mức bảo đảm khác.
- FileDescriptor.sync phụ thuộc hỗ trợ của hệ điều hành và thiết bị.
- Bộ điều khiển hoặc firmware có thể có cache và hành vi riêng.
- Đồng bộ nội dung tệp không tự động đồng bộ mục thư mục sau khi tạo, đổi tên hoặc xóa.
- ATOMIC_MOVE bảo vệ tính nguyên tử của thao tác đổi tên khi được hỗ trợ; nó không tự bảo đảm dữ liệu đã bền vững.
- Backup bảo vệ trước một số loại mất dữ liệu mà force không thể giải quyết, như hỏng thiết bị hoặc xóa nhầm.
- Checksum giúp phát hiện nội dung bị hỏng hoặc thay đổi; nó không tự phục hồi nội dung.

Vì vậy, thiết kế lưu trữ cần kết hợp nhiều cơ chế: ghi tệp tạm, force/sync, thay thế nguyên tử, khóa writer, version, checksum, backup và quy trình phục hồi.

## 14. Kiểm thử flush, close và độ bền

Không thể chứng minh độ bền trước mọi kiểu mất điện chỉ bằng một unit test chạy trong JVM. Tuy vậy, có thể kiểm thử từng lớp hành vi và thực hiện kiểm thử sự cố trên môi trường triển khai.

| Nhóm kiểm thử | Cách kiểm tra | Kết quả cần xác nhận |
|---|---|---|
| Bộ đệm Java | Ghi vào BufferedWriter, gọi flush rồi mở reader khác đọc | Nội dung đã được đẩy khỏi bộ đệm writer |
| Đóng luồng | Ghi dữ liệu rồi thoát try-with-resources | Luồng đã đóng và tài nguyên được giải phóng |
| Lỗi flush/close | Dùng filesystem hoặc stream thử nghiệm có thể phát sinh lỗi | Ứng dụng không báo thành công khi flush/close thất bại |
| Lỗi PrintWriter | Tạo tình huống ghi lỗi và gọi checkError() | Ứng dụng phát hiện trạng thái lỗi |
| Đồng bộ channel | Ghi byte rồi gọi force(true) | Lệnh force hoàn tất hoặc trả lỗi được xử lý |
| Đồng bộ descriptor | Ghi qua FileOutputStream, gọi sync() | Lệnh sync hoàn tất hoặc SyncFailedException được xử lý |
| Dừng tiến trình | Dừng tiến trình ở các giai đoạn ghi, flush, force và move | Quy trình khởi động lại phát hiện và xử lý tệp tạm/bản ghi dở |
| Mất điện hoặc reset thiết bị | Thử nghiệm trên môi trường phần cứng có kiểm soát | Xác nhận hành vi thực tế theo mục tiêu độ bền |
| Backup và phục hồi | Khôi phục bản sao sang thư mục thử nghiệm | Bản sao có thể đọc, xác thực và dùng lại |

Khi kiểm thử flush, cần mở reader sau khi flush trong điều kiện cùng hệ thống tệp để xác nhận dữ liệu đã đi qua bộ đệm Java. Điều này không chứng minh dữ liệu đã được ghi vật lý xuống thiết bị.

Khi kiểm thử crash, không dùng việc kết thúc bình thường bằng close() để mô phỏng mất điện. Cần dừng tiến trình đột ngột hoặc dùng môi trường thử nghiệm có thể mô phỏng sự cố. Không thực hiện thử nghiệm mất điện trên thiết bị chứa dữ liệu thật.

## 15. Quy trình lựa chọn theo yêu cầu ứng dụng

| Yêu cầu | Cách xử lý phù hợp |
|---|---|
| Muốn dữ liệu rời khỏi bộ đệm Java ngay | Gọi flush() trên luồng ghi |
| Hoàn tất một tệp và giải phóng tài nguyên | Đóng bằng try-with-resources |
| Ghi tệp và yêu cầu đồng bộ nội dung/metadata | Dùng FileChannel.force(true) |
| Đang dùng FileOutputStream và cần đồng bộ | Gọi flush() rồi getFD().sync() |
| Cập nhật bản ghi mà vẫn giữ phiên bản cũ khi ghi lỗi | Ghi tệp tạm, force, rồi move theo chính sách nguyên tử |
| Bảo vệ trước hỏng thiết bị hoặc xóa nhầm | Duy trì backup độc lập và kiểm thử phục hồi |
| Có nhiều tiến trình cùng ghi | Dùng khóa hoặc một cơ chế ghi tập trung |

Không nên thêm flush() sau mọi lần ghi chỉ vì nghĩ rằng điều đó làm dữ liệu an toàn hơn. Hãy đặt ranh giới flush theo nhu cầu của ứng dụng, rồi dùng force/sync nếu cần yêu cầu đồng bộ ở cấp tệp.

## 16. Những nguyên tắc cần giữ trong mã nguồn

- Hiểu dữ liệu đang được giữ ở bộ đệm ký tự, bộ đệm byte hay cache của hệ điều hành.
- Dùng flush() để xả bộ đệm của luồng; không xem nó là fsync.
- Dùng close() để hoàn tất luồng và giải phóng tài nguyên; không xem nó là cam kết dữ liệu đã xuống thiết bị.
- Dùng try-with-resources để đóng luồng ngay cả khi có lỗi.
- Xử lý IOException từ write, flush, close, force và sync.
- Khi dùng PrintWriter, kiểm tra checkError() vì lỗi ghi có thể không được ném ra.
- Dùng FileChannel.force(true) hoặc FileDescriptor.sync() khi yêu cầu đồng bộ tệp.
- Đảm bảo dữ liệu ký tự đã được mã hóa và chuyển xuống channel trước khi gọi force.
- Không ghi đè trực tiếp bản ghi quan trọng nếu cần giữ phiên bản cũ khi xảy ra sự cố.
- Kết hợp force với tệp tạm, thay thế nguyên tử, khóa và quy trình phục hồi.
- Kiểm thử trên đúng filesystem và thiết bị mà ứng dụng hỗ trợ.
- Duy trì backup độc lập vì đồng bộ tệp không bảo vệ trước mọi dạng mất dữ liệu.

Khi phân biệt đúng flush, close và yêu cầu độ bền, ứng dụng có thể xác định chính xác lúc nào dữ liệu đã rời bộ đệm Java, lúc nào tài nguyên đã được giải phóng và lúc nào đã yêu cầu hệ thống đồng bộ tệp. Đây là cơ sở để đưa ra xác nhận lưu dữ liệu đáng tin cậy và xây dựng quy trình phục hồi phù hợp.

