# Thiết lập giới hạn thời gian và cơ chế tránh triển khai bị treo

> **Phạm vi bài học:** Phát hành tăng dần (Progressive Delivery) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn thiết lập deadline cho từng giai đoạn triển khai, thời gian quan sát, phân tích metric, phê duyệt thủ công, chuyển traffic và rollback; đồng thời xây dựng cơ chế phát hiện và xử lý release bị treo trên Kubernetes, Argo Rollouts và pipeline cloud/CI/CD.

## 1. Vì sao progressive delivery cần giới hạn thời gian?

Progressive Delivery đưa phiên bản mới đến người dùng theo từng bước có kiểm soát. Ví dụ, Canary có thể tăng tỷ lệ traffic từ 5% lên 20%, 50% rồi 100%; Blue-Green có thể dựng Green, kiểm tra, chờ phê duyệt rồi chuyển route. Mỗi bước đều có thể chờ Pod khởi động, metric đủ mẫu, một cửa sổ soak, thao tác route hoặc quyết định của con người.

Nếu không có giới hạn thời gian, một release có thể nằm ở trạng thái chờ vô thời hạn:

- Pod mới không Ready vì thiếu tài nguyên hoặc probe thất bại.
- Analysis không kết thúc vì metric không đủ mẫu hoặc Prometheus không trả dữ liệu.
- Canary giữ ở 5% nhưng không ai quyết định tăng traffic hay rollback.
- Blue-Green chờ phê duyệt thủ công sau khi Green đã sẵn sàng.
- Pipeline chờ một bước không phản hồi, trong khi lock release vẫn bị giữ.
- Traffic đã chuyển nhưng bước drain/soak không có điều kiện kết thúc rõ ràng.
- Rollback bắt đầu nhưng không có deadline xác nhận dịch vụ đã phục hồi.

Một release bị treo không chỉ làm chậm việc phát hành. Nó còn giữ tài nguyên, kéo dài thời gian hai phiên bản cùng tồn tại, làm tăng chi phí và khiến người vận hành khó biết hệ thống đang an toàn ở trạng thái nào.

Mỗi giai đoạn cần có **thời gian dự kiến, deadline tối đa, tín hiệu tiến độ, hành động khi hết hạn và người chịu trách nhiệm**. Deadline không tự làm ứng dụng khỏe hơn; nó giúp phát hiện khi tiến trình vượt giới hạn và kích hoạt quyết định có kiểm soát.

## 2. Phân biệt các loại timeout và deadline

Không nên dùng một giá trị timeout chung cho toàn bộ release. Mỗi loại thời gian bảo vệ một lớp khác nhau.

| Loại thời gian | Phạm vi | Mục đích | Hành động khi hết hạn |
| --- | --- | --- | --- |
| **Startup timeout** | Một container/Pod | Giới hạn thời gian khởi động | Đánh dấu probe thất bại, restart theo cấu hình hoặc chặn readiness |
| **Readiness/liveness timeout** | Health probe | Giới hạn thời gian một lần probe và số lần thất bại | Loại Pod khỏi endpoint hoặc restart container |
| **Rollout progress deadline** | Deployment/Rollout | Phát hiện controller không đạt tiến độ | Đánh dấu rollout stalled/degraded; tùy controller có thể abort |
| **Analysis deadline** | Metric analysis | Giới hạn số lần đo và thời gian chờ kết quả | PASS, FAIL hoặc Inconclusive theo policy |
| **Pause/approval deadline** | Một bước chờ hoặc phê duyệt | Tránh chờ thủ công vô thời hạn | Auto-resume, giữ HOLD có owner hoặc abort theo policy |
| **Traffic propagation deadline** | Gateway, Service mesh, load balancer | Xác minh route mới được áp dụng | Giữ traffic ở trạng thái an toàn, điều tra hoặc rollback |
| **Soak window** | Sau một bước traffic shift | Thu thập đủ dữ liệu trước khi tăng tỷ lệ | Chỉ promote khi đủ mẫu và guardrail đạt |
| **Pipeline/job timeout** | CI/CD workflow | Chặn job hoặc pipeline chạy vô hạn | Hủy job, giải phóng lock và chạy cleanup |
| **Rollback deadline** | Phục hồi | Giới hạn thời gian đưa dịch vụ về trạng thái ổn định | Escalate, chuyển sang mitigation/forward fix |
| **Retention/drain window** | Tài nguyên cũ và kết nối | Xác định thời gian giữ backend và chờ công việc hoàn tất | Scale down hoặc tiếp tục giữ theo gate |

### 2.1. Timeout khác với thời gian chờ dự kiến

- **Expected duration:** thời gian thường cần trong điều kiện bình thường.
- **Timeout/deadline:** giới hạn tối đa trước khi hệ thống hoặc người vận hành phải ra quyết định.
- **Soak duration:** thời gian quan sát có chủ đích; hết thời gian không có nghĩa tự động PASS nếu chưa đủ mẫu.
- **Retry interval:** khoảng cách giữa các lần thử lại.
- **Grace period:** khoảng thời gian cho phép hoàn tất công việc đang chạy trước khi dừng.
- **Retention window:** khoảng thời gian giữ phiên bản cũ hoặc khả năng phục hồi.

Ví dụ, một Pod thường khởi động trong 30 giây, nhóm cho phép tối đa 120 giây; sau đó readiness phải đạt và Pod phải giữ Ready 15 giây. Đây là ba khái niệm khác nhau: thời gian khởi động, thời gian kiểm tra sẵn sàng và minReadySeconds.

### 2.2. Deadline phải có hành động cụ thể

Một dòng cấu hình timeout không đủ nếu không biết điều gì xảy ra khi hết hạn. Mỗi deadline nên chỉ rõ:

1. Điều kiện bắt đầu tính thời gian.
2. Điều kiện kết thúc bình thường.
3. Cách xác định tiến độ đang diễn ra.
4. Hành động khi hết hạn.
5. Có retry hay không, tối đa bao nhiêu lần.
6. Ai nhận cảnh báo và ai có quyền quyết định.
7. Có cần giữ traffic ở mức hiện tại, tắt bản mới hay rollback không.

Không nên cấu hình mọi timeout hết hạn đều tự động rollback. Ví dụ, mất dữ liệu từ Prometheus có thể khiến analysis không đủ kết luận; đó có thể là HOLD/Inconclusive. Nhưng lỗi giao dịch sai hoặc vượt SLO nghiêm trọng có thể yêu cầu ABORT ngay.

## 3. Xây dựng ngân sách thời gian cho một release

Một release cần ngân sách tổng thể và ngân sách riêng cho từng giai đoạn. Nếu chỉ đặt timeout ở từng bước mà không tính tổng, pipeline có thể chạy quá lâu vì retry nối tiếp hoặc pause không giới hạn.

### 3.1. Các giai đoạn và ngân sách mẫu

| Giai đoạn | Expected duration minh họa | Deadline minh họa | Kết quả cần có |
| --- | ---: | ---: | --- |
| Pre-flight | 2 phút | 5 phút | Artifact, config, capacity và quyền hợp lệ |
| Scheduling/image pull | 1 phút | 3 phút | Pod được schedule, image pull thành công |
| Startup/readiness | 1 phút | 3 phút | Pod Ready, probe ổn định |
| Analysis | 5 phút | 8 phút | Đủ mẫu metric, kết quả xác định |
| Canary soak mỗi bước | 5 phút | 10 phút | Guardrail và lượng mẫu đạt |
| Manual approval | 5 phút | 15 phút | Có quyết định GO/HOLD/ABORT |
| Traffic propagation | 1 phút | 3 phút | Request mới đến backend mong muốn |
| Drain | 2 phút | 10 phút | Request/kết nối/job hoàn tất hoặc bàn giao |
| Rollback | 3 phút | 10 phút | Backend ổn định và request được xác minh |

Các số trên chỉ là ví dụ cho một dịch vụ giả định. Dịch vụ có image lớn, startup chậm, traffic thấp hoặc batch dài cần ngân sách khác.

### 3.2. Tính tổng thời gian có dự phòng

Ví dụ một Canary có ba cửa sổ quan sát, mỗi cửa sổ 5 phút; mỗi cửa sổ có thể cần tối đa 8 phút để đủ dữ liệu. Cộng thêm pre-flight 5 phút, rollout 3 phút và traffic propagation 3 phút, tổng deadline phát hành có thể đặt khoảng 35–40 phút, cộng thời gian dự phòng đã phê duyệt.

Không cộng các bước song song như thể chúng luôn nối tiếp; cũng không bỏ qua bước retry, manual approval và rollback. Cần xác định thời gian tối đa trong trường hợp xấu nhất có thể chấp nhận được.

### 3.3. Dành riêng thời gian cho rollback

Nếu toàn bộ maintenance window được dùng để chờ analysis và soak, nhóm có thể không còn đủ thời gian để phục hồi khi bước cuối thất bại. Nên dành một phần ngân sách cho rollback/mitigation.

Ví dụ release window là 60 phút:

- 5 phút pre-flight.
- 5 phút triển khai và readiness.
- 25 phút cho các bước Canary/analysis.
- 10 phút dự phòng cho điều tra.
- 15 phút dành cho rollback hoặc mitigation.

Đây là cách phân bổ minh họa. Với dịch vụ có RTO ngắn, thời gian rollback cần được kiểm thử thực tế và không chỉ lấy từ ước lượng.

### 3.4. Không dùng timeout để thay thế capacity planning

Nếu Pod Pending vì cluster thiếu CPU, tăng deadline từ 5 lên 30 phút chỉ kéo dài trạng thái chờ. Cần xác định timeout phù hợp với nguyên nhân có thể xảy ra, nhưng phải xử lý capacity, quota, image pull và scheduling riêng.

## 4. Thiết kế quy tắc timeout theo trạng thái

Một quy trình progressive delivery nên định nghĩa rõ kết quả khi một bước hết hạn.

| Trạng thái | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| **PASS** | Điều kiện thành công đã đạt và đủ mẫu | Cho phép bước tiếp theo |
| **FAIL** | Metric vượt ngưỡng lỗi đã định | Abort hoặc rollback theo severity |
| **INCONCLUSIVE** | Không đủ dữ liệu hoặc provider không đáng tin cậy | Giữ traffic, retry giới hạn hoặc HOLD |
| **TIMEOUT** | Quá thời hạn mà không có kết quả | Áp dụng policy riêng cho bước |
| **PAUSED** | Đang chờ thời gian hoặc phê duyệt | Đặt deadline và owner |
| **STALLED** | Không có tiến độ trong thời hạn | Cảnh báo, điều tra, abort nếu policy yêu cầu |
| **ABORTED** | Đã dừng bản phát hành | Chạy rollback/mitigation và xác minh |
| **COMPLETED** | Đã qua toàn bộ gate | Bàn giao và cleanup theo retention |

### 4.1. FAIL khác INCONCLUSIVE

- **FAIL:** đã có dữ liệu đáng tin cậy cho thấy phiên bản mới vi phạm điều kiện.
- **INCONCLUSIVE:** không thể kết luận vì thiếu dữ liệu, lỗi provider, query không trả mẫu hoặc cửa sổ quan sát chưa đủ.
- **TIMEOUT:** giới hạn thời gian đã hết; nguyên nhân có thể là FAIL, INCONCLUSIVE hoặc tiến trình bị treo.

Ví dụ Canary không có request trong 5 phút. Error rate bằng 0 do không có request không chứng minh bản mới an toàn. Kết quả nên là Inconclusive hoặc HOLD cho đến khi có đủ traffic/synthetic checks.

### 4.2. Không retry vô hạn

Retry cần có:

- Số lần tối đa.
- Khoảng nghỉ giữa các lần thử.
- Backoff phù hợp.
- Điều kiện dừng sớm khi lỗi nghiêm trọng.
- Tính idempotent cho thao tác có side effect.
- Tổng deadline bao trùm tất cả retry.

Ví dụ cho phép tối đa hai lần retry query metrics bị lỗi tạm thời, mỗi lần cách nhau 30 giây. Nếu vẫn không có dữ liệu, chuyển sang Inconclusive/HOLD thay vì lặp mãi.

## 5. Giới hạn thời gian ở Kubernetes Deployment

Kubernetes Deployment cung cấp các trường giúp kiểm soát tiến độ và health, nhưng không phải mọi trường đều tự rollback.

### 5.1. progressDeadlineSeconds

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 6
  minReadySeconds: 15
  progressDeadlineSeconds: 300
  revisionHistoryLimit: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            timeoutSeconds: 2
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            timeoutSeconds: 2
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

- **progressDeadlineSeconds: 300**: nếu Deployment không có tiến triển trong khoảng thời gian quy định, controller có thể đặt condition Progressing=False với reason ProgressDeadlineExceeded.
- **minReadySeconds: 15**: Pod cần duy trì Ready trong 15 giây trước khi được xem là Available.
- **startupProbe**: cho phép ứng dụng khởi động chậm; ví dụ 24 lần kiểm tra, mỗi 5 giây, tạo cửa sổ khoảng 120 giây trước khi probe thất bại theo cấu hình.
- **readinessProbe**: kiểm tra khả năng nhận request; thất bại khiến Pod không được xem là endpoint sẵn sàng.
- **livenessProbe**: phát hiện tiến trình bị kẹt và có thể dẫn đến restart container.

Đặt progress deadline lớn hơn khoảng thời gian startup/readiness hợp lý, có tính đến scheduling, image pull, minReadySeconds và các lần thử lại dự kiến. Nếu đặt quá ngắn, rollout khỏe nhưng khởi động chậm có thể bị đánh dấu stalled; nếu quá dài, sự cố bị phát hiện muộn.

Đây là deadline cho **khoảng thời gian không có tiến triển được controller ghi nhận**, không phải hard timeout cho toàn bộ release. Nếu rollout liên tục có tiến triển nhỏ, tổng thời gian có thể dài hơn giá trị này. Vì vậy pipeline vẫn cần một release deadline tổng để giới hạn cả quá trình.

### 5.2. ProgressDeadlineExceeded không tự rollback

Kubernetes Deployment báo tiến độ không đạt hạn nhưng **không tự động quay về revision cũ** chỉ vì condition ProgressDeadlineExceeded xuất hiện. Người vận hành hoặc pipeline/controller bên ngoài cần quyết định:

- Giữ nguyên để điều tra.
- Sửa cấu hình và tiếp tục.
- Dùng manifest/revision đã biết tốt để rollback.
- Kích hoạt mitigation nếu dependency hoặc dữ liệu bị ảnh hưởng.

Điều này phải được đưa vào runbook và alert. Không coi việc nhìn thấy condition là bằng chứng ứng dụng đã được phục hồi.

### 5.3. Timeout của kubectl rollout status

~~~bash
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Tham số --timeout giới hạn thời gian lệnh client chờ kết quả. Khi timeout, lệnh kết thúc với lỗi chờ; **nó không tự hủy rollout trên cluster**. Deployment controller vẫn có thể tiếp tục hoạt động. Cần kiểm tra trạng thái thật và thực hiện pause/rollback riêng nếu cần.

### 5.4. Pause có thể chờ vô thời hạn

~~~bash
kubectl -n production rollout pause deployment/checkout
~~~

Pause là trạng thái do người vận hành chủ động đặt. Deployment hiện có vẫn phục vụ và controller không tự kết thúc pause sau một thời hạn chung. Với quy trình có manual gate, cần pipeline timeout, automation/watchdog hoặc quy ước owner/timebox để tránh bỏ quên release.

Ngoài ra, khi Deployment đang paused, không nên dựa vào progress deadline để kết thúc một bước chờ phê duyệt. Cần deadline riêng cho pause và quy định rõ khi hết hạn thì HOLD, RESUME hay rollback.

## 6. Thiết lập timeout cho health probe và shutdown

Timeout probe và rollout deadline có liên quan nhưng không thay thế nhau.

### 6.1. Startup probe

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
~~~

Cửa sổ kiểm tra tối đa xấp xỉ 120 giây (24 lần, chu kỳ 5 giây), nhưng thời gian thực còn phụ thuộc scheduling và cách kubelet thực hiện probe. Nếu ứng dụng cần 3 phút để khởi động, cần điều chỉnh theo dữ liệu thực tế thay vì tăng progress deadline một cách tùy tiện.

### 6.2. Readiness và liveness

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Readiness cần đủ nhanh để loại backend không khỏe khỏi traffic. Liveness không nên kiểm tra sâu mọi dependency bên ngoài; nếu DB có sự cố ngắn và tất cả Pod bị restart cùng lúc, hệ thống có thể rơi vào restart storm.

### 6.3. Graceful termination và drain

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
~~~

Khi Pod bị terminating, ứng dụng cần xử lý SIGTERM, ngừng nhận công việc mới và hoàn tất request trong giới hạn grace period. Nếu thời gian drain thực tế dài hơn grace period, request có thể bị cắt. Nếu đặt quá dài mà không có deadline, Pod terminating có thể giữ tài nguyên và làm rollout kéo dài.

Nên xác định:

- Timeout tối đa của request.
- Thời gian drain kết nối dài.
- Thời gian dừng consumer/scheduler.
- Thời gian ứng dụng shutdown.
- Hành vi khi hết grace period.
- Client retry có idempotent không.

## 7. Progressive Delivery với Argo Rollouts

Argo Rollouts cung cấp các bước Canary/Blue-Green, pause, analysis và các trường deadline chuyên dụng. Cần phân biệt các trường của Argo Rollouts CRD với Kubernetes Deployment; không sao chép trường Argo vào manifest Deployment thông thường.

### 7.1. Giới hạn tổng tiến độ Rollout

Ví dụ Rollout Canary:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 6
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  progressDeadlineAbort: true
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: canary
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
  strategy:
    canary:
      maxSurge: 1
      maxUnavailable: 0
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: checkout-health
        - setWeight: 20
        - pause:
            duration: 10m
        - setWeight: 50
        - pause:
            duration: 15m
        - setWeight: 100
~~~

- **progressDeadlineSeconds**: giới hạn thời gian Rollout được phép không có tiến triển.
- **progressDeadlineAbort: true**: với Argo Rollouts, cho phép tự abort khi progress deadline bị vượt theo hành vi của controller.
- **setWeight**: đặt tỷ lệ traffic Canary nếu traffic routing được tích hợp và cấu hình đúng.
- **pause.duration**: chờ một khoảng thời gian rồi tự tiếp tục bước tiếp theo nếu không có điều kiện dừng khác.

Các pause có duration tạo timebox cho soak. Nếu dùng pause không duration hoặc một bước chờ phê duyệt không có thời hạn, tiến trình có thể chờ thủ công vô thời hạn. Cần đặt timeout ở pipeline hoặc một cơ chế watchdog riêng.

progressDeadlineAbort là trường của Argo Rollouts, không phải của Kubernetes Deployment. Kiểm tra phiên bản CRD/controller đã cài và schema hỗ trợ trước khi áp dụng manifest.

### 7.2. AnalysisTemplate giới hạn số lần đo

Một AnalysisTemplate có thể giới hạn số lần đo và tần suất đo:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: checkout-health
  namespace: production
spec:
  metrics:
    - name: success-rate
      interval: 1m
      count: 5
      successCondition: result[0] >= 0.99
      failureCondition: result[0] < 0.95
      failureLimit: 1
      consecutiveErrorLimit: 2
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{app="checkout",version="canary",status!~"5.."}[5m]))
            /
            sum(rate(http_requests_total{app="checkout",version="canary"}[5m]))
~~~

Trong ví dụ, analysis lấy tối đa năm phép đo theo chu kỳ một phút. Cần kiểm tra thêm số lượng request tối thiểu trong query; nếu traffic thấp, kết quả có thể không đại diện. Ngưỡng 99%/95% chỉ là ví dụ minh họa, phải được thay bằng guardrail theo SLO của dịch vụ.

Rollout step ở mục 7.1 gọi AnalysisTemplate bằng tên checkout-health. Trong lab cần apply AnalysisTemplate trước hoặc cùng lúc với Rollout để controller có thể tạo AnalysisRun. Nếu AnalysisTemplate không tồn tại hoặc provider không truy cập được, analysis không thể được xem là PASS.

- **count** giới hạn số phép đo.
- **interval** xác định khoảng cách giữa các phép đo.
- **successCondition** xác định điều kiện thành công.
- **failureCondition** xác định điều kiện thất bại.
- **failureLimit** giới hạn số lần đo thất bại được chấp nhận.
- **consecutiveErrorLimit** giới hạn số lỗi liên tiếp từ provider.

Analysis không nên chạy mãi. Nếu query không có mẫu, provider mất kết nối hoặc kết quả không xác định, cần policy rõ ràng cho Inconclusive, giới hạn retry và escalation. Không được coi query không trả dữ liệu là success.

### 7.3. Manual pause có timeout

Nếu cần người vận hành phê duyệt sau khi Canary đạt 20%, có thể dùng pause không duration, nhưng phải gắn với deadline ngoài controller:

~~~yaml
steps:
  - setWeight: 20
  - pause: {}
~~~

- Pipeline mở approval task và ghi thời điểm bắt đầu.
- Approval task có thời hạn, ví dụ 15 phút.
- Khi hết hạn, pipeline phát cảnh báo và chuyển release sang trạng thái HOLD/ABORT theo policy.
- Người phê duyệt chọn promote hoặc abort; không để task pending vô thời hạn.
- Nếu pipeline bị hủy, watchdog phải kiểm tra Rollout còn paused hay không và thông báo owner.

Không nên để hai hệ thống cùng tự động resume/abort mà không có một nguồn quyết định duy nhất. Điều phối phải có ownership rõ ràng và thao tác idempotent.

Với Kubernetes Deployment thông thường, các lệnh pause/resume là:

~~~bash
kubectl -n production rollout pause deployment/checkout
kubectl -n production get deployment checkout
kubectl -n production rollout resume deployment/checkout
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Các lệnh này không thay thế traffic control hoặc approval deadline. Với Argo Rollouts, dùng cơ chế promote/abort của Rollout và pipeline đang quản lý release; không giả định lệnh dành cho Deployment áp dụng giống hệt cho custom resource.

### 7.4. Blue-Green với thời gian preview

Với chiến lược Blue-Green của Argo Rollouts, có thể giữ preview để kiểm tra trước khi promote:

~~~yaml
strategy:
  blueGreen:
    activeService: checkout-active
    previewService: checkout-preview
    autoPromotionEnabled: false
    scaleDownDelaySeconds: 60
    previewReplicaCount: 2
~~~

- activeService trỏ tới phiên bản đang phục vụ.
- previewService trỏ tới ReplicaSet mới để kiểm tra trước promotion.
- autoPromotionEnabled false yêu cầu promotion thủ công.
- scaleDownDelaySeconds trì hoãn scale down ReplicaSet cũ sau khi chuyển active service, giúp các thành phần định tuyến cập nhật.

Cấu hình trên yêu cầu promotion thủ công. Nếu muốn tự động promotion sau một khoảng thời gian, cấu hình auto-promotion theo phiên bản Argo Rollouts đang dùng (bao gồm autoPromotionSeconds nếu controller hỗ trợ) và đặt thời hạn ở pipeline để tránh hai bộ hẹn giờ mâu thuẫn. scaleDownDelaySeconds chỉ trì hoãn scale down ReplicaSet cũ sau khi chuyển active service, không phải rollback retention window dài hạn. Nếu muốn giữ Blue nhiều giờ hoặc qua chu kỳ nghiệp vụ, cần chính sách retention riêng; không dùng trường delay ngắn để thay thế.

## 8. Đặt timeout cho từng bước Canary

Một tiến trình Canary cần xác định thời gian tối đa ở từng mức traffic và điều kiện đủ dữ liệu.

Ví dụ kế hoạch:

| Bước | Traffic mới | Soak dự kiến | Deadline bước | Guardrail |
| --- | ---: | ---: | ---: | --- |
| Baseline | 0% | 5 phút | 8 phút | Metric nền đủ mẫu |
| Canary 1 | 5% | 5 phút | 10 phút | Error, latency và nghiệp vụ |
| Canary 2 | 20% | 10 phút | 15 phút | Đủ request theo endpoint |
| Canary 3 | 50% | 10 phút | 15 phút | Capacity và dependency ổn định |
| Promote | 100% | 15 phút | 20 phút | SLO và business metric |
| Retention | 100% | Theo chính sách | Có deadline riêng | Rollback còn khả dụng |

Tỷ lệ và thời gian chỉ là ví dụ. Dịch vụ ít traffic có thể cần soak lâu hơn; dịch vụ có request volume cao có thể đủ mẫu sớm hơn nhưng vẫn cần bao phủ peak và nghiệp vụ.

### 8.1. Tính đủ mẫu trước khi promote

Không chỉ đợi hết 5 phút. Điều kiện promote nên bao gồm:

- Đã qua thời gian quan sát tối thiểu.
- Có số request tối thiểu theo version.
- Không có lỗi nghiêm trọng.
- Error rate và latency đạt guardrail.
- Metric nghiệp vụ không suy giảm.
- Provider metrics đang trả dữ liệu mới, không phải sample cũ.
- Không có alert hoặc incident đang mở liên quan đến release.

Nếu hết deadline nhưng chưa đủ mẫu, kết quả là Inconclusive/HOLD; không tự động promote chỉ vì timer kết thúc.

### 8.2. Giới hạn số lần tăng traffic

Mỗi bước chỉ được promote một lần sau khi PASS. Tránh logic tự động tăng traffic lặp khi pipeline retry. Ghi lại current weight, release revision và step index để automation có thể resume an toàn sau khi worker/pipeline restart.

### 8.3. Không dùng traffic weight làm đại diện tuyệt đối cho người dùng

5% traffic không nhất thiết là 5% người dùng hoặc 5% CPU. Sticky session, connection reuse, request size, tenant skew và routing algorithm có thể làm tải lệch. Timeout và guardrail cần theo dõi cả tỷ lệ request thực tế, số người dùng/cohort và saturation.

## 9. Cơ chế chống triển khai bị treo

Timeout là một lớp. Cần thêm các cơ chế phát hiện và phục hồi khi controller, pipeline hoặc approval task không còn tiến triển.

### 9.1. Watchdog và heartbeat

Watchdog theo dõi các trạng thái như:

- Release đang chạy lâu hơn deadline tổng.
- Không có thay đổi step index hoặc replica progress trong thời gian quy định.
- AnalysisRun ở trạng thái Running quá lâu.
- Approval pending quá hạn.
- Rollout paused nhưng không có owner hoặc ticket đang hoạt động.
- Traffic switch đã bắt đầu nhưng không hội tụ.
- Rollback đang chạy nhưng không đạt readiness trong deadline.

Heartbeat nên chứa release ID, controller status, step hiện tại, thời điểm cập nhật cuối, traffic weight và người chịu trách nhiệm. Watchdog không nên chỉ kiểm tra tiến trình còn sống; cần kiểm tra tiến độ có thay đổi hay không.

### 9.2. Lock và lease có thời hạn

Pipeline thường dùng concurrency lock để tránh hai release cùng thay đổi một dịch vụ. Nếu runner chết nhưng lock không được giải phóng, release sau có thể bị chặn.

Thiết kế lock nên có:

- Owner/release ID.
- Thời điểm tạo và thời hạn lease.
- Heartbeat gia hạn khi tiến trình còn hoạt động.
- Cơ chế thu hồi lock stale sau khi xác minh không còn thao tác đang chạy.
- Idempotency và fencing token nếu có nguy cơ hai runner cùng thao tác.

Không xóa lock chỉ vì nó cũ. Trước tiên xác minh controller hoặc pipeline gốc đã dừng và không còn tác vụ mutation đang thực thi.

### 9.3. Retry có giới hạn và backoff

- Retry lỗi mạng hoặc provider tạm thời.
- Không retry lỗi dữ liệu, quyền truy cập hoặc schema sai vô hạn.
- Dùng exponential backoff và jitter để tránh nhiều worker cùng retry.
- Đặt max attempts và tổng deadline.
- Đảm bảo thao tác lặp không tạo side effect trùng.
- Sau retry cuối, chuyển sang trạng thái rõ ràng và báo owner.

### 9.4. Cleanup và giải phóng trạng thái

Khi pipeline bị hủy hoặc timeout:

- Kiểm tra Rollout/Deployment có đang paused không.
- Kiểm tra traffic weight đang ở mức nào.
- Kiểm tra phiên bản nào đang nhận request.
- Giữ backend ổn định và không xóa tài nguyên cần rollback.
- Giải phóng lock sau khi xác minh controller đã ở trạng thái an toàn.
- Lưu log, analysis result, release ID và nguyên nhân timeout.
- Gửi cảnh báo cho owner và tạo bước xử lý tiếp theo.

Cleanup phải idempotent và không tự động xóa môi trường cũ khi trạng thái traffic không rõ ràng.

## 10. Phát hiện stuck bằng metric và alert

Một số tín hiệu hữu ích:

| Tín hiệu | Điều kiện cảnh báo minh họa | Hành động |
| --- | --- | --- |
| Deployment progress | Không có progress trước deadline | Cảnh báo và kiểm tra Pod/ReplicaSet |
| Rollout paused | Pause vượt thời hạn approval | Escalate owner, giữ traffic hiện tại |
| AnalysisRun | Running vượt ngân sách analysis | Kiểm tra provider/query, chuyển Inconclusive |
| Canary weight | Không đổi step trong thời gian tối đa | Kiểm tra controller, traffic routing và approval |
| Pod readiness | Pod mới không Ready trước startup budget | Chẩn đoán probe, scheduling, image |
| Traffic propagation | Route chưa hội tụ trước deadline | Giữ backend cũ, kiểm tra dataplane |
| Rollback | Không phục hồi trong RTO | Escalate, mitigation hoặc forward fix |
| Pipeline | Job chạy vượt max runtime | Hủy job có kiểm soát, kiểm tra lock và trạng thái release |

Cảnh báo cần mang đủ ngữ cảnh để người trực hành động: service, environment, release ID, revision, step, traffic weight, elapsed time, deadline, trạng thái stable/canary và liên kết dashboard/log.

Không tạo alert chỉ dựa vào một timeout mà không có runbook. Mỗi alert quan trọng cần có owner, severity và hướng dẫn bước đầu.

## 11. Quy trình xử lý khi release bị treo

### Bước 1 — Xác định trạng thái thực

- Lấy trạng thái Deployment/Rollout và controller condition.
- Xác định step hiện tại, traffic weight và phiên bản nhận request.
- Kiểm tra Pod/ReplicaSet, AnalysisRun, pipeline job và approval task.
- Ghi thời điểm tiến độ cuối cùng.

### Bước 2 — Giữ trạng thái an toàn

- Không tăng traffic.
- Không xóa backend stable hoặc preview.
- Nếu Canary đang ở tỷ lệ nhỏ, giữ nguyên hoặc đưa về stable theo severity.
- Nếu route không rõ, giữ maintenance hoặc chuyển sang backend đã xác minh.
- Pause rollout khi cần ngăn controller tiếp tục tiến độ.

### Bước 3 — Phân loại nguyên nhân

| Nguyên nhân | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Capacity | Pod Pending, quota thiếu | Điều chỉnh capacity hoặc rollout budget |
| Startup/health | Probe timeout, CrashLoop | Kiểm tra ứng dụng và probe |
| Analysis | Query lỗi, không đủ mẫu | Kiểm tra provider, query và sample |
| Manual gate | Không ai approve | Escalate owner, hết hạn theo policy |
| Routing | Weight đổi nhưng traffic chưa hội tụ | Kiểm tra Gateway/service mesh/LB |
| Controller | Không cập nhật step/condition | Kiểm tra controller logs và version |
| Pipeline | Runner chết, lock stale | Xác minh job, thu hồi lock an toàn |
| Data/dependency | DB lock, queue lag, schema mismatch | Mitigate dependency hoặc forward fix |

### Bước 4 — Quyết định

- **RESUME:** nguyên nhân đã được sửa và điều kiện tiếp tục đạt.
- **HOLD:** cần thêm bằng chứng nhưng hệ thống đang ở trạng thái an toàn.
- **ABORT:** lỗi nghiêm trọng hoặc không thể phục hồi trong deadline.
- **FORWARD FIX:** rollback không an toàn do dữ liệu hoặc migration.
- **ESCALATE:** hết deadline nhưng chưa đủ thông tin để hành động tự động.

### Bước 5 — Xác minh và đóng incident

- Kiểm tra traffic thực tế và endpoint.
- Kiểm tra error rate, latency và nghiệp vụ.
- Xác minh rollback/mitigation đã hoàn tất.
- Lưu release state, logs, analysis results và timeline.
- Giải phóng lock, kết thúc approval task và thông báo owner.
- Chỉ đóng incident khi dịch vụ ổn định và dữ liệu đã được kiểm tra.

## 12. Bài thực hành Kubernetes và Argo Rollouts

### Mục tiêu

- Cấu hình progress deadline và probe budget.
- Tạo Canary có các bước pause/analysis có thời hạn.
- Mô phỏng AnalysisRun không đủ dữ liệu.
- Mô phỏng Pod không Ready và rollout stalled.
- Xử lý manual pause quá hạn.
- Xác minh rollback và cleanup.

### Điều kiện lab

- Kubernetes cluster thử nghiệm và kubectl.
- Argo Rollouts controller/CRD tương thích với manifest.
- Prometheus hoặc metric provider thử nghiệm.
- Ứng dụng demo có metric gắn version.
- Namespace demo-progressive.
- Không chạy các thử nghiệm tạo lỗi hoặc auto-abort trên production.

### Thực hành A — Pod khởi động quá thời hạn

1. Tạo Deployment/Rollout với startup probe cho phép 120 giây.
2. Dùng image lab khởi động chậm hoặc endpoint startup không đạt.
3. Đặt progress deadline nhỏ hơn thời gian khởi động dự kiến để quan sát condition stalled trong lab.
4. Kiểm tra Pod events, logs, probe status và controller condition.
5. Điều chỉnh budget theo thời gian thực tế, không chỉ tăng deadline để che lỗi.
6. Khôi phục image tốt và xác minh readiness.

### Thực hành B — Canary analysis có giới hạn

1. Tạo AnalysisTemplate có count 5, interval 1 phút và guardrail theo version.
2. Triển khai Canary với bước 5% và pause 5 phút.
3. Gửi đủ request thử nghiệm để query có mẫu.
4. Mô phỏng query không có dữ liệu và xác nhận kết quả không được xem là PASS.
5. Sửa metric provider/query, chạy lại theo số retry đã định.
6. Chỉ promote lên 20% khi analysis đạt và đủ mẫu.

### Thực hành C — Manual approval timeout

1. Tạo bước pause không duration sau Canary 20%.
2. Pipeline mở approval task với deadline 10 phút.
3. Không approve trong lab; quan sát watchdog cảnh báo.
4. Xác nhận policy chuyển release sang HOLD hoặc ABORT như thiết kế.
5. Kiểm tra traffic vẫn ở mức an toàn và lock không bị giữ vô hạn.
6. Hoàn tất cleanup và ghi lại người nhận escalation.

### Thực hành D — Rollback timeout

1. Mô phỏng phiên bản mới có readiness fail.
2. Kích hoạt abort/rollback theo policy.
3. Đo thời gian từ lúc abort đến khi stable endpoint phục vụ lại.
4. Tạo tình huống rollback vượt RTO; xác nhận alert escalation và mitigation.
5. Kiểm tra dữ liệu, route, lock và trạng thái controller trước khi đóng incident.

### Nhật ký lab

| Mốc | Step | Elapsed | Deadline | Traffic | Trạng thái | Hành động |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Start | Pre-flight | 2m | 5m | 0% | PASS | Bắt đầu |
| Deploy | Pod startup | 1m | 3m | 0% | PASS | Chờ Ready |
| Canary | 5% | 5m | 10m | 5% | PASS/HOLD | Đủ mẫu? |
| Analysis | Metric check | 5m | 8m | 5% | PASS/INCONCLUSIVE | Promote hoặc giữ |
| Approval | Manual gate | 10m | 10m | 20% | TIMEOUT | Escalate/Abort |
| Recovery | Rollback | 6m | 10m | 0% | PASS | Verify stable |

Các mốc là dữ liệu minh họa. Khi thực hành, ghi timestamp thực, timezone, release ID và kết quả từng lần đo.

## 13. Runbook ngắn: chống stuck release

**Trước khi bắt đầu**

- Xác định timeout cho startup, readiness, rollout, analysis, pause, traffic shift, soak, pipeline và rollback.
- Đặt release deadline tổng và dành thời gian cho rollback.
- Kiểm tra metric provider, query, sample size và dashboard.
- Xác định owner cho từng gate và escalation khi quá hạn.
- Xác nhận automation có thể pause/abort/resume và thao tác idempotent.

**Trong release**

- Theo dõi step index, traffic weight, ReplicaSet và elapsed time.
- Không promote nếu chưa đủ mẫu.
- Cảnh báo khi pause hoặc analysis vượt deadline.
- Giữ backend stable và artifact cũ trong thời hạn retention.
- Ghi lại mọi quyết định và thay đổi traffic.

**Khi timeout**

- Kiểm tra trạng thái thật của controller; không giả định client timeout đã hủy rollout.
- Giữ traffic ở trạng thái an toàn.
- Phân loại FAIL, INCONCLUSIVE hay STALLED.
- Retry giới hạn nếu lỗi tạm thời; không retry vô hạn.
- Resume, abort hoặc forward fix theo policy và người có quyền.
- Xác minh phục hồi, dữ liệu và lock trước khi kết thúc.

**Sau release**

- Xác nhận complete và qua soak.
- Dọn các AnalysisRun/job/log tạm theo retention.
- Giải phóng lock và approval task.
- Ghi lại timeout thực tế để hiệu chỉnh ngân sách lần sau.
- Giữ rollback artifact và tài nguyên cũ theo chính sách.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đặt timeout cho pipeline | Rollout có thể vẫn chạy sau khi client job timeout | Kiểm tra trạng thái controller và có cleanup |
| Coi ProgressDeadlineExceeded là auto-rollback | Deployment Kubernetes không tự quay về revision cũ | Tạo runbook/automation riêng |
| Pause không có deadline | Release chờ người phê duyệt vô hạn | Timebox approval và watchdog |
| Promote khi timer kết thúc dù thiếu mẫu | Đánh giá sai sức khỏe Canary | Kết hợp thời gian và sample threshold |
| Retry query metrics vô hạn | Analysis không bao giờ kết thúc | Max attempts, backoff và total deadline |
| Coi mất metrics là không có lỗi | Canary có thể đang lỗi nhưng không được quan sát | Inconclusive/HOLD hoặc fail-closed theo policy |
| Đặt progress deadline quá ngắn | Rollout khỏe nhưng startup chậm bị đánh dấu stalled | Tính startup, scheduling và minReadySeconds |
| Đặt deadline quá dài | Sự cố kéo dài, giữ tài nguyên | Dựa vào SLO, RTO và thời gian thực tế |
| Dùng scaleDownDelaySeconds làm retention | Blue bị thu hồi trước khi qua chu kỳ nghiệp vụ | Quản lý retention window riêng |
| Timeout nhưng không giải phóng lock | Release sau bị chặn | Lease, heartbeat và stale-lock recovery |
| Tự động abort mọi timeout | Có thể rollback sai khi chỉ thiếu telemetry | Policy theo loại timeout và severity |
| Không dành thời gian rollback | Hết maintenance window nhưng dịch vụ chưa phục hồi | Reserve recovery budget trước GO |

## 15. Tự kiểm tra kiến thức

1. Phân biệt progressDeadlineSeconds với kubectl rollout status --timeout.
2. Khi Deployment Kubernetes báo ProgressDeadlineExceeded, nó có tự rollback không?
3. Vì sao một bước pause không duration có thể làm Canary chờ vô hạn?
4. Nếu AnalysisRun không có metric do Prometheus mất kết nối, kết quả có nên được xem là PASS không?
5. Một Pod cần 100 giây startup, minReadySeconds là 15 giây. Vì sao progress deadline 60 giây có thể quá ngắn?
6. Vì sao cần release deadline tổng ngoài deadline của từng bước?
7. Khi nào timeout nên dẫn đến HOLD thay vì ABORT?
8. Vì sao pipeline job timeout không đồng nghĩa controller đã dừng rollout?
9. Watchdog cần theo dõi những tín hiệu nào ngoài việc process còn sống?
10. Vì sao scaleDownDelaySeconds không thay thế rollback retention window?

**Gợi ý đối chiếu:** (1) một là deadline tiến độ phía controller, một là thời gian client chờ; (2) không; (3) không có duration hoặc automation để tiếp tục; (4) không, đó là Inconclusive/HOLD theo policy; (5) còn startup, scheduling, image pull và thời gian giữ Ready; (6) retry và pause có thể cộng dồn khiến release vượt giới hạn; (7) khi thiếu dữ liệu hoặc lỗi tạm thời nhưng trạng thái vẫn an toàn; (8) job client có thể kết thúc trong khi controller tiếp tục hoạt động; (9) step index, last progress, traffic weight, analysis, approval, controller condition và elapsed time; (10) scaleDownDelaySeconds chỉ trì hoãn scale down ngắn sau chuyển route, retention còn phải bao phủ soak và chu kỳ nghiệp vụ.

---

**Nguyên tắc vận hành:** mỗi bước progressive delivery phải có deadline, điều kiện thành công và hành động khi hết hạn. Kết hợp timeout với metric đủ mẫu, owner rõ ràng, watchdog, retry có giới hạn và ngân sách rollback để release không bị treo hoặc tự động tiếp tục trong trạng thái chưa an toàn.
