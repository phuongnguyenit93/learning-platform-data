# Label, annotation và selector trong liên kết tài nguyên

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cách Kubernetes điều phối workload từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Để triển khai, cập nhật, giám sát và xử lý sự cố cluster theo **trạng thái mong muốn**, trước hết cần hiểu cách các tài nguyên được **gắn metadata** và **chọn đối tượng liên quan**.

Trong chương **API và đối tượng**, bài này giải thích ba khái niệm rất dễ nhầm:

- **Label:** thông tin dạng key/value ngắn dùng để phân loại, tổ chức và chọn tài nguyên.
- **Annotation:** thông tin bổ sung dạng key/value dành cho công cụ hoặc người vận hành; không dùng làm điều kiện của label selector.
- **Selector:** biểu thức dùng để **tìm hoặc chọn** những đối tượng có label phù hợp.

Sau bài học, bạn có thể đọc và thiết kế label/annotation có hệ thống, viết selector đúng cú pháp, giải thích cách Deployment–ReplicaSet–Pod và Service–Pod liên quan với nhau, đồng thời kiểm tra lỗi Service không có endpoint do sai nhãn.

## 1. Metadata của một đối tượng Kubernetes

Hầu hết tài nguyên Kubernetes có `metadata`; hai trường thường gặp là `metadata.labels` và `metadata.annotations`. Cả hai đều là map từ chuỗi **key** sang chuỗi **value**, nhưng mục đích và cách sử dụng khác nhau.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-demo
  namespace: default
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
    tier: backend
    environment: lab
  annotations:
    example.com/runbook: "https://docs.example.com/runbooks/catalog"
    example.com/change-ticket: "CHG-1024"
spec:
  containers:
    - name: web
      image: nginx:1.27-alpine
```

Trong ví dụ, `tier=backend` giúp truy vấn hoặc chọn Pod theo vai trò; `example.com/runbook` giúp người vận hành tìm tài liệu hỗ trợ. **Annotation không tự cấp quyền, tạo liên kết sở hữu hay sửa hành vi ứng dụng** chỉ vì nó được khai báo: chỉ những thành phần được lập trình để đọc annotation cụ thể mới có thể hành động dựa vào nó.

| Tiêu chí | Label | Annotation |
| --- | --- | --- |
| Cấu trúc | `metadata.labels`, chuỗi key/value | `metadata.annotations`, chuỗi key/value |
| Mục đích | Phân nhóm, chọn đối tượng, điều phối theo nhãn | Ghi metadata bổ sung cho con người và controller/tool |
| Label selector sử dụng được? | **Có** | **Không** |
| Value | Ngắn, có giới hạn cú pháp/độ dài | Linh hoạt hơn, có thể chứa văn bản dài hoặc JSON được serialize |
| Ví dụ | `app.kubernetes.io/name=catalog`, `tier=backend` | `example.com/runbook`, checksum, thông tin build |
| Lưu ý | Đổi nhãn có thể đổi membership trong Service/NetworkPolicy | Annotation chỉ có tác dụng nếu có component xử lý nó |

### 1.1. Cú pháp và giới hạn của label

Một label key thường có dạng:

```text
[DNS_PREFIX/]NAME

app.kubernetes.io/name
team.example.com/cost-center
tier
```

- Phần `NAME` dài tối đa **63 ký tự**, phải bắt đầu/kết thúc bằng ký tự chữ hoặc số, bên trong có thể dùng chữ, số, dấu gạch ngang (`-`), gạch dưới (`_`) và dấu chấm (`.`).
- `DNS_PREFIX` là phần tùy chọn, có cấu trúc như DNS subdomain, tối đa **253 ký tự**. Nên dùng domain do tổ chức kiểm soát để tránh xung đột nhãn tùy biến.
- Value của label dài tối đa **63 ký tự**, có thể là chuỗi rỗng; nếu không rỗng phải thỏa quy tắc ký tự tương tự phần `NAME`.
- Các prefix `kubernetes.io/` và `k8s.io/` thuộc không gian tên dành cho thành phần Kubernetes và hệ sinh thái tương ứng; tránh tự tạo nhãn người dùng dưới những prefix dành riêng này.

Ví dụ hợp lệ: `tier=backend`, `release=v1-2`, `team.example.com/owner=platform`. Một URL đầy đủ hay đoạn JSON nhiều ký tự **không phù hợp** làm label value; cân nhắc annotation.

Label thường chỉ nên biểu đạt **đặc trưng hữu ích cho việc nhóm hoặc lựa chọn**. Đừng nhồi cấu hình ứng dụng, nội dung bí mật hoặc văn bản tự do vào label.

### 1.2. Annotation khác label ở đâu?

Annotation key có quy tắc tên tương tự label key, nhưng value được phép mang nội dung linh hoạt hơn; tổng kích thước annotation trên một object bị giới hạn, thường là **256 KiB**. Annotation không thay thế ConfigMap, Secret hoặc kho tài liệu dài.

Một số trường hợp sử dụng:

- Gắn đường dẫn runbook, mã thay đổi, build ID, checksum cấu hình.
- Để controller/operator hoặc công cụ triển khai đọc một khóa annotation **theo hợp đồng mà công cụ đó định nghĩa**.
- Ghi dấu một thay đổi trên **Pod template** để Deployment thực hiện rollout, ví dụ khi dùng `kubectl rollout restart`.

Không lưu access token, mật khẩu, private key hay thông tin nhạy cảm trong cả label lẫn annotation: metadata có thể bị liệt kê qua Kubernetes API, công cụ giám sát và log theo quyền truy cập.

## 2. Selector: tiêu chí chọn đối tượng từ label

Selector là điều kiện áp dụng lên label của đối tượng. Có hai nhóm cú pháp thường dùng: **equality-based** (so sánh bằng/không bằng) và **set-based** (thuộc tập, không thuộc tập, tồn tại/không tồn tại).

### 2.1. Equality-based selector

```bash
# Pod có tier=backend
kubectl get pods -l tier=backend

# Cùng ý nghĩa; viết rõ cú pháp ==
kubectl get pods -l 'tier==backend'

# Chọn Pod có app=catalog VÀ tier=backend
kubectl get pods -l 'app=catalog,tier=backend'

# Điều kiện không bằng (bao gồm cả đối tượng không có nhãn tier)
kubectl get pods -l 'tier!=frontend'

# Xem nhãn của đối tượng
kubectl get pods --show-labels
```

Dấu phẩy trong chuỗi selector là phép **AND**: mọi điều kiện phải đúng. Kubernetes label selector **không có cú pháp OR trực tiếp** giữa nhiều điều kiện độc lập như `app=a OR tier=b`.

### 2.2. Set-based selector

```bash
# Chấp nhận nhiều giá trị của cùng một label
kubectl get pods -l 'environment in (dev,staging)'

# Loại các giá trị nêu ra; cũng khớp Pod không có nhãn environment
kubectl get pods -l 'environment notin (prod,restricted)'

# Bất kỳ đối tượng nào có key team
kubectl get pods -l 'team'

# Đối tượng KHÔNG có key team
kubectl get pods -l '!team'

# Kết hợp các điều kiện bằng AND
kubectl get pods -l 'app.kubernetes.io/name in (catalog,orders),tier=backend'
```

**Lưu ý khác biệt:** `tier!=frontend` và `tier notin (frontend)` cũng có thể chọn tài nguyên **không có key `tier`**. Nếu ý định là “phải có tier, và tier không phải frontend”, kết hợp điều kiện tồn tại với điều kiện không thuộc tập:

```bash
kubectl get pods -l 'tier,tier notin (frontend)'
```

### 2.3. LabelSelector trong manifest

Trong các resource API có trường selector dạng cấu trúc, bạn có thể thấy:

```yaml
selector:
  matchLabels:
    app.kubernetes.io/name: catalog
    tier: backend
  matchExpressions:
    - key: environment
      operator: In
      values:
        - lab
        - staging
    - key: disabled
      operator: DoesNotExist
```

Mọi điều kiện trong `matchLabels` và `matchExpressions` được nối với nhau bằng **AND**. `matchLabels` tương đương các điều kiện `key=value`. Các toán tử trong cấu trúc `LabelSelector` gồm `In`, `NotIn`, `Exists` và `DoesNotExist`; đừng lẫn với các toán tử khác của node affinity hoặc field selector.

**Không phải trường selector nào cũng dùng cùng cú pháp.** Ví dụ:

| Vị trí | Kiểu selector điển hình | Chọn gì? |
| --- | --- | --- |
| Lệnh `kubectl get -l` | Chuỗi selector | Danh sách tài nguyên có label khớp |
| `Deployment.spec.selector` | `LabelSelector` (`matchLabels`, `matchExpressions`) | Pod mà ReplicaSet/Deployment quản lý theo cơ chế controller |
| `Service.spec.selector` | Map key/value so sánh bằng | Pod làm backend cho Service |
| `NetworkPolicy.spec.podSelector` | `LabelSelector` | Pod được policy áp dụng trong namespace của policy |
| `NetworkPolicy` peer selector | `podSelector` và/hoặc `namespaceSelector` | Pod/namespace được xét làm nguồn hoặc đích lưu lượng |
| `Pod.spec.nodeSelector` | Map key/value so sánh bằng | Node có label phù hợp để scheduler xem xét |

**Field selector** là cơ chế khác, ví dụ `kubectl get pods --field-selector spec.nodeName=worker-a`: nó lọc theo field được API hỗ trợ, **không phải label selector**.

## 3. Label gắn kết Deployment, ReplicaSet và Pod như thế nào?

Deployment mô tả trạng thái mong muốn (số replica, Pod template và chính sách rollout). Deployment quản lý ReplicaSet; ReplicaSet quản lý Pod phù hợp. Các controller sử dụng selector để xác định những Pod liên quan, nhưng **quan hệ sở hữu thực tế còn được Kubernetes biểu diễn bằng `ownerReferences`**, không phải chỉ bằng nhãn.

```mermaid
flowchart TD
    D["Deployment catalog-api"] -->|"quản lý"| RS["ReplicaSet của Deployment"]
    RS -->|"tạo và sở hữu"| P1["Pod catalog-api-...-a"]
    RS -->|"tạo và sở hữu"| P2["Pod catalog-api-...-b"]
    S["Service catalog-api"] -.->|"selector khớp label của Pod"| P1
    S -.->|"selector khớp label của Pod"| P2
    NP["NetworkPolicy (nếu có)"] -.->|"podSelector"| P1
    NP -.->|"podSelector"| P2
```

Các mũi tên từ Service/NetworkPolicy là **quan hệ chọn bằng nhãn**, không có nghĩa Service hay NetworkPolicy sở hữu Pod.

### 3.1. Ví dụ Deployment và Service dùng chung tập label

Tạo file `labels-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  annotations:
    example.com/runbook: "https://docs.example.com/runbooks/catalog"
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/component: api
        tier: backend
        app.kubernetes.io/version: v1
      annotations:
        example.com/build-id: "build-001"
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  labels:
    app.kubernetes.io/name: catalog
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
```

Đọc manifest theo ba vị trí **khác nhau**:

1. `Deployment.metadata.labels` gắn trên **đối tượng Deployment**; chúng có ích khi quản trị/truy vấn Deployment, nhưng **không tự động gắn vào Pod**.
2. `Deployment.spec.selector.matchLabels` chọn tập Pod; các nhãn bắt buộc phải được khai báo phù hợp trong `Deployment.spec.template.metadata.labels`. Trong `apps/v1`, selector của Deployment **bất biến sau khi tạo**; muốn thay đổi mô hình quản lý Pod, cần kế hoạch tạo/thay workload an toàn.
3. `Deployment.spec.template.metadata.labels` là nhãn của **Pod được tạo**. Service `spec.selector` sẽ tìm các Pod trong **cùng namespace** có cả hai nhãn `app.kubernetes.io/name=catalog` và `app.kubernetes.io/component=api`.

Hai nhãn `tier=backend` và `app.kubernetes.io/version=v1` có trên Pod nhưng **không** nằm trong selector Service. Vì vậy Service có thể tiếp tục chọn cả Pod phiên bản `v1` và `v2` nếu những Pod đó vẫn mang các nhãn ứng dụng/thành phần ổn định. Điều này phù hợp cho rollout thông thường; routing theo phiên bản có thể cần Service, gateway hoặc quy tắc traffic riêng khi chủ đích tách canary.

### 3.2. Điều gì xảy ra khi sửa nhãn?

| Thay đổi | Hệ quả có thể quan sát |
| --- | --- |
| Đổi `Deployment.metadata.labels` | Chỉ đổi metadata của đối tượng Deployment; không có lý do mặc định để Pod nhận nhãn mới |
| Đổi `Deployment.spec.template.metadata.labels` (vẫn khớp selector) | Thay Pod template, thường tạo revision/rollout mới |
| Đổi `Deployment.spec.selector` | Bị từ chối với Deployment `apps/v1` vì selector bất biến |
| Đổi label của một Pod đang chạy | Pod có thể lập tức ra/vào tập được Service hoặc NetworkPolicy chọn; controller có thể phản ứng theo selector của nó |
| Đổi `Service.spec.selector` | Service có thể chọn tập backend Pod khác mà không cần tạo Service mới |
| Đổi `Service.metadata.labels` | Không mặc nhiên đổi danh sách backend; Service chọn Pod qua `spec.selector` |

**Không sửa label điều khiển trực tiếp trên Pod do controller sở hữu** như một cách cập nhật Deployment lâu dài. Khi Pod bị thay thế, nhãn sẽ lại được lấy từ Pod template; nếu thay nhãn làm Pod không còn khớp selector của controller, bạn còn có thể gây ra hành vi tạo Pod thay thế ngoài dự kiến.

### 3.3. Selector và ownerReferences là hai quan hệ khác nhau

Selector trả lời: **“Đối tượng nào khớp các nhãn này?”**. `metadata.ownerReferences` trả lời: **“Đối tượng nào là chủ sở hữu của tài nguyên này?”** theo mô hình quản lý vòng đời/garbage collection.

Ví dụ:

- Service chọn Pod bằng label, nhưng **không sở hữu** Pod. Xóa Service không làm các Pod đó biến mất.
- Deployment quản lý ReplicaSet và ReplicaSet sở hữu Pod do chúng tạo. Việc scale/xóa Deployment kéo theo quy tắc controller và garbage collection cho các đối tượng phụ thuộc.
- Một số tài nguyên liên kết với nhau qua **tên hoặc reference tường minh**, không phải selector: HPA dùng `scaleTargetRef`; Pod tham chiếu ConfigMap/Secret qua `name`; Pod sử dụng PVC qua `claimName`.

Đừng suy luận mọi quan hệ Kubernetes đều là “có label giống nhau thì được nối với nhau”.

## 4. Service chọn Pod và tạo EndpointSlice

Service kiểu `ClusterIP` cung cấp địa chỉ truy cập ổn định cho một nhóm backend có thể thay đổi theo thời gian. Với Service có `spec.selector`, controller theo dõi Pod khớp nhãn và tạo/cập nhật **EndpointSlice** để biểu diễn các endpoint của Service.

```mermaid
flowchart LR
    C["Client Pod"] --> DNS["DNS: catalog-api"]
    DNS --> VIP["ClusterIP của Service"]
    VIP --> ROUTE["Service routing"]
    ROUTE --> EP["EndpointSlice: Pod IP đủ điều kiện"]
    EP --> P1["catalog Pod 1"]
    EP --> P2["catalog Pod 2"]
```

Sơ đồ mô tả luồng logic: client thường phân giải DNS tới ClusterIP, rồi cơ chế mạng của cluster chuyển lưu lượng đến endpoint. **EndpointSlice không phải proxy dữ liệu**; nó ghi nhận endpoint để thành phần dataplane sử dụng.

Những chi tiết quan trọng:

- Service chỉ chọn Pod **trong cùng namespace** theo `spec.selector`.
- Pod có label khớp không tự động bảo đảm nhận traffic: điều kiện readiness và trạng thái endpoint ảnh hưởng khả năng được sử dụng; hành vi cụ thể còn phụ thuộc các tùy chọn Service như `publishNotReadyAddresses`.
- Service **không cần Pod cùng tên** với Service; điều quyết định là label selector và cổng/đường mạng phù hợp.
- Service **không bắt buộc có selector**; trong trường hợp đó, tập endpoint cần được quản lý theo phương án thích hợp, ví dụ EndpointSlice thủ công hoặc controller riêng.
- Nếu Service selector sai, `kubectl get service` vẫn có thể hiển thị ClusterIP bình thường nhưng **không có endpoint ứng dụng** để chuyển tiếp.

### 4.1. Thực hành trong namespace lab

Các lệnh sau giả định bạn có cluster lab, `kubectl` đã cấu hình và có node đủ điều kiện chạy workload:

```bash
kubectl create namespace labels-lab
kubectl apply -n labels-lab -f labels-demo.yaml

kubectl rollout status deployment/catalog-api -n labels-lab --timeout=120s
kubectl get deployments,pods,services -n labels-lab --show-labels
kubectl get pods -n labels-lab -l 'app.kubernetes.io/name=catalog'
kubectl get pods -n labels-lab -l 'app.kubernetes.io/component=api,tier=backend'

kubectl describe service catalog-api -n labels-lab
kubectl get endpointslices -n labels-lab \
  -l 'kubernetes.io/service-name=catalog-api' -o wide
```

Trong output, kiểm tra:

1. Deployment có `2/2` replica ready sau khi khởi chạy thành công.
2. Các Pod có nhãn `app.kubernetes.io/name=catalog` và `app.kubernetes.io/component=api`.
3. Service có selector tương ứng.
4. EndpointSlice chứa địa chỉ endpoint của các Pod đủ điều kiện; nếu không có, kiểm tra Pod readiness và sự khớp selector.

### 4.2. Quan sát sai khác selector một cách có kiểm soát

Trong **namespace lab**, sửa **chỉ** Service `catalog-api` bằng `kubectl edit service catalog-api -n labels-lab` và tạm đổi giá trị trong `spec.selector` từ:

```yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
```

thành:

```yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: not-found
```

Chờ controller đồng bộ rồi kiểm tra `kubectl describe service catalog-api -n labels-lab` và EndpointSlice: số endpoint phù hợp sẽ giảm về 0 nếu không có Pod nào mang giá trị mới. Deployment và các Pod vẫn có thể `Running`: vấn đề nằm ở **tập backend Service chọn**, không phải trạng thái container.

Khôi phục Service từ manifest ban đầu:

```bash
kubectl apply -n labels-lab -f labels-demo.yaml
kubectl describe service catalog-api -n labels-lab
kubectl get endpointslices -n labels-lab \
  -l 'kubernetes.io/service-name=catalog-api' -o wide
```

Không lặp lại thí nghiệm sửa Service selector trên namespace production vì có thể làm gián đoạn luồng truy cập ứng dụng.

### 4.3. Kiểm tra DNS và khả năng gọi Service

Nếu cluster có CoreDNS và Pod networking hoạt động, thử từ một Pod tạm:

```bash
kubectl run dns-probe -n labels-lab \
  --image=busybox:1.36 --restart=Never \
  --command -- sh -c 'nslookup catalog-api && wget -qO- http://catalog-api'

kubectl logs pod/dns-probe -n labels-lab
kubectl delete pod dns-probe -n labels-lab
```

Lệnh chạy một Pod test có thể kết thúc nhanh; hãy xem log và trạng thái Pod thay vì mặc định mọi thông báo lỗi đều do selector. Nếu endpoint tồn tại nhưng request vẫn lỗi, kiểm tra `targetPort`, readiness, NetworkPolicy, CNI, kube-proxy/dataplane và ứng dụng thực tế.

### 4.4. Dọn bài lab

```bash
kubectl delete -n labels-lab -f labels-demo.yaml
kubectl delete namespace labels-lab
```

Chỉ xóa namespace nếu **chính bạn đã tạo riêng cho bài này** và không có tài nguyên khác cần giữ. Lệnh xóa namespace xóa toàn bộ tài nguyên namespaced trong đó.

## 5. Selector trong NetworkPolicy, scheduling và hệ thống khác

Nhiều API dùng label để quyết định **đối tượng áp dụng chính sách**, nhưng các nhãn có thể biểu đạt những quan hệ khác nhau.

### 5.1. NetworkPolicy: chọn Pod để áp dụng luật mạng

Ví dụ policy cho phép các Pod frontend trong **cùng namespace** kết nối TCP cổng 80 tới các Pod backend có label `app=catalog`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow-frontend
  namespace: labels-lab
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 80
```

**Lưu ý:** manifest Deployment ở phần trước sử dụng `app.kubernetes.io/name=catalog`, **không có `app=catalog`**. Với nhãn hiện tại, policy ví dụ **không chọn được Pod backend nào**. Muốn áp dụng cho lab, đổi `NetworkPolicy.spec.podSelector.matchLabels` thành:

```yaml
podSelector:
  matchLabels:
    app.kubernetes.io/name: catalog
```

Tình huống cố ý khác nhãn này minh họa rủi ro: **policy áp dụng cho một tập Pod khác với tập bạn tưởng**. Kiểm tra selector bằng `kubectl get pods -n labels-lab -l 'app.kubernetes.io/name=catalog'` trước khi triển khai policy.

Một số nguyên tắc:

- `NetworkPolicy.spec.podSelector` chọn Pod trong **namespace của policy**; `podSelector: {}` chọn mọi Pod trong namespace ấy.
- Trong một peer của `from`/`to`, `podSelector` và `namespaceSelector` **cùng xuất hiện** nghĩa là chọn Pod khớp trong namespace khớp (AND). Hai peer **tách thành hai phần tử** trong danh sách nghĩa là OR.
- NetworkPolicy chỉ có hiệu lực thực tế nếu CNI/network implementation hỗ trợ enforcement. Việc API chấp nhận object không tự bảo đảm chặn/cho phép traffic như mong đợi.
- Khi một Pod đã được policy chọn để cô lập theo một chiều, các policy liên quan góp phần tạo **tập luật cho phép cộng dồn**, không có cơ chế “deny” tường minh ưu tiên mọi allow trong API NetworkPolicy cơ bản.

### 5.2. Scheduler chọn node theo label

Trong Pod spec, `nodeSelector` chọn **node** có nhãn khớp:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
  containers:
    - name: app
      image: nginx:1.27-alpine
```

Đây là một ví dụ khác về việc dùng label để kết nối yêu cầu của Pod với khả năng của node. Scheduler vẫn cần kiểm tra tài nguyên còn cấp phát được, taints/tolerations, topology, volume và điều kiện khác; **nodeSelector khớp không đủ bảo đảm Pod được lập lịch**.

Nếu cần điều kiện phức tạp hoặc ưu tiên mềm, dùng `nodeAffinity` với `requiredDuringSchedulingIgnoredDuringExecution` hoặc `preferredDuringSchedulingIgnoredDuringExecution`. Các biểu thức này được khai báo trong **Pod spec**, không nằm trong `metadata.labels`.

### 5.3. Các hệ thống dùng nhãn theo cách khác nhau

- **kubectl:** chọn tài nguyên hiển thị hoặc thao tác theo selector; ví dụ `kubectl get deployments -l app.kubernetes.io/part-of=commerce`.
- **Monitoring:** có thể khám phá/nhóm target, dashboard hoặc alert bằng label; chi tiết phụ thuộc agent và cấu hình giám sát.
- **GitOps/policy controller:** có thể chọn tài nguyên để áp chính sách hoặc nhóm workload; cần đọc hợp đồng của công cụ tương ứng.
- **Topology và Pod affinity:** dùng label Pod/node cùng các ràng buộc topology để quyết định nơi đặt replica.

Không mặc định rằng hai công cụ sẽ diễn giải cùng một label theo cùng một cách, hoặc rằng mọi annotation/label mà công cụ tự tạo đều nên được sửa bằng tay.

## 6. Quy ước đặt nhãn cho môi trường thực tế

Kubernetes khuyến nghị bộ nhãn ứng dụng chuẩn để công cụ và con người hiểu đối tượng một cách nhất quán. Không phải tất cả đều bắt buộc.

| Nhãn khuyến nghị | Ý nghĩa ví dụ | Giá trị minh họa |
| --- | --- | --- |
| `app.kubernetes.io/name` | Tên ứng dụng | `catalog` |
| `app.kubernetes.io/instance` | Một instance triển khai | `catalog-prod` |
| `app.kubernetes.io/version` | Phiên bản ứng dụng | `v2` |
| `app.kubernetes.io/component` | Thành phần trong hệ thống | `api` |
| `app.kubernetes.io/part-of` | Hệ thống lớn chứa ứng dụng | `commerce` |
| `app.kubernetes.io/managed-by` | Công cụ quản lý | `Helm` |

Đề xuất cho hệ thống nhiều service:

1. **Thiết kế label phục vụ mục đích rõ ràng.** Ví dụ `name` để nhóm Pod cùng ứng dụng, `component` để phân biệt API/worker, `part-of` để tìm toàn bộ sản phẩm.
2. **Giữ label trong selector điều khiển ổn định.** Đưa các thuộc tính hay thay đổi như version/build vào label bổ sung nếu việc thay đổi không nên làm mất endpoint hoặc thay tập Pod mà controller sở hữu.
3. **Dùng namespace để phân vùng phạm vi**, cùng với RBAC/NetworkPolicy và các cơ chế thực tế; label **không phải ranh giới bảo mật**.
4. **Chọn prefix quản trị rõ ràng** cho custom labels/annotations, ví dụ `platform.example.com/team`, và ghi lại chính sách ai được thay đổi.
5. **Tránh độ đa dạng giá trị không kiểm soát** ở nhãn dùng cho metrics/cost attribution; nhãn có cardinality quá lớn có thể làm tốn tài nguyên của hệ thống giám sát hoặc quản lý.
6. **Không dựa vào metadata chứa bí mật.** Dùng cơ chế Secret, quyền truy cập, mã hóa và bảo vệ phù hợp với dữ liệu.

### Annotation có tự làm ứng dụng rollout không?

Không. Cần phân biệt:

```yaml
# Trường hợp A: annotation trên chính Deployment object
metadata:
  annotations:
    example.com/change-ticket: "CHG-1024"

# Trường hợp B: annotation trong Pod template của Deployment
spec:
  template:
    metadata:
      annotations:
        example.com/config-revision: "sha256-abc..."
```

Thay đổi trong **Pod template** làm thay `PodTemplateSpec`, vì thế Deployment có thể tạo ReplicaSet/revision mới và rollout Pod. Đổi annotation **chỉ ở Deployment.metadata** không tự thay Pod template. `kubectl rollout restart deployment/catalog-api` hoạt động bằng cách cập nhật annotation trên template để kích hoạt rollout.

Tương tự, thêm một annotation checksum không tự tính checksum và cũng không tự theo dõi ConfigMap: pipeline, Helm chart hoặc controller phải **cập nhật giá trị annotation** khi nội dung config thay đổi.

## 7. Quy trình kiểm tra khi tài nguyên “không liên kết” như mong đợi

Khi Deployment có Pod nhưng Service không nhận traffic, hoặc policy không áp dụng, điều tra theo thứ tự:

1. **Xác định đối tượng được chọn và phạm vi.** Service chọn Pod trong namespace nào? NetworkPolicy chọn Pod nào? Deployment selector dùng key gì?
2. **Đọc selector thực tế**, không dựa trên tên đối tượng:

   ```bash
   kubectl get deployment catalog-api -n labels-lab -o yaml
   kubectl get service catalog-api -n labels-lab -o yaml
   kubectl describe service catalog-api -n labels-lab
   ```

3. **Đối chiếu Pod labels và selector bằng lệnh lọc cùng điều kiện:**

   ```bash
   kubectl get pods -n labels-lab --show-labels
   kubectl get pods -n labels-lab \
     -l 'app.kubernetes.io/name=catalog,app.kubernetes.io/component=api' \
     -o wide
   ```

4. **Kiểm tra endpoint và readiness:**

   ```bash
   kubectl get endpointslices -n labels-lab \
     -l 'kubernetes.io/service-name=catalog-api' -o yaml
   kubectl get pods -n labels-lab -o wide
   kubectl describe pod -n labels-lab POD_NAME
   ```

5. **Phân biệt lỗi chọn tài nguyên và lỗi dataplane.** Nếu Service không có endpoint, ưu tiên kiểm tra label, namespace và readiness. Nếu endpoint đã đúng nhưng request vẫn thất bại, kiểm tra Service port/targetPort, ứng dụng lắng nghe, DNS/CNI/NetworkPolicy hoặc chính sách lưu lượng khác.
6. **Sửa nguồn khai báo trạng thái mong muốn.** Với Pod do Deployment quản lý, sửa Deployment/Helm/GitOps manifest thay vì liên tục chỉnh tay nhãn Pod; theo dõi rollout và xác nhận endpoint phục hồi.

| Triệu chứng | Khả năng liên quan label/selector | Cách xác nhận |
| --- | --- | --- |
| Service có ClusterIP nhưng không có endpoint | `spec.selector` không khớp labels Pod hoặc Pod chưa Ready | So `kubectl describe svc`, `kubectl get pods --show-labels`, EndpointSlice |
| Deployment không chấp nhận cập nhật selector | Selector `apps/v1` bất biến | Kiểm tra lỗi validation/API; lên kế hoạch workload mới nếu cần đổi |
| Pods thuộc nhiều phiên bản đều nhận traffic | Service selector không chứa nhãn `version` | Xem `Service.spec.selector` và Pod labels |
| NetworkPolicy không chặn traffic | Selector không chọn Pod hoặc CNI không enforce | Đối chiếu `podSelector`/namespace, kiểm thử policy và khả năng CNI |
| Pod không lên node dù node có tài nguyên | `nodeSelector`/affinity không khớp label node | `kubectl describe pod` và `kubectl get nodes --show-labels` |
| `kubectl -l` trả thiếu hoặc thừa đối tượng | Điều kiện AND, toán tử `!=`/`notin`, key bị thiếu | Tách selector thành điều kiện đơn, so nhãn thực tế |
| Đổi annotation nhưng Pod không restart | Chỉ sửa metadata của Deployment | Kiểm tra thay đổi có nằm trong `spec.template` hay không |

## 8. Câu hỏi tự kiểm tra

1. Vì sao thêm `metadata.labels` trên Deployment không đồng nghĩa Pod mới được gắn label đó?
2. Nếu Service chọn `app=catalog,tier=backend`, một Pod chỉ có `app=catalog` có được chọn không? Vì sao?
3. Vì sao selector `tier!=frontend` có thể cho kết quả khác với ý định “chỉ chọn Pod đã gắn tier”?
4. Đổi `Service.spec.selector` khác với đổi `Deployment.spec.selector` ở điểm nào?
5. Khi Service không có endpoint, vì sao cần kiểm tra cả **label lẫn readiness**, thay vì chỉ `kubectl get pods`?
6. Một annotation chứa checksum cấu hình có tự cập nhật khi ConfigMap đổi không? Thành phần nào phải đổi Pod template để rollout?
7. Label selector và `ownerReferences` phân biệt ra sao? Xóa Service có tự động xóa Pod được nó chọn không?

Gợi ý trả lời: (1) label của Pod nằm trong `spec.template.metadata.labels`; (2) không vì thiếu điều kiện `tier=backend`; (3) điều kiện không bằng có thể khớp đối tượng thiếu key; (4) Service selector có thể đổi để chọn backend, Deployment selector `apps/v1` bất biến; (5) endpoint còn phụ thuộc readiness; (6) không, công cụ/controller phải thay template; (7) selector chọn thành viên, owner reference thể hiện quan hệ sở hữu/vòng đời, Service không sở hữu Pod.

## Tổng kết

**Label mô tả tài nguyên; selector chọn tài nguyên bằng label; annotation bổ sung thông tin cho con người hoặc công cụ biết cách sử dụng.** Bộ ba này giúp các controller và thành phần Kubernetes làm việc với những tập đối tượng có thể thay đổi liên tục, nhưng mỗi API có **phạm vi và cách diễn giải selector riêng**.

Trong vận hành, hãy luôn kiểm tra ba điều: **selector nằm ở đâu, nó chọn labels của đối tượng nào, và tập đối tượng khớp có thật sự sẵn sàng hay không**. Với Deployment, phân biệt selector quản lý Pod và ownerReferences; với Service, kiểm tra Pod labels/EndpointSlice; với NetworkPolicy, xác nhận Pod được chọn và khả năng enforcement của CNI. Quy ước label ổn định và thay đổi qua manifest giúp rollout, giám sát và khắc phục sự cố workload trên cluster an toàn hơn.
