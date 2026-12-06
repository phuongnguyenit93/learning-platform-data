# Đóng gói ứng dụng, runtime image và cấu hình triển khai riêng biệt

## 1. Ba thành phần cần tách rõ

Một ứng dụng Java có thể được triển khai nhất quán qua development, staging và production khi tách ba thành phần:

1. **Application artifact:** mã ứng dụng đã build, ví dụ JAR/WAR và dependency được đóng gói hoặc phân phối kèm.
2. **Runtime image:** môi trường thực thi gồm JVM, các module JDK cần thiết, thư viện hệ điều hành và cấu trúc filesystem cần cho process.
3. **Deployment configuration:** giá trị phụ thuộc môi trường như endpoint, feature flag, giới hạn kết nối, JVM options, resource limits, secret và probe.

Ba thành phần có vòng đời khác nhau. Application artifact thay đổi khi phát hành phiên bản ứng dụng. Runtime image thay đổi khi nâng JDK, OS base hoặc native library. Deployment configuration thay đổi khi môi trường, hạ tầng hoặc chính sách vận hành thay đổi.

Nếu trộn chúng vào một image duy nhất, mỗi thay đổi endpoint hoặc secret có thể buộc build lại image; nếu build artifact khác nhau cho từng môi trường, việc chứng minh staging đã chạy đúng binary sẽ khó hơn. Phân tách giúp build một lần, kiểm thử artifact đó rồi promote cùng artifact qua các môi trường bằng cấu hình tương ứng.

Mục tiêu là làm rõ ứng dụng nào đang chạy, runtime nào thực thi nó và cấu hình nào đang điều khiển instance đó.

## 2. Mô hình triển khai

~~~mermaid
flowchart TD
    A[Source code va dependency] --> B[Build pipeline]
    B --> C[Application artifact]
    R[JDK va OS base] --> S[Runtime image]
    C --> I[Container image]
    S --> I
    I --> D[Registry: immutable image digest]
    D --> E[Deployment manifest]
    F[Environment config] --> E
    G[Secrets manager] --> E
    E --> H[Container process]
    H --> J[JVM + application]
~~~

Sơ đồ mô tả luồng phổ biến: build tạo application artifact; runtime image cung cấp JVM; hai phần được đóng gói thành container image; deployment manifest tham chiếu image digest và gắn cấu hình môi trường khi tạo container.

Một số hệ thống đóng gói JAR trong image runtime; hệ thống khác phân phối artifact và runtime image riêng rồi kết hợp ở bước triển khai. Dù chọn cách nào, cần xác định rõ version và nguồn gốc của từng thành phần.

## 3. Application artifact

Application artifact là đầu ra có version của quá trình build. Với Java, nó thường là:

- Executable JAR chứa ứng dụng và dependency.
- JAR ứng dụng cùng thư mục dependency riêng.
- WAR triển khai trong servlet container.
- Nhiều module/JAR chạy trên module path.

Artifact nên được tạo từ source revision và dependency lock/version xác định. Một artifact có thể được kiểm thử ở nhiều môi trường mà không thay đổi bytecode chỉ để đổi endpoint hoặc secret.

### 3.1. Dependency và reproducible build

Build cần khóa:

- Phiên bản JDK/compiler.
- Phiên bản plugin và build tool.
- Phiên bản dependency.
- Các repository nguồn dependency.
- Build flags và profile ảnh hưởng bytecode.
- Source revision và các bước generate code.

Maven/Gradle lock hoặc dependency verification giúp giảm khả năng cùng source nhưng lấy dependency khác nhau giữa hai lần build. Với Maven, có thể dùng dependency management và plugin versions được pin; với Gradle, có thể bật dependency locking và verification.

Không nên để build production phụ thuộc vào version động như `1.+`, `LATEST` hoặc artifact snapshot không được kiểm soát.

### 3.2. Không nhúng cấu hình môi trường vào artifact

Các giá trị như hostname database, URL service, tenant identifier, feature flag và secret thường khác giữa môi trường. Không nên compile các giá trị này vào source hoặc resource mặc định nếu chúng cần thay đổi khi triển khai.

Ví dụ, artifact có thể chứa tên thuộc tính `database.url`, nhưng giá trị thực được cấp khi container chạy.

Một số thông tin có thể là build-time configuration nếu thực sự làm thay đổi artifact, chẳng hạn protocol generation hoặc feature compile-time. Cần phân biệt rõ với deployment configuration và ghi nhận trong provenance.

### 3.3. Kiểm tra artifact

~~~bash
jar tf app.jar
sha256sum app.jar
~~~

Trên Windows có thể dùng `Get-FileHash app.jar -Algorithm SHA256`. Hash giúp nhận diện nội dung artifact, nhưng cần lưu cùng metadata build để biết hash thuộc source revision và pipeline run nào.

Kiểm tra:

- Main class/manifest hoặc module entry point.
- Dependency có đủ và đúng version.
- Resource bắt buộc có trong artifact.
- Không có secret hoặc file cấu hình production bị đóng gói nhầm.
- License/SBOM và security scan đã được xử lý theo pipeline.

## 4. Runtime image

Runtime image cung cấp môi trường mà JVM và ứng dụng cần để chạy:

- JVM executable và runtime libraries.
- Các module JDK cần thiết.
- Native library và thư viện OS tương thích.
- CA certificates, timezone/locale data nếu cần.
- Thư mục làm việc, user/group và cấu trúc filesystem.

Runtime image có thể là JDK đầy đủ, runtime image tạo bằng `jlink`, hoặc một container base đã chuẩn hóa. Chọn theo yêu cầu diagnostics, module compatibility, native dependency và footprint.

### 4.1. Tách runtime build khỏi application build

Runtime image nên có version rõ ràng, ví dụ gắn JDK vendor, update, OS base và architecture. Khi nâng JDK security update, có thể rebuild runtime image rồi đóng gói cùng application artifact đã được xác nhận tương thích.

Không nên coi `latest` là version có thể tái lập. Tag dễ đọc hữu ích, nhưng triển khai production nên pin image digest để biết chính xác bytes đang chạy.

### 4.2. JDK đầy đủ hay jlink runtime?

JDK đầy đủ thuận tiện cho diagnostics và có nhiều module. Runtime image từ `jlink` nhỏ hơn khi chỉ giữ module cần thiết, nhưng phải xác minh reflection, ServiceLoader, TLS provider, locale, JMX/JFR và native integration.

Nếu runtime image tối giản không có `jcmd` hoặc `jfr`, phải có kế hoạch diagnostics tương thích. Không bỏ công cụ chỉ để giảm image size rồi mất khả năng điều tra incident.

## 5. Container image kết hợp artifact và runtime

Một Dockerfile multi-stage có thể build ứng dụng ở stage đầu và chỉ copy artifact vào runtime stage:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./mvnw -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Ví dụ chỉ minh họa cấu trúc. Cần xác nhận tag base image thực sự tồn tại, JDK/JRE tương thích, dependency được đóng gói đúng, và final image có các thư viện OS mà ứng dụng cần.

### 5.1. Build once, promote many

Pipeline có thể:

1. Build artifact từ source revision.
2. Chạy unit/integration tests.
3. Đóng gói container image.
4. Quét image và tạo SBOM/provenance.
5. Push image với tag version và lấy digest.
6. Triển khai cùng digest đó lên staging.
7. Chạy smoke, integration và performance checks.
8. Promote đúng digest đó lên production với deployment configuration production.

Không build lại image chỉ để đổi URL hoặc secret của production. Nếu cần sửa code hoặc dependency, tạo artifact/image version mới và chạy lại các bước kiểm thử.

### 5.2. Tag và digest

Tag như `orders-api:2.4.1` giúp con người nhận biết release. Tag có thể bị ghi đè tùy registry policy. Digest như `sha256:...` định danh nội dung image bất biến.

Deployment nên tham chiếu digest hoặc bảo đảm registry enforce immutable tag. Khi rollback, có thể quay lại digest trước đó cùng cấu hình tương thích.

## 6. Deployment configuration

Deployment configuration gồm các giá trị được cấp khi chạy. Ví dụ:

| Nhóm | Ví dụ | Nơi quản lý phù hợp |
|---|---|---|
| Application settings | Feature flag, timeout, batch size | ConfigMap/config service |
| Connection endpoints | DB host, broker URL, API base URL | ConfigMap hoặc service discovery |
| Credentials | Password, API token, private key | Secret manager/Kubernetes Secret |
| JVM options | Heap percentage, GC logging, JFR options | Container args/env hoặc deployment template |
| Resource limits | CPU, memory, ephemeral storage | Deployment manifest/orchestrator |
| Probes | Startup/readiness/liveness path và timing | Deployment manifest |
| Scaling | Replica count, autoscaling thresholds | Deployment/HPA configuration |

Cấu hình phải có schema, kiểu dữ liệu, giá trị mặc định an toàn và validation lúc khởi động. Không nên âm thầm thay giá trị sai bằng default khiến ứng dụng kết nối nhầm môi trường.

### 6.1. Environment variables

Environment variables là cách phổ biến để truyền cấu hình cho container:

~~~bash
APP_ENV=production
DATABASE_URL=jdbc:postgresql://db.internal:5432/orders
HTTP_PORT=8080
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65"
~~~

Ứng dụng có thể đọc bằng:

~~~java
String environment = System.getenv("APP_ENV");
String databaseUrl = System.getenv("DATABASE_URL");
String port = System.getenv().getOrDefault("HTTP_PORT", "8080");
~~~

Environment variables phù hợp với giá trị nhỏ và đơn giản. Với cấu hình lớn, cấu trúc phức tạp hoặc secret cần file permission/rotation, file mount hoặc secret manager client có thể phù hợp hơn.

Environment variables được chụp tại thời điểm process tạo. Thay đổi ConfigMap/Secret được map thành env thường cần tạo lại container/pod để process nhận giá trị mới.

### 6.2. File configuration

Ứng dụng có thể đọc cấu hình từ file được mount:

~~~bash
java -Dapp.config=/etc/orders/application.yaml -jar app.jar
~~~

File path là một phần của deployment contract. Cần bảo đảm:

- File tồn tại trước khi JVM khởi động.
- User của process có quyền đọc.
- Cấu hình đúng format/schema.
- File không bị ghi đè bởi default resource trong JAR ngoài ý muốn.
- Secret file có permission phù hợp.

Không nên ghi secret vào image layer hoặc commit file cấu hình production vào repository.

## 7. Thứ tự ưu tiên cấu hình

Ứng dụng thường nhận cấu hình từ nhiều nguồn: default trong artifact, file mount, environment variables, command-line arguments và configuration service.

Một thứ tự minh họa:

1. Default không nhạy cảm được đóng gói cùng ứng dụng.
2. File cấu hình theo môi trường.
3. Environment variables.
4. Command-line override.
5. Configuration service có chính sách rõ ràng.

Đây không phải thứ tự bắt buộc của Java. Framework có precedence riêng; ví dụ Spring Boot có quy tắc property source cụ thể. Phải ghi rõ thứ tự thật của ứng dụng và tránh hai nguồn cùng điều khiển một giá trị mà không biết nguồn nào thắng.

### 7.1. Validate trước khi readiness

Lúc startup, ứng dụng nên:

- Parse cấu hình.
- Kiểm tra required fields.
- Kiểm tra range và kiểu dữ liệu.
- Xác minh file/secret bắt buộc có thể đọc.
- Kiểm tra endpoint format và protocol.
- Không in secret ra log khi báo lỗi.

Nếu cấu hình sai, fail fast với thông báo chỉ rõ tên thuộc tính và nguyên nhân không nhạy cảm. Không ghi giá trị password/token trong exception message.

## 8. Secret management

Secret gồm database password, API token, private key, signing key và credential khác. Chúng cần vòng đời và kiểm soát truy cập riêng.

### 8.1. Không đưa secret vào image

Không:

- Commit secret vào Git.
- Đặt secret trong Dockerfile `ENV` hoặc `ARG`.
- Copy `.env` production vào image.
- Đưa secret vào build log hoặc command line có thể bị ghi lại.
- Ghi secret trong application startup log.

Docker build secret mount có thể dùng để cấp credential tạm thời cho bước build cần truy cập private repository. Secret đó không nên được copy vào final image hoặc lưu trong layer.

### 8.2. Kubernetes Secret

Kubernetes Secret cung cấp dữ liệu nhạy cảm cho pod thông qua env hoặc volume mount. Base64 trong manifest chỉ là encoding, không phải encryption.

Ví dụ minh họa:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
type: Opaque
stringData:
  username: orders_app
  password: replace-through-secret-management
~~~

Trong môi trường thật, quản lý giá trị bằng secret manager hoặc quy trình triển khai bảo mật. Cấu hình encryption at rest cho datastore, RBAC tối thiểu, audit và rotation. Không đưa password thật vào file manifest được commit.

Pod có thể mount secret thành file:

~~~yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
containers:
  - name: orders
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/orders-db
        readOnly: true
~~~

Đoạn YAML trên là phần minh họa trong Pod/Deployment spec; phải đặt đúng cấp cấu trúc khi tích hợp.

### 8.3. Rotation

Rotation secret cần phối hợp giữa nguồn cấp và ứng dụng:

- Secret mới được phát hành.
- Ứng dụng hoặc connection pool được cập nhật.
- Kết nối cũ được thay thế theo chính sách.
- Credential cũ bị thu hồi sau khi xác nhận.

Nếu secret chỉ được đọc một lần lúc startup, cập nhật file không tự làm ứng dụng dùng credential mới. Cần restart/rollout hoặc triển khai cơ chế reload an toàn.

## 9. JVM options là deployment configuration

JVM options thường khác theo môi trường và resource limit. Tránh đóng cứng toàn bộ flags trong artifact.

Ví dụ:

~~~bash
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65 -Xlog:gc*:file=/var/log/orders/gc.log:time,uptime,level,tags"
~~~

Các nhóm cấu hình thường gặp:

- Heap sizing: `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage`.
- GC: collector và logging flags.
- JFR: recording startup hoặc runtime.
- System properties: `-Dapp.config=...`.
- TLS/truststore: đường dẫn và loại store; secret material phải được bảo vệ.
- Thread/processor tuning: chỉ sau khi đo workload và container quota.

`JAVA_TOOL_OPTIONS` được JVM đọc tự động trong nhiều launcher scenario. Một số wrapper hoặc nền tảng có cơ chế khác như `JDK_JAVA_OPTIONS`; kiểm tra đúng JDK và launcher để tránh truyền flags trùng hoặc không được nhận.

Không dùng cùng một heap percentage cho mọi container nếu memory limit khác nhau mà chưa xác minh headroom. Tổng process memory còn gồm Metaspace, thread stacks, direct buffers, code cache và native libraries.

## 10. Kubernetes: tách image khỏi cấu hình môi trường

Một Deployment tham chiếu image và cấp ConfigMap/Secret khi tạo Pod:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders-api@sha256:replace-with-image-digest
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-api-config-v3
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
~~~

Digest và tên ConfigMap ở ví dụ là placeholder. Trong triển khai thật, pipeline thay bằng digest đã build và tên config versioned đã được tạo/kiểm tra. Request/limit phải dựa trên đo đạc ứng dụng.

### 10.1. ConfigMap

ConfigMap dành cho cấu hình không bí mật:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v3
data:
  APP_ENV: production
  HTTP_PORT: "8080"
  DATABASE_URL: jdbc:postgresql://orders-db:5432/orders
  REQUEST_TIMEOUT_MS: "2500"
~~~

Không đặt password, token hoặc private key trong ConfigMap. ConfigMap có thể được dùng qua env hoặc volume. Cách cập nhật và thời điểm ứng dụng nhận cấu hình phụ thuộc phương thức mount và cơ chế reload.

### 10.2. Config versioning và rollout

Nếu dùng ConfigMap cùng tên và sửa nội dung, cần bảo đảm pod được rollout khi cấu hình thay đổi. Một cách là đặt version/hash vào tên ConfigMap hoặc annotation Pod template.

Ví dụ chiến lược:

- Tạo `orders-api-config-v4`.
- Cập nhật Deployment tham chiếu v4.
- Theo dõi rollout và readiness.
- Rollback Deployment về v3 nếu có lỗi.
- Xóa config cũ khi không còn pod tham chiếu.

Versioning làm cấu hình dễ audit và rollback hơn. Với secret, áp dụng cơ chế version/rotation phù hợp của secret manager.

## 11. Probe và lifecycle là cấu hình triển khai

Readiness/liveness/startup probe là policy của deployment, nhưng endpoint được ứng dụng cung cấp.

- **Startup probe:** cho ứng dụng đủ thời gian khởi động trước khi liveness/readiness được đánh giá theo cấu hình.
- **Readiness probe:** xác định instance có thể nhận traffic.
- **Liveness probe:** xác định process cần được restart khi không còn hoạt động đúng.

Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /health/ready
    port: http
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /health/live
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

Không dùng cùng một endpoint cho mọi probe nếu semantics khác nhau. Liveness không nên fail chỉ vì database tạm thời không truy cập được nếu restart không thể khắc phục lỗi đó; readiness có thể phản ánh dependency bắt buộc để tránh gửi traffic tới instance chưa phục vụ được.

### 11.1. Graceful shutdown

Khi orchestrator dừng container, ứng dụng cần nhận signal, ngừng nhận request mới, hoàn tất hoặc hủy request đang chạy và đóng resource trong giới hạn termination grace period.

Kiểm tra:

- Java process có nhận SIGTERM qua entrypoint đúng không.
- PID 1 có chuyển signal tới JVM không.
- HTTP server ngừng nhận request mới.
- Executor/consumer dừng có timeout.
- Connection pool và telemetry exporter được đóng.
- Shutdown hook không chờ vô hạn.

Dùng exec-form ENTRYPOINT trong Docker thường giúp JVM trở thành process nhận signal trực tiếp. Nếu dùng shell wrapper, script nên `exec` Java thay vì để shell giữ vai trò process chính.

## 12. Filesystem, user và quyền

Runtime image và deployment config cần thống nhất các đường dẫn:

| Đường dẫn | Nội dung | Quyền mong muốn |
|---|---|---|
| `/app` | Application artifact | Read-only sau khi build |
| `/etc/orders` | Config mount | Read-only |
| `/var/run/secrets` | Secret mount | Read-only, quyền tối thiểu |
| `/var/log/orders` | Log nếu ghi file | Chỉ ghi nếu thực sự cần |
| `/tmp` | Temporary files | Writable theo giới hạn |
| `/var/lib/orders` | Data cần giữ qua restart nếu có | Persistent volume khi cần |

Nhiều container ghi log ra stdout/stderr để runtime thu thập. Nếu ứng dụng ghi file, phải cấp writable volume và có rotation/retention; tránh ghi log vào filesystem layer của container.

Chạy non-root và read-only root filesystem khi ứng dụng hỗ trợ. Cấp writable mount riêng cho temp, dump hoặc data cần thiết.

## 13. Observability và diagnostics

Tách runtime/config không có nghĩa loại bỏ khả năng quan sát. Cần thiết kế các đường dẫn và quyền để thu thập:

- Application logs và startup markers.
- GC logs.
- Thread dump khi có starvation/deadlock.
- Heap dump khi OOME.
- JFR recording để phân tích CPU, allocation, lock và I/O.
- JVM metrics và process/container memory.

Nếu runtime image tối giản không có `jcmd`, có thể dùng diagnostics image hoặc quy trình hỗ trợ attach tương thích. Kiểm tra PID namespace, user, filesystem permissions và JDK build.

Không ghi secret vào log hoặc metric label. Các giá trị config có thể xuất hiện trong process arguments hoặc environment inspection; hạn chế quyền truy cập và tránh truyền credential qua command line.

## 14. Promotion, rollback và truy vết

Một release có thể được mô tả bằng bộ ba:

- Application/container image digest.
- Runtime base/JDK version và image digest.
- Deployment configuration version hoặc hash.

Khi promotion staging lên production, giữ nguyên image digest và thay configuration reference theo môi trường. Ghi lại manifest đã áp dụng để biết chính xác cấu hình của từng release.

Rollback cần khôi phục cả image và cấu hình tương thích. Nếu schema database đã migration theo hướng không tương thích ngược, rollback image cũ có thể không đủ; deployment plan phải xét cả migration và external state.

### 14.1. Release manifest

Metadata release có thể ghi:

~~~yaml
release:
  applicationVersion: "2.4.1"
  imageDigest: "sha256:..."
  runtime:
    vendor: "Eclipse Temurin"
    javaVersion: "21"
    baseImageDigest: "sha256:..."
  configuration:
    configVersion: "orders-api-config-v3"
    secretVersion: "orders-db-credentials-v7"
  sourceRevision: "git-commit-id"
~~~

Đây là ví dụ manifest truy vết; không lưu giá trị secret thật trong file này. Chỉ lưu identifier/version do secret manager cấp.

## 15. Quy trình đóng gói và triển khai có thể lặp lại

1. Khóa JDK, build tool và dependency versions.
2. Build application artifact một lần từ source revision.
3. Chạy unit, integration và security tests.
4. Tạo runtime image đã chọn, kiểm tra module/native dependency.
5. Đóng gói container image và quét thành phần.
6. Push image, lưu digest, SBOM và build provenance.
7. Tạo deployment config riêng cho dev/staging/prod.
8. Cấp secret qua secret manager, không đưa vào image.
9. Deploy cùng digest lên staging, kiểm tra startup/readiness và smoke tests.
10. Promote đúng digest lên production cùng config version production.
11. Theo dõi metrics, logs, GC/JFR khi cần.
12. Lưu release manifest và chuẩn bị rollback image/config.

~~~mermaid
flowchart TD
    A[Source revision] --> B[Build artifact]
    B --> C[Test va scan]
    C --> D[Package runtime + app image]
    D --> E[Push image va pin digest]
    E --> F[Deploy staging + config staging]
    F --> G[Smoke va release checks]
    G --> H{Dat tieu chi?}
    H -->|Khong| I[Fix hoac rollback]
    H -->|Co| J[Promote cung digest + config production]
    J --> K[Observe va record release]
~~~

## 16. Lỗi thường gặp khi tách artifact, runtime và config

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Staging chạy, production fail | Config/schema/secret hoặc permission khác | So sánh config version và startup validation |
| Pod dùng image cũ | Tag mutable hoặc manifest chưa cập nhật digest | Inspect imageID và rollout history |
| JVM không nhận JVM flags | Biến môi trường sai tên, launcher không truyền hoặc quoting sai | Process command line, startup log, JDK docs |
| Secret mới nhưng app vẫn dùng credential cũ | Env chỉ đọc lúc process start hoặc app không reload file | Pod restart, secret mount và reload mechanism |
| ConfigMap sửa nhưng pod không rollout | Không có checksum/version trong Pod template | Deployment diff và config reference |
| App không đọc được config | Mount path/user/permission hoặc file format | Container filesystem và validation error |
| Container thoát ngay khi deploy | Entrypoint sai, JVM không tìm thấy JAR hoặc thiếu module | Container logs, command, runtime module list |
| SIGTERM không dừng JVM đúng | Shell wrapper không chuyển signal hoặc shutdown hook treo | PID 1, termination logs, grace period |
| Runtime image nhỏ nhưng diagnostics thiếu | Đã bỏ jcmd/JFR/JMX module hoặc tool | Runtime module list và diagnostics procedure |
| Rollback image nhưng vẫn lỗi | Config/schema/secret đã đổi không tương thích | Release manifest, migration và config history |

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi môi trường cần build một JAR riêng | Thường có thể promote cùng artifact và thay deployment config |
| Runtime image chính là application artifact | Runtime cung cấp JVM/module/OS libraries; application artifact chứa code ứng dụng |
| ConfigMap phù hợp để lưu password | ConfigMap dành cho dữ liệu không bí mật; dùng Secret/secret manager |
| Base64 trong Kubernetes Secret là mã hóa | Base64 chỉ là encoding; cần encryption at rest và RBAC |
| Đổi environment variable trong Pod làm process tự nhận giá trị mới | Process thường chỉ nhận env khi được tạo; cần restart/rollout |
| Image tag version luôn bất biến | Registry có thể cho phép ghi đè tag; digest định danh nội dung |
| JVM flags nên compile vào JAR | Nhiều flags phụ thuộc resource limit và môi trường, nên là deployment configuration |
| Minimal runtime luôn tốt hơn | Cần cân bằng size, module compatibility, diagnostics và native dependency |
| Readiness và liveness có cùng mục đích | Readiness điều khiển traffic; liveness điều khiển restart |
| Rollback chỉ cần đổi image tag | Cần khôi phục cấu hình tương thích và xem xét migration/external state |

## 18. Tự kiểm tra kiến thức

1. Phân biệt application artifact, runtime image và deployment configuration.
2. Vì sao build once, promote many giúp tăng khả năng truy vết release?
3. Những yếu tố nào cần khóa để build artifact có thể tái lập?
4. Khi nào nên dùng JDK đầy đủ và khi nào cân nhắc jlink runtime?
5. Vì sao endpoint và secret không nên nhúng vào application image?
6. Phân biệt ConfigMap và Secret; base64 có bảo vệ secret không?
7. Environment variables và mounted config file có lifecycle cập nhật khác nhau thế nào?
8. Vì sao cần pin image digest thay vì chỉ dùng mutable tag?
9. JVM options nên được cấp từ đâu và cần tính headroom bộ nhớ thế nào?
10. Readiness, liveness và startup probe khác nhau ra sao?
11. Thiết kế graceful shutdown cho JVM trong container như thế nào?
12. Một release manifest cần lưu những thông tin gì để rollback và audit?

## 19. Ghi nhớ

Đóng gói Java nên tách application artifact, runtime image và deployment configuration. Artifact được build và kiểm thử một lần; runtime image xác định JDK/module/OS libraries; deployment config cung cấp endpoint, JVM options, resource limits, probes và secret theo môi trường. Giữ image bất biến bằng digest, cấp secret qua secret manager hoặc Secret có RBAC/encryption phù hợp, validate cấu hình trước readiness và ghi lại config version. Kiểm thử final image, signal handling, diagnostics và resource limits. Khi promotion hoặc rollback, truy vết cả image digest, runtime version, config version và external state để biết chính xác instance đang chạy gì.
