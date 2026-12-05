# Tác động của DNS và TLS handshake đến thời gian và tài nguyên

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Một request mạng thường phải đi qua nhiều pha trước khi ứng dụng nhận được byte dữ liệu đầu tiên: phân giải tên miền, thiết lập TCP, thương lượng TLS rồi mới trao đổi giao thức ứng dụng.

DNS và TLS handshake đều có thể làm tăng latency, CPU, memory và số tài nguyên đang được giữ. DNS chậm làm thread chờ trước khi có địa chỉ để connect; TLS handshake cần round trip, xử lý mật mã và xác minh chứng thư; mỗi kết nối mới có thể tạo thêm socket, FD, ephemeral port, kernel buffer và TLS state. Nếu mở kết nối mới cho từng request, các chi phí này lặp lại liên tục. Connection pooling, DNS caching, session resumption, deadline và giới hạn concurrency giúp kiểm soát chi phí, nhưng phải được cấu hình theo semantics của client, resolver và JDK đang chạy.

## 1. Các pha trước khi nhận dữ liệu ứng dụng

Một request HTTPS mới thường có chuỗi pha như sau:

```text
Request
  |
  v
DNS resolution (hostname -> IP addresses)
  |
  v
TCP connect (SYN / SYN-ACK / ACK)
  |
  v
TLS handshake (ClientHello, certificate, key agreement, Finished)
  |
  v
Application protocol (ví dụ HTTP request/response)
```

Không phải request nào cũng phải thực hiện toàn bộ chuỗi. Nếu client tái sử dụng một kết nối đã mở, DNS/TCP/TLS có thể không chạy lại cho từng request. Nếu resolver có cache, DNS lookup có thể trả kết quả từ cache. Nếu TLS session được resume, handshake có thể ngắn hơn full handshake.

### Mô hình thời gian tổng

Một mô hình gần đúng cho kết nối mới:

\[
T_{first\ response} \approx T_{DNS} + T_{TCP} + T_{TLS} + T_{application}
\]

Nếu request phải chờ connection pool:

\[
T_{request} \approx T_{pool\ wait} + T_{new\ connection\ (if\ needed)} + T_{application}
\]

Đây là mô hình phân rã để chẩn đoán, không phải các khoảng luôn cộng tuyến tính. Một số client có thể thực hiện lookup/connect song song với các hoạt động khác; DNS cache có thể làm `T_DNS` rất nhỏ; proxy, service mesh và load balancer có thể thêm các pha riêng.

## 2. DNS làm gì?

DNS (Domain Name System) ánh xạ hostname thành thông tin địa chỉ và record liên quan. Với client TCP thông thường, ứng dụng cần địa chỉ IP để tạo kết nối tới endpoint.

Ví dụ:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

InetAddress[] addresses = InetAddress.getAllByName("api.example.com");
for (InetAddress address : addresses) {
    System.out.println(address.getHostAddress());
}
```

`getAllByName()` có thể trả nhiều địa chỉ IPv4/IPv6. Resolver có thể lấy dữ liệu từ cache JVM, hosts file, OS resolver, local caching resolver hoặc DNS server tùy môi trường. Một lần gọi API không đồng nghĩa chắc chắn có một gói DNS đi ra mạng.

### DNS không chỉ là một bước tra cứu đơn giản

Độ trễ có thể đến từ:

- Cache miss ở JVM hoặc OS.
- Resolver local chậm hoặc không phản hồi.
- DNS server upstream chậm, timeout hoặc retry.
- Nhiều record A/AAAA và chính sách chọn địa chỉ.
- Search domain, split-horizon DNS hoặc service discovery nội bộ.
- Mạng container/VPC hoặc policy chặn UDP/TCP 53.
- Negative lookup do hostname sai hoặc record chưa được publish.

Một DNS lookup chậm có thể chiếm worker thread trong thời gian chờ. Nếu nhiều request đồng thời cùng cần hostname chưa có cache, chúng có thể tạo lookup storm và làm cạn worker hoặc tăng latency dây chuyền.

## 3. Đo thời gian phân giải DNS trong Java

Có thể đo elapsed time quanh API resolution:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

long started = System.nanoTime();
try {
    InetAddress[] addresses = InetAddress.getAllByName("api.example.com");
    recordDnsLookup(System.nanoTime() - started, addresses.length, "success");
} catch (UnknownHostException error) {
    recordDnsLookup(System.nanoTime() - started, 0, "failure");
    throw error;
}
```

`System.nanoTime()` phù hợp đo thời gian trôi qua. Metric này đo thời gian API trả về, bao gồm ảnh hưởng cache và resolver; nó không tự phân biệt cache hit, OS cache hit hay truy vấn DNS thực sự. Muốn tách các pha sâu hơn, cần instrumentation của resolver, DNS client hoặc network telemetry.

### Tránh log mọi hostname không chọn lọc

Hostname có thể chứa tenant hoặc dữ liệu nội bộ. Metric nên dùng destination class/service name đã chuẩn hóa, không gắn label có cardinality vô hạn như hostname tùy ý từ request. Log lỗi cần đủ thông tin chẩn đoán nhưng không tiết lộ token, query parameter hoặc dữ liệu nhạy cảm.

## 4. DNS cache và TTL

DNS record có TTL ở resolver, nhưng JVM cũng có thể cache kết quả phân giải. Trong Java, `InetAddress` áp dụng cache dương và cache âm theo security properties:

- `networkaddress.cache.ttl`: thời gian cache kết quả phân giải thành công.
- `networkaddress.cache.negative.ttl`: thời gian cache kết quả phân giải thất bại.

Giá trị mặc định và cách áp dụng phụ thuộc JDK, security configuration và runtime. Đây là security properties trong cấu hình Java security; không nên mặc định chúng là các `-D` system property thông thường. Kiểm tra tài liệu của đúng JDK/vendor đang triển khai trước khi thay đổi.

### Cache quá lâu

Cache dương quá lâu có thể khiến JVM tiếp tục dùng địa chỉ cũ sau khi DNS record đổi, ví dụ khi service failover hoặc endpoint chuyển vùng. Điều này có thể làm request mới connect tới backend đã ngừng phục vụ.

### Cache quá ngắn

Cache quá ngắn có thể tăng số lần resolver lookup, tạo tải DNS và thêm latency. Nếu nhiều instance cùng hết cache gần thời điểm, chúng có thể đồng loạt truy vấn resolver.

### Negative caching

Cache âm giúp tránh truy vấn lặp liên tục cho hostname không tồn tại hoặc lookup thất bại. Nhưng nếu cache âm quá dài, hostname vừa được tạo hoặc record vừa được khôi phục vẫn có thể tiếp tục thất bại ở JVM trong khoảng cache. Cần cân bằng giữa bảo vệ resolver và tốc độ phục hồi.

### TTL của DNS và cache JVM không nhất thiết giống nhau

JVM resolver cache có thể giữ kết quả theo security property riêng, trong khi recursive resolver có cache theo TTL của record. Việc một record đã hết TTL ở DNS server không đảm bảo mọi JVM lập tức tra cứu lại. Khi vận hành service discovery, cần hiểu toàn bộ cache chain: application/client, JVM, OS/local resolver, recursive resolver và DNS authoritative.

## 5. DNS thay đổi không tự chuyển kết nối đang mở

DNS lookup chủ yếu ảnh hưởng lúc client cần chọn địa chỉ cho kết nối mới. Một TCP connection đã `ESTABLISHED` vẫn nối với peer IP cũ ngay cả khi DNS record đổi.

Điều này có hai hệ quả:

- Pool giữ connection quá lâu có thể tiếp tục gửi request tới backend cũ sau khi DNS đã chuyển.
- Hạ TTL DNS không buộc connection đang mở phải đóng hoặc reconnect.

Nếu cần cập nhật backend theo DNS, cần kết hợp TTL/caching với connection maximum lifetime, idle eviction, health validation và policy drain. Đóng connection đang được request sử dụng có thể gây lỗi; pool nên ngừng cấp connection cũ cho request mới rồi loại bỏ sau khi lease kết thúc.

### DNS round-robin không đảm bảo cân bằng tải hoàn hảo

DNS có thể trả nhiều địa chỉ, nhưng client/resolver có thể cache và sắp xếp kết quả theo chính sách riêng. Nếu mỗi JVM cache cùng một thứ tự hoặc pool chỉ connect tới địa chỉ đầu tiên, tải có thể lệch. Cần kiểm tra cách client chọn địa chỉ, retry/failover và connection pool phân phối endpoint.

Không thay hostname bằng IP literal chỉ để né DNS nếu endpoint dùng TLS. Hostname thường cần thiết cho SNI và xác minh tên trong certificate; IP literal chỉ hợp lệ khi certificate và cấu hình TLS được thiết kế cho IP đó.

## 6. DNS timeout và giới hạn của API chuẩn

`InetAddress.getByName()` và `getAllByName()` là API đồng bộ. Java SE không cung cấp một tham số timeout portable trực tiếp cho các method này. `Socket.connect(endpoint, timeout)` giới hạn pha connect của socket, nhưng nếu hostname được resolve trước khi connect thì thời gian DNS có thể nằm ngoài timeout connect.

Ví dụ:

```java
InetSocketAddress endpoint = new InetSocketAddress("api.example.com", 443);
socket.connect(endpoint, 3_000);
```

Việc tạo `InetSocketAddress` bằng hostname có thể thực hiện name resolution trước khi gọi `connect()`. Do đó không nên coi `3_000` là deadline tổng bao gồm DNS, TCP và TLS.

### Cách kiểm soát DNS latency

- Dùng resolver/client có API async và timeout rõ nếu ứng dụng cần DNS timeout riêng.
- Cấu hình timeout/retry ở local resolver hoặc hạ tầng DNS theo chính sách vận hành.
- Dùng cache hợp lý và tránh cache âm/dương quá dài so với yêu cầu failover.
- Không gọi DNS blocking trên event loop hoặc thread cần latency thấp.
- Giới hạn concurrency của lookup và tránh retry storm.
- Đặt deadline tổng ở tầng request và truyền phần thời gian còn lại xuống các pha sau.

Không nên bọc `InetAddress.getAllByName()` trong một `Future` rồi timeout caller và nghĩ lookup đã dừng. Thread thực hiện lookup có thể vẫn bị block trong resolver; cancellation của future không bảo đảm dừng native/system resolver call.

## 7. TLS handshake là gì?

TLS handshake là quá trình client và server thương lượng tham số bảo mật trước khi trao đổi dữ liệu ứng dụng được mã hóa. Handshake thường thực hiện các việc:

- Thương lượng phiên bản TLS và cipher suite.
- Chọn application protocol qua ALPN, ví dụ HTTP/2 hoặc HTTP/1.1.
- Trao đổi key material và tạo traffic keys.
- Server gửi certificate chain để client xác minh danh tính.
- Client xác minh chain, hostname và chính sách trust.
- Với mutual TLS (mTLS), server cũng yêu cầu client certificate và xác minh client.
- Hai phía xác nhận handshake hoàn tất bằng Finished messages.

TLS không thay thế TCP. Với TCP + TLS, TCP connection phải được thiết lập trước, sau đó TLS handshake chạy trên socket đó.

## 8. Các bước handshake và round trip

Ở mức khái niệm, full handshake TLS 1.3 thường diễn ra:

1. Client gửi `ClientHello`, gồm phiên bản hỗ trợ, key share, SNI và ALPN nếu có.
2. Server chọn tham số và gửi `ServerHello`.
3. Server gửi các handshake message được mã hóa, bao gồm certificate và bằng chứng sở hữu private key khi cần.
4. Client xác minh certificate, hoàn tất key agreement và gửi Finished.
5. Server xác minh Finished; hai phía có thể trao đổi dữ liệu ứng dụng.

Full handshake TLS 1.3 thông thường có thể hoàn tất trong một network round trip sau TCP connect. Full handshake TLS 1.2 thường cần nhiều round trip hơn (phổ biến là hai), tùy cipher suite và cách triển khai. Đây là mô tả khái quát; proxy, mTLS, certificate exchange, packet loss và mạng có thể làm thời gian thực tế khác.

### RTT ảnh hưởng latency thế nào?

Nếu network RTT là 80 ms, một handshake cần thêm một round trip có thể thêm khoảng 80 ms latency tối thiểu cho phần chờ mạng, chưa tính CPU, certificate validation, retransmission và scheduling. Trên đường truyền xuyên vùng địa lý, RTT có thể là thành phần lớn hơn chi phí tính toán mật mã.

Không nên chỉ nhìn CPU khi điều tra TLS latency. Cần tách thời gian network wait, certificate verification, key exchange, queueing và handshake concurrency.

## 9. SNI, hostname verification và certificate chain

**SNI (Server Name Indication)** cho server biết hostname client muốn kết nối ngay trong ClientHello. Một IP có thể phục vụ nhiều domain/certificate; server dùng SNI để chọn virtual host phù hợp.

**Hostname verification** xác minh hostname ứng dụng định kết nối khớp với danh tính trong certificate (SAN). **Certificate path validation** xác minh chain đi tới trust anchor và đáp ứng validity/policy.

Ba việc này có vai trò khác nhau:

- DNS tìm địa chỉ IP cho hostname.
- SNI gửi hostname dự kiến tới TLS server để chọn cấu hình.
- Hostname verification kiểm tra certificate có đại diện hostname mà client mong đợi không.

Không bỏ hostname verification hoặc trust validation để né lỗi DNS/certificate. Không hard-code IP rồi bỏ hostname nếu certificate được cấp cho DNS name. Với raw `SSLSocket`, ứng dụng cần cấu hình endpoint identification algorithm đúng với protocol (ví dụ HTTPS) nếu API/client không tự thực hiện hostname verification.

### Certificate chain dài và validation cost

Chain có nhiều certificate, khóa lớn hoặc thuật toán đắt có thể làm tăng byte truyền, CPU parse/verify và allocation. Certificate validation có thể kiểm tra thời hạn, key usage, signature chain và policy. Kiểm tra revocation/OCSP/CRL có thể thêm network dependency tùy cấu hình/provider; không phải mọi client đều thực hiện giống nhau.

## 10. ALPN và lựa chọn giao thức ứng dụng

ALPN cho phép client và server thương lượng protocol ứng dụng trong TLS handshake, ví dụ HTTP/2 (`h2`) hoặc HTTP/1.1 (`http/1.1`). Kết quả ALPN ảnh hưởng cách reuse connection và concurrency:

- HTTP/1.1 thường có giới hạn/chiến lược request concurrency trên mỗi connection tùy client, có thể dùng nhiều connection trong pool.
- HTTP/2 hỗ trợ nhiều stream đồng thời trên một connection, giảm nhu cầu mở nhiều TCP/TLS connection nhưng cần quản lý stream concurrency và flow control.
- Nếu ALPN không thương lượng protocol mong muốn, client có thể fallback hoặc thất bại theo cấu hình.

Không giả định chỉ vì dùng HTTPS thì mọi request có cùng số connection. Theo dõi negotiated protocol, connection pool behavior và stream limit của client.

## 11. Chi phí CPU của TLS handshake

Handshake có thể cần:

- Key agreement như ECDHE hoặc cơ chế phù hợp phiên bản/cipher.
- Signature verification của certificate chain.
- Hash, MAC và derivation của session/traffic keys.
- Xử lý certificate, extension và policy.
- Với mTLS, thêm certificate/key operation ở client.

Các phép toán này tiêu thụ CPU và có thể tạo allocation. Chi phí phụ thuộc CPU instruction support, thuật toán, key size, provider, chain length và session resumption. Một server nhận nhiều kết nối mới cùng lúc có thể bị CPU spike dù application request rate chưa cao.

### Handshake storm

Một sự kiện deploy, DNS failover, pool eviction hoặc network flap có thể làm nhiều client đồng loạt tạo connection mới. Mỗi connection mới phải thực hiện TCP connect và thường là TLS handshake. Nếu handshake concurrency không giới hạn, CPU, FD, ephemeral port và memory có thể tăng đột ngột.

Biện pháp:

- Reuse connection qua pool khi phù hợp.
- Giới hạn số connection mới/handshake đồng thời.
- Dùng jitter cho reconnect và retry.
- Tránh đóng toàn bộ pool cùng lúc khi có lỗi tạm thời.
- Warm-up theo tốc độ có kiểm soát sau deploy/failover.
- Theo dõi handshake duration, failure và CPU theo destination.

## 12. Chi phí memory và native resource của TLS

Một TLS connection có thể giữ:

- TCP socket và file descriptor.
- Kernel send/receive buffer.
- TLS session state và negotiated parameters.
- Certificate/session objects và cryptographic state.
- Record buffers trong heap hoặc direct/native memory tùy implementation.
- Application buffers và HTTP protocol state.
- Pool entry, timers và reference tới connection owner.

Một pool có hàng nghìn connection có thể giữ memory đáng kể ngay cả khi hầu hết connection đang idle. Vì vậy, connection limit phải dựa trên memory budget, FD limit và downstream capacity, không chỉ dựa trên số thread.

### Ước lượng memory connection

\[
M_{network} \approx N_{connections} \times (M_{socket} + M_{TLS} + M_{application})
\]

Đây là mô hình sizing gần đúng. Kernel buffer có thể được cấp phát động/autotune và không nhất thiết nằm trong Java heap; TLS provider có thể dùng heap/direct/native allocation. Đo RSS, native memory và heap retained size trên workload thật để hiệu chỉnh.

## 13. Session resumption giảm chi phí handshake

TLS session resumption cho phép client/server tái sử dụng thông tin phiên trước đó để giảm công việc của handshake tiếp theo. Cơ chế cụ thể khác nhau giữa TLS 1.2 session ID/ticket và TLS 1.3 PSK/session ticket.

Lợi ích có thể gồm:

- Ít round trip hơn trong một số handshake resumed.
- Giảm hoặc bỏ qua một phần certificate/key exchange work.
- Giảm CPU và latency cho kết nối mới.

Session resumption không loại bỏ TCP connect; DNS và TCP vẫn có thể cần nếu tạo socket mới. Resumption cũng phụ thuộc session cache/ticket lifetime, server cluster sharing, client/provider và policy bảo mật.

### 0-RTT trong TLS 1.3

TLS 1.3 có thể hỗ trợ early data (0-RTT) khi resuming session. Dữ liệu early data có rủi ro replay vì attacker có thể phát lại dữ liệu trong một số tình huống. Chỉ dùng cho operation an toàn với replay hoặc có cơ chế chống replay/idempotency phù hợp; không gửi thao tác tạo giao dịch/side effect không idempotent chỉ để giảm RTT.

## 14. DNS, TCP và TLS cần được đo riêng

Đo tổng request latency không cho biết pha nào đang chiếm thời gian. Nên phân rã:

| Pha | Metric | Dấu hiệu bất thường |
|---|---|---|
| DNS | Resolution duration, failure, returned address count | Lookup chậm, timeout, NXDOMAIN hoặc địa chỉ lỗi thời |
| Pool | Acquire wait, active/idle/pending | Pool exhaustion hoặc connection reuse thấp |
| TCP connect | Connect duration/failure | SYN timeout, refused, route hoặc ephemeral port issue |
| TLS | Handshake duration, failure, protocol, resumed/full | Certificate/hostname lỗi, CPU spike hoặc RTT cao |
| Application | Time to first byte, response duration | Server chậm, queueing hoặc dependency latency |
| Close/evict | Connection lifetime, close reason, stale count | Churn cao, leak hoặc idle timeout mismatch |

Metric nên có percentile (p50/p95/p99), error rate và phân nhóm destination/protocol. Tránh label hostname hoặc certificate serial không giới hạn gây cardinality cao.

### JFR và TLS diagnostics

JFR có thể cung cấp event socket/network và TLS-related event tùy JDK/provider/configuration. Tên event và mức chi tiết thay đổi theo phiên bản. Khi cần chẩn đoán JSSE, tùy chọn `-Djavax.net.debug=ssl,handshake` có thể ghi handshake trace, nhưng log rất lớn và có thể chứa thông tin nhạy cảm/metadata nội bộ. Chỉ bật có thời hạn, trên phạm vi hẹp và theo chính sách vận hành.

## 15. Deadline tổng cho DNS, connect và TLS

Một request có deadline 2 giây. Nếu DNS mất 700 ms, TCP connect mất 500 ms và TLS handshake mất 600 ms, chỉ còn khoảng 200 ms cho application exchange. Nếu mỗi pha được cấu hình timeout 2 giây độc lập, tổng thời gian có thể vượt deadline nhiều lần.

Dùng deadline monotonic và tính thời gian còn lại trước mỗi pha:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long endNanos;

    Deadline(Duration budget) {
        this.endNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    int remainingMillisCeiling() {
        long nanos = remainingNanos();
        if (nanos == 0) return 0;
        return (int) Math.min(Integer.MAX_VALUE,
            Math.max(1L, TimeUnit.NANOSECONDS.toMillis(nanos) + 1));
    }
}
```

Ví dụ này minh họa deadline dùng `System.nanoTime()`. Code production cần xác thực budget dương và giới hạn trên để tránh overflow khi cộng nanosecond. `remainingMillisCeiling()` làm tròn lên để không biến một khoảng còn rất ngắn thành timeout `0` (vốn có thể mang nghĩa vô hạn ở một số socket API); caller vẫn phải kiểm tra deadline đã hết trước khi bắt đầu thao tác.

Truyền phần thời gian còn lại cho resolver/client, `Socket.connect`, TLS read/handshake và application call theo API hỗ trợ. Nếu API DNS đồng bộ không có timeout, không thể biến deadline tổng thành bảo đảm cứng chỉ bằng cách truyền một số millisecond cho `Socket.connect`.

## 16. TLS handshake với SSLSocket

Ví dụ sau tách TCP connect timeout khỏi TLS handshake và bật hostname verification cho HTTPS:

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

String host = "api.example.com";
int port = 443;

try (Socket tcp = new Socket()) {
    tcp.connect(new InetSocketAddress(host, port), 3_000);
    tcp.setSoTimeout(5_000);

    try (SSLSocket tls = (SSLSocket) SSLContext.getDefault()
            .getSocketFactory().createSocket(tcp, host, port, false)) {
        SSLParameters parameters = tls.getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        tls.setSSLParameters(parameters);
        tls.startHandshake();
        communicateSecurely(tls);
    }
}
```

Outer scope sở hữu TCP socket; inner scope sở hữu TLS wrapper nhưng `autoClose=false` nên không đóng TCP thay owner. Khi inner scope kết thúc, outer scope đóng socket nền. `SO_TIMEOUT` giới hạn từng blocking read có liên quan, bao gồm các read trong handshake; nó không phải deadline tổng chính xác cho toàn bộ handshake nếu handshake có nhiều lần chờ. Trong client production, ưu tiên API HTTP/TLS có timeout/deadline và hostname verification được cấu hình rõ.

### Không tắt certificate verification

Nếu handshake thất bại vì hostname mismatch, trust chain, expiry hoặc SNI, cần sửa DNS/certificate/trust configuration. Không tắt endpoint identification hoặc trust manager validation để “cho kết nối chạy”, vì sẽ làm mất xác thực danh tính server.

## 17. Connection pooling giảm DNS và TLS lặp lại

Khi một client giữ connection persistent, các request sau có thể dùng lại TCP/TLS session đang mở và không cần DNS/TCP/TLS handshake mới cho mỗi request. Đây thường là cách giảm latency và CPU hiệu quả nhất khi protocol hỗ trợ reuse.

Pool cần quản lý:

- Maximum total connections và per destination.
- Acquisition timeout và pending borrower limit.
- Idle timeout, maximum lifetime và validation.
- Eviction khi peer đóng, certificate/policy thay đổi hoặc DNS endpoint đã chuyển.
- HTTP/2 stream concurrency và flow control nếu dùng multiplexing.
- Shutdown/drain khi client/service kết thúc.

### Pool quá nhỏ và pool quá lớn

- Pool quá nhỏ: request chờ lease, dù CPU và network có thể còn capacity.
- Pool quá lớn: FD, kernel buffer, TLS state và downstream concurrent load tăng; nhiều connection idle giữ memory.
- Pool lifetime quá dài: connection có thể bám backend cũ sau DNS update hoặc server rotation.
- Pool lifetime quá ngắn: tạo connection churn, DNS lookup và TLS handshake lặp lại.

Sizing pool phải dựa trên latency, concurrency, server limits, FD/memory budget và load test.

## 18. DNS failover và connection pool drain

Khi DNS thay đổi vì failover hoặc rollout, connection hiện tại không tự chuyển sang IP mới. Một chiến lược drain có kiểm soát:

1. Resolver/client bắt đầu nhận địa chỉ mới sau khi cache policy cho phép.
2. Pool ngừng tạo connection mới tới endpoint cũ khi đã xác định endpoint không còn được chọn.
3. Connection cũ không được cấp cho request mới nếu đã đánh dấu stale/draining.
4. Request đang sử dụng connection cũ được phép hoàn tất trong deadline hoặc được cancel theo policy.
5. Sau khi lease kết thúc, pool đóng socket cũ và giải phóng FD/TLS state.
6. Connection mới được tạo tới endpoint mới với rate limit/jitter để tránh handshake storm.

Không đóng đồng loạt mọi connection đang có chỉ vì DNS record đổi; việc đó có thể làm request đang chạy thất bại và tạo reconnect spike. Health check và server-side drain signal thường hữu ích hơn chỉ dựa vào TTL.

## 19. Retry DNS/connect/TLS và retry storm

DNS failure, connect timeout và TLS handshake failure có nguyên nhân khác nhau; retry policy cần phân biệt.

- DNS `NXDOMAIN` thường không nên retry dày đặc cho cùng hostname sai; negative cache và backoff giúp giảm tải resolver.
- DNS `SERVFAIL` hoặc timeout có thể là lỗi tạm thời; retry có backoff/jitter và giới hạn tổng.
- Connect refused có thể là server chưa listen hoặc endpoint sai; retry nhanh liên tục không tự sửa được cấu hình.
- Connect timeout có thể do network drop hoặc server quá tải; retry đồng loạt làm tăng SYN và connection pressure.
- TLS certificate/hostname failure thường là lỗi cấu hình/danh tính; retry lặp không khắc phục và có thể che giấu sự cố.
- TLS handshake timeout có thể do peer chậm hoặc mạng; retry cần deadline và cap.

Không retry operation có side effect nếu chưa biết server đã nhận/xử lý request hay chưa. Dùng idempotency key hoặc semantics an toàn. Mọi retry phải nằm trong deadline tổng, có exponential backoff và jitter.

## 20. Giới hạn concurrency cho DNS lookup và TLS handshake

Một đợt deploy hoặc failover có thể khiến nhiều worker đồng thời resolve hostname và mở TLS connection. Nếu không giới hạn, có thể xảy ra:

- DNS query burst làm resolver quá tải.
- CPU spike do certificate validation/key agreement.
- FD và ephemeral port tăng nhanh.
- Kernel/TLS buffers chiếm memory.
- Executor queue tăng do thread chờ resolver/connect/handshake.
- Downstream bị dồn request khi connections vừa mở xong.

Biện pháp kiểm soát:

- Dùng bounded connection pool và pending acquire limit.
- Giới hạn concurrent connection creation/handshake bằng semaphore hoặc client pool.
- Warm-up theo batch và jitter.
- Cache DNS theo chính sách, không tạo lookup riêng cho từng request nếu không cần.
- Đặt rate limit theo destination và retry budget.
- Admission control ở tầng request khi pool/resolver/dependency quá tải.

Không dùng một semaphore duy nhất cho toàn bộ mạng nếu các destination có capacity khác nhau. Giới hạn theo destination/service giúp một backend chậm không chiếm hết capacity của backend khác.

## 21. TLS session cache và lifecycle

`SSLContext` chứa cấu hình TLS và có thể quản lý session context/cache theo provider. Tạo một `SSLContext` dùng chung cho client phù hợp có thể giúp tận dụng session resumption tốt hơn so với tạo context mới cho mỗi request.

`SSLSessionContext` cung cấp các API như `setSessionCacheSize()` và `setSessionTimeout()` để điều chỉnh cache theo provider/JDK. Cần đọc tài liệu JSSE của phiên bản đang dùng; session ticket, cache sharing giữa cluster và khả năng resumption phụ thuộc server/provider.

Không lưu `SSLSession` hoặc TLS secret ra log. Không dùng chung SSLContext giữa tenant có trust/key policy khác nhau nếu điều đó làm lẫn ranh giới bảo mật. Khi certificate hoặc trust policy thay đổi, cần có kế hoạch rotate context/pool và drain connection theo lifecycle.

## 22. Quan sát DNS và TLS trong production

Nên thu thập:

| Metric | Cách diễn giải |
|---|---|
| DNS resolution duration p50/p95/p99 | Phân biệt lookup chậm với các pha TCP/TLS |
| DNS failure/negative result | Phát hiện resolver/record/service discovery lỗi |
| Resolved address count/family | Kiểm tra A/AAAA và lựa chọn endpoint |
| Connect duration/failure | Đo TCP handshake và route/server availability |
| TLS handshake duration | Đo thương lượng TLS và validation |
| TLS version/cipher/ALPN | Xác định protocol đã thương lượng |
| Full vs resumed handshake | Đo hiệu quả session resumption nếu client/provider expose |
| Certificate validation failure | Phát hiện expiry, trust hoặc hostname mismatch |
| New connection rate | Phát hiện connection churn/handshake storm |
| Pool acquire wait/idle/active | Phát hiện pool exhaustion hoặc reuse kém |
| CPU per connection/handshake | Phát hiện crypto CPU saturation |
| Open FD, RSS, direct/native memory | Theo dõi tài nguyên ngoài heap |
| Request time to first byte | Đối chiếu tổng thời gian tới response đầu tiên |

Không phải mọi Java client expose đầy đủ metric DNS/TLS. Có thể cần wrapper, event listener, JFR, client-specific instrumentation hoặc telemetry tại proxy/service mesh. Ghi nhận phiên bản JDK, TLS provider, client library và network path khi so sánh.

### JSSE debug có chọn lọc

`-Djavax.net.debug=ssl,handshake` có thể giúp xem handshake message và lỗi negotiation trong môi trường chẩn đoán. Không bật rộng hoặc lâu dài trong production nếu chưa đánh giá log volume, hiệu năng và nội dung nhạy cảm. Tắt sau khi thu thập đủ bằng chứng.

## 23. Quy trình điều tra request HTTPS chậm

1. **Đo tổng latency:** xác định p50/p95/p99 và destination bị ảnh hưởng.
2. **Tách pool wait:** request có chờ connection lease hay tạo connection mới?
3. **Đo DNS:** lookup API latency, resolver error, cache policy và địa chỉ trả về.
4. **Đo TCP connect:** timeout/refused, route, SYN retransmission, ephemeral port và server accept capacity.
5. **Đo TLS:** handshake duration, version, cipher, ALPN, full/resumed, certificate chain và hostname validation.
6. **Kiểm tra CPU:** crypto CPU, GC, container throttling và handshake concurrency.
7. **Kiểm tra memory/FD:** socket count, pool size, kernel/native buffers, direct memory và open FD.
8. **Kiểm tra reuse:** connection lifetime, idle timeout, stale connection và DNS rotation.
9. **Kiểm tra retry:** retry count, backoff, duplicate operation và deadline còn lại.
10. **Load test:** warm/cold DNS cache, new/full TLS handshake, resumed handshake, connection reuse và failover burst.

Không kết luận DNS chậm chỉ từ `SocketTimeoutException`; lỗi có thể xảy ra ở TCP read/connect hoặc TLS handshake. Cần ghi phase cụ thể và correlate theo request/connection ID.

## 24. Ví dụ tổng hợp: client gọi dịch vụ HTTPS nhiều request

Một service xử lý 2.000 request/giây tới một API nội bộ. Thiết kế ban đầu tạo `SSLSocket` mới cho mỗi request. Mỗi request có thể phải resolve DNS, connect TCP, thực hiện TLS handshake, xác minh certificate và sau đó gửi HTTP-like payload. Khi deploy, toàn bộ instance khởi động cùng lúc và tạo connection mới; CPU tăng, DNS resolver bị burst và latency p99 tăng.

Thiết kế cải thiện:

1. Dùng HTTP client có connection pooling và TLS session resumption được hỗ trợ.
2. Giữ `SSLContext` có lifecycle phù hợp để tận dụng session cache.
3. Cấu hình DNS cache theo yêu cầu failover và resolver chain thực tế.
4. Đặt connection maximum lifetime/idle timeout để refresh endpoint sau DNS change.
5. Giới hạn concurrent connection creation và warm-up theo batch có jitter.
6. Đặt connect timeout, request deadline và timeout cho dependency theo phần thời gian còn lại.
7. Theo dõi DNS/connect/TLS/pool wait riêng thay vì chỉ tổng request duration.
8. Dùng idempotency/backoff cho retry; không retry mù lỗi certificate.
9. Giới hạn pool size theo FD, memory, downstream capacity và HTTP protocol.
10. Khi failover, drain connection cũ có kiểm soát thay vì đóng đồng loạt.

Load test cần bao gồm cold start, cache warm, full handshake, resumed handshake, connection reuse, DNS record rotation và downstream failure. Đo cả throughput, p99, CPU, heap/RSS, FD, handshake rate và resolver query rate.

## 25. Những điểm cần ghi nhớ

- DNS phân giải hostname thành địa chỉ; một lần gọi resolver có thể dùng JVM/OS cache hoặc truy vấn mạng.
- `InetAddress.getAllByName()` là blocking và Java SE không có tham số timeout portable trực tiếp cho API này.
- `Socket.connect(timeout)` không nên được xem là deadline tổng bao gồm DNS nếu name resolution diễn ra trước connect.
- JVM có DNS positive/negative cache riêng; TTL JVM và TTL ở recursive resolver là các lớp khác nhau.
- DNS thay đổi ảnh hưởng kết nối mới; connection đã mở không tự chuyển sang IP mới.
- TLS handshake thương lượng phiên bản/cipher/ALPN, xác minh certificate và tạo traffic keys; nó thêm RTT, CPU và memory.
- SNI giúp server chọn virtual host; hostname verification xác minh certificate đúng hostname; không tắt validation để né lỗi.
- TLS 1.3 full handshake thường ít round trip hơn TLS 1.2 full handshake; con số thực tế phụ thuộc protocol, provider và mạng.
- Session resumption giảm một phần chi phí TLS nhưng không bỏ TCP connect; 0-RTT có rủi ro replay.
- Connection pooling giảm DNS/connect/handshake lặp lại nhưng cần lifetime/eviction để xử lý DNS rotation và stale endpoint.
- Handshake storm có thể làm tăng CPU, FD, ephemeral port, kernel/TLS buffer và executor wait.
- Đo DNS, pool wait, TCP connect, TLS handshake, application latency và resource count riêng; dùng deadline tổng, backoff và concurrency limit.

DNS và TLS handshake là hai phần quan trọng của chi phí thiết lập kết nối. Khi đo riêng từng pha, cấu hình cache và deadline hợp lý, tái sử dụng connection, tận dụng session resumption và giới hạn handshake concurrency, ứng dụng có thể giảm latency lẫn áp lực CPU/memory mà vẫn giữ được xác thực TLS và khả năng failover.
