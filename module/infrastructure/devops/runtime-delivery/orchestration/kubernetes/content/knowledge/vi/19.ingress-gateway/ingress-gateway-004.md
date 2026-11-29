# TLS termination, Secret chứng chỉ và trách nhiệm gia hạn

> **Chương:** Ingress và Gateway  
> **Bối cảnh:** Kubernetes cho phép đưa HTTP/HTTPS từ client ngoài cụm tới các Service và Pod bằng những bộ điều khiển như **Ingress controller** hoặc **Gateway API controller**. Khi mở HTTPS, không chỉ cần một rule định tuyến: hệ thống phải có chứng chỉ hợp lệ cho hostname, khóa riêng được bảo vệ, một điểm **TLS termination** đúng thiết kế và một quy trình **cấp phát, gia hạn, thay thế, giám sát** chứng chỉ. Đặt `secretName` vào YAML không tự phát hành hay gia hạn chứng chỉ; Service chạy bình thường không có nghĩa HTTPS từ Internet đã an toàn. Bài này đi từ handshake TLS, các ranh giới trust, cấu hình Ingress/Gateway đến vận hành chứng chỉ production.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả TLS handshake, **SNI**, **SAN**, certificate chain, private key và xác minh tên miền, thời hạn, CA.
2. Phân biệt **TLS termination tại cloud load balancer**, **tại Ingress/Gateway**, **TLS passthrough** và **TLS re-encryption tới backend**; biết vì sao chỉ mã hóa client → edge chưa phải TLS end-to-end.
3. Tạo và nhận diện Secret `type: kubernetes.io/tls` với hai key `tls.crt`, `tls.key`, hiểu namespace scope, chain order, certificate/key matching và bảo vệ private key.
4. Viết Ingress `networking.k8s.io/v1` có `spec.tls.hosts`, `secretName`, `rules.host`, `ingressClassName`, backend Service đúng cổng.
5. Viết Gateway API `gateway.networking.k8s.io/v1` có HTTPS listener, `tls.certificateRefs` trỏ Secret và `HTTPRoute` gắn Gateway; phân biệt ownership của Gateway, Route và GatewayClass.
6. Thực hành với một ứng dụng HTTP nhỏ, chứng chỉ tự ký **chỉ dành cho lab**, kiểm tra TLS qua hostname/SNI mà không tắt xác minh chứng chỉ.
7. Phân biệt **Secret đã đổi**, **controller đã nạp certificate mới**, **load balancer thực sự đang phục vụ certificate mới** và **client đã tin chain mới**.
8. Giải thích vòng đời **ACME HTTP-01/DNS-01**, `cert-manager`, `Issuer/ClusterIssuer`, `Certificate`, `CertificateRequest`, `Order/Challenge` khi được cài đặt.
9. Thiết kế quy trình gia hạn tự động, cảnh báo hết hạn, dự phòng lỗi DNS/CA, thay key, thu hồi/xử lý rò rỉ và rollback có kiểm soát.
10. Xây runbook điều tra HTTPS lỗi do hostname, chain, expired certificate, Secret sai namespace, controller không watch, Gateway references, DNS, ingress address, upstream TLS hay Service endpoints.

---

## 1. TLS bảo vệ điều gì trong luồng HTTP vào Kubernetes?

TLS (*Transport Layer Security*) cung cấp lớp bảo vệ giữa **hai đầu kết nối TLS**:

- **Xác thực máy chủ:** Client kiểm tra máy chủ trình được chứng chỉ phù hợp với tên miền và được một trust anchor tin cậy chấp nhận.
- **Mã hóa trên đường truyền:** Nội dung application payload sau khi kết nối được thiết lập được bảo vệ khỏi người quan sát trên đoạn đường có TLS.
- **Toàn vẹn dữ liệu:** TLS phát hiện một số dạng thay đổi trái phép trên đường truyền.

Khi truy cập:

```text
https://app.example.test/
```

client thường xác minh rằng chứng chỉ server có SAN bao gồm `app.example.test`, thời hạn hợp lệ, chain tới CA đáng tin và các điều kiện bảo mật của client được thỏa.

**Điểm quyết định:** TLS chỉ bảo vệ **đoạn kết nối mà nó kết thúc**. Nếu TLS kết thúc tại ingress proxy và proxy gửi HTTP plaintext tới Pod, đường từ ingress tới Pod **không được TLS bảo vệ** bởi kết nối HTTPS ban đầu. Có thể đó là thiết kế hợp lệ trong một vùng mạng đáng tin cậy, nhưng không nên gọi là “mã hóa end-to-end”.

### 1.1. Mô hình từ client tới Pod

```mermaid
flowchart LR
    U["Browser / API client"] -->|"HTTPS: TLS session A"| LB["External LB / ingress edge"]
    LB -->|"HTTP hoặc HTTPS: session B"| GW["Ingress/Gateway proxy nếu khác lớp"]
    GW -->|"HTTP hoặc HTTPS: session C"| S["Service backend"]
    S --> P1["Pod A"]
    S --> P2["Pod B"]
```

Trong sơ đồ này, `Service` là lớp tìm/backend routing logic, không nhất thiết tạo một TLS session riêng. Đường thực tế phụ thuộc nơi listener và proxy đặt, có cloud LB terminate trước hay chỉ forward TCP.

Một luồng đơn giản hơn có thể là:

```text
Client --HTTPS--> Ingress controller --HTTP--> Service → Pod
```

Hoặc:

```text
Client --HTTPS--> Gateway --HTTPS mới--> Service → Pod
```

Hoặc:

```text
Client --TLS nguyên vẹn qua TCP proxy--> Backend Pod tự terminate TLS
```

**Đừng trộn tên “Ingress”, “Gateway” với vị trí termination.** Hai API này mô tả/cấu hình đường traffic; vị trí thực tế phụ thuộc controller và hạ tầng.

### 1.2. HTTPS không thay Authorization

Ngay cả khi certificate hợp lệ:

- TLS server certificate **không** thay OAuth/OIDC, JWT, session auth hay application authorization.
- Ingress/Gateway **không mặc định** tạo NetworkPolicy hoặc bảo vệ mọi Pod khỏi kết nối trực tiếp.
- Secret chứa private key phải được kiểm soát bằng RBAC và chính sách bảo mật.
- TLS không chứng minh backend làm đúng nghiệp vụ hoặc input đã được validate.
- TLS không tự chống hết hạn certificate hay DNS sai.

Với production, HTTPS chỉ là **một lớp** trong mô hình security cùng DNS, WAF, RBAC, Secret management, app auth, logging và observability.

---

## 2. Chứng chỉ TLS: certificate, public key, private key và CA

Một certificate X.509 có các thông tin như:

| Thành phần | Ý nghĩa |
| --- | --- |
| **Subject / SAN** | Danh tính tên miền mà certificate cho phép xác thực |
| **Public key** | Khóa công khai gắn với certificate |
| **Issuer** | CA hoặc thực thể phát hành certificate |
| **notBefore / notAfter** | Khoảng thời gian hợp lệ |
| **Key usage / Extended Key Usage** | Mục đích dùng khóa/certificate như server authentication |
| **Signature** | Chữ ký của issuer trên nội dung certificate |
| **Serial number** | Định danh certificate do CA cấp |
| **Certificate chain** | Leaf certificate cùng intermediate certificates cần thiết để client dựng trust path |

Private key **không được công bố cho client**. TLS endpoint có quyền dùng private key chứng minh quyền kiểm soát khóa tương ứng với public key trong certificate.

### 2.1. Chứng chỉ leaf và certificate chain

Sơ đồ tin cậy:

```mermaid
flowchart TD
    ROOT["Root CA: trust anchor đã có ở client"] --> INT["Intermediate CA certificate"]
    INT --> LEAF["Leaf certificate: SAN app.example.test"]
    LEAF --> END["TLS server trình leaf + intermediate chain"]
    CLIENT["Client"] --> VERIFY["Verify hostname, validity, chain, policy"]
    END --> VERIFY
    ROOT --> VERIFY
```

Server thường trình **leaf certificate trước**, tiếp theo là intermediate certificates thích hợp. Root CA thường đã có ở trust store của client và không cần đưa vào chain được server gửi.

**Thiếu intermediate** có thể khiến một số client báo `unable to get local issuer certificate` dù leaf certificate đúng hostname và còn hạn.

### 2.2. SAN quan trọng hơn Common Name

Trong HTTPS hiện đại, client kiểm tra **Subject Alternative Name (SAN)**. Chỉ đặt CN trong Subject mà không có SAN có thể khiến browser/client không chấp nhận.

Ví dụ certificate cho:

```text
DNS:app.example.test
DNS:api.example.test
```

không tự hợp lệ cho:

```text
admin.example.test
```

Trường hợp wildcard:

```text
*.example.com
```

thường áp dụng cho một cấp subdomain như `api.example.com`, không tự phủ `example.com` hoặc `a.b.example.com`. Phải kiểm tra certificate SAN thực tế và quy tắc hostname matching của client.

### 2.3. DNS đúng chưa chắc TLS đúng

DNS `app.example.test` có thể trỏ đúng IP của ingress, Service và Pod đều Ready, nhưng certificate phục vụ lại cho `api.example.test`, khi đó client vẫn **phải từ chối** TLS verification.

Ngược lại, certificate hợp lệ cho domain không có nghĩa DNS trỏ đúng endpoint hay firewall đã mở port 443.

Hãy điều tra **DNS → reachability → TLS handshake/certificate → HTTP routing → backend** theo từng lớp, không kết luận từ một `curl` timeout rằng certificate sai.

---

## 3. SNI, Host header và cơ chế chọn certificate

### 3.1. SNI trong TLS ClientHello

**Server Name Indication (SNI)** cho phép client thông báo tên server mong muốn ngay trong giai đoạn bắt đầu TLS, trước khi HTTP request được gửi.

Ví dụ:

```text
SNI = app.example.test
```

Một ingress proxy phục vụ nhiều domain trên cùng IP:443 có thể dùng SNI để chọn certificate thích hợp:

```text
IP:443
  ├── app.example.test → certificate A
  ├── api.example.test → certificate B
  └── admin.example.test → certificate C
```

Nếu client bỏ SNI, gửi SNI không khớp hoặc controller chưa có certificate phù hợp, proxy có thể gửi **default certificate** hoặc từ chối kết nối theo cấu hình.

### 3.2. Host header khác SNI

Thứ tự khái niệm:

```text
TCP connect
  ↓
TLS ClientHello + SNI
  ↓
Certificate selection và handshake
  ↓
HTTP request có Host/:authority
  ↓
Ingress/Gateway host/path routing
```

SNI dùng ở bước TLS; `Host` (HTTP/1.1) hoặc `:authority` (HTTP/2) nằm bên trong nội dung HTTP đã được giải mã ở điểm TLS termination.

Đổi `Host` header trong một HTTP request **không sửa SNI sai** của kết nối TLS đã thiết lập. Để test domain ở một IP cụ thể, dùng `curl --resolve` hoặc `--connect-to` có chủ đích, không chỉ thêm `-H 'Host: ...'`.

### 3.3. `curl --resolve` giữ đúng danh tính hostname

Ví dụ sau giả định ingress có địa chỉ IPv4 có thể truy cập, thay `REACHABLE_INGRESS_IP` bằng IP thật:

```bash
curl --resolve app.example.test:443:REACHABLE_INGRESS_IP \
  https://app.example.test/
```

`curl` vẫn dùng `app.example.test` làm tên URL để xác minh hostname và gửi SNI, nhưng đi tới IP do người dùng chỉ định. Không dùng ví dụ này với một IP placeholder nguyên văn.

Nếu certificate tự ký của lab, cần cung cấp trust anchor bằng `--cacert` thay vì tắt xác minh bằng `-k`. Chúng ta sẽ thực hành phần này.

---

## 4. Bốn kiểu xử lý TLS thường gặp

### 4.1. Termination tại Ingress controller/Gateway

```text
Client --TLS--> Ingress/Gateway controller
                 |
                 | giải mã HTTP, route theo host/path
                 v
               Service → Pod qua HTTP
```

Ưu điểm:

- Proxy thấy HTTP host/path/headers nên áp dụng L7 routing.
- Dễ dùng một bộ policy HTTPS, redirects, timeout và quan sát traffic.
- Ứng dụng backend có thể đơn giản, chỉ nhận HTTP nội bộ.

Lưu ý:

- Đoạn proxy → Pod có thể là **plaintext**.
- Private key được xử lý tại proxy/controller runtime.
- Cần kiểm tra khả năng reload Secret, chứng chỉ được chọn và default certificate.
- Không được mặc định mọi request ngoài cluster đều vào đúng controller; còn DNS, external LB, firewall, Route/Gateway rules.

### 4.2. Termination tại cloud LoadBalancer trước ingress

```text
Client --TLS--> Cloud LB
                 |
                 | HTTP đã giải mã
                 v
               Ingress / Service → Pod
```

Lúc này certificate có thể được quản lý trong **certificate store của cloud**, không phải Secret Kubernetes. Một Ingress TLS Secret trong cluster có thể **không** là certificate mà client Internet nhìn thấy nếu LB đã terminate từ trước.

Một số cấu hình có **hai lần TLS**:

```text
Client --TLS A--> Cloud LB --TLS B--> Ingress/Gateway --HTTP--> Pod
```

Mỗi session có certificate, hostname verification và owner riêng. Không thể suy từ certificate của Ingress rằng certificate của cloud LB đã gia hạn thành công.

### 4.3. TLS re-encryption tới backend

```text
Client --TLS A--> Gateway
                    |
                    | Terminate và route
                    |
                    └--TLS B--> Backend Service/Pod
```

Điều này tạo **hai TLS sessions độc lập**. Gateway/proxy trở thành một trusted endpoint có khả năng đọc HTTP plaintext giữa hai phiên mã hóa.

Cần cấu hình:

- Backend protocol HTTPS.
- ServerName/SNI cho upstream phù hợp.
- Trust roots/certificate validation cho backend.
- Port và health check đúng.
- Chính sách client authentication/mTLS nếu cần.

**Chỉ bật HTTPS ở backend mà bỏ xác minh certificate không đạt cùng mức bảo vệ danh tính backend.** Backend TLS của Ingress có thể do annotations riêng controller; trong Gateway API có các chính sách như `BackendTLSPolicy` ở những phiên bản/implementation hỗ trợ.

### 4.4. TLS passthrough

```text
Client --TLS end-to-end--> Backend Pod
         TCP/L4 proxy
```

L4 proxy không terminate TLS, backend sở hữu certificate/private key và trực tiếp xác minh client nếu cần.

Hệ quả:

- Gateway/proxy không thể đọc HTTP path/headers của kết nối chưa giải mã để làm L7 path routing.
- Có thể route theo SNI hoặc thông tin L4 tùy API/controller.
- Lifecycle của certificate backend do owner backend/secret deployment đảm nhận.
- Khả năng quan sát HTTP, WAF và L7 policy ở edge bị giới hạn.

**Không giả định Ingress API chuẩn hỗ trợ passthrough chỉ bằng `spec.tls`:** `spec.tls` mô tả termination thông thường; passthrough là tính năng controller-specific hoặc mô hình Gateway API với protocol/Route tương ứng và yêu cầu hỗ trợ cụ thể.

### 4.5. Bảng lựa chọn

| Kiểu | Ai sở hữu leaf private key? | Proxy nhìn thấy HTTP? | Đoạn proxy → backend |
| --- | --- | --- | --- |
| Ingress/Gateway terminate | Ingress/Gateway hoặc Secret liên quan | Có | HTTP hoặc được re-encrypt nếu cấu hình |
| Cloud LB terminate | Cloud cert manager/LB | LB nhìn thấy, lớp sau tùy topology | Có thể HTTP/TLS mới |
| TLS re-encryption | Edge và backend có key/certificate riêng | Edge có | HTTPS session thứ hai |
| TLS passthrough | Backend/ứng dụng | Không tại L4 proxy | TLS nguyên vẹn |
| mTLS tại edge | Edge có server key; client có client credential | Có sau khi xác thực | Tùy kiến trúc |

Nếu yêu cầu compliance nói “encrypt in transit tới Pod”, cần chỉ rõ **đoạn mạng nào** bắt buộc TLS, chứ không chỉ đánh dấu checkbox HTTPS ở browser.

---

## 5. Secret `kubernetes.io/tls` lưu gì?

Ví dụ một TLS Secret tại namespace `tls-edge-lab`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-tls
  namespace: tls-edge-lab
type: kubernetes.io/tls
data:
  tls.crt: <BASE64_OF_PEM_CERTIFICATE_CHAIN>
  tls.key: <BASE64_OF_PEM_PRIVATE_KEY>
```

Đây là **mẫu cấu trúc**, hai giá trị placeholder không phải Base64 thực và không được apply nguyên văn.

### 5.1. Hai key chuẩn

| Key | Nội dung | Lưu ý |
| --- | --- | --- |
| `tls.crt` | PEM leaf certificate và khi cần các intermediate certificates | Đặt leaf trước, intermediate phía sau theo hướng dẫn controller |
| `tls.key` | PEM private key tương ứng với leaf certificate | Phải được giữ bí mật, giới hạn quyền đọc |

Secret `type: kubernetes.io/tls` giúp công cụ và controller nhận diện cặp chứng chỉ/key. **API chấp nhận Secret không đồng nghĩa mọi validation X.509, SAN, key match, chain trust và expiration đã đạt**. Các controller có thể có mức kiểm tra sâu hơn, dẫn tới status hoặc log lỗi sau khi Secret đã được tạo.

### 5.2. Base64 không phải encryption

Trong manifest/API, trường `data` dùng Base64 để biểu diễn bytes. Một principal có quyền đọc Secret vẫn có thể giải mã Base64 và lấy private key.

Điều đó có nghĩa:

- **Không commit** `tls.key` hoặc Secret YAML chứa `data.tls.key` thật lên repository công khai.
- Hạn chế quyền `get/list/watch secrets`, đặc biệt trong namespace chứa certificate private keys.
- Bảo vệ etcd/backups, cấu hình **encryption at rest** theo policy của cluster khi cần.
- Không in Secret YAML vào CI logs, ticket hoặc nhóm chat.
- Không gửi private key cho công cụ chẩn đoán bên thứ ba.

### 5.3. `stringData` có dùng cho certificate không?

Secret API có `stringData` để nhận nội dung plaintext, nhưng đưa private key thẳng vào manifest `stringData` dễ khiến nó bị lưu trong lịch sử Git, log hay review. Hơn nữa `stringData` có những lưu ý với server-side apply. Với vận hành production, ưu tiên cơ chế cấp phát chứng chỉ/Secret chuyên dụng như cert-manager, external secret operator hoặc secret management được phê duyệt.

### 5.4. Secret là namespaced resource

Với Ingress chuẩn:

```yaml
metadata:
  namespace: tls-edge-lab
spec:
  tls:
    - secretName: demo-tls
```

`demo-tls` phải được controller tìm trong **namespace của Ingress**, theo semantics Ingress. Không có cú pháp `other-namespace/demo-tls` hợp lệ cho `Ingress.spec.tls[].secretName`.

Gateway API có cơ chế `certificateRefs` với quy tắc namespace/reference riêng, nhưng cũng không được mặc định một namespace có quyền đọc private key của namespace khác; còn phụ thuộc support và `ReferenceGrant`/policy khi dùng cross-namespace reference.

### 5.5. Secret được dùng ở controller, không phải được mount vào Pod backend theo mặc định

Trong mô hình termination ở ingress, controller cần đọc TLS Secret để cấu hình certificate. Backend Pod nhận HTTP có thể **không cần** Secret này.

Không tự mount private key vào mọi backend Pod “cho chắc”. Mỗi bản sao key làm tăng số nơi credential có thể bị lộ, trong khi termination có thể chỉ cần key ở controller/edge.

### 5.6. Khi thay Secret có cần restart Pod ứng dụng không?

Không có câu trả lời chung:

- **Backend Pod** nếu chỉ nhận HTTP thì không cần restart để nạp certificate của ingress.
- **Ingress/Gateway controller** thường watch Secret và cập nhật cấu hình TLS, nhưng reload behavior và độ trễ do implementation quyết định.
- **Cloud LB** có thể dùng certificate ở cloud store, không tự xem Secret của cluster.
- **Ứng dụng terminate TLS trực tiếp** có thể cần file reload, signal hoặc Pod replacement tùy runtime.

Vì thế, sau khi thay Secret cần **kiểm tra certificate thực đang được phục vụ trên cổng HTTPS**. Một dòng `secret/demo-tls configured` chưa phải bằng chứng hoàn tất rotation.

---

## 6. Xác minh certificate và private key trước khi đưa vào cluster

### 6.1. Đọc certificate không tiết lộ private key

Trên máy có OpenSSL và file PEM hợp lệ:

```bash
openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -serial

openssl x509 -in tls.crt -noout -ext subjectAltName
```

Những trường quan trọng:

- `notBefore`: chưa tới thời điểm hiệu lực thì client có thể từ chối.
- `notAfter`: hết hạn thì HTTPS validation thất bại.
- SAN: phải phủ chính xác hostname client truy cập.
- Issuer và chain: phải có trust path phù hợp.
- Serial/fingerprint: hữu ích để xác minh **đúng phiên bản chứng chỉ** được controller phục vụ.

### 6.2. Kiểm tra private key có tương ứng với leaf certificate

Không cần in private key ra terminal. So hash của **public key** lấy từ certificate và public key dẫn xuất từ private key:

```bash
openssl x509 -in tls.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in tls.key -pubout -outform DER \
  | openssl dgst -sha256
```

Hai digest cần giống nhau. Nếu private key có passphrase, lệnh đọc key có thể yêu cầu tương tác; nhiều ingress controllers yêu cầu key có định dạng/khả năng nạp phù hợp, nên không tự assume key mã hóa bằng passphrase sẽ dùng được.

**Không** dùng cùng một cặp key trên nhiều môi trường mà không có lý do bảo mật và quy trình quản lý riêng. Ưu tiên private key riêng theo service/environment khi khả thi.

### 6.3. Certificate chain đúng thứ tự

File thường dùng cho Secret:

```text
-----BEGIN CERTIFICATE-----
...leaf certificate...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...intermediate CA...
-----END CERTIFICATE-----
```

Thứ tự leaf trước, intermediate sau. Cần tuân thủ hướng dẫn của CA và controller; certificate root thường không đưa vào file chain server gửi.

Lỗi chain có thể tạo tình huống: Chrome trên một máy vẫn vào được nhờ cached intermediate nhưng một HTTP client trong container bị lỗi trust. Kiểm tra từ **nhiều client/trust stores** nếu hệ thống phục vụ nhiều loại client.

### 6.4. Đọc fingerprint để đối chiếu certificate trước/sau rollout

```bash
openssl x509 -in tls.crt -noout -fingerprint -sha256
```

Sau khi update Secret, dùng `openssl s_client` tới endpoint công khai để lấy certificate leaf và so fingerprint, tránh nhầm “file trên máy là mới” với “proxy đang phục vụ mới”.

Không dùng serial một mình để suy luận trust status; một certificate có thể có serial mới nhưng SAN/chain vẫn sai.

---

## 7. Ingress `networking.k8s.io/v1` cấu hình HTTPS ra sao?

Một Ingress với rule host/path và TLS:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-edge
  namespace: tls-edge-lab
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.example.test
      secretName: demo-tls
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
```

**Điều cần phân tích:**

- `ingressClassName: nginx` chọn IngressClass có tên `nginx`. Tên thật tùy cluster; không được mặc định controller nào cũng đặt như vậy.
- `tls.hosts` là hostname cần sử dụng certificate tương ứng.
- `tls.secretName` là TLS Secret trong namespace `tls-edge-lab`.
- `rules.host` là host để định tuyến HTTP sau termination.
- `pathType: Prefix` và `/` cho phép định tuyến đường dẫn.
- Backend là **Service tên `demo-web`, port 80**, không phải Pod IP hay containerPort do client gọi trực tiếp.

### 7.1. Ingress là API object, không phải proxy tự chạy

Tạo Ingress không tự sinh:

- Ingress controller.
- IP LoadBalancer công khai.
- Bản ghi DNS.
- TLS certificate hợp lệ.
- Firewall rule cho port 443.
- Service backend và các Pod Ready.

Phải có controller hỗ trợ IngressClass đã chọn, có quyền đọc các resource cần thiết và được nối với hạ tầng public/private edge.

### 7.2. Hostname của TLS và hostname của routing

Nên thiết kế:

```text
Client URL:      https://app.example.test
TLS SNI:         app.example.test
Certificate SAN: app.example.test
Ingress tls.host:app.example.test
Ingress rule.host: app.example.test
DNS record:      trỏ tới ingress endpoint
```

Nếu certificate SAN đúng nhưng `rules.host` khác, TLS handshake có thể thành công mà HTTP request lại nhận 404/default backend.

Nếu `rules.host` đúng nhưng TLS Secret chứa certificate sai SAN, HTTP routing có thể đúng trong nội bộ controller nhưng client HTTPS đáng tin cậy sẽ từ chối từ **trước** khi nhận HTTP response.

### 7.3. `spec.tls` có tự bật redirect HTTP → HTTPS không?

**Không phải một hợp đồng chung của Ingress API.** HTTP-to-HTTPS redirect phụ thuộc controller defaults, annotations hoặc policy được cấu hình.

Không coi một annotation của ingress-nginx là tiêu chuẩn phổ quát cho mọi Ingress controller. Nếu yêu cầu toàn bộ public HTTP phải redirect HTTPS:

1. Kiểm tra cách controller triển khai redirect.
2. Xem exception cần thiết cho ACME HTTP-01 challenge.
3. Test `http://` trả mã redirect/Location đúng.
4. Test `https://` có certificate hợp lệ và backend thành công.
5. Đánh giá HSTS riêng, tránh bật quá sớm gây khó rollback.

### 7.4. `kubectl get ingress ADDRESS` có phải điểm chứng minh TLS không?

Không. Cột `ADDRESS` phản ánh thông tin endpoint do controller cập nhật, có thể rỗng khi LB đang provision hoặc provider không ghi status. Dù có IP, nó **không chứng minh** certificate đúng.

Khi troubleshooting, phải kiểm tra cả:

```bash
kubectl -n tls-edge-lab get ingress demo-edge -o wide
kubectl -n tls-edge-lab describe ingress demo-edge
kubectl -n tls-edge-lab get secret demo-tls
```

và kết nối HTTPS thực đến địa chỉ được DNS hoặc edge công bố.

---

## 8. Controller, IngressClass và external LoadBalancer

### 8.1. Một cluster có thể có nhiều ingress controllers

Ví dụ:

```text
IngressClass public-web   → controller công khai
IngressClass private-web  → controller nội bộ
```

Cùng một rule host, Secret và Service có thể được xử lý khác nhau tùy controller implementation, class parameters, cloud LB type hoặc network policies.

Kiểm tra class:

```bash
kubectl get ingressclasses
kubectl describe ingressclass TEN_CLASS
```

Không nên chọn IngressClass bằng cách đoán `nginx`, `traefik` hay `alb`. Hãy xác minh tên, controller identifier và chính sách được platform team hỗ trợ.

### 8.2. Cloud load balancer có thể làm TLS termination ở lớp khác

Nếu cloud LB sở hữu certificate, Secret trong cluster có thể không phải nguồn cấu hình certificate bên ngoài. Có các mô hình:

| Kiến trúc | Certificate mà Internet client thấy | Nơi gia hạn |
| --- | --- | --- |
| L4 LB forward TCP:443 đến ingress TLS proxy | Ingress controller Secret/cert store | Kubernetes/cert-manager/owner ingress |
| L7 cloud LB terminate TLS | Cloud LB certificate | Cloud certificate manager hoặc cloud operator |
| Cloud LB terminate rồi TLS lại vào ingress | Certificate cloud LB ở edge | Cloud LB **và** certificate ingress (hai vòng) |
| Gateway controller provision managed LB | Tùy GatewayClass implementation | Có thể Secret hoặc provider certificate store |
| TLS passthrough tới application | Certificate tại application backend | App/backend certificate lifecycle |

**Điểm quan trọng cho ownership:** Phải vẽ sơ đồ traffic thực và chỉ rõ **chứng chỉ nào được client xác minh**. Nếu đánh dấu “cert-manager Ready” trong cluster nhưng certificate mà cloud LB phục vụ đã hết hạn, người dùng ngoài vẫn gặp lỗi.

### 8.3. Quyền đọc TLS Secrets

Một controller cần có quyền truy cập certificate Secret theo mô hình đã triển khai. Không cấp quyền `list/watch secrets` toàn cluster cho bất kỳ ứng dụng nào chỉ vì muốn “dùng HTTPS”.

Phân biệt:

- ServiceAccount/RBAC của ingress controller.
- Quyền của đội ứng dụng tạo/chỉnh Secret trong namespace.
- Quyền của cert-manager cập nhật Secret do Certificate quản lý.
- Cloud IAM nếu certificate nằm ngoài cluster.

Kiểm tra log controller khi Secret lookup thất bại; không tắt RBAC để che lỗi cấu hình.

---

## 9. Gateway API: GatewayClass, Gateway và HTTPRoute

Gateway API tách vai trò tốt hơn mô hình Ingress cổ điển:

```text
GatewayClass    → loại implementation/controller
Gateway         → listeners, địa chỉ, TLS certificate
HTTPRoute       → hostname, match rules, backendRefs
Service         → backend endpoint abstraction
```

Trong một tổ chức:

- **Platform team** có thể quản lý GatewayClass và Gateway listener.
- **Ứng dụng/team** có thể quản lý HTTPRoute gắn vào listener được cho phép.
- **Certificate/PKI owner** quản lý TLS Secret hoặc nguồn cert store.
- **Network team** quản lý DNS, LB và firewall.

Tùy thiết kế, cùng một team có thể sở hữu nhiều vai trò, nhưng hợp đồng quyền hạn nên được diễn đạt rõ.

### 9.1. Gateway HTTPS listener terminate TLS

Ví dụ:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: tls-edge-lab
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: https
      hostname: app.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - group: ""
            kind: Secret
            name: demo-tls
      allowedRoutes:
        namespaces:
          from: Same
```

**Không apply nguyên văn** `REPLACE_WITH_GATEWAY_CLASS`: đó là placeholder, phải thay bằng GatewayClass hợp lệ từ `kubectl get gatewayclasses`.

Điểm chính:

- `protocol: HTTPS` và `tls.mode: Terminate` yêu cầu listener xử lý HTTPS termination theo Gateway API.
- `certificateRefs` tham chiếu Secret chứa certificate/key.
- `hostname` xác định domain listener xử lý.
- `allowedRoutes.namespaces.from: Same` giới hạn Routes được attach từ cùng namespace với Gateway.
- Gateway cần controller/GatewayClass thực sự được cài, hỗ trợ những tính năng cụ thể.

### 9.2. HTTPRoute chuyển traffic tới Service

Ví dụ Route cùng namespace:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-https-route
  namespace: tls-edge-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: https
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
```

Quan hệ:

```text
Client --HTTPS--> Gateway listener :443
                    |
                    | TLS termination bằng demo-tls
                    v
                 HTTPRoute
                    |
                    | HTTP path/host routing
                    v
                 Service demo-web:80
                    |
                    v
                 Pod nginx
```

Không cần copy `tls.secretName` vào HTTPRoute: **certificate thuộc listener của Gateway**, còn HTTPRoute mô tả HTTP routing trong mô hình cơ bản này.

### 9.3. Gateway API CRDs/controller không mặc nhiên có sẵn

Có thể kiểm tra:

```bash
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes'
kubectl get gatewayclasses
```

Nếu chưa có CRDs hoặc GatewayClass controller tương ứng, manifest Gateway/HTTPRoute có thể bị API từ chối hoặc không được reconcile. Không tự cài CRDs/controller lên shared cluster chỉ để làm lab nếu chưa được phê duyệt.

### 9.4. Các condition cần quan sát

Gateway API thường cung cấp conditions trên Gateway và Route:

```bash
kubectl -n tls-edge-lab get gateway demo-gateway -o yaml
kubectl -n tls-edge-lab get httproute demo-https-route -o yaml

kubectl -n tls-edge-lab describe gateway demo-gateway
kubectl -n tls-edge-lab describe httproute demo-https-route
```

Tìm những condition như `Accepted`, `Programmed`, `ResolvedRefs` tùy loại resource, controller và phiên bản. **Một Route có `Accepted=True` không tự chứng minh certificate/chain ở public endpoint hợp lệ.**

---

## 10. Ranh giới namespace trong Gateway và Secret

### 10.1. Gateway certificateRef và HTTPRoute backendRef là hai quan hệ khác nhau

| Quan hệ | Có thể liên quan namespace nào? | Cần kiểm tra |
| --- | --- | --- |
| Gateway listener → TLS Secret | Thường trong namespace của Gateway | Reference policy, namespace field, API/implementation support |
| HTTPRoute → Gateway | Route có thể ở namespace khác nếu Gateway cho phép | `allowedRoutes` và status conditions |
| HTTPRoute → Service backend | Mặc định backend cùng namespace Route | Cross-namespace reference rules, ReferenceGrant khi cần |
| Ingress → TLS Secret | Secret cùng namespace Ingress | `spec.tls[].secretName` |
| Ingress → Service backend | Service cùng namespace Ingress theo API chuẩn | Service name/port thực tế |

### 10.2. Không suy `allowedRoutes` cấp quyền đọc Secret

Cấu hình:

```yaml
allowedRoutes:
  namespaces:
    from: All
```

liên quan tới **Route attachment**, không phải một quyền tổng quát để lấy certificate Secret từ mọi namespace.

Gateway API có các quy tắc **cross-namespace references**, bao gồm `ReferenceGrant` trong các tình huống được API/implementation hỗ trợ. Trước khi thử Secret cross-namespace, phải xem chính xác loại reference, feature support, quyền và ReferenceGrant cần thiết trên phiên bản đang chạy. Với bài học/lab, để Gateway, Route và Secret **cùng namespace** là lựa chọn đơn giản và ít rủi ro nhất.

### 10.3. Đừng sao chép một private key vào mọi namespace một cách tùy tiện

Khi nhiều ứng dụng cần certificate cho cùng một wildcard domain, việc copy Secret `tls.key` tới hàng chục namespace làm tăng phạm vi lộ key.

Các lựa chọn cần review:

- Shared Gateway do platform team quản lý certificate tại một nơi, Routes attach theo policy.
- Certificate riêng theo hostname/app và namespace.
- Secret distribution do platform kiểm soát với audit và rotation đồng bộ nếu kiến trúc yêu cầu.
- Managed certificate tại cloud edge nếu GatewayClass hỗ trợ.

Hãy cân đối **rủi ro khóa riêng** với yêu cầu tự chủ của team và domain delegation; không dùng wildcard certificate chia sẻ rộng chỉ vì dễ cấu hình.

---

## 11. Bài thực hành: điều kiện và giới hạn an toàn

> **Phòng lab:** Namespace `tls-edge-lab`, domain giả lập `app.example.test`, chứng chỉ **tự ký dùng thử**, một Deployment NGINX/Service. Phần Ingress cần có Ingress controller; phần Gateway cần có Gateway API controller. Không cần public DNS, không cần chứng chỉ CA công khai. Các lệnh chỉ thao tác trên cluster thử nghiệm và không sửa cấu hình global ingress/controller/CNI.

### 11.1. Kiểm tra context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Nếu context đang trỏ production, **không chạy lab**. Các thao tác tạo/xóa Namespace/Secret/Ingress cần quyền và có thể ảnh hưởng shared LB nếu triển khai sai host.

### 11.2. Kiểm tra RBAC

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create secrets -n tls-edge-lab
kubectl auth can-i create deployments.apps -n tls-edge-lab
kubectl auth can-i create services -n tls-edge-lab
kubectl auth can-i create ingresses.networking.k8s.io -n tls-edge-lab

kubectl auth can-i get ingressclasses
kubectl auth can-i get gatewayclasses.gateway.networking.k8s.io
```

Một số lệnh `can-i` chỉ kiểm tra authorization chứ không đảm bảo admission, resource quota, image pull hay controller có sẵn.

### 11.3. Xác định controller trước khi làm lab

Đối với Ingress:

```bash
kubectl get ingressclasses
```

Đối với Gateway API:

```bash
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes'
kubectl get gatewayclasses
```

Nếu chỉ có Ingress controller, hãy hoàn thành **nhánh Ingress** trước. Nếu chỉ có Gateway API, dùng **nhánh Gateway**. Nếu không có cả hai, có thể nghiên cứu YAML và chạy lệnh `--dry-run=client` phù hợp, nhưng **không tuyên bố đã kiểm chứng HTTPS end-to-end**.

### 11.4. Tạo namespace riêng

```bash
kubectl create namespace tls-edge-lab

kubectl get namespace tls-edge-lab
```

Nếu namespace đã tồn tại và không rõ người sở hữu, không xóa/ghi đè. Chọn namespace thử nghiệm khác được cấp quyền và thay nhất quán trong toàn bộ manifest.

### 11.5. Công cụ trên máy thực hành

- `kubectl` cấu hình tới cluster lab.
- `openssl` để tạo/đọc certificate.
- `curl` để kiểm tra HTTPS, DNS/SNI và trust.
- Text editor để tạo YAML.
- Quyền port-forward tới controller/service nếu cần.

Các ví dụ shell sau dùng **Bash trên Linux/macOS**; lệnh tạo cert, dấu `\` nối dòng và Base64 có thể khác trên Windows PowerShell. Không tự ghi certificate/key ra thư mục đồng bộ công khai.

---

## 12. Tạo chứng chỉ tự ký cho domain lab

### 12.1. Vì sao dùng `app.example.test`?

`.test` được dành cho thử nghiệm, không phải tên miền bạn có thể dùng để xin certificate public từ ACME CA như Let's Encrypt trong lab thông thường.

Chứng chỉ tự ký **không có trust chain tới public CA** theo mặc định. Ta sẽ chỉ cho client `curl` tin một certificate cụ thể bằng `--cacert` để giữ việc xác minh TLS trong bài thực hành.

### 12.2. Tạo key và certificate với SAN

Trong thư mục lab riêng trên máy của bạn, không phải workspace source dùng chung:

```bash
umask 077

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout tls.key \
  -out tls.crt \
  -days 7 \
  -subj "/CN=app.example.test" \
  -addext "subjectAltName=DNS:app.example.test"
```

Lệnh yêu cầu OpenSSL hỗ trợ `-addext`. Nếu phiên bản cũ, dùng cấu hình OpenSSL với SAN tương đương hoặc nâng công cụ theo chính sách.

**Giới hạn:** Đây là private key RSA 2048-bit **không mã hóa bằng passphrase, được tạo cho lab**. `umask 077` hạn chế quyền file khi shell/OS hỗ trợ. Không đưa `tls.key` vào repository, ticket, log hoặc chia sẻ. Không dùng self-signed certificate này cho domain production.

### 12.3. Kiểm tra chứng chỉ

```bash
openssl x509 -in tls.crt -noout -subject -issuer -dates

openssl x509 -in tls.crt -noout -ext subjectAltName

openssl x509 -in tls.crt -noout -fingerprint -sha256
```

Dự kiến:

```text
Subject: CN=app.example.test
SAN: DNS:app.example.test
Issuer: chính certificate tự ký
Validity: khoảng 7 ngày kể từ thời điểm tạo
```

Đây là giá trị minh họa; xem output OpenSSL thực. Clock skew trên máy client/server có thể ảnh hưởng kiểm tra validity.

### 12.4. Tạo TLS Secret trực tiếp

```bash
kubectl -n tls-edge-lab create secret tls demo-tls \
  --cert=tls.crt \
  --key=tls.key
```

Xem metadata và type, không in toàn bộ secret material:

```bash
kubectl -n tls-edge-lab get secret demo-tls \
  -o custom-columns='NAME:.metadata.name,TYPE:.type'

kubectl -n tls-edge-lab describe secret demo-tls
```

**Không dùng `kubectl get secret demo-tls -o yaml` rồi paste lên chat**: output chứa `data.tls.key` Base64 và người đọc có thể giải mã. Các ví dụ đọc certificate về sau chỉ lấy `tls.crt`, vốn là dữ liệu chứng chỉ công khai, không lấy `tls.key`.

### 12.5. Secret chưa làm HTTPS chạy ngay

Sau khi Secret đã tạo, vẫn chưa có:

- Ingress/Gateway listener tham chiếu `demo-tls`.
- Controller nhận cấu hình đó.
- Edge address/port 443 có thể truy cập.
- DNS/host routing tới backend.
- Backend Service/Pod Ready.

Trong mô hình TLS termination, Secret chỉ là **vật liệu xác thực để controller nạp**, không tự trở thành một HTTPS server.

---

## 13. Triển khai ứng dụng HTTP nội bộ và Ingress TLS

### 13.1. File `ingress-tls-demo.yaml`

Manifest đầy đủ gồm Deployment NGINX, ClusterIP Service và Ingress. **Thay `ingressClassName` bằng tên đã xác nhận** nếu cluster không dùng `nginx`.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: tls-edge-lab
  labels:
    app: demo-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: tls-edge-lab
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-edge
  namespace: tls-edge-lab
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.example.test
      secretName: demo-tls
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
```

**Các điều kiện phụ thuộc:**

- NGINX image phải kéo được và admission policy cho phép startup của image.
- `ingressClassName: nginx` phải trùng IngressClass được controller xử lý.
- Controller phải expose HTTPS listener tới điểm test.
- Private key/certificate trong `demo-tls` cùng namespace Ingress.
- Không tạo hai Ingress/HTTPRoute xung đột host/path trên cùng controller rồi suy diễn kết quả routing.

### 13.2. Kiểm tra manifest

```bash
kubectl apply --dry-run=client -f ingress-tls-demo.yaml

kubectl apply --dry-run=server -f ingress-tls-demo.yaml
```

Nếu cluster không có IngressClass `nginx` hoặc policy không cho phép image/ingress host, sửa theo thông tin platform team. Server dry-run chỉ kiểm tra API/admission, **không đảm bảo controller sẽ phục vụ TLS đúng**.

### 13.3. Triển khai

```bash
kubectl apply -f ingress-tls-demo.yaml

kubectl -n tls-edge-lab rollout status deployment/demo-web \
  --timeout=180s

kubectl -n tls-edge-lab get deployments,pods,services,ingresses -o wide

kubectl -n tls-edge-lab describe ingress demo-edge
```

Chờ Pod backend Ready. Nếu `ADDRESS` rỗng hoặc controller không reconcile Ingress, phải kiểm tra IngressClass/controller endpoint, không sửa Secret một cách mù quáng.

### 13.4. Kiểm tra Endpoints

```bash
kubectl -n tls-edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web -o wide

kubectl -n tls-edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web -o yaml
```

Nếu Service không có backend Ready, TLS có thể handshake thành công nhưng request nhận `502/503`, timeout hoặc trang lỗi. Cần sửa readiness, Pod, Service selector/port và CNI/NetworkPolicy theo bằng chứng.

### 13.5. Lỗi nhầm Service port với container port

Ingress backend:

```yaml
service:
  name: demo-web
  port:
    number: 80
```

trỏ tới **Service port 80**. Service đó chuyển tới Pod `targetPort: http` tương ứng container port 80.

Nếu ứng dụng backend dùng cổng 8080, không nhất thiết phải ghi 8080 vào Ingress; chỉ cần Service `port` và `targetPort` được mapping đúng.

---

## 14. Kiểm chứng TLS thật và phân biệt các lớp thất bại

### 14.1. Kiểm tra qua endpoint công khai hoặc private LB có thể truy cập

Nếu ingress/controller có IPv4 thật có thể truy cập từ máy bạn, thay `REACHABLE_INGRESS_IP`:

```bash
curl --cacert tls.crt \
  --resolve app.example.test:443:REACHABLE_INGRESS_IP \
  https://app.example.test/
```

Khi certificate self-signed đúng SAN và controller đang phục vụ chính certificate đó, `--cacert tls.crt` cho phép curl xác minh chứng chỉ theo trust anchor cung cấp.

**Không** dùng `-k`/`--insecure` làm bằng chứng TLS production đạt yêu cầu. Nó tắt certificate verification nên có thể che hostname mismatch, expired/unknown CA và MITM.

### 14.2. Không có LB public? Port-forward tới Ingress controller service

Nếu cluster có controller Service được phép port-forward, ví dụ triển khai ingress-nginx phổ biến có namespace/name:

```bash
kubectl -n ingress-nginx port-forward \
  service/ingress-nginx-controller 8443:443
```

Trong terminal khác:

```bash
curl --cacert tls.crt \
  --resolve app.example.test:8443:127.0.0.1 \
  https://app.example.test:8443/
```

`--resolve` giữ SNI/hostname `app.example.test` dù TCP đi qua localhost port 8443. **`ingress-nginx` và `ingress-nginx-controller` chỉ là ví dụ**; hãy dùng Service thực sự được cấp quyền trong cluster bạn.

Nếu curl qua corporate proxy, cần kiểm tra proxy environment và cách nó xử lý `--resolve`, để tránh nhầm endpoint thực. Đừng tắt bảo vệ proxy ở production chỉ để chạy test.

### 14.3. Kiểm tra certificate được endpoint gửi bằng OpenSSL

Qua endpoint reachable:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -showcerts </dev/null
```

Các điểm cần đọc:

- Leaf certificate subject/SAN.
- Certificate chain mà server gửi.
- Cipher/protocol đã negotiated nếu có.
- Verify return code/trust status, với lưu ý client cần CA/trust store thích hợp.
- Có đang gửi default/self-signed controller cert không.

Có thể kiểm tra hostname với các phiên bản OpenSSL hỗ trợ:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -CAfile tls.crt </dev/null
```

`-servername` quan trọng: bỏ SNI có thể khiến bạn nhận một certificate mặc định rồi kết luận sai về certificate của domain.

### 14.4. Đọc leaf certificate đang được phục vụ, không đọc private key

Nếu bạn đang dùng một endpoint HTTPS đúng TLS handshake và muốn xem leaf:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -fingerprint -sha256
```

Lệnh này thường lấy leaf certificate đầu tiên từ PEM output. Phải phân biệt chứng chỉ server trình với trust validation; chỉ thấy subject/date **không** chứng minh chain hợp lệ. Tiếp tục dùng curl/openssl verification phù hợp.

### 14.5. Kết quả và cách diễn giải

| Kết quả | TLS đạt? | HTTP/backend đạt? | Hướng kiểm tra |
| --- | --- | --- | --- |
| `curl` verify thành công, HTTP `200` | Có theo client/trust được test | Có cho request đó | Xem access logs/SLO để bảo đảm ổn định |
| Certificate SAN sai | Không | Chưa tới HTTP đáng tin | Secret/host/SNI/edge cert |
| Certificate self-signed, không thêm CA | Client không tin | Có thể backend vẫn khỏe | Đây là hành vi expected với lab cert |
| Certificate đã hết hạn | Không | Backend có thể vẫn khỏe | Gia hạn/rotation/clock |
| TLS được nhưng HTTP `404` | Có | Routing host/path không khớp | Ingress rules/HTTPRoute |
| TLS được nhưng `502/503` | Có | Backend bị lỗi hoặc không có endpoint | Service/EndpointSlice/Pod readiness |
| TCP timeout | Chưa xác nhận được | Chưa xác nhận được | DNS/LB/firewall/port/controller |
| TLS handshake error | Không | Chưa tới backend HTTP | Listener, SNI, cipher/protocol, cert/key |
| Trả cert của cloud LB thay vì Secret | Có thể có TLS nhưng sai endpoint owner | Tùy | Xác định termination point đầu tiên |

**Quan trọng:** Kiểm tra một `200` không thay thế kiểm tra expiry/renewal, chain trust, HTTP→HTTPS redirects, HSTS policy, auth và availability theo thời gian.

## 15. Vòng đời certificate: từ cấp phát đến thay thế

Một certificate HTTPS không phải tài nguyên “tạo một lần rồi quên”. Nó có **thời điểm bắt đầu, thời điểm hết hạn, khóa riêng và các điều kiện vận hành**.

```mermaid
flowchart LR
    DOMAIN["Kiểm soát domain và DNS"] --> REQUEST["Tạo CSR / key và yêu cầu CA"]
    REQUEST --> VALIDATE["CA xác minh quyền kiểm soát domain"]
    VALIDATE --> ISSUE["CA phát hành certificate"]
    ISSUE --> STORE["Lưu Secret hoặc cloud certificate store"]
    STORE --> PROGRAM["Ingress/Gateway/LB nạp certificate"]
    PROGRAM --> VERIFY["Client kiểm tra HTTPS, SAN, chain, validity"]
    VERIFY --> MONITOR["Theo dõi expiry và trạng thái gia hạn"]
    MONITOR --> RENEW["Renew + rotate key nếu policy yêu cầu"]
    RENEW --> STORE
```

Các mốc cần ghi:

| Mốc | Ai/thành phần nào thường xử lý? | Bằng chứng |
| --- | --- | --- |
| Đăng ký/quản trị tên miền | Domain/DNS owner | DNS zone, quyền quản lý domain |
| Phê duyệt yêu cầu certificate | PKI/security hoặc CA automation | Policy, Issuer/CA account |
| Key generation | Cert manager, PKI tool hoặc cloud CA | Public key, key ID, quy trình bảo vệ |
| Domain validation | ACME CA/PKI | DNS/HTTP challenge hoàn thành |
| Certificate issuance | CA/Issuer | Leaf cert, SAN, chain, notAfter |
| Storage/distribution | Secret controller hoặc cloud cert store | Secret metadata/cert fingerprint |
| Loading/serving | Ingress/Gateway/LB runtime | Certificate client thực sự nhìn thấy |
| Renewal | cert-manager/cloud renewal/ops | Certificate mới trước hạn, events/metrics |
| Emergency rotation | Security/platform/application owner | Key mới, cert mới, thu hồi key cũ theo khả năng |
| Audit | Team vận hành và security | Logs, change record, alerting, test outcome |

### 15.1. Gia hạn certificate khác restart Deployment

Gia hạn nghĩa là **cấp lại certificate hợp lệ**, đôi khi cùng private key nhưng theo policy thường có thể tạo key mới. Restart Deployment chỉ tạo lại Pod ứng dụng, không làm CA phát hành certificate.

Nếu certificate ở Cloud LB, restart backend NGINX không sửa certificate của LB.

Nếu certificate ở Secret được cert-manager quản lý, chỉnh annotation Deployment cũng không giải quyết một `Certificate` đang `Ready=False` vì DNS-01 validation thất bại.

### 15.2. Các nguyên nhân một certificate có thể cần thay trước khi hết hạn

- Khóa riêng nghi bị lộ.
- Chứng chỉ sai SAN hoặc thiếu domain mới.
- CA thay chain hoặc chính sách trust của client thay đổi.
- Domain được chuyển quyền sở hữu.
- Thuật toán/key size không còn hợp chính sách bảo mật.
- Certificate bị thu hồi hoặc issuer có sự cố.
- Endpoint/multi-cluster architecture thay đổi, cần tách phạm vi credential.

Do đó, workflow certificate phải hỗ trợ **rotate theo sự kiện**, không chỉ chạy trước `notAfter`.

### 15.3. “Hạn còn nhiều ngày” không bảo đảm chuỗi gia hạn hoạt động

Một certificate có thể còn hạn ba tuần, nhưng:

- DNS validation đã bị thay đổi.
- Token/credential của DNS provider hết quyền.
- ACME account bị vô hiệu.
- HTTP-01 challenge không đi tới controller.
- Cert-manager ngừng hoạt động.
- Secret sync tới edge LB bị lỗi.
- Client trust store không còn tin chain mới.

Vì vậy, ngoài alert expiration cần theo dõi **tình trạng issuance/renewal controller và certificate được phục vụ thật**.

---

## 16. `cert-manager`: cơ chế cấp phát/gia hạn trong Kubernetes

`cert-manager` là một controller/addon mã nguồn mở thường dùng để tự động hóa certificates trong Kubernetes. Nó **không phải thành phần bắt buộc được cài sẵn** của mọi cluster.

Các đối tượng tiêu biểu:

| Resource | Phạm vi | Vai trò |
| --- | --- | --- |
| `Issuer` | Namespace | Cấu hình một nguồn cấp certificate dùng trong namespace |
| `ClusterIssuer` | Cluster | Nguồn cấp phát được quản lý ở phạm vi cluster theo policy |
| `Certificate` | Namespace | Khai báo danh tính DNS, Secret đích, issuerRef và chính sách certificate |
| `CertificateRequest` | Namespace | Yêu cầu phát hành một certificate cụ thể |
| `Order` | Namespace, thường khi dùng ACME | Đại diện một yêu cầu ACME order |
| `Challenge` | Namespace, thường khi dùng ACME | Trạng thái domain validation HTTP-01/DNS-01 |
| `Secret` | Namespace | Lưu certificate/key được controller ghi sau khi phát hành |

Cert-manager sử dụng **CRDs**, reconciliation và Secret. Tên resources, status/metrics và các trường hỗ trợ phải đối chiếu phiên bản được cài.

### 16.1. Luồng từ Certificate đến Secret

```text
Certificate spec:
  dnsNames: ["app.your-owned-domain.example"]
  secretName: app-public-tls
  issuerRef: approved-issuer

cert-manager:
  kiểm tra Secret hiện có, expiry và policy
    ↓
  tạo/yêu cầu CertificateRequest
    ↓
  issuer thực hiện CA/ACME workflow
    ↓
  nhận certificate, đối chiếu yêu cầu
    ↓
  ghi/rotate Secret app-public-tls
    ↓
  Ingress/Gateway controller đọc Secret mới
    ↓
  external client kiểm tra certificate đang được phục vụ
```

Kubernetes API **không tự làm chuỗi trên** chỉ nhờ Secret `kubernetes.io/tls`. Cần controller certificate và issuer được quản trị.

### 16.2. Issuer và ClusterIssuer khác nhau về ownership

- `Issuer`: thuận tiện khi namespace/team được cấp quyền sử dụng nguồn chứng chỉ riêng.
- `ClusterIssuer`: dùng chung có kiểm soát cho nhiều namespace, phù hợp platform-managed CA account và chính sách tập trung.

Việc cho các namespace tham chiếu ClusterIssuer phải được quản trị bằng policy/admission/RBAC thích hợp, không chỉ dựa vào việc tên ClusterIssuer tồn tại. Chứng chỉ public cho domain nào cũng phải tuân thủ domain ownership.

### 16.3. Tránh hai controller cùng sở hữu một Secret

Nếu cert-manager quản lý:

```yaml
spec:
  secretName: app-public-tls
```

đừng để một pipeline khác cứ định kỳ chạy `kubectl create secret tls ...` ghi đè Secret đó. Hai writers độc lập có thể làm certificate bị thay qua lại, gây lỗi rollout và audit.

Chọn **một nguồn sự thật cho certificate**, ví dụ `Certificate` + Issuer, cloud certificate store hoặc quy trình manual PKI, rồi tài liệu hóa cách cập nhật.

### 16.4. Certificate Ready không đồng nghĩa endpoint public đã đúng

`Certificate.status.conditions` có thể báo `Ready=True`, nghĩa là controller đã đạt điều kiện của resource theo logic nó quản lý.

**Điều vẫn cần xác minh:**

1. Secret có chứa leaf/chain mong muốn.
2. Ingress/Gateway listener tham chiếu đúng Secret.
3. Controller đã reconcile/reload.
4. LB ngoài, nếu terminate TLS, có dùng đúng certificate.
5. Client ngoài qua DNS thật đã xác minh SAN, chain và hạn sử dụng.

Đây là kiểm tra **end-to-end**, không phải chỉ kiểm tra một resource.

---

## 17. ACME: HTTP-01 và DNS-01 khác nhau thế nào?

**ACME (Automatic Certificate Management Environment)** là giao thức nhiều CA sử dụng để tự động chứng minh quyền kiểm soát tên miền trước khi phát hành certificate.

### 17.1. HTTP-01

Với HTTP-01, CA yêu cầu một token/challenge content có thể truy cập qua HTTP ở đường dẫn đặc biệt của domain, thường:

```text
http://app.your-owned-domain.example/.well-known/acme-challenge/<TOKEN>
```

Các điều kiện thực dụng:

- Tên miền được quản lý và DNS công khai/đường route phù hợp trỏ tới endpoint xử lý challenge.
- CA có thể truy cập challenge qua **TCP port 80** theo giao thức.
- Ingress/controller/router cho phép challenge path đi tới solver.
- Không có WAF/auth/redirect sai làm token không thể được xác minh.
- Quy trình tránh xung đột khi có nhiều ingress controllers/Gateway implementations.

HTTP-01 **không** phát hành wildcard certificate qua ACME theo cách phổ biến của các public CA. Với wildcard, dùng DNS-01 nếu CA hỗ trợ và bạn kiểm soát DNS tương ứng.

### 17.2. DNS-01

Với DNS-01, CA xác minh một TXT record ở tên dạng:

```text
_acme-challenge.app.your-owned-domain.example
```

Tùy cấu hình và yêu cầu CA, solver phải tạo hoặc hướng dẫn tạo TXT record phù hợp rồi chờ authoritative DNS phục vụ giá trị đó.

Ưu điểm:

- Có thể phù hợp với wildcard certificate.
- Không yêu cầu expose HTTP-01 challenge qua cổng 80 của ứng dụng.
- Có thể dùng khi dịch vụ HTTP chỉ chạy private nhưng tên miền vẫn xác minh được theo policy CA.

Rủi ro:

- Credentials DNS provider có thể thay đổi record, là quyền nhạy cảm.
- TTL/caching/delegation, split-horizon DNS và propagation gây delay.
- TXT record cũ hoặc solver không xóa đúng có thể gây lỗi.
- CAA DNS records và chính sách CA có thể ảnh hưởng issuance.
- Public CA không cấp chứng chỉ cho tên miền `.test` lab mà bạn không sở hữu.

### 17.3. So sánh

| Câu hỏi | HTTP-01 | DNS-01 |
| --- | --- | --- |
| Thông tin CA kiểm tra | Token truy cập qua HTTP challenge path | TXT record của DNS |
| Có cần mở port HTTP công khai? | Thường có, CA cần truy cập được | Không bắt buộc cho validation |
| Wildcard public certificate | Không phù hợp | Có thể phù hợp |
| Phụ thuộc ingress routing | Có | Thường không |
| Phụ thuộc DNS API credentials | Không nhất thiết | Thường có khi tự động |
| Dễ lỗi do | Port 80, DNS A/AAAA, redirect, path, WAF | DNS delegation, API permission, propagation |
| Phù hợp internal-only endpoint | Khó nếu CA không truy cập HTTP endpoint | Có thể khi kiểm soát DNS public và policy cho phép |

### 17.4. Không “debug” bằng cách dùng production CA liên tục

Public CA thường có **rate limits** và chính sách chống lạm dụng. Khi thiết kế/test ACME:

- Dùng staging ACME endpoint nếu CA hỗ trợ.
- Thử hostname/challenge trên domain do tổ chức sở hữu.
- Ghi lại nguyên nhân lỗi DNS/HTTP trước khi tạo yêu cầu lặp lại.
- Chỉ dùng production issuer sau khi kiểm tra flow.
- Đảm bảo hệ thống không tạo vô hạn Certificate resources do loop GitOps.

Staging CA certificates thường **không được browser tin cậy công khai**; điều đó là bình thường, không phải lỗi Kubernetes.

---

## 18. Ví dụ `Certificate` CRD và quy trình kiểm tra

### 18.1. Manifest tham khảo có chủ đích không apply ngay

Ví dụ **chỉ dành cho cluster đã cài cert-manager** và có Issuer được platform team phê duyệt:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: app-public-certificate
  namespace: tls-edge-lab
spec:
  secretName: app-public-tls
  dnsNames:
    - app.your-owned-domain.example
  issuerRef:
    name: approved-issuer
    kind: Issuer
  privateKey:
    rotationPolicy: Always
  renewBefore: 240h
```

**Bắt buộc thay placeholder:** `app.your-owned-domain.example` là tên minh họa; public CA chỉ phát certificate cho domain bạn kiểm soát theo chính sách phát hành. `approved-issuer` phải thực sự tồn tại **trong namespace** nếu `kind: Issuer`, hoặc đổi `kind: ClusterIssuer` nếu tổ chức đã có ClusterIssuer được phê duyệt.

`renewBefore: 240h` là **10 ngày** trước ngày hết hạn, chỉ là ví dụ policy; phải chọn giá trị phù hợp với thời lượng certificate thực và yêu cầu của controller/issuer. Không dùng một ngưỡng cứng nếu CA phát certificate ngắn hơn.

`privateKey.rotationPolicy: Always` mô tả ý định xoay private key trong các lần phát hành phù hợp theo phiên bản cert-manager. Cần đánh giá ảnh hưởng đến clients/key pinning và xác nhận behavior controller đang dùng.

### 18.2. Các bước trước khi apply

```bash
kubectl api-resources | grep -i certificate

kubectl -n tls-edge-lab get issuers
kubectl get clusterissuers

kubectl -n tls-edge-lab get certificate
```

Nếu `Issuer`/`Certificate` là `unknown resource type`, có thể cert-manager chưa được cài/CRDs chưa sẵn sàng; không áp dụng manifest bằng cách đổi `apiVersion` tùy tiện.

Khi đã có issuer và domain ownership, kiểm tra:

```bash
kubectl apply --dry-run=server -f certificate.yaml
```

Chỉ chạy `kubectl apply -f certificate.yaml` trong môi trường được phép phát chứng chỉ; ngay cả một YAML test cũng có thể gây issuance/CA rate limit hoặc tạo DNS changes.

### 18.3. Quan sát issuance và renewal

```bash
kubectl -n tls-edge-lab get certificates
kubectl -n tls-edge-lab describe certificate app-public-certificate

kubectl -n tls-edge-lab get certificaterequests
kubectl -n tls-edge-lab get orders
kubectl -n tls-edge-lab get challenges

kubectl -n tls-edge-lab get events \
  --sort-by=.lastTimestamp
```

`Orders` và `Challenges` xuất hiện trong flow ACME, không nhất thiết trong CA/Vault issuer khác. Resource names và Events còn phụ thuộc phiên bản/controller.

Đọc status:

- `Ready` condition, reason/message.
- `notBefore`, `notAfter` và renewal timing khi status cung cấp.
- `issuerRef` và Secret name.
- CertificateRequest/Order/Challenge reason và trạng thái.
- Lỗi quyền DNS API, propagation hoặc route HTTP-01.

Không tìm lỗi renewal bằng cách in nguyên private key trong Secret.

### 18.4. Ingress-shim annotation là tiện ích, không phải cấu hình bất biến

Một số triển khai cert-manager có cơ chế ingress-shim tạo Certificate từ annotations như:

```yaml
metadata:
  annotations:
    cert-manager.io/issuer: approved-issuer
```

Nhưng hành vi còn phụ thuộc addon, ingress-shim settings, namespace và quyền. Nếu team đã dùng resource `Certificate` explicit, tránh cấu hình annotation khác tạo thêm Certificate cùng Secret hoặc tranh ownership.

**Nguyên tắc:** Có một cấu hình nguồn được review, một certificate owner và quy trình kiểm tra Secret/endpoint rõ ràng.

---

## 19. Lab Gateway API thay cho nhánh Ingress

Phần này sử dụng lại `demo-web` Service, `demo-tls` Secret và namespace `tls-edge-lab` từ phần lab trước. Chỉ áp dụng nếu có Gateway API CRDs, GatewayClass/implementation được phê duyệt và quyền tạo resource.

**Không** cấu hình cả Ingress lẫn Gateway trên cùng public listener/hostname nếu không hiểu chúng có sử dụng cùng LB/controller không. Để so sánh, có thể dùng môi trường lab riêng hoặc xóa **chỉ Ingress lab `demo-edge`** trước khi thử Gateway tương ứng.

### 19.1. Manifest `gateway-tls-demo.yaml`

Thay `REPLACE_WITH_GATEWAY_CLASS` bằng tên thật:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: tls-edge-lab
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: https
      hostname: app.example.test
      protocol: HTTPS
      port: 443
      tls:
        mode: Terminate
        certificateRefs:
          - group: ""
            kind: Secret
            name: demo-tls
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-https-route
  namespace: tls-edge-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: https
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
```

### 19.2. Kiểm tra và áp dụng

```bash
kubectl get gatewayclasses

kubectl apply --dry-run=server -f gateway-tls-demo.yaml
kubectl apply -f gateway-tls-demo.yaml

kubectl -n tls-edge-lab get gateways,httproutes

kubectl -n tls-edge-lab describe gateway demo-gateway
kubectl -n tls-edge-lab describe httproute demo-https-route
```

Đọc Gateway/HTTPRoute conditions và Gateway status addresses (nếu controller công bố). Có Gateway object không đủ để chứng minh listener đã được Programmed hoặc client tới được port 443.

### 19.3. Kiểm chứng bằng certificate tự ký trong lab

Khi controller đã cung cấp HTTPS endpoint reachable, dùng:

```bash
curl --cacert tls.crt \
  --resolve app.example.test:443:REACHABLE_GATEWAY_IP \
  https://app.example.test/
```

Nếu controller triển khai Gateway listener bên trong cloud LB TLS termination khác, certificate client nhìn thấy có thể thuộc cloud edge. Đọc controller architecture trước khi kết luận Secret `demo-tls` đang được sử dụng.

### 19.4. Các lớp trách nhiệm

| Resource | Thay đổi gì? | Ai thường quản lý? |
| --- | --- | --- |
| GatewayClass | Kiểu controller/implementation | Platform team |
| Gateway | Listener, hostname, TLS Secret ref, route permission | Platform hoặc delegated edge team |
| HTTPRoute | Host/path/rules và backend Service | App team |
| Secret | Leaf certificate/chain/private key | PKI/cert-manager/platform |
| Service + Deployment | Backend availability | App team |
| DNS/LB | Địa chỉ public/private và reachability | Network/cloud platform |

Gateway API giúp tách ownership, nhưng **không tự áp đặt phân chia team**. Vai trò thực tế cần được RBAC, policy và process xác định.

---

## 20. Quy trình rotate TLS Secret thủ công có kiểm soát

Nếu tổ chức chưa có cert-manager hoặc certificate được cấp bởi PKI nội bộ, có thể phải rotate Secret thủ công. Đây là một quy trình nhạy cảm vì chứa private key.

### 20.1. Trước khi rotate

1. Xác định **điểm termination** thật và certificate source.
2. Xác nhận có thể cập nhật Secret này mà không bị cert-manager/GitOps writer khác ghi đè.
3. Chuẩn bị certificate mới với SAN, chain và key đúng.
4. Kiểm tra `notBefore/notAfter`, key match, issuer trust và protocol policy.
5. Ghi fingerprint certificate cũ và mới mà không log private key.
6. Xác nhận controller hỗ trợ reload Secret hay phải restart/rollout component.
7. Chuẩn bị cửa sổ thay đổi, điểm kiểm chứng external HTTPS và phương án phục hồi.
8. Nếu key cũ bị nghi lộ, không coi rollback về key cũ là một phương án an toàn mặc định.

### 20.2. Cập nhật Secret lab bằng manifest sinh từ `kubectl`

Với hai file **mới** `renewed.crt` và `renewed.key` đã được kiểm tra:

```bash
kubectl -n tls-edge-lab create secret tls demo-tls \
  --cert=renewed.crt \
  --key=renewed.key \
  --dry-run=client -o yaml \
  | kubectl apply -f -
```

Lệnh trên đưa dữ liệu certificate/key qua pipe tới `kubectl apply`, **không cố ý in Secret YAML lên màn hình**. Tuy nhiên shell history, debug logging, terminal recording, CI command tracing và log pipeline vẫn phải được cấu hình để tránh ghi lại secret material.

Trong production, sử dụng cơ chế Secret management/rotation được tổ chức phê duyệt; đây là ví dụ thao tác trực tiếp để hiểu cơ chế.

### 20.3. Sau khi apply, cần kiểm tra ba tầng

```text
Tầng 1: Secret object đã chứa leaf mới?
Tầng 2: Ingress/Gateway controller đã nạp được cert mới?
Tầng 3: Client qua DNS/LB thật nhìn thấy cert mới và verify thành công?
```

Đọc metadata:

```bash
kubectl -n tls-edge-lab get secret demo-tls \
  -o custom-columns='NAME:.metadata.name,TYPE:.type,RESOURCE_VERSION:.metadata.resourceVersion'
```

Để chỉ đọc **public certificate** từ Secret (không đọc key), trên Bash/Linux:

```bash
kubectl -n tls-edge-lab get secret demo-tls \
  -o jsonpath='{.data.tls\.crt}' \
  | base64 --decode \
  | openssl x509 -noout -subject -dates -fingerprint -sha256
```

So fingerprint này với certificate leaf được endpoint phục vụ:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -fingerprint -sha256 -dates
```

**Nếu Secret đã mới nhưng public endpoint vẫn cũ**, điều tra controller reload, Ingress/Gateway refs, cloud LB cert source và cache/LB distribution; không tiếp tục tạo certificate mới vô hạn.

### 20.4. Controller có reload certificate tự động không?

Nhiều ingress/Gateway controllers có watch/reconcile Secret và cập nhật TLS config mà không phải restart app Pods. Tuy nhiên:

- Độ trễ reload có thể khác nhau.
- Một số controller không watch Secret ở namespace khác hoặc reference không được phép.
- Có controller dùng snapshot/config push, certificate store ngoài Kubernetes hoặc managed LB.
- Khi Secret lỗi, controller có thể tiếp tục dùng certificate cũ hoặc fallback/default certificate tùy thiết kế.

Vì vậy, **không khẳng định mọi controller đều hot-reload mọi Secret**. Cần lấy behavior từ tài liệu/phiên bản implementation được triển khai và xác nhận bằng phép thử ở endpoint.

### 20.5. Có nên xóa Secret rồi tạo lại cùng tên?

Tránh nếu không có runbook cụ thể:

- Trong khoảng Secret không tồn tại, controller có thể fallback cert/default hoặc mất listener.
- Ingress/Gateway conditions có thể chuyển lỗi.
- Cert-manager/GitOps có thể ghi đè theo nguồn cũ.
- Deletion làm mất lịch sử và tăng rủi ro trong thời gian ngắn.

Thường an toàn hơn khi update Secret có điều kiện hoặc tạo Secret mới với tên version, thay reference của listener theo rollout được quản lý.

---

## 21. Gia hạn tự động vẫn phải có monitoring và SLO

### 21.1. Bốn nhóm tín hiệu giám sát

| Nhóm | Tín hiệu | Vì sao cần |
| --- | --- | --- |
| **Validity** | Số ngày/giây tới `notAfter`, `notBefore` bất thường | Phát hiện certificate gần hết hạn hoặc chưa có hiệu lực |
| **Issuance/renewal** | Certificate conditions, CertificateRequest, Order/Challenge errors | Phát hiện CA/DNS/challenge/credentials đang lỗi |
| **Distribution** | Secret version/fingerprint và controller reload status | Phát hiện cert mới chưa được edge nạp |
| **Synthetic external HTTPS** | DNS, TCP 443, SAN, chain, issuer, HTTP health theo hostname | Phát hiện đúng trải nghiệm client thật |

Một hệ thống chỉ alert khi `Certificate Ready=False` có thể bỏ sót trường hợp cloud LB đang phục vụ certificate khác hoặc client bị hostname mismatch.

### 21.2. Ngưỡng cảnh báo tùy vòng đời certificate

Ví dụ policy vận hành có thể gồm:

- **Cảnh báo sớm:** còn ít hơn khoảng 21 ngày với certificate có vòng đời dài phù hợp.
- **Cảnh báo khẩn:** còn ít hơn khoảng 7 ngày nếu quá thời điểm renewal dự kiến.
- **Sự cố nghiêm trọng:** certificate đã hết hạn hoặc client verification fail.

Đây là **ví dụ ngưỡng**, không phải chuẩn bắt buộc. Nếu certificate chỉ có vài ngày hiệu lực, cần ngưỡng/cadence phù hợp hơn. Hãy đặt alert theo **phần trăm vòng đời, thời gian phục hồi CA/DNS và nhu cầu vận hành**.

### 21.3. Kiểm tra thời hạn từ certificate file

OpenSSL hỗ trợ kiểm tra liệu certificate còn hợp lệ quá một khoảng giây hay không, ví dụ 14 ngày:

```bash
openssl x509 -in tls.crt -checkend 1209600 -noout
```

Thường trả exit code 0 khi certificate **chưa hết hạn trong 1.209.600 giây tới**; non-zero khi không đáp ứng. Trong lab, certificate tự ký tạo với `-days 7` sẽ không qua phép thử 14 ngày — **đúng kỳ vọng**.

### 21.4. Metrics cert-manager có thể hữu ích

Một số deployment cert-manager cung cấp metrics như expiration timestamps và controller reconciliation errors. Nếu Prometheus đã thu thập, có thể xây alert dựa trên metric như:

```text
certmanager_certificate_expiration_timestamp_seconds
```

Tên metric/labels và cách cấu hình có thể khác theo phiên bản; **không mặc định Prometheus/cert-manager được cài ở mọi cluster**. Ngoài controller metrics, vẫn cần kiểm tra synthetic TLS từ ngoài.

### 21.5. Synthetic probe phải dùng đúng hostname/SNI

Một phép đo `openssl s_client` không gửi `-servername` có thể quan sát default certificate, không phải chứng chỉ domain của ứng dụng.

Một phép đo HTTPS với `curl -k` có thể trả `200` trong khi certificate đã sai SAN hoặc hết hạn.

Một phép đo chỉ gọi IP có thể không chọn đúng virtual host.

Vì vậy, external probes phải:

1. Dùng hostname thật mà khách hàng truy cập.
2. Gửi SNI đúng.
3. Xác minh chain/hostname/validity theo trust store khách hàng.
4. Theo dõi HTTP response/service SLO sau handshake.
5. Đặt probe từ khu vực mạng ngoài phù hợp, nếu có private/public paths khác nhau.

---

## 22. Ownership và trách nhiệm gia hạn: ai thực sự phải làm gì?

**Không được mặc định “Kubernetes tự gia hạn”**. Kubernetes Secret/Ingress/Gateway là API resources, không phải hợp đồng cung cấp CA service.

Một ví dụ phân công:

| Hoạt động | Team ứng dụng | Platform/Kubernetes | Security/PKI | Network/DNS/Cloud |
| --- | --- | --- | --- | --- |
| Chọn hostname và backend route | **Chịu trách nhiệm nghiệp vụ** | Hỗ trợ routing policy | Review compliance | Cấp DNS |
| Quản lý IngressClass/GatewayClass/controller | Phối hợp | **Chủ sở hữu chính** | Review trust/permissions | LB integration |
| Định danh certificate SAN | Đề xuất domain cần dùng | Tham gia cấu hình listener | Phê duyệt policy | Xác nhận DNS ownership |
| Issuer/ACME/CA account | Không tự cấp ngoài policy | Vận hành controller/issuer | **Quản trị CA/key policy** | DNS API/HTTP challenge permissions |
| Lưu và bảo vệ TLS Secret | Chỉ truy cập theo vai trò | RBAC, encryption-at-rest, backup | Quy tắc khóa/cipher | Khi LB dùng cloud cert store |
| Gia hạn tự động | Kiểm tra app/route | **Sở hữu automation và health** nếu cluster-managed | Theo dõi policy/CA incidents | Đảm bảo DNS/CA reachability |
| Certificate trên cloud LB | Kiểm tra endpoint | Phối hợp controller | Policy | **Cloud certificate/LB owner** |
| Alert expiry/renewal | Nhận alert app domain | Kiểm tra controller/Secret | Escalation khi CA/key lỗi | Điều tra DNS/LB |
| Kiểm chứng HTTPS ngoài | Kiểm tra trải nghiệm ứng dụng | Synthetic monitor/ingress logs | Certificate validation policy | Network path/DNS |
| Emergency key compromise | Dừng rủi ro nghiệp vụ | Rotate/deploy Secret/LB cert | **Incident lead theo policy** | DNS/CA/cloud revoke/replace |

Bảng chỉ là **mẫu trách nhiệm**, không thay sơ đồ RACI hoặc cơ cấu thật của tổ chức. Một nhóm nhỏ có thể kiêm nhiệm nhiều vai trò, nhưng ít nhất phải ghi **một owner chịu cảnh báo expiration và một owner có quyền thực hiện rotation**.

### 22.1. Checklist handoff khi một nhóm bàn giao Ingress/Gateway

Cần có tài liệu rõ:

- Danh sách domain/SAN và business owner.
- DNS zone owner, record target, TTL và public/private zone.
- Termination point: Cloud LB, Gateway/Ingress, backend hoặc nhiều lớp.
- Nguồn certificate: cert-manager `Certificate`, cloud certificate store, manual PKI.
- CA/issuer, expiry policy và private key rotation policy.
- Secret namespace/name hoặc cloud cert identifier, không đưa key vào tài liệu.
- Controller/GatewayClass/IngressClass owner.
- Renewal automation và dependency như DNS API credential, port 80 HTTP-01.
- Alert thresholds, on-call primary/secondary và escalation.
- Cách kiểm tra external HTTPS/cert fingerprint.
- Runbook emergency rotation và cách rollback khi certificate chưa bị lộ.
- Đường nâng cấp/rollback khi controller/ACME policy thay đổi.

Không bàn giao chỉ bằng một link `kubectl get ingress`; nó không bao gồm DNS/CA/cloud LB và thời hạn.

---

## 23. TLS ở upstream, mutual TLS và ranh giới bảo mật

### 23.1. Downstream TLS vs upstream TLS

Trong tài liệu proxy, thường có:

- **Downstream:** Client → proxy/edge.
- **Upstream:** Proxy/edge → backend.

Nếu client gọi `https://app.example.test` và proxy terminate TLS, thì downstream đã mã hóa. Upstream **có thể HTTP** nếu không bật cấu hình backend TLS.

Ví dụ:

```text
Browser --HTTPS--> Gateway --HTTP--> Service demo-web:80
```

YAML HTTPRoute backendRefs `port: 80` **không tự xác định** kết nối upstream được TLS bảo vệ hay không nếu implementation/policy can thiệp; phải kiểm tra cấu hình protocol/backend TLS tương ứng.

### 23.2. Backend TLS và validation

Một policy backend TLS đúng thường cần:

1. Đích HTTPS port.
2. Hostname server certificate cần xác minh.
3. CA roots/trust anchors được cho phép.
4. SNI tới backend nếu cần.
5. Logic health checks và timeout cho TLS handshake.
6. Quy định khi backend certificate rotation.
7. Theo dõi expiry của certificate **backend** riêng với edge certificate.

Nếu backend certificate do CA nội bộ cấp, proxy phải được cấu hình tin CA đó theo policy. **Không tắt certificate verification upstream một cách mặc định** rồi tuyên bố end-to-end encryption có xác thực danh tính.

### 23.3. Gateway API `BackendTLSPolicy`

Gateway API có cơ chế policy cho TLS connection tới backend, ví dụ `BackendTLSPolicy` trên các phiên bản và implementations hỗ trợ.

Nó **không** đồng nghĩa với:

- Gateway listener certificateRef.
- Tự động cấp certificate backend.
- Tự động tạo mTLS.
- Mọi Gateway controller bắt buộc hỗ trợ cùng một feature set.

Trước khi cấu hình, xác nhận API version/schema và Gateway controller compatibility. Nếu implementation không hỗ trợ, sử dụng một giải pháp upstream TLS chính thức của vendor/provider, không tự gắn annotations từ controller khác.

### 23.4. Mutual TLS (mTLS)

mTLS yêu cầu **cả hai phía** xác thực certificate của nhau. Các mô hình khác nhau:

| Mô hình | Ai xác minh client certificate? | Ai sở hữu CA/client credentials? |
| --- | --- | --- |
| Browser/API client → ingress mTLS | Ingress/Gateway endpoint | Edge trust policy và client PKI |
| Gateway → backend mTLS | Backend xác minh Gateway client cert; Gateway xác minh backend cert | Platform/service PKI, proxy config |
| Service mesh mTLS | Sidecars/nodes/mesh dataplane | Mesh CA và workload identities |
| TLS passthrough mTLS | Backend trực tiếp | Application/backend PKI |

mTLS không mặc định bật chỉ vì Secret TLS server có `tls.crt/tls.key`. Cần trust roots, client certificates, certificate authentication policy và rotation của **cả hai phía**.

### 23.5. HSTS, redirect và TLS minimum version

Các hardening controls thường gồm:

- Redirect HTTP → HTTPS.
- TLS 1.2/1.3 theo client compatibility và security policy.
- Cipher suites/curves phù hợp.
- HSTS với `max-age` được chọn thận trọng.
- Từ chối weak protocols/ciphers.
- Theo dõi certificate trust/expiry.
- NetworkPolicy, WAF, auth và rate limiting theo mô hình bảo mật.

**Đừng bật HSTS `includeSubDomains` hoặc `preload` trên domain thật chỉ để học**: client/browser có thể giữ chính sách dài hạn và làm rollback HTTP khó hoặc bất khả thi trong thời gian áp dụng.

---

## 24. Quản lý Secret, RBAC, GitOps và phòng ngừa rò rỉ key

### 24.1. Private key trong Secret vẫn cần bảo vệ đầy đủ

Kubernetes Secret không phải kho bí mật “an toàn tuyệt đối theo mặc định”. Cần:

- RBAC least privilege cho Secret và namespace.
- Encryption at rest cho Secret trong etcd phù hợp policy.
- Phân quyền đọc cluster backups và audit log.
- Hạn chế quyền `exec`, debug và host access tới controller Pods.
- Không bật logging các trường `.data.tls.key`.
- Không đưa private keys vào Git, image layers, crash reports hoặc ticket.
- Rotate ngay theo incident plan khi nghi bị lộ.
- Tách certificate không nhạy cảm khỏi khóa riêng khi chia sẻ thông tin chẩn đoán.

### 24.2. `kubectl describe secret` khác `get -o yaml`

`kubectl describe secret` thường hiển thị type và kích thước keys, không in nguyên secret data. Tuy nhiên chính sách bảo mật vẫn phải kiểm soát quyền đọc metadata và các command logging.

`kubectl get secret -o yaml` trả `data` Base64, có thể giải mã thành key. Không copy nguyên output để nhờ hỗ trợ qua kênh chat hoặc log build.

### 24.3. GitOps không có nghĩa commit plaintext private key

Có thể lưu **Certificate manifest** trong Git:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: app-public-certificate
spec:
  secretName: app-public-tls
  dnsNames:
    - app.your-owned-domain.example
  issuerRef:
    name: approved-issuer
    kind: Issuer
```

Nhưng Secret được cert-manager tạo có private key, không nên đưa manifest chứa plaintext/Base64 key vào Git thông thường. Nếu tổ chức dùng SealedSecrets, SOPS hoặc secret operator, phải áp dụng khóa, quyền truy cập, audit và rotation theo quy trình riêng.

### 24.4. Quyền đọc Secret cho Gateway controller

Nếu GatewayClass/Gateway controller cần certificate Secret:

- Chỉ cấp quyền và reference phù hợp.
- Kiểm tra namespace policy/ReferenceGrant nếu dùng cross-namespace và implementation hỗ trợ.
- Tránh quyền Secret toàn cluster không cần thiết.
- Audit controller identity và Secret access nếu hệ thống hỗ trợ.
- Đảm bảo Secret rotation không bị một controller khác ghi đè.

Không đổi `allowedRoutes.from: All` rồi nghĩ đã giải quyết quyền dùng certificate Secret từ namespace khác; hai chức năng khác nhau.

### 24.5. Chứng chỉ wildcard có phạm vi ảnh hưởng lớn

Một private key của `*.example.com` có thể đại diện cho nhiều hostname dưới domain đó. Nếu bị lộ, ảnh hưởng có thể rộng hơn key cho một ứng dụng đơn lẻ.

Ưu tiên:

- Giới hạn SAN/wildcard theo yêu cầu thật.
- Không dùng cùng wildcard key cho dev/staging/prod nếu không có lý do và kiểm soát.
- Hạn chế số controller/namespace giữ cùng key.
- Có emergency rotation và certificate inventory.
- Không để token DNS-01 solver có quyền ghi toàn bộ DNS zones nếu có thể giới hạn.

---

## 25. Troubleshooting theo lớp: từ DNS đến backend

### 25.1. Ma trận triệu chứng

| Triệu chứng | Lớp đáng kiểm tra | Bằng chứng/gợi ý |
| --- | --- | --- |
| DNS không resolve domain | DNS/public-private zone | `dig`/`nslookup`, CNAME/A/AAAA, DNS owner |
| TCP port 443 timeout | LB/firewall/network | Address, listener, security groups, routes |
| Ingress không có endpoint | Controller/LB reconciliation | IngressClass, controller logs, ADDRESS/status |
| Gateway `Accepted=False` | Gateway API config | GatewayClass, listener, conditions |
| HTTPRoute `ResolvedRefs=False` | References/backend | Service name/port, namespace, ReferenceGrant |
| TLS default certificate | SNI/Secret/controller | Correct SNI, listener hostname, cert ref, reload |
| Certificate hostname mismatch | SAN/SNI | URL hostname, leaf SAN, `--servername` |
| Certificate expired | Lifecycle | `notAfter`, renewal owner, edge fingerprint |
| Certificate not yet valid | Time/clock | `notBefore`, NTP, issuance timing |
| Unknown issuer/chain error | CA/trust/chain | Intermediate certificates, client trust store |
| Secret missing | Namespace/name | Ingress/Gateway ref và Secret existence |
| Secret wrong type/keys | Secret content | `kubernetes.io/tls`, `tls.crt`, `tls.key` |
| Key không khớp cert | TLS material | So public key digests, controller logs |
| TLS handshake protocol/cipher failure | TLS policy | Client/server versions, cipher suites |
| HTTPS verify thành công nhưng `404` | HTTP host/path routing | Ingress rules/HTTPRoute hostnames/matches |
| HTTPS verify thành công nhưng `502/503` | Service/backend | EndpointSlice, Pod readiness, targetPort |
| cert-manager `Ready=False` | Issuer/validation | CertificateRequest, Order/Challenge, Events |
| HTTP-01 pending | Reachability challenge | DNS, port 80, solver ingress class, redirect/WAF |
| DNS-01 pending | DNS permission/propagation | TXT record, credentials, delegation, CAA |
| Secret mới nhưng endpoint cert cũ | Reload hoặc LB termination khác | Fingerprint Secret vs public endpoint |
| Client mTLS rejected | Trust/client cert policy | Client cert, CA roots, SAN/EKU/expiry |
| Upstream TLS failure | Gateway → backend | Backend SNI, CA validation, port, policy |

### 25.2. Bộ lệnh chẩn đoán chuẩn

```bash
kubectl config current-context

kubectl -n tls-edge-lab get secret demo-tls
kubectl -n tls-edge-lab get ingress demo-edge -o yaml
kubectl -n tls-edge-lab describe ingress demo-edge

kubectl -n tls-edge-lab get service demo-web
kubectl -n tls-edge-lab get pods -l app=demo-web -o wide
kubectl -n tls-edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web

kubectl -n tls-edge-lab get events \
  --sort-by=.lastTimestamp
```

Nếu dùng Gateway:

```bash
kubectl -n tls-edge-lab get gateway,httproute
kubectl -n tls-edge-lab describe gateway demo-gateway
kubectl -n tls-edge-lab describe httproute demo-https-route
```

Nếu dùng cert-manager:

```bash
kubectl -n tls-edge-lab get certificate,certificaterequest

kubectl -n tls-edge-lab describe certificate app-public-certificate

kubectl -n tls-edge-lab get orders,challenges
```

Chỉ sử dụng những resource tồn tại trong cluster và bạn có quyền đọc; không cần cài công cụ lên production chỉ để chạy lệnh điều tra.

### 25.3. Cây quyết định

```mermaid
flowchart TD
    A["Client truy cập HTTPS lỗi"] --> B{"DNS và TCP:443 reachable?"}
    B -->|Không| C["DNS, LB address, firewall, routing"]
    B -->|Có| D{"TLS certificate verification thành công?"}
    D -->|Không| E["SNI, SAN, expiry, chain, Secret, edge cert store"]
    D -->|Có| F{"HTTP status?"}
    F -->|"404 / wrong host"| G["Ingress rule / HTTPRoute host/path"]
    F -->|"502 / 503"| H["Service selector, EndpointSlice, Pod readiness"]
    F -->|"200 nhưng app lỗi"| I["App logs, auth, application SLO"]
    E --> J{"Secret đã mới, edge vẫn cũ?"}
    J -->|Có| K["Controller reload, wrong ref, cloud LB termination"]
    J -->|Không| L["Issuer/ACME workflow và certificate content"]
```

### 25.4. TLS error cần nhìn từ phía client thật

Một server có thể phục vụ certificate sai mà backend HTTP vẫn chạy. Những kết quả như:

```text
curl: SSL certificate problem: certificate has expired
curl: SSL: no alternative certificate subject name matches...
```

là các ví dụ triệu chứng. Error text cụ thể tùy curl/OpenSSL/browser/OS.

**Không chữa hostname mismatch bằng cách thêm `-k` vào client production.** Cần phát hành certificate SAN đúng, sửa DNS/SNI hoặc controller binding.

### 25.5. Gateway condition True nhưng request vẫn lỗi

Một Gateway/HTTPRoute condition `Accepted=True` có thể chỉ cho thấy **controller chấp nhận cấu hình**. Nếu LB chưa được provision, DNS trỏ sai IP hoặc certificate ở một edge layer khác đã hết hạn, client vẫn lỗi.

Khi debug Gateway, phân biệt:

- API reference resolution.
- Listener programmed và address assignment.
- Route attachment/hostname matching.
- Actual Service endpoints.
- External networking và certificate verification.

Không dừng điều tra ở một dấu `True`.

---

## 26. Các sự cố thực tế và runbook ứng phó

### 26.1. Tình huống A — Ingress TLS Secret không tồn tại

**Triệu chứng:** Ingress được tạo, controller ghi lỗi lookup `demo-tls` hoặc phục vụ default certificate.

**Nguyên nhân thường gặp:** Secret khác namespace, sai tên, chưa được cấp hoặc bị xóa.

**Các bước:**

```bash
kubectl -n tls-edge-lab get ingress demo-edge \
  -o jsonpath='{.spec.tls[0].secretName}{"\n"}'

kubectl -n tls-edge-lab get secret demo-tls
```

Xác minh Secret `type`, keys và controller permissions; không copy Secret từ production namespace sang namespace lab.

### 26.2. Tình huống B — Certificate đã renew nhưng khách hàng vẫn thấy expired

**Triệu chứng:** `Certificate.status.Ready=True`, Secret certificate mới, nhưng external `openssl s_client` vẫn thấy leaf cũ.

**Ưu tiên kiểm tra:**

1. Domain DNS thật trỏ tới LB nào?
2. TLS terminate tại cloud LB hay ingress/Gateway?
3. Ingress/Gateway listener đang tham chiếu Secret nào?
4. Controller có reconcile watch Secret mới không?
5. LB có nhiều replicas/regions đang phục vụ certificate khác nhau không?
6. Có proxy/CDN khác ở phía trước sở hữu certificate riêng không?

**Không tạo thêm CertificateRequest thủ công liên tục** khi chưa biết edge có sử dụng Secret đó.

### 26.3. Tình huống C — ACME HTTP-01 không qua validation

Nguyên nhân khả dĩ:

- Domain chưa trỏ tới đúng external endpoint.
- Port 80 bị firewall/WAF chặn.
- Solver IngressClass không được controller xử lý.
- Redirect/rewrite làm `/.well-known/acme-challenge/` không trả đúng nội dung.
- IPv6 AAAA record trỏ tới endpoint khác.
- DNS chưa propagate hoặc CDN thay response.

Kiểm tra Challenge Events, resolver public và HTTP path từ bên ngoài bằng cách được cho phép. Không vô hiệu hóa toàn bộ WAF/authorization trên production lâu dài để xin cert; cấu hình ngoại lệ tối thiểu cho challenge khi cần.

### 26.4. Tình huống D — DNS-01 stuck pending

Cần xem:

- DNS API credentials của solver có đúng scope/quyền không?
- TXT record thực được tạo tại authoritative zone nào?
- Delegation/CNAME tới challenge zone có đúng không?
- TTL/propagation và split-horizon DNS.
- CAA records có cho phép CA phát hành không?
- Có nhiều TXT tokens cùng tên do concurrent orders không?
- ACME server trả lỗi gì và retry window thế nào?

**Không chia sẻ DNS provider tokens** trong chat/log khi cần hỗ trợ. Nếu token bị nghi lộ, rotate credential theo incident response.

### 26.5. Tình huống E — Một hostname trả default certificate

Có thể:

- SNI chưa khớp listener host.
- Secret ref sai namespace/name.
- Controller chưa nạp Secret.
- Hostname không thuộc SAN của certificate.
- Cloud LB hoặc CDN đang terminate trước proxy.
- Nhiều Ingress/Routes cùng host/path gây conflict theo controller policy.

Luôn kiểm tra với `-servername app.example.test` hoặc `curl --resolve` đúng hostname, rồi so fingerprint ở endpoint và Secret.

### 26.6. Tình huống F — Key bị nghi rò rỉ

Đây là **security incident**, không phải một hoạt động renewal thông thường:

1. Kích hoạt quy trình incident, xác định phạm vi key đã lộ.
2. Ngăn tiếp tục lộ key qua repository, logs, backups hoặc quyền truy cập quá rộng.
3. Phát hành certificate mới với **private key mới** từ nguồn tin cậy.
4. Thay tại mọi termination point liên quan (Ingress, Gateway, LB, app).
5. Xác minh tất cả client thấy cert mới và HTTPS hoạt động.
6. Thu hồi certificate cũ nếu CA/quy trình hỗ trợ; hiểu giới hạn thu hồi/OCSP/CRL ở client.
7. Audit mọi nơi dùng chung key, xử lý DNS/provider tokens nếu bị liên quan.
8. Ghi lại root cause và cải thiện secret distribution/rotation.

**Không rollback về private key cũ bị nghi lộ** chỉ để phục hồi nhanh nếu chưa được incident lead đánh giá.

### 26.7. Tình huống G — TLS downstream tốt nhưng upstream plaintext bị policy chặn

Một kiểm toán yêu cầu encryption in transit từ edge tới backend. Ingress hiện terminate HTTPS rồi chuyển HTTP tới Service.

Hướng xử lý:

- Xác định trust boundary và traffic path thật.
- Cấp certificate backend đáng tin.
- Cấu hình upstream HTTPS + CA/SNI validation bằng cơ chế controller hỗ trợ.
- Cân nhắc mTLS/service mesh nếu policy yêu cầu workload identity.
- Kiểm tra latency, health checks và certificate renewal của **cả hai hops**.
- Không tuyên bố đã đạt compliance chỉ vì browser có biểu tượng ổ khóa.

---

## 27. Chiến lược release/rollback certificate và GitOps

### 27.1. Kế hoạch release an toàn

Trước khi release:

- Certificate mới đã được cấp và SAN/chain/key match đúng.
- Thời điểm `notBefore` đã đến và client clocks trong phạm vi chấp nhận.
- Controller/LB hỗ trợ nạp certificate mới mà không rơi vào default cert ngoài ý muốn.
- DNS đã trỏ tới đúng endpoint và có khả năng test qua `--resolve`.
- Ingress/Gateway listeners, HTTPRoutes và backend Service không bị xung đột.
- Có phương án rollback nếu certificate mới lỗi và **khóa cũ không bị nghi lộ**.
- Đã chuẩn bị external synthetic test và alert.

Trong khi release:

1. Apply Certificate/Secret/managed cloud cert qua nguồn được phê duyệt.
2. Chờ issuer/Secret cập nhật, kiểm tra fingerprint.
3. Quan sát controller reconciliation/conditions.
4. Test HTTPS đúng hostname qua từng endpoint/region khi cần.
5. Test HTTP host/path, Service endpoint và ứng dụng.
6. Kiểm tra browser/API client trust trên môi trường mục tiêu.
7. Ghi bản cert đang được phục vụ và ngày hết hạn.
8. Theo dõi sau release, không ngừng tại `kubectl apply succeeded`.

### 27.2. Khi nào rollback certificate hợp lý?

Nếu certificate mới sai SAN hoặc chain, còn cert cũ vẫn hợp lệ, private key chưa lộ và organizational policy cho phép, có thể quay lại **phiên bản certificate cũ** như một biện pháp giảm tác động ngắn hạn.

Nếu key cũ đã bị lộ hoặc cert cũ hết hạn/thu hồi, rollback có thể tạo rủi ro lớn hơn. Khi đó cần **fail-forward** bằng certificate mới an toàn, phối hợp PKI/security.

Rollback certificate **không** tự sửa DNS, HTTPRoute, backend TLS hoặc app authorization sai.

### 27.3. Tránh drift giữa Git và Secret controller

GitOps có thể quản lý `Ingress`, `Gateway`, `HTTPRoute`, `Certificate` YAML. Secret do cert-manager tạo là **runtime-managed artifact**.

Nếu GitOps pipeline cũng apply một Secret cũ từ repository, nó có thể ghi đè certificate đã renew. Phải cấu hình ownership/exclusion rõ để:

```text
GitOps → desired Certificate + Ingress/Gateway
cert-manager → desired TLS Secret data
controller → listener runtime
```

Không có hai nguồn ghi `data.tls.key`/`tls.crt` tranh nhau.

### 27.4. Test vòng đời trước hạn thật

Một hệ thống có certificate valid hôm nay chưa chắc sẽ renew được tháng sau. Trên staging/controlled environment:

- Kiểm tra issuer credentials và domain challenge.
- Kiểm tra alert/metric khi certificate gần hạn.
- Thử renewal theo quy trình controller hỗ trợ, không liên tục ép production issuance.
- Kiểm tra key rotation và Secret distribution.
- Kiểm tra endpoint external nhìn thấy certificate mới.
- Xác minh rollback/fail-forward runbook và người trực ca có quyền thực thi.

---

## 28. Checklist production: phát hành, gia hạn và an toàn TLS

### 28.1. Trước khi đưa HTTPS vào hoạt động

| Hạng mục | Kiểm tra |
| --- | --- |
| Domain | Có owner, DNS đúng, SAN bao phủ hostname |
| Certificate | CA tin cậy, chain đầy đủ, key match, notBefore/notAfter hợp lệ |
| Private key | Không commit Git/log, lưu Secret/store an toàn, RBAC tối thiểu |
| Termination | Ghi rõ Cloud LB, Ingress, Gateway hoặc application |
| Controller | IngressClass/GatewayClass/implementation đúng và khỏe |
| Namespace | Ingress/Secret cùng namespace; Gateway reference policy hợp lệ |
| Backend | Service port/EndpointSlice/Pod readiness đúng |
| TLS policy | Protocol/ciphers theo policy và client compatibility |
| HTTP redirect | Được cấu hình, test HTTP/HTTPS, ACME challenge không bị chặn |
| Upstream security | Xác định HTTP hay HTTPS tới Pod, trust boundary và mTLS nếu cần |
| Certificate source | Có một owner: cert-manager/cloud/manual PKI |
| Renewal | Issuer/ACME workflow/credentials hoạt động, có kế hoạch tự động |
| Monitoring | Expiry + issuance errors + edge served cert + synthetic TLS |
| Incident | Có runbook rotate key, revoke/fail-forward, on-call owner |
| Rollback | Điều kiện rollback và nguy cơ key compromise được đánh giá |

### 28.2. Trong rollout

```text
1. Xác nhận DNS/route target và certificate owner
2. Xem Certificate/Secret metadata, kiểm tra SAN, chain, notAfter
3. Xem Ingress/Gateway refs và controller conditions
4. Chờ controller/LB nạp certificate
5. Test HTTPS đúng hostname/SNI với trust validation
6. Test HTTP route tới Service/backend
7. So fingerprint certificate tại edge và bản dự kiến
8. Kiểm tra redirect/HSTS/MTLS/upstream security nếu được yêu cầu
9. Ghi change evidence, alerting và thời hạn mới
```

### 28.3. Trong vận hành

- Theo dõi expiry liên tục, không chỉ trước mỗi release.
- Giám sát cert-manager/issuer hoặc cloud certificate renewal status.
- Xác minh từ ngoài cluster qua DNS public/private đúng ngữ cảnh.
- Giữ thông tin owner và escalation luôn cập nhật.
- Rotate credentials DNS/CA và leaf private keys theo policy.
- Test kế hoạch thay certificate khi key lộ hoặc CA trust thay đổi.
- Không bật `--insecure` trong ứng dụng để “giải quyết” lỗi CA.
- Không sao chép cùng wildcard private key tràn lan.
- Kiểm tra hệ thống có nhiều TLS termination points sau thay đổi topology.
- Đảm bảo backend/server cert renewal cũng được quản lý nếu dùng re-encryption/mTLS.

---

## 29. Câu hỏi tự đánh giá

**1. TLS termination là gì?**  
Là điểm kết thúc TLS session để một proxy/server có thể giải mã và xử lý dữ liệu. Sau đó có thể gửi HTTP plaintext hoặc tạo một TLS session mới tới upstream.

**2. `Ingress.spec.tls[].secretName` có tự xin certificate từ CA không?**  
Không. Nó tham chiếu TLS Secret sẵn có, còn issuance/renewal cần cert-manager/cloud PKI hoặc quy trình tương đương.

**3. Secret TLS chuẩn có những key gì?**  
`tls.crt` chứa certificate/chain, `tls.key` chứa private key, và Secret thường có `type: kubernetes.io/tls`.

**4. Tại sao Base64 của `tls.key` không được xem là bảo mật?**  
Vì bất kỳ ai có bytes Base64 đều có thể giải mã thành private key.

**5. Host header và SNI có giống nhau không?**  
Không. SNI được gửi ở TLS handshake để chọn cert, Host/:authority dùng cho routing HTTP sau termination.

**6. Certificate cho `api.example.com` có tự hợp lệ với `admin.example.com` không?**  
Không nếu SAN không phủ hostname đó theo quy tắc matching.

**7. `*.example.com` có phủ `example.com` không?**  
Thường không. Wildcard một cấp không tự phủ apex domain hoặc nhiều cấp.

**8. TLS ở ingress có tự mã hóa lưu lượng tới Pod không?**  
Không. Backend có thể nhận HTTP plaintext; muốn re-encryption phải cấu hình TLS upstream.

**9. `IngressClass` dùng để làm gì?**  
Chọn controller/implementation xử lý Ingress theo contract của cluster.

**10. Gateway API resource nào tham chiếu certificate Secret cho HTTPS termination?**  
Thông thường là `Gateway` listener `tls.certificateRefs`, không phải HTTPRoute trong mô hình cơ bản.

**11. `allowedRoutes.namespaces.from: Same` cấp quyền Secret cross-namespace không?**  
Không. Nó điều khiển phạm vi Route attachment; certificate references có quy tắc/permissions riêng.

**12. HTTP-01 cần điều kiện nào?**  
CA truy cập được challenge HTTP theo hostname/path/cổng phù hợp, DNS và solver route đúng.

**13. DNS-01 có thể dùng cho wildcard certificate không?**  
Có nếu CA/solver hỗ trợ và DNS validation đúng; cần bảo vệ DNS provider credentials.

**14. Tại sao không dùng public CA cho `app.example.test` trong lab?**  
Đó là tên miền thử nghiệm không thuộc domain public do người học sở hữu; dùng tự ký/trust cục bộ.

**15. `Certificate Ready=True` có chứng minh external LB đang phục vụ cert mới không?**  
Không. Cần kiểm tra listener/LB thực với hostname/SNI/fingerprint và trust.

**16. Secret đã cập nhật nhưng client thấy cert cũ; nên xem đâu?**  
Termination point thực, controller reload, Secret reference, DNS/CDN/cloud LB và endpoint fingerprint.

**17. `curl -k` có thể dùng làm kết quả chứng minh HTTPS an toàn không?**  
Không. `-k` bỏ qua certificate verification, che nhiều lỗi TLS security.

**18. Khi private key bị nghi lộ, có nên rollback về key cũ không?**  
Không mặc định; cần incident process, key mới, cert mới và thu hồi key cũ nếu phù hợp.

**19. mTLS khác TLS server authentication ra sao?**  
mTLS yêu cầu cả client và server xác thực certificate của nhau theo trust policy.

**20. `BackendTLSPolicy` thay thế certificate trên Gateway listener không?**  
Không. Nó liên quan TLS kết nối upstream ở các implementations hỗ trợ, khác certificate downstream của listener.

**21. Vì sao Ingress trả HTTP 503 sau khi TLS xác minh tốt?**  
Có thể backend Service không có EndpointSlice Ready, Pod/port/network lỗi; TLS đã thành công ở lớp trước.

**22. Nếu chỉ kiểm tra `kubectl get secret`, còn thiếu điều gì?**  
Chưa biết controller đã nạp cert, LB đang phục vụ cert nào, hostname/trust chain client có hợp lệ không.

**23. Ai chịu trách nhiệm gia hạn certificate?**  
Phải theo ownership đã phân công: có thể platform/cert-manager, cloud LB team, PKI hoặc app team. Kubernetes không tự đảm nhận tất cả.

**24. Có thể dùng một wildcard TLS Secret cho mọi namespace không?**  
Cần review security/namespace reference/secret distribution; copy key rộng làm tăng blast radius khi lộ.

**25. HSTS có nên bật ngay với `preload` trên production domain khi đang thử HTTPS không?**  
Không. Chính sách dài hạn có thể làm rollback khó; phải đánh giá kỹ toàn bộ subdomains và khả năng duy trì HTTPS.

---

## 30. Kết luận, bảng ghi nhớ và cleanup lab

### 30.1. Bảng tóm tắt

| Khái niệm | Điều phải nhớ |
| --- | --- |
| TLS termination | Điểm giải mã TLS; không tự mã hóa mọi hop phía sau |
| SNI | Tên miền client gửi trong TLS handshake để chọn cert |
| SAN | Hostnames mà certificate được phép xác thực |
| `tls.crt` | Leaf certificate và intermediate chain phù hợp |
| `tls.key` | Private key cần RBAC/secret protection |
| Ingress TLS | `spec.tls.hosts`, `secretName`, IngressClass và HTTP rules |
| Gateway HTTPS | Listener `protocol: HTTPS`, `tls.certificateRefs` + HTTPRoute |
| Cloud LB termination | Certificate client nhìn thấy có thể ở cloud store ngoài cluster |
| TLS passthrough | Backend giữ TLS session và private key; L7 edge không giải mã HTTP |
| Re-encryption | Proxy terminate TLS client rồi tạo TLS mới tới backend |
| cert-manager | Addon tự động hóa Certificate/Issuer/Secret, không mặc định có sẵn |
| ACME HTTP-01 | Domain validation qua HTTP challenge |
| ACME DNS-01 | Domain validation qua TXT record, có thể phù hợp wildcard |
| Renewal | Cấp cert mới và phân phối đến đúng termination point |
| Rotation | Thay certificate và có thể thay private key theo policy |
| External verification | Kiểm hostname, SNI, SAN, chain, expiry, certificate thực đang served |
| Ownership | Một team/role cụ thể chịu issuance, reload, monitoring và incident |
| Secret security | Base64 không bảo mật; không đưa private key vào Git/log |
| Troubleshooting | Phân lớp DNS → LB/TCP → TLS → host/path → Service → Pod |

### 30.2. Dọn tài nguyên lab

Trước tiên kiểm tra context và mọi tài nguyên trong namespace:

```bash
kubectl config current-context

kubectl -n tls-edge-lab get deployments,services,ingresses
kubectl -n tls-edge-lab get gateways,httproutes
kubectl -n tls-edge-lab get secrets
```

Nếu Gateway API CRDs chưa có, lệnh `get gateways,httproutes` có thể báo resource không tồn tại; bỏ qua loại resource không được cài.

Xóa **chỉ những đối tượng lab** đã biết nếu muốn giữ namespace:

```bash
kubectl -n tls-edge-lab delete ingress demo-edge \
  --ignore-not-found

kubectl -n tls-edge-lab delete deployment demo-web \
  --ignore-not-found

kubectl -n tls-edge-lab delete service demo-web \
  --ignore-not-found

kubectl -n tls-edge-lab delete secret demo-tls \
  --ignore-not-found
```

Nếu Gateway đã tạo, xóa Gateway và HTTPRoute **theo đúng phiên bản API/permission của cluster**:

```bash
kubectl -n tls-edge-lab delete httproute demo-https-route \
  --ignore-not-found

kubectl -n tls-edge-lab delete gateway demo-gateway \
  --ignore-not-found
```

Nếu Certificate `app-public-certificate` đã được tạo trong lab có cert-manager, **kiểm tra owner và Secret lifecycle** trước khi xóa. Certificate có thể bị controller tái tạo/thu hồi tài nguyên theo cấu hình, nên không xóa tùy tiện certificate thật của ứng dụng.

Nếu namespace **chỉ thuộc lab này** và không có tài nguyên người khác:

```bash
kubectl delete namespace tls-edge-lab
```

Không xóa namespace dùng chung/production. Xóa Secret Kubernetes cũng **không bảo đảm mọi bản sao private key trong backups, cloud cert store hoặc bên ngoài đã được thu hồi**. Quản lý/xóa `tls.key` ở máy cá nhân theo policy lưu trữ khóa của tổ chức; đừng upload key để hỏi hỗ trợ.

### 30.3. Quy trình quyết định khi triển khai TLS production

```text
1. Vẽ chính xác client → DNS/CDN/LB → Gateway/Ingress → Service → Pod
2. Xác định mỗi điểm TLS terminate, passthrough hoặc re-encrypt
3. Chọn owner certificate/private key cho từng TLS session
4. Kiểm tra SAN, chain, validity, trust roots và backend TLS policy
5. Chọn nguồn cấp: cert-manager, cloud managed cert hoặc PKI chính thức
6. Thiết lập issuance/ACME DNS/HTTP validation, Secret ownership, RBAC
7. Review Ingress/Gateway listeners, Route/backend refs và DNS
8. Kiểm chứng từ client thật bằng đúng SNI/hostname, không dùng -k
9. Giám sát expiry, renewal failure, certificate được phục vụ và app SLO
10. Thử rotation, fail-forward, key compromise response và ownership handoff
```

**Kết luận:** Trong Kubernetes, một Ingress/Gateway HTTPS an toàn phải có **đường đi TLS được thiết kế rõ**, certificate có SAN/chain/expiry phù hợp và private key được bảo vệ. `Secret` chỉ lưu vật liệu TLS; `Ingress` và `Gateway` chỉ tham chiếu/configure listener; **controller hoặc cloud LB mới thực sự phục vụ HTTPS**. Gia hạn không diễn ra tự động chỉ vì đã tạo Secret: cần cert-manager, cloud certificate service hoặc quy trình PKI có owner, theo dõi lỗi và thử rotation. Tiêu chí cuối cùng luôn là **client ở đường mạng thật xác minh được certificate mới qua đúng hostname/SNI và ứng dụng vẫn phục vụ đúng SLO**.

### Tài liệu tham khảo

- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — Ingress, TLS và yêu cầu controller.
- [Kubernetes Ingress API](https://kubernetes.io/docs/reference/kubernetes-api/service-resources/ingress-v1/) — `Ingress.spec.tls`, `rules` và backend service.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — TLS Secret type, key fields và security.
- [Kubernetes Gateway API](https://gateway-api.sigs.k8s.io/) — GatewayClass, Gateway, Routes và TLS listeners.
- [Gateway API TLS Guide](https://gateway-api.sigs.k8s.io/guides/tls/) — Terminate/passthrough và certificate references.
- [Gateway API HTTP Routing](https://gateway-api.sigs.k8s.io/guides/http-routing/) — HTTPRoute host/path/backend refs.
- [cert-manager Documentation](https://cert-manager.io/docs/) — Issuers, Certificates và automation.
- [cert-manager Certificate Resource](https://cert-manager.io/docs/usage/certificate/) — Certificate spec, renewal và Secret ownership.
- [cert-manager ACME Configuration](https://cert-manager.io/docs/configuration/acme/) — ACME issuers, HTTP-01/DNS-01 solvers.
- [Let's Encrypt Challenge Types](https://letsencrypt.org/docs/challenge-types/) — HTTP-01 và DNS-01.
- [RFC 8555 — ACME](https://www.rfc-editor.org/rfc/rfc8555) — Automatic Certificate Management Environment.
- [RFC 6066 — TLS SNI](https://www.rfc-editor.org/rfc/rfc6066) — Server Name Indication.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS phiên bản hiện đại.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Phân quyền truy cập TLS Secrets và controllers.
