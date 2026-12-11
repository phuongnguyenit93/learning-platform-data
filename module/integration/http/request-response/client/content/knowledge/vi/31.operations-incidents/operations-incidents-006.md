# Too many open files, socket tăng và rò rỉ response body

Một OrderService chạy ổn nhiều giờ rồi bắt đầu trả lỗi khi gọi Inventory và Pricing. Log xuất hiện `java.net.SocketException: Too many open files` hoặc `java.io.IOException: Too many open files`; số TCP connections tăng liên tục, request timeout khi chờ lấy connection. Restart pod làm hệ thống hồi phục tạm thời, nhưng vài giờ sau sự cố quay lại. Một nhóm đề nghị tăng `ulimit -n`, nhóm khác tăng connection pool và một nhóm sửa retry để tự gọi lại request thất bại.

Các biện pháp đó có thể làm sự cố nặng hơn nếu nguyên nhân thực sự là **response body không được tiêu thụ/đóng**, mỗi request tạo một HTTP client mới, một stream giữ connection mãi, hoặc retry tạo connection churn. Tăng giới hạn file descriptors chỉ tăng thời gian tới lần cạn tiếp theo khi leak vẫn còn.

Bài thuộc chương **Vận hành và sự cố** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Module học thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method, response, auth, timeout, retry và connection management; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Bài tập trung sự cố **Too many open files, socket tăng và rò rỉ response body**.

Phạm vi thực hành dùng **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Apache HttpClient 5**, **RestClient/RestTemplate**, **WebClient/Reactor Netty**, Linux containers và Windows diagnostics.

**Kết quả mong đợi:** Đọc được triệu chứng FD/socket exhaustion, phân biệt socket leak với TIME_WAIT/churn, chứng minh response body đang giữ tài nguyên, khoanh vùng đúng pool/transport, giảm thiểu an toàn trong incident, và thêm tests/metrics ngăn tái diễn. Các trị số, tên process và lệnh ví dụ là minh họa; hãy đối chiếu OS/runtime đang triển khai.

## 1. Hiểu đúng “Too many open files”

Trong Linux/Unix, process có một bảng **file descriptors (FDs)**. FD là số nguyên tham chiếu tới tài nguyên đã mở: regular files, sockets, pipes, event descriptors, epoll instances và nhiều loại kernel objects khác. HTTP TCP socket của JVM cũng tiêu thụ một FD trong process.

Các lỗi thường gặp:

| Lỗi/triệu chứng | Ý nghĩa thường gặp |
|---|---|
| `EMFILE: Too many open files` | Process đã chạm giới hạn FD mềm/cứng áp dụng cho nó |
| `ENFILE: File table overflow` | File table/kernel-wide resource limit đã cạn (Linux) |
| `SocketException: Too many open files` | Socket creation/accept/open không lấy được FD; thông điệp có thể do OS/JDK |
| `BindException: Address already in use` | Local address/port conflict; không đồng nghĩa FD exhaustion |
| `SocketTimeoutException` | Timeout trên một phase; không tự chứng minh FD leak |
| Pool acquire timeout | Chờ connection/stream slot trong pool quá lâu |
| `CLOSE_WAIT` tăng | Peer đã đóng, local side chưa hoàn tất close |
| `TIME_WAIT` tăng | TCP cleanup state sau close; không tự có nghĩa process vẫn giữ FD |

**Không được kết luận mọi “too many open files” đều do HTTP client.** JVM có thể mở quá nhiều log files, temporary files, sockets của database, message broker, metrics exporters hoặc file watchers. Cần so FD count toàn process với số sockets và loại FD.

### 1.1. Per-process limit và system-wide limit khác nhau

Linux có các lớp giới hạn khác nhau:

- `RLIMIT_NOFILE`: soft/hard FD limit của process; shell `ulimit -n` thường phản ánh giới hạn shell, nhưng service manager/container có thể đặt khác.
- `fs.file-max`: giới hạn file handles ở cấp kernel.
- `/proc/sys/fs/file-nr`: trạng thái file handles toàn hệ thống.
- Container runtime/systemd: có thể truyền limit riêng vào process/pod.
- Kubernetes: container thường kế thừa resource/process limits từ runtime/node; cần inspect **trong container**, không đoán từ host shell.

Một process có thể chạm RLIMIT_NOFILE dù node còn nhiều file handles; ngược lại, kernel-wide table có thể cạn dù từng process chưa chạm limit riêng.

### 1.2. Vì sao restart làm hết lỗi tạm thời?

Restart đóng các file descriptors/socket thuộc process cũ, giải phóng memory và pool state. Nhưng restart **không sửa leak**. Nếu mỗi request mất một body stream mà không close, FD count có thể tăng lại theo traffic sau restart. Restart liên tục còn làm tăng connection churn/TLS handshakes và gây thêm tải cho upstream.

## 2. FD, socket, TCP connection và HTTP connection không phải cùng một khái niệm

| Khái niệm | Là gì? | Đếm ở đâu? |
|---|---|---|
| FD | Handle trong process tới một kernel object | `/proc/<pid>/fd`, process handle tools |
| Socket | Endpoint kernel cho network I/O | OS socket tables |
| TCP connection | TCP flow hai đầu IP:port/protocol | `ss`, `netstat`, network telemetry |
| HTTP/1.1 connection | HTTP exchanges tuần tự trên TCP connection persistent | Client/server pool metrics + wire evidence |
| HTTP/2 connection | TCP+TLS connection chứa nhiều streams | Connector/H2 metrics |
| HTTP request | Một HTTP exchange | HTTP client observations |
| Response body stream | Payload bytes chưa tiêu thụ hết | Body/stream lifecycle, pool state |

Một TCP connection mở trong process thường giữ socket FD. Nhưng **TIME_WAIT** là TCP state sau close ở kernel; file descriptor của process có thể đã được đóng. Vì vậy:

- Nhiều FDs + nhiều ESTABLISHED/CLOSE_WAIT sockets: có thể app giữ connections.
- Nhiều TIME_WAIT nhưng FD count thấp: có thể connection churn, không phải FD leak trực tiếp.
- FD count cao nhưng TCP sockets ít: tìm file, pipe, eventpoll, unix sockets và các tài nguyên khác.
- Pool leased cao nhưng OS socket count ổn: có thể response/body đang giữ logical lease hoặc pool accounting khác.
- H2 streams nhiều trên một TCP socket: số sockets thấp không có nghĩa ít in-flight requests.

### 2.1. Một request không nhất thiết tạo một TCP connection

Với HTTP/1.1 keep-alive, nhiều exchanges có thể dùng lại một TCP/TLS connection nếu body được consume/close và peer/pool cho phép. Với HTTP/2, nhiều concurrent streams có thể multiplex trên một connection. Nếu code tạo client/pool mỗi request, hoặc body không được giải phóng, khả năng reuse giảm và socket count có thể tăng.

### 2.2. Pool lease không giống OS FD

Một connection pool thường phân loại connections là leased/in-use, available/idle, pending acquisition và closed/expired. OS FD count bao gồm socket descriptors và nhiều thứ khác. Một leased connection có thể là HTTP/2 stream lease chứ không phải một TCP socket độc lập. Dùng **cả pool stats lẫn OS metrics** để điều tra.

## 3. Các TCP states quan trọng khi tìm socket leak

| TCP state | Ý nghĩa khái quát | Dấu hiệu cần xem |
|---|---|---|
| `ESTABLISHED` | TCP connection đang mở | Số connections, remote endpoint, pool ownership |
| `CLOSE_WAIT` | Peer gửi FIN; local chưa close | Thường nghi ngờ app/body/stream không cleanup |
| `TIME_WAIT` | Đầu chủ động close đang chờ TCP cleanup | Connection churn/short-lived connections |
| `SYN_SENT` | Đang mở TCP | DNS/route/firewall/remote accept/connect storm |
| `FIN_WAIT_1/2` | Đang chờ close handshake | Peer/network đóng không hoàn tất |
| `LAST_ACK` | Đang chờ ACK của FIN cuối | Network/peer behavior |
| `LISTEN` | Server socket accept | Không phải outbound client connection |

**CLOSE_WAIT tăng kéo dài** thường là tín hiệu mạnh để xem app có đóng body/socket khi peer đã đóng không; nhưng cần xem ownership, transport logs và age. **TIME_WAIT tăng** có thể là bình thường khi nhiều short-lived TCP connections, đặc biệt client chủ động close; nó không chứng minh JVM giữ FDs.

### 3.1. Phân biệt số lượng với tuổi connection

Snapshot `ESTABLISHED=500` chưa nói 500 connections có leak. Có thể đó là tải concurrency hợp lệ. Hãy xem:

- Connection age: connections sống bao lâu?
- State trend: tăng mãi hay lên/xuống theo traffic?
- Per-origin distribution: Inventory, Pricing hay Payment?
- Local/remote ports: nhiều connections tới một endpoint hay nhiều destinations?
- FD ownership: socket inode có nằm trong `/proc/<pid>/fd` không?
- Pool leased/idle/pending: pool nghĩ gì về những connections đó?
- In-flight requests/body consumption: request nào chưa kết thúc?

### 3.2. Một snapshot không chứng minh leak

Leak là **tài nguyên không được giải phóng theo lifecycle dự kiến**, không chỉ “số lượng cao”. So chuỗi snapshots theo thời gian, cùng traffic rate và workload; nếu số FDs/active sockets chỉ tăng và không giảm sau khi requests hoàn tất/idle timeout, đó là bằng chứng đáng điều tra.

## 4. Response body leak hình thành như thế nào?

HTTP client nhận response headers và body. Trong nhiều client engines, connection chỉ có thể quay về pool khi response body đã được consume hoặc resource được release đúng cách. Nếu application chỉ đọc status/header rồi bỏ body, stream có thể giữ connection/FD, làm leased count tăng và pool cạn.

### 4.1. HTTP/1.1: body chưa consume có thể chặn reuse

Ví dụ sai với JDK HttpClient:

```java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() == 404) {
    return Optional.empty(); // SAI: body stream chưa close
}
```

Response 404 vẫn có thể chứa error body. Nếu bỏ qua body mà không close, stream/socket resources có thể bị giữ. Cách sửa tối thiểu:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() == 404) {
        return Optional.empty();
    }
    byte[] bytes = body.readNBytes(MAX_BYTES + 1);
    if (bytes.length > MAX_BYTES) {
        throw new IOException("BODY_TOO_LARGE");
    }
    return decode(bytes);
}
```

Ở đây `MAX_BYTES` và `decode(bytes)` là giới hạn/hàm ứng dụng tự định nghĩa. Đóng stream giải phóng tài nguyên; nếu body chưa đọc hết, connection có thể bị loại khỏi reuse tùy transport/protocol. Muốn reuse tối đa, consume body hợp lý và bounded.

### 4.2. Đọc status không có nghĩa đã consume response

Một số response handlers đọc toàn body trước khi `send()` trả; một số handlers như `ofInputStream()` trả stream để caller đọc sau. Không suy lifecycle từ `HttpResponse.statusCode()`; cần biết BodyHandler/BodySubscriber đang dùng.

### 4.3. Error paths thường là nơi leak ẩn

Các nhánh dễ bỏ sót:

- 404 → return empty ngay.
- 429 → ném exception trước khi drain/close body.
- 503 → retry mà không giải phóng body lần đầu.
- JSON decoder ném exception giữa stream.
- Caller cancellation/timeout.
- Logging interceptor đọc một phần rồi không close.
- Body quá lớn bị reject trước khi stream cleanup.
- `exchangeToMono` callback trả `Mono` nhưng không consume/release response.
- Streaming file download bị abandon khi caller hủy.

**Mỗi response path phải có owner rõ ràng** chịu trách nhiệm consume hoặc release body, kể cả khi deserialize/validation thất bại.

## 5. Một response body leak khác connection leak thế nào?

| Dấu hiệu | Response body leak | Connection leak khác |
|---|---|---|
| Pool leased/in-use | Tăng, không giảm sau response | Có thể tăng |
| Pending acquire | Tăng khi pool hết capacity | Có thể tăng |
| Body bytes consumed | Thường thấp/unfinished | Có thể đã consume |
| `CLOSE_WAIT` | Có thể tăng nếu peer close | Có thể không |
| TCP `ESTABLISHED` | Có thể tăng | Có thể tăng |
| Thread dump | Có thể chờ body/read/caller | Có thể nằm ở nhiều nơi |
| JDK InputStream | Stream chưa close | Có thể leak client/socket khác |
| File descriptors | Socket FD có thể tăng | Cũng có thể tăng |
| Root cause | Response lifecycle thiếu cleanup | Client/pool/socket ownership sai |

**Một connection pool đầy không tự chứng minh response body leak.** Có thể response đang được xử lý chậm hợp lệ, concurrency vượt pool size, server chậm, pool config quá nhỏ hoặc bulkhead queue dài. Hãy correlate request age/body state/pool stats.

### 5.1. Leak do không consume body khác với backpressure hợp lệ

Một `Flux<DataBuffer>` chậm nhưng subscriber vẫn consume và request theo backpressure là một stream **đang hoạt động**. Nó có thể giữ connection lâu, nhưng không phải leak nếu lifecycle có giới hạn và hoàn tất/hủy đúng. Leak là stream không có consumer/cleanup, bị giữ sau khi logical operation đã bỏ cuộc.

### 5.2. GC không đảm bảo đóng socket kịp thời

Không dựa vào garbage collector để giải phóng network resources. Object có thể còn reachable qua futures/callbacks/collections; ngay cả khi unreachable, cleanup không deterministic. Dùng try-with-resources, `finally`, reactive cleanup operators và lifecycle owner cụ thể.

## 6. Mẫu điều tra theo giả thuyết: đừng tăng ulimit ngay

Khi nhận alert, tạo các giả thuyết cạnh tranh:

1. **FD leak trong JVM:** FD count tăng đều, nhiều socket/file không giảm.
2. **Connection churn:** new connections/sec cao, TIME_WAIT tăng, FD active không tăng vô hạn.
3. **Pool saturation:** leased đạt max, pending tăng, nhưng FD count ổn định gần pool capacity.
4. **Upstream slowness:** response body/headers chậm, leases giữ lâu nhưng cuối cùng giảm.
5. **Concurrency burst:** sockets tăng theo traffic rồi giảm khi burst qua.
6. **Non-HTTP leak:** log/file watcher/pipe/database descriptors tăng.
7. **OS/container limit:** soft/hard limit thấp hơn expected hoặc system-wide file table gần cạn.

Không áp dụng mitigation trước khi thu thập tối thiểu: process ID, FD count, FD limit, TCP state counts, pool stats, traffic/in-flight, error rate và thời điểm bắt đầu.

## 7. Chẩn đoán Linux: process FD, limits và file types

### 7.1. Xem limit thực tế của JVM process

```bash
PID=12345

cat /proc/$PID/limits | grep -i "open files"
ls -1 /proc/$PID/fd | wc -l
ulimit -n
```

- `/proc/$PID/limits` cho biết giới hạn của **process đang chạy**, đáng tin hơn chỉ nhìn shell mới mở.
- `/proc/$PID/fd` liệt kê các FD process đang sở hữu.
- `ulimit -n` của terminal hiện tại không nhất thiết bằng service/pod.
- Ví dụ `PID=12345` chỉ là placeholder, thay bằng PID thật trong môi trường được phép.

### 7.2. Xem FD đang trỏ tới loại tài nguyên nào

```bash
PID=12345
ls -l /proc/$PID/fd
```

Các symlinks có thể hiện:

- `socket:[inode]`: network/unix socket.
- `pipe:[inode]`: pipe.
- `anon_inode:[eventpoll]`: eventpoll/epoll-related descriptor.
- Path tới log, config, temp files hoặc jar/resource.

Một JVM có thể mở nhiều epoll/event descriptors bình thường; điều quan trọng là **trend, ownership và baseline**. Không in toàn bộ paths nếu chúng chứa thông tin nhạy cảm vào incident ticket công khai.

### 7.3. Dùng lsof khi được cài đặt

```bash
lsof -nP -p "$PID"
lsof -nP -p "$PID" | grep TCP
lsof -nP -p "$PID" | wc -l
```

`lsof` có thể giúp phân loại TCP, files, pipes và unix sockets. Nó có overhead khi process có rất nhiều FDs; dùng trong incident có kiểm soát và lưu output ở nơi được bảo vệ.

### 7.4. Đếm sockets theo TCP state

```bash
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -s
```

`ss -tanp` xem TCP sockets; process ownership có thể yêu cầu quyền phù hợp. Một số TIME_WAIT entries không gắn PID vì FD đã đóng. Không cộng mọi TCP states rồi coi đó là process open FD count.

### 7.5. So với system-wide file table

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
```

`file-nr` thể hiện file handles kernel đã cấp/không dùng/maximum theo semantics kernel version; kiểm tài liệu kernel đang chạy. Nếu process chạm `RLIMIT_NOFILE` nhưng file-nr còn xa max, đó là vấn đề per-process. Nếu kernel-wide table cạn, nhiều process có thể bị ảnh hưởng.

### 7.6. Quan sát theo thời gian

Lấy snapshots cùng chu kỳ (ví dụ 30–60 giây) với PID/uptime/traffic:

```bash
date -Is
ls -1 /proc/$PID/fd | wc -l
ss -s
grep -i "open files" /proc/$PID/limits
```

Lưu timestamp, deployment version, requests/s và pool metrics. Một process restart đổi PID; phải theo dõi instance identity chứ không nối nhầm series của PID cũ/mới.

## 8. Chẩn đoán Windows: process handles và TCP connections

Windows không dùng `/proc/<pid>/fd` như Linux. Java sockets là OS handles; cần phân biệt **process handle count** với TCP connection state.

### 8.1. Tìm process và handle count cơ bản

```powershell
Get-Process -Id 12345 |
    Select-Object Id, ProcessName, HandleCount, Threads, WorkingSet64
```

`HandleCount` là tổng handles process (không chỉ TCP sockets), nên tăng không chứng minh HTTP leak. Dùng công cụ handle inspection được phê duyệt nếu cần xác định từng handle type.

### 8.2. Xem TCP connections theo PID

```powershell
Get-NetTCPConnection -OwningProcess 12345 |
    Group-Object State |
    Select-Object Name, Count

Get-NetTCPConnection -OwningProcess 12345 |
    Sort-Object State, RemoteAddress, RemotePort
```

Lệnh này giúp phân nhóm Established/TimeWait/CloseWait/SynSent tùy trạng thái OS. Quyền và phiên bản Windows có thể ảnh hưởng kết quả.

### 8.3. netstat và PID

```powershell
netstat -ano
netstat -ano | findstr 12345
```

Đối chiếu PID với process. `TIME_WAIT` thường không gắn ownership process như một live socket handle; `netstat` là TCP state view, không phải đếm process handles.

### 8.4. Sysinternals Handle khi cần

Công cụ `handle.exe` thuộc Microsoft Sysinternals có thể liệt kê handles process, bao gồm socket-related handles tùy provider/permission. Dùng bản tải/được IT phê duyệt, chạy với quyền cần thiết, tránh xuất handle/path nhạy cảm. Không cài công cụ tùy tiện trên production trong lúc incident.

### 8.5. Không áp dụng Linux ulimit lên Windows

Windows có socket/handle/resource limits khác; `ulimit -n`, `/proc`, `fs.file-max` không phải công cụ Windows. Tìm process handle trend, TCP state, ephemeral port exhaustion, Winsock errors và application connection pool metrics. Không thay registry TCP port ranges theo bài blog cũ khi chưa xác định ephemeral port exhaustion thật.

## 9. Container, systemd và Kubernetes: limit thực ở đâu?

### 9.1. systemd service

`LimitNOFILE=` trong unit có thể quyết định soft/hard limits của JVM service. Kiểm:

```bash
systemctl show order-service -p LimitNOFILE
systemctl cat order-service
cat /proc/12345/limits
```

`systemctl show` là cấu hình unit; `/proc/<pid>/limits` là runtime value. Sau khi đổi unit phải restart service theo change process; việc chỉnh limit **không đóng các FD đang leak**.

### 9.2. Docker/container runtime

Trong container, kiểm:

```bash
cat /proc/1/limits
ls -1 /proc/1/fd | wc -l
```

PID 1 không luôn là Java process nếu container có init/supervisor; tìm PID JVM thực. Container có thể có per-process limits được runtime truyền từ host; shell host `ulimit` không chứng minh limit bên trong container.

### 9.3. Kubernetes pod

- Kiểm FD limits bên trong container.
- Xác định JVM PID, không chỉ PID 1.
- Kiểm pod restart count, container image/deployment version, node pressure.
- Kiểm resource limits CPU/memory; throttling có thể làm body processing chậm và connections bị giữ lâu.
- Kiểm sidecars/service mesh proxy có FD/socket counts riêng.
- Kiểm per-container metrics; pod-wide traffic có thể đi qua Envoy/sidecar chứ không phải socket của JVM trực tiếp.
- Kiểm node-level file table/network conntrack nếu nghi hệ thống-wide exhaustion.

### 9.4. Tăng FD limit có thể cần nhưng phải có capacity review

Tăng limit hợp lý khi baseline concurrency/connection architecture đã chứng minh cần nhiều FDs hơn và node/container có capacity. Tính tổng FD budget gồm sockets + logs + pipes + database + telemetry + runtime; nhân số replicas và tính giới hạn node. Không nâng `nofile` lên vô hạn như một biện pháp chữa leak.

## 10. JDK HttpClient Java 21: response body handlers và lifecycle

JDK HttpClient có connection management nội bộ; application chọn BodyHandler quyết định cách response body được cung cấp. Một số handler consume body trước khi send trả response; ofInputStream trao quyền đọc/đóng cho caller.

### 10.1. An toàn khi cần JSON String

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (response.statusCode() == 404) {
    return Optional.empty();
}

if (response.statusCode() >= 400) {
    throw new UpstreamHttpFailure(
            response.statusCode(), response.body());
}

return Optional.of(mapper.readValue(
        response.body(), OrderDto.class));
```

Body đã được handler đọc vào String trước khi method trả. Tuy nhiên cần **giới hạn response size** để tránh gom payload quá lớn; ofString không phải giải pháp bounded streaming.

### 10.2. An toàn khi dùng InputStream

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() == 404) {
        return Optional.empty();
    }

    byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
    if (bytes.length > MAX_BODY_BYTES) {
        throw new ResponseTooLargeException();
    }

    if (body.read() != -1) {
        throw new ResponseTooLargeException();
    }

    return Optional.of(mapper.readValue(bytes, OrderDto.class));
}
```

MAX_BODY_BYTES là giới hạn dương đã validate; ResponseTooLargeException là exception ứng dụng. Code đọc thêm một byte để phát hiện vượt cap và try-with-resources bảo đảm đóng body cả khi decode ném exception. Với streaming file, copy vào sink có quota/deadline thay vì gom toàn bộ bytes vào heap.

### 10.3. Async body stream cũng cần owner

```java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

return future.thenApply(response -> {
    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new UpstreamHttpFailure(
                    response.statusCode());
        }
        return decodeBounded(body);
    } catch (IOException ex) {
        throw new CompletionException(ex);
    }
});
```

Không bỏ qua future hoặc body. Nếu caller cancel, cần xác định ai đóng stream nếu response đã tới; cancellation của CompletableFuture không tự chứng minh mọi resources downstream đã được release ngay lập tức. Dùng abstraction có ownership rõ và test cancel-before-response lẫn cancel-after-headers.

### 10.4. Đóng HttpClient theo lifecycle

Java 21 HttpClient hỗ trợ lifecycle shutdown/close. Với application singleton, tạo client khi application start và đóng ở shutdown hook/container lifecycle. Không tạo/đóng client cho từng request; điều đó phá cơ hội reuse và tăng socket/TLS churn. Nếu dùng nhiều clients cho TLS identities khác nhau, đặt upper bound và đóng từng client đúng lifecycle.

**Lưu ý:** JDK HttpClient không cung cấp public connection pool leased/idle metrics phổ quát như HC5. Kết hợp HTTP observations, process FD/TCP metrics và controlled diagnostics; không giả định có sẵn meter pool chuẩn.

## 11. Apache HttpClient 5: consume entity để connection quay về pool

Với Apache HC5 classic client, response entity là stream-backed resource. Một pattern thuận tiện là dùng HttpClientResponseHandler để thư viện quản lý response lifecycle; handler đọc hoặc discard body trước khi trả.

### 11.1. Ưu tiên ResponseHandler cho synchronous request

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpClientResponseHandler<String> handler = response -> {
    int status = response.getCode();
    HttpEntity entity = response.getEntity();

    String body = entity == null
            ? ""
            : EntityUtils.toString(
                    entity, StandardCharsets.UTF_8);

    if (status == 404) {
        return "";
    }
    if (status >= 400) {
        throw new UpstreamHttpFailure(status, body);
    }
    return body;
};

String json = apacheClient.execute(
        new HttpGet("https://inventory.partner.example/v1/stock"),
        handler);
```

ResponseHandler pattern giúp response/entity được xử lý trong callback và client thực hiện cleanup/release theo contract. Với production, body size cần được giới hạn; EntityUtils.toString đọc toàn bộ body và chỉ phù hợp response nhỏ đã được kiểm soát.

### 11.2. Nếu dùng CloseableHttpResponse trực tiếp

```java
try (CloseableHttpResponse response =
        apacheClient.execute(request)) {

    int status = response.getCode();
    HttpEntity entity = response.getEntity();

    if (entity != null) {
        EntityUtils.consume(entity);
    }

    return classify(status);
}
```

Đóng response bảo đảm cleanup, nhưng nếu entity chưa được consume hết, connection có thể không được tái sử dụng; client có thể discard connection. Không giữ CloseableHttpResponse trong field/collection hoặc trả nó ra ngoài mà không có contract ownership/close.

### 11.3. Pool stats: leased, available, pending, max

Khi dùng PoolingHttpClientConnectionManager, xem:

```java
PoolStats total = manager.getTotalStats();
PoolStats inventory = manager.getStats(
        new HttpRoute(
            new HttpHost("https", "inventory.partner.example", 443)));

log.info(
    "leased={}, available={}, pending={}, max={}",
    total.getLeased(),
    total.getAvailable(),
    total.getPending(),
    total.getMax());
```

Đây là snippet minh họa; imports/types cần theo HC5 version, route phải cùng scheme/host/port với client thực. Pool stats không phải OS FD count: có thể có route proxy/TLS layering và nhiều HTTP/2 streams khác semantics.

### 11.4. Lifecycle của connection manager/client

- Một connection manager và client có owner rõ (Spring bean/application lifecycle).
- Không xây pool mới mỗi service method.
- Đóng client/manager ở shutdown.
- Idle/expired eviction có policy, không đặt quá ngắn làm tăng connection churn.
- maxConnTotal và maxConnPerRoute theo capacity/quota, không unlimited.
- Pending acquire có timeout và alert.
- Đảm bảo mọi response body path tiêu thụ hoặc release, đặc biệt exceptions/retries.

## 12. Spring RestClient/RestTemplate: body được quản lý qua message converters

Với RestClient retrieve().body(...), Spring đọc body qua message converter để deserialize. Khi chỉ cần status/headers, dùng bodiless response API thay vì mở raw stream rồi bỏ quên.

### 12.1. Deserialize DTO theo kiểu cụ thể

```java
OrderDto order = restClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .body(OrderDto.class);
```

Message converter đọc body và tạo DTO. Với generic response, dùng ParameterizedTypeReference<T> như bài JSON contract; không dùng raw class. Khi mapping fail, framework vẫn quản lý response lifecycle; không tự giữ underlying body stream trong DTO/callback.

### 12.2. Chỉ cần status/headers: bodiless entity

```java
ResponseEntity<Void> result = restClient.get()
        .uri("/v1/health")
        .retrieve()
        .toBodilessEntity();

HttpStatusCode status = result.getStatusCode();
```

Đây là cách thể hiện không cần body ở tầng RestClient; body được xử lý theo response handling của Spring. Nếu cần custom exchange callback, caller phải đọc/đóng response trong callback và không trả InputStream/ClientHttpResponse ra khỏi lifecycle.

### 12.3. RestTemplate exchange/execute

Với RestTemplate, dùng getForObject/exchange trả DTO để converter consume body. Nếu dùng ResponseExtractor/ClientHttpResponse trực tiếp, đảm bảo đọc/close stream. Test cả 404/429/503 vì error handler/interceptor custom có thể đọc body rồi bỏ quên response.

### 12.4. Interceptor đọc body có thể tạo leak hoặc làm mất payload

Một logging interceptor muốn log response body có thể đọc stream một lần, khiến converter sau đó thấy body rỗng; hoặc copy buffer sai lifecycle. Không log body mặc định. Nếu thật sự cần diagnostic, giới hạn bytes, redact secrets/PII, dùng buffering wrapper có giới hạn và kiểm rõ ai tiêu thụ/đóng body.

## 13. WebClient/Reactor Netty: consume hoặc release mọi ClientResponse

Trong reactive WebClient, body là publisher. retrieve().bodyToMono(...) và bodyToFlux(...) là các đường tiêu thụ body theo decoder. Nếu dùng exchangeToMono/exchangeToFlux, callback phải xử lý body đúng cách.

### 13.1. Pattern an toàn: map body thành DTO

```java
Mono<OrderDto> result = webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class);
```

Publisher này được subscribe bởi caller; không có subscription thì exchange chưa chạy. Khi subscribe và hoàn tất, decoder consume response body theo lifecycle. Không lưu một ClientResponse lâu dài trong cache/field.

### 13.2. Status đặc biệt: release body khi không decode

```java
Mono<Optional<OrderDto>> result = webClient.get()
        .uri("/v1/orders/{id}", id)
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .thenReturn(Optional.empty());
            }

            if (response.statusCode().isError()) {
                return response.createException()
                        .flatMap(Mono::error);
            }

            return response.bodyToMono(OrderDto.class)
                    .map(Optional::of);
        });
```

releaseBody() là cách explicit discard/release khi không cần payload 404. createException() đọc error response theo Spring WebClient behavior để tạo exception; nếu tự parse error body, dùng đúng body path một lần và giới hạn kích thước. Không gọi bodyToMono() hai lần trên cùng response body.

### 13.3. Raw DataBuffer: trách nhiệm release rõ ràng

Nếu code tự nhận Flux<DataBuffer>, phải consume/release đúng lifecycle; khi discard/cancel cần xử lý buffers chưa được downstream tiêu thụ. Một pattern cần đánh giá theo operator chain:

```java
Flux<DataBuffer> body = response.bodyToFlux(DataBuffer.class)
        .doOnDiscard(
                DataBuffer.class,
                DataBufferUtils::release);
```

Đây là **một phần** của lifecycle policy, không thay việc consumer đọc/release từng buffer đã nhận. Nếu tự đọc buffer, dùng DataBufferUtils.release(buffer) trong finally hoặc operators có semantics ownership rõ. Test cancellation, error và operator discard để tránh leak direct memory.

### 13.4. Không dùng block()/subscribe() tùy tiện để “giải phóng”

Tự gọi subscribe() trong service để bỏ kết quả làm mất structured cancellation/error propagation; block() trên event-loop gây block. Trả publisher cho caller hoặc bridge sang blocking boundary có owner/deadline. Leak thường xuất hiện khi code tạo publisher nhưng không consume đúng, hoặc tạo side subscription không ai quản lý.

### 13.5. Reactor Netty ConnectionProvider metrics

ConnectionProvider có thể cung cấp metrics khi cấu hình hỗ trợ; theo dõi active/idle/pending connections, pending acquire time, max connections và lifecycle. Tên meter/fields phụ thuộc Reactor Netty version và metrics configuration; hãy kiểm actual exporter, không hardcode một tên cho mọi version. Dispose provider ở application shutdown, không mỗi request.

## 14. Body cleanup trong retry, timeout và cancellation

### 14.1. Retry phải bắt đầu sau khi attempt trước đã giải phóng response

Sai logic:

```java
try {
    HttpResponse<InputStream> response = send();
    if (response.statusCode() == 503) {
        return retry(); // SAI nếu body chưa close
    }
} catch (IOException ex) {
    return retry();
}
```

Sửa bằng cách consume/release response trong một scope trước khi quyết định retry:

```java
int status;
try (InputStream body = response.body()) {
    status = response.statusCode();
    if (status == 503) {
        discardBoundedOrClose(body);
    } else {
        return decode(body);
    }
}
if (status == 503 && retryPolicy.mayRetry()) {
    return retry();
}
throw new UpstreamHttpFailure(status);
```

discardBoundedOrClose/retryPolicy là logic ứng dụng. Đừng drain error body vô hạn nếu upstream có thể gửi payload khổng lồ; đóng stream sau byte cap và chấp nhận connection không được reuse khi cần.

### 14.2. Timeout không tự đảm bảo body đã được close

Một timeout ở caller có thể xảy ra trong khi transport vẫn đọc response hoặc future hoàn tất muộn. Đảm bảo cancellation truyền xuống đúng HTTP exchange và response body cleanup có owner. Với blocking JDK send, interruption phải được xử lý đúng; với async/reactive, test cancellation before headers và after headers.

### 14.3. Cancellation khác remote operation rollback

Đóng socket/cancel request không hoàn tác server đã nhận POST. Với Payment, timeout sau body send có thể để lại outcome unknown. Cleanup body/connection là trách nhiệm local; reconcile side effects là quy trình nghiệp vụ riêng.

### 14.4. Error logging cũng không nên giữ response body

Không cache toàn bộ response object/error body trong exception/metrics context lâu dài. Giữ status, bounded redacted error code/preview và correlation metadata an toàn; release body sớm. Không log Authorization, Cookie, token, PII hoặc toàn bộ binary body.

## 15. Metrics tối thiểu để phát hiện FD/socket leak

Không đợi FD cạn mới bắt đầu quan sát. Theo dõi trend và correlation giữa process, TCP, HTTP pool và application operations.

| Metric | Đơn vị | Diễn giải |
|---|---|---|
| Process open FDs/handles | count | Tài nguyên process đang giữ |
| FD limit soft/hard | count | Ngưỡng process có thể mở |
| System file handles | count/ratio | Áp lực toàn kernel |
| TCP sockets theo state | count | ESTABLISHED/CLOSE_WAIT/TIME_WAIT/SYN_SENT |
| New TCP connections | connections/s | Connection churn |
| Active/idle/pending pool | count | Pool utilization/queue |
| Leased connection age | seconds | Connection/request bị giữ lâu |
| Pool acquire duration | seconds | Chờ slot/connection |
| In-flight HTTP requests | count | Work chưa hoàn tất |
| Response body bytes consumed | bytes | Payload đã đọc |
| Response body completion/cancel | count | Lifecycle outcomes |
| HTTP requests/error/timeout | req/s, ratio | Downstream behavior |
| Retry attempts/backoff | count/seconds | Amplification |
| JVM threads/heap/direct memory | count/bytes | Resource pressure |
| GC pause/CPU throttling | seconds/% | Processing chậm làm lease lâu |

**Không phải mọi transport có cùng metrics hoặc tên meter.** Apache HC5 có pool stats; Reactor Netty có ConnectionProvider metrics khi bật; JDK HttpClient không cung cấp một bộ public pool metrics thống nhất. Ghi source/version và measurement boundary cho mỗi metric.

### 15.1. Tính tỷ lệ sử dụng FD

\[
FD\_utilization=\frac{FD\_open}{FD\_soft\_limit}
\]

Ví dụ 7.200 FD / soft limit 8.192 ≈ 87,9%. Đây là mức đáng điều tra, nhưng ngưỡng cảnh báo cần dựa trên baseline/burst capacity. Đừng chờ 100% mới alert.

### 15.2. Rate tăng khác count cao

- FD count cao nhưng ổn định ở mức pool capacity: có thể hợp lệ.
- FD count tăng đều trong khi traffic ổn định và requests hoàn tất: nghi leak.
- TIME_WAIT tăng cùng new TCP connections/s: nghi connection churn.
- CLOSE_WAIT tăng theo request error paths: kiểm response/stream cleanup.
- Pool leased=max, pending tăng, FD count không tăng: có thể pool saturation/body hold.
- FD count cao nhưng socket count thấp: kiểm file/pipe/event descriptors.

### 15.3. Correlation phải cùng một instance

Đối chiếu FD count, pool stats, TCP states, HTTP rate và GC trên **cùng process/container và cùng time window**. Tổng hợp toàn cluster có thể che một pod leak trong khi các pod khác bình thường. Dùng instance labels bounded; không tạo label theo socket ID hoặc request ID.

### 15.4. Alert gợi ý

- FD utilization > 80% kéo dài hoặc tăng nhanh so baseline.
- FD slope dương liên tục sau khi traffic trở về bình thường.
- CLOSE_WAIT tăng không giảm theo thời gian.
- Pool leased ở max và pending acquire vượt ngưỡng.
- Connection creation rate tăng bất thường so HTTP request rate.
- HTTP request timeout/pool acquire timeout tăng đồng thời.
- Container restart/OOM/FD exhaustion events.
- JDK direct memory/Netty pooled buffers tăng bất thường.

Alert threshold phải được điều chỉnh theo limit, peak concurrency và pool configuration; các giá trị trên là gợi ý, không phải mặc định production.

## 16. Connection pool diagnostics theo transport

### 16.1. Apache HC5 PoolStats

Với connection manager được expose từ ứng dụng, ghi:

```java
metrics.gauge(
        "outbound.http.pool.leased",
        Tags.of("downstream", "inventory"),
        manager,
        m -> m.getTotalStats().getLeased());

metrics.gauge(
        "outbound.http.pool.available",
        Tags.of("downstream", "inventory"),
        manager,
        m -> m.getTotalStats().getAvailable());

metrics.gauge(
        "outbound.http.pool.pending",
        Tags.of("downstream", "inventory"),
        manager,
        m -> m.getTotalStats().getPending());
```

Đây là minh họa Micrometer; **không tạo một gauge mỗi lần poll**. Đăng ký gauge một lần với object/reference có lifecycle ổn định, và kiểm PoolStats được lấy mới từ manager khi scrape (có thể dùng custom MeterBinder/gauge supplier đọc stats động). Ví dụ giữ snapshot object bất biến sẽ đo stale values; production code nên supplier đọc stats mới.

### 16.2. Reactor Netty

Bật metrics cho ConnectionProvider nếu phiên bản hỗ trợ, xem actual meter names trong registry/exporter. Các chiều quan tâm gồm active, idle, pending, max connections và acquire time. Cũng theo dõi direct memory/buffer pressure khi ứng dụng tự quản lý DataBuffer.

Không đọc internal fields/reflection để “đếm sockets” trong production. Dùng public metrics APIs của phiên bản đã khóa; nếu thiếu, dùng OS-level telemetry và controlled test.

### 16.3. JDK HttpClient

Với JDK client, đo ở application boundary:

- Requests started/completed/cancelled.
- In-flight calls.
- Body stream opened/closed.
- Response bytes consumed.
- Connection/TCP state từ OS telemetry.
- New TCP/handshake evidence trong test/diagnostics khi cần.

Không giả định một meter pool active có sẵn cho mọi JDK runtime.

### 16.4. Connection pool và FD budget

Với HTTP/1.1, tổng socket capacity gần với tổng pool connections qua routes/proxies, cộng database/telemetry/other sockets và non-socket FDs. Với HTTP/2, streams có thể nhiều hơn sockets; đừng lấy maxConnections làm concurrent request cap duy nhất. Cần thêm bulkhead/concurrency cap theo downstream.

## 17. Incident response: 15 phút đầu khi FD gần cạn

Mục tiêu đầu tiên là **giữ dịch vụ và dữ liệu an toàn**, đồng thời bảo toàn evidence đủ để tìm root cause.

### 17.1. Triage ngay

1. Xác định service/pod/process, deployment version và thời điểm bắt đầu.
2. Xem lỗi chính xác: EMFILE/ENFILE, SocketException, pool acquire timeout, connection refused hay read timeout.
3. Thu FD/handle count, soft/hard limit và TCP states.
4. Thu pool leased/available/pending, in-flight operations, requests/s và retries.
5. So với healthy replica cùng traffic.
6. Kiểm dependency nào có socket/FD tăng nhanh; tránh restart cả cluster.
7. Kiểm node-level FD/conntrack pressure và sidecar/service mesh.
8. Ghi incident timeline, command outputs đã redacted, không log credentials/body.

### 17.2. Mitigation theo evidence

| Evidence | Mitigation có thể phù hợp | Không nên làm |
|---|---|---|
| Response bodies không close trong error path | Rollback/fix code; giảm traffic có kiểm soát; restart một instance khi cần | Chỉ tăng ulimit |
| Pool pending tăng, leased=max, no leak evidence | Giảm concurrency/queue, kiểm response latency; tune pool | Unlimited pool |
| Connection churn/TIME_WAIT cao | Reuse client, align keep-alive/idle policies | Giảm TCP safety timers tùy tiện |
| CLOSE_WAIT sockets tăng | Tìm owner/stream lifecycle; release body; restart canary sau evidence | Chỉ đổi kernel TIME_WAIT |
| Non-HTTP files tăng | Kiểm log rotation/file watcher/temp cleanup | Chỉnh HTTP pool |
| Upstream chậm gây in-flight tăng | Circuit breaker/bulkhead/deadline/load shed | Retry dày hơn |
| Kernel-wide file table cạn | Platform capacity mitigation, node-level analysis | Chỉ tăng process soft limit |
| Container FD limit quá thấp so baseline | Capacity review và nâng limit có giới hạn | Đặt vô hạn không theo dõi |

Nếu cần restart để khôi phục, ghi lại evidence trước restart nếu thời gian/safety cho phép; restart **một canary/instance theo rollout**, xác minh traffic phân phối và upstream capacity. Restart toàn bộ có thể tạo TLS/connection storm và làm partner quá tải.

### 17.3. Cẩn thận với retry trong incident

Khi socket/FD gần cạn, retries tạo thêm load, pending tasks và connection attempts. Giảm retries hoặc mở circuit breaker theo policy có thể bảo vệ downstream. Nhưng không được tắt mọi retry cho operation cần resiliency nếu có plan; điều chỉnh dựa trên idempotency, retry budget và deadline. Với POST side effects, không replay mù.

### 17.4. Capacity headroom

Giữ headroom cho logs, health probes, DB connections, metrics, shutdown hooks và diagnostics. Nếu process chạm đúng limit, các hoạt động phục hồi như mở log file, tạo health-check connection hoặc attach diagnostics cũng có thể thất bại. Không đặt FD limit bằng đúng tổng connection pool max; cần cộng các resources khác và burst margin.

## 18. Runbook: tìm response body leak bằng tương quan

1. Chụp FD count/limit và TCP state theo process.
2. Chụp pool leased/idle/pending theo downstream.
3. Xác định endpoint/method/status/error path có body không được consume.
4. Kiểm số HTTP responses đã hoàn tất so với bodies đã close/consume.
5. Lấy thread dump và application traces để tìm calls đang giữ stream lâu.
6. Kiểm JDK InputStream, HC5 response/entity, Spring ClientHttpResponse và WebClient ClientResponse/DataBuffer.
7. Kiểm cancellation/timeout/decoder exceptions/error logging interceptors.
8. So sánh một request path thành công với một error path.
9. Chạy controlled reproduction với pool nhỏ và response body đủ lớn.
10. Thêm instrumentation/test xác nhận body cleanup sau success, error, timeout, cancellation.
11. Roll out fix theo canary, theo dõi FD slope, CLOSE_WAIT, pool pending và retries.
12. Chỉ sau khi leak dừng, điều chỉnh capacity/limits nếu baseline cần.

### 18.1. Thread dump cần tìm gì?

- Threads đang block đọc response body/socket.
- Blocking caller giữ InputStream hoặc CloseableHttpResponse.
- Async futures giữ references tới response/body.
- Reactor subscriptions không complete/cancel.
- Application code tạo subscribe() side effects và không giữ Disposable/lifecycle.
- Pool acquisition waiters đang chờ leased connection.
- Interceptors/error handlers đọc body rồi chặn downstream converter.

Thread dump chỉ là snapshot; correlate với request/trace IDs an toàn và nhiều snapshots. Không đưa raw headers/body/token vào ticket.

### 18.2. Heap dump có thể hỗ trợ nhưng không phải bằng chứng duy nhất

Heap dump có thể cho thấy references tới response streams, futures, buffers hoặc client instances; native/direct memory và OS FDs không nhất thiết hiện đầy đủ trong heap. Dump có thể chứa PII/credentials và làm pause/consume disk; dùng quy trình incident/privacy phù hợp.

## 19. Test ngăn response body leak và socket growth

### 19.1. Test với pool nhỏ để lộ leak nhanh

Một test tốt có thể cấu hình pool max=1 hoặc 2, server trả body cho 404/503 và gọi nhiều lần. Nếu nhánh error không consume/release body, request tiếp theo có thể timeout chờ lease. Nhưng không dùng timing ngẫu nhiên làm oracle duy nhất; assert request count, pool stats và eventual completion.

### 19.2. JDK InputStream test

```java
@Test
void closesBodyOnNotFound() throws Exception {
    HttpResponse<InputStream> response = send404();

    try (InputStream body = response.body()) {
        assertEquals(404, response.statusCode());
        // Không cần payload; try-with-resources vẫn đóng stream.
    }

    assertEquals(0, openBodyStreams.get());
}
```

send404() và openBodyStreams là test fixture/instrumentation do test tạo. Test nên kiểm cả path decode exception và timeout/cancel, không chỉ 404.

### 19.3. Apache HC5 test

Dùng local server trả 503 body dài rồi 200; adapter consume/discard bounded body và retry theo policy. Assert:

- Server nhận đúng số requests.
- HTTP 503 không giữ leased connection.
- Pool leased trở về baseline sau completion.
- Pending acquisition không tăng dần.
- Connection có thể reuse nếu body đã consume và server giữ alive.
- Nếu body vượt cap, connection cleanup vẫn đúng, dù socket có thể bị discard.

### 19.4. WebClient cancellation test

Dùng mock server gửi headers rồi body chậm; subscribe, hủy subscription và kiểm:

- Client request/cancel event kết thúc theo expected.
- DataBuffers được release/discard đúng lifecycle.
- Active/pending connections trở về baseline sau cleanup window.
- Không có direct memory growth không kiểm soát.
- Request tiếp theo vẫn hoạt động.
- Không tạo thêm side subscription vô chủ.

### 19.5. So FD snapshots theo test lifecycle

Ở Linux integration test riêng, có thể đọc FD count process trước và sau N requests sau khi cleanup/settle. Đừng assert số FD tuyệt đối vì JVM/runtime test runner mở descriptors riêng. Assert **không tăng tuyến tính** qua nhiều batches, và kiểm pool/HTTP counts. Trên Windows, dùng handle count/TCP state tương đương nhưng cũng cần baseline.

### 19.6. Load test leak slope

Chạy cùng workload nhiều vòng:

| Vòng | Completed requests | Open FDs | Leased | Pending | CloseWait |
|---|---:|---:|---:|---:|---:|
| Baseline | 0 | 120 | 0 | 0 | 0 |
| Batch 1 | 1.000 | 125 | 0 | 0 | 0 |
| Batch 2 | 2.000 | 127 | 0 | 0 | 0 |
| Batch 3 | 3.000 | 128 | 0 | 0 | 0 |

Đây là dữ liệu minh họa; FD baseline có thể dao động nhẹ. Nếu sau mỗi batch FD tăng thêm hàng trăm mà traffic/in-flight trở về zero, điều tra leak. Cần lặp test trong cùng JVM, đo sau settle; không ép GC làm bằng chứng resource cleanup.

## 20. Phòng ngừa ở kiến trúc ứng dụng

### 20.1. Một client/pool owner theo application lifecycle

- Khởi tạo HTTP client/connection manager/ConnectionProvider qua dependency injection hoặc application factory.
- Reuse client cho cùng origin/trust/proxy policy.
- Đóng client/pool ở shutdown lifecycle.
- Không tạo client trong controller/service method cho từng request.
- Phân tách pools khi downstream có TLS identity, proxy, auth isolation hoặc priority khác nhau.
- Đặt giới hạn total/per-route connections, pending queue và acquire timeout.
- Có bulkhead theo downstream để một partner không chiếm hết tài nguyên của service.

### 20.2. Response body luôn có một owner

Quy tắc review đơn giản:

> Mỗi response body phải có đúng một owner chịu trách nhiệm consume hoặc release trong mọi nhánh success, error, timeout và cancellation.

Với blocking code, dùng try-with-resources. Với Apache HC5, ưu tiên ResponseHandler hoặc đóng response/entity đúng cách. Với RestClient, để converter/bodiless API quản lý body hoặc đóng response trong exchange callback. Với WebClient, tiêu thụ body bằng decoder hoặc explicit release; raw DataBuffer phải có ownership/release rõ. Với JDK InputStream, đóng stream bằng try-with-resources.

### 20.3. Error body cũng là response body

Một error handler không được chỉ đọc status rồi throw. Cần một trong hai:

- Decode error DTO có giới hạn bytes.
- Consume/discard body bounded rồi throw typed exception.
- Đóng body và chấp nhận connection bị discard nếu không thể drain an toàn.

Không đọc error body không giới hạn chỉ để giữ keep-alive; safety/memory budget quan trọng hơn reuse một socket.

### 20.4. Retry phải cleanup trước khi schedule attempt tiếp

Thiết kế attempt wrapper để response lifecycle kết thúc trước khi trả retry decision. Không giữ response object/stream giữa các attempts. Retry chỉ khi predicate cho phép, còn deadline/budget và operation idempotent/replay-safe. Không tạo nested retry layers không giới hạn.

### 20.5. Concurrency cap và deadlines

Pool size không phải concurrency policy đầy đủ. Đặt:

- Max in-flight calls per downstream.
- Bounded pending queue hoặc fail-fast.
- Pool acquire timeout.
- Connect/response/body timeout theo transport.
- Overall logical deadline bao gồm retry/backoff.
- Circuit breaker/load shedding khi upstream quá chậm.
- Cancellation propagation và cleanup.

Không để hàng nghìn tasks chờ connection lease trong khi FD/pool đã bão hòa.

### 20.6. Logging/observability không được giữ tài nguyên

Interceptor/filters không nên buffer toàn bộ body để log. Chỉ ghi metadata safe: downstream, operation, status, error kind, elapsed, body size và correlation reference đã được phép. Tránh giữ exception chứa raw body/headers lâu dài; redaction không thay thế việc giới hạn body.

## 21. Ví dụ cấu hình Spring Boot 3.3 với Apache HC5 pool có lifecycle

Một cách wiring là quản lý HC5 client và request factory bằng Spring beans. Đây là **mẫu cấu hình**, imports/bean shutdown behavior cần kiểm tra với HC5/Spring version được BOM quản lý.

```java
@Configuration
class InventoryHttpConfiguration {

    @Bean(destroyMethod = "close")
    PoolingHttpClientConnectionManager inventoryConnectionManager() {
        return PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(30)
                .build();
    }

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient(
            PoolingHttpClientConnectionManager manager) {
        return HttpClients.custom()
                .setConnectionManager(manager)
                .setConnectionManagerShared(true)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(45))
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder bootBuilder,
            CloseableHttpClient inventoryApacheClient) {

        var factory =
                new HttpComponentsClientHttpRequestFactory(
                        inventoryApacheClient);

        return bootBuilder.clone()
                .baseUrl("https://inventory.partner.example")
                .requestFactory(factory)
                .build();
    }
}
```

**Lifecycle note:** Nếu manager được chia sẻ giữa nhiều clients, không để mỗi client tự đóng shared manager ngoài ý muốn; xác định owner/close order. Bean destruction phải đóng client trước hoặc theo ownership semantics để manager không bị dispose khi client còn sử dụng. Spring bean dependency graph có thể giúp nhưng cần test shutdown. Trong dự án thực, có thể chỉ expose manager qua client bean và dùng custom destroy method duy nhất để đóng theo đúng thứ tự.

Không copy các con số 80/30/45 giây như defaults. Chọn theo traffic, per-route quota, FD budget, upstream keep-alive và latency. Nếu dùng Spring Boot auto-configured builder, giữ các customizers/ObservationRegistry cần thiết.

## 22. Gauge pool stats: đọc snapshot mới khi scrape

Một lỗi instrumentation tinh vi là đăng ký Gauge bằng snapshot PoolStats chỉ lấy một lần:

```java
PoolStats snapshot = manager.getTotalStats();
Gauge.builder(
        "outbound.http.pool.leased",
        manager,
        m -> m.getTotalStats().getLeased())
    .register(registry);
```

Gauge này sẽ tiếp tục đọc cùng snapshot, không tự gọi manager để lấy giá trị mới. Cách dùng manager làm state object để supplier đọc current stats:

```java
Gauge.builder(
        "outbound.http.pool.leased",
        manager,
        m -> m.getTotalStats().getLeased())
    .tag("downstream", "inventory")
    .register(registry);

Gauge.builder(
        "outbound.http.pool.pending",
        manager,
        m -> m.getTotalStats().getPending())
    .tag("downstream", "inventory")
    .register(registry);
```

API overload cụ thể có thể khác theo Micrometer version; đây là pattern về mặt semantics: **gauge value phải đọc stats mới tại scrape**, không capture một PoolStats snapshot cũ. Đăng ký meter một lần khi application start, không tạo lại trong mỗi request/poll. Có thể đóng gói trong custom MeterBinder.

## 23. Capacity planning: ước lượng FD budget có headroom

Một cách lập ngân sách đơn giản:

\[
FD_{\text{required}}
\approx
FD_{\text{HTTP sockets}}
+ FD_{\text{DB}}
+ FD_{\text{messaging}}
+ FD_{\text{logs/files}}
+ FD_{\text{pipes/telemetry/runtime}}
+ FD_{\text{headroom}}
\]

Ví dụ một pod dự kiến:

| Thành phần | Số FD ước lượng |
|---|---:|
| Inventory HTTP connections | 80 |
| Pricing HTTP connections | 40 |
| Payment/mTLS connections | 20 |
| Database connections | 30 |
| Messaging connections | 12 |
| Logs, pipes, event loops, metrics, runtime | 90 |
| Headroom cho burst/diagnostics | 128 |
| **Tổng budget ước lượng** | **400** |

Đây là ví dụ minh họa. Với HTTP/2, socket count không bằng stream count; với service mesh, sidecar có FD riêng; connection pools có thể có sockets cho proxies/routes; DNS/metrics/log agents cũng tiêu thụ descriptors. Tính lại theo actual process/container.

### 23.1. Giới hạn không nên bằng đúng budget trung bình

Nếu baseline dùng 400 FDs và soft limit đặt 400, một burst hoặc log rotation có thể làm service lỗi. Chọn limit có headroom dựa trên peak measured, maximum configured pools, non-HTTP descriptors và node/container capacity. Đồng thời có alert ở mức sử dụng thấp hơn hard limit.

### 23.2. Sockets và ephemeral ports

Một process có thể không chạm FD limit nhưng gặp ephemeral port exhaustion khi tạo quá nhiều outbound connections tới cùng destination/tuples trong thời gian ngắn. Dấu hiệu có thể là connect failures/address unavailable, nhiều TIME_WAIT, port range pressure. Đó là vấn đề khác với EMFILE; điều tra source IP/port range, NAT/conntrack và connection churn. Không chỉnh TCP registry/kernel timers theo phỏng đoán.

### 23.3. File descriptor limits không phải connection pool settings

Nâng RLIMIT_NOFILE không làm connection pool tăng max connections. Tăng pool max không nâng process FD limit. Hai cấu hình cần capacity planning cùng nhau nhưng có vai trò khác nhau. Cần thêm concurrency/bulkhead để bảo vệ upstream và local resources.

## 24. Incident report mẫu: ghi bằng chứng thay vì phỏng đoán

Một postmortem tốt có thể viết:

```text
Service: order-service
Instance: pod/order-service-7d9c
Window: 10:10–10:28 UTC
Symptom: EMFILE, inventory calls failed
FD count: 7,950 / soft limit 8,192
TCP: ESTABLISHED 310, CLOSE_WAIT 180, TIME_WAIT 45
HC5 inventory pool: leased 30/30, available 0, pending 74
Traffic: 420 req/s, retries 2.1 attempts/logical call
Evidence: 404 error path returned before closing InputStream
Mitigation: rate limited non-critical reads; restarted one canary
Root cause: body stream owner missing on 404 branch
Fix: try-with-resources; consume bounded error body; add regression test
Validation: leased/pending returned to baseline; FD slope stable under replay load
Follow-up: alert CLOSE_WAIT + FD utilization; review other error branches
```

Đây là **incident giả lập**. Không ghi raw URLs, tokens, customer IDs hoặc response bodies thật vào report.

### 24.1. Root cause phải được chứng minh

Một postmortem không nên chỉ ghi “FD tăng vì response body leak” dựa trên correlation. Bằng chứng tốt hơn:

- Code path có response body owner thiếu cleanup.
- Reproduction làm pool leased tăng/không trả về baseline.
- Fix thêm cleanup khiến test pass.
- Load replay sau fix không còn FD slope tăng tương ứng.
- Các giả thuyết khác (non-HTTP FD leak, upstream latency, TIME_WAIT churn) được kiểm tra.

### 24.2. Phân biệt trigger và root cause

Trigger có thể là upstream 404 rate tăng sau deploy; root cause là error branch bỏ qua response body. Contributing factors: pool max thấp, không có alert leased/pending, test suite chỉ cover 200 path. Ghi đủ để ngăn lặp lại.

## 25. Runbook kiểm tra trước/sau mitigation

### Trước

- [ ] Ghi deployment version, instance/pod ID, start time.
- [ ] Chụp FD count/soft/hard limits.
- [ ] Chụp TCP states và remote destinations.
- [ ] Chụp pool leased/idle/pending/max theo downstream.
- [ ] Ghi requests/s, in-flight, timeouts, retries, body bytes.
- [ ] So healthy replica/previous baseline.
- [ ] Lưu thread dump/diagnostics có bảo vệ nếu cần.
- [ ] Redact token, Cookie, query secrets, PII và payload.

### Trong

- [ ] Giảm traffic không thiết yếu/concurrency nếu pool/FD gần cạn.
- [ ] Giữ retry bounded; disable unsafe retry nếu có side effects.
- [ ] Mở breaker/load shed theo runbook khi upstream/pool bão hòa.
- [ ] Restart canary sau khi lưu evidence nếu cần khôi phục.
- [ ] Không restart toàn bộ cùng lúc nếu sẽ tạo connection/TLS storm.
- [ ] Nâng limit chỉ sau capacity review và theo change control.

### Sau

- [ ] Xác minh FD slope ngừng tăng khi traffic ổn định.
- [ ] Xác minh CLOSE_WAIT/pool pending/leased trở về baseline.
- [ ] Xác minh request success/error/timeout và retry rate.
- [ ] Replay test lỗi 404/429/503, decode exception, cancel/timeout.
- [ ] Đảm bảo body owner/cleanup có test hồi quy.
- [ ] Thêm dashboard/alerts và owner cho từng downstream pool.
- [ ] Theo dõi ít nhất một chu kỳ traffic/idle TTL phù hợp.
- [ ] Ghi root cause, trigger, contributing factors và follow-ups.

## 26. Ma trận kiểm thử vận hành response-body/socket lifecycle

| ID | Kịch bản | Expected |
|---|---|---|
| R01 | JDK 200 + ofString | Body đã consume trước return |
| R02 | JDK 404 + ofInputStream | Stream được close khi return empty |
| R03 | JDK decoder exception | Stream vẫn close trong finally |
| R04 | JDK oversized body | Byte cap hit; stream close |
| R05 | JDK async response then cancel | Body owner đóng nếu response tới |
| R06 | HC5 200 ResponseHandler | Entity consumed; pool lease release |
| R07 | HC5 503 + large error body | Bounded error handling, cleanup |
| R08 | HC5 exception during entity read | Response/connection được đóng/discard |
| R09 | RestClient retrieve DTO | Converter consume response |
| R10 | RestClient toBodilessEntity | Body được xử lý theo framework |
| R11 | RestClient exchange callback | Response/body không thoát lifecycle |
| R12 | RestTemplate custom extractor | Stream đóng cả exception branch |
| R13 | Interceptor reads body | Không làm converter nhận body rỗng/leak |
| R14 | WebClient bodyToMono | Body consumed after subscription |
| R15 | WebClient 404 releaseBody | Body released, next request hoạt động |
| R16 | WebClient createException | Error body lifecycle hoàn tất |
| R17 | WebClient DataBuffer manual | Release success/error/cancel/discard |
| R18 | WebClient cancel after headers | Cleanup stream/connection/buffers |
| R19 | Retry 503 then 200 | Attempt trước cleanup trước retry |
| R20 | Timeout during body | Cancellation/cleanup đúng |
| R21 | Empty response body | No resource retained |
| R22 | Upstream closes early | CLOSE_WAIT/RESET classification đúng |
| R23 | Server keeps alive | Reuse có thể xảy ra sau body consume |
| R24 | Server Connection: close | New connection expected |
| R25 | Pool max=1 with error responses | No indefinite leased/pending growth |
| R26 | 10k sequential requests | FD count ổn định sau settle |
| R27 | 100 concurrent slow responses | In-flight/pool bounded |
| R28 | HTTP/2 multiple streams | Stream count khác socket count |
| R29 | HTTP client created per request | Test/architecture check phát hiện churn |
| R30 | Application shutdown | Client/pool/provider closed |
| R31 | Linux EMFILE simulation | Fail classification/diagnostics |
| R32 | Windows handle/TCP snapshot | Correct OS-specific diagnostics |
| R33 | Container limit lower than host | Runtime limit detected |
| R34 | Non-HTTP file leak | FD classification tìm ra files/pipes |
| R35 | TIME_WAIT spike | Không nhầm với process FD leak |
| R36 | CLOSE_WAIT grows | Tìm socket/body owner |
| R37 | Retry storm | Budget/concurrency cap works |
| R38 | Breaker OPEN | Logical rejects tăng; không mở socket |
| R39 | TLS reconnect after idle | Connection churn/handshake metrics |
| R40 | Error body contains secret | Logs redacted, body released |

## 27. Anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ tăng ulimit khi FD chạm 100% | Leak vẫn còn, chỉ chạm ngưỡng muộn hơn | Tìm FD owner và leak slope |
| Tạo HttpClient/RestClient/WebClient mỗi request | Pool churn, sockets/TLS handshakes tăng | Reuse theo lifecycle |
| Bỏ response body sau khi đọc status | Socket/lease có thể bị giữ | Consume/discard/close body |
| Retry trước khi cleanup response cũ | Leased connection tăng, pool cạn | Cleanup trong attempt scope |
| Dựa vào GC để close stream | Cleanup không deterministic | try-with-resources/finally/reactive release |
| Chỉ test HTTP 200 | Bỏ sót error branches | Test 404/429/503/decode/cancel |
| Error handler đọc body không giới hạn | Heap pressure/large payload | Bounded error body |
| Logging interceptor buffer mọi body | Memory tăng, payload lộ | Safe metadata, bounded redaction |
| CLOSE_WAIT và TIME_WAIT bị gọi chung | Sai root cause | Phân biệt peer-close và TCP cleanup |
| TIME_WAIT tăng được coi process FD leak | Restart/tune sai hướng | So FD count và TCP states |
| FD count = TCP connection count | Bỏ sót file/pipe/event descriptors | Phân loại /proc/<pid>/fd/handles |
| Pool leased=max được coi chắc chắn leak | Bỏ qua concurrency/upstream slowness | Correlate in-flight/body age/pending |
| Tăng pool không giới hạn | Upstream overload và FD exhaustion | Bounded pool + bulkhead |
| Tạo Gauge từ snapshot một lần | Dashboard stale | Supplier đọc stats mới |
| Không đóng client/pool lúc shutdown | Resource còn sống trong lifecycle | Bean destroy/close owner rõ |
| WebClient Mono tạo nhưng không subscribe | Không có request hoặc side effects vô chủ | Structured reactive chain |
| WebClient raw DataBuffer không release | Direct memory/resource leak | Consume/release on all paths |
| JDK InputStream không close | Socket/body resource bị giữ | try-with-resources |
| Apache response không consume/close | Connection không về pool | ResponseHandler/entity lifecycle |
| RestClient exchange callback trả raw stream ra ngoài | Response lifecycle thoát callback | Consume/map trong callback |
| Mọi SocketException đều retry | Retry storm khi FD đã cạn | Classify transient vs local exhaustion |
| Retry POST Payment sau timeout mù | Double side effect | Idempotency/reconciliation |
| Restart toàn cluster cùng lúc | Connection/TLS storm | Canary/rolling recovery |
| Chỉnh TIME_WAIT timers không bằng chứng | Tăng network risk | Đo connection churn/ephemeral ports |
| Host ulimit được coi là container limit | Sai capacity estimate | Inspect runtime process limits |
| Windows dùng lệnh /proc/ulimit | Không chẩn đoán được | Process handles/Get-NetTCPConnection |
| Không theo dõi pool pending | Chỉ phát hiện khi request timeout | Alert pool acquire pressure |
| Không theo dõi FD slope | Chỉ biết khi cạn | Trend + headroom alert |
| Đổ mọi lỗi vào “network” | Không biết phase/owner | Phân loại FD/pool/TCP/body/upstream |

## 28. Bài tập thực hành

### Bài tập A — Reproduce response body leak bằng pool nhỏ

**Mục tiêu:** Chứng minh error path có thể giữ connection lease.

1. Tạo local HTTP/1.1 server trả 404 với body dài.
2. Cấu hình Apache HC5 pool per-route max=1.
3. Viết adapter có nhánh 404 return ngay nhưng không consume/release entity.
4. Gửi request đầu, sau đó gửi request thứ hai và quan sát pool pending/timeout.
5. Sửa bằng ResponseHandler/EntityUtils bounded consume hoặc close response đúng cách.
6. Lặp hàng trăm requests, quan sát leased/pending/FD count sau settle.

**Tiêu chí đạt:** Giải thích được sự khác nhau giữa response body chưa consume, connection không reusable và FD leak; không chỉ dựa vào một timeout ngẫu nhiên.

### Bài tập B — JDK InputStream cleanup

1. Local HttpServer trả 200, 404, 503 và body lớn.
2. Dùng BodyHandlers.ofInputStream.
3. Viết tests cho success, not found, decode exception và body vượt cap.
4. Đảm bảo mọi nhánh đóng stream.
5. Gửi request tiếp theo để xác nhận client tiếp tục hoạt động.
6. So với BodyHandlers.ofString/discarding và ghi rõ body-consumption semantics.

**Tiêu chí đạt:** Không có nhánh return/throw nào bỏ qua stream ownership; body limit được áp trước khi buffer vô hạn.

### Bài tập C — WebClient cancel và DataBuffer

1. Dùng mock server gửi headers ngay, body từng chunk chậm.
2. Consume qua bodyToMono/bodyToFlux.
3. Tạo test cancellation giữa stream bằng StepVerifier.
4. Nếu thao tác DataBuffer thủ công, kiểm success/error/cancel/discard release.
5. Kiểm pool active/pending/direct memory trở về baseline.
6. Gửi request mới sau cancel để phát hiện connection bị giữ.

**Tiêu chí đạt:** Không gọi subscribe() side-effect không owner, không block event loop và cleanup đúng cancellation.

### Bài tập D — Chẩn đoán FD trên Linux và Windows

1. Chạy local service phát sinh 100 requests song song tới test server chậm.
2. Lấy FD/process handle count, TCP states và pool stats.
3. Đóng/consume body đúng cách, lặp workload nhiều batches.
4. Tạo một biến thể cố ý leak InputStream/response trong test-only branch.
5. So trend trước/sau, phân biệt ESTABLISHED, CLOSE_WAIT và TIME_WAIT.
6. Lặp trên Windows nếu môi trường hỗ trợ; dùng Get-NetTCPConnection và HandleCount.

**Tiêu chí đạt:** Chỉ ra được bằng chứng process FD leak so với TIME_WAIT churn; không thay system TCP settings theo phỏng đoán.

### Bài tập E — Incident drill

1. Dùng synthetic load tạo pool pending và FD utilization cao trong test environment.
2. Thực hành triage 15 phút: snapshot limits, FD, TCP states, pool, retry và traffic.
3. Chọn mitigation có kiểm soát: rate limit, bulkhead, canary restart hoặc limit adjustment nếu có evidence.
4. Viết incident timeline, trigger, root cause và follow-up tests.
5. Chứng minh sau fix FD slope ổn định và request error rate phục hồi.

**Tiêu chí đạt:** Bảo toàn evidence, không restart cả cluster hoặc tăng pool vô hạn, không retry side-effect requests mù.

## 29. Câu hỏi tự kiểm tra

1. File descriptor là gì trong Linux?
2. Vì sao TCP socket thường tiêu thụ một FD trong JVM?
3. EMFILE và ENFILE khác nhau ở phạm vi nào?
4. Vì sao SocketException “Too many open files” không chứng minh response body leak?
5. RLIMIT_NOFILE khác fs.file-max thế nào?
6. Vì sao ulimit trong shell có thể khác limit của systemd service?
7. Vì sao host limit có thể khác container runtime limit?
8. Windows HandleCount có đồng nghĩa TCP socket count không?
9. FD, socket, TCP connection và HTTP request khác nhau ra sao?
10. TIME_WAIT có nhất thiết giữ process FD không?
11. CLOSE_WAIT cho biết peer và local side đã làm gì?
12. SYN_SENT tăng có thể gợi ý những vấn đề nào?
13. Vì sao một HTTP/2 connection có thể có nhiều in-flight requests?
14. Connection pool leased khác OS FD count như thế nào?
15. Response body chưa consume có thể ảnh hưởng HTTP/1.1 reuse ra sao?
16. Vì sao đọc status 404 không có nghĩa body đã được đóng?
17. JDK BodyHandlers.ofString khác ofInputStream thế nào?
18. Khi dùng ofInputStream, ai sở hữu stream và phải đóng ở đâu?
19. Vì sao response body cần được xử lý cả ở nhánh 429/503?
20. Vì sao retry trước cleanup response có thể làm pool cạn?
21. Apache HC5 ResponseHandler giúp quản lý response lifecycle thế nào?
22. Nếu dùng CloseableHttpResponse trực tiếp, cần làm gì với entity?
23. RestClient retrieve body được message converter xử lý ra sao?
24. toBodilessEntity phù hợp tình huống nào?
25. RestClient exchange callback cần chú ý lifecycle gì?
26. WebClient bodyToMono khác Mono.empty như thế nào?
27. Khi dùng exchangeToMono, releaseBody có tác dụng gì?
28. Vì sao không được gọi bodyToMono hai lần trên một ClientResponse?
29. DataBuffer thủ công cần release trong những đường nào?
30. Cancellation trong reactive chain có thể làm resource nào cần cleanup?
31. Vì sao GC không phải cơ chế đóng response stream đáng tin?
32. Pool leased=max có luôn là leak không?
33. Pool pending tăng nhưng FD count ổn có thể chỉ ra điều gì?
34. TIME_WAIT tăng cùng connection creation rate có thể là gì?
35. Lệnh nào xem process FD và TCP state trên Linux?
36. Vì sao /proc/<pid>/limits đáng tin hơn shell ulimit trong incident?
37. /proc/sys/fs/file-nr dùng để kiểm gì?
38. Get-NetTCPConnection -OwningProcess dùng trong tình huống nào?
39. Vì sao cần xem sidecar/service mesh descriptors riêng?
40. Vì sao tăng ulimit có thể chỉ trì hoãn sự cố?
41. Khi nào tăng FD limit là biện pháp hợp lệ?
42. Những metrics tối thiểu nào giúp phát hiện FD leak?
43. Vì sao FD utilization và FD slope đều cần quan sát?
44. Vì sao Gauge từ PoolStats snapshot có thể stale?
45. Vì sao phải đăng ký gauge một lần thay vì mỗi request?
46. Retry có thể làm FD/socket exhaustion nặng hơn thế nào?
47. Khi nào nên giảm concurrency hoặc mở circuit breaker?
48. Vì sao không restart mọi pod cùng lúc?
49. Payment POST timeout sau khi gửi body có thể có outcome nào?
50. Một test pool max=1 giúp phát hiện lỗi lifecycle ra sao?
51. Vì sao test leak không nên chỉ assert FD count tuyệt đối?
52. Làm sao phân biệt response body leak với slow response hợp lệ?
53. Thread dump có thể giúp tìm stream owner đang giữ tài nguyên ra sao?
54. Heap dump có những giới hạn gì khi điều tra native FD/direct memory?
55. Vì sao logging interceptor đọc response body có thể gây lỗi?
56. Vì sao không nên log toàn bộ error body trong incident?
57. Một FD budget cần tính những thành phần nào ngoài HTTP sockets?
58. Ephemeral port exhaustion khác EMFILE thế nào?
59. Vì sao HTTP/2 stream concurrency cần bulkhead riêng với max connections?
60. Những điều kiện nào chứng minh fix đã ngăn leak tái diễn?

## 30. Checklist vận hành và phát hành

- [ ] Đã hiểu EMFILE/ENFILE và giới hạn per-process/system-wide.
- [ ] Đã phân biệt FD count, socket count, TCP states và HTTP pool metrics.
- [ ] Đã phân biệt CLOSE_WAIT với TIME_WAIT.
- [ ] Đã xem process limits thực tế trong container/service.
- [ ] Đã kiểm FD trend trên cùng instance và cùng time window.
- [ ] Đã phân loại socket FD với files/pipes/event descriptors.
- [ ] Đã kiểm Linux/Windows diagnostics đúng OS.
- [ ] Đã kiểm sidecar/service mesh descriptors khi có.
- [ ] Client/pool/ConnectionProvider có owner và application lifecycle rõ.
- [ ] Không tạo client/pool mỗi request.
- [ ] Total/per-route connections có giới hạn.
- [ ] Pending acquire queue/timeout có giới hạn.
- [ ] Bulkhead/concurrency cap theo downstream.
- [ ] Mỗi response body có đúng một owner.
- [ ] JDK InputStream đóng trên success/error/exception/cancel.
- [ ] Apache HC5 entity consume/release trên mọi path.
- [ ] RestClient/RestTemplate converters và callbacks không giữ raw response.
- [ ] WebClient response body được consume hoặc release.
- [ ] DataBuffer thủ công release success/error/cancel/discard.
- [ ] Retry chỉ schedule sau cleanup attempt trước.
- [ ] Error body có byte limit.
- [ ] Logging/tracing không buffer body vô hạn hoặc lộ secrets.
- [ ] Timeout/cancellation propagation đã test.
- [ ] POST side effects có idempotency/reconciliation.
- [ ] Pool stats và FD metrics đọc đúng giá trị hiện tại.
- [ ] Alert có FD utilization/slope, CLOSE_WAIT, pool pending và churn.
- [ ] TIME_WAIT không bị gắn nhãn process FD leak.
- [ ] Capacity budget có DB/log/telemetry/runtime/headroom.
- [ ] FD limit chỉ tăng sau capacity review.
- [ ] Incident runbook giữ evidence trước restart khi khả thi.
- [ ] Restart canary/rolling, tránh TLS connection storm.
- [ ] Test pool max=1/2 và error body paths.
- [ ] Test JDK InputStream cleanup và bounded response.
- [ ] Test HC5 pool returns leased to baseline.
- [ ] Test WebClient cancel/DataBuffer release.
- [ ] Load test nhiều batches, không có FD slope tuyến tính.
- [ ] Shutdown đóng client/pool/provider đúng thứ tự.
- [ ] Có incident report với trigger/root cause/evidence/fix.
- [ ] Có regression tests và owner cho downstream/client pool.
- [ ] Content QA chuyên môn là bước pipeline tiếp theo.

## 31. Tài liệu chính thức và API tham khảo

Các nguồn dưới đây là tài liệu đối chiếu cho Java 21, Spring Framework 6.1/Spring Boot 3.3, Apache HttpClient 5 và Linux networking. Tên API/metrics cụ thể phải khớp dependency/runtime thực tế.

- **Java SE 21 HttpClient:** [HttpClient Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client lifecycle, send/sendAsync và body handlers.
- **Java SE 21 HttpResponse BodyHandlers:** [BodyHandlers Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — ofString, discarding, ofInputStream và BodySubscriber.
- **Java SE 21 InputStream:** [InputStream Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html) — readNBytes, close và resource ownership.
- **Spring Framework 6.1 RestClient:** [REST Clients Reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — retrieve, exchange, converters, request factories.
- **Spring Framework 6.1 WebClient:** [WebClient Reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html), [ClientResponse Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/ClientResponse.html) — bodyToMono/Flux, releaseBody, exchangeToMono.
- **Spring Core DataBuffer:** [DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html) — buffer release/ownership.
- **Apache HttpComponents Client 5:** [Client 5 Reference](https://hc.apache.org/httpcomponents-client-5.5.x/index.html) — classic response handling, pooling, manager lifecycle.
- **Apache HC5 Pooling Connection Manager:** [Javadoc](https://javadoc.io/doc/org.apache.httpcomponents.client5/httpclient5/latest/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — total/per-route stats and pool management.
- **Reactor Netty HTTP Client:** [Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html) — ConnectionProvider, pool metrics and lifecycle.
- **Micrometer Gauges:** [Micrometer meter concepts](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — gauge state object and sampling semantics.
- **Linux procfs:** [proc_pid_fd(5)](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html), [proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html), [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html) — process descriptors, limits and file table.
- **Linux ss:** [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html) — socket statistics/TCP states.
- **Linux lsof:** [lsof documentation](https://github.com/lsof-org/lsof) — open file/socket ownership.
- **systemd resource limits:** [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) — LimitNOFILE and process execution context.
- **Docker run ulimit:** [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/) — runtime ulimit configuration.
- **Windows TCP diagnostics:** [Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection), [Get-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-process) — connection states and process metadata.
- **Microsoft Sysinternals Handle:** [Handle documentation](https://learn.microsoft.com/en-us/sysinternals/downloads/handle) — process handle inspection.

**Lưu ý áp dụng:** Ví dụ code là mẫu giảng dạy, cần imports/dependencies/beans và local mock server phù hợp trước khi compile. Không chạy Gradle/JUnit, không truy cập file khác hoặc thực hiện Content QA chuyên môn trong bước viết bài này. Khi triển khai, kiểm đúng HC5/Reactor Netty versions, Spring request factory, body ownership, pool shutdown order, OS limits và security policy. Các lệnh chẩn đoán phải chạy với quyền được phép; output có thể chứa path/host/process metadata nhạy cảm.

**Ghi nhớ:** **FD exhaustion, socket churn và response body leak có liên quan nhưng không phải một hiện tượng.** EMFILE/ENFILE cần kiểm giới hạn process/kernel; TIME_WAIT thường phản ánh TCP cleanup/churn chứ không tự chứng minh process còn giữ FD; CLOSE_WAIT kéo dài là lý do kiểm local socket/body cleanup. Trong HTTP client, mỗi response body phải được consume hoặc release trên mọi nhánh success, error, timeout và cancellation. Reuse client/pool theo application lifecycle, giới hạn concurrency/pending, đo FD trend cùng TCP states và pool leased/idle/pending. Chỉ tăng FD limits sau capacity review; sửa ownership/lifecycle và kiểm bằng pool nhỏ, mock server, nhiều batches và canary. Như vậy sự cố được khôi phục có bằng chứng và không tái diễn chỉ sau một lần restart.
