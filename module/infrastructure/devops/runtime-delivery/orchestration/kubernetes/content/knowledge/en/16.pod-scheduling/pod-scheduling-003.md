# Node affinity với điều kiện bắt buộc hoặc ưu tiên

## Mục tiêu bài học

Khi triển khai workload lên Kubernetes, chỉ yêu cầu “chạy được ở một Node bất kỳ” đôi khi chưa đủ. Một dịch vụ xử lý thời gian thực có thể muốn ưu tiên Node thuộc nhóm hiệu năng cao; một ứng dụng cần phần cứng đặc biệt phải chạy trên Node đã được gắn nhãn tương ứng; còn batch job có thể chạy ở nhiều nhóm Node nhưng ưu tiên nhóm có chi phí thấp. **Node affinity** là cơ chế diễn đạt các yêu cầu đó thông qua **nhãn của Node** và quy tắc lập lịch Pod.

Điểm cốt lõi là phân biệt:

- **Bắt buộc — `requiredDuringSchedulingIgnoredDuringExecution`:** Node không thỏa quy tắc sẽ **không đủ điều kiện** cho Pod khi scheduler xem xét vị trí đặt.
- **Ưu tiên — `preferredDuringSchedulingIgnoredDuringExecution`:** Node khớp quy tắc được **cộng điểm ưu tiên**; Node không khớp vẫn có thể được chọn nếu thỏa mọi điều kiện bắt buộc khác.
- **IgnoredDuringExecution:** sau khi Pod đã được gán Node, việc nhãn Node thay đổi **không tự khiến Pod bị eviction hoặc lập lịch lại** chỉ vì không còn khớp node affinity.

Sau bài này, bạn có thể:

1. Giải thích Node affinity nằm ở đâu trong quy trình **Filter → Score → Bind** của scheduler.
2. So sánh `nodeSelector`, required node affinity, preferred node affinity và chỉ định trực tiếp `nodeName`.
3. Viết đúng cú pháp `spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution.nodeSelectorTerms`.
4. Hiểu logic **OR giữa các term**, **AND giữa các điều kiện trong cùng term**, và các toán tử `In`, `NotIn`, `Exists`, `DoesNotExist`, `Gt`, `Lt`.
5. Đặt trọng số `weight: 1..100` trong `preferredDuringSchedulingIgnoredDuringExecution` và hiểu vì sao trọng số lớn vẫn không cam kết Pod sẽ vào một Node cụ thể.
6. Kết hợp affinity với nhãn Node, tài nguyên CPU/memory, taint/toleration, storage topology, topology spread và các ràng buộc khác.
7. Chẩn đoán `Pending`/`FailedScheduling`, Pod đã gán Node và lỗi rollout liên quan đến ràng buộc placement.
8. Thực hành trên cluster kind nhiều Node, so sánh required/preferred, thay nhãn sau khi Pod chạy, phục hồi rồi dọn dẹp an toàn.
9. Xây chính sách placement rõ ràng, quan sát được và an toàn cho workload theo **trạng thái mong muốn**.

**Ngữ cảnh module:** Bài thuộc chương *Lập lịch Pod* trong module Kubernetes về Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Các thao tác sửa nhãn Node hoặc tạo/xóa Pod trong ví dụ chỉ thực hiện trên **cluster lab riêng**. Không thử thay nhãn Node production để quan sát scheduler.

## 1. Tình huống thực tế: “Ưu tiên Node nhanh” khác “bắt buộc Node nhanh”

Một nhóm có hai pool Node:

| Pool | Nhãn do nhóm quản lý | Khả năng |
|---|---|---|
| `blue` | `lab.example.com/pool=blue` | Node đáp ứng yêu cầu phần cứng hoặc chính sách đặc biệt |
| `green` | `lab.example.com/pool=green` | Node thông thường, còn tài nguyên dự phòng |

Giả sử có hai workload:

**Workload A — worker yêu cầu phần cứng đặc thù.** Binary chỉ hoạt động đúng trên Node có thiết bị hoặc cấu hình được xác minh. Đưa nó sang `green` có thể làm chương trình lỗi. Quy tắc placement phải là **required**.

**Workload B — API thích Node có độ trễ thấp.** Nó chạy tốt trên cả `blue` và `green`, nhưng độ trễ dự kiến tốt hơn ở `blue`. Nếu `blue` hết chỗ, chạy ở `green` vẫn hữu ích hơn `Pending`. Quy tắc thích hợp thường là **preferred**.

Hai yêu cầu có thể được diễn đạt:

```text
Worker A:
  pool = blue là điều kiện KHÔNG ĐƯỢC VI PHẠM
  blue đầy -> Pod Pending, không tự chuyển sang green

API B:
  pool = blue là MONG MUỐN
  blue đầy -> green vẫn có thể được chọn nếu đủ điều kiện khác
```

Nếu thiết kế sai, bạn có thể gây ra hai loại sự cố trái ngược:

- Dùng **required** cho sở thích không bắt buộc → Pod không schedule dù còn Node khác phù hợp.
- Dùng **preferred** cho điều kiện cứng như thiết bị thật sự cần → Pod có thể chạy trên Node không đáp ứng yêu cầu, dẫn đến lỗi runtime hoặc vấn đề chính sách.

Điều này cũng liên quan Deployment rollout: phiên bản mới có yêu cầu required quá hẹp có thể làm Pod mới `Pending` và khiến `rollout status` không đạt, trong khi Pod cũ vẫn chạy.

## 2. Node affinity nằm ở đâu trong cơ chế scheduling?

Khi một Pod chưa có vị trí chạy, thành phần `kube-scheduler` thông thường xem xét nhiều Node có thể đáp ứng PodSpec.

```mermaid
flowchart TD
    A["Pod chưa được gán Node"] --> B["Scheduler tìm Node ứng viên"]
    B --> C["Filter: ràng buộc bắt buộc"]
    C --> D{"Có Node hợp lệ?"}
    D -->|Không| E["Pod Pending<br/>FailedScheduling / Unschedulable"]
    D -->|Có| F["Score: ưu tiên trong các Node hợp lệ"]
    F --> G["Chọn Node phù hợp theo thuật toán scheduler"]
    G --> H["Bind Pod vào Node"]
    H --> I["kubelet/runtime tạo container"]
```

Sơ đồ rút gọn chu trình scheduling thông thường. Thực tế còn có các plugin scheduler, reserve/permit/pre-bind, volume binding, scheduler profiles, priority và các cơ chế khác. Điều cần nhớ:

**Filter** trả lời: “Node có được phép chạy Pod không?”  
**Score** trả lời: “Trong số Node được phép, Node nào nên được ưu tiên hơn?”  
**Bind** ghi nhận việc Pod được gán cho Node.

### 2.1. Required node affinity tham gia Filter

Một Node không thỏa `requiredDuringSchedulingIgnoredDuringExecution` sẽ bị loại khỏi danh sách Node hợp lệ. Dù Node đó còn nhiều CPU/RAM, scheduler không nên chọn nó cho Pod.

Không thể bù một điều kiện required bị vi phạm bằng một preferred rule có weight cao. **Điểm số không cứu được Node đã bị loại ở bước Filter**.

### 2.2. Preferred node affinity tham gia Score

Sau khi chỉ còn các Node thỏa điều kiện cứng, scheduler xem xét **điểm ưu tiên** từ nhiều nguồn, trong đó có các preferred node affinity term.

Nếu một Node khớp preference, nó có thể được cộng điểm. Tuy nhiên:

- Scheduler còn tính điểm từ các plugin khác, ví dụ các chính sách tài nguyên/topology.
- Node có điểm tổng cao hơn có thể được chọn theo cách cấu hình.
- Một preference không tạo quyền miễn trừ taint, quota, CPU, memory, volume hoặc quy tắc hard khác.
- Nếu chỉ một Node hợp lệ sau Filter, preference không còn Node khác để so sánh.

### 2.3. Khi Pod đã được gán Node

Node affinity không chạy như một vòng lặp liên tục tự di chuyển Pod sang nơi “có nhãn tốt hơn”. Khi Pod đã bind, kubelet triển khai container trên Node đó; scheduler không tự chuyển Pod chỉ vì một Node khác có preference score cao hơn.

Để đổi placement, thường cần tạo **Pod mới** từ controller thích hợp, ví dụ rollout một Deployment, hoặc thay đổi workload theo runbook. Không tự xóa Pod có dữ liệu hay Pod quan trọng chỉ vì muốn làm mới score.

## 3. Node labels: dữ liệu đầu vào của affinity

Node affinity chọn Node dựa trên các **label** kiểu key-value:

```yaml
metadata:
  labels:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
    lab.example.com/pool: blue
    lab.example.com/disk: ssd
```

Đây là ví dụ trích metadata, không phải manifest Node hoàn chỉnh để apply. Một Node có thể có nhiều label; cả nhãn chuẩn do Kubernetes/cloud provider quản lý lẫn nhãn do tổ chức tự quy định.

### 3.1. Một số nhãn thường gặp

| Label | Ví dụ | Ý nghĩa cần xác minh |
|---|---|---|
| `kubernetes.io/os` | `linux` | Hệ điều hành Node theo nhãn chuẩn |
| `kubernetes.io/arch` | `amd64`, `arm64` | Kiến trúc CPU theo nhãn chuẩn |
| `kubernetes.io/hostname` | `worker-01` | Nhãn hostname; không nên giả định luôn trùng chính xác với tên Node |
| `topology.kubernetes.io/zone` | `zone-a` | Vùng topology khi môi trường có cung cấp |
| `topology.kubernetes.io/region` | `region-a` | Khu vực topology |
| `lab.example.com/pool` | `blue` | Nhãn ví dụ do nhóm vận hành tự đặt |
| `lab.example.com/disk` | `ssd` | Nhãn phân loại; phải dựa trên kiểm kê phần cứng đáng tin |

Không được suy ra mọi kind cluster có sẵn `topology.kubernetes.io/zone` hay mọi Node được dán `ssd` đều thực sự có đĩa SSD. **Label là metadata do chủ thể có quyền đặt; nó không tự đo lường hoặc xác thực phần cứng.**

### 3.2. Xem nhãn Node trước khi viết affinity

Các lệnh chỉ đọc:

```bash
kubectl --context <CONTEXT> get nodes --show-labels

kubectl --context <CONTEXT> get nodes \
  -L kubernetes.io/os,kubernetes.io/arch,lab.example.com/pool

kubectl --context <CONTEXT> describe node <NODE_NAME>
```

Hãy thay placeholder bằng context/Node thật. Nếu viết affinity cho một nhãn không có trên bất kỳ Node nào, required rule có thể khiến Pod mãi `Pending`.

### 3.3. Tạo và sửa nhãn phải được kiểm soát

Trong cluster lab thuộc quyền bạn, có thể gắn nhãn:

```bash
kubectl --context <LAB_CONTEXT> label node <LAB_NODE_NAME> \
  lab.example.com/pool=blue --overwrite
```

Không làm như vậy trên production nếu không có phê duyệt. Thay label có thể ảnh hưởng **nhiều Pod chưa schedule hoặc Pod mới sau rollout**, không chỉ Pod bạn đang học. Một thay đổi nhãn sai có thể khiến scale-up, autoscaling hoặc failover thất bại.

Khi dùng label để đảm bảo tuân thủ hoặc cô lập Node, hãy dùng một nguồn gắn nhãn đáng tin, quyền RBAC giới hạn và cơ chế bảo vệ nhãn thích hợp; đừng chỉ dựa vào text của nhãn làm ranh giới bảo mật.

## 4. Từ nodeSelector đến nodeAffinity

`nodeSelector` là hình thức chọn Node đơn giản: yêu cầu Node chứa **tất cả** key-value đã khai báo:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    lab.example.com/pool: blue
```

Điều này có nghĩa:

```text
os == linux
AND
pool == blue
```

Nếu hai điều kiện đều cứng và là so khớp bằng nhau, `nodeSelector` dễ đọc. Khi muốn **OR**, **NotIn**, **Exists**, điều kiện số hoặc ưu tiên có trọng số, `nodeAffinity` diễn đạt linh hoạt hơn.

| Cơ chế | Phân loại | Khả năng | Ràng buộc |
|---|---|---|---|
| `nodeSelector` | Bắt buộc | Key-value equality, AND | Node không khớp bị loại |
| Node affinity `required...` | Bắt buộc | Logic OR/AND, toán tử linh hoạt | Node không khớp bị loại |
| Node affinity `preferred...` | Ưu tiên | Nhiều term có weight | Node không khớp vẫn có thể được chọn |
| `nodeName` | Chỉ định Node trực tiếp | Bỏ qua đường chọn Node thông thường | Không phải cơ chế affinity, không nên dùng cho workload thông thường |

### 4.1. Khi dùng cả nodeSelector và nodeAffinity

Nếu Pod khai báo **cả `nodeSelector` và required node affinity**, Node phải thỏa **cả hai** nhóm điều kiện. Chúng không phải hai phương án thay thế nhau.

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
```

Pod chỉ được gán cho Node vừa mang nhãn OS Linux vừa có pool blue (và vẫn cần thỏa các điều kiện scheduling khác).

### 4.2. Vì sao không nên dùng nodeName để “sửa” Pod Pending?

Ví dụ:

```yaml
spec:
  nodeName: some-node
```

`nodeName` chỉ định một Node cụ thể và bỏ qua quyết định đặt Pod của scheduler mặc định; nó cũng có những tương tác khác với taint, kubelet và volume. Nó **không phải fallback** cho affinity sai và có thể đặt Pod lên Node không phù hợp. Trong hệ thống sản xuất, hãy giải quyết nhãn, tài nguyên hoặc policy dẫn đến `Unschedulable` thay vì ép Node.

## 5. Required node affinity: điều kiện bắt buộc

Cú pháp quan trọng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: required-blue
  namespace: affinity-lab
spec:
  restartPolicy: Never
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values:
                  - blue
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Với biểu thức này, scheduler chỉ coi Node có `lab.example.com/pool=blue` là ứng viên hợp lệ (trước khi xét những ràng buộc cứng khác).

Nếu không có Node mang nhãn blue, Pod thường ở `Pending` và Event `FailedScheduling` sẽ mô tả lý do. **Kubernetes không tự sửa nhãn Node hoặc nới điều kiện required** để giúp Pod chạy.

### 5.1. Required không bảo đảm Pod chạy được

Điều kiện required chỉ là **một trong nhiều bộ lọc**. Một Node blue vẫn có thể bị loại vì:

- CPU/memory requests không còn chỗ theo cách scheduler tính.
- Taint `NoSchedule` không có toleration tương ứng.
- Port hostPort đã chiếm; Node chưa Ready hoặc bị cordon.
- PVC/PV có ràng buộc topology hoặc volume attach không phù hợp.
- Topology spread constraints khác không thỏa.
- Những chính sách scheduler/admission, affinity khác hoặc cấu hình quản trị.

Do đó “có Node đúng label” là điều kiện cần cho required rule nhưng **không đủ** để kết luận Pod có thể schedule.

## 6. Đọc chính xác logic nodeSelectorTerms: OR ngoài, AND trong

Một chỗ dễ cấu hình sai là cho rằng mọi biểu thức required đều được AND với nhau. Trên thực tế:

1. Các phần tử của `nodeSelectorTerms` được kết hợp bằng **OR**.
2. Trong một term, các `matchExpressions` được kết hợp bằng **AND**.
3. Nếu cùng term có cả `matchExpressions` và `matchFields`, các yêu cầu này cũng phải cùng thỏa.
4. Nếu Pod còn có `nodeSelector`, bộ điều kiện đó được **AND** với kết quả required affinity.

### 6.1. Ví dụ có OR giữa hai pool

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["blue"]
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["green"]
```

Logic:

```text
(pool IN {blue})
OR
(pool IN {green})
```

Hai term là hai **phương án hợp lệ**, không phải điều kiện “pool đồng thời bằng blue và green”. Trong tình huống cần chấp nhận nhiều giá trị của **cùng một key**, có thể viết ngắn hơn:

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue", "green"]
```

Hai cách trên có ý nghĩa tương đương cho ví dụ một key này. Khi có nhiều điều kiện giao nhau, cách nhóm term rất quan trọng.

### 6.2. Ví dụ AND trong cùng term

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue"]
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
      - key: kubernetes.io/os
        operator: In
        values: ["linux"]
```

Logic:

```text
(pool == blue)
AND
(disk == ssd)
AND
(os == linux)
```

Nếu một Node blue có nhãn disk=hdd, nó **không** thỏa term này. Không có cơ chế “2/3 tiêu chí là đủ” trong required affinity.

### 6.3. Ví dụ (A AND B) OR (C AND D)

Giả sử chấp nhận Node blue có SSD **hoặc** green có nhãn `lab.example.com/approved=true`:

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue"]
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["green"]
      - key: lab.example.com/approved
        operator: In
        values: ["true"]
```

Biểu thức:

```text
(pool=blue AND disk=ssd)
OR
(pool=green AND approved=true)
```

Viết nhầm cả bốn biểu thức vào **một term** sẽ yêu cầu Node vừa là blue vừa là green nếu dùng hai biểu thức `In` riêng cho cùng key, khiến quy tắc không có Node phù hợp.

### 6.4. Empty nodeSelectorTerms không phải “không ràng buộc”

Nếu đã khai báo required node affinity nhưng không cung cấp term nào thỏa, bạn không nên suy diễn đó là “chạy mọi Node”. Kubernetes định nghĩa selector rỗng/term rỗng trong ngữ cảnh required theo cách **không khớp Node**; cấu hình có thể bị validation từ chối hoặc khiến Pod không schedule tùy cấu trúc. Nếu muốn không áp đặt required rule, **đừng khai báo nó**.

Ngược lại, nếu hoàn toàn không khai báo `requiredDuringSchedulingIgnoredDuringExecution`, Pod không có bộ lọc required node affinity của trường này, nhưng vẫn chịu các ràng buộc scheduling khác.

## 7. Các toán tử matchExpressions

Mỗi `NodeSelectorRequirement` có:

```yaml
- key: lab.example.com/pool
  operator: In
  values: ["blue", "green"]
```

Các toán tử cơ bản:

| Operator | Ý nghĩa khi đánh giá label | Ví dụ |
|---|---|---|
| `In` | Key tồn tại và giá trị thuộc tập đã liệt kê | `pool In [blue,green]` |
| `NotIn` | Giá trị không thuộc tập đã liệt kê; key không tồn tại cũng có thể thỏa | `pool NotIn [legacy]` |
| `Exists` | Key có tồn tại, không cần so sánh giá trị | `accelerator Exists` |
| `DoesNotExist` | Key hoàn toàn không tồn tại | `maintenance DoesNotExist` |
| `Gt` | Giá trị label được diễn giải thành **số nguyên**, lớn hơn ngưỡng | `capacity-class Gt ["2"]` |
| `Lt` | Giá trị label được diễn giải thành **số nguyên**, nhỏ hơn ngưỡng | `capacity-class Lt ["5"]` |

### 7.1. In

```yaml
- key: lab.example.com/pool
  operator: In
  values: ["blue", "green"]
```

Node phải có key `lab.example.com/pool` và giá trị là `blue` hoặc `green`. Node không có key đó sẽ không khớp `In`.

### 7.2. NotIn

```yaml
- key: lab.example.com/pool
  operator: NotIn
  values: ["legacy"]
```

Một Node có `pool=blue` thỏa yêu cầu vì blue khác legacy. **Node không có key `pool` cũng có thể thỏa `NotIn`** theo semantics Node selector. Đây là bẫy quan trọng nếu bạn định cho phép **chỉ những Node đã được phân loại rõ ràng**.

Nếu phải có key tồn tại **và** giá trị không phải legacy, kết hợp hai biểu thức trong cùng term:

```yaml
matchExpressions:
  - key: lab.example.com/pool
    operator: Exists
  - key: lab.example.com/pool
    operator: NotIn
    values: ["legacy"]
```

Khi đó Node không có key pool sẽ bị loại bởi `Exists`. Tuy vậy, nếu chỉ có hai giá trị hợp lệ blue/green, `In ["blue","green"]` thường rõ ràng hơn whitelist ngầm.

### 7.3. Exists và DoesNotExist

```yaml
matchExpressions:
  - key: lab.example.com/gpu-ready
    operator: Exists
```

Key có mặt, dù giá trị là chuỗi rỗng hoặc không được mô tả bằng một giá trị “true” cụ thể, vẫn được xem là tồn tại. Nếu cần giá trị chính xác, dùng `In`.

```yaml
matchExpressions:
  - key: lab.example.com/decommissioning
    operator: DoesNotExist
```

Node không được mang key `decommissioning`. Nếu Node được đánh dấu key đó sau khi Pod đã chạy, quy tắc `IgnoredDuringExecution` không tự eviction Pod; cần một cơ chế bảo trì/drain riêng.

### 7.4. Gt và Lt

Giả sử tổ chức tự gắn label có giá trị nguyên:

```text
lab.example.com/capacity-class=4
```

Một biểu thức:

```yaml
- key: lab.example.com/capacity-class
  operator: Gt
  values: ["2"]
```

Chỉ khớp khi key tồn tại, giá trị có thể được diễn giải là số nguyên thích hợp và lớn hơn 2. Với `Lt`, logic ngược lại.

Ví dụ giới hạn phía trên cho cùng cách phân lớp Node:

```yaml
matchExpressions:
  - key: lab.example.com/capacity-class
    operator: Lt
    values: ["5"]
```

Node có `capacity-class=4` thỏa `Lt 5`, Node có `capacity-class=5` thì không. Không dùng các toán tử so sánh chuỗi này để thay thế tính toán resource requests của scheduler.

**Lưu ý:** Label **vẫn là chuỗi**, không phải hệ thống đo CPU/memory. Gắn `capacity-class=4` không có nghĩa Node đủ 4 CPU hay 4 GiB RAM; scheduler vẫn xem `resources.requests` và `allocatable`. Các ngưỡng Gt/Lt yêu cầu một giá trị so sánh nguyên đúng format; không dùng `"2Gi"` hoặc `"500m"` như ngưỡng của operator này.

### 7.5. Quy tắc values theo operator

| Operator | values trong YAML |
|---|---|
| `In` và `NotIn` | Danh sách một hoặc nhiều giá trị |
| `Exists` và `DoesNotExist` | Không cần giá trị; để trống hoặc bỏ trường theo schema |
| `Gt` và `Lt` | Một giá trị chuỗi biểu diễn số nguyên |

Không viết `Exists` kèm danh sách so sánh, hoặc `Gt` với nhiều ngưỡng tùy ý. API server validation có thể từ chối manifest sai định dạng.

### 7.6. matchFields: chọn theo Node field

Ngoài `matchExpressions` với labels, Node affinity còn có `matchFields`. Trường thường được hỗ trợ trong ngữ cảnh này là `metadata.name` của Node:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchFields:
        - key: metadata.name
          operator: In
          values: ["worker-01"]
```

**Không xem matchFields như một ngôn ngữ truy vấn tùy ý cho mọi field của Node.** Phạm vi field được scheduler hỗ trợ hạn chế; cần kiểm tra phiên bản/tài liệu cluster. Chọn chính xác một tên Node cũng dễ gây `Pending` khi Node đó bảo trì; ưu tiên nhãn nhóm Node khi nhu cầu mang tính chính sách thay vì định danh một máy duy nhất.

## 8. Preferred node affinity: soft constraint và trọng số

Một Pod có thể muốn chạy trên blue nhưng cho phép green:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: preferred-blue
  namespace: affinity-lab
spec:
  restartPolicy: Never
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
```

Ở đây:

- Node khớp `pool=blue` được tính điểm cho preference.
- Node `pool=green` **không bị loại chỉ vì không khớp**.
- Pod vẫn cần thỏa tài nguyên, taint, storage và điều kiện required khác.
- `weight: 100` là mức trọng số cao cho preference, **không phải xác suất 100%** hoặc lời hứa “luôn chạy trên blue”.

### 8.1. Cấu trúc weight và preference

Một phần tử preferred gồm:

```yaml
- weight: 80
  preference:
    matchExpressions:
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
```

`weight` là số nguyên từ **1 đến 100**, dùng để tính điểm cộng cho Node thỏa phần `preference`. Bên trong preference, logic biểu thức hoạt động như một Node selector term: các biểu thức trong cùng term được AND.

### 8.2. Nhiều preference được cộng điểm

Ví dụ ưu tiên pool blue cao hơn SSD:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 80
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
  - weight: 20
    preference:
      matchExpressions:
        - key: lab.example.com/disk
          operator: In
          values: ["ssd"]
```

Minh họa **điểm affinity thô** trước khi scheduler chuẩn hóa/kết hợp với các plugin khác:

| Node | pool | disk | Match pool blue? | Match SSD? | Điểm đóng góp minh họa |
|---|---|---|---|---|---:|
| A | blue | ssd | Có (+80) | Có (+20) | 100 |
| B | blue | hdd | Có (+80) | Không | 80 |
| C | green | ssd | Không | Có (+20) | 20 |
| D | green | hdd | Không | Không | 0 |

Đây **không phải điểm tổng cuối cùng** của kube-scheduler và không được hiểu là công thức placement tuyệt đối. Scheduler còn các plugin scoring khác và có bước chuẩn hóa theo cấu hình.

### 8.3. Preferred không tạo “đường dự phòng” cho required sai

Xét Pod:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["blue"]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        preference:
          matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["green"]
```

**Node green vẫn bị loại** do required chỉ cho blue. Trọng số preferred-green không thể đưa Node green quay lại tập hợp hợp lệ. Để cho phép cả blue và green nhưng ưu tiên green, required phải cho phép **cả hai**, hoặc bỏ required nếu không cần giới hạn tập Node.

### 8.4. Ưu tiên không thay cho SLA hoặc cấu hình ứng dụng

Một API thích chạy ở Node SSD không nhất thiết sẽ cải thiện latency nếu nguyên nhân nghẽn nằm ở database/network. Một Pod có preferred blue không đồng nghĩa ứng dụng luôn được đặt ở blue, nhất là khi Node blue đang đầy hoặc bị taint.

Vì thế định nghĩa **điều kiện cứng** từ yêu cầu kỹ thuật/tuân thủ thực sự và **điều kiện mềm** từ mục tiêu tối ưu. Đo kết quả qua latency, throughput, error rate, cost và phân bố replica sau triển khai.

## 9. IgnoredDuringExecution: nhãn đổi sau khi Pod chạy

Cả hai tên trường đều có hậu tố `IgnoredDuringExecution`. Hãy đọc theo đúng thời điểm:

```text
T0  Node A có pool=blue
T1  Scheduler gán Pod required-blue vào Node A
T2  Kubelet tạo container; Pod Running
T3  Operator đổi label Node A thành pool=green
T4  Pod cũ KHÔNG tự bị eviction chỉ vì node affinity không còn match
T5  Pod MỚI yêu cầu pool=blue phải được scheduler đánh giá lại
```

**Không có nghĩa Pod cũ sẽ được giữ mãi.** Pod vẫn có thể bị dừng/eviction vì Node failure, taint `NoExecute` không được toleration, resource pressure, API deletion, rollout, lifecycle hoặc lý do khác. Chỉ riêng sự thay đổi label làm mất khớp affinity **không tự kích hoạt dời Pod**.

### 9.1. Một hệ quả quan trọng khi scale hoặc rollout

Một Deployment có hai Pod cũ đang Running trên Node được dán blue. Người quản trị đổi label các Node đó thành green. Các Pod cũ có thể tiếp tục phục vụ; khi HPA scale-up hoặc Deployment rollout:

- Pod mới dùng **Pod template với required-blue**.
- Scheduler không thấy Node nào còn pool=blue.
- Pod mới Pending với `FailedScheduling`.
- Rollout/scale-up có thể không đạt mong muốn, dù Pod cũ trông vẫn khỏe.

Đây là lý do phải xem **trạng thái Node labels hiện tại** khi chẩn đoán rollout thất bại, không chỉ kiểm tra các Pod cũ.

### 9.2. Không có tự tái cân bằng theo preference

Một Pod được đặt ở green do blue đầy. Sau đó blue có tài nguyên trống và mang preference score tốt hơn. Scheduler **không tự chuyển Pod hiện có** sang blue. Nếu cần phân bố lại, phải dùng cơ chế vận hành/controller đã được thiết kế (ví dụ thay Pod có kiểm soát), kết hợp PDB, readiness và dữ liệu.

### 9.3. Không dùng xóa Pod hàng loạt để “học” cơ chế này

Trong lab ta sẽ đổi nhãn Node test và quan sát Pod. Trong production, thay nhãn Node hoặc xóa Pod có thể ảnh hưởng tài nguyên của nhiều nhóm. Với StatefulSet hay workload có PVC, việc di chuyển còn liên quan attach/detach volume, quorum, replication và data consistency; phải dùng runbook phù hợp.

## 10. Affinity tương tác với các ràng buộc scheduling khác như thế nào?

Node affinity chỉ là một phần trong bài toán placement. Một Node cần phù hợp với **tất cả những điều kiện cứng đang áp dụng**.

### 10.1. Node affinity và taint/toleration

**Node affinity** mô tả Pod muốn/chấp nhận chạy trên Node mang nhãn nào.  
**Taint** của Node mô tả Node muốn từ chối những Pod không có toleration tương ứng trong một số tình huống.

Ví dụ Node được gắn:

```bash
# Chỉ minh họa lệnh, không chạy trên Node thật nếu chưa được phê duyệt.
kubectl --context <LAB_CONTEXT> taint node <LAB_NODE_NAME> \
  dedicated=gpu:NoSchedule
```

Pod có required affinity tới nhãn pool=gpu vẫn có thể **bị từ chối** nếu không có toleration cần thiết cho `dedicated=gpu:NoSchedule`.

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["gpu"]
```

Toleration chỉ nói Pod **có thể** chịu được taint; nó **không yêu cầu** scheduler chọn Node có taint đó. Để hướng workload về pool phù hợp, thường cần phối hợp affinity/selector với taint/toleration. Ngược lại, Node affinity cũng không cấp quyền miễn trừ taint.

| Node | pool label | Taint | Pod yêu cầu pool=gpu, không toleration | Có toleration |
|---|---|---|---|---|
| A | gpu | dedicated=gpu:NoSchedule | Không đủ điều kiện | Có thể đủ điều kiện nếu các filter khác đạt |
| B | general | Không | Không đủ điều kiện do affinity | Không đủ điều kiện do affinity |
| C | gpu | Không | Có thể đủ điều kiện | Có thể đủ điều kiện |

Taint `NoExecute` còn có thể ảnh hưởng **Pod đang chạy** nếu không có toleration, khác với semantics `IgnoredDuringExecution` của node affinity. Đây là hai cơ chế độc lập.

### 10.2. CPU, memory và tài nguyên mở rộng

Một Node blue có 8 CPU không có nghĩa luôn chứa thêm Pod yêu cầu 2 CPU. Scheduler so sánh **requests** với phần **allocatable** và các phần tài nguyên đã được yêu cầu; mức CPU đang sử dụng tại một thời điểm không phải phép tính duy nhất cho Filter.

```yaml
containers:
  - name: api
    image: example.invalid/api:1.0
    resources:
      requests:
        cpu: "2"
        memory: 4Gi
```

Trích này chỉ là ví dụ. Nếu các Node blue đều không đủ 2 CPU khả dụng theo số requests đã phân bổ, Pod required-blue có thể `Pending` dù Node green còn nhiều tài nguyên. Preferred-blue có thể dùng green nếu green qua Filter.

Với GPU hoặc accelerator, node affinity có thể giúp chọn **loại pool**, nhưng ứng dụng vẫn phải khai báo extended resource/device requests khi hệ thống cung cấp, kiểm tra driver, plugin và tính tương thích image. Label “gpu=true” không tự cấp thiết bị cho container.

### 10.3. PVC, topology và StorageClass

Một StatefulSet hoặc Pod có PVC ràng buộc vào vùng/Node cụ thể có thể không chạy trên Node bạn muốn dù node affinity match.

Ví dụ:

```text
Pod required: zone-a
PV đã ràng buộc: chỉ dùng được ở zone-b

Kết quả:
  Không có Node vừa thỏa affinity
  vừa thỏa volume topology
```

Với StorageClass `WaitForFirstConsumer`, scheduler và bộ điều khiển volume có thể phối hợp chọn nơi provision PV dựa trên Node phù hợp với Pod. Tuy nhiên, nếu selector quá hẹp hoặc capacity không tồn tại, Pod/PVC vẫn có thể kẹt. Hãy kiểm tra `kubectl describe pod`, `kubectl get pvc,pv,storageclass` và topology của storage thay vì chỉ sửa nhãn Node.

**Không đổi node affinity của database stateful để “ép sang zone khác” mà không hiểu khả năng attach/detach, replication và recovery.**

### 10.4. Pod affinity, anti-affinity và topology spread

Node affinity kiểm tra **nhãn của Node**. Những cơ chế khác giải quyết câu hỏi khác:

| Cơ chế | Đối tượng được so khớp | Tình huống |
|---|---|---|
| Node affinity | Nhãn hoặc field của Node | Chỉ chạy ở pool SSD; ưu tiên Node trong khu vực |
| Pod affinity | Nhãn của các Pod khác trong một topology domain | Muốn chạy gần cache/service cùng nhóm |
| Pod anti-affinity | Nhãn của các Pod khác trong topology domain | Muốn tránh đặt các replica cùng một Node/zone |
| Topology spread constraints | Số lượng Pod khớp selector theo topology | Cân bằng replica giữa Node/zone |
| Taint/toleration | Taint của Node và toleration của Pod | Dành một nhóm Node cho workload phù hợp |

Một Deployment muốn ba replica trải đều nhiều Node có thể cần **topology spread constraints**, không chỉ preferred node affinity. Nếu chỉ tất cả replica “thích blue”, chúng vẫn có thể dồn về một Node blue nếu các điều kiện khác cho phép.

Ví dụ trích PodSpec dùng topology spread để **ưu tiên** phân bố Pod có nhãn `app=web` theo Node:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: web
```

Ở đây `whenUnsatisfiable: ScheduleAnyway` là một **preference** cho độ trải đều, không phải hard filter. Nếu yêu cầu hard, cần hiểu `DoNotSchedule`, `minDomains` và topology domain hợp lệ theo phiên bản. Điều kiện node affinity vẫn được đánh giá phối hợp với topology spread; spread không biến Node bị loại vì required affinity thành hợp lệ.

### 10.5. Khi nhiều điều kiện cứng xung đột

Ví dụ Pod có:

```text
nodeSelector: os=linux
required nodeAffinity: pool=blue
required podAntiAffinity: không cùng hostname với replica khác
topologySpread: không được lệch quá mức cho phép
PVC: zone-a
requests: cpu=2, memory=4Gi
```

Từng quy tắc riêng có thể hợp lý nhưng **giao của tất cả các tập Node hợp lệ có thể rỗng**. Khi đó Pod `Pending` không phải lỗi ngẫu nhiên; chính sách placement phải được đánh giá như một hệ thống điều kiện đồng thời.

### 10.6. Autoscaling không tự loại bỏ ràng buộc không thể đạt

Cluster Autoscaler hoặc công cụ provision Node khác (nếu được cài) chỉ có thể thêm Node phù hợp với cấu hình và giới hạn của node group/provisioner. Nếu required affinity đòi một nhãn không được nhóm Node mới cung cấp, việc scale cluster có thể không giải quyết được.

HPA tăng replicas của Deployment cũng chỉ tạo thêm Pod theo cùng Pod template. Nếu Node affinity bắt buộc quá hẹp, tăng replicas có thể làm nhiều Pod `Pending` hơn. **Đặt nhiều replica không đồng nghĩa tăng capacity hợp lệ**.

## 11. Thiết kế một placement policy bền vững

### 11.1. Phân loại “bắt buộc” và “mong muốn”

Trước khi viết YAML, liệt kê:

| Yêu cầu | Hard hay soft? | Ví dụ triển khai |
|---|---|---|
| OS/architecture tương thích với binary | Thường hard | `nodeSelector kubernetes.io/arch=arm64` khi image chỉ hỗ trợ arm64 |
| Thiết bị phần cứng thật sự cần | Hard | Node affinity tới pool được xác minh + extended resource |
| Phạm vi tuân thủ dữ liệu đã được quy định | Hard nếu chính sách bắt buộc | Label topology đã kiểm soát + policy khác |
| Muốn chi phí thấp hơn | Soft nếu được phép chạy pool khác | preferred affinity |
| Muốn latency tốt hơn | Soft nếu fallback chấp nhận được | preferred affinity + đo kết quả |
| Muốn replica phân bố để tăng availability | Cần cân nhắc hard/soft của topology spread | Topology spread/anti-affinity |
| Chỉ dành Node cho workload được chấp nhận | Kết hợp chính sách | Taint/toleration + affinity + RBAC/admission |

**Quy tắc đặt tên hữu ích:** Label phản ánh thuộc tính Node có thể xác minh, ví dụ `lab.example.com/cpu-family`, `lab.example.com/nodepool` hoặc `lab.example.com/storage-tier`; không gắn nhãn `production-safe=true` nếu không có quy trình đảm bảo ý nghĩa đó.

### 11.2. Chọn pool thay vì Node cố định

Tránh:

```yaml
matchFields:
  - key: metadata.name
    operator: In
    values: ["worker-01"]
```

trừ khi công việc thật sự bị buộc gắn với Node đó. Nếu một Node riêng bảo trì, Pod sẽ kẹt. Ưu tiên:

```yaml
matchExpressions:
  - key: lab.example.com/pool
    operator: In
    values: ["blue"]
```

và bảo đảm **có đủ nhiều Node** trong pool để đáp ứng khả năng sẵn sàng mong muốn. “Pool blue” chỉ là tên phân loại; nếu nó có đúng một Node, đó vẫn là single point of failure về capacity.

### 11.3. Tránh overconstraint

Đặt required khi chỉ có một Node hiện tại thỏa; sau đó thêm required “ssd” và “zone-a” có thể làm tập Node hợp lệ bằng 0. Trước mỗi thay đổi nên trả lời:

1. Có bao nhiêu Node **hiện tại** thỏa điều kiện?
2. Khi một Node hỏng hoặc drain, còn Node dự phòng không?
3. Node mới từ autoscaler có mang nhãn tương ứng không?
4. Có đủ CPU/memory/GPU/PVC capacity cho `maxSurge` của rollout không?
5. Có policy taint, PDB hoặc topology spread làm giảm số Node hợp lệ thêm không?
6. Yêu cầu nào có thể chuyển thành preferred mà vẫn đáp ứng SLO?

### 11.4. Tin cậy và bảo mật của Node labels

Không coi nhãn Node là bằng chứng bảo mật nếu một thành phần không đáng tin có thể tự gắn nhãn đó. Với workload cần vị trí kiểm soát nghiêm ngặt:

- Chỉ cho chủ thể quản lý Node được phép gắn nhãn phân loại nhạy cảm.
- Xem xét Node authorizer và admission plugin `NodeRestriction` cùng các **protected label key** phù hợp để hạn chế kubelet tự đánh dấu Node của nó là đủ điều kiện.
- Dùng cơ chế phân tách Node pool, quyền cloud IAM, admission policy, runtime isolation và network policy tương ứng; **node affinity không phải biện pháp mã hóa hay sandbox**.
- Xem audit của thao tác thay nhãn Node; kiểm tra nhãn thực tế từ nguồn đáng tin.

Một key có dấu `trusted` trong tên không tự trở thành nhãn được bảo vệ. Cần cấu hình thực tế của cluster và quy trình cấp quyền.

### 11.5. Scheduler profile và addedAffinity

Một số cluster có **scheduler profiles** với cấu hình `addedAffinity` cho plugin NodeAffinity. Khi đó scheduler có thể bổ sung ràng buộc mà PodSpec không hiển thị trực tiếp. Nếu Pod `Pending` dù YAML trông đúng và Node có nhãn phù hợp, đội vận hành cần kiểm tra profile/`schedulerName` cùng các plugin scheduling được bật.

Không giả định mọi cluster dùng duy nhất default scheduler có cấu hình giống hệt nhau; cũng không tự chỉnh scheduler production chỉ để giải quyết một Pod thử nghiệm.

## 12. Ví dụ thực tế: bắt buộc pool hợp lệ, ưu tiên SSD

Một hệ thống xử lý dữ liệu chỉ được phép chạy trên hai pool đã được phê duyệt `blue` và `green`. Trong đó, SSD giúp xử lý nhanh hơn nhưng không phải điều kiện bắt buộc.

Trích PodSpec:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue", "green"]
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: lab.example.com/disk
                operator: In
                values: ["ssd"]
        - weight: 20
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
```

Đọc policy theo thứ tự:

1. **Filter:** Node phải có pool là blue hoặc green; Node không dán pool bị loại.
2. **Score:** Nếu Node có disk=ssd, cộng ưu tiên weight 80; nếu blue, cộng thêm weight 20.
3. **Chọn:** Scheduler so sánh các Node hợp lệ theo scoring tổng hợp và gán Pod.
4. **Chạy:** Kubelet tạo container; nhãn có thể thay đổi sau đó mà không tự tái lập lịch Pod hiện hữu.

### 12.1. Bảng kiểm tra policy bằng tay

Giả sử mọi Node có tài nguyên tương đương và không bị taint:

| Node | pool | disk | Pass required? | Điểm affinity thô minh họa |
|---|---|---|---|---:|
| node-a | blue | ssd | Có | 100 |
| node-b | green | ssd | Có | 80 |
| node-c | blue | hdd | Có | 20 |
| node-d | green | hdd | Có | 0 |
| node-e | legacy | ssd | **Không** | Không được Score như ứng viên |
| node-f | Không có key pool | ssd | **Không** | Không được Score như ứng viên |

Không suy ra node-a chắc chắn được chọn, vì scheduler có thể chấm các plugin khác, và Node có thể khác nhau về tài nguyên/thời điểm. Điều bảng chứng minh là **node-e/node-f không thể được cứu bởi ưu tiên SSD**.

### 12.2. Ví dụ sai: kỳ vọng green là fallback nhưng required chỉ blue

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["green"]
```

Policy này **không** dùng green làm fallback. Nếu yêu cầu là “ưu tiên blue, nhưng green vẫn chấp nhận được”, sửa required để cho phép cả hai rồi đặt preferred cho blue, hoặc bỏ required khi không có whitelist bắt buộc.

## 13. Ảnh hưởng đến Deployment, Service và môi trường đa vùng

### 13.1. Deployment rollout

Một Deployment dùng required affinity trong `spec.template.spec.affinity`. Khi Pod template đổi, controller tạo Pod mới; những Pod này cần được scheduler gán Node hợp lệ. Nếu không có capacity đúng pool, rollout có thể bị chặn:

```text
Deployment desired replicas: 4
Old Pods: 4 Ready
New Pods: 2 Pending vì required pool không còn đủ capacity
Rollout: chưa hoàn tất
```

Đừng vội tăng `progressDeadlineSeconds` như cách sửa chính. Cần xem `describe pod`, Events `FailedScheduling`, requests, nhãn Node và các policy placement, cũng như capacity dự trữ cho `maxSurge`.

### 13.2. Service không chọn Node

Service thường định tuyến tới **Pod endpoint** theo selector/EndpointSlice và readiness. Việc Pod được chọn chạy trên Node blue hay green do scheduler quyết định trước đó; Service không trực tiếp thi hành `nodeAffinity`.

Node affinity có thể ảnh hưởng vị trí mạng và latency, nhưng **không thay thế** Service, DNS, NetworkPolicy, Ingress hoặc quy tắc phục vụ request. Nếu API ở green vẫn Ready, Service có thể route tới API đó theo semantics cấu hình.

### 13.3. Zone affinity và high availability

`topology.kubernetes.io/zone` có thể được dùng như label Node:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 50
    preference:
      matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values: ["zone-a"]
```

Đây là ví dụ cú pháp, không có nghĩa mọi cluster có `zone-a`. Nếu yêu cầu DR/availability đòi phân bổ replica giữa các zone, hãy dùng topology spread constraints/anti-affinity và thiết kế availability tương ứng. Chỉ đặt preference cho zone-a có thể khiến quá nhiều Pod cùng zone, làm tăng rủi ro khi zone đó mất kết nối.

### 13.4. Node có taint và vị trí nhạy cảm

Nếu một pool chỉ dành cho workload có quyền, **toleration không phải chứng chỉ truy cập** và label “secure=true” không phải bảo đảm bảo mật. Cần kết hợp RBAC, admission policy, Node isolation, ServiceAccount, Secret handling, NetworkPolicy và kiểm soát lớp hạ tầng, đặc biệt với công việc xử lý dữ liệu nhạy cảm.

## 14. Lab thực hành: required, preferred và thay đổi nhãn Node

Lab này dùng **cluster kind riêng có hai worker Node**, không cần database, PVC hay Secret và chỉ chạy các process `sleep` vô hại. Mục tiêu:

1. Kiểm tra một Pod **required-blue** chỉ được gán vào Node blue.
2. Kiểm tra Pod **required-unmatched** vẫn Pending khi không Node nào thỏa.
3. Quan sát Pod **preferred-blue** có thể chọn Node phù hợp nhưng không cam kết 100%.
4. Kiểm tra Pod **preferred-absent** vẫn có thể chạy khi preference không khớp Node nào.
5. Thử Pod kết hợp **required blue/green + preferred SSD**.
6. Đổi nhãn Node đang chạy required Pod và quan sát **IgnoredDuringExecution**.
7. Khôi phục nhãn để Pod Pending mới được schedule; cuối cùng dọn đúng tài nguyên lab.

**An toàn:** Không sửa nhãn Node cluster dùng chung. Nhãn Node là metadata **cấp cluster**, có thể tác động tới nhiều namespace; trong bài này chỉ dùng cluster kind do chính bạn tạo. Không chạy script thay nhãn trên production để kiểm nghiệm.

### 14.1. Chuẩn bị công cụ và nhận diện cluster

Cần:

- `kubectl` và `kind` tương thích.
- Container engine được kind hỗ trợ (chẳng hạn Docker/Podman theo cách cấu hình).
- Quyền tạo cluster kind local, Namespace, Pod và sửa label của Node trong **cluster lab**.
- Mạng kéo được image `busybox:1.36`, đủ CPU/RAM cho hai worker và control-plane.

Đầu tiên kiểm tra:

```bash
kubectl version --client
kind version
kind get clusters
```

Nếu đã có cluster kind tên `affinity-lab` mà bạn **không chắc quyền sở hữu**, đừng chỉnh hay xóa nó. Hãy tạo một cluster tên khác, rồi thay tất cả tên cluster/context trong ví dụ.

### 14.2. Cấu hình kind có hai worker

Tạo file cục bộ `kind-affinity.yaml` trên máy thực hành:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Chỉ khi cluster `affinity-lab` chưa có và được phép tạo:

```bash
kind create cluster --name affinity-lab --config kind-affinity.yaml

kubectl config get-contexts
kubectl --context kind-affinity-lab cluster-info
kubectl --context kind-affinity-lab get nodes -o wide
```

Trong cấu hình kind phổ biến, hai worker thường có tên:

```text
affinity-lab-worker
affinity-lab-worker2
```

**Hãy xác minh tên thực tế từ `get nodes` trước khi dán nhãn.** Nếu tên khác, thay đúng tên Node được trả về. Không giả định có nhãn zone/region từ cloud provider trên kind.

### 14.3. Gắn nhãn cho hai Node lab

Trong cluster lab đã kiểm tra, dán nhãn worker thứ nhất thành blue + ssd, worker thứ hai thành green + hdd:

```bash
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool=blue lab.example.com/disk=ssd --overwrite

kubectl --context kind-affinity-lab label node affinity-lab-worker2 \
  lab.example.com/pool=green lab.example.com/disk=hdd --overwrite

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk
```

Kỳ vọng:

| Node lab | lab.example.com/pool | lab.example.com/disk |
|---|---|---|
| `affinity-lab-worker` | `blue` | `ssd` |
| `affinity-lab-worker2` | `green` | `hdd` |
| Control-plane | Không gắn nhãn lab | Không gắn nhãn lab |

Nhãn disk=ssd ở đây chỉ là **nhãn giả phục vụ lập lịch**, không cam kết máy vật lý thật có SSD. Trong thực tế, không được dùng nhãn kiểm thử để đưa ra khẳng định phần cứng.

### 14.4. Tạo Namespace chuyên dụng

Kiểm tra namespace:

```bash
kubectl --context kind-affinity-lab get namespace affinity-lab
```

Nếu kết quả là `NotFound` trên đúng cluster sở hữu riêng:

```bash
kubectl --context kind-affinity-lab create namespace affinity-lab
```

Nếu namespace đã có tài nguyên người khác, hãy đổi tên namespace trong **mọi YAML và lệnh**, không apply đè. Các Pod lab sẽ dùng nhãn:

```yaml
app.kubernetes.io/part-of: affinity-lab
```

để dễ lọc/dọn.

### 14.5. Lưu file affinity-pods.yaml

File này tạo **năm Pod** để so sánh. Trong lab, Pod không có controller; chạy `sleep 3600` để bạn có đủ thời gian quan sát. Tất cả container dùng CPU/memory requests thấp và không tự mount token API.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: affinity-required
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: required
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-unmatched
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: required-impossible
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["purple"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-preferred
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: preferred
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-prefer-absent
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: preferred-unmatched
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["purple"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-combined
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: combined
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue", "green"]
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: lab.example.com/disk
                operator: In
                values: ["ssd"]
        - weight: 20
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Phân tích trước khi apply:

| Pod | Điều kiện cứng | Điều kiện mềm | Dự kiến quan sát |
|---|---|---|---|
| `affinity-required` | pool=blue | Không | Chỉ gán Node blue nếu đủ tài nguyên |
| `affinity-unmatched` | pool=purple | Không | Pending vì không có Node purple |
| `affinity-preferred` | Không có required node affinity | Ưu tiên pool=blue, weight 100 | Thường nghiêng về blue khi đủ điều kiện, nhưng không cam kết |
| `affinity-prefer-absent` | Không có required node affinity | Ưu tiên pool=purple, không có Node nào khớp | Vẫn có thể schedule nhờ các filter khác |
| `affinity-combined` | pool=blue hoặc green | Ưu tiên SSD và blue | Chỉ worker blue/green hợp lệ; blue có nhiều điểm affinity hơn |

**Kỳ vọng có điều kiện:** Nếu cluster không thể kéo image hoặc Node hết tài nguyên, Pod có thể chưa Running dù đã được gán. Vì thế sau khi apply phải xem cả cột NODE, Pod phase và Events, không coi mọi chênh lệch so với bảng là lỗi affinity.

### 14.6. Server-side dry-run, diff và apply

Với namespace đã tồn tại:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  apply --dry-run=server -f affinity-pods.yaml -o name

kubectl --context kind-affinity-lab -n affinity-lab \
  diff -f affinity-pods.yaml

# Chỉ thực hiện khi context, namespace và YAML đã được xem lại.
kubectl --context kind-affinity-lab -n affinity-lab \
  apply -f affinity-pods.yaml

kubectl --context kind-affinity-lab -n affinity-lab \
  get pods -l app.kubernetes.io/part-of=affinity-lab -o wide
```

`kubectl diff` có thể trả **exit code 1** để báo có khác biệt, không phải mọi exit code khác 0 đều là lỗi. Server-side dry-run kiểm tra cú pháp/admission, **không bảo đảm scheduler tìm được Node hợp lệ**; vì vậy Pod `affinity-unmatched` có thể qua dry-run nhưng vẫn Pending khi apply thật.

### 14.7. Quan sát required chỉ vào Node blue

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  wait --for=condition=Ready pod/affinity-required --timeout=120s

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

kubectl --context kind-affinity-lab \
  get node affinity-lab-worker \
  -o jsonpath='{.metadata.labels.lab\.example\.com/pool}{"\n"}'
```

**Ghi chú về JSONPath cho label có dấu chấm và dấu gạch chéo:** cú pháp escape trong lệnh cuối có thể phụ thuộc shell và cách dùng JSONPath; nếu không đọc được key, dùng cách dễ kiểm chứng hơn:

```bash
kubectl --context kind-affinity-lab get node affinity-lab-worker \
  -L lab.example.com/pool,lab.example.com/disk
```

Kỳ vọng `affinity-required` nằm trên worker có pool=blue. Nếu nó Pending, xem `describe pod` và Node conditions; nếu Failed do image pull, điều đó không chứng minh Filter chọn sai Node.

### 14.8. Đọc lý do Pod required-unmatched không schedule

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-unmatched -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-unmatched

kubectl --context kind-affinity-lab -n affinity-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Kỳ vọng:

- Pod `affinity-unmatched` ở phase `Pending`.
- Trường `spec.nodeName` trống vì chưa bind.
- Events có thể báo `FailedScheduling`, với nội dung kiểu “node(s) didn't match Pod's node affinity/selector”.

Thông báo cụ thể và số Node có thể khác theo phiên bản/scheduler. Các Node không có pool=purple **không thể trở thành ứng viên chỉ vì còn CPU/RAM**.

Không dùng `kubectl wait --for=condition=Ready` cho Pod này như tiêu chí lab thành công, vì bài thực hành **cố ý tạo một Pod Unschedulable**.

### 14.9. Kiểm tra preference không phải bắt buộc

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-preferred affinity-prefer-absent affinity-combined -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-preferred

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-prefer-absent
```

Hãy ghi lại:

| Pod | Node quan sát thực tế | Có vi phạm quy tắc không? |
|---|---|---|
| `affinity-preferred` | Ghi từ `-o wide` | Nếu không ở blue vẫn có thể hợp lệ vì soft |
| `affinity-prefer-absent` | Ghi từ `-o wide` | Vẫn có thể chạy dù không Node nào có purple |
| `affinity-combined` | Ghi từ `-o wide` | Phải thuộc tập pool blue/green nếu được scheduler gán theo policy |

Đây là điều lab cần chứng minh: **hard rule loại Node, soft rule không loại Node**. Không đòi `affinity-preferred` chắc chắn ở blue trong mọi cluster; khả năng có taint, scoring plugin hoặc điều kiện resource khác có thể thay đổi kết quả.

### 14.10. Thí nghiệm IgnoredDuringExecution: gỡ nhãn sau khi Pod chạy

**Điều kiện trước:** `affinity-required` đã được scheduler gán vào worker có pool=blue, đang `Running` và bạn chắc chắn đây là Node thuộc **kind lab riêng**. Nếu Pod chưa được gán, dừng ở bước chẩn đoán, không gỡ nhãn.

Ghi lại Node của Pod:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk
```

Trên **worker blue của lab**, loại bỏ chỉ key pool:

```bash
# Dấu '-' ở cuối key nghĩa là xóa label đó.
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool-

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required -o wide
```

Kỳ vọng Pod đã bind **tiếp tục ở Node cũ**, vì required rule chỉ được áp dụng tại thời điểm scheduling và có hậu tố `IgnoredDuringExecution`. Nó không tự nhảy sang green, và cũng không bị evict chỉ vì key pool biến mất.

**Không hiểu nhầm** rằng nhãn Node sau đó trở thành “không quan trọng”. Với Pod mới, scheduler phải dùng **trạng thái nhãn hiện tại**; hiện không còn worker nào có pool=blue nếu lab đúng như cấu hình.

### 14.11. Tạo Pod mới khi không còn Node blue

Lưu file `affinity-after-change.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: affinity-after-change
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: after-node-label-removal
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Sau khi xác minh cluster lab và kiểm tra YAML:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  apply --dry-run=server -f affinity-after-change.yaml -o name

kubectl --context kind-affinity-lab -n affinity-lab \
  apply -f affinity-after-change.yaml

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required affinity-after-change -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-after-change
```

Kỳ vọng:

| Pod | Thời điểm được tạo | Trạng thái mong đợi sau khi gỡ label blue |
|---|---|---|
| `affinity-required` | Trước khi gỡ nhãn | Vẫn Running trên worker cũ nếu không có sự cố khác |
| `affinity-after-change` | Sau khi gỡ nhãn | Pending/Unschedulable vì không còn Node blue |

Kết quả này giải thích được tình huống Deployment **Pod cũ còn khỏe nhưng rollout mới không tiến** khi nhãn Node đã thay đổi.

### 14.12. Khôi phục label và quan sát Pod Pending được schedule

Chỉ khôi phục **nhãn của worker lab mà bạn vừa gỡ**:

```bash
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool=blue --overwrite

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-after-change -w
```

Trong điều kiện cluster đủ tài nguyên và image pull hoạt động, scheduler sẽ có một Node blue hợp lệ để gán Pod mới. Dừng watch bằng `Ctrl+C` rồi xác minh:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  wait --for=condition=Ready pod/affinity-after-change --timeout=120s

kubectl --context kind-affinity-lab -n affinity-lab \
  get pods -l app.kubernetes.io/part-of=affinity-lab -o wide
```

Việc Pod chuyển từ Pending sang được bind/Running sau khi khôi phục nhãn là **hành vi đối soát scheduling bình thường**. Không cần sửa bản thân PodSpec trong ví dụ này. Nếu Pod vẫn Pending, cần đọc Events và kiểm tra thêm tài nguyên, taint hoặc các filter khác.

### 14.13. Bài tập biến thể có kiểm soát

Khi đã hiểu kết quả chính, bạn có thể **tạo Pod mới có tên khác** trên chính cluster lab để thử các biểu thức:

- Required `pool In [blue,green]` và `disk In [ssd]` trong cùng term: chỉ worker blue+ssd phù hợp với cấu hình hiện có.
- Hai term OR: một term `pool=blue`, một term `pool=green`: cả hai worker là ứng viên.
- `pool NotIn [blue]`: worker green và Node không có nhãn pool có thể khớp yêu cầu này, trước khi xét taint/tài nguyên.
- `pool Exists` kết hợp `pool NotIn [blue]`: Node không có pool bị loại.
- Preferred `pool=purple`, không required: scheduler có thể chọn một Node khác.

Khi làm biến thể, dùng filename và Pod name **riêng**, kiểm tra bằng server-side dry-run rồi xóa đúng Pod biến thể. Không sửa trực tiếp các Pod đang chạy vì phần lớn PodSpec liên quan scheduling là bất biến sau khi tạo.

### 14.14. Dọn dẹp an toàn

Trước khi xóa, kiểm tra cluster đích:

```bash
kubectl --context kind-affinity-lab cluster-info
kubectl --context kind-affinity-lab -n affinity-lab \
  get pods -l app.kubernetes.io/part-of=affinity-lab
kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk
```

Chỉ khi bạn sở hữu **các Pod từ hai file lab**:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  delete -f affinity-after-change.yaml

kubectl --context kind-affinity-lab -n affinity-lab \
  delete -f affinity-pods.yaml
```

Nếu muốn **giữ lại cluster lab** dùng cho bài khác, có thể xóa đúng các nhãn thử nghiệm bạn đã tự gắn (không xóa nhãn hạ tầng):

```bash
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool- lab.example.com/disk-

kubectl --context kind-affinity-lab label node affinity-lab-worker2 \
  lab.example.com/pool- lab.example.com/disk-
```

Chỉ khi Namespace và cluster thực sự được tạo **riêng cho bài này**, không còn dữ liệu hoặc tài nguyên của người khác:

```bash
kubectl --context kind-affinity-lab delete namespace affinity-lab

# Xóa toàn bộ cluster kind local; thực hiện cuối cùng và chỉ trên cluster sở hữu riêng.
kind delete cluster --name affinity-lab
```

**Cảnh báo:** `kind delete cluster` xóa **cả cluster**, không chỉ namespace lab. Không áp dụng cách dọn dẹp này cho cluster staging/prod hoặc cluster dùng chung.

## 15. Chẩn đoán Pod Pending do scheduling

Khi Pod không có Node, hãy ưu tiên thu thập **bằng chứng từ Pod, Node và scheduler Events** thay vì lập tức bỏ ràng buộc.

### 15.1. Quy trình điều tra từ ngoài vào trong

```mermaid
flowchart TD
    A["Pod Pending"] --> B["Xác minh cluster, namespace, tên Pod"]
    B --> C{"Pod đã có spec.nodeName?"}
    C -->|Chưa| D["describe pod và Events FailedScheduling"]
    C -->|Có| E["Kubelet/runtime, image pull,<br/>volume mount, container startup"]
    D --> F{"Node nào thỏa required affinity?"}
    F -->|Không có| G["Kiểm tra Node labels,<br/>selector, OR/AND, operator"]
    F -->|Có| H["CPU/memory requests,<br/>taints, topology, PVC, policy"]
    G --> I["Sửa nhãn hoặc policy<br/>qua quy trình đã duyệt"]
    H --> I
    E --> J["Chẩn đoán ở Node/runtime<br/>không quy chụp affinity"]
    I --> K["Quan sát lại Pod placement"]
```

Các bước:

1. Xác minh `kubectl config current-context` hoặc dùng `--context` tường minh.
2. Xem `kubectl get pod -o wide`: Node đã gán hay còn trống?
3. Đọc `kubectl describe pod` và Events, đặc biệt `FailedScheduling`.
4. So sánh required affinity và `nodeSelector` với **Node labels hiện tại**.
5. Nếu có Node khớp nhãn, tiếp tục xem taint/toleration, resource requests, PVC, topology, hostPort, scheduler profile.
6. Nếu Pod đã bind Node nhưng Waiting/ContainerCreating, chuyển hướng chẩn đoán kubelet, image, volume hoặc app.
7. Chỉ sửa cấu hình sau khi đã xác định **điều kiện nào không thể thỏa**.

### 15.2. Các lệnh chỉ đọc hữu ích

```bash
kubectl --context <CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o wide

kubectl --context <CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o yaml

kubectl --context <CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <CONTEXT> \
  get nodes -L lab.example.com/pool,lab.example.com/disk

kubectl --context <CONTEXT> \
  describe node <NODE_NAME>
```

Lưu ý `get pod -o yaml` có thể chứa environment/volume references và metadata liên quan hệ thống; không dán nguyên output vào kênh công khai nếu trong PodSpec có thông tin nhạy cảm. `kubectl describe node` cũng có thể lộ metadata nội bộ; chỉ chia sẻ theo chính sách.

### 15.3. Đọc thông báo FailedScheduling

Một Event có thể có nội dung dạng:

```text
Warning  FailedScheduling  default-scheduler
0/3 nodes are available:
3 node(s) didn't match Pod's node affinity/selector.
```

Thông báo này là **ví dụ**, số Node và wording thay đổi theo cluster. Nó gợi ý kiểm tra:

- `nodeSelector` có tồn tại không? Có khóa/giá trị nào sai không?
- Trong `nodeSelectorTerms` bạn muốn OR nhưng đã vô tình dồn biểu thức thành AND không?
- `NotIn` có cho phép Node thiếu key mà bạn không mong muốn không?
- Nhãn Node đã bị thay sau một đợt bảo trì hoặc autoscaling chưa?
- Có nhầm namespace, tên Node, trường `metadata.name` hay label không?

Một thông báo khác:

```text
0/3 nodes are available:
1 Insufficient cpu,
1 node(s) had untolerated taint,
1 node(s) didn't match Pod's node affinity/selector.
```

Trong trường hợp này có **nhiều nguyên nhân Filter khác nhau**. Thay label trên một Node không tự giải quyết tình trạng thiếu CPU trên Node khác hoặc taint không toleration.

### 15.4. Phân biệt FailedScheduling với trạng thái sau binding

| Tình trạng Pod | Phân lớp chẩn đoán đầu tiên |
|---|---|
| `Pending`, `spec.nodeName` trống, FailedScheduling | Scheduler và ràng buộc placement |
| `Pending` nhưng đã có `spec.nodeName` | Image, volume, kubelet/runtime và startup |
| `ImagePullBackOff` | Registry/imagePullSecret/mạng tới registry |
| `CreateContainerConfigError` | PodSpec, ConfigMap/Secret/key, cấu hình tạo container |
| `CrashLoopBackOff` | Process crash, probe, config và restart; không phải bước Filter Node |
| `Running`, `READY 0/1` | Readiness, ứng dụng/network; scheduler đã hoàn thành việc bind |
| `Terminating` | Lifecycle, deletion, finalizers, Node/volume; không phải Node affinity đang tự đẩy Pod |

**Node affinity chỉ giải thích Node nào được xem xét khi scheduling**, không phải mọi nguyên nhân khiến Pod không Ready.

### 15.5. Bảng nguyên nhân thường gặp

| Triệu chứng | Bẫy thường gặp | Hành động đúng |
|---|---|---|
| Required-blue Pending dù green rảnh | Green không nằm trong tập hợp hợp lệ | Chỉ nới hard rule nếu green thật sự an toàn |
| Preferred-blue chạy trên green | Preference không phải bảo đảm placement | Kiểm tra Filter/Score, capacity; không coi là vi phạm API |
| Preferred weight 100 nhưng Node blue không được chọn | Plugin scoring khác hoặc blue không hợp lệ | Đọc Events/Node conditions và hiểu scheduler profile |
| Required OR không khớp Node nào | Nhiều expression được đặt sai trong một term | Rà AND trong term, OR giữa term |
| NotIn match Node không có label | Semantics NotIn cho phép key vắng mặt | Thêm Exists hoặc dùng In whitelist |
| Pod cũ chạy dù nhãn Node đã đổi | IgnoredDuringExecution | Không xóa Pod chỉ vì nhãn không khớp; xem đợt rollout tiếp theo |
| Pod mới Pending sau đổi nhãn | Scheduler đánh giá nhãn hiện tại | Khôi phục/sửa nhãn hoặc policy theo quy trình |
| Node đúng nhãn nhưng Pod Pending | Taint, CPU/memory, PVC, topology, quota/placement | Xem Events đầy đủ |
| PVC chỉ ở zone khác | Storage topology xung đột required zone | Xem PV node affinity/StorageClass, kế hoạch di chuyển dữ liệu |
| Image chỉ hỗ trợ amd64, Pod chạy trên arm64 | Không có hard arch condition/image multiarch | Dùng image tương thích, chọn kiến trúc đúng |
| Scale-up không ra Pod mới | Node pool/autoscaler không cung cấp required label | Kiểm tra template Node pool và capacity |
| Rollout Pending trong khi Pod cũ Ready | Pod template mới/Node labels/capacity thay đổi | So sánh revision, Events, maxSurge và label |
| Có tên pool nhưng không đúng phần cứng | Label không đáng tin/không được đồng bộ | Xây quy trình gắn nhãn từ nguồn kiểm kê |

### 15.6. Không vội chỉnh Production trước khi có bằng chứng

Các biện pháp rủi ro cao:

- Xóa required affinity để “cho Pod chạy đại”.
- Tự dán label giả lên Node sản xuất để đáp ứng scheduler.
- Đổi `nodeName` ép Pod sang máy cụ thể.
- Gỡ taint/cordon của Node bảo trì không có phê duyệt.
- Scale cluster lớn mà chưa kiểm tra giới hạn Node pool, StorageClass và chi phí.
- Force-delete Pod/PVC của StatefulSet để thử lại scheduling.

Những thao tác này có thể vi phạm chính sách dữ liệu hoặc gây mất dữ liệu/downtime. Ưu tiên sửa nguyên nhân gốc và triển khai qua GitOps/CI/CD được review.

## 16. Runbook placement an toàn cho Deployment production

Khi muốn thay node affinity của một Deployment đang chạy, quy trình phù hợp cần tách **thiết kế chính sách**, **xem trước**, **triển khai**, **xác nhận** và **khôi phục**.

### 16.1. Trước khi thay Pod template

1. **Xác minh đích:** context, namespace, workload, owner, môi trường dev/staging/prod và quy trình change approval.
2. **Xác định ràng buộc thật sự:** yêu cầu nào bắt buộc, yêu cầu nào chỉ là tối ưu cost/latency?
3. **Kiểm kê Node:** labels, taints, taint effects, Node Ready/cordon, allocatable và requests hiện hành.
4. **Xem các ràng buộc khác:** CPU/memory, volumes/PVC, topology spread, anti-affinity, scheduler profile và node pool.
5. **Kiểm tra khả năng failover:** nếu một Node/zone bị mất, còn đủ Node hợp lệ cho min replicas và rollout surge không?
6. **Đánh giá phiên bản image:** đúng kiến trúc CPU/OS, driver, binary và security posture của pool đích chưa?
7. **Dự trù cách phục hồi:** có phiên bản Pod template trước, cách rollback và giới hạn của rollback nếu Node labels cũng đã đổi.

### 16.2. Ví dụ Pod template của Deployment

Trích đoạn dưới đây áp dụng cho container ứng dụng Linux có thể chạy ở cả hai pool, ưu tiên blue:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: lab.example.com/pool
                    operator: In
                    values: ["blue", "green"]
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: lab.example.com/pool
                    operator: In
                    values: ["blue"]
      containers:
        - name: api
          image: example.invalid/orders-api:2.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

**Manifest minh họa, chưa dùng được nguyên trạng:** image placeholder không tồn tại và endpoint `/ready` chỉ có ý nghĩa nếu ứng dụng triển khai nó. Nhãn `lab.example.com/pool` phải do quản trị Node chuẩn hóa; không copy tên label lab vào production mà chưa xác minh.

Điều kiện `maxUnavailable: 0` và `maxSurge: 1` yêu cầu còn capacity tạo Pod mới trước khi giảm Pod cũ. Nếu các Node blue/green đầy hoặc Pod mới không Ready, rollout vẫn có thể bị chặn; **maxUnavailable=0 không tự tạo Node mới**.

### 16.3. Review và rollout

Ví dụ cú pháp, **không chạy trực tiếp nếu chưa được phê duyệt trên cluster thật**:

```bash
# Đọc trạng thái trước
kubectl --context <APPROVED_CONTEXT> -n staging \
  get deployment orders-api -o wide

kubectl --context <APPROVED_CONTEXT> \
  get nodes -L lab.example.com/pool

# Kiểm tra manifest đã được review
kubectl --context <APPROVED_CONTEXT> -n staging \
  apply --dry-run=server -f orders-api.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n staging \
  diff -f orders-api.yaml

# Chỉ sau phê duyệt change và điều kiện Go
kubectl --context <APPROVED_CONTEXT> -n staging \
  apply -f orders-api.yaml

kubectl --context <APPROVED_CONTEXT> -n staging \
  rollout status deployment/orders-api --timeout=300s
```

Server-side dry-run kiểm tra schema/admission nhưng **không bảo đảm có Node phù hợp khi scheduler thực thi**. Sau apply, vẫn phải xem Pod Pending, Events, replica readiness và tính đúng đắn nghiệp vụ.

### 16.4. Điều kiện Go/No-go

| Kiểm tra | Go khi | No-go khi |
|---|---|---|
| Node labels | Được gắn từ nguồn quản lý đáng tin, đúng pool | Label chưa chuẩn hoặc lệch giữa cluster |
| Hard affinity | Có đủ Node/capacity trong trạng thái bình thường và khi có sự cố được dự tính | Chỉ một Node hợp lệ, không có phương án dự phòng |
| Soft affinity | Fallback Node được phép về bảo mật/khả năng | Preference lỡ được dùng cho yêu cầu compliance bắt buộc |
| Volume topology | PV/CSI hỗ trợ pool/zone đích | Pod và PV chỉ có thể ở hai zone xung đột |
| Taint/toleration | Pod có toleration đúng khi cần | Node có taint không được toleration |
| Rollout | Có capacity cho surge, readiness ổn | Pod mới Pending hoặc thiếu image/credential |
| Khôi phục | Có template cũ và kế hoạch Node labels/capacity | Chỉ có `rollout undo` nhưng labels đã đổi ngoài Git |

### 16.5. Rollback và phục hồi

`kubectl rollout undo deployment/orders-api` có thể khôi phục **Pod template revision** trước đó khi có revision phù hợp. Nhưng nó không tự phục hồi:

- Các nhãn Node đã bị gỡ hoặc đổi ngoài Pod template.
- Taint, cordon, topology/StorageClass, Node pool hay quyền cloud đã thay.
- Capacity Node đã bị giảm hoặc chuyển sang nhóm khác.

Vì vậy rollback phải có cả **trạng thái hạ tầng/Node labels** cần phục hồi, không chỉ YAML của Deployment. Nếu Pod cũ không còn Node hợp lệ để chạy, rollback template vẫn có thể tạo Pod Pending.

### 16.6. Theo dõi sau thay đổi

Không chỉ kiểm tra `Deployment Ready=3/3`, còn cần:

- Phân bố Pod theo `spec.nodeName` và label pool của Node.
- Thời gian `Pending/Unschedulable` của Pod mới.
- Số lần `FailedScheduling` theo nguyên nhân.
- Thời gian rollout và số Pod Ready/Available.
- SLO ứng dụng: latency, throughput, error rate.
- Resource pressure, CPU throttling, memory/OOM, disk và network.
- Trong đa zone: phân bố replica theo zone và hành vi khi mất một zone.

Một Pod nằm trên Node blue có thể vẫn chậm do nghẽn database; placement đúng chỉ giải quyết phần bài toán mà chính sách đã mô tả.

## 17. Tình huống tổng hợp: pipeline triển khai bị kẹt Pending

Một nhóm triển khai `payment-worker` trên cluster có ba nhóm Node:

```text
pool blue:  2 nodes, dedicated hardware
pool green: 4 nodes, general-purpose
pool batch: 5 nodes, giá thấp hơn
```

Trước đây worker dùng:

```yaml
nodeSelector:
  lab.example.com/pool: blue
```

Sau thay đổi, pipeline đặt node affinity:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["blue"]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        preference:
          matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["green"]
```

Kỹ sư nghĩ green là fallback, nhưng Pod mới vẫn Pending khi blue đầy.

### 17.1. Phân tích sai ở đâu

**Required-blue** loại green và batch khỏi ứng viên. **Preferred-green** chỉ chấm điểm những Node còn sau Filter; vì không có Node green ở tập ứng viên nên preference không đem lại fallback.

Nếu binary worker **thật sự cần dedicated hardware** thì yêu cầu required-blue là đúng; cần thêm capacity blue hoặc giảm requests/đổi kiến trúc có căn cứ, **không nới sang green**.

Nếu worker **chạy được trên green** và chỉ ưu tiên blue về performance, nên chuyển:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue", "green"]
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
```

Tuy nhiên, **chỉ sửa YAML khi đã xác nhận green thật sự tương thích với phần cứng, security và dữ liệu**. Nếu green không đạt yêu cầu, nới điều kiện có thể biến lỗi scheduling thành lỗi nghiệp vụ/bảo mật.

### 17.2. Nếu đã sửa nhưng Pod vẫn Pending?

Kiểm tra:

1. Deployment Pod template mới có thực sự được rollout không?
2. Node green hiện tại có đúng label và `Ready` không?
3. Node green có taint `NoSchedule` không được toleration không?
4. CPU/memory requests của worker có vượt capacity không?
5. Có PV chỉ được mount ở Node blue/zone khác không?
6. Có required pod affinity/topology spread khác hạn chế không?
7. Scheduler profile có thêm điều kiện `addedAffinity` không?
8. Image của worker có hỗ trợ OS/arch của green không?

Một Pod `Pending` có thể có **nhiều nguyên nhân**, và sửa một điều kiện có thể làm lộ điều kiện tiếp theo.

### 17.3. Bài học rút ra

- Required là **hợp đồng khả thi/tuân thủ**; chỉ nới khi đã xác minh an toàn.
- Preferred là **chiến lược tối ưu**; không tạo fallback khi hard filter đã loại Node.
- Rollout/scale-up yêu cầu **capacity thật** ở những Node được phép.
- Phải lưu và kiểm soát **Node label policy** như một phần của hạ tầng, không chỉ Pod template.

## 18. Bài tập tự kiểm tra

### 18.1. Câu hỏi nền tảng

1. Node affinity xem label của đối tượng nào: Node hay Pod?
2. Vì sao `requiredDuringSchedulingIgnoredDuringExecution` là điều kiện hard?
3. Vì sao `preferredDuringSchedulingIgnoredDuringExecution` không phải cam kết placement?
4. Trong `nodeSelectorTerms`, các term được OR hay AND?
5. Các `matchExpressions` trong **cùng một term** được kết hợp ra sao?
6. Khi cùng khai báo `nodeSelector` và required node affinity, Node phải thỏa cái nào?
7. Với `NotIn`, Node không có key được xử lý thế nào? Khi nào nên thêm `Exists`?
8. `Gt` và `Lt` yêu cầu dạng giá trị nào? Chúng có đo CPU/memory thực tế không?
9. `weight: 100` có nghĩa scheduler luôn chọn Node khớp không?
10. Khi Node label đổi sau khi Pod đã chạy, Pod có tự bị eviction chỉ vì affinity không còn khớp không?
11. Taint `NoSchedule` và required affinity tác động độc lập thế nào?
12. PVC ở zone khác có thể làm Node khớp affinity vẫn không khả dụng không?
13. Tại sao HPA tăng replicas không bảo đảm có Pod mới được schedule?
14. Khi Pod `Running` nhưng `READY 0/1`, có nên lập tức quy kết Node affinity không?
15. Vì sao dùng `nodeName` để “sửa” affinity Pending có thể nguy hiểm?

### 18.2. Bài tập tính logic OR/AND

Cho required:

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue"]
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["green"]
```

Xác định Node nào được Filter chấp nhận:

| Node | pool | disk | Có hợp lệ? |
|---|---|---|---|
| A | blue | ssd | ? |
| B | blue | hdd | ? |
| C | green | hdd | ? |
| D | green | ssd | ? |
| E | legacy | ssd | ? |
| F | Không có pool | ssd | ? |

**Đáp án định hướng:** A, C, D hợp lệ vì thỏa (blue AND ssd) OR green. B không đủ SSD; E/F không thuộc pool được phép.

### 18.3. Bài tập điểm ưu tiên

Cho:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 70
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
  - weight: 30
    preference:
      matchExpressions:
        - key: lab.example.com/disk
          operator: In
          values: ["ssd"]
```

Tính điểm affinity thô cho bốn Node: blue+ssd, blue+hdd, green+ssd, green+hdd. Có thể suy ra tuyệt đối Node được chọn không? Vì sao?

**Đáp án định hướng:** 100, 70, 30, 0 điểm thô; **không** thể khẳng định kết quả scheduling khi còn Filter và scoring plugin khác.

### 18.4. Bài tập NotIn

Pod required:

```yaml
- key: lab.example.com/pool
  operator: NotIn
  values: ["legacy"]
```

Có Node không gắn nhãn pool. Pod có thể được gán Node đó không? Viết thêm biểu thức để **bắt buộc key phải tồn tại** và không có giá trị legacy. Nếu tổ chức chỉ chấp nhận blue/green, vì sao `In ["blue","green"]` có thể rõ ràng hơn?

### 18.5. Bài tập thay nhãn sau scheduling

Một Pod required-blue đã chạy trên Node N. Người vận hành gỡ label pool=blue khỏi N:

1. Pod cũ có tự di chuyển sang Node khác không?
2. Pod mới với cùng required-blue có thể gán N ngay sau thay đổi không?
3. Nếu Deployment scale lên, điều gì có thể xảy ra với các replica mới?
4. Taint NoExecute được thêm vào N là cùng loại cơ chế với `IgnoredDuringExecution` không?

### 18.6. Bài tập chọn hard hay soft

Hãy chọn nodeSelector, required affinity, preferred affinity hoặc một cơ chế bổ sung thích hợp:

- Binary chỉ có image arm64, cluster gồm amd64/arm64.
- Workload chạy được ở tất cả Node Linux nhưng muốn ưu tiên SSD.
- Job bắt buộc đặt trên Node được phê duyệt xử lý dữ liệu đặc biệt.
- API cần ba replica phân bố nhiều zone để tăng availability.
- Một Node chuyên dụng có taint NoSchedule, chỉ workload GPU cần vào đó.
- Database PVC chỉ attach được trong một topology cụ thể.

Giải thích tại sao chỉ dùng preferred affinity có thể sai trong một số yêu cầu.

### 18.7. Bài tập sửa YAML

Nhóm muốn cho phép pool blue **hoặc** green nhưng ưu tiên blue. Manifest đang có:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["green"]
```

Hãy sửa để yêu cầu hợp lệ và giải thích ý nghĩa của **hard** và **soft** sau sửa.

### 18.8. Bài tập troubleshooting

Một Pod có Events:

```text
0/4 nodes are available:
1 node(s) didn't match Pod's node affinity/selector,
2 Insufficient memory,
1 node(s) had untolerated taint.
```

Liệt kê ba nhóm nguyên nhân và các lệnh chỉ đọc để điều tra. Có nên xóa required affinity ngay không? Nếu bạn tăng memory limit trong Pod mà giữ nguyên requests, có chắc scheduler sẽ tìm được Node không?

### 18.9. Bài tập thực hành lab

Trên cluster kind riêng đã tạo:

1. Liệt kê nhãn pool/disk của các Node.
2. Kiểm tra `spec.nodeName` của `affinity-required`.
3. Đọc Events `FailedScheduling` của `affinity-unmatched`.
4. Giải thích vì sao `affinity-prefer-absent` vẫn có thể Running.
5. Gỡ nhãn blue ở worker lab sau khi Pod cũ đã chạy; kiểm chứng Pod cũ tiếp tục tồn tại.
6. Tạo Pod required-blue mới sau khi gỡ nhãn; ghi nhận Pending.
7. Khôi phục nhãn blue và quan sát Pod mới được scheduler gán.
8. Dọn file Pod, Namespace, Node labels và cluster đúng phạm vi sở hữu.

### 18.10. Bài tập tình huống production

Một Deployment chỉ chạy trên pool blue. Hạ tầng định loại bỏ toàn bộ blue và thay bằng green. Hãy thiết kế kế hoạch chuyển:

- Khi nào cần chứng minh workload **tương thích** green?
- Có cần chuyển required từ blue sang blue/green trước rồi mới đổi các Node không?
- Có bao nhiêu capacity cho Pod surge/replacement?
- Có taint, PVC/zone, OS/arch hoặc policy nào cản trở?
- Có thời gian quan sát khi Pod mới chạy green trước khi xóa blue không?
- Nếu rollback Deployment, nhãn Node và pool blue phải được phục hồi như thế nào?

**Mục tiêu bài tập:** Không chọn một câu lệnh áp dụng ngay; xây **trình tự thay đổi có điểm dừng và bằng chứng**.

## 19. Tóm tắt nhanh các nguyên tắc

| Khi cần | Chọn cách nào | Điều cần nhớ |
|---|---|---|
| Bắt buộc một bộ key-value bằng nhau | `nodeSelector` | AND tất cả key-value |
| Bắt buộc logic nhóm/phủ định/tồn tại | `requiredDuringSchedulingIgnoredDuringExecution` | OR giữa term, AND trong term |
| Muốn Node được ưu tiên nhưng cho fallback | `preferredDuringSchedulingIgnoredDuringExecution` | Weight 1–100, không cam kết Node đích |
| Bắt buộc và ưu tiên cùng lúc | Cả required và preferred | Filter trước, Score sau |
| Nhiều điều kiện cứng đồng thời | Phối hợp nodeSelector, affinity, taints, resource, PVC, topology | Giao tập Node hợp lệ có thể rỗng |
| Đổi nhãn sau khi Pod đã chạy | Hiểu `IgnoredDuringExecution` | Pod cũ không tự dời; Pod mới dùng nhãn hiện hành |
| Phân bố replica để tăng HA | Topology spread/anti-affinity phù hợp | Node affinity không tự dàn đều replica |
| Yêu cầu bảo mật placement | Trusted labels + RBAC/admission + lớp bảo mật khác | Label không phải sandbox hay xác thực |

## 20. Tổng kết

**Node affinity** giúp Pod diễn đạt yêu cầu đặt trên Node dựa vào **nhãn và một số field được hỗ trợ**. Với `requiredDuringSchedulingIgnoredDuringExecution`, điều kiện là **bắt buộc tại thời điểm scheduling**: Node không khớp bị loại và Pod có thể `Pending` nếu không còn Node hợp lệ. Với `preferredDuringSchedulingIgnoredDuringExecution`, điều kiện là **mục tiêu ưu tiên**: scheduler cộng điểm cho Node khớp nhưng vẫn có thể chọn Node khác khi phù hợp.

Điều cần ghi nhớ khi đọc YAML là **OR giữa các `nodeSelectorTerms`, AND giữa các yêu cầu trong cùng term**, và trọng số preferred chỉ tác động tới scoring sau Filter. `nodeSelector`, taint/toleration, CPU/memory requests, storage topology, Pod affinity/topology spread và scheduler profile có thể kết hợp thành tập ràng buộc lớn hơn. Vì vậy, một Node có đúng label vẫn chưa chắc chạy được Pod.

Hậu tố **`IgnoredDuringExecution`** nhấn mạnh rằng Node affinity không tự eviction hoặc dời một Pod đã chạy khi Node label thay đổi. Các Pod **mới** trong rollout, scale-up hoặc phục hồi lại phải qua scheduler với nhãn hiện hành. Đây là nguồn gốc của nhiều sự cố “Pod cũ còn Running nhưng Pod mới Pending”.

Khi sử dụng Node affinity cho hệ thống thật, hãy **phân biệt hard requirement với soft preference**, duy trì nguồn nhãn Node đáng tin, kiểm kê capacity và ràng buộc storage/network, xác minh context trước mọi mutation, quan sát Events/rollout và có phương án rollback bao gồm cả cấu hình Node pool. Cách làm này giúp triển khai và khắc phục sự cố Kubernetes theo **nguyên tắc trạng thái mong muốn**, an toàn và có bằng chứng.
