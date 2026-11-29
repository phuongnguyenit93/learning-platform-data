# Theo dõi thay đổi bằng watch, wait cùng trạng thái điều kiện

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, chúng ta học cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát, khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Bài thuộc chương **kubectl và kubeconfig** tập trung vào cách quan sát quá trình Kubernetes đưa tài nguyên từ trạng thái hiện tại đến trạng thái mong muốn.

Bạn sẽ trả lời được bốn câu hỏi:

1. Làm cách nào quan sát những lần tài nguyên Kubernetes thay đổi **theo thời gian thực** bằng `kubectl get --watch`?
2. Làm cách nào **chờ một điều kiện cụ thể** trước khi tiếp tục một thao tác hoặc pipeline bằng `kubectl wait`?
3. `phase`, `condition`, các cột `STATUS`/`READY` và trạng thái rollout của controller khác nhau ra sao?
4. Khi một điều kiện không đạt trước thời hạn, phải đọc thông tin nào để xác định lỗi ở scheduler, kubelet, controller, mạng hay storage?

> **Bối cảnh:** Các ví dụ dùng cú pháp lệnh `kubectl` trong shell kiểu Bash và cluster lab có kubeconfig hợp lệ. Cú pháp trích dẫn JSONPath có thể cần điều chỉnh khi dùng PowerShell hoặc Command Prompt. Những giá trị như tên Pod, thời gian sự kiện và số replica trong output chỉ mang tính minh họa.

## 1. Vì sao cần watch và wait trong Kubernetes?

Kubernetes vận hành theo cơ chế **reconciliation**: người dùng khai báo trạng thái mong muốn qua API; các controller, scheduler và kubelet quan sát rồi thực hiện hành động để tiến gần đến trạng thái đó. Lệnh tạo tài nguyên thành công **không đồng nghĩa** container đã chạy, endpoint đã sẵn sàng hoặc rollout đã hoàn tất.

Ví dụ, bạn thực thi:

```bash
kubectl apply -f deployment.yaml
```

API server có thể chấp nhận Deployment ngay, trong khi quá trình tạo ReplicaSet, tạo Pod, lập lịch, kéo image, thiết lập mạng, chạy readiness probe và cập nhật trạng thái còn đang diễn ra.

Có ba cách nhìn khác nhau:

| Cách quan sát | Lệnh tiêu biểu | Câu hỏi được trả lời |
| --- | --- | --- |
| **Snapshot** | `kubectl get pods` | Tài nguyên đang ở trạng thái nào **tại thời điểm truy vấn**? |
| **Watch** | `kubectl get pods --watch` | Tài nguyên có những **thay đổi nào được API thông báo** sau khi bắt đầu quan sát? |
| **Wait** | `kubectl wait --for=condition=Ready pod/...` | Một điều kiện được chỉ định đã thỏa **trước thời hạn** hay chưa? |
| **Rollout status** | `kubectl rollout status deployment/...` | Controller đã hoàn tất quá trình **rollout** của workload hay chưa? |

`kubectl get --watch` phù hợp cho **người quan sát hoặc công cụ cần nhận diễn biến**; `kubectl wait` phù hợp cho **cổng đồng bộ có kết quả thành công/thất bại rõ ràng**; còn `kubectl rollout status` hiểu ngữ nghĩa rollout của từng loại controller được hỗ trợ.

```mermaid
flowchart TD
    A["kubectl apply: ghi trạng thái mong muốn"] --> B["API server lưu đối tượng"]
    B --> C["Controller tạo/cập nhật tài nguyên liên quan"]
    C --> D["Scheduler gán node; kubelet khởi chạy Pod"]
    D --> E["Kubelet và controller cập nhật status/conditions"]
    B -. "GET một lần" .-> F["kubectl get: snapshot"]
    E -. "API WATCH" .-> G["kubectl get -w: theo dõi biến đổi"]
    E -. "Kiểm tra predicate" .-> H["kubectl wait: đạt điều kiện / timeout"]
    E -. "Tiến độ rollout" .-> I["kubectl rollout status"]
```

Sơ đồ thể hiện luồng logic; các cập nhật trong thực tế có thể xảy ra nhiều lần, bị trì hoãn hoặc tạm thời thất bại. Một dòng “Running” tại một thời điểm không phải bằng chứng ứng dụng sẽ luôn khỏe sau đó.

## 2. Bắt đầu từ kubeconfig, context và quyền truy cập

`kubectl` lấy thông tin kết nối và danh tính từ **kubeconfig** (thường là `~/.kube/config` hoặc đường dẫn được chỉ định qua `KUBECONFIG`/`--kubeconfig`). Một **context** kết hợp cluster, người dùng/thông tin xác thực và có thể kèm namespace mặc định.

Trước khi theo dõi hoặc chờ tài nguyên, xác nhận bạn đang thao tác với đúng cluster:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
```

Với nhiều cluster, nên chỉ định rõ `--context` ở các lệnh nhạy cảm hoặc kiểm tra lại context trước khi thao tác. `-n`/`--namespace` đặt phạm vi namespace cho tài nguyên namespaced, còn `-A`/`--all-namespaces` cho phép liệt kê ở nhiều namespace nếu RBAC cho phép. Chúng **không** thay đổi cấu hình context trừ khi bạn chạy lệnh cấu hình tương ứng.

Các thao tác cần quyền API thích hợp. Đặc biệt, **đọc một lần** và **theo dõi watch** có thể yêu cầu các quyền khác nhau (`get`, `list`, `watch`):

```bash
kubectl auth can-i get pods -n default
kubectl auth can-i list pods -n default
kubectl auth can-i watch pods -n default
kubectl auth can-i get deployments.apps -n default
```

Nếu `kubectl get pods` hoạt động nhưng `kubectl get pods --watch` báo `Forbidden`, hãy kiểm tra quyền `watch` trong RBAC và phạm vi namespace. Không dùng kubeconfig admin để giải quyết nhanh lỗi phân quyền trong vận hành thường xuyên.

## 3. Đọc trạng thái: spec, status, phase và condition

Kubernetes thường tách:

- **`spec`:** trạng thái mong muốn, ví dụ số replica trong Deployment, image, resources và readiness probe.
- **`status`:** trạng thái được quan sát, thường do controller/kubelet cập nhật.
- **`status.conditions`:** danh sách các mệnh đề trạng thái có tên và giá trị được công bố bởi thành phần điều khiển.
- **Cột `STATUS` trong `kubectl get`:** cách trình bày tổng hợp cho con người; không phải lúc nào cũng trùng một trường `status.phase`.

### 3.1. Condition là gì?

Condition thường có cấu trúc tương tự:

```yaml
status:
  conditions:
    - type: Ready
      status: "True"
      reason: ContainersReady
      message: "All containers are ready"
      lastTransitionTime: "2026-01-01T10:00:00Z"
```

Đây là **ví dụ rút gọn** để thấy ý nghĩa các field, không phải output bắt buộc của mọi Pod:

| Field | Ý nghĩa |
| --- | --- |
| `type` | Tên điều kiện, ví dụ `Ready`, `Available`, `Complete` |
| `status` | Giá trị chuỗi `"True"`, `"False"` hoặc `"Unknown"` |
| `reason` | Mã lý do ngắn, giúp phân loại tình huống |
| `message` | Mô tả chi tiết do thành phần cập nhật condition ghi |
| `lastTransitionTime` | Lần cuối **giá trị status của condition** chuyển trạng thái, nếu được cung cấp |
| `observedGeneration` | Có trên **một số** tài nguyên/condition để ghi nhận generation mà controller đã quan sát; không phải field phổ biến trên mọi condition |

**Không có condition** khác với **condition tồn tại nhưng có `status: "False"`**. Tên condition và cách cập nhật phụ thuộc loại tài nguyên, controller và phiên bản API. Không giả định mọi resource đều có condition `Ready`.

### 3.2. Pod phase khác Pod Ready

Pod thường có `status.phase` với các giá trị như `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown`. Tuy nhiên:

- `Running` chỉ cho biết Pod đã được gán node và các container đã được tạo; container có thể đang chạy, đang khởi động hoặc khởi động lại.
- `Ready=True` cho biết Pod thỏa điều kiện sẵn sàng theo các container readiness và các readiness gate được cấu hình; đây là tín hiệu quan trọng để quyết định đưa Pod vào Service endpoint.
- `CrashLoopBackOff` thường là **reason** hiển thị trong cột `STATUS` của `kubectl get pods`, **không phải** một `Pod phase` chính thức.
- Pod `Pending` có thể chưa được scheduler gán node; nhưng cũng có thể đã có node và đang chờ image, volume hoặc sandbox.

Truy vấn một Pod cụ thể:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
```

Nếu chỉ cần các điều kiện, có thể dùng JSONPath (ví dụ Bash):

```bash
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{"\n"}{end}'
```

Một Pod có thể có các condition như `PodScheduled`, `Initialized`, `ContainersReady`, `Ready` và một số condition khác tùy tính năng/cấu hình. Phải đọc **`reason`/`message`, Events và containerStatuses** khi muốn biết *vì sao* condition chưa đạt.

### 3.3. Condition của Deployment, Node, Job

| Tài nguyên | Condition thường dùng | Điều nó nói lên | Không thể suy ra |
| --- | --- | --- | --- |
| Pod | `Ready=True` | Pod đáp ứng readiness đã khai báo tại thời điểm quan sát | Ứng dụng không còn lỗi hoặc sẽ luôn đáp ứng SLO |
| Deployment | `Available=True` | Có đủ số Pod available theo tiêu chí `minReadySeconds`/`maxUnavailable` hiện tại | Bản cập nhật mới nhất đã triển khai xong mọi replica |
| Deployment | `Progressing=True/False` | Controller đang/đã có tiến triển hoặc ghi nhận tiến trình thất bại theo chính sách | Mọi container đều sẵn sàng tại thời điểm quan sát |
| Node | `Ready=True` | Kubelet/node báo điều kiện hoạt động phù hợp | Mọi Pod trên node đều healthy hoặc node có đủ resources cho Pod mới |
| Job | `Complete=True` | Job đạt điều kiện hoàn thành theo controller | Workload dạng Deployment hoặc Service sẵn sàng |
| Job | `Failed=True` | Job được controller đánh dấu thất bại | Có thể khắc phục bằng chờ thêm vô thời hạn |

Ví dụ một Deployment đang rollout có thể vẫn giữ `Available=True` vì các Pod cũ tiếp tục phục vụ, dù replica với image mới chưa sẵn sàng. Vì vậy, **đừng dùng `wait --for=condition=Available` để khẳng định hoàn tất rollout phiên bản mới**.

### 3.4. Generation và observedGeneration

Nhiều controller nhận thay đổi của `spec` theo `metadata.generation` và cập nhật `status.observedGeneration` khi đã quan sát generation tương ứng. Có thể tham khảo hai giá trị:

```bash
kubectl get deployment DEPLOYMENT_NAME -n NAMESPACE \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\n"}'
```

Nếu `observedGeneration` còn thấp hơn `generation`, phần `status` có thể vẫn phản ánh **spec cũ**. Tuy vậy, ngay cả khi controller đã quan sát generation mới, điều đó **chưa bảo đảm** các replica mới đã available. Đánh giá rollout cần kết hợp kết quả của controller, số replica và tình trạng Pod.

## 4. Theo dõi biến đổi với kubectl get --watch

### 4.1. Watch một loại tài nguyên

```bash
# Hiển thị danh sách ban đầu, tiếp tục in thay đổi khi có cập nhật
kubectl get pods -n default --watch

# Cách viết ngắn
kubectl get pods -n default -w -o wide

# Theo dõi các Pod có nhãn app=catalog
kubectl get pods -n default -l app=catalog --watch

# Theo dõi riêng một Deployment
kubectl get deployment/catalog-api -n default --watch

# Xem sự kiện Event khi chúng xuất hiện/được cập nhật
kubectl get events -n default --watch
```

Thông thường, `kubectl get -w` hiển thị trạng thái ban đầu rồi tiếp tục cập nhật cho đến khi bạn nhấn **Ctrl+C** hoặc kết nối kết thúc. Nếu mục tiêu chỉ xem các cập nhật **sau thời điểm bắt đầu watch**, cân nhắc `--watch-only`:

```bash
kubectl get pods -n default --watch-only
```

Lưu ý `--watch-only` không trình bày snapshot ban đầu như `--watch`. Nếu đối tượng không có thay đổi mới, bạn có thể không nhận được dòng nào dù nó đang tồn tại.

Một ví dụ output rút gọn khi Pod được tạo:

```text
NAME              READY   STATUS              RESTARTS   AGE
catalog-demo      0/1     Pending             0          0s
catalog-demo      0/1     ContainerCreating   0          3s
catalog-demo      1/1     Running             0          7s
```

Các dòng hiển thị là những **ảnh trạng thái** trong quá trình quan sát, không phải một lịch sử đầy đủ và bảo đảm không bỏ sót mọi chuyển trạng thái nội bộ. Ví dụ container có thể khởi động rồi restart rất nhanh; muốn biết nguyên nhân cần đọc `containerStatuses`, Events và log.

### 4.2. Watch vận hành như thế nào ở mức Kubernetes API?

Kubernetes API hỗ trợ thao tác **LIST** và **WATCH**:

1. Client lấy danh sách/snapshot các object theo một phạm vi và selector phù hợp.
2. Watch nhận các sự kiện thay đổi đối tượng như `ADDED`, `MODIFIED` hoặc `DELETED` gắn với quá trình cập nhật qua API.
3. `resourceVersion` cho phép client theo dõi tiến trình thay đổi nhất quán theo giao thức API; thư viện client chuẩn thường đảm nhiệm việc kết nối lại và lấy snapshot mới khi cần.

Các điểm giới hạn cần nhớ:

- Watch là **luồng quan sát trạng thái API**, không phải cơ chế message queue lưu sự kiện mãi mãi.
- Kết nối có thể mất, watch hết hạn, hoặc `resourceVersion` cũ không còn được máy chủ phục vụ. Ví dụ lỗi `410 Gone` yêu cầu client khởi tạo lại việc theo dõi theo đúng giao thức.
- Không coi thứ tự/độ phân giải dòng output là phép đo chính xác thời gian khởi động container hoặc mọi transition của controller.
- Khi cần điều tra lịch sử lâu dài, hãy dùng log/audit/metrics/event collection chuyên dụng; Kubernetes Event cũng có vòng đời và có thể bị gộp/hết hạn.

Trong các script, **watch chỉ để hiển thị tiến trình** sẽ khó xác định điều kiện dừng. Khi cần biết “đã Ready hay chưa?”, `kubectl wait` hoặc `kubectl rollout status` thường phù hợp hơn.

### 4.3. Watch selector không phải liên kết sở hữu

Ví dụ `kubectl get pods -l app=catalog -w` quan sát những Pod khớp nhãn `app=catalog` tại namespace được chọn. Những Pod này có thể thuộc nhiều ReplicaSet/Job khác nhau, thậm chí không do Deployment nào sở hữu.

Ngược lại, một Pod có nhãn thay đổi và không còn khớp selector có thể biến mất khỏi tập watch, nhưng điều đó **không đồng nghĩa** Pod đã bị xóa khỏi cluster. Cần phân biệt việc không còn khớp selector với sự kiện xóa đối tượng thực sự.

## 5. Chờ điều kiện với kubectl wait

`kubectl wait` kiểm tra điều kiện của một hoặc nhiều tài nguyên và thoát khi điều kiện thỏa hoặc khi hết `--timeout`. Lệnh trả **exit code 0** khi thành công; trường hợp không tìm thấy tài nguyên, lỗi API, thiếu quyền hoặc hết thời gian thường trả **exit code khác 0**.

### 5.1. Các dạng cú pháp phổ biến

```bash
# Chờ một Pod hiện có đạt Ready=True
kubectl wait --for=condition=Ready pod/catalog-demo \
  -n default --timeout=120s

# Chờ mọi Pod ĐÃ khớp selector tại lúc chạy lệnh đạt Ready
kubectl wait --for=condition=Ready pod \
  -l app=catalog -n default --timeout=120s

# Chờ Deployment đạt condition Available=True
kubectl wait --for=condition=Available deployment/catalog-api \
  -n default --timeout=180s

# Chờ một Job đánh dấu Complete=True
kubectl wait --for=condition=Complete job/report-once \
  -n default --timeout=300s

# Chờ một đối tượng được tạo
kubectl wait --for=create pod/catalog-demo \
  -n default --timeout=60s

# Chờ một đối tượng biến mất khỏi API
kubectl wait --for=delete pod/catalog-demo \
  -n default --timeout=60s
```

Tên tài nguyên và namespace trong các ví dụ là **mẫu**; cần thay bằng tài nguyên tồn tại/phù hợp với điều kiện muốn chờ. `--for=create`/`--for=delete` dùng để chờ **sự tồn tại/xóa** của đối tượng; `--for=condition=...` dùng `status.conditions`; `--for=jsonpath=...` dùng giá trị field tùy ý được API trả về.

### 5.2. Chờ một field không có condition tương ứng

Không phải mọi trạng thái đều nằm trong `status.conditions`. Chẳng hạn, muốn chờ một Pod cụ thể chuyển sang `phase=Running` (chỉ phản ánh phase, **không** thay cho readiness), có thể dùng:

```bash
kubectl wait pod/catalog-demo -n default \
  --for=jsonpath='{.status.phase}'=Running --timeout=120s
```

Tương tự, PVC thường có `status.phase=Bound` chứ không phải condition `Bound` dùng chung:

```bash
kubectl wait pvc/data-demo -n default \
  --for=jsonpath='{.status.phase}'=Bound --timeout=180s
```

Chú ý các khác biệt:

- `--for=condition=Ready` là kiểm tra condition có `type=Ready` và `status=True`.
- `--for=jsonpath='{.status.phase}'=Running` so sánh một field với giá trị mong đợi; chỉ phù hợp nếu bạn biết field đó được API cập nhật và thực sự phản ánh mục tiêu.
- Một field **tạm thời** khớp có thể thay đổi ngay sau khi lệnh thoát. `wait` không tạo bảo đảm về trạng thái tương lai.
- Nếu cần nhiều điều kiện độc lập (ví dụ PVC Bound *và* Pod Ready), dùng các bước `wait` riêng rồi xử lý kết quả, không gộp các field tùy ý thành một giả định.

### 5.3. Hai bẫy khi dùng label selector

**Bẫy thứ nhất: chưa có đối tượng nào để chọn.** Lệnh sau:

```bash
kubectl wait --for=condition=Ready pods \
  -l app=catalog -n default --timeout=120s
```

không có nghĩa “chờ đến khi một Pod có label `app=catalog` được tạo”. Nếu danh sách lúc đầu không có Pod khớp, lệnh có thể trả lỗi **không có tài nguyên phù hợp**. Hãy chờ tài nguyên gốc được tạo hoặc dùng `--for=create` với tên tài nguyên đã biết trước, rồi mới kiểm tra condition.

**Bẫy thứ hai: đối tượng chọn trước không bao phủ toàn bộ rollout về sau.** Một lệnh `wait` theo selector kiểm tra tập tài nguyên được xác định khi chạy lệnh; nó **không** tự trở thành điều kiện “tất cả các Pod từng xuất hiện trong suốt rollout đều Ready”. Nếu Pod cũ đã Ready và Pod mới chưa được tạo, việc chờ theo selector có thể thành công quá sớm so với mục tiêu rollout.

Khi mục tiêu thực sự là “Deployment đã triển khai revision mới”, ưu tiên:

```bash
kubectl rollout status deployment/catalog-api \
  -n default --timeout=180s
```

### 5.4. Timeout, lỗi và exit code

Trong automation, luôn đặt `--timeout` rõ ràng phù hợp với loại workload. Không nên thiết kế pipeline đợi vô hạn vì một Pod có thể không bao giờ Ready do thiếu capacity, lỗi image, storage hoặc policy.

```bash
if kubectl wait --for=condition=Ready pod/catalog-demo \
     -n default --timeout=90s; then
  echo "Pod is Ready"
else
  echo "Pod did not reach Ready before timeout"
  kubectl describe pod/catalog-demo -n default
  exit 1
fi
```

Mẫu trên dành cho Bash. Một lần `wait` thất bại không nói chính xác nguyên nhân; cần xem `describe`, Events, logs và các controller liên quan. Timeout của **client** không đồng nghĩa controller đã đánh dấu tài nguyên là `Failed`.

## 6. Deployment: Available khác hoàn tất rollout

Đây là một trong những trường hợp gây hiểu nhầm phổ biến nhất.

Khi Deployment được cập nhật, trạng thái có thể gồm:

- `.spec.replicas`: số replica mong muốn.
- `.status.replicas`: tổng replica mà Deployment báo đang có.
- `.status.updatedReplicas`: số replica theo Pod template hiện tại.
- `.status.readyReplicas`: replica Ready.
- `.status.availableReplicas`: replica đã đáp ứng tiêu chí available, gồm `minReadySeconds` nếu có.
- `.status.conditions`: thông tin như `Available`, `Progressing` và nguyên nhân liên quan.

Một Deployment có ba replica cũ vẫn available, trong khi bản mới đang khởi tạo, có thể **đồng thời** có `Available=True` và `updatedReplicas` chưa đạt mục tiêu. Chờ `Available` lúc đó có thể thoát ngay dù bản mới chưa triển khai xong.

```bash
# Xem tiến độ tổng quát
kubectl get deployment catalog-api -n default -o wide

# Theo dõi các lần status thay đổi
kubectl get deployment catalog-api -n default --watch

# Đọc chi tiết số replica và conditions
kubectl describe deployment catalog-api -n default
kubectl get deployment catalog-api -n default -o yaml

# Chờ rollout theo ngữ nghĩa Deployment
kubectl rollout status deployment/catalog-api -n default --timeout=180s
```

`kubectl rollout status` dùng ngữ nghĩa của rollout để chờ hoàn tất, và có thể báo lỗi nếu Deployment vượt `progressDeadlineSeconds`. Khi có nhiều thay đổi liên tiếp, lệnh mặc định có thể theo dõi revision mới nhất; có thể dùng tùy chọn `--revision` khi pipeline cần ràng buộc vào một revision cụ thể.

Việc `rollout status` thành công không thay thế smoke test ứng dụng: health của Deployment là tín hiệu quan trọng nhưng không chứng minh đường đi DNS, Service, Ingress, database hoặc hành vi nghiệp vụ đều đúng.

## 7. Thực hành: quan sát một Deployment thay đổi

Thực hành trên **cluster lab** có node nhận workload, CNI và registry image hoạt động. Dùng namespace riêng `watch-lab` để các lệnh không ảnh hưởng workload khác. Cần có quyền tạo namespace/Deployment và đọc/watch tài nguyên trong namespace này.

### Bước 1 — Tạo một Deployment có readiness probe

Lưu manifest dưới tên `watch-wait-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: watcher-demo
  labels:
    app.kubernetes.io/name: watcher-demo
spec:
  replicas: 2
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: watcher-demo
  template:
    metadata:
      labels:
        app: watcher-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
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
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
```

Tạo namespace và áp manifest:

```bash
kubectl create namespace watch-lab
kubectl apply -n watch-lab -f watch-wait-demo.yaml
kubectl get deployment watcher-demo -n watch-lab -o wide
kubectl get pods -n watch-lab -l app=watcher-demo -o wide
```

Pod mới có thể đang `Pending`/`ContainerCreating` trước khi `Running`. Sự hiện diện của `readinessProbe` có nghĩa container phải được kubelet kiểm tra theo cấu hình trước khi Pod có thể được coi là Ready.

### Bước 2 — Quan sát bằng watch trong hai cửa sổ terminal

Mở **Terminal A** (để lệnh chạy và in cập nhật):

```bash
kubectl get pods -n watch-lab -l app=watcher-demo -w -o wide
```

Trong **Terminal B**, chạy:

```bash
kubectl rollout status deployment/watcher-demo \
  -n watch-lab --timeout=180s
kubectl get deployment watcher-demo -n watch-lab -o yaml
```

Nếu hai Pod đã Ready trước khi mở Terminal A, bạn có thể chưa thấy quá trình khởi tạo. Để tạo một vòng thay đổi có kiểm soát, chạy thêm trong Terminal B:

```bash
kubectl rollout restart deployment/watcher-demo -n watch-lab
kubectl rollout status deployment/watcher-demo \
  -n watch-lab --timeout=180s
```

Lệnh `rollout restart` thay đổi Pod template để controller thay Pod theo chiến lược rollout. Quan sát Terminal A: Pod cũ có thể `Terminating`, Pod mới xuất hiện, chạy readiness probe rồi được đưa vào tập Ready. Ngắt watch bằng **Ctrl+C** khi đã xem xong.

### Bước 3 — Dùng wait để chờ đúng điều kiện

Trong Terminal B, trước khi thử chờ theo selector, xác nhận Pod đã tồn tại:

```bash
kubectl get pods -n watch-lab -l app=watcher-demo

kubectl wait --for=condition=Ready pod \
  -n watch-lab -l app=watcher-demo --timeout=180s

kubectl wait --for=condition=Available deployment/watcher-demo \
  -n watch-lab --timeout=180s
```

So sánh ba kết quả:

- `wait Pod Ready` cho biết **những Pod được lựa chọn** đã đạt condition Ready trong quá trình chờ.
- `wait Deployment Available` xác nhận điều kiện `Available=True` của Deployment, **không** xác định revision mới nhất đã hoàn tất rollout.
- `rollout status` đánh giá **tiến độ triển khai revision** của Deployment.

Đừng kiểm tra duy nhất `status.phase=Running` và kết luận readiness thành công; readiness probe có thể lỗi dù container vẫn đang chạy.

### Bước 4 — Quan sát riêng điều kiện Ready

Lấy tên Pod:

```bash
kubectl get pods -n watch-lab -l app=watcher-demo
```

Thay `POD_NAME` bằng một tên thực tế trong kết quả:

```bash
kubectl get pod POD_NAME -n watch-lab \
  -o jsonpath='{range .status.conditions[*]}{.type}{": "}{.status}{" ("}{.reason}{")\n"}{end}'

kubectl describe pod POD_NAME -n watch-lab
kubectl get events -n watch-lab --sort-by=.metadata.creationTimestamp
```

Chú ý `PodScheduled`, `Initialized`, `ContainersReady` và `Ready`; nếu chưa Ready, hãy đọc `Events`, trạng thái container và readiness probe. `reason` không phải lúc nào cũng giải thích toàn bộ nguyên nhân, nhất là khi lỗi xảy ra ở tầng mạng/storage hoặc quyền truy cập.

### Bước 5 — Dọn tài nguyên lab

```bash
kubectl delete -n watch-lab -f watch-wait-demo.yaml
kubectl delete namespace watch-lab
```

Chỉ xóa namespace khi bạn **đã tạo riêng namespace này cho bài lab** và biết không có tài nguyên cần giữ. Xóa namespace có thể làm mất mọi tài nguyên namespaced bên trong; tuyệt đối không chạy lệnh xóa rộng trên namespace dùng chung.

## 8. Kịch bản theo dõi và chẩn đoán thực tế

### 8.1. Pod bị kẹt Pending trước khi có node

Chạy:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get events -n NAMESPACE --sort-by=.metadata.creationTimestamp
```

Nếu `spec.nodeName` chưa được gán, tìm sự kiện `FailedScheduling`: requests quá lớn, nodeSelector/affinity không khớp, taint không toleration, ràng buộc topology/volume hoặc không có node đủ điều kiện. `kubectl wait --for=condition=Ready` sẽ **không tự xử lý** các điều kiện đó.

Nếu đã có `spec.nodeName` nhưng Pod chưa Ready, xem kubelet, container image, volume, network sandbox, readiness probe và logs.

### 8.2. Pod Running nhưng Ready=False

`Running` không có nghĩa phục vụ được request. Ví dụ container nghe cổng 8080 nhưng readiness probe kiểm tra cổng 80, hoặc ứng dụng cần chờ kết nối database. Trong trường hợp này:

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs pod/POD_NAME -n NAMESPACE --all-containers=true --tail=100
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Kiểm tra `readinessProbe`, các cổng, đường dẫn HTTP, thời gian khởi động và điều kiện phụ thuộc. Không tăng vô hạn `timeout` của lệnh wait để che lỗi cấu hình.

### 8.3. Deployment Available nhưng rollout chưa xong

Đọc:

```bash
kubectl get deployment DEPLOYMENT_NAME -n NAMESPACE -o wide
kubectl describe deployment DEPLOYMENT_NAME -n NAMESPACE
kubectl rollout status deployment/DEPLOYMENT_NAME \
  -n NAMESPACE --timeout=180s
kubectl get replicasets -n NAMESPACE
```

So `updatedReplicas`, `readyReplicas`, `availableReplicas`, `observedGeneration` và Deployment conditions. Kiểm tra sự kiện `ProgressDeadlineExceeded` hoặc các Pod mới chưa lên. Nếu lỗi image, readiness hoặc tài nguyên, giải quyết nguyên nhân gốc trước khi rollout lại.

### 8.4. Job chờ hoàn thành

`kubectl wait --for=condition=Complete` chỉ phù hợp cho Job có thể thành công; với workload lỗi hoặc chạy dài, chờ có thể hết thời gian.

```bash
kubectl wait --for=condition=Complete job/report-once \
  -n NAMESPACE --timeout=300s
kubectl describe job report-once -n NAMESPACE
kubectl get pods -n NAMESPACE -l job-name=report-once
```

Nếu Job đã `Failed=True` hoặc Pod liên tục thất bại, đọc nguyên nhân như `backoffLimit`, lỗi image, exit code, quota hoặc active deadline. Trường hợp Job thành công và có chính sách TTL dọn tài nguyên, Job có thể đã bị xóa trước khi lệnh `wait` được chạy; hãy thiết kế pipeline sao cho thời điểm quan sát phù hợp.

### 8.5. Node Ready không đồng nghĩa mọi workload khỏe

`kubectl wait --for=condition=Ready node/NODE_NAME --timeout=120s` chỉ chứng minh condition `Ready=True` của node đã đạt tại thời điểm chờ. Pod trên node vẫn có thể không Ready do lỗi image, mount volume hoặc readiness probe, và node có thể không còn tài nguyên để nhận Pod mới. Cần theo dõi thêm `kubectl describe node`, Pod conditions, CPU/memory/disk pressure và các sự kiện liên quan.

## 9. Bảng tra cứu: chọn đúng lệnh cho mục tiêu

| Bạn muốn biết… | Lệnh thích hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Pod đang ở đâu, đã Running chưa? | `kubectl get pods -o wide` | Snapshot; `Running` không đảm bảo `Ready` |
| Pod thay đổi ra sao trong lúc khởi tạo? | `kubectl get pods -w` | Phụ thuộc kết nối watch và không lưu lịch sử đầy đủ |
| Một Pod cụ thể đã Ready? | `kubectl wait --for=condition=Ready pod/NAME` | Chỉ kiểm tra condition tại thời điểm đạt; Pod phải được tìm thấy |
| Mọi Pod hiện có khớp label đã Ready? | `kubectl wait --for=condition=Ready pods -l app=...` | Tập Pod được lựa chọn có thể khác tập Pod của rollout về sau |
| Deployment đủ capacity available? | `kubectl wait --for=condition=Available deploy/NAME` | Không chứng minh revision mới nhất đã xong |
| Rollout Deployment đã hoàn tất? | `kubectl rollout status deploy/NAME` | Vẫn cần test ứng dụng/đường mạng thực tế |
| Một Job đã hoàn thành? | `kubectl wait --for=condition=Complete job/NAME` | Cần xem lỗi Job và timeout nếu không đạt |
| Một PVC đã Bound? | `kubectl wait --for=jsonpath='{.status.phase}'=Bound pvc/NAME` | `Bound` là phase, không phải condition chung |
| Tài nguyên đã bị xóa? | `kubectl wait --for=delete TYPE/NAME` | Chỉ xác nhận vắng mặt trong API ở thời điểm đó |
| Vì sao chưa Ready? | `kubectl describe`, `get -o yaml`, `logs`, `events` | Cần đối chiếu cả controller và đối tượng con |

## 10. Nguyên tắc vận hành an toàn

1. **Chọn context/namespace rõ ràng.** Kiểm tra `kubectl config current-context` và truyền `-n` trong các lệnh tác động đến workload. Thử lệnh trên cluster lab trước khi đưa vào pipeline production.
2. **Dùng timeout hữu hạn và bắt exit code.** Thất bại của `wait` hay `rollout status` phải dừng bước triển khai tiếp theo và thu thập dữ liệu chẩn đoán thích hợp.
3. **Chờ điều kiện khớp với mục tiêu nghiệp vụ.** Pod Ready, Deployment Available, rollout complete, Job Complete và PVC Bound là các mục tiêu khác nhau.
4. **Không thay watch bằng polling dày đặc.** Polling quá thường xuyên có thể tăng tải API server. Watch giúp nhận cập nhật hiệu quả hơn nhưng vẫn phải xử lý mất kết nối, timeout và tính không bền vững của stream.
5. **Không coi trạng thái xanh là kiểm thử end-to-end.** Dù Pod Ready hoặc Deployment rollout thành công, vẫn cần smoke test Service/DNS/network/database và giám sát error rate, latency, SLO.
6. **Đọc Events cùng conditions.** Condition cho biết *điều gì đang đúng/sai*; `reason`/`message`, Events, log và metrics giúp tìm *vì sao*.
7. **Tôn trọng RBAC và bí mật kubeconfig.** Cấp đúng các quyền `get/list/watch`, tránh chia sẻ `admin.conf`/token và không ghi thông tin xác thực vào log pipeline.
8. **Nhận biết eventual consistency.** Trạng thái có thể thay đổi ngay sau khi lệnh hoàn tất; script nên thiết kế idempotent, kiểm tra điều kiện tiếp theo và có phương án phục hồi khi cluster biến động.

## 11. Câu hỏi tự kiểm tra

1. Vì sao `kubectl apply` trả thành công mà Pod vẫn `Pending` hoặc `ContainerCreating`?
2. Khác nhau giữa `kubectl get pods`, `kubectl get pods -w` và `kubectl wait --for=condition=Ready` là gì?
3. Một Pod có `phase=Running` nhưng `Ready=False` có nên được xem là đã sẵn sàng phục vụ traffic không?
4. Điều kiện `Available=True` của Deployment có luôn chứng minh revision mới đã rollout xong không? Nên dùng lệnh nào để xác nhận?
5. Vì sao `kubectl wait pod -l app=...` có thể lỗi ngay khi chưa có Pod hoặc thành công quá sớm khi rollout?
6. `kubectl get --watch-only` khác `--watch` ở điểm nào?
7. Khi `kubectl wait` timeout, cần đọc những nguồn nào để phân biệt thiếu node, kéo image lỗi và readiness probe lỗi?
8. Tại sao cần kiểm tra `metadata.generation` cùng `status.observedGeneration` khi diễn giải trạng thái Deployment mới cập nhật?

**Gợi ý:** (1) controller/scheduler/kubelet hoạt động bất đồng bộ; (2) lần lượt snapshot, luồng thay đổi và chờ predicate; (3) không; (4) không, ưu tiên `rollout status`; (5) selector dựa trên tập được tìm thấy lúc lệnh chạy và không mô tả toàn bộ rollout tương lai; (6) bỏ snapshot ban đầu; (7) `describe`, Events, `get -o yaml`, log và trạng thái controller/node; (8) status có thể vẫn ứng với spec cũ.

## Tổng kết

**`watch` quan sát diễn biến; `wait` xác nhận một điều kiện; `rollout status` chờ tiến trình triển khai của controller.** Ba cơ chế bổ sung cho nhau khi vận hành Kubernetes theo mô hình trạng thái mong muốn. Điều quan trọng là không đồng nhất `Pod phase`, các điều kiện `status.conditions`, cột hiển thị `STATUS` và tiến độ rollout.

Trong triển khai thực tế, hãy xác định **tài nguyên nào**, **điều kiện nào** và **thời hạn nào** là tiêu chí thành công; sau đó dùng `kubectl` để quan sát, chờ và thu thập bằng chứng khi điều kiện không đạt. Kết hợp đúng kubeconfig/context, RBAC, timeout, Events và smoke test giúp tự động hóa triển khai, giám sát và khắc phục sự cố workload trên cluster một cách có kiểm soát.
