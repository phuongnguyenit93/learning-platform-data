# Thiết kế bộ đệm và kích thước khối đọc ghi

Đọc hoặc ghi tệp theo từng byte hay từng ký tự thường tạo ra nhiều lời gọi nhỏ. Với tệp lớn, cách làm này có thể tốn thời gian cho việc gọi phương thức, chuyển dữ liệu giữa các tầng và xử lý I/O. Java cung cấp các lớp có bộ đệm như `BufferedInputStream`, `BufferedOutputStream`, `BufferedReader` và `BufferedWriter` để gom nhiều thao tác nhỏ thành những khối lớn hơn.

Thiết kế bộ đệm không chỉ là chọn một con số thật lớn. Kích thước phù hợp phụ thuộc vào loại dữ liệu, cách truy cập tuần tự hay ngẫu nhiên, kích thước bản ghi, số luồng đồng thời, bộ nhớ sẵn có và đặc tính hệ thống tệp. Bộ đệm quá nhỏ có thể làm tăng số lần I/O; bộ đệm quá lớn có thể chiếm RAM, làm tăng độ trễ trước khi flush và giảm số luồng có thể chạy đồng thời.

Trong Java, cần phân biệt bộ đệm byte, bộ đệm ký tự, khối dữ liệu ứng dụng và bộ đệm của hệ điều hành. Các lớp `Buffered*` giúp tối ưu đường đi trong ứng dụng; chúng không tự bảo đảm dữ liệu đã bền vững trên thiết bị. Với dịch vụ lưu trữ tệp, hãy thiết kế kích thước khối cùng định dạng dữ liệu, charset, ranh giới bản ghi, cách đồng bộ và quy trình phục hồi.

## 1. Vì sao cần bộ đệm?

Giả sử ứng dụng sao chép một tệp 100 MB. Nếu đọc từng byte, chương trình phải lặp qua hàng chục triệu lần gọi `read()`. Mỗi lần gọi có chi phí xử lý, dù hệ điều hành có thể đã giữ dữ liệu trong page cache. Nếu đọc thành các khối 64 KiB, chương trình xử lý cùng lượng dữ liệu qua ít lần gọi hơn.

Bộ đệm giúp:

- Gom nhiều lần đọc nhỏ từ ứng dụng thành một lần đọc lớn hơn ở lớp bên dưới.
- Giữ dữ liệu đã đọc sẵn trong RAM để các lần đọc tiếp theo không cần gọi I/O ngay.
- Gom nhiều lần ghi nhỏ trước khi chuyển dữ liệu xuống lớp bên dưới.
- Giảm chi phí gọi phương thức và chuyển dữ liệu khi thao tác tuần tự.
- Cho phép ứng dụng xử lý dữ liệu theo từng khối mà không phải nạp toàn bộ tệp vào RAM.

Ví dụ, `BufferedInputStream` có một vùng byte nội bộ. Khi ứng dụng gọi `read()` một byte, lớp này có thể nạp trước một khối từ luồng bên dưới rồi trả từng byte từ vùng nhớ đó. `BufferedOutputStream` giữ các byte ghi trong vùng đệm và chuyển chúng xuống luồng bên dưới khi bộ đệm đầy, khi gọi `flush()` hoặc khi đóng luồng.

Điều đó có nghĩa bộ đệm làm giảm số lần truy cập lớp I/O bên dưới, nhưng không nhất thiết làm giảm cùng tỷ lệ số lần thiết bị vật lý được truy cập. Hệ điều hành còn có page cache và cơ chế gom I/O riêng.

## 2. Phân biệt các loại bộ đệm

Trong một ứng dụng đọc ghi tệp, có thể gặp nhiều vùng nhớ với vai trò khác nhau:

| Loại bộ đệm | Ví dụ | Đơn vị chứa | Vai trò |
|---|---|---|---|
| Bộ đệm byte trong ứng dụng | `BufferedInputStream`, `BufferedOutputStream` | Byte | Gom các thao tác đọc/ghi byte |
| Bộ đệm ký tự | `BufferedReader`, `BufferedWriter` | Ký tự Java (`char`) | Gom thao tác đọc/ghi văn bản |
| Bộ đệm bộ mã hóa | `InputStreamReader`, `OutputStreamWriter` | Ký tự và byte theo charset | Chuyển đổi giữa byte và ký tự |
| Bộ đệm dữ liệu do ứng dụng quản lý | `byte[]`, `char[]` | Byte hoặc ký tự | Giữ khối đang được xử lý, phân tích hoặc biến đổi |
| Bộ đệm NIO | `ByteBuffer`, `CharBuffer` | Byte hoặc ký tự | Phục vụ thao tác qua channel và bộ mã hóa |
| Page cache của hệ điều hành | Kernel page cache | Trang bộ nhớ | Cache dữ liệu tệp giữa ứng dụng và thiết bị |

Không nên coi các bộ đệm này là cùng một thứ. `ByteBuffer` chỉ là vùng nhớ có trạng thái vị trí và giới hạn; nó không tự động là bộ đệm đĩa. `BufferedReader` chứa ký tự sau khi giải mã; kích thước của nó được tính theo `char`, không phải byte. Page cache do hệ điều hành quản lý và ứng dụng Java không trực tiếp đặt kích thước của nó bằng constructor `BufferedInputStream`.

Một đường đọc văn bản có thể có nhiều lớp:

```text
Tệp
 |
 v
InputStream (byte)
 |
 v
InputStreamReader (giải mã charset)
 |
 v
BufferedReader (bộ đệm char)
 |
 v
Logic xử lý văn bản
```

Với đường ghi, luồng dữ liệu đi theo chiều ngược lại: `BufferedWriter` gom ký tự, `OutputStreamWriter` mã hóa thành byte, rồi `OutputStream` ghi byte xuống tệp.

## 3. Bộ đệm byte với `BufferedInputStream`

`BufferedInputStream` bọc một `InputStream` và giữ trước một khối byte trong bộ nhớ. Khi ứng dụng đọc từ lớp này, nhiều lần đọc nhỏ có thể được phục vụ từ vùng đệm nội bộ.

```java
import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void readInBlocks(Path path) throws IOException {
    byte[] buffer = new byte[16 * 1024];

    try (InputStream in = new BufferedInputStream(
            Files.newInputStream(path), 16 * 1024)) {
        int bytesRead;
        while ((bytesRead = in.read(buffer)) != -1) {
            processBlock(buffer, bytesRead);
        }
    }
}
```

Trong ví dụ, có hai kích thước 16 KiB: vùng byte ứng dụng và bộ đệm nội bộ của `BufferedInputStream`. Đây là hai vùng nhớ riêng. Nếu ứng dụng luôn gọi `read(buffer)` với một khối lớn, bộ đệm nội bộ có thể không đem lại nhiều lợi ích như khi ứng dụng đọc từng byte hoặc các đoạn rất nhỏ. Hãy đo trên tải thực tế trước khi xếp nhiều lớp buffer cùng kích thước.

`read(byte[])` có thể trả về ít byte hơn số byte yêu cầu. Giá trị trả về cho biết số byte thực tế đã đọc; `-1` biểu thị cuối luồng. Luôn truyền đúng số byte này cho hàm xử lý. Không được xử lý toàn bộ mảng nếu phần cuối vẫn chứa dữ liệu cũ từ lượt đọc trước.

```java
int count;
while ((count = in.read(buffer)) != -1) {
    // Chỉ các phần tử buffer[0] đến buffer[count - 1] hợp lệ.
    processBlock(buffer, count);
}
```

Không dùng `available()` để xác định kích thước tệp hoặc để quyết định đã đọc hết dữ liệu. `available()` chỉ ước lượng số byte có thể đọc mà không bị chặn; nó không phải tổng số byte còn lại và cũng không phải tín hiệu cuối tệp.

## 4. Bộ đệm ghi byte với `BufferedOutputStream`

`BufferedOutputStream` gom nhiều lần `write()` nhỏ vào vùng đệm nội bộ trước khi ghi xuống luồng bên dưới. Nó phù hợp với log, dữ liệu nhị phân, tệp xuất và các luồng tuần tự.

```java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeInBlocks(Path path, byte[] source)
        throws IOException {
    try (OutputStream out = new BufferedOutputStream(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING),
            32 * 1024)) {
        int offset = 0;
        int blockSize = 8 * 1024;

        while (offset < source.length) {
            int count = Math.min(blockSize, source.length - offset);
            out.write(source, offset, count);
            offset += count;
        }
    }
}
```

Ở đây, ứng dụng gửi từng khối 8 KiB vào `BufferedOutputStream` có vùng đệm 32 KiB. Lớp đệm có thể gom nhiều khối trước khi chuyển xuống luồng bên dưới. Khi đóng luồng trong try-with-resources, dữ liệu còn trong buffer được flush và tài nguyên được giải phóng.

`flush()` yêu cầu đẩy dữ liệu còn trong bộ đệm ứng dụng xuống luồng bên dưới. Nó không đồng nghĩa dữ liệu đã được đồng bộ xuống thiết bị lưu trữ. Nếu ứng dụng cần xác nhận độ bền, hãy dùng cơ chế như `FileChannel.force()` hoặc `FileDescriptor.sync()` tại ranh giới commit phù hợp.

Không nên gọi `flush()` sau từng byte hoặc từng lần ghi nhỏ nếu không có yêu cầu độ trễ cụ thể. Làm như vậy có thể triệt tiêu lợi ích của bộ đệm. Thường chỉ flush khi cần gửi dữ liệu ngay cho bên đọc, kết thúc một nhóm bản ghi, ghi dấu commit hoặc chuẩn bị đóng luồng.

## 5. Bộ đệm ký tự với `BufferedReader` và `BufferedWriter`

Văn bản có hai đơn vị cần phân biệt: byte được lưu trong tệp và ký tự mà ứng dụng xử lý. Charset xác định cách chuyển đổi giữa hai dạng. `BufferedReader` giữ ký tự đã giải mã; `BufferedWriter` gom ký tự trước khi mã hóa và ghi.

Ví dụ đọc văn bản theo khối ký tự:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readText(Path path) throws IOException {
    char[] buffer = new char[4096];

    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                    Files.newInputStream(path),
                    StandardCharsets.UTF_8),
            8192)) {
        int count;
        while ((count = reader.read(buffer, 0, buffer.length)) != -1) {
            processCharacters(buffer, count);
        }
    }
}
```

`InputStreamReader` dùng UTF-8 để giải mã byte thành ký tự. `BufferedReader` giữ tối đa một vùng ký tự theo kích thước được truyền vào constructor. Mảng `char[]` là vùng nhớ do ứng dụng quản lý để nhận khối ký tự. Cả hai đều tính kích thước theo số phần tử `char`, không phải số byte trên đĩa.

Ví dụ ghi văn bản theo khối ký tự:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeText(Path path, String text) throws IOException {
    try (BufferedWriter writer = new BufferedWriter(
            new OutputStreamWriter(
                    Files.newOutputStream(
                            path,
                            StandardOpenOption.CREATE,
                            StandardOpenOption.WRITE,
                            StandardOpenOption.TRUNCATE_EXISTING),
                    StandardCharsets.UTF_8),
            8192)) {
        writer.write(text);
    }
}
```

`BufferedWriter` gom ký tự; `OutputStreamWriter` mã hóa chúng thành byte UTF-8. Số byte tạo ra có thể khác số ký tự, vì UTF-8 dùng từ một đến bốn byte cho một code point. Không lấy kích thước `char[]` làm số byte cần cấp phát hoặc ghi vào tệp.

### Không cắt byte UTF-8 tùy tiện

Một ký tự UTF-8 có thể chiếm nhiều byte. Nếu đọc một khối byte rồi tạo `String` độc lập cho từng khối bằng `new String(bytes, UTF_8)`, ranh giới khối có thể rơi giữa một chuỗi byte của ký tự. Khi đó, ký tự có thể bị thay bằng ký tự lỗi hoặc bị hỏng.

Với văn bản, dùng `Reader`/`Writer` hoặc một `CharsetDecoder`/`CharsetEncoder` được giữ xuyên suốt các khối. Decoder có thể giữ các byte chưa đủ để tạo thành ký tự và tiếp tục khi nhận khối kế tiếp. Nếu xử lý byte thô, phải tự giữ phần byte dư giữa các lần giải mã.

## 6. Chọn kích thước khối ban đầu

Không có một kích thước tối ưu cho mọi ứng dụng. Có thể bắt đầu đo với các mức như 4 KiB, 8 KiB, 16 KiB, 32 KiB, 64 KiB hoặc 128 KiB tùy kiểu tải. Đây là các điểm thử nghiệm, không phải yêu cầu của Java hay kích thước sector bắt buộc.

Một số định hướng ban đầu:

| Kiểu công việc | Kích thước khối nên thử | Lý do |
|---|---:|---|
| Đọc/ghi văn bản theo dòng | `BufferedReader`/`BufferedWriter` với buffer vài KiB | Hạn chế đọc/ghi ký tự từng phần rất nhỏ |
| Sao chép tệp tuần tự | 16–64 KiB hoặc lớn hơn nếu phép đo có lợi | Giảm số vòng lặp và lần gọi I/O |
| Xử lý bản ghi nhỏ liên tục | Gom nhiều bản ghi thành nhóm vừa phải | Giảm chi phí mỗi bản ghi và có thể đồng bộ theo lô |
| Truy cập ngẫu nhiên | Khối nhỏ theo vùng dữ liệu cần thiết | Tránh đọc trước quá nhiều dữ liệu không dùng |
| Tệp lớn, nhiều luồng đồng thời | Bắt đầu ở 8–64 KiB rồi đo RAM và độ trễ | Mỗi luồng có thể sở hữu nhiều buffer |
| Giao thức có giới hạn độ trễ | Khối vừa đủ để không trì hoãn dữ liệu quá lâu | Buffer lớn có thể chờ lâu mới đầy hoặc được flush |

Kích thước 8 KiB thường là một điểm bắt đầu dễ thử, nhưng không phải mặc định phổ quát. Một luồng ghi log có thể cần buffer nhỏ để giảm độ trễ; một tác vụ sao chép tệp lớn có thể hưởng lợi từ khối lớn hơn. Hãy đo trên loại ổ đĩa, hệ điều hành và mô hình tải sẽ triển khai.

## 7. Cân bằng thông lượng, độ trễ và RAM

Ba yếu tố chính cần cân bằng:

- **Thông lượng (*throughput*):** lượng dữ liệu xử lý trong một đơn vị thời gian. Buffer lớn hơn có thể giảm số lần gọi I/O và tăng thông lượng tuần tự đến một ngưỡng.
- **Độ trễ (*latency*):** thời gian từ khi dữ liệu sẵn sàng đến khi được chuyển tiếp hoặc xử lý. Buffer lớn có thể khiến dữ liệu chờ lâu hơn để lấp đầy buffer hoặc chờ flush.
- **Bộ nhớ:** mỗi luồng có thể có một hoặc nhiều vùng đệm. Buffer lớn nhân với số luồng có thể chiếm lượng RAM đáng kể.

Ví dụ, 200 luồng, mỗi luồng có một buffer byte 64 KiB và một buffer ký tự 8 KiB, đã dùng khoảng 14 MiB chỉ cho hai vùng đệm đó, chưa tính mảng ứng dụng, đối tượng Java, bộ mã hóa và dữ liệu khác. Nếu mỗi luồng còn có một mảng I/O 1 MiB, chi phí sẽ tăng nhanh.

Tăng buffer không bảo đảm thông lượng tăng tuyến tính. Khi buffer đã đủ lớn để giảm chi phí lời gọi I/O, nút thắt có thể chuyển sang tốc độ thiết bị, CPU, mã hóa, checksum, đồng bộ hoặc tranh chấp khóa. Tăng thêm kích thước lúc này chỉ tiêu thụ RAM.

Đối với dịch vụ nhiều luồng, hãy tính ngân sách bộ nhớ theo số luồng đồng thời:

\[
M_{buffers} \approx N_{streams} \times (B_{read} + B_{write} + B_{app})
\]

Trong đó, `B_read`, `B_write` và `B_app` là dung lượng buffer đọc, ghi và vùng đệm do ứng dụng quản lý. Đây là ước lượng sơ bộ; cần cộng thêm overhead của đối tượng và các vùng nhớ native/direct nếu có.

## 8. Tránh xếp chồng bộ đệm không cần thiết

Một đường dữ liệu có thể bị bọc nhiều lớp buffer. Ví dụ:

```java
BufferedInputStream first = new BufferedInputStream(
        Files.newInputStream(path), 8192);
BufferedInputStream second = new BufferedInputStream(first, 65536);
```

Lớp thứ hai thường không mang lại lợi ích rõ ràng vì lớp đầu đã gom thao tác đọc. Nó còn tạo thêm vùng nhớ và một lớp sao chép. Tương tự, không nên bọc `BufferedReader` quanh một `BufferedReader` khác nếu không có lý do cụ thể.

Chọn một lớp chịu trách nhiệm buffering ở mỗi tầng:

- Nếu đọc byte tuần tự, dùng `BufferedInputStream` với kích thước đã chọn hoặc một mảng `byte[]` lớn cùng luồng không đệm.
- Nếu đọc văn bản, dùng `BufferedReader` quanh một reader có charset rõ ràng.
- Nếu ghi văn bản, dùng `BufferedWriter` quanh `OutputStreamWriter` với charset rõ ràng.
- Nếu dùng `FileChannel` và `ByteBuffer`, quản lý vùng đệm NIO của chính ứng dụng; không cần thêm lớp `BufferedOutputStream` cho cùng kênh.

Một số API đã trả về lớp có đệm. `Files.newBufferedReader` trả về `BufferedReader`, `Files.newBufferedWriter` trả về `BufferedWriter`. Nếu cần kích thước bộ đệm tùy chỉnh, hãy tự xây dựng một lớp `BufferedReader`/`BufferedWriter` trên luồng phù hợp, không bọc thêm một lớp mặc định mà không kiểm tra.

## 9. Đọc và ghi theo khối với `FileChannel` và `ByteBuffer`

NIO cho phép ứng dụng kiểm soát buffer byte và vị trí đọc/ghi. Điều này hữu ích khi làm việc với định dạng nhị phân, tệp lớn hoặc cần thao tác theo offset.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void copyWithChannel(Path source, Path target)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);

    try (FileChannel input = FileChannel.open(
                source, StandardOpenOption.READ);
         FileChannel output = FileChannel.open(
                target,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

        while (input.read(buffer) != -1) {
            buffer.flip();
            while (buffer.hasRemaining()) {
                output.write(buffer);
            }
            buffer.clear();
        }
    }
}
```

Quy trình của `ByteBuffer`:

1. `read(buffer)` ghi byte vào buffer và tăng `position`.
2. `flip()` chuyển buffer sang chế độ đọc, đặt giới hạn tại số byte vừa nhận.
3. `write(buffer)` tiêu thụ byte và tăng `position` cho đến khi hết dữ liệu.
4. `clear()` đặt buffer về trạng thái sẵn sàng cho lượt đọc tiếp theo.

Một lần `FileChannel.write` có thể ghi ít byte hơn số byte còn lại, vì vậy vòng lặp `while (buffer.hasRemaining())` là cần thiết. Tương tự, `read` có thể trả về ít byte hơn dung lượng buffer. Ví dụ trên giả định thao tác với tệp thông thường và kênh blocking; với loại channel có thể trả về 0 trong khi chưa có dữ liệu, cần có chiến lược chờ hoặc retry phù hợp thay vì lặp bận vô hạn.

`ByteBuffer.allocate(64 * 1024)` cấp phát buffer trên heap. `ByteBuffer.allocateDirect` tạo buffer direct có thể hữu ích cho một số đường I/O, nhưng chi phí cấp phát/thu hồi và quản lý bộ nhớ native cao hơn. Hãy đo trước khi chọn direct buffer; nó không bỏ qua page cache và không tự làm dữ liệu bền vững.

## 10. Kích thước khối và ranh giới bản ghi

Một khối đọc không nhất thiết chứa đúng một bản ghi. Một lần đọc có thể kết thúc giữa bản ghi, giữa dòng văn bản hoặc giữa payload nhị phân. Ứng dụng phải giữ trạng thái giữa các lần đọc để ghép đủ bản ghi.

Ví dụ, nếu định dạng dùng trường độ dài ở đầu bản ghi:

```text
+----------------+----------------------+
| payload length | payload bytes        |
+----------------+----------------------+
```

Trình đọc cần giữ lại byte chưa đủ, chờ khối kế tiếp, đọc đủ độ dài payload rồi mới chuyển bản ghi cho lớp xử lý. Cần kiểm tra độ dài tối đa trước khi cấp phát để dữ liệu lỗi không khiến chương trình yêu cầu vùng nhớ quá lớn.

Với JSON Lines, một dòng có thể đi qua nhiều khối. Có thể dùng `BufferedReader.readLine()` để nhận dòng hoàn chỉnh, hoặc tự giữ phần ký tự sau dấu xuống dòng cuối cùng của mỗi khối. Với CSV, không thể luôn coi dấu xuống dòng là ranh giới bản ghi vì trường được trích dẫn có thể chứa xuống dòng; hãy dùng parser tuân theo định dạng CSV.

Với UTF-8, không được giả định ranh giới khối byte trùng ranh giới ký tự. `Reader` hoặc `CharsetDecoder` giữ trạng thái giải mã qua các khối, giúp xử lý ký tự bị chia giữa hai lần đọc.

Kích thước buffer do đó nên được chọn theo hiệu năng, còn logic phân tích phải dựa trên ranh giới bản ghi của định dạng. Không thiết kế định dạng với giả định một lần `read()` sẽ trả đúng một bản ghi.

## 11. Ghi theo lô và thời điểm flush

Với nhật ký hoặc tệp sự kiện, ứng dụng thường tạo nhiều bản ghi nhỏ. Có thể gom chúng thành một nhóm trước khi ghi:

```java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

static void appendBatch(Path path, List<byte[]> records)
        throws IOException {
    try (BufferedOutputStream out = new BufferedOutputStream(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.APPEND),
            32 * 1024)) {
        for (byte[] record : records) {
            out.write(record);
        }
        out.flush();
    }
}
```

Đoạn mã gom nhiều bản ghi vào buffer 32 KiB rồi flush ở cuối nhóm. Trong ứng dụng thực tế, mỗi bản ghi cần có ranh giới rõ ràng như độ dài, delimiter an toàn hoặc framing nhị phân. Nếu giao dịch chỉ được xác nhận sau khi dữ liệu bền vững, cần đồng bộ tệp sau flush, chẳng hạn thông qua `FileChannel.force(true)` hoặc `FileDescriptor.sync()`.

Không nên gom một nhóm quá lớn nếu yêu cầu nghiệp vụ giới hạn lượng dữ liệu có thể mất khi sự cố xảy ra. Có thể flush theo một trong các điều kiện: buffer gần đầy, đạt số bản ghi tối đa, đạt giới hạn thời gian chờ hoặc kết thúc giao dịch. Với log có yêu cầu độ trễ thấp, thời gian chờ là quan trọng vì một buffer nhỏ có thể không bao giờ đầy khi tải thấp.

Nếu nhiều luồng cùng ghi, đừng chia sẻ một `BufferedOutputStream` mà không có giao thức đồng bộ. Một writer chuyên trách nhận bản ghi từ hàng đợi thường giúp gom batch và giữ thứ tự tốt hơn. Nếu nhiều tiến trình ghi cùng tệp, cần khóa liên tiến trình hoặc cơ chế điều phối; buffer không giải quyết tranh chấp.

## 12. Đọc trước, ghi sau và tác động đến độ trễ

Đọc trước (*read-ahead*) giúp ứng dụng có dữ liệu sẵn trong bộ nhớ khi cần xử lý. Nó có lợi cho truy cập tuần tự vì các byte kế tiếp thường sẽ được dùng. Với truy cập ngẫu nhiên, đọc trước quá nhiều có thể nạp dữ liệu không cần thiết và chiếm cache.

Ghi sau (*write-behind*) cho phép ứng dụng trả về sau khi byte được giữ trong buffer, rồi mới chuyển xuống lớp bên dưới. Cách này tăng thông lượng nhưng kéo dài khoảng thời gian dữ liệu chưa được chuyển tiếp. Khi ứng dụng cần xác nhận độ bền, phải xác định ranh giới flush và đồng bộ rõ ràng.

Một hệ thống có thể chọn các chính sách khác nhau:

- Tác vụ sao chép tệp: đọc khối lớn, ghi khối lớn, ưu tiên thông lượng.
- Tệp cấu hình: ghi vào tệp tạm, xác minh, đồng bộ và công bố; ưu tiên tính toàn vẹn.
- Nhật ký giao dịch: gom một số bản ghi, ghi dấu commit, đồng bộ tại ranh giới giao dịch.
- Giao thức tương tác: buffer vừa phải và flush khi cần gửi phản hồi để giữ độ trễ thấp.

`flush()` chỉ đẩy dữ liệu khỏi bộ đệm ứng dụng. Nó không bảo đảm dữ liệu đã qua page cache hoặc cache thiết bị. Với `FileChannel`, `force()` yêu cầu đồng bộ thay đổi tệp theo hợp đồng API; độ bền cuối cùng vẫn phụ thuộc hệ điều hành, hệ thống tệp và phần cứng.

## 13. Đo hiệu năng đúng cách

Để chọn kích thước buffer, hãy đo một ma trận nhỏ thay vì thử một giá trị duy nhất. Ví dụ, thử 8 KiB, 16 KiB, 32 KiB, 64 KiB và 128 KiB với cùng dữ liệu, cùng thiết bị và cùng số luồng. Đo riêng đọc, ghi và ghi có đồng bộ.

Các chỉ số nên thu thập:

- Thông lượng MB/s hoặc số bản ghi/giây.
- Độ trễ trung bình và các phân vị cao như p95, p99.
- CPU tiêu thụ trong quá trình đọc, mã hóa, checksum và ghi.
- RAM được dùng bởi các buffer và số luồng hoạt động.
- Thời gian của `write`, `flush` và `force` nếu ứng dụng có các bước này.
- Số lần gọi I/O hoặc kích thước khối thực tế nếu công cụ hệ thống cho phép quan sát.

Phân biệt cache nóng và cache lạnh. Lần đọc thứ hai có thể được phục vụ từ page cache, nên benchmark lặp lại có thể đo RAM thay vì thiết bị. Đối với ghi, thời gian `write()` hoặc `flush()` có thể chỉ phản ánh dữ liệu được chuyển vào page cache; nếu ứng dụng cam kết độ bền, cần đo cả thời gian đồng bộ.

Mỗi lần đo nên dùng cùng kích thước dữ liệu và cùng điều kiện. Chạy nhiều lượt, bỏ lượt khởi động không đại diện nếu cần, tính trung vị và quan sát độ phân tán. Không thay đổi buffer, số luồng và kích thước batch cùng lúc nếu muốn biết yếu tố nào tạo khác biệt.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đọc từng byte từ luồng không đệm | Nhiều lần gọi I/O nhỏ | Dùng buffer byte hoặc `BufferedInputStream` |
| Ghi từng ký tự/byte trực tiếp | Tăng overhead và giảm thông lượng | Gom dữ liệu bằng `BufferedWriter` hoặc `BufferedOutputStream` |
| Dùng buffer rất lớn cho mọi luồng | Tốn RAM và giảm khả năng mở rộng | Đo và tính ngân sách theo số luồng |
| Bọc nhiều lớp buffer không cần thiết | Tăng bộ nhớ và sao chép | Chọn một lớp buffer phù hợp ở mỗi tầng |
| Xử lý toàn bộ mảng sau `read` | Dùng nhầm byte cũ ở phần đuôi | Chỉ xử lý đúng số byte/char trả về |
| Giả định một lần đọc trả một bản ghi | Bản ghi bị chia hoặc ghép sai | Dùng framing và parser giữ trạng thái giữa các khối |
| Tách UTF-8 tùy tiện theo khối byte | Hỏng ký tự ở ranh giới khối | Dùng Reader hoặc CharsetDecoder liên tục |
| Gọi `flush` sau mỗi lần ghi nhỏ | Mất lợi ích gom buffer | Flush theo batch hoặc ranh giới nghiệp vụ |
| Coi `flush` là fsync | Có thể mất dữ liệu khi sự cố | Dùng `force`/`sync` khi cần độ bền |
| Benchmark chỉ đo `write` | Đánh giá sai chi phí ghi bền vững | Đo cả `force` hoặc `sync` nếu có cam kết |

## 15. Checklist chọn buffer và block size

Trước khi chốt cấu hình, hãy trả lời:

- Dữ liệu là byte nhị phân hay văn bản cần giải mã charset?
- Truy cập tuần tự, theo dòng, theo bản ghi hay ngẫu nhiên?
- API đã có buffer hay ứng dụng cần tự quản lý thêm?
- Kích thước buffer tính theo byte hay `char`?
- Mỗi lần `read`/`write` có thể trả hoặc xử lý ít hơn dung lượng yêu cầu ra sao?
- Bản ghi có thể bị chia giữa hai khối không, và parser giữ phần dư thế nào?
- Có bao nhiêu luồng đồng thời và tổng RAM cho buffer là bao nhiêu?
- Flush ở thời điểm nào để cân bằng độ trễ và thông lượng?
- Có cần `force`/`sync` tại ranh giới commit không?
- Benchmark có đại diện cho cache, thiết bị và tải thật không?

Với một tác vụ sao chép tệp tuần tự, hãy bắt đầu thử khối 16–64 KiB và đo. Với văn bản, dùng `BufferedReader`/`BufferedWriter` cùng charset tường minh và xử lý theo khối ký tự hoặc dòng. Với nhật ký, chọn batch theo cả kích thước và thời gian chờ, rồi đồng bộ tại ranh giới giao dịch nếu cần. Không có một con số đúng cho mọi ứng dụng; kết quả đo cùng giới hạn bộ nhớ và yêu cầu độ bền mới quyết định cấu hình phù hợp.

Thiết kế buffer tốt giúp ứng dụng chuyển dữ liệu hiệu quả mà vẫn kiểm soát được RAM, độ trễ và ranh giới bản ghi. Khi phân biệt buffer byte với buffer ký tự, giữ charset xuyên suốt các khối, xử lý đúng số byte thực đọc và đo cả chi phí đồng bộ, ứng dụng Java có thể tối ưu đường đọc ghi mà không đánh đổi tính toàn vẹn của dữ liệu.
