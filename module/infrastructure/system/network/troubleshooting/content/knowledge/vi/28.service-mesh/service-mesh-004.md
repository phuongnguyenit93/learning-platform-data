# Khoanh vùng lỗi mTLS, danh tính workload và chứng thư

Một API trong Kubernetes đột nhiên trả `503` qua service mesh sau khi đội nền tảng chuyển một namespace sang mTLS nghiêm ngặt. Pod vẫn `Running` và `Ready`, DNS trả đúng ClusterIP, TCP tới service port có thể thiết lập, nhưng proxy của client ghi lỗi kết nối upstream. Một nhóm kết luận “chứng thư hết hạn”, nhóm khác muốn tắt mTLS để dịch vụ chạy lại. Cả hai kết luận đều **chưa đủ bằng chứng**: mTLS có thể bị lỗi do bên gửi không dùng TLS, chứng thư sai trust domain hoặc đã hết hạn, chính sách quyền truy cập, đường đi bỏ qua proxy, sự cố phân phối cấu hình, hoặc ứng dụng/endpoint hoàn toàn không liên quan đến TLS.

Bài thuộc chương **Service mesh** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình từ **triệu chứng → phạm vi ảnh hưởng → DNS/IP/routing/TCP → mTLS/chứng thư/danh tính workload → chính sách ủy quyền → HTTP/gRPC và backend**, dùng packet capture, log proxy, trạng thái control plane và số liệu đồng thời để **khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán**.

> **Phạm vi minh họa:** Các namespace `shop`, `ops`, Service `orders.shop.svc.cluster.local`, các Pod/service account và địa chỉ `192.0.2.10`, `198.51.100.20`, `10.244.2.17` chỉ là ví dụ. Cú pháp và đường dẫn của Istio, Linkerd, Envoy, SPIFFE/SPIRE, cert-manager phụ thuộc phiên bản, mode và quyền. Mọi lệnh `kubectl`/`istioctl`/`linkerd` có tính quan sát chỉ được thực hiện trên cluster đã được cấp phép. **Không in/export private key hoặc nội dung Secret vào ticket, không tự tắt mTLS, xóa policy, sửa trust bundle, restart hàng loạt proxy, tạo debug Pod hay thu payload sản xuất khi chưa được duyệt.**

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ đúng **client app → outbound proxy/ztunnel → network → inbound proxy/ztunnel/waypoint → server app**, chỉ rõ đoạn nào có mTLS, đoạn nào có thể plaintext và trường hợp nào bypass mesh.
2. Phân biệt **TLS một chiều**, **mutual TLS (mTLS)**, **workload identity**, **SPIFFE ID**, **trust domain**, **CA/trust anchor**, **certificate chain**, **SAN**, **SNI** và chính sách authorization.
3. Đọc X.509 certificate ở mức cần cho mTLS: `subjectAltName`, thời hạn `notBefore/notAfter`, issuer, chuỗi ký, key usage/EKU và identity mapping, không nhầm DNS SAN với URI SAN.
4. Phân biệt lỗi **không có listener/route, TCP reset/timeout, TLS alert, xác minh peer thất bại, RBAC denied, HTTP 404/503/504** theo chặng.
5. Kiểm **PeerAuthentication, DestinationRule, AuthorizationPolicy** trong Istio và đối chiếu trạng thái listener/cluster/secret ở Envoy bằng công cụ read-only.
6. Nhận diện tác động của **SDS/certificate rotation, clock skew, CA rollover, trust bundle không đồng bộ, workload service account thay đổi và trust-domain migration**.
7. So sánh mô hình **Istio sidecar, Istio ambient và Linkerd** để tránh tìm sai proxy hoặc áp giả định một implementation cho mọi mesh.
8. Thiết kế phép kiểm **từ đúng nguồn bị lỗi, đúng service/port/SNI, cả chiều request/response**, với đối chứng nguồn tốt, Pod gốc và gateway.
9. Ghi một kết luận kỹ thuật có **bằng chứng, giới hạn quan sát, thay đổi có chủ sở hữu và hậu kiểm bảo mật**.

## 2. Bắt đầu từ đường đi thực: mTLS nằm ở đâu?

### 2.1. Service mesh không làm TLS xuất hiện trên mọi hop

Trong mô hình **sidecar proxy** điển hình, ứng dụng gửi request tới service name bình thường. Traffic có thể bị chuyển vào proxy outbound của Pod nguồn, proxy đó thực hiện mTLS tới proxy inbound Pod đích; inbound proxy sau đó chuyển request tới ứng dụng trên localhost/PodIP theo cấu hình. Kết quả là **mTLS giữa proxies**, không nhất thiết là TLS từ code của ứng dụng đến code của ứng dụng.

```text
Client Pod                                               Server Pod
+-------------------+                          +---------------------+
| client app        |                          | server app          |
| HTTP/gRPC client  |                          | HTTP :8080          |
|       |           |                          |        ^            |
|       v           |                          |        |            |
| outbound sidecar  | -- mTLS over network --> | inbound sidecar     |
+-------------------+                          +---------------------+
          ^                                             ^
     policy/route                                  cert/identity
     clusters/EDS                                  authn + RBAC
          \______________ mesh control plane __________/
               service discovery + config + SDS
```

**Không được suy rằng “ứng dụng có HTTPS” đồng nghĩa “mesh mTLS đã chạy”.** Ứng dụng có thể dùng HTTPS tới gateway nhưng giữa proxy–proxy không dùng mesh mTLS; hoặc ứng dụng gửi HTTP nội bộ nhưng giữa proxies vẫn có mTLS đầy đủ. Một Pod không được inject sidecar hoặc một cổng bị loại khỏi interception có thể đi **đường ngoài mesh**.

### 2.2. Bốn đường dễ nhầm trong cùng hệ thống

| Đường | Mã hóa/xác thực có thể xảy ra | Cần quan sát |
|---|---|---|
| Client app → outbound proxy cùng Pod | Thường plaintext hoặc protocol gốc, tùy interception | Redirect/routing, listener, local app socket |
| Outbound proxy → inbound proxy | Mesh mTLS nếu workload và policy thống nhất | Client identity, server identity, trust bundle, TLS handshake |
| Inbound proxy → server app cùng Pod | Có thể plaintext hoặc TLS ứng dụng; khác mesh mTLS | Destination socket, app logs, readiness |
| Browser ngoài → ingress gateway → mesh workload | TLS ngoài kết thúc/passthrough tại gateway; hop gateway→backend có thể mesh mTLS | Gateway SNI/cert, route, workload identity của gateway |

Ở **Istio ambient**, một luồng có thể đi qua **ztunnel** và (nếu dùng xử lý L7) **waypoint**, thay vì Envoy sidecar nằm trong từng Pod. Phải tìm đúng đường L4/L7 trong mode đó. Ở **Linkerd**, proxy, identity service và policy models khác Istio; cùng từ “mTLS” không có nghĩa cùng loại CRD/cổng admin.

### 2.3. Triệu chứng đầu tiên phải gắn với điểm quan sát

Viết “Pod `checkout` trong namespace `shop` gọi `orders.shop.svc.cluster.local:8080` lúc 10:32:14+07, nhận HTTP 503 từ outbound proxy, request ID X; client `billing` gọi cùng endpoint vẫn 200” sẽ giúp điều tra hơn câu “mesh bị lỗi”. Phải biết proxy nào **phát 503**, đã thử đến upstream chưa, TCP/TLS đã thành công hay chưa và backend có thực nhận request không.

## 3. TLS một chiều và mutual TLS: ai chứng minh điều gì?

### 3.1. One-way TLS

Trong TLS server authentication thông thường, **server đưa certificate chain**, client kiểm chuỗi CA, thời hạn và tên server mong đợi (DNS/IP SAN hoặc danh tính theo ứng dụng). Client có thể không có certificate riêng. Đây là TLS phổ biến giữa browser và HTTPS site.

### 3.2. mTLS yêu cầu xác thực cả hai chiều

Với mTLS, **client cũng đưa chứng thư hoặc thực hiện cơ chế xác thực peer được thiết kế** để server xác nhận client identity; trong mesh, danh tính thường gắn vào workload/service account thay vì user đăng nhập cuối cùng.

```text
Client proxy                              Server proxy
   | ------ TLS ClientHello ------------> |
   | <----- ServerHello + certificate ----|
   | (verify trusted server identity)     |
   | <----- CertificateRequest (mTLS) ----|
   | ------ client certificate ----------> |
   | (server verifies client identity)    |
   | ===== authenticated secure channel ==|
   | ---------- HTTP/gRPC bytes --------> |
```

Sơ đồ chỉ mô tả logic, **không phải thứ tự message chính xác của mọi TLS 1.2/1.3 handshake**. Trong TLS 1.3, nhiều handshake messages sau ServerHello được mã hóa; passive packet capture không đọc được hết certificate/alert trong mọi trường hợp. mTLS thành công khẳng định **hai bên xác thực danh tính kỹ thuật phù hợp**, không chứng minh request có quyền thao tác nghiệp vụ.

### 3.3. Xác thực khác ủy quyền

- **Authentication:** peer có chứng minh identity hợp lệ theo trust policy không?
- **Authorization:** identity đó có được gọi path/port/method/service này không?
- **Application identity:** user/session/token HTTP/JWT hoặc business role nào đang gọi? Có thể hoàn toàn khác Kubernetes service account.

Ví dụ mTLS hoàn tất, proxy xác nhận client SPIFFE ID là `spiffe://cluster.local/ns/shop/sa/checkout`, nhưng `AuthorizationPolicy` chỉ cho service account `payments` gọi `POST /charge`. Kết quả có thể là **403/RBAC denied dù chứng thư hoàn toàn hợp lệ**. Đổi CA hay gia hạn cert không giúp lỗi authorization đó.

## 4. SPIFFE workload identity: không dùng địa chỉ IP thay danh tính

### 4.1. URI định danh workload

Một SPIFFE ID ví dụ:

```text
spiffe://cluster.local/ns/shop/sa/checkout

|<--- trust domain --->| namespace   service account
     cluster.local          shop        checkout
```

Đây là **định danh logic**, không phải URL để browser mở và không phải địa chỉ Pod DNS. Trong nhiều hệ mesh Kubernetes, identity gắn namespace/service account; một Deployment đổi `serviceAccountName` từ `checkout` sang `default` có thể đổi **mTLS peer identity** dù hostname/Pod IP và Service vẫn không đổi. Cụ thể việc gắn identity do CA/agent/control plane triển khai; **không được suy tất cả mesh đều dùng cùng trust domain `cluster.local`**.

### 4.2. Trust domain và trust bundle là hai thứ khác nhau

- **Trust domain** là ranh giới tên của các SPIFFE identities (`spiffe://prod.example/ns/...`).
- **Trust bundle/trust anchors** chứa chứng thư CA công khai được chấp nhận để kiểm certificate chains. Cùng chuỗi tên trust domain nhưng khác trust anchors có thể không xác thực được.
- **Federation/trust-domain alias** có thể cho phép xác thực identity từ domain khác theo cấu hình; không mặc nhiên coi mọi foreign identity là hợp lệ hoặc tất cả aliases tương đương.
- **CA issuer** phát hành workload certs; một cert được ký bởi một CA không được peer tin cậy sẽ fail dù SAN text nhìn đúng.

### 4.3. Đọc danh tính từ URI SAN

Một X.509-SVID có thể mang SPIFFE ID trong **URI Subject Alternative Name (URI SAN)**. Ví dụ:

```text
X509v3 Subject Alternative Name:
    URI:spiffe://cluster.local/ns/shop/sa/checkout
Validity:
    Not Before: <timestamp>
    Not After : <timestamp>
Issuer:
    <workload CA / intermediate>
```

Đừng tìm `CN=checkout` rồi kết luận đúng identity. Mesh thường dùng URI SAN và policy identity, trong khi browser HTTPS dùng DNS SAN để kiểm hostname. **CN/subject string không thay thế SAN policy**; mTLS trust-domain và exact principal matching cần so với những identity thực mà proxy đang sử dụng.

### 4.4. Workload identity không tự chứng minh Pod được phép

Trong mesh, workload certificate có thể hợp lệ nhưng AuthZ policy chặn identity; hoặc Pod dùng cùng service account nên có cùng identity như nhiều replicas. Một authentication log “SPIFFE valid” không cho biết người dùng nào đang dùng app. Để phân tích phân quyền, ghép **source workload identity + request method/path/port + namespace + destination policy + user-level auth** theo đúng thiết kế.

## 5. Thành phần X.509 cần kiểm khi nghi chứng thư lỗi

| Thành phần | Câu hỏi chẩn đoán | Bẫy |
|---|---|---|
| `notBefore` | Cert đã có hiệu lực theo thời gian của peer chưa? | Clock skew/đồng hồ node sai làm “not yet valid” |
| `notAfter` | Cert đã hết hạn chưa? | Cert còn hạn nhưng trust root hết hạn hoặc bị thay |
| `Issuer`/chain | Chữ ký/CA chain có tới trust anchor được peer chấp nhận? | Chuỗi thiếu intermediate, bundle chưa đồng bộ |
| `URI SAN` | SPIFFE ID có đúng trust domain/ns/SA mà policy mong đợi? | Chủ Pod đổi SA, trust domain migration |
| `DNS/IP SAN` | Khi TLS theo DNS/server name, SAN có phù hợp tên? | Mesh SPIFFE check và HTTPS hostname check là các quy tắc khác nhau |
| `Key Usage`, `Extended Key Usage` | Cert phù hợp cho client/server authentication theo stack/policy? | Cert đúng CA nhưng EKU sai mục đích |
| Key pair | Private key trong workload proxy có tương ứng cert không? | Lỗi load key, SDS synchronization; tuyệt đối không dump key |
| Serial/fingerprint | Có phân biệt bản cert cũ/mới trên các proxy? | Không dùng fingerprint một mình để xác định hợp lệ |
| Chain depth/algorithms | TLS implementation có hỗ trợ chain, signature algorithm, cipher/protocol? | Không nhầm lỗi version/cipher với identity ACL |
| Revocation (nếu áp dụng) | Mesh/PKI có cơ chế revocation hay không? | Không mặc định mọi workload mesh dùng OCSP/CRL |

Certificate rotation không nhất thiết đổi root CA mỗi lần: có thể thay **leaf**, **intermediate** hoặc **root/trust bundle** với rủi ro rất khác nhau. Khi thấy cert “hợp lệ đến mai”, vẫn cần kiểm **cert mà đúng proxy đang phục vụ/lấy từ SDS**, chứ không chỉ một bản secret trong control plane.

## 6. Phân loại TLS failure theo nơi xảy ra

### 6.1. TCP chưa tới proxy: chưa thể nói chứng thư sai

Nếu `curl` từ client báo connect timeout, trước hết kiểm DNS, route, EndpointSlice, NetworkPolicy, proxy interception, firewall và đường trở về. Nếu TCP SYN chưa tới proxy đích, chưa có TLS ClientHello để một peer certificate bị từ chối. Lỗi **TCP reset trước ClientHello** cũng có thể do không listener, route đến sai port hoặc policy L4, không nhất thiết do mTLS.

### 6.2. TLS ClientHello đến nhưng handshake fail

Các khả năng cần kiểm:

1. Client không khởi tạo TLS trong khi server yêu cầu mTLS; dữ liệu HTTP plaintext đầu tiên bị coi là TLS không hợp lệ.
2. Server không yêu cầu/không hỗ trợ đúng protocol/version/cipher/ALPN; lỗi negotiation.
3. Server certificate chain không được client trust, SAN/expected identity mismatch.
4. Client không có workload certificate phù hợp, client certificate hết hạn hoặc không được server trust.
5. Lỗi CA/SDS cấp cert, proxy đang giữ cert cũ/trust bundle cũ, config/listener bị stale.
6. Đồng hồ node/proxy bị sai khiến `notBefore/notAfter` bị đánh giá không hợp lệ.
7. Gateway/port đã TLS termination một lần, rồi client/proxy cố TLS origination lần nữa không đúng thiết kế (hoặc ngược lại).

**Một TLS alert không xác định một root cause duy nhất.** Alert như `unknown_ca`, `bad_certificate`, `certificate_expired`, `handshake_failure`, `protocol_version` có thể mang thông tin gợi ý, nhưng nơi sinh alert, TLS version và log peer là yếu tố cần thiết. Với TLS 1.3, passive PCAP có thể không giải mã được một số alert/certificate sau ServerHello.

### 6.3. Handshake mTLS thành công nhưng request bị từ chối

Sau khi chứng thư và identities đã xác thực, HTTP/gRPC có thể trả `403 RBAC: access denied`, `401`, gRPC `PERMISSION_DENIED` hoặc application `403`. Đây có thể là **authorization**, JWT/user identity, method/path/header conditions hoặc app policy. Không sửa `PeerAuthentication` hay CA khi log cho thấy mTLS đã hoàn tất, proxy đã xác thực principal nhưng AuthZ deny đúng rule.

### 6.4. Backend HTTP 503 không đồng nghĩa TLS alert

Một proxy có thể trả `503` khi upstream cluster không có endpoint, connection pool bị lỗi, timeout, circuit breaker, upstream TLS verify error hoặc backend crash. Các hệ thống proxy có **response flags/details** để phân loại, nhưng tên/ý nghĩa cụ thể tùy version. Ví dụ Envoy có thể ghi `UF` (upstream connection failure), `UH` (no healthy upstream) hoặc `NR` (no route); không được gộp mọi `503` thành mTLS handshake failure.

| Dấu hiệu | Phép kiểm ưu tiên | Không được kết luận vội |
|---|---|---|
| DNS `NXDOMAIN` | CoreDNS/search path, namespace | Workload cert bị từ chối |
| TCP SYN timeout | Route/NetworkPolicy/interception/return path | CA root hết hạn |
| TCP RST trước TLS | Listener/port/proxy policy, RST origin | SAN sai |
| TLS `unknown_ca` / verify failed | Trust bundle/issuer/chain và chiều verify | Chắc chắn root CA bị tấn công |
| TLS `bad_certificate`/`certificate_required` | Peer cert, client-auth expectation/EKU/SAN | Application AuthZ deny |
| HTTP 403 với RBAC detail | AuthorizationPolicy/principal/path | mTLS handshake fail |
| HTTP 503 `no healthy upstream` | Endpoint discovery, readiness, cluster health | Cert của mọi backend hết hạn |
| HTTP 504 upstream timeout | Upstream route/network/app/backpressure | Chắc chắn lỗi handshake mTLS |
| gRPC `UNAVAILABLE` | Status/trailers và proxy/app logs | TCP chưa kết nối được |

## 7. Mesh policy có nhiều lớp: authentication, TLS origination và authorization

### 7.1. Chính sách bên nhận và bên gửi không nhất thiết cùng một cấu hình

Trong Istio sidecar mode thông dụng, **PeerAuthentication** mô tả cách phía **server/inbound** chấp nhận kết nối mTLS (ví dụ `STRICT`, `PERMISSIVE`, `DISABLE`). Phía **client/outbound** quyết định gửi TLS như thế nào qua **DestinationRule** hoặc tự động phát hiện mTLS khi phù hợp. **AuthorizationPolicy** kiểm quyền truy cập ở workload sau khi đã xác định principal/điều kiện. Chỉ đọc một trong ba resource chưa đủ.

```text
Client Pod
  app HTTP
    |
  outbound proxy
  [route + DestinationRule / auto-mTLS]
    |
    | mesh mTLS hoặc plaintext theo config
    v
  inbound proxy
  [PeerAuthentication mTLS accept]
  [AuthorizationPolicy allow/deny]
    |
  server app
```

**Đừng suy rằng `PeerAuthentication STRICT` tự biến mọi client thành mTLS client**. Một non-mesh client hoặc workload bị bypass vẫn có thể gửi plaintext; server-side STRICT sẽ không chấp nhận nó như mTLS traffic. Ngược lại PERMISSIVE là khả năng nhận nhiều hình thức theo cấu hình, không bảo đảm client mesh thật đang dùng mTLS.

### 7.2. Istio PeerAuthentication: đọc đúng phạm vi áp dụng

Ví dụ minh họa **server-side mTLS STRICT**:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: api-mtls
  namespace: shop
spec:
  selector:
    matchLabels:
      app: orders
  mtls:
    mode: STRICT
```

Phạm vi policy có thể ở **mesh/root namespace, namespace hoặc workload selector**; thứ tự hiệu lực phụ thuộc model của Istio và phiên bản. Muốn biết rule thực, xem toàn bộ policies liên quan và trạng thái proxy đã nhận config. Nếu có `portLevelMtls`, cần nhớ **port ở đây là workload/service target port** theo semantics Istio, **không mặc nhiên là Service port** client gọi.

```yaml
# Fragment minh họa, không apply trực tiếp
spec:
  selector:
    matchLabels:
      app: orders
  mtls:
    mode: STRICT
  portLevelMtls:
    8080:
      mode: PERMISSIVE
```

Ví dụ phía trên tạo ngoại lệ cho **workload port 8080** trong ngữ cảnh policy phù hợp. Nếu Service `port:80` chuyển `targetPort:8080`, không dùng `80` ở port-level rồi chờ ngoại lệ áp dụng cho backend TCP/8080.

### 7.3. DestinationRule: đừng nhầm TLS tới external service với mesh mTLS

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: orders-client
  namespace: shop
spec:
  host: orders.shop.svc.cluster.local
  trafficPolicy:
    tls:
      mode: ISTIO_MUTUAL
```

Một số mode TLS phía client thường gặp trong Istio:

| Mode | Ý định phía outbound | Cảnh báo |
|---|---|---|
| `ISTIO_MUTUAL` | Mesh mTLS với workload cert/trust được Istio quản lý | Phải có upstream mesh endpoint/identity tương ứng |
| `MUTUAL` | TLS client certificate/key được cung cấp theo config | Quản lý key/cert thủ công có rủi ro; không dump secrets |
| `SIMPLE` | TLS origination kiểu server-authenticated TLS | Không tự xác thực workload client bằng mTLS |
| `DISABLE` | Không dùng TLS origination trên outbound link theo rule đó | Có thể vi phạm STRICT inbound của mesh |
| Không chỉ định và auto mTLS áp dụng | Proxy có thể tự chọn mTLS theo endpoint metadata | Phụ thuộc Istio setup, policy/discovery, exclusions |

`ISTIO_MUTUAL` không phải cách “thêm HTTPS” cho API public thông thường: nó dùng identity/trust của mesh. `SIMPLE` có thể phù hợp TLS tới external service với SAN/SNI trust đúng nhưng **không tương đương identity-based mesh mTLS**. Một rule áp rộng sang service không thuộc mesh có thể gây handshake fail.

**Nguồn chính sách có thể nằm ở namespace khác**, thêm subset/portLevelSettings hoặc có nhiều rule xung đột theo thứ tự precedence/visibility. Kiểm config hiệu dụng tại outbound proxy chứ không kết luận chỉ từ một YAML vừa tìm được.

### 7.4. AuthorizationPolicy: principal đúng vẫn có thể bị deny

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-readers
  namespace: shop
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/shop/sa/checkout
      to:
        - operation:
            methods: ["GET"]
            paths: ["/orders/*"]
```

Ví dụ policy kiểm principal sau khi mesh xác thực identity (định dạng principal policy có thể **không** viết nguyên `spiffe://` như URI SAN). Một request `POST /orders` hoặc từ SA `billing` có thể bị deny dù TLS handshake hoàn toàn hợp lệ. Trong Istio, sự kết hợp nhiều ALLOW/DENY/CUSTOM policies và điều kiện route/operation có semantics riêng; **không suy “có một ALLOW là tất cả request đều được vào”**.

Nguy cơ đặc biệt: một policy chỉ cho phép principal mTLS có thể không match client ngoài mesh, vì peer identity không được xác lập; cách sửa an toàn thường là **đưa traffic qua đường mTLS đúng** hoặc thay thiết kế gateway/identity, không mở `principals: ["*"]`.

## 8. Đọc effective configuration, không chỉ manifest trong Git

### 8.1. Control plane desired state và proxy applied state

```text
Kubernetes CRDs / meshes config
  PeerAuthentication / DestinationRule / AuthorizationPolicy
             |
             v
Istio control plane (istiod) / xDS + SDS
             |
      config push / ACK / NACK
             |
             v
   Envoy in source and destination Pods
   listeners / routes / clusters / secrets / RBAC
             |
          live traffic
```

Sửa CRD chưa chứng minh cấu hình đã đến proxy. Có thể proxy disconnected, ACK/NACK cấu hình lỗi, sidecar phiên bản cũ, control plane lỗi, EndpointSlice stale, cert cấp chưa xong. Điều tra cần so **desired policy** với **actual listeners/clusters/secrets** và thời gian rollout/push.

### 8.2. Một số tình huống dễ nhầm

| Manifest nhìn thấy | Proxy thực nhận | Kết quả có thể xảy ra |
|---|---|---|
| PeerAuthentication STRICT đã áp | Inbound proxy chưa cập nhật | Một số Pod phục vụ khác Pod khác |
| DestinationRule ISTIO_MUTUAL | Source proxy đang dùng plaintext cluster cũ | STRICT inbound từ chối |
| AuthorizationPolicy ALLOW đúng | Proxy mới nhận DENY rộng hơn | 403 dù TLS tốt |
| Secret leaf mới | Một số proxies còn cert/trust bundle cũ | Lỗi theo Pod/node/replica |
| EndpointSlice Ready | Source proxy EDS thiếu backend tạm thời | `no healthy upstream` |
| Injection annotation đặt đúng | Pod đã tạo trước change, chưa có sidecar | Client bypass mesh và không có identity |

Khi lỗi chỉ một phần replicas hoặc một namespace, kiểm **proxy version/config sync/SDS state theo từng Pod**, không tuyên bố toàn mesh sai.

## 9. Cấp danh tính và chứng thư: vòng đời quan trọng hơn số ngày còn hạn

### 9.1. Chuỗi cấp và gia hạn điển hình

```text
Kubernetes service account / workload registration
           |
      mesh identity attestation
           |
  CSR / workload identity request
           |
   mesh CA / issuer / identity service
           |
   leaf workload X.509 certificate
           |
  SDS / agent -> data-plane proxy
           |
  mTLS handshake and peer verification
           |
  rotation trước khi leaf hết hạn
```

Trong nhiều mesh, cert workload có thời hạn ngắn và được tự động rotate; đây là thiết kế bình thường. Sự cố có thể nằm ở **không nhận cert mới**, **issuer mất kết nối**, **CA root rollover lệch**, **proxy không reload/trust bundle mismatch**, hoặc workload identity thay đổi vì service account. Không phải mọi cert issue nằm trong một Kubernetes `Secret`; nhiều proxy nhận certificate qua **SDS** hoặc identity API.

### 9.2. Năm kiểu lỗi rotation thường gặp

1. **Leaf hết hạn trên một proxy:** issuance/agent/SDS không cấp hoặc không load cert mới; failure tập trung theo Pod/node.
2. **Trust root rollover không đồng bộ:** một bên ký leaf bằng CA mới, peer chưa trust chain mới; failure có thể phụ thuộc hướng.
3. **Intermediate chain thiếu:** cert leaf có thể mới/còn hạn nhưng validation fail khi chain không xây được.
4. **Clock skew:** chứng thư mới có `notBefore` sau thời gian thực của proxy, báo not-yet-valid; hoặc proxy tin cert đã hết hạn.
5. **Identity drift:** rollout đổi namespace/service account/trust domain, certificate mới hợp lệ nhưng principal **khác policy allow list**.

Xem **thời điểm lỗi bắt đầu** có trùng rollout, SA change, CA rotation, cert validity transition, control plane upgrade hay restart/scale một số Pods không. Sự tương quan chưa đủ: cần trạng thái cert thật ở **proxy nguồn và proxy đích**.

## 10. SNI, SAN, ALPN và protocol sniffing: ba tên gọi khác nhau

### 10.1. SNI không bằng workload identity

**SNI (Server Name Indication)** là thông tin tên server dùng trong TLS ClientHello để chọn virtual host/cert/filter chain. Trong mesh, SNI có thể được tạo từ service name hoặc dạng nội bộ theo implementation; **SPIFFE ID nằm trong certificate identity**, không tự tương đương SNI DNS. Client gửi SNI đúng nhưng certificate URI SAN sai trust domain vẫn có thể fail; ngược lại trust tốt nhưng SNI match nhầm listener sẽ route sai.

### 10.2. SAN verification cần biết đang xác thực dạng nào

- Browser HTTPS thường verify **DNS hostname** với DNS SAN/certificate chain.
- Mesh-to-mesh peer có thể verify **SPIFFE URI SAN/trust domain** và policy identity.
- Egress TLS origination tới external HTTPS upstream có thể verify **DNS SAN** và TLS SNI, không phải mesh SPIFFE ID.
- Gateway có thể terminate outer TLS và origin mTLS tới workload, tạo **hai lần xác thực riêng biệt**.

Không dùng `openssl s_client -servername ...` thành công rồi kết luận **Istio mTLS** đã đúng: nếu tool không có client workload certificate, nó thường chỉ thử TLS một chiều và có thể bị mesh STRICT từ chối theo thiết kế. Ngược lại, nếu probe không đi qua outbound proxy, đây là **đường khác app đang dùng**.

### 10.3. ALPN và sniffing phân loại giao thức

HTTP/2, gRPC, HTTP/1.1 hoặc TCP opaque có thể đi qua Envoy listener/filter chain khác nhau. Sai tên port của Service (`http`/`grpc`/`tcp`) hoặc protocol selection có thể ảnh hưởng L7 routing/telemetry, nhưng **mTLS L4 handshake** và **HTTP routing** là hai giai đoạn khác. Đôi khi app thiết lập TCP+TLS OK rồi proxy trả `404/NR` do HTTP route; không quy ngược về CA.

## 11. Quy trình thu dữ kiện: giữ nguyên traffic và trạng thái trước khi đổi mesh

### 11.1. Chốt cluster/namespace/source/destination

Trước khi chạy lệnh, ghi:

| Trường | Ví dụ mô phỏng |
|---|---|
| Cluster context | `prod-east` — chỉ được dùng khi đã được cấp quyền |
| Source | Pod `checkout-abc`, namespace `shop`, SA `checkout` |
| Destination | `orders.shop.svc.cluster.local:8080/TCP` |
| Destination workload | Pod `orders-def`, namespace `shop`, SA `orders` |
| Thời gian lỗi | `2026-12-08T10:15:00+07:00`, request ID nếu có |
| Mesh mode | Istio sidecar, ambient hay Linkerd; phiên bản cụ thể |
| Service path | Client Pod → Service VIP → selected endpoint Pod |
| TLS hop | App→proxy, proxy→proxy, gateway→proxy hoặc passthrough? |
| Triệu chứng | TCP connect fail, TLS alert, proxy 503, RBAC 403 hay app 5xx |
| Đối chứng | Một client/service account có cùng path đang thành công |

Tránh giả định Pod mới được mesh enroll chỉ vì namespace có label injection: xem **Pod đã chạy** và proxy sidecar/ztunnel thực. Nếu lỗi chỉ trên một Pod replica, cần ghi **source/destination Pod UID, node và mesh proxy revision**; tên deployment chung không đủ.

### 11.2. Lệnh `kubectl` quan sát, không thay đổi

```bash
# Xác minh đúng context/namespace
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get services -o wide

# Labels, service account và readiness của Pod nghi vấn
kubectl -n shop get pod checkout-abc \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.metadata.labels}{"\n"}{.status.phase}{"\n"}'

kubectl -n shop get pod orders-def \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.status.containerStatuses[*].ready}{"\n"}'

# EndpointSlices của Service: đúng backend và port?
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o wide

# Service status/targetPort, đọc thêm health/events khi cần
kubectl -n shop describe service orders
kubectl -n shop describe pod orders-def
```

Tên Pod và Service đều giả định. `kubectl get endpointslices` có thể trả nhiều Slice, mỗi Slice chứa endpoints của các family/ports khác nhau; đọc tất cả linked Slices nếu cần. Những lệnh in labels/metadata có thể lộ tên service nội bộ; chỉ chia sẻ phần cần thiết. Nếu bị `Forbidden`, đó là thiếu **RBAC của người quan sát**, không chứng minh mesh traffic bị 403.

### 11.3. Lấy danh sách policy thay vì chỉ một đối tượng

```bash
# Istio CRDs read-only; các CRD cần Istio được triển khai
kubectl -n shop get peerauthentications.security.istio.io
kubectl -n shop get destinationrules.networking.istio.io
kubectl -n shop get authorizationpolicies.security.istio.io
kubectl -n shop get virtualservices.networking.istio.io

# Đọc chi tiết đúng resource có liên quan
kubectl -n shop describe peerauthentication api-mtls
kubectl -n shop get destinationrule orders-client -o yaml
kubectl -n shop get authorizationpolicy orders-readers -o yaml
```

**Chưa đủ chỉ đọc namespace `shop`** nếu còn chính sách mesh-wide/root namespace hoặc nguồn có rule trong namespace khác được xuất/áp tới destination. Một authorization deny rộng có thể tồn tại cùng nhiều allow rules. Nếu các CRD không có, kiểm mesh mode/implementation, đừng kết luận mTLS bị tắt chỉ vì Istio CRDs không được cài trong một Linkerd cluster.

### 11.4. Không xuất môi trường và secrets theo thói quen

Tránh các lệnh kiểu `kubectl get secret -o yaml`, `env`/`printenv` toàn bộ Pod, `istioctl proxy-config secret -o json` khi không cần; chúng có thể lộ credentials, certificate metadata hoặc token. Nếu cần phân tích trust anchor, chỉ trích **public certificate chain/fingerprint/validity** theo quyền, lưu trong hệ thống bảo mật và không in private key. Một Envoy admin endpoint hoặc debug dump có thể chứa thông tin nhạy cảm và bị giới hạn truy cập; không mở ra mạng hoặc gửi dump nguyên bản ngoài tổ chức.

## 12. Istio sidecar: đọc trạng thái proxy/config/cert có kiểm soát

### 12.1. Control plane và proxy synchronization

```bash
# Ví dụ phiên bản có istioctl và quyền tương ứng
istioctl proxy-status

# Read-only: inspect proxy Envoy của Pod đích
istioctl proxy-config listeners orders-def -n shop
istioctl proxy-config clusters orders-def -n shop
istioctl proxy-config endpoints orders-def -n shop

# Ở Pod nguồn: upstream cluster và endpoint của orders
istioctl proxy-config clusters checkout-abc -n shop
istioctl proxy-config endpoints checkout-abc -n shop
```

`istioctl proxy-status` giúp nhận diện sync status xDS như LDS/RDS/CDS/EDS và proxy có kết nối control plane không, nhưng **SYNCED không tự chứng minh TLS handshake thành công hoặc certificate đúng principal**. `proxy-config` là ảnh chụp trạng thái Envoy theo thời điểm; output/flags khác giữa Istio versions. Lưu ý cluster name chứa FQDN, direction, port, subset; tránh xem cluster của một route khác rồi kết luận request đang lỗi.

### 12.2. Đọc chứng thư đang được proxy dùng, không cần private key

```bash
# Xem tóm tắt active secrets/certificate expiration theo quyền
istioctl proxy-config secret checkout-abc -n shop
istioctl proxy-config secret orders-def -n shop
```

Tùy Istio version, secret summary có thể cho type, status, serial, cert validity hoặc root cert. Cần xác nhận **cert và trust anchors active tại cả source và destination**; không dùng một Kubernetes Secret CA tưởng rằng mọi proxy đã reload. Không trích xuất certificate private key. Một cert do proxy trình bày có thể là **workload leaf**, còn gateway inbound HTTPS cert khác; phải chọn đúng secret/context.

Nếu công cụ báo không tìm thấy proxy, có thể Pod không có `istio-proxy` (ambient/non-injected), Pod đã đổi UID, revision sai, thiếu quyền API hoặc phiên bản CLI/control plane không tương thích; **không coi riêng lỗi lệnh này là cert missing**.

### 12.3. Các loại cấu hình hiệu lực nên đối chiếu

| Envoy/xDS state | Câu hỏi | Dấu hiệu cần cẩn trọng |
|---|---|---|
| **LDS/listeners** | Inbound server port có filter chain mTLS/plaintext/route phù hợp? | Sai port hoặc listener stale |
| **CDS/clusters** | Outbound chọn upstream cluster và TLS transport socket nào? | Cluster gửi plaintext tới STRICT inbound |
| **EDS/endpoints** | Proxy biết backend Pod IP/port nào và health trạng thái? | `no healthy upstream` không tự là cert lỗi |
| **RDS/routes** | HTTP Host/path/SNI route chọn cluster nào? | `404 NR` sau TLS thường là routing |
| **SDS/secrets** | Leaf cert/root trust đang active và còn hạn ở proxy nào? | Cert rotation lệch giữa replicas |
| **RBAC filters** | Source principal, operation/path bị allow hay deny? | 403 khi mTLS tốt |

Nếu Service `port:80` chuyển `targetPort:8080`, listener inbound proxy ở workload port có thể liên quan **8080**, còn outbound cluster được index theo **Service port 80**. Ghi rõ số port ở mỗi chặng để không nhầm mismatch thành TLS failure.

### 12.4. Lấy log chỉ đúng container và thời gian

```bash
# Read-only, giới hạn log cần thiết
kubectl -n shop logs checkout-abc \
  -c istio-proxy --since=10m --tail=150 --timestamps
kubectl -n shop logs orders-def \
  -c istio-proxy --since=10m --tail=150 --timestamps

# App logs để xem request đã đến chưa
kubectl -n shop logs orders-def \
  -c orders --since=10m --tail=100 --timestamps
```

Container name `orders` là giả định. Proxy access log có thể **chưa được bật**, hoặc log theo format tùy Telemetry/mesh config. `kubectl logs` không có dòng về request không tự chứng minh proxy chưa nhận packet. Nếu muốn bật debug Envoy log level, đó là **thay đổi vận hành** gây tải và có thể lộ payload/headers; không bật rộng trong production mà chưa có duyệt.

## 13. Đọc lỗi proxy: response flag, transport reason, identity

### 13.1. Những trường hữu ích trong Envoy access logs

Khi cấu hình ghi log cho phép, một record có thể có:

```text
timestamp, downstream_remote_address, requested_server_name,
:authority, :method, path, response_code,
response_flags, response_code_details,
upstream_cluster, upstream_host, upstream_transport_failure_reason,
downstream_peer_uri_san, upstream_peer_uri_san,
duration, x-request-id
```

**Không mặc định tất cả trường này đều đã được log.** Envoy access log format/stream version và policy privacy khác nhau; một trường có thể trống vì không áp dụng, không phải bằng chứng cert missing. URI SAN trong log có thể vắng vì không có mTLS peer, chưa instrument hoặc một proxy terminate ở chặng khác. Khi chia sẻ log, che credentials, user IDs, JWT, query strings và IP theo chính sách.

### 13.2. Phân loại từ response flags mà không dùng một cờ làm kết luận

| Dấu hiệu trong Envoy | Gợi ý điều tra | Không suy vội |
|---|---|---|
| `UF` | Upstream connection failure, xem transport reason/socket | Mọi UF là unknown_ca |
| `UH` | No healthy upstream/endpoint | CA root sai |
| `NR` | No route selected hoặc route failure | mTLS chắc chắn bị chặn |
| `UT` | Upstream request timeout | Chứng thư hết hạn |
| `UC` | Upstream connection termination | Peer certificate không hợp lệ |
| `UPE` nếu có | Upstream protocol error | TLS identity conflict |
| `RBAC` deny details hoặc HTTP 403 | AuthorizationPolicy/proxy authorization | TLS handshake chưa thành công |
| `downstream_transport_failure_reason` | TLS/transport issue ở hướng **client→inbound proxy** | Lỗi outbound client proxy |
| `upstream_transport_failure_reason` | TLS/transport issue ở hướng **outbound proxy→upstream** | Lỗi DNS tự động |

Flag vocabulary/meaning khác nhau theo Envoy build/version và loại proxy. Thay vì nhìn mỗi `503 UF`, phải kiểm **transport failure detail cụ thể** (TLS alert, verification failure, connection reset), upstream cluster/host, endpoint health, TLS policy, cert/trust chain. Một connection refused `ECONNREFUSED` cũng có thể sinh UF mà **không có mTLS handshake nào xảy ra**.

### 13.3. Khi proxy log “CERTIFICATE_VERIFY_FAILED”

Cần hỏi **proxy nào verify chứng thư của ai**:

- Outbound source proxy fail verify **server/upstream certificate** → kiểm upstream identity URI SAN, trust bundle tại source, issuer chain, TLS origination mode.
- Inbound destination proxy fail verify **client certificate** → kiểm source workload identity/cert validity, destination trust bundle và server-side mTLS expectation.
- Gateway HTTP TLS termination fail verify **browser/client certificate** → đó là gateway client-auth policy, không mặc nhiên mesh mTLS của backend.
- App tự tạo TLS connection fail verify cert → log app và SSL library, có thể không đi qua mesh transport.

Khi chỉ có một hướng/family lỗi, **không thay cả mesh root CA** trước khi biết peer đang không tin ai. Mỗi chiều verify khác nhau có thể tạo log ở một proxy khác.

## 14. Istio mTLS metrics: chỉ số xác thực và truy cập phải đúng hop

### 14.1. Không hiểu sai `connection_security_policy`

Trong một số phiên bản/thiết lập Istio telemetry, metric request có thể mang nhãn như `connection_security_policy="mutual_tls"` hoặc thông tin source/destination principals. Nhãn chỉ có ý nghĩa **cho traffic mà proxy/telemetry thực sự quan sát**; nếu app đi đường bypass, gateway đã terminate TLS, hoặc ingress được loại khỏi injection, query có thể thiếu series.

```text
# PromQL minh họa, KHÔNG bảo đảm label names ở mọi mesh/version
sum by (source_workload, destination_workload, connection_security_policy) (
  rate(istio_requests_total{destination_service_name="orders"}[5m])
)
```

Đoạn trên là hướng phân tích nếu cluster đã có metric tương ứng; không phải cấu hình Prometheus mới. Cần tách HTTP request metrics với **TCP connection metrics** và **mTLS handshake metrics**. Nếu handshake fail trước HTTP parser, `istio_requests_total` có thể không tăng hoặc hiển thị tình huống khác tùy dataplane: **“không thấy request metric” không loại trừ lỗi TLS**.

### 14.2. Bộ chỉ số đối chứng cần gắn cùng timeline

- Số client đang lỗi theo **source workload/SA/namespace** và destination Pod.
- TLS handshake success/failure (nếu có) từ đúng proxy và listener/cluster.
- HTTP/gRPC error codes, Envoy response flags/details, upstream endpoint chọn được.
- Lượng TCP SYN/RST/retransmission tại đúng hop, không lấy total packet loss host làm mesh failure rate.
- SDS/xDS config ACK/NACK, cert active expiry và rotation events theo từng Pod.
- Pod readiness/sidecar injection/ztunnel enrollment, restart, node clock.
- CA/control plane availability và issuing errors theo thời gian.
- Thời điểm policy rollout, SA change, trust domain/bundle rotation.

Đánh giá tỷ lệ lỗi theo mẫu số đúng (connection attempts/request count); **mTLS handshakes có thể được tái sử dụng trên connection pool**, nên số handshake không bằng số HTTP requests.

## 15. Linkerd: danh tính và mTLS không dùng chính sách Istio

### 15.1. Các thành phần thường liên quan

Trong Linkerd proxy mode thông dụng, workload nhận sidecar data-plane proxy và dùng identity service cấp workload identity/certificate theo thiết kế của Linkerd. Những khái niệm cần đối chiếu: **trust anchors**, **identity issuer certificate/key**, proxy identity, policy authorization và proxy readiness. Không chạy `istioctl proxy-config` trong một Linkerd-only cluster rồi kết luận không có certificate.

```text
Linkerd source proxy  -- mTLS --> Linkerd destination proxy
          |                              |
    identity service                 identity service
    trust anchors                    trust anchors
    policy + discovery               server authorization
```

Linkerd certificate identity thường dựa trên Kubernetes service account và mesh identity domain theo cấu hình; **không mặc định dùng chính xác SPIFFE URI của Istio**. Kiểm peer identity qua tooling/metrics của Linkerd thực tế thay vì ép một chuỗi `spiffe://cluster.local/ns/...` vào policy Linkerd.

### 15.2. Các kiểm tra read-only có điều kiện

```bash
# Chỉ dùng nếu Linkerd CLI/version và RBAC đã có quyền
linkerd check

# Liệt kê Pods/proxy injection theo labels/status tại namespace
kubectl -n shop get pods -o wide

# Đọc log của proxy trong đúng Pod đã biết
kubectl -n shop logs checkout-abc -c linkerd-proxy \
  --since=10m --tail=120 --timestamps
```

`linkerd check` kiểm nhiều hạng mục và đôi khi cần quyền rộng cho một số checks; nếu RBAC không đủ, ghi **không thể kết luận** với phần bị từ chối. Tùy phiên bản Linkerd có CLI/metrics để xem identity issuer/trust anchor validity và proxies mTLS status. Kiểm docs của phiên bản được tổ chức triển khai, không áp một flag CLI từ version khác.

### 15.3. Root rotation và issuer rotation khác nhau

Linkerd deployments có thể tách **trust anchors** (root/CA được các proxies trust) khỏi **identity issuer cert/key** dùng cấp leaf identity. Nếu issuer được thay nhưng vẫn được root anchors tin cậy, có thể không cần thay toàn bộ trust store; khi trust anchors bị rotate không đồng bộ, proxies cũ/mới có thể từ chối nhau. Không sửa/hợp nhất secret issuer key để chữa timeout trước khi biết certificate chain và lifecycle thực.

## 16. Istio ambient, ztunnel và waypoint: đừng tìm sidecar không tồn tại

### 16.1. Ambient có tuyến khác sidecar

Trong Istio ambient, một Pod có thể **không có container `istio-proxy`** nhưng vẫn được đưa vào mesh L4 qua **ztunnel** trên node; waypoint proxy có thể xử lý lưu lượng L7 nếu được cấu hình. Ztunnel dùng giao thức transport có bảo mật ở tầng mesh (ví dụ HBONE) theo triển khai; HTTP/gRPC authz có thể được áp ở waypoint, trong khi L4 mTLS/identity thực hiện ở ztunnel.

```text
client app (no sidecar)
     |
node ztunnel / capture
     |       secure mesh transport / HBONE
     v
dest node ztunnel ---- optional waypoint L7 policy ---- destination app
     ^                       ^
 L4 identity               HTTP authz / route
```

Sơ đồ mang tính logic; đường waypoint và cách redirect/re-routing phụ thuộc đối tượng đích và cấu hình. Không giả định waypoint luôn đứng trên mọi flow, đặc biệt traffic chỉ dùng L4 hoặc exempt.

### 16.2. Hệ quả với việc thu log

- `kubectl logs POD -c istio-proxy` trả “container not found” có thể **bình thường** trong ambient.
- Cần xác định Pod có được **ambient enrolled** đúng không, ztunnel ở node nào, waypoint cho Service/namespace nào và policy nào hiệu lực.
- Metrics/log mTLS ở **ztunnel** có thể khác proxy sidecar; lỗi L7 policy có thể nằm ở waypoint.
- Trực tiếp gọi Pod IP, hostNetwork, gateway/waypoint route và exclude ports có thể có semantics khác; không dùng một câu “đã bật ambient” để chứng minh từng flow bị intercept.

**Không áp các quy tắc sidecar-specific như `PeerAuthentication DISABLE` hoặc port-level exception cho ambient theo giả định cũ.** Một số mode mTLS bị ràng buộc mạnh trong ambient và cấu hình unsupported có thể bị từ chối/bỏ qua; phải đối chiếu feature support của đúng Istio version trước khi thiết kế thay đổi.

## 17. Gateway, egress và TLS termination: ít nhất hai phiên xác thực

### 17.1. Ingress gateway và mTLS mesh là hai hop

Một client Internet có thể nói HTTPS tới ingress gateway. Gateway có certificate cho hostname công khai, ví dụ `api.example.test`; sau khi terminate TLS, gateway là một **workload client** của mesh và có thể dùng một **workload identity khác** để gọi `orders.shop.svc.cluster.local` qua mTLS.

```text
Browser/user                         Mesh gateway                    Backend
  HTTPS api.example.test:443          proxy workload                  orders Pod
      |                                   |                               |
      | -- TLS server-auth to gateway --> |                               |
      |    DNS SAN api.example.test       |                               |
      |                                   | -- mesh mTLS to orders ---->  |
      |                                   |    URI SAN: gateway identity  |
      |                                   |                               |
      | <-------- HTTP response ----------|<------------------------------|
```

Browser không cần biết cert SPIFFE của backend; backend thường xác thực **gateway workload principal** (không phải end-user). Nếu browser xác thực client certificate tới gateway, đó là **mTLS tại frontend** nhưng không tự thay thế mesh mTLS giữa gateway/backend. Một `HTTP 403` có thể do gateway AuthZ, backend AuthZ hoặc application: phải xác định **component phát response**.

### 17.2. TLS mode trên gateway có ý nghĩa khác

| Gateway mode/đường | Ai terminate TLS? | Điều cần kiểm |
|---|---|---|
| **SIMPLE** (TLS server auth) | Gateway terminate TLS từ client | Gateway DNS SAN, cert/key, SNI, HTTP route |
| **MUTUAL** (gateway client-auth) | Gateway terminate TLS, xác thực client cert ngoài | Client CA/trust, certificate SAN/identity từ external client |
| **PASSTHROUGH** | Gateway chuyển TLS theo SNI, TLS terminate ở upstream | SNI/filter chain, upstream TLS cert, app listener |
| **AUTO_PASSTHROUGH** trong cấu hình hỗ trợ | Gateway passthrough theo metadata/service routing dành cho mesh | Version/cluster design, SNI và endpoint metadata |

Đây là khái niệm phổ biến của Istio Gateway; các phiên bản Gateway API và controller khác nhau có API/semantics riêng. Một kết nối HTTPS từ client vào `PASSTHROUGH` không được gateway giải mã nội dung HTTP; không dùng gateway HTTP route logs để chứng minh backend đã được gọi.

### 17.3. Egress TLS và mesh mTLS dễ bị trộn

Ví dụ workload mesh gọi `https://payments.external.example`. Egress gateway có thể terminate mesh mTLS từ workload rồi origin HTTPS/TLS tới server external theo DNS SAN, **đó là hai phiên TLS với hai trust stores/identities khác nhau**:

```text
Pod outbound mesh proxy -> egress gateway [mesh mTLS, SPIFFE]
egress gateway           -> external service [HTTPS/TLS, DNS SAN]
```

Lỗi `unknown_ca` phía external service có thể là **CA bundle của egress gateway cho public TLS**, không phải trust root mTLS giữa Pods. Nếu external endpoint yêu cầu client cert riêng, đó là mTLS **theo PKI ngoài mesh**, không mặc định dùng cert SPIFFE của Pod. Nêu tên hop và thành phần xác thực.

## 18. Workload thiếu proxy, excluded ports và đường bypass mesh

### 18.1. Các dấu hiệu cần đối chiếu

- Namespace được label injection **sau khi Pod đã tạo**, Pod cũ có thể không có sidecar.
- Một Deployment opt-out injection hoặc dùng revision khác; không suy từ namespace label rằng mọi Pod giống nhau.
- Traffic được exclude theo inbound/outbound ports/IP ranges, hoặc application tự kết nối đến host/proxy bypass interception.
- Pod `hostNetwork: true`, gateway special proxy, CNI redirect khác sidecar mặc định; route có thể không đi qua listener Envoy thường gặp.
- Source Pod từ namespace chưa được mesh enroll, nhưng destination có PeerAuthentication STRICT.
- Destination container/proxy chưa ready hoặc xDS chưa sync, tạo lỗi chỉ ở một số replicas.
- Workload dùng direct Pod IP hoặc external DNS thay Service DNS, làm endpoint metadata/auto-mTLS khác kỳ vọng.

Khi proxy nguồn thực không có/không intercept, **DestinationRule ở nơi khác** không tự bật TLS cho ứng dụng plaintext. Một phía STRICT có thể từ chối connection từ non-mesh client. Ngược lại traffic bypass dù app trả HTTP 200 có thể là **vi phạm mục tiêu bảo mật mTLS**, không nên chỉ kiểm availability.

### 18.2. Kiểm injection theo Pod cụ thể

```bash
# Read-only: xác minh container names trên Pod thực, không chỉ namespace label
kubectl -n shop get pod checkout-abc \
  -o jsonpath='{.spec.containers[*].name}{"\n"}{.metadata.annotations}{"\n"}'

# Kiểm serviceAccount và pod/node placement
kubectl -n shop get pod checkout-abc -o wide
kubectl -n shop get pod orders-def -o wide
```

Trường `.metadata.annotations` có thể chứa thông tin nội bộ; trích phần liên quan injection/revision, không đưa nguyên YAML Pod vào ticket công khai. Nếu ambient, không thấy `istio-proxy` là bình thường: kiểm enrollment ztunnel. Một “một Pod chạy được, Pod khác lỗi” có thể là sự khác nhau giữa revision/version, service account, xDS sync, sidecar mode, node clock hoặc EndpointSlice selection.

## 19. Packet capture, TLS handshake và giới hạn quan sát

### 19.1. Packet capture hỗ trợ xác nhận kết nối tới đâu

Giả sử flow outbound nguồn → backend trên TCP/8080, từ client sidecar qua mTLS. Tại các điểm đo khác nhau:

```text
[Client application]    [Outbound proxy]   [Network]   [Inbound proxy]   [Server app]
        A                       B             C              D               E

A->B: có thể HTTP plaintext / TLS app
B->D: mesh mTLS (đường qua network)
D->E: có thể HTTP plaintext
```

Nếu capture tại E thấy HTTP plaintext nhưng B→D không có payload đọc được, điều này **có thể đúng thiết kế**: mTLS chỉ trên đoạn mesh. Nếu capture tại B/D thấy TCP retransmission nhưng không thấy TLS handshake vì capture bắt giữa connection pool đã tồn tại, không thể nói “connection không có mTLS”. Phải xét connection start, proxy configuration/metrics và peer identity.

### 19.2. Ví dụ BPF read-only capture nhưng có tác động vận hành

```bash
# Linux node/interface được chỉ định, chỉ trong cửa sổ có phép
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 10.244.2.17 and port 8080'

# Nếu đã xác nhận source IP và port của flow
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 192.0.2.10 and port 8080'
```

**Lưu ý:** các địa chỉ ở đây chỉ ví dụ; CNI overlay, eBPF, ambient HBONE và NAT khiến wire tuple/port khác Pod port. Packet đến backend có thể đi trong tunnel/encapsulation mà filter `port 8080` trên `eth0` không thấy. Kiểm **interface và actual tuple tại từng điểm**, không mặc định gói không hiện trong BPF là đã bị drop. Chỉ chạy khi có quyền host/node và kế hoạch lưu trữ an toàn; PCAP có thể chứa metadata nhạy cảm và TLS payload.

### 19.3. Wireshark không thể luôn đọc chứng thư và alert trong TLS 1.3

TLS 1.3 mã hóa các handshake messages sau ServerHello; packet capture ở điểm giữa không luôn hiển thị leaf certificate/alert rõ ràng. ClientHello thường cho biết phiên bản/ciphers/ALPN/SNI khi không dùng ECH, nhưng **SNI là hostname/route hint**, không phải workload SPIFFE identity đã được xác thực. Nếu connection được tái sử dụng, capture cũng có thể không chứa handshake.

Chứng cứ tốt hơn về **peer identity được xác thực** thường đến từ proxy metadata/access logs/cert summary, không phải cố giải mã traffic mTLS bằng private keys. **Không xuất key log/private key ra máy cá nhân** để chứng minh HTTP traffic; nếu tổ chức cho phép giải mã trong lab, tuân thủ chính sách và giới hạn dữ liệu.

### 19.4. Phân biệt ai phát TCP RST hay TLS alert

| Quan sát | Bằng chứng | Còn thiếu gì |
|---|---|---|
| Client SYN không tới server proxy | Capture client egress và destination ingress | Node route/NetworkPolicy/return path |
| SYN tới proxy, RST ngay trước ClientHello | Listener/active REJECT/port mismatch | Không kết luận cert sai |
| ClientHello tới server proxy, TLS alert/close | TLS/protocol/identity mismatch có thể | Log verify ở cả peers/cert chain/clock |
| TLS handshake hoàn tất, inbound RBAC denies | TLS success + AuthZ deny | Policy principal/method/path |
| Proxy→server app refused | D→E failure sau mTLS | App listener/port/readiness |
| Envoy 503 no healthy upstream | EDS/health/cluster unavailable | Không đủ để nói trust CA lỗi |

Khi có TCP proxy, LB, waypoint, gateway hoặc sidecar, **một RST có thể được tái phát/translate bởi middlebox**. Ghi capture point và cả hai phía trước khi gán nguồn RST.

## 20. Kiểm chứng chứng thư mà không làm rò private key

### 20.1. Thông tin có thể trích xuất khi đã có public certificate

Trong **lab** hoặc khi người có quyền đã cung cấp một file **public X.509 certificate** được phê duyệt, có thể đọc:

```bash
# File local chứa public cert, KHÔNG chứa private key
openssl x509 -in public-workload.crt -noout \
  -subject -issuer -dates -serial -fingerprint -sha256

# Xem SAN/Key Usage/EKU của public certificate
openssl x509 -in public-workload.crt -noout -text
```

Không tự tìm kiếm hay sao chép Secret chứa `tls.key` từ cluster. `openssl x509` chỉ nói **đối tượng file đang đọc**, chưa chứng minh đó là cert active ở proxy đã nhận traffic. Khi so nhiều Pods, dùng **serial/fingerprint, issuer, validity, URI SAN** từ summary hoặc public cert theo quyền, không gửi private keys.

### 20.2. `openssl s_client` có ích nhưng không là bài test mesh mTLS mặc định

```bash
# Chỉ ví dụ tới HTTPS endpoint được phép, với DNS hostname hợp lệ
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -showcerts
```

Lệnh này có thể hiển thị chain mà server HTTPS trình bày; **thành công ở gateway HTTPS không chứng minh proxy-to-proxy mTLS**. Với một mesh STRICT inbound, `s_client` từ bên ngoài mesh có thể thiếu **client workload certificate**, nên bị từ chối theo đúng chính sách. Kết quả verify của `s_client` còn phụ thuộc CA file và cách chương trình xác minh hostname; `-servername` chủ yếu chỉ đặt SNI, **không tự đảm bảo hostname verification đầy đủ** theo mọi OpenSSL version. Tránh `-verify 0` hoặc giải pháp bỏ kiểm cert để kết luận dịch vụ an toàn.

### 20.3. Không cần “nhìn hết private key” để kiểm rotation

Một báo cáo hữu ích có thể nêu:

```text
Source proxy leaf:
  SPIFFE URI SAN = spiffe://cluster.local/ns/shop/sa/checkout
  notBefore     = 2026-12-08T09:00:00Z
  notAfter      = 2026-12-09T09:00:00Z
  issuer        = mesh intermediate A
  fingerprint   = <redacted/public summary>

Destination proxy trust:
  active roots  = root A + root B (theo rollout có chủ đích)
  config sync   = SYNCED
  peer identity = spiffe://cluster.local/ns/shop/sa/checkout

Observation:
  mTLS established; 403 due to AuthorizationPolicy mismatch
```

Các giá trị trên hoàn toàn **giả lập**. Khi chỉ cần phân biệt quyền truy cập, không có lý do tải cả certificate chain/payload ra khỏi cluster. Mục tiêu là xác định **identity nào được peer xác thực**, không “sở hữu mọi key”.

## 21. Clock skew, CA outage và rotation: timeline quyết định

### 21.1. Một timeline giả lập

| Thời gian UTC | Sự kiện | Bằng chứng phù hợp |
|---|---|---|
| 08:00 | Cluster nodes synced; traffic bình thường | mTLS/HTTP success |
| 09:00 | CA issuer bắt đầu cấp leaf từ intermediate mới | CA issuance logs |
| 09:02 | 80% proxies nhận trust bundle mới | Secret/SDS summaries |
| 09:03 | Một node bị mất control-plane reachability | xDS/SDS/agent log |
| 09:10 | Source Pod trên node ấy fail verify một số upstream certs | Upstream transport failure details |
| 09:12 | Trust bundle ở node ấy còn bản cũ | Public root fingerprints/status |
| 09:20 | Owner restore SDS distribution theo change | Config/cert sync |
| 09:22 | mTLS handshake phục hồi, app errors giảm | Proxy logs + request success |

Thứ tự này **phù hợp trust bundle propagation lag**, nhưng còn cần loại trừ path/identity/filter chain khác. Nếu peer certificate không còn hạn thì cần phân biệt **leaf expiry** với CA trust mismatch. Nếu notBefore/NotAfter đúng nhưng node clock chạy lệch, log của node/proxy và NTP/clock diagnostics là dữ kiện.

### 21.2. Rollover đúng không phải xóa CA cũ ngay

Khi rotate root/trust anchors, phương án an toàn thường cần **giai đoạn các peers cùng trust chain cũ và mới** trước khi cấp leaf mới rộng rãi; chi tiết phụ thuộc PKI/mesh và chiến lược rollout. Xóa root cũ tức thời có thể khiến workloads chưa rotate bị từ chối; giữ root cũ vĩnh viễn cũng có rủi ro trust mở rộng không cần thiết. Worker vận hành không tự sửa CA bundles; trình bày **cửa sổ, điều kiện hoàn tất và rollout/rollback** cho owner bảo mật/nền tảng.

### 21.3. Đồng hồ và tài nguyên Pod

Pod restart, OOM kill, CPU throttling, DNS latency đến CA/control plane, network policy egress chặn CA/SDS, full disk trên node hoặc xDS connect flap có thể làm rotation fail. Tìm sự kiện đồng thời thay vì chỉ kiểm ngày hết hạn. Không tự chuyển **toàn mesh sang PERMISSIVE** để “giữ app chạy” vì tạo lỗ hổng downgrade khi không có chính sách chặn plaintext khác.

## 22. Case study A — Destination STRICT, client không có mesh proxy

**Bối cảnh mô phỏng:** Namespace `shop` triển khai `PeerAuthentication STRICT` cho `orders`. Client `checkout` Pod mới có sidecar và gọi `orders` HTTP 200; client `legacy-worker` chạy ở namespace khác chưa inject sidecar gửi HTTP plaintext tới cùng ClusterIP và bị reset/503.

### 22.1. Các dữ kiện

```text
Destination orders:
  PeerAuthentication: STRICT for workload TCP/8080
  inbound Envoy listener: mTLS expected
  Pod Ready: true
  EndpointSlice: 10.244.2.17:8080, ready=true

Client checkout:
  contains istio-proxy sidecar
  outbound cluster uses mesh mTLS
  outbound request -> orders:8080 => HTTP 200

Client legacy-worker:
  no istio-proxy / not ambient enrolled
  sends HTTP plaintext directly to orders PodIP:8080
  inbound proxy sees non-TLS bytes / fails TLS handshake
  application orders has no request log for failed attempt
```

Nếu packet trực tiếp đến inbound proxy và handshake TLS chưa bắt đầu đúng, đây là mẫu **mTLS policy mismatch do client chưa tham gia mesh**, không phải “server certificate expired”. Để chứng minh, kiểm proxy presence, TCP/TLS bytes hoặc server transport failure logs, policy inbound và cùng Service endpoint.

### 22.2. Không sửa bằng cách tắt STRICT vô điều kiện

Hướng thay đổi đúng thường là **đưa client vào đường mTLS** (onboarding mesh/revision/ambient enrollment, gateway phù hợp) hoặc thiết kế một kênh ngoại lệ có kiểm soát theo owner. Chuyển cả namespace sang `PERMISSIVE` có thể làm traffic chạy nhưng **đánh đổi xác thực workload**, đồng thời che lỗi injection rollout. Nếu có lý do cho ngoại lệ, cần threat model, phạm vi port/source, audit và thời hạn, không coi PERMISSIVE là fix mặc định.

**Hậu kiểm:** client mới và client cũ sau onboarding cùng tạo mTLS peer identities đúng; `orders` log request thành công; traffic plaintext trái phép tiếp tục không được chấp nhận trên đường đã yêu cầu STRICT.

## 23. Case study B — DestinationRule ép plaintext tới upstream STRICT

**Bối cảnh mô phỏng:** `checkout` có sidecar nhưng sau một cập nhật `DestinationRule`, chỉ traffic từ namespace `shop` gọi `orders` thất bại; namespace `ops` vẫn 200.

### 23.1. Chú ý policy áp ở nguồn

```yaml
# Fragment DestinationRule giả lập tại source namespace
spec:
  host: orders.shop.svc.cluster.local
  trafficPolicy:
    tls:
      mode: DISABLE
```

```text
Source checkout proxy:
  upstream cluster to orders has no TLS transport socket
  HTTP bytes sent plaintext toward orders:8080

Destination orders proxy:
  PeerAuthentication STRICT
  requests mesh mTLS peer authentication

Result:
  TLS negotiation cannot succeed, proxy transport failure/503
```

**Khác với Case A:** source **có sidecar**, nhưng **cấu hình hiệu lực** đang cố tắt TLS trên đúng upstream. So DestinationRule theo namespace/host/subset/port, xDS cluster transport socket ở `checkout`, inbound listener `orders`, log cả hai phía. Không mặc định mọi `DestinationRule DISABLE` tìm thấy ở cluster đều áp lên flow: rule visibility và specificity có thể khiến một policy không được sử dụng.

### 23.2. Kết luận và hậu kiểm

Nếu outbound cluster rõ ràng không dùng TLS, inbound STRICT, request trace khớp và rule DISABLE đúng destination, có cơ sở **mismatch client TLS origination vs server mTLS requirement**. Owner chỉnh rule phù hợp với mTLS service discovery (auto-mTLS hoặc `ISTIO_MUTUAL` theo design), deploy change có kiểm soát và xác minh proxy xDS synced.

Không đổi Server `PeerAuthentication` sang DISABLE để phù hợp client sai, trừ khi đó là **thay đổi security architecture** đã được duyệt. Hậu kiểm mTLS peer identity/HTTP success, nguồn tốt và nguồn bị cấm.

## 24. Case study C — Chứng thư leaf hết hạn trên một replica

**Bối cảnh:** `orders` có ba Pod. Chỉ các request được cân bằng vào `orders-3` thất bại TLS; `orders-1`/`orders-2` tốt. Một kỹ sư xem `kubectl get secret root-ca` thì thấy root còn hạn nhiều năm và kết luận không có lỗi chứng thư.

### 24.1. Mẫu đối chứng

| Yếu tố | Pod 1/2 | Pod 3 |
|---|---|---|
| Destination service account | `orders` | `orders` |
| App readiness | Ready | Ready |
| Inbound mesh cert leaf | Còn hạn | **Hết hạn** tại thời điểm T |
| Root trust certificate | Còn hạn | Còn hạn |
| SDS connection/rotation | Healthy | Issuance hoặc SDS stalled |
| Traffic từ cùng source | mTLS OK | TLS verification failure |

Root CA còn hạn **không nói gì** về leaf của từng proxy. Proxy Pod 3 có thể giữ cert hết hạn vì agent/CA reachability, identity request denied, node clock skew hoặc SDS update không thành công. Cần cert summary tại Pod 3, CA/agent log, Pod revision/clock và source-side verification failure reason.

### 24.2. Bằng chứng và hành động

Nếu source verify thấy peer cert Pod 3 quá hạn, các Pods khác phục vụ cùng Service tốt và Pod 3 đang dùng leaf quá hạn, kết luận phạm vi **certificate rotation failed on one proxy**. Owner điều tra CA/SDS issuance/transport và sửa theo runbook; **không** tăng thời hạn cert vô tội vạ hay bỏ certificate validation. Khi sửa được, active cert mới có validity đúng, source proxy xác thực và endpoints replicas đều phục vụ request.

**Giới hạn:** nếu lỗi chỉ xuất hiện khi Pod 3 được chọn nhưng cert vẫn còn hạn, kiểm xDS cluster/endpoint routing, Node CNI path, local policy và sidecar readiness trước khi gán leaf expiry.

## 25. Case study D — Trust bundle rollover lệch giữa namespaces

**Bối cảnh:** CA rotation đang thay intermediate/root từ A sang B. Namespace `shop` đã nhận trust bundle hỗ trợ chain B; namespace `ops` vẫn có root A. Workloads mới ở `shop` trình bày cert chain B; client proxy ở `ops` fail verify.

```text
Before rotation:
  All workloads leaf signed by A, all peers trust A

During rotation:
  shop source/destination proxies trust A+B
  ops source proxy trusts A only
  new shop backend leaf signed by B

Ops client -> new shop backend:
  TCP established
  TLS handshake initiated
  source-side verify: unknown CA / chain not trusted
```

Điều này khác lỗi **SPIFFE URI SAN không match**: trust verification fail **trước khi có thể chấp nhận danh tính** dù URI SAN string có thể đúng. Phải so **active trusted roots** của source proxy, issuer/chain của destination, thời điểm cert issuance, SDS rollout và control plane connectivity.

Đặc biệt chú ý: một số Pods cũ vẫn dùng leaf ký bởi A nên tiếp tục hoạt động; lỗi theo **Pod age/revision** có thể xuất hiện như ngẫu nhiên. Không xoá root A trước khi mọi workloads cũ rotate và mọi proxies trust B; không tự đổi secrets PKI. Owner phải xác nhận overlap/rollback/timing của rotation.

## 26. Case study E — Service account đổi, mTLS tốt nhưng AuthZ deny

**Bối cảnh mô phỏng:** Team đổi Pod `checkout` từ service account `checkout` sang `checkout-v2` khi rollout. Ngay sau đó requests GET `/orders/123` trả `403`, proxy log cho biết mTLS established và authorization denied.

```text
Old verified principal:
  cluster.local/ns/shop/sa/checkout

New verified principal:
  cluster.local/ns/shop/sa/checkout-v2

AuthorizationPolicy allow list:
  principals: [cluster.local/ns/shop/sa/checkout]
  operation: GET /orders/*
```

**Root cause không phải cert hết hạn:** workload cert mới hoàn toàn hợp lệ cho `checkout-v2`, nhưng **principal không match policy**. Điều tra bằng Pod `spec.serviceAccountName`, proxy-authenticated principal, AuthorizationPolicy hiệu lực và method/path thực. Một policy DENY hoặc CUSTOM authz cũng có thể gây 403, nên cần xác định rule/decision detail.

### 26.1. Không chữa bằng cách mở rộng allow quá mức

Chủ sở hữu cần xác nhận `checkout-v2` là service account hợp lệ và có quyền đọc orders hay không. Nếu được, cập nhật policy **hẹp theo identity/method/path** sau security review; nếu không, sửa deployment quay về đúng SA/identity. Không thêm wildcard principals hoặc chuyển sang PERMISSIVE để giảm lỗi 403.

**Hậu kiểm:** `checkout-v2` chỉ truy cập các paths được duyệt, principal không nằm allow list vẫn bị deny, mTLS/HTTP success và audit records giữ đúng nguồn gọi.

## 27. Case study F — Clock skew làm cert “chưa có hiệu lực”

**Bối cảnh:** Một node mất đồng bộ thời gian; các Pod trên node này thỉnh thoảng fail verify certificate mới xoay vòng. Cert `notBefore` là 10:00 UTC, nhưng một node có clock đọc 09:48 UTC.

```text
Certificate (public summary):
  notBefore = 2026-12-08T10:00:00Z
  notAfter  = 2026-12-09T10:00:00Z

Peer node actual host clock:
  2026-12-08T09:48:00Z
  certificate not yet valid relative to peer clock

Healthy nodes:
  synchronized clock at 10:00 UTC
  TLS handshake successful
```

Ở các TLS stacks khác nhau, invalid time có thể tạo `certificate verify failed`, `bad_certificate` hoặc transport failure có thông điệp khác. **Phải kiểm thời gian thực của peer đang verify**, không chỉ so time trên laptop người điều tra. Đồng thời xem source node và destination node, CA issuance time, NTP/PTP logs và thời gian đồng hồ trong container.

Nếu chứng cứ khớp, owner khắc phục **node time synchronization** và certificate issuance/scheduling, không cộng thêm vài ngày `notBefore` hoặc tắt certificate validation. Hậu kiểm mTLS từ/đến Pods trên node ấy, TLS endpoint ngoài và các ứng dụng nhạy thời gian; cảnh giác token expiry/JWT cũng có thể bị ảnh hưởng bởi clock skew.

## 28. Case study G — 503 no healthy upstream bị nhầm là mTLS failure

**Bối cảnh:** Client `checkout` gọi `orders` qua sidecar và nhận HTTP 503, nhưng không có TLS verify errors. Log proxy ghi `UH`/`no healthy upstream` (tên flag có thể khác theo version).

### 28.1. Kiểm endpoint trước chứng thư

```text
Kubernetes Service orders:
  DNS A -> ClusterIP 10.96.42.10
  port 8080 -> targetPort 8080

EndpointSlice:
  orders Pod 1, ready=False
  orders Pod 2, terminating=True
  no healthy eligible endpoints for new traffic

Source proxy:
  EDS shows no usable upstream for orders
  responds HTTP 503 without opening new TLS connection
```

Nếu proxy không chọn được endpoint, **chưa có upstream TLS handshake** để kết luận mTLS cert sai. Kiểm Pod readiness, EndpointSlices, labels, rolling update, proxy EDS sync và endpoint health; không tắt `PeerAuthentication`. Một client gặp 503 trong khi client khác OK có thể do **stale EDS hoặc endpoint subsets/traffic splitting**, cần so xDS states theo từng source.

### 28.2. Kết luận và hậu kiểm

Có căn cứ kết luận **upstream discovery/health** nếu source proxy có zero healthy upstream và EndpointSlice không có eligible endpoints trong cùng cửa sổ. Owner sửa readiness/rollout/selection policy, không rotate CA vì không có TLS verify attempt. Hậu kiểm mTLS ở các backend sau khi healthy và HTTP request success.

## 29. Case study H — Gateway HTTPS OK nhưng backend mesh mTLS fail

**Bối cảnh:** Browser truy cập `https://api.example.test` và TLS frontend handshake thành công. Ingress gateway trả `503`, backend không có access log cho request. Một nhóm cho rằng “certificate HTTPS public đã valid nên không thể là TLS”.

### 29.1. Hai chặng cần đọc độc lập

```text
Browser -> ingress gateway:443
  TLS server certificate DNS SAN api.example.test: VALID
  HTTPS request enters gateway

Ingress gateway -> orders.shop.svc.cluster.local:8080
  gateway's mesh identity: cluster.local/ns/ingress/sa/gateway
  backend PeerAuthentication STRICT
  outbound gateway cluster set to plaintext/incorrect TLS mode
  upstream mTLS handshake fails
  gateway sends HTTP 503 to browser
```

Frontend TLS tốt **chỉ nói browser→gateway**, không nói gateway→backend mTLS. Nếu backend yêu cầu authz của gateway principal, cũng có thể handshake tốt rồi **403**; phải phân biệt proxy upstream transport reason với RBAC logs. Kiểm gateway workload/cert/sidecar behavior, DestinationRule/auto-mTLS upstream cluster, backend policy và LB/endpoint health.

### 29.2. SNI và chứng thư ở gateway

Gateway `SIMPLE` thường terminate HTTPS; `PASSTHROUGH` có thể để backend terminate TLS; `MUTUAL` có thể yêu cầu client certificate ở phía **external client**. Nếu cấu hình route sai TLS mode/SNI, gateway có thể không định tuyến request ngay cả trước mesh hop. Lỗi ở một hop không sửa bằng việc thay tất cả certificate SAN. Hậu kiểm: từ browser TLS validation, HTTP business endpoint, gateway→backend peer identity đúng, AuthZ được giữ và logs không còn upstream failure.

## 30. Case study I — Ambient waypoint từ chối L7 dù ztunnel mTLS OK

**Bối cảnh mô phỏng:** Namespace `shop` enroll vào Istio ambient. API `orders` nhận kết nối TCP qua ztunnel, mTLS L4 đã thiết lập theo telemetry. Request `GET /orders/123` nhận 403, trong khi TCP connect vẫn tốt.

### 30.1. Đường cần quan sát

```text
Client Pod checkout (no sidecar)
    |
client ztunnel -> HBONE/mTLS -> waypoint L7 -> target ztunnel/Pod
                       |
             AuthorizationPolicy L7
             checks source principal and path
                       |
                   HTTP 403 deny
```

Sơ đồ là luồng logic minh họa, đường ztunnel/waypoint chính xác phụ thuộc ambient attachment/config. Lỗi có thể do **L7 authorization ở waypoint**, không phải ztunnel mTLS. Không gọi `kubectl logs checkout -c istio-proxy` vì ambient workload có thể không có sidecar; kiểm ztunnel/waypoint enrollment và metrics/logs theo quy trình của triển khai.

### 30.2. Phân biệt identity với HTTP route

Nếu ztunnel xác nhận peer identity và waypoint policy deny path, cert mTLS có thể hoàn toàn tốt. Kiểm `AuthorizationPolicy` hiệu lực trên waypoint/destination, HTTP method/path, principal và request ID, tránh thay PeerAuthentication kiểu sidecar không phù hợp ambient. Hậu kiểm allowed paths và denied paths để không phá bảo mật.

## 31. Case study J — Linkerd identity issuer rotation làm chỉ một nhóm proxy lỗi

**Bối cảnh:** Linkerd mesh dùng trust anchors và identity issuer. Sau thay issuer certificate, một nhóm old proxies chưa nhận trust changes hoặc identity certificate rotation thất bại; một nhóm khác phục vụ bình thường.

### 31.1. Bảng đối chứng giả lập

| Yếu tố | Nhóm OK | Nhóm FAIL |
|---|---|---|
| Proxy có mesh identity | Có | Có, nhưng cert/issuer/trust state lệch |
| Issuer/leaf validity | Còn hạn | Có leaf cũ/hết hạn hoặc chain issuer không trusted |
| Trust anchors | Active bundle có new issuer chain | Active trust chưa phù hợp |
| Source client identity | SA phù hợp | SA phù hợp; issue không phải policy source |
| Proxy log | mTLS established | Identity TLS verification/issuance failure |
| Pod readiness | Ready | Ready hoặc degraded |

Kiểm `linkerd check` (theo quyền), identity service/control-plane logs, proxy identity state/trust public cert metadata và thay đổi cert roots/issuers theo timeline. Không áp `istioctl proxy-config secret` hay cập nhật Istio CRDs vì đây là **Linkerd**. Nếu chứng thư được cấp bởi issuer mới nhưng trust anchors vẫn cũ, có thể dẫn đến fail chain verification; xác định **issuer ký bởi root nào** trước khi sửa.

### 31.2. Hậu kiểm

Phải giữ nguyên security model của Linkerd: peer identity xác thực được sau đồng bộ trust, authorization policy vẫn hạn chế đúng nguồn, application traffic phục hồi qua source/destination đã lỗi, và certs không cần export private keys. Cân nhắc rollback/overlap đúng PKI lifecycle; không “đánh dấu lại identity bằng dummy cert” để bypass lỗi.

## 32. Các ngộ nhận phổ biến về mTLS và workload certificates

| Ngộ nhận | Cách diễn giải đúng |
|---|---|
| “Có HTTPS nghĩa mesh mTLS chạy” | Có thể chỉ browser→gateway TLS; mesh hop riêng |
| “DNS resolve được nên chứng thư OK” | DNS không chứng minh TCP/TLS |
| “Pod Ready chứng minh sidecar identity hợp lệ” | Probe không kiểm mọi mTLS peers |
| “Service account name giống nhau thì trust chain chắc giống” | CA/root/trust bundle và trust domain cần kiểm |
| “SNI và SPIFFE ID là cùng một chuỗi” | SNI là route/server name; SPIFFE URI SAN là workload identity |
| “CN của cert đủ thay SAN” | Identity matching thường dùng URI SAN, DNS SAN cho HTTPS |
| “Cert còn hạn nghĩa mTLS chắc đúng” | Còn issuer, CA trust, SAN, EKU, clock, TLS mode |
| “Root CA còn hạn nên mọi leaf còn hạn” | Mỗi leaf có validity riêng |
| “PeerAuth STRICT tự bật TLS phía client” | Inbound expectation khác outbound origination |
| “DestinationRule ISTIO_MUTUAL là HTTPS public server” | Mesh identity/trust khác public HTTPS |
| “PERMISSIVE luôn an toàn vì app vẫn trả 200” | Có thể cho phép plaintext/bypass authenticated identity |
| “mTLS success bảo đảm app user có quyền” | AuthN workload khác AuthZ/user auth |
| “HTTP 403 là TLS handshake fail” | Thường đã có HTTP responder và AuthZ hoặc app deny |
| “Mọi Envoy 503 là cert lỗi” | Có thể EDS, route, upstream refused/timeouts |
| “Không có sidecar là thiếu mesh” | Ambient có ztunnel/waypoint |
| “iptable rule không thấy nghĩa không mTLS” | eBPF/CNI/ambient có dataplane khác |
| “openssl s_client tới STRICT mà fail nghĩa mesh sai” | Tool thiếu client identity đúng nên fail có thể được mong đợi |
| “TLS 1.3 PCAP luôn hiện certificate text” | Handshake cert/alerts có thể mã hóa |
| “Chỉ cần rotate cert ở Kubernetes Secret” | SDS/identity service/proxy active state có thể độc lập |
| “Cứ reboot Pod hàng loạt là khắc phục rotation” | Xóa dấu vết, tạo outage và che gốc CA/connectivity |
| “Thay root CA nhanh nhất để sửa 403” | 403 có thể AuthZ principal/path |
| “Một Service có thể dùng cùng principal cho mọi nguồn” | Mỗi source workload SA/namespace identity khác |
| “Policy trong Git chắc đã có ở Envoy” | Cần ACK/sync, effective listeners/clusters/secrets |
| “xDS SYNCED nghĩa cert valid” | Config sync và TLS peer verification là các bài kiểm riêng |
| “mTLS encryption bảo đảm payload end-to-end app-to-app” | Proxy có thể terminate trước khi đưa plaintext đến app |

**Nguyên tắc:** cứ khi thấy chữ “TLS” trong một log, phải ghi **ai nói TLS với ai và ở hop nào**; khi thấy “identity”, phải ghi **workload principal và trust domain**; khi thấy “denied”, phải xác định **authorization policy ở proxy/gateway/app nào**.

## 33. Sơ đồ quyết định: từ triệu chứng tới mTLS/identity/certificate

```mermaid
flowchart TD
    A["App/gRPC client báo lỗi qua service mesh"] --> B["Chốt source Pod/SA, destination, port, time, mesh mode"]
    B --> C{"DNS và TCP tới proxy/backend có hoạt động?"}
    C -->|"Không"| D["Kiểm route, Service/EDS, NetworkPolicy, listener, gateway"]
    C -->|"Có"| E{"Có TLS ClientHello và peer mTLS handshake?"}
    E -->|"Không"| F["Client không inject/enroll, bypass, DestinationRule plaintext, wrong port"]
    E -->|"Có nhưng fail"| G["Xác định proxy verify peer nào và TLS transport failure"]
    G --> H{"Lý do: trust/expiry/identity/protocol?"}
    H -->|"CA/issuer/chain"| I["So active trust bundles, SDS, cert chains hai phía"]
    H -->|"notBefore/notAfter"| J["Kiểm leaf expiry, clock nodes, CA rotation"]
    H -->|"SAN/principal"| K["So trust domain, namespace/SA, SPIFFE URI"]
    H -->|"TLS/SNI/ALPN"| L["Kiểm gateway mode, listener/filter chain, protocol"]
    E -->|"mTLS success"| M{"HTTP/gRPC kết quả?"}
    M -->|"403/RBAC"| N["So authenticated principal và AuthorizationPolicy"]
    M -->|"503/504"| O["Xem response flags/details, EDS, upstream TCP/HTTP"]
    M -->|"200 nhưng nghiệp vụ lỗi"| P["Ứng dụng, backend, user auth, tracing"]
    F --> Q["Đối chứng source OK và source FAIL, version/revision, network path"]
    I --> Q
    J --> Q
    K --> Q
    L --> Q
    N --> Q
    O --> Q
    P --> Q
    D --> Q
    Q --> R["Ghi bằng chứng, giới hạn, owner và phạm vi security impact"]
    R --> S["Change được duyệt + hậu kiểm mTLS, AuthZ, HTTP và nguồn âm tính"]
```

Sơ đồ này nhằm **chọn phép đo tiếp theo**, không phải công cụ tự xác định root cause. Một proxy có thể fail handshake vì cert mới được trust sai, đồng thời backend khác không healthy; xác định từng flow cụ thể, không gộp toàn bộ HTTP 503 vào “CA outage”.

## 34. Bài luyện tập có đáp án

**Bài 1.** Service DNS `orders.shop.svc.cluster.local` trả đúng ClusterIP, nhưng TCP SYN timeout trước khi đến destination proxy. Được kết luận certificate expired không?

*Đáp án:* Không. TLS handshake chưa bắt đầu; kiểm route, Service dataplane/EDS, NetworkPolicy, CNI, listener, gateway và return path trước.

**Bài 2.** Trong Istio sidecar mode, destination có `PeerAuthentication STRICT` nhưng client không có proxy, app gửi HTTP plaintext. Failure nào phù hợp?

*Đáp án:* Inbound proxy yêu cầu mTLS peer; plaintext từ non-mesh client có thể fail handshake/reset theo behavior hiện hành. Kiểm injection/enrollment và source route; không tắt STRICT mặc định.

**Bài 3.** Client có sidecar nhưng outbound `DestinationRule tls.mode: DISABLE` đến inbound STRICT. Là CA hết hạn hay policy mismatch?

*Đáp án:* Phù hợp **mismatch outbound plaintext vs inbound mTLS requirement**. Kiểm effective upstream cluster transport socket, rule scope, server listener và logs, rồi owner chỉnh origination theo thiết kế.

**Bài 4.** Envoy access log trả `503 UH no healthy upstream`, EndpointSlice toàn endpoints không Ready. Cần kiểm cert không?

*Đáp án:* Trước hết kiểm **backend discovery/health/readiness/EDS**; có thể chưa có upstream TLS attempt. Cert chỉ thành trọng tâm nếu transport logs có handshake/verify failure sau khi chọn endpoint.

**Bài 5.** Sau deploy đổi service account `checkout` sang `checkout-v2`, TLS peer identity mới hợp lệ, nhưng request trả `403 RBAC deny`. Root cause?

*Đáp án:* Principal được xác thực không match `AuthorizationPolicy` hoặc method/path/conditions. So SA/spec/proxy principal/AuthorizationPolicy; không rotate CA hay disable mTLS.

**Bài 6.** Một leaf cert còn hạn, nhưng peer fail `unknown_ca`. Cần kiểm gì?

*Đáp án:* Peer trust bundle và issuer chain, root/intermediate rollover, active SDS state. Cert còn hạn không bảo đảm chain tới trust anchor được chấp nhận.

**Bài 7.** Chỉ một replica lỗi `certificate expired` trong khi root CA còn hạn. Điều đó có mâu thuẫn?

*Đáp án:* Không. **Leaf validity** và CA validity riêng; so active leaf ở từng replica, SDS issuance/rotation, xDS connectivity và node clock.

**Bài 8.** URI SAN trong leaf cert là `spiffe://cluster.local/ns/shop/sa/checkout`. Mẫu nào sau đây là namespace và SA?

*Đáp án:* `shop` và `checkout`, theo cách định danh minh họa. `cluster.local` là trust domain; không phải DNS URL để client mở.

**Bài 9.** Đổi cluster trust domain từ `cluster.local` sang `prod.example` và policy allow chỉ principal cũ. Cert mới ký bởi CA trusted, nhưng request 403. Vì sao?

*Đáp án:* Principal/URI SAN mới **không match allow list/alias policy**. Cần kiểm trust-domain alias/federation và principal matching, không coi CA trusted đồng nghĩa mọi SA đều được phép.

**Bài 10.** `SNI=orders.shop.svc.cluster.local` khớp nhưng peer cert có URI SAN service account sai. Có thể mTLS identity verify fail không?

*Đáp án:* Có. SNI dùng chọn server/filter chain; peer identity thường kiểm URI SAN/trust domain và authorization. Hai thứ không mặc nhiên là một.

**Bài 11.** `openssl s_client` từ laptop thiếu client certificate bị STRICT mesh port từ chối. Được kết luận mesh không hoạt động?

*Đáp án:* Không. Tool không có chứng thư workload được tin cậy; từ chối có thể là **hành vi bảo mật đúng**. Kiểm mTLS từ proxy đã được enroll và metadata/cert hợp lệ.

**Bài 12.** TLS 1.3 PCAP không thấy plaintext certificate của server. Có thể kết luận server không gửi cert?

*Đáp án:* Không. Nhiều handshake messages sau ServerHello được mã hóa; dùng proxy TLS verification logs/cert summary đúng hop, không kỳ vọng passive capture giải mã toàn bộ.

**Bài 13.** Browser thấy HTTPS public cert hợp lệ, gateway trả `503`. Đã loại trừ lỗi mTLS gateway→backend chưa?

*Đáp án:* Chưa. Browser→gateway và gateway→mesh backend là **hai phiên TLS/identity khác nhau**. Kiểm upstream TLS policy, gateway workload principal/CA, endpoints và response flags.

**Bài 14.** Proxy source log `UF` nhưng `upstream_transport_failure_reason` không nói TLS, upstream Pod port refused. Root cause có chắc là SAN mismatch?

*Đáp án:* Không. `UF` mô tả upstream connection failure, không chỉ chứng thư. Nếu RST do không listener trên port, điều tra targetPort/app trước.

**Bài 15.** Một Pod không có container `istio-proxy`, nhưng cluster dùng ambient và Pod đã enroll ztunnel. Thiếu sidecar có phải lỗi?

*Đáp án:* Không. Ambient dùng ztunnel/waypoint theo config; kiểm enrollment và dữ kiện đúng component, không ép sidecar inference.

**Bài 16.** Ambient ztunnel bảo vệ L4 mTLS nhưng waypoint trả HTTP 403. Cần kiểm gì?

*Đáp án:* L7 AuthorizationPolicy ở waypoint, principal/method/path và request identity; không mặc định thay CA hay mTLS policy sidecar.

**Bài 17.** `istioctl proxy-status` báo `SYNCED` nhưng request từ client vẫn 503. Có được nói mTLS đã chắc chắn tốt?

*Đáp án:* Không. XDS sync không xác nhận TLS handshake/authorization hay backend endpoint healthy. Cần TLS/transport logs, active cert, listener/cluster/EDS và request ID.

**Bài 18.** Kubernetes Secret chứa CA root mới nhưng source proxy đang trust root cũ. Cần kiểm cái nào phản ánh runtime?

*Đáp án:* Active trust bundle ở **source proxy/SDS** và xDS update state. Secret mong muốn không chứng minh proxy đã load; không dump private key.

**Bài 19.** Client proxy fail verify `not yet valid` trên một node, leaf `notBefore=10:00Z` nhưng đồng hồ node 09:48Z. Hướng xử lý?

*Đáp án:* Kiểm/sửa đồng bộ node clock qua owner, CA issuance validity, NTP/PTP events; không tắt TLS verification hoặc kéo dài chứng thư bừa.

**Bài 20.** Một AuthorizationPolicy ALLOW GET `/orders/*` cho `checkout`. Request POST từ chính principal đó trả 403. Có nhất thiết sai cert?

*Đáp án:* Không. mTLS identity có thể đúng nhưng method/path không match allowed operation. Kiểm policy + request method/path/route.

**Bài 21.** Trong Istio `portLevelMtls: 8080` nhưng Service `port:80`, `targetPort:8080`. Policy đang nhắm cổng nào?

*Đáp án:* Port-level mTLS áp theo **workload port 8080**, không mặc định theo Service port 80. Kiểm listener thực và controller config.

**Bài 22.** Một Linkerd mesh có issuer mới; bạn chạy `istioctl proxy-config secret` và thấy không có proxy. Có đủ kết luận Linkerd identity chưa cấp không?

*Đáp án:* Không. Dùng tooling/identity control plane của **Linkerd**, active trust anchors/issuer/leaf và proxy logs đúng version. Istio tool không phản ánh Linkerd.

**Bài 23.** Proxy mTLS handshake thành công nhưng application HTTP response 500, database queue tăng. Đó là mTLS failure?

*Đáp án:* Chưa. Transport/authentication đã qua, lỗi có thể ở ứng dụng/DB backend. Ghép request ID, app logs, timing và metrics; không rotate certificates.

**Bài 24.** Chỉ một nguồn client thất bại dù destination Pod, Service, certificate đều giống nguồn khác. Vì sao phải so source identity?

*Đáp án:* Outbound policy, source SA/namespace, injection, trust bundle/SDS và AuthorizationPolicy có thể khác theo client. Một service-to-service path hoạt động không chứng minh mọi principals được phép.

**Bài 25.** Một nhóm đề nghị chuyển PeerAuthentication STRICT sang PERMISSIVE để sửa timeout tức thì. Cách phản hồi đúng?

*Đáp án:* Chưa chấp nhận thay đổi khi không có bằng chứng. Trước hết phân định TCP/TLS/AuthZ, nguồn/client enrollment, effective proxy configs; PERMISSIVE có thể cho phép plaintext và làm giảm mục tiêu bảo mật. Nếu có ngoại lệ chính đáng cần owner/security review, giới hạn và rollback.

### 34.1. Bài tổng hợp: từ 503 đến root cause

Giả sử sau rollout có dữ kiện:

```text
orders Service:
  DNS and EndpointSlice ready, targetPort=8080
Source checkout:
  sidecar present, outbound cluster no TLS transport socket
Destination orders:
  inbound PeerAuthentication STRICT for 8080
  inbound logs non-TLS bytes; app no request log
Client response:
  HTTP 503 from outbound proxy
Control plane:
  DestinationRule at source namespace with tls.mode=DISABLE
```

**Câu hỏi:** Có thể nêu kết luận gì và không nên làm gì?

*Đáp án:* Bằng chứng phù hợp **client outbound đang gửi plaintext do DestinationRule DISABLE, mâu thuẫn inbound STRICT**, chứ không có chứng cứ cert hết hạn. Cần xác minh rule effective scope/port và logs cùng request, sau đó chủ sở hữu sửa outbound TLS origination sang mode mesh hợp lệ; **không** đổi server sang PERMISSIVE/DISABLE hoặc mở whitelist toàn mạng. Hậu kiểm mTLS verified peer identity, HTTP 200, traffic plaintext bị từ chối và source vốn tốt không hồi quy.

### 34.2. Bài tổng hợp: phân biệt 403 với TLS verify failed

Một client mới dùng SA `reports-v2` đã có mTLS authenticated principal hợp lệ. Endpoint `/reports` trả HTTP 403; một client khác SA `reports` 200. `AuthorizationPolicy` chỉ ALLOW old principal. Lỗi nằm ở đâu?

*Đáp án:* **Workload authorization principal mismatch** do SA thay đổi; policy cho principal cũ không cho principal mới. Nếu `reports-v2` hợp lệ theo least privilege, owner cập nhật allow hẹp. Nếu không, rollback SA config. Không tự thay trust roots hoặc cho mọi service account; verify denied source vẫn denied.

## 35. Mẫu biên bản điều tra mTLS, danh tính workload và chứng thư

Mẫu sau là **số liệu giả lập** để minh họa một báo cáo có thể tái kiểm, không phải bằng chứng của bất kỳ cluster thật nào. Chỉ điền kết luận khi đã có **runtime data từ đúng hai phía**.

| Trường cần ghi | Ví dụ mô phỏng |
|---|---|
| Ticket/owner | INC-MESH-004, Platform + Security + Orders team |
| Thời gian/múi giờ | 2026-12-08T10:15:00+07:00 đến 10:30 |
| Cluster, namespace, revision | `prod-east` / `shop` / Istio revision được ghi thực |
| Source | Pod `checkout-abc`, SA `checkout`, node A |
| Destination | `orders.shop.svc.cluster.local:8080`, Pod `orders-def`, SA `orders`, node B |
| Kiểu mesh | Istio sidecar (không phải ambient), version đã kiểm |
| Traffic được thiết kế | HTTP app→proxy, mesh mTLS proxy→proxy, HTTP proxy→app |
| DNS/IP | Service VIP và EndpointSlice đúng, backend Ready |
| L4 transport | TCP established đến inbound proxy; không có IP routing failure |
| Triệu chứng | Source outbound proxy HTTP 503, target app không thấy request |
| Source cert summary | URI SAN `spiffe://cluster.local/ns/shop/sa/checkout`, notAfter còn hạn |
| Destination cert summary | URI SAN `spiffe://cluster.local/ns/shop/sa/orders`, còn hạn |
| Active trust bundles | Cả hai proxy có root/trust theo mesh design |
| PeerAuthentication | STRICT ở inbound workload TCP/8080 |
| DestinationRule effective | `tls.mode: DISABLE` ở source outbound cluster |
| AuthorizationPolicy | Có allow cho checkout; handshake chưa đạt tới authz |
| Proxy transport detail | Inbound thấy plaintext/non-TLS, upstream fail trước HTTP |
| xDS/SDS | Proxies sync, nhưng outbound transport socket dùng sai mode theo rule |
| Đối chứng | Source khác dùng ISTIO_MUTUAL/auto-mTLS và HTTP 200 |
| Giả thuyết đã loại | CA expiry, DNS failure, no healthy upstream (trong flow đo) |
| Root cause trong phạm vi đo | Outbound TLS origination mismatch so với STRICT inbound |
| Còn thiếu | Những source/ports khác chưa được kiểm; không khẳng định toàn mesh |
| Thay đổi được đề xuất | Owner sửa rule outbound theo mode mesh; security review |
| Kiểm an ninh | Plaintext trái phép bị chặn; principal deny vẫn deny |
| Rollback/monitoring | Change ID, thời gian, rollback, telemetry mTLS/HTTP |
| Hậu kiểm | HTTP thành công, peers được xác thực, no TLS verify failure, source khác không giảm |

### 35.1. Cách viết kết luận đúng mức chắc chắn

> Trong cửa sổ 10:15–10:30, request từ `checkout` đến `orders.shop.svc.cluster.local:8080` được DNS phân giải và upstream endpoint sẵn sàng. Envoy outbound của `checkout` dùng cluster **không có TLS transport socket** theo `DestinationRule tls.mode: DISABLE`, trong khi Envoy inbound của `orders` đang áp `PeerAuthentication STRICT` tại workload port 8080 và ghi nhận bytes không theo TLS; backend không nhận request. Đối chứng cùng endpoint từ client mTLS khác thành công. Các dữ kiện **hỗ trợ kết luận mismatch outbound plaintext và inbound mTLS requirement trên flow đã kiểm**. Cần chủ hệ thống điều chỉnh TLS origination với change/security review, không nới STRICT để né lỗi. Sau thay đổi phải chứng minh mTLS peer identities, HTTP nghiệp vụ và nguồn không được phép vẫn bị deny.

Nếu chỉ có `kubectl get peerauthentication` và `curl` 503 từ browser, **không được** ghi kết luận trên. Thay vào đó:

> Đã quan sát HTTP 503 từ một client, nhưng chưa xác định proxy nào tạo mã lỗi, chưa biết TCP/TLS upstream có được thiết lập hay không, chưa có cấu hình xDS/SDS hoặc response flags/details. Các giả thuyết đang mở gồm no healthy upstream, sai TLS origination, cert trust mismatch và AuthorizationPolicy. Đề nghị thu access logs có request ID từ proxy nguồn và đích, EndpointSlice, effective clusters/listeners, public certificate metadata và policy trong đúng phạm vi.

### 35.2. Bảo vệ dữ liệu trong báo cáo

- Không đính kèm **private key, CSR chứa khóa bí mật, service account token, JWT, toàn bộ Kubernetes Secret, Envoy config dump đầy đủ** vào hệ thống ticket chung.
- Nếu cần chứng minh cert identity, lưu **public issuer, serial/fingerprint, SAN, notBefore/notAfter** sau khi áp dụng classification/redaction.
- Không sao chép URI SAN/trust domain thật ra kênh công khai nếu chúng để lộ topology/namespace nhạy cảm; có thể dùng ID đã mã hóa theo chính sách.
- Chỉ lưu packet captures đúng phạm vi và retention policy; payload TLS có thể mã hóa nhưng IP/hostname/SNI/time vẫn là metadata nhạy cảm.
- Không dùng packet decryption trên production nếu chưa có authorization từ owner dữ liệu/bảo mật.

### 35.3. Ma trận xác minh trước–sau thay đổi

| Đường kiểm | Trước thay đổi | Sau thay đổi cần đạt |
|---|---|---|
| Client đang lỗi → destination | HTTP 503/TLS mismatch | mTLS established, request business OK |
| Client đang tốt → cùng destination | HTTP 200 | Vẫn 200, không tăng latency/errors |
| Non-mesh/plaintext client → STRICT destination | Bị từ chối | **Vẫn bị từ chối** theo thiết kế |
| Wrong service account → protected path | AuthorizationPolicy deny | **Vẫn deny** với audit đúng |
| Valid source principal → allowed path | Có thể thất bại do mTLS | Cho phép đúng method/path, log identity |
| Gateway → destination | Ghi TLS mode/identity theo hop | Không phá public HTTPS và mesh hop |
| Workload certs | Ghi issuer, SAN, expiry, trust active | Không còn cert stale/expired; rotation tiếp tục |
| LB/EndpointSlice | Ghi ready backends | Không phát sinh `no healthy upstream` |
| IPv4/IPv6 (nếu có) | Tách từng family | Không phá family vốn tốt |
| Rollout/restart theo kế hoạch | Ghi baseline/proxy revision | Source/dest Pods mới tiếp tục được cấp identity |

Một thay đổi giúp `curl` 200 nhưng làm **non-mesh client vào được qua plaintext** có thể là **thất bại bảo mật**, không phải xử lý sự cố thành công. Báo cáo cần cả **availability** và **authentication/authorization guarantees**.

## 36. Checklist vận hành và ghi nhớ

- [ ] Đã chốt **đúng cluster/context, namespace, source/destination workload, Pod/SA, port, time và request ID**.
- [ ] Đã biết mesh là **Istio sidecar, Istio ambient, Linkerd hoặc implementation khác**, không dùng tool/policy sai mesh.
- [ ] Đã vẽ đúng **TLS hop**, chỉ rõ app→proxy, proxy→proxy, gateway→proxy và proxy→app.
- [ ] Đã phân biệt **DNS/IP/routing/TCP failure** với **TLS handshake**: chưa có ClientHello thì chưa gọi cert verify failure.
- [ ] Đã kiểm Service VIP/EndpointSlice/targetPort/Pod readiness, không gọi `503 UH` là cert lỗi nếu không có healthy endpoint.
- [ ] Đã kiểm **source proxy hiện diện/enrollment** và excluded ports, direct-IP/bypass traffic, sidecar revisions.
- [ ] Đã đọc `PeerAuthentication` theo mesh/namespace/workload và **workload port** trong port-level overrides.
- [ ] Đã đọc `DestinationRule`/auto-mTLS **ở phía nguồn**, effective upstream cluster TLS mode, không chỉ một rule trong Git.
- [ ] Đã kiểm `AuthorizationPolicy` / gateway/waypoint policy khi **mTLS thành công nhưng 403**, không nhầm AuthN với AuthZ.
- [ ] Đã xác định **proxy nào đang xác thực certificate của peer nào**; phân biệt inbound vs outbound TLS verification.
- [ ] Đã kiểm **SPIFFE URI SAN, trust domain, namespace, service account/principal**, không nhầm SNI với SPIFFE.
- [ ] Đã xem `notBefore`/`notAfter`, issuer/intermediate/root chain, EKU nếu liên quan và active trust anchors.
- [ ] Đã kiểm **cert active ở đúng proxy/SDS**, không chỉ Kubernetes Secret hoặc public cert file không rõ nguồn.
- [ ] Đã kiểm **xDS/SDS sync**; biết SYNCED không chứng minh mTLS/HTTP thành công.
- [ ] Đã so cert/issuer/trust bundle **giữa Pod OK và Pod FAIL**, ghi fingerprint/serial public theo quyền.
- [ ] Đã xem **CA rotation/issuer rollovers, node clock, identity service connectivity, proxies restart** theo timeline.
- [ ] Với Linkerd, đã dùng **Linkerd identity/trust anchors/issuer** thay vì áp Istio CRDs.
- [ ] Với ambient, đã kiểm **ztunnel và waypoint** thay vì tìm `istio-proxy` trong Pod không có sidecar.
- [ ] Với ingress/egress, đã tách **public TLS certificate, gateway client mTLS và mesh mTLS** ở những hop riêng.
- [ ] Nếu TLS 1.3 capture không lộ certificate, đã dùng proxy metadata/logs; **không tự giải mã bằng key**.
- [ ] Đã đọc **response flags/details và transport failure reason**; không coi mọi `UF`, `UH`, `503` là trust error.
- [ ] Đã phân biệt `SNI`, `SAN`, `ALPN`, HTTP Host/path và application identity.
- [ ] Đã xác nhận **log component phát 403/503/504** và request có đến Pod app hay chưa.
- [ ] Không nới `STRICT→PERMISSIVE`, `DISABLE`, mở principal wildcard, tắt hostname verification hoặc thay CA để “thử nhanh”.
- [ ] Không thu private key, token, Secret hoặc mở Envoy admin debug endpoint ra mạng trái phép.
- [ ] Đã ghi đầy đủ **quan sát, giả thuyết, bằng chứng, giới hạn, owner, change/rollback** và security impact.
- [ ] Sau thay đổi, đã thử **mTLS thành công với source hợp lệ**, AuthZ cho phép đúng scope và **plaintext/principal không hợp lệ tiếp tục bị chặn**.
- [ ] Đã hậu kiểm HTTP/gRPC nghiệp vụ, TLS gateway và các nguồn vốn tốt, certificate rotation tiếp diễn không có drift.

### Ghi nhớ

**mTLS không chỉ là “có chứng thư”.** Một phiên mesh mTLS cần **đường kết nối tới đúng proxy**, TLS origination/inbound expectation tương thích, certificate chain được trust, **workload identity/SPIFFE principal đúng** và chứng thư có hiệu lực theo đồng hồ thực. Sau authentication, **AuthorizationPolicy và ứng dụng** vẫn có thể từ chối request vì identity hoặc quyền không khớp. Envoy HTTP 503 đôi khi chỉ là upstream endpoint rỗng hoặc connection refused, không phải TLS.

Quy trình đáng tin cậy là **chốt source/destination/TLS hop → xác nhận DNS/TCP và proxy enrollment → đọc effective client/server TLS policy → đối chiếu active cert/URI SAN/trust anchors/SDS/clock → xem response flags và AuthZ → liên kết với HTTP/gRPC request ID → thay đổi có phê duyệt → xác minh cả availability lẫn bảo mật**. Không chỉnh Service, gateway, chính sách mTLS hay PKI theo phỏng đoán; kết luận phải dựa trên chứng cứ từ đúng hai phía và đúng thời điểm.















