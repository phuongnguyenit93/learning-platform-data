# TLS endpoint

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định TLS endpoint trong ứng dụng web, API, dịch vụ nội bộ, quản trị và hạ tầng mạng.
- Giải thích TLS handshake, xác thực máy chủ, mã hóa phiên và vai trò của chứng thư số.
- Đánh giá cấu hình phiên bản TLS, cipher suite, SNI, ALPN và hostname verification.
- Quản lý vòng đời chứng thư và private key, bao gồm cấp phát, gia hạn, rotation và thu hồi.
- Thiết kế mutual TLS (mTLS) cho kết nối service-to-service khi cần xác thực hai chiều.
- Phân tích rủi ro tại load balancer, reverse proxy, ingress, service mesh và điểm TLS termination.
- Kiểm thử TLS endpoint trong phạm vi được phê duyệt và giám sát thay đổi cấu hình.

## 1. TLS endpoint là gì?

**TLS endpoint** là điểm cuối mạng tham gia thiết lập hoặc kết thúc một kết nối Transport Layer Security (TLS). Endpoint có thể là web server, API gateway, load balancer, reverse proxy, ingress controller, service mesh proxy, database listener hoặc dịch vụ nội bộ.

TLS cung cấp các thuộc tính chính:

- **Confidentiality:** mã hóa dữ liệu trên đường truyền để bên trung gian không dễ đọc nội dung.
- **Integrity:** phát hiện dữ liệu bị sửa đổi trong quá trình truyền.
- **Peer authentication:** xác minh danh tính của máy chủ và, nếu dùng mutual TLS, cả client.
- **Key establishment:** thiết lập khóa phiên để bảo vệ dữ liệu trao đổi.

TLS không tự xác minh người dùng có quyền truy cập tài nguyên nghiệp vụ. Một kết nối HTTPS hợp lệ vẫn cần authentication và authorization ở tầng ứng dụng.

TLS endpoint là một phần của network attack surface vì cấu hình, chứng thư, khóa riêng, hostname, giao thức và điểm kết thúc mã hóa đều ảnh hưởng tới khả năng bảo vệ kết nối.

## 2. Vì sao TLS endpoint cần được kiểm kê?

Một tổ chức có thể có nhiều điểm TLS khác nhau:

- Website công khai và API public.
- Admin console và cổng quản trị.
- API nội bộ giữa các service.
- Kết nối tới database, message broker và cache.
- Endpoint của Kubernetes ingress hoặc service mesh.
- Kết nối tới đối tác, payment provider và SaaS.
- Mail gateway, VPN gateway và dịch vụ truyền file.
- Endpoint trong môi trường staging, development và disaster recovery.

Mỗi endpoint có thể dùng chứng thư, CA, policy và owner khác nhau. Nếu chỉ kiểm tra website chính, tổ chức có thể bỏ sót endpoint cũ, cổng quản trị, hostname nội bộ hoặc dịch vụ phụ vẫn cho phép giao thức yếu.

### 2.1. Thông tin cần có trong inventory

| Trường | Nội dung |
|---|---|
| Endpoint ID | Mã định danh nội bộ |
| Hostname và port | Tên máy chủ và cổng lắng nghe |
| Environment | Production, staging, development hoặc DR |
| Service owner | Nhóm chịu trách nhiệm |
| TLS termination | Load balancer, proxy, ingress hay service |
| Protocol versions | Phiên bản TLS được hỗ trợ |
| Cipher policy | Nhóm cipher được cho phép |
| Certificate | Subject, SAN, issuer, serial và fingerprint |
| Validity | Thời điểm bắt đầu và hết hạn |
| Trust chain | Root/intermediate CA được tin cậy |
| Client authentication | Có yêu cầu mTLS hay không |
| ALPN/SNI | Giao thức ứng dụng và hostname routing |
| Downstream link | Kết nối tiếp theo và có tái mã hóa hay không |
| Monitoring | Theo dõi hết hạn, lỗi handshake và thay đổi |
| Evidence/review | Kết quả kiểm tra và ngày rà soát |

Inventory cần bao gồm endpoint public lẫn internal. Chỉ đưa vào danh sách những endpoint đã được xác minh từ DNS, cấu hình, cloud inventory hoặc dữ liệu mạng được phép truy cập.

## 3. TLS bảo vệ điều gì và không bảo vệ điều gì?

TLS bảo vệ dữ liệu trên kết nối giữa hai điểm TLS đã thương lượng thành công. Phạm vi bảo vệ phụ thuộc nơi TLS được kết thúc.

TLS có thể giúp bảo vệ:

- Credential và dữ liệu ứng dụng khi truyền qua mạng.
- Nội dung API request/response.
- Cookie và token trong quá trình truyền tới đúng endpoint.
- Tính toàn vẹn của dữ liệu trong phiên.
- Danh tính máy chủ thông qua chứng thư được xác minh.

TLS không tự giải quyết:

- Người dùng có quyền xem hoặc sửa dữ liệu hay không.
- Endpoint có lỗ hổng ứng dụng hay không.
- Server hoặc client đã bị xâm nhập hay chưa.
- Dữ liệu có an toàn khi lưu ở database, log hoặc backup hay không.
- Proxy có được tin cậy đúng cách hay không.
- Client có bỏ qua xác minh chứng thư hay không.
- Dữ liệu có bị ghi lại sau khi TLS termination hay không.

Nếu TLS kết thúc ở load balancer rồi backend nhận HTTP không mã hóa, đoạn từ load balancer tới backend không còn được TLS bảo vệ. Phải đánh giá riêng từng đoạn của đường truyền.

## 4. TLS handshake ở mức khái niệm

TLS handshake là quá trình client và server thương lượng tham số bảo mật, xác thực peer và thiết lập khóa phiên.

Một luồng TLS 1.3 đơn giản:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as TLS Server
    C->>S: ClientHello (SNI, ALPN, supported versions, key share)
    S->>C: ServerHello (selected parameters, key share)
    S->>C: EncryptedExtensions
    S->>C: Certificate
    S->>C: CertificateVerify
    S->>C: Finished
    C->>S: Finished
    Note over C,S: Hai bên dùng khóa phiên để bảo vệ application data
    C->>S: Encrypted application data
    S->>C: Encrypted application data
~~~

Sơ đồ thể hiện một handshake TLS 1.3 điển hình, có thể khác khi dùng PSK, resumption hoặc client certificate authentication.

### 4.1. ClientHello

Client gửi các thông tin thương lượng như phiên bản TLS hỗ trợ, nhóm thuật toán, key share, SNI và ALPN. Những trường này giúp server chọn cấu hình và dịch vụ phù hợp.

### 4.2. ServerHello và key establishment

Server chọn tham số được hỗ trợ và gửi dữ liệu cần thiết để hai bên tạo khóa phiên. Với các cấu hình hiện đại, trao đổi khóa ephemeral giúp đạt forward secrecy.

### 4.3. Chứng thư và chữ ký

Server gửi certificate chain và bằng chứng sở hữu private key tương ứng. Client kiểm tra chữ ký handshake để xác nhận peer nắm giữ khóa riêng liên quan tới chứng thư.

### 4.4. Finished và application data

Hai bên xác nhận transcript handshake bằng dữ liệu xác thực. Khi handshake hoàn tất, application data được mã hóa và kiểm tra toàn vẹn bằng khóa phiên.

### 4.5. TLS 1.2 và TLS 1.3

Handshake và bộ tham số khác nhau giữa các phiên bản. TLS 1.3 loại bỏ nhiều thuật toán cũ và rút gọn handshake; TLS 1.2 vẫn có thể được dùng với cấu hình an toàn khi cần tương thích. Không nên suy luận mọi endpoint hỗ trợ TLS 1.2 đều yếu; cần kiểm tra cipher và cấu hình thực tế.

## 5. Xác minh chứng thư máy chủ

Mã hóa chỉ có ý nghĩa nếu client kết nối đúng máy chủ. Nếu client không xác minh danh tính server, kẻ trung gian có thể dựng endpoint giả và kết thúc TLS riêng với client.

### 5.1. Certificate chain

Chứng thư server thường được ký bởi intermediate CA, rồi liên kết tới root CA mà client tin cậy. Client cần kiểm tra chuỗi chữ ký và trust anchor theo trust store hoặc policy đã cấu hình.

Server nên gửi đầy đủ intermediate certificate cần thiết. Root certificate thường đã có trong trust store của client và không cần được gửi như một phần chain.

### 5.2. Hostname verification

Tên hostname mà client truy cập phải khớp với Subject Alternative Name (SAN) phù hợp trong chứng thư. CN không nên được dùng làm cơ chế thay thế SAN trong các triển khai hiện đại.

Ví dụ, client truy cập api.example.test thì chứng thư cần có SAN phù hợp với hostname đó. Một chứng thư hợp lệ về chữ ký nhưng không khớp hostname vẫn phải bị từ chối.

### 5.3. Validity period

Client kiểm tra thời gian hiện tại nằm trong khoảng Not Before và Not After của chứng thư. Đồng hồ hệ thống sai có thể gây lỗi xác minh hoặc làm sai lệch đánh giá hết hạn.

### 5.4. Key usage và extended key usage

Chứng thư cần có mục đích sử dụng phù hợp, chẳng hạn server authentication. Client và server cần áp dụng đúng policy cho loại chứng thư và vai trò của nó.

### 5.5. Revocation

Certificate có thể bị thu hồi trước khi hết hạn. Tùy hệ thống, việc kiểm tra trạng thái có thể dùng OCSP, OCSP stapling, CRL hoặc cơ chế quản lý trust riêng.

Không phải mọi client đều xử lý revocation giống nhau. Cần hiểu hành vi thực tế, thời gian cache và cách hệ thống phản ứng khi không thể kiểm tra trạng thái.

## 6. Subject Alternative Name, wildcard và hostname

SAN là phần quan trọng để xác định hostname được chứng thư bảo vệ.

### 6.1. SAN cụ thể

Chứng thư có thể chứa nhiều DNS name để bảo vệ một nhóm endpoint liên quan. Chỉ đưa vào SAN các hostname thực sự cần thiết và thuộc quyền quản lý.

### 6.2. Wildcard certificate

Wildcard certificate có thể bao phủ một cấp hostname theo quy tắc xác minh, ví dụ *.example.test. Nó không tự động bao phủ nhiều cấp hostname sâu hơn.

Wildcard giúp giảm số chứng thư nhưng private key có thể trở thành tài sản có phạm vi ảnh hưởng rộng. Nếu key bị lộ, nhiều dịch vụ có thể bị ảnh hưởng.

### 6.3. Tránh SAN quá rộng

Không đưa hostname nội bộ, môi trường thử nghiệm hoặc tên hệ thống không cần thiết vào chứng thư public. SAN có thể làm lộ cấu trúc tên dịch vụ và mở rộng phạm vi khi key bị xâm phạm.

### 6.4. Hostname alias và CNAME

Nếu DNS alias trỏ tới một dịch vụ, client vẫn xác minh hostname mà nó dùng để kết nối. Cấu hình chứng thư, SNI và routing cần tương thích với tên public/alias được sử dụng.

## 7. Quản lý certificate lifecycle

Chứng thư số có vòng đời từ yêu cầu, cấp phát, triển khai, gia hạn, rotation đến thu hồi.

### 7.1. Cấp phát

Chỉ cấp chứng thư cho hostname và chủ thể được xác minh. Dùng CA được tổ chức tin cậy, quy trình phê duyệt và quyền issuance tối thiểu.

### 7.2. Triển khai

Triển khai certificate chain và private key vào đúng endpoint. Hạn chế quyền đọc key, tránh đưa key vào source code, image hoặc log.

### 7.3. Gia hạn

Gia hạn trước ngày hết hạn với khoảng đệm đủ để xử lý lỗi DNS, CA, deployment hoặc propagation. Tự động hóa renewal nhưng cần giám sát kết quả và xác minh chứng thư mới thực sự được endpoint phục vụ.

### 7.4. Rotation

Rotation thay chứng thư hoặc khóa theo kế hoạch, khi có thay đổi chính sách hoặc khi nghi ngờ key bị lộ. Với hệ thống phân tán, cần rollout theo trình tự để tránh gián đoạn.

### 7.5. Revocation

Khi private key bị xâm phạm hoặc chứng thư không còn được phép sử dụng, thu hồi theo quy trình CA và thay thế chứng thư. Đồng thời kiểm tra endpoint, bản sao key, secret store và các bản triển khai cũ.

### 7.6. Cleanup

Xóa certificate/key cũ khỏi nơi không còn cần thiết theo chính sách lưu trữ và điều tra. Không xóa bằng chứng trước khi hoàn tất quy trình incident response.

## 8. Bảo vệ private key

Private key là thành phần nhạy cảm nhất của chứng thư. Nếu key bị lộ, bên khác có thể giả mạo endpoint trong điều kiện client tin chứng thư và kết nối tới máy chủ giả.

Biện pháp:

- Tạo key trong môi trường được kiểm soát.
- Dùng HSM, KMS hoặc secret manager phù hợp khi có thể.
- Hạn chế quyền đọc/export private key.
- Không commit key vào repository.
- Không đưa key vào container image hoặc artifact.
- Không chia sẻ một private key cho nhiều dịch vụ nếu không cần.
- Theo dõi truy cập và thao tác export key.
- Có quy trình rotation và xử lý compromise.
- Sao lưu theo policy với quyền và mã hóa phù hợp.

### 8.1. Tách quyền

Quyền cấp chứng thư, triển khai certificate và truy cập private key có thể thuộc các vai trò khác nhau. Phân tách nhiệm vụ giúp giảm nguy cơ một tài khoản có thể tự cấp và sử dụng credential cho nhiều hệ thống.

### 8.2. Key trong container và orchestration

Không đóng gói private key vào image. Dùng secret mount hoặc cơ chế workload identity được nền tảng hỗ trợ, giới hạn namespace và service account có quyền truy cập.

### 8.3. Key logging và debug

Không bật TLS key logging trong production trừ khi có quy trình chẩn đoán đặc biệt được phê duyệt, kiểm soát và giới hạn chặt. File key log có thể cho phép giải mã traffic đã ghi lại tương ứng.

## 9. Phiên bản TLS và cipher suite

### 9.1. Phiên bản giao thức

Ưu tiên TLS 1.3 khi client và hạ tầng hỗ trợ. Duy trì TLS 1.2 khi có yêu cầu tương thích và cấu hình cipher an toàn. Tắt SSL và các phiên bản TLS cũ không còn được hỗ trợ theo policy.

Không bật giao thức cũ chỉ để giải quyết lỗi tương thích mà chưa xác định client, mức rủi ro và thời hạn ngoại lệ.

### 9.2. Cipher suite

Ưu tiên cipher suite hiện đại sử dụng authenticated encryption with associated data (AEAD), ví dụ các lựa chọn AES-GCM hoặc ChaCha20-Poly1305 được nền tảng hỗ trợ.

Tránh các lựa chọn yếu hoặc lỗi thời như RC4, DES/3DES, export cipher, NULL encryption và các cấu hình không cung cấp xác thực toàn vẹn phù hợp.

### 9.3. Khác biệt trong TLS 1.3

Cipher suite TLS 1.3 xác định thuật toán mã hóa và hash cho record protection; key exchange và chữ ký được thương lượng riêng. Không áp dụng cách diễn giải cipher suite TLS 1.2 cho TLS 1.3.

### 9.4. Forward secrecy

Dùng cơ chế trao đổi khóa ephemeral phù hợp để giảm khả năng một private key dài hạn bị lộ trong tương lai làm giải mã traffic cũ đã ghi lại. Forward secrecy không bảo vệ endpoint đã bị xâm nhập trong lúc phiên đang hoạt động.

### 9.5. Compression và thuật toán cũ

Không bật TLS compression hoặc thuật toán lỗi thời nếu không có lý do tương thích được đánh giá. Giữ runtime, thư viện TLS và hệ điều hành được cập nhật.

## 10. SNI và nhiều hostname trên một endpoint

Server Name Indication (SNI) cho phép client gửi hostname trong ClientHello để server chọn certificate và cấu hình virtual host phù hợp.

Một listener có thể phục vụ nhiều hostname. Cần bảo đảm:

- Hostname hợp lệ ánh xạ tới certificate đúng.
- Hostname không xác định không rơi vào một virtual host nhạy cảm.
- Default certificate không vô tình tiết lộ dịch vụ hoặc hostname nội bộ.
- Certificate và routing được cập nhật đồng bộ.
- Không dùng SNI như bằng chứng authorization của người dùng.

SNI giúp chọn endpoint/certificate. Nó không thay thế hostname verification của client hoặc kiểm tra quyền tại ứng dụng.

## 11. ALPN và giao thức ứng dụng

Application-Layer Protocol Negotiation (ALPN) cho phép client và server thương lượng giao thức ứng dụng chạy trên kết nối TLS.

Ví dụ:

- http/1.1
- h2 cho HTTP/2
- h3 trong HTTP/3 qua QUIC/TLS 1.3

Cần bảo đảm giao thức được chọn phù hợp với endpoint và policy. Reverse proxy, gateway và backend phải nhất quán về giao thức, header và cách xử lý kết nối.

Không suy ra rằng kết nối an toàn chỉ vì ALPN chọn HTTP/2 hoặc HTTP/3. Các kiểm soát xác thực, authorization và ứng dụng vẫn cần được thực hiện.

## 12. Mutual TLS (mTLS)

TLS thông thường thường xác thực server với client. Mutual TLS yêu cầu cả client và server xác thực bằng chứng chỉ.

mTLS thường được dùng cho:

- Service-to-service trong môi trường nội bộ.
- Kết nối workload tới API nhạy cảm.
- Tích hợp đối tác hoặc thiết bị được quản lý.
- Control plane và data plane.
- Hệ thống yêu cầu nhận diện client ở tầng transport.

### 12.1. Xác minh client certificate

Server cần kiểm tra:

- Certificate chain tới CA được tin cậy cho client.
- Thời hạn và trạng thái chứng thư.
- Key usage và extended key usage phù hợp.
- SAN hoặc identity claim được ánh xạ tới workload/client.
- Chính sách issuer, namespace hoặc nhóm được phép.
- Quy trình rotation và revocation.

Không chỉ kiểm tra chứng thư có chữ ký hợp lệ. Cần xác định client certificate tương ứng với workload nào và workload đó có được phép gọi API cụ thể hay không.

### 12.2. mTLS không thay thế authorization

Một service có chứng thư hợp lệ vẫn chỉ được phép gọi những API và hành động đã được cấp quyền. Ánh xạ certificate identity sang service identity, role và scope cần rõ ràng.

### 12.3. Trust domain và CA riêng

Nếu dùng private CA cho workload, cần quản lý trust domain, issuance, rotation và phân tách môi trường. Không tin mọi chứng thư được ký bởi một CA quá rộng nếu chỉ một nhóm service cần được phép kết nối.

### 12.4. Rotation không gián đoạn

Trong môi trường nhiều service, có thể cần giai đoạn trust song song cho CA/certificate mới và cũ, sau đó loại bỏ trust cũ theo lịch. Theo dõi workload chưa cập nhật để tránh gián đoạn.

## 13. TLS termination và ranh giới tin cậy

TLS có thể kết thúc ở nhiều vị trí:

- Load balancer.
- Reverse proxy.
- API gateway.
- Kubernetes ingress.
- Service mesh sidecar.
- Ứng dụng trực tiếp.

### 13.1. TLS termination tại load balancer

Client thiết lập TLS tới load balancer. Nếu load balancer chuyển tiếp HTTP tới backend, đoạn nội bộ không được mã hóa ở tầng ứng dụng.

Điều này có thể được chấp nhận trong một vùng mạng được kiểm soát theo threat model, nhưng cần đánh giá dữ liệu, ranh giới mạng, quyền truy cập và khả năng nghe lén nội bộ.

### 13.2. Re-encryption tới backend

Load balancer có thể mở kết nối TLS mới tới backend. Cần xác minh chứng thư backend, hostname hoặc identity, và cấu hình trust CA. Chỉ bật mã hóa mà không xác minh server backend vẫn có thể tạo rủi ro kết nối nhầm.

### 13.3. End-to-end TLS

Trong một số kiến trúc, TLS được duy trì tới ứng dụng cuối hoặc qua các proxy có xác thực riêng. Cần hiểu rõ nơi dữ liệu được giải mã và thành phần nào có quyền xem plaintext.

### 13.4. Forwarded headers

Proxy có thể thêm X-Forwarded-Proto, Forwarded hoặc header tương tự để backend biết request ban đầu dùng HTTPS. Backend chỉ nên tin header từ proxy được xác thực hoặc mạng proxy đã kiểm soát.

Nếu client có thể gửi header giả và backend tin nó, logic redirect, cookie Secure hoặc URL generation có thể bị sai.

### 13.5. Proxy protocol và identity propagation

Nếu dùng PROXY protocol hoặc cơ chế truyền metadata kết nối, chỉ chấp nhận từ proxy được tin cậy. Không mở listener cho nguồn tùy ý có thể tự khai báo địa chỉ client hoặc thông tin kết nối.

## 14. HTTP redirect, HSTS và bảo vệ HTTPS

### 14.1. Redirect HTTP sang HTTPS

Redirect giúp client chuyển sang HTTPS nhưng request đầu tiên vẫn có thể được gửi qua HTTP nếu người dùng bắt đầu từ URL không bảo mật. Với dữ liệu nhạy cảm, không nên dựa duy nhất vào redirect.

### 14.2. HTTP Strict Transport Security (HSTS)

HSTS yêu cầu browser đã nhận policy sử dụng HTTPS cho hostname trong thời hạn được chỉ định.

Ví dụ header:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Chỉ bật includeSubDomains khi mọi subdomain thuộc phạm vi đều hỗ trợ HTTPS và đã được kiểm tra. Preload cần quy trình riêng và hiểu tác động dài hạn.

### 14.3. Secure cookie

Cookie phiên nên có thuộc tính Secure để chỉ được gửi qua HTTPS. Kết hợp HttpOnly, SameSite và các kiểm soát session phù hợp. TLS không tự bảo vệ cookie khỏi XSS hoặc lạm dụng session trên endpoint đã bị xâm nhập.

### 14.4. Không để HTTP endpoint nhạy cảm tồn tại song song

Rà soát listener HTTP, alternate port, health endpoint và hostname phụ. Nếu HTTP cần tồn tại cho mục đích nội bộ hoặc redirect, giới hạn chức năng và mạng truy cập.

## 15. TLS session resumption và 0-RTT

### 15.1. Session resumption

TLS có thể tái sử dụng thông tin phiên để giảm chi phí handshake. Cần quản lý ticket key, thời hạn và phạm vi chia sẻ giữa các server.

Nếu ticket key bị lộ, phạm vi ảnh hưởng có thể bao gồm khả năng giả mạo hoặc giải mã theo điều kiện giao thức và cách triển khai. Bảo vệ và rotation ticket key theo hướng dẫn của nền tảng.

### 15.2. TLS 1.3 0-RTT

0-RTT có thể cho phép client gửi dữ liệu sớm khi nối lại phiên. Dữ liệu 0-RTT có nguy cơ replay trong một số điều kiện.

Không dùng 0-RTT cho thao tác không idempotent hoặc hành động có side effect nếu hệ thống không có cơ chế chống replay phù hợp. Đánh giá riêng endpoint, method và dữ liệu được phép gửi sớm.

### 15.3. Session lifetime

Giới hạn thời gian và cơ chế resumption theo rủi ro. Khi cần thu hồi nhanh, cần hiểu cách ticket và session cache được vô hiệu hóa trên tất cả node.

## 16. DNS, routing và TLS identity

TLS xác minh hostname mà client kết nối, nhưng DNS và routing quyết định client đến địa chỉ nào.

Cần xem xét:

- DNS record có được quản lý và giám sát không?
- Có hostname cũ trỏ tới endpoint không còn owner không?
- CNAME có trỏ tới dịch vụ bên thứ ba đã bị bỏ không?
- Split-horizon DNS có tạo khác biệt giữa nội bộ và bên ngoài không?
- Certificate SAN có bao phủ đúng hostname được sử dụng không?
- SNI routing có ánh xạ tới đúng virtual host không?
- Có nguy cơ subdomain takeover hoặc endpoint dangling không?

Một certificate hợp lệ cho hostname không chứng minh DNS target hoặc service backend vẫn thuộc quyền kiểm soát của tổ chức. Cần quản lý cả DNS record, domain ownership và lifecycle của dịch vụ.

## 17. TLS giữa service và workload identity

Trong môi trường microservices, nhiều kết nối diễn ra bên trong mạng nội bộ. Không nên mặc định traffic nội bộ an toàn chỉ vì nằm trong private subnet.

Thiết kế nên:

- Xác định service identity rõ ràng.
- Dùng mTLS hoặc cơ chế mã hóa/xác thực phù hợp với threat model.
- Giới hạn trust giữa namespace, workload và môi trường.
- Quản lý certificate tự động với thời hạn phù hợp.
- Xác minh danh tính peer ở mỗi kết nối hoặc theo cơ chế nền tảng.
- Kết hợp network policy và application authorization.
- Theo dõi certificate rotation và lỗi handshake.
- Tránh chia sẻ một client certificate cho nhiều service không liên quan.

Service mesh có thể tự động cấp và xoay certificate, nhưng cần quản lý control plane, CA, trust domain và policy. Cấu hình mesh sai có thể tạo một trust domain quá rộng.

## 18. TLS endpoint trên cloud và container platform

TLS endpoint có thể nằm ở managed load balancer, API gateway, ingress controller, CDN hoặc workload.

### 18.1. Managed certificate

Dịch vụ cloud có thể quản lý issuance và renewal. Owner vẫn cần kiểm tra hostname, domain validation, quyền certificate manager và endpoint đang gắn chứng thư nào.

### 18.2. Secret và key access

Hạn chế workload, operator và người dùng có quyền đọc hoặc export private key. Theo dõi audit log của KMS, secret manager và certificate manager.

### 18.3. Ingress và gateway

Rà soát:

- TLS listener và host rule.
- Default certificate.
- TLS policy và protocol version.
- Redirect HTTP.
- Client authentication.
- Backend protocol và trust.
- Secret reference và namespace.
- Cấu hình fallback khi certificate thiếu hoặc hết hạn.

### 18.4. Public và private endpoint

Endpoint nội bộ cũng cần inventory và kiểm soát trust. Không dùng chứng thư public hoặc private theo thói quen mà không xét đối tượng client, hostname và CA trust.

## 19. TLS inspection và proxy doanh nghiệp

Một số môi trường doanh nghiệp dùng TLS inspection proxy để kiểm tra traffic. Proxy kết thúc TLS từ client rồi tạo một kết nối TLS khác tới server.

Điều này làm thay đổi ranh giới tin cậy:

- Client tin CA inspection do tổ chức cài đặt.
- Proxy có thể đọc plaintext trong lúc kiểm tra.
- Proxy cần bảo vệ private key và log.
- Kết nối proxy tới server thật vẫn phải xác minh certificate đúng.
- Một số ứng dụng dùng certificate pinning có thể không tương thích.
- Phải có policy cho dữ liệu nhạy cảm, ngoại lệ và quyền truy cập.

TLS inspection không nên được xem là mã hóa end-to-end. Cần công khai trust boundary và kiểm soát dữ liệu mà proxy có thể đọc.

## 20. Certificate pinning và client trust

Certificate pinning là cơ chế client giới hạn certificate hoặc public key được chấp nhận cho một dịch vụ.

Pinning có thể giảm một số rủi ro CA compromise hoặc trust store bị thay đổi, nhưng tạo chi phí vận hành:

- Pin cũ có thể làm client ngừng kết nối khi certificate/key rotation.
- Khó xử lý emergency certificate replacement.
- Cần backup pin và kế hoạch chuyển đổi.
- Có nguy cơ khóa người dùng khỏi dịch vụ nếu rollout sai.

Không triển khai pinning chỉ vì nghĩ rằng nó luôn an toàn hơn xác minh certificate chain chuẩn. Đánh giá nền tảng client, threat model, khả năng cập nhật và quy trình recovery.

## 21. Lỗi cấu hình và kiểu tấn công liên quan TLS

| Vấn đề | Tác động | Kiểm soát |
|---|---|---|
| Certificate expired | Client từ chối kết nối hoặc người dùng bỏ qua cảnh báo | Tự động gia hạn và cảnh báo |
| Hostname mismatch | Client có thể kết nối sai endpoint nếu bỏ qua xác minh | SAN chính xác và hostname verification |
| Untrusted chain | Không xác minh được issuer | Chain đầy đủ và trust store đúng |
| Weak protocol | Hạ mức bảo vệ hoặc tương thích với cấu hình cũ | Chỉ bật phiên bản được hỗ trợ |
| Weak cipher | Giảm bảo mật phiên | Cipher policy hiện đại |
| Private key exposure | Giả mạo endpoint hoặc ảnh hưởng phiên | HSM/KMS, access control, rotation |
| TLS downgrade | Thương lượng cấu hình yếu hơn trong điều kiện dễ bị tấn công | Tắt protocol yếu và dùng cấu hình hiện đại |
| Missing mTLS validation | Client không được xác minh đúng | Kiểm tra chain, identity và policy |
| Incorrect proxy trust | Header giả hoặc plaintext trên hop nội bộ | Trust proxy rõ và re-encryption |
| Misconfigured HSTS | Browser vẫn có thể dùng HTTP hoặc subdomain lỗi | Rollout có kiểm tra |
| Session ticket key exposure | Ảnh hưởng session resumption | Bảo vệ và rotation ticket key |
| 0-RTT replay | Lặp lại request có side effect | Tắt hoặc giới hạn 0-RTT |
| Dangling DNS | Hostname trỏ tới dịch vụ không còn kiểm soát | DNS inventory và cleanup |
| Unmonitored internal TLS | Endpoint yếu bị bỏ sót | Inventory và kiểm tra định kỳ |

Không nên kết luận TLS endpoint an toàn chỉ vì browser hiển thị biểu tượng khóa. Cần kiểm tra hostname, chain, protocol, key management, proxy path và consumer thực tế.

## 22. Giám sát và cảnh báo TLS endpoint

### 22.1. Theo dõi certificate expiry

Đặt cảnh báo theo nhiều mốc trước ngày hết hạn, đủ thời gian xử lý renewal và deployment. Cảnh báo cần gắn owner và quy trình escalation.

### 22.2. Theo dõi thay đổi certificate

Theo dõi issuer, SAN, serial, fingerprint và public key theo chính sách. Thay đổi bất thường có thể do renewal hợp lệ hoặc sự cố; cần đối chiếu change record.

### 22.3. Handshake telemetry

Theo dõi:

- TLS version được thương lượng.
- Cipher suite và ALPN.
- Handshake failure và alert.
- Client certificate failure.
- Hostname/SNI không được nhận diện.
- Tỷ lệ kết nối từ client legacy.
- Lỗi xác minh certificate ở backend.

Không ghi private key, session secret hoặc dữ liệu nhạy cảm của handshake vào log.

### 22.4. Certificate Transparency

Với certificate public, theo dõi Certificate Transparency log có thể giúp phát hiện certificate mới được cấp cho domain của tổ chức ngoài quy trình dự kiến. Cần có owner xác minh vì một số certificate mới có thể được cấp hợp lệ bởi nhà cung cấp hoặc hệ thống tự động.

### 22.5. Endpoint discovery

Kết hợp DNS inventory, cloud asset inventory, load balancer configuration, service discovery và dữ liệu network monitoring được phép. Định kỳ tìm endpoint mới, endpoint bỏ owner và cổng TLS không nằm trong danh sách.

## 23. Ứng phó sự cố TLS và certificate compromise

Khi nghi ngờ private key hoặc certificate bị xâm phạm:

1. Ghi nhận endpoint, certificate fingerprint, issuer, thời gian và dấu hiệu.
2. Xác định private key nào có thể bị ảnh hưởng và nơi key được triển khai.
3. Đánh giá phạm vi hostname, service, tenant và client tin certificate.
4. Bảo toàn audit log, deployment history và bằng chứng liên quan.
5. Phê duyệt containment theo quy trình incident response.
6. Thu hồi certificate và cấp key/certificate mới qua quy trình tin cậy.
7. Cập nhật endpoint, load balancer, proxy, ingress và client trust khi cần.
8. Xoay secret, session ticket key hoặc credential liên quan nếu có bằng chứng ảnh hưởng.
9. Xác minh endpoint phục vụ chain mới và client từ chối certificate cũ theo policy.
10. Kiểm tra traffic, DNS và hoạt động bất thường trong khoảng thời gian nghi vấn.
11. Cập nhật inventory, owner, cảnh báo và nguyên nhân gốc.

Không chỉ thay file certificate mà giữ nguyên private key đã bị lộ. Khi key compromise, phải tạo key mới và quản lý certificate mới theo quy trình phù hợp.

## 24. Quy trình kiểm thử TLS endpoint có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi hostname, port, môi trường, endpoint owner, nguồn kiểm tra và giới hạn. Chỉ kiểm tra hệ thống được tổ chức cho phép.

### Bước 2: Thu thập cấu hình

Lấy cấu hình listener, TLS termination, protocol policy, certificate chain, SAN, trust store, SNI, ALPN và mTLS nếu có.

### Bước 3: Kiểm tra certificate

Xác minh:

- Subject và SAN khớp hostname.
- Chain tới trust anchor dự kiến.
- Validity period và đồng hồ.
- Key usage và extended key usage.
- Issuer, serial và fingerprint.
- Trạng thái thu hồi theo policy.

### Bước 4: Kiểm tra giao thức và cipher

Dùng scanner hoặc công cụ TLS đã được phê duyệt để xác nhận phiên bản và cipher suite được hỗ trợ. Không thực hiện stress test hoặc dò quét phạm vi rộng ngoài kế hoạch.

### Bước 5: Kiểm tra hostname và SNI

Kết nối với hostname chính xác, xác nhận certificate và virtual host được chọn đúng. Kiểm tra hostname phụ chỉ khi nằm trong phạm vi.

### Bước 6: Kiểm tra mTLS

Với endpoint yêu cầu client certificate, xác nhận client hợp lệ được chấp nhận và client không có certificate hoặc certificate không được tin cậy bị từ chối. Dùng chứng thư test được cấp riêng.

### Bước 7: Kiểm tra proxy path

Xác nhận TLS được kết thúc ở đâu, backend có được mã hóa lại hay không và header forwarded chỉ được tin từ proxy được phê duyệt.

### Bước 8: Kiểm tra HTTP security behavior

Xác nhận redirect HTTPS, HSTS, Secure cookie và cache/header policy phù hợp. Không chỉ dựa vào response của homepage.

### Bước 9: Ghi bằng chứng

Ghi thời điểm, công cụ, endpoint, certificate fingerprint, negotiated version/cipher, kết quả và owner. Không lưu private key hoặc session secret trong báo cáo.

### Bước 10: Regression

Sau khi sửa cấu hình, kiểm tra lại cả client hợp lệ và trường hợp phải bị từ chối. Xác nhận endpoint production và backend path thực sự dùng policy mới.

## 25. Ví dụ lệnh kiểm tra trong phạm vi được phép

Các lệnh sau minh họa việc quan sát endpoint đã được phê duyệt. Thay hostname bằng endpoint test thuộc quyền kiểm tra của nhóm.

Kiểm tra handshake, SNI và certificate chain:

~~~bash
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts -verify_return_error
~~~

Kiểm tra response header qua HTTPS:

~~~bash
curl -I https://api.example.test/health
~~~

Xem thông tin certificate từ file đã được cung cấp hợp lệ:

~~~bash
openssl x509 -in server-cert.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

Các lệnh này không thay thế kiểm tra cipher đầy đủ, cấu hình proxy, mTLS policy hoặc xác minh quyền ứng dụng. Không dùng tùy chọn bỏ qua certificate verification trong kiểm thử xác nhận an toàn vì nó che giấu chính lỗi cần phát hiện.

## 26. Ví dụ thực tế: API công khai qua load balancer và backend nội bộ

Một tổ chức cung cấp API công khai qua load balancer. Load balancer giữ certificate public và chuyển request tới nhiều backend service trong private network.

Quy trình đánh giá:

1. **Lập bản đồ:** ghi hostname public, listener, certificate, load balancer, backend service và network segment.
2. **Xác minh certificate:** kiểm tra SAN, chain, expiry, issuer và private key storage.
3. **Kiểm tra protocol:** xác nhận TLS 1.2/1.3 theo policy và loại bỏ protocol yếu.
4. **Kiểm tra SNI/ALPN:** xác nhận hostname route và giao thức ứng dụng đúng.
5. **Kiểm tra hop nội bộ:** xác định backend nhận HTTP hay TLS; nếu cần bảo vệ nội bộ, bật re-encryption và xác minh certificate backend.
6. **Kiểm tra forwarded headers:** chỉ tin header từ load balancer đã xác thực; backend không chấp nhận giá trị giả từ client.
7. **Kiểm tra authorization:** API vẫn xác minh user, scope và quyền tài nguyên sau TLS.
8. **Kiểm tra monitoring:** cảnh báo certificate expiry, handshake failure và thay đổi fingerprint.
9. **Kiểm tra rotation:** triển khai certificate mới theo quy trình không gián đoạn và xác nhận mọi node dùng bản mới.
10. **Báo cáo:** ghi endpoint, cấu hình, rủi ro, owner và thời hạn khắc phục.

Kết quả mong muốn là mọi hop có ranh giới tin cậy rõ, client xác minh đúng server, backend không tin metadata kết nối giả và certificate có vòng đời được quản lý.

## 27. Mẫu inventory cho TLS endpoint

Ví dụ metadata minh họa:

~~~yaml
endpoint_id: API-PUBLIC-001
hostname: api.example.test
port: 443
environment: production
service_owner: api-platform
termination:
  component: public-load-balancer
  downstream_protocol: tls
tls_policy:
  minimum_version: TLSv1.2
  preferred_version: TLSv1.3
  legacy_protocols: disabled
  approved_cipher_policy: platform-modern-default
certificate:
  issuer: approved-public-ca
  san:
    - api.example.test
  private_key_location: managed-key-store
  renewal: automated
  expiry_monitoring: enabled
client_authentication:
  mtls: false
http:
  hsts: enabled
  redirect_http: enabled
monitoring:
  handshake_failures: enabled
  certificate_changes: enabled
  expiry_alerts: enabled
review:
  owner: api-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Policy thực tế cần được đối chiếu với client được hỗ trợ, tiêu chuẩn tổ chức và cấu hình của nền tảng.

## 28. Những sai lầm thường gặp

**Chỉ bật HTTPS rồi xem là đủ:** vẫn cần hostname verification, protocol policy, certificate lifecycle và kiểm tra proxy path.

**Bỏ qua xác minh certificate ở client:** mã hóa tới endpoint giả không bảo đảm kết nối đúng server.

**Dùng chứng thư hết hạn hoặc sai SAN:** client hợp lệ có thể từ chối hoặc người dùng bị hướng dẫn bỏ qua cảnh báo.

**Không gửi intermediate certificate:** một số client không xây dựng được chain dù server certificate hợp lệ.

**Dùng private key chung quá rộng:** một key bị lộ có thể ảnh hưởng nhiều service và hostname.

**Cho phép TLS cũ để tương thích vô thời hạn:** ngoại lệ cần owner, biện pháp bù trừ và ngày hết hạn.

**Cho rằng mTLS thay thế authorization:** certificate xác định client nhưng không tự cấp quyền trên mọi API.

**Chỉ mã hóa client tới load balancer:** bỏ qua đoạn nội bộ sau TLS termination có thể để lộ plaintext.

**Tin X-Forwarded-Proto từ mọi nguồn:** client có thể giả mạo header nếu backend không giới hạn trusted proxy.

**Không theo dõi certificate expiry:** renewal tự động có thể thất bại mà không ai nhận cảnh báo.

**Không rotation sau key compromise:** cấp certificate mới bằng key cũ không xử lý được việc private key đã lộ.

**Bật 0-RTT cho mọi endpoint:** request có side effect có thể chịu rủi ro replay.

**Dùng pinning mà không có recovery plan:** certificate rotation có thể khiến client hợp lệ mất kết nối.

**Chỉ kiểm tra endpoint public:** internal service, admin port và staging cũng có thể là đường vào.

## 29. Checklist rà soát TLS endpoint

- [ ] Đã kiểm kê public, internal, admin và third-party TLS endpoint.
- [ ] Mỗi endpoint có hostname, port, owner và environment.
- [ ] Đã xác định vị trí TLS termination và mọi downstream hop.
- [ ] Client xác minh certificate chain và hostname.
- [ ] SAN khớp hostname được sử dụng.
- [ ] Certificate validity, issuer, key usage và trust chain hợp lệ.
- [ ] Intermediate certificate được triển khai đầy đủ.
- [ ] Private key được bảo vệ bằng quyền tối thiểu và kho phù hợp.
- [ ] Certificate renewal, rotation và revocation có owner.
- [ ] TLS 1.3 được ưu tiên khi tương thích; TLS 1.2 được cấu hình an toàn khi cần.
- [ ] SSL và TLS phiên bản lỗi thời bị tắt theo policy.
- [ ] Cipher suite hiện đại và authenticated encryption được sử dụng.
- [ ] Forward secrecy được hỗ trợ theo cấu hình nền tảng.
- [ ] SNI chọn đúng certificate và virtual host.
- [ ] ALPN chỉ thương lượng giao thức được hỗ trợ.
- [ ] mTLS xác minh chain, client identity và authorization nếu được dùng.
- [ ] Backend hop được mã hóa lại khi threat model yêu cầu.
- [ ] Forwarded header chỉ được tin từ proxy được xác thực.
- [ ] HTTP redirect, HSTS và Secure cookie được cấu hình phù hợp.
- [ ] Session ticket key và 0-RTT có policy rõ ràng.
- [ ] DNS, CNAME và endpoint dangling được rà soát.
- [ ] TLS inspection proxy có trust boundary và policy dữ liệu rõ.
- [ ] Certificate expiry, fingerprint change và handshake failure được giám sát.
- [ ] Kiểm thử bao phủ certificate, hostname, protocol, cipher, SNI, ALPN và mTLS.
- [ ] Có quy trình incident response khi private key bị xâm phạm.
- [ ] Inventory, evidence, owner và lịch review được cập nhật.

## 30. Kết luận

TLS endpoint là ranh giới bảo vệ quan trọng của network attack surface. Một kết nối an toàn cần nhiều điều kiện đồng thời: client xác minh đúng danh tính server, certificate chain và hostname hợp lệ, protocol/cipher được cấu hình hiện đại, private key được bảo vệ và các hop sau TLS termination có trust boundary rõ ràng.

Quản lý TLS không dừng ở việc cài chứng thư. Tổ chức cần kiểm kê endpoint, quản lý certificate lifecycle, tự động gia hạn có giám sát, rotation khi cần, xác thực mTLS theo identity và authorization, bảo vệ proxy, DNS, session resumption và các giao thức ứng dụng. Kiểm thử định kỳ cùng giám sát expiry, handshake và thay đổi certificate giúp phát hiện cấu hình sai trước khi gây gián đoạn hoặc mở rộng đường tấn công.

## Thuật ngữ cần nhớ

- **TLS endpoint:** điểm cuối mạng thiết lập hoặc kết thúc kết nối TLS.
- **TLS handshake:** quá trình thương lượng tham số, xác thực peer và tạo khóa phiên.
- **Certificate chain:** chuỗi chứng thư liên kết server certificate tới trust anchor.
- **SAN:** Subject Alternative Name, danh sách danh tính như DNS hostname trong chứng thư.
- **Hostname verification:** kiểm tra hostname client truy cập khớp với chứng thư.
- **Private key:** khóa bí mật dùng để chứng minh quyền sở hữu khóa công khai hoặc thực hiện ký.
- **Cipher suite:** tập thuật toán dùng để bảo vệ kết nối TLS theo phiên bản giao thức.
- **Forward secrecy:** thuộc tính hạn chế việc lộ khóa dài hạn làm giải mã phiên cũ.
- **SNI:** Server Name Indication, hostname client gửi để server chọn certificate/virtual host.
- **ALPN:** Application-Layer Protocol Negotiation, thương lượng giao thức ứng dụng.
- **mTLS:** mutual TLS, cơ chế xác thực cả client và server bằng certificate.
- **TLS termination:** điểm mà kết nối TLS được giải mã hoặc kết thúc.
- **HSTS:** HTTP Strict Transport Security, policy yêu cầu browser sử dụng HTTPS.
- **OCSP:** Online Certificate Status Protocol, cơ chế truy vấn trạng thái thu hồi certificate.
- **0-RTT:** cơ chế gửi dữ liệu sớm khi nối lại TLS 1.3 session, có rủi ro replay.
- **Certificate pinning:** giới hạn certificate hoặc public key mà client chấp nhận.

