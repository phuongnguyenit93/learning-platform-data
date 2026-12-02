# Blocking I/O và mô hình một luồng cho mỗi kết nối

Trong chương **Java I/O và Reactor** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, trước khi sử dụng `EventLoop`, `Channel` và `ChannelPipeline` của Netty, cần hiểu mô hình máy chủ TCP truyền thống trong Java: **Blocking I/O với một luồng xử lý cho mỗi kết nối** (*thread per connection*). Đây là cách tiếp cận trực quan để xây dựng client/server mạng, đồng thời giải thích vì sao các hệ thống phục vụ nhiều kết nối đồng thời thường chuyển sang non-blocking I/O hoặc mô hình Reactor.

**Blocking I/O** mô tả hành vi của lời gọi đọc/ghi: khi thao tác chưa có kết quả, luồng thực thi có thể phải chờ. **Một luồng cho mỗi kết nối** mô tả cách bố trí concurrency: mỗi socket đã được chấp nhận có một luồng riêng phụ trách xử lý nó. Hai khái niệm thường đi cùng nhau nhưng không phải một: có thể dùng blocking I/O với thread pool, và cũng có thể dùng một luồng cho mỗi kết nối bằng virtual thread ở Java hiện đại.

Sau bài này, người học cần có khả năng:

1. Giải thích vì sao `ServerSocket.accept()`, `InputStream.read()` và một số thao tác ghi có thể làm luồng chờ.
2. Vẽ vòng đời kết nối TCP và chỉ ra vai trò của luồng chấp nhận kết nối so với luồng phục vụ client.
3. Viết máy chủ Java TCP dùng blocking I/O, có framing, timeout, giải phóng tài nguyên và giới hạn số kết nối.
4. Phân tích nút thắt về số luồng, bộ nhớ, độ trễ và chuyển ngữ cảnh khi số lượng kết nối tăng.
5. Giải thích đúng động cơ của Reactor/Netty và phân biệt với virtual threads.

## 1. Blocking I/O nghĩa là gì?

Với `java.net.ServerSocket`, `java.net.Socket` và các luồng đọc/ghi truyền thống thuộc `java.io`, ứng dụng thường viết các câu lệnh nối tiếp theo thứ tự: chấp nhận kết nối → đọc dữ liệu → xử lý → ghi phản hồi. Nếu dữ liệu chưa đến, lời gọi đọc **chưa trả về để đoạn mã phía sau tiếp tục chạy**.

| Lời gọi | Điều kiện có thể phải chờ | Kết quả / lưu ý |
| --- | --- | --- |
| `ServerSocket.accept()` | Chưa có kết nối mới được chấp nhận | Trả về `Socket` khi có kết nối; có thể thất bại khi server socket đóng hoặc gặp lỗi |
| `Socket.getInputStream().read()` | Chưa có byte đến và đầu đọc chưa gặp EOF | Trả số byte đọc được, hoặc `-1` khi hết luồng; có thể ném ngoại lệ |
| `DataInputStream.readFully(bytes)` | Chưa nhận đủ số byte cần đọc | Đọc đến đủ byte, hoặc ném `EOFException`/ngoại lệ nếu không thể hoàn thành |
| `OutputStream.write(...)` | Bộ đệm gửi bị áp lực, peer đọc chậm hoặc tài nguyên I/O chưa sẵn sàng | Có thể phải chờ hoặc ném ngoại lệ; lời gọi trở về không chứng minh peer đã xử lý dữ liệu |
| `Socket.connect(...)` | Quá trình thiết lập kết nối chưa hoàn thành | Có thể chờ; `connect(endpoint, timeout)` đặt thời hạn riêng cho lúc kết nối |

Chữ *blocking* nói về **hợp đồng quan sát được từ lời gọi**. Cách JVM và hệ điều hành thực thi bên dưới có thể khác giữa các phiên bản, nhưng với lập trình viên đang dùng platform thread, đoạn mã gọi `read()` thường phải chờ kết quả trước khi tiếp tục.

Ví dụ:

```java
InputStream input = socket.getInputStream();
int firstByte = input.read();   // Có thể chờ rất lâu nếu peer chưa gửi gì
if (firstByte == -1) {
    // Peer đã đóng chiều gửi dữ liệu; đã tới EOF.
} else {
    // Có thể xử lý byte đầu tiên.
}
```

`read()` **không** có nghĩa là luôn chờ: nếu đã có dữ liệu trong bộ đệm nhận, nó có thể trả về ngay. Ngược lại, một kết nối TCP đã thiết lập thành công **không có nghĩa** là ứng dụng phía bên kia sẽ gửi dữ liệu ngay lập tức.

### 1.1. Socket TCP là luồng byte, không phải hàng đợi thông điệp

TCP bảo đảm cung cấp một **dòng byte có thứ tự** theo hợp đồng của TCP; TCP không giữ ranh giới thông điệp mà ứng dụng đã `write()`.

Giả sử client thực hiện hai lệnh gửi, mỗi lệnh 5 byte. Server có thể đọc 10 byte trong một lượt, hoặc chia thành các lượt 3, 4 và 3 byte tùy thời điểm nhận và độ dài buffer. Vì vậy:

- Không giả định **một lần `write()` ở client tương ứng một lần `read()` ở server**.
- Cần **framing**: ví dụ tiền tố độ dài, ký tự phân cách, hoặc một codec xác định ranh giới frame.
- Nếu dùng `BufferedReader.readLine()`, giao thức phải định nghĩa newline là dấu kết thúc thông điệp và cần giới hạn độ dài dòng để tránh dùng bộ nhớ không kiểm soát.
- Nếu dùng `DataInputStream.readFully()`, số byte yêu cầu phải được kiểm tra trước khi cấp phát bộ đệm.

Netty cũng sử dụng TCP stream; dù dùng `ChannelHandler` bất đồng bộ, vấn đề phân định frame vẫn tồn tại và được giải quyết bằng decoder.

## 2. Mô hình một luồng cho mỗi kết nối

Một server blocking kiểu truyền thống có một luồng **acceptor** lặp lại `accept()`. Mỗi khi có kết nối mới, server tạo một **platform thread** để đọc, xử lý và ghi trên socket đó:

```mermaid
flowchart TD
    A["Acceptor thread"] --> B["ServerSocket.accept()"]
    B --> C{"Có kết nối mới?"}
    C -->|Có| D["Tạo thread riêng cho socket"]
    D --> E["Client A: thread A<br/>read → xử lý → write"]
    D --> F["Client B: thread B<br/>read → xử lý → write"]
    D --> G["Client C: thread C<br/>read → xử lý → write"]
    D --> H["Client N: thread N<br/>read → xử lý → write"]
    D --> B
```

Hình trên thể hiện **mối quan hệ kiến trúc**, không phải mỗi lần `accept()` tạo cùng lúc nhiều luồng. Mỗi vòng lặp nhận một kết nối rồi có thể tạo thêm một luồng xử lý, trong khi acceptor quay lại chờ kết nối kế tiếp.

Giả sử ba client đã kết nối:

| Thời điểm | Thread A | Thread B | Thread C |
| --- | --- | --- | --- |
| T0 | Đang chờ `read()` | Đang chờ `read()` | Vừa nhận được request |
| T1 | Vẫn chờ dữ liệu | Vừa nhận dữ liệu và xử lý | Gửi response |
| T2 | Nhận dữ liệu và xử lý | Gửi response | Đang chờ request tiếp |

Mỗi kết nối có chuỗi thao tác nhìn như thực hiện **tuần tự** trong handler của mình. Các kết nối vẫn có thể tiến triển đồng thời do được hệ điều hành/JVM lập lịch giữa nhiều thread.

Điểm quan trọng: một connection tồn tại 30 giây nhưng chỉ truyền dữ liệu trong vài mili-giây vẫn có thể **giữ một platform thread suốt 30 giây** nếu server tổ chức theo mô hình này. Khi chờ `read()`, thread đó không được tái sử dụng ngay để phục vụ kết nối khác.

### 2.1. Phân biệt “một luồng mỗi kết nối” và “một luồng mỗi yêu cầu”

- **Thread per connection:** một thread gắn với vòng đời socket. Nếu HTTP keep-alive hoặc giao thức của ứng dụng cho phép nhiều request trên cùng socket, thread đó có thể xử lý nhiều request nối tiếp.
- **Thread per request:** hệ thống cấp tài nguyên xử lý theo từng request; một kết nối có thể tham gia nhiều yêu cầu qua thời gian. Cách bố trí này không tương đương thread per connection.
- **Thread pool + blocking socket:** số thread worker được giới hạn và nhận các tác vụ xử lý. Khi một worker đang chờ I/O blocking, nó vẫn chiếm worker đó; nếu có quá nhiều kết nối đang chờ, pool/queue phải có chính sách giới hạn và từ chối.

Các khái niệm trên nói về **cách cấp phát công việc cho thread**, không tự quyết định TCP dùng blocking hay non-blocking.

## 3. Ví dụ Java: TCP echo server với một platform thread mỗi kết nối

Ví dụ sau dùng API chuẩn của Java, không cần Netty. Giao thức ứng dụng là **length-prefix framing**:

```text
+------------------------+----------------------+
| 4 byte độ dài (big-endian) | N byte payload      |
+------------------------+----------------------+
                 0 <= N <= 64 KiB
```

Server đọc một frame, gửi trả **chính xác cùng payload**, rồi tiếp tục chờ frame kế tiếp trên cùng socket. Để không tạo số lượng thread vô hạn, ví dụ chỉ cho tối đa **128 kết nối đang được phục vụ**, và đặt **read timeout 15 giây**. Đây vẫn là mô hình *một platform thread cho mỗi kết nối đã được chấp nhận phục vụ*, chỉ có thêm giới hạn bảo vệ tài nguyên.

Ví dụ tương thích với Java 8+:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.Semaphore;

public final class BlockingEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_FRAME_BYTES = 64 * 1024;
    private static final int MAX_CLIENTS = 128;
    private static final Semaphore SLOTS = new Semaphore(MAX_CLIENTS);

    public static void main(String[] args) throws IOException {
        // Chỉ mở trên loopback để thử nghiệm tại máy cục bộ.
        try (ServerSocket server = new ServerSocket(
                PORT, 50, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening at 127.0.0.1:" + PORT);

            while (true) {
                Socket client = server.accept(); // Acceptor có thể chờ.
                if (!SLOTS.tryAcquire()) {
                    client.close();              // Hết slot: từ chối.
                    continue;
                }

                try {
                    Thread worker = new Thread(() -> {
                        try {
                            handle(client);
                        } finally {
                            SLOTS.release();
                        }
                    }, "blocking-client-" + client.getPort());
                    worker.start();             // Một platform thread/client.
                } catch (RuntimeException | Error startFailure) {
                    // Không để rò socket/slot nếu không khởi tạo được thread.
                    SLOTS.release();
                    try {
                        client.close();
                    } catch (IOException closeFailure) {
                        startFailure.addSuppressed(closeFailure);
                    }
                    throw startFailure;
                }
            }
        }
    }

    private static void handle(Socket client) {
        try (Socket socket = client;
             DataInputStream in = new DataInputStream(
                 new BufferedInputStream(socket.getInputStream()));
             DataOutputStream out = new DataOutputStream(
                 new BufferedOutputStream(socket.getOutputStream()))) {

            socket.setSoTimeout(15_000); // Chỉ giới hạn mỗi thao tác đọc.

            while (true) {
                // Chỉ EOF ở ĐẦU frame mới là đóng kết nối bình thường.
                int firstByte = in.read();
                if (firstByte == -1) {
                    return;
                }

                // Các byte còn lại của header: thiếu byte => lỗi frame.
                int length = (firstByte << 24)
                    | (in.readUnsignedByte() << 16)
                    | (in.readUnsignedByte() << 8)
                    | in.readUnsignedByte();

                if (length < 0 || length > MAX_FRAME_BYTES) {
                    throw new IOException("Frame length invalid: " + length);
                }

                byte[] payload = new byte[length];
                in.readFully(payload);    // Chờ đủ N byte hoặc báo lỗi.

                out.writeInt(length);     // Header 4 byte, big-endian.
                out.write(payload);
                out.flush();             // Đẩy dữ liệu ra tầng OutputStream.
            }
        } catch (SocketTimeoutException timeout) {
            System.err.println("Client idle/read timeout: " + timeout);
        } catch (EOFException incompleteFrame) {
            System.err.println("Client sent truncated frame: "
                + incompleteFrame);
        } catch (IOException ioError) {
            System.err.println("Client I/O error: " + ioError);
        }
    }
}
```

**Đọc code theo luồng thực thi:**

1. `server.accept()` đợi kết nối, trả về `Socket` cho client mới. Luồng acceptor tiếp tục vòng lặp để phục vụ những client tiếp theo.
2. `Semaphore.tryAcquire()` chỉ cho phép tối đa 128 phiên xử lý đồng thời. Khi hết slot, server đóng kết nối vừa nhận.
3. Mỗi `Thread` được tạo với một `Socket` duy nhất và gọi `handle(client)`. Nếu client không gửi frame, thread đó sẽ chờ tại `in.read()`.
4. Đầu frame gồm bốn byte độ dài mạng kiểu big-endian. `readUnsignedByte()` và `readFully()` chờ đủ dữ liệu hoặc ném ngoại lệ nếu frame dở dang.
5. Server chỉ cấp phát `byte[]` sau khi xác nhận `0 <= length <= 65536`. Đây là **giới hạn theo từng frame**, chưa phải giới hạn toàn bộ dữ liệu một kết nối gửi trong thời gian dài.
6. `DataOutputStream.writeInt` và `write` gửi lại frame; `flush` đẩy bộ đệm ứng dụng xuống tầng I/O. `flush` không bảo đảm phía client đã nhận hoặc xử lý dữ liệu.
7. `try-with-resources` đóng stream/socket khi hoàn tất hoặc xảy ra lỗi. `finally` trả slot về semaphore kể cả khi handler thất bại.

**Phạm vi ví dụ:** Server dùng một thread cho mỗi kết nối đang được phục vụ, có giới hạn concurrency và timeout, để làm rõ hành vi blocking. Một server production còn cần shutdown có kiểm soát, log/metrics có định danh kết nối, giới hạn tổng thời gian phiên, kiểm soát tốc độ gửi/nhận, bảo vệ trước client gửi quá nhiều frame, quota tài nguyên và TLS nếu đi qua mạng không tin cậy.

### 3.1. Client Java gửi một frame

Chạy server trước rồi chạy chương trình client riêng:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class BlockingEchoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000);
             DataInputStream in =
                 new DataInputStream(socket.getInputStream());
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream())) {

            socket.setSoTimeout(5_000);
            byte[] message = "Xin chào Java TCP".getBytes(
                StandardCharsets.UTF_8);

            out.writeInt(message.length);
            out.write(message);
            out.flush();

            int responseLength = in.readInt();
            if (responseLength < 0 || responseLength > 64 * 1024) {
                throw new IllegalStateException("Invalid response size");
            }

            byte[] response = new byte[responseLength];
            in.readFully(response);
            System.out.println(new String(
                response, StandardCharsets.UTF_8));
        }
    }
}
```

Kết quả mong đợi:

```text
Xin chào Java TCP
```

Chú ý: ví dụ này là **TCP frame tự định nghĩa**, không phải HTTP. Không dùng `curl http://...` để thử cổng `9000`, vì `curl` gửi HTTP request trong khi server mong đợi bốn byte độ dài.

### 3.2. Những điểm Blocking I/O xuất hiện trong ví dụ

| Vị trí | Đang chờ điều gì? | Thread nào bị giữ? |
| --- | --- | --- |
| `server.accept()` | Một kết nối mới | Acceptor thread |
| `in.read()` | Byte đầu của frame | Handler thread của client |
| `in.readUnsignedByte()` | Các byte tiếp theo của header | Handler thread của client |
| `in.readFully(payload)` | Đủ số byte payload đã công bố | Handler thread của client |
| `out.write(...)` hoặc `flush()` | Đường gửi chấp nhận dữ liệu, có thể chậm khi peer đọc chậm | Handler thread của client |

`socket.setSoTimeout(15_000)` đặt **read timeout**, không phải timeout cho mọi thao tác hoặc deadline tổng thời gian của kết nối. Client cứ gửi từng mẩu byte trước khi hết thời hạn đọc có thể kéo dài phiên; vì vậy ứng dụng sản xuất thường bổ sung idle policy, deadline theo request và các giới hạn khác.

Một client ác ý có thể gửi header hợp lệ nhưng rất chậm, hoặc nhiều frame liên tục để tiêu thụ tài nguyên. Giới hạn kích thước frame và số kết nối là cần thiết nhưng **chưa đủ** để chống mọi dạng chiếm dụng.

## 4. Tại sao mô hình này dễ hiểu và hữu ích?

Mỗi handler được viết giống một chương trình tuần tự:

```text
accept kết nối
       |
       v
tạo platform thread ────────>  đọc frame
                                  |
                                  v
                               xử lý
                                  |
                                  v
                             ghi response
                                  |
                                  v
                              đọc frame tiếp
                                  |
                                  v
                              đóng socket
```

**Ưu điểm:**

- Code gần với quy trình nghiệp vụ: đọc rồi xử lý rồi ghi, dễ đi theo stack trace và đặt breakpoint.
- Mỗi kết nối có trạng thái riêng trong stack/biến của handler; ít phải tổ chức state machine cho các thao tác I/O đơn giản.
- Có thể sử dụng API blocking sẵn có và xử lý stream theo thứ tự.
- Tốt cho dịch vụ nhỏ, số kết nối vừa phải, chương trình học tập, công cụ nội bộ hoặc hệ thống đã sử dụng thư viện blocking.

**Hạn chế cơ bản:** Khi một platform thread đang đợi I/O, thread vẫn tồn tại và chiếm tài nguyên JVM/hệ điều hành, dù CPU không xử lý request. Khi số kết nối tăng, lượng thread tăng theo và khó kiểm soát chi phí vận hành.

## 5. Giới hạn khi số lượng kết nối tăng

### 5.1. Không thể xem số luồng là miễn phí

Một platform thread cần ngữ cảnh thực thi và vùng stack, có chi phí tạo/hủy và lịch chạy. Số lượng thread lớn kéo theo áp lực bộ nhớ, lịch CPU, thu gom tài nguyên và quan sát vận hành. Dung lượng stack và giới hạn số thread phụ thuộc JVM, hệ điều hành và cấu hình, nên **không có một ngưỡng “bao nhiêu kết nối là quá nhiều” đúng cho mọi hệ thống**.

Ví dụ một server giữ 8.000 kết nối TCP dài hạn, phần lớn đang chờ dữ liệu:

- Mô hình cổ điển có thể cần khoảng **8.000 handler platform threads** cùng acceptor và các luồng khác.
- Dù CPU sử dụng thấp, hệ thống vẫn phải giữ tài nguyên cho tất cả thread, socket, bộ đệm mạng và trạng thái kết nối.
- Nếu giới hạn pool là 200 thread, chỉ tối đa khoảng 200 handler có thể chờ/đọc đồng thời theo thiết kế blocking đơn giản; các kết nối khác cần xếp hàng, bị từ chối hoặc dùng kiến trúc khác.

Ví dụ **ước lượng** bằng định luật Little:

```math
L \approx \lambda \times W
```

Trong đó `L` là số kết nối đang tồn tại trung bình, `λ` là tốc độ kết nối mới trung bình mỗi giây, và `W` là thời gian tồn tại trung bình của mỗi kết nối (giây), với điều kiện hệ thống ở trạng thái tương đối ổn định.

Nếu trung bình có **200 kết nối mới/giây**, mỗi kết nối tồn tại **30 giây**, số kết nối đồng thời trung bình xấp xỉ:

```text
L ≈ 200 × 30 = 6.000 kết nối
```

Mô hình một platform thread mỗi kết nối có thể phải duy trì gần 6.000 handler threads, mặc dù mỗi kết nối chỉ xử lý dữ liệu trong một phần nhỏ của 30 giây đó. Đây là động lực quan trọng để dùng multiplexing qua non-blocking I/O.

### 5.2. Context switching và thread scheduling

Khi số runnable threads nhiều hơn năng lực CPU, hệ điều hành phải chuyển lượt thực thi giữa chúng. **Context switching** có chi phí lưu/phục hồi trạng thái và có thể làm giảm hiệu quả cache. Tuy nhiên không phải mọi thread đang chờ I/O đều liên tục tiêu thụ CPU; nhiều thread bị block có thể ngủ phần lớn thời gian. Cần đo thực tế, tránh khẳng định một thread đang block luôn gây tải CPU cao.

CPU-bound handler là trường hợp khác: nếu mỗi message cần tính toán nặng, thêm thread quá mức có thể tăng tranh chấp CPU thay vì tăng throughput. Chuyển sang Reactor cũng **không biến tác vụ CPU nặng thành miễn phí**; phải giới hạn concurrency hoặc tách tác vụ khỏi EventLoop.

### 5.3. Thread pool chỉ giải quyết một phần

Thay `new Thread(...)` bằng `ExecutorService` có thể giới hạn số worker đang chạy, tái sử dụng thread và kiểm soát số lượng tác vụ. Nhưng nếu từng task giữ kết nối và chờ `read()` lâu, worker vẫn bị chiếm. Queue dài còn làm tăng độ trễ, trong khi các socket đã accept mà chưa được xử lý vẫn dùng file descriptor và bộ đệm.

Chiến lược phù hợp cần quyết định rõ:

1. **Giới hạn lượng kết nối** nhận phục vụ (ví dụ semaphore, connection quota).
2. **Giới hạn thời gian chờ** và deadline cho session/request.
3. **Giới hạn buffer, frame size** và lưu lượng theo client.
4. **Chính sách từ chối/tái thử** khi vượt công suất, tránh queue vô hạn.
5. **Đo tải thực tế** trước khi tăng số worker hoặc thay kiến trúc.

### 5.4. Chậm ở một kết nối và chậm trên toàn máy chủ

Ở thread-per-connection, một client gửi chậm thường làm **thread của chính client đó** chờ, chưa chắc trực tiếp chặn client khác. Nhưng nhiều client chậm cộng lại có thể làm cạn thread, slot hoặc bộ nhớ và ảnh hưởng đến toàn máy chủ. Đây là lý do cần phân biệt hiện tượng chậm **trong một kết nối** với vấn đề **cạn tài nguyên trên nhiều kết nối**.

## 6. Từ Blocking I/O đến NIO và Reactor/Netty

Java NIO cho phép socket channel chạy ở chế độ non-blocking và dùng `Selector` để theo dõi sự kiện **ready** trên nhiều channel. Thay vì giữ một platform thread đang chờ riêng cho mỗi socket, một số ít thread có thể kiểm tra nhiều kết nối và chỉ xử lý khi có sự kiện I/O sẵn sàng.

```mermaid
flowchart LR
    subgraph BLOCK["Blocking I/O — thread per connection"]
      A1["Socket A"] --> T1["Thread A<br/>read() chờ dữ liệu"]
      A2["Socket B"] --> T2["Thread B<br/>read() chờ dữ liệu"]
      A3["Socket C"] --> T3["Thread C<br/>read() chờ dữ liệu"]
    end
    subgraph REACTOR["NIO / Reactor — EventLoop"]
      N1["Channel A"] --> SEL["Selector / EventLoop"]
      N2["Channel B"] --> SEL
      N3["Channel C"] --> SEL
      SEL --> H["Dispatch handler khi I/O ready"]
    end
```

Bảng đối chiếu:

| Khía cạnh | Blocking I/O + platform thread/connection | NIO + Reactor/Netty |
| --- | --- | --- |
| Cách đợi dữ liệu | Lời gọi `read()` có thể chờ trên từng handler thread | Selector/EventLoop theo dõi nhiều Channel và dispatch sự kiện |
| Số luồng I/O khi kết nối tăng | Thường tăng gần theo số kết nối | Thường dùng số EventLoop thread giới hạn cho nhiều kết nối |
| Kiểu tổ chức code | Luồng điều khiển tuần tự theo kết nối | Handler, callback, Future/Promise và trạng thái qua các sự kiện |
| Xử lý client idle | Một thread handler thường vẫn chờ | Channel vẫn tồn tại nhưng không đòi một EventLoop thread riêng |
| Chi phí phía ứng dụng | Dễ viết handler tuyến tính, tốn tài nguyên khi nhiều platform thread | Cần quản lý lifecycle, buffer ownership, framing, flow control và callback |
| Rủi ro thao tác blocking | Làm chậm thread của kết nối, và có thể làm cạn tài nguyên chung | Blocking ngay trên EventLoop có thể làm chậm **nhiều Channel** cùng một EventLoop |

**Netty xây trên mô hình Reactor/EventLoop** để xử lý I/O bất đồng bộ trên nhiều Channel. `ChannelPipeline` nhận các sự kiện, `ChannelHandler` giải mã/xử lý dữ liệu, `ByteBuf` biểu diễn vùng nhớ byte, còn `ChannelFuture` thông báo kết quả của thao tác bất đồng bộ như `writeAndFlush()`.

Không nên hiểu `Channel.writeAndFlush(...)` là cam kết dữ liệu đã tới peer ngay khi hàm trở về: thao tác ghi có thể được xếp lịch/buffer và hoàn tất sau đó; cần theo dõi completion/failure qua future.

Điều quan trọng nhất khi chuyển từ code blocking sang Netty: **không đưa `Socket.read()`, `Thread.sleep()`, thao tác JDBC blocking hoặc công việc CPU kéo dài trực tiếp vào `channelRead()` trên EventLoop**. Chúng có thể chặn tiến triển của những Channel khác dùng chung EventLoop. Nếu buộc dùng thư viện blocking, hãy thiết kế nơi chuyển công việc sang executor phù hợp, với giới hạn tài nguyên rõ ràng.

### 6.1. Reactor xử lý “ready event”, không tự tạo ranh giới thông điệp

Khi selector báo một channel có thể đọc, thao tác đọc non-blocking có thể nhận một phần frame, nhiều frame, hoặc trả về kết quả phụ thuộc trạng thái socket. Ứng dụng/codec vẫn cần giữ state cho dữ liệu chưa hoàn chỉnh.

Một máy chủ Netty TCP dùng codec length-prefix có thể sắp pipeline như sau:

```text
TCP byte stream
    ↓
LengthFieldBasedFrameDecoder (đọc một frame hoàn chỉnh)
    ↓
BusinessInboundHandler (xử lý một message)
    ↓
LengthFieldPrepender / encoder (đóng khung phản hồi)
    ↓
Channel.writeAndFlush(...)
```

Đây là minh họa cấu trúc; tham số decoder/encoder phải thống nhất cụ thể về độ dài header, byte order, offset và việc trường độ dài có tính cả header hay không. Code blocking ở phần trước làm những bước này thủ công để người học hiểu vì sao Netty cung cấp sẵn codec.

## 7. Virtual threads có làm mô hình này lỗi thời?

Từ Java 21, **virtual threads** cho phép viết code blocking tuần tự với số lượng thread logic lớn mà không cần ánh xạ một virtual thread cố định vào một platform thread trong toàn bộ thời gian chờ I/O hỗ trợ cơ chế đó.

Ví dụ thay việc tạo platform thread bằng:

```java
// Java 21+: minh họa thay thế trong vòng lặp accept.
Thread.startVirtualThread(() -> handle(client));
```

Virtual thread và Netty giải quyết vấn đề concurrency bằng **cơ chế khác nhau**:

- **Virtual threads:** giữ phong cách gọi hàm tuần tự; runtime có thể nhường platform thread khi virtual thread chờ một thao tác blocking tương thích.
- **Netty/EventLoop:** lập trình các thao tác I/O non-blocking qua sự kiện, handler, Future và pipeline.
- **Giống nhau ở giới hạn cuối:** kết nối vẫn tiêu thụ file descriptor, kernel/socket buffers, bộ nhớ cho dữ liệu, năng lực CPU và tài nguyên downstream. Virtual threads không xóa bỏ nhu cầu timeout, framing, quota, backpressure hoặc bảo vệ bộ nhớ.

Không suy luận rằng mọi lời gọi blocking đều nhường carrier thread như mong đợi, hoặc virtual threads luôn nhanh hơn Netty. Kết quả phụ thuộc phiên bản JDK, thư viện, cách dùng đồng bộ hóa, số lượng kết nối và workload. Lựa chọn nên dựa trên khả năng tương thích thư viện, độ phức tạp vận hành và đo tải thực tế.

## 8. Những lỗi thường gặp khi viết TCP server blocking

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Tạo `new Thread` vô hạn mỗi lần `accept()` | Cạn thread, bộ nhớ hoặc giới hạn hệ điều hành | Giới hạn số phiên/worker, quota và từ chối có kiểm soát |
| Không đặt timeout/giới hạn vòng đời | Một client im lặng giữ kết nối và thread quá lâu | `setSoTimeout` cho read, deadline tổng và idle policy |
| Xem một `read()` là một thông điệp | Mất dữ liệu, phân tích frame sai, lỗi giao thức | Dùng length-prefix/delimiter và decoder có trạng thái |
| Tin số độ dài client gửi mà không kiểm tra | Cấp phát bộ nhớ khổng lồ hoặc đọc treo | Giới hạn frame và tổng số byte mỗi phiên |
| Không đóng socket/stream khi lỗi | Rò file descriptor, kết nối, thread | `try-with-resources` và giải phóng ở `finally` |
| Hiểu `flush()` là peer đã xử lý xong | Ghi nhận thành công nghiệp vụ sai | Thiết kế application ACK nếu cần xác nhận xử lý |
| Xem `SO_TIMEOUT` là deadline cho toàn kết nối | Có thể bị giữ bởi client truyền rỉ rả hoặc ghi chậm | Deadline/timeout riêng cho từng giai đoạn |
| Dùng thread pool nhỏ cho hàng nghìn socket chờ đọc | Hết worker, queue tăng và độ trễ cao | Điều tiết admission hoặc chuyển sang NIO/EventLoop/virtual threads |
| Chuyển logic blocking y nguyên sang Netty handler | Chặn EventLoop và làm chậm nhiều Channel | Dùng non-blocking API hoặc offload có giới hạn |

Với hệ thống hướng tới các mục tiêu học của Netty — **TCP/UDP transport, pipeline handler, codec, ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel và tránh chặn EventLoop** — việc hiểu những lỗi trên là nền tảng để đánh giá lợi ích của Netty và viết handler đúng từ đầu.

## 9. Bài tập tự thực hành

**Bài 1 — Theo dõi thread:** Chạy echo server, mở ba client nhưng trì hoãn gửi frame ở hai client. Dùng debugger hoặc thread dump (`jcmd <pid> Thread.print` trên JDK hỗ trợ) để quan sát acceptor thread và handler threads. Giải thích vì sao thread đang chờ `read()` vẫn giữ kết nối dù CPU ít hoạt động.

**Bài 2 — Fragmentation:** Sửa client để gửi 4 byte độ dài ở nhiều lần `write()` khác nhau, rồi gửi payload theo từng phần. Kết quả echo vẫn phải đúng. Giải thích vai trò của `readUnsignedByte()` và `readFully()`.

**Bài 3 — Giới hạn tài nguyên:** Tạo hơn 128 client cùng kết nối nhưng không gửi dữ liệu. Quan sát kết nối bị từ chối/đóng và các handler hết hạn đọc sau 15 giây. Trả lời: “Đã giới hạn thread, liệu đã giới hạn mọi tài nguyên chưa?” Tính thêm chi phí socket, buffer và logging.

**Bài 4 — Chọn kiến trúc:** Một hệ thống có 20.000 kết nối TCP chủ yếu idle, mỗi kết nối gửi vài byte mỗi phút. So sánh ba cách: platform thread per connection, virtual thread per connection và Netty EventLoop. Nêu ảnh hưởng đến memory, độ đơn giản khi viết code, khả năng dùng thư viện blocking và cách đo hiệu năng.

**Bài 5 — Chuyển sang Netty:** Phác thảo `ChannelPipeline` nhận length-prefixed frame tương đương ví dụ Java, chỉ ra handler nào decode, handler nào xử lý và handler nào encode. Giải thích vì sao kết nối idle không cần một EventLoop thread riêng.

## 10. Tự kiểm tra kiến thức

1. Khi `Socket.getInputStream().read()` đang chờ, điều gì xảy ra với thread handler trong mô hình cổ điển?
2. Vì sao TCP không cho phép giả định mỗi lần gọi `write()` tương ứng một message nhận ở server?
3. `ServerSocket.accept()` chạy trên thread nào và có giữ thread handler của những kết nối đã thiết lập không?
4. Vì sao tăng kích thước thread pool không nhất thiết giải quyết được 10.000 kết nối idle?
5. `socket.setSoTimeout()` bảo vệ thao tác nào và còn thiếu các giới hạn gì?
6. Reactor/EventLoop giảm số lượng thread I/O bằng cơ chế nào?
7. Điều gì xảy ra khi chèn lời gọi blocking kéo dài trong `ChannelHandler.channelRead()`?
8. Virtual threads có loại bỏ hoàn toàn giới hạn socket, frame size và bộ đệm mạng không?

Người học đã nắm đúng bản chất khi trả lời được rằng **blocking là hành vi chờ ở lời gọi I/O**, còn **thread per connection là mô hình cấp luồng cho socket**. Netty chuyển việc chờ I/O sang quản lý sự kiện của EventLoop; các luồng xử lý vẫn phải được thiết kế để không chặn EventLoop, quản lý byte buffer và điều tiết tải.

## Tài liệu tham khảo

- [Java SE 21 — ServerSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ServerSocket.html)
- [Java SE 21 — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html)
- [Java SE 21 — DataInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/DataInputStream.html)
- [Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
