# Bộ đệm ứng dụng, bộ đệm hệ điều hành và bộ nhớ thiết bị

Một lời gọi ghi trong Java có thể hoàn tất trong khi dữ liệu vẫn còn nằm trong bộ nhớ. Chẳng hạn, `BufferedOutputStream.flush()` có thể chuyển byte từ bộ đệm của ứng dụng xuống lớp ghi bên dưới, nhưng lớp bên dưới thường chỉ chuyển dữ liệu cho hệ điều hành. Hệ điều hành có thể giữ dữ liệu trong page cache và ghi xuống thiết bị sau đó. Bộ điều khiển hoặc chính thiết bị lưu trữ còn có thể có bộ nhớ đệm riêng. Vì vậy, cần phân biệt **ghi xong ở ứng dụng**, **được hệ điều hành tiếp nhận** và **được xác nhận bền vững theo cam kết của thiết bị**.

Trong Java, `Path` xác định vị trí tệp; `Files`, các luồng trong `java.io` và kênh trong `java.nio.channels` cung cấp cách đọc, ghi và đồng bộ dữ liệu. Muốn bảo vệ dữ liệu khi tiến trình dừng, hệ điều hành khởi động lại hoặc mất điện, chương trình phải hiểu các tầng đệm và chọn đúng thời điểm đồng bộ. Tăng kích thước bộ đệm có thể cải thiện thông lượng, nhưng bản thân bộ đệm không tạo ra độ bền.

## 1. Ba tầng bộ đệm trong đường ghi

Đường đi phổ biến của một lần ghi dữ liệu có thể mô tả như sau:

```text
Đối tượng / byte trong ứng dụng
          |
          v
+------------------------------+
| Bộ đệm ứng dụng              |
| BufferedOutputStream,         |
| BufferedWriter, ByteBuffer    |
+------------------------------+
          | write / flush
          v
+------------------------------+
| Hệ điều hành                 |
| system call, page cache,      |
| bộ đệm của hệ thống tệp       |
+------------------------------+
          | writeback / I/O
          v
+------------------------------+
| Bộ điều khiển / thiết bị     |
| cache của controller,         |
| cache của SSD/HDD             |
+------------------------------+
          |
          v
     Môi trường lưu trữ
```

Ba tầng có mục tiêu và vòng đời khác nhau:

| Tầng | Nơi giữ dữ liệu | Khi nào dữ liệu thường được chuyển tiếp? | Điều chương trình cần hiểu |
|---|---|---|---|
| Bộ đệm ứng dụng | Heap hoặc vùng nhớ native do thư viện quản lý | Khi bộ đệm đầy, gọi `flush`, hoặc đóng luồng | `flush` chủ yếu đẩy dữ liệu sang lớp I/O bên dưới |
| Bộ đệm hệ điều hành | Bộ nhớ RAM do kernel quản lý, thường thông qua page cache | Theo chính sách writeback, áp lực bộ nhớ hoặc yêu cầu đồng bộ | Ghi thành công ở đây chưa nhất thiết là đã bền sau mất điện |
| Bộ nhớ đệm thiết bị | RAM trong bộ điều khiển, ổ đĩa hoặc SSD | Khi thiết bị ghi xuống môi trường lưu trữ hoặc xử lý lệnh flush/FUA | Độ bền phụ thuộc khả năng và cách thiết bị thực hiện lệnh đồng bộ |

Không phải mọi hệ thống đều có đầy đủ từng bộ đệm riêng biệt, và tên gọi nội bộ có thể khác nhau. Tuy nhiên, mô hình ba tầng giúp xác định một thao tác đã đi đến đâu và còn những rủi ro nào.

## 2. Bộ đệm ứng dụng: gom nhiều lần ghi nhỏ

Một chương trình có thể ghi từng byte hoặc từng đoạn nhỏ. Nếu mỗi lần ghi đều đi qua lớp I/O bên dưới, chi phí gọi hàm, chuyển chế độ và xử lý hệ thống có thể lớn so với lượng dữ liệu. Bộ đệm ứng dụng gom nhiều lần ghi thành một số lần ghi lớn hơn.

Ví dụ với `BufferedOutputStream`:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

static void writeText(Path path, String text) throws IOException {
    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (BufferedOutputStream out = new BufferedOutputStream(
            new FileOutputStream(path.toFile()))) {
        out.write(bytes);
        out.flush();
    }
}
```

Trong ví dụ này, `write` có thể chỉ sao chép byte vào bộ đệm của `BufferedOutputStream`. `flush` yêu cầu lớp đệm đẩy các byte đang giữ xuống `FileOutputStream`. Khi đóng luồng, lớp đệm cũng được đóng và dữ liệu còn lại được đẩy xuống lớp bên dưới.

`BufferedWriter` có vai trò tương tự cho ký tự. Nó có thể giữ ký tự trước khi bộ mã hóa chuyển chúng thành byte. Vì vậy, với văn bản, có thể có cả bộ đệm ký tự và bộ đệm byte trong cùng đường ghi. Cần xác định rõ lớp nào sở hữu việc flush và đóng để không bỏ sót dữ liệu.

### `ByteBuffer` và bộ đệm của kênh

`ByteBuffer` là vùng nhớ để chứa byte và theo dõi vị trí đọc/ghi. Nó không tự động là bộ đệm đĩa. Với `FileChannel`, ứng dụng thường chuẩn bị dữ liệu trong `ByteBuffer`, sau đó gọi `write` để chuyển byte cho kênh:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeWithChannel(Path path, String text) throws IOException {
    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
```

Vòng lặp là cần thiết vì một lần gọi `FileChannel.write` không được bảo đảm luôn tiêu thụ toàn bộ byte còn lại trong bộ đệm. Khi `write` trả về, dữ liệu đã được chuyển qua kênh theo hợp đồng API; điều đó chưa đồng nghĩa với việc dữ liệu đã được đồng bộ xuống thiết bị lưu trữ.

`ByteBuffer.allocate()` tạo bộ đệm trên heap. `ByteBuffer.allocateDirect()` tạo bộ đệm direct, thường nằm ngoài heap và có thể giúp một số đường I/O giảm bước sao chép trung gian. Bộ đệm direct vẫn là bộ nhớ của tiến trình; nó không bỏ qua page cache của hệ điều hành và không tự làm dữ liệu bền vững. Chỉ nên dùng direct buffer sau khi đo đạc cho thấy nó có lợi, vì việc cấp phát và thu hồi có chi phí riêng.

Với `ByteBuffer`, cần quản lý đúng trạng thái:

- `put` ghi dữ liệu vào bộ đệm và tăng `position`.
- `flip` chuyển từ chế độ ghi sang đọc, đặt giới hạn tại vị trí đã ghi và đưa `position` về đầu.
- `get` hoặc `channel.write` tiêu thụ dữ liệu và tăng `position`.
- `clear` đặt lại bộ đệm để ghi một lượt mới; nó không xóa byte cũ khỏi RAM.
- `compact` giữ phần chưa đọc ở đầu bộ đệm rồi mở vùng trống để tiếp tục ghi.

Nhầm lẫn giữa `clear`, `flip` và `compact` có thể khiến chương trình ghi thiếu, ghi lặp hoặc diễn giải nhầm dữ liệu, dù hệ điều hành và thiết bị hoạt động bình thường.

## 3. `flush`, `close` và `force` giải quyết những việc khác nhau

Ba thao tác thường bị hiểu như nhau nhưng có ý nghĩa khác nhau:

| Thao tác | Tác dụng chính | Có bảo đảm dữ liệu đã bền trên thiết bị không? |
|---|---|---|
| `flush()` trên luồng có đệm | Đẩy dữ liệu còn nằm trong bộ đệm ứng dụng xuống luồng bên dưới | Không |
| `close()` trên luồng | Hoàn tất và giải phóng tài nguyên; các luồng có đệm thường flush trước khi đóng | Không tự tạo bảo đảm độ bền |
| `FileChannel.force(false)` | Yêu cầu đồng bộ thay đổi nội dung tệp xuống thiết bị lưu trữ theo hợp đồng của API | Có yêu cầu đồng bộ nội dung; metadata có thể không được đồng bộ đầy đủ |
| `FileChannel.force(true)` | Yêu cầu đồng bộ nội dung và metadata của tệp | Đây là lựa chọn phù hợp khi cần đồng bộ cả metadata của tệp |

`flush` là ranh giới giữa các tầng trong chương trình. Nó thường chỉ yêu cầu lớp hiện tại chuyển dữ liệu cho lớp kế tiếp. `close` bảo đảm tài nguyên được giải phóng đúng cách và lớp đệm có cơ hội ghi phần dữ liệu còn lại. Nếu chương trình cần xác nhận dữ liệu bền vững trước khi báo thành công, cần thêm thao tác đồng bộ phù hợp, chẳng hạn `FileChannel.force(true)`.

Đối với luồng dựa trên `FileOutputStream`, có thể gọi `flush()` trên luồng có đệm rồi gọi `FileDescriptor.sync()` trên file descriptor. Thứ tự này quan trọng: nếu gọi `sync` trước khi bộ đệm ứng dụng được flush, các byte còn nằm trong bộ đệm chưa được chuyển xuống tệp để đồng bộ.

Ví dụ:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] bytes) throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream out = new BufferedOutputStream(file)) {
        out.write(bytes);
        out.flush();
        file.getFD().sync();
    }
}
```

Đoạn mã này ghi đè tệp đích và minh họa thứ tự flush rồi sync. Với dữ liệu cần giữ bản cũ khi cập nhật thất bại, hãy kết hợp quy trình ghi tệp tạm và công bố tệp theo chính sách của ứng dụng.

## 4. Bộ đệm hệ điều hành và page cache

Khi ứng dụng ghi vào tệp thông thường, hệ điều hành thường tiếp nhận byte vào page cache. Những trang nhớ đã bị sửa được gọi là *dirty pages*. Kernel có thể ghi chúng xuống thiết bị sau đó theo chính sách writeback. Nhờ vậy, ứng dụng không phải chờ thiết bị hoàn tất mỗi lần ghi nhỏ và hệ điều hành có thể gom nhiều thay đổi thành I/O hiệu quả hơn.

Hệ quả là thời điểm một lời gọi ghi trả về và thời điểm dữ liệu thực sự được ghi xuống thiết bị có thể khác nhau. Tiến trình có thể ghi thành công, đóng tệp và thoát bình thường trong khi kernel vẫn còn công việc writeback. Nếu máy mất điện trước khi dữ liệu được đồng bộ, những thay đổi chỉ còn trong RAM có thể mất.

Page cache cũng hỗ trợ đọc. Khi một vùng tệp đã nằm trong RAM, lần đọc sau có thể được phục vụ từ cache mà không cần truy cập thiết bị. Điều này cải thiện hiệu năng, nhưng không thay đổi nội dung bền vững trên đĩa. Một lần đọc thành công ngay sau lần ghi có thể chỉ chứng minh dữ liệu đang hiện diện trong cache.

Hệ điều hành quyết định khi nào đẩy dirty pages xuống thiết bị, dựa trên nhiều yếu tố như tuổi của trang, áp lực bộ nhớ, lượng dữ liệu bẩn và yêu cầu đồng bộ từ ứng dụng. Ứng dụng không nên dựa vào việc máy sắp hết RAM hoặc tệp đã đóng để suy ra dữ liệu đã bền vững.

### `force` tác động đến đâu?

`FileChannel.force(boolean metaData)` yêu cầu hệ điều hành đồng bộ các thay đổi của tệp được thực hiện qua kênh xuống thiết bị lưu trữ. Với `true`, yêu cầu bao gồm cả metadata của tệp; với `false`, yêu cầu tập trung vào nội dung và metadata không cần thiết cho việc đọc lại nội dung có thể không được đồng bộ.

Theo hợp đồng Java, khi tệp nằm trên thiết bị lưu trữ cục bộ, phương thức bảo đảm các thay đổi của tệp kể từ khi kênh được tạo hoặc lần gọi `force` gần nhất đã được ghi xuống thiết bị trước khi phương thức trả về. Với thiết bị không cục bộ, Java không đưa ra cùng mức bảo đảm. Mức đảm bảo thực tế còn phụ thuộc hệ điều hành, hệ thống tệp và việc phần cứng thực hiện đúng các yêu cầu flush.

`force` áp dụng cho thay đổi của tệp thông qua kênh. Nếu ứng dụng tạo, đổi tên hoặc xóa tệp, metadata của thư mục cha cũng có thể cần được đồng bộ để bảo đảm tên tệp tồn tại sau sự cố. Java NIO không cung cấp một cách đồng bộ thư mục di động và đồng nhất trên mọi hệ điều hành; đây là giới hạn cần tính đến khi thiết kế quy trình công bố tệp nguyên tử.

## 5. Bộ nhớ đệm trong bộ điều khiển và thiết bị lưu trữ

Sau khi kernel gửi yêu cầu ghi, bộ điều khiển lưu trữ hoặc thiết bị có thể tiếp nhận dữ liệu vào cache riêng. Một số SSD và HDD có cache ghi volatile: dữ liệu được báo đã tiếp nhận trước khi thực sự được ghi vào môi trường lưu trữ không mất điện. Nếu nguồn điện bị ngắt, phần dữ liệu trong cache này có thể mất.

Để xử lý, hệ điều hành và thiết bị có thể phối hợp các lệnh flush hoặc cơ chế như Force Unit Access (FUA), tùy giao thức và phần cứng. Một thiết bị có bảo vệ mất điện (*power-loss protection*) có thể dùng tụ điện hoặc nguồn dự phòng để hoàn tất việc ghi dữ liệu đang chờ. Bộ điều khiển RAID có pin hoặc tụ dự phòng cũng có thể giữ cache ghi an toàn trong sự cố điện.

Tuy nhiên, phần mềm chỉ có thể dựa vào hợp đồng mà hệ điều hành và thiết bị thực sự thực hiện. Firmware lỗi hoặc thiết bị báo hoàn tất trước khi dữ liệu an toàn có thể làm suy yếu bảo đảm của `fsync` hoặc `force`. Với hệ thống quan trọng, cần biết loại thiết bị, chính sách cache, cơ chế bảo vệ mất điện và cấu hình controller trong môi trường triển khai.

Không nên kết luận rằng một SSD luôn bền hơn HDD trong mọi trường hợp hoặc rằng mọi thiết bị đều có cache volatile. Hãy kiểm tra thông số và hành vi của đúng thiết bị. Cùng một ứng dụng có thể có mức bảo đảm khác nhau khi chạy trên laptop, máy chủ có bộ điều khiển được bảo vệ bằng pin hoặc ổ đĩa mạng.

## 6. Đường đọc cũng có nhiều tầng cache

Đường đọc thường đi theo chiều ngược lại: thiết bị hoặc cache của thiết bị cung cấp block dữ liệu cho kernel; page cache có thể giữ các trang vừa đọc; sau đó dữ liệu được sao chép hoặc ánh xạ vào bộ nhớ ứng dụng như `byte[]` hay `ByteBuffer`.

Các tầng cache có thể làm thay đổi hiệu năng đo được:

- Lần đọc đầu tiên có thể phải truy cập thiết bị.
- Lần đọc tiếp theo có thể được phục vụ từ page cache.
- `BufferedInputStream` hoặc `BufferedReader` có thể giữ thêm dữ liệu trong bộ đệm ứng dụng để tránh nhiều lần đọc nhỏ.
- Một direct buffer có thể giảm một số bước sao chép trong đường I/O, nhưng không có nghĩa là đọc trực tiếp từ đĩa vật lý.

Do đó, benchmark đọc tệp cần phân biệt *warm cache* và *cold cache*. Nếu chạy cùng một bài đo nhiều lần mà không kiểm soát trạng thái cache, các lần sau có thể chủ yếu đo RAM thay vì thiết bị. Việc xóa cache hệ điều hành để tạo trạng thái cold cache thường cần quyền đặc biệt và có thể ảnh hưởng tiến trình khác; nên thực hiện trong môi trường thử nghiệm được kiểm soát.

Cache cũng đặt ra vấn đề nhất quán khi nhiều tiến trình hoặc nhiều API cùng truy cập tệp. Hệ điều hành thường duy trì nhất quán cho page cache trong một hệ thống tệp cục bộ, nhưng ứng dụng vẫn phải đồng bộ dữ liệu ở cấp nghiệp vụ. Cache không giải quyết xung đột kiểu hai tiến trình cùng đọc trạng thái cũ rồi ghi đè thay đổi của nhau.

## 7. Chọn thời điểm đồng bộ theo ranh giới nghiệp vụ

Gọi `force(true)` sau từng byte hoặc từng dòng có thể làm giảm thông lượng rất mạnh. Không phải mọi lần ghi đều cần được xác nhận ngay. Hãy xác định ranh giới mà ứng dụng cam kết dữ liệu đã được lưu, thường là ranh giới giao dịch hoặc bản ghi commit.

Ví dụ, một nhật ký có thể ghi nhiều bản ghi thay đổi rồi ghi dấu commit. Chỉ sau khi tất cả byte cần thiết đã được chuyển khỏi bộ đệm ứng dụng và `force` hoàn tất, chương trình mới xác nhận giao dịch:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, byte[] bytes)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}

static void appendCommittedRecord(
        Path journal, byte[] record, byte[] commitMarker)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {
        writeFully(channel, record);
        writeFully(channel, commitMarker);
        channel.force(true);
    }
}
```

Đây là minh họa tối giản cho thứ tự ghi, không phải một định dạng nhật ký hoàn chỉnh. Trong hệ thống thật, bản ghi cần có độ dài, số thứ tự, phiên bản và checksum; commit marker phải liên kết với đúng giao dịch. Ứng dụng cũng cần xử lý trường hợp ghi dở, kiểm tra phần cuối tệp khi khởi động và xác định liệu giao dịch có thể được phát lại an toàn hay không.

Ví dụ giả định chỉ có một bên ghi hoặc ứng dụng đã giữ khóa độc quyền trong suốt giao dịch. Nhiều tiến trình cùng mở nhật ký cần một giao thức khóa và quy tắc phân phối số thứ tự; `APPEND` tự nó không bảo vệ một giao dịch gồm nhiều lần gọi `write` khỏi bị xen kẽ với dữ liệu của tiến trình khác.

Nếu dùng `BufferedOutputStream`, thứ tự tương đương là ghi bản ghi, ghi commit marker, gọi `flush()` để đẩy hết byte khỏi bộ đệm ứng dụng, rồi gọi `FileDescriptor.sync()` hoặc cơ chế đồng bộ tương ứng. Không được báo thành công trước khi thao tác đồng bộ theo cam kết của ứng dụng hoàn tất.

Một số lựa chọn mở tệp như `StandardOpenOption.SYNC` và `StandardOpenOption.DSYNC` yêu cầu cập nhật được ghi đồng bộ theo ngữ nghĩa tương ứng của hệ thống tệp. `SYNC` bao gồm nội dung và metadata; `DSYNC` tập trung vào nội dung cùng metadata cần thiết để đọc lại dữ liệu. Chúng có thể làm tăng chi phí mỗi lần ghi và mức hỗ trợ còn phụ thuộc provider. Chỉ chọn chúng khi hiểu rõ ngữ nghĩa và đã đo trên môi trường triển khai.

## 8. Ghi tệp tạm, đổi tên và đồng bộ thư mục

Một quy trình cập nhật ảnh chụp trạng thái thường tạo tệp tạm, ghi toàn bộ nội dung, đồng bộ tệp rồi đổi tên sang vị trí chính thức. Thứ tự này giúp người đọc thấy tệp cũ hoặc tệp mới hoàn chỉnh khi thao tác đổi tên được hỗ trợ nguyên tử.

Tuy nhiên, cần phân biệt hai đối tượng metadata:

1. Nội dung và metadata của tệp tạm, có thể được yêu cầu đồng bộ bằng `FileChannel.force(true)`.
2. Mục thư mục thể hiện tên tệp và việc đổi tên, có thể cần được đồng bộ riêng để tồn tại sau sự cố mất điện.

Đồng bộ tệp trước khi đổi tên bảo vệ nội dung tệp theo mức cam kết của thiết bị. Nó không tự chứng minh rằng thay đổi tên trong thư mục đã bền vững. Một số hệ thống tệp và nền tảng có cách đồng bộ thư mục riêng; Java NIO không có API di động thống nhất cho thao tác này. Nếu yêu cầu khôi phục sau mất điện ở mức nghiêm ngặt, phải xác định cơ chế phù hợp với hệ điều hành và hệ thống tệp mục tiêu.

Không nên xóa bản cũ hoặc nhật ký cần thiết ngay sau khi ghi tệp tạm. Chỉ dọn dữ liệu cũ khi tệp mới và tham chiếu đến nó đã được công bố theo đúng giao thức. Nếu không, một sự cố có thể khiến cả bản cũ lẫn bản mới đều không còn là nguồn phục hồi hợp lệ.

## 9. Đo lường và điều chỉnh kích thước bộ đệm

Bộ đệm lớn có thể giảm số lần gọi I/O và tăng hiệu quả ghi tuần tự, nhưng cũng chiếm RAM và có thể làm tăng thời gian dữ liệu nằm trong bộ nhớ ứng dụng trước khi được flush. Bộ đệm nhỏ giảm lượng dữ liệu chờ trong mỗi luồng nhưng có thể tạo nhiều lần ghi nhỏ. Kích thước tối ưu phụ thuộc kích thước bản ghi, số luồng đồng thời, thiết bị, hệ thống tệp và mô hình tải.

Khi đo hiệu năng, nên quan sát đồng thời:

- Thông lượng (MB/s) và số thao tác I/O mỗi giây.
- Độ trễ trung bình và độ trễ ở phân vị cao, đặc biệt tại ranh giới `force`.
- CPU, lượng RAM giữ bởi bộ đệm và số luồng đồng thời.
- Kích thước lần ghi thực tế và mức độ tuần tự hay ngẫu nhiên của truy cập.
- Hiệu năng khi cache nóng và khi dữ liệu không còn trong page cache.

Đừng chỉ đo thời gian của `write()` hoặc `flush()` rồi kết luận đó là thời gian ghi xuống thiết bị. Hãy đo cả thời gian của thao tác đồng bộ nếu ứng dụng cam kết dữ liệu bền vững tại thời điểm đó. Một cấu hình có `write` rất nhanh nhưng `force` chậm có thể chỉ đang trì hoãn công việc xuống tầng dưới.

Nên chọn kích thước bộ đệm dựa trên phép đo đại diện cho tải thật. Tránh gọi `force` cho mỗi bản ghi nhỏ nếu nghiệp vụ cho phép gom một nhóm bản ghi thành một giao dịch. Ngược lại, không gom quá nhiều thay đổi nếu RPO yêu cầu giới hạn lượng dữ liệu có thể mất khi sự cố xảy ra.

## 10. Kiểm thử độ bền qua các loại sự cố

Các loại sự cố khác nhau làm mất dữ liệu ở các tầng khác nhau:

| Sự cố | Tầng dữ liệu có thể mất | Điều cần kiểm tra |
|---|---|---|
| Ngoại lệ hoặc tiến trình bị dừng | Bộ đệm ứng dụng chưa flush; thao tác đang dở | Luồng được đóng đúng cách và phần ghi dở được nhận diện |
| Hệ điều hành khởi động lại đột ngột | Dirty pages chưa được đồng bộ | Quy trình phục hồi đọc được trạng thái cuối đã xác nhận |
| Mất điện | RAM của kernel và cache volatile trong thiết bị | Lệnh đồng bộ, thiết bị và controller thực hiện đúng cam kết |
| Thiết bị hoặc vùng lưu trữ bị hỏng | Dữ liệu trên thiết bị, metadata hoặc toàn bộ tệp | Checksum, backup độc lập và khả năng khôi phục |
| Hai tiến trình ghi đồng thời | Thay đổi nghiệp vụ bị ghi đè | Khóa hoặc giao thức điều phối bảo vệ cập nhật |

Kiểm thử có thể mô phỏng ngoại lệ, dừng tiến trình tại các điểm ghi và khởi động lại ứng dụng để xác minh phần đuôi nhật ký. Tuy nhiên, giết tiến trình không tương đương với mất điện: kernel vẫn hoạt động và có thể tiếp tục ghi page cache xuống đĩa. Muốn đánh giá độ bền trước mất điện cần kiểm thử trên phần cứng và hệ thống tệp mục tiêu bằng phương pháp có kiểm soát, hoặc dựa vào tài liệu và chứng nhận phù hợp của nền tảng lưu trữ.

Một bài kiểm thử hữu ích xác định rõ điểm xác nhận: trước `force`, sau `force`, sau đổi tên và sau khi cập nhật manifest. Sau mỗi điểm, mô phỏng sự cố phù hợp rồi khởi động lại và kiểm tra rằng ứng dụng chỉ phục hồi giao dịch đã xác nhận theo giao thức. Bài kiểm thử backup cũng phải thử khôi phục thật, không chỉ xác minh tệp backup tồn tại.

## 11. Quy trình ra quyết định cho một ứng dụng Java

Khi thiết kế đường ghi, hãy lần lượt trả lời:

1. **Ứng dụng cần gom dữ liệu đến mức nào?** Chọn `BufferedOutputStream`, `BufferedWriter` hoặc `ByteBuffer` theo kiểu dữ liệu và cách ghi.
2. **Ranh giới xác nhận nằm ở đâu?** Sau một bản ghi, một giao dịch hay một nhóm giao dịch?
3. **Khi nào cần đẩy bộ đệm ứng dụng?** Gọi `flush` hoặc hoàn tất vòng ghi trước khi yêu cầu đồng bộ.
4. **Khi nào cần bảo đảm độ bền?** Dùng `FileChannel.force` hoặc cơ chế đồng bộ phù hợp tại ranh giới cam kết.
5. **Tệp có thay đổi tên hoặc thư mục không?** Xem xét riêng độ bền của metadata thư mục theo nền tảng.
6. **Thiết bị có cache volatile không?** Xác minh chính sách cache, lệnh flush và cơ chế bảo vệ mất điện.
7. **Phục hồi sẽ xử lý dữ liệu dở ra sao?** Thiết kế bản ghi, checksum, commit marker, snapshot và backup cùng nhau.

Ví dụ, một tệp log ghi theo lô có thể dùng `BufferedOutputStream` để gom nhiều bản ghi, `flush` trước khi đồng bộ, rồi gọi `FileDescriptor.sync()` tại ranh giới commit. Một kho dữ liệu cần ghi byte có cấu trúc có thể dùng `ByteBuffer` và `FileChannel`, lặp đến khi ghi hết bộ đệm rồi gọi `force(true)`. Một tệp cấu hình nhỏ có thể được ghi vào tệp tạm, đồng bộ nội dung, công bố bằng đổi tên nguyên tử và xử lý riêng yêu cầu đồng bộ thư mục.

Bộ đệm ứng dụng tối ưu cách chương trình tạo và chuyển byte; page cache tối ưu việc kernel phục vụ đọc và ghi; cache của thiết bị tối ưu việc tiếp nhận và sắp xếp I/O. Mỗi tầng có thể làm lời gọi ghi trả về sớm hơn thời điểm dữ liệu bền vững. Khi phân biệt rõ `flush`, `close` và `force`, rồi đặt đồng bộ tại ranh giới nghiệp vụ phù hợp, ứng dụng Java có thể cân bằng thông lượng với mức bảo vệ dữ liệu mà nó cam kết.
