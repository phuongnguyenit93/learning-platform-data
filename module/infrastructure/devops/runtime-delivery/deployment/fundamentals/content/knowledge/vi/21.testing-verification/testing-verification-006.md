# Kiểm thử đường truy cập thực, chứng chỉ và định tuyến

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một deployment chỉ được xem là có thể tiếp cận khi người dùng hoặc hệ thống phụ thuộc đi qua được toàn bộ đường truy cập đến đúng backend. Pod có thể Ready, Service có thể tồn tại và Ingress có thể được tạo, nhưng người dùng vẫn gặp lỗi nếu DNS trỏ sai địa chỉ, chứng chỉ không hợp lệ, listener chưa nạp certificate mới, route chọn nhầm backend hoặc health check của load balancer không phản ánh đúng trạng thái ứng dụng.

Kiểm thử đường truy cập thực (real access-path testing) xác minh request đi qua các lớp mà client thực sự sử dụng: DNS resolver, CDN hoặc WAF, load balancer, reverse proxy, ingress/gateway, service mesh, service và dependency. Mỗi lớp có thể thay đổi hostname, TLS session, header, path hoặc backend đích. Vì vậy, kiểm tra một endpoint nội bộ đơn lẻ không đủ để kết luận người dùng đã truy cập thành công.

Bài học này trình bày cách kiểm tra DNS, TLS certificate, SNI, mTLS, route theo host/path, health check, IPv4/IPv6, mạng nội bộ và bên ngoài, cùng các bước chẩn đoán theo từng hop. Người học sẽ biết cách kiểm tra từ đúng vantage point, xác minh certificate trên từng điểm kết thúc TLS và chứng minh traffic được chuyển đến đúng phiên bản trong rollout.

Sau bài học này, người học có thể:

- Mô tả đường đi của request từ client đến backend và các điểm có thể kết thúc TLS.
- Kiểm tra DNS record, resolver, TTL, split-horizon và kết quả IPv4/IPv6.
- Xác minh certificate chain, SAN, hostname, SNI, thời hạn và cấu hình mTLS.
- Kiểm tra listener, host/path rule, rewrite, redirect, backend target và health check.
- Xây dựng ma trận kiểm thử từ các mạng và vị trí truy cập thực tế.
- Xác minh traffic trong rolling, canary và blue-green rollout.
- Chẩn đoán lỗi theo lớp và lưu bằng chứng sau triển khai.

## 1. Đường truy cập thực gồm những lớp nào?

Một request HTTPS có thể đi qua nhiều lớp trước khi đến ứng dụng. Kiến trúc thực tế khác nhau theo nền tảng, nhưng một đường phổ biến là:

~~~mermaid
flowchart LR
    A["Client / Browser / API caller"] --> B["DNS resolver"]
    B --> C["CDN / WAF"]
    C --> D["Load balancer"]
    D --> E["Ingress / API Gateway"]
    E --> F["Service mesh / proxy"]
    F --> G["Service / backend"]
    G --> H["Database / downstream API"]
~~~

Mỗi lớp đảm nhận một số chức năng:

| Lớp | Trách nhiệm | Ví dụ lỗi |
|---|---|---|
| Client | Gửi request với hostname, protocol, header và credential | Dùng hostname cũ hoặc trust store thiếu CA |
| DNS | Phân giải tên thành địa chỉ | Record sai, cache cũ, thiếu AAAA hoặc split-horizon sai |
| CDN/WAF | Edge TLS, cache, filtering và chuyển tiếp | Rule chặn request hoặc origin sai |
| Load balancer | Listener, TLS termination, health check và chọn target | Certificate cũ, target unhealthy |
| Ingress/Gateway | Route theo hostname, path, method hoặc header | Rule ưu tiên sai, path rewrite sai |
| Service mesh | Proxy-to-proxy routing, mTLS và traffic policy | Certificate workload lỗi hoặc route subset sai |
| Service | Xử lý nghiệp vụ và trả response | App chưa sẵn sàng hoặc sai config |
| Dependency | Database, queue hoặc API ngoài | Timeout, DNS nội bộ hoặc credential lỗi |

Một deployment có thể thay đổi chỉ một lớp, chẳng hạn image ứng dụng, nhưng vẫn ảnh hưởng đường truy cập do readiness, port, protocol, route hoặc certificate. Kiểm thử cần bao phủ các lớp bị thay đổi và các lớp phụ thuộc trực tiếp.

## 2. Kiểm thử từ đúng vantage point

Vantage point là vị trí mạng và môi trường mà từ đó phép kiểm tra được thực hiện. Kết quả từ một máy trong cluster có thể khác kết quả từ trình duyệt người dùng bên ngoài vì DNS resolver, route, firewall, proxy và trust store khác nhau.

Nên chọn các vantage point phù hợp với đối tượng sử dụng:

- Internet bên ngoài, không qua VPN.
- Mạng doanh nghiệp hoặc VPN.
- Một hoặc nhiều region có người dùng.
- Mạng nội bộ giữa service với service.
- Pod hoặc node trong cluster.
- Runner hoặc synthetic probe mô phỏng client tích hợp.

Không nên chỉ kiểm tra từ runner CI nếu runner có DNS nội bộ hoặc quyền truy cập mạng đặc biệt. Một endpoint có thể hoạt động từ cluster nhưng không thể truy cập từ Internet, hoặc ngược lại.

Lập ma trận theo đường truy cập:

| Nguồn kiểm thử | Hostname | Network path | Mục tiêu |
|---|---|---|---|
| Public synthetic probe | api.example.com | Internet → CDN → LB | Xác minh đường public |
| Corporate client | api.example.com | VPN/proxy → edge | Xác minh chính sách mạng doanh nghiệp |
| Internal service | checkout.internal | Cluster DNS → mesh → service | Xác minh service-to-service |
| IPv6 client | api.example.com | IPv6 → edge | Xác minh AAAA và listener IPv6 |
| Regional probe | api.example.com | Region cụ thể → edge/origin | Phát hiện lỗi theo vùng |

Phép kiểm tra phải dùng đúng hostname, protocol, port, client identity và network path như người dùng thật. Nếu test bằng IP trực tiếp mà bỏ hostname, có thể bỏ qua DNS, SNI và host-based routing.

## 3. Kiểm tra DNS và quá trình phân giải tên

DNS xác định địa chỉ mà client sẽ kết nối. Các record thường gặp gồm:

- **A:** ánh xạ hostname sang IPv4.
- **AAAA:** ánh xạ hostname sang IPv6.
- **CNAME:** alias đến hostname khác.
- **TXT:** thông tin xác minh hoặc policy, ví dụ ACME DNS challenge.
- **SRV:** thông tin endpoint và port cho một số giao thức.
- **CAA:** giới hạn CA nào được phép cấp certificate cho domain.

Các câu lệnh kiểm tra minh họa:

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
dig api.example.com CAA
nslookup api.example.com
~~~

Kết quả cần xem:

- Record có đúng với môi trường và region không.
- Có nhiều địa chỉ trả về không; tất cả địa chỉ đó có hợp lệ không.
- CNAME chain có kết thúc đúng đích không.
- TTL có phù hợp với chiến lược chuyển traffic không.
- Resolver đang dùng có trả dữ liệu cũ hoặc NXDOMAIN cache không.
- Public DNS và private DNS có chủ đích trả kết quả khác nhau không.

DNS TTL không bảo đảm mọi client chuyển sang địa chỉ mới ngay khi record thay đổi. Resolver, operating system, browser và ứng dụng có thể cache theo các quy tắc khác nhau. Một số client còn giữ connection đã mở tới địa chỉ cũ. Khi chuyển endpoint, cần tính đến TTL, cache thực tế và thời gian connection drain.

**Split-horizon DNS** cho phép cùng hostname trả địa chỉ khác nhau tùy resolver hoặc network. Đây là cấu hình hợp lệ nếu được thiết kế rõ, nhưng dễ gây nhầm khi một test chạy từ VPN còn test khác chạy từ Internet.

DNS chỉ cho biết địa chỉ cần kết nối. Nó không chứng minh firewall cho phép traffic, listener đang mở hoặc backend khỏe mạnh.

## 4. Xác minh certificate TLS

Khi client kết nối HTTPS, server cần trình bày certificate phù hợp với hostname và chain có thể được client tin cậy. Một certificate tồn tại trên secret store chưa chứng minh listener đang phục vụ đúng certificate đó.

Các thuộc tính cần kiểm tra:

| Thuộc tính | Điều cần xác minh |
|---|---|
| Subject Alternative Name (SAN) | Có hostname client thực sự truy cập |
| Issuer và chain | Leaf certificate nối được đến CA được tin cậy |
| Validity | Thời điểm hiện tại nằm trong notBefore/notAfter |
| Extended Key Usage | Có mục đích server authentication phù hợp |
| Key Usage | Phù hợp với thuật toán và vai trò certificate |
| Signature algorithm | Không dùng thuật toán đã bị policy cấm |
| Public key | Kích thước và loại key đáp ứng policy |
| Revocation | Kiểm tra OCSP/CRL nếu client và policy yêu cầu |
| Certificate selection | Listener chọn đúng certificate cho hostname/SNI |

Certificate cần khớp hostname trong SAN. Common Name cũ không nên được coi là thay thế cho SAN trong kiểm tra hostname hiện đại. Wildcard certificate chỉ khớp theo quy tắc wildcard của TLS; ví dụ **\*.example.com** không bao phủ **api.eu.example.com**.

Lệnh kiểm tra certificate:

~~~bash
openssl s_client -connect api.example.com:443 -servername api.example.com -showcerts -verify_return_error -verify_hostname api.example.com
~~~

Nếu đã lưu leaf certificate ra file:

~~~bash
openssl x509 -in leaf.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

Kết quả cần xem gồm chain server gửi, verify result, hostname và thời hạn. Một số client có trust store hoặc chính sách revocation khác nhau; cần kiểm tra từ môi trường client đại diện.

Không tắt xác minh TLS để làm cho probe chuyển sang màu xanh. Tùy chọn bỏ qua kiểm tra certificate chỉ che lỗi và khiến phép thử không còn đại diện cho hành vi an toàn của client.

## 5. SNI, ALPN và phiên bản TLS

**Server Name Indication (SNI)** cho phép client gửi hostname trong TLS handshake trước khi HTTP request được gửi. Load balancer hoặc gateway có thể dùng SNI để chọn certificate phù hợp khi nhiều domain dùng chung IP và port.

Nếu test kết nối bằng IP mà không gửi SNI, server có thể trả certificate mặc định khác với certificate người dùng thực nhận. Vì vậy, khi kiểm tra bằng **openssl s_client**, cần truyền hostname qua tùy chọn **-servername**.

**Application-Layer Protocol Negotiation (ALPN)** giúp client và server thương lượng giao thức ứng dụng, thường là HTTP/1.1 hoặc HTTP/2. Cấu hình ALPN sai có thể khiến kết nối TLS thành công nhưng request thất bại hoặc fallback không mong muốn.

Nên xác minh:

- TLS version được chấp nhận theo policy.
- Cipher suite phù hợp với client cần hỗ trợ.
- SNI chọn đúng certificate.
- ALPN thương lượng đúng protocol.
- Redirect HTTP sang HTTPS hoạt động đúng.
- Không còn endpoint public dùng certificate hoặc protocol yếu ngoài policy.

Có thể xem thông tin handshake bằng **openssl s_client** hoặc công cụ TLS inspection được tổ chức phê duyệt. Kết quả cần được đánh giá theo policy bảo mật của hệ thống, không chỉ theo việc handshake có thành công hay không.

## 6. Kiểm tra mTLS và certificate của client

Mutual TLS (mTLS) yêu cầu cả server và client chứng minh danh tính bằng certificate. Nó thường được dùng giữa service, proxy, workload trong service mesh hoặc API đối tác.

Với mTLS, cần kiểm tra hai hướng:

- Client xác minh server certificate, hostname và CA chain.
- Server xác minh client certificate, issuer, thời hạn, identity và policy truy cập.

Một số câu hỏi cần xác minh:

- Server có yêu cầu client certificate trên đúng listener không?
- Client certificate có chain đến CA được tin cậy không?
- Identity trong SAN hoặc subject được ánh xạ đúng service không?
- Certificate còn hạn và có đúng EKU không?
- CA bundle đã được cập nhật trên cả hai phía chưa?
- Certificate rotation có thời gian overlap để tránh gián đoạn không?
- Policy có cho phép đúng workload và từ chối workload ngoài phạm vi không?

Ví dụ kiểm tra client certificate bằng OpenSSL:

~~~bash
openssl s_client -connect payments.internal:443 -servername payments.internal -cert client.pem -key client.key -CAfile server-ca.pem -verify_return_error
~~~

Đây là lệnh minh họa; cách xác định CA, client certificate và identity phụ thuộc PKI của tổ chức. Private key phải được lấy từ secret manager hoặc secure mount, không commit vào repository hay ghi vào log.

mTLS thành công chỉ xác minh danh tính ở tầng transport theo trust policy. Ứng dụng vẫn cần authorization cho thao tác và tài nguyên cụ thể.

## 7. Kiểm tra TLS tại từng điểm kết thúc

Trong kiến trúc có CDN, load balancer và ingress, TLS có thể kết thúc tại một hoặc nhiều điểm. Có thể có TLS termination ở edge rồi mã hóa lại tới origin, hoặc passthrough TLS đến gateway.

Ví dụ:

| Hop | Kiểu kết nối | Certificate cần kiểm tra |
|---|---|---|
| Client → CDN | HTTPS | Certificate public cho hostname |
| CDN → Load balancer | HTTPS hoặc private link | Certificate origin và trust configuration |
| Load balancer → Ingress | TLS hoặc HTTP nội bộ theo policy | Certificate backend nếu TLS |
| Ingress → Service mesh | mTLS hoặc TLS | Workload certificate và CA |
| Service → Downstream API | TLS/mTLS | Certificate của downstream và client |

Nếu client thấy certificate đúng nhưng CDN không kết nối được origin, lỗi nằm ở hop tiếp theo. Nếu edge và origin dùng các CA khác nhau, trust store của proxy phải chứa CA phù hợp. Không nên giả định certificate public mà client thấy cũng là certificate được dùng giữa các proxy.

Khi điều tra, xác định rõ TLS kết thúc ở đâu, nơi nào re-encrypt, nơi nào passthrough và component nào chịu trách nhiệm reload certificate.

## 8. Kiểm tra listener, load balancer và target health

Load balancer có thể nhận kết nối nhưng không chuyển request đến backend nếu listener, target group hoặc health check sai.

Cần xác minh:

- Listener mở đúng port và protocol.
- Certificate gắn với listener đúng hostname/SNI.
- Target group dùng đúng port và protocol.
- Security group/firewall cho phép đúng source và destination.
- Backend target đã đăng ký và ở trạng thái healthy.
- Health check dùng đúng path, method, port và expected status.
- Timeout, interval và unhealthy threshold phù hợp với startup time.
- Connection draining và deregistration delay đủ cho request đang chạy.
- Proxy protocol hoặc forwarded header được bật đúng nếu backend yêu cầu.

Một target có thể bị đánh dấu unhealthy vì health check gọi **/** trong khi ứng dụng chỉ cung cấp **/health/ready**, hoặc vì health check dùng HTTP nhưng target chỉ nhận HTTPS. Cũng có trường hợp health check thành công ở port riêng nhưng traffic thật dùng port khác bị firewall chặn.

Health check nên xác minh khả năng phục vụ theo mục đích. Readiness có thể kiểm tra dependency bắt buộc; liveness thường nên kiểm tra tiến trình có còn hoạt động, tránh restart liên tục chỉ vì một dependency ngoài tạm thời lỗi.

## 9. Kiểm tra host, path, method và rewrite rule

Layer 7 gateway có thể định tuyến dựa trên hostname, path, HTTP method, header hoặc query. Một rule sai thứ tự có thể đưa request đến backend không đúng dù DNS và TLS đều hợp lệ.

Các trường hợp cần kiểm tra:

- Hostname chính xác và alias.
- Path prefix và path exact match.
- Thứ tự ưu tiên giữa rule cụ thể và rule tổng quát.
- Rewrite hoặc strip prefix.
- HTTP method được cho phép.
- Header được thêm, bỏ hoặc chuyển tiếp.
- Redirect HTTP → HTTPS và canonical hostname.
- Query string được giữ hoặc biến đổi đúng.
- Status code 404, 405, 301, 302, 307 và 308 có ý nghĩa đúng.

Ví dụ, route **/api/orders** có thể bị rule **/api/** chuyển sang backend API tổng quát trước khi rule cụ thể được xét. Hoặc gateway strip **/api** trong khi ứng dụng vẫn mong nhận prefix này, dẫn đến 404 tại backend.

Nên kiểm thử cả đường đúng và đường phải bị từ chối. Ví dụ, hostname không hợp lệ không nên rơi vào backend mặc định có dữ liệu nhạy cảm.

## 10. Kiểm tra service discovery và routing trong Kubernetes

Trong Kubernetes, cần xác minh đường đi từ Ingress/Gateway đến Service và EndpointSlice.

Các thành phần thường cần kiểm tra:

- Ingress hoặc Gateway listener, hostname và route.
- Service selector có khớp Pod labels.
- Service port và targetPort đúng protocol/port của container.
- EndpointSlice có endpoint Ready.
- NetworkPolicy cho phép traffic từ source cần thiết.
- DNS service nội bộ phân giải đúng.
- Pod readiness và container port phù hợp.
- Gateway controller đã reconcile cấu hình mới.

Một số lệnh kiểm tra minh họa:

~~~bash
kubectl get ingress,gateway,httproute -n checkout
kubectl get svc,endpointslice -n checkout
kubectl get pods -n checkout -o wide
kubectl describe svc checkout-api -n checkout
kubectl describe httproute checkout-api -n checkout
~~~

Tên resource và API có thể khác theo controller đang dùng. Không phải cluster nào cũng cài Gateway API; nếu dùng Ingress, tập trung vào Ingress và controller tương ứng.

Nếu Service không có endpoint, kiểm tra selector, readiness và Pod labels. Nếu endpoint có nhưng request timeout, kiểm tra NetworkPolicy, port, protocol, mesh policy và backend listener. Nếu truy cập nội bộ được nhưng public thất bại, tiếp tục kiểm tra DNS public, CDN, load balancer và firewall edge.

## 11. Kiểm tra service mesh và traffic policy

Service mesh có thể thêm proxy sidecar hoặc node-level proxy vào đường request. Proxy xử lý mTLS, service discovery, retry, timeout, circuit breaking và routing theo subset/version.

Các vấn đề cần kiểm tra:

- Workload certificate đã được cấp và còn hạn.
- Trust bundle giữa namespace hoặc cluster tương thích.
- Destination/service entry trỏ đúng host và port.
- VirtualService/HTTPRoute hoặc policy route chọn đúng subset.
- DestinationRule hoặc traffic policy dùng đúng TLS mode.
- AuthorizationPolicy cho phép đúng service identity.
- Retry/timeout không khuếch đại tải khi backend lỗi.
- Sidecar hoặc ambient proxy đã nhận cấu hình mới.
- Telemetry có source/destination workload và response code.

Kết nối mTLS có thể thành công nhưng route vẫn chọn nhầm subset hoặc policy từ chối request. Vì vậy, cần phân biệt lỗi TLS handshake, lỗi authorization của mesh và lỗi routing.

Trong canary, route có thể chia traffic theo weight giữa hai subset. Kiểm thử phải xác minh tỷ lệ thực tế và version nhận request, không chỉ kiểm tra manifest có khai báo weight đúng.

## 12. Kiểm thử IPv4, IPv6 và các đường mạng khác nhau

Một hostname có thể trả cả A và AAAA. Client có thể ưu tiên IPv6, dùng Happy Eyeballs hoặc fallback sang IPv4 tùy stack. Nếu IPv6 listener hoặc firewall chưa sẵn sàng, một phần người dùng có thể gặp lỗi dù IPv4 hoạt động.

Các lệnh kiểm tra:

~~~bash
curl -4 -v --connect-timeout 5 https://api.example.com/health/ready
curl -6 -v --connect-timeout 5 https://api.example.com/health/ready
~~~

Cần xác minh:

- A và AAAA trỏ đến endpoint đúng.
- Load balancer có listener cho cả hai protocol family nếu công bố cả hai.
- Firewall và route table cho phép IPv6 tương ứng.
- CDN/origin hỗ trợ đúng family.
- Certificate hostname hợp lệ trên cả hai đường.
- Backend và observability có thể phân biệt lỗi theo family.

Ngoài IPv4/IPv6, cần kiểm tra các network path khác nhau như VPN, private endpoint, peering, NAT gateway, proxy doanh nghiệp và service-to-service. Một route chỉ hoạt động từ cùng subnet không chứng minh các client ở region hoặc mạng khác có thể truy cập.

## 13. Kiểm thử traffic khi rollout và chuyển định tuyến

Trong rolling, canary hoặc blue-green, đường truy cập có thể thay đổi theo thời gian. DNS, load balancer, gateway hoặc service mesh có thể chia traffic giữa nhiều phiên bản.

Cần kiểm tra:

- Backend thực tế nhận request thuộc version nào.
- Weight hoặc tỷ lệ canary có đúng với cấu hình.
- Sticky session có giữ người dùng ở backend cũ ngoài dự kiến không.
- Connection dài có tiếp tục dùng backend cũ sau khi đổi route không.
- Readiness của backend mới đạt trước khi tăng traffic.
- Connection draining đủ thời gian trước khi xóa backend cũ.
- DNS TTL và cache không giữ client ở endpoint cũ quá lâu.
- Rollback route có khôi phục được traffic đến backend ổn định không.

Nên gắn release ID hoặc version vào response header an toàn trong môi trường kiểm thử, hoặc dùng telemetry phía server để xác định backend xử lý request. Không nên tiết lộ thông tin nội bộ nhạy cảm qua header public.

Với canary, gửi nhiều request từ cùng một client có thể luôn vào cùng backend vì sticky session. Cần tạo nhiều session hoặc kiểm tra bằng metric server-side để xác minh phân phối traffic.

## 14. Synthetic test và kiểm tra request thực tế

Synthetic test tạo request định kỳ từ một hoặc nhiều vị trí để kiểm tra hành vi mà client có thể quan sát. Một synthetic transaction tốt nên đi qua hostname, TLS, route và backend thật theo đường truy cập dự kiến.

Ví dụ kiểm tra HTTPS:

~~~bash
curl -v --connect-timeout 5 --max-time 15 https://api.example.com/health/ready
~~~

Kiểm tra một IP load balancer cụ thể nhưng vẫn giữ hostname và SNI:

~~~bash
curl -v --resolve api.example.com:443:198.51.100.10 https://api.example.com/health/ready
~~~

Địa chỉ **198.51.100.10** thuộc dải TEST-NET dùng làm ví dụ; thay bằng IP thực của endpoint khi chạy kiểm tra. Tùy chọn **--resolve** giúp cô lập một địa chỉ đích trong khi vẫn dùng hostname URL để xác minh certificate và host-based routing.

Có thể kiểm tra hai protocol family, redirect, response header và body. Tuy nhiên, endpoint health đơn giản không thay thế kiểm thử nghiệp vụ. Với API quan trọng, cần synthetic transaction có tài khoản test và dữ liệu an toàn, ví dụ đăng nhập bằng test identity, đọc một resource kiểm thử hoặc tạo giao dịch giả lập trong môi trường được kiểm soát.

Synthetic test cần:

- Timeout và retry có giới hạn.
- Không tạo side effect thật ngoài ý muốn.
- Credential test được quản lý như secret.
- Tách probe traffic khỏi metric nghiệp vụ khi phù hợp.
- Cảnh báo theo nhiều lần thất bại hoặc nhiều vantage point.
- Lưu thời gian DNS, connect, TLS, TTFB và tổng thời gian.

## 15. Kiểm thử cấp phát và gia hạn certificate

Certificate có vòng đời: request, issue, distribute, attach, reload, renew và revoke. Một certificate được gia hạn ở secret manager nhưng listener chưa reload có thể tiếp tục phục vụ certificate cũ.

Cần xác minh:

1. Certificate được cấp cho đúng SAN và môi trường.
2. Full chain có intermediate cần thiết.
3. Secret hoặc certificate object được phân phối đến đúng listener.
4. Load balancer, ingress hoặc proxy đã nạp phiên bản mới.
5. Handshake từ client cho thấy serial/fingerprint và expiry mới.
6. Certificate cũ không bị xóa trước khi mọi listener chuyển xong.
7. Renewal failure tạo cảnh báo trước khi certificate hết hạn.
8. Có quy trình thu hồi khi private key bị lộ.

Nên dùng thời gian overlap để chuyển certificate: cấp certificate mới, phân phối, reload và xác minh trên mọi endpoint trước khi bỏ certificate cũ. Với nhiều edge location hoặc region, cần kiểm tra toàn bộ phạm vi thay vì chỉ một endpoint.

Alert nên dựa trên ngày hết hạn và tình trạng renewal, đồng thời theo dõi lỗi ACME challenge, DNS validation, quota cấp certificate và lỗi reload. Không nên chờ đến khi client bắt đầu báo certificate expired mới xử lý.

## 16. Quy trình chẩn đoán theo từng lớp

Khi người dùng báo endpoint không truy cập được, đi từ lớp ngoài vào trong và ghi nhận bằng chứng ở mỗi bước.

1. **Xác nhận phạm vi:** một người dùng, một region, một network hay toàn hệ thống?
2. **DNS:** hostname phân giải ra địa chỉ nào từ resolver của client?
3. **TCP:** kết nối đến IP và port có thành công không?
4. **TLS:** handshake có thành công, SNI chọn đúng certificate và chain có hợp lệ không?
5. **Edge:** CDN/WAF/LB có nhận request và chuyển tiếp không?
6. **Routing:** host/path/method có khớp đúng rule không?
7. **Backend:** target có healthy, endpoint có Ready và port/protocol đúng không?
8. **Mesh:** mTLS, authorization và subset routing có thành công không?
9. **Application:** response code, latency và business flow có đúng không?
10. **Dependency:** database, queue hoặc downstream API có gây lỗi không?

| Triệu chứng | Lớp cần kiểm tra đầu tiên | Bằng chứng gợi ý |
|---|---|---|
| NXDOMAIN | DNS | Resolver response, record và zone |
| Kết nối timeout | Network/TCP/LB | Route, firewall, listener, target |
| Certificate name mismatch | TLS/SNI | SAN, hostname, SNI và listener binding |
| Certificate expired | PKI/edge | NotAfter, renewal event, loaded certificate |
| 404 | Gateway/application | Host/path rule, rewrite và backend |
| 502/503 | Proxy/LB/backend | Target health, endpoint, upstream connection |
| 504 | Proxy/backend/dependency | Upstream timeout, latency và dependency |
| Chỉ IPv6 lỗi | DNS/network/edge | AAAA, IPv6 listener và route |
| Chỉ một region lỗi | Regional edge/origin | DNS answer, edge config, origin health |
| mTLS handshake failure | PKI/mesh | Trust bundle, client identity, expiry và TLS mode |

Không kết luận chỉ từ một status code. Ví dụ 503 có thể do gateway không có healthy target, nhưng cũng có thể do ứng dụng chủ động trả 503 khi dependency chưa sẵn sàng. Cần correlation ID và log của các hop để xác định nguồn response.

## 17. Quan sát và bằng chứng sau triển khai

Kiểm thử đường truy cập nên tạo bằng chứng có thể gắn với release. Một report hữu ích ghi lại:

- Release ID, commit, artifact digest và config revision.
- Hostname, port, protocol và vantage point.
- DNS resolver, record type, answer và TTL.
- Destination IP và network family.
- TLS version, ALPN, certificate subject/SAN, issuer, serial và expiry.
- Kết quả chain/hostname verification.
- Route hoặc backend/version được chọn nếu có thể xác định.
- HTTP status, response time, request ID và kết quả nghiệp vụ.
- Thời điểm kiểm tra và số lần lặp.
- Kết quả pass/fail cùng giới hạn hoặc ngoại lệ.

Các chỉ số nên quan sát:

| Tín hiệu | Mục tiêu |
|---|---|
| DNS resolution latency/failure | Phát hiện lỗi resolver và record |
| TCP connect time | Phát hiện network hoặc listener chậm |
| TLS handshake failure | Phát hiện certificate, SNI hoặc protocol lỗi |
| Certificate expiry horizon | Phát hiện nguy cơ hết hạn |
| LB target health | Biết backend có được nhận traffic |
| Route distribution | Xác minh canary/blue-green weight |
| HTTP error rate theo hop/version | Khoanh vùng backend hoặc gateway |
| Synthetic success theo vantage point | Phản ánh đường truy cập từ client |
| p95/p99 end-to-end latency | Phát hiện suy giảm toàn tuyến |

Không đưa private key, token, cookie hoặc dữ liệu cá nhân vào report. Certificate fingerprint và serial thường hữu ích để xác định certificate đang được phục vụ mà không cần lưu nội dung nhạy cảm của private key.

## 18. Ví dụ: sau rollout, một số client nhận certificate sai

Một release cập nhật ingress và thay certificate cho **api.example.com**. Pod ứng dụng Ready, GitOps báo cấu hình đã đồng bộ, nhưng một số client báo lỗi hostname hoặc certificate cũ.

**Bước 1 — Xác định phạm vi:** lỗi chỉ xuất hiện ở một region và một số resolver. Các client khác vẫn hoạt động.

**Bước 2 — Kiểm tra DNS:** resolver của region lỗi trả một địa chỉ load balancer cũ do record cache chưa hết TTL. Địa chỉ mới đã được cập nhật trong authoritative DNS.

**Bước 3 — Kiểm tra TLS:** kết nối đến IP cũ với SNI **api.example.com** cho thấy certificate cũ vẫn còn được gắn ở listener cũ. Certificate mới trên ingress không ảnh hưởng listener đó vì TLS kết thúc tại load balancer.

**Bước 4 — Xác định owner:** đội platform sở hữu listener và DNS; đội ứng dụng chỉ sở hữu ingress route. Việc cập nhật manifest ingress không thay đổi certificate ở edge load balancer.

**Bước 5 — Khắc phục:** cập nhật certificate tại đúng listener, xác minh chain/SAN từ các vantage point và kiểm tra lại DNS sau khi cache cập nhật. Giữ endpoint cũ trong thời gian chuyển tiếp nếu kiến trúc cho phép.

**Bước 6 — Xác minh:** chạy synthetic checks từ Internet và region bị ảnh hưởng, kiểm tra serial/expiry certificate được phục vụ, HTTP route và backend version. Ghi kết quả theo release ID.

Tình huống này cho thấy readiness và GitOps sync không chứng minh toàn bộ public access path đã đúng. Cần kiểm tra đúng điểm kết thúc TLS và đúng thành phần sở hữu DNS/listener.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ curl endpoint từ trong cluster | Bỏ qua DNS public, CDN, LB và client trust store | Test từ vantage point giống người dùng |
| Kết nối bằng IP mà không gửi SNI | Nhận certificate mặc định hoặc route sai | Dùng hostname và SNI đúng |
| Bỏ qua xác minh TLS để probe pass | Che lỗi certificate và mở đường cho MITM | Giữ verify hostname và chain |
| Chỉ kiểm tra ngày hết hạn | Certificate có thể sai SAN hoặc thiếu chain | Kiểm tra đầy đủ chain, SAN, EKU và listener |
| Cập nhật secret nhưng không xác minh listener reload | Edge tiếp tục phục vụ certificate cũ | Kiểm tra handshake thực tế sau rotation |
| Chỉ kiểm tra A record | Client IPv6 vẫn có thể lỗi | Kiểm tra cả A và AAAA |
| Giả định DNS update có hiệu lực tức thời | Một số client tiếp tục dùng IP cũ | Tính TTL, cache và connection lifetime |
| Dùng health check không giống traffic thật | Target healthy nhưng request thực tế lỗi | Dùng path/protocol/host phù hợp và synthetic flow |
| Không kiểm tra rewrite và rule priority | Request đến sai backend hoặc 404 | Kiểm thử host/path/method cụ thể |
| Chỉ kiểm tra edge TLS | Lỗi re-encryption hoặc mTLS ở hop sau bị bỏ sót | Kiểm tra mọi TLS termination point |
| Coi GitOps Synced là release thành công | Routing, certificate hoặc nghiệp vụ có thể vẫn lỗi | Kết hợp sync, health và real-path verification |
| Không lưu vantage point và release ID | Khó tái hiện và so sánh trước/sau | Gắn bằng chứng với môi trường và release |

## 20. Checklist kiểm thử đường truy cập, certificate và routing

### DNS và network

- [ ] Hostname đúng với môi trường và người dùng mục tiêu.
- [ ] A, AAAA, CNAME và CAA được kiểm tra khi phù hợp.
- [ ] Resolver, TTL, cache và split-horizon được xác minh.
- [ ] TCP listener, firewall, route và port hoạt động từ vantage point thực.
- [ ] IPv4, IPv6, VPN và public/private path được kiểm tra theo phạm vi.

### TLS và certificate

- [ ] SAN khớp hostname và SNI chọn đúng certificate.
- [ ] Chain có đủ intermediate và được trust store chấp nhận.
- [ ] Validity, EKU, key usage và policy thuật toán đạt yêu cầu.
- [ ] TLS version và ALPN phù hợp client.
- [ ] mTLS xác minh cả server identity và client identity nếu áp dụng.
- [ ] Certificate mới đã được nạp tại mọi listener/edge cần thiết.
- [ ] Renewal, expiry alert và revocation procedure được kiểm tra.

### Routing và backend

- [ ] Listener, target group, port và protocol đúng.
- [ ] Host/path/method/rewrite/redirect rule hoạt động đúng.
- [ ] Kubernetes Service selector và EndpointSlice có endpoint Ready.
- [ ] NetworkPolicy và service mesh policy cho phép đúng luồng.
- [ ] Canary/blue-green weight, sticky session và connection draining được xác minh.
- [ ] Health check phản ánh đúng khả năng phục vụ của backend.

### Verification và bằng chứng

- [ ] Synthetic test chạy từ các vantage point đại diện.
- [ ] Request đi qua hostname và đường truy cập thật.
- [ ] HTTP response và business flow đạt yêu cầu.
- [ ] DNS, connect, TLS, route, backend version và latency được ghi nhận.
- [ ] Kết quả gắn với release ID, artifact digest và config revision.
- [ ] Secret, private key, token và dữ liệu cá nhân không xuất hiện trong report.

## 21. Kết luận

Kiểm thử đường truy cập thực cần xác minh toàn bộ chuỗi từ client đến backend. DNS phải trả đúng đích; network và listener phải cho phép kết nối; TLS phải chọn đúng certificate và xác minh được chain; routing phải chọn đúng host, path và backend; health check và ứng dụng phải chứng minh khả năng phục vụ.

Certificate có thể được cập nhật trong secret store nhưng chưa được nạp ở load balancer; GitOps có thể báo Synced trong khi route public vẫn trỏ đến endpoint cũ; Pod có thể Ready nhưng client IPv6 hoặc client qua VPN vẫn thất bại. Vì vậy, cần kiểm tra từ đúng vantage point, theo từng hop và gắn bằng chứng với release. Khi DNS, TLS, routing và synthetic verification được thực hiện cùng nhau, đội ngũ có thể xác nhận thay đổi triển khai thực sự tiếp cận được người dùng qua đường đi dự kiến.
