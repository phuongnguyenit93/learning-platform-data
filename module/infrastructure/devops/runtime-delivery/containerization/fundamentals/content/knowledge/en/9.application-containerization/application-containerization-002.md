# Chuẩn bị ứng dụng để chạy đúng trong container

## Đóng gói ứng dụng Java dạng JAR bằng các stage JDK và runtime Java

Ứng dụng Java thường cần JDK và build tool như Maven hoặc Gradle để biên dịch mã nguồn, chạy kiểm thử và đóng gói thành JAR. Khi triển khai, tiến trình Java thường chỉ cần runtime tương thích cùng JAR và các dependency cần thiết. Docker multi-stage build cho phép dùng một stage có JDK để tạo artifact, sau đó chuyển JAR sang stage runtime Java gọn hơn. Image cuối không phải mang theo compiler, build cache, source code hoặc toàn bộ công cụ phát triển.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Đóng gói JAR đúng cách kết nối quy trình build với runtime container: artifact phải tương thích phiên bản Java, có đủ dependency, chạy bằng quyền tối thiểu và nhận cấu hình từ môi trường triển khai.

### 1. JDK và runtime Java khác nhau thế nào?

JDK (Java Development Kit) cung cấp các công cụ phát triển và biên dịch như `javac`, `jar`, `javadoc`, cùng runtime cần để chạy các công cụ đó. Runtime Java (thường được cung cấp dưới dạng JRE hoặc runtime image) tập trung vào việc thực thi ứng dụng Java. Tên gọi và cách phân phối JRE phụ thuộc phiên bản Java và nhà cung cấp; từ Java 9, mô hình module hóa và các bản phân phối hiện đại không nhất thiết cung cấp một gói JRE độc lập theo cách cũ.

| Thành phần | Vai trò | Có cần trong image chạy ứng dụng JAR? |
|---|---|---|
| JDK | Compiler, toolchain, debugger và công cụ phát triển | Thường không cần nếu ứng dụng đã được biên dịch |
| Java runtime/JRE | JVM và các module runtime để thực thi bytecode | Có |
| Maven/Gradle | Resolve dependency, compile, test và package | Không cần trong runtime image |
| Source code | Đầu vào để biên dịch và kiểm thử | Thường không cần trong runtime image |
| JAR đã đóng gói | Artifact ứng dụng | Có |
| Runtime dependency | Thư viện hoặc file ứng dụng cần khi chạy | Có, nếu chưa được đóng gói bên trong JAR |

JDK image phù hợp cho build stage vì có đầy đủ công cụ. Runtime image phù hợp cho stage cuối vì giảm thành phần không cần thiết. Nếu tổ chức cần một công cụ chẩn đoán cụ thể trong production, hãy cân nhắc cách cung cấp công cụ đó theo quy trình kiểm soát riêng thay vì mặc định đưa toàn bộ JDK vào image phát hành.

### 2. JAR thường và executable JAR

JAR (Java Archive) là định dạng ZIP chứa class, resource và metadata. Không phải JAR nào cũng chạy trực tiếp bằng `java -jar`.

- **JAR thư viện hoặc JAR thông thường:** có thể chỉ chứa class và resource để ứng dụng khác sử dụng. Nó có thể không có `Main-Class` trong manifest nên không thể khởi chạy như một ứng dụng độc lập.
- **Executable JAR:** có entry point phù hợp trong manifest và có thể được khởi chạy bằng `java -jar app.jar`.
- **Fat JAR/uber JAR:** đóng gói ứng dụng cùng dependency vào một artifact, thường được dùng để triển khai dịch vụ độc lập.
- **Spring Boot executable JAR:** thường chứa class ứng dụng, dependency lồng bên trong và loader để chạy ứng dụng qua `java -jar`.

Kiểm tra manifest:

```bash
jar tf target/app.jar | head
unzip -p target/app.jar META-INF/MANIFEST.MF
```

Manifest của executable JAR cần có entry point tương ứng. Với Spring Boot, manifest thường dùng `Main-Class` trỏ tới launcher của Spring Boot và `Start-Class` trỏ tới class ứng dụng. Cấu trúc cụ thể phụ thuộc plugin và cách đóng gói.

Nếu JAR là artifact mỏng (thin JAR) và dependency nằm bên ngoài, chỉ sao chép một file JAR vào runtime image có thể chưa đủ. Khi đó cần đóng gói dependency vào fat JAR, hoặc sao chép cả dependency và cấu hình classpath chính xác. Bài học này tập trung vào executable JAR tự chứa dependency hoặc JAR có runtime dependencies được cung cấp rõ ràng.

### 3. Quan hệ giữa build JDK và runtime Java

JDK dùng để biên dịch tạo ra bytecode có phiên bản class file tương ứng với target Java được chọn. Runtime phải hỗ trợ phiên bản bytecode đó và các API mà ứng dụng sử dụng.

Ví dụ:

- Build bằng JDK 21 với target mặc định Java 21 thường cần runtime Java 21 trở lên.
- Build bằng JDK 21 với `--release 17` có thể tạo bytecode và API tương thích Java 17, nếu dependency cũng tương thích.
- Build bằng JDK 17 rồi chạy trên runtime Java 21 thường có thể hoạt động, nhưng cần kiểm tra hành vi và tương thích dependency.

Với Maven Compiler Plugin, có thể khai báo target rõ ràng trong `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`maven.compiler.release` yêu cầu compiler tạo bytecode và giới hạn API theo phiên bản Java được chỉ định. Chỉ thay phiên bản runtime image mà không kiểm tra target compile có thể gây lỗi như `UnsupportedClassVersionError` hoặc lỗi thiếu API lúc chạy.

Trong ví dụ chính của bài, build stage dùng JDK 21 và runtime stage dùng Java 21. Dùng cùng major version là lựa chọn đơn giản, dễ kiểm soát. Nếu cần chạy trên phiên bản Java thấp hơn, hãy đặt target release phù hợp và kiểm thử trên đúng runtime đích.

### 4. Dockerfile multi-stage cho Maven và JDK 21

Ví dụ dưới đây dùng Maven image có JDK để build executable JAR, sau đó dùng Java runtime image để chạy:

```dockerfile
# Stage 1: build ứng dụng bằng Maven và JDK
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Sao chép manifest trước để tận dụng build cache dependency
COPY pom.xml ./
RUN mvn -B -ntp dependency:go-offline

# Sao chép source và tạo JAR
COPY src ./src
RUN mvn -B -ntp clean verify

# Stage 2: runtime chỉ chứa Java runtime và JAR
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

# Tạo thư mục và chạy ứng dụng bằng UID không đặc quyền
RUN mkdir -p /app && chown 10001:10001 /app
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Dockerfile giả định Maven project tạo ra file `/workspace/target/app.jar`. Có thể cố định tên artifact trong `pom.xml`:

```xml
<build>
    <finalName>app</finalName>
</build>
```

Nếu project tạo JAR theo tên `${artifactId}-${version}.jar`, hãy điều chỉnh đường dẫn `COPY --from=build` cho đúng. Không nên dùng wildcard một cách thiếu kiểm soát nếu thư mục `target` có nhiều file JAR như original, sources hoặc javadoc.

Stage `build` sử dụng JDK và Maven để tải dependency, compile, chạy test và package. Stage `runtime` bắt đầu từ image mới, chỉ sao chép JAR cần chạy. Maven, source code và build cache không được đưa vào filesystem của runtime image.

### 5. Tối ưu build cache cho Maven

Thứ tự `COPY` ảnh hưởng đến khả năng tái sử dụng cache. Nếu copy toàn bộ source trước khi tải dependency, thay đổi một file Java có thể làm mất cache của bước cài dependency. Nên copy `pom.xml` trước, tải dependency, sau đó mới copy source.

Với dự án Maven nhiều module, dependency resolution có thể cần parent POM, các module POM và file cấu hình `.mvn`. Khi đó, cần sao chép các file mô tả build trước bước `dependency:go-offline`:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml ./
COPY .mvn/ .mvn/
COPY module-api/pom.xml module-api/pom.xml
COPY module-core/pom.xml module-core/pom.xml
RUN mvn -B -ntp dependency:go-offline

COPY . .
RUN mvn -B -ntp clean verify
```

Ví dụ cần điều chỉnh theo cấu trúc reactor thực tế. Nếu Maven Wrapper được sử dụng, hãy sao chép `mvnw`, `.mvn/wrapper` và các POM cần thiết, đồng thời bảo đảm script có quyền thực thi. Có thể dùng Maven image đã cài sẵn Maven để giảm số bước chuẩn bị.

Với BuildKit, có thể cache thư mục repository Maven trong lúc build:

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp dependency:go-offline
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp clean verify
```

Cache mount giúp tái sử dụng dependency giữa các lần build trên builder hỗ trợ. Cache này thuộc môi trường build và không được sao chép vào runtime image.

### 6. Ví dụ Gradle và JDK runtime

Với Gradle, build stage dùng JDK cùng Gradle Wrapper để tạo JAR. Runtime stage chỉ cần Java runtime:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY gradlew settings.gradle* build.gradle* ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
RUN ./gradlew --no-daemon dependencies

COPY src ./src
RUN ./gradlew --no-daemon clean build

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN mkdir -p /app && chown 10001:10001 /app
COPY --from=build --chown=10001:10001 \
    /workspace/build/libs/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Lệnh `dependencies` ở ví dụ minh họa bước resolve dependency và có thể cần điều chỉnh theo cấu hình Gradle của dự án. Trong Dockerfile production, không nên bỏ qua lỗi của bước resolve dependency; hãy dùng task và cache phù hợp với các configuration thực tế mà ứng dụng cần. Tên JAR ở `build/libs` cần khớp output thực tế; có thể cấu hình `archiveFileName` trong Gradle để tạo tên ổn định.

### 7. Runtime image: JRE, slim hoặc distroless

Image runtime nên có Java runtime tương thích và đúng các dependency hệ điều hành mà ứng dụng cần. Không phải cứ chọn image nhỏ nhất là tốt nhất.

| Lựa chọn | Đặc điểm | Khi phù hợp |
|---|---|---|
| JRE image đầy đủ | Có Java runtime và một số tiện ích hệ điều hành | Ứng dụng cần chứng thư, timezone, shell hoặc tiện ích vận hành có kiểm soát |
| JRE slim/minimal | Loại bỏ package và công cụ không cần thiết | Production muốn giảm dung lượng nhưng vẫn cần môi trường Linux quen thuộc |
| Distroless Java | Tập trung vào Java runtime và dependency cần thiết, thường không có shell/package manager | Ứng dụng đã được kiểm thử đầy đủ, có quy trình debug bên ngoài |
| Custom runtime với `jlink` | Tạo runtime Java chứa các module cần thiết | Muốn tối ưu sâu runtime và có khả năng xác định chính xác module Java cần dùng |

Với `jlink`, cần biết module Java mà ứng dụng sử dụng, kể cả module được dependency yêu cầu. Runtime tùy biến có thể nhỏ hơn nhưng dễ thiếu module nếu quá trình phân tích dependency không đầy đủ. Hãy chạy integration test trên image cuối trước khi phát hành.

### 8. Dùng `jlink` để tạo Java runtime tối thiểu

JDK cung cấp `jlink` để tạo runtime image tùy biến từ các module Java. Có thể tạo runtime trong build stage rồi chuyển sang stage cuối:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY target/app.jar /workspace/app.jar

# Ví dụ minh họa: ứng dụng chỉ cần các module này.
# Danh sách module thực tế phải được xác định từ ứng dụng và dependency.
RUN jlink \
    --add-modules java.base,java.logging,java.naming,java.sql,jdk.crypto.ec \
    --strip-debug \
    --no-man-pages \
    --no-header-files \
    --compress=2 \
    --output /opt/java-runtime

FROM debian:bookworm-slim AS runtime
WORKDIR /app
COPY --from=build /opt/java-runtime /opt/java
COPY --from=build /workspace/app.jar /app/app.jar
ENV PATH="/opt/java/bin:${PATH}"
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Danh sách module ở trên chỉ là ví dụ. Framework, JDBC driver, TLS provider, logging, XML hoặc thư viện khác có thể cần thêm module. Nếu thiếu module, ứng dụng có thể báo `ClassNotFoundException`, `NoClassDefFoundError` hoặc lỗi module khi khởi chạy. Hãy dùng công cụ phân tích module của JDK, chạy thử toàn bộ luồng nghiệp vụ và xác minh chứng thư TLS trước khi phát hành runtime tùy biến.

`jlink` phù hợp khi đội ngũ có khả năng quản lý dependency Java và muốn tối ưu runtime. Với phần lớn ứng dụng, dùng một JRE image được duy trì tốt sẽ đơn giản hơn.

### 9. Chọn base image và giữ tương thích hệ điều hành

Build stage và runtime stage không bắt buộc phải dùng cùng một image, nhưng artifact phải tương thích với môi trường cuối. Các yếu tố cần kiểm tra:

- **Java major version:** runtime phải hỗ trợ class file version và API mà ứng dụng sử dụng.
- **Kiến trúc CPU:** binary native hoặc JNI phải phù hợp `amd64`, `arm64` hoặc kiến trúc đích.
- **Libc:** thư viện native có thể phụ thuộc glibc hoặc musl; không giả định binary build trên Alpine luôn chạy trên Debian hoặc ngược lại.
- **Native dependency:** JDBC driver, compression library, font engine hoặc thư viện JNI có thể cần package hệ điều hành.
- **CA certificates và timezone:** runtime tối giản có thể thiếu CA bundle hoặc timezone database mà ứng dụng cần.
- **User và filesystem:** UID/GID phải có quyền đọc JAR, ghi thư mục tạm và truy cập volume theo yêu cầu.

Để giảm rủi ro, có thể dùng các base image cùng họ phân phối hoặc cùng nhà cung cấp Java cho build và runtime, nhưng chọn tag JDK ở stage build và JRE ở stage cuối. Cần pin version hoặc digest theo chính sách supply chain và cập nhật định kỳ để nhận bản vá.

### 10. Cấu hình ứng dụng Java khi chạy trong container

Ứng dụng Java thường nhận cấu hình qua biến môi trường, tham số command line hoặc file được mount. Không nên bake endpoint, mật khẩu hoặc cấu hình riêng của production vào JAR.

Ví dụ Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75.0"
ENV SERVER_PORT=8080
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

`JAVA_TOOL_OPTIONS` được JVM đọc khi khởi chạy, nên có thể dùng để cung cấp JVM option. `JAVA_OPTS` chỉ là một biến thông thường; dạng exec của `ENTRYPOINT` không tự mở rộng `$JAVA_OPTS`. Nếu muốn dùng `JAVA_OPTS`, cần một wrapper shell có chủ đích và phải chuyển tiếp tín hiệu đúng cách, hoặc truyền option qua cơ chế JVM hỗ trợ như `JAVA_TOOL_OPTIONS`.

Có thể ghi đè cấu hình khi chạy:

```bash
docker run -d \
  --name orders-api \
  -p 8080:8080 \
  -e SERVER_PORT=8080 \
  -e SPRING_PROFILES_ACTIVE=production \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70.0" \
  orders-api:1.0
```

Ví dụ `SPRING_PROFILES_ACTIVE` phù hợp với ứng dụng Spring Boot. Các giá trị cấu hình theo môi trường nên được cấp khi chạy để cùng một image có thể dùng ở staging và production. Secret nên được mount từ secret manager hoặc cơ chế secret của nền tảng, không đưa vào Dockerfile hay image environment mặc định.

`MaxRAMPercentage` cho phép JVM điều chỉnh heap theo giới hạn bộ nhớ mà JVM nhận diện trong container. Giá trị phù hợp phụ thuộc memory limit, native memory, thread stack, direct buffer và workload. Không đặt heap chiếm toàn bộ memory limit vì JVM còn cần bộ nhớ ngoài heap.

### 11. Chạy tiến trình Java bằng quyền không đặc quyền

Runtime container nên chạy bằng UID/GID không phải root khi ứng dụng không cần quyền quản trị. Ví dụ:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
RUN mkdir -p /app /var/lib/app \
    && chown 10001:10001 /app /var/lib/app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Nếu ứng dụng cần ghi file, hãy chỉ cấp quyền cho thư mục cần ghi hoặc mount volume tương ứng. Root filesystem có thể đặt chỉ đọc trong cấu hình chạy, sau đó cấp tmpfs hoặc volume cho `/tmp` và dữ liệu cần thiết. Không nên chạy container bằng root chỉ để khắc phục lỗi permission mà chưa hiểu nguyên nhân.

### 12. Tín hiệu dừng và vòng đời JVM

Dùng exec form:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

giúp tiến trình Java trở thành tiến trình chính của container (PID 1 trong PID namespace riêng thông thường). Khi Docker gửi `SIGTERM` trong lệnh `docker stop`, JVM/ứng dụng có thể nhận tín hiệu và thực hiện shutdown hook để đóng connection pool, flush dữ liệu hoặc hoàn tất tác vụ.

Không nên khởi chạy Java nền rồi để shell thoát:

```dockerfile
# Không khuyến nghị
CMD java -jar /app/app.jar &
```

Trong trường hợp shell là tiến trình chính và thoát, container có thể dừng dù tiến trình Java từng được tạo ở background. Nếu cần script khởi tạo, dùng `exec java -jar ...` sau bước chuẩn bị để thay thế shell bằng JVM.

Đặt stop timeout phù hợp với thời gian shutdown của ứng dụng:

```bash
docker stop --time 30 orders-api
```

Nếu JVM không dừng trong grace period, Docker có thể gửi `SIGKILL`. Hãy kiểm thử shutdown với request đang xử lý và các tác vụ nền để xác định timeout phù hợp.

### 13. `.dockerignore` để tránh đưa file không cần vào build context

Build context được gửi tới builder. Nếu không loại trừ, source tree có thể chứa `target`, `.git`, log, file IDE hoặc cấu hình cục bộ. Tạo `.dockerignore`:

```text
.git
.idea
.vscode
target
build
*.log
.env
.env.*
secrets/
```

Điều chỉnh danh sách theo dự án. Nếu Dockerfile cần một file cấu hình build cụ thể, không loại trừ nhầm file đó. `.dockerignore` giảm dung lượng context, hạn chế vô tình sao chép secret và tránh cache invalidation do file không liên quan.

### 14. Build, kiểm tra và chạy image JAR

Build image:

```bash
docker build -t orders-api:1.0 .
```

Kiểm tra image và Java runtime:

```bash
docker image inspect orders-api:1.0
docker run --rm --entrypoint java orders-api:1.0 -version
```

Chạy ứng dụng:

```bash
docker run -d \
  --name orders-api \
  -p 8080:8080 \
  --restart unless-stopped \
  orders-api:1.0
```

Kiểm tra trạng thái và log:

```bash
docker ps --filter name=orders-api
docker logs --tail 100 orders-api
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' orders-api
```

Smoke test nên xác nhận ứng dụng khởi động, endpoint hoạt động, kết nối dependency cần thiết và shutdown đúng cách. Việc `docker build` thành công chỉ chứng minh image đã được tạo; nó không bảo đảm JAR chạy được trong runtime image cuối.

### 15. Lỗi thường gặp khi đóng gói JAR bằng nhiều stage

| Biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra và xử lý |
|---|---|---|
| `UnsupportedClassVersionError` | JAR được compile cho Java mới hơn runtime | Kiểm tra `maven.compiler.release`, class file version và runtime major version |
| `no main manifest attribute` | JAR không có entry point để chạy bằng `java -jar` | Cấu hình executable JAR hoặc dùng classpath/main class đúng cách |
| `Unable to access jarfile` | Đường dẫn `COPY --from` hoặc tên artifact sai | Kiểm tra `target`, `finalName` và đường dẫn trong runtime image |
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | JAR mỏng thiếu dependency hoặc runtime thiếu module | Đóng gói fat JAR hoặc cung cấp classpath/module cần thiết |
| `UnsatisfiedLinkError` | Thiếu native library, sai kiến trúc hoặc ABI | Kiểm tra JNI dependency, libc và platform build/runtime |
| HTTPS lỗi chứng thư | Runtime image không có CA bundle hoặc truststore phù hợp | Bổ sung CA/truststore cần thiết và kiểm tra cấu hình JVM |
| `Permission denied` | UID runtime không đọc được JAR hoặc ghi được thư mục cần thiết | Dùng `COPY --chown`, kiểm tra owner và quyền volume |
| Image cuối vẫn chứa Maven/JDK | Stage cuối kế thừa nhầm build stage hoặc copy toàn bộ workspace | Dùng `FROM` runtime image mới và chỉ `COPY --from` artifact |
| Ứng dụng thoát ngay | Command sai, thiếu config hoặc lỗi startup | Xem `docker logs`, exit code và cấu hình runtime |
| JVM bị OOM kill | Heap và native memory vượt container memory limit | Theo dõi cgroup memory, điều chỉnh `MaxRAMPercentage` và memory limit |
| Shutdown không hoàn tất | Shell wrapper không chuyển tín hiệu hoặc ứng dụng không xử lý SIGTERM | Dùng exec form/`exec`, kiểm thử shutdown hook và tăng stop timeout phù hợp |

### 16. Quy trình CI/CD cho Java JAR container

Một pipeline có thể tổ chức như sau:

1. **Chốt phiên bản Java:** chọn JDK build và runtime Java tương thích; cố định version/digest base image theo chính sách.
2. **Resolve dependency:** dùng Maven/Gradle lock và cache theo manifest để build ổn định.
3. **Compile và test:** chạy unit test, integration test cần thiết và kiểm tra chất lượng trước khi đóng gói.
4. **Tạo executable JAR:** xác minh manifest, dependency và tên artifact.
5. **Tạo runtime image:** bắt đầu từ JRE/runtime image mới và chỉ sao chép JAR cùng dependency cần thiết.
6. **Thiết lập runtime:** non-root, cấu hình mặc định không bí mật, signal handling và thư mục ghi có kiểm soát.
7. **Kiểm tra image cuối:** chạy Java version, smoke test, scan image và xác nhận không có toolchain không cần thiết.
8. **Đẩy image và ghi nhận digest:** lưu metadata version/revision để truy vết artifact.
9. **Triển khai cùng image:** cấp cấu hình và secret theo môi trường lúc chạy, không build lại chỉ vì endpoint hoặc log level khác nhau.

### 17. Checklist trước khi phát hành

- [ ] JAR là executable JAR hoặc classpath/entry point đã được cấu hình đúng.
- [ ] Build stage sử dụng JDK và build tool phù hợp với dự án.
- [ ] Runtime stage dùng Java runtime tương thích với bytecode và dependency.
- [ ] `COPY --from` lấy đúng artifact, không đưa source/build cache vào image cuối.
- [ ] Native libraries, CA certificates, timezone và file runtime cần thiết đã có.
- [ ] Image chạy bằng UID/GID không đặc quyền.
- [ ] Cấu hình theo môi trường được cấp lúc chạy; secret không nằm trong image.
- [ ] JVM options phù hợp với memory limit của container.
- [ ] `ENTRYPOINT` dùng exec form hoặc wrapper chuyển tiếp tín hiệu chính xác.
- [ ] Đã kiểm thử startup, health endpoint, log, graceful shutdown và restart behavior.
- [ ] `.dockerignore` loại file cục bộ và secret khỏi build context.
- [ ] CI ghi nhận version, source revision và digest của image phát hành.

Multi-stage build giúp đóng gói Java JAR bằng JDK ở giai đoạn build và chạy bằng Java runtime ở stage cuối. Cách tách này giữ compiler, Maven/Gradle và source code ngoài image runtime, đồng thời tạo cơ hội tối ưu cache, quyền truy cập và kích thước artifact. Để triển khai ổn định, cần bảo đảm JAR thực thi được, runtime tương thích, dependency đầy đủ, cấu hình được cấp đúng thời điểm và JVM xử lý tín hiệu cũng như giới hạn tài nguyên theo môi trường container.
