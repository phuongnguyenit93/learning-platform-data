# Lựa chọn JDK và xây dựng image Java dùng cho sản xuất trên Alibaba Cloud

## 1. Bài toán và kết quả cần đạt

Trong module `CLOUD_PROVIDERS_ALIBABA`, ứng dụng Java có thể được chạy trên ECS, triển khai dưới dạng container trong Alibaba Cloud Container Service for Kubernetes (ACK), hoặc tham gia kiến trúc microservices kết nối VPC, cơ sở dữ liệu và các dịch vụ sự kiện. Dù chọn hình thức vận hành nào, bản Java và image dùng để triển khai phải **ổn định, có thể tái tạo, dễ cập nhật bảo mật, phù hợp tài nguyên và có khả năng quan sát**.

Sau bài học, người học có thể:

1. Chọn phiên bản JDK, nhà phân phối OpenJDK, kiến trúc CPU và hệ điều hành nền theo yêu cầu sản xuất.
2. Phân biệt JDK ở giai đoạn build với runtime Java ở giai đoạn chạy; tạo image Docker nhiều giai đoạn cho một ứng dụng Spring Boot.
3. Kiểm tra image về chức năng, quyền chạy, giới hạn bộ nhớ và dấu vết phiên bản trước khi đưa lên Alibaba Cloud Container Registry (ACR).
4. Dùng cùng image đã kiểm tra để triển khai lên ACK, đặt health probe, resource requests/limits và cấu hình bảo mật tối thiểu.
5. Xác định khi nào nên tối ưu kích thước image, thời gian khởi động, bộ nhớ và chi phí mà không làm giảm khả năng bảo trì.

**Tình huống xuyên suốt:** nhóm xây dựng REST API `java-api` bằng Spring Boot, sử dụng Java 21 và Maven, chạy trên ACK, lưu image trong ACR, truy cập cơ sở dữ liệu qua VPC, ghi log ra standard output và xuất health endpoint qua Spring Boot Actuator. Các tên registry, namespace, image digest và dung lượng tài nguyên bên dưới là **giá trị minh họa**, cần thay bằng cấu hình thực tế.

```mermaid
flowchart LR
    A["Mã nguồn Java + kiểm thử"] --> B["Build bằng JDK cố định"]
    B --> C["Image OCI: Java runtime + ứng dụng"]
    C --> D["Scan, ký và lưu ACR"]
    D --> E["ACK: chạy theo digest"]
    E --> F["VPC, DB và dịch vụ Alibaba Cloud"]
    E --> G["Health, log, metric, trace"]
```

## 2. Chọn phiên bản Java và nhà phân phối JDK

### 2.1. Chọn theo vòng đời hỗ trợ, không chỉ theo phiên bản mới nhất

Tại thời điểm năm 2026, Java **17, 21 và 25** thuộc các dòng Long-Term Support (LTS). Các bản phát hành không phải LTS có chu kỳ nâng cấp ngắn hơn. LTS không có nghĩa mọi nhà phân phối đều hỗ trợ vô thời hạn: **lịch cung cấp bản vá, điều khoản sử dụng và thời hạn hỗ trợ phụ thuộc nhà cung cấp**.

| Lựa chọn | Phù hợp khi | Điều cần xác minh |
| --- | --- | --- |
| Java 17 LTS | Ứng dụng hoặc thư viện đang ổn định trên 17; cần chuyển đổi từng bước | Thời gian nhận bản vá bảo mật và kế hoạch nâng lên 21/25 |
| Java 21 LTS | Nền tảng, thư viện và framework đã hỗ trợ tốt; cần cân bằng mức phổ biến với tính năng | Compatibility của driver, agent, công cụ build, image và chính sách cập nhật |
| Java 25 LTS | Dự án mới hoặc hệ sinh thái đã chứng thực tương thích; muốn vòng đời LTS mới | Khả năng hỗ trợ thực tế của framework, native library, agent và nhà cung cấp |

**Quy tắc chọn:** xác định phiên bản Java tối thiểu mà framework hỗ trợ; thử nghiệm ở phiên bản LTS mục tiêu; sau đó cố định phiên bản cho cả build và runtime. Ví dụ của bài này dùng **Java 21** để minh họa, không hàm ý Java 21 là lựa chọn bắt buộc cho mọi ứng dụng.

Một thay đổi phiên bản JDK có thể ảnh hưởng đến bytecode, TLS, CA certificate, cơ chế thu gom rác, thư viện JNI và Java agent. Chạy được trên máy lập trình chưa đủ để kết luận image sẽ chạy tốt trên ACK.

### 2.2. Chọn distribution và image nền

Có thể cân nhắc Eclipse Temurin, Amazon Corretto, Azul Zulu, Alibaba Dragonwell hoặc Oracle JDK tùy chính sách tổ chức. Đánh giá theo cùng bộ tiêu chí:

- **Bản vá và hỗ trợ:** kênh phát hành, lịch cập nhật CVE, SLA và điều khoản cấp phép của từng bản phân phối.
- **Kiến trúc:** image có manifest tương ứng `linux/amd64` hay `linux/arm64`, phù hợp loại nút ECS/ACK dự kiến sử dụng.
- **Nền hệ điều hành:** Debian/Ubuntu hoặc UBI thường thuận tiện với JNI/native dependency dùng `glibc`; Alpine sử dụng `musl` nên cần kiểm chứng tương thích trước khi chọn.
- **Chứng chỉ và quốc tế hóa:** CA bundle, timezone data, font/locale nếu ứng dụng tạo PDF hoặc xử lý ngôn ngữ.
- **Vận hành:** khả năng tạo thread dump, Java Flight Recorder (JFR), heap dump và tích hợp OpenTelemetry/monitoring agent.

Đọc rõ **tag và nội dung image**, không suy luận rằng tag `latest` được giữ cố định. Ví dụ `eclipse-temurin:21-jdk-jammy` là môi trường xây dựng có JDK; `eclipse-temurin:21-jre-jammy` là runtime thường nhẹ hơn. Dùng JRE chỉ khi ứng dụng và agent **không** cần công cụ biên dịch hay module JDK bị thiếu ở thời điểm chạy.

**Lưu ý pháp lý:** nếu chọn Oracle JDK, xác minh điều khoản license của **đúng bản update và mục đích sử dụng**. Chính sách cấp phép có thể thay đổi giữa các dòng LTS; không coi mọi bản Oracle JDK là miễn phí theo cùng điều kiện.

### 2.3. Cố định hợp đồng build/runtime

Giữ bốn thông tin trong cấu hình build hoặc tài liệu phát hành: phiên bản Java mục tiêu, distribution, hệ điều hành image và kiến trúc CPU. Với Maven, ví dụ:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
<build>
    <finalName>app</finalName>
</build>
```

`maven.compiler.release` yêu cầu compiler sinh API/bytecode tương thích mức Java 21. Khi chạy, **runtime phải hỗ trợ bytecode đã biên dịch**; đặt Java 21 ở cả build và runtime giúp giảm khác biệt ngoài ý muốn. Dùng Maven Wrapper (`mvnw`, thư mục `.mvn/`) hoặc Gradle Wrapper để cố định công cụ build; quản lý dependency bằng version và lock/BOM thích hợp.

## 3. Thiết kế image cho sản xuất

Image production cần có đặc tính sau:

| Yêu cầu | Cách đáp ứng | Lý do |
| --- | --- | --- |
| Build có thể lặp lại | Cố định Java, dependency, builder và base image theo digest trong quy trình phát hành | Giảm sai khác giữa lần build |
| Image runtime gọn | Multi-stage build: chỉ chuyển JAR và thành phần runtime cần thiết | Loại compiler, cache và mã nguồn khỏi image cuối |
| Quyền tối thiểu | Chạy bằng UID/GID không phải root | Hạn chế tác động khi ứng dụng bị khai thác |
| Cấu hình tách khỏi image | Nhận cấu hình qua biến môi trường, Secret/config do nền tảng cấp | Dùng cùng một artifact cho các môi trường |
| Quan sát được | Log ra stdout/stderr, health endpoint, metrics/tracing | Dễ giám sát trên ACK và CloudMonitor |
| Triển khai truy xuất nguồn gốc | Tag theo commit/version và triển khai theo digest | Tránh thay đổi nội dung phía sau cùng một tag |

Đừng đánh đổi độ tương thích để lấy image nhỏ nhất. Distroless và runtime tạo bằng `jlink` có thể giảm dung lượng, nhưng thiếu công cụ chẩn đoán và module Java nếu cấu hình sai; chúng cần được kiểm thử riêng. Image với runtime đã vá và dễ vận hành thường tốt hơn image cực nhỏ nhưng khó khắc phục sự cố.

## 4. Thực hành Dockerfile nhiều giai đoạn

Giả sử dự án Spring Boot Maven có `pom.xml`, `mvnw`, `.mvn/`, `src/`, đã cấu hình `<finalName>app</finalName>` và đóng gói executable JAR. Trước khi đóng image trong CI, chạy kiểm thử thực chất (unit/integration test) bằng cùng dòng JDK. Lệnh `-DskipTests` dưới đây chỉ bỏ **lần chạy kiểm thử lặp lại** tại bước package trong image; nó không thay thế bước kiểm thử của pipeline.

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
# Stage 1: build bằng JDK
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

# Cài dependencies trước; tận dụng Docker layer cache khi mã nguồn đổi
COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw && ./mvnw -B -ntp dependency:go-offline

COPY src/ src/
RUN ./mvnw -B -ntp -DskipTests package

# Stage 2: runtime không mang Maven, compiler và source code
FROM eclipse-temurin:21-jre-jammy
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /app --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=build --chown=10001:10001 /workspace/target/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0 -XX:+ExitOnOutOfMemoryError -Dfile.encoding=UTF-8"
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Giải thích các quyết định:

1. **Stage build** dùng JDK và Maven Wrapper, còn **stage runtime** chỉ chứa Java runtime cùng `app.jar`.
2. Copy `pom.xml` và Maven Wrapper trước `src/` giúp cache dependency có cơ hội được tái sử dụng; cache không thay thế việc kiểm tra bản vá.
3. `COPY --chown` và `USER 10001:10001` giúp container không chạy dưới root. UID/GID nên thống nhất với `securityContext` trong ACK.
4. `ENTRYPOINT` dạng JSON giúp Java là tiến trình chính và nhận signal từ container runtime; tránh đặt tiến trình Java sau một shell không chuyển tiếp signal.
5. `-XX:MaxRAMPercentage=65.0` chỉ là **điểm bắt đầu cần đo đạc**: heap còn phải chia bộ nhớ với metaspace, thread stack, direct buffer, native memory và agent. Không coi 65% là giá trị tối ưu cho mọi workload.

Trong CI sản xuất, hãy thay tag image nền bằng **digest đã được duyệt** (ví dụ `FROM eclipse-temurin:21-jre-jammy@sha256:<digest-thuc>`), đồng thời có lịch cập nhật digest để nhận các bản vá mới. Mẫu ở trên giữ tag dễ đọc để người học thử được ngay; tag có thể được cập nhật bởi nhà cung cấp theo thời gian.

Tạo `.dockerignore` để không chuyển file thừa hoặc bí mật vào build context:

```dockerignore
.git
.idea
.vscode
target
**/*.log
.env
*.pem
*.key
```

Không đưa credential, private key, mật khẩu database hoặc file cấu hình chứa secret vào image, kể cả ở stage build. Nếu build cần quyền truy cập Maven repository riêng, cấp secret trong CI hoặc cơ chế BuildKit secret mount thích hợp; không truyền secret qua `ARG`/`ENV` vì có thể lộ trong metadata hoặc layer history.

### 4.1. Build và smoke test trên máy phát triển

```bash
# Chạy test bằng JDK 21 tương ứng trước khi đóng gói
./mvnw -B -ntp verify

docker build --pull -t java-api:local .
docker image inspect java-api:local

# Mô phỏng giới hạn tài nguyên và filesystem chỉ đọc
docker run -d --name java-api-test \
  --memory=1g --cpus=1 \
  --read-only --tmpfs /tmp:rw,size=64m \
  -p 8080:8080 java-api:local

curl -fsS http://localhost:8080/actuator/health/readiness
docker logs java-api-test
docker rm -f java-api-test
```

Mẫu smoke test giả định dự án có dependency Spring Boot Actuator và đã bật health probe (`management.endpoint.health.probes.enabled=true`). Với ứng dụng khác Spring Boot, thay URL bằng health endpoint thực tế. Kiểm tra trường hợp khởi động thất bại và log trước khi dọn container. Nếu ứng dụng cần ghi file tạm, chỉ cấp thư mục hoặc volume cụ thể; hạn chế ghi vào filesystem gốc.

## 5. Đẩy image vào Alibaba Cloud Container Registry

ACR lưu trữ và phân phối container image. Với ACR Enterprise Edition, trước hết tạo instance, namespace, repository và quyền truy cập phù hợp với region. Tên domain có dạng thường gặp `<instance-name>-registry.<region>.cr.aliyuncs.com`; **lấy endpoint thực tế từ trang ACR**, vì cấu hình mạng và edition có thể khác nhau.

Ví dụ dưới đây dùng shell tương thích Bash. `ACR_USER` và `ACR_PASSWORD` được cấp qua secret manager của pipeline, không nhập vào file mã nguồn:

```bash
REGISTRY="<instance-name>-registry.<region>.cr.aliyuncs.com"
IMAGE="$REGISTRY/<namespace>/java-api:1.0.0-<git-sha>"

docker tag java-api:local "$IMAGE"
printf '%s' "$ACR_PASSWORD" | docker login "$REGISTRY" \
  --username "$ACR_USER" --password-stdin
docker push "$IMAGE"
docker buildx imagetools inspect "$IMAGE"
```

Sau khi push, lấy **digest của image/manifest phù hợp kiến trúc** và ghi cùng commit, SBOM, kết quả scan, ngày build. Khi triển khai, ưu tiên dạng `repository@sha256:<digest>`; tag dùng để con người nhận diện bản phát hành. Kiểm tra quyền push/pull theo RAM, credential riêng của ACR, khả năng truy cập từ VPC/ACK, cấu hình private endpoint và phạm vi mạng. Đừng mở ACR ra Internet chỉ để sửa nhanh lỗi kết nối.

Nếu ACK dùng nhiều loại nút `amd64` và `arm64`, tạo **multi-platform image** khi toàn bộ dependency/native library hỗ trợ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t "$IMAGE" --push .
docker buildx imagetools inspect "$IMAGE"
```

Lệnh nhiều kiến trúc cần Buildx builder hỗ trợ và có thể phải cấu hình emulation hoặc native builder. Luôn kiểm tra manifest và chạy smoke test trên từng kiến trúc; Java bytecode đa nền tảng nhưng JNI hoặc Java agent có thể không đa nền tảng.

## 6. Chạy image trên ACK như một workload production

Container image tốt mới là một nửa công việc. Deployment ACK còn cần resource limits, health probe, quyền chạy và chiến lược cập nhật. Ví dụ `Deployment` rút gọn dưới đây dùng image **theo digest**, hai replica và thư mục tạm riêng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-api
  labels:
    app: java-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-api
  strategy:
    type: RollingUpdate
  template:
    metadata:
      labels:
        app: java-api
    spec:
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: java-api
          image: <registry>/<namespace>/java-api@sha256:<digest-thuc>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

Các placeholder trong trường `image` phải thay bằng **đường dẫn ACR hợp lệ và digest thật** trước khi `kubectl apply`. Với repository riêng tư, cấu hình quyền pull thông qua cơ chế ACK/ACR được hỗ trợ hoặc `imagePullSecrets` thích hợp; không hardcode mật khẩu trong manifest.

Trong `application.properties` của ví dụ Spring Boot:

```properties
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

Ứng dụng phải có `spring-boot-starter-actuator`. Đảm bảo thời gian graceful shutdown không vượt ngân sách dừng Pod và health endpoint chỉ được truy cập trong phạm vi được phép. Nếu database tạm lỗi, **readiness** có thể báo Pod chưa nhận traffic; **liveness** nên phản ánh khả năng sống của tiến trình, tránh phụ thuộc chặt vào database khiến mọi replica bị khởi động lại đồng loạt. `startupProbe` tạo cửa sổ cho ứng dụng khởi động chậm.

Với ECS không dùng Kubernetes, vẫn tái sử dụng image và các nguyên tắc tương tự: hạn chế quyền OS, giới hạn tài nguyên, xử lý SIGTERM, health check tại load balancer và giám sát logs/metrics. Quy trình deploy khác, nhưng **artifact không cần build lại theo môi trường**.

## 7. Tối ưu có số đo: kích thước, thời gian và chi phí

Trước khi tối ưu, thiết lập baseline cho **cùng workload**: dung lượng image kéo xuống node, thời gian từ Pod start đến readiness, p50/p95 latency, throughput, CPU, RSS/working set, GC pause, heap sử dụng, tỉ lệ OOMKill và số lần restart. Theo dõi chi phí ECS/ACK, mạng và ACR khi tăng số replica hoặc tần suất triển khai.

| Kỹ thuật | Lợi ích kỳ vọng | Đánh đổi/cách đo |
| --- | --- | --- |
| Multi-stage + runtime JRE | Giảm kích thước so với image chứa Maven/JDK đầy đủ | Đo dung lượng nén, tốc độ pull và khả năng debug |
| Spring Boot layered JAR | Cho phép cache dependency riêng với application code | Kiểm tra hỗ trợ của phiên bản Spring Boot và Dockerfile |
| Base image nhỏ hoặc `jlink` | Có thể giảm MB và surface của hệ điều hành/JDK | Kiểm thử CA, font, timezone, module, JNI, diagnostic |
| JVM heap theo giới hạn container | Tránh heap chiếm hết RAM Pod | Đo heap, native memory, GC và OOMKill |
| AOT cache/CDS, class loading tuning | Có thể giảm thời gian startup | Phụ thuộc phiên bản Java và framework; benchmark mới quyết định |
| Nhiều replica + autoscaling | Tăng năng lực tải và khả năng chịu lỗi | Resource requests, HPA, quota và chi phí phát sinh |

### 7.1. Tách layer Spring Boot

Spring Boot hỗ trợ đóng JAR theo layer. Với các phiên bản có `jarmode=tools` và `spring-boot-jarmode-tools`, có thể kiểm tra:

```bash
java -Djarmode=tools -jar target/app.jar list-layers
java -Djarmode=tools -jar target/app.jar extract --layers --destination extracted
```

Sau đó, trong Dockerfile nhiều stage, lần lượt copy các thư mục dependency, Spring Boot loader, snapshot dependency và application vào các layer độc lập theo hướng dẫn **đúng phiên bản Spring Boot** đang dùng. Lợi ích chính là cache/pull; việc chia layer **không tự động** làm giảm heap hay latency. Với phiên bản Boot cũ, cú pháp jarmode và cơ chế extract có thể khác.

### 7.2. Buildpacks và Jib

Nếu không muốn tự bảo trì Dockerfile, cân nhắc:

- **Cloud Native Buildpacks:** `./mvnw spring-boot:build-image` (với plugin Spring Boot tương ứng) để tạo image theo buildpack, bao gồm quy trình xác định runtime. Kiểm tra builder/run image, hỗ trợ kiến trúc và khả năng cập nhật base.
- **Jib:** plugin Maven/Gradle tạo image theo lớp mà không cần viết Dockerfile, thuận tiện trong pipeline, nhưng vẫn phải quản lý base image, credential và scan.

Không đổi công cụ chỉ vì một con số dung lượng đẹp hơn. Chọn dựa trên mức kiểm soát cần thiết, khả năng kiểm toán, thời gian build, cold start, policy bảo mật và năng lực vận hành của nhóm.

### 7.3. Bộ nhớ và hành vi JVM trong container

Nếu Pod có limit 1 GiB, heap ở mức 65% chỉ cho JVM khoảng 0,65 GiB, **không** giới hạn tổng bộ nhớ tiến trình ở mức đó. Còn metaspace, thread stacks, direct buffers, code cache, TLS/JNI và Java agent. Vì vậy:

1. Đặt requests/limits theo profile tải đo được; đừng đặt request quá thấp để tránh scheduling quá tải.
2. So sánh `MaxRAMPercentage` với cấu hình `-Xmx` cố định khi workload có yêu cầu bộ nhớ rõ; tránh cùng lúc đặt các cờ mâu thuẫn.
3. Giám sát heap và **RSS/native memory** cùng lúc; OOMKilled có thể xuất hiện khi heap vẫn chưa đầy.
4. Theo dõi GC, latency và startup trên đúng cấu hình CPU/memory của ECS/ACK; CPU quota thấp có thể kéo dài khởi động.

## 8. Bảo mật chuỗi cung ứng và vận hành

Image sản xuất đi qua nhiều hệ thống: mã nguồn, CI, registry, node ACK và dịch vụ phụ thuộc. Một checklist có thể kiểm chứng:

1. **Nguồn gốc:** commit, phiên bản JDK/base, Maven dependency và digest image được lưu cùng bản phát hành; tag có quy tắc rõ.
2. **Quét và cập nhật:** tạo SBOM, quét CVE của OS/JDK/dependency, phân loại mức rủi ro, rebuild khi base nhận bản vá; ưu tiên khả năng trace đến bản sửa.
3. **Quyền tối thiểu:** image chạy UID không root; ACK có `allowPrivilegeEscalation: false` và filesystem chỉ đọc nếu ứng dụng hỗ trợ; RAM chỉ có quyền cần thiết.
4. **Quản lý secret:** dùng cơ chế Secret/KMS và danh tính workload phù hợp; không đưa AccessKey vào `application.properties`, source code, Docker build args hay log.
5. **Chữ ký và triển khai:** cân nhắc ký image/attestation, kiểm tra chữ ký ở admission hoặc pipeline; chốt digest được triển khai.
6. **Mạng và dữ liệu:** kết nối ACR/ACK/ECS và database qua VPC/private endpoint nếu phù hợp; TLS cho kết nối cần bảo vệ; giới hạn Security Group/NetworkPolicy.
7. **Quan sát và khôi phục:** log cấu trúc ra stdout, metrics/traces có nhãn release, cảnh báo OOM/restart/5xx và cơ chế rollback về digest đã chạy tốt.

Trong Alibaba Cloud, ACR cung cấp nơi lưu image; ACK thực thi workload; RAM/VPC điều khiển danh tính và mạng; CloudMonitor và dịch vụ log tương ứng hỗ trợ giám sát. Cần thiết lập quyền, vùng và chi phí theo từng môi trường thay vì áp dụng nguyên trạng ví dụ học tập.

## 9. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Java build mới hơn Java runtime | Đọc `java -version` ở build/runtime; kiểm tra `maven.compiler.release` |
| `exec format error` khi khởi chạy | Image/nền tảng CPU không tương thích | Kiểm tra `docker buildx imagetools inspect` và node architecture |
| `ImagePullBackOff` trên ACK | Sai tên repository/digest, thiếu quyền hoặc không tới được ACR | Kiểm tra Pod events, registry endpoint, credential và mạng |
| `CrashLoopBackOff` | Lỗi khởi động, thiếu config/Secret hoặc probe quá gắt | `kubectl logs`, `kubectl describe pod`, startup probe |
| `OOMKilled` dù heap chưa đầy | Tổng RAM gồm heap + native + agent vượt limit | Đối chiếu memory limit, RSS, GC, direct memory, thread count |
| `Permission denied` khi ghi file | Non-root hoặc read-only filesystem | Chuyển dữ liệu tạm sang `/tmp`/volume, cấp quyền chính xác |
| TLS/driver/native library lỗi | CA, JDK distro, `glibc`/`musl` hoặc kiến trúc không tương thích | So sánh runtime base, certificate store, phụ thuộc JNI |
| Kích thước image vẫn lớn | Copy toàn bộ build context, nhiều artifacts hoặc image chứa JDK | Kiểm tra `docker history`, multi-stage và `.dockerignore` |
| `docker login` được nhưng push bị từ chối | Sai quyền RAM/repository hoặc dùng credential sai | Kiểm tra chính sách ACR, namespace, repository và quyền push |

Khi xử lý sự cố, ưu tiên dữ liệu từ **chính digest đang chạy**: image ID, phiên bản Java, Pod events, log, metrics, resource limits và bản phát hành. Không sửa nhanh production bằng `docker exec` rồi coi đó là bản vá lâu dài; thay đổi phải được đưa lại vào source/build để có thể lặp lại.

## 10. Bài tập thực hành và tiêu chí nghiệm thu

**Yêu cầu:** xây dựng REST API có `GET /hello` và Actuator health, chạy trên một máy có Docker, sau đó đưa image lên ACR và triển khai thử lên namespace riêng của ACK. Nếu chưa có tài khoản Alibaba Cloud, hoàn thành các bước local và chuẩn bị manifest/biến môi trường để triển khai sau.

1. Cấu hình Maven để phát hành JAR Java 21 có tên `app.jar`, chạy `./mvnw verify` thành công.
2. Build Dockerfile hai stage; ghi lại image digest, size và `java -version` của base runtime. Kiểm tra image không chứa mã nguồn, Maven hoặc bí mật.
3. Chạy container với UID 10001, filesystem chỉ đọc, mount `/tmp`, `--memory=1g`; gọi `/hello` và readiness thành công.
4. Push một tag theo commit lên ACR; ghi digest trả về. Triển khai lên ACK bằng đúng digest, đặt ít nhất hai replica và probes.
5. Tạo một kịch bản gây lỗi cấu hình để chứng minh readiness không nhận traffic; khôi phục cấu hình và theo dõi Pod trở lại Ready.
6. Đo cold start, RSS, latency và số lần restart. Thử thêm layered JAR hoặc base nhỏ hơn, so sánh kết quả trước khi quyết định thay đổi.

**Đạt yêu cầu** khi có thể chỉ ra cùng một image digest từ registry đến Pod; container không chạy root; API và health endpoint hoạt động; Pod sẵn sàng sau startup; ứng dụng nhận SIGTERM và dừng có kiểm soát; log/metrics đủ để tìm nguyên nhân nếu thất bại. Kết quả đo và giới hạn thực tế phải được ghi lại, không suy từ mẫu minh họa.

## Tài liệu tham khảo

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — vòng đời và điều khoản hỗ trợ/cấp phép theo phiên bản.
- [Eclipse Temurin Docker Official Image](https://hub.docker.com/_/eclipse-temurin) — danh sách tag, distribution và kiến trúc hỗ trợ.
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — tách build/runtime và giảm nội dung image cuối.
- [Spring Boot: Dockerfiles](https://docs.spring.io/spring-boot/reference/packaging/container-images/dockerfiles.html) — layered JAR và `jarmode=tools`.
- [Alibaba Cloud: Push and pull images using ACR Enterprise Edition](https://www.alibabacloud.com/help/en/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images) — quy trình login, tag và push/pull.
- [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/) — hành vi của ba loại health probe.
