# Stabilization window cùng chính sách tăng hoặc giảm số bản sao

Kubernetes có thể tự điều chỉnh số Pod của một Deployment, StatefulSet hoặc workload hỗ trợ `scale` subresource bằng **HorizontalPodAutoscaler (HPA)**. Nhưng nếu cứ tăng số Pod mỗi khi CPU vừa vượt ngưỡng và giảm ngay khi CPU vừa thấp xuống, hệ thống sẽ dễ bị **dao động bản sao (flapping/thrashing)**: Pod mới liên tục khởi động, làm nóng cache, nhận traffic, rồi bị xóa trước khi ổn định. Điều đó làm tăng chi phí, gây gián đoạn kết nối và khiến độ trễ không dự đoán được.

Để điều chỉnh nhịp mở rộng có chủ đích, HPA API `autoscaling/v2` cung cấp `spec.behavior` với hai nhóm chính: **`scaleUp`** và **`scaleDown`**. Mỗi nhóm có thể đặt **stabilization window** để xử lý lịch sử khuyến nghị số bản sao, cùng **scaling policies** để giới hạn tốc độ thay đổi bản sao. Đây là hai cơ chế **khác nhau nhưng bổ sung cho nhau**: một cơ chế làm mượt quyết định, cơ chế còn lại hạn chế số Pod có thể thêm hoặc bớt trong một khoảng thời gian.

Trong chương **Tự động mở rộng** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài học liên hệ HPA với Pod, Deployment, Service, scheduling, metrics, RBAC, autoscaling node, cập nhật workload và xử lý sự cố. Mục tiêu xuyên suốt là vận hành Kubernetes dựa trên **trạng thái mong muốn**, có số liệu đo lường và tránh thay đổi gây tác động ngoài dự kiến.

**Sau bài học, bạn có thể:**

- Giải thích cách HPA tính **`desiredReplicas`** từ CPU, memory, custom hoặc external metrics.
- Phân biệt **điều kiện để scale**, **stabilization window** và **giới hạn tốc độ scale**.
- Cấu hình `behavior.scaleUp`, `behavior.scaleDown` với `stabilizationWindowSeconds`, `policies`, `selectPolicy`.
- Diễn giải đúng policy `Pods`, `Percent`, `periodSeconds` và `Max`, `Min`, `Disabled`.
- Tính ví dụ tăng/giảm số replica có xét history, target, `minReplicas`/`maxReplicas` và rate limit.
- Chọn các cấu hình phù hợp với API stateless, workload có chi phí khởi động cao và hệ thống có tải dao động.
- Thực hành với Deployment/HPA `autoscaling/v2`, tạo tải **có thời hạn** trong namespace riêng, đọc HPA events/conditions và quan sát giảm Pod sau khi dừng tải.
- Phân biệt lỗi metric, Pod Pending, readiness, thiếu CPU request, capacity node và tranh chấp với GitOps/VPA.

## 1. HPA giải bài toán nào trong quá trình điều phối?

HPA là một controller theo dõi metric và **đề xuất số replica** cho workload hỗ trợ `scale` subresource. Nó không trực tiếp chạy container, chọn node hoặc cấp thêm máy chủ.

```mermaid
flowchart LR
    MET["Metrics API / custom metrics / external metrics"] --> HPA["HPA controller"]
    HPA --> SCALE["scale subresource: desired replicas"]
    SCALE --> DEP["Deployment / StatefulSet controller"]
    DEP --> PODS["Tạo hoặc xóa Pod"]
    PODS --> SCHED["Scheduler gán node"]
    SCHED --> KUBELET["Kubelet chạy Pod và readiness"]
    PODS --> SERVICE["Service + EndpointSlice nhận Pod Ready"]
    CAP["Node autoscaler (nếu có)"] -. "Cấp thêm node khi Pod không xếp được, tùy giải pháp" .-> SCHED
```

### 1.1. HPA điều chỉnh replica, không phải tài nguyên CPU của Pod

Nếu Deployment có 3 Pod, mỗi Pod yêu cầu 100m CPU, HPA có thể yêu cầu tăng lên 5 Pod khi metric vượt target. Việc đó **không tăng CPU request của một Pod từ 100m lên 200m**. Thay đổi resource requests/limits theo chiều dọc thuộc cơ chế khác, ví dụ VerticalPodAutoscaler (VPA) nếu nền tảng cài đặt.

Các hệ thống liên quan cần phân biệt:

| Thành phần | Quyết định chính | Không tự bảo đảm |
| --- | --- | --- |
| **HPA** | Muốn bao nhiêu replica theo metric | Có node đủ chỗ, Pod đã Ready hoặc request được phân phối đều |
| **Deployment/StatefulSet** | Tạo/xóa Pod theo số replica mong muốn | Metric làm cơ sở scaling |
| **Scheduler** | Pod được xếp lên node nào | Tự tăng số node |
| **Node autoscaler** | Có thể tăng/giảm node theo nhu cầu/cấu hình hạ tầng | Ứng dụng đạt SLO, Pod vào Ready tức thì |
| **VPA** | Khuyến nghị/điều chỉnh resources của container theo cấu hình | Cấp thêm replica theo traffic |
| **Service/EndpointSlice** | Chọn tập endpoint phục vụ | Pod startup đã xong, scale diễn ra ngay |

**HPA tăng replica ≠ tăng năng lực phục vụ ngay lập tức.** Pod còn phải được schedule, pull image, khởi động ứng dụng, vượt qua readiness probe và được đưa vào đường traffic. Vì vậy việc đặt `scaleUp` nhanh phải đi cùng **capacity planning và startup/readiness behavior**.

### 1.2. Vì sao phải có luật tăng và giảm khác nhau?

Tăng Pod quá chậm gây backlog/latency; tăng quá nhanh có thể tạo thundering herd hoặc làm cạn tài nguyên node. Giảm Pod quá nhanh có thể:

- Hủy các kết nối hoặc request đang chạy nếu thiếu graceful termination.
- Làm cache/connection pool mất nhiệt, đợt tăng tiếp theo phải warm up lại.
- Tạo vòng lặp “giảm → tải trên Pod còn lại tăng → lại tăng”.
- Khiến database/queue/worker tốn nhiều chi phí tạo-hủy hoặc rebalancing.

Do đó các hệ thống thường muốn **scale up tương đối nhanh**, **scale down thận trọng**, nhưng mức độ nhanh/chậm phải dựa trên SLO và đặc tính workload, không dùng một con số cố định cho mọi ứng dụng.

## 2. Từ metric đến số replica đề xuất

Trước khi bàn stabilization, cần hiểu HPA có một **khuyến nghị replica ban đầu** từ metric.

### 2.1. Công thức cơ bản

Với một metric có mục tiêu rõ, công thức khái quát là:

```text
desiredReplicas = ceil(currentReplicas × currentMetricValue / desiredMetricValue)
```

Ví dụ:

- Deployment đang có **4 replica**.
- HPA target CPU utilization **60%** so với CPU request.
- CPU utilization trung bình hiện tại khoảng **120%**.

```text
desiredReplicas = ceil(4 × 120% / 60%)
                = ceil(8)
                = 8
```

Nghĩa là metric CPU **đề xuất 8 Pod**, chưa nói HPA sẽ từ 4 tăng thẳng lên 8 ngay lần reconcile tiếp theo. Khuyến nghị còn phải xét **tolerance, metric có sẵn, min/max, stabilization window và scaling policies**.

### 2.2. Vì sao CPU utilization là tỷ lệ so với `requests.cpu`?

Với resource metric `averageUtilization: 60`, mục tiêu là mức tiêu thụ CPU trung bình bằng khoảng **60% CPU request**, không phải 60% toàn bộ CPU node hay 60% CPU limit.

Ví dụ mỗi Pod khai báo:

```yaml
resources:
  requests:
    cpu: 100m
  limits:
    cpu: 500m
```

Mục tiêu `60%` tương đương khoảng **60m CPU trung bình trên Pod** trong điều kiện đơn giản. Pod có thể sử dụng hơn 100m CPU request nếu node/cgroup cho phép; vì vậy metric utilization **có thể vượt 100%**. HPA không coi `120%` là lỗi cú pháp.

Nếu container liên quan **không có CPU request phù hợp**, HPA có thể không tính được utilization metric và báo tình trạng không tính được replica mong muốn. Đặt CPU limit mà thiếu CPU request **không giải quyết đúng bài toán**.

### 2.3. Tolerance tránh phản ứng với nhiễu nhỏ

Metric dao động quanh target không nên khiến replica thay đổi liên tục. HPA có cơ chế **tolerance**: nếu tỷ lệ current/desired đủ gần 1 thì controller thường giữ số replica hiện tại.

Ví dụ target 60%, metric đo được 62% hoặc 58% có thể nằm trong vùng không cần scale theo tolerance thực tế của cluster.

**Không hard-code “cứ vượt 60% là phải tăng ngay”.** Mức tolerance, chu kỳ reconcile và những tùy chọn cấu hình tùy phiên bản/control plane. Cần đọc trạng thái và metric thực tế của HPA, không suy ra chỉ từ một mẫu CPU của `kubectl top`.

### 2.4. Nhiều metric: lấy đề xuất lớn nhất

Khi HPA theo dõi CPU **và** một metric queue depth:

```text
CPU đề xuất:         5 replica
Queue metric đề xuất: 9 replica
             HPA xem xét 9 replica
```

HPA tính desired replica từ mỗi metric có khả năng sử dụng và thường chọn **giá trị lớn nhất**. Như vậy nó có thể tăng Pod để đáp ứng một metric đang áp lực dù metric khác thấp.

Khi một số metric lỗi và các metric còn lại **đề xuất giảm**, HPA có thể **bỏ qua downscale** để tránh giảm Pod dựa trên thông tin thiếu. Nếu một metric hợp lệ đề xuất tăng, HPA vẫn có thể tăng theo giá trị đó. Kết quả cần xem trong **HPA conditions/Events**, không chỉ nhìn metric thấp.

### 2.5. Pod chưa Ready và dữ liệu metric thiếu

HPA xử lý một số Pod **chưa Ready**, đang khởi động, đang được xóa hoặc thiếu metric một cách thận trọng theo loại metric. Với CPU, controller có các khoảng thời gian cấu hình liên quan Pod readiness/initialization để tránh đọc spike CPU khởi động như một tín hiệu tải ổn định.

Hệ quả:

- Khi Pod vừa được tạo, có thể chưa có metric nên scaling **không phản ứng đúng như phép tính lý thuyết tức thì**.
- Metric bị thiếu có thể được xem xét theo hướng giảm rủi ro scale quá mức.
- Một `kubectl top pods` chụp tại một thời điểm **không nhất thiết trùng số liệu/tập Pod HPA đã dùng** ở lần reconcile.

Stabilization window **không thay thế** cơ chế xử lý metric thiếu và Pod chưa Ready.

## 3. Khai báo `behavior` trong `autoscaling/v2`

HPA `autoscaling/v2` có cấu trúc:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: example-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: example-api
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 50
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
        - type: Percent
          value: 25
          periodSeconds: 60
```

Đây là **mẫu giảng giải**, chỉ hoạt động sau khi có Deployment `example-api`, CPU requests phù hợp, Metrics API và môi trường cho phép HPA. `minReplicas=2` và `maxReplicas=12` là ranh giới số Pod mà HPA được phép yêu cầu.

### 3.1. Từng trường có trách nhiệm riêng

| Trường | Ý nghĩa | Không nên nhầm thành |
| --- | --- | --- |
| `behavior.scaleUp` | Cách làm mượt và giới hạn tăng replica | Điều kiện metric phải tăng |
| `behavior.scaleDown` | Cách làm mượt và giới hạn giảm replica | Chỉ định Pod cụ thể phải bị xóa |
| `stabilizationWindowSeconds` | Khoảng lịch sử khuyến nghị được xét để tránh dao động | Thời gian Pod bắt buộc phải sống; fixed cooldown |
| `policies[].type: Pods` | Giới hạn theo số replica tuyệt đối trong period | Số replica cuối cùng của workload |
| `policies[].type: Percent` | Giới hạn theo tỷ lệ phần trăm replica trong period | Phần trăm CPU target |
| `policies[].value` | Mức thay đổi tối đa của loại policy đó | Giá trị metric hiện tại |
| `policies[].periodSeconds` | Cửa sổ thời gian xét thay đổi replica cho policy | Chu kỳ lấy mẫu metric hoặc delay cố định |
| `selectPolicy: Max` | Chọn chính sách cho phép thay đổi **mạnh nhất** trong nhóm | Lấy max replica đề xuất từ metric |
| `selectPolicy: Min` | Chọn chính sách cho phép thay đổi **ít nhất** trong nhóm | Đảm bảo replica không giảm quá `minReplicas` |
| `selectPolicy: Disabled` | Tắt scaling theo hướng được cấu hình | Dừng hoàn toàn HPA hoặc dừng lấy metrics |

**`scaleUp` và `scaleDown` là hai cấu hình độc lập.** Có thể cho tăng nhanh nhưng giảm chậm; không buộc tốc độ tăng và giảm phải đối xứng.

### 3.2. Khi không khai báo behavior

Kubernetes có các giá trị mặc định cho HPA scaling behavior. Trong cấu hình thường gặp:

- **Scale up** có stabilization window mặc định **0 giây**.
- **Scale down** có stabilization window mặc định thường **300 giây (5 phút)**, liên quan cấu hình của HPA controller.
- Các rate policy mặc định có thể cho tăng tối đa theo **4 Pods hoặc 100%** trong mỗi khoảng **15 giây**, chọn mức lớn hơn; giảm mặc định có thể cho thay đổi mạnh hơn, nhưng stabilization down ngăn giảm tức thì.

Các giá trị mặc định cần được kiểm tra theo **phiên bản Kubernetes và cài đặt controller manager** của cluster. **Đừng thay toàn bộ behavior chỉ để lặp lại mặc định** nếu chưa có yêu cầu sản phẩm/SLO; nhưng hãy khai báo tường minh khi cần một hợp đồng vận hành có thể review.

## 4. Stabilization window hoạt động như thế nào?

**Stabilization window xử lý lịch sử các giá trị replica được HPA khuyến nghị**, thay vì tin hoàn toàn vào một lần đo metric mới nhất.

### 4.1. Scale down: dùng khuyến nghị lớn nhất trong cửa sổ

Khi cần giảm, HPA thường xét các khuyến nghị gần đây trong `scaleDown.stabilizationWindowSeconds` và lấy **giá trị lớn nhất** trong cửa sổ để tránh giảm quá sớm sau một đợt tải cao.

Giả sử HPA đang có **8 replica**, cửa sổ scale-down dài **300 giây**; các khuyến nghị quan sát được:

| Thời điểm minh họa | Replica được metric khuyến nghị | Ghi chú |
| --- | ---: | --- |
| 10:00 | 8 | Vừa hết đợt tải |
| 10:01 | 7 | CPU bắt đầu giảm |
| 10:02 | 4 | CPU thấp rõ rệt |
| 10:03 | 3 | Tải thấp tiếp |

Tại 10:03, nếu lịch sử trong 300 giây vẫn chứa khuyến nghị **8**, kết quả stabilization có thể là **8** thay vì giảm thẳng xuống **3**.

```text
Các khuyến nghị trong window: [8, 7, 4, 3]
scaleDown stabilization → max = 8
                       → chưa yêu cầu giảm từ 8
```

Sau khi khuyến nghị lớn **8** nằm ngoài cửa sổ thời gian, controller có thể xét các khuyến nghị mới hơn và giảm theo rate policy nếu metric tiếp tục cho thấy tải thấp. Đây là lý do scale down có thể xuất hiện như **độ trễ có chủ đích** sau một spike.

**Không diễn giải `300` thành “đợi đúng 300 giây kể từ lúc tôi xóa Pod load, rồi giảm đúng một lần”.** HPA ghi lịch sử khuyến nghị theo các lần reconcile; thời điểm khuyến nghị đầu/giữa/cuối, metrics latency, lỗi metric và các limit khác quyết định diễn biến thực.

### 4.2. Scale up: cửa sổ 0 nghĩa là không giữ lịch sử để làm chậm

Khi `scaleUp.stabilizationWindowSeconds: 0`, HPA không cố dùng lịch sử đề xuất cũ thấp hơn để chặn một khuyến nghị tăng hiện tại. Điều này hữu ích cho API latency-sensitive cần phản ứng nhanh.

Nếu cấu hình một **scale-up stabilization window dương**, logic làm mượt có thể chọn **khuyến nghị thấp nhất** trong khoảng lịch sử gần đây để tránh phản ứng với các spike tăng ngắn.

Ví dụ lý thuyết:

```text
Các khuyến nghị scale-up trong window: [5, 8, 12]
scaleUp stabilization → min = 5
```

Đây là ví dụ riêng minh họa phép lựa chọn trong lịch sử. Khuyến nghị còn phải chịu `currentReplicas`, min/max và rate policies; **không được khẳng định mọi lần HPA sẽ tăng chính xác tới 5** khi trạng thái hiện tại khác. Scale-up stabilization dài có thể làm chậm xử lý tải cao; không bật chỉ vì “đối xứng” với scale-down.

### 4.3. Window không phải cooldown timer đơn giản

| Stabilization window | Cooldown cố định thông thường |
| --- | --- |
| Xét **tập khuyến nghị replica** trong khoảng quá khứ | Chờ khoảng thời gian kể từ một sự kiện |
| Scale down giữ giá trị **cao nhất** gần đây | Có thể cấm mọi lần scale tiếp cho đến hết thời gian |
| Scale up có thể giữ giá trị **thấp nhất** gần đây | Không nhất thiết xét xu hướng metric |
| Kết quả biến đổi theo lịch sử recommendation | Kết quả gắn với timer sự kiện |

HPA còn có **rate policy** riêng cho tốc độ. Vì vậy thông báo “đã chờ window rồi mà chỉ giảm một Pod” thường không phải bug: **rate limit hoặc nhu cầu metric hiện tại** có thể chỉ cho phép giảm ít.

### 4.4. Tác động tới workload có cache/connection pool

Scale-down stabilization dài có thể hữu ích nếu:

- Traffic có spike ngắn mỗi vài phút.
- Pod cần warm-up cache hoặc tạo connection pool tốn tài nguyên.
- Gỡ Pod liên tục gây request retry hoặc mất khả năng duy trì session.
- Đợt load mới thường đến ngay sau khi một đợt load cũ kết thúc.

Đánh đổi là giữ Pod nhàn rỗi lâu hơn, tăng chi phí CPU/memory. Hãy so sánh **chi phí giữ replica** với **độ trễ/độ không ổn định khi scale lại**, không luôn chọn window dài nhất.

## 5. Scaling policy: `Pods`, `Percent` và `periodSeconds`

Stabilization quyết định khuyến nghị có ổn định không; **scaling policy** giới hạn có thể thay đổi **bao nhiêu replica trong một khoảng thời gian**.

### 5.1. Policy `Pods`

```yaml
policies:
  - type: Pods
    value: 2
    periodSeconds: 60
```

Ý nghĩa: tối đa mức thay đổi **2 replica theo policy này** trong một cửa sổ **60 giây**, theo lịch sử scale event mà HPA controller theo dõi.

Ví dụ đơn giản, chưa có scale event gần đây:

```text
Hiện tại: 4 replica
Metric đề xuất: 10 replica
Scale-up policy Pods: +2 trong 60s
→ Ở thời điểm xét, rate policy có thể giới hạn tăng từ 4 lên 6
```

**Đừng coi `periodSeconds: 60` là một cron timer buộc chờ tròn 60 giây giữa mọi lần scale.** Controller chạy reconcile theo chu kỳ riêng và kiểm tra tổng thay đổi trong khoảng lịch sử của policy.

### 5.2. Policy `Percent`

```yaml
policies:
  - type: Percent
    value: 50
    periodSeconds: 60
```

Policy này giới hạn thay đổi theo **tỷ lệ replica** trong period. Ở trạng thái 4 replica, tăng 50% tương đương khoảng **2 replica**. Ở trạng thái 12 replica, 50% tương đương khoảng **6 replica**, trước khi xét `maxReplicas` và các ràng buộc khác.

Cách làm tròn số Pod phải tuân theo thuật toán của controller; khi làm ví dụ có số lẻ, đừng suy ra quyền thêm/bớt một phần Pod. Khi vận hành, hãy kiểm tra **giới hạn replica nguyên thực tế** từ HPA status/Events.

### 5.3. Vì sao thường kết hợp cả Pods lẫn Percent?

Một giới hạn **số Pod tuyệt đối** kiểm soát các đợt tăng/giảm nhỏ. Một giới hạn **Percent** tỷ lệ theo quy mô workload.

Ví dụ:

```yaml
scaleUp:
  selectPolicy: Max
  policies:
    - type: Pods
      value: 2
      periodSeconds: 60
    - type: Percent
      value: 50
      periodSeconds: 60
```

Nếu current=4 và metric đề xuất 10:

```text
Pods policy:    +2 trong 60 giây
Percent policy: +50% × 4 = +2 trong 60 giây
Max            = mức tăng cho phép +2
                → tối đa 6 replica trong ví dụ đơn giản
```

Nếu current=12 và target metric đề xuất 22, trước khi xét `maxReplicas`:

```text
Pods policy:    +2
Percent policy: +50% × 12 = +6
Max            = mức tăng cho phép +6
                → tối đa khoảng 18 replica
```

Các ví dụ giả định **chưa có scale event nằm trong các period tương ứng**. Nếu mới tăng 2 Pod vài giây trước, quyền tăng còn lại sẽ ít hơn. `minReplicas`/`maxReplicas` và stabilization vẫn phải được áp dụng.

### 5.4. Scale down với policy khác scale up

Ví dụ:

```yaml
scaleDown:
  stabilizationWindowSeconds: 300
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
    - type: Percent
      value: 25
      periodSeconds: 60
```

Khi có **8 replica**, metric ổn định đề xuất **3**, cửa sổ stabilization không còn giữ recommendation cao và chưa có scale event gần đây:

```text
Pods policy:         giảm tối đa 1 Pod
Percent policy:      25% × 8 = 2 Pod
selectPolicy: Min → giảm chậm hơn, tối đa 1 Pod
                    → từ 8 xuống khoảng 7 replica ở lần thay đổi đó
```

`selectPolicy: Min` làm giảm **mức thay đổi cho phép** khi có nhiều policy, không có nghĩa “chọn `minReplicas`” và cũng không phải min của các metric target.

### 5.5. Policy không tự tạo nhu cầu scale

Nếu metric đề xuất **giữ 6 replica**, một policy cho phép tăng 50% **không làm HPA tự tăng lên 9**. Policy là **giới hạn**, không phải mục tiêu.

Tương tự, nếu metric đề xuất 4 nhưng `minReplicas=5`, HPA không được giảm xuống 4 chỉ vì `scaleDown` cho phép giảm 2 Pod. Ranh giới min/max luôn tham gia quyết định.

## 6. `selectPolicy`: `Max`, `Min` và `Disabled`

### 6.1. `Max` — chọn mức thay đổi mạnh nhất

```yaml
scaleUp:
  selectPolicy: Max
  policies:
    - type: Pods
      value: 4
      periodSeconds: 60
    - type: Percent
      value: 100
      periodSeconds: 60
```

Khi scale up, `Max` chọn giới hạn cho phép thêm nhiều Pod hơn trong hai policy sau khi xét lịch sử event. Với 3 replica, `Pods +4` mạnh hơn `Percent +100%=+3`. Với 10 replica, `Percent +100%=+10` mạnh hơn `Pods +4`.

**Dùng `Max` khi workload cần phản ứng nhanh với tải tăng và hạ tầng có dự phòng hoặc node autoscaling đủ năng lực.** Nếu Pod khởi động rất nặng, `Max` có thể tạo burst khó kiểm soát.

### 6.2. `Min` — chọn mức thay đổi nhỏ nhất

```yaml
scaleDown:
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
    - type: Percent
      value: 20
      periodSeconds: 60
```

`Min` thường hữu ích để **giảm từ từ**, tránh xóa nhiều replica cùng lúc. Với scale up, `Min` cũng hợp lệ nếu ứng dụng không chịu được burst khởi động, nhưng có thể gây thiếu capacity trong traffic spike.

### 6.3. `Disabled` — khóa một hướng scale

```yaml
# Mảnh behavior riêng, không phải manifest độc lập
behavior:
  scaleDown:
    selectPolicy: Disabled
```

Ví dụ dùng để **tạm vô hiệu hóa giảm replica** khi điều tra một sự cố, hoặc trong một khoảng migration cần bảo toàn capacity. HPA vẫn có thể scale up nếu nhóm `scaleUp` cho phép.

Ngược lại:

```yaml
behavior:
  scaleUp:
    selectPolicy: Disabled
```

vô hiệu hóa hướng tăng, **rất nguy hiểm nếu nhu cầu tải có thể vượt năng lực hiện tại**. `Disabled` không dừng controller, không bảo đảm trạng thái replica đứng yên khi những controller/operator khác thay đổi target.

**Dùng khóa hướng scale như một thay đổi có chủ sở hữu và thời hạn**, không để tồn tại vô thời hạn sau incident. Cần alert nếu `scaleUp` hoặc `scaleDown` bị vô hiệu hóa khác với baseline đã duyệt.

### 6.4. Bảng ý nghĩa theo hướng

| Hướng | `selectPolicy: Max` | `selectPolicy: Min` | `selectPolicy: Disabled` |
| --- | --- | --- | --- |
| `scaleUp` | Tăng **nhanh hơn** trong tập policy | Tăng **chậm hơn** | Không tăng qua HPA behavior |
| `scaleDown` | Giảm **nhanh hơn** trong tập policy | Giảm **chậm hơn** | Không giảm qua HPA behavior |

**Điểm dễ nhầm:** chữ **Max** không có nghĩa tăng ở cả hai hướng; nó có nghĩa **chọn mức thay đổi lớn hơn** của các policy. Với `scaleDown`, thay đổi lớn hơn là **bớt nhiều Pod hơn**.

## 7. Mối quan hệ giữa khuyến nghị, stabilization và rate limit

Một cách tư duy hữu ích:

```text
Metrics API
     ↓
desired replica thô từ từng metric
     ↓
Kết hợp metrics + tolerance + missing/NotReady adjustments
     ↓
Ràng buộc minReplicas / maxReplicas
     ↓
Stabilization theo lịch sử khuyến nghị (scaleUp/scaleDown)
     ↓
Rate policies theo lịch sử thay đổi replicas
     ↓
HPA gửi yêu cầu cập nhật scale subresource
     ↓
Workload controller tạo/xóa Pod; Scheduler/Kubelet xử lý
```

Sơ đồ mang tính **khái niệm** để học; chi tiết thứ tự chuẩn hóa trong HPA controller có thể khác theo phiên bản. Đừng dùng sơ đồ như pseudocode chính xác cho từng nhánh lỗi trong source code Kubernetes.

### 7.1. Ví dụ tăng: giới hạn tốc độ dù metric muốn tăng mạnh

Giả sử:

- `currentReplicas=4`, `minReplicas=2`, `maxReplicas=12`.
- CPU target `60%`, CPU trung bình `120%` → công thức đề xuất **8**.
- `scaleUp.stabilizationWindowSeconds=0`.
- Policy `Pods +2/60s` và `Percent +50%/60s`, chọn `Max`.
- Chưa có scale event trong 60 giây gần đây.

```text
Metric đề xuất:            8
Ranh giới min/max:         2..12 → vẫn là 8
Stabilization scale-up:   0 giây → không giữ khuyến nghị cũ
Rate limit scale-up:      +2 → tối đa 6 từ mốc 4
Kết quả thay đổi gần nhất: có thể tăng từ 4 lên 6
```

HPA **không đảm bảo** 6 Pod Ready ngay lập tức; một số Pod mới còn Pending hoặc chưa Ready. Sau đó controller tiếp tục quan sát metric và lịch sử scale event để quyết định lần scale tiếp.

### 7.2. Ví dụ giảm: window ngăn trước, policy giới hạn sau

Giả sử:

- `currentReplicas=8`; metric mới đề xuất **3**.
- `scaleDown.stabilizationWindowSeconds=300`.
- Còn khuyến nghị **8** trong 300 giây gần đây.
- Policy giảm `Pods 1/60s`, `Percent 25%/60s`, chọn `Min`.

```text
Metric hiện tại đề xuất:     3
Lịch sử còn giữ 8:          stabilization giữ 8
Rate policy:                không có yêu cầu giảm lúc này
Replica có thể giữ ở:       8
```

Sau khi khuyến nghị cao hết hiệu lực, giả sử stabilization còn đề xuất **3**:

```text
Metric/stabilization:       muốn giảm từ 8 → 3
Giảm theo Pods:             tối đa -1
Giảm theo Percent:          tối đa -2
selectPolicy Min:           -1
Replica đợt giảm đầu:       khoảng 7
```

Các lần giảm tiếp theo phụ thuộc period, scale events và metric mới. **Window 300 giây không có nghĩa mỗi lần giảm 1 Pod phải chờ thêm 300 giây**; hai cơ chế lịch sử khuyến nghị và lịch sử scale event vận hành khác nhau.

### 7.3. Tại sao mô phỏng chỉ từ CPU có thể không trùng thực nghiệm?

Trong cluster thật còn có:

- Delay thu thập metric từ Metrics Server/adapter.
- HPA reconciliation period.
- CPU missing metrics và Pod chưa Ready.
- Sai lệch đồng hồ/metric windows và tolerance.
- Nhiều metric cùng lúc.
- Min/max replicas, quota, rollout, Pod Pending và số replica trong `scale.status`.
- Rate events của các lần scale trước nằm trong `periodSeconds`.

Vì vậy trong runbook hãy lưu **metric, HPA spec/status, conditions và Events**, không chỉ ghi “CPU = 120%, phải có 8 Pod”.

## 8. Chọn stabilization theo mục tiêu dịch vụ

Không có một bộ giá trị HPA behavior tối ưu cho mọi loại workload.

### 8.1. API stateless, latency nhạy cảm

Đặc tính:

- Tải có thể tăng đột ngột.
- Pod khởi động nhanh, readiness ổn định.
- Giảm Pod quá nhanh dễ tạo spike trở lại.

Gợi ý thử nghiệm:

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Max
    policies:
      - type: Pods
        value: 4
        periodSeconds: 60
      - type: Percent
        value: 100
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    selectPolicy: Min
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
      - type: Percent
        value: 25
        periodSeconds: 60
```

Đây là **ứng viên cấu hình**, không phải khuyến nghị production mặc định. Nếu node chưa có capacity dự phòng, tăng quá nhanh có thể gây Pod Pending và áp lực lên registry/CNI.

### 8.2. Worker/batch có startup đắt

Ví dụ worker cần tải mô hình lớn hoặc warm cache vài phút. Tăng Pod nhanh quá có thể khiến hệ thống lưu trữ và mạng cùng bị bão tải.

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 30
    selectPolicy: Min
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
      - type: Percent
        value: 25
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 600
    selectPolicy: Min
    policies:
      - type: Pods
        value: 1
        periodSeconds: 120
```

Ứng viên này ưu tiên giảm burst khởi động, nhưng **scale-up stabilization 30 giây có thể khiến backlog tăng trước khi có Pod mới**. Chỉ dùng khi queue SLO/processing deadline chấp nhận và có đủ quan sát.

Nếu workload là **Job/CronJob**, HPA trực tiếp trên Deployment giả lập worker không luôn là mô hình tốt nhất. Các giải pháp event/queue-driven scaling có thể phù hợp hơn, nhưng phải xem khả năng nền tảng và logic xử lý idempotent.

### 8.3. Ứng dụng chi phí cao, tải khá ổn định

Nếu mỗi replica rất tốn RAM nhưng khởi động nhanh:

- Đặt `minReplicas` đủ bảo vệ availability.
- Dùng downscale window ngắn hơn sau khi đã kiểm chứng **không gây churn**.
- Có thể giảm nhanh hơn với `selectPolicy: Max`, nhưng tránh loại bỏ quá nhiều backend đang xử lý request.
- Kiểm tra SLO, graceful shutdown, PDB và thời gian connection draining.

**Giảm chi phí không phải lý do đủ để bật `scaleDown.stabilizationWindowSeconds: 0`** ngay trên production. Cần chạy traffic replay/load test, so sánh lỗi 5xx, latency và số lần tạo/xóa Pod.

### 8.4. Một vài tiêu chí định lượng

Để chọn giá trị thực tế, thu thập:

| Chỉ số | Giúp quyết định gì? |
| --- | --- |
| Peak requests/s và độ dốc tăng | Cần scale-up nhanh tới mức nào |
| CPU/memory trên mỗi Pod khi ổn định | Metric target, requests và safe headroom |
| Thời gian từ tạo Pod đến Ready | Tốc độ tăng replica có tạo capacity kịp không |
| Thời gian warm-up cache/model | Có nên ổn định scale-down lâu hơn không |
| Request duration, connection draining | Giảm replica có thể làm mất request không |
| Số lần HPA scale mỗi giờ | Có flapping hoặc policy quá nhạy không |
| Hàng đợi và deadline | CPU có đại diện đúng tải nghiệp vụ không |
| Node provisioning time/quota | HPA tăng replica có bị scheduler chặn không |
| Chi phí Pod-minute và error budget | Cân bằng giữ capacity và giảm chi phí |

## 9. Những điều kiện bắt buộc trước khi tinh chỉnh `behavior`

### 9.1. Metrics API và CPU requests

Đối với HPA CPU resource metric, cluster phải có API metrics phù hợp (thường qua **Metrics Server**) và Pod cần **CPU requests**. Kiểm tra:

```bash
kubectl get apiservices | grep metrics.k8s.io
kubectl top nodes
kubectl top pods -A
```

Các lệnh chỉ mang tính chẩn đoán; tài khoản namespace có thể bị hạn chế quyền xem toàn cluster. Nếu dùng PowerShell, dùng `Select-String` thay `grep`.

Nếu `kubectl top` báo metrics API unavailable, **đừng bắt đầu bằng sửa stabilization window**. HPA cần metric để tính recommendation. Chỉ khi pipeline metrics hoạt động ổn định mới đánh giá đúng behavior.

### 9.2. Readiness và startup behavior

Một Pod mới cần vượt qua:

```text
Pod created
  → Scheduled
  → ImagePull
  → ContainersStarted
  → Startup/readiness probes
  → Pod Ready
  → EndpointSlice đưa Pod vào tập backend dùng được
```

Nếu readiness probe báo Ready quá sớm, Service có thể gửi traffic tới ứng dụng chưa warm-up. Nếu probe quá chặt hoặc timeout sai, HPA tạo thêm Pod nhưng chúng không vào phục vụ. `scaleUp` nhanh cũng **không chữa** tình trạng ứng dụng không thể Ready.

Đặc biệt, với CPU autoscaling, spike CPU lúc startup có thể làm metric không đại diện cho tải khách hàng. Tùy workload, cần startup probe, readiness hợp lý, CPU requests chính xác và hiểu các cờ initialization của HPA controller.

### 9.3. Giới hạn quota và node capacity

`maxReplicas: 20` chỉ cho biết HPA có thể **yêu cầu tối đa 20 replica**, không phải cluster đã có capacity cho 20 Pod. Trước khi tăng giới hạn cần:

- Xem `ResourceQuota` và `LimitRange` của namespace.
- Kiểm tra CPU/memory requests, PVC topology và số IP Pod còn lại.
- Xem node allocatable, taints/tolerations, affinity và topology spread.
- Biết node autoscaler có hoạt động và có pool/quota phù hợp không.
- Thử trường hợp node provisioning chậm và registry rate limit.

HPA có thể cho `desiredReplicas=12` trong khi Deployment chỉ có **6 Ready** vì 6 Pod mới Pending. Giải pháp lúc này thuộc capacity/scheduling, không đơn thuần là tăng `Pods.value`.

### 9.4. HPA và GitOps/manual replicas

Khi HPA sở hữu số replica của một Deployment, nếu pipeline GitOps liên tục apply `Deployment.spec.replicas: 2`, hai bộ điều khiển/nguồn thay đổi có thể **tranh quyền cập nhật số replica**.

Với hệ thống có HPA, hãy xác định ai sở hữu `replicas`:

- Có thể **không khai báo `spec.replicas` trong manifest Deployment đã giao cho HPA** sau giai đoạn khởi tạo, theo chiến lược GitOps hỗ trợ.
- Hoặc cấu hình GitOps ignore differences ở `spec.replicas` nếu phù hợp công cụ.
- Không dùng `kubectl scale deployment ...` làm cách kiểm soát replica lâu dài khi HPA vẫn reconcile.
- Kiểm tra managed fields, HPA events và GitOps sync history khi replica “tự quay về” một giá trị bất ngờ.

**Không xóa HPA trong production để ép một lần manual scale** khi chưa có incident runbook và người chịu trách nhiệm.

### 9.5. HPA và VPA

HPA dựa trên `averageUtilization` tính tỷ lệ CPU trên **requests**. Nếu một VPA tự động điều chỉnh CPU requests trong cùng workload, denominator thay đổi và có thể tạo tương tác khó dự đoán với HPA CPU-based.

Có thể phối hợp HPA và VPA nếu metric/chiến lược được thiết kế tương thích (ví dụ HPA theo metric khác CPU request), nhưng không mặc định bật cả hai theo cấu hình tự động độc lập trên cùng tài nguyên rồi kỳ vọng ổn định.

## 10. Lab có giới hạn: quan sát scale up và scale down

Lab tạo **namespace riêng**, một Deployment HTTP có **CPU work giả lập**, một ClusterIP Service và HPA `autoscaling/v2`. Một Pod client sẽ tạo request trong **180 giây**, sau đó tự kết thúc. Mục tiêu là thu thập bằng chứng HPA có thể **tăng replica khi CPU vượt target** và **không giảm đột ngột khi tải dừng** do stabilization/rate policy.

**An toàn và giới hạn:** chỉ chạy trong sandbox có Metrics Server/CPU metrics và đủ node capacity. HPA có `maxReplicas: 8`, container CPU/memory limits, client chạy trong một khoảng hữu hạn và không mở LoadBalancer/Ingress public. Việc tạo Pod/CPU load vẫn tiêu thụ tài nguyên/chi phí trong sandbox; không chạy tại namespace production hoặc cluster dùng chung không được cho phép.

### 10.1. Điều kiện trước lab

Bạn cần:

1. `kubectl` truy cập đúng **sandbox context**.
2. Có quyền tạo namespace/Deployment/Service/HPA/Pod và xem Events/metrics.
3. Metrics Server hoặc nguồn resource metrics tương thích để HPA nhận CPU usage.
4. Node có thể tải `python:3.12-alpine` và `busybox:1.36` hoặc image tương đương đã được phê duyệt.
5. Có capacity cho tối đa 8 Pod server nhỏ trong phạm vi quota; nếu không, điều chỉnh quy mô hoặc chỉ dùng manifest để học.

Kiểm tra:

```bash
kubectl config current-context
kubectl cluster-info
kubectl top nodes
kubectl get apiservices | grep metrics.k8s.io
```

Nếu không có quyền xem node nhưng có namespace riêng, có thể xác minh Metrics API từ các Pod do bạn tạo sau này. Nếu cluster không có Metrics API, **không cài Metrics Server bằng quyền cluster-admin chỉ để làm bài**.

### 10.2. Tạo namespace và kiểm tra quyền

```bash
kubectl create namespace hpa-behavior-lab

kubectl auth can-i create deployments.apps -n hpa-behavior-lab
kubectl auth can-i create services -n hpa-behavior-lab
kubectl auth can-i create horizontalpodautoscalers.autoscaling -n hpa-behavior-lab
kubectl auth can-i create pods -n hpa-behavior-lab
kubectl auth can-i get pods -n hpa-behavior-lab
```

Nếu tên namespace đã tồn tại hoặc không do bạn sở hữu, tạo tên riêng được phê duyệt và thay nhất quán trong lệnh. Không dùng `kube-system`, namespace dự án khác hoặc workload đang có traffic thật.

### 10.3. Lưu manifest `01-hpa-workload.yaml`

Workload cung cấp hai URL:

- `GET /health` trả phản hồi nhẹ dùng cho readiness.
- `GET /work` thực hiện phép tính CPU giả lập có giới hạn theo từng request.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: autoscale-web
  labels:
    app: autoscale-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: autoscale-web
  template:
    metadata:
      labels:
        app: autoscale-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python", "-B", "-u", "-c"]
          args:
            - |
              import hashlib
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path == "/health":
                          payload = b"ready\n"
                      elif self.path == "/work":
                          hashlib.pbkdf2_hmac(
                              "sha256", b"kubernetes-lab", b"fixed-demo-salt", 180000
                          )
                          payload = b"work-done\n"
                      else:
                          self.send_response(404)
                          self.end_headers()
                          return
                      self.send_response(200)
                      self.send_header("Content-Type", "text/plain")
                      self.send_header("Content-Length", str(len(payload)))
                      self.end_headers()
                      self.wfile.write(payload)

                  def log_message(self, format, *args):
                      return

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 5
            periodSeconds: 20
            timeoutSeconds: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: autoscale-web
spec:
  type: ClusterIP
  selector:
    app: autoscale-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

**Lưu ý:** file Python trong `args` chỉ dùng Python standard library và không cần pip/Internet ở runtime. Nó tính `pbkdf2_hmac` để tăng CPU theo request. Không có endpoint nhận dữ liệu nhạy cảm hoặc ghi PVC; đây **không phải ứng dụng production**. Tải thực tế còn phụ thuộc CPU throttling, requests, node và số request/s.

Mức CPU request **100m** là mẫu số để HPA tính `averageUtilization`; CPU limit **500m** chỉ hạn chế mức CPU container có thể dùng, không phải target HPA.

### 10.4. Lưu manifest `02-hpa-policy.yaml`

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: autoscale-web
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: autoscale-web
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 50
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
        - type: Percent
          value: 25
          periodSeconds: 60
```

Giải thích:

- `minReplicas: 2`: giữ ít nhất hai Pod ở mức scale target.
- `maxReplicas: 8`: không yêu cầu vượt tám Pod server dù CPU tăng cao.
- `averageUtilization: 60`: mục tiêu ~60m CPU trên mỗi Pod đang có request 100m, trong điều kiện đơn giản.
- `scaleUp`: không thêm stabilization delay, nhưng giới hạn tốc độ bằng **+2 Pod hoặc +50%/60s**, chọn mức tăng lớn hơn.
- `scaleDown`: xét recommendation gần đây trong **300 giây**, sau đó giảm không quá **-1 Pod hoặc -25%/60s**, chọn mức giảm nhỏ hơn.

Mẫu được chọn để dễ quan sát và giảm rủi ro tiêu thụ cluster, **không phải đề xuất thông số production cho mọi API**.

### 10.5. Dry-run, apply và xem trạng thái ban đầu

```bash
kubectl -n hpa-behavior-lab apply --dry-run=server \
  -f 01-hpa-workload.yaml
kubectl -n hpa-behavior-lab apply --dry-run=server \
  -f 02-hpa-policy.yaml

kubectl -n hpa-behavior-lab apply -f 01-hpa-workload.yaml
kubectl -n hpa-behavior-lab rollout status \
  deployment/autoscale-web --timeout=180s
kubectl -n hpa-behavior-lab apply -f 02-hpa-policy.yaml

kubectl -n hpa-behavior-lab get deployments,pods,services,hpa -o wide
kubectl -n hpa-behavior-lab describe hpa autoscale-web
kubectl -n hpa-behavior-lab top pods
```

Chờ vài chu kỳ metric trước khi kết luận HPA chưa hoạt động. Có thể tạm thấy `TARGETS: <unknown>/60%` khi Metrics API chưa trả metric của Pod mới; nếu kéo dài, xem Events/conditions.

### 10.6. Lưu Pod tạo tải `03-limited-load.yaml`

Một Pod BusyBox có hai vòng lặp tạo HTTP request **trong tối đa 180 giây**, sau đó kết thúc. Tải gửi tới **ClusterIP nội bộ**, không gọi URL công khai.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: limited-load
  labels:
    app: hpa-lab-load
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          end=$(( $(date +%s) + 180 ))
          run_load() {
            while [ "$(date +%s)" -lt "$end" ]; do
              wget -q -T 4 -O /dev/null \
                http://autoscale-web:8080/work || true
            done
          }
          run_load &
          run_load &
          wait
          echo "bounded load finished"
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Điều kiện:** trong một số cluster áp dụng NetworkPolicy default-deny, client cần được phép truy vấn DNS và gửi TCP/8080 tới backend, còn backend phải cho phép ingress. Đừng áp allow-all NetworkPolicy để làm lab hoạt động; sử dụng namespace thử nghiệm đã có chính sách phù hợp, hoặc bỏ qua thực hành ghi nếu không được mở luồng an toàn.

### 10.7. Chạy tải giới hạn và quan sát HPA

```bash
kubectl -n hpa-behavior-lab apply --dry-run=server \
  -f 03-limited-load.yaml
kubectl -n hpa-behavior-lab apply -f 03-limited-load.yaml

# Quan sát số replica và CPU; chạy từng lệnh nhiều lần trong lab.
kubectl -n hpa-behavior-lab get hpa autoscale-web
kubectl -n hpa-behavior-lab get deployment autoscale-web
kubectl -n hpa-behavior-lab top pods -l app=autoscale-web
kubectl -n hpa-behavior-lab describe hpa autoscale-web
```

Để quan sát trực tiếp có thể dùng:

```bash
kubectl -n hpa-behavior-lab get hpa autoscale-web --watch
```

Dùng **Ctrl+C** để dừng phiên watch; nó không thay đổi resource. Khi metrics hoạt động, bạn có thể thấy CPU utilization vượt target và HPA tăng từ 2 lên 3, 4 hoặc hơn theo lịch sử scaling policy.

**Không hứa sẽ thấy một chuỗi replica cụ thể**: tổng request/s, CPU limit/throttling, tốc độ tạo Pod, readiness, Metrics Server, HPA sync và node capacity có thể làm kết quả khác nhau. Nếu CPU không vượt target, không sửa ngay HPA policy; trước hết kiểm tra Pod tạo tải và CPU thực tế.

### 10.8. Quan sát giảm replica khi tải kết thúc

Client tự kết thúc sau khoảng 180 giây. Xem:

```bash
kubectl -n hpa-behavior-lab get pod limited-load
kubectl -n hpa-behavior-lab logs pod/limited-load
kubectl -n hpa-behavior-lab get hpa autoscale-web
kubectl -n hpa-behavior-lab describe hpa autoscale-web
kubectl -n hpa-behavior-lab get deployment autoscale-web
```

Kỳ vọng nếu trước đó đã scale lên:

1. Sau khi tải dừng, CPU giảm về mức nền.
2. Metric có thể đề xuất ít replica hơn.
3. **Scale-down stabilization window 300 giây** có thể giữ replica cao thêm một thời gian.
4. Khi recommendation history không còn giữ giá trị cao, **rate policy `Min`** có thể cho giảm từng bước.
5. Replica không giảm dưới `minReplicas: 2` theo HPA.

Một lần kiểm tra ngay sau khi client kết thúc **không đủ** để kết luận window không hoạt động. Ghi lại thời điểm, HPA conditions/Events và giá trị CPU qua nhiều lần quan sát.

### 10.9. Bài tập đọc behavior, không cố phá cluster

Trong file `02-hpa-policy.yaml` của **lab**, bạn có thể so sánh kết quả từ hai phương án cấu hình trên giấy:

**Phương án A — giảm cẩn trọng:**

```yaml
scaleDown:
  stabilizationWindowSeconds: 300
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
    - type: Percent
      value: 25
      periodSeconds: 60
```

**Phương án B — giảm nhanh hơn, rủi ro dao động cao hơn:**

```yaml
scaleDown:
  stabilizationWindowSeconds: 0
  selectPolicy: Max
  policies:
    - type: Pods
      value: 4
      periodSeconds: 60
    - type: Percent
      value: 50
      periodSeconds: 60
```

Thảo luận: nếu traffic cứ cao 1 phút rồi thấp 1 phút, cấu hình nào dễ tạo vòng **scale up ↔ scale down** hơn? Nếu Pod khởi động 90 giây mới Ready, hệ quả gì?

**Không bắt buộc apply phương án B**: lý thuyết và dữ liệu giám sát đủ cho bài tập. Nếu muốn thử, chỉ trong sandbox, giới hạn replica nhỏ, không có người dùng thật và giữ bản manifest A để khôi phục.

### 10.10. Dọn lab đúng phạm vi

```bash
kubectl -n hpa-behavior-lab delete -f 03-limited-load.yaml \
  --ignore-not-found
kubectl -n hpa-behavior-lab delete -f 02-hpa-policy.yaml \
  --ignore-not-found
kubectl -n hpa-behavior-lab delete -f 01-hpa-workload.yaml \
  --ignore-not-found
```

Chỉ xóa namespace nếu **chính bạn tạo riêng** và đã xác nhận không chứa resource của người khác:

```bash
kubectl delete namespace hpa-behavior-lab
```

Không xóa Metrics Server, sửa controller-manager flags hoặc scale các workload ngoài lab để dọn dẹp.

## 11. Đọc HPA status, conditions và Events

Một HPA không chỉ có cột `REPLICAS`. Các trường thường hữu ích:

```bash
kubectl -n hpa-behavior-lab get hpa autoscale-web -o yaml
kubectl -n hpa-behavior-lab describe hpa autoscale-web
kubectl -n hpa-behavior-lab get events \
  --sort-by=.metadata.creationTimestamp
```

### 11.1. Những trường nên đối chiếu

| Trường | Cần đọc như thế nào? |
| --- | --- |
| `spec.minReplicas` / `spec.maxReplicas` | Giới hạn replica HPA có thể yêu cầu |
| `spec.metrics` | Metric nào đang điều khiển scaling và target |
| `spec.behavior` | Stabilization/rate policy cho cả hai hướng |
| `status.currentReplicas` | Số replica hiện tại theo trạng thái HPA quan sát |
| `status.desiredReplicas` | Replica mong muốn theo controller |
| `status.currentMetrics` | Metric HPA báo sau khi đọc metric sources |
| `status.conditions` | Vì sao controller có/không scale được |
| `metadata.generation` | Generation spec mới nhất |
| `status.observedGeneration` nếu có | Generation mà controller đã xử lý |

**`status.desiredReplicas` không đồng nghĩa số Pod Ready**. Hãy so với Deployment `spec.replicas`, `status.replicas`, `status.readyReplicas`, số Pod Pending và EndpointSlice Ready.

### 11.2. Ba loại condition phổ biến

- **`AbleToScale`:** controller có thể truy cập scale subresource và thực hiện scaling hay không.
- **`ScalingActive`:** controller có thể tính/hoạt động theo metric hiện có hay không.
- **`ScalingLimited`:** đề xuất đang bị giới hạn bởi min/max hoặc normalization/rate behavior, tùy trường hợp và reason.

Tên reason trong Events/conditions (ví dụ metric unavailable hoặc scaling limited) **có thể khác theo phiên bản controller**. Đọc cả `type`, `status`, `reason`, `message`; không đoán toàn bộ nguyên nhân từ một dòng bảng.

### 11.3. Các thời điểm cần chụp bằng chứng

| Thời điểm | Cần lưu lại |
| --- | --- |
| Trước tải | HPA YAML, CPU requests, Pod Ready, baseline metrics |
| Khi tải tăng | CPU/currentMetrics, desiredReplicas, scale events |
| Khi replica mới xuất hiện | Pods Pending/Ready, scheduling Events, rollout |
| Khi tải kết thúc | Time end, CPU giảm, desired/current replicas |
| Trong downscale window | Metric thấp nhưng replica có thể còn cao |
| Sau khi giảm | Replica history, số scale events, request latency/error |

Không cần ghi token hoặc dữ liệu người dùng vào log. Lab chỉ dùng nội dung giả và metric tổng hợp.

## 12. Các vấn đề thường bị nhầm với lỗi stabilization

### 12.1. Metric không có hoặc target sai

Nếu HPA báo `<unknown>` và `FailedGetResourceMetric`, vấn đề có thể là Metrics Server, quyền API, resource requests hoặc Pod chưa có metric.

**Stabilization window không tạo metric thay cho adapter**. Hãy sửa pipeline metrics/requests trước rồi mới hiệu chỉnh rate policy.

### 12.2. CPU thấp nhưng số replica không giảm

Không phải lúc nào cũng do cửa sổ 300 giây:

- `scaleDown.stabilizationWindowSeconds` còn giữ recommendation cao.
- `scaleDown.selectPolicy: Disabled`.
- Rate policy `Pods 1/120s` khiến giảm rất từ từ.
- Một metric khác, ví dụ queue depth, đề xuất giữ nhiều Pod.
- Một metric lỗi khiến downscale không an toàn và bị bỏ qua.
- Replica đã chạm `minReplicas`.
- CPU thấp ở một Pod nhưng metric trung bình/tập Pod HPA dùng khác.
- Controller chưa reconcile sau đợt thay đổi.

### 12.3. CPU cao nhưng số replica không tăng

Khả năng:

- `scaleUp.selectPolicy: Disabled`.
- `maxReplicas` đã đạt hoặc rate policy đã hết quota trong period.
- Metrics API không trả dữ liệu sử dụng được.
- CPU request thiếu, target metric cấu hình sai.
- HPA targetRef sai hoặc không có quyền scale.
- Deployment đang rollout/Pod NotReady và metric bị xử lý bảo thủ.
- Node capacity không đủ: HPA **đã tăng desired** nhưng Pod vẫn Pending.

**Phân biệt “HPA không yêu cầu tăng” với “HPA đã yêu cầu tăng nhưng Pod chưa chạy”.** Hai vấn đề thuộc hai controller khác nhau.

### 12.4. Scale up/scale down lặp đi lặp lại

Có thể do:

- Target quá sát mức tải bình thường, tolerance và metric nhiễu.
- Scaling dựa trên CPU không phản ánh queue hoặc số request chưa hoàn tất.
- Downscale window quá ngắn hoặc rate giảm quá mạnh.
- Pod warm-up làm metric CPU biến động.
- HPA và GitOps/manual replicas tranh quyền.
- Workload có state cần graceful drain hoặc connection stickiness không được xử lý.

Không vội đặt stabilization window 3600 giây để che mọi vấn đề. Nó có thể làm hệ thống giữ **dung lượng dư kéo dài**, trong khi nguyên nhân chính vẫn là metric/requests không phù hợp.

## 13. Bảng troubleshooting: triệu chứng → kiểm chứng → hành động

| Triệu chứng | Có thể do | Bằng chứng và hướng xử lý |
| --- | --- | --- |
| HPA `TARGETS: <unknown>` | Metrics Server/adapter, Pod mới chưa có metric, quyền đọc metrics | `kubectl top`, `describe hpa`, Events, requests |
| `FailedGetResourceMetric` | Thiếu CPU request hoặc metric không khả dụng | Đọc Deployment resources và Metrics API |
| `FailedComputeMetricsReplicas` | Một hoặc nhiều metric không tính được | Xem `status.conditions`/Events, metric source |
| CPU vượt target nhưng HPA vẫn 2 Pod | Tolerance, maxReplicas, disabled up, rate history, metric missing | Xem HPA conditions và spec.behavior |
| HPA desired tăng nhưng Ready replica không tăng | Pod Pending, image pull, quota, node thiếu CPU/RAM, readiness | `get pods`, `describe pod`, `get events` |
| Scale up quá nhiều làm node quá tải | `Max`/Percent tăng mạnh, requests quá thấp, node provisioning chậm | Xem scale events, QoS/requests, SLO, node autoscaler |
| CPU đã thấp nhưng replica cao | Downscale stabilization, metric khác, down rate, minReplicas | Đợi qua history thích hợp, đọc Events |
| HPA không giảm dù window đã qua | Metric lỗi, `Disabled`, minReplicas, rate events hoặc controller sync | Kiểm tra all metrics/conditions |
| Pod giảm rất chậm | `Min` với `Pods 1/60s` hoặc period dài | Tính giới hạn thay đổi và xem lịch sử |
| Pod giảm quá nhanh, rồi lại tăng | Window quá ngắn, `Max` down, traffic spike, cache warm-up | Chạy traffic replay, tăng stabilization có căn cứ |
| `selectPolicy: Max` nhưng tăng ít | Max là trên **policy limit**, vẫn chịu target metric/min-max/recent events | Đọc desired recommendation và limit |
| HPA cứ đổi replica, GitOps lại đặt 2 | Cả HPA/GitOps quản lý `spec.replicas` | Xác định source of truth, cấu hình GitOps ignore |
| Pod OOM sau khi HPA scale | Memory limit thấp, mỗi Pod tải nhiều hoặc dùng metric CPU không phản ánh RAM | Xem `OOMKilled`, memory requests/limits |
| Pod Ready muộn nên HPA “không đủ nhanh” | Startup probe/readiness/image pull/taints/affinity | Đo time-to-ready, rollout, scheduler |
| Queue dài nhưng CPU thấp | CPU không đại diện queue backlog | Chọn custom/external metric phù hợp |
| HPA target là StatefulSet nhưng replica không tăng | TargetRef/scale subresource, storage/scheduling chặn tạo Pod | Read conditions, PVC binding và Pod Events |
| Metrics thay đổi rất nhanh nhưng replica giữ | Tolerance, missing/not-ready metrics và stabilization | Phân biệt raw metrics với controller calculation |
| Không scale khi `minReplicas=maxReplicas` | Hai giới hạn bằng nhau | Đây là cấu hình cố định số replica |
| HPA up đang `Disabled` sau incident | Thay đổi tạm quên rollback | Review baseline và GitOps audit |
| Tăng replica nhưng traffic vẫn lỗi | Service/EndpointSlice, readiness, NetworkPolicy, external LB hoặc app state | Kiểm tra đường request end-to-end |

### 13.1. Runbook nhanh theo thứ tự

**Bước 1 — Đúng context, HPA và target**

```bash
kubectl config current-context
kubectl -n hpa-behavior-lab get hpa autoscale-web -o yaml
kubectl -n hpa-behavior-lab get deployment autoscale-web -o yaml
```

**Bước 2 — Metrics có sử dụng được không?**

```bash
kubectl -n hpa-behavior-lab top pods -l app=autoscale-web
kubectl -n hpa-behavior-lab describe hpa autoscale-web
```

**Bước 3 — Desired và Ready có cách nhau không?**

```bash
kubectl -n hpa-behavior-lab get deployment autoscale-web
kubectl -n hpa-behavior-lab get pods -l app=autoscale-web -o wide
kubectl -n hpa-behavior-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Bước 4 — Tính lại giới hạn:**

1. Metric current/target có đề xuất tăng hay giảm?
2. Nhiều metric có giá trị đề xuất lớn hơn không?
3. `minReplicas`/`maxReplicas` có cắt mục tiêu không?
4. Lịch sử recommendation còn nằm trong `stabilizationWindowSeconds` không?
5. Các scale events gần đây còn nằm trong `periodSeconds` không?
6. `selectPolicy` chọn mức thay đổi lớn hay nhỏ, có bị `Disabled` không?

**Bước 5 — Khi HPA đã yêu cầu replica phù hợp:** chuyển sang điều tra Deployment controller, scheduler, kubelet, CNI, readiness, Node autoscaler và endpoint serving.

## 14. Quan sát, SLO và thiết kế guardrails

### 14.1. Metric cần theo dõi cùng replica count

Đừng chỉ vẽ một chart “Replicas” rồi kết luận HPA tốt. Nên ghép:

- HPA current/desired replicas, scale events và conditions.
- CPU utilization so với requests/target; custom/external metric source nếu có.
- Pod Ready/Unavailable, Pending count, restart/OOM, time-to-ready.
- Requests/s, latency p95/p99, error 5xx, queue depth hoặc work-in-progress.
- Node capacity, scheduling latency và autoscaler provisioning time.
- Chi phí Pod-minute/CPU-memory và tỷ lệ thời gian giữ capacity dư.

Một HPA có replica đẹp nhưng **p99 latency vẫn cao** có thể đã chọn sai metric hoặc startup quá chậm.

### 14.2. KPI để đo flapping

Một số tín hiệu:

```text
Scale events mỗi giờ
Số lần đổi hướng up↔down trong 30 phút
Replica-minutes sau khi traffic giảm
Thời gian từ tải tăng → Pod Ready
Tỷ lệ request lỗi trong rollout/scale down
Queue wait time trong lúc scale up
Số Pod vừa Ready đã bị xóa trong thời gian ngắn
```

**Tối ưu giảm flapping không có nghĩa cấm scale hoàn toàn.** Cần cân bằng responsiveness với stability; nếu latency tăng mạnh trong peak, không nên giữ scale-up stabilization quá lâu để đổi lấy ít scale events hơn.

### 14.3. Alert hữu ích

- HPA `ScalingActive=False` kéo dài hoặc metric target `unknown`.
- HPA `ScalingLimited=True` và latency/queue vượt ngưỡng.
- `desiredReplicas` cao hơn `readyReplicas` liên tục.
- Pod Pending vì thiếu resources/taints/PVC, không có node mới.
- App 5xx tăng trong giai đoạn scale-down.
- `scaleUp.selectPolicy: Disabled` tồn tại ngoài maintenance window.
- GitOps reconcile liên tục sửa `spec.replicas` trái với HPA.

Không dùng một threshold chung cho mọi ứng dụng. Alert phải theo SLO và error budget, tránh tạo nhiễu cảnh báo khi HPA chỉ đang làm đúng chính sách.

### 14.4. Quy trình thay đổi production

1. Chụp baseline HPA YAML, metrics, SLO, Pod startup time và scale events.
2. Xác định mục tiêu: nhanh tăng hơn, ổn định giảm hơn hay giảm chi phí?
3. Đề xuất **chỉ một hoặc vài thay đổi behavior có lý do**, ví dụ giảm `scaleDown` từ 600 xuống 300 giây.
4. Test staging với traffic replay **có giới hạn**, đo cả SLO và chi phí.
5. Canary tại workload/namespace nhỏ nếu tổ chức cho phép.
6. Giám sát metric target và Pod Ready, tránh thay đổi HPA lẫn requests/limits đồng thời khi chưa có kế hoạch đo.
7. Có phương án rollback YAML `behavior` qua GitOps, không thay đổi trực tiếp `replicas` rồi để drift.
8. Ghi kết quả định lượng và cập nhật runbook.

## 15. Tương tác với rollout, scale-to-zero và các cơ chế khác

### 15.1. Deployment rollout đồng thời scale

Khi rollout Deployment:

- Có thể tồn tại Pod phiên bản cũ và mới trong thời gian chuyển giao.
- `maxSurge`/`maxUnavailable` và HPA desired replicas cùng ảnh hưởng số Pod thực.
- Pod mới có CPU startup khác Pod cũ; metric có thể khác biệt theo phiên bản.
- Scheduler/quota có thể cần thêm capacity tạm thời cho rolling update.

Đừng kết luận `replicas=6` trong HPA nghĩa **chỉ có đúng 6 Pod tồn tại** ở mọi thời điểm rollout; Deployment strategy có thể tạo Pod dư tạm thời trong giới hạn rollout.

### 15.2. HPA có scale-to-zero được không?

HPA CPU/resource metrics thông thường với `minReplicas` dương **không phải giải pháp scale-to-zero tùy ý**. Một số chế độ/phiên bản có khả năng scale-to-zero với feature gate/metric phù hợp, hoặc hệ thống event-driven bên ngoài cung cấp cơ chế này. Không tự đặt `minReplicas: 0` trong manifest CPU-only và giả định mọi cluster chấp nhận.

Nếu nghiệp vụ cần scale-to-zero, hãy kiểm tra **khả năng hỗ trợ chính thức của nền tảng**, metric kích hoạt từ zero, cold-start latency và cơ chế trả lời request khi không có Pod.

### 15.3. Queue autoscaling khác CPU autoscaling

Một worker đợi message có thể **CPU thấp dù backlog lớn**; nhiều kết nối chờ I/O làm metric CPU không phản ánh tải. Khi đó có thể dùng custom/external metrics (ví dụ queue length per replica) hoặc giải pháp event-driven được tổ chức triển khai. `behavior` vẫn giới hạn tốc độ HPA khi policy có hiệu lực, nhưng **nó không biến CPU thành metric nghiệp vụ phù hợp**.

### 15.4. StatefulSet, PDB và graceful termination

Scale down một StatefulSet có thể xóa Pod theo thứ tự/chiến lược của controller, liên quan dữ liệu, PVC và cluster membership. Với hệ thống stateful, **tính an toàn của scale down** phụ thuộc giao thức ứng dụng/quorum, không chỉ HPA stabilization.

PDB có vai trò trong các **voluntary disruptions** thuộc phạm vi áp dụng, nhưng **không thể dựa vào PDB như bảo đảm ngăn mọi thay đổi do HPA/Deployment scaling**. Cần đọc semantics controller/ứng dụng, preStop/terminationGracePeriod, drain, và không đặt `scaleDown` mạnh chỉ vì có PDB.

## 16. Checklist cấu hình stabilization và scaling policy

1. **Chọn metric phản ánh nhu cầu thật:** CPU/memory hay custom/external phù hợp nghiệp vụ.
2. **Đặt CPU requests đúng:** averageUtilization dựa trên requests, không phải CPU limit/node usage.
3. **Xác nhận Metrics API/adapter khỏe:** không tối ưu behavior khi `TARGETS: unknown`.
4. **Hiểu `minReplicas`/`maxReplicas`:** là ranh giới HPA, không cấp thêm node tự động.
5. **Đặt scale-up theo SLO:** có thể nhanh với window 0, nhưng cân nhắc startup time/node capacity.
6. **Đặt scale-down theo chi phí và ổn định:** giữ recommendation cao trong window khi workload có spike.
7. **Không nhầm stabilization với cooldown:** window xét lịch sử khuyến nghị, không là timer cố định sau mỗi scale.
8. **Tính đúng Pods/Percent:** giám sát scale events trong `periodSeconds`, không xem limit như target replica.
9. **Diễn giải `Max`/`Min` theo hướng:** Max thay đổi mạnh hơn, Min thay đổi nhỏ hơn.
10. **Audit `Disabled`:** phải có mục đích, owner, hạn sử dụng và alert nếu quên bật lại.
11. **Xem mọi metric của HPA:** một metric lỗi có thể ngăn downscale dù CPU thấp.
12. **Đọc conditions và Events:** `AbleToScale`, `ScalingActive`, `ScalingLimited` và reason/message.
13. **Phân biệt desired và Ready:** Pod có thể Pending vì CPU/quota/PVC/taints trước khi phục vụ.
14. **Đo time-to-ready:** chuẩn bị image/cache, startupProbe và readinessProbe hợp lý.
15. **Tránh tranh chấp GitOps/HPA:** chỉ một nguồn kiểm soát `Deployment.spec.replicas` theo thiết kế.
16. **Review phối hợp HPA/VPA:** thay CPU requests làm đổi mẫu số của utilization.
17. **Đo flapping và SLO:** scale events, p99 latency, 5xx, queue wait, Pod-minute costs.
18. **Test cả tăng và giảm:** tải cao có hạn, dừng tải, quan sát đủ window và rate periods.
19. **Không dùng thử nghiệm gây gián đoạn:** lab namespace riêng, giới hạn CPU/replica/thời gian, không đụng production.
20. **Có rollback và runbook:** lưu manifest behavior baseline, CI review, GitOps audit và đầu mối SRE.

## 17. Câu hỏi tự kiểm tra

1. HPA điều chỉnh trực tiếp những gì, và vì sao nó không thay scheduler hoặc node autoscaler?
2. Viết công thức `desiredReplicas` cơ bản từ current/target metric; với 4 Pod, current CPU utilization 120% và target 60%, khuyến nghị bao nhiêu?
3. `averageUtilization: 60` được tính so với CPU request, CPU limit hay tổng CPU node?
4. Vì sao Pod không khai báo CPU requests phù hợp có thể làm HPA CPU không tính được replica?
5. `behavior.scaleUp` và `behavior.scaleDown` có bắt buộc dùng cùng stabilization window không?
6. Scale-down stabilization window thường chọn **min hay max** recommendation trong lịch sử? Vì sao?
7. Scale-up stabilization window dương thường chọn **min hay max** recommendation trong lịch sử?
8. Vì sao `stabilizationWindowSeconds: 300` không đồng nghĩa “sau 300 giây giảm đúng một Pod”?
9. `type: Pods, value: 2, periodSeconds: 60` có nghĩa gì?
10. `type: Percent, value: 50` khác `Pods: 2` ra sao khi current replicas tăng từ 4 lên 12?
11. `selectPolicy: Max` trong `scaleDown` có nghĩa giảm nhanh hơn hay chậm hơn `Min`?
12. Với 8 replica, policy giảm `Pods 1/60s` và `Percent 25/60s`, `selectPolicy: Min`, số Pod có thể giảm tối đa ở lần thay đổi đơn giản là bao nhiêu?
13. Khi metric đề xuất 8 Pod nhưng `maxReplicas: 6`, HPA có được yêu cầu 8 không?
14. Nếu `scaleUp.selectPolicy: Disabled` nhưng traffic tăng gấp đôi, rủi ro gì xảy ra?
15. Nếu HPA có nhiều metric và một metric lỗi trong khi CPU đề xuất giảm, HPA có thể xử lý thế nào?
16. Tại sao CPU `kubectl top` ở một thời điểm không nhất thiết giống metric HPA đã dùng?
17. HPA `desiredReplicas=10`, Deployment chỉ có 6 Pod Ready: cần kiểm tra những lớp nào?
18. Vì sao liveness/readiness/startup probes có liên quan tới autoscaling dù không nằm trong HPA manifest?
19. GitOps liên tục apply `Deployment.spec.replicas: 2` khi HPA đang yêu cầu 6 có thể gây hiện tượng gì?
20. Vì sao VPA tự chỉnh CPU requests có thể ảnh hưởng HPA dựa trên averageUtilization?
21. Sau khi dừng tải, CPU thấp nhưng replica không giảm ngay: hãy nêu ít nhất bốn nguyên nhân hợp lệ.
22. NetworkPolicy default-deny có thể khiến lab tạo tải báo lỗi dù HPA/metrics bình thường không?
23. Có thể dùng `scaleDown.stabilizationWindowSeconds: 0` để tối ưu chi phí mà không đo SLO không? Vì sao?
24. Cần những chỉ số nào để kết luận thay đổi behavior vừa giảm flapping vừa không làm xấu trải nghiệm người dùng?

**Gợi ý đáp án:** (1) HPA đổi số replica trên scale subresource, scheduler chọn node, node autoscaler quản lý node. (2) `ceil(4×120/60)=8`. (3) CPU request. (4) Không tính được phần trăm CPU so với request. (5) Không; hai hướng cấu hình độc lập. (6) Max, để tránh giảm ngay sau spike. (7) Min, để tránh tăng từ spike ngắn. (8) Window xét lịch sử recommendation; scaling còn phụ thuộc metric, rate events và min/max. (9) Giới hạn thay đổi 2 Pod trong khoảng xét 60 giây theo chính sách. (10) Percent thay đổi cùng quy mô replica; Pods cố định. (11) Giảm nhanh hơn. (12) Tối đa khoảng một Pod, nếu không có scale event gần đây và stabilization cho phép giảm. (13) Không, bị cap ở maxReplicas. (14) Thiếu capacity/latency/backlog, vì HPA không tăng. (15) Có thể chặn downscale vì thiếu metric. (16) Metric windows/tập Pod/reconcile/thiếu metric khác nhau. (17) Pod Pending, quota, node, scheduler, image, readiness và rollout. (18) Chúng ảnh hưởng thời điểm Pod phục vụ và cách HPA xử lý Pod mới. (19) Replica drift/oscillation giữa hai nguồn. (20) Request là mẫu số tính CPU utilization. (21) Window, rate limit, minReplicas, metric khác, missing metrics, Disabled, reconcile delay. (22) Có, nếu DNS/TCP bị policy chặn. (23) Không; dễ flapping và ảnh hưởng request. (24) Scale events, Pod Ready, p95/p99 latency, 5xx, queue depth và chi phí.

**Ghi nhớ:** **HPA stabilization window và scaling policies giải quyết hai vấn đề khác nhau.** `stabilizationWindowSeconds` xem **lịch sử khuyến nghị replica** để tránh phản ứng với biến động nhất thời: scale down thường giữ khuyến nghị **cao nhất**, scale up có window dương thường giữ khuyến nghị **thấp nhất**. `policies` cùng `periodSeconds` giới hạn **tốc độ tăng/giảm**, với `selectPolicy: Max` thay đổi mạnh hơn, `Min` thay đổi chậm hơn và `Disabled` khóa một hướng. Kết quả thực tế còn phụ thuộc **metric, CPU requests, min/max, Pod readiness, node capacity và controller sync**. Hãy kiểm chứng bằng **tải có thời hạn, HPA conditions/Events, số Pod Ready, SLO và chi phí**, rồi thay đổi qua quy trình có thể rollback.
