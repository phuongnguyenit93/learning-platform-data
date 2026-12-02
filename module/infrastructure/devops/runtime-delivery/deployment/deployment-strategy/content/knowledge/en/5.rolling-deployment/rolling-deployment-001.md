# Hiểu cơ chế thay từng nhóm instance bằng Rolling Update

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Rolling Update là chiến lược thay thế phiên bản đang chạy theo từng nhóm nhỏ. Thay vì dừng toàn bộ phiên bản cũ rồi mới khởi động phiên bản mới, hệ thống lần lượt tạo instance mới, kiểm tra khả năng phục vụ, đưa chúng vào nhận lưu lượng rồi mới giảm số instance cũ.

Cơ chế này giúp duy trì năng lực phục vụ trong suốt quá trình phát hành nếu nhóm cấu hình đủ replica, tài nguyên, health check và giới hạn rollout phù hợp. Nó cũng tạo khoảng thời gian phiên bản cũ và mới cùng tồn tại. Vì vậy, ứng dụng, API và dữ liệu phải tương thích trong giai đoạn chuyển tiếp; chỉ có Pod mới ở trạng thái `Ready` chưa đủ để chứng minh bản phát hành an toàn.

Bài học tập trung vào cách controller thay từng nhóm instance, ý nghĩa của `maxSurge` và `maxUnavailable`, cách Kubernetes đưa Pod vào hoặc rút Pod khỏi luồng lưu lượng, cách theo dõi tiến trình và xử lý khi rollout không đạt yêu cầu. Các nguyên tắc tương tự cũng được áp dụng khi thay VM hoặc instance trong nhóm máy chủ trên cloud.

## 1. Rolling Update hoạt động như thế nào?

Rolling Update (triển khai cuốn chiếu) chia quá trình cập nhật thành nhiều đợt. Trong một đợt, hệ thống tạo một số instance chạy phiên bản mới, chờ chúng vượt qua điều kiện sức khỏe, sau đó mới loại bỏ một số instance cũ. Chu trình tiếp tục cho đến khi toàn bộ instance chạy phiên bản mới.

Trong Kubernetes, đối tượng `Deployment` quản lý các `ReplicaSet`. Khi cập nhật Pod template, Deployment tạo ReplicaSet mới cho phiên bản mới và điều chỉnh số replica giữa ReplicaSet mới với các ReplicaSet cũ. ReplicaSet mới tạo Pod mới; ReplicaSet cũ giảm dần số Pod. Controller liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn, nên rollout là một quá trình bất đồng bộ chứ không phải một lệnh thay thế tất cả Pod ngay lập tức.

Ví dụ một dịch vụ có sáu replica `v1`. Khi phát hành `v2`, quá trình có thể diễn ra như sau:

1. Deployment tạo ReplicaSet cho `v2` và khởi động một nhóm Pod mới.
2. Pod mới tải image, khởi động ứng dụng và thực hiện startup/readiness check.
3. Khi Pod đạt trạng thái đủ điều kiện phục vụ, nó được đưa vào danh sách endpoint phù hợp của Service.
4. Controller giảm một phần Pod `v1` theo giới hạn rollout.
5. Các bước tạo Pod mới, chờ sẵn sàng và giảm Pod cũ lặp lại theo từng đợt.
6. Khi hoàn tất, ReplicaSet `v2` có đủ sáu replica mong muốn và các ReplicaSet cũ được scale về 0.

```mermaid
flowchart TD
    A[Deployment nhận Pod template mới] --> B[Tạo hoặc scale ReplicaSet mới]
    B --> C[Khởi động nhóm Pod phiên bản mới]
    C --> D{Pod vượt startup và readiness?}
    D -- Chưa --> E[Giữ Pod cũ, điều tra lỗi]
    E --> D
    D -- Rồi --> F[Đưa Pod mới vào endpoint phục vụ]
    F --> G[Giảm một phần Pod phiên bản cũ]
    G --> H{Đã thay hết Pod cũ?}
    H -- Chưa --> C
    H -- Rồi --> I[Hoàn tất rollout]
```

Điểm quan trọng là Pod mới phải sẵn sàng trước khi hệ thống loại bỏ quá nhiều năng lực cũ. Nếu Pod mới không thể khởi động, không vượt qua readiness probe hoặc không được scheduler đặt lên node, rollout có thể dừng ở trạng thái một phần. Đây là hành vi bảo vệ: controller không cần tiếp tục thay instance khi điều kiện tiến triển chưa đạt.

## 2. Hai tham số quyết định kích thước mỗi đợt

Với Deployment dùng chiến lược `RollingUpdate`, hai tham số điều khiển mức song song và mức thiếu hụt năng lực là:

- `maxSurge`: số Pod tối đa được phép vượt quá số replica mong muốn trong quá trình cập nhật. Giá trị này cho phép tạo Pod mới trước khi xóa Pod cũ.
- `maxUnavailable`: số Pod tối đa có thể không khả dụng so với số replica mong muốn trong quá trình cập nhật. Giá trị này xác định mức năng lực phục vụ có thể tạm thời thiếu hụt.

Giả sử Deployment có `replicas: 6`, `maxSurge: 2` và `maxUnavailable: 1`:

| Giới hạn | Cách hiểu trong rollout | Giá trị ví dụ |
|---|---|---:|
| Replica mong muốn | Số Pod cần có khi rollout hoàn tất | 6 |
| Tổng Pod tối đa | Replica mong muốn cộng `maxSurge` | 8 |
| Số Pod khả dụng tối thiểu theo giới hạn rollout | Replica mong muốn trừ `maxUnavailable` | 5 |

Controller có thể tạo tối đa tám Pod trong giai đoạn chuyển tiếp, đồng thời phải giữ ít nhất năm Pod khả dụng theo giới hạn của Deployment. Con số này là giới hạn rollout, không phải cam kết rằng mọi request đều thành công: ứng dụng vẫn có thể trả lỗi, Pod có thể quá tải hoặc một phụ thuộc như database có thể gặp sự cố.

### 2.1. Chọn `maxSurge`

`maxSurge` càng lớn thì có thể tạo nhiều Pod mới cùng lúc, nhờ đó rút ngắn thời gian rollout. Đổi lại, cluster phải có đủ CPU, memory, IP, quota và dung lượng node cho các Pod tăng thêm. Pod mới cũng có thể làm tăng kết nối database, tải cache hoặc số request đến dịch vụ phụ thuộc.

Nếu cluster chỉ vừa đủ chỗ cho sáu Pod mà cấu hình `maxSurge: 2`, hai Pod mới có thể ở trạng thái `Pending`. Rollout sẽ chậm hoặc không tiến triển cho đến khi có tài nguyên. Cần tính cả `requests`, giới hạn node, quota namespace, khả năng autoscale và thời gian node mới sẵn sàng.

### 2.2. Chọn `maxUnavailable`

`maxUnavailable` càng lớn thì controller càng có thể giảm Pod cũ sớm hơn, giảm nhu cầu chạy thêm Pod mới nhưng cũng làm giảm năng lực phục vụ trong quá trình cập nhật. Giá trị `0` yêu cầu giữ đủ số Pod khả dụng theo replica mong muốn; khi đó cần có khả năng tạo Pod mới trước khi giảm Pod cũ, thường phải đặt `maxSurge` lớn hơn 0.

Nếu đặt `maxUnavailable` cao, dịch vụ có thể còn quá ít Pod để đáp ứng tải đỉnh dù rollout vẫn tuân thủ cấu hình. Hãy chọn giá trị dựa trên năng lực dự phòng, SLO, lưu lượng thực tế và thời gian khởi động của ứng dụng.

### 2.3. Dùng số nguyên hay phần trăm?

Kubernetes cho phép khai báo số nguyên hoặc phần trăm. Khi dùng phần trăm, `maxSurge` được làm tròn lên, còn `maxUnavailable` được làm tròn xuống. Với sáu replica, `maxSurge: 25%` tương đương tối đa hai Pod tăng thêm; `maxUnavailable: 25%` tương đương một Pod không khả dụng.

Không được đặt cả `maxSurge` và `maxUnavailable` bằng 0 vì controller sẽ không có cách tạo Pod mới hoặc giải phóng chỗ để tiến trình cập nhật đi tiếp. Hãy xem cấu hình thực tế sau khi tính làm tròn, nhất là với workload có ít replica.

## 3. Ví dụ cấu hình Kubernetes Deployment

Manifest sau minh họa một dịch vụ có sáu replica, cập nhật tối đa hai Pod vượt mức mong muốn và cho phép tối đa một Pod không khả dụng. Các probe giúp phân biệt khởi động, khả năng nhận lưu lượng và tình trạng tiến trình.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 6
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Các trường cần hiểu:

- `strategy.type: RollingUpdate` chọn cơ chế thay thế cuốn chiếu.
- `maxSurge` và `maxUnavailable` đặt giới hạn cho số Pod tăng thêm và số Pod không khả dụng.
- `minReadySeconds` yêu cầu Pod duy trì trạng thái Ready liên tục trong khoảng thời gian chỉ định trước khi được tính là Available cho tiến trình rollout.
- `progressDeadlineSeconds` đặt thời gian tối đa Deployment được phép không có tiến triển trước khi báo điều kiện `ProgressDeadlineExceeded`.
- `revisionHistoryLimit` quy định số ReplicaSet revision cũ được giữ lại để hỗ trợ xem lịch sử và rollback.
- `terminationGracePeriodSeconds` cho ứng dụng thời gian kết thúc có kiểm soát khi Pod bị dừng.
- `startupProbe`, `readinessProbe` và `livenessProbe` có mục đích khác nhau, không nên dùng thay thế lẫn nhau.

Đây là cấu hình minh họa. Đường dẫn health endpoint, số replica, tài nguyên, thời gian probe và giới hạn rollout phải được điều chỉnh theo ứng dụng. Không sao chép các con số vào production khi chưa kiểm tra thời gian khởi động và năng lực thực tế.

## 4. Health check quyết định Pod mới có được nhận lưu lượng

Rolling Update dựa vào trạng thái khả dụng của Pod để quyết định có thể tiếp tục giảm Pod cũ hay chưa. Ba loại probe thường dùng trong Kubernetes có vai trò riêng:

| Probe | Câu hỏi nó trả lời | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã khởi động xong chưa? | Kubernetes tiếp tục thử trong giới hạn cấu hình; khi vượt giới hạn, container bị khởi động lại |
| Readiness | Pod có thể nhận request tại thời điểm này không? | Pod bị loại khỏi endpoint phục vụ cho đến khi readiness thành công trở lại |
| Liveness | Tiến trình có còn hoạt động đúng hay cần khởi động lại? | Container được khởi động lại sau số lần thất bại theo cấu hình |

Readiness là tín hiệu quan trọng nhất đối với việc đưa Pod vào Service. Không nên trả trạng thái Ready chỉ vì tiến trình HTTP đã mở cổng; ứng dụng cần sẵn sàng xử lý request, nạp cấu hình và kết nối các phụ thuộc bắt buộc theo thiết kế.

Liveness probe không nên phụ thuộc quá nhạy vào một database hoặc dịch vụ ngoài. Nếu database gặp sự cố diện rộng, mọi Pod có thể bị liveness fail và restart đồng loạt, làm tình hình nghiêm trọng hơn. Hãy phân biệt khả năng tiến trình tự phục hồi với khả năng tạm thời phục vụ request.

Với ứng dụng khởi động lâu, startup probe ngăn liveness kiểm tra quá sớm. `minReadySeconds` giúp tránh coi một Pod vừa chuyển Ready trong chốc lát là đã ổn định. Tuy nhiên, các probe vẫn cần được bổ sung bằng metric và kiểm thử nghiệp vụ; một Pod có thể Ready nhưng trả lỗi ở một luồng nghiệp vụ cụ thể.

## 5. Service chuyển lưu lượng như thế nào trong lúc thay Pod?

Trong Kubernetes, Service chọn các Pod bằng label selector. EndpointSlice phản ánh những endpoint đủ điều kiện phục vụ; các thành phần mạng trong cluster cập nhật đường đi đến những endpoint đó. Khi Pod mới đạt readiness, nó có thể bắt đầu nhận request. Khi Pod cũ bị đánh dấu không còn sẵn sàng hoặc kết thúc, nó dần được rút khỏi luồng lưu lượng.

Rolling Update không mặc định chia request theo tỷ lệ phần trăm chính xác giữa `v1` và `v2`. Nếu hai phiên bản cùng là endpoint của một Service, request được phân phối theo hành vi của kube-proxy, network dataplane, kết nối và client. Tỷ lệ thực tế có thể khác tỷ lệ số Pod do keep-alive, session affinity, request dài, kết nối gộp hoặc tải không đồng đều.

Vì vậy, Rolling Update phù hợp với việc thay dần các endpoint nhưng không tự nó tạo ra Canary có trọng số. Nếu yêu cầu chỉ 5% request đi đến phiên bản mới, cần ingress controller, service mesh hoặc công cụ rollout có hỗ trợ weighted routing và quan sát tỷ lệ thực tế.

### 5.1. Kết thúc Pod cũ một cách an toàn

Khi Pod cũ bị kết thúc, ứng dụng cần ngừng nhận request mới và xử lý các request đang chạy theo chính sách graceful shutdown. Nếu ứng dụng đóng listener quá sớm, request đang xử lý có thể bị ngắt. Nếu kết thúc quá chậm, tiến trình có thể bị buộc dừng khi hết thời gian grace period.

Các điểm cần phối hợp:

1. Readiness chuyển sang trạng thái không nhận lưu lượng khi Pod bắt đầu shutdown.
2. Endpoint và bộ định tuyến có thời gian cập nhật để ngừng gửi request mới.
3. Ứng dụng ngừng nhận kết nối mới, hoàn tất hoặc hủy có kiểm soát các request đang chạy.
4. Worker dừng nhận job mới và xử lý hoặc đưa job đang làm về trạng thái an toàn.
5. Tiến trình thoát trước khi hết `terminationGracePeriodSeconds`; nếu không, container có thể bị kill.

`preStop` hook có thể hỗ trợ trình tự shutdown nhưng thời gian hook cũng nằm trong thời gian kết thúc Pod. Cần thử nghiệm với request dài, WebSocket, gRPC stream, tác vụ nền và connection pool thay vì chỉ kiểm tra request HTTP ngắn.

## 6. Theo dõi tiến trình và phát hiện rollout bị kẹt

Trong khi rollout, cần quan sát đồng thời trạng thái Kubernetes và chất lượng dịch vụ. Các lệnh thường dùng:

```bash
# Theo dõi tiến trình rollout
kubectl rollout status deployment/checkout

# Xem số replica của Deployment và ReplicaSet
kubectl get deployment,replicaset -l app=checkout

# Theo dõi Pod và trạng thái Ready
kubectl get pods -l app=checkout -w

# Xem sự kiện và nguyên nhân Pod chưa sẵn sàng
kubectl describe deployment checkout
kubectl describe pod <pod-name>

# Xem lịch sử các revision
kubectl rollout history deployment/checkout
```

Dashboard nên tách metric theo phiên bản hoặc ReplicaSet để nhóm có thể so sánh:

- Số replica mong muốn, số replica updated, ready, available và unavailable.
- Số Pod mới tạo, Pod cũ còn lại, Pod Pending, CrashLoopBackOff và restart count.
- Tỷ lệ request thành công/lỗi, độ trễ p50/p95/p99 và throughput theo phiên bản.
- CPU, memory, throttling, network, số kết nối database, thời gian truy vấn và queue lag.
- Chỉ số nghiệp vụ như thanh toán thành công, tạo đơn, đăng nhập hoặc xử lý job.

`ProgressDeadlineExceeded` cho biết Deployment không đạt tiến triển trong khoảng `progressDeadlineSeconds`. Trạng thái này giúp phát hiện rollout bị kẹt nhưng không tự động rollback Deployment. Nhóm cần đọc sự kiện và log để xác định nguyên nhân, sau đó quyết định tiếp tục, sửa lỗi hoặc rollback theo runbook.

Một số nguyên nhân phổ biến:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod mới `Pending` | Thiếu CPU/memory, quota, IP hoặc node; node affinity/taint không phù hợp | `kubectl describe pod`, events, quota và năng lực node |
| `ImagePullBackOff` | Sai image tag, registry không truy cập được hoặc thiếu quyền kéo image | Image reference, secret registry và log sự kiện |
| `CrashLoopBackOff` | Lỗi cấu hình, secret, startup hoặc ứng dụng crash | Container logs, config map, secret và exit code |
| Pod `Running` nhưng chưa `Ready` | Readiness endpoint lỗi, phụ thuộc chưa sẵn sàng hoặc probe cấu hình sai | Probe events, log ứng dụng và health endpoint |
| Rollout không giảm Pod cũ | Pod mới chưa Available, giới hạn rollout hoặc tài nguyên không đủ | ReplicaSet counts, `maxSurge`, `maxUnavailable`, `minReadySeconds` |
| Request lỗi khi Pod cũ kết thúc | Graceful shutdown hoặc connection draining chưa đúng | Log termination, thời gian request, hook và grace period |

## 7. Tài nguyên và giới hạn vận hành

Rolling Update thường cần ít tài nguyên bổ sung hơn Blue-Green vì chỉ duy trì một phần instance mới trong lúc thay thế. Tuy nhiên, dung lượng đỉnh không chỉ bằng số replica mong muốn. Cần tính phần surge và các tài nguyên dùng chung.

Ví dụ, sáu Pod có `maxSurge: 2` có thể tạm thời cần tài nguyên cho tám Pod. Nếu mỗi Pod có CPU request 250m và memory request 256Mi, phần hai Pod surge cần thêm tối thiểu 500m CPU request và 512Mi memory request, chưa tính overhead hệ thống và tải thực tế. Nếu node không còn chỗ, Pod mới không được schedule và rollout sẽ chậm.

Ngoài CPU và memory, hãy kiểm tra:

- Số IP Pod còn trống trong dải mạng hoặc giới hạn CNI.
- Namespace quota, giới hạn số Pod và giới hạn tài nguyên của cluster.
- Kết nối tối đa đến database, cache, message broker và API phụ thuộc.
- Autoscaler có đủ thời gian bổ sung node trước khi rollout chạm deadline không.
- Tải tăng đột biến khi phiên bản mới khởi động, warm cache hoặc chạy migration.
- Năng lực phục vụ khi một số Pod cũ đã dừng nhưng Pod mới chưa ổn định.

PodDisruptionBudget (PDB) có thể bảo vệ số Pod khả dụng trong các hoạt động eviction tự nguyện như drain node. PDB không thay thế `maxUnavailable` của Deployment và không phải cơ chế đặt giới hạn cho chính quá trình rollout của Deployment; hãy cấu hình cả hai theo đúng mục đích.

## 8. Tương thích dữ liệu trong thời gian `v1` và `v2` cùng chạy

Trong Rolling Update, Pod cũ và mới thường truy cập cùng database, cache, queue hoặc API. Do đó, phiên bản mới phải tương thích với phiên bản cũ trong toàn bộ khoảng chuyển tiếp. Nếu `v2` xóa cột mà `v1` còn đọc, đổi định dạng message hoặc ghi dữ liệu mà `v1` không hiểu, rollout có thể gây lỗi ngay cả khi tất cả Pod mới vượt qua readiness.

Một cách triển khai migration thường dùng mẫu **Expand-Migrate-Contract**:

1. **Expand:** thêm cột hoặc bảng theo hướng tương thích, giữ nguyên cấu trúc cũ.
2. **Deploy:** phát hành mã có thể đọc dữ liệu cũ và mới; nếu cần, ghi đồng bộ theo quy tắc đã kiểm thử.
3. **Migrate:** chuyển dữ liệu theo lô và xác minh tính toàn vẹn.
4. **Complete rollout:** chờ tất cả Pod, worker và consumer cũ được thay thế.
5. **Contract:** trong một lần phát hành sau, mới loại bỏ cấu trúc cũ khi không còn client phụ thuộc.

Rollback image không tự hoàn tác migration hoặc dữ liệu mà `v2` đã ghi. Trước khi triển khai, phải kiểm tra `v1` có đọc được dữ liệu mới hay không và cách phục hồi dữ liệu nếu migration thất bại. Với message queue, cần kiểm tra producer và consumer khác phiên bản có cùng hiểu schema message hay không; với worker, tránh chạy hai phiên bản cùng xử lý một tác vụ không idempotent.

## 9. Dừng, tiếp tục và rollback

Nếu rollout gặp lỗi, trước tiên xác định phạm vi ảnh hưởng và dừng việc tăng thêm Pod mới khi cần. Tùy nguyên nhân, có thể sửa cấu hình rồi tiếp tục hoặc đưa Deployment về revision trước.

```bash
# Tạm dừng tiến trình rollout
kubectl rollout pause deployment/checkout

# Tiếp tục sau khi đã xác minh điều kiện
kubectl rollout resume deployment/checkout

# Rollback về revision trước
kubectl rollout undo deployment/checkout

# Hoặc chọn revision cụ thể sau khi xem rollout history
kubectl rollout undo deployment/checkout --to-revision=3
```

Chỉ dùng revision còn được lưu trong lịch sử. `revisionHistoryLimit` quá thấp có thể khiến revision cần thiết không còn sẵn để rollback. Sau rollback, tiếp tục theo dõi trạng thái Pod, endpoint và metric; không coi lệnh trả về thành công là bằng chứng dịch vụ đã phục hồi.

Các câu hỏi cần trả lời trước khi rollback:

- Phiên bản trước có còn tương thích với schema và dữ liệu hiện tại không?
- Có migration nào đã thay đổi dữ liệu theo cách không thể đảo ngược không?
- Phiên bản trước còn image, secret, config và tài nguyên phụ thuộc cần thiết không?
- Tất cả Pod mới đã dừng nhận lưu lượng chưa? Request đang chạy có được kết thúc an toàn không?
- Ai xác nhận tỷ lệ lỗi, độ trễ và chỉ số nghiệp vụ đã trở lại mức chấp nhận được?

Rollback khôi phục phiên bản workload theo revision; nó không khôi phục tự động database, message đã phát, file đã ghi hoặc side effect ở hệ thống bên ngoài. Những phần đó cần kế hoạch phục hồi riêng.

## 10. Áp dụng nguyên tắc Rolling Update trên cloud

Với nhóm VM hoặc instance trong cloud, khái niệm tương tự là thay thế máy theo từng batch. Một nhóm máy mới được tạo, đưa qua health check, đăng ký vào load balancer rồi mới deregister và kết thúc một nhóm máy cũ. Tên tham số khác nhau tùy nền tảng, nhưng các câu hỏi vận hành tương tự Kubernetes:

- Có bao nhiêu instance mới được tạo vượt quá số lượng mong muốn?
- Có thể giảm tối đa bao nhiêu instance cũ trong một batch?
- Hệ thống yêu cầu tối thiểu bao nhiêu instance khỏe trước khi sang batch tiếp theo?
- Load balancer mất bao lâu để cập nhật target và drain kết nối đang mở?
- Nếu batch mới không khỏe, có tự dừng rollout hay cần người vận hành quyết định?
- Có thể giữ image hoặc launch template trước đó để rollback không?

Health check của cloud cần kiểm tra khả năng phục vụ thật. Một VM báo trạng thái `running` chưa chắc ứng dụng đã sẵn sàng nhận traffic. Nên dùng health check ở tầng ứng dụng hoặc load balancer, thời gian deregistration/draining phù hợp và giám sát riêng từng nhóm instance. Trước khi xóa instance cũ, cần chắc chắn batch mới đáp ứng năng lực và không có lỗi tăng bất thường.

## 11. Thực hành: theo dõi một lần Rolling Update

Giả sử dịch vụ `checkout` có sáu replica `v1`. Nhóm chuẩn bị phát hành `v2` với manifest đã đặt `maxSurge: 2`, `maxUnavailable: 1`.

**Bước 1 — Kiểm tra trước rollout.** Xác nhận Deployment đang có sáu Pod Available, image `v1` ổn định, dashboard có baseline và cluster đủ tài nguyên cho tối đa hai Pod surge. Kiểm tra `v2` tương thích với schema hiện tại.

**Bước 2 — Bắt đầu cập nhật.** Cập nhật image hoặc áp dụng manifest mới:

```bash
kubectl set image deployment/checkout checkout=registry.example.com/checkout:v2
```

**Bước 3 — Quan sát batch.** Mở các lệnh theo dõi ở các terminal riêng:

```bash
kubectl rollout status deployment/checkout
kubectl get deployment,replicaset -l app=checkout -w
kubectl get pods -l app=checkout -w
```

Quan sát Pod `v2` được tạo, vượt readiness, trở thành Available rồi Pod `v1` giảm dần. Kiểm tra Service vẫn có đủ endpoint và metric không vượt ngưỡng.

**Bước 4 — Xử lý khi rollout dừng.** Nếu Pod mới Pending do thiếu tài nguyên, kiểm tra node và quota trước khi tăng surge. Nếu readiness thất bại, kiểm tra log và health endpoint. Nếu tỷ lệ lỗi tăng, dừng tiến trình, báo người điều phối và thực hiện rollback theo runbook đã được duyệt.

**Bước 5 — Xác nhận hoàn tất.** Khi rollout báo hoàn tất, xác minh sáu replica mới Available, ReplicaSet cũ đã giảm về 0, không còn endpoint cũ ngoài dự kiến và các chỉ số ứng dụng ổn định. Kiểm tra cả luồng nghiệp vụ và dữ liệu đã được ghi bởi `v2`.

## 12. Checklist thiết kế Rolling Update

- [ ] Đã xác định số replica mong muốn và năng lực tối thiểu cần duy trì.
- [ ] `maxSurge` phù hợp với CPU, memory, IP, quota và dung lượng node.
- [ ] `maxUnavailable` phù hợp với SLO và tải đỉnh của dịch vụ.
- [ ] Readiness, startup và liveness probe được thiết kế đúng mục đích.
- [ ] `minReadySeconds` và `progressDeadlineSeconds` phù hợp với thời gian khởi động, warm-up và rollout.
- [ ] Ứng dụng xử lý graceful shutdown, request dài và worker đang chạy.
- [ ] Service/Load Balancer cập nhật endpoint và drain kết nối đúng cách.
- [ ] `v1` và `v2` tương thích với database, API, cache, message và dữ liệu dùng chung.
- [ ] Dashboard theo dõi được metric theo phiên bản, replica và chỉ số nghiệp vụ.
- [ ] Có runbook dừng, tiếp tục và rollback; revision trước còn khả dụng.
- [ ] Đã diễn tập rollback trên dữ liệu có thay đổi từ phiên bản mới.

Rolling Update phát huy hiệu quả khi mỗi batch mới chỉ được đưa vào phục vụ sau khi đạt điều kiện sức khỏe, đồng thời hệ thống vẫn giữ đủ năng lực cho tải thực tế. Chất lượng triển khai phụ thuộc vào việc phối hợp đúng giữa controller, tài nguyên, định tuyến, graceful shutdown, tương thích dữ liệu và quyết định vận hành ở từng checkpoint.
