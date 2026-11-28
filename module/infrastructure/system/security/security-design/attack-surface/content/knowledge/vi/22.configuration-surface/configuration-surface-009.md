# TLS setting

TLS setting là tập hợp cấu hình quyết định cách hai đầu kết nối xác thực nhau, thương lượng phiên bản giao thức, chọn thuật toán mật mã, kiểm tra chứng thư và bảo vệ dữ liệu truyền trên mạng. Các thiết lập này xuất hiện tại web server, reverse proxy, load balancer, API gateway, service mesh, ứng dụng, database client, message broker, SMTP/LDAP endpoint, container platform và cloud service.

Trong configuration attack surface, TLS setting là ranh giới bảo vệ dữ liệu khi truyền và xác minh danh tính endpoint. Cấu hình sai có thể cho phép downgrade xuống giao thức yếu, chấp nhận chứng thư không hợp lệ, bỏ qua hostname verification, dùng private key bị lộ, hoặc chỉ mã hóa đoạn từ client đến proxy trong khi traffic phía sau tiếp tục đi plaintext. Một endpoint hiển thị HTTPS không đủ chứng minh toàn bộ data path được bảo vệ.

Mục tiêu là chuẩn hóa policy TLS theo loại endpoint, xác minh certificate chain và hostname, bảo vệ private key, quản lý mTLS và trust store, kiểm soát TLS termination/re-encryption, tự động hóa issuance/renewal, phát hiện configuration drift và kiểm thử cả đường đi thực tế. Inventory cần liên kết endpoint, owner, protocol policy, certificate, key reference, trust anchor, TLS termination point, backend hop, client population, expiry và bằng chứng xác minh.

## 1. TLS setting là gì?

TLS (Transport Layer Security) là giao thức bảo vệ kênh truyền thông giữa hai endpoint. TLS cung cấp tính bí mật, tính toàn vẹn và xác thực peer theo mô hình certificate hoặc cơ chế xác thực được cấu hình. HTTPS là HTTP chạy trên TLS; nhiều giao thức khác cũng dùng TLS trực tiếp hoặc nâng cấp kết nối bằng STARTTLS.

TLS setting là các tham số điều khiển:

- Phiên bản TLS được chấp nhận, ví dụ TLS 1.2 và TLS 1.3.
- Cipher suite và thuật toán mật mã được thương lượng.
- Certificate chain, subject alternative name (SAN), key usage và thời hạn.
- Trust store và certificate authority (CA) được tin cậy.
- Hostname verification và client certificate verification.
- Private key, key reference, quyền truy cập và nơi lưu trữ.
- SNI, ALPN, session resumption, ticket và early data.
- TLS termination, re-encryption và mTLS giữa các service.
- HSTS, redirect HTTP sang HTTPS và cấu hình giao thức ứng dụng.

TLS không thay thế authentication/authorization của ứng dụng. Một kết nối TLS hợp lệ chỉ bảo vệ kênh và xác minh peer theo trust policy; ứng dụng vẫn phải xác thực người dùng, workload và quyền trên từng request.

## 2. TLS nằm ở đâu trong attack surface?

TLS có thể được cấu hình ở nhiều lớp và mỗi lớp tạo một trust boundary:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Browser/mobile client | Kết nối tới website/API | Bỏ qua certificate validation, trust store tùy chỉnh |
| Web server | Kết thúc HTTPS | Protocol/cipher yếu, private key lộ |
| Reverse proxy/load balancer | TLS termination hoặc passthrough | Backend hop plaintext, sai certificate mapping |
| API gateway | TLS ingress/egress | Trust policy không nhất quán |
| Service mesh | mTLS giữa workload | Identity mapping sai, bypass sidecar |
| Application SDK | TLS client tới API/database | Hostname verification bị tắt |
| Database/message broker | TLS cho kết nối dữ liệu | Client không xác minh server hoặc không bắt buộc TLS |
| SMTP/LDAP endpoint | TLS trực tiếp hoặc STARTTLS | Downgrade hoặc fallback plaintext |
| Certificate authority | Cấp và thu hồi certificate | Issuance sai, CA key compromise |
| Secret/key manager | Cung cấp private key/certificate | Quyền đọc quá rộng, rotation lỗi |
| DNS/service discovery | Xác định endpoint/SNI | Sai hostname hoặc routing tới endpoint giả |

Một hệ thống có thể dùng TLS ở edge nhưng không dùng TLS giữa proxy và application. Cần lập sơ đồ từng hop, xác định nơi plaintext xuất hiện và lý do có thể chấp nhận.

## 3. TLS handshake và trust model

Trong handshake, client và server thương lượng phiên bản, tham số mật mã và xác thực danh tính theo certificate hoặc cơ chế đã cấu hình. Sau handshake, dữ liệu ứng dụng được bảo vệ bằng traffic keys của phiên.

Các bước khái quát:

1. Client khởi tạo kết nối và gửi thông tin hỗ trợ giao thức, cipher và thường cả SNI/ALPN.
2. Server chọn tham số phù hợp với policy chung.
3. Server gửi certificate chain và bằng chứng sở hữu private key theo giao thức.
4. Client kiểm tra chain, thời hạn, mục đích sử dụng và hostname.
5. Hai bên hoàn tất trao đổi khóa và xác nhận handshake.
6. Nếu dùng mTLS, client cũng trình certificate và server xác minh client identity.
7. Hai bên trao đổi application data đã được mã hóa và kiểm tra toàn vẹn.

TLS 1.3 đã thay đổi cấu trúc handshake so với TLS 1.2; không nên suy diễn từng packet của phiên bản này từ mô tả TLS cũ. Các chi tiết như SNI, certificate và handshake metadata có thể quan sát được tùy phiên bản và extension; TLS không che giấu địa chỉ IP, thời điểm, kích thước traffic hoặc mọi metadata mạng.

## 4. TLS 1.2 và TLS 1.3

Với hệ thống mới, ưu tiên TLS 1.3. Giữ TLS 1.2 khi cần tương thích với client hoặc thiết bị được hỗ trợ và đã đánh giá. Tắt TLS 1.0 và TLS 1.1 trên endpoint thông thường vì chúng đã lỗi thời và có rủi ro cấu hình/thuật toán yếu.

| Phiên bản | Khuyến nghị | Lưu ý |
|---|---|---|
| TLS 1.3 | Ưu tiên bật | Handshake đơn giản hơn, loại bỏ nhiều thuật toán cũ |
| TLS 1.2 | Chỉ giữ cho tương thích có kiểm soát | Chọn AEAD và key exchange có forward secrecy |
| TLS 1.1 | Tắt | Phiên bản cũ, không phù hợp policy hiện đại |
| TLS 1.0 | Tắt | Phiên bản cũ, không phù hợp policy hiện đại |
| SSLv3 trở xuống | Tắt hoàn toàn | Không sử dụng cho endpoint mới hoặc cũ |

Không bật TLS 1.2 chỉ vì một client chưa rõ danh tính yêu cầu. Trước khi thay đổi policy, thu thập client inventory, xác định owner và đặt thời hạn loại bỏ tương thích cũ.

## 5. Cipher suite và thuật toán mật mã

Cipher suite quy định một số thành phần mật mã được sử dụng trong phiên. Cách biểu diễn và phạm vi cipher suite khác nhau giữa TLS 1.2 và TLS 1.3. Trong TLS 1.3, tên cipher suite chủ yếu xác định AEAD và hash cho HKDF; key exchange và chữ ký được thương lượng riêng.

Nguyên tắc cấu hình:

- Ưu tiên AEAD như AES-GCM hoặc ChaCha20-Poly1305.
- Với TLS 1.2, ưu tiên ECDHE kết hợp AEAD để có forward secrecy.
- Chọn nhóm elliptic curve và signature algorithm được nền tảng hỗ trợ, duy trì.
- Tắt NULL, EXPORT, RC4, DES/3DES và các cấu hình yếu.
- Tránh CBC trong policy mới khi có lựa chọn AEAD tương thích.
- Không dùng static RSA key exchange cho cấu hình TLS 1.2 hiện đại.
- Tắt TLS compression.
- Không tự tạo cipher list tùy ý nếu chưa hiểu thứ tự, compatibility và thư viện TLS.

Không áp dụng cùng một chuỗi cipher cho mọi phiên bản. Dùng profile được duy trì bởi nền tảng hoặc tổ chức; kiểm tra chính xác hành vi của phiên bản OpenSSL, Java, .NET, proxy hay load balancer đang chạy.

## 6. Forward secrecy và key exchange

Forward secrecy (PFS) giúp giảm khả năng giải mã traffic đã ghi lại nếu private key dài hạn của server bị lộ về sau. Với TLS 1.2, thường đạt được bằng ephemeral Diffie-Hellman như ECDHE. TLS 1.3 dùng ephemeral key exchange theo thiết kế và không hỗ trợ static RSA key exchange.

Rà soát:

- TLS 1.2 có loại bỏ static RSA key exchange không?
- Nhóm ECDHE/FFDHE có nằm trong policy hỗ trợ không?
- Private key certificate có bị dùng trực tiếp làm traffic key không?
- Có cấu hình DH parameter yếu hoặc cũ không?
- TLS termination point có giữ key dài hạn và traffic capture ở cùng trust zone không?

PFS không bảo vệ dữ liệu nếu endpoint bị compromise trong lúc giải mã, application log lưu plaintext hoặc private key/session secret bị đánh cắp trong runtime.

## 7. Server certificate và SAN

Server certificate liên kết public key với danh tính endpoint theo một trust chain. Client phải kiểm tra hostname được kết nối khớp với SAN (Subject Alternative Name) phù hợp trong certificate.

Kiểm soát:

- SAN chứa đúng DNS name hoặc IP address mà client sử dụng.
- Certificate chain nối tới trust anchor được client tin cậy.
- Certificate còn hiệu lực và chưa bị thu hồi theo policy.
- Extended Key Usage phù hợp, thường gồm serverAuth cho server certificate.
- Key Usage, key type và signature algorithm phù hợp với mục đích.
- Không dùng certificate hết hạn hoặc cấp cho domain không còn sở hữu.
- Hạn chế wildcard certificate theo phạm vi cần thiết.
- Không dựa vào Common Name thay cho SAN trong thiết kế mới.

Certificate hợp lệ về chữ ký nhưng không khớp hostname vẫn phải bị từ chối. Không tắt hostname verification để xử lý lỗi certificate mismatch.

## 8. Certificate chain và trust store

Certificate chain thường gồm leaf/server certificate, intermediate CA và trust anchor/root CA. Server thường gửi leaf cùng intermediate cần thiết; client dùng trust store để xác minh đường dẫn tới CA được tin cậy.

Rà soát:

- Server có gửi đủ intermediate certificate không?
- Client trust store có chứa CA được phê duyệt không?
- Có CA tự ký hoặc private CA được thêm thủ công không?
- Trust store có được cập nhật và quản lý tập trung không?
- Có trust anchor quá rộng hoặc CA không còn sử dụng không?
- Client có vô tình dùng trust store rỗng hoặc trust-all mode không?
- Certificate path có bị thay đổi giữa môi trường không?

Không thêm một CA root tùy ý chỉ để làm hết lỗi handshake. Xác minh CA ownership, mục đích, phạm vi phát hành và cách thu hồi trước khi thay trust store.

## 9. Hostname verification và certificate validation

TLS client phải xác minh server certificate theo hostname dự kiến. Việc chỉ kiểm tra certificate được ký bởi một CA đáng tin mà không kiểm tra hostname có thể khiến client kết nối nhầm server hợp lệ của domain khác.

Yêu cầu:

- Bật certificate chain validation.
- Bật hostname verification cho DNS name/IP đích.
- Kiểm tra validity period và certificate purpose.
- Xử lý SAN wildcard theo quy tắc chuẩn, không tự viết matcher yếu.
- Không chấp nhận certificate lỗi chỉ vì môi trường dev/test.
- Không dùng callback trust-all hoặc `verify=false` trong production.
- Với private CA, phân phối trust anchor qua kênh quản trị được bảo vệ.
- Kiểm thử cả trường hợp certificate đúng CA nhưng sai hostname.

Nếu ứng dụng kết nối qua proxy hoặc service discovery, xác định hostname nào phải được xác minh và SNI nào được gửi. Không thay hostname bằng IP tùy tiện nếu certificate không có IP SAN tương ứng.

## 10. Private key protection

Private key của server hoặc client certificate là tài sản nhạy cảm. Nếu attacker lấy được key, họ có thể mạo danh endpoint trong phạm vi trust của certificate, tùy loại key và policy.

Biện pháp:

- Lưu private key trong secret manager, HSM, KMS hoặc certificate platform phù hợp.
- Hạn chế quyền đọc/export key theo workload và operator.
- Ưu tiên non-exportable key và signing operation qua HSM khi phù hợp.
- Không commit private key vào repository hoặc container image.
- Không ghi key vào build log, crash dump hoặc artifact.
- Dùng file permission và mount read-only nếu key cần hiện diện trên filesystem.
- Tách key theo environment, domain hoặc workload để giảm blast radius.
- Có quy trình rotate, revoke và thay thế key.

Certificate public có thể được phân phối công khai; private key phải được bảo vệ riêng. Không dùng chung một private key cho nhiều dịch vụ chỉ để đơn giản hóa deployment.

## 11. Certificate lifecycle và PKI

Certificate cần được quản lý từ issuance đến renewal, rotation, revocation và retirement. Thời hạn ngắn giúp giảm cửa sổ lạm dụng nhưng đòi hỏi automation đáng tin cậy.

Quy trình:

1. Xác minh domain/workload ownership và yêu cầu cấp certificate.
2. Tạo key trong môi trường phù hợp và sinh CSR.
3. CA kiểm tra authorization rồi cấp certificate với SAN/EKU đúng.
4. Phân phối certificate và private key tới đúng consumer.
5. Theo dõi expiry, chain validity và deployment state.
6. Renew trước hạn và xác minh consumer đã nạp certificate mới.
7. Thu hồi khi key lộ, domain ownership thay đổi hoặc certificate không còn tin cậy.
8. Xóa certificate/key cũ sau khi xác nhận không còn consumer.

Inventory phải liên kết certificate với private key reference, CA, domain/workload, consumer, expiry và renewal owner. Không chỉ theo dõi ngày hết hạn; cần biết certificate mới đã được nạp thành công trên mọi replica hay chưa.

## 12. ACME và tự động hóa renewal

ACME có thể tự động hóa việc cấp và gia hạn certificate. DNS-01 hoặc HTTP-01 challenge chứng minh quyền kiểm soát domain theo cơ chế tương ứng. Tự động hóa giảm lỗi thủ công nhưng tạo thêm credential và control plane cần bảo vệ.

Rà soát:

- ACME client/account key được lưu và bảo vệ ở đâu?
- DNS API token có giới hạn zone và action không?
- Challenge có thể sửa DNS/route ngoài scope không?
- Certificate được cấp có SAN đúng và không quá rộng không?
- Renewal có alert khi thất bại hoặc không deploy được không?
- Có rate limit và quy trình khôi phục khi CA throttling không?
- Có phân biệt staging CA và production CA không?

DNS-01 credential thường có quyền sửa DNS record; cần giới hạn theo zone hoặc dùng cơ chế delegated validation. Không cấp token DNS quản trị toàn tổ chức cho một ACME client nếu không cần.

## 13. mTLS và client certificate

Mutual TLS (mTLS) yêu cầu cả server và client xác minh certificate của nhau. Nó thường dùng để xác thực workload/service trong môi trường nội bộ, API đối tác hoặc hệ thống yêu cầu client identity ở tầng transport.

Thiết kế:

- Xác định CA nào được phép cấp client certificate.
- Kiểm tra client certificate chain, validity, EKU và revocation theo policy.
- Ánh xạ certificate identity sang workload/service identity một cách rõ ràng.
- Giới hạn SAN/subject hoặc URI SAN theo naming policy.
- Rotate client certificate mà không tạo outage.
- Không coi mọi certificate từ một CA là có cùng quyền.
- Audit handshake failure và identity mapping.
- Tách client CA khỏi server CA nếu trust model cần.

mTLS xác thực client ở tầng kết nối; authorization vẫn cần xác định client được gọi API, topic hoặc resource nào. Không dùng một CA quá rộng rồi cấp quyền giống nhau cho mọi workload.

## 14. TLS termination và re-encryption

TLS termination xảy ra khi proxy, load balancer, ingress hoặc gateway giải mã traffic. Từ điểm đó, dữ liệu có thể được xử lý dưới dạng plaintext trước khi được mã hóa lại hoặc chuyển tiếp.

Các mô hình:

- **End-to-end TLS:** TLS từ client tới application endpoint.
- **Edge termination:** TLS kết thúc tại load balancer/proxy; backend nhận plaintext.
- **Termination + re-encryption:** proxy giải mã rồi tạo TLS mới tới backend.
- **TLS passthrough:** proxy chuyển tiếp TLS mà không giải mã application data.

Rà soát:

- TLS kết thúc ở đâu?
- Backend hop có chứa dữ liệu nhạy cảm không?
- Nếu re-encrypt, backend certificate có được xác minh hostname/chain không?
- Proxy có được tin cậy để xem plaintext không?
- Header như `X-Forwarded-Proto` có được đặt bởi proxy tin cậy và kiểm soát spoofing không?
- Log/WAF/observability có lưu request body hoặc credential sau termination không?

Không gọi mô hình edge termination là end-to-end encryption. Nếu plaintext hop được chấp nhận, cần ghi rõ trust boundary, network segmentation, access control và lý do nghiệp vụ.

## 15. TLS giữa service và service

Traffic nội bộ vẫn có thể đi qua network dùng chung, cluster multi-tenant, cloud VPC peering hoặc node không đồng nhất. Không nên mặc định traffic east-west an toàn chỉ vì nó nằm trong private network.

Biện pháp:

- Dùng mTLS hoặc TLS server-auth cho service connection theo threat model.
- Xác minh service identity và authorization ở từng hop.
- Tách certificate/identity theo workload và namespace.
- Dùng service mesh policy khi phù hợp, nhưng xác minh traffic bypass.
- Mã hóa kết nối tới database, cache, message broker và control plane.
- Theo dõi kết nối plaintext hoặc certificate validation disabled.
- Có quy trình cấp, rotate và thu hồi workload certificate.

Service mesh không tự động bảo vệ mọi traffic. Host network, sidecar bypass, excluded port, init container và kết nối trực tiếp có thể nằm ngoài policy.

## 16. SNI và ALPN

SNI (Server Name Indication) cho phép client thông báo hostname dự kiến trong TLS handshake, hỗ trợ server chọn certificate/virtual host phù hợp. ALPN (Application-Layer Protocol Negotiation) cho phép hai bên thương lượng giao thức ứng dụng như HTTP/1.1 hoặc HTTP/2.

Rà soát:

- Client gửi SNI đúng hostname dự kiến không?
- Server trả certificate đúng cho SNI đó không?
- Default virtual host xử lý hostname không biết như thế nào?
- ALPN có chỉ bật protocol được hỗ trợ và bảo vệ không?
- HTTP/2 hoặc HTTP/3 có đi qua đúng policy TLS không?
- Có thể truy cập một virtual host nhạy cảm qua default certificate/routing không?

SNI truyền thống có thể lộ hostname trong handshake; ECH (Encrypted ClientHello) có thể giảm một phần lộ metadata nếu cả client và hạ tầng hỗ trợ. Không giả định TLS luôn che giấu hostname.

## 17. Session resumption, tickets và 0-RTT

Session resumption giảm chi phí handshake bằng cách tái sử dụng trạng thái phiên hoặc ticket. TLS 1.3 hỗ trợ 0-RTT early data trong một số trường hợp, nhưng dữ liệu 0-RTT có thể bị replay.

Kiểm soát:

- Bảo vệ ticket encryption key và rotate theo policy.
- Giới hạn ticket lifetime và phạm vi chia sẻ giữa node.
- Không chia sẻ ticket key giữa môi trường hoặc trust domain khác nhau.
- Đánh giá session cache khi có nhiều replica.
- Tắt 0-RTT nếu ứng dụng không có cơ chế replay-safe.
- Nếu bật early data, chỉ chấp nhận request an toàn với replay semantics đã hiểu.
- Không dùng 0-RTT cho thao tác chuyển tiền, thay đổi trạng thái hoặc side effect không idempotent.

Session resumption không nên làm suy yếu xác thực hoặc kéo dài trust sau khi certificate/credential bị thu hồi. Cần đánh giá cache invalidation và key rotation.

## 18. HSTS và chuyển hướng HTTPS

HTTP Strict Transport Security (HSTS) yêu cầu browser đã ghi nhận policy chỉ kết nối tới domain qua HTTPS trong thời hạn được chỉ định. HSTS giảm nguy cơ downgrade HTTP đối với browser hỗ trợ.

Thực hành:

- Redirect HTTP sang HTTPS cho hostname phù hợp.
- Gửi HSTS header trên HTTPS response.
- Bắt đầu với `max-age` thận trọng, tăng dần sau khi xác minh.
- Chỉ bật `includeSubDomains` khi mọi subdomain liên quan hỗ trợ HTTPS.
- Chỉ đăng ký HSTS preload khi đã đánh giá đầy đủ domain/subdomain và quy trình gỡ.
- Không xem HSTS là kiểm soát cho API client, service-to-service hoặc mọi giao thức.
- Kiểm tra cookie Secure, SameSite và không để nội dung nhạy cảm qua HTTP.

HSTS không thay certificate validation và không bảo vệ request trước khi browser nhận policy lần đầu nếu chưa được preload. Trước khi triển khai trên domain rộng, kiểm kê cả subdomain cũ và dịch vụ không do nhóm sở hữu.

## 19. STARTTLS và chống downgrade

Một số giao thức như SMTP, IMAP, POP3 và LDAP có thể bắt đầu ở dạng plaintext rồi nâng cấp lên TLS bằng STARTTLS hoặc cơ chế tương tự. Nếu client chấp nhận tiếp tục plaintext khi upgrade thất bại, attacker trên đường truyền có thể thử downgrade.

Kiểm soát:

- Với kết nối nhạy cảm, yêu cầu TLS thay vì opportunistic fallback.
- Xác minh certificate và hostname sau STARTTLS.
- Dùng policy phía client/server để bắt buộc TLS theo domain hoặc peer.
- Với email, áp dụng MTA-STS/DANE khi kiến trúc và đối tác hỗ trợ.
- Với LDAP, dùng LDAPS hoặc StartTLS theo cấu hình chuẩn; không cho bind nhạy cảm qua plaintext.
- Theo dõi tỷ lệ TLS upgrade failure và plaintext session.
- Không tự động retry plaintext sau lỗi certificate.

Không phải mọi giao thức đều dùng cùng cơ chế downgrade protection. Cần kiểm tra semantics và policy của từng client/server implementation.

## 20. HTTP/2, HTTP/3 và QUIC

HTTP/2 thường chạy trên TLS trong browser, còn HTTP/3 chạy trên QUIC và sử dụng TLS 1.3 trong quá trình handshake. Bật protocol mới không thay thế việc cấu hình certificate, hostname validation và trust policy.

Rà soát:

- ALPN và protocol negotiation có đúng không?
- HTTP/3/QUIC có được bật ở edge và firewall hỗ trợ không?
- UDP path và fallback về HTTP/2 có policy rõ không?
- Certificate và SAN có bao phủ hostname dùng cho các protocol không?
- Proxy/WAF/logging có xử lý đúng protocol mới không?
- Security control có bị bypass khi client chuyển protocol không?

Nếu không cần HTTP/3, có thể tắt để giảm bề mặt cần vận hành. Nếu bật, kiểm thử cả path QUIC lẫn fallback TCP/TLS để đảm bảo policy tương đương.

## 21. TLS cho database, message broker và internal API

Database, cache, queue và broker thường hỗ trợ TLS nhưng client có thể mặc định không xác minh certificate hoặc chỉ bật encryption mà không xác thực server.

Kiểm soát:

- Bật TLS phía server và yêu cầu TLS từ client khi dữ liệu nhạy cảm.
- Bật CA chain và hostname verification trong driver/client.
- Dùng mTLS khi cần xác thực workload ở tầng transport.
- Cấu hình trust store riêng cho private CA.
- Không dùng tùy chọn tương tự `trustServerCertificate=true` hoặc `verify=false` trong production.
- Theo dõi client cũ không hỗ trợ TLS policy.
- Kiểm tra replication, backup, admin connection và monitoring connection.

TLS phải được bật trên mọi đường kết nối liên quan, không chỉ endpoint chính. Một replica, exporter hoặc backup agent dùng plaintext có thể làm lộ cùng dữ liệu.

## 22. TLS trong cloud load balancer, ingress và API gateway

Cloud load balancer và API gateway có thể quản lý certificate, policy TLS, SNI, listener và backend connection. Cấu hình thường được triển khai qua console, API hoặc IaC.

Rà soát:

- Listener có dùng security policy phù hợp không?
- Certificate mapping có khớp hostname và environment không?
- Backend protocol có phải HTTPS/TLS khi cần không?
- Backend certificate có được xác minh không?
- Có listener HTTP public không và redirect/deny behavior ra sao?
- Ai có quyền thay certificate, policy và listener?
- Có default certificate hoặc default route ngoài dự kiến không?
- Access log có ghi handshake failure và TLS version không?

Managed service có thể cập nhật cipher support theo policy provider. Ghi nhận policy identifier/version và kiểm tra thay đổi provider thay vì giả định cấu hình hiện tại không đổi.

## 23. TLS trong service mesh và workload platform

Service mesh có thể cấp certificate workload, rotate tự động và áp dụng mTLS giữa service. Tuy nhiên, trust domain, identity mapping và traffic policy cần được thiết kế rõ.

Rà soát:

- Trust domain và CA root có được phân tách giữa cluster/environment không?
- Service identity được ánh xạ từ namespace/service account ra sao?
- mTLS mode là strict, permissive hay disabled?
- Có workload/port nằm ngoài sidecar interception không?
- Gateway ingress/egress có xác minh certificate peer không?
- Certificate TTL và rotation có phù hợp tải không?
- CA rotation có overlap và trust bundle rollout không?
- Authorization policy có gắn identity với service/resource không?

Permissive mode có thể hữu ích trong migration nhưng không nên tồn tại vô thời hạn. Theo dõi plaintext traffic và có deadline chuyển sang strict mode.

## 24. TLS inspection và proxy trung gian

Một số môi trường dùng TLS inspection proxy để kiểm tra traffic bằng cách kết thúc TLS phía client rồi tạo TLS mới tới server. Proxy trở thành một điểm có thể đọc plaintext và phát hành certificate thay mặt domain.

Rủi ro:

- CA inspection có thể bị tin cậy rộng trên thiết bị.
- Private key của CA inspection có tác động rất lớn nếu bị lộ.
- Một số ứng dụng dùng certificate pinning hoặc mutual TLS không tương thích.
- Proxy có thể ghi log request body hoặc credential.
- Trust boundary và trách nhiệm xử lý dữ liệu thay đổi.

Nếu sử dụng, giới hạn phạm vi, bảo vệ CA key, kiểm soát log/retention, audit truy cập, thông báo policy và có ngoại lệ được phê duyệt cho workload cần end-to-end TLS. Không cài CA inspection root trên mọi workload nếu không có lý do và quản trị tương ứng.

## 25. Certificate pinning

Certificate hoặc public key pinning giới hạn client chỉ chấp nhận một certificate/key hoặc tập pin được xác định trước. Pinning có thể giảm rủi ro một CA bất kỳ cấp certificate cho domain, nhưng làm tăng độ phức tạp rotation và recovery.

Chỉ áp dụng khi threat model yêu cầu và có:

- Primary pin và backup pin hợp lệ.
- Quy trình thay pin trước khi certificate/key hết hạn hoặc đổi.
- Cơ chế cập nhật client an toàn và có thể rollback.
- Kế hoạch khi key bị compromise hoặc pin sai.
- Kiểm thử với CDN, load balancer và certificate rotation.

Không pin leaf certificate ngắn hạn mà không có backup/rotation plan. Với browser, hệ sinh thái pinning cứng đã thay đổi đáng kể; không tự triển khai cơ chế riêng mà không đánh giá khả năng vận hành.

## 26. TLS configuration trong ứng dụng và SDK

Application có thể tự tạo TLS client, trust manager, certificate callback hoặc custom socket. Những tùy chọn này dễ bị thay đổi riêng lẻ và không đồng bộ với policy toàn tổ chức.

Rà soát:

- Có custom trust manager hoặc callback bỏ qua validation không?
- Hostname verifier có thực hiện chuẩn không?
- Có dùng system trust store hay bundle riêng?
- TLS version/cipher có bị hardcode cũ không?
- Có code chỉ bật TLS cho một số endpoint không?
- HTTP client, database driver và SDK có cùng policy không?
- Có debug flag bật insecure mode khi deploy production không?

Ưu tiên thư viện TLS và SDK được duy trì. Tránh tự viết certificate validation; nếu cần private CA, cấu hình trust anchor rõ ràng thay vì chấp nhận mọi certificate.

## 27. Certificate expiry, renewal và deployment consistency

Certificate hết hạn gây outage; certificate mới chưa được nạp đồng đều có thể làm một phần replica lỗi handshake. Rotation phải bao gồm CA bundle, certificate, private key và client trust nếu có thay đổi CA.

Biện pháp:

- Alert theo nhiều mốc trước expiry, không chỉ một cảnh báo cuối.
- Theo dõi ngày hết hạn của leaf và intermediate certificate.
- Kiểm tra renewal job và deployment rollout thành công.
- Xác minh mọi replica/region đang phục vụ certificate mới.
- Có overlap window khi thay CA/trust bundle.
- Thu hồi key/certificate cũ sau khi xác nhận consumer đã chuyển.
- Có rollback nhưng không quay lại certificate/key đã bị compromise.
- Theo dõi lỗi handshake tăng sau rotation.

Không coi file certificate mới được tạo là rotation hoàn tất. Cần xác minh runtime endpoint thực sự đang trình certificate mới.

## 28. TLS configuration drift và policy-as-code

TLS setting có thể nằm trong nhiều file, console, IaC module, container image và runtime parameter. Thay đổi thủ công có thể làm endpoint lệch policy chung.

Kiểm soát:

- Duy trì baseline TLS theo loại endpoint và trust zone.
- Quản lý listener, proxy, app và trust store bằng IaC khi phù hợp.
- Dùng policy-as-code để chặn TLS version yếu, public plaintext listener hoặc validation disabled.
- Quét endpoint định kỳ và so sánh với inventory.
- Phát hiện certificate/CA/hostname mapping thay đổi.
- Review exception có owner, lý do, compensating control và expiry.
- Audit thay đổi console/API và liên kết với change ticket.
- Reconcile cấu hình runtime với desired state.

Baseline cần tính đến client compatibility và vai trò endpoint. Không áp dụng một cipher/version profile cứng cho mọi thiết bị legacy, database và public web mà không đánh giá.

## 29. Logging, monitoring và alert

TLS observability cần cho biết endpoint đang dùng policy nào và handshake thất bại vì lý do gì, đồng thời tránh ghi private key hoặc dữ liệu nhạy cảm.

Nên theo dõi:

- TLS version và cipher suite đã thương lượng.
- Certificate subject/SAN, issuer, serial/fingerprint và expiry.
- Chain validation, hostname mismatch và revocation status.
- Handshake failure theo reason, client và endpoint.
- mTLS identity, authorization result và trust domain.
- TLS termination point và backend encryption state.
- Certificate renewal/rotation và deployment status.
- Plaintext connection, STARTTLS downgrade hoặc insecure fallback.
- SNI/ALPN/protocol negotiation và endpoint mới.

Alert khi certificate sắp hết hạn, endpoint đột ngột chấp nhận TLS cũ, client validation bị tắt, certificate issuer thay đổi ngoài change window hoặc backend hop chuyển sang plaintext. Không log private key, session secret hoặc full credential trong diagnostic.

## 30. Inventory cho TLS setting

Inventory phải phản ánh endpoint và toàn bộ hop trong data path.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Endpoint, hostname, port, protocol | Xác định tài sản |
| Ownership | Business owner, technical owner, on-call | Giao trách nhiệm |
| Exposure | Public/internal, network zone, client population | Xác định phạm vi |
| TLS policy | Minimum/maximum version, cipher profile, ALPN | Xác định baseline |
| Certificate | SAN, issuer, serial/fingerprint, expiry | Theo dõi danh tính |
| Key | Key reference, algorithm, storage, exportability | Bảo vệ private key |
| Trust | CA bundle, trust domain, revocation policy | Xác minh peer |
| Client validation | Chain validation, hostname verification, mTLS | Kiểm tra trust |
| Topology | Termination point, backend hop, re-encryption | Hiểu data path |
| Lifecycle | Issuance, renewal, rotation, retirement | Quản lý vòng đời |
| Governance | Config source, approval, exception, expiry | Kiểm soát thay đổi |
| Monitoring | Handshake metrics, expiry alert, audit reference | Phát hiện |
| Evidence | Last scan, test date, observed_at | Xác minh |

Ví dụ bản ghi:

```yaml
tls_endpoint: api.example.invalid:443
environment: production
owner: api-platform
exposure: public
policy:
  minimum_version: TLSv1.2
  preferred_version: TLSv1.3
  cipher_profile: maintained-modern-profile
  hostname_verification: required
certificate:
  san:
    - api.example.invalid
  issuer: approved-public-ca
  key_reference: vault://api-platform/prod/tls/private-key
  renewal: automated
trust:
  client_ca_bundle: system-trust-store
  client_authentication: server_authentication
topology:
  termination: edge-load-balancer
  backend_protocol: TLS
  backend_certificate_verification: required
governance:
  config_source: protected-iac
  exception: none
monitoring:
  expiry_alert: enabled
  handshake_metrics: enabled
```

Các giá trị chỉ minh họa. Không ghi private key hoặc secret value vào inventory; chỉ lưu reference, certificate metadata và policy evidence.

## 31. Kiểm thử TLS setting có phạm vi

Kiểm thử phải xác định endpoint, hostname, port, client type, protocol và hành động được phép. Dùng endpoint thử nghiệm hoặc kiểm tra read-only trên endpoint được ủy quyền.

Kế hoạch nên ghi:

- Hostname/IP, port, environment và owner.
- Endpoint public/internal và các backend hop trong scope.
- Client type, trust store và expected hostname.
- TLS version/cipher profile được phép.
- Certificate/CA identity và mTLS expectation.
- Kiểm tra read-only hay thay đổi cấu hình trong maintenance window.
- Giới hạn request, handshake rate và thời gian.
- Không brute-force, stress handshake hoặc thay certificate production ngoài phê duyệt.
- Điều kiện dừng, người liên hệ và rollback.
- Evidence cần lưu mà không chứa private key/session secret.

Các bước xác minh:

1. Đối chiếu endpoint và topology với inventory.
2. Kiểm tra negotiated TLS version và cipher bằng client/tool được phê duyệt.
3. Xác minh certificate chain, SAN, validity, EKU và hostname.
4. Thử kết nối với hostname sai trong môi trường kiểm thử để xác nhận bị từ chối.
5. Kiểm tra TLS 1.0/1.1 và cipher yếu bị từ chối theo policy.
6. Kiểm tra mTLS client identity và authorization mapping nếu áp dụng.
7. Kiểm tra SNI/ALPN và default virtual host behavior.
8. Kiểm tra TLS termination và backend re-encryption thực tế.
9. Xác minh HTTP redirect/HSTS hoặc STARTTLS policy theo giao thức.
10. Kiểm tra certificate expiry alert, renewal và rotation trong staging.
11. Kiểm tra log/metric không chứa key hoặc secret.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không tắt certificate verification để làm test pass. Không dùng dữ liệu thật hoặc private key production làm fixture; dùng CA và certificate thử nghiệm.

## 32. Ứng phó khi TLS setting hoặc certificate bị compromise

Khi phát hiện private key bị lộ, certificate sai, TLS downgrade hoặc backend plaintext ngoài dự kiến, cần xác định endpoint, consumer và khoảng thời gian ảnh hưởng.

Quy trình:

1. Xác định hostname, endpoint, certificate fingerprint, issuer, key reference và thời điểm.
2. Bảo toàn config history, certificate transparency/audit event, load balancer log và handshake telemetry.
3. Xác định private key có bị truy cập/export hoặc dùng trái phép không.
4. Thu hồi certificate và rotate key theo quy trình CA/PKI.
5. Cấp certificate mới, triển khai và xác minh trên mọi replica/region.
6. Cập nhật trust bundle hoặc client pin nếu trust anchor bị thay đổi.
7. Kiểm tra TLS termination, proxy, backend hop và các consumer kết nối.
8. Xác định traffic hoặc credential có thể đã bị quan sát tại plaintext boundary.
9. Tắt protocol/cipher yếu hoặc insecure fallback đã bị khai thác.
10. Kiểm tra session ticket/cache và rotate ticket key khi cần.
11. Cập nhật inventory, alert, policy và exception.

Không chỉ thay certificate nếu private key vẫn nằm trong image, backup, log hoặc secret cache. Cần tìm và thu hồi mọi bản sao có thể sử dụng, đồng thời kiểm tra trust store và deployment đã nạp key mới.

## 33. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên mức độ public exposure, dữ liệu đi qua, trust boundary, chất lượng certificate, private key protection và độ phủ TLS trên toàn data path.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Exposure | Endpoint public hay internal, phục vụ loại dữ liệu nào? |
| Protocol | Có chấp nhận TLS 1.0/1.1 hoặc SSL không? |
| Cipher | Có thuật toán yếu, static RSA hoặc thiếu AEAD/PFS không? |
| Certificate | SAN, chain, EKU, expiry và issuer có đúng không? |
| Validation | Client có xác minh chain và hostname không? |
| Key protection | Private key có exportable hoặc dùng chung quá rộng không? |
| Topology | Có plaintext hop sau TLS termination không? |
| mTLS | Workload identity và authorization có được ràng buộc không? |
| Lifecycle | Renewal, rotation, revocation có hoạt động không? |
| Evidence | Có quan sát negotiated settings và runtime state không? |

Các trường hợp thường cần ưu tiên cao:

- Public endpoint vẫn chấp nhận SSL/TLS 1.0 hoặc TLS 1.1.
- Client tắt hostname/certificate validation.
- Private key production được commit, đóng gói trong image hoặc chia sẻ rộng.
- TLS termination chuyển dữ liệu nhạy cảm sang backend plaintext ngoài trust boundary.
- mTLS trust quá rộng và không ánh xạ certificate identity tới quyền.
- Certificate hết hạn, sai SAN hoặc chain không được xác minh.
- STARTTLS client fallback sang plaintext cho kết nối nhạy cảm.
- TLS 0-RTT được bật cho thao tác có side effect không replay-safe.
- CA/trust store thay đổi không có audit hoặc approval.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ endpoint đạt minimum TLS policy | Đo protocol coverage |
| Số endpoint còn TLS 1.0/1.1 hoặc cipher yếu | Theo dõi legacy exposure |
| Tỷ lệ client bật hostname verification | Đo peer validation |
| Tỷ lệ certificate có owner và renewal tự động | Đo lifecycle governance |
| Số certificate sắp hết hạn/đã hết hạn | Theo dõi outage risk |
| Tỷ lệ backend hop dùng TLS và verify peer | Đo path encryption |
| Tỷ lệ workload mTLS có identity mapping | Đo service trust |
| Số private key có quyền export/read rộng | Theo dõi key exposure |
| Tỷ lệ TLS config được quản lý bằng IaC/policy | Đo drift control |
| Thời gian revoke/replace certificate khi incident | Đo containment |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá TLS chỉ bằng biểu tượng HTTPS hoặc số certificate còn hạn; cần kiểm tra handshake và mọi hop thực tế.

## 34. Ví dụ thực hành: TLS cho API qua load balancer

Một API public chạy sau cloud load balancer. Client kết nối HTTPS tới load balancer, nhưng backend application nhận HTTP trong subnet dùng chung. Certificate ở load balancer dùng wildcard cho nhiều subdomain; backend health check không xác minh identity. Một nhóm client cũ yêu cầu TLS 1.0 nên policy được hạ cho toàn listener.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Backend hop dùng HTTP | Traffic nhạy cảm lộ trong network nội bộ | Bật TLS re-encryption và verify backend certificate |
| Wildcard certificate dùng quá rộng | Một key lộ ảnh hưởng nhiều hostname | Tách certificate/key theo trust boundary |
| Health check không xác minh peer | Có thể chấp nhận backend giả | Dùng trust store và hostname verification |
| TLS 1.0 bật cho toàn listener | Hạ mức bảo vệ mọi client | Tách endpoint legacy, đặt deadline loại bỏ |
| Không có expiry/rotation alert | Certificate hết hạn gây outage | Tự động renewal và kiểm tra rollout |

Nhóm nâng policy listener lên TLS 1.2 tối thiểu và ưu tiên TLS 1.3, tách luồng client legacy vào endpoint có kiểm soát, cấp certificate riêng cho backend, bật re-encryption và peer verification. Họ triển khai renewal automation, theo dõi handshake metrics và kiểm thử hostname mismatch trong staging. Kết quả xác nhận client không thể thương lượng TLS 1.0 và backend chỉ nhận kết nối TLS từ load balancer được tin cậy.

Ví dụ cho thấy HTTPS ở edge không chứng minh mọi đoạn đường đều được mã hóa. Cần inventory và xác minh từng hop, certificate và client trust behavior.

## 35. Sai lầm thường gặp

- **Chỉ bật HTTPS:** bỏ sót protocol yếu, certificate validation và backend plaintext.
- **Tắt hostname verification:** cho phép kết nối tới server không đúng danh tính.
- **Chấp nhận mọi certificate trong dev rồi mang sang production:** tạo trust-all path.
- **Chỉ kiểm tra certificate còn hạn:** bỏ qua SAN, chain, EKU và private key exposure.
- **Dùng chung private key cho nhiều service:** tăng blast radius khi compromise.
- **Cho rằng TLS 1.3 cipher suite giống TLS 1.2:** cấu hình nhầm thuật toán và key exchange.
- **Giữ TLS 1.0/1.1 cho mọi client legacy:** hạ policy toàn hệ thống.
- **Bỏ qua backend hop:** dữ liệu plaintext sau TLS termination.
- **Bật mTLS nhưng không authorize client identity:** mọi certificate hợp lệ có thể có quyền quá rộng.
- **Dùng STARTTLS nhưng fallback plaintext:** tạo cơ hội downgrade.
- **Bật 0-RTT cho request có side effect:** nguy cơ replay.
- **Dùng HSTS includeSubDomains khi chưa kiểm kê:** có thể làm hỏng subdomain chưa hỗ trợ HTTPS.
- **Gia hạn certificate nhưng không xác minh rollout:** một số replica vẫn dùng certificate cũ.
- **Coi service mesh tự bảo vệ mọi traffic:** bỏ sót bypass và port excluded.
- **Không inventory CA, trust store và key reference:** khó xử lý khi cần revoke.

## 36. Checklist quản lý TLS setting

- [ ] Đã kiểm kê endpoint, hostname, port, owner, client và mọi backend hop.
- [ ] TLS 1.3 được ưu tiên; TLS 1.2 chỉ giữ cho tương thích có kiểm soát.
- [ ] SSL, TLS 1.0 và TLS 1.1 bị tắt trên endpoint thông thường.
- [ ] Cipher policy dùng AEAD và key exchange hiện đại; thuật toán yếu bị loại bỏ.
- [ ] TLS compression và static RSA key exchange không được dùng trong policy hiện đại.
- [ ] Certificate có SAN đúng, chain hợp lệ, EKU/key usage phù hợp và còn hạn.
- [ ] Client xác minh certificate chain và hostname; không có trust-all/verify=false trong production.
- [ ] Trust store và private CA được quản lý, review và cập nhật.
- [ ] Private key được bảo vệ trong secret manager/HSM/KMS; không commit hoặc đóng gói trong image.
- [ ] Certificate có owner, expiry alert, renewal, rotation và revocation plan.
- [ ] mTLS có CA scope, identity mapping và authorization rõ ràng khi áp dụng.
- [ ] TLS termination point được ghi nhận; backend hop dùng TLS khi cần và xác minh peer.
- [ ] SNI/ALPN/default virtual host được kiểm tra.
- [ ] Session ticket và 0-RTT được cấu hình theo replay risk.
- [ ] HSTS/HTTPS redirect được triển khai sau khi xác minh toàn bộ domain/subdomain.
- [ ] STARTTLS không fallback plaintext cho kết nối nhạy cảm.
- [ ] HTTP/2/HTTP/3 và QUIC có policy, logging và fallback tương đương.
- [ ] Database, broker, replication, backup và admin connection đều được kiểm tra.
- [ ] TLS inspection proxy/CA được giới hạn và audit nếu sử dụng.
- [ ] Certificate pinning chỉ dùng khi có backup pin và rotation/recovery plan.
- [ ] TLS baseline được quản lý bằng IaC/policy-as-code và drift detection.
- [ ] Monitoring bao gồm negotiated version/cipher, expiry, chain và handshake failure.
- [ ] Kiểm thử có scope, dùng certificate/CA thử nghiệm và không làm lộ private key.
- [ ] Incident response bao gồm revoke, rotate, trust bundle, ticket key và backend hop.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

TLS setting là tập hợp cấu hình xác định ai có thể thiết lập kênh tin cậy và dữ liệu được bảo vệ qua những đoạn mạng nào. Khi tổ chức chuẩn hóa protocol/cipher, xác minh hostname và certificate, bảo vệ private key, quản lý mTLS và vòng đời PKI, mã hóa mọi hop cần thiết và kiểm tra trạng thái runtime, TLS trở thành một ranh giới bảo mật có thể kiểm chứng thay vì chỉ là một nhãn HTTPS.
