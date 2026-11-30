# Tối ưu thời gian khởi động và readiness của ứng dụng Java

> **Chương:** Triển khai và tối ưu ứng dụng Java  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Triển khai ứng dụng Java/Spring Boot trên Alibaba Cloud, đặc biệt là ECS, Container Service for Kubernetes (ACK) và các dịch vụ cân bằng tải.

## 1. Bài toán: ứng dụng đã chạy nhưng chưa sẵn sàng phục vụ

Một ứng dụng Java có thể khởi động thành công về mặt tiến trình nhưng vẫn chưa phục vụ yêu cầu ổn định. Ví dụ, sau khi một Pod Spring Boot được tạo trên ACK, JVM đã chạy và cổng HTTP đã mở nhưng ứng dụng còn đang xây dựng ApplicationContext, kết nối tài nguyên bắt buộc, nạp dữ liệu nền hoặc biên dịch JIT cho những đoạn mã thường dùng. Nếu nhận lưu lượng quá sớm, người dùng có thể gặp HTTP 5xx, timeout hoặc độ trễ lớn ở các yêu cầu đầu tiên.

Đây là vấn đề trực tiếp của module **CLOUD_PROVIDERS_ALIBABA**: xây dựng và vận hành ứng dụng trên Alibaba Cloud đòi hỏi phối hợp mã Java, cấu hình container, mạng, phân quyền, quan sát hệ thống và cơ chế điều phối lưu lượng. Tối ưu thời gian khởi động giúp mở rộng quy mô và triển khai phiên bản mới nhanh hơn; readiness đảm bảo hệ thống chỉ chuyển yêu cầu tới instance thực sự đủ điều kiện phục vụ.

Sau bài này, người học có thể:

1. Phân biệt thời gian khởi động JVM, thời gian Spring Boot sẵn sàng và thời gian ứng dụng thực sự được nhận lưu lượng.
2. Đo từng giai đoạn để tìm nút thắt, sau đó chọn kỹ thuật tối ưu phù hợp.
3. Thiết lập **startup**, **readiness** và **liveness probe** đúng vai trò.
4. Kết hợp Spring Boot Actuator, ACK Deployment, cấu hình tài nguyên và quá trình rolling update.
5. Kiểm chứng bằng số đo, tình huống lỗi và các tiêu chí nghiệm thu trước khi triển khai production.

## 2. Phân biệt startup, readiness và liveness

| Khái niệm | Câu hỏi cần trả lời | Dấu hiệu đo | Hệ quả nếu hiểu sai |
|---|---|---|---|
| **Process startup** | JVM đã tạo và tiến trình có còn chạy? | Thời điểm bắt đầu tiến trình, PID, log JVM | Coi tiến trình tồn tại là ứng dụng đã dùng được |
| **Application startup** | Spring đã dựng xong ngữ cảnh và chạy các bước khởi tạo? | Log Spring Boot, sự kiện khởi động, startup steps | Không thấy nút thắt trong cấu hình bean, class loading hoặc migration |
| **Readiness** | Instance **hiện tại** có nhận thêm yêu cầu được không? | HTTP 2xx từ readiness endpoint, trạng thái Pod Ready | Chuyển lưu lượng tới Pod chưa khởi tạo xong hoặc đang quá tải |
| **Liveness** | Tiến trình có bị kẹt và cần được khởi động lại? | HTTP 2xx từ liveness endpoint | Khởi động lại hàng loạt Pod vì lỗi mạng hoặc phụ thuộc tạm thời |
| **Startup probe** | Instance đã vượt qua giai đoạn khởi động dự kiến? | Kết quả probe trong khoảng thời gian cho phép | Liveness kết luận sai rằng ứng dụng khởi động chậm là ứng dụng chết |
| **Traffic readiness** | Đường đi thực tế đã đưa instance vào tập backend phục vụ? | EndpointSlice, Ingress/ALB và yêu cầu qua hostname | Pod Ready nhưng cân bằng tải vẫn chưa phân phối đúng |

Với ACK, kubelet dựa vào readiness probe để quyết định trạng thái Ready của container; Pod chưa Ready sẽ không trở thành backend sẵn sàng của Kubernetes Service theo cơ chế thông thường. Startup probe, khi cấu hình, tạm ngăn liveness và readiness probe chạy cho đến khi nó thành công. Liveness thất bại liên tiếp khiến kubelet khởi động lại container; readiness thất bại khiến Pod tạm rời tập nhận yêu cầu mà không tự động bị khởi động lại chỉ vì điều đó.

Spring Boot Actuator cung cấp hai health group dựa trên trạng thái ứng dụng: **liveness** và **readiness**. Trong quá trình khởi động, ứng dụng có thể đã sống (liveness tốt) nhưng vẫn từ chối lưu lượng (readiness chưa tốt). Đây là trạng thái bình thường, không phải lỗi.

~~~mermaid
flowchart LR
    A["ACK tạo Pod"] --> B["JVM nạp lớp và khởi tạo"]
    B --> C["Spring tạo bean, cấu hình, mở HTTP"]
    C --> D["Chạy tác vụ khởi tạo thiết yếu"]
    D --> E{"Readiness đạt?"}
    E -- "Chưa" --> F["Pod chưa nhận traffic; theo dõi và xử lý"]
    F --> E
    E -- "Có" --> G["Pod Ready trong Service"]
    G --> H["Ingress / ALB định tuyến yêu cầu"]
~~~

**Phân biệt mốc thời gian:** thời gian từ lúc deploy đến khi phục vụ được yêu cầu còn bao gồm lên lịch Pod, kéo image, chuẩn bị volume/secret, độ trễ chu kỳ probe và cập nhật endpoint ở tầng mạng. Chỉ tối ưu thời gian JVM không đảm bảo cải thiện toàn bộ trải nghiệm rollout.

Có thể mô tả gần đúng:

~~~text
T_deploy_to_traffic =
  T_schedule_and_image_pull
+ T_JVM_and_Spring_startup
+ T_essential_warmup
+ T_probe_and_endpoint_propagation
~~~

Các đoạn có thể chồng lấp hoặc biến thiên; dùng công thức để chia nhỏ phép đo, không coi đây là đẳng thức tuyệt đối cho mọi kiến trúc.

## 3. Xây dựng phép đo trước khi tối ưu

Không nên thay cờ JVM hoặc kích hoạt lazy initialization chỉ vì nghe nói chúng giúp khởi động nhanh. Cần đo một cấu hình ban đầu có thể tái lập.

### 3.1. Các chỉ số cần ghi

| Chỉ số | Cách lấy | Điều cần quan sát |
|---|---|---|
| Thời gian từ chạy lệnh Java tới Spring started | Log có timestamp và sự kiện ứng dụng | Tải lớp, tạo bean, tự cấu hình, khởi tạo kết nối |
| Thời gian tới Spring ready | Micrometer metric application.ready.time, nếu đã cấu hình meter registry | Tác vụ ApplicationRunner/CommandLineRunner và ứng dụng sẵn sàng ở cấp Spring |
| Thời gian tới HTTP 200 tại /readyz | Poll endpoint từ phía container hoặc kubelet | Readiness thực tế; bao gồm điều kiện khởi tạo riêng |
| Thời gian Pod Ready | Điều kiện Pod trong ACK/Kubernetes | Chu kỳ probe và trạng thái các container khác trong Pod |
| Thời gian yêu cầu thành công qua Ingress/ALB | Gửi request qua đường đi người dùng thật | Cấu hình ingress, cân bằng tải, cập nhật backend |
| P50/P95/P99 độ trễ yêu cầu đầu tiên | Load test ngắn sau khi nhận traffic | Tác động của cache lạnh và JIT |
| CPU throttling, RSS/heap, GC pause | CloudMonitor/ARMS, metrics Pod/JVM hoặc công cụ tương đương | Thiếu CPU, giới hạn bộ nhớ, khởi động bị GC kéo dài |

Ví dụ log cần lưu timestamp, image tag, cấu hình CPU/RAM và môi trường. Một phép đo hợp lệ phải kiểm soát phiên bản Java, số lượng bản sao, dữ liệu DB, lượng cache, kết nối mạng và tải nền. Hãy chạy nhiều lần sau khi tạo instance mới, rồi báo cáo phân vị thay vì chỉ báo một lần nhanh nhất.

Lưu ý: **application.ready.time** phản ánh mốc Spring Boot sẵn sàng theo vòng đời framework. Nếu một tác vụ nạp cache chạy bất đồng bộ sau mốc đó, metric này không tự động bao gồm thời gian tác vụ; phải có phép đo readiness riêng.

### 3.2. Quan sát startup steps của Spring Boot

Spring Boot hỗ trợ ghi lại các bước khởi tạo thông qua ApplicationStartup. Với ứng dụng Spring Boot 3.x, có thể tạm bật BufferingApplicationStartup để phân tích ở môi trường kiểm thử:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class JavaApiApplication {

    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(JavaApiApplication.class);
        app.setApplicationStartup(new BufferingApplicationStartup(2048));
        app.run(args);
    }
}
~~~

Khi ứng dụng có Spring Boot Actuator, có thể bật endpoint startup ở môi trường được bảo vệ:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,startup
~~~

Endpoint startup giúp xem các bước Spring ghi nhận; dữ liệu này không tự thay thế profiler CPU hay tracing ứng dụng. **Không công khai endpoint quan sát chi tiết ra Internet**: chỉ mở qua mạng quản trị và kiểm soát truy cập khi cần phân tích, sau đó có thể tắt.

Nếu startup steps không chỉ ra nguyên nhân, dùng Java Flight Recorder (JFR), flame graph, log thời gian truy vấn và tracing để phân biệt CPU, I/O, contention của thread hoặc chờ service bên ngoài.

### 3.3. Ví dụ bảng đo trước và sau

Dữ liệu sau **chỉ là giả định minh họa**, không đại diện cho hiệu năng mặc định của ACK hoặc Spring Boot:

| Giai đoạn | Trước tối ưu | Sau tối ưu | Nguyên nhân thay đổi |
|---|---:|---:|---|
| Spring ready (P95) | 32 s | 19 s | Bỏ khởi tạo bean không dùng, giảm truy vấn tuần tự |
| Readiness HTTP 200 (P95) | 39 s | 23 s | Chỉ giữ warm-up thực sự bắt buộc |
| Pod Ready (P95) | 44 s | 27 s | Probe được hiệu chỉnh, đủ CPU lúc khởi động |
| Yêu cầu đầu tiên P95 | 1.8 s | 0.45 s | Giữ warm-up cho đường đi quan trọng |

Nếu chỉ nhìn Spring ready, ta sẽ bỏ sót các giây chênh lệch giữa ứng dụng, probe và backend thực tế. Việc tối ưu được coi là đạt khi cả **thời gian tới traffic** lẫn **tỷ lệ lỗi/độ trễ yêu cầu đầu tiên** cùng đáp ứng mục tiêu.

## 4. Những nguồn gây chậm thường gặp trong ứng dụng Java

### 4.1. Class loading, component scanning và dependency dư thừa

Một ứng dụng Spring Boot nặng có thể khởi tạo hàng trăm đến hàng nghìn bean, scan nhiều package và kích hoạt auto-configuration từ thư viện không cần thiết.

Hướng xử lý theo thứ tự:

1. Dùng startup steps/profiler để xác nhận đoạn tốn thời gian.
2. Loại dependency hoặc starter không sử dụng, giới hạn phạm vi component scan hợp lý.
3. Tránh dùng constructor hoặc @PostConstruct để thực hiện truy vấn/HTTP call nặng; chuyển sang tác vụ khởi tạo có mục đích và có khả năng quan sát.
4. Nếu phải gọi dịch vụ bên ngoài khi khởi động, đặt timeout rõ ràng, giới hạn retry và xác định điều kiện nào thực sự phải hoàn tất trước khi Ready.
5. Cân nhắc AOT, CDS/AppCDS hoặc native image sau khi đã đo và đánh giá mức tương thích với thư viện đang dùng.

Có thể thử cấu hình:

~~~properties
spring.main.lazy-initialization=true
~~~

Lazy initialization trì hoãn việc tạo một số bean, có thể làm thời gian khởi động nhìn ngắn hơn nhưng khiến lỗi cấu hình xuất hiện muộn và yêu cầu đầu tiên chậm hơn. Chỉ dùng khi số đo cả startup và request latency cho thấy lợi ích; đặc biệt kiểm tra những bean được tạo lần đầu trên tuyến API quan trọng.

### 4.2. Kết nối cơ sở dữ liệu, migration và gọi mạng

Trên Alibaba Cloud, ứng dụng có thể kết nối RDS, Redis/Tair, OSS hoặc service nội bộ. Bất kỳ lời gọi đồng bộ nào trong startup path đều có thể kéo dài readiness, nhất là khi DNS, TLS, pool kết nối hoặc mạng VPC chậm.

Phân loại tác vụ:

- **Bắt buộc trước traffic:** cấu hình quan trọng, dữ liệu reference không thể thiếu để xử lý đúng giao dịch, schema tương thích với phiên bản ứng dụng.
- **Có thể làm sau traffic:** nạp toàn bộ cache có fallback, đồng bộ báo cáo, làm nóng tuyến API ít dùng, tải dữ liệu phục vụ tác vụ nền.
- **Không nên thực hiện trong mọi replica:** migration schema quy mô lớn, tác vụ quản trị một lần, backfill hoặc đồng bộ dữ liệu toàn cục.

Với migration, ưu tiên quy trình triển khai riêng có kiểm soát và thay đổi schema tương thích ngược. Nếu nhiều Pod cùng chạy migration nặng trong lúc scale-out, chúng dễ tranh chấp khóa và kéo dài rollout.

### 4.3. CPU, bộ nhớ và cấu hình JVM

Trong container, JVM hiện đại nhận biết giới hạn cgroup, nhưng điều này không có nghĩa tài nguyên được cấp là đủ. Ví dụ giới hạn CPU quá thấp khiến class loading, giải nén, tối ưu mã và khởi tạo Spring bị throttling. Heap quá lớn so với giới hạn container có thể gây OOMKilled; heap quá nhỏ khiến GC thường xuyên ngay khi startup.

Các biện pháp có thứ tự ưu tiên:

- Ghi rõ **CPU/memory requests và limits** trên ACK; đo CPU throttling và peak RSS trước khi tăng/giảm.
- Dùng JDK được hỗ trợ và cố định phiên bản khi so sánh; đặt kích thước heap phù hợp với bộ nhớ dành cho metaspace, thread stack, direct buffer và native allocations.
- Có thể thử JVM flag -XX:TieredStopAtLevel=1 để rút ngắn bước biên dịch khi startup, nhưng nó có thể giảm hiệu năng dài hạn. Chỉ giữ nếu phép đo sau warm-up xác nhận lợi ích toàn cục.
- Không sử dụng đồng thời nhiều flag tối ưu không có thí nghiệm đối chứng; khó quy trách nhiệm khi độ trễ hoặc bộ nhớ xấu đi.

Tối ưu container image cũng quan trọng: dùng JRE tối giản, cache layer hợp lý, loại file thừa và đặt image trong registry/region phù hợp có thể giảm **thời gian kéo image**. Đây là thành phần của deploy-to-ready, không nhất thiết làm JVM startup nhanh hơn.

## 5. Thiết kế readiness đúng với Spring Boot Actuator

### 5.1. Thêm Actuator và bật probe

Ứng dụng dùng Spring Boot 3.x và Spring Web cần có Actuator:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Cấu hình mẫu trong application.yml:

~~~yaml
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
~~~

Khi cấu hình như trên, các health group được cung cấp ở:

| Endpoint | Mục đích |
|---|---|
| /actuator/health/liveness | Trạng thái liveness |
| /actuator/health/readiness | Trạng thái readiness |
| /livez | Liveness trên **cổng HTTP chính** |
| /readyz | Readiness trên **cổng HTTP chính** |

Các path bổ sung /livez và /readyz là lựa chọn hữu ích khi Actuator có cổng quản trị riêng: probe chạy trên cổng ứng dụng sẽ kiểm tra chính đường xử lý HTTP mà Pod cần phục vụ. Bảo đảm container thực sự lắng nghe ở port được khai báo; khi chạy phía sau context path hoặc có security filter, xác minh HTTP status thực tế thay vì đoán đường dẫn.

Kiểm tra cục bộ:

~~~bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
~~~

Thông thường readiness thành công sẽ trả HTTP 200 với trạng thái UP; khi chưa sẵn sàng, nhóm có thể trả 503 với trạng thái OUT_OF_SERVICE. Nếu HTTP 401, 403 hay 404, hãy kiểm tra chính sách security, cấu hình endpoint và cổng trước khi kết luận ứng dụng hỏng.

### 5.2. Gắn điều kiện warm-up thật vào readiness

Readiness mặc định của Spring Boot phản ánh ApplicationAvailability. Với ứng dụng còn cần nạp dữ liệu thiết yếu, có thể bổ sung HealthIndicator vào readiness group.

Ví dụ minh họa, giả sử dự án đã có bean EssentialDataLoader chứa logic nạp dữ liệu bắt buộc:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("startupWarmup")
public class StartupWarmupHealthIndicator implements HealthIndicator {
    private final AtomicBoolean loaded = new AtomicBoolean(false);

    @Override
    public Health health() {
        if (loaded.get()) {
            return Health.up().build();
        }
        return Health.outOfService()
                .withDetail("phase", "loading-essential-data")
                .build();
    }

    public void markLoaded() {
        loaded.set(true);
    }
}
~~~

Tác vụ nạp dữ liệu chạy trong ApplicationRunner, trước khi Spring Boot phát tín hiệu sẵn sàng cuối cùng:

~~~java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class EssentialWarmupRunner implements ApplicationRunner {
    private final EssentialDataLoader dataLoader;
    private final StartupWarmupHealthIndicator warmup;

    public EssentialWarmupRunner(
            EssentialDataLoader dataLoader,
            StartupWarmupHealthIndicator warmup) {
        this.dataLoader = dataLoader;
        this.warmup = warmup;
    }

    @Override
    public void run(ApplicationArguments args) {
        dataLoader.loadRequiredReferenceData();
        warmup.markLoaded();
    }
}
~~~

EssentialDataLoader là **thành phần nghiệp vụ cần hiện thực trong dự án**, không phải API sẵn có của Spring Boot. Ví dụ này cố ý chỉ xử lý dữ liệu bắt buộc trước traffic. Nếu load thất bại và ngoại lệ thoát khỏi runner, Spring Boot sẽ khởi động thất bại; cần xác định rõ đây có phải hành vi mong muốn. Đặt timeout và lựa chọn fail-fast/retry có giới hạn phù hợp với mức độ quan trọng của dữ liệu.

Ghép indicator vào health group:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,startupWarmup
~~~

Khi thêm cấu hình này vào mẫu phía trên, ứng dụng chỉ trả readiness thành công nếu trạng thái readiness của Spring Boot tốt **và** dữ liệu thiết yếu đã được nạp. Với tác vụ nền chạy **sau** khi ứng dụng khởi động, cần duy trì indicator ở trạng thái không sẵn sàng cho đến khi tác vụ thật sự hoàn tất; tuyệt đối tránh đánh dấu loaded trước khi dữ liệu đã khả dụng.

Không thêm kiểm tra phụ thuộc ngoài một cách máy móc vào liveness. Ví dụ RDS tạm chậm không có nghĩa JVM cần restart: nếu liveness phụ thuộc DB, hàng loạt Pod có thể tự khởi động lại và làm tình trạng tệ hơn. Ngay cả trong readiness, không nên mặc định ping mọi dịch vụ chung; khi phụ thuộc bị sự cố diện rộng, toàn bộ Pod trở thành NotReady có thể làm mất mọi backend. Hãy cân nhắc circuit breaker, fallback và ảnh hưởng của từng phụ thuộc tới khả năng phục vụ thực tế.

## 6. Cấu hình probes và rolling update trên Alibaba ACK

Ví dụ sau triển khai một API Spring Boot trên ACK. Thay image bằng đường dẫn image thực trong Alibaba Cloud Container Registry (ACR) của dự án; con số tài nguyên và ngưỡng probe chỉ là điểm bắt đầu để đo.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-api
spec:
  replicas: 3
  minReadySeconds: 5
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: java-api
  template:
    metadata:
      labels:
        app: java-api
    spec:
      terminationGracePeriodSeconds: 35
      containers:
        - name: java-api
          image: registry.example.com/cloud-providers-alibaba/java-api:1.0.0
          ports:
            - containerPort: 8080
              name: http
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

**Giải thích lựa chọn:**

- **startupProbe /readyz:** chờ giai đoạn khởi động và warm-up thiết yếu hoàn tất. Với periodSeconds = 5 và failureThreshold = 30, tổng ngân sách theo chu kỳ probe xấp xỉ 150 giây, không phải SLA chính xác; cần tính cả timeout, thời điểm probe đầu và thời gian đáp ứng. Nếu ứng dụng phụ thuộc dịch vụ chậm kéo dài hơn ngân sách, kubelet có thể restart container. Trường hợp chỉ cần bảo vệ liveness trong khi startup, có thể chọn /livez theo khuyến nghị tài liệu Spring Boot và tiếp tục để readiness tự chặn traffic.
- **readinessProbe /readyz:** Pod chỉ vào nhóm backend sẵn sàng sau khi đủ điều kiện. Khi trạng thái tụt xuống, nó sẽ được loại khỏi danh sách endpoint sẵn sàng theo chu kỳ kiểm tra/cập nhật.
- **livenessProbe /livez:** phát hiện container bị kẹt dai dẳng; ngưỡng nên đủ rộng để tránh restart vì ngắt quãng tạm thời.
- **maxUnavailable: 0** và **maxSurge: 1:** trong điều kiện cluster có đủ năng lực và các Pod cũ khỏe, rollout có thể tạo Pod mới trước khi giảm replica cũ. Đây không phải cam kết zero downtime khi node, storage, mạng hoặc phụ thuộc chung gặp sự cố.
- **minReadySeconds: 5:** yêu cầu Pod mới duy trì trạng thái Ready trong ít nhất một khoảng thời gian trước khi được tính là available khi rollout.
- **terminationGracePeriodSeconds** kết hợp **server.shutdown: graceful:** dành thời gian cho yêu cầu đang xử lý kết thúc sau khi Pod được yêu cầu dừng. Cần kiểm tra độ trễ propagation của Service/Ingress/ALB và chu kỳ kết thúc thực tế.

Cấu hình kiểm tra mẫu:

~~~bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/java-api --timeout=5m
kubectl get pods -l app=java-api -w
kubectl describe deployment java-api
~~~

Khi probe thất bại, xem Pod events và log container:

~~~bash
kubectl describe pod <ten-pod>
kubectl logs <ten-pod> -c java-api --tail=200
~~~

Trong các lệnh trên, <ten-pod> là chỗ điền tên Pod thực tế.

**Lưu ý về đường đi lưu lượng:** trạng thái Pod Ready chỉ là một tầng. Nếu dùng ACK Ingress hoặc Alibaba Cloud ALB/CLB với health check riêng, cần kiểm tra path, port, success code, timeout và quá trình cập nhật backend ở cả tầng cân bằng tải. Với triển khai trực tiếp trên ECS, readiness phải được hiện thực bằng cơ chế kiểm tra sức khỏe của ALB/CLB và quy trình đăng ký/loại backend tương ứng; file Deployment Kubernetes không áp dụng cho ECS thuần.

## 7. Chọn ngưỡng probe và xử lý lỗi khởi động

Không có một bộ failureThreshold/periodSeconds đúng cho mọi ứng dụng. Hãy lấy **P99 thời gian sẵn sàng khi cold start** trong môi trường tương đương production rồi cộng biên độ hợp lý cho thay đổi tải, network jitter và container runtime.

Ví dụ nếu P99 cold readiness là 65 giây, startupProbe có ngân sách xấp xỉ 150 giây sẽ cho dư địa; tuy nhiên một nguyên nhân treo vô hạn sẽ mất lâu hơn mới phát hiện. Cần cân bằng thời gian chờ, số lần restart và thời gian rollout.

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý |
|---|---|---|
| Pod bị restart trước khi Spring Boot hoàn tất | Liveness chạy quá sớm, startupProbe thiếu hoặc ngân sách quá ngắn | Thêm/điều chỉnh startupProbe, kiểm tra thời gian P99 và crash logs |
| Pod Running nhưng không Ready | /readyz trả 503, warm-up chưa xong hoặc health group sai | Xem HTTP body nội bộ, logger của runner, config readiness |
| /readyz cục bộ trả 200 nhưng Pod không Ready | Sai port/path, NetworkPolicy, nhiều container hoặc probe timeout | Đọc kubectl describe pod, kiểm tra probe qua đúng cổng của container |
| Pod Ready nhưng request qua ALB vẫn 5xx | ALB/Ingress health check hoặc backend propagation khác trạng thái Pod | Kiểm tra target health, routing, path thực và access log |
| Restart tăng vọt khi RDS gặp sự cố | Liveness kiểm tra DB hoặc deadlock với retries | Chỉ kiểm tra sức khỏe tiến trình ở liveness, thêm fallback/timeout hợp lý |
| First request chậm dù ready nhanh | Lazy bean, cache lạnh, JIT hoặc pool chưa sẵn sàng | Đo P95/P99 yêu cầu đầu và warm-up đường đi thiết yếu |
| Cold start khi scale-out chậm bất thường | CPU throttling, image pull xa region, chờ migration | Phân tích scheduling, pull, CPU cgroup và thứ tự tác vụ |
| Rollout kẹt ở một số replica | Không đủ tài nguyên để cấp maxSurge hoặc probe không thể đạt | Xem events FailedScheduling, quotas, request/limit và trạng thái phụ thuộc |

Cần phân biệt lỗi **startup** với lỗi **readiness trong lúc vận hành**. Nếu một Pod đã chạy tốt nhưng phụ thuộc tạm gián đoạn, thường cần tạm ngừng nhận yêu cầu hoặc thực hiện degraded mode, không tự động chuyển thành vòng lặp restart. Nếu một lỗi làm hỏng tiến trình hoàn toàn, liveness hay process exit mới là tín hiệu phù hợp.

## 8. Các kỹ thuật nâng cao và đánh đổi

### 8.1. Warm-up tuyến xử lý quan trọng

Một số đường đi chậm ở lần gọi đầu vì class loading, tạo kết nối, deserialize, chuẩn bị cache hoặc JIT. Có thể làm ấm trước các đường đi có tác động lớn, nhưng phải:

- Chỉ thực thi thao tác **không gây tác dụng phụ**, tránh tạo đơn hàng, gửi email hoặc ghi dữ liệu thật.
- Giới hạn lượng warm-up để không gây thác truy vấn khi hàng chục Pod cùng scale-out.
- Đặt timeout và quan sát mức tiêu thụ CPU, bộ nhớ, số kết nối.
- Nếu warm-up là điều kiện phục vụ chính xác, đưa nó vào readiness; nếu chỉ cải thiện hiệu năng, cân nhắc warm-up nền và bảo đảm request đầu tiên vẫn có khả năng phục vụ.

### 8.2. Spring AOT, CDS và native image

Spring AOT hoặc GraalVM Native Image có thể thay đổi đáng kể startup profile, nhưng đòi hỏi kiểm tra thư viện, reflection, dynamic proxies, thời gian build, khả năng debug và throughput lâu dài. CDS/AppCDS tận dụng dữ liệu lớp đã chuẩn bị trước, song hiệu quả phụ thuộc phiên bản JDK, classpath và đóng gói thực tế. Chỉ triển khai sau benchmark có dữ liệu và bộ test nghiệp vụ hoàn chỉnh.

### 8.3. Tái sử dụng kết nối và tránh chặn startup không cần thiết

Kết nối pool có thể khởi tạo nhanh hơn bằng cấu hình kích thước phù hợp, nhưng việc mở quá nhiều kết nối song song lúc scale-out sẽ tăng áp lực lên RDS. Điều cần tối ưu là khả năng xử lý yêu cầu đầu tiên ở mức tài nguyên dự kiến, không phải tạo sẵn số kết nối lớn nhất có thể.

Đối với ứng dụng trên ECS, ACK hoặc nền tảng serverless của Alibaba Cloud, cách đo và điểm điều phối readiness khác nhau. ACK có kubelet probe; ECS thường phối hợp health check từ load balancer hoặc bộ điều phối; môi trường serverless có thể xuất hiện cold start ở tầng nền tảng. Chỉ áp dụng cấu hình đúng với nền tảng đang vận hành.

## 9. Quy trình thực hành end-to-end trên ACK

Giả định một Java REST API Spring Boot kết nối RDS có bộ nhớ đệm cấu hình sản phẩm và chạy ba replica sau ALB Ingress.

**Bước 1 – Lấy baseline:** triển khai một image cố định, ghi các mốc JVM start, Spring ready, /readyz 200, Pod Ready, request thành công qua ALB và P95/P99 của yêu cầu đầu tiên. Lặp lại trong các tình huống rollout và scale-out.

**Bước 2 – Phân tích chậm:** bật startup steps trong môi trường kiểm thử; dùng JFR, log truy vấn và quan sát CPU. Nếu phần tốn thời gian là nạp toàn bộ bảng sản phẩm, xác minh liệu chỉ danh mục thiết yếu mới cần sẵn sàng trước traffic.

**Bước 3 – Tách khởi tạo:** nạp dữ liệu thiết yếu trong ApplicationRunner và báo trạng thái bằng StartupWarmupHealthIndicator. Phần preload không ảnh hưởng tính đúng đắn được chuyển ra tác vụ nền có giới hạn. Không chạy migration độc lập trên mọi Pod.

**Bước 4 – Cấu hình probe:** bật /livez, /readyz trên cổng chính; gắn readiness với tác vụ bắt buộc; điều chỉnh startupProbe theo P99. Thử chủ động làm cho warm-up chậm để chắc chắn Pod không nhận traffic sớm.

**Bước 5 – Triển khai an toàn:** đặt requests/limits theo phép đo; cấu hình rolling update, graceful shutdown và theo dõi events. Kiểm tra riêng health check ALB/Ingress.

**Bước 6 – Thử lỗi có kiểm soát:** mô phỏng RDS chậm, xóa một Pod, triển khai phiên bản mới, khởi động nhiều replica cùng lúc. Xác minh rằng service vẫn có backend khỏe, yêu cầu đang chạy được xử lý theo thiết kế và không tạo restart storm.

**Bước 7 – So sánh và quyết định:** báo cáo P50/P95/P99 deploy-to-ready, first-request latency, tỷ lệ HTTP 5xx, CPU, memory, restart count. Giữ tối ưu chỉ khi có lợi ích thực tế và không gây suy giảm độ tin cậy/throughput.

## 10. Tiêu chí hoàn thành và câu hỏi tự kiểm tra

Một cấu hình sẵn sàng triển khai cần chứng minh được các điểm sau:

- Có định nghĩa rõ **điều kiện Ready** theo nhu cầu nghiệp vụ; app mở cổng chưa đủ để coi là Ready.
- Endpoint liveness và readiness trả trạng thái phù hợp, chạy qua đúng port/path và được bảo vệ khỏi lộ thông tin nhạy cảm.
- Startup probe không restart nhầm trong khoảng khởi động hợp lệ; readiness chặn traffic khi khởi tạo quan trọng chưa xong.
- Liveness không phụ thuộc vô điều kiện vào RDS/Redis/OSS hoặc các dịch vụ ngoài.
- Rolling update trên ACK có khả năng giữ backend sẵn sàng, và cơ chế dừng êm xử lý yêu cầu đang chạy.
- Có đo đạc đa lần, dữ liệu trước/sau và kiểm thử lỗi thực tế qua cả đường đi ALB/Ingress.
- Mục tiêu hiệu năng được ghi rõ dưới dạng SLO hoặc ngưỡng vận hành của hệ thống thay vì sao chép thông số probe của ứng dụng khác.

Tự trả lời các câu hỏi:

1. Vì sao một Pod đã ở trạng thái Running vẫn có thể trả /readyz = 503, và điều đó có thể là hành vi đúng?
2. Nếu RDS gặp sự cố ngắn, điều gì sẽ xảy ra khi cả liveness và readiness đều ping RDS?
3. Bật lazy initialization làm Spring ready nhanh hơn nhưng first request chậm gấp bốn lần: nên nhìn những metric nào trước khi quyết định?
4. Khi Pod Ready nhưng ALB vẫn trả 502/503, phải kiểm tra những lớp nào theo thứ tự?
5. Khi scale-out từ ba lên ba mươi replica, tác vụ warm-up nào có khả năng gây áp lực lên RDS và nên giới hạn ra sao?

## Tài liệu tham khảo

- [Spring Boot Reference – Actuator Endpoints và Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): trạng thái liveness/readiness, health group, đường dẫn /livez và /readyz, quan hệ với vòng đời ứng dụng.
- [Spring Boot Reference – Application Startup](https://docs.spring.io/spring-boot/reference/features/spring-application.html): các sự kiện khởi động và cơ chế quan sát startup.
- [Kubernetes – Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): cách kubelet đánh giá và phản ứng với từng loại probe.
- [Alibaba Cloud ACK – Create a Stateless Application by Using a Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment): cấu hình probe, rollout và vận hành workload trên ACK.
