# ReplicaSet duy trì số bản sao và quan hệ với selector cùng Pod template

> **Chương: ReplicaSet và Deployment.** Trong mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Bài này làm rõ cơ chế nền tảng: **ReplicaSet duy trì số Pod bản sao bằng selector và tạo Pod mới từ Pod template**.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích **ReplicaSet là controller khai báo** và cách nó đối soát `spec.replicas` với số Pod đang được quản lý.
2. Phân biệt vai trò của `metadata.labels` trên ReplicaSet, `spec.selector` và `spec.template.metadata.labels`.
3. Đọc và viết manifest `apps/v1, kind: ReplicaSet` với `matchLabels`, `matchExpressions` và Pod template hợp lệ.
4. Mô tả điều gì xảy ra khi Pod bị xóa, khi thay `replicas` hoặc khi template đổi; hiểu giới hạn của ReplicaSet trong rollout.
5. Phân biệt **ReplicaSet tự tạo** với **ReplicaSet do Deployment quản lý**, bao gồm `ownerReferences` và quan hệ nhiều revision.
6. Kiểm tra tài nguyên bằng `kubectl`, giải thích `DESIRED/CURRENT/READY` và chẩn đoán lỗi selector, quota, scheduling hay readiness.

## 1. ReplicaSet giải quyết bài toán gì?

Một Pod tạo độc lập không có controller duy trì số bản sao. Nếu Pod đó bị xóa, Kubernetes **không tự tạo một Pod giống hệt** chỉ vì manifest Pod cũ từng được áp dụng. Với ứng dụng cần nhiều replica và khả năng tự bù lại Pod mất, ta dùng một controller như **ReplicaSet** hoặc, phổ biến hơn, **Deployment quản lý ReplicaSet**.

ReplicaSet là đối tượng thuộc API `apps/v1`, dùng để đảm bảo **một số lượng Pod phù hợp với selector và thuộc quyền quản lý của nó** được duy trì theo `spec.replicas`. Khi số Pod hoạt động thấp hơn mong muốn, controller tạo thêm Pod dựa vào `spec.template`. Khi số Pod nhiều hơn mong muốn, controller thu nhỏ số lượng Pod do nó quản lý.

Ví dụ:

- **Mong muốn:** `spec.replicas: 3`.
- **Quan sát:** hiện có hai Pod hoạt động do ReplicaSet quản lý.
- **Đối soát:** controller yêu cầu tạo thêm một Pod từ Pod template.
- **Kết quả chưa tức thì:** Pod mới có thể đang `Pending`, tải image hoặc chưa `Ready`; việc có ba Pod không đồng nghĩa ba Pod đã phục vụ được request.

```mermaid
flowchart TD
    A["ReplicaSet: spec.replicas = 3"] --> B["ReplicaSet controller quan sát qua API"]
    B --> C["Đếm Pod hoạt động thuộc ReplicaSet"]
    C --> D{"Số Pod so với 3?"}
    D -->|"Ít hơn"| E["Tạo Pod mới từ spec.template"]
    D -->|"Nhiều hơn"| F["Giảm Pod thuộc quyền quản lý"]
    D -->|"Bằng"| G["Tiếp tục theo dõi"]
    E --> B
    F --> B
    G --> B
```

ReplicaSet controller **không** trực tiếp nói chuyện với `etcd`; nó làm việc qua Kubernetes API và thực hiện những vòng đối soát liên tiếp. Đó là mô hình **desired state**: hệ thống cố gắng tiến tới số lượng mong muốn, không phải đảm bảo tạo đủ Pod ngay trong cùng thời điểm `kubectl apply` trả về thành công.

### 1.1 Những gì ReplicaSet đảm bảo và không đảm bảo

| ReplicaSet giúp thực hiện | ReplicaSet **không** tự bảo đảm |
|---|---|
| Duy trì số Pod **hoạt động** thuộc quyền quản lý theo `spec.replicas`. | Tất cả Pod đều `Ready`, có đủ CPU/RAM hoặc ứng dụng không lỗi. |
| Tạo Pod thay thế nếu một Pod thuộc ReplicaSet bị xóa hoặc ngừng được tính là hoạt động. | Mọi Pod phân bố trên node/AZ khác nhau; cần scheduling/topology constraints phù hợp. |
| Tạo Pod mới dựa trên `spec.template`. | Thay đổi image/template sẽ **rolling update** các Pod hiện hữu một cách an toàn. |
| Thu nhỏ số Pod khi số lượng quản lý vượt mong muốn. | Chọn đúng Pod để xóa theo ý người vận hành nếu không có cơ chế và chính sách liên quan. |
| Phối hợp qua quan hệ ownership với Pod. | Cấp Service/DNS hoặc tự kiểm tra traffic; cần Service, readiness và mạng phù hợp. |

Một điểm dễ nhầm: **ReplicaSet không bù thêm Pod chỉ vì Pod hiện hữu không Ready**. Ví dụ `replicas: 3`, cả ba Pod vẫn `Running` nhưng readiness probe thất bại: ReplicaSet đã có ba Pod hoạt động nên thường **không tạo thêm ba Pod khác** để đạt ba Pod Ready. Cần sửa nguyên nhân readiness, application, tài nguyên hoặc cấu hình liên quan.

## 2. Cấu trúc của một ReplicaSet

Manifest minh họa dưới đây được thiết kế cho namespace lab `rs-lab` **đã tồn tại**. Nó có ba phần rất quan trọng: **số lượng**, **selector**, **Pod template**.

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: web-rs
  namespace: rs-lab
  labels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/component: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: storefront-web
      tier: frontend
  template:
    metadata:
      labels:
        app: storefront-web
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
```

Hãy đọc từng phần:

| Trường | Vai trò | Điều cần lưu ý |
|---|---|---|
| `apiVersion: apps/v1` | Chọn API group/version của ReplicaSet. | Không phải phiên bản image/container. |
| `kind: ReplicaSet` | Tạo controller ReplicaSet. | Đây là đối tượng **namespaced**. |
| `metadata.name` | Định danh ReplicaSet trong namespace. | Tên Pod được tạo thường có hậu tố riêng, không trùng tên ReplicaSet. |
| `metadata.labels` | Nhãn của **chính ReplicaSet**, giúp lọc/quản trị. | Không phải điều kiện trực tiếp để ReplicaSet chọn Pod. |
| `spec.replicas` | Số bản sao mong muốn. | Mặc định là `1` nếu bỏ trường này trong ReplicaSet. |
| `spec.selector` | Bộ chọn các Pod thuộc phạm vi ReplicaSet. | **Phải khớp** các label trong `spec.template.metadata.labels`; có giới hạn cập nhật. |
| `spec.template.metadata.labels` | Nhãn gắn trên Pod được ReplicaSet tạo. | Không tự sao chép từ `ReplicaSet.metadata.labels`. |
| `spec.template.spec` | Cấu hình Pod thực tế: containers, volumes, serviceAccount, scheduling, probes... | Pod template không có `apiVersion`/`kind` ở cấp riêng như manifest Pod đầy đủ. |

### 2.1 Tại sao có hai vị trí chứa labels?

Hai vị trí này thuộc **hai đối tượng khác nhau**:

```text
ReplicaSet web-rs
├── metadata.labels
│   ├── app.kubernetes.io/name: storefront  ← nhãn của ReplicaSet
│   └── app.kubernetes.io/component: web
└── spec
    ├── replicas: 3
    ├── selector.matchLabels                  ← điều kiện chọn Pod
    │   ├── app: storefront-web
    │   └── tier: frontend
    └── template.metadata.labels               ← nhãn của Pod được tạo
        ├── app: storefront-web
        └── tier: frontend
```

`ReplicaSet.metadata.labels` chủ yếu giúp các thao tác như `kubectl get rs -l ...` hoặc các hệ thống quản trị lọc **ReplicaSet**. Nó không tự biến thành nhãn của Pod. **Pod template labels** mới là nơi xác định nhãn cho Pod sinh ra.

Lỗi thường gặp:

```yaml
spec:
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: api  # Sai: không khớp selector 'app: web'.
```

Với ReplicaSet `apps/v1`, API server kiểm tra `selector` phải khớp `template.metadata.labels`. Manifest minh họa sai ở trên sẽ bị từ chối; nó không phải một cách hợp lệ để “để controller tìm Pod khác”.

## 3. Label selector: điều kiện để khớp với Pod

`spec.selector` sử dụng **LabelSelector**; Kubernetes hỗ trợ kết hợp `matchLabels` và `matchExpressions`. Selector diễn tả **Pod nào thuộc phạm vi tìm kiếm của controller**, còn quyền sở hữu thực tế được quản lý thêm qua `ownerReferences`.

### 3.1 `matchLabels`

```yaml
selector:
  matchLabels:
    app: storefront-web
    tier: frontend
```

Điều kiện là **AND**: Pod phải có **cả hai** nhãn `app=storefront-web` và `tier=frontend`. Thêm nhãn khác vào Pod vẫn có thể hợp lệ. Trong ví dụ này:

| Pod labels | Có khớp selector? | Vì sao? |
|---|---|---|
| `app=storefront-web, tier=frontend` | Có | Có cả hai nhãn và giá trị tương ứng. |
| `app=storefront-web, tier=frontend, environment=dev` | Có | Nhãn bổ sung không làm mất điều kiện khớp. |
| `app=storefront-web, tier=backend` | Không | Sai giá trị `tier`. |
| `app=storefront-web` | Không | Thiếu nhãn `tier`. |
| `app=checkout-web, tier=frontend` | Không | Sai giá trị `app`. |

Tương đương về ý nghĩa với câu lệnh lọc:

```bash
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend
```

**Cảnh báo:** lệnh `kubectl get pods -l ...` liệt kê mọi Pod cùng namespace có nhãn phù hợp mà **quyền RBAC cho phép xem**; đây không phải danh sách chắc chắn tất cả Pod mà một ReplicaSet đang sở hữu. Cần đọc thêm `metadata.ownerReferences`.

### 3.2 `matchExpressions`

Đối với bộ chọn phức tạp hơn, sử dụng biểu thức:

```yaml
selector:
  matchLabels:
    app: storefront-web
  matchExpressions:
    - key: tier
      operator: In
      values:
        - frontend
        - edge
    - key: environment
      operator: NotIn
      values:
        - deprecated
```

Các điều kiện ở `matchLabels` và tất cả biểu thức ở `matchExpressions` được kết hợp bằng **AND**. Một số toán tử:

| Toán tử | Ý nghĩa |
|---|---|
| `In` | Nhãn tồn tại và giá trị nằm trong danh sách. |
| `NotIn` | Giá trị không nằm trong danh sách; điều kiện này cũng khớp khi nhãn không tồn tại. |
| `Exists` | Nhãn tồn tại, bất kể giá trị. Không cần `values`. |
| `DoesNotExist` | Nhãn không tồn tại. Không cần `values`. |

**Lưu ý:** YAML trên chỉ minh họa cách viết selector, chưa phải manifest ReplicaSet đầy đủ. Nếu thay selector của ví dụ chính bằng biểu thức mới, phải đảm bảo Pod template thực sự khớp, cân nhắc tính bất biến của selector, và tránh trùng phạm vi với controller khác.

### 3.3 Selector cần đủ riêng biệt

Không nên dùng selector quá rộng như chỉ `app=web` trong namespace chứa nhiều workload được điều khiển độc lập. Các ReplicaSet có **selector chồng lấn** có thể tạo tình huống khó quản lý: chúng không được phép đồng thời sở hữu cùng một Pod, nhưng có thể nhận nhầm Pod chưa được controller nào sở hữu hoặc cạnh tranh khi ownership thay đổi.

Thực hành tốt là chọn nhãn phản ánh đơn vị workload rõ ràng, ví dụ `app.kubernetes.io/name`, `app.kubernetes.io/instance` và `app.kubernetes.io/component`; đồng thời áp dụng quy ước nhất quán giữa selector và Pod template. Với Deployment, **không tự tạo ReplicaSet khác có selector trùng Pod do Deployment quản lý**.

## 4. Pod template: bản thiết kế để sinh Pod mới

Bên trong ReplicaSet:

```yaml
template:
  metadata:
    labels:
      app: storefront-web
      tier: frontend
  spec:
    containers:
      - name: nginx
        image: nginx:1.27
```

Đây là một **Pod template**, không phải Pod đã chạy. Kubernetes dùng template khi cần tạo Pod mới để đáp ứng `replicas`. Những Pod được tạo sẽ có tên/UID riêng, trạng thái riêng và thường có `ownerReferences` trỏ về ReplicaSet.

Một template có thể cấu hình:

- **Container:** `image`, `command`, `args`, environment, `ports`, `resources`, probes.
- **Storage:** `volumes`, `volumeMounts`, PVC references.
- **Identity & policy:** `serviceAccountName`, `securityContext`, `imagePullSecrets`.
- **Scheduling:** `nodeSelector`, affinity/anti-affinity, topology spread constraints, tolerations.
- **Vòng đời Pod:** `terminationGracePeriodSeconds`, `initContainers`, probes và hooks.

### 4.1 Template mới có cập nhật các Pod cũ không?

**Không tự động.** Nếu cập nhật `spec.template.spec.containers[0].image` của một ReplicaSet đã có ba Pod, các Pod hiện hữu không tự thay image theo cách rollout có kiểm soát. Template được dùng **khi controller tạo Pod mới**. Những Pod đang chạy có thể giữ cấu hình cũ; Pod được tạo thay thế sau đó có thể dùng template mới, gây **trộn phiên bản**.

Ví dụ:

1. ReplicaSet `web-rs` có ba Pod image `nginx:1.27`.
2. Người vận hành thay template thành image khác, giữ `replicas: 3`.
3. Ba Pod hiện hữu có thể vẫn dùng image cũ.
4. Nếu một Pod cũ bị xóa và ReplicaSet tạo Pod thay thế, Pod mới sử dụng template đã sửa.

Vì vậy, **không dùng ReplicaSet trực tiếp làm công cụ rolling update**. Với ứng dụng cần nâng cấp image/Pod template, nên dùng **Deployment** để quản lý các ReplicaSet theo revision và thực hiện chiến lược RollingUpdate hoặc Recreate.

### 4.2 ReplicaSet tạo đủ Pod nhưng chúng có thể chưa phục vụ được

Cần phân biệt ba đại lượng của ReplicaSet:

| Trường/hiển thị | Ý nghĩa đơn giản |
|---|---|
| `spec.replicas` / cột `DESIRED` | Số Pod mong muốn theo khai báo. |
| `status.replicas` / cột `CURRENT` | Số Pod do ReplicaSet đang quản lý theo trạng thái controller ghi nhận. |
| `status.readyReplicas` / cột `READY` | Số Pod được ghi nhận đã Ready. |
| `status.availableReplicas` (nếu hiển thị trong API) | Số Pod đáp ứng điều kiện khả dụng do controller theo dõi, có thể khác Ready trong một số thời điểm. |

Ví dụ lệnh `kubectl get rs -n rs-lab` **có thể** hiển thị:

```text
NAME     DESIRED   CURRENT   READY   AGE
web-rs   3         3         2       4m
```

Đây không phải bằng chứng ReplicaSet hỏng. Nó cho biết ba Pod được quản lý nhưng chỉ hai Pod Ready tại thời điểm quan sát. Kiểm tra image pull, scheduler, resource quotas, readiness probe, log, events và chính sách cluster để xác định nguyên nhân; ReplicaSet không tăng `spec.replicas` lên bốn chỉ để bù một Pod NotReady.

## 5. Ownership: ReplicaSet thực sự sở hữu Pod nào?

Kubernetes lưu quan hệ giữa chủ sở hữu và tài nguyên phụ thuộc qua `metadata.ownerReferences`. Thông thường:

```mermaid
flowchart TD
    R["ReplicaSet web-rs"] -->|"ownerReference/controller"| P1["Pod web-rs-xxxxx"]
    R -->|"ownerReference/controller"| P2["Pod web-rs-yyyyy"]
    R -->|"ownerReference/controller"| P3["Pod web-rs-zzzzz"]
```

Không nên chỉ dựa vào **tên Pod** hoặc labels để suy ownership: tên/hậu tố chủ yếu giúp quan sát, còn `ownerReferences` (gồm UID và thông tin controller) mới biểu diễn quan hệ sở hữu.

### 5.1 Selector và ownerReferences phối hợp ra sao?

- **Selector** diễn tả tập Pod **có thể phù hợp**.
- **Owner reference** xác định controller nào đang chịu trách nhiệm quản lý Pod cụ thể.
- ReplicaSet có thể **adopt** (nhận quản lý) một Pod **chưa có controller owner** nếu Pod trong cùng namespace và có labels khớp selector; khả năng thực hiện còn phụ thuộc trạng thái/điều kiện đối tượng.
- ReplicaSet **không được tùy tiện chiếm Pod** vốn do một controller khác sở hữu.
- Nếu Pod bị sửa labels không còn khớp selector, quan hệ quản lý của nó có thể thay đổi qua quá trình đối soát; việc sửa labels hoặc ownerReferences thủ công có thể tạo hành vi khó dự đoán.

Do đó, **không tạo Pod “mồ côi” với nhãn trùng selector của một ReplicaSet đang chạy** nếu không có chủ đích. Tránh thao tác xóa hoặc chỉnh `ownerReferences` để “chuyển” Pod giữa controller trên môi trường thật.

### 5.2 Xóa Pod khác xóa ReplicaSet

- **Xóa một Pod thuộc ReplicaSet:** controller nhận thấy số lượng Pod hoạt động giảm và tạo Pod khác từ template để bù lại.
- **Giảm `spec.replicas`:** controller chủ động thu nhỏ số Pod quản lý cho đến khi đạt số mong muốn.
- **Xóa chính ReplicaSet:** hành vi xóa đối tượng phụ thuộc phụ thuộc **propagation policy/cascade**; với cách xóa mặc định phù hợp, các Pod phụ thuộc thường được garbage collector dọn. Có cách xóa với orphan policy giữ Pod lại, nhưng khi đó **không còn controller cũ bảo vệ số lượng Pod**.

Xóa Pod đơn lẻ nhằm chẩn đoán trên lab có thể hữu ích; xóa ReplicaSet trên production có thể kéo theo mất nhiều Pod và làm gián đoạn Service. Không dùng `--cascade=orphan` hoặc can thiệp `ownerReferences` như giải pháp cứu hộ chung khi chưa hiểu tác động.

## 6. ReplicaSet và Deployment: hai tầng điều khiển

Trong phần lớn ứng dụng stateless, **Deployment** là đối tượng mà người vận hành nên khai báo. Deployment quản lý ReplicaSet; ReplicaSet quản lý Pod. Đây là hai vòng đối soát phối hợp, không phải hai controller độc lập cùng sở hữu một Pod.

```mermaid
flowchart TD
    D["Deployment web"] -->|"revision cũ"| O["ReplicaSet web-old"]
    D -->|"revision mới"| N["ReplicaSet web-new"]
    O --> P1["Các Pod phiên bản cũ"]
    N --> P2["Các Pod phiên bản mới"]
```

| Vấn đề | ReplicaSet trực tiếp | Deployment quản lý ReplicaSet |
|---|---|---|
| Duy trì số Pod bản sao | Có. | Có, thông qua ReplicaSet được quản lý. |
| Tạo Pod từ template | Có. | Có; Deployment tạo/quản lý ReplicaSet chứa template. |
| Khi sửa image/template | Không tự rollout các Pod hiện hữu. | Tạo/điều chỉnh ReplicaSet cho revision và triển khai theo chiến lược. |
| RollingUpdate với `maxSurge`, `maxUnavailable` | Không cung cấp chiến lược này trực tiếp. | Có, khi dùng `strategy.type: RollingUpdate`. |
| Rollout status/history/undo | Không có vòng quản lý revision như Deployment. | Có công cụ rollout dành cho Deployment. |
| Cách dùng thông thường | Hiếm khi cần tự tạo riêng. | Lựa chọn mặc định cho nhiều workload stateless. |

### 6.1 Ví dụ Deployment đơn giản

Để tránh selector chồng lấn với `web-rs` của phần thực hành, ví dụ Deployment dưới đây dùng **nhãn khác**: `app: storefront-managed`. Đây là **đối tượng riêng**, có thể dùng làm ví dụ trên lab nhưng không dùng nó để thay thế RS khi cả hai đang hoạt động với cùng selector.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-managed
  namespace: rs-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: storefront-managed
  template:
    metadata:
      labels:
        app: storefront-managed
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
```

Nếu thay image trong `Deployment.spec.template`, Deployment controller nhận biết template khác và quản lý ReplicaSet mới; Pod của revision cũ được thu nhỏ dần theo chiến lược. Một Revision có thể tương ứng một ReplicaSet, không phải một Pod. Với cấu hình trên, `maxSurge: 1` cho phép tạm vượt số replica mong muốn tối đa một Pod trong đợt rollout; `maxUnavailable: 0` hướng đến không làm giảm số Pod Available xuống dưới số mong muốn do chiến lược cập nhật, **nhưng không đảm bảo zero-downtime** nếu ứng dụng/probe hoặc hạ tầng có lỗi.

**Không chỉnh tay `spec.replicas` hoặc template của ReplicaSet do Deployment tạo** để thay đổi lâu dài: Deployment có thể ghi đè hoặc điều chỉnh lại khi đối soát. Thay đổi phải được quản lý tại cấp Deployment và nguồn khai báo (Git/Helm/GitOps) mà tổ chức sử dụng.

### 6.2 Phân biệt bộ chọn Deployment và ReplicaSet

Deployment có `spec.selector` để chọn những Pod thuộc phạm vi workload; ReplicaSet do Deployment tạo cũng có selector và thường bổ sung nhãn `pod-template-hash` để phân biệt revision. Việc này giúp ReplicaSet revision cũ và mới quản lý những Pod khác nhau, dù cả hai cùng thuộc một Deployment.

Người vận hành **không nên tự đặt hoặc sửa** nhãn `pod-template-hash` để điều khiển quá trình cập nhật. Nhãn đó thuộc cơ chế quản lý của Deployment. Khi đọc Pod, có thể thấy:

```text
Deployment web-managed
└── ReplicaSet web-managed-<hash>
    └── Pod web-managed-<hash>-<suffix>
```

Tên chỉ mang tính minh họa; nguồn xác nhận ownership là `ownerReferences` của từng đối tượng.

### 6.3 Điều gì xảy ra nếu chỉnh replica trực tiếp và HPA cùng hoạt động?

Nếu HorizontalPodAutoscaler được cấu hình để quản lý quy mô Deployment, HPA có thể cập nhật mục tiêu scale thông qua API. Việc `kubectl scale` thủ công hoặc liên tục khai báo một số replica cố định trong pipeline có thể dẫn đến **tranh chấp điều khiển** hoặc dao động không mong muốn. Nên xác định một nguồn quyết định số replica (manual, GitOps hay HPA) và áp dụng quy ước quản lý thay đổi rõ ràng.

## 7. Thực hành với một ReplicaSet trên cluster lab

**Điều kiện:** được phép thao tác trên cluster lab và có quyền tạo namespace, ReplicaSet, Pod. Các lệnh `create`, `apply`, `scale` và `delete` dưới đây là **lệnh ghi**; không chạy trên production để thử nghiệm.

### Bước 1 — Xác minh context và namespace

```bash
kubectl config current-context
kubectl get namespaces
kubectl get namespace rs-lab
```

Nếu namespace `rs-lab` chưa tồn tại và được phép tạo trên cluster lab:

```bash
kubectl create namespace rs-lab
```

Nếu không có quyền tạo namespace, thay `metadata.namespace` trong manifest bằng namespace lab được cấp. **Không** sửa namespace của một ReplicaSet đang tồn tại để “di chuyển” nó; đó là phần định danh tài nguyên.

### Bước 2 — Lưu manifest và kiểm tra schema

Lưu ví dụ ReplicaSet ở phần 2 vào tệp `rs.yaml`. Thực hiện:

```bash
kubectl explain replicaset --api-version=apps/v1
kubectl explain replicaset.spec.selector --api-version=apps/v1

# Không ghi object bền vững lên cluster:
kubectl apply --dry-run=client -f rs.yaml -o yaml
kubectl apply --dry-run=server -f rs.yaml
kubectl diff -f rs.yaml
```

`kubectl diff` có thể trả mã thoát khác 0 khi có khác biệt; cần phân biệt điều này với lỗi RBAC, schema hoặc admission. Server-side dry-run vẫn yêu cầu RBAC, namespace phù hợp và webhook hỗ trợ dry-run. Nó không xác nhận Pod sẽ được schedule hoặc image sẽ kéo thành công.

### Bước 3 — Tạo ReplicaSet và quan sát

```bash
# Lệnh ghi, chỉ dùng lab đã xác minh:
kubectl apply -f rs.yaml

# Các lệnh chỉ đọc:
kubectl get rs -n rs-lab
kubectl get rs web-rs -n rs-lab -o wide
kubectl describe rs web-rs -n rs-lab
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend -o wide
kubectl get events -n rs-lab --sort-by=.metadata.creationTimestamp
```

Đối chiếu `DESIRED`, `CURRENT`, `READY`. Nếu `CURRENT=3` và `READY=2`, đừng lập tức tăng replica: xem Pod thứ ba có `Pending`, `ImagePullBackOff`, `CrashLoopBackOff` hay readiness probe lỗi. Controller thường vẫn coi Pod chưa Ready nhưng hoạt động là một bản sao được quản lý.

Đọc ownership của một Pod: thay `<ten-pod>` bằng tên Pod lấy từ `kubectl get pods`.

```bash
kubectl get pod -n rs-lab <ten-pod> -o yaml
kubectl get pod -n rs-lab <ten-pod> -o jsonpath='{.metadata.ownerReferences}'
```

Thông thường `kind: ReplicaSet` và `name: web-rs` xuất hiện trong ownerReferences của Pod thuộc ReplicaSet trực tiếp. Trên Pod do **Deployment** tạo, Pod thường trỏ đến ReplicaSet, rồi ReplicaSet trỏ lên Deployment.

### Bước 4 — Chứng minh đối soát khi mất một Pod

Chỉ trong lab và sau khi chọn đúng một Pod thuộc `web-rs`:

```bash
# Chỉ chạy với Pod được phép xóa trong môi trường thử nghiệm:
kubectl delete pod -n rs-lab <ten-pod>

# Quan sát controller tự tạo Pod thay thế:
kubectl get rs web-rs -n rs-lab -w
```

Trong một terminal khác, xem tên Pod:

```bash
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend -o wide
```

Bạn sẽ thấy Pod bị xóa và Pod mới xuất hiện với tên/UID khác; có thể có khoảng thời gian `CURRENT` và `READY` chưa đạt mong muốn. Dừng chế độ watch bằng `Ctrl+C`. Đây là hiệu ứng *self-healing ở cấp replica*, **không** phải bằng chứng không mất request: thời gian khôi phục và khả năng phục vụ phụ thuộc số replica Ready, Service và phân bổ node.

### Bước 5 — Thay đổi số bản sao

```bash
# Chỉ thay đổi trên cluster lab:
kubectl scale rs/web-rs -n rs-lab --replicas=4

# Xem trạng thái sau khi controller đối soát:
kubectl get rs web-rs -n rs-lab
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend
```

Khi sử dụng `kubectl scale`, bạn thay **trạng thái mong muốn hiện tại** trên API server. Nhưng `rs.yaml` vẫn ghi `replicas: 3`; nếu nguồn khai báo được áp dụng lại hoặc GitOps đối soát, quy mô có thể trở về ba. Để thay đổi bền vững, cập nhật nguồn khai báo theo quy trình quản lý cấu hình.

### Bước 6 — Kiểm tra Service độc lập với ReplicaSet

Nếu muốn client trong cluster gọi ổn định, Service chọn Pod dựa trên nhãn, **không dựa trên tên ReplicaSet**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rs-lab
spec:
  type: ClusterIP
  selector:
    app: storefront-web
    tier: frontend
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Đây là manifest bổ sung **tùy chọn**, không cần cho ReplicaSet hoạt động. `targetPort: http` dựa vào named port của Pod. Nếu Pod thiếu readiness hoặc không nghe cổng 80 theo cấu hình image, Service có thể tồn tại nhưng không có endpoint sẵn sàng/không phục vụ request. Các Service chỉ chọn Pod **cùng namespace**.

## 8. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể gặp | Hướng kiểm tra |
|---|---|---|
| `selector does not match template labels` khi tạo ReplicaSet | `spec.selector` không khớp `spec.template.metadata.labels`. | Đối chiếu `matchLabels`, `matchExpressions` và tất cả nhãn Pod template. |
| `Forbidden` khi tạo ReplicaSet hoặc Pod | RBAC/admission policy hạn chế thao tác. | Kiểm tra quyền của danh tính, chính sách namespace; tránh cấp `cluster-admin` tùy tiện. |
| `DESIRED=3` nhưng `CURRENT=0` | Controller chưa tạo được Pod, API/admission/quota gặp lỗi hoặc đối soát chưa bắt kịp. | `kubectl describe rs`, events, quota, trạng thái controller. |
| `CURRENT=3` nhưng `READY=0` | Pod tồn tại nhưng `Pending`, image lỗi, app crash hoặc readiness fail. | `kubectl describe pod`, log, probe, node và scheduler events. |
| Xóa Pod xong lại xuất hiện | ReplicaSet tạo lại để đạt `spec.replicas`. | Đây là hành vi mong đợi; nếu muốn giảm số lượng, thay replicas tại controller sở hữu. |
| Sửa `spec.template.image` nhưng Pod cũ không đổi | ReplicaSet không thực hiện rolling update Pod hiện hữu. | Dùng Deployment để quản lý cập nhật revision. |
| Sửa `spec.selector` bị từ chối | Selector của ReplicaSet `apps/v1` bị ràng buộc tính bất biến sau tạo. | Thiết kế selector đúng từ đầu; lập kế hoạch thay thế tài nguyên phù hợp thay vì sửa trực tiếp. |
| Pod có nhãn phù hợp nhưng không thuộc ReplicaSet | Pod đã có owner khác hoặc thuộc trạng thái không đủ điều kiện adoption. | Đọc `ownerReferences`, `metadata.uid`, namespace và controller hiện tại. |
| Service không có endpoint Ready | Selector Service không khớp nhãn Pod; Pod chưa Ready; Service khác namespace. | Đối chiếu Service selector, Pod template labels và EndpointSlice conditions. |
| ReplicaSet được Deployment quản lý liên tục đổi replicas | Deployment đang tính toán rollout; có thể có HPA/GitOps tác động. | Kiểm tra ownerReferences và điều khiển ở cấp Deployment/HPA. |
| Pod không rải đều trên node/AZ | ReplicaSet duy trì số lượng, không tự đảm bảo topology. | Thiết kế topologySpreadConstraints/affinity, capacity và PodDisruptionBudget theo mục tiêu. |

### 8.1 Kiểm tra theo thứ tự từ khai báo đến thực tế

1. **Tài nguyên:** đúng `apiVersion: apps/v1`, `kind: ReplicaSet`, name và namespace?
2. **Mong muốn:** `spec.replicas` đang là bao nhiêu? Có controller cao hơn/HPA thay đổi scale không?
3. **Bộ chọn:** `spec.selector` có khớp nhãn Pod template và không chồng lấn nguy hiểm với workload khác không?
4. **Sở hữu:** Pod hiện tại có `ownerReferences` trỏ đến đúng ReplicaSet hay trỏ controller khác?
5. **Số lượng:** `DESIRED`, `CURRENT` và `READY` khác nhau tại thời điểm nào?
6. **Khả năng chạy:** Pod Pending, image pull, requests/limits, scheduling, volume, RBAC/ServiceAccount, events?
7. **Khả năng phục vụ:** readiness, Service selector, EndpointSlice và kết nối thật từ client có đạt không?

Không xử lý lỗi “ReplicaSet chưa đủ Ready” bằng cách xóa ngẫu nhiên mọi Pod hoặc thay selector trên production. Xác định tầng gây lỗi trước; ReplicaSet chỉ là một phần của luồng điều phối.

## 9. Tình huống thực tế: ra quyết định đúng

**Tình huống A — Một Pod tự tạo bị xóa.** Ứng dụng khai báo một Pod đơn lẻ, không có ReplicaSet/Deployment. Pod mất và không được tự tạo lại. Giải pháp phù hợp với ứng dụng stateless thường là đưa workload vào **Deployment** (hoặc controller khác phù hợp), không phải cố gắng cấu hình một trường `replicas` bên trong Pod.

**Tình huống B — Đã có ba Pod nhưng tất cả NotReady.** ReplicaSet giữ đúng `replicas: 3`, nên việc tạo thêm ba Pod không được tự động kích hoạt bởi lỗi readiness. Cần kiểm tra startup/readiness probe, image, network, dependency, CPU/memory hoặc cấu hình app; đồng thời xem ảnh hưởng của Service endpoint.

**Tình huống C — Nâng cấp image cho hệ thống đang phục vụ.** Đổi trực tiếp `ReplicaSet.spec.template` có thể khiến chỉ Pod mới thay image, trong khi Pod cũ giữ nguyên. Sử dụng Deployment RollingUpdate, theo dõi `readyReplicas`, `availableReplicas`, `rollout status` và lỗi thực tế để cập nhật an toàn.

**Tình huống D — Hai ReplicaSet cùng chọn nhãn `app=web`.** Nếu còn các Pod chưa có owner, controller có thể adopt Pod ngoài ý muốn; các selector quá rộng làm vận hành khó dự đoán. Dùng selector đủ riêng biệt, nhãn template nhất quán và kiểm tra ownerReferences. Tránh tạo ReplicaSet trực tiếp cùng phạm vi với Deployment.

**Tình huống E — Ba replica nhưng cùng một node.** ReplicaSet đã hoàn thành mục tiêu số lượng, nhưng node hỏng có thể khiến tất cả Pod không sẵn sàng. Phải bổ sung thiết kế **scheduler/topology**, số node và miền lỗi, requests/limits, PodDisruptionBudget và kiểm thử hạ tầng; không coi số replica là bảo đảm HA.

## 10. Câu hỏi tự kiểm tra

1. ReplicaSet căn cứ vào những trường nào để xác định số Pod mong muốn và cấu hình Pod mới?
2. `ReplicaSet.metadata.labels` khác gì `spec.selector.matchLabels` và `spec.template.metadata.labels`?
3. Khi `replicas: 3`, ba Pod đều `Running` nhưng `READY 0/3`, ReplicaSet có tự tạo thêm ba Pod chỉ vì chưa Ready không?
4. Tại sao `spec.selector` phải khớp labels của Pod template? Điều gì xảy ra nếu không?
5. `matchLabels` có nhiều key thì các điều kiện kết hợp AND hay OR? `matchExpressions` hỗ trợ toán tử nào?
6. Một Pod có labels đúng selector nhưng `ownerReferences` trỏ đến ReplicaSet khác. ReplicaSet này có thể tự chiếm ownership không?
7. Điều gì xảy ra khi xóa một Pod thuộc ReplicaSet? Khác gì với xóa chính ReplicaSet?
8. Tại sao sửa image trong Pod template của ReplicaSet không phải một cơ chế rolling update?
9. Deployment, ReplicaSet và Pod liên hệ nhau như thế nào ở một Deployment dùng RollingUpdate?
10. Tại sao Service có thể không có endpoint Ready dù ReplicaSet báo `CURRENT=3`?
11. Muốn tăng số replica ổn định trong môi trường có GitOps/HPA, cần lưu ý nguồn điều khiển nào?
12. Vì sao `replicas=3` không đảm bảo chịu được sự cố mất một node/AZ?

**Gợi ý đáp án:** (1) `spec.replicas`, `spec.selector` và `spec.template`. (2) Nhãn trên ReplicaSet dành cho chính nó; selector chọn Pod; nhãn template được gắn lên Pod. (3) Không, số Pod hoạt động được quản lý đã đủ. (4) Để Pod do RS tạo thuộc phạm vi RS; API từ chối schema không nhất quán. (5) AND; `In`, `NotIn`, `Exists`, `DoesNotExist`. (6) Không tự chiếm Pod đã có controller owner khác. (7) RS tạo Pod mới để bù; xóa RS liên quan cascade/garbage collection và có thể xóa Pod. (8) Pod hiện hữu không tự cập nhật từ template; Deployment quản lý revision/ReplicaSet. (9) Deployment sở hữu và scale các ReplicaSet của revision; ReplicaSet sở hữu Pod. (10) Ready phụ thuộc scheduling, image, probe, selector và endpoint, không chỉ CURRENT. (11) Phải phối hợp Git/CI, controller cao hơn và HPA, tránh tranh chấp giá trị replicas. (12) Scheduler có thể đặt nhiều Pod cùng miền lỗi; cần topology và năng lực cluster.

## Tài liệu tham khảo chính thức

- [Kubernetes: ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — controller duy trì số Pod và quan hệ với selector, Pod template.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — quản lý ReplicaSet, RollingUpdate và revision.
- [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — `matchLabels`, `matchExpressions` và bộ lọc.
- [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences` và quan hệ sở hữu.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod phase/conditions và readiness.

## Kết luận

**ReplicaSet duy trì số Pod bản sao theo `spec.replicas` bằng cách chọn/đối soát Pod theo `spec.selector` và tạo Pod mới từ `spec.template`.** Bộ chọn phải khớp nhãn trên Pod template; ownership được theo dõi bằng `ownerReferences`, không chỉ bằng tên hay labels. ReplicaSet giúp bù Pod mất và duy trì số lượng, nhưng **không tự đảm bảo Pod Ready, Service hoạt động, phân bố HA hoặc nâng cấp image cuốn chiếu**. Trong thực tế, hãy quản lý đa số workload stateless qua **Deployment**, đồng thời dùng `kubectl` để quan sát rõ DESIRED/CURRENT/READY, Pod events, ownership và trạng thái phục vụ trước khi can thiệp.
