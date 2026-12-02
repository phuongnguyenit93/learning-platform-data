# Kiểm tra khả năng truy cập dịch vụ và yêu cầu mạng

Ứng dụng Spring Boot tích hợp Spring AI cần kết nối được với nhiều thành phần: client hoặc hệ thống nội bộ gọi vào ứng dụng, database và message broker, dịch vụ quản lý secret, cùng endpoint của AI provider. Một ứng dụng có thể khởi động thành công nhưng vẫn không gọi được model vì DNS, route, firewall, proxy, TLS hoặc chính sách egress của môi trường triển khai. Vì vậy, kiểm tra khả năng truy cập cần xác minh từng chặng từ đúng môi trường chạy ứng dụng, không chỉ kiểm tra máy phát triển.

Với Spring AI, request đến provider thường là kết nối outbound từ workload Spring Boot. Credential đúng không giúp ích nếu container không phân giải được hostname, không mở được kết nối TCP, không hoàn tất TLS hoặc bị proxy/network policy chặn. Ngược lại, kết nối TCP/TLS thành công cũng chưa chứng minh API request hợp lệ hay model có quyền truy cập. Cần tách kiểm tra mạng, xác thực, endpoint và khả năng phục vụ model thành các bước riêng.

## 1. Xác định các luồng mạng của ứng dụng

Trước khi kiểm tra, lập sơ đồ những thành phần cần giao tiếp:

```mermaid
flowchart LR
    U[Client / API Gateway] -->|HTTPS inbound| A[Spring Boot application]
    A -->|SQL / TLS| D[(Database)]
    A -->|AMQP / HTTPS| Q[Queue or broker]
    A -->|HTTPS outbound| P[AI provider endpoint]
    A -->|HTTPS| S[Secret manager]
    A -->|DNS query| N[DNS resolver]
```

Các luồng thường gặp:

| Luồng | Chiều kết nối | Cần xác minh |
|---|---|---|
| Client → Spring Boot | Inbound | DNS/service discovery, ingress, port, TLS, authentication |
| Spring Boot → AI provider | Outbound | DNS, route, egress policy, proxy, TCP, TLS, endpoint |
| Spring Boot → Database | Outbound nội bộ | DNS/service name, port, TLS, credential, network policy |
| Spring Boot → Queue | Outbound nội bộ | Broker address, port, protocol, TLS và authentication |
| Spring Boot → Secret manager | Outbound | Workload identity, DNS, TLS và quyền đọc secret |
| Spring Boot → Observability | Outbound | Collector endpoint, protocol, firewall và proxy |

Không mở mọi luồng mạng theo kiểu allow-all để xử lý sự cố. Xác định hostname, port, protocol, nguồn và đích cụ thể, sau đó chỉ cho phép những luồng cần thiết.

## 2. Phân biệt DNS, TCP, TLS và HTTP

Một request HTTPS phụ thuộc nhiều lớp:

1. **DNS:** hostname được phân giải thành địa chỉ IP phù hợp.
2. **Routing:** workload có route đến IP đích qua network interface/gateway.
3. **Firewall/egress policy:** kết nối được cho phép qua các lớp kiểm soát mạng.
4. **TCP:** kết nối đến đúng port được thiết lập.
5. **TLS:** handshake hoàn tất, certificate chain và hostname được xác minh.
6. **HTTP:** request đến đúng host/path và nhận response.
7. **Application/provider:** credential, model, quota, payload và quyền truy cập hợp lệ.

Lỗi ở một lớp không thể kết luận từ kết quả của lớp khác. Ví dụ:

- DNS resolve thành công không chứng minh port 443 có thể truy cập.
- TCP connect thành công không chứng minh certificate hợp lệ.
- TLS handshake thành công không chứng minh API key đúng.
- HTTP 401/403 cho thấy request đã đến một HTTP endpoint nhưng xác thực/quyền có vấn đề.
- HTTP 404 có thể là sai path hoặc endpoint không hỗ trợ route, không nhất thiết là lỗi mạng.
- HTTP 429 thường liên quan rate limit/quota, không phải DNS hoặc firewall.

Phân loại lỗi theo lớp giúp chuyển đúng thông tin cho nhóm ứng dụng, platform, network hoặc provider.

## 3. Kiểm tra từ đúng môi trường chạy

Kết quả kiểm tra trên laptop không đại diện cho container hoặc pod production. Các môi trường có thể khác nhau về:

- DNS resolver và search domain.
- Route table, NAT gateway và public/private subnet.
- Firewall, security group và network policy.
- Proxy, service mesh sidecar và egress gateway.
- Trust store, CA certificate và TLS inspection.
- Runtime image, JDK version và cipher/protocol được hỗ trợ.
- Secret, workload identity và endpoint theo region.

Hãy chạy diagnostic từ đúng container, pod, VM hoặc network namespace của workload. Nếu không có shell trong production, dùng một diagnostic job/pod được phê duyệt với cùng network policy và DNS settings; không tạo một workload có quyền rộng hơn ứng dụng chỉ để kiểm tra.

Ghi lại môi trường, timestamp, hostname, port, kết quả từng lớp và correlation ID. Không đưa API key, token hoặc prompt thật vào lệnh kiểm tra.

## 4. Kiểm tra hostname và DNS

Đảm bảo hostname cấu hình trong provider base URL có thể phân giải từ workload. Ví dụ trên Linux:

```bash
getent hosts api.example-provider.com
nslookup api.example-provider.com
```

Trên Windows/PowerShell:

```powershell
Resolve-DnsName api.example-provider.com
```

Các hostname trên chỉ là ví dụ. Thay bằng hostname endpoint thực tế đã được cấu hình và phê duyệt. Không kiểm tra bằng cách tự suy đoán hostname từ tên provider; endpoint có thể khác theo region, deployment, private link hoặc gateway nội bộ.

Khi DNS lỗi, kiểm tra:

- Resolver được cấu hình trong container/VM.
- DNS server có thể truy cập qua mạng hiện tại.
- Search domain hoặc hostname có bị ghép sai không.
- Private DNS zone có được liên kết với đúng VPC/VNet/cluster không.
- Record có đúng region/deployment và còn hiệu lực không.
- DNS cache có giữ record cũ sau khi thay đổi endpoint không.

Nếu hostname trả nhiều IP, kiểm tra route và firewall cho các địa chỉ mà runtime thực sự sử dụng. Không cố định IP provider trong code nếu provider dùng DNS/load balancing; điều đó có thể làm hỏng failover hoặc trỏ đến địa chỉ đã thay đổi.

## 5. Kiểm tra route và TCP port

Sau khi DNS phân giải, kiểm tra workload có mở được TCP connection đến port cần thiết hay không. HTTPS thường dùng port 443, nhưng endpoint nội bộ hoặc proxy có thể dùng port khác.

Trên PowerShell:

```powershell
Test-NetConnection api.example-provider.com -Port 443
```

Trên Linux có thể dùng công cụ sẵn có như nc:

```bash
nc -vz -w 5 api.example-provider.com 443
```

Kết quả TCP chỉ cho biết kết nối đến port có thiết lập được hay không. Nó không xác minh TLS, HTTP path, API key hoặc model availability.

Nếu TCP thất bại, xem xét:

- Egress firewall hoặc security group.
- Kubernetes NetworkPolicy.
- NAT gateway hoặc route đến internet/private endpoint.
- Proxy bắt buộc nhưng ứng dụng chưa cấu hình.
- Destination port bị chặn ở network perimeter.
- Endpoint chỉ cho phép private network hoặc IP allowlist.
- Service mesh egress rule hoặc gateway policy.

Không yêu cầu mở toàn bộ outbound traffic nếu chỉ một hostname/port cần thiết. Làm việc với network/platform team để tạo allowlist có phạm vi rõ ràng.

## 6. Kiểm tra TLS và certificate

HTTPS cần TLS handshake thành công. Kiểm tra certificate chain, hostname/SAN, thời hạn, CA trust và đồng hồ hệ thống. Trên Linux có thể dùng:

```bash
openssl s_client -connect api.example-provider.com:443 \
  -servername api.example-provider.com -verify_return_error
```

Tham số servername gửi SNI để server chọn certificate phù hợp. Nếu endpoint dùng private CA hoặc TLS inspection, workload cần trust đúng CA theo policy của tổ chức. Không tắt certificate validation để sửa lỗi TLS.

Các nguyên nhân thường gặp:

- Certificate hết hạn hoặc chưa có hiệu lực.
- Hostname không khớp certificate.
- Thiếu intermediate CA.
- JDK trust store không chứa CA được yêu cầu.
- Runtime image có CA bundle cũ.
- Proxy/TLS inspection thay certificate nhưng workload không trust CA nội bộ.
- System clock sai làm kiểm tra validity thất bại.

Không dùng cấu hình bỏ qua hostname verification hoặc trust-all certificates trong production. Cách đó biến lỗi kết nối thành lỗ hổng man-in-the-middle.

## 7. Kiểm tra HTTP endpoint an toàn

Sau khi DNS, TCP và TLS hoạt động, kiểm tra HTTP đến base URL hoặc health endpoint được provider công bố. Không phải provider nào cũng hỗ trợ HEAD hoặc một path /health chung. Một response 404/405 vẫn có thể chứng minh request đã đến HTTP server, nhưng không chứng minh API inference hoạt động.

Ví dụ chỉ kiểm tra HTTP response header:

```bash
curl -I --connect-timeout 5 --max-time 10 \
  https://api.example-provider.com/
```

Với endpoint API, dùng health/status endpoint chính thức nếu provider có cung cấp. Không gửi API key vào lệnh được lưu trong shell history hoặc chia sẻ qua ticket. Nếu cần xác minh authentication thật, dùng cơ chế secret injection an toàn và tránh bật verbose logging chứa Authorization header.

Đọc status code theo ngữ cảnh:

| Kết quả | Điều có thể chỉ ra | Hướng kiểm tra |
|---|---|---|
| DNS resolution error | Không phân giải hostname | DNS resolver, private zone, record |
| Connection refused | Host có phản hồi nhưng port không nhận kết nối | Port, endpoint, proxy, firewall |
| Connection timeout | Không hoàn tất TCP trong thời hạn | Route, egress, allowlist, network path |
| TLS/certificate error | Handshake hoặc xác minh certificate thất bại | CA, SAN, SNI, clock, TLS policy |
| HTTP 401 | Endpoint nhận request nhưng credential không hợp lệ/thiếu | Secret, auth scheme, key scope |
| HTTP 403 | Request bị từ chối theo quyền/policy | Project, deployment, region, IP policy |
| HTTP 404/405 | Path/method có thể không đúng hoặc không hỗ trợ | Base URL, API path, provider docs |
| HTTP 429 | Rate limit/quota | Usage, quota, retry policy |
| HTTP 5xx | Provider/gateway gặp lỗi | Provider status, retry/backoff |

Không đưa toàn bộ response body vào log nếu có thể chứa thông tin nhạy cảm. Chuẩn hóa error code và lưu request ID do provider trả về khi cần điều tra.

## 8. Xác minh endpoint và cấu hình Spring AI

Spring AI provider starter thường cấu hình model, API key và có thể cả base URL/endpoint qua externalized configuration. Tên property phụ thuộc integration và phiên bản Spring AI.

Ví dụ minh họa cho một provider:

```yaml
spring:
  ai:
    openai:
      base-url: ${AI_PROVIDER_BASE_URL}
      api-key: ${SPRING_AI_OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
```

Đây là ví dụ cấu trúc; hãy xác minh property thực tế trong version starter của dự án. Không mặc định mọi provider dùng cùng property hoặc cùng cách ghép base URL và API path.

Kiểm tra các điểm:

- Base URL có scheme https trong production khi provider yêu cầu TLS.
- Hostname và path đúng với endpoint/model deployment.
- Không có slash/path bị ghép lặp hoặc thiếu.
- Model ID thuộc project/region/deployment đang dùng.
- Credential tương ứng đúng endpoint và project.
- Không vô tình dùng endpoint staging trong production hoặc ngược lại.
- Không để request client có thể ghi đè base URL tùy ý.

Với nhiều ChatModel, ghi nhận mapping rõ giữa bean, provider, endpoint và model ID. Không suy luận rằng một bean ChatModel hoạt động chỉ vì bean khác trong cùng ứng dụng kết nối được.

## 9. Proxy và egress gateway

Một số môi trường doanh nghiệp bắt buộc outbound HTTPS qua proxy. Khi đó, kiểm tra:

- Proxy hostname/port phân giải và truy cập được.
- Runtime/JDK hoặc HTTP client được Spring AI sử dụng có cấu hình proxy đúng.
- Proxy cho phép CONNECT đến hostname/port provider.
- Proxy authentication được cấp an toàn.
- TLS inspection/CA policy tương thích với runtime trust store.
- Proxy không loại bỏ hoặc sửa các header cần thiết.
- Không chuyển Authorization header sang host khác qua redirect.

Không giả định đặt biến HTTPS_PROXY luôn đủ cho mọi Java HTTP client. Cách cấu hình proxy phụ thuộc HTTP client và provider integration mà ứng dụng sử dụng. Kiểm tra tài liệu runtime/client; nếu Spring AI dùng HTTP client tùy chỉnh, cấu hình đúng builder/client tương ứng.

Nếu tổ chức dùng egress gateway hoặc service mesh, kiểm tra cả policy route, SNI/host allowlist, timeout và observability tại gateway. Request có thể qua proxy được nhưng vẫn bị gateway từ chối theo policy.

## 10. Firewall, security group và network policy

Lập danh sách kết nối tối thiểu cho workload:

| Source | Destination | Protocol/port | Mục đích |
|---|---|---|---|
| Application pod | DNS resolver | UDP/TCP 53 hoặc resolver endpoint được cấu hình | DNS |
| Application pod | AI provider/gateway | TCP 443 | HTTPS inference |
| Application pod | Database | Port database được cấu hình | Persistence |
| Application pod | Secret manager | TCP 443 | Nạp credential |
| Application pod | Telemetry collector | Port/protocol collector | Logs, metrics, traces |

Các port trong bảng là ví dụ phổ biến; dùng port thực tế của nền tảng. Với Kubernetes, NetworkPolicy có thể giới hạn ingress và egress theo namespace, pod selector, IP block hoặc port. Cần kiểm tra CNI có thực thi NetworkPolicy hay không; chỉ tạo YAML không đảm bảo chính sách được áp dụng nếu CNI không hỗ trợ.

Security group/firewall ở cloud có thể là stateful hoặc stateless và có quy tắc khác nhau. Đảm bảo response traffic và ephemeral ports được xử lý theo thiết kế. Không mở inbound port cho provider nếu ứng dụng chỉ cần gọi outbound API.

## 11. Kiểm tra private endpoint và IP allowlist

Một số deployment AI dùng private endpoint hoặc chỉ cho phép IP nguồn đã đăng ký. Khi đó:

- Workload phải nằm trong VPC/VNet hoặc mạng được peering đúng.
- Private DNS phải trỏ hostname đến private IP phù hợp.
- Route table phải đưa traffic qua network path được phê duyệt.
- Security group/network ACL cho phép port cần thiết.
- Provider/gateway đã allowlist đúng egress IP hoặc NAT address.
- Region và resource endpoint khớp cấu hình.

Địa chỉ IP public của pod/container có thể không phải IP mà provider nhìn thấy; traffic thường đi qua NAT gateway, firewall hoặc proxy. Xác minh egress IP thực tế từ nền tảng và đăng ký đúng địa chỉ theo policy.

Không dùng IP tĩnh của một lần DNS lookup để thay thế hostname nếu provider yêu cầu hostname/SNI. Private endpoint cần giữ đúng hostname để TLS certificate và routing hoạt động.

## 12. Kiểm tra service discovery và truy cập inbound

Ngoài outbound đến AI provider, cần xác minh client có thể gọi vào Spring Boot:

1. Ứng dụng bind đúng interface và port.
2. Container port được publish hoặc service targetPort đúng.
3. Readiness probe chỉ đánh dấu ready khi ứng dụng đủ điều kiện phục vụ.
4. Ingress/API gateway trỏ đúng service và path.
5. DNS nội bộ/public trỏ đến ingress phù hợp.
6. TLS certificate, hostname và route được cấu hình đúng.
7. Authentication/authorization được áp dụng ở gateway hoặc ứng dụng.

Ví dụ cấu hình server:

```yaml
server:
  port: ${SERVER_PORT:8080}
  address: 0.0.0.0
```

Trong container, bind 0.0.0.0 thường cần thiết để nhận kết nối từ network namespace khác. Không expose port trực tiếp ra internet nếu ứng dụng cần đi qua ingress/gateway được kiểm soát.

Kiểm tra service name/namespace trong Kubernetes hoặc service discovery của nền tảng. DNS nội bộ có thể phân giải service name khác với hostname từ bên ngoài cluster.

## 13. Health check không đồng nghĩa kiểm tra đầy đủ provider

Health endpoint cần phản ánh trạng thái ứng dụng phù hợp với mục tiêu của nó:

- **Liveness:** process còn sống và không bị kẹt đến mức cần restart.
- **Readiness:** instance có thể nhận traffic nghiệp vụ.
- **Startup:** ứng dụng đã hoàn tất khởi tạo cần thiết.
- **Dependency check:** dependency cụ thể có thể truy cập khi cần.

Không nên gọi model sinh nội dung ở mỗi lần health probe. Việc đó có thể phát sinh chi phí, làm tăng quota usage, gây rate limit và khiến liveness phụ thuộc sự cố provider. Một provider tạm thời không khả dụng không nhất thiết có nghĩa JVM cần restart.

Nếu có dependency health check, cân nhắc kiểm tra cấu hình, DNS/TCP/TLS hoặc một endpoint status nhẹ được provider hỗ trợ. Đặt timeout ngắn, cache kết quả trong thời gian phù hợp và tách trạng thái dependency khỏi liveness. Health indicator cụ thể có thể cần được ứng dụng tự triển khai; không giả định mọi Spring AI starter đều cung cấp provider health check sẵn.

## 14. Smoke test kết nối provider

Smoke test là một phép kiểm tra nhỏ chạy sau deploy hoặc theo lịch để xác minh đường đi thực tế. Có thể gồm:

1. Đọc provider/model config đã được bind.
2. Xác minh hostname/endpoint hợp lệ và thuộc allowlist.
3. Kiểm tra DNS/TLS theo cách không gửi dữ liệu nhạy cảm.
4. Thực hiện một request nhẹ đến endpoint status hoặc model nếu policy cho phép.
5. Kiểm tra HTTP status, provider request ID và response structure.
6. Không ghi prompt, credential hoặc response nhạy cảm vào log.
7. Báo kết quả theo provider/model/region và timestamp.

Nếu smoke test dùng model call thật, chọn prompt vô hại, giới hạn output token và tần suất. Không chạy smoke test quá thường xuyên hoặc từ từng pod khi autoscaling nếu có thể tạo chi phí/quota spike.

Một smoke test kết nối không chứng minh chất lượng model. Chất lượng output thuộc evaluation pipeline riêng.

## 15. Ví dụ kiểm tra DNS và TLS bằng Java

Có thể tạo diagnostic utility nội bộ để kiểm tra DNS và TLS handshake mà không gọi inference:

```java
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import java.net.InetAddress;

public class EndpointNetworkCheck {

    public void check(String hostname, int port) throws Exception {
        InetAddress[] addresses = InetAddress.getAllByName(hostname);
        if (addresses.length == 0) {
            throw new IllegalStateException("Không có DNS address");
        }

        SSLSocketFactory factory =
                (SSLSocketFactory) SSLSocketFactory.getDefault();

        try (SSLSocket socket = (SSLSocket) factory.createSocket(
                hostname, port)) {
            socket.setSoTimeout(5_000);
            socket.startHandshake();
            System.out.println("TLS handshake thành công");
        }
    }
}
```

Ví dụ chỉ minh họa DNS lookup và TLS handshake qua default JSSE trust configuration. Production diagnostic cần giới hạn hostname bằng allowlist, kiểm soát timeout cả DNS/connect, không in địa chỉ hoặc thông tin nhạy cảm nếu policy không cho phép, và không expose endpoint tùy ý qua API công khai. createSocket(hostname, port) dùng hostname để xác minh certificate; nếu tự kết nối bằng IP cần cấu hình SNI/hostname verification chính xác.

Không dùng utility này thay cho HTTP/API smoke test. TLS thành công chỉ xác minh được một phần đường kết nối.

## 16. Kiểm tra HTTP request thực tế từ Spring AI

Khi DNS/TCP/TLS pass nhưng ChatClient vẫn lỗi, kiểm tra request thực tế ở các lớp:

- Provider base URL và API path.
- HTTP client mà starter sử dụng.
- Credential source và auth header.
- Model/deployment ID.
- Request payload, media type và options.
- Timeout, retry và proxy configuration.
- Provider status code, request ID và response mapping.

Có thể dùng HTTP client instrumentation hoặc provider request ID để chẩn đoán. Không bật wire logging toàn bộ ở production nếu có thể ghi Authorization header, prompt, file URL hoặc dữ liệu người dùng. Nếu cần debug tạm thời, redaction phải được xác minh trước và quyền truy cập log phải giới hạn.

Nếu chỉ một provider bean lỗi trong khi provider khác hoạt động, so sánh endpoint, region, credential scope và network allowlist của từng bean. Đừng kết luận toàn bộ egress bị chặn chỉ từ một integration.

## 17. Timeout và giới hạn thời gian theo từng chặng

Một request AI có thể mất thời gian ở DNS, connect, TLS, chờ response và đọc body/stream. Cần phân biệt:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout.
- Tổng deadline nghiệp vụ.
- Timeout ở gateway, ingress hoặc load balancer.

Nếu gateway timeout ngắn hơn provider timeout, client có thể nhận lỗi dù provider vẫn đang xử lý. Nếu retry bắt đầu trước khi request cũ dừng, có thể phát sinh nhiều request và chi phí. Đặt timeout theo task/model và đảm bảo tổng deadline, retry budget cùng timeout của các lớp được phối hợp.

Streaming cần read/idle timeout phù hợp vì kết nối mở lâu. Không dùng cùng một timeout ngắn cho tác vụ phân loại nhanh và tác vụ tạo nội dung dài nếu yêu cầu khác nhau.

## 18. Connection pooling, keep-alive và tải đồng thời

HTTP client có thể dùng connection pool và keep-alive để giảm chi phí thiết lập kết nối. Khi tải tăng, cần quan sát:

- Số connection đang dùng và đang chờ.
- Pool acquisition timeout.
- Connection reuse và stale connection.
- DNS refresh/TTL behavior.
- Socket timeout và connection eviction.
- Số request đồng thời theo provider/model.

Không tạo HTTP client mới cho từng request nếu integration hỗ trợ client dùng chung. Ngược lại, không chia sẻ một pool không giới hạn giữa các provider có quota/latency khác nhau mà không đo lường. Giới hạn concurrency và bulkhead giúp một provider chậm không làm cạn tài nguyên của các tác vụ khác.

## 19. Kiểm tra từ container và Kubernetes pod

Trong container, kiểm tra:

- Image có công cụ chẩn đoán cần thiết hay không; production image tối giản có thể không có curl, nslookup hoặc openssl.
- DNS /etc/resolv.conf, route và network namespace.
- CA bundle và JDK trust store.
- Environment/proxy variables được runtime cấp.
- NetworkPolicy và egress gateway áp dụng cho pod.
- Secret mount/injection có đúng quyền và giá trị hay không.

Không cài công cụ tùy tiện hoặc thay đổi production container để chẩn đoán nếu policy không cho phép. Dùng ephemeral debug container/job đã được phê duyệt và áp dụng network identity tương đương khi cần.

Nếu dùng Kubernetes, xem xét readiness/liveness probe, Service, EndpointSlice, ingress, NetworkPolicy và DNS service. Một pod có thể resolve service nội bộ nhưng không resolve public/private provider endpoint do DNS forwarding khác nhau.

## 20. Kiểm tra proxy và trust store trong Java runtime

Java application có thể dùng HTTP client có cấu hình proxy và trust store riêng. Những yếu tố cần xác minh:

- JDK/JRE version và TLS protocols được bật.
- javax.net.ssl.trustStore nếu ứng dụng dùng trust store riêng.
- CA certificates trong container image.
- Proxy configuration của HTTP client thực tế.
- Hostname verification và SNI.
- Clock synchronization.

Không in system properties hoặc environment đầy đủ ra log vì có thể chứa credential/proxy password. Khi cần kiểm tra, chỉ log tên cấu hình và trạng thái đã được redacted.

Nếu dùng private CA, phân phối CA certificate qua image/configuration được kiểm soát và quản lý vòng đời certificate. Không tải CA từ URL tùy ý lúc runtime rồi tự tin tưởng nó.

## 21. Phân biệt lỗi mạng và lỗi provider/application

Chuẩn hóa lỗi để dashboard và alert phân biệt được nguyên nhân:

| Nhóm lỗi | Dấu hiệu | Nhóm xử lý |
|---|---|---|
| DNS | Unknown host, resolver timeout | DNS/platform |
| Network route | Connect timeout, no route | Network/platform |
| Firewall/egress | Connection blocked/reset | Network/security |
| TLS | PKIX path, hostname mismatch, handshake | Platform/security |
| Proxy/gateway | Proxy auth, CONNECT denied, gateway 502/504 | Network/platform |
| Authentication | 401/invalid API key | Application/credential owner |
| Authorization | 403/project/region denied | Provider/IAM owner |
| Quota | 429/rate limit | Provider/application capacity |
| Provider service | 5xx/request ID | Provider status/retry policy |
| Application request | 400/schema/model unsupported | Application integration |

Một số exception có thể bọc nhiều nguyên nhân. Ghi root cause đã làm sạch, HTTP status, provider request ID, hostname alias và correlation ID; không ghi secret hoặc payload nhạy cảm.

## 22. Bảo mật khi kiểm tra khả năng truy cập

Diagnostic endpoint và script kiểm tra mạng có thể trở thành công cụ dò mạng nội bộ nếu nhận hostname tùy ý. Hãy:

- Chỉ cho phép kiểm tra hostname/port từ allowlist cấu hình server.
- Không cung cấp endpoint public để proxy request tùy ý.
- Không trả DNS/IP nội bộ cho người dùng không có quyền.
- Không cho phép redirect sang host không tin cậy.
- Không tắt TLS validation.
- Không ghi credential hoặc Authorization header.
- Giới hạn tần suất, timeout và quyền chạy diagnostic.
- Lưu audit record cho thao tác kiểm tra production.

Kiểm tra mạng phải tuân theo quy trình vận hành của tổ chức. Không quét port hoặc dò dải IP ngoài phạm vi được phép.

## 23. Observability cho kết nối provider

Theo dõi metric theo provider/model/region ở mức cardinality hợp lý:

- DNS/connect/TLS failure count.
- HTTP status và normalized error code.
- Connect latency, TLS handshake time, time to first token và total latency.
- Request timeout, retry và circuit breaker state.
- Provider request ID trong trace/log có kiểm soát.
- Pool exhaustion và proxy/gateway errors.
- Success rate theo deployment/region.

Không dùng API key, raw URL chứa token, prompt hoặc user ID làm metric label. Có thể dùng provider alias, model ID đã chuẩn hóa và operation type. Đặt alert cho tỷ lệ lỗi tăng, latency p95/p99, provider unreachable và pool saturation.

## 24. Runbook chẩn đoán theo thứ tự

Khi ứng dụng không gọi được model, đi theo trình tự:

1. Xác nhận lỗi xảy ra ở môi trường nào và từ workload nào.
2. Xác minh provider base URL, hostname, port và model deployment.
3. Kiểm tra DNS từ đúng container/pod.
4. Kiểm tra route, TCP port và egress/firewall.
5. Kiểm tra proxy/egress gateway.
6. Kiểm tra TLS certificate, trust store, SNI và clock.
7. Kiểm tra HTTP endpoint/path và status.
8. Kiểm tra credential, project, region, quota và model permission.
9. Kiểm tra request payload, timeout, retry và response mapping.
10. Ghi nhận provider request ID/correlation ID và chuyển đúng nhóm xử lý.

Mỗi bước nên lưu kết quả pass/fail và timestamp. Nếu DNS fail, chưa cần điều tra structured output. Nếu HTTP 401, không tiếp tục thay đổi firewall khi đường kết nối đã tới endpoint.

## 25. Bài thực hành: xác minh kết nối từ môi trường triển khai

Triển khai một Spring Boot service dùng Spring AI đến provider được phê duyệt:

1. Ghi lại base URL, model ID, port và region trong cấu hình không chứa secret.
2. Lập bảng luồng inbound/outbound và xin allowlist cần thiết.
3. Chạy DNS lookup từ đúng container/pod.
4. Kiểm tra TCP connect đến endpoint port.
5. Xác minh TLS certificate/SNI bằng trust store của runtime.
6. Kiểm tra HTTP status hoặc health endpoint được provider công bố.
7. Chạy một smoke test inference có giới hạn token và không dùng dữ liệu nhạy cảm.
8. Mô phỏng DNS lỗi, egress block, TLS trust failure, 401, 403, 429 và timeout; xác minh error classification.
9. Kiểm tra readiness/liveness không gọi model liên tục.
10. Ghi metric và runbook để nhóm vận hành xác định lớp lỗi.

Bài thực hành hoàn thành khi workload có thể truy cập đúng provider endpoint theo policy, phân biệt được lỗi mạng với lỗi credential/quota/API và có hướng chẩn đoán từ môi trường triển khai thực tế.

## 26. Checklist tự đánh giá

- [ ] Tôi liệt kê được inbound, outbound và internal network flows của ứng dụng.
- [ ] Tôi phân biệt DNS, routing, TCP, TLS, HTTP và provider/application errors.
- [ ] Tôi kiểm tra từ đúng container, pod hoặc VM đang chạy ứng dụng.
- [ ] Tôi xác minh hostname, private DNS, route, NAT và egress allowlist.
- [ ] Tôi kiểm tra TCP port mà không coi đó là bằng chứng API hoạt động.
- [ ] Tôi xác minh certificate, CA trust, hostname và SNI; không tắt TLS validation.
- [ ] Tôi kiểm tra base URL, API path, model ID, region và credential scope.
- [ ] Tôi cấu hình proxy/egress gateway cho HTTP client thực tế.
- [ ] Tôi kiểm soát firewall, security group và Kubernetes NetworkPolicy.
- [ ] Tôi phân biệt liveness, readiness, dependency health và smoke test.
- [ ] Tôi đặt timeout/deadline phù hợp với provider và streaming.
- [ ] Tôi theo dõi connection pool, retry, latency và provider request ID.
- [ ] Tôi bảo vệ diagnostic endpoint, log và secret trong quá trình kiểm tra.
- [ ] Tôi có runbook phân loại và chuyển lỗi đến đúng nhóm xử lý.

Khi hoàn thành checklist, người học có thể xác minh đường kết nối của ứng dụng Spring AI từ môi trường triển khai đến provider, phát hiện lỗi ở đúng lớp mạng hoặc ứng dụng và thiết lập kiểm tra sức khỏe cùng quy trình vận hành an toàn.
