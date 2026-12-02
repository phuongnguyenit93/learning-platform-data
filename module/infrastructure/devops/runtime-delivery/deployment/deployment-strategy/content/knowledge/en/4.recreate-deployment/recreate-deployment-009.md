# Đánh giá ưu điểm, giới hạn và các rủi ro dữ liệu của Recreate

## 1. Recreate là gì?

**Recreate** là chiến lược triển khai thay toàn bộ nhóm Pod hiện tại bằng nhóm Pod của phiên bản mới. Với Kubernetes Deployment, khi Pod template thay đổi và chiến lược được đặt là Recreate, Deployment controller xóa các Pod của ReplicaSet cũ trước khi tạo Pod cho ReplicaSet mới. Trong khoảng chuyển tiếp, dịch vụ có thể không còn Pod Ready để nhận request.

Luồng cơ bản:

~~~mermaid
flowchart TD
    A[Phiên bản v1 đang phục vụ] --> B[Ngừng nhận request mới]
    B --> C[Drain và kết thúc Pod v1]
    C --> D[Không còn endpoint Ready]
    D --> E[Tạo Pod v2]
    E --> F[Startup và readiness checks]
    F --> G{Pod v2 sẵn sàng?}
    G -- Chưa --> H[Giữ traffic đóng và xử lý lỗi]
    H --> F
    G -- Rồi --> I[Service đưa endpoint v2 vào phục vụ]
    I --> J[Kiểm tra smoke test và telemetry]
~~~

Điểm quan trọng là Recreate tạo ra **khoảng gián đoạn có chủ đích** để tránh cho hai phiên bản thuộc cùng Deployment cùng phục vụ trong một đợt cập nhật. Đây không phải cơ chế chuyển traffic dần. Khi nhóm cũ đã dừng mà nhóm mới chưa Ready, Service thường không có endpoint backend tương ứng và người dùng có thể nhận lỗi 503, timeout hoặc trang bảo trì.

Recreate là một kiểu chiến lược của Kubernetes Deployment. Không nên mặc định rằng StatefulSet, DaemonSet hay mọi dịch vụ cloud đều hỗ trợ trường cấu hình cùng tên và cùng ngữ nghĩa. Trên nền tảng khác, có thể triển khai mô hình stop-and-start tương đương bằng cách dừng nhóm cũ, tạo nhóm mới rồi mở traffic sau khi kiểm tra.

## 2. Recreate hoạt động trên Kubernetes như thế nào?

### 2.1. Hành vi của Deployment

Deployment có hai chiến lược phổ biến là RollingUpdate và Recreate. Với Recreate:

- Khi Pod template thay đổi, controller chấm dứt các Pod cũ thuộc Deployment trước.
- Sau khi các Pod cũ được xóa, controller mới tạo Pod theo template mới.
- Không có giai đoạn rollout mà controller chủ động duy trì hai ReplicaSet cùng số lượng Pod để chuyển đổi từng phần như Rolling Update.
- Các Pod cũ có thể cần thời gian kết thúc theo termination grace period; Pod mới còn cần được schedule, kéo image, khởi động và vượt qua readiness probe.
- Service selector thường vẫn giữ nguyên; trong khoảng không có endpoint Ready, request không có backend ứng dụng để xử lý.

Hai tham số maxSurge và maxUnavailable thuộc chiến lược RollingUpdate, không làm Recreate có khả năng giữ Pod cũ trong lúc tạo Pod mới. PodDisruptionBudget cũng không biến Recreate thành triển khai không downtime: PDB chủ yếu điều phối các yêu cầu eviction tự nguyện, còn rollout do Deployment controller quản lý theo strategy của Deployment. Vì vậy, phải tính khoảng không có endpoint vào kế hoạch bảo trì.

Recreate không có nghĩa mọi tiến trình dừng cùng một mili giây. Pod có thể cần drain request đang chạy, chạy preStop hook và kết thúc tiến trình. Vì vậy, thời gian ngừng phục vụ phụ thuộc vào thời gian kết thúc Pod cũ, khả năng cấp phát Pod mới và thời gian kiểm tra sức khỏe.

### 2.2. Manifest Deployment mẫu

Manifest dưới đây minh họa một dịch vụ orders có ba replica. Tên image, ConfigMap, Secret và endpoint health là ví dụ, cần thay bằng tài nguyên thực tế.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 300
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
        app-version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example.com/orders:2.0.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config-v2
            - secretRef:
                name: orders-secret-v2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

Service cần chọn đúng label ứng dụng. Label app-version có thể dùng để quan sát phiên bản, còn selector Service ví dụ vẫn chọn app=orders:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: prod
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Trong giai đoạn Recreate, Service vẫn tồn tại nhưng có thể không có endpoint Ready. Kiểm tra EndpointSlice để xác nhận trạng thái thực tế; không suy ra ứng dụng đang phục vụ chỉ từ việc Service object còn tồn tại.

### 2.3. Theo dõi rollout

Các lệnh sau giúp quan sát trạng thái trong namespace prod:

~~~bash
kubectl -n prod apply -f deployment.yaml
kubectl -n prod rollout status deployment/orders --timeout=5m
kubectl -n prod rollout history deployment/orders
kubectl -n prod get deployment orders
kubectl -n prod get replicasets -l app=orders
kubectl -n prod get pods -l app=orders -o wide
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders
kubectl -n prod describe deployment orders
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Khi Pod mới không lên, kiểm tra Pod events, image pull, scheduling, Secret/ConfigMap, quyền runtime, network, probe và log ứng dụng. Trạng thái Running chưa chứng minh Pod đã sẵn sàng nhận request; cần xem Ready condition và endpoint của Service.

## 3. Ưu điểm của Recreate

### 3.1. Cách vận hành dễ hiểu

Quy trình thay phiên bản có trình tự rõ ràng: dừng nhóm cũ, khởi tạo nhóm mới, kiểm tra rồi mở phục vụ. Với hệ thống nhỏ hoặc môi trường có cửa sổ bảo trì, trình tự này dễ giải thích, ghi nhận và diễn tập. Đội vận hành không phải điều phối nhiều bước tăng dần tỷ trọng traffic giữa các nhóm Pod trong cùng Deployment.

### 3.2. Tránh giai đoạn hai phiên bản của cùng Deployment cùng phục vụ

Rolling Update có thể để Pod v1 và v2 cùng nhận request trong một khoảng thời gian. Recreate loại bỏ khoảng chồng lấn do chính Deployment đó quản lý. Điều này có ích khi ứng dụng không hỗ trợ chạy đồng thời hai phiên bản, chẳng hạn:

- Hai phiên bản dùng chung một thư mục dữ liệu cục bộ với định dạng không tương thích.
- Ứng dụng giữ trạng thái trong bộ nhớ và không có cơ chế đồng bộ giữa phiên bản.
- Một tiến trình độc quyền cần giữ lock hoặc chỉ cho phép một instance thực hiện một tác vụ tại một thời điểm.
- Thay đổi giao thức nội bộ khiến v1 và v2 không thể cùng phục vụ cùng một endpoint.

Tuy nhiên, cần xác định chính xác phạm vi loại bỏ chồng lấn. Recreate chỉ kiểm soát các Pod thuộc Deployment đang cập nhật. Một consumer khác, cron job, dịch vụ khác, client cũ hoặc workload ở cluster khác vẫn có thể tương tác với database và API trong cùng thời gian.

### 3.3. Giảm nhu cầu chạy song song hai nhóm ứng dụng

Do không duy trì nhóm Pod cũ và mới cùng lúc, Recreate thường có nhu cầu tài nguyên ứng dụng bổ sung thấp hơn Blue-Green và thấp hơn Rolling Update có maxSurge. Sau khi Pod cũ kết thúc, tài nguyên của chúng được giải phóng để nhóm mới sử dụng.

Điều này hữu ích khi cluster có giới hạn CPU/memory hoặc cloud quota không đủ cho hai nhóm đầy đủ. Dù vậy, vẫn phải có đủ tài nguyên để tạo và chạy nhóm mới; việc dừng Pod cũ không giải quyết được tình trạng thiếu node, thiếu IP, thiếu quota hoặc Pod không phù hợp ràng buộc scheduling.

### 3.4. Thích hợp với dịch vụ chấp nhận downtime

Recreate có thể phù hợp với:

- Môi trường development, test, sandbox hoặc hệ thống demo.
- Dịch vụ nội bộ có cửa sổ bảo trì được thống nhất.
- Worker có thể tạm dừng nếu queue lưu giữ công việc và consumer được khởi động lại an toàn.
- Ứng dụng đơn giản, không yêu cầu phục vụ liên tục và có quy trình khởi động/kiểm tra ngắn.
- Thay đổi mà việc chạy đồng thời phiên bản cũ và mới gây rủi ro lớn, trong khi downtime được chấp nhận.

Không nên chọn Recreate chỉ vì cấu hình đơn giản. Cần so sánh chi phí downtime, khả năng khôi phục và mức ảnh hưởng tới người dùng với chi phí tài nguyên của các chiến lược khác.

## 4. Giới hạn và chi phí vận hành

### 4.1. Downtime là đặc tính của chiến lược

Trong giai đoạn giữa lúc nhóm cũ dừng và nhóm mới Ready, dịch vụ có thể không xử lý request. Thời gian gián đoạn có thể ước lượng:

[
T_{down} approx T_{stop} + T_{schedule/pull} + T_{startup} + T_{ready} + T_{route}
]

Trong đó:

- (T_{stop}): thời gian drain request, chạy preStop và kết thúc Pod cũ.
- (T_{schedule/pull}): thời gian scheduler tìm node phù hợp và node kéo image.
- (T_{startup}): thời gian tiến trình và dependency client khởi động.
- (T_{ready}): thời gian kiểm tra readiness và warm-up cần thiết.
- (T_{route}): thời gian endpoint/gateway/load balancer nhận biết backend mới.

Đây là mô hình ước lượng theo các giai đoạn; một số hoạt động có thể chồng lấn. Hãy đo bằng dữ liệu các lần phát hành trước thay vì hứa một con số cố định. Nếu yêu cầu downtime tối đa thấp hơn thời gian khởi động và xác minh thực tế, Recreate không đáp ứng yêu cầu.

### 4.2. Không có backend dự phòng của chính Deployment

Trong thời gian chuyển đổi, Service có thể không có endpoint. Người dùng có thể thấy lỗi, request bị từ chối hoặc timeout. Nếu có yêu cầu ghi dữ liệu trong thời gian bảo trì, cần thiết kế một trong các cách:

- Hiển thị trang bảo trì hoặc phản hồi retry có kiểm soát.
- Đưa request vào hàng đợi bền vững ở tầng độc lập với ứng dụng đang dừng.
- Tạm khóa thao tác ghi nhưng cho phép đọc từ một hệ thống khác nếu kiến trúc hỗ trợ.
- Dùng gateway để trả thông báo bảo trì và giới hạn retry nhằm tránh tạo đợt tải dồn khi mở lại.

Không nên để client retry liên tục không giới hạn. Khi dịch vụ hoạt động trở lại, retry storm có thể làm database hoặc ứng dụng mới quá tải.

### 4.3. Tài nguyên thấp hơn nhưng không bằng không

Recreate giảm nhu cầu overlap của hai nhóm ứng dụng, nhưng các tài nguyên khác vẫn cần được dự phòng:

- CPU/memory để chạy đủ replica mới và sidecar.
- Node capacity, Pod IP, volume attach, storage và quota để tạo Pod.
- Kết nối database, queue, cache và dịch vụ ngoài khi các Pod mới khởi động đồng thời.
- Tài nguyên cho migration, cache warm-up, background job và tác vụ đồng bộ sau triển khai.

Nếu tất cả Pod mới khởi động cùng lúc, database có thể nhận một đợt connection burst. Cần kiểm soát pool size, startup concurrency, retry/backoff và thời gian warm-up.

### 4.4. Rollback cũng gây thêm downtime

Nếu v2 không hoạt động, quay về v1 bằng Recreate có nghĩa là dừng nhóm v2, sau đó tạo nhóm v1 và chờ readiness. Trong khoảng này dịch vụ tiếp tục gián đoạn. Vì vậy, cần xác định trước thời gian rollback, artifact cũ, cấu hình cũ và điều kiện tương thích dữ liệu.

Kubernetes lưu lịch sử Pod template revision trong Deployment nếu revision history còn được giữ, nhưng history không phải bản sao lưu database hay cấu hình bên ngoài. Nếu migration đã phá vỡ khả năng chạy của v1, lệnh rollback workload không đủ để khôi phục hệ thống.

## 5. Rủi ro dữ liệu: điều Recreate không giải quyết

### 5.1. Dừng Pod không đưa dữ liệu về trạng thái cũ

Pod là tiến trình chạy ứng dụng; database, object storage, queue và dịch vụ ngoài có vòng đời độc lập. Khi v1 dừng, dữ liệu v1 đã ghi vẫn còn. Khi v2 khởi động, nó có thể đọc hoặc biến đổi dữ liệu đó. Nếu v2 ghi định dạng mới, v1 có thể không hiểu dữ liệu khi rollback.

Ví dụ: v2 thêm trạng thái đơn hàng DELIVERY_SCHEDULED. Trong thời gian v2 chạy, một số đơn được ghi trạng thái mới. Nếu quay về v1 mà code cũ chỉ chấp nhận NEW, PAID và SHIPPED, v1 có thể lỗi khi đọc các đơn này. Việc không có Pod v1 và v2 chạy đồng thời không loại bỏ vấn đề tương thích dữ liệu qua thời gian.

### 5.2. Migration schema có thể không đảo ngược

Các thay đổi có rủi ro cao gồm:

- Xóa cột/bảng hoặc đổi tên trực tiếp khi ứng dụng cũ còn có thể cần chúng.
- Đổi kiểu dữ liệu gây mất thông tin hoặc cắt ngắn giá trị.
- Thêm NOT NULL/constraint khi dữ liệu hiện có chưa đáp ứng.
- Chuyển đổi enum hoặc trạng thái mà phiên bản trước không hiểu.
- Gộp/tách bảng và thay đổi khóa khiến code cũ không thể truy vấn.
- Backfill lớn gây lock, tăng tải hoặc làm đầy storage.

Một câu lệnh migration chạy thành công không chứng minh dữ liệu đúng. Cần kiểm tra số bản ghi, null count, uniqueness, foreign key, giá trị ngoài miền, tổng tiền hoặc invariant nghiệp vụ phù hợp.

### 5.3. Side effect bên ngoài vẫn tồn tại

Ứng dụng có thể đã gửi email, gọi cổng thanh toán, phát event, tạo hóa đơn hoặc đẩy dữ liệu sang hệ thống khác. Dừng Pod không thu hồi các side effect đó. Nếu triển khai lại hoặc rollback và chạy lại tác vụ, cần idempotency key, deduplication và đối soát để tránh xử lý trùng.

Với queue:

- Dừng consumer có kiểm soát và chờ message đang xử lý hoàn tất hoặc được trả lại queue.
- Không commit offset/ack trước khi xử lý bền vững thành công.
- Xác định message do v2 phát ra có tương thích với consumer v1 hay không.
- Kiểm tra backlog và tốc độ xử lý sau khi khởi động lại.

Với worker định kỳ, cần ngăn hai lượt job cùng chạy, xử lý lock và xác định trạng thái checkpoint để không bỏ sót hoặc nhân đôi công việc.

### 5.4. Persistent Volume không thay thế backup

PersistentVolume có thể giữ dữ liệu qua vòng đời Pod nếu được cấu hình và sử dụng đúng. Tuy nhiên:

- Dữ liệu trên ephemeral storage hoặc filesystem trong container có thể mất khi Pod bị thay.
- PVC/PV có thể tồn tại nhưng dữ liệu vẫn bị migration lỗi hoặc ứng dụng ghi sai.
- Snapshot cần được kiểm tra tính nhất quán theo database và khả năng restore.
- Backup cần có thời điểm, retention, quyền truy cập, encryption và người chịu trách nhiệm.

Trước thay đổi có rủi ro, xác định RPO (mức mất dữ liệu tối đa chấp nhận) và RTO (thời gian khôi phục mục tiêu). Diễn tập restore hoặc point-in-time recovery trong môi trường phù hợp; không đợi đến khi production lỗi mới kiểm tra bản backup đầu tiên.

## 6. Quy trình triển khai Recreate an toàn

### 6.1. Trước khi dừng phiên bản cũ

1. **Chốt release:** ghi image digest, build ID, config revision, namespace/cluster, migration revision và người chịu trách nhiệm.
2. **Xác nhận cửa sổ downtime:** thông báo thời gian, dịch vụ bị ảnh hưởng, trang bảo trì, đối tượng phụ thuộc và kênh xử lý sự cố.
3. **Kiểm tra quyền:** xác minh deployer có quyền cập nhật Deployment; runtime identity của v2 đọc được Secret và truy cập dependency.
4. **Kiểm tra capacity:** xác nhận đủ CPU/memory requests, node phù hợp, quota, Pod IP, volume và connection budget.
5. **Kiểm tra artifact/config:** image có thể pull; ConfigMap/Secret đúng revision; endpoint, certificate và feature flag hợp lệ.
6. **Kiểm tra dữ liệu:** đánh giá migration, backup/restore, tương thích dữ liệu, queue, job và side effect.
7. **Kiểm tra rollback:** bảo đảm image/config cũ còn sẵn sàng; xác định rollback hay roll forward nếu schema đã thay đổi.
8. **Diễn tập health gate:** readiness, smoke test và dashboard hoạt động trước khi bắt đầu cửa sổ phát hành.

### 6.2. Đóng traffic và kết thúc ứng dụng cũ

Trước khi dừng:

- Chuyển gateway sang trang bảo trì hoặc chặn request ghi mới theo kế hoạch.
- Ngừng nhận message mới nếu worker cần được drain.
- Chờ request đang xử lý hoàn tất trong giới hạn thời gian.
- Flush dữ liệu/telemetry cần thiết và đóng kết nối an toàn.
- Xác nhận không còn job độc quyền hoặc transaction đang chạy.

Graceful shutdown cần được thiết kế trong ứng dụng. preStop hook có thể giúp điều phối drain, nhưng không thay thế việc ứng dụng xử lý SIGTERM và hoàn tất request. Nếu thời gian xử lý dài hơn termination grace period, tiến trình có thể bị kill trước khi hoàn tất.

### 6.3. Migration và kiểm tra dữ liệu

Chạy migration theo một bước có kiểm soát, thường qua pipeline hoặc Job riêng với identity có quyền phù hợp. Tránh để mọi replica tự chạy migration đồng thời khi khởi động. Nếu migration cần lock, dùng cơ chế lock an toàn và có timeout; xác minh phiên bản schema sau khi chạy.

Nếu migration không tương thích ngược, xác định rõ rằng rollback code có thể không còn khả thi. Khi đó, phải có quy trình restore đã kiểm chứng hoặc kế hoạch roll forward. Đừng xóa backup hoặc dữ liệu cũ cho đến khi hoàn thành cửa sổ xác nhận.

### 6.4. Khởi động phiên bản mới

1. Áp dụng Pod template với image digest và config revision đã duyệt.
2. Theo dõi scheduling, image pull, startup probe và readiness probe.
3. Xác nhận đủ replica Ready và Service có endpoint mới.
4. Chạy smoke test qua đường truy cập thực tế, kiểm tra cả đọc và ghi an toàn.
5. Quan sát log, error rate, latency, database, queue và chỉ số nghiệp vụ.
6. Chỉ mở traffic hoặc tắt trang bảo trì khi các health gate đạt.

### 6.5. Theo dõi sau khi mở phục vụ

Trong giai đoạn đầu, quan sát:

- Số replica desired/available/ready và restart count.
- HTTP 5xx, timeout, p95/p99 latency và tỷ lệ request thành công.
- Tỷ lệ nghiệp vụ thành công, giao dịch trùng, bản ghi lỗi hoặc dữ liệu sai invariant.
- Database connection, lock, slow query, replication lag và migration progress.
- Queue lag, dead-letter, retry, job checkpoint và lỗi tích hợp.
- CPU/memory, throttling, OOMKilled, cache hit rate và thời gian warm-up.

Một lần rollout báo thành công chỉ xác nhận controller đạt điều kiện tiến trình; đội vận hành vẫn cần xác nhận nghiệp vụ và dữ liệu đúng.

## 7. Rollback và khôi phục dữ liệu

### 7.1. Rollback Deployment

Có thể xem lịch sử và quay về Pod template trước:

~~~bash
kubectl -n prod rollout history deployment/orders
kubectl -n prod rollout history deployment/orders --revision=2
kubectl -n prod rollout undo deployment/orders
kubectl -n prod rollout status deployment/orders --timeout=5m
~~~

Nếu cần revision cụ thể, xác minh revision đó trước rồi mới chỉ định bằng tham số to-revision. Lệnh undo tạo một thay đổi rollout mới; với chiến lược Recreate, nhóm Pod hiện tại sẽ bị dừng trước khi nhóm Pod của revision cũ được tạo lại. Vì vậy rollback vẫn có downtime.

Trong môi trường GitOps, thay đổi cần được phản ánh trong nguồn khai báo mong muốn; nếu chỉ chạy lệnh trực tiếp mà Git vẫn mô tả v2, controller có thể đưa hệ thống trở lại v2.

### 7.2. Rollback ứng dụng không phải rollback dữ liệu

Phân biệt ba hành động:

| Hành động | Phục hồi điều gì? | Điều không tự phục hồi |
| --- | --- | --- |
| Rollback Deployment | Pod template/image của ứng dụng | Schema, bản ghi, queue, event và side effect |
| Rollback cấu hình | ConfigMap/Secret/feature flag theo revision | Dữ liệu đã ghi và credential bên ngoài đã bị thu hồi |
| Restore database | Trạng thái database theo backup/PITR | Email, thanh toán, message hoặc thay đổi ở hệ thống khác; dữ liệu mới sau điểm restore có thể mất |

Nếu dữ liệu v2 đã ghi vẫn hợp lệ nhưng v1 không hiểu, có thể cần phát hành bản sửa tiến thay vì khôi phục image. Nếu phải restore, đánh giá RPO, dữ liệu phát sinh sau điểm khôi phục và quy trình đối soát với hệ thống ngoài.

### 7.3. Quyết định rollback hay roll forward

| Tình huống | Hướng xử lý thường phù hợp |
| --- | --- |
| v2 lỗi trước khi ghi dữ liệu mới; schema vẫn tương thích v1 | Có thể rollback Deployment về v1 |
| Cấu hình v2 sai nhưng code v1/v2 đều hỗ trợ revision cũ | Khôi phục cấu hình hoặc tắt feature flag rồi kiểm tra lại |
| v2 đã ghi giá trị mới mà v1 không hiểu | Dừng traffic v2; đánh giá dữ liệu và ưu tiên sửa tiến hoặc chuyển đổi dữ liệu có kiểm soát |
| Migration phá hủy dữ liệu hoặc xóa cấu trúc cần cho v1 | Cần restore có đánh giá mất dữ liệu hoặc roll forward; undo Deployment không đủ |
| Side effect ngoài đã phát sinh | Đối soát, bù trừ hoặc chạy tác vụ idempotent; không thể chỉ xóa Pod để đảo tác động |

### 7.4. Mô hình Expand–Migrate–Contract vẫn hữu ích

Ngay cả khi Recreate tránh chạy v1/v2 song song trong một Deployment, mô hình Expand–Migrate–Contract vẫn giảm rủi ro:

- **Expand:** thêm cấu trúc mới theo cách không phá dữ liệu và phụ thuộc cũ.
- **Migrate:** chuyển đổi/backfill dữ liệu theo lô, có thể chạy lại và kiểm tra invariant.
- **Contract:** loại bỏ cột, API hoặc định dạng cũ sau khi không còn client, job, consumer hay phương án rollback cần chúng.

Nếu hệ thống thực sự có một cửa sổ bảo trì và mọi consumer đều được dừng, có thể thực hiện thay đổi mạnh hơn trong cửa sổ đó. Nhưng cần hiểu tác động, backup và đường khôi phục; Recreate không tự biến migration phá hủy thành an toàn.

## 8. So sánh Recreate với các chiến lược khác

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime | Có khoảng gián đoạn trong lúc thay nhóm | Có thể rất thấp nếu đủ replica và readiness | Thường rất thấp khi chuyển route thành công | Thường rất thấp khi chuyển dần traffic |
| Tài nguyên ứng dụng | Thường thấp hơn vì không duy trì hai nhóm cùng lúc | Cần headroom theo maxSurge | Cao, thường gần hai nhóm đầy đủ | Cần nhóm canary và capacity cho stable |
| Hai phiên bản cùng nhận traffic | Không chủ động duy trì trong cùng Deployment | Có thể xảy ra | Có thể tồn tại song song nhưng route chọn nhóm | Có chủ đích phân traffic cho hai nhóm |
| Độ phức tạp điều phối | Thấp | Trung bình | Cao hơn do quản lý hai môi trường và route | Cao hơn do weighted routing và phân tích tín hiệu |
| Rủi ro tương thích dữ liệu | Vẫn có qua thời gian, client/worker khác và rollback | Cao trong giai đoạn Pod cũ/mới cùng chạy | Hai nhóm có thể dùng chung dữ liệu | Canary có thể ghi dữ liệu ảnh hưởng toàn hệ thống |
| Rollback | Dừng v2 rồi khởi động v1; tiếp tục downtime | Rollout lại revision trước | Chuyển route về nhóm cũ nếu nhóm còn sẵn sàng | Đưa weight về stable nếu dữ liệu cho phép |
| Phù hợp | Dịch vụ chấp nhận downtime hoặc không thể chạy phiên bản song song | Dịch vụ tương thích hỗn hợp và cần cập nhật liên tục | Dịch vụ cần kiểm tra nhóm mới trước khi chuyển toàn bộ | Dịch vụ cần đo tác động trên một phần traffic |

Recreate đơn giản và tiết kiệm overlap, nhưng đổi lại bằng downtime. Nếu SLO yêu cầu phục vụ liên tục, nên đánh giá Rolling Update, Blue-Green hoặc Canary cùng khả năng tương thích dữ liệu và tài nguyên. Nếu Recreate là lựa chọn bắt buộc do ứng dụng không thể chạy hai phiên bản, cần biến downtime thành cửa sổ bảo trì có kiểm soát và có phương án xử lý request trong thời gian đó.

## 9. Khi nào nên và không nên chọn Recreate?

**Nên cân nhắc Recreate khi:**

- Downtime đã được chấp nhận và có cửa sổ bảo trì rõ ràng.
- Dịch vụ nhỏ, nội bộ hoặc không thuộc luồng giao dịch cần liên tục.
- Ứng dụng không thể chạy đồng thời hai phiên bản do trạng thái hoặc tài nguyên độc quyền.
- Cluster/cloud không đủ tài nguyên cho hai nhóm ứng dụng và việc bổ sung capacity không kinh tế.
- Quy trình dừng, migration, khởi động, kiểm tra và khôi phục đã được diễn tập.

**Không nên chọn Recreate khi:**

- Dịch vụ có SLO yêu cầu gần zero downtime hoặc phục vụ giao dịch liên tục.
- Downtime gây mất doanh thu, mất request hoặc vi phạm cam kết với khách hàng.
- Ứng dụng khởi động lâu, cần warm-up lớn hoặc phụ thuộc nhiều dịch vụ dễ lỗi.
- Không có backup/restore đã kiểm chứng hoặc dữ liệu mới không tương thích phiên bản cũ.
- Queue, cron job hoặc consumer không thể dừng/drain an toàn.
- Không có trang bảo trì, cơ chế retry/queue hoặc người trực trong cửa sổ triển khai.

## 10. Bài thực hành: phát hành orders v1 sang v2 bằng Recreate

**Bối cảnh:** dịch vụ orders chạy ba replica trên Kubernetes. v2 thay đổi logic xử lý đơn và cần một cột dữ liệu mới. Người học phải đánh giá downtime, dừng workload có kiểm soát, triển khai phiên bản mới, kiểm tra dữ liệu và diễn tập rollback.

### Phần A – Đánh giá trước khi triển khai

1. Ghi image digest và config revision của v1/v2.
2. Xác định SLO, thời gian downtime tối đa và cửa sổ bảo trì.
3. Kiểm tra Service, Deployment, endpoint health, database, queue và job liên quan.
4. Tính thời gian dừng Pod, kéo image, khởi động và readiness từ lần triển khai thử.
5. Xác định migration có tương thích v1 hay không; chuẩn bị backup/PITR và kế hoạch restore/roll forward.

**Kết quả cần ghi:** lý do chọn Recreate, downtime dự kiến, người phê duyệt, các dependency bị ảnh hưởng và điều kiện NO-GO.

### Phần B – Diễn tập dừng và khởi động

1. Triển khai Recreate trong namespace lab.
2. Bật trang bảo trì hoặc chặn request ghi mới.
3. Theo dõi Pod v1 kết thúc, grace period và số endpoint Ready.
4. Triển khai image v2 cùng ConfigMap/Secret đúng revision.
5. Theo dõi scheduling, image pull, startup/readiness và endpoint mới.
6. Chạy smoke test đọc/ghi an toàn trước khi mở traffic.

**Kết quả cần ghi:** thời điểm bắt đầu, thời điểm không còn endpoint, thời điểm v2 Ready, thời điểm mở traffic và tổng downtime đo được.

### Phần C – Kiểm tra dữ liệu và side effect

1. Xác minh schema revision sau migration.
2. So sánh số bản ghi, trạng thái đơn, null count và các invariant nghiệp vụ.
3. Kiểm tra queue lag, message lỗi, tác vụ chưa hoàn tất và job checkpoint.
4. Kiểm tra idempotency để tránh đơn trùng khi client retry.
5. Xác nhận dữ liệu do v2 ghi có thể được v1 đọc hay cần roll forward.

### Phần D – Diễn tập lỗi và khôi phục

1. Trong môi trường lab, mô phỏng v2 không vượt qua readiness hoặc smoke test.
2. Giữ traffic đóng và thu thập events/log/metrics.
3. Thử rollback Deployment về revision v1.
4. Đo downtime rollback và kiểm tra v1 có đọc được schema/dữ liệu hiện tại không.
5. Nếu dữ liệu không tương thích, mô tả phương án roll forward hoặc restore và lượng dữ liệu có thể mất theo RPO.

**Tiêu chí hoàn thành:** người học giải thích được vì sao Recreate gây downtime; ước lượng được thời gian gián đoạn; chứng minh quy trình drain, health check và mở traffic; phân biệt rollback ứng dụng với khôi phục dữ liệu; và đưa ra quyết định có căn cứ giữa rollback và roll forward.

## 11. Checklist Recreate trước, trong và sau phát hành

### Trước phát hành

- [ ] SLO và downtime đã được chấp thuận; có cửa sổ bảo trì và thông báo.
- [ ] Đã xác nhận cluster/namespace, image digest, ConfigMap/Secret và identity.
- [ ] Đã kiểm tra quota, node capacity, Pod IP, volume và dependency capacity.
- [ ] Có phương án trang bảo trì, chặn request mới, retry và queue.
- [ ] Có kế hoạch drain request, xử lý SIGTERM và termination grace period.
- [ ] Migration đã được đánh giá; backup/restore và RPO/RTO đã rõ.
- [ ] Image/config cũ còn sẵn sàng; rollback/roll forward đã được diễn tập.

### Trong phát hành

- [ ] Đóng traffic hoặc chuyển sang maintenance theo kế hoạch.
- [ ] Dừng consumer/job và drain request đúng cách.
- [ ] Xác nhận Pod cũ đã kết thúc và migration hoàn thành.
- [ ] Theo dõi scheduling, image pull, startup, readiness và endpoint.
- [ ] Chạy smoke test trước khi mở traffic.

### Sau phát hành

- [ ] Đủ replica Ready và Service có endpoint đúng.
- [ ] Request thực tế thành công, latency và error rate đạt SLO.
- [ ] Dữ liệu, queue, job và side effect được đối soát.
- [ ] Dashboard/log/trace gắn đúng release version và config revision.
- [ ] Ghi downtime thực tế, lỗi phát sinh và bài học cho lần triển khai sau.

**Ghi nhớ:** Recreate giúp thay toàn bộ nhóm Pod theo một trình tự đơn giản và tránh giai đoạn hai phiên bản của cùng Deployment cùng phục vụ. Đổi lại, dịch vụ có khoảng gián đoạn và rollback cũng cần khởi động lại nhóm cũ. Quan trọng nhất, việc dừng Pod không đảo ngược dữ liệu đã ghi, migration schema hay side effect bên ngoài. Chỉ chọn Recreate khi downtime được chấp nhận, dữ liệu có đường bảo vệ và quy trình khôi phục đã được kiểm chứng.
