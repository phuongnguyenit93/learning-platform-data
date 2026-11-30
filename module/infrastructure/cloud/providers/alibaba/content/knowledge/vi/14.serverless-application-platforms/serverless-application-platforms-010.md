# Triển khai JAR hoặc container lên SAE và cấu hình co giãn trên Alibaba Cloud

> **Chương:** Serverless và nền tảng ứng dụng  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Triển khai và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, từ VPC, ECS, RDS, OSS tới nền tảng container và serverless. Bài học trình bày hai đường đưa ứng dụng lên **Serverless App Engine (SAE)**: **executable JAR** và **container image**, sau đó cấu hình instance, mạng, health check, autoscaling, giám sát, bảo mật và chi phí.

## 1. Vấn đề: triển khai dễ nhưng vận hành an toàn mới khó

Giả sử nhóm có ứng dụng `order-service` Spring Boot. Ở máy phát triển, lệnh sau khởi động thành công:

```bash
java -jar target/order-service.jar
```

Ứng dụng cung cấp REST API, lưu đơn hàng ở Alibaba Cloud RDS và đẩy chứng từ lên OSS. Mỗi ngày có vài nghìn lượt truy cập, nhưng trong chiến dịch bán hàng lưu lượng có thể tăng gấp nhiều lần. Nếu tự chạy ứng dụng trên ECS, nhóm phải quản lý hệ điều hành, cài Java, duy trì process, cấu hình load balancer, thay instance lỗi và thiết kế Auto Scaling.

**SAE** là một lựa chọn nền tảng quản lý ứng dụng nhằm giảm một phần công việc hạ tầng. Tuy nhiên, SAE không tự giải quyết các câu hỏi quan trọng:

- JAR và Java runtime có tương thích không?
- Image có chạy được bằng user không đặc quyền và đúng CPU architecture không?
- Application port và health probes có đúng với đường routing không?
- Instance mới có lấy được cấu hình, temporary credentials và kết nối RDS/OSS không?
- Scale-out mất bao lâu từ lúc metric tăng tới lúc instance mới thật sự nhận request?
- Scale-in có cắt request HTTP, WebSocket, upload hoặc message đang xử lý không?
- Có đủ kết nối RDS và hạn mức OSS khi tăng gấp mười số instances không?
- Có rollback release và theo dõi tổng chi phí không?

**Mục tiêu:** người học triển khai được một ứng dụng Spring Boot theo cả hai phương án JAR/image, giải thích lựa chọn kỹ thuật và thiết kế autoscaling dựa trên bằng chứng tải, độ trễ, tình trạng downstream và ngân sách.

**Lưu ý phiên bản:** tính năng SAE, kiểu ứng dụng, Java runtimes, autoscaling rules, min/max replicas, lifecycle/drain, ingress, giá và tên mục Console/API phụ thuộc **SAE edition, Region, phiên bản và cấu hình**. Bài này diễn giải mô hình thực hành, không coi các ví dụ cấu hình khái niệm là manifest có thể apply nguyên văn lên mọi SAE. Trước production phải đối chiếu tài liệu chính thức của phiên bản đang sử dụng.

## 2. Vị trí của SAE giữa các lựa chọn compute Alibaba Cloud

| Nền tảng | Đơn vị vận hành | Phần nhóm ứng dụng tự quản | Khi nào phù hợp |
| --- | --- | --- | --- |
| **ECS** | Virtual machine | OS, Java process, disk, patching, deployment và scaling | Cần tùy biến máy chủ sâu, phần mềm legacy |
| **SAE** | Application và managed instances | Artifact, config, ứng dụng, kết nối, autoscaling policy, SLO | Spring Boot/web app muốn giảm quản lý node |
| **ACK** | Kubernetes cluster/Pod | Workloads, cluster policy, node pools và K8s resources tùy loại cụm | Nhiều microservices cần native K8s API/operators |
| **Function Compute** | Function/invocation | Handler, event contract, retry và state | Công việc theo sự kiện, thời lượng phù hợp giới hạn dịch vụ |

Một JAR chạy trên SAE **không phải Function Compute**. JVM trên SAE vẫn cần thời gian khởi động, memory, thread pool, connection pool và có thể được thay thế khi scaling/release.

**Không đồng nhất SAE với ACK:** dù nền tảng có thể dùng công nghệ điều phối container bên dưới, ứng dụng SAE không mặc nhiên cho phép người vận hành chạy `kubectl apply -f deployment.yaml`. Hãy dùng Console/OpenAPI/IaC hay pipeline chính thức được SAE hỗ trợ.

### 2.1. Khi nào không nên chọn SAE?

Cần đánh giá ECS/ACK/FC nếu workload đòi hỏi kernel module, privileged container, storage/network plugin tùy biến, các Kubernetes operators/CRDs, mô hình invocation đặc biệt hoặc yêu cầu SLA/tài nguyên mà SAE edition hiện có không hỗ trợ.

Không chọn chỉ vì chữ *serverless* được hiểu là “không phát sinh phí khi idle”. Việc có scale-to-zero hay không, mức replica tối thiểu và cách tính phí cần kiểm chứng theo sản phẩm.

## 3. Kiến trúc tham chiếu: Spring Boot + SAE + RDS + OSS

```mermaid
flowchart TB
    User["Mobile / browser"] --> Domain["Domain + HTTPS"]
    Domain --> Gateway["SAE application access\nALB/LB nếu được hỗ trợ"]
    Gateway --> SAE["SAE order-service\nN managed instances"]
    SAE --> RDS[("RDS MySQL\norder metadata")]
    SAE --> OSS["OSS private bucket\ninvoice documents"]
    SAE --> Queue["Message broker nếu có worker"]
    SAE -. "Application logs" .-> SLS["Simple Log Service"]
    SAE -. "Metrics/traces" .-> Obs["CloudMonitor / ARMS"]
    CI["CI/CD"] --> Artifact["Executable JAR\nhoặc image trên ACR"]
    Artifact --> SAE
    Secrets["Secret/config identity"] --> SAE
```

Nguyên tắc:

1. **State nghiệp vụ bền vững** ở RDS, OSS hoặc kho quản lý phù hợp; không chỉ trong memory/local disk của một instance.
2. Application có thể có **nhiều replicas** cùng lúc và bị terminate/recreate.
3. Frontend chỉ chuyển traffic vào instance đủ điều kiện nhận request theo health/routing.
4. Mỗi instance có **credential tối thiểu**, không nhúng AccessKey gốc.
5. Autoscaling phải có giới hạn để bảo vệ RDS, broker, OSS và ngân sách.
6. Release được định danh bằng artifact checksum/image digest và có đường rollback.
7. Có logs, metrics, traces, alerts và phân tích chi phí.

Sơ đồ chỉ thể hiện các thành phần có thể kết hợp; **không khẳng định SAE tự tạo ALB hoặc tích hợp một cơ chế identity cụ thể trong mọi edition**.

## 4. Hai cách đóng gói: executable JAR và container image

```mermaid
flowchart LR
    Source["Spring Boot source"] --> CI["Build + test"]
    CI --> JAR["Executable JAR"]
    CI --> IMG["Docker image"]
    JAR --> DeployJ["SAE Java/JAR deployment"]
    IMG --> ACR["Alibaba Cloud ACR"]
    ACR --> DeployI["SAE image deployment"]
    DeployJ --> App["SAE application"]
    DeployI --> App
```

| Tiêu chí | Triển khai JAR | Triển khai image |
| --- | --- | --- |
| Artifact | JAR có checksum, build ID | Image có tag và digest |
| Java runtime | Chọn runtime SAE hỗ trợ | Đóng gói JRE/JDK trong image |
| Native dependency | Phụ thuộc môi trường runtime | Có thể đóng gói package cần thiết |
| Build pipeline | Build/test → cung cấp JAR → deploy | Build/test → build/scan image → push ACR → deploy |
| Security patch | Theo dõi Java runtime và ứng dụng | Phải rebuild base image/JRE và app |
| Reproducibility | Chốt JAR + runtime config | Chốt image digest + runtime config |
| Startup latency | Khởi động JVM/Spring | Image pull + JVM/Spring startup |
| Quản trị | Ít bước image hơn | Quản lý Dockerfile, registry và supply chain |

**Lựa chọn thực dụng:** JAR phù hợp cho ứng dụng Java thuần muốn deployment đơn giản. Image phù hợp khi cần runtime khác mặc định, native library hoặc đồng nhất build giữa nhiều môi trường. Không kết luận cách nào “luôn nhanh hơn/rẻ hơn”; phải đo trên SAE edition và Region thực tế.

## 5. Preflight: những điều cần xác nhận trước khi deploy

| Nhóm | Điều cần kiểm tra |
| --- | --- |
| Account/Region | Account, project, Region, môi trường và owner |
| SAE edition | Hỗ trợ JAR/image, kiểu autoscaling, quota, traffic access |
| Java | Build JDK, bytecode target, runtime JDK, architecture |
| Application | Port, startup command, actuator, graceful shutdown |
| Capacity | CPU/memory per instance, replica min/max, hạn mức |
| Network | VPC/vSwitch/Zone, route, security rules, DNS |
| RDS | Private endpoint, port, allowlist, TLS, pool size |
| OSS | Bucket/Region, endpoint, RAM/STS, encryption và quyền |
| Access | Internal-only hay public HTTPS, load balancer/domain |
| CI/CD | Artifact immutable, tests, deploy role, rollback artifact |
| Observability | Log destination, metric names, SLO và alerts |
| Cost | Compute, ALB/NAT, RDS/OSS, registry và logs |

Chỉ dùng tài khoản/namespace/môi trường được cấp quyền; không thử scaling hoặc tải lớn trên production nếu chưa có kế hoạch.

### 5.1. Tách dev, staging và production

```text
online-shop/
  dev:
    application: order-service-dev
    database:   RDS test
    bucket:     OSS test private
  staging:
    application: order-service-stg
    database:   RDS staging
    bucket:     OSS staging private
  prod:
    application: order-service-prod
    database:   RDS production
    bucket:     OSS production private
```

Đây là tên minh họa, không phải cấu trúc account bắt buộc. Mỗi môi trường cần principal/config/secret riêng. Không đưa production database password hoặc OSS AccessKey vào CI của môi trường development.

## 6. Chuẩn bị Spring Boot: port, health, shutdown

Một ứng dụng deploy lên SAE cần chạy được **không phụ thuộc IDE** và nhận cấu hình từ môi trường.

### 6.1. Cấu hình `application.properties`

```properties
spring.application.name=order-service
server.port=${PORT:8080}

# Dừng kết nối HTTP có kiểm soát trên web server được hỗ trợ.
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=45s

# Cần spring-boot-starter-actuator và config/version phù hợp.
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info,metrics

# Dùng config injection thay vì mật khẩu viết trong JAR.
spring.datasource.url=${DB_JDBC_URL:jdbc:mysql://localhost:3306/shop}
spring.datasource.username=${DB_USER:local}
spring.datasource.password=${DB_PASSWORD:}
spring.datasource.hikari.maximum-pool-size=${DB_POOL_SIZE:8}
spring.datasource.hikari.connection-timeout=3000
```

`PORT` là convention ví dụ của **ứng dụng**, không có nghĩa SAE luôn inject tên biến đó. Bạn phải đặt **SAE application port** và `server.port` nhất quán. Không dựa vào các default local trên production; có thể cấu hình fail-fast khi thiếu biến bắt buộc.

### 6.2. Liveness và readiness

```text
GET /actuator/health/liveness
GET /actuator/health/readiness
```

- **Liveness:** JVM/process còn có thể hoạt động không? Không nên phụ thuộc vào một RDS tạm thời lỗi để khiến tất cả instances restart cùng lúc.
- **Readiness:** instance có đủ điều kiện nhận traffic mới không? Có thể cần kiểm tra điều kiện khởi tạo bắt buộc.
- **Startup/warm-up:** JVM, Spring context, migrations, cache initialization và dependency checks cần thời gian.

Cấu hình probe theo khả năng SAE thật, đúng **port/path/protocol** và timeout. Một release có health probe trỏ nhầm `/health` thay vì `/actuator/health/readiness` có thể khiến instance không vào traffic pool dù Java vẫn chạy.

### 6.3. Graceful shutdown

Khi platform dừng instance do scale-in/deploy:

1. Dừng nhận request mới theo routing/readiness.
2. Cho request đang chạy kết thúc trong deadline.
3. Dừng nhận job nền, scheduler/consumer mới.
4. Hoàn tất hoặc checkpoint/requeue job dở dang.
5. Đóng JDBC pool, HTTP clients, executors và telemetry exporter.
6. Dừng JVM trước khi platform có thể buộc terminate.

`server.shutdown=graceful` chỉ hỗ trợ vòng đời web server/container được Spring Boot hỗ trợ; không bảo đảm custom workers được requeue, và SIGKILL/OOM không có graceful shutdown. Timeout platform, drain của ingress và Spring lifecycle cần được đo **cùng nhau**.

## 7. API thử nghiệm có thể quan sát

```java
import java.time.Instant;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class DemoController {

    @GetMapping("/status")
    public Map<String, Object> status() {
        return Map.of(
                "service", "order-service",
                "status", "ok",
                "time", Instant.now().toString());
    }
}
```

`GET /api/status` chỉ chứng minh luồng HTTP. Nó **không tự chứng minh** RDS, OSS, authorization hoặc readiness đã được kiểm tra. Trong lab, kiểm thử riêng các endpoint làm việc với RDS/OSS bằng dữ liệu giả và quyền tối thiểu.

### 7.1. Không lưu trạng thái vào RAM của một replica

Nếu service lưu `Map<userId, cart>` trong memory của instance A, khi request sau được chuyển tới instance B, dữ liệu có thể biến mất. Tương tự, nếu chỉ ghi hóa đơn vào `/tmp`, instance khác không tự nhìn thấy file.

Ưu tiên state bền vững/shared store, idempotency cho các API ghi, và object lâu dài ở OSS.

## 8. Build Spring Boot executable JAR

### 8.1. Maven plugin

Một đoạn `pom.xml` tham khảo:

```xml
<build>
  <finalName>order-service</finalName>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

Đây chỉ là **đoạn cấu hình** trong POM hoàn chỉnh với Spring Boot dependencies và plugin management phù hợp. Không dùng block này thay toàn bộ POM. Với Gradle dùng `bootJar`/plugin tương ứng.

### 8.2. Thử artifact trước khi upload

```bash
# Ví dụ khi dự án có Maven Wrapper:
./mvnw -B clean verify

# Kiểm tra executable artifact của chính project:
java -jar target/order-service.jar

# Tại terminal khác:
curl -fsS http://localhost:8080/api/status
curl -fsS http://localhost:8080/actuator/health/readiness
```

**Không đưa lên SAE một JAR chỉ chứa classes thiếu dependencies hoặc `original-...jar` chưa được đóng gói làm executable**, trừ khi cách deploy cụ thể hỗ trợ và đã cấu hình tương ứng.

### 8.3. Tương thích Java version

Nếu build dùng class file của JDK mới nhưng SAE Java runtime thấp hơn, có thể báo:

```text
java.lang.UnsupportedClassVersionError:
compiled by a more recent version of the Java Runtime
```

Phòng ngừa bằng cách ghi build JDK, target release, supported SAE runtime và kiểm tra ngay trong môi trường tương ứng. Khi runtime SAE không hỗ trợ JDK cần dùng cho JAR mode, container image có JRE tương thích có thể là phương án thay thế **nếu SAE image mode hỗ trợ**.

### 8.4. Bảo vệ artifact

Ghi checksum SHA-256, commit SHA, build ID, dependency scan và release notes. Không đóng gói `application-prod.properties` chứa DB password, AccessKey, signing token hoặc private key vào JAR.

## 9. Triển khai JAR lên SAE từng bước

Đây là **quy trình logic**, không cố định tên menu Console (vì có thể khác theo edition/Region).

1. Chọn Alibaba Cloud account, Region và môi trường được phép.
2. Tạo SAE application mới hoặc chọn application staging.
3. Chọn deployment mode **Java/JAR** nếu phiên bản SAE hỗ trợ.
4. Chọn Java runtime tương thích với build và CPU architecture.
5. Chọn network VPC/vSwitch/Zone và security settings được phê duyệt.
6. Cấu hình CPU/memory mỗi instance và số instance ban đầu theo budget.
7. Chọn file JAR từ đường upload/artifact source chính thức.
8. Xác nhận startup command/JVM arguments theo cơ chế của SAE.
9. Cấu hình application port phù hợp `server.port=8080`.
10. Cấp environment config/secret và identity phù hợp.
11. Cấu hình readiness/liveness, log collection và monitoring.
12. Thiết lập internal/public entrypoint theo nhu cầu; nếu public, dùng HTTPS.
13. Bắt đầu deployment và theo dõi startup logs/health.
14. Thử endpoint qua **đường access thực tế**, không chỉ trong instance.
15. Ghi release version, kết quả và reference rollback.

### 9.1. Mô hình startup

```text
Application: order-service-jar-lab
Artifact: order-service.jar
Java runtime: compatible supported version
Startup: java -jar order-service.jar
Listen port: 8080
Readiness: /actuator/health/readiness
Liveness: /actuator/health/liveness
Initial instances: 2 (giả định lab)
Resources: selected from measured workload
```

Các tên field trên là **mô tả**, không phải chính xác các trường giao diện/SAE API. Một số cách triển khai Java có entrypoint convention và JVM options riêng.

### 9.2. Không coi Control Plane “Success” là xong

Phải xác minh:

- Có đủ instances healthy.
- Endpoint trong domain/internal routing trả kết quả đúng.
- Không có lỗi database/OSS connection.
- Runtime không in secrets ra log.
- App đang chạy **đúng build** và cấu hình.
- Metrics có request/latency/error rate tương ứng.

Nếu JVM chạy nhưng health fail, tuyệt đối không bỏ health check trên production để chữa triệu chứng; tìm root cause về port, path, startup, dependency và timeout.

## 10. Đóng gói thành container image

Dùng cùng JAR nhưng tự chọn Java runtime trong image.

```dockerfile
# Image ví dụ. Production nên pin digest và scan CVEs.
FROM eclipse-temurin:21-jre

WORKDIR /app

# Giảm đặc quyền khi chạy application.
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --uid 10001 appuser

COPY --chown=appuser:appgroup target/order-service.jar /app/app.jar

ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0"
EXPOSE 8080

USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Lưu ý:

- `EXPOSE 8080` chỉ là **image metadata**, không tạo public endpoint hoặc tự cấu hình SAE port.
- Image phải tương thích kiến trúc CPU và chính sách container runtime.
- `groupadd/useradd` phụ thuộc base image; nếu dùng distroless, cần cách tạo user khác.
- Không nhúng config secret/AccessKey vào `ENV` hoặc Docker layer.
- User không đặc quyền phải đọc được JAR/CA certificates và ghi được thư mục tạm cần thiết.
- Image nhỏ và layer cache phù hợp thường giúp giảm thời gian pull trong scale-out.
- Có kế hoạch cập nhật base JRE và rebuild ngay cả khi source app chưa đổi.

### 10.1. Local smoke test cho image

```bash
docker build -t order-service:lab-001 .

docker run --rm -p 8080:8080 \
  -e SPRING_PROFILES_ACTIVE=local \
  order-service:lab-001

# Kiểm tra từ terminal khác:
curl -fsS http://localhost:8080/api/status
```

Đây là lệnh lab trên máy/CI được phép, không phải lệnh phải chạy trực tiếp trên production. Với dữ liệu thật, dùng secret injection được quản lý và không đưa mật khẩu qua command line bị lưu lịch sử.

## 11. Push image lên Alibaba Cloud Container Registry

Luồng triển khai image điển hình:

```mermaid
flowchart LR
    Commit["Commit + build ID"] --> Tests["Build/test/scan"]
    Tests --> Image["Container image"]
    Image --> ACR["ACR repository"]
    ACR --> SAE["SAE deploy by tag/digest"]
    SAE --> Health["Readiness + smoke tests"]
    Health --> Decision["Promote / rollback"]
```

Các bước:

1. Chọn **Alibaba Cloud Container Registry (ACR)** đúng account/Region.
2. CI được cấp quyền push tối thiểu, không để registry password trong Git.
3. Build image, scan base/JAR dependencies và kiểm tra architecture.
4. Tag bằng release ID/commit hash; tránh chỉ dùng `latest` làm bản release production.
5. Push và ghi lại **image digest** thực.
6. Cấu hình SAE pull image private từ registry đã chọn.
7. Kiểm tra permission, pull endpoint và network.
8. Deploy staging, kiểm tra image pull/startup.
9. Promote sau khi smoke/load tests đạt yêu cầu.

### 11.1. Lệnh đẩy image dạng tham khảo

```bash
REGISTRY_HOST="<approved-acr-host>"
REPOSITORY="team/order-service"
TAG="release-20261129-a1b2c3"

docker tag order-service:lab-001 \
  "${REGISTRY_HOST}/${REPOSITORY}:${TAG}"

# Đăng nhập registry bằng phương án CI/ACR bảo mật được hỗ trợ.
docker push "${REGISTRY_HOST}/${REPOSITORY}:${TAG}"
```

`REGISTRY_HOST` là **placeholder**, không phải endpoint có thể gọi nguyên văn. Không đưa lệnh chứa password trực tiếp vào CI logs. Tag có thể thay đổi đích nếu quản trị cho phép; lưu digest và bảo vệ immutable tags để rollback đúng byte image.

## 12. Triển khai container image lên SAE

1. Chọn đúng SAE application/image deployment mode.
2. Chọn ACR repository và image version được phép.
3. Kiểm tra registry pull identity, Region và connectivity.
4. Cấu hình CPU/memory/instance count và app port.
5. Xác định dùng `ENTRYPOINT/CMD` từ image hay override qua SAE.
6. Cấp environment variables và secrets theo quyền tối thiểu.
7. Thiết lập VPC/vSwitch, đường tới RDS/OSS, ingress.
8. Cấu hình health check và log collection.
9. Deploy, quan sát image pulling, JVM startup và readiness.
10. Thử endpoint, version/release info và business flow.
11. Ghi rollback reference, digest, config và owner.

| Thuộc tính | Nằm ở đâu? | Giới hạn |
| --- | --- | --- |
| `ENTRYPOINT` | Dockerfile/image | Có thể bị override nếu cấu hình SAE hỗ trợ |
| `EXPOSE` | Dockerfile metadata | Không tự publish cổng ra Internet |
| Runtime env | SAE config/secrets | Không cố định trong image nếu nhạy cảm |
| CPU/memory/instances | Cấu hình SAE | Không mặc định là K8s `resources` YAML |
| Public domain | SAE access/load balancing | Không phải `docker -p` local |
| Image version | ACR + release record | Cần pin digest |
| Health probes | SAE platform config | Phải khớp application port/path |

**Không sử dụng URL ACR hoặc cách đăng nhập dựa trên phỏng đoán**; mỗi registry/Region có hostname và authentication policy riêng.

## 13. Quản lý config, secrets và RAM/STS

### 13.1. Phân loại cấu hình

| Loại | Ví dụ | Quản trị |
| --- | --- | --- |
| Không nhạy cảm | `PORT`, `SPRING_PROFILES_ACTIVE`, pool size | Environment config được version |
| Endpoint nội bộ | RDS host, OSS bucket/Region | Hạn chế hiển thị trong log |
| Secret | DB password, signing key, token | Secret manager/KMS và quyền đọc tối thiểu |
| Identity | SAE workload/runtime principal | RAM role/temporary credentials theo khả năng dịch vụ |
| Release metadata | Build ID, Git SHA, image digest | CI/CD, audit trail |
| Operational flags | Timeout, retry, feature flag | Review và rollback |

Nếu SAE edition có cơ chế cấp quyền workload/STS hoặc tích hợp secret, sử dụng đúng tính năng được hỗ trợ. **Không tự khẳng định tất cả SAE app đều có cùng mô hình ECS instance role hoặc ACK workload identity**. Nếu thiếu một integration kỳ vọng, tìm phương án chính thức khác, không nhúng AccessKey dài hạn trong JAR/image.

### 13.2. Rotation và thay đổi config

- Tách credentials staging/prod.
- RDS user chỉ được quyền trên database cần thiết.
- OSS principal chỉ có `GetObject/PutObject` trên bucket/prefix cần dùng, không `oss:*`.
- Secrets rotation cần có quy trình kiểm tra reconnect và refresh.
- App không được log toàn bộ biến môi trường.
- Thay config có thể kéo theo redeploy/restart theo sản phẩm; kiểm tra hành vi thực.
- Khi bật autoscaling, mọi instance mới phải nhận **cùng version cấu hình đúng**, không phụ thuộc thao tác thủ công trên một instance.

## 14. VPC networking và kết nối RDS/OSS

### 14.1. Đường tới RDS

```mermaid
flowchart LR
    Client["HTTPS client"] --> LB["Entry / LB"]
    LB --> App["SAE Spring Boot app"]
    App -->|TCP 3306 nếu dùng MySQL| RDS[("RDS private endpoint")]
    App -->|HTTPS theo cấu hình| OSS["OSS"]
    App --> DNS["DNS"]
    SG["VPC / security rules"] -. "Network controls" .-> App
    SG -. "Network controls" .-> RDS
```

Để SAE truy cập RDS private:

1. Chọn VPC/vSwitch có đường route/peering phù hợp theo Region.
2. Xác minh security settings và RDS allowlist dành cho **nguồn SAE thực**.
3. Khai báo JDBC URL đúng host/port và TLS nếu cần.
4. Database user có quyền tối thiểu.
5. Cấu hình timeout/concurrency và pool size phù hợp.
6. Thử connection qua chính runtime SAE, không chỉ từ laptop.

Với autoscaling, source IP có thể thay đổi theo cơ chế mạng; không xây allowlist dựa vào IP ngẫu nhiên của một instance rồi tưởng áp cho toàn bộ fleet. Không mở RDS toàn Internet để chữa timeout.

### 14.2. Đường tới OSS

- Dùng bucket/endpoint ở đúng Region và model truy cập.
- Cân nhắc internal endpoint nếu có đường hỗ trợ từ workload.
- Phân biệt OSS `403 AccessDenied` với DNS/network timeout.
- Dùng SDK retry/timeout và object key do backend kiểm soát.
- Với tài liệu private, cấp quyền sau authorization chứ không mở bucket public.
- File upload lâu dài lưu OSS; file local trong SAE chỉ nên là temporary/rebuildable.

### 14.3. NAT, egress và chi phí

Đường từ SAE tới dịch vụ external có thể qua NAT Gateway hoặc kết nối khác theo hạ tầng. NAT/egress tạo thêm cấu hình, phí và điểm nghẽn. Với cùng Region, kiểm tra khả năng truy cập private/internal endpoint thay vì luôn đi Internet.

## 15. Public HTTPS, internal endpoint và health routing

Phân biệt:

```text
Client HTTPS: api.example.com:443
      ↓ TLS / load balancing
SAE application: HTTP port 8080
      ↓
Spring Boot server.port=8080
```

Cổng 443 phía client không bắt buộc ứng dụng Java trực tiếp lắng nghe 443. Xác định chỗ TLS kết thúc, trusted forwarded headers và cơ chế route đúng theo SAE/load balancer integration.

### 15.1. Bảo vệ public API

- HTTPS và certificate lifecycle.
- Spring Security: authentication/authorization theo user/tenant.
- Rate limit/size limits và timeout.
- Không công khai sensitive Actuator endpoints (`/env`, `/heapdump`).
- CORS không thay user authentication.
- Nếu có WAF/API gateway, chính sách ở edge không thay IAM/RDS/OSS permissions.
- Theo dõi ALB/backend health nếu được tích hợp.

### 15.2. Health check sai là lỗi triển khai phổ biến

Một app có thể trả `200` khi gọi `/api/status` nhưng readiness fail do path sai, management port khác hoặc chưa bật Actuator. Ngược lại, đặt readiness luôn trả 200 khi không kết nối được RDS bắt buộc có thể khiến instance nhận traffic rồi tạo lỗi 5xx. Cần thử hành vi thực trên staging và phân biệt dependency critical/noncritical.

## 16. CPU, memory, JVM và resource sizing

Với JVM, memory instance không phải toàn bộ là heap.

```text
Instance memory:          1024 MiB (ví dụ)
MaxRAMPercentage:            60%
Approx. max Java heap:      614 MiB
Headroom lý thuyết:         410 MiB
```

Phần còn lại dùng cho native memory, metaspace, code cache, direct buffers, thread stacks, agents, thư viện và accounting khác. **410MiB không phải bảo đảm đủ cho mọi Spring Boot service.**

Ví dụ runtime tuning:

```text
JAVA_TOOL_OPTIONS=
  -XX:MaxRAMPercentage=60.0
  -XX:InitialRAMPercentage=20.0
  -Dfile.encoding=UTF-8
```

Đây là ví dụ được ngắt dòng để dễ đọc. Khi đưa vào environment variable phải tạo chuỗi JVM options hợp lệ theo runtime; không mặc định SAE đã tự thêm các cờ này.

### 16.1. Giám sát để chọn CPU/memory

- CPU usage, quota/throttling nếu có.
- Memory RSS/working set và OOM/restarts.
- JVM heap/non-heap, GC pauses, thread pools và direct buffers.
- HTTP p95/p99 latency, request rate, error rate.
- DB connection pool utilization, pending threads.
- Ứng dụng xử lý upload lớn có buffer/file tạm bao nhiêu?
- Startup duration khi scale-out và hoạt động warm-up.

Không tăng memory chỉ để che memory leak; không đặt CPU limit thấp tới mức GC/JIT làm API tăng tail latency. Cần đo trên JDK và SAE configuration thật.

## 17. Những loại scaling cần phân biệt

Tùy SAE edition/Region, ứng dụng có thể có cơ chế điều chỉnh số instance và các loại rule được hỗ trợ. Về mặt kiến trúc:

1. **Manual:** người vận hành đặt số instance mong muốn.
2. **Metric-driven:** dùng CPU/memory/RPS hoặc custom metric nếu sản phẩm cho phép.
3. **Scheduled:** tăng/giảm theo giờ dự báo cao điểm nếu tính năng hỗ trợ.
4. **Queue/event-driven:** dựa backlog/message age khi có tích hợp thực, không mặc định mọi SAE hỗ trợ KEDA/custom trigger.
5. **Scale-to-zero:** chỉ dùng nếu đúng kiểu ứng dụng/gói có hỗ trợ; không mặc định mọi web app về 0.

### 17.1. Scale-out và scale-in

```mermaid
flowchart TD
    Metric["CPU/RPS/custom signal"] --> Rules["Scaling rule\nwindow + min/max"]
    Calendar["Business schedule"] --> Rules
    Rules --> Decision{"Desired instances"}
    Decision -->|Increase| Start["Provision/pull/start new instance"]
    Start --> Ready["Startup + readiness"]
    Ready --> Route["Route new traffic"]
    Decision -->|Decrease| Drain["Stop new intake / drain"]
    Drain --> Finish["Complete or retry in-flight work"]
    Finish --> Stop["Release instance"]
```

Đây là **luồng mong muốn**, không phải bảo đảm một API hook/lifecycle order cụ thể của SAE. Cần kiểm tra termination grace, connection draining và scale-in semantics của phiên bản thực tế.

### 17.2. Min, max, desired và healthy instances

- **Min** bảo vệ một lượng capacity sẵn sàng theo policy.
- **Max** giới hạn chi phí và số kết nối đến downstream; quá thấp có thể thiếu capacity.
- **Desired** là số instance bộ điều khiển đang hướng tới, không phải số thực tế phục vụ được.
- **Healthy/ready** mới phản ánh instance có thể nhận traffic.

Không dựa vào desired replicas để tuyên bố scale-out thành công; cần chứng minh instances mới đã healthy và góp phần cải thiện throughput/SLO.

## 18. Chọn metric phù hợp với bottleneck

| Workload | Tín hiệu nên cân nhắc | Cạm bẫy |
| --- | --- | --- |
| CPU-bound API | CPU per instance | RDS nghẽn nhưng CPU thấp |
| I/O-bound HTTP API | RPS/concurrency/custom signals nếu hỗ trợ | Request mix và latency thay đổi |
| Memory-heavy app | Memory và OOM trend | Memory JVM có thể không giảm nhanh |
| Message consumer | Queue backlog/oldest age | Cần integration thực, drain/ack an toàn |
| Scheduled campaign | Scheduled pre-warm | Timezone, rule conflict |
| Mixed API + worker | Tách service/scaling goals | Dùng CPU trung bình dễ chọn sai |

### 18.1. Ví dụ metric policy mang tính khái niệm

```yaml
# KHÔNG PHẢI SAE API/CLI CONFIG — chỉ mô tả yêu cầu.
app: order-service
min_instances: 2
max_instances: 12
scaling_signal: CPU utilization if supported
scale_out: sustained above 65 percent
scale_in: sustained below 30 percent
observation_window: measured-and-configured
cooldown: verified-in-platform
```

Ngưỡng 65/30 chỉ minh họa cách tách ngưỡng để chống dao động. Không đoán tên metric/field, cách tính CPU utilization hoặc rule precedence của SAE. Đọc đúng Console/API từng phiên bản.

### 18.2. Vì sao CPU thấp không đồng nghĩa app còn dư capacity?

Thread pool có thể chờ RDS connection; HTTP latency tăng lên 3 giây trong khi CPU 20%. Nếu autoscale chỉ dựa CPU, không có quyết định tăng instance; nếu ép tăng 20 instances, RDS có thể nhận thêm quá nhiều kết nối và chậm hơn. Quan sát latency, pool pending, queries, OSS/network và dependency SLO trước khi đổi rule.

## 19. Capacity planning bằng throughput đo được

Giả định lab đo được một instance Spring Boot phục vụ khoảng **30 RPS** khi p95 dưới 500 ms. Peak dự báo **120 RPS**. Muốn khoảng **30% headroom**:

```text
safe_rps_per_instance = 30 × 0.70 = 21 RPS
required_instances = ceil(120 / 21) = 6
```

Đây là ước lượng khởi điểm, chưa xét error spikes, burst, GC, startup, downstream, multi-Zone availability và rolling release. Cần đo nhiều mức 1/2/4/8 instances để biết scaling có còn gần tuyến tính hay không.

### 19.1. Concurrency với Little's Law

```text
average_concurrent_requests ≈ arrival_rate × average_latency

100 RPS × 0.20 seconds ≈ 20 concurrent requests
```

Công thức phản ánh trung bình trong trạng thái tương đối ổn định; **không thay thế** ước tính p99 concurrency, queue saturation hoặc đỉnh traffic. Khi RDS chậm, latency và số request chờ có thể tăng dù CPU thấp.

### 19.2. Connection pool nhân theo số replicas

Nếu mỗi instance có HikariCP `maximumPoolSize=20` và SAE scale tới 30 instances:

```text
30 instances × 20 connections/instance = 600 possible connections
```

Đó chưa tính các ứng dụng khác, admin và migration. Nếu giới hạn RDS thấp hơn, thêm instances có thể gây `Too many connections`. Chọn max replicas, pool size và downstream capacity **cùng nhau**, không độc lập.

## 20. Scheduled scaling trước chiến dịch

Ví dụ giờ cao điểm dự kiến 20:00 (theo timezone được phê duyệt):

| Thời điểm | Hành động | Vì sao |
| --- | --- | --- |
| 19:45 | Tăng min/desired theo lịch nếu hỗ trợ | JVM/image pull có thời gian warm-up |
| 19:55 | Smoke test, xác minh healthy instances | Tránh nhận flash-sale traffic khi chưa Ready |
| 20:00–21:00 | Metric scaling xử lý burst ngoài dự báo | Giữ SLO |
| 21:30 | Hạ mức capacity có kiểm soát | Giảm chi phí sau khi request/job kết thúc |
| Hôm sau | Review metric và rule | Chỉnh forecast |

Không đoán scheduler dùng UTC hay timezone local. Kiểm tra **timezone, ngày lễ, DST nếu áp dụng, precedence giữa scheduled và metric rule**, cũng như độ trễ tạo instance.

### 20.1. Cooldown và hysteresis

Để tránh scale-out/scale-in liên tục khi CPU dao động quanh ngưỡng:

- Dùng observation window và minimum dwell time theo khả năng sản phẩm.
- Scale-in chậm hơn scale-out khi workload có in-flight request/job.
- Chọn ngưỡng tăng/giảm đủ khác nhau nếu controller hỗ trợ.
- Ghi mốc scale decision → startup → readiness → serving.
- Không scale-in dưới mức HA thực tế chỉ để giảm phí.

## 21. Vì sao scaling không thể sửa mọi bài toán hiệu năng?

### 21.1. Startup latency

```text
Traffic spike
  → metric collection
  → observation window
  → scaling decision
  → capacity allocation
  → JAR/image startup
  → JVM + Spring context warm-up
  → readiness pass
  → instance receives traffic
```

Tổng thời gian trên là **response-to-load latency** của autoscaling. Một rule CPU có thể phản ứng chính xác nhưng thêm capacity quá muộn nếu JVM startup 90 giây và traffic tăng đột ngột. Cân nhắc min replicas, scheduled pre-warm hoặc tối ưu startup; đừng chỉ giảm ngưỡng CPU.

### 21.2. Database/API downstream saturation

Khi 8 instances đã saturate RDS, tăng lên 20 có thể làm p95 xấu hơn. Điều chỉnh query/index/connection pool, cache, async processing, rate limits hoặc DB capacity trước khi mở max replicas.

### 21.3. Long-lived connections

SSE/WebSocket hoặc upload lớn có thể kéo dài vượt thời gian drain. Thiết kế reconnect/resume, chunk upload, cursor và timeout; không chờ vô hạn một instance sắp scale-in. Kiểm tra thực tế SAE có tính năng connection draining nào và giới hạn ra sao.

## 22. Scale-in an toàn, retry và idempotency

Một tình huống khó:

1. Client gửi `POST /orders`.
2. SAE instance ghi transaction vào RDS.
3. Instance bị terminate hoặc kết nối bị cắt trước khi client nhận response.
4. Client retry cùng nghiệp vụ qua instance khác.
5. Nếu không có idempotency, có thể tạo đơn hàng trùng.

Giải pháp:

- Client cung cấp `Idempotency-Key` ổn định cho một thao tác.
- Backend lưu tenant ID, request hash, operation status và result vào RDS.
- Unique constraint trên `(tenant_id, idempotency_key)` để tránh hai instances nhận cùng thao tác.
- Request retry với same key/same payload trả kết quả cũ; payload khác phải báo conflict.
- Side effects OSS/MQ bên ngoài transaction RDS cần transactional outbox hoặc duplicate handling.

### 22.1. Pseudocode nghiệp vụ

```java
// Pseudocode: repository/service/exception là abstraction
// của dự án, chưa phải class độc lập có thể compile.
public OrderResponse createOrder(
        String tenantId,
        String idempotencyKey,
        CreateOrderCommand command) {

    OperationRecord op = repository.claimOrFind(
            tenantId, idempotencyKey, command.canonicalHash());

    if (op.isCompleted()) {
        return op.savedResponse();
    }
    if (op.payloadConflicts()) {
        throw new IdempotencyConflictException();
    }

    // Transaction lưu order + kết quả operation;
    // ngoài RDS dùng outbox hoặc side effect idempotent.
    return transactionService.commitOrderAndResult(op, command);
}
```

**Không lưu bảng idempotency chỉ trong memory của một SAE instance**: scale/restart làm mất dữ liệu, và nhiều instances không thấy state của nhau.

### 22.2. Background workers

Nếu mỗi instance SAE đều chạy `@Scheduled`, scale-out có thể làm cùng một tác vụ chạy nhiều lần. Với queue consumer, cần consumer group, ack/offset sau commit, retry/redelivery idempotent, lease/checkpoint cho long jobs. Nếu worker cần lifecycle control vượt khả năng SAE, tách thành kiến trúc worker phù hợp thay vì ghép tất cả vào web app.

## 23. Rollout, canary và rollback release

Một pipeline đáng tin cần:

1. Build artifact bất biến, tests/scan và release notes.
2. Deployment staging với network/secret hợp lệ.
3. Smoke test health, API, RDS/OSS.
4. Canary/rolling/blue-green **theo khả năng SAE edition đang dùng**.
5. Quan sát error rate, latency, instance readiness, DB connections.
6. Promote hoặc rollback về known-good artifact.
7. Ghi hậu kiểm và dọn release tạm.

```mermaid
flowchart LR
    Build["CI build/test"] --> Stage["Staging"]
    Stage --> Smoke["Smoke + load test"]
    Smoke --> Canary["Production canary\nnếu hỗ trợ"]
    Canary --> Check{"SLO đạt?"}
    Check -->|Có| Promote["Promote"]
    Check -->|Không| Rollback["Rollback"]
    Promote --> Monitor["Monitor release"]
```

Không khẳng định SAE tự có canary traffic split với cùng một API trong mọi edition. Nếu không hỗ trợ, dùng chiến lược môi trường/staged cutover khác được nền tảng cho phép.

### 23.1. Rollback code không rollback database

Giả sử deploy version mới xóa một cột RDS mà version cũ vẫn cần. Sau khi rollback JAR/image, app cũ có thể không chạy. Thiết kế **expand-contract migration**: mở rộng schema tương thích, deploy, backfill rồi loại schema cũ sau khi không còn version cũ. Có backup/restore và quyết định dữ liệu riêng.

## 24. Quan sát SAE: application, platform và downstream

| Nguồn | Dữ liệu | Câu hỏi |
| --- | --- | --- |
| SAE application/deployment | Release, instance status, desired/current count | Deploy/scaling diễn ra khi nào? |
| Spring Boot logs | Startup, request ID, business errors | App lỗi ở đâu? |
| HTTP gateway/ALB | Request count, 4xx/5xx, latency, healthy target | Traffic có phục vụ đúng SLO? |
| JVM/Micrometer | Heap, non-heap, GC, threads, CPU | Sizing JDK/resource có phù hợp? |
| RDS | Connections, query latency, slow queries | Scale-out có quá tải DB không? |
| OSS | GET/PUT errors, request IDs, bandwidth | Upload/download lỗi mạng hay IAM? |
| Queue | Backlog, oldest message age, redeliveries | Worker có theo kịp không? |
| Billing | Resource-time, ALB/NAT, logs, RDS/OSS | Chi phí tổng là bao nhiêu? |

Có thể dùng **Simple Log Service (SLS), CloudMonitor, ARMS** và các tích hợp tracing/Prometheus được SAE hỗ trợ. Không giả định một exporter hoặc metric cụ thể luôn có sẵn: phải bật/configure, kiểm tra quyền, retention và chi phí.

### 24.1. Log cấu trúc an toàn

```json
{
  "time": "2026-11-29T08:00:00Z",
  "service": "order-service",
  "environment": "staging",
  "release": "a1b2c3",
  "trace_id": "trace-demo-001",
  "route": "POST /api/orders",
  "status": 201,
  "duration_ms": 145,
  "tenant_alias": "tenant-demo"
}
```

Đây là schema ví dụ, không phải SAE raw log. Không ghi Bearer token, private key, AccessKey, signed OSS URL hoặc toàn bộ order body vào log.

### 24.2. Giải thích số đo đúng

- Desired instance count tăng nhưng ready count không tăng → kiểm tra startup, image pull, health.
- 5xx tăng sau scale-in → kiểm tra connection draining, in-flight, retry và startup của remaining instances.
- CPU thấp nhưng RDS connections/latency tăng → bottleneck downstream.
- Memory tăng sau deploy → JVM config, native memory, leak hoặc workload mix.
- Chi phí tăng dù traffic giảm → min replicas, logging, ALB/NAT hoặc scaling conflict.

## 25. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hành động đầu tiên |
| --- | --- | --- |
| JAR không khởi động | Artifact không executable hoặc thiếu dependencies | Thử `java -jar`, kiểm tra build artifact |
| `UnsupportedClassVersionError` | Java runtime thấp hơn bytecode | So JDK build/runtime |
| Image pull thất bại | ACR URL/tag/quyền/network sai | Kiểm tra image digest và registry access |
| `exec format error` | Architecture image không tương thích | Kiểm tra image manifest/CPU architecture |
| Port không mở | `server.port` sai hoặc bind localhost | Đối chiếu config/app logs |
| Health probe thất bại | Wrong path/port, Actuator chưa bật | Gọi readiness từ đường được phép |
| Startup rất chậm | JVM/app init, RDS DNS/connect timeout | Phân tích startup timeline |
| RDS connection timeout | VPC/vSwitch/SG/allowlist/DNS | Kiểm tra network path và source |
| RDS `Access denied` | Sai DB user/password/SQL permission | Kiểm tra credential, không mở SG rộng |
| OSS `403` | RAM/STS/bucket policy/KMS | SDK error + OSS request ID |
| OSS timeout | Endpoint/DNS/NAT/route | Kiểm tra private/public route |
| Không autoscale | Rule chưa bật/unsupported, metric không đạt | Kiểm tra edition, rule và metric |
| Scale-out chậm | Image pull/startup/health/quota | Đo trigger→ready |
| Scale-in gây 5xx | Drain không đủ, request dài | Kiểm tra termination/retries |
| Connection RDS vượt ngưỡng | Replicas × Hikari pool quá lớn | Tính max connections |
| File mất khi scale | Lưu local disk/instance memory | Chuyển sang OSS/shared store |
| Rollback lỗi | Code/schema/config không tương thích | Release record + migrations |
| Bill tăng bất thường | Overprovision, min high, logs/NAT | Cost breakdown |

**Quy trình điều tra:** xác định đúng account/Region/SAE app/release; kiểm tra deploy và instances; đọc startup logs; xác minh port/health; kiểm tra VPC/credential/downstream; xem scaling timeline; thử lại bằng request test có trace ID; rollback theo runbook nếu SLO vượt ngưỡng.

## 26. Bảo mật và release governance

- Runtime app và CI deployer dùng **principal khác nhau**, quyền tối thiểu.
- Không dùng root AccessKey hoặc user credential dài hạn bên trong JAR/image.
- Secret rotation, audit và khả năng revoke.
- Image pin digest, scan và rebuild base JRE định kỳ.
- Non-root process, hạn chế file write và privileges theo runtime.
- Public API có TLS/auth/authorization, CORS không thay authentication.
- RDS user và OSS bucket policy giới hạn đúng tài nguyên/tenant.
- Giới hạn quyền xem production logs vì có thể chứa thông tin khách.
- Quy trình approve production release, thay min/max replicas, secret và network.
- Có rollback, test phục hồi và giám sát thay đổi.

### 26.1. Không dùng scaling để thay quyền nghiệp vụ

Một client gọi API từ instance nào cũng phải được kiểm tra quyền như nhau. Để tránh BOLA/IDOR, Spring Security/service layer kiểm tra tenant ownership trong RDS, không tin raw `tenantId` do client gửi. Network/RAM không tự xác thực user nghiệp vụ.

## 27. Chi phí SAE và tác động của scaling

Chi phí tổng thường có nhiều phần:

```text
Total cost (khái niệm) =
  SAE resource usage / compute charge
+ application entry/load balancer
+ networking/NAT/egress
+ ACR storage/image pulls
+ logs/metrics/ARMS/SLS
+ RDS + OSS + MQ
+ KMS/secrets/backup/DR nếu dùng
```

Đây là khoản mục để dự toán, **không phải công thức giá chính thức**. Cần tra bảng giá theo SAE edition/Region/billing model.

### 27.1. Ví dụ instance-hours

Ứng dụng giữ 2 instances trong 20 giờ mỗi ngày và 6 instances trong 4 giờ:

```text
2 × 20 + 6 × 4 = 64 instance-hours/day
64 × 30 = 1920 instance-hours/30 days

Nếu luôn giữ 6 instances:
6 × 24 × 30 = 4320 instance-hours

Chênh lệch: 2400 instance-hours
```

Đây chỉ là phép tính **số giờ instance**, không phải tiền tiết kiệm thực tế: resource size, fixed charges, scale-in delay, minimum billing units và downstream fees có thể khác nhau.

### 27.2. Ba trường hợp tăng chi phí ngoài dự kiến

1. Min instances đặt quá cao vì không đo idle demand.
2. Autoscaling dao động do metric/threshold/cooldown, gây nhiều lần startup.
3. Scale-out làm RDS connections, OSS requests, SLS log volume và NAT traffic tăng.

Không hạ min instances về 0 chỉ để giảm bill nếu application không hỗ trợ scale-to-zero hoặc không đáp ứng cold-start/SLO.

## 28. Lab A: triển khai JAR lên SAE

**Điều kiện:** môi trường SAE lab được cấp phép, Region/edition phù hợp, không dùng dữ liệu khách hàng thật, có budget và cleanup plan.

### 28.1. Chuẩn bị

1. Tạo Spring Boot project có `spring-boot-starter-web`, `spring-boot-starter-actuator`.
2. Tạo `GET /api/status` theo mục 7.
3. Cấu hình port 8080, probes và graceful shutdown.
4. Build/test executable JAR, lưu SHA-256/Git SHA.
5. Chạy local bằng `java -jar` và xác minh readiness.

### 28.2. Deployment

1. Tạo application `order-service-jar-lab` trên đúng SAE Region.
2. Chọn JAR deployment/runtime được hỗ trợ.
3. Cấu hình mạng, port, CPU/memory, instance count.
4. Upload artifact, thêm config môi trường không nhạy cảm.
5. Thiết lập health/log access; bật endpoint theo đúng nhu cầu.
6. Deploy và chờ instance Ready.
7. Ghi thời gian startup, logs, version và health.

### 28.3. Smoke test

```bash
# URL này chỉ là placeholder, thay bằng endpoint lab thực.
BASE_URL="https://lab-api.example.test"

curl -i "${BASE_URL}/api/status"
curl -i "${BASE_URL}/actuator/health/readiness"
```

Nếu health endpoint không được phép public, thực hiện test từ đường internal được phê duyệt thay vì mở ra công cộng.

### 28.4. Manual scale

1. Ghi số instance và healthy status lúc đầu.
2. Tăng desired instances trong Console từ 1→2 hoặc 2→3 nếu được phép.
3. Đo provisioning/startup/readiness.
4. Gọi một lượng request test nhỏ, xác nhận không tăng 5xx.
5. Giảm replicas có kiểm soát; theo dõi graceful stop.
6. Ghi kết quả, chi phí ước tính và rollback path.

## 29. Lab B: triển khai image và cấu hình autoscaling

### 29.1. Image workflow

1. Build JAR của lab A.
2. Build Docker image bằng Dockerfile mục 10.
3. Kiểm tra chạy bằng non-root, endpoint port 8080.
4. Scan và ghi image digest.
5. Push vào ACR lab với quyền tối thiểu.
6. Trên SAE, chọn image mode, repository, tag/digest và pull permission.
7. Cấu hình VPC/health/log/instance sizing rồi deploy.
8. Kiểm tra image pull, startup và HTTP smoke test.
9. Ghi lại version có thể rollback.

### 29.2. Policy autoscaling mẫu cần chuyển thành cấu hình được hỗ trợ

```yaml
# PSEUDOCODE - không phải SAE API/CLI schema thực tế.
application: order-service-image-lab
deployment: container
min_instances: 2
max_instances: 6
initial_instances: 2
resources:
  cpu: "1 vCPU"
  memory: "2 GiB"
scaling:
  metric: CPU utilization if supported
  scale_out_example: "sustained above 65%"
  scale_in_example: "sustained below 30%"
  cooldown: "as offered by active SAE edition"
monitoring:
  - ready_instance_count
  - request_rate
  - p95_latency
  - 5xx_rate
  - db_connections
```

Đây là **hợp đồng thiết kế**, không thể nộp trực tiếp cho SAE. Trong môi trường thực, chọn các rule field/chức năng **thật** của edition đang dùng; nếu không có feature tương ứng, ghi rõ unsupported và chọn phương án khác.

### 29.3. Load test có giới hạn với k6

Ví dụ script trên URL lab, với tải 10 RPS trong 2 phút:

```javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    lab: {
      executor: "constant-arrival-rate",
      rate: 10,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 10,
      maxVUs: 20
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<800"]
  }
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  if (!baseUrl) throw new Error("BASE_URL is required");
  const result = http.get(baseUrl + "/api/status");
  check(result, { "status 200": (r) => r.status === 200 });
}
```

Nếu 10 RPS không tạo đủ CPU để kích hoạt rule, **đó là kết quả hợp lý**. Không đẩy traffic vô hạn để “ép” autoscaler; chỉ thay tải/ngưỡng trong lab đã được chấp thuận và theo giới hạn ngân sách/downstream capacity.

### 29.4. Timeline cần đo

```text
T0 baseline instances and SLO
T1 controlled load begins
T2 metric crosses trigger
T3 scaling decision visible
T4 new instance starts/pulls artifact
T5 readiness OK, serves traffic
T6 load ends
T7 cooldown/stabilization
T8 scale-in completes safely
```

Ghi sự khác biệt giữa desired và ready instances, p95/5xx, RDS connections, JVM startup và tổng tài nguyên tiêu thụ.

### 29.5. Thử rollback

Tạo release mới có thay đổi vô hại trong `/api/status`, deploy trên staging, kiểm tra theo release strategy được SAE hỗ trợ rồi rollback về version cũ. Không đổi database schema không tương thích trong bài test. Xác minh code version/health/traffic sau rollback.

## 30. Ma trận nghiệm thu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Executable JAR local | `java -jar` thành công |
| JAR trên SAE | Đúng Java version, đúng app port |
| Container image | Đúng arch, non-root, image được scan |
| ACR pull | SAE có quyền pull image private |
| Readiness/liveness | Probe đúng path/port, instance Ready |
| Config và secret | Không lộ secret trong JAR/image/log |
| VPC/RDS connectivity | Đúng endpoint/security/SQL user |
| OSS access | Bucket private, principal được cấp đúng quyền |
| Manual scale | Instance Ready count tăng/giảm |
| Metric/scheduled scale | Rule đúng tính năng SAE edition |
| In-flight request | Scale-in không phá dữ liệu; retry an toàn |
| Idempotency | Retry không tạo order trùng |
| Database capacity | Max replicas × pool size trong giới hạn |
| Rollback | Phục hồi known-good release |
| Observability | Có logs, metric và trace/release context |
| Cost | Có budget/resource-time/network/downstream |
| Cleanup | Không để lại lab resources tính phí |

Không đánh dấu hoàn thành chỉ vì Console báo xanh; phải lưu bằng chứng ứng dụng phục vụ được traffic và dữ liệu an toàn.

## 31. Production checklist và bài tập ôn tập

**Trước khi triển khai:**

- [ ] Xác nhận đúng SAE edition, Region, JAR/image support.
- [ ] Build/test artifact có Git SHA, checksum/digest bất biến.
- [ ] Runtime Java, architecture và startup command phù hợp.
- [ ] VPC/vSwitch/security rules, RDS allowlist và OSS endpoint chính xác.
- [ ] IAM/RAM/STS và secrets có least privilege/rotation.
- [ ] App port và health endpoints được kiểm chứng.
- [ ] Graceful shutdown, idempotency và job recovery được thiết kế.
- [ ] RDS max connections phù hợp max replicas.
- [ ] Scaling metric/window/min/max phù hợp demand và SLO.
- [ ] Có dashboard p95/5xx/Ready/CPU/memory/RDS/OSS/cost.
- [ ] Có cách rollback application và kế hoạch DB migration compatible.
- [ ] Lab/load test/cleanup/budget đã được phê duyệt.

**Câu hỏi tự kiểm tra:**

1. SAE khác ECS, ACK và Function Compute như thế nào?
2. Khi nào nên deploy JAR thay vì image? Khi nào cần image?
3. Vì sao executable JAR khác library JAR?
4. Vì sao build JDK và runtime JDK phải tương thích?
5. `EXPOSE 8080` khác cấu hình application port SAE như thế nào?
6. Liveness khác readiness ở đâu, nhất là khi RDS tạm lỗi?
7. Vì sao Java heap không được chiếm toàn bộ memory instance?
8. Tại sao image tag `latest` không giúp rollback tái lập đáng tin cậy?
9. Vì sao cần principal runtime khác với deployer CI?
10. Có nên hardcode DB_PASSWORD hoặc OSS AccessKey trong Dockerfile không?
11. Khi scale 20 instances, giới hạn HikariCP và RDS phải được tính thế nào?
12. CPU thấp nhưng p99 cao gợi ý bottleneck nào?
13. Manual, metric và scheduled scaling khác nhau ra sao?
14. Vì sao autoscaling có thể phản ứng quá muộn với traffic spike?
15. Scale-in có thể làm request POST tạo trùng order như thế nào?
16. Làm sao ngăn `@Scheduled` chạy trùng khi scale-out?
17. Vì sao file local của SAE không thích hợp làm nguồn dữ liệu bền vững?
18. Rollback image cũ có thể thất bại vì RDS schema ở những tình huống nào?
19. Tại sao không mặc định SAE scale về 0 khi idle?
20. Những khoản chi phí nào nằm ngoài phí instance SAE?

**Đồ án:** Thiết kế `order-service` cho một chiến dịch bán hàng có peak 150 RPS, p95 mục tiêu dưới 500ms, RDS và OSS private, một worker xuất PDF. Nêu artifact type, CI/CD, CPU/memory/JVM sizing, min/max instances, scaling metric và lịch pre-warm, RDS connection budget, idempotency/queue recovery, release rollback, health, tracing và cost projection. Giải thích phương án thay thế nếu một scaling feature chưa được edition SAE hỗ trợ.

## 32. Tài liệu chính thức cần đối chiếu

Khi triển khai trên Alibaba Cloud thực, phải kiểm tra đúng **SAE edition/Region/runtime** và tài liệu hiện hành:

- **Alibaba Cloud Serverless App Engine:** overview, application types, editions, Region, quota và billing.
- **SAE Java/JAR deployment:** supported JDK, packaging, startup commands, deployment fields, application ports.
- **SAE container deployment:** ACR integration, image pull, deployment version và rollback.
- **SAE autoscaling:** manual/metric/scheduled rule support, thresholds, min/max, cooldown/observation window và lifecycle behavior.
- **SAE networking/application access:** VPC/vSwitch, SG, public/internal routing, load balancing, HTTPS/domain.
- **SAE health/release/observability:** probes, traffic draining, logs, deploy/rollback strategy, CloudMonitor/SLS/ARMS.
- **Alibaba Cloud ACR:** registry naming, immutable image digest, security scanning, pull permissions.
- **Alibaba Cloud RDS/OSS/RAM/STS/KMS:** private endpoints, database limits, bucket policies, credentials và encryption.
- **Spring Boot/JDK:** executable JAR, Actuator, graceful shutdown, JVM container awareness, metrics và idempotency.

**Nguyên tắc cần nhớ:** **JAR/image là đơn vị phát hành; SAE là nơi quản lý ứng dụng/instance; autoscaling điều chỉnh capacity; còn correctness, security, data durability, health, rollback và SLO vẫn thuộc trách nhiệm kiến trúc ứng dụng.** Một triển khai đạt yêu cầu khi tái lập được artifact, thử được kết nối, đo được scaling, không làm mất/nhân đôi dữ liệu và có đường khôi phục nếu vận hành sai.
