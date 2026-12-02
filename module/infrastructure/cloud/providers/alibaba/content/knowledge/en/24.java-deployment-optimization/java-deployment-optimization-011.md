# Thiết kế health endpoint và chiến lược rollback bản Java

> **Chương:** Triển khai và tối ưu ứng dụng Java  
> **Phạm vi:** Ứng dụng Java/Spring Boot triển khai trên Alibaba Cloud qua ECS và Application Load Balancer (ALB), hoặc container trên Container Service for Kubernetes (ACK). Ví dụ dùng dịch vụ giả định `orders-api`; thông số phải được kiểm thử với tải, thời gian khởi động và kiến trúc thực tế.

Một bản Java có thể khởi động thành công nhưng vẫn chưa nhận được kết nối, chưa nạp xong dữ liệu hoặc chưa sẵn sàng phục vụ giao dịch. Ngược lại, một bản mới có thể vượt qua health check nhưng làm tăng tỷ lệ lỗi nghiệp vụ sau khi nhận lưu lượng. Vì vậy, thiết kế **health endpoint** phải đi cùng một **chiến lược phát hành, giám sát và quay lại phiên bản ổn định (rollback)**. Trong phạm vi Alibaba Cloud, ba lớp cần phối hợp là ứng dụng Spring Boot, bộ điều phối/nhóm máy chủ và bộ cân bằng tải.

## 1. Mục tiêu và tình huống thực tế

Sau bài học, người học có thể:

1. Phân biệt `liveness`, `readiness`, `startup` và một phép kiểm tra nghiệp vụ; chọn đúng tín hiệu cho Kubernetes và load balancer.
2. Cấu hình Spring Boot Actuator để phát HTTP status phù hợp, hạn chế lộ thông tin và vận hành được với graceful shutdown.
3. Cấu hình rolling update trên ACK với các probe, giới hạn số replica không sẵn sàng, kiểm tra tiến độ và kết nối ALB.
4. Xác định điều kiện dừng phát hành, thực hiện rollback ứng dụng và biết khi nào rollback riêng ứng dụng là chưa đủ.
5. Viết runbook có bằng chứng từ metric, log, trạng thái backend và kiểm thử sau rollback.

**Bối cảnh ví dụ:** `orders-api` chạy Java 21 và Spring Boot, có 3 replica trong ACK, sử dụng cơ sở dữ liệu đặt trong VPC và nhận request qua ALB. Phiên bản `1.4.2` bổ sung API đặt hàng. Lúc triển khai, JVM cần thời gian khởi động và làm nóng cache; sau khi triển khai, lỗi truy vấn SQL có thể làm API trả HTTP 500 dù tiến trình còn sống. Hệ thống cần tránh gửi traffic vào Pod chưa sẵn sàng, đồng thời có cách đưa `1.4.1` trở lại nhanh chóng.

## 2. Hợp đồng health endpoint

Không nên dùng một endpoint duy nhất để trả lời mọi câu hỏi về tình trạng hệ thống. Mỗi loại probe phục vụ một quyết định vận hành khác nhau:

| Loại tín hiệu | Câu hỏi cần trả lời | Hành động khi thất bại | Có nên phụ thuộc DB/API bên ngoài? |
| --- | --- | --- | --- |
| **Liveness** | Tiến trình còn hoạt động đúng để tiếp tục chạy không? | Kubelet có thể khởi động lại container | **Không.** Sự cố DB chung không nên khiến mọi replica bị restart |
| **Readiness** | Replica này đã đủ điều kiện nhận request mới chưa? | Loại replica khỏi danh sách đích sẵn sàng của Service | Chỉ khi phụ thuộc đó thực sự quyết định khả năng phục vụ của *replica này* |
| **Startup** | Ứng dụng đã qua pha khởi động ban đầu chưa? | Chưa cho liveness/readiness hoạt động; quá ngưỡng thì restart | Không nên thực hiện kiểm tra nghiệp vụ nặng |
| **Synthetic/business check** | Đặt hàng, đăng nhập hoặc luồng nghiệp vụ còn chạy đúng không? | Cảnh báo, chặn mở rộng rollout hoặc kích hoạt quy trình ứng phó | Có, theo luồng cần kiểm chứng; chạy ngoài đường đi của liveness |

Phân biệt hai tình huống sau:

- **DB chung bị mất kết nối:** Nếu liveness gọi DB, tất cả Pod có thể đồng loạt bị restart nhưng việc restart không sửa được DB. Nếu readiness cũng đánh dấu toàn bộ Pod không sẵn sàng, Service có thể không còn backend phục vụ. Cần lựa chọn theo thiết kế dự phòng, khả năng xử lý lỗi và tính thiết yếu của DB.
- **Một replica chưa nạp xong cấu hình cục bộ:** Readiness nên trả lỗi tạm thời để replica đó chưa nhận traffic, trong khi các replica cũ tiếp tục phục vụ. Khi hoàn tất, readiness chuyển sang thành công.

### Quy ước HTTP

Với probe kiểu HTTP, nên có đường dẫn ngắn, ổn định và chi phí thấp:

| Endpoint ví dụ | Kết quả khỏe | Kết quả không khỏe | Bên gọi chính |
| --- | --- | --- | --- |
| `GET /livez` | `200` và trạng thái `UP` | `503`, chẳng hạn trạng thái `DOWN` | Kubelet liveness/startup |
| `GET /readyz` | `200` và trạng thái `UP` | `503`, chẳng hạn `OUT_OF_SERVICE` | Kubelet readiness, health check backend nếu phù hợp |
| `GET /actuator/health` | Trạng thái tổng hợp theo policy riêng | Tùy từng HealthIndicator | Công cụ quản trị/quan sát được phân quyền |

Cơ chế tiêu chuẩn của Spring Boot Actuator ánh xạ các trạng thái `DOWN` và `OUT_OF_SERVICE` thành HTTP 503; `UP` thành HTTP 200. Health endpoint **không** nên trả 200 cho mọi trường hợp và chỉ viết `"healthy": false` trong body, vì nhiều bộ kiểm tra quyết định dựa trên HTTP code.

Hợp đồng kỹ thuật nên được ghi rõ: đường dẫn, cổng, timeout, ngưỡng thất bại, ý nghĩa HTTP code, mức chi tiết dữ liệu, người được phép truy cập và trách nhiệm phản ứng. Một yêu cầu kiểm tra cần hoàn thành nhanh hơn timeout của probe. Tránh gọi query lớn, API đối tác hoặc công việc có side effect mỗi vài giây.

## 3. Hiện thực Spring Boot Actuator

### 3.1. Khai báo dependency và cấu hình

Ví dụ Maven dùng cơ chế quản lý version dependency của dự án Spring Boot:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Trong `application.yml`:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
~~~

Ý nghĩa các thuộc tính:

- `management.endpoint.health.probes.enabled=true` cho phép sử dụng nhóm liveness/readiness một cách rõ ràng, kể cả khi kiểm thử ngoài môi trường Kubernetes. Spring Boot có thể tự bật các probe khi nhận diện môi trường Kubernetes.
- `add-additional-paths=true` bổ sung `/livez` và `/readyz` ngay trên **cổng web chính**. Nếu dùng cổng quản trị riêng, việc kiểm tra trên cổng chính giúp phát hiện trường hợp cổng quản trị hoạt động nhưng HTTP server của ứng dụng không phục vụ được.
- `show-details=never` giúp phản hồi probe không lộ danh sách thành phần hạ tầng. Khi cần chẩn đoán sâu, dùng công cụ quan sát có xác thực và phân quyền.
- `server.shutdown=graceful` kết hợp thời hạn shutdown giúp ứng dụng có cơ hội hoàn tất các request đang chạy sau tín hiệu dừng. Thời hạn của Kubernetes/load balancer phải được cấu hình tương ứng.

Ví dụ kết quả khi ứng dụng sẵn sàng:

~~~http
GET /readyz HTTP/1.1
Host: localhost:8080

HTTP/1.1 200 OK
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"UP"}
~~~

Khi Spring Boot báo trạng thái từ chối traffic, readiness có thể phản hồi:

~~~http
HTTP/1.1 503 Service Unavailable

{"status":"OUT_OF_SERVICE"}
~~~

`ApplicationAvailability` trong Spring Boot quản lý liveness/readiness theo vòng đời ứng dụng. Trong lúc khởi động, trạng thái readiness chưa chấp nhận traffic; sau khi ứng dụng sẵn sàng, trạng thái chuyển sang `ACCEPTING_TRAFFIC`. Khi dừng có kiểm soát, ứng dụng chuyển sang từ chối traffic trước khi thoát. Không cần tự tạo endpoint chỉ trả HTTP 200 bằng một controller tĩnh.

### 3.2. Chọn HealthIndicator cho readiness

Mặc định các nhóm probe liveness/readiness **không tự thêm toàn bộ kiểm tra DB, Redis hoặc API bên ngoài**. Đây là chủ đích để ngăn sự cố dùng chung lan rộng thành làn sóng restart hoặc loại toàn bộ Pod khỏi Service.

Nếu có thành phần riêng biệt mà replica phải có để phục vụ, có thể thêm HealthIndicator vào readiness:

~~~yaml
# Chỉ là ví dụ tùy chọn: cần đánh giá tác động trước khi áp dụng.
management:
  endpoint:
    health:
      group:
        readiness:
          include: "readinessState,db"
~~~

Cấu hình trên có thể khiến readiness thất bại khi DB bị lỗi. Với DB dùng chung cho mọi replica, quyết định này cần xét khả năng tiếp tục phục vụ có giới hạn, circuit breaker, fallback và hậu quả khi mọi Pod cùng bị `NotReady`. **Không thêm `db` vào liveness.**

Với dịch vụ xử lý sự kiện hoặc queue consumer, HTTP server còn hoạt động chưa có nghĩa worker vẫn tiêu thụ thông điệp. Theo dõi thêm độ trễ hàng đợi, lượng thông điệp lỗi và tiến độ xử lý; chỉ biến thành health signal nếu xác định rõ hành động khôi phục hiệu quả. Tránh lấy metric nghiệp vụ biến động làm nguyên nhân restart vô hạn.

### 3.3. Kiểm thử local

Khởi chạy ứng dụng và kiểm tra mã HTTP bằng lệnh sau:

~~~bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

Trong kiểm thử tích hợp, cần tạo các trạng thái **đang khởi động**, **đã sẵn sàng**, **đang dừng** và **mất một phụ thuộc được cấu hình trong readiness**. Xác minh cả mã HTTP, thời gian phản hồi và trạng thái router. Một endpoint trả 200 nhanh chưa thay thế được kiểm thử đặt hàng thật hoặc tải giả lập.

## 4. Kết nối với ACK và Kubernetes

### 4.1. Ví dụ Deployment với rolling update

Manifest minh họa một Deployment trên Alibaba Cloud ACK; tên registry, namespace, resource limit và timeout là giá trị ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: prod
spec:
  replicas: 3
  revisionHistoryLimit: 10
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: registry.cn-hangzhou.aliyuncs.com/example/orders-api:1.4.2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Phân tích các quyết định:

1. **Startup:** Kiểm tra sau mỗi 5 giây, tối đa 36 lần thất bại, cho cửa sổ khởi động khoảng 180 giây. Trong khi startup probe chưa thành công, Kubernetes chưa chạy liveness/readiness probe. Giá trị thực tế cần lấy từ phân bố thời gian khởi động khi có tải và cấu hình JVM.
2. **Readiness:** Hai lần lỗi liên tiếp khiến Pod không còn `Ready`; cần hai lần thành công liên tiếp trước khi được xem là sẵn sàng trở lại. Chọn ngưỡng đủ ổn định để tránh chuyển trạng thái liên tục.
3. **Liveness:** Ba lần kiểm tra lỗi liên tiếp có thể dẫn đến restart. Không dùng liveness để chữa lỗi của DB hoặc hệ thống khác.
4. **Rolling update:** `maxUnavailable: 0` giữ nguyên mục tiêu số replica sẵn sàng, `maxSurge: 1` cho phép thêm một Pod khi thay phiên bản. Điều này đòi hỏi cluster còn tài nguyên đủ cho Pod mới; chỉ cấu hình này chưa bảo đảm zero downtime.
5. **Min-ready và lịch sử:** `minReadySeconds` yêu cầu Pod duy trì trạng thái sẵn sàng tối thiểu trước khi được tính là `Available`; `revisionHistoryLimit` giữ ReplicaSet cũ cho khả năng rollback.
6. **Shutdown:** `terminationGracePeriodSeconds: 45` cần đủ cho graceful shutdown 30 giây và phần chênh để dừng nhận traffic. Nếu request dài, connection draining và thời gian đồng bộ backend cần được kiểm tra riêng.

Đường đi điển hình:

~~~mermaid
flowchart LR
    A["Client"] --> B["Alibaba Cloud ALB"]
    B --> C["Ingress / Service trên ACK"]
    C --> D["orders-api Pod A"]
    C --> E["orders-api Pod B"]
    C --> F["orders-api Pod C"]
    K["kubelet"] -- "startup/liveness/readiness" --> D
    K -- "probes" --> E
    K -- "probes" --> F
~~~

**Các giai đoạn khi cập nhật `1.4.1 → 1.4.2`:**

- Scheduler tạo Pod `1.4.2` mới. `startupProbe` cho phép JVM khởi động; `readinessProbe` giữ Pod khỏi đường đi request cho đến khi đủ điều kiện.
- Sau khi Pod mới ổn định, Deployment có thể dần dừng Pod cũ. Pod cũ cần dừng nhận request mới và hoàn tất request đang thực hiện.
- Đợt cập nhật tiếp tục cho đến khi tất cả replica mong muốn dùng `1.4.2` hoặc controller đánh dấu không tiến triển. `progressDeadlineSeconds` **chỉ báo rollout bị đình trệ**, Kubernetes Deployment **không tự rollback** khi quá deadline.

Lệnh kiểm tra trong namespace giả định:

~~~bash
kubectl -n prod get deployment orders-api
kubectl -n prod get pods -l app=orders-api -o wide
kubectl -n prod describe deployment orders-api
kubectl -n prod rollout status deployment/orders-api --timeout=15m
kubectl -n prod rollout history deployment/orders-api
~~~

Nếu readiness không thành công, kiểm tra Pod events, thời gian startup, log ứng dụng và cổng/đường dẫn probe trước khi thay các ngưỡng. Nếu `maxUnavailable: 0` làm rollout đứng yên vì thiếu khả năng tạo Pod mới, cần giải quyết capacity/Quota thay vì ép Pod chưa sẵn sàng vào nhận traffic.

### 4.2. Health check của ALB khác readiness của Kubernetes

ACK `Service` dựa trên trạng thái Pod `Ready` để điều phối EndpointSlice. ALB có health check **riêng** đối với các backend trong server group, vì vậy có thể tồn tại khoảng trễ giữa thời điểm Pod đạt `Ready` và thời điểm ALB đăng ký, xác nhận backend đủ khỏe.

Nếu dùng **ALB Ingress Controller** và cần tùy chỉnh kiểm tra HTTP, tham khảo nhóm annotation tương ứng với version controller; ví dụ:

~~~yaml
metadata:
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-path: "/readyz"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-httpcode: "http_2xx"
~~~

Đây là phần `metadata.annotations` của tài nguyên Ingress, không phải một manifest Ingress hoàn chỉnh. Kiểm tra lại cách controller tạo backend và cấu hình ALB thực tế. HTTP path, cổng backend, network policy và dải status code phải thống nhất; không cho phép toàn bộ `5xx` được coi là khỏe.

Với ACK dùng ALB Ingress hoặc `Service type=LoadBalancer`, cân nhắc **readiness gates** theo tài liệu và phiên bản controller đang sử dụng: chúng giúp đồng bộ trạng thái Pod sẵn sàng với việc backend đã đăng ký/được xác thực bởi load balancer. Không tự suy ra rằng `readinessProbe` của Kubernetes đã xử lý xong thời gian cập nhật ALB. Ngoài ra, cấu hình **connection draining** và kiểm thử long-lived connections để tránh cắt request đang thực hiện.

Lưu ý: Một số cấu hình ALB có cơ chế tiếp tục chuyển traffic khi toàn bộ backend bị coi là không khỏe (*fail-open*). Do đó, tuyệt đối không dùng trạng thái ALB đơn lẻ làm bằng chứng rằng toàn bộ người dùng đều không còn nhận traffic.

### 4.3. Nếu triển khai Java trên ECS thay vì ACK

Với nhóm ECS chạy file JAR hoặc container sau ALB, không có Kubernetes readiness để tự loại replica khỏi Service. Cần:

1. Ánh xạ health check HTTP của backend server group tới endpoint thể hiện khả năng nhận traffic (chẳng hạn `/readyz`) và cổng thật của ứng dụng.
2. Khởi động phiên bản mới trên nhóm instance hoặc target group riêng, chờ các backend mới đạt healthy trước khi chuyển tỷ trọng traffic.
3. Khi quay về bản cũ, chuyển traffic về nhóm backend cũ đã xác minh còn khỏe, đồng thời bật draining cho kết nối đang chạy.
4. Giữ bản phát hành/ảnh máy/launch template và cấu hình có định danh rõ để dựng lại bản cũ khi cần.

Tên và thao tác chi tiết của health check, backend group và traffic shifting phụ thuộc loại ALB/SLB, kiểu triển khai ECS và công cụ CI/CD. Với môi trường serverless hoặc nền tảng quản lý ứng dụng như SAE, cần ánh xạ cùng các nguyên tắc này vào cơ chế triển khai và rollback mà dịch vụ hỗ trợ.

## 5. Chiến lược phát hành có thể đảo ngược

Rollback là việc **đưa traffic và hành vi hệ thống trở lại trạng thái ổn định đã biết**. Muốn thực hiện nhanh, phải chuẩn bị trước khi phát hành.

### 5.1. Lưu dấu vết bản phát hành

Mỗi release cần được gắn với:

- **Artifact bất biến:** image digest hoặc JAR có checksum; dùng tag duy nhất theo release, không dùng `latest` làm căn cứ rollback.
- **Cấu hình tương ứng:** biến môi trường, ConfigMap, Secret reference, flags, kích thước JVM/CPU/memory, resource quota.
- **Schema và phụ thuộc:** phiên bản DB, message contract, cache format, event schema và khả năng tương thích với bản cũ.
- **Lưu lượng và tín hiệu:** deployment revision, thời điểm triển khai, người điều phối, p95/p99, tỷ lệ HTTP 5xx, tốc độ request, saturation và các phép thử nghiệp vụ.
- **Đường đảo ngược:** lệnh quay lại version nào, tiêu chí chấp nhận, thời gian quan sát và người được phép phê duyệt khi hệ thống vận hành yêu cầu.

Dùng Alibaba Cloud Container Registry (ACR) hoặc kho artifact phù hợp để giữ các bản đủ lâu theo chính sách retention. Với Kubernetes, bản cũ chỉ rollback được bằng `kubectl rollout undo` nếu ReplicaSet revision còn tồn tại và image tương ứng vẫn kéo được.

### 5.2. Chọn kỹ thuật phát hành

| Kỹ thuật | Cách hoạt động | Điểm mạnh | Rủi ro/đòi hỏi |
| --- | --- | --- | --- |
| Rolling update | Thay dần Pod trong cùng Deployment | Dễ thiết lập với ACK, phù hợp thay đổi tương thích | Lưu lượng lẫn bản cũ/mới, rollback phụ thuộc revision và thời gian khởi động |
| Blue/green | Giữ hai nhóm chạy song song, đổi tuyến backend | Có thể đổi về nhóm cũ nhanh | Tốn công suất kép; phải đảm bảo state/schema tương thích |
| Canary | Chỉ chuyển tỷ lệ nhỏ traffic sang bản mới, tăng dần khi đạt tiêu chí | Giảm phạm vi ảnh hưởng, đo chất lượng thực | Cần cơ chế tách traffic và gán metric theo version; rolling update đơn thuần không phải canary có tỷ trọng cố định |

Trong môi trường có nhiều dependency hoặc thay đổi hành vi rủi ro cao, nên chọn canary/blue-green có quan sát chất lượng sau khi nhận traffic. Với thay đổi nhỏ và đã xác nhận tính tương thích, rolling update kèm gating vẫn là điểm khởi đầu hợp lý.

### 5.3. Đặt điều kiện tiếp tục, dừng và rollback

Ví dụ ngưỡng **minh họa**, phải hiệu chỉnh theo baseline/SLO và số lượng request đủ tin cậy:

| Tín hiệu trong 5–10 phút sau phát hành | Quyết định gợi ý |
| --- | --- |
| Rollout không tiến triển, Pod `CrashLoopBackOff` hoặc không có replica mới sẵn sàng | Dừng quảng bá bản mới, điều tra startup/probe; rollback khi lỗi do release |
| HTTP 5xx tăng trên 2% trong 5 phút, cao hơn rõ rệt so với bản cũ | Chặn tăng traffic, đối chiếu metric theo version, rollback nếu quy về bản mới |
| p95 vượt giới hạn SLO liên tục hoặc lỗi thanh toán/đặt hàng vượt ngưỡng nghiệp vụ | Đóng băng phát hành, kiểm tra tracing và synthetic transaction, rollback nếu nguyên nhân thuộc bản mới |
| Lỗi DB hoặc ALB xảy ra đồng thời ở cả bản cũ và mới | Xử lý sự cố chung trước; rollback ứng dụng có thể không giải quyết được |
| Ứng dụng khỏe nhưng schema/migration làm dữ liệu mất tương thích | Không chạy rollback mù; thực hiện kế hoạch tương thích/khôi phục dữ liệu đã chuẩn bị |

**Không lấy HTTP `/livez` = 200 làm tiêu chí chấp nhận release.** Nó chỉ chứng minh tiến trình đang ở trạng thái liveness tốt. Chất lượng release cần bằng chứng từ readiness, metric người dùng thực, business check và luồng dữ liệu.

## 6. Runbook rollback cho ACK

Giả sử bản `1.4.2` vừa phát hành, đã xác minh lỗi do thay đổi code và `1.4.1` là bản gần nhất đã ổn định.

**Bước 1 – Đóng băng tiến trình quảng bá** trong CI/CD hoặc GitOps và ghi lại release, timestamp, ảnh hưởng người dùng. Nếu hệ thống đồng bộ manifest tự động (GitOps/Helm), đảm bảo thay đổi ở nguồn cấu hình để tránh controller ngay lập tức triển khai lại `1.4.2`.

**Bước 2 – Thu thập bằng chứng trước khi đổi**:

~~~bash
kubectl -n prod rollout history deployment/orders-api
kubectl -n prod describe deployment orders-api
kubectl -n prod get pods -l app=orders-api -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod logs deployment/orders-api --tail=100
~~~

Đối chiếu dashboard lỗi 5xx, độ trễ, lượng request, trạng thái ALB backend, kết quả `/readyz` và log từ thời điểm release. Cố gắng phân biệt lỗi xảy ra trên các Pod version mới với lỗi toàn hạ tầng.

**Bước 3 – Quay lại revision đã xác minh** (dùng khi Deployment được quản lý trực tiếp bởi Kubernetes và không có GitOps/Helm ghi đè):

~~~bash
# Xem danh sách revision; xác định revision ổn định.
kubectl -n prod rollout history deployment/orders-api

# Quay về revision liền trước:
kubectl -n prod rollout undo deployment/orders-api

# Hoặc chỉ đích danh revision đã xác minh:
kubectl -n prod rollout undo deployment/orders-api --to-revision=12

# Chờ rollout phục hồi hoàn tất:
kubectl -n prod rollout status deployment/orders-api --timeout=15m
~~~

`--to-revision=12` chỉ là ví dụ; revision đúng phải đọc từ cluster hiện tại. `undo` khôi phục Pod template của revision trước, **không** tự hoàn nguyên mọi thay đổi ConfigMap, Secret, schema DB hoặc hạ tầng bên ngoài. Với release quản lý bằng Helm, xem `helm history` rồi dùng `helm rollback` theo revision của **Helm**; với GitOps, hoàn nguyên thay đổi tương ứng trong repository cấu hình theo quy trình quản lý của tổ chức.

**Bước 4 – Kiểm chứng sau rollback:** đủ replica `Ready/Available`; ALB backend nhận traffic ổn định; smoke test API đặt hàng và truy xuất dữ liệu thành công; tỷ lệ lỗi/độ trễ trở về baseline; không còn backlog hoặc lỗi dữ liệu tăng. Giám sát trong khoảng thời gian đã xác định, kể cả khi lệnh `rollout status` đã thành công.

**Bước 5 – Khóa lỗi và ghi nhận:** lưu release id, revision trước/sau, trigger, metric, nguyên nhân sơ bộ và hành động phòng ngừa. Chặn pipeline triển khai lại artifact lỗi trước khi sửa.

### Những trường hợp cần xử lý khác

- **Thay đổi DB không tương thích:** Bản cũ có thể không đọc được schema sau migration. Dùng cách *expand–migrate–contract*: phát hành schema tương thích trước, cho cả hai bản cùng chạy, chuyển dữ liệu, chỉ loại cấu trúc cũ khi đã qua cửa sổ rollback. Phân biệt rollback ứng dụng với phục hồi dữ liệu từ backup/PITR.
- **Message/event schema thay đổi:** Consumer cũ phải đọc được event mới hoặc có cơ chế versioning; kiểm tra hàng đợi và thông điệp đang xử lý trước khi chuyển về bản cũ.
- **Cấu hình/Secret lỗi:** Sửa đúng nguồn cấu hình; nếu Secret đã xoay vòng hoặc cấp quyền RAM/VPC thay đổi, rollback image không khôi phục môi trường.
- **Nhiều lượt triển khai liên tiếp:** Trước khi undo, đọc lịch sử và xác minh revision đích. Việc quay về “ngay trước” có thể quay về một bản cũng lỗi.
- **Không đủ capacity hoặc image cũ đã bị xóa:** Rollback vẫn có thể thất bại. Cần giữ ngân sách dung lượng để tạo replica mới và retention của image/JAR cần thiết.

## 7. Quan sát và bảo vệ endpoint trong môi trường production

Health probe, monitoring và rollback cần dữ liệu bổ trợ nhau:

| Lớp | Theo dõi gì | Công cụ/cách thu thập gợi ý |
| --- | --- | --- |
| Ứng dụng | HTTP 4xx/5xx, latency p95/p99, JVM heap/GC, thread pool, JDBC pool, lỗi nghiệp vụ | Spring Boot metrics, OpenTelemetry, log và tracing |
| Điều phối ACK | Desired/updated/ready/available replicas, restart count, startup/readiness failures, Deployment conditions | `kubectl`, dashboard/quan sát ACK |
| Mạng & cân bằng tải | Healthy backend count, 5xx tại ALB, connection errors, drain time, target registration delay | Metric/log của Alibaba Cloud ALB |
| Dữ liệu & phụ thuộc | DB CPU/connections/latency, queue lag, timeout, circuit breaker | Công cụ quan sát RDS/DB, queue và phụ thuộc tương ứng |
| Phát hành | Digest, revision, thời điểm, người/công cụ triển khai, trạng thái canary | CI/CD, change log và dashboard đối chiếu version |

Nguyên tắc bảo mật:

- Chỉ công khai các health path thật sự cần cho kubelet/ALB; giới hạn mạng và quyền truy cập. Với endpoint quản trị khác, đặt xác thực/phân quyền phù hợp; không mở công khai `/env`, `/configprops` hoặc thông tin nhạy cảm.
- Response health không chứa thông tin đăng nhập DB, URL nội bộ, tên Secret hay stack trace. Ghi log lỗi chi tiết ở kênh được bảo vệ thay vì body endpoint.
- Tách quyền xem metric và quyền rollback. Tài khoản thực thi cần quyền tối thiểu đối với namespace, registry, ALB và pipeline liên quan.
- Đặt timeout và tần suất kiểm tra vừa đủ để health endpoint không biến thành nguồn tải mới. Tránh dùng phép thử tạo/xóa dữ liệu thật làm liveness.
- Tính cả chi phí giữ công suất dự phòng, registry retention và giám sát vào kế hoạch; phải có đủ headroom cho `maxSurge`/blue-green khi sự cố xảy ra.

## 8. Bài thực hành có tiêu chí nghiệm thu

**Yêu cầu:** Dựng `orders-api` mẫu với Actuator trong môi trường thử nghiệm ACK hoặc một Kubernetes cluster tương đương. Giả lập thời gian khởi động 60–90 giây; thực hiện rolling update từ `1.4.1` lên `1.4.2` rồi mô phỏng lỗi ứng dụng chỉ xuất hiện sau khi nhận request. Nếu không có ACK, có thể áp dụng phần ứng dụng/Kubernetes trên cluster local và thiết kế phần ALB trên giấy.

1. Bật `/livez`, `/readyz`, kiểm tra HTTP 200 khi đã sẵn sàng; quan sát readiness trong pha startup và graceful shutdown.
2. Dùng 3 replica, `maxSurge: 1`, `maxUnavailable: 0`; đo số Pod `Ready` theo thời gian và xác nhận tài nguyên đủ để tạo Pod mới.
3. Cấu hình health check backend ALB hoặc mô phỏng điều kiện đăng ký backend chậm; kiểm tra liệu chỉ dựa vào readiness của Pod đã đủ tránh mất request hay chưa.
4. Đưa lỗi giả lập (ví dụ, API trả HTTP 500 với một tỷ lệ request) vào bản mới. Đối chiếu: liveness có thể vẫn trả 200, nhưng synthetic check và metric báo lỗi.
5. Kích hoạt rollback theo runbook, xác minh revision thực sự trở về artifact mong muốn, smoke test thành công và chỉ số phục hồi.
6. Viết kế hoạch cho một migration DB tương thích cả hai bản; xác định điều kiện có thể/không thể rollback an toàn.

**Tiêu chí đạt:**

- Health endpoint trả đúng mã HTTP theo trạng thái, phản hồi nhanh và không tiết lộ thông tin nội bộ.
- Pod chưa sẵn sàng không bị đưa vào nhận traffic; bản cũ duy trì khả năng phục vụ trong rolling update theo capacity đã dự trù.
- Có số liệu độc lập với health check để phát hiện regression của bản mới.
- Rollback đưa ứng dụng về đúng version và hoạt động nghiệp vụ được xác nhận sau khi phục hồi.
- Runbook ghi rõ xử lý database/config/traffic và chủ thể quản lý release, không mặc định rằng `rollout undo` hoàn nguyên mọi thay đổi.

## 9. Tài liệu đối chiếu

- [Spring Boot Reference – Actuator endpoints và Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): các health group, readiness/liveness, trạng thái ứng dụng, additional paths và lưu ý khi kiểm tra phụ thuộc.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, progress deadline, lịch sử ReplicaSet và giới hạn của điều kiện rollout.
- [Kubernetes – Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): giám sát rollout, xem revision và sử dụng `kubectl rollout undo`.
- [Alibaba Cloud ACK – Achieve zero-downtime rolling updates with graceful shutdown](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments): readiness gates, vòng đời Pod, preStop/graceful shutdown và connection draining.
- [Alibaba Cloud ACK – ALB Ingress configuration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary): annotation health check của ALB Ingress.
- [Alibaba Cloud – ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): cơ chế đánh giá backend khỏe/không khỏe và những lưu ý định tuyến.
