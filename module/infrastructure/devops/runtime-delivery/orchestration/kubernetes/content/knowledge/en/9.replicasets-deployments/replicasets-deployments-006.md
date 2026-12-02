# Chiến lược Recreate và tác động tới khả năng phục vụ

## 1. Khi nào cập nhật Deployment làm ứng dụng tạm ngừng phục vụ?

Giả sử một ứng dụng có hai Pod đang phục vụ khách hàng thông qua Kubernetes Service. Bạn thay đổi phiên bản ứng dụng trong Deployment và muốn bảo đảm các Pod chạy phiên bản cũ dừng hoàn toàn trước khi tạo Pod phiên bản mới. Kubernetes cung cấp chiến lược cập nhật **`Recreate`** cho tình huống này:

1. Khi Pod template của Deployment thay đổi, controller yêu cầu **giảm số replica của ReplicaSet cũ xuống 0**.
2. Sau khi các Pod cũ đã kết thúc theo quá trình quản lý của Kubernetes, controller **tăng số replica của ReplicaSet mới** đến giá trị mong muốn.
3. Scheduler đặt Pod mới lên node, kubelet kéo image/khởi động container, rồi ứng dụng cần vượt qua các điều kiện readiness trước khi Service chuyển traffic bình thường đến các endpoint mới.

Trong khoảng chuyển tiếp, **không có Pod sẵn sàng nhận request mới** là tình huống hoàn toàn có thể xảy ra. Đây là đánh đổi cốt lõi: Recreate ưu tiên **tách hai thế hệ Pod** hơn khả năng phục vụ liên tục. Một Service có tên và ClusterIP ổn định không thể tạo ra tính sẵn sàng khi phía sau không có backend Ready.

Bài học thuộc chương **ReplicaSet và Deployment** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Khi nắm cơ chế này, bạn có thể lựa chọn cách triển khai phù hợp với Pod, Service, networking, scheduling, lưu trữ và trạng thái mong muốn; đồng thời giám sát, khắc phục sự cố và khôi phục workload an toàn.

Sau bài này, bạn sẽ:

- Giải thích quan hệ **Deployment → ReplicaSet → Pod** khi chiến lược là `Recreate`.
- Phân biệt `Recreate` với `RollingUpdate`, cả về thứ tự cập nhật và rủi ro gián đoạn.
- Dự đoán tác động lên **Service, EndpointSlice, readiness, kết nối đang mở và thời gian downtime**.
- Viết manifest Recreate đúng schema, thay Pod template để kích hoạt rollout, quan sát các phiên bản ReplicaSet và thực hiện rollback.
- Chạy lab có luồng client liên tục để **nhìn thấy khoảng mất khả năng phục vụ**, rồi thực hiện cleanup trong namespace thử nghiệm.

## 2. Nhắc lại cơ chế Deployment và ReplicaSet

Kubernetes vận hành theo **trạng thái mong muốn**: `spec.replicas` nói cần bao nhiêu Pod, `spec.template` mô tả Pod cần trông như thế nào; các controller liên tục điều chỉnh trạng thái thực tế cho tương ứng.

| Đối tượng | Trách nhiệm | Điểm liên quan tới rollout |
| --- | --- | --- |
| **Deployment** | Quản lý các phiên bản Pod template thông qua ReplicaSet, cung cấp rollout/rollback | `spec.strategy.type` quyết định cách chuyển giữa thế hệ Pod |
| **ReplicaSet** | Duy trì số lượng Pod khớp với selector và Pod template của mình | Trong Recreate, ReplicaSet cũ được scale xuống 0 và ReplicaSet mới scale lên |
| **Pod** | Đơn vị chạy một hoặc nhiều container, có IP và readiness riêng | Pod mới cần được tạo, schedule, khởi động và trở thành Ready |
| **Service** | Điểm truy cập logic tới các Pod phù hợp selector | EndpointSlice có thể không còn endpoint Ready trong lúc Recreate |

Ví dụ một Deployment từ phiên bản `v1` chuyển sang `v2`:

```text
Deployment: orders-web (replicas=2)
├── ReplicaSet: orders-web-OLD_HASH  (Pod template v1)
│   ├── Pod v1
│   └── Pod v1
└── ReplicaSet: orders-web-NEW_HASH  (Pod template v2)
    ├── Pod v2
    └── Pod v2
```

Sơ đồ trên **mô tả các thế hệ** chứ không khẳng định bốn Pod cùng chạy ở một thời điểm. Với Recreate, trong quá trình cập nhật, controller tiến hành hạ ReplicaSet cũ rồi mới đưa ReplicaSet mới lên. Sau rollout thành công, ReplicaSet cũ có thể được giữ lại với `0` replica để phục vụ lịch sử và rollback; không nên tự xóa chúng khi chưa hiểu chính sách giữ revision.

### Điều gì thực sự kích hoạt rollout?

Một **thay đổi ở `spec.template`** như image, biến môi trường, cấu hình command hoặc annotation của Pod template tạo một revision mới và dẫn tới quá trình rollout. Ví dụ:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab set image deployment/recreate-web web=busybox:1.36
kubectl --context LAB_CONTEXT -n recreate-lab rollout restart deployment/recreate-web
```

Hai lệnh trên là **minh họa cơ chế thay đổi Pod template**; lệnh đầu chỉ tạo rollout nếu image mới khác image đang khai báo, lệnh thứ hai thêm/cập nhật annotation restart trong Pod template. Bài lab ở mục 7 dùng `kubectl set env` để chắc chắn thay đổi template và nội dung phản hồi.

**Chỉ thay `spec.replicas`** là một thao tác scale, **không phải** một rollout chuyển revision theo chiến lược Recreate. Tương tự, sửa metadata `metadata.labels` của Deployment ở ngoài `spec.template` không tự tạo thế hệ Pod mới.

## 3. Recreate diễn ra theo thứ tự nào?

Chỉ cần cấu hình:

```yaml
spec:
  strategy:
    type: Recreate
```

Khi Deployment được cập nhật Pod template, controller tiến hành giảm ReplicaSet cũ về 0 và sau đó scale ReplicaSet mới lên số replica mong muốn.

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Người triển khai
    participant API as Kubernetes API
    participant DC as Deployment controller
    participant Old as ReplicaSet v1 / Pod cũ
    participant New as ReplicaSet v2 / Pod mới
    participant Svc as Service / EndpointSlice
    Dev->>API: Apply Pod template v2
    API->>DC: Quan sát desired state thay đổi
    DC->>Old: Scale replicas về 0
    Old-->>Svc: Pod cũ ngừng Ready / rời tập endpoint sẵn sàng
    Note over Svc: Có thể không có backend Ready
    DC->>New: Scale replicas tới số mong muốn
    New->>New: Schedule, pull image, start, readiness
    New-->>Svc: Đưa Pod v2 Ready vào tập endpoint
    DC-->>Dev: Ghi trạng thái rollout
```

Đối với Deployment có nhiều ReplicaSet cũ, Recreate cần scale những thế hệ cũ còn liên quan xuống trước khi tạo thế hệ mới. Không được suy ra tính loại trừ tiến trình tuyệt đối từ tên chiến lược: các Pod nằm ngoài Deployment (ví dụ Job hoặc Deployment khác), lệnh can thiệp thủ công, Pod bị ép xóa API khi tiến trình trên node chưa dừng và thành phần ngoài cluster vẫn có thể khiến **hai phiên bản thực tế cùng ảnh hưởng dữ liệu**. Nếu ứng dụng bắt buộc “chỉ một writer tồn tại trên toàn hệ thống”, cần thêm cơ chế khóa/leader election hoặc hàng rào ở tầng ứng dụng/dữ liệu.

### 3.1. Recreate không đồng nghĩa xóa sạch toàn cluster

- Chỉ các Pod do ReplicaSet thuộc **Deployment đang cập nhật** quản lý tham gia rollout đó.
- Service, ConfigMap, Secret, PVC và các đối tượng độc lập không tự bị xóa chỉ vì Pod được tạo lại.
- Pod mới nhận IP mới trong trường hợp thông thường; client nên kết nối qua Service/DNS thay vì ghi cứng Pod IP.
- Các volume/nguồn dữ liệu ngoài vòng đời Pod có thể tồn tại và được gắn lại theo chính sách của chúng; không nên dựa vào Recreate để bảo đảm tính nhất quán dữ liệu.
- Các Pod cũ có thể trải qua `terminationGracePeriodSeconds` và hook `preStop`. Cần phân biệt “API object đang `Terminating`”, “endpoint còn phục vụ traffic” và “tiến trình đã thực sự dừng”.

### 3.2. Chuyển động của Service và EndpointSlice

Trong thời điểm tất cả Pod cũ không còn Ready và Pod mới chưa Ready, Service vẫn tồn tại nhưng **không có endpoint sẵn sàng thông thường**. Một client truy cập qua ClusterIP, Ingress hoặc Gateway có thể nhận lỗi như `connection refused`, `timeout`, HTTP `503` từ tầng proxy hoặc các thông báo khác tùy dataplane/đường mạng.

Không có một mã lỗi cố định cho mọi cluster. EndpointSlice có thể giữ endpoint đang `terminating` với thông tin điều kiện riêng, nhưng việc endpoint đó còn tiếp tục phục vụ một số kết nối tùy hệ thống định tuyến và ứng dụng; **không được mặc định rằng request mới vẫn luôn thành công**.

## 4. Recreate so với RollingUpdate

`RollingUpdate` thường là chiến lược mặc định của Deployment khi không nêu `strategy.type`. Nó có thể tăng dần Pod mới và hạ dần Pod cũ, sử dụng `maxSurge` và `maxUnavailable` để kiểm soát số Pod trong quá trình thay phiên bản. `Recreate` không dùng hai tham số này.

| Tiêu chí | `Recreate` | `RollingUpdate` |
| --- | --- | --- |
| Thứ tự thay thế | Hạ Pod cũ về 0 rồi tạo Pod mới | Duy trì quá trình thay thế theo từng đợt |
| Pod cũ và mới thuộc cùng Deployment | Controller chủ đích không giữ hai thế hệ phục vụ đồng thời trong rollout bình thường | Có thể tồn tại đồng thời theo ngân sách surge/unavailable |
| Khả năng phục vụ | Thường có khoảng gián đoạn, gồm thời gian dừng cũ và khởi động mới | Có thể giảm hoặc tránh downtime nếu đủ replica, tài nguyên và readiness đúng |
| Điều khiển chi tiết | `type: Recreate` | `maxSurge` và `maxUnavailable` |
| Tài nguyên đỉnh | Không cần capacity đồng thời cho toàn bộ thế hệ cũ và mới | Có thể cần capacity phụ khi tăng Pod mới |
| Trường hợp nổi bật | Phải tách thế hệ, có cửa sổ bảo trì chấp nhận downtime | Dịch vụ stateless cần khả năng sẵn sàng liên tục |
| Rủi ro | Service trống endpoint, request lỗi, downtime kéo dài nếu Pod mới không Ready | Hai phiên bản đồng tồn tại, cần tương thích giao thức/dữ liệu trong thời gian chuyển |

Ví dụ RollingUpdate:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Cấu hình trên cho phép tạm thời có thêm tối đa một Pod vượt `replicas` mong muốn trong rollout, đồng thời đặt mục tiêu không làm giảm số Pod **available** do rollout dưới số replica mong muốn. Nó vẫn không phải lời hứa “zero downtime” nếu ứng dụng lỗi, node hỏng, thiếu tài nguyên, Service cấu hình sai hoặc readiness đánh giá không đúng.

**Cảnh báo schema:** khi chọn `type: Recreate`, **không khai báo `strategy.rollingUpdate.maxSurge` hay `maxUnavailable`**. Chúng chỉ hợp lệ với RollingUpdate. Nếu chuyển từ RollingUpdate sang Recreate bằng patch, phải loại bỏ cấu hình `rollingUpdate` còn sót; dùng manifest đầy đủ được kiểm tra hợp lệ sẽ dễ quan sát hơn.

### Vậy nên chọn Recreate khi nào?

Recreate là lựa chọn có chủ đích khi:

- Không thể chạy hai phiên bản ứng dụng đồng thời vì không tương thích giao thức hoặc dữ liệu và chấp nhận khoảng bảo trì.
- Một thành phần có giới hạn chạy một thế hệ tại một thời điểm; cần giảm nguy cơ cạnh tranh tài nguyên.
- Cụm/lab rất nhỏ, thiếu tài nguyên cho `maxSurge` và bài thử cho phép gián đoạn.
- Bạn đang quan sát cơ chế Deployment/ReplicaSet hoặc diễn tập một kế hoạch dừng rồi mở lại dịch vụ.

Ngược lại, với HTTP API thông thường cần SLO về availability, hãy ưu tiên RollingUpdate, số replica phù hợp, readiness đúng, đủ node/resource và chiến lược tương thích dữ liệu giữa phiên bản cũ–mới. Nếu workload cần **danh tính ổn định, thứ tự cập nhật hoặc lưu trữ riêng từng replica**, hãy đánh giá StatefulSet thay vì cho rằng Recreate tự giải quyết các yêu cầu này.

## 5. Downtime đến từ đâu và dài bao lâu?

Thời gian không phục vụ là kết quả của nhiều chặng, không chỉ thời gian chờ kubelet kết thúc container.

```text
Đang phục vụ v1
    |
    | 1. Pod cũ chuyển trạng thái xóa / không Ready
    v
Không còn endpoint Ready      <-- bắt đầu khả năng gián đoạn request mới
    |
    | 2. Dừng tiến trình cũ, preStop, grace period
    | 3. Controller tạo ReplicaSet/Pod mới
    | 4. Scheduler chọn node, cấp IP, attach volume
    | 5. Kéo image, init/startup, chờ readiness
    | 6. Đồng bộ EndpointSlice và dataplane
    v
Endpoint v2 Ready              <-- có thể phục vụ lại
```

Có thể hình dung gần đúng:

```text
Khoảng không có backend Ready
≈ thời gian dừng/thu hồi endpoint cũ
 + thời gian tạo/schedule Pod mới
 + thời gian khởi động/warm-up
 + thời gian readiness và cập nhật đường định tuyến
```

Đây chỉ là sơ đồ các yếu tố, **không phải phương trình đo chính xác**: một số bước có thể chồng lấn, đồng bộ diễn ra bất đồng bộ và kết nối có thể lỗi từ trước khi mọi endpoint cũ được rút hoặc sau khi Pod mới bắt đầu Ready.

Các điểm dễ nhầm:

- **`replicas: 2` không ngăn downtime** trong Recreate. Nếu cả hai Pod cũ được dừng trước khi hai Pod mới chạy, vẫn có khoảng Service không có endpoint.
- **Readiness là cần thiết nhưng không xóa được khoảng trống**: nó ngăn gửi traffic đến Pod chưa phục vụ được, chứ không tạo backend khi Pod cũ đã dừng.
- **Graceful shutdown** giúp ứng dụng xử lý `SIGTERM`, hoàn tất request hoặc giải phóng tài nguyên. Nó không bảo đảm mọi kết nối sống sót qua Recreate.
- **Image pull, scheduler, network, PVC/CSI** làm độ dài downtime thay đổi theo cluster. Image lỗi, Pod `Pending` hoặc readiness luôn fail có thể làm downtime kéo dài.
- **Service name, DNS và ClusterIP vẫn giữ nguyên** không có nghĩa client luôn nhận được response thành công.
- **PodDisruptionBudget (PDB)** chủ yếu điều chỉnh việc eviction tự nguyện thông qua Eviction API; nó không phải hàng rào bảo đảm không downtime cho Deployment Recreate và không thay thế kế hoạch rollout.

## 6. Khai báo Deployment Recreate và các thành phần liên quan

Đây là một mẫu Deployment tối giản cho dịch vụ HTTP. `image` và ứng dụng chỉ để minh họa cấu trúc; manifest chạy được cho lab cụ thể sẽ được cung cấp ở mục 7.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo
  namespace: recreate-lab
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: demo
  template:
    metadata:
      labels:
        app: demo
    spec:
      terminationGracePeriodSeconds: 15
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

Các trường quan trọng:

| Trường | Vai trò |
| --- | --- |
| `spec.replicas` | Số Pod mong muốn sau khi rollout hoàn tất |
| `spec.strategy.type: Recreate` | Chọn thứ tự hạ thế hệ cũ trước khi tăng thế hệ mới |
| `spec.selector` + `spec.template.metadata.labels` | Giúp Deployment/ReplicaSet quản lý đúng tập Pod |
| `spec.template` | Nội dung dùng để xác định thế hệ ReplicaSet; thay đổi trường này tạo rollout |
| `terminationGracePeriodSeconds` | Thời gian dành cho việc kết thúc container; phải phù hợp ứng dụng |
| `readinessProbe` | Chỉ báo Pod có thể nhận traffic từ Service hay chưa |
| `progressDeadlineSeconds` | Ngưỡng đánh giá Deployment **không có tiến triển đủ lâu**; controller có thể báo `ProgressDeadlineExceeded` |
| `revisionHistoryLimit` | Số ReplicaSet cũ được giữ cho lịch sử/rollback theo điều kiện quản lý của Deployment |

**`ProgressDeadlineExceeded` không làm Kubernetes tự động rollback Deployment.** Controller chỉ báo tình trạng; công cụ CD hoặc người vận hành phải quyết định xử lý theo chính sách riêng. `kubectl rollout status --timeout=...` chỉ đặt thời gian chờ của **lệnh client**, không thay đổi ngưỡng lỗi tiến triển của controller.

### Readiness, ứng dụng và phụ thuộc lưu trữ

Trong Recreate, readiness của Pod mới cần phản ánh khả năng phục vụ **thực sự**: nếu ứng dụng chỉ mới mở port nhưng vẫn đang nạp dữ liệu, đọc manifest, cập nhật cache hoặc chờ schema, TCP probe có thể báo Ready quá sớm. Chọn HTTP/gRPC health endpoint hoặc exec probe có ý nghĩa tùy ứng dụng.

Khi liên quan đến database/volume:

- Kiểm tra tính tương thích schema giữa các phiên bản trước khi triển khai.
- Đừng dùng Recreate thay cho giao thức leader election/lock nếu có nhiều writer ở hệ thống khác.
- Xác minh `PersistentVolumeClaim`/`PersistentVolume`, reclaim policy, khả năng detach/attach và thời gian phục hồi trước bảo trì.
- Với thay đổi dữ liệu không tương thích ngược, rollback Pod image có thể **không rollback được dữ liệu/schema**; cần kế hoạch khôi phục dữ liệu độc lập.

## 7. Lab: quan sát Recreate gây khoảng gián đoạn Service

Lab tạo **Deployment có 2 Pod HTTP**, một Service `ClusterIP` và **client Pod** gửi request mỗi giây. Sau đó ta cập nhật Pod template từ phiên bản `v1` sang `v2` và cố ý thêm thời gian warm-up `12` giây, để có thể quan sát khoảng client không nhận được response.

Đây là bài thực hành **có chủ đích gây gián đoạn**, chỉ chạy trên cluster **kind/minikube hoặc môi trường thử nghiệm cô lập**. Trong tất cả lệnh, `LAB_CONTEXT` là tên giả định, phải thay bằng context đã được xác minh. Không dùng namespace chứa workload của người khác.

### 7.1. Xác minh cluster và phạm vi lab

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace recreate-lab
```

Lệnh cuối giúp kiểm tra `recreate-lab` đã có chưa. Nếu đã tồn tại với tài nguyên khác, chọn tên namespace mới và thay nhất quán trong manifest/lệnh; **không xóa namespace có sẵn** chỉ để thực hành.

### 7.2. Tạo một manifest để có thể chạy lại

Lưu nội dung thành `recreate-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: recreate-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: recreate-web
  namespace: recreate-lab
  labels:
    app: recreate-web
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: recreate-web
  template:
    metadata:
      labels:
        app: recreate-web
    spec:
      terminationGracePeriodSeconds: 5
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              sleep "$STARTUP_DELAY_SECONDS"
              printf '%s\n' "$APP_VERSION" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: APP_VERSION
              value: "v1"
            - name: STARTUP_DELAY_SECONDS
              value: "0"
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: recreate-web
  namespace: recreate-lab
spec:
  type: ClusterIP
  selector:
    app: recreate-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: traffic-client
  namespace: recreate-lab
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if body="$(wget -q -T 2 -O - http://recreate-web/ 2>/dev/null)"; then
              echo "OK $body"
            else
              echo "UNAVAILABLE"
            fi
            sleep 1
          done
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Ý nghĩa từng thành phần:** BusyBox `httpd` phản hồi nội dung `APP_VERSION` (`v1` hoặc `v2`) ở `/`. Biến `STARTUP_DELAY_SECONDS` trì hoãn thời điểm HTTP server lắng nghe; khi đổi từ `0` sang `12`, Pod mới cần khởi động xong mới vượt readiness. Client Pod liên tục gửi request tới **Service DNS**, ghi `OK v1`, `OK v2` hoặc `UNAVAILABLE` ra stdout.

Hành vi `UNAVAILABLE` trong lab có thể do Service chưa có endpoint Ready hoặc đường kết nối tạm lỗi khi rollout. Lab được thiết kế để thấy gián đoạn từ góc nhìn client; cần đối chiếu EndpointSlice và Pod status để xác nhận nguyên nhân, không suy từ một dòng log duy nhất.

### 7.3. Tạo resource và quan sát trạng thái đầu

```bash
kubectl --context LAB_CONTEXT apply -f recreate-demo.yaml
kubectl --context LAB_CONTEXT -n recreate-lab rollout status deployment/recreate-web --timeout=180s
kubectl --context LAB_CONTEXT -n recreate-lab wait --for=condition=Ready pod/traffic-client --timeout=120s
kubectl --context LAB_CONTEXT -n recreate-lab get deployments,replicasets,pods,services -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web
```

Kỳ vọng: Deployment có `2/2` replica Ready, có một ReplicaSet đang giữ `2` Pod chạy `v1`, client Pod ở trạng thái Ready và Service có endpoint hướng tới các Pod backend. Nếu image không tải được hoặc Pod đang `Pending`, hãy khắc phục trước khi thử cập nhật.

Ở **terminal A**, bắt đầu theo dõi kết quả request:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab logs pod/traffic-client -c client --follow --timestamps
```

Bạn sẽ thấy các dòng `OK v1` liên tiếp khi Pod đã Ready. Nhấn `Ctrl+C` khi muốn dừng theo dõi; lệnh này chỉ dừng client `kubectl logs`, **không dừng traffic-client Pod**.

Ở **terminal B**, quan sát quá trình tạo/xóa Pod:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get pods -l app=recreate-web --watch
```

Để quan sát endpoint riêng, có thể mở thêm terminal:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web --watch
```

Số lượng endpoint ở output rút gọn có thể không thể hiện mọi điều kiện; khi cần, dùng `-o yaml` để xem `conditions.ready`/`terminating`.

### 7.4. Cập nhật Pod template từ v1 sang v2

Ở **terminal C**, khi các phiên theo dõi đã chạy, thực hiện:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab set env deployment/recreate-web APP_VERSION=v2 STARTUP_DELAY_SECONDS=12
kubectl --context LAB_CONTEXT -n recreate-lab rollout status deployment/recreate-web --timeout=180s
```

Lệnh `set env` sửa `spec.template.spec.containers[0].env`. Kubernetes tạo một revision/ReplicaSet mới của Deployment, tiến hành **Recreate** và chỉ tạo Pod mới sau khi hạ thế hệ cũ theo cơ chế controller.

Ở terminal A, quan sát một chuỗi tương tự:

```text
OK v1
OK v1
UNAVAILABLE
UNAVAILABLE
...
OK v2
OK v2
```

Đây là **ví dụ diễn tiến**, không phải output cam kết. Số lượt `UNAVAILABLE` và khoảng thời gian cụ thể phụ thuộc scheduling, image cache, tốc độ Pod termination, kubelet, readiness và dataplane của cluster. Khi cập nhật thành công, chặn thời gian `12` giây của phiên bản mới khiến khoảng không phục vụ dễ thấy hơn.

Kiểm tra lại các thế hệ và endpoints:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get deployment recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get replicasets -l app=recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get pods -l app=recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web -o yaml
kubectl --context LAB_CONTEXT -n recreate-lab rollout history deployment/recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get events --sort-by=.metadata.creationTimestamp
```

Kỳ vọng: ReplicaSet v1 vẫn có thể được giữ với `0` replica, ReplicaSet v2 đạt `2` replica; client bắt đầu nhận `v2`. Khi Service có endpoint Ready trở lại, các request mới tới `recreate-web` có thể tiếp tục thành công.

### 7.5. Phân tích bài lab

Trả lời bằng bằng chứng từ lệnh:

1. Trước rollout có bao nhiêu Pod backend Ready? Sau khi cập nhật, lúc nào các Pod cũ bắt đầu `Terminating`?
2. ReplicaSet nào ở `0` replica và ReplicaSet nào ở `2` replica sau rollout?
3. Khi client ghi `UNAVAILABLE`, `EndpointSlice` còn endpoint `ready: true` hay không?
4. Sau bao lâu các dòng `OK v2` xuất hiện? Phần thời gian nào do `STARTUP_DELAY_SECONDS`, phần nào do lập lịch và thời gian probe?
5. Dù có `replicas: 2`, vì sao vẫn có gián đoạn? Thêm replica lên `3` **trong cùng chiến lược Recreate** có giải quyết được bản chất khoảng trống không?

**Điểm rút ra:** thay đổi trạng thái mong muốn được controller thực hiện đúng, nhưng “đúng theo Recreate” và “liên tục phục vụ” là hai mục tiêu có thể mâu thuẫn. Phải chọn chiến lược theo yêu cầu thực tế của hệ thống.

## 8. Rollback và xử lý rollout không thành công

### 8.1. Xác định revision hiện tại và lịch sử

```bash
kubectl --context LAB_CONTEXT -n recreate-lab rollout history deployment/recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab describe deployment recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get replicasets -l app=recreate-web -o wide
```

`rollout history` cho biết các revision còn lưu. Nếu có đủ lịch sử, có thể quay lại revision trước bằng lệnh:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab rollout undo deployment/recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab rollout status deployment/recreate-web --timeout=180s
```

Trong lab, quay lại Pod template `v1` đồng thời bỏ warm-up `12` giây. **Rollback của Deployment dùng lại chiến lược Recreate**, nên cũng có thể tạo **một khoảng gián đoạn mới**. Hãy giữ terminal client `logs --follow` để quan sát nếu muốn.

Không suy ra rằng rollback image/Pod template có thể tự rollback database schema, queue message, data migration hoặc resource ngoài cluster. Nếu các thay đổi đó không tương thích ngược, cần một kế hoạch khôi phục riêng trước khi chọn `rollout undo`.

### 8.2. `ProgressDeadlineExceeded` nghĩa là gì?

Nếu Pod mới không Ready trong ngưỡng `progressDeadlineSeconds`, Deployment có thể đặt condition:

```text
type: Progressing
status: "False"
reason: ProgressDeadlineExceeded
```

Đây là một **tín hiệu rollout chưa tiến triển đúng hạn**, không phải rollback tự động. Cần đọc cả `status.conditions` và trạng thái ReplicaSet/Pod thực tế:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get deployment recreate-web -o yaml
kubectl --context LAB_CONTEXT -n recreate-lab describe deployment recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get pods -l app=recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get events --sort-by=.metadata.creationTimestamp
```

`--timeout=180s` của `rollout status` chỉ giới hạn thời gian CLI đợi; nó không đồng nghĩa ứng dụng “bị lỗi sau đúng 180 giây”. Khi lệnh timeout, kiểm tra điều kiện thật trước khi đưa quyết định.

### 8.3. Nếu Pod mới không chạy được

Với Recreate, đây là tình huống cần phản ứng nhanh vì Pod cũ đã bị giảm xuống 0. Runbook:

1. **Xác minh context, namespace, Deployment, revision và thời điểm bắt đầu lỗi**; tránh áp dụng lệnh khôi phục lên môi trường khác.
2. Đọc `rollout status`, `describe deployment`, `get pods`, `describe pod` và Events để phân biệt `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, readiness fail, PVC mount hoặc quota.
3. Nếu lỗi nằm ở readiness/config dễ sửa và không liên quan dữ liệu, sửa nguồn manifest/Helm/GitOps rồi rollout lại.
4. Nếu cần quay lại revision còn hợp lệ, kiểm tra tương thích dữ liệu rồi `rollout undo` hoặc redeploy phiên bản đã biết tốt theo quy trình.
5. Đọc lại EndpointSlice và test request từ client. Chỉ xem xử lý hoàn tất khi **khả năng phục vụ thực tế** phục hồi, không chỉ khi API báo Deployment đã cập nhật.

Không sửa `status` bằng tay hoặc xóa ReplicaSet tùy tiện để “ép xanh” rollout; controller sẽ tiếp tục hội tụ theo cấu hình đã khai báo.

## 9. Những sự cố thường gặp với Recreate

| Hiện tượng | Nguyên nhân có thể | Bước xác minh / hướng giải quyết |
| --- | --- | --- |
| Service có tên/ClusterIP nhưng request lỗi suốt rollout | Không có endpoint Ready khi Pod cũ đã dừng và Pod mới chưa Ready | `get endpointslices`, `get pods`, readiness, client log; cân nhắc chiến lược phù hợp SLO |
| Deployment `Available=False` quá lâu | Pod mới chưa đáp ứng minimum availability, chưa Ready hoặc chưa chạy | `describe deployment`, Events và Pod status |
| Pod mới `Pending` | Thiếu CPU/RAM, taint/toleration, affinity, PVC hoặc quota | `describe pod` xem Events; kiểm tra node và scheduling |
| Pod `ImagePullBackOff` | Image/tag sai, registry không truy cập hoặc thiếu image pull credentials | `describe pod`, kiểm tra registry và Secret cấu hình |
| Pod mới `Running` nhưng Service chưa phục vụ | Readiness fail, selector sai hoặc targetPort sai | `describe pod`, `get endpointslices -o yaml`, `get svc -o yaml` |
| Client không thấy bản mới dù rollout thành công | Client cache, truy cập IP cũ, ingress/gateway cấu hình khác hoặc log chưa cập nhật | Kiểm tra Service DNS, EndpointSlice, router và nội dung response |
| `rollout status` timeout | Rollout tiến triển chậm hoặc lỗi; timeout của client bị vượt | `get deployment -o yaml`, `describe`, `status.conditions` và Events |
| `rollout undo` không khôi phục ứng dụng | Revision đã bị dọn, thay đổi dữ liệu không tương thích, lỗi hạ tầng còn đó | `rollout history`, đánh giá migration và kiểm tra backend |
| Dù dùng Recreate vẫn thấy tiến trình cũ hoạt động | Forced deletion/node mất kết nối, workload khác còn chạy, ứng dụng ngoài Deployment | Kiểm tra UID/ownerReferences, node, tiến trình và cơ chế độc quyền ở tầng dữ liệu |
| Có PDB nhưng vẫn downtime | PDB không ngăn rollout của Deployment theo cách bảo đảm availability | Dùng chiến lược phù hợp, readiness và kế hoạch bảo trì |
| HPA đang thay `replicas` | HPA controller có thể ghi lại số replica theo metrics | Kiểm tra HPA/scale subresource; không mặc định giá trị `replicas` thủ công sẽ giữ nguyên |
| PVC bị chặn attach khi chuyển Pod | Storage backend, volume mode/access mode, detach hoặc scheduling | `describe pvc/pv/pod`, CSI controller và chính sách truy cập volume |

Lệnh kiểm tra nền tảng trong namespace lab:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get deployments,replicasets,pods,services -o wide
kubectl --context LAB_CONTEXT -n recreate-lab describe deployment recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web -o yaml
kubectl --context LAB_CONTEXT -n recreate-lab logs pod/traffic-client --tail=60 --timestamps
```

Lệnh đọc cần RBAC tương ứng như `get/list` cho Deployment, ReplicaSet, Pod, Service, EndpointSlice và `get pods/log`; thao tác `set env`, `rollout undo` hay xóa namespace cần quyền ghi riêng. Nếu gặp `Forbidden`, kiểm tra danh tính trong kubeconfig và RoleBinding; không cấp `cluster-admin` chỉ để hoàn tất lab.

## 10. Khi mang Recreate vào hệ thống thực

Recreate có thể là chiến lược đúng cho một ứng dụng không cho phép hai thế hệ cùng chạy, nhưng cần quản lý downtime như một phần **quy trình thay đổi đã dự kiến**.

### Trước rollout

1. Xác nhận mức độ gián đoạn có thể chấp nhận (SLO, thời gian bảo trì, cảnh báo, điều phối người dùng và các client retry).
2. Ghi nhận revision/image đã kiểm chứng và các thay đổi Pod template. Trong production, cố định image bằng tag phiên bản/digest đã kiểm tra, không phụ thuộc vào tag `latest` hoặc tag biến động.
3. Xác minh readiness, startup, shutdown và `preStop`/grace period của ứng dụng; phân biệt “pod đang chạy” với “ứng dụng phục vụ được”.
4. Kiểm tra compatibility của database/schema, cache, queue, volume, external services và tác động tới dữ liệu tồn tại.
5. Xác minh đủ tài nguyên node cho Pod mới, quota, registry, CNI, PVC/CSI, RBAC và chính sách admission.
6. Chuẩn bị rollback và kế hoạch khôi phục dữ liệu nếu schema hoặc side effect không thể đảo ngược; bảo đảm revision cần thiết còn được lưu.

### Trong rollout

1. Triển khai bằng hệ thống quản lý trạng thái mong muốn (manifest, Helm, GitOps/IaC theo quy trình tổ chức).
2. Theo dõi `rollout status`, ReplicaSet, Pod và EndpointSlice; đo thời gian thất bại thực tế bằng probe/client từ góc nhìn người sử dụng.
3. Đọc Events, log, readiness và metric để phân biệt ngừng phục vụ đúng kỳ vọng của Recreate với lỗi mới phát sinh.
4. Không tự chỉnh `spec.replicas` hoặc xóa Pod trong lúc rollout nếu không có lý do và quy trình rõ ràng; can thiệp thủ công có thể làm khó phân tích thứ tự trạng thái.

### Sau rollout

1. Xác nhận Pod mới Ready, Service có endpoint hoạt động và luồng request nghiệp vụ phục hồi.
2. Kiểm tra SLO, mã lỗi, latency, reconnect, queue backlog và các hành vi hậu cập nhật.
3. Đối chiếu revision cuối, Pod image, biến môi trường và log rollout với nguồn manifest.
4. Lưu kết quả bảo trì và downtime thực đo; cập nhật kế hoạch nếu khoảng gián đoạn vượt mục tiêu.

### 10.1. Dọn namespace lab

Sau khi xong bài lab, chỉ xóa namespace `recreate-lab` nếu **chắc chắn do bạn tạo và không chứa tài nguyên ngoài phạm vi thực hành**:

```bash
kubectl --context LAB_CONTEXT get namespace recreate-lab
kubectl --context LAB_CONTEXT -n recreate-lab get deployments,replicasets,pods,services
kubectl --context LAB_CONTEXT delete namespace recreate-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/recreate-lab --timeout=120s
```

Nếu đã có tài nguyên khác dùng chung namespace, chỉ xóa các đối tượng do bài tạo thay vì xóa cả namespace. Nếu namespace `Terminating` lâu, xem tài nguyên/finalizer và Events trước khi can thiệp. Không cần xóa cluster kind/minikube sau lab nếu còn bài học khác cần sử dụng.

## 11. Câu hỏi và bài tập tự đánh giá

1. **Deployment có `replicas: 3` và `strategy: Recreate`. Chỉ sửa image trong Pod template; vì sao vẫn có thể ngừng phục vụ?** Controller hạ cả thế hệ cũ trước khi Pod mới Ready; số replica mong muốn sau rollout không đảm bảo luôn có endpoint trong khi chuyển thế hệ.
2. **Chỉ tăng `replicas` từ 2 lên 4 có làm chạy quá trình Recreate giữa hai revision không?** Không. Đây là scale bình thường; `spec.template` không đổi nên không tạo revision mới.
3. **Service giữ ClusterIP, client có được bảo đảm truy cập liên tục không?** Không. Service cần endpoint Ready phía sau. Giữ VIP/DNS ổn định không tự bù khoảng trống backend.
4. **Vì sao `readinessProbe` không loại bỏ downtime của Recreate?** Nó lọc Pod chưa phục vụ được; khi Pod cũ đã ngừng và Pod mới chưa Ready, Service vẫn không có endpoint sẵn sàng.
5. **Nếu ứng dụng không chấp nhận hai phiên bản cùng chạy, dùng Recreate có đủ bảo đảm chỉ một writer?** Không tuyệt đối. Cần kiểm tra workload khác, node mất kết nối, forced deletion và sử dụng fencing/lock ở tầng dữ liệu nếu yêu cầu tính độc quyền mạnh.
6. **Khi nào RollingUpdate thích hợp hơn?** Khi ứng dụng chịu được hai phiên bản song song, có đủ capacity, readiness đúng và yêu cầu giảm/loại bỏ gián đoạn.
7. **Có nên đặt `maxSurge: 1` cho `strategy.type: Recreate`?** Không. `maxSurge` và `maxUnavailable` thuộc `rollingUpdate`; phải bỏ cấu hình đó với Recreate.
8. **`ProgressDeadlineExceeded` có tự khôi phục revision cũ không?** Không. Đây là condition báo thiếu tiến triển; người vận hành hoặc hệ thống CD phải quyết định xử lý.
9. **`rollout undo` một Deployment dùng Recreate có thể tạo downtime mới không?** Có, vì rollback cũng cập nhật Pod template theo chiến lược Recreate hiện hành.
10. **Client ghi `UNAVAILABLE` giữa rollout, bạn nên kiểm tra gì đầu tiên?** Pod/ReplicaSet, readiness, EndpointSlice và Events; sau đó mới mở rộng sang DNS, dataplane, resource và ứng dụng.

### Ghi nhớ

- **`Recreate` chuyển thế hệ theo thứ tự dừng cũ rồi khởi chạy mới.** Đây là quyết định chủ đích về tương thích và vận hành, thường đánh đổi bằng downtime.
- **ReplicaSet và Pod là đối tượng thực thi của Deployment; Service không tạo tính sẵn sàng nếu endpoint Ready trống.**
- **`spec.template` đổi mới tạo rollout**; chỉ scale `spec.replicas` không làm chuyển revision Recreate.
- **Readiness, shutdown, startup và thời gian scheduling** quyết định mức độ gián đoạn, nhưng không biến Recreate thành chiến lược zero-downtime.
- **Rollback không hoàn tác thay đổi dữ liệu** và trên Deployment Recreate còn có thể gây gián đoạn lần nữa.
- **Luôn xác minh context, môi trường, quyền và kế hoạch khôi phục;** theo dõi trạng thái mong muốn lẫn khả năng phục vụ thực từ phía client.

Khi chọn chiến lược cập nhật Deployment, câu hỏi quan trọng là: **hệ thống chịu được hai thế hệ Pod tồn tại song song đến mức nào, và người dùng chịu được bao nhiêu thời gian không có backend phục vụ?** Trả lời bằng yêu cầu thực tế và bài đo từ lab sẽ giúp chọn Recreate hoặc RollingUpdate có cơ sở.
