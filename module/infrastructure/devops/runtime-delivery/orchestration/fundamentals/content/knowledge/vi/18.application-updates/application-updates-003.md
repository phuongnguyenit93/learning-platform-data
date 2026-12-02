# Hiểu rolling update, blue-green và canary ở mức mô hình điều phối

## 1. Vì sao cần chiến lược cập nhật ứng dụng?

Một ứng dụng chạy trên Kubernetes thường có nhiều Pod cùng phục vụ traffic. Khi phát hành phiên bản mới, đội vận hành cần thay đổi image hoặc cấu hình của các Pod mà vẫn kiểm soát được thời gian gián đoạn, rủi ro lỗi và khả năng quay lại phiên bản cũ.

Ba chiến lược thường gặp là:

- **Rolling update:** thay dần các Pod cũ bằng Pod mới theo từng đợt. Phiên bản cũ và mới có thể cùng tồn tại trong thời gian chuyển tiếp.
- **Blue-green:** chuẩn bị đầy đủ môi trường phiên bản mới song song với môi trường đang phục vụ, sau đó chuyển traffic sang môi trường mới tại một thời điểm kiểm soát.
- **Canary:** đưa một phần traffic tới phiên bản mới, quan sát kết quả rồi tăng dần tỷ lệ nếu các chỉ số vẫn đạt mục tiêu.

Ba chiến lược đều cần phối hợp workload controller, readiness, Service hoặc lớp định tuyến traffic, monitoring và quy trình rollback. Điểm khác nhau nằm ở cách tạo phiên bản mới và cách chuyển request từ phiên bản cũ sang phiên bản mới.

## 2. Những thành phần Kubernetes tham gia vào một lần cập nhật

Với Deployment, người vận hành thay đổi Pod template, ví dụ đổi container image từ `orders-api:1.3.0` sang `orders-api:1.4.0`. Deployment controller nhận ra Pod template đã thay đổi và tạo một ReplicaSet mới. ReplicaSet mới tạo Pod theo template mới; ReplicaSet cũ giảm dần số Pod theo chiến lược cập nhật.

Các thành phần có vai trò khác nhau:

- **Deployment:** mô tả số replica mong muốn, Pod template, chiến lược cập nhật và lịch sử revision.
- **ReplicaSet:** duy trì số Pod của từng revision.
- **Scheduler:** chọn node cho Pod mới.
- **Kubelet và container runtime:** kéo image, tạo container, chạy probe và báo trạng thái.
- **Readiness probe:** quyết định Pod đã sẵn sàng nhận traffic hay chưa.
- **Service/EndpointSlice:** cung cấp điểm truy cập ổn định và danh sách endpoint đủ điều kiện phục vụ.
- **Ingress, Gateway API hoặc service mesh:** có thể điều khiển route hoặc tỷ lệ traffic giữa các backend.
- **Monitoring:** đo lỗi, latency, throughput và các chỉ số nghiệp vụ để quyết định tiếp tục hay rollback.

Kubernetes Deployment hỗ trợ trực tiếp rolling update và recreate. Blue-green và canary là chiến lược phát hành ở mức kiến trúc/traffic; thường cần phối hợp nhiều Deployment, Service và một lớp định tuyến hoặc progressive delivery controller.

```mermaid
flowchart TD
    A[Thay đổi Pod template / phát hành phiên bản] --> B[Deployment controller]
    B --> C[Tạo ReplicaSet mới]
    C --> D[Scheduler đặt Pod mới]
    D --> E[Kubelet chạy container và probe]
    E --> F{Pod Ready?}
    F -- Chưa --> G[Giữ lại phiên bản cũ / theo dõi lỗi]
    F -- Rồi --> H[EndpointSlice cập nhật backend]
    H --> I[Service hoặc gateway chuyển traffic]
    I --> J[Đo SLI, lỗi và latency]
    J --> K{Đạt tiêu chí phát hành?}
    K -- Có --> L[Tiếp tục rollout / tăng traffic]
    K -- Không --> M[Rollback hoặc chuyển traffic về bản cũ]
```

## 3. Rolling update: thay Pod theo từng đợt

### 3.1. Cách hoạt động

Rolling update là chiến lược mặc định của Deployment. Khi Pod template thay đổi, Deployment tạo ReplicaSet mới. Controller tăng số Pod ở ReplicaSet mới và giảm số Pod ở ReplicaSet cũ theo các giới hạn `maxSurge` và `maxUnavailable`.

- `maxSurge`: số Pod có thể vượt số replica mong muốn trong quá trình rollout.
- `maxUnavailable`: số Pod tối đa có thể không sẵn sàng trong quá trình rollout.

Hai giá trị có thể là số nguyên hoặc phần trăm. Với phần trăm, `maxSurge` được làm tròn lên và `maxUnavailable` được làm tròn xuống. Ví dụ, Deployment có ba replica với giá trị mặc định 25% thường tương ứng surge tối đa một Pod và unavailable tối đa không Pod nào.

Rolling update giữ phiên bản cũ trong lúc Pod mới khởi động. Nếu Pod mới chưa Ready, Deployment có thể dừng tiến trình cập nhật để tránh loại bỏ quá nhiều Pod cũ. Khi Pod mới Ready và thỏa `minReadySeconds`, controller mới tiếp tục các bước tiếp theo.

### 3.2. Ví dụ Deployment rolling update

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
```

Trong ví dụ, Deployment mong muốn bốn replica. Controller có thể tạo thêm tối đa một Pod vượt số replica và cho phép tối đa một Pod không sẵn sàng trong quá trình rollout. `minReadySeconds: 10` yêu cầu Pod Ready liên tục ít nhất mười giây trước khi được tính là Available cho tiến trình rollout. `progressDeadlineSeconds` đặt giới hạn thời gian tiến độ; khi vượt ngưỡng, Deployment có thể báo điều kiện `ProgressDeadlineExceeded`.

`ProgressDeadlineExceeded` là tín hiệu rollout không tiến triển đúng hạn, không tự động thực hiện rollback. Người vận hành hoặc progressive delivery controller cần quyết định dừng, sửa lỗi hay quay lại revision trước.

### 3.3. Service phân phối traffic trong rolling update

Service chọn endpoint dựa trên selector và trạng thái sẵn sàng. Trong quá trình rolling update, endpoint của Pod cũ và Pod mới có thể cùng xuất hiện nếu chúng cùng thỏa selector và Ready. Traffic được phân phối tới tập endpoint theo cơ chế mạng của cluster.

Rolling update không cung cấp tỷ lệ traffic chính xác như “5% request tới phiên bản mới”. Số Pod mới và cũ ảnh hưởng tới số endpoint, nhưng phân phối kết nối không đồng nghĩa với weighted routing theo request. Nếu cần tỷ lệ canary rõ ràng, cần thêm gateway, service mesh hoặc controller hỗ trợ progressive delivery.

### 3.4. Ưu điểm và giới hạn

**Ưu điểm:** không cần duy trì hai môi trường hoàn chỉnh; có thể cập nhật dần; phù hợp với ứng dụng stateless và phiên bản tương thích trong giai đoạn cùng tồn tại.

**Giới hạn:** phiên bản cũ và mới dùng chung selector/Service; khó kiểm soát chính xác tỷ lệ traffic; rollout phụ thuộc readiness và capacity; rollback Pod không tự hoàn tác thay đổi schema hoặc dữ liệu đã ghi.

## 4. Recreate: dừng bản cũ rồi tạo bản mới

Deployment còn hỗ trợ `strategy.type: Recreate`. Với chiến lược này, các Pod thuộc phiên bản cũ được kết thúc trước khi controller tạo Pod mới. Cách này có thể phù hợp khi hai phiên bản không thể cùng chạy, ví dụ ứng dụng dùng một tài nguyên độc quyền hoặc không hỗ trợ tương thích khi chạy song song.

```yaml
spec:
  replicas: 3
  strategy:
    type: Recreate
```

Recreate thường tạo khoảng thời gian không có Pod phục vụ. Nó đơn giản hơn trong một số trường hợp nhưng cần chấp nhận downtime hoặc có một cơ chế dự phòng ở tầng khác. Không nên chọn Recreate chỉ vì muốn phát hành dễ hơn nếu dịch vụ có yêu cầu availability cao.

## 5. Blue-green: chạy song song hai môi trường

### 5.1. Mô hình blue và green

Blue-green dùng hai nhóm workload độc lập:

- **Blue:** phiên bản hiện tại đang nhận traffic.
- **Green:** phiên bản mới được triển khai song song và kiểm tra trước khi nhận traffic chính.

Trong thời gian chuẩn bị, green có thể được kiểm tra bằng endpoint nội bộ, test route hoặc traffic thử nghiệm. Khi đã đạt điều kiện, đội vận hành chuyển route của người dùng từ blue sang green. Nếu có lỗi và phiên bản cũ vẫn tương thích với dữ liệu hiện tại, có thể chuyển route ngược về blue.

```mermaid
flowchart TD
    C[Client] --> R[Service / Gateway route]
    R -->|Trước chuyển đổi| B[Blue Deployment\nVersion 1.3]
    R -. sau khi switch .-> G[Green Deployment\nVersion 1.4]
    B --> DB[(Database / shared services)]
    G --> DB
    T[Test và kiểm tra green] --> G
    G --> V{Validation đạt?}
    V -- Có --> S[Chuyển route sang green]
    V -- Không --> X[Giữ blue làm phiên bản phục vụ]
    S --> M[Theo dõi SLI và lỗi]
    M -->|Có sự cố| RB[Chuyển route về blue]
```

### 5.2. Tổ chức bằng hai Deployment và hai Service

Ví dụ, hai Deployment có label phiên bản khác nhau:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-blue
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      version: blue
  template:
    metadata:
      labels:
        app: orders-api
        version: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.3.0
          ports:
            - containerPort: 8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      version: green
  template:
    metadata:
      labels:
        app: orders-api
        version: green
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - containerPort: 8080
```

Có thể tạo hai Service riêng để kiểm tra từng nhóm:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-blue
  namespace: production
spec:
  selector:
    app: orders-api
    version: blue
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-green
  namespace: production
spec:
  selector:
    app: orders-api
    version: green
  ports:
    - port: 80
      targetPort: 8080
```

Một cách chuyển traffic đơn giản là dùng một Service chính có selector trỏ tới phiên bản đang hoạt động. Trước khi switch, Service chính có selector `version: blue`; sau khi xác minh green, thay selector thành `version: green`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
    version: blue
  ports:
    - port: 80
      targetPort: 8080
```

```bash
kubectl patch service orders-api -n production --type merge \
  -p '{"spec":{"selector":{"app":"orders-api","version":"green"}}}'
```

Nếu dùng Gateway API hoặc ingress controller, có thể chuyển backend reference của route thay cho việc sửa selector Service. Thay đổi selector/route cần thời gian để EndpointSlice và data plane cập nhật; không phải mọi kết nối đang mở đều tự chuyển sang backend mới ngay lập tức.

### 5.3. Ưu điểm và chi phí

**Ưu điểm:** phiên bản mới được kiểm tra trước khi chuyển traffic; thao tác switch có thể nhanh; có thể rollback bằng cách trỏ route về blue nếu dữ liệu và dependency vẫn tương thích.

**Chi phí và giới hạn:** trong giai đoạn chuyển tiếp có thể phải chạy gấp đôi số Pod và tiêu thụ gần gấp đôi tài nguyên ứng dụng; cần capacity dự phòng; hai môi trường phải tương thích với cùng database hoặc có chiến lược dữ liệu riêng; chuyển route không hoàn tác side effect đã tạo ra.

Blue-green phù hợp khi cần một điểm chuyển đổi rõ ràng và có đủ capacity để chạy song song. Nó kém phù hợp nếu ứng dụng rất lớn, chi phí chạy hai bản đầy đủ quá cao hoặc migration dữ liệu không hỗ trợ rollback.

## 6. Canary: tăng dần tỷ lệ traffic tới phiên bản mới

### 6.1. Mô hình canary

Canary bắt đầu bằng cách đưa một tỷ lệ nhỏ traffic tới phiên bản mới trong khi phần lớn traffic vẫn tới phiên bản ổn định. Đội vận hành so sánh metric giữa hai phiên bản và tăng tỷ lệ nếu canary đạt tiêu chí.

Một chuỗi phát hành minh họa:

1. Triển khai canary với một hoặc vài replica.
2. Chuyển 1% hoặc 5% traffic tới canary.
3. Quan sát error rate, latency, saturation và metric nghiệp vụ trong một cửa sổ đủ dài.
4. Tăng lên 10%, 25%, 50% nếu các chỉ số đạt tiêu chí.
5. Chuyển 100% traffic sang phiên bản mới và kết thúc phiên bản cũ sau thời gian xác nhận.

Tỷ lệ và thời gian ở mỗi bước phải dựa trên lưu lượng, mức độ rủi ro và khả năng phát hiện lỗi. Một canary nhận quá ít request có thể không tạo đủ mẫu để phát hiện lỗi hiếm.

### 6.2. Tách stable và canary thành hai backend

Để định tuyến theo tỷ lệ, nên tạo Deployment và Service riêng cho stable và canary. Ví dụ, Service `orders-stable` trỏ tới label `version: stable`, còn `orders-canary` trỏ tới `version: canary`. Gateway hoặc service mesh phân phối request giữa hai backend theo weight.

```mermaid
flowchart LR
    C[Client requests] --> G[Gateway / Mesh]
    G -->|95%| S[orders-stable\nVersion 1.3]
    G -->|5%| K[orders-canary\nVersion 1.4]
    S --> D[(Shared dependencies)]
    K --> D
    S --> M[Metrics]
    K --> M
    M --> Q{Canary đạt SLO?}
    Q -- Có --> I[Tăng weight canary]
    Q -- Không --> R[Đặt weight canary về 0 / rollback]
```

### 6.3. Ví dụ weighted routing với Gateway API

Ví dụ `HTTPRoute` dưới đây phân phối traffic theo weight giữa hai Service. Nó giả định cluster đã cài implementation Gateway API hỗ trợ `HTTPRoute` và Gateway tương ứng:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-canary
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
      backendRefs:
        - name: orders-stable
          port: 80
          weight: 95
        - name: orders-canary
          port: 80
          weight: 5
```

Tổng weight là 100, nên cấu hình biểu thị tỷ lệ phân phối mục tiêu 95/5. Tỷ lệ thực tế trong một cửa sổ ngắn có thể dao động do số request, thuật toán phân phối, kết nối keep-alive, session affinity và implementation của gateway. Weight không phải cam kết mọi nhóm 100 request sẽ luôn chia chính xác 95 và 5.

Kubernetes Service thông thường không cung cấp weighted routing theo phần trăm giữa các nhóm Pod. Nếu chỉ đưa stable và canary vào cùng một Service selector, traffic sẽ được phân phối theo endpoint và số lượng Pod, không phải cơ chế canary có weight chính xác. Cần một lớp L7 hỗ trợ weighted backend hoặc progressive delivery controller.

### 6.4. Tiêu chí đánh giá canary

Không nên quyết định chỉ dựa trên việc Pod canary `Running` hoặc `Ready`. Cần so sánh phiên bản canary với stable theo cùng điều kiện:

- Tỷ lệ HTTP 5xx, timeout và lỗi nghiệp vụ.
- Latency p50, p95, p99.
- Throughput, concurrency và queue lag.
- CPU, memory, throttling, OOM và số lần restart.
- Tỷ lệ giao dịch thành công, đơn hàng hoàn tất hoặc metric nghiệp vụ quan trọng.
- Log và trace có dấu hiệu lỗi mới hay không.

Đặt trước ngưỡng dừng, ví dụ error rate canary vượt stable một mức nhất định hoặc latency p99 vượt SLO trong nhiều cửa sổ liên tiếp. Ngưỡng cần đủ nhạy để phát hiện hồi quy nhưng không phản ứng quá mức với dao động ngẫu nhiên.

### 6.5. Progressive delivery controller

Deployment chuẩn không có trường canary percentage hay bước tăng traffic. Có thể dùng công cụ progressive delivery như Argo Rollouts hoặc Flagger để điều phối các bước canary/blue-green, đánh giá metric và tự động promote hoặc abort theo policy. Những công cụ này là controller bổ sung, không phải chức năng mặc định của Deployment.

Khi dùng controller bổ sung, cần xác định rõ ai sở hữu việc thay đổi replica và route. Tránh để nhiều controller cùng sửa một scale target hoặc cùng quản lý route theo cách xung đột.

## 7. So sánh rolling update, blue-green và canary

| Tiêu chí | Rolling update | Blue-green | Canary |
| --- | --- | --- | --- |
| Cách triển khai | Thay dần Pod cũ bằng Pod mới | Chạy song song hai nhóm môi trường | Chạy stable và canary song song |
| Cách chuyển traffic | Service nhận endpoint Ready từ cả revision trong quá trình rollout | Switch route/selector sang môi trường mới | Weighted routing tăng dần tới backend mới |
| Kiểm soát tỷ lệ traffic | Không có weight theo request mặc định | Thường chuyển gần như toàn bộ tại điểm switch | Có thể đặt tỷ lệ từng bước |
| Tài nguyên tạm thời | Surge theo cấu hình | Có thể cần gần gấp đôi capacity ứng dụng | Cần capacity cho stable và canary |
| Phát hiện lỗi | Qua readiness, rollout condition và monitoring | Test green trước switch, rồi theo dõi sau switch | Quan sát canary dưới một phần traffic thực |
| Rollback | Quay lại Deployment revision trước | Chuyển route về blue | Đặt weight canary về 0 hoặc abort rollout |
| Điểm mạnh | Đơn giản, tích hợp sẵn với Deployment | Điểm chuyển đổi rõ, rollback route nhanh | Giới hạn blast radius và kiểm tra với traffic thực |
| Rủi ro chính | Không kiểm soát tỷ lệ traffic; phiên bản cùng tồn tại cần tương thích | Chi phí capacity và vấn đề tương thích dữ liệu | Cần metric tốt, đủ mẫu và route weighted chính xác |

## 8. Rollback: quay lại phiên bản trước

### 8.1. Rollback Deployment

Deployment lưu lịch sử ReplicaSet theo revision trong phạm vi `revisionHistoryLimit`. Có thể xem lịch sử và quay lại revision trước:

```bash
# Xem trạng thái rollout
kubectl rollout status deployment/orders-api -n production

# Xem các revision
kubectl rollout history deployment/orders-api -n production

# Xem chi tiết một revision
kubectl rollout history deployment/orders-api --revision=3 -n production

# Quay lại revision trước
kubectl rollout undo deployment/orders-api -n production

# Hoặc quay lại revision cụ thể
kubectl rollout undo deployment/orders-api --to-revision=3 -n production
```

Rollback Deployment khôi phục Pod template của revision trước và tạo một rollout mới. Nó không tự hoàn tác database migration, message đã gửi, file đã ghi, dữ liệu đã thay đổi hoặc side effect bên ngoài.

### 8.2. Rollback blue-green và canary

- **Blue-green:** chuyển route hoặc selector từ green về blue nếu blue còn hoạt động và tương thích với trạng thái dữ liệu hiện tại.
- **Canary:** đặt weight canary về 0, chuyển toàn bộ traffic về stable và sau đó có thể scale canary về 0 để giữ tài nguyên.
- **Rolling update:** dùng `kubectl rollout undo` hoặc cập nhật lại image/config về phiên bản ổn định.

Rollback chỉ an toàn khi phiên bản cũ có thể đọc dữ liệu do phiên bản mới tạo ra. Nếu schema đã bị thay đổi theo cách không tương thích, cần kế hoạch forward-fix hoặc migration khôi phục riêng.

## 9. Database migration và tương thích giữa phiên bản

Trong quá trình rollout, phiên bản cũ và mới có thể chạy cùng lúc. Vì vậy, API, event, schema và dữ liệu cần tương thích trong cửa sổ chuyển tiếp.

Một quy tắc hữu ích là **expand-and-contract**:

1. **Expand:** thêm cột, bảng hoặc field mới theo cách phiên bản cũ vẫn hoạt động.
2. **Deploy code tương thích:** phiên bản mới có thể đọc/ghi theo schema mới, trong khi phiên bản cũ chưa bị phá vỡ.
3. **Migrate data:** chuyển đổi dữ liệu theo batch hoặc quy trình có kiểm soát.
4. **Switch traffic:** hoàn tất rollout/blue-green/canary sau khi kiểm tra.
5. **Contract:** chỉ xóa field hoặc cấu trúc cũ khi không còn phiên bản cũ sử dụng và đã có backup/khả năng khôi phục phù hợp.

Không nên gộp thao tác xóa cột đang dùng và phát hành phiên bản mới trong cùng một bước không thể đảo ngược. Khi cần rollback code, schema phải còn tương thích với code cũ.

Ngoài database, cần xem xét message queue và event schema. Producer mới có thể phát message mà consumer cũ không hiểu; worker cũ có thể xử lý message mới sai cách. Nên dùng versioning schema, consumer tolerant và rollout theo thứ tự phù hợp.

## 10. Readiness, graceful shutdown và connection draining

Một chiến lược rollout chỉ an toàn nếu Pod mới thực sự sẵn sàng và Pod cũ rời hệ thống có kiểm soát.

- Readiness probe phải kiểm tra điều kiện phục vụ traffic, không chỉ việc tiến trình đã mở cổng.
- `minReadySeconds` giúp xác nhận Pod duy trì trạng thái Ready trước khi Deployment tiếp tục.
- `preStop` hook và `terminationGracePeriodSeconds` cho ứng dụng thời gian ngừng nhận request mới, hoàn tất request đang chạy và đóng kết nối.
- Service/EndpointSlice và gateway cần có thời gian cập nhật backend; client cần retry có giới hạn và xử lý lỗi kết nối.
- PodDisruptionBudget hỗ trợ kiểm soát một số voluntary eviction, nhưng không điều khiển trực tiếp rolling update do Deployment controller thực hiện; `maxUnavailable` mới là giới hạn unavailable của rollout. PDB cũng không bảo vệ mọi lỗi ngoài ý muốn.

Nếu readiness quá lỏng, Pod mới có thể nhận traffic trước khi warm cache hoặc kết nối dependency xong. Nếu readiness quá chặt, rollout có thể bị kẹt dù ứng dụng đủ khả năng phục vụ. Cần thiết kế probe dựa trên hợp đồng phục vụ của ứng dụng.

## 11. Chọn chiến lược theo tình huống

| Tình huống | Chiến lược có thể phù hợp | Lý do |
| --- | --- | --- |
| API stateless, phát hành thường xuyên, không cần traffic weight | Rolling update | Tích hợp sẵn, đơn giản và thay dần Pod |
| Ứng dụng cần điểm chuyển phiên bản rõ ràng và có capacity dự phòng | Blue-green | Kiểm tra môi trường mới trước khi chuyển toàn bộ traffic |
| Thay đổi có rủi ro cao, cần quan sát một phần traffic thực | Canary | Giới hạn phạm vi ảnh hưởng ban đầu |
| Hai phiên bản không thể chạy đồng thời | Recreate hoặc kế hoạch downtime có kiểm soát | Tránh xung đột tài nguyên/schema trong lúc cùng tồn tại |
| Stateful database có replication và quorum riêng | Quy trình rolling/partition chuyên biệt của ứng dụng | Cần duy trì quorum, identity và tương thích dữ liệu |
| Thay đổi chỉ ảnh hưởng một nhóm người dùng | Canary theo header, tenant hoặc cohort | Có thể giới hạn thử nghiệm theo nhóm được chọn |

Không có chiến lược nào tự bảo đảm phát hành an toàn. Kết quả còn phụ thuộc vào kiểm thử, readiness, capacity, metric, tương thích dữ liệu, dependency và khả năng rollback.

## 12. Quy trình phát hành có kiểm soát

Một quy trình thực tế có thể gồm:

1. **Chuẩn bị artifact:** build image bất biến, quét và kiểm tra nguồn gốc, gắn version hoặc digest.
2. **Kiểm tra tương thích:** API, database schema, event/message và cấu hình phải tương thích với giai đoạn chuyển tiếp.
3. **Xác định chiến lược:** rolling update, blue-green, canary hoặc recreate theo rủi ro và khả năng hạ tầng.
4. **Xác định tiêu chí:** SLO, error rate, latency, business metric, cửa sổ quan sát và ngưỡng rollback.
5. **Kiểm tra capacity:** tính số Pod surge, hai môi trường song song hoặc stable/canary cùng chạy.
6. **Triển khai phiên bản mới:** theo từng bước và chờ readiness/health condition.
7. **Đo kết quả:** so sánh stable với phiên bản mới theo cùng loại traffic và cùng cửa sổ thời gian.
8. **Promote hoặc rollback:** tăng traffic khi đạt tiêu chí; dừng và quay lại khi vượt ngưỡng.
9. **Kết thúc phát hành:** loại phiên bản cũ khi không còn cần rollback; lưu revision, metric và quyết định phát hành.
10. **Hậu kiểm:** ghi nhận lỗi, thời gian phát hiện, thời gian phục hồi và cập nhật runbook.

## 13. Thực hành quan sát rollout và traffic

```bash
# Theo dõi tiến trình Deployment rollout
kubectl rollout status deployment/orders-api -n production

# Xem lịch sử revision
kubectl rollout history deployment/orders-api -n production

# Xem Deployment và ReplicaSet
kubectl get deployment,replicaset -n production -l app=orders-api

# Xem Pod theo phiên bản
kubectl get pods -n production -l app=orders-api --show-labels

# Kiểm tra endpoint Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api

# Xem trạng thái route Gateway API (nếu CRD/controller được cài)
kubectl get gateway,httproute -n production
kubectl describe httproute orders-canary -n production

# Rollback Deployment về revision trước
kubectl rollout undo deployment/orders-api -n production
```

Khi dùng service mesh hoặc progressive delivery controller, cần xem thêm trạng thái route, policy, analysis run và metric provider của công cụ đó. Các lệnh Gateway API chỉ hoạt động nếu cluster đã cài CRD và controller tương ứng.

## 14. Những lỗi thường gặp khi cập nhật

| Lỗi | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Readiness probe quá lỏng | Pod mới nhận traffic trước khi sẵn sàng | Kiểm tra health contract và dependency cần thiết |
| Readiness probe quá chặt | Rollout bị kẹt dù ứng dụng có thể phục vụ | Điều chỉnh probe, timeout và startup behavior |
| `maxUnavailable` quá cao | Số Pod phục vụ giảm mạnh khi rollout | Đặt giới hạn theo replica và SLO |
| Không đủ capacity cho `maxSurge` | Pod mới Pending, rollout chậm | Dự trù CPU/memory và quota node |
| Nghĩ rolling update là canary theo phần trăm | Không kiểm soát được tỷ lệ request tới phiên bản mới | Dùng gateway/mesh weighted routing hoặc progressive delivery |
| Blue-green thiếu capacity | Hai môi trường cùng chạy gây quá tải cluster | Tính trước peak resource và node capacity |
| Switch route nhưng endpoint chưa Ready | Request tới backend chưa sẵn sàng | Chỉ switch sau khi validation và readiness đạt |
| Canary quá ít traffic hoặc quá ngắn | Không đủ mẫu để phát hiện lỗi hiếm | Chọn sample size và observation window phù hợp |
| Chỉ theo dõi Pod Ready | Bỏ lỡ lỗi nghiệp vụ, latency hoặc dependency | So sánh SLI, business metrics, log và trace |
| Rollback code nhưng schema không tương thích | Phiên bản cũ không đọc được dữ liệu mới | Dùng expand-and-contract và kiểm thử rollback |
| Hai controller cùng sửa replica/route | Trạng thái dao động hoặc bị ghi đè | Xác định một controller sở hữu mỗi scale target/route |

## 15. Câu hỏi tự kiểm tra

1. Deployment rolling update dùng ReplicaSet mới và cũ như thế nào để thay Pod?
2. `maxSurge` và `maxUnavailable` kiểm soát điều gì? Phần trăm được làm tròn ra sao?
3. Vì sao `ProgressDeadlineExceeded` không tự động rollback Deployment?
4. Rolling update khác canary weighted routing ở cách phân phối traffic như thế nào?
5. Blue-green cần hai nhóm workload và thao tác switch route ra sao?
6. Vì sao blue-green thường cần capacity lớn hơn trong thời gian chuyển tiếp?
7. Canary cần metric và observation window nào để quyết định promote hoặc abort?
8. Vì sao Kubernetes Service thông thường không cung cấp tỷ lệ traffic 95/5 giữa hai nhóm Pod?
9. Rollback Deployment có tự hoàn tác database migration và side effect không?
10. Expand-and-contract giúp duy trì tương thích giữa phiên bản cũ và mới như thế nào?

Rolling update thay Pod theo từng đợt, blue-green chuyển traffic giữa hai môi trường song song, còn canary tăng dần tỷ lệ traffic tới phiên bản mới dựa trên kết quả quan sát. Kubernetes cung cấp các primitive để tạo và duy trì workload; lớp Service/gateway/mesh quyết định cách traffic đi tới backend; monitoring và quy trình phát hành quyết định khi nào tiếp tục hoặc rollback. Kết hợp đúng ba phần này giúp cập nhật ứng dụng có kiểm soát và giảm phạm vi ảnh hưởng khi phiên bản mới gặp lỗi.
