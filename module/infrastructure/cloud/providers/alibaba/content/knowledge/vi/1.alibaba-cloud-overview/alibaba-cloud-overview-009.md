# Lộ trình học Alibaba Cloud dành cho lập trình viên Java

> **Chương:** Tổng quan Alibaba Cloud  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Định hướng:** Học cách xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, từ tài khoản, phân quyền, mạng, máy chủ, lưu trữ và cơ sở dữ liệu đến container, serverless, sự kiện, giám sát, bảo mật và chi phí.

## 1. Mục tiêu và phạm vi

Một lập trình viên Java thường đã biết viết REST API, thao tác cơ sở dữ liệu và đóng gói ứng dụng. Khi triển khai lên cloud, câu hỏi thay đổi: **ứng dụng chạy ở đâu, giao tiếp qua mạng nào, truy cập dữ liệu bằng danh tính gì, phục hồi thế nào khi có lỗi, và chi phí được tính ra sao?** Lộ trình này biến một dịch vụ Spring Boot chạy trên máy cá nhân thành hệ thống có thể triển khai, giám sát và vận hành trên Alibaba Cloud.

Sau khi hoàn thành, người học có thể:

1. Giải thích vai trò của **Region, Zone, RAM, VPC, vSwitch, Security Group**, và chọn cách cô lập tài nguyên.
2. Triển khai API Spring Boot trên **Elastic Compute Service (ECS)**, kết nối an toàn tới **ApsaraDB RDS** và lưu tệp trên **Object Storage Service (OSS)**.
3. Phân biệt khi nào dùng **ECS**, **Serverless App Engine (SAE)**, **Container Service for Kubernetes (ACK)** hoặc **Function Compute (FC)**.
4. Tích hợp tác vụ bất đồng bộ bằng dịch vụ hàng đợi/sự kiện, tránh phụ thuộc vào một lời gọi HTTP kéo dài.
5. Tổ chức log, metric, trace, cảnh báo, sao lưu, quản lý bí mật và kiểm soát quyền theo nguyên tắc tối thiểu.
6. Tự đánh giá một kiến trúc theo khả năng mở rộng, khả năng phục hồi, độ an toàn và **tổng chi phí vận hành**, thay vì chỉ kiểm tra API trả HTTP 200.

**Kiến thức đầu vào:** Java 17/21, Spring Boot, Maven/Gradle, SQL, HTTP/REST, Linux cơ bản, Git, Docker cơ bản. Có thể học Docker song song nếu chưa quen; kiến thức Kubernetes chỉ cần khi chọn nhánh ACK. Các ví dụ dùng một ứng dụng giả định tên **`order-service`**, phục vụ API quản lý đơn hàng và tệp đính kèm.

**Phạm vi thực hành:** Một tài khoản cloud phục vụ lab, tối thiểu một môi trường phát triển, ngân sách hữu hạn. Bảng giá, tính năng và Region/Zone hỗ trợ từng dịch vụ có thể thay đổi; luôn xác minh trên tài liệu và bảng giá chính thức tại thời điểm triển khai.

## 2. Bản đồ công nghệ từ ứng dụng Java đến Alibaba Cloud

| Nhu cầu thực tế của ứng dụng | Dịch vụ hoặc khái niệm cần biết | Điều cần học |
| --- | --- | --- |
| Tài khoản, danh tính và quyền | Alibaba Cloud Account, **Resource Access Management (RAM)**, STS | Xác thực, vai trò, chính sách quyền, thông tin đăng nhập tạm thời |
| Chọn vị trí đặt tài nguyên | Region, Zone | Độ trễ, khả dụng, nơi lưu dữ liệu, dịch vụ hỗ trợ |
| Mạng nội bộ và kết nối | **Virtual Private Cloud (VPC)**, vSwitch, route table, Security Group, NAT Gateway, EIP | Luồng vào/ra, IP riêng/công cộng, quy tắc cổng |
| Điểm vào HTTP/HTTPS | **Application Load Balancer (ALB)**, DNS, chứng chỉ TLS | Phân phối lưu lượng, kiểm tra sức khỏe, kết thúc TLS |
| Máy chủ ảo | **Elastic Compute Service (ECS)** | Hệ điều hành, kích thước instance, disk, triển khai và cập nhật |
| Chạy container | **Container Registry (ACR)**, **ACK**, **SAE** | Image, cấu hình triển khai, scaling, rollout, rollback |
| Hàm xử lý theo sự kiện | **Function Compute** | Invocation, timeout, tính không trạng thái, idempotency |
| Cơ sở dữ liệu quan hệ | **ApsaraDB RDS** (ví dụ MySQL), **PolarDB** | Kết nối riêng tư, pool, backup, migration và khả năng mở rộng |
| Cache | **Tair** (tương thích Redis theo cấu hình/phiên bản) | TTL, cache-aside, xử lý dữ liệu hết hạn |
| Lưu ảnh/tệp | **Object Storage Service (OSS)** | Bucket, object, URL ký hạn sử dụng, vòng đời và quyền đọc |
| Tác vụ bất đồng bộ | **Message Queue for Apache RocketMQ**, EventBridge | Producer, consumer, retry, DLQ, sự kiện |
| Log và theo dõi vận hành | **Simple Log Service (SLS)**, CloudMonitor, ActionTrail | Log có cấu trúc, metric, cảnh báo, nhật ký hoạt động quản trị |
| Hạ tầng khai báo | Terraform/provider Alibaba Cloud hoặc giải pháp IaC tương thích | Môi trường tái lập, review thay đổi, quản lý state |

Tên sản phẩm trong bảng phản ánh **vai trò kỹ thuật**. Đừng học thuộc tên dịch vụ tách khỏi nhu cầu: hãy bắt đầu từ một vấn đề của `order-service` và chọn công cụ giải quyết vấn đề đó. Ví dụ, OSS dùng cho ảnh và tài liệu, còn RDS lưu bản ghi đơn hàng và metadata của tệp.

## 3. Kiến trúc đích của bài thực hành

```mermaid
flowchart LR
    U[Người dùng / Client] --> HTTPS[DNS + HTTPS]
    HTTPS --> ALB[Application Load Balancer]
    subgraph VPC["VPC - mạng riêng"]
      ALB --> APP["Spring Boot API\nECS / SAE / ACK"]
      APP --> DB[("RDS MySQL")]
      APP --> CACHE[("Tair - tùy chọn")]
      APP --> MQ["Message Queue\nRocketMQ - tùy chọn"]
      MQ --> WORKER["Worker Java / Function Compute"]
    end
    APP --> OSS[("OSS - bucket riêng tư")]
    APP -. "log / metric" .-> OBS["SLS + CloudMonitor"]
    WORKER -. "log / metric" .-> OBS
```

Một thiết kế thực tế cần bổ sung các lớp sau:

- **Lớp định danh:** RAM role/policy cho người, pipeline và workload; khóa truy cập dài hạn chỉ dùng khi thật cần, được quản lý như bí mật và có quy trình thay vòng đời.
- **Lớp mạng:** ứng dụng và RDS dùng kết nối riêng trong VPC khi dịch vụ hỗ trợ; ALB tiếp nhận truy cập bên ngoài, không mở trực tiếp cổng RDS ra Internet.
- **Lớp triển khai:** mã Java đóng gói thành JAR/image; cấu hình khác nhau giữa development/staging/production được truyền qua môi trường hoặc hệ thống quản lý cấu hình.
- **Lớp dữ liệu:** tách transaction trong RDS, binary file trong OSS, dữ liệu cache có thể tái tạo, và event cho xử lý nền.
- **Lớp vận hành:** health check, log có correlation ID, metric, cảnh báo, sao lưu, khôi phục, dashboard chi phí và quy trình rollback.

Sơ đồ là **kiến trúc tham chiếu**, không yêu cầu bật tất cả sản phẩm trong một lab. Ở giai đoạn đầu, `ALB → một ECS Spring Boot → RDS` và một bucket OSS là đủ. Khi đã nắm được luồng mạng, quyền và chi phí, mới bổ sung container, cache và sự kiện.

## 4. Lộ trình đề xuất theo giai đoạn

Nếu dành khoảng **6–8 giờ mỗi tuần**, có thể đi qua các cột mốc trong 8–10 tuần. Thời lượng chỉ là gợi ý; phần ACK và hạ tầng tự động thường cần nhiều thời gian hơn.

| Giai đoạn | Chủ đề chính | Bài thực hành bắt buộc | Sản phẩm bàn giao |
| --- | --- | --- | --- |
| **0. Chuẩn bị** | Spring Boot, CLI, Git, ngân sách lab | Chạy `order-service` ở local, thêm health endpoint | Repo có hướng dẫn chạy và test |
| **1. Danh tính** | Account, RAM, MFA, chính sách quyền, billing | Tạo danh tính dùng cho lab với quyền tối thiểu, bật cảnh báo chi phí | Sơ đồ vai trò và giới hạn quyền |
| **2. Mạng** | Region/Zone, VPC, vSwitch, Security Group, ALB | Thiết kế luồng Internet → API → RDS | Sơ đồ mạng và ma trận cổng |
| **3. Compute** | ECS, disk, Linux, JDK, dịch vụ hệ thống | Triển khai JAR, khởi động lại có kiểm soát, health check | URL HTTPS truy cập API |
| **4. Dữ liệu** | RDS, OSS, backup, migration | API tạo đơn hàng và upload tệp an toàn | Dữ liệu trong RDS; object trong OSS |
| **5. Đóng gói/vận hành** | Docker, ACR, SAE **hoặc** ACK | Build image, triển khai, rollout/rollback | Pipeline triển khai có phiên bản |
| **6. Tác vụ bất đồng bộ** | RocketMQ/EventBridge/Function Compute | Xử lý tác vụ phát sinh từ đơn hàng, có retry | Luồng event quan sát và kiểm thử được |
| **7. Tin cậy và chi phí** | SLS, CloudMonitor, bảo mật, autoscaling, cost | Cảnh báo lỗi, diễn tập sự cố, đo chi phí | Dashboard, runbook và bảng ngân sách |
| **8. Tái lập hạ tầng** | IaC, backup/restore, kiến trúc tổng hợp | Tái tạo môi trường bằng cấu hình, kiểm thử khôi phục | Demo capstone và tài liệu vận hành |

Các giai đoạn đầu nên hoàn thành theo thứ tự; sau giai đoạn 4, có thể học sâu một trong hai nhánh: **backend thiên ứng dụng** (SAE/FC, tích hợp dịch vụ) hoặc **backend thiên nền tảng** (ACK/Kubernetes, IaC, network và vận hành). Không cần dùng ACK để chứng minh một ứng dụng Java nhỏ đã sẵn sàng chạy cloud.

## 5. Giai đoạn 0–2: Chuẩn bị, danh tính và mạng

### 5.1. Chuẩn bị ứng dụng Java có thể triển khai

Tạo một ứng dụng Spring Boot nhỏ, ít nhất có `GET /api/ping`, `POST /api/orders`, `GET /api/orders/{id}` và `GET /actuator/health`. Chọn phiên bản Java/Spring Boot đang được dự án hỗ trợ, thêm Spring Web, Spring Data JPA, MySQL driver và Actuator; dùng Flyway hoặc Liquibase cho thay đổi schema.

Ví dụ một endpoint kiểm tra liveness của tầng HTTP:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class PingController {
    @GetMapping("/ping")
    Map<String, String> ping() {
        return Map.of("message", "pong");
    }
}
```

Cấu hình Spring Boot cần được bên ngoài hóa. Ví dụ `application.properties`:

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
spring.datasource.hikari.maximum-pool-size=${DB_POOL_SIZE:10}

spring.jpa.hibernate.ddl-auto=validate
management.endpoints.web.exposure.include=health,info
management.endpoint.health.probes.enabled=true
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
```

Không đưa URL có mật khẩu, access key, token hoặc bí mật thật vào Git. `ddl-auto=validate` giúp phát hiện lệch schema khi khởi động; tạo bảng bằng migration có kiểm soát. Phân biệt **liveness** (process còn hoạt động) với **readiness** (ứng dụng có thể nhận traffic); health check không nên vô tình làm lộ thông tin cấu hình nhạy cảm.

Trước khi sử dụng cloud, kiểm tra:

1. Build và chạy được ứng dụng trên máy cá nhân.
2. Unit/integration test quan trọng chạy thành công, ít nhất với luồng tạo và tra cứu đơn hàng.
3. Ứng dụng chịu được restart; state quan trọng nằm ở database/object storage, không phụ thuộc file tạm của máy chạy.
4. Có cách xác định version triển khai (commit SHA, build version) và cách rollback.

### 5.2. Thiết lập tài khoản và RAM

Trong lab, bắt đầu từ mô hình đơn giản:

- **Chủ tài khoản:** cấu hình bảo mật, thanh toán, MFA; hạn chế dùng danh tính này cho công việc thường nhật.
- **Người học/quản trị lab:** danh tính RAM có quyền đúng phạm vi thực hành; dùng MFA khi hỗ trợ và tránh cấp toàn quyền ngoài nhu cầu.
- **Ứng dụng Spring Boot:** sử dụng RAM role hoặc cơ chế cấp **thông tin đăng nhập tạm thời** phù hợp với môi trường ECS/SAE/ACK; chỉ được thao tác bucket/path và dịch vụ thật sự cần.
- **CI/CD:** danh tính riêng có quyền tạo artifact và triển khai trong môi trường được giao, không mặc nhiên có quyền xóa toàn bộ hạ tầng.

Thực hành kiểm chứng quyền bằng hai tình huống: thao tác hợp lệ được chấp nhận, thao tác ngoài phạm vi bị từ chối. Cần hiểu **permission denied** là vấn đề chính sách hoặc scope, không phải lý do để gán quyền administrator lâu dài.

**Tiêu chí hoàn thành:** giải thích được ai có quyền vào Alibaba Cloud Console, ai có quyền gọi API cloud và tại sao workload Java không nên chứa cặp AccessKey cứng trong `application.yml`.

### 5.3. VPC và các luồng kết nối

Chọn một Region đáp ứng yêu cầu độ trễ, vị trí dữ liệu, hỗ trợ dịch vụ và chi phí. Một VPC có thể gồm các vSwitch ở một hoặc nhiều Zone. Security Group kiểm soát traffic vào/ra của tài nguyên phù hợp; route table xác định tuyến; NAT Gateway/EIP phục vụ nhu cầu egress/Internet theo thiết kế.

Ví dụ ma trận kết nối cần vẽ **trước** khi tạo tài nguyên:

| Nguồn | Đích | Cổng/protocol ví dụ | Nguyên tắc |
| --- | --- | --- | --- |
| Trình duyệt/người dùng | ALB public listener | TCP 443 | Cho phép HTTPS từ Internet |
| ALB | Spring Boot instance/pod | TCP 8080 hoặc cổng backend | Chỉ cho phép từ nguồn ALB theo cơ chế kiểm soát phù hợp |
| Spring Boot | RDS MySQL | TCP 3306 | Kết nối riêng, giới hạn nguồn ứng dụng |
| Spring Boot | OSS API | HTTPS 443 | Cấp quyền RAM đúng bucket/object |
| Spring Boot | Dịch vụ log/metric | HTTPS/TLS hoặc agent | Chỉ đẩy dữ liệu cần quan sát |

Các con số cổng là **ví dụ**, có thể đổi theo cấu hình. Mục tiêu là lý giải được toàn bộ đường đi của một request và phân biệt lỗi **DNS**, **route**, **Security Group**, **TLS**, **quyền RAM** với lỗi **ứng dụng Java**.

**Bài lab:** vẽ hai phương án `ECS có IP public` và `ECS private sau ALB`, giải thích vì sao phương án sau thường dễ kiểm soát mặt tấn công hơn cho workload sản xuất; chạy một yêu cầu từ client vào API, chứng minh RDS không có endpoint mở công khai cho khách truy cập.

## 6. Giai đoạn 3–4: Triển khai Spring Boot và quản lý dữ liệu

### 6.1. Chạy JAR trên ECS

ECS là điểm học tốt vì thấy rõ các trách nhiệm của máy chủ: cấu hình CPU/RAM, hệ điều hành, JDK, volume, firewall, deploy, restart, vá lỗi và theo dõi tài nguyên.

Quy trình lab:

1. Tạo ECS đúng Region/VPC/vSwitch và Security Group đã thiết kế.
2. Cài runtime Java phù hợp, tạo tài khoản chạy ứng dụng có quyền hạn chế; không chạy service thường xuyên bằng root.
3. Build JAR và đưa artifact lên máy qua kênh an toàn; chạy bằng `systemd` hoặc bộ quản lý service tương đương.
4. Cấu hình biến môi trường/bí mật theo cách phù hợp, giới hạn quyền đọc file cấu hình.
5. Dùng ALB/HTTPS để truy cập ứng dụng và gắn health check tới endpoint thích hợp.
6. Thực hiện restart hoặc triển khai phiên bản mới; ghi lại cách phát hiện lỗi và khôi phục phiên bản trước.

Ví dụ lệnh chạy thủ công để kiểm tra artifact trước khi cấu hình service:

```bash
java -version
java -jar order-service.jar
curl -fsS http://127.0.0.1:8080/actuator/health
```

Lệnh trên giả định JAR đã được copy và ứng dụng lắng nghe ở cổng 8080. Trong môi trường dài hạn, sử dụng service manager, giới hạn quyền, restart policy và cơ chế thu thập log.

**Câu hỏi kiểm tra:** Nếu API dùng 100% CPU hoặc OutOfMemoryError, làm sao nhận biết từ metric, JVM log và ứng dụng? Tăng kích thước ECS giải quyết tạm thời được vấn đề nào, và vấn đề nào vẫn cần sửa code hoặc cấu hình JVM/pool?

### 6.2. Kết nối ApsaraDB RDS

Mô hình hợp lý cho đơn hàng: MySQL lưu `orders`, `order_items` và `attachments` (chỉ metadata). RDS vận hành database engine, nhưng nhóm phát triển vẫn chịu trách nhiệm schema, index, query, transaction, cấu hình kết nối, backup policy và thử phục hồi.

Các bước:

1. Tạo RDS ở vị trí mạng có thể kết nối riêng với runtime Java; kiểm tra allowlist/Security Group theo loại RDS đang sử dụng.
2. Tạo database và tài khoản ứng dụng với quyền cần thiết; tài khoản migration có thể tách khỏi tài khoản runtime.
3. Dùng cấu hình kết nối từ biến môi trường hoặc secret manager; bật TLS giữa ứng dụng và DB khi môi trường/driver hỗ trợ và yêu cầu.
4. Chạy migration có version. Tạo đơn hàng và đọc lại dữ liệu sau khi restart API.
5. Kiểm tra giới hạn connection pool và timeout. Không tạo một connection mới cho mỗi request nếu có thể dùng pool.
6. Tạo hoặc xác minh chính sách backup; thực hành khôi phục vào môi trường thử nghiệm.

**Bài tập dữ liệu:** gửi hai request tạo cùng một đơn hàng với cùng `idempotency key`. Nếu nghiệp vụ yêu cầu duy nhất, API phải đảm bảo không tạo bản ghi trùng; transaction và unique constraint thường quan trọng hơn retry ở tầng mạng.

### 6.3. Lưu tệp trên OSS theo quyền tối thiểu

OSS lưu dữ liệu object, không thay thế database quan hệ. Với một tệp đính kèm, RDS có thể lưu `order_id`, `object_key`, `content_type` và trạng thái xử lý; nội dung tệp được lưu trong OSS.

Luồng upload phù hợp cho ứng dụng web/mobile:

```mermaid
sequenceDiagram
    participant Client
    participant API as Spring Boot API
    participant OSS as OSS bucket private
    participant DB as RDS
    Client->>API: Yêu cầu tạo upload (metadata)
    API->>API: Kiểm tra người dùng, kích thước, loại tệp
    API-->>Client: URL ký ngắn hạn + object key
    Client->>OSS: Upload trực tiếp theo URL đã ký
    OSS-->>Client: Kết quả upload
    Client->>API: Xác nhận hoàn tất
    API->>OSS: Kiểm tra object/metadata nếu cần
    API->>DB: Lưu metadata và trạng thái
    API-->>Client: Hoàn tất
```

Đây là một **mẫu thiết kế**, cần hiện thực bằng SDK/API ký URL tương thích phiên bản OSS đang dùng. URL ký phải có thời hạn ngắn, phạm vi hành động phù hợp và object key do server kiểm soát. Không công khai bucket chỉ để client upload dễ hơn; luôn giới hạn dung lượng, loại tệp, quyền truy cập và xử lý trường hợp upload thất bại hoặc client bỏ dở.

Khi viết code Java cho OSS:

- Đóng gói thao tác `put/get/delete/presign` sau một interface trong ứng dụng để logic nghiệp vụ độc lập với SDK cụ thể.
- Dùng credential provider theo RAM role hoặc thông tin đăng nhập tạm thời của runtime; tránh hardcode AccessKey.
- Đặt timeout, retry có giới hạn, ghi log request ID và xử lý các lỗi như `403 AccessDenied`, `404 NoSuchKey`, timeout, sai Region/endpoint.
- Cân nhắc encryption, lifecycle rule, versioning và chính sách giữ dữ liệu tùy giá trị của tệp.

**Tiêu chí hoàn thành:** một order có thể đính kèm object, API xác minh quyền đọc của người gọi, người lạ không lấy được object nếu không được phép, và việc restart API không làm mất tệp.

## 7. Giai đoạn 5: Từ JAR trên ECS sang container và nền tảng chạy

Container giúp đóng gói runtime nhất quán, nhưng không tự động giải quyết database migration, secret, phân quyền và giám sát. Đóng gói ứng dụng sau khi luồng ECS + RDS + OSS đã ổn định.

Ví dụ Dockerfile tối giản cho JAR Java 21 (đổi phiên bản theo ứng dụng):

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/order-service.jar /app/order-service.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/order-service.jar"]
```

Image cần được build, kiểm tra lỗ hổng và lưu trong **Container Registry (ACR)**; tag bằng version hoặc commit SHA thay vì chỉ dựa vào `latest`. Không sao chép file chứa secret vào image. Với container, cần xem xét memory limit và cấu hình JVM, shutdown hook, readiness probe và log ra stdout/stderr.

### 7.1. Chọn ECS, SAE, ACK hay FC

| Tiêu chí | ECS | SAE | ACK | Function Compute |
| --- | --- | --- | --- | --- |
| Hình thức | VM tự quản lý | Nền tảng triển khai ứng dụng | Kubernetes được quản lý | Hàm/chức năng theo sự kiện hoặc yêu cầu |
| Người học cần quản lý | OS, runtime, service | Ứng dụng và cấu hình triển khai | Deployment, pod, service, cluster và vận hành K8s | Handler, cấu hình runtime, trigger và giới hạn thực thi |
| Phù hợp | Học nền tảng, workload đặc thù | Team muốn vận hành ứng dụng ít hơn | Nhiều dịch vụ, nhu cầu kiểm soát orchestration | Tác vụ ngắn, không trạng thái, luồng sự kiện |
| Điểm cần kiểm chứng | Vá OS, HA, scaling | Giới hạn môi trường và tích hợp | Chi phí/độ phức tạp cluster | Timeout, cold start, concurrency và kết nối phụ thuộc |

**Quy tắc chọn nhánh:** nếu mục tiêu là backend Java giao sản phẩm nhanh, thử **SAE** trước; nếu cần học deployment Kubernetes, ingress, autoscaling và vận hành nhiều microservice, chọn **ACK**. Function Compute thường hợp cho xử lý nền hoặc tác vụ rời rạc hơn là thay mọi thành phần bằng function.

Thực hành một pipeline cơ bản: `Git push → test → build JAR → build image → scan → push ACR → deploy staging → smoke test → promote production`. Cấu hình rollback theo phiên bản artifact; với thay đổi schema, sử dụng migration tương thích ngược trong giai đoạn chuyển tiếp.

### 7.2. Các điều kiện phải kiểm tra khi rollout

- **Readiness:** instance/pod mới chỉ nhận request khi cấu hình, DB và các dependency trọng yếu sẵn sàng.
- **Graceful shutdown:** request đang xử lý được kết thúc trong giới hạn hợp lý trước khi process bị dừng.
- **Horizontal scaling:** nhiều bản sao không dùng state chỉ tồn tại trong memory; session/cache có phương án chia sẻ khi cần.
- **Backward compatibility:** bản API cũ và mới có thể chạy song song trong quá trình rollout nếu hệ thống yêu cầu.
- **Rollback:** có cách trở về artifact và cấu hình trước, bao gồm xử lý migration đã chạy.

## 8. Giai đoạn 6: Tích hợp event-driven và serverless

Ứng dụng Java thường phải gửi email, tạo hóa đơn, xử lý ảnh hoặc đồng bộ hệ thống thứ ba sau khi đặt hàng. Nếu toàn bộ nằm trong request HTTP, latency và mức độ phụ thuộc tăng. Chuyển những tác vụ thích hợp sang hàng đợi giúp tách producer và consumer.

Ví dụ:

```mermaid
sequenceDiagram
    participant User
    participant API as Order API
    participant DB as RDS
    participant MQ as RocketMQ
    participant Worker as Java Worker / FC
    User->>API: POST /orders
    API->>DB: Lưu giao dịch đơn hàng
    API-->>User: 201 Created
    API->>MQ: Xuất bản OrderCreated (theo cơ chế tin cậy)
    MQ->>Worker: Nhận sự kiện
    Worker->>Worker: Xử lý idempotent
    Worker-->>MQ: ACK / kết quả xử lý
```

Sơ đồ cố ý nhấn mạnh chữ **“theo cơ chế tin cậy”**: nếu ghi DB thành công nhưng publish message thất bại, dữ liệu và sự kiện có thể lệch. Với workflow quan trọng, tìm hiểu **transactional outbox** hoặc cơ chế đảm bảo nhất quán tương ứng. Consumer phải xử lý được redelivery, retry và dữ liệu trùng; phân biệt lỗi tạm thời với lỗi không thể khôi phục, có chiến lược dead-letter queue khi hệ thống hỗ trợ.

Bài lab gợi ý:

1. Tạo đơn hàng và ghi sự kiện `OrderCreated`.
2. Worker Java nhận event, sinh bản ghi tác vụ hoặc chạy một xử lý giả lập.
3. Gửi trùng event, chứng minh kết quả nghiệp vụ không bị nhân đôi.
4. Giả lập timeout của phụ thuộc, quan sát retry, backoff và cảnh báo.
5. Đo độ trễ từ tạo đơn tới hoàn thành xử lý nền.

**EventBridge** có thể hữu ích khi cần định tuyến sự kiện từ nguồn này sang đích khác theo mô hình hỗ trợ; **Function Compute** hữu ích cho xử lý theo trigger. Chọn tích hợp dựa trên khả năng sẵn có của dịch vụ trong Region và yêu cầu retry/độ bền/chi phí, không mặc nhiên coi mọi nguồn event có cùng semantics.

## 9. Giai đoạn 7: Quan sát, bảo mật, hiệu năng và chi phí

### 9.1. Quan sát từ góc nhìn người dùng đến JVM

Tập tối thiểu nên có:

| Loại tín hiệu | Cần theo dõi | Phản ứng khi bất thường |
| --- | --- | --- |
| HTTP | Request rate, latency p95/p99, tỷ lệ 4xx/5xx | Kiểm tra thay đổi phiên bản, downstream, quá tải |
| JVM | Heap, GC pause, thread, CPU, container memory | Tìm memory leak, pool nghẽn, cấu hình JVM |
| Database | Connection usage, slow query, deadlock, CPU/storage | Kiểm tra index, transaction và pool |
| Event processing | Queue backlog, age of oldest message, retry/DLQ | Tìm consumer lỗi hoặc thiếu năng lực xử lý |
| Hạ tầng | ECS/pod health, network, disk, ALB target health | Xác định hỏng instance, tuyến mạng hoặc triển khai |
| Chi phí | Compute, RDS, OSS, traffic, log retention | Kiểm tra tài nguyên bỏ quên hoặc lưu lượng tăng bất thường |

Có thể đưa log ứng dụng vào **SLS**, metric/cảnh báo qua **CloudMonitor** và tích hợp tracing theo stack observability của hệ thống. Log nên có timestamp, level, service, environment, version, request/correlation ID, thời lượng và mã lỗi. Không ghi password, token, nội dung cá nhân nhạy cảm hoặc toàn bộ request body tùy tiện.

Ví dụ log có cấu trúc ở tầng ứng dụng:

```json
{
  "level": "INFO",
  "service": "order-service",
  "environment": "staging",
  "event": "order_created",
  "orderId": "demo-123",
  "traceId": "example-trace-id",
  "durationMs": 42
}
```

Dữ liệu trên chỉ là mẫu. Trong thực tế, hạn chế hoặc ẩn `orderId` nếu nó có thể liên kết tới thông tin cá nhân theo chính sách xử lý dữ liệu của sản phẩm.

**Lab sự cố:** tạm làm sai một cấu hình DB ở staging, quan sát readiness fail, tỉ lệ lỗi tăng, thông báo cảnh báo, log nguyên nhân và quy trình rollback. Viết lại chuỗi bằng chứng theo thứ tự: `triệu chứng → tín hiệu → nguyên nhân → khắc phục → ngăn tái diễn`.

### 9.2. Bảo mật theo từng ranh giới

Bảo mật cloud là trách nhiệm kết hợp giữa dịch vụ được quản lý và cấu hình/ứng dụng của nhóm phát triển:

- **Danh tính:** RAM least privilege, MFA, vai trò cho workload, vòng đời credential, tách quyền CI/CD khỏi quyền người dùng.
- **Mạng:** Security Group theo đường giao tiếp thực tế, RDS/instance private khi có thể, HTTPS/TLS, kiểm soát egress và endpoint.
- **Dữ liệu:** mã hóa khi truyền/lưu theo yêu cầu, phân quyền OSS, sao lưu và xác minh khả năng phục hồi.
- **Ứng dụng:** xác thực/phân quyền ở API, kiểm tra input, chống SQL injection bằng query tham số hóa, giới hạn upload, tránh SSRF khi xử lý URL.
- **Vận hành:** theo dõi thay đổi cấu hình/quyền qua nhật ký quản trị như ActionTrail, kiểm tra bản vá, quét image/dependency, diễn tập xử lý sự cố.

Không mặc định rằng việc đặt dịch vụ trong VPC đã đủ để bảo mật. Một ứng dụng có `*` quyền truy cập OSS vẫn có nguy cơ rò rỉ dữ liệu khi bị chiếm quyền, dù database không public.

### 9.3. Tính chi phí trước khi mở rộng

Để tránh học xong rồi quên xóa tài nguyên, dự trù chi phí ngay từ đầu. Công thức lập ngân sách minh họa:

```text
Tổng chi phí kỳ =
  compute (ECS / SAE / ACK / FC)
+ database và backup
+ object storage và request
+ băng thông ra Internet / ALB / EIP / NAT
+ message / log / giám sát
+ các dịch vụ bổ sung và thuế/phí áp dụng
```

Lập một bảng theo ngày hoặc tháng với **số lượng**, **đơn giá thực tế tại Region**, **thời gian sử dụng** và **chi phí dự kiến**. Phải kiểm tra mô hình tính phí của từng dịch vụ: có tài nguyên tính theo giờ, dung lượng, request, lưu lượng hoặc mức cam kết. Tối ưu bằng cách dùng tài nguyên nhỏ vừa đủ trong lab, giảm thời gian bật ECS không cần thiết, đặt retention hợp lý cho log, cấu hình lifecycle cho OSS và xóa tài nguyên thử nghiệm sau khi xác minh không còn phụ thuộc.

**Bài thực hành FinOps:** so sánh hai phương án cùng tải (ECS + RDS với một bản sao; nền tảng triển khai ứng dụng được quản lý + RDS). Ghi rõ giả định traffic, số request, dữ liệu lưu, outbound traffic, thời gian sử dụng, chi phí và công sức vận hành. Không suy rằng một dịch vụ “serverless” luôn rẻ hơn trong mọi tải.

## 10. Giai đoạn 8: Hạ tầng khai báo, kiểm thử khả năng phục hồi

Khi hiểu tài nguyên vận hành thủ công, chuyển sang Infrastructure as Code (IaC) để môi trường có thể review và tái tạo. Dù dùng Terraform với provider Alibaba Cloud hay công cụ IaC phù hợp, nên tổ chức biến riêng cho Region, CIDR, môi trường, kích thước instance và nhãn tài nguyên.

Quy trình khuyến nghị:

1. Khai báo network, runtime, database, bucket, policy cần thiết dưới dạng code.
2. Đưa thay đổi IaC vào pull request, xem trước plan và đánh giá tác động trước apply.
3. Lưu **state** ở vị trí có kiểm soát truy cập và cơ chế chống ghi đồng thời; không commit state chứa thông tin nhạy cảm.
4. Tách development/staging/production bằng cấu hình có kiểm soát; tránh copy thủ công tài nguyên khiến môi trường lệch nhau.
5. Thực hiện backup/restore drill: khôi phục dữ liệu thử nghiệm, chạy smoke test, ghi lại thời gian khôi phục.
6. Viết runbook cho sự cố deployment, DB connection, 5xx tăng, queue backlog và bí mật bị lộ.

Phân biệt hai mục tiêu phục hồi:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường tính bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa mong muốn để khôi phục dịch vụ sau gián đoạn.

Việc chọn single-zone hay multi-zone, backup frequency và số bản sao phải dựa trên RPO/RTO, yêu cầu kinh doanh và chi phí. Không thể tuyên bố high availability chỉ vì đã tạo nhiều VM nếu các VM cùng phụ thuộc một điểm lỗi.

## 11. Đồ án tổng hợp: Order API trên Alibaba Cloud

**Bối cảnh:** nhóm phát triển có `order-service` viết bằng Spring Boot. Người dùng cần tạo đơn, tra cứu trạng thái và tải tệp đính kèm. Sau khi tạo đơn, hệ thống gửi sự kiện để một worker tạo thông báo giả lập. Nhóm cần một bản triển khai có quy trình rollback và có thể giải thích chi phí.

**Yêu cầu chức năng**

- `POST /api/orders` tạo đơn hàng; `GET /api/orders/{id}` lấy đơn hàng; các request được kiểm tra dữ liệu đầu vào.
- RDS lưu dữ liệu quan hệ; OSS lưu tệp; API chỉ trả URL truy cập tệp khi người dùng được phép.
- Khi đơn hàng được tạo, sự kiện được xử lý bất đồng bộ; gửi sự kiện trùng không tạo kết quả trùng.
- Spring Boot cung cấp health endpoint và log có correlation ID.

**Yêu cầu phi chức năng**

- Chỉ ALB/điểm vào được chỉ định nhận traffic từ Internet; đường tới RDS được giới hạn.
- Runtime ứng dụng dùng RAM role hoặc credential tạm phù hợp; không có AccessKey trong source hoặc container image.
- Pipeline có test, build, version và khả năng rollback; thử restart/rollout mà không mất dữ liệu.
- Có dashboard tối thiểu cho HTTP latency/error, JVM, DB, hàng đợi và cảnh báo lỗi.
- Có bảng ước lượng chi phí và kế hoạch dọn dẹp lab; có ghi chú về backup và thử phục hồi.

**Thực nghiệm chấp nhận**

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| Khởi tạo order, restart app, đọc lại | Dữ liệu vẫn còn trong RDS |
| Upload, tải có quyền, tải không có quyền | Người được phép truy cập được; người khác bị từ chối |
| Dừng một instance/pod trong cấu hình nhiều bản sao | Kiểm tra đường đi request và thời gian phục hồi |
| Sai mật khẩu DB hoặc giới hạn kết nối ở staging | Có log/metric/cảnh báo; phát hiện và sửa được |
| Nhận cùng event nhiều lần | Tác vụ nghiệp vụ không bị thực thi trùng ngoài ý muốn |
| Deploy phiên bản có lỗi | Có tín hiệu nhận biết và rollback theo runbook |
| Đối chiếu tài nguyên cuối lab | Tài nguyên không cần thiết đã được giải phóng |

**Thang đánh giá gợi ý (100 điểm):** mạng và IAM 20; ứng dụng Java + RDS/OSS 25; triển khai và rollback 20; observability/bảo mật 20; chi phí, backup và tài liệu 15. Điểm chỉ có ý nghĩa nếu nhóm trình bày được *bằng chứng kiểm thử* (response, dashboard, log, sơ đồ, bản ghi khôi phục), không chỉ ảnh chụp màn hình các dịch vụ đã tạo.

## 12. Những lỗi điển hình khi chuyển từ Java local lên cloud

| Triệu chứng | Nguyên nhân nên kiểm tra đầu tiên | Hướng điều tra |
| --- | --- | --- |
| API timeout nhưng process vẫn chạy | SG/route/ALB target health, downstream chậm | Theo dõi request qua ALB → ứng dụng → DB |
| `Communications link failure` khi kết nối MySQL | Endpoint, VPC, allowlist/SG, DNS, TLS, port | Kiểm tra kết nối từ runtime tới RDS |
| OSS trả `403` | RAM policy, bucket policy, endpoint, chữ ký, thời gian hết hạn | Kiểm tra principal, scope và request ID |
| Sau scale có mất session hoặc upload lỗi | State lưu trên máy hoặc request phụ thuộc instance | Đưa state dùng chung ra dịch vụ phù hợp |
| Đơn hàng tạo hai lần | Retry không idempotent, thiếu unique constraint | Áp dụng idempotency key, transaction và ràng buộc dữ liệu |
| Có message nhưng worker không xử lý | Subscription, quyền, consumer crash, retry/DLQ | Đo backlog, đọc log consumer và mô phỏng redelivery |
| Chi phí tăng dù traffic thấp | ECS/RDS chạy liên tục, NAT/egress, lưu log dài hạn | Xem breakdown theo sản phẩm và tài nguyên |
| Chỉ xảy ra lỗi sau deploy | Sai biến môi trường/secret, migration, health probe | So sánh revision, log, kiểm tra rollback |

Trong mọi tình huống, phân tách điều tra theo **ứng dụng → runtime → mạng → dịch vụ cloud → quyền truy cập**. Một thông báo `AccessDenied` từ API cloud thường cần đọc policy và danh tính đang sử dụng; tăng timeout HTTP không giải quyết được nó.

## 13. Tự kiểm tra kiến thức và tiêu chí hoàn thành lộ trình

Hãy tự trả lời các câu hỏi sau bằng sơ đồ hoặc demo chạy được:

1. Region và Zone ảnh hưởng thế nào tới latency, khả dụng và chi phí? Khi nào cần đặt tài nguyên ở nhiều Zone?
2. Một request từ Internet tới Spring Boot đi qua những thành phần mạng nào? Nếu ALB báo backend unhealthy, bạn kiểm tra gì trước?
3. RAM user khác RAM role thế nào trong bài toán ứng dụng đang chạy trên ECS hoặc container? Credential tạm giảm rủi ro nào?
4. Vì sao nên lưu metadata trong RDS và nội dung file trong OSS? URL ký có lợi ích và rủi ro gì?
5. Khi nào chọn ECS, SAE, ACK hoặc FC? Chi phí vận hành của con người thay đổi thế nào?
6. Làm sao tránh xử lý hai lần một sự kiện khi message được giao lại? Làm sao xử lý chuyện DB commit thành công nhưng publish thất bại?
7. Bạn cần metric, log và cảnh báo nào để biết người dùng không thể tạo đơn dù server vẫn chạy?
8. RPO, RTO được xác minh như thế nào bằng một bài thử restore cụ thể?
9. Khi traffic tăng gấp mười, bottleneck có thể xuất hiện ở JVM, pool, DB, queue hay băng thông như thế nào?
10. Nếu phải đóng toàn bộ môi trường lab trong ngày, bạn biết tài nguyên nào cần xóa, tài nguyên nào cần giữ lại và dữ liệu nào phải sao lưu không?

**Hoàn thành lộ trình** khi người học tự triển khai được một API Java có dữ liệu bền vững, truy cập đúng quyền, health/log/metric, quy trình release–rollback, ước lượng chi phí và tài liệu phục hồi. Quan trọng hơn, người học phải giải thích được *vì sao* chọn từng dịch vụ và chứng minh phương án đó đáp ứng nhu cầu hiện tại.

## 14. Cách học tiếp sau đồ án

Sau bài tổng quan, có thể đào sâu theo mục tiêu nghề nghiệp:

- **Java backend chuyên nghiệp:** connection pooling, transactional outbox, cache consistency, circuit breaker, idempotency, distributed tracing, tối ưu ORM/SQL và kiểm thử tích hợp.
- **Cloud-native Java:** ACR, ACK, Kubernetes deployment/service/ingress, autoscaling, rolling update, resource request/limit, OpenTelemetry và GitOps.
- **Platform/DevOps:** Terraform/IaC, networking nâng cao, IAM governance, CI/CD an toàn, disaster recovery, SLO và quản trị chi phí đa môi trường.
- **Serverless/event-driven:** Function Compute, EventBridge, RocketMQ, trigger, retry semantics, xử lý dữ liệu không trạng thái và kiểm soát concurrency.

Khi tra cứu tài liệu chính thức, ưu tiên theo thứ tự: **hướng dẫn sản phẩm tại Region đang sử dụng → yêu cầu SDK/runtime tương ứng → giới hạn/quota → cơ chế bảo mật → cách tính phí**. Một ví dụ từ blog cũ có thể vẫn dạy đúng ý tưởng nhưng đã khác tên API, cấu hình hoặc chính sách bảo mật hiện hành.
