# Resource version, generation và xử lý cập nhật đồng thời trong Kubernetes

## 1. Vì sao cần phân biệt các phiên bản của một đối tượng?

Một Deployment có thể được nhiều tác nhân thao tác gần như cùng lúc: kỹ sư thay image bằng `kubectl`, hệ thống GitOps đồng bộ manifest, HPA điều chỉnh số replica, còn Deployment controller cập nhật trạng thái rollout. Nếu một tác nhân ghi đè dữ liệu vừa được tác nhân khác thay đổi, hệ thống sẽ có nguy cơ **mất cập nhật** (*lost update*).

Kubernetes giải quyết nhiều tình huống này bằng API theo mô hình **trạng thái mong muốn** và cơ chế **kiểm soát đồng thời lạc quan** (*optimistic concurrency control*). Trên các đối tượng API, ba khái niệm thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau:

- `metadata.resourceVersion`: dấu hiệu phiên bản của **đối tượng được lưu**, phục vụ phát hiện thay đổi, điều kiện ghi và theo dõi sự kiện.
- `metadata.generation`: thế hệ của **trạng thái mong muốn**, thường tăng khi phần `spec` thay đổi trên những loại đối tượng có hỗ trợ ngữ nghĩa này.
- `status.observedGeneration`: thế hệ mà **controller báo đã quan sát/xử lý**; vị trí trường cụ thể phụ thuộc loại resource/controller và không phải loại nào cũng có.

Sau bài này, bạn sẽ giải thích được ý nghĩa của các trường trên, chủ động tái hiện lỗi cập nhật đồng thời `409 Conflict`, chọn cách sửa ít rủi ro, đọc trạng thái controller và hiểu chu trình `list → watch → relist`.

Bối cảnh sử dụng xuyên suốt là module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: triển khai, cập nhật, giám sát và khắc phục sự cố workload theo trạng thái mong muốn, kết hợp kiến thức về Pod, Deployment, Service, networking, storage, scheduling, RBAC và autoscaling.

## 2. Đọc một đối tượng qua Kubernetes API

Một resource Kubernetes thường gồm thông tin nhận dạng (`apiVersion`, `kind`), siêu dữ liệu (`metadata`), cấu hình mong muốn (`spec`) và trạng thái quan sát được (`status`) nếu loại đối tượng có các trường đó.

Ví dụ dưới đây chỉ **minh họa các trường trong phản hồi API** của Deployment; không dùng nguyên mẫu này làm manifest tạo đối tượng vì `resourceVersion`, `generation` và `status` đều do hệ thống quản lý.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rv-lab
  resourceVersion: "rv-B"  # Chuỗi tượng trưng, KHÔNG phải giá trị hợp lệ để gửi lên API
  generation: 4
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
status:
  observedGeneration: 3
  availableReplicas: 2
```

Trong tình huống minh họa, `spec.replicas: 3` là yêu cầu mong muốn, trong khi `status.availableReplicas: 2` là trạng thái controller quan sát được. `generation: 4` so với `observedGeneration: 3` gợi ý controller chưa báo quan sát đến thế hệ mới nhất. Khi hai giá trị bằng nhau, controller đã ghi nhận thế hệ đó; **không thể chỉ dựa vào sự bằng nhau để kết luận Deployment đã sẵn sàng**.

> Các trường trên được API server và controller quản lý với quy tắc khác nhau. Không tự đặt `resourceVersion` hay `generation` trong manifest GitOps và không coi `status` là nơi khai báo trạng thái mong muốn của workload.

## 3. `metadata.resourceVersion`: phiên bản đối tượng và điều kiện ghi

### 3.1. Resource version có ý nghĩa gì?

API server gán `resourceVersion` dưới dạng **chuỗi không trong suốt** (*opaque string*) cho resource có hỗ trợ phiên bản. Khi đối tượng được ghi thay đổi, giá trị phiên bản có thể đổi. Đây không phải số phiên bản kiểu `1.2.3`, đồng hồ thời gian hay số lần thay đổi `spec`.

Nguyên tắc sử dụng an toàn:

1. **Giữ nguyên chuỗi**, không ép sang số nguyên và không giả định rằng giá trị của hai đối tượng khác nhau có thể so sánh lớn/nhỏ.
2. Với một thao tác cập nhật toàn bộ đối tượng bằng `PUT`, sử dụng resourceVersion đã đọc làm điều kiện trước khi ghi. Nếu bản lưu hiện tại đã khác, API server có thể trả `409 Conflict`.
3. Với theo dõi thay đổi, dùng resourceVersion của kết quả `LIST` để yêu cầu `WATCH` các sự kiện tiếp sau; không tự tạo hoặc tăng giá trị.
4. Đừng coi một resourceVersion cao hơn là bằng chứng rollout đã hoàn tất: controller có thể đang ghi thay đổi về `status` trong khi Pod vẫn chưa Ready.

Một thay đổi trên `metadata.annotations` hoặc `status` có thể tạo resourceVersion mới **mà không tạo thế hệ spec mới**. Mặt khác, thay đổi Pod không tự động nghĩa là Deployment đã thay đổi resourceVersion; mỗi đối tượng có phiên bản riêng.

### 3.2. GET, PATCH và PUT khác nhau thế nào trong tranh chấp?

| Kiểu thao tác | Ý nghĩa | Điều cần cảnh giác |
| --- | --- | --- |
| `GET` | Đọc snapshot của đối tượng và `resourceVersion` hiện tại | Snapshot có thể cũ ngay sau khi nhận |
| `PUT`, ví dụ `kubectl replace` | Gửi **toàn bộ** đối tượng đã sửa, kèm resourceVersion kỳ vọng | Có thể bị `409` nếu bất kỳ bên nào đã cập nhật bản lưu |
| `PATCH` | Chỉ gửi phần cần đổi; có JSON Patch, JSON Merge Patch và Strategic Merge Patch tùy loại API | Không phải mọi patch đều tự kiểm tra phiên bản cũ; có thể ghi đè một trường chung nếu thiếu điều kiện |
| Server-Side Apply | Khai báo những trường tác nhân muốn quản lý; API server theo dõi **quyền sở hữu trường** trong `managedFields` | Có thể báo xung đột quyền sở hữu field; nguyên nhân khác với PUT có resourceVersion cũ |
| `WATCH` | Nhận chuỗi sự kiện thay đổi đối tượng | Cần xử lý ngắt kết nối, phiên bản quá cũ (`410 Gone`) và đồng bộ lại |

**Ví dụ mất cập nhật:** A đọc `replicas: 2`; B tăng lên 4; A gửi bản sao cũ chứa `replicas: 2` kèm một sửa đổi khác. Với cập nhật toàn bộ có điều kiện resourceVersion, API từ chối bản cũ để A đọc lại. Nếu A dùng patch không điều kiện và trực tiếp sửa `replicas`, yêu cầu có thể ghi đè quyết định của B. Do đó **chọn thao tác API và đặt precondition phù hợp** quan trọng hơn việc chỉ biết tên trường resourceVersion.

### 3.3. Lỗi `409 Conflict` không luôn có cùng nguyên nhân

`409` có thể xuất hiện vì:

- **Stale resourceVersion:** một cập nhật yêu cầu khớp với bản đã đọc nhưng đối tượng đã được người/controller khác thay đổi.
- **Xung đột Server-Side Apply:** tác nhân muốn thay trường đang thuộc quyền quản lý của field manager khác. API server có thể từ chối dù client không gửi resourceVersion cũ.

Hướng xử lý khác nhau: với bản cũ, **GET lại và tính toán lại thay đổi**; với tranh chấp field ownership, xác định ai phải quản lý trường đó và điều chỉnh ranh giới quản lý.

## 4. `metadata.generation`: phiên bản của trạng thái mong muốn

### 4.1. Khi nào generation tăng?

`metadata.generation` là số nguyên do API server quản lý, thể hiện **thế hệ của cấu hình mong muốn** theo chiến lược của từng loại tài nguyên. Với Deployment, thay đổi `spec` (ví dụ số replica hoặc container image trong Pod template) thường làm generation tăng. Việc controller chỉ ghi `status` hoặc người dùng sửa annotation trên **metadata của Deployment** thường không làm tăng generation.

Phân biệt cụ thể:

| Thao tác với Deployment | `resourceVersion` | `generation` |
| --- | --- | --- |
| Tạo Deployment | Được API server gán | Có thế hệ ban đầu |
| Đổi `spec.replicas` từ 2 lên 3 | Thay đổi | Tăng |
| Đổi image trong `spec.template.spec.containers` | Thay đổi | Tăng |
| Chỉ sửa `metadata.annotations` của chính Deployment | Thay đổi | Thường giữ nguyên |
| Controller cập nhật `status` | Thay đổi | Thường giữ nguyên |
| Chỉ Pod liên quan có sự kiện mới, Deployment chưa được ghi lại | Không nhất thiết đổi | Không nhất thiết đổi |

Chú ý khác biệt giữa annotation trên `metadata.annotations` của Deployment và annotation trong `spec.template.metadata.annotations`: trường thứ hai thuộc **Pod template trong spec**, nên một thay đổi ở đó sẽ thay generation và có thể kích hoạt rollout mới.

**Phạm vi áp dụng:** Đừng lấy hành vi của Deployment làm luật bất biến cho mọi loại object hoặc CRD. Mỗi API resource có chiến lược cập nhật riêng. Với custom resource, hãy xem schema, tài liệu controller và vị trí `observedGeneration` của chính loại đó.

### 4.2. Generation không phải revision rollout

Deployment thường có thêm annotation `deployment.kubernetes.io/revision` do Deployment controller sử dụng để theo dõi các phiên bản **Pod template/ReplicaSet** trong lịch sử rollout.

- `generation` mô tả thế hệ cấu hình mong muốn của **Deployment**; đổi `replicas` có thể tăng generation mà không tạo ReplicaSet mới.
- `deployment.kubernetes.io/revision` chủ yếu gắn với lịch sử **rollout của Pod template**.
- `resourceVersion` mô tả phiên bản ghi của **đối tượng API**, kể cả khi status thay đổi.

Vì vậy không lấy một trong ba trường thay thế trường còn lại trong dashboard hay script cập nhật.

## 5. `observedGeneration`: controller đã thấy cấu hình mới chưa?

Deployment controller đọc `spec` qua API, điều phối ReplicaSet/Pod và cập nhật `status`. Trường `status.observedGeneration` phản ánh thế hệ Deployment mà controller **đã quan sát/xử lý đủ để báo trạng thái**, không phải lời cam kết tất cả replica đã Ready.

Mô hình trạng thái điển hình:

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant A as API server
    participant C as Deployment controller
    participant N as Scheduler và kubelet
    U->>A: PATCH spec.replicas = 3
    A-->>U: resourceVersion mới; generation = 5
    C->>A: GET/WATCH Deployment thế hệ 5
    C->>N: Đảm bảo số replica mong muốn
    C->>A: Cập nhật status.observedGeneration = 5
    N-->>C: Trạng thái Pod/ReplicaSet thay đổi
    C->>A: Cập nhật availableReplicas, conditions
    A-->>U: GET status mới nhất
```

Các bước diễn ra **bất đồng bộ**; thứ tự cập nhật từng trường `status` có thể khác sơ đồ minh họa. Đừng dựa vào sơ đồ để suy đoán thời điểm readiness.

| Quan sát | Diễn giải và bước tiếp theo |
| --- | --- |
| `observedGeneration < generation` | Controller chưa báo quan sát đến thế hệ mong muốn mới nhất; xem controller/rollout, tiếp tục chờ trong giới hạn hợp lý |
| `observedGeneration = generation`, `availableReplicas` chưa đạt | Controller đã thấy cấu hình mới nhưng ứng dụng chưa đủ sẵn sàng; kiểm tra Pod, readiness probe, image pull, scheduling |
| `observedGeneration = generation`, số replica sẵn sàng đạt | Tín hiệu tích cực; vẫn phải xác minh điều kiện rollout/availability phù hợp yêu cầu hệ thống |
| Không có trường `observedGeneration` | Có thể API/controller đó không xuất bản trường này; không tự kết luận controller lỗi |

Với Deployment, dùng thêm:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab rollout status deployment/web --timeout=180s
kubectl -n rv-lab describe deployment web
```

Xem `status.conditions` (ví dụ `Available`, `Progressing`), `updatedReplicas`, `readyReplicas`, `availableReplicas` và sự kiện. Với rollout thực tế, quyết định “thành công” phải dựa trên điều kiện hoàn thành và sức khỏe ứng dụng, không chỉ so sánh số generation.

> Với custom controller, tên/vị trí trường có thể khác, chẳng hạn `status.conditions[*].observedGeneration`. Nếu tự viết controller, hãy công bố rõ generation nào đã được reconcile và cập nhật status qua subresource tương ứng.

## 6. Thực hành: tái hiện cập nhật đồng thời trên cluster thử nghiệm

Bài lab dùng Deployment nhỏ trong một namespace riêng. Bạn cần có cluster Kubernetes phục vụ học tập, `kubectl` truy cập được và quyền tạo Deployment/namespace. **Kiểm tra context trước khi chạy**; không làm ví dụ gây xung đột này trên workload production.

### 6.1. Khởi tạo Deployment

```bash
kubectl config current-context
kubectl cluster-info

kubectl create namespace rv-lab
kubectl -n rv-lab create deployment web --image=nginx:stable-alpine
kubectl -n rv-lab rollout status deployment/web --timeout=180s
kubectl -n rv-lab get deployment web -o yaml
```

Nếu namespace `rv-lab` đã tồn tại từ một lần thực hành trước, xác nhận tài nguyên thuộc bài lab trước khi dùng lại hoặc chọn namespace khác. Tài liệu giả định namespace vừa tạo.

Ghi nhận ba trường từ kết quả YAML:

- `metadata.resourceVersion`: chuỗi phiên bản hiện tại.
- `metadata.generation`: thế hệ mong muốn.
- `status.observedGeneration`: thế hệ controller đã quan sát; có thể cập nhật chậm hơn `generation`.

Có thể lấy riêng các trường để dễ so sánh, **không cần cài jq**:

```bash
kubectl -n rv-lab get deployment web -o jsonpath='{.metadata.resourceVersion}'
kubectl -n rv-lab get deployment web -o jsonpath='{.metadata.generation}'
kubectl -n rv-lab get deployment web -o jsonpath='{.status.observedGeneration}'
kubectl -n rv-lab get deployment web -o jsonpath='{.status.availableReplicas}'
```

Mỗi lệnh JSONPath có thể không tự thêm dòng mới; lệnh tiếp theo vẫn chạy độc lập. Nếu `observedGeneration` trống, hãy đọc lại sau khi controller reconcile.

### 6.2. Dùng hai tác nhân để tạo stale resourceVersion

Trong **Terminal A**, lưu một snapshot cũ của Deployment:

```bash
kubectl -n rv-lab get deployment web -o yaml > web-stale.yaml
```

Trong **Terminal B**, cập nhật ngay `spec.replicas` của cùng Deployment:

```bash
kubectl -n rv-lab scale deployment/web --replicas=2
kubectl -n rv-lab get deployment web -o yaml
```

Trở lại **Terminal A**, thử gửi nguyên snapshot đã lưu, vốn chứa resourceVersion trước cập nhật:

```bash
kubectl replace -f web-stale.yaml
```

Kết quả kỳ vọng: API **từ chối** thao tác `replace` với lỗi tương tự `Error from server (Conflict) ... the object has been modified` (HTTP `409`). Đó là hành vi bảo vệ có chủ đích: Terminal A không được tự ý ghi toàn bộ bản cũ đè lên cập nhật mới.

Có thể quan sát lại sau lỗi:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab get deployment web -o wide
```

Yêu cầu `replace` bị từ chối không xóa Deployment và không hoàn tác thao tác `scale` của Terminal B. Nếu một controller ghi status giữa các lệnh, resourceVersion có thể thay đổi thêm; điều này không ảnh hưởng ý nghĩa của ví dụ.

### 6.3. Khắc phục đúng cách sau xung đột

Giả sử ý định của người ở Terminal A là tăng replica từ giá trị hiện tại 2 lên 3. Trước hết đọc lại bản mới, xác nhận ý định nghiệp vụ và dùng một thao tác có điều kiện:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab scale deployment/web --current-replicas=2 --replicas=3
kubectl -n rv-lab rollout status deployment/web --timeout=180s
```

`--current-replicas=2` là **điều kiện kiểm tra**: nếu số replica mong muốn hiện tại không còn là 2, thao tác scale bị từ chối thay vì âm thầm ghi đè. Hãy đọc lại và quyết định cách xử lý nếu điều kiện không còn đúng; đừng cứ sửa thành giá trị lớn hơn để ép cho thành công.

Nếu ứng dụng chạy với HPA đang điều khiển trường replica, cần xem HPA và chính sách autoscaling trước khi scale thủ công. Trên hệ thống thật, một trường nên có chủ thể quyết định rõ ràng.

Đối với chương trình điều khiển cần sửa nhiều trường, quy trình khái quát là:

```text
Lặp với số lần giới hạn:
  1. GET bản hiện tại từ API.
  2. Tính lại thay đổi mong muốn trên bản vừa đọc.
  3. UPDATE kèm resourceVersion/precondition tương ứng.
  4. Nếu 409 do phiên bản cũ: backoff ngắn, quay lại bước 1.
  5. Nếu lỗi khác: ghi log và trả lỗi theo nguyên nhân.
Hết số lần retry: báo lỗi để con người/controller có thể điều tra.
```

**Không** giữ nguyên bản snapshot cũ rồi thử gửi lại nhiều lần; đó không phải là xử lý conflict. Khi dùng thư viện client Kubernetes, ưu tiên helper hỗ trợ `RetryOnConflict` cùng logic **refetch + recompute** rõ ràng.

### 6.4. So sánh resourceVersion và generation sau sửa metadata

Đọc lại hai giá trị `resourceVersion` và `generation` trước khi chạy:

```bash
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab annotate deployment web training.kubernetes.io/note=metadata-only --overwrite
kubectl -n rv-lab get deployment web -o yaml
```

Quan sát kỳ vọng đối với Deployment: `resourceVersion` đổi khi annotation trên metadata được ghi, trong khi `generation` thường giữ nguyên do `spec` không thay đổi. `status.observedGeneration` cũng không có lý do phải tăng chỉ vì sửa annotation này.

Đổi tiếp một giá trị thực của `spec` để so sánh. Sau bước 6.3, số replica mong muốn là 3; hãy giảm về 1 để quan sát sự tăng generation:

```bash
kubectl -n rv-lab scale deployment/web --current-replicas=3 --replicas=1
kubectl -n rv-lab get deployment web -o yaml
kubectl -n rv-lab rollout status deployment/web --timeout=180s
```

Sau cập nhật `spec.replicas` từ 3 về 1, generation của Deployment tăng khi API chấp nhận thay đổi. ResourceVersion có thể thay đổi **nhiều lần** do controller tiếp tục cập nhật status cho cùng generation đó.

### 6.5. Dọn dẹp

Khi đã kiểm tra xong và context vẫn trỏ đúng cluster thực hành:

```bash
kubectl config current-context
kubectl delete namespace rv-lab
```

Tệp `web-stale.yaml` trên máy phát triển chỉ là snapshot thử nghiệm; có thể xóa **riêng tệp đó** khi không còn cần. Đừng đưa snapshot chứa `resourceVersion` cũ vào repository GitOps để áp dụng cho môi trường khác.

## 7. PATCH có điều kiện và Server-Side Apply

### 7.1. JSON Patch có thao tác `test`

Khi chỉ cần sửa vài trường, `PATCH` có thể phù hợp hơn thay toàn bộ đối tượng. Tuy nhiên, một patch không kiểm tra trạng thái cũ vẫn có thể đụng với thao tác của người khác.

JSON Patch hỗ trợ phép kiểm tra giá trị:

```json
[
  {"op": "test", "path": "/spec/replicas", "value": 2},
  {"op": "replace", "path": "/spec/replicas", "value": 3}
]
```

API chỉ áp dụng thay đổi nếu phép `test` đạt. Nếu số replica đã khác 2, patch bị từ chối và bạn phải xem xét lại ý định. Đây là ví dụ về điều kiện trên **field nghiệp vụ**; bạn cũng có thể dùng phép `test` với `/metadata/resourceVersion` để ràng buộc theo snapshot cụ thể, nhưng phải lấy chính xác giá trị vừa đọc.

Trong CLI, cú pháp mẫu cho terminal hỗ trợ dấu nháy đơn (Bash/PowerShell):

```bash
kubectl -n rv-lab patch deployment web --type=json -p='[{"op":"test","path":"/spec/replicas","value":2},{"op":"replace","path":"/spec/replicas","value":3}]'
```

Đoạn lệnh này **chỉ chạy khi namespace/Deployment còn tồn tại và đang có `replicas: 2`**; nếu đã thực hiện bước 6.5 thì cần tạo lại lab trước. Trên Windows `cmd.exe`, quy tắc quote khác; nên dùng một tệp patch thay vì sao chép nguyên chuỗi có nháy đơn.

Không áp đặt rằng thất bại của phép `test` luôn phải trả cùng một mã HTTP cụ thể; hãy đọc thông báo trả về và trạng thái hiện tại.

### 7.2. Server-Side Apply bảo vệ quyền sở hữu trường

Server-Side Apply (SSA) cho phép tác nhân quản lý một tập hợp trường; API server ghi thông tin này vào `metadata.managedFields`. Ví dụ: hệ thống GitOps quản lý image và cấu hình Pod template; một tác nhân khác muốn thay đúng trường do GitOps quản lý có thể gặp xung đột ownership.

```bash
kubectl -n rv-lab get deployment web -o yaml --show-managed-fields
```

Đọc `managedFields` để hiểu ai đã ghi trường nào. Khi áp dụng manifest qua SSA, quy ước rõ field manager của từng tác nhân:

```bash
kubectl apply --server-side --field-manager=training-gitops -f deployment.yaml
```

`deployment.yaml` là manifest khai báo thực sự của bạn, không phải snapshot `web-stale.yaml` chứa version/status của API. Ví dụ áp dụng trên chỉ là cú pháp minh họa; tệp đó phải tồn tại, hợp lệ và mô tả đúng namespace/Deployment được quyền quản lý.

Không sử dụng `--force-conflicts` như cách “sửa” mặc định. Tùy chọn này có thể chiếm quyền quản lý trường của tác nhân khác và tạo vòng ghi đè liên tục với GitOps/controller. Trước tiên xác định ai là chủ sở hữu mong muốn của trường, rồi điều chỉnh manifest hoặc phân chia trách nhiệm.

### 7.3. Vì sao status cần subresource riêng?

Nhiều resource, bao gồm Deployment, có subresource `/status`. Controller cập nhật trạng thái quan sát qua endpoint riêng, tách khỏi thay đổi cấu hình mong muốn. Với loại resource hỗ trợ `/status`:

- Ghi lên đối tượng chính để thay `spec` không có nghĩa là client được tự đặt `status`.
- Update/Patch `/status` không nên thay `spec`; các quy tắc thực thi do API resource xác định.
- RBAC có thể cấp quyền riêng cho `deployments` và `deployments/status`.

Kiểm tra quyền của tài khoản hiện tại khi cần:

```bash
kubectl auth can-i update deployments -n rv-lab
kubectl auth can-i update deployments/status -n rv-lab
```

Điều này quan trọng khi viết Kubernetes Operator: controller phản ánh trạng thái qua status, trong khi người dùng/GitOps diễn đạt mong muốn qua spec. Tách hai luồng giảm tranh chấp không cần thiết, nhưng **resourceVersion của đối tượng vẫn có thể đổi** sau bản ghi status.

## 8. Dùng resourceVersion khi LIST và WATCH

ResourceVersion còn phục vụ một bài toán khác: theo dõi thay đổi của nhiều đối tượng mà không phải GET liên tục.

Một client/controller thường:

1. Thực hiện `LIST` một tập hợp resource và nhận cả các item **lẫn** `metadata.resourceVersion` của **List**.
2. Tạo trạng thái cục bộ ban đầu từ danh sách vừa nhận.
3. Mở `WATCH` bắt đầu từ resourceVersion của List để nhận các sự kiện `ADDED`, `MODIFIED`, `DELETED` (và các kiểu sự kiện khác theo API).
4. Khi kết nối watch bị ngắt, tiếp tục watch từ version đã theo dõi đúng cách; khi phiên bản quá cũ và API trả `410 Gone`, **LIST lại** để khôi phục snapshot trước khi WATCH tiếp.

Ví dụ HTTP minh họa với endpoint Deployment trong namespace:

```http
GET /apis/apps/v1/namespaces/rv-lab/deployments
# Đọc metadata.resourceVersion của LIST response, gọi là <LIST_RV>

GET /apis/apps/v1/namespaces/rv-lab/deployments?watch=1&resourceVersion=<LIST_RV>
# Nhận các sự kiện ADDED / MODIFIED / DELETED...
```

Đây là mô hình request để đọc hiểu API, không phải lệnh shell có thể chạy trực tiếp. Trong ứng dụng thực tế, dùng Kubernetes client/informer tương ứng với ngôn ngữ triển khai; chúng quản lý cache, watch, relist và retry phức tạp hơn ví dụ.

Một cách quan sát nhanh từ CLI:

```bash
kubectl -n rv-lab get deployments --watch
```

Mở lệnh này trong terminal riêng, rồi từ terminal khác thực hiện thay đổi với Deployment để thấy output cập nhật (nếu có quyền và namespace chưa bị xóa).

### 8.1. Phân biệt resourceVersion của List và của một item

Trong kết quả LIST:

- `list.metadata.resourceVersion` giúp client xác định điểm đồng bộ cho **cả bộ danh sách**, phù hợp để khởi tạo watch tiếp nối.
- `items[i].metadata.resourceVersion` mô tả phiên bản của **mỗi item** và có thể khác nhau.

Không tự lấy resourceVersion của item “cuối danh sách” để thay thế list resourceVersion; thứ tự hiển thị item không phải thứ tự commit của mọi thay đổi.

### 8.2. `410 Gone` khác `409 Conflict`

| HTTP status | Thường gặp khi | Cách khắc phục |
| --- | --- | --- |
| `409 Conflict` | UPDATE có version cũ hoặc SSA xung đột ownership | GET lại, tính lại thay đổi; hoặc xử lý ownership |
| `410 Gone` | WATCH yêu cầu resourceVersion quá cũ, không còn trong lịch sử có thể phục vụ | LIST mới để đồng bộ cache, sau đó WATCH từ list resourceVersion mới |
| `403 Forbidden` | ServiceAccount/User không đủ quyền trên resource hoặc subresource | Xem RBAC, xác nhận quyền cần thiết; không giải quyết bằng retry liên tục |
| `429 Too Many Requests` | API server đang giới hạn tốc độ | Backoff/retry có kiểm soát và tôn trọng `Retry-After` khi có |

Sự kiện watch có thể có `BOOKMARK` hỗ trợ tiến trình theo dõi; thời điểm nhận bookmark không được đảm bảo. Dù có bookmark, client vẫn cần logic phục hồi khi watch ngắt hoặc bị hết hạn. Cache không được coi là trạng thái mới nhất tại mọi thời điểm; quyết định cần điều kiện mạnh phải dùng API cập nhật có precondition.

## 9. Vận hành an toàn khi nhiều controller cùng cập nhật

Một hệ thống Kubernetes thực tế có nhiều vòng reconcile chạy bất đồng bộ. HPA, GitOps, admission webhook và operator có thể tương tác với cùng resource; mục tiêu là tránh nhiều tác nhân tranh một trường và khiến trạng thái dao động.

| Tình huống | Cách phát hiện | Hướng xử lý |
| --- | --- | --- |
| Job cập nhật toàn bộ Deployment bằng YAML đọc trước đó | `409 Conflict` khi `replace` hoặc client update | GET lại, tính lại thay đổi, gửi bản mới kèm precondition |
| GitOps liên tục đưa image về giá trị cũ | Lịch sử sự kiện, GitOps sync và `managedFields` | Xác định source of truth; thay đổi manifest gốc hoặc bàn giao quyền field rõ ràng |
| HPA và thao tác scale thủ công kéo replicas qua lại | `kubectl get hpa`, `kubectl describe hpa` và lịch sử replica | Xem cấu hình HPA; tránh quản lý thủ công lâu dài cùng một field |
| `generation` mới nhưng `observedGeneration` chưa theo kịp | `get deployment -o yaml`, controller logs/events | Xem tiến trình reconcile, tình trạng controller và lỗi API; cho phép độ trễ ngắn |
| `observedGeneration` đã theo kịp nhưng Pod chưa Ready | `rollout status`, `describe pod`, `get events` | Chẩn đoán scheduling, image pull, probe, mạng/volume; generation bằng nhau không chứng minh readiness |
| Client watch dừng cập nhật | Log `watch`, `410 Gone`, timeout kết nối | Relist và mở lại watch từ list RV; giám sát vòng đời cache |
| Controller retry xung đột vô hạn | Tần suất `409`, log reconcile và độ trễ | Retry có giới hạn/backoff; xác định field ownership, tránh vòng tranh chấp |
| Controller không sửa được `status` | `403 Forbidden`, RBAC rule | Cấp quyền đúng subresource nếu được phê duyệt; không thay bằng ghi spec |

**Nguyên tắc triển khai controller có tính an toàn:**

- Viết reconcile **idempotent**: chạy lại cùng một mục tiêu không tạo thêm thay đổi không cần thiết.
- Bắt đầu từ nguồn sự thật mới nhất, áp dụng thay đổi nhỏ có ý nghĩa; không giữ lâu bản object cũ.
- Khi gặp conflict phiên bản, GET lại và tái tính toán ý định. Đặt giới hạn retry và backoff để không gây áp lực lên API server.
- Theo dõi sự hội tụ bằng `generation`, `observedGeneration`, status conditions, Pod health và sự kiện; mỗi chỉ báo phục vụ một câu hỏi khác nhau.
- Chia trách nhiệm rõ: người dùng/GitOps quản lý spec khai báo, controller báo status; HPA hoặc tác nhân autoscaler cần có quyền điều khiển replica theo thiết kế.
- Không log toàn bộ object nhạy cảm, Secret hoặc token chỉ để truy tìm version; khi điều tra, ưu tiên name, namespace, generation, resourceVersion, loại lỗi và thông tin field cần thiết.

## 10. Bài tập kiểm tra hiểu biết

### Bài 1 — Diễn giải chuỗi cập nhật

Giả sử một Deployment trải qua các thời điểm sau (**các mã RV là nhãn tượng trưng, không có thứ tự số học**):

| Thời điểm | Hành động | `resourceVersion` | `generation` | `observedGeneration` |
| --- | --- | --- | --- | --- |
| T0 | Deployment ổn định với hai replica | `rv-A` | 7 | 7 |
| T1 | Người dùng đổi `spec.replicas` thành ba | `rv-B` | 8 | 7 |
| T2 | Controller ghi nhận generation 8 vào status | `rv-C` | 8 | 8 |
| T3 | Người dùng thêm annotation vào metadata của Deployment | `rv-D` | 8 | 8 |

Hãy trả lời: T1 có chứng minh đã có ba Pod Ready chưa? Vì sao T2 có thể đổi resourceVersion mà generation vẫn là 8? T3 có tạo rollout Pod template mới không?

**Gợi ý:** T1 mới phản ánh mong muốn; T2 là ghi status, không phải ghi spec; T3 chỉ sửa metadata của Deployment.

### Bài 2 — Chọn thao tác cập nhật

Hai operator cùng thay `spec.replicas`. A đọc giá trị 2, B đổi thành 4, A muốn đổi thành 3. Hãy so sánh:

- A dùng `kubectl replace` với resourceVersion đã đọc.
- A dùng một patch không điều kiện, gán `replicas: 3`.
- A dùng `kubectl scale --current-replicas=2 --replicas=3`.

Trường hợp nào bị từ chối khi giá trị đã là 4? Trường hợp nào có thể ghi đè quyết định của B? Khi bị từ chối, A cần đọc lại và thống nhất ý định vận hành ra sao?

### Bài 3 — Thiết kế vòng đồng bộ cache

Viết pseudocode client theo dõi Deployment trong namespace: `LIST`, lưu `list.metadata.resourceVersion`, mở `WATCH`, xử lý cập nhật, và phục hồi khi nhận `410 Gone`. Giải thích vì sao không thể chỉ lấy `resourceVersion` của item cuối danh sách làm điểm bắt đầu watch.

### Bài 4 — Giám sát Deployment rollout

Sau cập nhật image, API cho thấy `generation=12`, `observedGeneration=12` nhưng `availableReplicas=0`. Hãy nêu tối thiểu ba giả thuyết hợp lý và các lệnh chứng minh/bác bỏ chúng trước khi tuyên bố rollout thành công.

## 11. Ghi nhớ trọng tâm

- **`resourceVersion`** trả lời “bản đối tượng này đã thay đổi chưa?” và giúp kiểm soát ghi đồng thời hoặc tiếp nối watch.
- **`generation`** trả lời “thế hệ cấu hình mong muốn đang là bao nhiêu?” đối với loại đối tượng có ngữ nghĩa generation tương ứng.
- **`observedGeneration`** trả lời “controller đã báo quan sát đến thế hệ nào?”, nhưng **không thay cho kiểm tra trạng thái Ready/Available**.
- **`409 Conflict`** khi cập nhật là tín hiệu cần xử lý tranh chấp: refetch, tái tính thay đổi hoặc xác định field ownership.
- **`410 Gone`** trong watch là tín hiệu dữ liệu theo dõi quá cũ: relist và watch lại.
- Với hệ thống vận hành an toàn, hãy kết hợp cấu hình khai báo, precondition thích hợp, retry có giới hạn, quyền RBAC đúng mục đích và quan sát điều kiện hội tụ của workload.

### Tài liệu tham khảo

- [Kubernetes: API Concepts — Resource Versions](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions)
- [Kubernetes: API Concepts — Efficient Detection of Changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes)
- [Kubernetes: Objects — Understanding Kubernetes Objects](https://kubernetes.io/docs/concepts/overview/working-with-objects/)
- [Kubernetes: Deployment Status](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#deployment-status)
- [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [kubectl scale reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_scale/)
