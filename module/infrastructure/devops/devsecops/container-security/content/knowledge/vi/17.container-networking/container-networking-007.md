# Mã hóa kết nối cùng xác thực giữa dịch vụ

> **Chương:** Mạng container  
> **Bài học:** Mã hóa kết nối cùng xác thực giữa dịch vụ  
> **Phạm vi:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container từ build, kiểm tra image, SBOM, registry và secrets đến giai đoạn chạy workload. Bài này tập trung vào **bảo vệ đường truyền service-to-service** trong Docker/Kubernetes: bảo mật TLS, xác thực hai chiều (mTLS), danh tính workload, phân quyền truy cập, vận hành certificate và cách chứng minh kết nối thực sự được bảo vệ.

## 1. Vì sao mạng nội bộ của container vẫn cần mã hóa và xác thực?

Giả sử dịch vụ `checkout` gọi `orders`, còn `orders` truy vấn `inventory` và gửi dữ liệu tới `payments`. Các thành phần có thể chạy ở các Pod khác nhau, node khác nhau hoặc cluster khác nhau. Lưu lượng “bên trong cluster” không mặc nhiên an toàn: node, container hoặc thành phần mạng có thể bị xâm nhập; cấu hình routing/proxy sai có thể chuyển yêu cầu đến đích khác; certificate cũ có thể bị lộ; một Pod cùng namespace có thể thử truy cập API nhạy cảm.

Một kết nối cần trả lời **bốn câu hỏi độc lập**:

1. **Bảo mật kênh truyền:** nội dung có được mã hóa và bảo vệ tính toàn vẹn trên đoạn mạng cần bảo vệ không?
2. **Xác thực máy chủ:** client có chắc đang nói chuyện với đúng dịch vụ đích, không phải máy chủ giả danh?
3. **Xác thực máy khách:** máy chủ có biết workload nào đang yêu cầu, thay vì chỉ biết địa chỉ IP nguồn?
4. **Phân quyền:** dù đã xác thực danh tính, workload đó có **được phép** thực hiện thao tác đang yêu cầu hay không?

TLS dùng đúng cách thường đáp ứng (1) và (2). **Mutual TLS (mTLS)** thêm xác thực bằng chứng danh tính phía client cho (3). **AuthorizationPolicy/RBAC/ACL và quy tắc ứng dụng** cần giải quyết (4). Không được đồng nhất “có mTLS” với “mọi client có chứng chỉ đều được phép gọi mọi API”.

### Mục tiêu học tập

Hoàn thành bài học, người học có thể:

- Phân biệt TLS một chiều, mTLS, mã hóa lớp mạng bằng IPsec/WireGuard, NetworkPolicy và HTTPS qua gateway.
- Giải thích certificate chain, trust root, SAN, EKU, SNI, CA, thời hạn, khóa riêng, chính sách danh tính.
- Xác định điểm bắt đầu/kết thúc mã hóa cho app TLS, ingress/gateway, sidecar service mesh và CNI encryption.
- Thiết kế danh tính workload và phân quyền least-privilege cho các lời gọi service-to-service.
- Tạo CA và chứng chỉ **chỉ trong môi trường lab**, thử kết nối mTLS với OpenSSL và xác minh các trường hợp cần bị từ chối.
- Cấu hình Pod Kubernetes phục vụ mTLS bằng Nginx, gọi bằng curl qua Service DNS, kiểm tra lỗi thiếu client certificate.
- Xây quy trình certificate issuance/rotation, logging, phát hiện sai cấu hình và xử lý lộ private key.

**Điều kiện:** đã biết Pod, Service, namespace, DNS nội bộ, NetworkPolicy và Linux/Docker/Kubernetes cơ bản. Lab A cần OpenSSL 1.1.1+ với TLS 1.3; Lab B cần quyền trên cluster **thử nghiệm** và công cụ `kubectl`. Các tên miền `.invalid` và CA thử nghiệm không được dùng để xác thực production.

## 2. Mô hình đe dọa và ranh giới tin cậy

Sơ đồ một luồng gọi API:

```mermaid
flowchart LR
  U["Client / ingress"] -->|"HTTPS"| G["Gateway"]
  G -->|"TLS hoặc mTLS, tùy cấu hình"| C["checkout Pod"]
  C -->|"mTLS east-west"| O["orders Pod"]
  O -->|"mTLS east-west"| P["payments Pod"]
  O -->|"TLS"| D["Database / API bên ngoài"]
  CA["Workload identity / CA"] -. "Cấp và xoay SVID/certificate" .-> C
  CA -. "Cấp và xoay SVID/certificate" .-> O
  CA -. "Cấp và xoay SVID/certificate" .-> P
```

Từ hình trên không thể kết luận mọi đoạn đã mã hóa. Cần đo/kiểm tra **từng đoạn**:

- Client → gateway: thường là HTTPS công khai. Nếu TLS kết thúc ở gateway, gateway → Pod có thể là plaintext trừ khi đã cấu hình re-encryption/mTLS.
- Pod → Pod trong cluster: có thể dùng TLS trực tiếp, mTLS qua mesh, chỉ mã hóa ở CNI hoặc hoàn toàn không mã hóa.
- Pod → dịch vụ ngoài cluster: cần TLS, xác minh hostname/SAN và kiểm soát egress, không giả định HTTP request dùng HTTPS chỉ vì route đi qua gateway.
- App → proxy/sidecar **trong cùng Pod**: ở một số mô hình mesh, đoạn nội bộ này vẫn có thể là plaintext; mTLS áp dụng giữa các proxy/workload endpoints và không thay thế bảo vệ process/volume trong Pod.
- Node → node: WireGuard/IPsec có thể mã hóa overlay traffic nhưng không tự chứng minh mỗi lời gọi đến từ service account nào.

### 2.1. Những đối thủ và lỗi cấu hình nên xét

| Rủi ro | Ví dụ | Biện pháp liên quan |
| --- | --- | --- |
| Đọc trộm lưu lượng | Kẻ tấn công có quyền quan sát đường mạng giữa nodes | TLS/mTLS, mã hóa tunnel nếu phù hợp |
| Giả mạo server | DNS/route dẫn client tới server giả, client bỏ hostname verification | Xác minh chain + SAN/hostname, trust root |
| Giả mạo client | Pod lạ gọi API nội bộ không yêu cầu client cert | mTLS và ràng buộc danh tính caller |
| Client hợp lệ nhưng gọi sai quyền | `analytics` có cert CA tin cậy nhưng muốn gọi API xóa đơn hàng | AuthorizationPolicy + authz ứng dụng |
| CA bị cấp quyền quá rộng | Mọi team đều có quyền phát hành cert cho bất kỳ tên dịch vụ | Phân quyền issuance, trust domain riêng |
| Private key bị lộ | Key được đưa vào image, log, ConfigMap hoặc CI artifact | Secret management, TTL ngắn, rotate/revoke, audit |
| Phiên bản TLS yếu | Bật TLS 1.0/1.1 hoặc cipher không phù hợp | TLS 1.3 ưu tiên, TLS 1.2 an toàn khi cần, cấu hình policy |
| Đường vòng plaintext | Service có thêm cổng HTTP mà policy bỏ sót | Inventory ports, default-deny, kiểm thử âm |
| Mesh cấu hình permissive | Client chưa vào mesh vẫn gọi được workload | mTLS STRICT theo phạm vi, kiểm tra exclusions |
| Tin cậy node quá mức | Node bị chiếm có quyền đọc memory của Pod hoặc cert/key của sidecar | Node hardening và cô lập; mTLS không phải giải pháp cho host compromise |

**Đặc biệt:** Kể cả TLS hoàn hảo cũng không bảo vệ dữ liệu khi một endpoint hợp lệ đã bị xâm nhập. Bảo vệ image, secrets, ServiceAccount, capability/seccomp và runtime detection vẫn cần song song.

## 3. TLS một chiều và mTLS khác nhau thế nào?

### 3.1. TLS thông thường: client xác minh server

Với HTTPS:

1. Client kết nối tới tên dịch vụ và trao đổi thông tin handshake (phiên bản TLS, thuật toán, key shares, SNI, ALPN nếu áp dụng).
2. Server xuất trình certificate chain; client kiểm tra chữ ký, trust root, thời hạn, mục đích dùng chứng chỉ và **tên định danh trong SAN**.
3. Hai phía hoàn tất xác lập các khóa phiên để bảo vệ tính bí mật và toàn vẹn của các thông điệp sau handshake.
4. Client gửi HTTP/gRPC trên kênh đã được bảo vệ.

Client **không nhất thiết có certificate** trong TLS một chiều. Server có thể xác thực người gọi bằng token JWT, API key, cookie hoặc cơ chế khác ở tầng ứng dụng. Vì vậy **TLS một chiều vẫn là TLS an toàn** khi server verification đúng và cơ chế client authentication/app authorization phù hợp.

### 3.2. mTLS: cả hai phía kiểm chứng danh tính

Trong mTLS, server yêu cầu client xuất trình chứng chỉ và kiểm tra bằng chứng sở hữu private key tương ứng trong handshake. Luồng khái niệm:

```mermaid
sequenceDiagram
  participant C as checkout (client)
  participant S as orders (server)
  C->>S: ClientHello (SNI, protocol, key share)
  S-->>C: Server certificate + handshake proof
  C->>C: Verify CA chain, SAN, expiry, EKU
  S-->>C: CertificateRequest
  C->>S: Client certificate + proof of possession
  S->>S: Verify client CA chain, EKU, identity
  C->>S: Encrypted application request
  S->>S: Authorization: checkout được gọi endpoint này?
  S-->>C: Encrypted application response
```

Thứ tự thông điệp cụ thể phụ thuộc phiên bản TLS, ví dụ TLS 1.3, nên sơ đồ chỉ thể hiện trách nhiệm của mỗi phía. **mTLS không có nghĩa server tự biết client được phép:** phải map identity từ chứng chỉ (SAN URI/DNS, SPIFFE ID hoặc trường được tổ chức phê duyệt) vào chính sách.

### 3.3. So sánh nhanh

| Tính chất | TLS một chiều | mTLS |
| --- | --- | --- |
| Traffic encryption/integrity | Có, nếu handshake và cấu hình hợp lệ | Có |
| Client xác minh server | Bắt buộc theo chính sách an toàn | Bắt buộc theo chính sách an toàn |
| Server xác minh client bằng TLS cert | Không bắt buộc | Có |
| Server biết danh tính caller | Qua auth layer khác hoặc không biết | Qua danh tính client certificate sau verify |
| Authorization cho từng API | Vẫn phải thiết kế riêng | Vẫn phải thiết kế riêng |
| Vòng đời certificate | Thường server cert + trust root | Cả server và client cert/key + trust root |
| Vận hành ở nhiều Pod | Ứng dụng phải tích hợp hoặc proxy terminate | Cần PKI/rotation/identity controls chặt hơn |

## 4. Cấu trúc PKI: CA, leaf certificate và trust bundle

Một triển khai nội bộ có thể có root CA được quản lý offline, một hoặc nhiều intermediate CA với quyền cấp giới hạn, và leaf certificate cấp cho workload.

```text
Root CA (trust anchor đã phân phối an toàn)
    └── Intermediate CA (issuer cho trust domain)
          ├── orders server certificate (serverAuth)
          ├── checkout client certificate (clientAuth)
          └── payments workload certificate (theo policy)
```

**Root CA không nên nằm dưới dạng private key trong image/Pod.** Một Pod chỉ cần public trust bundle phù hợp để xác minh peer, cộng private key/certificate của **chính workload đó** nếu thực hiện mTLS. Quyền ký certificate nên dành cho CA issuer chuyên trách, không cấp cho tất cả ứng dụng.

### 4.1. Kiểm tra gì trên certificate?

| Thuộc tính | Ví dụ | Cách đánh giá |
| --- | --- | --- |
| Issuer/chain | Issuer trung gian do tổ chức tin cậy | Xác minh chain đến đúng trust anchor; không tự nhận bất kỳ CA nào |
| `notBefore` / `notAfter` | Từ 01:00 đến 13:00 UTC | Nằm trong cửa sổ hiệu lực và có đồng hồ hệ thống chính xác |
| Subject Alternative Name (SAN) | `DNS:orders.mtls-lab.svc` | Client so với **tên đích dự kiến**; không chỉ tin CN |
| Extended Key Usage (EKU) | `serverAuth` hoặc `clientAuth` | Certificate đúng mục đích khi xác thực server/client |
| Key Usage | `digitalSignature`, v.v. | Phù hợp key type/TLS policy và mục đích chứng chỉ |
| Basic Constraints | `CA:FALSE` trên leaf | Leaf không được dùng làm CA trong chain |
| Public key / thuật toán chữ ký | ECDSA hoặc RSA đủ mạnh theo policy | Không dùng thuật toán/độ dài khóa bị tổ chức cấm |
| Private key | Không chứa trong cert công khai | Bảo vệ riêng, giới hạn quyền file/Secret, rotation |

**SNI (Server Name Indication)** cho phép client cho biết tên host muốn đến khi handshake, hữu ích khi server cung cấp nhiều chứng chỉ. **SNI không thay việc kiểm tra SAN** và không phải bằng chứng xác thực client. Tương tự, CA chain đúng nhưng hostname sai phải bị từ chối.

### 4.2. Certificate identity và workload identity

Có hai cách định danh phổ biến:

- **DNS identity**: `orders.mtls-lab.svc` hoặc tên công khai. Client verify hostname; phù hợp với nhiều ứng dụng HTTPS.
- **Workload identity**: danh tính logic như `spiffe://example.org/ns/payments/sa/checkout` được đưa vào URI SAN theo cơ chế SPIFFE X.509 SVID hoặc token tương ứng. Phù hợp phân quyền theo service account/workload, không lệ thuộc IP hoặc DNS.

**SPIFFE ID không tự xuất hiện chỉ vì viết chuỗi `spiffe://...` vào certificate.** Cần một trust domain và hệ thống attestation/issuer (ví dụ SPIRE hoặc mesh control plane) quản lý, bảo đảm chỉ đúng workload mới được cấp danh tính đó. Còn certificate do người học tự ký trong lab chỉ chứng minh logic TLS, **không phải SVID do một hệ thống attestation production phát hành**.

### 4.3. Mức độ tin cậy của CA cần giới hạn

Một server chấp nhận mọi client certificate do cùng CA ký **không đồng nghĩa** chỉ cho phép workload `checkout`. Nếu các nhóm khác có chứng chỉ hợp lệ cùng CA, họ cũng có thể hoàn tất mTLS. Hãy thêm một lớp **authorization** kiểm tra danh tính chính xác sau khi xác minh chain; khi có nhiều tenant, cân nhắc trust domains, issuer và policy khác nhau để giảm phạm vi ảnh hưởng.

## 5. Những cách triển khai mã hóa service-to-service

| Mô hình | TLS kết thúc ở đâu | Ưu điểm | Hạn chế cần quản lý |
| --- | --- | --- | --- |
| **Ứng dụng tự triển khai TLS/mTLS** | Trong process ứng dụng | Kết nối được bảo vệ đến tận ứng dụng; kiểm soát TLS và identity rõ | Cần xử lý cert/key, reload, client policy và ngôn ngữ/framework |
| **Ingress/Gateway TLS termination** | Ở ingress/gateway | Hợp lý cho traffic vào cluster; dễ tập trung certificate | Đoạn gateway→app có thể plaintext nếu không re-encrypt |
| **Service mesh sidecar/ambient** | Ở data plane proxy/mesh node theo mô hình | Workload identity, mTLS tự động và chính sách thống nhất | Tin cậy control plane, proxy/key, mesh coverage; app→proxy có thể plaintext |
| **CNI/node overlay encryption** | Tầng mạng giữa nodes/pods theo CNI | Mã hóa overlay không cần sửa ứng dụng | Không tự xác thực danh tính ứng dụng hay quyết định quyền API |
| **TLS qua egress gateway** | App→egress/gateway→external tùy cấu hình | Dễ kiểm soát kết nối ngoài cluster và audit | Cần xác định mọi chặng, upstream TLS verify và quyền egress |
| **NetworkPolicy** | Không terminate TLS; lọc L3/L4 | Giới hạn ai được thiết lập kết nối | **Không mã hóa**; không thay mTLS hay authz L7 |

### 5.1. Chọn cách nào?

- Đối với dịch vụ đã hỗ trợ HTTPS/gRPC TLS tốt và đội có thể quản lý cert: app-level TLS phù hợp, nhất là khi yêu cầu xác thực tới tận process.
- Với nhiều microservices đa ngôn ngữ, có nhu cầu identity và authorization nhất quán: service mesh có thể giảm công vận hành certificate tại ứng dụng, nhưng cần đánh giá chi phí proxy, upgrade và ranh giới plaintext.
- Với mã hóa node-to-node: CNI overlay encryption là một lớp phòng thủ bổ sung hữu ích; **không coi là mTLS giữa hai service**.
- Với API public qua gateway: phải mô tả cả public TLS và kết nối **backend**. Dừng TLS tại ingress mà backend dùng HTTP có thể hợp lệ trong một threat model hẹp, nhưng không được gắn nhãn “end-to-end encryption” nếu còn đoạn plaintext.

## 6. Thiết kế danh tính và phân quyền trước khi cấu hình TLS

Hãy bắt đầu bằng **ma trận giao tiếp**, không phải danh sách port mở:

| Caller | Callee | Giao thức/port | Danh tính dự kiến | Quyền cần cấp |
| --- | --- | --- | --- | --- |
| `checkout` | `orders` | gRPC/TLS 8443 | `spiffe://prod.example/ns/shop/sa/checkout` | `CreateOrder`, `GetOrder` |
| `orders` | `inventory` | HTTPS 8443 | `spiffe://prod.example/ns/shop/sa/orders` | `ReserveStock` |
| `orders` | `payments` | HTTPS 8443 | `spiffe://prod.example/ns/shop/sa/orders` | `AuthorizePayment`, không được refund |
| `analytics` | `orders` | HTTPS 8443 | `spiffe://prod.example/ns/analytics/sa/reporting` | Chỉ đọc dữ liệu tổng hợp |
| `debug-pod` | `payments` | Không cho phép | Bất kỳ danh tính debug | **Deny** |

Danh tính trên là **minh họa thiết kế**; để chạy được, issuer phải phát hành identity đúng và authz phải map theo đúng kiểu SAN/claim được công cụ hỗ trợ.

### 6.1. Nguyên tắc cho policy

1. Server chỉ chấp nhận certificate từ issuer/trust domain được duyệt.
2. Server hoặc policy engine **lấy danh tính từ certificate đã verify**, không từ HTTP header do client tự gửi (như `X-Client-ID`).
3. Phân quyền theo **principal/service identity và action**, không chỉ theo Pod IP hoặc namespace.
4. Khi có L7 API, kiểm soát method/path/gRPC method nếu engine hỗ trợ; giữ kiểm tra quyền dữ liệu/tài nguyên ở ứng dụng.
5. Deny mặc định cho request không có identity, identity không nằm trong allowlist hoặc role không đủ.
6. Không đưa private key/cert production vào container image, Git, Dockerfile, ConfigMap hoặc CI logs.

### 6.2. Các danh tính không nên trộn lẫn

- Kubernetes ServiceAccount dùng để định danh Pod khi gọi API server và có thể được dùng để chứng thực workload cho hệ thống cấp SVID.
- SPIFFE ID hoặc certificate SAN dùng trong mTLS là danh tính mà peer trực tiếp xác minh.
- Registry credentials dùng để pull image; không tự cho phép gọi service nội bộ.
- JWT user cuối dùng để phân quyền thao tác theo người dùng; không tự thay thế xác thực service đang chuyển tiếp request.
- SNI/Host header mô tả tên server, **không phải** bằng chứng rằng client thuộc một ServiceAccount.

Một request có thể cần **đồng thời** mTLS xác thực service caller, JWT xác thực người dùng và policy kiểm tra cả hai ngữ cảnh trước khi thực hiện hành động nhạy cảm.

## 7. Cấu hình TLS an toàn: các lựa chọn cơ bản

### 7.1. Phiên bản TLS và thuật toán

- Ưu tiên TLS 1.3 khi tất cả endpoint hỗ trợ; TLS 1.2 chỉ dùng bộ cipher/protocol đã được tổ chức cho phép.
- Không cho phép SSLv2/SSLv3, TLS 1.0/1.1 hoặc cipher yếu theo baseline bảo mật.
- Dùng thư viện TLS được vá và cấu hình kiểm tra certificate/hostname bắt buộc.
- Với gRPC/HTTP/2, kiểm tra **ALPN** phù hợp (ví dụ `h2`) và cách proxy chuyển tiếp protocol; TLS thành công nhưng ALPN sai vẫn có thể khiến ứng dụng lỗi.
- Thận trọng với TLS 1.3 0-RTT cho thao tác có tác dụng phụ vì rủi ro replay; không bật nếu chưa có kiểm soát chống replay và hiểu rõ ứng dụng.

### 7.2. Không được bỏ verification

Các cấu hình dưới đây chỉ nên xuất hiện trong **thử nghiệm lỗi có kiểm soát**, không được chấp nhận trong production:

```text
curl -k / --insecure
verify=False trong HTTP client
InsecureSkipVerify=true trong Go
NODE_TLS_REJECT_UNAUTHORIZED=0
Bỏ hostname verification để tránh lỗi SAN
Tự tin cậy mọi certificate từ bất kỳ CA nào
```

Khi certificate không khớp SAN, cách sửa là **phát hành lại certificate đúng danh tính hoặc gọi đúng tên dịch vụ**, không phải tắt kiểm tra hostname.

### 7.3. Bảo vệ certificate và private key

- CA private key nên ở hệ thống quản lý khóa/issuer chuyên trách, tránh nằm trong Pod/CI job nghiệp vụ.
- Leaf private key lưu qua secret store/CSI/SPIFFE Workload API hoặc Kubernetes Secret được phân quyền chặt; không bake vào image.
- Secret Kubernetes cần RBAC tối thiểu, encryption at rest phù hợp, audit, backup policy và quản lý quyền của CSI/operator.
- Giữ thời hạn ngắn **phù hợp với khả năng auto-renew**, nhưng không xoay nhanh hơn mức ứng dụng có thể reload.
- Theo dõi expiration, thất bại cấp mới, revocation và khả năng xác minh trong thời gian CA migration.
- Không xuất private key, client token hoặc HTTP Authorization headers ra log/tracing. Public certificate có thể được quan sát để kiểm tra nhưng phải tránh thu gom thông tin không cần thiết.

## 8. Lab A — Tự tạo CA thử nghiệm và xác minh mTLS bằng OpenSSL

**Mục tiêu:** phát hành CA/leaf cert trong thư mục tạm riêng, bắt server yêu cầu client certificate, kiểm tra trường hợp kết nối hợp lệ, thiếu client cert và hostname sai. Lab chỉ dùng loopback `127.0.0.1`, không gửi credential ra mạng công cộng.

**Điều kiện:** Bash, OpenSSL 1.1.1+ có hỗ trợ `-addext` và TLS 1.3; cổng `8443` trên máy lab chưa bị chiếm. Hai terminal cùng sử dụng một thư mục lab. **Không sử dụng CA tạo trong bài này ở production.**

### Bước 1 — Tạo thư mục riêng và CA

Trên máy của người học, mở Terminal A:

```bash
umask 077
mkdir -p "$HOME/mtls-container-lab"
cd "$HOME/mtls-container-lab"

openssl req -x509 -newkey rsa:3072 -nodes \
  -keyout ca.key -out ca.crt \
  -days 2 -sha256 \
  -subj "/CN=Container mTLS Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl x509 -in ca.crt -noout -subject -issuer -dates
```

`ca.key` là **private key** có quyền ký chứng chỉ trong lab. `-nodes` tạo key chưa mã hóa để tiện chạy demo; quyền truy cập filesystem được giảm bằng `umask 077`. Ở production, cần bảo vệ CA key bằng cơ chế quản trị đáng tin và không phân phối private key sang Pod.

### Bước 2 — Cấp server certificate đúng DNS SAN

Tạo file extension dùng khi ký certificate:

```bash
cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:orders.mtls-lab.svc,DNS:orders.mtls-lab.svc.cluster.local
EOF

openssl req -new -newkey rsa:3072 -nodes \
  -keyout server.key -out server.csr \
  -subj "/CN=orders.mtls-lab.svc"

openssl x509 -req -in server.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out server.crt -days 1 -sha256 -extfile server.ext

openssl x509 -in server.crt -noout \
  -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

Hai tên DNS trong SAN giúp dùng cùng server certificate để thực hành local với `-verify_hostname orders.mtls-lab.svc` và sau đó với Kubernetes Service DNS. Một cluster có cấu hình domain khác `cluster.local` vẫn có thể dùng tên ngắn `orders.mtls-lab.svc` nếu DNS nội bộ hỗ trợ.

### Bước 3 — Cấp client certificate

```bash
cat > client.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
subjectAltName=URI:urn:mtls-lab:client-a
EOF

openssl req -new -newkey rsa:3072 -nodes \
  -keyout client.key -out client.csr \
  -subj "/CN=mtls-lab-client-a"

openssl x509 -req -in client.csr \
  -CA ca.crt -CAkey ca.key -CAserial ca.srl \
  -out client.crt -days 1 -sha256 -extfile client.ext

openssl verify -CAfile ca.crt -purpose sslserver \
  -verify_hostname orders.mtls-lab.svc server.crt

openssl verify -CAfile ca.crt -purpose sslclient client.crt
```

**Kỳ vọng:** hai lệnh `openssl verify` trả `OK`. Điều này kiểm tra chain và các ràng buộc đã yêu cầu, **chưa** kiểm tra sự tương ứng với một hệ thống identity production. Chỉ phân phối `ca.crt` (public), `server.crt/server.key` cho server và `client.crt/client.key` cho client; **không** chuyển `ca.key` vào container.

### Bước 4 — Chạy HTTPS test server yêu cầu client cert

Trong Terminal A, từ thư mục lab:

```bash
openssl s_server \
  -accept 127.0.0.1:8443 \
  -cert server.crt -key server.key \
  -CAfile ca.crt \
  -Verify 1 -verify_return_error \
  -tls1_3 -www
```

Đây là server HTTP/TLS test của OpenSSL, **không phải ứng dụng production**. Tùy chọn `-Verify 1` (chữ V hoa) yêu cầu client xuất trình chứng chỉ và đặt verify depth theo giá trị ví dụ. `-verify_return_error` làm lỗi xác minh thành lỗi, thay vì chỉ log rồi tiếp tục. Terminal A tiếp tục chạy để nhận kết nối.

### Bước 5 — Kết nối hợp lệ với client certificate

Mở Terminal B và di chuyển vào cùng thư mục lab:

```bash
cd "$HOME/mtls-container-lab"

printf 'GET / HTTP/1.0\r\nHost: orders.mtls-lab.svc\r\n\r\n' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername orders.mtls-lab.svc \
    -verify_hostname orders.mtls-lab.svc \
    -verify_return_error \
    -CAfile ca.crt \
    -cert client.crt -key client.key \
    -tls1_3 -quiet
```

**Kỳ vọng:** handshake thành công và nhận được phản hồi HTTP test page của OpenSSL; output phiên bản có thể khác. Client đã xác minh server theo CA và hostname; server đã xác minh client cert theo CA/purpose ở chế độ yêu cầu cert.

**Điểm phải nói rõ:** server test ở trên **chỉ yêu cầu cert được CA lab tin cậy cấp**, chưa kiểm tra liệu `urn:mtls-lab:client-a` có quyền gọi một API nghiệp vụ hay không. Authorization phải bổ sung khi đưa vào hệ thống thật.

### Bước 6 — Negative test: không có client certificate

Vẫn ở Terminal B:

```bash
printf 'GET / HTTP/1.0\r\nHost: orders.mtls-lab.svc\r\n\r\n' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername orders.mtls-lab.svc \
    -verify_hostname orders.mtls-lab.svc \
    -verify_return_error \
    -CAfile ca.crt \
    -tls1_3 -quiet
```

**Kỳ vọng:** không hoàn thành request được xác thực; có thể nhận TLS alert liên quan certificate required hoặc lỗi tương ứng. **Không** đánh giá bằng một dòng “Verification: OK” riêng lẻ: dòng này có thể chỉ nói rằng *client xác minh server certificate thành công*, còn server vẫn từ chối thiếu client cert.

### Bước 7 — Negative test: sai hostname

Vẫn gửi client cert hợp lệ nhưng đòi xác minh server dưới tên **không có trong SAN**:

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.mtls-lab.svc \
  -verify_hostname not-orders.mtls-lab.svc \
  -verify_return_error \
  -CAfile ca.crt \
  -cert client.crt -key client.key \
  -tls1_3 -brief < /dev/null
```

**Kỳ vọng:** hostname mismatch và exit code khác 0; client không được tiếp tục trao đổi dữ liệu ứng dụng. Tên yêu cầu qua `-verify_hostname` phải khớp SAN server cert, không chỉ match CN hay SNI.

### Bước 8 — Thu chứng cứ và dọn lab

| Kiểm tra | Dấu hiệu PASS | Cần hiểu đúng |
| --- | --- | --- |
| Server cert hợp lệ | `openssl verify ... -verify_hostname` trả OK | Chain và hostname đúng theo CA lab |
| Client cert hợp lệ | `openssl verify ... -purpose sslclient` trả OK | Chứng chỉ dùng được cho clientAuth |
| Có client cert | HTTPS test page được trả về | TLS với client cert hoàn thành |
| Không có client cert | Không có HTTP thành công | Server yêu cầu client cert |
| Sai hostname | Client báo lỗi xác minh | Không bỏ qua SAN check |
| Danh tính `client-a` được phân quyền | **Chưa kiểm tra** | Cần authz riêng theo SAN/principal |

Kết thúc `s_server` bằng Ctrl+C. Chỉ khi đã dọn Kubernetes lab B và không còn cần chứng chỉ:

```bash
cd "$HOME"
# Kiểm tra đúng thư mục lab trước khi xóa:
# rm -rf -- "$HOME/mtls-container-lab"
```

Không đưa `ca.key` vào Git, CI artifacts, screenshots hoặc bất kỳ registry image nào. Không dùng kết quả lab để tuyên bố PKI production an toàn.

## 9. Lab B — Mã hóa và yêu cầu client cert giữa hai Pod Kubernetes

**Mục tiêu:** biến chứng chỉ từ lab A thành một API HTTPS nội bộ trên Kubernetes. Server Nginx chạy tại Service `orders.mtls-lab.svc:8443` và yêu cầu mTLS. Pod client có private key/cert riêng; ta thử yêu cầu có/không có client certificate.

**Điều kiện:** cluster Linux thử nghiệm, DNS nội bộ hoạt động, quyền tạo namespace/Pod/Deployment/Service/Secret, kéo được image `nginxinc/nginx-unprivileged:stable-alpine` và `curlimages/curl:8.12.1`. Tag là ví dụ demo; production nên pin image digest đã kiểm chứng. Bài lab **không dùng** quyền hoặc certificate production. Những file YAML dưới đây là ví dụ người học tự tạo ở môi trường lab, không liên quan tệp bài Knowledge.

### Bước 1 — Tạo namespace và hai Kubernetes Secret

Tại máy có `kubectl`, từ thư mục chứa `server.crt`, `server.key`, `client.crt`, `client.key`, `ca.crt` của lab A:

```bash
cd "$HOME/mtls-container-lab"
kubectl create namespace mtls-lab

kubectl -n mtls-lab create secret generic orders-server-pki \
  --from-file=server.crt=server.crt \
  --from-file=server.key=server.key \
  --from-file=ca.crt=ca.crt

kubectl -n mtls-lab create secret generic orders-client-pki \
  --from-file=client.crt=client.crt \
  --from-file=client.key=client.key \
  --from-file=ca.crt=ca.crt

kubectl -n mtls-lab get secrets \
  orders-server-pki orders-client-pki -o name
```

Chỉ lưu **leaf key** tương ứng vào Secret server/client; CA private key `ca.key` luôn nằm ngoài cluster. Trên production không nên thao tác cấp certificate thủ công như vậy: sử dụng issuer/secret manager/SPIFFE Workload API, RBAC và encryption at rest phù hợp.

### Bước 2 — Tạo Nginx ConfigMap, Deployment, Service và client Pod

Lưu manifest sau vào `mtls-k8s.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-nginx
  namespace: mtls-lab
data:
  default.conf: |
    server {
      listen 8443 ssl;
      server_name orders.mtls-lab.svc;

      ssl_certificate /mtls/server.crt;
      ssl_certificate_key /mtls/server.key;
      ssl_client_certificate /mtls/ca.crt;
      ssl_verify_client on;
      ssl_verify_depth 2;
      ssl_protocols TLSv1.2 TLSv1.3;

      location / {
        default_type text/plain;
        return 200 "mTLS connection established\n";
      }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mtls
  namespace: mtls-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-mtls
  template:
    metadata:
      labels:
        app: orders-mtls
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        fsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: nginxinc/nginx-unprivileged:stable-alpine
          ports:
            - name: https
              containerPort: 8443
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tls
              mountPath: /mtls
              readOnly: true
            - name: nginx-conf
              mountPath: /etc/nginx/conf.d/default.conf
              subPath: default.conf
              readOnly: true
          readinessProbe:
            tcpSocket:
              port: https
            initialDelaySeconds: 2
            periodSeconds: 5
      volumes:
        - name: tls
          secret:
            secretName: orders-server-pki
            defaultMode: 0440
        - name: nginx-conf
          configMap:
            name: orders-nginx
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: mtls-lab
spec:
  selector:
    app: orders-mtls
  ports:
    - name: https
      port: 8443
      targetPort: https
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: mtls-client
  namespace: mtls-lab
  labels:
    app: mtls-client
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.12.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: tls
          mountPath: /mtls
          readOnly: true
  volumes:
    - name: tls
      secret:
        secretName: orders-client-pki
        defaultMode: 0440
```

**Giải thích cấu hình:**

- Nginx lắng nghe port 8443 nên không cần capability bind cổng thấp.
- `ssl_verify_client on` yêu cầu certificate client do CA lab tin cậy cấp; `ssl_client_certificate` dùng **public CA certificate**.
- Server cert có DNS SAN `orders.mtls-lab.svc`, đúng hostname của Service mà client sẽ gọi.
- Hai Pod chỉ mount Secret của **chính mình**; không đặt client private key vào server hoặc ngược lại.
- `fsGroup` và `defaultMode: 0440` cho phép process non-root có thể đọc leaf key trong Secret volume theo permission nhóm. Kiểm tra thực tế vì CSI/security context có thể xử lý permission khác nhau.
- Readiness probe TCP chỉ xác nhận socket mở, **không chứng minh TLS chain/client auth thành công**. Có thể thay bằng probe phù hợp nếu muốn kiểm tra sức khỏe sâu hơn, nhưng không dùng cert production trong probe thiếu kiểm soát.
- `subPath` ở ConfigMap không nhận cập nhật nội dung tự động giống projected volume thông thường; sau khi sửa cấu hình nên rollout server. Việc cert volume đổi cũng không đồng nghĩa Nginx tự reload certificate đã mở.

### Bước 3 — Triển khai và chờ sẵn sàng

```bash
kubectl apply -f mtls-k8s.yaml

kubectl -n mtls-lab rollout status \
  deployment/orders-mtls --timeout=120s

kubectl -n mtls-lab wait --for=condition=Ready \
  pod/mtls-client --timeout=120s

kubectl -n mtls-lab get pods,services
```

Nếu Pod server không chạy, kiểm tra điều kiện Pod và log ứng dụng **không chứa private key**:

```bash
kubectl -n mtls-lab describe pod \
  -l app=orders-mtls

kubectl -n mtls-lab logs deployment/orders-mtls \
  --container=server --tail=80
```

Khi lỗi, phân biệt image pull, certificate path/permission, cú pháp Nginx, CNI/DNS và policy. Không bật privileged hoặc tắt TLS verification để làm lab “qua”.

### Bước 4 — Kết nối mTLS thành công

```bash
kubectl -n mtls-lab exec mtls-client -- \
  curl --noproxy '*' --fail --show-error --silent \
    --cacert /mtls/ca.crt \
    --cert /mtls/client.crt \
    --key /mtls/client.key \
    https://orders.mtls-lab.svc:8443/
```

**Kỳ vọng:** nội dung phản hồi `mTLS connection established`; curl trả exit code 0. Trong kết nối này client xác minh chain và hostname của server, server yêu cầu/verify client cert.

### Bước 5 — Negative test: không gửi client certificate

```bash
kubectl -n mtls-lab exec mtls-client -- \
  curl --noproxy '*' --fail --show-error --silent \
    --cacert /mtls/ca.crt \
    https://orders.mtls-lab.svc:8443/
```

**Kỳ vọng:** yêu cầu không thành công. Với Nginx, thường là HTTP error 400 hoặc phản hồi TLS/HTTP tương đương; curl `--fail` trả mã lỗi khác 0. Chỉ riêng việc client tin server CA không đủ để gọi API này.

**Không thử bằng `curl -k`:** làm vậy vô hiệu hóa bước kiểm tra server identity. Nếu hostname không khớp, sửa SAN hoặc tên kết nối; không bỏ xác minh.

### Bước 6 — Xác nhận cấu hình đang chạy

```bash
kubectl -n mtls-lab get deployment orders-mtls \
  -o jsonpath='{.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}'

kubectl -n mtls-lab get service orders -o wide
kubectl -n mtls-lab get pod mtls-client -o wide
```

**Các câu hỏi cần trả lời:** client có sử dụng URL đúng DNS SAN không? Server đã yêu cầu certificate client chưa? Client Pod có thể đọc key của server không? CA private key có bị đưa vào cluster không? Có luồng HTTP plaintext nào khác đang mở không?

### Bước 7 — Giới hạn khả năng truy cập bằng NetworkPolicy (tùy CNI)

Nếu CNI của cluster **hỗ trợ và đang enforce Kubernetes NetworkPolicy**, có thể chỉ cho phép Pod có label `app: mtls-client` trong namespace lab thiết lập kết nối tới Pod server ở TCP 8443:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-only-client
  namespace: mtls-lab
spec:
  podSelector:
    matchLabels:
      app: orders-mtls
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: mtls-client
      ports:
        - protocol: TCP
          port: 8443
```

Điều này **không mã hóa dữ liệu** và **không chứng minh client có certificate hợp lệ**; nó chỉ giới hạn luồng theo label/network layer. Nếu CNI không enforce NetworkPolicy, thêm object không có tác dụng cách ly mong muốn. Trong sản xuất, còn phải có egress/DNS policy và quy tắc phù hợp cho health/monitoring nếu cần.

### Bước 8 — Dọn lab

```bash
kubectl -n mtls-lab delete pod mtls-client --ignore-not-found
kubectl -n mtls-lab delete deployment orders-mtls --ignore-not-found
kubectl -n mtls-lab delete service orders --ignore-not-found
kubectl -n mtls-lab delete configmap orders-nginx --ignore-not-found
kubectl -n mtls-lab delete secret \
  orders-client-pki orders-server-pki --ignore-not-found
kubectl -n mtls-lab delete networkpolicy \
  orders-only-client --ignore-not-found

# Chỉ xóa namespace nếu là namespace do lab này tạo và
# đã xác minh không có tài nguyên khác:
# kubectl delete namespace mtls-lab
```

Bài lab B **chứng minh xác thực certificate hai chiều và TLS của một kết nối cụ thể**, **chưa chứng minh** một identity như `checkout` có quyền `CreateOrder`. Để đạt phân quyền, cấu hình policy theo SAN/SPIFFE principal đã được verify hoặc kiểm tra role tại ứng dụng.

## 10. Vì sao mTLS thành công chưa đủ phân quyền?

Trong Nginx lab, `ssl_verify_client on` yêu cầu mọi client được **CA lab** cấp chứng chỉ đúng mục đích. Nếu CA này cũng cấp certificate cho `client-b`, client-b có thể hoàn thành handshake, mặc dù chỉ `client-a` nên được phép gọi API.

Một mô hình kiểm soát đúng:

```text
Certificate chain hợp lệ?
   ├─ Không → DENY handshake
   └─ Có
       |
       v
Client identity được lấy từ cert đã xác minh?
   ├─ Không rõ/không hợp lệ → DENY
   └─ Có
       |
       v
Identity có trong policy cho method/path/tài nguyên?
   ├─ Không → DENY application request
   └─ Có → ALLOW (sau các kiểm tra nghiệp vụ khác)
```

**Không dùng giá trị client tự gửi trong header** làm bằng chứng xác thực. Nếu reverse proxy gắn header identity cho backend, phải xóa/ghi đè mọi header từ client, xác định ranh giới tin cậy backend và kiểm tra kết nối tới proxy để không ai gọi trực tiếp backend với header giả.

### 10.1. Kiểm tra identity bằng SAN, không tin CN tự khai

Trong hệ thống dùng SPIFFE, certificate SVID có URI SAN chứa SPIFFE ID; policy xác thực rằng identity đó được issuer đáng tin cấp cho workload phù hợp. Với HTTPS DNS, client server verification dựa vào DNS SAN của server. Một chứng chỉ có CN giống tên service nhưng SAN sai không được coi là chứng chỉ đúng hostname.

### 10.2. Mã hóa không thay authorization tầng dữ liệu

Ngay cả identity `checkout` có quyền gọi `GetOrder`, ứng dụng vẫn phải xác định nó có được đọc order ID cụ thể hay không, dựa trên user/customer context và chính sách business. mTLS chỉ cung cấp danh tính caller một cách mạnh khi PKI được cấu hình đúng.

## 11. Service mesh: tự động hóa mTLS và chính sách identity

Service mesh có thể vận hành certificate issuance/rotation và mTLS giữa các workload đã được đưa vào mesh, đồng thời thực thi policy L4/L7. Các mô hình sidecar và ambient có ranh giới mã hóa khác nhau. Không đồng nhất “namespace có label injection” với “mọi đường mạng đều đã mã hóa”.

### 11.1. Ví dụ Istio: yêu cầu mTLS STRICT

Đoạn sau minh họa tài nguyên **Istio** (cần CRDs/control plane, data plane hoạt động và workload nằm trong mesh). Chưa phải file chạy độc lập trên Kubernetes không cài Istio:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: payments
spec:
  mtls:
    mode: STRICT
```

`STRICT` yêu cầu lưu lượng inbound phù hợp với cơ chế mTLS mesh trên những workload thuộc phạm vi policy. Để chứng minh thật, phải kiểm tra peer traffic, workload nào có proxy/ambient data plane, port exclusions và cấu hình mesh version đang chạy. Các workload **không được đưa vào mesh** có thể chịu hiệu ứng/đường truyền khác với suy đoán.

### 11.2. Ví dụ Istio: chỉ principal checkout gọi orders

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-from-checkout
  namespace: payments
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/payments/sa/checkout
      to:
        - operation:
            ports: ["8443"]
```

Mẫu này gắn quyền với một service account principal do mesh xác minh, thay vì chỉ Pod IP. Tên trust domain mặc định thường được biểu diễn như `cluster.local` nhưng có thể khác theo mesh; phải khớp identity issuer thực tế. Cấu hình này **chỉ giới hạn port**, chưa hạn chế HTTP path hoặc gRPC method. Khi cần authz chi tiết, dùng chính sách L7 được hỗ trợ trong mode triển khai, kết hợp kiểm tra quyền dữ liệu tại ứng dụng.

**Hai loại policy có chức năng khác nhau:** `PeerAuthentication` yêu cầu mTLS; `AuthorizationPolicy` quyết định principal được gọi gì. Một trong hai **không thay thế** cái còn lại.

### 11.3. Điều cần kiểm chứng ở mesh

- Workload thực sự thuộc data plane: sidecar injected, ztunnel/waypoint hoặc mode tương ứng.
- Kết nối nguồn và đích có danh tính đúng trust domain, không rơi về plaintext/permissive.
- Policy chặn không có certificate, peer không thuộc mesh hoặc principal sai.
- Chứng chỉ được cấp/renew bởi control plane tin cậy và không bị lộ private key qua log/volume.
- Khi chuyển mesh mode/upgrade, policy cho HTTP/gRPC hoạt động như thiết kế; một số chức năng L7 có thể cần waypoint/sidecar.
- Health checks, probes, ingress/egress và external services không bị vô tình bỏ ngoài inventory.

**Không dùng một cờ “mesh mTLS enabled” làm bằng chứng duy nhất**. Đối chiếu cấu hình được đẩy tới proxy và hành vi kết nối thực tế.

## 12. CNI encryption, NetworkPolicy và mTLS: ba lớp khác nhau

### 12.1. CNI/node encryption

Các giải pháp có thể mã hóa kết nối ở overlay hoặc node transport bằng IPsec/WireGuard tùy CNI và cấu hình. Lớp này hữu ích khi không muốn lưu lượng node-to-node bị đọc trên hạ tầng mạng. Tuy nhiên:

- Không nhất thiết bảo vệ đoạn process app → node proxy hoặc dữ liệu sau khi giải mã trên node.
- Không cung cấp danh tính caller theo ServiceAccount/SPIFFE cho API tự thân.
- Không quyết định liệu `orders` được gọi `payments.refund`.
- Phải kiểm tra peer nodes, fallback plaintext, key rotation, telemetry và các kiểu traffic không đi qua datapath được mã hóa.

### 12.2. NetworkPolicy

Kubernetes NetworkPolicy chủ yếu giới hạn **kết nối mạng**, dựa vào Pod/namespace selector, IP block, port/protocol theo khả năng của CNI. Nó không định nghĩa TLS handshake, cert chain hay authorization tại tầng ứng dụng. Một Pod được phép kết nối TCP 8443 vẫn phải chứng minh client identity nếu server yêu cầu mTLS.

### 12.3. Tổ hợp phòng thủ hợp lý

```text
Registry image verification + SBOM/scan
             ↓
Pod hardening / workload identity
             ↓
NetworkPolicy / egress control
             ↓
TLS/mTLS verified peer identity
             ↓
L7 Authorization / business permissions
             ↓
Runtime monitoring + incident response
```

Không có một lớp đơn lẻ bảo vệ toàn bộ rủi ro. Cấu hình phòng thủ nên đo ở **ranh giới cụ thể**, ví dụ “Pod `analytics` không thể mở TCP tới `payments`” khác với “analytics không thể giả danh `orders` để gọi API refund”.

## 13. Quản lý certificate trong Kubernetes ở quy mô lớn

Lab A/B cố ý dùng certificate thủ công để thấy mọi bước, nhưng hệ thống thật cần automation:

- **cert-manager + issuer được quản trị**: cấp/renew certificate cho workload hoặc ingress theo chính sách; cần thiết kế issuer, quyền CSR, secret access và reload.
- **SPIFFE/SPIRE**: xác thực workload dựa trên attestation và cấp X.509-SVID/JWT-SVID cho danh tính SPIFFE; workload/agent lấy và refresh identity qua Workload API.
- **Service mesh CA/control plane**: có thể cấp và rotate certificate cho proxy theo trust domain và identity từ nền tảng, không bắt ứng dụng tự quản key.
- **External PKI/Vault**: cấp certificate có TTL và policy theo role; cần broker/agent quản lý renewal, mount và application reload.

Dù chọn cách nào, **câu hỏi bảo mật quan trọng là “ai có quyền xin chứng chỉ cho tên/danh tính nào?”**. Một developer chỉ có quyền tạo Pod trong namespace test không nên xin được certificate cho `payments-prod` chỉ bằng việc tự đặt CSR subject.

### 13.1. Luồng cấp và xoay vòng certificate

```text
Workload attestation / SA identity
       ↓
Issuer đánh giá chính sách xin cấp
       ↓
Certificate + private key được giao an toàn
       ↓
Ứng dụng/proxy xác thực peer và gọi dịch vụ
       ↓
Theo dõi TTL, renew trước expiration
       ↓
Nạp lại cert/key + cập nhật trust bundle theo overlap
       ↓
Thu hồi/loại bỏ certificate và CA cũ khi đủ an toàn
```

**Không đồng nhất “Secret đã được update” với “process đã dùng certificate mới”.** Ứng dụng có thể cache context TLS và private key trong memory. Với Nginx, thường cần cấu hình reload/rollout để dùng cert mới. Một số agent/mesh xử lý tự động; phải kiểm chứng tính năng thật, không mặc định.

### 13.2. Xoay CA không làm gián đoạn dịch vụ

Trình tự thường dùng khi thay root/intermediate:

1. Thêm trust anchor mới vào trust bundle của các bên nhận (vẫn giữ CA cũ trong giai đoạn chuyển tiếp).
2. Bắt đầu cấp leaf cert mới từ issuer mới; kiểm tra handshake hỗn hợp.
3. Xác minh mọi workload đã nhận và dùng certificate mới, mọi client/server đều tin CA mới.
4. Loại trust CA cũ sau thời gian overlap được phê duyệt, kiểm tra legacy client và rollback.
5. Ghi audit và xử lý private key/certificate cũ theo chính sách.

Nếu rút CA cũ quá sớm, các client/server chưa renew sẽ bị mất kết nối. Nếu giữ CA cũ mãi, phạm vi CA có thể tiếp tục cấp cert không phù hợp. Cần có deadline, inventory và kế hoạch rollback.

### 13.3. Revocation và TTL ngắn

Thu hồi certificate có thể dựa trên CRL/OCSP hoặc cơ chế của mesh/PKI, nhưng nhiều internal TLS client **không tự kiểm tra revocation** đầy đủ. Trong hệ thống workload identity, TTL ngắn và rotation nhanh giúp giới hạn thời gian key lộ còn sử dụng; tuy vậy không thay việc cô lập workload, chặn principal, sửa policy và điều tra các phiên/connection đã thiết lập.

## 14. TLS termination, re-encryption và “end-to-end”

Một lỗi kiến trúc hay gặp là mô tả:

```text
Browser --HTTPS--> Ingress --HTTP--> orders
```

là “mã hóa end-to-end”. Thực tế TLS chỉ bảo vệ đoạn browser→ingress, còn đoạn ingress→orders là plaintext. Nếu yêu cầu mã hóa tới backend, cần:

```text
Browser --HTTPS--> Ingress --TLS/mTLS--> orders
```

với hostname validation, trust root và client auth tương ứng ở kết nối backend. Nếu ingress xuất trình danh tính cho backend thì backend phải xác thực danh tính ingress và policy chấp nhận đúng đối tượng, không dựa vào header do request bên ngoài tự đặt.

### 14.1. Một số bẫy khi chuyển tiếp

| Bẫy | Hậu quả | Kiểm tra |
| --- | --- | --- |
| Gateway bỏ TLS verify phía upstream | Có mã hóa nhưng không xác thực đúng server | Trust CA + SAN của backend |
| mTLS giữa sidecars nhưng app bypass proxy | Đường vòng plaintext hoặc bỏ authz | Mesh coverage, egress/routing enforcement |
| Plain HTTP health endpoint mở ra mạng | Lộ metadata hoặc mở đường truy cập không bảo vệ | Bind scope/NetworkPolicy, kiểm tra probe |
| “passthrough” TLS nhưng gateway vẫn gắn HTTP identity header | Header không được gắn/vet như thiết kế | Phân biệt TLS passthrough và termination |
| SNI đúng nhưng hostname verification tắt | MITM có thể dùng cert không đúng tên | Kiểm tra SAN bằng client TLS library |
| Dùng wildcard CA/public CA cho client mTLS | Bên thứ ba có cert từ CA đó có thể được xác thực | CA/tên client riêng, principal allowlist |
| Cố dùng backend cert cho tên Service khác | Hostname mismatch | SAN theo tên thật hoặc discovery identity đúng |

## 15. Kiểm thử bảo mật: cần quan sát những gì?

### 15.1. Bộ phép thử tối thiểu

| Test | Kỳ vọng | Sai cấu hình thường phát hiện |
| --- | --- | --- |
| Client có CA đúng và server SAN đúng | TLS handshake thành công | Chain/SAN/port chính xác |
| Client tin CA khác | Bị từ chối | Client bỏ CA verify hoặc trust bundle quá rộng |
| Client dùng hostname không có trong SAN | Bị từ chối | Tắt hostname verification |
| Server yêu cầu mTLS, client không có cert | Bị từ chối | `ssl_verify_client optional/off` hoặc mesh permissive |
| Client cert sai issuer/expiry/EKU | Bị từ chối | Server kiểm tra cert thiếu chặt |
| Client cert hợp lệ nhưng principal không được phép | Bị từ chối ở authz | Chỉ xác thực CA mà không phân quyền |
| Đường HTTP plaintext tới API nhạy cảm | Không tồn tại hoặc bị chặn | Mở cổng/route phụ không có TLS |
| Certificate gần hết hạn được renew | Không gián đoạn kết nối | Key/cert secret đổi nhưng proxy không reload |
| CA rotation có overlap | Cũ và mới hoạt động đúng cửa sổ | Rút CA quá sớm hoặc giữ CA cũ quá lâu |
| Service mesh mode STRICT | Peer không mTLS không thể gọi | Mesh coverage và fallback sai |

### 15.2. Dùng OpenSSL để xem public certificate

Từ môi trường test có thể truy cập Service DNS và port, với CA phù hợp:

```bash
openssl s_client \
  -connect orders.mtls-lab.svc:8443 \
  -servername orders.mtls-lab.svc \
  -verify_hostname orders.mtls-lab.svc \
  -verify_return_error \
  -CAfile ca.crt \
  -cert client.crt -key client.key \
  -showcerts < /dev/null
```

Quan sát issuer, SAN, phiên bản TLS, verification result và certificate chain. Chỉ thực hiện khi máy có DNS/route vào Service. Command có thể in **public cert chain** và metadata nhạy cảm về hạ tầng nhưng không cần in private key. Không đưa output chứa Authorization headers hay secrets vào log/ticket. `-showcerts` giúp thấy cert được gửi, nhưng **không thay việc xác minh identity/authorization**.

### 15.3. Packet capture có giới hạn

Packet capture/eBPF ở node có thể cho thấy TLS handshake/records thay vì HTTP plaintext ở đoạn network được quan sát. Tuy nhiên:

- Thấy ciphertext không chứng minh client đã verify hostname hoặc server đã verify client cert.
- TLS 1.3 mã hóa nhiều handshake message; thiếu thông tin cert trong pcap không chứng minh thiếu client authentication.
- Network capture có thể chứa dữ liệu nhạy cảm và cần quyền node cao; chỉ dùng công cụ được phê duyệt trong môi trường phù hợp.
- Để kết luận mTLS và authz, dựa vào **cấu hình TLS + kết quả negative tests + identity/audit logs**.

## 16. Quy trình chẩn đoán lỗi mTLS

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra an toàn |
| --- | --- | --- |
| `certificate verify failed` | CA không tin cậy, chain thiếu, hết hạn, clock sai | Kiểm tra chain/expiry/trust root, không dùng `-k` |
| `hostname mismatch` | SAN server sai, gọi bằng tên DNS khác | So URL/SNI/SAN, phát hành cert đúng |
| `certificate required` / thiếu client certificate | Server bật mTLS nhưng client không gửi cert | Kiểm tra client cert/key và TLS library config |
| `bad certificate` / `unknown ca` | Client cert issuer/EKU không hợp lệ, trust bundle lệch | Xác minh client chain, issuer policy và thời hạn |
| TLS được thiết lập nhưng HTTP 403 | Client identity hợp lệ nhưng không có quyền | Xem authorization policy và principal thực tế |
| gRPC `UNAVAILABLE` sau chuyển TLS | ALPN h2/HTTP2, name resolution, route, cert | Kiểm tra protocol/ALPN và upstream proxy |
| Chỉ một node lỗi | Trust bundle/clock/runtime cấu hình khác nhau | So phiên bản node, cert và dataplane routing |
| Sau renew service gián đoạn | Server chưa reload cert, CA cũ đã bỏ | Kiểm tra rollout, keypair, trust overlap |
| Sidecar reports mTLS nhưng vẫn có HTTP plaintext | Traffic bypass, port excluded hoặc app→sidecar local | Kiểm tra đường đi thực tế và mode mesh |
| Egress API bên ngoài báo lỗi xác thực | TLS server auth khác token/API auth | Tách lỗi certificate khỏi lỗi quyền API/token |

**Không chữa bằng cách bật plaintext, tắt TLS verification, chia sẻ client private key giữa services hoặc chuyển toàn bộ namespace sang chế độ permissive.** Phải xác định đúng tầng hỏng: DNS/route, TCP, TLS handshake, identity, authorization hay business logic.

## 17. CI/CD và DevSecOps: kết nối mTLS với vòng đời image

Bảo vệ mạng runtime chỉ hiệu quả nếu artifact và identity được quản trị từ build:

1. **Build image:** không đưa private key, token, CA signing key vào Docker layer, `ARG`, `ENV` hay build cache; dùng secret mount ở bước build nếu bắt buộc.
2. **Scan/SBOM/sign:** kiểm tra image đã vá, biết dependency/TLS library version; ký và verify image/provenance trước deploy.
3. **Registry:** tách quyền pull/push, bảo vệ artifact release theo digest; mTLS giữa services không thay việc xác thực registry.
4. **Deploy:** app/mesh lấy certificate ngắn hạn từ issuer đáng tin, không lấy private key static từ repo.
5. **Kubernetes admission:** kiểm soát image, securityContext, ServiceAccount, namespace, ingress/egress và mesh enrollment.
6. **Runtime:** kiểm tra mTLS STRICT/identity, authorization policy, kết nối đến external API và các port không được bảo vệ.
7. **Incident response:** khi key/CA hoặc workload bị chiếm, thu hồi identity, rotate key và kiểm tra tác động trên các phiên kết nối.

Một pipeline test hiệu quả phải kiểm tra **hành vi âm**: thiếu cert, signer/identity sai, SAN sai, caller không được phép. Chỉ có test thành công với một client hợp lệ là chưa đủ.

## 18. Tình huống phân tích

### Tình huống A — Có HTTPS nhưng không xác thực hostname

Client dùng HTTPS nhưng cấu hình `InsecureSkipVerify=true` để kết nối qua một service DNS khác tên certificate.

**Nhận định:** dữ liệu có thể vẫn mã hóa tới một endpoint nhưng client không xác thực danh tính server theo policy; mở khả năng MITM. Cần sửa SAN/DNS/trust, không tắt verification.

### Tình huống B — Mesh mTLS đã bật nhưng mọi team đều gọi được payments

Mesh cấp cert cho mọi workload và cấu hình mTLS STRICT, song không có authorization policy chi tiết.

**Nhận định:** mọi workload được CA tin cậy cấp chứng chỉ có thể vẫn kết nối/call payments nếu không có policy khác. Cần ràng buộc principal được phép và API methods, tiếp tục kiểm tra quyền nghiệp vụ.

### Tình huống C — Chỉ mã hóa node-to-node bằng WireGuard

CNI encryption được bật. Đội vận hành tuyên bố đã có mutual authentication giữa mọi microservice.

**Nhận định:** node tunnel không đồng nghĩa mTLS danh tính ứng dụng. Phải kiểm tra TLS client/server hoặc mesh identity và authorization riêng.

### Tình huống D — Certificate đã renew nhưng service vẫn báo expired

Kubernetes Secret mới đã xuất hiện, Nginx vẫn dùng certificate cũ trong memory.

**Nhận định:** cần kiểm tra TLS reload và rollout; dựng quy trình rotate có overlap, liveness và canary; không giả định Secret update đồng nghĩa process đã nạp keypair mới.

### Tình huống E — Lộ CA private key của lab

Một job CI vô tình upload CA signing key lên artifact server.

**Nhận định:** đó là sự cố nghiêm trọng: kẻ có CA key có thể ký cert giả trong trust domain tương ứng. Phải hạn chế/thu hồi trust CA, tạo CA mới, cấp lại leaf, điều tra các hệ thống đã chấp nhận CA cũ và luồng phục hồi; chỉ xóa artifact CI không loại được rủi ro key đã lộ.

### Tình huống F — Sidecar mTLS nhưng ứng dụng vẫn có port debug

Một Pod có proxy bảo vệ port API, nhưng container còn mở port debug HTTP không đi qua proxy/policy.

**Nhận định:** cần inventory tất cả port, network paths và bypass, chặn debug port bằng bind localhost/NetworkPolicy, kiểm tra proxy capture và xóa endpoint không cần thiết. Kiểm thử phải bao trùm cả đường không được thiết kế ban đầu.

### Tình huống G — Certificate client được CA ký nhưng sai role

Client có cert từ CA của cùng tổ chức, nhưng là workload `reporting` không được phép gọi `payments.refund`.

**Nhận định:** handshake có thể thành công nhưng request phải bị từ chối ở tầng authorization. Nếu hệ thống chỉ bật `ssl_verify_client on`, điều kiện least-privilege chưa được đáp ứng.

## 19. Ứng phó sự cố khi lộ khóa hoặc giả danh dịch vụ

Quy trình đề xuất cho mTLS:

1. **Khoanh vùng dữ kiện:** xác định private key/cert/CA nào đã lộ, subject/SAN, issuer, serial, thời gian hiệu lực, workloads và endpoints liên quan.
2. **Cô lập workload và giới hạn quyền:** chặn principal nghi ngờ bằng AuthorizationPolicy/network policy, cô lập Pod/runner, giữ bằng chứng đúng quy trình.
3. **Thu hồi hoặc vô hiệu hóa trust:** theo khả năng của PKI/mesh, revoke hoặc ngừng chấp nhận cert/issuer bị lộ; với CA compromise phải đánh giá mọi certificate do CA cấp.
4. **Tạo khóa mới và rotate:** cấp lại leaf, refresh trust bundles, rollout/reload; phối hợp overlap để tránh outage có thể kiểm soát.
5. **Rà soát truy cập:** đối chiếu authz logs, service-to-service calls, certificate serial/SPIFFE principal, API actions và audit của secret issuer.
6. **Kiểm tra các phiên hiện hữu:** việc rotate certificate không nhất thiết tự ngắt tất cả TLS connection/session đã được thiết lập; cân nhắc drain/restart phù hợp.
7. **Phòng tái diễn:** loại bỏ private key khỏi CI/image/log, sửa quyền issuance/secret, giới hạn identity và bổ sung negative tests.

**TTL ngắn không chữa được một CA bị lộ**, cũng không bảo đảm mọi phiên kết nối cũ đã kết thúc. Cần kết hợp chặn quyền, thay trust, xử lý session và điều tra.

## 20. Checklist chấp nhận trước production

### Luồng mạng và mã hóa

- [ ] Đã lập sơ đồ **từng hop**: ingress, gateway, service mesh, Pod, node, database, egress.
- [ ] Mọi hop cần bảo vệ có TLS/mTLS hoặc cơ chế mã hóa phù hợp; không gọi một sơ đồ plaintext là end-to-end.
- [ ] Client xác minh chain/CA **và hostname/SAN**; không có `-k`/insecure-skip-verify.
- [ ] TLS 1.3 được ưu tiên, TLS 1.2 an toàn khi cần; protocol/cipher yếu bị loại bỏ.
- [ ] Không có cổng HTTP/route debug bypass chính sách trên workload nhạy cảm.
- [ ] Đối với gRPC, ALPN HTTP/2 và route qua proxy đã được thử.

### Danh tính, CA và phân quyền

- [ ] Issuer/trust root có owner, giới hạn quyền ký và được phân phối qua kênh đáng tin.
- [ ] CA private key không nằm trong image, Git, ConfigMap, CI logs hoặc Pod nghiệp vụ.
- [ ] Leaf cert có SAN, EKU, thời hạn và quyền file phù hợp; private key thuộc đúng workload.
- [ ] Có cơ chế cấp/rotate cert tự động qua issuer/mesh/SPIFFE; kiểm soát ai được xin identity nào.
- [ ] Server mTLS **xác minh client cert** và gắn identity đó với AuthorizationPolicy/ACL cụ thể.
- [ ] Principal không nằm trong allowlist và request vượt quyền bị từ chối ngay cả khi cert hợp lệ.
- [ ] Trust domain, namespace/service account và việc dùng SPIFFE ID được thiết kế rõ.
- [ ] JWT user, workload mTLS identity và RBAC/resource authorization được tách trách nhiệm.

### Kubernetes và mesh

- [ ] NetworkPolicy/default-deny được kiểm tra bằng hành vi, không chỉ tồn tại manifest.
- [ ] Mesh mode STRICT được áp dụng đúng scope; ingress/egress và workloads không trong mesh được rà soát.
- [ ] Đã phân biệt app→sidecar plaintext với mTLS giữa proxies nếu có.
- [ ] Secrets/RBAC/encryption at rest được kiểm soát; không mount client private key vào Pod khác.
- [ ] Sidecar, init container, gateway và node/cluster khác đã được đưa vào inventory giao tiếp.
- [ ] Config thay đổi/trust rotation có rollout/reload tự động và rollback có kiểm soát.

### Bằng chứng và vận hành

- [ ] Positive test: đúng CA, SAN, client cert và identity được phép → PASS.
- [ ] Negative test: thiếu cert, sai CA, sai SAN, identity sai, authz sai → DENY.
- [ ] Có cảnh báo cert gần hết hạn, issuance/renew lỗi, handshake fail và authz deny bất thường.
- [ ] Có metrics về tỷ lệ mTLS thành công, lỗi TLS handshake, trust mismatch và traffic plaintext.
- [ ] Đã thử CA rotation với trust overlap và kịch bản khôi phục.
- [ ] Có runbook thu hồi/rotate khi key bị lộ và quản lý connection/session cũ.
- [ ] Đã kết hợp với bảo mật image, registry, ServiceAccount, container privilege và runtime monitoring.

## 21. Câu hỏi tự kiểm tra

1. Sự khác nhau giữa “TLS kết nối tới server” và “mTLS giữa hai service” là gì?
2. Vì sao client cần xác minh **hostname/SAN** ngoài chain CA hợp lệ?
3. Nếu Nginx bật `ssl_verify_client on`, client có cert từ CA đúng có tự được phép gọi API hoàn tiền không?
4. CNI WireGuard đã bật có chứng minh `checkout` là workload đang gọi `payments` không?
5. Nếu TLS kết thúc tại ingress nhưng backend dùng HTTP, có thể gọi toàn bộ đường đi là end-to-end TLS không?
6. Vì sao SPIFFE ID cần issuer và workload attestation chứ không chỉ một URI SAN tự khai?
7. Khi cert trong Kubernetes Secret đổi, vì sao Nginx hoặc app có thể tiếp tục phục vụ certificate cũ?
8. Một client dùng `curl -k` nhận HTTP 200; phép thử đó chứng minh được điều gì và **không** chứng minh được điều gì?
9. Vì sao NetworkPolicy và AuthorizationPolicy cần đi cùng TLS/mTLS?
10. Khi CA private key bị lộ, chỉ rotate một server leaf certificate có đủ chưa?

**Gợi ý đối chiếu:** (1) một chiều chỉ server cert bắt buộc, mTLS còn client cert; (2) chain tin cậy không bảo đảm tên đích đúng; (3) không, cần authorization principal và action; (4) không, mã hóa node khác danh tính service; (5) không; (6) issuer phải chứng minh workload sở hữu identity; (7) process cache TLS context, cần reload; (8) chứng minh có phản hồi từ một endpoint, không chứng minh peer identity; (9) lọc luồng và kiểm soát quyền theo identity/action ở lớp khác nhau; (10) không, phải thay trust/đánh giá mọi cert và session chịu ảnh hưởng.

## 22. Tài liệu tham khảo và định hướng đọc thêm

Các tài liệu chuẩn để đối chiếu khi triển khai thực tế (chọn phiên bản phù hợp với hạ tầng đang chạy):

- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — giao thức, handshake, bảo vệ dữ liệu và giới hạn sử dụng.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — cấu hình TLS và nguyên tắc verification.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — lọc lưu lượng theo Pod/namespace/port; không phải cơ chế mã hóa.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — giới hạn/phân quyền và vòng đời dữ liệu bí mật.
- [SPIFFE specification and SPIRE](https://spiffe.io/) — workload identity, SPIFFE ID và X.509-SVID.
- [Istio: Security / Authentication and Authorization](https://istio.io/latest/docs/concepts/security/) — mTLS, identities và authorization policies trong service mesh.
- [OpenSSL s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/) và [OpenSSL s_server manual](https://docs.openssl.org/master/man1/openssl-s_server/) — hành vi lệnh kiểm tra TLS.

Các lab dùng certificate thử nghiệm với TTL ngắn và image tag tiện kiểm tra; khi triển khai thật cần rà soát trust root, policy, phiên bản tool, hình thức secret distribution và pin image digest.

## 23. Ghi nhớ

**“Đã mã hóa” không đồng nghĩa “đã xác thực đúng peer”, và “đã xác thực” không đồng nghĩa “được phép”.** Với mạng container, hãy xác định từng hop có bảo vệ TLS hay không, xác minh certificate chain và SAN, dùng mTLS khi cần nhận diện cả hai workload, rồi áp dụng authorization theo principal và tác vụ. CA/issuer, private key và rotation quyết định độ bền của ranh giới tin cậy; NetworkPolicy, service mesh, CNI encryption và app TLS là những cơ chế **bổ trợ nhưng không thay thế** nhau. Chỉ coi hệ thống đạt yêu cầu khi đã kiểm tra **đường thành công lẫn đường từ chối**, cộng với giám sát và quy trình xử lý certificate/identity bị lộ.
