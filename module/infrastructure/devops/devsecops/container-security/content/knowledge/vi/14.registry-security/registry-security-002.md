# TLS, xác minh chứng thư và rủi ro registry không an toàn

## 1. Một registry “đăng nhập được” vẫn có thể không đáng tin

Hãy hình dung đội DevOps xây một container registry nội bộ để lưu image cho dịch vụ thanh toán. Một máy developer chạy lệnh pull thành công, nhưng Kubernetes báo lỗi `x509: certificate signed by unknown authority`. Để kịp triển khai, một quản trị viên thêm địa chỉ registry vào danh sách **insecure registries** trên các node. Pull bắt đầu hoạt động; nhóm tưởng đã giải quyết vấn đề.

Thực tế, bước đó có thể đã biến một **lỗi cấu hình niềm tin chứng thư** thành **lỗ hổng trong kênh phân phối image**. Khi client chấp nhận chứng thư không được kiểm tra đúng, một điểm mạng bị kiểm soát hoặc một đầu mối giả mạo có thể khiến client gửi credential đến nơi không đáng tin hoặc tiếp nhận dữ liệu từ một registry khác với dự kiến. Nếu dùng HTTP thuần, dữ liệu registry và thông tin xác thực có thể đi trên đường truyền không được TLS bảo vệ.

Đối với container supply chain, registry là mắt xích phân phối artifact giữa:

~~~text
Developer / CI build
       |
       v
Registry API + authentication service
       |
       v
Manifest, config, layer blobs, SBOM, signatures, attestations
       |
       v
Kubernetes nodes / container runtime
       |
       v
Workload containers
~~~

Muốn bảo vệ chuỗi này, cần phân biệt **bảo vệ kết nối bằng TLS**, **xác minh đúng danh tính của server**, **xác thực/phân quyền registry**, và **xác minh provenance/chữ ký/nội dung image**. Chúng liên quan nhưng không thay thế nhau.

Đây là bài trong chương **Bảo vệ registry** của module **DEVSECOPS_CONTAINER_SECURITY**. Nội dung nối trực tiếp với xây image, quản lý secrets, quét lỗ hổng, SBOM, ký artifact, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

> **Nguyên tắc cốt lõi:** “Kết nối mã hóa” chưa đủ nếu client không xác minh **đúng server**, và “TLS hợp lệ” chưa đủ để chứng minh **image an toàn và do đúng publisher tạo ra**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả TLS cung cấp tính bí mật, toàn vẹn và xác thực server trong luồng pull/push OCI image.
2. Giải thích CA, root/intermediate certificates, certificate chain, SAN, hostname validation, hạn hiệu lực và SNI.
3. Phân biệt HTTPS hợp lệ, TLS với chứng thư không đáng tin, HTTP thuần và cấu hình bỏ xác minh TLS.
4. Phân tích các lỗi phổ biến: unknown authority, hostname mismatch, expired/not yet valid, incomplete chain, proxy và authentication 401.
5. Cấu hình niềm tin vào private CA **đúng thành phần**: Docker Engine, rootless/Desktop, containerd/CRI, BuildKit, CI job và registry auth endpoint.
6. Giải thích vì sao Kubernetes `imagePullSecrets` không sửa được lỗi TLS trust trên node.
7. Thiết kế hành vi mặc định an toàn, không sử dụng insecure registries cho production.
8. Thực hành tạo CA lab, kiểm tra SAN/chuỗi chứng thư, dựng registry HTTPS ở localhost và kiểm thử lỗi xác minh an toàn.
9. Xây checklist certificate rotation, monitoring, admission/security policy và runbook khi nghi ngờ MITM hoặc lộ credential.

## 2. Xác định tài sản, đối thủ và ranh giới tin cậy

### 2.1. Dữ liệu đi qua registry

Khi push/pull image, các bên có thể trao đổi:

- **Manifests/index:** mô tả image/platform và tham chiếu content digests.
- **Layer blobs:** filesystem changes, packages, binaries và đôi khi dữ liệu nhạy cảm bị đóng gói sai.
- **Image config:** environment defaults, labels, commands và history.
- **Authentication material:** registry credentials, bearer tokens, client certificates theo cơ chế sử dụng.
- **SBOM/provenance/signatures:** bằng chứng supply-chain đi cùng image hoặc được tham chiếu.
- **Request metadata:** tên repository, tags/digests, client IP, thời điểm và identifiers.

Một private registry có thể chứa thông tin nội bộ ngay cả khi các layers không chứa mật khẩu. Repository names, dependency versions và thời điểm release cũng có thể nhạy cảm.

### 2.2. Các bên có thể cố gắng tấn công

| Đối thủ / sự cố | Vị trí | Nguy cơ |
|---|---|---|
| Kẻ kiểm soát mạng giữa client và registry | Wi-Fi, router, proxy, DNS/network path | Nghe lén/chuyển hướng hoặc sửa giao tiếp nếu kết nối thiếu bảo vệ |
| Registry giả mạo | Endpoint cùng tên hoặc được trả về bởi DNS bị thao túng | Lấy credentials và cung cấp artifacts không mong muốn |
| Proxy/interceptor có CA được tin nhầm | Reverse proxy hoặc outbound TLS inspection | Có thể kết thúc TLS và đọc traffic; cần governance rõ |
| Attacker chiếm registry account | Registry control plane | Push/retag/delete theo quyền được cấp, kể cả khi TLS hoạt động |
| CI builder bị chiếm | Pipeline/build runner | Truy cập push token, thay image hoặc attestations |
| Registry mirror không đáng tin | Cache/pull-through mirror | Trả content hoặc quyết định resolve tag không đúng kỳ vọng |
| Cert/key bị lộ | Registry load balancer, file secret, backup | Giả mạo server trong các điều kiện phù hợp |
| Cấu hình yếu do con người | `insecure-registries`/`skip_verify` | Client bỏ kiểm tra server, giảm độ tin cậy toàn hệ thống |

**Threat model:** TLS giúp bảo vệ kênh trao đổi và xác minh server dưới trust model PKI. TLS **không khắc phục** tài khoản registry bị chiếm, maintainer phát hành image độc hại, thư viện có CVE hoặc secrets đã nằm sẵn trong image.

### 2.3. Ranh giới phải nhận diện

~~~mermaid
flowchart TD
  DEV["Developer / docker CLI"] --> ENG["Docker Engine hoặc builder"]
  CI["CI runner"] --> BK["BuildKit / buildx builder"]
  ENG --> LB["Registry HTTPS endpoint / load balancer"]
  BK --> LB
  K["Kubelet trên node"] --> CRI["CRI runtime: containerd / khác"]
  CRI --> LB
  LB --> AUTH["Token service / identity provider"]
  LB --> REG["Registry backend"]
  REG --> OBJ["Object storage / blob store"]
  LB -.-> CDN["Redirect / mirror / CDN (nếu có)"]
~~~

Mỗi mũi tên có thể là **một kết nối TLS độc lập**, với DNS name, CA và chính sách chứng thư riêng. Không thể suy rằng chỉ vì máy developer tin private CA thì BuildKit container hoặc Kubernetes node cũng đã tin nó.

## 3. TLS thực sự bảo vệ điều gì?

### 3.1. Ba thuộc tính căn bản

| Thuộc tính | Ý nghĩa đối với registry | Giới hạn |
|---|---|---|
| Confidentiality | Bảo vệ nội dung request/response khi truyền trên đường TLS | Server/proxy hợp lệ vẫn có thể nhìn dữ liệu sau khi giải mã |
| Integrity | Phát hiện sửa đổi dữ liệu trên kết nối đã xác thực | Không ngăn registry operator đã có quyền cung cấp image độc hại |
| Server authentication | Client xác minh certificate chain và server identity theo DNS/IP | Chỉ đáng tin bằng CA trust store/hostname policy đang được quản lý |

Với cấu hình bình thường, TLS còn sử dụng key exchange để tạo session keys. Các suites/versions hiện đại giúp bảo vệ chống nghe lén và sửa đổi lưu lượng trên mạng.

### 3.2. Khác biệt giữa mã hóa và xác thực

Hai tình huống:

~~~text
A. HTTPS + chứng thư được xác minh đúng CA/SAN/time
   → encrypted + authenticated endpoint theo PKI

B. HTTPS + "bỏ qua kiểm tra certificate"
   → vẫn có thể encrypted với kẻ đang trả lời,
     NHƯNG không có bảo đảm đủ rằng đó là registry dự định.
~~~

Với B, đối thủ kiểm soát đường mạng có thể đặt mình làm server và lập kết nối TLS với client; traffic mã hóa **tới đối thủ**, không nhất thiết tới registry thật.

### 3.3. HTTP thuần đặc biệt nguy hiểm

Với `http://registry.example...`, không có lớp TLS bảo vệ traffic đó. Nếu gửi thông tin xác thực qua HTTP, credential có thể bị lộ cho các điểm mạng có khả năng quan sát lưu lượng. HTTP còn tạo điều kiện thay response/redirect và cung cấp dữ liệu không được xác thực bởi TLS.

Một số cơ chế registry challenge dùng token service riêng; cần xem **toàn bộ authentication flow**, không chỉ một request. Không suy rằng vì một token endpoint dùng HTTPS thì HTTP registry transport đã đủ an toàn.

## 4. PKI và vòng tin cậy của chứng thư

### 4.1. Root CA, intermediate CA và leaf certificate

~~~mermaid
flowchart TD
  ROOT["Trusted root CA trong client trust store"] --> INTER["Intermediate CA"]
  INTER --> LEAF["Registry server certificate"]
  LEAF --> DNS["SAN: DNS:registry.example.org (không chứa port)"]
  CLIENT["Docker / containerd / BuildKit client"] -.-> ROOT
~~~

Sơ đồ thể hiện **quan hệ ký**, không phải một chứng thư mặc định phải chứa port trong SAN. **SAN dùng DNS name hoặc IP address, không chứa `:port`.**

Để xác minh server, client thường cần:

1. Leaf certificate được server trình bày.
2. Certificate chain nối được đến một trust anchor tin cậy.
3. Chữ ký/thuật toán và constraints hợp lệ.
4. Certificate còn hiệu lực tại thời điểm kiểm tra.
5. **Hostname/IP trong URL** khớp với Subject Alternative Name (SAN) của leaf.
6. Chứng thư được phép dùng cho TLS server authentication theo policy.

Server thường gửi leaf và intermediate chain; **root CA thường đã nằm trong trust store của client**, không cần gửi root cùng chain.

### 4.2. Private CA khác “tắt xác minh”

Nếu registry nội bộ dùng CA do doanh nghiệp quản lý, cách khắc phục đúng là:

- Xác minh registry thực sự do tổ chức sở hữu.
- Cấp leaf certificate có SAN khớp DNS name/IP được sử dụng.
- Cấu hình full chain đúng ở reverse proxy/registry.
- **Phân phối CA root/intermediate cần thiết qua trust management được phê duyệt** tới những client thực sự pull/push.
- Xác minh TLS ở từng client/tool và xoay vòng chứng thư định kỳ.

Không thêm registry vào insecure list chỉ vì CA chưa được cài. **Trust đúng CA** và **bỏ verify** là hai lựa chọn khác nhau về bảo mật.

### 4.3. Không phát hành private CA key tới clients

Để client xác minh registry, thông thường client chỉ cần **public CA certificate** (ví dụ `ca.crt`). CA **private key** phải được bảo vệ nghiêm ngặt tại hệ thống ký/CA, không đặt trong Docker node, Kubernetes ConfigMap công khai hoặc CI logs.

Server **private key** được dùng tại registry/LB để hoàn tất TLS handshake; không gửi cho clients. Khi có mTLS, client có key và certificate riêng, nhưng đó là một cơ chế và quyền khác, cần quản trị riêng.

## 5. Xác minh chứng thư: SAN, thời gian, chain và mục đích

### 5.1. SAN quan trọng hơn CN

Ví dụ registry được truy cập qua `registry.corp.example:5443`. Leaf certificate cần SAN chứa:

~~~text
DNS:registry.corp.example
~~~

Nếu client truy cập bằng IP `10.10.0.5` thay vì DNS name, SAN phải có **IP:10.10.0.5** để hostname/IP verification thường hoạt động đúng. Không giả định chứng thư DNS có thể tự xác minh cho IP.

CN-only certificates không phải lựa chọn hiện đại đáng tin; nhiều client libraries đòi SAN. Wildcard có giới hạn matching và **không nên dùng thay host identity hẹp một cách tùy tiện**.

### 5.2. Thời hạn hiệu lực

Chứng thư có `Not Before` và `Not After`. Clock trên node sai có thể khiến một chứng thư hợp lệ bị xem là chưa có hiệu lực hoặc đã hết hạn.

Khi gặp thông báo thời gian:

- Kiểm tra thời gian UTC/NTP trên client node và server.
- Xem validity period của **leaf và intermediates**, không chỉ leaf.
- Xem rotation có đẩy chứng thư mới trước `Not Before` hoặc quên cập nhật instance nào không.
- Không “sửa” bằng cách lùi clock hoặc bỏ verify.

### 5.3. Chain thiếu intermediate

Server chỉ trình bày leaf certificate trong khi client không có intermediate CA cần thiết có thể gây lỗi chain verification, mặc dù root CA đã được tin. Khắc phục thường là **cấu hình server gửi đúng intermediate chain** (theo chuẩn của registry/reverse proxy), không phát tán bừa mọi chứng thư hoặc vô hiệu hóa kiểm tra.

### 5.4. Key usage và Extended Key Usage

Server certificate cần extensions phù hợp, ví dụ Extended Key Usage `serverAuth` khi policy/implementation yêu cầu. CA certificate cần Basic Constraints/Key Usage phù hợp để ký. Chỉ có đúng SAN nhưng chứng thư sử dụng sai mục đích vẫn có thể không pass verification.

### 5.5. Revocation và thu hồi

Các cơ chế CRL/OCSP và hành vi kiểm tra thu hồi khác nhau giữa runtime/toolchain và cấu hình; **không khẳng định mọi Docker/containerd client tự kiểm tra revocation online**. Khi key bị lộ, cần kế hoạch **rotate/reissue chứng thư, cập nhật trust anchors khi cần, thu hồi quyền/credentials liên quan và điều tra**. Không chỉ đợi `Not After`.

## 6. TLS handshake và vai trò của SNI

### 6.1. Trao đổi rút gọn

~~~text
Client → DNS resolves registry.corp.example
Client → TCP connect to registry endpoint
Client → TLS ClientHello (+ SNI registry.corp.example)
Server → TLS ServerHello + certificate chain + handshake data
Client → verify CA chain, SAN, validity, serverAuth, signatures
Client ↔ establish authenticated encrypted session
Client → HTTPS GET /v2/ (registry API)
Registry → 200 OK or 401 authentication challenge (tùy policy)
~~~

**SNI (Server Name Indication)** cho phép LB/proxy phục vụ nhiều certificates theo hostname. Nếu test kết nối bằng IP mà không truyền SNI, server có thể trả **default certificate** không khớp. Đây không nhất thiết là registry cấp sai chứng thư; cần test đúng tên server mà client dùng.

### 6.2. Hỏng TLS khác với không có quyền registry

| Hiện tượng | Tầng có khả năng lỗi |
|---|---|
| `x509: certificate signed by unknown authority` | PKI trust chain |
| `certificate is valid for X, not Y` | SAN/hostname mismatch |
| `certificate has expired or is not yet valid` | Thời gian chứng thư/node clock |
| `tls: handshake failure` | TLS version/ciphers/mTLS/proxy hoặc server config |
| HTTP `401 Unauthorized` kèm `WWW-Authenticate` | HTTPS hoạt động; đang ở bước authentication |
| HTTP `403 Forbidden` | Authentication/authorization/policy; xem API behavior |
| HTTP `429 Too Many Requests` | Rate limiting, không phải certificate error |
| TCP timeout/connection refused | DNS/network/firewall/listener, có thể chưa tới TLS |
| HTTP `404` ở wrong path | Endpoint/route/API config; không tự kết luận TLS lỗi |

Lưu ý: API/implementation có thể trả khác trong các tình huống đặc biệt. Bảng là **định hướng điều tra**, không phải ánh xạ tuyệt đối.

## 7. OCI Distribution API và kiểm tra `/v2/`

### 7.1. Vì sao dùng endpoint `/v2/`?

Registry hỗ trợ OCI/Docker Distribution API thường cung cấp điểm bắt đầu `/v2/`. Khi client gọi endpoint qua **HTTPS đã xác minh chứng thư**:

- `200 OK` có thể biểu thị API sẵn sàng mà không yêu cầu authentication cho endpoint này.
- `401 Unauthorized` kèm header challenge có thể là **hành vi đúng**, cho biết registry yêu cầu authentication.
- Những status khác cần được đọc trong ngữ cảnh reverse proxy, registry và policy cụ thể.

Do đó một bài test `curl --fail` có thể exit nonzero chỉ vì 401, dù **TLS handshake hoàn toàn thành công**. Phải phân biệt HTTP response với TLS verification result.

### 7.2. Probe không gửi secret

~~~bash
# Chỉ với registry thuộc tổ chức hoặc endpoint được phép kiểm tra.
# Không thêm Authorization header, cookie hoặc token thật.
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code} TLS-verify=%{ssl_verify_result}\n' \
  --connect-timeout 5 \
  https://registry.corp.example/v2/
~~~

`%{ssl_verify_result}` và các placeholders phụ thuộc phiên bản curl; cần đối chiếu `curl --version` trên máy. `HTTP 401` với TLS verify thành công **khác** với lỗi chứng thư. Không kết luận mọi lỗi 401 là do CA.

### 7.3. Probe private CA cục bộ

~~~bash
curl --cacert /path/to/APPROVED-CA.crt \
  --silent --show-error --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://registry.corp.example/v2/
~~~

`--cacert` cho **chính lệnh curl** sử dụng file CA đã kiểm chứng. Nó **không tự cài CA** cho Docker Engine/containerd/BuildKit hoặc Kubernetes nodes.

### 7.4. HTTP authentication challenge

Một response minh họa:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.corp.example/token",service="registry.corp.example"
~~~

Đây không phải response thu thập thực tế; nó cho thấy client có thể phải liên hệ **token service host khác**. Phải bảo đảm **TLS và xác minh certificate ở cả registry lẫn token endpoint**. Không gửi token trong URI query string hoặc đưa Bearer token vào debug log nếu không có bảo vệ.

## 8. Authentication, authorization và TLS là các bài toán riêng

### 8.1. Lớp bảo vệ

| Lớp | Câu hỏi | Cơ chế thường dùng |
|---|---|---|
| TLS transport | Có nói chuyện với đúng HTTPS endpoint đã được xác minh không? | CA, SAN, chain, TLS policy |
| Authentication | Principal được nhận diện là ai? | Token, robot account, OIDC, client cert, credential helper |
| Authorization | Principal được pull/push/delete repo nào? | Registry repository/project RBAC |
| Artifact integrity/identity | Image digest nào và ai đã ký/xây dựng nó? | OCI digest, signature/provenance/SBOM verification |
| Runtime policy | Image có được chạy tại Pod/namespace này không? | Admission, Kubernetes RBAC, Pod security, network policy |

**`docker login` thành công không tự chứng minh** image đã ký đúng publisher, package an toàn hoặc user có quyền push mọi repository.

### 8.2. Basic authentication trên HTTP nguy hiểm

HTTP Basic Auth thường truyền thông tin xác thực dạng Base64 encoding của `username:password`; **Base64 không phải encryption**. Nếu gửi qua HTTP thuần, các điểm mạng có khả năng quan sát có thể lấy được thông tin đăng nhập. Đối với registry cần authentication, phải dùng HTTPS đã xác minh và nguyên tắc least privilege.

### 8.3. Token scope và expiry

Một token chỉ có quyền `repository:team/app:pull` khác token có `push` hoặc quyền admin registry. Cần:

- Identity riêng cho CI push, node pull và human admin.
- Token ngắn hạn và hạn quyền theo repository/action.
- Secret manager/credential helper; tránh truyền password trên command line.
- Audit push/pull và các thay đổi tag/digest.
- Rotation/revocation khi nghi ngờ credential bị lộ.

### 8.4. `docker login --password-stdin`

Khi cần login ở môi trường được phê duyệt, có thể dùng `--password-stdin` để tránh đưa password literal vào process arguments/shell history. Nhưng **không in token ra terminal hoặc logs**. CI nên lấy token qua secret manager đã kết nối và không bật shell tracing.

~~~bash
# PSEUDOCODE: giá trị token/identity được lấy từ hệ secret manager.
# Không thay bằng mật khẩu thật trong ví dụ công khai.
approved_secret_provider_read | docker login \
  --username "$REGISTRY_USER" \
  --password-stdin registry.corp.example
~~~

`approved_secret_provider_read` là placeholder, không phải chương trình hệ thống có sẵn. Việc dùng `--password-stdin` **không thay TLS verification**.

## 9. Registry “insecure” có những nghĩa nào?

### 9.1. Bốn trạng thái thường bị đánh đồng

| Trạng thái | Transport | Server identity được kiểm tra? | Đánh giá |
|---|---|---|---|
| HTTPS, chain/SAN hợp lệ | TLS | Có, theo trust store | Mặc định mong muốn |
| HTTPS với private CA chưa được client tin | TLS nhưng verify fail | Chưa hoàn thành | Cài đúng CA/trust, không bypass |
| HTTPS nhưng client bỏ xác minh certificate | TLS | **Không đầy đủ** | Nguy hiểm, đặc biệt với credentials |
| HTTP plain text | Không TLS | Không | Không dùng cho registry production |

“Registry không an toàn” có thể chỉ một server dùng HTTP hoặc **client configuration cố ý chấp nhận TLS không được xác minh**. Hai trường hợp không giống nhau về wire protocol nhưng đều làm yếu bảo đảm mà nhóm cần.

### 9.2. Cờ insecure không phải bản sửa chứng thư

Một số client/daemon hỗ trợ cấu hình như:

~~~json
{
  "insecure-registries": [
    "registry.corp.example:5000"
  ]
}
~~~

Đây là **cấu hình anti-pattern để phân tích**, không phải hướng dẫn cài đặt. Tùy daemon/version, việc coi registry là insecure có thể cho phép HTTP và/hoặc chấp nhận chứng thư TLS không tin cậy. Không suy từ field này rằng traffic chắc chắn đã qua HTTP trong mọi request; nhưng đó là **làm yếu trust policy** và không phù hợp cho production không có phê duyệt đặc biệt.

### 9.3. `skip_verify` không có nghĩa “chỉ bỏ kiểm tra expiry”

Trong containerd registry host configuration, `skip_verify = true` bỏ các kiểm tra certificate chain/hostname tương ứng. Đây không phải cách “sửa mỗi certificate expired” mà là bỏ cơ chế xác minh server quan trọng. Để kiểm thử production, phải dùng CA/SAN/chain đúng thay vì vô hiệu hóa security property.

### 9.4. Loopback lab khác private production network

Một registry chỉ bind `127.0.0.1` để kiểm thử tạm thời có threat model hẹp hơn registry doanh nghiệp đang phục vụ nhiều nodes. Tuy vậy **“chỉ trong VPN” hoặc “internal” không tự bảo đảm** mọi network hop, VM và client đều đáng tin. Học viên sẽ dựng **HTTPS cả trong lab** để luyện cấu hình đúng ngay từ đầu.

## 10. Rủi ro cụ thể khi bỏ TLS hoặc xác minh chứng thư

### 10.1. Credential interception và registry giả mạo

Khi client không biết server là ai, một kẻ trung gian điều khiển DNS/router/proxy trong những điều kiện phù hợp có thể giả mạo endpoint mà client tin, thu thông tin authentication hoặc dẫn client đến artifacts không mong muốn.

Token có scope giới hạn giúp giảm tác động nhưng không loại được nguy cơ. Rotate credentials sau một sự cố có bằng chứng tiếp xúc với endpoint giả hoặc HTTP không tin cậy.

### 10.2. Tag resolution bị dẫn sai

Registry có nhiệm vụ trả manifest/index cho tag. Tag **có thể thay đổi** và việc resolve tag cần nguồn đáng tin. Khi dùng mirror không đáng tin với quyền `resolve`, một nguồn ngoài không đáng tin có thể quyết định tag trỏ tới nội dung nào. Nên chỉ cấp khả năng resolve/push cho endpoint được tin, sử dụng digest pinning và signature policies.

### 10.3. Layer/data exposure

Một layer có thể chứa package sources, source code/private binaries hoặc secrets bị copy sai rồi xóa ở layer khác. Nếu kênh phân phối không TLS, bên quan sát mạng có thể có thêm cơ hội tiếp cận dữ liệu. **Không bake secrets vào image** vẫn là biện pháp cần thiết kể cả khi TLS đã đúng.

### 10.4. Supply-chain substitution

Ngay cả khi digest bảo vệ integrity của artifact đã chọn, client ban đầu cần biết **digest nào là đúng và đáng tin**. Một attacker có thể cố tác động mapping `tag → digest` trong một môi trường thiếu trust. Kết hợp:

1. Trustworthy registry TLS và authentication.
2. Image digest pinning từ nguồn được duyệt.
3. Signature/provenance verification theo publisher/build identity.
4. SBOM/vulnerability policy và admission checks.

### 10.5. Compliance và incident response

Registry gửi credentials qua HTTP hoặc bỏ xác minh có thể vi phạm chính sách an toàn thông tin, baseline kỹ thuật và nghĩa vụ hợp đồng cụ thể. Không khẳng định mọi môi trường đều có một điều luật áp cùng mức phạt; cần đối chiếu quy định/standards của tổ chức, ngành và vùng lãnh thổ.

## 11. Docker Engine tin private registry CA ở đâu?

### 11.1. Xác định ai thực hiện pull/push

Trong các workflow sử dụng Docker, `docker` CLI, Docker Engine daemon và Buildx/BuildKit builder có thể chạy ở **những process hoặc host khác nhau**. Một lệnh `curl --cacert` thành công trên laptop chỉ chứng minh **curl trên máy đó** đã xác minh được endpoint.

Trước khi sửa trust store:

1. Xác định client nào đã gặp lỗi: `docker login`, `docker pull`, `docker push`, `buildx --push` hay Kubernetes node pull.
2. Xác định Docker context/daemon host, rootless hay rootful, Docker Desktop hay Engine native.
3. Xác định registry hostname **kèm port** đang được image reference sử dụng.
4. Xác minh CA và SAN trước khi nhập CA vào trust store.
5. Dùng đường cấu hình đúng cho **thành phần gây lỗi**, không cài CA tùy tiện trên mọi máy.

### 11.2. Docker Engine native Linux

Trong mô hình Docker Engine trên Linux phổ biến, CA cho registry `registry.corp.example:5443` được đặt theo namespace host/port:

~~~text
/etc/docker/certs.d/
└── registry.corp.example:5443/
    └── ca.crt
~~~

**`ca.crt` chứa chứng thư CA công khai**, không phải private key. Tên thư mục cần khớp registry endpoint được dùng trong `docker login`/image reference. Với HTTPS chuẩn ở port 443 khi reference không ghi port, thư mục thường chỉ là hostname:

~~~text
/etc/docker/certs.d/registry.corp.example/ca.crt
~~~

Đây là **ví dụ bố cục**, không yêu cầu người học sửa trực tiếp trust store host dùng chung. Việc tạo thư mục/copy cert và reload/restart daemon (nếu cần) phải theo quy trình vận hành/version của tổ chức.

### 11.3. Rootless Docker trên Linux

Rootless Docker Engine có vùng cấu hình riêng, thường:

~~~text
$XDG_CONFIG_HOME/docker/certs.d/
~~~

với default tương ứng:

~~~text
~/.config/docker/certs.d/
~~~

Không mặc định `/etc/docker/certs.d` sẽ có tác dụng với rootless daemon. Cần kiểm tra daemon mode, environment và tài liệu phiên bản được cài.

### 11.4. Docker Desktop và Windows

Docker Desktop với Linux containers có lớp VM và trust integration riêng; tài liệu Docker hướng dẫn cấu hình client certificates trên **host** (ví dụ `~/.docker/certs.d`) và hỗ trợ CA trust thông qua host certificate store trong các môi trường tương ứng. Không tự chỉnh `/etc/docker/certs.d` **bên trong VM quản lý bởi Desktop** vì không phải đường vận hành ổn định.

Với Docker Engine native Windows chạy Windows containers, root certificate path mặc định có thể ở:

~~~text
C:\ProgramData\docker\certs.d
~~~

Với registry có port, Windows không cho dấu `:` trong tên thư mục; Docker có quy tắc tên thư mục khác Linux. Phải đối chiếu đúng tài liệu cho hệ điều hành/mode, không copy nguyên câu lệnh Linux vào Windows.

### 11.5. Phân biệt ca.crt và client.cert

Docker Engine phân biệt:

| File | Vai trò |
|---|---|
| `*.crt` | Chứng thư CA dùng xác minh registry server |
| `*.cert` + `*.key` | Cặp chứng thư/private key client để mTLS nếu được cấu hình |
| Registry leaf `server.crt` + `server.key` | Chứng thư/key trên registry hoặc LB, **không phải** cặp dùng phân phối cho mọi Docker client |

Nhầm `ca.cert` với `ca.crt` có thể khiến Docker giải thích đó là client certificate thiếu key. Ngược lại, **không đặt registry server private key vào certs.d của tất cả clients**.

### 11.6. `DOCKER_TLS_VERIFY` là chuyện khác

Các biến/tùy chọn TLS của Docker daemon remote API, như `DOCKER_TLS_VERIFY` trong ngữ cảnh kết nối Docker CLI ↔ Docker Engine, **không phải** cơ chế chung để cấu hình xác minh certificate của container registry. Một Docker client được xác minh kết nối tới daemon không chứng minh daemon tin registry HTTPS.

## 12. Containerd và CRI trên Kubernetes nodes

### 12.1. Tại sao cần cấu hình trên node?

Trong nhiều Kubernetes clusters, kubelet yêu cầu **container runtime trên node** tải image thông qua CRI. CA được cài trên máy developer hoặc CI runner không tự xuất hiện trên các worker nodes.

Luồng logic:

~~~text
kubectl apply Deployment
        ↓
Kubernetes API lưu PodSpec
        ↓
Scheduler chọn node
        ↓
Kubelet trên node gọi CRI
        ↓
containerd/CRI client kết nối HTTPS registry
        ↓
Xác minh CA/SAN/time + authentication + pull manifest/layers
~~~

Vì vậy log `ImagePullBackOff`/`ErrImagePull` có thể bắt nguồn từ **TLS trust ở node**, không phải kubeconfig của developer.

### 12.2. containerd registry hosts configuration

Một cấu hình containerd hiện đại thường dùng `certs.d` theo từng registry host namespace và file `hosts.toml`. Ví dụ **mẫu khái niệm**:

~~~text
/etc/containerd/certs.d/
└── registry.corp.example:5443/
    ├── hosts.toml
    └── ca.crt
~~~

~~~toml
# /etc/containerd/certs.d/registry.corp.example:5443/hosts.toml
# MẪU, chỉ áp dụng sau khi xác minh host/port, paths, permissions.
server = "https://registry.corp.example:5443"

[host."https://registry.corp.example:5443"]
  capabilities = ["pull", "resolve"]
  ca = "ca.crt"
  skip_verify = false
~~~

`ca = "ca.crt"` tham chiếu CA trong directory tương ứng. `capabilities` mô tả quyền mà client tin host thực hiện:

- `pull`: lấy nội dung theo digest.
- `resolve`: giải tag/name sang digest; cần trust cao vì ảnh hưởng artifact được chọn.
- `push`: chỉ cần ở endpoint đã được cấp phép push, không phải ở Kubernetes node pull-only.

Không gán `push` cho mirror chỉ nên dùng để pull. Đối với các mirrors không hoàn toàn tin cậy, cấp quyền `resolve` có thể gây rủi ro; tham khảo chính sách và containerd docs.

### 12.3. config_path khác giữa containerd 1.x và 2.x

Tùy phiên bản/CRI plugin, điểm khai báo thư mục registry configs khác nhau. Ví dụ tham khảo:

~~~toml
# containerd 1.x: ví dụ trong config.toml version 2
version = 2

[plugins."io.containerd.grpc.v1.cri".registry]
  config_path = "/etc/containerd/certs.d"
~~~

~~~toml
# containerd 2.x: ví dụ trong config.toml version 3
version = 3

[plugins."io.containerd.cri.v1.images".registry]
  config_path = "/etc/containerd/certs.d"
~~~

**Không ghép hai ví dụ vào một config.toml.** Đây là snippets theo phiên bản; xác định phiên bản/runtime thực tế, cấu hình do distro/Kubernetes distribution quản lý và quy trình reload/restart được hỗ trợ. Một số thay đổi trong registry hosts directory có thể được containerd đọc mà không cần restart, nhưng không suy điều đó đúng với mọi thay đổi daemon `config.toml` hoặc mọi hệ thống.

### 12.4. Một node đúng, node khác sai

Nếu Pod pull được trên node A nhưng fail x509 trên node B, có thể:

- Node B chưa có CA hoặc cấu hình `hosts.toml`.
- Trust directory hay config_path khác do runtime version.
- Node B dùng DNS/proxy khác hoặc clock lệch.
- Certificate chain thay đổi ở một LB endpoint.
- Architecture/platform khác dẫn tới manifest hoặc route khác.

Thực hiện **node fleet rollout và verification** có kiểm soát. Không chỉnh thủ công một node rồi coi cả cluster đã an toàn.

### 12.5. `ctr`, `crictl` và kubelet không luôn dùng cùng configuration

`ctr images pull` có thể cần `--hosts-dir` để tìm `hosts.toml` theo command mode; CRI client dùng registry config mà containerd plugin được cấu hình. Nếu `ctr` pull được bằng `--tlscacert`, điều đó **không chứng minh kubelet/CRI** tự tin CA.

Tương tự, `crictl` là công cụ kiểm tra CRI nhưng phải xác định đúng runtime endpoint, quyền và chính sách sử dụng. Không dựa vào một lệnh chạy từ laptop để kết luận runtime node đã được cấu hình đúng.

## 13. BuildKit/Buildx có thể có trust store riêng

### 13.1. Vì sao `docker pull` pass nhưng `buildx --push` fail?

Docker Buildx có nhiều drivers, trong đó `docker-container` và `kubernetes` có thể chạy **BuildKit daemon tách biệt** khỏi Docker Engine host. Chứng thư được daemon Docker tin không nhất thiết tự được BuildKit builder container tin.

Điều tra:

1. `docker buildx ls` và `docker buildx inspect` xác định builder/driver.
2. Xác định registry address/mirror mà BuildKit thực sự kết nối.
3. Kiểm tra BuildKit `buildkitd.toml` và CA files cho registry.
4. Kiểm tra auth token endpoint CA nếu builder/client gọi token service trực tiếp.
5. Xác minh builder identity, Docker context và registry push permission.

### 13.2. Mẫu BuildKit registry CA

Theo khả năng phiên bản BuildKit, file configuration cho registry có thể khai báo:

~~~toml
# buildkitd.toml — MẪU, không chạy trực tiếp.
[registry."registry.corp.example:5443"]
  ca = ["/path/in/build-configuration/ca.crt"]
~~~

Với Buildx `docker-container` hoặc `kubernetes` driver, tài liệu Docker mô tả việc truyền file cấu hình builder qua `--buildkitd-config` khi khởi tạo builder; builder có cơ chế đưa các certificate files vào môi trường daemon của nó.

~~~bash
# PSEUDO-COMMAND; chỉ dùng trên builder lab được phép.
docker buildx create \
  --name trusted-registry-lab \
  --driver docker-container \
  --buildkitd-config /path/to/approved/buildkitd.toml \
  --use --bootstrap
~~~

Không dùng path không tồn tại, không tạo builder production mới để “test nhanh”. Cấu hình private key `keypair` nếu dùng mTLS phải bảo vệ như secret; **CA public certificate không đồng nghĩa cần client key**.

### 13.3. Registry mirror và token endpoint

BuildKit có thể chọn mirror cho registry upstream. Mirror hostname cần TLS/SAN/CA phù hợp; trust vào upstream không tự kéo theo trust vào mirror. Với bearer token authentication, thành phần build/client thực hiện token fetch có thể cần trust riêng cho `realm` của auth server.

**Đừng sửa lỗi bằng `insecure = true` hoặc `http = true` trong production builder**. Hãy khắc phục CA/hostname/chain và xác minh đường gọi thực tế. Những thuộc tính cho phép insecure chỉ nên được nghiên cứu như anti-pattern trong policy review, không bật khi test image thật.

### 13.4. CI runner khác local laptop

Một CI runner có container executor hoặc ephemeral VM có trust store riêng. Developer chạy `curl` pass, nhưng job CI chạy trên VM sạch nên fail CA là điều có thể xảy ra.

Thay vì copy private keys hoặc tắt verify:

- Phân phối approved public CA certificate qua image runner/secretless config management.
- Pin CA trust bundle version và record rotation.
- Kiểm tra publisher/registry endpoint sau khởi tạo runner.
- Không log Bearer tokens hay credentials trong debug TLS.
- Với `--push`, kiểm tra builder xuất artifact đúng registry và verify digests/attestations sau khi push.

## 14. Kubernetes imagePullSecrets không sửa certificate errors

### 14.1. Đúng vai trò

Kubernetes `imagePullSecrets` cung cấp **authentication credentials** cho kubelet/runtime khi pull private images. Nó **không phải** nơi đưa root CA trust vào runtime. Nếu node không tin certificate của registry, việc tạo thêm dockerconfigjson Secret thường không chữa được `x509: unknown authority`.

Ví dụ Pod reference (không chứa credential):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: registry-pull-demo
  namespace: training
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: approved-registry-credentials
  containers:
    - name: app
      image: registry.corp.example:5443/training/demo@sha256:REPLACE_WITH_VERIFIED_DIGEST
      command: ["/app"]
~~~

Đây là **template**, chưa có namespace, Secret hoặc image digest hợp lệ, nên không apply nguyên trạng. ImagePullSecret phải tồn tại đúng namespace, có scope thích hợp, và được bảo vệ bởi Kubernetes RBAC/encryption policy.

### 14.2. Cách phân biệt lỗi pull

| Event hoặc thông báo | Nhóm xử lý ưu tiên |
|---|---|
| `x509: certificate signed by unknown authority` | CA trust chain ở node runtime |
| `x509: certificate is valid for ..., not ...` | Image registry hostname, SAN, LB certificate |
| `server gave HTTP response to HTTPS client` | Sai HTTP/HTTPS listener, LB/proxy config hoặc endpoint |
| `401 Unauthorized` | Registry authentication/token, secret scope |
| `403 Forbidden` | Registry repo RBAC, project policy, token scopes |
| `manifest unknown` / `not found` | Repository, tag/digest, platform/manifest |
| `ImagePullBackOff` | Backoff tổng hợp; xem events để biết nguyên nhân gốc |

Một registry có thể trả lỗi application layer sau khi TLS đã pass. Không biến một lỗi phân quyền thành cấu hình bỏ verify certificate.

### 14.3. Một bước chuẩn đoán read-only

~~~bash
# Chỉ với namespace/Pod được cấp quyền đọc.
kubectl -n training get pods
kubectl -n training describe pod POD_NAME
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`POD_NAME` là placeholder. `describe`/events có thể hiển thị URL/repository nội bộ và thông tin vận hành; không copy output nguyên vẹn lên diễn đàn công cộng. Không cần xem nội dung `imagePullSecrets` để bắt đầu phân tích lỗi x509.

### 14.4. Trust theo node images, không theo application YAML

Trên các managed Kubernetes services, node image, OS trust bundle hoặc registry runtime configuration có thể được quản lý bằng node bootstrap, machine config, operator hay cluster vendor. Đừng tự chép file vào thư mục daemon của node nếu việc đó phá quản trị vòng đời và upgrade.

Phải hỏi platform owner: **đâu là cách được hỗ trợ để phân phối CA trên toàn node pool, xoay vòng an toàn và xác minh tất cả clusters?**

## 15. Chứng thư public CA, private CA và trust store governance

### 15.1. Publicly trusted certificate

Với registry có hostname hợp lệ và được public CA cấp chứng thư, clients thường có thể xác minh qua OS/tool trust bundle phù hợp. Dù vậy vẫn cần:

- DNS name khớp SAN.
- Server cung cấp chain hợp lệ.
- Certificates chưa hết hạn và key còn an toàn.
- Registry endpoint trả lời HTTPS đúng.
- Không có proxy thay cert một cách không được quản trị.

Không suy rằng `https://` là đủ; phải kiểm tra thực tế rằng client **đã verify thành công**.

### 15.2. Enterprise private CA

Private CA hữu ích cho internal names/trust domains nếu được quản trị tốt. Nhưng phân phối trust anchor quá rộng tạo thêm rủi ro: một CA được thêm vào **global root trust store** có thể được tin cho nhiều hostname ngoài dự định, tùy công cụ.

Ưu tiên:

- Dùng PKI doanh nghiệp được quản trị và audited.
- Hạn phạm vi trust nơi công cụ hỗ trợ registry-specific CA.
- Dùng intermediates phân cấp theo môi trường nếu policy yêu cầu.
- Bảo vệ CA signing keys bằng hệ quản trị khóa/HSM thích hợp.
- Giám sát issued certificates, owners và revocation.
- Không phân phối root CA key hoặc server private key cho clients.

### 15.3. Tự ký leaf certificate so với CA tự quản

Một **self-signed leaf** có thể được client trust trực tiếp trong lab, nhưng mô hình production thường dễ quản trị hơn khi có **private CA có kiểm soát** ký leaf certificates theo DNS/SAN, rotation và issuance policy.

Điểm quan trọng không phải tên gọi “self-signed” mà là **trust anchor và quy trình cấp phát**. Không yêu cầu users “chấp nhận certificate này” chỉ vì được gửi trong một file zip chưa xác minh nguồn.

### 15.4. Kiểm chứng CA fingerprint qua kênh tin cậy

Một attacker có thể cung cấp một `ca.crt` độc hại. Nếu người vận hành tin CA đó mà không kiểm tra nguồn, TLS có thể thành công với endpoint do attacker kiểm soát. Trước khi cài CA:

- Lấy CA từ hệ thống PKI/config management được phê duyệt.
- Đối chiếu fingerprint hoặc trust metadata qua kênh độc lập, nếu quy trình yêu cầu.
- Ghi issuer, owner, expiry, version và nơi trust được triển khai.
- Loại bỏ CA cũ khi hết giai đoạn chuyển tiếp và xác minh không có clients phụ thuộc.

## 16. Quản lý vòng đời chứng thư và rotation

### 16.1. Từ phát hành đến thu hồi

~~~text
Design trust domain/hostname
    ↓
Issue CA/intermediate/leaf đúng SAN, EKU, policy
    ↓
Distribute public trust anchors, bảo vệ private keys
    ↓
Deploy full chain trên LB/registry
    ↓
Validate từng Docker/BuildKit/containerd/CI client
    ↓
Monitor NotAfter, handshake errors, access anomalies
    ↓
Renew/rotate với overlap có kiểm soát
    ↓
Retire old certificate/trust anchor, audit
~~~

### 16.2. Rotation leaf certificate

Khi leaf sắp hết hạn, có thể:

1. Tạo key mới và CSR đúng hostname/SAN.
2. Được CA tin cậy cấp certificate/chain mới.
3. Triển khai trên một nhóm registry/LB endpoints nhỏ trước.
4. Probe HTTPS và xác minh từ các client types.
5. Thực hiện rollout tránh downtime.
6. Thu hồi/loại key cũ theo chính sách.
7. Quan sát handshake failures và xác minh mọi endpoint đều phục vụ cert mới.

Nếu LB có nhiều replicas, không được kiểm tra một IP rồi cho rằng cả cụm đã thay chứng thư.

### 16.3. Rotation CA là sự kiện rộng hơn

Đổi CA/trust anchor có thể ảnh hưởng mọi Docker, containerd, BuildKit, CI và registry auth clients. Nên có **giai đoạn overlap tin cả old/new CA** theo kế hoạch quản trị, khi được policy cho phép, rồi loại bỏ CA cũ sau khi các endpoints và clients chuyển tiếp hoàn tất.

Chỉ **đẩy leaf mới** trước khi clients tin CA mới có thể gây outage. Chỉ **thay CA ở một node pool** có thể khiến pull thành công/thất bại ngẫu nhiên theo node.

### 16.4. Chỉ số giám sát

| Tín hiệu | Ý nghĩa vận hành |
|---|---|
| Days to NotAfter | Cảnh báo trước expiry, điều chỉnh cadence theo rủi ro |
| Certificate chain validation failures | Có lỗi trust/chain/hostname |
| Registry 401/403 rate | Có thể là auth/permission drift, không đồng nghĩa TLS lỗi |
| TLS handshake error rate by node/builder | Phát hiện cluster/trust drift |
| Registry redirect/auth realm HTTPS status | Kiểm tra các endpoints phụ |
| CA bundle version by node pool | Phát hiện nodes chưa được rollout |
| Insecure registry config inventory | Tìm các ngoại lệ nguy hiểm |
| Image pull error rate, P95 latency | Giám sát hiệu năng/availability, giúp tìm sự cố liên quan |

Thiết lập các mốc cảnh báo (ví dụ trước 30/14/7 ngày) theo vận hành cụ thể; đây là **ví dụ nhịp giám sát**, không phải tiêu chuẩn bắt buộc cho mọi loại chứng thư.

## 17. Reverse proxy, load balancer, object storage và mirror

### 17.1. TLS có thể terminate tại LB

Registry không nhất thiết trực tiếp trình bày certificate cho client. TLS có thể terminate ở LB/reverse proxy, sau đó backend traffic đi đến registry. Khi đó cần xem **hai kết nối**:

~~~text
Docker/containerd/BuildKit
     -- HTTPS client→LB (cert của registry hostname) -->
Load balancer / ingress proxy
     -- HTTPS hoặc backend transport được bảo vệ theo risk model -->
Registry service
~~~

Không mặc định “mạng backend nội bộ” đồng nghĩa có thể dùng cleartext vô điều kiện. Mô hình zero-trust hoặc compliance có thể yêu cầu TLS/mTLS end-to-end; policy phải mô tả ranh giới và dữ liệu truyền.

### 17.2. Rewrite Host/SNI sai có thể tạo lỗi

Proxy có thể:

- Trả certificate cho default virtual host vì SNI không khớp.
- Redirect tới HTTP thay vì HTTPS do `X-Forwarded-Proto` hoặc ingress config sai.
- Gửi authentication challenge với `realm` sai scheme/hostname.
- Giới hạn body size hoặc timeout làm gián đoạn push layer blobs.
- Dùng cache/mirror với host namespace không được trust đúng.

Điều tra configuration cần kiểm tra URL, SAN, redirects, auth realm, proxy trust và logs, không chỉ gắn thêm CA tùy ý.

### 17.3. External object storage và redirects

Một registry có thể trả redirect đến object storage/CDN để tải blob. Khi client làm theo redirect, có thể có **HTTPS connection mới tới hostname khác**. Phải xác minh TLS/trust ở hostname mới, hạn chế quyền của signed URLs và đảm bảo không gửi registry credentials tới host ngoài scope.

Không nên cấu hình client tự động bỏ certificate validation cho mọi redirect chỉ để tải layer.

### 17.4. Mirrors và quyền resolve

Một pull-through cache/mirror có thể giảm latency và phụ thuộc mạng ngoài, nhưng tạo trust boundary mới. Trong containerd, `capabilities` có ý nghĩa security: cho phép mirror **pull** theo digest thường ít quyền hơn cho phép **resolve tag→digest**.

Đối với registry mirror:

- Dùng HTTPS, xác minh cert đúng hostname/mirror CA.
- Chỉ cấp các capabilities cần thiết.
- Có allowlist upstream, image signing và immutable digest policy.
- Có audit cache poisoning/retention và cách xử lý image đã bị kéo.

## 18. TLS, mTLS và image signatures: không thay thế nhau

### 18.1. mTLS là gì?

**Mutual TLS (mTLS)** bổ sung xác thực client certificate tại TLS layer khi registry/LB yêu cầu. Nó có thể là một phần của registry access control, nhưng không thay luôn application-level authorization:

- Server vẫn phải có certificate đúng SAN/chain.
- Client certificate/key được cấp và quản lý theo principal/device/workload.
- Server xác minh client chain/identity theo trust policy.
- Registry RBAC vẫn cần giới hạn pull/push/delete.
- Client keys là secrets phải bảo vệ/rotate.

Không bắt tất cả nodes chia sẻ một client private key nếu có thể dùng identity riêng theo trust boundary.

### 18.2. Digest bảo vệ nội dung, không tự nói ai tạo

OCI digest định danh bytes của object có nội dung tương ứng. Một tag mutable có thể trỏ tới digest khác. Nếu có digest được lấy từ **nguồn không đáng tin**, việc bytes match digest đó chỉ chứng minh tính nhất quán với **digest do nguồn ấy đưa ra**, chưa chứng minh digest ấy được publisher được duyệt phát hành.

### 18.3. Signature/provenance

Image signatures/attestations và provenance xác nhận identity/bằng chứng build theo trust policy nếu được verify. TLS server authentication không thay được publisher verification; ngược lại signature không thay nhu cầu bảo vệ authentication credentials và tránh MITM transport.

| Bằng chứng/kiểm soát | Câu hỏi nó trả lời |
|---|---|
| Validated registry HTTPS | Có kết nối tới đúng server hostname theo CA trust không? |
| Registry RBAC/auth | Client này có quyền pull/push repository nào? |
| OCI digest | Artifact bytes nào đang được tham chiếu? |
| Image signature | Identity nào ký image/digest, có thuộc trust policy không? |
| Provenance | Build tạo artifact từ source/builder/inputs nào? |
| SBOM | Image gồm những thành phần được nhận diện nào? |
| CVE/secret scan | Artifact có findings nào ở thời điểm/phạm vi kiểm tra? |
| Kubernetes admission/runtime policy | Digest có được phép chạy trong namespace/node cụ thể không? |

### 18.4. Một chính sách phát hành mạnh

~~~text
1. Registry connection: HTTPS verified CA/SAN/time
2. Registry auth: scoped short-lived credentials / workload identity
3. Resolve artifact: approved repo and immutable digest
4. Verify signature/provenance: trusted identity and subject digest
5. Validate SBOM + scan OS/app packages and secret leakage
6. Gate promotion/deployment according to policy
7. Runtime monitor actual imageIDs and update/incident response
~~~

TLS là tầng bắt buộc nhưng không phải kiểm tra nội dung duy nhất.

## 19. Baseline cấu hình registry HTTPS an toàn

### 19.1. Danh sách khuyến nghị

| Hạng mục | Baseline |
|---|---|
| Transport | HTTPS dùng TLS versions/cipher suites còn được hỗ trợ theo policy |
| Server identity | SAN khớp DNS/IP thực sử dụng, chain và EKU hợp lệ |
| Trust anchors | Public CA hoặc private CA được phân phối qua hệ tin cậy |
| Secret handling | Không lưu server/CA private keys trong image, logs hoặc clients không cần |
| Authorization | Registry project/repository RBAC, least privilege |
| CI push | Identity ngắn hạn, tách biệt node pull và human admin |
| Registry mirror | TLS verified, chỉ capabilities cần thiết |
| Logs | Audit pull/push/auth, nhưng không ghi raw tokens/cookies/private keys |
| Image policy | Digest pinning, signatures/provenance, SBOM/vulnerability gates |
| Availability | Cert expiry/rotation monitoring, tested rollback và multi-endpoint probes |
| Kubernetes | CA trust trên node runtime, không dùng imagePullSecrets thay thế |
| Unsafe configs | Không cho `insecure-registries`, `skip_verify=true` hay HTTP trong production theo baseline |

Một số môi trường legacy có thể không hỗ trợ chính sách lý tưởng ngay lập tức. Chúng phải được quản lý bằng **risk exception có hạn, owner, controls, migration plan và approval**, thay vì âm thầm chấp nhận cấu hình insecure vô thời hạn.

### 19.2. Ưu tiên TLS 1.2+ theo policy và khả năng tương thích

Các deployment hiện đại nên chọn TLS versions và cipher suites đáp ứng tiêu chuẩn hiện hành của tổ chức, thường là **TLS 1.2 trở lên**, ưu tiên TLS 1.3 nơi client/server hỗ trợ. Không bật lại TLS 1.0/1.1 hoặc cipher suites yếu chỉ để hỗ trợ một client không được duy trì mà không có risk review và migration plan.

Khi thay policy, kiểm tra các Docker Engines, Kubernetes runtime versions, build runners và proxy clients còn đang hoạt động. Có thể phát sinh `handshake failure` nếu client quá cũ.

### 19.3. DNS/port chuẩn hóa

Một nhóm không nên dùng cùng lúc:

~~~text
registry.corp.example
registry.corp.example:5000
10.10.0.5:5000
registry-alias.internal
~~~

mà không có chiến lược chứng thư/redirect/trust rõ. Mỗi hostname/IP được thực sử dụng phải khớp SAN và cấu hình node/daemon namespace; các bí danh khác nhau có thể gây lỗi không đồng nhất.

## 20. Policy as code: kiểm soát cả kết nối lẫn artifact

### 20.1. Chuỗi release

~~~mermaid
flowchart TD
  BUILD["CI BuildKit build"] --> TLS["Registry HTTPS verified CA/SAN"]
  TLS --> PUSH["Scoped push + capture digest"]
  PUSH --> E["SBOM/provenance/signature + CVE/secret scan"]
  E --> Q{"Release gates pass?"}
  Q -->|"No"| HOLD["Quarantine image / remediation"]
  Q -->|"Yes"| PROM["Promote approved digest"]
  PROM --> AD["Kubernetes admission policy"]
  AD --> CRI["Node CRI HTTPS trust + pull digest"]
  CRI --> RUN["Runtime workloads + monitoring"]
  RUN --> ROT["CA/cert/token rotation + re-evaluate"]
~~~

### 20.2. Pseudo-policy minh họa

~~~yaml
# MÔ HÌNH QUẢN TRỊ, KHÔNG phải schema của CI/OPA/Kyverno cụ thể.
registry_security_policy:
  transport:
    require_https: true
    require_certificate_chain_validation: true
    require_hostname_verification: true
    disallow_insecure_registry_configuration: true
    disallow_skip_verify: true
    disallow_http_mirrors: true
    enforce_approved_tls_versions: true
  identity:
    require_approved_ca_source: true
    protect_registry_private_keys: true
    use_scoped_ci_push_identity: true
    use_read_only_node_pull_identity: true
    require_authenticated_audit: true
  supply_chain:
    pin_image_digest: true
    verify_publisher_signature_or_provenance: true
    require_sbom_and_vulnerability_gate: true
    scan_secret_leakage: true
  runtime:
    verify_node_runtime_trust: true
    verify_all_node_pools: true
    require_approved_digest_for_deploy: true
    monitor_image_pull_tls_errors: true
    monitor_certificate_expiration: true
  exceptions:
    owner_and_approver_required: true
    require_scope_and_expiration: true
    require_migration_plan: true
~~~

Đây **không phải file có thể áp trực tiếp** vào cluster. Cần chuyển thành config management/CI/policy engine của tổ chức và kiểm thử những trường hợp fail/pass.

### 20.3. Những test phải có trong policy

- Registry HTTPS với CA/SAN hợp lệ → phần transport có thể pass.
- Registry có CA không tin → fail; không auto-add insecure registry.
- Hostname không nằm trong SAN → fail.
- Registry URI HTTP trong production → fail theo baseline.
- Containerd `skip_verify = true` → fail.
- Docker daemon insecure registry entry trong production → fail.
- Image digest chưa được xác minh chữ ký/provenance theo policy → fail ở supply-chain gate dù TLS pass.
- Kubelet node pool B chưa được cài CA → không xem toàn cluster đã pass chỉ vì node pool A pass.
- Certificate hết hạn hoặc auth token service dùng cert không tin → fail đúng tầng kết nối.
- Private CA được rotate nhưng một builder chưa cập nhật trust → fail readiness trước khi cutover.

### 20.4. Không biến policy failure thành “skip verify tạm”

Khi test release fail vì x509, phải xác minh certificate/CA/hostname/trust path, không đổi policy thành `skip_verify=true` hoặc đưa registry vào insecure allowlist. Nếu cần emergency exception trong một hệ thống legacy, phải qua governance có scope/hạn và kiểm soát bù trừ thực sự; không gọi cấu hình đó là an toàn tương đương.

## 21. Lab A — Tạo private CA và certificate đúng SAN trong máy lab

### 21.1. Mục tiêu, giới hạn và chuẩn bị

Người học sẽ tạo **CA tạm chỉ phục vụ bài học** và **server certificate** cho hostname `localhost`, IP `127.0.0.1` và tên giả `registry.lab.example`. Bài lab này:

- Chỉ tạo file trong thư mục tạm riêng.
- **Không thêm CA vào system-wide trust store**.
- Không dùng private key thật, dữ liệu khách hàng hay hostname production.
- Không cấu hình bỏ xác minh TLS.
- Không cần mở kết nối Internet để tạo certificate.
- Dùng Bash/POSIX utilities và OpenSSL hỗ trợ `-addext` (thường là OpenSSL 1.1.1+). Hệ Windows/PowerShell cần chuyển đổi cú pháp hợp lệ hoặc dùng môi trường lab Linux.

**Đây là CA cấp tốc cho học tập, không dùng để ký chứng thư production.** CA private key phải được bảo vệ và xóa an toàn theo chính sách lab sau khi hoàn thành.

### 21.2. Tạo thư mục và private CA

~~~bash
# Chạy trong shell lab được phép, không dùng sudo.
umask 077
REG_LAB="$(mktemp -d)"
chmod 700 "$REG_LAB"
mkdir "$REG_LAB/certs"
chmod 700 "$REG_LAB/certs"

# CA chỉ sống 2 ngày phục vụ lab.
openssl req -x509 -newkey rsa:3072 -sha256 -days 2 \
  -nodes \
  -keyout "$REG_LAB/certs/ca.key" \
  -out "$REG_LAB/certs/ca.crt" \
  -subj "/CN=Training Registry CA LAB ONLY" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

chmod 600 "$REG_LAB/certs/ca.key"
~~~

`ca.key` là **private signing key**. `ca.crt` chứa public CA certificate. **Không in `ca.key` ra console**, không commit vào Git và không gửi cho người khác.

### 21.3. Tạo registry server key và CSR

~~~bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout "$REG_LAB/certs/server.key" \
  -out "$REG_LAB/certs/server.csr" \
  -subj "/CN=localhost"

chmod 600 "$REG_LAB/certs/server.key"

cat > "$REG_LAB/certs/server.ext" <<'EXT'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1,DNS:registry.lab.example
EXT
~~~

Lưu ý `subjectAltName` chỉ chứa DNS name và IP, **không có port `5443`**. Registry sau này sẽ lắng nghe ở port 5443 nhưng certificate vẫn xác minh theo hostname/IP.

### 21.4. Ký server certificate

~~~bash
openssl x509 -req \
  -in "$REG_LAB/certs/server.csr" \
  -CA "$REG_LAB/certs/ca.crt" \
  -CAkey "$REG_LAB/certs/ca.key" \
  -CAcreateserial \
  -out "$REG_LAB/certs/server.crt" \
  -days 2 -sha256 \
  -extfile "$REG_LAB/certs/server.ext"

chmod 600 "$REG_LAB/certs/server.crt"
~~~

CA cấp chứng thư cho server. Trong hệ thống thực, không dùng quy trình thủ công này thay cho doanh nghiệp PKI, auto-renewal, audit và key protection.

### 21.5. Xác minh offline

~~~bash
openssl verify \
  -CAfile "$REG_LAB/certs/ca.crt" \
  "$REG_LAB/certs/server.crt"

openssl x509 -in "$REG_LAB/certs/server.crt" \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

**Kết quả mong đợi:** `openssl verify` báo `OK` nếu chain/path hợp lệ với CA lab; lệnh `x509` hiển thị issuer, validity và SAN. **Đây chưa phải test kết nối registry**; nó không chứng minh server thật đang phục vụ chứng thư ấy, không chứng minh URL hostname hay port được cấu hình đúng và không đánh giá auth/push/pull.

### 21.6. Câu hỏi phân tích

1. Tại sao clients cần `ca.crt` nhưng không cần `ca.key`?
2. Vì sao SAN có `DNS:localhost` **không đồng nghĩa** hợp lệ với `DNS:wrong.lab.example`?
3. `openssl verify` với CA lab có chứng minh CA này đáng tin cho production không?
4. Nếu dùng một CA bị attacker đưa cho, xác minh chain vẫn có thể thành công không?
5. Vì sao certificate validity 2 ngày phù hợp lab nhưng không phải chiến lược rotation của production?

## 22. Lab B — Dựng HTTPS registry ở loopback và kiểm tra `/v2/`

### 22.1. Mục tiêu

Dùng certificates từ Lab A để tạo một **registry HTTPS chỉ bind 127.0.0.1**, sau đó kiểm tra server thật sự phục vụ certificate đã ký. Lab không cần registry authentication và **không push/pull artifact có dữ liệu thật**.

Điều kiện:

- Docker Engine và image `registry:2` được phép sử dụng trong môi trường lab.
- `REG_LAB` vẫn trỏ tới directory có `server.crt`/`server.key`/`ca.crt`.
- Port `5443` trên loopback còn trống.
- Người học hiểu rằng image tag `registry:2` chỉ dùng minh họa; trong môi trường quản trị phải pin image digest và đánh giá support/security.
- Trên một số rootless/Desktop environments, bind-mount file permissions khác nhau; nếu container không đọc được certificate, **không chmod 777 private key**, hãy sửa theo mô hình quyền của môi trường hoặc dùng môi trường lab phù hợp.

### 22.2. Khởi chạy registry test

~~~bash
docker run --detach \
  --name registry-tls-lab-002 \
  --publish 127.0.0.1:5443:5000 \
  --mount "type=bind,source=$REG_LAB/certs,target=/certs,readonly" \
  --env REGISTRY_HTTP_ADDR=0.0.0.0:5000 \
  --env REGISTRY_HTTP_TLS_CERTIFICATE=/certs/server.crt \
  --env REGISTRY_HTTP_TLS_KEY=/certs/server.key \
  registry:2

# Chỉ xem logs của container lab, không của registry production:
docker logs registry-tls-lab-002
~~~

Port `5000` ở đây nằm **trong container**; `5443` ở host loopback. Không publish `0.0.0.0:5443` lên mạng ngoài khi registry lab chưa có authentication/authorization.

### 22.3. Kiểm tra bằng curl với CA đã xác minh

~~~bash
curl --noproxy '*' \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}, TLS verify %{ssl_verify_result}\n' \
  https://localhost:5443/v2/
~~~

**Kết quả kỳ vọng:** khi registry lab chạy đúng, `/v2/` thường trả HTTP 200 và TLS verification thành công. Nếu registry chưa khởi động, test có thể fail TCP/timeouts. Nếu image/registry version khác hành vi, báo code/headers thực thay vì bịa output.

### 22.4. Kiểm tra chứng thư thật đang được serve

~~~bash
openssl s_client \
  -connect localhost:5443 \
  -servername localhost \
  -verify_hostname localhost \
  -verify_return_error \
  -CAfile "$REG_LAB/certs/ca.crt" \
  -brief < /dev/null
~~~

`-servername localhost` cung cấp SNI; `-verify_hostname localhost` yêu cầu hostname validation. Tùy phiên bản OpenSSL, flag `-brief` có thể khác; kiểm tra `openssl s_client -help` nếu không được hỗ trợ.

### 22.5. Truy cập theo DNS name giả mà không sửa DNS toàn hệ thống

Certificate lab còn có SAN `DNS:registry.lab.example`. Dùng `curl --resolve` để test **chỉ một request** tới localhost, giữ hostname trong URL cho TLS verification:

~~~bash
curl --noproxy '*' \
  --resolve registry.lab.example:5443:127.0.0.1 \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://registry.lab.example:5443/v2/
~~~

Không cần đổi `/etc/hosts`, DNS công ty hoặc certificate. `--resolve` chỉ định IP khi curl kết nối đến hostname/port tương ứng; TLS vẫn so tên `registry.lab.example` với SAN.

### 22.6. Điều chưa được chứng minh

Lab B **chưa** chứng minh:

- Docker daemon hoặc containerd đã trust CA.
- Registry có authentication/RBAC.
- CI BuildKit có thể push qua HTTPS.
- Kubernetes nodes có cùng CA.
- Image được ký/SBOM/vulnerability scanned.

Những việc này là **các kiểm soát độc lập**, không được đánh dấu PASS chỉ vì curl trả 200.

## 23. Lab C — Tái hiện ba kiểu lỗi chứng thư mà không tắt verify

### 23.1. Mục tiêu

Dùng registry HTTPS loopback từ Lab B và private CA của Lab A để quan sát sự khác nhau giữa:

- **Unknown CA**.
- **Hostname mismatch**.
- **Certificate valid**.

Không tạo kẻ trung gian thật, không khai thác registry, không gửi credential.

### 23.2. Kiểm thử 1 — Không cung cấp private CA

~~~bash
curl --noproxy '*' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://localhost:5443/v2/
~~~

Trừ khi CA lab đã được đưa vào trust store (điều **không làm trong bài**), test nên fail vì CA unknown. Lưu mã lỗi và thông báo `SSL certificate problem`/`self signed certificate in certificate chain` tùy curl/OpenSSL backend.

**Không dùng `curl -k`/`--insecure` để “làm cho pass”**. Mục tiêu là xác minh đúng chính sách.

### 23.3. Kiểm thử 2 — Đúng CA nhưng sai hostname

~~~bash
curl --noproxy '*' \
  --resolve wrong.lab.example:5443:127.0.0.1 \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://wrong.lab.example:5443/v2/
~~~

Server thực có cert SAN cho `localhost`/`registry.lab.example`, không có `wrong.lab.example`. TLS verification phải reject hostname mismatch; nếu không, cần kiểm tra test/curl/CA/redirect settings. **Không bỏ hostname validation** để hợp thức hóa alias chưa được đưa vào SAN.

### 23.4. Kiểm thử 3 — Đúng CA, đúng hostname

~~~bash
curl --noproxy '*' \
  --resolve registry.lab.example:5443:127.0.0.1 \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://registry.lab.example:5443/v2/
~~~

Nếu registry chạy và cert được phát hành đúng, test có thể trả 200.

### 23.5. Tổng kết ba test

| Test | CA có được tin? | SAN trùng URL? | Kỳ vọng |
|---|---|---|---|
| 1. Không có CA | Không | Có | **TLS FAIL** |
| 2. Có CA, hostname sai | Có | Không | **TLS FAIL** |
| 3. Có CA, hostname đúng | Có | Có | **TLS PASS**, sau đó HTTP status |

Mục tiêu giáo dục: **xác minh chain và hostname là hai yêu cầu riêng**. Một certificate “được ký bởi CA đúng” không có quyền đại diện mọi hostname.

### 23.6. Cách xử lý lỗi thời gian và chain trong production

Không chỉnh đồng hồ hệ thống để tái hiện “expired”, không cài fake CA vào global trust. Có thể đọc kiểm tra:

~~~bash
openssl x509 -in "$REG_LAB/certs/server.crt" \
  -noout -dates
~~~

Trong production, so với clock thực tế và server chain qua SNI, không giả lập kết quả. Nếu thiếu intermediate, sửa full chain ở LB/registry.

## 24. Lab D — Kiểm tra Docker, containerd và BuildKit theo sơ đồ quyết định

### 24.1. Mục tiêu

Xử lý một tình huống **curl thành công nhưng Docker/BuildKit/Kubernetes pull thất bại** bằng bảng kiểm tra thành phần, không bật insecure flags. Lab là bài phân tích/simulate; các đường dẫn là ví dụ, không chỉnh daemon production.

### 24.2. Dữ liệu đầu vào giả

~~~text
registry endpoint: registry.corp.example:5443
registry leaf SAN: DNS:registry.corp.example
CA issuer: Corp Registry Issuing CA
Developer curl with --cacert: PASS
Developer docker pull: PASS
CI buildx --push: x509 unknown authority
Kubernetes node pool west: ErrImagePull x509 unknown authority
Kubernetes node pool east: PASS
~~~

### 24.3. Bảng điều tra

| Thành phần | Bằng chứng cần lấy | Hướng xử lý khả dĩ |
|---|---|---|
| Local curl | URL/SNI/CA file và HTTP status | Chỉ chứng minh curl đã pass |
| Docker Engine | Engine context/rootless/Desktop, certs.d | Xác minh trust của daemon đang dùng |
| Buildx | Driver, builder instance, buildkitd config, realm CA | Cấp approved CA đúng builder và token client |
| Kubernetes west | Node runtime version, config_path, hosts.toml, CA bundle, clock | Sửa cấu hình node pool qua platform control plane |
| Kubernetes east | Trust bundle version và runtime image | So với west để phát hiện drift |
| Registry LB | Leaf/chain/SAN trên mọi endpoints, SNI route | Sửa các replicas/chain chưa đồng nhất |

Không tự kết luận CA sai từ kết quả `west=FAIL`, vì DNS/proxy/clock/endpoint khác cũng có thể là nguyên nhân. Thu thập evidence trước khi sửa.

### 24.4. Lệnh quan sát không thay cấu hình

~~~bash
# Trên máy có Buildx được cấp phép:
docker buildx ls
docker buildx inspect BUILDER_NAME

# Trên Kubernetes cluster được cấp quyền đọc:
kubectl get nodes -o wide
kubectl -n training get pods -o wide
kubectl -n training describe pod POD_NAME
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`BUILDER_NAME` và `POD_NAME` là placeholders. Không thu thập kubeconfig, token hoặc private registry credentials vào báo cáo. Với managed Kubernetes, node runtime configuration có thể chỉ được platform administrator truy cập; không yêu cầu sinh viên tự SSH vào production node.

### 24.5. Một bảng quyết định nhanh

~~~text
CURL TLS PASS nhưng DOCKER PULL FAIL x509?
  → Xác định daemon context/rootless/Desktop và CA registry namespace.

DOCKER PULL PASS nhưng BUILDX PUSH FAIL x509?
  → Xác định BuildKit driver/trust và token realm CA.

MỘT NODE PASS nhưng NODE KHÁC FAIL x509?
  → So config_path/hosts.toml/CA/time/LB resolution qua node pools.

TLS PASS nhưng HTTP 401?
  → Kiểm tra registry authentication, imagePullSecrets, token scope.

TLS PASS + 401 đã xử lý nhưng MANIFEST UNKNOWN?
  → Kiểm tra repository/tag/digest/platform chứ không chỉnh CA.
~~~

### 24.6. Rubric

Người học đạt yêu cầu khi chỉ ra **client component gây lỗi**, **cơ chế trust cần sửa**, **cách xác minh sau sửa** và **vì sao không dùng insecure flags**. Không cần cài đặt CA trên node thật để hoàn thành lab phân tích.

## 25. Lab E — Review cấu hình insecure bằng fixture nội bộ

### 25.1. Mục tiêu

Nhận diện một số anti-pattern phổ biến trong **dữ liệu cấu hình giả**, không đọc/ghi daemon.json production hoặc filesystem ngoài phạm vi lab.

### 25.2. Python kiểm tra fixture

~~~python
import json

# Fixture only: Không đọc /etc/docker/daemon.json hay file thật.
docker_daemon_config = {
    "insecure-registries": ["registry.lab.example:5000"]
}

containerd_host_config = {
    "server": "https://registry.lab.example:5443",
    "skip_verify": True,
    "capabilities": ["pull", "resolve", "push"],
}

buildkit_registry_config = {
    "http": False,
    "insecure": True,
    "ca": [],
}

def inspect_docker(cfg):
    bad = cfg.get("insecure-registries", [])
    return [
        f"REVIEW: Docker insecure registry configured: {host}"
        for host in bad
    ]

def inspect_containerd(cfg):
    findings = []
    if cfg.get("skip_verify", False):
        findings.append("BLOCK: containerd skip_verify=true")
    if cfg.get("server", "").startswith("http://"):
        findings.append("BLOCK: containerd HTTP registry server")
    return findings

def inspect_buildkit(cfg):
    findings = []
    if cfg.get("insecure", False):
        findings.append("BLOCK: BuildKit insecure=true")
    if cfg.get("http", False):
        findings.append("BLOCK: BuildKit http=true")
    return findings

findings = (
    inspect_docker(docker_daemon_config)
    + inspect_containerd(containerd_host_config)
    + inspect_buildkit(buildkit_registry_config)
)

print(json.dumps(findings, indent=2))
assert len(findings) == 3
~~~

**Đây là bài tập nhận diện một tập cấu hình giả nhỏ**, không phải scanner policy thực tế:

- containerd `hosts.toml` có nested tables và nhiều endpoint; dict giả **không parse TOML**.
- Docker có nhiều nguồn cấu hình và rootless/Desktop modes; một file không đại diện toàn runtime.
- BuildKit có nhiều builder instances, config khác nhau.
- Chỉ grep chuỗi không chứng minh một flag đang được thực thi.
- Cần xác minh effective configuration và behavior trên các node/builders thực tế.

Trong CI thật, sử dụng parser chính thức/thư viện TOML/JSON hợp lệ, xác thực owners/scopes, tests và policy enforcement riêng. Không tự động thay file production để vượt kiểm tra.

### 25.3. Bài tập mở rộng

1. Thay `skip_verify=True` bằng `False` và giải thích điều kiện CA/SAN vẫn cần.
2. Thay `server` thành `http://...` và ghi nhận risk bổ sung.
3. Bỏ `insecure-registries` nhưng cho registry cert hết hạn: config scan có kết luận TLS pass được không?
4. Một BuildKit driver khác có `insecure=true` nhưng builder hiện hành không dùng driver đó: làm sao xác định hiệu lực?
5. Nếu tool đọc một file user tự sửa có `approved=true`, tại sao cần trusted policy engine?

## 26. Lab F — Diễn tập thay chứng thư và điều tra dấu hiệu MITM

### 26.1. Mục tiêu

Luyện phân công trong một đợt rotation CA/certificate có dấu hiệu bất thường. Chỉ dùng **bảng tình huống giả**, không tạo MITM, không phát tán credential thật.

### 26.2. Kịch bản

Registry `registry.corp.example` đã được reverse proxy phục vụ qua một private CA. Sau rotation:

- Docker developers trên Linux Engine pull bình thường.
- Buildx runner ở một subnet fail `x509 unknown authority`.
- Một node Kubernetes còn dùng old trust bundle.
- Endpoint auth `auth.corp.example` ở một LB replica trả chứng thư khác issuer.
- Audit log có một số login failures và pull requests đến hostname lạ.

### 26.3. Chia trách nhiệm

| Vai | Hành động | Evidence |
|---|---|---|
| PKI owner | Xác minh CA/leaf issuance, validity, SAN, rotation timeline | Issued cert inventory, signed change record |
| Registry owner | Kiểm tra LB replicas, redirects, auth realm và logs | Endpoint/chain per instance, registry audit |
| CI/Build owner | Xác định Buildx drivers, builder trust và client token endpoint | Builder config, sanitized error logs |
| Kubernetes Platform | Kiểm tra node pools/runtime CA deployment | Node configuration versions, image pull events |
| SecOps/IR | Đánh giá có MITM/token exposure hay chỉ rollout drift | Network/DNS/proxy/audit evidence |
| Service owner | Đánh giá deployment impact và continuity/rollback | Affected images/digests, workload status |

### 26.4. Các câu hỏi tabletop

1. Kết quả `curl --cacert` pass trên laptop có đủ để gạt bỏ nghi vấn đối với BuildKit runner không?
2. Khi thấy hostname lạ trong token challenge, làm sao xác minh đó là expected auth realm?
3. Nếu server private key bị nghi lộ, có thể chỉ restart container để khắc phục không?
4. Nếu vội thêm insecure registry config, điều gì xảy ra với khả năng xác minh endpoint?
5. Sau khi đổi CA, phải chứng minh điều gì trên mọi Docker, BuildKit và Kubernetes clients?
6. Nếu một bearer token có quyền push image bị gửi qua endpoint không tin cậy, phản ứng credential lifecycle thế nào?

### 26.5. Sản phẩm nộp

Một timeline và ma trận có các cột **event, trust boundary, affected client, root cause hypothesis, kiểm chứng cần làm, owner, hành động cô lập/phục hồi, bằng chứng kết luận**. Phân biệt:

- **Certificate deployment drift** (không tự bằng compromise).
- **MITM/impersonation evidence** (cần response bảo mật/credential impact).
- **Auth/RBAC denial** (TLS đã pass nhưng quyền không đủ).

Không tự nhận đã điều tra xong nếu chưa có logs/chứng cứ theo thời gian.

## 27. Dọn lab TLS/registry an toàn

### 27.1. Chỉ dừng container do bài học tạo

~~~bash
# Chỉ khi registry-tls-lab-002 là container lab do chính bạn tạo.
docker rm -f registry-tls-lab-002
~~~

Không dùng `docker system prune`, `docker volume prune` hoặc lệnh xóa mọi images trên host dùng chung. Lệnh trên chỉ nhắm đúng container lab đã đặt tên.

### 27.2. Xác nhận thư mục tạm trước khi xóa

~~~bash
printf 'REG_LAB=%s\n' "$REG_LAB"
ls -la "$REG_LAB/certs"

# CHỈ thực hiện khi REG_LAB trỏ đúng directory do mktemp tạo
# và nội dung chỉ là files của Lab A.
rm -f -- "$REG_LAB/certs/ca.key"
rm -f -- "$REG_LAB/certs/ca.crt"
rm -f -- "$REG_LAB/certs/ca.srl"
rm -f -- "$REG_LAB/certs/server.key"
rm -f -- "$REG_LAB/certs/server.csr"
rm -f -- "$REG_LAB/certs/server.crt"
rm -f -- "$REG_LAB/certs/server.ext"
rmdir -- "$REG_LAB/certs"
rmdir -- "$REG_LAB"
~~~

Nếu `REG_LAB` rỗng, bất thường, trỏ ra ngoài directory tạm riêng hoặc chứa dữ liệu không thuộc lab, **không chạy lệnh dọn**. Xóa file bằng `rm` không bảo đảm xóa vật lý không thể phục hồi trên SSD/snapshot; vì thế private key trong lab không nên được xem là secret có quyền thật, và không lưu lên nơi đồng bộ/backup nhạy cảm.

### 27.3. Nếu đã thử cấu hình trust ở host riêng

Lab mặc định **không yêu cầu sửa system trust store, daemon config hoặc containerd hosts directory**. Nếu nhóm có một máy lab riêng và tự cấu hình Docker trust để thử `docker push`, hãy gỡ chỉ những trust entries của **registry lab** theo runbook, xác minh không ảnh hưởng CA của hệ thống khác, không xóa toàn bộ `certs.d`.

### 27.4. Không quên image và registry data

Lab B không chủ đích push data, nhưng nếu có thử bổ sung, registry container storage/layers có thể còn trong Docker storage hoặc bind mounts mà môi trường dùng. Cần xác định đúng tên container, image, volumes và ownership trước khi cleanup. Không tự xóa volumes mà chưa xác nhận phạm vi.

## 28. Runbook chẩn đoán lỗi TLS/registry theo từng lớp

### 28.1. Bước 0 — Xác định một request thực

Trước khi thay cấu hình, ghi:

~~~text
Timestamp (UTC + timezone): <ISO 8601>
Client action: docker login / docker pull / buildx push / kubelet pull
Client location: developer / CI builder / Kubernetes node pool
Registry reference: hostname[:port]/repo@digest OR tag
Host name in TLS URL: <exact-host>
Observed error: <redacted error>
HTTP status (if TLS completed): <status>
Client/tool version: <version>
Registry/LB/proxy endpoints: <approved inventory>
Correlation ID and logs: <restricted access>
~~~

Không ghi username/password, token, private keys hoặc headers `Authorization`. Nếu cần phân tích live traffic, dùng công cụ được phê duyệt và xử lý traces như dữ liệu nhạy cảm.

### 28.2. Bước 1 — DNS và TCP

Nếu hostname không resolve hoặc connection bị từ chối:

- Xác minh DNS record theo môi trường, split-horizon DNS và proxy configuration.
- Xác minh port, firewall rules, LB listeners và registry health.
- Không dùng `--insecure` để giải quyết lỗi kết nối TCP.
- Nếu nhiều endpoints, xác định IP/LB replica cụ thể khi điều tra.

Lỗi trước TLS handshake thường không thể khắc phục bằng việc thêm CA. Khi DNS bị can thiệp, việc dùng đúng SAN/CA giúp hạn chế kết nối tới một server giả không sở hữu certificate hợp lệ tương ứng.

### 28.3. Bước 2 — Certificate chain và hostname

Ví dụ quan sát server ở môi trường được phép:

~~~bash
# Nếu registry dùng port 5443 và hostname theo cert:
openssl s_client \
  -connect registry.corp.example:5443 \
  -servername registry.corp.example \
  -verify_hostname registry.corp.example \
  -verify_return_error \
  -showcerts < /dev/null
~~~

**Lưu ý:** lệnh trên dùng trust store/CA loading mặc định của OpenSSL trong môi trường chạy; nếu dùng private CA, truyền `-CAfile` được phê duyệt. Không suy rằng OpenSSL trust giống Docker, containerd hoặc BuildKit.

Kiểm tra:

1. Leaf SAN có hostname URL không?
2. Validity của leaf và intermediate?
3. Issuer chain có nối về CA thực sự được client tin?
4. Có phục vụ nhầm cert vì SNI/LB không?
5. EKU/key usage và cryptographic policy có phù hợp không?
6. Cert của endpoint auth/redirect có được xác minh riêng không?

### 28.4. Bước 3 — Kiểm tra trust trong đúng client

Nếu OpenSSL/curl pass ở máy quản trị nhưng containerd fail, hãy xem CA distribution và runtime effective configuration ở node. Nếu Docker pull pass nhưng buildx push fail, xem builder driver/CA và auth token realm. Nếu một node pool fail, xem trust bundle/clock/endpoint drift.

**Không chuyển lỗi từ một tầng sang tầng khác bằng phỏng đoán**. Một `curl --cacert` pass không là bằng chứng CRI image pull pass.

### 28.5. Bước 4 — Khi TLS pass: authentication/authorization

HTTP `401` có thể là challenge hợp lệ, hoặc báo credential sai/thiếu. Điều tra:

- Challenge `WWW-Authenticate` và realm HTTPS có đúng không.
- Token service certificate có valid không.
- Robot account/service identity còn hiệu lực không.
- Registry pull/push scopes có đúng repository/action không.
- `imagePullSecrets` đã được gắn trong namespace và có quyền cần thiết chưa.
- Có rate limiting/lockout/expired token không.

Không gửi token trong URL hoặc log debug; không sửa cấu hình CA khi lỗi thực sự là token scope.

### 28.6. Bước 5 — Khi auth pass: manifest và platform

Nếu registry trả `manifest unknown` hoặc image không hợp platform:

- Kiểm tra reference, repository spelling/case theo registry, tag/digest.
- Kiểm tra OCI index và platform child manifest.
- Kiểm tra quyền pull blob theo repository mount/redirect.
- Kiểm tra image retention, GC và tag mutation.
- Kiểm tra signature/provenance/SBOM gates nếu bị policy chặn.

Đây là các vấn đề artifact/policy, không phải mặc định TLS.

### 28.7. Cây chẩn đoán tóm tắt

~~~mermaid
flowchart TD
 START["Image push/pull không thành công"] --> NET{"DNS/TCP endpoint kết nối được?"}
 NET -->|"Không"| N["DNS/route/firewall/LB"]
 NET -->|"Có"| TLS{"TLS CA/SAN/chain/time verify được?"}
 TLS -->|"Không"| T["Sửa certificate/CA trust tại đúng client"]
 TLS -->|"Có"| AUTH{"HTTP 401/403?"}
 AUTH -->|"Có"| A["Registry identity/token/RBAC"]
 AUTH -->|"Không"| ART{"Manifest/layer/platform hợp lệ?"}
 ART -->|"Không"| M["Repository/tag/digest/OCI index/storage"]
 ART -->|"Có"| POLICY{"Admission/signature/scan policy pass?"}
 POLICY -->|"Không"| P["Artifact governance, owner & evidence"]
 POLICY -->|"Có"| OK["Xác minh pull/push và runtime result"]
~~~

Không phải lỗi nào cũng hiển thị ở đúng một nút, nhưng flow giúp tránh **phản xạ bật insecure configuration mỗi khi pull fail**.

## 29. Ứng phó sự cố nghi MITM, chứng thư bị lộ hoặc HTTP credentials

### 29.1. Phân biệt sự cố vận hành và nghi compromise

**Sự cố vận hành** có thể gồm chứng thư hết hạn, chain thiếu intermediate hoặc node pool chưa nhận CA mới. **Nghi compromise** có thể được đặt ra khi:

- Certificate issuer/fingerprint bất ngờ không thuộc issuance inventory.
- DNS/proxy route chuyển tới endpoint lạ không được phê duyệt.
- Có bằng chứng client gửi credential tới endpoint đáng ngờ hoặc HTTP không mã hóa.
- Registry access log ghi push/retag bất thường.
- Server certificate private key hoặc signing CA key có dấu hiệu bị lộ.

Không tự khẳng định attacker đã đánh cắp token chỉ từ lỗi x509. Nhưng cũng không giảm nhẹ khi có dấu hiệu server giả mạo.

### 29.2. Runbook có thứ tự

| Bước | Hành động | Evidence |
|---|---|---|
| 1. Xác nhận | Xác định endpoint/client, thời điểm, loại chứng thư, auth path | Sanitized errors, cert fingerprint, SNI/DNS |
| 2. Bảo toàn | Lưu logs từ registry, LB, proxy, CI, nodes và DNS theo policy | Timeline, tamper-evident storage |
| 3. Khoanh vùng | Dừng route/endpoint không đáng tin, chặn push/promote nếu cần | Control changes và approvals |
| 4. Bảo vệ credentials | Revoke/rotate tokens/certs/keys có khả năng lộ; giảm scopes | IAM/registry audit |
| 5. Kiểm tra artifact | Tìm pushes, tag mutations, affected digests và signatures | Registry audit, manifests, image signatures |
| 6. Phục hồi TLS | Cấp chứng thư/key mới, sửa CA distribution, LB/BuildKit/node pools | Chain/hostname probes |
| 7. Xác minh workload | Kiểm tra Kubernetes imageIDs, policy và anomalous runtime behavior | Pod/node inventory, telemetry |
| 8. Giảm tồn lưu | Xử lý caches/mirrors/artifacts liên quan và retention | Inventory/cleanup record |
| 9. Post-incident | Cập nhật controls/monitoring/ownership/rotation drills | Root cause, gap, regression tests |

Thứ tự chi tiết phụ thuộc mức độ khẩn cấp; trong tình huống có attacker active, cần phối hợp SecOps/SRE và người chịu trách nhiệm dịch vụ trước khi thay đổi hệ thống hàng loạt.

### 29.3. Vì sao rotate registry token là quan trọng?

Nếu Bearer token hoặc robot credential đã bị lộ trong một kết nối HTTP/trust-bypass, **xóa log hay đổi certificate không làm token mất hiệu lực**. Cần xác định token scope/expiration và revoke/rotate khi có khả năng sử dụng trái phép, sau đó kiểm tra những actions đã được thực hiện trong exposure window.

Nếu tài khoản có quyền `push`, ưu tiên kiểm tra digests/push events và build provenance. Không giả định registry HTTPS mới đã loại bỏ mọi image có thể đã bị thay từ trước.

### 29.4. Image đã pull trước sự cố

Khi một client từng pull từ registry không được xác minh, cần xác định **digest nào đã pull** và có thể xác minh chúng bằng signature/provenance và nguồn tin cậy độc lập hay không. Nếu không thể xác thực artifact, có thể cần quarantine/redeploy image đã được xây lại từ nguồn tin cậy.

TLS sửa xong **không tự kiểm chứng các bản image đã được kéo trước đó**.

### 29.5. CA private key bị lộ nguy hiểm hơn leaf key

Nếu root/intermediate CA key bị compromise, tác động có thể rộng hơn một registry hostname, tùy scope của CA. Xử lý thường cần PKI owner, rotation trust anchors, revocation/reissue nhiều leaf certificates, migration các clients và review hệ thống tin cậy khác. Không dùng playbook “đổi mỗi server.crt” cho một sự cố CA cấp cao.

## 30. Bài tập tổng hợp: thiết kế kiến trúc registry an toàn cho doanh nghiệp

### 30.1. Bối cảnh giả

Một tổ chức có:

- Hai CI builder pools: một dùng Docker Engine, một dùng Buildx `docker-container`.
- Registry chính có HTTPS tại `registry.corp.example` sau load balancer.
- Auth service ở `auth.corp.example`.
- Hai Kubernetes clusters và node pools `linux/amd64`, `linux/arm64`.
- Một cache/mirror ở `mirror.corp.example`.
- Image signing, SBOM scanning và registry access audit.

Nhóm muốn chuyển từ cấu hình cũ có `insecure-registries` sang TLS verified mà không gây downtime cho ứng dụng.

### 30.2. Những quyết định cần thiết

1. Cấp leaf certificates có SAN cho registry/auth/mirror và chọn PKI trust anchors.
2. Xác định registry/LB backend TLS và object storage redirect trust.
3. Phân phối CA đúng Docker rootful/rootless/Desktop, BuildKit runners và node CRI.
4. Lập lịch triển khai theo từng pool, test TLS và chuẩn bị rollback.
5. Giới hạn CI `push` credentials, node `pull` credentials và mirror capabilities.
6. Pin image digests, verify signatures/provenance và SBOM/vulnerability results.
7. Thử lỗi chứng thư sai SAN, thiếu CA, auth service 401, mirror fail, cert hết hạn.
8. Xác minh workload imageIDs không bị drift sau rollout.
9. Theo dõi expiry, trust bundle drift, unauthorized tag changes và pull failures.
10. Định nghĩa approver/risk exception/migration deadline cho legacy clients nếu chưa cập nhật được.

### 30.3. Sơ đồ kiến trúc tham khảo

~~~mermaid
flowchart TD
  PKI["Managed PKI + issuance/rotation"] --> REGCA["Trusted CA bundle vN"]
  REGCA --> D["Developer Docker Engine"]
  REGCA --> B["CI BuildKit Builders"]
  REGCA --> K["Kubernetes Node CRI"]
  D --> L["HTTPS Registry LB: registry.corp.example"]
  B --> L
  K --> L
  L --> AUTH["HTTPS Token Service"]
  L --> BACK["Registry Backend"]
  BACK --> STORE["Blob Storage"]
  K -.-> MIR["Trusted HTTPS Mirror"]
  B --> G["SBOM/CVE/secrets/signature release gate"]
  G --> DEP["Approved digest to deployment"]
  DEP --> MON["Runtime inventory + TLS/expiry monitoring"]
~~~

**Điểm cần kiểm chứng:** CA trust ở mỗi client; TLS/SAN tại LB, auth và mirror; không lạm quyền `push`; evidence đúng digest/platform và hệ thống phản ứng khi chứng thư hết hạn hoặc bị thay ngoài dự kiến.

### 30.4. Những rủi ro còn lại

Ngay cả kiến trúc TLS đúng, một build runner bị chiếm, registry admin bị lộ credential hoặc ứng dụng bị CVE vẫn tạo rủi ro. Bài nộp phải liệt kê các controls **ngoài TLS**: least privilege, secret manager, CI provenance, signature/SBOM/CVE/secret scanning, runtime seccomp/LSM và incident response.

## 31. FAQ và các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “HTTPS có biểu tượng ổ khóa nghĩa server chắc chắn đúng.” | Phải kiểm tra chain/SAN/validity theo trust store, không bypass. |
| “Bỏ xác minh TLS nhưng vẫn mã hóa nên an toàn.” | Có thể mã hóa tới endpoint giả, không bảo đảm server identity. |
| “Private registry trên VPN không cần HTTPS.” | Mạng nội bộ không tự loại MITM, cấu hình sai hoặc credential exposure. |
| “HTTP Basic Auth đã Base64 nên có thể dùng HTTP.” | Base64 không phải encryption. |
| “Một curl --cacert pass là toàn Kubernetes pass.” | Docker/containerd/BuildKit/CI có trust stores và runtime contexts riêng. |
| “imagePullSecrets giúp node tin CA private.” | Nó cung cấp credential authentication, không sửa TLS trust của runtime. |
| “Docker Engine và Buildx chắc chắn dùng chung CA.” | BuildKit docker-container/kubernetes drivers có môi trường trust riêng. |
| “Rootless Docker dùng y hệt /etc/docker/certs.d.” | Rootless có config path khác, phụ thuộc environment. |
| “Docker Desktop nên sửa /etc/docker/certs.d trong VM.” | Desktop quản lý VM; dùng host-side integration theo docs. |
| “Cứ thêm registry vào insecure-registries là hợp lý.” | Làm yếu trust policy; cần sửa CA/SAN/chain và quản trị exceptions. |
| “skip_verify chỉ bỏ qua ngày hết hạn.” | Nó có thể bỏ cả chain/hostname verification, giảm server authentication. |
| “Client nhận 401 là TLS lỗi.” | 401 là HTTP/authentication layer sau khi có response, không tự là TLS error. |
| “Chỉ cần server certificate có CN đúng.” | SAN được dùng trong hostname verification của clients hiện đại. |
| “Chứng thư DNS name phải chứa port.” | SAN xác định DNS/IP; port thuộc connection endpoint, không thuộc SAN name. |
| “Registry đã có TLS thì image chắc chắn của đúng publisher.” | Cần digest, signing/provenance và policy riêng. |
| “Digest pinning xóa nhu cầu TLS.” | TLS vẫn bảo vệ credential/metadata/server communication. |
| “Chữ ký image thay thế registry RBAC.” | Signature xác minh publisher/artifact; RBAC quyết định quyền truy cập registry. |
| “Cài CA lên laptop là xong.” | Mỗi builder, node, CI runner và auth endpoint có trust path riêng. |
| “Không cần kiểm tra redirect tới storage.” | Redirect tạo kết nối HTTPS/hostname khác cần xác minh. |
| “CA key có thể copy cho các nodes để verify.” | Clients chỉ cần public CA certificate; private signing key phải bảo vệ. |
| “Thay certificate trên một LB replica là đủ.” | Mọi serving endpoints và SNI routes cần được xác minh. |
| “Rotate CA chỉ là thay một file ở server.” | Cần client trust migration, overlap/retirement và toàn fleet validation. |
| “imagePullBackOff luôn do sai password.” | Có thể là DNS/TLS, auth, manifest, platform hoặc policy. |
| “Admission deny sẽ tự kiểm tra mọi Pod đang chạy.” | Admission chủ yếu quyết định request mới; runtime reconciliation cần riêng. |

## 32. Checklist vận hành cho đội Registry/SRE/DevSecOps

### A. PKI và chứng thư

- [ ] Registry endpoint và auth realm có HTTPS, TLS policy được phê duyệt.
- [ ] Leaf SAN khớp hostnames/IP thực sự sử dụng, không nhầm port.
- [ ] Server gửi đúng certificate chain, có EKU/key usage phù hợp.
- [ ] CA được lấy từ nguồn tin cậy và fingerprint/ownership được xác minh.
- [ ] Public CA certificates được phân phối có kiểm soát; private keys không đi vào image hoặc client trust bundles.
- [ ] Server/LB/CI/node clocks được đồng bộ; expiry có cảnh báo theo risk policy.
- [ ] Có inventory issuing CA, leaf endpoints, hostname aliases và rotation owners.
- [ ] Có quy trình renew/revoke/reissue cert và trust anchor migration.

### B. Docker/BuildKit/containerd clients

- [ ] Đã xác định Docker Engine rootful/rootless/Desktop và trust path đúng.
- [ ] Docker registry CA filenames/thư mục theo host[:port] và loại `.crt` đúng.
- [ ] Docker daemon `insecure-registries` không bật cho production theo baseline.
- [ ] Buildx builder driver/config được kiểm tra; CA được phân phối vào BuildKit daemon đúng cách.
- [ ] CI runner và auth/token service có trust riêng đã được verify.
- [ ] Containerd phiên bản và `config_path`/`hosts.toml` được xác minh ở mọi node pools.
- [ ] Không có `skip_verify=true`/HTTP mirrors không được duyệt trong effective config.
- [ ] Mirrors chỉ có capabilities cần thiết, nhất là quyền `resolve` và `push`.

### C. Registry access và supply chain

- [ ] Registry accounts/tokens có scopes tối thiểu và rotation/audit.
- [ ] HTTPS được xác minh trên registry, auth, mirror và redirects theo flow thực.
- [ ] Không gửi Basic Auth/Bearer token qua cleartext HTTP hoặc logs.
- [ ] CI push và node pull identities tách biệt theo quyền.
- [ ] Image references được pin digest khi promote/deploy.
- [ ] Có signature/provenance verification và SBOM/CVE/secret scan gắn đúng digest/platform.
- [ ] Registry tag/digest mutation, delete/GC và access events có audit.

### D. Kubernetes và runtime

- [ ] `imagePullSecrets` được dùng đúng cho authentication, không thay CA trust.
- [ ] Mọi node pools dùng runtime trust config nhất quán và được kiểm tra sau upgrade.
- [ ] ImagePullBackOff được chẩn đoán qua events, phân biệt x509 với 401/403.
- [ ] Namespace/admission chỉ cho artifacts đã được policy duyệt; scope bao gồm init/sidecar.
- [ ] Running Pod imageIDs được đối chiếu với approved manifests/platforms.
- [ ] Non-root, seccomp/LSM, capabilities, secrets và network policy vẫn được vận hành.

### E. Incident và governance

- [ ] Có owner trực cho PKI, registry, CI builders và Kubernetes node images.
- [ ] Có quy trình nghi MITM/credential exposure/certificate key compromise.
- [ ] Không tự động bật insecure config khi hệ thống đang gián đoạn.
- [ ] Có cơ chế exception có hạn và kế hoạch migration cho legacy clients.
- [ ] TLS/pull/push errors, certificate expiry và trust drift được giám sát.
- [ ] Scanner/report/packet traces được phân quyền, redacted và có retention.
- [ ] Có tabletop drill thực hành rotation và xử lý client fail theo platform.

## 33. Bài tập tình huống và câu hỏi ôn tập

### Tình huống 1 — Docker pull được, Kubernetes pull lỗi x509

**Giải thích:** daemon Docker trên developer có thể đã tin CA; containerd trên node chưa tin hoặc sai config_path/hostname/time. Kiểm tra runtime node và trust distribution, không đưa credential mới vào imagePullSecrets để sửa x509.

### Tình huống 2 — Registry certificate valid nhưng hostname sai

**Giải thích:** CA signature hợp lệ chưa đủ. URL cần dùng hostname có SAN phù hợp; hoặc cấp cert mới cho hostname được phê duyệt. Không bỏ verify.

### Tình huống 3 — Buildx push fail nhưng Docker push pass

**Giải thích:** BuildKit builder driver có trust store/registry config riêng, hoặc token realm CA chưa được trust. Xác định builder configuration, phân phối CA hợp lệ và verify.

### Tình huống 4 — /v2/ trả 401

**Giải thích:** 401 có thể là authentication challenge đúng của registry; TLS handshake có thể hoàn toàn pass. Kiểm tra WWW-Authenticate, token realm HTTPS và scopes thay vì sửa CA.

### Tình huống 5 — Chứng thư leaf mới nhưng old CA bị xóa ngay

**Giải thích:** client nào chưa trust new CA có thể fail. Cần kế hoạch overlap, phased rollout, test với mỗi client/node pool rồi retire CA cũ theo policy.

### Tình huống 6 — Chỉ dùng HTTP trong VPC

**Giải thích:** VPC không tự cung cấp server identity/TLS confidentiality trên từng hop. Với production cần HTTPS được xác minh; nếu legacy bất khả thi, phải có risk acceptance có hạn và kế hoạch migration.

### Tình huống 7 — Image được ký nhưng pull qua registry insecure

**Giải thích:** Chữ ký có thể hỗ trợ xác minh artifact identity nhưng không bảo vệ token/metadata trao đổi trên HTTP hoặc server authentication. Cần sửa transport và giữ signature verification.

### Tình huống 8 — CA file lấy qua chat không rõ nguồn

**Giải thích:** không tự cài root CA đó. Xác nhận issuer/owner và fingerprint qua PKI/config management đáng tin; nếu CA giả được tin, TLS verification vẫn có thể pass cho endpoint giả.

### Tình huống 9 — Registry HTTPS nhưng redirect blob sang HTTP

**Giải thích:** TLS ban đầu không bảo vệ chặng redirect cleartext. Review registry/storage proxy config, HTTPS và credential forwarding. Không giảm verify hoặc đưa signed URL vào log.

### Tình huống 10 — LB trả chứng thư khác nhau theo SNI

**Giải thích:** Test bằng URL hostname và SNI đúng; kiểm tra các virtual hosts và LB replicas. Kết nối bằng IP không có SNI có thể trả default cert, không tự chứng minh tất cả endpoints sai.

### Tình huống 11 — Certificate issuer hợp lệ nhưng chain thiếu intermediate

**Giải thích:** server có thể chưa phục vụ full chain. Sửa cấu hình leaf+intermediate ở LB/registry và test lại từ client sạch; không cài CA không rõ nguồn để chữa.

### Tình huống 12 — Node pool chỉ lỗi sau upgrade

**Giải thích:** node image/runtime config/CA deployment có thể thay đổi. Kiểm tra containerd version, `config_path`, certs.d và machine config rollout, không tự sửa thủ công vào node managed.

### Tình huống 13 — Client mTLS dùng một key cho mọi node

**Giải thích:** rủi ro blast radius lớn khi key bị lộ. Review identity per principal/node pool, scope, issuance, rotation và registry authorization.

### Tình huống 14 — Image tag được đổi khi scanner đã chạy

**Giải thích:** TLS tốt nhưng tag mutable vẫn có thể đổi. Ghi output digest, signature/provenance và release policy; deploy digest đã được phê duyệt.

### Tình huống 15 — Registry key bị nghi lộ

**Giải thích:** kích hoạt incident runbook, rotate/reissue key/cert và kiểm tra endpoint/credential exposure; đánh giá logs/push/digest integrity và affected clients. Không chỉ restart container.

### Câu hỏi nhanh

1. TLS có tự quét CVE cho image không? **Không.**
2. SAN DNS name có chứa `:5443` không? **Không.**
3. Client cần CA private key để verify server không? **Không.**
4. `curl --cacert` pass có bảo đảm BuildKit cũng trust CA không? **Không.**
5. HTTP 401 có nghĩa chứng thư server sai không? **Không.**
6. Kubernetes imagePullSecrets giải quyết gì? **Registry authentication credentials**, không phải CA trust.
7. Khi certificate hết hạn nên bật `skip_verify` không? **Không; renew/rotate và phân phối trust đúng.**
8. Registry mirror có nên tự được quyền `push` nếu chỉ dùng pull cache không? **Không.**
9. Một image digest có tự chứng minh publisher đáng tin không? **Không; dùng signature/provenance trust policy.**
10. HTTPS với verify disabled có đủ server authentication không? **Không.**
11. Rootless Docker có chắc đọc `/etc/docker/certs.d` không? **Không; xác định trust path đúng mode.**
12. Một Pod đang chạy có tự bị xóa khi admission policy đổi không? **Không mặc định.**

## 34. Rubric đánh giá năng lực

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Threat model | Nêu đúng endpoint/trust boundaries và rủi ro MITM | Chỉ nói “có ổ khóa” |
| CA/chain | Phân biệt root, intermediate, leaf và private key | Đưa CA private key cho clients |
| SAN/hostname | Xác minh DNS/IP và SNI, không cho port vào SAN | Chỉ nhìn CN hoặc bỏ hostname check |
| HTTPS probe | Phân biệt TLS verify pass với HTTP 401 | Xem 401 là chứng thư lỗi |
| Docker trust | Chọn đúng rootful/rootless/Desktop/client mode | Cài CA vào chỗ không được daemon sử dụng |
| BuildKit trust | Kiểm tra đúng builder driver và token realm | Coi Docker daemon trust là đủ |
| Kubernetes trust | Phân biệt node CRI CA với imagePullSecrets | Dùng Secret sai mục đích cho lỗi x509 |
| Unsafe config | Nhận diện HTTP/insecure/skip_verify và rủi ro | Bật flags để né lỗi production |
| Artifact trust | Kết hợp digest/signatures/SBOM/CVE gates | Coi TLS là bằng chứng image không độc hại |
| Cert lifecycle | Có rotation, overlap, expiry và fleet checks | Thay một leaf mà bỏ quên clients |
| Incident readiness | Biết credential rotation, artifact verification và audit | Chỉ restart registry |
| Lab safety | Dùng localhost/private lab CA, không dùng production secrets | Push unauthenticated registry public hoặc publish key |

Người học không cần thật sự cài CA vào Kubernetes production để đạt rubric. Bài làm cần chứng minh **hiểu rõ client nào kiểm tra chứng thư, trust store nào có hiệu lực và điều kiện nào khiến giao tiếp đáng tin**.

## 35. Tài liệu tham khảo

Cấu hình registry/TLS thay đổi theo Docker Engine, BuildKit, containerd và bản phân phối Kubernetes. Khi triển khai hãy **đối chiếu phiên bản đang sử dụng** thay vì áp dụng mù quáng một snippet:

1. [Docker — Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/) — trust CA paths và phân biệt `.crt` với client certificate.
2. [Docker — Docker daemon insecure registries](https://docs.docker.com/reference/cli/dockerd/#insecure-registries) — hành vi và rủi ro khi registry bị coi là insecure.
3. [Docker — Configure BuildKit](https://docs.docker.com/build/buildkit/configure/) — registry mirrors, certificate CA và Buildx builder configuration.
4. [Docker — buildkitd.toml configuration](https://docs.docker.com/build/buildkit/toml-configuration/) — registry CA và các tùy chọn cấu hình, cần tránh `http/insecure` trong production.
5. [containerd — Registry hosts configuration](https://github.com/containerd/containerd/blob/main/docs/hosts.md) — `hosts.toml`, `config_path`, `ca`, `skip_verify` và capabilities.
6. [containerd — CRI configuration](https://containerd.io/docs/main/cri/config/) — versioned CRI plugin registry configuration.
7. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry API và `/v2/`.
8. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layers và digests.
9. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references/digests và image pulls.
10. [Kubernetes — Pull image from private registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — `imagePullSecrets` và authentication.
11. [Kubernetes — Certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/) — vận hành PKI trong cluster theo phạm vi hỗ trợ.
12. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — thực thi admission policies trong luồng API.
13. [Kubernetes — NetworkPolicies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network controls bổ sung, không thay TLS authentication.
14. [RFC 5280 — X.509 PKI certificate profile](https://www.rfc-editor.org/rfc/rfc5280) — certificate paths và constraints.
15. [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — xác minh DNS/IP service identity bằng SAN; thay thế RFC 6125.
16. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake và bảo vệ kết nối.
17. [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — thực hành TLS phiên bản/cipher/PKI.
18. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — bảo vệ image và runtime.
19. [Sigstore Cosign documentation](https://docs.sigstore.dev/cosign/) — artifact signature verification và identity trust.
20. [OpenSSF SLSA](https://slsa.dev/) — build provenance và software supply-chain integrity.
21. [Anchore Syft](https://github.com/anchore/syft) và [Grype](https://github.com/anchore/grype) — SBOM và vulnerability scanner complement.
22. [OpenSSL s_client](https://docs.openssl.org/master/man1/openssl-s_client/) — inspect TLS handshake/certificates theo phiên bản.
23. [curl certificate verification](https://curl.se/docs/sslcerts.html) — CA bundles, hostname verification và `--cacert`.

## 36. Tổng kết: HTTPS đúng là điều kiện cần, không phải toàn bộ bài toán

Một registry bảo mật không chỉ cần một chứng thư bất kỳ ở endpoint. Hệ thống phải **cấp đúng certificate, xây đúng chain, xác minh SAN và thời hạn, phân phối CA tới đúng client, bảo vệ credentials, kiểm soát quyền và chứng minh artifact được nhận là artifact đã được duyệt**.

Sáu nguyên tắc cần ghi nhớ:

1. **Không đánh đồng mã hóa với danh tính.** HTTPS mà bỏ certificate verification có thể tạo kênh mã hóa tới server giả, không cung cấp server authentication cần thiết.
2. **Sửa root cause thay vì bật insecure.** Unknown CA/SAN mismatch/chain thiếu phải được giải quyết bằng PKI và trust configuration chuẩn, không bằng `skip_verify`, `http` hoặc `insecure-registries`.
3. **Cấu hình đúng từng client.** Docker Engine rootful/rootless/Desktop, BuildKit builder, containerd/CRI nodes, CI runners và auth token endpoints có thể dùng trust paths khác nhau.
4. **Quản trị mọi network hop.** LB/reverse proxy, registry backend, object storage redirects và mirrors cần được đánh giá theo trust boundaries và chính sách TLS.
5. **Kết hợp supply-chain controls.** TLS bảo vệ kênh; digest, signatures/provenance, SBOM, CVE/secret scanning và admission bảo vệ các thuộc tính khác của artifact.
6. **Luyện tập rotation và incident response.** Monitor cert expiry/trust drift, có playbook khi key/credential bị lộ, đối chiếu digests và workload imageIDs trước khi xác nhận hệ thống đã phục hồi.

Trong **DEVSECOPS_CONTAINER_SECURITY**, đầu ra thực sự của bài học là năng lực trả lời bằng bằng chứng: **“Client nào đang trao đổi với registry nào, đã xác minh server qua CA/SAN nào, credentials được bảo vệ ra sao, image digest được tin vì lý do gì, và điều gì xảy ra nếu chứng thư hết hạn hoặc đường phân phối bị can thiệp?”**



