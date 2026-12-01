# Đánh giá thời gian hoàn thành và độ phức tạp khi quay lui nhiều lô

> **Chương:** Triển khai cuốn chiếu  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi:** đánh giá thời gian rollout theo từng lô, ảnh hưởng của `maxSurge` và `maxUnavailable`, quan sát giữa các lô và độ phức tạp khi rollback một phần hoặc toàn bộ nhiều lô trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả cách Rolling Update thay thế Pod theo từng lô và vì sao số lô ảnh hưởng tới thời gian hoàn thành.
2. Ước tính thời gian rollout từ số replica, quy mô lô, thời gian scheduling, image pull, startup, readiness, warm-up và drain.
3. Giải thích tác động của `maxSurge`, `maxUnavailable`, `minReadySeconds` và `progressDeadlineSeconds` tới tiến độ và capacity.
4. Phân biệt rollout tự động của Kubernetes Deployment với quy trình progressive delivery có cổng kiểm tra sau từng lô.
5. Phân tích trạng thái khi phát hiện lỗi ở lô đầu, giữa rollout hoặc sau khi toàn bộ Pod đã cập nhật.
6. Xây dựng phương án rollback nhiều lô, giữ tương thích dữ liệu và xác minh dịch vụ sau khi quay lui.

## 2. Rolling Update theo từng lô hoạt động như thế nào?

**Rolling Update** thay thế các instance cũ bằng instance mới theo từng phần. Trong Kubernetes Deployment, controller tạo ReplicaSet mới, tăng số Pod mới, chờ chúng đạt điều kiện sẵn sàng rồi giảm dần ReplicaSet cũ. Quá trình lặp lại cho tới khi số replica mới đạt trạng thái mong muốn và nhóm cũ được thu hồi.

Ví dụ dịch vụ có 12 Pod v1. Với cấu hình cho phép thêm tối đa 3 Pod mới và không cho phép số Pod available giảm dưới mục tiêu, controller có thể tạo v2 theo các đợt nhỏ. Sau khi nhóm Pod mới sẵn sàng, Pod cũ được giảm bớt để nhường capacity cho đợt tiếp theo.

```text
Ban đầu:       v1 v1 v1 v1 v1 v1 v1 v1 v1 v1 v1 v1

Lô 1:          v1 v1 v1 v1 v1 v1 v1 v1 v1 | v2 v2 v2
               kiểm tra 3 Pod mới

Lô 2:          v1 v1 v1 v1 v1 v1 | v2 v2 v2 v2 v2 v2
               kiểm tra thêm 3 Pod mới

Lô 3:          v1 v1 v1 | v2 v2 v2 v2 v2 v2 v2 v2 v2

Lô 4:          v2 v2 v2 v2 v2 v2 v2 v2 v2 v2 v2 v2
               rollout hoàn tất
```

Sơ đồ trên là cách hình dung theo lô để lập kế hoạch. Kubernetes Deployment controller có thể tăng/giảm ReplicaSet theo trạng thái thực tế và các ràng buộc; nó không nhất thiết thực hiện đúng từng nhóm cố định như một pipeline thủ công.

### Ba trạng thái cần theo dõi

- **Desired:** số replica và Pod template mà người vận hành khai báo.
- **Updated:** số Pod đang dùng template mới.
- **Available:** số Pod đã sẵn sàng và thỏa điều kiện availability, gồm cả `minReadySeconds` nếu cấu hình.

Không được coi số Pod Updated bằng số Pod Available. Một Pod có thể đã được tạo từ image mới nhưng chưa Ready, hoặc vừa Ready nhưng chưa ổn định đủ thời gian để được tính Available.

## 3. Các tham số quyết định nhịp rollout

Kubernetes Deployment hỗ trợ hai kiểu chiến lược: `Recreate` và `RollingUpdate`. Với Rolling Update, hai tham số quan trọng nhất là `maxSurge` và `maxUnavailable`.

### 3.1. maxSurge — số Pod được phép tăng thêm

`maxSurge` là số Pod bổ sung tối đa được phép tồn tại vượt quá số replica mong muốn trong quá trình rollout.

Ví dụ `replicas: 12` và `maxSurge: 3` cho phép tổng số Pod của Deployment lên tới khoảng 15 trong quá trình cập nhật. Giá trị này có thể khai báo bằng số nguyên hoặc phần trăm. Khi dùng phần trăm, Kubernetes làm tròn lên.

Surge lớn hơn có thể giúp tạo Pod mới nhanh hơn vì không cần giảm Pod cũ trước. Đổi lại, cần thêm CPU, memory, IP, chỗ đặt Pod và capacity của dependency dùng chung.

### 3.2. maxUnavailable — số Pod tối đa được phép không available

`maxUnavailable` là số Pod tối đa được phép không available so với số replica mong muốn trong quá trình rollout. Giá trị phần trăm được làm tròn xuống.

Ví dụ `replicas: 12` và `maxUnavailable: 2` cho phép số Pod available giảm thấp hơn mục tiêu tối đa 2 Pod theo chính sách rollout. Điều này giảm nhu cầu surge nhưng làm giảm capacity phục vụ trong lúc thay thế.

Kubernetes không cho phép cả `maxSurge` và `maxUnavailable` cùng bằng 0. Phải có ít nhất một cách tạo tiến triển: thêm Pod mới hoặc cho phép giảm một phần Pod available.

### 3.3. Cách làm tròn phần trăm

Với `replicas: 10`, cấu hình `25%` có kết quả:

- `maxSurge: 25%` → làm tròn lên thành 3 Pod.
- `maxUnavailable: 25%` → làm tròn xuống thành 2 Pod.

Vì vậy không nên tính headroom bằng cách lấy phần trăm rồi làm tròn tùy ý. Cần tính theo quy tắc của Kubernetes và số replica thực tế.

### 3.4. Các tham số hỗ trợ tiến độ và quan sát

| Tham số | Tác dụng | Ảnh hưởng |
|---|---|---|
| `minReadySeconds` | Thời gian Pod mới phải ở trạng thái Ready liên tục trước khi được tính Available | Tăng độ tin cậy nhưng kéo dài mỗi đợt |
| `progressDeadlineSeconds` | Thời hạn Deployment chờ rollout có tiến triển | Hữu ích để phát hiện rollout bị kẹt; không tự rollback |
| `revisionHistoryLimit` | Số ReplicaSet revision cũ được giữ | Ảnh hưởng khả năng xem lịch sử và rollback về revision |
| `startupProbe` | Cho ứng dụng thời gian khởi động | Tránh restart quá sớm khi startup dài |
| `readinessProbe` | Quyết định Pod có nhận request mới không | Quyết định thời điểm Pod mới có thể tham gia Service |
| `livenessProbe` | Phát hiện tiến trình bị kẹt cần restart | Cấu hình sai có thể làm Pod restart liên tục |

Readiness phải thể hiện khả năng phục vụ thật. Nếu probe chỉ kiểm tra tiến trình có mở port mà không đợi cache hoặc dependency quan trọng, Pod có thể nhận traffic quá sớm. Nếu readiness phụ thuộc quá chặt vào một downstream chập chờn, toàn bộ Pod có thể bị loại khỏi Service cùng lúc.

### 3.5. PDB không thay thế maxUnavailable

**PodDisruptionBudget (PDB)** giới hạn số Pod bị gián đoạn do các thao tác voluntary disruption như eviction. Deployment Rolling Update dùng `maxUnavailable` trong chiến lược của chính Deployment để điều khiển tiến trình thay Pod. Không nên coi PDB là tham số thay thế cho `maxUnavailable` hoặc giả định PDB tự tạo cổng kiểm tra sau từng lô.

## 4. Ước tính thời gian hoàn thành rollout

Thời gian rollout không chỉ là thời gian chạy lệnh `kubectl apply`. Một Pod mới cần được scheduler đặt vào node, tải image, khởi động container, hoàn thành startup, đạt readiness và có thể cần warm-up trước khi nhận tải ổn định.

### 4.1. Các thành phần thời gian

Có thể chia tổng thời gian thành:

```text
T_total ≈ T_preflight
        + T_rollout
        + T_observation
        + T_final_validation
        + T_cleanup
```

Trong đó:

- `T_preflight`: kiểm tra manifest, quota, image, capacity, migration và dependency.
- `T_rollout`: thời gian thay thế các Pod theo nhịp surge/unavailable.
- `T_observation`: thời gian quan sát metric sau từng lô hoặc từng mức traffic.
- `T_final_validation`: smoke test, kiểm tra nghiệp vụ và xác nhận SLO.
- `T_cleanup`: thu hồi tài nguyên cũ, hoàn tất change record và đóng cửa sổ phát hành.

Một ước lượng cho từng lô:

```text
T_wave ≈ T_schedule
       + T_image_pull
       + T_startup
       + T_readiness
       + T_minReady
       + T_drain
```

Các thành phần có thể chồng lấp: image pull diễn ra song song trên nhiều node, Pod cũ drain trong khi Pod mới warm-up, controller điều chỉnh ReplicaSet liên tục. Vì vậy công thức này dùng để dự toán bảo thủ; cần đo thời gian thực tế từ rollout trước.

### 4.2. Ước tính số lô

Với quy trình lô có cổng kiểm tra thủ công hoặc progressive delivery, nếu thay `N` replica theo lô mục tiêu `B`:

```text
Number of waves ≈ ceil(N / B)
```

Đây là phép tính lập kế hoạch cho các lô được định nghĩa rõ. Nó **không phải** công thức chính xác cho mọi lần reconcile của Kubernetes Deployment, vì controller dùng số Pod available, surge, unavailable và trạng thái ReplicaSet để điều chỉnh liên tục.

Với Deployment tự động, có thể dùng số Pod surge tối đa làm quy mô đợt tham khảo khi `maxUnavailable: 0`, nhưng cần kiểm tra trạng thái thực tế thay vì giả định controller luôn tạo đúng một batch có kích thước cố định.

### 4.3. Ví dụ tính thời gian

Giả sử:

- 12 replica.
- Mỗi lô kế hoạch gồm 3 Pod mới.
- Có 4 lô để thay toàn bộ 12 Pod.
- Mỗi lô mất trung bình 75 giây để tạo Pod, chờ readiness và ổn định.
- Mỗi lô có 60 giây quan sát metric trước khi cho phép tiếp tục.
- Preflight 2 phút, final validation 2 phút, cleanup 1 phút.

Ước tính:

```text
T_rollout_and_gates = 4 × (75s + 60s) = 540s = 9 phút

T_total = 2 phút + 9 phút + 2 phút + 1 phút
        = 14 phút
```

Con số này là dự toán minh họa cho quy trình có bốn cổng lô tuần tự. Nếu Deployment tự động chạy không có cổng quan sát sau từng lô, không cộng 60 giây cho từng đợt. Ngược lại, nếu mỗi lô phải chờ approval, tải image chậm hoặc startup kéo dài, tổng thời gian có thể lớn hơn.

### 4.4. Vì sao số lô tăng làm tổng thời gian tăng?

Khi giảm quy mô lô, mỗi đợt có thể ít rủi ro hơn và dễ quan sát hơn, nhưng số lần phải chờ readiness, phân tích metric và phê duyệt tăng lên.

Ví dụ cùng 12 Pod:

| Quy mô lô kế hoạch | Số lô | Thời gian thay Pod nếu mỗi lô 75 giây | Thời gian quan sát nếu mỗi lô 60 giây |
|---:|---:|---:|---:|
| 2 Pod | 6 | 7,5 phút | 6 phút |
| 3 Pod | 4 | 5 phút | 4 phút |
| 4 Pod | 3 | 3,75 phút | 3 phút |
| 6 Pod | 2 | 2,5 phút | 2 phút |
| 12 Pod | 1 | 1,25 phút | 1 phút |

Bảng chỉ so sánh phép tính theo lô tuần tự. Lô lớn có thể làm tăng tải khởi động đồng thời, áp lực database, image registry và downstream. Thời gian từng lô cũng có thể dài hơn khi nhiều Pod cùng scheduling hoặc warm-up.

## 5. Ví dụ cấu hình Rolling Update trên Kubernetes

Manifest sau minh họa dịch vụ `checkout-api` có 12 replica, thêm tối đa 3 Pod trong rollout và không cho phép số Pod available giảm dưới mục tiêu do Deployment đặt ra.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 12
  revisionHistoryLimit: 5
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 3
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

Với cấu hình này:

- Khi rollout, controller có thể tạo thêm tối đa 3 Pod vượt quá 12 replica mong muốn.
- `maxUnavailable: 0` yêu cầu duy trì số Pod available theo mục tiêu của Deployment trong tiến trình cập nhật; do đó cần đủ capacity cho surge.
- `minReadySeconds: 20` yêu cầu Pod mới Ready liên tục 20 giây trước khi được tính Available.
- `progressDeadlineSeconds: 600` giúp phát hiện rollout không tiến triển trong 10 phút; không tự rollback.
- `revisionHistoryLimit: 5` giữ một số ReplicaSet cũ để xem lịch sử và rollback theo revision.

Ví dụ dùng tag `v2` để dễ đọc. Production nên ưu tiên image digest bất biến và manifest được quản lý trong Git/Helm.

### Theo dõi tiến độ

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/checkout-api --timeout=10m
kubectl get deployment checkout-api -o wide
kubectl get replicasets -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl get events --sort-by=.lastTimestamp
```

Có thể xem lịch sử:

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=<revision>
```

Đừng chỉ nhìn dòng `successfully rolled out`. Kiểm tra thêm số Pod Ready, lỗi HTTP, latency, restart, saturation và chỉ số nghiệp vụ theo phiên bản.

## 6. Tự động rollout và rollout có cổng kiểm tra từng lô

Kubernetes Deployment RollingUpdate tự điều chỉnh ReplicaSet theo `maxSurge` và `maxUnavailable`. Cơ chế này bảo đảm tiến trình thay Pod theo trạng thái availability, nhưng **không tự chạy phân tích metric nghiệp vụ hoặc chờ người vận hành phê duyệt sau mỗi batch**.

Nếu cần dừng sau từng lô để so sánh error rate, latency hoặc conversion, phải bổ sung cơ chế progressive delivery:

- Pipeline chia rollout thành các bước và chờ điều kiện/approval.
- Argo Rollouts hoặc Flagger hỗ trợ progressive delivery và analysis/gate theo cấu hình.
- Gateway, Ingress hoặc service mesh điều khiển traffic theo trọng số khi cần canary.
- Monitoring/alerting cung cấp metric phân biệt stable và canary.

`kubectl rollout pause` có thể tạm dừng tiến trình Deployment để người vận hành xem xét. Nó không tự tạo ra batch gate, không phân tích metric và không quyết định khi nào an toàn để tiếp tục. Muốn triển khai theo từng lô có phê duyệt, cần định nghĩa rõ ai hoặc controller nào mở cổng tiếp theo.

## 7. Quan sát chất lượng sau mỗi lô

Mỗi batch là một cơ hội xác minh thay đổi dưới tải. Các tín hiệu nên so sánh giữa Pod/version mới và nhóm cũ:

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| Availability | Pod Ready, endpoint count, HTTP 5xx, timeout | Có mất năng lực phục vụ không? |
| Latency | p95/p99, thời gian xử lý dependency | Phiên bản mới có chậm hơn baseline không? |
| Capacity | CPU, memory, throttling, restart, queue depth | Lô mới có gây áp lực tài nguyên không? |
| Database | connection pool, query latency, lock, replication lag | Có tăng tải hoặc lỗi schema không? |
| Business | đơn hàng thành công, thanh toán lỗi, giao dịch trùng | Hành vi nghiệp vụ có đúng không? |
| Dependency | error rate downstream, retry, circuit breaker | Thay đổi có làm quá tải hệ thống phụ thuộc không? |

Cần có ngưỡng dừng định trước. Ví dụ minh họa: không mở lô kế tiếp nếu tỷ lệ 5xx của version mới vượt baseline quá ngưỡng thống nhất, p95 latency vi phạm SLO hoặc phát hiện giao dịch tính tiền sai. Không dùng một con số cố định cho mọi hệ thống; ngưỡng phải dựa trên SLO, traffic, độ nghiêm trọng và đủ số mẫu.

### Ví dụ cổng kiểm tra

```text
Sau mỗi lô:
  1. Đợi Pod mới Ready và đủ minReadySeconds.
  2. Chạy smoke test.
  3. Thu metric trong cửa sổ quan sát.
  4. So sánh version mới với baseline.
  5. Nếu PASS: cho phép lô kế tiếp.
  6. Nếu FAIL: dừng rollout, giữ bằng chứng và đánh giá rollback.
```

Nếu traffic thấp, cửa sổ 1 phút có thể không đủ mẫu. Có thể cần thời gian dài hơn hoặc synthetic test. Nếu lỗi chỉ xuất hiện theo tenant/khu vực, metric tổng thể có thể che khuất vấn đề.

## 8. Vì sao rollback nhiều lô phức tạp hơn một lần thay thế?

Khi rollout đã thay một phần Pod, hệ thống ở trạng thái **mixed-version**: một số Pod chạy v1, số khác chạy v2. Khi lỗi được phát hiện, cần trả lời:

- Bao nhiêu Pod đã cập nhật?
- Request và job nào đã được xử lý bởi v2?
- v2 đã ghi dữ liệu hoặc phát event mới chưa?
- v1 có còn tương thích với schema và message hiện tại không?
- Có đủ capacity để khởi chạy lại v1 khi v2 vẫn đang chiếm tài nguyên không?
- Traffic có sticky session, connection lâu dài hoặc cache theo phiên bản không?

Rollback không xóa những gì v2 đã làm. Nó thay đổi trạng thái mong muốn của ứng dụng để tạo lại Pod cũ và giảm Pod mới theo một rollout ngược. Các request đã hoàn thành, message đã phát, email đã gửi hoặc giao dịch đã ghi vẫn tồn tại.

### 8.1. Trạng thái rollback theo thời điểm phát hiện

| Thời điểm phát hiện | Trạng thái hệ thống | Việc cần đánh giá |
|---|---|---|
| Trước khi Pod mới Ready | Phần lớn hoặc toàn bộ Pod cũ còn chạy | Lỗi startup, image/config; dừng rollout và sửa hoặc rollback template |
| Sau lô đầu | v1/v2 cùng tồn tại | Số Pod mỗi phiên bản, traffic đã nhận, side effect và khả năng quay lại |
| Sau khoảng một nửa rollout | Nhiều request đã vào v2, một phần v1 còn chạy | Tương thích schema/event, capacity để scale v1 và phạm vi dữ liệu cần đối soát |
| Sau khi toàn bộ Pod thành v2 | Không còn Pod v1 đang phục vụ, nhưng ReplicaSet cũ có thể còn | Khôi phục v1 cần tạo Pod lại; xác minh revision, config, DB và headroom |
| Sau khi đã xóa cấu trúc dữ liệu cũ | Code v1 có thể không đọc được trạng thái hiện tại | Forward-fix, restore hoặc compensation; không rollback image một cách mù quáng |

### 8.2. Độ phức tạp tăng theo số thay đổi đã đi vào hệ thống

Có thể đánh giá rollback theo bốn chiều:

1. **Phạm vi phiên bản:** tỷ lệ Pod đã cập nhật và số phiên bản đang cùng chạy.
2. **Phạm vi dữ liệu:** số record, event, cache key hoặc job đã được v2 tạo/sửa.
3. **Phạm vi phụ thuộc:** service nào đã nhận API/message mới và có thể chưa tương thích với v1.
4. **Năng lực phục hồi:** capacity, image/config cũ, revision history và thời gian cần để đưa v1 trở lại.

Số lô không tự nó quyết định rollback khó hay dễ. Rollout 10 lô chỉ thay code stateless, schema tương thích có thể rollback khá đơn giản. Rollout một lô đã thực hiện migration phá hủy dữ liệu có thể rất khó quay lui.

## 9. Thực hiện rollback một rollout nhiều lô

### 9.1. Dừng việc tăng thêm phiên bản mới

Nếu phát hiện bất thường, dừng pipeline hoặc progressive delivery controller để không mở lô tiếp theo. Thu thập:

- Deployment, ReplicaSet, Pod và revision hiện tại.
- Số Pod updated/available/ready theo từng version.
- Error rate, latency và metric nghiệp vụ.
- Image digest, ConfigMap/Secret version và thay đổi gần nhất.
- Migration, queue/event và side effect đã thực hiện.

Với Kubernetes Deployment có thể tạm pause để điều tra:

```bash
kubectl rollout pause deployment/checkout-api
kubectl get deployment checkout-api -o yaml
kubectl get rs -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
```

Pause ngăn controller tiếp tục tiến triển rollout trong lúc điều tra; nó không đưa traffic về phiên bản cũ và không tự khôi phục dịch vụ. Khi đã quyết định rollback, phải áp dụng quy trình rollback tương ứng. Deployment đang pause cần được resume trước khi dùng lệnh rollback revision; tránh để pipeline khác đồng thời thay Pod template.

### 9.2. Xác nhận revision và tính tương thích

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=<known-good-revision>
```

Xác nhận revision đích dùng đúng image digest và cấu hình đã biết tốt. Kiểm tra schema hiện tại, event trong queue, cache serialization và dependency. Nếu v2 đã ghi dữ liệu v1 không đọc được, khôi phục tương thích dữ liệu trước hoặc chọn forward-fix.

### 9.3. Quay lại revision trước

Khi xác nhận có thể quay lại, thực hiện qua nguồn quản lý triển khai chính thức. Với Deployment được quản lý trực tiếp:

```bash
kubectl rollout undo deployment/checkout-api --to-revision=<known-good-revision>
kubectl rollout status deployment/checkout-api --timeout=10m
kubectl get rs -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
```

Lệnh undo thay Pod template của Deployment về revision đã chọn. Vì chiến lược vẫn là RollingUpdate, việc đưa v1 trở lại cũng là một rollout: controller tăng Pod v1 và giảm Pod v2 theo `maxSurge`/`maxUnavailable` hiện tại. Đây không phải thao tác đổi toàn bộ Pod ngay lập tức.

Nếu Deployment được quản lý bằng GitOps hoặc Helm, rollback/revert qua nguồn trạng thái chuẩn. Nếu sửa trực tiếp bằng kubectl, reconciler có thể ghi lại trạng thái đang được khai báo trong Git.

### 9.4. Đảm bảo đủ capacity cho rollout ngược

Một lỗi thường gặp là chỉ tính capacity khi triển khai v2, không tính capacity khi khôi phục v1.

Ví dụ v2 đang chiếm toàn bộ 12 Pod mong muốn. Nếu rollback với `maxSurge: 3` và `maxUnavailable: 0`, controller cần có chỗ để tạo Pod v1 mới trước khi giảm Pod v2 tương ứng. Nếu node đã hết capacity hoặc quota bị chạm, Pod v1 có thể Pending và rollback bị kéo dài.

Trước phát hành, phải tính headroom cho cả hai hướng:

- Peak khi scale từ v1 sang v2.
- Peak khi scale ngược từ v2 sang v1.
- Capacity tối thiểu phục vụ traffic trong suốt quá trình.
- Khả năng cấp node và thời gian image pull khi rollback.
- Tải lên DB/downstream khi các Pod cũ mới khởi động lại cùng lúc.

Không giảm surge/unavailable trong lúc sự cố mà không đánh giá tác động. Cho phép nhiều Pod unavailable có thể giúp rollback tiến triển trong cluster thiếu capacity, nhưng sẽ làm giảm năng lực phục vụ và có thể vi phạm SLO.

### Đưa RTO và RPO vào kế hoạch rollback

- **RTO (Recovery Time Objective)** là thời gian mục tiêu để đưa dịch vụ trở lại mức phục vụ chấp nhận được. Với rollback nhiều lô, cần tính từ lúc phát hiện lỗi qua quyết định dừng, hủy pipeline, khởi chạy lại Pod cũ, chờ readiness, xác minh endpoint và smoke test. Không chỉ tính thời gian controller đổi ReplicaSet.
- **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận. Quay lại image cũ không xóa các giao dịch hoặc event mà v2 đã ghi. Nếu dữ liệu sau thời điểm triển khai không thể đọc bởi v1, cần forward-fix, chuyển đổi dữ liệu hoặc quy trình compensation/restore đã được đánh giá trước.

Ví dụ, mục tiêu RTO 10 phút có thể bị vượt nếu rollout ngược cần bốn lô, mỗi lô mất 90 giây để Pod cũ Ready, chưa kể thời gian điều tra và smoke test. Nếu v2 đã ghi dữ liệu không tương thích trong 3 phút trước khi phát hiện, RPO không thể được xem là đạt chỉ vì code đã quay về v1; phải xác định chính xác dữ liệu nào cần đối soát hoặc phục hồi.

### 9.5. Theo dõi rollout ngược và xác minh

Theo dõi số Pod theo revision, endpoint và metric. Sau khi rollout ngược hoàn tất:

1. Xác nhận toàn bộ replica mục tiêu dùng image/version đã chọn.
2. Xác nhận Pod Ready và Available.
3. Kiểm tra EndpointSlice và đường request qua Service/Ingress/Gateway.
4. Chạy smoke test đọc/ghi an toàn.
5. Xác minh queue, worker, database, cache và downstream.
6. Đối soát giao dịch/job đã xử lý bởi v2.
7. Theo dõi error rate, latency và business metric trong cửa sổ ổn định.

Không kết thúc sự cố chỉ vì `kubectl rollout status` trả thành công. Lệnh này xác nhận tiến độ Deployment theo controller, không chứng minh dữ liệu hoặc nghiệp vụ đúng.

## 10. Ví dụ lựa chọn tham số và tính thời gian rollback

Giả sử:

- Deployment có 12 replica.
- Mỗi Pod request 500m CPU và 512 MiB memory.
- `maxSurge: 3`, `maxUnavailable: 0`.
- Một lô kế hoạch gồm 3 Pod mới.
- Mỗi lô cần 75 giây để tạo và đạt điều kiện available.
- Cửa sổ quan sát sau mỗi lô là 60 giây.

Ước tính rollout thuận có bốn lô:

```text
T_forward ≈ 4 × (75s + 60s)
          = 540s
          = 9 phút
```

Nếu phát hiện lỗi sau lô thứ ba, 9 Pod có thể đã chạy v2 và nhận traffic, trong khi 3 Pod v1 còn lại. Rollback cần:

- Dừng mở lô mới.
- Đánh giá 9 Pod v2 đã xử lý gì.
- Kiểm tra v1 có tương thích dữ liệu hiện tại không.
- Đưa Pod v1 trở lại theo nhịp surge/unavailable.
- Quan sát rollout ngược và xác minh nghiệp vụ.

Nếu thời gian mỗi lô rollback trung bình cũng là 75 giây và không có cổng quan sát, phần thay Pod ước tính khoảng 4 lô × 75 giây = 5 phút. Nếu có kiểm tra 60 giây mỗi lô, cần thêm khoảng 4 phút. Đây là ước lượng kế hoạch; thời gian thật có thể khác vì ReplicaSet cũ còn image/cache, scheduling, warm-up, drain và metric.

### Bảng trạng thái minh họa

| Mốc | Pod v1 | Pod v2 | Hành động |
|---|---:|---:|---|
| Trước rollout | 12 | 0 | Baseline |
| Sau lô 1 | 9 | 3 | Quan sát |
| Sau lô 2 | 6 | 6 | Quan sát |
| Sau lô 3 | 3 | 9 | Phát hiện lỗi, dừng mở rộng |
| Sau rollback một phần | 6 | 6 | Kiểm tra v1 tăng trở lại |
| Sau rollback hoàn tất | 12 | 0 | Xác minh nghiệp vụ |

Bảng dùng batch 3 Pod để minh họa, không phải trạng thái chính xác bắt buộc của mọi vòng điều khiển Kubernetes. Controller có thể có Pod đang Terminating, Pending hoặc chưa Available nên số liệu thực tế cần đọc từ cluster.

## 11. Các nguyên nhân làm rollback nhiều lô bị kéo dài

| Nguyên nhân | Tác động | Biện pháp chuẩn bị |
|---|---|---|
| Không còn headroom | Pod v1 mới Pending khi cần scale ngược | Dự phòng capacity hai chiều, kiểm tra quota/node |
| Image cũ không còn trong registry | Pod v1 không pull được | Giữ artifact theo retention policy, dùng digest bất biến |
| Config/secret đã đổi riêng | Image v1 khởi động lỗi với cấu hình mới | Version hóa config/secret và gắn vào release |
| Readiness sai | Pod v1 hoặc v2 nhận traffic quá sớm/không bao giờ Available | Kiểm chứng probe trên startup thực tế |
| Migration phá schema | v1 không đọc/ghi được sau rollback | Expand–Migrate–Contract, trì hoãn contract |
| Message/event mới | Consumer cũ không deserialize hoặc hiểu sai | Versioned contract, replay test, adapter |
| Cache serialization khác | v1 không đọc được cache do v2 ghi | Version hóa key/namespace hoặc tương thích serializer |
| Side effect không thể đảo | Thanh toán/email/job đã thực hiện vẫn tồn tại | Idempotency, audit, compensation và đối soát |
| GitOps reconcile | Thay đổi rollback trực tiếp bị ghi đè | Revert nguồn trạng thái chuẩn |
| Pipeline vẫn chạy | Rollout mới tiếp tục trong khi đang rollback | Hủy pipeline, khóa release và chỉ định một người điều phối |

## 12. Cách giảm độ phức tạp của rollback nhiều lô

### 12.1. Giữ tương thích trong toàn bộ cửa sổ rollout

- Duy trì API/schema/event tương thích với cả phiên bản cũ và mới.
- Không xóa field/cột cũ ngay trong cùng đợt rollout.
- Đảm bảo consumer có thể xử lý message tồn đọng.
- Version hóa cache key và payload nếu cần.
- Kiểm thử rollback sau khi v2 đã ghi dữ liệu đại diện.

### 12.2. Dùng image và cấu hình bất biến

Mỗi release cần một bộ tham chiếu rõ ràng:

```text
release_id
  -> application image digest
  -> Deployment manifest revision
  -> ConfigMap version
  -> Secret reference/version
  -> migration version
  -> dependency contract version
```

Nhờ đó người vận hành có thể xác định chính xác thành phần nào phải quay lại hoặc giữ nguyên khi rollback.

### 12.3. Đặt ngưỡng dừng trước khi bắt đầu

Định nghĩa trước:

- Error rate hoặc timeout tối đa.
- p95/p99 latency tối đa.
- Số Pod Ready tối thiểu.
- Mức CPU/memory và database connection.
- Business invariant như không sai số tiền, không mất đơn.
- Cửa sổ quan sát và số request tối thiểu.
- Người có quyền dừng hoặc rollback.

Ngưỡng phải phù hợp SLO và baseline. Lỗi dữ liệu nghiêm trọng có thể yêu cầu dừng ngay, không chờ hết cửa sổ metric.

### 12.4. Tự động hóa rollback có điều kiện

Progressive delivery controller có thể dừng rollout hoặc tự động chuyển về stable khi analysis metric thất bại. Tuy nhiên, tự động rollback chỉ an toàn khi:

- Metric đủ tin cậy và phân biệt đúng version.
- Điều kiện lỗi được định nghĩa chính xác.
- Rollback code không phá dữ liệu hoặc contract.
- Stable đủ capacity.
- Không có migration/side effect cần xử lý thủ công.

Không nên tự động rollback chỉ dựa trên Pod readiness nếu lỗi nằm ở nghiệp vụ hoặc dữ liệu.

## 13. Bài thực hành: rollout bốn lô và rollback sau lô thứ ba

**Bối cảnh:** `inventory-api` có 12 replica v1. Đội triển khai v2 với Rolling Update, `maxSurge: 3` và `maxUnavailable: 0`. Mỗi Pod xử lý tải ổn định, database dùng chung và worker có thể đọc event từ queue.

### Nhiệm vụ

1. Tính số lô kế hoạch nếu mỗi lô có 3 Pod mới.
2. Đo thời gian từ lúc tạo Pod tới lúc Available trong staging.
3. Tính thời gian rollout nếu mỗi lô mất 70 giây và cần quan sát 50 giây.
4. Sau lô 1, xác minh readiness, error rate và latency theo version.
5. Sau lô 2, kiểm tra v1/v2 cùng đọc/ghi DB và consumer cũ đọc event mới.
6. Sau lô 3, mô phỏng v2 làm tăng HTTP 5xx và phát hiện một loại event mới.
7. Dừng mở lô tiếp theo, thu thập bằng chứng và đánh giá v1 có hiểu event/schema mới không.
8. Nếu dữ liệu tương thích, thực hiện rollback revision và quan sát các batch quay về v1.
9. Nếu dữ liệu không tương thích, đề xuất forward-fix hoặc adapter trước khi rollback code.
10. Đo RTO thực tế và đối chiếu với mục tiêu.

### Gợi ý tính toán

```text
Số lô kế hoạch = ceil(12 / 3) = 4

T_forward ≈ 4 × (70s + 50s)
          = 480s
          = 8 phút
```

Khi rollback sau lô 3, không chỉ tính thời gian thay Pod. Hãy cộng thời gian dừng pipeline, điều tra, xác minh compatibility, scale lại v1, readiness, quan sát và đối soát dữ liệu.

### Mẫu bảng ghi nhận

| Mốc | Pod v1 | Pod v2 | Ready/Available | Error rate | p95 | Quyết định |
|---|---:|---:|---|---|---|---|
| Baseline | 12 | 0 | | | | Tiếp tục |
| Lô 1 | 9 | 3 | | | | |
| Lô 2 | 6 | 6 | | | | |
| Lô 3 | 3 | 9 | | | | Dừng / tiếp tục |
| Rollback bắt đầu | | | | | | |
| Rollback hoàn tất | 12 | 0 | | | | |

### Câu hỏi tự kiểm tra

1. **Vì sao tăng maxSurge có thể rút ngắn rollout nhưng không bảo đảm tổng thời gian phát hành ngắn hơn?**  
   *Vì thời gian scheduling, startup, readiness, observation và dependency có thể chi phối; tăng surge còn làm tăng áp lực tài nguyên.*

2. **Vì sao maxUnavailable bằng 0 vẫn có thể bị kẹt?**  
   *Pod mới có thể Pending, không Ready, không đủ node capacity hoặc lỗi startup; controller không thể giảm Pod cũ để tiến triển.*

3. **Rollback sau lô thứ ba có phải chỉ là xóa 9 Pod v2 không?**  
   *Không. Cần tạo lại Pod v1 theo chiến lược rollout, duy trì capacity, kiểm tra dữ liệu và theo dõi các request/job đã qua v2.*

4. **Khi nào không thể rollback image an toàn?**  
   *Khi schema, message hoặc dữ liệu đã thay đổi theo cách v1 không hiểu hoặc side effect không thể đảo ngược.*

5. **Deployment báo successfully rolled out có chứng minh nghiệp vụ đúng không?**  
   *Không. Cần kiểm tra metric theo version, smoke test và chỉ số nghiệp vụ.*

## 14. Checklist trước và trong rollout nhiều lô

**Trước rollout**

- [ ] Xác định số replica, `maxSurge`, `maxUnavailable` và capacity peak.
- [ ] Đo thời gian scheduling, image pull, startup, readiness và drain.
- [ ] Tính số lô kế hoạch và thời gian quan sát.
- [ ] Kiểm tra node capacity, quota, IP và dependency dùng chung.
- [ ] Giữ image digest, manifest revision và config/secret version cũ.
- [ ] Kiểm tra v1/v2 cùng đọc ghi schema, cache và event.
- [ ] Định nghĩa ngưỡng dừng, dashboard và owner quyết định.

**Trong từng lô**

- [ ] Xác nhận Pod mới đúng image digest.
- [ ] Chờ Ready và Available theo cấu hình.
- [ ] Kiểm tra EndpointSlice và request thực tế.
- [ ] So sánh error rate, latency, saturation và business metric.
- [ ] Chỉ mở lô tiếp theo khi cổng kiểm tra đạt.

**Khi rollback**

- [ ] Dừng pipeline/progressive rollout.
- [ ] Ghi lại số Pod từng version và bằng chứng lỗi.
- [ ] Xác minh revision, image và cấu hình đích.
- [ ] Đánh giá schema, event, cache và side effect.
- [ ] Kiểm tra headroom cho rollout ngược.
- [ ] Theo dõi số Pod v1 trở lại, endpoint và metric.
- [ ] Đối soát giao dịch/job đã xử lý bởi v2.

**Kết luận:** thời gian Rolling Update phụ thuộc số đợt thay Pod, thời gian mỗi Pod đạt Available và các cửa sổ quan sát giữa lô. Quy mô lô nhỏ giúp giới hạn phạm vi lỗi và tăng cơ hội phát hiện sớm nhưng làm tăng thời gian chờ; lô lớn rút ngắn số vòng nhưng tăng áp lực capacity và phạm vi ảnh hưởng. Rollback nhiều lô là một rollout ngược có kiểm soát, cần đủ headroom, revision/image/config đã biết tốt, dữ liệu tương thích và xác minh nghiệp vụ sau khi hoàn tất.

