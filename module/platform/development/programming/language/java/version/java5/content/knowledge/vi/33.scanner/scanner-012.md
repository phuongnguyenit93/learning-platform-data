# Khả năng chặn khi chờ dữ liệu

## 1. Scanner có thể chờ nguồn cung cấp thêm dữ liệu

`Scanner` là công cụ đọc văn bản theo token hoặc theo dòng. Khi nguồn là chuỗi đã có sẵn trong bộ nhớ, các thao tác đọc thường hoàn tất ngay. Nhưng khi nguồn là `System.in`, pipe, socket, `InputStream` hoặc một `Readable` có khả năng chờ dữ liệu, thao tác đọc có thể **chặn (block)** cho tới khi Scanner có đủ thông tin để trả kết quả.

Điểm quan trọng là Scanner không chỉ chờ byte hoặc ký tự xuất hiện. Nó còn phải xác định ranh giới token hoặc dòng theo delimiter hiện tại. Ví dụ, nguồn đã gửi ký tự `42` nhưng chưa gửi dấu cách, newline hoặc EOF; Scanner có thể tiếp tục chờ vì token số vẫn có khả năng được nối dài.

Khả năng chặn này là hành vi cần hiểu khi đọc console, pipe hoặc luồng sống. Nó không phải lỗi của Scanner. Tuy nhiên, Scanner không cung cấp API đọc không chặn hay timeout riêng cho từng lần `next()`/`hasNext()`. Ứng dụng cần thiết kế framing, timeout và chính sách hủy ở tầng nguồn dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt nguồn đã hoàn tất với nguồn tạm thời chưa cung cấp đủ dữ liệu.
- Giải thích vì sao `hasNext()` cũng có thể block.
- Nhận biết delimiter và line boundary ảnh hưởng thời điểm token/dòng hoàn tất.
- Phân biệt chờ dữ liệu với EOF.
- Hiểu giới hạn timeout và interrupt của Scanner.
- Chọn cách đọc phù hợp cho console, file, pipe và socket.

## 2. Blocking nghĩa là gì?

Một thao tác block khi thread gọi nó phải chờ một điều kiện bên ngoài trước khi tiếp tục. Với Scanner, điều kiện đó thường là nguồn cung cấp thêm ký tự, một token trở nên hoàn chỉnh, một dòng kết thúc hoặc nguồn báo EOF.

Ví dụ đơn giản:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Enter command: ");
String command = scanner.nextLine(); // Có thể chờ người dùng nhập và nhấn Enter

System.out.println("Command: " + command);
```

Trên terminal thông thường, `nextLine()` thường chờ người dùng nhập xong dòng và nhấn Enter. Hành vi nhập liệu thực tế còn phụ thuộc terminal và cách hệ điều hành cung cấp dữ liệu cho `System.in`.

Một thread đang block không thực hiện tiếp các câu lệnh phía sau lời gọi đọc cho tới khi thao tác trả về hoặc ném lỗi. Nếu thread đó là worker duy nhất của một luồng xử lý, các công việc phụ thuộc vào worker cũng phải chờ.

## 3. Vì sao hasNext() cũng có thể block?

Tên `hasNext()` dễ khiến người đọc nghĩ đây là phép kiểm tra tức thời. Thực tế, để trả lời có token tiếp theo hay không, Scanner có thể cần đọc thêm dữ liệu từ nguồn.

Hợp đồng của Scanner cho biết cả phương thức kiểm tra như `hasNext()` và phương thức lấy dữ liệu như `next()` đều có thể block. Việc `hasNext()` có block hay không không quyết định `next()` có block hay không; mỗi lời gọi có thể cần đọc thêm tùy trạng thái bộ đệm và nguồn.

Các phương thức có thể chờ thêm dữ liệu gồm:

- `hasNext()` và `next()`.
- `hasNextInt()`, `nextInt()` và các cặp kiểm tra/đọc kiểu khác.
- `hasNextLine()` và `nextLine()`.
- Các phương thức kiểm tra hoặc tìm token theo `Pattern`.

Vì vậy, đoạn mã:

```java
while (scanner.hasNext()) {
    process(scanner.next());
}
```

không phải vòng lặp polling không chặn. Trên nguồn sống, `hasNext()` có thể chờ cho đến khi token tiếp theo hoàn chỉnh hoặc nguồn kết thúc.

## 4. Ranh giới token quyết định lúc Scanner trả về

Scanner cần xác định token kết thúc ở đâu. Ranh giới đó được quyết định bởi delimiter đang dùng. Với delimiter mặc định, whitespace thường kết thúc token.

Ví dụ, giả sử nguồn đang cung cấp từng phần:

| Dữ liệu đã tới | Trạng thái có thể xảy ra |
| --- | --- |
| Chưa có ký tự | Scanner phải chờ dữ liệu |
| `42` nhưng nguồn vẫn mở, chưa có delimiter | Scanner có thể tiếp tục chờ vì token có thể còn dài hơn |
| `42 ` | Whitespace hoàn tất token `42` |
| `42` rồi nguồn báo EOF | EOF hoàn tất token cuối |
| `4x ` | Token đã hoàn tất nhưng không chuyển đổi được thành số nguyên |

Nếu delimiter được đổi thành dấu phẩy, token `42` có thể chưa hoàn tất cho tới khi Scanner nhận dấu phẩy hoặc EOF. Với delimiter `\\s+`, Scanner chờ whitespace tương ứng hoặc EOF.

### 4.1. hasNextInt() có thể chờ delimiter

Ví dụ minh họa với pipe ký tự. Producer ghi `42`, flush, chờ một chút rồi mới ghi newline. Consumer gọi `hasNextInt()` trên Scanner:

```java
import java.io.IOException;
import java.io.PipedReader;
import java.io.PipedWriter;
import java.util.Scanner;

public class ScannerBlockingDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        final PipedReader reader = new PipedReader();
        final PipedWriter writer = new PipedWriter(reader);
        final Scanner scanner = new Scanner(reader);

        Thread producer = new Thread(new Runnable() {
            public void run() {
                try {
                    writer.write("42");
                    writer.flush();

                    // Minh họa khoảng thời gian token chưa có delimiter.
                    Thread.sleep(500L);

                    writer.write(10); // newline
                    writer.flush();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } catch (IOException ex) {
                    throw new RuntimeException(ex);
                } finally {
                    try {
                        writer.close();
                    } catch (IOException ignored) {
                    }
                }
            }
        }, "input-producer");

        producer.start();

        try {
            System.out.println("Waiting for integer token...");
            if (scanner.hasNextInt()) {
                System.out.println("Value: " + scanner.nextInt());
            }
            producer.join();
        } finally {
            scanner.close();
        }
    }
}
```

Producer đã ghi hai ký tự `42`, nhưng chưa gửi delimiter. Consumer có thể tiếp tục block trong `hasNextInt()` cho tới khi newline được ghi. Khi newline đến, token đã hoàn chỉnh và Scanner có thể xác định nó là số nguyên.

Khoảng chờ 500 ms chỉ nhằm làm rõ hiện tượng trong ví dụ. Ứng dụng không nên dựa vào `sleep()` để đồng bộ dữ liệu thực tế; producer và consumer cần giao thức truyền dữ liệu rõ ràng.

### 4.2. Token cuối cùng có thể được hoàn tất bởi EOF

Nếu nguồn kết thúc ngay sau `42`, Scanner có thể coi EOF là ranh giới kết thúc token cuối. Vì vậy, một nguồn file đã hoàn tất thường không cần thêm dấu cách ở cuối file để đọc token cuối cùng.

Ngược lại, pipe hoặc socket vẫn mở không báo EOF chỉ vì hiện tại chưa có byte mới. Nếu writer giữ nguồn mở và chưa gửi delimiter, Scanner có thể tiếp tục chờ.

## 5. Ranh giới dòng và nextLine()

`nextLine()` đọc phần còn lại của dòng hiện tại. Khi nguồn chưa gửi line separator và chưa báo EOF, lời gọi có thể block.

Ví dụ:

```java
Scanner scanner = new Scanner(System.in);
System.out.print("Enter a message: ");
String message = scanner.nextLine();
```

Ứng dụng thường chỉ nhận được kết quả sau khi người dùng kết thúc dòng bằng Enter hoặc nguồn kết thúc. `hasNextLine()` cũng có thể chờ; nó không phải phép kiểm tra tức thời xem hiện tại đã có ký tự trong buffer hay chưa.

Với dữ liệu đến từ socket hoặc pipe, cần xác định giao thức dùng newline làm ranh giới thông điệp hay dùng một framing khác. Nếu producer không bao giờ gửi newline và cũng không đóng nguồn, `nextLine()` có thể chờ vô hạn.

## 6. Nguồn dữ liệu và khả năng block

| Nguồn | Hành vi chờ thường gặp | Điểm cần chú ý |
| --- | --- | --- |
| `String` | Không chờ I/O bên ngoài | Nội dung đã có sẵn và có điểm kết thúc |
| `StringReader` | Thông thường không chờ nguồn bên ngoài | Dữ liệu ký tự nằm trong bộ nhớ |
| `File` / `Path` | Có thể chờ thao tác đọc hệ thống tệp | Tốc độ và độ trễ phụ thuộc thiết bị, filesystem và cache |
| `System.in` | Có thể chờ người dùng hoặc pipe cung cấp dữ liệu | Không đóng tùy tiện nếu còn thành phần khác sử dụng |
| `PipedReader` / `PipedInputStream` | Chờ producer ghi thêm dữ liệu | Nếu producer không ghi delimiter hoặc không đóng, consumer có thể chờ |
| Socket input stream | Chờ dữ liệu mạng | Cần timeout và framing ở tầng socket/giao thức |
| `Readable` tùy chỉnh | Phụ thuộc implementation | Constructor Scanner không biến nguồn blocking thành non-blocking |

Một nguồn đã có một phần dữ liệu vẫn có thể khiến Scanner chờ. Việc có byte/ký tự trong buffer chưa chắc đủ để hoàn thành token hoặc dòng.

## 7. Phân biệt chưa có dữ liệu với EOF

Với nguồn blocking, Scanner thường chờ cho tới khi có đủ dữ liệu hoặc biết rằng nguồn đã kết thúc. Nó không cung cấp kết quả riêng có nghĩa là “hiện chưa có dữ liệu, hãy thử lại sau”.

Phân biệt ba tình huống:

1. **Token/dòng đã hoàn chỉnh:** Scanner có thể trả kết quả.
2. **Nguồn còn mở nhưng chưa đủ dữ liệu:** Scanner có thể tiếp tục block.
3. **Nguồn đã kết thúc (EOF):** Scanner biết không còn dữ liệu mới; token cuối có thể được hoàn tất hoặc thao tác kiểm tra trả về false.

Ví dụ kiểm tra EOF:

```java
while (scanner.hasNext()) {
    String token = scanner.next();
    process(token);
}

// Khi vòng lặp kết thúc bình thường, Scanner đã xác định không còn token.
```

Trên file hữu hạn, vòng lặp này thường chạy đến EOF. Trên socket hoặc pipe còn mở, vòng lặp có thể chờ lâu ở `hasNext()` sau token cuối hiện tại vì nguồn chưa báo kết thúc.

Không dùng `InputStream.available()` để suy luận Scanner chắc chắn sẽ không block. Giá trị này chỉ ước lượng số byte có thể đọc mà không block từ một số loại stream; nó không xác định token đã hoàn chỉnh, không thay thế delimiter và không phải cơ chế readiness tổng quát cho mọi nguồn.

## 8. Scanner không có timeout riêng cho thao tác đọc

Các constructor và phương thức đọc của Scanner không nhận timeout cho từng lần `next()` hoặc `hasNext()`. Nếu nguồn không gửi đủ dữ liệu và không kết thúc, thread có thể chờ vô thời hạn.

Timeout phải được thiết lập ở tầng nguồn hoặc giao thức. Ví dụ, socket có thể cấu hình `setSoTimeout()` để giới hạn thời gian chờ một lần đọc:

```java
import java.io.IOException;
import java.net.Socket;
import java.util.Scanner;

public class SocketScannerExample {
    public static void readLines(String host, int port)
            throws IOException {
        Socket socket = new Socket(host, port);
        Scanner scanner = null;
        try {
            socket.setSoTimeout(3000);
            scanner = new Scanner(socket.getInputStream(), "UTF-8");
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }

            IOException failure = scanner.ioException();
            if (failure != null) {
                // Có thể là SocketTimeoutException hoặc lỗi I/O khác.
                throw failure;
            }
        } finally {
            if (scanner != null) {
                scanner.close(); // Đóng nguồn đọc gắn với socket.
            } else {
                socket.close();
            }
        }
    }
}
```

Đây là ví dụ về nơi đặt timeout, không phải một vòng đọc có thể tiếp tục vô hạn sau mỗi lần hết thời gian. `setSoTimeout()` giới hạn thời gian của một lần đọc socket bị block, không phải deadline tổng cho toàn bộ message. Khi IOException phát sinh từ nguồn, Scanner lưu exception gần nhất và xem đầu vào như đã kết thúc; có thể lấy exception bằng `ioException()`. Do đó, nếu cần coi timeout là trạng thái tạm thời rồi tiếp tục đọc socket, không nên dùng Scanner làm lớp đọc chính. Hãy đọc trực tiếp từ socket và tự quản lý timeout, framing cùng việc thử lại.

Đóng Scanner trong ví dụ cũng đóng nguồn đọc gắn với socket. Nếu việc tạo Scanner thất bại, khối finally đóng socket trực tiếp. Cách này giữ một nơi chịu trách nhiệm đóng tài nguyên trong mỗi nhánh.

## 9. Interrupt và hủy thao tác đang chờ

Không nên giả định `Thread.interrupt()` luôn làm một lời gọi Scanner đang block trở về ngay. Khả năng phản hồi interrupt phụ thuộc loại nguồn và thao tác I/O bên dưới. Nhiều InputStream truyền thống không có hợp đồng hủy đọc bằng interrupt.

`Future.cancel(true)` cũng chủ yếu yêu cầu interrupt thread thực thi task. Nó không bảo đảm một thao tác đọc từ nguồn không hỗ trợ interrupt sẽ kết thúc. Nếu cần hủy, ứng dụng phải có cơ chế điều khiển nguồn, chẳng hạn:

- Đóng socket hoặc stream do tác vụ sở hữu.
- Dùng timeout ở tầng socket hoặc API I/O.
- Dùng channel có hợp đồng interruptible phù hợp.
- Quản lý quyền sở hữu và trạng thái đóng nguồn rõ ràng.

Đóng nguồn từ một thread khác có thể làm một số thao tác đọc đang chờ kết thúc, nhưng kết quả phụ thuộc implementation của nguồn. Không dựa vào hành vi này nếu API nguồn không cam kết. Cũng không nên để nhiều thread đồng thời gọi các phương thức trên cùng Scanner vì Scanner không an toàn cho truy cập đồng thời nếu không có đồng bộ bên ngoài.

## 10. Blocking không giống non-blocking polling

Một số hiểu nhầm thường gặp:

| Cách hiểu sai | Hành vi thực tế |
| --- | --- |
| `hasNext()` chỉ kiểm tra buffer hiện tại | Nó có thể đọc thêm và block để xác định token |
| `hasNextLine()` trả false nếu chưa có dòng ngay lúc này | Nó có thể chờ line separator hoặc EOF |
| `nextInt()` trả lỗi ngay khi mới nhận vài ký tự | Nó có thể chờ token hoàn chỉnh trước khi chuyển đổi |
| `while (scanner.hasNext())` là polling | Đây thường là vòng đọc blocking |
| Không có dữ liệu hiện tại nghĩa là EOF | Nguồn mở có thể chỉ đang tạm thời chưa gửi thêm dữ liệu |
| `Thread.interrupt()` luôn hủy Scanner | Nguồn I/O có thể không phản hồi interrupt |
| Dùng virtual thread sẽ biến Scanner thành non-blocking | Virtual thread thay đổi chi phí chờ, không thay đổi semantics chờ dữ liệu |

Nếu cần kiểm tra readiness mà không block, cần API nguồn có semantics non-blocking như NIO `Selector` với channel phù hợp. Scanner không được thiết kế cho mô hình đó.

## 11. Chọn cách đọc theo yêu cầu ứng dụng

| Nhu cầu | Cách tiếp cận phù hợp |
| --- | --- |
| Đọc console theo dòng | Scanner hoặc BufferedReader; chấp nhận chờ người dùng |
| Đọc file văn bản hữu hạn | Scanner khi cần token/regex; BufferedReader khi xử lý từng dòng |
| Đọc pipe có producer rõ ràng | Scanner nếu framing token/dòng ổn định và producer sẽ gửi delimiter/EOF |
| Đọc socket có timeout và retry | Quản lý socket/InputStream trực tiếp; parse framing ở tầng giao thức |
| Đọc channel non-blocking | NIO channel và Selector; không dùng Scanner để polling |
| Xử lý nhiều tác vụ blocking đồng thời | Có thể cân nhắc virtual thread từ Java 21, nhưng vẫn thiết kế timeout và hủy I/O |

BufferedReader cũng có thể block ở `read()` hoặc `readLine()`; đổi Scanner thành BufferedReader không tự làm thao tác đọc trở thành non-blocking. Lựa chọn phụ thuộc nhu cầu tokenization, hiệu năng và cách kiểm soát nguồn.

### 11.1. Virtual thread không loại bỏ nhu cầu timeout

Java 21 bổ sung virtual thread để mô hình blocking thread-per-task có thể phục vụ nhiều tác vụ đồng thời với chi phí thread thấp hơn trong các trường hợp phù hợp. Một virtual thread đang chờ Scanner vẫn đang chờ dữ liệu; nó chỉ giúp việc chờ đó ít chiếm tài nguyên platform thread hơn trong các thao tác blocking được runtime hỗ trợ.

Virtual thread không tự:

- Tạo delimiter hoặc framing cho giao thức.
- Biến một socket không có timeout thành socket có timeout.
- Giới hạn thời gian chờ nghiệp vụ.
- Bảo đảm `Future.cancel(true)` đóng được mọi nguồn.

Vẫn cần timeout, cancellation policy và ownership cho nguồn I/O.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `hasNext()` không block | Thread có thể dừng tại bước kiểm tra token | Xem Scanner là API đọc blocking trên nguồn blocking |
| Producer gửi token nhưng không gửi delimiter/EOF | Consumer có thể chờ token hoàn chỉnh | Định nghĩa framing và gửi separator rõ ràng |
| Dùng `nextLine()` với nguồn không bao giờ gửi newline | Lời gọi có thể chờ vô hạn | Quy định line terminator hoặc dùng framing khác |
| Nhầm nguồn đang im lặng với EOF | Kết thúc xử lý quá sớm hoặc chờ sai cách | Phân biệt nguồn còn mở và nguồn đã kết thúc |
| Dùng `available()` để quyết định có thể gọi Scanner an toàn | Không chứng minh token/dòng đã hoàn chỉnh | Dùng API readiness phù hợp với loại nguồn |
| Mong Scanner cung cấp timeout riêng | Không có timeout trên từng thao tác Scanner | Đặt timeout ở socket/channel hoặc tầng giao thức |
| Mong interrupt luôn hủy I/O | Nguồn có thể không phản hồi interrupt | Đóng nguồn hoặc dùng API I/O có cancellation phù hợp |
| Dùng `Future.cancel(true)` như bảo đảm đóng socket | Interrupt không nhất thiết hủy read | Quản lý socket và đóng nó theo chính sách hủy |
| Dùng Scanner trong mô hình NIO non-blocking | Scanner có thể chờ và không cung cấp readiness API | Dùng Selector và channel phù hợp |
| Nhiều thread cùng đọc một Scanner | Tranh chấp vị trí đọc và trạng thái nội bộ | Một owner đọc; chuyển dữ liệu qua queue nếu cần |

## 13. Bài tập tự kiểm tra

1. Vì sao `hasNext()` có thể block dù tên phương thức có vẻ chỉ kiểm tra?
2. Nguồn đã ghi `42` nhưng chưa gửi delimiter và vẫn mở. Vì sao `hasNextInt()` có thể chưa trả về?
3. Điều gì thay đổi nếu producer gửi newline hoặc đóng nguồn sau `42`?
4. So sánh điều kiện hoàn tất token với điều kiện hoàn tất dòng của `nextLine()`.
5. Vì sao một vòng `while (scanner.hasNext())` trên socket không phải vòng polling không chặn?
6. Phân biệt EOF với trạng thái socket còn mở nhưng chưa nhận thêm dữ liệu.
7. Scanner có timeout riêng cho `nextLine()` không? Nếu cần timeout socket, đặt ở đâu?
8. Khi socket timeout phát sinh IOException, Scanner xử lý lỗi nguồn như thế nào và lấy lỗi qua API nào?
9. Vì sao `Future.cancel(true)` không bảo đảm mọi thao tác Scanner đang chờ đều dừng?
10. Khi nào nên dùng NIO Selector thay Scanner?
11. Virtual thread giúp gì khi có nhiều tác vụ blocking, và những vấn đề nào vẫn cần giải quyết?
12. Thiết kế framing cho một pipe truyền nhiều message: chọn newline hay delimiter riêng, và làm thế nào báo EOF?

## 14. Nguyên tắc áp dụng trong Java hiện đại

- Xem Scanner là API đọc có thể block khi nguồn cần cung cấp thêm dữ liệu.
- Không coi `hasNext()` hoặc `hasNextLine()` là phép kiểm tra non-blocking.
- Thiết kế delimiter hoặc line framing để token/message có điểm kết thúc rõ ràng.
- Phân biệt token chưa hoàn chỉnh, nguồn tạm thời chưa có dữ liệu và EOF.
- Không dùng `InputStream.available()` để suy ra Scanner sẽ không block.
- Scanner không có timeout riêng; đặt timeout ở nguồn hoặc tầng giao thức.
- Kiểm tra `ioException()` khi nguồn có thể phát sinh lỗi I/O hoặc timeout.
- Thiết kế cancellation dựa trên khả năng thực tế của nguồn; interrupt không bảo đảm hủy mọi I/O.
- Chỉ một thành phần sở hữu Scanner và nguồn đọc; không truy cập đồng thời nếu thiếu đồng bộ.
- Dùng NIO Selector cho yêu cầu non-blocking; virtual thread Java 21+ hỗ trợ mô hình blocking ở quy mô lớn nhưng không thay thế timeout và framing.

## Tài liệu tham khảo

- [Java SE 25 API – Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — blocking behavior của token/line operations, delimiter, `ioException()` và quản lý nguồn.
- [Java SE 25 API – InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html) — hợp đồng đọc byte và trạng thái EOF.
- [Java SE 25 API – Socket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/Socket.html) — `setSoTimeout()` và timeout khi đọc socket.
- [Java SE 25 API – Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — yêu cầu hủy tác vụ và giới hạn của cancellation.
- [Java SE 25 API – Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html) — multiplexing cho channel non-blocking.
- [Java SE 25 API – Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html) — platform thread, virtual thread và interrupt.
