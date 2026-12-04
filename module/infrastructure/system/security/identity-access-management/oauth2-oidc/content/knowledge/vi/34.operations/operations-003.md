# Đồng bộ thời gian, TLS, DNS và kết nối mạng

OAuth 2.0 và OpenID Connect (OIDC) phụ thuộc vào nhiều dịch vụ phối hợp qua mạng: ứng dụng khách, authorization server, token endpoint, JWKS endpoint, introspection endpoint, resource server và đôi khi cả API gateway hoặc reverse proxy. Một lỗi tưởng như hạ tầng, chẳng hạn đồng hồ lệch, chứng thư TLS hết hạn, DNS trỏ sai hoặc firewall chặn một endpoint, có thể làm đăng nhập thất bại, token không xác minh được hoặc API từ chối request.

Vận hành một hệ thống OAuth/OIDC vì vậy cần kiểm tra đồng thời bốn nền tảng:

- **Thời gian:** các máy phải có đồng hồ đủ chính xác để đánh giá thời hạn token, nonce, timestamp và chứng thư.
- **TLS:** các thành phần phải xác minh đúng danh tính máy chủ và bảo vệ dữ liệu trên đường truyền.
- **DNS:** tên miền của issuer và các endpoint phải phân giải tới đúng hệ thống trong từng môi trường.
- **Kết nối mạng:** ứng dụng phải truy cập được đúng endpoint, qua đúng proxy và chính sách mạng, với timeout và retry phù hợp.

Các kiểm tra này có quan hệ với nhau. DNS phân giải sai có thể dẫn tới kết nối TLS tới máy chủ không đúng; đồng hồ lệch có thể khiến chứng thư hợp lệ bị xem là chưa có hiệu lực hoặc đã hết hạn; proxy có thể thay đổi đường đi hoặc TLS termination; firewall có thể khiến JWKS không cập nhật và token ký bằng khóa mới bị từ chối.

Bài học trình bày cách thiết kế, giám sát và xử lý sự cố thời gian, TLS, DNS và kết nối mạng trong hệ thống OAuth 2.0/OIDC, áp dụng cho ứng dụng web, mobile, backend và dịch vụ.

Sau bài học, người học có thể:

- Giải thích tác động của clock skew đối với token, ID token, nonce và chứng thư TLS.
- Thiết kế đồng bộ thời gian và khoảng sai lệch chấp nhận được.
- Kiểm tra TLS certificate chain, hostname, SNI, trust store và vòng đời chứng thư.
- Giải thích vai trò của DNS, TTL, split-horizon DNS và discovery metadata.
- Xác định các endpoint OAuth/OIDC cần kết nối và chính sách egress tương ứng.
- Chẩn đoán lỗi timeout, connection refused, DNS failure, TLS handshake và HTTP response.
- Thiết kế timeout, retry, cache JWKS và giám sát mà không làm suy yếu kiểm tra bảo mật.

## 1. Các thành phần cần kết nối trong OAuth/OIDC

Một triển khai có thể có nhiều luồng mạng khác nhau. Khi vận hành, cần lập bản đồ endpoint theo vai trò thay vì chỉ kiểm tra trang đăng nhập.

| Thành phần | Kết nối thường gặp | Mục đích |
|---|---|---|
| Authorization endpoint | Browser hoặc external user-agent đến issuer | Đăng nhập, consent và authorization request |
| Token endpoint | Client/backend đến authorization server | Đổi authorization code, refresh token hoặc lấy token theo grant |
| Discovery metadata | Client/backend đến issuer metadata URL | Lấy endpoint và capability được công bố |
| JWKS endpoint | Client/resource server đến issuer | Lấy public key xác minh JWT |
| Introspection endpoint | Resource server đến authorization server | Kiểm tra trạng thái opaque token hoặc token theo chính sách |
| Revocation endpoint | Client đến authorization server | Yêu cầu thu hồi token |
| UserInfo endpoint | OIDC client đến OpenID Provider | Lấy claim người dùng theo access token |
| Resource API | Client đến resource server | Truy cập dữ liệu hoặc thực hiện nghiệp vụ |
| Logout endpoint | Browser/client đến OpenID Provider | Kết thúc phiên theo luồng logout hỗ trợ |

Không phải hệ thống nào cũng triển khai mọi endpoint. Client phải dùng metadata hoặc cấu hình tin cậy để biết endpoint được hỗ trợ. Không tự đoán URL bằng cách ghép chuỗi từ issuer hoặc dùng endpoint do callback không tin cậy cung cấp.

Một sơ đồ đơn giản:

~~~mermaid
flowchart TD
    B[Browser / Mobile app] -->|HTTPS| AUTH[Authorization endpoint]
    C[Backend / OAuth client] -->|HTTPS| DISC[Discovery metadata]
    C -->|HTTPS| TOK[Token endpoint]
    RS[Resource server] -->|HTTPS| JWKS[JWKS endpoint]
    RS -->|HTTPS khi cần| INT[Introspection endpoint]
    C -->|HTTPS| REV[Revocation endpoint]
    C -->|HTTPS| API[Resource API]
    AUTH --> IDP[Identity and consent services]
    TOK --> IDP
    JWKS --> IDP
~~~

Trong thực tế, một số endpoint có thể nằm sau API gateway, CDN, WAF hoặc service mesh. Bản đồ vận hành cần ghi rõ hostname, port, giao thức, nguồn gọi, đích đến, môi trường và người chịu trách nhiệm. Việc ghi hostname và vai trò thường hữu ích hơn việc chỉ lưu một danh sách IP, vì địa chỉ IP có thể thay đổi do DNS, load balancer hoặc CDN.

## 2. Đồng bộ thời gian và clock skew

OAuth/OIDC dùng thời gian để xác định token và một số thông điệp có còn hợp lệ không. Các claim quan trọng gồm:

- exp: thời điểm token hết hạn.
- nbf: thời điểm token bắt đầu có hiệu lực.
- iat: thời điểm token được phát hành.
- auth_time: thời điểm người dùng được xác thực trong OIDC, nếu có.
- nonce và các timestamp trong một số proof hoặc giao thức liên quan.

TLS cũng kiểm tra thời hạn chứng thư qua notBefore và notAfter. Nếu đồng hồ máy chủ lệch nhiều, một chứng thư đúng có thể bị xem là chưa có hiệu lực hoặc đã hết hạn.

### 2.1. Ví dụ token bị từ chối do đồng hồ lệch

Giả sử authorization server phát hành access token với exp là 10:05 UTC. Resource server có đồng hồ chạy nhanh hơn 4 phút và đang hiển thị 10:06 UTC, trong khi thời gian thực là 10:02 UTC. Resource server có thể kết luận token đã hết hạn sớm hơn thực tế.

Ngược lại, nếu đồng hồ resource server chạy chậm, nó có thể tiếp tục chấp nhận token sau thời điểm hết hạn thực tế. Điều này mở rộng cửa sổ sử dụng credential và làm suy yếu chính sách thời hạn.

Clock skew có thể xuất hiện giữa:

- Máy chủ authorization server.
- Máy chủ resource server.
- Backend và worker.
- Container host và container runtime.
- Thiết bị người dùng.
- Hệ thống log, tracing và monitoring.
- Proxy, gateway hoặc thiết bị bảo mật thực hiện kiểm tra TLS.

### 2.2. Đồng bộ bằng NTP

Máy chủ và hạ tầng nên đồng bộ thời gian bằng nguồn NTP tin cậy hoặc dịch vụ đồng bộ thời gian do nền tảng cloud cung cấp. Trong môi trường lớn, có thể triển khai một nhóm time source nội bộ lấy thời gian từ upstream đáng tin cậy để các máy trong mạng đồng bộ thống nhất.

Các nguyên tắc vận hành:

- Chọn nguồn thời gian có tính sẵn sàng và độ tin cậy phù hợp.
- Đồng bộ cả host chạy container, VM, database, gateway và node ứng dụng.
- Theo dõi độ lệch thời gian so với time source.
- Cảnh báo khi offset vượt ngưỡng vận hành.
- Kiểm tra trạng thái đồng bộ sau khi máy khởi động hoặc resume từ sleep.
- Không để mỗi dịch vụ tự dùng một nguồn thời gian không được quản lý.
- Với hệ thống phân tán, duy trì UTC cho log và timestamp nội bộ; chỉ chuyển timezone ở lớp hiển thị.

NTP đồng bộ đồng hồ hệ thống; ứng dụng không nên tự cộng trừ thời gian theo cảm tính để sửa token validation. Nếu cần điều chỉnh clock, thực hiện tại lớp hệ điều hành hoặc nền tảng quản lý thời gian.

### 2.3. Cấu hình clock skew có giới hạn

Một số thư viện xác minh token cho phép đặt leeway để dung nạp sai lệch nhỏ giữa đồng hồ các máy. Ví dụ, hệ thống có thể chấp nhận một khoảng sai lệch vài chục giây tùy yêu cầu và độ chính xác của hạ tầng.

Leeway cần được giới hạn và ghi nhận rõ:

- Khoảng chấp nhận phải nhỏ hơn nhiều so với thời hạn token.
- Không dùng leeway lớn để che lỗi NTP.
- Dùng cùng chính sách nhất quán ở các resource server.
- Theo dõi số lần token được chấp nhận nhờ leeway nếu thư viện cung cấp telemetry.
- Kiểm thử cả token vừa hết hạn, chưa tới nbf và token có iat bất thường.

Không được bỏ qua exp hoặc nbf khi phát hiện clock skew. Nếu đồng hồ lệch vượt mức, xử lý sự cố đồng bộ thời gian và cân nhắc từ chối an toàn các request nhạy cảm.

### 2.4. Kiểm tra thời gian trong OIDC

Với ID token, client cần kiểm tra exp và các điều kiện thời gian theo OIDC. Nếu yêu cầu max_age, client cũng cần đánh giá auth_time theo chính sách. Nonce không phải timestamp; nó là giá trị liên kết ID token với authorization request. Tuy vậy, transaction lưu nonce cũng cần thời hạn và trạng thái sử dụng rõ ràng để ngăn response cũ được dùng lại.

Với DPoP proof, claim iat được dùng để giới hạn thời gian proof có thể được chấp nhận. Clock skew quá lớn có thể làm proof hợp lệ bị từ chối hoặc buộc server mở cửa sổ thời gian quá rộng. Hệ thống DPoP cần đồng bộ thời gian và kiểm tra replay độc lập bằng jti/cache.

### 2.5. Kiểm tra thời gian và chứng thư TLS

Chứng thư X.509 có khoảng hiệu lực. Nếu đồng hồ máy khách hoặc máy chủ sai:

- Chứng thư chưa tới notBefore có thể bị từ chối.
- Chứng thư đã qua notAfter có thể bị xem là hết hạn.
- OCSP response hoặc CRL có timestamp cũ/mới bất thường có thể bị xử lý sai.
- Log sự cố ở các máy có thời gian khác nhau khiến việc dựng lại thứ tự sự kiện khó khăn.

Khi chẩn đoán lỗi certificate validity, kiểm tra thời gian hệ thống trước khi thay chứng thư hoặc sửa trust store.

## 3. TLS và xác minh danh tính endpoint

TLS bảo vệ tính bí mật và toàn vẹn của dữ liệu truyền qua mạng, đồng thời xác thực máy chủ dựa trên chứng thư. OAuth/OIDC thường mang authorization code, access token, refresh token và thông tin danh tính qua HTTP, vì vậy endpoint cần được truy cập bằng HTTPS và xác minh chứng thư đúng cách.

### 3.1. Kiểm tra certificate chain

Khi kết nối HTTPS, client xác minh chuỗi chứng thư từ leaf certificate tới một trust anchor được tin cậy. Kiểm tra thường gồm:

- Chữ ký và đường dẫn chứng thư hợp lệ.
- Chứng thư còn trong thời hạn.
- Hostname đích khớp Subject Alternative Name (SAN).
- Key usage và extended key usage phù hợp với mục đích server authentication.
- CA trung gian và root CA nằm trong trust store được quản trị.
- Chính sách revocation được áp dụng theo môi trường và mức rủi ro.
- Thuật toán và độ dài khóa đáp ứng baseline bảo mật hiện hành.

Không tắt certificate validation để xử lý lỗi tạm thời. Không cài một CA không rõ nguồn gốc vào trust store dùng chung chỉ để làm cho kết nối thành công.

### 3.2. Hostname verification, SNI và SAN

Chứng thư phải xác thực đúng hostname mà client đang kết nối. Ví dụ, nếu client gọi:

~~~text
https://login.example.com/oauth/token
~~~

thì chứng thư phải hợp lệ cho login.example.com theo SAN. Một chứng thư hợp lệ cho api.example.com không tự động hợp lệ cho login.example.com.

SNI (Server Name Indication) cho phép client cho server biết hostname dự kiến trong TLS handshake, đặc biệt khi nhiều domain dùng chung một IP. Nếu proxy hoặc client không gửi đúng SNI, server có thể trả chứng thư mặc định cho hostname khác, gây lỗi hostname mismatch.

Các bước kiểm tra:

- Xác định hostname trong URL endpoint đã cấu hình.
- Kiểm tra DNS phân giải hostname đó.
- Kiểm tra SNI được gửi đúng.
- Kiểm tra SAN trong leaf certificate có hostname phù hợp.
- Xác minh client thực hiện hostname verification, không chỉ kiểm tra chuỗi CA.

Không dùng IP thay hostname trong cấu hình OAuth/OIDC trừ khi chứng thư và giao thức được thiết kế rõ cho IP đó. Hostname còn tham gia discovery, issuer comparison và audience/resource configuration.

### 3.3. Trust store và CA nội bộ

Một số tổ chức dùng CA nội bộ cho dịch vụ private hoặc TLS interception. Khi đó cần phân phối trust anchor theo quy trình quản trị, xác định rõ thành phần nào được phép tin CA đó và kiểm tra tác động của việc thay đổi CA.

Nếu proxy thực hiện TLS interception, ứng dụng có thể nhìn thấy chứng thư do proxy phát hành thay vì chứng thư gốc của issuer. Điều này làm thay đổi ranh giới tin cậy và có thể ảnh hưởng đến certificate pinning, mTLS và xác minh endpoint. Chỉ sử dụng interception khi tổ chức đã đánh giá và phê duyệt kiến trúc, đồng thời bảo vệ private key CA và kiểm soát phạm vi.

Không thêm CA tùy tiện để xử lý lỗi. Một trust store quá rộng làm tăng số CA có thể phát hành chứng thư được client chấp nhận.

### 3.4. TLS version và cipher suites

Triển khai nên dùng các phiên bản TLS còn được hỗ trợ theo baseline của tổ chức và nền tảng, loại bỏ giao thức cũ hoặc cấu hình yếu. Quản trị TLS cần thống nhất giữa client, load balancer, API gateway và backend.

Khi gặp lỗi handshake, kiểm tra:

- Hai phía có phiên bản TLS chung không?
- Cipher suite và nhóm khóa có tương thích không?
- SNI có đúng không?
- Client certificate có được yêu cầu hoặc gửi đúng không?
- Trust store có đủ CA cần thiết không?
- Chứng thư có SAN và thời hạn hợp lệ không?
- Proxy có kết thúc TLS hoặc thay đổi handshake không?

TLS handshake thành công chỉ xác nhận kết nối được thiết lập theo cấu hình TLS. Ứng dụng vẫn phải xác minh issuer, audience, token signature, scope và authorization ở tầng OAuth/OIDC.

### 3.5. Mutual TLS và client certificate

Một số kiến trúc dùng mTLS để xác thực client hoặc ràng buộc access token với certificate. Khi đó, vận hành cần quản lý cả chứng thư server lẫn chứng thư client:

- Cấp phát certificate theo client/service hoặc thiết bị.
- Bảo vệ private key trong keystore, HSM hoặc secure hardware phù hợp.
- Xác minh certificate chain và mục đích sử dụng.
- Theo dõi thời hạn và tự động gia hạn có kiểm soát.
- Có quy trình thu hồi certificate bị lộ hoặc không còn được phép.
- Đảm bảo gateway/backend truyền thông tin certificate qua ranh giới tin cậy được bảo vệ.
- Đối với certificate-bound token, so sánh thumbprint chứng thư được xác minh với confirmation claim trong token.

Nếu mTLS bị terminate tại gateway, backend không được tin một header certificate do client bên ngoài tự gửi. Gateway phải loại bỏ header giả mạo và chuyển tiếp kết quả xác minh qua kênh nội bộ tin cậy.

## 4. DNS và discovery metadata

OAuth/OIDC dựa vào hostname ổn định để xác định issuer và các endpoint. DNS sai hoặc bị thao túng có thể khiến client kết nối nhầm máy chủ, không truy cập được JWKS hoặc nhận response từ một endpoint không đúng.

### 4.1. DNS phân giải endpoint

Khi client truy cập issuer, token endpoint hoặc JWKS URI, resolver chuyển hostname thành địa chỉ IP. Cần kiểm tra:

- Hostname có tồn tại trong đúng môi trường không?
- DNS record có trỏ tới địa chỉ mong muốn không?
- Resolver có trả kết quả nhất quán trong các subnet/VPC không?
- TTL có phù hợp với tốc độ thay đổi hạ tầng không?
- Có split-horizon DNS hoặc private zone không?
- Cache DNS ở host, container, JVM/runtime hoặc proxy có giữ kết quả cũ không?
- DNS search suffix có làm thay đổi hostname ngoài ý muốn không?

Không hardcode IP của issuer hoặc JWKS endpoint để né lỗi DNS. Địa chỉ có thể thay đổi do load balancer, CDN, failover hoặc triển khai vùng. Nếu buộc phải dùng static mapping trong môi trường kiểm thử, cần giới hạn phạm vi và không đưa nó vào cấu hình production lâu dài.

### 4.2. Split-horizon DNS

Một domain có thể trả IP khác nhau tùy nơi truy vấn:

- Client internet nhận địa chỉ public.
- Backend trong VPC nhận địa chỉ private.
- Máy ở mạng văn phòng nhận địa chỉ qua resolver nội bộ.

Đây là split-horizon DNS. Nó hữu ích cho private service, nhưng cần bảo đảm mọi kết quả vẫn dẫn tới đúng issuer và chứng thư hợp lệ cho cùng hostname.

Không đổi issuer URL thành hostname nội bộ riêng chỉ vì backend cần đi qua private network, nếu việc đó làm thay đổi issuer identifier hoặc metadata contract. Có thể dùng DNS view để cùng hostname phân giải tới endpoint phù hợp theo vị trí, trong khi issuer identifier vẫn nhất quán.

### 4.3. Discovery metadata và endpoint consistency

OIDC discovery metadata công bố issuer và các endpoint, thường gồm authorization_endpoint, token_endpoint, jwks_uri, userinfo_endpoint và các capability khác. Client nên lấy metadata từ issuer đã được cấu hình tin cậy và kiểm tra:

- Trường issuer trong metadata khớp chính xác issuer mong đợi.
- Các endpoint dùng HTTPS trong môi trường production.
- Hostname và trust chain của từng endpoint hợp lệ.
- jwks_uri có thể truy cập từ resource server.
- Các grant, response type, signing algorithm và capability được công bố phù hợp với client.
- Metadata được cache theo chính sách hợp lý và có thể làm mới khi cần.

Không tải metadata từ issuer do người dùng nhập tự do nếu không có quy trình onboarding, kiểm tra chống SSRF và phê duyệt. Nếu ứng dụng hỗ trợ dynamic issuer, cần xác minh domain ownership hoặc trust relationship theo quy trình riêng.

### 4.4. JWKS và xoay vòng khóa

Resource server cần truy cập JWKS endpoint để lấy public key xác minh JWT. Sự cố DNS hoặc mạng tới JWKS có thể xuất hiện khi issuer xoay vòng khóa và token mới dùng kid chưa có trong cache.

Một cách vận hành phù hợp:

1. Cache JWKS theo chính sách có giới hạn.
2. Khi gặp kid chưa biết, thử refresh JWKS từ jwks_uri tin cậy.
3. Giới hạn số lần refresh để tránh request storm.
4. Nếu khóa vẫn không tìm thấy hoặc chữ ký không hợp lệ, từ chối token.
5. Không lấy khóa từ URL tùy ý trong JWT header.
6. Theo dõi thời gian cập nhật JWKS và tỷ lệ token bị từ chối do unknown kid.

Nếu endpoint JWKS tạm thời không truy cập được, resource server có thể tiếp tục dùng khóa đã cache còn phù hợp theo chính sách. Không được chuyển sang bỏ qua chữ ký hoặc tin payload đã giải mã để duy trì dịch vụ.

### 4.5. TTL và cache DNS

TTL quá dài có thể khiến client tiếp tục dùng IP cũ sau khi endpoint chuyển vùng hoặc failover. TTL quá ngắn có thể làm tăng tải DNS và gây phụ thuộc nhiều hơn vào resolver.

Cần chọn TTL theo đặc tính hạ tầng, có kế hoạch cho failover và hiểu cách runtime cache DNS. Một số runtime hoặc proxy có cache riêng, không nhất thiết tuân theo TTL hệ điều hành. Khi thay đổi DNS, xác minh kết quả tại từng lớp thay vì chỉ kiểm tra từ máy quản trị.

## 5. Kết nối mạng, proxy và firewall

Một endpoint có thể phân giải DNS đúng và có chứng thư hợp lệ nhưng vẫn không truy cập được vì route, firewall, security group, network policy hoặc proxy.

### 5.1. Lập ma trận luồng mạng

Với mỗi kết nối, ghi rõ:

- Nguồn: browser, mobile app, backend, resource server hoặc gateway.
- Đích: hostname và port.
- Giao thức: HTTPS/TLS, DNS, NTP hoặc giao thức hạ tầng cần thiết.
- Hướng kết nối: inbound, outbound hoặc service-to-service.
- Môi trường: development, staging, production.
- Mục đích: authorization, token, JWKS, introspection, revocation hoặc API.
- Chủ sở hữu: nhóm quản lý endpoint và nhóm quản lý network policy.

Ví dụ:

| Nguồn | Đích | Mục đích | Kiểm soát |
|---|---|---|---|
| Browser | Authorization endpoint | Đăng nhập và consent | HTTPS, CSP/redirect policy phù hợp |
| Backend client | Token endpoint | Đổi code và refresh | Egress allowlist, TLS verification |
| Resource server | JWKS endpoint | Lấy khóa xác minh | Egress tới hostname issuer |
| Resource server | Introspection endpoint | Kiểm tra opaque token | TLS và client authentication |
| Client | Resource API | Gọi nghiệp vụ | HTTPS, API authorization |
| Server nodes | NTP source | Đồng bộ thời gian | Chỉ cho phép nguồn NTP tin cậy |

Firewall nên mở đúng luồng cần thiết, theo hostname hoặc dải địa chỉ được quản lý nếu nền tảng hỗ trợ. Tránh mở egress toàn bộ chỉ để khắc phục một endpoint bị chặn.

### 5.2. Proxy và biến môi trường

Backend có thể dùng HTTP proxy hoặc service mesh egress gateway. Cần biết thành phần nào thực hiện DNS resolution và TLS handshake:

- Proxy forward có thể phân giải hostname đích và thiết lập TLS.
- Reverse proxy có thể terminate TLS rồi kết nối tới backend.
- Service mesh có thể thay certificate hoặc áp dụng policy riêng.
- Một số thư viện có proxy configuration riêng, không dùng biến môi trường của hệ điều hành.

Kiểm tra các cấu hình proxy được phép và danh sách host bypass. Không đưa token hoặc secret vào URL proxy. Không bỏ qua proxy cho endpoint nhạy cảm nếu điều đó phá vỡ kiểm soát mạng đã được thiết kế.

Nếu proxy thực hiện TLS interception, xác minh certificate chain và ranh giới tin cậy đã được phê duyệt. Với mTLS hoặc certificate pinning, proxy có thể làm thay đổi hành vi và cần kiến trúc tương thích rõ ràng.

### 5.3. Timeout theo từng giai đoạn

Một request tới token endpoint có thể gồm DNS lookup, TCP connect, TLS handshake, gửi request và chờ response. Dùng một timeout chung quá lớn có thể khiến thread bị giữ lâu; timeout quá ngắn có thể tạo lỗi giả khi mạng có độ trễ bình thường.

Nên cấu hình và quan sát riêng:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout.
- Tổng deadline của request hoặc authorization transaction.

Tổng thời gian phải phù hợp với trải nghiệm người dùng và thời hạn code/token. Authorization code có thời hạn ngắn; retry quá lâu có thể khiến code hết hạn hoặc đã bị tiêu thụ. Với token request, cần xử lý cẩn thận trường hợp client timeout sau khi server đã xử lý code: không thể giả định request chưa được thực hiện và gửi lại vô hạn.

### 5.4. Retry và backoff

Không phải lỗi nào cũng nên retry:

| Lỗi | Hướng xử lý |
|---|---|
| DNS timeout tạm thời | Có thể retry giới hạn với backoff và jitter |
| TCP connect timeout | Retry giới hạn nếu request an toàn để thử lại |
| TLS certificate invalid | Không retry liên tục; xử lý trust/certificate |
| Hostname mismatch | Không bỏ xác minh; kiểm tra endpoint/SNI/DNS |
| HTTP 401/invalid_client | Kiểm tra credential và cấu hình; không retry vô hạn |
| HTTP 429 | Tuân thủ Retry-After và giới hạn tốc độ |
| HTTP 5xx | Retry có kiểm soát nếu thao tác và semantics cho phép |
| Authorization code invalid_grant | Không retry mù; xác định code hết hạn, đã dùng hoặc verifier sai |
| Token response timeout | Xác định trạng thái giao dịch; tránh đổi code lặp gây lỗi hoặc nhầm phiên |

Với thao tác không idempotent, retry có thể tạo tác động lặp. Token endpoint xử lý authorization code thường có semantics dùng một lần; nếu response bị mất sau khi code đã được tiêu thụ, client có thể phải khởi động authorization transaction mới thay vì tiếp tục gửi lại code.

### 5.5. Circuit breaker và bulkhead

Nếu issuer hoặc JWKS endpoint gặp sự cố, nhiều request đồng thời có thể làm hệ thống tạo một lượng lớn kết nối mới. Circuit breaker, giới hạn concurrency và cache có thể giảm hiệu ứng dây chuyền.

- Giới hạn số request đồng thời tới token, introspection và JWKS endpoint.
- Dùng cache có TTL và giới hạn refresh.
- Tránh mọi request đều refresh JWKS khi kid không tìm thấy.
- Phân tách thread pool hoặc connection pool cho các dịch vụ quan trọng.
- Dùng circuit breaker cho lỗi mạng lặp lại, nhưng không coi token chưa xác minh là hợp lệ khi circuit mở.
- Đặt thời gian phục hồi và half-open probe phù hợp.

Circuit breaker bảo vệ tài nguyên hệ thống; nó không phải lý do để bỏ qua kiểm tra token hoặc cấp quyền khi authorization server không truy cập được.

## 6. Kiểm tra vận hành theo từng lớp

Khi đăng nhập hoặc API thất bại, chẩn đoán theo lớp giúp tìm đúng nguyên nhân. Không nên bắt đầu bằng việc tắt TLS verification, tăng clock skew hoặc bỏ qua signature.

### 6.1. Lớp thời gian

Kiểm tra:

- Đồng hồ UTC trên host và container.
- Trạng thái đồng bộ NTP.
- Offset so với nguồn thời gian.
- Thời gian phát hành và hết hạn token.
- Thời hạn chứng thư TLS.
- Timestamp của log giữa các thành phần.

Nếu chỉ một node có clock lệch, load balancer có thể khiến lỗi xuất hiện ngẫu nhiên theo request. So sánh node ID và timestamp để xác định phạm vi.

### 6.2. Lớp DNS

Kiểm tra:

- Hostname endpoint trong metadata.
- DNS record từ đúng network namespace hoặc container.
- IP trả về, TTL và resolver được sử dụng.
- Split-horizon view và private DNS zone.
- DNS cache tại runtime, proxy hoặc sidecar.
- Thay đổi gần đây trong record hoặc service discovery.

Nếu một node phân giải khác các node còn lại, kiểm tra resolver configuration, search suffix và cache trước khi thay issuer URL.

### 6.3. Lớp TCP và route

Kiểm tra:

- Route tới IP đích.
- Firewall/security group/network policy.
- Port có đang lắng nghe không.
- Kết nối bị timeout hay bị từ chối ngay.
- NAT hoặc egress gateway có giới hạn kết nối không.
- Connection pool có cạn hoặc giữ connection stale không.

Timeout thường cho thấy không nhận được phản hồi trong thời hạn; connection refused thường cho thấy đích hoặc thiết bị trung gian chủ động từ chối kết nối. Đây là tín hiệu chẩn đoán, không phải kết luận duy nhất.

### 6.4. Lớp TLS

Kiểm tra:

- TLS version và cipher compatibility.
- SNI và hostname.
- Certificate chain, SAN, validity và trust store.
- Client certificate nếu dùng mTLS.
- TLS termination ở proxy/gateway.
- OCSP/CRL hoặc chính sách certificate revocation khi áp dụng.

Nếu TLS handshake thất bại, chưa cần kiểm tra scope hoặc authorization; request có thể chưa tới tầng ứng dụng.

### 6.5. Lớp HTTP và OAuth/OIDC

Sau khi DNS, TCP và TLS thành công, kiểm tra:

- HTTP status và response body theo mức log an toàn.
- Endpoint path và HTTP method.
- Client authentication và grant type.
- redirect_uri có khớp không.
- PKCE verifier có thuộc transaction hiện tại không.
- Token có issuer, audience, exp và signature phù hợp không.
- JWKS cache có chứa kid cần thiết không.
- Introspection response có active và đúng audience không.
- Resource server có scope và quyền trên tài nguyên không.

Không ghi authorization code, client secret, access token, refresh token hoặc ID token nguyên vẹn vào log khi điều tra.

## 7. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| Token báo expired dù vừa nhận | Clock của resource server chạy nhanh | NTP status, UTC offset, exp và thời điểm request |
| Token chưa có hiệu lực | Clock lệch hoặc nbf ở tương lai | Thời gian máy, nbf, leeway |
| ID token bị từ chối ngẫu nhiên | Các node có thời gian hoặc JWKS cache khác nhau | So sánh node, clock và cache version |
| TLS certificate expired | Chứng thư hết hạn hoặc clock sai | notAfter, UTC time, certificate deployment |
| Hostname mismatch | DNS/SNI/endpoint sai hoặc chứng thư không có SAN | URL, DNS answer, SNI và SAN |
| Unknown kid | JWKS chưa refresh hoặc issuer vừa xoay khóa | jwks_uri, DNS, egress và cache refresh |
| Discovery timeout | DNS, proxy, firewall hoặc issuer không sẵn sàng | Resolve, connect, TLS, HTTP timing |
| Connection refused | Port không mở hoặc service/proxy từ chối | Route, listener, firewall, gateway |
| Connection timeout | Packet bị drop, route lỗi hoặc egress policy | Network path, security group, proxy |
| Token endpoint trả 401 | Client authentication sai hoặc client không được phép | client_id, auth method, secret/certificate |
| Token endpoint trả invalid_grant | Code hết hạn/đã dùng, redirect_uri hoặc PKCE sai | Transaction record, verifier, code state |
| Introspection không truy cập được | Egress hoặc service credentials sai | DNS/TLS, auth, timeout, endpoint policy |
| Mobile login chỉ lỗi ở một mạng | Captive portal, DNS filtering hoặc proxy | Network path, browser TLS, resolver |
| mTLS lỗi sau gia hạn | Client và server dùng certificate binding khác nhau | Certificate chain và token cnf thumbprint |

Bảng này giúp khoanh vùng; cần đối chiếu log ở client, gateway, authorization server và resource server để xác định nguyên nhân thật.

## 8. Cache và tính sẵn sàng của các endpoint

Không phải mọi endpoint cần được gọi trong mỗi request. Cache phù hợp giảm độ trễ và giảm phụ thuộc mạng, nhưng cache phải có giới hạn và quy tắc cập nhật.

### 8.1. Discovery metadata

Metadata thường thay đổi ít hơn token. Client có thể cache theo HTTP cache header hoặc chính sách cấu hình. Cần có cơ chế làm mới khi endpoint thay đổi và không chấp nhận metadata từ issuer khác.

Nếu metadata không truy cập được tạm thời, có thể dùng bản cache còn hợp lệ theo chính sách. Không dùng bản metadata không rõ nguồn gốc hoặc bỏ qua issuer comparison.

### 8.2. JWKS

Cache public key theo issuer và kid. Khi nhận token có kid chưa biết:

- Thử refresh JWKS một cách giới hạn.
- Coalesce các request refresh đồng thời.
- Không để mỗi request lỗi tạo một lần tải JWKS.
- Không dùng khóa từ issuer khác chỉ vì cùng kid.
- Từ chối token nếu không thể xác minh bằng khóa tin cậy.

Khi issuer xoay vòng khóa, nên có giai đoạn overlap: public key mới được công bố trước khi token mới được ký bằng key đó; key cũ được giữ đủ lâu để xác minh token cũ còn hạn. Đây là trách nhiệm phối hợp giữa issuer và resource server.

### 8.3. Introspection

Opaque token thường cần introspection để biết trạng thái. Cache introspection có thể giảm tải, nhưng làm tăng thời gian token đã thu hồi vẫn được chấp nhận. TTL phải cân bằng giữa hiệu năng và yêu cầu thu hồi.

Với endpoint nhạy cảm hoặc quyền thay đổi nhanh, dùng TTL ngắn hơn hoặc kiểm tra trạng thái hiện tại. Không cache response active lâu hơn thời hạn token và không bỏ qua audience/resource context.

### 8.4. DNS và connection pool

DNS cache và connection pool có thể làm thay đổi hành vi sau khi endpoint chuyển IP. Cần biết runtime cache DNS bao lâu và connection keep-alive có giữ kết nối tới node cũ không.

Khi failover, kiểm tra cả DNS TTL lẫn connection pool. Chỉ flush DNS có thể không đóng connection đã được thiết lập; ngược lại, đóng toàn bộ connection đồng thời có thể tạo connection storm. Thực hiện thay đổi theo kế hoạch và theo dõi tỷ lệ lỗi.

## 9. Quan sát và cảnh báo

Một hệ thống OAuth/OIDC vận hành tốt cần telemetry phân biệt lỗi hạ tầng với lỗi giao thức. Nên đo:

- NTP offset và trạng thái đồng bộ của từng node.
- TLS handshake failure theo endpoint và nguyên nhân.
- Certificate expiry horizon và ngày gia hạn dự kiến.
- DNS resolution latency, error rate và kết quả theo resolver.
- TCP connect latency, timeout và connection refused.
- HTTP latency và status code theo endpoint.
- Discovery metadata refresh result.
- JWKS cache hit/miss, refresh success và unknown kid.
- Introspection latency, error rate và cache age.
- Token validation failure theo nhóm lý do: issuer, audience, signature, exp, nbf hoặc key.
- Token endpoint error theo nhóm OAuth error, không ghi token hoặc secret.
- Tỷ lệ authorization transaction thất bại do callback, state hoặc PKCE.

### 9.1. Log an toàn

Log nên có:

- Correlation ID hoặc transaction ID không mang khả năng xác thực.
- Service/node ID và môi trường.
- Endpoint hostname đã cấu hình, không cần ghi full URL chứa query nhạy cảm.
- Thời điểm UTC và duration theo từng giai đoạn.
- Error category và status code.
- Kết quả kiểm tra certificate/issuer ở dạng mã lỗi.
- Kid hoặc fingerprint public key nếu chính sách cho phép và hữu ích cho điều tra.

Không log:

- Authorization code.
- Access token, refresh token hoặc ID token nguyên vẹn.
- Client secret hoặc private key.
- DPoP proof đầy đủ nếu chứa thông tin nhạy cảm hoặc có khả năng phát lại trong thời gian còn hiệu lực.
- Cookie phiên, PKCE verifier hoặc recovery secret.
- URL callback chứa code hoặc state nếu có thể liên kết với giao dịch.

### 9.2. Cảnh báo vận hành

Một số cảnh báo hữu ích:

- Clock offset vượt ngưỡng hoặc NTP mất đồng bộ.
- Chứng thư sắp hết hạn.
- JWKS refresh thất bại hoặc unknown kid tăng đột biến.
- DNS lookup latency/error tăng.
- TLS handshake failure tăng sau khi thay certificate hoặc proxy.
- Token endpoint 5xx/timeout tăng.
- Introspection error tăng hoặc cache age vượt giới hạn.
- Tỷ lệ token invalid do exp tăng bất thường ở một node.
- Một tenant hoặc issuer có lỗi cao hơn các tenant khác.

Cảnh báo cần gắn với endpoint, issuer, node và môi trường để nhóm vận hành khoanh vùng nhanh.

## 10. Quy trình xử lý sự cố

Khi có sự cố đăng nhập hoặc API, thực hiện theo thứ tự sau:

1. Xác định phạm vi: một người dùng, một tenant, một issuer, một node hay toàn hệ thống.
2. Ghi lại correlation ID, thời điểm UTC và endpoint liên quan; không thu thập token nguyên vẹn.
3. Kiểm tra clock offset của các thành phần trong đường đi.
4. Kiểm tra DNS resolution từ đúng máy/container/network namespace.
5. Kiểm tra route, firewall, proxy và khả năng TCP connect.
6. Kiểm tra TLS handshake, hostname, SNI, chain và certificate validity.
7. Kiểm tra HTTP status, endpoint path và OAuth error.
8. Kiểm tra metadata/JWKS/introspection cache và trạng thái xoay vòng khóa.
9. Kiểm tra token claim và chính sách validation sau khi các lớp kết nối đã hoạt động.
10. Khôi phục dịch vụ bằng thay đổi có kiểm soát, xác minh lại và ghi nhận nguyên nhân gốc.

Không thực hiện các biện pháp làm suy yếu bảo mật như tắt hostname verification, chấp nhận mọi CA, bỏ qua chữ ký JWT, tăng leeway lên mức lớn, dùng token hết hạn hoặc chuyển token sender-constrained thành bearer để làm cho hệ thống “chạy lại”.

### 10.1. Ví dụ xử lý unknown kid

Một issuer vừa xoay vòng signing key. Resource server nhận JWT có kid mới nhưng JWKS cache vẫn chỉ có khóa cũ.

Quy trình:

- Xác minh issuer trong token khớp issuer đã cấu hình.
- Kiểm tra JWKS URI lấy từ metadata tin cậy.
- Kiểm tra DNS và TLS tới JWKS endpoint.
- Refresh JWKS một lần theo cơ chế coalescing.
- Xác minh chữ ký bằng key mới nếu key đã được công bố.
- Nếu không tìm thấy key hoặc không thể xác minh, từ chối token và phát cảnh báo.
- Phối hợp issuer kiểm tra thứ tự publish key, bắt đầu ký bằng key mới và giữ key cũ.

Không dùng public key từ token header, không chấp nhận payload chỉ vì issuer được tin cậy và không vô hiệu hóa signature verification.

### 10.2. Ví dụ token expired không nhất quán

Một số request tới node A thành công, nhưng node B trả token expired. Kiểm tra phát hiện đồng hồ node B chạy nhanh hơn các node còn lại.

Cách xử lý:

- So sánh UTC time và NTP offset của A/B.
- Khôi phục đồng bộ thời gian của B.
- Kiểm tra lại token validation với cùng một token và cùng thời điểm thực tế.
- Đặt cảnh báo clock offset để phát hiện tái diễn.
- Không tăng leeway lớn để che lỗi node B.

## 11. Checklist vận hành trước khi phát hành

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Endpoint inventory | Đã liệt kê authorization, token, JWKS, introspection, revocation, UserInfo và API cần dùng? |
| Time sync | Host, container, VM, gateway và worker có đồng bộ UTC? |
| Clock skew | Leeway nhỏ, có giới hạn và được kiểm thử? |
| TLS | Có hostname verification, SAN, chain và trust store đúng? |
| Certificate lifecycle | Có inventory, expiry alert, renewal và revocation process? |
| mTLS | Private key được bảo vệ và certificate binding được kiểm tra? |
| DNS | Resolver, TTL, split-horizon và failover đã được kiểm thử? |
| Discovery | Metadata issuer khớp cấu hình và endpoint dùng HTTPS? |
| JWKS | Cache, refresh, unknown kid và key rotation có cơ chế rõ? |
| Network | Egress, firewall, security group và proxy chỉ mở luồng cần thiết? |
| Timeout | DNS, connect, TLS và response timeout được tách biệt? |
| Retry | Retry có backoff/jitter và không lặp thao tác one-time không an toàn? |
| Resilience | Có giới hạn concurrency, circuit breaker và cache phù hợp? |
| Observability | Có metrics/log cho time, DNS, TLS, HTTP và OAuth error? |
| Secret handling | Log không chứa code, token, secret, verifier hoặc private key? |

Kiểm thử trước production nên gồm:

1. Đồng hồ lệch nhanh/chậm trong giới hạn cho phép và vượt giới hạn.
2. Token exp/nbf ở sát ranh giới thời gian.
3. Chứng thư hết hạn, sai hostname, thiếu CA trung gian hoặc sai SNI.
4. DNS record thay đổi và cache cũ còn tồn tại.
5. Resolver nội bộ và public trả kết quả khác nhau theo thiết kế.
6. JWKS endpoint timeout khi issuer xoay vòng khóa.
7. Token endpoint trả 429, 5xx hoặc timeout.
8. Firewall chặn một endpoint nhưng các endpoint khác vẫn hoạt động.
9. Proxy TLS termination và mTLS forwarding.
10. Retry sau khi authorization code có thể đã được tiêu thụ.
11. Connection pool stale sau failover DNS.
12. Log và tracing không chứa credential nhạy cảm.

## 12. Tình huống thực tế

Một nền tảng SaaS dùng OIDC cho đăng nhập và OAuth access token cho các API. Sau khi triển khai phiên bản mới, một số người dùng đăng nhập được nhưng request API bị từ chối với lỗi chữ ký JWT không hợp lệ hoặc unknown kid. Một số request khác báo token expired ngay sau khi vừa nhận.

Nhóm vận hành kiểm tra theo lớp:

- Node resource server B có đồng hồ chạy nhanh hơn các node khác, làm token bị đánh giá hết hạn.
- JWKS cache của một nhóm node chưa cập nhật khóa mới vì egress policy chặn hostname JWKS.
- DNS nội bộ của một subnet vẫn trả IP cũ sau lần chuyển endpoint.
- Proxy gateway giữ connection tới địa chỉ cũ dù DNS record đã thay đổi.

Nhóm khôi phục đồng bộ NTP, cập nhật egress allowlist cho JWKS hostname, điều chỉnh quy trình cache refresh có giới hạn và xử lý connection pool sau failover. Chứng thư TLS và hostname được xác minh lại trên từng đường kết nối. Các request dùng token không xác minh được vẫn bị từ chối trong thời gian xử lý.

Sau sự cố, nhóm thêm dashboard cho clock offset, JWKS refresh, DNS latency, TLS handshake failure và token validation reason. Quy trình xoay vòng khóa cũng được kiểm thử trước khi triển khai. Nhờ vậy, lỗi hạ tầng có thể được phân biệt với token sai hoặc quyền bị từ chối, trong khi các kiểm tra bảo mật vẫn được giữ nguyên.

## 13. Tự kiểm tra

**Tình huống 1:** Một access token vừa được phát hành nhưng resource server báo expired. Nên tăng leeway lên vài phút ngay không?

Không nên bắt đầu bằng cách tăng leeway. Kiểm tra clock offset và trạng thái NTP của authorization server, resource server, host và container. Chỉ cấu hình leeway nhỏ sau khi đồng hồ đã được đồng bộ và có yêu cầu dung nạp sai lệch thực tế.

**Tình huống 2:** TLS handshake thất bại vì hostname mismatch. Có thể tắt hostname verification để tiếp tục đăng nhập không?

Không. Kiểm tra hostname trong endpoint, DNS, SNI và SAN của certificate. Hostname verification là một phần xác minh danh tính server.

**Tình huống 3:** Resource server gặp kid chưa biết và JWKS endpoint tạm thời không truy cập được. Có thể dùng payload JWT đã giải mã để tiếp tục phục vụ không?

Không. Có thể dùng khóa tin cậy đã cache nếu phù hợp với chính sách; nếu không xác minh được chữ ký thì phải từ chối token. Không bỏ qua signature verification.

**Tình huống 4:** DNS của backend và máy người dùng trả IP khác nhau cho cùng issuer hostname. Điều đó có nhất thiết là lỗi không?

Không. Có thể là split-horizon DNS hoặc kiến trúc private/public endpoint. Cần xác minh cả hai đường đi đều tới đúng dịch vụ, có certificate hợp lệ cho hostname và metadata issuer nhất quán.

**Tình huống 5:** Token endpoint timeout sau khi client gửi authorization code. Client có nên gửi lại code nhiều lần không?

Không. Authorization code thường chỉ dùng một lần. Server có thể đã tiêu thụ code dù response bị mất. Client cần xử lý trạng thái giao dịch và có thể phải khởi động authorization flow mới, thay vì retry mù.

**Tình huống 6:** Proxy chặn kết nối tới introspection endpoint nhưng API có access token JWT. Có thể tự động chuyển sang chấp nhận mọi JWT chưa xác minh không?

Không. Nếu kiến trúc cho phép xác minh JWT cục bộ, dùng đúng issuer, audience, chữ ký và policy đã cấu hình. Nếu token cần introspection mà endpoint không truy cập được, áp dụng hành vi fail-safe theo chính sách.

**Tình huống 7:** Chứng thư client mTLS vừa được gia hạn nhưng access token cũ vẫn gắn với thumbprint chứng thư trước. Client có thể dùng chứng thư mới với token cũ không?

Không, trừ khi hệ thống có cơ chế binding hỗ trợ rõ. Certificate-bound token phải được sử dụng với chứng thư tương ứng. Cần cấp token mới gắn với chứng thư mới và xử lý thu hồi token cũ theo chính sách.

## 14. Nguyên tắc cần ghi nhớ

- Đồng bộ thời gian là điều kiện nền tảng để xác minh token, proof và chứng thư.
- Clock skew phải được xử lý bằng time synchronization; leeway chỉ dung nạp sai lệch nhỏ, có giới hạn.
- TLS cần xác minh certificate chain, hostname, SAN, SNI và trust store; không tắt xác minh để khắc phục sự cố.
- DNS phải phân giải issuer và endpoint đúng trong từng network context; split-horizon cần được quản lý rõ.
- Discovery metadata và JWKS phải đến từ issuer tin cậy; unknown kid cần refresh có kiểm soát rồi xác minh hoặc từ chối.
- Firewall, proxy và egress policy cần cho phép đúng endpoint OAuth/OIDC cần thiết.
- Timeout và retry phải xét semantics của thao tác; authorization code dùng một lần không được retry mù.
- Cache giúp tăng tính sẵn sàng nhưng không được làm mất hiệu lực kiểm tra chữ ký, audience, trạng thái token hoặc thu hồi.
- Quan sát riêng lỗi time, DNS, TCP, TLS, HTTP và OAuth giúp xác định nguyên nhân mà không làm suy yếu bảo mật.

