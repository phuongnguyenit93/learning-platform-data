# Theo dõi đường đi từ bộ đệm Java tới thiết bị lưu trữ

Một lời gọi ghi trong Java không có nghĩa dữ liệu đã nằm trên bề mặt lưu trữ của ổ đĩa. Dữ liệu thường đi qua nhiều lớp: bộ đệm ký tự, bộ mã hóa, bộ đệm byte, API luồng hoặc channel, cache trang của hệ điều hành, hệ thống tệp, hàng đợi I/O, bộ điều khiển và cuối cùng là thiết bị lưu trữ.

Mỗi lớp có thể xác nhận hoàn tất ở một thời điểm khác nhau. Vì vậy, ứng dụng cần phân biệt **ghi xong ở tầng Java**, **đã chuyển dữ liệu cho hệ điều hành**, **đã yêu cầu đồng bộ tệp** và **đạt mức độ bền mà thiết bị triển khai có thể cung cấp**. Nếu nhầm các mốc này, chương trình có thể trả về thành công trong khi dữ liệu mới vẫn còn trong cache dễ mất khi sự cố xảy ra.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Theo dõi đường đi dữ liệu giúp chọn đúng thời điểm flush, close, force, xác định giới hạn của filesystem và thiết bị, đồng thời thiết kế quy trình ghi, thay thế và phục hồi phù hợp.

## 1. Bức tranh tổng thể của đường đi ghi dữ liệu

Khi ứng dụng ghi một chuỗi văn bản vào tệp, luồng xử lý thường có dạng khái quát:

~~~text
Dữ liệu trong ứng dụng
        |
        v
Bộ đệm ký tự (ví dụ BufferedWriter)
        |
        v
Bộ mã hóa charset (ví dụ OutputStreamWriter)
        |
        v
Bộ đệm byte (nếu ứng dụng sử dụng)
        |
        v
Java I/O hoặc NIO (OutputStream / FileChannel)
        |
        v
Lời gọi hệ điều hành
        |
        v
Cache trang / cache ghi của hệ điều hành
        |
        v
Hệ thống tệp và lớp block I/O
        |
        v
Driver và bộ điều khiển lưu trữ
        |
        v
Cache của thiết bị (nếu có)
        |
        v
Môi trường lưu trữ ổn định (SSD, HDD, ...)
~~~

Đây là mô hình khái niệm. Một chương trình có thể bỏ qua một số lớp, dùng nhiều lớp bọc hơn hoặc đi qua một đường triển khai khác tùy JDK, hệ điều hành, provider và loại thiết bị. Ví dụ, ghi byte trực tiếp qua FileChannel không cần bộ đệm ký tự; ghi vào ổ mạng có thể đi qua cache và giao thức của client/server.

Điều quan trọng là không gộp tất cả các lớp thành một khái niệm chung gọi là “đã ghi”. Mỗi lớp có ranh giới hoàn tất riêng:

| Lớp | Dữ liệu đang ở đâu? | Điều gì có thể xảy ra tiếp theo? |
|---|---|---|
| Ứng dụng | Biến, object hoặc ByteBuffer | Chưa được chuyển cho luồng |
| Bộ đệm Java | Ký tự hoặc byte trong heap/direct memory | Chờ flush, buffer đầy hoặc close |
| API I/O | Dữ liệu được gửi qua lời gọi hệ điều hành | Có thể chỉ mới vào cache của OS |
| Cache hệ điều hành | Trang dữ liệu đã được đánh dấu dirty | Kernel ghi xuống thiết bị sau đó |
| Hệ thống tệp | Dữ liệu và metadata được quản lý theo cấu trúc filesystem | Journal, allocation và writeback có thể tiếp tục |
| Hàng đợi và driver | Các yêu cầu block đang được xử lý | Thiết bị có thể chưa hoàn tất ghi vật lý |
| Cache thiết bị | Dữ liệu trong bộ nhớ của controller hoặc ổ đĩa | Cần cơ chế flush/FUA hoặc cache có bảo vệ |
| Thiết bị lưu trữ | Dữ liệu đã được ghi vào môi trường ổn định theo khả năng thiết bị | Vẫn chịu rủi ro hỏng thiết bị hoặc lỗi firmware |

Một thao tác hoàn tất ở lớp trên không tự chứng minh mọi lớp dưới đã hoàn tất.

## 2. Bộ đệm trong ứng dụng Java

### 2.1. Bộ đệm ký tự

Khi ghi văn bản, ứng dụng thường dùng Writer. BufferedWriter giữ các ký tự trong bộ nhớ để gom nhiều lần ghi nhỏ thành ít lần chuyển xuống lớp bên dưới hơn.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeText(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write(text);
    }
}
~~~

Trong lúc gọi writer.write, dữ liệu có thể chỉ được chép vào bộ đệm ký tự. Khi bộ đệm đầy, khi gọi flush hoặc khi đóng writer, các ký tự mới được chuyển tiếp xuống Writer bên dưới.

BufferedWriter cải thiện hiệu năng cho các lần ghi nhỏ. Nó không phải bộ đệm bền vững: nội dung còn nằm trong heap sẽ mất nếu tiến trình bị kết thúc đột ngột trước khi xả.

### 2.2. Bộ mã hóa charset

OutputStreamWriter chuyển ký tự thành byte theo charset được chọn. Ví dụ, UTF-8 có thể mã hóa một ký tự thành một hoặc nhiều byte. Bộ mã hóa cũng có thể giữ trạng thái giữa các lần ghi, nhất là với các chuỗi ký tự cần xử lý theo đơn vị mã.

Khi ghi văn bản, cần hoàn tất việc mã hóa trước khi yêu cầu đồng bộ ở cấp tệp. Đóng Writer thường hoàn tất phần mã hóa còn lại và xả dữ liệu xuống OutputStream bên dưới.

Không nên tính vị trí byte bằng số ký tự Java. Nếu định dạng tệp đánh địa chỉ theo byte, offset phải dựa trên số byte sau khi mã hóa.

### 2.3. Bộ đệm byte

BufferedOutputStream có thể gom các byte trước khi gọi luồng bên dưới. Nếu ứng dụng bọc nhiều lớp, một lần flush ở lớp ngoài cần truyền yêu cầu xuống các lớp dưới theo hợp đồng của chúng.

~~~java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeBytes(Path file, byte[] bytes) throws IOException {
    try (BufferedOutputStream output = new BufferedOutputStream(
            Files.newOutputStream(file))) {
        output.write(bytes);
        output.flush();
    }
}
~~~

Sau flush, các byte đã được chuyển khỏi bộ đệm BufferedOutputStream. Tuy nhiên, điều đó chưa có nghĩa hệ điều hành đã đẩy dữ liệu xuống thiết bị vật lý.

### 2.4. ByteBuffer và bộ nhớ trực tiếp

NIO cho phép ghi qua ByteBuffer. ByteBuffer có thể dùng bộ nhớ heap hoặc direct memory:

- Heap ByteBuffer lưu byte trong heap của JVM.
- Direct ByteBuffer lưu vùng byte ngoài heap và có thể giảm một số lần sao chép trung gian khi làm việc với I/O native.
- Cả hai loại đều không tự tạo ra bảo đảm độ bền.
- Direct buffer không đồng nghĩa với direct I/O và không tự bỏ qua page cache của hệ điều hành.

Dù dùng loại buffer nào, ứng dụng vẫn phải chờ thao tác ghi hoàn tất, xử lý ghi từng phần và gọi cơ chế đồng bộ tệp khi yêu cầu độ bền cần điều đó.

## 3. Từ Java I/O hoặc NIO sang hệ điều hành

Khi bộ đệm Java được xả hoặc khi ứng dụng ghi trực tiếp qua channel, dữ liệu được chuyển tới API hệ điều hành. Ví dụ:

- FileOutputStream ghi qua file descriptor hoặc handle của hệ điều hành.
- Files.newOutputStream cung cấp OutputStream do provider tạo.
- FileChannel.write ghi các byte trong ByteBuffer tại vị trí của channel hoặc offset được chỉ định.
- AsynchronousFileChannel gửi yêu cầu và thông báo kết quả sau qua Future hoặc CompletionHandler.

Khi lời gọi write trả về thành công, điều đó cho biết số byte tương ứng đã được chấp nhận theo hợp đồng của API. Trên hệ điều hành phổ biến, dữ liệu có thể mới được chép vào cache trang của kernel và được đánh dấu là dirty. Kernel sẽ ghi xuống thiết bị theo lịch writeback hoặc khi có yêu cầu đồng bộ.

Vì vậy, các khẳng định sau không tương đương:

1. Java đã chấp nhận dữ liệu vào bộ đệm.
2. Lời gọi I/O đã chuyển dữ liệu cho hệ điều hành.
3. Một tiến trình khác có thể nhìn thấy dữ liệu mới qua filesystem.
4. Dữ liệu đã được yêu cầu đồng bộ xuống thiết bị.
5. Dữ liệu đã đạt mức bền vững sau mất điện theo khả năng phần cứng.

Một reader khác có thể đọc được dữ liệu mới từ page cache trước khi dữ liệu được ghi ổn định xuống thiết bị. **Khả năng nhìn thấy dữ liệu** và **độ bền sau sự cố** là hai thuộc tính khác nhau.

## 4. Cache trang của hệ điều hành

Nhiều hệ điều hành dùng page cache để tăng tốc đọc và ghi tệp. Khi ứng dụng ghi, kernel có thể cập nhật các trang cache trong bộ nhớ RAM rồi đánh dấu chúng cần được ghi xuống thiết bị.

Cơ chế này giúp:

- Gom nhiều lần ghi nhỏ thành các lần ghi lớn.
- Giảm số lần truy cập thiết bị.
- Cho phép ứng dụng tiếp tục làm việc mà không phải chờ từng lần ghi vật lý.
- Phục vụ các lần đọc sau từ cache nếu dữ liệu vẫn còn trong bộ nhớ.

Nhưng page cache thường nằm trong RAM dễ mất khi mất điện. Kernel có thể ghi các trang dirty xuống thiết bị theo chu kỳ, khi áp lực bộ nhớ tăng hoặc khi ứng dụng yêu cầu đồng bộ. Thời điểm writeback tự động không phải cam kết cho một giao dịch cụ thể.

Ví dụ, ứng dụng ghi bản ghi A rồi trả về thành công. Ngay sau đó, máy bị mất điện trước khi kernel ghi trang dirty xuống thiết bị. Nếu ứng dụng không yêu cầu đồng bộ và thiết bị không có cơ chế bảo vệ phù hợp, bản ghi mới có thể mất hoặc chỉ còn một phần.

Không nên dùng việc chờ vài giây, đọc lại tệp hoặc quan sát kích thước tệp để suy ra page cache đã được ghi bền vững. Cần dùng API đồng bộ phù hợp với yêu cầu và hiểu giới hạn của nền tảng.

## 5. Hệ thống tệp làm gì với dữ liệu?

Hệ thống tệp quản lý tên tệp, thư mục, metadata, vị trí lưu trữ và cách phục hồi cấu trúc sau sự cố. Một lần ghi có thể làm thay đổi nhiều thành phần:

- Nội dung các block dữ liệu.
- Kích thước tệp.
- Timestamp và các thuộc tính.
- Metadata ánh xạ block hoặc extent.
- Journal hoặc log metadata của filesystem.
- Mục thư mục khi tạo, xóa hoặc đổi tên tệp.

Một số filesystem ghi journal cho metadata; một số cấu hình hoặc filesystem có cơ chế journaling dữ liệu khác nhau. Journaling giúp filesystem phục hồi cấu trúc metadata sau crash, nhưng không tự biến nhiều lần ghi ứng dụng thành một giao dịch nguyên tử.

Ví dụ, nếu bản ghi gồm header, payload và checksum, filesystem có thể khôi phục cấu trúc thư mục mà payload vẫn bị thiếu hoặc checksum không khớp. Ứng dụng cần định dạng bản ghi có thể phát hiện trạng thái chưa hoàn chỉnh và có quy trình phục hồi riêng.

Cần phân biệt:

- **Tính nhất quán của filesystem:** cấu trúc nội bộ của filesystem có thể được phục hồi và kiểm tra.
- **Tính toàn vẹn của bản ghi ứng dụng:** nội dung đáp ứng schema, version, checksum và bất biến nghiệp vụ.
- **Tính nguyên tử của cập nhật:** reader quan sát bản cũ hoặc bản mới theo một điểm chuyển trạng thái, thay vì trạng thái trung gian.
- **Độ bền:** dữ liệu đã xác nhận vẫn còn sau sự cố trong phạm vi bảo đảm của hệ thống.

Một filesystem có journal không thay thế checksum, giao thức commit hoặc transaction của ứng dụng.

## 6. Từ filesystem tới thiết bị lưu trữ

Sau khi filesystem chuẩn bị các yêu cầu ghi, lớp block I/O và driver chuyển chúng tới thiết bị. Tùy kiến trúc, đường đi có thể gồm:

1. Hệ thống tệp ánh xạ dữ liệu và metadata thành các yêu cầu block.
2. Lớp block I/O xếp hàng và sắp xếp yêu cầu.
3. Driver gửi lệnh tới bộ điều khiển.
4. Bộ điều khiển hoặc thiết bị tiếp nhận dữ liệu.
5. Dữ liệu có thể đi qua cache của thiết bị.
6. Firmware ghi dữ liệu vào môi trường lưu trữ ổn định.

Một lần thiết bị báo hoàn tất có thể có ý nghĩa khác nhau tùy loại lệnh, cấu hình cache và khả năng thiết bị. Các giao thức lưu trữ có cơ chế yêu cầu flush cache hoặc Force Unit Access (FUA) để kiểm soát thứ tự và độ bền của ghi. Hệ điều hành và driver cần chuyển yêu cầu đồng bộ xuống đúng lớp.

### 6.1. HDD

Ổ cứng HDD ghi dữ liệu lên đĩa từ. Nó có thể dùng cache ghi trong RAM của ổ để tăng tốc. Nếu cache là volatile và mất điện trước khi dữ liệu được ghi xuống platter, nội dung mới có thể mất. Một số thiết bị hoặc hệ thống có nguồn dự phòng giúp bảo vệ cache; cần xem cấu hình và tài liệu thiết bị.

### 6.2. SSD và NVMe

SSD ghi qua controller và Flash Translation Layer (FTL), lớp ánh xạ địa chỉ logic sang vị trí NAND vật lý. Việc ghi có thể liên quan đến ghi trang mới, cập nhật bảng ánh xạ và thu gom rác. SSD cũng có thể có cache ghi volatile hoặc cơ chế bảo vệ mất điện.

Không nên suy luận rằng SSD luôn bền hơn HDD trong mọi tình huống ghi hoặc rằng một lệnh ghi hoàn tất luôn có nghĩa dữ liệu đã nằm trong NAND ổn định. Cần dựa vào đặc tính thiết bị, firmware và hỗ trợ lệnh flush/FUA.

### 6.3. Cache có bảo vệ nguồn

Một controller hoặc thiết bị có thể dùng pin hoặc tụ điện để bảo vệ cache ghi khi mất điện. Nếu phần cứng và firmware thực hiện đúng cam kết, dữ liệu đã được xác nhận vào cache có bảo vệ có thể được hoàn tất sau khi nguồn trở lại. Đây là đặc tính của hệ thống lưu trữ cụ thể, không phải điều Java có thể tự suy ra.

## 7. flush() chỉ xử lý các bộ đệm của luồng

**flush()** yêu cầu luồng ghi đẩy dữ liệu đang giữ trong bộ đệm của nó xuống lớp bên dưới. Với chuỗi Writer/OutputStream bọc nhau, yêu cầu flush được truyền xuống theo hợp đồng của từng lớp.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void flushText(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write(text);
        writer.flush();
        // Dữ liệu đã rời bộ đệm Writer, nhưng chưa có cam kết fsync.
    }
}
~~~

Flush hữu ích khi ứng dụng cần đẩy dữ liệu khỏi bộ đệm Java trước khi tiếp tục, ví dụ ghi log cho một reader đang chạy hoặc chuẩn bị gọi thao tác đồng bộ ở lớp dưới.

Flush không yêu cầu kernel ghi page cache xuống thiết bị. Không nên gọi flush sau từng ký tự hoặc từng byte nếu không có yêu cầu độ trễ cụ thể, vì điều đó làm mất lợi ích gom nhóm của bộ đệm.

Một số lớp có quy tắc riêng. Ví dụ PrintWriter có thể ghi nhận lỗi I/O nội bộ thay vì ném IOException cho mọi thao tác; nếu dùng nó, cần kiểm tra checkError() trước khi xác nhận ghi thành công.

## 8. close() giải phóng tài nguyên nhưng không thay thế force()

**close()** kết thúc việc sử dụng luồng hoặc channel và giải phóng handle liên quan. Với các lớp ghi có bộ đệm, close thường hoàn tất việc xả bộ đệm theo hợp đồng của lớp. Dùng try-with-resources để đóng tài nguyên ngay cả khi có lỗi.

~~~java
try (var output = Files.newOutputStream(file)) {
    output.write(bytes);
}
// output đã đóng ở đây.
~~~

Đóng tệp là cần thiết để tránh rò rỉ handle, giải phóng tài nguyên và cho phép thao tác xóa/đổi tên trên các hệ thống có giới hạn chia sẻ handle. Nhưng đóng không tự đồng nghĩa với việc dữ liệu đã được đồng bộ xuống thiết bị.

Trên các hệ điều hành phổ biến, đóng file descriptor hoặc handle thường không thay thế yêu cầu đồng bộ tệp. Ứng dụng cần độ bền phải gọi API đồng bộ trước khi đóng tài nguyên tương ứng.

## 9. FileChannel.force() và FileDescriptor.sync()

Java cung cấp hai cơ chế thường dùng để yêu cầu đồng bộ dữ liệu tệp.

### 9.1. FileChannel.force

**FileChannel.force(boolean metaData)** yêu cầu đồng bộ các cập nhật của tệp được đại diện bởi channel với thiết bị lưu trữ.

- **force(false):** yêu cầu đồng bộ nội dung tệp; metadata không bắt buộc phải đồng bộ cùng, trừ khi cần để bảo đảm nội dung.
- **force(true):** yêu cầu đồng bộ cả nội dung và metadata của tệp.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path file, String text) throws IOException {
    Path absolute = file.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            absolute,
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

Vòng lặp ghi là cần thiết vì một lần FileChannel.write không nhất thiết tiêu thụ hết ByteBuffer. Force được gọi sau khi dữ liệu đã được chuyển vào channel và trước khi channel đóng.

Ví dụ này cắt tệp đích trước khi ghi. Nó minh họa điểm gọi force, không phải quy trình cập nhật an toàn cho bản ghi quan trọng. Khi cần giữ phiên bản cũ, hãy ghi vào tệp tạm rồi xác minh và công bố theo chính sách đã thiết kế.

Theo hợp đồng Java, bảo đảm mạnh nhất của force áp dụng khi tệp nằm trên thiết bị lưu trữ cục bộ. Với tệp trên thiết bị từ xa, Java không đưa ra cùng mức bảo đảm. Cũng cần nhớ rằng force không thể vượt qua mọi lỗi hoặc hành vi sai của firmware, controller hay phần cứng.

### 9.2. FileDescriptor.sync

Với FileOutputStream, có thể gọi sync trên FileDescriptor:

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeAndSync(Path file, String text) throws IOException {
    Path absolute = file.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    try (FileOutputStream output = new FileOutputStream(absolute.toFile())) {
        output.write(text.getBytes(StandardCharsets.UTF_8));
        output.flush();
        output.getFD().sync();
    }
}
~~~

Flush đẩy dữ liệu khỏi bộ đệm Java nếu có. Sync yêu cầu đồng bộ dữ liệu và thuộc tính đã sửa của file descriptor với thiết bị lưu trữ theo khả năng của nền tảng. Nó có thể ném SyncFailedException nếu không thể đồng bộ.

Ví dụ cũng mở tệp theo chế độ cắt nội dung cũ. Không dùng trực tiếp cho cập nhật cần giữ phiên bản cũ.

### 9.3. Force không phải giao dịch

Force tăng mức bảo đảm đồng bộ của nội dung tệp. Nó không tự cung cấp:

- Rollback khi ghi thất bại.
- Tính nguyên tử cho nhiều trường hoặc nhiều tệp.
- Đồng bộ metadata thư mục sau create, rename hoặc delete trên mọi nền tảng.
- Bảo vệ khỏi hỏng thiết bị hoặc xóa nhầm.
- Bảo đảm giống nhau trên filesystem mạng và thiết bị từ xa.

Nếu force thất bại, không được xác nhận yêu cầu độ bền đã đạt. Nhưng cũng không nên giả định chắc chắn không byte nào được ghi: một phần hoặc toàn bộ dữ liệu có thể đã tới thiết bị. Hãy coi kết quả là chưa xác định, xác minh bản ghi bằng version/checksum và chạy quy trình phục hồi.

## 10. Metadata thư mục và thao tác rename

Một tệp gồm nội dung và mục tên trong thư mục. Khi tạo tệp mới, đổi tên hoặc xóa, filesystem phải cập nhật metadata thư mục và các cấu trúc liên quan.

Gọi force trên channel của tệp yêu cầu đồng bộ cập nhật nội dung và metadata của chính tệp theo hợp đồng API. Điều đó không tự bảo đảm rằng thay đổi mục thư mục sau rename hoặc create đã được đồng bộ theo cách di động.

Trên một số hệ thống POSIX, ứng dụng native có thể mở thư mục và gọi fsync trên directory descriptor để tăng độ bền của thay đổi tên. Java NIO không cung cấp một cách đồng bộ directory hoạt động thống nhất trên mọi provider và hệ điều hành. Mở FileChannel trên thư mục có thể không được hỗ trợ.

Với yêu cầu chịu mất điện nghiêm ngặt, cần:

1. Xác định hệ điều hành và filesystem được hỗ trợ.
2. Kiểm tra khả năng đồng bộ metadata thư mục trên nền tảng đó.
3. Dùng giải pháp native hoặc thành phần chuyên biệt nếu cần.
4. Kiểm thử crash trên đúng volume và thiết bị triển khai.
5. Ghi rõ giới hạn bảo đảm nếu ứng dụng chạy trên filesystem không được kiểm chứng.

Không nên tuyên bố rằng force(true) trên tệp tạm cộng với rename nguyên tử luôn bảo đảm tên mới tồn tại sau mọi kiểu mất điện.

## 11. Từ ghi an toàn đến commit bền vững

Một quy trình cập nhật snapshot thường cần tách giai đoạn chuẩn bị khỏi giai đoạn công bố:

~~~text
Tệp chính A
    |
    | tạo tệp tạm cùng thư mục
    v
Ghi nội dung B vào tệp tạm
    |
    | flush/close các lớp Java
    v
FileChannel.force(true)
    |
    | đóng channel, đọc lại và xác minh B
    v
Bản tạm hợp lệ
    |
    | ATOMIC_MOVE nếu provider hỗ trợ
    v
Tệp chính trỏ tới B
    |
    | đồng bộ metadata thư mục nếu nền tảng yêu cầu
    v
Commit theo mức độ bền đã xác định
~~~

Các điểm cần nhớ:

- Tệp tạm phải nằm cùng filesystem với tệp đích nếu muốn move nguyên tử.
- Ghi đủ byte và xử lý ghi từng phần.
- Flush/close các lớp Java trước khi force ở cấp tệp.
- Xác minh header, version, độ dài và checksum trước khi công bố.
- Xử lý giới hạn của ATOMIC_MOVE khi đích đã tồn tại; hành vi thay thế phụ thuộc provider.
- Giữ bản cũ hoặc generation cũ cho đến khi bản mới được xác nhận.
- Đồng bộ thư mục nếu yêu cầu độ bền của rename và nền tảng có cơ chế phù hợp.

Atomicity và durability là hai thuộc tính khác nhau. Atomic move giúp tránh để reader quan sát một thao tác rename dở dang khi được hỗ trợ. Force yêu cầu đồng bộ cập nhật tệp. Cả hai đều cần thiết trong một số thiết kế, nhưng không cái nào thay thế cái kia.

## 12. Ghi nối thêm và thứ tự dữ liệu

Với log append-only, ứng dụng thường mở tệp bằng APPEND. Dữ liệu cũ được giữ lại, nhưng một bản ghi cuối có thể bị cắt nếu sự cố xảy ra giữa lúc ghi.

Để phát hiện bản ghi cuối không hoàn chỉnh, định dạng log nên có framing rõ ràng:

~~~text
+----------+----------+-------------+----------+
| Magic    | Length   | Payload     | Checksum |
+----------+----------+-------------+----------+
| 4 bytes  | 4 bytes  | N bytes     | 4 bytes  |
+----------+----------+-------------+----------+
~~~

Khi khởi động, reader đọc tuần tự từng frame, kiểm tra độ dài và checksum. Nếu frame cuối không đầy đủ, ứng dụng có thể cách ly phần đuôi hoặc cắt về offset của frame hợp lệ cuối cùng theo chính sách đã xác định.

Nếu nhiều tiến trình cùng append, không mặc định một lời gọi write tương ứng một record nguyên vẹn. Cần khóa, một writer duy nhất hoặc giao thức append có kiểm soát. Việc gọi force sau mỗi record có thể tăng độ bền nhưng làm giảm throughput; có thể gom nhiều record thành một batch và xác định rõ cửa sổ mất dữ liệu chấp nhận được.

## 13. MappedByteBuffer và force

Java có thể ánh xạ một vùng tệp vào bộ nhớ bằng FileChannel.map. Khi ứng dụng sửa vùng ánh xạ, thay đổi có thể được phản ánh vào tệp thông qua cơ chế mapping của hệ điều hành.

**MappedByteBuffer.force()** yêu cầu ghi các thay đổi của vùng đã ánh xạ trở lại thiết bị lưu trữ theo hợp đồng API. Nó không biến vùng nhớ ánh xạ thành giao dịch và không tự đồng bộ metadata thư mục.

Cần lưu ý:

- Thay đổi trong vùng ánh xạ có thể được tiến trình khác nhìn thấy trước khi đạt độ bền.
- Một crash giữa lúc cập nhật nhiều trường có thể để lại cấu trúc bản ghi không nhất quán.
- Cần dùng version, checksum, marker commit hoặc vùng dữ liệu kép để phát hiện bản ghi cập nhật dở.
- Vòng đời mapping và channel phải được quản lý theo API và phiên bản Java đang dùng.
- Không giả định force của mapping và force của channel thay thế mọi yêu cầu đồng bộ khác.

Mapped I/O phù hợp với một số workload truy cập ngẫu nhiên lớn, nhưng làm tăng độ phức tạp của phục hồi và quản lý vùng byte. Chỉ chọn khi benchmark và thiết kế định dạng chứng minh lợi ích.

## 14. Đường đi đọc dữ liệu

Đường đi đọc thường đi theo chiều ngược lại:

~~~text
Thiết bị lưu trữ
      |
      v
Driver / block I/O
      |
      v
Filesystem và cache trang
      |
      v
Lời gọi hệ điều hành
      |
      v
FileChannel / InputStream
      |
      v
Bộ đệm byte
      |
      v
Giải mã charset (nếu là văn bản)
      |
      v
Bộ đệm ký tự / ứng dụng
~~~

Nếu dữ liệu có trong page cache, kernel có thể phục vụ mà không cần đọc lại thiết bị. Nếu cache miss, hệ điều hành gửi yêu cầu đọc tới thiết bị.

Đọc được dữ liệu không chứng minh dữ liệu đã được ghi bền vững. Một reader có thể nhìn thấy nội dung mới trong cache dù thiết bị chưa hoàn tất writeback. Tương tự, checksum hợp lệ khi đọc giúp xác minh nội dung nhưng không chứng minh nguồn gốc hoặc tính nhất quán của toàn bộ giao dịch.

Nếu ứng dụng cần một snapshot nhất quán trong khi writer cập nhật, hãy dùng khóa, generation bất biến hoặc giao thức snapshot. Đừng dựa vào việc đọc nhanh hoặc việc mở tệp thành công để suy ra không có writer đang thay đổi dữ liệu.

## 15. Thiết bị từ xa và filesystem mạng

Đường đi trên filesystem mạng có thêm nhiều lớp:

~~~text
Java
  |
  v
Client OS cache và filesystem client
  |
  v
Giao thức mạng (ví dụ NFS hoặc SMB)
  |
  v
Network và server
  |
  v
Filesystem server
  |
  v
Server cache / storage controller
  |
  v
Thiết bị lưu trữ phía server
~~~

Một thao tác hoàn tất ở client có thể có ý nghĩa khác với thao tác hoàn tất trên thiết bị phía server. Cache client, cache server, giao thức xác nhận ghi, lease, mất kết nối và cơ chế khóa đều ảnh hưởng đến kết quả.

Không nên áp dụng kết luận từ ext4 hoặc NTFS cục bộ cho NFS, SMB hay object-backed filesystem. Cần kiểm thử:

- Ngữ nghĩa force/sync của client và server.
- Đổi tên nguyên tử trong cùng share.
- Khóa giữa các client.
- Kết quả khi mất mạng sau khi server đã commit nhưng trước khi client nhận phản hồi.
- Hành vi retry và nhận diện giao dịch đã commit.
- Khả năng đọc lại và phục hồi sau khi share kết nối trở lại.

Nếu không thể xác định trạng thái sau lỗi mạng, dùng generation hoặc mã giao dịch để kiểm tra server đã công bố phiên bản nào trước khi retry.

## 16. Độ bền, thứ tự ghi và tính toàn vẹn

Đối với một bản ghi có header, payload và checksum, ứng dụng cần xác định thứ tự ghi và điểm commit. Nếu ghi header trước rồi payload sau, crash giữa hai bước có thể để lại header tuyên bố một độ dài mà payload chưa có đủ.

Một định dạng có thể dùng trạng thái commit:

~~~text
+----------+---------+----------+----------+----------+
| Magic    | Version | Length   | Payload  | Checksum |
+----------+---------+----------+----------+----------+
| ...      | ...     | ...      | ...      | ...      |
+----------+---------+----------+----------+----------+
~~~

Khi ghi tệp tạm, ứng dụng có thể tạo toàn bộ frame, force tệp, đọc lại xác minh checksum rồi mới công bố. Với log append-only, mỗi frame phải tự nhận diện được ranh giới và trạng thái hoàn chỉnh.

Một checksum chỉ phát hiện lỗi nội dung theo xác suất và thuật toán đã chọn. Nó không đảm bảo dữ liệu chưa bị thay đổi có chủ đích. Nếu cần xác thực nguồn gốc, dùng MAC hoặc chữ ký số.

Thứ tự thao tác quan trọng: không công bố metadata commit trước khi dữ liệu mà nó tham chiếu đã được ghi và xác minh theo yêu cầu. Nếu commit manifest được force trước dữ liệu, crash có thể để manifest trỏ đến một payload chưa bền vững.

## 17. Khi force thất bại hoặc kết quả chưa xác định

Nếu FileChannel.force hoặc FileDescriptor.sync ném lỗi, ứng dụng không nên trả về thành công. Tuy nhiên, cũng không nên khẳng định chắc chắn dữ liệu chưa được ghi: thiết bị có thể đã nhận một phần hoặc toàn bộ dữ liệu trước khi lỗi được báo.

Một quy trình xử lý hợp lý:

1. Đánh dấu giao dịch ở trạng thái UNKNOWN hoặc NEEDS_RECOVERY.
2. Không tiếp tục ghi đè cùng bản ghi bằng một retry mù quáng.
3. Đóng tài nguyên còn mở nếu có thể.
4. Đọc lại tệp hoặc generation bằng quy trình xác thực độc lập.
5. So sánh version, transaction ID và checksum với trạng thái dự kiến.
6. Chọn tiếp tục, rollback hoặc phục hồi từ backup theo kết quả xác minh.
7. Ghi log lỗi đồng bộ và kết quả phục hồi.

Nếu lỗi xảy ra trên filesystem mạng, thao tác có thể đã hoàn tất phía server dù client không nhận được phản hồi. Mã giao dịch và generation giúp xác định trạng thái trước khi gửi lại yêu cầu.

## 18. Hiệu năng và chi phí của đồng bộ

Đồng bộ tệp thường đắt hơn ghi vào cache vì có thể buộc các lớp dưới hoàn tất nhiều công việc. Gọi force sau từng byte hoặc từng trường làm tăng chi phí I/O và giảm khả năng gom nhóm.

Một số cách cân bằng:

- Gom các thay đổi thuộc cùng một giao dịch rồi force một lần tại điểm commit.
- Dùng batch log và xác định rõ cửa sổ mất dữ liệu tối đa chấp nhận được.
- Tránh flush quá thường xuyên nếu không cần độ trễ thấp.
- Dùng buffer có kích thước phù hợp với workload.
- Đo thời gian write, flush, force, move và tổng thời gian commit riêng biệt.
- Đo cả throughput và độ trễ p95/p99.
- Kiểm thử trên thiết bị, filesystem và cấu hình mount thực tế.

Không nên bỏ force chỉ để tăng hiệu năng nếu yêu cầu nghiệp vụ cần độ bền. Nếu chi phí đồng bộ không đáp ứng được tải, hãy xem lại cách gom giao dịch, thiết kế log hoặc chọn hệ quản trị lưu trữ phù hợp hơn.

## 19. Quan sát và chẩn đoán đường đi dữ liệu

Khi điều tra vấn đề lưu trữ, nên đo và ghi nhận các mốc riêng:

| Mốc quan sát | Điều cần ghi nhận |
|---|---|
| Bắt đầu giao dịch | Transaction ID, record ID, generation |
| Hoàn tất write | Số byte, offset và thời gian |
| Hoàn tất flush | Thời gian xả bộ đệm Java |
| Hoàn tất close | Trạng thái đóng và lỗi suppressed nếu có |
| Hoàn tất force/sync | Thời gian, kết quả và ngoại lệ |
| Hoàn tất move/commit | Tên generation hoặc đích đã công bố |
| Xác minh sau ghi | Version, kích thước và checksum |
| Phục hồi | Generation được chọn, bản bị cách ly và nguyên nhân |

Không ghi nội dung bí mật hoặc token vào log. Dùng ID giao dịch để nối các sự kiện của cùng một lần cập nhật.

Các công cụ hệ điều hành có thể giúp quan sát I/O, page cache, queue và thiết bị, nhưng cách đo phụ thuộc nền tảng. Ví dụ, Linux có thể dùng công cụ theo dõi I/O và thống kê block device; Windows có Performance Monitor và ETW; macOS có công cụ quan sát hoạt động hệ thống. Kết quả quan sát hiệu năng không tự chứng minh độ bền sau mất điện.

## 20. Ma trận kiểm thử từ Java tới thiết bị

Cần kiểm thử ở nhiều lớp vì một unit test Java không thể mô phỏng đầy đủ cache controller hoặc hành vi mất điện của thiết bị.

| Lớp | Kịch bản | Kết quả cần xác nhận |
|---|---|---|
| Bộ đệm ký tự | Ghi bằng BufferedWriter rồi flush | Reader thấy nội dung đã xả khỏi bộ đệm Java |
| Bộ mã hóa | Ghi UTF-8 có ký tự nhiều byte, đóng writer | Byte stream hợp lệ và đọc lại đúng |
| Bộ đệm byte | Ghi qua BufferedOutputStream | Flush và close xử lý đúng; lỗi được truyền lên |
| Channel | Ghi ByteBuffer có thể bị ghi từng phần | Vòng lặp ghi đủ byte và offset đúng |
| Page cache | Ghi rồi đọc từ tiến trình khác trước force | Phân biệt visibility với durability |
| Force | Ghi và gọi force(true) trên volume cục bộ | Lệnh hoàn tất hoặc lỗi được xử lý |
| Metadata | Tạo/rename tệp rồi mô phỏng crash | Xác nhận giới hạn đồng bộ directory trên nền tảng |
| Filesystem | Dừng tiến trình giữa các bước ghi | Bản ghi được xác thực hoặc phục hồi |
| Controller/device | Kiểm thử trên thiết bị thử nghiệm có kiểm soát | Xác nhận hành vi flush/cache theo tài liệu thiết bị |
| Network share | Mất kết nối quanh thời điểm commit | Nhận diện trạng thái UNKNOWN và tránh retry mù |
| Backup | Khôi phục sang volume khác | Bản sao đọc được, checksum đúng |
| Hiệu năng | So sánh write/flush/force theo batch | Chọn ranh giới commit đáp ứng tải và yêu cầu độ bền |

Không thực hiện thử nghiệm mất điện, reset controller hoặc lỗi phần cứng trên thiết bị chứa dữ liệu thật. Dùng volume và dữ liệu thử nghiệm có thể khôi phục.

## 21. Quy trình thiết kế thực tế

Khi triển khai kho dữ liệu dạng tệp, có thể thực hiện theo trình tự:

1. **Xác định mức độ bền:** ứng dụng cần chịu lỗi tiến trình, lỗi hệ điều hành hay cả mất điện.
2. **Chọn định dạng bản ghi:** có magic, version, độ dài, checksum và quy tắc kết thúc rõ ràng.
3. **Chọn API ghi:** Writer cho văn bản, OutputStream cho byte tuần tự hoặc FileChannel cho offset và force.
4. **Quản lý bộ đệm:** biết lớp nào đang giữ dữ liệu và chọn ranh giới flush hợp lý.
5. **Đồng bộ tệp:** gọi force(true) hoặc sync khi yêu cầu cần; xử lý lỗi và trạng thái chưa xác định.
6. **Công bố an toàn:** dùng tệp tạm, xác minh và move theo ngữ nghĩa đã kiểm thử.
7. **Đồng bộ metadata:** đánh giá yêu cầu bền vững của create/rename/delete trên nền tảng đích.
8. **Phối hợp writer:** dùng khóa, generation hoặc một tiến trình ghi tập trung.
9. **Phục hồi:** kiểm tra checksum, commit marker, backup và tệp staging còn sót.
10. **Kiểm thử thiết bị:** xác nhận hành vi trên filesystem và phần cứng được hỗ trợ.

Nếu ứng dụng cần bảo đảm giao dịch mạnh, nhiều writer, cập nhật nhiều bản ghi hoặc truy vấn phức tạp, một database hoặc transactional storage engine có thể phù hợp hơn việc tự xây toàn bộ giao thức trên tệp.

## 22. Những nguyên tắc cần giữ trong mã nguồn

- Phân biệt bộ đệm Java, cache của hệ điều hành và cache của thiết bị.
- Không xem write, flush hoặc close là bằng chứng dữ liệu đã bền vững.
- Dùng flush để xả bộ đệm luồng; dùng force hoặc sync để yêu cầu đồng bộ tệp.
- Hoàn tất mã hóa ký tự và ghi đủ byte trước khi force.
- Hiểu khác biệt giữa visibility, atomicity, integrity và durability.
- Không coi filesystem journal là giao dịch của ứng dụng.
- Nhớ rằng force trên tệp không tự bảo đảm metadata thư mục sau rename trên mọi nền tảng.
- Kiểm thử ATOMIC_MOVE và hành vi đích đã tồn tại trên provider thực tế.
- Không giả định force trên filesystem từ xa có cùng mức bảo đảm như thiết bị cục bộ.
- Dùng version, checksum và transaction ID để phát hiện trạng thái ghi dở hoặc kết quả chưa xác định.
- Giữ bản cũ hoặc backup cho đến khi bản mới được xác minh và commit.
- Đo riêng chi phí write, flush, force và commit để tối ưu đúng ranh giới.

Đường đi dữ liệu từ Java tới thiết bị gồm nhiều lớp có bộ đệm và cơ chế hoàn tất riêng. Thiết kế lưu trữ đáng tin cậy cần xác định chính xác ứng dụng đang dựa vào mốc nào, yêu cầu đồng bộ ở đúng lớp và kiểm thử trên môi trường triển khai. Khi hiểu rõ đường đi này, ứng dụng có thể đưa ra cam kết lưu dữ liệu thực tế, phát hiện trạng thái chưa chắc chắn và phục hồi có kiểm soát sau sự cố.

