# Tổng quan canary, blue-green và phần điều phối cần bổ sung ngoài Deployment

Kubernetes `Deployment` có sẵn cơ chế **RollingUpdate** để thay dần các Pod của phiên bản cũ bằng Pod của phiên bản mới. Nhưng yêu cầu thực tế thường cao hơn: “Cho **5% lưu lượng** dùng bản mới trước”, “Chỉ chuyển toàn bộ người dùng khi tỷ lệ lỗi ổn định”, “Giữ bản cũ sẵn sàng để quay lại ngay” hoặc “Dừng rollout nếu độ trễ p95 tăng”. Đó là phạm vi của **canary** và **blue-green deployment** cùng những thành phần điều phối **nằm ngoài một Deployment thông thường**.

Bài thuộc chương **ReplicaSet và Deployment** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề kết nối việc duy trì trạng thái mong muốn qua Pod/Deployment/ReplicaSet với Service, networking, scheduling, lưu trữ, RBAC, autoscaling, giám sát và xử lý sự cố workload trên cluster theo nguyên tắc vận hành an toàn.

Sau bài học, bạn có thể:

- Phân biệt **RollingUpdate**, **canary** và **blue-green** theo đơn vị cập nhật, cách đưa traffic đến phiên bản mới, điều kiện thành công và đường rollback.
- Giải thích chính xác **Deployment và ReplicaSet làm được gì**, cũng như những việc **không tự cung cấp**: phân phối traffic có trọng số, đo SLO, kiểm tra tự động và quảng bá phiên bản.
- Triển khai thử hai phiên bản song song, dùng Service selector để chuyển đổi **blue → green → blue** mà không phải đổi image của một Deployment.
- Hiểu cách Gateway API/Ingress controller/service mesh hoặc hệ thống delivery có thể bổ sung **weighted routing** cho canary.
- Thiết kế quy trình phát hành, xác minh metric, điều kiện dừng, kiểm soát dữ liệu và xử lý rollback khi sự cố xảy ra.

## 1. Ba chiến lược khác nhau ở điểm nào?

### 1.1. RollingUpdate: thay dần Pod của một Deployment

Với một Deployment có `replicas: 4` và `strategy.type: RollingUpdate`, khi thay `spec.template` (chẳng hạn đổi image), Deployment controller tạo hoặc dùng ReplicaSet tương ứng với template mới, rồi điều chỉnh số replica cũ/mới theo `maxSurge` và `maxUnavailable`.

Trong quá trình này, Service có selector khớp cả hai nhóm Pod **có thể** đưa request tới cả phiên bản cũ và mới khi chúng Ready. Nhưng **không có trường native nào trong Deployment để nói “chỉ 5% HTTP request đi đến bản mới”**, và Kubernetes không mặc định kiểm tra tỷ lệ lỗi ứng dụng trước khi quyết định tăng mức traffic.

### 1.2. Canary: đưa một phần traffic qua phiên bản ứng viên

**Canary release** chạy phiên bản ứng viên bên cạnh phiên bản ổn định và chỉ đưa **một phần người dùng/request** đến bản mới. Đội vận hành quan sát metric, log và các tín hiệu nghiệp vụ, sau đó:

1. **Promote**: tăng traffic sang canary theo từng bước, cuối cùng đưa phiên bản mới thành stable.
2. **Hold**: giữ nguyên mức traffic để điều tra, chờ đủ mẫu hoặc chờ phê duyệt.
3. **Abort/Rollback**: đưa traffic về stable, ngừng phiên bản lỗi và điều tra.

Canary có thể là **theo tỷ lệ request**, **theo cohort người dùng**, header/cookie, vùng địa lý hoặc tiêu chí khác. Cần xác định rõ “5% của cái gì”: request HTTP, connection, user hay tenant. Những cách chia này không tương đương.

### 1.3. Blue-green: hai môi trường ứng dụng song song và một điểm chuyển traffic

**Blue-green deployment** duy trì hai môi trường/nhóm workload có thể phục vụ:

- **Blue**: phiên bản đang nhận traffic chính.
- **Green**: phiên bản mới được triển khai song song và kiểm tra trước khi công bố.

Khi green đạt yêu cầu, đổi điểm định tuyến (ví dụ Service selector, Gateway/Ingress backend hoặc load balancer) để traffic mới đi tới green. Blue thường được giữ trong một khoảng thời gian phù hợp để rollback nhanh. Từ “môi trường” ở đây không nhất thiết là **hai cluster riêng**; có thể là hai Deployment trong cùng namespace/cluster, nhưng yêu cầu cô lập sẽ phụ thuộc tổ chức.

### 1.4. Bảng so sánh quyết định

| Tiêu chí | RollingUpdate | Canary | Blue-green |
| --- | --- | --- | --- |
| Đơn vị quản lý thường gặp | Một Deployment, nhiều ReplicaSet theo revision | Hai nhóm stable/canary (Deployment hoặc cơ chế do rollout controller quản lý) | Hai nhóm blue/green chạy song song |
| Cách chuyển traffic | Pod cũ/mới thay dần qua readiness và selector Service | Thay đổi có kiểm soát tỷ lệ/cohort trên router/LB/mesh | Chuyển định tuyến từ nhóm active sang nhóm inactive đã kiểm tra |
| Kiểm tra chất lượng tự động theo metric | Không có sẵn | Cần hệ thống phân tích/điều phối bổ sung | Cần kiểm chứng và cổng phê duyệt bổ sung |
| Mức độ đổi mới tại một thời điểm | Theo số Pod thay thế | Có thể bắt đầu với một tỷ lệ nhỏ | Thường chuyển phần lớn traffic tại một bước cutover |
| Tài nguyên chạy song song | Pod cũ/mới tạm thời trong rollout | Stable và canary cùng chạy | Hai bộ blue/green thường cần capacity đáng kể |
| Rollback | Đổi lại template/revision Deployment | Đưa traffic về stable; sau đó xử lý canary | Chuyển router về blue khi blue còn dùng được |
| Rủi ro điển hình | Pod mới không Ready, rollout đứng | Phân phối sai tỷ lệ, thiếu mẫu, nhiễu metric | Cutover sai backend, quá tải, dữ liệu không còn tương thích |
| Phù hợp | Thay đổi thường lệ, hệ thống có khả năng tương thích giữa các Pod | Thay đổi rủi ro cao, cần kiểm chứng dần | Cần kiểm thử bản mới đầy đủ và chuyển đổi có đường quay lại rõ |

**Không có chiến lược nào bảo đảm zero downtime**. Kết nối đang mở, readiness, tốc độ cập nhật endpoint, quota, node capacity, thay đổi dữ liệu và phụ thuộc ngoài Kubernetes vẫn ảnh hưởng người dùng.

## 2. Phạm vi thực sự của Deployment và ReplicaSet

Deployment đảm nhiệm phần **duy trì trạng thái mong muốn của Pod**:

- Quản lý `spec.replicas` và Pod template `spec.template`.
- Phối hợp ReplicaSet mới/cũ khi template đổi.
- Hỗ trợ `RollingUpdate`/`Recreate`, `maxSurge`, `maxUnavailable`, `minReadySeconds` và `progressDeadlineSeconds`.
- Công bố các trường số Pod updated/ready/available cùng conditions; hỗ trợ lịch sử revision và `kubectl rollout undo` trong giới hạn lịch sử còn giữ.
- Phục hồi số replica khi Pod bị xóa hoặc node không còn đáp ứng, phối hợp với ReplicaSet controller.

Deployment **không tự**:

- Quản lý **phần trăm HTTP request** theo stable/canary.
- Chuyển **Service selector** hoặc cấu hình Gateway từ blue sang green.
- Chạy synthetic test, so tỷ lệ lỗi ứng dụng, độ trễ p95 hoặc chỉ số doanh thu để phê duyệt release.
- Tự lấy kết quả observability rồi abort rollout khi chất lượng giảm.
- Hoàn tác schema database, dữ liệu đã ghi, trạng thái queue, phiên bản API bên ngoài hoặc đối tượng cấu hình không nằm trong Pod template.
- Tự bảo đảm nhất quán phiên người dùng, session affinity hay đồng bộ dữ liệu giữa hai phiên bản.

### 2.1. Một Deployment có hai ReplicaSet chưa phải canary hoàn chỉnh

Giả sử một Deployment bốn replica đang rolling update, có 3 Pod bản cũ và 1 Pod bản mới đều Ready. Nếu Service chọn cả bốn Pod, bạn có thể **xấp xỉ** nghĩ bản mới nhận 1/4 tải. Nhưng đó **không phải bảo đảm chính xác 25% request**: cân bằng tải, kết nối HTTP keep-alive, retry, session affinity, thời điểm endpoint cập nhật và đặc điểm traffic đều ảnh hưởng phân phối.

Quan trọng hơn, Deployment controller đang tiến tới **hoàn tất rollout**, không tự dừng tại 25% để chờ SLO. Để thực hiện canary thực thụ, cần **điều khiển tốc độ quảng bá và phân luồng**, hoặc một controller triển khai lũy tiến làm việc đó theo chính sách.

### 2.2. Readiness là điều kiện cần, chưa đủ để promote

`readinessProbe` cho kubelet biết container có đang sẵn sàng nhận traffic hay không. Pod Ready và Deployment Available chưa chứng minh:

- Tỷ lệ HTTP 5xx có nằm trong ngân sách lỗi.
- Latency p95/p99 có tăng bất thường.
- User đăng nhập hoặc thanh toán có hoạt động đúng.
- Kết quả API/DB có đúng về nghiệp vụ.
- Ảnh hưởng chỉ xuất hiện ở một cohort hoặc vùng địa lý.

**Rollout đã hoàn thành về mặt Kubernetes không đồng nghĩa release đã được xác nhận về chất lượng dịch vụ.** Cần metric, kiểm thử chức năng và điều kiện quyết định riêng.

## 3. Canary hoạt động thế nào?

Ở cách triển khai phổ biến, ta có **nhóm stable**, **nhóm canary** và **điểm điều khiển traffic** chung trước cả hai nhóm:

```mermaid
flowchart LR
    C["Client requests"] --> G["Gateway / Ingress controller / service mesh"]
    G -->|"95% (mục tiêu)"| SS["Service stable"]
    G -->|"5% (mục tiêu)"| CS["Service canary"]
    SS --> SD["Deployment stable"]
    CS --> CD["Deployment canary"]
    SD --> SP["Pods stable"]
    CD --> CP["Pods canary"]
    SP --> M["Metrics, logs, traces"]
    CP --> M
    M --> A["Đánh giá SLO & quyết định promote/abort"]
    A -. "điều chỉnh routing / replica" .-> G
```

Đường chấm là **logic điều phối**: một hệ thống tự động hoặc người vận hành phải chủ động cập nhật rule/routing và khi cần scale workload. Không có controller phân tích nào tự xuất hiện chỉ vì manifest có hai Deployment.

### 3.1. Các giai đoạn ví dụ

| Giai đoạn | Stable | Canary | Hành động kiểm chứng |
| --- | --- | --- | --- |
| Chuẩn bị | 100% | 0% từ người dùng thật | Deploy canary, smoke test qua preview route |
| Bước 1 | 95% | 5% | Xác nhận lỗi kỹ thuật và chỉ số cơ bản |
| Bước 2 | 80% | 20% | Theo dõi latency, lỗi nghiệp vụ, saturation theo cohort |
| Bước 3 | 50% | 50% | Kiểm tra capacity, kết nối và tương thích phiên bản |
| Promote | 0% | 100% | Xác nhận ổn định rồi biến canary thành stable |
| Abort | 100% | 0% | Ngừng traffic canary, giữ logs/metrics điều tra |

Các tỷ lệ trên **là ví dụ**, không phải lịch chuẩn cho mọi sản phẩm. Có thể bắt đầu từ 1% hoặc chỉ chọn tài khoản nhân viên, sau đó tăng nhanh/chậm dựa theo mức độ rủi ro và lượng traffic.

### 3.2. Vì sao tỷ lệ replica không đồng nghĩa tỷ lệ traffic?

Ví dụ có 9 Pod stable và 1 Pod canary:

- Một Service chọn cả 10 Pod có thể phân phối connection tương đối đều trong một cấu hình, nhưng request HTTP không được bảo đảm 90/10.
- Một client giữ một kết nối lâu dài hoặc một Pod xử lý request lâu hơn sẽ tạo phân phối lệch.
- HPA có thể tự tăng/giảm replica của stable và canary, khiến tỷ lệ Pod thay đổi mà không có quyết định release.
- Một số proxy cân bằng **connection**, không cân bằng request, nên tỷ lệ của phiên làm việc dài có thể khác hẳn tỷ lệ của request.

Vì vậy khi cần **5% request**, hãy dùng router có hỗ trợ **weighted backends**, xác định thuật toán và quan sát **tỷ lệ traffic thực tế**. Với canary theo user/cookie/header, phải cấu hình quy tắc phân nhóm phù hợp thay vì diễn giải weight như tỷ lệ người dùng duy nhất.

### 3.3. Tính tương thích khi stable và canary cùng chạy

Trong giai đoạn canary, request có thể chạm vào **cả hai phiên bản**. Cần xem xét:

- API/response format và client SDK có tương thích ngược không?
- Cookie/session được chia sẻ như thế nào; có cần pin một phiên người dùng vào cùng bản?
- Cache key, queue message, event schema có được cả hai version đọc và ghi an toàn không?
- Có tạo side effect hoặc ghi dữ liệu khiến stable không đọc được sau rollback không?
- Các endpoint nội bộ, TLS/mTLS, NetworkPolicy và ServiceAccount có cho phép hai bản hoạt động đồng thời không?

Điều kiện thành công không chỉ là **canary Pod Ready** mà còn là khả năng **phục vụ song song** trong thời gian thử nghiệm.

## 4. Blue-green hoạt động thế nào?

Trong blue-green, router trỏ tới **một nhóm đang active** trong khi nhóm còn lại được triển khai và kiểm thử độc lập:

```mermaid
flowchart TD
    U["Client"] --> L["Service web-live / Gateway / Load balancer"]
    L -->|"Trước cutover"| B["Blue: phiên bản đang phục vụ"]
    L -. "Sau cutover" .-> G["Green: phiên bản đã kiểm thử"]
    T["Preview route / smoke test"] --> G
    B --> BS["Blue Pods"]
    G --> GS["Green Pods"]
    OK{"Green đủ điều kiện?"} -->|"Có"| SW["Đổi điểm routing từ blue sang green"]
    OK -->|"Không"| HOLD["Giữ blue active; điều tra green"]
    SW -. "Rollback nếu cần và còn an toàn" .-> L
```

Một chu trình blue-green chuẩn:

1. Deploy green với image digest và cấu hình mới, **không đưa traffic production trực tiếp**.
2. Kiểm tra green qua preview route, synthetic test và metric khởi động; bảo đảm Service/Pod/Secret/PVC đúng.
3. Chuẩn bị capacity: cả hai nhóm có thể cùng chạy nên CPU/RAM/volume quota phải đủ.
4. Chuyển điểm routing cho request mới sang green.
5. Theo dõi lỗi, latency, saturation, nghiệp vụ và xác nhận traffic thực tế đang đến green.
6. Giữ blue trong cửa sổ rollback phù hợp nếu dữ liệu và chi phí cho phép, sau đó mới retire blue.

### 4.1. “Chuyển tức thì” có giới hạn thực tế

Sửa selector của một Service hoặc backend của Gateway là **cập nhật cấu hình**, nhưng không có nghĩa mọi client ngừng gửi đến blue trong cùng một nano-giây:

- Controller cần cập nhật EndpointSlice, rồi dataplane/proxy áp dụng cấu hình.
- Kết nối TCP/WebSocket đang mở có thể tiếp tục tới backend cũ hoặc bị ngắt khi Pod bị dừng.
- Các lớp DNS, external load balancer, proxy cache và session affinity có độ trễ, tùy kiến trúc.
- Nếu green chưa đủ capacity hoặc chưa Ready, traffic mới có thể lỗi sau cutover.

Giữ blue chạy trong giai đoạn xác nhận giúp phục hồi đường traffic nhanh hơn, nhưng **rollback ứng dụng không nhất thiết rollback được dữ liệu** đã được green ghi.

### 4.2. Blue-green không yêu cầu sửa Pod template của blue

Có thể có hai Deployment độc lập `web-blue` và `web-green`, mỗi Deployment tự quản lý ReplicaSet/Pod riêng. Việc chuyển `Service.spec.selector.track` từ `blue` sang `green` **không** tạo revision mới cho hai Deployment, vì chỉ thay cấu hình Service. Đây là một ví dụ rõ ràng của “phần điều phối cần bổ sung ngoài Deployment”.

## 5. Những thành phần bổ sung ngoài Deployment

Canary/blue-green là **quy trình phát hành**, không chỉ là tên một trường YAML.

| Nhu cầu | Thành phần/công cụ có thể dùng | Trách nhiệm thực tế |
| --- | --- | --- |
| Duy trì Pod theo version | Deployment, ReplicaSet, đôi khi rollout controller chuyên dụng | Tạo/scale/restart Pod, phối hợp số replica |
| Khám phá backend | Service, EndpointSlice, DNS | Tìm endpoint phù hợp selector/readiness |
| Chia request theo weight hoặc cohort | Gateway API có implementation, Ingress controller hỗ trợ, service mesh, L7 LB | Quyết định request nào tới stable/canary |
| Chuyển blue/green | Service selector, backend route, load balancer hoặc hệ thống quản lý release | Cutover active backend và kế hoạch rollback |
| Xác nhận phiên bản | Smoke test, integration/contract test, synthetic probe | Kiểm chứng chức năng thay vì chỉ trạng thái Running |
| Đánh giá chất lượng | Metrics, logs, tracing, SLI/SLO, phân tích so sánh | Phát hiện lỗi tăng, latency xấu hoặc hành vi sai |
| Phân tích/gate | CI/CD, GitOps workflow, hệ thống progressive-delivery/controller | Tạm dừng, promote, abort theo chính sách/phê duyệt |
| Tài nguyên & scaling | Requests/limits, HPA, quota, cluster autoscaler, scheduling | Bảo đảm cả hai phiên bản có sức chứa và cách scale hợp lý |
| Bảo mật/kết nối | RBAC, ServiceAccount, NetworkPolicy, TLS/mTLS, admission policy | Cho phép đúng đường request và giới hạn quyền |
| Phụ thuộc & dữ liệu | Migration có chiến lược, backup, schema compatibility, retry/idempotency | Bảo đảm chuyển/rollback không phá trạng thái hệ thống |
| Quản lý lịch sử | Registry digest, GitOps/CI artifact, audit log, runbook | Truy vết chính xác bản nào được gửi đến nhóm người dùng nào |

Những bộ điều khiển như **Argo Rollouts** hoặc **Flagger** có thể hỗ trợ điều phối progressive delivery khi được cài đặt và tích hợp đúng. Chúng không thay thế một cách mặc định cho Deployment tích hợp sẵn và **không tự hoạt động** trên một cluster chưa được cấu hình. Khả năng thực tế phụ thuộc phiên bản, CRD/controller, traffic provider và nguồn metric mà tổ chức dùng.

### 5.1. Ai quyết định promote?

Một pipeline canary có thể triển khai các bước như:

```text
Build + test + ký/kiểm tra image
           ↓
Deploy canary (0% traffic)
           ↓
Smoke test qua preview route
           ↓
Route 5% → quan sát metric tối thiểu N phút và đủ số mẫu
           ↓
Metric đạt? ── Không → route về stable → dừng/abort
     │
    Có
     ↓
Route 20% → 50% → 100%, qua các cổng đánh giá
           ↓
Promote & ghi nhận release → giữ/retire stable cũ
```

Đây là luồng **orchestration do người/công cụ bổ sung thực hiện**. `kubectl rollout status` chỉ cho biết tiến độ Deployment, không tự đánh giá lỗi nghiệp vụ ở từng mức canary.

## 6. Cách điều khiển traffic: mức Service và mức HTTP routing

### 6.1. Service selector: thích hợp cho blue-green đơn giản

Với hai nhóm Pod có nhãn:

```yaml
# Blue Pod labels
app: web-demo
track: blue

# Green Pod labels
app: web-demo
track: green
```

Service đang active có thể chỉ chọn blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-live
spec:
  selector:
    app: web-demo
    track: blue
  ports:
    - port: 80
      targetPort: 80
```

Khi đổi `track: blue` thành `track: green`, các EndpointSlice của Service sẽ được cập nhật để trỏ tới Pod green Ready. Cách này thuận tiện cho **cutover 0% → 100%**. Nó **không hỗ trợ trực tiếp** đặt mức “95% tới blue, 5% tới green” cho hai Service backend bằng một selector thông thường.

### 6.2. Gateway API: cân bằng backend có trọng số

**Gateway API** định nghĩa các resource như `GatewayClass`, `Gateway` và `HTTPRoute`. Khi cluster **đã cài CRD và controller thực thi thích hợp**, một `HTTPRoute` có thể mô tả hai backend Service với weight:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-progressive
  namespace: progressive-lab
spec:
  parentRefs:
    - name: lab-gateway
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web-blue
          port: 80
          weight: 95
        - name: web-green
          port: 80
          weight: 5
```

**Không áp dụng mẫu này nguyên trạng vào một cluster chưa có Gateway API.** Đây là manifest minh họa: phải có `Gateway` tên `lab-gateway` cùng namespace (hoặc parentRef/allowedRoutes phù hợp), listener cho phép route đính kèm và nhận hostname cần thiết, `HTTPRoute` version được API server phục vụ, Service `web-blue`/`web-green`, network path, DNS/LB và Gateway controller đã cấu hình.

Các bước kiểm tra điều kiện:

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl -n progressive-lab get gateway lab-gateway

# Chỉ sau khi hệ thống Gateway đã được tổ chức cài/cho phép:
kubectl -n progressive-lab apply --dry-run=server -f canary-route.yaml
kubectl -n progressive-lab apply -f canary-route.yaml
kubectl -n progressive-lab describe httproute web-progressive
```

Ở đây `canary-route.yaml` là tên file bạn lưu manifest `HTTPRoute` bên trên, **không phải tệp được tạo sẵn**. Nếu `HTTPRoute` không được nhận diện, request báo thiếu CRD hoặc `Gateway` chưa tồn tại, đừng tự cài các extension trên cluster dùng chung chỉ để thử bài.

Kiểm tra conditions như `Accepted` và `ResolvedRefs` trên trạng thái route, sau đó xác minh DNS/traffic từ phía client. **Được API server chấp nhận chưa bảo đảm Gateway controller thực thi route thành công.** Tỷ lệ weight là mục tiêu điều hướng theo logic của route, không bảo đảm cứ đúng 100 request sẽ có chính xác 95/5, đặc biệt khi số request thấp hoặc có kết nối/session kéo dài.

### 6.3. Ingress controller và service mesh

- Một số **Ingress controller** hỗ trợ canary qua annotation hoặc CRD riêng; **không có một cú pháp canary annotation chuẩn áp dụng cho mọi Ingress controller**. Phải đọc khả năng implementation được cài.
- **Service mesh** có thể định tuyến theo HTTP path/header, version label và tỷ lệ, nhưng cần kiểm tra sidecar/ambient mode, mTLS, policy và sự phù hợp với dataplane thực tế.
- **External L7 load balancer/API gateway** cũng có thể làm canary/blue-green, nhưng routing ở ngoài cluster phải được đồng bộ với cấu hình release và mạng.

Chọn một **nguồn sự thật cho traffic**. Nếu vừa có Gateway, vừa có mesh hoặc ingress cùng sửa phân phối theo các mức khác nhau, “5% canary” ở một lớp không bảo đảm là 5% request từ người dùng cuối.

## 7. Thực hành blue-green bằng hai Deployment và Service selector

Thực hành này **không yêu cầu Gateway API**. Bạn sẽ chạy blue và green song song, kiểm tra hai bản qua Service riêng, rồi chuyển Service `web-live` từ blue sang green và có thể rollback. Mẫu dùng `nginx:stable-alpine` và thay nội dung trang mặc định bằng script khởi động để phân biệt hai nhóm.

**Điều kiện:** cluster thử nghiệm có `kubectl`, quyền tạo namespace/Deployment/Pod/Service, node có thể kéo image; chính sách bảo mật cho phép image nginx mẫu chạy. Trên cluster áp dụng chính sách `runAsNonRoot`, filesystem read-only hoặc cấm bind port thấp, manifest demo có thể không phù hợp và cần thay bằng image unprivileged/port thích hợp. Không dùng lệnh thay đổi Service production khi chưa có kế hoạch cutover và rollback.

### 7.1. Tạo namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace progressive-lab
kubectl auth can-i create deployments -n progressive-lab
kubectl auth can-i create services -n progressive-lab
kubectl auth can-i create pods -n progressive-lab
```

Nếu namespace đã tồn tại hoặc có chủ sở hữu khác, chọn namespace được cấp riêng và thay nhất quán trong các lệnh. Tránh tạo trùng hoặc xóa resource của đội khác.

### 7.2. Tạo file `blue-green-lab.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-blue
  labels:
    app: web-demo
    track: blue
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
      track: blue
  template:
    metadata:
      labels:
        app: web-demo
        track: blue
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'version=blue\n' > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-green
  labels:
    app: web-demo
    track: green
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-demo
      track: green
  template:
    metadata:
      labels:
        app: web-demo
        track: green
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'version=green\n' > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-blue
spec:
  type: ClusterIP
  selector:
    app: web-demo
    track: blue
  ports:
    - port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-green
spec:
  type: ClusterIP
  selector:
    app: web-demo
    track: green
  ports:
    - port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-live
spec:
  type: ClusterIP
  selector:
    app: web-demo
    track: blue
  ports:
    - port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: requester
  labels:
    app: lab-client
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Vì sao hai Deployment không quản lý nhầm Pod của nhau?** `spec.selector.matchLabels` của mỗi Deployment gồm cả `track` tương ứng. Service `web-live` ban đầu cũng chọn `track: blue`. Hai Service `web-blue`/`web-green` dùng để **preview và định tuyến có trọng số nếu bổ sung Gateway API**.

Các nội dung `version=blue` và `version=green` chỉ là cách giúp quan sát routing. Đây chưa phải quy trình build hai version ứng dụng thật. Thư mục html của nginx phải cho phép ghi khi container khởi chạy; cluster có policy chặt có thể yêu cầu thay đổi cách xây dựng image.

### 7.3. Áp dụng và chờ cả hai version Ready

```bash
kubectl -n progressive-lab apply --dry-run=server -f blue-green-lab.yaml
kubectl -n progressive-lab apply -f blue-green-lab.yaml

kubectl -n progressive-lab rollout status deployment/web-blue --timeout=180s
kubectl -n progressive-lab rollout status deployment/web-green --timeout=180s
kubectl -n progressive-lab wait --for=condition=Ready pod/requester --timeout=120s

kubectl -n progressive-lab get deployments,pods,services -o wide
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live
```

Kỳ vọng hai Deployment đủ replica Ready, Pod `requester` chạy và `web-live` có endpoint thuộc blue. Nếu thiếu tài nguyên, image pull thất bại hoặc policy chặn nginx, cần xem Events trước khi chuyển Service.

### 7.4. Kiểm tra trước cutover

Từ Pod `requester` trong cùng namespace, chạy HTTP client BusyBox tới ba Service:

```bash
kubectl -n progressive-lab exec requester -- wget -qO- http://web-blue/
kubectl -n progressive-lab exec requester -- wget -qO- http://web-green/
kubectl -n progressive-lab exec requester -- wget -qO- http://web-live/
```

Kết quả kỳ vọng:

```text
web-blue  → version=blue
web-green → version=green
web-live  → version=blue
```

Ba dòng trên là **mô tả kết quả**, không phải output nguyên văn của một lệnh đơn. Bài tập gửi request trong cluster, không tự tạo địa chỉ Internet; muốn kiểm tra từ bên ngoài cần một đường truy cập được phê duyệt.

### 7.5. Cutover blue → green

Chỉ sau khi green sẵn sàng:

```bash
# Chuyển selector Service web-live sang Pods green
kubectl -n progressive-lab patch service web-live --type=merge \
  -p '{"spec":{"selector":{"app":"web-demo","track":"green"}}}'

# Quan sát selector và endpoint thực tế
kubectl -n progressive-lab get service web-live -o yaml
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live

# Tạo request HTTP mới qua DNS Service
kubectl -n progressive-lab exec requester -- wget -qO- http://web-live/
```

Sau khi controller/dataplane hội tụ, request mới qua `web-live` phải trả `version=green`. Nếu trong thời gian ngắn vẫn thấy blue, kiểm tra EndpointSlice, readiness và thử **request mới** sau khi cập nhật lan truyền; không vội xóa blue.

**Đừng dùng `kubectl port-forward service/web-live` để kết luận traffic đã chuyển 100%**: port-forward thường gắn với một Pod được chọn khi thiết lập phiên, nên phiên đã mở có thể tiếp tục tới Pod cũ dù selector Service đã đổi. Kiểm tra qua DNS/Service trên một client tạo kết nối mới hoặc qua đường gateway/LB thực tế.

Việc đổi Service selector **không** làm revision của Deployment `web-blue`/`web-green` thay đổi. Blue vẫn chạy với hai replica và có thể được gọi qua Service `web-blue`, hữu ích khi cần rollback.

### 7.6. Rollback traffic green → blue

Giả sử sau cutover phát hiện lỗi nghiệp vụ chỉ có ở green. Nếu dữ liệu vẫn tương thích và blue còn đủ sức phục vụ:

```bash
kubectl -n progressive-lab patch service web-live --type=merge \
  -p '{"spec":{"selector":{"app":"web-demo","track":"blue"}}}'

kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live
kubectl -n progressive-lab exec requester -- wget -qO- http://web-live/
```

Khi hội tụ, kết quả trở lại `version=blue`. Đây là **rollback điểm routing**, không phải `kubectl rollout undo` của Deployment. Nếu green đã ghi dữ liệu mà blue không hiểu, rollback routing có thể gây lỗi lớn hơn; xem mục về dữ liệu và migration trước khi áp dụng vào production.

### 7.7. Dọn dẹp

Nếu đã tạo `HTTPRoute` tùy chọn ở mục tiếp theo, hãy xóa route đó trước. Với tài nguyên lab:

```bash
kubectl -n progressive-lab delete -f blue-green-lab.yaml
```

Chỉ xóa namespace nếu **bạn tự tạo riêng** cho lab và đã kiểm tra không chứa resource/dữ liệu của người khác:

```bash
kubectl delete namespace progressive-lab
```

## 8. Mở rộng lab sang canary bằng Gateway API (tùy chọn)

Hai Service `web-blue` và `web-green` của lab cũng có thể làm backend cho `HTTPRoute`. Điều kiện tiên quyết là cluster **đã có** Gateway API và một `Gateway` hoạt động được phép sử dụng. Đây là phần **tùy chọn**, không cần thực hiện nếu cluster không có controller/CRD hoặc bạn không có quyền.

### 8.1. Gắn route đến hai backend

Lưu manifest `HTTPRoute` ở mục 6 thành file `canary-route.yaml`, rồi **thay giá trị placeholder** `lab-gateway` và `web.example.test` theo Gateway/hostname thực tế đã được cấp. Có thể bắt đầu với weight `95` và `5`, rồi kiểm tra:

```bash
kubectl -n progressive-lab apply --dry-run=server -f canary-route.yaml
kubectl -n progressive-lab apply -f canary-route.yaml

kubectl -n progressive-lab get httproute web-progressive -o yaml
kubectl -n progressive-lab describe httproute web-progressive
```

Trước khi gửi traffic thật, xác minh `Accepted`, `ResolvedRefs`, listener/hostname, DNS, chứng chỉ TLS, backend readiness và chính sách network. Rule 95/5 này **đi qua Gateway**, không phải qua `Service/web-live`. Service `web-live` vẫn có selector của riêng nó; sửa `web-live` không tự thay weights của HTTPRoute.

### 8.2. Tăng traffic dần và kiểm chứng

Khi metric/quality gate đạt yêu cầu, thay weight của `web-blue`/`web-green` trong `canary-route.yaml` từ `95/5` sang `80/20` hoặc `50/50`, rồi apply và kiểm tra lại route/status. Không cần sửa Deployment nếu chỉ thay **định tuyến traffic**.

Nếu canary thất bại, đặt `web-blue: 100`, `web-green: 0` trong route hoặc dùng quy trình abort được tổ chức phê duyệt. Kiểm tra **traffic thực** bằng số request theo version ở gateway/mesh/app; không lấy 10 lần gọi thử làm bằng chứng thống kê chính xác cho phân phối 95/5.

Để tránh request không mong muốn khi kết thúc bài tập:

```bash
kubectl -n progressive-lab delete -f canary-route.yaml
```

**Chỉ chạy lệnh trên khi bạn thực sự đã tạo file/HTTPRoute này trong lab.** Việc xóa route có thể khiến hostname tương ứng ngừng phục vụ, nên không thực hiện trên route dùng chung.

## 9. Điều kiện promote/abort: từ readiness sang SLO

Một rollout có thể thành công về mặt Pod nhưng thất bại về chất lượng. Cần **phân tích tác động của canary so với stable** trên cùng thời gian và điều kiện tương đương.

| Nhóm chỉ số | Ví dụ | Câu hỏi đánh giá |
| --- | --- | --- |
| Availability | Tỷ lệ HTTP 5xx, timeout, kết nối lỗi | Canary có làm tăng tỷ lệ request lỗi so với stable không? |
| Latency | p50/p95/p99 theo route và version | Tail latency có xấu đi, nhất là ở cohort chịu tải cao không? |
| Saturation | CPU throttling, memory, queue depth, connection pool | Canary có tiến gần giới hạn tài nguyên hoặc gây backpressure không? |
| Runtime/Kubernetes | CrashLoopBackOff, restartCount, OOMKilled, Pod Ready | Version mới có bất ổn ở runtime/health không? |
| Nghiệp vụ | Checkout success, payment errors, job completion, invalid output | Hành vi người dùng và dữ liệu có đúng không? |
| Phụ thuộc | Database errors, cache misses, message broker lag | Canary có gây áp lực lên dependency dùng chung không? |
| Truy cập & security | 401/403 bất thường, policy violation, auth handshake | Có lỗi giao tiếp hoặc sai quyền ở bản mới không? |

### 9.1. Đặt gate theo dữ liệu, không chỉ cảm giác

Một chính sách **minh họa, không phải ngưỡng chuẩn** có thể là:

- Route 5% traffic đến canary trong ít nhất một cửa sổ quan sát phù hợp.
- Chỉ promote nếu canary có đủ số request/transaction để đánh giá.
- So sánh tỷ lệ lỗi và p95 latency với stable cùng thời điểm; loại trừ khác biệt do cohort, địa lý hoặc loại request.
- Tạm dừng nếu không đủ mẫu hoặc telemetry bị thiếu; abort nếu vượt ngưỡng lỗi đã thống nhất.
- Cho phép người phụ trách phê duyệt thủ công khi thay đổi có rủi ro cao.

Ví dụ, ở mức 5% với một dịch vụ có lưu lượng rất thấp, chỉ vài request có thể tới canary trong một giờ. Việc **không quan sát thấy 5xx** trong mẫu nhỏ không đủ chứng minh an toàn; cần test chức năng, kéo dài thời gian hoặc tăng mẫu có kiểm soát. Ngược lại, nếu một canary nhận toàn request nặng còn stable nhận request nhẹ, so sánh p95 trực tiếp có thể gây kết luận sai.

### 9.2. Quan sát phiên bản bằng nhãn và metric

Để so sánh stable/canary, metric và log phải có cách nhận diện **version/track**, ví dụ label `release_track=stable|canary` hoặc image digest. Cần giới hạn độ phân mảnh nhãn (cardinality) và bảo vệ dữ liệu người dùng.

Kiểm tra phía Kubernetes:

```bash
kubectl -n progressive-lab get deployments -o wide
kubectl -n progressive-lab get pods -L track -o wide
kubectl -n progressive-lab get services -o wide
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live
kubectl -n progressive-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Các lệnh trên giúp kiểm tra **trạng thái hạ tầng**, không thay thế Prometheus/metrics backend, tracing, logs ứng dụng hay business KPI. Đặc biệt, `kubectl top` (nếu có Metrics Server) chỉ phản ánh mức dùng tài nguyên gần thời điểm đo, không đủ quyết định chất lượng toàn bộ canary.

## 10. Rollback an toàn phải xét cả dữ liệu và phiên đang xử lý

Thao tác rollback traffic có thể rất nhanh, nhưng một deployment thực tế có thể tạo **thay đổi không thể quay ngược chỉ bằng routing**.

### 10.1. Database migration theo kiểu mở rộng rồi thu hẹp

Giả sử ứng dụng green cần thêm một cột mới:

1. **Expand:** thêm cột/bảng mới theo cách backward-compatible, giữ blue hoạt động được.
2. Deploy green; trong giai đoạn canary/blue-green, cả blue và green vẫn đọc/ghi theo hợp đồng tương thích.
3. Kiểm tra tính đúng đắn dữ liệu và metric, promote green.
4. **Contract:** chỉ bỏ field/schema cũ khi chắc chắn blue không còn cần và không có đường rollback yêu cầu schema cũ.

Nếu green vừa triển khai đã **xóa cột blue còn dùng**, chuyển traffic về blue có thể làm blue liên tục lỗi. Khi ấy rollback cần một kế hoạch data migration riêng; đôi khi giải pháp đúng là **roll forward** bằng bản sửa lỗi chứ không phải rollback về binary cũ.

### 10.2. Những phụ thuộc khác dễ bị bỏ sót

- **Queue/event schema:** consumer blue có đọc event mới do green phát hành không?
- **Session/cookie:** green ghi cookie hoặc session format mà blue không hiểu thì rollback người dùng có thể đăng xuất hoặc lỗi.
- **Cache:** phiên bản mới thay namespace/key encoding có gây dữ liệu sai cho bản cũ không?
- **PersistentVolume:** hai phiên bản có dùng chung volume với access mode/topology tương thích không? Tránh mount read-write đồng thời khi workload/storage không hỗ trợ.
- **Migration job:** job đã chạy một lần không tự được hoàn tác khi Service selector đổi.
- **External side effects:** email đã gửi, thanh toán đã thực hiện, webhook đã gọi cần idempotency/compensation theo nghiệp vụ.
- **Long-lived connections:** WebSocket/gRPC stream có thể tiếp tục trên Pod cũ, cần graceful drain và quyết định khi nào được retire.

### 10.3. Rollback Deployment khác rollback routing

| Đang sử dụng | Hành động khôi phục điển hình | Thứ cần kiểm tra tiếp |
| --- | --- | --- |
| RollingUpdate một Deployment | `kubectl rollout undo deployment/<name>` khi còn lịch sử phù hợp | Pod template cũ, availability, DB/config ngoài Deployment |
| Canary weighted route | Đưa weight canary về 0, stable về 100; kiểm tra route đã áp dụng | Kết nối cũ, tỷ lệ request thực, Pod canary, telemetry |
| Blue-green Service selector | Đổi selector active về blue và kiểm tra EndpointSlice/requests | Blue Ready/đủ capacity, kết nối, tương thích dữ liệu |
| Blue-green qua gateway/LB | Trả backend rule về blue theo quy trình rollback | Gateway accepted, certificate, health checks, DNS/cache |

**Không giả định `kubectl rollout undo` sẽ thay đổi `HTTPRoute`/`Service`**, cũng không giả định revert traffic sẽ thay image/digest của một Deployment. Lựa chọn “rollback” phải nói rõ **đối tượng được hoàn tác**.

## 11. Sự cố thường gặp và runbook khoanh vùng

| Triệu chứng | Lớp có thể lỗi | Cách xác minh |
| --- | --- | --- |
| Canary Deployment có Pod Running nhưng không nhận request | Gateway/Ingress route, backend weight, Service selector, hostname | Kiểm tra route conditions, Service, EndpointSlice và telemetry ở router |
| Weight 5% nhưng request đo được không đúng 5% | Mẫu nhỏ, keep-alive, session affinity, nhiều lớp routing, retry | Kiểm tra loại traffic được cân trọng số và số mẫu/chu kỳ đo |
| Blue-green cutover rồi trả 503 | Green NotReady, thiếu endpoint, sai port/selector hoặc proxy chưa cập nhật | `describe` Service/Pod, EndpointSlice, Gateway/LB health |
| Green chạy được nhưng p95 xấu hơn | Tài nguyên/CPU throttle, config, dependency, cache lạnh | So sánh metric theo version và cùng nhóm request |
| Canary và stable đều báo 5xx | Dependency chung, DB/schema, network hoặc quá tải cluster | Truy theo dependency trước khi abort/restart hàng loạt |
| Route Accepted nhưng không có traffic | Hostname/listener/DNS/LB/TLS hoặc policy mạng sai | Kiểm tra `HTTPRoute` status, Gateway listener, DNS và network path |
| Rollback selector nhưng một số client còn thấy green | Endpoint propagation, kết nối dài, proxy/session affinity | Tạo request mới, theo dõi connection draining và metric route |
| HPA scale canary làm lệch tỷ lệ replica | Scale là độc lập với quyết định traffic | Phân biệt replica và request weight, kiểm tra HPA mỗi nhóm |
| Cả hai nhóm thiếu capacity | Quota, node resources, PV/volume topology, affinity | Events `FailedScheduling`, requests/limits, quota và node |
| Deployment revision rollback nhưng hệ thống vẫn lỗi | DB migration, Secret/ConfigMap, Gateway route không rollback | So release artifact và toàn bộ dependency được cập nhật |
| Pod mới bị restart liên tục | Image/command/probe/secret/OOMKilled | `kubectl describe pod`, Events, logs `--previous` |

### 11.1. Chuỗi điều tra theo từng tầng

```bash
# 1. Đúng cluster và namespace?
kubectl config current-context
kubectl -n progressive-lab get deployments,pods,services -o wide

# 2. Workload có sẵn sàng không?
kubectl -n progressive-lab describe deployment web-green
kubectl -n progressive-lab get pods -l app=web-demo --show-labels
kubectl -n progressive-lab get events \
  --sort-by=.metadata.creationTimestamp

# 3. Điểm routing đang chọn backend nào?
kubectl -n progressive-lab get service web-live -o yaml
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live

# 4. Chỉ khi HTTPRoute tồn tại và bạn có quyền đọc:
kubectl -n progressive-lab describe httproute web-progressive
```

Tiếp tục điều tra theo chặng:

1. **API:** manifest/CRD/controller đã tồn tại và không bị admission từ chối?
2. **Deployment/ReplicaSet:** số replica desired/available, rollout status và revision là gì?
3. **Pod:** đang ở node nào, Ready chưa, Events/scheduling/image/volume/probe có vấn đề?
4. **Service/EndpointSlice:** selector và endpoint có khớp phiên bản được chọn không?
5. **Gateway/LB:** route Accepted, ResolvedRefs, hostname và weight có đúng, metric request từng backend thế nào?
6. **Ứng dụng/dữ liệu:** HTTP errors, latency, auth, database, queue và side effect khác nhau ra sao?

Lỗi `Forbidden` khi đọc resource có thể chỉ là thiếu RBAC, không chứng minh resource không tồn tại. Không tự cấp quyền cluster-admin hoặc sửa resource sản xuất để “xác minh nhanh”.

## 12. Checklist trước khi dùng canary hoặc blue-green ở production

1. **Định nghĩa rõ version:** image digest, commit Git, manifest release, config và DB migration tương ứng.
2. **Chọn một cơ chế routing chính:** Service selector, Gateway, ingress hay mesh; biết chính xác nơi quyết định traffic.
3. **Kiểm tra selector/hostname/port:** stable và canary không bị chọn nhầm; preview backend truy cập đúng bản.
4. **Bảo đảm readiness và startup:** Pod mới nhận traffic chỉ khi thực sự phục vụ được; liveness không restart nhầm khi tải cao.
5. **Dự toán capacity:** blue+green hoặc stable+canary cùng chạy, tính CPU/RAM, quota, surge, HPA và node placement.
6. **Thiết kế dữ liệu cùng sống:** schema/database/event/session/cache tương thích trong thời gian hai version hoạt động.
7. **Có quality gate rõ:** metric, khoảng quan sát, mức sample tối thiểu, ngưỡng promote/hold/abort, phân công phê duyệt.
8. **Kiểm chứng từ client thật:** không chỉ dựa vào `kubectl get pods` hoặc giả định Service selector đã hội tụ ngay tức thì.
9. **Chuẩn bị rollback nhiều lớp:** traffic rule, workload, config, dữ liệu, kết nối dài và phương án roll forward khi cần.
10. **Chạy thử ở staging:** diễn tập failed readiness, 503 ở Gateway, quota thiếu, mất dependency và sai định tuyến.
11. **Quan sát và audit:** lưu bản ghi ai đổi weights/selector lúc nào, image digest đang active và metric trước/sau cutover.
12. **Dọn đúng thời điểm:** retire stable/blue cũ chỉ khi đủ tự tin; tránh xóa vội nhóm dự phòng hoặc PVC chưa có backup.

## 13. Câu hỏi tự kiểm tra

1. Vì sao một Deployment có 3 Pod cũ và 1 Pod mới trong RollingUpdate **không tự tương đương** canary 25% request?
2. Deployment có thể tự từ chối promote khi p95 latency của ứng dụng tăng vượt ngưỡng không? Thành phần bổ sung nào cần tham gia?
3. Phân biệt **blue-green cutover** qua `Service.spec.selector` với **canary weighted routing** qua `HTTPRoute.spec.rules[].backendRefs`.
4. Nếu Gateway API chưa được cài hoặc không có controller, manifest `HTTPRoute` sẽ gặp những vấn đề gì?
5. Một HTTPRoute có weight blue=95, green=5. Có phải đúng 5 trong mọi nhóm 100 request sẽ tới green không? Vì sao?
6. Khi chuyển `web-live` từ blue sang green, revision của Deployment blue/green có bắt buộc tăng không?
7. Vì sao `kubectl port-forward service/web-live` không phải cách kiểm chứng đáng tin cậy cho một cutover vừa diễn ra?
8. Rollback traffic về blue có hoàn tác database migration do green thực hiện không?
9. Khi giữ cả blue và green, rủi ro nào có thể xảy ra về node capacity, PVC và kết nối dài?
10. HPA thay số replica canary có nghĩa tỷ lệ traffic canary từ 5% sẽ tự tăng theo không, nếu Gateway đang giữ weight cố định?
11. Nếu Pod green Ready nhưng HTTPRoute chưa `Accepted` hoặc `ResolvedRefs`, nên điều tra ở lớp nào trước?
12. Một release tăng lỗi 5xx từ cả stable và canary cùng lúc. Vì sao cần điều tra dependency chung trước khi cho rằng canary là nguyên nhân?

**Gợi ý trả lời:** (1) Tỷ lệ Pod không bảo đảm tỷ lệ request; còn phụ thuộc connection, readiness và thuật toán proxy. (2) Không; cần metric/SLI, quality gate, controller/pipeline/người vận hành. (3) Service selector chuyển nhóm backend active; HTTPRoute có thể chia traffic theo weight. (4) API có thể không nhận Kind, controller không lập trình dataplane hoặc route không gắn được Gateway. (5) Không, weight là mục tiêu trên nhiều request và chịu ảnh hưởng mẫu/triển khai. (6) Không; Service riêng thay đổi không sửa Pod template. (7) Port-forward có thể gắn với một Pod được chọn trước khi Service đổi. (8) Không. (9) Thiếu quota/node, volume mount không tương thích, session/connection draining. (10) Không nếu route weight giữ nguyên; replica và traffic là hai vòng điều khiển khác nhau. (11) Gateway listener, reference, hostname, controller và routing. (12) Dependency chung có thể gây cả hai nhóm lỗi; cần so sánh telemetry trước khi kết luận.

**Ghi nhớ:** **Deployment/ReplicaSet quản lý Pod theo trạng thái mong muốn; canary và blue-green còn cần điều khiển đường traffic, xác minh chất lượng, quyết định promote/abort và kế hoạch rollback nhiều lớp.** Canary chuyển một phần request có đo lường; blue-green giữ hai nhóm rồi chuyển backend active. Để triển khai an toàn, hãy đánh giá **Pod Ready → Service endpoint → Gateway/LB routing → SLO/nghiệp vụ → dữ liệu và khả năng phục hồi**, không chỉ nhìn rollout đã hoàn tất.
