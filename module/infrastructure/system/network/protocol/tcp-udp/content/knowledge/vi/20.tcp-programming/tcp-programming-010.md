# Socket, ServerSocket và SocketChannel trong Java

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt vai trò của `Socket`, `ServerSocket`, `SocketChannel` và `ServerSocketChannel` trong Java.
- Xây dựng TCP client/server cơ bản bằng `java.net`.
- Đọc và ghi dữ liệu theo mô hình byte stream, xử lý đúng EOF, timeout và đóng kết nối.
- Thiết kế framing ở tầng ứng dụng để xác định ranh giới thông điệp trên TCP.
- Dùng `ByteBuffer` và `SocketChannel` để đọc/ghi dữ liệu theo mô hình Java NIO.
- Giải thích blocking I/O, non-blocking I/O và vai trò của `Selector`.
- Tránh các lỗi phổ biến như giả định một lần `read()` nhận đủ dữ liệu, bỏ qua partial write hoặc tạo quá nhiều thread.
- Chẩn đoán socket bằng công cụ Java, hệ điều hành và Wireshark.

## 1. Bản đồ API TCP trong Java

Java cung cấp hai nhóm API thường gặp để lập trình TCP:

- **Classic I/O (`java.net`):** `Socket` đại diện endpoint TCP phía client hoặc một kết nối đã được server chấp nhận; `ServerSocket` lắng nghe và chấp nhận kết nối đến. Dữ liệu được đọc/ghi qua `InputStream` và `OutputStream`.
- **NIO (`java.nio.channels`):** `SocketChannel` đọc/ghi byte qua `ByteBuffer`; `ServerSocketChannel` lắng nghe và chấp nhận kết nối; `Selector` cho phép một thread theo dõi nhiều channel non-blocking.

| Lớp | Vai trò | Cách dùng thường gặp |
|---|---|---|
| `Socket` | Một endpoint TCP đã kết nối | Client gọi `connect()`; server nhận object này từ `ServerSocket.accept()`. |
| `ServerSocket` | Socket lắng nghe kết nối TCP | `bind()` vào địa chỉ/cổng, sau đó gọi `accept()`. |
| `SocketChannel` | Channel TCP có thể blocking hoặc non-blocking | `read()`/`write()` với `ByteBuffer`; có thể đăng ký với `Selector`. |
| `ServerSocketChannel` | Channel lắng nghe TCP | `bind()`, `accept()`, có thể đăng ký `OP_ACCEPT`. |
| `Selector` | Bộ ghép sự kiện cho các channel non-blocking | Theo dõi `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`. |

Các API này đều sử dụng TCP. Chọn `Socket` hay `SocketChannel` không làm thay đổi TCP thành giao thức khác; sự khác nhau chủ yếu nằm ở mô hình I/O, cách tổ chức concurrency và cách quản lý buffer.

~~~mermaid
flowchart TD
    A[Ứng dụng Java] --> B{Mô hình I/O}
    B --> C[Classic I/O: java.net]
    B --> D[NIO: java.nio.channels]
    C --> E[ServerSocket / Socket]
    E --> F[InputStream / OutputStream]
    D --> G[ServerSocketChannel / SocketChannel]
    G --> H[ByteBuffer]
    G --> I[Selector khi non-blocking]
    F --> J[TCP byte stream]
    H --> J
    I --> J
~~~

## 2. TCP server với `ServerSocket`

Một TCP server thường thực hiện các bước:

1. Tạo `ServerSocket`.
2. Bind vào địa chỉ và cổng cục bộ.
3. Gọi `accept()` để chờ kết nối mới.
4. Nhận `Socket` đại diện cho kết nối đã được chấp nhận.
5. Đọc/ghi dữ liệu qua stream của socket.
6. Đóng socket kết nối khi hoàn tất; đóng `ServerSocket` khi server dừng.

Ví dụ dưới đây là server echo dùng giao thức length-prefix: client gửi độ dài 4 byte rồi gửi payload. Server đọc đủ frame và trả lại cùng cấu trúc.

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;

public class EchoServer {
    private static final int PORT = 8080;
    private static final int MAX_FRAME = 1024 * 1024;

    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(PORT)) {
            System.out.println("Listening on " + server.getLocalSocketAddress());

            while (true) {
                try (Socket client = server.accept()) {
                    client.setSoTimeout(10_000);
                    System.out.println("Accepted " + client.getRemoteSocketAddress());

                    DataInputStream in = new DataInputStream(client.getInputStream());
                    DataOutputStream out = new DataOutputStream(client.getOutputStream());

                    while (true) {
                        // EOF before the first header byte means a clean end;
                        // EOF while reading the remaining bytes is a truncated header.
                        int firstByte = in.read();
                        if (firstByte == -1) {
                            break;
                        }
                        int length = (firstByte << 24)
                            | (in.readUnsignedByte() << 16)
                            | (in.readUnsignedByte() << 8)
                            | in.readUnsignedByte();

                        if (length < 0 || length > MAX_FRAME) {
                            throw new IOException("Invalid frame length: " + length);
                        }

                        byte[] payload = new byte[length];
                        in.readFully(payload);

                        out.writeInt(payload.length);
                        out.write(payload);
                        out.flush();
                    }
                } catch (IOException clientError) {
                    System.err.println("Client session failed: " + clientError);
                }
            }
        }
    }
}
~~~

Đây là server minh họa xử lý tuần tự: trong khi đang phục vụ một client, vòng lặp chưa gọi `accept()` để phục vụ client tiếp theo. Server thực tế thường chuyển từng `Socket` sang worker hoặc executor có giới hạn để nhiều client có thể được xử lý đồng thời. Không nên tạo thread mới vô hạn cho mọi kết nối mà không có giới hạn tài nguyên.

`ServerSocket.accept()` ở chế độ blocking sẽ chờ cho đến khi có kết nối hoặc xảy ra lỗi/timeout đã cấu hình. `ServerSocket` có thể bind vào một địa chỉ cụ thể hoặc wildcard; việc chọn địa chỉ cần phù hợp với interface và chính sách mạng của máy.

## 3. TCP client với `Socket`

Client tạo `Socket`, kết nối đến server và dùng stream để trao đổi dữ liệu. Có thể chỉ định timeout cho thao tác thiết lập kết nối bằng `connect(SocketAddress, timeoutMillis)`. `setSoTimeout()` đặt timeout cho thao tác đọc từ `InputStream`.

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class EchoClient {
    public static void main(String[] args) throws IOException {
        byte[] payload = "Xin chao TCP".getBytes(StandardCharsets.UTF_8);

        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", 8080), 3_000);
            socket.setSoTimeout(5_000);

            DataOutputStream out = new DataOutputStream(socket.getOutputStream());
            DataInputStream in = new DataInputStream(socket.getInputStream());

            out.writeInt(payload.length);
            out.write(payload);
            out.flush();

            int responseLength = in.readInt();
            if (responseLength < 0 || responseLength > 1024 * 1024) {
                throw new IOException("Invalid response length: " + responseLength);
            }

            byte[] response = new byte[responseLength];
            in.readFully(response);
            System.out.println(new String(response, StandardCharsets.UTF_8));
        }
    }
}
~~~

`127.0.0.1` là loopback, nên ví dụ client kết nối đến server chạy trên cùng máy. Khi kết nối qua mạng, thay địa chỉ bằng hostname/IP có thể truy cập. Hai phía phải thống nhất framing, encoding và giới hạn kích thước frame.

## 4. TCP là byte stream: phải tự định nghĩa framing

TCP không giữ ranh giới của mỗi lần `write()`. Nếu client gọi `write()` ba lần, server có thể nhận dữ liệu trong một lần đọc, nhiều lần đọc hoặc các phần có kích thước khác nhau. Ngược lại, một lần `read()` cũng có thể trả về ít byte hơn số byte ứng dụng yêu cầu.

Vì vậy, ứng dụng cần quy ước cách phân định thông điệp (framing). Các kiểu phổ biến:

| Kiểu framing | Cách hoạt động | Lưu ý |
|---|---|---|
| Fixed-length | Mỗi frame có độ dài cố định | Đơn giản nhưng có thể lãng phí chỗ hoặc khó mở rộng. |
| Length-prefix | Header cho biết số byte payload tiếp theo | Phải kiểm tra length và giới hạn bộ nhớ trước khi cấp phát. |
| Delimiter | Kết thúc frame bằng ký tự/chuỗi phân cách | Phải escape delimiter nếu nó có thể xuất hiện trong dữ liệu. |
| Close-delimited | EOF/đóng chiều gửi biểu thị hết dữ liệu | Không phù hợp khi cần nhiều thông điệp trên cùng kết nối. |

Trong ví dụ trên, `writeInt(length)` gửi một số nguyên 4 byte theo big-endian, sau đó gửi đúng số byte payload. `readInt()` đọc đủ 4 byte hoặc báo EOF; `readFully()` tiếp tục đọc cho đến khi đủ payload hoặc kết thúc luồng bất thường.

Không dùng `InputStream.available()` để xác định kích thước toàn bộ thông điệp. Giá trị này chỉ là số byte có thể đọc ngay mà không bị block, không phải độ dài frame hay tổng byte còn lại trên kết nối.

### Giới hạn kích thước frame

Không tin cậy length do peer gửi. Trước khi tạo mảng hoặc cấp phát buffer, kiểm tra:

- Length không âm.
- Length không vượt giới hạn giao thức.
- Tổng kích thước header + payload không gây overflow khi tính toán.
- Có timeout hoặc chính sách xử lý nếu peer gửi header nhưng không gửi đủ payload.

Giới hạn frame giúp tránh cấp phát bộ nhớ quá lớn hoặc giữ socket vô hạn khi peer gửi dữ liệu không đầy đủ.

## 5. Đọc/ghi bằng `InputStream` và `OutputStream`

Với classic I/O:

- `InputStream.read()` trả về byte đọc được hoặc `-1` khi peer đã đóng chiều gửi và không còn dữ liệu.
- `InputStream.read(byte[])` có thể trả về số byte nhỏ hơn chiều dài mảng; ứng dụng cần lặp nếu cần đọc đủ một cấu trúc.
- `OutputStream.write(byte[])` ghi dữ liệu vào luồng gửi; `flush()` yêu cầu đẩy dữ liệu đang được buffer ở lớp stream xuống lớp bên dưới, nhưng không phải ACK từ peer.
- Đóng `Socket` giải phóng kết nối và tài nguyên liên quan.

Khi đọc text, hãy chỉ rõ charset như `StandardCharsets.UTF_8`. Không dựa vào charset mặc định của máy vì client và server có thể chạy trên hệ điều hành hoặc cấu hình khác nhau.

`setSoTimeout(timeoutMillis)` trên `Socket` làm thao tác đọc từ `InputStream` kết thúc bằng `SocketTimeoutException` nếu không có dữ liệu trong khoảng timeout. Nó không đặt timeout cho `OutputStream.write()` và không thay thế connect timeout. `ServerSocket.setSoTimeout()` có thể giới hạn thời gian chờ của `accept()`.

## 6. Đóng kết nối và half-close

Đóng `Socket` giải phóng cả hai chiều truyền của kết nối. Nếu ứng dụng muốn báo rằng nó không gửi thêm dữ liệu nhưng vẫn muốn nhận phản hồi, có thể gọi `shutdownOutput()`.

- `shutdownOutput()` đóng chiều gửi của socket; TCP phát FIN sau dữ liệu đã xếp hàng theo quy tắc của stack. Peer đọc được EOF ở chiều đó khi dữ liệu trước FIN đã được giao.
- `shutdownInput()` ngừng nhận dữ liệu qua chiều vào của socket; dữ liệu đến sau đó có thể bị loại bỏ theo hành vi socket.
- `close()` đóng socket và giải phóng tài nguyên; đây là thao tác kết thúc socket, không phải cách chờ peer xử lý nghiệp vụ.

Ví dụ: client gửi một request có độ dài không xác định, gọi `shutdownOutput()` để báo hết request, rồi tiếp tục đọc response đến EOF. Server có thể đọc request đến EOF, xử lý rồi gửi response. Hai bên phải thống nhất giao thức; nếu cả hai cùng chờ đọc mà không bên nào đóng chiều gửi hoặc gửi thêm dữ liệu, ứng dụng có thể deadlock ở tầng giao thức.

Đóng socket cũng không chứng minh ứng dụng từ xa đã lưu dữ liệu bền vững. TCP ACK xác nhận dữ liệu ở tầng TCP, không phải xác nhận giao dịch nghiệp vụ.

## 7. `SocketChannel` và Java NIO

`SocketChannel` là channel TCP có thể hoạt động ở chế độ blocking hoặc non-blocking. Dữ liệu được đọc/ghi qua `ByteBuffer` thay vì `InputStream`/`OutputStream`.

Mở channel và kết nối blocking:

~~~java
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

public class ChannelClient {
    public static void main(String[] args) throws Exception {
        try (SocketChannel channel = SocketChannel.open()) {
            channel.connect(new InetSocketAddress("127.0.0.1", 8080));

            ByteBuffer outgoing = ByteBuffer.wrap(
                "hello from channel".getBytes(StandardCharsets.UTF_8)
            );
            while (outgoing.hasRemaining()) {
                channel.write(outgoing);
            }

            ByteBuffer incoming = ByteBuffer.allocate(1024);
            int count = channel.read(incoming);
            if (count == -1) {
                System.out.println("Peer closed its output");
            } else if (count > 0) {
                incoming.flip();
                byte[] bytes = new byte[incoming.remaining()];
                incoming.get(bytes);
                System.out.println(new String(bytes, StandardCharsets.UTF_8));
            }
        }
    }
}
~~~

Ví dụ này minh họa channel blocking và một lần đọc tối đa 1024 byte. Một lần `read()` không bảo đảm nhận đủ response; giao thức thực tế vẫn cần framing và vòng lặp đọc tương tự classic I/O. Vòng lặp `write()` cần thiết vì một lần ghi channel có thể chỉ ghi một phần buffer.

`SocketChannel.open()` tạo channel ở chế độ blocking mặc định. Có thể gọi `configureBlocking(false)` để chuyển sang non-blocking; channel non-blocking thường được đăng ký với `Selector`.

## 8. `ByteBuffer`: flip, compact và trạng thái buffer

`ByteBuffer` có ba giá trị quan trọng:

- **capacity:** dung lượng tối đa của buffer.
- **position:** vị trí đọc/ghi hiện tại.
- **limit:** ranh giới mà thao tác đọc/ghi được phép đi đến.

Khi ghi byte vào buffer, `position` tiến lên. Trước khi đọc phần vừa ghi, gọi `flip()` để đặt `limit` về vị trí hiện tại và đưa `position` về 0. Sau khi đọc hết dữ liệu, gọi `clear()` để tái sử dụng buffer. Nếu cần giữ phần byte chưa xử lý và dồn chúng về đầu buffer, dùng `compact()`.

~~~mermaid
flowchart LR
    A[write vào ByteBuffer] --> B[position tăng]
    B --> C[flip]
    C --> D[Đọc từ đầu đến limit]
    D --> E{Còn byte chưa xử lý?}
    E -->|Không| F[clear để ghi lượt mới]
    E -->|Có| G[compact để giữ phần còn lại]
    G --> A
~~~

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

// Channel hoặc ứng dụng ghi byte vào buffer.
buffer.put(new byte[] { 10, 20, 30 });

buffer.flip();
while (buffer.hasRemaining()) {
    byte value = buffer.get();
    System.out.println(value);
}

buffer.clear();
~~~

Byte order mặc định của `ByteBuffer` là big-endian, phù hợp với thứ tự byte mạng cho các trường số nhiều byte. Nếu thay đổi `order()`, hai đầu phải thống nhất cách mã hóa. `ByteBuffer` không tự đóng khung message; nó chỉ quản lý vùng byte.

## 9. Partial read và partial write trong NIO

Với `SocketChannel`:

- `read(buffer)` có thể đọc ít byte hơn số byte còn trống trong buffer.
- `read(buffer)` trả `-1` khi peer đã đóng chiều gửi và channel đã hết dữ liệu.
- Trong non-blocking mode, `read()` có thể trả `0` nếu hiện chưa có byte để đọc.
- `write(buffer)` có thể ghi ít byte hơn số byte còn lại trong buffer.
- Trong non-blocking mode, `write()` có thể trả `0` nếu channel hiện không thể ghi thêm.

Vì vậy, không được giả định một lần gọi `read()`/`write()` hoàn tất toàn bộ công việc. Với blocking write, có thể lặp cho đến khi buffer hết dữ liệu; với non-blocking write, phần còn lại phải được giữ trong buffer và gửi tiếp khi channel sẵn sàng ghi.

Một mẫu ghi blocking đầy đủ:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(payload);
while (buffer.hasRemaining()) {
    int written = channel.write(buffer);
    if (written < 0) {
        throw new IOException("Channel closed while writing");
    }
}
~~~

Với non-blocking channel, vòng lặp trên có thể quay liên tục khi `write()` trả 0. Thay vào đó, lưu buffer đang chờ, đăng ký `OP_WRITE` và tiếp tục khi selector báo channel writable. Khi buffer đã hết, bỏ `OP_WRITE` để tránh selector liên tục đánh thức thread khi socket luôn sẵn sàng ghi.

## 10. `ServerSocketChannel` và `Selector`

`ServerSocketChannel` là phiên bản channel của server listener. Ở chế độ blocking, `accept()` chờ kết nối và trả về `SocketChannel`. Ở chế độ non-blocking, `accept()` có thể trả `null` nếu chưa có kết nối mới.

`Selector` cho phép một thread theo dõi nhiều channel non-blocking. Các interest ops thường dùng:

| Operation | Ý nghĩa |
|---|---|
| `OP_ACCEPT` | Server channel có kết nối mới để accept. |
| `OP_CONNECT` | Client channel có thể hoàn tất kết nối non-blocking. |
| `OP_READ` | Channel có dữ liệu để đọc hoặc đã đóng chiều gửi. |
| `OP_WRITE` | Channel có thể ghi thêm dữ liệu. |

Trình tự server NIO cơ bản:

1. Mở `Selector` và `ServerSocketChannel`.
2. Gọi `configureBlocking(false)` trên server channel.
3. Bind địa chỉ/cổng và đăng ký `OP_ACCEPT`.
4. Gọi `selector.select()` để chờ sự kiện.
5. Với key có thể accept, gọi `accept()`; channel mới phải được chuyển sang non-blocking trước khi đăng ký.
6. Đăng ký `OP_READ` và gắn state/buffer cho từng client.
7. Khi readable, đọc dữ liệu vào buffer, parse frame và xử lý EOF.
8. Khi cần ghi, lưu dữ liệu vào write queue và đăng ký `OP_WRITE`; xử lý partial write cho đến khi queue rỗng.
9. Đóng key/channel khi peer đóng hoặc xảy ra lỗi không thể phục hồi.

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {

    server.configureBlocking(false);
    server.bind(new InetSocketAddress(8080));
    server.register(selector, SelectionKey.OP_ACCEPT);

    while (true) {
        selector.select();
        var iterator = selector.selectedKeys().iterator();

        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove();

            if (!key.isValid()) continue;

            if (key.isAcceptable()) {
                SocketChannel client = server.accept();
                if (client != null) {
                    client.configureBlocking(false);
                    client.register(selector, SelectionKey.OP_READ,
                                    ByteBuffer.allocate(8192));
                }
            } else if (key.isReadable()) {
                SocketChannel client = (SocketChannel) key.channel();
                ByteBuffer buffer = (ByteBuffer) key.attachment();
                int count = client.read(buffer);

                if (count == -1) {
                    key.cancel();
                    client.close();
                } else if (count > 0) {
                    buffer.flip();
                    // Parse/consume bytes; production code must preserve
                    // incomplete frames and queue any response for OP_WRITE.
                    buffer.compact();
                }
            }
        }
    }
}
~~~

Đây là khung minh họa phần accept/read, chưa phải server echo hoàn chỉnh. Code production cần parse framing, xử lý trường hợp buffer đầy mà frame chưa hoàn chỉnh, quản lý write queue, đăng ký/hủy `OP_WRITE`, xử lý `CancelledKeyException`, giới hạn bộ nhớ và đóng tài nguyên khi lỗi. Không xử lý nghiệp vụ nặng trực tiếp trên selector thread vì một client chậm có thể làm chậm mọi channel khác.

Với client non-blocking, `connect()` có thể trả `false`; khi đó đăng ký `OP_CONNECT`, chờ sự kiện và gọi `finishConnect()` để hoàn tất. Không được coi `connect()` trả `false` là lỗi kết nối.

## 11. Blocking, non-blocking và mô hình concurrency

| Mô hình | Ưu điểm | Chi phí/giới hạn |
|---|---|---|
| Blocking `Socket` + một thread/connection | Code tuần tự, dễ hiểu và debug | Số thread tăng theo số kết nối; cần executor và giới hạn tải. |
| Blocking I/O + thread pool | Dễ tích hợp xử lý nghiệp vụ; giới hạn concurrency bằng pool | Thread có thể bị giữ khi chờ I/O; cần quản lý queue và timeout. |
| Non-blocking `SocketChannel` + `Selector` | Một hoặc ít thread theo dõi nhiều kết nối | State machine phức tạp; phải xử lý partial read/write và buffer thủ công. |
| Async framework | Có thể cung cấp event loop, backpressure và API tiện hơn | Cần hiểu thread model, buffer và lifecycle của framework. |

Không có mô hình nào luôn tốt nhất. Server có số kết nối vừa phải và workload đơn giản có thể dùng blocking I/O với bounded thread pool. Server có rất nhiều kết nối đồng thời, phần lớn thời gian chờ I/O, có thể cân nhắc NIO hoặc framework bất đồng bộ.

Dù dùng mô hình nào, cần giới hạn:

- Số kết nối đồng thời.
- Số worker và queue công việc.
- Kích thước frame và buffer mỗi kết nối.
- Thời gian chờ connect/read/write và thời hạn xử lý nghiệp vụ.
- Tốc độ đọc/ghi để backpressure lan tới socket, tránh queue không giới hạn.

## 12. Timeout, keepalive và phát hiện kết nối lỗi

Timeout ở Java có nhiều phạm vi:

| Cấu hình/API | Phạm vi |
|---|---|
| `Socket.connect(address, timeout)` | Giới hạn thời gian thiết lập kết nối TCP. |
| `Socket.setSoTimeout(ms)` | Giới hạn thời gian chờ cho một thao tác đọc trên `InputStream`. |
| `ServerSocket.setSoTimeout(ms)` | Giới hạn thời gian chờ của `accept()`. |
| `Socket.setKeepAlive(true)` | Yêu cầu TCP keepalive theo chính sách hệ điều hành; không phải timeout nghiệp vụ ngắn và thời gian probe phụ thuộc cấu hình hệ thống. |

Với `SocketChannel` non-blocking, ứng dụng thường quản lý deadline bằng selector timeout và trạng thái kết nối. `Socket.setSoTimeout()` được định nghĩa cho stream đọc của `Socket`; không nên giả định nó tạo read timeout cho `SocketChannel.read()`.

TCP keepalive có thể giúp phát hiện một peer hoặc đường đi không còn phản hồi sau một thời gian dài, nhưng không thay thế heartbeat ở tầng ứng dụng nếu ứng dụng cần phát hiện lỗi nhanh hoặc kiểm tra tiến trình còn xử lý được request hay không.

## 13. Đóng tài nguyên và xử lý lỗi

Socket và channel giữ file descriptor/handle cùng buffer kernel. Luôn đóng tài nguyên bằng try-with-resources hoặc `finally` để tránh rò rỉ khi có exception.

Các lỗi cần xử lý có chủ đích:

- `ConnectException`: kết nối bị từ chối hoặc không thể thiết lập; kiểm tra server listen, firewall và địa chỉ đích.
- `SocketTimeoutException`: thao tác đọc hoặc connect đã vượt timeout được đặt; timeout không tự chứng minh peer đã chết.
- `EOFException`/`read() == -1`: peer đã đóng chiều gửi hoặc luồng đã kết thúc; xử lý theo framing và giao thức.
- `BindException`: địa chỉ/cổng không thể bind, thường do xung đột cổng, địa chỉ không có trên máy hoặc policy.
- `IOException`: lỗi I/O tổng quát; log endpoint, trạng thái kết nối và nguyên nhân gốc, nhưng tránh ghi payload nhạy cảm.

Không nên nuốt mọi exception rồi tiếp tục dùng socket như chưa có lỗi. Với lỗi I/O nghiêm trọng, connection có thể không còn ở trạng thái an toàn để tiếp tục xử lý; đóng kết nối và tạo kết nối mới theo chính sách retry/backoff của ứng dụng.

## 14. Chẩn đoán socket Java

Khi client không kết nối được hoặc dữ liệu bị treo, kiểm tra từ ứng dụng xuống hệ điều hành và packet:

1. Ghi log local/remote endpoint bằng `getLocalSocketAddress()` và `getRemoteSocketAddress()` hoặc `getsockname()` tương đương.
2. Kiểm tra server có bind đúng địa chỉ/cổng và gọi `accept()` hay không.
3. Xác minh timeout, thread pool, queue và trạng thái worker.
4. Kiểm tra framing: length prefix có hợp lệ, parser có chờ đủ payload, hai đầu có dùng cùng byte order/charset không.
5. Với NIO, kiểm tra buffer position/limit, partial write, `OP_WRITE` và việc hủy selected key.
6. Dùng `ss` hoặc công cụ hệ điều hành để xem trạng thái socket và endpoint.
7. Dùng Wireshark để xác định handshake, retransmission, FIN/RST, RTT và chiều dữ liệu bị dừng.

Trên Linux:

~~~bash
ss -ltnp
ss -tnp
~~~

`ss -ltnp` hiển thị TCP listener; `ss -tnp` hiển thị các kết nối TCP và tiến trình nếu đủ quyền. Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Listen
~~~

Trong Wireshark, các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1` | Theo dõi SYN và SYN-ACK trong handshake. |
| `tcp.flags.fin == 1` | Tìm segment FIN khi một chiều kết nối đóng. |
| `tcp.flags.reset == 1` | Tìm RST và điều tra reset bất thường. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.stream == 0` | Giới hạn phân tích trong một TCP stream. |

Packet capture cho biết hành vi trên mạng, nhưng không cho biết trực tiếp thread Java nào đang bị block. Hãy ghép timestamp packet với application log, thread dump, queue depth và metrics để xác định nguyên nhân.

## 15. Những nhầm lẫn thường gặp

- **“`ServerSocket` là socket của từng client.”** `ServerSocket` lắng nghe; mỗi lần `accept()` trả về một `Socket` riêng cho kết nối đã được chấp nhận.
- **“`SocketChannel` là UDP vì thuộc NIO.”** `SocketChannel` là TCP stream channel; UDP NIO dùng `DatagramChannel`.
- **“Một `read()` nhận đủ message.”** TCP là byte stream; `read()` có thể trả ít byte và ứng dụng phải parse framing.
- **“Một `write()` luôn gửi hết buffer.”** `SocketChannel.write()` có thể ghi một phần; phải kiểm tra `hasRemaining()` và tiếp tục đúng cách.
- **“`flush()` là ACK TCP.”** Flush chỉ đẩy buffer của lớp stream; nó không chứng minh peer đã nhận hoặc xử lý dữ liệu.
- **“UDP `connect()` và TCP `connect()` giống nhau.”** UDP connect chỉ đặt peer mặc định; TCP connect thực hiện thiết lập kết nối.
- **“`setSoTimeout()` đặt timeout cho mọi thao tác socket.”** Nó áp dụng cho đọc `InputStream` của `Socket`; connect timeout và NIO deadline được quản lý riêng.
- **“Non-blocking write có thể lặp đến khi hết buffer ngay.”** Nếu `write()` trả 0, cần chờ `OP_WRITE` thay vì busy-loop.
- **“TCP ACK nghĩa là nghiệp vụ đã hoàn tất.”** ACK xác nhận dữ liệu ở tầng TCP; ứng dụng cần response/acknowledgment riêng cho giao dịch nghiệp vụ.

## Ghi nhớ

`ServerSocket` lắng nghe và `accept()` trả về `Socket` cho từng kết nối; client dùng `Socket.connect()` rồi đọc/ghi qua stream. TCP là byte stream nên Java application phải tự định nghĩa framing và luôn xử lý việc đọc chưa đủ dữ liệu, EOF, timeout và đóng tài nguyên. `SocketChannel`/`ServerSocketChannel` cung cấp NIO với `ByteBuffer`; `Selector` theo dõi nhiều channel non-blocking nhưng đòi hỏi quản lý state, partial read/write và buffer cẩn thận. Chọn blocking I/O với executor có giới hạn cho code đơn giản hoặc NIO/async cho nhiều kết nối chờ I/O; trong mọi trường hợp cần giới hạn queue, buffer và timeout. Khi chẩn đoán, kết hợp endpoint/socket state, application logs, thread/queue metrics và packet capture.
