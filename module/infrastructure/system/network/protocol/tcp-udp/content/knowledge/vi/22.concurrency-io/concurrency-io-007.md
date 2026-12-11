# Virtual Thread trong Java và yêu cầu kiểm soát số kết nối

Một máy chủ TCP thường phải quản lý nhiều kết nối đồng thời. Với mô hình một platform thread cho mỗi kết nối, mỗi kết nối đang chờ I/O vẫn giữ một OS thread và tài nguyên liên quan. Khi số kết nối tăng lớn, chi phí thread có thể trở thành giới hạn trước khi CPU thực sự bận.

Java Virtual Thread giúp triển khai mô hình thread-per-connection với chi phí thấp hơn. Virtual thread là thread do JVM quản lý; khi nó chờ một số thao tác I/O được hỗ trợ, JVM có thể tạm dừng virtual thread và giải phóng carrier thread để chạy công việc khác. Nhờ đó, mã xử lý kết nối vẫn có thể viết theo kiểu tuần tự, dễ đọc, trong khi máy chủ phục vụ được nhiều kết nối chờ I/O hơn.

Virtual thread không làm tài nguyên máy chủ trở nên vô hạn. Mỗi socket vẫn tiêu thụ file descriptor, bộ đệm kernel, bộ nhớ ứng dụng và trạng thái giao thức. Một kết nối cũng có thể chiếm slot cơ sở dữ liệu, giới hạn API bên ngoài hoặc hàng đợi công việc. Vì vậy, ứng dụng cần giới hạn số kết nối và số thao tác đang sử dụng tài nguyên khan hiếm.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa platform thread và virtual thread.
- Tạo virtual thread bằng API của Java 21 trở lên.
- Dùng mô hình một virtual thread cho mỗi kết nối TCP.
- Giới hạn số kết nối đồng thời bằng Semaphore và chính sách admission control.
- Phân biệt số kết nối đang hoạt động, số request đang xử lý và backlog của TCP listener.
- Giới hạn riêng các tài nguyên như database connection, CPU worker và hàng đợi.
- Quản lý timeout, lỗi và shutdown để giải phóng socket cùng permit đúng cách.
- Hiểu vì sao UDP không có kết nối lâu dài như TCP nhưng vẫn cần giới hạn tải xử lý.

## 1. Platform thread và virtual thread

**Platform thread** thường gắn với một OS thread. JVM lập lịch platform thread thông qua hệ điều hành. Nếu một platform thread chặn trong thao tác I/O, OS thread đó thường phải chờ cho đến khi thao tác tiến triển hoặc kết thúc.

**Virtual thread** là thread được JVM lập lịch trên một nhóm platform thread gọi là carrier threads. Khi virtual thread thực hiện thao tác chặn được JVM hỗ trợ, nó có thể unmount khỏi carrier đang chạy và được mount lại khi có thể tiếp tục. Carrier thread nhờ đó có thể chạy virtual thread khác trong lúc tác vụ trước chờ I/O.

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Lập lịch | Chủ yếu do OS quản lý | JVM lập lịch trên carrier threads |
| Chi phí mỗi thread | Cao hơn; gắn với OS thread | Nhẹ hơn đáng kể trong workload nhiều tác vụ chờ I/O |
| Khi chờ I/O hỗ trợ | Thường giữ OS thread | Thường unmount khỏi carrier |
| CPU-bound | Dùng CPU như các thread khác | Không làm tác vụ tính toán chạy nhanh hơn |
| Mô hình sử dụng | Thread pool có kích thước giới hạn | Thường tạo một virtual thread cho mỗi task |
| Tài nguyên vẫn cần giới hạn | Có | Có; socket, heap, DB, CPU và network vẫn hữu hạn |

Virtual thread được đưa vào sử dụng chính thức trong Java 21. Có thể tạo một thread riêng:

~~~java
Thread thread = Thread.ofVirtual()
    .name("client-handler")
    .start(() -> handleClient());

thread.join();
~~~

Trong server, thường nên dùng executor tạo virtual thread cho từng task:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleClient());
}
~~~

Executor này tạo virtual thread mới cho mỗi task được submit. Nó không phải một pool có kích thước cố định và không tự giới hạn số task đang chạy. Đó là lý do ứng dụng cần cơ chế admission control riêng.

## 2. Vì sao thread-per-connection phù hợp với virtual thread?

Một TCP connection thường có các giai đoạn chờ:

- Chờ client gửi request.
- Chờ thêm byte để hoàn thành frame.
- Chờ client gửi request tiếp theo.
- Chờ một dịch vụ hoặc database phản hồi.
- Chờ socket có thể ghi thêm dữ liệu.

Nếu dùng platform thread cho mỗi connection, số kết nối lớn có thể tạo ra quá nhiều OS thread. Virtual thread giúp giữ cách viết tuần tự mà giảm chi phí của các thread đang chờ I/O.

Mô hình:

~~~text
TCP listener
     |
     | accept()
     v
Admission control
     |
     +---- hết capacity ----> từ chối / đóng socket
     |
     +---- còn capacity ----> tạo virtual thread
                                  |
                                  v
                             xử lý connection
                                  |
                                  v
                              đóng socket
                                  |
                                  v
                             trả lại permit
~~~

Mô hình này phù hợp với các server có nhiều kết nối đồng thời nhưng mỗi kết nối thường dành phần lớn thời gian chờ I/O. Ví dụ: API server, dịch vụ TCP request/response, proxy hoặc gateway có giới hạn tài nguyên rõ ràng.

Virtual thread không tự cải thiện throughput nếu nút thắt nằm ở CPU, database hoặc dịch vụ bên ngoài. Nếu mỗi request thực hiện tính toán nặng, việc tạo thêm virtual thread không tạo thêm năng lực CPU; nó chỉ làm tăng số tác vụ tranh chấp CPU.

## 3. Tạo TCP server dùng virtual thread

Ví dụ dưới đây minh họa server Java 21 dùng một virtual thread cho mỗi kết nối. Phần xử lý echo chỉ để thể hiện vòng đời socket; giao thức thực tế cần parser và framing phù hợp.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class VirtualThreadTcpServer {
    private static final int PORT = 9000;
    private static final int MAX_CONNECTIONS = 500;
    private static final int READ_IDLE_TIMEOUT_MS = 30_000;

    public static void main(String[] args) throws Exception {
        try (ServerSocket listener = new ServerSocket(PORT)) {
            serve(listener, MAX_CONNECTIONS);
        }
    }

    static void serve(ServerSocket listener, int maxConnections)
            throws IOException, InterruptedException {
        if (maxConnections <= 0) {
            throw new IllegalArgumentException("maxConnections must be positive");
        }

        Semaphore connectionSlots = new Semaphore(maxConnections);
        Set<Socket> activeSockets = ConcurrentHashMap.newKeySet();
        ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();

        try {
            while (!listener.isClosed()) {
                Socket client;

                try {
                    client = listener.accept();
                } catch (SocketException e) {
                    if (listener.isClosed()) {
                        break;
                    }
                    throw e;
                }

                // Từ chối ngay nếu đã đạt giới hạn handler connection.
                if (!connectionSlots.tryAcquire()) {
                    closeQuietly(client);
                    continue;
                }

                activeSockets.add(client);

                try {
                    executor.execute(() -> {
                        try (client) {
                            client.setSoTimeout(READ_IDLE_TIMEOUT_MS);
                            handle(client);
                        } catch (SocketTimeoutException e) {
                            System.err.println("Connection idle timeout");
                        } catch (IOException e) {
                            System.err.println("Connection I/O error: " + e);
                        } finally {
                            activeSockets.remove(client);
                            connectionSlots.release();
                        }
                    });
                } catch (RejectedExecutionException e) {
                    activeSockets.remove(client);
                    connectionSlots.release();
                    closeQuietly(client);
                    throw e;
                }
            }
        } finally {
            // Đóng các socket đang hoạt động để đánh thức handler đang chờ I/O.
            activeSockets.forEach(VirtualThreadTcpServer::closeQuietly);

            executor.shutdown();
            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    executor.shutdownNow();

                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Some handlers did not terminate");
                    }
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
                throw e;
            }
        }
    }

    static void handle(Socket client) throws IOException {
        InputStream input = client.getInputStream();
        OutputStream output = client.getOutputStream();
        byte[] buffer = new byte[4096];

        while (true) {
            int count = input.read(buffer);
            if (count == -1) {
                return;
            }

            // Echo minh họa; giao thức thực tế phải xử lý framing và giới hạn payload.
            output.write(buffer, 0, count);
            output.flush();
        }
    }

    static void closeQuietly(Socket socket) {
        try {
            socket.close();
        } catch (IOException ignored) {
            // Cleanup best-effort.
        }
    }
}
~~~

Các điểm cần chú ý:

- newVirtualThreadPerTaskExecutor() tạo virtual thread riêng cho từng handler.
- Semaphore giới hạn số kết nối mà server chấp nhận xử lý đồng thời.
- tryAcquire() không chờ permit. Khi hết capacity, server đóng socket vừa accept.
- Permit được trả lại trong finally, bất kể handler kết thúc bình thường hay do lỗi.
- Nếu executor từ chối task, code trả permit và đóng socket để tránh rò rỉ tài nguyên.
- activeSockets cho phép shutdown đóng các socket đang được handler sử dụng.
- ServerSocket được đóng từ bên điều phối khi cần dừng server; việc đóng listener làm accept() đang chờ thức dậy với lỗi socket.

Ví dụ là khung server để học vòng đời và giới hạn kết nối. Hệ thống thực tế cần thêm xác thực, framing, giới hạn request, logging có cấu trúc, metrics, TLS và xử lý shutdown theo giao thức ứng dụng.

## 4. Semaphore giới hạn điều gì?

Trong ví dụ, một permit đại diện cho một connection handler đang được phục vụ. Nếu giới hạn là 500, server chỉ cho tối đa 500 socket vào phần xử lý. Khi handler kết thúc, permit được trả lại.

Có hai chính sách phổ biến:

**Từ chối khi đầy:** accept connection, thử lấy permit và đóng socket ngay nếu không còn capacity. Client có thể thấy kết nối bị đóng hoặc reset và cần xử lý lỗi tương ứng. Chính sách này phản hồi rõ ràng rằng server đang quá tải, nhưng vẫn có một socket được accept tạm thời trước khi từ chối.

**Backpressure trước accept:** lấy permit trước khi gọi accept. Khi hết permit, listener ngừng nhận kết nối mới; các yêu cầu kết nối mới có thể chờ trong TCP listen backlog. Backlog có giới hạn và không thay thế giới hạn connection handler. Client có thể chờ hoặc timeout khi backlog đầy.

Sơ đồ so sánh:

~~~text
Từ chối khi đầy:
accept() -> tryAcquire()
                 |
                 +-- có permit --> xử lý
                 |
                 +-- hết permit -> close socket

Backpressure trước accept:
acquire permit -> accept() -> xử lý
       |
       +-- hết permit: ngừng accept, backlog nhận kết nối chờ
~~~

Chọn chính sách theo giao thức và trải nghiệm client. Dù chọn cách nào, cần đặt giới hạn backlog, timeout kết nối và quan sát số kết nối đang hoạt động.

Semaphore không phải rate limiter. Nó giới hạn số tác vụ đồng thời, còn rate limiter giới hạn số kết nối hoặc request mới trong một khoảng thời gian. Một client có thể mở rồi đóng hàng nghìn kết nối trong một phút dù số kết nối đồng thời luôn thấp; trường hợp này cần giới hạn tốc độ riêng.

## 5. Không chỉ giới hạn số connection

Giới hạn connection là một lớp bảo vệ. Mỗi connection có thể sử dụng thêm tài nguyên khác, vì vậy không nên giả định một con số duy nhất sẽ bảo vệ toàn bộ server.

| Tài nguyên | Rủi ro khi không giới hạn | Cách kiểm soát |
|---|---|---|
| Socket và file descriptor | Hết descriptor hoặc socket kernel | Giới hạn connection, kiểm tra OS limit |
| Heap và buffer | Mỗi client giữ buffer lớn hoặc gửi dữ liệu chậm | Giới hạn frame, buffer và số request đang chờ |
| Database connection | Nhiều handler cùng chờ hoặc chiếm hết pool DB | Dùng DB pool có kích thước hữu hạn |
| CPU | Nhiều tác vụ tính toán cạnh tranh | Dùng bounded CPU executor hoặc semaphore CPU |
| API bên ngoài | Quá nhiều request đồng thời tới dependency | Giới hạn riêng theo dịch vụ hoặc tenant |
| Outbound queue | Client đọc chậm làm dữ liệu chờ gửi tăng | Giới hạn queue, áp dụng backpressure |
| Băng thông và socket buffer | Tải mạng và bộ đệm tăng | Giới hạn tốc độ, kích thước thông điệp |
| Bộ nhớ theo connection | Session lưu trạng thái hoặc cache lớn | Idle timeout, session cap và quota |

Ví dụ, server có thể cho phép 500 TCP connections nhưng chỉ có 40 database connections. Nếu tất cả 500 handler cùng truy vấn database và chờ lấy connection, nhiều virtual thread vẫn bị treo ở pool DB. Đây không phải vấn đề thread; đó là giới hạn của dependency.

Có thể dùng một semaphore riêng cho database:

~~~java
private static final Semaphore DB_SLOTS = new Semaphore(40);

Result queryDatabase(Request request) throws InterruptedException {
    if (!DB_SLOTS.tryAcquire()) {
        throw new ServiceOverloadedException("Database capacity reached");
    }

    try {
        return databaseClient.query(request);
    } finally {
        DB_SLOTS.release();
    }
}
~~~

Trong ứng dụng thực tế, pool database thường đã quản lý số connection của nó. Không nên thêm semaphore trùng lặp nếu không có chính sách rõ ràng; điều quan trọng là tổng số request chờ DB phải được kiểm soát và có deadline.

## 6. Virtual thread không phải CPU thread pool

Virtual thread hữu ích khi tác vụ thường chờ I/O. Khi code chạy CPU-bound, virtual thread vẫn cần carrier thread và CPU để thực thi. Tạo hàng chục nghìn tác vụ tính toán không làm máy có thêm lõi xử lý.

Một cách tổ chức hợp lý:

- Dùng virtual thread cho request hoặc connection có nhiều bước blocking I/O.
- Dùng pool có kích thước giới hạn cho công việc CPU-bound nặng.
- Giới hạn đồng thời khi gọi database, file service hoặc API bên ngoài.
- Không tạo queue vô hạn chứa request đã vượt deadline.
- Dùng backpressure để ngừng nhận hoặc giảm tốc độ khi downstream không theo kịp.

Ví dụ minh họa tách CPU executor:

~~~java
ExecutorService cpuExecutor =
    Executors.newFixedThreadPool(Runtime.getRuntime().availableProcessors());

ExecutorService ioExecutor =
    Executors.newVirtualThreadPerTaskExecutor();

try {
    // I/O blocking được thực hiện trên virtual thread.
    Future<Response> response = ioExecutor.submit(() -> fetchFromNetwork());

    // Tác vụ tính toán nặng được đưa vào pool CPU có kích thước hữu hạn.
    Future<Summary> summary = cpuExecutor.submit(() -> computeSummary(data));

    // Caller cần áp dụng deadline khi chờ các kết quả.
} finally {
    ioExecutor.close();
    cpuExecutor.shutdown();
}
~~~

Đây chỉ là minh họa phân chia loại công việc. Ứng dụng thực tế phải chờ hoặc hủy các task theo deadline và đóng executor theo lifecycle của dịch vụ. Không nên tạo executor mới cho từng request; executor và pool tài nguyên nên thuộc về phạm vi quản lý của server.

## 7. Timeout và giới hạn thời gian sống của connection

Virtual thread làm việc chờ I/O rẻ hơn, nhưng một client có thể giữ connection mở rất lâu mà không gửi dữ liệu. Hàng nghìn kết nối idle vẫn tiêu thụ socket, file descriptor, kernel memory và trạng thái ứng dụng.

Cần phân biệt:

- **Read idle timeout:** thời gian tối đa chờ dữ liệu mới trong một lần đọc.
- **Request deadline:** tổng thời gian cho một request hoặc thao tác nghiệp vụ.
- **Connection lifetime:** thời gian tối đa một connection được phép tồn tại.
- **Admission limit:** số connection được phép hoạt động đồng thời.
- **Rate limit:** tốc độ tạo connection hoặc gửi request mới.

Trong Java Socket, setSoTimeout() đặt thời gian chờ cho thao tác đọc blocking. Nó không phải timeout tổng thể của connection và không đặt write timeout. Nếu client gửi một byte trước mỗi lần timeout, connection có thể tồn tại lâu hơn nhiều so với giá trị SO_TIMEOUT.

Ví dụ:

~~~java
try (Socket client = listener.accept()) {
    client.setSoTimeout(30_000);

    // Mỗi lần read có thể chờ tối đa 30 giây.
    // Request deadline hoặc connection lifetime cần được quản lý riêng.
    handle(client);
}
~~~

Đối với giao thức có nhiều request trên một connection, cần đặt deadline cho từng request và giới hạn thời gian idle giữa các request. Cũng nên giới hạn kích thước header, body và thời gian nhận một frame để chống slow-client behavior.

## 8. Virtual thread, pinning và ThreadLocal

Virtual thread thường unmount khỏi carrier khi chặn trong các API I/O được JVM hỗ trợ. Tuy nhiên, một số hoạt động có thể khiến virtual thread giữ carrier trong lúc chặn; hiện tượng này gọi là **pinning**.

Hành vi pinning phụ thuộc phiên bản JDK và loại thao tác. Với các phiên bản có thể pin khi blocking trong vùng synchronized hoặc native method, hãy tránh giữ monitor lâu quanh I/O blocking. Không giữ khóa chung trong lúc chờ network hoặc database nếu có thể thiết kế lại.

Có thể dùng Java Flight Recorder để quan sát sự kiện liên quan virtual thread, bao gồm jdk.VirtualThreadPinned trên các phiên bản JDK cung cấp sự kiện này. Hãy kiểm tra tài liệu của đúng JDK đang triển khai vì cơ chế pinning và công cụ quan sát thay đổi theo phiên bản.

Virtual thread cũng có thể mang ThreadLocal riêng. Nếu tạo rất nhiều virtual thread và mỗi thread giữ cache hoặc object lớn trong ThreadLocal, tổng heap vẫn có thể tăng mạnh. Không nên dùng ThreadLocal để giữ tài nguyên nặng lâu dài trên mọi virtual thread; ưu tiên truyền context rõ ràng hoặc cơ chế context phù hợp với phiên bản Java.

## 9. UDP và giới hạn concurrency

UDP không có connection handshake và trạng thái kết nối lâu dài ở tầng giao thức như TCP. Một UDP server thường bind một socket rồi nhận nhiều datagram từ nhiều địa chỉ nguồn.

Điều đó không có nghĩa server UDP không cần giới hạn tải. Nếu tạo một virtual thread mới cho mỗi datagram mà không giới hạn, sender có thể làm server tạo quá nhiều task, giữ payload trong heap hoặc làm đầy hàng đợi downstream.

Một mô hình thường dùng:

1. Một hoặc một số receiver thread đọc datagram từ socket.
2. Kiểm tra kích thước, địa chỉ nguồn và cấu trúc thông điệp.
3. Đưa công việc vào hàng đợi có giới hạn hoặc lấy permit xử lý.
4. Nếu hết capacity, áp dụng chính sách drop, phản hồi overload hoặc giảm tốc độ theo giao thức.
5. Worker giải phóng permit và buffer sau khi xử lý.

Không nên tạo một thread cho mỗi datagram nếu tốc độ đến có thể cao và không có admission control. UDP không có flow control tích hợp; ứng dụng và giao thức tầng trên phải định nghĩa cách phản ứng khi receiver quá tải.

Với cả TCP và UDP, giới hạn cần đặt ở nơi tài nguyên được tiêu thụ: connection, request, database, CPU, outbound call và queue. Một giới hạn duy nhất không bảo vệ được mọi tầng.

## 10. Theo dõi và kiểm thử giới hạn kết nối

Một server cần đo các chỉ số để biết giới hạn có phù hợp hay không:

| Chỉ số | Ý nghĩa |
|---|---|
| Active connections | Số socket đang được phục vụ |
| Rejected connections | Số kết nối bị từ chối do hết permit |
| Virtual threads active | Số virtual thread đang chạy hoặc chờ |
| Request latency | Thời gian xử lý request, gồm p50/p95/p99 |
| Read idle timeout | Số connection bị đóng do không gửi dữ liệu |
| DB pool wait time | Thời gian handler chờ database connection |
| Queue depth | Số công việc đang chờ xử lý |
| Open file descriptors | Mức sử dụng descriptor của tiến trình |
| Heap usage | Bộ nhớ ứng dụng đang dùng |
| CPU utilization | Mức sử dụng CPU và áp lực tính toán |

Kiểm thử nên tăng số client theo từng mức, không chỉ chạy một lần với số lượng lớn. Quan sát độ trễ p95/p99, số connection bị từ chối, heap, file descriptor và thời gian chờ DB. Giới hạn nên được chọn từ capacity thực tế và mục tiêu dịch vụ, có headroom cho spike và tác vụ nền.

Một số tình huống nên kiểm thử:

- Nhiều client kết nối nhưng không gửi dữ liệu.
- Client gửi request chậm từng byte.
- Client ngắt kết nối giữa frame.
- Handler bị chậm do database hoặc API bên ngoài.
- Connection đạt giới hạn và client mới bị từ chối.
- Server shutdown khi còn nhiều connection đang hoạt động.
- UDP receiver nhận datagram nhanh hơn tốc độ xử lý.

Dùng tcpdump hoặc Wireshark để xác nhận handshake, FIN/RST và retransmission; dùng metrics ứng dụng để biết handler có đang chờ DB, CPU hay queue. Bản capture mạng không thể thay thế số liệu về heap, thread hoặc trạng thái database.

## 11. Những nhầm lẫn thường gặp

- **Virtual thread là OS thread nhẹ hơn.** Sai; virtual thread do JVM quản lý và được lập lịch trên carrier platform threads.
- **Có virtual thread thì không cần giới hạn connection.** Sai; socket, descriptor, heap, database và băng thông vẫn hữu hạn.
- **newVirtualThreadPerTaskExecutor() tự giới hạn số task.** Sai; executor tạo virtual thread cho mỗi task được submit, không phải pool có capacity cố định.
- **Nên pool virtual thread giống platform thread.** Thường không cần; tạo virtual thread theo task và giới hạn tài nguyên khan hiếm ở nơi sử dụng.
- **Virtual thread làm CPU-bound task nhanh hơn.** Sai; số lõi CPU không tăng.
- **Semaphore giới hạn tốc độ kết nối mới.** Không; semaphore giới hạn đồng thời. Rate limiter mới giới hạn số lần trong một khoảng thời gian.
- **TCP listen backlog là số connection handler tối đa.** Sai; backlog là hàng đợi kết nối chờ accept, không phải giới hạn handler đang chạy.
- **SO_TIMEOUT là deadline tổng thể.** Sai; nó giới hạn một lần đọc blocking, không tự giới hạn tổng thời gian request hoặc thời gian ghi.
- **UDP không có connection nên không cần concurrency control.** Sai; xử lý datagram vẫn tiêu thụ CPU, heap, queue và tài nguyên downstream.

## Kết luận

Virtual thread trong Java cho phép viết server theo mô hình một thread cho mỗi connection mà giảm chi phí của các tác vụ đang chờ I/O. Nhưng virtual thread không tạo thêm socket, heap, database connection, CPU hay băng thông. Hãy kết hợp virtual thread executor với admission control, semaphore, rate limit, deadline, giới hạn buffer và quản lý shutdown. Đo active connection, rejection, latency và tài nguyên downstream để chọn capacity phù hợp. Với UDP, dù không có connection lâu dài, receiver vẫn cần giới hạn số tác vụ và hàng đợi để tránh quá tải.
