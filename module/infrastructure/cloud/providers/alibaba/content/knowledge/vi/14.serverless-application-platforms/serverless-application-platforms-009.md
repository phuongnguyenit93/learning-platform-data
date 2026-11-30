# Serverless App Engine cho ứng dụng và tác vụ Java trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Một nền tảng học trực tuyến có thể gồm API Spring Boot phục vụ yêu cầu HTTP 24/7, dịch vụ xử lý nghiệp vụ Spring Cloud/Dubbo và những việc chạy theo lịch như xuất báo cáo, chấm điểm ngoại tuyến, tổng hợp thống kê hoặc dọn dữ liệu cũ. Nếu mọi thành phần chạy trên ECS do nhóm tự quản lý, nhóm phải cài máy, cập nhật OS, quản lý container/runtime, nâng cấp, load balancer, capacity và xử lý những máy nhàn rỗi. Nếu đưa toàn bộ vào một function chạy ngắn, các ứng dụng Java lớn hoặc job có nhiều bước vẫn cần được thiết kế lại.

**Serverless App Engine (SAE)** của Alibaba Cloud là nền tảng lưu trữ ứng dụng do nhà cung cấp quản lý. SAE cho phép triển khai Java bằng **JAR, WAR hoặc container image** mà không phải tự điều hành một ACK cluster hay những ECS host phía dưới. SAE cũng có mô hình **Job Templates**, dùng cho tác vụ hữu hạn được kích hoạt theo lịch hoặc HTTP/HTTPS và tự giải phóng compute sau khi job hoàn tất.

Bài thuộc chương **Serverless và nền tảng ứng dụng**, trong module **CLOUD_PROVIDERS_ALIBABA**: xây dựng và vận hành ứng dụng Spring Boot trên Alibaba Cloud, kết nối RAM, VPC, ECS, OSS, database, container, serverless và hệ thống sự kiện; đồng thời đáp ứng bảo mật, tính mở rộng, giám sát và kiểm soát chi phí.

**Mục tiêu:** Sau khi học, bạn sẽ phân biệt Application và Job; chọn artifact Java; thiết lập region/namespace/VPC, health checks, routing, autoscaling; viết Java batch trả exit code đúng; cấu hình cron, HTTP triggers, retry, concurrency, timeout; bảo vệ RAM/STS và dữ liệu RDS/OSS; giám sát bằng SLS/ARMS; dự toán CU; thực hành tích hợp và có runbook khi xảy ra sự cố.

## 2. SAE so với ECS, ACK và Function Compute

### 2.1. Cách SAE quản lý workload

~~~mermaid
flowchart TB
    CI["Developer / CI-CD"] --> ART["JAR / WAR / Container Image"]
    ART --> SAE["Alibaba Cloud SAE<br/>Application and Job management"]
    SAE --> WEB["Java application instances<br/>Spring Boot / Spring Cloud / Dubbo"]
    SAE --> JOB["Java Job instances<br/>Cron / Event / HTTP"]
    CLIENT["Client HTTPS"] --> LB["CLB / NLB / ALB / Gateway"]
    LB --> WEB
    EB["EventBridge / Trigger"] --> JOB
    WEB --> RDS[("RDS / Tair")]
    WEB --> OSS[("OSS / NAS")]
    JOB --> RDS
    JOB --> OSS
~~~

SAE quản lý một phần provisioning, lifecycle, instance count, log và monitoring. Nhưng **SAE không tự đảm bảo tính đúng đắn của code, quyền cloud API, nhất quán dữ liệu RDS/OSS, backup, network policy hay ngân sách**.

SAE sử dụng công nghệ nền tảng container/Kubernetes, nhưng **không phải cluster ACK mà người dùng có quyền quản trị Kubernetes API đầy đủ**. Không tự coi một namespace SAE là Kubernetes Namespace do bạn tạo bằng `kubectl`, cũng không coi YAML Helm/Kubernetes trong ACK có thể deploy trực tiếp sang SAE.

### 2.2. Ma trận lựa chọn

| Nền tảng | Đơn vị deploy | Người dùng quản lý | Hợp với |
| --- | --- | --- | --- |
| SAE Application | Java JAR/WAR/image, application instances | App config, release, policy, IAM, dữ liệu | API và microservices lâu dài, ít muốn vận hành hạ tầng |
| SAE Jobs | Job template, mỗi lần thực thi hữu hạn | Trigger, code, retries, timeout, idempotency | Scheduled reports, ETL nhỏ/vừa, batch offline |
| ECS | VM, process/container | OS, patching, capacity và code | Workload cần tùy chỉnh hệ điều hành hoặc phần mềm đặc thù |
| ACK | K8s Deployment/Job/CronJob/StatefulSet | Kubernetes resources, node pools, add-ons | Nhiều workload cần Kubernetes networking/scheduling và control sâu |
| Function Compute | Function/event handler | Function logic, trigger/runtime constraints | Event-driven ngắn, coupling thấp, theo workload phù hợp |

Không có nền tảng nào **luôn rẻ hơn**: phải so sánh tài nguyên, runtime, số lần gọi, SLO, chi phí các dịch vụ liên quan và công sức vận hành.

### 2.3. Application và Job là hai vòng đời khác nhau

| Đặc tính | SAE Application | SAE Job |
| --- | --- | --- |
| Mục tiêu | Nhận traffic liên tục | Hoàn tất một nhiệm vụ |
| Bắt đầu | Deploy app, platform duy trì instances | Cron hoặc HTTP/HTTPS trigger |
| Kết thúc | Cho đến khi app stop/scale hoặc thay version | Khi job kết thúc, lỗi, timeout hoặc bị hủy |
| Kết quả | Response HTTP/RPC, state bên ngoài | Output bền vững, exit status, job records |
| Mở rộng | Scheduled, metric, hybrid policy | Concurrency, task instances/sharding |
| An toàn khi retry | Request-level idempotency | Job-level idempotency bắt buộc khi có side effects |
| Quan sát | App health, QPS, p95/p99, scaling | Job runs, duration, exit status, retries, output integrity |

**Ví dụ:** API `learning-api` nhận `POST /reports`, kiểm tra học viên có quyền, rồi yêu cầu `daily-report-job` tạo báo cáo. API nên trả trạng thái 202/reportId; Job sinh file và cập nhật RDS/OSS độc lập, tránh giữ HTTP request trong nhiều phút.

## 3. Đóng gói ứng dụng Java cho SAE

### 3.1. JAR, WAR, image và runtime

| Phương pháp | Artifact | Runtime cần chọn | Khi nào phù hợp |
| --- | --- | --- | --- |
| Executable JAR | Spring Boot fat JAR | Standard Java Application Runtime Environment | API, service, Spring Cloud/Dubbo dạng JAR |
| WAR | Servlet WAR | Apache Tomcat tương thích | Legacy Spring MVC/Tomcat, packaging WAR |
| Image | OCI container image trên ACR/registry | Startup trong image hoặc override theo SAE | Java/JDK tùy chỉnh, native dependencies, CI/CD chuẩn hóa |
| HSF JAR/WAR | Artifact HSF | EDAS-Container version tương ứng | Dự án dùng middleware HSF, không phải mọi Spring Boot |

Theo tài liệu **Deploy a Java application** cập nhật 28/09/2026, SAE cung cấp các Java runtime tùy loại package. **Lightweight** và **Professional** là edition **invite-only beta** tại thời điểm tài liệu; ngoài beta, ứng dụng thường được tạo ở **Standard Edition**. Phạm vi Basic/Advanced Application Monitoring và Microservices Governance thay đổi theo edition và có thể tính phí khác nhau.

Không giả định mọi JDK, edition, tính năng đều khả dụng ở mọi region. Kiểm tra console trước khi đóng gói hoặc chuyển workloads production.

### 3.2. Build JAR và chọn memory

Với Spring Boot có plugin đóng gói executable JAR:

~~~bash
# Ví dụ dự án Maven đã cấu hình spring-boot-maven-plugin.
mvn -DskipTests=false clean package

# Kiểm tra trên môi trường test, không chạy trực tiếp trong production.
java -XX:MaxRAMPercentage=65.0 -jar target/learning-api.jar \
  --spring.profiles.active=staging
~~~

**Java memory:** `MaxRAMPercentage` chỉ điều chỉnh phần heap tương đối, không giới hạn toàn bộ bộ nhớ JVM. Metaspace, code cache, native buffers, thread stacks và monitoring agents cũng tiêu thụ RAM. Đo **RSS, GC pause, thread count**; không mặc định 1 GiB RAM của instance cho phép heap 1 GiB.

### 3.3. WAR không tự tương thích với mọi Tomcat

WAR chạy với Tomcat ngoài cần cấu hình bootstrap và dependencies tương thích. Nếu chuyển từ executable JAR sang WAR, kiểm tra:

- Spring Boot và Jakarta Servlet version.
- Tomcat version trong SAE.
- Context path và application port.
- JVM options và profile.
- Session persistence không phụ thuộc một process.
- Health check path trong context path.

Với HSF, phải chọn runtime EDAS phù hợp chứ không chỉ nhìn phần mở rộng `.war`.

### 3.4. Khi chọn image

~~~dockerfile
# Ví dụ; production nên pin digest của base image đã được quét lỗi.
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/learning-api.jar /app/app.jar
RUN useradd -r -u 10001 appuser
USER 10001
EXPOSE 8080
ENTRYPOINT ["java","-XX:MaxRAMPercentage=65.0","-jar","/app/app.jar"]
~~~

Đây là Dockerfile hướng dẫn cho một base image có lệnh `useradd`. Nếu dùng Alpine/distroless, bước tạo user/permissions khác. Pin image digest, kiểm tra CVE/SBOM và giữ version trước để rollback.

**Không triển khai Helm chart trực tiếp vào SAE**: tài liệu SAE 12/08/2026 ghi rõ Helm không được hỗ trợ như ở ACK. Có thể dùng **saectl**, console, API hoặc CI/CD plugin theo **SAE-specific schema**, không sao chép ngẫu nhiên manifest K8s.

## 4. Quy hoạch region, namespace và networking

### 4.1. SAE namespace

Trong SAE, namespace là phạm vi logic cho quản lý ứng dụng, service discovery và phân tách môi trường. Nó được chọn theo **region** và liên kết tới mạng của dịch vụ.

~~~text
Region: <region được phê duyệt>
  Namespace: learning-dev
  Namespace: learning-staging
  Namespace: learning-prod
~~~

Theo hướng dẫn deploy Java, **namespace của application không thể đổi sau khi tạo**. Nếu muốn đưa service sang namespace khác, hãy lên kế hoạch ứng dụng mới và cutover, không nghĩ đổi một tên trong config là đủ.

SAE namespace **không phải ranh giới bảo mật hoàn toàn**. Phải kết hợp VPC/SG, RAM, quyền RDS, OSS bucket policy và tách account/cluster nếu threat model yêu cầu.

### 4.2. VPC, vSwitch, Security Group

- **VPC:** network private cho SAE instances và các resource như RDS/Tair.
- **vSwitch:** subnet trong một zone; cần đủ IP cho số instances và scale-out.
- **Security Group:** kiểm soát luồng ingress/egress ở lớp VPC.
- **NAT/EIP:** dùng cho outbound Internet khi workload cần, có chi phí riêng.
- **CLB/NLB/ALB:** điểm vào ổn định và cân bằng tải tùy thiết kế.

Hướng dẫn thay đổi network SAE (17/07/2026) cho phép một số ứng dụng triển khai qua **tối đa 3 vSwitch** theo tính năng hiện hành; không mặc định multi-zone bảo đảm HA nếu load balancer hay database vẫn có single point of failure.

### 4.3. Gọi RDS/OSS từ SAE

~~~mermaid
flowchart LR
    USER["HTTPS client"] --> LB["CLB / ALB Gateway"]
    subgraph VPC["VPC riêng"]
      LB --> API["SAE learning-api"]
      API --> RDS[("RDS private endpoint")]
      API --> REDIS[("Tair / Redis")]
      JOB["SAE Java Job"] --> RDS
      JOB --> OSS["OSS regional endpoint"]
    end
    API -. "Internet outbound nếu cần" .-> NAT["NAT Gateway / EIP"]
~~~

Khi lỗi kết nối RDS:

1. Xác nhận SAE, RDS ở cùng VPC hoặc có route/CEN hợp lệ.
2. Dùng **private RDS endpoint** khi cùng VPC.
3. Kiểm tra RDS whitelist theo nguồn vSwitch/CIDR SAE và Security Group.
4. Kiểm tra DNS/TCP connectivity trước.
5. Nếu TCP thông nhưng MySQL báo `Access denied`, kiểm tra database account/privileges.
6. Kiểm tra TLS và connection pool limits khi autoscaling.

**Không mở database ra `0.0.0.0/0` để giải quyết tạm**. Với OSS, network route/TLS đúng vẫn chưa đủ nếu RAM/STS/bucket policy từ chối thao tác.

### 4.4. Cách ứng dụng nhận traffic

SAE Application **không tự public trên Internet chỉ vì đã deploy thành công**. Muốn có endpoint ổn định, cấu hình CLB public/private, NLB hoặc ALB gateway route theo tính năng được hỗ trợ, kèm HTTPS/TLS và health check.

**Không hard-code private IP của instance SAE**: địa chỉ có thể thay khi deploy/restart/scale. Tài liệu CLB SAE năm 2026 cũng nêu rõ vấn đề này.

## 5. Spring Boot API: stateless và health checks

### 5.1. Ví dụ Spring Boot REST API

~~~java
package com.example.learning;

import java.time.Instant;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class LearningApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningApiApplication.class, args);
    }
}

@RestController
class HealthDemoController {
    @GetMapping("/api/ping")
    public Map<String, String> ping() {
        return Map.of("service", "learning-api",
                      "time", Instant.now().toString());
    }
}
~~~

Ví dụ dùng Java 17+, Spring Boot 3 và dependencies **spring-boot-starter-web** cùng **spring-boot-starter-actuator**. Không coi đoạn code là repo hoàn chỉnh; cần build config và tests.

### 5.2. Cấu hình Actuator, probes và shutdown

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
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Với Actuator phù hợp, có thể kiểm tra:

~~~text
GET /api/ping
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

Phân biệt:

- **Startup probe:** chờ ứng dụng hoàn thành khởi động JVM/Spring Context.
- **Liveness probe:** quyết định instance có cần restart khi ứng dụng thực sự không khỏe.
- **Readiness probe:** quyết định instance đã đủ điều kiện nhận request qua load balancer/gateway chưa.

Theo tài liệu SAE về health checks cập nhật 21/06/2026, HTTP response **200–399** được coi là thành công ở kiểu HTTP health check; có thresholds, initial delay, period và timeout. Không tạo liveness phụ thuộc một RDS đang lỗi tạm thời, khiến toàn bộ instances cùng restart. Cũng không public toàn bộ Actuator endpoints nhạy cảm ra Internet.

### 5.3. Graceful shutdown và dữ liệu bền vững

Khi deploy hoặc scale-in, SAE có thể dừng instances. Spring Boot nên:

- Ngừng nhận request mới bằng readiness/lifecycle.
- Chờ request đang xử lý tới giới hạn cho phép.
- Đóng connection pools, giảm retry storm.
- Lưu file báo cáo lên OSS hoặc NAS thay vì filesystem tạm.
- Lưu nghiệp vụ và transaction trong RDS.
- Không giữ user session duy nhất trong một instance khi có nhiều replicas.

Không suy luận `server.shutdown=graceful` tự hoàn tất mọi WebSocket/streaming/job dài; phải phối hợp drain timeouts của load balancer và SAE lifecycle features.

## 6. Deploy JAR/WAR qua SAE Console

### 6.1. Chuẩn bị

Cần activate SAE, RAM identity có quyền, region/namespace/VPC, artifact JAR/WAR đã test, resource budget và các kết nối đến database/OSS. Không dùng Alibaba Cloud root account trong pipeline hằng ngày.

### 6.2. Các bước tạo Java Application

1. Vào **SAE Console → Application List**.
2. Chọn **region** và **namespace**.
3. Chọn **Create Application**, edition phù hợp quyền tài khoản.
4. Chọn **Code Package-based Deployment**.
5. Chọn **Java**, sau đó **Deployment with JAR Packages** hoặc **Deployment with WAR Packages**.
6. Với JAR Spring Boot, chọn **Standard Java Application Runtime Environment**; với WAR chọn Apache Tomcat tương thích.
7. Upload local artifact hoặc URL package, gắn version dễ truy vết.
8. Chọn instance resource type, CPU, memory, số instances ban đầu.
9. Trong Advanced Settings, cấu hình startup command, env, health checks, network, logs.
10. Tạo app, theo dõi **Change Records**, application instance status và readiness.
11. Nếu cần public access, gắn CLB/NLB/ALB route với TLS/health phù hợp.
12. Kiểm thử `/api/ping` và rollback plan trước khi cấp traffic production.

Lưu ý lệnh khởi động Java có thể được SAE runtime tự dựng. Nếu console chỉ yêu cầu Java options/arguments, **đừng điền nguyên lệnh `java -jar`** vào trường không chấp nhận cú pháp đó.

### 6.3. Ví dụ cấu hình JVM

~~~bash
# Minh họa khái niệm; trường command trên SAE phải theo đúng runtime.
java -XX:MaxRAMPercentage=65.0 \
  -Duser.timezone=Asia/Ho_Chi_Minh \
  -jar learning-api.jar \
  --spring.profiles.active=production
~~~

Không chọn tỷ lệ heap 65% theo cảm tính ở production; hãy đo JVM RSS/GC và native memory. Health path có thể đổi khi dùng Tomcat context path hoặc management port riêng.

## 7. Image deployment, ACR và CI/CD

### 7.1. Đường triển khai có thể kiểm toán

~~~text
Git source + code review
  → unit/integration tests
  → build Spring Boot artifact
  → container image build
  → scan vulnerabilities / SBOM
  → push image lên ACR private registry
  → staging SAE deploy theo immutable digest
  → smoke + integration + load tests
  → approval + canary/phased release production
  → theo dõi SLO, rollback nếu cần
~~~

Với Java app đang chạy trên ACK, di chuyển sang SAE không phải chỉ đổi tên namespace. Chuyển phần **Deployment, Service, Ingress, HPA, ConfigMaps/Secrets và Pod volumes** sang cấu hình SAE tương ứng. Các CRDs/Helm charts không tự chuyển đổi.

### 7.2. saectl và bản thiết kế minh họa

**saectl** có các lệnh kiểu `saectl apply -f application.yaml` và một **SAE-specific YAML schema**. Không giả định một Kubernetes Deployment YAML chuẩn sẽ chạy trực tiếp trên SAE.

Mẫu sau là **bản ghi thiết kế, không phải payload saectl/API**:

~~~yaml
# Architecture worksheet only, not runnable saectl syntax.
saeApp:
  name: learning-api
  namespace: learning-prod
  deploy:
    artifact: "private-acr-image"
    imageDigest: "<verified-sha256-digest>"
  runtime:
    cpuCores: 1
    memoryGiB: 2
    containerPort: 8080
    minInstances: 2
  networking:
    vpc: "<vpc-id>"
    vSwitches: ["<vswitch-a>", "<vswitch-b>"]
    securityGroup: "<security-group-id>"
  probes:
    readinessPath: "/actuator/health/readiness"
    livenessPath: "/actuator/health/liveness"
~~~

Để chạy bằng saectl thật, dùng hướng dẫn **Manage applications using the saectl tool** và schema đúng phiên bản/edition.

## 8. Biến môi trường, secret và danh tính workload

### 8.1. Code và môi trường phải tách rời

Trong Spring Boot có thể tham chiếu giá trị từ environment bằng **placeholder**. Ví dụ ứng dụng cần:

~~~text
DB_JDBC_URL
DB_USERNAME
DB_PASSWORD
OSS_BUCKET
OSS_REGION
SPRING_PROFILES_ACTIVE
~~~

Dưới đây là **cú pháp Spring Boot chính thức** được dựng từ placeholder trong mã ví dụ:

~~~yaml
spring:
  datasource:
    url: "${DB_JDBC_URL}"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"

app:
  oss:
    bucket: "${OSS_BUCKET}"
    region: "${OSS_REGION}"
~~~

SAE hỗ trợ environment variables, configuration injection và một số tính năng secret/config phù hợp edition. **Không ghi giá trị bí mật vào Git, image hoặc log**. Tách profile và secrets giữa staging/production.

### 8.2. RAM, STS và quyền thấp nhất

- CI/CD chỉ cần quyền tạo/cập nhật SAE apps trong scope được duyệt, không cần AdministratorAccess.
- Java service đọc OSS chỉ cần `oss:GetObject` trên prefix cần dùng.
- Job tạo report chỉ cần `oss:PutObject`/đọc đúng bucket/prefix và RDS permissions cần thiết.
- Dùng credential provider, temporary identity hoặc RAM role **được SAE phiên bản sử dụng hỗ trợ**, không hard-code long-lived AccessKey.
- Có chính sách rotation/thu hồi secret và giới hạn ai được xem môi trường runtime.
- Không nhầm Kubernetes ServiceAccount/RRSA của ACK với quyền cloud workload tự động cấp sẵn trên mọi SAE app.
- Không nhúng full signed OSS URL, STS Security Token, JDBC password vào logs.

### 8.3. Các dịch vụ có billing riêng

| Phụ thuộc | Kiểm tra bảo mật/kết nối | Chi phí thường tách khỏi SAE |
| --- | --- | --- |
| ApsaraDB RDS | Private endpoint, whitelist, DB account, TLS | DB compute, storage, backup |
| OSS | Endpoint, RAM/bucket policy, encryption | Requests, storage, egress |
| MSE/Nacos | Discovery, authentication | MSE registry/governance |
| Tair/Redis | Private networking, credentials | Cache instances/usage |
| CLB/NLB/ALB | TLS, health, WAF/ACL theo nhu cầu | LB và network |
| SLS/ARMS | Least privilege, dữ liệu log | Ingest/index/retention/traces |
| NAT/EIP | Egress policy và giới hạn traffic | NAT/EIP data transfer |

## 9. Autoscaling SAE Application mà không gây dao động

### 9.1. Các policy hỗ trợ

SAE có **manual scaling** và ba nhóm autoscaling policy theo tài liệu cập nhật **20/06/2026**:

1. **Scheduled:** duy trì số instances theo lịch ngày/tuần/tháng.
2. **Metric-based:** thay đổi số instances theo CPU, memory, TCP connections, application QPS/response time hoặc metric của CLB được hỗ trợ.
3. **Hybrid:** kết hợp ngưỡng theo lịch với tín hiệu metric trong cùng policy.

Tại thời điểm tài liệu, một ứng dụng có thể có **tối đa 5 scheduled policies hoặc 1 metric-based hoặc 1 hybrid**; không bật đồng thời ba nhóm policy. **Giới hạn mặc định 50 instances/app** có thể cần xin mở quota khi tải lớn.

Tài liệu SAE lưu ý khi auto scaling policy đang bật, **không thực hiện các thao tác manual lifecycle** như deploy, restart, scale, stop hay thay instance specification theo quy trình khác; cần disable policy trước rồi thao tác và bật lại khi phù hợp. Nếu có activity chưa hoàn tất, phải đợi activity đó kết thúc trước khi thay policy.

### 9.2. Ví dụ giờ học cao điểm

Giả sử `learning-api` có yêu cầu giả định:

~~~text
Giờ ít người dùng:
  2 instances × 1 vCPU, 2 GiB memory
Giờ học cố định 08:00–10:00:
  Dự kiến 6 instances
Tải đột xuất:
  Có thể cần tối đa 10 instances

Application SLO (mục tiêu học tập):
  p95 HTTP latency < 300ms
  HTTP 5xx rate < 1%
~~~

Một **hybrid policy** có thể tăng baseline trước giờ học và dùng QPS/CPU cho spike ngoài dự kiến. Nhưng app mới không có năng lực ngay lúc metric vượt ngưỡng; còn thời gian cấp instance, khởi động JVM, warm-up và readiness.

~~~mermaid
flowchart LR
    L["Traffic tăng"] --> M["Metric sampling"]
    M --> A["SAE autoscaling decision"]
    A --> P["New instance provision"]
    P --> J["JVM/Spring Boot startup"]
    J --> H["Readiness healthy"]
    H --> LB["Load balancer gửi traffic"]
~~~

### 9.3. Scale-out không tự giải quyết downstream bottleneck

Một Spring Boot instance có HikariCP max pool là 10 connections. Nếu tăng từ 2 lên 10 instances:

~~~text
2 instances × 10 connections  = 20 connections (lý thuyết)
10 instances × 10 connections = 100 connections (lý thuyết)
~~~

Kết quả phụ thuộc cách pool cấp kết nối thực tế, nhưng đủ cho thấy **RDS có thể thành bottleneck mới**. Tương tự, tăng instances có thể làm vượt quota OSS, MSE, Redis hoặc hệ thống downstream.

Cần đo CPU, memory RSS, QPS, p95/p99, 5xx, DB connections, slow query và cache miss; không chỉ đếm số instances.

### 9.4. Chống flapping

Metric/hybrid policy hỗ trợ **scale-out/scale-in step size, stabilization windows** và tùy chọn **disable scale-in**. Mục tiêu là không thêm/rút instances theo một mẫu ngắn hạn.

- Scale-out phải đủ nhanh để đáp ứng tải, nhưng chỉ thêm theo mức độ/quota hợp lý.
- Scale-in thường cần quan sát lâu hơn để không rút backend giữa một burst.
- Spring Boot readiness phải bảo đảm backend mới không nhận traffic khi cache/JVM chưa sẵn sàng.
- Giữ baseline khi API cần trả lời nhanh, không coi “serverless” là bảo đảm scale-to-zero không cold-start.
- Có thể dùng scheduled pre-scale nếu giờ học/thi đã biết.

**Không lấy ngưỡng CPU 60% hay 70% làm mặc định đúng với mọi API**. Cần benchmark với request mix và database thật hoặc test tương đương.

## 10. SAE Jobs: tác vụ Java hữu hạn và EventBridge

### 10.1. Job Template và từng lần thực thi

**SAE Jobs** dành cho **batch/offline không quá nhạy cảm độ trễ**. Theo hướng dẫn ngày **25/08/2026**, tạo một **Job Template** chứa image/JAR/script, CPU/RAM, trigger, concurrency, timeout/retries. Mỗi trigger sinh lần thực thi; SAE cấp instance xử lý và giải phóng compute khi hoàn thành.

~~~mermaid
flowchart TD
    TEMPLATE["SAE Job Template<br/>Image/JAR/Script + Resources"]
    CRON["Periodic schedule<br/>EventBridge"] --> TRIG["Trigger"]
    HTTP["One-time HTTP/HTTPS"] --> TRIG
    TRIG --> TEMPLATE
    TEMPLATE --> RUN["Create Job instance(s)"]
    RUN --> JAVA["Java batch main()"]
    JAVA --> STATUS{"Exit status / timeout"}
    STATUS -->|"Success"| FIN["Mark Success / release compute"]
    STATUS -->|"Failed"| RETRY["Retry theo template"]
    RETRY -->|"Còn lần thử"| RUN
    RETRY -->|"Hết lượt"| FAIL["Failed record + alert"]
~~~

**Không mặc định exactly-once**. Sự kiện, retries hoặc nhiều người gọi trigger có thể khiến cùng một logical job được xử lý hơn một lần nếu business code không phòng tránh.

### 10.2. Phân biệt với Spring `@Scheduled`

Nếu Spring Boot API có 4 instances và mỗi instance chạy:

~~~java
@Scheduled(cron = "0 0 2 * * *")
public void makeDailyReport() { /* ... */ }
~~~

bốn tiến trình có thể chạy **bốn lần** cùng nhiệm vụ lúc 02:00, trừ khi có distributed lock/scheduler điều phối. Đó là ví dụ nguy hiểm cho tạo invoice, chấm điểm hoặc gửi email.

Một SAE **Periodic Job** định nghĩa lịch riêng với Application. Với cùng logic báo cáo, việc khởi động batch theo template rõ ràng hơn so với một scheduler cài trong mọi API replica.

### 10.3. Ba dạng deployment Job

Theo tài liệu Job Template:

- **Image Deployment:** lấy container image từ ACR, account khác hoặc custom image nếu được phép.
- **Code Package Deployment:** chọn stack/language, runtime và package tương ứng.
- **Shell Script:** chạy command/script theo cấu hình, phù hợp tác vụ quản trị có kiểm soát.

Với Java Spring Boot batch, ưu tiên image hoặc JAR có **entrypoint chạy hữu hạn**. Nếu dùng lại image của HTTP service nhưng không override startup, Tomcat tiếp tục chạy và Job không kết thúc.

### 10.4. Default, BestEffort và BestEffort First

| Instance Type | Tính chất | Phù hợp |
| --- | --- | --- |
| **Default** | Compute ổn định, không bị preempt theo đặc tính sản phẩm | Job có deadline chặt, không muốn gián đoạn |
| **BestEffort** | Có thể bị preempt/evict, hiệu năng biến động | Batch chịu retry, đã có checkpoint/idempotency |
| **BestEffort First** | Ưu tiên BestEffort, fallback Default khi bị preempt theo mô tả | Muốn cân bằng khả năng gián đoạn với tính sẵn sàng |

Không chọn BestEffort chỉ vì thấy giá thấp nếu job đang viết dữ liệu nhiều bước không có khả năng resume.

## 11. Viết Java Job chạy một lần và thoát đúng

### 11.1. Không mở web server cho batch

Một Job Java phù hợp:

1. Parse input và logical run key.
2. Validate quyền và ràng buộc ngày/tenant.
3. Claim idempotency lock trong RDS nếu có side effects.
4. Xử lý một lần, ghi output có thể kiểm tra (OSS/RDS).
5. Log kết quả, release lock/lease.
6. Trả **exit code 0** khi thành công, **nonzero** khi lỗi.
7. Dừng process; không giữ Tomcat hoặc thread chạy vô hạn.

Ví dụ Spring Boot 3.x / Java 17+ **dry-run**:

~~~java
package com.example.learning.job;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.stereotype.Component;

@SpringBootApplication
public class DailyReportJobApplication {
    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(DailyReportJobApplication.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        ConfigurableApplicationContext ctx = app.run(args);
        int exitCode = SpringApplication.exit(ctx);
        System.exit(exitCode);
    }
}

@Component
class DailyReportRunner implements ApplicationRunner {
    private static final Logger log =
        LoggerFactory.getLogger(DailyReportRunner.class);

    @Override
    public void run(ApplicationArguments args) {
        String value = System.getenv("REPORT_DATE");
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("REPORT_DATE is required");
        }

        LocalDate reportDate;
        try {
            reportDate = LocalDate.parse(value); // ISO yyyy-MM-dd
        } catch (DateTimeParseException e) {
            throw new IllegalArgumentException("Invalid REPORT_DATE", e);
        }

        String runKey = "daily-report:" + reportDate;
        log.info("Job started: runKey={}", runKey);

        // DRY-RUN: chưa thực sự ghi RDS hoặc OSS.
        // Production: acquire unique runKey, calculate,
        // write temporary object, verify, commit/publish.

        log.info("Job completed: runKey={}", runKey);
    }
}
~~~

Đoạn trên là **phần ứng dụng minh họa**, cần một build project Spring Boot 3 đúng dependencies. Khi ApplicationRunner ném lỗi, Spring Boot run thất bại; kiểm tra mã thoát thật trong SAE Job Records. **Không bọc catch Exception rồi gọi `System.exit(0)`**, vì nó biến failure thành Success giả.

### 11.2. Container image Job

~~~dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/daily-report-job.jar /app/app.jar
USER 10001
ENTRYPOINT ["java","-XX:MaxRAMPercentage=65.0","-jar","/app/app.jar"]
~~~

Với UID numeric không tồn tại trong `/etc/passwd`, bảo đảm image/runtime hỗ trợ và file permissions phù hợp. Trong thực tế có thể tạo user non-root rõ ràng và dùng base image được pin digest.

### 11.3. Tham số logical run

~~~text
REPORT_DATE=2026-11-29
REPORT_BUCKET=learning-reports-private
REPORT_PREFIX=daily/
SPRING_PROFILES_ACTIVE=job
~~~

**Không hard-code REPORT_DATE cho Periodic Job production**. Khi retry qua nửa đêm, việc tự gọi `LocalDate.now()` có thể làm job đổi sang ngày mới và xử lý sai dữ liệu. Tốt hơn là truyền **logical schedule date** hoặc một `runKey` ổn định được ghi trong RDS.

Nếu job có thể chạy nhiều ngày/timezone, xác nhận cron timezone của EventBridge/SAE và `-Duser.timezone` của JVM, không đoán theo máy developer.

## 12. Thiết lập Job Template trên SAE Console

### 12.1. Prerequisites

SAE Jobs cần **SAE + EventBridge** được activate và cấp quyền phù hợp. Tài liệu Job Template 2026 đề cập service-linked role **AliyunServiceRoleForEventBridgeSendToSAE** cho EventBridge gửi trigger đến SAE khi được yêu cầu.

Với RAM user, phải kiểm tra quyền SAE, EventBridge và role authorization đúng scope. Không cấp AdministratorAccess chỉ để qua bước setup.

### 12.2. Periodic Job

1. Mở **SAE Console → Job Templates**.
2. Chọn region và namespace test.
3. Chọn **Create Job Template**; đặt tên `learning-daily-report`.
4. Chọn **Image** hoặc **Code Package Deployment** của Java Job.
5. Chọn instance type, CPU/memory và số concurrent instances.
6. Ở Task Settings chọn **Periodic Task**.
7. Nhập cron đúng cú pháp console. Tutorial chính thức dùng `*/1 * * * ?` cho **mỗi phút**, nhưng production nên chọn lịch hợp nghiệp vụ và xác minh timezone.
8. Chọn concurrency policy, timeout, retries và sharding nếu dùng.
9. Cấu hình environment và SLS logs.
10. Create, theo dõi **Job Records**, log/stdout và kết quả business.

Không chạy báo cáo lớn mỗi phút trên RDS production chỉ để kiểm thử cron. Các con số bài lab nên dùng dataset giả và ngân sách hạn chế.

### 12.3. One-time Job qua HTTPS

1. Tạo Job Template khác với **One-time Task**.
2. Chọn **HTTP/HTTPS** và request method, ưu tiên HTTPS POST khi tạo công việc.
3. Chọn security settings; tài liệu mô tả các lựa chọn như **No configuration, Secure domain, IP range**.
4. Nếu endpoint public, **không coi No configuration an toàn**: bất kỳ caller đến URL có thể tạo job và phát sinh chi phí hoặc side effects.
5. Hạn chế bằng private endpoint/nguồn tin cậy hoặc đặt một API gateway/backend đã xác thực ở phía trước; gắn rate limiting/quota và audit.
6. Sau khi tạo, lấy trigger URL và chỉ dùng trong môi trường được phép.
7. Kiểm tra Job Records và không public URL đầy đủ trong log/tài liệu.

### 12.4. Ví dụ gọi trigger

Theo tài liệu `ExecJob`, một one-time HTTP trigger có thể nhận JSON chứa Envs:

~~~bash
# URL là placeholder: chỉ chạy với endpoint được cấp riêng cho bài lab.
curl -X POST "<SAE_JOB_TRIGGER_URL>" \
  -H "Content-Type: application/json" \
  --data '{"Envs":[{"name":"REPORT_DATE","value":"2026-11-29"}]}'
~~~

Payload trên minh họa SAE **Job trigger**, không phải REST endpoint của ứng dụng Java. Phải dùng request schema/permission đúng của version hiện hành, không tùy ý chèn environment secrets từ browser.

## 13. Concurrency, timeout, retry và idempotency

### 13.1. Các tham số SAE Job

Theo hướng dẫn **Manage Job Templates** cập nhật 25/08/2026:

| Tham số | Nghĩa | Chú ý |
| --- | --- | --- |
| Concurrency **Allow** | Cho phép những lần chạy chồng lấn | Các lần phải độc lập hoặc có idempotency |
| Concurrency **Forbid** | Không tạo job mới khi job trước chưa hoàn thành | Có thể bỏ kỳ chạy; cần alert và backfill |
| Concurrency **Replace** | Lần mới thay lần đang chạy | Chỉ an toàn nếu job cũ có thể hủy/rollback |
| **Timeout period** | Thời gian tối đa của mỗi job | Theo tài liệu 0–604800 giây; mặc định 3600 |
| **Number of retries** | Số lần thử lại khi thất bại | Theo tài liệu 0–10; mặc định 3 |
| **Concurrent instances** | Số instances thực thi song song | Tăng tải RDS/OSS theo số workers |
| **Task sharding** | Chia dữ liệu thành shards | Mỗi shard cần key/offset ổn định |

Những giới hạn là từ workflow được tài liệu mô tả, không phải bảo đảm mọi account/edition và future release giữ nguyên.

### 13.2. Vì sao retry gây ghi trùng?

~~~text
14:00:00  Job A ghi report.csv lên OSS thành công.
14:00:04  Kết nối RDS lỗi trước khi ghi status COMPLETED.
14:00:10  SAE ghi Job A Failed và retry theo policy.
14:00:20  Retry ghi report.csv lần thứ hai, gửi email lần thứ hai.
~~~

Retry nâng khả năng thành công, nhưng **không đem lại exactly-once side effects**. Hệ thống cần logical `runKey`, unique constraint và cơ chế publish/commit có thể lặp lại an toàn.

### 13.3. Mô hình xử lý idempotent

~~~mermaid
flowchart TD
    START["Job được tạo hoặc retry"] --> KEY["runKey = reportDate + tenant"]
    KEY --> LOCK{"Atomic claim<br/>unique key trong RDS"}
    LOCK -->|"COMPLETED"| EXIT["Skip, exit 0"]
    LOCK -->|"RUNNING và lease còn"| WAIT["Skip/retry theo policy"]
    LOCK -->|"Được phép claim"| CALC["Tính dữ liệu"]
    CALC --> TEMP["Ghi OSS object tạm"]
    TEMP --> VERIFY["Kiểm checksum/size"]
    VERIFY --> COMMIT["Ghi trạng thái/công bố output"]
    COMMIT --> DONE["Job success"]
~~~

Đây là mô hình khái niệm. **RDS transaction không tự bao trùm thao tác OSS PutObject**; cần quy trình outbox/reconciliation hoặc publish atomically theo năng lực sản phẩm để xử lý sự cố giữa DB commit và object publish.

### 13.4. Bảng RDS tối thiểu

~~~sql
-- Schema minh họa; tạo trên RDS test sau khi review.
CREATE TABLE report_job_run (
    run_key VARCHAR(150) NOT NULL PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    output_object_key VARCHAR(512),
    attempt_count INT NOT NULL DEFAULT 0,
    started_at TIMESTAMP NULL,
    completed_at TIMESTAMP NULL
);
~~~

Một unique key cho logical run giúp chống hai workers cùng claim. Nhưng production còn cần **lease hết hạn, optimistic locking, timeout, transaction isolation, stale RUNNING cleanup và thứ tự commit/publish**. Chỉ thực hiện `SELECT` rồi `INSERT` mà không atomic claim là có race condition.

### 13.5. Chọn loại Job theo đặc tính công việc

- Gửi thông báo có hiệu ứng ngoài hệ thống: cần outbox và dedup.
- Tạo báo cáo có thể tính lại: dùng runKey, object key tạm và hash.
- Import dữ liệu hàng nghìn dòng: checkpoint theo batch, tránh restart từ đầu.
- Task dễ bị preempt: BestEffort có thể phù hợp nếu bảo đảm retry.
- Task deadline khắt khe: Default và resource headroom có thể phù hợp hơn.

**Không chọn Replace** cho job đang có transaction dở dang trừ khi đã kiểm chứng shutdown/compensation.

## 14. Tách HTTP API và batch Job thành kiến trúc event-driven

### 14.1. Từ yêu cầu người dùng đến kết quả bất đồng bộ

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as SAE Spring Boot API
    participant R as RDS
    participant E as EventBridge / Job Trigger
    participant J as SAE Java Job
    participant O as OSS
    U->>A: POST /api/reports
    A->>A: Authn/Authz + quota
    A->>R: Insert request PENDING + runKey
    A->>E: Trigger Job / dispatch outbox
    A-->>U: 202 Accepted + reportId
    E->>J: New execution
    J->>R: Claim runKey idempotently
    J->>O: Generate and verify output
    J->>R: Mark COMPLETED
    U->>A: GET /api/reports/{reportId}
    A-->>U: Status + permitted download URL
~~~

Bài toán cần phân biệt **Job được kích hoạt** với **báo cáo nghiệp vụ đã sẵn sàng**. Không trả HTTP 200 kèm file chưa có. Nếu commit PENDING thành công nhưng gọi EventBridge thất bại, cần **outbox/retry dispatcher** để tránh request bị bỏ quên.

### 14.2. Bảo vệ trigger và dữ liệu

- Backend API phải xác thực và phân quyền user/tenant/course.
- Giới hạn report per user/day và tài nguyên tối đa.
- Server tự cấp reportId và object key; client không được tự chọn arbitrary bucket.
- Chỉ backend được gọi SAE trigger/ExecJob qua đường an toàn.
- Không gửi public Job trigger URL, AccessKey hoặc Security Token cho browser.
- Output OSS private; chỉ cấp signed GET URL sau khi backend kiểm tra quyền.
- Có TTL/lifecycle cho output tạm và expired reports.
- Đối với batch event rate cao, cân nhắc MNS/RocketMQ để gom/điều tiết event thay vì tạo job cho từng request đơn lẻ.

## 15. Logs, metrics, tracing và Job records

### 15.1. Application logging

SAE cung cấp real-time log và khả năng thu thập về **Simple Log Service (SLS)** hoặc Kafka theo cấu hình. **ARMS** phục vụ application monitoring/tracing, với mức basic/advanced phụ thuộc edition.

Cho Spring Boot API, giám sát:

- Request rate/QPS và HTTP 5xx.
- Latency p50/p95/p99, slow APIs và tracing.
- JVM heap/RSS, GC pause, thread pool saturation.
- Healthy instance count và autoscaling events.
- RDS connections, query latency, OSS failures.
- Deployment version và change records.

### 15.2. Job logging

Tài liệu SAE Jobs **Log management** cập nhật 01/04/2026 nêu **real-time logs giới hạn 500 entries gần nhất**. Muốn tìm keyword, aggregate và giữ lịch sử lâu dài, cần bật **SLS persistent log collection**.

Ví dụ log có cấu trúc (giá trị giả):

~~~json
{
  "timestamp": "2026-11-29T02:00:00Z",
  "service": "daily-report-job",
  "runKey": "daily-report:2026-11-29",
  "attempt": 2,
  "status": "COMPLETED",
  "durationMs": 185000,
  "recordsProcessed": 42000,
  "outputBucket": "learning-reports-private"
}
~~~

Không log database password, raw JWT, RAM AccessKey, STS SecurityToken, signed URL hoặc dữ liệu cá nhân. Với job lỗi, log `runKey`, `jobExecutionId` và error category đủ để truy vết.

### 15.3. Alert theo mục tiêu nghiệp vụ

| Metric | Ý nghĩa |
| --- | --- |
| Last successful run age | Phát hiện schedule bỏ lỡ, dù không có job báo Failed |
| Failed runs / retry count | Lỗi hệ thống lặp lại |
| Skipped runs vì Forbid | Công việc không được bắt đầu |
| Duration p95/p99 | Chọn timeout và biết batch chậm |
| Completed-but-empty output | Bắt lỗi business khi exit 0 nhưng không có report |
| Duplicate runKey attempts | Phát hiện retries/overlap |
| RDS lock waits / connections | Phát hiện tài nguyên downstream bị tranh |
| OSS output checksum/size | Chứng minh output đã được ghi đầy đủ |
| Cost per successful job | Tối ưu chi phí theo kết quả hữu ích |

**Kết luận quan sát:** SAE Job Records cho biết trạng thái runtime, **không tự chứng minh nghiệp vụ báo cáo đúng**. Phải so sánh recordsProcessed, data checksum và trạng thái RDS/OSS.

## 16. Tính chi phí SAE Applications và Jobs

### 16.1. Mô hình Cost Units

Theo trang **SAE Billing** cập nhật **27/05/2026**, SAE đo:

- `vCPU-seconds` = số cores của instances × thời gian chạy.
- `GB-seconds` = memory spec × thời gian chạy.
- `GiB-seconds` của temporary disk vượt mức miễn phí theo gói/phiên bản.
- Quy đổi raw usage thành **CU (Cost Units)** theo hệ số của edition, instance/server type, và phương thức billing.
- Phí pay-as-you-go = CU × đơn giá CU theo region; resource plan có thể được trừ theo cơ chế riêng.

Tài liệu có đề cập **20 GiB temporary disk miễn phí mặc định mỗi application instance**, phần vượt có thể tính phí. **Temporary storage không phải persistent storage**; mọi file quan trọng cần lưu OSS/NAS/RDS.

### 16.2. Bài toán Application 30 phút

Giả định **Standard Edition, default server**, 2 instances mỗi instance 2 vCPU và 4 GB memory chạy 30 phút. Lấy **hệ số ví dụ trong bảng billing hiện hành**: vCPU 1 CU/(vCPU-s), memory 0,25 CU/(GB-s).

~~~text
Duration = 30 × 60 = 1.800 seconds

vCPU usage = 2 instances × 2 vCPU × 1.800 = 7.200 vCPU-s
Memory usage = 2 instances × 4 GB × 1.800 = 14.400 GB-s

vCPU CU = 7.200 × 1 = 7.200 CU
Memory CU = 14.400 × 0,25 = 3.600 CU

Illustrative total SAE resource usage = 10.800 CU
~~~

Chưa tính LB, SLS, RDS, OSS, NAT, ARMS/MSE, discount hoặc disk vượt mức. **Không tự đưa giá USD** khi chưa có region, edition, commercial offer và resource plan.

### 16.3. Bài toán Job ngắn

Giả sử 1 Job dùng 1 vCPU, 2 GB, thời gian 5 phút/lần và chạy 24 lần/ngày:

~~~text
Daily runtime = 24 × 5 × 60 = 7.200 seconds

CPU raw usage = 1 vCPU × 7.200 = 7.200 vCPU-seconds
Memory raw usage = 2 GB × 7.200 = 14.400 GB-seconds

Job CU = raw usage × job-specific conversion coefficients.
~~~

Không tự áp hệ số Standard **Application** cho **Jobs** nếu billing plan có hệ số riêng. Cần kiểm tra bảng SaaS version/Job task và loại instance thực tế.

### 16.4. Idle Mode và BestEffort

**Idle Mode** cho application theo tài liệu **17/07/2026** là **invite-only preview**, có điều kiện kích hoạt và chỉ hỗ trợ Standard/Professional theo mô tả lúc đó. Nó **giảm hệ số CU ở thời gian idle đạt điều kiện**, không đồng nghĩa miễn phí hay tự tắt toàn bộ instances.

**BestEffort** Jobs có thể giảm chi phí nhưng có preemption/biến động; chi phí rẻ không bù được kết quả sai do retry/duplicate nếu code không idempotent.

### 16.5. Các khoản cần dự toán thêm

| Hạng mục | Nguồn phát sinh |
| --- | --- |
| Load balancer/gateway | CLB/NLB/ALB, listener, TLS, data processing |
| VPC egress | NAT, EIP, network data transfer |
| RDS/Tair | DB/cache compute, storage, backup |
| OSS | Object storage, requests, cross-region/Internet traffic |
| MSE | Registry/governance theo edition |
| SLS/ARMS | Logs/traces, indexes, retention |
| ACR | Image storage, registry features |
| Batch retries | Mỗi lần chạy lại tiêu thụ compute và API calls |
| Long-lived service | Instances tồn tại khi traffic thấp |
| DR/test | Môi trường staging, rollback, restore drills |

Đặt budget alerts, job duration limits, cleanup lịch/test templates và theo dõi **cost per useful report/request**, không chỉ tổng số CU.

## 17. Release, high availability và rollback

### 17.1. Web Application: zero/minimal downtime không tự xuất hiện

Đối với API Spring Boot luôn có traffic:

1. Duy trì số **healthy instances tối thiểu** phù hợp SLO; 2 instances là điểm xuất phát cho lab HA, không phải đảm bảo không gián đoạn mọi sự cố.
2. Chọn vSwitches/zone tương thích và cân đối workload qua nhiều vùng khả dụng nếu sản phẩm hỗ trợ.
3. Đặt startup/readiness/liveness đúng mốc JVM/DB dependency.
4. Tạo release immutable version; dùng **phased/canary release** và rollback theo feature/edition.
5. Theo dõi HTTP 5xx, p95/p99, DB connections, CPU/RSS/GC sau deployment.
6. Kiểm tra connection draining/graceful shutdown trước khi scale-in hoặc stop.
7. Cần một cửa sổ bảo trì/approval khi phải disable autoscaling policy để đổi application theo cảnh báo của SAE.

### 17.2. Job Template: rollout không rollback side effects

Khi sửa một Job Template, lần chạy mới có thể dùng image/script/config khác. Nhưng:

- Report đã ghi lên OSS **không tự quay lại version trước**.
- DB migrations hay aggregation đã commit không tự được hoàn tác.
- Retry của job phiên bản cũ có thể chạy sau khi đã deploy job phiên bản mới nếu workflow cho phép.
- Idempotency key cần có cả **version/schema** hoặc strategy tương thích khi thay thuật toán.

Khi thay job xử lý dữ liệu quan trọng, có thể dùng **template mới**, chạy song song trên dữ liệu test, so sánh output, ngừng trigger cũ và chuyển lịch sau khi phê duyệt. Có kế hoạch backfill khi các lần chạy đã bị bỏ.

### 17.3. Database schema và object format

Rollback ứng dụng Spring Boot từ `v2` về `v1` có thể không hoạt động nếu database mới đã thêm ràng buộc hoặc xóa cột mà v1 dùng. Vì vậy:

- Dùng **expand/contract migrations** với giai đoạn tương thích ngược.
- Không chạy schema migration phá hủy từ mọi SAE instance khi scale-out.
- Version hóa event schema và format report.
- Có backup/PITR cho RDS, versioning/backup cho OSS.
- Kiểm thử restore/rollback với bản build cũ trên staging.

## 18. Bài thực hành A: Spring Boot API chạy trên SAE

### 18.1. Phạm vi an toàn

Bài thực hành dùng **SAE namespace test** và app không chứa dữ liệu học viên thật. Không thực hiện stress test hay thao tác delete trên tài nguyên production.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Application | learning-api-lab |
| Region/namespace | Region có SAE, namespace learning-lab |
| Java | JDK 17 / Spring Boot 3 |
| Deployment | Executable JAR hoặc image trên ACR |
| Runtime | 1 vCPU, 2 GiB / instance |
| Instances | 2 ban đầu, thử scale lên 4 |
| HTTP port | 8080 |
| Readiness | /actuator/health/readiness |
| Liveness | /actuator/health/liveness |
| Ingress | Private hoặc public LB có TLS/auth theo phạm vi bài lab |
| Metrics | SAE basic monitoring, SLS/ARMS khi có |

### 18.2. Bước A1 — Build và chạy local

1. Tạo Spring Boot project với `spring-boot-starter-web` và `spring-boot-starter-actuator`.
2. Dùng Java controller ở mục 5.1 và YAML ở mục 5.2.
3. Build JAR từ project thật.
4. Chạy `java -jar` local với profile test.
5. Kiểm tra HTTP health và endpoint nghiệp vụ.
6. Đo thời gian start, peak memory và response time.

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/api/ping

curl --fail --silent --show-error \
  http://localhost:8080/actuator/health/readiness
~~~

### 18.3. Bước A2 — Tạo ứng dụng

Trong SAE Console:

1. Kích hoạt SAE, chọn region/namespace test, VPC, vSwitch và Security Group được duyệt.
2. Tạo ứng dụng `learning-api-lab`, chọn JAR Standard Java Runtime hoặc image của chính nhóm.
3. Cấu hình 1 vCPU/2 GiB, 2 instances và port 8080.
4. Đặt env variables không chứa secrets thật.
5. Bật startup/readiness/liveness checks.
6. Cấu hình internal/public CLB hoặc ALB route nếu thật sự cần truy cập từ client test.
7. Deploy và xem Change Records, phiên bản artifact và health.
8. Thử `/api/ping` qua endpoint được phép, lưu latency/status.

Nếu image/JAR placeholder không tồn tại, lỗi ImagePull/Startup là lỗi artifact, không phải chứng cứ SAE không hỗ trợ Java.

### 18.4. Bước A3 — Kiểm thử autoscaling

1. Đo baseline 2 instances ở tải nhẹ.
2. Tạo một metric-based hoặc scheduled policy **trong môi trường lab**.
3. Tăng tải có giới hạn RPS và concurrency, quan sát CPU, QPS, p95/p99, 5xx.
4. Kiểm tra số instances/healthy count và thời gian ready sau scale-out.
5. Đối chiếu RDS connections nếu có DB test.
6. Đợi tải giảm; xác nhận scale-in không làm gián đoạn request đang chạy.
7. Trước thay đổi manual lifecycle, disable policy theo hướng dẫn rồi thao tác.
8. Xem CU usage và billing của lab.

Không dùng công cụ tạo tải không giới hạn hoặc gửi lưu lượng vào hệ thống người khác.

### 18.5. Bước A4 — Xác minh sự ổn định

Kết quả cần có bằng chứng:

- Application health của mọi instances.
- HTTP `/api/ping` thành công trước/sau rollout.
- Logs không có credential, exception unexpected.
- Không có mất state/session vì một instance bị thay.
- Scale metrics, p95/p99, 5xx, healthy instance count.
- RDS/OSS quyền truy cập đúng nếu đã tích hợp.
- Chi phí và cleanup plan.

## 19. Bài thực hành B: SAE Job Java batch theo lịch và HTTP

### 19.1. Bước B1 — Build một Java Job có thời gian hữu hạn

Dùng `DailyReportJobApplication` ở mục 11. Tạo artifact riêng với entrypoint chạy `WebApplicationType.NONE`. Một dry-run thành công chỉ parse ngày và log kết quả; nó **chưa tạo báo cáo thật**.

~~~bash
# Ví dụ Linux shell sau khi JAR đã build.
REPORT_DATE=2026-11-29 \
  java -jar target/daily-report-job.jar

# Negative test: lỗi vì thiếu REPORT_DATE.
env -u REPORT_DATE java -jar target/daily-report-job.jar
~~~

Kiểm tra:

- Có log start/complete khi có ngày hợp lệ.
- Process kết thúc và trả exit code 0 khi thành công.
- Thiếu ngày hoặc sai định dạng cho exit nonzero.
- Không còn web listener hay background thread giữ job chạy mãi.

### 19.2. Bước B2 — Periodic template

Trong **SAE Job Templates**:

1. Tạo Job Template mới tên `learning-report-lab`.
2. Chọn image/JAR artifact riêng của batch.
3. Chọn CPU/memory nhỏ, instance type **Default** trước khi thử BestEffort.
4. Chọn **Periodic Task** và cron ở tần suất lab phù hợp.
5. Đặt **Concurrency = Forbid** cho tác vụ chỉ nên có một kỳ đang chạy.
6. Đặt timeout theo baseline; dry-run có thể thử 120 giây, retries = 1 như cấu hình lab **giả định**, không phải khuyến nghị production.
7. Cấp biến REPORT_DATE test; không hard-code như thế trong lịch production.
8. Bật SLS nếu muốn kiểm tra lịch sử lâu hơn 500 entries.
9. Đợi hai kỳ trigger, xem Job Records/exit code/log và số task chồng lấn.

### 19.3. Bước B3 — One-time template

Tạo một Job Template khác hoặc triển khai flow tương ứng:

- **One-time Job**, HTTPS POST, hạn chế nguồn trigger.
- Không chọn “No configuration” khi URL có thể bị lộ và chạy task có side effects.
- Lấy trigger URL từ Job Template Details.
- Gọi với JSON Envs theo schema chính thức, ví dụ REPORT_DATE hợp lệ.
- Kiểm tra Job Records, thời gian chạy và success/failure.
- Gửi lại cùng REPORT_DATE: bản dry-run sẽ chạy lại; phiên bản production phải dùng runKey + RDS unique constraint để ngăn output trùng.

### 19.4. Bước B4 — Những failure modes cần thử

| Kịch bản | Kỳ vọng / bằng chứng |
| --- | --- |
| Thiếu REPORT_DATE | Exit nonzero, Failed/Retry theo template |
| Sai ISO date | Validation error, không tạo output |
| RunKey trùng nhau | Business job bỏ qua hoặc reconcile an toàn |
| Hai trigger khi Forbid đang active | Không tạo lần mới theo concurrency semantics |
| Timeout thấp hơn thời gian job | Timeout/terminate và alert |
| BestEffort bị preempt | Có checkpoint/idempotency, không nhân đôi side effects |
| RDS timeout | Retry giới hạn, lock/reconcile nhất quán |
| OSS đã ghi nhưng DB commit lỗi | Output tạm/retry không công bố hai lần |
| Trigger public bị gọi nhiều lần | Rate limit/allowlist/authorization kiểm soát lạm dụng |
| SLS chưa bật | Chỉ có giới hạn real-time logs, không có lịch sử sâu |

Không mô phỏng lỗi bằng cách xóa RDS production hay vô hiệu hóa tài nguyên cloud thật.

### 19.5. Bước B5 — Báo cáo kết quả

~~~yaml
# Báo cáo mục tiêu, không phải SAE API schema.
exercise:
  environment: "learning-lab"
  app:
    name: "learning-api-lab"
    healthy: true
    minInstances: 2
  job:
    name: "learning-report-lab"
    taskTypes: ["Periodic", "One-time"]
    successExitCode: 0
    invalidInputRejected: true
    concurrencyPolicy: "Forbid"
    retriesReviewed: true
  evidence:
    jobRecordsCaptured: true
    logsReviewed: true
    noCredentialsExposed: true
    costChecked: true
  cleanup:
    approved: false
~~~

**Những trường true chỉ là ví dụ cách ghi báo cáo.** Chỉ đánh dấu PASS sau khi thực sự chạy lab và có evidence; chưa có kết quả đo không được ghi là đã kiểm thử xong.

## 20. Xử lý sự cố Applications và Jobs

### 20.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Xem gì trước? |
| --- | --- | --- |
| Java JAR không start | Sai Java version/JAR main class/start command | Change Records, startup logs, JDK |
| WAR trả 404 | Sai Tomcat context path | WAR packaging, Tomcat config, routing |
| Image không pull được | ACR credentials/digest/registry reachability | Image URL, pull policy, network |
| Deploy thành công nhưng 503 | Readiness fail, LB wrong port, app lỗi dependency | Probes, healthy instances, logs |
| JVM restart lặp lại | Startup check quá sớm hoặc OOM | Startup duration, RSS/GC, check thresholds |
| API gọi RDS bị timeout | VPC, Security Group, RDS whitelist | Private endpoint, TCP reachability |
| MySQL Access denied | DB username/password/privileges | Authentication và secret state |
| OSS AccessDenied | RAM/STS/bucket policy | Principal, Action, Resource, token validity |
| Scale-out không giúp latency | DB bottleneck, GC, timeout retry | ARMS traces, pool size, RDS metrics |
| Autoscaling không chạy | Policy disabled, activity đang chạy, quota | Policy status, scaling records |
| Job không kích hoạt | Cron/timezone/EventBridge chưa sẵn sàng | Template/permissions/Job Records |
| Job chạy mãi | Main mở Tomcat, thread không thoát | Job start command, WebApplicationType.NONE |
| Job Failed liên tục | Input sai, dependency timeout, code lỗi | Exit code, logs, retry count |
| Job chạy trùng | Retry/Allow policy, thiếu runKey | Job Records, RDS unique key, event IDs |
| Job thành công nhưng file không có | Code nuốt lỗi, wrong bucket/key, verify thiếu | OSS HEAD/checksum, business status |
| Logs không đủ | Chưa bật SLS, chỉ real-time 500 entries | Job SLS config, logstore |
| Chi phí tăng | Nhiều retries, idle instances, LB/NAT/SLS | Billing CU, Job duration, cleanup |

### 20.2. Runbook điều tra theo tầng

1. Ghi **region, namespace, application hoặc job template ID, version, runKey và timestamp**.
2. Đối chiếu deployment **Change Records** hoặc **Job Records**.
3. Kiểm tra artifact, startup command, runtime env, JDK, container image.
4. Với API, xác định startup/liveness/readiness và LB/gateway health.
5. Với Job, xác định exit code, timeout, retries, concurrency policy, missed schedule.
6. Kiểm tra đường mạng tới RDS/OSS, phân biệt TCP timeout với IAM/DB authentication.
7. Xem SLS/real-time logs, ARMS traces và metrics; lọc secrets/PII.
8. Đối chiếu DB/object output, idempotency state và logical run key.
9. Chọn thay đổi nhỏ có rollback: fix env/timeout/code/policy; kiểm tra staging rồi production.
10. Ghi nguyên nhân và cải tiến guardrail để ngăn lỗi lặp lại.

### 20.3. Các biện pháp dễ phản tác dụng

**Mở Security Group và RDS whitelist toàn Internet:** làm tăng rủi ro bảo mật, thường không giải quyết vấn đề credentials.

**Tăng vCPU và RAM vô hạn:** có thể tăng chi phí, vẫn không xử lý bottleneck RDS/OSS.

**Tắt readiness để “deploy nhanh”:** backend chưa đủ khả năng có thể nhận request và tạo 5xx.

**Tăng retry lên 10 khi job ghi dữ liệu trùng:** có thể nhân lỗi business và chi phí lên nhiều lần.

**Chọn Allow cho mọi Job:** có thể tạo concurrency spike, DB deadlocks và report trùng.

**Bật BestEffort cho việc không thể checkpoint:** làm tăng nguy cơ partial output do preemption.

**Đưa URL HTTP trigger SAE lên frontend:** biến một hành động client thành quyền khởi chạy compute không kiểm soát.

**Chỉ xem console Success:** không kiểm tra RDS/OSS output và data validity.

## 21. Bảo mật, tính sẵn sàng và quản trị production

### 21.1. Danh tính và quyền

| Principal | Quyền cần | Không nên có mặc định |
| --- | --- | --- |
| CI/CD deployer | Tạo/cập nhật SAE app trong namespace được duyệt | AdministratorAccess toàn cloud account |
| Job trigger backend | Trigger Job được phê duyệt, có audit | Quyền tạo Job bất kỳ cho browser |
| Application runtime | Read RDS / OSS prefix phù hợp | Quản trị RAM/KMS/OSS bucket tùy ý |
| Job runtime | Ghi báo cáo, cập nhật trạng thái đúng DB/OSS | Quyền xóa dữ liệu ngoài phạm vi job |
| Security operator | Quản lý role, secret lifecycle, audit | Không cần đọc toàn bộ business data |
| Auditor | Xem metadata/log/billing | Không sửa/xóa backups và secrets |

**Cloud IAM** khác **Spring Security**: RAM cấp quyền sử dụng dịch vụ Alibaba Cloud, còn API vẫn phải kiểm tra người dùng, khóa học, tenant, dữ liệu và hoạt động nghiệp vụ.

### 21.2. Mạng và dữ liệu

- Dùng VPC/private endpoint cho RDS và phù hợp cho OSS.
- Security Group ingress chỉ nhận traffic từ LB/nguồn được duyệt.
- Dùng TLS/HTTPS và xác thực token/service-to-service.
- Không dùng temporary container filesystem làm data store.
- Có backup RDS/PITR, OSS versioning/backup và DR plan riêng.
- Secrets có rotation, hạn chế quyền xem/lưu; tránh log ký tự nhạy cảm.
- Có quota và TTL cho output reports, job concurrency và trigger rate.
- Nếu app tải URL do người dùng nhập, phòng ngừa SSRF vào internal endpoints.
- Có kiểm toán thay đổi namespace, IAM roles, load balancer, scaling/job templates.

### 21.3. HA và chi phí

- Phân bổ các instances API qua nhiều vSwitch/zone khi hỗ trợ, nhưng vẫn phải kiểm tra LB/data layer.
- Giữ capacity nền cho latency-sensitive endpoints và kiểm tra cold start.
- Có metrics/alerts cho không đủ healthy instances, 5xx, p95/p99 và DB pool saturation.
- Với Jobs, theo dõi last successful job, skipped runs, retries và output checksum.
- Đặt resource limits, timeout và ngân sách.
- Cleanup unused applications, Job templates, public LBs và logs/objects quá hạn sau khi phê duyệt.

## 22. Những hiểu nhầm thường gặp

**“SAE là ACK nên dùng Helm trực tiếp được.”** Sai. SAE có giao diện điều phối ứng dụng riêng, không hỗ trợ Helm deployment trực tiếp theo tài liệu hiện hành.

**“Serverless là không có instance nào chạy khi API ít traffic.”** Không mặc định. Instance count và idle behavior phụ thuộc scaling/edition/feature.

**“Spring Boot `@Scheduled` trong một application có 8 replicas chỉ chạy một lần.”** Sai. Có thể chạy tám lần; cần scheduler/lock/Job riêng.

**“SAE Job tự biết đã xong khi in log Completed.”** Không. Process phải kết thúc đúng và trả exit status phù hợp.

**“Retries bảo đảm exactly-once.”** Sai. Side effects có thể lặp; cần idempotency.

**“Forbid queue mọi lần chạy bị bỏ để chạy tiếp.”** Không suy luận điều này; policy mô tả ngăn tạo run mới khi run cũ chưa hoàn thành.

**“Replace luôn an toàn vì job cũ sẽ bị dừng.”** Không khi job cũ có transaction đang xử lý hoặc chưa checkpoint.

**“JAR deploy là tự có HTTPS endpoint.”** Không; cần LB/gateway route/TLS và quyền mạng.

**“Pod/instance có IP riêng nên session lưu RAM sẽ luôn tồn tại.”** Không; autoscaling/redeploy thay process/IP.

**“Tăng số instances sẽ giải quyết mọi lỗi.”** Không nếu lỗi nằm ở RDS, OSS, memory leak hoặc logic code.

**“Temporary disk là persistent volume.”** Sai; phải lưu dữ liệu quan trọng ở OSS/NAS/RDS.

**“Real-time logs lưu vô hạn.”** Với SAE Job, giao diện real-time chỉ có giới hạn gần nhất; dùng SLS cho lịch sử.

**“Trigger URL khó đoán thì đủ bảo mật.”** Không; phải xác thực, giới hạn caller và giám sát lạm dụng.

**“SAE không cần backup vì là managed.”** Sai; dịch vụ dữ liệu có chiến lược backup riêng.

**“Idle mode luôn sẵn và không mất tiền.”** Không; tài liệu 2026 ghi invite-only và billing có điều kiện.

**“Ứng dụng trả HTTP 200 thì file report chắc chắn đã đúng.”** Không; phải xác minh object, metadata và tính nhất quán nghiệp vụ.

## 23. Checklist triển khai và câu hỏi ôn tập

### 23.1. Checklist

- [ ] Đã phân loại API liên tục và batch hữu hạn: SAE Application hay SAE Job.
- [ ] Chọn region/namespace/VPC/vSwitch/SG và account boundary phù hợp.
- [ ] Java runtime, JDK/JAR/WAR/image version đã được test, lưu artifact/digest.
- [ ] Không dùng Helm deployment trực tiếp khi SAE không hỗ trợ.
- [ ] Spring Boot API stateless, có startup/liveness/readiness và graceful shutdown.
- [ ] Memory/CPU dựa trên RSS/GC/load test, không chỉ heap.
- [ ] Ingress có LB/gateway, TLS, auth và health đúng đường dẫn.
- [ ] Không dùng instance IP thay service endpoint ổn định.
- [ ] RAM/STS/Secrets theo quyền tối thiểu và chính sách rotation.
- [ ] RDS/OSS đường private/TLS phù hợp, quota và whitelist được kiểm tra.
- [ ] Autoscaling policy đúng loại và không xung đột với manual lifecycle.
- [ ] Scale-out không làm connection pool của RDS quá tải.
- [ ] Java Job kết thúc với exit code 0 khi thành công, nonzero khi lỗi.
- [ ] Job Template có schedule/trigger, timezone, timeout, retries, concurrency.
- [ ] HTTP Job trigger bị giới hạn và API backend kiểm tra authz/rate limit.
- [ ] Có idempotency key/unique constraint/lock và outbox/reconciliation.
- [ ] Job chạy lại/missed schedule có kế hoạch backfill không trùng dữ liệu.
- [ ] Có SLS/ARMS khi cần, logs không chứa secrets/PII.
- [ ] Theo dõi last successful job, outputs và job cost, không chỉ exit status.
- [ ] Có RDS backup/PITR và OSS versioning/backup.
- [ ] Có CI/CD approval, canary/rollback, schema compatibility.
- [ ] Đã tính CU theo edition/job và LB/NAT/RDS/OSS/SLS/ARMS costs.
- [ ] Dọn lab theo phê duyệt, không xóa dữ liệu production.
- [ ] Đã lưu runbook xử lý startup failure, AccessDenied, job timeout và retries.

### 23.2. Câu hỏi tự đánh giá

1. SAE khác ACK ở mức quản lý Kubernetes thế nào?
2. Khi nào dùng JAR, WAR hoặc image cho Java?
3. Vì sao cần chọn namespace/region trước khi deploy?
4. Vì sao không dùng private IP của SAE instance làm endpoint cố định?
5. Readiness khác liveness và startup probe ở mục tiêu gì?
6. Tại sao JVM có thể OOM dù heap thấp hơn memory limit?
7. Autoscaling scheduled, metric và hybrid khác nhau ra sao?
8. Tại sao tăng instances có thể khiến RDS bị quá tải?
9. Spring Boot `@Scheduled` ở nhiều replicas có nguy cơ gì?
10. SAE Job Template khác SAE Application ở vòng đời nào?
11. Vì sao Java batch không nên mở HTTP server và phải exit?
12. Ý nghĩa của Allow, Forbid, Replace trong Jobs?
13. Khi nào BestEffort instance phù hợp?
14. Tại sao cần logical runKey cố định khi retry qua nửa đêm?
15. Vì sao retry không bảo đảm exactly-once?
16. RDS unique key và OSS temporary output giúp chống trùng thế nào?
17. HTTP trigger public cần những lớp kiểm soát nào?
18. SAE CU đo những resource units nào?
19. Vì sao temporary storage không đủ cho báo cáo quan trọng?
20. Khi nào nên chọn Function Compute, ACK CronJob hoặc queue worker?
21. Job Record Success nhưng report thiếu cần xem dữ liệu gì?
22. Rollback Java image có tự hoàn tác DB migrations không?
23. Những metric nào chứng minh SLO đạt thay vì chỉ số instances tăng?

**Gợi ý trả lời:** (1) SAE quản lý App/Jobs, ACK cho quản trị tài nguyên Kubernetes. (2) JAR cho Spring Boot chuẩn, WAR/Tomcat cho servlet, image khi cần runtime riêng. (3) Namespace gắn application và không đổi trực tiếp; region quyết định mạng. (4) IP thay khi instance restart/deploy/scale. (5) Startup kiểm tra boot, liveness quyết định restart, readiness quyết định nhận request. (6) Native memory/threads/metaspace không nằm hết trong heap. (7) Lịch, metric hoặc kết hợp. (8) Connection pools và downstream quotas tăng theo instances. (9) Có thể chạy nhiều bản cùng lúc. (10) Job hữu hạn, App liên tục. (11) Process cần dừng và trả exit status. (12) Cho overlap, cấm overlap, thay run cũ. (13) Task chịu preemption và có retry/checkpoint. (14) Không xử lý nhầm kỳ dữ liệu. (15) Retry lặp side effects. (16) Atomic claim/output verify. (17) Auth, TLS, IP/source policy, rate limit, audit. (18) vCPU-seconds, GB-seconds, disk excess usage. (19) Dữ liệu mất khi instance thay. (20) Theo duration, event rate, latency và Kubernetes needs. (21) Business metrics, RDS state, OSS object/checksum. (22) Không. (23) Latency/error rate, healthy instances, job success age, cost per output.

## 24. Tài liệu Alibaba Cloud và Spring Boot tham khảo

Tài liệu SaaS/SAE thay đổi theo edition, region, account entitlement và preview. Các nguồn chính thức đã được đối chiếu theo các cập nhật năm **2026**:

- [SAE: What is Serverless App Engine?](https://www.alibabacloud.com/help/en/sae/product-overview/what-is-serverless-app-engine) — mô hình PaaS, Java và application lifecycle.
- [SAE: Application hosting overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — cách triển khai Java và runtime.
- [SAE: Deploy a Java application](https://www.alibabacloud.com/help/en/sae/deploy-java-applications-by-using-a-jar-package) — JAR/WAR, editions, runtime, namespaces; cập nhật 28/09/2026.
- [SAE: Deploy applications](https://www.alibabacloud.com/help/en/sae/sae-application-deployment/) — JAR/Image, khác biệt với Helm; cập nhật 12/08/2026.
- [SAE: Creating code packages](https://www.alibabacloud.com/help/en/sae/create-sae-compatible-packages) — đóng gói JAR/WAR.
- [SAE: Example of image creation](https://www.alibabacloud.com/help/en/sae/create-sae-compatible-docker-images) — Dockerfile và image workflow.
- [SAE: Manage applications using saectl](https://www.alibabacloud.com/help/en/sae/use-saectl-tool-to-configure-an-application) — CLI và SAE YAML schema.
- [SAE: Configure health checks](https://www.alibabacloud.com/help/en/sae/set-health-check-2-0) — startup/liveness/readiness; cập nhật 21/06/2026.
- [SAE: Configure auto scaling policies](https://www.alibabacloud.com/help/en/sae/configure-auto-scaling-new) — scheduled/metric/hybrid, stabilization, giới hạn; cập nhật 20/06/2026.
- [SAE: Prerequisites](https://www.alibabacloud.com/help/en/sae/sae-2-preparations) — RAM, VPC và namespaces.
- [SAE: Change Security Group and vSwitch](https://www.alibabacloud.com/help/en/sae/change-the-security-group-and-vswitch-of-an-application-2-0) — multi-vSwitch.
- [SAE: Bind CLB for public/private access](https://www.alibabacloud.com/help/en/sae/sae-2-bind-clb-for-application) — địa chỉ truy cập và IP lifecycle.
- [SAE: ALB application routes](https://www.alibabacloud.com/help/en/sae/set-routing-rules-for-an-application-alb/) — ingress/gateway.
- [SAE: Run scheduled or manually triggered jobs](https://www.alibabacloud.com/help/en/sae/quick-start-with-job-tasks) — periodic/one-time tutorial; cập nhật 17/07/2026.
- [SAE: Manage job templates](https://www.alibabacloud.com/help/en/sae/job-template-management-2-0) — EventBridge, concurrency, retries, timeout, task sharding; cập nhật 25/08/2026.
- [SAE: Log management for Jobs](https://www.alibabacloud.com/help/en/sae/log-management-2-0) — real-time logs và SLS persistent logs.
- [SAE: Billing](https://www.alibabacloud.com/help/en/sae/product-overview/billing-new) — CU, vCPU-seconds, GB-seconds, resource plans; cập nhật 27/05/2026.
- [SAE: Idle Mode](https://www.alibabacloud.com/help/en/sae/idle-mode-new) — invite-only preview và idle CU.
- [SAE: Network-related concepts](https://www.alibabacloud.com/help/en/sae/sae-network-related-concepts-and-capabilities/) — RDS, Redis, VPC/SG/whitelist.
- [SAE: Configure SLS log collection](https://www.alibabacloud.com/help/en/sae/set-log-collection-to-sls-2-0) — logs và monitoring.
- [Spring Boot: Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — health probes, readiness/liveness và cấu hình.

**Kết luận:** **Serverless App Engine cho ứng dụng và tác vụ Java** là bài toán chọn đúng lifecycle, không chỉ chuyển nơi chạy `java -jar`. **SAE Application** phù hợp API/microservices Java chạy liên tục; **SAE Jobs** phù hợp batch hữu hạn có cron hoặc event trigger. Cả hai vẫn phải được thiết kế với VPC/RAM, secret an toàn, JVM resource sizing, health/exit status đúng, idempotency khi retry, dữ liệu bền vững ở RDS/OSS/NAS, giám sát SLS/ARMS và kiểm soát chi phí CU. Nhờ vậy nền tảng học tập có thể mở rộng mà không hy sinh tính đúng đắn, bảo mật và khả năng phục hồi trên Alibaba Cloud.
