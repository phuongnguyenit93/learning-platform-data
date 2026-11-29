# Taints và tolerations trong giữ riêng hoặc tránh một nhóm node

## 1. Bài toán: không phải Pod nào cũng nên chạy trên mọi node

Giả sử một cluster có nhóm node thông thường cho web API và một nhóm node dành cho dịch vụ thanh toán. Đội vận hành muốn **ngăn Pod thông thường được lập lịch lên nhóm thanh toán**, nhưng vẫn cho phép những Pod đã được phê duyệt sử dụng nhóm node đó. Một trường hợp khác là các node GPU rất đắt tiền: scheduler không nên đặt workload không cần GPU vào đó khi có lựa chọn khác.

Kubernetes dùng hai cơ chế phối hợp:

- **Taint** là một dấu hiệu đặt trên **Node**, có tác dụng **đẩy lùi** các Pod không đáp ứng điều kiện.
- **Toleration** là khai báo trong **Pod spec**, cho biết Pod **chịu được** một taint phù hợp; nó **không tự kéo Pod đến node** đó.

Muốn một Pod được **hướng đến đúng nhóm node**, thường cần thêm `nodeSelector` hoặc `nodeAffinity`. Bộ ba **taint + toleration + node affinity** là cơ sở để dành node theo mục đích sử dụng, nhưng không phải cơ chế cách ly bảo mật tuyệt đối.

Bài thuộc chương **Lập lịch Pod** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nó kết nối scheduling với Pod, Deployment, node capacity, RBAC, autoscaling, networking và vận hành an toàn theo nguyên tắc trạng thái mong muốn.

Sau bài học, bạn sẽ có thể:

1. Giải thích khác nhau giữa taint, toleration và node affinity.
2. Phân biệt chính xác tác động của `NoSchedule`, `PreferNoSchedule` và `NoExecute`, kể cả trường hợp Pod đã chạy.
3. Viết YAML và các lệnh `kubectl taint` đúng cú pháp, hiểu `operator: Equal/Exists` và `tolerationSeconds`.
4. Thiết kế nhóm node riêng cho workload mà không vô tình mở rộng quyền scheduling hoặc ảnh hưởng node hệ thống.
5. Quan sát `Pending`/`FailedScheduling` và xử lý sự cố bằng Pod Events, taint, selector và tài nguyên node.
6. Thực hành với **một worker node dành riêng trong cluster lab**, một Pod bị chặn và một Pod được phép chạy, sau đó hoàn nguyên nhãn và taint.

## 2. Cơ chế scheduler: taint đẩy lùi, toleration cho phép, affinity hướng đến

Hãy hình dung hai node:

```text
worker-general
  labels:   pool=general
  taints:   không có taint riêng

worker-payments
  labels:   pool=payments
  taints:   dedicated=payments:NoSchedule
```

Và ba Pod:

| Pod | Toleration dành cho `dedicated=payments` | Chọn node `pool=payments`? | Kết quả mong đợi |
| --- | --- | --- | --- |
| `web-normal` | Không | Không | Bị chặn khỏi node payments khi taint là `NoSchedule`; có thể chạy trên general |
| `payments-tolerated` | Có | Không | **Có quyền xét** node payments, nhưng **vẫn có thể chạy trên node general** |
| `payments-pinned` | Có | Có, bằng node affinity/selector | Có thể được đặt trên node payments **nếu** đủ điều kiện khác |

Toleration **không phải** quyền truy cập tuyệt đối: scheduler còn xem requests CPU/memory, taint khác, node readiness, affinity/anti-affinity, storage topology, port, admission và nhiều điều kiện khác.

```mermaid
flowchart TD
    A["Pod chưa được gán node"] --> B["Scheduler xét node ứng viên"]
    B --> C{"Tất cả taint có hiệu lực mạnh đều được toleration?"}
    C -->|Không, có NoSchedule / NoExecute chưa chịu được| D["Loại node khỏi tập khả thi"]
    C -->|Có| E{"Selector/required affinity và điều kiện khác khớp?"}
    E -->|Không| D
    E -->|Có| F["Node khả thi"]
    F --> G["Ưu tiên theo score; PreferNoSchedule có thể làm giảm điểm"]
    G --> H["Gán Pod vào node được chọn"]
```

### Taints được đặt ở đâu?

Taint nằm trong trường `spec.taints` của **Node**:

```yaml
spec:
  taints:
    - key: dedicated
      value: payments
      effect: NoSchedule
```

Đoạn YAML này chỉ minh họa một phần Node spec, **không phải manifest Node hoàn chỉnh**. Taint có dạng lệnh `key=value:effect`, ví dụ:

```bash
kubectl --context LAB_CONTEXT taint nodes LAB_NODE dedicated=payments:NoSchedule
```

`LAB_CONTEXT` và `LAB_NODE` chỉ là placeholder. Không áp dụng ngay lên node thật; lab ở mục 8 có bước xác minh node và chọn **khóa taint riêng** để tránh tác động workload khác.

### Tolerations được đặt ở đâu?

Toleration nằm trong `spec.tolerations` của **Pod** hoặc `spec.template.spec.tolerations` của Deployment/StatefulSet/DaemonSet:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
```

Một taint và một toleration **khớp** khi key, value, effect và operator đáp ứng quy tắc Kubernetes. **Có toleration chưa có nghĩa chắc chắn được schedule**: nó chỉ loại bỏ rào cản do taint tương ứng.

## 3. Ba effect: `NoSchedule`, `PreferNoSchedule` và `NoExecute`

Effect quyết định scheduler/kubelet cần làm gì khi Pod **không toleration** một taint.

| Effect | Với Pod **chưa được gán node** | Với Pod **đang chạy trên node** | Mục đích thường gặp |
| --- | --- | --- | --- |
| `NoSchedule` | Không đặt Pod mới lên node | **Không tự đuổi** Pod đang chạy chỉ vì taint mới được thêm | Dành node cho workload có toleration |
| `PreferNoSchedule` | Scheduler **cố gắng tránh** node nhưng có thể vẫn chọn | Không tự đuổi Pod | Tránh một nhóm node theo ưu tiên mềm |
| `NoExecute` | Không cho đặt Pod mới nếu không toleration | Pod không toleration có thể bị **evict**; Pod có thời hạn toleration có thể bị evict khi hết thời hạn | Di chuyển Pod khỏi node không còn phù hợp |

### 3.1. `NoSchedule`: dành node cho Pod được cho phép

Ví dụ node có:

```text
dedicated=payments:NoSchedule
```

Một Pod không có toleration tương ứng sẽ bị loại khỏi tập node khả thi. Nếu đã được scheduler gán và đang chạy **trước khi taint được thêm**, `NoSchedule` không tự động khiến Pod đó rời node. Muốn dọn các Pod cũ, cần kế hoạch di chuyển/drain hoặc cơ chế khác có xét PodDisruptionBudget, controller và khả năng phục vụ; không dùng `NoExecute` tùy tiện để “đuổi nhanh”.

### 3.2. `PreferNoSchedule`: tránh node nhưng không cam kết tuyệt đối

Taint:

```text
expensive=true:PreferNoSchedule
```

giúp scheduler ưu tiên các node khác cho Pod không có toleration tương ứng. Nhưng nếu thiếu lựa chọn tốt, Pod vẫn **có thể** được đặt vào node đắt tiền. Vì vậy `PreferNoSchedule` phù hợp với **ưu tiên chi phí/hiệu năng mềm**, không phù hợp khi yêu cầu “không Pod nào ngoài nhóm X được dùng node này”.

Một Pod có toleration tương ứng không chịu tác động tránh node do taint đó, nhưng vẫn không tự được ưu tiên chạy tại node này.

### 3.3. `NoExecute`: tác động cả Pod đã chạy

`NoExecute` nghiêm ngặt hơn hai effect còn lại. Khi taint được thêm, các Pod không chịu được nó có thể bị evict. Với Pod có toleration phù hợp và `tolerationSeconds`, Kubernetes cho phép Pod tiếp tục ở lại **trong một thời hạn** kể từ lúc taint áp dụng; nếu taint còn tồn tại sau thời hạn, Pod có thể bị evict.

Ví dụ Pod chịu được một taint bảo trì trong tối đa 120 giây:

```yaml
tolerations:
  - key: maintenance.example.com/drain
    operator: Equal
    value: planned
    effect: NoExecute
    tolerationSeconds: 120
```

**Quan trọng:**

- `tolerationSeconds` chỉ có ý nghĩa với effect `NoExecute`.
- Không đặt `tolerationSeconds` trong toleration `NoExecute` nghĩa là Pod có thể chịu được taint đó **không giới hạn thời gian** cho đến khi có lý do khác khiến nó rời node.
- Gỡ taint trước khi hết thời hạn có thể giúp Pod tiếp tục chạy; lịch xử lý thực tế còn phụ thuộc controller và trạng thái node.
- Không thí nghiệm `NoExecute` trên node chia sẻ: nó có thể làm gián đoạn Pod đang phục vụ người dùng.

```mermaid
sequenceDiagram
    participant Op as Người vận hành
    participant Node as Node
    participant Ctrl as Controller xử lý taint eviction
    participant P1 as Pod không toleration
    participant P2 as Pod toleration 120s
    Op->>Node: Thêm maintenance=planned:NoExecute
    Node-->>Ctrl: Taint xuất hiện
    Ctrl->>P1: Yêu cầu evict theo cơ chế hiện hành
    Note over P2: Có thể ở lại trong thời hạn toleration
    Ctrl->>P2: Nếu taint còn sau 120s, có thể evict
```

Sơ đồ minh họa ngữ nghĩa, **không cam kết thời điểm eviction tuyệt đối** hay rằng PodDisruptionBudget ngăn được mọi tác động từ taint. Việc node đang mất liên lạc, controller không sẵn sàng hoặc cơ chế eviction ở phiên bản Kubernetes khác nhau có thể làm quá trình quan sát khác ví dụ.

## 4. Toleration đúng cú pháp: `Equal`, `Exists` và nhiều taint

### 4.1. `operator: Equal` để khớp giá trị cụ thể

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: payments
    effect: NoSchedule
```

Đây là cách phù hợp khi bạn muốn Pod chịu **chính xác một giá trị** đã được quy định cho nhóm node. `Equal` là operator mặc định khi không khai báo, nhưng ghi tường minh giúp review dễ hơn.

### 4.2. `operator: Exists` để chấp nhận mọi value của một key

```yaml
tolerations:
  - key: dedicated
    operator: Exists
    effect: NoSchedule
```

Ví dụ này chịu được **mọi value của key `dedicated`** với effect `NoSchedule`. Không cần khai báo `value` khi dùng Exists. Dùng khi tổ chức thực sự muốn cho phép tất cả value của key này; nếu chỉ được phép dùng `payments`, `Equal` hẹp hơn và nên được ưu tiên.

Các biến thể quá rộng rất dễ gây hiểu lầm:

```yaml
tolerations:
  - operator: Exists
```

Khi không chỉ định key và effect như trên, toleration có thể khớp với **mọi taint**. Điều đó làm mất nhiều rào cản scheduling có chủ đích (kể cả nhóm node nhạy cảm hoặc node đang có vấn đề). **Không dùng wildcard toleration như một cách sửa lỗi Pending chung chung.**

### 4.3. Effect và các taint cùng tồn tại

Nếu toleration không nêu `effect`, nó có thể khớp với các effect khác nhau của cùng key/value/operator. Đặt `effect` khi có mục đích cụ thể sẽ giảm phạm vi ngoài ý muốn.

Ví dụ node có **hai taint**:

```text
dedicated=payments:NoSchedule
security-zone=restricted:NoSchedule
```

Một Pod chỉ chịu `dedicated=payments:NoSchedule` vẫn **không được đặt** lên node nếu thiếu toleration cho `security-zone=restricted:NoSchedule`. Scheduler xem **tất cả taint chưa được toleration**, không dừng ở taint đầu tiên đã khớp.

Tương tự, Pod toleration `NoSchedule` không tự nhiên chịu `NoExecute` có cùng key/value. Nếu tổ chức yêu cầu cả hai, phải khai báo đúng effect hoặc chủ động để trống effect sau khi cân nhắc hậu quả.

### 4.4. Dùng tên key có phạm vi rõ ràng

Taint key có thể được định danh theo quy tắc qualified name, ví dụ `scheduling.example.com/dedicated`. Trong tổ chức thực tế, nên đặt key dựa trên **phạm vi quản lý được thống nhất** để tránh xung đột với nhãn/taint của thành phần khác. Không tự ý chỉnh các taint `node.kubernetes.io/*` được Kubernetes quản lý.

## 5. Thiết kế giữ riêng một nhóm node đúng cách

Chỉ đặt taint có thể **ngăn Pod thông thường**, nhưng chưa bảo đảm Pod được phê duyệt sẽ chạy **trên đúng nhóm dành riêng**. Một cấu hình chặt chẽ hơn kết hợp:

1. **Nhãn node**: xác định nhóm node mục tiêu, ví dụ `scheduling.example.com/pool: payments`.
2. **Taint `NoSchedule`**: ngăn Pod không được cấp toleration.
3. **Toleration trên workload**: cho phép Pod thanh toán vượt qua taint.
4. **`nodeSelector` hoặc required `nodeAffinity`**: hướng Pod thanh toán đến nhóm node đã dán nhãn.
5. **Quyền quản trị/admission**: kiểm soát ai có thể gắn nhãn/taint cho node và ai được thêm toleration vào Pod.

```mermaid
flowchart LR
    subgraph General["Node phổ thông"]
      G["worker-general"]
    end
    subgraph Dedicated["Nhóm node payments"]
      D["worker-payments
      label pool=payments
      taint dedicated=payments:NoSchedule"]
    end
    P1["Pod web thường
    không toleration"] --> G
    P2["Pod payments
    toleration + nodeSelector"] --> D
    P1 -. "NoSchedule chặn" .-> D
```

Một đoạn Pod spec cho nhóm payments:

```yaml
spec:
  nodeSelector:
    scheduling.example.com/pool: payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
```

**Toleration mở cửa, nodeSelector chỉ đường.** Nếu node payments thiếu CPU/memory, đang `NotReady` hoặc còn taint khác chưa chịu được, Pod vẫn có thể `Pending`. Không nên gỡ mọi taint chỉ để Pod được Running.

### 5.1. “Giữ riêng” khác “tránh”

| Mục tiêu | Thiết kế đề xuất | Độ mạnh |
| --- | --- | --- |
| Ngăn Pod thường lên nhóm node | Taint `NoSchedule` và **không** cấp toleration cho Pod thường | Ràng buộc cứng ở scheduling |
| Cho Pod chuyên dụng vào nhóm node | Toleration khớp taint | Chỉ **cho phép**, không bắt buộc chọn nhóm |
| Buộc Pod chuyên dụng vào nhóm node | Toleration + `nodeSelector` hoặc required affinity | Ràng buộc cứng để hướng node |
| Cố gắng tránh node đắt tiền | `PreferNoSchedule` không có toleration ở Pod thường | Ưu tiên mềm, không cam kết |
| Cố gắng ưu tiên nhóm node nhưng có thể fallback | Preferred node affinity cộng với policy taint phù hợp | Phụ thuộc các node nào thật sự khả thi |
| Loại bỏ Pod đã chạy khỏi node | `NoExecute` hoặc quy trình drain có kiểm soát | Có thể gián đoạn workload; phải lập kế hoạch |

### 5.2. `nodeAffinity` linh hoạt hơn `nodeSelector`

Khi có nhiều nhóm node và điều kiện, dùng required node affinity:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: scheduling.example.com/pool
              operator: In
              values:
                - payments
```

`requiredDuringSchedulingIgnoredDuringExecution` là ràng buộc cứng **lúc lập lịch**, nhưng không tự evict Pod đang chạy chỉ vì nhãn node thay đổi sau đó. Điều này khác `NoExecute`. Khi dùng preferred affinity, scheduler chỉ ưu tiên node khớp chứ không buộc phải chọn.

### 5.3. Không dùng taint như hàng rào bảo mật tuyệt đối

Một người có quyền tạo/sửa Pod có thể tự thêm toleration nếu admission không hạn chế; một người có quyền sửa Node có thể đổi nhãn/taint. Vì thế taint **là cơ chế scheduling**, không phải cơ chế bảo vệ dữ liệu hoặc chặn truy cập mạng.

Với môi trường đa nhóm hoặc nhạy cảm, cần thêm:

- RBAC/Admission để hạn chế quyền chỉnh Node, taint, label, Pod template và namespace.
- Các nhãn node đáng tin cậy, được quản trị thay vì do workload tự đặt.
- Pod Security Admission/RuntimeClass/securityContext để hạn chế host access và đặc quyền.
- NetworkPolicy, danh tính workload và cơ chế bảo vệ Secret/storage theo năng lực CNI/cluster.
- ResourceQuota, LimitRange và chính sách priority để tránh một nhóm tiêu thụ hết tài nguyên.

Không tuyên bố “node thanh toán đã được cách ly an toàn” chỉ vì có một taint và vài toleration.

## 6. Taints do Kubernetes tự quản lý và vòng đời node

Ngoài taint do người vận hành thêm, Kubernetes có thể quản lý taint biểu thị tình trạng node. Một số key thường gặp:

| Taint / tình trạng | Mục đích khái quát | Lưu ý |
| --- | --- | --- |
| `node.kubernetes.io/not-ready` | Node không ở trạng thái Ready | Pod có thể chịu `NoExecute` trong một thời gian mặc định tùy chính sách cluster |
| `node.kubernetes.io/unreachable` | Control plane mất liên lạc với node | Đừng nhầm với một lỗi liveness của ứng dụng |
| `node.kubernetes.io/memory-pressure` | Node chịu áp lực bộ nhớ | Xem requests, memory usage, eviction và node conditions |
| `node.kubernetes.io/disk-pressure` | Node thiếu không gian đĩa | Kiểm tra image, log, ephemeral storage, filesystem |
| `node.kubernetes.io/pid-pressure` | Node chịu áp lực PID | Kiểm tra process usage, giới hạn PID và tác vụ tạo tiến trình |
| `node.kubernetes.io/network-unavailable` | Network trên node chưa sẵn sàng | CNI/host networking có thể liên quan |
| `node.kubernetes.io/unschedulable` | Node được đánh dấu không nhận scheduling bình thường | Có tương tác với cordon/DaemonSet và các quy tắc hệ thống |

Không phải mọi node đều có đầy đủ các taint trên, và **effect thực tế phải đọc từ `spec.taints`**. Các hệ thống có thể dùng taint chuyên biệt để bảo vệ control-plane hoặc node pool. Đừng tự xóa taint hệ thống vì một Pod `Pending`; tìm nguyên nhân node bị pressure/NotReady trước.

### 6.1. Toleration mặc định đối với NotReady và Unreachable

Trong nhiều cấu hình Kubernetes tiêu chuẩn, Pod thông thường được admission bổ sung toleration `NoExecute` khoảng **300 giây** cho `node.kubernetes.io/not-ready` và `node.kubernetes.io/unreachable` nếu chưa khai báo riêng. Điều này cho phép Pod chịu được một lần gián đoạn node ngắn, nhưng có thể bị eviction khi tình trạng kéo dài.

DaemonSet có các toleration hệ thống tự động trong một số tình huống để agent cấp node duy trì hoạt động; không dùng DaemonSet làm bằng chứng rằng Pod ứng dụng bình thường cũng có thể được scheduling qua mọi taint.

```yaml
tolerations:
  - key: node.kubernetes.io/unreachable
    operator: Exists
    effect: NoExecute
    tolerationSeconds: 300
```

Đây là ví dụ minh họa, **không phải khuyến nghị sao chép vào mọi Pod**. Trong production, thời gian chịu đựng node mất liên lạc phải gắn với đặc tính dữ liệu và hành vi chuyển đổi dự phòng; Pod lưu trạng thái có thể cần bảo vệ tránh hai writer khi node cũ chưa chắc đã dừng.

### 6.2. Cordon, drain và NoExecute có giống nhau không?

Không:

- `kubectl cordon NODE` đánh dấu node **không nhận scheduling bình thường**; nó không tự di chuyển tất cả Pod đang chạy.
- `kubectl drain NODE` thực hiện quy trình loại Pod được quản lý khỏi node, có xem xét các ràng buộc như PodDisruptionBudget và các loại Pod đặc biệt.
- Taint `NoSchedule` chặn việc schedule Pod mới **không toleration**, không tự loại Pod cũ.
- Taint `NoExecute` có thể ảnh hưởng **cả Pod đã chạy**, và eviction do taint không nên được xem là tương đương quy trình bảo trì có kiểm soát bằng drain.

Nếu đang bảo trì node production, dùng quy trình do tổ chức phê duyệt, kiểm tra PodDisruptionBudget, storage và kết nối đang mở; không “thay drain bằng NoExecute” để bỏ qua các bước kiểm soát.

## 7. Tương tác với Deployment, DaemonSet, resources và autoscaling

### 7.1. Deployment không tự bỏ qua taint khi rollout

Một Deployment với `replicas: 3` có Pod template chứa nodeSelector tới nhóm node tainted nhưng thiếu toleration phù hợp sẽ tạo Pod `Pending`. ReplicaSet vẫn cố duy trì số replica mong muốn, còn Deployment có thể báo thiếu Available hoặc `ProgressDeadlineExceeded`. Tình trạng này **không tự sửa** chỉ bằng việc tăng replica.

Nếu sửa Pod template để thêm toleration đúng, Deployment tạo revision mới và Pod mới được scheduler đánh giá lại. Hãy theo dõi:

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get deployments,replicasets,pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod TEN_POD
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get events --sort-by=.metadata.creationTimestamp
```

`TEN_POD` chỉ là placeholder. Không chạy các lệnh này trên tài nguyên khác nếu chưa xác minh context/namespace.

### 7.2. DaemonSet không giống Deployment

DaemonSet cần Pod trên các node đủ điều kiện và được Kubernetes thêm một số toleration đặc thù, chẳng hạn đối với `not-ready`, `unreachable` hoặc pressure theo quy tắc hệ thống. Tuy nhiên, **taint tùy chỉnh dành cho nhóm node** vẫn cần được đánh giá riêng; không giả định DaemonSet tự toleration mọi taint.

Một DaemonSet monitoring cố chạy cả trên node control-plane có thể làm tăng rủi ro ảnh hưởng cluster nếu nó tiêu thụ nhiều CPU/memory hoặc truy cập host. Chỉ bổ sung toleration control-plane sau khi có yêu cầu thực tế, review quyền và ngân sách tài nguyên.

### 7.3. Requests/limits và các ràng buộc khác vẫn còn

Giả sử một Pod có toleration đúng nhưng request **2 CPU**, còn node dedicated chỉ còn **500m CPU allocatable chưa được request**. Scheduler vẫn có thể từ chối với `Insufficient cpu`. Trong một node pool dành riêng, cần kiểm tra:

- `Allocatable` và requests đang được các Pod khác giữ.
- `nodeSelector`/affinity, Pod affinity/anti-affinity và topology spread constraints.
- Volume topology, PVC/StorageClass và các ràng buộc scheduling liên quan.
- Port binding, OS/architecture, runtime và admission policy.
- Các taint còn lại chưa được toleration.

**Toleration không ghi đè tài nguyên hoặc các ràng buộc scheduling khác.**

### 7.4. HPA và Cluster Autoscaler

HPA tăng `replicas` của Deployment dựa trên metric và policy, **không tự thêm toleration**. Nếu nhóm node dành riêng không đủ capacity, thêm replica sẽ tạo thêm Pod `Pending`.

Cluster Autoscaler hoặc hệ thống autoscaling node có thể cấp thêm node theo template của node pool; để giữ phân vùng, các node mới cần **cùng bộ nhãn và taint đã được cấu hình ở nguồn quản lý node pool**. Nếu autoscaler không biết pool có khả năng đáp ứng Pod đang Pending, việc scale có thể không như kỳ vọng. Không tự gắn nhãn/taint thủ công lên node tự cấp rồi coi đó là trạng thái bền vững; chúng có thể bị thay khi node được tái tạo.

Taints trên node vừa scale giúp ngăn Pod thường, nhưng autoscaling không bảo đảm số node luôn đủ cho mọi burst; thiết kế requests, quota, giới hạn số node và chi phí cùng với policy scheduling.

## 8. Lab: dành một worker node cho Pod có toleration phù hợp

Lab tạo hai Pod trong namespace riêng:

- `blocked-on-reserved`: **chọn đúng worker node dành riêng qua nhãn**, nhưng **không có toleration**; sẽ ở `Pending` vì taint `NoSchedule`.
- `allowed-on-reserved`: chọn cùng nhóm node và có toleration đúng; có thể được schedule và chạy nếu node đủ tài nguyên.

Lab chỉ thực hiện **`NoSchedule`**, không dùng `NoExecute` để tránh eviction các Pod hiện có. **Node taint là thay đổi cấp cluster**, nên chỉ dùng **cluster kind nhiều node hoặc cụm thử nghiệm cô lập**, chọn worker node dành riêng cho bài, không có workload quan trọng. Không thực hiện trên production, node control-plane, node đang dùng chung hay node không thuộc quyền quản trị của bạn.

### 8.1. Kiểm tra trước khi đụng vào node

Thay `LAB_CONTEXT` bằng tên context đã xác minh, `LAB_NODE` bằng **tên một worker node thử nghiệm**. Đề xuất cluster kind có control-plane và ít nhất hai worker để thấy khác biệt giữa nhóm dành riêng và nhóm thông thường.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide --show-labels
kubectl --context LAB_CONTEXT describe node LAB_NODE
kubectl --context LAB_CONTEXT get pods --all-namespaces -o wide
```

Trước khi tiếp tục:

1. Xác nhận `LAB_NODE` là **worker được phép dùng riêng cho lab** và đã `Ready`; không có workload quan trọng ở đó.
2. Kiểm tra node **chưa có** label `scheduling.example.com/lab-pool` và taint `lab-reserved` của bài này. Nếu đã có, **không ghi đè**; dùng node/khóa khác đã được phê duyệt và cập nhật nhất quán.
3. Ghi lại nhãn, taint và danh sách Pod hiện tại để hoàn nguyên chính xác; nếu có taint khác chặn Pod, điều tra trước.
4. Đảm bảo có quyền quản lý Node, Namespace và Pod; không xin `cluster-admin` chỉ để làm lab nếu tổ chức có cơ chế cấp quyền phù hợp.

### 8.2. Gán nhãn và thêm taint `NoSchedule`

Chỉ trên `LAB_NODE` đã kiểm tra:

```bash
kubectl --context LAB_CONTEXT label node LAB_NODE scheduling.example.com/lab-pool=payments
kubectl --context LAB_CONTEXT taint nodes LAB_NODE lab-reserved=payments:NoSchedule
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

Nhãn giúp Pod xác định **node đích**; taint ngăn Pod không có toleration. Vì effect là `NoSchedule`, Pod đã chạy **không bị evict tự động** chỉ vì taint này. Tuy nhiên, lịch tạo Pod mới của workload khác có thể chịu tác động; đây là lý do lab chỉ phù hợp với node riêng.

### 8.3. Tạo hai Pod có và không có toleration

Lưu thành `taints-tolerations-demo.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: scheduling-taints-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: blocked-on-reserved
  namespace: scheduling-taints-lab
  labels:
    app: blocked-on-reserved
spec:
  nodeSelector:
    scheduling.example.com/lab-pool: payments
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'blocked pod started'; sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: allowed-on-reserved
  namespace: scheduling-taints-lab
  labels:
    app: allowed-on-reserved
spec:
  nodeSelector:
    scheduling.example.com/lab-pool: payments
  tolerations:
    - key: lab-reserved
      operator: Equal
      value: payments
      effect: NoSchedule
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'allowed pod started'; sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Hai Pod có cùng `nodeSelector` và tài nguyên. Khác biệt quan trọng là Pod thứ hai có `tolerations` khớp taint `lab-reserved=payments:NoSchedule` trên `LAB_NODE`. Cấu hình securityContext non-root, seccomp, drop capabilities, filesystem chỉ đọc và tắt token API giúp tránh cấp quyền không cần thiết; đây là Pod kiểm thử scheduling, không phải workload nghiệp vụ.

Áp dụng:

```bash
kubectl --context LAB_CONTEXT apply -f taints-tolerations-demo.yaml
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod blocked-on-reserved
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod allowed-on-reserved
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get events --sort-by=.metadata.creationTimestamp
```

**Kỳ vọng:** `blocked-on-reserved` ở `Pending`, `NODE` chưa được gán; `allowed-on-reserved` chạy trên `LAB_NODE`. Pod thứ hai có thể cần chờ image pull/kubelet, nên hãy xác nhận kết quả bằng:

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab wait --for=condition=Ready pod/allowed-on-reserved --timeout=120s
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod allowed-on-reserved -o jsonpath='{.spec.nodeName}{"\n"}'
```

Nếu Pod được toleration vẫn `Pending`, kiểm tra các taint khác, node conditions, scheduler Events và tài nguyên. **Đừng coi toleration là cam kết Pod chắc chắn được đặt**.

### 8.4. Đọc thông điệp `FailedScheduling`

Trong `describe pod blocked-on-reserved`, bạn có thể thấy Event tương tự:

```text
Warning  FailedScheduling  ...  0/N nodes are available:
  ... node(s) had untolerated taint {lab-reserved: payments};
  ... node(s) didn't match Pod's node affinity/selector.
```

Đây là **ví dụ**, không phải output cố định: số node, plugin và văn bản Event phụ thuộc cluster. Ý nghĩa là các node không mang label payments bị loại bởi nodeSelector, còn node payments bị loại do taint không được toleration.

Khi kiểm tra Pod được phép, đối chiếu:

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod allowed-on-reserved -o yaml
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

Trường `spec.tolerations` và `spec.nodeSelector` trên Pod phải thể hiện cấu hình đã khai báo; field `spec.nodeName` là node scheduler đã chọn. Trong production, rà soát YAML trước khi chia sẻ vì Pod template khác có thể chứa dữ liệu nhạy cảm.

### 8.5. Nếu bỏ taint thì chuyện gì xảy ra? (tùy chọn)

Chỉ thực hiện trên **node lab riêng**. Khi bỏ `lab-reserved=payments:NoSchedule`, `blocked-on-reserved` có thể được scheduler gán vì nhãn node vẫn khớp:

```bash
kubectl --context LAB_CONTEXT taint nodes LAB_NODE lab-reserved=payments:NoSchedule-
kubectl --context LAB_CONTEXT -n scheduling-taints-lab wait --for=condition=Ready pod/blocked-on-reserved --timeout=120s
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
```

Lệnh bỏ taint ở đây chỉ là cách **xác nhận trực tiếp** rằng taint đóng vai trò lọc node. Nếu node còn ràng buộc khác hoặc không đủ tài nguyên, Pod vẫn có thể không được schedule; phải đọc Events trước khi sửa tiếp. **Đừng thêm lại taint chỉ để xem Pod đã chạy bị đuổi**: `NoSchedule` sẽ không tự evict Pod hiện có.

Nếu bỏ qua mục này, taint sẽ được gỡ ở bước cleanup. Nếu đã làm, không chạy thêm lệnh gỡ taint lần hai khi key đã không tồn tại.

### 8.6. Cleanup cả Pod, nhãn và taint cấp Node

Đây là bước **quan trọng**: xóa namespace **không tự gỡ taint hoặc nhãn trên Node**, vì Node là tài nguyên cấp cluster. Chỉ hoàn nguyên những thay đổi **do bài lab tạo**.

Nếu chưa gỡ taint ở mục 8.5:

```bash
kubectl --context LAB_CONTEXT delete namespace scheduling-taints-lab --wait=true
kubectl --context LAB_CONTEXT taint nodes LAB_NODE lab-reserved=payments:NoSchedule-
kubectl --context LAB_CONTEXT label node LAB_NODE scheduling.example.com/lab-pool-
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

Nếu đã gỡ taint ở mục 8.5:

```bash
kubectl --context LAB_CONTEXT delete namespace scheduling-taints-lab --wait=true
kubectl --context LAB_CONTEXT label node LAB_NODE scheduling.example.com/lab-pool-
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

Nếu namespace được chia sẻ, **không xóa cả namespace**; chỉ xóa các Pod của lab theo tên và xác minh ownership. Nếu node đã có nhãn/taint cùng tên trước khi bắt đầu, không sử dụng lệnh xóa ở trên; phải khôi phục **trạng thái gốc đã ghi nhận**, hoặc nhờ nhóm quản trị node xử lý.

Quan sát sau cleanup: `LAB_NODE` không còn taint `lab-reserved` và không còn nhãn `scheduling.example.com/lab-pool` do lab tạo. Nếu lệnh xóa namespace bị kẹt, vẫn cần có kế hoạch khôi phục cấu hình Node sau khi xác minh môi trường; không để taint thử nghiệm tồn tại ngoài ý muốn.

## 9. Runbook chẩn đoán Pod Pending vì taint/toleration

Đừng đoán nguyên nhân chỉ từ cột `STATUS=Pending`. Pod có thể chờ image pull, PVC, quota, CPU, affinity hoặc taint. Với scheduling, **Events và điều kiện node** là bằng chứng ưu tiên.

### 9.1. Bước thu thập bằng chứng

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod TEN_POD
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod TEN_POD -o yaml
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT get nodes -o wide --show-labels
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

`TEN_POD` là placeholder. Với cluster lớn, tránh in toàn bộ cấu hình Node/Pod trong log chia sẻ nếu chưa kiểm tra mức nhạy cảm. Lệnh `describe pod` chỉ đọc nhưng vẫn có thể bộc lộ chi tiết thiết kế nội bộ.

### 9.2. Phân biệt các nhóm lỗi

| Biểu hiện | Nguyên nhân đáng xem | Cách xử lý phù hợp |
| --- | --- | --- |
| `had untolerated taint {dedicated: payments}` | Pod thiếu toleration hoặc value/effect không khớp | Xác định Pod có **được phép** dùng node không; chỉ thêm toleration nếu đã phê duyệt |
| `didn't match Pod's node affinity/selector` | Nhãn node và selector/affinity không khớp | Kiểm tra nhãn gốc và điều kiện required, không sửa Node tùy tiện |
| `Insufficient cpu/memory` | Node đúng pool nhưng requests vượt khả năng | Xem node allocatable, Pod requests, quota; scale capacity hoặc sizing đúng |
| `node(s) were unschedulable` | Node đã cordon hoặc tình trạng scheduling khác | Xác minh có đang bảo trì không; không `uncordon` khi chưa được phép |
| Pod có toleration vẫn Pending | Còn taint khác, affinity, volume, hostPort hoặc quota | Đọc toàn bộ Events; toleration không bỏ qua điều kiện khác |
| Pod được toleration nhưng lên node khác | Thiếu nodeSelector/affinity, hoặc dùng ưu tiên mềm | Thêm required affinity/selector khi cần gắn cứng vào pool |
| Pod đã chạy không bị đuổi sau khi thêm `NoSchedule` | Đúng ngữ nghĩa `NoSchedule` | Nếu cần di chuyển, thực hiện drain/rollout theo quy trình; không dùng NoExecute bừa bãi |
| Pod đột ngột Terminating/Evicted sau taint `NoExecute` | Taint có tác động lên Pod đã chạy, hết tolerationSeconds hoặc không toleration | Kiểm tra lịch taint/Events, restore node an toàn, đánh giá dữ liệu |
| Pod trên node NotReady vẫn xuất hiện lâu | Default NoExecute toleration, node không liên lạc hoặc logic eviction | Xem taints/conditions, thời hạn toleration và controller; không force delete bừa bãi |
| Deployment thiếu Available sau rollout | Pod template không toleration taint/không khớp pool | `describe deployment`, ReplicaSet và Events của Pod mới |
| HPA tăng replica nhưng nhiều Pod Pending | Node pool dành riêng không đủ capacity hoặc autoscaler thiếu template phù hợp | Xem requests, node labels/taints, cấu hình autoscaling và quota |
| DaemonSet không chạy trên một nhóm node | Taint tùy chỉnh, chọn node không khớp hoặc taint hệ thống | Kiểm tra `desiredNumberScheduled`, spec và tolerations tự động/thủ công |

### 9.3. Kiểm tra đúng field, tránh thay đổi sai

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod TEN_POD -o jsonpath='{.spec.nodeSelector}{"\n"}'
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod TEN_POD -o jsonpath='{.spec.tolerations}{"\n"}'
kubectl --context LAB_CONTEXT get node LAB_NODE -o jsonpath='{.spec.taints}{"\n"}'
kubectl --context LAB_CONTEXT get node LAB_NODE -o jsonpath='{.status.conditions}{"\n"}'
```

Các lệnh JSONPath trên chỉ hiển thị cấu trúc ngắn gọn. Khi cần hiểu quy tắc match/affinity phức tạp, quay lại Pod/Node YAML và Events.

**Quy trình sửa an toàn:**

1. Xác nhận user, context, namespace, workload owner và nhóm node mục tiêu.
2. Đọc taint thực tế trên Node và toleration thực tế trên Pod (kể cả admission tự thêm).
3. Xác minh sự hiện diện của nhãn node và required affinity; kiểm tra tất cả taint chứ không chỉ taint báo lỗi đầu tiên.
4. Xem requests, node capacity, health và storage nếu toleration đã đúng.
5. Chỉnh **nguồn trạng thái mong muốn** của Pod template/Node pool (GitOps/Helm/operator theo quy trình), thay vì patch thủ công dễ bị reconciliation ghi đè.
6. Theo dõi Pod mới, Events, node placement, readiness, Service endpoint và tác động đến workload khác.

## 10. Những tình huống ứng dụng và sai lầm thường gặp

### A. Nhóm node thanh toán cần tránh workload phổ thông

**Thiết kế:** taint `dedicated=payments:NoSchedule` trên node thanh toán, label `pool=payments`, Pod thanh toán có `Equal` toleration và required node affinity. Không cấp toleration này cho namespace chung. Nếu môi trường đa tenant, dùng admission/RBAC để ngăn workload khác tự thêm toleration.

**Sai lầm:** chỉ thêm toleration cho Pod thanh toán rồi giả định nó sẽ luôn chạy trên node thanh toán. Toleration không buộc scheduler chọn node đó.

### B. Node GPU đắt tiền nên ít bị dùng nhầm

Nếu chỉ cần *ưu tiên tránh* node GPU cho workload không liên quan, taint `PreferNoSchedule` có thể giúp scheduler chọn node khác khi có. Nếu yêu cầu **không được** đặt Pod thường trên GPU node, dùng `NoSchedule` và kiểm soát toleration. Với workload GPU, còn cần requests cho resource GPU do device plugin cung cấp và affinity/selector phù hợp; toleration một mình không cấp GPU.

### C. Node chuẩn bị bảo trì nhưng đang phục vụ database

Thêm `NoExecute` có thể evict Pod hiện có và làm gián đoạn writer/replica; có nguy cơ ảnh hưởng dữ liệu khi node mất liên lạc. Cần dùng runbook bảo trì có xét quorum, fencing, volume detach, PDB và graceful shutdown; không chọn `NoExecute` chỉ vì nó “mạnh hơn”.

### D. Deployment mới `Pending` dù node pool chưa đầy

Có thể Pod template dùng label `payments` nhưng quên toleration, hoặc taint value thay đổi giữa môi trường. Đọc `FailedScheduling` để biết bị chặn bởi taint, selector hay requests. Nếu node thiếu tài nguyên, thêm toleration không giải quyết vấn đề.

### E. Pod thường đã chạy trên node trước khi taint được thêm

Nếu taint có effect `NoSchedule`, Pod hiện có **không tự di chuyển**. Muốn làm trống node, không thể chỉ chờ scheduler; cần cơ chế phù hợp với workload đang chạy và kế hoạch bảo trì.

### F. Dùng `operator: Exists` không có key để sửa Pending

Toleration wildcard có thể vô tình cho Pod vượt taint bảo vệ control-plane, node có vấn đề hoặc pool nhạy cảm. Cần tìm nguyên nhân, rồi dùng `Equal` với key/value/effect cụ thể; nơi không được phép thì giữ Pod Pending và sửa kiến trúc thay vì bỏ rào cản.

### G. Autoscaler tạo node mới không có taint giống node cũ

Node mới thuộc cùng pool nhưng thiếu taint có thể nhận Pod thông thường. Muốn bảo đảm policy bền vững, cấu hình nhãn/taint ở **template provisioning/node pool** và kiểm tra reconciliation, không chỉ chạy `kubectl taint` thủ công từng node.

## 11. Câu hỏi tự kiểm tra và checklist vận hành

1. **Taint nằm ở Node hay Pod?** Taint ở Node; toleration ở Pod.
2. **Pod có toleration `dedicated=payments:NoSchedule` có chắc chạy trên node payments không?** Không. Cần nodeSelector/required affinity nếu muốn bắt buộc chọn pool.
3. **Pod không toleration taint `PreferNoSchedule` có bị cấm chạy trên node đó không?** Không; đây là ưu tiên mềm.
4. **Thêm `NoSchedule` vào node có đuổi các Pod đang chạy không?** Không tự động.
5. **Khi nào `NoExecute` có thể khiến Pod đang chạy rời node?** Khi Pod không toleration hoặc hết `tolerationSeconds` trong lúc taint vẫn còn.
6. **`tolerationSeconds` có ý nghĩa với `NoSchedule` không?** Không; dành cho `NoExecute`.
7. **Toleration có `operator: Exists`, bỏ trống key/effect có nguy hiểm gì?** Có thể dung thứ quá nhiều taint, phá các ranh giới scheduling có chủ đích.
8. **Node có hai taint NoSchedule, Pod chỉ toleration một taint có được chọn không?** Không nếu taint còn lại chưa được toleration.
9. **Pod có nodeSelector payments nhưng `FailedScheduling: untolerated taint`. Có nên xóa taint không?** Chưa chắc. Cần xác định Pod có được phép vào pool, rồi sửa toleration của Pod nếu phù hợp.
10. **Node đã NotReady, Pod chưa bị evict ngay có thể vì sao?** Có default NoExecute toleration với thời hạn hoặc quá trình phát hiện/eviction chưa hoàn tất.
11. **DaemonSet có tự được phép lên mọi node tainted không?** Không; chỉ có một số toleration hệ thống tự động, taint tùy chỉnh vẫn cần xem xét.
12. **Cần ràng buộc gì ngoài taint để phân vùng an toàn cho nhiều nhóm?** Nhãn node đáng tin cậy, affinity/selector, admission/RBAC, Pod Security, NetworkPolicy, resource quota và quan sát.

### Checklist trước khi gán taint cho một nhóm node

| Câu hỏi | Tiêu chí an toàn |
| --- | --- |
| Đây là node nào, có vai trò gì? | Đã xác minh context, tên, Node Ready, workload và owner |
| Mục tiêu là tránh mềm, chặn scheduling hay evict? | Chọn đúng `PreferNoSchedule`, `NoSchedule` hoặc `NoExecute` |
| Pod nào cần được phép? | Toleration cụ thể, không wildcard không cần thiết |
| Pod được phép có cần bắt buộc ở node pool đó? | Có nodeSelector/required nodeAffinity nếu cần |
| Còn những taint nào trên node? | Kiểm tra toàn bộ key/value/effect trước khi sửa |
| Node có đủ tài nguyên? | Requests, allocatable, quota và volume topology phù hợp |
| Ai có thể chỉnh node/Pod? | RBAC và admission hạn chế bỏ qua policy |
| Autoscaler có giữ nhãn/taint trên node mới? | Có cấu hình ở node pool/template và đã kiểm chứng |
| Nếu xảy ra Pending hoặc gián đoạn, rollback thế nào? | Có bản ghi cấu hình gốc, lệnh hoàn nguyên và người chịu trách nhiệm |
| Làm sao xác nhận thành công? | Pod Events, `spec.nodeName`, readiness, Service endpoint và ảnh hưởng thực |

### Ghi nhớ

- **Taint đẩy lùi; toleration cho phép; affinity/selector hướng Pod đến node.** Đừng nhầm “chịu được” với “chắc chắn chạy ở đây”.
- **`NoSchedule` chặn Pod mới, `PreferNoSchedule` là ưu tiên mềm, `NoExecute` ảnh hưởng cả Pod đã chạy.**
- **`tolerationSeconds` chỉ áp dụng cho `NoExecute`**, và thêm toleration không bỏ qua mọi ràng buộc scheduling khác.
- **Node pool dành riêng** thường cần taint + toleration + label/required affinity + kiểm soát RBAC/admission.
- **Taint không phải hàng rào bảo mật**, không thay thế NetworkPolicy, Pod Security, quyền API hoặc bảo vệ Secret.
- **Đừng xóa taint hệ thống hoặc dùng wildcard toleration để chữa Pending**; hãy đọc Events, node conditions và khả năng cấp tài nguyên.
- **Chỉ thử thay đổi taint trên worker node lab riêng**, và phải hoàn nguyên **cả nhãn lẫn taint** sau bài.

Khi vận hành Kubernetes, taint và toleration là công cụ để **định hướng việc Pod được phép chạy ở đâu**, chứ không phải công cụ tự động sửa node lỗi hay tạo thêm tài nguyên. Thiết kế chúng theo đúng mức bắt buộc, kết hợp affinity và quyền quản trị phù hợp, sẽ giúp giữ riêng hoặc tránh một nhóm node mà vẫn duy trì khả năng phục vụ và độ an toàn của toàn cluster.
