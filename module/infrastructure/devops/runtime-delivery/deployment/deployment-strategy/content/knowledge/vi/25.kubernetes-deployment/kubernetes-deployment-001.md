# Ánh xạ Recreate và Rolling Update vào chiến lược của Deployment

Kubernetes Deployment cung cấp hai cách chính để thay phiên bản Pod do nó quản lý: **Recreate** và **RollingUpdate**. Recreate dừng các Pod của phiên bản cũ trước khi tạo Pod mới; RollingUpdate tăng dần Pod mới và giảm dần Pod cũ theo giới hạn availability và capacity. Lựa chọn đúng ảnh hưởng trực tiếp tới downtime, tài nguyên cần dự phòng, khả năng chạy đồng thời nhiều phiên bản và cách xử lý khi rollout thất bại.

Bài học này thuộc chương **Triển khai Kubernetes** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ ánh xạ Recreate và Rolling Update vào trường strategy của Deployment, tính maxSurge/maxUnavailable, cấu hình readiness và graceful shutdown, theo dõi rollout, xử lý lỗi và xác định giới hạn của rollback trên Kubernetes.

## 1. Deployment quản lý phiên bản ứng dụng như thế nào?

Deployment là Kubernetes workload controller thường dùng để quản lý ứng dụng stateless. Nó khai báo trạng thái mong muốn như số replica, Pod template và chính sách cập nhật. Deployment controller tạo và quản lý ReplicaSet; mỗi lần Pod template thay đổi, một ReplicaSet mới đại diện cho revision mới.

Các thành phần liên quan:

- **Deployment:** mô tả trạng thái mong muốn và update strategy.
- **ReplicaSet:** duy trì số Pod tương ứng với một Pod template/revision.
- **Pod:** chạy container của ứng dụng.
- **Service:** cung cấp endpoint ổn định và chọn Pod theo label.
- **EndpointSlice:** phản ánh các endpoint được Service quản lý.
- **Readiness probe:** cho biết Pod có thể nhận traffic hay chưa.

Khi thay image hoặc Pod template, Deployment tạo revision mới. Controller điều chỉnh số replica giữa ReplicaSet mới và cũ theo strategy được khai báo.

~~~text
Deployment: checkout-api
        |
        +-----------------------+
        |                       |
        v                       v
   ReplicaSet v1            ReplicaSet v2
   Pod template cũ          Pod template mới
        |                       |
      Pods                    Pods
        \                       /
         \                     /
          +---- Service -------+
                 |
           Ready endpoints
~~~

Service thường chọn Pod bằng label ổn định như app=checkout-api. Trong RollingUpdate, Pod cũ và mới có thể cùng tồn tại; chỉ Pod đủ điều kiện Ready mới được đưa vào endpoint phục vụ theo cấu hình Service và cơ chế routing.

Deployment phù hợp với ứng dụng stateless có thể chạy nhiều replica tương đương. Workload cần danh tính ổn định, thứ tự khởi động/termination hoặc storage gắn theo từng replica thường cần StatefulSet và quy trình phù hợp với StatefulSet, không nên ép mọi workload vào Deployment.

## 2. Hai chiến lược trong trường strategy

Deployment hỗ trợ trường:

~~~yaml
spec:
  strategy:
    type: Recreate
~~~

hoặc:

~~~yaml
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Nếu không khai báo strategy, Deployment mặc định dùng RollingUpdate. Hai giá trị của type có ý nghĩa:

| Giá trị | Cách controller thay Pod | Đặc điểm chính |
| --- | --- | --- |
| Recreate | Scale ReplicaSet cũ xuống 0 trước, sau đó mới tạo Pod phiên bản mới | Không có giai đoạn overlap Pod cũ/mới do cùng Deployment; có thể gây downtime |
| RollingUpdate | Tăng ReplicaSet mới và giảm ReplicaSet cũ từng bước | Có thể giữ dịch vụ hoạt động trong rollout nếu readiness, capacity và compatibility phù hợp |

Recreate không phải là một cutover nguyên tử cho toàn hệ thống. Nó chỉ điều khiển các Pod thuộc Deployment đó. Những service, region hoặc Deployment độc lập khác vẫn có thể tiếp tục phục vụ.

## 3. Recreate: dừng phiên bản cũ rồi tạo phiên bản mới

Với Recreate, Deployment controller xóa các Pod của ReplicaSet cũ trước khi tạo Pod của revision mới. Trong khoảng thời gian không có Pod sẵn sàng, Service có thể không còn endpoint phục vụ.

### Trình tự hoạt động

~~~text
Đang chạy phiên bản cũ
        |
        v
Scale ReplicaSet cũ về 0
        |
        v
Chờ Pod cũ kết thúc
        |
        v
Tạo ReplicaSet/Pod mới
        |
        v
Startup và warm-up
        |
        v
Readiness đạt
        |
        v
Service nhận traffic tới bản mới
~~~

### Ví dụ cấu hình Recreate

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: analytics
spec:
  replicas: 2
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: worker
          image: registry.example.com/report-worker:v4
          imagePullPolicy: IfNotPresent
~~~

Trong ví dụ, hai Pod của phiên bản hiện tại được kết thúc trước khi Pod của phiên bản mới được tạo. Nếu worker là thành phần duy nhất xử lý công việc, throughput có thể về 0 trong thời gian thay thế.

### Khi nào nên dùng Recreate?

- Ứng dụng không thể chạy đồng thời hai phiên bản vì dùng lock, singleton hoặc tài nguyên độc quyền.
- Hai phiên bản không tương thích ở tầng runtime và cần tránh overlap Pod.
- Worker cần dừng toàn bộ consumer cũ trước khi khởi động consumer mới theo quy tắc nghiệp vụ.
- Môi trường thử nghiệm hoặc workload ít quan trọng chấp nhận downtime.
- Có cửa sổ bảo trì được lên lịch và người dùng đã được thông báo.

Recreate cũng có thể phù hợp khi phiên bản mới cần một lần khởi động lại đồng bộ và hệ thống đã có cơ chế chịu downtime bên ngoài Deployment. Tuy nhiên, phải xác minh cơ chế dự phòng thực sự hoạt động; Recreate tự nó không duy trì availability.

### Downtime và rủi ro của Recreate

Với một Deployment duy nhất và không có backend dự phòng, thời gian gián đoạn phụ thuộc vào:

- Thời gian Pod cũ drain và kết thúc.
- Thời gian scheduler tìm node phù hợp cho Pod mới.
- Thời gian pull image.
- Startup, initialization và warm-up.
- Thời gian readiness probe đạt.
- Thời gian endpoint/routing hội tụ.

Nếu ứng dụng chỉ có một replica, khoảng trống phục vụ có thể thấy rõ. Nếu có hai replica nhưng Recreate áp dụng cho toàn Deployment, cả hai vẫn bị thay thế theo chiến lược Recreate; số replica lớn không tự loại bỏ downtime.

Ưu điểm là không có giai đoạn Pod cũ và mới cùng chạy trong cùng Deployment. Điều này giảm một số rủi ro version skew ở tầng process, nhưng không giải quyết các vấn đề tương thích database, message, cache hoặc side effect đã được tạo từ trước.

## 4. RollingUpdate: thay Pod theo từng bước

Với RollingUpdate, Deployment controller duy trì đồng thời ReplicaSet cũ và mới trong giai đoạn chuyển đổi. Nó tạo thêm Pod mới trong giới hạn maxSurge và giảm Pod cũ trong giới hạn maxUnavailable.

### Trình tự hoạt động

~~~text
Ban đầu: 4 Pod cũ, 0 Pod mới
        |
        v
Tạo Pod mới trong giới hạn maxSurge
        |
        v
Chờ Pod mới Ready và Available
        |
        v
Giảm một phần Pod cũ theo maxUnavailable
        |
        v
Lặp lại cho tới khi Pod mới đạt replicas mong muốn
        |
        v
ReplicaSet cũ về 0, ReplicaSet mới phục vụ
~~~

Service có thể phục vụ từ Pod cũ và Pod mới trong cùng giai đoạn. Điều này giúp duy trì capacity nhưng đòi hỏi hai phiên bản giao tiếp với dependency và dữ liệu theo cách tương thích.

### Ví dụ cấu hình RollingUpdate

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/checkout-api:v5
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Đây là cấu hình minh họa. Endpoint phải do ứng dụng triển khai. Readiness chỉ nên thành công khi instance có thể phục vụ request; không nên dùng liveness để kiểm tra mọi dependency bên ngoài.

## 5. Hiểu maxSurge và maxUnavailable

Hai tham số này điều khiển tốc độ rollout và mức availability tối thiểu mà Deployment controller cố duy trì.

- **maxSurge:** số Pod bổ sung tối đa có thể được tạo vượt số replicas mong muốn trong rollout.
- **maxUnavailable:** số Pod tối đa có thể ở trạng thái unavailable trong rollout so với số replicas mong muốn.

Hai tham số chấp nhận số nguyên hoặc phần trăm. Khi dùng phần trăm:

- maxSurge được làm tròn lên.
- maxUnavailable được làm tròn xuống.

Không được đặt cả maxSurge và maxUnavailable bằng 0.

### Ví dụ với 4 replicas

Giả sử:

~~~yaml
replicas: 4
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
~~~

Ý nghĩa:

- Có thể tạo tối đa 1 Pod vượt mức 4 replica mong muốn, tức tối đa 5 Pod thuộc rollout có thể tồn tại theo giới hạn surge.
- Deployment cố duy trì đủ 4 Pod Available.
- Pod mới cần Ready và thỏa minReadySeconds trước khi được tính Available.
- Sau đó controller có thể giảm Pod cũ và tiếp tục batch kế tiếp.

Với cấu hình maxUnavailable bằng 0, nếu Pod mới không Ready thì controller không thể tiếp tục loại Pod cũ theo cách làm số Pod Available giảm dưới mục tiêu. Rollout có thể dừng tiến triển trong khi phiên bản cũ vẫn phục vụ.

### So sánh cấu hình thường gặp

| maxSurge | maxUnavailable | Tác động | Phù hợp khi |
| ---: | ---: | --- | --- |
| 1 | 0 | Tạo thêm một Pod, chờ bản mới Available rồi mới giảm bản cũ | Ưu tiên availability, có headroom tài nguyên |
| 1 | 1 | Có thể thêm một Pod và cho phép một Pod unavailable | Muốn rollout nhanh hơn, chấp nhận giảm capacity ngắn hạn |
| 25% | 25% | Giá trị tự điều chỉnh theo replicas; surge làm tròn lên, unavailable làm tròn xuống | Workload có quy mô thay đổi và đã kiểm thử default |
| 0 | 1 | Không tạo Pod vượt replicas; phải giảm Pod cũ trước khi tạo mới | Tài nguyên chặt, chấp nhận giảm capacity |
| 2 | 0 | Có thể warm hai Pod mới song song, giữ số Available | Cluster đủ capacity và startup có thể chạy song song |

Giá trị 0/1/25% chỉ là ví dụ. Chọn theo số replica, startup time, capacity node, dependency budget và mức tải.

### Quy tắc làm tròn phần trăm

Với 3 replicas và mặc định 25%:

- maxSurge = ceil(3 × 25%) = 1.
- maxUnavailable = floor(3 × 25%) = 0.

Với 1 replica:

- maxSurge = ceil(1 × 25%) = 1.
- maxUnavailable = floor(1 × 25%) = 0.

Vì vậy, mặc định RollingUpdate thường tạo một Pod mới trước khi giảm Pod cũ ở workload nhỏ. Tuy nhiên, nếu cluster không có capacity để schedule Pod bổ sung, rollout vẫn có thể bị kẹt.

## 6. Tính capacity trước khi chọn RollingUpdate

RollingUpdate có thể tạm thời chạy nhiều Pod hơn số replica mong muốn. Cần tính cả CPU, memory, ephemeral storage, network và kết nối tới dependency.

Ước lượng số Pod cần capacity:

$$
N_{peak} \approx N_{desired} + N_{maxSurge}
$$

Nếu Deployment có 12 replicas và maxSurge là 2, cần tính khả năng schedule tới 14 Pod trong giai đoạn rollout. Pod cũ đang Terminating có thể tiếp tục tiêu thụ tài nguyên trong grace period, vì vậy tải tài nguyên thực tế có thể cao hơn phép tính đơn giản trong một khoảng ngắn.

### Capacity không chỉ là tài nguyên của Pod

Kiểm tra:

- Node còn đủ CPU/memory theo requests không?
- Namespace ResourceQuota có cho phép Pod surge không?
- LimitRange có áp dụng giá trị mặc định bất ngờ không?
- Pod anti-affinity/topology spread có làm Pod mới không schedule được không?
- Image registry có đáp ứng pull đồng thời không?
- Database còn đủ connection cho cả Pod cũ và mới không?
- Redis, broker và downstream API có chịu được số client tăng không?
- HPA có thể tăng replicas cùng lúc rollout hay không?

Một rollout có thể tạo thêm Pod thành công nhưng làm database connection tăng vượt giới hạn. Hãy tính max connection theo tổng replica có thể tồn tại, pool size trên mỗi Pod và các client khác.

### Ví dụ connection budget

Giả sử checkout-api có 12 replica, mỗi Pod có maximum pool 15 connection và maxSurge bằng 2. Trong rollout, số connection tiềm năng của riêng service là:

$$
(12 + 2) \times 15 = 210
$$

Con số này chưa tính worker, migration job, admin tool và service khác. Nếu database chỉ còn headroom cho 150 connection, cấu hình surge/pool cần được điều chỉnh trước khi rollout.

## 7. Readiness là điều kiện quan trọng để RollingUpdate an toàn

Deployment controller cần biết Pod mới đã thực sự sẵn sàng hay chưa. Nếu readiness probe chỉ kiểm tra process mở cổng HTTP, Pod có thể nhận traffic khi connection pool, cache hoặc cấu hình chưa hoàn tất.

Một Pod nên chỉ Ready khi:

- Cấu hình và secret bắt buộc đã được load/validate.
- Connection tới dependency critical đã được khởi tạo.
- Warm-up bắt buộc đã hoàn tất.
- Instance có thể xử lý request theo hợp đồng của service.
- Không ở trạng thái drain hoặc initialization lỗi.

### Phân biệt ba probe

| Probe | Vai trò | Tránh sử dụng sai |
| --- | --- | --- |
| startupProbe | Cho ứng dụng thời gian hoàn tất startup ban đầu | Không dùng thay readiness lâu dài |
| readinessProbe | Quyết định Pod có thể nhận traffic không | Không chạy query nặng hoặc toàn bộ warm-up lặp lại mỗi lần probe |
| livenessProbe | Phát hiện process bị treo/không tự phục hồi | Không phụ thuộc mọi database/API bên ngoài để tránh restart hàng loạt |

minReadySeconds cho Deployment biết một Pod phải duy trì trạng thái Ready trong ít nhất khoảng thời gian đó trước khi được tính là Available. Giá trị mặc định là 0. Nó giúp tránh coi một Pod vừa Ready trong chốc lát là đã ổn định, nhưng không thay thế soak test hoặc kiểm tra metric nghiệp vụ.

### Không đánh đồng Ready với release thành công

Ready chỉ là một điều kiện ở cấp Pod. Sau khi rollout, vẫn cần kiểm tra:

- Error rate và timeout.
- p95/p99 latency.
- Traffic mix.
- CPU, memory, throttling và connection pool.
- Database/cache/downstream health.
- Queue lag, retry và DLQ nếu có worker.
- Data correctness và critical business journey.

## 8. Graceful shutdown và drain Pod cũ

Trong RollingUpdate, Pod cũ bị giảm số lượng và terminate. Ứng dụng cần ngừng nhận request mới, hoàn tất request đang xử lý và đóng connection có trật tự.

Một quy trình shutdown tham khảo:

1. Nhận tín hiệu termination hoặc yêu cầu drain.
2. Chuyển readiness sang NotReady.
3. Dừng nhận request/công việc mới.
4. Chờ request, transaction hoặc message đang xử lý hoàn tất trong giới hạn.
5. Đóng connection pool, HTTP client và worker.
6. Kết thúc process trước khi hết terminationGracePeriodSeconds.

Có thể dùng lifecycle preStop để kích hoạt drain, nhưng thời gian hook này tiêu thụ trong termination grace period. Cần thiết kế tổng thời gian drain và grace period phù hợp.

EndpointSlice/load balancer propagation không tức thời. Request đang dùng keep-alive, HTTP/2, gRPC hoặc WebSocket có thể còn gắn với Pod cũ. Ứng dụng cần xử lý request đến muộn và kết nối dài.

### Ví dụ lifecycle

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          httpGet:
            path: /drain
            port: 8080
~~~

Endpoint /drain là logic của ứng dụng, ví dụ chuyển trạng thái nội bộ sang Draining và ngừng nhận công việc mới. Không giả định Kubernetes tự biết cách hoàn tất transaction nghiệp vụ.

### PodDisruptionBudget và maxUnavailable

PodDisruptionBudget (PDB) giúp giới hạn voluntary disruption thông qua Eviction API, ví dụ khi drain node. PDB không thay thế maxUnavailable của Deployment và không phải cơ chế điều khiển chính cho việc Deployment controller thay Pod trong rollout. Dùng maxUnavailable để điều chỉnh RollingUpdate; dùng PDB cho các hoạt động eviction phù hợp.

## 9. RollingUpdate và khả năng tương thích phiên bản

Trong rollout, Pod cũ và mới cùng có thể nhận traffic. Do đó, API, schema, cache và event phải tương thích trong thời gian overlap.

Các nguyên tắc:

- Ưu tiên thay đổi API additive trước khi loại bỏ field cũ.
- Giữ database schema tương thích với cả phiên bản cũ và mới.
- Dùng expand–migrate–contract cho thay đổi schema.
- Giữ consumer hiểu event cũ và mới trong thời gian chuyển tiếp.
- Version hóa cache key khi format thay đổi.
- Bảo đảm retry/idempotency khi request có thể được gửi lại.
- Không giả định rollback image sẽ hoàn tác dữ liệu đã ghi.

### Ví dụ migration tương thích

Giả sử checkout v5 cần cột delivery_window, còn checkout v4 vẫn đọc shipping_window.

Trình tự an toàn:

1. Expand database: thêm delivery_window, giữ shipping_window.
2. Deploy code đọc được cả hai field và ghi theo quy tắc tương thích.
3. Backfill dữ liệu có checkpoint và đối soát.
4. Rollout checkout v5 bằng RollingUpdate.
5. Chờ hết rollback window và xác nhận không còn code v4.
6. Chỉ sau đó mới cân nhắc contract migration bỏ field cũ.

Nếu xóa shipping_window trước khi toàn bộ Pod v4 dừng, một số request có thể lỗi trong lúc rollout.

## 10. Recreate và RollingUpdate khác nhau thế nào về rollback?

Deployment lưu lịch sử ReplicaSet để có thể quay lại Pod template trước nếu revision cũ còn tồn tại.

Các lệnh thường dùng:

~~~bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl rollout history deployment/checkout-api -n checkout
kubectl rollout history deployment/checkout-api --revision=3 -n checkout
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout undo deployment/checkout-api --to-revision=3 -n checkout
~~~

Với RollingUpdate, undo thường tạo một rollout mới đưa Pod template về revision trước. Quá trình rollback cũng cần readiness, capacity và strategy. Nó không phải thao tác tức thời.

Với Recreate, rollback cũng phải kết thúc Pod hiện tại trước khi tạo Pod cũ. Downtime có thể lặp lại.

### Giới hạn của kubectl rollout undo

Lệnh này khôi phục Pod template từ lịch sử Deployment. Nó không tự:

- Undo database migration.
- Khôi phục dữ liệu đã ghi hoặc xóa.
- Đảo payment, email, shipment hay event đã phát.
- Khôi phục ConfigMap/Secret đã sửa tại chỗ nếu thay đổi đó không nằm trong Pod template history.
- Quay lại feature flag hoặc cấu hình remote.
- Đảm bảo phiên bản cũ tương thích với state hiện tại.

Vì vậy, lưu config revision bất biến, migration ID và recovery plan cùng release record. Không dùng rollout undo như một kế hoạch phục hồi dữ liệu.

### revisionHistoryLimit

revisionHistoryLimit quy định số ReplicaSet cũ được giữ lại để hỗ trợ rollback. Giá trị mặc định là 10. Nếu đặt bằng 0, lịch sử ReplicaSet cũ có thể được dọn sau rollout hoàn tất và khả năng undo revision cũ bị mất. Chọn retention theo tần suất deploy, dung lượng và chính sách rollback.

## 11. Theo dõi rollout và xử lý rollout bị kẹt

Deployment có các trạng thái như Progressing, Available và ReplicaFailure. Một rollout có thể bị kẹt vì:

- Pod mới không schedule được do thiếu tài nguyên hoặc quota.
- Image pull lỗi.
- Startup/readiness probe thất bại.
- Config/secret không tồn tại hoặc không có quyền đọc.
- Dependency không sẵn sàng và readiness giữ Pod NotReady.
- Pod bị crash hoặc OOMKilled.
- maxSurge/maxUnavailable không phù hợp với capacity.
- Admission policy hoặc security context chặn Pod.

Các lệnh kiểm tra:

~~~bash
kubectl get deployment checkout-api -n checkout -o wide
kubectl get rs -n checkout -l app=checkout-api
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n checkout
kubectl describe pod <pod-name> -n checkout
kubectl get events -n checkout --sort-by=.lastTimestamp
kubectl rollout status deployment/checkout-api -n checkout --timeout=5m
~~~

### progressDeadlineSeconds

progressDeadlineSeconds là thời gian tối đa Deployment chờ có tiến triển trước khi báo điều kiện ProgressDeadlineExceeded. Giá trị mặc định là 600 giây. Khi vượt deadline, Kubernetes ghi nhận rollout không tiến triển; nó không tự động rollback ứng dụng. Đội vận hành cần đọc condition/event, xác định nguyên nhân rồi quyết định pause, sửa, undo hoặc roll-forward.

### Pause và resume

~~~bash
kubectl rollout pause deployment/checkout-api -n checkout
kubectl rollout resume deployment/checkout-api -n checkout
~~~

Pause ngăn Deployment tiếp tục rollout trong lúc điều tra. Nó không tự chuyển traffic về bản cũ và không sửa Pod đang lỗi. Sau khi sửa Pod template/config theo kế hoạch, resume để tiếp tục tiến trình.

## 12. Chọn Recreate hay RollingUpdate?

| Tiêu chí | Recreate | RollingUpdate |
| --- | --- | --- |
| Downtime | Có thể có khoảng gián đoạn rõ rệt khi không còn Pod phục vụ | Có thể tránh downtime nếu luôn đủ Pod Ready và routing hoạt động |
| Tài nguyên | Ít cần chạy đồng thời Pod cũ/mới | Cần headroom cho maxSurge và Pod terminating |
| Version overlap | Tránh overlap Pod trong cùng Deployment | Có overlap, cần API/schema/event tương thích |
| Tốc độ rollout | Phụ thuộc thời gian dừng toàn bộ rồi khởi động lại | Có thể điều chỉnh theo batch/surge/unavailable |
| Khả năng quan sát lỗi | Lỗi có thể xuất hiện sau khi toàn bộ Pod cũ đã dừng | Có thể phát hiện lỗi ở Pod mới trước khi thay hết Pod cũ |
| Rollback | Cần dừng bản hiện tại rồi tạo bản trước, có thể gây downtime | Có thể rollout ngược dần, vẫn cần capacity và compatibility |
| Trường hợp phù hợp | Workload không cho phép overlap hoặc chấp nhận maintenance window | API stateless cần availability và có contract tương thích |

### Chọn Recreate khi

- Hai phiên bản không thể cùng chạy do lock hoặc tài nguyên độc quyền.
- Workload chấp nhận downtime có kế hoạch.
- Không có đủ capacity cho surge và có phương án bảo trì phù hợp.
- Cần bảo đảm các Pod cũ đã dừng trước khi phiên bản mới bắt đầu.

### Chọn RollingUpdate khi

- Service cần duy trì khả năng phục vụ trong quá trình cập nhật.
- Ứng dụng có thể chạy nhiều replica.
- Phiên bản cũ và mới tương thích trong thời gian overlap.
- Cluster và dependency có headroom cho surge.
- Readiness, graceful shutdown và monitoring được thiết kế tốt.

Không có chiến lược nào tự bảo đảm zero downtime. Recreate có thể được đặt sau một hệ thống dự phòng độc lập; RollingUpdate vẫn có thể gây gián đoạn nếu readiness sai, capacity thiếu, dependency quá tải hoặc app không tương thích.

## 13. Deployment không tự cung cấp Blue-Green hoặc Canary đầy đủ

Module này học bốn chiến lược triển khai. Cần phân biệt hai chiến lược native của Deployment với cách triển khai nâng cao:

| Chiến lược | Deployment hỗ trợ trực tiếp? | Cách triển khai thường dùng |
| --- | --- | --- |
| Recreate | Có, strategy type Recreate | Một Deployment, dừng bản cũ rồi tạo bản mới |
| Rolling Update | Có, strategy type RollingUpdate | Một Deployment, điều chỉnh maxSurge/maxUnavailable |
| Blue-Green | Không phải strategy type native của Deployment | Hai Deployment riêng, hai Service/subset và chuyển traffic ở Gateway/Ingress/mesh |
| Canary | Không phải weighted strategy native của Deployment | Deployment candidate riêng và traffic splitting qua Gateway/service mesh hoặc rollout controller chuyên dụng |

Không nên gọi RollingUpdate với maxSurge nhỏ là Canary. RollingUpdate có thể chỉ tạo một Pod mới trước, nhưng Service thường phân phối request tới các endpoint Ready theo cơ chế bình thường; nó không mặc định đảm bảo candidate nhận đúng 1%, 5% hay 10% traffic.

Nếu cần traffic weight, promotion gate và phân tích candidate riêng, dùng cơ chế routing/controller được thiết kế cho Blue-Green hoặc Canary. Deployment vẫn có thể làm nền để chạy các ReplicaSet/Pod của từng màu hoặc cohort.

## 14. Các tham số Deployment quan trọng khi rollout

| Tham số | Mặc định | Tác động |
| --- | --- | --- |
| strategy type | RollingUpdate | Chọn Recreate hoặc RollingUpdate |
| maxSurge | 25% replicas | Số Pod có thể vượt desired replicas |
| maxUnavailable | 25% replicas | Số Pod unavailable tối đa trong rollout |
| minReadySeconds | 0 | Thời gian Pod phải Ready liên tục để được tính Available |
| progressDeadlineSeconds | 600 giây | Deadline để phát hiện rollout không tiến triển |
| revisionHistoryLimit | 10 | Số ReplicaSet cũ giữ lại cho history/rollback |
| replicas | 1 nếu không khai báo | Số Pod mong muốn |

Các giá trị mặc định có thể bị thay đổi bởi manifest, Helm chart hoặc admission policy. Kiểm tra cấu hình thực tế sau khi render/apply, không chỉ đọc values file.

### HPA và rollout

HorizontalPodAutoscaler có thể thay đổi replicas trong lúc rollout. Khi đó số Pod surge và capacity cần được tính theo desired replicas mới. Nếu HPA scale up cùng lúc cluster thiếu tài nguyên, Pod mới có thể Pending; nếu scale down, availability budget cũng thay đổi. Theo dõi HPA, Deployment và node capacity cùng lúc.

### Resource requests và limits

Scheduler dựa chủ yếu vào requests để đặt Pod. Nếu request quá cao, Pod surge có thể không schedule; nếu quá thấp, nhiều Pod cùng node có thể tranh CPU/memory. Đặt requests/limits theo workload và kiểm tra node headroom trước release.

## 15. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Readiness probe chỉ kiểm tra port | Pod Ready trước khi dependency/warm-up xong | Đưa critical initialization vào readiness state |
| maxSurge quá cao | DB connection, memory hoặc CPU tăng đột biến | Tính capacity và giới hạn batch |
| maxSurge=0, maxUnavailable=0 | Cấu hình không hợp lệ | Cho phép ít nhất một trong hai giá trị lớn hơn 0 |
| maxUnavailable quá lớn | Capacity phục vụ giảm mạnh trong rollout | Đặt theo SLO và số replica |
| Không có graceful shutdown | Request/message đang xử lý có thể bị gián đoạn | Drain, idempotency và grace period |
| Liveness phụ thuộc database | Mất DB làm restart hàng loạt Pod | Tách liveness khỏi readiness/dependency health |
| App cũ không tương thích schema mới | Request lỗi trong thời gian version overlap hoặc rollback | Expand–migrate–contract và contract tests |
| revisionHistoryLimit bằng 0 | Không còn ReplicaSet cũ để undo | Giữ lịch sử đủ dài cho rollback window |
| Image tag mutable | Khó xác định artifact thực tế khi rollback | Dùng immutable tag hoặc digest |
| Chỉ nhìn rollout status | Không phát hiện lỗi nghiệp vụ sau deploy | Kiểm tra smoke, SLO, data và dependency |
| Dùng PDB thay maxUnavailable | Rollout không tuân theo kỳ vọng availability | Cấu hình Deployment strategy riêng; dùng PDB đúng phạm vi |

## 16. Thực hành: triển khai Checkout API bằng RollingUpdate

**Bối cảnh:** Checkout API đang chạy 4 replica phiên bản v4. Nhóm cần cập nhật lên v5 trên Kubernetes. Phiên bản mới tăng thời gian khởi tạo cache, dùng cùng database schema và cần có đủ connection pool trước khi nhận traffic.

### Phần A — Chuẩn bị

1. Xác nhận image v5 bất biến và đã được kiểm tra ở môi trường trước.
2. Xác minh schema hiện tại tương thích đồng thời với v4 và v5.
3. Tính connection budget cho 4 replica cộng maxSurge.
4. Chọn maxSurge và maxUnavailable theo capacity/SLO.
5. Cấu hình startup, readiness và liveness probe riêng.
6. Đặt terminationGracePeriodSeconds đủ cho request drain.

### Phần B — Thực hiện rollout

1. Apply Deployment với image v5 và RollingUpdate.
2. Theo dõi ReplicaSet cũ/mới và số Pod Ready.
3. Xác nhận Pod mới chỉ nhận traffic sau khi warm-up critical hoàn tất.
4. Theo dõi error rate, p95/p99, CPU, memory và DB connection.
5. Pause rollout nếu gate không đạt hoặc có dấu hiệu dependency overload.

### Phần C — Xác minh sau rollout

1. Xác nhận toàn bộ replica mong muốn đang chạy image digest v5.
2. Kiểm tra không còn Pod cũ ngoài kế hoạch.
3. Chạy critical checkout journey với test identity.
4. Đối soát dữ liệu đơn hàng/event và kiểm tra queue worker.
5. Quan sát SLO trong soak window phù hợp.

### Phần D — Thử rollback trong môi trường thực hành

1. Tạo một revision mới có lỗi readiness hoặc smoke test có thể phát hiện.
2. Quan sát rollout bị dừng hoặc không tiến triển.
3. Dùng rollout history để xác định revision trước.
4. Thực hiện undo theo runbook.
5. Xác nhận Pod cũ Ready, traffic phục hồi và dữ liệu không bị ảnh hưởng.
6. Ghi rõ giới hạn: undo Deployment không tự rollback schema hoặc side effect.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Deployment strategy | Recreate/RollingUpdate và cấu hình surge/unavailable |
| Capacity | Desired replicas, peak Pod count, CPU/memory và DB connection budget |
| Readiness | Startup/readiness/liveness result và thời điểm Available |
| Rollout | ReplicaSet cũ/mới, Pod Ready/Unavailable, thời gian rollout |
| Routing | EndpointSlice, request distribution và drain behavior |
| Service health | Error rate, p95/p99, traffic và saturation |
| Data compatibility | Schema version, contract test và business invariant |
| Rollback | Revision nguồn, lệnh/đường thực hiện, kết quả và giới hạn |
| Final state | Image digest, replica count, SLO và người xác nhận |

## 17. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích Deployment, ReplicaSet, Pod, Service và EndpointSlice trong rollout.
2. Ánh xạ Recreate và RollingUpdate vào spec.strategy.type.
3. Mô tả trình tự tạo/xóa Pod của mỗi chiến lược.
4. Tính maxSurge, maxUnavailable và quy tắc làm tròn phần trăm.
5. Ước lượng capacity cho Pod surge và dependency connection.
6. Cấu hình startup, readiness, liveness và minReadySeconds phù hợp.
7. Thiết kế graceful shutdown và hiểu vai trò của termination grace period.
8. Phân biệt PDB với maxUnavailable của Deployment.
9. Theo dõi rollout, nhận diện ProgressDeadlineExceeded và xử lý Pod bị kẹt.
10. Sử dụng rollout history/undo và hiểu giới hạn rollback.
11. Bảo đảm API/schema/event tương thích khi Pod cũ và mới cùng chạy.
12. Phân biệt Deployment RollingUpdate với Blue-Green/Canary có traffic splitting.

Recreate và RollingUpdate là hai cơ chế cập nhật trực tiếp của Kubernetes Deployment. Recreate phù hợp khi cần dừng toàn bộ Pod cũ trước khi tạo bản mới và chấp nhận khoảng gián đoạn; RollingUpdate phù hợp khi muốn thay Pod theo batch, duy trì capacity và có thể chạy nhiều phiên bản trong thời gian chuyển tiếp. Một rollout an toàn cần kết hợp strategy với readiness, capacity, graceful shutdown, compatibility và quan sát sau deploy; riêng trạng thái rollout complete chưa đủ để chứng minh nghiệp vụ đã khỏe.
