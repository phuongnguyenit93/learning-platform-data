# Encryption in transit

Encryption in transit là việc bảo vệ dữ liệu trong lúc truyền giữa các thành phần, thiết bị, service, network zone hoặc tổ chức. Mục tiêu là ngăn bên không được phép đọc nội dung, phát hiện sửa đổi trên đường truyền và xác minh endpoint theo trust model đã chọn. Các kênh cần xem xét gồm browser tới web server, API client tới gateway, service-to-service, database connection, message broker, remote administration, file transfer, email, backup transfer, cloud management API và kết nối giữa site.

Trong attack surface, dữ liệu có thể đi qua nhiều hop và nhiều ranh giới tin cậy. Một kết nối HTTPS ở edge không chứng minh traffic phía sau proxy cũng được mã hóa; VPN không tự bảo đảm application xác minh server; private network không ngăn được người có quyền trên network đọc traffic plaintext. Cần xác định toàn bộ đường đi, nơi dữ liệu được giải mã, protocol thực tế, endpoint identity, key lifecycle và các đường fallback.

Mục tiêu là chọn cơ chế mã hóa phù hợp cho từng luồng, yêu cầu xác thực peer, loại bỏ protocol yếu, quản lý certificate/key, bảo vệ mọi hop cần thiết và kiểm thử trạng thái runtime. Encryption in transit phải được áp dụng cùng authentication, authorization, data minimization, logging và network segmentation.

## 1. Encryption in transit là gì?

Encryption in transit bảo vệ dữ liệu khi nó đang di chuyển qua network hoặc channel truyền thông. Cơ chế có thể nằm ở transport layer như TLS, ở network layer như IPsec, hoặc ở application layer bằng payload encryption. Mỗi lớp có phạm vi bảo vệ và trust boundary khác nhau.

Một luồng cần trả lời:

- Dữ liệu nào được truyền và mức độ nhạy cảm?
- Source và destination là những endpoint nào?
- Có bao nhiêu hop, proxy, gateway hoặc broker?
- Protocol nào bảo vệ từng hop?
- Client có xác minh danh tính server không?
- Server có cần xác minh client không?
- Key/certificate được cấp và rotate thế nào?
- Dữ liệu được giải mã ở đâu?
- Có fallback plaintext hoặc legacy protocol không?
- Log, trace và error handler có thể lưu payload sau giải mã không?

Encryption bảo vệ channel trong phạm vi protocol và implementation. Nó không bảo vệ dữ liệu sau khi endpoint hợp lệ đã giải mã, cũng không tự quyết định principal được phép đọc hoặc thay đổi dữ liệu.

## 2. Threat model của dữ liệu trên đường truyền

Các mối đe dọa phổ biến:

- Passive eavesdropping: bên thứ ba nghe lén traffic.
- Active interception: attacker đứng giữa hai endpoint.
- Tampering: sửa payload hoặc metadata.
- Impersonation: giả mạo server, client hoặc service.
- Downgrade: ép hai bên dùng protocol/cipher yếu hoặc plaintext.
- Replay: phát lại message hoặc request cũ.
- Misrouting: chuyển traffic tới endpoint sai.
- Key compromise: lấy private key, session key hoặc credential.
- Plaintext exposure: dữ liệu bị giải mã tại proxy, log hoặc intermediate service.

Threat model phải tính đến network nội bộ, Wi-Fi, ISP, cloud provider network, shared cluster, partner connection, VPN endpoint, support access và các service trung gian. Không mặc định traffic private là an toàn.

## 3. Encryption, integrity và authentication

Ba thuộc tính thường đi cùng nhưng giải quyết các vấn đề khác nhau:

| Thuộc tính | Mục tiêu | Cơ chế thường gặp |
|---|---|---|
| Confidentiality | Người không có quyền không đọc được nội dung | TLS, IPsec, payload encryption |
| Integrity | Phát hiện dữ liệu bị sửa | AEAD, MAC, signature |
| Authentication | Xác minh peer hoặc sender | Certificate, PSK, token, signature |

Một tunnel được mã hóa nhưng không xác minh endpoint có thể tạo kênh bí mật tới attacker. Một chữ ký hợp lệ không nhất thiết che nội dung. Một kết nối TLS server-auth xác minh server nhưng không tự xác thực user cuối hoặc cấp quyền nghiệp vụ.

## 4. Transport, network và application-layer encryption

| Lớp | Ví dụ | Phạm vi |
|---|---|---|
| Transport | TLS, QUIC với TLS 1.3 | Bảo vệ kết nối giữa hai endpoint |
| Network | IPsec tunnel | Bảo vệ IP traffic giữa gateway/host |
| Application | Payload encryption, message-level encryption | Bảo vệ nội dung qua nhiều intermediate hop |
| Link | Wi-Fi WPA3, link encryption | Bảo vệ một đoạn liên kết cụ thể |

Có thể kết hợp nhiều lớp. Ví dụ IPsec bảo vệ site-to-site, TLS bảo vệ API, và application-level encryption bảo vệ một field mà proxy không cần đọc. Cần xác định lớp nào chịu trách nhiệm xác thực peer và nơi giữ key.

## 5. Vẽ data path và encryption boundary

Một hệ thống thường có nhiều điểm kết thúc mã hóa:

```mermaid
flowchart LR
    C[Client] -->|TLS| E[Edge gateway]
    E -->|TLS or mTLS| A[Application service]
    A -->|TLS| D[Database]
    A -->|TLS| B[Message broker]
    B -->|TLS| W[Worker]
    W -->|TLS| X[External API]
    E -. audit .-> L[Security telemetry]
    A -. audit .-> L
```

Ở mỗi hop, ghi protocol, endpoint identity, trust store, key owner, termination point và liệu payload có plaintext tại intermediate process hay không. Ghi cả replication, backup, retry queue, archive, connector, admin connection và failover path.

Không dùng sơ đồ chỉ có client-to-server nếu gateway, service mesh hoặc broker thực sự giải mã rồi mã hóa lại. Mỗi lần terminate TLS là một điểm trust cần đánh giá.

## 6. TLS cho web và API

Browser, mobile app và API client thường dùng HTTPS. Cần bảo đảm client xác minh certificate chain và hostname, server dùng protocol/cipher hiện đại và mọi endpoint có cùng policy tối thiểu.

Rà soát:

- TLS 1.3 được ưu tiên; TLS 1.2 giữ cho tương thích có kiểm soát.
- SSL, TLS 1.0 và TLS 1.1 bị tắt trên endpoint thông thường.
- Certificate SAN khớp hostname client truy cập.
- Client không tắt certificate hoặc hostname verification.
- HTTP plaintext được redirect hoặc từ chối theo policy.
- Không có API endpoint phụ dùng HTTP.
- HSTS được áp dụng cho browser domain khi phù hợp.
- API gateway, origin server và health endpoint đều được xem xét.

HTTPS không ngăn XSS, SQL injection hoặc application logging lộ dữ liệu sau giải mã. Cần kết hợp bảo vệ endpoint và authorization.

## 7. TLS cho service-to-service

Traffic east-west có thể đi qua cluster multi-tenant, node dùng chung, VPC peering hoặc network được nhiều team quản trị. TLS server-auth hoặc mTLS giúp bảo vệ kênh và xác minh workload theo trust policy.

Kiểm soát:

- Identity riêng cho từng workload hoặc trust boundary.
- Certificate SAN/URI SAN ánh xạ đúng service identity.
- Client xác minh server certificate và hostname.
- mTLS khi cần xác thực hai chiều.
- Authorization vẫn được kiểm tra sau handshake.
- Tách trust domain giữa dev, staging và production.
- Kiểm tra traffic bypass service mesh hoặc sidecar.
- Rotate certificate và trust bundle tự động.

Không dùng một certificate hoặc private key chung cho mọi service. Không coi mTLS thành authorization; một workload hợp lệ vẫn chỉ nên được gọi API và resource trong scope.

## 8. TLS termination và re-encryption

TLS termination xảy ra khi load balancer, reverse proxy, ingress hoặc API gateway giải mã traffic. Từ điểm đó, dữ liệu có thể được xử lý plaintext trước khi mã hóa lại.

Các mô hình:

- End-to-end TLS tới application endpoint.
- Edge termination với backend plaintext.
- Termination rồi re-encryption tới backend.
- TLS passthrough không giải mã application data tại proxy.

Rà soát:

- Proxy có được phép đọc payload không?
- Backend hop có dữ liệu nhạy cảm không?
- Nếu re-encrypt, backend certificate có được verify không?
- Proxy có log request/response body không?
- Header identity/forwarded có được đặt bởi proxy tin cậy không?
- Có thể gọi backend trực tiếp và bỏ qua edge policy không?

Nếu plaintext hop được chấp nhận, ghi rõ trust boundary, network segmentation, access control và lý do. Không gọi edge termination là end-to-end encryption.

## 9. Certificate chain và hostname verification

Certificate xác nhận danh tính endpoint trong một trust model. Client phải kiểm tra chain tới trust anchor được chấp nhận, validity, purpose và hostname.

Yêu cầu:

- SAN chứa đúng DNS name hoặc IP đích.
- Intermediate certificate được cung cấp đầy đủ.
- Trust store có nguồn quản trị và review.
- EKU/key usage phù hợp với server hoặc client authentication.
- Certificate không hết hạn hoặc bị thu hồi theo policy.
- Private CA chỉ được tin trong phạm vi cần thiết.
- Không dùng trust-all callback hoặc bỏ hostname verification.
- Không thêm CA root tùy ý chỉ để bỏ lỗi handshake.

Certificate hợp lệ về chữ ký nhưng sai hostname vẫn phải bị từ chối. Client cần xác minh hostname thực tế dùng để kết nối, kể cả khi có proxy hoặc service discovery.

## 10. Private key, session key và key lifecycle

Private key dùng để xác thực hoặc ký; session key bảo vệ traffic sau handshake. Cả hai đều nhạy cảm nhưng có lifecycle khác nhau.

Kiểm soát:

- Lưu private key trong secret manager, KMS hoặc HSM phù hợp.
- Hạn chế export/read và tách key theo service/environment.
- Dùng non-exportable key khi có thể.
- Không commit key vào source hoặc container image.
- Bảo vệ certificate issuance và renewal account.
- Rotate key khi có dấu hiệu compromise hoặc theo policy.
- Hạn chế thời gian sống của session và ticket.
- Có quy trình revoke certificate và cập nhật trust bundle.

Không log private key, session secret hoặc token. Nếu key compromise, cần xem xét traffic đã ghi lại, certificate đã phát hành và mọi replica/backup có chứa key.

## 11. Mutual TLS và client authentication

mTLS yêu cầu cả client và server xác minh certificate của nhau. Nó phù hợp với service-to-service, partner API, device identity và một số môi trường quản trị.

Thiết kế:

- CA client được quản lý và giới hạn scope.
- Client certificate có identity mapping rõ ràng.
- Server kiểm tra chain, validity, EKU và revocation theo policy.
- Certificate identity được ánh xạ sang principal.
- Authorization giới hạn theo action/resource.
- Rotation có overlap và kiểm tra consumer.
- Trust domain và CA tách biệt khi cần.

Không cấp quyền giống nhau cho mọi certificate từ một CA rộng. Một certificate hợp lệ chỉ chứng minh identity theo trust policy; authorization vẫn cần policy riêng.

## 12. IPsec, VPN và private connectivity

IPsec VPN hoặc private connectivity bảo vệ traffic giữa site, host hoặc network gateway. Chúng hữu ích cho kết nối chi nhánh, data center, cloud và partner.

Rà soát:

- Peer identity và authentication method.
- IKE/IPsec version, cipher và key exchange.
- Tunnel route và traffic selector có giới hạn không?
- Split tunnel có được phê duyệt không?
- Route propagation có mở rộng network ngoài dự kiến không?
- Key/certificate rotation và failover hoạt động thế nào?
- Tunnel log và rekey failure có được giám sát không?

VPN chỉ bảo vệ traffic trong tunnel; nó không tự xác thực application server hoặc user. Khi tunnel kết thúc tại gateway, traffic phía sau gateway cần được bảo vệ theo threat model riêng.

## 13. SSH và remote administration

SSH bảo vệ remote shell, file transfer và tunnel quản trị. Cần xác minh host key và quản lý user key.

Kiểm soát:

- Dùng SSH version và algorithm được duy trì.
- Ưu tiên key/certificate authentication và MFA khi phù hợp.
- Bảo vệ private key và agent forwarding.
- Hạn chế root login và shared account.
- Dùng bastion/jump host có audit.
- Giới hạn source network và command capability.
- Rotate/revoke key khi user hoặc device rời tổ chức.
- Quản lý known-hosts/host certificate để phát hiện server giả.

SSH encryption không đảm bảo operator có quyền đúng. Cần named identity, authorization, session recording theo policy và access review.

## 14. Database, cache và storage connection

Database, cache, search engine, object storage và replication endpoint thường chứa dữ liệu nhạy cảm. Cần mã hóa cả client connection, replication và administrative access.

Rà soát:

- TLS được bật và bắt buộc ở server khi cần.
- Driver xác minh CA chain và hostname.
- Không dùng tùy chọn trust-all hoặc bỏ certificate validation.
- Replication, backup, restore và admin connection được bảo vệ.
- Client credential không nằm trong connection string bị log.
- Connection pool xử lý certificate/key rotation.
- Legacy client không âm thầm fallback plaintext.

Một kết nối tới database private IP vẫn cần TLS nếu threat model yêu cầu. Private subnet không thay thế encryption.

## 15. Message broker và event streaming

Producer, broker và consumer tạo nhiều hop; message có thể được lưu, retry, replicate hoặc replay. Bảo vệ cần bao phủ cả network và storage.

Kiểm soát:

- TLS/mTLS trên producer-to-broker, broker-to-consumer và replication link.
- Authentication và ACL theo principal/topic.
- Encryption at rest cho log segment, queue, DLQ và archive.
- End-to-end payload encryption nếu broker không cần đọc nội dung.
- Không đưa secret vào header, topic name hoặc payload không cần thiết.
- Kiểm tra connector và bridge qua trust domain khác.
- Rotation không làm consumer cũ mất khả năng giải mã message còn retention.

TLS hop không ngăn broker operator đọc message sau khi broker giải mã. Nếu broker không được phép xem payload, dùng application/message-level encryption và quản lý key ở consumer.

## 16. Email, file transfer và document exchange

Email và file transfer có thể đi qua nhiều mail relay, gateway, storage và đối tác. Cần phân biệt mã hóa transport với mã hóa nội dung.

Rà soát:

- SMTP/IMAP/POP3 dùng TLS/STARTTLS theo policy.
- Không fallback plaintext cho kết nối nhạy cảm.
- MTA-STS hoặc DANE khi phù hợp với email domain.
- SFTP/HTTPS hoặc managed transfer thay cho FTP plaintext.
- Certificate/host key của đối tác được xác minh.
- File encryption hoặc secure portal cho dữ liệu cần bảo vệ end-to-end.
- Link tải có expiry, authentication và audit.

TLS giữa hai mail server không có nghĩa email được mã hóa end-to-end tới mailbox người nhận. Đối với nội dung rất nhạy cảm, cân nhắc encryption ở cấp message/document.

## 17. Webhook và partner integration

Webhook thường đi qua Internet tới endpoint của tổ chức hoặc đối tác. HTTPS bảo vệ channel nhưng cần xác minh sender và chống replay.

Kiểm soát:

- Yêu cầu HTTPS và certificate validation.
- Xác minh signature/HMAC hoặc cơ chế xác thực được provider hỗ trợ.
- Kiểm tra timestamp và event ID để chống replay.
- Rotate signing secret và xác minh key ID.
- Giới hạn payload size và request rate.
- Không log signing secret hoặc toàn bộ payload nhạy cảm.
- Không fetch callback URL do payload điều khiển nếu chưa có SSRF protection.
- Kiểm tra outbound webhook tới partner cũng xác minh TLS peer.

IP allowlist có thể là lớp bổ sung nhưng không thay signature và authentication. Không tắt certificate verification khi tích hợp partner gặp lỗi chain.

## 18. Cloud private endpoint và service connectivity

Cloud cung cấp private endpoint, service endpoint, private link hoặc peering để giảm exposure Internet. Chúng kiểm soát đường mạng nhưng không nhất thiết mã hóa mọi hop hoặc xác minh application identity.

Rà soát:

- Private endpoint có đúng service/account/region không?
- DNS mapping có thể bị thay đổi hoặc split-horizon sai không?
- TLS vẫn được dùng trên application protocol không?
- Client có verify service certificate/hostname không?
- Cross-account/private service trust có owner và policy không?
- Traffic qua peering hoặc transit gateway có route ngoài scope không?
- Management endpoint có bị public fallback không?

Private connectivity và TLS thường bổ sung cho nhau. Không coi private IP hoặc private DNS là bằng chứng endpoint đáng tin.

## 19. IoT, edge và constrained device

Thiết bị hạn chế tài nguyên có thể dùng TLS/DTLS, certificate, PSK hoặc protocol riêng. Rủi ro gồm key dùng chung, certificate pin cứng không rotate được và firmware cũ không hỗ trợ thuật toán hiện đại.

Kiểm soát:

- Identity riêng cho thiết bị hoặc nhóm nhỏ có trust boundary rõ.
- Bảo vệ private key/PSK trong secure element khi có thể.
- TLS/DTLS version và cipher được vendor hỗ trợ an toàn.
- Certificate renewal và device decommission.
- Secure boot và firmware update verification.
- Không dùng credential mặc định chung.
- Tách device network và hạn chế egress.
- Có quy trình thay thế thiết bị không còn hỗ trợ.

Nếu thiết bị không hỗ trợ encryption phù hợp, cô lập network, giới hạn dữ liệu và kết nối, dùng gateway bảo vệ và lập kế hoạch thay thế có thời hạn.

## 20. STARTTLS và downgrade protection

STARTTLS nâng một kết nối plaintext ban đầu lên TLS. Nếu client tiếp tục plaintext khi upgrade thất bại, attacker có thể thử downgrade.

Kiểm soát:

- Bắt buộc TLS cho kết nối nhạy cảm.
- Xác minh certificate/hostname sau khi upgrade.
- Không fallback plaintext khi validation thất bại.
- Theo dõi TLS upgrade failure và plaintext session.
- Dùng policy theo domain/peer cho email và directory.
- Kiểm tra semantics của từng protocol và client implementation.

Không phải mọi STARTTLS client có cùng hành vi. Kiểm tra cấu hình runtime và log thực tế thay vì chỉ xác nhận server quảng bá STARTTLS.

## 21. Application-level encryption và end-to-end protection

Application-level encryption bảo vệ payload trước khi đưa vào broker, proxy hoặc storage trung gian. Nó hữu ích khi intermediate service không cần đọc nội dung.

Thiết kế:

- Xác định field/payload cần mã hóa.
- Dùng authenticated encryption như AEAD.
- Quản lý key riêng theo tenant, data class hoặc purpose.
- Gắn context như tenant, message ID và schema version vào authenticated data khi phù hợp.
- Chỉ consumer được phép mới có quyền decrypt.
- Có key rotation và re-encryption strategy.
- Không dùng encryption tự chế hoặc mode không xác thực.

Payload encryption làm phức tạp search, filtering và incident recovery. Chọn phạm vi theo threat model; không mã hóa mù quáng khiến hệ thống không thể kiểm soát quyền hoặc xóa dữ liệu.

## 22. Protocol và cipher policy

Policy cần dựa trên protocol version, cipher suite, key exchange và thư viện thực tế.

Nguyên tắc:

- Ưu tiên TLS 1.3; giữ TLS 1.2 cho compatibility có kiểm soát.
- Tắt SSL, TLS 1.0 và TLS 1.1 trên endpoint thông thường.
- Dùng AEAD và key exchange hiện đại.
- Tránh NULL, EXPORT, RC4, DES/3DES và cấu hình yếu.
- Bảo đảm forward secrecy khi protocol hỗ trợ.
- Tắt TLS compression.
- Cập nhật thư viện TLS và firmware được duy trì.
- Có exception với owner, compensating control và expiry cho thiết bị legacy.

Không copy một cipher string cho mọi nền tảng. Kiểm tra semantics và hỗ trợ của web server, JVM, OS, database driver, appliance và managed service.

## 23. Certificate issuance, renewal và trust store

Certificate lifecycle cần bao gồm issuance, distribution, deployment, renewal, rotation, revocation và retirement.

Rà soát:

- Ai có quyền yêu cầu và phê duyệt certificate?
- SAN, EKU và key usage có đúng purpose?
- CA account và signing key được bảo vệ ra sao?
- ACME/DNS credential có scope hẹp không?
- Trust store được cập nhật và phân phối thế nào?
- Renewal có alert khi thất bại không?
- Mọi replica đã nạp certificate mới chưa?
- Certificate cũ và trust anchor cũ được thu hồi thế nào?

Certificate expiry có thể gây outage; certificate sai issuer hoặc SAN có thể gây impersonation. Theo dõi runtime certificate, không chỉ file mới được tạo.

## 24. Key rotation và compromise

Key rotation phải tương thích với session, message còn retention, client cũ và các replica đang chạy.

Kế hoạch cần:

- Key owner và consumer inventory.
- Rotation trigger, overlap window và deployment order.
- Cách phân phối trust/key mới.
- Cách xác minh mọi endpoint đã chuyển.
- Revocation/disable key cũ.
- Xử lý cache, session ticket và connection pool.
- Recovery nếu rollout thất bại.

Khi key compromise, không chỉ tạo key mới. Cần xác định certificate/token đã phát hành, traffic capture, backup, artifact và mọi bản sao key có thể bị sử dụng.

## 25. Downgrade, fallback và legacy compatibility

Fallback có thể biến một kết nối dự kiến được mã hóa thành plaintext hoặc protocol yếu khi negotiation thất bại.

Rà soát:

- Client có retry qua HTTP/FTP/plaintext sau lỗi TLS không?
- Có listener legacy mở song song không?
- Proxy có chuyển backend sang HTTP khi health check lỗi không?
- Protocol version có bị hạ theo client không?
- Exception legacy có expiry và owner không?
- Có alert khi negotiated version thay đổi không?

Fail closed phù hợp với nhiều luồng nhạy cảm, nhưng cần thiết kế availability và recovery. Không âm thầm giảm bảo vệ để giữ dịch vụ hoạt động.

## 26. Logging, telemetry và plaintext exposure

Encryption kết thúc tại endpoint, nơi dữ liệu có thể xuất hiện trong memory, log, trace, crash dump, WAF, APM hoặc support bundle.

Kiểm soát:

- Redact credential, token, cookie và dữ liệu nhạy cảm.
- Không log request/response body mặc định.
- Bảo vệ crash dump và diagnostic file.
- Hạn chế ai có thể xem plaintext tại proxy/gateway.
- Theo dõi negotiated protocol, cipher, peer identity và handshake failure.
- Alert certificate expiry, issuer change và plaintext fallback.
- Audit ai có quyền TLS inspection hoặc export traffic.

Telemetry nên lưu metadata cần cho điều tra, không lưu secret hoặc payload đầy đủ nếu không có mục đích được phê duyệt.

## 27. Encryption in transit cho control plane

Management API, identity endpoint, orchestration API, secret manager, KMS, CI/CD và admin console thường có quyền cao. Bảo vệ control plane cần đặc biệt chú ý.

Rà soát:

- Admin client xác minh TLS peer.
- Management endpoint không có HTTP/plaintext fallback.
- mTLS hoặc strong client authentication khi phù hợp.
- Federation/token endpoint dùng issuer và audience đúng.
- Kết nối giữa control plane và controller được mã hóa.
- Audit sink và log export được bảo vệ.
- Support/vendor connection có scope và thời hạn.

Một control plane có TLS nhưng credential bị gửi qua URL hoặc log vẫn có thể bị compromise. Kết hợp channel protection với identity và access control.

## 28. Network segmentation và encryption

Segmentation giới hạn đường đi; encryption bảo vệ nội dung trên đường đó. Hai biện pháp giải quyết các rủi ro khác nhau.

Thiết kế:

- Tách management, workload, data và user network.
- Hạn chế route và egress tới destination cần thiết.
- Dùng TLS/mTLS trên traffic qua boundary có rủi ro.
- Dùng IPsec/VPN cho site link theo threat model.
- Hạn chế lateral movement giữa subnet/cluster.
- Xác minh certificate ngay cả khi traffic đi qua private link.
- Giám sát plaintext flow còn tồn tại.

Không dùng VPN như lý do bỏ TLS cho API hoặc database. Nếu gateway giải mã tunnel, traffic sau gateway cần policy riêng.

## 29. Legacy system và compensating controls

Thiết bị hoặc phần mềm cũ có thể không hỗ trợ protocol hiện đại, certificate validation hoặc key rotation.

Nếu chưa thể thay:

- Cô lập network và chỉ cho phép peer cần thiết.
- Dùng gateway/proxy bảo vệ ở ranh giới.
- Hạn chế loại dữ liệu và quyền truy cập.
- Không cho truy cập từ Internet hoặc user subnet.
- Giám sát traffic và authentication.
- Có owner, exception expiry và replacement plan.
- Kiểm thử gateway không tạo plaintext bypass.

Compensating control không biến protocol yếu thành an toàn. Ghi rõ rủi ro còn lại và thời hạn xử lý.

## 30. Inventory cho encryption in transit

Inventory cần liên kết data flow với protocol, endpoint identity, key và termination point.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Flow | Flow ID, purpose, owner, classification | Nhận diện luồng |
| Source/destination | Service, hostname, port, environment | Xác định endpoint |
| Path | Proxy, gateway, broker, tunnel, backend hop | Xác định mọi hop |
| Protocol | TLS/IPsec/SSH/STARTTLS/application encryption | Cơ chế bảo vệ |
| Policy | Version, cipher profile, fallback | Baseline |
| Identity | Certificate, issuer, SAN, mTLS principal | Xác minh peer |
| Key | Key reference, owner, storage, rotation | Quản lý bí mật |
| Termination | TLS endpoint, plaintext processing point | Trust boundary |
| Lifecycle | Renewal, expiry, revocation, exception | Vòng đời |
| Monitoring | Handshake, protocol, expiry, alert | Phát hiện |
| Evidence | Last scan, test, observed_at | Xác minh |

Ví dụ bản ghi:

```yaml
flow_id: orders-api-to-database
purpose: read-order-records
owner: orders-platform
classification: confidential-business-data
source:
  service: orders-api
  environment: production
destination:
  service: orders-database
  hostname: orders-db.internal.example.invalid
  port: 5432
transport:
  protocol: TLS
  minimum_version: TLSv1.2
  preferred_version: TLSv1.3
  hostname_verification: required
  client_authentication: workload_identity
trust:
  ca_reference: approved-private-ca-bundle
  key_reference: vault://orders/prod/db-client-key
topology:
  intermediaries: []
  termination: database-endpoint
governance:
  config_source: protected-iac
  exception: none
monitoring:
  handshake_audit: enabled
  expiry_alert: enabled
```

Các giá trị chỉ minh họa. Không lưu private key hoặc secret value trong inventory; chỉ lưu reference, metadata certificate và policy evidence.

## 31. Kiểm thử encryption in transit có phạm vi

Kiểm thử cần xác định source, destination, mọi hop, protocol, client và hành động được phép. Dùng endpoint thử nghiệm hoặc kiểm tra read-only trên luồng được ủy quyền.

Kế hoạch nên ghi:

- Flow ID, source/destination, port và owner.
- Data classification và trust boundary.
- Protocol/version/cipher policy dự kiến.
- Certificate/CA identity và hostname.
- TLS termination và backend hop.
- Read-only test hay thay đổi trong sandbox/maintenance window.
- Không capture payload nhạy cảm hoặc key production.
- Giới hạn request, thời gian và handshake rate.
- Điều kiện dừng, rollback và contact.
- Evidence lưu metadata, không lưu plaintext.

Các bước xác minh:

1. Đối chiếu flow và topology với inventory.
2. Kiểm tra protocol/version/cipher negotiated trên từng hop.
3. Xác minh certificate chain, SAN, hostname và trust anchor.
4. Kiểm tra mTLS/client authentication nếu áp dụng.
5. Xác nhận TLS termination và re-encryption backend.
6. Kiểm tra không có plaintext listener hoặc fallback ngoài policy.
7. Kiểm tra STARTTLS, VPN hoặc SSH peer validation theo protocol.
8. Kiểm tra log/trace không chứa payload hoặc credential.
9. Kiểm tra certificate expiry, renewal và rotation trong staging.
10. Xác minh private endpoint không làm mất yêu cầu TLS.
11. Sau khắc phục, lặp lại test và cập nhật inventory.

Không dùng packet capture để thu thập payload thật ngoài scope, không tắt certificate verification để làm test pass và không thử downgrade gây gián đoạn production.

## 32. Ứng phó khi encryption in transit bị suy yếu hoặc key bị lộ

Khi phát hiện plaintext flow, certificate sai, key compromise hoặc downgrade, cần xác định luồng và thời gian bị ảnh hưởng.

Quy trình:

1. Xác định flow, endpoint, protocol, certificate/key reference và thời điểm.
2. Bảo toàn handshake telemetry, config history, network log và change record.
3. Xác định payload/data class đã truyền và các hop có thể đọc plaintext.
4. Chặn plaintext/fallback hoặc cô lập endpoint theo runbook.
5. Revoke certificate/key hoặc trust relationship bị compromise.
6. Cấp key/certificate mới và triển khai trên mọi replica/client.
7. Kiểm tra proxy, gateway, broker, backup, log và capture có thể chứa dữ liệu.
8. Rotate credential/application secret nếu có thể đã bị quan sát.
9. Xác minh client/server chỉ chấp nhận policy mới.
10. Kiểm tra downstream data access và incident notification theo policy.
11. Cập nhật inventory, alert, exception và replacement plan.

Không chỉ đổi certificate nếu private key còn trong image, backup hoặc log. Cần tìm bản sao, thu hồi trust và xác minh runtime endpoint đang dùng key mới.

## 33. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên theo độ nhạy dữ liệu, exposure của network, số hop, điểm plaintext, trust validation và khả năng key bị compromise.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Data sensitivity | Payload có credential, PII, financial hoặc security data không? |
| Exposure | Flow đi qua Internet, shared network hay partner không? |
| Protocol | Có plaintext, TLS cũ hoặc fallback không? |
| Peer validation | Client/server có xác minh đúng identity không? |
| Topology | Có hop giải mã hoặc backend plaintext không? |
| Key protection | Key có exportable, shared hoặc hardcoded không? |
| Lifecycle | Renewal, rotation và revocation có hoạt động không? |
| Legacy | Exception có owner, scope và expiry không? |
| Observability | Có phát hiện downgrade, expiry và handshake failure không? |
| Recovery | Có thể thay key/cert và xác minh mọi consumer không? |

Các trường hợp cần ưu tiên cao:

- Public hoặc shared-network flow truyền dữ liệu nhạy cảm bằng plaintext.
- Client bỏ hostname/certificate validation.
- Backend hop plaintext sau TLS termination.
- Private key dùng chung hoặc nằm trong image/repository.
- Database, broker hoặc admin endpoint cho phép TLS optional.
- STARTTLS fallback plaintext cho kết nối nhạy cảm.
- Legacy exception không owner hoặc không expiry.
- Không thể xác định nơi TLS kết thúc và payload được giải mã.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ flow có encryption policy inventory | Đo coverage |
| Tỷ lệ hop đáp ứng minimum protocol | Đo protocol compliance |
| Số plaintext flow còn lại | Theo dõi exposure |
| Tỷ lệ client verify hostname/chain | Đo peer validation |
| Tỷ lệ backend hop dùng TLS khi yêu cầu | Đo path protection |
| Số certificate/key sắp hết hạn hoặc quá hạn | Theo dõi lifecycle |
| Số key có quyền export/read rộng | Đo key exposure |
| Số downgrade/fallback event | Phát hiện policy regression |
| Tỷ lệ flow có owner và test evidence | Đo governance |
| Thời gian revoke/rotate sau compromise | Đo containment |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không dùng số endpoint HTTPS làm thước đo duy nhất; cần kiểm tra mọi hop, peer validation và nơi plaintext xuất hiện.

## 34. Ví dụ thực hành: bảo vệ kết nối giữa API gateway và database

Một ứng dụng đặt sau cloud API gateway. Client kết nối HTTPS tới gateway, nhưng gateway chuyển tiếp request tới application qua HTTP trong subnet dùng chung. Application kết nối database bằng TLS nhưng driver tắt hostname verification để chấp nhận certificate cũ. Một file cấu hình dùng chung chứa client certificate private key cho nhiều môi trường.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Gateway-to-app dùng HTTP | Payload nhạy cảm đi plaintext | Bật TLS re-encryption và verify backend |
| Database driver bỏ hostname verification | Có thể kết nối tới server giả | Cấu hình CA và hostname đúng |
| Private key dùng chung | Một key lộ ảnh hưởng nhiều môi trường | Tách key theo service/environment |
| Không có expiry alert | Certificate hết hạn gây outage | Tự động renewal và rollout verification |
| Log gateway có request body | Plaintext tồn tại sau termination | Redact và hạn chế body logging |

Nhóm bật TLS trên backend hop, cấp certificate riêng cho application, cấu hình database driver xác minh chain và hostname, chuyển private key vào secret manager và bật expiry/handshake alert. Kiểm thử staging xác nhận hostname sai bị từ chối, backend không nhận HTTP và log không lưu credential.

Ví dụ cho thấy HTTPS ở edge không đủ. Encryption in transit cần theo toàn bộ data path và quản lý nơi giải mã, key và telemetry.

## 35. Sai lầm thường gặp

- **Chỉ bật HTTPS ở edge:** bỏ sót backend, replication và admin connection.
- **Coi private network là encryption:** traffic vẫn có thể bị nghe lén hoặc sửa đổi.
- **Dùng VPN thay TLS:** tunnel không xác minh application peer ở mọi hop.
- **Tắt hostname verification:** cho phép kết nối tới server sai danh tính.
- **Coi TLS là authorization:** peer hợp lệ vẫn có thể có quyền quá rộng.
- **Không bảo vệ private key:** certificate có thể bị mạo danh.
- **Bỏ qua broker, DLQ và archive:** message còn được lưu hoặc copy ở nơi khác.
- **Cho STARTTLS fallback plaintext:** tạo downgrade path.
- **Không inventory TLS termination:** không biết nơi payload thành plaintext.
- **Dùng chung key/certificate:** tăng blast radius khi compromise.
- **Không kiểm tra client cũ:** client có thể âm thầm fallback protocol yếu.
- **Log toàn payload sau giải mã:** telemetry trở thành điểm rò rỉ.
- **Không có rotation/recovery plan:** key/certificate mới không được nạp đồng đều.

## 36. Checklist quản lý encryption in transit

- [ ] Đã inventory source, destination, owner, data classification và mọi hop.
- [ ] Protocol được chọn theo threat model và policy hiện hành.
- [ ] TLS 1.3 được ưu tiên; TLS 1.2 chỉ giữ cho tương thích có kiểm soát.
- [ ] SSL, TLS 1.0/1.1 và protocol plaintext bị loại bỏ trên endpoint thông thường.
- [ ] Cipher policy dùng AEAD và key exchange hiện đại.
- [ ] Client xác minh certificate chain, SAN và hostname.
- [ ] mTLS/client authentication được áp dụng khi cần.
- [ ] TLS termination và mọi backend hop được ghi rõ.
- [ ] Database, broker, replication, backup, admin và connector được kiểm tra.
- [ ] SSH, IPsec/VPN, STARTTLS, webhook và file transfer có peer validation.
- [ ] Private key được bảo vệ, tách theo workload và không commit/bake vào image.
- [ ] Certificate issuance, renewal, rotation và revocation có owner.
- [ ] Application-level encryption được dùng khi intermediate không nên đọc payload.
- [ ] Private connectivity không thay thế TLS hoặc authentication.
- [ ] Legacy exception có owner, compensating control và expiry.
- [ ] Logging/trace không chứa payload hoặc credential không cần thiết.
- [ ] Monitoring phát hiện downgrade, plaintext, expiry và handshake failure.
- [ ] Kiểm thử có scope, xác minh mọi hop và không thu thập plaintext ngoài phép.
- [ ] Incident response bao gồm key revoke, credential rotation và downstream review.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Encryption in transit bảo vệ dữ liệu khi nó đi qua network, nhưng chỉ hiệu quả khi mọi hop cần thiết được mã hóa, peer được xác minh, key được quản lý và plaintext boundary được kiểm soát. Khi tổ chức lập bản đồ luồng, chọn protocol phù hợp, loại bỏ fallback yếu, kiểm tra backend path và duy trì vòng đời certificate/key, dữ liệu được bảo vệ nhất quán từ nguồn tới đích và có thể kiểm chứng bằng evidence.
