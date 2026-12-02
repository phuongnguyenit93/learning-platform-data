# Thiết kế startup, readiness và liveness cho Java hoặc Spring Boot

## 1. Vì sao một ứng dụng Java cần ba loại probe khác nhau?

Kubernetes có khả năng giữ số Pod mong muốn, điều phối Deployment, tạo Service, cân bằng traffic và thay thế container gặp lỗi. Nhưng Kubernetes không tự biết một process Java **đang khởi động chậm**, **đã khởi động nhưng chưa thể nhận request**, hay **đã rơi vào trạng thái không thể tự phục hồi**. Một cổng TCP đang mở cũng chưa chứng minh ứng dụng có thể xử lý nghiệp vụ.

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và xử lý sự cố workload theo **trạng thái mong muốn và vận hành an toàn**. Với chương **Ứng dụng Java**, bài này đi sâu vào thiết kế ba loại health probe giúp Kubernetes đưa ra hành động phù hợp với từng trạng thái của JVM và ứng dụng Spring Boot.

Ba câu hỏi cần trả lời độc lập:

- **Startup probe:** Ứng dụng đã vượt qua giai đoạn khởi động ban đầu để các phép kiểm tra thường xuyên bắt đầu có ý nghĩa chưa?
- **Readiness probe:** **Ngay lúc này** instance có thể nhận và xử lý traffic mới theo hợp đồng phục vụ của ứng dụng không?
- **Liveness probe:** Process có bị mắc kẹt hoặc hỏng tới mức cần **khởi động lại container** để có cơ hội phục hồi không?

Kết thúc bài học, bạn sẽ:

1. Phân biệt ba probe theo tín hiệu, hành động của kubelet và tác động lên Service/Deployment.
2. Dùng Spring Boot Actuator để cung cấp endpoint `/livez` và `/readyz`, kể cả trường hợp management port khác application port.
3. Cấu hình một Deployment thực tế với thời gian khởi động JVM, JIT, cache warm-up, kết nối database và graceful shutdown.
4. Tính ngân sách thời gian cho startup, tốc độ phát hiện lỗi và tiến độ rolling update.
5. Chẩn đoán các lỗi phổ biến như `CrashLoopBackOff`, Pod `Running` nhưng `NotReady`, restart khi database mất kết nối và probe trả 401/404.
6. Kiểm thử startup chậm, lỗi phụ thuộc và failover mà không tạo vòng lặp restart hoặc làm mất toàn bộ endpoint phục vụ.

## 2. Mô hình vòng đời một Pod Java

Một ứng dụng Java hoặc Spring Boot thường trải qua các bước: JVM được tạo, classpath và framework khởi tạo, Spring ApplicationContext được dựng, bean và dependency được kết nối, web server khởi chạy, migration/cache được chuẩn bị, ứng dụng nhận traffic, rồi khi bị thay thế sẽ ngừng nhận yêu cầu mới và hoàn tất request đang chạy.

~~~mermaid
stateDiagram-v2
    [*] --> ContainerStarting
    ContainerStarting: JVM, Spring context, kết nối ban đầu
    ContainerStarting --> StartupPassed: startupProbe thành công
    ContainerStarting --> Restarting: startupProbe thất bại quá ngưỡng
    StartupPassed --> NotReady: readinessProbe chưa đạt
    NotReady --> Ready: readinessProbe thành công
    Ready --> NotReady: readinessProbe thất bại
    Ready --> Restarting: livenessProbe thất bại quá ngưỡng
    NotReady --> Restarting: livenessProbe thất bại quá ngưỡng
    Ready --> Terminating: Pod được dừng hoặc cập nhật
    NotReady --> Terminating: Pod được dừng hoặc cập nhật
    Terminating --> [*]: Graceful shutdown
    Restarting --> ContainerStarting: Kubelet khởi động lại container
~~~

Sơ đồ giản lược một số trạng thái thực tế: container có thể tự thoát hoặc bị `OOMKilled` mà không cần probe; Pod có thể không được schedule; còn readiness là điều kiện thay đổi theo thời gian chứ không chỉ một lần bật lên.

| Probe | Khi thất bại | Kubernetes thường làm gì? | Có nên kiểm tra database? |
| --- | --- | --- | --- |
| **Startup** | Container chưa qua giai đoạn khởi động được chấp nhận | Sau đủ số lần lỗi, kubelet **restart container** | Chỉ khi điều kiện đó thật sự cần để khởi động và có ngân sách rõ ràng; tránh chờ vô hạn phụ thuộc ngoài |
| **Readiness** | Instance tạm thời chưa phục vụ traffic mới | Đánh dấu container không Ready; Pod không được coi Ready theo điều kiện probe, Service thường loại khỏi endpoint sẵn sàng | **Có điều kiện**: chỉ khi không có dependency đó thì không thể phục vụ hợp đồng ứng dụng |
| **Liveness** | Instance bị xem là không còn sống/không tự phục hồi | Sau đủ số lần lỗi, kubelet **restart container** | **Thường không**: outage của database không được làm cả đội Pod cùng restart |

Với `startupProbe` được cấu hình, **liveness và readiness không được thực thi cho đến khi startup probe thành công**. Khi startup probe đã thành công, nó không tiếp tục kiểm tra định kỳ cho lần chạy container đó. Readiness có thể tiếp tục thất bại mà container vẫn chạy; liveness thất bại quá ngưỡng mới dẫn tới restart. Nếu nhiều container có readiness probe, Pod chỉ Ready khi tất cả điều kiện liên quan đều thỏa.

### Những kết luận sai cần tránh

- `Running` chỉ mô tả trạng thái container/process, không đồng nghĩa `Ready`.
- `3/3 Running` không có nghĩa Service đang có ba endpoint Ready.
- Một URL `/health` trả 200 không tự chứng minh **nghiệp vụ** hoạt động; nó chỉ chứng minh những health check đã được thiết kế vào URL đó.
- Mất quyền truy cập database không tự đồng nghĩa JVM bị deadlock.
- Kubelet restart container do liveness không phải một cơ chế thay thế retry, circuit breaker hay giám sát dependency.

## 3. Chọn tín hiệu: startup, readiness và liveness kiểm tra điều gì?

### 3.1. Startup: tạo cửa sổ cho JVM khởi động hợp lệ

Một số quá trình có thể cần nhiều chục giây hoặc phút: tải class, dựng bean, khởi tạo Hibernate/JPA, nạp dữ liệu đệm, chạy Flyway/Liquibase, kiểm tra schema, mở kết nối TLS, warm-up hoặc tải mô hình xử lý. Nếu liveness bắt đầu quá sớm, kubelet có thể restart container **đúng lúc nó đang khởi động bình thường**, khiến vòng lặp không bao giờ kết thúc.

`startupProbe` dành cho giai đoạn này. Nó nên báo thành công khi ứng dụng đã đạt **mốc khởi động đáng tin cậy**, từ đó các probe khác bắt đầu có ý nghĩa. Ngân sách khởi động cần lấy theo dữ liệu cold start thực tế của image/JDK/CPU/node (kể cả tình huống node thiếu tài nguyên), có biên an toàn.

Khi ứng dụng không thể khởi động vì sai config/credential/schema, startup probe cuối cùng nên thất bại và restart hoặc container tự kết thúc có log nguyên nhân. **Không chọn ngưỡng vô hạn** chỉ để giấu lỗi không thể khắc phục.

### 3.2. Readiness: có nhận được request mới không?

Readiness nên phản ánh khả năng **phục vụ giao diện đang được Service định tuyến**. Nếu ứng dụng HTTP đã boot nhưng chưa nạp bộ định tuyến, chưa warm-up dữ liệu thiết yếu hoặc đang chủ động drain trước shutdown thì readiness nên thất bại. Khi nó sẵn sàng trở lại, kubelet có thể đánh dấu Ready mà không cần restart.

Ví dụ một API dùng database:

- Nếu **mọi** request quan trọng bắt buộc truy cập DB và API không có chế độ degraded hữu ích, readiness có thể cần xem xét tình trạng DB.
- Nếu chỉ một tính năng phụ dùng DB, đánh dấu cả Pod NotReady khi DB lỗi có thể làm mất luôn các endpoint còn hoạt động.
- Nếu DB chung bị outage, ràng buộc readiness của **mọi replica** vào DB sẽ rút tất cả Pod khỏi Service. Cần cân nhắc hợp đồng phục vụ, khả năng degrade, retry, circuit breaker và traffic routing trước khi quyết định.

**Readiness không phải hệ thống kiểm tra mọi dependency**. Nó trả lời liệu instance có nên nhận traffic mới theo SLO/hợp đồng sản phẩm hay không.

### 3.3. Liveness: chỉ kết luận khi restart thực sự giúp

Liveness nên dùng tín hiệu **nội tại của process**, nhanh, ít tài nguyên và ít phụ thuộc. Ví dụ:

- ApplicationContext/HTTP handler của process còn khả năng phản hồi.
- Một thread/loop quan trọng không còn tiến triển, được quan sát bằng tín hiệu cục bộ đủ tin cậy.
- Ứng dụng tự phát hiện tình trạng không thể phục hồi bằng retry/circuit breaker.

Tránh đưa database, Redis, Kafka, DNS ngoài cluster hoặc API bên thứ ba vào liveness. Nếu tất cả Pod cùng không truy cập được DB, restart toàn bộ đội Pod tạo thêm tải kết nối và làm tình hình xấu hơn.

Liveness cũng cần cân nhắc khi **CPU throttling, stop-the-world GC hoặc node quá tải** khiến HTTP check chậm tạm thời. Một timeout quá ngắn có thể biến hiện tượng nghẽn tạm thời thành vòng lặp restart.

## 4. Các loại probe Kubernetes

Kubernetes hỗ trợ nhiều cơ chế kiểm tra, lựa chọn theo giao thức ứng dụng:

| Cơ chế | Ý nghĩa | Ưu điểm | Điểm yếu |
| --- | --- | --- | --- |
| `httpGet` | Gửi HTTP request tới Pod IP và cổng được cấu hình, thành công khi HTTP status trong khoảng **200–399** | Tương thích HTTP API/Spring Boot, dễ kiểm tra theo từng endpoint | Cần đúng path, port, HTTP/HTTPS, auth; redirect 3xx có thể được xem là thành công |
| `tcpSocket` | Kiểm tra thiết lập kết nối TCP vào port | Hữu ích khi không có health HTTP endpoint | Cổng mở chưa chứng minh request được xử lý đúng |
| `exec` | Chạy lệnh trong container, thành công khi exit code 0 | Linh hoạt cho phần mềm đặc thù | Tạo process bổ sung, phụ thuộc shell/công cụ, có chi phí; không phù hợp với probe quá dày |
| `grpc` | Gọi giao thức **gRPC Health Checking** nếu server triển khai | Phù hợp dịch vụ gRPC native | Không tự dùng được cho HTTP Actuator; yêu cầu dịch vụ health theo chuẩn gRPC |

Đối với Spring Boot phục vụ HTTP, `httpGet` tới endpoint sức khỏe trên **cùng application port** thường dễ kiểm chứng hơn. Chỉ dùng `tcpSocket` như biện pháp hạn chế khi không thể có endpoint health phù hợp.

Các thuộc tính hay dùng:

- `initialDelaySeconds`: khoảng trễ sau khi container bắt đầu trước lần kiểm tra đầu; nếu đã dùng startup probe, thường không cần delay lớn cho liveness/readiness.
- `periodSeconds`: tần suất kiểm tra; readiness có thể được kubelet kiểm tra sớm hơn chu kỳ cấu hình để đưa Pod vào Ready nhanh.
- `timeoutSeconds`: thời gian tối đa cho một lần probe.
- `failureThreshold`: số lần lỗi liên tiếp trước khi coi probe thất bại.
- `successThreshold`: số lần thành công liên tiếp để phục hồi trạng thái; với startup/liveness phải là 1, còn readiness có thể lớn hơn 1.
- `terminationGracePeriodSeconds`: có thể cấu hình cho Pod và, với loại probe hỗ trợ, ở mức probe khi xử lý container cần dừng; **không** nhầm trường này với ngân sách startup.

Tập hợp thời gian hiệu lực còn phụ thuộc lịch thực thi kubelet, timeout, network và thời gian startup thực. Không nên coi `periodSeconds × failureThreshold` là đồng hồ chính xác tới từng giây.

## 5. Spring Boot Actuator và Application Availability

Spring Boot Actuator cung cấp nhóm health probe phục vụ Kubernetes thông qua trạng thái sẵn sàng của ứng dụng. Khi đã thêm Actuator và bật probe health phù hợp với phiên bản Spring Boot đang dùng, thường có hai endpoint:

- `/actuator/health/liveness`: phản ánh `LivenessState`.
- `/actuator/health/readiness`: phản ánh `ReadinessState`.

Các trạng thái điển hình:

| Spring Boot | Trạng thái | Ý nghĩa Kubernetes |
| --- | --- | --- |
| `LivenessState.CORRECT` | Process được đánh giá là sống | Liveness có thể trả trạng thái thành công |
| `LivenessState.BROKEN` | Process không còn lành mạnh theo tín hiệu nội tại | Liveness báo thất bại |
| `ReadinessState.ACCEPTING_TRAFFIC` | Ứng dụng chấp nhận traffic mới | Readiness có thể trả trạng thái thành công |
| `ReadinessState.REFUSING_TRAFFIC` | Ứng dụng tạm không chấp nhận traffic mới | Readiness báo thất bại |

Trong cấu hình thông dụng, Actuator ánh xạ trạng thái UP/OUT_OF_SERVICE/DOWN ra HTTP 200/503 để kubelet hiểu. Nếu thay đổi status mapping, bảo mật hoặc base path thì phải kiểm tra HTTP status thực tế.

### 5.1. Thêm dependency Actuator

Với Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Với Gradle Groovy:

~~~groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
~~~

Ví dụ giả định project đã có Spring Boot web starter và build được ứng dụng HTTP. Không trộn version Actuator khác version Spring Boot BOM của dự án.

### 5.2. Cấu hình application.yaml

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Các tên property tương ứng với **dòng Spring Boot hỗ trợ health probes và additional paths**. Cần đối chiếu tài liệu đúng version dự án trước khi triển khai.

`management.endpoint.health.probes.enabled: true` bật nhóm readiness/liveness ngay cả khi không chạy môi trường được Spring Boot nhận diện là Kubernetes. `add-additional-paths: true` có thể công bố thêm `/livez` và `/readyz` trên **cổng ứng dụng chính** trong các phiên bản hỗ trợ. Điều này đặc biệt hữu ích khi management server chạy ở cổng riêng: probe đi qua cổng ứng dụng thật, tránh “management port khỏe nhưng server phục vụ khách hàng đã lỗi”.

Với cấu hình ví dụ, ưu tiên dùng:

~~~text
GET http://<pod-ip>:8080/livez
GET http://<pod-ip>:8080/readyz
~~~

Nếu version Spring Boot chưa hỗ trợ additional paths, hãy dùng `/actuator/health/liveness` và `/actuator/health/readiness` tại đúng port thực tế, hoặc cấu hình health group additional paths tương ứng theo tài liệu. Trong mọi trường hợp, xác minh URL và HTTP status từ **trong môi trường chạy container**, không suy đoán dựa trên file YAML.

### 5.3. Đừng dùng health tổng hợp làm cả ba probe

`/actuator/health` tổng hợp những health indicator được bật, có thể gồm DB, disk space, Redis, messaging và thành phần bên ngoài. Nếu lấy endpoint tổng hợp đó làm **liveness**, outage của DB rất dễ dẫn đến Kubernetes restart toàn bộ replica.

Một cấu hình không nên dùng trong ứng dụng có nhiều dependency:

~~~yaml
livenessProbe:
  httpGet:
    path: /actuator/health
    port: 8080
~~~

Thay bằng endpoint chỉ thể hiện liveness thực sự, ví dụ `/livez`. Tương tự, readiness có thể cần tùy chỉnh cho dependency thật sự bắt buộc để phục vụ, nhưng không tự động bao gồm mọi health indicator.

### 5.4. Thiết kế readiness tùy biến

Mặc định, health readiness của Spring Boot chủ yếu phản ánh **trạng thái sẵn sàng của ứng dụng**; nó không tự bảo đảm tất cả dependency ngoài đều còn hoạt động. Nếu ứng dụng có bước warm-up riêng, ví dụ tải danh mục bắt buộc, có thể:

1. Thực hiện warm-up có giới hạn thời gian trong lifecycle có kiểm soát trước khi báo `ACCEPTING_TRAFFIC`.
2. Tạo health indicator nội bộ cho khả năng phục vụ thực tế.
3. Chỉ đưa indicator vào **nhóm readiness**, không đưa vào liveness.
4. Chạy thử trường hợp warm-up thất bại và trường hợp dependency tạm thời mất kết nối.

Ví dụ cấu hình khi ứng dụng tự cung cấp health indicator mang ID `catalogWarmup`:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,catalogWarmup
~~~

Đây là ví dụ tùy chỉnh: `catalogWarmup` **không phải health indicator có sẵn** của Spring Boot, phải được lập trình và đăng ký trong ứng dụng trước. Cấu hình group có thể cần khai báo bổ sung tùy Spring Boot version và security policy. Đảm bảo indicator không chạy query nặng hoặc gọi network dài trên từng probe.

Nếu cần duy trì trạng thái warm-up lâu hơn lifecycle mặc định, có thể phát sự kiện thay đổi `ReadinessState` qua `ApplicationAvailability`/`AvailabilityChangeEvent` trong phần code quản lý trạng thái. Chỉ phát `ACCEPTING_TRAFFIC` sau khi hệ thống có thể nhận request, và phát `REFUSING_TRAFFIC` trước khi ngừng nhận traffic. Tránh race condition giữa sự kiện do framework công bố và sự kiện do ứng dụng tự phát; nên kiểm thử luồng này ở startup, shutdown và sau restart.

### 5.5. Security, cổng và network path

Actuator có thể bị thay đổi bởi `management.endpoints.web.base-path`, `management.server.port`, context path và Spring Security. Nếu ứng dụng cấu hình `SecurityFilterChain` riêng, kiểm tra quyền truy cập probe thay vì mặc định endpoint được cho phép.

**Kubelet gửi probe tới Pod IP và port cấu hình**, không tự đính kèm token/login của ứng dụng. Endpoint probe nên trả HTTP status phù hợp mà không yêu cầu xác thực khó cung cấp cho kubelet; hạn chế thông tin phản hồi và kiểm soát network access. Chỉ mở endpoint sức khỏe thật sự cần thiết, tránh để health detail chứa credential hoặc topology nội bộ.

Các lỗi cấu hình thường gặp: trả `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, HTTP redirect `302` sang trang login, sai HTTP/HTTPS, hoặc probe đi vào management port trong khi application port không thể nhận request. HTTP status 3xx có thể được coi thành công; không dùng chuyển hướng login như tín hiệu sức khỏe.

## 6. Manifest Deployment và Service mẫu

Ví dụ sau giả định container Spring Boot lắng nghe `8080`, health paths `/livez` và `/readyz` khả dụng trên cùng application port, image đã được build/push và namespace `java-demo` tồn tại. Thay image/tag, requests/limits và thời gian đo được cho môi trường thật; đây là mẫu dùng trong lab/staging.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: java-demo
spec:
  replicas: 3
  minReadySeconds: 5
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
        - name: app
          image: registry.example.com/catalog-api:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: java-demo
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

**Vì sao các trường được chọn?**

- `startupProbe` gọi `/livez` với chu kỳ 5 giây và tối đa 60 lần lỗi liên tiếp, tạo ngân sách khởi động khoảng **5 × 60 = 300 giây** theo cách ước tính đơn giản. Các con số phải được đo lại theo ứng dụng.
- `readinessProbe` đánh giá khả năng nhận request mới mỗi khoảng 5 giây; sau ba lần lỗi liên tiếp, Pod có thể bị đánh dấu NotReady mà JVM vẫn tiếp tục chạy.
- `livenessProbe` kiểm tra endpoint nội tại mỗi khoảng 10 giây; ba lần lỗi liên tiếp sẽ khiến kubelet khởi động lại container.
- `minReadySeconds: 5` yêu cầu Pod mới giữ trạng thái sẵn sàng liên tục đủ thời gian trước khi Deployment xem là Available cho rollout.
- `maxUnavailable: 0` và `maxSurge: 1` cố gắng duy trì số replica sẵn sàng trong cập nhật, **nếu cluster có đủ capacity** cho Pod tăng thêm. Nó không ngăn sự cố đồng thời từ dependency chung.
- `progressDeadlineSeconds: 600` giúp Deployment nhận diện rollout không đạt tiến độ theo thời hạn; Deployment báo `ProgressDeadlineExceeded`, không tự đảm bảo rollback.
- `terminationGracePeriodSeconds: 45` cung cấp ngân sách cho hook preStop nếu có, tín hiệu SIGTERM và graceful shutdown; phải khớp thời gian xử lý request của ứng dụng.

Mẫu đặt `startupProbe` trên liveness endpoint để kiểm tra giai đoạn bootstrap; **không bắt buộc startup phải đợi mọi dependency nghiệp vụ**. Sau khi startup thành công, readiness tiếp tục chặn traffic cho tới khi ứng dụng thực sự sẵn sàng.

### Vì sao không chỉ dùng initialDelaySeconds?

Nếu cold start lúc nhanh 15 giây, lúc chậm 200 giây, đặt `initialDelaySeconds: 240` sẽ buộc đợi quá lâu trên trường hợp nhanh. Nếu đặt quá ngắn, liveness có thể restart ứng dụng chậm. Startup probe cho phép **kết thúc chờ ngay khi sẵn sàng** trong khi vẫn cung cấp ngân sách đủ rộng khi khởi động chậm.

`initialDelaySeconds` vẫn hữu ích trong một số hệ thống, nhưng không giải quyết linh hoạt bằng startup probe khi thời gian khởi động dao động lớn.

## 7. Tính ngân sách thời gian và cân bằng tốc độ phát hiện lỗi

Tổng thời gian từ một sự cố đến hành động của kubelet còn phụ thuộc lịch chạy probe, timeout và ngưỡng. Đối với kiểm tra định kỳ, ước lượng sơ bộ:

\[
T_{\text{failure detection}} \approx \text{periodSeconds} \times \text{failureThreshold}
\]

Đây **không phải công thức chính xác**: một lần probe có thể xảy ra ngay sau khi lỗi, probe có timeout, có initial delay và kubelet có lịch kiểm tra riêng. Công thức giúp so sánh lựa chọn vận hành.

| Cấu hình minh họa | Ý nghĩa thời gian | Đổi lại |
| --- | --- | --- |
| Startup `5s × 60` | Cửa sổ khoảng 300 giây cho cold start | Lỗi startup thật có thể được phát hiện muộn |
| Readiness `5s × 3` | Khoảng 15 giây để rút Pod khỏi serving set sau khi probe liên tục thất bại | Có thể còn nhận một số request trong thời gian phát hiện và propagation |
| Liveness `10s × 3` | Khoảng 30 giây lỗi liên tiếp trước restart | Giảm restart vì transient hiccup nhưng deadlock kéo dài lâu hơn |

### Cách chọn ngưỡng cho Java

1. **Đo cold start:** theo dõi từ lúc container bắt đầu tới lúc endpoints boot và readiness đạt; ghi P50/P95/P99 theo CPU/memory limit và loại node.
2. **Đo độ trễ health endpoint:** khi có GC pause, load test hoặc network jitter. Một timeout quá ngắn gây false negative.
3. **Tính chi phí restart:** startup sau restart có thể chậm hơn hồi phục transient timeout; tránh dùng liveness để giải quyết vấn đề của readiness.
4. **Đặt mục tiêu thời gian failover:** cân bằng việc phát hiện nhanh với khả năng API server/service endpoint propagation và load balancer vẫn có kết nối cũ.
5. **Đo thời gian shutdown:** request dài, flush và đóng connection pool để chọn grace period.
6. **Kiểm tra rollout:** Pod Ready quá trễ có thể kéo dài Deployment rollout dù container vẫn sống; dùng `rollout status` và xem event để phân biệt.

Bài toán không phải “probe càng dày càng tốt”: health endpoint có thể bị gọi trên **mỗi Pod**; với hàng trăm Pod, endpoint thực hiện truy vấn DB hoặc gọi mạng nặng sẽ tạo tải không cần thiết, đặc biệt khi dependency đang lỗi.

## 8. Readiness ảnh hưởng thế nào tới Service và rolling update?

Service chọn Pod theo label selector và chỉ đưa endpoint đủ điều kiện vào luồng nhận traffic theo cơ chế EndpointSlice/kube-proxy/ingress implementation. Khi readiness fail, Pod thường không còn được tính là endpoint **ready**; nhưng quá trình cập nhật endpoint và lan truyền đến dataplane có độ trễ, request đang xử lý không tự biến mất.

~~~mermaid
flowchart LR
    USER["Client"] --> SVC["Service catalog-api"]
    SVC --> A["Pod A Ready"]
    SVC --> B["Pod B Ready"]
    SVC -.-> C["Pod C NotReady"]
    D["Deployment cập nhật"] --> N["Pod mới đang startup"]
    N --> W{"readiness đạt?"}
    W -->|Chưa| N
    W -->|Rồi| E["Pod mới được đưa vào tập phục vụ"]
~~~

Khi rolling update:

1. Deployment tạo Pod phiên bản mới trong giới hạn `maxSurge`.
2. Kubelet đánh giá startup rồi readiness; Pod mới chỉ có thể được tính Available khi điều kiện readiness và `minReadySeconds` đạt.
3. Deployment tiến hành giảm Pod cũ theo `maxUnavailable` và tiến độ rollout; Service/EndpointSlice thay đổi theo trạng thái endpoint.
4. Khi Pod cũ bị dừng, Kubernetes chuyển nó sang giai đoạn terminating, dataplane có thể ngừng đưa request mới vào endpoint đó sau khi nhận cập nhật.
5. Ứng dụng cần **graceful shutdown** để hoàn tất request đang chạy, tránh mất transaction hoặc cắt connection không cần thiết.

**Readiness pass không đồng nghĩa request không thể thất bại**. Ngoài probe, rollout an toàn còn cần replica đủ, đặt connection timeout, retry có kiểm soát, capacity, PDB phù hợp, cơ chế drain và ứng dụng chấp nhận tín hiệu termination.

Kiểm tra endpoint của Service:

~~~bash
kubectl -n java-demo get deployment catalog-api
kubectl -n java-demo get pods -l app=catalog-api -o wide
kubectl -n java-demo get endpointslices \
  -l kubernetes.io/service-name=catalog-api -o yaml
kubectl -n java-demo describe service catalog-api
~~~

Trong EndpointSlice, xem `conditions.ready`, `conditions.serving` và `conditions.terminating` tùy phiên bản/hành vi cluster. Không chỉ đếm Pod `Running` để suy số endpoint đang phục vụ.

## 9. Graceful shutdown: nửa còn lại của readiness

Một Deployment có health probes tốt vẫn có thể gây lỗi khi rollout nếu JVM dừng đột ngột giữa request. Kubernetes gửi tín hiệu dừng khi container cần kết thúc; Spring Boot có chế độ graceful shutdown để ngừng nhận request mới và chờ request đang xử lý trong giới hạn thời gian đã cấu hình.

Ví dụ cấu hình đã dùng:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Cần kiểm tra web server và Spring Boot version của dự án thực sự hỗ trợ graceful shutdown theo cách mong muốn. Thời gian `terminationGracePeriodSeconds` của Pod nên lớn hơn tổng thời gian cho hook preStop (nếu có), thời gian ứng dụng drain và biên dành cho hạ tầng.

### Trình tự shutdown lý tưởng

1. Cluster bắt đầu chấm dứt Pod; endpoint serving được cập nhật theo cơ chế mạng.
2. Ứng dụng chuyển sang ngừng nhận **traffic mới**, hoàn tất những request/transaction còn xử lý.
3. Spring Boot đóng các tài nguyên trong lifecycle phù hợp, sau đó container kết thúc trước grace deadline.
4. Nếu grace period hết, kubelet có thể gửi SIGKILL, làm mất cơ hội shutdown sạch.

Một số hệ thống cần `preStop` để có khoảng đệm cho external load balancer/ingress nhận thay đổi endpoint. Tuy nhiên, `preStop` tiêu tốn cùng quỹ thời gian grace period và **không nên mặc định sleep dài**. Chỉ thêm khi đã đo nhu cầu và kiểm chứng bằng traffic test; việc ngủ cũng có thể trì hoãn SIGTERM và kéo dài rollout.

Một liveness probe thất bại có thể restart container **trong khi Pod vẫn tồn tại**; vì vậy graceful shutdown vẫn quan trọng cả khi không có rolling update. Đừng cấu hình liveness quá nhạy khiến process đang bận xử lý bị restart thường xuyên.

## 10. Những vấn đề đặc thù Java/JVM

### 10.1. Startup chậm và CPU throttling

Một Java app có thể nhanh trên laptop nhưng chậm trên cluster khi `requests.cpu` thấp, CPU bị throttling hoặc node thiếu tài nguyên. Spring context, class loading, dependency injection và JPA initialization có thể kéo dài. Nếu liveness có ít thời gian chịu đựng, app sẽ vào `CrashLoopBackOff` dù không có lỗi code.

Cách xử lý: đo thời gian startup với tài nguyên gần giống production, cấu hình startupProbe đủ rộng, xem log khởi động và metrics CPU/GC. Không giải quyết bằng cách kéo dài vô hạn startup mà bỏ qua nguyên nhân image, CPU hoặc dependency.

### 10.2. Heap và memory limit

Trong container, Java heap là **một phần** của RAM sử dụng. Ngoài heap còn metaspace, thread stack, direct buffer, native memory, JIT code cache và thư viện native. Nếu heap quá sát `limits.memory`, container có thể bị kernel OOMKill trước khi liveness phát hiện.

Có thể cân nhắc flags của JDK phù hợp, ví dụ:

~~~text
-XX:MaxRAMPercentage=60.0
~~~

Đây chỉ là ví dụ giới hạn tỷ lệ heap tối đa, **không phải lựa chọn tối ưu cho mọi app**. Cần đo RSS, native memory, GC, số thread và memory headroom với memory limit thực tế. Không mặc định giải quyết `OOMKilled` bằng cách nới liveness timeout.

### 10.3. GC pause và health endpoint

Stop-the-world GC có thể khiến toàn bộ HTTP handlers tạm ngừng phản hồi. Readiness/liveness timeout quá thấp có thể đánh dấu Pod NotReady hoặc restart container. Cần đo P99 latency của probe trong stress test, cùng GC logs và CPU throttling. Liveness endpoint nhẹ vẫn chịu pause của JVM; không giả định nó luôn phản hồi dưới 100 ms.

### 10.4. Warm-up và readiness

Ứng dụng có thể mở cổng HTTP trước khi cache/index bắt buộc được nạp xong. Nếu readiness được bật ngay lúc web server mở cổng, traffic production có thể đến quá sớm. Đặt mốc `ACCEPTING_TRAFFIC` sau khi dữ liệu thiết yếu đã sẵn sàng; nếu warm-up bất đồng bộ thì quản lý readiness state theo sự kiện thực, tránh chuyển trạng thái sớm.

Ví dụ một bean chạy `ApplicationRunner` để warm-up đồng bộ (đoạn trích minh họa, phụ thuộc `CatalogWarmer` do ứng dụng cung cấp):

~~~java
@Component
public class CatalogWarmup implements ApplicationRunner {
    private final CatalogWarmer warmer;

    public CatalogWarmup(CatalogWarmer warmer) {
        this.warmer = warmer;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        // Bắt buộc có timeout/retry hợp lý trong CatalogWarmer.
        // Nếu tác vụ không thể hoàn thành, để startup fail và ghi log rõ.
        warmer.loadRequiredCatalog();
    }
}
~~~

Với luồng khởi động chuẩn, Spring Boot chỉ chuyển sang giai đoạn sẵn sàng sau các runner tương ứng, nên warm-up đồng bộ có thể là điểm kiểm soát hợp lý. Đổi lại, nó kéo dài thời gian startup và phải nằm trong ngân sách startupProbe. Nếu phụ thuộc ngoài có outage dài, cần quyết định service nên fail startup hay chạy với readiness false và retry nền.

### 10.5. Các ứng dụng không phải HTTP

Một consumer Kafka hoặc worker Java không có endpoint HTTP phục vụ client vẫn có thể cung cấp health HTTP port riêng, nhưng phải định nghĩa rõ ý nghĩa readiness: khả năng nhận partition/task, tiến độ xử lý, kết nối broker và hành vi drain. Nếu chỉ dùng cổng management, có thể phản ánh health của process mà không phản ánh consumer thực. Tùy kiến trúc, nên dùng health endpoint ứng dụng hoặc custom readiness/liveness signal. Không lấy công thức cho REST API áp thẳng vào batch Job: Job/CronJob thường dùng **exit status, retry và deadline** thay cho chiến lược Service endpoint readiness.

## 11. Kịch bản sự cố và cách quan sát

### 11.1. Pod Running nhưng NotReady

Biểu hiện:

~~~text
NAME                          READY   STATUS    RESTARTS
catalog-api-7db57fdc8b-xxx   0/1     Running   0
~~~

Phân tích: container chạy nhưng readiness không đạt. Có thể đang warm-up, endpoint trả 503, thiếu DB bắt buộc hoặc probe sai path/port/auth. Trước khi thay threshold, kiểm tra **mã HTTP thật** và log:

~~~bash
kubectl -n java-demo describe pod POD_NAME
kubectl -n java-demo logs POD_NAME --since=10m
kubectl -n java-demo get events --sort-by=.lastTimestamp
~~~

Thay `POD_NAME` bằng tên Pod thực. `describe pod` thường hiển thị sự kiện `Readiness probe failed` với lỗi kết nối/HTTP code nếu kubelet ghi nhận được.

### 11.2. CrashLoopBackOff dù app khởi động được

Biểu hiện: Pod restart nhiều lần trong vài phút, log thấy Spring bắt đầu boot nhưng bị tắt trước khi hoàn thành. Cần phân biệt:

- `Liveness probe failed` hoặc `Startup probe failed`: kubelet restart vì probe.
- `OOMKilled`, exit code 137: container vượt giới hạn bộ nhớ hoặc bị OOM; điều tra JVM memory.
- Process tự exit vì cấu hình sai, database migration lỗi, thiếu biến môi trường hoặc image entrypoint.
- Probe `401/404` do Security/base path/cổng sai.

~~~bash
kubectl -n java-demo get pod POD_NAME \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n java-demo describe pod POD_NAME
kubectl -n java-demo logs POD_NAME --previous
~~~

`--previous` chỉ có log khi Kubernetes còn giữ log của instance container trước đó. Sự hiện diện của `CrashLoopBackOff` là triệu chứng **restart lặp**, không phải một nguyên nhân độc lập.

### 11.3. DB bị outage làm mọi Pod restart

Nếu liveness dùng health tổng hợp có DB, khi DB mất kết nối tất cả Pod có thể đồng loạt fail liveness. Đúng hướng xử lý là tách dependency khỏi liveness, đánh giá readiness theo khả năng phục vụ và cải thiện retry/circuit breaker. Không cố “sửa” bằng cách tăng số replicas nếu mọi replica phụ thuộc cùng một DB.

### 11.4. Deployment đứng ở rollout

Nếu Pod mới không Ready, Deployment có thể giữ Pod cũ ở lại (tùy `maxUnavailable` và capacity) và báo rollout không tiến triển. Kiểm tra:

~~~bash
kubectl -n java-demo rollout status deployment/catalog-api
kubectl -n java-demo describe deployment catalog-api
kubectl -n java-demo get pods -l app=catalog-api -o wide
kubectl -n java-demo get events --sort-by=.lastTimestamp
~~~

Nếu thiếu node capacity hoặc quota, Pod có thể Pending trước khi probe chạy. Nếu image pull lỗi, Pod chưa có container để probe. Nếu probe sai, Pod có thể Running nhưng NotReady. Cần xác định giai đoạn lỗi trước khi điều chỉnh manifest.

### 11.5. Health check trả 200, người dùng vẫn lỗi

Liveness/readiness chỉ kiểm tra những gì endpoint được viết để kiểm tra. Một ứng dụng có thể trả `200 /livez` nhưng luồng xử lý nghiệp vụ lỗi vì DB schema, authorization, queue backlog hay upstream API. Bổ sung **synthetic checks, transaction test, tracing, SLO/error-rate alerts** cho khả năng phục vụ đầu cuối. Không gộp mọi phép kiểm tra end-to-end vào liveness vì sẽ gây restart không cần thiết.

## 12. Quy trình thực hành trên cluster staging

Giả định có một Spring Boot API chạy trong namespace `java-demo` với image `catalog-api:1.0.0` được build và public tới registry, được phép triển khai, có Service HTTP port 80 tới container port 8080. Không áp dụng trực tiếp lên production.

### Bước 1. Bật probe và xác nhận đường dẫn

Thêm Spring Boot Actuator và cấu hình `application.yaml` ở mục 5, chạy ứng dụng trong môi trường kiểm thử. Xác nhận:

~~~bash
# Kiểm tra local khi ứng dụng chạy ở 8080.
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz

# Nếu chỉ có đường dẫn Actuator mặc định:
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

Kỳ vọng sau startup: status HTTP thành công và body tương ứng `UP` trong cấu hình thông dụng. Trong giai đoạn chưa sẵn sàng, readiness có thể trả HTTP 503. Nếu các đường dẫn không tồn tại, đối chiếu Spring Boot/Actuator version, base path, port và security trước khi sửa Deployment.

### Bước 2. Triển khai và quan sát

Lưu Deployment + Service của mục 6 thành `catalog-api.yaml`, thay image phù hợp:

~~~bash
kubectl config current-context
kubectl apply -f catalog-api.yaml
kubectl -n java-demo rollout status deployment/catalog-api

kubectl -n java-demo get pods -l app=catalog-api -o wide
kubectl -n java-demo get svc catalog-api
kubectl -n java-demo get endpointslices \
  -l kubernetes.io/service-name=catalog-api
~~~

Nếu không có quyền tạo Deployment hoặc namespace, dùng môi trường được cấp; không thay RBAC production để chạy bài tập.

### Bước 3. Quan sát endpoint trên Pod cụ thể

Có thể dùng port-forward tới một Pod khi có quyền tương ứng:

~~~bash
kubectl -n java-demo port-forward pod/POD_NAME 18080:8080
~~~

Tại terminal khác:

~~~bash
curl -i http://localhost:18080/livez
curl -i http://localhost:18080/readyz
~~~

`kubectl port-forward` chỉ kiểm tra đường HTTP tới Pod được chọn; nó **không chứng minh Service hay ingress sẽ định tuyến traffic đúng**. Cần kiểm tra EndpointSlice và đường gọi dịch vụ thực sự khi đánh giá rollout.

### Bước 4. Thử ba kịch bản khác nhau

| Kịch bản staging | Thao tác giả lập | Quan sát đúng |
| --- | --- | --- |
| **Cold start chậm** | Thêm warm-up chậm được kiểm soát trong lab, dưới ngân sách startup | Startup probe thất bại tạm thời, readiness/liveness chưa chạy trước startup success; Pod không restart vô ích |
| **Ứng dụng tạm không nhận request** | Cho readiness state trả `REFUSING_TRAFFIC` hoặc indicator nghiệp vụ `DOWN` mà process vẫn sống | Pod NotReady, không được chọn làm endpoint ready; không restart chỉ vì readiness |
| **Process không tự phục hồi** | Trong lab, làm health liveness báo thất bại liên tục, hoặc tắt process có kiểm soát | Kubelet restart khi liveness vượt threshold, hoặc container tự thoát; có restartCount/event chứng minh |

Không nên cố giả lập deadlock bằng cách khóa JVM thật, làm hỏng database hay chặn mạng production. Một test endpoint hoặc feature flag chỉ dành cho staging có thể điều khiển trạng thái readiness/liveness và phải được tắt/gỡ khỏi image production.

### Bước 5. Kiểm thử rollout và shutdown

1. Tạo ba replica và kiểm tra có đủ endpoint Ready.
2. Triển khai image phiên bản mới trong staging; theo dõi `rollout status` và sự thay đổi EndpointSlice.
3. Cho một request test có thời lượng biết trước đang chạy, rồi kích hoạt rollout; xác nhận request có hoàn tất trong graceful deadline hay không.
4. Quan sát log SIGTERM, thời gian container exit, số request lỗi, trạng thái `Terminating` và ảnh hưởng của LB/Ingress.
5. Nếu xảy ra gián đoạn, điều chỉnh readiness/shutdown/probe theo nguyên nhân đo được và kiểm tra lại.

### Mẫu bảng biên bản

| Hạng mục | Dữ liệu cần ghi |
| --- | --- |
| Context/namespace, image tag, JDK/Spring Boot version | Bối cảnh và khả năng tái lập |
| CPU/memory requests/limits | Ngưỡng tài nguyên khi đo |
| Startup P50/P95/P99 | Thời gian từ container start tới mốc startup và readiness |
| Probe paths/ports/status | Kết quả HTTP liveness/readiness |
| Cấu hình period/timeout/threshold | Ngân sách phát hiện lỗi |
| Cách xử lý dependency | Thành phần nào nằm trong readiness, thành phần nào tách khỏi liveness |
| Trạng thái khi DB lỗi | Pod Ready/NotReady, số lần restart, error rate |
| Thời gian rollout/graceful shutdown | Có phục vụ và hoàn tất request đang chạy không |
| Bằng chứng | Events, `describe pod`, EndpointSlice, log, metric, tracing |
| Kết luận | PASS/FAIL/CHƯA RÕ và điều chỉnh cần thiết |

**Tiêu chí đạt:** Khi startup chậm nhưng hợp lệ, Pod không bị restart vô ích; khi readiness fail, Pod không nhận traffic mới từ Service trong giới hạn propagation và JVM vẫn chạy; khi liveness fail thật sự, có bằng chứng restart; khi rollout, không có gián đoạn vượt ngưỡng được thống nhất.

## 13. Anti-pattern cần tránh

| Anti-pattern | Tại sao sai | Cách sửa |
| --- | --- | --- |
| Dùng `/actuator/health` cho mọi probe | DB/Redis lỗi làm fail liveness và restart hàng loạt | Tách `/livez` và `/readyz` theo mục tiêu |
| Liveness gọi API bên ngoài | Sự cố bên ngoài bị nhầm thành process hỏng | Chỉ kiểm tra tín hiệu nội tại ở liveness |
| Startup probe không có, liveness quá gắt | JVM cold start bị kill giữa chừng | Thêm startupProbe và đo cold start |
| Readiness chỉ kiểm tra cổng TCP | Cổng mở nhưng warm-up/handler chưa sẵn sàng | Dùng HTTP readiness thể hiện khả năng phục vụ |
| Đặt timeout 1 giây mà không đo GC/CPU | False failure khi pause hoặc node quá tải | Đo latency P99, thiết kế ngưỡng có biên |
| Readiness kiểm tra tất cả dependency không thiết yếu | Một sự cố nhỏ loại toàn bộ Pod khỏi Service | Chỉ gate các điều kiện thực sự cần để phục vụ |
| Management port khỏe nhưng main port lỗi | Probe báo xanh sai với traffic người dùng | Probe trên application port hoặc kiểm tra trực tiếp đường phục vụ |
| Endpoint trả 302 tới login | Kubelet có thể coi HTTP 3xx là thành công | Cấu hình route health đúng, không redirect |
| Liveness dùng query DB nặng | Tạo tải và restart khi DB chậm | Health check nhẹ, cô lập dependency |
| Dùng `readinessProbe` làm giải pháp rollback | Deployment không tự rollback chỉ vì NotReady | Theo dõi rollout, có chính sách và cơ chế rollback riêng |
| Heap chiếm gần hết memory limit | OOMKilled dù health endpoint từng trả 200 | Để headroom cho native memory, đo RSS/GC |
| Bỏ graceful shutdown | Pod cũ mất request khi rolling update | Đặt grace deadline và kiểm tra drain |
| Đánh giá chỉ từ `Running` | Không biết endpoint Ready hay ứng dụng đang lỗi | Kiểm tra Pod conditions, EndpointSlice, request thật |

## 14. Câu hỏi tự kiểm tra

1. Một Spring Boot app khởi động mất 180 giây nhưng liveness restart sau 30 giây: nên thay đổi cơ chế nào và vì sao?
2. Readiness thất bại liên tục sẽ khiến kubelet **restart container** hay chỉ đánh dấu Pod NotReady? Điều kiện nào dẫn tới restart?
3. Vì sao không nên kiểm tra PostgreSQL trong liveness của mọi Pod API?
4. `startupProbe` ảnh hưởng thế nào tới thời điểm liveness/readiness bắt đầu được thực thi?
5. Khi management server dùng cổng khác với ứng dụng, tại sao probe có thể báo khỏe dù người dùng không truy cập được HTTP API?
6. Với `periodSeconds: 10` và `failureThreshold: 3`, độ trễ phát hiện lỗi chỉ có đúng 30 giây hay không? Những yếu tố nào làm sai lệch?
7. Pod `Running` và `Ready` khác nhau ở đâu? Service dùng điều kiện nào để chọn endpoint thông thường?
8. Spring Boot `ReadinessState.ACCEPTING_TRAFFIC` mặc định có chứng minh mọi dependency khỏe không? Khi nào cần thêm indicator?
9. Nếu rollout có `maxUnavailable: 0` nhưng node không đủ tài nguyên tạo Pod mới, chuyện gì có thể xảy ra?
10. Tại sao `OOMKilled` phải được điều tra từ memory/GC thay vì chỉ tăng liveness timeout?

## 15. Nguồn tham khảo

- [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — ý nghĩa và hành vi của ba probe.
- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — YAML, ngưỡng, cơ chế HTTP/TCP/exec/gRPC.
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling update, `minReadySeconds` và progress deadline.
- [Kubernetes: Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination) — termination, grace period và lifecycle.
- [Spring Boot Actuator: Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — availability state, health groups và đường dẫn probe.
- [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html) — dừng ứng dụng nhận request trong giới hạn thời gian.

Tài liệu Spring Boot có nhiều dòng phiên bản; hãy kiểm tra đúng phiên bản Boot, Actuator, JDK và web server đang sử dụng. Các giá trị threshold, CPU/memory và thời gian trong ví dụ chỉ để học, phải được đo trên workload thực tế trước khi dùng cho production.

**Ghi nhớ:** **Startup** bảo vệ quá trình khởi động hợp lệ, **readiness** bảo vệ tuyến traffic tới instance chưa sẵn sàng, còn **liveness** giúp restart process không thể tự hồi phục. Khi ba tín hiệu tách đúng trách nhiệm, Kubernetes có thể điều phối Deployment/Service theo trạng thái mong muốn mà không biến sự cố dependency hoặc khởi động chậm thành vòng lặp restart.

