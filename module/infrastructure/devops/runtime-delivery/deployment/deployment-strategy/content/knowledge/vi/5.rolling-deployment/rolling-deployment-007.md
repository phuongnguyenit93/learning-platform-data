# Theo dõi tiến độ, tạm dừng và tiếp tục triển khai từng lô

> **Chương:** Triển khai cuốn chiếu  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc trạng thái Deployment và ReplicaSet để xác định rollout đang ở giai đoạn nào.
2. Phân biệt Pod đã được tạo, Pod đã Ready và Pod đã Available.
3. Hiểu cách maxSurge, maxUnavailable và minReadySeconds điều khiển nhịp Rolling Update.
4. Dùng kubectl rollout status, pause, resume, history và undo đúng mục đích.
5. Đặt checkpoint theo từng lô, theo dõi health và business metrics trước khi cho rollout tiếp tục.
6. Nhận biết rollout bị chậm, bị kẹt hoặc đã vượt ngưỡng tiến độ; xử lý theo runbook mà không làm mất dấu phiên bản.
7. Phân biệt tạm dừng rollout với dừng traffic, rollback hoặc dừng toàn bộ ứng dụng.

## 1. Vì sao phải theo dõi rollout theo từng lô?

Rolling Update thay thế các Pod của phiên bản cũ bằng Pod của phiên bản mới theo từng phần. Mục tiêu là duy trì khả năng phục vụ trong khi thay đổi phiên bản. Tuy nhiên, việc Pod mới được tạo không có nghĩa là ứng dụng đã sẵn sàng; Pod Ready cũng chưa chứng minh nghiệp vụ đang hoạt động đúng dưới tải thật.

Ví dụ, một Deployment có 8 replica. Khi phát hành, hệ thống có thể tạo thêm một số Pod mới, chờ chúng sẵn sàng, rồi giảm số Pod cũ và tiếp tục lô kế tiếp. Nếu Pod mới bị lỗi cấu hình, rollout có thể dừng tiến triển hoặc làm giảm capacity. Nếu tiếp tục tự động mà không quan sát, lỗi có thể lan đến nhiều replica trước khi nhóm vận hành nhận ra.

Theo dõi theo lô giúp nhóm:

- Biết phiên bản mới đã thay thế bao nhiêu replica.
- Xác minh Pod mới khởi động, Ready và phục vụ request thực tế.
- Theo dõi error rate, latency, saturation và chỉ số nghiệp vụ.
- Giữ đủ capacity trong suốt quá trình.
- Dừng tiến trình khi có tín hiệu bất thường để điều tra trước khi phạm vi ảnh hưởng tăng.
- Tiếp tục sau khi đã xử lý nguyên nhân và có bằng chứng an toàn.

**Rolling Update không mặc định chờ người vận hành phê duyệt từng lô.** Deployment controller tự tiến triển theo policy. maxSurge và maxUnavailable giới hạn số Pod thay đổi đồng thời; pause/resume cho phép người vận hành kiểm soát thời điểm controller tiếp tục. Nếu cần một approval gate tự động sau mỗi bước traffic, có thể cần pipeline hoặc công cụ progressive delivery chuyên dụng.

## 2. Những thành phần tạo nên tiến độ rollout

### 2.1. Deployment và ReplicaSet

Một Deployment quản lý ReplicaSet; mỗi Pod template revision thường tương ứng với một ReplicaSet. Trong Rolling Update:

1. Deployment nhận Pod template mới.
2. Controller tạo ReplicaSet cho revision mới.
3. ReplicaSet mới tăng số Pod theo giới hạn rollout.
4. Khi Pod mới đạt điều kiện sẵn sàng, ReplicaSet cũ giảm dần.
5. Quá trình tiếp tục cho đến khi số replica mong muốn chạy revision mới và đạt điều kiện Available.

Sơ đồ khái quát:

```mermaid
flowchart TD
    A[Deployment: 8 replicas] --> B[ReplicaSet cũ: 8 Pod]
    A --> C[ReplicaSet mới: bắt đầu 0 Pod]
    C --> D[Tạo một lô Pod mới]
    D --> E{Pod mới Ready và Available?}
    E -->|Chưa| F[Giữ trạng thái / điều tra]
    E -->|Có| G[Giảm một phần ReplicaSet cũ]
    G --> H{Đã đủ 8 Pod phiên bản mới?}
    H -->|Chưa| D
    H -->|Rồi| I[Rollout hoàn tất]
```

Đây là sơ đồ khái niệm; số Pod mỗi lần tăng/giảm phụ thuộc replica count, maxSurge, maxUnavailable, tình trạng cluster và thời gian readiness.

### 2.2. Các con số trong trạng thái Deployment

Khi xem Deployment, cần đọc nhiều trường cùng nhau:

| Trường | Ý nghĩa | Cách diễn giải |
|---|---|---|
| metadata.generation | Phiên bản mong muốn của cấu hình resource | Tăng khi spec thay đổi |
| status.observedGeneration | Generation controller đã quan sát | Nếu thấp hơn generation, trạng thái có thể chưa phản ánh spec mới nhất |
| spec.replicas | Số replica mong muốn | Mốc để so sánh tổng thể |
| status.replicas | Tổng Pod replica được quản lý qua các ReplicaSet | Có thể bao gồm cả Pod cũ và mới |
| status.updatedReplicas | Số Pod thuộc ReplicaSet của Pod template mới nhất | Cho biết mức cập nhật, nhưng không đồng nghĩa tất cả đã Available |
| status.readyReplicas | Số Pod đang Ready | Tín hiệu sẵn sàng tại thời điểm quan sát |
| status.availableReplicas | Số Pod Ready liên tục ít nhất bằng minReadySeconds | Tín hiệu ổn định hơn để xét tiến độ |
| status.unavailableReplicas | Số Pod chưa Available | Cần xem cùng desired replicas và trạng thái rollout |

Không nên chỉ nhìn updatedReplicas. Ví dụ, updatedReplicas đã bằng số mong muốn nhưng availableReplicas thấp có thể cho thấy Pod mới đang khởi động, readiness fail hoặc chưa qua minReadySeconds.

### 2.3. Vòng đời Pod, Ready và Available khác nhau

- **Được tạo/đã Scheduled:** Pod object đã được tạo và có thể đã được gán node; đây không phải các giá trị Pod phase và chưa chứng minh container chạy.
- **Running:** container chính đã chạy, nhưng ứng dụng có thể vẫn chưa sẵn sàng nhận traffic.
- **Ready:** các readiness condition của Pod đạt yêu cầu. Service thường dùng điều kiện này để chọn endpoint.
- **Available:** Pod đã Ready liên tục trong khoảng minReadySeconds của Deployment.

Một Pod có thể ở phase Running nhưng Ready=False do không kết nối được database, thiếu config hoặc probe thất bại. Pod Ready cũng có thể trả kết quả nghiệp vụ sai; cần kiểm tra metrics và smoke test bên ngoài.

### 2.4. Điều kiện Progressing và Available

Deployment status có conditions giúp giải thích tiến độ:

- Progressing=True với reason như NewReplicaSetCreated, FoundNewReplicaSet hoặc NewReplicaSetAvailable thể hiện controller đang ghi nhận tiến triển hoặc đã hoàn tất rollout.
- Available=True cho biết Deployment có đủ số Pod Available theo điều kiện của nó.
- Progressing=False với reason ProgressDeadlineExceeded cho biết Deployment không đạt tiến độ trong progressDeadlineSeconds.

ProgressDeadlineExceeded là tín hiệu cần điều tra; Kubernetes không tự động rollback Deployment chỉ vì condition này. Nhóm vận hành cần quyết định pause, rollback hoặc forward fix theo runbook.

## 3. Điều khiển kích thước lô bằng RollingUpdate strategy

### 3.1. maxSurge

maxSurge xác định số Pod tối đa có thể vượt quá số replica mong muốn trong quá trình cập nhật. Giá trị có thể là số nguyên hoặc phần trăm.

Ví dụ với 8 replica:

- maxSurge: 2: controller có thể tạo tối đa 2 Pod vượt trên desired replicas.
- Trong giai đoạn chuyển đổi, tổng Pod có thể lên tới 10 nếu tài nguyên và các điều kiện khác cho phép.

Surge giúp tạo Pod mới trước khi loại Pod cũ, nhưng cần thêm CPU, memory, IP, quota, volume attach và capacity node.

### 3.2. maxUnavailable

maxUnavailable xác định số Pod tối đa có thể không Available trong quá trình cập nhật, so với số replica mong muốn.

Ví dụ với 8 replica:

- maxUnavailable: 1: rollout có thể chấp nhận tối đa 1 Pod không Available theo giới hạn strategy.
- maxUnavailable: 0: yêu cầu giữ số Pod Available theo mục tiêu trong quá trình thay thế; thường cần maxSurge lớn hơn 0 để có thể tạo Pod mới trước.

maxUnavailable không có nghĩa là hệ thống chắc chắn chỉ lỗi tối đa một request. Traffic, readiness, dependency, node failure và PodDisruptionBudget có thể ảnh hưởng đến kết quả thực tế.

### 3.3. Phần trăm và làm tròn

Kubernetes cho phép khai báo phần trăm:

- maxSurge phần trăm được làm tròn lên.
- maxUnavailable phần trăm được làm tròn xuống.
- Không thể đặt cả hai cùng bằng 0.

Ví dụ với 3 replica và maxSurge: 25%, giá trị surge được làm tròn lên thành 1 Pod. Với maxUnavailable: 25%, giá trị unavailable được làm tròn xuống thành 0 Pod.

Với workload ít replica, phần trăm có thể tạo ra nhịp rollout khác dự kiến. Dùng số nguyên khi muốn kiểm soát rõ số Pod trong mỗi bước.

### 3.4. minReadySeconds

minReadySeconds là thời gian Pod mới phải ở trạng thái Ready liên tục trước khi được tính là Available. Nó giúp tránh coi một Pod vừa vượt readiness probe là ổn định ngay lập tức.

Ví dụ:

- Readiness probe thành công trong vài giây đầu.
- Sau 30 giây tải tăng, ứng dụng bắt đầu lỗi hoặc mất kết nối dependency.
- Nếu minReadySeconds đủ dài, rollout có thêm thời gian quan sát trạng thái trước khi tiếp tục giảm Pod cũ.

Giá trị này không thay thế metrics hay business check. Chọn thời gian dựa trên thời gian khởi động, đặc tính tải và độ trễ phát hiện lỗi.

### 3.5. progressDeadlineSeconds

progressDeadlineSeconds xác định thời gian Deployment chờ tiến triển trước khi báo ProgressDeadlineExceeded. Nó cần đủ lớn cho:

- Thời gian scheduler tìm node phù hợp.
- Thời gian tải image và khởi động container.
- Startup/readiness probe.
- minReadySeconds.
- Các bước cập nhật ReplicaSet và thời gian chờ dependency.

Đặt quá ngắn có thể tạo cảnh báo giả; đặt quá dài làm chậm phát hiện rollout bị kẹt. Giá trị này không tự động dừng mọi Pod hay rollback khi hết hạn.

## 4. Ví dụ cấu hình Rolling Update có kiểm soát

Ví dụ Deployment với 8 replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 8
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 300m
              memory: 384Mi
            limits:
              memory: 768Mi
```

Giải thích:

- maxSurge: 2 cho phép tạo tối đa 2 Pod vượt số replica mong muốn trong rollout.
- maxUnavailable: 1 cho phép tối đa 1 Pod không Available theo strategy.
- minReadySeconds: 20 yêu cầu Pod mới giữ trạng thái Ready liên tục 20 giây trước khi được tính Available.
- progressDeadlineSeconds: 600 cho controller tối đa 10 phút không có tiến triển trước khi đánh dấu deadline exceeded.
- terminationGracePeriodSeconds: 45 cho ứng dụng thời gian xử lý shutdown; ứng dụng cần bắt SIGTERM và drain request đúng cách.

Đây là manifest minh họa. Cần xác nhận quota, node capacity, probe path, resource profile, thời gian shutdown và policy của cluster trước khi dùng.

## 5. Theo dõi tiến độ bằng kubectl

### 5.1. Theo dõi rollout tổng thể

Bắt đầu rollout bằng pipeline hoặc thao tác đã được phê duyệt, sau đó theo dõi:

```bash
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

Lệnh chờ đến khi rollout hoàn tất hoặc hết timeout. Timeout của lệnh chỉ kết thúc việc chờ của client; nó không tự hủy rollout hoặc rollback Deployment.

Để xem trạng thái liên tục:

```bash
kubectl get deployment catalog-api -n production -w
```

Nhấn Ctrl+C chỉ dừng lệnh watch ở terminal; không dừng Deployment controller hay các Pod.

### 5.2. Kiểm tra ReplicaSet cũ và mới

```bash
kubectl get rs -n production -l app=catalog-api
kubectl describe rs -n production -l app=catalog-api
kubectl get pods -n production -l app=catalog-api -o wide
```

Dùng label selector đúng với workload. Nếu label selector quá rộng, kết quả có thể gồm Pod của thành phần khác. So sánh:

- ReplicaSet nào có image/template mới?
- Desired/current/ready replicas của từng ReplicaSet là bao nhiêu?
- ReplicaSet cũ đã giảm bao nhiêu Pod?
- Pod mới đang Pending, ContainerCreating, CrashLoopBackOff hay Ready?
- Pod có bị phân tán lệch node hoặc thiếu tài nguyên không?

### 5.3. Đọc chi tiết Deployment

```bash
kubectl describe deployment catalog-api -n production
kubectl get deployment catalog-api -n production -o yaml
kubectl get events -n production --sort-by=.lastTimestamp
```

Trong output, chú ý:

- Conditions và reason.
- Events về scaling ReplicaSet, failed scheduling, image pull, probe failure.
- Desired/updated/ready/available replicas.
- observedGeneration và generation.
- Selector, image, resource, probe và rollout strategy.

Không chia sẻ nguyên output nếu có thể chứa dữ liệu nhạy cảm. Lọc hoặc che các trường cấu hình bí mật trước khi đưa vào ticket.

### 5.4. Kiểm tra Pod mới

```bash
kubectl get pods -n production -l app=catalog-api
kubectl describe pod <pod-moi> -n production
kubectl logs <pod-moi> -n production --since=10m
kubectl logs <pod-moi> -n production --previous
```

previous hữu ích khi container đã restart và cần xem log của lần chạy trước. Nếu Pod có nhiều container, chỉ định container phù hợp bằng -c.

Tìm các dấu hiệu:

- ImagePullBackOff hoặc ErrImagePull: registry, image, digest hoặc quyền pull.
- Pending: quota, node capacity, taint/toleration, affinity, PVC hoặc scheduler constraint.
- CrashLoopBackOff: ứng dụng crash, config thiếu, dependency lỗi hoặc command sai.
- Readiness probe failed: ứng dụng chưa sẵn sàng, endpoint sai hoặc dependency chưa khỏe.
- OOMKilled: giới hạn memory hoặc mức tiêu thụ thực tế.
- Restart tăng: ứng dụng hoặc liveness probe không ổn định.

## 6. Theo dõi health và hành vi nghiệp vụ theo từng lô

### 6.1. Pod health là một lớp quan sát

Dùng ba probe đúng mục đích:

- **Startup probe:** cho ứng dụng khởi động chậm đủ thời gian; tránh liveness/readiness kiểm tra quá sớm.
- **Readiness probe:** quyết định Pod có nhận traffic qua Service hay không.
- **Liveness probe:** phát hiện tiến trình bị kẹt cần restart.

Readiness nên phản ánh khả năng phục vụ request của ứng dụng. Nếu dependency ngoài gặp sự cố tạm thời, cân nhắc cách kiểm tra để tránh làm toàn bộ Pod đồng loạt NotReady khi bản thân process vẫn có thể xử lý một phần traffic.

### 6.2. Health check không thay thế business metrics

Trong mỗi checkpoint, quan sát tối thiểu:

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| Availability | Ready/Available replicas, endpoint count | Có đủ Pod phục vụ không? |
| Error | HTTP 5xx, exception, failed request | Bản mới có tăng lỗi không? |
| Latency | p50, p95, p99 | Request có chậm hơn baseline không? |
| Saturation | CPU throttling, memory, OOM, connection pool | Tải có làm cạn tài nguyên không? |
| Dependency | Database timeout, cache error, queue failure | Bản mới có tạo áp lực lên dependency không? |
| Business | Đơn hàng, thanh toán, đăng nhập, job hoàn tất | Nghiệp vụ quan trọng có còn đúng không? |
| Runtime | Restart, probe failure, scheduling events | Có dấu hiệu bất ổn ở Pod mới không? |

So sánh theo version và theo cùng khung thời gian/tải. Tổng error rate của cả Service có thể che giấu lỗi chỉ xảy ra ở Pod mới.

### 6.3. Đặt checkpoint cho từng lô

Một checkpoint hữu ích cần có:

1. **Mốc số lượng:** số Pod mới đã tạo, Ready và Available; số Pod cũ còn lại.
2. **Mốc thời gian:** quan sát đủ lâu để phát hiện lỗi startup, tải và dependency.
3. **Mốc health:** probe, restart, events và endpoint.
4. **Mốc nghiệp vụ:** error rate, latency, throughput và business metrics trong giới hạn.
5. **Quyết định:** CONTINUE, PAUSE, ROLLBACK hoặc FORWARD FIX; ghi người quyết định và bằng chứng.

Không nhất thiết phải chờ toàn bộ workload dừng giữa từng nhóm Pod nếu policy đã cho phép rollout tự động. Khi cần gate thủ công, nhóm vận hành có thể pause controller tại một checkpoint rồi mới resume.

## 7. Tạm dừng rollout

### 7.1. Khi nào nên pause?

Tạm dừng khi cần giữ nguyên trạng thái rollout để điều tra, ví dụ:

- Error rate hoặc latency tăng rõ rệt sau khi Pod mới nhận traffic.
- Pod mới Ready nhưng business metrics xấu.
- Có OOMKilled, restart hoặc probe failure lặp lại.
- Database connection pool, queue backlog hoặc downstream service bị quá tải.
- Một số Pod mới hoạt động tốt, một số Pod khác không ổn định.
- Cần xác nhận schema, feature flag, network policy hoặc secret trước khi tiếp tục.
- Nhóm trực cần thêm thời gian thu thập bằng chứng và thống nhất quyết định.

Pause là biện pháp kiểm soát tiến độ. Nó không tự sửa lỗi, không đổi traffic về phiên bản cũ và không hoàn tác những request mà phiên bản mới đã xử lý.

### 7.2. Lệnh pause

```bash
kubectl rollout pause deployment/catalog-api -n production
```

Xác nhận resource đã ở trạng thái paused:

```bash
kubectl get deployment catalog-api -n production -o yaml
kubectl describe deployment catalog-api -n production
```

Tìm trường spec.paused: true trong Deployment. Tiếp tục theo dõi Pod, ReplicaSet, logs, events và metrics trong khi điều tra.

### 7.3. Pause thực sự làm gì?

Khi Deployment bị pause:

- Controller không tiếp tục thực hiện tiến trình rollout cho đến khi được resume.
- Các Pod đang chạy tiếp tục chạy; request hiện tại vẫn có thể được xử lý.
- Service và load balancer tiếp tục định tuyến theo endpoint Ready hiện có.
- Pause không xóa Pod mới, không đưa traffic về Pod cũ và không tự khôi phục số replica.
- Các thay đổi khác như scale replica có thể có hành vi riêng; không dùng pause như cơ chế đóng băng toàn bộ cluster.
- Thay đổi Pod template trong lúc paused được gom lại; khi resume, controller xử lý template đã thay đổi như một rollout. Chỉ làm điều này khi chủ đích là thay đổi release candidate.

**Điểm cần nhớ:** pause Deployment không phải là pause traffic. Nếu cần ngăn request đến bản mới, phải dùng cơ chế traffic routing/Service/Ingress/service mesh phù hợp và có runbook riêng. Nếu cần rollback revision, Deployment đang paused phải được resume trước khi thực hiện rollback.

### 7.4. Điều tra khi đang pause

Thực hiện theo thứ tự:

1. Xác định revision và image đang chạy; ghi lại thời điểm pause.
2. Xem Deployment conditions, ReplicaSet và Pod events.
3. Kiểm tra log container mới và log lần chạy trước.
4. So sánh metrics theo version với stable/baseline.
5. Kiểm tra dependency, database, queue, secret và network.
6. Xác định lỗi có thể khắc phục bằng cấu hình, capacity hay cần quay lại code.
7. Ghi lại tác động dữ liệu và request đã xử lý bởi Pod mới.
8. Chọn CONTINUE, ROLLBACK hoặc FORWARD FIX.

Không chỉnh sửa Pod template một cách ngẫu hứng trong lúc paused. Thay image hoặc config có thể thay đổi nội dung revision sẽ được áp dụng khi resume, làm mất tính rõ ràng của release đang điều tra.

## 8. Tiếp tục rollout sau khi kiểm tra

### 8.1. Điều kiện trước khi resume

Chỉ resume khi:

- Nguyên nhân lỗi đã được xác định hoặc đã có bằng chứng đủ mạnh rằng lỗi không còn tái diễn.
- Pod mới có readiness ổn định và không tăng restart.
- Metrics theo version trở lại ngưỡng cho phép.
- Dependency có đủ capacity và không có backlog/error bất thường.
- Thay đổi cấu hình đã được review, ghi nhận và phê duyệt.
- Có người theo dõi trong suốt giai đoạn rollout tiếp theo.
- Rollback/forward-fix vẫn khả thi với trạng thái dữ liệu hiện tại.

Nếu chưa biết nguyên nhân, không nên resume chỉ vì Pod đã Ready trở lại trong vài giây.

### 8.2. Lệnh resume

```bash
kubectl rollout resume deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

Sau resume, theo dõi lại:

- ReplicaSet mới có tiếp tục tăng desired/current replicas không?
- ReplicaSet cũ có giảm dần theo policy không?
- Updated/ready/available replicas có tiến tới desired replicas không?
- Events có lỗi scheduling, probe hoặc quota mới không?
- Metrics và business outcomes có giữ ổn định không?

Resume chỉ cho phép controller tiếp tục xử lý. Nó không bảo đảm rollout sẽ hoàn tất; lỗi ban đầu có thể tái diễn.

### 8.3. Resume sau khi đã sửa Pod template

Nếu trong lúc paused nhóm đã thay image hoặc Pod template, hãy coi nội dung sau chỉnh sửa là release candidate mới:

1. Ghi lại thay đổi và lý do.
2. Kiểm tra manifest/rendered diff.
3. Xác nhận image digest và cấu hình.
4. Kiểm tra compatibility với Pod cũ đang chạy.
5. Resume và quan sát revision/ReplicaSet mới được tạo.

Không nhầm việc resume một rollout với việc tiếp tục đúng image ban đầu nếu Pod template đã bị sửa trong thời gian pause.

## 9. Ví dụ thực hành: pause, điều tra và resume

### Bối cảnh

Deployment catalog-api có 8 replica. Bản v2 đã cập nhật 3 Pod. Một số metrics cho thấy p95 latency tăng từ 180 ms lên 620 ms; tỷ lệ HTTP 5xx tăng nhẹ. Pod mới vẫn Ready.

### Bước 1 — Ghi nhận trạng thái

```bash
kubectl get deployment catalog-api -n production
kubectl get rs -n production -l app=catalog-api
kubectl get pods -n production -l app=catalog-api -o wide
kubectl rollout history deployment/catalog-api -n production
```

Ghi lại số replica của ReplicaSet cũ và mới, image digest, số Pod Ready/Available, thời điểm và dashboard đang dùng.

### Bước 2 — Pause

```bash
kubectl rollout pause deployment/catalog-api -n production
kubectl get deployment catalog-api -n production -o yaml
```

Xác nhận spec.paused: true. Pod hiện tại vẫn chạy và traffic có thể tiếp tục được gửi tới các endpoint Ready.

### Bước 3 — Điều tra

```bash
kubectl describe deployment catalog-api -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl logs <pod-v2> -n production --since=15m
```

Giả sử điều tra phát hiện v2 tạo thêm truy vấn database khiến connection pool gần chạm giới hạn. Nhóm kiểm tra query, pool metrics, DB saturation và ảnh hưởng của Pod cũ/mới.

### Bước 4 — Chọn cách xử lý

- Nếu chỉ số bất thường do tải tăng độc lập và đã có bằng chứng rõ, có thể tiếp tục khi dependency ổn định.
- Nếu cần điều chỉnh pool hoặc query, review thay đổi, xác nhận không gây quá tải database và cập nhật release candidate có kiểm soát.
- Nếu lỗi thuộc logic v2 và không thể khắc phục an toàn trong release, chọn rollback theo runbook.

Không tăng pool vô hạn để làm latency giảm; có thể khiến database bị quá tải nặng hơn.

### Bước 5 — Resume hoặc rollback

Khi đã xác nhận nguyên nhân được khắc phục và metrics ổn định:

```bash
kubectl rollout resume deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

Nếu quyết định rollback thay vì tiếp tục, resume Deployment trước rồi thực hiện undo:

```bash
kubectl rollout resume deployment/catalog-api -n production
kubectl rollout undo deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

Lệnh undo khôi phục Pod template từ revision trước. Nó không đảo migration, transaction, email, thanh toán hay message mà bản v2 đã tạo. Phải đối soát dữ liệu và tác dụng phụ theo runbook nghiệp vụ.

## 10. Rollout bị chậm hoặc không tiến triển

### 10.1. Phân loại triệu chứng

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra đầu tiên |
|---|---|---|
| Pod mới Pending | Thiếu CPU/RAM, quota, node, taint, PVC | Pod events, node, quota |
| ImagePullBackOff | Sai image/digest, registry auth, network | Pod events, image pull secret |
| CrashLoopBackOff | App crash, config, dependency, command | Container logs, previous logs |
| Readiness fail | Endpoint sai, dependency chưa sẵn sàng | Probe config, app logs, dependency |
| Updated replicas tăng nhưng Available thấp | Startup lâu, readiness chập chờn, minReadySeconds | Pod conditions, Deployment status |
| ReplicaSet mới không tăng | Deployment paused, selector/template issue, controller chưa quan sát spec | spec.paused, generation, conditions |
| ReplicaSet cũ không giảm | Pod mới chưa Available, rollout limits, PDB hoặc điều kiện khác | Deployment/ReplicaSet status, events |
| ProgressDeadlineExceeded | Không có tiến triển đủ lâu | Conditions, events, Pod status |

Bảng này đưa ra hướng điều tra, không khẳng định một triệu chứng chỉ có một nguyên nhân.

### 10.2. ProgressDeadlineExceeded không phải rollback

Khi vượt progressDeadlineSeconds, Deployment controller cập nhật condition để báo rollout không đạt tiến độ. Controller không tự động đưa image về revision cũ.

Runbook nên yêu cầu:

1. Pause nếu cần giữ trạng thái rollout để điều tra.
2. Xác định Pod/ReplicaSet đang chặn tiến độ.
3. Đánh giá tác động lên traffic và dữ liệu.
4. Chọn sửa lỗi rồi resume, rollback hoặc forward fix.
5. Xác minh lại conditions và metrics sau hành động.

### 10.3. PodDisruptionBudget và Rolling Update

PodDisruptionBudget (PDB) giới hạn gián đoạn tự nguyện thông qua eviction API, ví dụ khi drain node. PDB không thay thế maxUnavailable của Deployment và không phải cơ chế gate chính cho Rolling Update do Deployment controller trực tiếp điều khiển Pod replica.

Khi rollout chậm, vẫn cần kiểm tra PDB nếu có thao tác drain/eviction đồng thời, nhưng không kết luận mọi rollout bị kẹt là do PDB.

### 10.4. Capacity và quota

Rolling Update có thể cần nhiều tài nguyên hơn cấu hình ổn định. Ví dụ 8 replica với maxSurge: 2 có thể cần sức chứa cho 10 Pod trong giai đoạn chuyển đổi.

Nếu cluster không đủ capacity:

- Pod mới Pending và rollout không tiến triển.
- HPA có thể tăng replica khiến nhu cầu tài nguyên tăng thêm.
- Node autoscaler cần thời gian hoặc không thể scale do quota cloud.
- Storage attach, IP address hoặc topology constraint có thể trở thành nút thắt.

Giải pháp phải dựa trên số liệu: bổ sung capacity, giảm surge có kiểm soát, chọn cửa sổ phù hợp hoặc điều chỉnh rollout policy sau khi đánh giá downtime/risk. Không hạ maxUnavailable/tăng maxSurge tùy tiện khi chưa hiểu tác động.

## 11. Khi nào tiếp tục, rollback hoặc forward fix?

| Quyết định | Khi phù hợp | Việc cần làm |
|---|---|---|
| **CONTINUE / RESUME** | Nguyên nhân đã được khắc phục hoặc tín hiệu xấu đã được giải thích bằng bằng chứng; health ổn định | Resume, quan sát lô kế tiếp, ghi checkpoint |
| **ROLLBACK** | Bản mới gây lỗi nghiêm trọng, bản cũ tương thích dữ liệu hiện tại và có thể khôi phục traffic | Resume nếu Deployment paused, undo/deploy revision cũ, đối soát tác dụng phụ |
| **FORWARD FIX** | Rollback không an toàn hoặc migration/data đã tiến đến trạng thái không đọc ngược được | Giữ rollout ở trạng thái kiểm soát, phát hành bản sửa tương thích, xác minh migration |
| **HOLD / ESCALATE** | Chưa rõ nguyên nhân, thiếu metrics hoặc chưa biết tác động dữ liệu | Giữ pause, thu thập bằng chứng, gọi đúng owner và theo incident process |

### 11.1. Kiểm tra revision trước khi undo

```bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=2
```

Xác nhận revision cần quay lại đúng image/config mong muốn. revisionHistoryLimit ảnh hưởng số ReplicaSet cũ được giữ để rollback; nếu revision đã bị dọn, không thể dựa vào undo revision đó. Nên lưu release manifest/digest và biết cách deploy lại artifact cũ.

### 11.2. Rollback ứng dụng và dữ liệu

Trước khi undo, trả lời:

- Bản mới đã ghi dữ liệu/schema nào?
- Pod cũ có đọc được dữ liệu đó không?
- Message mới có tương thích với consumer cũ không?
- Có tác dụng phụ bên ngoài như email, thanh toán, webhook không?
- Có cần đối soát, replay, compensation hoặc forward migration không?
- Ai chịu trách nhiệm xác nhận nghiệp vụ đã trở lại bình thường?

Rollback Pod template không đồng nghĩa rollback toàn bộ hệ thống. Với thay đổi schema, ưu tiên migration tương thích theo pha như expand, migrate, contract.

## 12. Tổ chức checkpoint và quyền quyết định

Một quy trình theo lô nên quy định trước:

| Vai trò | Trách nhiệm |
|---|---|
| Release operator | Theo dõi rollout, ghi số Pod và thực hiện pause/resume theo runbook |
| Service owner | Đánh giá lỗi ứng dụng, compatibility và business metrics |
| Platform/SRE | Kiểm tra cluster capacity, scheduling, network và health |
| Data owner | Xác nhận migration, backup, consistency và khả năng rollback dữ liệu |
| Incident commander / approver | Quyết định tiếp tục, rollback hoặc giữ trạng thái khi rủi ro vượt ngưỡng |

Không phải hệ thống nào cũng cần năm vai trò riêng. Có thể một người đảm nhiệm nhiều vai trò, nhưng quyền quyết định và người chịu trách nhiệm phải rõ.

### 12.1. Mẫu checkpoint

```text
Release:
Deployment:
Namespace:
Revision:
Image digest:
Thời điểm checkpoint:
Người trực:

Replica mong muốn:
ReplicaSet mới: desired / current / ready
ReplicaSet cũ: desired / current / ready
Pod Ready:
Pod Available:
Pod restart / probe failure:

HTTP error rate:
Latency p95 / p99:
CPU / memory:
Dependency health:
Business metrics:
Queue / database signals:

Sai khác hoặc bất thường:
Tác động đã biết:
Hành động: CONTINUE / PAUSE / ROLLBACK / FORWARD FIX
Lý do và bằng chứng:
Người phê duyệt:
Thời điểm đánh giá lại:
```

### 12.2. Mẫu tiêu chí cho phép qua lô tiếp theo

Có thể định nghĩa trước các điều kiện:

- Pod mới đã Ready và Available theo minReadySeconds.
- Số replica Available không thấp hơn ngưỡng đã định.
- Không có restart/probe failure tăng bất thường.
- Error rate và latency không vượt SLO/ngưỡng so với baseline.
- Dependency còn đủ capacity.
- Business metrics không cho thấy lỗi dữ liệu hoặc tác dụng phụ.
- Dashboard và alert vẫn hoạt động.
- Người trực xác nhận có thể tiếp tục.

Ngưỡng số cụ thể phải lấy từ SLO và đặc tính dịch vụ. Ví dụ “5xx dưới 1% trong 5 phút” chỉ là một mẫu có thể tham khảo, không phải ngưỡng áp dụng chung.

## 13. Khác biệt giữa Deployment Rolling Update và progressive delivery

Rolling Update của Kubernetes Deployment điều khiển số Pod cũ/mới dựa trên replica và rollout strategy. Nó không tự cung cấp đầy đủ:

- Chia traffic theo tỷ lệ request chính xác.
- Canary analysis theo business metrics.
- Approval gate sau mỗi mức traffic.
- Tự động rollback dựa trên metric tùy chỉnh.
- Điều phối nhiều service hoặc database migration theo release.

Nếu cần các khả năng này, có thể dùng pipeline có approval gate, service mesh/ingress traffic splitting hoặc công cụ progressive delivery như Argo Rollouts/Flagger. Cần đánh giá công cụ và cơ chế routing cụ thể của nền tảng đang dùng.

**Phân biệt quan trọng:**

- maxSurge/maxUnavailable: điều khiển số lượng Pod trong Rolling Update.
- pause/resume: điều khiển thời điểm Deployment tiếp tục tiến trình.
- Canary traffic weight: điều khiển tỷ lệ traffic đến phiên bản mới.
- Rollback: khôi phục revision/route hoặc thực hiện quy trình phục hồi đã định nghĩa.

Bốn thao tác này có liên quan nhưng không thay thế lẫn nhau.

## 14. Lỗi vận hành thường gặp

1. **Chỉ nhìn updatedReplicas.** Pod mới có thể đã tạo nhưng chưa Available; cần đọc cả Ready, Available, conditions và metrics.
2. **Nhầm timeout của rollout status với hủy rollout.** Timeout chỉ kết thúc lệnh chờ; cần pause/rollback theo quyết định riêng.
3. **Nhấn Ctrl+C ở lệnh watch và nghĩ rollout đã dừng.** Ctrl+C chỉ dừng client watch.
4. **Pause để mong traffic quay về bản cũ.** Pod mới vẫn có thể nhận traffic nếu Ready; cần traffic routing hoặc rollback riêng.
5. **Sửa Pod template trong lúc pause mà không ghi nhận revision.** Resume có thể triển khai nội dung template mới thay vì candidate ban đầu.
6. **Resume khi chỉ thấy Pod Ready.** Cần health, business metrics, dependency và bằng chứng nguyên nhân đã được xử lý.
7. **Cho rằng ProgressDeadlineExceeded tự rollback.** Đây là condition báo tiến độ; nhóm vận hành phải quyết định hành động.
8. **Dùng PDB thay cho Deployment strategy.** PDB chủ yếu bảo vệ eviction tự nguyện; rollout cần maxSurge, maxUnavailable và readiness phù hợp.
9. **Undo mà không kiểm tra dữ liệu.** Revision cũ có thể không đọc được schema/message đã được bản mới ghi.
10. **Không ghi checkpoint.** Người tiếp quản không biết đã thay bao nhiêu Pod, revision nào đang chạy và tại sao rollout bị pause.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Deployment có 8 replica, maxSurge: 2, maxUnavailable: 1. Hai thông số này điều khiển điều gì?

*Gợi ý trả lời:* maxSurge cho phép tối đa 2 Pod vượt desired replicas; maxUnavailable cho phép tối đa 1 Pod không Available theo strategy trong lúc cập nhật. Chúng điều khiển nhịp thay Pod, không trực tiếp điều khiển tỷ lệ request.

**Câu 2.** updatedReplicas bằng 8 nhưng availableReplicas chỉ bằng 5. Có thể kết luận rollout hoàn tất không?

*Gợi ý trả lời:* Không. Tám Pod thuộc template mới đã được tạo/được tính là updated, nhưng chỉ năm Pod Available. Cần kiểm tra readiness, minReadySeconds, events và điều kiện Deployment.

**Câu 3.** Chạy kubectl rollout status ... --timeout=5m hết thời gian. Rollout có tự dừng không?

*Gợi ý trả lời:* Không. Timeout kết thúc việc chờ của client. Deployment controller vẫn tiếp tục reconcile trừ khi có hành động kiểm soát riêng hoặc điều kiện khác.

**Câu 4.** Sau khi kubectl rollout pause, traffic có tự động quay về Pod cũ không?

*Gợi ý trả lời:* Không. Pause giữ tiến trình rollout; Pod hiện tại vẫn chạy và Service vẫn chọn endpoint Ready. Muốn đổi traffic hoặc rollback cần thao tác riêng.

**Câu 5.** Khi nào nên resume sau khi pause?

*Gợi ý trả lời:* Khi đã hiểu và xử lý nguyên nhân, Pod health ổn định, metrics nghiệp vụ và dependency đạt ngưỡng, cấu hình đã review và có người theo dõi lô tiếp theo.

**Câu 6.** Deployment báo ProgressDeadlineExceeded. Kubernetes có tự undo revision không?

*Gợi ý trả lời:* Không. Condition báo rollout không đạt tiến độ trong thời gian quy định. Nhóm vận hành phải điều tra và chọn resume, rollback hoặc forward fix.

**Câu 7.** Vì sao không nên sửa image tùy tiện trong lúc Deployment đang paused?

*Gợi ý trả lời:* Thay đổi Pod template trong thời gian pause được gom vào cấu hình sẽ áp dụng khi resume. Điều đó có thể tạo revision mới và thay đổi release candidate đang được điều tra.

## Kết luận

Theo dõi Rolling Update cần kết hợp **trạng thái Deployment/ReplicaSet/Pod**, readiness và availability, events, logs, capacity cùng business metrics. maxSurge, maxUnavailable và minReadySeconds định hình nhịp rollout; checkpoint giúp người vận hành đánh giá từng lô theo bằng chứng.

Khi có bất thường, pause để giữ tiến trình ở trạng thái kiểm soát, điều tra nguyên nhân và đánh giá tác động. Chỉ resume khi điều kiện an toàn đã được xác nhận; nếu không, chọn rollback hoặc forward fix theo compatibility của ứng dụng và dữ liệu. Luôn nhớ rằng pause không đổi traffic, timeout không hủy rollout, và undo image không hoàn tác tác dụng phụ dữ liệu.

