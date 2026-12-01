# Xây dựng hai môi trường Blue-Green và diễn tập đổi tuyến rồi quay lui

Trong capstone này, bạn sẽ dựng hai phiên bản ứng dụng chạy song song: **Blue** là phiên bản đang phục vụ, **Green** là phiên bản mới đang được kiểm tra. Cả hai có deployment, Pod và endpoint riêng; người dùng truy cập qua một Service ổn định. Khi Green đã vượt qua health check, smoke test và kiểm tra capacity, bạn đổi selector/routing của Service để request mới đi tới Green. Sau đó bạn diễn tập quay lại Blue và thu thập bằng chứng cho thấy việc chuyển tuyến, phục hồi và tương thích dữ liệu đạt mục tiêu.

Blue-Green thường giúp cutover nhanh và có đường quay lui rõ vì pool cũ có thể được giữ lại. Đổi lại, hệ thống cần đủ tài nguyên cho hai môi trường cùng tồn tại, và việc giữ Blue không tự bảo đảm rollback an toàn nếu Green đã thay đổi schema hoặc dữ liệu theo cách Blue không đọc được. Capstone vì thế kiểm tra cả traffic routing, health, capacity, side effect, data compatibility, observation và rollback.

Lab dùng Kubernetes namespace riêng và một HTTP echo service để bạn có thể quan sát rõ version nhận request. Các lệnh chỉ tác động namespace `bg-lab`. Khi áp dụng vào cloud, cùng một quy trình có thể dùng hai target group/backend pool và một listener/routing rule ổn định.

## Kết quả cần đạt

Hoàn thành capstone khi bạn có thể:

1. Tạo hai Deployment Blue và Green độc lập, có version label và health checks.
2. Tạo một Service ổn định ban đầu chỉ route tới Blue.
3. Xác minh Green healthy và đủ capacity trước cutover.
4. Đổi routing sang Green mà không đổi địa chỉ Service mà client sử dụng.
5. Chứng minh request mới tới Green bằng endpoint state và response thực tế.
6. Quan sát error, latency, target health, resource usage và traffic distribution sau cutover.
7. Diễn tập rollback về Blue và đo thời gian phục hồi.
8. Giải thích điều kiện database, session, cache, queue và background job cần có để rollback an toàn.
9. Lưu release evidence, quyết định cutover/rollback và giới hạn của bài lab.

## 1. Kịch bản và kiến trúc

### 1.1. Kịch bản

Một dịch vụ `storefront` đang chạy phiên bản `blue-v1`. Nhóm chuẩn bị phiên bản `green-v2` có thay đổi ứng dụng. Mục tiêu là đưa Green lên production-like environment, kiểm tra mà không làm thay đổi response của người dùng, sau đó chuyển Service sang Green. Nếu health hoặc business gate fail, Service phải được chuyển lại Blue.

Trong lab, nội dung response của ứng dụng thể hiện version:

- Blue trả về `BLUE release v1`.
- Green trả về `GREEN release v2`.

Hai Deployment chạy song song. Service `storefront` giữ nguyên tên và port; chỉ selector `track` được đổi.

### 1.2. Sơ đồ kiến trúc

```mermaid
flowchart TD
    U[Client / Smoke Test] --> S[Stable Service: storefront]
    S -->|selector track=blue| B[Blue Deployment v1]
    S -.->|sau cutover track=green| G[Green Deployment v2]
    B --> BP[Blue Pods]
    G --> GP[Green Pods]
```

Service là điểm vào ổn định. Trước cutover, selector trỏ tới Blue. Sau cutover, selector trỏ tới Green. Blue vẫn chạy trong rollback window để có thể chuyển tuyến trở lại.

### 1.3. Luồng thực hiện

```mermaid
sequenceDiagram
    participant O as Operator / Pipeline
    participant S as Service storefront
    participant B as Blue v1
    participant G as Green v2
    participant C as Client
    C->>S: Request trước cutover
    S->>B: Route tới Blue
    B-->>C: BLUE release v1
    O->>G: Deploy và kiểm tra Green
    O->>G: Readiness + smoke + capacity gate
    O->>S: Đổi selector sang Green
    C->>S: Request sau cutover
    S->>G: Route tới Green
    G-->>C: GREEN release v2
    Note over O,B: Giữ Blue trong rollback window
    O->>S: Rollback selector về Blue nếu gate fail
    C->>S: Request sau rollback
    S->>B: Route về Blue
    B-->>C: BLUE release v1
```

## 2. Phạm vi, điều kiện và nguyên tắc an toàn

### 2.1. Phạm vi lab

- Kubernetes cluster mà bạn được phép tạo namespace và workload.
- Namespace riêng: `bg-lab`.
- Một Service ổn định: `storefront`.
- Hai Deployment: `storefront-blue` và `storefront-green`.
- Mỗi Deployment có hai replica để minh họa capacity và readiness.
- Container mẫu `hashicorp/http-echo:1.0.0` chỉ trả về chuỗi version.

Không kết nối lab này tới database, payment, email hoặc webhook production. Nếu thực hiện trong cloud account thật, dùng project/subscription/VPC và credential sandbox được cấp cho lab.

### 2.2. Điều kiện trước khi chạy

- Có `kubectl` và quyền truy cập cluster test.
- Context hiện tại đúng cluster được phép dùng.
- Có đủ quota CPU/memory cho tối thiểu bốn Pod nhỏ.
- Có thể chạy `kubectl port-forward` từ máy local.
- Đã hiểu Service selector, Deployment selector và readiness probe.

Xác minh context trước khi tạo resource:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

Nếu context không đúng môi trường lab, dừng lại và chuyển context theo quy trình của bạn. Không chạy manifest vào namespace production.

### 2.3. Các nguyên tắc cần giữ

1. Không cutover khi Green chưa Ready đủ replica.
2. Không xóa Blue ngay sau cutover; giữ nó trong rollback window đã định.
3. Không chạy hai bộ background worker cùng ghi side effect nếu chưa có fencing/idempotency.
4. Không chạy destructive database migration trước khi rollback compatibility được chứng minh.
5. Đổi routing phải có quan sát target/endpoint thực tế, không chỉ dựa vào lệnh patch trả về thành công.
6. Nếu telemetry thiếu hoặc không xác định được version đang nhận request, trạng thái là Hold.

## 3. Chuẩn bị manifest Blue-Green

Tạo file `blue-green-lab.yaml` trong thư mục làm việc của bạn với nội dung sau. File này chỉ là artifact lab; không áp dụng vào namespace khác.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bg-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-blue
  namespace: bg-lab
  labels:
    app: storefront
    track: blue
spec:
  replicas: 2
  selector:
    matchLabels:
      app: storefront
      track: blue
  template:
    metadata:
      labels:
        app: storefront
        track: blue
        version: v1
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: hashicorp/http-echo:1.0.0
          args:
            - "-listen=:8080"
            - "-text=BLUE release v1"
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 1
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-green
  namespace: bg-lab
  labels:
    app: storefront
    track: green
spec:
  replicas: 2
  selector:
    matchLabels:
      app: storefront
      track: green
  template:
    metadata:
      labels:
        app: storefront
        track: green
        version: v2
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: hashicorp/http-echo:1.0.0
          args:
            - "-listen=:8080"
            - "-text=GREEN release v2"
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 1
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: storefront
  namespace: bg-lab
spec:
  type: ClusterIP
  selector:
    app: storefront
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
```

Image mẫu giúp lab quan sát version qua response. Trong hệ thống thật, thay bằng image immutable theo digest, có SBOM/provenance và đã qua pipeline kiểm thử. Không dùng tag mutable làm bằng chứng release identity.

### 3.1. Kiểm tra manifest trước khi apply

```bash
kubectl apply --dry-run=server -f blue-green-lab.yaml
```

Nếu cluster không hỗ trợ server-side dry-run, dùng validation phù hợp với phiên bản Kubernetes. Đọc lại manifest và xác minh namespace, selectors, image, ports, probes và resource requests trước khi apply.

### 3.2. Tạo hai môi trường

```bash
kubectl apply -f blue-green-lab.yaml
kubectl -n bg-lab rollout status deployment/storefront-blue
kubectl -n bg-lab rollout status deployment/storefront-green
```

Kiểm tra Pod và label:

```bash
kubectl -n bg-lab get deployments,pods -l app=storefront -L track,version -o wide
```

Kết quả mong đợi: hai Deployment có `2/2` available replica, Pod Blue mang `track=blue`, Pod Green mang `track=green`. Nếu Pod chưa Ready, kiểm tra `describe`, event, image pull và probe trước khi đi tiếp.

## 4. Xác minh Blue đang phục vụ và Green đang tách biệt

### 4.1. Kiểm tra Service selector

```bash
kubectl -n bg-lab get service storefront -o yaml
```

Trước cutover, selector phải có cả `app: storefront` và `track: blue`. Service không chọn Green.

### 4.2. Kiểm tra EndpointSlice

```bash
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
```

Các endpoint Ready của Service phải thuộc Pod Blue. Có thể xem chi tiết:

```bash
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o yaml
```

EndpointSlice cho biết endpoint và condition mà Kubernetes công bố cho Service. Nếu dùng ingress, service mesh hoặc cloud load balancer, cần xác minh thêm các lớp routing đó; EndpointSlice update không chứng minh mọi proxy đã nhận thay đổi.

### 4.3. Gọi Stable Service

Mở port-forward trong terminal thứ nhất:

```bash
kubectl -n bg-lab port-forward service/storefront 8080:80
```

Trong terminal thứ hai, gửi request:

```bash
curl -i http://127.0.0.1:8080/
```

Trên Windows PowerShell có thể dùng `curl.exe` hoặc `Invoke-WebRequest`. Response mong đợi chứa `BLUE release v1`.

### 4.4. Kiểm tra trực tiếp Green trước khi cutover

Mở port-forward trực tiếp tới Deployment Green ở một terminal khác:

```bash
kubectl -n bg-lab port-forward deployment/storefront-green 18080:8080
```

Gửi request:

```bash
curl -i http://127.0.0.1:18080/
```

Response phải chứa `GREEN release v2`. Bước này xác minh candidate riêng; nó không thay thế kiểm tra qua Stable Service sau cutover.

## 5. Gate trước cutover

Không chuyển tuyến chỉ vì Deployment đã apply thành công. Ghi lại bằng chứng trước khi đổi selector.

### 5.1. Gate kỹ thuật

- [ ] Blue còn `2/2` replica Ready.
- [ ] Green có `2/2` replica Ready.
- [ ] Readiness và liveness probe hoạt động đúng.
- [ ] Green trả đúng version marker khi gọi trực tiếp.
- [ ] Stable Service vẫn chọn Blue.
- [ ] EndpointSlice Stable chỉ có endpoint Blue Ready.
- [ ] Không có image pull error, crash loop hoặc warning event chưa xử lý.

### 5.2. Gate capacity

Lab có hai Pod mỗi môi trường, nên tổng cộng bốn Pod. Trước cutover, cluster cần đủ CPU/memory cho cả hai pool. Trong production, cần tính capacity Green cho toàn bộ traffic dự kiến sau cutover, cộng headroom cho peak load và một instance/zone failure nếu yêu cầu.

Không suy ra Green đủ capacity chỉ từ việc hai Pod Ready. Cần load test hoặc benchmark theo request mix, concurrency, DB connection, cache warm-up và dependency capacity.

Có thể dùng mô hình đơn giản:

\[
C_{green} \times u_{max} \ge D_{peak}
\]

Trong đó `C_green` là capacity đo được của pool Green, `u_max` là utilization ceiling đã kiểm chứng và `D_peak` là demand peak dự kiến sau cutover. Khi hai pool cùng chạy:

\[
C_{cluster} \ge C_{blue} + C_{green} + C_{reserve}
\]

Ví dụ Blue cần 8 Pod để đáp ứng peak demand và Green cũng cần 8 Pod ở cùng mức tải. Trong rollback window, cluster cần đủ capacity cho 16 Pod cộng reserve, trừ khi có chiến lược scale/placement đã được kiểm chứng. Chi phí overlap có thể ước lượng bằng `C_green × hourly_rate × overlap_hours`; chưa bao gồm LB, network, storage và nhân lực vận hành.

### 5.3. Gate data compatibility

Nếu Blue và Green dùng cùng database hoặc message schema, xác minh:

- Blue tiếp tục đọc/ghi được schema sau khi expand.
- Green đọc được dữ liệu cũ và mới.
- Không chạy destructive migration trong rollback window.
- Cache key/serialization/session format tương thích.
- Event/message producer và consumer cũ/mới có thể cùng tồn tại.
- Background worker không chạy side effect trùng.
- Có reconciliation và kế hoạch roll-forward nếu rollback code không còn an toàn.

Lab echo không có database; đây là gate bắt buộc khi chuyển mô hình sang ứng dụng thật.

### 5.4. Gate vận hành

- [ ] Dashboard có release/version dimension.
- [ ] Có synthetic request và alert cho error/latency.
- [ ] Có người/automation chịu trách nhiệm quan sát sau cutover.
- [ ] Rollback selector/route đã được chuẩn bị và kiểm thử cú pháp.
- [ ] Blue vẫn còn healthy và chưa bị scale down.
- [ ] Có rollback window và tiêu chí kết thúc window.

Nếu bất kỳ gate bắt buộc nào chưa đạt, giữ routing ở Blue và điều tra.

## 6. Cutover từ Blue sang Green

### 6.1. Ghi lại trạng thái trước thay đổi

```bash
kubectl -n bg-lab get service storefront -o jsonpath='{.spec.selector}'
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
kubectl -n bg-lab get pods -l app=storefront -L track,version
```

Lưu output cùng timestamp và release ID. Ghi desired state trước cutover là `track=blue`.

### 6.2. Đổi selector sang Green

```bash
kubectl -n bg-lab patch service storefront --type merge \
  -p '{"spec":{"selector":{"app":"storefront","track":"green"}}}'
```

Patch này thay selector map, vì vậy phải giữ cả `app` và `track`. Nếu chỉ patch `track` bằng cách vô tình ghi đè selector, Service có thể chọn sai Pod hoặc không có endpoint.

### 6.3. Xác minh cutover

```bash
kubectl -n bg-lab get service storefront -o yaml
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
kubectl -n bg-lab get pods -l app=storefront -L track,version
```

Mở lại port-forward Service nếu phiên port-forward cũ vẫn gắn với Pod Blue:

```bash
kubectl -n bg-lab port-forward service/storefront 8080:80
```

Gửi nhiều request:

```bash
curl -i http://127.0.0.1:8080/
```

Response mới phải chứa `GREEN release v2`. Lặp lại request để kiểm tra ổn định. Trong môi trường có nhiều replica, không yêu cầu mọi request phải tới cùng một Pod; yêu cầu là mọi endpoint phục vụ qua Service thuộc đúng pool Green sau khi propagation hoàn tất.

### 6.4. Hiểu đúng thời điểm cutover

Kubernetes cập nhật EndpointSlice và các thành phần proxy cần thời gian nhận trạng thái mới. Connection đã mở, HTTP keep-alive, HTTP/2 stream hoặc sticky session có thể tiếp tục gắn với đường cũ trong một khoảng thời gian. Vì vậy:

- Selector đổi thành công là desired routing state đã thay đổi.
- EndpointSlice mới cho thấy endpoint được công bố.
- Request thực tế theo version cho thấy routing đã hội tụ.
- Connection cũ có thể cần drain theo protocol và timeout.

Với cloud LB, tương tự cần poll target health và đo traffic thực tế; API cập nhật listener trả thành công không chứng minh mọi client đã chuyển ngay.

## 7. Quan sát sau cutover

### 7.1. Metrics cần theo dõi

| Chỉ số | Mục đích | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Healthy endpoint/target count | Xác nhận Green đủ target phục vụ | Endpoint rỗng hoặc giảm dưới minimum |
| Request rate theo version | Xác nhận traffic tới Green | Green không nhận traffic hoặc Blue còn nhận request mới ngoài policy |
| 4xx/5xx/timeout | Đo lỗi người dùng | Tăng so với baseline hoặc vượt hard threshold |
| p95/p99 latency | Đo trải nghiệm và tail latency | Regression vượt SLO/budget |
| CPU/memory | Kiểm tra capacity | Saturation, OOM hoặc throttling |
| DB/cache/queue metrics | Phát hiện shared dependency impact | Connection exhaustion, lock, lag hoặc backlog tăng |
| Business invariant | Kiểm tra kết quả nghiệp vụ | Duplicate, amount mismatch hoặc sai trạng thái |
| Version/digest | Xác minh artifact đang phục vụ | Version hoặc digest không đúng release |

### 7.2. Observation window

Chọn observation window theo SLO và traffic, không dùng một thời lượng mặc định cho mọi hệ thống. Cửa sổ cần đủ:

- Minimum duration.
- Minimum request/message sample.
- Route, region và cohort coverage.
- Cache warm-up và chu kỳ nghiệp vụ liên quan.
- Telemetry freshness.

Nếu traffic thấp hoặc route critical chưa có đủ mẫu, trạng thái là Hold. Không coi dashboard không có lỗi trong một mẫu rất nhỏ là bằng chứng candidate an toàn.

Nếu cần tính thời gian đạt sample floor:

\[
T_{samples} = \frac{N_{required}}{R_{green}}
\]

Trong đó `N_required` là số request hợp lệ tối thiểu và `R_green` là tốc độ request Green thực nhận. Observation tối thiểu phải đáp ứng cả sample floor, duration và coverage; không dùng thời gian cấu hình routing làm đại diện cho thời gian Green thực sự nhận traffic.

### 7.3. Quality gate sau cutover

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| `PASS` | Green healthy, SLO/business gates đạt, đủ sample và telemetry fresh | Tiếp tục quan sát trong rollback window |
| `WARN` | Regression nhỏ trong tolerance hoặc có tín hiệu cần review | Giữ Green, không kết thúc rollback window; đánh giá owner |
| `HOLD` | Thiếu sample, telemetry stale hoặc chưa bao phủ chu kỳ | Không scale down Blue, chờ thêm bằng chứng |
| `FAIL` | Hard threshold hoặc business invariant critical vi phạm | Rollback/contain theo runbook |
| `UNKNOWN` | Không xác định được version/routing hoặc evaluator lỗi | Không promote; khôi phục telemetry |

Không để latency tốt bù cho payment mismatch hoặc lỗi phân quyền. Critical business/security gate phải độc lập.

### 7.4. Lệnh quan sát trong lab

```bash
kubectl -n bg-lab get pods -l app=storefront -L track,version -o wide
kubectl -n bg-lab top pods -l app=storefront
kubectl -n bg-lab get events --sort-by=.lastTimestamp
kubectl -n bg-lab describe service storefront
kubectl -n bg-lab logs -l app=storefront,track=green --all-containers=true --since=10m
```

`kubectl top` cần Metrics Server hoạt động; nếu cluster không cung cấp metrics, ghi rõ giới hạn và dùng nguồn quan sát khác. HTTP echo sample không phát ra access log nghiệp vụ phong phú, nên trong ứng dụng thật hãy dùng access log/trace và metric có label version để xác minh traffic.

## 8. Diễn tập rollback từ Green về Blue

### 8.1. Rollback chủ động

Sau khi xác minh cutover, thực hiện một lần quay lui có kiểm soát để chứng minh đường routing ngược hoạt động. Giữ cả hai Deployment chạy.

Đổi selector về Blue:

```bash
kubectl -n bg-lab patch service storefront --type merge \
  -p '{"spec":{"selector":{"app":"storefront","track":"blue"}}}'
```

Xác minh selector và EndpointSlice:

```bash
kubectl -n bg-lab get service storefront -o yaml
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
```

Gửi request qua Stable Service; response mong đợi là `BLUE release v1`. Ghi thời gian từ lúc quyết định rollback tới khi synthetic check và business check trở lại pass. Đó mới là recovery time; thời gian chạy lệnh patch đơn thuần không phải RTO.

### 8.2. Diễn tập rollback khi Green mất readiness

Trong namespace lab, có thể mô phỏng candidate không còn capacity bằng cách scale Green về 0:

```bash
kubectl -n bg-lab scale deployment/storefront-green --replicas=0
kubectl -n bg-lab get pods -l app=storefront -L track
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
```

Nếu Service đang chọn Green, endpoint có thể rỗng và request sẽ fail trong lab. Ngay lập tức chuyển selector về Blue bằng lệnh rollback ở trên, sau đó xác minh request trả `BLUE release v1`. Đây là fault injection trong môi trường lab để kiểm tra phát hiện và phục hồi; không thực hiện kiểu này trên production.

Khôi phục Green về hai replica sau khi hoàn tất diễn tập:

```bash
kubectl -n bg-lab scale deployment/storefront-green --replicas=2
kubectl -n bg-lab rollout status deployment/storefront-green
```

### 8.3. Đo thời gian phục hồi

Ghi các mốc:

| Mốc | Nội dung |
| --- | --- |
| `t_failure` | Candidate bắt đầu không đạt health/business gate |
| `t_detect` | Alert/synthetic test phát hiện |
| `t_decision` | Người/automation quyết định rollback |
| `t_route_change` | Service/LB route được đổi về Blue |
| `t_endpoint_ready` | Endpoint Blue được công bố/healthy |
| `t_service_recovered` | Synthetic và business checks đạt lại |

\[
T_{recovery} = t_{service\ recovered} - t_{failure}
\]

Nếu RTO mục tiêu là 5 phút, thời gian đo tới `t_service_recovered` phải nhỏ hơn hoặc bằng 5 phút. Không dừng đồng hồ khi routing command vừa trả thành công.

## 9. Tương thích dữ liệu trong rollback window

### 9.1. Vì sao giữ Blue không đủ?

Blue-Green có thể giữ Blue chạy nhưng Green vẫn ghi vào database hoặc phát event. Nếu Green đổi schema theo cách Blue không hiểu, rollback traffic về Blue có thể khiến ứng dụng lỗi hoặc đọc sai dữ liệu.

Rollback an toàn cần cả:

- Blue còn healthy và đủ capacity.
- Routing có thể chuyển về Blue.
- Schema/data vẫn đọc được bởi Blue.
- Event/message mới vẫn tương thích consumer cũ hoặc có adapter.
- Cache/session state không phụ thuộc riêng Green.
- Side effect đã phát sinh có thể đối soát.

### 9.2. Expand-migrate-contract

Một trình tự migration tương thích thường là:

1. **Expand:** thêm cột/bảng/field mới theo cách Blue vẫn hoạt động.
2. **Deploy Green compatible:** Green đọc được schema cũ và mới.
3. **Dual-write/backfill nếu cần:** có checkpoint, idempotency và reconciliation.
4. **Switch reads:** chuyển đọc sang field mới sau khi dữ liệu đã sẵn sàng.
5. **Observe rollback window:** Blue vẫn đọc được dữ liệu Green ghi.
6. **Contract:** chỉ xóa field cũ sau khi rollback window kết thúc và mọi consumer cũ đã dừng.

Không thực hiện contract migration trước khi quyết định đã đóng rollback window.

### 9.3. Session và cache

- Lưu session bên ngoài Pod/VM nếu cần giữ session khi cutover.
- Dùng cache key/version namespace để Blue và Green không ghi đè format không tương thích.
- Token/session format phải được cả hai version hiểu trong thời gian overlap.
- Có policy cho sticky session và connection dài.

### 9.4. Queue và background workers

Hai web pool có thể cùng tồn tại, nhưng không có nghĩa hai worker pool được phép cùng xử lý một side effect. Cần:

- Chỉ một version active consumer cho một queue, hoặc có partition/ownership rõ.
- Dùng lease/fencing token và idempotency để ngăn xử lý trùng.
- Dừng poll message mới trước khi drain worker cũ.
- Checkpoint/ack đúng thời điểm.
- Xác minh message schema mới tương thích với consumer cũ khi rollback.
- Không bật scheduler/cron ở cả Blue và Green nếu job không idempotent.

### 9.5. Điều kiện kết thúc rollback window

Chỉ scale down/xóa Blue khi:

- Green ổn định qua observation window và chu kỳ nghiệp vụ cần thiết.
- SLO và business invariant pass.
- Data reconciliation hoàn tất.
- Không còn worker/message cần Blue xử lý.
- Schema đã ở trạng thái không cần quay lại Blue, hoặc đã có recovery plan mới.
- Release artifact/config của Blue vẫn được lưu để redeploy nếu cần.

## 10. Triển khai tương đương trên cloud load balancer

### 10.1. Hai target group và một entry point ổn định

Trong cloud, Blue và Green thường là hai backend pool/target group riêng. Listener, ingress hoặc routing rule giữ endpoint ổn định cho client. Cutover đổi forward action từ Blue sang Green; rollback đổi ngược lại.

```mermaid
flowchart LR
    C[Client] --> L[Stable Listener / DNS / Gateway]
    L -->|Blue 100% trước cutover| TB[Blue Target Group]
    L -.->|Green 100% sau cutover| TG[Green Target Group]
    TB --> B[Blue instances]
    TG --> G[Green instances]
```

### 10.2. Trình tự cloud

1. Tạo Green instance group/VMs từ image/template revision đã pin.
2. Đăng ký Green vào target group riêng.
3. Chờ health check pass và warm-up.
4. Chạy smoke test trực tiếp vào Green trong phạm vi được phép.
5. Xác minh capacity, security group/firewall, secret và dependency.
6. Đổi listener/routing rule sang Green hoặc chuyển weight theo policy.
7. Theo dõi access log, target health và request distribution.
8. Giữ Blue trong rollback window.
9. Nếu gate fail, đổi routing về Blue và xác minh recovery.
10. Chỉ scale down Blue sau khi hết rollback window và data gate pass.

### 10.3. DNS cutover cần lưu ý

Nếu dùng DNS để chuyển Blue/Green, client resolver và connection có thể giữ cache theo TTL hoặc keep-alive. Đổi record không làm mọi client chuyển ngay. Với cutover cần kiểm soát chặt, listener/weighted routing thường cho phép quan sát và điều khiển rõ hơn; nếu dùng DNS, cần đo residual traffic và giữ Blue đủ lâu.

### 10.4. Weighted routing

Một số LB hỗ trợ chia traffic giữa Blue và Green theo weight. Đây có thể là bước chuyển tiếp hoặc Canary, không còn là cutover Blue-Green thuần 100/0 ngay lập tức. Nếu dùng weight, phải đo actual distribution, sample, observation và quy định rõ khi nào Green đạt 100%.

Tên API và target state khác nhau theo AWS, Azure, Google Cloud và LB tự quản lý. Dùng tài liệu của provider để xác định deregistration delay, connection draining, slow start và target health semantics.

## 11. So sánh Blue-Green với các chiến lược còn lại

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Chuyển đổi | Dừng cũ rồi chạy mới | Thay theo batch | Chuẩn bị pool mới rồi cutover | Tăng dần traffic candidate |
| Downtime | Có thể có nếu không có pool dự phòng | Thấp nếu capacity/readiness tốt | Có thể rất thấp nếu cutover và routing tốt | Thấp khi routing đúng |
| Tài nguyên overlap | Thấp | Thấp-vừa | Cao, có thể gần hai pool | Vừa, tùy candidate size |
| Blast radius | Có thể rộng | Giới hạn theo batch | Có thể rộng tại cutover | Nhỏ ban đầu, tăng theo stage |
| Rollback | Redeploy bản cũ | Rollback batch/revision | Chuyển route về pool cũ | Giảm weight về Stable |
| Bằng chứng chính | Downtime/startup/recovery | Capacity/mixed-version/batch | Green readiness/cutover/Blue rollback-ready | Candidate-vs-Stable/sample/traffic share |

Blue-Green phù hợp khi cần đổi tuyến nhanh, có đủ tài nguyên giữ hai pool và có data compatibility. Nếu không đủ capacity, Rolling Update có thể kinh tế hơn. Nếu muốn giới hạn exposure trước khi chuyển toàn bộ, Canary phù hợp hơn. Recreate có thể chấp nhận được khi downtime được phép và cần tối giản tài nguyên.

## 12. Bảng kiểm acceptance criteria

Capstone chỉ đạt khi các tiêu chí bắt buộc sau có evidence:

| Hạng mục | Tiêu chí chấp nhận | Evidence |
| --- | --- | --- |
| Hai môi trường | Blue và Green có Deployment/replica độc lập | `kubectl get deployments,pods` |
| Stable entry point | Service giữ nguyên tên/port | Service YAML trước và sau |
| Initial routing | Trước cutover, Service chọn Blue | Selector + EndpointSlice + response Blue |
| Green readiness | Green đủ replica healthy | Rollout status + Pod conditions |
| Pre-cutover smoke | Green trả đúng response/version | Request trực tiếp Green |
| Cutover | Service/Listener chuyển sang Green | Routing config + endpoint/target state |
| Actual traffic | Request mới tới Green | Response marker, access log hoặc version metric |
| Observation | SLO, capacity và business gate đạt | Dashboard/evidence snapshot |
| Rollback | Route quay về Blue trong RTO | Timestamp và request response Blue |
| Data safety | Schema/session/queue tương thích | Migration/contract/reconciliation evidence hoặc ghi rõ lab không có DB |
| Rollback window | Blue giữ đủ lâu, không bị scale down sớm | Deployment/target state và decision record |
| Cleanup | Resource chỉ xóa sau khi evidence được lưu | Namespace/resource inventory |

### 12.1. Kết quả Pass/Hold/Fail

- **PASS:** mọi gate bắt buộc đạt; cutover và rollback đã được diễn tập; evidence đủ.
- **HOLD:** thiếu sample, telemetry, data compatibility hoặc chưa đo được recovery time.
- **FAIL:** routing sai, Green không healthy, business invariant sai, rollback không đạt RTO hoặc side effect không được kiểm soát.

Không dùng trạng thái Deployment `Available` hoặc `rollout complete` làm tiêu chí duy nhất.

## 13. Evidence report cần nộp

Tạo một báo cáo thực hành với các mục:

1. **Environment:** cluster/context, namespace, thời điểm và người thực hiện.
2. **Release identity:** Blue version/digest, Green version/digest, manifest revision.
3. **Architecture:** sơ đồ hai pool và stable routing point.
4. **Pre-cutover evidence:** Pod/Deployment status, readiness, selector, EndpointSlice và smoke response.
5. **Cutover evidence:** selector/listener trước-sau, target health, actual request response và timestamp.
6. **Observation:** error/latency, resource usage, dependency health, sample/window và business checks.
7. **Rollback evidence:** trigger, decision, route change, service recovery timestamp và RTO.
8. **Data compatibility:** schema/session/cache/queue/worker assessment; nêu rõ phần nào lab không mô phỏng.
9. **Cost/capacity:** tài nguyên Blue+Green, headroom và thời gian giữ rollback pool.
10. **Decision:** Pass/Hold/Fail, giới hạn bằng chứng và đề xuất trước production.

### 13.1. Mẫu decision record

```yaml
blueGreenExercise:
  service: storefront
  environment: lab
  namespace: bg-lab
  blue:
    deployment: storefront-blue
    version: v1
    readyReplicas: 2
  green:
    deployment: storefront-green
    version: v2
    readyReplicas: 2
  routing:
    stableService: storefront
    before: track=blue
    after: track=green
    rollback: track=blue
  checks:
    greenReadiness: PASS
    preCutoverSmoke: PASS
    cutoverRouting: PASS
    postCutoverSmoke: PASS
    rollbackRouting: PASS
    dataCompatibility: NOT_APPLICABLE_IN_ECHO_LAB
  recovery:
    startedAt: "<UTC timestamp>"
    recoveredAt: "<UTC timestamp>"
    measuredRtoSeconds: "<measured value>"
  decision: PASS
```

Đây là mẫu điền, không phải kết quả đã thực hiện. Thay placeholder bằng dữ liệu đo được. Với ứng dụng có database hoặc worker, `dataCompatibility` không được đánh dấu `NOT_APPLICABLE`.

## 14. Dọn dẹp lab

Chỉ dọn dẹp sau khi đã lưu manifest, output, evidence report và kết quả rollback. Xác minh đúng namespace:

```bash
kubectl get namespace bg-lab
kubectl delete namespace bg-lab
```

Lệnh xóa namespace sẽ xóa toàn bộ resource trong `bg-lab`. Không đổi namespace trong lệnh nếu chưa xác minh phạm vi. Nếu muốn giữ lại để review, không chạy bước cleanup.

## 15. Bài tập mở rộng

### Bài tập 1 — Green không Ready

Green chỉ có 1/2 replica Ready nhưng người vận hành muốn cutover. Hãy giải thích vì sao cần Hold và liệt kê evidence cần kiểm tra.

**Gợi ý:** capacity và redundancy chưa đạt gate; kiểm tra Pod events, readiness, resource, image pull, EndpointSlice và failure domain. Không đổi selector khi Green chưa đạt minimum healthy capacity.

### Bài tập 2 — Selector đã đổi nhưng request vẫn tới Blue

Service selector đã là `track=green`, nhưng một số request qua client cũ vẫn nhận `BLUE release v1`. Hãy nêu các nguyên nhân có thể và cách phân biệt.

**Gợi ý:** port-forward cũ có thể gắn với Pod Blue; connection keep-alive/HTTP2 còn mở; proxy/ingress/LB chưa nhận endpoint update; sticky session hoặc DNS cache. Kiểm tra EndpointSlice, access log theo target/version và tạo connection mới để thử.

### Bài tập 3 — Green đã ghi schema mới

Sau cutover, Green ghi vào cột mới mà Blue không biết. Alert buộc phải rollback. Hãy đề xuất hướng xử lý an toàn.

**Gợi ý:** giữ trạng thái và đánh giá data impact; không route về Blue một cách máy móc nếu code cũ không đọc được schema. Dùng adapter/roll-forward hoặc migration tương thích; reconciliation và backup theo recovery plan.

### Bài tập 4 — Tính capacity hai môi trường

Blue cần 8 Pod để phục vụ peak. Green cũng cần 8 Pod khi nhận 100% traffic. Cluster hiện chỉ đủ tài nguyên cho 12 Pod. Nêu các lựa chọn trước cutover.

**Gợi ý:** tăng quota/surge capacity, scale Blue/Green theo load đã đo nhưng không dưới minimum, chọn rollout strategy khác, hoặc chọn maintenance window. Không cutover Green thiếu capacity chỉ vì readiness pass.

### Bài tập 5 — Đánh giá rollback window

Green đã ổn định 20 phút nhưng batch job quan trọng chỉ chạy mỗi giờ. Có nên xóa Blue ngay không?

**Gợi ý:** chưa có evidence cho chu kỳ batch. Giữ Blue hoặc dùng kiểm thử/reconciliation tương đương và xác định risk acceptance. Rollback window phải bao phủ hành vi nghiệp vụ quan trọng, không chỉ một khoảng timer tùy ý.

## Ghi nhớ

- Blue-Green dùng hai pool độc lập và một điểm routing ổn định; cutover đổi tuyến từ Blue sang Green.
- Green phải vượt qua readiness, smoke, capacity, compatibility và observability gate trước cutover.
- Xác minh routing bằng selector/target state, endpoint và request thực tế; lệnh patch thành công chưa chứng minh mọi connection đã chuyển.
- Giữ Blue trong rollback window và đo recovery tới khi service/business check phục hồi.
- Blue còn chạy không đồng nghĩa rollback an toàn nếu Green đã thay đổi schema, event, cache hoặc side effect.
- Dùng expand-migrate-contract; chỉ contract sau khi rollback window và consumer cũ đã kết thúc.
- Web pool song song không có nghĩa worker/cron được phép cùng tạo side effect.
- Blue-Green cần tài nguyên overlap; tính capacity Green cho toàn traffic và headroom trước cutover.
- Shadow traffic có thể bổ sung bằng chứng trước cutover nhưng không thay thế Canary hoặc rollback drill.
- Kết luận capstone phải kèm evidence, timestamp, release identity, RTO và giới hạn những phần lab chưa mô phỏng.
