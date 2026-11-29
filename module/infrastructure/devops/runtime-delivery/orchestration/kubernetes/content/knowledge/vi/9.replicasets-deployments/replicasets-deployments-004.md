# Thay đổi Pod template và điều kiện tạo phiên bản triển khai mới

Một Deployment Kubernetes không lưu phiên bản triển khai chỉ vì bạn chạy `kubectl apply` thêm một lần. **Deployment revision** (phiên bản rollout) gắn với thay đổi của **Pod template**, tức `Deployment.spec.template`. Khi Pod template thực sự thay đổi, Deployment controller thực hiện một đợt triển khai mới bằng cách điều chỉnh các ReplicaSet; trái lại, việc tăng số replica, đổi nhãn của chính Deployment hoặc sửa dữ liệu trong một ConfigMap riêng lẻ **không tự tạo revision mới**.

Trong chương **ReplicaSet và Deployment** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, đây là kiến thức cốt lõi để quản lý trạng thái mong muốn của workload. Nó liên kết việc cập nhật image, cấu hình, probe, tài nguyên CPU/RAM và Service với cơ chế điều phối Pod, scheduling, networking, RBAC, autoscaling và vận hành an toàn trên cluster.

Sau bài học, bạn có thể:

- Xác định chính xác `spec.template`, phân biệt Pod template với metadata và cấu hình cấp Deployment.
- Giải thích **khi nào có một rollout/revision mới** và khi nào chỉ có thay đổi scale hoặc metadata.
- Nhận biết quan hệ **Deployment → ReplicaSet → Pod**, cơ chế so sánh Pod template và nhãn `pod-template-hash`.
- Phân biệt **revision**, `metadata.generation`, `status.observedGeneration` và `metadata.resourceVersion`.
- Thực hành thay đổi Pod template, theo dõi ReplicaSet, kiểm tra điều kiện hoàn tất, và rollback có kiểm soát.
- Xử lý các trường hợp ConfigMap/Secret đổi nhưng không rollout, image tag được ghi đè, Pod bị sửa trực tiếp hoặc Deployment bị tạm dừng.

## 1. Ba lớp: Deployment, ReplicaSet và Pod

Deployment là đối tượng cấp cao mô tả cách duy trì và cập nhật một nhóm Pod. Nó **không tự chạy container**. Thay vào đó:

1. **Deployment controller** theo dõi Deployment và tạo hoặc chọn ReplicaSet có Pod template tương ứng.
2. **ReplicaSet controller** duy trì số Pod mà ReplicaSet phải quản lý.
3. **Scheduler** gán Pod vào node phù hợp; **kubelet** phối hợp runtime, CNI và storage driver để khởi chạy container.
4. Readiness và các điều kiện liên quan quyết định khi nào Pod thực sự đủ điều kiện phục vụ lưu lượng qua Service.

```mermaid
flowchart TD
    D["Deployment: desired replicas + Pod template"] --> DC["Deployment controller"]
    DC --> OLD["ReplicaSet cũ: template A"]
    DC --> NEW["ReplicaSet mới: template B"]
    OLD --> OP["Pod phiên bản A"]
    NEW --> NP["Pod phiên bản B"]
    NP --> K["Scheduler → kubelet → container runtime"]
    K --> READY{"Pod Ready?"}
    READY -- "Có" --> SVC["Có thể là backend Service nếu selector khớp"]
    READY -- "Chưa" --> WAIT["Chưa đủ điều kiện nhận traffic thường lệ"]
```

Sơ đồ trên là logic: các controller thực tế đọc/ghi đối tượng qua Kubernetes API server, không điều khiển trực tiếp runtime trên node. Trong quá trình rolling update, **ReplicaSet cũ và mới có thể cùng tồn tại** để giữ khả năng phục vụ trong lúc các Pod mới khởi chạy.

### Pod template chính là gì?

Pod template là toàn bộ đối tượng **`spec.template`** của Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  labels:
    team: platform
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
      annotations:
        training.example.com/config-version: "v1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
```

Phân biệt rõ:

| Trường | Phạm vi | Có thuộc Pod template? |
| --- | --- | --- |
| `metadata.labels.team` | Metadata của **Deployment** | Không |
| `spec.replicas` | Số bản sao mong muốn | Không |
| `spec.strategy` | Cách Deployment cập nhật workload | Không |
| `spec.selector` | Bộ chọn Pod/ReplicaSet do Deployment quản lý | Không |
| `spec.template.metadata.labels` | Nhãn đặt lên **Pod được tạo** | **Có** |
| `spec.template.metadata.annotations` | Annotation đặt lên **Pod được tạo** | **Có** |
| `spec.template.spec.containers[].image` | Image container | **Có** |
| `spec.template.spec.containers[].env` | Biến môi trường container | **Có** |
| `spec.template.spec.containers[].resources` | Requests/limits container | **Có** |
| `spec.template.spec.containers[].readinessProbe` | Readiness probe | **Có** |

Tương tự, thay `command`, `args`, `workingDir`, volume, `serviceAccountName` hoặc security context **trong Pod template** là thay đổi thuộc `spec.template`. Phạm vi và cách so sánh cụ thể dựa trên đối tượng mà API server lưu sau khi xử lý mặc định/admission, không dựa trên việc file YAML có thêm khoảng trắng hay comment.

## 2. Quy tắc tạo Deployment revision

**Quy tắc chính:** một revision mới được ghi nhận khi **Pod template (`.spec.template`) của Deployment thay đổi**. Deployment controller sẽ tìm ReplicaSet có template phù hợp, hoặc tạo ReplicaSet mới nếu chưa có một ReplicaSet tương ứng.

Các nhóm tình huống:

| Thao tác | `spec.template` thay đổi? | Thường tạo revision mới? | Giải thích |
| --- | --- | --- | --- |
| Đổi image từ tag/digest A sang B trong Pod template | Có | **Có** | Các Pod mới cần dùng image theo khai báo mới |
| Đổi `env`, `command`, `args`, resources hoặc probes trong template | Có | **Có** | Cấu hình runtime của Pod tương lai thay đổi |
| Thêm annotation vào `spec.template.metadata.annotations` | Có | **Có** | Metadata Pod template thay đổi, có thể dùng để yêu cầu restart |
| Thêm label vào `spec.template.metadata.labels` | Có | **Có** | Cần giữ label phù hợp selector bất biến của Deployment |
| Đổi `spec.replicas` từ 2 thành 3 | Không | **Không** | Chỉ yêu cầu thêm/bớt bản sao theo template hiện tại |
| HPA điều chỉnh số replica qua scale subresource | Không | **Không** | Autoscaling không tự đổi template |
| Sửa `Deployment.metadata.labels` hoặc annotation của Deployment | Không | **Không** | Metadata cấp Deployment khác metadata của Pod template |
| Chỉnh `spec.strategy` hoặc `progressDeadlineSeconds` | Không | **Không** | Có thể đổi cách điều phối, nhưng không đổi nội dung Pod template |
| Đổi dữ liệu ConfigMap/Secret mà Pod tham chiếu | Không, nếu không sửa template | **Không** | Đối tượng ConfigMap/Secret riêng không phải Pod template |
| Áp dụng lại YAML có cùng trạng thái hiệu lực | Không | **Không** | `apply` lặp lại không phải một lần release mới |
| Xóa Pod do ReplicaSet quản lý, để controller tạo lại | Không | **Không** | ReplicaSet phục hồi số lượng; không có template mới |
| `kubectl rollout restart` | Có, do cập nhật annotation trong template | **Có, khi annotation đổi** | Yêu cầu các Pod được tái tạo qua rollout |

**Lưu ý ngoại lệ:** Trong rollback hoặc khi quay lại đúng một Pod template lịch sử, Deployment controller có thể **tái sử dụng ReplicaSet cũ** thay vì bắt buộc tạo một ReplicaSet mới. Vì vậy “revision mới” và “mỗi lần phải có một ReplicaSet hoàn toàn mới” không phải hai phát biểu tương đương trong mọi trường hợp.

### 2.1. Vì sao “chỉnh Deployment” chưa chắc “ra bản mới”?

Kubernetes không so sánh hai file YAML bằng text. Một comment như `# release notes` hoặc việc đổi thứ tự các key hợp lệ trong YAML thường **không làm đổi Pod template có hiệu lực**. Tương tự, thay `spec.replicas` đổi trạng thái mong muốn về số lượng nhưng không đòi một phiên bản cấu hình Pod mới.

Ngược lại, một annotation nằm trong `spec.template.metadata.annotations` dù **không được ứng dụng đọc** vẫn thay đổi template; controller có thể tạo revision và rolling update. Đây chính là cơ chế được dùng để triển khai lại Pod khi cần nhận cấu hình mới.

### 2.2. Nhãn selector cần được bảo toàn

Deployment `apps/v1` yêu cầu `spec.selector` khớp nhãn Pod template và selector **không thể đổi tùy tiện sau khi tạo Deployment**. Ví dụ:

```yaml
spec:
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
        release: v2
```

Thêm `release: v2` vào template có thể tạo revision, miễn vẫn giữ `app: web-demo`. Nếu bạn bỏ `app: web-demo` khỏi template trong khi `spec.selector.matchLabels.app` vẫn yêu cầu nhãn đó, request sẽ bị validation từ chối. Service có selector riêng; đổi Pod labels cũng có thể vô tình khiến Service không còn chọn được backend.

## 3. Controller phát hiện thay đổi và luân chuyển ReplicaSet thế nào?

Sau khi API server chấp nhận một thay đổi Deployment:

1. Deployment controller quan sát trạng thái mới, so Pod template của Deployment với các ReplicaSet mà nó quản lý.
2. Nếu template thay đổi, controller chọn ReplicaSet đã có template tương ứng hoặc tạo ReplicaSet mới; Pod template trong ReplicaSet bao gồm nhãn `pod-template-hash` do controller thêm để phân biệt các nhóm Pod.
3. Với chiến lược **RollingUpdate**, controller tăng số replica của ReplicaSet mới và giảm ReplicaSet cũ theo giới hạn `maxSurge`, `maxUnavailable`.
4. ReplicaSet controller tạo Pod; scheduler, kubelet, runtime, CNI và volume driver tiếp tục xử lý việc đưa Pod vào trạng thái chạy.
5. Khi đủ Pod mới Available, controller hoàn tất rollout, giảm dần replica cũ và duy trì các ReplicaSet lịch sử theo `revisionHistoryLimit`.

```mermaid
flowchart TD
    APPLY["Manifest/patch tới kube-apiserver"] --> CHANGE{"Pod template có thay đổi?"}
    CHANGE -- "Không" --> SAME["Cập nhật metadata/replicas/strategy nếu cần; không tạo revision vì template"]
    CHANGE -- "Có" --> FIND{"Có ReplicaSet lịch sử khớp template mới?"}
    FIND -- "Có" --> REUSE["Tái sử dụng và điều chỉnh ReplicaSet phù hợp"]
    FIND -- "Không" --> CREATE["Tạo ReplicaSet với Pod template mới"]
    REUSE --> ROLL["Điều phối số replica theo strategy"]
    CREATE --> ROLL
    ROLL --> PODS["ReplicaSet tạo Pod, Pod được schedule và chạy"]
    PODS --> READY{"Đủ Pod Available?"}
    READY -- "Chưa" --> OBS["Tiếp tục theo dõi; có thể báo tiến độ chậm"]
    READY -- "Đã đủ" --> FIN["Rollout hoàn tất; giữ/xóa lịch sử theo policy"]
```

**`pod-template-hash` không phải “mã phiên bản ứng dụng” do người dùng quản lý.** Hash giúp Deployment phân biệt các ReplicaSet/Pod được sinh từ những template khác nhau. Đừng phụ thuộc vào giá trị hash để định tuyến release hoặc dùng nó thay cho tag/digest image. Nhãn hash được controller quản lý và có thể được điều chỉnh để giải quyết va chạm.

### 3.1. Lúc rollout, các Pod cũ có biến mất ngay không?

Thông thường **không** với RollingUpdate. Ví dụ:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Giả sử Deployment cần hai Pod:

- `maxSurge: 1` cho phép số Pod dự kiến vượt số replica mong muốn tối đa một Pod trong quá trình update (có thể thấy tạm thời tới ba Pod).
- `maxUnavailable: 0` yêu cầu không chủ động giảm số Pod Available dưới mức mong muốn khi tiến hành rolling update theo quy tắc controller.
- Pod mới phải được tạo, khởi chạy và đạt các điều kiện Available trước khi controller tiếp tục loại Pod cũ theo chiến lược.

Cơ chế này giúp giảm gián đoạn có chủ đích, **không cam kết zero downtime**: lỗi node, Pod chưa Ready, thiếu capacity, kết nối đang mở hoặc ứng dụng không hỗ trợ graceful shutdown vẫn có thể gây lỗi request.

Với `strategy.type: Recreate`, các Pod cũ được kết thúc trước khi tạo Pod mới theo chiến lược của Deployment; cách này có thể làm gián đoạn rõ rệt, thường dành cho ứng dụng không thể chạy hai phiên bản đồng thời.

### 3.2. ReplicaSet không phải điểm chỉnh sửa trực tiếp

Deployment là **nguồn sự thật** cho Pod template và chiến lược rollout. Sửa thẳng ReplicaSet do Deployment quản lý hoặc sửa/xóa từng Pod để “đổi version” không phải quy trình release ổn định: controller có thể khôi phục hoặc tạo lại Pod theo template của Deployment. Hãy sửa **`Deployment.spec.template`**, rồi quan sát rollout và ReplicaSet qua API.

## 4. Revision khác generation và resourceVersion

Khi quan sát một Deployment, bạn có thể thấy nhiều trường giống “phiên bản” nhưng mang nghĩa khác nhau:

| Trường/khái niệm | Đại diện cho điều gì? | Khi nào thay đổi? |
| --- | --- | --- |
| **Deployment revision** | Mốc lịch sử của lần cập nhật **Pod template** do Deployment controller quản lý | Khi có rollout template mới được xử lý; có thể xem qua `rollout history` và annotation revision trên ReplicaSet |
| `metadata.generation` | Thế hệ **spec của Deployment** | Có thể tăng khi spec đổi, kể cả thay `replicas` không tạo revision |
| `status.observedGeneration` | Thế hệ spec mà controller **đã quan sát/xử lý** theo trạng thái báo về | Tăng khi controller bắt kịp generation mới |
| `metadata.resourceVersion` | Định danh phiên bản đối tượng API dùng cho cơ chế concurrency/watch | Có thể đổi cả khi metadata hoặc status đổi; **không phải** số release |
| Image tag/digest | Tham chiếu artifact chạy trong container | Chỉ thay trong Pod template khi manifest cập nhật; tag bên registry có thể bị ghi đè mà YAML không đổi |
| Pod UID | Định danh của một đối tượng Pod | Thay khi Pod mới được tạo; restart container trong cùng Pod không nhất thiết thay UID |

Ví dụ:

```text
Lần 1: tạo Deployment với template A  → revision 1, generation ban đầu
Lần 2: scale replicas 2 → 3          → generation có thể tăng; revision vẫn 1
Lần 3: sửa image trong template       → revision mới, generation tăng
Lần 4: cập nhật Deployment annotation → resourceVersion đổi; revision không tăng
```

**Không dùng `metadata.generation` để đặt tên release** hoặc suy ra có bao nhiêu Pod template đã triển khai. Generation có thể tăng bởi những thay đổi ngoài template. `observedGeneration` cho biết controller đã nhìn thấy một phiên bản spec, nhưng **không chứng minh rollout thành công hay Pod Ready**.

### 4.1. Quan sát các giá trị trên cluster

```bash
kubectl -n deploy-template-lab get deployment web-demo \
  -o jsonpath='{.metadata.generation}{" observed="}{.status.observedGeneration}{"\n"}'

kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo -o wide
```

Chỉ chạy các lệnh này **sau khi tạo** bài thực hành ở phần tiếp theo hoặc thay tên Deployment/namespace bằng giá trị thật.

Các ReplicaSet cũ có thể được giữ ở mức `replicas: 0` để rollback. Kubernetes không lưu lịch sử mã nguồn, toàn bộ manifest Git hoặc dữ liệu ConfigMap/Secret trong một Deployment revision; để truy vết release đầy đủ, cần kết hợp CI/CD, version control, image digest, audit và nguồn cấu hình ngoài Deployment.

## 5. Thực hành: phân biệt scale, metadata change và Pod template change

Thực hành trên cluster học tập có `kubectl`, quyền tạo namespace/Deployment/Service và node có thể kéo image nginx công khai. Những lệnh này **thay đổi** trạng thái cluster; không dùng trực tiếp trên production. Nếu không có quyền tạo namespace, dùng namespace riêng do quản trị viên cấp và thay tên nhất quán.

### 5.1. Tạo namespace thử nghiệm

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace deploy-template-lab
kubectl auth can-i create deployments -n deploy-template-lab
kubectl auth can-i create services -n deploy-template-lab
```

Nếu namespace đã tồn tại và có người sở hữu, không ghi đè; hãy dùng namespace riêng khác.

### 5.2. Lưu manifest `web-demo.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  labels:
    app: web-demo
    owner: training
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
        component: frontend
      annotations:
        training.example.com/config-version: "v1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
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
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

File **không ghi namespace** để có thể chọn namespace bằng `-n deploy-template-lab`. Deployment quản lý hai Pod, còn Service chọn Pod có nhãn `app: web-demo` trong cùng namespace. `readinessProbe` kiểm tra đường `/` trên nginx. Image tag công khai phù hợp demo, nhưng tag có thể thay đổi; môi trường release nghiêm ngặt nên dùng image đã kiểm duyệt và ghim digest.

### 5.3. Tạo revision đầu tiên

```bash
# Hỏi API server kiểm tra schema/admission, không tạo resource
kubectl -n deploy-template-lab apply --dry-run=server -f web-demo.yaml

# Gửi khai báo
kubectl -n deploy-template-lab apply -f web-demo.yaml

# Đợi Deployment hội tụ
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s

# Xem lịch sử, ReplicaSet, Pod và Service
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get deployment,replicaset,pod -o wide
kubectl -n deploy-template-lab get service web-demo
```

Trong namespace mới và khi không có admission làm thay đổi ngoài dự kiến, kết quả thường là **một ReplicaSet** quản lý **hai Pod** của template đầu tiên. Lịch sử rollout ban đầu có thể hiển thị **revision 1**. Tên ReplicaSet được bổ sung suffix hash, ví dụ dạng `web-demo-<hash>`; hash thực tế phụ thuộc template.

Đọc tình trạng chi tiết:

```bash
kubectl -n deploy-template-lab describe deployment web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo --show-labels
kubectl -n deploy-template-lab get pods -l app=web-demo -o wide
```

Nếu rollout status chưa hoàn tất, đọc Events và `describe` trước khi tiếp tục; thiếu tài nguyên node, lỗi image pull hoặc readiness có thể khiến Pod mới chưa Available.

### 5.4. Thử thay đổi **không tạo revision**: scale

Tăng bản sao từ 2 lên 3:

```bash
kubectl -n deploy-template-lab scale deployment/web-demo --replicas=3
kubectl -n deploy-template-lab get deployment web-demo
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo
```

Quan sát: **ReplicaSet hiện tại cần ba Pod** nhưng không có một Pod template mới, nên không tạo revision chỉ bởi thao tác scale. `metadata.generation` của Deployment có thể tăng vì spec đổi; **đừng nhầm với revision**.

Trả số bản sao về 2 để tiết kiệm capacity trong lab:

```bash
kubectl -n deploy-template-lab scale deployment/web-demo --replicas=2
```

**Nếu Deployment thực tế đang do HPA quản lý**, thao tác scale tay có thể nhanh chóng bị HPA ghi đè. Không dùng `kubectl scale` như cách giữ replica cố định lâu dài khi HPA còn hoạt động.

### 5.5. Thử thay đổi **không tạo revision**: metadata của Deployment

```bash
kubectl -n deploy-template-lab annotate deployment/web-demo \
  training.example.com/change-note=deployment-only --overwrite

kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get deployment web-demo --show-labels
```

Annotation vừa thêm nằm ở **`Deployment.metadata.annotations`**. Nó **không phải** `Deployment.spec.template.metadata.annotations`, nên không tự làm các Pod được thay thế và không phát sinh revision do thay đổi này.

Nếu muốn nhìn rõ sự khác nhau:

```bash
kubectl -n deploy-template-lab get deployment web-demo \
  -o jsonpath='{.metadata.annotations}{"\n"}{.spec.template.metadata.annotations}{"\n"}'
```

Hai tập annotation ở hai cấp có ý nghĩa khác nhau. Thao tác quản trị metadata của Deployment không tự “đẩy annotation xuống Pod” đã tồn tại.

### 5.6. Thử thay đổi **có tạo revision**: `env` trong Pod template

`kubectl set env` cập nhật `containers[].env` bên trong **Pod template** của Deployment:

```bash
kubectl -n deploy-template-lab set env deployment/web-demo LAB_REVISION=v2
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s

kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo -o wide
kubectl -n deploy-template-lab get pods -l app=web-demo -o wide
```

Nginx mặc định không dùng biến `LAB_REVISION`; ví dụ này **chỉ nhằm làm thay đổi Pod template**. Vì template thực sự khác, controller triển khai bản mới. Khi rolling update hoàn tất, ReplicaSet cũ thường còn ở `DESIRED 0` và ReplicaSet mới quản lý hai Pod Ready. Lịch sử có thêm một revision, dù image nginx không đổi.

Xem biến trong template:

```bash
kubectl -n deploy-template-lab get deployment web-demo \
  -o jsonpath='{.spec.template.spec.containers[0].env}{"\n"}'
```

**Bằng chứng cần ghi lại:** revision trước/sau, tên ReplicaSet, số Pod Available và điều kiện rollout. Đừng kết luận thành công chỉ vì `kubectl set env` báo cập nhật.

### 5.7. Thử thay đổi **có tạo revision**: annotation **trong** Pod template

Lệnh `patch` dưới đây sửa **`spec.template.metadata.annotations`** (không phải metadata cấp Deployment):

```bash
kubectl -n deploy-template-lab patch deployment web-demo --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"training.example.com/config-version":"v2"}}}}}'

kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo
```

Annotation mới có thể tạo revision ngay cả khi nội dung container image không đổi. Đây là cơ chế dùng để yêu cầu rolling restart hoặc gắn checksum cấu hình vào Pod template. **Đặt lại đúng cùng giá trị v2** không tạo thêm revision nếu trạng thái template không thay đổi.

Khi muốn thử **đổi image**, có thể dùng một image thật đã được registry cung cấp và team cho phép:

```bash
# Chỉ thay nếu tag/image sau dấu "=" đã được xác minh tồn tại
kubectl -n deploy-template-lab set image deployment/web-demo \
  nginx=nginx:alpine

kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s
```

Trong ví dụ, `nginx:alpine` là một tag công khai thường gặp nhưng vẫn phụ thuộc quyền pull/khả dụng tại thời điểm thực hành; không dùng tag không được kiểm duyệt trong production. Nếu image thay đổi nhưng Pod không Ready, kiểm tra Events và logs rồi cân nhắc rollback.

### 5.8. Xem revision và rollback

```bash
# Xem các revision còn giữ theo revisionHistoryLimit
kubectl -n deploy-template-lab rollout history deployment/web-demo

# Xem chi tiết một revision khi tồn tại trong kết quả lịch sử
kubectl -n deploy-template-lab rollout history deployment/web-demo --revision=2

# Quay lại Pod template của revision trước đó
kubectl -n deploy-template-lab rollout undo deployment/web-demo
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s

# Kiểm tra Pod mới, ReplicaSet và điều kiện Deployment
kubectl -n deploy-template-lab get replicasets -l app=web-demo
kubectl -n deploy-template-lab describe deployment web-demo
```

`--revision=2` chỉ có ý nghĩa nếu revision 2 **vẫn còn trong lịch sử** của Deployment hiện tại; trong một cluster khác hoặc sau cleanup, revision đó có thể không tồn tại. `rollout undo` mặc định quay về phiên bản template trước đó, và có thể chọn `--to-revision=<so>` khi cần một mốc cụ thể.

Rollback **khôi phục Pod template**, không tự hoàn tác ConfigMap, Secret, database migration, schema, external API hay dữ liệu đã ghi. Nếu Pod template lịch sử trùng một ReplicaSet cũ, controller có thể **tái sử dụng ReplicaSet ấy**; đừng suy luận có Pod template mới chỉ vì revision hiện tại có số cao hơn.

### 5.9. Dọn dẹp lab

```bash
kubectl -n deploy-template-lab delete -f web-demo.yaml
```

Chỉ xóa namespace sau khi xác minh **chính bạn đã tạo riêng** nó và không chứa tài nguyên/dữ liệu của người khác:

```bash
kubectl delete namespace deploy-template-lab
```

## 6. ConfigMap/Secret đổi nhưng Deployment không rollout: vì sao?

Đây là một nhầm lẫn vận hành rất phổ biến.

Giả sử Pod template có:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: web-settings
        key: LOG_LEVEL
```

Bạn đổi dữ liệu của ConfigMap `web-settings` từ `info` sang `debug`. **Deployment.spec.template vẫn giữ nguyên**: nó vẫn tham chiếu ConfigMap cùng tên và key, nên Deployment controller **không có lý do tạo revision mới**. Hơn nữa, env của container đã chạy **không tự cập nhật** khi ConfigMap thay đổi.

Các phương án triển khai giá trị mới:

| Cách | Cơ chế | Lưu ý |
| --- | --- | --- |
| Cập nhật image/template bằng release mới | Đổi Pod template và rollout | Phù hợp quy trình GitOps/CI-CD có quản lý phiên bản |
| `kubectl rollout restart deployment/<name>` | Gắn/thay annotation restart vào Pod template, kích hoạt rollout | Không thay nội dung ConfigMap; Pod mới sẽ đọc cấu hình hiện tại |
| Đưa checksum dữ liệu cấu hình vào `spec.template.metadata.annotations` | Khi checksum khác, template khác và rollout | Chỉ hoạt động khi pipeline/templating thật sự cập nhật checksum |
| Controller tự động reload bên thứ ba | Quan sát ConfigMap/Secret rồi thay Pod template hoặc restart theo thiết kế | Không phải hành vi mặc định của Kubernetes; cần cài đặt, phân quyền và quản trị |

**Ví dụ về rollout restart:**

```bash
kubectl -n deploy-template-lab rollout restart deployment/web-demo
kubectl -n deploy-template-lab rollout status deployment/web-demo
kubectl -n deploy-template-lab rollout history deployment/web-demo
```

Thông thường `kubectl rollout restart` cập nhật annotation `kubectl.kubernetes.io/restartedAt` **trong Pod template**. Từ góc nhìn Deployment controller, template đã đổi nên cần rolling update, ngay cả khi image và env reference vẫn như cũ.

**Giới hạn:** Với ConfigMap/Secret được mount bằng volume, nội dung mount có thể cập nhật theo cơ chế riêng, nhưng ứng dụng có thể cần reload. Với `subPath`, hành vi cập nhật khác. Không áp dụng kết luận “env không cập nhật” cho mọi kiểu mount; hãy kiểm tra loại nguồn cấu hình và nhu cầu restart của ứng dụng.

### 6.1. Image tag bị ghi đè có làm rollout tự động?

**Không.** Nếu manifest giữ `image: registry.example.com/team/app:latest` mà registry cập nhật nội dung bên dưới tag `latest`, chuỗi image trong Pod template **không đổi**. Kubernetes không tự theo dõi mọi thay đổi tag trong registry để tạo revision.

Pod được khởi tạo sau đó có thể pull nội dung khác tùy `imagePullPolicy` và cache node, gây **khác biệt giữa các replica dù có cùng chuỗi image**. Thực hành production tốt hơn là dùng image digest đã kiểm chứng, cập nhật digest trong Pod template theo pipeline phát hành có kiểm soát, rồi quan sát rollout.

## 7. Paused Deployment, rollout history và giới hạn lưu revision

### 7.1. Pause và resume

Kubernetes hỗ trợ tạm dừng tiến trình rollout của Deployment:

```bash
# Chỉ chạy trên Deployment thử nghiệm đang tồn tại
kubectl -n deploy-template-lab rollout pause deployment/web-demo

# Cập nhật Pod template trong thời gian pause
kubectl -n deploy-template-lab set env deployment/web-demo LAB_REVISION=paused-v3

# Tiếp tục triển khai các thay đổi đã tích lũy
kubectl -n deploy-template-lab rollout resume deployment/web-demo
kubectl -n deploy-template-lab rollout status deployment/web-demo
```

Khi Deployment đang **paused**, có thể tích lũy thay đổi trong Pod template **mà chưa khởi động một rollout mới** cho các thay đổi đó; sau `resume`, controller mới triển khai template cuối cùng. Đây là một ngoại lệ quan trọng với câu nói giản lược “đổi template là ngay lập tức có ReplicaSet mới”. Không nên để Deployment bị pause vô thời hạn.

Rollback một Deployment **đang paused** không phải quy trình được hỗ trợ; cần resume và quản lý rollout theo hướng dẫn của cluster. Chú ý `kubectl rollout status` có thể cho biết Deployment đang paused/không tiến triển, thay vì tự tạo Pod mới.

### 7.2. `revisionHistoryLimit`

`spec.revisionHistoryLimit` giới hạn số ReplicaSet cũ giữ lại sau khi rollout đã hoàn thành, giúp tiết kiệm tài nguyên metadata và tránh lịch sử phình to:

```yaml
spec:
  revisionHistoryLimit: 5
```

Các ReplicaSet cũ thường giữ `replicas: 0`. Khi bị dọn theo lịch sử, khả năng `rollout undo --to-revision` tới bản đã bị loại bỏ cũng mất. `revisionHistoryLimit` không phải hệ thống lưu artifact đầy đủ và không thay thế source control hoặc hệ thống phát hành.

Ngay trong lúc rollout chưa hoàn thành, số ReplicaSet cũ có thể vượt giới hạn tạm thời; controller thường dọn lịch sử ở các thời điểm thích hợp. Vì vậy không nên dùng giới hạn này để suy ra **chắc chắn** có đúng N ReplicaSet trong mọi khoảnh khắc.

### 7.3. Tên `CHANGE-CAUSE` và việc truy vết release

`kubectl rollout history` thường hiển thị các revision kèm cột `CHANGE-CAUSE` nếu có annotation nguyên nhân thay đổi liên quan. Giá trị có thể là `<none>` vì Kubernetes **không tự ghi đầy đủ** lý do nghiệp vụ, commit Git hay mã ticket mỗi khi template đổi. Nên lưu bản phát hành ở CI/CD hoặc GitOps và liên kết revision với digest image, pull request, cấu hình và thời gian triển khai.

## 8. Theo dõi tiến độ: revision mới chưa đồng nghĩa rollout thành công

Sau khi Deployment controller chấp nhận Pod template mới, những bước tiếp theo vẫn có thể thất bại:

| Chặng | Lỗi thường gặp | Dấu hiệu |
| --- | --- | --- |
| API/validation | Field sai, selector không khớp, admission từ chối | `kubectl apply`/`patch` trả lỗi |
| ReplicaSet/Pod creation | Quota hoặc policy không cho tạo Pod | `kubectl describe rs`, Events `FailedCreate` |
| Scheduling | Node thiếu CPU/RAM, taint/affinity/volume topology | Pod `Pending`, `FailedScheduling` |
| Runtime | Image không pull được, thiếu Secret, volume mount lỗi | `ImagePullBackOff`, `ContainerCreating`, Events |
| Ứng dụng | Container crash, config sai, OOMKilled | `CrashLoopBackOff`, logs, lastState |
| Readiness/availability | Probe fail hoặc app chưa Ready | Pod `READY 0/1`, Deployment Available thấp |
| Cluster capacity | `maxSurge` cần thêm Pod nhưng node không còn chỗ | Rollout kéo dài dù ReplicaSet mới đã tồn tại |
| Traffic | Service selector không còn khớp Pod labels | Service có ít hoặc không có endpoint Ready |

### 8.1. Đọc conditions và số replica

```bash
kubectl -n deploy-template-lab get deployment web-demo
kubectl -n deploy-template-lab describe deployment web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo
kubectl -n deploy-template-lab get pods -l app=web-demo -o wide
kubectl -n deploy-template-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Những trường hữu ích:

- `spec.replicas`: số Pod mong muốn của Deployment.
- `status.updatedReplicas`: số Pod thuộc ReplicaSet mới/cập nhật theo template hiện tại (theo trạng thái controller).
- `status.readyReplicas`: số Pod đang Ready.
- `status.availableReplicas`: số Pod Available, có xét `minReadySeconds` nếu cấu hình.
- `status.unavailableReplicas`: số Pod chưa Available theo cách Kubernetes tính trạng thái.
- `status.conditions[]`: các điều kiện như `Progressing`, `Available`, reason và message.
- `status.observedGeneration`: controller đã quan sát generation nào.

Điểm dễ nhầm: **Pod Ready không tự đồng nghĩa Available tức thì nếu `minReadySeconds` lớn hơn 0**. Deployment cần đủ Available để kết luận rollout hoàn tất theo ngưỡng và policy.

### 8.2. Progress deadline

`spec.progressDeadlineSeconds` là thời gian chờ tiến độ trước khi Deployment có thể báo điều kiện `Progressing=False` với reason `ProgressDeadlineExceeded`. Khi gặp tình huống này, controller **không tự rollback về phiên bản trước** chỉ vì hết hạn. Cần điều tra nguyên nhân, khắc phục hoặc chủ động quyết định rollback.

```bash
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s
kubectl -n deploy-template-lab describe deployment web-demo
```

`--timeout=180s` là thời gian **client `kubectl`** chờ lệnh, khác với `Deployment.spec.progressDeadlineSeconds` do controller sử dụng. Lệnh client hết thời gian không đủ để khẳng định controller đã báo `ProgressDeadlineExceeded`.

## 9. Chẩn đoán các tình huống “đổi mà không thấy revision”

| Triệu chứng | Khả năng cao | Cách kiểm tra |
| --- | --- | --- |
| Apply lần hai, không có ReplicaSet mới | Pod template lưu trên API không đổi | `kubectl get deployment -o yaml` và `rollout history` |
| Scale 2 → 5 nhưng revision không tăng | Scale không thuộc Pod template | `spec.replicas`, `metadata.generation` và `rollout history` |
| Sửa Deployment annotation, Pod không thay | Annotation ở `metadata.annotations` cấp Deployment | So với `spec.template.metadata.annotations` |
| Đổi ConfigMap nhưng container vẫn dùng env cũ | Env được chốt lúc tạo container; template không đổi | Kiểm tra reference, ConfigMap và rollout history |
| Tag image ở registry có nội dung mới nhưng Pod không rollout | Template vẫn ghi cùng chuỗi tag | So image trong spec với imageID/digest thực tế |
| Đã đổi Pod template nhưng không thấy Pod mới | Deployment đang paused hoặc controller chưa hội tụ | `kubectl get deployment -o yaml`, `describe`, status/Events |
| Có revision mới nhưng rollout đứng | Không đủ capacity, image pull lỗi hoặc readiness fail | `kubectl rollout status`, Pod Events và logs |
| Service mất backend sau đổi nhãn | Label mới không còn khớp selector Service | `kubectl get pods --show-labels`, `get endpointslices` |
| Chỉnh ReplicaSet cũ rồi kết quả không giữ | Deployment controller quản lý template/replica | Sửa Deployment thay vì chỉnh con trực tiếp |
| Rollback xong không tìm thấy revision cũ | `revisionHistoryLimit` đã dọn ReplicaSet lịch sử | `kubectl rollout history`, GitOps/CI artifacts |
| Revision tăng nhưng ReplicaSet không xuất hiện thêm | Rollback có thể tái sử dụng ReplicaSet lịch sử | Đọc annotation revision, Pod template từng ReplicaSet |

### 9.1. Quy trình khoanh vùng theo thứ tự

1. **Xác nhận context và namespace**; tránh quan sát nhầm Deployment cùng tên ở cluster khác.
2. **Xác nhận template có đổi thật không**, không chỉ nội dung file hay annotation cấp Deployment.
3. **Kiểm tra trạng thái paused**, lịch sử revision và quan hệ owner giữa ReplicaSet/Deployment.
4. **Kiểm tra replica/rollout conditions**, `observedGeneration` và `progressDeadlineSeconds`.
5. **Đi xuống ReplicaSet → Pod → Events → logs/probes**, phân biệt lỗi tạo Pod, scheduling, runtime và readiness.
6. **Xác minh đường traffic**, Service selector và EndpointSlice nếu ứng dụng là HTTP/service.

Lệnh quan sát không thay đổi cluster:

```bash
kubectl -n deploy-template-lab get deployment web-demo -o yaml
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo -o yaml
kubectl -n deploy-template-lab get pods -l app=web-demo --show-labels
kubectl -n deploy-template-lab get endpointslices \
  -l kubernetes.io/service-name=web-demo
kubectl -n deploy-template-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Trong môi trường chia sẻ, không công bố toàn bộ YAML/log nếu có tham chiếu Secret hoặc thông tin nhạy cảm. Quyền `get`, `list` và `watch` phụ thuộc RBAC; bị từ chối `Forbidden` không có nghĩa resource không tồn tại.

## 10. Nguyên tắc phát hành và vận hành an toàn

1. **Phát hành bằng thay đổi Pod template có chủ đích.** Đổi image digest, env, probe hoặc annotation do pipeline quản lý; không “chọc sửa” các Pod đang chạy.
2. **Phân biệt scale với release.** Autoscaling điều chỉnh `replicas`, không phải cơ chế cập nhật image/config. Tránh vô tình ghi đè replica HPA từ manifest CI/CD.
3. **Ghim image đã kiểm duyệt.** Dùng digest bất biến thay cho phụ thuộc vào tag động; lưu mối liên hệ Git commit → image digest → Deployment template.
4. **Kiểm soát cấu hình bên ngoài.** ConfigMap/Secret cập nhật không tự tạo revision; cần chính sách rollout/reload, bảo vệ credential và tránh ghi token vào Pod annotation.
5. **Bảo toàn selector ổn định.** Giữ label mà Deployment/Service sử dụng; kiểm tra NetworkPolicy và các hệ thống quan sát vốn dựa vào label.
6. **Dự phòng năng lực rollout.** `maxSurge` đòi thêm capacity, `maxUnavailable` ảnh hưởng độ sẵn sàng; cân nhắc quota, PDB và ràng buộc scheduling.
7. **Thiết kế readiness và graceful shutdown.** Container Running chưa chắc Ready; lưu ý request đang xử lý, kết nối dài và khả năng rollback an toàn.
8. **Không nhầm client timeout với Deployment failure.** Xem conditions/Events/`observedGeneration` trước khi kết luận.
9. **Lưu lịch sử ngoài Kubernetes.** `revisionHistoryLimit` giới hạn ReplicaSet cũ; GitOps/CI cần giữ manifest, bản build và migration tương ứng.
10. **Diễn tập phục hồi.** Thử rollout và rollback trên môi trường tương đương production, bao gồm lỗi image pull, startup, readiness và dữ liệu bên ngoài container.

## 11. Câu hỏi tự kiểm tra

1. Thành phần nào của Deployment quyết định khi nào có một rollout revision mới? Vì sao chạy `kubectl apply` lại cùng file thường không tạo revision?
2. Sự khác biệt giữa `Deployment.metadata.annotations` và `Deployment.spec.template.metadata.annotations` đối với việc tạo revision là gì?
3. Thay `spec.replicas` từ 2 lên 5 có làm `metadata.generation` tăng không? Có nhất thiết làm tăng Deployment revision không?
4. Khi sửa image trong Pod template, Deployment controller và ReplicaSet controller thực hiện những công việc gì?
5. Với `maxSurge: 1`, `maxUnavailable: 0` và hai replica, vì sao rollout có thể cần năng lực cho ba Pod?
6. Nếu thay nội dung ConfigMap nhưng giữ nguyên tên/key trong `env.valueFrom`, Kubernetes có tự rollout Deployment không? Vì sao?
7. `kubectl rollout restart` có thể tạo revision dù không đổi image theo cơ chế nào?
8. Khi rollback về template cũ, có bắt buộc tạo một ReplicaSet hoàn toàn mới không?
9. Một Deployment đang `paused` được cập nhật `spec.template`: vì sao không nhất thiết thấy Pod mới ngay?
10. `metadata.resourceVersion` và `status.observedGeneration` có phải số release không? Vì sao?
11. `rollout status --timeout` hết thời gian và `ProgressDeadlineExceeded` khác nhau như thế nào?
12. Pod mới Running nhưng không Ready, Service không có backend cho phiên bản mới. Bạn sẽ kiểm tra những thành phần và field nào?

**Gợi ý:** (1) `spec.template`; cùng template thì không có bản Pod mới cần rollout. (2) Chỉ metadata **trong template** là một phần của Pod template. (3) Spec thay đổi có thể tăng generation, nhưng scale không tạo template revision. (4) Deployment chọn/tạo và điều phối ReplicaSet; ReplicaSet tạo Pod. (5) Cần một Pod vượt số mong muốn để đảm bảo khả năng duy trì availability khi update. (6) Không; dữ liệu ConfigMap nằm ngoài template, env container hiện tại cũng không tự đổi. (7) Cập nhật annotation restart trong template. (8) Không, controller có thể dùng lại ReplicaSet lịch sử khớp template. (9) Pause trì hoãn rollout cho các thay đổi template tới khi resume. (10) Không; chúng phục vụ phiên bản đối tượng và trạng thái controller. (11) Timeout client khác với điều kiện tiến độ do Deployment controller đánh giá. (12) Kiểm tra readiness/probes, Pod Events/logs, tài nguyên/scheduling, Deployment conditions, Service labels/selector và EndpointSlice.

**Ghi nhớ:** **Deployment revision xuất hiện khi Pod template có thay đổi hiệu lực; scale, Deployment metadata và ConfigMap/Secret bên ngoài template không tự tạo revision.** Hãy đọc `spec.template` trước tiên, sau đó theo dõi **Deployment → ReplicaSet → Pod → Ready/Available → Service endpoint** để xác nhận một phiên bản triển khai mới đã thật sự hoạt động, không chỉ được API chấp nhận.
