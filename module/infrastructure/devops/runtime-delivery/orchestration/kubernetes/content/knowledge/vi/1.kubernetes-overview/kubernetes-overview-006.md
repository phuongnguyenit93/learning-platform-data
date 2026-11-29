# Phân biệt tự khởi động lại container, tạo Pod thay thế và tự động mở rộng

Giả sử một ứng dụng web chạy trên Kubernetes và đang có ba Pod phục vụ người dùng. Trong một buổi vận hành, đội kỹ thuật gặp ba tình huống:

1. Tiến trình web trong một container bị lỗi rồi tự chạy lại, trong khi tên Pod vẫn giữ nguyên.
2. Một Pod bị xóa; ít lâu sau xuất hiện Pod khác có tên và địa chỉ IP mới.
3. Lưu lượng truy cập tăng; hệ thống chủ động tăng số Pod từ ba lên năm, dù không Pod nào bị lỗi.

Cả ba đều có thể khiến danh sách container đang chạy thay đổi, nhưng **nguyên nhân, thành phần điều khiển và kết quả mong muốn hoàn toàn khác nhau**. Nếu coi tất cả là “Kubernetes tự khởi động lại”, chúng ta sẽ khó xác định đúng lỗi, chọn cách khắc phục hoặc đánh giá khả năng chịu tải.

Bài này thuộc chương **Tổng quan Kubernetes**. Nó kết nối tư duy **trạng thái mong muốn** với cách Kubernetes vận hành container, Pod và workload trên cluster. Những khác biệt này là nền tảng để học Deployment, Service, scheduling, networking, lưu trữ, giám sát, RBAC và autoscaling, cũng như để triển khai và khắc phục sự cố an toàn.

## 1. Ba cơ chế nhìn nhanh

| Cơ chế | Mục tiêu | Thành phần quyết định/chủ trì | Thứ thay đổi chính |
| --- | --- | --- | --- |
| **Khởi động lại container** | Khôi phục tiến trình trong Pod hiện tại | `kubelet` trên node, theo `restartPolicy` và kết quả probe | **Container instance** được tạo lại; Pod thường vẫn có cùng tên và UID |
| **Tạo Pod thay thế** | Duy trì tập Pod mà workload controller yêu cầu | `ReplicaSet`, thường do `Deployment` quản lý; scheduler và kubelet phối hợp | **Pod mới** có UID mới; số replica mong muốn thường không đổi |
| **Tự động mở rộng ngang** | Thay đổi năng lực phục vụ theo chỉ số | **Horizontal Pod Autoscaler (HPA)** điều chỉnh số replica của workload | **Số replica mong muốn** tăng hoặc giảm; controller tạo/xóa Pod tương ứng |

Ba cơ chế là các **vòng điều khiển khác nhau**, nhưng có thể xảy ra đồng thời. Chẳng hạn HPA tăng số replica trong lúc kubelet đang khởi động lại container lỗi của một Pod khác. Kubernetes không có một thao tác “tự chữa lành mọi thứ”; mỗi thành phần chịu trách nhiệm một cấp độ trạng thái.

### Ba câu hỏi chẩn đoán nhanh

- **Tên và UID Pod có giữ nguyên, chỉ `RESTARTS` tăng?** Trước hết kiểm tra việc khởi động lại container.
- **Pod cũ biến mất và Pod mới có UID khác, tổng số replica mong muốn vẫn vậy?** Trước hết kiểm tra controller đang thay thế Pod và lý do Pod cũ kết thúc.
- **Số replica mong muốn thay đổi theo tải/metrics?** Kiểm tra HPA, workload scale target và khả năng cấp phát tài nguyên cho Pod mới.

Đừng dựa riêng vào tên hiển thị `STATUS` của `kubectl get pods`. Ví dụ, `CrashLoopBackOff` là trạng thái chờ/nhãn lý do ở cấp container được tổng hợp vào bảng hiển thị; **Pod phase** trong API vẫn có thể là `Running`.

## 2. Lớp thứ nhất: khởi động lại container trong cùng Pod

### 2.1. Ai thực hiện và khi nào?

**Pod** là đơn vị triển khai và lập lịch nhỏ nhất. Một Pod có thể chứa một hoặc nhiều container cùng chia sẻ mạng của Pod và những volume được khai báo dùng chung. **Kubelet** là tác nhân trên node giám sát Pod được giao chạy tại node đó. Khi container dừng, kubelet dựa vào `restartPolicy` của Pod để quyết định có khởi chạy container instance khác hay không.

Các giá trị `restartPolicy` của Pod đối với container ứng dụng thông thường:

| Giá trị | Hành vi cơ bản | Tình huống thường gặp |
| --- | --- | --- |
| `Always` | Khởi động lại container sau khi nó kết thúc, kể cả khi exit code là 0 | Pod thuộc Deployment, ReplicaSet, StatefulSet |
| `OnFailure` | Chỉ khởi động lại khi container kết thúc không thành công | Một số workload chạy công việc có điểm kết thúc, ví dụ Job |
| `Never` | Không khởi động lại container đã kết thúc | Công việc cần ghi nhận kết quả một lần |

Nếu không khai báo, giá trị mặc định ở cấp Pod là `Always`. **Deployment yêu cầu Pod template có `restartPolicy: Always`**; việc đặt `OnFailure` hoặc `Never` cho mẫu Pod của Deployment không hợp lệ. Không nên thay đổi restart policy để che giấu lỗi ứng dụng liên tục.

Minh họa một Pod có container web:

~~~text
Node A
└── Pod web-abc (UID: P1, IP: 10.x.x.8)
    ├── Container instance C1: tiến trình lỗi
    └── Container instance C2: kubelet tạo để chạy lại

Sau khởi động lại thông thường:
  Pod UID: P1 (không đổi)
  Pod được gán Node A (không đổi)
  Container ID: C1 → C2
  restartCount: tăng
~~~

Trong lần khởi động lại container thông thường, Pod vẫn giữ UID, tên và node đã được gán; IP của Pod thường giữ nguyên khi sandbox mạng còn tồn tại. **Không được giả định IP luôn bất biến trong mọi tình huống lỗi mạng/sandbox**. Dữ liệu chỉ nằm trong lớp filesystem ghi được của container trước đó thường không tồn tại trong instance mới; `emptyDir` vẫn tồn tại xuyên qua các lần restart container trong **cùng** Pod, nhưng bị xóa khi Pod bị loại bỏ khỏi node.

### 2.2. Restart do tiến trình kết thúc, không phải lúc nào cũng do lỗi

Với `Always`, một tiến trình PID 1 thoát với mã 0 vẫn có thể được khởi động lại. Ví dụ, chạy lệnh kết thúc tiến trình chính trong container có thể làm kubelet tạo lại container, dù không có liveness probe thất bại. Ngược lại, với `OnFailure`, exit code 0 không dẫn đến restart theo policy cơ bản.

Kubernetes dùng **exponential backoff** khi container liên tục lỗi: các lần thử lại được giãn cách tăng dần, thay vì khởi động ngay liên tục. Khi đó `kubectl get pods` có thể hiển thị `CrashLoopBackOff`. Đây là **dấu hiệu của vòng lặp lỗi**, không phải kết luận về nguyên nhân; cần xem exit code, log, sự kiện, cấu hình và probe.

Một container restart nhiều lần có thể do:

- Ứng dụng crash vì lỗi code hoặc cấu hình.
- Bị hệ thống kết thúc do vượt giới hạn bộ nhớ (`OOMKilled`).
- Tiến trình chính kết thúc sau khi làm xong việc nhưng lại nằm trong Pod có `Always`.
- Kubelet quyết định restart vì **liveness probe** hoặc **startup probe** thất bại quá ngưỡng.
- Container runtime hoặc các thành phần liên quan gặp sự cố.

Kubelet cố khôi phục tiến trình, nhưng không sửa được cấu hình sai, dữ liệu hỏng, lỗi phụ thuộc hay tài nguyên thiếu kéo dài.

### 2.3. Readiness, liveness và startup probe khác nhau thế nào?

Health check không chỉ là “ứng dụng có trả về HTTP 200 hay không”. Mỗi loại probe trả lời một câu hỏi riêng:

| Probe | Câu hỏi | Khi liên tục thất bại |
| --- | --- | --- |
| **Liveness** | Container còn hoạt động theo trạng thái có thể phục hồi bằng restart không? | Kubelet có thể kết thúc rồi khởi động lại container theo restart policy |
| **Readiness** | Container hiện **có sẵn sàng nhận lưu lượng** từ Service không? | Pod bị đánh dấu không ready; thường không được dùng làm endpoint phục vụ mới của Service, **không trực tiếp restart container** |
| **Startup** | Ứng dụng khởi động xong chưa? | Khi thất bại quá ngưỡng, kubelet có thể restart container; trong lúc startup probe chưa thành công, liveness/readiness probe chưa chạy |

**Ví dụ thực tế:** API cần 40 giây để nạp cache sau khi chạy. Nếu liveness probe được cấu hình bắt đầu sau 5 giây với ngưỡng quá thấp, kubelet có thể restart liên tục trước khi API kịp sẵn sàng. Nên thiết kế startup probe phù hợp thời gian khởi động, readiness probe phản ánh khả năng phục vụ, và liveness probe chỉ phát hiện tình huống restart thật sự có ích.

Đặc biệt, không nên để liveness probe thất bại chỉ vì cơ sở dữ liệu tạm thời không truy cập được: việc restart tất cả replica API có thể làm sự cố chung nghiêm trọng hơn. Readiness có thể thể hiện ứng dụng chưa sẵn sàng nhận yêu cầu, trong khi liveness vẫn thành công.

### 2.4. Khi nào restart là không đủ?

Kubelet chỉ có thể xử lý container của **Pod đã được gán trên node mà nó quản lý**. Nếu cả node bị tắt hoặc không kết nối được, kubelet ở node đó không thể thay thế container để phục vụ người dùng. Nếu file cấu hình ứng dụng sai, việc restart container vẫn đọc cấu hình sai. Nếu Pod không có đủ tài nguyên, container mới có thể tiếp tục OOM hoặc bị CPU throttling.

Kết luận ở lớp này: **restart là một biện pháp phục hồi tiến trình tại chỗ**, không phải chuyển Pod sang máy khác, cũng không làm tăng số replica.

## 3. Lớp thứ hai: thay Pod bằng một Pod mới

### 3.1. Pod là đơn vị có danh tính và nơi chạy cụ thể

Khi scheduler gán Pod cho một node, Pod đó không được “di chuyển trực tiếp” sang node khác. Nếu cần chạy workload ở vị trí khác, Kubernetes tạo **Pod mới**, có UID và thường có IP mới. Một Pod được tạo thủ công mà không có controller quản lý sẽ **không tự động được tái tạo** sau khi bị xóa chỉ vì trước đó nó từng tồn tại.

Với workload do Deployment quản lý, chuỗi quan hệ là:

~~~mermaid
flowchart TD
    D["Deployment<br/>replicas: 3"] --> R["ReplicaSet"]
    R -- "duy trì số lượng" --> P1["Pod P1"]
    R -- "duy trì số lượng" --> P2["Pod P2"]
    R -- "duy trì số lượng" --> P3["Pod P3"]
    P2 -- "bị xóa / kết thúc" --> X["ReplicaSet quan sát thiếu Pod"]
    X --> P4["Tạo Pod P4 (UID mới)"]
    P4 --> S["Scheduler chọn node"]
    S --> K["Kubelet chạy container của Pod mới"]
~~~

Controller liên tục so sánh số Pod thực tế với `replicas` mong muốn. Khi một Pod biến mất khỏi tập Pod phù hợp và đủ điều kiện tính, ReplicaSet tạo Pod mới để bù lại. Nếu Pod cũ đã kết thúc hoặc bị evict, Pod thay thế thường có tên khác; sau đó scheduler chọn node đủ điều kiện.

**Điều cần quan sát:** số replica mong muốn vẫn có thể là 3, nhưng danh tính một Pod đã thay đổi từ `P2` thành `P4`. Các trường hợp tạo Pod mới không đồng nghĩa tăng năng lực:

- Xóa một Pod thử nghiệm: controller tạo Pod bù số lượng.
- Pod bị evict hoặc một node gặp sự cố: sau quy trình phát hiện/xử lý lỗi node, controller có thể tạo Pod thay thế.
- Thay đổi Pod template của Deployment (ví dụ đổi image, biến môi trường hoặc chạy `kubectl rollout restart`): Deployment thực hiện rollout, tạo Pod với template/revision mới và dần thay Pod cũ.

Khi xảy ra node failure, việc Pod cũ bị đánh dấu không sẵn sàng, bị xử lý bởi node controller và thay thế có thể **mất thời gian**. Tốc độ phụ thuộc tình trạng cluster, taint/toleration, cấu hình eviction, số lượng node khỏe và dung lượng còn lại. Kubernetes **không bảo đảm chuyển workload sang node khác ngay lập tức**.

### 3.2. Khác biệt quan trọng so với restart container

| Điều cần theo dõi | Restart container trong Pod | Controller tạo Pod thay thế |
| --- | --- | --- |
| Pod name và Pod UID | Thông thường giữ nguyên | UID luôn mới; tên thường mới |
| Container ID | Mới | Mới |
| `restartCount` | Tăng ở Pod hiện tại | Pod mới thường bắt đầu từ 0; có thể tăng nếu container mới lỗi |
| Node | Giữ node đang chạy Pod | Có thể giữ cùng node hoặc sang node khác |
| Pod IP | Thường giữ nếu sandbox còn nguyên | Phân bổ cho Pod mới, không dựa vào IP cũ |
| `emptyDir` | Còn dữ liệu trong vòng đời Pod | Dữ liệu của Pod cũ không đi sang Pod mới |
| Replica mong muốn | Không đổi | Thường không đổi khi chỉ bù Pod thiếu |
| Phụ trách | Kubelet | Workload controller tạo Pod, scheduler và kubelet đưa Pod mới vào chạy |

**Lưu ý:** dữ liệu trên PVC có thể tồn tại độc lập với Pod nếu storage và lifecycle được cấu hình phù hợp. Tuy nhiên, gắn lại volume trên node khác còn phụ thuộc access mode, driver và hạ tầng lưu trữ. Không nên coi việc thay Pod là tự động sao chép hoặc đồng bộ dữ liệu.

### 3.3. Deployment, ReplicaSet và Service không cùng một trách nhiệm

Deployment quản lý chiến lược cập nhật và số bản sao của một workload thường là stateless; ReplicaSet duy trì tập Pod theo selector và Pod template. **Service** cung cấp tên và điểm truy cập ổn định đến các Pod có nhãn phù hợp, qua các endpoint được cập nhật khi Pod được tạo, xóa hoặc thay đổi readiness.

~~~text
Client → Service "web" → Pod A (ready)
                        → Pod B (ready)
                        → Pod C (ready)

Pod B bị xóa:
Client → Service "web" → Pod A (ready)
                        → Pod C (ready)
               ReplicaSet tạo Pod D
               Pod D ready → Service có thể đưa D vào danh sách endpoint
~~~

Khi một Pod chưa ready, nó thường chưa được sử dụng để phục vụ kết nối mới qua Service thông thường; các kết nối đang tồn tại có thể có hành vi khác nhau theo giao thức và data plane. **Service không tạo Pod và cũng không tự tăng replica**. Nó giúp ứng dụng gọi bằng tên ổn định mà không cần biết Pod mới có IP nào.

### 3.4. Nhiều replica nhưng cùng một node vẫn có rủi ro

Nếu ba Pod cùng nằm trên một node, sự cố node có thể làm mất cả ba Pod. Scheduler **không mặc định cam kết** mỗi replica ở một node riêng. Để tăng tính sẵn sàng, cần cân nhắc:

- Số node đủ năng lực và mức phân bố trên node/zone.
- `topologySpreadConstraints` hoặc pod anti-affinity để định hướng hoặc ràng buộc nơi chạy.
- Requests tài nguyên phù hợp để scheduler tìm được node cho Pod mới.
- PodDisruptionBudget cho một số tình huống gián đoạn **có chủ đích** (ví dụ drain); PDB không thể ngăn mọi sự cố node bất ngờ.
- Readiness probe, graceful shutdown, khả năng chịu lỗi của Service và hệ thống phụ thuộc.

Tạo Pod thay thế giúp duy trì trạng thái mong muốn, nhưng **không tự chứng minh hệ thống có sẵn sàng cao**. Độ sẵn sàng còn phụ thuộc việc replica còn lại có thể xử lý tải và các phụ thuộc chung có hoạt động hay không.

## 4. Lớp thứ ba: tự động mở rộng theo tải bằng HPA

### 4.1. HPA thay đổi trạng thái mong muốn

**Horizontal Pod Autoscaler (HPA)** là một controller quyết định **nên có bao nhiêu Pod replica** dựa trên metrics đã cấu hình. HPA thường nhắm đến một Deployment hoặc StatefulSet có hỗ trợ scale subresource; nó không cần một Pod phải crash mới hoạt động.

~~~mermaid
flowchart LR
    M["Nguồn metrics<br/>CPU / memory / custom"] --> H["HPA Controller"]
    H -- "ghi scale target" --> D["Deployment<br/>replicas: 3 → 5"]
    D --> R["ReplicaSet"]
    R --> P["Tạo thêm 2 Pod"]
    P --> N["Scheduler xếp Pod<br/>trên node đủ điều kiện"]
    N --> E["Pod ready → Service endpoint"]
~~~

Đường đi thường gặp với CPU:

1. Metrics Server hoặc một nguồn metrics tương ứng cung cấp số đo.
2. HPA lấy chỉ số sử dụng thực tế và đối chiếu với mục tiêu.
3. HPA tính số replica đề xuất, tuân theo giới hạn `minReplicas`, `maxReplicas` và các quy tắc ổn định/tốc độ thay đổi.
4. HPA cập nhật scale subresource của Deployment.
5. ReplicaSet tạo hoặc giảm Pod để khớp số replica mong muốn mới.

Vì vậy, **HPA trực tiếp điều chỉnh số replica**, còn **Deployment/ReplicaSet thực sự tạo/xóa Pod**. HPA không tự mở CPU/RAM cho một container đang chạy và không tự thêm node mới.

### 4.2. Ví dụ tính replica theo CPU

Với HPA dùng CPU utilization, một cách hình dung công thức cốt lõi là:

\[
\text{replica đề xuất} =
\left\lceil
\text{replica hiện tại} \times
\frac{\text{CPU utilization hiện tại}}{\text{CPU utilization mục tiêu}}
\right\rceil
\]

Giả sử có **3 replica**, CPU trung bình theo metric HPA là **80% so với CPU request**, mục tiêu là **50%**:

\[
\left\lceil 3 \times \frac{80}{50} \right\rceil
= \left\lceil 4{,}8 \right\rceil = 5
\]

HPA có thể đề xuất tăng lên **5 replica**, nếu không vượt `maxReplicas` và thỏa các chính sách áp dụng. Đây là mô hình để hiểu cơ chế; controller thực tế còn xét thời gian chờ, tolerance, missing metrics, trạng thái Pod chưa sẵn sàng và chính sách scale up/down.

**CPU utilization 80%** trong ví dụ là tỷ lệ CPU đang dùng so với **CPU request**, **không phải** 80% tổng CPU của node và cũng không phải 80% CPU limit. Nếu container không có CPU request thích hợp, HPA dựa trên resource utilization có thể không xác định được tỷ lệ để quyết định scale.

### 4.3. Autoscaling không phải tăng Pod vô hạn

| Giới hạn hoặc điều kiện | Tác động |
| --- | --- |
| Thiếu Metrics Server/adapter tương ứng | HPA có thể hiển thị metrics `<unknown>` và không tính được scale như dự kiến |
| Không có CPU requests phù hợp | CPU utilization target không tính được chính xác cho các Pod/container liên quan |
| Đạt `maxReplicas` | HPA không tăng quá ngưỡng đã khai báo dù tải vẫn cao |
| Node không còn đủ tài nguyên | HPA tăng desired replica nhưng Pod mới có thể `Pending` |
| Workload khởi động chậm | Pod mới cần pull image, startup, readiness rồi mới phục vụ |
| Database, cache, mạng hoặc quota là nút thắt | Thêm replica ứng dụng có thể không cải thiện latency, thậm chí tăng tải lên phụ thuộc |
| Dữ liệu/phiên chỉ nằm trong RAM của Pod | Scale down hoặc phân phối request sang Pod khác có thể gây mất phiên hoặc hành vi sai |

Khái niệm liên quan nhưng **không trùng HPA**:

- **Vertical Pod Autoscaler (VPA):** đề xuất hoặc điều chỉnh CPU/memory requests cho workload theo cơ chế và cấu hình riêng; thường việc thay đổi tài nguyên có thể cần tạo lại Pod tùy chế độ và khả năng cluster.
- **Cluster Autoscaler** hoặc giải pháp tự động cấp node tương đương: tăng/giảm **số node** để đáp ứng nhu cầu lập lịch; chỉ hoạt động khi hạ tầng được tích hợp và cấu hình phù hợp.
- **Manual scaling:** người vận hành gọi `kubectl scale` để đặt replica cố định. Đây là thay đổi chủ động bằng tay, không phải HPA phản ứng theo metrics.

HPA tăng desired replica không đồng nghĩa Pod mới lập tức chạy. Có thể HPA đang hoạt động đúng mà Deployment vẫn thiếu replica ready vì scheduler không tìm thấy node thích hợp.

## 5. Ba vòng điều khiển phối hợp ra sao?

Một ví dụ thực tế giúp tránh nhầm đối tượng:

~~~text
Trạng thái lúc đầu:
  Deployment replicas=3
  Pod A: ready
  Pod B: ready
  Pod C: ready

Sự kiện 1: container trong Pod A crash
  → kubelet restart container của Pod A
  → Pod A giữ UID, RESTARTS tăng
  → replicas mong muốn vẫn là 3

Sự kiện 2: Pod B bị xóa
  → ReplicaSet tạo Pod D để bù
  → Pod D có UID mới, scheduler chọn node
  → replicas mong muốn vẫn là 3

Sự kiện 3: CPU tăng vượt mục tiêu
  → HPA đặt replicas mong muốn = 5
  → ReplicaSet tạo thêm Pod E và Pod F
  → khi đủ điều kiện, Deployment có 5 Pod ready
~~~

Trong thực tế, thứ tự và thời gian xuất hiện của các Pod phụ thuộc health check, scheduling và mạng. Để truy tìm nguyên nhân, quan sát **ai đã thay đổi cái gì**:

| Chỉ báo | Khả năng cao nhất | Điều cần xác nhận |
| --- | --- | --- |
| Một Pod giữ UID, `RESTARTS` tăng | Kubelet restart container | `lastState`, reason, exit code, probes, logs |
| Một Pod cũ bị xóa, Pod mới có UID mới; Deployment `spec.replicas` không đổi | ReplicaSet thay Pod | Pod events, ReplicaSet/Deployment events, node status |
| `Deployment.spec.replicas` biến động trong phạm vi HPA | HPA scale | HPA events, target/current metrics, scale policies |
| Số Pod mới được tạo nhưng đều `Pending` | Scheduler chưa đặt được Pod | Requests, quota, node capacity, taints, affinity/topology |
| Pod `Running` nhưng Service không nhận lưu lượng | Pod chưa ready hoặc selector/endpoint sai | Readiness, nhãn, Service, EndpointSlice |

**Hai cơ chế đầu có tính phục hồi; cơ chế thứ ba có tính thích nghi với nhu cầu.** Chúng cùng đóng góp vào độ tin cậy, nhưng không thay thế nhau: HPA không sửa bug làm crash, việc restart container không giúp xử lý tải vượt năng lực, và thay Pod trên node duy nhất không bảo vệ được khi node đó sập.

## 6. Thực hành trên một namespace thử nghiệm

Phần này dùng **cùng một Deployment NGINX** để lần lượt quan sát restart container, thay Pod và thay số replica. Cần có `kubectl`, quyền tạo namespace và workload trong cluster thử nghiệm. Để thấy Pod chạy trên nhiều máy, cluster phải có nhiều node đủ điều kiện; với một node vẫn thực hành được sự khác biệt giữa ba cơ chế.

### 6.1. Chuẩn bị và kiểm tra context

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace demo-recovery
~~~

Hãy chắc chắn context đang trỏ vào cluster thử nghiệm. Lệnh tạo namespace chỉ nên thực hiện một lần; nếu namespace `demo-recovery` đã tồn tại và chứa tài nguyên của người khác, hãy chọn namespace thử nghiệm khác do bạn kiểm soát.

Tạo file `web-demo.yaml` trên máy đang dùng `kubectl`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      restartPolicy: Always
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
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
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 10
            periodSeconds: 10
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
      targetPort: 80
~~~

Giải thích:

- `replicas: 2` đặt số Pod mong muốn ban đầu.
- `restartPolicy: Always` quy định container được restart khi kết thúc; đây là lựa chọn phù hợp và bắt buộc cho Deployment.
- `readinessProbe` kiểm tra điều kiện đưa Pod vào Service endpoints; `livenessProbe` cho phép kubelet restart container nếu kiểm tra lỗi kéo dài.
- `requests.cpu: 100m` cho scheduler một yêu cầu CPU và giúp HPA có mẫu số khi tính CPU utilization.
- Service `web-demo` chọn Pod có nhãn `app: web-demo`, bất kể tên và IP Pod thay đổi.

Áp dụng manifest:

~~~bash
kubectl -n demo-recovery apply -f web-demo.yaml
kubectl -n demo-recovery rollout status deployment/web-demo
kubectl -n demo-recovery get deployments,replicasets,pods,services -o wide
kubectl -n demo-recovery get pods -l app=web-demo -o wide
~~~

Kết quả mong đợi: Deployment có **2 replica ready**, hai Pod có tên do ReplicaSet tạo và Service có `CLUSTER-IP`. Nếu Pod chưa ready, kiểm tra Events hoặc `kubectl describe pod` trước khi thử gây lỗi.

### 6.2. Thí nghiệm A: restart container, giữ nguyên Pod

Từ kết quả `get pods`, chọn **một tên Pod thực tế** thay cho `POD_NAME` ở các lệnh bên dưới. Ghi lại UID, restart count, IP và node:

~~~bash
kubectl -n demo-recovery get pod POD_NAME -o wide
kubectl -n demo-recovery get pod POD_NAME -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n demo-recovery describe pod POD_NAME
~~~

Trong image NGINX mẫu, NGINX master chạy dưới PID 1. Có thể yêu cầu tiến trình chính dừng để thấy kubelet thực hiện restart theo `Always`:

~~~bash
kubectl -n demo-recovery exec POD_NAME -c web -- sh -c 'kill -TERM 1'
~~~

Lệnh `exec` có thể trả thông báo mất kết nối hoặc tiến trình bị kết thúc khi container dừng; đây là kết quả có thể gặp trong thí nghiệm. Chờ kubelet khởi chạy lại container rồi đọc trạng thái:

~~~bash
kubectl -n demo-recovery get pod POD_NAME -o wide
kubectl -n demo-recovery get pod POD_NAME -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n demo-recovery describe pod POD_NAME
kubectl -n demo-recovery logs POD_NAME -c web --previous
~~~

**Kỳ vọng:** tên và UID Pod không đổi; restart count của container `web` tăng lên. `describe` có thể hiển thị `Last State: Terminated` và thông tin exit code. `logs --previous` đọc log của container instance trước trong Pod nếu runtime vẫn lưu.

Nếu command bị chặn vì policy bảo mật hoặc image sử dụng PID 1 khác, không cố gây lỗi trên cluster dùng chung; chỉ cần xem một Pod đang có restart count tăng để đối chiếu UID và Events. Đây là thao tác cố ý làm gián đoạn **một** replica, nên chỉ thực hiện trong namespace thử nghiệm.

### 6.3. Thí nghiệm B: xóa Pod và quan sát controller tạo Pod mới

Lấy danh sách Pod sau thí nghiệm A; chọn tên một Pod và ghi lại UID, node:

~~~bash
kubectl -n demo-recovery get pods -l app=web-demo -o wide
kubectl -n demo-recovery delete pod POD_NAME
kubectl -n demo-recovery get pods -l app=web-demo -o wide
kubectl -n demo-recovery get replicaset
kubectl -n demo-recovery describe deployment web-demo
~~~

Đối chiếu:

- Pod bị xóa không còn; ReplicaSet sẽ tạo một **Pod mới** với UID mới để giữ tổng số replica mong muốn là 2.
- Pod mới thường được khởi tạo với restart count bằng 0. Nếu nó gặp lỗi trong lúc chạy, con số này vẫn có thể tăng.
- Tên node của Pod mới có thể khác hoặc trùng node cũ tùy scheduler và tài nguyên.
- `kubectl get deployment` vẫn cho thấy `spec.replicas = 2` vì đây là thao tác **thay thế**, không phải autoscale.

Nếu Pod mới chưa lên `Running/Ready`, kiểm tra Pod `Pending`, pull image, scheduling constraints, node capacity và các Events. Không phải cứ có ReplicaSet là luôn có node phù hợp để chạy.

**Thử thêm:** chạy `kubectl -n demo-recovery rollout restart deployment/web-demo`. Lệnh này chủ động kích hoạt rollout bằng cách thay đổi Pod template của Deployment; vì vậy nó tạo **Pod mới** thay thế Pod cũ theo chiến lược rollout, chứ không đơn thuần restart container bên trong các Pod cũ. Có thể xem tiến độ bằng `kubectl -n demo-recovery rollout status deployment/web-demo`.

### 6.4. Thí nghiệm C: thay đổi số Pod và cấu hình HPA

Trước hết, scale thủ công để thấy sự khác biệt:

~~~bash
kubectl -n demo-recovery scale deployment/web-demo --replicas=3
kubectl -n demo-recovery rollout status deployment/web-demo
kubectl -n demo-recovery get deployment web-demo
kubectl -n demo-recovery get pods -l app=web-demo -o wide
~~~

Số replica mong muốn đã đổi từ 2 sang 3 do **người vận hành**; ReplicaSet tạo thêm một Pod. Đây chưa phải autoscaling.

Tiếp theo, tạo file `web-hpa.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web-demo
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

Áp dụng và kiểm tra:

~~~bash
kubectl -n demo-recovery apply -f web-hpa.yaml
kubectl -n demo-recovery get hpa
kubectl -n demo-recovery describe hpa web-demo
kubectl -n demo-recovery get deployment web-demo
~~~

**Yêu cầu:** cluster phải có metrics CPU khả dụng, thường do Metrics Server cung cấp. Nếu cột TARGETS là `<unknown>/60%` hoặc Events báo không lấy được metrics, HPA không có đủ thông tin để đưa ra quyết định như kỳ vọng. Điều này không chứng tỏ Deployment hoặc kubelet bị lỗi.

Ngay cả khi metrics hoạt động, NGINX phục vụ trang tĩnh khi rảnh thường dùng rất ít CPU; **không thể mặc định kỳ vọng HPA sẽ tăng Pod**. Với công cụ tải phù hợp trong môi trường thử nghiệm, chỉ tăng workload có kiểm soát và quan sát CPU metrics, desired replicas, số Pod ready:

~~~bash
kubectl -n demo-recovery get hpa
kubectl -n demo-recovery describe hpa web-demo
kubectl -n demo-recovery get deployment web-demo
kubectl -n demo-recovery get pods -l app=web-demo -o wide
kubectl -n demo-recovery get events --sort-by=.lastTimestamp
~~~

Nếu HPA tăng `desiredReplicas` nhưng Pod mới vẫn `Pending`, nguyên nhân có thể là **scheduler không đủ tài nguyên**. HPA không tự tạo node; muốn bổ sung node tự động phải có cơ chế node autoscaling/cấp phát hạ tầng được cấu hình riêng.

**Lưu ý cấu hình:** tệp `web-demo.yaml` vẫn chứa `replicas: 2`. Khi HPA quản lý số replica, không nên có một tiến trình áp dụng lại tệp này liên tục và tranh chấp trường `replicas` với HPA. Trong quy trình khai báo/GitOps, hãy xác định rõ nguồn sở hữu trường scale và điều chỉnh manifest cho phù hợp.

### 6.5. Dọn tài nguyên thí nghiệm

Sau khi kết thúc và xác minh namespace chỉ chứa tài nguyên thử nghiệm của bạn:

~~~bash
kubectl delete namespace demo-recovery
~~~

Thao tác này xóa tài nguyên trong namespace `demo-recovery`. Không dùng nó cho namespace chứa workload đang được người khác sử dụng.

## 7. Tình huống chẩn đoán: chọn đúng cơ chế, đúng bước xử lý

### Tình huống 1: container restart liên tục

**Dấu hiệu:** một Pod có `RESTARTS` tăng từ 0 lên 20, trạng thái bảng là `CrashLoopBackOff`.

1. Dùng `kubectl describe pod POD_NAME` để đọc `Last State`, exit code, `Reason` và sự kiện.
2. Dùng `kubectl logs POD_NAME -c CONTAINER_NAME --previous` để xem log container trước khi restart.
3. Kiểm tra cấu hình, biến môi trường, Secret/ConfigMap, memory limit, endpoint probe và các phụ thuộc.
4. Chỉ thay probe hoặc giới hạn tài nguyên khi số liệu chứng minh nguyên nhân; **scale thêm replica không sửa nguyên nhân crash**.

Nếu Pod vẫn có cùng UID, đây trước hết là sự cố ở lớp container/kubelet. Nếu controller thay toàn bộ Pod vì một rollout, cần kiểm tra thêm thay đổi Pod template.

### Tình huống 2: Pod cũ biến mất, Pod mới `Pending`

**Dấu hiệu:** Deployment vẫn yêu cầu 3 replica; Pod thay thế xuất hiện nhưng không có node được gán.

1. Đọc `kubectl describe pod NEW_POD_NAME` và sự kiện `FailedScheduling` nếu có.
2. Xem CPU/memory requests, node taints, node affinity, topology constraints, namespace quota.
3. Xác minh cluster còn node khỏe và đủ năng lực; việc tăng replica hoặc tạo Pod thay thế **không vượt qua giới hạn tài nguyên**.
4. Sửa điều kiện lập lịch hoặc cung cấp thêm tài nguyên/node theo quy trình vận hành.

Không nên chỉ restart các container đang chạy khi Pod mới chưa từng được scheduler gán node.

### Tình huống 3: HPA báo tăng số replica, dịch vụ vẫn chậm

**Dấu hiệu:** HPA muốn 8 replica thay vì 4, nhưng response time vẫn cao.

1. Kiểm tra `kubectl get hpa` và `kubectl describe hpa` để hiểu metrics dẫn đến scale.
2. So sánh **desired, current và ready replicas** trong Deployment.
3. Kiểm tra Pod mới có `Pending` hoặc `NotReady` hay không; nếu có, tìm nguyên nhân scheduling/probe.
4. Đo độ trễ database, cache, network, băng thông, connection pool và mức tải thực tế mỗi Pod.
5. Xác định bottleneck có nằm ngoài các web Pod không. Nếu có, tăng thêm replica có thể làm tăng áp lực lên database.

HPA được thiết kế để điều chỉnh quy mô, không đảm bảo SLA latency nếu metric chọn không phản ánh đúng nút thắt của hệ thống.

### Tình huống 4: xóa Pod rồi vẫn mất dịch vụ

**Dấu hiệu:** sau khi xóa một Pod, ứng dụng không còn truy cập được trong một khoảng thời gian.

Có thể cluster chỉ có một replica; Pod mới cần pull image rồi khởi động. Nếu có nhiều replica nhưng chúng cùng node, cùng phụ thuộc một database, hoặc readiness chưa đúng, ứng dụng vẫn có thể gián đoạn. Xem số replica **ready**, phân bố node, endpoints và thời gian shutdown/startup. Thêm PodDisruptionBudget cho bảo trì có chủ đích, điều chỉnh chiến lược rolling update, và sử dụng health check đúng ngữ nghĩa; các biện pháp này **không thay thế** kiến trúc chịu lỗi tổng thể.

## 8. Lệnh quan sát theo từng lớp

Trong một sự cố, thay vì chạy ngẫu nhiên nhiều lệnh, hãy quan sát từ controller tới workload rồi node/mạng:

| Cần biết | Lệnh gợi ý | Vì sao hữu ích |
| --- | --- | --- |
| Deployment muốn bao nhiêu replica, có bao nhiêu replica ready | `kubectl -n demo-recovery get deployment web-demo` | Phân biệt thay số lượng mong muốn với tiến độ tạo/ready |
| ReplicaSet nào đang tạo Pod | `kubectl -n demo-recovery get rs` | Kiểm tra revision và số Pod theo ReplicaSet |
| Pod chạy ở node nào, restart mấy lần | `kubectl -n demo-recovery get pods -o wide` | Nhận diện Pod mới, phân bố node và restart |
| Pod UID và trạng thái container | `kubectl -n demo-recovery describe pod POD_NAME` | Kiểm tra identity, last state, probes, events |
| Lý do crash trước đó | `kubectl -n demo-recovery logs POD_NAME --previous` | Xem log instance container trước trong cùng Pod |
| HPA dựa trên metric nào | `kubectl -n demo-recovery describe hpa web-demo` | Xem current/target metric, desired replica, Events |
| Các sự kiện gần đây | `kubectl -n demo-recovery get events --sort-by=.lastTimestamp` | Đối chiếu thời điểm failure, scheduling, rollout |
| Service tìm những Pod nào | `kubectl -n demo-recovery get endpointslices -l kubernetes.io/service-name=web-demo` | Kiểm tra danh sách endpoint của Service |

Đối với sự cố node, bổ sung `kubectl get nodes -o wide` và `kubectl describe node NODE_NAME` (nếu được cấp RBAC). Với cluster có nhiều namespace hoặc workload, dùng selector/namespace rõ ràng để tránh kết luận nhầm Pod không liên quan.

## 9. Những hiểu lầm phổ biến

**“Pod tự restart.”** Cách diễn đạt này thường thiếu chính xác. Kubelet có thể restart **container bên trong Pod**; controller có thể tạo **Pod mới**. Hai hành động cần phân biệt bằng UID, restart count và Events.

**“CrashLoopBackOff nghĩa là Kubernetes đã bỏ cuộc.”** Thông thường kubelet vẫn đang thử lại theo backoff. Cần sửa nguyên nhân tiến trình không chạy ổn định; backoff chỉ kiểm soát nhịp retry.

**“Readiness probe lỗi thì container bị restart.”** Readiness ảnh hưởng khả năng phục vụ qua endpoint; liveness hoặc startup probe mới có thể dẫn đến restart khi thất bại theo ngưỡng.

**“Xóa Pod là chuyển Pod sang node khác.”** Pod bị xóa không tự di chuyển. Khi workload controller cần bù replica, Pod **khác** được tạo và được scheduler xếp node; có thể vẫn cùng node cũ.

**“HPA tạo node mới khi thiếu tài nguyên.”** HPA điều chỉnh số replica của workload. Việc cấp node mới thuộc một lớp autoscaling hạ tầng riêng nếu cluster có cấu hình.

**“Có ba Pod tức là chịu được hỏng một node.”** Chỉ đúng khi có đủ bản sao sẵn sàng trên các failure domain thích hợp, các thành phần mạng và phụ thuộc còn hoạt động, đồng thời lượng tải còn lại nằm trong khả năng xử lý.

**“`kubectl rollout restart` restart container giống liveness probe.”** `rollout restart` kích hoạt thay đổi Pod template và quá trình rollout tạo Pod mới; liveness probe gây restart container trong Pod hiện tại.

**“HPA luôn nâng hiệu năng.”** HPA chỉ có thể cải thiện nếu bottleneck được giải quyết bằng tăng số instance, có tài nguyên cấp phát và metric phản ánh tải cần xử lý.

## 10. Bài tập tự kiểm tra

1. Một Deployment có 3 replica. Pod `api-1` có UID không đổi nhưng restart count tăng từ 0 lên 4. Bộ phận nào đang thực hiện hành động chính? Bạn cần xem trường/trạng thái nào để tìm nguyên nhân?
2. Một node mất điện. Hai Pod của cùng Deployment trước đó nằm trên node này. Giải thích vì sao kubelet tại node đó không thể “restart” container để phục vụ người dùng, và điều kiện để Pod thay thế chạy trên node khác.
3. HPA đặt số replica từ 4 lên 7. Vào `kubectl get pods` chỉ thấy 4 Pod ready và 3 Pod `Pending`. HPA có nhất thiết bị lỗi không? Bạn kiểm tra scheduler và tài nguyên thế nào?
4. Một ứng dụng có liveness probe gọi trực tiếp tới database. Khi database chập chờn, mọi replica liên tục restart. Hãy đề xuất sự khác biệt hợp lý giữa endpoint liveness và readiness.
5. Vì sao dữ liệu trong `emptyDir` có thể còn sau container restart nhưng mất khi Pod bị thay thế? Nếu cần lưu dữ liệu lâu dài, những yêu cầu lưu trữ nào phải đánh giá?
6. Một Service dùng selector `app: api`, nhưng các Pod vừa rollout mang nhãn `app: api-v2`. Deployment vẫn báo đủ replica ready. Vì sao client không vào được ứng dụng và lỗi này thuộc lớp nào?
7. Với 3 Pod đang sử dụng trung bình 80% CPU request, HPA đặt mục tiêu 50%, công thức cơ bản đề xuất bao nhiêu replica? Tại sao con số thực tế có thể khác?

### Gợi ý đối chiếu sau khi làm bài

- Câu 1: kubelet/container restart; xem `Last State`, `Reason`, `Exit Code`, probe, `--previous` log và Events.
- Câu 2: node không hoạt động nên không còn kubelet phục vụ tại chỗ; controller cần phát hiện/mất Pod và tạo Pod mới, scheduler cần node khác đủ điều kiện và dung lượng.
- Câu 3: HPA có thể đã scale đúng; Pod `Pending` cần điều tra `FailedScheduling`, requests, taints, quota, affinity và node capacity.
- Câu 4: liveness kiểm tra trạng thái tiến trình có thể khắc phục bằng restart; readiness quyết định có nên đưa yêu cầu mới đến Pod khi phụ thuộc chưa sẵn sàng.
- Câu 5: `emptyDir` gắn vòng đời Pod; muốn lưu bền vững cần PV/PVC, storage class/driver, access mode, backup và nhất quán dữ liệu phù hợp.
- Câu 6: Service không có endpoint khớp selector, dù Deployment quản lý đủ Pod; sửa selector/labels với cùng quy ước.
- Câu 7: `ceil(3 × 80 / 50) = 5` theo công thức đơn giản; thực tế phụ thuộc metrics, tolerance, min/max, policy và trạng thái Pod.

## Tổng kết

Hãy luôn nhìn ba cấp độ trạng thái:

1. **Container:** kubelet restart tiến trình trong **cùng Pod** theo policy và probe; thường thấy restart count tăng.
2. **Pod:** Deployment/ReplicaSet duy trì **số Pod mong muốn**; khi cần thay thế, chúng tạo **Pod UID mới** rồi scheduler/kubelet đưa Pod vào hoạt động.
3. **Replica count:** HPA điều chỉnh **số Pod mong muốn theo metrics**; workload controller mới thực hiện tạo/giảm Pod.

Ba vòng điều khiển giúp Kubernetes tiến gần trạng thái mong muốn và đáp ứng thay đổi tải, nhưng kết quả còn phụ thuộc sức khỏe node, lịch chạy, mạng, tài nguyên, Service, dữ liệu và thiết kế ứng dụng. Khi vận hành, cần kết hợp **Pod UID, restart count, desired/ready replicas, Events, probe và metrics** để xác định đúng cơ chế đang hoạt động trước khi sửa lỗi.
