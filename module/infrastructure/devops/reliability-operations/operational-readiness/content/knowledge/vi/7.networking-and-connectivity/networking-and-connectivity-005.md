# Xác minh tường lửa, proxy và giới hạn kết nối ra ngoài

Một dịch vụ có thể chạy khỏe trong cluster nhưng vẫn không hoàn thành được chức năng quan trọng vì không kết nối được tới hệ thống bên ngoài. API có thể không gọi được cổng thanh toán, worker không gửi được thông báo, ứng dụng không lấy được secret hoặc agent không đẩy telemetry tới nền tảng quan sát. Các lỗi này thường xuất phát từ quy tắc tường lửa, proxy, DNS, định tuyến, NAT, giới hạn kết nối hoặc quota của nhà cung cấp.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Xác minh kết nối ra ngoài là một phần của việc chứng minh dịch vụ có thể giao tiếp an toàn và ổn định với các dependency cần thiết. Đội ngũ cần biết kết nối nào được phép, đi qua thành phần nào, bị giới hạn ra sao, ai quản lý và cách phát hiện khi kết nối không còn hoạt động.

Bài học này trình bày cách lập danh mục egress, kiểm tra firewall và network policy, xác minh proxy và TLS, đánh giá DNS/routing/NAT, kiểm soát connection limit và quota, cũng như thu thập bằng chứng cho Operational Readiness Review (ORR). Các địa chỉ, lệnh và sơ đồ trong bài là ví dụ; cần thay bằng endpoint và chính sách đã được phê duyệt của môi trường thực tế.

## 1. Phạm vi của kết nối ra ngoài

Kết nối ra ngoài (outbound hoặc egress) là lưu lượng bắt đầu từ workload hoặc thành phần trong phạm vi dịch vụ đi tới một đích khác. Đích có thể nằm trong mạng nội bộ, mạng cloud khác, mạng đối tác hoặc Internet công cộng.

Các ví dụ thường gặp:

- API gọi payment provider, identity provider hoặc dịch vụ chống gian lận.
- Worker gửi email, SMS, push notification hoặc webhook.
- Ứng dụng truy vấn dịch vụ cấu hình, secrets manager hoặc key management.
- Workload tải artifact, image, package hoặc dữ liệu tham chiếu.
- Agent gửi log, metric và trace đến nền tảng quan sát.
- Dịch vụ gọi API nội bộ nằm trong một VPC, subnet, cluster hoặc tài khoản khác.
- Tiến trình cập nhật chứng thư, kiểm tra license hoặc đồng bộ thời gian.

Không nên xem mọi kết nối ra ngoài là Internet traffic. Một lời gọi tới private endpoint hoặc dịch vụ nội bộ vẫn là egress từ góc nhìn của workload và có thể chịu network policy, firewall hoặc route riêng.

### Phân biệt các lớp kiểm soát

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| Application | Quyết định ứng dụng gọi đích nào và với giao thức nào | Endpoint cấu hình, timeout, proxy client |
| DNS | Phân giải tên thành địa chỉ đích | Resolver nội bộ, private DNS, DNS policy |
| Routing | Chọn đường đi của gói tin | Route table, VPC peering, transit gateway |
| Firewall/security policy | Cho phép hoặc chặn luồng theo địa chỉ, port, protocol, identity hoặc rule | Security group, network ACL, host firewall |
| Network policy | Kiểm soát giao tiếp giữa workload hoặc namespace | Kubernetes NetworkPolicy, CNI policy |
| Proxy/egress gateway | Trung gian hóa, xác thực, lọc hoặc ghi nhận kết nối | HTTP CONNECT proxy, service mesh egress gateway |
| NAT | Chuyển đổi địa chỉ nguồn/đích để kết nối qua ranh giới mạng | NAT gateway, SNAT, cloud egress |
| Remote service | Áp dụng quota, rate limit và giới hạn kết nối ở phía đích | API provider quota, concurrent request cap |

Một kết nối thành công đòi hỏi các lớp liên quan cùng cho phép. Firewall cho phép TCP/443 không đảm bảo DNS phân giải đúng, route tồn tại, proxy chấp nhận CONNECT, TLS xác thực được chứng thư hoặc ứng dụng có quyền gọi API.

## 2. Lập danh mục egress theo chức năng

Trước khi kiểm tra rule, hãy xác định chức năng nào cần kết nối tới đích nào. Danh mục cần xuất phát từ kiến trúc và luồng xử lý quan trọng, sau đó đối chiếu với cấu hình thực tế, log và network flow.

### Những thông tin cần ghi

| Trường | Nội dung |
|---|---|
| Workload nguồn | Service, worker, job, namespace, account/project và môi trường |
| Chức năng | Lý do nghiệp vụ hoặc vận hành cần kết nối |
| Đích | FQDN, service name, private endpoint hoặc IP/CIDR đã được xác minh |
| Giao thức | TCP, UDP, HTTP, HTTPS, gRPC hoặc giao thức chuyên biệt |
| Port | Port đích và port nguồn nếu cần xác định |
| DNS | Resolver, zone và tên cần phân giải |
| Đường đi | Route, NAT, proxy, egress gateway hoặc peering |
| Firewall policy | Rule/Policy ID, nguồn quản lý và owner |
| Proxy policy | Proxy được sử dụng, cơ chế xác thực và bypass được phép |
| TLS | SNI, hostname verification, CA trust và certificate requirement |
| Giới hạn | Timeout, connection pool, concurrency, rate limit, quota |
| Quan sát | Log, metric, flow log và cảnh báo liên quan |
| Chủ sở hữu | Owner nội bộ, owner dependency và đầu mối hỗ trợ |
| Bằng chứng | Test result, rule reference, provider confirmation và ngày xác minh |

Không ghi một dải IP rộng chỉ vì đó là cách nhanh để làm kết nối hoạt động. Ưu tiên FQDN hoặc endpoint ổn định nếu nền tảng hỗ trợ chính sách theo tên; nếu cần CIDR, xác minh nguồn công bố, phạm vi và cơ chế cập nhật khi địa chỉ thay đổi.

### Phân loại theo mức độ cần thiết

- **Critical egress:** cần cho chức năng thiết yếu hoặc khôi phục dịch vụ, ví dụ database proxy, identity, payment hoặc KMS.
- **Operational egress:** cần cho vận hành, ví dụ log, metric, alert, artifact registry hoặc quản lý cấu hình.
- **Optional egress:** phục vụ chức năng phụ có thể trì hoãn hoặc tắt tạm thời.
- **Administrative egress:** dùng cho thao tác quản trị có kiểm soát, thường cần danh tính và thời hạn truy cập riêng.

Phân loại phải gắn với chức năng. Một endpoint notification có thể optional sau khi đơn hàng được ghi nhận, nhưng endpoint xác minh giao dịch có thể critical với quá trình thanh toán.

## 3. Xác minh firewall và chính sách mạng

Firewall là tập hợp quy tắc kiểm soát lưu lượng qua một ranh giới mạng hoặc trên một máy chủ. Khi xác minh, cần xem cả rule cho chiều đi và điều kiện cho chiều phản hồi, đồng thời hiểu firewall là stateful hay stateless.

### Những nơi có thể áp dụng rule

- Cloud security group hoặc network security group gắn với interface/workload.
- Network ACL hoặc firewall cấp subnet/VPC.
- Firewall vật lý hoặc ảo ở ranh giới mạng doanh nghiệp.
- Host firewall trên VM hoặc node.
- Kubernetes NetworkPolicy hoặc policy của CNI/service mesh.
- Egress gateway, web application proxy hoặc firewall tập trung.
- Firewall hoặc allowlist do hệ thống đích quản lý.

Một workload có thể chịu nhiều lớp rule cùng lúc. Chỉ kiểm tra security group ở cloud là chưa đủ nếu Kubernetes NetworkPolicy đang chặn egress hoặc proxy bắt buộc chưa được cấu hình.

### Xác định rule cần có

Với mỗi luồng đã được phê duyệt, xác định:

1. Nguồn chính xác: workload, subnet, security identity hoặc namespace.
2. Đích: endpoint, FQDN, IP/CIDR hoặc service identity.
3. Protocol và port cần dùng.
4. Chiều kết nối và cách xử lý traffic phản hồi.
5. Rule áp dụng ở lớp nào và thứ tự ưu tiên.
6. Người sở hữu, mục đích, thời hạn và quy trình thay đổi.
7. Log hoặc metric chứng minh rule được áp dụng.

Ưu tiên nguyên tắc least privilege: chỉ mở nguồn, đích, protocol và port thực sự cần thiết. Tránh rule cho phép mọi nguồn đi tới mọi đích trên mọi port để xử lý lỗi tạm thời.

### Stateful và stateless firewall

Firewall stateful theo dõi trạng thái kết nối và thường tự cho phép gói phản hồi thuộc một kết nối đã được thiết lập hợp lệ. Firewall stateless đánh giá từng gói theo rule riêng; cần cân nhắc cả port nguồn tạm thời của traffic phản hồi.

Không giả định tất cả lớp firewall có cùng hành vi. Khi kết nối bị lỗi một chiều hoặc chỉ lỗi sau khi đã trao đổi một số gói, hãy kiểm tra rule chiều về, state table, network ACL và port nguồn/đích.

### Kubernetes NetworkPolicy

Trong Kubernetes, policy egress có thể giới hạn namespace hoặc pod chỉ được gọi một số đích. Nếu áp dụng default-deny egress, cần cho phép rõ những luồng thiết yếu như DNS và dependency được phê duyệt. Hành vi thực tế còn phụ thuộc CNI có hỗ trợ NetworkPolicy hay không và policy được thực thi ở đâu.

Ví dụ policy minh họa cho phép pod có label app=order-api gửi TCP tới một nhóm pod database trong cùng namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: order-database
      ports:
        - protocol: TCP
          port: 5432
~~~

Đây chỉ là ví dụ về cấu trúc policy. Policy thực tế cần xét namespaceSelector, địa chỉ đích, DNS, CNI behavior, service routing và các dependency khác. Không áp dụng trực tiếp nếu chưa xác minh topology và yêu cầu kết nối.

### Kiểm tra rule và log

Hãy đối chiếu rule khai báo với trạng thái đang áp dụng. Kiểm tra:

- Rule có được gắn vào đúng workload, interface, subnet hoặc namespace không?
- Rule có bị rule ưu tiên cao hơn ghi đè hoặc policy khác chặn không?
- Endpoint đích có thay đổi địa chỉ hoặc sử dụng nhiều IP không?
- Có log deny/drop ở firewall, CNI, proxy hoặc network flow không?
- Rule có owner, mục đích, ticket thay đổi và thời hạn rà soát không?
- Rule cũ hoặc rule rộng có thể được thu hẹp hay xóa không?

Không nên chỉ dựa vào giao diện cấu hình hoặc file IaC. Cần xác minh policy đã được triển khai và quan sát hành vi của traffic thực tế.

## 4. Xác minh proxy và egress gateway

Proxy là thành phần trung gian nhận kết nối từ client và chuyển tiếp tới đích. Proxy có thể được cấu hình rõ trong ứng dụng, thông qua biến môi trường, thư viện HTTP, service mesh hoặc được áp dụng minh bạch ở tầng mạng.

### Những loại proxy thường gặp

- **Forward HTTP proxy:** client gửi request tới proxy, proxy kết nối tới máy chủ đích.
- **HTTPS CONNECT proxy:** client yêu cầu proxy tạo tunnel TCP tới đích; TLS thường được thiết lập bên trong tunnel.
- **TLS inspection proxy:** proxy kết thúc và thiết lập lại TLS để kiểm tra nội dung theo chính sách; client cần trust CA phù hợp.
- **Transparent proxy:** traffic được chuyển qua proxy mà ứng dụng có thể không khai báo trực tiếp.
- **Egress gateway/service mesh:** tập trung hóa đường ra, policy, identity, telemetry và kiểm soát đích.
- **SOCKS proxy:** chuyển tiếp kết nối ở mức thấp hơn HTTP, tùy cấu hình có thể hỗ trợ nhiều giao thức.

### Xác minh cấu hình proxy

Kiểm tra các nguồn cấu hình:

- Biến môi trường HTTP_PROXY, HTTPS_PROXY và NO_PROXY.
- Cấu hình proxy riêng trong runtime hoặc HTTP client.
- Proxy sidecar, service mesh và egress gateway.
- Proxy setting ở node, container image hoặc hệ điều hành.
- Cơ chế xác thực proxy và nơi cấp phát credential.
- Chính sách bypass cho localhost, private endpoint hoặc đích được phép truy cập trực tiếp.

Các runtime có thể xử lý chữ hoa/chữ thường của biến môi trường khác nhau. Cần xác minh theo runtime thực tế. NO_PROXY cũng có thể có khác biệt về cách so khớp domain, suffix, IP và port; không giả định mọi client diễn giải giống nhau.

Không đưa username/password proxy, token hoặc thông tin xác thực vào tài liệu hay log. Chỉ ghi secret reference và cơ chế cấp phát.

### Xác minh HTTPS qua proxy

Đối với HTTPS CONNECT, kiểm tra:

1. Client có phân giải được hostname đích không?
2. Client có kết nối tới proxy được không?
3. Proxy có cho phép CONNECT tới hostname và port đích không?
4. TLS handshake có hoàn tất không?
5. Certificate chain có được xác thực bằng CA tin cậy không?
6. Hostname/SNI có khớp với chứng thư và endpoint dự kiến không?
7. Ứng dụng có gửi request và nhận phản hồi đúng giao thức không?

Nếu có TLS inspection, cần xác minh chính sách chứng thư, CA được cài đặt, phạm vi giải mã, quyền truy cập dữ liệu và cách xử lý certificate pinning. Không tắt kiểm tra chứng thư để làm cho kết nối thành công; cần sửa trust chain hoặc cấu hình đúng theo chính sách.

### Proxy bypass

Bypass có thể cần thiết cho một số private endpoint hoặc dịch vụ nội bộ, nhưng danh sách bypass quá rộng có thể bỏ qua kiểm soát egress, logging và filtering. Mỗi ngoại lệ cần:

- Đích cụ thể và lý do nghiệp vụ.
- Phạm vi áp dụng theo workload/môi trường.
- Owner và thời hạn rà soát.
- Bằng chứng đường đi thực tế.
- Xác nhận rằng bypass không làm lộ đường truy cập ngoài dự kiến.

Không nên đặt toàn bộ domain nội bộ hoặc mọi IP private vào bypass nếu chưa hiểu phạm vi.

## 5. Xác minh DNS, routing và NAT

Ngay cả khi firewall cho phép, kết nối vẫn có thể thất bại nếu DNS, route hoặc NAT không đúng.

### DNS

Xác minh:

- Workload sử dụng resolver nào.
- FQDN phân giải ra địa chỉ mong đợi trong từng môi trường.
- Private DNS zone và public DNS có kết quả khác nhau không.
- TTL và caching có ảnh hưởng khi endpoint đổi IP không.
- DNS query có bị chặn bởi network policy hoặc firewall không.
- Search domain hoặc cấu hình resolver có thể làm tên đích bị biến đổi không.

Khi dependency dùng nhiều IP hoặc CDN, không nên allowlist một IP duy nhất nếu nhà cung cấp không cam kết địa chỉ cố định. Ưu tiên endpoint hoặc cơ chế egress policy phù hợp với cách nhà cung cấp quản lý địa chỉ.

### Routing

Kiểm tra route table, peering, transit gateway, VPN, private link và đường mặc định. Đảm bảo gói tin đi qua đúng firewall/proxy/NAT và không bị định tuyến vòng hoặc qua một đường không được kiểm soát.

Một route tồn tại trong bảng chưa chứng minh đích có thể truy cập. Cần kiểm tra cả route return, next hop, network segmentation và policy tại phía nhận.

### NAT và SNAT

NAT gateway hoặc SNAT chuyển đổi địa chỉ nguồn để workload kết nối ra mạng khác. Với nhiều workload, nhiều kết nối có thể dùng chung một hoặc một nhóm địa chỉ IP công cộng.

Các rủi ro cần xem xét:

- Cạn ephemeral port hoặc SNAT port khi có nhiều kết nối đồng thời tới cùng đích.
- Connection churn cao do ứng dụng không reuse connection.
- NAT gateway đạt giới hạn throughput hoặc connection tracking.
- Địa chỉ egress thay đổi khiến allowlist phía đối tác không còn đúng.
- Route dự phòng không có NAT hoặc firewall policy tương đương.
- Một NAT gateway trở thành điểm lỗi đơn cho nhiều workload.

Ghi nhận số địa chỉ egress, cơ chế phân bổ, giới hạn đã xác minh, metric sử dụng port/connection và phương án khi gateway lỗi.

## 6. Đánh giá giới hạn kết nối ra ngoài

Kết nối ra ngoài chịu giới hạn ở nhiều tầng. Cần phân biệt giới hạn tài nguyên cục bộ, giới hạn mạng và giới hạn của dịch vụ đích.

### Các giới hạn thường gặp

| Tầng | Giới hạn | Triệu chứng có thể gặp |
|---|---|---|
| Ứng dụng | Connection pool, max sockets, thread, concurrency | Chờ connection, timeout nội bộ, queue tăng |
| Hệ điều hành | File descriptor, ephemeral port, socket backlog | Không tạo được socket, lỗi bind/connect |
| Kernel/network | Conntrack table, TCP state, retransmission | Drop packet, kết nối treo hoặc reset |
| Container/node | Network bandwidth, pod density, resource limit | Latency tăng, packet drop, không tạo thêm workload |
| NAT/egress gateway | SNAT port, throughput, connection count | Lỗi kết nối ngẫu nhiên khi tải cao |
| Firewall/proxy | Concurrent session, request rate, policy quota | Connection denied, proxy 429/503 hoặc timeout |
| Remote provider | API quota, rate limit, concurrent request, connection cap | HTTP 429, throttling, connection reset |
| DNS | Query rate, resolver capacity, cache behavior | DNS timeout hoặc SERVFAIL |

Không nên quy mọi lỗi timeout cho firewall. Một pool cạn có thể khiến ứng dụng không thử mở kết nối; một NAT port exhaustion có thể chỉ xảy ra ở đỉnh tải; một provider rate limit có thể trả HTTP 429 trong khi TCP/TLS vẫn thành công.

### Connection pool và connection reuse

Ứng dụng nên tái sử dụng kết nối khi giao thức và client hỗ trợ. Mở một TCP/TLS connection cho mỗi request làm tăng handshake, ephemeral port churn và tải lên proxy/remote service.

Với mỗi client, ghi:

- Max connections tổng và theo host.
- Max idle connections và thời gian giữ idle.
- Connection acquisition timeout.
- Connect timeout, TLS handshake timeout và response/read timeout.
- Keep-alive behavior và idle connection eviction.
- Max concurrent requests/streams.
- Retry policy và cách tính retry vào tổng tải.

Connection pool quá nhỏ gây chờ đợi; quá lớn có thể vượt quota của proxy hoặc provider. Kích thước pool phải được tính cùng số replica và concurrency tổng thể.

### Ephemeral ports và SNAT capacity

Kết nối TCP outbound thường dùng một port nguồn tạm thời. Khi workload mở nhiều kết nối ngắn tới cùng đích, số port khả dụng, trạng thái TIME_WAIT và cách NAT phân bổ port có thể trở thành giới hạn.

Biện pháp có thể gồm:

- Reuse connection và keep-alive.
- Giới hạn concurrency và connection creation rate.
- Dùng connection pool có kích thước phù hợp.
- Theo dõi port allocation, connection state và NAT metrics.
- Tăng capacity egress/NAT hoặc phân bổ địa chỉ theo kiến trúc đã duyệt.
- Giảm retry storm và tránh mở lại kết nối liên tục khi dependency đang lỗi.

Không nên thay đổi dải ephemeral port hoặc TCP tuning chỉ dựa trên phỏng đoán. Cần có metric chứng minh giới hạn và đánh giá ảnh hưởng trên toàn hệ thống.

### Rate limit và quota phía đích

Remote provider có thể giới hạn request/s, request/phút, concurrent request, số giao dịch/ngày hoặc số kết nối. Cần ghi:

- Hạn mức theo tài khoản, API key, tenant, region hoặc endpoint.
- Mức dùng bình thường và đỉnh dự kiến.
- Cách provider báo vượt hạn mức, ví dụ HTTP 429 hoặc header retry-after.
- Hành vi retry/backoff và giới hạn retry.
- Cách xin tăng quota và owner liên hệ.
- Fallback, queue hoặc degraded mode khi quota cạn.

Nếu nhiều replica cùng dùng một quota chung, autoscaling có thể làm tổng request vượt giới hạn dù từng replica vẫn ở dưới ngưỡng cục bộ.

## 7. Kiểm tra kết nối theo từng lớp

Một quy trình kiểm tra có thứ tự giúp xác định chính xác lớp gây lỗi. Nên kiểm tra từ nguồn tới đích và ghi lại thời điểm, môi trường, workload, DNS answer, proxy path và kết quả.

### Bước 1: Xác nhận endpoint và kỳ vọng

Xác minh hostname, port, protocol, môi trường, owner và mục đích kết nối. Kiểm tra endpoint có đúng với tài liệu nhà cung cấp hoặc service catalog không. Không kiểm tra một hostname gần giống rồi kết luận dependency thật hoạt động.

### Bước 2: Kiểm tra DNS

Ví dụ dùng công cụ có sẵn trên máy hoặc container:

~~~bash
nslookup api.partner.example
~~~

Hoặc:

~~~bash
dig +short api.partner.example
~~~

So sánh kết quả với resolver và endpoint đã được phê duyệt. Kiểm tra nhiều lần nếu DNS có nhiều record hoặc load balancing.

### Bước 3: Kiểm tra TCP tới host/port

~~~bash
nc -vz -w 3 api.partner.example 443
~~~

Hoặc trên Windows:

~~~powershell
Test-NetConnection api.partner.example -Port 443
~~~

Kết quả TCP thành công chỉ chứng minh có thể thiết lập kết nối TCP tới đích trong điều kiện thử. Nó chưa chứng minh proxy, TLS, xác thực hoặc API nghiệp vụ hoạt động.

### Bước 4: Kiểm tra TLS và hostname

~~~bash
openssl s_client -connect api.partner.example:443 -servername api.partner.example -brief
~~~

Kiểm tra certificate chain, thời hạn, hostname và CA trust. Nếu kết nối phải đi qua proxy, cần dùng đúng cách kiểm tra proxy đã cấu hình thay vì bỏ qua proxy rồi kết luận.

### Bước 5: Kiểm tra HTTP qua đường đi thực tế

~~~bash
curl -v --connect-timeout 3 --max-time 10 https://api.partner.example/health
~~~

Chạy trong đúng container, VM hoặc workload identity và giữ nguyên proxy environment của ứng dụng. Không đưa token hoặc header chứa bí mật vào command line hay log. Nếu endpoint không có health path, dùng một request kiểm tra được nhà cung cấp cho phép.

### Bước 6: Kiểm tra proxy

Xác minh client có chọn proxy dự kiến, proxy có thể phân giải và kết nối tới đích, CONNECT được cho phép và chứng thư được xác thực. Đối chiếu proxy access log với timestamp và request ID nếu có.

### Bước 7: Kiểm tra policy và flow log

Tra cứu firewall deny/drop, network policy, security group, route, NAT và flow logs. So sánh tuple nguồn/đích, protocol, port, thời gian và workload identity với rule đã khai báo.

### Bước 8: Kiểm tra ứng dụng dưới tải

Quan sát connection pool wait, connect error, TLS handshake, timeout, retry, HTTP 429/5xx, NAT port usage và provider quota. Một lần curl thành công không chứng minh hệ thống có đủ connection capacity trong giờ cao điểm.

Không chạy thử nghiệm tải lớn hoặc quét dải mạng rộng nếu chưa có phê duyệt và phạm vi kiểm thử rõ ràng. Dùng các phép kiểm tra có mục tiêu, giới hạn tốc độ và endpoint được phép.

## 8. Diễn giải lỗi theo lớp

| Triệu chứng | Lớp có thể liên quan | Cách kiểm tra tiếp |
|---|---|---|
| DNS NXDOMAIN | Tên sai, zone/resolver hoặc record | Xác minh FQDN, resolver và private/public DNS |
| DNS timeout/SERVFAIL | DNS egress, resolver quá tải hoặc upstream | Kiểm tra UDP/TCP 53 theo kiến trúc, resolver log và network policy |
| Connection refused | Đích không lắng nghe, firewall reject hoặc endpoint sai | Xác minh port, listener, service và policy phía đích |
| Connection timeout | Route, firewall drop, NAT, proxy hoặc đích không phản hồi | Đối chiếu flow log, route, NAT metric và packet path |
| TLS certificate error | CA trust, hostname/SNI, cert expiry hoặc TLS inspection | Kiểm tra chain, SNI, CA bundle và proxy behavior |
| HTTP 407 | Proxy yêu cầu hoặc từ chối xác thực | Kiểm tra proxy auth và secret reference |
| HTTP 403 từ proxy | Policy proxy chặn đích hoặc CONNECT | Kiểm tra allowlist và proxy access log |
| HTTP 429 | Rate limit/quota phía proxy hoặc provider | Kiểm tra quota, retry-after và concurrency tổng |
| HTTP 502/503 | Proxy/egress gateway hoặc upstream lỗi | Kiểm tra proxy upstream, health và dependency |
| Lỗi chỉ khi tải cao | Pool, ephemeral port, SNAT, conntrack, quota hoặc bandwidth | So sánh metric theo thời gian, số replica và concurrency |
| Lỗi sau khi IP đích đổi | Allowlist IP/CIDR cũ hoặc DNS cache | Kiểm tra DNS answer, provider IP range và quy trình cập nhật |

Một mã lỗi có thể có nhiều nguyên nhân. Ví dụ connection timeout có thể do firewall drop, route sai, NAT hết port hoặc đích quá tải. Cần ghép triệu chứng ứng dụng với network telemetry và log của các lớp trung gian trước khi kết luận.

## 9. Kiểm soát an toàn cho outbound traffic

Egress không chỉ là vấn đề khả dụng. Kết nối ra ngoài có thể tạo đường rò rỉ dữ liệu hoặc truy cập tới endpoint không đáng tin cậy. Chính sách cần cân bằng khả năng giao tiếp với bảo vệ dữ liệu và giới hạn quyền.

### Nguyên tắc kiểm soát

- Mặc định từ chối những luồng không được khai báo nếu mô hình mạng cho phép.
- Chỉ cho phép đích, protocol và port cần thiết.
- Ưu tiên egress proxy/gateway tập trung cho workload cần kiểm soát thống nhất.
- Dùng service identity và xác thực phù hợp thay vì chỉ tin cậy IP nguồn.
- Mã hóa khi truyền và xác thực hostname/chứng thư.
- Không bỏ qua TLS verification để xử lý lỗi kết nối.
- Giới hạn quyền truy cập secret và proxy credential.
- Ghi log đủ để điều tra nhưng tránh ghi token, dữ liệu nhạy cảm hoặc payload không cần thiết.
- Rà soát định kỳ rule, bypass và endpoint không còn sử dụng.

### Ngăn truy cập đích không mong muốn

Với workload có thể xử lý URL do người dùng cung cấp, cần đánh giá nguy cơ Server-Side Request Forgery (SSRF). Chỉ lọc hostname bằng chuỗi đơn giản có thể không đủ vì DNS rebinding, redirect, địa chỉ IP biểu diễn khác nhau hoặc IPv6 có thể làm thay đổi đích cuối.

Biện pháp nên gồm:

- Dùng allowlist đích theo nghiệp vụ khi có thể.
- Chặn truy cập tới metadata endpoint và dải địa chỉ nội bộ nhạy cảm theo chính sách nền tảng.
- Kiểm tra địa chỉ sau DNS resolution và sau redirect.
- Giới hạn protocol và port được phép.
- Không cho người dùng kiểm soát proxy hoặc bypass policy.
- Kết hợp network egress policy với kiểm tra ở tầng ứng dụng.

Không dựa duy nhất vào firewall để xử lý mọi rủi ro SSRF; cần kiểm soát cả logic URL và redirect trong ứng dụng.

### Quản lý ngoại lệ

Mỗi ngoại lệ firewall/proxy cần có:

- Lý do nghiệp vụ và dependency liên quan.
- Nguồn/đích, port, protocol và môi trường.
- Owner yêu cầu và owner phê duyệt.
- Phạm vi áp dụng và thời hạn nếu là quyền tạm thời.
- Rủi ro, biện pháp bù và bằng chứng kiểm thử.
- Ngày rà soát hoặc điều kiện tự động hết hiệu lực.

Ngoại lệ tạm thời cần được theo dõi đến khi đóng. Không để rule khẩn cấp tồn tại vô thời hạn mà không có owner.

## 10. Thiết kế quan sát và cảnh báo egress

Để phát hiện vấn đề trước khi người dùng báo lỗi, cần quan sát từ ứng dụng tới lớp mạng.

### Metric hữu ích

- Số kết nối outbound đang mở và số kết nối mới mỗi giây.
- Connection pool active, idle, pending và acquisition timeout.
- Connect timeout, TLS handshake failure, reset và retransmission.
- HTTP status theo dependency, đặc biệt 407, 429, 5xx.
- Latency theo dependency và theo bước kết nối.
- Proxy request/CONNECT success, deny, auth failure và upstream error.
- Firewall deny/drop count và network flow status.
- NAT/SNAT port allocation, connection count và gateway throughput.
- DNS query latency, failure rate và cache behavior.
- Provider quota usage, rate-limit response và retry-after.
- Retry count, retry amplification và circuit breaker state.

### Log và trace

Log nên có dependency name, workload identity, môi trường, request/correlation ID, lỗi theo lớp và timestamp. Trace nên thể hiện span gọi dependency, thời gian chờ connection, DNS/TLS nếu instrumentation hỗ trợ và response status.

Không ghi access token, proxy password, private key hoặc nội dung nhạy cảm. Cần áp dụng masking/redaction và retention phù hợp.

### Cảnh báo có thể hành động

Ví dụ cảnh báo:

- Tỷ lệ lỗi kết nối tới dependency critical vượt ngưỡng trong cửa sổ xác định.
- Connection pool pending hoặc acquisition timeout tăng kéo dài.
- NAT/SNAT port usage gần giới hạn đã xác minh.
- HTTP 429 tăng hoặc provider quota gần cạn.
- Proxy deny bất thường hoặc certificate sắp hết hạn.
- DNS failure tăng ở một môi trường hoặc region.
- Egress gateway mất khả năng phục vụ hoặc flow log cho thấy drop tăng.

Mỗi alert cần owner, mức độ nghiêm trọng, điều kiện đóng và runbook. Cảnh báo chỉ dựa trên số lượng firewall deny có thể gây nhiễu nếu không phân biệt deny dự kiến với luồng critical bị chặn.

## 11. Runbook xử lý sự cố kết nối ra ngoài

Runbook cần giúp người trực khoanh vùng lỗi theo lớp và giảm thiểu tác động an toàn.

### Quy trình tham khảo

1. Xác định chức năng và người dùng bị ảnh hưởng; kiểm tra SLI/SLO liên quan.
2. Xác định workload, môi trường, region và dependency đích.
3. Kiểm tra DNS resolution và endpoint hiện tại.
4. Kiểm tra TCP connect tới đúng port từ đúng workload.
5. Kiểm tra proxy selection, authentication và policy.
6. Kiểm tra TLS handshake, SNI, certificate chain và CA trust.
7. Đối chiếu firewall/network policy, route, NAT và flow logs.
8. Kiểm tra connection pool, socket, ephemeral port, conntrack và quota.
9. Đánh giá timeout/retry để tránh làm tăng tải khi dependency lỗi.
10. Áp dụng biện pháp giảm thiểu đã được phê duyệt, ví dụ giảm concurrency, queue công việc, circuit breaker hoặc chuyển sang endpoint dự phòng.
11. Xác nhận kết nối và chức năng nghiệp vụ đã phục hồi bằng kiểm tra end-to-end.
12. Ghi lại nguyên nhân, thay đổi, bằng chứng và hành động phòng ngừa.

### Những hành động cần thận trọng

- Không mở firewall rộng hoặc tắt proxy để thử nhanh trên production.
- Không vô hiệu hóa TLS verification.
- Không tăng retry vô hạn khi nhận timeout hoặc HTTP 429.
- Không thay đổi route/NAT hoặc allowlist mà không xác định phạm vi ảnh hưởng.
- Không replay giao dịch có kết quả không rõ nếu chưa đối soát trạng thái.
- Không xóa log hoặc flow evidence trước khi sự cố được điều tra.

Nếu cần ngoại lệ khẩn cấp, phải ghi rõ người phê duyệt, phạm vi, thời hạn, giám sát bổ sung và kế hoạch hoàn tác.

## 12. Ví dụ: worker không gửi được yêu cầu thanh toán

Giả sử worker thanh toán trong production bắt đầu ghi nhận connection timeout tới payment provider. API vẫn nhận đơn và ghi trạng thái PENDING, nhưng số đơn chờ xử lý tăng.

Nhóm điều tra theo các bước:

1. SLI cho thấy tỷ lệ đơn được xác nhận giảm và queue age tăng.
2. DNS vẫn phân giải hostname provider ra các địa chỉ hợp lệ.
3. TCP test từ pod worker tới proxy thành công.
4. Proxy log cho thấy một số CONNECT request bị từ chối vì hostname mới chưa nằm trong allowlist.
5. Provider vừa thay đổi endpoint phục vụ một phần traffic; danh mục egress chưa được cập nhật.
6. Nhóm xác minh endpoint mới qua kênh nhà cung cấp, cập nhật rule theo quy trình change và kiểm tra TLS hostname.
7. Sau khi kết nối phục hồi, worker được tăng concurrency dần trong giới hạn quota; queue được xử lý với idempotency và đối soát các giao dịch có trạng thái chưa rõ.
8. Nhóm cập nhật inventory, cảnh báo thay đổi endpoint, owner và runbook.

Sự cố này cho thấy TCP tới proxy thành công chưa chứng minh kết nối tới provider thành công. Cần kiểm tra toàn bộ đường đi, bao gồm policy proxy, endpoint thực tế, TLS và giới hạn phía đích.

## 13. Bằng chứng cần có trong Operational Readiness Review

ORR nên kiểm tra cả cấu hình được khai báo và hành vi đã được xác minh.

| Bằng chứng | Nội dung cần xác nhận |
|---|---|
| Egress inventory | Workload, chức năng, đích, port, protocol, owner và criticality |
| Firewall/network policy | Rule đã áp dụng, phạm vi, chiều kết nối, log và owner |
| Proxy configuration | Proxy path, auth method, bypass, CONNECT policy và CA trust |
| DNS/routing/NAT map | Resolver, route, egress IP, NAT capacity và dependency |
| Connection limits | Pool, sockets, ephemeral port, conntrack, concurrency và quota |
| Connectivity test | Kết quả DNS/TCP/TLS/HTTP từ workload thực tế |
| Load test | Hành vi egress khi tăng tải, connection churn và quota |
| Monitoring/alert | Metric, threshold, routing và người nhận cảnh báo |
| Runbook | Quy trình chẩn đoán, giảm thiểu, khôi phục và escalation |
| Change record | Owner, approver, ngoại lệ, thời hạn và lịch rà soát |

### Câu hỏi ORR

- Tất cả egress critical đã được liệt kê và có owner chưa?
- Firewall rule có theo least privilege và được kiểm tra ở mọi lớp không?
- Proxy, bypass và xác thực có được cấu hình rõ theo workload không?
- DNS, route, NAT và egress IP có phù hợp với endpoint thực tế không?
- Có đủ connection, SNAT port, throughput và quota trong tải đỉnh không?
- Connection pool và retry có thể tạo retry storm hoặc vượt quota không?
- TLS được xác minh đầy đủ và chứng thư có quy trình gia hạn không?
- Có metric/alert để phát hiện deny, timeout, 429, NAT exhaustion và DNS failure không?
- Người trực có thể kiểm tra từ đúng workload và làm theo runbook không?
- Ngoại lệ có owner, lý do, thời hạn và cơ chế thu hồi không?

Nếu một dependency critical không có đường kết nối đã xác minh hoặc không có phương án giảm thiểu khi egress lỗi, đó là khoảng trống cần xử lý trước khi quyết định go-live.

## 14. Checklist trước khi bàn giao

Trước khi xác nhận kết nối ra ngoài sẵn sàng vận hành, hãy kiểm tra:

- [ ] Egress inventory bao phủ các chức năng và dependency quan trọng.
- [ ] Mỗi luồng có nguồn, đích, protocol, port, môi trường và owner.
- [ ] Firewall, security group, network ACL, host firewall và network policy đã được xem xét.
- [ ] Rule theo least privilege và có log/bằng chứng áp dụng.
- [ ] Proxy path, auth, CONNECT, bypass và TLS trust đã được xác minh.
- [ ] DNS, routing, NAT/SNAT và egress IP đã được kiểm tra.
- [ ] Connection pool, socket, ephemeral port, conntrack và provider quota có giới hạn rõ.
- [ ] Retry, timeout, backoff, concurrency và circuit breaker được cấu hình phù hợp.
- [ ] Connectivity test chạy từ workload thực tế qua đúng đường đi.
- [ ] Load test hoặc bằng chứng năng lực bao phủ tải đỉnh và dependency quan trọng.
- [ ] Metric, alert và dashboard phát hiện lỗi egress theo từng lớp.
- [ ] Runbook có hướng dẫn xử lý firewall, proxy, DNS, NAT, TLS và quota.
- [ ] Ngoại lệ có owner, approver, thời hạn và kế hoạch thu hồi.
- [ ] Hồ sơ có ngày xác minh và nguồn bằng chứng.

## Kết luận

Xác minh tường lửa, proxy và giới hạn kết nối ra ngoài đòi hỏi nhìn toàn bộ đường đi từ workload tới dependency. Firewall và network policy quyết định luồng nào được phép; proxy và egress gateway kiểm soát đường trung gian; DNS, routing và NAT quyết định cách kết nối được thiết lập; connection pool, socket, SNAT và quota quyết định hệ thống có duy trì được lưu lượng khi tải tăng hay không.

Khi từng luồng có owner, mục đích, rule, giới hạn, telemetry và kết quả kiểm tra từ workload thực tế, đội ngũ có thể phát hiện sớm lỗi kết nối, xử lý sự cố theo lớp và chứng minh năng lực giao tiếp với dependency trong Operational Readiness Review. Hồ sơ cần được cập nhật mỗi khi endpoint, chính sách mạng, proxy, quota hoặc kiến trúc egress thay đổi.
