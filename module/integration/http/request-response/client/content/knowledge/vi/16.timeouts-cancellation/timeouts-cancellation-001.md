# Phân biệt DNS, pool acquire, connect và TLS handshake timeout

## 1. Vì sao phải phân biệt bốn loại timeout?

Giả sử một ứng dụng Đặt hàng gửi `GET https://inventory.example.com/v1/stocks/SKU-42`. Sau ba giây không thấy kết quả, log chỉ ghi: `Inventory request timeout`. Thông điệp này **chưa đủ để biết request đang gặp vấn đề ở đâu**.

Một lần gọi HTTP có thể phải chờ:

1. **DNS:** phân giải hostname thành địa chỉ phù hợp.
2. **Pool acquire:** xin một connection từ pool hoặc chờ quyền tạo/sử dụng connection.
3. **TCP connect:** thiết lập kết nối TCP đến IP:port của server hoặc proxy.
4. **TLS handshake:** thương lượng TLS, xác minh chứng chỉ và thiết lập khóa mã hóa cho HTTPS.

Sau bốn giai đoạn ấy, client còn phải gửi request, chờ response headers, đọc body và đóng/hoàn trả connection. Một kết nối HTTP đã mở sẵn có thể **bỏ qua phần lớn giai đoạn kết nối**; một request khác có thể bị kẹt ở pool trước khi bất kỳ packet nào tới server.

Bài học thuộc chương **Timeout và hủy** trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, với mục tiêu rộng hơn là thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, phương thức, xác thực, phản hồi, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Chủ đề trực tiếp là **phân biệt DNS, pool acquire, connect và TLS handshake timeout**.

Sau bài học, bạn có thể:

- Xác định đúng chặng bị chậm thay vì gom mọi lỗi vào “HTTP timeout”.
- Hiểu timeout nào áp dụng khi tái sử dụng kết nối và timeout nào chỉ xảy ra khi tạo kết nối mới.
- Cấu hình các giới hạn tương ứng trong **Apache HttpClient 5 Classic**, **Reactor Netty/WebClient** và biết những giới hạn cấu hình của **JDK HttpClient**.
- Thiết kế **deadline toàn lời gọi**, phối hợp cancellation, retry và idempotency.
- Quan sát các pha mạng, phân biệt lỗi chưa có HTTP response với `502/503/504` do gateway trả.
- Xây test xác định được DNS chậm, pool hết connection, connect bị treo và TLS handshake không hoàn tất.

> **Phiên bản và phạm vi:** Ví dụ Java hướng tới Java 17+, Apache HttpClient 5.2+ Classic và Spring Framework 6.x/WebClient với Reactor Netty tương thích. Một số API timer/connection manager thay đổi theo version. Không áp dụng nguyên xi mã Apache HttpClient 4.x cho 5.x; xác nhận dependency/version của dự án khi triển khai.

## 2. Sơ đồ vòng đời và nơi các timeout có thể tác động

```mermaid
flowchart TD
    A["Ứng dụng bắt đầu HTTP operation"] --> B["Chọn route, proxy, connection manager"]
    B --> C["Chờ acquire connection từ pool"]
    C --> D{"Có connection tái sử dụng?"}
    D -->|Có| H["Gửi HTTP request"]
    D -->|Chưa: cần tạo mới| E["DNS resolution nếu cần"]
    E --> F["TCP connect tới endpoint / proxy"]
    F --> G["TLS handshake nếu HTTPS"]
    G --> H
    H --> I["Chờ response headers"]
    I --> J["Đọc / tiêu thụ response body"]
    J --> K["Đóng response, release/reuse connection"]
```

**Đây là sơ đồ khái niệm, không phải thứ tự tuyệt đối áp dụng cho mọi implementation.** Trong một số client, DNS có thể xảy ra trước lúc pool quyết định route; trong stack khác, pool chọn connection trước rồi resolver chỉ được gọi khi cần mở connection mới. Proxy, HTTP/2, TLS session resumption, nhiều địa chỉ IP và async connection management cũng thay đổi điểm phát sinh event.

| Phạm vi | Đợi điều gì? | Khi nào có thể bỏ qua? | Triệu chứng thường thấy |
| --- | --- | --- | --- |
| **DNS resolution timeout** | Có được địa chỉ IP từ tên miền không? | IP đã cache, dùng địa chỉ trực tiếp, proxy chịu trách nhiệm resolve | Tra hostname rất lâu, chưa có TCP connect |
| **Pool acquire timeout** | Có được connection/slot từ manager không? | Không dùng pool hoặc pool đang có tài nguyên ngay | Queue pending tăng, server chưa thấy request |
| **TCP connect timeout** | TCP handshake tới IP:port có hoàn tất không? | Connection đã được reuse | Không bắt tay TCP được, không có HTTP response |
| **TLS handshake timeout** | TLS negotiation và xác minh cần thiết có kết thúc không? | Kết nối TLS đã mở và reuse, hoặc HTTP không TLS | TCP đã mở nhưng chưa có HTTP request hợp lệ |

**Không có một timeout riêng lẻ nào trong bảng tự bảo đảm toàn bộ nghiệp vụ kết thúc đúng hạn.** Timeout từng pha và deadline tổng giải quyết hai câu hỏi khác nhau.

## 3. Bảng đối chiếu ngắn: không dùng sai tên timeout

| Câu hỏi | Tên thường gặp | Ví dụ stack |
| --- | --- | --- |
| Chờ DNS query tối đa bao lâu? | DNS query/resolve timeout | Reactor Netty DNS resolver `queryTimeout`, nếu resolver được cấu hình |
| Chờ lấy connection từ pool tối đa bao lâu? | Pool acquire/lease timeout | Reactor Netty `pendingAcquireTimeout`; Apache `connectionRequestTimeout` |
| Chờ TCP connect đến một địa chỉ tối đa bao lâu? | Connect timeout | Netty `CONNECT_TIMEOUT_MILLIS`; Apache `ConnectionConfig.connectTimeout` |
| Chờ TLS handshake tối đa bao lâu? | TLS/SSL handshake timeout | Reactor Netty `handshakeTimeout`; Apache 5 `TlsConfig.handshakeTimeout` trên stack hỗ trợ |
| Chờ response/read I/O bao lâu? | Response/read/socket timeout | Reactor Netty `responseTimeout`; Apache `responseTimeout`/`socketTimeout` |
| Toàn bộ operation được phép mất bao lâu? | Overall deadline/call timeout | Policy cấp ứng dụng; một số thư viện có request/call timeout nhưng phạm vi cần kiểm chứng |

**Một từ “connect” có thể bao hàm nhiều việc trong log cấp cao**, nhưng ở cấp TCP và TLS, **TCP connect hoàn tất không đồng nghĩa HTTPS session đã sẵn sàng**. Để chẩn đoán đúng, phải nhìn từng event và cấu hình cụ thể của transport.

## 4. DNS resolution: điều gì thực sự đang được chờ?

Khi ứng dụng kết nối tới `inventory.example.com`, hệ thống có thể cần tìm địa chỉ IPv4/IPv6. Resolver có thể phải hỏi DNS server, sử dụng cache, áp TTL của record hoặc trả kết quả từ cấu hình hệ điều hành.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant R as Resolver/cache
    participant D as DNS server
    C->>R: resolve(inventory.example.com)
    alt Cache hit
        R-->>C: IP từ cache
    else Cần tra DNS
        R->>D: A / AAAA query
        D-->>R: IP hoặc lỗi/timeout
        R-->>C: Kết quả resolve
    end
    Note over C: Có IP mới có thể thử TCP connect
```

**DNS timeout** nhằm hạn chế thời gian đợi một hoạt động resolve/query theo cơ chế của resolver. Nó khác TCP connect timeout ở điểm: **chưa biết địa chỉ cụ thể để tạo TCP connection**.

Những điều cần hiểu:

- DNS query qua UDP/TCP có thể có retry, nhiều nameserver và nhiều bản ghi. Một giá trị `queryTimeout` không nhất thiết là **deadline tuyệt đối** cho mọi biến thể resolver.
- **DNS cache** có thể làm lần gọi đầu chậm nhưng các lần tiếp theo nhanh. TTL cache, negative caching và resolver của OS/JVM không giống nhau ở mọi stack.
- Một hostname có nhiều địa chỉ A/AAAA: sau khi resolve, client có thể thử **nhiều TCP connect attempt**. Timeout một attempt không tự giới hạn tổng thời gian thử mọi địa chỉ.
- Nếu HTTP client dùng **forward proxy**, tên miền của upstream có thể được proxy phân giải thay vì client; nơi DNS xảy ra phụ thuộc proxy mode và cấu hình.
- DNS thành công **không có nghĩa server sẵn sàng**: IP có thể không mở cổng, không reachable hoặc TLS certificate không phù hợp.

### 4.1. Vì sao connectTimeout không bảo đảm DNS có deadline?

Không phải mọi HTTP library đều áp một `connectTimeout` lên hệ thống DNS resolver. Ví dụ một API mở socket có thể gọi resolver trước khi đặt socket connect timeout. Khi resolver dựa trên cơ chế OS blocking, việc **cancel resolve** có thể có giới hạn.

**Đừng đo DNS time bằng cách lấy tổng elapsed trừ connect time rồi kết luận**: request có thể còn chờ pool, TLS, proxy hoặc queue. Cần event/timer per-stage hoặc resolver test double để đo chính xác.

## 5. DNS: cache, đổi IP và nhiều tuyến kết nối

DNS chậm không chỉ vì server DNS không trả lời. Nó còn liên quan **hệ thống đang dùng cache ở đâu và trong bao lâu**.

| Tình huống | Hành vi có thể xảy ra | Rủi ro nếu cấu hình sai |
| --- | --- | --- |
| Positive cache hit | Không cần DNS query mới | Giữ IP cũ lâu hơn chính sách failover |
| Negative cache hit | Lỗi phân giải có thể trả rất nhanh | Tạm thời không thấy record vừa được khôi phục |
| DNS có nhiều A/AAAA | Client thử IPv6/IPv4 hay nhiều IP theo policy | Tổng connect time lớn hơn timeout một attempt |
| Upstream dùng DNS-based load balancing | IP thay đổi theo TTL | Pool/reuse vẫn nối tới IP cũ nếu connection còn sống |
| Proxy resolve upstream | Client chỉ resolve proxy | Đổ lỗi nhầm DNS local của target |
| Service discovery thay DNS | Resolver/registry cung cấp địa chỉ endpoint | Chính sách timeout cần tính cả discovery |

**TTL DNS không phải TTL của connection pool.** DNS cache hết hạn có thể làm hostname được resolve lại khi mở connection mới, nhưng một TLS connection cũ đã được pool reuse **không tự bị đóng chỉ vì record DNS đổi**.

### 5.1. Kiểm thử DNS chậm thế nào?

Ưu tiên **resolver giả lập có kiểm soát** hoặc DNS test service riêng; đừng dùng một tên miền Internet ngẫu nhiên rồi chờ timeout vì các hệ điều hành có cache khác nhau. Xác minh:

1. Resolver có thật sự bị gọi khi không có connection tái sử dụng?
2. Chậm ở A, AAAA, retry hay nameserver nào?
3. HTTP request bị giới hạn bởi **DNS timeout hoặc overall deadline** nào?
4. Hủy operation có ngừng tiêu thụ tài nguyên hay còn một blocking resolver call?
5. Số TCP connect attempt bằng 0 khi chưa có IP hay không?

## 6. Pool acquire: chờ quyền sử dụng connection

Connection pool giữ các connection phù hợp để tái sử dụng và giới hạn số connection có thể dùng. Khi mọi connection cho một route đã được thuê hoặc chưa có capacity mở thêm connection, request mới có thể vào hàng chờ.

```mermaid
flowchart TD
    A["Request A"] --> P["Connection pool"]
    B["Request B"] --> P
    C["Request C"] --> P
    P --> L["Leased / đang sử dụng"]
    P --> V["Available / có thể reuse"]
    P --> W["Pending / đợi acquire"]
    W -.-> T["Pool acquire timeout"]
    L --> S["Upstream / response body"]
    S --> R["Consume hoặc close response"]
    R --> V
```

**Pool acquire timeout** đo thời gian một request phải **đợi connection manager cấp tài nguyên** theo policy. Nó không mô tả TCP connect và không chứng minh upstream đã nhận request.

Ví dụ pool giới hạn `maxConnPerRoute = 2`, hai connection đang được sử dụng bởi response body chưa đọc xong. Request thứ ba chờ tối đa `700 ms` để thuê connection. Nếu không có connection trống, nó có thể thất bại **mà không resolve DNS mới, không TCP connect mới và không gửi HTTP request nào**.

### 6.1. Pool acquire có thể cần trước hoặc sau resolve?

Tùy implementation, pool quản lý connection bằng **route/key đã xác định** hoặc các tiêu chí bổ sung, còn DNS có thể được thực hiện khi cần tạo connection. Vì vậy không nên ghi một thứ tự event cứng là “DNS luôn trước acquire” hoặc “acquire luôn trước DNS”.

Điều cần phân biệt là **bản chất phần việc**:

- Pool acquire đợi **tài nguyên trong client/connection manager**.
- DNS đợi **phân giải tên**.
- TCP connect đợi **kết nối mạng tới endpoint**.
- TLS handshake đợi **thỏa thuận kênh bảo mật**.

### 6.2. Pool acquire timeout không phải rate limiter

`maxConnPerRoute = 20` không đồng nghĩa upstream chỉ nhận 20 request/giây. Connection có thể phục vụ nhiều request lần lượt, và HTTP/2 có thể multiplex nhiều stream trên một connection. Muốn giới hạn quota 100 request/giây cần **rate limiter** hoặc cơ chế admission control khác.

## 7. Vì sao pool bị nghẽn dù server không chậm?

Một nguyên nhân quan trọng là **response/body không được tiêu thụ hoặc đóng** theo contract.

| Nguyên nhân | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| Response stream bị giữ mở | `leased` cao, `pending` tăng | Rà soát nhánh success/error/cancel |
| Concurrency cao hơn capacity | Nhiều caller cùng một route | Đo in-flight và nhu cầu thực |
| Streaming body lâu | Connection bị thuê lâu | Thời gian stream và phân vùng workload |
| Upstream trả byte nhỏ giọt | Read không timeout nhưng request kéo dài | Overall deadline, slow-call metric |
| Retry không giới hạn | Nhiều attempt tranh pool | Đếm attempt ở client/gateway |
| Một route nóng chiếm tổng pool | Route khác cũng khó acquire | Per-route quota, pool isolation/bulkhead |
| HTTP client tạo mới mỗi request | Mất connection reuse, overhead cao | Lifecycle singleton, shutdown đúng |

### 7.1. Trả connection đúng cách

Trong Apache HttpClient 5 Classic, ưu tiên response handler hoặc đóng response theo API phù hợp. Với Spring `RestClient` và `RestTemplate`, để framework xử lý lifecycle bình thường, nhưng interceptor không được **nuốt/giữ stream** ngoài hợp đồng.

Với `WebClient`, cần **subscribe và tiêu thụ body hoặc release body đúng cách**, đặc biệt khi dùng `exchangeToMono()`/`exchangeToFlux()` hay xử lý `DataBuffer`. Cancellation phải được kết hợp với kiểm thử resource release.

**Đừng tăng pool vô hạn khi thấy acquire timeout.** Nếu leak chưa được sửa, tăng capacity chỉ trì hoãn lúc hệ thống cạn tài nguyên và có thể khiến upstream nhận tải vượt quá năng lực.

## 8. TCP connect: giai đoạn bắt tay TCP

Sau khi đã chọn địa chỉ IP và có quyền tạo/thuê connection mới, client cần kết nối tới IP:port:

```mermaid
sequenceDiagram
    participant C as Client TCP stack
    participant S as Server / proxy TCP stack
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection đã thiết lập
```

**Connect timeout** là thời gian dành cho một nỗ lực tạo TCP connection. Nó khác với:

- **Connection refused:** endpoint từ chối rất nhanh; có thể trả lỗi ngay, không cần đợi hết timeout.
- **DNS failure:** không có địa chỉ để kết nối.
- **Pool acquire timeout:** chưa có quyền dùng connection dù upstream khỏe.
- **TLS handshake timeout:** TCP đã kết nối nhưng HTTPS chưa hoàn tất.
- **HTTP 503/504:** chỉ tồn tại sau khi đã có một **HTTP response**.

Connect timeout còn chịu ảnh hưởng việc client thử nhiều IP, proxy, resolver, network stack và retry. Một attempt có `1.5s` không có nghĩa mọi địa chỉ/route đều hoàn tất trong `1.5s`.

### 8.1. Những lý do connect chậm

- Firewall/network policy **drop** SYN mà không trả TCP RST.
- IP cũ từ DNS cache không còn reachable.
- NAT/route hoặc đường truyền gặp lỗi.
- Endpoint đang bão tài nguyên.
- Client đang kết nối tới **proxy** chứ không phải target trực tiếp.
- IPv6 không đi được nhưng resolver trả AAAA trước A, tùy cơ chế thử nhiều địa chỉ.

Phân biệt lỗi **connect bị từ chối ngay** và **connect timeout** bằng exception, packet/transport event và elapsed time, không chỉ bằng thông điệp người dùng.

## 9. TLS handshake: sau TCP connect, trước HTTP application data

HTTPS không chỉ mở TCP. Sau khi TCP được thiết lập, hai bên cần thương lượng TLS version/cipher, xác minh chứng chỉ và chuẩn bị khóa bảo mật.

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as TLS Server / proxy
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    Note over C,S: TCP đã kết nối, chưa sẵn sàng gửi HTTP
    C->>S: TLS ClientHello
    S-->>C: ServerHello / Certificate / handshake messages
    C->>C: Xác minh certificate và hostname
    C->>S: Hoàn tất các thông điệp TLS cần thiết
    Note over C,S: TLS session đã được thiết lập
    C->>S: HTTP request qua kênh TLS
```

**TLS handshake timeout** giới hạn khoảng chờ khi quá trình thương lượng TLS không hoàn thành, theo API của transport. Nó không thay `connectTimeout` vì TCP có thể hoàn tất **nhưng server không bao giờ trả ServerHello/certificate**.

Đây còn là một ranh giới **bảo mật**: TLS handshake thất bại có thể do **chứng chỉ không tin cậy, hostname không khớp, client certificate không hợp lệ, protocol/cipher bất tương thích** hoặc do network stall. Không phải mọi `SSLHandshakeException` đều là timeout.

### 9.1. TLS handshake timeout khác SSL validation failure

| Tình huống | Kết quả thường thấy | Hành động đúng |
| --- | --- | --- |
| TCP connect thành công, server không gửi TLS messages | Handshake timeout hoặc I/O timeout | Kiểm tra proxy, endpoint, TLS server, timer |
| Certificate chain không tin cậy | TLS validation/handshake error nhanh | Sửa truststore/CA, không tắt kiểm tra |
| Hostname không khớp chứng chỉ | TLS hostname verification failure | Sửa URL/certificate/endpoint |
| Server yêu cầu mTLS, client thiếu cert | TLS handshake/auth error | Cấu hình client key material đúng |
| Protocol/cipher không có điểm chung | TLS negotiation error | Kiểm tra compatibility và chính sách bảo mật |
| TLS thành công, API trả 403 | HTTP response 403 | Điều tra Authorization và quyền API |

**Không tắt TLS certificate/hostname verification để làm test “đỡ timeout”**. Điều đó thay đổi giả định bảo mật chứ không sửa được nguyên nhân.

## 10. TLS session resumption và connection reuse

Có hai khái niệm:

- **Connection reuse:** client dùng lại **chính TCP/TLS connection** trong pool; không cần TCP connect hoặc TLS handshake mới.
- **TLS session resumption:** tạo **connection mới** nhưng TLS handshake có thể rút gọn nhờ thông tin phiên trước, tùy protocol/server/client. Đây vẫn là một lần mở TCP connection và đàm phán TLS mới.

Khi kiểm thử TLS handshake timeout, **không được vô tình reuse connection đã mở**. Nếu một request trước vẫn giữ HTTPS socket sống, request sau có thể bỏ qua TLS handshake hoàn toàn; test “server không gửi TLS” khi ấy không tác động đúng chặng muốn đo.

Với HTTP/2, nhiều stream có thể cùng dùng một TLS connection, làm số handshake ít hơn số request. Cần đo **new connection count**, không suy diễn một request tương đương một TLS handshake.

## 11. So sánh bốn pha và timeout response

Một yêu cầu HTTP có thể đi qua:

```text
  [Chọn route]
       |
  [Pool lease / acquire]   <-- pool acquire timeout
       |
  [DNS resolution]         <-- DNS resolver/query timeout
       |
  [TCP connect]            <-- connect timeout
       |
  [TLS handshake]          <-- handshake timeout
       |
  [Gửi request body]       <-- write timeout, nếu có
       |
  [Chờ response]           <-- response/read timeout
       |
  [Đọc body]               <-- read/stream timeout + size limits
       |
  [Release connection]
```

**Không phải mọi thứ luôn chạy theo đúng thứ tự này.** Hệ thống có proxy, redirect hoặc connection reuse có thể thực hiện các pha ở vị trí khác hoặc không thực hiện một số pha. Bảng giúp nhớ **ý nghĩa các đồng hồ**, không phải mô hình bắt buộc cho mọi client.

| Timeout | Có tự áp dụng cho response body? | Có tự giới hạn toàn operation? |
| --- | --- | --- |
| DNS | Không | Không |
| Pool acquire | Không | Không |
| TCP connect | Không | Không |
| TLS handshake | Không | Không |
| Response/read | Có thể liên quan từng hoạt động đọc/chờ | Thường không phải deadline toàn nghiệp vụ |
| Deadline tổng | Theo phạm vi được ứng dụng đặt | Có, nếu được thực thi trên **toàn workflow** và cancellation đủ hiệu lực |

## 12. Ngân sách timeout toàn operation

Giả sử Order API có SLA nội bộ tối đa **1.8 giây** để trả kết quả từ Inventory. Một cấu hình minh họa:

| Hạng mục | Giới hạn cục bộ | Vai trò |
| --- | --- | --- |
| DNS query | 300 ms | Không kẹt resolver quá lâu |
| Pool acquire | 250 ms | Không xếp hàng quá dài |
| TCP connect | 400 ms | Loại connect attempt chậm |
| TLS handshake | 500 ms | Không kẹt TLS negotiation |
| Response/read | 700 ms | Giới hạn chờ dữ liệu |
| **Deadline toàn operation** | **1.800 ms** | Bao trùm workflow/attempt và phần dư |

**Không lấy tổng các con số trong bảng làm thời gian cam kết.** Một số chặng có thể bỏ qua khi reuse, một số giai đoạn chạy khác thứ tự hoặc lặp qua nhiều IP/redirect. Deadline tổng phải được tính từ khi operation bắt đầu, không reset sau mỗi attempt.

Nếu mất 200 ms chờ pool, 250 ms DNS, 350 ms connect và 300 ms TLS, thì đã tiêu thụ 1.100 ms của ngân sách 1.800 ms; phần còn lại chỉ khoảng **700 ms** cho gửi request, chờ/đọc response, xử lý và dự phòng. Không thể cấp lại 1.800 ms cho request tiếp theo của cùng workflow mà vẫn cam kết tổng latency 1.800 ms.

### 12.1. Chặng nào kích hoạt trước?

Khi cùng lúc đặt DNS timeout, connect timeout và deadline tổng, **đồng hồ nào hết trước trong pha có liên quan có thể quyết định lỗi quan sát được**. Một overall deadline có thể hủy operation đang chờ TLS trước khi handshake timeout riêng hết. Không viết logic đoán nguyên nhân chỉ từ số giây; kết hợp exception và stage telemetry.

### 12.2. Phân bổ theo percentile và SLO

Đừng chọn bốn timeout chỉ bằng cách chia đều tổng SLA cho bốn. Nếu 99% request reuse connection, connect/TLS latency ít xuất hiện ở đường bình thường nhưng rất quan trọng khi cold start. Hãy đo p50/p95/p99 **riêng cho cold connections và reused connections**, xét proxy/gateway timeout, rồi chọn ngưỡng không gây false timeout quá nhiều mà vẫn bảo vệ hệ thống.

## 13. Apache HttpClient 5 Classic: cấu hình pool, TCP và TLS riêng

Apache HttpClient 5 Classic cung cấp những vùng cấu hình khá rõ:

- `RequestConfig.connectionRequestTimeout`: thời gian đợi **lease connection từ pool**.
- `ConnectionConfig.connectTimeout`: thời gian cho **TCP connect** của connection mới.
- `TlsConfig.handshakeTimeout`: thời gian cho **TLS handshake** khi connection manager/transport hỗ trợ.
- `ConnectionConfig.socketTimeout` và `RequestConfig.responseTimeout`: chính sách chờ I/O/response, **không đồng nhất** với ba giới hạn trên.

Ví dụ Apache HttpClient 5.2+ (Classic):

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.config.TlsConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionPolicy = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(10))
        .build();

TlsConfig tlsPolicy = TlsConfig.custom()
        .setHandshakeTimeout(Timeout.ofSeconds(3))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionPolicy)
                .setDefaultTlsConfig(tlsPolicy)
                .build();

RequestConfig requestPolicy = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(4))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestPolicy)
        .build();
```

**Đừng hiểu đoạn trên là “có bốn timeout độc lập thì call luôn tối đa 10 giây”.** DNS có đặc điểm riêng, redirect có thể tạo nhiều request/route attempt, body có thể stream lâu, và một operation-level retry có thể tạo nhiều lời gọi Apache mới.

### 13.1. Giải thích từng giá trị

| Giá trị | Khi nào quan trọng? | Không giải quyết được |
| --- | --- | --- |
| `maxConnPerRoute(20)` | Tối đa số connection quản lý theo route | Rate limit/QPS của upstream |
| `connectionRequestTimeout(1s)` | Pool đã dùng hết connection, request phải đợi | DNS hoặc TCP connect bị treo |
| `connectTimeout(2s)` | Connection mới chưa bắt tay TCP xong | TLS server không gửi handshake messages |
| `handshakeTimeout(3s)` | TCP đã mở, TLS handshake không xong | Certificate không hợp lệ do trust policy |
| `responseTimeout(4s)` | Đang đợi response theo Classic request policy | Deadline toàn bộ workflow |
| `timeToLive(5m)` | Xác định tuổi connection phù hợp reuse | Giới hạn thời gian mỗi request |
| `validateAfterInactivity(10s)` | Giảm rủi ro reuse connection idle đã chết | Health check định kỳ tuyệt đối |

### 13.2. DNS ở Apache 5 Classic

Apache HttpClient Classic có thể dùng một resolver hoặc cách lookup tùy implementation/connection manager. **Không có lý do để coi `ConnectionConfig.connectTimeout` là hard deadline cho mọi DNS lookup**. Nếu cần DNS timeout chặt, phải hiểu resolver thực tế có thể bị chặn ở đâu và cân nhắc resolver có timeout/deadline được kiểm soát hoặc kiểm tra toàn operation.

Một resolver trả nhiều địa chỉ có thể dẫn tới nhiều TCP connect attempts. Cần xác minh thuật toán thử địa chỉ ở chính version của Apache 5; không giả định có một timer chung cho tất cả IP và proxy route.

### 13.3. TLS config là phần của manager/strategy thực tế

`setDefaultTlsConfig` áp dụng trong cấu hình manager phù hợp với phiên bản hỗ trợ. Nếu dự án sử dụng một TLS socket strategy/connection manager tùy biến hoặc stack Async khác, nơi đặt handshake timeout có thể thay đổi.

Không tự lắp đặt một trust manager chấp nhận mọi chứng chỉ để bài test TLS handshake “chạy được”. Handshake timeout **và xác minh TLS** là hai chính sách riêng biệt.

## 14. Đọc response và trả connection trong Apache Classic

Giữ một `CloseableHttpResponse` mở mà không tiêu thụ body là cách dễ làm cạn pool. Ví dụ dùng response handler để quản lý lifecycle:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpGet request = new HttpGet(
        "https://inventory.example.com/v1/stocks/SKU-42");

String body = apacheClient.execute(request, response -> {
    int status = response.getCode();
    if (status != 200) {
        throw new IOException(
                "Inventory API trả HTTP " + status);
    }
    HttpEntity entity = response.getEntity();
    return entity == null
            ? ""
            : EntityUtils.toString(
                    entity, StandardCharsets.UTF_8);
});
```

**Mã là ví dụ:** `apacheClient` được tạo trước ở mục 13; hostname `example.com` không phải upstream thật. `EntityUtils.toString(...)` đọc entity vào memory và phù hợp chỉ với body nhỏ đã giới hạn bằng contract/transport. Với file hoặc body lớn, dùng streaming/size limit và lifecycle rõ ràng.

Nếu Apache manager thường xuyên có `pending > 0`, kiểm tra:

- Response/body có được đóng trên mọi nhánh HTTP 2xx/4xx/5xx?
- Có request nào tải stream quá lâu hoặc consumer chậm?
- `maxConnPerRoute` và `maxConnTotal` có phù hợp concurrency, quota server?
- Có retry nội bộ làm số attempt cao hơn số logical request?
- Có một số route “nóng” chiếm hết giới hạn tổng pool?

Với Apache `PoolingHttpClientConnectionManager`, các thống kê `getTotalStats()` có thể cho thấy leased, available, pending và max. **Một snapshot không đủ để kết luận leak**; phải đo theo thời gian và kiểm tra khi các request đã thực sự hoàn tất.

## 15. Spring RestClient: timeout nằm ở request factory/transport

Spring `RestClient` là facade đồng bộ. Nó **không tự tạo một DNS timeout, pool acquire timeout hay TLS handshake timeout chung cho mọi HTTP engine**. Ý nghĩa từng timeout phụ thuộc `ClientHttpRequestFactory`.

Với Apache HttpClient 5 đã được cấu hình:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();

String body = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

Các thông số `ConnectionConfig`, `TlsConfig`, `RequestConfig` và connection manager của Apache **vẫn có hiệu lực vì RestClient thực sự sử dụng Apache factory đó**.

Ngược lại, nếu client dùng `JdkClientHttpRequestFactory` hoặc `SimpleClientHttpRequestFactory`, chỉnh Apache manager không có tác dụng. Trước khi điều chỉnh timeout, xác nhận **request factory nào thực sự được gắn vào RestClient**.

**Vòng đời:** `apacheClient`, connection manager và các tài nguyên nền nên được tạo dùng lại và đóng khi ứng dụng shutdown, **không tạo/đóng client trong mỗi phương thức nghiệp vụ**.

## 16. JDK HttpClient: connect timeout và request timeout không giống các knob của Apache

`java.net.http.HttpClient` có `connectTimeout(...)` và mỗi `HttpRequest` có `timeout(...)`. Tuy nhiên, JDK HttpClient **không cung cấp cùng bộ API cấu hình pool acquire và TLS handshake timeout độc lập** như các thành phần Apache/Netty được minh họa.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String body = response.body();
```

**Phân biệt:**

- `HttpClient.Builder.connectTimeout` liên quan thời gian thiết lập kết nối mới; một connection tái sử dụng có thể không đi qua giai đoạn TCP connect.
- `HttpRequest.Builder.timeout` là giới hạn cấp **request/response** rộng hơn connect timeout theo API JDK, **không đồng nghĩa với một TLS handshake timeout độc lập** hay hạn mức workflow gồm nhiều request.
- Khi body handler trả **stream mở** như `BodyHandlers.ofInputStream()`, quá trình tiêu thụ stream sau đó cần được quản lý lifecycle/deadline riêng; không lấy thời điểm `send()` trả về làm bằng chứng mọi byte đã đọc xong.
- Các chi tiết DNS, pool/reuse và timeout liên quan TLS phải kiểm tra theo JDK version/implementation; không giả định có setter để đặt trực tiếp `pendingAcquireTimeout` hay `handshakeTimeout` tương tự Netty.

Nếu `HttpClient.send(...)` ném `HttpConnectTimeoutException`, đó là chỉ dấu connect không hoàn tất trong giới hạn. Một `HttpTimeoutException` khác có thể liên quan timeout request rộng hơn, còn `SSLHandshakeException` có thể do trust/hostname/protocol, **không phải mọi trường hợp đều timeout**.

### 16.1. Đừng dùng future timeout làm bằng chứng đã hủy HTTP I/O

Với API bất đồng bộ:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> bounded =
        pending.orTimeout(5, java.util.concurrent.TimeUnit.SECONDS);
```

`orTimeout` đưa future vào trạng thái lỗi khi hết thời gian; **nó không được xem như một cam kết chung rằng TCP/DNS/TLS operation nền đã dừng và server đã ngừng xử lý**. Dùng timeout gốc của HTTP client, cancellation được API hỗ trợ, và kiểm tra resource cleanup trên phiên bản JDK đang chạy.

Đặc biệt, đừng dùng `get(5, SECONDS)` hay `orTimeout(...)` làm **cơ chế duy nhất** để quản lý socket; đó trước hết là cách giới hạn thời gian chờ kết quả ở tầng asynchronous computation.

## 17. Reactor Netty/WebClient: ví dụ cấu hình đầy đủ bốn pha

Với Spring `WebClient` dùng **Reactor Netty**, có thể cấu hình rõ các giới hạn DNS resolver, chờ pool, TCP connect và TLS handshake ở transport:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.Http11SslContextSpec;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory-http")
        .maxConnections(32)
        .pendingAcquireMaxCount(64)
        .pendingAcquireTimeout(Duration.ofMillis(800))
        .build();

HttpClient nettyClient = HttpClient.create(provider)
        .resolver(resolver -> resolver
                .queryTimeout(Duration.ofSeconds(1)))
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_500)
        .secure(ssl -> ssl
                .sslContext(Http11SslContextSpec.forClient())
                .handshakeTimeout(Duration.ofSeconds(3)))
        .responseTimeout(Duration.ofSeconds(4));

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
```

Đây là một ví dụ **Reactor Netty HTTP/1.1 HTTPS** với API của những bản hiện đại; cách tạo TLS context và resolver có thể thay đổi theo phiên bản. `Http11SslContextSpec.forClient()` sử dụng cấu hình client TLS nền phù hợp; khi hệ thống cần CA riêng hoặc mTLS, cung cấp trust/key material được quản lý, **không bỏ xác thực chứng chỉ**.

### 17.1. Vai trò chính xác của các setter

| Cấu hình | Phạm vi | Ghi nhớ |
| --- | --- | --- |
| `maxConnections(32)` | Giới hạn pool | Không phải QPS |
| `pendingAcquireMaxCount(64)` | Số pending acquisitions tối đa theo pool policy | Vượt capacity queue có thể thất bại nhanh |
| `pendingAcquireTimeout(800ms)` | Chờ connection slot/lease | Không phải TCP connect |
| `resolver.queryTimeout(1s)` | DNS query qua configured resolver | Có thể không là deadline toàn bộ chuỗi resolver/address attempts |
| `CONNECT_TIMEOUT_MILLIS=1500` | TCP socket connect | Không phải TLS negotiation |
| `handshakeTimeout(3s)` | TLS handshake khi cần | Không sửa lỗi trust/certificate |
| `responseTimeout(4s)` | Response/network-read phase theo Reactor Netty | Không phải deadline tổng của service workflow |

**Quan trọng:** `pendingAcquireTimeout` chỉ có ý nghĩa khi có pool acquisition thực sự bị chờ. Một client không tạo connection mới vì đã reuse connection có thể không cần DNS/connect/TLS. Nếu pool queue đã đầy, lỗi có thể xảy ra **ngay** thay vì đợi hết 800 ms.

### 17.2. Đừng suy luận mọi timeout đều chạy cùng lúc

Các timer trên được cấu hình ở các thành phần khác nhau và có thể không cùng bắt đầu khi gọi `webClient.get()`. Với WebClient publisher thông thường, request mạng bắt đầu khi có **subscription**. DNS, connect và TLS chỉ xuất hiện nếu transport cần tạo connection mới.

## 18. Sử dụng WebClient và áp dụng deadline ở pipeline

Tạo publisher:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public record Stock(String sku, int available) {}

Mono<Stock> response = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofSeconds(6));
```

`timeout(Duration)` trong Reactor áp giới hạn thời gian ở **pipeline reactive** theo ngữ nghĩa operator, không thay thế cấu hình DNS/pool/TCP/TLS của connector. Với `Mono<Stock>`, nó hữu ích để không đợi một kết quả quá lâu; khi timeout, subscription có thể bị hủy và transport được yêu cầu dừng công việc. **Không đảm bảo server chưa xử lý side effect**.

Nếu một workflow thực hiện **nhiều HTTP call** qua `flatMap`, `concatMap` hoặc retry operator, đặt timeout riêng cho từng `Mono` không tự giới hạn **tổng thời gian workflow**. Hãy dùng một deadline tổng ở tầng gọi thích hợp và chỉ truyền thời gian còn lại cho các attempt mới.

### 18.1. Flux streaming có semantics timeout khác

Với `Flux<T>`, `timeout(Duration)` thường giám sát khoảng thời gian không có tín hiệu giữa các lần phát, **không phải giới hạn tuyệt đối toàn bộ một stream nhỏ giọt vẫn phát dữ liệu**. Một SSE stream phát heartbeat đều đặn có thể kéo dài hàng giờ nếu được thiết kế như vậy. Muốn hủy theo một tổng deadline, cần chính sách/nguồn cancel riêng, không chỉ read timeout.

### 18.2. Không dùng block trên WebFlux event loop

`WebClient` là client reactive. `.block()` trong controller/service chạy trên Reactor event loop có thể gây blocking, nghẽn tài nguyên hoặc lỗi runtime. Với kiến trúc reactive, giữ `Mono/Flux` xuyên pipeline; nếu ứng dụng vốn đồng bộ, chọn API đồng bộ phù hợp hoặc tổ chức ranh giới blocking một cách chủ đích.

## 19. DNS, pool, TCP, TLS khi dùng forward proxy

Đường đi HTTPS qua HTTP forward proxy có thể khác đường đi trực tiếp:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant P as Forward proxy
    participant S as HTTPS Origin
    Note over C: DNS cho proxy nếu cần
    C->>P: TCP connect tới proxy
    C->>P: CONNECT origin.example.com:443
    P->>S: DNS/TCP tới origin từ phía proxy
    P-->>C: HTTP 200 Connection Established
    C->>S: TLS ClientHello qua tunnel
    S-->>C: TLS handshake qua tunnel
    C->>S: HTTPS request qua TLS
```

Ở đây:

- **TCP connect timeout** của client có thể đo kết nối **tới proxy**, không phải trực tiếp origin.
- **DNS target hostname** có thể do proxy thực hiện, không hiển thị như DNS query của client.
- Giai đoạn **HTTP CONNECT** là tạo tunnel, có thể chịu timeout khác tùy transport.
- **TLS handshake** xảy ra qua tunnel; TCP tới proxy đã thành công không chứng minh TLS origin đã thành công.
- Một proxy kiểm tra TLS có thể chấm dứt TLS và mở TLS khác tới origin theo chính sách doanh nghiệp; lúc đó có nhiều trust boundary.

Không tự gộp mọi lỗi proxy `407 Proxy Authentication Required` hay `502/504` thành local connect/TLS timeout. Nếu proxy trả status HTTP, hãy ghi **status thật và hop phát sinh**.

## 20. Gateway, service mesh và TLS nhiều chặng

Trong hạ tầng microservices, request có thể qua:

```text
Ứng dụng / HTTP client
   -> sidecar / outbound proxy
   -> API gateway / load balancer
   -> inbound proxy / service mesh
   -> ứng dụng upstream
```

Mỗi hop có thể có DNS, pool, TCP, TLS/mTLS, retry và timeout riêng. Ví dụ:

- Client TCP connect tới local sidecar rất nhanh, nhưng sidecar **đang chờ pool connection tới origin**.
- Gateway có upstream timeout 2 giây, client response timeout 5 giây → client nhận `HTTP 504` sau 2 giây.
- Mesh TLS handshake tới backend chậm, còn ứng dụng Java không tạo TLS tới backend trực tiếp → TLS timeout nằm **trong mesh log**, không nằm ở Java TLS timer.
- Sidecar và client cùng retry → số attempt tới backend lớn hơn số logical call.

**Chỉ số timeout của một hop không giải thích toàn bộ hành trình**. Cần trace giữa các tầng và correlation ID, kèm quan sát riêng từ proxy/gateway/mesh để biết request đang chờ ở đâu.

## 21. HTTP/2: một kết nối, nhiều stream

Ở HTTP/1.1, một connection thường phục vụ các request theo một chính sách tuần tự hoặc reuse; ở HTTP/2, một TCP/TLS connection có thể multiplex **nhiều stream cùng lúc**.

Điều này khiến:

- Số **HTTP request** không bằng số **TCP connect** hay số **TLS handshake**.
- Pool acquire có thể liên quan **giới hạn stream/connection** thay vì đơn giản “một connection cho một request”.
- Flow-control stall hoặc giới hạn concurrent streams có thể tạo độ trễ khác với chờ cấp socket.
- Một TLS handshake timeout chỉ tác động khi **cần connection TLS mới**, không phải mọi HTTP/2 stream.

Khi đọc metric pool hoặc tạo bài test acquisition, phải biết transport đang dùng HTTP/1.1 hay HTTP/2. Không lấy mô hình “20 connection = tối đa 20 request đồng thời” làm một chân lý chung cho mọi protocol.

## 22. Cancellation: dừng client không có nghĩa server rollback

Timeout dẫn tới một kết thúc ở phía client, nhưng **không thể tự chứng minh server chưa xử lý request**. Điều này đặc biệt nghiêm trọng với `POST /payments` hoặc `POST /reservations`.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Payment API
    C->>S: POST /v1/payments (idempotency key)
    S->>S: Đã commit giao dịch
    Note over C,S: Mất response trên đường về
    C--xS: Client timeout / cancel
    Note over C: Không biết giao dịch đã commit hay chưa
```

Các giai đoạn cancel có rủi ro khác nhau:

| Thời điểm cancel | Điều có thể suy ra | Điều không thể suy ra |
| --- | --- | --- |
| Đang chờ DNS/pool | Có thể chưa gửi request tới origin | Không bảo đảm có một timeout đủ mạnh chấm dứt blocking resolver ngay |
| Trong TCP connect | Chưa nhận HTTP response | Không có kết quả nghiệp vụ, nhưng cần kiểm tra proxy/attempt khác |
| Trong TLS handshake | Chưa hoàn tất HTTPS application exchange trên connection đó | Không có nghĩa một attempt khác chưa thực hiện trước đó |
| Đang upload request body | Có thể đã gửi một phần hoặc toàn bộ body | Không biết chắc server đã commit hay chưa |
| Sau khi gửi request, chờ response | Server có thể đã xử lý | Không được retry POST tùy tiện |
| Đọc response body | Có thể đã nhận `200` headers nhưng body chưa hoàn tất | Không được coi kết quả đã parse/commit đầy đủ |

**Hủy một future không phải phép transaction rollback.** Với thao tác ghi, dùng idempotency key nếu upstream hỗ trợ, lưu operation ID và API tra cứu/đối soát cho những trường hợp kết quả chưa rõ. Retry cần deadline tổng, giới hạn attempt và tính an toàn của method/contract.

## 23. Chẩn đoán từ lỗi: exception không phải lúc nào cũng đủ

Những nhóm lỗi sau thường dễ bị gom chung dưới nhãn “timeout”:

| Tín hiệu | Chặng có thể liên quan | Cách xác minh bổ sung |
| --- | --- | --- |
| Unknown host / name resolution error | DNS, resolver hoặc service discovery | DNS event, cache, hostname, resolver thực tế |
| Pool acquisition timed out | Pool acquire/queue | Pending/leased/available/max, protocol, response lifecycle |
| Connect timeout | TCP connect | IP/port đã chọn, connect attempt, proxy và network route |
| Connection refused | TCP connect thất bại nhanh | Port không có listener, RST, listener health |
| TLS handshake timed out | TLS negotiation sau TCP | TCP connect đã thành công chưa, ClientHello/ServerHello, handshake duration |
| `SSLHandshakeException` / certificate path failure | TLS trust/hostname/protocol, không nhất thiết timeout | Certificate chain, hostname, mTLS, CA policy |
| Read/response timeout | Đợi headers hoặc dữ liệu body | Server processing time, proxy timeout, byte events |
| HTTP `504 Gateway Timeout` | Gateway đã trả HTTP response | Status/headers từ gateway, tracing upstream |
| HTTP `503 Service Unavailable` | Server/gateway không khả dụng | Status/error body, `Retry-After`, backend metrics |
| Request deadline exceeded | Tổng operation hết ngân sách | Thời điểm bắt đầu, số attempt, mỗi phase đã tiêu thụ bao lâu |

**Quy tắc phân loại:** có HTTP response hợp lệ với status thực thì ghi HTTP status; nếu chưa có response, ghi loại lỗi transport/timeout tương ứng. **Không tự tạo status `500`/`504`** cho một lỗi DNS, TCP hoặc TLS chỉ vì bên ngoài muốn một mã lỗi.

### 23.1. Một lỗi có thể được bọc nhiều lớp

Spring `RestClient`, `WebClient`, Apache HttpClient và JDK HttpClient có thể bọc exception gốc qua nhiều tầng. Chỉ dùng `cause.getClass().getSimpleName()` ở tầng ngoài có thể thấy `ResourceAccessException` hay `WebClientRequestException` thay vì nguyên nhân bên trong.

Ứng dụng nên có **error classifier** theo cấu hình transport, dùng kết hợp **cause chain, giai đoạn đã được ghi trong telemetry, HTTP response đã nhận, deadline state và retry context**. Không phụ thuộc vào chuỗi message `"timed out"` vì nó có thể thay đổi theo JDK, thư viện và ngôn ngữ.

### 23.2. Không phát hiện phase chỉ bằng elapsed time

Một lời gọi thất bại sau đúng 1.000 ms có thể là:

- Pool acquire timeout 1.000 ms;
- DNS query timeout 1.000 ms;
- Connect timeout 1.000 ms;
- TLS handshake timeout 1.000 ms;
- Overall deadline 1.000 ms.

Nếu không có event xác định request đang ở phase nào, **thời gian tương đương không xác định được nguyên nhân**. Vì vậy metric và tracing per-stage có giá trị hơn một field `elapsedMs` duy nhất.

## 24. Quan sát từng giai đoạn: metric, trace và structured log

Hệ thống đáng tin nên theo dõi các thời điểm:

```text
operation.start
  route.selected
  pool.acquire.start
  pool.acquire.end / timeout
  dns.resolve.start
  dns.resolve.end / failure
  tcp.connect.start
  tcp.connect.end / timeout
  tls.handshake.start
  tls.handshake.end / failure
  request.headers.sent
  response.headers.received
  response.body.complete / error
  operation.end
```

Các event này **không xuất hiện ở mọi request**: khi dùng connection reuse, DNS/TCP/TLS có thể không lặp lại; khi pool từ chối acquisition, event DNS/TCP có thể không xuất hiện. Một số implementation phát event ở thứ tự khác; hãy dùng instrument cụ thể của stack thực tế.

| Metric | Công dụng |
| --- | --- |
| `http.client.operation.duration` | Tổng elapsed của logical operation theo policy |
| `http.client.pool.acquire.duration` | Thời gian đợi pool; nhận diện bottleneck local |
| `http.client.pool.pending` | Hàng đợi chờ connection theo route/client |
| `http.client.dns.duration` | Latency resolution, phân biệt cache hit/miss khi đo được |
| `http.client.tcp.connect.duration` | Latency TCP connect mới |
| `http.client.tls.handshake.duration` | Latency TLS handshake mới |
| `http.client.connection.reused` | Hiểu vì sao nhiều request không có DNS/TCP/TLS |
| `http.client.response.duration` | Thời gian chờ HTTP response, phân biệt với body download |
| `http.client.timeout.phase` | Tổng số timeout theo pha có thể xác định |
| `http.client.retry.attempts` | Phát hiện retry nhiều tầng |

**Tên metric chỉ là đề xuất thiết kế**, không phải khẳng định Spring, Netty hay Apache tự xuất các tên này. Mỗi library có instrumentation và convention khác nhau; khi dùng Micrometer/Observation/OpenTelemetry, nên ưu tiên tên chuẩn trong stack trước khi tạo metric trùng lặp.

### 24.1. Logging an toàn

Một structured log khi timeout có thể gồm:

```json
{
  "upstream": "inventory",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "phase": "POOL_ACQUIRE",
  "elapsedMs": 803,
  "attempt": 1,
  "connectionReused": false,
  "httpStatus": null,
  "result": "TIMEOUT"
}
```

**Đừng log** `Authorization`, `Cookie`, token trong URI, body nhạy cảm hay toàn bộ user ID. Không dùng `sku`, request ID hoặc hostname do người dùng cung cấp làm metric label cardinality cao. Trường `phase` ở đây chỉ đáng tin nếu ứng dụng thực sự có bằng chứng từ instrumentation, không phải tự suy diễn.

### 24.2. Theo dõi cả cold path và warm path

**Warm connection:** có thể đi thẳng từ pool tới gửi request. **Cold connection:** cần DNS, TCP và TLS. Nếu chỉ đo trung bình toàn bộ request, latency cao ở cold start có thể bị che bởi tỷ lệ reuse lớn.

Nên có phân tách metric về **new connection vs reused**, protocol, route/proxy và lỗi từng chặng. Không buộc instrument gây log quá mức khi cao điểm hoặc làm lộ địa chỉ nội bộ nhạy cảm.

## 25. Kiểm thử DNS timeout xác định được nguyên nhân

Một bài test đúng về DNS cần kiểm soát **resolver**, không chỉ gọi tên miền Internet không tồn tại:

1. Tạo resolver giả hoặc DNS test server có thể giữ A/AAAA query.
2. Đảm bảo request **không reuse connection từ trước**.
3. Cho resolver chờ lâu hơn query timeout đã cấu hình.
4. Bắt đầu một HTTP operation với overall deadline hữu hạn.
5. Xác minh lỗi thuộc giai đoạn resolve, **không có TCP connect attempt mới** khi chưa có IP.
6. Kiểm tra operation không bị giữ vô hạn sau cancellation.

Khi đo, cần phân biệt **NXDOMAIN trả nhanh**, DNS server không phản hồi, DNS lookup dùng cache âm và resolver đang thử nhiều nameserver. Một test `unknown.invalid` có thể trả NXDOMAIN nhanh, **không chứng minh DNS timeout**.

### 25.1. DNS timeout khác negative lookup

- **NXDOMAIN:** DNS đã phản hồi rằng tên không tồn tại. Đây là **kết quả lỗi có phản hồi**, không phải timeout.
- **SERVFAIL:** DNS có phản hồi lỗi từ server; vẫn không phải timeout theo nghĩa “không có đáp ứng”.
- **Không nhận phản hồi:** resolver có thể chờ đến hạn, thử lại, đổi nameserver hoặc thất bại theo deadline.
- **Cache negative:** một lần lookup sau có thể thất bại rất nhanh mà không gửi DNS query mới.

Test phải thu thập **số DNS query thực sự phát sinh**, không chỉ so elapsed. Với proxy, nhớ xác định client có thật sự resolve hostname target hay chỉ resolve tên proxy.

## 26. Kiểm thử pool acquire timeout với HTTP/1.1

Để chắc chắn request đang đợi **connection lease**, tạo tình huống pool bận:

```text
Thiết lập test:
  HTTP protocol:        HTTP/1.1
  Pool max connections: 1 (cho route thử nghiệm)
  Pending acquire:      200 ms
  Server A:             trả response body rất chậm/chưa hoàn tất

Thực thi:
  Request A -> chiếm connection duy nhất, chưa đọc/đóng hết body
  Request B -> vào cùng route, chờ pool

Kỳ vọng:
  B báo pool-acquire timeout (hoặc từ chối do queue policy)
  Test server chưa nhận request B
  Không có DNS/TCP/TLS attempt mới cho B khi pool không cấp slot
  Sau khi A được hủy/đóng đúng cách, pool có thể phục vụ request mới
```

**Lưu ý:** cách server giữ connection phụ thuộc transport; một HTTP/2 stream không tương đương một exclusive connection như HTTP/1.1. Vì vậy test cố ý chỉ định HTTP/1.1 và cần đồng bộ bằng latch/barrier để biết request A **đang giữ** tài nguyên trước khi cho B bắt đầu.

### 26.1. Phân biệt acquire timeout và pool capacity reject

Trong một số pool, khi hàng đợi pending đạt giới hạn, request có thể bị **từ chối ngay** thay vì đợi hết `pendingAcquireTimeout`. Đây là hành vi admission control, không phải DNS hay connect timeout. Metric cần phân biệt **pending wait timeout** với **pending queue full** nếu implementation cung cấp.

### 26.2. Test leak response body

Lặp lại request trên các nhánh:

- HTTP `200` với JSON đúng;
- HTTP `404/503` với error body;
- Parse JSON ném lỗi;
- Body bị cắt;
- Caller cancel khi đang đọc stream.

Sau khi các task hoàn tất, số connection đang **leased** phải giảm phù hợp; nếu pending liên tục tăng, điều tra response lifecycle trước khi tăng pool size.

## 27. Kiểm thử TCP connect timeout

Một test connect đúng phải tạo điều kiện **TCP SYN không nhận phản hồi hoàn chỉnh trong giới hạn**, không chỉ gọi cổng không có server.

| Test | Kết quả có thể thấy | Giải thích |
| --- | --- | --- |
| Cổng localhost không có listener | `Connection refused` rất nhanh | Thất bại kết nối, **chưa chứng minh timer connect** |
| Test network cố ý drop SYN | Connect timeout sau ngưỡng phù hợp | Kiểm tra TCP connect timer |
| DNS server không trả lời | DNS timeout | Chưa tới TCP connect |
| Proxy trả HTTP `502` | HTTP error response | TCP tới proxy có thể đã thành công |
| TCP established, TLS server im lặng | TLS handshake timeout | TCP connect đã hoàn tất |
| Connection reuse từ pool | Không có connect attempt mới | Connect timeout không được kích hoạt |

**Không sử dụng IP công cộng hoặc mạng sản xuất làm blackhole theo kiểu thử may rủi.** Dùng namespace/test proxy/firewall rule trong môi trường kiểm thử do nhóm kiểm soát và có bước dọn dẹp cấu hình mạng.

Đo tối thiểu: DNS success timestamp, TCP connect start, TCP connect end/error, elapsed và **số HTTP request server nhận**. Tránh yêu cầu timeout đúng từng milli giây vì kernel TCP retransmission, scheduler, virtualization và timer granularity có thể tạo độ lệch.

## 28. Kiểm thử TLS handshake timeout và lỗi chứng chỉ

Để tạo **TLS handshake stall** mà không lẫn TCP connect:

1. Mở một test TCP server trên loopback để **accept connection**.
2. Sau khi accept, server **không gửi TLS ServerHello** hoặc tạm dừng trước khi hoàn tất handshake.
3. Client cấu hình HTTPS và **TLS handshake timeout nhỏ, hữu hạn**.
4. Xác minh **TCP connect thành công** trước khi lỗi handshake.
5. Kiểm tra client không gửi HTTP application request hợp lệ qua TLS chưa thiết lập.
6. Đóng socket/test server và kiểm tra connection manager không leak tài nguyên.

Một test khác dành cho **TLS security failure**:

- Server dùng certificate hết hạn, không tin cậy hoặc sai hostname;
- Client vẫn bật validation bình thường;
- Kỳ vọng TLS handshake/validation **thất bại**, nhưng không khẳng định đó là timeout;
- Không thay `TrustManager` thành “trust all” để khiến test pass.

### 28.1. Vì sao TLS handshake timeout test hay bị sai?

| Sai sót | Hệ quả |
| --- | --- |
| Client dùng lại HTTPS connection | Không có handshake mới, test không kích hoạt |
| Server không accept TCP | Test bị connect timeout/refused trước TLS |
| Test dùng HTTP thay HTTPS | Không có TLS negotiation |
| Certificate invalid và server vẫn phản hồi nhanh | Thấy validation failure, không phải handshake stall |
| Proxy terminate TLS | Handshake diễn ra với proxy, không phải origin |
| Test chỉ kiểm tổng elapsed | Không chứng minh TCP success trước TLS failure |

Khi muốn test TLS timeout, **phải chứng minh giai đoạn TCP đã hoàn tất và TLS chưa hoàn tất**. Dùng event/trace, server acceptance logs và kiểm soát connection reuse.

## 29. Ma trận kiểm thử end-to-end

| Tình huống | Cách tạo | Phân loại kỳ vọng |
| --- | --- | --- |
| DNS cache hit | Resolve tên đã cache | Có thể không gửi DNS query mới |
| DNS trả NXDOMAIN | DNS test service trả NXDOMAIN | Name resolution error, không phải timeout |
| DNS bị treo | Resolver/test DNS giữ query | DNS timeout hoặc operation deadline, không có TCP connect |
| DNS nhiều địa chỉ | A/AAAA gồm IP lỗi và IP tốt | Quan sát nhiều connect attempts và tổng deadline |
| Pool có available connection | Gọi tuần tự, body đóng đúng | Reuse phù hợp, có thể không DNS/TCP/TLS mới |
| Pool exhausted | HTTP/1.1 pool size 1, A giữ body | B pending và acquire timeout |
| Pending queue đầy | Nhiều B/C tranh pool | Reject nhanh theo pool policy, không coi là connect timeout |
| TCP refused | Cổng không có listener | Connection refused, không cần đợi timer |
| TCP SYN dropped | Network harness drop SYN | Connect timeout |
| TLS server im lặng | Accept TCP, không gửi handshake | TLS handshake timeout, TCP đã success |
| Chứng chỉ sai hostname | HTTPS test server sai cert | TLS validation failure, không bỏ bảo mật |
| mTLS thiếu client cert | Server yêu cầu mTLS | Handshake/auth failure theo cấu hình |
| Server im lặng sau HTTPS | TLS hoàn tất rồi chưa gửi response | Response/read timeout, không phải handshake timeout |
| Body nhỏ giọt | Mỗi read nhận byte trước hạn | Read timeout có thể không xảy ra; overall deadline cần bảo vệ |
| Gateway trả `504` | Proxy trả HTTP response | Có HTTP status 504, khác local timeout |
| Proxy chậm resolve origin | Client kết nối proxy thành công | Vấn đề DNS/connect ở proxy, cần proxy logs |
| HTTP/2 multiplex | Nhiều request cùng connection | Không giả 1 request = 1 connect/handshake |
| Operation có retry | Thử nhiều IP/attempt hoặc retry policy | Tổng deadline, attempt count và idempotency |
| Caller cancel đang chờ pool | Hủy pending operation | Pending giảm, không gửi request mới nếu chưa acquire |
| POST commit rồi response mất | Server ghi rồi reset | Không retry mù, trạng thái cần đối soát |
| Leak body | Không close một nhánh lỗi | Pool leased/pending tăng, phải sửa resource lifecycle |
| Connection idle bị LB đóng | Test proxy đóng socket khi idle | Reconnect/retry an toàn, kiểm tra stale reuse |

**Đo số request thực nhận**, số DNS query, số TCP connect, số TLS handshake, pool pending và thời gian mỗi stage. Test không đạt chỉ vì “đã có exception”; nó phải chứng minh exception phát sinh từ **giai đoạn được định kiểm tra**.

## 30. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “DNS timeout và connect timeout là một.” | DNS lấy địa chỉ, TCP connect tạo kết nối tới IP:port. |
| “Pool acquire timeout là server connect timeout.” | Acquire chờ tài nguyên phía client, có thể chưa gửi packet nào tới upstream. |
| “TCP kết nối xong nghĩa HTTPS sẵn sàng.” | Còn TLS handshake và xác minh chứng chỉ. |
| “TLS handshake timeout sửa được chứng chỉ sai.” | Certificate/trust/hostname failure là lỗi bảo mật, không phải chỉ thời gian chờ. |
| “`connectTimeout=2s` nghĩa toàn HTTP request tối đa 2s.” | Connect chỉ một giai đoạn; cần response timeout và overall deadline. |
| “`responseTimeout` tự bao gồm DNS và pool wait.” | Phạm vi tùy stack; không được mặc định là toàn operation. |
| “Bốn timeout cộng lại thành deadline tổng.” | Các giai đoạn có thể bị bỏ qua, lặp lại hoặc khác thứ tự; deadline phải quản lý riêng. |
| “Request nào cũng resolve DNS và TLS handshake.” | Connection reuse có thể bỏ qua các bước đó. |
| “DNS TTL hết thì mọi TCP connection cũ bị đóng.” | DNS cache và connection pool có lifecycle riêng. |
| “Tăng pool luôn giảm latency.” | Leak hoặc upstream quá tải sẽ tệ hơn nếu chỉ tăng connection. |
| “Cổng localhost đóng là test connect timeout.” | Thường nhận connection refused rất nhanh. |
| “Server accept TCP rồi im lặng là connect timeout.” | Nếu client dùng HTTPS, đây có thể là TLS handshake timeout. |
| “HTTP 504 là exception connect timeout của Java.” | 504 là HTTP response do gateway/upstream trả. |
| “JDK HttpClient có cùng pool acquire và handshake knobs như Netty.” | API JDK khác; không giả có setter tương đương. |
| “Reactor Netty queryTimeout bảo đảm mọi DNS resolution đều xong trong một giá trị.” | Một query/chuỗi resolver có retry, cache và nhiều địa chỉ; kiểm tra implementation. |
| “Hủy call bảo đảm server chưa commit POST.” | Server có thể đã xử lý; cần idempotency và đối soát. |
| “Future `orTimeout` luôn đóng socket.” | Timeout future không tự cam kết mọi network operation đã dừng. |
| “Mọi timeout phải ghi metric HTTP 500.” | Trước khi nhận response, không có HTTP status thật. |
| “Có `200` headers là tải body hoàn tất.” | Body có thể bị cắt hoặc timeout sau đó. |
| “HTTP/2 một stream dùng một TCP connection.” | Nhiều stream có thể multiplex trên một TLS connection. |

## 31. Checklist cấu hình production

1. **SLA:** có deadline tổng cho một logical operation, bao gồm queue, DNS, TCP, TLS, response, body và retry chưa?
2. **Transport:** ứng dụng thực sự dùng Apache 5 Classic, JDK HttpClient hay Reactor Netty? Có chỉnh đúng cấu hình trên client đang dùng không?
3. **DNS:** resolver nào thực hiện lookup, có query timeout, cache TTL và failover phù hợp không?
4. **Pool acquire:** pool có giới hạn hợp lý, pending acquisition timeout, queue cap và metrics per route chưa?
5. **TCP connect:** timeout một attempt có phù hợp latency mạng, số IP được thử, proxy route và network policy chưa?
6. **TLS handshake:** HTTPS/mTLS có timeout handshake phù hợp, truststore/certificate/hostname validation đúng chưa?
7. **Connection reuse:** đã xác định khi nào DNS/connect/TLS không lặp lại; có stale validation/idle eviction khi stack cần chưa?
8. **Proxy/gateway/mesh:** mỗi hop có timeout/retry riêng không, lỗi 502/503/504 được phân loại từ đúng nguồn chưa?
9. **Response/read:** đã đặt thời gian chờ sau handshake và giới hạn size/stream body chưa?
10. **Cancellation:** khi deadline hết, subscriber/future/request có được cancel theo API thích hợp và tài nguyên được release chưa?
11. **Retry/idempotency:** có chặn POST retry tạo trùng, giữ operation key, backoff/jitter và số attempt tối đa?
12. **Resource:** trên mọi nhánh success/error/cancel, response body được đóng/tiêu thụ đúng để pool không cạn?
13. **Observability:** có DNS/pool/TCP/TLS stage timing, reused connection, transport exception và status thật không?
14. **Concurrency:** thread, pool, HTTP/2 stream, bulkhead và rate limit đã phù hợp peak load và quota server chưa?
15. **Bảo mật:** không tắt TLS validation để né lỗi; log không lộ token, cookie hay payload nhạy cảm?
16. **Kiểm thử:** có test riêng DNS NXDOMAIN/timeout, pending acquire, connect refused/timeout, TLS stall/cert fail và gateway 504?
17. **Thay đổi version:** đã kiểm tra semantics API timeout với dependency/JDK version cụ thể, không trộn HttpClient 4.x/5.x chưa?

## 32. Tổng kết

**DNS resolution**, **pool acquire**, **TCP connect** và **TLS handshake** là **bốn chặng khác nhau** của HTTP client:

- **DNS timeout:** giới hạn việc chờ **phân giải hostname**, tùy resolver và cơ chế cache.
- **Pool acquire timeout:** giới hạn việc **chờ connection/slot từ connection manager**, có thể kết thúc trước khi gửi packet nào.
- **Connect timeout:** giới hạn nỗ lực **thiết lập TCP connection** tới một endpoint hoặc proxy.
- **TLS handshake timeout:** giới hạn nỗ lực **thương lượng HTTPS/mTLS** sau khi có TCP connection, không thay thế việc xác minh chứng chỉ.

Với **Apache HttpClient 5 Classic**, pool lease, connect và TLS handshake có thể được cấu hình ở `RequestConfig`, `ConnectionConfig` và `TlsConfig` phù hợp. Với **Reactor Netty/WebClient**, tương ứng là `pendingAcquireTimeout`, DNS resolver `queryTimeout`, Netty `CONNECT_TIMEOUT_MILLIS` và TLS `handshakeTimeout`. **JDK HttpClient** có API và phạm vi timer khác, không nên giả định có đúng từng knob như hai stack trên.

Điểm quyết định đối với module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** là **từng timeout phải phục vụ một pha cụ thể**, còn **deadline tổng, retry, hủy, idempotency và giải phóng tài nguyên** phải được thiết kế cùng nhau. Khi quan sát được request đang chờ **DNS, pool, TCP hay TLS**, bạn mới có thể sửa đúng nguyên nhân thay vì tăng ngẫu nhiên mọi timeout và đẩy rủi ro sang hệ thống khác.
