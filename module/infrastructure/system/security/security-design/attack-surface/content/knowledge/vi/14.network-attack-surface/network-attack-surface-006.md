# Proxy: xác định và bảo vệ bề mặt tấn công của hệ thống proxy

Proxy là thành phần trung gian chuyển tiếp lưu lượng giữa client và dịch vụ đích. Proxy có thể kiểm soát định tuyến, xác thực, TLS, lọc request, ghi log, cache, giới hạn tốc độ hoặc áp dụng chính sách truy cập. Vì nhiều request đi qua proxy trước khi đến ứng dụng, proxy thường nằm ở ranh giới tin cậy quan trọng của mạng và API. Một cấu hình sai có thể làm lộ dịch vụ nội bộ, cho phép truy cập vượt quyền, giả mạo địa chỉ client, chuyển tiếp request đến đích không mong muốn hoặc làm sai lệch cách proxy và backend diễn giải cùng một request.

Trong quản lý **network attack surface**, proxy cần được xem là một tài sản có quyền định tuyến và quan sát lưu lượng. Cần biết proxy nào đang hoạt động, nó nhận kết nối từ đâu, được phép chuyển tiếp đến đâu, những header nào nó thêm hoặc tin cậy, TLS kết thúc ở vị trí nào, backend có thể bị truy cập trực tiếp hay không và mặt phẳng quản trị được bảo vệ ra sao. Mục tiêu là giới hạn đường đi của request, bảo đảm các lớp mạng thống nhất cách hiểu giao thức và giữ ranh giới tin cậy rõ ràng từ client đến dịch vụ đích.

## 1. Proxy là gì và hoạt động ở đâu?

Proxy là một điểm trung gian nhận kết nối hoặc request, áp dụng chính sách rồi chuyển tiếp đến một đích khác. Tùy vị trí và mục đích, proxy có thể hoạt động ở tầng mạng/vận chuyển hoặc hiểu giao thức ứng dụng.

| Loại proxy | Vị trí và mục đích | Rủi ro cần quan tâm |
|---|---|---|
| **Forward proxy** | Đại diện client để truy cập Internet hoặc mạng khác | Open proxy, lạm dụng CONNECT, rò rỉ danh tính, kiểm soát egress và xác thực người dùng |
| **Reverse proxy** | Đứng trước một hoặc nhiều server, nhận request từ client rồi chuyển vào backend | Sai định tuyến, giả mạo forwarded headers, origin bypass, request smuggling và cache poisoning |
| **Load balancer L4** | Chuyển kết nối dựa trên thông tin tầng vận chuyển như IP/port | Phân đoạn mạng, health check, source address và đường truy cập trực tiếp |
| **Load balancer L7** | Phân phối HTTP/gRPC theo host, path, header hoặc nội dung giao thức | Parsing request, routing rule, header trust và giới hạn request |
| **SOCKS proxy** | Chuyển tiếp kết nối TCP/UDP theo cơ chế SOCKS | Quyền kết nối đến đích, DNS resolution, xác thực và open relay |
| **Transparent/intercepting proxy** | Chặn hoặc chuyển hướng lưu lượng mà client có thể không cấu hình proxy trực tiếp | Phạm vi chặn, tính minh bạch, TLS inspection, quyền riêng tư và bypass |
| **Service mesh sidecar/egress proxy** | Proxy giữa workload hoặc từ workload ra ngoài | Workload identity, mTLS, policy drift, quyền sidecar và đường egress |
| **API gateway** | Reverse proxy chuyên cho API, thường bổ sung auth, quota và policy | Sai lệch policy giữa gateway và backend, token/header forwarding và quyền route |

Một sản phẩm có thể đồng thời là reverse proxy, load balancer và API gateway. Khi kiểm kê, hãy ghi chức năng thực tế, vị trí mạng và quyền của nó thay vì chỉ dựa vào tên sản phẩm.

### 1.1. Proxy tầng 4 và tầng 7

Proxy tầng 4 (L4) thường chuyển tiếp kết nối TCP/UDP mà không phân tích đầy đủ nội dung HTTP. Proxy tầng 7 (L7) hiểu giao thức ứng dụng, có thể đọc hostname, path, method, header và một phần body để định tuyến hoặc áp dụng policy.

L7 proxy cung cấp khả năng kiểm soát chi tiết hơn nhưng cũng tạo thêm parser và logic xử lý. Nếu frontend proxy và backend dùng parser hoặc quy tắc khác nhau, request có thể được hiểu khác nhau. L4 proxy ít thao tác nội dung HTTP hơn nhưng vẫn cần kiểm soát cổng, nguồn, đích, TLS passthrough và quyền truy cập mạng.

## 2. Luồng request và ranh giới tin cậy

Một kiến trúc reverse proxy phổ biến:

```mermaid
flowchart LR
    Client["Browser / API client"] --> Edge["Internet-facing reverse proxy"]
    Edge --> Gateway["Internal gateway / load balancer"]
    Gateway --> App["Application service"]
    App --> Data["Database / internal services"]
    Edge --> Logs["Central logs and metrics"]
    Gateway --> Logs
    App --> Logs
    Admin["Restricted admin network"] --> Control["Proxy management plane"]
    Control --> Edge
```

Luồng này có nhiều ranh giới:

- Client bên ngoài đến proxy biên: dữ liệu và header do client kiểm soát phải được coi là không tin cậy.
- Proxy biên đến gateway nội bộ: chỉ chấp nhận kết nối từ nguồn được cho phép và xác minh header do proxy biên tạo.
- Gateway đến backend: backend cần biết proxy nào được phép gọi và không nên mở cổng công khai ngoài thiết kế.
- Proxy đến dịch vụ đích: định tuyến phải dựa trên cấu hình được kiểm soát, không dựa vào URL tùy ý từ request.
- Admin network đến management plane: cấu hình, chứng thư và secret proxy cần được bảo vệ riêng với data plane.
- Proxy đến hệ thống log/metrics: telemetry không được làm lộ credential hoặc payload nhạy cảm.

Không mặc nhiên tin request chỉ vì nó đến từ địa chỉ private hoặc một subnet nội bộ. Một workload bị xâm phạm có thể gửi request từ mạng nội bộ. Cần kết hợp network policy với workload identity, xác thực dịch vụ và authorization ở backend.

## 3. Kiểm kê proxy trong network attack surface

Proxy có thể được triển khai trong cloud load balancer, Kubernetes ingress, service mesh, máy ảo, appliance mạng, CDN, hệ điều hành client hoặc cấu hình trình duyệt. Một danh sách chỉ lấy từ repository có thể bỏ sót proxy được tạo trực tiếp trong cloud console hoặc cấu hình nhà cung cấp.

### 3.1. Nguồn phát hiện

- Cloud inventory: load balancer, application gateway, API gateway, NAT gateway, private link và managed proxy.
- DNS và certificate inventory: hostname, CNAME, certificate, SNI và endpoint public/private.
- Kubernetes và service mesh: ingress controller, gateway, sidecar, egress gateway và policy.
- IaC và deployment: listener, route, upstream, health check, TLS profile và network rule.
- Hệ thống vận hành: proxy config, service unit, container image, package version và admin endpoint.
- Repository và ứng dụng: proxy URL, `HTTP_PROXY`/`HTTPS_PROXY`, `NO_PROXY`, PAC URL và client library.
- Log/metrics: nguồn request, upstream, status code, latency, byte count và lỗi handshake.
- Tài liệu mạng: zone, subnet, trust boundary, data flow và owner.

### 3.2. Trường inventory cần lưu

| Trường | Nội dung |
|---|---|
| Proxy ID | Định danh tài sản duy nhất |
| Proxy type | Forward, reverse, L4/L7, SOCKS, transparent, mesh hoặc gateway |
| Owner | Nhóm vận hành và người chịu trách nhiệm |
| Environment | Production, staging, development hoặc môi trường khác |
| Listener | IP/hostname, port, protocol và interface bind |
| Exposure | Public, private, partner-only hoặc restricted network |
| Client/source scope | Những mạng, workload hoặc danh tính được phép kết nối |
| Upstream/destination | Backend, hostname, port và loại dịch vụ được phép |
| Routing policy | Host/path/method/port rule và thứ tự ưu tiên |
| Header policy | Header được xóa, thêm, giữ hoặc tin cậy |
| TLS | Termination point, certificate, SNI, mTLS và upstream verification |
| Authentication/authorization | Cách xác thực client, quản trị viên và workload |
| Network controls | Firewall, security group, ACL, egress và direct-origin restriction |
| Cache | Cache key, TTL, private response policy và purge process |
| Parser/runtime | Phiên bản proxy, HTTP protocol và cấu hình giới hạn |
| Management plane | Admin endpoint, control API, RBAC và audit |
| Telemetry | Log, metric, alert và retention |
| Evidence | IaC, config reference, test result và ngày xác minh |

Không ghi private key, token hoặc credential proxy trực tiếp vào inventory. Dùng key ID, certificate fingerprint hoặc secret manager reference.

## 4. Forwarded headers và danh tính địa chỉ client

Reverse proxy thường kết thúc kết nối client rồi mở một kết nối mới đến backend. Backend nhìn thấy địa chỉ của proxy thay vì địa chỉ client ban đầu. Để truyền thông tin nguồn, proxy có thể thêm các header như:

- `Forwarded` theo chuẩn HTTP.
- `X-Forwarded-For` để biểu diễn địa chỉ client/proxy trong chuỗi.
- `X-Forwarded-Proto` để chỉ scheme gốc, ví dụ HTTP hoặc HTTPS.
- `X-Forwarded-Host` để chỉ host được client yêu cầu.
- `X-Forwarded-Port` để biểu diễn port gốc.
- Header riêng do nhà cung cấp hoặc kiến trúc quy định.

Các header này không tự được xác thực bằng HTTP. Client có thể gửi header cùng tên nếu proxy không xóa hoặc ghi đè. Nếu backend tin trực tiếp giá trị do request bên ngoài cung cấp, tác nhân có thể giả mạo IP, scheme hoặc host mà ứng dụng dùng cho quyết định bảo mật.

### 4.1. Xác định proxy nào được tin cậy

Trước khi tin forwarded headers, phải xác định topology và danh sách proxy được phép tạo hoặc chuyển tiếp chúng. Một quy trình thường dùng:

1. Proxy đầu tiên nhận kết nối từ Internet xóa các forwarded header đến từ client, sau đó tự ghi thông tin quan sát được.
2. Proxy tiếp theo chỉ nhận kết nối từ proxy trước theo network policy và bổ sung thông tin theo quy ước thống nhất.
3. Backend chỉ tin header từ proxy hoặc subnet đã cấu hình rõ ràng; request đi trực tiếp từ nguồn không tin cậy không được phép tự khai báo danh tính proxy.
4. Ứng dụng parse chuỗi theo số hop và trust list thực tế, không chọn một phần tử theo giả định chung.

Không có quy tắc “luôn lấy phần tử đầu tiên” hoặc “luôn lấy phần tử cuối cùng” đúng cho mọi kiến trúc. Ý nghĩa phụ thuộc cách từng proxy ghi/append header và số hop tin cậy. Hãy cấu hình theo topology đã xác minh và kiểm thử khi thêm/bớt một proxy.

### 4.2. Forwarded header không phải cơ chế xác thực

Không dùng `X-Forwarded-For` làm bằng chứng duy nhất cho đăng nhập, quyền quản trị hoặc allowlist bảo mật nếu request có thể đến từ đường không tin cậy. IP có thể thay đổi do NAT, VPN, mobile network hoặc proxy trung gian; nhiều người dùng có thể chung một IP. Dùng IP như một tín hiệu policy bổ sung, kết hợp xác thực và authorization ở tầng ứng dụng.

### 4.3. Scheme và host gốc

Nếu TLS kết thúc ở edge proxy, backend có thể nhận HTTP nội bộ. Ứng dụng cần biết request gốc là HTTPS để tạo redirect, cookie và absolute URL đúng. Chỉ tin `X-Forwarded-Proto` hoặc `Forwarded: proto=` từ proxy đã được xác thực. Không cho client tự đặt header này để khiến ứng dụng bỏ qua secure-cookie policy hoặc tạo URL không an toàn.

Tương tự, không xây dựng password-reset link, callback URL hoặc absolute redirect từ `Host`/`X-Forwarded-Host` tùy ý. Dùng canonical host được cấu hình và kiểm tra host theo allowlist.

## 5. Host header, routing và upstream selection

Reverse proxy thường chọn backend theo hostname, path, method hoặc listener. Các giá trị định tuyến có thể ảnh hưởng đến tenant, ứng dụng hoặc vùng dữ liệu được truy cập. Nếu rule quá rộng hoặc dùng header do client kiểm soát mà không xác thực, proxy có thể chuyển request đến virtual host hoặc upstream ngoài dự kiến.

Kiểm soát cần có:

- Dùng danh sách hostname hợp lệ cho từng listener; từ chối host không được nhận diện.
- Phân biệt SNI trong TLS handshake với HTTP `Host`/`:authority`; xác minh mối quan hệ theo cấu hình domain.
- Không tạo upstream từ URL hoặc hostname tùy ý trong query/body/header.
- Dùng route tĩnh hoặc service registry được kiểm soát; giới hạn scheme, port và hostname.
- Tránh wildcard route rộng nếu không cần; xác định default virtual host an toàn.
- Kiểm tra thứ tự ưu tiên giữa exact match, wildcard, path prefix và fallback route.
- Không để route quản trị hoặc health endpoint được công bố qua listener public ngoài ý muốn.
- Kiểm thử hostname lạ, host trùng, port bất thường và host/SNI mismatch trong staging.

Nếu proxy hỗ trợ dynamic upstream hoặc plugin, cần bảo vệ control API và nguồn cấu hình. Một người có quyền sửa route có thể thay đổi nơi dữ liệu nhạy cảm được gửi đến.

## 6. Open proxy và kiểm soát CONNECT

Forward proxy được thiết kế để chuyển tiếp lưu lượng từ client đến đích. Nếu proxy cho phép mọi client kết nối và chuyển tiếp đến mọi hostname/port, nó có thể trở thành **open proxy**. Kẻ xấu có thể dùng proxy để ẩn nguồn, truy cập đích không được phép, tiêu thụ băng thông hoặc lợi dụng uy tín IP của tổ chức.

Với HTTP CONNECT, client yêu cầu proxy tạo tunnel TCP đến một host/port. Nếu proxy cho phép CONNECT đến mọi đích, mọi port hoặc cả dịch vụ nội bộ, nó có thể trở thành đường truy cập vòng qua firewall.

Các kiểm soát:

- Yêu cầu xác thực client hoặc workload trước khi cấp quyền proxy.
- Chỉ cho phép nhóm user, thiết bị hoặc workload đã được quản lý.
- Allowlist destination hostname, port và protocol theo mục đích nghiệp vụ.
- Chặn loopback, link-local, metadata endpoint và mạng private trừ khi có nhu cầu nội bộ đã phê duyệt.
- Nếu cần truy cập mạng private, giới hạn theo subnet, service identity và port cụ thể.
- Không cho CONNECT đến port quản trị hoặc dịch vụ nhạy cảm theo mặc định.
- Áp dụng rate limit, connection limit, timeout và quota băng thông.
- Ghi nhận client identity, destination, port, byte count và lý do từ chối ở mức an toàn.
- Không để proxy listener bind trên interface public nếu chỉ dùng nội bộ.

Không coi một allowlist domain dạng chuỗi đơn giản là đủ nếu cần chống DNS rebinding hoặc redirect. Proxy cần xác minh địa chỉ IP đích sau DNS resolution theo policy, xử lý redirect có kiểm soát và tránh để client đổi đích sau khi policy đã được kiểm tra.

## 7. Proxy và SSRF/egress control

Ứng dụng có thể dùng forward proxy để gọi dịch vụ bên ngoài. Nếu một endpoint nhận URL từ người dùng rồi yêu cầu backend truy cập URL đó qua proxy, proxy trở thành một điểm thực thi của luồng SSRF (Server-Side Request Forgery).

Ví dụ nghiệp vụ: người dùng nhập URL để import ảnh hoặc webhook callback; backend dùng HTTP client đã cấu hình proxy để tải URL. Nếu không giới hạn, request có thể hướng đến dịch vụ nội bộ, loopback, metadata service hoặc địa chỉ ngoài phạm vi.

Thiết kế an toàn:

- Xác định các dịch vụ thực sự cần outbound network và destination được phép.
- Dùng egress proxy/gateway với allowlist hostname, port và protocol theo workload.
- Parse URL bằng thư viện chuẩn; chỉ cho phép scheme cần thiết.
- Resolve DNS và kiểm tra tất cả địa chỉ IP trả về theo policy; xử lý CNAME, IPv4/IPv6 và DNS rebinding.
- Từ chối địa chỉ loopback, link-local, multicast, unspecified và private ranges nếu không nằm trong ngoại lệ được phê duyệt.
- Nếu cần gọi service nội bộ, dùng route/service identity cụ thể thay vì cho phép toàn bộ private address space.
- Kiểm tra lại đích sau redirect; giới hạn số redirect và không chuyển credential sang host khác.
- Đặt timeout, response size limit và giới hạn số kết nối.
- Tách quyền egress theo workload; không dùng một proxy credential chung cho mọi ứng dụng.

Proxy egress policy cần nhất quán với firewall và cloud network policy. Nếu ứng dụng có thể bỏ qua proxy và kết nối trực tiếp ra Internet, policy proxy không phải ranh giới cưỡng chế duy nhất. Hãy dùng firewall/security group/route policy để chỉ cho phép egress qua đường được quản lý khi kiến trúc yêu cầu.

## 8. TLS termination và bảo vệ kết nối upstream

Reverse proxy có thể kết thúc TLS từ client rồi chuyển request đến backend qua HTTP hoặc HTTPS. TLS termination giúp quản lý chứng thư tập trung, nhưng tạo thêm một đoạn mạng giữa proxy và backend cần được bảo vệ.

### 8.1. Client-to-proxy

- Dùng TLS phiên bản và cipher suite được nền tảng hỗ trợ an toàn.
- Quản lý chứng thư, private key, gia hạn và thu hồi.
- Bật HTTPS redirect và HSTS cho domain phù hợp sau khi xác minh toàn bộ subdomain/đường truy cập.
- Không dùng chứng thư mặc định hoặc self-signed không được tin cậy trên listener public.
- Kiểm soát SNI, hostname và certificate selection.
- Hạn chế TLS protocol cũ theo chính sách tương thích.

### 8.2. Proxy-to-upstream

Nếu proxy chuyển tiếp qua HTTPS, phải xác minh certificate chain và hostname của upstream. Không tắt certificate verification chỉ để khắc phục lỗi handshake. Dùng CA nội bộ được quản lý hoặc service identity phù hợp khi backend dùng chứng thư nội bộ.

Với dịch vụ nhạy cảm, cân nhắc mTLS để backend xác thực proxy/workload, đồng thời proxy xác minh danh tính backend. Certificate rotation và mapping danh tính cần được tự động hóa, có audit và thời gian chuyển tiếp hợp lý.

Nếu proxy chuyển tiếp qua HTTP nội bộ, phải đánh giá nguy cơ nghe lén/chỉnh sửa trên mạng giữa hai điểm. Dùng segmentation, private link hoặc tunnel được bảo vệ khi cần. “Cùng VPC” hoặc “cùng cluster” không tự bảo đảm mọi workload đều đáng tin.

## 9. Request smuggling và khác biệt parser

HTTP request smuggling có thể xảy ra khi hai thành phần trên cùng đường request, chẳng hạn reverse proxy và backend, diễn giải ranh giới message không giống nhau. Một bên có thể coi request kết thúc ở vị trí này trong khi bên kia coi body hoặc header còn tiếp tục. Điều này có thể làm request bị ghép, tách hoặc chuyển sang người dùng/route khác ngoài dự kiến.

Những vùng cần review:

- Cách xử lý `Content-Length` và `Transfer-Encoding`.
- Header framing trùng lặp hoặc mâu thuẫn.
- Whitespace, line ending, header name casing và giá trị header không chuẩn.
- Chuyển đổi giữa HTTP/2 và HTTP/1.1 tại proxy.
- Request body streaming, chunked encoding và connection reuse.
- Parser behavior giữa CDN, WAF, proxy, gateway và backend.
- Phiên bản proxy/server và bản vá cho các vấn đề parser đã công bố.

Biện pháp phòng thủ:

- Dùng phiên bản proxy/backend được hỗ trợ và cập nhật bản vá.
- Từ chối request có framing mơ hồ, header trùng hoặc tổ hợp không hợp lệ theo chuẩn.
- Chuẩn hóa hoặc loại bỏ header hop-by-hop đúng quy tắc khi chuyển tiếp.
- Bảo đảm frontend và backend thống nhất cách xác định độ dài message.
- Kiểm soát chuyển đổi HTTP/2 ↔ HTTP/1.1 và không để các lớp parse theo quy tắc khác nhau.
- Tránh tái sử dụng connection khi parser state có thể bị nhiễm bởi request lỗi.
- Kiểm thử bằng bộ test protocol an toàn trong staging, quan sát request count và boundary ở cả proxy lẫn backend.

Không nên cố “sửa” một request mơ hồ bằng cách tự chọn một trong các cách diễn giải nếu lớp sau có thể chọn cách khác. Từ chối request không hợp lệ là lựa chọn an toàn hơn.

## 10. Proxy cache và cache poisoning

Reverse proxy hoặc CDN có thể cache response để giảm tải và tăng tốc. Nếu cache key không bao gồm các yếu tố làm thay đổi response, hoặc cache nhầm response cá nhân hóa, người dùng có thể nhận dữ liệu không thuộc họ. Cache poisoning có thể xảy ra khi attacker kiểm soát một phần request ảnh hưởng đến response nhưng phần đó không được đưa vào cache key hoặc bị proxy/backend xử lý khác nhau.

Các điểm cần kiểm tra:

- Cache key có bao gồm hostname, path, query và các header liên quan theo hợp đồng không?
- `Vary` có phản ánh đúng các header làm thay đổi representation không?
- Response có `Authorization`, session cookie hoặc dữ liệu cá nhân có bị cache public không?
- Proxy có tôn trọng `Cache-Control: private`, `no-store` và policy của ứng dụng không?
- Header do client kiểm soát như `X-Forwarded-Host` có ảnh hưởng đến nội dung được cache không?
- Cache có phân biệt tenant, locale, content negotiation và identity khi cần không?
- Quy trình purge/invalidation có hoạt động khi quyền hoặc nội dung thay đổi không?

Không cache response riêng tư hoặc có xác thực trừ khi cache được thiết kế rõ ràng để phân tách theo danh tính và policy. `Vary: Cookie` không tự động là giải pháp tốt cho mọi ứng dụng; cần đánh giá cache key, kích thước, hiệu năng và khả năng rò rỉ.

## 11. Xóa header hop-by-hop và kiểm soát header chuyển tiếp

HTTP có các header hop-by-hop chỉ áp dụng cho một kết nối cụ thể. Proxy phải xử lý đúng các header này khi chuyển tiếp thay vì chuyển nguyên trạng một cách mù quáng. Một số header liên quan gồm `Connection`, `Keep-Alive`, `Proxy-Authenticate`, `Proxy-Authorization`, `TE`, `Trailer`, `Transfer-Encoding` và `Upgrade` theo quy tắc HTTP tương ứng.

Các nguyên tắc:

- Dùng proxy/server đã triển khai đúng quy tắc HTTP và cập nhật bản vá.
- Không forward `Proxy-Authorization` đến origin trừ khi có thiết kế riêng được xác minh.
- Loại bỏ header nội bộ do client tự gửi trước khi proxy đặt giá trị tin cậy.
- Xác định rõ header nào được giữ, xóa, thêm hoặc chuẩn hóa.
- Với WebSocket hoặc protocol upgrade, chỉ cho phép route và origin cần thiết.
- Kiểm soát kích thước header và số lượng header để tránh tiêu thụ tài nguyên.
- Tránh có nhiều lớp tự động thêm cùng header bảo mật hoặc định danh với giá trị mâu thuẫn.

Không xóa tùy tiện mọi header. Cần dựa vào hợp đồng giao thức, chức năng ứng dụng và cấu hình proxy cụ thể; sau thay đổi phải kiểm tra cả request hợp lệ và hành vi bảo mật.

## 12. Authentication, authorization và quản trị proxy

Proxy thường có hai mặt phẳng khác nhau:

- **Data plane:** listener nhận và chuyển tiếp lưu lượng người dùng/dịch vụ.
- **Management/control plane:** API hoặc giao diện quản trị cấu hình listener, route, certificate, ACL, plugin và policy.

Management plane có thể thay đổi toàn bộ đường đi của lưu lượng và thường có quyền cao. Không công bố nó trên Internet nếu không có yêu cầu và kiểm soát đặc biệt.

Các kiểm soát:

- Chỉ cho phép admin network, VPN hoặc identity-aware access vào management plane.
- Dùng MFA và RBAC; tách quyền xem cấu hình, sửa route, quản lý certificate và quản trị hệ thống.
- Dùng danh tính workload riêng cho proxy khi gọi control API hoặc service registry.
- Bảo vệ credential và private key trong secret manager/HSM phù hợp.
- Ghi audit cho thay đổi route, ACL, listener, upstream, certificate và plugin.
- Có review/approval cho thay đổi ảnh hưởng public exposure hoặc egress.
- Tắt dashboard, debug endpoint, admin port và sample config không cần thiết.
- Bảo vệ health/metrics endpoint; chỉ expose thông tin tối thiểu cho hệ thống giám sát được phép.

Không dùng chung tài khoản quản trị cho nhiều người hoặc nhiều môi trường. Cần có quy trình khôi phục và break-glass được kiểm soát, ghi nhận và rà soát sau sử dụng.

## 13. Bypass proxy và bảo vệ origin

Nếu backend có thể được truy cập trực tiếp từ Internet hoặc từ mạng không thuộc trust boundary, attacker có thể bỏ qua xác thực, rate limit, WAF, header normalization hoặc logging tại proxy. Điều này làm mất hiệu lực của các kiểm soát tập trung.

Để giảm bypass:

- Chỉ bind backend trên private interface hoặc subnet được phép khi kiến trúc hỗ trợ.
- Dùng firewall/security group/network policy chỉ cho phép proxy/gateway đã định danh kết nối đến origin.
- Không công bố DNS public cho backend nội bộ nếu không cần.
- Nếu có public origin do yêu cầu nền tảng, dùng origin authentication/mTLS hoặc cơ chế tương đương và giới hạn nguồn.
- Kiểm tra IPv4 và IPv6; không để IPv6 listener mở khi chỉ kiểm soát IPv4.
- Rà soát port phụ, debug server, alternate hostname và endpoint cũ.
- Kiểm thử truy cập trực tiếp bằng nguồn được phép trong staging và xác nhận bị chặn.

Backend vẫn cần xác thực và authorization. Proxy không phải nơi duy nhất thực thi quyền, vì có thể tồn tại đường nội bộ, job hoặc service-to-service không đi qua cùng listener.

## 14. Proxy protocol và thông tin nguồn ở tầng vận chuyển

Một số load balancer dùng PROXY protocol để truyền địa chỉ nguồn/đích ban đầu đến backend. Đây là metadata ở tầng kết nối, không phải HTTP header. Backend chỉ được bật PROXY protocol trên listener nhận kết nối từ proxy/load balancer tin cậy.

Nếu backend chấp nhận PROXY protocol từ mọi nguồn, client có thể giả mạo metadata nguồn. Nếu proxy gửi PROXY protocol nhưng backend không được cấu hình đúng, request có thể lỗi hoặc bị diễn giải sai. Cần:

- Giới hạn network source có thể kết nối đến listener PROXY protocol.
- Chỉ bật trên listener riêng có topology rõ ràng.
- Không trộn kết nối có/không có PROXY protocol trên cùng listener nếu server không hỗ trợ an toàn.
- Kiểm tra phiên bản và parser của protocol.
- Ghi rõ proxy nào tạo metadata và backend nào được phép tin.

Không coi địa chỉ được truyền trong PROXY protocol là danh tính người dùng. Nó chỉ là thông tin kết nối do proxy tin cậy cung cấp.

## 15. DNS, service discovery và thay đổi upstream

Proxy có thể định tuyến đến upstream theo DNS, service registry hoặc cấu hình tĩnh. Nếu DNS hoặc registry bị thay đổi trái phép, request có thể bị gửi đến server ngoài dự kiến. Với egress proxy, DNS resolution còn liên quan đến SSRF và DNS rebinding.

Kiểm soát cần có:

- Dùng DNS resolver và service registry được quản lý; giới hạn quyền ghi record và service endpoint.
- Xác minh hostname, certificate và danh tính upstream khi kết nối TLS.
- Kiểm tra địa chỉ IPv4/IPv6 sau resolution theo policy mạng.
- Có TTL/cache policy rõ ràng, tránh giữ endpoint đã bị thu hồi quá lâu.
- Không cho request client tự định nghĩa DNS name của upstream nếu không có chức năng được kiểm soát.
- Theo dõi thay đổi endpoint, certificate, CNAME và route.
- Có cơ chế rollback khi service discovery trả kết quả sai.

DNS allowlist chỉ theo hostname có thể chưa đủ nếu hostname được resolve sang IP không được phép. Ngược lại, pin IP cứng có thể làm hỏng dịch vụ có hạ tầng thay đổi. Cần kết hợp domain policy, TLS identity và network policy.

## 16. Logging, monitoring và phát hiện bất thường

Proxy là điểm quan sát hữu ích vì có thể ghi nhận nguồn kết nối, route, upstream, status code và thời gian xử lý. Tuy nhiên, proxy cũng có thể nhìn thấy cookie, Authorization header, query string, body hoặc thông tin cá nhân. Logging cần được thiết kế để phục vụ điều tra mà không tạo thêm nơi rò rỉ.

Metadata thường hữu ích:

- Proxy ID, listener, route ID và môi trường.
- Thời điểm, protocol, method, hostname đã chuẩn hóa và upstream ID.
- Client identity hoặc workload identity đã xác thực.
- Source IP đã xác định theo trust chain, không phải header tùy ý.
- Status code, latency, bytes in/out, timeout và retry.
- TLS version, certificate/key ID và kết quả xác minh upstream.
- Kết quả auth, ACL, rate limit, egress policy và lý do từ chối.
- Request ID/correlation ID đã được tạo hoặc xác minh theo policy.
- Thay đổi cấu hình, người thực hiện, phê duyệt và kết quả deploy.

Không ghi mặc định `Authorization`, `Proxy-Authorization`, cookie, API key, session token, private key hoặc body nhạy cảm. Redact query parameter có thể chứa secret. Giới hạn quyền truy cập log, retention, export và chia sẻ với nhà cung cấp.

Các tín hiệu cảnh báo:

- Một client bắt đầu kết nối đến nhiều port/host không thuộc baseline.
- CONNECT đến destination/port không được phép.
- Tăng request bị từ chối do ACL, auth hoặc egress policy.
- Backend nhận request trực tiếp ngoài proxy path.
- Forwarded header hoặc host/SNI không nhất quán.
- Tăng lỗi parser, request framing hoặc upstream reset.
- TLS certificate verification thất bại hoặc certificate sắp hết hạn.
- Route, listener, ACL hoặc upstream thay đổi ngoài cửa sổ triển khai.
- Cache hit/miss hoặc response size thay đổi bất thường.
- Management endpoint được truy cập từ nguồn lạ.

Một tín hiệu riêng lẻ chưa đủ kết luận xâm nhập. Kết hợp request ID, route, client identity, thay đổi cấu hình và log backend để dựng lại đường đi.

## 17. Quy trình review proxy có kiểm soát

Một đợt review nên đi từ listener đến backend và management plane:

1. **Chốt phạm vi:** xác định proxy, listener, hostname, môi trường, upstream và mạng được phép rà soát.
2. **Thu thập cấu hình:** lấy IaC, route, ACL, listener, protocol, TLS, cache, egress và management settings từ nguồn chính thức.
3. **Vẽ trust boundary:** mô tả client, edge, gateway, backend, admin plane và log pipeline.
4. **Kiểm tra exposure:** xác minh port/interface, public/private, IPv4/IPv6, DNS và origin bypass.
5. **Kiểm tra header:** xác minh incoming header bị loại bỏ/ghi đè, proxy chain và cách backend xác định client/scheme/host.
6. **Kiểm tra routing:** host/SNI, path, method, upstream, default route, CONNECT và redirect.
7. **Kiểm tra protocol:** phiên bản HTTP, framing, header normalization, upgrade và parser consistency.
8. **Kiểm tra TLS:** client-to-proxy, proxy-to-upstream, certificate verification, mTLS và rotation.
9. **Kiểm tra cache/egress:** cache key, private response, destination allowlist, DNS resolution và redirect.
10. **Kiểm tra quản trị:** MFA, RBAC, admin exposure, audit, secret và change approval.
11. **Kiểm tra telemetry:** log redaction, alert, retention và khả năng liên kết request với backend.
12. **Khắc phục và xác minh:** sửa policy/config, kiểm thử hợp lệ và bị từ chối trong staging, cập nhật inventory.

Chỉ thực hiện active testing trên proxy và backend thuộc phạm vi đã được cho phép. Dùng hostname, certificate và service giả trong staging. Không gửi lưu lượng kiểm thử gây tải lớn, không thử truy cập mạng bên thứ ba và không thay đổi route production nếu chưa có phê duyệt.

## 18. Ví dụ: reverse proxy cho ứng dụng nhiều tenant

Một ứng dụng dùng reverse proxy public để nhận HTTPS, định tuyến theo hostname đến backend và thêm `X-Forwarded-For`, `X-Forwarded-Proto` để ứng dụng biết thông tin kết nối gốc.

Review xác định ba rủi ro: proxy giữ nguyên forwarded header do client gửi, backend có thể truy cập trực tiếp qua một public listener cũ và route fallback chuyển host không nhận diện đến ứng dụng mặc định. Ngoài ra, backend tạo absolute URL từ `X-Forwarded-Host` mà không kiểm tra canonical host.

Thiết kế cải thiện:

- Proxy biên xóa forwarded headers do client cung cấp và tạo lại giá trị từ kết nối quan sát được.
- Backend chỉ chấp nhận kết nối từ proxy/gateway được phép; direct origin bị chặn ở firewall/security group.
- Backend chỉ tin forwarded metadata từ proxy trong trust list và parse theo số hop đã cấu hình.
- Hostname được kiểm tra bằng allowlist; host lạ bị từ chối thay vì chuyển đến default app.
- SNI và HTTP authority được kiểm tra theo cấu hình domain.
- Absolute URL dùng canonical host cấu hình, không lấy trực tiếp từ request header.
- TLS giữa proxy và backend được xác minh; với dịch vụ nhạy cảm dùng mTLS.
- Management plane chỉ truy cập từ admin network, có MFA, RBAC và audit.
- Log ghi proxy ID, route, upstream, request ID và kết quả policy; không ghi cookie hoặc Authorization.

Kết quả là backend có một đường vào được kiểm soát, thông tin client được lấy từ trust chain xác định và host không hợp lệ không thể chọn route tùy ý. Ứng dụng vẫn thực hiện authorization theo user/tenant ở backend vì proxy không thể thay thế quyền nghiệp vụ.

## 19. Checklist kiểm thử

Thực hiện trong staging hoặc môi trường được phép:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Request từ client gửi sẵn `X-Forwarded-For` giả | Proxy biên loại bỏ/ghi đè; backend chỉ tin trust chain |
| Request đi trực tiếp đến origin | Bị chặn hoặc yêu cầu cơ chế origin authentication được phê duyệt |
| Hostname không được cấu hình | Bị từ chối, không rơi vào ứng dụng mặc định ngoài ý muốn |
| Host/SNI không khớp theo policy | Bị từ chối hoặc xử lý theo quy tắc domain rõ ràng |
| `X-Forwarded-Proto` do client tự đặt | Không làm thay đổi secure scheme mà backend tin cậy |
| CONNECT đến port/destination ngoài allowlist | Bị từ chối và ghi nhận an toàn |
| Proxy listener nội bộ được gọi từ mạng không tin cậy | Bị chặn theo ACL/firewall |
| URL egress resolve đến IP không được phép | Bị từ chối sau DNS resolution |
| Redirect sang destination không được phép | Không tiếp tục hoặc không chuyển credential sang host khác |
| Upstream TLS certificate sai/không tin cậy | Proxy từ chối kết nối; không tắt xác minh để fallback |
| Request framing/header mơ hồ | Bị từ chối nhất quán trước khi chuyển đến backend |
| Response riêng tư qua cache | Không được cache public hoặc phân phối chéo tenant |
| Management plane từ mạng public | Không thể truy cập theo policy |
| Proxy log/trace | Không chứa token, cookie hoặc credential nhạy cảm |
| IPv6 và port phụ | Có policy tương đương với đường IPv4 chính |

Lưu cấu hình đã redacted, request ID, response code, route, thời điểm và kết quả. Không đưa secret hoặc payload thật vào bằng chứng. Kiểm tra cả đường đi hợp lệ để bảo đảm policy không làm gián đoạn dịch vụ cần thiết.

## 20. Sai lầm thường gặp

- **Tin mọi forwarded header:** client có thể tự gửi header giả nếu proxy không xóa/ghi đè.
- **Lấy phần tử đầu tiên/cuối cùng của X-Forwarded-For theo thói quen:** không xét trust chain và cách từng proxy append.
- **Dùng IP làm danh tính người dùng:** NAT, VPN và proxy khiến IP không phải bằng chứng xác thực.
- **Xây dựng URL từ Host header:** có thể tạo link hoặc redirect đến host do caller kiểm soát.
- **Cho client chọn upstream:** biến reverse proxy thành đường SSRF hoặc truy cập nội bộ.
- **Mở CONNECT đến mọi port:** tạo open proxy và đường vòng qua firewall.
- **Chỉ allowlist hostname mà không kiểm tra DNS/redirect:** bỏ sót DNS rebinding và địa chỉ IP không được phép.
- **Tắt TLS certificate verification:** làm mất xác minh danh tính upstream.
- **Cho backend truy cập trực tiếp:** bỏ qua WAF, auth, rate limit và header normalization ở proxy.
- **Cho rằng mạng nội bộ luôn đáng tin:** workload nội bộ vẫn có thể bị xâm phạm.
- **Bỏ qua HTTP parser mismatch:** proxy và backend có thể hiểu ranh giới request khác nhau.
- **Cache response có xác thực thiếu phân tách:** có thể làm lộ dữ liệu giữa user hoặc tenant.
- **Mở management plane công khai:** cho phép thay đổi route, certificate và ACL từ nguồn không được kiểm soát.
- **Ghi credential vào access log:** tạo thêm nơi lộ cookie, token và API key.
- **Chỉ kiểm tra IPv4:** bỏ sót listener IPv6 hoặc đường truy cập phụ.

## 21. Tự kiểm tra

1. Forward proxy và reverse proxy khác nhau như thế nào về vị trí và quyền chuyển tiếp?
2. Vì sao forwarded headers không thể được tin cậy nếu chưa xác định proxy chain?
3. Host header và SNI có vai trò gì trong định tuyến, và cần xử lý mismatch ra sao?
4. Open proxy và CONNECT không giới hạn có thể tạo đường truy cập nào?
5. Proxy egress có thể tham gia vào một cuộc tấn công SSRF như thế nào?
6. Vì sao cần xác minh TLS từ proxy đến upstream dù client-to-proxy đã dùng HTTPS?
7. Request smuggling liên quan đến khác biệt parser giữa proxy và backend ra sao?
8. Cần làm gì để backend không thể bị truy cập trực tiếp ngoài proxy path?
9. Inventory proxy cần những trường nào để nối listener, trust chain, upstream, management plane và policy?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê proxy như một tài sản mạng có quyền định tuyến, xác định trust boundary, quản lý forwarded metadata, giới hạn upstream và egress, bảo vệ TLS, cache và management plane, đồng thời phát hiện các đường bypass. Proxy an toàn cần được quản lý xuyên suốt vòng đời cấu hình, vận hành và thay đổi topology để giảm network attack surface của toàn hệ thống.
