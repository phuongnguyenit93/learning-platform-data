# Phân biệt control plane lỗi với cấu hình cũ còn chạy tại data plane

## Mục tiêu bài học

Trong chương **Service mesh** của mô-đun **NETWORK_TROUBLESHOOTING**, bài này giải quyết một nghịch lý thường gặp khi xử lý sự cố: **control plane có vấn đề nhưng nhiều request vẫn thành công**, hoặc **control plane đã khỏe trở lại mà một số workload vẫn đi theo route/endpoint/chính sách cũ**. Nếu chỉ nhìn một biểu đồ HTTP 200, một Pod `istiod` Running hay một dòng “STALE”, kỹ sư có thể nhầm lỗi điều khiển, lỗi phân phối cấu hình và lỗi chuyển tiếp traffic thành cùng một nguyên nhân.

Mô-đun hướng tới quy trình chẩn đoán từ triệu chứng/phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP/gRPC; dùng công cụ đo đạc, log và packet capture để **khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán**. Với service mesh, cần bổ sung phép đo cho **đường phân phối cấu hình** và **đường xử lý request**.

Bài dùng **Istio/Envoy sidecar** làm ví dụ có tính thực hành, đồng thời giải thích giới hạn đối với **Istio ambient mode, Linkerd hoặc mesh/proxy khác**. Các lệnh và tên thành phần là ví dụ; phải xác minh phiên bản, revision, controller/data plane implementation và quyền thực tế trước khi áp dụng.

Sau bài học, bạn có thể:

- Phân biệt **control plane**, **data plane**, **Kubernetes API state**, **xDS discovery stream**, **cấu hình đang active** và **kết quả request**.
- Giải thích vì sao một Envoy proxy có thể tiếp tục xử lý bằng **last-known-good config trong bộ nhớ** sau khi mất kết nối xDS, và giới hạn khi proxy restart, endpoints thay đổi hoặc certificate hết hạn.
- Đọc các loại cấu hình **LDS, RDS, CDS, EDS**, đặt **SDS** và chứng chỉ/mTLS vào đúng đường phân phối; hiểu **ACK/NACK**, version, nonce, trạng thái sync và generation.
- Tách lỗi toàn control plane, lỗi theo revision/namespace/node, lỗi theo một proxy, lỗi một resource xDS và lỗi ứng dụng/backend.
- Đối chiếu `istioctl proxy-status` với `istioctl proxy-config listeners/routes/clusters/endpoints`, resource Kubernetes và telemetry thực.
- Phân biệt **Envoy đã nhận và chấp nhận phiên bản cấu hình** với **request có match route và backend còn sống**.
- Kiểm tra logs của control plane, lỗi xDS/TLS transport, quá trình reconcile và cập nhật EndpointSlice mà không restart tất cả proxies để “đồng bộ”.
- Nhận diện mTLS certificate/SDS expiry và gateway, workload identity, NetworkPolicy/CNI hoặc DNS gây lỗi dù route xDS còn tồn tại.
- Viết giả thuyết có thể bác bỏ, thu bằng chứng **trước–sau** thay đổi, bảo vệ thông tin cấu hình và bàn giao owner đúng lớp.

> **Nguyên tắc:** “Control plane down” không đồng nghĩa “toàn bộ traffic down”; “data plane đang trả HTTP 200” không đồng nghĩa “cấu hình mới đã tới tất cả proxies”. Hãy xác định **phiên bản cấu hình nào đang được proxy nào sử dụng, vào thời điểm nào, cho flow nào**.

## 1. Sự cố mở đầu: Istiod mất kết nối nhưng request cũ vẫn thành công

Một nhóm vận hành cập nhật rule để chuyển 10% traffic từ phiên bản `v1` sang `v2` của dịch vụ `checkout`. Sau thay đổi:

- Một số Pod client vẫn gửi 100% traffic đến `checkout-v1`.
- Nhiều request cũ vẫn HTTP 200 và p95 latency không tăng đáng kể.
- Một số workload vừa khởi động không thiết lập kết nối qua mesh như mong muốn.
- `istioctl proxy-status` cho thấy một nhóm proxies **STALE** ở RDS hoặc EDS.
- Logs của control plane có lỗi phân phối xDS hoặc một instance `istiod` vừa restart.

Có ít nhất năm giả thuyết cần kiểm chứng:

1. **Control plane không available hoặc bị phân vùng:** không gửi được cấu hình mới, nhưng proxies cũ còn giữ state đã nhận.
2. **Control plane còn khỏe nhưng proxy mất stream xDS:** chỉ một số workloads không nhận update.
3. **Control plane gửi update nhưng Envoy NACK:** proxy có thể giữ cấu hình hợp lệ trước đó, còn object Kubernetes mới đã lưu.
4. **Route đúng nhưng endpoint discovery cũ hoặc backend lỗi:** request có thể tới Pod v1 đã bị thay, bị reset hoặc timeout.
5. **Control plane và xDS đều bình thường; metric nhìn sai:** sticky connection, retry, session affinity, labels/namespace/host không match, hoặc proxy đang được quản lý bởi revision khác.

Không có giả thuyết nào được xác nhận chỉ bằng **một Pod `istiod` Running** hoặc **một dòng proxy STALE**.

### 1.1. Bốn câu hỏi ưu tiên

- **Thay đổi nào đáng lẽ có hiệu lực?** Route, cluster, endpoint, policy, workload identity hay certificate nào; tại generation và thời điểm nào?
- **Proxy cụ thể đang chạy gì?** Listener/route/cluster/endpoints/secret nào đã active, thuộc revision/control plane nào?
- **Control plane đã làm gì với update?** Nhận Kubernetes event, tính config, gửi xDS, nhận ACK hay NACK, còn stream không?
- **Traffic thực đi đâu?** Access log/request ID cho biết upstream nào được chọn, backend nào nhận và status/TLS/transport ra sao?

## 2. Hai mặt phẳng và các nguồn sự thật khác nhau

### 2.1. Control plane

Control plane thường xử lý:

- Quan sát resources và discovery state: Services, Pods, EndpointSlices, mesh policies/routing objects.
- Tính cấu hình phù hợp từng proxy dựa trên namespace, service discovery, revision, labels, workload identity và mesh topology.
- Phân phối dynamic configuration cho proxies qua **xDS** hoặc giao thức/cơ chế tương đương.
- Trong một số mesh, tham gia **chứng chỉ/CA** và luồng cấp credential; cấu trúc SDS/cert distribution tùy implementation.

Ví dụ trong Istio, `istiod` là thành phần chính của control plane. Tên Deployment, namespaces, revision và pod labels **không bắt buộc giống nhau** giữa các cài đặt.

### 2.2. Data plane

Data plane trực tiếp nhận/chuyển traffic:

- Envoy sidecar, gateway proxies hoặc các thành phần data plane khác.
- Listener, filter chains, routing, upstream clusters và endpoint pools.
- TLS/mTLS, HTTP/2/gRPC processing, retries/timeouts/circuit breakers.
- Policy/telemetry thực thi tại proxy hoặc các thành phần phù hợp.

Một Envoy đã có cấu hình hợp lệ thường có thể tiếp tục xử lý traffic hiện tại **mà không phải hỏi control plane cho từng request**. Vì vậy control plane ngừng phản hồi trong thời gian ngắn **không nhất thiết làm traffic cũ ngừng ngay**.

### 2.3. Sơ đồ tách hai luồng

```mermaid
flowchart TB
  K["Kubernetes API<br/>Service, EndpointSlice, mesh configs"] --> CP["Control plane<br/>Istiod / discovery controllers"]
  CP -->|"xDS stream + ACK/NACK"| A["Envoy A<br/>LDS RDS CDS EDS / SDS"]
  CP -->|"xDS stream + ACK/NACK"| B["Envoy B<br/>LDS RDS CDS EDS / SDS"]
  CP -->|"xDS stream + ACK/NACK"| C["Envoy C<br/>LDS RDS CDS EDS / SDS"]
  CLIENT["Client / app traffic"] --> A
  A -->|"TCP/TLS/HTTP/gRPC"| S["Backend service/endpoints"]
  B -->|"TCP/TLS/HTTP/gRPC"| S
  C -->|"TCP/TLS/HTTP/gRPC"| S
  K -. "State mong muốn, không phải per-request verdict" .-> S
```

Mũi tên “SDS” trong sơ đồ chỉ biểu thị **secret/config delivery liên quan**, không khẳng định SDS luôn dùng chung stream/đích với ADS. Trong Istio sidecar, workload certificate thường được agent phân phối cho Envoy qua cơ chế SDS, agent có thể liên hệ CA/control plane riêng. Trong ambient mode, luồng và thành phần phân phối khác.

### 2.4. Năm lớp cần đo riêng

| Lớp | Dữ liệu cần có | Không tự chứng minh |
|---|---|---|
| **Desired Kubernetes state** | Route/policy/Service/EndpointSlice mới đã lưu, generation | Proxy đã nhận |
| **Control plane process** | Pod/instance ready, logs, watches, xDS push health | Mọi proxy đang connected |
| **Per-proxy delivery** | Stream/xDS type, sent version, ACK/NACK, status | Envoy đang route đúng flow |
| **Applied data-plane state** | Active listener, route, cluster, endpoints, TLS secrets | Backend còn khỏe và request thành công |
| **Observed traffic** | Client/proxy/backend logs, TCP/TLS/HTTP/gRPC, request ID | Cấu hình mới được áp trên mọi proxy/region |

**Không gộp** các lớp này thành cột “mesh healthy=true”.

## 3. xDS: cấu hình không đến dưới dạng một gói nguyên khối

### 3.1. Những loại xDS phải phân biệt

| Loại | Viết tắt | Điều proxy học | Khi stale thường thấy |
|---|---|---|---|
| Listener Discovery Service | **LDS** | Listener/filter chain/tầng nhận traffic | Port/listener/filter không được cập nhật |
| Route Discovery Service | **RDS** | Virtual hosts/routes, match, routing weights, rewrites | Traffic vẫn theo route v1, canary weight cũ |
| Cluster Discovery Service | **CDS** | Upstream cluster definitions, connection policy | Thiếu cluster mới hoặc cluster config cũ |
| Endpoint Discovery Service | **EDS** | Các endpoint/address/port/health cho cluster | Proxy còn chọn Pod IP cũ, không thấy endpoints mới |
| Secret Discovery Service | **SDS** | TLS cert/key/trust/secret config theo implementation | Rotation/mTLS trust/cert gặp vấn đề, nhưng phải phân biệt agent/CA |
| Các loại khác | ECDS, VHDS, v.v. | Extension/filter hoặc cấu hình khác tùy proxy/mesh | Không giới hạn kiểm chỉ LDS/RDS/CDS/EDS nếu mesh dùng extensions |

Một thay đổi **VirtualService route weight** thường liên quan RDS, nhưng có thể kích hoạt cập nhật liên quan cluster/endpoints tùy controller. Một Pod bị thay IP thường ảnh hưởng EDS; không đủ chứng cứ để nói LDS phải thay.

### 3.2. Discovery stream và ACK/NACK

Trong các triển khai Envoy xDS, control plane gửi resources với thông tin version và nonce; proxy phản hồi bằng **ACK** hoặc **NACK** tùy protocol/type/version. Ghi nhớ:

- **ACK:** proxy chấp nhận một cập nhật ở cấp xDS tương ứng; **không** xác nhận backend đang lắng nghe, request matching thành công hay KPI kinh doanh khỏe.
- **NACK:** proxy từ chối cập nhật do điều kiện lỗi; proxy có thể tiếp tục dùng **cấu hình hợp lệ trước đó** cho resource/config liên quan thay vì áp bản lỗi.
- **Version/nonce:** giúp liên kết response và phản hồi; nonce không phải timestamp, version không nhất thiết bằng Kubernetes `metadata.generation`.
- **Stream connected:** có kênh điều khiển, nhưng có thể chưa nhận bản mới, chưa ACK hoặc đang chờ dependences; kết nối TCP/gRPC hoạt động **không tự đồng nghĩa đồng bộ**.
- **SotW xDS** và **Delta xDS** có semantics subscribe/update/ACK khác nhau; không diễn giải một con số version toàn cục cho mọi resources khi implementation dùng granular versions.

Cách nói an toàn: “Proxy A đã ACK RDS version V theo cơ chế trạng thái của controller; cần kiểm active route và request match”, thay vì “ACK RDS tức traffic chắc đã chuyển sang v2”.

### 3.3. Các thay đổi có thể đến không đồng thời

```text
T0  VirtualService route weight 0% -> 10% được cập nhật ở API.
T1  Control plane quan sát cấu hình mới.
T2  Proxy A nhận/ACK RDS; proxy B chưa nhận.
T3  EndpointSlice thay Pods v2; EDS được tính/push tiếp.
T4  Proxy A route một phần tới v2; proxy B vẫn route theo v1.
T5  Một Pod v1 bị terminate, proxy B còn EDS cũ -> connect fail.
```

Timeline này **minh họa**, không mô tả thứ tự bắt buộc của Istio: config push có thể gộp, bị debounce, resources khác nhau được cập nhật khác lúc, proxy được chọn/loại theo scope. Bài toán là lấy **timestamp per-proxy và active state**, không giả định mọi proxy đổi cùng thời điểm.

### 3.4. Envoy không hỏi control plane mỗi request

Sau khi nhận config, Envoy có thể:

- Xử lý traffic mới bằng listeners/routes/clusters/endpoints đang có trong bộ nhớ.
- Duy trì upstream/downstream connections hiện hữu, connection pools và route decisions theo semantics áp dụng khi request bắt đầu.
- Dùng circuit breakers/timeouts/retries của cấu hình trước đó.

Do đó control plane outage có thể chỉ bộc lộ rõ khi **có thay đổi mới**, **proxy mới khởi động**, **backend bị thay IP** hoặc **cert cần rotate**. Một HTTP 200 từ connection đang sống không chứng minh config propagation đã hoạt động.

## 4. “Last-known-good” là gì và không bảo đảm điều gì?

### 4.1. Định nghĩa thực dụng

**Last-known-good (LKG)** ở đây là **bộ cấu hình động gần nhất mà data plane đã chấp nhận và đang sử dụng**. Khi stream xDS ngắt hoặc một update NACK, một Envoy đang chạy **thường có thể tiếp tục với cấu hình hiện hành trong bộ nhớ** theo semantics loại resource và implementation.

Không suy “config cũ chắc được lưu bền vững trên disk”. Dynamic xDS state có thể không được giữ như nhau qua proxy process restart/container replacement. Một proxy khởi động mới phụ thuộc bootstrap config và việc nhận dynamic xDS cần thiết.

### 4.2. Bảng trạng thái khi control plane mất

| Thành phần/flow | Có thể tiếp tục? | Điều cần chứng minh |
|---|---|---|
| Existing TCP/HTTP connections trên Envoy đang sống | **Có thể** | Connection state, cert/session, peer vẫn reachable |
| New requests qua listener/route đã được Envoy active | **Có thể** | Listener/route/cluster/endpoints còn hợp lệ, proxy không bị restart |
| Newly added VirtualService/HTTPRoute policy | **Chưa chắc** | Proxy đã nhận/ACK và active state có resource mới? |
| Backend Pod mới với endpoint IP mới | **Chưa chắc** | EDS đã cập nhật tại proxy xử lý flow? |
| Endpoint cũ vừa terminate | **Nguy cơ lỗi** | Envoy còn chọn địa chỉ không còn phục vụ? |
| Proxy mới start sau control-plane outage | **Có nguy cơ fail bootstrap/sync** | Readiness, xDS availability, bootstrap/dependency |
| mTLS workload certificate sắp hết hạn | **Có nguy cơ fail khi expire/renew** | CA/agent/SDS path và expiry theo workload |
| Gateway route vẫn active nhưng backend certificate đổi | **Có thể fail upstream TLS** | SDS/trust/SNI/cert rotation trên đúng TLS leg |

Từ “có thể” là quan trọng: hành vi tùy proxy version, nguồn discovery, listener state, TLS/certificate, networking và cách controller/mesh thiết kế.

### 4.3. Cấu hình cũ có thể vừa hoạt động vừa gây nguy hiểm

Một route cũ trỏ tới Pod vẫn hoạt động sẽ tiếp tục HTTP 200. Nhưng nếu chính sách mới **thu hồi truy cập** (authorization), cấu hình cũ chưa nhận đồng nghĩa **thay đổi kiểm soát truy cập chưa có hiệu lực ở proxy đó**. Đây không chỉ là vấn đề availability mà còn là **security exposure**.

Không kiểm tra bằng cách gửi dữ liệu thật từ người dùng trái quyền để “xem bị chặn chưa”. Dùng synthetic requests/identity được phê duyệt và phối hợp security owner, ưu tiên phát hiện propagation lag trong hệ thống giám sát.

### 4.4. TTL/lease không phải một lời bảo đảm phổ quát

Một số discovery/config systems có TTL/heartbeat/expiration, hoặc proxy có local cache/agent. Không suy mọi Envoy xDS config “sống mãi” hay “tự chết sau N giây” nếu chưa xác minh protocol/version và policy thực. Kết luận phải dựa trên **active proxy config và control-plane/discovery status**.

## 5. Ma trận quyết định: control plane lỗi hay proxy đang giữ config cũ?

### 5.1. Bốn trạng thái dễ bị nhầm

| Trạng thái | Dấu hiệu điển hình | Sự thật cần kiểm |
|---|---|---|
| **A. Control plane unavailable rộng** | Nhiều proxies mất xDS, CP errors/restarts; traffic cũ vẫn OK | Độ phủ pods/revisions, CP readiness/network, LKG per proxy |
| **B. Control plane khỏe, một proxy mất xDS** | Hầu hết SYNCED, một nhóm STALE/disconnected; CP metrics chung OK | Pod-specific route/DNS/TCP/TLS/auth tới CP, node/sidecar version |
| **C. Update NACK hoặc không được sinh cho proxy** | CP available, một resource/version không áp; config cũ còn active | Rejection reason, resource semantics, scope/namespace/selector |
| **D. Data plane config đúng nhưng traffic lỗi** | xDS SYNCED/active route chuẩn, backend connect timeout/TLS/app 5xx | CNI/Service endpoints, mTLS, backend, return path |

Những trạng thái này **có thể đồng thời tồn tại**. Ví dụ Istiod overload gây một số streams drop trong lúc một VirtualService sai syntax làm NACK ở proxies khác. Không buộc mọi symptom vào một nhãn duy nhất.

### 5.2. Các câu “điều tra xong” nhưng sai

- “Istiod Running nên không có vấn đề control plane.”
- “Istiod down nên toàn bộ request chắc 503.”
- “Envoy SYNCED nên canary 10% đã tới mọi client.”
- “Có RDS STALE nghĩa toàn control plane chết.”
- “EndpointSlice cập nhật thì mọi Envoy đã có endpoint IP mới.”
- “Proxy vẫn HTTP 200 nghĩa policy mới đã được áp.”
- “Restart proxy xong hết lỗi nghĩa đã biết root cause.”

Mỗi câu bỏ qua **một ranh giới quan sát**. Phải xác định proxy/cấu hình/flow/thời điểm.

## 6. Bài thử phân biệt: thay đổi mới vs request dùng tuyến cũ

### 6.1. Vì sao health check tuyến cũ không đủ?

Một workload test `GET /health` qua route cũ có thể luôn thành công trong control-plane outage. Trong cùng thời điểm, policy mới chưa đến và Pod mới không nhận traffic. Đo request `GET /health` chỉ chứng minh **một đường cũ có thể phục vụ**.

Phép đối chứng phù hợp khi đã có change được duyệt:

1. **Known old route:** request synthetic hiện hữu, có thể thành công qua LKG.
2. **Known new route/version:** request synthetic mới được kỳ vọng match; so proxy A vs proxy B.
3. **New endpoint:** nếu Pod IP thay, so EDS active ở từng proxy với Kubernetes EndpointSlice.
4. **New proxy:** xem bootstrap/sync của workload vừa tạo theo rollout bình thường, không tự recreate Pod production để “test”.
5. **Security change:** nếu có, kiểm bằng identity test được owner phê duyệt.

Nếu old route OK nhưng new route fail riêng ở proxies STALE, xDS propagation là giả thuyết mạnh hơn “mọi backend down”. Tuy nhiên **new route fail có thể do config semantics sai**; cần đọc NACK/status và active route.

### 6.2. Vẫn cần phân biệt traffic reuse

Client HTTP/2 multiplexing, connection pooling, retry hoặc sticky sessions có thể làm cùng client tiếp tục dùng upstream cũ mặc dù proxy đã nhận config mới. Đọc proxy access logs **route name, upstream cluster/host, request ID** thay vì chỉ tỉ lệ response count. Nếu có nhiều replicas/control planes, test có thể chạm proxy khác qua load balancer.

### 6.3. Không tạo “test route” trên production để thử CP

Các thử nghiệm “thêm route mới”, “đổi weight”, “kill Istiod” hay “restart sidecar” đều làm thay đổi môi trường. Dùng **thay đổi đã xảy ra hợp lệ** hoặc môi trường lab/chaos test được phê duyệt. Trong incident thực, ưu tiên **read-only comparison** giữa desired state và active proxy config.

## 7. Preflight: xác định mesh implementation, cluster, namespace, revision

### 7.1. Không giả định mọi Pod đều có Envoy sidecar

Istio có nhiều dataplane modes: classic **sidecar**, **ambient** với ztunnel và waypoint (tùy phiên bản/chính sách), gateway proxies. Linkerd thường dùng proxy riêng với cơ chế control/discovery khác; Consul và những mesh khác cũng khác. Không chạy `istioctl proxy-config` rồi kết luận mọi dataplane trong cluster đều được đo.

### 7.2. Xác định Kubernetes context và phạm vi

```bash
# Đọc cluster context hiện tại, không thay context.
kubectl config current-context

# Tìm workloads trong namespace đích đã được cấp quyền.
kubectl -n shop get pods -o wide --show-labels
kubectl -n shop get deployments -o wide

# Namespace labels cho biết có thể có injection/revision policy.
kubectl get namespace shop --show-labels

# Xem resource cụ thể, tránh in toàn bộ secrets/env.
kubectl -n shop get pod checkout-client-example -o yaml
```

Tên `shop`/`checkout-client-example` chỉ minh họa; thay bằng object thực đã được owner xác nhận. Một Pod có label injection enabled chưa chắc sidecar được inject vào Pod đang chạy; xem `spec.containers`, injected annotations/revision và status thực.

### 7.3. Inventory Istio control plane đúng revision

```bash
# Namespace istio-system chỉ là ví dụ phổ biến, không bắt buộc.
kubectl -n istio-system get deployments,pods,services -o wide --show-labels

# Phân biệt nhiều control-plane revisions nếu có.
kubectl -n istio-system get pods --show-labels

# Nếu CRDs Istio được cài và RBAC cho phép:
kubectl -n shop get virtualservices.networking.istio.io
kubectl -n shop get destinationrules.networking.istio.io
kubectl -n shop get peerauthentications.security.istio.io
kubectl -n shop get authorizationpolicies.security.istio.io
```

Nếu một loại CRD không có hoặc thiếu quyền, ghi **khả năng quan sát bị giới hạn**. Namespace của Istiod, revision name, labels và deployment có thể khác tùy cài đặt. Không đồng nhất “một Pod tên istiod đã Ready” với **toàn bộ revision/control-plane replicas** đang khỏe.

### 7.4. Gắn proxy với control plane quản lý thật

Một cluster có thể có:

- Nhiều `istiod` revisions phục vụ các workloads khác nhau.
- Proxies được inject lâu trước khi namespace label thay đổi.
- Gateway proxies dùng revision khác sidecar ứng dụng.
- Nhiều clusters trong multi-primary/multi-network mesh.

Ghi **proxy ID, Pod namespace/node, mesh revision, Istio/Envoy version, xDS management address** theo dữ liệu được phép. Không lấy logs của revision A để kết luận proxy B thuộc revision B đã nhận push.

### 7.5. Snapshot thời gian quan trọng

```text
T_change     : Kubernetes/mesh resource đã cập nhật
T_observed   : CP controller nhận/reconcile update
T_push       : CP gửi xDS tới proxy
T_ack/nack   : Proxy phản hồi
T_active     : Active config dump có version/route mới
T_request    : Request dùng route/upstream nào
```

Những mốc này không phải tất cả đều có sẵn trong một log; **không tự tạo timestamp khi thiếu**, và chú ý lệch clock, retries, connection reuse. Có thể đọc các mốc tương đối từ event/log/metrics nhưng phải gắn nguồn.

## 8. Kiểm sức khỏe control plane: tiến trình, dependency và coverage

### 8.1. “Ready” là một điểm, không phải end-to-end xDS

```bash
# Đọc control-plane components, phù hợp namespace thực.
kubectl -n istio-system get deployments,pods,services -o wide
kubectl -n istio-system get events --sort-by=.lastTimestamp

# Sau khi đã xác minh Pod Istiod đúng revision:
kubectl -n istio-system describe pod istiod-example
kubectl -n istio-system logs istiod-example \
  --since=20m --timestamps --tail=300
```

`istiod-example` là placeholder, không chạy nguyên xi. `kubectl logs` là đọc nhưng có thể chứa thông tin nhạy cảm, lỗi push config chứa hostnames/identities. Không chia sẻ raw logs ngoài phạm vi incident. Events có retention ngắn; không thấy sự kiện không chứng minh không có restart/partition.

### 8.2. Bốn khía cạnh control plane

1. **Process health:** replicas ready, restarts/OOM, CPU/memory, liveness/readiness, overload.
2. **Kubernetes watch/discovery:** có nhận thay đổi VirtualService, Service, EndpointSlice, Pods, namespace labels, registry state không?
3. **xDS serving:** gRPC streams có kết nối, push queue/latency/error/NACK có tăng không?
4. **Proxy coverage:** những proxies nào thuộc revision này, proxy nào bị missing/stale, update type nào bị ảnh hưởng?

Một instance Istiod Ready nhưng cache/watch bị lag hoặc xDS streams bị reset vẫn có thể phục vụ một số probes health và làm chậm config. Ngược lại một Pod istiod restart chưa chắc toàn control plane mất nếu còn replicas khác.

### 8.3. Log có ý nghĩa hơn việc grep “error” chung

Tìm theo **proxy ID, cluster/namespace, resource name/type, xDS stream identity, version, nonce/timestamp** khi schema log có hỗ trợ. Những dấu hiệu cần phân biệt:

- xDS stream disconnect/reconnect/transport errors.
- Push queue delay, slow/unhealthy clients, gRPC RESOURCE_EXHAUSTED hoặc saturation.
- Invalid configuration/validation errors, rejected resources.
- Endpoint watch/informer cache lag.
- Cert/CA/auth issues giữa proxy agent và discovery service.
- Revision mismatch và proxy version incompatibility.

Không suy một `context canceled` hoặc gRPC EOF là outage toàn bộ: có thể do proxy restart, scale-in, TCP idle disconnect hoặc client rotation bình thường. Cần tỷ lệ/tác động và correlation.

### 8.4. Metrics cần giám sát theo revision và proxy cohort

Các nhóm metrics hữu ích (tên thực tế khác theo release/vendor):

- Số connected xDS clients / stream reconnections.
- Push count, push queue depth, push latency, push failures và NACKs.
- Discovery/sync state per proxy/resource type.
- Control plane CPU, memory, throttling, OOM, readiness.
- Cache/watch resync lag và số EndpointSlice changes.
- Envoy listener/route/cluster updates, request success/errors theo proxy.
- Secret/certificate expiry/rotation health.

Không hard-code một metric `pilot_*` bất kỳ mà không kiểm exporter/version và dimensions; một counter tổng tăng không chứng minh proxy đang lỗi là tác nhân. Cần **per-proxy/revision/time window**.

## 9. Đọc per-proxy sync status: SYNCED, STALE, NOT SENT

### 9.1. Istioctl proxy-status là bước đầu hữu ích

```bash
# Liệt kê proxies và trạng thái phân phối xDS theo Istio.
# Phải dùng istioctl version tương thích và kubeconfig đúng cluster.
istioctl proxy-status
```

Trong các phiên bản phổ biến, output có các cột dạng LDS/RDS/EDS/CDS, Istiod instance và sync state. Tên cột/trạng thái không bất biến qua mọi release. Từ khóa như `SYNCED`, `STALE` hoặc `NOT SENT` thường cần hiểu là **trạng thái quan sát từ góc độ control plane**, không phải trực tiếp đọc toàn bộ active xDS state bằng packet capture.

### 9.2. Diễn giải có kiểm chứng

| Kết quả hiển thị | Giả thuyết có giá trị | Bước kiểm bổ sung |
|---|---|---|
| Phần lớn `SYNCED`, vài Pod `STALE` | Per-proxy stream/update mismatch | Proxy ID/revision, CP logs, config dump |
| Chỉ EDS stale | Endpoint update lag hoặc subscription/change issues | EndpointSlice vs Envoy endpoints, NACK/stream |
| RDS stale, EDS synced | Route update chưa applied hoặc khác version | Desired VirtualService vs active routes |
| Nhiều loại `STALE` cùng một revision | CP push outage/partition hoặc proxy cohort unreachable | Istiod replicas/revision, xDS stream logs |
| `NOT SENT` ở một loại | Có thể không cần resource/subscription phù hợp | Listener/route/cluster dependencies, controller scope |
| Mọi proxy `SYNCED` nhưng 503 | Backend/no healthy endpoints, TLS/mTLS, CNI, application | Proxy access/error logs và backend tests |
| Proxy hoàn toàn không xuất hiện | Không injected/ambient mode, không registered, permission/version/context | Pod containers, ztunnel/waypoint, revision, RBAC |

**Quan trọng:** “NOT SENT” không mặc định là lỗi; có thể proxy không subscribe loại resource đó hoặc implementation không phân phối trong ngữ cảnh ấy. Phải biết expected state.

### 9.3. Một ví dụ phân nhóm

```text
Proxy                        CDS     LDS     EDS     RDS
checkout-client-a.shop       SYNCED  SYNCED  SYNCED  SYNCED
checkout-client-b.shop       SYNCED  SYNCED  STALE   STALE
checkout-client-c.shop       SYNCED  SYNCED  SYNCED  SYNCED
checkout-gateway.edge        SYNCED  SYNCED  SYNCED  SYNCED
```

Đây là output **mô phỏng**, không phải schema chính thức. Nó gợi ý không nên tuyên bố “toàn control plane down” nếu phần lớn proxies còn đồng bộ. Cần đọc active RDS/EDS của `checkout-client-b` và xác định nó còn xDS stream, update bị NACK hay đơn giản config chưa được gửi đến do không match scope.

### 9.4. So proxy status với thực tế đang chạy

**Bước tiếp theo bắt buộc:** lấy config dump hoặc `istioctl proxy-config` của proxy **cụ thể**. Một trạng thái sync không thay thế đối chiếu route weight, cluster name, endpoint IPs, listener chain, TLS secrets và access logs cùng request.

## 10. Đọc data-plane config bằng công cụ chỉ đọc

### 10.1. Istioctl proxy-config

```bash
# Thay tên Pod và namespace bằng đối tượng thực.
istioctl proxy-config listeners checkout-client-b -n shop
istioctl proxy-config routes checkout-client-b -n shop
istioctl proxy-config clusters checkout-client-b -n shop
istioctl proxy-config endpoints checkout-client-b -n shop

# Tùy phiên bản, xem options lọc một resource/cluster cụ thể:
istioctl proxy-config routes --help
istioctl proxy-config endpoints --help
```

Những lệnh này dùng để **quan sát active proxy config** theo công cụ Istio, không phải thay đổi. Phụ thuộc control-plane/sidecar type, version, RBAC và cách tiếp cận Envoy admin interface. Không in toàn bộ dump lên channel công khai; nó có thể chứa nội bộ cluster, route domains, cert metadata/identity hoặc cấu hình nhạy cảm.

### 10.2. Mối quan hệ LDS–RDS–CDS–EDS

```text
Client request
   |
   v
Listener (LDS) -> HTTP connection manager / filters
   |
   v
Route config + virtual host/path (RDS)
   |
   v
Destination cluster (CDS)
   |
   v
Load assignment / endpoints (EDS)
   |
   v
Upstream TCP/TLS -> Pod/backend
```

Đây là cấu trúc thường gặp với Envoy HTTP routing; một số routes có **static/inline** config, original_dst, DNS clusters, logical DNS hoặc extension-specific behavior thay vì EDS thông thường. Không khẳng định mọi cluster đều có EDS.

### 10.3. Phương pháp so desired vs active

Với thay đổi “10% tới checkout-v2”:

1. **Desired:** tìm VirtualService/route object đúng namespace/host, destination subsets và weights.
2. **Listener:** proxy thực có listener/filter chain cho service/port không?
3. **Route:** active route của proxy có đúng match và destination cluster/weights không?
4. **Cluster:** tên cluster và DestinationRule/subset có được tạo theo labels/ports không?
5. **Endpoints:** cluster đích có EDS entries cho v1/v2 với Pod IP:port hiện hợp lệ không?
6. **Traffic:** proxy access logs ghi upstream nào được chọn cho synthetic request cùng request ID?
7. **CP:** có push/ACK/NACK liên quan route/cluster/EDS không?

Khi route đúng nhưng cluster v2 **không có endpoints**, lỗi không còn đơn thuần “RDS stale”; cần tập trung EndpointSlice/discovery/subset labels hoặc Pod readiness.

### 10.4. Envoy admin interface không nên công khai

Một số Envoy sidecars có admin interface, ví dụ local `127.0.0.1:15000` trong một số Istio profiles. Endpoints như `/server_info`, `/config_dump`, `/clusters` và `/stats` có thể cung cấp trạng thái chi tiết, nhưng **địa chỉ/port không cố định** và có thể bị vô hiệu theo security policy.

- Không expose admin port ra Service/LoadBalancer/public internet.
- Không gọi các admin endpoints **thay đổi trạng thái** như logging level/drain/reload khi chỉ cần readback.
- `/config_dump` có thể chứa secret-related config và nội dung nhạy cảm; ưu tiên `istioctl proxy-config` có phạm vi.
- Việc `kubectl port-forward` tới admin interface tạo luồng mới và có thể vượt ranh giới quan sát; phải được policy owner cho phép, không tự thực hiện ở production.
- **Không** đưa TLS private key, SDS secret dump hoặc full bootstrap/envvars vào ticket.

### 10.5. Active config và nguồn đã gửi không phải cùng một snapshot

CP có thể đã ghi “sent route V” nhưng Envoy NACK, nên active route vẫn V-1. Ngược lại CP process restart mất in-memory push metrics nhưng proxy vẫn active config V. Nối bằng **proxy identity, resource type/name, version/nonce, ACK/NACK và timestamp**, không so các số version khác miền ngữ nghĩa như thể chúng là số nguyên liên tục.

## 11. Endpoint thay đổi: Kubernetes thấy mới, proxy vẫn giữ EDS cũ

### 11.1. Vì sao lỗi xảy ra sau rolling deployment?

Ví dụ:

```text
T0: EndpointSlice có:
    checkout-v1 Pod A IP 10.42.1.10
    checkout-v1 Pod B IP 10.42.1.11

T1: Rolling update:
    Pod A terminate
    Pod C IP 10.42.2.30 Ready
    EndpointSlice được cập nhật

T2: Proxy B mất stream EDS và còn:
    10.42.1.10, 10.42.1.11

T3: Proxy B chọn 10.42.1.10 -> connect reset/timeout
    Proxy A đã nhận EDS mới và chọn 10.42.1.11/10.42.2.30
```

Kết quả: một nhóm requests lỗi mặc dù Kubernetes Service/Pod mới Ready, các proxies khác ổn, và một Envoy đang chạy vẫn có RDS/LDS hợp lệ. Đây là **stale EDS** có tính tác động rõ rệt, không thể sửa bằng tăng số replica Istiod nếu không xác định stream tại proxy B.

### 11.2. EndpointSlice so với Envoy endpoints

```bash
# Kubernetes endpoints được công bố cho Service mục tiêu:
kubectl -n shop get service checkout -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl -n shop get pods -l app=checkout -o wide

# Endpoint view của proxy đang phục vụ request lỗi:
istioctl proxy-config endpoints checkout-client-b -n shop
```

Đọc cả **IP:port, readiness/serving/terminating, node/zone, subset labels và health states**; không chỉ đếm endpoints. Một số proxy dùng locality, circuit breaking và outlier detection làm host được chọn khác với toàn bộ list; không phải mọi Pod IP trong EndpointSlice đều được dùng cho một cluster/subset.

### 11.3. Không suy từ count khác nhau rằng CP chết

Envoy EDS có thể:

- Không nhận đủ endpoints do scope/subset selectors.
- Loại endpoints unhealthy/outlier-ejected hoặc cập nhật health flags.
- Chỉ nhận locality/cluster-specific view.
- Dùng direct DNS/static clusters, không theo EndpointSlice như giả định.
- Bị network path/CDS subscription error dù CP khỏe.

Cần xem **expected endpoint set của cluster mà request chọn**, không dùng tổng Pod count toàn namespace làm đối chứng duy nhất.

### 11.4. Data plane còn endpoint cũ nhưng lỗi không nằm ở route

Một HTTPRoute/VirtualService đã RDS SYNCED vẫn có thể kết nối endpoint cũ vì EDS stale. Kết luận đúng là: **“Route decision đã đúng nhưng upstream endpoint selection bị lỗi/cũ tại proxy X”** khi có config dump và access/error logs chứng minh; không thêm VirtualService rule mới.

## 12. NACK: cấu hình mới bị từ chối, cấu hình cũ vẫn phục vụ

### 12.1. Tình huống dễ nhầm với control plane outage

Kubernetes API đã chấp nhận một object mesh mới; `istiod` replicas đều Ready, nhiều proxies còn kết nối xDS. Nhưng route mới **không được active**, trong khi route cũ vẫn trả HTTP 200. Nhìn từ người dùng, nó giống “proxy không cập nhật được vì control plane down”.

Nếu logs/metrics cho thấy Envoy **NACK RDS/CDS/LDS** với lỗi cấu hình, đó là một nhánh điều tra khác:

```text
T0: Proxy A active route config V12.
T1: Control plane gửi xDS response V13.
T2: Envoy A NACK response V13 (lỗi cấu hình được ghi).
T3: Envoy A vẫn xử lý request với active config V12.
T4: Controller sửa/sinh lại update hợp lệ V14.
T5: Envoy ACK V14; active config mới được xác minh.
```

Đây là **mô hình minh họa**, không có bảo đảm rằng string version luôn là V12/V13 hoặc toàn bộ resources đều giữ nguyên khi NACK một response. Chi tiết phụ thuộc **SotW/Delta xDS, resource type và semantics của Envoy**. Đúng trọng tâm là **một response bị từ chối có thể để lại config hoạt động trước đó**, gây cảm giác CP đã áp thay đổi nhưng traffic chưa đổi.

### 12.2. Nhận diện NACK đúng cách

Nguồn bằng chứng nên ghép:

1. CP logs ghi **xDS response sent**, proxy ID, type URL và version.
2. Proxy/CP logs ghi **NACK** hoặc error detail, nonce/resource tương ứng.
3. `istioctl proxy-status` có thể báo mismatch/STALE cho type liên quan.
4. Active config của proxy thiếu update mới hoặc vẫn chứa bản cũ.
5. Request ID/access log cho thấy proxy chọn route/upstream cũ.

Một dòng error trên CP **không đủ** nếu không gắn đúng proxy/type/version; một cấu hình YAML parse được ở API **không đủ** để chắc Envoy sẽ chấp nhận.

### 12.3. Các nhóm lỗi từ chối update

- Route/filter config không hợp lệ cho phiên bản Envoy cụ thể.
- Cluster reference bị thiếu hoặc dependency chưa sẵn sàng.
- Extension/filter type chưa được data plane hỗ trợ.
- TLS secret/filter chain mismatch hoặc chính sách sinh cấu hình sai.
- Version skew giữa CP và proxy, do rollout nhiều revisions.
- Một phần resource không tương thích schema xDS sau upgrade.

Không khẳng định mỗi trường hợp đều tạo NACK: một số thay đổi sai ở tầng mesh **được control plane validation/analyzer phát hiện trước khi gửi xDS**, một số bị reject ở per-proxy, một số vẫn ACK nhưng hoạt động không như kỳ vọng. Tìm **error text ở đúng tầng** trước khi quy nguyên nhân.

### 12.4. ACK không có nghĩa không có lỗi logic

Một route được Envoy ACK có thể hợp lệ về cấu trúc nhưng:

- Match sai hostname nên không bao giờ được chọn.
- Trỏ tới cluster có zero healthy endpoints.
- Gửi sai SNI/trust roots khi upstream mTLS.
- Thiết lập timeout quá ngắn cho ứng dụng.
- Được áp ở proxy khác với proxy đang thực nhận traffic.

Do đó “RDS SYNCED” là **bằng chứng phân phối**, không phải bài kiểm tra routing nghiệp vụ.

## 13. Control plane khỏe nhưng không gửi cấu hình đến proxy đang lỗi

### 13.1. Tài nguyên Kubernetes nằm ngoài scope phân phối

Một `VirtualService` mới có thể tồn tại mà một workload vẫn không được nhận route đó vì:

- `hosts` hoặc `gateways` không áp cho loại request/mesh gateway đang xét.
- Namespace visibility, `exportTo`, sidecar scoping hoặc discovery selectors hạn chế phạm vi.
- `DestinationRule` subsets/labels không khớp những Pods hiện có.
- Workload thuộc control-plane revision khác, config source khác.
- Route chỉ dành cho ingress gateway nhưng request đang đi qua sidecar client khác.
- Cluster có nhiều mesh networks hoặc exported services khác nhau.

Không gọi đây là lỗi transport xDS trước khi xác định **proxy có thật sự được kỳ vọng subscribe/nhận resource**.

### 13.2. Xác minh desired config trong Istio theo phạm vi

```bash
# Các CRDs dưới đây là Istio-specific; chỉ đọc nếu có và RBAC cho phép.
kubectl -n shop get virtualservices.networking.istio.io -o yaml
kubectl -n shop get destinationrules.networking.istio.io -o yaml
kubectl -n shop get sidecars.networking.istio.io -o yaml

# Kiểm một workload cụ thể đã biết:
kubectl -n shop get pod checkout-client-b -o yaml

# Đọc active routes/clusters ở ĐÚNG proxy:
istioctl proxy-config routes checkout-client-b -n shop
istioctl proxy-config clusters checkout-client-b -n shop
```

`-o yaml` của toàn bộ resources có thể chứa hostnames, namespace policies và topology nội bộ. Lọc resource cụ thể nếu đã xác định và tránh gửi bản dump ra ngoài. Không sửa `Sidecar`/`exportTo`/revision label nhằm “đẩy lại toàn bộ xDS” khi chưa có chứng cứ.

### 13.3. Route chỉ tồn tại ở ingress gateway, không ở mọi sidecar

Một rule cho `gateways: [public-ingress]` có thể là ingress-facing config, không tự được inject vào route config egress của mọi sidecar. Ngược lại route cho `mesh` có thể khác route của edge proxy.

**Cách kiểm:** Gắn request cụ thể với proxy thực: ingress gateway A, sidecar client B hoặc waypoint C. So active RDS trên **proxy mà TCP flow đi qua**, không lấy bất kỳ proxy trong namespace làm đại diện toàn cluster.

### 13.4. Revision pinning gây “một nhóm mãi cũ”

Khi mesh nâng phiên bản:

```text
Proxy A -> istiod rev-2026-01 -> nhận cập nhật kiểu 1
Proxy B -> istiod rev-2026-07 -> nhận cập nhật kiểu 2
Proxy C -> revision không còn khỏe -> stale
```

Tên revisions minh họa. Cluster có thể đã đổi namespace label sang revision mới nhưng **Pods cũ chưa được tái tạo/inject lại**. Quyết định rollout/restart thuộc owner; chỉ đọc `pod.spec.containers`/labels/annotations, CP instance mapping và Istio version. Không kết luận Pod B đang dùng revision mới chỉ vì namespace hiện có label mới.

### 13.5. Control plane API watch lags

CP process Ready và gRPC xDS connected, nhưng discovery cache/Watch lag làm **không tạo push mới** dù Kubernetes EndpointSlice vừa cập nhật. Khác với NACK:

- CP có thể chưa nhận/hợp nhất change event.
- Không có xDS version mới để proxy ACK.
- Proxies giữ active config cũ nhưng không báo transport failure rõ.

Cần timestamp Kubernetes resource update, CP discovery logs/metrics, push timestamp và active endpoints ở per-proxy. Không suy từ “không NACK” rằng mọi update đã đến.

## 14. Đường xDS riêng: DNS/TCP/TLS/gRPC tới control plane

### 14.1. XDS management connection không phải application connection

```text
Proxy/agent -> DNS discovery service/control-plane endpoint
            -> TCP connect
            -> TLS/mTLS trust/auth
            -> gRPC ADS/xDS stream
            -> config response
            -> ACK/NACK

App client -> local proxy -> upstream service
           -> TCP/TLS/HTTP/gRPC dữ liệu nghiệp vụ
```

Cả hai có thể cùng dùng TLS/gRPC, nhưng **destination, certificate identity, timeout và đường mạng khác nhau**. Một ứng dụng HTTP 200 không chứng minh proxy đã gRPC-connect tới CP.

### 14.2. Các lỗi đường xDS cần phân biệt

| Triệu chứng | Giả thuyết | Bằng chứng |
|---|---|---|
| CP service không resolve từ proxy node/agent | DNS/network service discovery | Resolver, service endpoints, DNS logs |
| TCP connect timeout tới xDS endpoint | Firewall/CNI/route/NAT/CP service | SYN/SYN-ACK, networkpolicy, CP listener |
| TLS alert/unknown CA | Trust/cert/identity sai | Handshake logs, cert SAN/issuer/trust metadata |
| gRPC stream reset/reconnect | CP overload/rollout/network idle timeout | Stream timings, CP restarts, error codes |
| Stream live nhưng không push route | Scope/watch/debounce/config generation | Desired resource timestamp, push logs |
| Response gửi nhưng NACK | Invalid/unsupported xDS resource | NACK detail, active config cũ |
| ACK thành công nhưng traffic lỗi | Dataplane/upstream/application | Route/endpoint selection, packet/log |

### 14.3. Không dùng một phép probe TCP đơn lẻ làm bằng chứng xDS OK

Từ môi trường được phép, một TCP connect tới control plane port có thể thành công nhưng:

- Server không chấp nhận mTLS identity.
- gRPC stream fails ngay sau TLS.
- CP controller không nhận updates từ API.
- Proxy bị reject vì version/revision/authorization.
- Proxy vẫn dùng active config cũ do update chưa gửi.

Probe network giúp loại trừ **một tầng**, không thay CP/proxy telemetry. Không mở xDS admin/management ports ra Internet để test.

### 14.4. Bản chất nhiều stream và nhiều control plane endpoints

CP service có thể load-balance tới nhiều instances; một proxy gắn một instance không khỏe trong khi proxies khác dùng replica tốt. Một global health check có thể che mất **per-instance** errors. Khi hệ thống có nhiều revisions/clusters, ghi target instance/revision nếu tool hiển thị, không giả định proxy có thể nhận update từ tất cả instances một cách tương đương.

### 14.5. Đồng bộ thời gian

Một disconnect lúc `09:10:01 UTC` và update lúc `16:10:03 ICT` chỉ cách nhau 2 giây, không phải 7 giờ. Ghi cả timezone/clock sync; xDS version/nonce không phải timestamp. Nếu logs không có ID đủ correlation, ghi mức chắc chắn thấp và yêu cầu telemetry bổ sung đúng owner.

## 15. SDS, workload certificate và mTLS: còn route nhưng TLS bắt đầu lỗi

### 15.1. Tuyến dữ liệu và vòng đời chứng chỉ có nhịp khác nhau

Control plane outage có thể không làm HTTP traffic ngừng ngay nếu routes/endpoints còn active. Nhưng workload mTLS cert, CA bundle hoặc trust roots có **thời hạn** và cần rotation. Khi certificate không thể refresh, sau một khoảng thời gian endpoint có thể gặp TLS handshake failures, ngay cả khi RDS/CDS/EDS vẫn giữ cấu hình hợp lệ.

**Không có con số TTL mặc định phổ quát**: phụ thuộc mesh version, issuer, CA/SDS model, workload policy và security settings. Không kết luận sau “24 giờ là mọi traffic chết” hoặc “cert luôn tự rotate không cần CP”.

### 15.2. Tách ba đường liên quan

```text
A. Istio config/control:
   Istiod -> xDS -> listener/route/cluster/endpoint updates

B. Workload identity/certificate (mô hình ví dụ):
   Proxy agent <-> CA/issuer -> workload cert/trust metadata
   Proxy agent -> SDS/local secret delivery -> Envoy TLS contexts

C. Data traffic:
   Client proxy -- mTLS using current cert/trust --> Server proxy
```

Có thể có external CA/SPIRE/CSI/sidecar agent/ztunnel với triển khai khác. Không suy SDS luôn là cùng TCP connection xDS ADS đến Istiod hoặc cert luôn do Istiod trực tiếp ký.

### 15.3. Các triệu chứng cần phân biệt

| Triệu chứng | Nhánh điều tra |
|---|---|
| Routes còn active, mTLS mới bắt đầu fail sau một khoảng outage | Chứng chỉ/rotation/SDS/CA dependency |
| Một nhóm Pods fail khi cert mới thay | Trust bundle mismatch theo revision/proxy |
| TCP connect thành công nhưng peer báo x509/unknown CA | mTLS identity/SAN/trust/clock |
| Proxy restart rồi không có workload cert | Bootstrap/agent/CA reachability và secret provisioning |
| Public ingress TLS thành công nhưng service-to-service mTLS fail | Frontend vs internal mesh TLS leg |
| Cert còn hiệu lực nhưng HTTP 403 | AuthorizationPolicy/application auth, chưa chắc TLS |

### 15.4. Cách đọc mà không lộ private key

```bash
# Kiểm metadata cert/identity có thể đọc từ công cụ đã phê duyệt.
# Lưu ý output và trường có thể khác theo Istio version.
istioctl proxy-config secret checkout-client-b -n shop

# Trạng thái Pod/agent logs đúng workload.
kubectl -n shop get pod checkout-client-b -o wide
kubectl -n shop logs checkout-client-b -c istio-proxy \
  --since=20m --timestamps --tail=200
```

`istioctl proxy-config secret` có thể hiển thị metadata liên quan secret/certificate và trong một số chế độ có thông tin nhạy cảm; **không dán raw secret dump**. Nếu Pod không có container tên `istio-proxy` (ambient hoặc custom), lệnh không áp dụng. Không đọc Kubernetes Secret private-key data hoặc chạy `openssl pkey` trên production key như phép thử mặc định.

### 15.5. Khi TLS fail mà CP vẫn SYNCED

Một certificate trust problem có thể làm Envoy không thiết lập upstream mTLS **trong khi xDS ACK/SYNCED**. Ngược lại mTLS data traffic vẫn OK dù CP tạm mất. Đây là lý do phải có **TLS leg, certificate expiry và trust evidence** ngoài proxy sync status.

## 16. Cấu hình mới đã active nhưng request vẫn đi đường cũ

### 16.1. Đừng vội gọi đó là stale xDS

Một proxy có route weight 90/10 mới trong active RDS nhưng dashboard cho thấy gần 100% traffic v1 trong vài phút. Các khả năng:

- Số request nhỏ và phân phối ngẫu nhiên dao động; 10% không đảm bảo cứ 10 request có đúng một tới v2.
- Sticky sessions, consistent hash, source affinity hoặc cookie route.
- Retry/routing policy khiến lần đầu tới v2 nhưng cuối cùng thành công ở v1.
- Dashboard lọc sai label/cluster, hoặc route traffic đi qua proxy khác.
- Request đang dùng một long-lived HTTP/2/gRPC connection với semantics pooling/stream binding.
- Active route match không trúng Host/path/headers của request thật.
- Weight áp cho một route khác, còn traffic thực match route có precedence cao hơn.

### 16.2. Một phép thử quan sát mạnh

Với synthetic request được phê duyệt và cùng Host/path/identity:

1. Chọn một proxy path đã xác định và ghi request ID.
2. Xác nhận active RDS **có route mong muốn**.
3. Access log ghi **matched route/cluster, upstream host**, retry attempts nếu có.
4. Backend v1/v2 logs ghi request ID đã nhận ở đâu.
5. Lặp với đủ samples để phân biệt phân phối, không bắn load ngoài policy.
6. So kết quả với proxies đang STALE nếu có.

Nếu active config đúng và request match cluster v1 do policy/hash, đây **không phải bằng chứng control plane bị down**.

### 16.3. Long-lived connection và xDS update

Một config update không nhất thiết cưỡng bức đóng tất cả existing connections; có các semantics draining/filter-chain replace và HTTP/2 stream handling tùy Envoy. Một HTTP/2/gRPC stream đã mở có thể tiếp tục theo state tại thời điểm chọn upstream, trong khi **request mới** có hành vi khác. Không dùng một stream đã sống hàng giờ làm probe duy nhất của route vừa deploy.

### 16.4. Negative test theo security policy

Nếu update là đổi `AuthorizationPolicy` từ allow sang deny một identity, nên kiểm:

- Proxy nào có active policy/filter phiên bản mới?
- Synthetic request bằng identity được phép/không được phép ra sao?
- Có bypass path, mTLS mode khác hoặc gateway khác không?

Chỉ thực hiện với test accounts đã được security owner cấp quyền. Không dùng token khách hàng để chứng minh lỗ hổng, không thêm policy "allow all" để thử.

## 17. Khi traffic lỗi dù xDS đồng bộ: trở lại TCP/TLS/HTTP

### 17.1. xDS sync là trạng thái cấu hình, không là trạng thái backend

Envoy có thể SYNCED ở LDS/RDS/CDS/EDS nhưng:

- Cluster có zero healthy endpoints vì outlier detection/health checks.
- EndpointSlice liệt kê ready Pod nhưng process không listen ở port.
- CNI/NetworkPolicy/iptables/eBPF làm SYN timeout.
- DNS cluster external name resolve fail hoặc traffic qua egress gateway.
- mTLS SAN/trust/CA mismatch hoặc peer authorization.
- Backend trả HTTP 500/503, gRPC UNAVAILABLE/DEADLINE_EXCEEDED.
- Envoy circuit breaker/connection pool overflow hoặc max streams.
- Path trả qua node khác bị mất do NAT/conntrack/return routing.

Do đó investigation không dừng ở `istioctl proxy-status SYNCED`.

### 17.2. Bảng lớp lỗi thực

| Client thấy | Câu hỏi | Phép đo |
|---|---|---|
| DNS failure | App lookup tới service FQDN nào, mesh DNS capture có bật? | Resolver/app logs, DNS query/reply |
| TCP connect timeout | Proxy gửi SYN tới Pod/remote IP nào? | Access/error logs, connection telemetry, 2 PCAP |
| TCP reset | Ai phát RST? Backend, sidecar, gateway? | Capture cùng tuple, proxy reset reasons |
| TLS handshake fail | Mesh peer identity/SNI/trust/cert expiry? | TLS logs, cert metadata, mTLS policy |
| HTTP 404 | Route match Host/path? Backend trả 404 hay proxy? | Route config, upstream status, app log |
| HTTP 503 | No healthy upstream, cluster overflow, backend 503? | Endpoint health, proxy response flags, req ID |
| HTTP 504 | Connect/response timeout ở hop nào? | Per-hop timings, upstream logs, response path |
| gRPC 14 | HTTP/2/proxy stream reset hay business UNAVAILABLE? | grpc-status/trailers, h2/ALPN, deadline logs |
| HTTP 200 nhưng sai version | Route weight, sticky/hash, proxy path, dashboard? | Matched route/upstream host + backend request ID |

### 17.3. mTLS không đồng nghĩa application HTTPS

Mesh service-to-service mTLS có thể bảo vệ **TCP leg giữa proxies** trong khi ứng dụng bên trong nói HTTP plaintext tới local sidecar. Một `curl https://service` từ bên trong app container có thể tạo TLS end-to-end ứng dụng **ngoài** mesh mTLS, dẫn tới double TLS hoặc sai scheme nếu backend chỉ HTTP. Cần biết **TLS layer nào** bị lỗi, không chỉ nói “TLS trên mesh”.

### 17.4. Quay lại hai điểm packet capture khi cần

```text
Client App -> Client Sidecar -> Node/CNI -> Server Sidecar -> Server App
            ^                                         ^
          outbound                                   inbound
          capture                                    capture
```

Nếu request qua external gateway hoặc ambient waypoint, sơ đồ khác. Captures giữa sidecars nhìn thấy mTLS ciphertext, còn app↔sidecar loopback có thể là plaintext. Ghi netns/interface, source/dest IP sau NAT, time window và privacy. Không tắt mTLS để “lấy HTTP plaintext” khi chưa có approval.

### 17.5. Response flags và retries

Envoy access logs (tùy format) có thể ghi response flags, upstream transport failure reason, selected cluster/host, retry count và timings. Những trường này giúp phân biệt proxy-generated 503 với backend-generated 503. Không có schema dùng chung mọi mesh; log format phải được chủ hệ thống xác minh. Một retry có thể che lỗi ở upstream đầu tiên và làm request cuối cùng HTTP 200, nên **success rate** chưa phản ánh endpoint selection healthy.

## 18. Ambient mode, waypoint và mesh khác: không áp máy móc sidecar runbook

### 18.1. Istio ambient

Trong các triển khai Istio ambient, data plane có thể gồm **ztunnel** cho L4 và **waypoint** cho L7 khi có/được gắn phù hợp. Pod ứng dụng **không cần có Envoy sidecar** để là thành viên ambient mesh. Do đó:

- `kubectl -n shop get pod checkout-client-b -o yaml` không thấy container `istio-proxy` không chứng minh mesh bị disable.
- `istioctl proxy-status`/`proxy-config` dành cho sidecar/gateway Envoy có thể **không cho cùng góc nhìn** với ztunnel datapath.
- L4 tunnel/mTLS và L7 waypoint route/policy có thể ở các proxies/agents khác nhau.
- Phải xác minh workload enrollment, waypoint binding, ztunnel/waypoint status và metrics bằng **công cụ phù hợp phiên bản đang chạy**.

Trình tự vẫn là **control-plane desired state → configuration delivery to responsible data plane → applied policy/routes → packet/request outcome**, nhưng **proxy identity và dữ liệu phải đọc khác**.

### 18.2. Istio ingress/egress gateway là Envoy nhưng không phải cùng proxy với workload

Một traffic qua ingress gateway có thể nhận RDS tại gateway, rồi thêm sidecar/ztunnel ở backend. RDS SYNCED trên workload sidecar không chứng minh ingress gateway đã có route mới. Chọn **proxy xử lý hop đang lỗi**; so route/cluster/endpoint ở đó, không so bất kỳ Envoy nào dễ truy cập.

### 18.3. Linkerd và các mesh khác

Linkerd proxy/control-plane mechanisms không ánh xạ trực tiếp mọi cột LDS/RDS/CDS/EDS từ Istio Envoy; Consul/managed meshes cũng có cấu trúc khác. Không dùng tên lệnh Istio để định nghĩa “mesh healthy” trong sản phẩm khác. Quy trình khái quát:

- Control-plane/identity/discovery health theo vendor.
- Dataplane proxy process/config version và connectivity.
- Service/backend endpoint view đang active.
- mTLS/identity/cert rotation state.
- Request-level logs/metrics và network path thực.

### 18.4. Khung kết luận trung lập công nghệ

> “Nhóm proxy nhận cấu hình V lúc T; nhóm proxy B vẫn giữ V-1 vì stream update không hoàn tất; request cũ còn thành công nhưng endpoint/policy mới chưa hoạt động.”

Câu đó có giá trị hơn “Istio lỗi” và có thể áp cho các meshes có control/data separation khác, miễn có bằng chứng.

## 19. Logs và metrics: ghép bốn mốc trên một timeline

### 19.1. Timeline tối thiểu phải có

```text
09:10:00  Kubernetes route resource generation=42 đã cập nhật
09:10:02  Istiod rev-A quan sát/config recompute cho generation mới
09:10:03  xDS push RDS version=R100 tới proxy A
09:10:03  Proxy A ACK R100; active route có checkout-v2 weight=10
09:10:04  Proxy B mất stream, không ACK R100
09:10:09  Proxy B vẫn active R99, request ID 9fa chọn checkout-v1
09:10:10  Proxy A request ID 9fb dùng route mới và selected v2
```

Đây là **timeline giả định**. Trong hệ thống thật, generation Kubernetes và xDS version có thể không hiển thị cùng nhau; cần link qua resource names, controller logs và active state. Nếu không có căn cứ nối hai mốc, ghi “chưa chứng minh update này tương ứng version nào” thay vì gán bằng đoán.

### 19.2. CP logs vs proxy logs

| Nguồn | Tìm gì | Giới hạn |
|---|---|---|
| Kubernetes API/events | Resource update/generation, Pod/EndpointSlice changes | Không cho biết Envoy ACK |
| Control plane logs | Watch/reconcile, push send, stream errors, NACK details | CP không tự thấy mọi request |
| Control plane metrics | Connected proxies, push lag/queue/errors by revision | Aggregate có thể che lỗi một proxy |
| Proxy sync/config | ACK state và active listener/route/cluster/endpoints | Không chứng minh app success |
| Proxy access/error logs | Matched route/upstream, flags, TLS errors/latency | Có thể sampled/disabled, format riêng |
| Backend logs/metrics | Received request IDs, latency, HTTP/gRPC status | Có thể không nhận request bị chặn trước |
| Packet/flow logs | SYN/SYN-ACK, TLS leg, path, NAT, return flow | Không tự map object-level policy nếu thiếu logs |

### 19.3. Cách tránh suy từ “không có log”

Không có Istiod push log có thể là logging level chưa bật, CP instance khác xử lý, event chưa vào scope hoặc không có update cần gửi. Không có proxy access log có thể do TLS fail trước HTTP, sampling hoặc request đi proxy khác. Không có NACK có thể do **chưa từng có response mới**, không phải proxy chắc đã ACK. Ghi coverage và cửa sổ thời gian của từng nguồn.

### 19.4. Chú ý thông tin nhạy cảm

Envoy `config_dump` có thể chứa cluster domains, cert/secret metadata, route matches và nội bộ mạng; proxy logs có thể chứa tokens/headers; Kubernetes Pod YAML có thể lộ env vars và identity. Không in full Secret, key, bootstrap hoặc packet payload lên ticket. Ưu tiên **resource name/type/version, timestamp, status, endpoint IP đã được phép và request ID**, dùng công cụ/ACL theo security policy.

## 20. Runbook 15 bước: xác định lỗi CP hay data plane giữ config cũ

### Bước 1 — Xác định một thay đổi cụ thể

Mô tả route/policy/endpoint/identity mới được kỳ vọng, version/generation, time window, nhóm workloads và hành vi mới cần quan sát. Tránh “mesh chưa cập nhật” mơ hồ.

### Bước 2 — Xác định hiện tượng thật ở request

Từ app logs/trace: DNS, TCP, TLS, HTTP/gRPC, response flags và selected backend. Ghi ít nhất một **request cũ thành công** và một **request mới không đúng kỳ vọng** nếu có.

### Bước 3 — Đọc mesh mode và proxy path

Sidecar, gateway, ambient ztunnel/waypoint hay mesh khác? Chọn đúng proxy xử lý flow và cluster/namespace/revision.

### Bước 4 — Snapshot desired state

Đọc Kubernetes Service/EndpointSlice/VirtualService/DestinationRule/AuthorizationPolicy/PeerAuthentication hoặc API tương đương; ghi generation, namespace, selectors/hosts và nguồn quản lý. Không tự ghi lại object.

### Bước 5 — Xác minh control-plane instance đúng revision

Đọc Pod/Deployment readiness, restarts, resource pressure, service endpoints, controller logs và watch/push health của **revision thực phục vụ proxy**.

### Bước 6 — Quan sát per-proxy sync status

`istioctl proxy-status` và status type LDS/RDS/CDS/EDS; đánh dấu SYNCED/STALE/NOT SENT cùng proxy ID/revision. Không suy “STALE” nghĩa toàn Istiod down.

### Bước 7 — Kiểm đường xDS nếu proxy không sync

Proxy/agent→control plane DNS/IP/TCP/TLS/gRPC stream; connection resets, auth/CA errors, firewall/CNI/network policy, xDS instance. Không lấy application TCP 200 làm phép thử xDS.

### Bước 8 — Tìm ACK/NACK hoặc vì sao không có push

Đọc CP/proxy logs theo resource type/name/version/nonce/timestamp. NACK cần error detail; không có push cần xem scope/discovery watches; ACK chưa đủ cho traffic outcome.

### Bước 9 — So active LDS/RDS/CDS của proxy

`istioctl proxy-config listeners/routes/clusters` đúng Pod/namespace. So với desired host/path/weight/subset và **proxy thực** nhận request. Không dùng config của một proxy SYNCED khác làm đại diện.

### Bước 10 — So EDS với EndpointSlice/Pods

Cùng cluster/service/subset, so IP:port/ready/locality/health. Nếu endpoint stale, xác định khi nào EndpointSlice thay và CP có push/ACK EDS không.

### Bước 11 — Kiểm certificate/SDS/mTLS riêng

Đọc cert metadata/expiry, agent/CA/mesh identity, TLS leg, errors. Không suy LDS/RDS sync nghĩa TLS keys vẫn hợp lệ; không in private key.

### Bước 12 — Kiểm backend/network path

Nếu active config đúng, kiểm app listener, network policy/CNI, NAT/return route, upstream TLS/HTTP/gRPC và proxy errors. Chỉ dùng packet capture theo phạm vi được duyệt.

### Bước 13 — Thử đối chứng ít thay đổi nhất

Read-only đối chiếu proxy A vs B, old route vs new route, before/after **change đã có**, endpoint A vs B. Không tự tạo route test hoặc restart all pods để ép sync trong incident.

### Bước 14 — Viết giả thuyết có thể bác bỏ

Ví dụ: “Proxy B không nhận RDS V mới vì xDS stream ngắt; active route vẫn V-1.” Dự đoán: CP có push V nhưng B không ACK, B dump V-1, request qua B chọn v1, proxy A ACK V và route mới. Nếu B ACK V và active route mới, phải tìm lý do khác.

### Bước 15 — Sửa qua owner và đo lại end-to-end

Tùy bằng chứng, owner có thể sửa control plane availability, xDS network/auth, invalid config, revision assignment, endpoint discovery, SDS/CA hoặc backend policy. Mọi thay đổi cần approval, blast radius, rollback và kiểm **config propagation + request outcome + negative security tests**, không chỉ Pod Ready.

## 21. Mười tình huống thực hành có bằng chứng và phản chứng

### Tình huống A — Istiod mất availability, request cũ vẫn 200

**Triệu chứng:** Một cluster Istio sidecar đang có lỗi ở control-plane revision `rev-a`. Trong 20 phút, controller pods của revision này không Ready; nhiều sidecars đã chạy trước đó vẫn báo HTTP 200 cho `checkout-v1`. Một VirtualService mới tăng weight `v2` lên 10% không được thấy ở nhiều client proxies.

**Giả thuyết:** Proxy cũ tiếp tục dùng LKG RDS/CDS/EDS trong bộ nhớ. Mọi client có active routes/endpoints còn hợp lệ vẫn gửi được, nhưng update mới không tới qua xDS. Workloads mới có thể chờ dynamic config/bootstrap và không ready.

**Bằng chứng cần:**

- Kubernetes time window của CP outage đúng revision, pods/restarts/serving endpoints.
- `istioctl proxy-status` cho nhóm proxy thuộc revision đó, kết nối stream/last push.
- Active RDS của một proxy còn weight cũ; proxy khác có/không update.
- Access logs và backend request IDs chứng minh traffic cũ tới `v1`.
- EndpointSlice và certificates còn hợp lệ trong window.

**Phản chứng:** Nếu proxies đã ACK RDS mới và active route weight đúng mà metric vẫn 100% v1, cần kiểm sticky connections/hash, scope hoặc route match. Nếu CP instance khác vẫn phục vụ revision và xDS chưa lỗi, không thể gọi outage toàn CP chỉ từ một Pod restart.

**Không làm:** Tắt toàn bộ Istiod hoặc restart mọi sidecars để “chứng minh CP lỗi”.

### Tình huống B — Control plane khỏe, chỉ một node không kết nối được xDS

**Triệu chứng:** 98% proxies `SYNCED`. Năm proxies trên node `worker-b` cùng `STALE`, dù istiod replicas Ready và push latency toàn cụm bình thường.

**Giả thuyết:** NetworkPolicy/CNI/routing/DNS/TLS từ node `worker-b` hoặc agents tới control-plane endpoint bị lỗi; không phải toàn control plane down.

**Bằng chứng cần:**

- Phân nhóm proxies theo node, namespace, revision và Istiod instance.
- Proxy/agent logs có stream disconnect/TCP timeout/TLS alert đúng thời điểm.
- Control-plane logs không thấy ACK từ nhóm proxies đó.
- Read-only network/flow observability giữa node và CP; access không vượt RBAC.
- Active config ở 1–2 proxies vẫn route cũ.

**Phản chứng:** Nếu các proxies trên node khác dùng cùng revision cũng stale và CP reports widespread push failures, sự cố có thể rộng hơn node B. Nếu proxy B ACK route mới, node CNI vấn đề xDS không giải thích route stale.

**Hướng owner:** Platform/network team phối hợp control-plane team, không mở toàn bộ NetworkPolicy theo phỏng đoán.

### Tình huống C — xDS NACK một resource, route cũ tiếp tục chạy

**Triệu chứng:** Kubernetes VirtualService đã cập nhật; `istiod` hoạt động, xDS stream active. Proxy `checkout-client-b` trả đường cũ. CP logs chứa NACK cho RDS response với error liên quan filter/resource không hợp lệ.

**Giả thuyết:** Envoy từ chối update, giữ cấu hình RDS đã được chấp nhận trước đó.

**Bằng chứng cần:**

```bash
istioctl proxy-status
istioctl proxy-config routes checkout-client-b -n shop
istioctl proxy-config clusters checkout-client-b -n shop
```

Đối chiếu NACK detail, version/nonce, resources và active route. Kiểm Istio proxy version, policy config/feature được sinh và controller events.

**Phản chứng:** Nếu không có response mới gửi cho proxy, không thể gọi là NACK vì proxy chưa thấy update. Nếu RDS đã cập nhật nhưng EDS stale, điều tra endpoint discovery thay vì RDS validation.

**Hướng owner:** Sửa nguồn config/extension tương thích qua change process, không “restart để Envoy nhận đại”.

### Tình huống D — CP và proxy SYNCED, nhưng route không thuộc scope

**Triệu chứng:** Một VirtualService mới chỉ khai báo `hosts: [checkout.shop.svc.cluster.local]` và `gateways: [edge-public]`. Người dùng mong route đó áp cho egress sidecar của `frontend`. `istioctl proxy-status` của frontend toàn SYNCED nhưng RDS không có route.

**Giả thuyết:** Policy scope/gateway/export visibility khiến control plane **không gửi route đó cho proxy frontend**, không phải xDS broken.

**Bằng chứng cần:** VirtualService hosts/gateways, namespace visibility/`exportTo`, Sidecar scoping, destination host thực, proxy role và active RDS. Kiểm controller documentation/version về scope trước khi gọi đây là lỗi.

**Phản chứng:** Nếu route target thực được subscribe/nhận và active ở frontend, việc route không được áp có thể do Host/path precedence/traffic path, không phải scope omission.

**Hướng owner:** Mesh routing owner điều chỉnh thiết kế nếu đúng yêu cầu; tránh thêm wildcard `*` gây rò tuyến.

### Tình huống E — EDS stale sau Pod rollover, RDS vẫn SYNCED

**Triệu chứng:** Sau rolling update, Service endpoints chuyển từ `10.42.1.10` sang `10.42.2.30`. Proxy A đã nhận EDS mới; proxy B còn endpoint `10.42.1.10`. Proxy B thỉnh thoảng báo upstream connect timeout, nhưng RDS SYNCED.

**Giả thuyết:** EDS không cập nhật tại proxy B, chọn Pod đã terminate.

**Bằng chứng cần:**

```bash
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout -o yaml
istioctl proxy-config endpoints checkout-client-b -n shop
istioctl proxy-status
```

So cluster/subset, IP:port, health/locality, timestamps, CP push/ACK for EDS và access logs selected upstream. Cùng lúc kiểm việc 10.42.1.10 thực đã terminate.

**Phản chứng:** Nếu active EDS đã có chỉ endpoints mới nhưng gateway 503, xem outlier/health/circuit breaker/backend app, không đổ lỗi EDS stale.

**Hướng owner:** Khôi phục discovery/update path hoặc sửa nguyên nhân stale, không tự đổi Service ClusterIP.

### Tình huống F — Istiod Ready nhưng informer/cache không nhận update

**Triệu chứng:** `istiod` Ready, proxies có xDS stream; Kubernetes EndpointSlice vừa thay nhưng control plane không ghi nhận push endpoint tương ứng. Một số Envoy vẫn giữ EDS cũ.

**Giả thuyết:** CP Kubernetes watch/informer/cache lag hoặc logic discovery không tính resource mới; trạng thái process và gRPC streams trông khỏe nhưng **nguồn điều khiển chưa tiến lên**.

**Bằng chứng cần:** Kubernetes resourceVersion/generation/timestamps (không coi resourceVersion là số đếm thời gian), CP controller logs/resync metrics, EDS push logs, active proxy endpoints. Cần phân biệt EndpointSlice not-ready hợp lệ với bị bỏ sót.

**Phản chứng:** Nếu CP đã push EDS phiên bản mới và nhận NACK từ proxy B, lỗi đã chuyển sang per-proxy validation/delivery; không còn là watch lag.

**Hướng owner:** Control-plane/discovery owner điều tra watches/queue/permissions/version, không restart ngẫu nhiên toàn hệ thống.

### Tình huống G — Outage kéo dài rồi mTLS fail do chứng chỉ

**Triệu chứng:** Nhiều Envoys tiếp tục gửi request thành công nhiều giờ sau CP outage. Sau đó service-to-service TLS handshake bắt đầu fail, nhưng active RDS và EDS vẫn giống trước.

**Giả thuyết:** Agent/SDS/CA không thể rotate workload certificate hoặc trust bundle, dẫn đến cert expired/trust mismatch. Không chắc CP outage là nguyên nhân trực tiếp nếu CA external vẫn available.

**Bằng chứng cần:** Cert metadata expiry/NotBefore/NotAfter của client/server workloads, clock/timezone, agent rotation logs, SDS secret state, peer TLS errors, CA/issuer availability, xDS/RDS/EDS timestamps.

**Phản chứng:** Nếu certificate còn hợp lệ, được peer tin, mTLS handshake OK và lỗi là HTTP 403 từ AuthorizationPolicy, không quy certificate expiry.

**Hướng owner:** Mesh identity/PKI owner xử lý rotation/trust path theo quy trình; không tắt mTLS hoặc in private keys.

### Tình huống H — Hai control-plane revisions tạo nhóm proxy hành vi khác

**Triệu chứng:** Proxy A dùng `rev-old` và route canary cũ; Proxy B dùng `rev-new` nhận route mới. Namespace label đã đổi sang `rev-new` từ hôm trước nhưng vài Pods chưa được recreate; chỉ nhóm cũ lỗi.

**Giả thuyết:** Proxy injection/control-plane revision assignment khác giữa workloads. CP `rev-old` bị trục trặc hoặc logic config khác, không phải một xDS stream chung cho toàn mesh.

**Bằng chứng cần:** Pod containers/annotations/labels, proxy version, control-plane instance/revision từ sync status, logs đúng revision, active route/endpoint từng Pod và change timeline.

**Phản chứng:** Nếu cả hai Pods thuộc cùng revision, cùng active config và cùng request path, sự khác biệt có thể do backend affinity/sidecar policy hoặc app version, không phải revision.

**Hướng owner:** Mesh platform owner rà rollout revisions; không restart tất cả Pods làm mất khả năng so sánh.

### Tình huống I — xDS SYNCED nhưng backend TLS hoặc CNI fail

**Triệu chứng:** Tất cả LDS/RDS/CDS/EDS SYNCED, Envoy active route và endpoints đúng. Client nhận HTTP 503. Proxy access/error logs ghi upstream TLS alert hoặc TCP timeout.

**Giả thuyết:** Config propagation ổn nhưng **data path** từ proxy đến upstream lỗi: mTLS peer identity, listener, NetworkPolicy/CNI, route/NAT hoặc backend readiness.

**Bằng chứng cần:** Selected endpoint IP:port, TCP handshake/return path, upstream TLS error reason/SNI, cert metadata, policy observability, application logs. Kiểm chính request ID/flow.

**Phản chứng:** Nếu active RDS vẫn route sai và proxy chưa ACK config mới, trạng thái “tất cả SYNCED” có thể đã quan sát nhầm proxy/time scope; phải đo lại đúng proxy trước.

**Hướng owner:** Backend/service networking/PKI owner sửa lỗi đúng tầng; không scale Istiod vì một 503.

### Tình huống J — Ambient ztunnel không có sidecar để chạy proxy-config

**Triệu chứng:** Ứng dụng trong namespace ambient không có container `istio-proxy`, nên `istioctl proxy-config routes <app-pod>` báo không lấy được Envoy config. Một route L7 mới chưa có hiệu lực.

**Giả thuyết:** Workload đi qua **ztunnel/waypoint** chứ không có sidecar; đang kiểm sai dataplane. Có thể waypoint chưa được attach hoặc chưa nhận cấu hình L7, trong khi ztunnel L4/mTLS vẫn khỏe.

**Bằng chứng cần:** Ambient enrollment/labels, waypoint binding/resource, ztunnel/waypoint availability và config/telemetry theo version, flow logs tại waypoint, request ID/route. Kiểm công cụ phù hợp implementation.

**Phản chứng:** Nếu workload thực có sidecar hoặc L7 traffic được gateway khác terminate, ambient waypoint không phải dataplane phụ trách flow này.

**Hướng owner:** Chuyển chẩn đoán sang correct ambient component; không inject sidecar mới vào production chỉ để lệnh Istioctl cũ chạy.

## 22. Bảng quyết định nhanh để tránh nhầm lẫn

| Quan sát | Cần suy ở mức nào | Phép kiểm phân biệt |
|---|---|---|
| Istiod Pod NotReady | Một CP instance bị ảnh hưởng | Replicas/revisions khác, xDS streams per proxy |
| Istiod Ready | Process khỏe ở probe hiện tại | Watch/queue/push/NACK/connected clients |
| Old request HTTP 200 khi CP down | Có data path/config hiện hữu hoạt động | New route/new proxy/EDS update và cert expiry |
| Proxy `STALE` | Có bất đồng bộ ở type được quan sát | Active config và CP stream/ACK/NACK |
| Proxy `NOT SENT` | Có thể không subscription/config type đó | Expected resource scope/dependencies |
| Proxy `SYNCED` | xDS state theo tool đã đồng bộ | Active match/upstream/HTTP outcome |
| CP log `sent RDS V` | Có response được gửi | ACK/NACK, active RDS, request route |
| CP log `NACK RDS` | Resource response bị từ chối | Lỗi cụ thể và last active RDS |
| Kubernetes VirtualService mới | Desired state đã cập nhật | Controller observation, generated xDS, active proxy |
| EndpointSlice chứa Pod mới | Discovery nguồn đã thấy endpoint | Envoy EDS đúng cluster/subset và readiness |
| EDS còn Pod IP cũ | Proxy endpoint view chưa thay tương ứng | CP push/ACK EDS, scope, Pod lifecycle |
| Active RDS mới, traffic vẫn v1 | Có thể match sai/sticky/retries | Access logs matched route/upstream per request |
| SDS cert expired | Nguy cơ TLS data fail | Agent/CA rotation, peer TLS logs và trust bundle |
| xDS stream timeout | Proxy không nhận control update qua path đó | DNS/TCP/TLS/gRPC, CP instance/revision |
| HTTP 503 với SYNCED | Data path/backend/security có thể lỗi | Selected upstream, backend logs, CNI/mTLS |
| Pod không có `istio-proxy` | Có thể ambient hoặc không injected | Mesh enrollment, ztunnel/waypoint |
| Restart proxy “chữa” lỗi | State đã đổi sau restart | Chưa xác nhận root cause; capture before/after |
| Không thấy access log | Có thể logging disabled/traffic ở proxy khác | Request ID, TLS/TCP path, sampling |

## 23. Lab tư duy và phép kiểm chứng an toàn

Bài không yêu cầu tạo sự cố production. Dưới đây là **thí nghiệm thiết kế**, chỉ triển khai trong môi trường thử nghiệm được chủ sở hữu cho phép.

### 23.1. Thí nghiệm 1 — Control plane outage nhưng traffic cũ còn chạy

**Thiết lập lab (cần phê duyệt nếu thực hiện):** Có ít nhất hai proxies đã nhận route V1 và endpoint đang sống; controller có khả năng tạo route V2. Mô phỏng CP network outage trong môi trường cô lập và có rollback.

**Điều phải quan sát:**

- Trước outage: CP connected, active RDS/CDS/EDS V1, requests V1 OK.
- Trong outage: proxy xDS disconnected nhưng V1 requests **có thể** OK.
- Đã có update V2 ở source: proxy không có V2 active nếu chưa nhận/ACK.
- Proxy restart trong outage: có thể không bootstrap đủ dynamic config.
- Sau khôi phục: kiểm CP push, ACK, active RDS V2, request match thực.

**Điều chưa được chứng minh chỉ bằng một run:** Không thể khái quát mọi mesh/version/sidecars luôn duy trì LKG như vậy. Cert expiry, endpoint lifecycle, runtime dependencies và network path còn ảnh hưởng.

### 23.2. Thí nghiệm 2 — NACK vs disconnected

Tạo hai nhóm **trong lab**:

- Nhóm A: proxy mất stream xDS, không nhận config mới.
- Nhóm B: stream vẫn sống, CP gửi config bị proxy NACK.

**Dự đoán:** Cả hai có thể giữ route cũ và HTTP 200, nhưng log/metrics khác: A không có ACK mới do stream lỗi; B có **NACK với error detail**. Khi sửa config hợp lệ, B có thể nhận/ACK mà không cần giải quyết network connectivity như A.

**Không nên làm trên production:** Tự gửi invalid xDS hoặc block CP ports qua firewall để “so sánh”.

### 23.3. Thí nghiệm 3 — EDS stale vs backend app lỗi

Trong lab, so hai trường hợp:

- **EDS stale:** proxy vẫn chọn IP Pod đã terminate, không thấy endpoint mới.
- **EDS active/đúng:** proxy chọn Pod mới nhưng app trả 500 hoặc mTLS fail.

**Dự đoán:** Cả hai có thể làm dashboard hiện 5xx, nhưng **selected upstream host, EDS dump và app logs** khác nhau. Điều đó buộc người điều tra dựa vào gói tin/log thay vì “503 = Istiod”.

### 23.4. Negative controls

Một thay đổi canary hoặc security policy được phê duyệt nên có:

1. Test route cũ vẫn hoạt động khi cần tương thích.
2. Test route mới thực sự match ở nhóm proxy target.
3. Test identity không được phép **vẫn bị deny**.
4. Test backend không ready không được chọn theo policy.
5. Test proxy mới/restarted trong change window nếu rollout yêu cầu.
6. Test sau control-plane failover/reconnect và expiry window nếu có kế hoạch.

Tránh dùng production user data hoặc tài khoản thật để tạo security negative tests.

## 24. Mẫu báo cáo incident phân biệt control và data plane

Dữ liệu dưới đây **chỉ minh họa**, không phải một sự cố đã quan sát:

```text
INCIDENT ID           : MESH-CP-LKG-DEMO-008
Module/service        : NETWORK_TROUBLESHOOTING / shop-checkout
Time window           : 2026-12-08 09:10–09:35 ICT (UTC+07)
Kubernetes cluster    : prod-east (minh họa), namespace shop
Mesh mode             : Istio sidecar, Envoy; revision rev-a
Change desired        : Route checkout-v2 weight 0% -> 10%
Desired resource      : VirtualService shop/checkout-route
Kubernetes generation : 42 (minh họa)
Control-plane owner   : Istiod rev-a, two replicas (minh họa)
Istiod health         : Một replica restart, replica khác serving
Watch/push evidence   : Có RDS push tới proxy A, proxy B chưa ACK
Proxy A               : checkout-client-a, xDS RDS SYNCED
Proxy A active        : v1=90%, v2=10% route
Proxy B               : checkout-client-b, RDS STALE
Proxy B active        : v1=100% route (previous known-good)
Proxy B xDS stream    : Disconnect tại 09:10:03 (nếu log xác minh)
Proxy B NACK          : Không thấy; logging coverage cần ghi
Cluster endpoints     : v1/v2 EndpointSlices ready theo subset
TLS/SDS state         : Workload cert còn hợp lệ; renewal chưa kiểm đầy đủ
Traffic evidence      : Req ID abc1 qua proxy A -> v2
Traffic evidence      : Req ID abc2 qua proxy B -> v1
Client outcome        : Cả hai 200, nhưng canary rollout sai tỷ lệ
Observed              : Per-proxy active config khác nhau tại cùng thời điểm
Inferred              : Proxy B không nhận RDS mới do xDS delivery issue
Unknown               : TCP/TLS/CP-side nguyên nhân mất stream B
Next discriminator    : CP instance logs, proxy B xDS errors, network path
Not performed         : Không restart proxies, Istiod, sửa routes/policies
Proposed owner        : Mesh control-plane + node/network team
Post-fix checks       : ACK mới, active route đúng, canary sampling + denies
Security notes        : Không xuất raw secrets, Envoy config dump, tokens
```

### 24.1. Ba mức kết luận có thể bảo vệ

| Mức | Ví dụ | Không được suy |
|---|---|---|
| **Observed** | “Proxy B active RDS vẫn 100% v1; Proxy A có 90/10; đúng timestamp/version.” | “Istiod global down” |
| **Inferred** | “RDS propagation/acceptance khác giữa proxies; xDS delivery cần kiểm.” | “NetworkPolicy chắc chắn chặn xDS” |
| **Confirmed** | “Proxy B mất TCP/TLS xDS tới CP endpoint tại đúng time, CP có push không được ACK, active config B vẫn V-1 và fix network được kiểm chứng.” | “Cấu hình cũ không thể tiếp tục chạy” |

### 24.2. Checklist bàn giao cho Prime/owner khi thực tế có incident

```text
[ ] Thay đổi nào kỳ vọng? Resource namespace/name, generation/time
[ ] Proxy thật phục vụ request (Pod/Node/revision/mode)
[ ] CP instances đúng revision, process/readiness/watch/push health
[ ] xDS transport DNS/TCP/TLS/gRPC và instance kết nối của proxy
[ ] Sync status LDS/RDS/CDS/EDS và expected subscriptions
[ ] Response sent/ACK/NACK + error detail/nonce/version nếu có
[ ] Active LDS/RDS/CDS/EDS khác desired state ở đâu?
[ ] Kubernetes Service/EndpointSlice readiness, cluster/subset mapping
[ ] SDS/workload cert metadata, expiry/rotation/CA trust và mTLS leg
[ ] Request ID, upstream host/cluster, response flags, HTTP/gRPC status
[ ] Evidence per proxy/revision/time window, clock sync
[ ] CNI/NetworkPolicy, backend TCP listener, return path nếu phù hợp
[ ] Observed/Inferred/Unknown và phép kiểm bác bỏ tiếp theo
[ ] Owner/change approval/rollback, verification + negative controls
[ ] Log/PCAP/config dump privacy và retention
```

## 25. Những sai lầm điều tra thường gặp

- **“Istiod down nghĩa mọi HTTP request down ngay.”** Envoy đang chạy có thể giữ LKG.
- **“HTTP 200 nghĩa control plane khỏe.”** Request có thể dùng route cũ đã active.
- **“Istiod Pod Running nghĩa xDS cho mọi proxy OK.”** Cần watches, streams, pushes, ACKs.
- **“Một replica restart là outage toàn CP.”** Có thể nhiều replicas/revisions.
- **“STALE nghĩa chắc control plane down.”** Có thể NACK, scope, stream của riêng proxy hoặc stale metrics.
- **“NOT SENT luôn là lỗi.”** Có thể không cần resource/subscription đó.
- **“SYNCED chứng minh backend healthy.”** Route vẫn có thể chọn endpoint lỗi.
- **“RDS SYNCED nghĩa EDS cũng SYNCED.”** Resource types cập nhật khác lúc.
- **“EDS stale nghĩa Pod không Ready.”** Proxy cache và Kubernetes readiness là hai sources khác nhau.
- **“EndpointSlice đã update thì mọi proxy đã update.”** Cần EDS push/ACK và active endpoints.
- **“NACK là CP không gửi config.”** NACK thường là proxy đã thấy một response và từ chối.
- **“Không có NACK nghĩa config đã ACK.”** Có thể không có push hoặc log bị disable.
- **“ACK nghĩa request match route.”** ACK chỉ chấp nhận resource, không chứng minh traffic.
- **“xDS version = Kubernetes generation.”** Khác hệ đánh số/semantics.
- **“Nonce là timestamp.”** Là định danh tương quan request/response theo giao thức.
- **“Tất cả resources cùng một version đồng bộ.”** Delta/SotW xDS và resource types khác nhau.
- **“Control plane Ready là watch/API discovery luôn mới.”** Cache/queue lag còn khả thi.
- **“Một VirtualService tồn tại nghĩa mọi sidecar sẽ nhận.”** Host/gateway/exportTo/scope có thể khác.
- **“Namespace label đổi revision là Pod cũ đã đổi.”** Cần xem proxy injection/restart thực.
- **“Một gateway route dump đại diện mọi proxies.”** Mỗi proxy có listeners/roles/scopes khác.
- **“Cấu hình dynamic chắc persist qua Envoy restart.”** LKG in-memory không đảm bảo bền vững.
- **“Một long-lived gRPC stream phản ánh route update mới.”** Stream có state/pooling/affinity riêng.
- **“Canary 10% nghĩa cứ 10 requests sẽ có một request v2.”** Cần sampling, routing policy và retries.
- **“Config mới ACK nhưng dashboard v1 tức xDS lỗi.”** Có thể route không match, sticky/hash, metric lag.
- **“Routing rule mới áp ngay cả security denial.”** Nếu proxy stale, enforcement thay đổi có thể chưa tới.
- **“SDS luôn cùng stream với RDS.”** Secret/cert distribution tùy implementation.
- **“CP outage làm cert expire sau N giờ cố định.”** TTL/rotation/CA khác theo mesh.
- **“xDS SYNCED nghĩa mTLS cert còn hạn.”** Cần SDS/CA/peer trust metadata.
- **“mTLS của mesh giống HTTPS ứng dụng.”** Có thể là TLS giữa sidecars, app HTTP nội bộ.
- **“TCP timeout do backend chắc là CP.”** CNI/NetworkPolicy/NAT/return path có thể lỗi.
- **“503 luôn có nghĩa không có healthy endpoints.”** App/gateway có thể tự trả 503.
- **“HTTP 200 nghĩa gRPC thành công.”** Cần `grpc-status` trailers.
- **“Không có istio-proxy nghĩa mesh không hoạt động.”** Ambient ztunnel/waypoint có thể phục vụ.
- **“istioctl proxy-config dùng cho mọi mesh.”** Istio sidecar/gateway khác Linkerd/ambient.
- **“Envoy admin port có thể mở cho mọi người để debug.”** Có thể tiết lộ secret/config và điều khiển proxy.
- **“Bật logging level/change scope là lệnh đọc.”** Đó là thay trạng thái, có overhead.
- **“kubectl logs/Pod YAML không có dữ liệu nhạy cảm.”** Có thể chứa identity/env/tokens.
- **“Restart mọi sidecars để làm mới route là kiểm tra vô hại.”** Có thể mất kết nối, phá hiện trường.
- **“Scale Istiod giải quyết mọi stale.”** NACK, scope, stale EDS hoặc cert issues cần xử lý riêng.
- **“Chỉnh nhiều config một lúc giúp xác định nguyên nhân nhanh.”** Mất khả năng quy nguyên nhân.
- **“Đo một proxy rồi khái quát toàn cluster.”** Cần phân vùng theo revisions/nodes/cohorts.

## 26. Bài tập tự đánh giá có đáp án

### Bài tập 1 — CP down nhưng HTTP 200

`istiod` của revision A mất kết nối xDS trong vài phút; Envoy đã chạy từ trước vẫn trả 200 cho route v1. Có mâu thuẫn không?

**Đáp án:** Không. Proxy có thể xử lý request bằng last-known-good listeners/routes/clusters/endpoints đã nhận. Kiểm proxy process còn sống, backend còn reachable/cert hợp lệ và khả năng nhận **cấu hình mới**; không dùng HTTP 200 làm bằng chứng CP khỏe.

### Bài tập 2 — LKG sau restart

Một Envoy có config động V10 trong RAM. Control plane down, Pod Envoy bị restart. Có thể chắc proxy mới dùng V10 ngay không?

**Đáp án:** Không. Dynamic xDS state không mặc định được persist/recovered giống nhau qua restart. Bootstrap có thể thiếu LDS/RDS/CDS/EDS và cần control plane để sync; kiểm startup logs/readiness/version và deployment architecture.

### Bài tập 3 — RDS là gì?

Thay VirtualService route weight từ v1=100% sang v1=90%/v2=10%. xDS type nào thường liên quan trực tiếp route selection?

**Đáp án:** **RDS** cho route configuration; có thể cần **CDS/EDS** cho cluster/endpoints mới. Không suy một type SYNCED chứng minh toàn bộ request path đã cập nhật.

### Bài tập 4 — EDS là gì?

EndpointSlice đã thay Pod IP `10.42.1.10` thành `10.42.2.30` nhưng Envoy vẫn chọn IP cũ. Type cần kiểm trước?

**Đáp án:** **EDS** của cluster tương ứng, so EndpointSlice/subset labels, proxy-config endpoints, push/ACK/NACK và selected upstream host. Nếu cluster dùng DNS/static discovery thay vì EDS, phải đổi phương pháp.

### Bài tập 5 — ACK vs NACK

Istiod đã gửi RDS V15; Envoy NACK V15 và còn active V14. Điều đó có chứng minh CP down không?

**Đáp án:** Không. CP đã có thể gửi response; Envoy từ chối do lỗi ở resource/compatibility. Cần error detail và chủ sở hữu config, không restart proxy ngay.

### Bài tập 6 — ACK có nghĩa HTTP OK?

Envoy ACK CDS mới. Có thể kết luận backend Service ready, TLS OK và HTTP success không?

**Đáp án:** Không. ACK chỉ chấp nhận cluster config; còn EDS endpoints, CNI, TCP listener, mTLS và application status phải đo riêng.

### Bài tập 7 — STALE vs NOT SENT

Một proxy hiện `NOT SENT` ở EDS, không có cluster nào dùng EDS. Có đủ cơ sở gọi lỗi không?

**Đáp án:** Không. Một loại discovery có thể không được subscribe cần thiết trong scope đó. Xác định expected cluster/discovery policy trước.

### Bài tập 8 — CP khỏe, 2 proxies stale

Đa số SYNCED, chỉ hai proxies trên node B STALE. Điều tra hướng nào?

**Đáp án:** Phân nhóm theo node/namespace/revision, proxy→CP network/TCP/TLS/xDS connection, agent logs và per-proxy active config; không kết luận outage toàn CP.

### Bài tập 9 — Istiod Ready nhưng không push

Kubernetes EndpointSlice cập nhật nhưng CP logs không có push mới; proxies vẫn giữ EDS cũ và xDS streams connected. Có thể là gì?

**Đáp án:** CP watch/cache/scope/reconcile lag hoặc thay đổi không thuộc expected subscribed resources; cần source timestamps/CP logs, không mặc định stream connected nghĩa update được gửi.

### Bài tập 10 — Version khác miền

VirtualService `metadata.generation=42` và RDS version là một hash `abc123`. Có thể so “42 lớn hơn hash” để quyết định mới/cũ không?

**Đáp án:** Không. Kubernetes generation và xDS version không dùng cùng trật tự hay ý nghĩa. Phải correlation qua resource names, CP push logs/ACK và active config.

### Bài tập 11 — Sai gateway scope

VirtualService chỉ áp `gateways: [public-ingress]`; một sidecar client SYNCED nhưng không có route đó. Có phải NACK?

**Đáp án:** Chưa. Sidecar có thể **không nằm trong scope** của resource. Kiểm hosts/gateways/exportTo/Sidecar config, proxy role và logs; NACK chỉ khi có response bị từ chối.

### Bài tập 12 — Revision mismatch

Namespace label đổi sang revision mới; workload cũ vẫn chạy Envoy version cũ. Có thể suy Pod đã được control plane mới quản lý không?

**Đáp án:** Không. Pod injection/revision assignment tồn tại từ lúc tạo Pod; cần xem Pod spec/labels/annotations/proxy-status, không đoán từ namespace label hiện tại.

### Bài tập 13 — SDS và chứng chỉ

RDS/EDS SYNCED, nhưng mTLS bắt đầu fail sau outage dài. Kiểm gì?

**Đáp án:** Workload cert expiry, trust bundle, agent/SDS/CA/issuer availability, peer TLS logs và clock. XDS route sync không chứng minh certificate còn hợp lệ.

### Bài tập 14 — Long-lived stream

Một gRPC stream đã mở từ trước config update vẫn tới v1, nhưng request mới tới v2. Có chắc xDS stale không?

**Đáp án:** Không. Stream/connection đã có state/selected upstream và pooling; phải phân biệt request mới, route match, retries và active config. Không ép kết luận từ một stream cũ.

### Bài tập 15 — EDS đúng, proxy 503

EndpointSlice/Envoy EDS đều mới; proxy chọn Pod đúng nhưng TCP SYN tới Pod không có SYN-ACK. Có thể trách CP không sync không?

**Đáp án:** Chưa có căn cứ. Kiểm Pod listener, CNI/NetworkPolicy, routing, firewall, mTLS/TCP path và return traffic. Config discovery đã được đối chiếu phù hợp.

### Bài tập 16 — HTTP 200 gRPC lỗi

HTTP/2 response status 200 nhưng gRPC trailer ghi `grpc-status=14`. Đó là success không?

**Đáp án:** Không. 14 = UNAVAILABLE ở gRPC. Điều tra route/protocol, server/backend và deadline; HTTP transport status không thay gRPC semantics.

### Bài tập 17 — Control plane replica restart

Một trong ba control plane Pods restart, các proxies khác vẫn SYNCED và phục vụ. Có đủ kết luận control plane toàn hệ thống down không?

**Đáp án:** Không. Cần mapping per-proxy tới CP instances/revision, còn serving replicas, stream reconnects, push lag và tỷ lệ impacted clients.

### Bài tập 18 — Ambient mode

Pod không có `istio-proxy` nhưng được gắn ambient mode; `istioctl proxy-config routes Pod` không hoạt động. Cần làm gì?

**Đáp án:** Xác định ztunnel/waypoint và điểm xử lý L4/L7; dùng telemetry/công cụ tương ứng implementation/version. Không gọi Pod “không có mesh” chỉ vì thiếu sidecar.

### Bài tập 19 — Restart làm hết lỗi

Một kỹ sư restart client Pod, lỗi route biến mất. Có thể gọi root cause là “cache hỏng” ngay không?

**Đáp án:** Không. Restart thay nhiều biến: Envoy bootstrap, connection pool, workload version, node placement, policy sync. Cần logs/config snapshots trước restart, so versions và path, tránh kết luận không có bằng chứng.

### Bài tập 20 — Kiểm security policy mới

Một AuthorizationPolicy mới deny identity X đã được lưu nhưng proxy B stale; identity X vẫn qua proxy B. Điều cần báo?

**Đáp án:** Có khả năng **security enforcement lag** tại proxy B, không chỉ availability issue. Báo security/mesh owner, kiểm active policy và synthetic negative tests được phê duyệt, mức độ ảnh hưởng và rollback. Không khai thác bằng dữ liệu/tokens người dùng thật.

### Bài tập 21 — Endpoint “ready” vẫn timeout

Kubernetes Pod Ready, EDS có IP/port, nhưng Envoy access log báo upstream connect timeout. Điểm kiểm tiếp theo?

**Đáp án:** Pod listener thực, node/CNI/NetworkPolicy/host firewall, mTLS/return route và proxy→Pod PCAP/log cùng flow; readiness/EDS không bảo đảm TCP connect.

### Bài tập 22 — Thông tin nhạy cảm

Bạn muốn gửi `/config_dump` và `istioctl proxy-config secret` nguyên bản lên ticket chia sẻ bên ngoài để nhờ hỗ trợ. Có nên không?

**Đáp án:** Không mặc định. Những outputs có thể chứa routing topology, identity, cert/secret metadata hoặc dữ liệu nhạy cảm. Trích xuất version/type/route name/endpoint stats tối thiểu, redaction và có approval theo chính sách.

## 27. Kết luận theo mô hình “bằng chứng có ranh giới”

Hãy đặt năm câu hỏi trước khi viết root cause:

1. **Source state:** Kubernetes/mesh policy mới đã được lưu và đúng phạm vi cho proxy đó chưa?
2. **Control plane:** Đúng instance/revision có quan sát change, tính push và phục vụ stream không?
3. **Delivery:** Proxy có nhận update, ACK hay NACK? Có stream TCP/TLS/gRPC đến đúng CP không?
4. **Active data plane:** Listener/route/cluster/endpoints/secret **đang active** có mới và đúng flow không?
5. **Request outcome:** Client/Envoy/backend log và packet path xác nhận TCP/TLS/HTTP/gRPC đã đi tới đâu?

```mermaid
flowchart TD
  A["Resource/policy thay đổi"] --> B{"CP đúng revision đã quan sát?"}
  B -->|Không| C["Kiểm Kubernetes watch, scope, reconcile"]
  B -->|Có| D{"Đã gửi update cho proxy?"}
  D -->|Không| E["Kiểm scope/subscription/push queue"]
  D -->|Có| F{"Proxy ACK hay NACK?"}
  F -->|NACK| G["Đọc rejection detail + LKG active"]
  F -->|Mất stream| H["Kiểm proxy→CP DNS/TCP/TLS/gRPC"]
  F -->|ACK| I{"Active config phù hợp?"}
  I -->|Không| J["So version/resource/đúng proxy"]
  I -->|Có| K{"Traffic đúng kết quả?"}
  K -->|Không| L["Kiểm route match, EDS, mTLS, CNI, backend"]
  K -->|Có| M["Đối chiếu propagation trên các proxies còn lại"]
```

Một **control plane unavailable** có thể để lại data plane vẫn hoạt động với cấu hình cũ. Một **proxy stale** có thể do mất stream, NACK, scope, revision hoặc discovery lag. Một **proxy SYNCED** vẫn có thể gửi đến endpoint lỗi hoặc gặp mTLS/HTTP timeout. Chỉ khi đối chiếu **source → CP → delivery → active config → request/packet outcome** tại cùng proxy và cùng cửa sổ thời gian, bạn mới phân biệt được các tình huống này với độ chắc chắn đủ để sửa đúng lớp.

**Kết luận:** Để **phân biệt control plane lỗi với cấu hình cũ còn chạy tại data plane**, không dừng ở trạng thái `istiod`, `istioctl proxy-status` hoặc HTTP 200. Hãy kiểm **ACK/NACK, version, LDS/RDS/CDS/EDS, SDS/chứng chỉ, proxy identity/revision, endpoint lifecycle và log của request thật**; phân biệt cấu hình đang active với trạng thái mong muốn rồi mới đề xuất thay đổi có chủ sở hữu, phê duyệt, rollback và kiểm chứng. **Không thay cấu hình theo phỏng đoán.**





