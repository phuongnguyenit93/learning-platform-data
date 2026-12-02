# Readiness, liveness, startup probe và graceful shutdown

## 1. Vì sao một Pod đang chạy vẫn có thể làm ứng dụng gián đoạn?

Một nhóm triển khai API đặt hàng viết bằng Spring Boot lên **Alibaba Cloud Container Service for Kubernetes (ACK)**. Đội đã chạy ba replica và bật RollingUpdate, nhưng lúc ra phiên bản mới người dùng vẫn nhận lỗi `502`, `503`, `504` hoặc request bị cắt ngang. Nguyên nhân thường không phải “Kubernetes không tạo Pod mới” mà là **thời điểm ứng dụng sẵn sàng nhận traffic, thời điểm load balancer cập nhật backend và thời điểm process cũ dừng** không khớp nhau.

Chẳng hạn, container đã chạy nhưng JVM còn load dữ liệu; Kubernetes có thể gửi request quá sớm. Ngược lại, Pod cũ bị xóa và Java process thoát ngay trong khi gateway vẫn có kết nối tới backend cũ. Cũng có tình huống gọi một endpoint health kiểm tra RDS và dùng nó làm liveness: RDS chập chờn vài giây khiến toàn bộ Pod bị restart đồng loạt, làm sự cố nghiêm trọng hơn.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; đồng thời thiết kế kiến trúc bảo mật, có khả năng mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Triển khai và vận hành Kubernetes** này đi sâu vào bốn cơ chế phối hợp: **readiness probe, liveness probe, startup probe và graceful shutdown** của workload chạy trên ACK.

Sau bài học, người học có thể:

- Giải thích **kubelet thực hiện probe gì, trạng thái nào được thay đổi** và tác động lên traffic/việc restart.
- Phân biệt **startup chậm**, **chưa sẵn sàng**, **bị deadlock** và **đang shutdown**, không dùng chung một health check bừa bãi.
- Cấu hình HTTP, TCP, exec hoặc gRPC probes với `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `successThreshold`, `failureThreshold` phù hợp.
- Dùng **Spring Boot Actuator health groups** để có `/livez` và `/readyz` trên port chính.
- Kết hợp `preStop`, `SIGTERM`, `terminationGracePeriodSeconds`, shutdown timeout, RollingUpdate, PDB và ACK ALB/SLB connection draining.
- Quan sát `Pod Ready`, EndpointSlice, sự kiện probe failure, restart count và tỉ lệ lỗi 5xx khi nâng cấp.
- Thiết kế thí nghiệm rollout, canary và kiểm thử dừng Pod an toàn trong cluster ACK.

## 2. Tổng quan chuỗi request và nơi thực thi probe

```mermaid
flowchart TB
    CLIENT["Client web/mobile"]
    DNS["DNS / domain HTTPS"]
    ALB["ACK ALB Ingress hoặc Service LoadBalancer"]
    SVC["Kubernetes Service"]
    EPS["EndpointSlice: Pod endpoints đủ điều kiện"]
    P1["order-api Pod v1"]
    P2["order-api Pod v2"]
    K["Kubelet trên ECS worker"]
    SCH["Kubernetes controllers và scheduler"]
    CLIENT --> DNS --> ALB --> SVC --> EPS
    EPS --> P1
    EPS --> P2
    K -->|"startup/liveness/readiness probe"| P1
    K -->|"startup/liveness/readiness probe"| P2
    K -->|"Kết quả health của container"| SCH
    SCH -->|"Pod Ready / desired state"| EPS
```

**Kubelet** trên worker node chạy probe theo cấu hình của **từng container**. Probe HTTP đến Pod IP/port (trừ các tùy chọn cụ thể), TCP thử mở kết nối, exec chạy command trong container, gRPC gọi health-check protocol. Nó **không** phải yêu cầu từ trình duyệt tới domain công khai hay đường qua ALB.

Các hệ thống liên quan:

| Lớp | Cơ chế | Câu hỏi cần trả lời |
|---|---|---|
Kubelet | Startup/liveness/readiness probe | Process đã khởi động? Sống? Có nhận traffic được? |
Pod conditions | `ContainersReady`, `Ready` | Các container và readiness gates có thỏa điều kiện? |
Kubernetes Service/EndpointSlice | Backend đủ điều kiện | Service có nên định tuyến request mới tới Pod? |
Deployment | RollingUpdate, `maxSurge`, `maxUnavailable`, `minReadySeconds` | Khi nào tạo/thay Pod trong rollout? |
ACK ALB/SLB | Backend registration, health check, connection drain | LB đã thêm/bỏ backend và xử lý kết nối cũ chưa? |
Spring Boot | Actuator, lifecycle, graceful shutdown | Ứng dụng đã sẵn sàng? Có tiếp nhận request mới không? |
Business services | RDS, Redis/Tair, OSS, MQ | Dependency nào thật sự chặn phục vụ và cần retry? |

**Một Pod Running không đồng nghĩa Ready.** `Running` là pha của Pod, còn `Ready` là condition phản ánh việc có thể phục vụ theo các tiêu chí đã khai báo. Pod có thể đang Running nhưng `READY 0/1` vì startup chưa xong hoặc readiness đang thất bại.

## 3. Ba loại probe: khác nhau về mục đích và hậu quả

| Probe | Câu hỏi chính | Khi thất bại đủ ngưỡng | Có restart container? | Có ảnh hưởng traffic Service? |
|---|---|---|---|---|
**startupProbe** | Container **đã khởi động** chưa? | Kubelet coi quá trình startup thất bại và restart container theo policy | **Có** | Chưa cho readiness/liveness chạy cho đến khi startup thành công |
**livenessProbe** | Container còn **sống và có khả năng tiến triển** không? | Kubelet restart container theo `restartPolicy` | **Có** | Gián tiếp khi restart, không phải cơ chế drain |
**readinessProbe** | Container **đang sẵn sàng nhận traffic** không? | Pod không Ready, endpoint không được chọn cho request thường | **Không** | **Có**, ảnh hưởng đến Service/EndpointSlice |

Một container có thể không khai báo probe nào. Việc thiếu liveness **không có nghĩa** nếu process thoát thì Kubernetes sẽ bỏ qua: kubelet vẫn có hành vi restart theo `restartPolicy`. Probe chỉ là cơ chế phát hiện tình trạng ứng dụng **chưa tự thoát** hoặc **chưa đủ điều kiện phục vụ**.

### 3.1. Startup probe: bảo vệ giai đoạn khởi động

Đặc biệt hữu ích khi JVM cold start, load cấu hình, verify certificate, khởi tạo cache hoặc chạy migration phụ thuộc. Khi `startupProbe` được khai báo, **liveness và readiness chưa thực hiện cho tới khi startup probe thành công**. Sau khi đã thành công một lần trong vòng đời container, startup probe **không tiếp tục chạy định kỳ**; liveness và readiness bắt đầu hoạt động bình thường.

Thường cho startup probe kiểm tra endpoint cơ bản giống liveness; readiness sẽ xác nhận chi tiết hơn sau đó. Không dùng startup probe như timeout chờ RDS sống mãi: cần phân biệt ứng dụng startup deadlock với dependency tạm thời unavailable.

### 3.2. Liveness probe: chỉ restart khi process khó có thể tự phục hồi

Liveness nên trả lời “process đang chạy được logic cơ bản không”, **không yêu cầu RDS, OSS hoặc service bên ngoài phải luôn online**. Nếu DB outage xảy ra, restart mọi container thường không sửa DB mà còn tăng connection storm, thời gian JVM warm-up và mất phần capacity đang hoạt động.

Một ứng dụng tự crash/exit khi gặp lỗi không thể phục hồi có thể không cần liveness quá phức tạp. Với web server có khả năng deadlock, endpoint liveness HTTP đơn giản trên **port phục vụ thật** hữu ích hơn một shell command luôn trả zero dù web server bị kẹt.

### 3.3. Readiness probe: rút/đưa traffic, không restart

Readiness được thực hiện **trong suốt vòng đời** container sau khi startup gate hoàn tất. Khi thất bại đủ ngưỡng, kubelet đánh dấu container unready và Pod có thể thành `Ready=False`; Kubernetes cập nhật Service endpoint để không chọn Pod đó cho **request mới** qua đường Service. Khi readiness lại thành công, Pod có thể Ready lại.

Readiness là nơi biểu diễn:

- App đã hoàn tất khởi tạo và đang chấp nhận request.
- Các dependency **thiết yếu trực tiếp để xử lý request** có thể sử dụng ở mức phù hợp; phải giới hạn timeout và cân nhắc fallback.
- App đang quá tải hoặc đang chuyển sang chế độ drain, không nên nhận traffic mới.

Không biến readiness thành một loạt truy vấn đắt tiền tới mọi service hoặc đến DB ở mỗi 5 giây. Nếu mọi replica đều trả unready khi dependency chung lỗi, Service sẽ **không còn backend đủ điều kiện**, khiến việc khôi phục trở nên khó quan sát. Thiết kế readiness phụ thuộc nghiệp vụ và cách retry/degrade, không chỉ “ping hết mọi thứ”.

## 4. Kết quả probe và tính chất không đồng bộ

Kubernetes probe có ba loại kết quả logic: **Success**, **Failure** và **Unknown** (chẳng hạn không thể xác định). Không nên đồng nhất mọi lỗi HTTP từ bên ngoài với probe failure, vì đây là hai đường kiểm tra khác nhau.

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Starting: startup chưa đạt, còn ngưỡng
    Starting --> Restarting: startup fail đủ ngưỡng
    Starting --> Unready: startup thành công
    Unready --> Ready: readiness thành công
    Ready --> Unready: readiness thất bại
    Unready --> Restarting: liveness thất bại đủ ngưỡng
    Ready --> Restarting: liveness thất bại đủ ngưỡng
    Restarting --> Starting: container restart
    Ready --> Terminating: Pod được xóa hoặc rollout
    Unready --> Terminating: Pod được xóa hoặc rollout
    Terminating --> [*]: grace kết thúc / process thoát
```

Sơ đồ là **mô hình rút gọn** của trạng thái health/traffic, không phải toàn bộ `PodPhase` trong Kubernetes. Việc `Ready` đổi sẽ được API server và controller truyền tới Service/EndpointSlice và LB theo cơ chế đồng bộ **bất đồng bộ**. Bởi vậy readiness vừa fail không đảm bảo **mọi proxy và kết nối còn mở** ngừng gửi request ngay tức khắc.

## 5. Cách kubelet kiểm tra: HTTP, TCP, exec, gRPC

| Mechanism | Cấu hình | Khi nào hữu ích? | Giới hạn |
|---|---|---|---|
**HTTP GET** | `httpGet.path`, `port`, `scheme` | Web/API Spring Boot, health endpoints có ngữ nghĩa | HTTP status cần đúng; endpoint không nên chậm/đòi login |
**TCP socket** | `tcpSocket.port` | Chỉ cần chắc chắn port mở hoặc giao thức đặc biệt | **Không chứng minh** app đã xử lý nghiệp vụ được |
**Exec** | `exec.command` | Kiểm tra trạng thái trong container, không có HTTP server | Tốn process/CPU, image tối giản có thể không có shell |
**gRPC health** | `grpc.port`, `service` | gRPC server hỗ trợ gRPC Health Checking Protocol | Port phải số, không hỗ trợ mọi tùy chọn HTTP, cần TLS/hostname phù hợp kiến trúc |

### 5.1. HTTP probe: trả status 2xx/3xx khi khỏe

Với HTTP probe, kubelet thường coi **status code từ 200 đến dưới 400** là thành công. Vì `302` cũng có thể được coi là success trong trường hợp không follow redirect ngoài host, **không cấu hình health endpoint bị redirect sang login**; nên trả `200` rõ ràng hoặc `503` khi không sẵn sàng. Kiểm tra redirect/HTTP/HTTPS theo đúng version kubelet đang sử dụng.

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 1
```

Kubelet gửi request tới **Pod IP**, không cần external Ingress. Nếu app chỉ lắng nghe `127.0.0.1` thay vì interface mà Pod IP đi tới, HTTP probe có thể thất bại. Ngoài ra, probe vào **management port riêng** có thể thành công trong khi cổng 8080 chính không accept; nên thử đường health trên main server port khi phù hợp.

### 5.2. TCP probe: kết nối được chưa chắc phục vụ được

```yaml
livenessProbe:
  tcpSocket:
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

TCP probe chỉ kiểm tra bắt tay kết nối. Nếu port vẫn mở nhưng worker thread deadlock hoặc DB connection pool cạn, probe có thể vẫn báo xanh. Với HTTP web service, HTTP probe có endpoint riêng thường có ngữ nghĩa tốt hơn.

### 5.3. Exec probe: kiểm tra local command

```yaml
readinessProbe:
  exec:
    command:
      - /bin/sh
      - -c
      - test -f /tmp/application-ready
  periodSeconds: 5
  timeoutSeconds: 2
```

Mẫu này chỉ để minh họa cách kiểm tra file **được ứng dụng quản lý**, không dùng một file được tạo vĩnh viễn từ lần chạy cũ. Image distroless thường **không có `/bin/sh`**; exec phải dùng command tồn tại trong image. Đừng tạo hàng nghìn process mỗi giây chỉ để probe.

### 5.4. gRPC health check

```yaml
readinessProbe:
  grpc:
    port: 9090
    service: readiness
  periodSeconds: 5
  timeoutSeconds: 2
```

Endpoint 9090 phải triển khai **gRPC Health Checking Protocol**, không phải cứ một gRPC server lắng nghe là đủ. Built-in gRPC probe đã ổn định từ Kubernetes 1.27; không hỗ trợ tên port ở `grpc.port` và không cấu hình TLS bằng tham số `grpc` này. Nếu có nhiều port/TLS/mTLS đặc biệt, cần thiết kế cơ chế probe tương thích, không bỏ qua bảo mật.

## 6. Các tham số thời gian và công thức thiết kế

| Tham số | Mặc định thường gặp | Ý nghĩa | Điều dễ sai |
|---|---|---|---|
`initialDelaySeconds` | 0 | Trì hoãn lần probe đầu sau container start (hoặc sau startup success tùy probe) | Dùng 60 giây cố định che lỗi startup không dự đoán |
`periodSeconds` | 10 | Chu kỳ giữa các lần kiểm tra | Quá ngắn có thể tạo tải lớn, đặc biệt exec |
`timeoutSeconds` | 1 | Giới hạn thời gian mỗi lần kiểm tra | 1 giây quá thấp trên app chậm có thể fail giả |
`failureThreshold` | 3 | Số lần fail liên tiếp để kết luận | Liveness quá nhạy gây restart loop |
`successThreshold` | 1 | Số lần success liên tiếp để đổi về healthy | Với startup và liveness **phải là 1** |
`terminationGracePeriodSeconds` | 30 tại Pod | Thời gian kubelet dành cho shutdown | Không cộng thời gian preStop và app shutdown |

Ví dụ startup probe:

```yaml
startupProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
```

Có **24 lượt fail × chu kỳ 5 giây ≈ cửa sổ startup khoảng 120 giây** để ứng dụng lên trạng thái health. Đây là **ước lượng để sizing**: thời gian thực có thể khác do scheduling, timeout, initial delay, nút mạng và lần probe đầu; không coi đây là deadline chính xác đến giây.

Với liveness:

```yaml
livenessProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Nếu có ba lần liveness failure liên tiếp, kubelet sẽ xử lý container theo `restartPolicy` (thường là Always trong Deployment). **Không có công thức đơn giản** khẳng định restart đúng tại `3×10=30` giây sau khi app treo; sự kiện probe và retry phụ thuộc lịch thực thi.

**Cửa sổ shutdown không phải probe window.** `terminationGracePeriodSeconds` tính từ lúc Pod bắt đầu termination, bao gồm preStop và giai đoạn app xử lý SIGTERM. Không đặt nó chỉ bằng `spring.lifecycle.timeout-per-shutdown-phase` mà bỏ qua thời gian đồng bộ ALB/backend.

## 7. Spring Boot Actuator: thiết kế liveness và readiness đúng vai trò

Spring Boot Actuator cung cấp các **health groups** phục vụ Kubernetes. Khi bật probes (Spring Boot tự nhận diện một số môi trường Kubernetes được hỗ trợ), nhóm liveness và readiness có thể được truy vấn tại:

```text
GET /actuator/health/liveness
GET /actuator/health/readiness

Nếu bật additional paths trên main server port:
GET /livez
GET /readyz
```

Theo tài liệu Spring Boot, **liveness** được mô hình hóa qua `LivenessState`, **readiness** qua `ReadinessState` của `ApplicationAvailability`. Chúng là **trạng thái vòng đời**, không phải mặc định “ping RDS, OSS, Redis, Kafka và tất cả bên thứ ba”. Mặc định Spring Boot không tự đưa tất cả external health indicators vào hai nhóm.

### 7.1. Dependency ứng dụng

Với Maven, ứng dụng Spring Boot cần Actuator:

```xml
<!-- Đặt trong pom.xml ứng dụng có quản lý phiên bản Spring Boot. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Không cần viết controller `/livez` bằng tay nếu Actuator health groups phù hợp. Cần kiểm tra version Spring Boot thực tế, đường dẫn `management.endpoints.web.base-path` nếu đã thay đổi, các filter của Spring Security và cấu hình cổng quản trị.

### 7.2. application.yml gợi ý

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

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
```

Ý nghĩa:

- `server.shutdown: graceful`: yêu cầu web server được hỗ trợ dừng nhận request mới và cố hoàn tất request còn chạy theo khả năng của container HTTP.
- `spring.lifecycle.timeout-per-shutdown-phase: 25s`: timeout **mỗi pha** trong shutdown lifecycle của Spring, **không phải** tổng timeout tuyệt đối của toàn bộ quy trình Pod termination. Với nhiều phase/cleanup, thời gian thực có thể dài hơn.
- `management.endpoint.health.probes.enabled: true`: bật riêng probe health groups, hữu ích khi môi trường không được nhận diện tự động.
- `add-additional-paths: true`: gắn `/livez` và `/readyz` trên **main server port**. Điều này tránh tình huống cổng Actuator 9090 còn khỏe nhưng HTTP main port 8080 bị nghẽn.
- `exposure.include` là ví dụ giới hạn endpoints; chỉ expose những mục cần thiết và có kiểm soát mạng. Trên production, có thể chỉ cần `health`.

**Không đưa `/actuator/env`, `/actuator/heapdump` hoặc endpoint quản trị nhạy cảm lên Internet** chỉ để cấu hình probe. Kubernetes kubelet có thể gọi health trên Pod network; giới hạn quyền và traffic ở network/security policy phù hợp.

### 7.3. Trạng thái Actuator trong startup và shutdown

| Giai đoạn | Liveness state | Readiness state | Tác động |
|---|---|---|---|
Đang khởi tạo Spring context | Có thể `BROKEN`/chưa trả HTTP | `REFUSING_TRAFFIC` | Startup probe phải cho đủ thời gian |
Web server đã lên nhưng startup tasks chưa hoàn tất | `CORRECT` | `REFUSING_TRAFFIC` | Readiness vẫn fail, chưa nhận traffic |
App đã phục vụ được | `CORRECT` | `ACCEPTING_TRAFFIC` | Readiness đạt, Pod có thể Ready |
Nhận yêu cầu shutdown | Có thể còn `CORRECT` | Chuyển `REFUSING_TRAFFIC` | Không nhận request mới, xử lý request đang chạy |
Context đóng xong | Không còn endpoint | Không còn endpoint | Container thoát, Kubernetes thay Pod |

Nếu dùng callback `ApplicationReadyEvent` hoặc khởi tạo cache bất đồng bộ sau event này, cần bảo đảm app **thật sự** sẵn sàng trước khi readiness chuyển xanh. Một tác vụ chạy riêng sau khi context Ready có thể làm ứng dụng báo Ready quá sớm; phải thiết kế trạng thái/health indicator phù hợp.

### 7.4. Khi nào được kiểm tra dependency?

| Dependency | Trong liveness? | Trong readiness? | Lý do |
|---|---|---|---|
JVM/web server nội bộ | Có, qua endpoint nhẹ | Có thể | Đo sức khỏe chính process |
RDS dùng cho mọi endpoint, mất tạm thời | **Không** | Cân nhắc kỹ | Nếu tất cả Pod cùng fail, có thể làm Service không còn backend |
Redis cache có fallback | Không | Thường không | Mất cache không có nghĩa app không thể phục vụ |
OSS dùng cho upload nhưng không dùng cho GET catalog | Không | Thường không cho toàn app | Endpoint khác vẫn hoạt động |
Consumer MQ riêng | Không cho HTTP liveness | Tách health của consumer khi cần | Không khiến mọi HTTP Pod unready vì MQ |
Warm-up cache bắt buộc mỗi Pod | Không sau startup | **Có thể** | Chỉ cho traffic khi instance-local cache đã sẵn sàng |

Nếu cần, hãy dùng health indicator **nhẹ, timeout ngắn và có cache kết quả** thay vì thực hiện truy vấn database sâu sau mỗi 5 giây. Health endpoint là cơ chế điều phối năng lực phục vụ, không thay thế APM, synthetic transaction và cảnh báo lỗi dependency.

## 8. Deployment mẫu: startup, liveness, readiness và preStop

Đây là mẫu tự chứa dùng để học cấu hình cho Spring Boot trên ACK. Thay image, namespace, resource requests và endpoint theo ứng dụng thật; không áp nguyên xi lên production khi chưa đo startup/shutdown.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 360
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: app
          image: registry.example.com/commerce/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              memory: "2Gi"
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - sleep 8
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

### 8.1. Những điều ví dụ bảo đảm và chưa bảo đảm

- `maxSurge: 1` cho phép thêm một Pod trong rollout, vì vậy cluster cần **headroom** cho Pod mới. `maxUnavailable: 0` không chủ động giảm số replica khả dụng trong quá trình Deployment rolling update; nó không chống lỗi node/AZ đột ngột.
- `minReadySeconds: 10` giữ Pod ở trạng thái ready ổn định trước khi được tính là Available cho rollout. **Không đồng nghĩa** load balancer ngoài Kubernetes đã hoàn tất registration; điều này cần readiness gate hoặc cấu hình LB thích hợp.
- `progressDeadlineSeconds: 360` phát hiện rollout không có tiến triển kịp thời. Khi timeout, Deployment có thể báo `ProgressDeadlineExceeded`; không được hiểu rằng Kubernetes tự rollback theo mặc định.
- `startupProbe` mở khoảng khởi động minh họa gần 120 giây, sau đó liveness/readiness mới được thực thi.
- `preStop: sleep 8` **chỉ tạo khoảng đệm đồng bộ routing**, không phải graceful shutdown của ứng dụng. Spring Boot phải nhận SIGTERM và hoàn thành in-flight requests. Image ví dụ phải **có `/bin/sh` và lệnh `sleep`**; distroless image có thể không có.
- `terminationGracePeriodSeconds: 50` phải được đánh giá lại so với preStop 8 giây, Spring lifecycle 25 giây mỗi phase, job cleanup thực tế, request duration và LB draining. **Không đủ** cho request cần vài phút.
- Có ba replica **không tự tạo đa AZ**. Cần cấu hình node pools, topology spread, DB/OSS và ingress phù hợp nếu yêu cầu chịu lỗi AZ.
- YAML không đưa vào các Secrets, RBAC, NetworkPolicy, Pod security, resource quotas hoặc monitoring; đây là **mẫu học tập có chủ đích**, không phải cấu hình production đầy đủ.

### 8.2. Mẫu PodDisruptionBudget bổ sung

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: commerce
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-api
```

PDB bảo vệ **voluntary eviction** (ví dụ drain node) trong giới hạn của Kubernetes. Nó không ngăn Pod chết vì node outage, lỗi ứng dụng hoặc các nguyên nhân không tự nguyện; cũng không làm readiness/liveness hoạt động đúng nếu endpoint bị cấu hình sai.

## 9. Vòng đời một Pod bị xóa: preStop, SIGTERM, SIGKILL

Một Pod trong Deployment có thể bị chấm dứt vì rollout, scale-in, node drain, eviction hoặc thao tác xóa chủ động. Với Pod **được xóa theo quy trình graceful**, các diễn biến chính:

```mermaid
sequenceDiagram
    autonumber
    participant API as Kubernetes API/control plane
    participant EPS as EndpointSlice và LB controller
    participant K as Kubelet tại worker
    participant H as preStop hook
    participant J as JVM / Spring Boot
    participant C as Client
    API->>API: Đánh dấu Pod Terminating; bắt đầu grace countdown
    par Cập nhật backend
        API->>EPS: Tình trạng Pod đang terminating
        EPS->>EPS: ready=false / cập nhật route, LB target
    and Dừng container
        API->>K: Thông báo Pod termination
        K->>H: Chạy preStop (nếu có)
        H->>H: Cho route propagation / drain có thời gian
        H-->>K: Hook hoàn tất
        K->>J: SIGTERM (mặc định)
        J->>J: Ngừng nhận request mới, xử lý in-flight
        J-->>K: Process thoát trước deadline
    end
    C-->>EPS: Request sau khi bỏ backend đi tới Pod khác
    Note over K,J: Quá grace deadline: SIGKILL nếu process còn sống
```

**Điểm trọng yếu:** `preStop` chạy **trước SIGTERM**, nhưng **không có một grace period riêng**. Pod được đánh dấu terminating và đồng hồ `terminationGracePeriodSeconds` bắt đầu trước khi preStop chạy. Kubelet chờ hook xong rồi gửi TERM tới process của container; sau deadline, process còn chạy sẽ bị force-kill.

### 9.1. Trạng thái EndpointSlice trong quá trình terminating

Ở Kubernetes hiện đại, endpoint của Pod terminating **không nhất thiết bị xóa tức thì khỏi EndpointSlice**. Nó được đánh dấu `terminating: true` và `ready: false` (để tương thích với hệ thống routing cũ). Điều kiện `serving` có thể giúp thành phần hỗ trợ connection draining biết endpoint còn hoàn tất kết nối cũ hay không.

Không hiểu `ready: false` là “mọi connection đã được đóng”: LB controller, kube-proxy, ALB/CLB, HTTP keep-alive và WebSocket có cơ chế truyền trạng thái và drain riêng. **Không có bảo đảm tuyệt đối thời điểm request cuối cùng sẽ ngừng tới Pod cũ** chỉ bằng readiness probe.

### 9.2. PID 1 và tín hiệu đến JVM

Container runtime gửi tín hiệu dừng đến process chính (thường là PID 1). Nếu entrypoint của image là:

```dockerfile
# Chỉ minh họa cách để JVM nhận tín hiệu trực tiếp.
ENTRYPOINT ["java", "-jar", "/app/order-api.jar"]
```

JVM có thể nhận SIGTERM để Spring Boot chạy quy trình shutdown. Ngược lại:

```dockerfile
# Cần kiểm tra: shell làm PID 1 và có thể không chuyển tiếp tín hiệu đúng.
ENTRYPOINT java -jar /app/order-api.jar
```

Trong shell form, không mặc định SIGTERM đến JVM đúng cách. Nếu phải dùng shell script, đảm bảo `exec java ...` để thay tiến trình shell. Với distroless image, phải kiểm tra runtime entrypoint và công cụ hiện có cho preStop.

### 9.3. Sidecar containers cũng cần lifecycle

Nếu Pod dùng sidecar (proxy, log collector, mesh), việc gửi tín hiệu và dừng sidecar có thể ảnh hưởng request đang xử lý. Kubernetes có semantics đặc biệt cho **native sidecar containers** ở những phiên bản hỗ trợ, trong đó sidecar có thể được dừng sau main containers theo thứ tự phù hợp. Với sidecar bình thường không có cơ chế này, không giả định thứ tự chấm dứt được bảo đảm. Cần kiểm tra implementation/version và đo request drain thực tế.

## 10. Graceful shutdown trong Spring Boot không đồng nghĩa với Pod drain

Với `server.shutdown: graceful`, khi nhận shutdown signal, web server được hỗ trợ cố dừng nhận **kết nối/request mới** và đợi request in-flight hoàn tất trong giới hạn lifecycle. Spring Boot phát sự kiện vòng đời, thay readiness state sang `REFUSING_TRAFFIC` và đóng context theo cơ chế Spring.

Tuy nhiên, Spring Boot **không thể tự quyết định** ACK ALB đã bỏ IP Pod ra khỏi backend server group hay chưa. Do đó phải phối hợp với thời gian đồng bộ **ingress/backend registration**, không chỉ cấu hình Java.

### 10.1. HTTP request ngắn

Ví dụ request `POST /orders` thường hoàn tất trong 0,5 giây. Khi Pod nhận SIGTERM, server graceful có thể cho request đang xử lý hoàn thành, ngừng request mới và đóng resources sau đó. Cần bảo đảm process không bị kill trước lúc response hoặc transaction đã commit.

### 10.2. Giao dịch dài, upload và streaming

Một request tải file 5 GB, truy vấn báo cáo 2 phút, SSE stream, WebSocket session hoặc gRPC stream không phù hợp với mọi chính sách drain 30 giây. Có thể phải:

- Chuyển tác vụ dài sang **async job/queue**, trả job ID cho client, lưu trạng thái bên ngoài Pod.
- Cho phép client **retry an toàn** bằng idempotency key ở giao dịch có side effects.
- Có checkpoint/resume cho batch, commit offsets đúng với xử lý message.
- Tăng termination grace phù hợp khi cơ sở hạ tầng cho phép; theo dõi khả năng drain thực, không đặt thời gian vô hạn.
- Thiết kế giao thức đóng WebSocket/SSE/gRPC, phát tín hiệu reconnect và đưa client sang backend khác.

**Không coi thời gian grace dài là bảo đảm tuyệt đối:** node hỏng, OOMKill, spot interruption hoặc force-delete vẫn có thể làm mất process trước khi cleanup. Phải có cơ chế an toàn ở **application/data layer**.

### 10.3. Background job, consumer và scheduler

Với Kafka/RocketMQ/MNS hoặc job xử lý sự kiện, readiness HTTP không bảo vệ toàn bộ vòng đời consumer. Khi shutdown:

1. Ngừng nhận **batch/message mới**.
2. Đợi hoặc checkpoint các task đang chạy theo giới hạn.
3. Commit offset/ack **đúng sau khi** side effects hoàn tất theo mô hình xử lý.
4. Đóng consumer thread, DB connections, file handles và telemetry export.
5. Thoát process trước grace deadline.

Nếu job không thể hoàn thành kịp, cần **at-least-once + idempotent processing** hoặc transaction phù hợp; không ack message trước khi ghi dữ liệu rồi kỳ vọng shutdown sẽ luôn bảo đảm hoàn tất.

## 11. ACK ALB/SLB: vì sao Pod Ready chưa đủ cho zero-downtime?

Trong ACK, lớp north-south có thể là **Application Load Balancer (ALB) Ingress**, **Classic Load Balancer (CLB/SLB) Service LoadBalancer**, NLB hoặc gateway khác. Các controller đồng bộ backend server group theo trạng thái Kubernetes **bất đồng bộ**.

Hai tình huống lỗi phổ biến:

1. **Pod mới vừa Ready nhưng ALB chưa thêm target và health-check backend xong.** Deployment bắt đầu xóa Pod cũ quá sớm, tạo khoảng trống có thể sinh 502/503/504.
2. **Pod cũ đã nhận SIGTERM/thoát nhưng ALB chưa deregister backend.** Trong khoảng đó, ALB vẫn thử kết nối tới target vừa dừng.

Tài liệu ACK tháng 11/2026 khuyến nghị phối hợp **readiness probes, readiness gates, preStop và LB connection draining** để hạn chế mất traffic khi rolling update. Mỗi cơ chế giải quyết **một phần khác nhau**.

| Cơ chế | Khắc phục lỗ hổng |
|---|---|
Readiness probe | Pod chỉ được coi đủ điều kiện khi app thực sự phục vụ |
Readiness gate | Chờ thông tin ALB/SLB target đăng ký/healthy khi controller hỗ trợ |
preStop delay/drain hook | Giữ process còn sống để controller có thời gian bỏ backend cũ |
App graceful shutdown | Hoàn tất request đang chạy khi đã ngừng tiếp nhận request mới |
ALB/SLB connection draining | Quản lý kết nối/tác vụ đã vào backend trước khi bỏ target |
RollingUpdate + PDB | Duy trì đủ replica trong thay đổi có kế hoạch |

### 11.1. Connection drain của ALB không giữ container sống hộ Kubernetes

Với **ALB Ingress**, connection draining có timeout riêng. ACK documentation nhấn mạnh **ALB không bảo đảm Pod vẫn chạy tới khi draining hoàn tất**; cần `terminationGracePeriodSeconds` và preStop xử lý ở Kubernetes/app. Nếu đặt ALB draining 60 giây nhưng Pod chỉ sống thêm 20 giây, kết nối in-flight có thể bị cắt vì target đã chết.

Một số tính năng annotation ALB Ingress:

```yaml
# Fragment metadata.annotations trên resource Ingress dùng ALB.
# Chỉ áp khi ALB Ingress Controller và version hiện tại hỗ trợ.
alb.ingress.kubernetes.io/connection-drain-enabled: "true"
alb.ingress.kubernetes.io/connection-drain-timeout: "30"
```

Giá trị annotation cụ thể cần đối chiếu tài liệu ALB Ingress tại thời điểm triển khai. **Không copy annotation ALB sang CLB Service** vì đó là hai implementation khác.

### 11.2. Với Service LoadBalancer dùng CLB/SLB

ACK cũng có annotation cho **Service type LoadBalancer** dùng CLB/SLB:

```yaml
# Fragment metadata.annotations trên Kubernetes Service được CLB hỗ trợ.
service.beta.kubernetes.io/alibaba-cloud-loadbalancer-connection-drain: "on"
service.beta.kubernetes.io/alibaba-cloud-loadbalancer-connection-drain-timeout: "30"
```

Những annotation này không áp dụng tự động cho mọi NLB/ALB/gateway và có điều kiện về listener/protocol. Kiểm tra kỹ **loại LB thực tế, controller version, health check timeout và backend routing mode**. Connection draining không thay thế readiness/liveness hoặc logic nghiệp vụ khi request chạy lâu.

## 12. Readiness gates: nối Kubernetes Ready với sức khỏe target ALB

Ở ACK ALB Ingress được hỗ trợ, controller có thể quản lý custom condition **`target-health.alb.k8s.alibabacloud`**. Khi Pod template khai báo readiness gate này, condition phải được controller đặt `True` theo trạng thái target ALB phù hợp trước khi Pod được coi là Ready.

```yaml
# Fragment: spec.template.spec trong Deployment có ALB Ingress hỗ trợ.
readinessGates:
  - conditionType: target-health.alb.k8s.alibabacloud
```

Đây **không phải** một probe thứ tư của kubelet. Readiness gate yêu cầu một controller có trách nhiệm cập nhật **Pod condition**. Nếu controller bị thiếu, thiếu quyền, chưa được bật hoặc condition đặt sai, Pod có thể bị **ContainersReady=True nhưng Ready=False vô thời hạn**.

### 12.1. Điều gì xảy ra khi Pod mới lên?

```mermaid
sequenceDiagram
    autonumber
    participant D as Deployment Controller
    participant P as Pod v2
    participant K as Kubelet
    participant A as ACK ALB Ingress Controller
    participant LB as ALB Backend Group
    D->>P: Tạo Pod v2
    K->>P: startup → liveness/readiness
    P-->>K: HTTP /readyz = 200
    K-->>D: ContainersReady=True
    A->>LB: Register target IP Pod v2
    LB-->>A: Target đạt điều kiện health
    A->>P: Cập nhật readinessGate condition=True
    P-->>D: Pod Ready=True
    D->>D: Xét minReadySeconds/rollout, sau đó thay Pod cũ
```

Flow là mô hình ý tưởng, thời điểm cụ thể phụ thuộc controller/health check. Pod Ready qua các health group nhưng gate chưa True **không được tính là sẵn sàng**, giảm nguy cơ cắt traffic lúc đổi backend.

### 12.2. Không copy readiness gate giữa các loại LB

Tài liệu ACK về **Service LoadBalancer/SLB** cũng minh họa condition có dạng `service.readiness.alibabacloud.com/<service-name>` với controller và version phù hợp. Điều kiện này **không đồng nghĩa** với `target-health.alb.k8s.alibabacloud` của ALB Ingress. Một Pod không nhất thiết có thể dùng cùng một readiness gate cho mọi mô hình Service, Ingress hay gateway.

Trước khi bật, phải xác nhận:

- Loại ACK cluster, Kubernetes version và ALB/SLB controller được hỗ trợ.
- Condition name đúng case và đúng cấu hình Service/Ingress.
- Controller có quyền patch Pod status và đang reconcile target khỏe.
- `kubectl describe pod` hiển thị readiness gate condition thực sự thay đổi khi backend healthy.
- Trong rollout test, Pod cũ **chưa** bị xóa khi Pod mới chỉ `ContainersReady` mà chưa `Ready`.

## 13. RollingUpdate, PDB và thứ tự đưa phiên bản mới vào phục vụ

Trong Deployment, `RollingUpdate` thay Pod dần thay vì dừng tất cả cùng lúc. Tuy nhiên việc rollout an toàn đòi hỏi cả:

- **Năng lực dự phòng:** cluster còn CPU/RAM, IP, quota ECS/ENI và headroom để chạy `maxSurge`.
- **Readiness đúng nghiệp vụ:** Pod mới không báo sẵn sàng khi app/route chưa thật sự phục vụ.
- **Backend LB đã sẵn sàng:** dùng readiness gates khi ACK ALB/SLB controller hỗ trợ và kiến trúc cần.
- **PreStop và graceful process exit:** Pod cũ không chết trước khi route và kết nối đã chuyển phù hợp.
- **PDB đối với voluntary disruptions:** node drain hay upgrade không tự làm mất quá nhiều replica.

### 13.1. Tính `maxSurge` và `maxUnavailable`

Giả sử Deployment có `replicas: 3`:

| Cấu hình | Ý nghĩa trong rollout | Hệ quả |
|---|---|---|
`maxSurge: 1` | Có thể tạo tối đa một Pod bổ sung (tổng khoảng 4) | Cần capacity cho Pod thứ tư |
`maxUnavailable: 0` | Không chủ động làm số Available thấp hơn 3 trong update | Rollout có thể đợi nếu Pod mới không Ready |
`minReadySeconds: 10` | Pod phải Ready ổn định 10 giây trước khi được tính Available | Giảm rủi ro Pod “xanh rồi đỏ” ngay |
`progressDeadlineSeconds: 360` | Giới hạn thời gian không có tiến triển | Deployment báo lỗi deadline, **không auto rollback mặc định** |

Nếu kết hợp `maxUnavailable: 0` và readiness gate bị lỗi, rollout có thể **kẹt** nhưng ít nhất không chủ động xóa Pod đang phục vụ trước khi Pod mới Ready. Đó là tín hiệu cần sửa gate, không phải lý do để tắt readiness tùy tiện.

### 13.2. Deployment status khác Pod status

`kubectl get deployment` có thể báo `READY 3/3` nhưng vẫn cần xem `AVAILABLE`, `UP-TO-DATE`, rollout condition và Pod đang Terminating. Một Pod có thể `ContainersReady=True` nhưng Pod `Ready=False` do `readinessGates`. Mặt khác, một Pod có `Ready=True` nội bộ không bảo đảm DNS hoặc LB route bên ngoài đã cập nhật hoàn tất.

### 13.3. PDB và rolling deployment

PDB chủ yếu bảo vệ hành động eviction tự nguyện qua **Eviction API**, không phải cơ chế quyết định `maxUnavailable` của chính Deployment rolling update. Deployment controller dùng logic rollout của nó để giữ replica theo strategy; PDB vẫn quan trọng cho node drain, managed upgrade hoặc auto-repair trong ACK.

Một PDB `minAvailable: 3` với ba replica **có thể chặn drain lâu dài** nếu chưa có thêm Pod Ready. PDB `minAvailable: 2` cho ba replica là ví dụ cân bằng nhưng vẫn cần xem rủi ro AZ outage và SLO thực.

## 14. Lập ngân sách thời gian shutdown theo đo lường

Đặt:

```text
T_route   = thời gian EndpointSlice/Ingress/ALB đồng bộ việc bỏ backend
T_prestop = thời gian preStop giữ Pod còn sống
T_app     = thời gian tối đa app xử lý in-flight + cleanup sau SIGTERM
T_margin  = phần đệm cho scheduling, lệch tải, network và lifecycle phases

Điều kiện thiết kế cơ bản:
terminationGracePeriodSeconds
    > T_prestop + T_app + T_margin

Đồng thời cần đánh giá:
  preStop đủ tạo khoảng đệm theo T_route đã đo,
  LB connection drain timeout và app lifetime không mâu thuẫn nhau,
  request/job dài phải có chính sách riêng.
```

Ví dụ **giả định**, chưa phải con số khuyến nghị cố định:

| Đại lượng | Giá trị đo/đặt | Giải thích |
|---|---|---|
ACK ALB backend deregistration p99 | 6 giây | Đo thực tế theo controller/region/môi trường |
preStop đệm route | 8 giây | Lớn hơn p99 có phần dự phòng |
Spring Boot shutdown timeout cấu hình | 25 giây mỗi phase | Cần đo tổng thực tế, không cộng mặc định một lần |
Thời gian tối đa Pod cho graceful termination | 50 giây | Ví dụ đủ cho 8+25+17 giây đệm nếu chỉ một pha chiếm tối đa |
ALB connection draining | 30 giây | Cho phép kết nối cũ hoàn tất theo cấu hình ALB |

**Lưu ý:** con số `8+25+17=50` chỉ là minh họa nếu Spring có một pha chính chặn tối đa 25 giây. Nếu ứng dụng có nhiều `SmartLifecycle` phases, event listener, WebSocket, log exporter hoặc request mất 45 giây, tổng thời gian shutdown có thể vượt dự toán. Phải đo trên chính ứng dụng thực và điều chỉnh `terminationGracePeriodSeconds`.

### 14.1. preStop sleep chỉ là một phần của bài toán

Mẫu:

```yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 8"]
```

Giữ process sống một khoảng giúp LB deregistration propagation, nhưng **sleep không tự bảo đảm xử lý hết request** hoặc dừng nhận job mới. Ứng dụng cần graceful shutdown. Trên image không có shell, có thể sử dụng lifecycle `sleep` handler nếu Kubernetes version hỗ trợ hoặc một cơ chế drain nội bộ đã được thiết kế và bảo mật; xác minh cluster và image trước khi chọn.

### 14.2. preStop chủ động báo drain

Một kiến trúc nâng cao có thể dùng preStop để gửi lệnh nội bộ:

```text
Kubelet bắt đầu Pod deletion
  -> gọi preStop hook
     -> app chuyển readiness sang REFUSING_TRAFFIC
     -> chờ LB cập nhật / chủ động đóng nhận job mới
  -> kubelet gửi SIGTERM
     -> Spring graceful server stop + cleanup
  -> thoát trước grace deadline
```

Nếu dùng HTTP endpoint nội bộ như `POST /internal/drain`, phải **hạn chế quyền truy cập**, không cho mọi người trên Internet gửi lệnh “ngừng phục vụ” tới app. HTTP preStop hook cần đảm bảo port và handler vẫn còn hoạt động; phân biệt liveness/readiness với drain operation. Không biến `/readyz` thành route có side effect.

### 14.3. termination grace của liveness/startup

Trên phiên bản Kubernetes hỗ trợ, `terminationGracePeriodSeconds` có thể được đặt **ở probe liveness hoặc startup** để kiểm soát thời gian dừng container khi probe thất bại; tham số này **không áp dụng cho readiness probe**. Nếu có cả Pod-level và probe-level, cơ chế ưu tiên của kubelet phải được kiểm tra theo version. Không vô tình đặt liveness-specific grace quá ngắn khiến JVM mất thời gian shutdown khi kubelet restart vì health thất bại.

## 15. Mối quan hệ với bảo mật, networking và dependency

Đừng vì muốn health probe “luôn xanh” mà mở cổng Actuator public hoặc cấp RAM quyền quá rộng. Probe là traffic nội bộ từ kubelet, nhưng ứng dụng vẫn phải được bảo vệ khỏi request không hợp lệ.

### 15.1. Ba mặt phẳng truy cập cần phân biệt

| Mặt phẳng | Ai gọi? | Bảo vệ cần thiết |
|---|---|---|
Client → Ingress/ALB → Service | Người dùng/ứng dụng khác | TLS, auth, rate limit, WAF nếu phù hợp |
Kubelet → Pod probe port | Kubelet tại worker | Pod network/CNI, endpoint ít thông tin, không đòi auth có thể ngăn kubelet |
Operator/metrics → Actuator quản trị | Prometheus/ARMS/SRE | RBAC, NetworkPolicy, access control, hạn chế endpoints |

Khi NetworkPolicy hoặc security group của Terway chặn kubelet tới Pod, readiness/liveness HTTP có thể fail mặc dù ứng dụng vẫn trả 200 khi curl từ chính container. Cần kiểm tra **đường mạng thực tế kubelet → Pod IP** và cơ chế CNI của ACK, không chỉ test `localhost:8080`.

### 15.2. Không đặt JWT login cho liveness

Health endpoint nên có response ngắn, ít lộ nội dung, code status rõ và **truy cập được từ kubelet**. Nếu Spring Security tự redirect `/livez` sang trang đăng nhập, kubelet có thể nhận `302` và cho là success theo HTTP probe semantics trong một số điều kiện. Phải test rằng endpoint không bị redirect hoặc trả body login khi app thật sự hỏng.

Nên có rule bảo mật cụ thể cho `GET /livez` và `GET /readyz` với giới hạn mạng phù hợp; không để `GET /actuator/env`, `/actuator/configprops` hoặc `/actuator/heapdump` truy cập công khai.

### 15.3. Khi cơ sở dữ liệu mất kết nối

Nếu cả ba Pod Spring Boot cùng kiểm tra RDS trong liveness, khi RDS lỗi:

```mermaid
flowchart LR
    DB["RDS tạm thời lỗi"]
    L["Liveness của mọi Pod fail"]
    R["Kubelet restart tất cả container"]
    W["JVM warm-up, connection storm"]
    O["Số request 5xx tăng"]
    DB --> L --> R --> W --> O
```

Hành vi trên **không giúp RDS hồi phục**. Tách dependency health, sử dụng circuit breaker, bounded retries và fallback nếu nghiệp vụ cho phép. Với readiness, cũng cần xem có nên cho toàn bộ service không Ready hay trả lỗi được kiểm soát ở một vài route; đây là quyết định resilience, không phải một dòng YAML mặc định.

## 16. Quan sát: xác định startup chậm, probe fail hay drain lỗi

Để chứng minh rollout ít lỗi, phải đo từ **nhiều lớp**:

| Chỉ số / sự kiện | Nguồn | Câu hỏi |
|---|---|---|
Pod Ready condition theo version/zone | Kubernetes/ACK | Bao nhiêu replica sẵn sàng khi rollout? |
Container restarts, `lastState` | `kubectl describe pod`/metrics | Liveness/startup fail hay OOMKill? |
Kubelet events `Unhealthy`, `Killing` | Kubernetes events | Probe nào lỗi, timeout hoặc HTTP code gì? |
Startup duration và `ApplicationReadyEvent` | App logs/APM | App khởi động xong khi nào? |
Readiness/liveness HTTP p95/p99 | App metrics/kubelet telemetry | Probe có chậm do GC/CPU/lock không? |
EndpointSlice `ready`/`terminating`/`serving` | Kubernetes API | Backend đã bị rút ở lớp K8s chưa? |
ALB target health & register/deregister latency | ACK/ALB controller, LB metrics/logs | LB đã đồng bộ target và drain chưa? |
Ingress 502/503/504 và request failures | ALB/CLB/SLS/ARMS | Có gián đoạn ở mức người dùng không? |
In-flight requests và shutdown duration | Spring Boot/Micrometer/ARMS | App đóng quá sớm hay hết grace? |
PDB `disruptionsAllowed` | Kubernetes | Node drain có thể eviction an toàn không? |
Rollout condition và thời gian chuyển version | Deployment status/events | Rollout kẹt tại readiness hay thiếu capacity? |
ECS CPU/RAM, GC pauses, OOM | CloudMonitor/APM | Probe timeout vì thiếu resources? |

### 16.1. Tránh lộ dữ liệu qua health/log

Health endpoints không cần trả secret, URL chứa token, chuỗi kết nối DB, RAM AccessKey hoặc thông tin nội bộ quá chi tiết. Trên Spring Boot có thể cấu hình mức hiển thị details theo quyền; trong metrics dùng label như app/namespace/zone/version, **không dùng user ID, session token hoặc full request URL** có cardinality cao.

### 16.2. Các SLO nên đo

Không khẳng định “zero downtime” chỉ vì `kubectl rollout status` kết thúc thành công. Kiểm tra:

- **HTTP success rate** từ người dùng ở thời gian trước/trong/sau rollout.
- **5xx và connection reset** được phân tách theo ALB/Ingress và backend.
- **p95/p99 latency** cả đường Client → ALB → Pod, không chỉ app method.
- **Số request bị cắt ngang trong SIGTERM** và thời gian đóng kết nối.
- **Tổng thời gian Pod Ready=False trước khi Ready=True**, bao gồm ALB readiness gates.
- **Số lần restarts từ liveness/startup**, so với lỗi ứng dụng tự thoát.

Nếu APM báo app xử lý request đều dưới 100 ms nhưng ALB vẫn có 502 trong lúc rollout, hãy xem **backend deregistration/readiness propagation** thay vì chỉ tối ưu SQL.

## 17. Lệnh chẩn đoán trực tiếp trong ACK

Các lệnh dưới đây dành cho **context/namespace được phép**, mặc định chỉ đọc:

```bash
# Xác minh đúng cluster/context và namespace trước khi thao tác.
kubectl config current-context
kubectl get deployment -n commerce
kubectl get pods -n commerce -l app=order-api -o wide
kubectl get svc -n commerce order-api
kubectl get pdb -n commerce

# Xem chi tiết readiness, startup/liveness failures và container restarts.
kubectl describe pod <VERIFIED_POD_NAME> -n commerce

# Xem events theo thời gian.
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp

# Xem logs của phiên container hiện tại và phiên trước khi restart.
kubectl logs -n commerce <VERIFIED_POD_NAME> -c app --tail=100
kubectl logs -n commerce <VERIFIED_POD_NAME> -c app --previous --tail=100

# Kiểm tra EndpointSlices của Kubernetes Service.
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=order-api

# Xem trạng thái Pod conditions chi tiết, kể cả readiness gates.
kubectl get pod -n commerce <VERIFIED_POD_NAME> -o yaml

# Theo dõi rollout mà không sửa workload.
kubectl rollout status deployment/order-api -n commerce --timeout=6m
```

Placeholder `<VERIFIED_POD_NAME>` cần được thay bằng tên Pod thật. `--previous` có thể không có dữ liệu nếu container chưa restart. Output chứa env/volume refs hoặc log riêng cần xử lý theo quy định bảo mật.

### 17.1. Truy vấn health endpoint từ môi trường cho phép

```bash
# Mẫu kiểm tra localhost trong một ECS/Pod lab có curl.
# Cần xác minh network/port của ứng dụng trước.
curl -i --max-time 3 http://127.0.0.1:8080/livez
curl -i --max-time 3 http://127.0.0.1:8080/readyz

# Nếu dùng Actuator group paths thay cho additional paths:
curl -i --max-time 3 http://127.0.0.1:8080/actuator/health/liveness
curl -i --max-time 3 http://127.0.0.1:8080/actuator/health/readiness
```

Kiểm tra `localhost` chứng minh web server trả lời **từ trong container**, không chứng minh kubelet có thể đi tới Pod IP hoặc ALB đã health-check. Với image distroless không có shell/curl, dùng Pod debug được cấp quyền trong namespace test hoặc công cụ container debugging được tổ chức cho phép, không cài ad-hoc package vào production image.

### 17.2. Kiểm tra EndpointSlice conditions

Có thể dùng `kubectl get endpointslice ... -o yaml` trong môi trường test để xem `endpoints[].conditions.ready`, `terminating` và `serving` nếu API/version hỗ trợ. Đối với một Pod Terminating, `ready=false` không tương đương “không còn in-flight request”; cần xem metric draining ở LB và ứng dụng.

## 18. Bảng xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Phép kiểm tra ưu tiên |
|---|---|---|
Pod `Running` nhưng `0/1 Ready` | Wrong path/port, readiness chưa đạt, gate chưa True | `describe pod`, GET `/readyz`, conditions |
Pod `CrashLoopBackOff` sau cold start | Liveness/startup threshold quá ngắn hoặc app crash | Events, logs `--previous`, startup timing |
`Startup probe failed: connection refused` | App chưa bind port, sai address/port, timeout | `kubectl describe`, server logs, Pod IP |
`Readiness probe failed: HTTP 401/403` | Health route bị auth chặn | Spring Security, endpoint mapping |
Health trả 302 nhưng Pod vẫn Ready | Redirect được tính success trong tình huống HTTP | `curl -i`, cấu hình login redirect |
Liveness liên tục fail khi RDS chậm | Liveness phụ thuộc DB | Loại external check, giảm cascading restarts |
Tất cả Pod `Ready=False` khi Redis lỗi | Readiness gắn dependency shared không thiết yếu | Xem fallback/circuit breaker, readiness design |
`ContainersReady=True` nhưng `Ready=False` | Readiness gate chưa được controller đặt True | Pod conditions, ACK ALB controller events |
Rollout đứng ở một Pod mới | Image error, readiness fail, thiếu `maxSurge` capacity, PDB/ALB gate | `describe deployment/pod`, HPA, quotas |
ALB 502/504 lúc rollout | Pod cũ dừng trước backend deregistration hoặc request còn chạy | ALB logs, preStop, grace, draining |
Pod đã Terminating nhưng còn request tới | Endpoint/LB propagation và keep-alive còn tồn tại | EndpointSlice, LB backend list, access logs |
SIGKILL sau grace | preStop + app cleanup dài hơn `terminationGracePeriodSeconds` | Timestamp hook/TERM/exit, metrics |
`preStop: exec` báo not found | Image không có `/bin/sh` hoặc `sleep` | Container image, kubelet event |
HPA scale up nhưng rollout lỗi | Thiếu node/IP, pressure, readiness chưa ổn | ACK node pool events, Pod/Node metrics |
Drain node bị kẹt | PDB không cho eviction hoặc local data | `kubectl get pdb`, node workload inventory |
WebSocket/SSE bị cắt lúc thay Pod | Grace quá ngắn, thiếu close/reconnect protocol | LB drain, app session logs, protocol timeout |
App shutdown dài nhưng chưa lưu kết quả | Job chưa checkpoint/commit, process bị kill | Queue offsets, idempotency, deadline |

### 18.1. Thứ tự điều tra sự cố 5xx khi rollout

```mermaid
flowchart TD
    A["5xx / connection reset lúc rollout"]
    B{"Pod mới ContainersReady/Ready đúng thời gian?"}
    C["Kiểm tra startup/readiness, version, ALB gate"]
    D{"Pod cũ bị terminate trước khi LB bỏ backend?"}
    E["Kiểm tra preStop, EndpointSlice, ALB deregister"]
    F{"In-flight request kết thúc trước graceful deadline?"}
    G["Đo Spring shutdown, long requests, SIGKILL"]
    H["Kiểm tra network, TLS, backend health, app 5xx"]
    A --> B
    B -- "Không" --> C
    B -- "Có" --> D
    D -- "Có" --> E
    D -- "Không" --> F
    F -- "Không" --> G
    F -- "Có" --> H
```

Không chữa mọi lỗi bằng cách tăng `initialDelaySeconds` hoặc `terminationGracePeriodSeconds`. Nếu root cause là 401 health route, sai port, ALB controller không set gate hoặc container restart vì OOM, kéo dài thời gian chỉ che bớt dấu hiệu.

## 19. Runbook triển khai phiên bản mới không gián đoạn có kiểm soát

### 19.1. Trước khi rollout

1. **Chọn môi trường và context:** xác nhận đúng ACK cluster, namespace, Ingress/controller và đường traffic; phân biệt Service ClusterIP, CLB/SLB LoadBalancer, ALB Ingress.
2. **Định lượng baseline:** ghi request rate, lỗi HTTP 5xx, connection resets, p95/p99 latency, startup p95/p99, JVM GC và tải RDS.
3. **Kiểm tra probe paths:** Actuator có `/livez`, `/readyz` trên port kubelet gọi, trả đúng 200/503, không redirect hoặc yêu cầu token login.
4. **Kiểm tra container entrypoint:** process Java nhận SIGTERM, preStop command thực sự tồn tại trong image, không phụ thuộc shell không có.
5. **Kiểm tra số replica và AZ:** có ít nhất số replica theo SLO, được trải ở nhiều worker/AZ và đủ capacity cho `maxSurge`.
6. **Kiểm tra readiness gate:** nếu dùng ACK ALB/SLB feature, controller có capability và quyền cập nhật Pod condition.
7. **Kiểm tra PDB và graceful time budget:** xem `disruptionsAllowed`, request duration, ALB drain timeout, preStop và Spring cleanup.
8. **Xác minh quyền/secret:** image mới không yêu cầu thêm quyền RAM tràn lan; secret, environment và database migrations đã có kế hoạch tương thích.

### 19.2. Khi rollout

1. Deploy image version mới có tag/digest xác định; không dùng tag thay đổi không kiểm soát cho production.
2. Theo dõi Pod mới: `Pending → Running/Starting → ContainersReady → Ready`; có thể có bước readiness gate.
3. Xem ALB target health/registration trước khi Pod cũ bắt đầu termination.
4. Theo dõi Pod cũ: endpoint chuyển `ready=false`, LB deregister, preStop chạy, Java nhận TERM và request in-flight hoàn tất.
5. Xem error-rate và request-level traces liên tục; nếu vượt ngưỡng, **dừng rollout/rollback theo quy trình** thay vì tiếp tục thay mọi Pod.
6. Không force-delete Pod cũ chỉ vì nó ở `Terminating` vài chục giây — đó có thể là khoảng thời gian đúng để drain.

### 19.3. Sau rollout

- Kiểm tra `kubectl rollout status`, desired/updated/available replica counts, restart count và number of unhealthy backends ở ALB.
- So sánh request 5xx và p99 latency với baseline, đặc biệt 1–3 phút quanh mỗi lần Pod đổi phiên bản.
- Đảm bảo không còn Pod cũ mắc `Terminating` vô hạn hoặc `CrashLoopBackOff`; nếu còn, xác định nguyên nhân.
- Kiểm tra job/consumer offset và dữ liệu giao dịch không bị xử lý hai lần.
- Ghi lại elapsed time thực của startup, LB registration, preStop, SIGTERM và shutdown; cập nhật tham số theo đo lường.

## 20. Bài toán số: thiết kế ngưỡng startup, rollout và graceful

### 20.1. Tình huống Java cold start 75–100 giây

Giả định một Spring Boot app có:

```text
P50 startup:          40 giây
P95 startup:          72 giây
P99 startup:          95 giây
Giới hạn chấp nhận:  120 giây
```

Nếu đặt `livenessProbe.failureThreshold=3`, `periodSeconds=10` và không có startup probe, kubelet có thể restart JVM khi quá trình khởi động chưa hoàn tất. Giải pháp là:

- Dùng `startupProbe` với cửa sổ khoảng **120–150 giây** (ví dụ `periodSeconds=5`, `failureThreshold=30`) theo dữ liệu và có margin.
- Giữ liveness đủ nhạy để phát hiện deadlock **sau khi startup thành công**.
- Để readiness tiếp tục trả unready cho tới khi app có thể phục vụ request, không bật Ready chỉ vì server mở port.
- Nếu cold start kéo dài bất thường do tải DB migration, kiểm tra lại kiến trúc migration thay vì vô hạn tăng startup threshold.

### 20.2. Rollout 3 replica với một Pod surge

Giả định mỗi Pod yêu cầu **500m CPU và 1 GiB RAM**. Trong rollout `replicas=3`, `maxSurge=1` cần chỗ cho **Pod thứ tư**, tức thêm tối thiểu 500m/1Gi allocatable trên các worker đủ điều kiện **ngoài** phần overhead, namespace quota, IP và scheduling constraints.

Không có khoảng trống này, Pod mới Pending, Deployment có thể kẹt ngay cả khi probe hoàn toàn chính xác. Cấu hình `maxUnavailable:0` giữ số Pod hiện hữu nhưng cũng khiến lỗi capacity dễ bộc lộ. Đừng tạm giảm `maxUnavailable` khi hệ thống có traffic mà chưa được phép làm giảm availability.

### 20.3. Tính ngân sách dừng

Giả sử:

```text
ALB backend removal p99:       6 s
PreStop delay:                 8 s
Spring app in-flight p99:     12 s
Resource cleanup:             6 s
Safety margin:               10 s

Thiết kế tối thiểu để thảo luận:
  8 + 12 + 6 + 10 = 36 s
Chọn terminationGracePeriodSeconds = 50 s cho thử nghiệm.
```

Tuy nhiên cần xem **thời gian app thực tế sau SIGTERM** và các shutdown phases. Nếu các request kéo dài 45 giây hoặc ALB deregistration có đuôi 20 giây, con số 50 có thể không đủ. Dùng số liệu production-like và **thử loại Pod dưới tải** để kiểm chứng.

## 21. Bài thực hành tổng hợp trên ACK

### 21.1. Mục tiêu và phạm vi

Trong **ACK managed cluster môi trường test**, triển khai `order-api` chạy Spring Boot, có hai phiên bản `v1` và `v2`. Mục tiêu:

- Startup kéo dài giả lập nhưng không gây liveness restart loop.
- Readiness thất bại làm Pod rút khỏi Service mà **không restart container**.
- Liveness chỉ restart khi có tình trạng process không thể tự hồi phục trong test.
- Trong RollingUpdate, số HTTP 5xx/connection reset từ traffic test không tăng đáng kể, mục tiêu kiểm thử là **không có lỗi do thay Pod** trong phạm vi tải đã định.
- Spring Boot hoàn tất request đang chạy sau SIGTERM nếu còn trong ngân sách termination.
- Nếu có ALB Ingress, thử readiness gate và connection draining theo khả năng controller.

Không dùng tài khoản production, dữ liệu khách hàng thật, hay tạo lưu lượng quá mức đến hệ thống chung. Mọi mô phỏng lỗi cần có test-only feature flag và một namespace tách biệt.

### 21.2. Môi trường chuẩn bị

| Thành phần | Yêu cầu |
|---|---|
ACK cluster | Managed cluster test được cấp quyền |
Kubernetes/ACK version | Hỗ trợ API probes/Deployment/PDB và readiness gate nếu chọn |
Image | Spring Boot có Actuator và `/livez`, `/readyz` |
Image entrypoint | JVM nhận SIGTERM trực tiếp hoặc shell script có `exec` |
Namespace | `commerce` riêng cho lab |
Deployment | 3 replicas, request/limit và RollingUpdate có headroom |
Service | ClusterIP hoặc mô hình LB thực tế được thử |
Ingress/LB | ALB Ingress hoặc Service LoadBalancer nếu bài test bao gồm north-south |
Metrics | kubectl, ALB access logs/ARMS/SLS hoặc Prometheus tương đương |
Traffic generator | Công cụ được cho phép, chạy lưu lượng vừa phải |

### 21.3. Các bước thực hiện

1. Tạo namespace lab với quota phù hợp, build image có Actuator; xác nhận ứng dụng trả `/livez` và `/readyz` trên port 8080.
2. Dùng Deployment mẫu ở phần 8, thay image hợp lệ, cấu hình secrets/Service nếu cần và deploy ba replica.
3. **Ghi baseline:** trong 5–10 phút không rollout, đo QPS, 5xx, p95/p99 và Pod Ready/Restart.
4. **Startup scenario:** tạo phiên bản test có startup delay 75–100 giây, xác minh startup probe không restart sớm, readiness vẫn False cho tới khi sẵn sàng.
5. **Readiness scenario:** bật test flag làm readiness của một Pod trả 503 (không ảnh hưởng liveness), quan sát EndpointSlice thay đổi; xác nhận `restartCount` không tăng và traffic bình thường chuyển qua replica khác.
6. **Liveness scenario:** trong một Pod lab riêng, mô phỏng tình trạng liveness fail liên tục; xác minh kubelet restart theo threshold và thu thập Events. Không cố tạo RCE/deadlock trên ứng dụng đang phục vụ người dùng.
7. **Pod termination scenario:** gửi request giả lập 5–10 giây và trigger rollout/delete Pod trong test, quan sát preStop, SIGTERM, response success và thời gian process thoát.
8. **RollingUpdate scenario:** chạy tải ổn định vừa phải và triển khai image v2, theo dõi Pod mới Ready, Pod cũ Terminating, số HTTP 5xx và ALB backend state.
9. **ALB gate scenario (nếu hỗ trợ):** kích hoạt đúng `target-health.alb.k8s.alibabacloud`, kiểm tra ContainersReady=True nhưng Pod Ready chỉ True khi gate đã đạt.
10. **Tăng mức cạnh tranh:** nếu quota cho phép, thử một đợt HPA scale-out; xác nhận có đủ ECS/Pod IP và probes không bị timeout giả khi node chịu CPU pressure.
11. **PDB scenario:** drain một **node đã được phép trong lab** và xem Eviction API tôn trọng PDB; kiểm tra graceful termination và readiness.
12. **Cleanup:** rollback/delete đúng tài nguyên test sau khi xác minh dữ liệu/log; không dùng force-delete hoặc `--grace-period=0` để dọn nhanh.

### 21.4. Lệnh thực hành minh họa (không tự chạy production)

```bash
# Các lệnh ĐỌC trạng thái trong namespace test:
kubectl get deploy,pod,svc,pdb -n commerce
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=order-api
kubectl rollout status deployment/order-api -n commerce --timeout=6m
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp

# CÁC LỆNH THAY ĐỔI: chỉ chạy trên đúng lab, có phê duyệt.
# kubectl rollout restart deployment/order-api -n commerce
# kubectl rollout undo deployment/order-api -n commerce
# kubectl delete pod <VERIFIED_TEST_POD> -n commerce
```

Nếu công cụ tải `hey` được sử dụng, hãy chạy trong môi trường được phép với giới hạn concurrency/time và domain lab. Ví dụ:

```bash
# Mẫu load test CHỈ cho URL lab có quyền, số liệu không phải benchmark SLA.
# hey -c 10 -z 2m https://lab-api.example.com/api/catalog/public
```

Không tự stress-test endpoint production có thu tiền hoặc ghi giao dịch. Với `POST /orders`, dùng dữ liệu test/idempotency key và xóa đơn giả theo quy trình.

### 21.5. Bảng tiêu chí đánh giá

| Kiểm thử | Kỳ vọng | Bằng chứng |
|---|---|---|
Startup chậm | Không restart trước threshold startup | Pod Events + startup timestamps |
Readiness fail | Pod rút khỏi Service endpoint, không restart | EndpointSlice conditions + restartCount |
Liveness fail | Container restart sau ngưỡng | Events + lastState + logs |
Spring graceful | In-flight requests hợp lệ hoàn tất trong grace | Server logs, trace request, exit code |
preStop | Hook thực thi, vẫn còn thời gian app shutdown | Timestamp preStop/SIGTERM |
RollingUpdate | Replica đủ, Pod mới Ready trước khi thay Pod cũ | Deployment conditions, Pod histories |
ALB target registration | Có readiness gate/health khi cần | ALB target health + Pod condition |
ALB connection drain | Không cắt in-flight requests trong phạm vi thử | ALB access logs và client errors |
PDB | Evictions có kiểm soát | `kubectl get pdb` + node drain log |
Khả năng quan sát | Có 5xx, p99, restart, readiness, drain duration | Dashboard và alert plan |

### 21.6. Mẫu báo cáo sau thử

```text
Cluster type / version:
Namespace / Service / image digest:
Replica count / AZ placement:
Startup p50 / p95 / p99:
Readiness timeout / period / failureThreshold:
Liveness restart count in test:
PreStop seconds / app shutdown duration:
ALB backend removal p95 / p99 (nếu đo được):
HTTP 5xx rate trước / trong / sau rollout:
Connection reset count:
Grace timeout / SIGKILL evidence:
PDB disruptionsAllowed:
Rollback decision / follow-up owners:
```

Một báo cáo thiếu **thời gian và số liệu thực nghiệm** chưa đủ chứng minh triển khai zero-downtime. Kết quả của bài test không phải SLA được Alibaba Cloud hay Kubernetes bảo đảm cho mọi lỗi hạ tầng.

## 22. Checklist thiết kế production cho từng loại workload

Không phải mọi ứng dụng đều cần ba probe giống nhau. Thiết kế theo hành vi thực:

| Loại workload | Startup | Liveness | Readiness | Shutdown |
|---|---|---|---|---|
Spring Boot API stateless | Cần khi JVM cold start lâu | HTTP `/livez` nhẹ | `/readyz`, warm-up và khả năng nhận traffic | preStop delay + SIGTERM + Spring graceful |
Spring Boot API gọi nhiều dịch vụ bên ngoài | Cho đủ thời gian init local | **Không phụ thuộc tất cả external services** | Chỉ phản ánh dependency tối quan trọng, có fallback khi được | Giới hạn retries, drain request và đóng connection pool |
WebSocket/SSE service | Kiểm tra server lắng nghe thực sự | Trạng thái tiến trình/loop | Có nhận session mới không | Thông báo reconnect, đóng session có kiểm soát |
Background queue worker | Init consumer/credential/connection | Có tiến triển/worker thread không | Có nhận thêm job không (nếu có readiness endpoint riêng) | Stop poll, finish/checkpoint, commit/ack đúng |
CronJob/short batch | Thường không cần startup HTTP probe | Tránh thiết kế restart loop gây chạy lại tác vụ không idempotent | Có thể không dùng Service readiness | Kubernetes Job termination, checkpoints |
Sidecar proxy | Theo lifecycle và khả năng tiếp nhận proxy | Kiểm tra proxy health | Sẵn sàng chuyển traffic không | Điều phối dừng sau main container khi được hỗ trợ |
Stateful DB operator | Operator cung cấp semantics riêng | Không dùng endpoint tùy tiện | Replication/quorum/leader status | Quiesce data, WAL/flush, PVC safety, failover |

### 22.1. Những quyết định phải có trong design review

1. **Một Pod được coi Ready khi nào?** Có yêu cầu server nhận request, migrate xong, cache warm-up, LB target healthy?
2. **Khi nào nên restart Pod?** Một trạng thái process không thể tự hồi phục, hay chỉ RDS đang chậm?
3. **Startup p99 bằng bao nhiêu?** Có phải 60–120 giây hay hơn, đã đủ headroom và CPU chưa?
4. **Request lâu nhất được chấp nhận mất?** Có cần async job/idempotency thay vì tăng grace vô hạn?
5. **LB nào là điểm vào?** ALB Ingress, CLB Service, NLB hay service mesh; readiness gate/drain mechanism nào được hỗ trợ?
6. **RollingUpdate có đủ capacity?** Có Pod mới trong `maxSurge`, IP, ECS quota và PVC zone không?
7. **Quy trình dừng ứng dụng có được test?** JVM nhận SIGTERM? preStop tồn tại trong image? Jobs/streams ngừng nhận mới?
8. **Quan sát SLO ở đâu?** Client errors, ALB logs, EndpointSlice, trace, Spring lifecycle?
9. **Nếu một AZ mất bất ngờ?** PDB/preStop không bảo vệ được lỗi hạ tầng; cần replicas đa AZ, database HA và retry/idempotency.
10. **Có rollback không?** Image cũ, config, migration compatibility, chiến lược dừng rollout và phân quyền?

## 23. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
“Pod Running nghĩa là đã sẵn sàng.” | `Running` là phase; `Ready` phụ thuộc container readiness và gates. |
“Readiness fail thì kubelet restart container.” | Readiness fail làm Pod unready; **liveness/startup fail** mới có cơ chế restart. |
“Liveness nên gọi DB, OSS, Redis, Kafka để toàn diện.” | External outage có thể khiến mọi Pod restart đồng loạt. |
“Không có liveness thì process crash không restart.” | `restartPolicy` vẫn xử lý process exit theo controller/Pod. |
“Startup probe chạy mãi để giám sát.” | Startup probe chỉ chạy đến khi startup thành công; sau đó nhường cho liveness/readiness. |
“Càng giảm timeoutSeconds càng an toàn.” | Timeout quá ngắn gây false failure trong GC/load/network jitter. |
“periodSeconds × failureThreshold là deadline chính xác.” | Đó là cách ước lượng; lịch probe/timeout có thể làm khác. |
“TCP port mở nghĩa là business API phục vụ được.” | TCP chỉ xác minh mở kết nối, không chứng minh HTTP logic khỏe. |
“HTTP probe trả 302 về login chắc chắn fail.” | Redirect 3xx có thể được coi success; test response code/route. |
“Actuator ở cổng quản trị xanh thì cổng app chính cũng xanh.” | Hai cổng có thể khác resources; nên đặt health thêm ở main port. |
“Có ba replicas là không thể downtime khi rollout.” | Phải có readiness, đủ capacity, LB backend sync và graceful exit. |
“preStop sleep 10 bảo đảm zero-downtime.” | Sleep chỉ đệm; cần app drain, SIGTERM handling và LB configuration. |
“terminationGracePeriodSeconds bắt đầu sau khi preStop xong.” | Đồng hồ grace bắt đầu khi Pod termination được yêu cầu. |
“ALB connection draining giúp container luôn sống tới hết timeout.” | ALB không giữ JVM chạy hộ kubelet; phải phối hợp Pod grace. |
“Kubernetes xóa endpoint tức thì nên không thể có request tới Pod cũ.” | Propagation bất đồng bộ và kết nối đang mở có thể tiếp tục. |
“EndpointSlice terminating chỉ có ready=false.” | Ở phiên bản phù hợp còn có `terminating`/`serving` cho draining. |
“Readiness gate giống readiness probe của kubelet.” | Gate là Pod condition được controller bên ngoài cập nhật. |
“Có thể copy readiness gate của ALB sang CLB.” | Condition/controller khác nhau theo loại LB. |
“Deployment rollout status thành công nghĩa là không có 5xx.” | Phải đo traffic thật và ALB/application logs. |
“PDB ngăn mọi sự cố làm mất Pod.” | PDB chủ yếu điều chỉnh voluntary eviction, không chặn node/AZ failure. |
“Đổi maxUnavailable=0 là không cần thêm ECS.” | `maxSurge` cần capacity cho Pod mới trước khi thay Pod cũ. |
“Giữ mọi HTTP request 5 phút trên Pod là HA.” | Node failure/force-delete vẫn có thể giết process; cần idempotency/async. |
“Chỉ cần tăng grace khi shutdown lỗi.” | Có thể phải sửa image PID1, callback, in-flight job hoặc LB sync. |
“Hệ thống chỉ cần quan sát Pod Ready.” | Cần p95/p99, 5xx, connection resets, restarts, ALB target status. |

## 24. Câu hỏi ôn tập

1. Phân biệt startup, readiness và liveness probes theo mục tiêu, hành vi khi thất bại và tác động đến Pod.
2. Vì sao Pod `Running` không nhất thiết ở trạng thái `Ready=True`?
3. Khi một database chung cho toàn cluster gián đoạn 10 giây, vì sao không nên dùng DB health trong liveness?
4. Kubernetes thực hiện liveness và readiness khi startup probe chưa thành công chưa? Tại sao?
5. Nếu JVM startup p99 là 95 giây, bạn sẽ lựa chọn `periodSeconds` và `failureThreshold` cho startup như thế nào?
6. HTTP probe khác TCP probe ở khả năng xác nhận mức độ sẵn sàng nghiệp vụ ra sao?
7. Vì sao `successThreshold` của startup/liveness bắt buộc là 1, trong khi readiness có thể lớn hơn?
8. Vì sao `/livez` và `/readyz` trên main HTTP port có giá trị hơn endpoint quản trị trên port khác trong một số trường hợp?
9. Khi `/readyz` trả 503 cho một Pod, điều gì xảy ra với restart count và EndpointSlice?
10. `preStop` chạy trước hay sau SIGTERM? Thời gian của nó được trừ vào biến nào?
11. Khi Spring Boot đã `server.shutdown: graceful`, vì sao vẫn có thể xuất hiện 502 từ ALB khi rollout?
12. Phân biệt `ready`, `serving`, `terminating` trong EndpointSlice ở giai đoạn Pod bị xóa.
13. Readiness gate của ACK ALB Ingress giải quyết lỗ hổng thời gian nào mà readiness probe thuần Kubernetes không giải quyết?
14. Vì sao không được dùng condition `target-health.alb.k8s.alibabacloud` trên một cluster không có controller cập nhật nó?
15. Sự khác nhau giữa `maxSurge:1`, `maxUnavailable:0`, `minReadySeconds` và PDB `minAvailable:2` là gì?
16. Nếu Pod mới cần 500m CPU nhưng không có worker đủ tài nguyên, rollout sẽ xảy ra điều gì dù health probe hoàn hảo?
17. Dữ liệu nào cần đo để đặt `terminationGracePeriodSeconds` theo SLO?
18. Với image distroless không chứa `sh`/`sleep`, một preStop exec shell có tác dụng gì? Bạn sẽ sửa thiết kế ra sao?
19. Khi một Pod đang xử lý `POST /orders` và bị dừng đột ngột, tại sao ứng dụng cần idempotency key?
20. Khi có WebSocket/SSE hoặc tác vụ batch kéo dài, bạn cần bổ sung cơ chế gì ngoài sleep và grace?
21. Hai đường nào giúp phân biệt “app healthy nhưng LB 502” với “app trả 500 vì SQL lỗi”?
22. Nếu `ContainersReady=True` nhưng `Ready=False` kéo dài, ba nguyên nhân cần kiểm tra đầu tiên là gì?
23. Vì sao PDB không thể giữ ba replica sống khi một zone mất điện đột ngột?
24. Hãy thiết kế thí nghiệm rollout có tải, ghi baseline, sự kiện Pod, ALB target health và 5xx sau thay đổi.

## 25. Tài liệu tham khảo chính thức

Các nguồn dưới đây được dùng để đối chiếu ngữ nghĩa Kubernetes, Spring Boot và cách ACK tích hợp ALB/SLB. Khi dùng production, xác minh **Kubernetes version, ACK cluster type, controller version, Ingress class, loại LB và phiên bản Spring Boot**:

### Kubernetes

- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Deployments and Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Disruptions and Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)

### Spring Boot

- [Spring Boot — Actuator health groups and Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot 3.3 — Graceful Shutdown (so sánh khác biệt version)](https://docs.spring.io/spring-boot/3.3/reference/web/graceful-shutdown.html)

### Alibaba Cloud ACK / ALB

- [ACK — Achieve zero-downtime rolling deployments with graceful shutdown](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments)
- [ACK — ALB Ingress readiness gates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-readinessgate-to-check-pod-readiness-before-associating-pods-with-alb-ingresses-during-rolling-updates)
- [ACK — preStop for ALB Ingress rollout](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-prestop-hook-to-implement-smooth-offline-pods-during-the-rolling-upgrade-of-alb-ingress-backend-pods)
- [ACK — ALB Ingress configuration dictionary](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary)
- [ACK — Troubleshoot Kubernetes Service issues](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/service-troubleshooting-2)
- [ACK — Advanced ALB Ingress configurations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/advanced-alb-ingress-configurations)

**Thời điểm đối chiếu:** tháng 11/2026. Tài liệu ACK về rollout/graceful shutdown được cập nhật trong tháng 11/2026; tài liệu ALB readiness gate và preStop có các bản cập nhật trong năm 2026. Các con số startup 120–150 giây, grace 50 giây và preStop 8 giây ở ví dụ **không phải SLA hay cấu hình mặc định được khuyên dùng cho mọi hệ thống**. Giá trị thực phải đo trên workload, region và routing path của ứng dụng.

**Kết luận:** Để triển khai Kubernetes trên ACK ổn định, hãy tách **“đã khởi động” (startup)**, **“còn hoạt động” (liveness)** và **“sẵn sàng nhận traffic” (readiness)** thành ba tín hiệu có trách nhiệm rõ ràng. Khi thay Pod, cần phối hợp **EndpointSlice/ACK load balancer routing, preStop, SIGTERM, Spring Boot graceful shutdown, RollingUpdate/PDB và headroom**. Chỉ khi kiểm thử dưới tải cùng số liệu 5xx, p99 và in-flight requests, đội vận hành mới có cơ sở xác nhận hệ thống đạt mục tiêu giảm gián đoạn khi triển khai và khi thu hồi node.
