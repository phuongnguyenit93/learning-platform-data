# Chuẩn bị image Java chạy bằng người dùng không đặc quyền

## Mục tiêu

Trong chương **Ứng dụng Java**, một ứng dụng chạy được ở máy phát triển chưa đủ để triển khai an toàn lên Kubernetes. Image cần chứa đúng Java runtime, file JAR có thể thực thi, các tệp có quyền truy cập phù hợp và cấu hình cho tiến trình **không chạy với UID 0 (root)**. Khi được đặt vào Pod, image còn phải đáp ứng các ràng buộc về filesystem, bộ nhớ, health check, logging và chính sách bảo mật.

Bài học gắn với phạm vi module Kubernetes: triển khai Pod/Deployment/Service theo **trạng thái mong muốn**, vận hành và khắc phục sự cố workload an toàn. Sau bài, bạn có thể:

- Giải thích vì sao cần user không đặc quyền ở **lớp image** và **lớp Pod securityContext**.
- Tạo Dockerfile nhiều giai đoạn (*multi-stage*) cho ứng dụng Java, chỉ đưa JRE và artifact cần thiết vào runtime image.
- Dùng UID/GID số rõ ràng, `COPY --chown` và quyền tệp tối thiểu để chạy ứng dụng không cần root.
- Kết hợp `runAsNonRoot`, `runAsUser`, `runAsGroup`, `allowPrivilegeEscalation: false`, `capabilities.drop`, `seccompProfile` và `readOnlyRootFilesystem`.
- Hiểu tương tác của JVM với cgroup memory limit, `JAVA_TOOL_OPTIONS`, thư mục tạm và volume chỉ ghi khi cần.
- Kiểm chứng image và Pod đang chạy bằng lệnh đọc, xử lý lỗi permission, probe, JAR, startup và OOM.
- Xây dựng quy trình build → scan → chạy thử → deploy → quan sát → xác minh mà không cấp quyền root để chữa lỗi tùy tiện.

## 1. Vì sao ứng dụng Java không nên chạy bằng root?

Theo mặc định, nhiều base image/container có thể khởi chạy tiến trình dưới UID 0 nếu Dockerfile không khai báo `USER` hoặc nền tảng không áp identity khác. UID 0 trong container **không hoàn toàn đồng nghĩa** với root không hạn chế trên host, vì còn namespaces, capabilities, seccomp và cấu hình runtime. Tuy nhiên, đặc quyền dư thừa có thể làm tăng hậu quả khi ứng dụng bị khai thác, nhất là nếu có mount nhạy cảm, quyền host hoặc cấu hình container lỏng lẻo.

```mermaid
flowchart LR
    A["Source Java / Maven"] --> B["Builder image có JDK"]
    B --> C["JAR đã đóng gói"]
    C --> D["Runtime image có JRE<br/>UID/GID 10001"]
    D --> E["Kubernetes Pod<br/>runAsNonRoot, readonly rootfs"]
    E --> F["Java process phục vụ<br/>trên cổng 8080"]
```

**Defense in depth** có nhiều lớp:

| Lớp | Biện pháp | Tác dụng |
| --- | --- | --- |
| Build | Multi-stage; chỉ copy artifact cần chạy | Giảm công cụ biên dịch và dữ liệu không cần thiết trong image cuối |
| Image | `USER 10001:10001` | Thiết lập mặc định tiến trình không chạy dưới root |
| Filesystem | `COPY --chown`, permission tối thiểu | Không cần root để đọc JAR/cấu hình |
| Pod | `runAsNonRoot: true`, `runAsUser`, `runAsGroup` | Yêu cầu Kubernetes chạy container với identity phù hợp |
| Runtime | `allowPrivilegeEscalation: false`, bỏ Linux capabilities | Hạn chế đường tăng đặc quyền bên trong container |
| Kernel | `seccompProfile: RuntimeDefault` | Giảm tập syscall có thể thực hiện theo profile của runtime |
| Root filesystem | `readOnlyRootFilesystem: true` | Giảm khả năng ghi thay đổi lên filesystem của image |
| Mạng và API | NetworkPolicy, ServiceAccount tối thiểu | Hạn chế lateral movement và API quyền rộng |

**Không có một thuộc tính đơn lẻ nào bảo đảm container “an toàn”.** User không root không ngăn được lỗ hổng trong thư viện, credential bị lộ, image giả mạo hoặc chính ứng dụng bị khai thác. Các biện pháp cần phối hợp với nhau.

### Đừng nhầm bốn loại danh tính

- **User bên trong container:** UID/GID của tiến trình Linux, do Dockerfile `USER` hoặc Pod `securityContext.runAsUser` quyết định.
- **Kubernetes ServiceAccount:** danh tính để Pod gọi Kubernetes API, được RBAC kiểm soát; nó **không phải** user Linux của tiến trình.
- **Người dùng CI/registry:** tài khoản đẩy image hoặc chạy pipeline; không quyết định UID của ứng dụng tại runtime.
- **Cloud/workload identity:** danh tính truy cập dịch vụ cloud, độc lập với việc tiến trình có UID 10001 hay không.

Một Java process không root vẫn có thể sở hữu token ServiceAccount với quyền Kubernetes API quá rộng. Nếu ứng dụng không cần gọi Kubernetes API, cân nhắc `automountServiceAccountToken: false` trong Pod spec.

## 2. Chuẩn bị ứng dụng trước khi đóng image

Một runtime image tốt phụ thuộc vào cách ứng dụng được đóng gói. Với một ứng dụng Java dạng executable JAR (ví dụ Spring Boot), cần xác nhận:

1. **Java version:** bytecode và thư viện tương thích JRE trong runtime image; ví dụ cả build và runtime dùng Java 21.
2. **JAR thực thi:** file có entry point/manifest và đóng gói dependencies phù hợp. Plain JAR thiếu dependencies có thể không chạy với `java -jar`.
3. **Cổng HTTP:** ứng dụng lắng nghe cổng không đặc quyền, ví dụ `8080`, trên `0.0.0.0` (không chỉ `127.0.0.1`) nếu cần Service truy cập từ Pod khác.
4. **Log:** ưu tiên stdout/stderr thay vì bắt buộc ghi vào `/var/log` trong container.
5. **Config và secrets:** nhận qua environment, ConfigMap/Secret volume hoặc dịch vụ quản lý bí mật, không hardcode vào JAR/image.
6. **Filesystem:** xác định rõ nơi bắt buộc ghi tạm, cache, upload, heap dump và data lâu dài.
7. **Health checks:** có endpoint phù hợp cho startup, liveness và readiness nếu ứng dụng cần nhận traffic qua Service.

### Cấu hình Maven để artifact có tên ổn định

Ví dụ Dockerfile ở phần sau giả định build tạo `target/app.jar`. Với một dự án Maven đã cấu hình tạo **executable JAR**, có thể đặt tên artifact:

```xml
<build>
    <finalName>app</finalName>
    <plugins>
        <!-- Với Spring Boot, bảo đảm plugin repackage được cấu hình
             theo parent/plugin management của dự án. -->
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

Đây là **đoạn cấu hình**, không phải toàn bộ `pom.xml`; dự án cần có dependencies, version/parent hoặc plugin configuration phù hợp. Hãy chạy build của dự án và xác nhận `target/app.jar` thực sự là JAR chạy được, không nhầm với `*-sources.jar`, `*-tests.jar` hoặc JAR không có manifest.

Nếu dự án dùng Gradle, artifact đa module hoặc Spring Boot layered JAR, cần điều chỉnh đường dẫn `COPY` và build stage thay vì giả định mọi project đều tạo `target/app.jar`.

## 3. Dockerfile multi-stage với runtime không root

Ví dụ dưới dùng Maven + Java 21 trong builder và chỉ dùng Java 21 JRE ở runtime. Các image tag được dùng làm **ví dụ cấu trúc**; trong quy trình production phải chọn phiên bản được tổ chức hỗ trợ, rà soát CVE và pin digest theo chính sách cung ứng phần mềm.

```dockerfile
# Stage 1: build JAR
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Tận dụng cache dependency, nếu dự án không có cấu trúc khác
COPY pom.xml ./
RUN mvn -B -ntp dependency:go-offline

COPY src ./src
RUN mvn -B -ntp package

# Stage 2: runtime image chỉ chứa JRE và artifact
FROM eclipse-temurin:21-jre-jammy AS runtime

# Các lệnh cần root chỉ chạy ở giai đoạn xây image
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /home/app --create-home \
       --shell /usr/sbin/nologin appuser \
    && mkdir -p /opt/app

WORKDIR /opt/app

# JAR thuộc về người dùng ứng dụng; không dùng chmod 777
COPY --from=build --chown=10001:10001 \
     /workspace/target/app.jar /opt/app/app.jar

ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0 -Djava.io.tmpdir=/tmp"

# Không có đặc quyền root ở runtime
USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
```

### 3.1. Giải thích từng lựa chọn

| Dòng cấu hình | Ý nghĩa | Rủi ro tránh được |
| --- | --- | --- |
| `FROM maven:... AS build` | Dùng image có JDK/Maven để biên dịch | Không phải đưa compiler, source và build tool vào image cuối |
| `FROM eclipse-temurin:21-jre-jammy` | Runtime chứa Java để chạy JAR | Giảm những thành phần không cần cho runtime so với JDK build image |
| `groupadd`/`useradd` | Tạo định danh Unix với UID/GID cố định | Dễ kiểm chứng, ổn định khi chạy với Kubernetes |
| `COPY --chown=10001:10001` | JAR thuộc user/group ứng dụng | Tránh phải dùng root hoặc `chmod 777` mới truy cập được artifact |
| `WORKDIR /opt/app` | Đường dẫn làm việc cố định | Không phụ thuộc thư mục hiện hành tùy runtime |
| `USER 10001:10001` | Chọn user không root ở image | Tránh tiến trình mặc định chạy UID 0 |
| `ENTRYPOINT ["java", ...]` | Chạy Java trực tiếp bằng exec form | Hỗ trợ truyền tín hiệu dừng tới tiến trình Java tốt hơn so với shell wrapper không `exec` |
| `EXPOSE 8080` | Metadata mô tả cổng ứng dụng | **Không** tự mở cổng hoặc bắt buộc ứng dụng lắng nghe 8080 |

Các lệnh `RUN` trong Dockerfile được thực thi ở thời điểm **build image**, trước khi chỉ thị `USER` đổi danh tính runtime. Điều đó không mâu thuẫn với yêu cầu “ứng dụng chạy không root”; quan trọng là **tiến trình cuối khi container start** và việc không cần root để hoạt động.

**Lưu ý:** builder ví dụ chỉ copy `pom.xml` và `src`. Dự án nhiều module, Maven wrapper, `.mvn`, resource sinh động hoặc private repository sẽ cần Dockerfile tương ứng. Không thêm credential repository trực tiếp bằng `ARG` hoặc `ENV` vì chúng có thể xuất hiện trong lịch sử build/image; dùng cơ chế secrets an toàn của hệ thống build.

### 3.2. Tại sao UID/GID số có ích?

Dockerfile có thể ghi `USER appuser`, nhưng khi Pod bật `runAsNonRoot: true`, kubelet cần xác minh rằng tiến trình không chạy UID 0. Một số tổ hợp runtime/image sử dụng tên user mà Kubernetes không xác định được thành numeric UID, gây lỗi kiểm tra. Dùng UID số rõ ràng trong image và/hoặc `runAsUser` giúp tránh nhầm lẫn.

UID `10001` chỉ là ví dụ; tổ chức có thể quy định dải UID riêng hoặc nền tảng chạy **UID ngẫu nhiên**. Với nền tảng buộc random UID (ví dụ một số cấu hình OpenShift), cần chuẩn bị filesystem và group permission tương thích, không ép một UID cứng nếu trái chính sách.

Không nên đặt `chmod -R 777 /opt/app` để khắc phục lỗi quyền: nó mở ghi cho mọi user trong container và làm suy yếu tách biệt. Với một JAR chỉ cần đọc, quyền file thông thường `0644` và thư mục `0755` thường đủ; ownership đúng giúp phần nào dễ kiểm soát hơn.

## 4. Giảm kích thước và bề mặt tấn công image

**Multi-stage** là điểm khởi đầu, không phải toàn bộ an toàn supply chain.

### 4.1. Không đưa dữ liệu build vào image cuối

Dùng `.dockerignore` để giảm build context. Ví dụ:

```gitignore
.git
.idea
.vscode
target
build
*.log
.env
.env.*
.DS_Store
```

Không ignore `pom.xml`/`src` vì builder cần chúng. `.dockerignore` giảm nội dung gửi tới builder; secret quản lý trong môi trường CI vẫn cần cơ chế bảo vệ riêng.

### 4.2. Pin base image và scan

Trong production, thay tag biến động bằng digest đã được kiểm chứng, theo cú pháp minh họa:

```dockerfile
FROM eclipse-temurin:21-jre-jammy@sha256:<digest-duoc-kiem-chung>
```

`<digest-duoc-kiem-chung>` là **placeholder**, không phải digest hợp lệ. Digest có thể khác theo kiến trúc và manifest; CI phải kiểm tra artifact phù hợp nền tảng đích. Lưu dấu vết build, SBOM, scan lỗ hổng và xác minh provenance/chữ ký image theo chính sách. Cập nhật base image theo quy trình thay đổi, kiểm thử regression và rollout, không coi pin digest là lý do để bỏ cập nhật bảo mật.

### 4.3. JRE, jlink và distroless

Có thể dùng JRE tối giản, runtime được tạo bằng `jlink` hoặc image distroless để giảm thành phần. Nhưng:

- `jlink` cần đủ module JDK được ứng dụng sử dụng; thiếu module có thể chỉ lộ khi chạy một tính năng cụ thể.
- Distroless có thể **không có shell, `id`, `ps` hoặc package manager**; `kubectl exec -- sh` sẽ không chạy. Đó không phải dấu hiệu Pod lỗi.
- Các cơ chế debug phải dựa vào metrics, logs, ephemeral debug container theo quyền được phép, hoặc một bản image debug riêng.
- Image ít package hơn không bảo đảm không có CVE hoặc an toàn cấu hình.

Chọn chiến lược runtime theo nhu cầu bảo trì thực tế, không chỉ theo kích thước MB.

## 5. Filesystem: quyền đọc, quyền ghi và dữ liệu tạm của JVM

Khi chuyển sang non-root, lỗi phổ biến nhất không phải Java không khởi động được, mà là ứng dụng cố **ghi vào đường dẫn thuộc root**:

| Đường dẫn/hoạt động | Nhu cầu thực tế | Hướng chuẩn bị |
| --- | --- | --- |
| `/opt/app/app.jar` | Đọc file JAR | `COPY --chown`, không cần quyền ghi |
| `/tmp` | File tạm của Java, Tomcat, upload multipart, thư viện native | Cấp writable volume/tmpfs nếu root filesystem read-only |
| `/var/log/...` | Một số thư viện muốn ghi log file | Ưu tiên stdout/stderr; nếu cần file, mount volume có quyền ghi |
| `/home/app` hoặc `$HOME` | Thư viện ghi cache/user preferences | Tách vùng cache vào writable volume hoặc chỉnh ứng dụng |
| Heap dump và JFR output | Phân tích sự cố JVM | Chọn volume/path được cấp phép, có giới hạn dung lượng và chính sách bảo vệ |
| Persistent business data | Dữ liệu cần giữ qua lần tạo lại Pod | Dùng PVC/object storage/DB phù hợp, không ghi vào writable layer của image |
| `/etc`, `/usr` | Thường chỉ cần đọc | Không cấp quyền ghi tùy tiện; config thay đổi nên qua volume/env |

Nếu Pod dùng `readOnlyRootFilesystem: true`, các phần của image sẽ không được phép ghi kể cả khi thư mục thuộc UID 10001. Chỉ mount volume tại những vị trí **thực sự cần ghi**.

### 5.1. JVM cần `/tmp` có thể ghi

Một số framework, JVM runtime hoặc thư viện phụ thuộc cần file tạm. Ví dụ nếu Spring Boot sử dụng embedded servlet container hoặc upload multipart, thư mục tạm thường cần ghi.

Trong Kubernetes, có thể mount `emptyDir` vào `/tmp`:

```yaml
volumes:
  - name: java-tmp
    emptyDir:
      sizeLimit: 128Mi
containers:
  - name: java-app
    volumeMounts:
      - name: java-tmp
        mountPath: /tmp
```

Đoạn YAML trên chỉ là **trích đoạn Pod spec**, manifest đầy đủ được đưa ở phần 7.

`emptyDir` tồn tại trong vòng đời Pod, **không phải storage bền vững**. Dữ liệu sẽ mất khi Pod bị xóa; nếu dùng để chứa dữ liệu quan trọng, thiết kế đã sai. `sizeLimit` có tương tác với cách kubelet đo và quản lý ephemeral storage/filesystem; không coi nó là thay thế giới hạn tài nguyên Pod hoặc quota lưu trữ.

Nếu dùng `emptyDir.medium: Memory`, dữ liệu tạm sử dụng RAM và có thể tính vào memory usage; cần cân nhắc memory limit. Với default disk-backed `emptyDir`, dung lượng tiêu thụ thuộc nhóm ephemeral storage, ảnh hưởng nguy cơ DiskPressure/eviction.

### 5.2. Khi nào cần `fsGroup`?

`runAsUser` xác định UID, `runAsGroup` xác định primary GID; `fsGroup` giúp Kubernetes thiết lập group ownership/quyền truy cập cho các volume được hỗ trợ, bao gồm nhiều tình huống Pod cần ghi volume do root sở hữu.

Ví dụ Pod cấp `fsGroup: 10001` có thể làm writable volume được mount có group phù hợp với tiến trình UID 10001. Tuy nhiên:

- Không phải mọi CSI driver và mọi volume đều xử lý `fsGroup` giống nhau.
- Một số volume cần kiểm soát quyền từ phía storage hoặc mount options.
- Việc thay ownership của volume lớn có thể làm tăng thời gian Pod startup; có cơ chế `fsGroupChangePolicy` cho loại volume hỗ trợ.
- `fsGroup` **không** làm filesystem của image trở nên ghi được khi `readOnlyRootFilesystem: true`.

Nên dùng `fsGroup` khi đã xác định nhu cầu ghi volume, thay vì gán một giá trị cho mọi Pod theo thói quen.

## 6. JVM và giới hạn tài nguyên trong container

Java hiện đại (bao gồm HotSpot Java 21 của ví dụ) có hỗ trợ nhận biết cgroup/container memory. Nhưng **heap không phải toàn bộ RAM của tiến trình Java**.

```mermaid
flowchart TD
    L["Pod/container memory limit"] --> H["Java heap (-Xmx hoặc MaxRAMPercentage)"]
    L --> M["Metaspace + code cache"]
    L --> T["Thread stacks + native allocations"]
    L --> D["Direct buffers / mmap / JNI"]
    L --> O["JVM/runtime và thư viện khác"]
```

Nếu container limit là `512Mi` nhưng đặt `-Xmx512m`, tiến trình còn cần RAM cho metaspace, stack, direct buffer và native memory; rủi ro `OOMKilled` cao. Cần chừa headroom và đo mức dùng thực tế.

Ví dụ cấu hình:

```bash
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0 -Djava.io.tmpdir=/tmp"
```

Nếu cgroup memory limit là 512 MiB, mục tiêu max heap tỷ lệ 65% được tính xấp xỉ **333 MiB**; con số thực tế có thể bị ảnh hưởng bởi lựa chọn JVM và các cờ khác. Phần còn lại dành cho non-heap, OS allocations, native memory và biên an toàn. Đây chỉ là điểm khởi đầu cần load test, không phải con số tối ưu cho mọi ứng dụng.

| Trường/cờ | Vai trò | Điều cần tránh |
| --- | --- | --- |
| `resources.requests.memory` | Để scheduler dự trù và cho cơ chế liên quan | Không phải trần sử dụng RAM của container |
| `resources.limits.memory` | Giới hạn RAM của container theo cgroup | Không đặt thấp hơn nhu cầu heap + native của ứng dụng |
| `-XX:MaxRAMPercentage` | Điều chỉnh tỷ lệ max heap theo RAM được JVM nhận diện | Không coi toàn bộ % là dung lượng RAM bảo đảm |
| `-Xmx` | Chỉ định max heap cố định | Có thể không phù hợp nếu cùng image chạy nhiều memory limit |
| `JAVA_TOOL_OPTIONS` | JVM đọc các JVM options từ environment | Không ghi thông tin bí mật vào cờ hoặc log |
| `-Djava.io.tmpdir=/tmp` | Chọn thư mục file tạm | `/tmp` phải writable khi root filesystem read-only |

**Không có Node condition chuẩn `CPUPressure`** tương đương MemoryPressure/DiskPressure; CPU requests/limits có cơ chế scheduling và throttling khác. Giới hạn CPU quá thấp có thể làm Java startup chậm, timeout readiness probe hoặc ảnh hưởng GC, nhưng không tự có nghĩa Pod bị evict vì CPU signal.

### Cờ JVM và sự cố OOM

- `OOMKilled` thường xuất hiện ở `containerStatuses[].lastState.terminated.reason`, nhưng chính sách restart và Pod phase quyết định giao diện hiển thị.
- Java `OutOfMemoryError` có thể xảy ra bên trong JVM vì heap/metaspace dù container chưa vượt tổng memory limit; cần đọc log/heap metrics.
- Node-pressure eviction vì thiếu memory Node là cơ chế khác với container vượt memory limit riêng.

Đừng chỉ tăng `-Xmx` khi nhận lỗi memory. Phải đối chiếu cgroup memory usage, Java heap/non-heap, thread count, direct buffers và ứng dụng.

## 7. Manifest Deployment chạy image Java không đặc quyền

Giả sử đã build và đẩy image tới registry được phép truy cập:

```text
registry.example.com/team/java-demo:1.0.0
```

Đây là địa chỉ **minh họa**, bạn phải thay bằng image thật đã kiểm tra. Trong production ưu tiên pin digest thay vì chỉ dùng mutable tag.

Manifest dưới áp dụng nhiều biện pháp giảm đặc quyền và cấp `/tmp` writable qua `emptyDir`. Các health endpoints giả định ứng dụng Spring Boot có Actuator và liveness/readiness probes đã được bật, ví dụ `management.endpoint.health.probes.enabled=true` khi phù hợp với phiên bản. Nếu ứng dụng khác, **phải sửa probe path/port** đúng endpoint thật.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-demo
  namespace: java-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-demo
  template:
    metadata:
      labels:
        app: java-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: java-demo
          image: registry.example.com/team/java-demo:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          volumeMounts:
            - name: java-tmp
              mountPath: /tmp
      volumes:
        - name: java-tmp
          emptyDir:
            sizeLimit: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: java-demo
  namespace: java-lab
spec:
  selector:
    app: java-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

### 7.1. Những lựa chọn trong manifest

| Trường | Tác dụng |
| --- | --- |
| `runAsNonRoot: true` | Kubernetes yêu cầu container không chạy root |
| `runAsUser: 10001`, `runAsGroup: 10001` | Khớp với UID/GID trong Dockerfile |
| `fsGroup: 10001` | Hỗ trợ quyền ghi volume cho group trên loại volume phù hợp |
| `allowPrivilegeEscalation: false` | Ngăn một số cơ chế tăng đặc quyền qua exec trong container |
| `capabilities.drop: [ALL]` | Bỏ các Linux capability không cần thiết |
| `seccompProfile: RuntimeDefault` | Dùng seccomp profile mặc định của container runtime |
| `readOnlyRootFilesystem: true` | Ngăn ghi trực tiếp vào image filesystem |
| `emptyDir` mount vào `/tmp` | Cho ứng dụng ghi file tạm mà không mở root filesystem |
| `automountServiceAccountToken: false` | Không tự đưa Kubernetes API token vào Pod nếu app không cần |
| `resources` | Cho scheduler dự trù; giới hạn tiêu thụ tài nguyên |
| `startupProbe` | Cho ứng dụng có cửa sổ khởi động trước khi liveness/readiness thực thi đầy đủ |
| `readinessProbe` | Chỉ đưa Pod vào tập backend sẵn sàng khi app có thể nhận traffic |
| `livenessProbe` | Phát hiện tiến trình/ứng dụng kẹt cần restart theo chính sách |

`readOnlyRootFilesystem` là biện pháp gia cố nên cân nhắc, không tự động được tất cả workload hỗ trợ. **Kubernetes Pod Security Standards mức Restricted** yêu cầu một tập cấu hình giảm đặc quyền quan trọng, nhưng không đồng nghĩa mọi trường ở bảng này đều bắt buộc theo Restricted trong mọi phiên bản. Nên kiểm tra chính sách áp dụng thật (Pod Security Admission, Gatekeeper/Kyverno hoặc công cụ khác) của cluster.

### 7.2. Khi nào không dùng `automountServiceAccountToken: false`?

Nếu ứng dụng Java cần truy cập Kubernetes API (ví dụ một custom controller), nó cần phương án xác thực được cấp quyền. Khi đó có thể phải dùng ServiceAccount token với **RBAC tối thiểu**, hoặc cơ chế workload identity được phê duyệt. Không bật token mặc định chỉ vì ứng dụng có thư viện Kubernetes client nằm trong dependencies.

### 7.3. Readiness, liveness và startup khác nhau

- **Startup probe** dành cho ứng dụng khởi động chậm; khi chưa đạt, các probe khác có thể chưa được thực thi theo cơ chế Kubernetes.
- **Readiness probe** quyết định Pod có đủ điều kiện tham gia Service backend thông thường hay không.
- **Liveness probe** dùng để phát hiện ứng dụng bị kẹt và cần restart; không nên để nó phụ thuộc dịch vụ bên ngoài dễ lỗi tạm thời, nếu không có nguy cơ restart liên tục.

Với Spring Boot, Actuator cần được khai báo dependency và cấu hình probe endpoints phù hợp. Không dùng một path không tồn tại rồi kết luận image non-root làm Pod `Ready=False`. Probe phải kiểm tra **đúng ứng dụng và cổng**.

## 8. Quy trình build, chạy thử và xác minh

Phần này là quy trình thực hành dành cho project Java và cluster lab bạn được phép sử dụng. Các lệnh build/deploy **không được thực thi tự động trong bài học**; bạn cần thay tên image, namespace và cấu hình để phù hợp môi trường.

### 8.1. Build artifact và image

```bash
# Chạy tại thư mục gốc dự án Maven, nơi có pom.xml và src
mvn -B -ntp package

# Xác minh JAR thực thi dự kiến
ls -l target/app.jar

# Build image runtime
docker build --pull -t java-demo:nonroot .
```

`docker build` có thể cần truy cập registry để tải image Maven/Temurin. Nếu tổ chức dùng registry mirror hoặc không cho Internet trực tiếp, cấu hình repository/proxy hợp lệ. Không nhúng password vào Dockerfile.

### 8.2. Kiểm tra identity đã đóng trong image

```bash
# Xem user mặc định trong metadata của image
docker image inspect java-demo:nonroot \
  --format '{{.Config.User}}'

# Với runtime image có công cụ id
docker run --rm \
  --entrypoint /usr/bin/id \
  java-demo:nonroot
```

Kỳ vọng `.Config.User` trả về `10001:10001`; `id` cho biết UID khác 0. Nếu dùng distroless hoặc image không có `id`, không coi lỗi `executable file not found` là chứng cứ image đang chạy root; có thể dùng inspect và kiểm tra thông tin Pod/runtime qua công cụ được cấp quyền.

### 8.3. Thử với root filesystem read-only

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --memory=512m \
  -p 8080:8080 \
  java-demo:nonroot
```

Thử gọi endpoint ứng dụng từ terminal khác, ví dụ:

```bash
curl -fsS http://localhost:8080/actuator/health/readiness
```

Điều kiện: ứng dụng có Actuator và path đó được bật; nếu không, thay bằng endpoint thực của project. Nếu ứng dụng cần ghi file tại một đường dẫn khác ngoài `/tmp`, việc chạy `--read-only` sẽ giúp phát hiện lỗi sớm. Không bỏ `--read-only` trong production chỉ để lờ đi nhu cầu ghi không được xác định.

### 8.4. Deploy lên cluster lab

Sau khi đẩy image đã scan vào registry mà cluster có thể pull và cập nhật manifest bằng image thật:

```bash
# Chỉ tạo namespace khi bạn được phép và kiểm soát nó
kubectl create namespace java-lab

# File deployment.yaml là manifest ở phần 7
kubectl apply -f deployment.yaml

kubectl rollout status deployment/java-demo \
  -n java-lab --timeout=180s

kubectl get pods -n java-lab -l app=java-demo -o wide
kubectl get service java-demo -n java-lab
```

Pod có thể bị `ImagePullBackOff` nếu registry không truy cập được hoặc thiếu imagePullSecret. Đó là vấn đề registry/credential, không phải do `USER 10001`.

### 8.5. Xác minh identity và Pod securityContext

```bash
kubectl get deployment java-demo -n java-lab \
  -o jsonpath='{.spec.template.spec.securityContext}{"\n"}'

kubectl get pods -n java-lab -l app=java-demo \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.securityContext.runAsUser}{"\t"}{.status.phase}{"\n"}{end}'

# Thay <pod-name> bằng Pod đã tạo
kubectl exec -n java-lab <pod-name> -- id
```

Với runtime Temurin Jammy ví dụ, lệnh `id` thường có sẵn. Với image không có shell/utility, dùng công cụ kiểm tra khác hoặc ephemeral debug container theo quyền RBAC; không thay đổi image production chỉ để thêm shell khi chưa đánh giá rủi ro.

Kết quả mong muốn là UID/GID không phải 0 và Pod securityContext đúng chính sách. Đọc Pod spec chưa chứng minh process thực có identity như dự kiến nếu có nhiều container hoặc cơ chế override khác; khi kiểm tra cần chọn **đúng container** bằng `-c`.

### 8.6. Xem log, condition và endpoint

```bash
kubectl describe pod <pod-name> -n java-lab

kubectl logs <pod-name> -n java-lab \
  -c java-demo --tail=100 --timestamps=true

kubectl get endpointslices -n java-lab \
  -l kubernetes.io/service-name=java-demo -o yaml

# Kiểm tra trực tiếp qua Service từ một client Pod được phép,
# hoặc dùng port-forward để kiểm tra ứng dụng
kubectl port-forward -n java-lab service/java-demo 18080:80
```

`port-forward` chỉ kiểm tra một phần đường đi và có thể bỏ qua dataplane của Service; dùng synthetic test từ client thật nếu cần xác minh đường traffic production. Không chia sẻ raw logs chứa thông tin nhạy cảm.

### 8.7. Cleanup trong phạm vi lab

```bash
kubectl delete deployment java-demo -n java-lab
kubectl delete service java-demo -n java-lab

# Chỉ xóa namespace khi chính bạn tạo và biết không còn dữ liệu cần giữ
kubectl delete namespace java-lab
```

Không xóa namespace production hoặc các tài nguyên do nhóm khác quản lý để dọn lab.

## 9. Chẩn đoán khi image không root không chạy

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng/hướng sửa |
| --- | --- | --- |
| `CreateContainerConfigError`, `runAsNonRoot` không xác minh được user | Image khai báo user bằng tên không giải được hoặc image chạy UID 0 | Xem `docker inspect`, Dockerfile `USER`, Pod `runAsUser` |
| `Permission denied` khi mở JAR hoặc cấu hình | File/dir thiếu quyền read/execute hoặc mount thay ownership | `COPY --chown`, permission file, volume mount, UID/GID thực |
| `Read-only file system` | Ứng dụng ghi vào image filesystem, `/tmp` chưa writable | Tìm đường dẫn trong log, mount volume hẹp hoặc sửa app |
| `Unable to access jarfile` | Sai path JAR hoặc build artifact không có | Kiểm tra `COPY`, `WORKDIR`, `ENTRYPOINT`, JAR tồn tại |
| `no main manifest attribute` | Build tạo plain JAR thay vì executable JAR | Kiểm tra Maven/Gradle packaging và plugin phù hợp |
| `UnsupportedClassVersionError` | JRE runtime cũ hơn mức bytecode ứng dụng | Đồng bộ Java build/runtime version |
| `ClassNotFoundException` / `NoClassDefFoundError` | Thiếu classpath/dependency hoặc thiếu module trong `jlink` image | Kiểm tra packaging, runtime modules và build artifact |
| Pod `Running` nhưng `Ready=False` | Readiness path/port sai hoặc app chưa sẵn sàng | `describe pod`, logs, probe config, ứng dụng bind `0.0.0.0` |
| `CrashLoopBackOff` | Java thoát do config, permission, DB/TLS hoặc lỗi startup | `kubectl logs --previous`, `lastState`, Events |
| `OOMKilled` | Container memory limit thiếu heap + non-heap hoặc memory leak | Heap/native metrics, limit, `MaxRAMPercentage`, log |
| `ImagePullBackOff` | Registry/auth/DNS/image tag sai | `describe pod`, imagePullSecret, registry |
| Pod không được tạo do policy | Pod Security Admission hoặc policy engine chặn manifest | Error của API, securityContext, admission policies |
| Socket/port 8080 không truy cập được | App chỉ bind 127.0.0.1, Service/targetPort sai, NetworkPolicy | App config, `ss` nếu có, Service và EndpointSlice |
| `fsGroup` không giúp ghi PVC | CSI/volume driver, mount mode, permissions khác | PV/PVC, driver docs, mount options, volume ownership |

### 9.1. Trình tự khoanh vùng

```mermaid
flowchart TD
    A["Pod không chạy / không Ready"] --> B{"API chấp nhận Pod?"}
    B -- "Không" --> C["Admission, Pod Security,<br/>YAML và RBAC"]
    B -- "Có" --> D{"Image kéo được?"}
    D -- "Không" --> E["Registry, imagePullSecret, DNS"]
    D -- "Có" --> F{"Container khởi động?"}
    F -- "Không" --> G["USER/runAsNonRoot, image ENTRYPOINT,<br/>file permission, JRE"]
    F -- "Có" --> H{"Java có tiếp tục chạy?"}
    H -- "Không" --> I["Logs/previous, config, JAR,<br/>memory, read-only filesystem"]
    H -- "Có" --> J{"Readiness và Service đúng?"}
    J -- "Không" --> K["Probe/path/port, EndpointSlice,<br/>app bind address"]
    J -- "Có" --> L["Xác minh client-endpoint và SLO"]
```

**Thứ tự ưu tiên:** đọc Pod Event → xác định image/runtime/identity → đọc Java log → đọc trạng thái readiness → kiểm tra Service/EndpointSlice. Không thay `USER root` như phản xạ đầu tiên khi một dependency/config sai.

### 9.2. Lệnh quan sát thường dùng

```bash
kubectl get pods -n java-lab -o wide
kubectl describe pod <pod-name> -n java-lab

kubectl logs <pod-name> -n java-lab \
  -c java-demo --tail=200

# Khi container đã restart và log phiên trước còn lưu
kubectl logs <pod-name> -n java-lab \
  -c java-demo --previous --tail=200

kubectl get pod <pod-name> -n java-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" lastReason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}'
```

Với Pod nhiều container hoặc sidecar, `-c java-demo` phải trùng tên container thật; log sidecar và ứng dụng có thể biểu hiện nguyên nhân khác nhau.

## 10. Một số tình huống thực tế cần đánh giá

### Tình huống A — Image chạy local, Pod bị từ chối vì `runAsNonRoot`

Dockerfile không có `USER` nên runtime mặc định là root; máy phát triển vẫn chạy được. Cluster bật policy yêu cầu không root, Pod không được khởi động.

Cách sửa: thêm user UID/GID cụ thể trong runtime stage, điều chỉnh quyền file bằng `COPY --chown` và khai báo Pod `runAsNonRoot/runAsUser`. Kiểm tra lại bằng `docker image inspect` và Pod Events. Không tắt policy bảo mật để tránh cập nhật Dockerfile.

### Tình huống B — App chạy được nhưng dùng read-only rootfs thì crash

Spring Boot hoặc thư viện tạo file temp trong `/tmp`; Pod dùng `readOnlyRootFilesystem: true` nhưng không mount writable volume, dẫn đến `Read-only file system`.

Cách sửa: xác định chính xác đường dẫn cần ghi; mount `emptyDir` tại `/tmp`, bảo đảm quyền UID/GID và giới hạn dung lượng. Nếu app ghi cache trong `$HOME`, cần điều chỉnh path/cache hoặc cấp volume riêng. Không mở quyền ghi toàn bộ image filesystem.

### Tình huống C — Image non-root nhưng không nhận HTTP qua Service

Java startup thành công và logs không có exception. Tuy nhiên app được cấu hình `server.address=127.0.0.1` (ví dụ Spring Boot) trong container; Service chuyển traffic tới địa chỉ Pod nên request từ Pod khác không tới được.

Giải pháp: cho app bind `0.0.0.0` hoặc địa chỉ giao diện phù hợp, kiểm tra readiness endpoint và `Service.targetPort`. Đây là lỗi networking/config, **không liên quan trực tiếp UID**.

### Tình huống D — Giảm root nhưng Java bị OOMKilled

Dockerfile dùng `-Xmx512m` trong container có limit 512Mi, chưa chừa memory cho metaspace/thread stack/direct memory. Pod bị OOMKilled lúc tải cao.

Giải pháp: điều chỉnh heap tương ứng memory limit thực tế, đo non-heap/native và kiểm thử dưới tải. Không kết luận read-only rootfs hay `runAsNonRoot` gây OOM.

### Tình huống E — Ứng dụng dùng PVC có file root-owned

Image đã có UID 10001 nhưng PVC gắn vào chứa file chỉ root đọc/ghi. App báo `Permission denied`. `COPY --chown` chỉ ảnh hưởng file **bên trong image**, không sửa quyền file có sẵn của PVC.

Cần kiểm tra PVC/CSI/mount và chính sách phân quyền, áp `fsGroup` nếu driver hỗ trợ hoặc thực hiện migration ownership an toàn theo runbook. Không dùng initContainer đặc quyền `chown -R` trên dữ liệu production khi chưa đánh giá dung lượng, tính nhất quán và thời gian startup.

## 11. Checklist trước khi đưa image Java lên production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Java runtime đúng? | JRE/JDK version tương thích bytecode và thư viện |
| Build artifact có thể thực thi? | JAR có manifest/dependencies phù hợp, kiểm tra tại runtime |
| Runtime image tối giản? | Không có source/build credentials/tools không cần thiết |
| User không root thật? | Dockerfile `USER` và Pod `runAsNonRoot/runAsUser` đúng; kiểm tra UID khác 0 |
| Quyền file đủ nhưng không quá rộng? | `COPY --chown`, đọc được JAR/config, không `chmod 777` |
| Filesystem có thể đọc-only? | Chỉ cấp writable volume ở `/tmp` hoặc path có nhu cầu rõ ràng |
| SecurityContext đầy đủ? | No privilege escalation, drop capabilities, seccomp, không mount host nhạy cảm |
| Token API có cần không? | Nếu không, `automountServiceAccountToken: false`; nếu có, RBAC tối thiểu |
| CPU/RAM có kiểm thử? | Requests/limits dựa trên tải, heap + native headroom |
| Startup/readiness/liveness đúng? | Probe path/port phản ánh ứng dụng, không gây restart loop |
| Log và metrics phù hợp? | stdout/stderr, JVM memory/GC/CPU, error rate, trace nếu có |
| Image supply chain? | Base image pin/version, scan CVE, SBOM/provenance, registry tin cậy |
| Có thể chạy trong cluster? | Registry pull, PodSecurity Admission, CNI/DNS, Service/EndpointSlice |
| Có kế hoạch rollout/rollback? | Deployment strategy, PDB/capacity khi thích hợp, quan sát SLO |
| Dữ liệu bền vững an toàn? | Không lưu dữ liệu nghiệp vụ trong image layer hoặc `emptyDir` |

Bản chất của image Java chạy không đặc quyền là **tách quyền build khỏi quyền runtime**, giảm bề mặt tấn công và thiết kế **chỉ đúng những thư mục cần ghi**. Khi kết hợp UID/GID nhất quán, Kubernetes securityContext, resource limits, probe và quan sát ứng dụng, ta có một workload vừa đáp ứng mô hình trạng thái mong muốn vừa dễ vận hành mà không cần cấp root để xử lý sự cố.

### Tài liệu tham khảo

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/)
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker — Dockerfile reference, USER and COPY --chown](https://docs.docker.com/reference/dockerfile/)
- [Eclipse Temurin Container Images](https://github.com/adoptium/containers)
