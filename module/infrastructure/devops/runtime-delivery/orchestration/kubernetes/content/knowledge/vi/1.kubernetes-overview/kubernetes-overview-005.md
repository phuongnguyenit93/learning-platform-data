# Trạng thái mong muốn, vòng điều khiển và cơ chế đối soát

## Mục tiêu bài học

Trong Kubernetes, một Deployment có thể khai báo ba bản sao nhưng tại một thời điểm cluster chỉ chạy hai bản sao. Nếu một Pod biến mất, hệ thống có thể tạo Pod khác mà không cần người vận hành ra lệnh `run` lại. Những hành vi này xuất phát từ **trạng thái mong muốn** (*desired state*), **vòng điều khiển** (*control loop*) và **cơ chế đối soát/hòa giải** (*reconciliation*).

Sau bài học, bạn có thể:

- Phân biệt trạng thái mong muốn, trạng thái được quan sát và trạng thái thực sự của workload.
- Đọc ý nghĩa của `spec`, `status`, `metadata.generation`, `status.observedGeneration` và các `conditions` trong phạm vi đối tượng hỗ trợ.
- Giải thích tại sao controller lặp lại việc quan sát, so sánh, tác động và kiểm tra, thay vì chỉ thực hiện một lần khi nhận yêu cầu.
- Theo dõi chuỗi đối soát từ Deployment đến ReplicaSet, Pod, scheduler, kubelet và Service.
- Dự đoán phản ứng của Kubernetes khi Pod bị xóa, số bản sao thay đổi, image không kéo được hoặc Node thiếu tài nguyên.
- Sử dụng `kubectl` để phân biệt “đang hội tụ”, “chưa hội tụ” và “không thể hội tụ nếu chưa sửa nguyên nhân”.
- Áp dụng tư duy điều phối theo trạng thái mong muốn khi triển khai, cập nhật, giám sát và khắc phục sự cố workload an toàn.

**Ngữ cảnh:** Đây là phần nền tảng của module điều phối Kubernetes, trước khi đi sâu vào Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Các ví dụ giả định bạn đã biết container, YAML và cấu trúc cơ bản của một cluster.

## 1. Từ lệnh chạy container đến khai báo trạng thái

Giả sử dịch vụ `orders-api` cần **3 bản sao** để phục vụ đơn hàng. Một phương án thủ công là lần lượt chọn máy chủ, chạy 3 container, kiểm tra chúng và viết script khởi động lại nếu có lỗi. Khi một máy bị mất kết nối, script phải quyết định container có cần được tạo lại trên máy khác không, nơi nào còn CPU và RAM, và địa chỉ mới được các dịch vụ khác tìm thấy thế nào.

Kubernetes thay đổi điểm xuất phát. Người quản trị khai báo:

> Tôi muốn có ba bản sao `orders-api` sử dụng image phiên bản được chỉ định, với điều kiện tài nguyên và sức khỏe đã cấu hình.

Đây là một **mục tiêu cần duy trì**, không phải lệnh chạy container một lần. Kubernetes lưu khai báo dưới dạng đối tượng thông qua API, quan sát thực tế và dùng nhiều thành phần điều khiển để đưa hệ thống tiến gần mục tiêu.

| Cách tiếp cận | Ví dụ | Điều xảy ra sau khi thao tác ban đầu kết thúc |
|---|---|---|
| Mệnh lệnh (*imperative*) | “Khởi động thêm một container trên máy A” | Tác vụ được thực hiện; việc tiếp tục duy trì số lượng và vị trí cần cơ chế riêng |
| Khai báo (*declarative*) | “Deployment `orders-api` cần 3 replica” | Kubernetes tiếp tục cố gắng duy trì kết quả đã khai báo, kể cả khi có thay đổi sau đó |

Kubernetes vẫn có nhiều lệnh mang tính mệnh lệnh như `kubectl scale` hoặc `kubectl set image`. Điểm quan trọng là các lệnh này **thường thay đổi trạng thái mong muốn của đối tượng qua API**; các controller sau đó chịu trách nhiệm tác động lên các tài nguyên liên quan.

### Ví dụ dễ nhớ: bộ điều nhiệt

Bộ điều nhiệt có nhiệt độ đặt trước là 25°C và cảm biến đọc được 29°C. Bộ điều khiển so sánh hai giá trị, bật làm mát, đo lại và tiếp tục cho đến khi gần 25°C. Nếu cửa phòng mở, hệ thống có thể khó đạt mục tiêu dù bộ điều khiển vẫn hoạt động.

Trong Kubernetes:

- Nhiệt độ đặt trước tương ứng với **desired state**.
- Số đo cảm biến tương ứng với **observed state**.
- Việc bật/tắt làm mát tương ứng với **reconciliation action**.
- Cảm biến, bộ điều khiển và thiết bị tác động tương ứng với các thành phần cung cấp thông tin, quyết định và thực thi.

So sánh này giúp hiểu phản hồi liên tục, nhưng Kubernetes phức tạp hơn: nhiều controller độc lập cùng hoạt động, trạng thái được cập nhật bất đồng bộ, tài nguyên đôi khi không đủ và các quy tắc không đơn giản như “bằng đúng một con số”.

## 2. Ba khái niệm không được đánh đồng

### 2.1. Trạng thái mong muốn (*desired state*)

Trạng thái mong muốn là cấu hình hệ thống được yêu cầu đạt tới. Với Deployment, một số giá trị mong muốn bao gồm số `replicas`, image, mẫu Pod, chiến lược cập nhật và cách lựa chọn các Pod do nó quản lý.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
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
          image: example.com/orders-api:2.3.0
```

Đây là manifest **minh họa cấu trúc**; `example.com/orders-api:2.3.0` là địa chỉ giả, không dùng để triển khai thực tế. Con số 3 có nghĩa “muốn duy trì 3 bản sao Pod theo mẫu”, không có nghĩa “ngay khi áp dụng, 3 Pod đã chạy và sẵn sàng”.

### 2.2. Trạng thái được quan sát (*observed state*)

Đó là những gì Kubernetes và các thành phần thực thi **đã ghi nhận được** về đối tượng. Ví dụ Deployment có thể báo:

```yaml
status:
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 2
  availableReplicas: 2
  observedGeneration: 7
```

Đoạn này minh họa phần `status`, không phải manifest hoàn chỉnh. Nó cho thấy đã có ba replica của phiên bản được cập nhật, nhưng chỉ hai replica sẵn sàng/khả dụng theo tiêu chí hiện hành. Những trường này có **định nghĩa riêng**, không được sử dụng thay thế lẫn nhau:

| Trường thường thấy ở Deployment | Ý nghĩa thực tế |
|---|---|
| `spec.replicas` | Số bản sao Pod mong muốn trong cấu hình hiện hành |
| `status.replicas` | Tổng số replica mà Deployment báo cáo theo trạng thái quan sát |
| `status.updatedReplicas` | Số replica đã dùng mẫu Pod mới nhất |
| `status.readyReplicas` | Số replica có Pod ở trạng thái Ready |
| `status.availableReplicas` | Số replica đã Available theo điều kiện Deployment, bao gồm `minReadySeconds` nếu có |
| `metadata.generation` | Số thế hệ cấu hình mong muốn; thường tăng khi `spec` thay đổi |
| `status.observedGeneration` | Thế hệ mà controller báo đã xử lý/quan sát, khi loại tài nguyên có hỗ trợ trường này |

**Lưu ý:** `status` là báo cáo tại một thời điểm của hệ thống bất đồng bộ; dữ liệu có thể trễ hơn thực tế. Không phải mọi loại tài nguyên đều có cùng các trường `status` hoặc `observedGeneration`. Khi phân tích, cần biết mình đang đọc loại đối tượng nào và controller nào cập nhật nó.

### 2.3. Trạng thái thực tế (*actual state*)

Là tình hình đang diễn ra trên Node và trong ứng dụng: container có thật sự chạy không, tiến trình có trả HTTP thành công không, dữ liệu có thể ghi được không, client có kết nối được không, v.v. Kubernetes quan sát một phần trạng thái thực tế thông qua kubelet, container runtime, probe, CNI, CSI và các bộ điều khiển; còn nhiều tín hiệu nghiệp vụ cần hệ thống giám sát hoặc ứng dụng cung cấp.

Ví dụ container đang chạy và Pod là `Ready` vẫn có thể phục vụ sai kết quả nghiệp vụ. **Controller chỉ có thể tự động sửa những sai lệch nằm trong phạm vi tín hiệu và hành động mà nó được thiết kế để xử lý.**

## 3. Vòng điều khiển (*control loop*) hoạt động ra sao?

Một vòng điều khiển Kubernetes thường thực hiện logic:

1. **Observe – Quan sát:** đọc cấu hình mong muốn và trạng thái những tài nguyên liên quan từ Kubernetes API/cơ chế cache.
2. **Compare – So sánh:** tìm khác biệt giữa điều muốn có và điều đang quan sát.
3. **Act – Tác động:** tạo, sửa, xóa hoặc điều chỉnh đối tượng/tài nguyên cần thiết; không làm gì nếu chúng đã phù hợp.
4. **Reobserve – Quan sát lại:** đợi thông tin phản hồi, xử lý sự kiện hoặc lần đối soát tiếp theo rồi đánh giá lại.

```mermaid
flowchart LR
    D["Desired state<br/>spec.replicas = 3"] --> C["Controller<br/>quan sát và so sánh"]
    O["Observed state<br/>chỉ có 2 replica"] --> C
    C --> Q{"Đã đạt mục tiêu<br/>chưa?"}
    Q -->|Chưa| A["Ghi thay đổi qua API<br/>yêu cầu thêm replica"]
    A --> N["Các thành phần thực thi<br/>tạo / chạy Pod"]
    N --> S["Status, events,<br/>thông tin quan sát mới"]
    S --> O
    Q -->|Đã đạt trong phạm vi quản lý| W["Không cần hành động;<br/>tiếp tục theo dõi"]
    W -.-> C
```

Đây là mô hình khái niệm, không có một “vòng lặp trung tâm” thực hiện mọi việc. Kubernetes có **nhiều controller chuyên trách**; mỗi controller theo dõi tập đối tượng của mình. Controller có thể phản ứng với sự kiện/watch, xử lý hàng đợi công việc và đối soát lại khi cần. Không nên hiểu vòng điều khiển như việc toàn bộ cluster bị quét theo một chu kỳ cố định duy nhất.

### 3.1. Đối soát là một quá trình liên tục

Một thay đổi trạng thái thường không hoàn thành trong cùng một lệnh API. Lúc bạn áp dụng một Deployment, API server có thể nhận và lưu đối tượng trước khi controller tạo ReplicaSet, ReplicaSet tạo Pod, scheduler gán Node, kubelet chạy container và probe đánh dấu Ready.

Ví dụ chuỗi thời gian giả định:

| Thời điểm | Desired state | Trạng thái quan sát | Hành động/diễn biến |
|---|---|---|---|
| T0 | 3 Pod | Chưa có Deployment | Người vận hành gửi manifest |
| T1 | 3 Pod | Deployment đã lưu, 0 Pod | Deployment controller tạo/điều chỉnh ReplicaSet |
| T2 | 3 Pod | ReplicaSet yêu cầu 3, mới có 1 Pod | ReplicaSet controller tạo thêm Pod |
| T3 | 3 Pod | 3 Pod đã tạo, 1 Pod chưa có Node | Scheduler tìm Node phù hợp |
| T4 | 3 Pod | 3 Pod `Running`, 2 Pod `Ready` | kubelet/probe tiếp tục cập nhật tình trạng |
| T5 | 3 Pod | 3 Pod `Ready` | Deployment đạt điều kiện sẵn sàng theo cấu hình |
| T6 | 3 Pod | Một Pod bị xóa | ReplicaSet controller tạo Pod thay thế, chu kỳ tiếp diễn |

Các bước thực tế có thể xảy ra đồng thời, xen kẽ, lặp lại hoặc thất bại; bảng chỉ để minh họa hướng hội tụ.

### 3.2. Đối soát không phải là thực thi lệnh đúng một lần

Hệ thống phân tán có thể nhận lại sự kiện, mất kết nối tạm thời, gặp xung đột phiên bản hoặc đọc dữ liệu từ cache chậm hơn API server. Vì vậy, logic controller cần hướng tới **idempotence**: xử lý lại cùng một trạng thái vẫn cho kết quả ổn định và không tạo dư tài nguyên ngoài ý muốn.

Ví dụ ReplicaSet có mục tiêu 3 và đang quan sát 3 Pod phù hợp thì không cần tạo Pod thứ tư. Nếu thấy 2 Pod, nó tìm cách tạo thêm 1 Pod. Nếu yêu cầu tạo thất bại vì API tạm thời không sẵn sàng, controller có thể thử lại. Việc đã gửi yêu cầu API chưa đồng nghĩa yêu cầu đã thành công hoặc Pod đã sẵn sàng.

Một mô hình giả lập đơn giản:

```text
reconcile(resourceKey):
    desired = readDesiredFromAPI(resourceKey)
    observed = readManagedObjects(resourceKey)

    if resource no longer exists:
        handleDeletionIfNeeded()
        return

    difference = compare(desired, observed)
    if difference requires changes:
        requestChangesThroughAPI(difference)

    reportObservedStatusIfSupported()
    retryOrRequeueWhenNeeded()
```

Đây là **mã giả** minh họa ý tưởng, không phải source code của một controller Kubernetes cụ thể. Một số controller điều chỉnh tài nguyên bên ngoài qua API riêng, một số dùng informer/work queue và mỗi loại có logic, điều kiện retry và chiến lược lỗi khác nhau.

## 4. Những thành phần tham gia cơ chế đối soát

```mermaid
flowchart TB
    User["Người vận hành / CI-CD / GitOps"] -->|Gửi khai báo| API["kube-apiserver"]
    API <-->|Lưu và đọc dữ liệu| ETCD[("etcd")]
    API -. "Sự kiện/trạng thái" .-> DC["Deployment controller"]
    DC -->|Quản lý ReplicaSet qua API| API
    API -. "Theo dõi ReplicaSet/Pod" .-> RC["ReplicaSet controller"]
    RC -->|Tạo/xóa Pod qua API| API
    API -. "Pod chưa có Node" .-> SCH["kube-scheduler"]
    SCH -->|Ghi Node được chọn qua API| API
    API -. "Pod đã được gán" .-> KL["kubelet trên Node"]
    KL --> CR["Container runtime"]
    CR --> P["Container đang chạy"]
    KL -. "Trạng thái Pod" .-> API
```

| Thành phần | Vai trò trong quá trình hội tụ | Không chịu trách nhiệm trực tiếp về |
|---|---|---|
| `kube-apiserver` | Cổng truy cập các đối tượng Kubernetes; xác thực, kiểm tra quyền/admission và nhận cập nhật | Tự thực thi container trên Node |
| `etcd` | Lưu trạng thái đối tượng quan trọng của cluster | Quyết định số Pod cần tạo |
| Deployment controller | Quản lý ReplicaSet theo chiến lược và mẫu Pod của Deployment | Tự tải image hoặc chạy tiến trình |
| ReplicaSet controller | Duy trì số Pod phù hợp với ReplicaSet | Cân bằng HTTP tới Pod |
| `kube-scheduler` | Gán Pod chưa có Node tới Node phù hợp | Khởi động container trong Pod |
| `kubelet` | Theo dõi Pod đã được gán vào Node, yêu cầu runtime chạy và báo cáo trạng thái | Quyết định tổng số replica của Deployment |
| CNI, CSI và thành phần mạng/lưu trữ | Cung cấp khả năng mạng, volume theo triển khai cluster | Sửa logic ứng dụng |
| EndpointSlice controller/các thành phần Service | Phản ánh các backend của Service vào EndpointSlice và hỗ trợ định tuyến lưu lượng | Tạo thêm Pod chỉ vì Service thiếu backend |

**Quan hệ chính:** Deployment controller điều khiển **ReplicaSet**, ReplicaSet controller điều khiển **Pod**; scheduler và kubelet tiếp tục xử lý việc đặt/chạy Pod. Đó là chuỗi nhiều vòng điều khiển phối hợp qua API, không phải một tác vụ khởi tạo container chạy thẳng từ lệnh `kubectl apply`.

Trong triển khai thực tế, nhiều controller chạy bên trong `kube-controller-manager`; controller mở rộng cũng có thể chạy riêng dưới dạng operator. Mỗi thành phần chỉ nên sửa những trường/tài nguyên thuộc phạm vi quản lý của mình. Nhiều vòng điều khiển độc lập dựa vào trạng thái chung được công bố qua API.

## 5. `spec`, `status`, `generation` và điều kiện hội tụ

### 5.1. `spec` biểu thị ý định, `status` ghi nhận quan sát

Với những tài nguyên hỗ trợ hai nhánh:

- `spec` mô tả phần cấu hình người dùng/controller khác yêu cầu hệ thống thực hiện.
- `status` là báo cáo do thành phần chịu trách nhiệm cập nhật về điều đã quan sát. Nhiều tài nguyên có **status subresource** để việc ghi trạng thái tách biệt khỏi cập nhật `spec`.
- `metadata` chứa các thông tin định danh và quản lý như `name`, `namespace`, `uid`, `resourceVersion`, `generation`, `labels` và `ownerReferences`.

Khi viết manifest, thường khai báo `spec` và các metadata cần thiết; **không nên coi việc tự đặt `status.readyReplicas: 3` là cách làm ba Pod sẵn sàng**. Trạng thái sẵn sàng phải đến từ những quan sát thực của hệ thống.

### 5.2. `metadata.generation` và `status.observedGeneration`

Giả sử bạn đổi `spec.replicas` từ 3 thành 5. Ở nhiều tài nguyên như Deployment, `metadata.generation` tăng vì cấu hình mong muốn thay đổi. Controller có thể chưa xử lý thế hệ mới ngay lập tức; lúc đó `status.observedGeneration` còn cũ.

| Trường hợp | Có thể suy ra |
|---|---|
| `observedGeneration < generation` | Controller chưa xác nhận đã quan sát thế hệ mong muốn mới nhất trong báo cáo hiện tại |
| `observedGeneration = generation` | Controller đã ghi nhận thế hệ mới; **chưa chứng minh** workload đã sẵn sàng |
| `readyReplicas < spec.replicas` | Chưa đủ số replica Ready theo trạng thái mới nhất được báo |
| `observedGeneration` không có | Không thể dùng phép so sánh này; phải dựa vào cơ chế/status của loại đối tượng tương ứng |

**Cực kỳ quan trọng:** generation khớp không có nghĩa quá trình rollout hoàn thành. Controller có thể đã quan sát `spec` mới nhưng Pod vẫn đang kéo image, chờ scheduler hoặc thất bại readiness.

`metadata.resourceVersion` là giá trị dùng để theo dõi phiên bản lưu trữ và kiểm soát cập nhật cạnh tranh đối tượng qua API. Nó **khác** `generation`; đừng dùng nó như bộ đếm thay đổi cấu hình `spec` hoặc so sánh giá trị giữa những tài nguyên để suy ra thứ tự toàn cục của cluster.

### 5.3. `conditions` mô tả tình hình có ý nghĩa

Nhiều tài nguyên ghi nhận danh sách điều kiện trong `status.conditions`. Với Deployment, ví dụ:

```yaml
status:
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
    - type: Progressing
      status: "True"
      reason: NewReplicaSetAvailable
```

Đây là **đoạn minh họa**, không phải trạng thái bảo đảm cho mọi Deployment. `type`, `status`, `reason`, `message` và thời điểm chuyển trạng thái giúp giải thích tình hình của controller. Một Deployment có thể báo `Progressing=True` trong quá trình cập nhật nhưng vẫn thiếu số Pod Ready mong muốn ở một thời điểm. Sau khi vượt quá `progressDeadlineSeconds` mà không đạt tiến triển cần thiết, điều kiện `Progressing` có thể chuyển `False` với lý do `ProgressDeadlineExceeded`.

Không nên suy ra rằng mọi loại tài nguyên có cùng điều kiện, cùng cách đo hoặc cùng ý nghĩa của `Available`. Chẳng hạn Pod có các condition riêng như `Ready`; Deployment có `Progressing` và `Available`.

### 5.4. Khi nào có thể coi workload hội tụ?

Với ví dụ Deployment đơn giản, nên kiểm tra kết hợp:

1. Controller đã quan sát cấu hình mới nhất (nếu đối tượng hỗ trợ `observedGeneration`).
2. Rollout đạt trạng thái thành công theo `kubectl rollout status`.
3. `updatedReplicas`, `readyReplicas` và `availableReplicas` phù hợp với số replica và chiến lược yêu cầu.
4. Pod không có sự kiện lỗi chưa được giải quyết; Service có endpoint sẵn sàng nếu workload cần phục vụ qua mạng.
5. Ứng dụng vượt qua kiểm tra chức năng và metric vận hành cần thiết.

Điều kiện 1–4 cho biết mức độ hội tụ ở Kubernetes; điều kiện 5 xác nhận chất lượng dịch vụ thực tế. **Không có một số duy nhất trong `status` đủ chứng minh mọi thứ hoạt động đúng.**

## 6. Một ví dụ xuyên suốt: Deployment cần ba Pod

Giả sử Deployment `web` khai báo `replicas: 3`, với nhãn Pod `app: web` và readiness probe ở cổng 80.

### 6.1. Khi chưa có Pod nào

Deployment controller tạo/điều chỉnh ReplicaSet với mục tiêu 3. ReplicaSet controller tạo Pod; scheduler tìm Node; kubelet yêu cầu runtime khởi chạy container. Pod có thể chuyển từ `Pending` sang `Running` rồi `Ready`. Điều kiện sức khỏe và khởi động quyết định thời điểm Pod trở thành endpoint có thể phục vụ, không chỉ sự tồn tại của container.

### 6.2. Khi một Pod bị xóa

Giả sử lúc T1 có ba Pod. Người vận hành xóa một Pod của Deployment:

```text
Trước:  Desired = 3   Observed = 3   Ready = 3
Xóa:    Desired = 3   Observed = 2   Ready = 2
Đối soát: ReplicaSet controller yêu cầu tạo 1 Pod mới
Trong lúc chờ: Desired = 3   Observed = 3   Ready = 2
Sau khởi động: Desired = 3   Observed = 3   Ready = 3
```

Các con số là ví dụ diễn tiến logic; thời điểm báo trạng thái thực tế có thể khác vì các thành phần cập nhật bất đồng bộ. Pod mới có thể có tên, IP và Node khác. **Đó là lý do ứng dụng nên truy cập qua Service, không dựa vào IP tĩnh của Pod.**

Nếu xóa một **Pod độc lập** không thuộc controller duy trì Pod, Kubernetes không có lý do để tự sinh bản sao tương ứng. Cơ chế khôi phục phụ thuộc vào loại controller và ý định đã khai báo.

### 6.3. Khi thay đổi từ ba lên năm bản sao

Nếu người quản trị chạy:

```bash
kubectl scale deployment/web --replicas=5
```

thì câu lệnh thay đổi **`spec.replicas` của Deployment** qua API. Desired state lúc này là 5. ReplicaSet controller sẽ cố tạo thêm hai Pod (thông qua ReplicaSet được Deployment quản lý). Nó không cần chờ người quản trị chọn máy để chạy từng container.

Nếu hai Pod mới không có Node đủ tài nguyên, cả hai có thể vẫn `Pending`. Kubernetes đã tiếp nhận mục tiêu nhưng **chưa thực hiện được** vì scheduling không có lời giải hợp lệ.

### 6.4. Khi đổi image

Với một Deployment, cập nhật mẫu Pod (ví dụ image) thường dẫn đến việc Deployment controller tạo ReplicaSet cho revision mới và tiến hành rollout theo chiến lược khai báo.

```mermaid
flowchart TD
    D["Deployment web: version B, replicas 3"] --> Old["ReplicaSet cũ: version A"]
    D --> New["ReplicaSet mới: version B"]
    Old --> OP["Pod version A còn phục vụ"]
    New --> NP["Pod version B đang tạo/khởi động"]
    NP --> R{"Readiness đạt?"}
    R -->|Có| AV["Pod version B có thể nhận lưu lượng"]
    R -->|Không| WAIT["Chưa Ready; controller tiếp tục theo dõi"]
    AV --> Down["Giảm replica cũ theo chiến lược rollout"]
```

Nếu image không tải được, Pod mới không thể Ready. Controller có thể tiếp tục theo dõi, ghi điều kiện thất bại tiến triển, trong khi bản cũ được giữ lại tùy `maxUnavailable`, `maxSurge` và trạng thái cluster. **Kubernetes không tự tạo ra một image hợp lệ, không tự sửa lỗi ứng dụng và không mặc định rollback chỉ vì rollout không tiến triển.** Việc sửa image hoặc quyết định rollback cần người vận hành/hệ thống tự động hóa có cấu hình tương ứng.

### 6.5. Khi HPA tham gia

Horizontal Pod Autoscaler (HPA) là một controller khác có thể điều chỉnh số replica của đối tượng mục tiêu theo metric. Khi HPA hoạt động, số `spec.replicas` có thể được HPA cập nhật qua subresource `scale`.

Nếu bạn tự `kubectl scale` Deployment trong khi HPA đang điều khiển cùng workload, HPA có thể thay đổi lại số replica trong lần tính toán tiếp theo. Tình huống này khác với việc ReplicaSet “không nghe lệnh”: có **hai nguồn cùng thay đổi desired state ở các tầng khác nhau**.

HPA **không tạo thêm Node**. Nếu metrics cho biết cần 10 Pod nhưng cluster chỉ xếp được 6, số Pod mới có thể vẫn chờ. Autoscaler dành cho Node, nếu được tích hợp, là cơ chế riêng với điều kiện và giới hạn riêng.

## 7. Đối soát qua nhiều tầng và các nguồn sự thật

Điều phối Kubernetes là sự hợp tác của nhiều vòng điều khiển:

```mermaid
flowchart TB
    Git["Git / quy trình phát hành: manifest kỳ vọng"] -->|Công cụ CD/GitOps nếu được triển khai| APISpec["API: Deployment spec"]
    APISpec --> DC["Deployment controller"]
    DC --> RS["ReplicaSet spec/status"]
    RS --> RC["ReplicaSet controller"]
    RC --> Pods["Các đối tượng Pod"]
    Pods --> SCH["Scheduler / kubelet / runtime"]
    SCH --> Actual["Container và readiness thực tế"]
    Actual -. "Báo cáo trạng thái" .-> Pods
    Pods -. "Quan sát Pod" .-> RC
    RS -. "Quan sát ReplicaSet" .-> DC
```

**Một đối tượng có thể là trạng thái mong muốn của vòng này nhưng là kết quả được quan sát của vòng khác.** Ví dụ ReplicaSet là kết quả Deployment controller tạo ra; đối với ReplicaSet controller, `ReplicaSet.spec.replicas` chính là mục tiêu cần thực thi thông qua Pod.

### 7.1. API hiện tại và cấu hình khai báo bên ngoài

Trong Kubernetes thuần túy, controller thực thi dựa trên cấu hình đối tượng **hiện được API server chấp nhận**. Tệp YAML đang nằm trong thư mục của bạn không tự khiến cluster thay đổi cho đến khi một tác nhân áp dụng nó.

Giả sử Git lưu `replicas: 3` nhưng người vận hành chạy `kubectl scale ... --replicas=5`:

- API nhận giá trị `spec.replicas=5`; Deployment/ReplicaSet cố gắng đạt 5.
- Sự khác biệt giữa Git (3) và API (5) là **configuration drift giữa nguồn khai báo ngoài cluster và trạng thái hiện hành**.
- Chỉ khi có công cụ/quy trình GitOps hoặc một thao tác áp dụng cấu hình có quản lý trường tương ứng thì API mới có thể được đưa về 3. Việc áp dụng lại manifest và kết quả cuối còn phụ thuộc cơ chế quản lý field, quyền và xung đột cập nhật.

Đừng giả định Kubernetes tự đọc file Git hoặc tự ưu tiên tệp YAML cũ hơn yêu cầu vừa ghi qua API.

### 7.2. Khi hai controller cùng tác động một trường

Nếu hai hệ thống liên tục ghi các giá trị khác nhau vào cùng một trường, chúng có thể tạo vòng lặp cập nhật qua lại (*controller fight*). Ví dụ, automation A yêu cầu 3 replica trong khi automation B cố giữ 5 replica. Đây là vấn đề quyền sở hữu và thiết kế điều khiển, không phải lỗi ngẫu nhiên của scheduler.

Giảm xung đột bằng cách:

1. Xác định nguồn chịu trách nhiệm quản lý mỗi nhóm trường/cấu hình.
2. Để HPA quản lý replica theo đúng chính sách khi có HPA; tránh automation khác liên tục ghi đè số bản sao.
3. Kiểm tra `managedFields`, event và lịch sử thay đổi khi thấy cấu hình bị “tự đổi”.
4. Cấp quyền RBAC đủ dùng để giảm khả năng cập nhật ngoài quy trình.

### 7.3. Operator cũng là controller

**Operator** thường mở rộng Kubernetes bằng CustomResourceDefinition (CRD) và controller riêng, ví dụ quản lý một hệ thống database. Người dùng khai báo một tài nguyên mới như `DatabaseCluster`, operator quan sát cấu hình, tạo StatefulSet, Service, PVC hoặc tương tác với API khác để đáp ứng ý định.

Nhưng operator chỉ làm được những gì nó được thiết kế để làm, có quyền thực hiện và có hạ tầng hỗ trợ. Không nên suy luận “có operator” đồng nghĩa hệ thống bảo đảm dữ liệu nhất quán hoặc khôi phục được mọi lỗi.

## 8. Vì sao trạng thái mong muốn không luôn đạt ngay?

Kubernetes là hệ thống **bất đồng bộ** và thường đạt **nhất quán cuối cùng** (*eventual consistency*) khi điều kiện phù hợp. Các yếu tố gây chậm hoặc cản trở:

- **Độ trễ quan sát:** sự kiện/watch, cache, lệnh gọi API và báo cáo trạng thái cần thời gian.
- **Giới hạn tài nguyên:** không Node nào đủ CPU/RAM requests, hết quota, hết IP Pod, volume chưa được gắn hoặc chưa có Node thỏa topology.
- **Lỗi hạ tầng:** Node `NotReady`, registry không truy cập được, plugin CNI/CSI lỗi, API server không sẵn sàng.
- **Lỗi ứng dụng:** image sai, tiến trình crash, cấu hình không hợp lệ, probe thất bại.
- **Chính sách và quyền:** RBAC từ chối hành động, admission policy từ chối Pod, image policy chặn image.
- **Các bộ điều khiển xung đột:** nhiều nguồn cùng ghi desired state không tương thích.
- **Phụ thuộc bên ngoài:** hệ thống database, DNS, dịch vụ mạng hoặc backend lưu trữ không đáp ứng.

### “Hội tụ” phụ thuộc vào điều kiện, không phải lời hứa thời gian

Một số Pod vẫn `Pending` trong nhiều giờ nếu thiếu tài nguyên; một Deployment có thể báo `ProgressDeadlineExceeded` nếu không có tiến triển đủ theo cấu hình. Kubernetes cố tiếp tục đối soát trong khả năng của nó nhưng **không bảo đảm** mọi mục tiêu đều đạt được. Người vận hành phải nhận biết các nguyên nhân cần can thiệp.

### Cơ chế thử lại và trạng thái `CrashLoopBackOff`

Container lỗi có thể được kubelet khởi động lại theo chính sách `restartPolicy` của Pod và thuật toán backoff. Trạng thái `CrashLoopBackOff` biểu thị một nguyên nhân/độ trễ khởi động lại đã được quan sát; không đồng nghĩa Deployment controller liên tục tạo một Pod mới mỗi lần tiến trình crash. Cùng Pod có thể trải qua nhiều lần container restart.

Phân biệt:

- **Pod bị xóa/không còn tồn tại:** controller quản lý số Pod có thể tạo Pod khác.
- **Container trong Pod bị crash:** kubelet có thể restart container theo chính sách.
- **Node không còn đáp ứng:** cơ chế phát hiện, taint/eviction và controller có thể tham gia tạo Pod thay thế, tùy tình hình và thời gian cấu hình.

## 9. Thực hành: quan sát một vòng đối soát có thật

Thực hành sau chạy trên cluster lab. Tất cả tài nguyên nằm trong Namespace `reconcile-lab`; chỉ thực hiện trên môi trường mà bạn được phép tạo và xóa tài nguyên.

### 9.1. Điều kiện và kiểm tra context

Bạn cần `kubectl` đã cấu hình, cluster có Node đủ tài nguyên, quyền tạo Namespace/Deployment/Service và khả năng tải image NGINX từ registry.

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

Kiểm tra chắc chắn context không phải cluster production hoặc cluster chia sẻ có quy định hạn chế trước khi tiếp tục.

### 9.2. Tạo file `reconcile-demo.yaml`

Lưu nội dung sau nguyên vẹn:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: reconcile-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: reconcile-lab
  labels:
    app: web
spec:
  replicas: 3
  progressDeadlineSeconds: 120
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: reconcile-lab
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Phân tích mục đích:

| Cấu hình | Vai trò với đối soát |
|---|---|
| `Deployment.spec.replicas: 3` | Đặt mục tiêu số Pod cần duy trì |
| `selector.matchLabels` | Chỉ rõ tập Pod Deployment/ReplicaSet quản lý, kết hợp label trên mẫu Pod |
| `template.spec.containers` | Đặt mục tiêu cấu hình container cho các Pod mới |
| `readinessProbe` | Cung cấp tín hiệu Pod sẵn sàng nhận lưu lượng qua Service |
| `requests` | Cho scheduler thông tin để chọn Node phù hợp |
| `strategy.rollingUpdate` | Quy định cách đối soát khi có phiên bản mẫu Pod mới |
| `Service.spec.selector` | Xác định Pod nào là ứng viên backend của Service |

Đây là ứng dụng phục vụ trang mặc định NGINX, không lưu trạng thái nghiệp vụ. Image/tag chỉ phục vụ lab; ở production cần chọn image được duy trì, kiểm tra nguồn và cân nhắc pin bằng digest. `maxUnavailable: 0` hỗ trợ chiến lược cập nhật có kiểm soát nhưng không bảo đảm tuyệt đối không có lỗi dịch vụ.

### 9.3. Gửi desired state và quan sát tiến triển

```bash
# Kiểm tra cú pháp và kết quả dựng đối tượng phía client trước khi ghi
kubectl apply --dry-run=client -f reconcile-demo.yaml

# Tạo các đối tượng
kubectl apply -f reconcile-demo.yaml

# Quan sát Deployment, ReplicaSet, Pod và Service
kubectl -n reconcile-lab get deployments,replicasets,pods,services -o wide

# Theo dõi rollout với thời gian chờ giới hạn
kubectl -n reconcile-lab rollout status deployment/web --timeout=180s

# Quan sát trạng thái Deployment được Kubernetes báo cáo
kubectl -n reconcile-lab get deployment web -o yaml
```

Namespace `reconcile-lab` chưa tồn tại trước lần áp dụng đầu tiên. Vì vậy, ví dụ dùng `--dry-run=client` để kiểm tra trước khi tạo; `--dry-run=server` trên cả tập manifest lúc này có thể bị từ chối với tài nguyên nằm trong Namespace chưa được tạo. Sau khi Namespace tồn tại, bạn có thể dùng server-side dry-run để kiểm tra thêm các ràng buộc của API/admission trước những lần thay đổi tiếp theo.

Trong output của `get deployment web -o yaml`, hãy tìm:

- `spec.replicas`: điều bạn yêu cầu.
- `metadata.generation`: thế hệ cấu hình hiện tại.
- `status.observedGeneration`: thế hệ đã được controller ghi nhận.
- `status.replicas`, `updatedReplicas`, `readyReplicas`, `availableReplicas`: các dạng tiến độ khác nhau.
- `status.conditions`: controller nói gì về tính sẵn sàng và tiến triển.

**Kết quả dự kiến khi thành công:** ba Pod `Ready`, Deployment đạt rollout thành công và Service có backend phù hợp. Nếu vẫn `Pending` hoặc `ImagePullBackOff`, ghi nhận chính xác lý do trước khi thay đổi manifest.

Bạn cũng có thể xem trạng thái gọn:

```bash
kubectl -n reconcile-lab get deployment web
kubectl -n reconcile-lab get pods -l app=web -o wide
kubectl -n reconcile-lab get endpointslices \
  -l kubernetes.io/service-name=web
```

### 9.4. Quan sát phản ứng khi một Pod biến mất

Lấy tên một Pod thật từ output:

```bash
kubectl -n reconcile-lab get pods -l app=web
```

Trong terminal thứ nhất, theo dõi:

```bash
kubectl -n reconcile-lab get pods -l app=web -w
```

Trong terminal thứ hai, xóa **một Pod thuộc lab**:

```bash
kubectl -n reconcile-lab delete pod <ten-pod-trong-lab>
```

Thay `<ten-pod-trong-lab>` bằng tên được lấy ở bước trước; không sao chép nguyên dấu ngoặc nhọn. Bạn sẽ thấy Pod cũ biến mất/đi vào `Terminating` rồi một Pod mới được tạo. Đợi Pod mới Ready để thấy số bản sao quay về mục tiêu.

Giải thích kết quả:

1. Bạn thay đổi **observed state** bằng cách xóa Pod, nhưng **`spec.replicas` vẫn bằng 3**.
2. ReplicaSet controller phát hiện thiếu Pod thuộc quyền quản lý.
3. Nó yêu cầu API tạo Pod thay thế.
4. Scheduler/kubelet xử lý phần gán Node, tạo container và báo readiness.
5. Deployment status dần phản ánh số bản sao quan sát được.

Đây là minh chứng cụ thể của đối soát. Việc xóa một Pod trong lab là để quan sát cơ chế; không dùng xóa Pod liên tục để che giấu nguyên nhân lỗi ứng dụng.

### 9.5. Đổi desired state và xem controller phản ứng

```bash
# Đổi mục tiêu từ 3 lên 5
kubectl -n reconcile-lab scale deployment/web --replicas=5
kubectl -n reconcile-lab get deployment web
kubectl -n reconcile-lab get pods -l app=web
kubectl -n reconcile-lab rollout status deployment/web --timeout=180s

# Đưa mục tiêu về 3
kubectl -n reconcile-lab scale deployment/web --replicas=3
kubectl -n reconcile-lab get deployment web
kubectl -n reconcile-lab get pods -l app=web
```

Hãy so sánh `metadata.generation`, `status.observedGeneration` và số bản sao trước/sau. Khác với xóa Pod, lệnh `scale` **thay đổi giá trị mong muốn**; vì thế controller chủ động bổ sung hoặc thu hẹp số bản sao thay vì duy trì giá trị cũ.

Nếu không có đủ Node/CPU/RAM, lệnh yêu cầu 5 replica vẫn có thể được API chấp nhận, nhưng kết quả chưa đạt 5 Pod `Ready`. Đây là tình huống phù hợp để chuyển sang bước khắc phục sự cố, không nên tiếp tục tăng replica.

### 9.6. Thử một rollout không thể hội tụ (tùy chọn)

Chỉ thực hiện trên lab, sau khi đã hoàn thành các bước trên. Cố tình đặt image tag không tồn tại:

```bash
kubectl -n reconcile-lab set image deployment/web nginx=nginx:tag-khong-ton-tai
kubectl -n reconcile-lab get pods -l app=web
kubectl -n reconcile-lab describe deployment web
kubectl -n reconcile-lab rollout status deployment/web --timeout=60s
```

Bạn có thể thấy Pod mới không kéo được image và rollout status kết thúc không thành công sau timeout. Controller có thể tiếp tục thử, nhưng không thể làm tag sai biến thành image hợp lệ. Tùy chiến lược, các Pod cũ có thể tiếp tục chạy để phục vụ lưu lượng.

Khôi phục về revision trước:

```bash
kubectl -n reconcile-lab rollout undo deployment/web
kubectl -n reconcile-lab rollout status deployment/web --timeout=180s
kubectl -n reconcile-lab get pods -l app=web
```

**Rollback sửa mẫu Pod được triển khai**, không tự hoàn tác dữ liệu, thay đổi schema hoặc tác động bên ngoài của ứng dụng. Một hệ thống thật cần kiểm tra tương thích và kế hoạch rollback riêng.

### 9.7. Dọn dẹp

Chỉ xóa khi bạn chắc chắn Namespace `reconcile-lab` được tạo riêng cho bài học và không chứa tài nguyên của người khác:

```bash
kubectl config current-context
kubectl -n reconcile-lab get all
kubectl delete namespace reconcile-lab
```

Xóa Namespace sẽ xóa các tài nguyên thuộc namespace theo vòng đời xóa Kubernetes. Không thực hiện với Namespace dùng chung.

## 10. Chẩn đoán khi vòng đối soát chưa đạt mục tiêu

Để tìm nguyên nhân, hãy lần lượt hỏi: **desired state là gì → controller nào chịu trách nhiệm → controller đã quan sát phiên bản mới chưa → nó đã tạo đối tượng trung gian chưa → khâu thực thi nào thất bại?**

### 10.1. Quy trình kiểm tra theo tầng

```bash
# Mục tiêu và tiến độ của Deployment
kubectl -n reconcile-lab get deployment web -o yaml
kubectl -n reconcile-lab describe deployment web
kubectl -n reconcile-lab rollout status deployment/web --timeout=60s

# ReplicaSet nào được tạo, số Pod thực tế ra sao?
kubectl -n reconcile-lab get replicasets,pods -o wide

# Tìm sự kiện về scheduling, image, probe và volume
kubectl -n reconcile-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n reconcile-lab describe pod <ten-pod-trong-lab>

# Đọc log khi container đã từng khởi chạy
kubectl -n reconcile-lab logs <ten-pod-trong-lab> -c nginx --tail=100
kubectl -n reconcile-lab logs <ten-pod-trong-lab> -c nginx --previous --tail=100

# Kiểm tra endpoint mà Service thấy
kubectl -n reconcile-lab get service web
kubectl -n reconcile-lab get endpointslices \
  -l kubernetes.io/service-name=web
```

`--previous` chỉ đọc được log nếu container đã có lần chạy trước đó. Nếu container chưa bao giờ khởi động, cần dựa vào sự kiện kéo image/scheduling; lỗi “previous terminated container not found” không chứng minh API lỗi.

### 10.2. Nối triệu chứng với vòng điều khiển liên quan

| Triệu chứng | Thành phần/tầng cần kiểm tra trước | Nguyên nhân có thể xảy ra và hướng xử lý |
|---|---|---|
| `spec.replicas=5` nhưng chỉ có 3 Pod | Deployment/ReplicaSet, Events | Chưa tạo được Pod, quota/admission từ chối, lỗi controller hoặc đang chờ cập nhật |
| 5 Pod tồn tại nhưng 2 Pod `Pending` | Scheduler, Node, PVC, Events | Thiếu tài nguyên, taint/toleration, affinity không phù hợp, volume chưa cấp được |
| Pod `ImagePullBackOff` | kubelet/runtime, registry | Tag sai, quyền kéo image, mạng tới registry; sửa image/credentials |
| Pod `CrashLoopBackOff` | kubelet, container/app | Tiến trình thoát, cấu hình sai, OOM, liveness quá gắt; xem log và restart count |
| Pod `Running` nhưng `Ready=False` | Readiness, kết nối app | HTTP probe không đạt hoặc app chưa sẵn sàng; kiểm tra cổng và endpoint |
| Deployment không hoàn thành rollout | Deployment condition, ReplicaSet mới, Events | Pod mẫu mới không Ready, thiếu tài nguyên hoặc bị chính sách chặn |
| Service không có endpoint sẵn sàng | Service selector, Pod labels, readiness, EndpointSlice | Label không khớp, Pod không Ready, hoặc thiếu workload |
| Replica liên tục thay đổi không theo mong đợi | HPA, GitOps, field ownership, automation | Nhiều nguồn thay đổi `spec.replicas` |
| Controller đã quan sát generation mới nhưng không đạt Ready | Pod, Node, runtime, ứng dụng | Đã nhận yêu cầu nhưng còn lỗi thực thi; đừng nhầm “observed” với “succeeded” |

### 10.3. Tránh suy luận sai khi xử lý

**Sai:** “`kubectl apply` thành công nghĩa là Deployment có đủ Pod chạy.”  
**Đúng:** API đã tiếp nhận thay đổi; kiểm tra rollout, trạng thái Pod và readiness để xác nhận hậu quả của thay đổi.

**Sai:** “`status.observedGeneration = metadata.generation` nghĩa là ứng dụng ổn định.”  
**Đúng:** Controller đã quan sát thế hệ mới; ứng dụng vẫn có thể chưa Ready hoặc đang lỗi.

**Sai:** “Pod có container restart nên ReplicaSet phải tạo Pod mới.”  
**Đúng:** kubelet có thể restart container trong cùng Pod; ReplicaSet chủ yếu duy trì số Pod thuộc quyền quản lý.

**Sai:** “Cluster có HPA là tự chữa được mọi thiếu hụt tài nguyên.”  
**Đúng:** HPA tăng số replica mong muốn; scheduler và năng lực Node quyết định Pod có được chạy hay không.

**Sai:** “Kubernetes sẽ tự rollback nếu cập nhật image bị lỗi.”  
**Đúng:** rollout có thể dừng tiến triển và báo điều kiện; rollback chỉ diễn ra khi người vận hành hoặc automation có thiết kế thực hiện.

**Sai:** “Một Pod `Running` bảo đảm Service có thể chuyển request đến nó.”  
**Đúng:** cần kiểm tra readiness, selector, endpoint, network policy, cổng ứng dụng và cơ chế Service.

## 11. Liên hệ với vận hành an toàn trên cluster

Hiểu cơ chế đối soát giúp phân biệt **điều nên khai báo** với **điều cần xác minh**. Với workload thực tế:

1. **Khai báo rõ mục tiêu:** lưu manifest có phiên bản, đặt CPU/memory requests hợp lý, dùng readiness/liveness/startup probes phù hợp hành vi ứng dụng và quy định chiến lược rollout.
2. **Xác định nguồn quản lý:** tránh để GitOps, HPA và script thủ công cùng liên tục sửa một trường không có quy ước.
3. **Theo dõi cả spec và status:** quan sát `generation`, số replica mong muốn/Ready/Available, conditions, events, log và các chỉ số nghiệp vụ.
4. **Giới hạn blast radius:** thao tác trong Namespace phù hợp, kiểm tra context, cấu hình RBAC theo nguyên tắc đủ dùng, dùng quota và policy khi cần.
5. **Coi storage và mạng là điều kiện hội tụ:** Pod cần PVC, CNI, DNS, endpoint hoặc backend bên ngoài đều có thể không Ready dù Deployment/ReplicaSet đang hoạt động đúng.
6. **Xác định tiêu chí rollout thành công:** một Deployment Available không thay thế kiểm tra API nghiệp vụ, latency, tỷ lệ lỗi, khả năng tương thích schema và hoạt động đọc/ghi dữ liệu.
7. **Dự liệu sự cố không thể tự phục hồi:** Node hết chỗ, registry lỗi, DB không nhất quán hoặc mất dữ liệu cần cảnh báo, runbook, backup và phương án khôi phục riêng.
8. **Thiết kế độ sẵn sàng thực sự:** nhiều replica, topology spread, PodDisruptionBudget, graceful shutdown và giám sát phù hợp có thể hỗ trợ, nhưng không loại bỏ hoàn toàn gián đoạn.

Controller giúp thực thi mục tiêu bạn nêu. Nếu mục tiêu không chính xác (ví dụ đặt `replicas: 0` cho API đang cần hoạt động) thì controller vẫn có thể làm chính xác việc “đưa về 0”; đây là lý do review cấu hình và kiểm soát thay đổi quan trọng.

## 12. Bài tập suy luận và tự kiểm tra

### Bài 1 — Phân biệt điều muốn và điều có

Một Deployment báo:

```text
spec.replicas              = 4
status.replicas            = 4
status.updatedReplicas     = 4
status.readyReplicas       = 2
metadata.generation        = 9
status.observedGeneration  = 9
```

Hãy trả lời:

- Controller đã quan sát thế hệ mới nhất chưa?
- Đã đủ bốn replica Ready chưa?
- Từ các trường trên có thể kết luận Service phục vụ đủ lưu lượng hay chưa?
- Ba lệnh bạn sẽ chạy tiếp để điều tra là gì?

**Gợi ý hướng giải:** generation đã khớp, nhưng readiness mới đạt 2/4. Cần xem Pod, readiness probe, event/log, endpoint và metric ứng dụng; trạng thái trên không đủ để khẳng định mức đáp ứng của Service.

### Bài 2 — Điều gì sẽ được Kubernetes “sửa”?

Cho Deployment quản lý 3 Pod; đánh giá Kubernetes có thể tự đưa số bản sao về 3 hay cần con người can thiệp:

| Sự kiện | Dự đoán có căn cứ |
|---|---|
| Bạn xóa một Pod đang hoạt động | ReplicaSet controller có thể tạo Pod thay thế nếu điều kiện cluster cho phép |
| Bạn sửa Deployment `spec.replicas` thành 2 | Mục tiêu mới chính là 2; controller sẽ cố thu hẹp xuống 2 |
| Tất cả Pod dùng sai image tag | Controller vẫn cố thực thi nhưng không thể tự sửa tag sai |
| Scheduler không có Node đủ tài nguyên | Pod có thể `Pending` cho đến khi điều kiện tài nguyên thay đổi |
| App trả HTTP 500 dù readiness probe chỉ kiểm tra `/healthz` trả 200 | Kubernetes có thể coi Pod Ready; cần tín hiệu/kiểm tra nghiệp vụ phù hợp |
| HPA được cấu hình tăng replica theo metric | HPA có thể đổi desired replica; việc chạy Pod mới còn phụ thuộc scheduler/Node |

### Bài 3 — Chẩn đoán một vòng điều khiển “đứng yên”

Hãy vẽ chuỗi:

```text
Deployment.spec
    -> ReplicaSet.spec
    -> Pod đã tạo
    -> Pod đã được scheduler gán Node
    -> Container chạy
    -> Pod Ready
    -> Service có endpoint sẵn sàng
```

Tại mỗi mũi tên, ghi **một bằng chứng** có thể thu thập bằng `kubectl get`, `describe`, `logs` hoặc `get events`. Mục tiêu là tìm được mắt xích thất bại đầu tiên thay vì xóa/tạo lại tất cả tài nguyên mà không hiểu nguyên nhân.

### Câu hỏi ghi nhớ

1. Vì sao Kubernetes cần nhiều vòng điều khiển liên tục thay vì một lệnh triển khai đồng bộ?
2. Desired state của ReplicaSet controller được lấy từ đối tượng nào khi Deployment quản lý nó?
3. Sự khác biệt giữa `metadata.generation` và `status.observedGeneration` là gì?
4. Vì sao một Deployment có `replicas = 3` nhưng chưa có đủ Pod Ready không nhất thiết chứng minh controller bị hỏng?
5. Khi một Pod bị xóa và khi một container trong Pod crash, thành phần nào thường chịu trách nhiệm khôi phục?
6. HPA, scheduler và Node autoscaler (nếu có) giải quyết ba vấn đề khác nhau ra sao?
7. Tại sao Git lưu `replicas: 3` nhưng API có `replicas: 5` không tự động bị Kubernetes đưa về 3?
8. Khi nào phải xử lý sự cố ứng dụng/dữ liệu dù mọi controller Kubernetes đều đang hoạt động như thiết kế?

## 13. Tổng kết kiến thức trọng tâm

**Trạng thái mong muốn** là mục tiêu được lưu trong các đối tượng Kubernetes, thường ở `spec`. **Trạng thái quan sát** được phản ánh một phần qua `status`, Pod, event, probe và các tín hiệu khác. **Vòng điều khiển** đọc chênh lệch, thực hiện hành động phù hợp và đánh giá lại. **Đối soát** là quá trình lặp lại đó, thông qua nhiều controller và thành phần thực thi, nhằm đưa cluster tiến về trạng thái đã khai báo.

Hãy ghi nhớ ba quy tắc vận hành:

- **API chấp nhận cấu hình không đồng nghĩa workload đã chạy đúng.** Cần kiểm tra rollout, readiness, endpoint và chức năng ứng dụng.
- **Controller không tự giải quyết những điều kiện bất khả thi.** Thiếu tài nguyên, sai image, sai chính sách, lỗi mạng/lưu trữ hoặc lỗi nghiệp vụ vẫn cần điều tra và sửa nguyên nhân.
- **Khai báo đúng và xác minh liên tục là một cặp không tách rời.** Khi hiểu controller nào chịu trách nhiệm cho từng tầng, bạn có thể triển khai, cập nhật, giám sát, autoscale và khắc phục sự cố Kubernetes một cách có căn cứ và an toàn hơn.
