# Phân biệt nhìn thấy dữ liệu mới và dữ liệu tồn tại sau sự cố

## 1. Hai câu hỏi khác nhau khi ghi dữ liệu

Một ứng dụng ghi dữ liệu xuống tệp thường cần trả lời hai câu hỏi:

1. **Dữ liệu mới đã nhìn thấy được chưa?** Một luồng đọc hoặc tiến trình khác có thể quan sát nội dung vừa ghi hay chưa?
2. **Dữ liệu mới đã bền vững chưa?** Nếu tiến trình bị dừng đột ngột, hệ điều hành khởi động lại hoặc máy mất điện, nội dung đó có còn tồn tại không?

Hai câu hỏi này liên quan nhưng không đồng nghĩa. Một lần ghi có thể đã được tiến trình khác đọc thấy trong khi dữ liệu vẫn chỉ nằm trong bộ nhớ đệm của hệ điều hành hoặc thiết bị. Nếu mất điện trước khi dữ liệu được đồng bộ, nội dung vừa thấy có thể biến mất sau khi khởi động lại.

Ngược lại, một lần ghi có thể đã được đồng bộ xuống thiết bị nhưng ứng dụng khác chưa được thông báo rằng bản mới đã được công bố. Khi đó dữ liệu có thể bền vững nhưng chưa được chọn làm phiên bản hiện hành.

Trong thiết kế lưu trữ tệp bằng Java, cần phân biệt rõ:

- **Visibility (khả năng nhìn thấy):** thời điểm và điều kiện một reader có thể quan sát dữ liệu mới.
- **Durability (độ bền):** mức bảo đảm dữ liệu vẫn còn sau một loại sự cố đã xác định.
- **Atomicity (tính nguyên tử):** reader nhìn thấy một thay đổi như một bước hoàn chỉnh hay có thể thấy trạng thái trung gian.
- **Consistency (tính nhất quán):** dữ liệu sau khi đọc có thỏa mãn cấu trúc và bất biến nghiệp vụ không.

Một thao tác có thể đạt một thuộc tính mà chưa đạt các thuộc tính còn lại. Ví dụ, flush() có thể đẩy dữ liệu ra khỏi bộ đệm Java để reader khác quan sát, nhưng không tự bảo đảm dữ liệu sống sót sau mất điện.

## 2. Dữ liệu đi qua những lớp bộ đệm nào?

Khi ứng dụng Java ghi vào tệp, dữ liệu có thể đi qua nhiều lớp:

~~~text
Ứng dụng
  |
  | write()
  v
Bộ đệm của Java
  |
  | flush()
  v
Lời gọi I/O của hệ điều hành
  |
  v
Page cache / bộ đệm của hệ điều hành
  |
  | force() / sync()
  v
Driver và bộ điều khiển lưu trữ
  |
  v
Bộ nhớ đệm của thiết bị
  |
  v
Vùng lưu trữ không mất dữ liệu khi mất điện
~~~

Không phải hệ điều hành hoặc thiết bị nào cũng có chính xác từng lớp như sơ đồ. Một số lớp có thể được gộp, bỏ qua hoặc triển khai theo cách riêng. Tuy nhiên, sơ đồ giúp thấy vì sao việc hoàn tất write() ở tầng Java không tự chứng minh dữ liệu đã nằm trên phương tiện lưu trữ bền vững.

Các lớp cần phân biệt:

- **Bộ đệm ứng dụng:** ví dụ BufferedWriter hoặc BufferedOutputStream giữ dữ liệu trong heap trước khi chuyển xuống lớp bên dưới.
- **Bộ đệm hệ điều hành:** hệ điều hành có thể nhận dữ liệu vào page cache và trì hoãn ghi vật lý.
- **Bộ đệm thiết bị:** SSD, ổ đĩa hoặc bộ điều khiển có thể xác nhận ghi khi dữ liệu còn ở cache của thiết bị.
- **Phương tiện bền vững:** vùng lưu trữ được thiết kế để giữ dữ liệu khi nguồn điện bị ngắt, theo đặc tính của thiết bị và cấu hình.

Một lệnh đồng bộ chỉ có thể đưa ra yêu cầu trong phạm vi mà API, hệ điều hành, driver và thiết bị hỗ trợ. Không có lời gọi Java nào có thể biến một thiết bị hoặc một hệ thống tệp không tuân thủ hợp đồng thành nơi lưu trữ bền vững tuyệt đối.

## 3. Khi nào reader nhìn thấy dữ liệu mới?

Hãy xét một ứng dụng dùng BufferedWriter để ghi một tệp văn bản:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeStatus(Path path, String status) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(status);
        writer.newLine();
        writer.flush();
    }
}
~~~

writer.write() có thể chỉ cập nhật bộ đệm ký tự. Trước khi flush, một reader mở tệp qua một stream khác có thể chưa thấy phần dữ liệu còn nằm trong bộ đệm Java.

Sau writer.flush(), dữ liệu được đẩy qua writer xuống stream bên dưới và hệ điều hành. Trên một hệ thống tệp cục bộ thông thường, reader khác thường có thể quan sát nội dung mới sau khi các thao tác ghi tương ứng hoàn tất. Tuy nhiên, điều này không tạo ra một giao thức công bố nguyên tử cho toàn bộ tệp, cũng không bảo đảm tính nhất quán trên mọi hệ thống tệp mạng hoặc mọi kiểu cache.

Nếu writer đang thay thế toàn bộ tệp bằng cách truncate rồi ghi lại, reader có thể mở tệp đúng lúc nội dung mới chỉ được ghi một phần. Reader có thể thấy tệp rỗng, header mới nhưng payload chưa đủ hoặc một record chưa hoàn chỉnh.

Do đó, cần phân biệt hai mục tiêu:

- **Đẩy dữ liệu để reader có thể quan sát:** dùng flush ở lớp buffer và một giao thức đồng bộ reader/writer phù hợp.
- **Công bố một phiên bản hoàn chỉnh:** ghi vào tệp tạm, xác minh rồi đổi tên nguyên tử nếu provider hỗ trợ.

## 4. flush(), close() và force() không giống nhau

| Thao tác | Tác động chính | Có bảo đảm chống mất điện không? |
| --- | --- | --- |
| flush() | Đẩy dữ liệu khỏi bộ đệm của lớp hiện tại xuống lớp bên dưới | Không |
| close() | Kết thúc sử dụng tài nguyên; nhiều stream/writer sẽ flush trước khi đóng | Không tự bảo đảm |
| FileChannel.force(false) | Yêu cầu đồng bộ nội dung tệp đã thay đổi | Là yêu cầu durability cho nội dung theo khả năng nền tảng |
| FileChannel.force(true) | Yêu cầu đồng bộ nội dung và metadata của tệp đã thay đổi | Mạnh hơn cho metadata tệp, nhưng không bao quát mọi metadata thư mục |
| FileDescriptor.sync() | Yêu cầu đồng bộ dữ liệu và metadata đã sửa của file descriptor | Là yêu cầu đồng bộ theo khả năng hệ điều hành/thiết bị |
| StandardOpenOption.DSYNC | Yêu cầu các cập nhật nội dung được ghi đồng bộ | Tác động theo từng cập nhật; chi phí I/O có thể cao |
| StandardOpenOption.SYNC | Yêu cầu các cập nhật nội dung và metadata được ghi đồng bộ | Tác động theo từng cập nhật; chi phí I/O có thể cao |

### 4.1. flush()

flush() thuộc về các abstraction có bộ đệm như BufferedWriter, BufferedOutputStream hoặc một số writer/stream khác.

Nó đẩy dữ liệu từ bộ đệm của lớp đó xuống lớp bên dưới. Lớp bên dưới có thể tiếp tục dùng bộ đệm của hệ điều hành. Vì vậy, flush thường giúp dữ liệu sớm có thể được reader khác nhìn thấy trên hệ thống tệp cục bộ, nhưng không phải lệnh đồng bộ vật lý.

Ví dụ:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("READY");
    writer.flush();

    // Dữ liệu đã được đẩy khỏi bộ đệm writer.
    // Chưa có cam kết rằng dữ liệu đã bền vững sau mất điện.
}
~~~

### 4.2. close()

Đóng BufferedWriter hoặc BufferedOutputStream thường sẽ hoàn tất việc flush bộ đệm trước khi đóng tài nguyên bên dưới. Tuy nhiên, close không có nghĩa là hệ điều hành đã thực hiện đồng bộ bền vững mọi dữ liệu xuống thiết bị.

Một lỗi trong lúc close có thể là lỗi ghi thật sự, ví dụ thiết bị hết dung lượng hoặc lỗi I/O xuất hiện khi buffer cuối được đẩy xuống. Vì vậy, hãy dùng try-with-resources và không bỏ qua IOException phát sinh trong quá trình đóng.

Các phương thức tiện ích như Files.write() và Files.writeString() tự quản lý việc mở/đóng tài nguyên theo hợp đồng của chúng, nhưng không cung cấp cam kết rằng dữ liệu đã được force xuống thiết bị trước khi trả về. Nếu yêu cầu durability là một phần của hợp đồng lưu trữ, hãy dùng FileChannel hoặc FileDescriptor để yêu cầu đồng bộ một cách tường minh.

### 4.3. FileChannel.force()

FileChannel.force(boolean metaData) yêu cầu hệ điều hành đồng bộ các cập nhật của tệp được thực hiện qua channel xuống thiết bị lưu trữ theo khả năng của nền tảng.

- force(false) yêu cầu đồng bộ nội dung tệp.
- force(true) yêu cầu đồng bộ cả nội dung và metadata của tệp, ví dụ thông tin cần thiết để truy cập nội dung mới.

Với tệp nằm trên thiết bị lưu trữ cục bộ, API đưa ra bảo đảm mạnh hơn so với chỉ flush hoặc close. Với tệp không nằm trên thiết bị cục bộ, Java không đưa ra cùng mức bảo đảm; hành vi phụ thuộc provider và hệ thống lưu trữ.

force() cũng không phải giao dịch cho nhiều tệp. Nếu ứng dụng cập nhật dữ liệu, chỉ mục và manifest riêng biệt, phải xác định thứ tự đồng bộ và điểm commit cho cả quy trình.

## 5. Đồng bộ bằng FileChannel.force(true)

Ví dụ ghi byte vào tệp và yêu cầu đồng bộ nội dung cùng metadata:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeDurably(Path path, byte[] data) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(data);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Không có tiến triển khi ghi tệp");
            }
        }

        channel.force(true);
    }
}
~~~

Đoạn mã ghi toàn bộ buffer trước khi gọi force. Nếu write() chỉ ghi một phần, vòng lặp tiếp tục với phần còn lại. Nếu force ném IOException, phương thức báo thất bại; caller không nên công bố dữ liệu như thể thao tác đã đạt mức durability yêu cầu.

force(true) chỉ yêu cầu đồng bộ các cập nhật của tệp thông qua channel này theo hợp đồng của API. Nó không thay thế:

- Khóa để điều phối các writer đồng thời.
- Kiểm tra checksum hoặc cấu trúc bản ghi.
- Ghi nguyên tử khi thay thế một tệp đang được reader sử dụng.
- Đồng bộ metadata của thư mục chứa tệp sau khi rename.
- Kiểm tra thiết bị và hệ thống tệp có thực sự tuân thủ yêu cầu đồng bộ hay không.

## 6. Đồng bộ với FileDescriptor.sync()

Với FileOutputStream, có thể gọi getFD().sync() sau khi đẩy dữ liệu qua bộ đệm Java:

~~~java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] data) throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream out = new BufferedOutputStream(file)) {

        out.write(data);
        out.flush();
        file.getFD().sync();
    }
}
~~~

Thứ tự quan trọng:

1. Ghi dữ liệu vào BufferedOutputStream.
2. Gọi flush() để đẩy dữ liệu khỏi buffer Java.
3. Gọi FileDescriptor.sync() để yêu cầu đồng bộ các cập nhật của file descriptor.
4. Đóng stream.

Nếu gọi sync trước flush, dữ liệu vẫn còn trong buffer Java có thể chưa được chuyển xuống file descriptor và vì vậy chưa nằm trong phần dữ liệu mà sync xử lý.

Trong Java NIO, FileChannel.force(true) thường phù hợp hơn khi ứng dụng đã làm việc trực tiếp với FileChannel. Hai cách đều là yêu cầu đồng bộ xuống tầng lưu trữ, nhưng chi tiết và mức hỗ trợ phụ thuộc hệ điều hành/provider.

Ngoài ra, StandardOpenOption.DSYNC và StandardOpenOption.SYNC có thể được truyền khi mở channel để yêu cầu các cập nhật được ghi đồng bộ theo từng thao tác. DSYNC tập trung vào nội dung; SYNC bao gồm nội dung và metadata. Chúng có thể làm giảm throughput đáng kể vì mỗi lần cập nhật có thể phải chờ I/O đồng bộ. Hãy đo trên provider thực tế và chọn giữa đồng bộ từng lần ghi với gom nhiều lần ghi rồi gọi force().

## 7. Khả năng nhìn thấy không đồng nghĩa với một bản ghi hoàn chỉnh

Giả sử ứng dụng ghi một record gồm header, độ dài và payload:

~~~text
[magic][version][length][payload][checksum]
~~~

Nếu writer ghi lần lượt các phần và reader đọc giữa quá trình, reader có thể thấy header và length mới nhưng payload chưa đầy đủ. Reader không được giả định rằng tệp có kích thước lớn hơn 0 thì record đã hoàn chỉnh.

Một định dạng record nên có quy tắc xác định trạng thái hoàn chỉnh:

- Header có magic và version để nhận diện định dạng.
- Length giới hạn kích thước payload hợp lệ.
- Checksum giúp phát hiện payload bị thay đổi hoặc ghi thiếu.
- Commit marker hoặc journal state có thể xác định record đã được công bố.
- Reader chỉ chấp nhận record sau khi kiểm tra đủ byte và toàn vẹn.

Với log append-only, record cuối có thể bị cắt cụt nếu sự cố xảy ra giữa lúc ghi. Khi khởi động, ứng dụng có thể quét từ đầu đến record hợp lệ cuối cùng, xác minh length/checksum và bỏ qua hoặc cắt bỏ phần đuôi chưa commit theo chính sách đã định.

Không nên chỉ dựa vào EOF để kết luận record cuối hợp lệ. EOF xuất hiện giữa header hoặc payload có thể là bằng chứng ghi dở.

## 8. Công bố snapshot bằng tệp tạm và atomic move

Một cách giảm khả năng reader nhìn thấy tệp đang ghi dở là ghi snapshot vào tệp tạm trong cùng thư mục. Sau khi ghi xong và đồng bộ nội dung, ứng dụng đổi tên tệp tạm thành tên được công bố.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishSnapshot(Path target, byte[] snapshot) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    if (parent == null) {
        throw new IOException("Không xác định được thư mục cha");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".snapshot-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(snapshot);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Không có tiến triển khi ghi snapshot");
                }
            }

            channel.force(true);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Provider không hỗ trợ công bố snapshot nguyên tử", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Quy trình có các giai đoạn:

1. Tạo tệp tạm cùng thư mục với đích.
2. Ghi toàn bộ snapshot vào tệp tạm.
3. Gọi force(true) trên tệp tạm.
4. Đóng channel.
5. Công bố bằng atomic move.
6. Dọn tệp tạm nếu chưa công bố thành công.

Nếu atomic move được hỗ trợ, thay đổi tên tệp có thể được quan sát như một bước: reader mở tên đích trước thời điểm công bố sẽ thấy bản cũ; reader mở sau thời điểm công bố sẽ thấy bản mới. Reader đã mở file handle của bản cũ có thể tiếp tục đọc nội dung cũ tùy hành vi hệ điều hành.

Có một giới hạn quan trọng: khi dùng ATOMIC_MOVE, các tùy chọn khác có thể bị bỏ qua và hành vi khi đích đã tồn tại phụ thuộc provider. Không nên giả định ATOMIC_MOVE kết hợp REPLACE_EXISTING có cùng hành vi trên mọi hệ điều hành. Hãy kiểm thử trên provider triển khai; có thể dùng tên generation duy nhất để tránh thay thế tên đích đang tồn tại.

Atomic move giải quyết cách công bố tên, không tự đồng bộ metadata thư mục xuống thiết bị. Muốn tăng độ bền của việc rename qua mất điện, ứng dụng còn phải đồng bộ thư mục cha bằng cơ chế phù hợp nền tảng. Java SE không cung cấp một cách portable bảo đảm fsync thư mục trên mọi provider; một số hệ thống cho phép mở thư mục bằng FileChannel và gọi force, một số hệ thống hoặc provider từ chối.

## 9. Thứ tự commit khi cần cả visibility và durability

Một quy trình snapshot cần hai mốc riêng:

- **Mốc nội dung bền vững:** dữ liệu tệp tạm đã được force.
- **Mốc công bố:** tên tệp đích đã được thay đổi nguyên tử.

Một trình tự thường dùng là:

~~~text
Tạo temp
   |
   v
Ghi đầy đủ payload
   |
   v
Kiểm tra length / checksum
   |
   v
force(true) trên temp
   |
   v
close temp
   |
   v
ATOMIC_MOVE temp -> target
   |
   v
Đồng bộ thư mục cha nếu nền tảng hỗ trợ và yêu cầu durability cần
   |
   v
Báo commit thành công cho caller
~~~

Tại sao cần thứ tự này?

- Nếu công bố trước khi ghi xong, reader có thể mở bản dở dang.
- Nếu move trước force, tên mới có thể được công bố trong khi nội dung chưa được yêu cầu đồng bộ.
- Nếu force tệp xong nhưng move chưa xảy ra, tệp tạm có thể bền vững nhưng reader vẫn đang dùng bản cũ.
- Nếu move thành công nhưng thư mục cha chưa được đồng bộ, trạng thái tên tệp sau mất điện có thể phụ thuộc hệ thống tệp.

Đây là mẫu thiết kế, không phải bảo đảm giống nhau trên mọi nền tảng. Cần kiểm thử hành vi atomic move và cơ chế đồng bộ thư mục của hệ thống đích.

## 10. Khả năng nhìn thấy giữa các luồng và giữa các tiến trình

Có nhiều phạm vi reader:

| Reader | Điều cần quan tâm |
| --- | --- |
| Cùng luồng ghi | Có thể thấy dữ liệu trong bộ nhớ ngay cả trước khi ghi ra tệp |
| Luồng khác trong cùng JVM | Cần phối hợp bằng synchronization, lock hoặc cơ chế công bố trạng thái |
| Tiến trình khác trên cùng máy | Cần xét buffer, page cache, quy tắc hệ thống tệp và giao thức khóa |
| Máy khác qua network file system | Cache và tính nhất quán phụ thuộc giao thức, server và mount options |

Java Memory Model điều phối khả năng nhìn thấy giữa các luồng đối với dữ liệu trong bộ nhớ Java. Nó không tự biến write() thành thao tác bền vững trên đĩa, cũng không thay thế giao thức đồng bộ cho tệp được nhiều tiến trình dùng chung.

Tương tự, synchronized chỉ điều phối các luồng cùng dùng monitor trong một JVM. Nó không tự khóa tiến trình khác. Nếu nhiều tiến trình cùng cập nhật tệp, cần cơ chế liên tiến trình như FileLock và mọi writer phải tuân thủ cùng giao thức.

FileLock giúp điều phối quyền truy cập theo phạm vi khóa mà provider hỗ trợ. Nó không tự làm dữ liệu bền vững, không bảo đảm mọi chương trình bên ngoài đều tôn trọng khóa và không thay thế force.

## 11. Append log: khi nào dữ liệu mới có thể được coi là đã commit?

Với log append-only, ứng dụng thường muốn thêm một record mà không ghi lại toàn bộ tệp. Cần xác định rõ thời điểm record được coi là hoàn tất.

Một record có thể có cấu trúc:

~~~text
+----------+---------+----------+---------+----------+
| Magic    | Version | Length   | Payload | Checksum |
+----------+---------+----------+---------+----------+
~~~

Một quy trình ghi có thể là:

1. Tuần tự hóa record vào buffer hoặc vùng tạm.
2. Tính length và checksum.
3. Ghi toàn bộ header và payload.
4. Gọi force theo chính sách durability.
5. Chỉ sau khi force thành công mới báo caller rằng record đã đạt mốc commit đã chọn.

Nếu nhiều record được ghi theo batch, có thể force một lần cho cả batch để tăng throughput. Đổi lại, nếu sự cố xảy ra trước lần force tiếp theo, toàn bộ record trong batch kể từ lần đồng bộ trước có thể bị mất. Đây là cửa sổ mất dữ liệu cần được công bố rõ trong thiết kế.

Một lần write() hoặc append không tự bảo đảm cả record là một đơn vị nguyên tử khi nhiều writer cùng hoạt động. Cần một writer duy nhất, khóa hoặc giao thức record/commit phù hợp. Không để hai tiến trình cùng append các trường của record mà không điều phối.

## 12. Chọn chính sách durability theo yêu cầu nghiệp vụ

Đồng bộ sau mỗi thao tác có thể giảm throughput và tăng độ trễ. Không phải dữ liệu nào cũng cần cùng mức bảo đảm.

| Mức | Hành vi | Rủi ro chấp nhận |
| --- | --- | --- |
| Best effort | Ghi và đóng stream, không yêu cầu force | Dữ liệu gần nhất có thể mất khi hệ điều hành hoặc máy gặp sự cố |
| Flush for visibility | Flush buffer Java sau mỗi record hoặc batch | Reader có thể thấy dữ liệu nhưng dữ liệu vẫn có thể mất khi mất điện |
| Force per batch | Ghi nhiều record rồi force một lần | Các record trong batch có thể mất nếu sự cố xảy ra trước force |
| Force per record | Force sau mỗi record commit | Độ trễ ghi cao hơn, giảm cửa sổ mất dữ liệu |
| Snapshot publish | Ghi temp, force, atomic move, đồng bộ thư mục nếu hỗ trợ | Reader có phiên bản hoàn chỉnh; durability phụ thuộc provider và thiết bị |

Nên chọn mức dựa trên:

- Giá trị nghiệp vụ của dữ liệu.
- Mức mất dữ liệu tối đa chấp nhận được (RPO).
- Độ trễ ghi tối đa chấp nhận được.
- Số record trong một batch.
- Khả năng của hệ thống tệp và thiết bị.
- Cơ chế backup, replication và phục hồi.

Ví dụ, cache có thể tái tạo thường chấp nhận best effort. Nhật ký giao dịch hoặc trạng thái xác nhận cho người dùng có thể cần force trước khi trả lời thành công. Snapshot cấu hình có thể phù hợp với temp + force + atomic publish.

## 13. Bảng trạng thái khi sự cố xảy ra

Giả sử ứng dụng thay thế state.dat bằng một snapshot mới:

| Thời điểm sự cố | Trạng thái có thể gặp sau khởi động |
| --- | --- |
| Trước khi tạo tệp tạm | Bản đích cũ vẫn là bản được công bố |
| Trong khi ghi tệp tạm | Bản đích cũ vẫn còn; tệp tạm có thể thiếu dữ liệu |
| Sau khi ghi nhưng trước force | Tệp tạm có thể chưa bền vững |
| Sau force nhưng trước move | Tệp tạm đã được yêu cầu đồng bộ; bản đích cũ vẫn được công bố |
| Trong atomic move | Theo hợp đồng atomic move, tên đích không nên lộ trạng thái đổi tên một phần; trạng thái sau mất điện vẫn phụ thuộc durability metadata |
| Sau move nhưng trước đồng bộ thư mục | Bản mới đã nhìn thấy khi hệ thống đang chạy; sau mất điện, kết quả của thay đổi thư mục có thể không chắc chắn |
| Sau đồng bộ thư mục thành công | Bảo đảm mạnh hơn cho việc công bố tên, trong phạm vi hệ thống tệp và thiết bị tuân thủ |

Không nên diễn giải bảng như một cam kết phổ quát về cách phục hồi. Nó là mô hình để thiết kế và kiểm thử. Cần ghi rõ loại sự cố: tiến trình bị kill, kernel panic, reset máy, mất điện hay thiết bị hỏng có mức ảnh hưởng khác nhau.

## 14. Những điều force không giải quyết

force(true) rất hữu ích nhưng không thay thế toàn bộ thiết kế độ bền:

- Không xác minh nội dung đúng nghiệp vụ.
- Không sửa record đã ghi dở trước đó.
- Không tạo giao dịch nhiều tệp.
- Không ngăn hai writer ghi đè dữ liệu của nhau.
- Không bảo đảm rename đã bền vững nếu metadata thư mục chưa được đồng bộ.
- Không bảo đảm server của network file system đã lưu dữ liệu lên phương tiện bền vững theo cách ứng dụng mong đợi.
- Không bảo vệ khỏi lỗi thiết bị hoặc controller nói dối về trạng thái flush.
- Không thay thế backup hoặc bản sao độc lập.

Nếu thiết bị có cache ghi không được bảo vệ khi mất điện, hoặc firmware không tuân thủ lệnh flush, phần mềm có thể không đạt mức durability kỳ vọng. Cần xét loại ổ đĩa, cấu hình cache, controller, filesystem và nền tảng triển khai.

## 15. Xử lý lỗi khi flush, force hoặc close

Mọi bước ghi và đồng bộ đều có thể ném IOException. Không nên chỉ log rồi trả về thành công.

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND)) {

    ByteBuffer buffer = ByteBuffer.wrap(recordBytes);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("Không thể tiếp tục ghi record");
        }
    }

    channel.force(true);
}
// Chỉ báo commit sau khi khối try kết thúc bình thường.
~~~

Nếu write hoặc force thất bại:

- Không xác nhận record đã đạt mốc durability yêu cầu.
- Ghi nhận đường dẫn, thao tác và nguyên nhân lỗi.
- Xác định tệp có thể chứa record dở dang hay không.
- Giữ bản backup hoặc bản snapshot trước đó.
- Khi khởi động, xác minh cấu trúc và checksum trước khi tiếp tục append.

Nếu close ném lỗi, try-with-resources sẽ truyền lỗi ra ngoài hoặc gắn nó thành suppressed exception nếu thân try đã có lỗi chính. Hãy giữ thông tin suppressed khi ghi log và chẩn đoán.

Không nên tự động thử lại một thao tác append mà không biết lần ghi trước đã ghi được bao nhiêu byte. Nếu thử lại toàn bộ record, có thể tạo bản ghi trùng. Cần có ID/idempotency key hoặc quy tắc phục hồi để xác định record đã được commit chưa.

## 16. Kiểm thử visibility và durability

Kiểm thử thông thường có thể xác minh một phần hành vi, nhưng không thể chứng minh đầy đủ khả năng sống sót sau mất điện.

Các nhóm kiểm thử nên có:

| Kiểm thử | Điều cần xác minh |
| --- | --- |
| Ghi rồi đọc trong cùng tiến trình | Reader thấy dữ liệu sau flush/close theo giao thức |
| Hai luồng đọc/ghi | Không thấy trạng thái trung gian ngoài hợp đồng |
| Hai tiến trình cùng máy | Khóa và giao thức công bố hoạt động |
| Reader mở trước atomic move | Hiểu reader giữ file handle cũ như thế nào |
| Reader mở sau atomic move | Nhìn thấy phiên bản đã công bố |
| Kill tiến trình trong lúc ghi temp | Bản đích cũ còn đọc được; temp dở dang được nhận diện |
| Lỗi force | Caller không nhận kết quả commit thành công |
| Atomic move không hỗ trợ | Ứng dụng báo lỗi nếu yêu cầu atomicity là bắt buộc |
| Tệp hoặc thư mục trên filesystem khác | Hành vi force/move được xác minh trên provider thực tế |
| Khôi phục sau reboot hoặc crash mô phỏng | Dữ liệu và metadata được kiểm tra sau khi hệ thống khởi động lại |

Runtime.halt() hoặc kill tiến trình chỉ mô phỏng việc tiến trình dừng; nó không mô phỏng mất điện vì kernel và page cache vẫn hoạt động. Muốn kiểm tra power-loss durability cần môi trường thử nghiệm có khả năng reset VM/thiết bị hoặc fault injection phù hợp. Không thực hiện thử nghiệm gây mất điện trên máy hoặc dữ liệu production.

Nên đo thêm:

- Độ trễ write, flush và force riêng biệt.
- Throughput khi force mỗi record so với force theo batch.
- Kích thước batch và cửa sổ mất dữ liệu.
- Tỷ lệ lỗi I/O, lỗi hết dung lượng và lỗi đồng bộ.
- Thời gian phục hồi và số record phải loại bỏ sau crash.

## 17. Ví dụ thiết kế hợp đồng commit cho repository

Một repository có thể định nghĩa rõ phương thức ghi trả về thành công khi nào:

~~~java
interface SnapshotRepository {
    // Khi trả về bình thường, snapshot đã được ghi và yêu cầu force hoàn tất.
    // Mức bền vững thực tế phụ thuộc provider và thiết bị.
    void save(Snapshot snapshot) throws IOException;
}
~~~

Hợp đồng nên trả lời:

- Khi nào dữ liệu được coi là đã commit?
- Reader khác có thể nhìn thấy bản mới từ thời điểm nào?
- Có dùng temp và atomic move không?
- Có force nội dung trước khi publish không?
- Có đồng bộ thư mục sau publish không, và nền tảng nào hỗ trợ?
- Nếu save ném lỗi, đích cũ có còn được bảo toàn không?
- Caller có thể retry an toàn không?
- Làm thế nào nhận diện snapshot hoàn chỉnh khi khởi động?

Tên phương thức save() hoặc việc nó trả về không tự mô tả mức durability. Hợp đồng API và tài liệu vận hành phải nêu rõ mức bảo đảm mà caller có thể dựa vào.

## 18. Checklist thiết kế

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã phân biệt visibility và durability chưa? | Có mốc nhìn thấy và mốc commit riêng |
| Buffer Java được xử lý thế nào? | Flush trước khi cần reader quan sát hoặc trước sync |
| Có cần force không? | Chọn force(false), force(true) hoặc sync theo yêu cầu |
| Có cập nhật nhiều tệp không? | Có journal, manifest hoặc giao thức commit |
| Reader có thể thấy tệp đang ghi dở không? | Có temp + publish hoặc record framing |
| Có dùng atomic move không? | Provider và hành vi target đã được kiểm thử |
| Có cần đồng bộ thư mục không? | Đã xác định cơ chế nền tảng và giới hạn portability |
| Có nhiều writer không? | Có khóa hoặc một writer duy nhất |
| Append có thể bị ghi một phần không? | Có length, checksum và phục hồi đuôi log |
| Retry có tạo record trùng không? | Có ID hoặc quy tắc idempotency |
| Đã thử lỗi force/close chưa? | Không báo thành công khi đồng bộ thất bại |
| Đã kiểm thử sau crash/reboot chưa? | Có bài thử trên môi trường tương ứng |
| Thiết bị có đáp ứng yêu cầu durability không? | Đã xác minh filesystem, controller và cache |

Một ứng dụng lưu trữ tệp bền vững cần biết chính xác khi nào dữ liệu chỉ mới được ghi vào buffer, khi nào reader có thể quan sát nó và khi nào ứng dụng có thể xác nhận commit theo chính sách đã chọn. Khi tách rõ visibility, atomicity và durability, kết hợp flush, force, khóa, công bố nguyên tử và kiểm thử sự cố, hệ thống sẽ có hành vi dễ dự đoán hơn khi tiến trình hoặc máy gặp lỗi.
