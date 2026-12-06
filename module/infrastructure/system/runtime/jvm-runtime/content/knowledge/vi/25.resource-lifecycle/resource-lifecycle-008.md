# Giới hạn file descriptor, kết nối và tài nguyên hệ điều hành

Một Java process có thể còn nhiều heap memory nhưng vẫn không mở được file, tạo socket hoặc nhận thêm kết nối. Nguyên nhân là process và hệ điều hành quản lý nhiều loại tài nguyên hữu hạn bên ngoài Java heap: file descriptor, socket, TCP port, connection pool, native memory, thread và handle. Garbage collector không tăng các giới hạn này và cũng không tự sửa một resource leak.

Trên Linux và các hệ Unix, file descriptor (FD) là một số nguyên nhỏ không âm đại diện cho một tài nguyên đang mở trong process. File, socket, pipe và một số đối tượng kernel đều có thể được truy cập qua FD. Trên Windows, mô hình phổ biến là kernel handle và socket handle; khái niệm và công cụ quan sát khác nhau nhưng nguyên tắc vẫn giống nhau: tài nguyên hệ điều hành có giới hạn và cần lifecycle rõ ràng.

Bài học này giúp bạn hiểu giới hạn ở cấp process, user và hệ thống; phân biệt FD limit với TCP port exhaustion và connection-pool exhaustion; tính ngân sách kết nối; cấu hình Java timeout, close và backpressure; rồi chẩn đoán bằng công cụ Linux/Windows và JVM.

Sau bài học, bạn có thể:

- Giải thích file descriptor và handle được process sử dụng như thế nào.
- Phân biệt soft/hard `RLIMIT_NOFILE`, giới hạn toàn hệ thống và giới hạn container.
- Nhận diện các TCP state thường gặp như `ESTABLISHED`, `TIME_WAIT` và `CLOSE_WAIT`.
- Phân biệt cạn FD, cạn ephemeral port, backlog quá tải và connection pool hết chỗ.
- Lập ngân sách FD/socket/connection cho một Java service.
- Dùng try-with-resources, timeout, connection pool và admission control để giới hạn tài nguyên.
- Điều tra bằng `/proc`, `lsof`, `ss`, `netstat`, PowerShell và JVM diagnostics.
- Xây dựng quy trình xử lý lỗi “Too many open files” và connection exhaustion.

## 1. Những tài nguyên hệ điều hành mà Java process sử dụng

Java API trừu tượng hóa nhiều chi tiết hệ điều hành, nhưng các thao tác I/O vẫn tiêu thụ tài nguyên thật.

| Tài nguyên | Ví dụ | Giới hạn hoặc rủi ro |
|---|---|---|
| File descriptor/handle | File, log, socket, pipe | Process hoặc OS hết slot mở |
| TCP connection | HTTP client, JDBC, server socket | FD, port, memory, peer capacity |
| Ephemeral port | Port tạm cho outbound connection | Port range và TCP tuple exhaustion |
| Listen backlog | Kết nối chờ được accept | Queue đầy, client retry hoặc timeout |
| Native memory | Direct buffer, JNI, TLS | Native allocation failure hoặc RSS tăng |
| OS thread | Platform thread, native worker | Thread/process limit, native stack memory |
| Kernel socket buffers | Send/receive buffer | Kernel memory pressure |
| Connection pool slot | JDBC/HTTP client pool | Request chờ hoặc timeout khi pool hết |

Các giới hạn này độc lập tương đối. Ví dụ, tăng `RLIMIT_NOFILE` có thể cho phép process mở nhiều socket hơn, nhưng không tăng capacity của database hoặc số ephemeral port khả dụng.

### 1.1. Heap còn trống không có nghĩa còn FD

Một process có thể:

- Heap used chỉ 40%.
- GC pause ổn định.
- CPU không cao.
- Nhưng mở file mới thất bại vì đã chạm `RLIMIT_NOFILE`.

Đây không phải vấn đề heap allocation. Tăng `-Xmx` không sửa được lỗi file descriptor exhaustion.

### 1.2. Virtual thread không loại bỏ giới hạn OS

Virtual thread giúp quản lý concurrency của task chờ I/O hiệu quả hơn trong nhiều trường hợp. Nhưng mỗi socket đang mở vẫn cần tài nguyên kernel và thường cần một FD/handle. Nếu tạo quá nhiều kết nối outbound, process vẫn có thể cạn FD hoặc ephemeral port.

## 2. File descriptor trên Linux/Unix

File descriptor là một chỉ số trong bảng descriptor của process. Các FD thường gặp:

- `0`: standard input.
- `1`: standard output.
- `2`: standard error.
- Các FD tiếp theo: file, socket, pipe, event descriptor và resource khác.

FD là process-local. Hai process có thể cùng có FD số 12 nhưng chúng đại diện cho tài nguyên khác nhau.

### 2.1. FD không phải tên file

Khi gọi `open()`, kernel tạo một open file description và trả về FD. FD là reference trong bảng của process tới đối tượng kernel tương ứng. Tên path có thể bị rename hoặc unlink trong khi FD vẫn đang mở.

Vì vậy, chỉ nhìn danh sách file trong thư mục không cho biết process đang giữ bao nhiêu file handle.

### 2.2. Một FD có thể đại diện cho socket

Trên Linux, socket cũng được truy cập qua file descriptor. Vì vậy, một process mở nhiều HTTP connections có thể tiêu thụ FD giống như khi mở nhiều file.

Một lệnh `lsof -p <pid>` có thể hiển thị file thường, socket, pipe và nhiều loại FD khác.

### 2.3. FD được giải phóng khi nào?

Khi application gọi close trên resource tương ứng, FD thường được giải phóng khỏi bảng descriptor của process. Nếu nhiều FD hoặc process cùng tham chiếu underlying open file description, tài nguyên kernel chỉ được giải phóng khi reference cuối cùng đóng.

Đừng dùng việc biến Java wrapper object trở nên unreachable làm cơ chế đóng FD. Hãy gọi close theo ownership contract.

## 3. Soft limit và hard limit: RLIMIT_NOFILE

Trên Linux, giới hạn FD cho process thường được biểu diễn bởi `RLIMIT_NOFILE`.

- **Soft limit:** ngưỡng hiện hành mà process bị giới hạn khi mở FD.
- **Hard limit:** mức tối đa soft limit có thể được nâng lên bởi process không có quyền phù hợp.

Xem trong shell:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Đặt soft limit trong shell hiện tại (nếu hard limit cho phép):

~~~bash
ulimit -n 65535
~~~

Giá trị chỉ áp dụng cho shell và process con được khởi chạy từ shell đó. Nó không tự thay đổi process Java đang chạy hoặc service do systemd quản lý.

### 3.1. Kiểm tra giới hạn của một process cụ thể

~~~bash
cat /proc/<pid>/limits
~~~

Tìm dòng `Max open files`. Đây là bằng chứng trực tiếp hơn so với `ulimit` trong terminal hiện tại, vì shell của bạn có thể có limits khác với service process.

### 3.2. Thay đổi limit qua systemd

Với service do systemd quản lý, cấu hình có thể đặt trong unit hoặc drop-in:

~~~ini
[Service]
LimitNOFILE=65535
~~~

Sau khi thay đổi unit, cần reload systemd và restart service theo quy trình vận hành của môi trường. Kiểm tra lại `/proc/<pid>/limits` sau khi process mới khởi chạy.

Không mặc định đặt limit cực lớn. Mỗi FD mở vẫn tiêu thụ tài nguyên kernel và memory. Chọn limit dựa trên capacity, usage thực tế và giới hạn hệ thống.

### 3.3. Limit toàn hệ thống

Linux còn có các giới hạn file handle toàn hệ thống. Có thể quan sát:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

`file-max` liên quan đến số file handles được cấp phát trên toàn hệ thống. `file-nr` báo số handle đã cấp phát, số handle không còn dùng nhưng vẫn được cấp phát theo cách kernel báo cáo, và giới hạn tối đa; cách hiển thị có thể phụ thuộc kernel.

Phân biệt:

- `RLIMIT_NOFILE`: giới hạn cho từng process.
- `fs.file-max`: giới hạn file handles ở cấp hệ thống.

Tăng process limit không sửa được tình trạng kernel đã chạm giới hạn toàn hệ thống.

## 4. Container và process limits

Trong container, cần phân biệt giới hạn nhìn thấy bên trong container với giới hạn của host.

Các nhóm giới hạn có thể liên quan:

- RLIMIT của process.
- cgroup memory limit.
- cgroup PID limit.
- CPU quota.
- Network namespace và port range.
- File descriptors và kernel resources trên host.

### 4.1. PID limit không phải FD limit

cgroup PID controller giới hạn số task/process mà cgroup có thể tạo. Trên Linux, thread cũng được tính vào task count trong nhiều ngữ cảnh của PID controller.

Một ứng dụng có thể chạm PID limit khi tạo quá nhiều platform threads dù FD vẫn còn. Ngược lại, ứng dụng có thể cạn FD dù số thread thấp.

### 4.2. Memory limit và native memory

Container memory limit tính đến memory mà cgroup accounting theo dõi, không chỉ Java heap. Native memory, thread stack, direct buffer, metaspace và một số kernel-accounted memory có thể làm process bị OOM kill dù `-Xmx` chưa chạm mức tối đa.

### 4.3. Kiểm tra từ bên trong container

~~~bash
cat /proc/self/limits
cat /proc/self/cgroup
cat /proc/self/status
~~~

Đối với cgroup v2, các file như `memory.max`, `pids.max` và `cpu.max` có thể nằm dưới mount point cgroup tương ứng. Vị trí phụ thuộc container runtime và namespace.

Không đọc một path cố định rồi giả định mọi cluster dùng cùng layout. Xác định cgroup path của process trước khi kết luận.

## 5. TCP connection và socket lifecycle

Một TCP connection được nhận diện bởi bộ bốn:

- Source IP.
- Source port.
- Destination IP.
- Destination port.

Với TCP, một process có thể mở nhiều connection tới cùng server miễn là các tuple khác nhau và các giới hạn tài nguyên cho phép.

### 5.1. Một số TCP state thường gặp

| State | Ý nghĩa khái quát | Điều cần kiểm tra |
|---|---|---|
| `LISTEN` | Socket server đang chờ connection | Accept loop, backlog, server capacity |
| `SYN-SENT` | Client đã gửi SYN và chờ phản hồi | Network, firewall, peer availability |
| `SYN-RECV` | Server đã nhận SYN và chờ hoàn tất handshake | SYN backlog, traffic burst |
| `ESTABLISHED` | Connection đã thiết lập | Active/idle connection và pool usage |
| `FIN-WAIT-1/2` | Local endpoint đang trong quá trình đóng | Close sequence và peer behavior |
| `CLOSE-WAIT` | Peer đã đóng; local application chưa đóng socket | Ứng dụng có quên close không |
| `LAST-ACK` | Chờ xác nhận FIN cuối | TCP close progression |
| `TIME-WAIT` | Endpoint chờ để bảo đảm TCP close an toàn | Connection churn, port reuse và traffic pattern |

TCP state là trạng thái protocol, không tự kết luận application leak. Cần đối chiếu socket owner, thời gian tồn tại và code lifecycle.

### 5.2. CLOSE_WAIT

`CLOSE_WAIT` thường xuất hiện khi peer đã gửi FIN và local TCP stack đã nhận, nhưng application local chưa đóng socket. Nếu số lượng CLOSE_WAIT tăng liên tục và tồn tại lâu, kiểm tra:

- Code path không gọi close.
- Reader/writer wrapper không được đóng.
- Connection bị giữ trong collection hoặc ThreadLocal.
- Exception path bỏ qua cleanup.
- Pool/client không release connection.

Một số CLOSE_WAIT ngắn trong quá trình xử lý là bình thường; vấn đề là số lượng và thời gian tồn tại tăng không kiểm soát.

### 5.3. TIME_WAIT

`TIME_WAIT` là một phần bình thường của TCP lifecycle sau khi endpoint chủ động đóng connection trong một số close sequence. Nó giúp xử lý segment cũ và bảo đảm kết nối cũ không gây nhầm lẫn với kết nối mới.

Nhiều TIME_WAIT không nhất thiết là FD leak trong application; socket đã đóng ở process có thể vẫn có TCP state được kernel duy trì. Nhưng connection churn lớn có thể làm tăng áp lực lên port range và kernel state.

Không nên tắt hoặc rút ngắn TIME_WAIT một cách tùy tiện. Trước hết, kiểm tra connection reuse, keep-alive, pool behavior và traffic pattern.

## 6. Ephemeral ports và outbound connection exhaustion

Khi client tạo outbound TCP connection mà không bind source port cụ thể, OS thường chọn một ephemeral port từ dải cấu hình.

Trên Linux, xem dải port:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

Nếu ứng dụng mở/đóng connection liên tục tới cùng một destination, các tuple và TIME_WAIT state có thể làm port reuse bị hạn chế trong một khoảng thời gian. Khi đó, tạo connection mới có thể thất bại dù process vẫn còn FD.

### 6.1. Dấu hiệu port exhaustion

Có thể gặp:

- Lỗi bind hoặc connect liên quan đến địa chỉ/port không khả dụng.
- Connection creation thất bại khi traffic tăng mạnh.
- Nhiều socket TIME_WAIT.
- Số lượng outbound connections tăng cao.
- FD count chưa chạm process limit nhưng connect vẫn lỗi.

Thông báo lỗi cụ thể phụ thuộc OS, network stack, client library và tình huống.

### 6.2. Connection reuse

HTTP keep-alive và connection pooling giúp tái sử dụng TCP connection thay vì tạo một connection mới cho mỗi request.

Với database, connection pool giữ số physical connections có giới hạn và cho request mượn/trả connection.

Connection reuse có thể giảm:

- TCP handshake overhead.
- TLS handshake overhead.
- Connection churn và TIME_WAIT.
- Áp lực ephemeral port.
- Áp lực lên downstream accept queue.

Nhưng pool quá lớn có thể làm downstream quá tải. Reuse cần đi cùng pool sizing, idle timeout, max lifetime và health check phù hợp.

## 7. Listen backlog và accept loop

Server socket có một hàng đợi liên quan đến các connection đang chờ được application accept. Trong Java, server có thể tạo socket với backlog:

~~~java
ServerSocket server = new ServerSocket(port, 256);
~~~

Backlog là một hint/giới hạn yêu cầu cho hàng đợi connection pending; giới hạn thực tế chịu ảnh hưởng của OS và cấu hình kernel.

### 7.1. Backlog không phải worker pool size

Backlog giữ connection chờ accept trong một khoảng thời gian. Worker pool xử lý các connection/request sau khi application accept. Hai giới hạn khác nhau:

- Backlog quá nhỏ: burst connection có thể bị từ chối hoặc retry trước khi accept.
- Worker pool quá nhỏ: application accept được connection nhưng không xử lý kịp.
- Dependency pool quá nhỏ: request đã vào worker nhưng chờ database/HTTP client.

### 7.2. Linux backlog settings

Một số cấu hình liên quan:

~~~bash
cat /proc/sys/net/core/somaxconn
cat /proc/sys/net/ipv4/tcp_max_syn_backlog
~~~

`somaxconn` giới hạn backlog accept được kernel cho phép theo cấu hình. `tcp_max_syn_backlog` liên quan đến queue của các connection chưa hoàn tất handshake. Chi tiết behavior phụ thuộc kernel version và syncookie settings.

Không tăng backlog một cách máy móc. Nếu application accept/handle không kịp, backlog lớn chỉ có thể làm thời gian chờ dài hơn và giữ nhiều state hơn.

### 7.3. Accept loop phải tiếp tục tiến triển

Server phải accept connection đủ nhanh và chuyển công việc tới executor có giới hạn. Nếu accept loop bị block vì xử lý request trực tiếp hoặc chờ dependency, backlog có thể đầy.

Một thiết kế thường gặp:

1. Accept connection.
2. Áp dụng admission control.
3. Chuyển xử lý vào executor phù hợp.
4. Đặt timeout và giới hạn connection.
5. Close socket khi hoàn tất hoặc bị hủy.

## 8. Connection pool là một giới hạn độc lập

Một service có thể còn FD và ephemeral port nhưng không lấy được connection từ JDBC hoặc HTTP pool.

Các chỉ số quan trọng:

- Maximum pool size.
- Active/borrowed connections.
- Idle/available connections.
- Pending/waiting borrowers.
- Acquire latency.
- Usage duration.
- Timeout/rejection.

### 8.1. JDBC pool

Nếu pool có maximum 40 connections, tối đa khoảng 40 borrowed connections có thể hoạt động cùng lúc theo cấu hình. Request khác phải chờ hoặc timeout.

Khi `Connection.close()` được gọi trên pooled connection, thường connection được trả về pool thay vì physical TCP connection đóng ngay.

### 8.2. HTTP client pool

HTTP client có thể giới hạn:

- Tổng số connections.
- Số connections mỗi route/host.
- Số requests đồng thời trên một connection với HTTP/2.
- Số pending requests.
- Connection acquisition timeout.

Không coi một “HTTP connection” luôn tương đương một request. HTTP/2 có thể multiplex nhiều stream trên một TCP connection.

### 8.3. Connection pool không phải hàng đợi vô hạn

Khi pool hết slot, cần xác định:

- Request chờ bao lâu?
- Queue có bounded không?
- Khi quá tải có reject/load shed không?
- Timeout có được truyền từ request deadline không?
- Có retry tạo thêm áp lực không?

Một pool có pending queue không giới hạn có thể chuyển resource exhaustion thành latency và heap growth.

## 9. Lập ngân sách file descriptor và connection

Trước khi đặt giới hạn, ước lượng resource usage của một instance.

Ví dụ ngân sách minh họa:

| Thành phần | FD dự kiến |
|---|---:|
| stdin/stdout/stderr, runtime và log files | 30 |
| HTTP server listening sockets | 4 |
| JDBC connections | 40 |
| Outbound HTTP connections | 120 |
| DNS/metrics/tracing/other sockets | 30 |
| Files, pipes và transient operations | 80 |
| Tổng baseline/peak ước lượng | 304 |
| Reserve cho burst, rotation và diagnostics | 196 |
| Limit mục tiêu minh họa | 500 |

Các số trên chỉ là ví dụ. Hãy đo actual process, tính số instance và traffic peak, rồi chọn reserve phù hợp.

### 9.1. Công thức ngân sách

Một cách lập ngân sách:

~~~text
FD_budget =
    runtime_and_logs
  + inbound_listeners_and_connections
  + outbound_http_connections
  + database_connections
  + files_and_pipes
  + transient_and_diagnostic_reserve
~~~

Đặt process limit lớn hơn peak dự kiến với khoảng dự phòng hợp lý. Không đặt limit bằng đúng baseline; rotation, deployment overlap, traffic spike và diagnostics có thể cần thêm FD.

### 9.2. Nhân theo số instance

Nếu mỗi instance mở tối đa 40 DB connections và deployment chạy 8 instances, database có thể phải chịu tới 320 connections chỉ từ service này, chưa tính service khác, migration, admin và monitoring.

Tính capacity ở cấp downstream:

~~~text
total_possible_connections =
    max_connections_per_instance * max_instance_count
~~~

Tính cả rolling deployment nếu old và new replicas cùng tồn tại. Pool size per instance cần phù hợp capacity toàn hệ thống.

### 9.3. Little's Law và concurrency

Little's Law:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput/arrival rate trung bình.
- \(W\): thời gian trung bình một request ở trong hệ thống.

Ví dụ, nếu arrival rate là 200 requests/second và thời gian giữ connection trung bình là 0,1 second, số connection đồng thời trung bình theo workload đó xấp xỉ:

\[
L = 200 \times 0.1 = 20
\]

Đây là concurrency trung bình theo giả định ổn định, không phải pool size tối đa cần cấu hình. Cần tính burst, tail latency, transaction time và downstream limits.

### 9.4. Giới hạn ở đúng tầng

- FD limit bảo vệ process khỏi mở quá nhiều OS handles.
- Connection pool giới hạn resource cụ thể.
- Admission control giới hạn tổng request in-flight.
- Rate limiter giới hạn tốc độ gọi dependency.
- Timeout giới hạn thời gian chờ.
- Backpressure/load shedding xử lý khi offered load vượt capacity.

Không dùng một giới hạn duy nhất để giải quyết mọi dạng exhaustion.

## 10. Java API: quản lý file và socket đúng lifecycle

### 10.1. File I/O

~~~java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws java.io.IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        long count = 0;
        while (reader.readLine() != null) {
            count++;
        }
        return count;
    }
}
~~~

Try-with-resources đóng reader trên cả success và exception path. Reader wrapper đóng stream/file resource bên dưới theo contract của API.

### 10.2. Outbound socket với connect/read timeout

~~~java
import java.net.InetSocketAddress;
import java.net.Socket;
import java.io.IOException;

static void connect(String host, int port) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 1_000);
        socket.setSoTimeout(2_000);
        // Gửi/nhận dữ liệu theo protocol.
    }
}
~~~

`connect(..., timeout)` giới hạn thời gian thiết lập kết nối. `setSoTimeout()` đặt timeout cho thao tác đọc blocking trên socket. Hai timeout này không phải deadline tổng thể cho toàn bộ request.

### 10.3. HTTP client

Với Java `HttpClient`, có thể cấu hình connect timeout và request timeout:

~~~java
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.invalid/health"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

Trong ứng dụng thật, tái sử dụng HttpClient thay vì tạo client mới cho mỗi request để tận dụng connection reuse. Đọc body và đóng/giải phóng stream body đúng contract nếu dùng streaming body handler.

### 10.4. JDBC

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "select id from orders where id = ?")) {
    statement.setLong(1, orderId);
    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getLong(1);
        }
    }
}
~~~

Connection được trả về pool khi close. Không giữ connection trong lúc chờ một HTTP call không liên quan tới transaction.

## 11. Admission control và backpressure

Virtual threads giúp tạo nhiều task chờ, nhưng không nên để ingress nhận vô hạn request. Cần giới hạn tổng công việc đang in-flight.

### 11.1. Giới hạn request trước khi tạo task

~~~java
import java.util.concurrent.*;

final class RequestAdmission implements AutoCloseable {
    private final Semaphore permits = new Semaphore(500);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean submit(Runnable task) {
        if (!permits.tryAcquire()) {
            return false;
        }

        try {
            executor.submit(() -> {
                try {
                    task.run();
                } finally {
                    permits.release();
                }
            });
            return true;
        } catch (RuntimeException e) {
            permits.release();
            throw e;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
~~~

Ví dụ minh họa admission gate. Production code cần định nghĩa HTTP status khi reject, metrics, shutdown behavior và đảm bảo task lifecycle được quản lý.

### 11.2. Giới hạn từng dependency

Có thể dùng semaphore hoặc pool để giới hạn DB/API riêng. Một request có thể được admission nhưng vẫn phải chờ resource cụ thể. Hãy đặt timeout cho việc acquire permit và truyền deadline của request.

### 11.3. Không tạo queue kép không giới hạn

Nếu ingress queue, executor queue và connection-pool pending queue đều không giới hạn, request có thể chờ qua nhiều tầng, giữ payload/context và hết deadline trước khi bắt đầu làm việc.

Chọn một chiến lược overload rõ ràng:

- Reject sớm.
- Queue bounded.
- Timeout acquisition.
- Giảm tải theo tenant/route.
- Retry có budget và backoff.
- Load shedding khi dependency quá tải.

## 12. Chẩn đoán trên Linux

Khi service gặp lỗi mở file hoặc tạo socket, hãy lấy dữ liệu từ đúng PID.

### 12.1. Kiểm tra process limits

~~~bash
cat /proc/<pid>/limits
~~~

Tìm `Max open files` để biết soft/hard limit của process đang chạy.

### 12.2. Đếm FD

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

Danh sách chi tiết:

~~~bash
ls -l /proc/<pid>/fd
~~~

Một FD symlink có thể trỏ tới file path, socket inode, pipe hoặc resource khác.

### 12.3. Dùng lsof

~~~bash
lsof -p <pid>
lsof -p <pid> -a -i
lsof -p <pid> | wc -l
~~~

Nhóm theo loại resource:

~~~bash
lsof -p <pid> | grep TCP
lsof -p <pid> | grep REG
~~~

Output có thể bị giới hạn bởi quyền truy cập và namespace. Một số FD có thể biến mất giữa lúc snapshot được tạo.

### 12.4. Xem socket state

~~~bash
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -s
~~~

`-t` lọc TCP, `-a` hiển thị cả listening/non-listening, `-n` không resolve tên, `-p` hiển thị process khi có quyền. Kiểm tra cú pháp theo phiên bản `ss`.

### 12.5. Xem port range và backlog

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/net/core/somaxconn
cat /proc/sys/net/ipv4/tcp_max_syn_backlog
~~~

Đây là dữ liệu cấu hình kernel hiện hành. Đừng thay đổi các giá trị này khi chưa xác định bottleneck và ảnh hưởng toàn host.

### 12.6. Theo dõi system-wide file handles

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

So sánh usage với giới hạn toàn hệ thống. Nếu chỉ một process cạn `RLIMIT_NOFILE`, cần sửa process usage/limit. Nếu host cạn global handles, cần xác định các process tiêu thụ nhiều nhất và phối hợp vận hành host.

## 13. Chẩn đoán trên Windows

Windows sử dụng kernel handles và socket resources với công cụ riêng.

### 13.1. Process handle count

PowerShell:

~~~powershell
Get-Process -Id 12345 | Select-Object Id, ProcessName, HandleCount, Threads, WorkingSet64
~~~

HandleCount là số handle process đang giữ theo cách Windows báo cáo; nó không đồng nghĩa trực tiếp với số TCP connections.

### 13.2. Xem TCP connections

~~~powershell
Get-NetTCPConnection -OwningProcess 12345 |
    Group-Object State |
    Select-Object Name, Count
~~~

Chi tiết:

~~~powershell
Get-NetTCPConnection -OwningProcess 12345 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

Hoặc:

~~~powershell
netstat -ano
netstat -ano | findstr 12345
~~~

### 13.3. Công cụ GUI

- Process Explorer: xem handle và object do process giữ.
- TCPView: quan sát TCP endpoint và state.
- Resource Monitor: xem network activity và connection.
- Performance Monitor: theo dõi process handle count và các counter hệ thống.

Không so sánh trực tiếp số HandleCount của Windows với FD count của Linux; hai hệ điều hành có semantics và loại object khác nhau.

## 14. JVM diagnostics và resource usage

JVM cung cấp dữ liệu cho một phần resource usage, nhưng không thay OS-level inspection.

### 14.1. Native Memory Tracking

Nếu JVM được khởi động với NMT:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT có thể cho thấy một số nhóm native memory JVM quản lý như thread, code, class, GC và internal. Nó không phải bộ đếm tổng quát cho mọi FD/socket/kernel resource và có overhead tùy chế độ.

### 14.2. Thread count và stack

~~~bash
jcmd <pid> Thread.print
jcmd <pid> VM.flags
~~~

Platform thread tiêu thụ OS thread và native stack. Tăng thread count có thể làm native memory và OS task count tăng. Virtual threads giảm nhu cầu một OS thread cho mỗi task chờ, nhưng không làm mất giới hạn socket, FD và downstream connection.

### 14.3. Heap và GC

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap diagnostics giúp kiểm tra object retention và memory pressure. Nếu FD count tăng mà heap ổn định, resource leak vẫn có thể xảy ra.

## 15. Nhận diện lỗi qua triệu chứng

| Triệu chứng/lỗi | Khả năng | Bằng chứng cần lấy |
|---|---|---|
| `Too many open files` / `EMFILE` | Process chạm FD limit | `/proc/<pid>/limits`, FD count, lsof |
| `ENFILE` | Hệ thống chạm file handle limit | `file-nr`, `file-max`, process usage |
| Socket creation/connect thất bại khi FD còn | Port exhaustion hoặc network constraint | TCP states, ephemeral range, connect errors |
| Nhiều `CLOSE_WAIT` tăng dần | Application chưa close socket | Socket owner, code close path, thread dump |
| Nhiều `TIME_WAIT` | Connection churn hoặc close pattern | Outbound rate, keep-alive, tuple distribution |
| JDBC acquire timeout | Pool hết connection hoặc DB chậm | Active/idle/pending, usage duration, DB metrics |
| HTTP pool pending tăng | Pool/route capacity hoặc downstream latency | Pool metrics, per-host limits, remote latency |
| Server connection drop khi burst | Accept backlog hoặc handler capacity | Listen queue, accept loop, worker saturation |
| Thread creation failed | OS PID/thread limit hoặc native memory | Thread count, cgroup pids, native memory, `-Xss` |
| Heap ổn định nhưng RSS tăng | Native memory hoặc OS resource | NMT, direct buffers, process maps, container metrics |

Một lỗi có thể có nhiều nguyên nhân. Ví dụ `Too many open files` có thể do leak, limit thấp, burst connection hợp lệ hoặc process khác trong cùng container tùy cách giới hạn được áp dụng.

## 16. Quy trình điều tra “Too many open files”

Thực hiện theo thứ tự để phân biệt usage, limit và loại resource.

### Bước 1: Xác định PID và lỗi thực tế

Ghi lại:

- PID/process/container.
- Timestamp và stack trace.
- API thất bại: open file, accept socket, connect hay logging.
- Traffic và số replica tại thời điểm lỗi.

### Bước 2: Đọc limit của đúng process

~~~bash
cat /proc/<pid>/limits
~~~

Không dùng `ulimit -n` trong shell bất kỳ làm bằng chứng duy nhất.

### Bước 3: Đếm và phân loại FD

~~~bash
ls -l /proc/<pid>/fd
lsof -p <pid>
~~~

Tìm nhóm socket, file, pipe và descriptor lặp lại. Xác định FD tăng theo request hay giữ ổn định.

### Bước 4: Phân biệt leak với tải hợp lệ

Chụp FD count theo thời gian:

- Sau khi service idle.
- Trong traffic bình thường.
- Trong traffic peak.
- Sau khi traffic giảm.

Nếu count trở về baseline, có thể đó là usage theo tải. Nếu count tăng mãi sau mỗi batch và không giảm, nghi ngờ leak hoặc pool không release.

### Bước 5: Kiểm tra socket state và pool metrics

~~~bash
ss -tanp
~~~

Đối chiếu:

- Established connections.
- CLOSE_WAIT.
- TIME_WAIT.
- Listening sockets.
- JDBC/HTTP active và pending connections.

### Bước 6: Sửa lifecycle hoặc capacity

- Đóng resource trên mọi success/exception path.
- Tái sử dụng HTTP client và connection pool.
- Giới hạn concurrency và connection count.
- Đặt timeout acquisition/read/connect.
- Tăng FD limit nếu usage hợp lệ và host có capacity.

### Bước 7: Xác minh sau sửa

Chạy lại workload và kiểm tra FD count, socket state, pool metrics, error rate và latency. Đừng kết luận chỉ vì restart làm lỗi biến mất.

## 17. Lab A — theo dõi file descriptor của Java process

Tạo một chương trình mở nhiều file và giữ stream trong collection. Đây là lab leak có chủ ý; chỉ chạy trong môi trường thử nghiệm.

~~~java
import java.io.FileInputStream;
import java.util.ArrayList;
import java.util.List;

public final class DescriptorLab {
    private static final List<FileInputStream> OPEN =
            new ArrayList<>();

    public static void main(String[] args) throws Exception {
        String path = args[0];
        int count = Integer.parseInt(args[1]);

        for (int i = 0; i < count; i++) {
            OPEN.add(new FileInputStream(path));
            if (i % 50 == 0) {
                System.out.println("opened=" + OPEN.size());
            }
        }

        System.out.println("pid=" + ProcessHandle.current().pid());
        Thread.sleep(120_000);
    }
}
~~~

Chạy:

~~~bash
javac DescriptorLab.java
java DescriptorLab ./sample.txt 500
~~~

Trong terminal khác:

~~~bash
ls -l /proc/<pid>/fd
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
lsof -p <pid>
~~~

### 17.1. Sửa chương trình

Thay collection giữ stream bằng:

~~~java
for (int i = 0; i < count; i++) {
    try (FileInputStream input = new FileInputStream(path)) {
        input.read();
    }
}
~~~

Chạy lại và so sánh FD count. Với phiên bản mới, số FD không tăng tuyến tính theo số file đã xử lý.

## 18. Lab B — tạo outbound connection và quan sát TCP state

Tạo một client mở socket tới server thử nghiệm và giữ connection trong một khoảng thời gian:

~~~java
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;

public final class SocketCountLab {
    public static void main(String[] args) throws Exception {
        String host = args[0];
        int port = Integer.parseInt(args[1]);
        int count = Integer.parseInt(args[2]);
        List<Socket> sockets = new ArrayList<>();

        try {
            for (int i = 0; i < count; i++) {
                Socket socket = new Socket();
                socket.connect(new InetSocketAddress(host, port), 1_000);
                sockets.add(socket);
                System.out.println("connected=" + sockets.size());
            }
            Thread.sleep(30_000);
        } finally {
            for (Socket socket : sockets) {
                try {
                    socket.close();
                } catch (Exception ignored) {
                    // Lab: tiếp tục đóng các socket còn lại.
                }
            }
        }
    }
}
~~~

Chỉ kết nối tới server lab mà bạn kiểm soát. Quan sát:

~~~bash
ss -tanp
lsof -p <pid> -a -i
~~~

Sau khi client đóng socket, process FD count có thể giảm ngay trong khi kernel vẫn hiển thị một số TCP state như TIME_WAIT theo close sequence. Điều này giúp phân biệt FD còn mở trong process với TCP state được kernel duy trì.

## 19. Giới hạn kết nối và sizing theo nhiều tầng

Một service thường có nhiều loại connection:

~~~mermaid
flowchart TD
    A["Incoming clients"] --> B["Server accept / FD budget"]
    B --> C["Request admission"]
    C --> D["Application tasks"]
    D --> E["JDBC pool"]
    D --> F["HTTP client pool"]
    E --> G["Database capacity"]
    F --> H["Remote service capacity"]
~~~

Mỗi tầng có giới hạn riêng. Tổng concurrency request có thể lớn hơn số DB connections, nhưng các request phải chờ DB có timeout và admission budget.

### 19.1. Ví dụ capacity nhiều instance

Giả sử:

- 6 replicas.
- JDBC max pool 30 mỗi replica.
- HTTP max connections 80 mỗi replica.

Tổng khả năng kết nối tối đa theo cấu hình:

~~~text
JDBC: 6 * 30 = 180
HTTP: 6 * 80 = 480
~~~

Nếu rolling deployment tạm thời chạy 8 replicas, JDBC có thể tăng tới 240. Database cần capacity cho tổng ứng dụng, không chỉ một replica.

### 19.2. Reserve cho hoạt động quản trị

Không dùng hết connection/FD budget cho request path. Cần reserve cho:

- Health checks.
- Metrics/tracing.
- Admin/diagnostic endpoints.
- Log rotation.
- Deployment/rolling restart.
- DB migration và operator access.

Nếu service chiếm hết database connections, health check hoặc background maintenance cũng có thể không lấy được connection.

## 20. Các nguyên tắc vận hành

- Đặt FD limit dựa trên peak usage và reserve, không dựa vào heap size.
- Theo dõi FD/handle count theo thời gian.
- Tái sử dụng HTTP client và connection pools.
- Giới hạn connection theo downstream capacity.
- Đặt connect/read/acquire/request timeout.
- Dùng try-with-resources và ownership rõ ràng.
- Giữ queue bounded và áp dụng backpressure.
- Tránh retry storm khi dependency đã quá tải.
- Phân biệt CLOSE_WAIT với TIME_WAIT.
- Tính tổng pool size qua tất cả replicas và rolling deployment.
- Kiểm tra cgroup/host limits trong container.
- Đừng thay đổi kernel TCP settings khi chưa có bằng chứng.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| FD limit là giới hạn heap | FD là OS resource; tăng `-Xmx` không tăng `RLIMIT_NOFILE` |
| ulimit trong terminal là limit của service | Phải kiểm tra `/proc/<pid>/limits` hoặc process config |
| Tăng RLIMIT_NOFILE giải quyết mọi lỗi connect | Không sửa ephemeral port, downstream capacity hoặc pool exhaustion |
| TIME_WAIT luôn là socket leak | TIME_WAIT có thể tồn tại sau khi process đã close socket |
| CLOSE_WAIT giống TIME_WAIT | CLOSE_WAIT thường chỉ peer đã close nhưng local application chưa đóng |
| Tăng backlog luôn tăng throughput | Backlog lớn không làm application accept/handle nhanh hơn |
| Một pool size cho mỗi instance là capacity toàn hệ thống | Phải nhân với replicas và rolling deployment |
| Virtual threads không cần giới hạn connection | Socket/FD và dependency vẫn hữu hạn |
| Connection pool close luôn đóng physical connection | Với pooled handle, close thường trả lease về pool |
| Heap dump đủ để chẩn đoán FD exhaustion | Cần OS FD/socket metrics và process limits |
| Process FD count bằng tổng TCP state | TCP state kernel như TIME_WAIT có thể tồn tại sau khi FD đã đóng |
| Tăng limit lên vô hạn là an toàn | FD/socket vẫn tiêu thụ kernel memory và downstream resource |

## 22. Checklist trước khi đưa service vào production

### Capacity

- [ ] Đo baseline FD/handle count sau startup.
- [ ] Đo peak inbound và outbound connections.
- [ ] Tính tổng JDBC/HTTP pool capacity qua tất cả replicas.
- [ ] Có reserve cho log, metrics, health checks và diagnostics.
- [ ] Kiểm tra RLIMIT_NOFILE soft/hard của đúng process.
- [ ] Kiểm tra cgroup PID, memory và CPU limits.
- [ ] Xác nhận database và remote service capacity.

### Lifecycle

- [ ] File, socket, channel và JDBC resource có close/release path.
- [ ] Exception và cancellation đều cleanup.
- [ ] HTTP client và connection pool được tái sử dụng.
- [ ] Timeout có ở connect, read, acquire và request boundary.
- [ ] Không giữ connection trong lúc chờ công việc không liên quan.
- [ ] Shutdown có thứ tự và deadline.

### Observability

- [ ] Có FD/handle count metric hoặc cảnh báo.
- [ ] Có active/idle/pending connection metrics.
- [ ] Theo dõi TCP states khi cần.
- [ ] Có cảnh báo pool acquisition timeout.
- [ ] Có process/container memory và thread metrics.
- [ ] Lưu thread dump/JFR khi incident.
- [ ] Có runbook cho EMFILE/ENFILE và connection exhaustion.

## Ghi nhớ

File descriptor, socket, TCP port, connection pool, native memory và OS thread là những tài nguyên hữu hạn độc lập với Java heap. Trên Linux, `RLIMIT_NOFILE` giới hạn FD theo process; `fs.file-max` liên quan giới hạn file handles toàn hệ thống. Phải kiểm tra limit của đúng service process, không suy ra từ shell hiện tại. Container còn có memory, PID và CPU limits riêng.

Phân biệt lỗi FD với port exhaustion, backlog overload và pool exhaustion. CLOSE_WAIT thường gợi ý local application chưa đóng socket sau khi peer đóng; TIME_WAIT có thể tồn tại sau khi process đã close socket. Connection reuse giúp giảm churn nhưng pool phải phù hợp capacity của downstream và số replicas.

Lập ngân sách FD/connection từ baseline, peak workload và reserve; nhân pool size với số instance và tính cả rolling deployment. Dùng try-with-resources, close/release rõ ràng, timeout, admission control, bounded queue và backpressure. Khi điều tra, kết hợp process limits, `/proc/<pid>/fd`, `lsof`, `ss`, pool metrics, thread dump và JVM diagnostics. Tăng limit chỉ có ích khi usage hợp lệ và host/dependency còn capacity; nó không thay thế sửa resource leak hoặc thiết kế overload.
