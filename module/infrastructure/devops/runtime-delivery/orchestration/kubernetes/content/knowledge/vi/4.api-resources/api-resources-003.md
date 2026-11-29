# Phân biệt trạng thái khai báo với trạng thái quan sát được trong Kubernetes

## Mục tiêu học tập

Kubernetes điều phối workload bằng cách lưu **trạng thái mong muốn**, theo dõi **trạng thái đã quan sát** và liên tục cố gắng thu hẹp khoảng cách giữa hai bên. Hiểu được sự khác biệt này là nền tảng khi tạo Pod, Deployment và Service, đồng thời hỗ trợ việc cập nhật, giám sát, scheduling, lưu trữ, quản trị truy cập và autoscaling một cách an toàn.

Sau bài học, bạn có thể:

1. Phân biệt ý định trong manifest, trạng thái khai báo đã được API chấp nhận, trạng thái controller/kubelet đã báo cáo và trạng thái thực tế đang diễn ra trên node.
2. Nhận biết vai trò của các trường `spec`, `status`, `metadata.generation`, `status.observedGeneration`, `metadata.resourceVersion` và `conditions`.
3. Giải thích cách kube-apiserver, controller, scheduler, kubelet và container runtime hợp tác trong vòng lặp hòa giải (*reconciliation loop*).
4. Đọc kết quả `kubectl apply`, `get`, `describe` và `rollout status` để biết tài nguyên đã được ghi nhận hay đã vận hành theo mục tiêu.
5. Điều tra các tình huống Pod chưa Ready, rollout chưa hoàn thành và trạng thái bị trễ mà không sửa trực tiếp `status` hoặc can thiệp vào dữ liệu nội bộ của Kubernetes.

## 1. Bốn lớp trạng thái cần tách biệt

Hãy hình dung nhóm vận hành muốn ứng dụng web có **ba Pod sẵn sàng phục vụ**. Một tệp YAML khai báo `replicas: 3`, nhưng cluster có thể chỉ chạy được hai Pod do thiếu tài nguyên hoặc image tải thất bại. Tệp khai báo vẫn hợp lệ; quá trình điều phối chỉ chưa đạt mục tiêu.

Trong thực tế có bốn lớp thông tin:

| Lớp | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Ý định bên ngoài cluster** | Nhóm phát triển/CI-CD/GitOps đang muốn cấu hình nào? | Manifest trong Git chứa `spec.replicas: 3`. |
| **Trạng thái khai báo trong Kubernetes API** | API server hiện ghi nhận mong muốn nào? | Deployment được lưu có `spec.replicas: 3`. |
| **Trạng thái quan sát qua Kubernetes API** | Các thành phần Kubernetes đã báo cáo điều gì? | `status.readyReplicas: 2`, `status.availableReplicas: 2`. |
| **Trạng thái thực tế của hệ thống** | Tiến trình, mạng và tài nguyên thực sự ra sao ngay thời điểm đó? | Một container vừa bị OOM hoặc vừa vượt readiness probe nhưng chưa kịp cập nhật API. |

Hai lớp đầu không nhất thiết đồng nhất. Chẳng hạn, tệp Git vẫn muốn ba replica, nhưng một người dùng lệnh `kubectl scale` hoặc một HPA đã sửa cấu hình trong API thành bốn replica. Khi ấy, cần xác định **nguồn quản lý mong muốn** và ai đang có quyền ghi trường đó.

Hai lớp cuối cũng không nhất thiết đồng nhất theo từng mili giây. Trạng thái được ghi trong API phản ánh thông tin mà các thành phần đã quan sát **và gửi thành công**. Nó có thể chậm hơn diễn biến thật trên node.

> **Nguyên tắc:** `spec` diễn tả điều Kubernetes cần cố gắng tạo ra; `status` mô tả điều các thành phần có trách nhiệm đã quan sát và báo cáo. `status` không phải bản đo thời gian thực tuyệt đối.

### Sơ đồ mô hình trạng thái mong muốn

~~~mermaid
flowchart TB
    G["Manifest trong Git / CI-CD<br/>ý định của người vận hành"]
    U["kubectl apply / GitOps / API client"]
    A["kube-apiserver<br/>xác thực, admission, lưu đối tượng"]
    D[("Đối tượng API<br/>spec + status")]
    C["Controller / scheduler<br/>theo dõi và hòa giải"]
    K["Kubelet / container runtime<br/>tạo và vận hành workload"]
    O["Trạng thái quan sát<br/>Ready, replicas, conditions, events"]
    G --> U --> A
    A <--> D
    D -->|"watch / list"| C
    C -->|"tạo/cập nhật đối tượng qua API"| A
    A --> K
    K -->|"báo cáo status qua API"| A
    O -.->|"biểu diễn trong status"| D
    K -.-> O
~~~

Sơ đồ biểu thị luồng ý tưởng; trong vận hành thực, kubelet theo dõi các Pod đã gán node thông qua API, scheduler gán Pod và controller thao tác trên các đối tượng API. Các thành phần không truyền lệnh thực thi trực tiếp theo một đường duy nhất như trong sơ đồ.

## 2. `spec`, `status` và `metadata` nằm ở đâu?

Đối tượng Kubernetes thường có cấu trúc:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: state-lab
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
          image: nginx:stable
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
~~~

Đây là một **Deployment manifest đầu vào**. Nó chưa chứa `status` vì ứng dụng chưa được quan sát. Sau khi API server chấp nhận, controller có thể tạo ReplicaSet và Pod; kubelet bắt đầu khởi chạy container và báo cáo kết quả.

Khi xem bằng `kubectl get deployment web -o yaml`, bạn có thể gặp một trích đoạn như sau (số liệu **minh họa**, không phải kết quả chạy trên cluster hiện tại):

~~~yaml
metadata:
  generation: 2
  resourceVersion: "18420"
spec:
  replicas: 3
status:
  observedGeneration: 2
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 2
  availableReplicas: 2
  unavailableReplicas: 1
  conditions:
    - type: Available
      status: "False"
      reason: MinimumReplicasUnavailable
    - type: Progressing
      status: "True"
      reason: ReplicaSetUpdated
~~~

Trích đoạn trên diễn đạt: API ghi nhận mong muốn **ba replica**; controller đã xử lý thế hệ khai báo số 2; ba Pod thuộc phiên bản mới được tính vào tiến trình cập nhật, nhưng chỉ hai Pod Ready/Available theo quan sát gần nhất. Nó **không** chứng minh một Pod đã ngừng chạy: Pod đó có thể đang khởi động, chưa Ready hoặc gặp sự cố.

### So sánh các trường

| Trường | Ai cung cấp / vai trò | Có thể suy ra điều gì? |
|---|---|---|
| `metadata.name`, `namespace` | Danh tính tài nguyên trong API | Biết chính xác đối tượng đang kiểm tra. |
| `spec.replicas` | Người dùng, controller cấp cao hoặc HPA thay đổi qua API | Số replica Deployment **mong muốn ở hiện tại**. |
| `status.replicas` | Deployment controller tổng hợp | Số Pod thuộc Deployment được controller tính trong trạng thái quan sát. |
| `status.updatedReplicas` | Deployment controller | Số replica khớp Pod template mới của Deployment. |
| `status.readyReplicas` | Deployment controller, dựa trên trạng thái Pod | Số replica đã đạt điều kiện Ready. |
| `status.availableReplicas` | Deployment controller | Số replica đủ điều kiện Available, có xét `minReadySeconds` nếu cấu hình. |
| `status.conditions` | Controller tương ứng | Tín hiệu tiến trình, khả dụng, lỗi hoặc lý do; ý nghĩa cụ thể phụ thuộc `kind`. |
| `metadata.generation` | API server quản lý | Thế hệ của trạng thái khai báo; thường tăng khi `spec` thay đổi. |
| `status.observedGeneration` | Controller báo về, nếu loại tài nguyên hỗ trợ | Thế hệ khai báo mà controller đã quan sát/xử lý. |
| `metadata.resourceVersion` | API server | Mã phiên bản đối tượng dùng cho cập nhật có điều kiện và LIST/WATCH; phải coi là giá trị **opaque**. |

**Không đồng nhất `readyReplicas` với `availableReplicas`:** nếu Deployment đặt `minReadySeconds: 20`, Pod có thể đã Ready nhưng chưa đủ thời gian liên tục để được tính là Available. Ngoài ra, trong quá trình rolling update, trường `updatedReplicas` có thể chưa bằng `status.replicas` do còn Pod thuộc ReplicaSet cũ.

Một số trường status có thể **vắng mặt**, thay vì có giá trị 0, nhất là khi chưa có báo cáo. Vì vậy, không kết luận resource hỏng chỉ vì YAML chưa có `readyReplicas` ngay sau khi tạo.

## 3. Reconciliation: điều gì xảy ra sau khi khai báo?

Quá trình điều phối không diễn ra như một giao dịch đồng bộ tạo xong toàn bộ container rồi mới phản hồi lệnh. Vòng hòa giải nhận thay đổi từ Kubernetes API, so sánh trạng thái đã quan sát với mục tiêu, thực hiện một bước điều chỉnh rồi tiếp tục quan sát.

~~~mermaid
flowchart LR
    A["Đọc spec / watch thay đổi"]
    B["Quan sát đối tượng liên quan"]
    C{"Đã đạt mục tiêu?"}
    D["Tạo / sửa / xóa đối tượng<br/>qua Kubernetes API"]
    E["Cập nhật status, conditions"]
    F["Chờ sự kiện / retry / resync"]
    A --> B --> C
    C -->|"Chưa"| D --> E --> F --> A
    C -->|"Có"| E --> F
~~~

Với Deployment của ví dụ:

1. Người vận hành gửi YAML qua `kubectl apply`. kube-apiserver kiểm tra danh tính, quyền RBAC, admission, schema và chấp nhận hoặc từ chối thay đổi.
2. Khi ghi thành công, Deployment trong API có `spec.replicas: 3`. Thông báo `configured` hoặc `created` phản ánh thay đổi tài nguyên được chấp nhận, **không bảo đảm đã có ba Pod Ready**.
3. Deployment controller quan sát spec và quản lý ReplicaSet phù hợp với Pod template; ReplicaSet controller tiến hành tạo số Pod cần thiết.
4. Scheduler tìm node cho Pod chưa được gán; kết quả phụ thuộc requests, taints/tolerations, affinity, topology, tài nguyên và ràng buộc khác.
5. Kubelet trên node được chọn thực thi Pod qua container runtime và gửi Pod status tới API. Readiness/liveness/startup probe, khả năng tải image, volume và network ảnh hưởng kết quả.
6. Các controller tổng hợp Pod status, ghi Deployment status rồi tiếp tục hòa giải nếu còn chênh lệch.

Điểm quan trọng: trạng thái quan sát được **không phải mệnh lệnh để sửa trực tiếp**. Thường người vận hành sửa `spec` hoặc nguyên nhân ở lớp bên dưới, còn controller/kubelet cập nhật `status`.

### Vì sao vòng hòa giải có thể không hội tụ?

Kubernetes cố gắng đạt trạng thái mong muốn nhưng **không thể bảo đảm luôn hội tụ**. Ví dụ cluster thiếu CPU, bị cấm bởi NetworkPolicy hoặc không có storage class phù hợp thì một Pod có thể Pending lâu. Một image sai có thể khiến Pod ImagePullBackOff. Một readiness probe không đúng có thể khiến container chạy nhưng Pod chưa sẵn sàng nhận lưu lượng.

Khi chênh lệch kéo dài, Kubernetes thể hiện qua các trường status, conditions và Events; đôi lúc status còn trễ vì đường kết nối hoặc thành phần điều khiển gặp vấn đề. Việc khắc phục cần dựa trên tín hiệu cụ thể.

## 4. Thời điểm cập nhật: `generation` và `observedGeneration`

Khi người dùng thay đổi thông số khai báo của Deployment, chẳng hạn từ 3 lên 4 replica, API server thường tăng `metadata.generation`. Controller xử lý phiên bản spec mới, sau đó báo `status.observedGeneration` tương ứng.

Ví dụ đọc ngay sau một thay đổi:

~~~yaml
metadata:
  generation: 7
spec:
  replicas: 4
status:
  observedGeneration: 6
  readyReplicas: 3
~~~

Lúc này controller **chưa báo đã quan sát thế hệ 7**. Con số `readyReplicas: 3` có thể vẫn phản ánh tình trạng trước khi yêu cầu scale mới được xử lý. Chờ thêm và kiểm tra lại có ý nghĩa hơn là lập tức kết luận controller bị lỗi.

Sau khi `status.observedGeneration: 7`, ta chỉ biết controller đã xử lý thế hệ khai báo mới **đến mức nó báo nhận biết**. Điều đó **không đồng nghĩa** rollout thành công hay ứng dụng đã sẵn sàng. Cần tiếp tục kiểm tra `readyReplicas`, `updatedReplicas`, `availableReplicas`, `conditions` và tình trạng Pod.

Một số tài nguyên không cung cấp `status.observedGeneration` giống Deployment; không áp dụng cùng một phép kiểm cho mọi `kind`.

### `resourceVersion` khác `generation` ra sao?

- `metadata.generation` thường đại diện cho **thế hệ trạng thái mong muốn**. Nó hữu ích khi đối chiếu phiên bản spec mà controller đã nhìn thấy với `observedGeneration`.
- `metadata.resourceVersion` phục vụ cơ chế đồng bộ và xung đột cập nhật trong Kubernetes API, kể cả các lần thay đổi metadata hoặc status. Kubernetes yêu cầu client coi giá trị này là **opaque**: không cộng 1, không suy ra thời gian, không sắp xếp để so với đối tượng khác.
- `creationTimestamp` và `managedFields` là metadata khác; `managedFields` hỗ trợ theo dõi field manager/field ownership, nhưng không thay thế phép đo sức khỏe workload.

Nếu một người dùng sửa spec và một controller cập nhật status gần như đồng thời, `resourceVersion` có thể thay đổi ngay cả khi `generation` không tăng. Việc thấy hai giá trị khác nhau là bình thường.

## 5. Conditions và Events: đọc tín hiệu sao cho đúng

Status không chỉ có một chữ "Running" hay "Ready". Nhiều đối tượng khai báo các **condition** như những chỉ báo trạng thái có `type`, `status`, `reason`, `message` và thường có mốc thời gian chuyển trạng thái.

Ví dụ Deployment:

- `Available=True` cho biết Deployment đạt yêu cầu tối thiểu về khả dụng theo cách controller đánh giá; **không mặc nhiên chứng minh tất cả replica đã Ready hoặc ứng dụng đạt SLO**.
- `Progressing=True` cho biết rollout đã có tiến triển hoặc đã hoàn thành tùy `reason` và thời điểm; cần đọc thêm `reason`, không chỉ nhìn boolean.
- `Progressing=False` với `reason=ProgressDeadlineExceeded` chỉ ra rollout chưa đạt tiến trình mong đợi trong thời gian cho phép. Deployment controller báo tình trạng này; nó không tự động rollback Deployment về phiên bản cũ.
- `ReplicaFailure=True` có thể phản ánh controller gặp lỗi khi tạo/xóa replica, ví dụ lỗi quota.

Ví dụ Pod:

| Trường/condition | Câu hỏi cần trả lời |
|---|---|
| `status.phase` | Pod đang Pending, Running, Succeeded, Failed hay Unknown theo định nghĩa Pod phase? |
| `conditions[Ready]` | Pod hiện có được xem là sẵn sàng phục vụ lưu lượng không? |
| `conditions[ContainersReady]` | Các container được xét đã Ready chưa? |
| `containerStatuses[*].state` | Container đang Waiting, Running hay Terminated, lý do là gì? |
| `restartCount` | Container đã khởi động lại bao nhiêu lần theo báo cáo? |
| Events | Có sự kiện scheduling, pulling, mount volume hoặc probe thất bại không? |

**Pod `Running` chưa chắc Pod `Ready`.** `Running` thường nghĩa là Pod đã được gán node và container của nó đã được tạo, với ít nhất một container đang chạy hoặc trong quá trình khởi động/khởi động lại. Ready còn phụ thuộc điều kiện và các readiness gate.

**Events** giúp xem diễn biến như `FailedScheduling`, `FailedMount`, `BackOff`, `Unhealthy`. Tuy nhiên Events có thời hạn lưu trữ và có thể được gom lại; chúng là dữ liệu chẩn đoán hữu ích, không phải nhật ký bất biến đầy đủ. Log container và metric cũng thuộc lớp quan sát khác, không được tự động lưu đầy đủ vào `status`.

## 6. Cùng một nguyên tắc trên các loại tài nguyên khác nhau

Không phải mọi đối tượng đều có cấu trúc `spec/status` giống nhau. Hãy đọc schema và ý nghĩa của từng loại thay vì áp dụng máy móc các field của Deployment.

| Tài nguyên | Trạng thái khai báo (ví dụ) | Trạng thái quan sát (ví dụ) | Chênh lệch cần quan tâm |
|---|---|---|---|
| **Deployment** | `spec.replicas: 3`, Pod template | `readyReplicas: 2`, `conditions` | Chưa đủ replica sẵn sàng; rollout chưa hoàn tất. |
| **Pod** | Containers, resources, volumes, scheduling constraints | `phase`, `conditions`, `containerStatuses`, `podIP` | Image lỗi, container crash, probe chưa đạt. |
| **Service** | Selector, `ports`, `type` | Với LoadBalancer có thể có `status.loadBalancer.ingress` | Đã tạo Service nhưng chưa được cấp địa chỉ ngoài hoặc thiếu endpoint. |
| **PersistentVolumeClaim (PVC)** | Kích cỡ, access mode, storage class | `status.phase` (Pending/Bound/...) | Chưa được cấp/bind volume phù hợp. |
| **Job** | Template, `completions`, `parallelism` | `active`, `succeeded`, `failed`, `conditions` | Đã khai báo chạy tác vụ nhưng chưa hoàn thành mục tiêu. |
| **Node** | Một số thông tin chủ đích như `spec.unschedulable`, taints | Node conditions, capacity, allocatable | Node NotReady hoặc thiếu tài nguyên cho Pod mới. |
| **HorizontalPodAutoscaler (HPA)** | Đối tượng cần scale, min/max replica, metric mục tiêu | Replica và metric hiện tại/mong muốn trong HPA status | HPA muốn scale nhưng bị giới hạn, thiếu metric hoặc chưa hội tụ. |

### Service là ví dụ đặc biệt

Service loại `ClusterIP` có `spec.clusterIP` thường do API server cấp mặc định. Việc có `clusterIP` **không chứng minh có Pod nào đang Ready**. Để kiểm tra đường đi tới backend, đối chiếu:

~~~bash
kubectl -n state-lab get svc web -o wide
kubectl -n state-lab get pods -l app=web --show-labels
kubectl -n state-lab get endpointslices -l kubernetes.io/service-name=web
~~~

EndpointSlice được các controller cập nhật từ trạng thái Service/Pod và thuộc các tài nguyên API riêng. Service không thể biến một Pod chưa chạy thành ứng dụng sẵn sàng chỉ nhờ khai báo selector.

### HPA có thể thay đổi chính phần `spec` đang quan sát

Khi HPA quản lý Deployment, bộ điều khiển HPA có thể thay đổi replica mong muốn trên scale subresource dựa vào metric và chính sách. Khi ấy, `spec.replicas` trong API không nhất thiết còn bằng con số trong manifest Git. Nếu GitOps hay một lệnh `kubectl apply` liên tục áp lại trường replica khác, các bên có thể tranh quyền điều khiển trường này và gây dao động. Cần xác định ai sở hữu replica count và cấu hình pipeline phù hợp.

Vì vậy, khi thấy "drift", phân biệt:

- **Drift giữa Git và `spec`:** một tác nhân khác đã chỉnh desired state trong cluster.
- **Drift giữa `spec` và `status`:** controller chưa hoàn thành hoặc chưa thể hoàn thành điều phối.
- **Drift giữa `status` và thực tế:** quan sát/báo cáo trễ hoặc không cập nhật được, cần kiểm tra kubelet, API, probe và telemetry.

## 7. Thực hành: quan sát hành trình hội tụ của Deployment

**Môi trường:** một cluster thử nghiệm (kind, minikube hoặc cluster lab được cấp quyền), `kubectl` đã cấu hình, quyền tạo namespace/Deployment/Pod và xóa tài nguyên do chính mình tạo. Bài tập không yêu cầu truy cập trực tiếp etcd hay chỉnh trạng thái điều khiển.

### Bước 1 — Xác nhận ngữ cảnh cluster

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ tiếp tục nếu `current-context` trỏ đúng môi trường thử nghiệm. Nếu không có quyền tạo namespace, nhờ quản trị viên cung cấp namespace lab phù hợp và điều chỉnh phần `metadata.namespace` trong manifest tương ứng.

~~~bash
kubectl create namespace state-lab
~~~

Lưu manifest Deployment ở mục 2 vào tệp **web.yaml** trên máy lab. Vì manifest đã có `namespace: state-lab`, không thay đổi namespace một cách ngầm định khi chạy lệnh.

### Bước 2 — Kiểm tra và khai báo mong muốn

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl apply -f web.yaml
kubectl -n state-lab get deployment web
kubectl -n state-lab get deployment web -o yaml
~~~

Quan sát:

- `kubectl apply` trả `created`, `configured` hoặc `unchanged`: kết quả của **yêu cầu API**, không phải chứng nhận rollout đạt mục tiêu.
- `spec.replicas` sẽ là 3, trừ khi một tác nhân khác thay đổi cấu hình.
- `status` có thể còn trống hoặc chưa phản ánh đủ Pod ở những giây đầu.
- `metadata.generation` và `status.observedGeneration` giúp biết controller đã xử lý thế hệ khai báo mới hay chưa khi các field đó có mặt.

Lệnh `--dry-run=server` vẫn gọi Kubernetes API và chịu RBAC/admission; cần cluster truy cập được. Tùy cấu hình quyền, nó có thể bị từ chối.

### Bước 3 — Theo dõi vòng hòa giải

Mở terminal thứ nhất:

~~~bash
kubectl -n state-lab get deployment web --watch
~~~

Ở terminal thứ hai:

~~~bash
kubectl -n state-lab get replicasets
kubectl -n state-lab get pods -l app=web -o wide
kubectl -n state-lab rollout status deployment/web --timeout=180s
kubectl -n state-lab get deployment web -o yaml
~~~

Hãy ghi lại ba thời điểm: ngay sau `apply`, khi một phần Pod Ready, và khi `rollout status` kết thúc. Nếu rollout không đạt trong thời hạn, đó là kết quả cần điều tra; không được giả định cụm lab có đủ tài nguyên hoặc mạng để luôn thành công.

Ví dụ diễn giải kết quả giả định:

| Thời điểm | `spec.replicas` | `readyReplicas` | `availableReplicas` | Nhận xét |
|---|---:|---:|---:|---|
| Ngay sau apply | 3 | chưa có giá trị | chưa có giá trị | API đã nhận mục tiêu, controller chưa báo đủ. |
| Trong khi rollout | 3 | 1 | 1 | Một Pod Ready/Available, còn chênh lệch. |
| Sau khi rollout ổn định | 3 | 3 | 3 | Phù hợp mục tiêu ở cấp replica theo quan sát hiện có. |

Trong ví dụ ở đây không đặt `minReadySeconds` nên Ready và Available có thể trùng khi các điều kiện khác thỏa mãn; ở cấu hình khác hai chỉ số có thể khác nhau.

### Bước 4 — Thay đổi desired state, quan sát generation

Ở terminal thứ hai:

~~~bash
kubectl -n state-lab scale deployment/web --replicas=4
kubectl -n state-lab get deployment web -o yaml
kubectl -n state-lab rollout status deployment/web --timeout=180s
kubectl -n state-lab get pods -l app=web
~~~

Trước và sau khi scale, so sánh:

1. `spec.replicas` đã chuyển từ 3 sang 4 chưa?
2. `metadata.generation` có thay đổi không? `status.observedGeneration` đã bắt kịp chưa?
3. `readyReplicas` đã đạt 4 chưa? Nếu không, trong `conditions` và Pod events đang báo lý do nào?

Lưu ý: `kubectl scale` làm thay đổi desired state ngay trong API. Nếu sau đó chạy lại `kubectl apply -f web.yaml` chứa `replicas: 3`, kết quả phụ thuộc cách áp dụng, field management và tác nhân quản lý; để tránh vòng thay đổi ngoài ý muốn, chỉ thực hành trên cluster lab.

### Bước 5 — Nếu số liệu không hội tụ

~~~bash
kubectl -n state-lab describe deployment web
kubectl -n state-lab get pods -l app=web -o wide
kubectl -n state-lab get events --sort-by=.lastTimestamp
~~~

Sau khi xác định đúng tên Pod, kiểm tra:

~~~bash
kubectl -n state-lab describe pod TEN_POD
kubectl -n state-lab logs TEN_POD --all-containers=true --tail=100
~~~

Thay `TEN_POD` bằng tên Pod lấy từ `kubectl get pods`. Khi dùng `logs`, một container chưa từng chạy có thể không có log; đọc Events và phần container state trước. Đừng tự suy rằng mọi Pod chưa Ready đều là lỗi scheduler.

### Bước 6 — Dọn dẹp

Dừng `--watch` bằng Ctrl+C rồi xóa **đúng namespace tự tạo cho lab**:

~~~bash
kubectl delete namespace state-lab
~~~

Lệnh xóa namespace sẽ yêu cầu xóa các tài nguyên nằm trong namespace đó. Không chạy nếu namespace đã được chia sẻ cho workload của người khác.

## 8. Điều tra khi `spec` và `status` khác nhau

Khi mục tiêu không đạt, chọn hướng chẩn đoán dựa trên tín hiệu thay vì sửa `status`:

| Dấu hiệu | Giải thích có thể xảy ra | Bước kiểm tra |
|---|---|---|
| `metadata.generation > status.observedGeneration` | Controller chưa báo đã xử lý thế hệ khai báo mới. | Đợi ngắn, kiểm tra trạng thái controller và API nếu kéo dài. |
| Deployment thiếu `readyReplicas` | Pod đang tạo, Pending, crash hoặc readiness chưa đạt. | `get pods`, `describe pod`, Events, logs. |
| Pod Pending và `FailedScheduling` | Không có node phù hợp theo tài nguyên/taints/affinity hoặc ràng buộc khác. | `describe pod`, Node conditions/allocatable, scheduling events. |
| Pod `ImagePullBackOff` | Không kéo được image hoặc xác thực registry lỗi. | Image name/tag, DNS, mạng registry, imagePullSecrets, events. |
| Pod `CrashLoopBackOff` | Tiến trình container thất bại lặp lại, có thể do command, config, OOM, probe... | Container states, `logs --previous` khi có, resource limits. |
| Pod Running nhưng NotReady | Readiness probe/gate chưa đạt hoặc ứng dụng chưa sẵn sàng. | `describe pod`, readiness probe, log ứng dụng. |
| Deployment `ProgressDeadlineExceeded` | Tiến trình rollout không đạt giới hạn thời gian. | Deployment conditions, ReplicaSet, Pod events; lựa chọn sửa nguyên nhân hoặc rollback có kiểm soát. |
| Service có IP nhưng client không tới ứng dụng | Service IP có rồi nhưng endpoint, DNS, selector, targetPort hoặc dataplane có vấn đề. | Service/Pod labels, EndpointSlice, thử kết nối trong cluster. |
| PVC Pending | Chưa bind/provision được volume phù hợp. | `describe pvc`, StorageClass, PV, CSI events. |
| Số replica liên tục thay đổi | HPA, lệnh thủ công hoặc GitOps cùng điều chỉnh spec. | `get hpa`, lịch sử thay đổi, field ownership và chính sách quản lý. |

### Đọc trạng thái theo chuỗi phụ thuộc

Đối với Deployment, nên lần lượt xem:

~~~text
Deployment.spec
  -> Deployment.status / conditions
  -> ReplicaSet
  -> Pod.status / conditions / containerStatuses
  -> Pod Events và container logs
  -> Node / runtime / mạng / volume khi cần
~~~

Không đọc một trường đơn lẻ rồi kết luận nguyên nhân. Ví dụ `readyReplicas: 0` chỉ mô tả triệu chứng; Events mới có thể cho biết Pod bị Pending do không có volume, hay container đang chạy nhưng readiness probe trả 503.

### Khi nào một trạng thái có thể đã cũ?

Các trường trong status được cập nhật bất đồng bộ. Trạng thái hiển thị có thể trễ khi:

- kubelet không liên lạc ổn định với API server;
- controller bị lỗi, quá tải hoặc chưa kịp xử lý hàng đợi;
- status vừa được gửi nhưng client vẫn đang xem snapshot/list hoặc cache ở thời điểm trước;
- thao tác cập nhật spec, Pod hay readiness vừa diễn ra và hệ thống chưa kịp điều chỉnh.

Do đó, một mẫu quan sát tốt kết hợp `--watch` hoặc lấy lại status sau một khoảng hợp lý với log, Events và metric. Không suy ra diễn biến chính xác theo mili giây chỉ từ lần `kubectl get` duy nhất.

## 9. Vận hành an toàn với `spec` và `status`

1. **Sửa ý định hoặc nguyên nhân:** muốn tăng replica thì sửa trường mong muốn qua API/GitOps phù hợp; nếu Pod không Ready thì sửa image, probes, tài nguyên hay phụ thuộc sau khi xác định lỗi.
2. **Không tự đặt `status.readyReplicas`:** đối với các resource có status subresource, đường cập nhật thông thường dành cho `spec` và đường cập nhật `/status` được tách biệt. Status là kết quả do controller hoặc thành phần được phép báo cáo, không phải chỉ số để điều khiển bằng tay.
3. **Tôn trọng quyền và tính nhất quán:** RBAC có thể phân quyền `update` tài nguyên khác với `update` subresource `status`. Không truy cập hay ghi thẳng dữ liệu etcd để sửa trạng thái; hãy dùng Kubernetes API.
4. **Cẩn trọng với rollback:** `kubectl rollout undo` thay đổi desired state của Deployment theo revision đã lưu; cần hiểu tác động lên ứng dụng, database, cấu hình và tương thích. Nó không khôi phục tự động dữ liệu ứng dụng.
5. **Theo dõi tác nhân quản lý trường:** khi có HPA và GitOps, xác định nguồn quyền cho `replicas`, tránh hai vòng hòa giải độc lập cùng đặt giá trị khác nhau.
6. **Chỉ tuyên bố hoàn thành khi có tiêu chí:** `apply` thành công, controller bắt kịp generation, rollout hoàn thành, Pod Ready và ứng dụng đáp ứng kiểm tra chức năng là **những mức xác nhận khác nhau**.

### Phân biệt các mức thành công

| Mức xác nhận | Dấu hiệu | Điều chưa thể khẳng định |
|---|---|---|
| Manifest hợp lệ và yêu cầu API được chấp nhận | `kubectl apply` trả thành công | Chưa biết scheduler có gán được node. |
| Controller đã xử lý spec mới | `observedGeneration` khớp `generation` (nếu tài nguyên hỗ trợ) | Chưa biết Pod đã Ready. |
| Deployment rollout hoàn thành | `kubectl rollout status` kết thúc thành công | Chưa chứng minh ứng dụng đạt yêu cầu nghiệp vụ hay SLO. |
| Pod và Service phục vụ kết nối | Pod Ready, EndpointSlice đúng và kiểm thử kết nối thành công | Chưa chứng minh hệ thống không có lỗi dữ liệu, latency hoặc tính năng. |
| Hoạt động đáp ứng mục tiêu vận hành | Health check ứng dụng, metric, log, tracing, thử nghiệm chức năng | Cần tiếp tục giám sát vì trạng thái có thể thay đổi. |

## 10. Câu hỏi tự kiểm tra

1. Một tệp trong Git khai báo `replicas: 3`, nhưng `kubectl get deployment -o yaml` hiển thị `spec.replicas: 5`. Đây là chênh lệch giữa những lớp trạng thái nào? HPA có thể đóng vai trò ra sao?
2. Sau `kubectl apply`, bạn thấy `deployment.apps/web configured` nhưng `readyReplicas: 1` trong khi `spec.replicas: 3`. Điều gì đã thành công và điều gì chưa được chứng minh?
3. `metadata.generation: 9` và `status.observedGeneration: 8` giúp bạn đặt giả thuyết gì? Nếu hai giá trị cùng bằng 9 thì đã đủ kết luận hệ thống khỏe chưa?
4. Vì sao Pod ở phase Running vẫn có thể không xuất hiện trong các backend sẵn sàng phục vụ của Service?
5. `status.updatedReplicas: 3` và `status.readyReplicas: 2` trong rolling update nên được hiểu thế nào?
6. Vì sao không dùng `resourceVersion` như thời gian hoặc tự cộng giá trị của nó?
7. Khi Pod Pending, bạn sẽ kiểm tra trường/Events nào trước khi thay đổi cấu hình node?
8. Nếu một người liên tục `kubectl scale` Deployment sang bốn replica còn GitOps liên tục áp lại ba replica, vấn đề nằm ở `status` hay ở cách quản lý `spec`?

**Ghi nhớ:** Kubernetes lưu **mục tiêu** trong cấu hình API, còn các thành phần điều phối liên tục cập nhật **kết quả quan sát**. Khoảng cách giữa `spec` và `status` là tín hiệu để hiểu tiến độ hòa giải, không tự động là lỗi. Muốn vận hành an toàn, hãy theo dõi generation, conditions, Pod, Events và sức khỏe ứng dụng theo từng lớp trước khi quyết định thay đổi.
