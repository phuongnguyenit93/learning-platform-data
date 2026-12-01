# Tránh kiểm tra phụ thuộc quá sâu làm nhiều instance đồng thời mất sẵn sàng

Health check giúp nền tảng biết một instance đã khởi động, có thể nhận traffic hay cần được khởi động lại. Tuy nhiên, nếu readiness probe kiểm tra sâu mọi dependency như database, cache, queue, identity provider và API bên ngoài, một sự cố ở dependency dùng chung có thể khiến tất cả instance đồng thời báo NotReady. Load balancer sau đó loại toàn bộ instance khỏi endpoint, dù một số request vẫn có thể được phục vụ, cache vẫn đọc được hoặc ứng dụng có thể trả degraded response an toàn. Nếu liveness cũng phụ thuộc vào các dịch vụ bên ngoài, kubelet còn có thể restart hàng loạt container trong lúc dependency đang phục hồi, tạo thêm tải và kéo dài outage.

Trong triển khai Recreate, Rolling Update, Blue-Green hoặc Canary, health check ảnh hưởng trực tiếp tới quyết định giữ Pod, đưa Pod vào Service và tiến độ rollout. Vì vậy, cần phân biệt **process còn sống**, **instance đã khởi tạo xong**, **instance có thể nhận traffic** và **dependency đang khỏe**. Mỗi tín hiệu có mục đích khác nhau; không nên gộp tất cả vào một endpoint probe duy nhất.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt startup, liveness và readiness probe trong Kubernetes.
2. Giải thích vì sao kiểm tra dependency quá sâu có thể tạo hiệu ứng nhiều instance cùng NotReady hoặc restart đồng loạt.
3. Thiết kế health endpoint nhẹ, nhanh, có timeout và phản ánh đúng khả năng phục vụ của instance.
4. Tách health của process, readiness cục bộ và tình trạng dependency thành các tín hiệu riêng.
5. Dùng cache trạng thái, timeout, circuit breaker, hysteresis và failure threshold để tránh flapping.
6. Kết hợp probe với Deployment rollout, `maxUnavailable`, `maxSurge`, `minReadySeconds` và PodDisruptionBudget đúng phạm vi.
7. Kiểm thử hành vi khi database/cache/queue hoặc dịch vụ ngoài gặp sự cố mà không làm mất toàn bộ capacity.

## 1. Health check đang trả lời câu hỏi nào?

### 1.1. Ba trạng thái khác nhau

| Tín hiệu | Câu hỏi | Khi thất bại, Kubernetes làm gì? | Ví dụ |
| --- | --- | --- | --- |
| **Startup probe** | Ứng dụng đã hoàn tất khởi tạo chưa? | Chưa đạt ngưỡng thì container bị restart; trong thời gian startup probe chưa thành công, liveness/readiness chưa được thực thi | Đợi load model, warm local cache, đọc config và mở listener |
| **Liveness probe** | Process còn hoạt động và có thể tiếp tục chạy không? | Khi vượt `failureThreshold`, kubelet restart container | Event loop bị deadlock, process không phản hồi health endpoint |
| **Readiness probe** | Instance hiện có thể nhận traffic mới không? | Khi thất bại, Pod bị đánh dấu không sẵn sàng và không được chọn làm endpoint Service thông thường | Instance đang drain, chưa nạp xong config bắt buộc hoặc chưa mở listener |

Readiness failure không tự restart container. Liveness failure có thể restart container. Startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness kiểm tra quá sớm. Chọn sai loại probe có thể biến một lỗi dependency tạm thời thành restart loop hoặc làm mất toàn bộ endpoint.

### 1.2. Process sống không đồng nghĩa phục vụ được mọi chức năng

Một process có thể còn sống khi database đang lỗi. Ứng dụng có thể vẫn:

- Trả health/status và metadata từ local memory.
- Phục vụ endpoint không cần database.
- Trả dữ liệu cache đã có theo chính sách stale-while-revalidate.
- Nhận request nhưng fail-fast có kiểm soát cho thao tác cần database.
- Tiếp tục phục vụ route khác trong khi một dependency riêng lẻ bị suy giảm.

Ngược lại, process vẫn chạy nhưng event loop bị kẹt, listener không nhận kết nối hoặc thread pool cạn thì instance có thể không còn phục vụ được. Vì vậy, liveness nên tập trung vào khả năng tiếp tục vận hành của process; readiness phản ánh khả năng nhận traffic theo hợp đồng dịch vụ.

### 1.3. Health check không phải bài kiểm tra tổng thể hệ thống

Một endpoint `/health` gọi đồng thời database, cache, queue, DNS, identity provider và mọi API ngoài sẽ đo tình trạng của cả dependency graph. Nó có thể hữu ích cho trang chẩn đoán hoặc synthetic monitoring, nhưng không nhất thiết là tín hiệu phù hợp để quyết định một Pod có bị loại khỏi Service hay restart.

Probe được kubelet gọi thường xuyên trên từng Pod. Nếu mỗi lần probe tạo nhiều request downstream, chính health check có thể làm dependency quá tải khi đang gặp sự cố. Health endpoint phải có chi phí thấp, timeout ngắn và không tạo side effect.

## 2. Vì sao kiểm tra dependency quá sâu gây mất sẵn sàng đồng loạt?

### 2.1. Hiệu ứng domino

Giả sử một dịch vụ có 20 Pod. Readiness endpoint của mỗi Pod thực hiện `SELECT 1` tới cùng database và yêu cầu truy vấn thành công trong 500 ms. Database bắt đầu quá tải, thời gian phản hồi tăng lên 2 giây. Cả 20 Pod đều fail readiness trong một vài chu kỳ. Service không còn endpoint sẵn sàng, request bị lỗi hoặc chuyển sang một cụm khác. Trong lúc đó, database vẫn có thể xử lý một phần truy vấn, cache vẫn hoạt động và ứng dụng vẫn có thể phục vụ một số route.

Nếu liveness cũng gọi database, kubelet có thể restart nhiều Pod. Các Pod khởi động lại cùng lúc, mở connection pool mới và warm cache, làm database chịu thêm tải. Khi database phục hồi, các Pod lại có thể đồng loạt chuyển Ready, tạo một đợt traffic mới và tiếp tục gây quá tải.

```mermaid
flowchart TD
    A[Database dùng chung chậm] --> B[Readiness probe gọi DB ở mọi Pod]
    B --> C[20 Pod cùng timeout]
    C --> D[Tất cả Pod NotReady]
    D --> E[Service mất endpoint]
    A --> F[Nếu liveness cũng gọi DB]
    F --> G[Container restart hàng loạt]
    G --> H[Connection storm và cache warm-up]
    H --> A
```

### 2.2. Sự cố dependency bị khuếch đại thành sự cố ứng dụng

Một dependency có thể chỉ suy giảm một phần, nhưng probe sâu áp cùng một tiêu chí cho mọi instance. Khi tất cả Pod phụ thuộc cùng database hoặc identity provider, kết quả probe có tương quan cao: chúng cùng thất bại gần như một lúc. Việc loại hết Pod khỏi Service không làm dependency khỏe hơn; nó chỉ loại bỏ các instance còn có thể xử lý một phần traffic.

### 2.3. Health check có thể tạo tải đúng lúc hệ thống yếu nhất

Nếu mỗi Pod có 4 dependency và probe chạy mỗi 5 giây, 100 Pod có thể tạo ra hàng chục request kiểm tra downstream mỗi giây. Khi dependency đang quá tải, probe tiếp tục tạo request, retry hoặc mở thêm connection. Nếu mỗi lần probe lại chạy query nặng hoặc kiểm tra cả cluster, tải phụ càng lớn.

Không nên để health check:

- Chạy truy vấn scan bảng hoặc truy vấn nghiệp vụ nặng.
- Gọi tuần tự nhiều API bên ngoài với timeout dài.
- Retry nhiều lần trong một lần probe.
- Tạo record, publish message hoặc gửi email để “thử” dependency.
- Mở connection mới không giới hạn mỗi lần được gọi.
- Trả NotReady chỉ vì một dependency optional không phản hồi.

## 3. Thiết kế từng loại probe

### 3.1. Startup probe: bảo vệ giai đoạn khởi động

Startup probe phù hợp khi ứng dụng cần thời gian khởi tạo dài hoặc không ổn định theo kích thước dữ liệu/model. Trong khi startup probe chưa thành công, Kubernetes chưa chạy liveness và readiness probe cho container đó. Điều này giúp tránh liveness restart container chỉ vì ứng dụng chưa hoàn tất startup.

Startup check nên xác minh những bước local cần thiết để process thực sự bắt đầu phục vụ, ví dụ:

- Config bắt buộc đã parse và validate.
- Listener đã bind thành công.
- Các module bắt buộc đã khởi tạo.
- Local state/model cần thiết đã load.
- Worker đã kết nối broker nếu chức năng consumer là mục đích chính và policy yêu cầu kết nối đó trước khi nhận task.

Không nhất thiết phải chờ mọi dịch vụ ngoài khỏe mới đánh dấu startup thành công. Nếu một API ngoài tạm thời lỗi nhưng ứng dụng vẫn khởi động và có thể fail-fast/degrade cho các request phụ thuộc API đó, startup không nên bị kéo dài vô hạn.

### 3.2. Liveness: kiểm tra process có thể tiếp tục chạy

Liveness nên tập trung vào tình trạng nội bộ của process:

- Event loop hoặc main loop vẫn tiến triển.
- Health handler phản hồi trong thời gian ngắn.
- Process không ở trạng thái deadlock hoặc fatal internal failure.
- Thành phần nội bộ thiết yếu chưa bị hỏng theo cách không thể tự phục hồi.

Tránh kiểm tra database, Redis, queue, DNS hoặc API ngoài trong liveness. Nếu database mất kết nối, restart mọi Pod thường không sửa được database; nó chỉ tạo thêm connection và startup load. Nếu process vẫn sống nhưng một dependency lỗi, dùng timeout, circuit breaker và xử lý lỗi ở request path.

Liveness endpoint không nên phụ thuộc vào thread pool đang xử lý request nghiệp vụ nếu thread pool đó có thể đầy do tải. Dành một execution path nhẹ cho health handler để probe có thể phân biệt process bị kẹt với process đang bận.

### 3.3. Readiness: instance có nên nhận request mới không?

Readiness cần phản ánh khả năng phục vụ traffic mới của instance, không phải tình trạng hoàn hảo của toàn bộ hệ thống. Các điều kiện cục bộ thường phù hợp:

- Startup đã hoàn tất.
- Listener và router nội bộ sẵn sàng.
- Config bắt buộc hợp lệ.
- Instance không ở trạng thái drain/termination.
- Thread/connection pool thiết yếu chưa bị đóng hoặc hỏng không thể phục hồi.
- Có đủ local state để thực hiện những request mà service cam kết nhận.

Có thể cân nhắc một số dependency bắt buộc nếu thiếu chúng thì instance không thể xử lý bất kỳ request quan trọng nào một cách an toàn. Tuy nhiên, trước khi đưa dependency vào readiness, cần trả lời:

1. Dependency này có thực sự cần cho phần lớn traffic của service không?
2. Có thể phục vụ một phần request hoặc degraded mode khi dependency lỗi không?
3. Tình trạng dependency được đo riêng và cache lại với timeout ngắn chưa?
4. Nếu mọi Pod cùng NotReady, hậu quả có tệ hơn việc giữ endpoint và fail-fast từng request không?
5. Có cách cô lập một nhóm instance hoặc route thay vì loại toàn bộ service không?

Nếu dependency là điều kiện cứng và service không thể phục vụ an toàn khi dependency không sẵn sàng, readiness có thể phản ánh điều đó. Nhưng cần tránh để probe tạo ra tải hoặc đồng loạt flapping; đặt ngưỡng, hysteresis và kế hoạch fallback rõ ràng.

### 3.4. Dependency health: tín hiệu chẩn đoán riêng

Tạo endpoint hoặc metric riêng để hiển thị trạng thái dependency, ví dụ `/internal/health/dependencies` hoặc dashboard:

| Dependency | Tín hiệu cần theo dõi | Có nên đưa thẳng vào liveness? | Readiness cần cân nhắc |
| --- | --- | --- | --- |
| Primary database | Connection pool, query latency, error rate, replication/write status | Không | Chỉ nếu service không thể phục vụ an toàn bất kỳ luồng quan trọng nào khi DB lỗi |
| Cache | Hit rate, timeout, eviction, cluster state | Không | Thường không nếu có fallback DB hoặc stale cache; cân nhắc khi cache là nguồn dữ liệu bắt buộc |
| Queue/broker | Connectivity, publish/consume lag, auth | Không | Với API producer, có thể vẫn nhận request nếu có outbox; với worker consumer, cần policy riêng |
| Identity provider | Token validation dependency, JWKS freshness, auth latency | Không | Nếu đã cache key/token và có thể xác minh an toàn, không nhất thiết loại mọi Pod |
| External API | Timeout, rate limit, circuit state | Không | Thường xử lý theo route/request, không loại toàn bộ instance |
| Object storage | Read/write latency, permission, quota | Không | Chỉ ảnh hưởng chức năng cần object storage; có thể route/degrade theo chức năng |

Endpoint dependency nên giới hạn quyền truy cập nội bộ, không tiết lộ host, credential, connection string hoặc chi tiết nhạy cảm cho người dùng bên ngoài. Có thể trả trạng thái tổng quát và mã lỗi an toàn.

## 4. Tách probe khỏi dependency check sâu

### 4.1. Local readiness và cached dependency state

Thay vì mỗi lần kubelet gọi readiness lại truy vấn mọi dependency, ứng dụng có thể chạy một health observer nền với tần suất giới hạn. Observer dùng timeout ngắn, cập nhật snapshot trạng thái và readiness handler chỉ đọc snapshot cùng trạng thái nội bộ.

Ví dụ:

```text
background observer (mỗi 10 giây, có jitter):
    kiểm tra dependency quan trọng với timeout ngắn
    cập nhật trạng thái gần nhất + timestamp
    không retry nhiều lần trong một chu kỳ

readiness endpoint:
    nếu startup chưa xong hoặc đang draining: NOT_READY
    nếu local server/pool thiết yếu bị lỗi: NOT_READY
    nếu dependency snapshot quá cũ: áp dụng policy stale-state
    nếu dependency lỗi nhưng service có degraded mode: READY_DEGRADED
    nếu dependency lỗi và không thể phục vụ an toàn: NOT_READY theo ngưỡng
```

Đây là pseudocode, không phải cấu hình bắt buộc. Snapshot phải có timestamp và trạng thái stale; không được dùng mãi kết quả khỏe cũ khi observer đã chết. Dùng jitter để tránh mọi Pod gọi dependency cùng thời điểm và giới hạn tổng số probe theo cluster.

### 4.2. Timeout ngắn và ngân sách thời gian

Health endpoint cần trả lời nhanh hơn `timeoutSeconds` của probe. Nếu probe timeout sau 1 giây, không nên để readiness handler chờ database 5 giây. Dependency check nền phải có timeout riêng và tổng thời gian bị giới hạn.

Tránh retry lồng nhau. Ví dụ health handler gọi SDK có 3 retry, mỗi lần timeout 2 giây, có thể mất nhiều giây và tạo thêm request. Dùng một lần kiểm tra ngắn, cache kết quả và để circuit breaker điều khiển retry ở request path.

### 4.3. Hysteresis để tránh flapping

Hysteresis yêu cầu trạng thái lỗi hoặc khỏe duy trì qua một số lần quan sát trước khi đổi trạng thái. Ví dụ:

- Chỉ chuyển NotReady nếu dependency bắt buộc thất bại 3 lần liên tiếp hoặc lỗi kéo dài hơn 15 giây.
- Chỉ chuyển Ready lại sau 2 lần kiểm tra thành công và local pool đã ổn định.
- Một sự kiện critical như xác thực dữ liệu sai hoặc mất quyền ghi có thể chuyển trạng thái ngay theo policy.

Các ngưỡng chỉ là ví dụ. Mục tiêu là bỏ qua nhiễu ngắn mà vẫn phản ứng đủ nhanh với sự cố kéo dài. Kubernetes `failureThreshold` và `successThreshold` cung cấp một phần hysteresis ở mức probe; ứng dụng có thể cần logic bổ sung cho trạng thái dependency.

### 4.4. Stale state và fail-safe

Nếu health observer không cập nhật được dependency state, cần định nghĩa hành vi:

- Với dependency optional, tiếp tục Ready nhưng cảnh báo và degrade route liên quan.
- Với dependency quan trọng nhưng có last-known-good còn trong TTL, có thể tiếp tục Ready trong thời gian ngắn theo policy.
- Khi snapshot quá cũ hoặc không thể xác minh điều kiện bảo mật, fail closed cho thao tác nhạy cảm; điều đó không nhất thiết yêu cầu restart process.
- Nếu không thể phục vụ an toàn bất kỳ request nào, readiness có thể chuyển NotReady sau ngưỡng đã định.

Không dùng “last known healthy” vô thời hạn. Cũng không coi dependency check timeout là bằng chứng dependency chắc chắn đã chết; đó có thể là network jitter hoặc quá tải cục bộ.

## 5. Xử lý dependency degradation ở request path

### 5.1. Fail fast thay vì giữ request chờ vô hạn

Khi dependency chậm, request mới cần timeout hữu hạn. Nếu không, thread, connection và memory có thể bị giữ cho tới khi cạn. Dùng:

- Timeout theo dependency và theo request deadline.
- Connection pool có giới hạn.
- Circuit breaker để ngừng gọi dependency đang lỗi.
- Bulkhead để cô lập pool/thread cho từng nhóm dependency.
- Retry có giới hạn, exponential backoff và jitter.
- Idempotency cho thao tác có side effect.

Health probe không nên tự triển khai một hệ retry độc lập. Probe chỉ báo tín hiệu; request path và resilience policy chịu trách nhiệm xử lý dependency lỗi.

### 5.2. Circuit breaker không đồng nghĩa Pod NotReady

Circuit breaker mở có nghĩa request tới dependency đang bị ngăn tạm thời để tránh tiếp tục gây tải. Instance vẫn có thể phục vụ route không phụ thuộc dependency đó. Ví dụ, nếu dịch vụ recommendation lỗi, API sản phẩm có thể trả danh sách mặc định hoặc bỏ phần recommendation nhưng vẫn trả thông tin sản phẩm.

Đối với dependency bắt buộc của mọi thao tác, service có thể trả 503 có kiểm soát cho route liên quan. Việc giữ Pod Ready hay không phụ thuộc hợp đồng traffic của service và khả năng xử lý các request khác; không nên tự động chuyển mọi circuit-open thành NotReady.

### 5.3. Degraded response và route-specific health

Kubernetes readiness là trạng thái ở cấp Pod, không phải từng route. Nếu chỉ một chức năng bị lỗi, có thể giữ Pod Ready và để route đó trả lỗi phù hợp hoặc dùng fallback. Dashboard dependency health và SLO theo route sẽ cho biết chức năng nào bị ảnh hưởng.

Nếu gateway có khả năng route theo service/endpoint riêng, có thể tách workload có dependency khác nhau thành Deployment/Service riêng. Không nên loại một instance phục vụ nhiều chức năng chỉ vì một chức năng phụ thuộc optional đang lỗi.

## 6. Cấu hình probe trên Kubernetes

### 6.1. Ví dụ tách startup, liveness và readiness

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  minReadySeconds: 10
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
          image: registry.example.com/orders-api:2.8.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Trong ví dụ, startup có tối đa khoảng 150 giây cho các lần probe theo lịch (không tính thêm các yếu tố lập lịch/khởi động ngoài probe). Readiness cần 3 lần thất bại để đánh dấu không sẵn sàng và 2 lần thành công liên tiếp để trở lại Ready. Liveness cần 3 lần thất bại để kubelet restart container. Giá trị phải điều chỉnh theo startup time, SLO và khả năng chịu lỗi của ứng dụng.

Endpoint `/health/live` chỉ kiểm tra trạng thái nội bộ của process; `/health/ready` kiểm tra startup hoàn tất, local listener/config/pool cần thiết và trạng thái drain. Dependency sâu được hiển thị qua dashboard hoặc endpoint chẩn đoán riêng, không tự động gắn vào liveness.

### 6.2. `failureThreshold`, `successThreshold` và `periodSeconds`

- `periodSeconds`: khoảng thời gian giữa các lần probe.
- `timeoutSeconds`: thời gian tối đa cho một lần probe.
- `failureThreshold`: số lần thất bại liên tiếp trước khi probe được xem là thất bại.
- `successThreshold`: số lần thành công liên tiếp cần có để phục hồi trạng thái; với liveness/startup phải là 1, readiness có thể lớn hơn 1.
- `initialDelaySeconds`: thời gian chờ trước khi bắt đầu probe; khi có startup probe, thường dùng startup probe để quản lý thời gian khởi động thay vì kéo dài initial delay.
- `terminationGracePeriodSeconds`: thời gian cho container kết thúc khi bị restart do liveness/startup hoặc khi Pod bị terminate, theo cấu hình hỗ trợ của Kubernetes.

Đừng đặt timeout quá ngắn khiến một chút CPU contention cũng tạo false negative. Cũng đừng đặt failure threshold quá cao tới mức instance thực sự hỏng vẫn nhận traffic quá lâu. Cần đo probe latency và lỗi trong điều kiện tải thật.

### 6.3. HTTP, TCP và exec probe

| Loại probe | Phù hợp | Hạn chế |
| --- | --- | --- |
| HTTP GET | Ứng dụng có health endpoint nhẹ và kiểm soát được semantics | Endpoint không được gọi dependency nặng hoặc chờ vô hạn |
| TCP socket | Kiểm tra port có accept connection | Port mở không chứng minh application xử lý request đúng |
| Exec | Kiểm tra trạng thái local qua command | Process con và command tốn tài nguyên; tránh shell/script nặng |
| gRPC health probe | Service triển khai gRPC Health Checking Protocol | Cần cấu hình service name và semantics status đúng |

Chọn loại probe phản ánh đúng câu hỏi. TCP connect thành công có thể phù hợp cho một số process, nhưng với HTTP service, endpoint health nội bộ thường cung cấp tín hiệu rõ hơn.

### 6.4. Readiness không phải dependency dashboard

Không nên dùng một endpoint `/health` vừa trả thông tin dependency chi tiết vừa làm liveness/readiness mà không phân biệt caller và semantics. Tách endpoint hoặc mode:

- `/health/live`: process có thể tiếp tục chạy.
- `/health/startup`: khởi tạo bắt buộc hoàn tất.
- `/health/ready`: instance có thể nhận traffic mới.
- `/internal/health/dependencies`: chẩn đoán database/cache/queue/API ngoài, có quyền truy cập nội bộ.

## 7. Ảnh hưởng tới Deployment rollout và availability

### 7.1. Readiness sâu có thể làm rollout bị kẹt

Khi Rolling Update tạo Pod mới, Deployment chỉ tính Pod đã Ready theo điều kiện rollout. Nếu readiness gọi database đang quá tải, Pod mới không bao giờ Ready; rollout bị kẹt và Pod cũ có thể tiếp tục tồn tại hoặc bị thay theo cấu hình controller. Nếu `maxSurge` cho phép thêm Pod, các Pod mới có thể làm tăng thêm connection và startup load vào dependency vốn đã yếu.

Đặt `maxUnavailable: 0` không sửa được readiness sai. Nó có thể giữ Pod cũ trong lúc Pod mới chưa Ready, nhưng nếu tất cả Pod cũ cũng chuyển NotReady vì cùng dependency thì Service vẫn mất endpoint. Cần probe đúng semantics và có capacity/dependency guardrail.

### 7.2. `minReadySeconds` giúp chống Ready quá sớm

`minReadySeconds` yêu cầu Pod duy trì trạng thái Ready trong khoảng thời gian cấu hình trước khi Deployment xem là available. Nó giúp tránh tính Pod vừa Ready trong chốc lát rồi lại NotReady là đã ổn định. Đây không phải hysteresis thay thế cho health observer và cũng không sửa probe quá sâu.

### 7.3. PodDisruptionBudget có phạm vi riêng

PodDisruptionBudget (PDB) giới hạn gián đoạn tự nguyện thông qua Eviction API, ví dụ khi drain node. PDB không phải cơ chế thay thế `maxUnavailable` của Deployment rollout; Deployment/StatefulSet điều khiển rolling update theo strategy của workload controller. PDB cũng không ngăn Pod bị mất do node failure hoặc readiness thất bại.

PDB có ích để bảo vệ capacity khi bảo trì node, nhưng không cứu được service nếu readiness probe đồng loạt đánh dấu tất cả Pod NotReady. Cần thiết kế số replica, topology spread, capacity dự phòng và health semantics riêng.

### 7.4. Blue-Green và Canary

Trong Blue-Green, nếu readiness của Green phụ thuộc sâu vào database dùng chung, một sự cố DB có thể làm Green không bao giờ Ready dù code và process đã khởi động đúng. Nếu liveness gọi DB, cả Blue lẫn Green có thể restart cùng lúc. Trong Canary, readiness sai có thể khiến Canary bị loại liên tục hoặc toàn bộ Stable/Canary cùng NotReady do dependency chung.

Health check phải phản ánh tình trạng instance và khả năng phục vụ theo policy. Dependency health được theo dõi riêng để quyết định có nên mở rộng traffic, không nhất thiết dùng để restart mọi instance.

## 8. Ma trận quyết định: dependency nào ảnh hưởng readiness?

| Loại dependency | Có thể phục vụ khi dependency lỗi? | Readiness gợi ý | Hành vi request |
| --- | --- | --- | --- |
| Database primary cho mọi thao tác ghi | Có thể đọc cache nhưng không thể ghi an toàn | Tùy service contract; nếu không thể nhận bất kỳ request quan trọng nào, có thể NotReady sau ngưỡng | Fail-fast thao tác ghi; đọc fallback nếu dữ liệu đủ mới |
| Read replica cho báo cáo | API giao dịch vẫn hoạt động | Giữ Ready | Chỉ route/report endpoint bị ảnh hưởng trả degraded/503 |
| Cache có DB fallback | Có | Giữ Ready nếu fallback đủ capacity | Bypass cache có giới hạn; tránh stampede |
| Recommendation API optional | Có | Giữ Ready | Bỏ phần recommendation hoặc dùng kết quả mặc định |
| Identity provider nhưng JWKS đã cache hợp lệ | Có thể xác minh token trong giới hạn cache policy | Không tự động NotReady chỉ vì provider timeout ngắn | Tuân thủ TTL/key rotation; fail closed khi không thể xác minh an toàn |
| Queue cho event có transactional outbox | API vẫn có thể nhận request nếu outbox bền vững và đủ capacity | Thường giữ Ready trong giới hạn outbox | Lưu outbox, cảnh báo lag và áp dụng backpressure khi đầy |
| Queue là mục đích chính của worker | Worker không thể nhận task nếu không kết nối broker | Readiness của worker có thể phụ thuộc khả năng consume sau ngưỡng | Pause fetch, không ack sai; xử lý reconnect/backoff |
| External payment provider | Các route không thanh toán vẫn hoạt động | Giữ Ready nếu service có route khác; không gộp toàn bộ service | Circuit breaker, fail-fast payment và giữ idempotency |

Không có một đáp án chung cho mọi dịch vụ. Readiness là quyết định dựa trên hợp đồng mà service cam kết. Điều quan trọng là không biến dependency optional hoặc lỗi thoáng qua thành lý do loại toàn bộ instance.

## 9. Theo dõi dependency mà không tạo probe storm

### 9.1. Background health observer

Nếu cần đo dependency, thực hiện kiểm tra nền với:

- Timeout ngắn, một lần thử trong mỗi chu kỳ.
- Chu kỳ có jitter để tránh đồng bộ giữa Pod.
- Connection pool hoặc client có giới hạn.
- Cache trạng thái gần nhất kèm timestamp.
- Circuit breaker để tránh gọi liên tục khi dependency lỗi.
- Sampling/centralized synthetic check cho các dependency dùng chung.

Với dependency dùng chung như database, có thể có một hệ thống synthetic monitoring kiểm tra từ bên ngoài cluster hoặc một số ít probe chuyên dụng. Không cần mọi Pod liên tục chạy cùng một query chỉ để xác nhận database còn sống.

### 9.2. Phân biệt instance health và dependency health

Dashboard nên hiển thị riêng:

- Số Pod Ready/NotReady và lý do.
- Liveness restart, startup duration và probe failure.
- Dependency error/latency theo loại và region.
- Connection pool saturation và timeout.
- Circuit breaker state.
- Số request được degrade/fail-fast theo route.
- Tỷ lệ request thành công tổng thể và SLO.

Nếu dashboard chỉ có một đèn xanh/đỏ cho toàn bộ hệ thống, người vận hành khó biết lỗi nằm ở process, probe, dependency hay traffic routing.

### 9.3. Alert theo tác động người dùng

Alert nên ưu tiên SLO, error rate, latency và số endpoint Ready thay vì chỉ cảnh báo mỗi lần dependency check thất bại. Một lần health observer timeout có thể là warning; tỷ lệ request thanh toán thất bại tăng hoặc toàn bộ Pod NotReady là tín hiệu nghiêm trọng hơn.

## 10. Tình huống vận hành

### Tình huống A — Database chậm làm toàn bộ Pod NotReady

Readiness endpoint chạy `SELECT 1` tới database. Database có latency tăng, 30 Pod đều timeout và Service không còn endpoint.

**Cách xử lý:** bỏ truy vấn đồng bộ khỏi readiness; readiness chỉ kiểm tra local server/config/pool và trạng thái drain. Theo dõi DB qua background observer hoặc monitoring riêng; route ghi fail-fast theo circuit breaker. Chỉ đánh dấu NotReady nếu service thực sự không thể phục vụ an toàn theo contract.

### Tình huống B — Liveness restart loop khi Redis mất kết nối

Liveness endpoint ping Redis. Redis restart trong vài phút; tất cả API Pod liên tục bị restart và mở connection mới.

**Cách xử lý:** liveness chỉ kiểm tra process/event loop. Redis health là dependency signal; ứng dụng có thể bypass cache hoặc dùng fallback có giới hạn. Giới hạn reconnect và tránh cache stampede.

### Tình huống C — Rolling Update bị kẹt

Pod mới khởi động nhanh nhưng readiness chờ external identity provider. Provider bị rate limit, Pod mới không Ready và rollout không tiến triển.

**Cách xử lý:** startup kiểm tra config/local initialization; readiness không gọi provider đồng bộ. Dùng cached JWKS còn hiệu lực theo security policy, theo dõi provider health riêng và không mở request xác thực nếu không thể xác minh token an toàn.

### Tình huống D — Chỉ một route bị lỗi

Recommendation API lỗi nhưng service vẫn phục vụ catalog và search. Readiness kiểm tra recommendation nên toàn bộ Pod bị loại.

**Cách xử lý:** giữ readiness ở mức service; circuit breaker/fallback chỉ áp dụng route recommendation. Nếu cần tách capacity và lifecycle, triển khai recommendation thành service riêng.

### Tình huống E — Probe flapping do timeout quá ngắn

Readiness timeout là 100 ms. CPU contention khiến health handler đôi lúc phản hồi 150 ms; Pod liên tục chuyển Ready/NotReady.

**Cách xử lý:** đo phân bố latency của health handler, dành execution path nhẹ, đặt timeout và failure threshold phù hợp, dùng success threshold để ổn định phục hồi. Không tăng timeout mù quáng nếu handler thực hiện công việc nặng; trước hết làm endpoint nhẹ hơn.

### Tình huống F — Worker bị đánh dấu Ready dù broker không thể consume

Một worker nền có readiness chỉ kiểm tra process. Broker credentials hết hạn, worker không thể nhận task nhưng vẫn được xem là Ready.

**Cách xử lý:** với worker có chức năng chính là consume, readiness có thể dùng trạng thái kết nối/consumer subscription được cập nhật nền, có timeout và hysteresis. Không cần ping broker trong mọi lần probe; khi mất quyền consume kéo dài, đánh dấu NotReady và cảnh báo. Liveness vẫn không phụ thuộc broker.

## 11. Runbook xử lý khi nhiều instance đồng thời NotReady

| Bước | Hành động | Bằng chứng cần xem |
| --- | --- | --- |
| 1. Xác định phạm vi | Kiểm tra Pod, Deployment, region và Service nào mất endpoint | Ready/NotReady count, EndpointSlice, event |
| 2. Phân loại probe | Xem startup/readiness/liveness probe nào thất bại | Pod events, probe endpoint, restart count |
| 3. Tìm dependency chung | Đối chiếu database/cache/queue/identity/API ngoài | Latency, timeout, connection, circuit state |
| 4. Kiểm tra tải probe | Xác định probe có tạo query/request/retry đồng loạt không | Request rate từ Pod tới dependency |
| 5. Bảo vệ capacity | Tránh rollout/restart hàng loạt; giữ instance có thể phục vụ an toàn | Rollout status, endpoint count, SLO |
| 6. Giảm probe coupling | Dùng local readiness và dependency snapshot; tắt check sâu không phù hợp theo change đã kiểm soát | Probe config và app health semantics |
| 7. Phục hồi dependency | Giảm tải, khôi phục pool, circuit và downstream theo runbook | Error/latency và recovery trend |
| 8. Xác minh | Gửi request thử nghiệm theo route và kiểm tra endpoint distribution | Request success, latency, endpoint health |
| 9. Ngăn tái diễn | Cập nhật timeout, threshold, observer, dashboard và test | Action item, owner và deadline |

Không sửa probe đồng loạt bằng cách đặt tất cả endpoint luôn trả 200. Health signal vẫn phải phát hiện process hỏng, startup chưa xong và instance đang drain. Mục tiêu là kiểm tra đúng điều kiện, không bỏ qua health.

## 12. Kiểm thử probe và failure scenario

### 12.1. Kiểm thử từng loại probe

- Làm chậm startup có kiểm soát để xác nhận startup probe không kích hoạt restart quá sớm.
- Làm process/event loop không phản hồi trong môi trường test để xác nhận liveness phát hiện được.
- Đặt instance ở trạng thái drain để readiness chuyển NotReady nhưng container không restart.
- Tạm thời làm một dependency optional lỗi và xác minh Pod vẫn Ready nếu service có degraded mode.
- Làm dependency bắt buộc lỗi kéo dài và xác minh policy readiness đúng như thiết kế.

### 12.2. Kiểm thử sự cố dependency dùng chung

Mô phỏng database hoặc cache chậm trong môi trường staging/chaos test có kiểm soát. Quan sát:

- Bao nhiêu Pod chuyển NotReady và trong bao lâu.
- Có liveness restart không.
- Health probe có làm tăng request tới dependency không.
- Service còn endpoint và còn phục vụ được route không phụ thuộc không.
- Circuit breaker, timeout và fallback có hoạt động không.
- Khi dependency phục hồi, Pod có Ready ổn định hay flapping.

### 12.3. Kiểm thử rollout

Chạy Rolling Update hoặc Canary trong khi dependency bị suy giảm nhẹ. Xác nhận `maxUnavailable`, `maxSurge`, `minReadySeconds` và readiness cùng hoạt động như dự kiến. Không dùng PDB như bằng chứng Deployment rollout sẽ giữ nguyên số Pod; kiểm tra workload strategy và PDB theo đúng cơ chế của từng thao tác.

### 12.4. Safety stop cho bài test

Dừng thử nghiệm nếu error rate, latency hoặc số endpoint Ready vượt giới hạn; database/queue có nguy cơ quá tải; hoặc test ảnh hưởng tới tenant/dịch vụ ngoài phạm vi. Mọi chaos test cần có owner, phạm vi, thời gian và cách khôi phục rõ ràng.

## 13. Checklist thiết kế health check

### Trước khi cấu hình probe

- [ ] Xác định startup, liveness và readiness đang trả lời câu hỏi nào.
- [ ] Health endpoint nhẹ, nhanh, không side effect và không lộ dữ liệu nhạy cảm.
- [ ] Liveness không phụ thuộc database/cache/queue/API bên ngoài.
- [ ] Readiness tập trung vào khả năng nhận traffic của instance.
- [ ] Dependency health được theo dõi riêng hoặc qua snapshot nền có TTL.
- [ ] Có timeout, failure/success threshold và hysteresis phù hợp.
- [ ] Probe không tạo retry storm hoặc đồng bộ request tới dependency.

### Trước khi rollout

- [ ] Kiểm tra startup duration và `terminationGracePeriodSeconds`.
- [ ] Kiểm tra `maxUnavailable`, `maxSurge` và `minReadySeconds`.
- [ ] Hiểu PDB bảo vệ eviction tự nguyện, không thay thế rolling update strategy.
- [ ] Có capacity dự phòng nếu Pod mới chưa Ready.
- [ ] Kiểm thử dependency outage và probe behavior trong staging.
- [ ] Có dashboard Pod health, dependency health và user-facing SLO.

### Khi vận hành

- [ ] Theo dõi tỷ lệ Pod Ready và lý do NotReady.
- [ ] Theo dõi restart count, probe failure và rollout progress.
- [ ] Đối chiếu dependency latency/error với endpoint availability.
- [ ] Không restart hàng loạt chỉ vì dependency dùng chung đang chậm.
- [ ] Chỉ chuyển NotReady khi instance không thể nhận traffic an toàn theo contract.
- [ ] Sau sự cố, xác minh Ready ổn định và route quan trọng hoạt động.

## 14. Bài tập thực hành

### Bài tập 1 — Chọn loại probe

Một API mất 90 giây để load model local. Sau startup, database thỉnh thoảng timeout 2 giây nhưng API vẫn phục vụ catalog từ cache. Hãy xác định điều kiện cho startup, liveness và readiness.

**Gợi ý:** startup cho đủ thời gian load model; liveness kiểm tra process/event loop; readiness kiểm tra model/listener/config và drain state. Database timeout nên được theo dõi riêng; nếu cache fallback đáp ứng hợp đồng thì không cần làm mọi Pod NotReady.

### Bài tập 2 — Phân tích sự cố NotReady đồng loạt

Có 40 Pod. Mỗi readiness probe gọi database mỗi 5 giây. Database latency tăng từ 50 ms lên 1,5 giây; timeout probe là 1 giây. Sau 15 giây, không còn endpoint Ready. Hãy giải thích chuỗi nguyên nhân và đề xuất thay đổi.

**Gợi ý:** dependency dùng chung chậm làm mọi probe timeout, Pod bị loại đồng loạt, service mất endpoint; probe tạo thêm tải. Tách local readiness, health observer có timeout/jitter, circuit breaker và route-level degradation.

### Bài tập 3 — Worker có readiness khác API

Một worker chỉ có nhiệm vụ consume queue. Process còn sống nhưng broker credentials hết hạn. Readiness có nên vẫn Ready không? Liveness nên kiểm tra gì?

**Gợi ý:** readiness có thể phản ánh consumer subscription/khả năng nhận task sau một ngưỡng, dùng trạng thái cập nhật nền; liveness vẫn chỉ kiểm tra process. Không ping broker đồng bộ mỗi probe và không restart liên tục khi broker/credential service lỗi.

### Bài tập 4 — Rolling Update bị kẹt

Deployment có `maxUnavailable: 0`, `maxSurge: 1`. Pod mới không Ready vì readiness chờ external payment API. Pod cũ vẫn phục vụ. Hãy giải thích vì sao rollout không tiến triển và cách xử lý.

**Gợi ý:** readiness đang coupling với dependency ngoài; Pod mới bị giữ khỏi Service dù process có thể sẵn sàng. Tách dependency health, dùng circuit breaker cho payment route, giữ readiness phản ánh service contract và theo dõi payment provider riêng. Không đặt readiness luôn thành 200.

### Bài tập 5 — Chọn ngưỡng chống flapping

Một health observer kiểm tra dependency mỗi 5 giây. Dependency timeout một lần rồi phục hồi ngay. Hãy thiết kế cách chuyển trạng thái để tránh Pod chập chờn nhưng vẫn phát hiện outage kéo dài.

**Gợi ý:** dùng timeout ngắn, jitter, failure threshold nhiều lần hoặc duration window, success threshold để phục hồi; critical security/data condition có thể dừng ngay. Định nghĩa stale-state TTL và alert riêng.

## Ghi nhớ

- Startup xác nhận khởi tạo xong; liveness xác nhận process có thể tiếp tục chạy; readiness quyết định instance có nhận traffic mới không.
- Không đưa dependency dùng chung vào liveness; database hoặc API ngoài lỗi không phải lý do mặc định để restart mọi Pod.
- Readiness nên phản ánh khả năng phục vụ theo hợp đồng, không phải trạng thái hoàn hảo của toàn bộ dependency graph.
- Dependency health nên có tín hiệu chẩn đoán riêng; nếu cần dùng cho readiness, hãy cache snapshot, timeout ngắn, jitter và hysteresis.
- Circuit breaker, timeout, bulkhead và degraded response xử lý lỗi ở request path; không phải mọi dependency lỗi đều cần loại toàn bộ Pod.
- `failureThreshold`, `successThreshold`, `timeoutSeconds`, `minReadySeconds` và rollout strategy cần được chọn dựa trên hành vi đo được.
- PDB bảo vệ eviction tự nguyện và không thay thế `maxUnavailable`/`maxSurge` của Deployment rollout.
- Kiểm thử outage dependency dùng chung để xác minh health check không tự khuếch đại sự cố thành mất sẵn sàng toàn hệ thống.
