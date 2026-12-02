# Kiểm thử khởi động, sẵn sàng, dừng êm và hành vi khi bị thay thế

Một workload Kubernetes không chỉ cần chạy được sau khi tạo Pod. Nó còn phải khởi động trong thời gian chấp nhận được, chỉ nhận traffic khi thực sự sẵn sàng, dừng mà không làm mất request hoặc công việc đang xử lý, và phục hồi đúng khi Pod bị thay thế. Những hành vi này cần được kiểm thử như một phần của chất lượng workload, vì chúng quyết định độ tin cậy trong rollout, scale, node drain và sự cố.

Kiểm thử lifecycle cần nhìn cả ứng dụng lẫn control plane. Ứng dụng phải phản hồi đúng với startup/readiness/liveness probes, xử lý SIGTERM và drain công việc; Kubernetes phải cập nhật Pod conditions, EndpointSlice và controller state theo mong đợi. Chỉ kiểm tra Pod chuyển sang Running là chưa đủ để xác nhận dịch vụ có thể nhận traffic an toàn.

## 1. Phạm vi kiểm thử lifecycle

Một bài kiểm thử đầy đủ nên trả lời bốn câu hỏi:

1. **Khởi động:** container và ứng dụng có hoàn tất startup trong thời gian cho phép không? Khi startup chậm hoặc thất bại, probe có xử lý đúng không?
2. **Sẵn sàng:** Pod chỉ nhận traffic khi ứng dụng đáp ứng điều kiện phục vụ? Khi dependency hoặc chức năng thiết yếu lỗi, Pod có rời khỏi tập endpoint Ready đúng cách không?
3. **Dừng êm:** khi Pod bị xóa, rollout hoặc node drain, ứng dụng có ngừng nhận công việc mới, hoàn tất request đang chạy và kết thúc trong grace period không?
4. **Thay thế:** khi container restart hoặc Pod bị thay thế, controller có duy trì số replica, danh tính và dữ liệu theo đúng loại workload không?

Các tình huống này xuất hiện trong nhiều hoạt động:

| Hoạt động | Hành vi cần xác minh |
| --- | --- |
| Tạo Deployment mới | Startup probe cho phép ứng dụng khởi động; Pod chỉ Ready sau khi đạt điều kiện |
| Rolling update | Pod mới Ready trước khi Pod cũ bị giảm theo chiến lược rollout |
| Scale up/down | Pod mới nhận traffic sau khi sẵn sàng; Pod bị giảm dừng có kiểm soát |
| Node drain | Pod được eviction theo chính sách disruption và hoàn tất shutdown |
| Container crash | Kubelet restart container theo restart policy; ứng dụng khôi phục được |
| Pod deletion/eviction | Controller tạo Pod thay thế; Pod mới có UID mới và đạt Ready |
| StatefulSet replacement | Ordinal và volume identity được giữ theo semantics của StatefulSet |
| Job retry | Lần thử mới không tạo side effect trùng và có thể tiếp tục từ checkpoint |

## 2. Phân biệt startup, readiness và liveness

Ba probe có mục tiêu khác nhau. Dùng sai probe có thể tạo restart storm hoặc gửi traffic tới ứng dụng chưa sẵn sàng.

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| `startupProbe` | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Kubelet tiếp tục thử trong giới hạn; nếu vượt ngưỡng, container bị restart |
| `readinessProbe` | Container có thể nhận request/công việc mới không? | Pod không được xem là Ready để Service gửi traffic thông thường |
| `livenessProbe` | Tiến trình có còn hoạt động theo cách mà restart có thể khắc phục không? | Kubelet restart container |

Khi khai báo `startupProbe`, kubelet chưa chạy readiness và liveness probes cho container đó cho tới khi startup probe thành công. Cơ chế này cho phép ứng dụng khởi động lâu hơn mà không bị liveness probe kết luận lỗi quá sớm.

Readiness thất bại không trực tiếp restart container. Nó thay đổi trạng thái sẵn sàng của Pod và ảnh hưởng việc đưa Pod vào các endpoint phục vụ traffic. Liveness thất bại mới là tín hiệu yêu cầu restart container. Startup probe thất bại liên tiếp vượt giới hạn cũng dẫn tới restart.

### 2.1. Các tham số probe

| Trường | Ý nghĩa | Cách kiểm thử |
| --- | --- | --- |
| `initialDelaySeconds` | Thời gian chờ trước lần probe đầu tiên | Xác nhận không probe quá sớm khi app chưa thể phản hồi |
| `periodSeconds` | Khoảng cách giữa các lần probe | Đo thời gian phát hiện trạng thái thay đổi |
| `timeoutSeconds` | Thời gian tối đa cho một lần probe | Thử endpoint phản hồi chậm |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi coi probe thất bại | Thử lỗi ngắn và lỗi kéo dài |
| `successThreshold` | Số lần thành công liên tiếp để trở lại thành công; readiness có thể dùng giá trị lớn hơn 1 | Xác nhận Pod không Ready lại vì một lần thành công thoáng qua |

Với startup/liveness probe, `successThreshold` phải là 1. Chọn các tham số theo thời gian khởi động và mức độ dao động thực tế; không đặt probe quá nhạy đến mức một đợt CPU cao ngắn làm container restart.

### 2.2. Thiết kế endpoint probe

Một ứng dụng web thường cung cấp các endpoint riêng:

- `/startupz`: tiến trình đã hoàn tất khởi tạo cần thiết để bắt đầu phục vụ.
- `/readyz`: ứng dụng có thể nhận operation chính vào thời điểm hiện tại.
- `/livez`: tiến trình còn tiến triển, không bị deadlock hoặc rơi vào trạng thái không thể tự phục hồi.
- `/drain`: endpoint nội bộ để yêu cầu ngừng nhận request mới trước khi kết thúc.

Tên endpoint chỉ là quy ước. Điều quan trọng là mỗi endpoint có hợp đồng rõ ràng và được kiểm thử độc lập.

Không nên để liveness phụ thuộc một database, identity provider hoặc dịch vụ dùng chung bên ngoài nếu restart Pod không thể khắc phục sự cố đó. Nếu database mất kết nối, mọi Pod cùng liveness fail có thể restart đồng loạt, làm mất cache và tạo thêm tải khi dependency phục hồi.

Readiness có thể xét dependency thiết yếu, nhưng cần cân nhắc theo chức năng. Nếu recommendation lỗi nhưng API vẫn có thể tạo đơn, không nhất thiết đánh dấu toàn bộ Pod NotReady. Có thể tắt riêng chức năng phụ hoặc trả response suy giảm có kiểm soát.

### 2.3. Readiness và EndpointSlice

Service gửi traffic tới các endpoint phù hợp. EndpointSlice phản ánh các backend và condition như `ready`, `serving`, `terminating`.

Khi Pod không còn Ready, endpoint thông thường không được chọn cho traffic mới. Khi Pod đang terminating, EndpointSlice có thể giữ thông tin endpoint với `terminating=true`; `ready` được coi là false cho mục đích tương thích, còn `serving` có thể biểu thị endpoint vẫn đang phục vụ trong giai đoạn drain. Hành vi thực tế còn phụ thuộc proxy, ingress, service mesh và cách consumer sử dụng các condition này.

Vì vậy, kiểm thử readiness không chỉ gọi endpoint `/readyz`. Cần kiểm tra EndpointSlice và thực hiện request qua Service/gateway để xác nhận traffic thực sự ngừng đi tới Pod không sẵn sàng.

Nếu dùng `readinessGates`, Pod còn phải có các condition bổ sung do controller tương ứng cập nhật. Container có thể Ready nhưng Pod vẫn chưa Ready nếu một readiness gate chưa đạt.

## 3. Kiểm thử startup chậm và startup thất bại

### 3.1. Startup chậm nhưng hợp lệ

Mục tiêu: xác nhận ứng dụng có thể cần thời gian khởi tạo dài hơn liveness threshold thông thường mà không bị restart quá sớm.

Kịch bản:

1. Cấu hình ứng dụng lab chờ nạp dữ liệu hoặc khởi tạo trong một khoảng thời gian đã biết.
2. Khai báo `startupProbe` với giới hạn đủ lớn.
3. Khai báo readiness và liveness probe theo hợp đồng riêng.
4. Tạo Pod và ghi nhận creation time, container start time, startup probe success và Ready time.
5. Xác nhận container không restart trong lúc startup còn nằm trong giới hạn.
6. Xác nhận Pod chỉ Ready sau khi startup và readiness đạt.

Kết quả mong đợi:

- Pod có thể ở trạng thái Running nhưng chưa Ready trong thời gian khởi tạo.
- Startup probe tiếp tục kiểm tra và không bị liveness can thiệp trước khi thành công.
- Container không restart khi startup hoàn tất trong giới hạn.
- Pod chỉ xuất hiện như backend Ready sau khi readiness thành công.

### 3.2. Startup vượt giới hạn

Kịch bản:

1. Cấu hình app lab không bao giờ trả thành công ở `/startupz`, hoặc cố ý kéo dài startup vượt giới hạn.
2. Đặt `failureThreshold` và `periodSeconds` đủ nhỏ để quan sát trong lab.
3. Theo dõi event `Unhealthy`, container termination và restart count.

Kết quả mong đợi:

- Container bị restart sau khi startup probe thất bại liên tiếp đủ ngưỡng.
- Pod không được đưa vào endpoint Ready.
- `restartCount` tăng trong cùng Pod object nếu kubelet restart container đó.
- Log và termination reason đủ để phân biệt startup timeout với app tự thoát.

Không thử nghiệm bằng cách tạo tải hoặc kill process trên production. Dùng namespace lab và giới hạn số Pod.

## 4. Kiểm thử readiness khi dependency thay đổi

Readiness cần thay đổi theo khả năng phục vụ, không theo việc process còn sống.

Kịch bản:

1. Triển khai hai hoặc nhiều replica của API.
2. Xác nhận tất cả Pod Ready và Service có endpoint.
3. Làm một replica trả lỗi readiness trong khi process vẫn chạy.
4. Kiểm tra Pod condition `Ready=False` và EndpointSlice không chọn Pod đó làm endpoint Ready thông thường.
5. Gửi request qua Service và xác nhận request mới tới các replica còn Ready.
6. Khôi phục endpoint readiness và xác nhận Pod chỉ trở lại Ready sau các lần probe thành công theo cấu hình.

Kết quả mong đợi:

- Readiness failure không làm container restart.
- Số endpoint Ready giảm tương ứng.
- Các replica khỏe tiếp tục nhận traffic.
- Khi phục hồi, Pod trở lại endpoint sau khi readiness đạt.

### 4.1. Kiểm tra lỗi một dependency phụ

Nếu API có nhiều chức năng, mô phỏng dependency phụ như recommendation hoặc analytics bị lỗi. Xác nhận:

- Chức năng cốt lõi vẫn hoạt động nếu nghiệp vụ cho phép.
- Chức năng phụ chuyển sang fallback hoặc bị tắt riêng.
- Readiness không loại toàn bộ Pod nếu phần chức năng chính vẫn phục vụ an toàn.
- Metrics và logs thể hiện dependency degraded.

### 4.2. Kiểm tra lỗi dependency thiết yếu

Mô phỏng database ghi chính bị lỗi trong môi trường lab. Xác nhận API không nhận operation ghi khi không thể bảo đảm tính đúng đắn. Readiness có thể chuyển false nếu toàn bộ chức năng chính không thể phục vụ. Liveness vẫn phải phản ánh sức khỏe nội bộ của process, không restart liên tục chỉ vì database đang down.

## 5. Kiểm thử liveness và khả năng tự phục hồi

Liveness nên phát hiện trạng thái process không thể tự phục hồi, ví dụ event loop bị kẹt hoặc worker nội bộ ngừng tiến triển. Một lỗi request đơn lẻ hoặc dependency timeout không nên tự động được coi là process chết.

Kịch bản lab:

1. Khởi chạy app với liveness endpoint luôn trả thành công.
2. Tạo trạng thái deadlock giả lập khiến liveness endpoint thất bại.
3. Quan sát event `Unhealthy`, container bị kết thúc và restart.
4. Xác nhận lần chạy mới phục hồi endpoint và Pod trở lại Ready.
5. Tạo lỗi dependency bên ngoài nhưng giữ process responsive; xác nhận liveness không làm restart vô ích.

Đánh giá:

- Thời gian từ lúc lỗi xuất hiện tới lúc restart.
- Số lần restart trong một cửa sổ.
- Thời gian từ restart tới Ready.
- Có restart storm giữa các replica hay không.
- Có mất request hoặc công việc đang xử lý không.

Nếu liveness fail quá sớm hoặc quá thường xuyên, tăng `timeoutSeconds`/`failureThreshold` sau khi tìm nguyên nhân. Không dùng việc nới ngưỡng để che một ứng dụng bị treo kéo dài.

## 6. Vòng đời khi Pod bị xóa: preStop, SIGTERM và grace period

Khi Pod bị xóa, Kubernetes bắt đầu quá trình termination. API object nhận `deletionTimestamp` và thời hạn grace period. EndpointSlice controller cập nhật trạng thái endpoint; kubelet trên node thực hiện lifecycle hook và dừng container.

Với container có `preStop` hook, kubelet chạy hook trước khi gửi stop signal tới tiến trình chính. Mặc định, tiến trình nhận SIGTERM; khi grace period hết, tiến trình còn chạy có thể bị SIGKILL. `preStop` tiêu thụ thời gian trong `terminationGracePeriodSeconds`, không phải khoảng thời gian cộng thêm.

Thời điểm cập nhật EndpointSlice và quá trình dừng ở node diễn ra bất đồng bộ. Không nên giả định mọi proxy đã ngừng gửi traffic ngay khi hook bắt đầu. Ứng dụng cần phối hợp readiness/drain và có khả năng chịu một khoảng thời gian traffic đang truyền tới.

### 6.1. Ứng dụng cần làm gì khi nhận SIGTERM?

Một server xử lý HTTP hoặc gRPC thường cần:

1. Đánh dấu trạng thái draining để readiness trả false.
2. Ngừng nhận request/kết nối mới.
3. Ngừng nhận message hoặc claim công việc mới từ queue.
4. Hoàn tất request đang chạy trong giới hạn thời gian.
5. Commit/checkpoint công việc đã hoàn tất; không đánh dấu hoàn tất khi side effect chưa được xác nhận.
6. Đóng connection pool, consumer và listener.
7. Flush log/trace/metrics cần thiết.
8. Thoát process trước khi grace period hết.

Với worker, cần xác nhận message đang xử lý được ack sau khi commit, hoặc được trả lại queue để retry. Không ack trước khi công việc bền vững nếu muốn tránh mất message.

### 6.2. `preStop` và `terminationGracePeriodSeconds`

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-api
  namespace: lifecycle-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lifecycle-api
  template:
    metadata:
      labels:
        app: lifecycle-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/labs/lifecycle-api:v1
          ports:
            - name: http
              containerPort: 8080
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: http
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 3
            failureThreshold: 20
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
~~~

Endpoint `/drain` trong ví dụ là logic do ứng dụng cung cấp: chuyển readiness sang false, ngừng nhận công việc mới và bắt đầu shutdown có kiểm soát. Không dùng endpoint giả định này nếu ứng dụng chưa triển khai hợp đồng tương ứng.

`terminationGracePeriodSeconds` mặc định của Pod thường là 30 giây nếu không khai báo. Chọn thời gian dựa trên thời gian request/job dài nhất cần hoàn tất, thời gian drain, flush và đóng kết nối. Nếu grace period quá ngắn, process có thể bị SIGKILL trước khi hoàn tất; nếu quá dài, rollout hoặc drain node kéo dài.

### 6.3. Thứ tự và độ trễ cần kiểm thử

Khi Pod bị xóa, có một số hoạt động diễn ra gần như đồng thời:

- API server đánh dấu Pod terminating.
- EndpointSlice cập nhật điều kiện endpoint.
- Kubelet bắt đầu `preStop` nếu có.
- Ứng dụng chuyển readiness/drain theo hook hoặc signal.
- Sau hook, kubelet gửi stop signal.
- Runtime kết thúc container; nếu quá hạn, tiến trình bị kill.

Vì các controller và proxy cập nhật bất đồng bộ, kiểm thử phải quan sát cả endpoint lẫn request thực tế. Đừng chỉ đo thời gian chạy `preStop`; hãy đo thời gian traffic cuối cùng tới Pod và thời gian request cuối cùng hoàn tất.

## 7. Kiểm thử graceful shutdown với request đang chạy

Kịch bản:

1. Tạo API lab có endpoint xử lý request kéo dài, ví dụ 10 giây.
2. Gửi request và giữ request đang chạy.
3. Trong lúc request chưa kết thúc, xóa Pod hoặc bắt đầu rollout.
4. Theo dõi `deletionTimestamp`, EndpointSlice conditions, logs của `/drain`, SIGTERM và thời điểm process exit.
5. Kiểm tra client nhận response hoàn chỉnh hoặc một lỗi có thể retry rõ ràng; không được nhận response thành công giả khi transaction chưa commit.
6. Kiểm tra container thoát trước khi grace period hết.

Kết quả mong đợi:

- Pod ngừng nhận request mới trong thời gian drain.
- Request đang chạy được hoàn tất trong ngân sách đã định.
- Không có request mới bị route liên tục tới process đã ngừng phục vụ.
- Process thoát sạch trước deadline.
- Pod replacement đạt Ready và tiếp tục phục vụ.

Thử thêm request kéo dài hơn grace period. Xác nhận hành vi khi process bị buộc kết thúc, dữ liệu không bị ghi nhận hoàn tất sai và client có cơ chế retry an toàn.

## 8. Kiểm thử Deployment rollout và Pod replacement

Deployment quản lý ReplicaSet; ReplicaSet duy trì số Pod mong muốn. Trong rolling update, Deployment tạo Pod theo template mới và giảm Pod cũ theo `maxSurge`/`maxUnavailable`.

### 8.1. Các điều kiện cần xác minh

- Pod mới dùng image/config revision đúng.
- Pod mới không được xem Ready trước khi readiness probe đạt.
- Với `maxUnavailable: 0`, rollout phải giữ số Pod available theo semantics của Deployment và có đủ capacity cho surge.
- Pod cũ bắt đầu shutdown theo graceful termination.
- EndpointSlice chuyển traffic khỏi endpoint terminating/không Ready.
- ReplicaSet cũ giảm số Pod theo chiến lược rollout.
- Rollout chỉ được xem hoàn tất khi Deployment đạt điều kiện available mong muốn.

Ví dụ cấu hình:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 5
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

`minReadySeconds` yêu cầu Pod duy trì Ready đủ thời gian trước khi được tính là Available. `progressDeadlineSeconds` giúp phát hiện rollout không tiến triển; nó không tự rollback Deployment.

### 8.2. Phân biệt restart và replacement

| Tình huống | Pod UID | `restartCount` | Ai tạo lần chạy tiếp theo? |
| --- | --- | --- | --- |
| Container trong Pod bị restart | Giữ nguyên | Tăng trong Pod đó | Kubelet theo `restartPolicy` |
| Pod bị xóa và Deployment tạo Pod mới | UID mới | Pod mới bắt đầu từ 0 | ReplicaSet/Deployment controller |
| Job tạo Pod thử lại | UID mới khi Job tạo Pod khác | Pod mới bắt đầu từ 0 | Job controller |
| StatefulSet tạo lại Pod cùng ordinal | UID mới | Pod mới bắt đầu từ 0 | StatefulSet controller |

Kiểm thử phải ghi lại Pod UID, owner reference, container restart count và ReplicaSet revision. Nếu chỉ nhìn restart count, có thể bỏ sót việc workload liên tục bị thay Pod.

## 9. Kiểm thử StatefulSet replacement

StatefulSet cung cấp danh tính ổn định theo ordinal và volume claim gắn với từng ordinal. Khi Pod bị thay thế, Pod mới có UID mới nhưng thường giữ tên ordinal và có thể mount lại PVC tương ứng theo cấu hình.

Kiểm thử cần xác minh:

- Pod ordinal được tạo lại đúng thứ tự theo update strategy.
- Pod mới dùng đúng PVC của ordinal.
- Dữ liệu bền vững sau khi Pod bị xóa và tạo lại.
- Ứng dụng phục hồi membership/replication trước khi báo Ready.
- Không có hai process cùng ghi một volume hoặc cùng nhận vai trò leader nếu ứng dụng không hỗ trợ.
- Shutdown và startup tôn trọng quorum/replication protocol.

StatefulSet mặc định dùng `OrderedReady` cho pod management và `RollingUpdate` cho update strategy, nhưng cấu hình có thể thay đổi. Không suy ra thứ tự cập nhật chỉ từ việc workload là StatefulSet; đọc `podManagementPolicy`, `updateStrategy` và partition nếu có.

PVC retention policy và reclaim policy của PV ảnh hưởng vòng đời dữ liệu. Không xóa PVC trong bài kiểm thử nếu mục tiêu chỉ là thay Pod. Dùng dữ liệu giả và snapshot/backup phù hợp trong lab.

## 10. Kiểm thử disruption và node drain

Node drain mô phỏng bảo trì hoặc di chuyển workload khỏi node. `kubectl drain` thường cordon node rồi yêu cầu eviction Pod qua Eviction API. PodDisruptionBudget (PDB) có thể chặn voluntary eviction nếu số Pod khả dụng sẽ thấp hơn ngân sách cho phép.

PDB bảo vệ một số voluntary disruptions qua Eviction API. Nó không điều khiển Deployment rolling update và không ngăn mọi loại gián đoạn như node crash hoặc trực tiếp xóa Pod bằng API thông thường.

### 10.1. Ví dụ PDB

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: lifecycle-api
  namespace: lifecycle-lab
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: lifecycle-api
~~~

Với hai replica khỏe, PDB cho phép một voluntary disruption theo điều kiện hiện tại. Nếu chỉ còn một Pod Ready, eviction tiếp theo có thể bị chặn cho tới khi workload phục hồi.

### 10.2. Kịch bản node drain

1. Triển khai nhiều replica và xác nhận PDB selector khớp đúng Pod.
2. Xác nhận số Pod Ready và `disruptionsAllowed`.
3. Chọn node lab có Pod của workload.
4. Thực hiện drain theo runbook của cluster thử nghiệm.
5. Theo dõi eviction, preStop, SIGTERM, Pod replacement và readiness.
6. Xác nhận PDB cho phép/chặn eviction theo đúng số replica còn lại.
7. Uncordon node sau khi thử nghiệm nếu cần tái sử dụng.

Không thử drain node production nếu chưa có change window và phương án phục hồi. Kiểm tra DaemonSet, local storage, static Pod và workload không có controller trước khi drain.

## 11. Kiểm thử Job và worker khi bị thay thế

Với Job, Pod có thể bị restart trong cùng object hoặc Job controller tạo Pod thử lại tùy `restartPolicy` và trạng thái thất bại. Ứng dụng phải chịu được việc cùng một đơn vị công việc được thực thi lại.

Kiểm thử worker:

- Gửi một message/công việc có idempotency key.
- Bắt đầu xử lý và dừng Pod trước khi commit.
- Xác nhận message được retry hoặc trả lại queue.
- Dừng Pod sau commit nhưng trước khi ack.
- Xác nhận lần chạy lại không tạo side effect trùng.
- Kiểm tra checkpoint, lease expiry và fencing nếu nhiều worker có thể nhận cùng partition.

Khi nhận SIGTERM, worker nên ngừng claim công việc mới, hoàn tất công việc hiện tại trong thời gian cho phép hoặc lưu checkpoint rồi thoát. Nếu công việc không thể hoàn tất, phải để hệ thống queue/job retry theo semantics đã thiết kế.

## 12. Test matrix cho lifecycle

Ma trận dưới đây giúp thống nhất điều kiện đầu vào, thao tác và kết quả mong đợi:

| Nhóm | Điều kiện thử | Kết quả mong đợi |
| --- | --- | --- |
| Startup bình thường | App khởi động trong ngưỡng | Startup pass, sau đó readiness pass; không restart |
| Startup chậm | App cần thời gian dài hơn liveness delay | Startup probe bảo vệ quá trình khởi động |
| Startup lỗi | Endpoint startup không đạt quá threshold | Container restart; Pod không Ready |
| Readiness lỗi | Process sống nhưng chức năng chính chưa sẵn sàng | Pod NotReady, container không restart |
| Dependency phụ lỗi | Một chức năng phụ unavailable | Chức năng chính vẫn phục vụ nếu policy cho phép |
| Liveness lỗi | Process bị deadlock giả lập | Container restart và phục hồi |
| SIGTERM | Pod bị xóa khi không có request | Drain, đóng listener và thoát sạch |
| Request đang chạy | Pod bị xóa khi request còn xử lý | Request hoàn tất trong grace period hoặc thất bại có thể retry |
| Grace period hết hạn | Process không thoát trước deadline | Bị buộc kết thúc; dữ liệu không được đánh dấu hoàn tất sai |
| Deployment rollout | Image mới được áp dụng | Pod mới Ready, traffic chuyển dần, Pod cũ dừng êm |
| Pod replacement | Xóa một Pod do controller quản lý | UID mới, replica phục hồi và endpoint Ready |
| Node drain | Evict Pod qua Eviction API | PDB được tôn trọng, workload thay thế và shutdown đúng |
| StatefulSet replacement | Xóa Pod một ordinal | Ordinal/PVC được dùng lại đúng, dữ liệu nhất quán |
| Job retry | Pod dừng giữa công việc | Retry/checkpoint/idempotency tránh mất hoặc lặp side effect |

Mỗi test nên lưu lại timestamp, Pod UID, owner, node, image digest, event, log, endpoint state và kết quả business operation. Điều này giúp so sánh lần chạy trước/sau khi thay đổi probe hoặc grace period.

## 13. Tự động hóa kiểm thử

### 13.1. Kiểm tra manifest trước khi triển khai

~~~bash
# Kiểm tra cú pháp/render với công cụ của dự án
kustomize build deploy/overlays/test

# Yêu cầu API server kiểm tra schema và admission mà không lưu object
kubectl apply --dry-run=server -f deploy/overlays/test/
~~~

Server-side dry run kiểm tra khả năng API server chấp nhận object tại thời điểm kiểm tra, nhưng không chứng minh Pod có thể schedule, image kéo được hoặc ứng dụng hoạt động.

### 13.2. Theo dõi rollout và trạng thái Pod

~~~bash
kubectl rollout status deployment/lifecycle-api \
  -n lifecycle-lab --timeout=3m

kubectl get pods -n lifecycle-lab -o wide -w

kubectl get events -n lifecycle-lab \
  --sort-by=.metadata.creationTimestamp

kubectl get endpointslice -n lifecycle-lab \
  -l kubernetes.io/service-name=lifecycle-api -o yaml
~~~

### 13.3. Kiểm tra termination và restart

~~~bash
kubectl describe pod <pod-name> -n lifecycle-lab

kubectl get pod <pod-name> -n lifecycle-lab -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" state="}{.state}{" last="}{.lastState}{"\n"}{end}'

kubectl logs <pod-name> -n lifecycle-lab \
  -c api --previous
~~~

Lưu log ứng dụng trước và trong shutdown để xác nhận `/drain`, SIGTERM, request completion và process exit. Log nên có timestamp và release/test ID để ghép với Pod events.

### 13.4. Kiểm tra Service thực tế

Gửi request liên tục qua Service trong khi rollout hoặc xóa Pod. Ghi:

- Tỷ lệ request thành công/lỗi.
- Latency p50/p95/p99.
- Số request bị reset hoặc timeout.
- Backend Pod xử lý từng request nếu test app trả về Pod name.
- Thời điểm endpoint chuyển Ready/terminating.

Mục tiêu là xác minh trải nghiệm client và không chỉ trạng thái API object.

## 14. Các tiêu chí đánh giá pass/fail

Đặt tiêu chí trước khi chạy test:

| Tiêu chí | Ví dụ điều kiện đạt |
| --- | --- |
| Startup | p95 Pod creation-to-Ready nằm trong ngưỡng release |
| Readiness | Không có request mới được route tới Pod sau khi Pod đã NotReady ngoài khoảng propagation được chấp nhận |
| Liveness | Lỗi nội bộ có thể phục hồi được phát hiện trong giới hạn; lỗi dependency ngoài không gây restart storm |
| Shutdown | Process thoát trước grace period; request đang chạy hoàn tất hoặc có kết quả retry rõ ràng |
| Rollout | Đủ replica available theo strategy; error rate không vượt SLO |
| Replacement | Controller tạo Pod mới, workload đạt Ready và dữ liệu/identity giữ đúng semantics |
| Disruption | PDB cho phép/chặn eviction đúng theo số Pod healthy và runbook |
| Worker | Công việc không mất và side effect không bị lặp khi Pod bị dừng ở các điểm kiểm thử |

Ngưỡng phải được điều chỉnh theo SLO và loại workload. Một batch worker có startup 2 phút có thể bình thường; một API latency-sensitive có thể cần ngưỡng ngắn hơn.

## 15. Những lỗi kiểm thử thường gặp

- **Chỉ đợi Pod Running.** Running không chứng minh Pod Ready hoặc có thể phục vụ traffic.
- **Dùng cùng endpoint cho cả ba probe.** Mỗi probe có mục tiêu khác nhau; một lỗi dependency có thể làm liveness restart mọi Pod.
- **Đặt startup threshold quá thấp.** Ứng dụng khởi động hợp lệ bị restart lặp.
- **Readiness trả thành công trước khi app nhận request an toàn.** Traffic đi vào Pod đang warm-up hoặc chưa có dependency.
- **Giả định readiness false ngay lập tức chặn mọi traffic.** EndpointSlice/proxy propagation có độ trễ và cần kiểm tra request thực tế.
- **Chỉ dùng preStop: sleep.** Sleep không tự drain request, dừng consumer hay bảo đảm process xử lý SIGTERM đúng.
- **Không tính preStop vào grace period.** Hook dùng hết thời gian và process bị SIGKILL trước khi shutdown hoàn tất.
- **Không kiểm tra request đang chạy.** Pod có thể dừng êm khi idle nhưng làm rớt request dài trong production.
- **Nhầm restart với replacement.** Restart count và Pod UID khác nhau; phải quan sát cả hai.
- **Cho rằng PDB kiểm soát Deployment rollout.** PDB chủ yếu bảo vệ voluntary eviction qua Eviction API.
- **Không kiểm tra EndpointSlice.** Pod condition có thể thay đổi nhưng traffic path vẫn có độ trễ riêng.
- **Kiểm thử StatefulSet như Deployment.** Bỏ qua ordinal, PVC, quorum và update ordering.
- **Dừng worker sau khi ack trước commit.** Có thể mất công việc nếu Pod bị thay thế giữa hai bước.
- **Dùng production để thử kill/drain không có kế hoạch.** Có thể gây outage ngoài phạm vi kiểm thử.

## 16. Runbook khi lifecycle test thất bại

### 16.1. Startup probe liên tục fail

1. Kiểm tra log container hiện tại và lần trước.
2. Xác định ứng dụng chưa khởi tạo xong hay endpoint startup sai.
3. Đo thời gian image pull, init container và application initialization.
4. Kiểm tra CPU/memory throttling, dependency timeout và config.
5. Điều chỉnh startup budget theo dữ liệu thực tế; không chỉ tăng threshold để che deadlock.

### 16.2. Pod Ready nhưng request thất bại

1. Gọi trực tiếp Pod và qua Service để phân biệt application với routing.
2. Kiểm tra readiness endpoint có phản ánh chức năng thật không.
3. Kiểm tra EndpointSlice `ready`, `serving`, `terminating`.
4. Kiểm tra ingress/proxy/service mesh và propagation delay.
5. Đối chiếu dependency, logs, traces và business metrics.

### 16.3. Pod bị SIGKILL khi shutdown

1. Kiểm tra `terminationGracePeriodSeconds` và thời lượng `preStop`.
2. Xác định process có nhận SIGTERM không.
3. Đọc log drain, in-flight request và worker checkpoint.
4. Đo thời gian shutdown p95/p99.
5. Điều chỉnh graceful shutdown hoặc grace period; kiểm tra lại với request dài.

### 16.4. Pod thay thế nhưng workload không phục hồi

1. Xác định controller owner và desired replica count.
2. Kiểm tra Pod mới Pending, startup fail hay readiness fail.
3. Kiểm tra image/config/Secret, PVC và node placement.
4. Với StatefulSet, xác minh ordinal/PVC/quorum.
5. Với Job, kiểm tra backoffLimit, activeDeadlineSeconds và idempotency.
6. Xác nhận endpoint và nghiệp vụ sau khi replacement Ready.

## 17. Bài thực hành tổng hợp

### Bài 1: Xây ứng dụng có ba probe

Triển khai một API lab có `/startupz`, `/readyz`, `/livez`. Thêm chế độ cấu hình để trì hoãn startup, tắt readiness hoặc làm liveness fail. Tạo Deployment và ghi lại trạng thái Pod/Events.

Trả lời: Mỗi probe tác động tới container hoặc endpoint như thế nào?

### Bài 2: Drain một request đang chạy

Tạo endpoint xử lý request 10–15 giây. Gửi request rồi xóa Pod. Triển khai `/drain` trong preStop và xử lý SIGTERM. Đo thời gian request hoàn tất, endpoint rời Service và process exit.

Trả lời: Grace period cần bao gồm những khoảng thời gian nào?

### Bài 3: Rolling update không gián đoạn

Tạo Deployment ba replica với `maxUnavailable: 0`, `maxSurge: 1`. Gửi traffic liên tục trong lúc đổi image. Xác nhận Pod mới Ready trước khi giảm Pod cũ và kiểm tra error rate.

### Bài 4: Node drain và PDB

Tạo PDB `minAvailable: 1` cho workload hai replica. Drain node lab có một Pod. Quan sát eviction, replacement và PDB `disruptionsAllowed`. Thử khi chỉ còn một Pod Ready để thấy eviction có thể bị chặn.

### Bài 5: StatefulSet replacement

Tạo StatefulSet lab có PVC riêng theo ordinal. Ghi dữ liệu giả vào volume, xóa một Pod và xác nhận Pod mới có UID khác nhưng mount đúng claim và dữ liệu vẫn còn.

### Bài 6: Worker retry an toàn

Tạo Job hoặc worker xử lý message có idempotency key. Dừng Pod trước commit và sau commit/trước ack. Xác nhận không mất công việc và không tạo side effect trùng.

## 18. Checklist trước khi phát hành workload

- [ ] Startup, readiness và liveness có hợp đồng riêng và được kiểm thử không?
- [ ] Startup probe có đủ budget cho cold start, image/init và application initialization không?
- [ ] Readiness có phản ánh khả năng nhận traffic thật không?
- [ ] Liveness có tránh phụ thuộc shared dependency ngoài khả năng tự phục hồi không?
- [ ] EndpointSlice và traffic qua Service đã được kiểm tra khi readiness thay đổi chưa?
- [ ] Ứng dụng có xử lý SIGTERM và ngừng nhận công việc mới không?
- [ ] preStop có thực hiện drain thực tế thay vì chỉ trì hoãn không?
- [ ] terminationGracePeriodSeconds đủ cho hook, request đang chạy và cleanup không?
- [ ] Process có thoát trước deadline và flush dữ liệu/telemetry cần thiết không?
- [ ] Deployment rollout có giữ availability theo strategy không?
- [ ] Đã phân biệt container restart với Pod replacement qua UID/owner chưa?
- [ ] StatefulSet có giữ ordinal, PVC và quorum theo thiết kế không?
- [ ] Job/worker có checkpoint, retry và idempotency phù hợp không?
- [ ] PDB được hiểu đúng trong node drain/voluntary eviction không?
- [ ] Có test request liên tục trong rollout và shutdown không?
- [ ] Có lưu timestamp, Events, logs, Pod UID, image digest và kết quả business test không?
- [ ] Failure injection được giới hạn trong môi trường và phạm vi an toàn không?

Người học nắm vững chủ đề khi có thể thiết kế và thực hiện test chứng minh ứng dụng khởi động đúng, chỉ nhận traffic khi sẵn sàng, dừng êm trong giới hạn thời gian và phục hồi đúng khi Pod/container bị thay thế. Kết quả cần được xác minh ở cả ba lớp: trạng thái Kubernetes, hành vi tiến trình và trải nghiệm request/công việc của người dùng.
