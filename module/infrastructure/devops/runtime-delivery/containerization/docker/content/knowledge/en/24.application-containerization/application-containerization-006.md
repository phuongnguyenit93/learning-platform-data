# Đóng gói dịch vụ Java: môi trường chạy, bộ nhớ và tín hiệu dừng

Đóng gói một dịch vụ Java vào Docker không chỉ là đặt file `.jar` vào image rồi chạy `java -jar`. Một image có thể build thành công nhưng vẫn gặp lỗi production vì **JVM không nhận đúng giới hạn RAM**, **tiến trình Java không nhận được SIGTERM**, **ứng dụng chưa kịp hoàn tất request trước SIGKILL**, hoặc image runtime thiếu chứng chỉ CA, native library hay quyền ghi thư mục tạm.

Ba câu hỏi quyết định chất lượng container Java là:

1. **Môi trường chạy:** Ta cần JDK để biên dịch hay chỉ cần JRE/custom runtime để thực thi? JAR, Java version, kiến trúc CPU, CA certificates và quyền người dùng đã phù hợp chưa?
2. **Bộ nhớ:** Docker giới hạn bộ nhớ của **toàn bộ container**, còn `-Xmx` và `-XX:MaxRAMPercentage` chỉ điều chỉnh một phần đáng kể là **Java heap**. Những vùng native memory còn lại sẽ lấy từ đâu?
3. **Dừng ứng dụng:** Khi Docker gửi `SIGTERM`, Java có trực tiếp nhận tín hiệu không? Shutdown hook, kết nối đang xử lý, thread pool và `stop_grace_period` có phối hợp để dừng an toàn không?

Bài thuộc chương **Container hóa ứng dụng** của module Docker, kết nối Dockerfile, multi-stage builds, Docker Engine, cgroups, port publishing, Compose và bảo mật vận hành. Bạn sẽ xây một **dịch vụ HTTP Java 21 hoàn chỉnh chỉ dùng thư viện chuẩn**, biên dịch thành JAR trong Docker, quan sát RAM và thực hành dừng container đang có request.

> **Phạm vi bài lab:** Docker Engine/Docker Desktop chạy Linux containers; dùng shell Bash trên máy có Docker CLI. Ví dụ chọn `eclipse-temurin:21-jdk-jammy` và `eclipse-temurin:21-jre-jammy` để có cùng Java major version. Chỉ thao tác trên image/container mang tiền tố `java-lab-`. Không cần Maven, Gradle hay tài khoản registry riêng để làm lab tự chứa.

## 1. Mô hình build và runtime của ứng dụng Java

Trong hệ sinh thái Java, code thường được biên dịch bằng **JDK** thành bytecode (`.class`), sau đó đóng gói thành JAR/WAR hoặc các artifact tương ứng. Để **chạy** ứng dụng, cần JVM và những module/runtime libraries mà bytecode và thư viện phụ thuộc sử dụng.

```mermaid
flowchart LR
    SRC["Source Java<br/>.java + dependencies"] --> B["Build stage<br/>JDK 21, compiler, jar tool"]
    B --> TEST["Compile, test,<br/>đóng gói artifact"]
    TEST --> JAR["service.jar<br/>bytecode và resources"]
    JAR --> RT["Runtime stage<br/>JRE 21 + CA + OS libs"]
    RT --> APP["java -jar /app/service.jar<br/>container process"]
    APP --> OBS["Logs, health, metrics,<br/>SIGTERM và shutdown"]
```

Điểm cần giữ tách biệt: **build-time dependencies** (compiler, Maven/Gradle, test tooling, caches) không nhất thiết phải có trong final image. Docker multi-stage cho phép `COPY --from=build` đúng artifact sang runtime stage, giảm bề mặt tấn công và dung lượng tải xuống.

### 1.1. JDK, JRE, custom runtime khác nhau ở đâu?

| Loại môi trường | Có gì? | Dùng trong trường hợp |
| --- | --- | --- |
| JDK image | JVM, compiler `javac`, `jar` và công cụ phát triển/chẩn đoán | Stage biên dịch, test, debug có chủ đích |
| JRE image | JVM, runtime libraries để thực thi ứng dụng; không giả định có compiler/đầy đủ công cụ JDK | Final runtime cho phần lớn JAR tương thích |
| Runtime thu gọn bằng `jlink` | Những Java modules được chọn cho ứng dụng | Image nhỏ hơn khi đã phân tích module dependencies và kiểm thử đủ |
| Native executable | Binary biên dịch ahead-of-time bằng công nghệ hỗ trợ | Có đặc điểm startup/heap/GC khác JVM thông thường; ngoài phạm vi lab |

**Cùng major Java version chưa đủ:** Cần kiểm tra bytecode target, thư viện native và kiến trúc `linux/amd64`/`linux/arm64`. Ví dụ bytecode biên dịch cho Java 21 không thể chạy trên Java 17; lỗi điển hình là `UnsupportedClassVersionError`. Không dùng `latest` mà thiếu kiểm soát version trong pipeline production.

### 1.2. Vì sao không nên ship nguyên build environment?

Nếu final image chứa JDK, Maven cache, source, test reports và credentials từng dùng tải dependency, image có thể lớn và tăng nguy cơ lộ thông tin. Multi-stage giúp **chỉ chuyển artifact cần chạy**. Tuy nhiên, builder cache, build logs và registry vẫn cần kiểm soát; không nhúng private token vào `ARG`/`ENV` hay Dockerfile layers.

## 2. Docker image Java tốt cần đáp ứng những gì?

| Nhóm | Tiêu chí |
| --- | --- |
| Runtime | Base image có Java version/OS/architecture phù hợp, runtime modules và CA trust store cần thiết |
| Artifact | JAR đã build và kiểm thử; đường dẫn rõ, không dùng wildcard mơ hồ khi khởi động |
| Quyền | Chạy ứng dụng bằng **user không phải root**, chỉ cho phép ghi nơi thực sự cần |
| Process | Java nhận được signal: dùng `ENTRYPOINT` dạng JSON/exec, tránh shell đứng giữa |
| Memory | Docker memory limit + JVM heap/native memory được đo và điều chỉnh cùng nhau |
| Startup/health | Cổng lắng nghe đúng interface, readiness/health probe thích hợp |
| Shutdown | SIGTERM → ngừng nhận việc mới → hoàn tất việc đang làm → thoát trước SIGKILL |
| Logs | Ghi stdout/stderr để Docker logging driver thu thập; không dựa vào filesystem tạm cho log quan trọng |
| Supply chain | Base image được cập nhật, dependency audit, SBOM/provenance theo quy trình và pin digest khi phát hành |
| Operations | Kiểm thử `docker stop`, restart, OOM, resource constraints, Compose và rollback |

**Quan trọng:** `EXPOSE` chỉ khai báo metadata cổng. Nó **không làm Java tự listen trên interface** và **không tự publish port ra host**. Trong container, server cần bind `0.0.0.0` (hoặc interface phù hợp) để container khác truy cập qua Docker network.

## 3. Dự án lab: một dịch vụ Java HTTP nhỏ có graceful shutdown

Ta sẽ viết class `GracefulServer` dùng **Java standard library `java.base`**. Nó nhận request `/health` và `/slow` qua `ServerSocket`, dùng thread pool xử lý, đăng ký shutdown hook và ngừng chấp nhận kết nối khi JVM nhận tín hiệu dừng.

**Lưu ý phạm vi kỹ thuật:** HTTP parser ở đây cố ý tối giản cho lab: chỉ phục vụ GET, không triển khai đầy đủ HTTP/1.1, TLS, request body, keep-alive, backpressure hoặc security hardening. Trong dịch vụ thật, dùng framework/server đã được kiểm thử như Spring Boot, Jetty, Undertow, Netty hoặc Java HTTP server phù hợp.

### 3.1. Tạo file GracefulServer.java

Trong **một thư mục mới chỉ dành cho lab**, tạo `GracefulServer.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class GracefulServer {
    private static final AtomicBoolean ACCEPTING = new AtomicBoolean(true);
    private static final ExecutorService WORKERS =
        Executors.newFixedThreadPool(4);

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
            System.getenv().getOrDefault("APP_PORT", "8080"));
        try (ServerSocket listener = new ServerSocket()) {
            listener.bind(new InetSocketAddress("0.0.0.0", port));

            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                System.out.println("shutdown requested: stop accepting");
                ACCEPTING.set(false);
                try {
                    listener.close();
                } catch (IOException ignored) {
                    // Closing an already closed socket is harmless here.
                }

                WORKERS.shutdown();
                try {
                    if (!WORKERS.awaitTermination(8, TimeUnit.SECONDS)) {
                        System.out.println("drain timeout: interrupt workers");
                        WORKERS.shutdownNow();
                    }
                } catch (InterruptedException interrupted) {
                    WORKERS.shutdownNow();
                    Thread.currentThread().interrupt();
                }
                System.out.println("shutdown hook complete");
            }, "graceful-shutdown"));

            System.out.println("ready: http://0.0.0.0:" + port);
            while (ACCEPTING.get()) {
                try {
                    Socket client = listener.accept();
                    try {
                        WORKERS.execute(() -> handle(client));
                    } catch (RejectedExecutionException rejected) {
                        client.close();
                    }
                } catch (SocketException closed) {
                    if (ACCEPTING.get()) {
                        throw closed;
                    }
                }
            }
        } finally {
            // Unexpected main-loop failure should not strand worker threads.
            if (ACCEPTING.get()) {
                WORKERS.shutdownNow();
            }
        }
    }

    private static void handle(Socket socket) {
        try (socket) {
            socket.setSoTimeout(3000);
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.US_ASCII));
            String request = in.readLine();
            if (request == null) {
                return;
            }
            String line;
            while ((line = in.readLine()) != null && !line.isEmpty()) {
                // Discard headers in this deliberately small demo.
            }

            int code = 200;
            String body = "ok\n";
            if (request.startsWith("GET /slow ")) {
                Thread.sleep(4000);
                body = "slow-work-complete\n";
            } else if (!request.startsWith("GET /health ")
                    && !request.startsWith("GET / ")) {
                code = 404;
                body = "not-found\n";
            }

            byte[] payload = body.getBytes(StandardCharsets.UTF_8);
            String head = "HTTP/1.1 " + code
                + (code == 200 ? " OK" : " Not Found") + "\r\n"
                + "Content-Type: text/plain; charset=utf-8\r\n"
                + "Content-Length: " + payload.length + "\r\n"
                + "Connection: close\r\n\r\n";
            OutputStream out = socket.getOutputStream();
            out.write(head.getBytes(StandardCharsets.US_ASCII));
            out.write(payload);
            out.flush();
            System.out.println("served: " + request);
        } catch (Exception error) {
            System.err.println("request failed: " + error);
        }
    }
}
```

**Đọc ý nghĩa của đoạn code:**

- `ServerSocket` bind `0.0.0.0` để service có thể nhận kết nối qua network của container.
- `ExecutorService` xử lý request ở worker threads. `/slow` cố ý chờ khoảng 4 giây để mô phỏng một request chưa hoàn tất.
- `addShutdownHook` đăng ký công việc thực thi khi JVM bắt đầu shutdown, trong đó **ngừng nhận request mới**, đóng listener và đợi các worker chạy xong tối đa **8 giây**.
- Shutdown hook chạy khi JVM xử lý shutdown bình thường/SIGTERM theo cơ chế hỗ trợ. **SIGKILL không chạy hook**; kernel OOM kill cũng có thể cắt ngang công việc.
- Pool đơn giản `newFixedThreadPool` có hàng đợi không giới hạn; **không bê nguyên cách quản lý tải của demo sang production**. Production cần giới hạn queue/concurrency, request timeout, overload control và graceful drain của HTTP framework.

### 3.2. .dockerignore tránh đưa rác vào build context

Tạo file `.dockerignore` **trong thư mục bài lab của người học** với nội dung minh họa:

```dockerignore
.git
.idea
.vscode
target/
build/
*.log
*.hprof
.env
```

`.dockerignore` giúp tránh đưa file không cần thiết vào build context. Nó **không** thay việc kiểm soát secrets ở source/CI và không bảo đảm mọi credential đều được lọc; hãy dùng secret mounts/SSH mounts của BuildKit khi thật sự cần xác thực ở bước build.

## 4. Dockerfile multi-stage: JDK để build, JRE để chạy

Tạo `Dockerfile` cùng thư mục với `GracefulServer.java`:

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

COPY GracefulServer.java ./
RUN mkdir -p /workspace/classes /out \
    && javac -d /workspace/classes GracefulServer.java \
    && jar --create --file /out/service.jar \
           --main-class GracefulServer \
           -C /workspace/classes .

FROM eclipse-temurin:21-jre-jammy AS runtime
WORKDIR /app
COPY --from=build /out/service.jar /app/service.jar

# UID/GID cố định, không cần root để chạy HTTP ở cổng 8080.
USER 10001:10001

# Chỉ là metadata; docker run -p mới publish cổng.
EXPOSE 8080/tcp
STOPSIGNAL SIGTERM

# Java trực tiếp là tiến trình container; tránh shell đứng giữa.
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=65.0", "-XX:+ExitOnOutOfMemoryError", "-jar", "/app/service.jar"]
```

**Giải thích các dòng then chốt:**

| Cấu hình | Tác dụng | Điều cần nhớ |
| --- | --- | --- |
| `FROM ...:21-jdk-jammy AS build` | Có `javac` và `jar` | Dùng để tạo artifact, không nhất thiết ship |
| `jar --main-class GracefulServer` | Tạo manifest xác định main class | Để `java -jar` khởi chạy đúng |
| `FROM ...:21-jre-jammy` | Image cuối có Java runtime 21 | Không phụ thuộc có compiler hoặc debug tools |
| `COPY --from=build` | Chỉ mang JAR sang runtime | Không mang source/compiler vào final image |
| `USER 10001:10001` | Chạy bằng non-root UID/GID | App phải đọc được JAR, ghi được nơi cần |
| `-XX:MaxRAMPercentage=65.0` | Tham khảo giới hạn maximum heap theo memory JVM thấy | **Không giới hạn toàn bộ RSS ở 65%** |
| `-XX:+ExitOnOutOfMemoryError` | Yêu cầu JVM thoát khi phát sinh Java OOME | Không ngăn kernel OOM kill; app cần giám sát/restart policy |
| `STOPSIGNAL SIGTERM` | Xác định stop signal dự kiến | Không thay thế shutdown hook/app cleanup |
| `ENTRYPOINT ["java", ...]` | Exec form, không có shell bao | Java có cơ hội nhận signal trực tiếp |

**Vì sao chọn JRE 21?** Image build và image chạy dùng cùng Java major 21 để tránh lỗi bytecode version. Đây là **tag ví dụ**, tag có thể được cập nhật theo thời gian. Trong production nên quản trị bản vá Java/OS, xác minh multi-architecture và **pin image digest đã được duyệt** để build có tính tái lập. Đừng pin mãi một digest không vá lỗ hổng.

### 4.1. Kiểm tra artifact không chỉ kiểm tra build xanh

Dockerfile tạo một JAR chứa class/resources đã biên dịch, có `Main-Class` trong manifest; không cần Maven vì demo không có dependencies bên ngoài. Nếu dùng Spring Boot, cách đóng gói sẽ khác: Maven/Gradle tạo executable JAR chứa dependencies, đôi khi dùng layered JAR và plugin riêng; không thay `jar` của bài lab vào project Spring Boot mà bỏ mất dependencies.

## 5. Build, chạy container và kiểm tra môi trường Java

Trong thư mục chứa ba file bài lab:

```bash
docker build -t java-lab-service:1 .

docker run -d --name java-lab-service \
  --memory=512m --cpus=1 \
  --stop-timeout=15 \
  -p 127.0.0.1:18088:8080 \
  java-lab-service:1

docker ps --filter name=java-lab-service
docker logs java-lab-service
curl --max-time 5 http://127.0.0.1:18088/health
```

Kỳ vọng endpoint trả:

```text
ok
```

`--memory=512m` đặt hard memory limit cho container (nếu backend hỗ trợ); `--cpus=1` đặt ngân sách CPU; `--stop-timeout=15` là thời gian chờ shutdown trước khi Docker buộc dừng container. Cổng host `18088` được bind **chỉ loopback** để hạn chế tiếp cận trong lab; bên trong container, app vẫn lắng nghe `8080`.

### 5.1. Kiểm tra JVM, UID và PID 1

```bash
docker exec java-lab-service java -version
docker exec java-lab-service id
docker exec java-lab-service sh -c 'cat /proc/1/comm'
docker inspect --format '{{json .Config.Entrypoint}}' java-lab-service
docker inspect --format 'memory={{.HostConfig.Memory}} cpus={{.HostConfig.NanoCpus}}' java-lab-service
```

Kết quả dự kiến: Java 21 trong final image; UID/GID là `10001`; PID 1 có tên chương trình `java` khi không có init wrapper; `.Config.Entrypoint` là mảng JSON bắt đầu bằng `java`. Cấu hình CPU và memory hiển thị ở đơn vị Docker API (bytes, nanocpus).

**Không cần shell để chạy ứng dụng**, nhưng image Ubuntu/Jammy được chọn có thể có shell cho bước kiểm tra. Nếu chuyển sang distroless hoặc `scratch`, lệnh `docker exec ... sh` có thể không hoạt động; đó không phải bằng chứng JVM bị lỗi.

### 5.2. Java runtime cần những thứ gì khác?

Tùy ứng dụng, cần kiểm tra:

- **CA trust store và TLS:** HTTPS client trong Java cần certificates/truststore phù hợp; không tắt certificate verification để sửa lỗi.
- **Timezone/locale/charset:** Ứng dụng nên xác định rõ cách lưu timestamp (thường UTC), mã hóa UTF-8 và timezone cần hiển thị.
- **Native dependencies:** JNI, font libraries, OpenSSL/native transport, image processing có thể phụ thuộc Linux distro, glibc/musl và architecture.
- **Writable directories:** Java/JVM hoặc framework có thể cần `/tmp`, heap dump path, cache, upload directories. User không phải root phải có quyền với từng path.
- **Signals & PID 1:** Khi dùng shell wrapper, supervisor hay `init: true`, phải kiểm tra signal forwarding và reaping; không suy từ Dockerfile rằng Java luôn là PID 1 trong mọi cách deploy.

## 6. Docker memory limit khác Java heap limit

**Docker giới hạn cgroup memory của toàn bộ workload**, bao gồm nhiều vùng memory mà JVM sử dụng. `-Xmx` hoặc `-XX:MaxRAMPercentage` chỉ liên quan chủ yếu đến **Java heap**. Heap thấp hơn Docker limit không chứng minh container không thể OOM.

```mermaid
flowchart TB
    C["Container memory hard limit<br/>ví dụ 512 MiB"] --> H["Java heap<br/>-Xmx hoặc MaxRAMPercentage"]
    C --> M["Metaspace + class metadata"]
    C --> T["Thread stacks"]
    C --> N["Code cache / JIT / GC native structures"]
    C --> D["Direct buffers / JNI / native libraries"]
    C --> F["Page cache, tmpfs, process phụ..."]
    H --> G["Cộng dồn memory/cgroup accounting<br/>có thể đạt giới hạn trước khi heap đầy"]
    M --> G
    T --> G
    N --> G
    D --> G
    F --> G
    G --> O["Memory pressure / kernel OOM kill<br/>nếu không reclaim được"]
```

| Vùng/khái niệm | Điều chỉnh/thước đo | Vì sao quan trọng |
| --- | --- | --- |
| Java heap | `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage` | Object allocations, GC |
| Metaspace | `-XX:MaxMetaspaceSize` khi có lý do | Class metadata, classloaders, framework/plugin |
| Thread stacks | `-Xss`, số lượng threads | Nhiều threads có thể tăng native memory đáng kể |
| Direct buffers | `-XX:MaxDirectMemorySize`, thư viện NIO/Netty | Off-heap memory không nằm trong heap budget |
| Code cache & GC structures | JVM tuning và profiling | JIT, compiler, GC cần native memory |
| JNI/native libraries | OS/native allocations | Không thể thấy toàn bộ chỉ từ heap dump |
| OS/container cache | cgroup metrics, RSS, file cache | Cách tính có thể khác cột `docker stats` |
| Tmpfs/log buffers | Giới hạn tmpfs, cgroup, logging | Cũng sử dụng tài nguyên bộ nhớ theo cơ chế host |

**Heap dump** chỉ phản ánh đối tượng và thông tin JVM liên quan heap, không phải bản đồ đầy đủ mọi vùng native memory. Khi kernel kill process vì cgroup OOM, JVM có thể **không có cơ hội tạo heap dump hoặc chạy shutdown hook**.

### 6.1. Cgroup-aware JVM

OpenJDK/HotSpot hiện đại (bao gồm Java 21) **bật `-XX:+UseContainerSupport` theo mặc định** trên Linux, để JVM đọc giới hạn memory/CPU được container cung cấp khi có hỗ trợ phù hợp. Không cần thêm cờ này như một cách “bật Docker” trong Java 21; quan trọng là **xác minh JVM và runtime đang thấy limit đúng**.

Kiểm tra trong image/runtime đang dùng:

```bash
docker run --rm --memory=512m \
  eclipse-temurin:21-jre-jammy \
  java -XX:MaxRAMPercentage=65.0 -XshowSettings:vm -version

docker run --rm --memory=512m \
  eclipse-temurin:21-jre-jammy \
  java -XX:MaxRAMPercentage=65.0 \
  -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'MaxHeapSize|MaxRAMPercentage|UseContainerSupport'
```

`-XshowSettings:vm` có thể in **Max. Heap Size (Estimated)**. `-XX:+PrintFlagsFinal` cho thấy giá trị JVM flags theo thực tế. Không biến một con số trong ví dụ thành cam kết trên mọi JDK/architecture/heap mode; kiểm tra trên **đúng image và memory limit production**.

### 6.2. Công thức tham khảo để lập ngân sách RAM

Ví dụ container được giới hạn `512 MiB`, cấu hình `-XX:MaxRAMPercentage=65.0`:

```text
Container memory limit (ví dụ): 512 MiB
Java maximum heap ước tính:      512 × 65% = 332.8 MiB
Phần chênh lý thuyết:             512 − 332.8 = 179.2 MiB

Phần chênh KHÔNG phải RAM dành sẵn/bảo đảm cho native memory.
```

Đây là **phép tính lập ngân sách sơ bộ**, không phải số liệu JVM đã đo. JVM sizing còn chịu ergonomics/đặc điểm nhỏ của heap, hệ điều hành, limit từ cgroup cha, library allocations và tình trạng tải. **65% chỉ là giá trị minh họa, không phải khuyến nghị cố định** cho mọi dịch vụ.

Nếu ứng dụng dùng nhiều threads, Metaspace lớn, direct buffers hoặc JNI, phần native có thể vượt mức còn lại. Nếu chọn `-Xmx=480m` với container limit `512m`, native overhead rất dễ khiến cgroup OOM trước khi JVM báo `Java heap space`.

### 6.3. Xmx, Xms và MaxRAMPercentage

| Thiết lập | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| Không đặt `-Xmx` hoặc percent | JVM chọn dựa trên ergonomics/container-aware memory | Thử nghiệm/khởi đầu nhưng cần quan sát thực |
| `-Xmx384m` | Giới hạn heap tuyệt đối khoảng 384 MiB | Muốn kiểm soát heap rõ theo kích thước container |
| `-Xms128m` | Mức heap ban đầu/tối thiểu theo JVM | Khi cần cân bằng startup và footprint |
| `-XX:MaxRAMPercentage=65.0` | Maximum heap dựa trên % memory JVM thấy | Triển khai nhiều memory tiers nếu đã đo native headroom |
| `-XX:InitialRAMPercentage=...` | Heap ban đầu theo % memory | Khi không ghi đè bằng `-Xms` |
| `-XX:ActiveProcessorCount=2` | Điều chỉnh số CPU JVM dùng để tính ergonomics | Khi cần kiểm soát pool/GC threads theo benchmark |

Nếu đặt `-Xmx` cố định, nó sẽ **ghi đè việc suy maximum heap từ MaxRAMPercentage**. Đừng đặt cả hai rồi giả định JVM sẽ tự chọn giá trị nhỏ hơn theo một chính sách bạn chưa xác minh. Tương tự, `-Xms` điều khiển initial heap thay vì percent tương ứng.

**Memory limit ≠ reservation:** `--memory=512m` là hard limit; `--memory-reservation` là soft threshold khi có memory pressure. `--memory-swap` lại quản lý giới hạn RAM+swap theo giao diện Docker, phụ thuộc kernel và host swap; không dùng swap để thay RAM cho API cần độ trễ ổn định.

## 7. Quan sát RAM, GC và nguyên nhân container bị kill

### 7.1. Các lớp số liệu cần đối chiếu

```bash
docker stats --no-stream java-lab-service

docker inspect --format \
  'memory={{.HostConfig.Memory}} oom={{.State.OOMKilled}} exit={{.State.ExitCode}}' \
  java-lab-service

docker logs --tail 100 java-lab-service
```

Trong Linux cgroup v2, có thể đọc **nếu các file tồn tại**:

```bash
docker exec java-lab-service sh -c '
  for f in memory.max memory.current memory.peak memory.events; do
    if [ -r "/sys/fs/cgroup/$f" ]; then
      echo "--- $f"; cat "/sys/fs/cgroup/$f"
    fi
  done'
```

Cgroup v1 dùng tên file khác, Docker Desktop có Linux VM, rootless/parent cgroup cũng có thể hạn chế các controller. Không coi việc file `memory.peak` không có là “Docker không giới hạn bộ nhớ”.

`docker stats` cung cấp tổng quan nhưng **không thay thế JVM heap/GC metrics**. Cột memory của Docker CLI trên Linux có thể được điều chỉnh cho cache; cgroup memory.current/RSS/heap used là những đại lượng khác nhau.

### 7.2. Bật log JVM để chẩn đoán trong môi trường thử nghiệm

Cấu hình tham khảo bổ sung khi cần:

```bash
# Ví dụ dùng JVM trong container lab, không khởi chạy server.
docker run --rm --memory=512m \
  eclipse-temurin:21-jre-jammy \
  java -Xlog:os+container=info -Xlog:gc*=info -version
```

Trong ứng dụng thật, có thể điều chỉnh `-Xlog:gc*:stdout:time,uptime,level,tags` (cú pháp phụ thuộc version) để thu thập GC logs mà không cần ghi file không có quyền. Nếu bật Java Flight Recorder/JFR hoặc Native Memory Tracking, phải cân nhắc chi phí tài nguyên, quyền và nơi lưu artifact.

**Native Memory Tracking (NMT)** có thể giúp phân tích một phần memory native của HotSpot:

```text
-XX:NativeMemoryTracking=summary
```

Nhưng công cụ `jcmd` thường thuộc **JDK**, không được bảo đảm có trong JRE runtime image tối giản. Để chẩn đoán chuyên sâu, dùng debug image/tooling đúng phiên bản/namespace và cơ chế hỗ trợ; không phải vì cần debug mà ship JDK/compiler vào tất cả production images.

### 7.3. Phân biệt Java OOME với kernel OOM kill

| Tình huống | Tín hiệu thường thấy | Hành động |
| --- | --- | --- |
| Java heap thiếu | `OutOfMemoryError: Java heap space`, JVM log/exception | Heap profiling, memory leak, GC, size/tải |
| Direct buffer/native allocation thiếu | `OutOfMemoryError: Direct buffer memory` hoặc native allocation failure | Phân tích NIO/Netty/JNI/off-heap |
| Thread stack/native memory | Không tạo được thread, native OOME hoặc resource error | Kiểm tra số thread, `-Xss`, ulimit/pids |
| Kernel cgroup OOM kill | Container có thể thoát `137`, `OOMKilled=true`, memory.events OOM counter | Đọc memory events/host logs; rà soát **toàn bộ** RSS/native/heap |
| Container bị `docker kill` / SIGKILL | Cũng có thể exit `137` | Không kết luận OOM chỉ từ 137 |
| JVM có `ExitOnOutOfMemoryError` | JVM tự thoát khi gặp Java OOME | Restart policy có thể chạy lại nhưng không sửa memory leak |

**Không dùng `--oom-kill-disable` hoặc tăng `-Xmx` vô điều kiện để “chữa” mọi OOM**. Cần đo working set, peak memory, native allocations, CPU/GC pressure và đặc điểm concurrency. Trên CI/shared host, không chạy stress test gây OOM chỉ để kiểm chứng điều này.

## 8. Tín hiệu dừng: từ docker stop đến Java shutdown hook

Khi bạn gọi `docker stop` hoặc `docker compose stop`, Docker yêu cầu tiến trình container dừng bằng một stop signal (mặc định thường là `SIGTERM`, có thể được đổi bởi `STOPSIGNAL`/`stop_signal`). Sau một khoảng grace period, nếu container chưa thoát, Docker có thể dùng **`SIGKILL`** để kết thúc cưỡng bức.

```mermaid
sequenceDiagram
    actor O as Operator
    participant D as Docker Engine
    participant J as Java PID 1
    participant H as Java shutdown hook
    participant W as Worker threads
    O->>D: docker stop --time 15
    D->>J: SIGTERM
    J->>H: JVM bắt đầu shutdown
    H->>J: Đóng ServerSocket<br/>ngừng nhận request
    H->>W: ExecutorService.shutdown()
    W-->>H: Hoàn tất request còn chạy
    H-->>J: Hook kết thúc trước deadline
    J-->>D: Process thoát
    alt Quá timeout hoặc treo
      D->>J: SIGKILL (không chạy hook)
    end
```

**Graceful shutdown** cần hai phía cùng đúng: Docker cho đủ thời gian và ứng dụng chủ động dừng hợp lệ. Chỉ tăng `stop_grace_period` nhưng app không xử lý shutdown hoặc không forward signal thì không giải quyết nguyên nhân.

### 8.1. Vì sao PID 1 quan trọng?

Trong container, tiến trình chính ở **PID 1 của PID namespace** có cách nhận signal và thu hoạch zombie processes đặc biệt. Ví dụ trong Dockerfile:

```dockerfile
# NÊN: exec form, Java chạy trực tiếp.
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

So với:

```dockerfile
# DỄ GÂY LỖI: shell form tạo /bin/sh -c ở giữa.
ENTRYPOINT java -jar /app/service.jar
```

Ở shell form, shell có thể trở thành PID 1 và **không forward SIGTERM** đúng cách cho Java con, khiến Docker phải đợi hết timeout rồi kill. Tương tự trong script entrypoint:

```sh
#!/bin/sh
set -e
# Thực hiện setup thật ngắn, rồi thay shell bằng Java.
exec java -jar /app/service.jar
```

`exec` thay shell bằng Java trong **cùng process**, nên Java nhận signal trực tiếp. Nếu dùng init wrapper (`docker run --init` hoặc Compose `init: true`), init có thể làm PID 1 và forward signal/reap zombie; đây cũng là cách hợp lệ nhưng phải kiểm tra setup thực tế.

### 8.2. STOPSIGNAL, stop timeout và shutdown hook

| Mảnh ghép | Vị trí cấu hình | Vai trò |
| --- | --- | --- |
| `STOPSIGNAL SIGTERM` | Dockerfile | Chọn signal khi Docker yêu cầu stop |
| `--stop-timeout 15` | `docker run` | Thời gian chờ container stop theo cấu hình tạo container |
| `docker stop -t 15` | Docker CLI | Timeout cho lần stop cụ thể |
| `stop_signal: SIGTERM` | Compose service | Chọn stop signal |
| `stop_grace_period: 15s` | Compose service | Thời gian chờ trước khi cưỡng bức |
| `Runtime.addShutdownHook` | Java application | Đóng server, drain công việc, cleanup |
| Framework shutdown hook | Spring Boot/Netty/Jetty/... | Cơ chế lifecycle đã tích hợp cần cấu hình/đo thời gian |

Ví dụ bài lab: hook chờ worker tối đa **8 giây**, Docker đợi **15 giây** để có thời gian đệm cho JVM khởi động hook, log flush và thoát. Đây không phải SLA universal: các request đang xử lý có thể dài hơn 8 giây, và việc dừng khi có phụ thuộc bên ngoài treo cần giới hạn timeout riêng.

## 9. Bài lab dừng Java khi request vẫn đang xử lý

### 9.1. Quan sát stop bình thường

Khi `java-lab-service` đang chạy:

```bash
docker stop -t 15 java-lab-service
docker logs --tail 50 java-lab-service
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  java-lab-service
```

Trong log thường có:

```text
shutdown requested: stop accepting
shutdown hook complete
```

Kết quả thời gian và exit code phụ thuộc nền tảng/JVM/signal; **đừng ép kết luận graceful chỉ từ mã thoát 0 hoặc 143**. Đối chiếu log của hook, thời gian stop, request còn đang xử lý, Docker inspect và ứng dụng.

Khởi động lại container cũ để thử lần nữa:

```bash
docker start java-lab-service
curl --max-time 5 http://127.0.0.1:18088/health
```

`docker start` dùng lại container đã tạo; không cần build lại image và không cập nhật Dockerfile. Nếu cần áp dụng image/cấu hình mới, phải recreate container hoặc dùng Compose `up` theo quy trình.

### 9.2. Thử một request /slow và dừng có kiểm soát

Mở **hai terminal**.

Terminal A (gửi request tốn khoảng 4 giây):

```bash
curl --max-time 10 -v http://127.0.0.1:18088/slow
```

Trong khi request đang xử lý, terminal B:

```bash
docker stop -t 15 java-lab-service
docker logs --tail 50 java-lab-service
```

Nếu `curl` đã kết nối và request đi vào worker **trước khi SIGTERM**, hook đợi worker hoàn tất (tối đa 8 giây trong ví dụ), nên client **có cơ hội nhận** `slow-work-complete`. Nếu dừng quá sớm trước khi server nhận request hoặc hệ thống chậm bất thường, kết quả có thể là connection failure; đây là race timing cần ghi nhận, không nên tô vẽ thành bảo đảm tuyệt đối.

**Câu hỏi kiểm tra:** Vì sao `docker kill --signal=SIGKILL` lại khác `docker stop`? Vì SIGKILL không cho JVM chạy shutdown hooks hoặc flush trạng thái một cách có kiểm soát.

### 9.3. Xác minh exit code và nguyên nhân

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  java-lab-service
docker logs java-lab-service
```

`137` thường biểu diễn SIGKILL, có thể do OOM kill **hoặc** dừng cưỡng bức. `143` thường liên quan SIGTERM trong nhiều môi trường Java/Linux, không tự chứng minh hook đã làm xong mọi công việc. Để đánh giá graceful shutdown, cần nhìn **request success, logs, transaction state, deadline và Docker/kernel events**.

## 10. Docker Compose cho dịch vụ Java

Tạo `compose.yaml` trong **cùng thư mục bài lab có Dockerfile**:

```yaml
services:
  java-api:
    build: .
    image: java-lab-service:1
    ports:
      - "127.0.0.1:18089:8080"
    environment:
      APP_PORT: "8080"
    mem_limit: 512m
    cpus: 1.0
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: unless-stopped
```

**Lưu ý:** Dịch vụ Compose này dùng host port `18089`, khác `18088` của container chạy bằng `docker run`, để tránh xung đột nếu cả hai đang chạy. `mem_limit: 512m` là hard memory limit theo Compose/Engine support; `cpus` ràng buộc CPU; `stop_grace_period` chỉ đặt khoảng chờ trước khi Docker cưỡng bức dừng.

Chạy:

```bash
docker compose -p java-lab-compose config
docker compose -p java-lab-compose up -d --build
docker compose -p java-lab-compose ps
curl --max-time 5 http://127.0.0.1:18089/health

docker compose -p java-lab-compose stop
docker compose -p java-lab-compose logs --tail 30 java-api

# Sau stop, start lại đúng container đã tồn tại.
docker compose -p java-lab-compose start

# Khi hoàn tất lab, dỡ đúng project.
docker compose -p java-lab-compose down
```

**Phân biệt hành vi:** `stop` chỉ dừng container đang chạy, `start` dùng lại container hiện có; `down` xóa container/network Compose quản lý, thường vẫn giữ named volume nếu có; `up` tạo lại container và áp dụng cấu hình mới khi cần.

### 10.1. Các tùy chọn hardening nên cân nhắc

Với dịch vụ Java không cần ghi vào root filesystem, có thể thử cấu hình bổ sung **sau khi đã kiểm chứng thư viện/runtime**:

```yaml
services:
  java-api:
    image: java-lab-service:1
    read_only: true
    tmpfs:
      - /tmp:size=64m
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
```

Đây là **mảnh cấu hình riêng để thảo luận**, không phải file thay thế tự chạy của lab vì không khai báo lại các trường build/ports/stop_grace. `read_only: true` cấm ghi vào root filesystem; `/tmp` có tmpfs để đáp ứng những ứng dụng cần file tạm. Tmpfs tiêu thụ bộ nhớ theo cơ chế kernel và có thể tương tác swap; không đặt heap dumps hoặc uploads cần giữ lâu dài ở đó.

`pids_limit` là giới hạn số tiến trình/threads theo cơ chế pids controller, phải xét thread pool và JVM native threads. Quá thấp có thể khiến Java không tạo được thread ngay khi khởi động.

### 10.2. Healthcheck phải có executable trong final image

Đừng sao chép máy móc:

```dockerfile
# Ví dụ SAI nếu final image không cài curl.
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health || exit 1
```

Nhiều runtime images không chứa `curl`, `wget` hay shell. Nếu cần HEALTHCHECK, dùng **health subcommand trong ứng dụng**, helper executable tối giản được kiểm thử hoặc một công cụ được bổ sung có chủ đích trong final image. Healthcheck cần nhẹ, có timeout, không lộ secret trong stdout/stderr và kiểm tra đúng mục tiêu readiness/liveness.

Compose `depends_on: condition: service_healthy` chỉ có ý nghĩa khi dependency có healthcheck hoạt động. Nó không thay thế việc Java client reconnect nếu dependency lỗi **sau** khi hệ thống đã lên.

## 11. Đóng gói Spring Boot/Maven và Gradle trong dự án thật

Demo dùng `javac` và `jar` trực tiếp vì không có dependencies ngoài JDK. Một dịch vụ Spring Boot hay Java backend có dependencies thường dùng Maven/Gradle trong **builder stage**, tạo executable JAR đã qua test, sau đó chuyển artifact sang runtime stage.

### 11.1. Mẫu Maven multi-stage có artifact name xác định

Giả sử project đã có Maven Wrapper `mvnw`, thư mục `.mvn/`, `pom.xml`, `src/`, và build thực sự tạo **`target/app.jar`** (ví dụ thông qua cấu hình finalName/plugin):

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw

# Cache Maven artifacts của BuildKit; không copy cache vào runtime.
RUN --mount=type=cache,target=/root/.m2 \
    ./mvnw -B -DskipTests dependency:go-offline

COPY src/ src/
RUN --mount=type=cache,target=/root/.m2 \
    ./mvnw -B package

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080/tcp
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=65.0", "-jar", "/app/app.jar"]
```

**Tiền điều kiện bắt buộc:** Build plugin phải thực sự sinh file `target/app.jar`; đây **không phải tên mà mọi Maven project mặc định sinh ra**. Đừng dùng wildcard `target/*.jar` không kiểm soát nếu thư mục có cả `original-*.jar` hoặc nhiều artifact. Nếu app không dùng Spring Boot executable JAR, cách khởi chạy và classpath có thể khác.

Trong một pipeline production, việc chạy test không nên bị bỏ qua: lệnh `./mvnw package` ở trên **không dùng `-DskipTests`**; nếu project thiết kế test ở stage khác phải ghi rõ bằng chứng và điều kiện gate. Để build lại đúng dependencies, cần Maven Wrapper, dependency locking/versioning, repository policies và quản lý artifact cache theo tiêu chuẩn nhóm.

### 11.2. Gradle: nguyên tắc tương tự

Với Gradle Wrapper, có thể build ở stage JDK:

```bash
./gradlew --no-daemon clean test bootJar
```

Rồi copy **đúng JAR do `bootJar` tạo ra** sang final image. Cần kiểm tra tên file thực tế và Gradle toolchain compatibility với Java 21. Không copy cả `.gradle`, `build/classes`, source hoặc caches vào runtime nếu ứng dụng chỉ cần executable JAR.

### 11.3. Layered JAR và jlink

**Layered Spring Boot JAR** có thể giúp tách dependencies khỏi application classes để Docker build cache hiệu quả hơn; phải dùng đúng layertools/layer tooling và version của Spring Boot. **`jlink`** tạo custom Java runtime nhỏ hơn bằng cách chọn module set; muốn dùng an toàn phải phân tích cả reflection, service loaders, crypto, charsets, JDBC/native modules và kiểm thử end-to-end.

Đừng tối ưu kích thước image bằng cách bỏ module hay CA certificates trước khi xác minh chức năng, TLS và observability. Image “nhỏ nhất” không nhất thiết là image **dễ vận hành và an toàn nhất**.

## 12. Bảo mật chuỗi cung ứng và runtime

- **Chọn base image đáng tin và cập nhật:** kiểm soát Java major/minor, distro (Jammy/Alpine), security patch, multi-arch; pin digest khi phát hành và có quy trình bump digest định kỳ.
- **Không chạy root:** `USER 10001:10001` cho runtime. Nếu ứng dụng phải bind privileged port, mount system files hoặc thay quyền host, cân nhắc thay kiến trúc thay vì cấp `--privileged`.
- **Không đưa secrets vào image:** Không `COPY .env`, service-account key hoặc token truy cập repository vào source/image layers. Docker build secrets/SSH mounts chỉ cần bật ở đúng lệnh build được tin cậy.
- **Tách build/run:** Compiler, wrapper, test tools và Maven/Gradle caches thuộc builder, không phải runtime.
- **Quyền filesystem:** JAR/config chỉ đọc, tạo thư mục ghi riêng nếu cần. `read_only` + `tmpfs` có thể phù hợp nhưng phải test.
- **TLS và CA:** Java truststore có thể khác OS CA store; nếu dùng corporate CA, cần tích hợp trust chain được quản lý, không dùng `-Djavax.net.ssl.trustStore` trỏ file không tồn tại hoặc tắt verify.
- **Image scanning/SBOM:** Kiểm tra CVEs của OS/JRE/libraries, license, provenance và dependency graph. Không đánh giá image “an toàn” chỉ dựa trên tag hoặc việc không chứa JDK.
- **Network:** Chỉ publish port cần thiết, dùng Docker network/service DNS giữa các services; xác thực/TLS ở tầng ứng dụng vẫn cần.
- **Health/readiness:** Healthcheck đánh giá có điều kiện; `EXPOSE` không tạo probe, restart policy không tự restart chỉ vì `unhealthy`.
- **Logs/data:** Ghi logs ra stdout/stderr, thiết kế volume cho dữ liệu cần persist và giới hạn retention. Heap dumps và JFR có thể chứa dữ liệu nhạy cảm.

## 13. Những lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Build bằng Java mới hơn runtime | `java -version`, build target/release, dùng runtime compatible |
| `no main manifest attribute` | JAR thiếu `Main-Class` | Kiểm tra artifact/plugin; dùng executable JAR đúng |
| `ClassNotFoundException` / `NoClassDefFoundError` | Thiếu dependency hoặc classpath | Kiểm tra fat JAR/layered JAR, Maven/Gradle packaging |
| `exec: java: not found` | Final image không có Java hoặc PATH sai | Kiểm tra runtime base image và ENTRYPOINT |
| JVM bị OOM dù `-Xmx` nhỏ hơn memory limit | Native/thread/direct/Metaspace + heap vượt cgroup | Kiểm tra memory.current/events, native allocations, thread counts |
| Exit code `137` | Có thể kernel OOM kill hoặc SIGKILL khác | `.State.OOMKilled`, kernel/cgroup logs, sự kiện stop |
| `OutOfMemoryError: Java heap space` | Heap thiếu hoặc leak | Heap/GC metrics, profiling, sizing dựa trên tải |
| Java dừng chậm khoảng 10–15 giây rồi bị kill | SIGTERM không tới Java, shutdown hook treo hoặc grace quá ngắn | Kiểm tra PID 1, exec form, logs, stop_grace_period |
| Request /slow bị cắt | Request chưa được accept trước stop, grace ngắn hoặc worker chưa drain | Graceful server design, drain timeout, client retry |
| Container running nhưng host không vào cổng | Thiếu `-p`, bind sai interface hoặc firewall | `docker port`, app logs, listener `0.0.0.0` |
| `permission denied` khi ghi file | `USER` non-root hoặc rootfs read-only | Tạo writable path/volume đúng ownership, không bật root vô cớ |
| HTTPS/SSL handshake lỗi | CA/truststore, SNI, TLS version hoặc proxy | Kiểm tra truststore và đường TLS, không tắt verify |
| Final image thiếu native library | Base distro/arch khác builder hoặc JNI dependencies | So sánh glibc/musl và platform/ABI, build đúng architecture |
| Heap dump không thấy sau OOM kill | Kernel SIGKILL không cho JVM tạo dump | Giám sát metrics liên tục và thiết kế dump path/volume |
| `docker exec ... jcmd` không có | JRE tối giản không chứa JDK debug tool | Dùng debug tooling phù hợp, không tự ship JDK mọi nơi |
| Build chậm vì tải Maven/Gradle mỗi lần | Cache invalidation hoặc không có BuildKit cache | Multi-stage, phân lớp dependencies và cache mounts |
| Compose restart không nhận JVM flags mới | `restart` không recreate container config | `docker compose up -d` sau review thay đổi |
| Healthcheck luôn unhealthy | Probe phụ thuộc `curl` không có trong final image | Kiểm tra executable và quyền trong runtime image |

### 13.1. Quy trình chẩn đoán theo tầng

```mermaid
flowchart TD
    A["Java service lỗi trong container"] --> B{"Container có chạy?"}
    B -->|"Không"| C["inspect exit code/OOMKilled,<br/>docker logs, JVM startup errors"]
    B -->|"Có"| D{"HTTP/health trả kết quả?"}
    D -->|"Không"| E["Process PID 1, port, bind interface,<br/>Docker network, logs"]
    D -->|"Có"| F{"RAM/latency/GC ổn?"}
    F -->|"Không"| G["Heap + native + cgroup metrics,<br/>GC logs, threads"]
    F -->|"Có"| H{"Dừng graceful được?"}
    H -->|"Không"| I["SIGTERM routing, shutdown hook,<br/>grace period, in-flight requests"]
    H -->|"Có"| J["Kiểm thử deployment, scaling,<br/>security, backup"]
```

## 14. Checklist trước khi đưa Java service vào production

| Kiểm tra | Tiêu chí tối thiểu |
| --- | --- |
| JDK/JRE compatibility | Build và runtime cùng Java major phù hợp, target bytecode xác nhận |
| Final artifact | JAR đã được build/test và đủ dependencies; copy đúng artifact |
| Reproducibility | Base images và dependencies được pin/kiểm soát, có patch cadence |
| Non-root | Runtime user không phải root, chỉ cấp quyền file cần thiết |
| Signal delivery | Java PID 1 hoặc init/wrapper forward SIGTERM được xác minh |
| Graceful shutdown | Đã thử stop khi có request/job; drain và timeout đủ, có rollback |
| Memory budget | Hard container limit, heap target, native overhead, OOM signals được đo |
| CPU | `--cpus`/Compose cpus tương xứng JVM pool/GC/thread behavior |
| Observability | stdout/stderr, health metrics, GC/memory/latency, restart events |
| Security | TLS/CA, secrets không trong image, scan CVE/SBOM, least privilege |
| Filesystem | Config/read-only, `/tmp`, dumps/uploads/logs có storage policy |
| Port/network | Bind đúng interface, `EXPOSE` đúng ngữ nghĩa, publish có kiểm soát |
| Compose | Project name rõ, `stop_grace_period`, resource limits và restart policy được kiểm chứng |
| CI/CD | Build/test, scan, ký/publish artifact, deploy staged/canary và rollback |

## 15. Bài tập thực hành và câu hỏi tự đánh giá

### 15.1. Bài tập từng bước

1. Tạo `GracefulServer.java`, `Dockerfile` và `.dockerignore` như mục 3–4; build `java-lab-service:1`.
2. Chạy container bằng `--memory=512m --cpus=1 --stop-timeout=15` và kiểm thử `curl /health` từ host.
3. Kiểm tra Java version trong final image, UID/GID, `/proc/1/comm`, Docker ENTRYPOINT và hard memory limit.
4. Đọc `-XshowSettings:vm` và `-XX:+PrintFlagsFinal` ở môi trường `--memory=512m`. So sánh heap sizing với phép tính sơ bộ 65%.
5. Dùng `docker stats` và cgroup memory.current/events (nếu v2) để phân biệt container memory với Java heap.
6. Gọi `docker stop -t 15`, xác minh shutdown hook ghi log và container stopped; start lại cùng container.
7. Mở hai terminal: gửi request `/slow` rồi stop giữa lúc xử lý. Ghi lại request completion, log và thời gian stop.
8. Sửa Dockerfile thành shell-form ENTRYPOINT **chỉ trong bản thử**, phân tích vì sao signal forwarding có thể khác. Không áp dụng lên production.
9. Thêm Compose `stop_grace_period: 15s` và `mem_limit: 512m`, dùng `config/up/stop/start/down` theo đúng project.
10. Giả sử app cần 1 GiB heap và nhiều native threads, lập bảng budget container memory có dự phòng native, GC và system pressure; không chạy stress test gây OOM trên host dùng chung.
11. Thiết kế Dockerfile Maven/Gradle riêng cho một project Spring Boot đã có tests và executable JAR; nêu vì sao cần xác định artifact name.
12. Viết checklist triển khai update Java patch version, base digest, CVE scans, non-root runtime và rollback.

### 15.2. Câu hỏi suy luận

1. Vì sao stage build Java dùng JDK nhưng runtime image có thể dùng JRE?
2. Nếu build trên Java 21 và runtime là Java 17, lỗi nào có thể xuất hiện? Vì sao?
3. Vì sao `COPY --from=build` hữu ích cho bảo mật chuỗi cung ứng?
4. `EXPOSE 8080` có làm Java tự bind cổng hoặc publish cổng ra host không?
5. Vì sao `-XX:MaxRAMPercentage=65` không giới hạn **toàn bộ** container memory ở 65%?
6. `-Xmx` và `--memory` bảo vệ những lớp tài nguyên nào khác nhau?
7. Metaspace, thread stacks, direct buffers và JNI có làm container OOM dù heap chưa đầy không?
8. Java 21 có tự nhận biết cgroup memory/CPU không? Làm sao kiểm chứng trên đúng runtime?
9. Vì sao `ENTRYPOINT java -jar app.jar` có thể gặp vấn đề khi Docker gửi SIGTERM?
10. Khi nào `Runtime.addShutdownHook` chạy, và vì sao không chạy với SIGKILL?
11. Vì sao hook chờ 8 giây và Docker chờ 15 giây trong bài lab, thay vì đặt cùng 8 giây?
12. Khi `/slow` bị gián đoạn, ta cần phân biệt request chưa được accept, worker drain timeout và kernel kill ra sao?
13. Exit code `137` có đủ chứng minh Java OOME không? Exit code `143` có đủ chứng minh graceful không?
14. Tại sao `docker compose restart` không tự nhận giá trị `mem_limit` hoặc `stop_grace_period` mới?
15. Vì sao app chạy non-root đôi khi cần writable `/tmp` hoặc volume ngay cả khi JAR chỉ đọc?
16. Vì sao một Spring Boot JAR có dependencies không thể được đóng gói như class-only JAR của lab?

## 16. Dọn lab đúng phạm vi

Sau khi đã hoàn tất thử nghiệm và chắc chắn không cần giữ log/container:

```bash
# Nếu vẫn còn container chạy bằng docker run.
docker rm -f java-lab-service

# Nếu đã chạy thử Compose ở mục 10, dùng đúng project name.
docker compose -p java-lab-compose down

# Chỉ xóa image này nếu chắc chắn không có container khác sử dụng.
docker image rm java-lab-service:1
```

Các lệnh có thể báo `No such container` hoặc image đang được sử dụng nếu bạn chưa tạo/đã xóa đối tượng. Không chạy `docker system prune` hoặc `docker image prune -a` trên shared host để dọn bài thực hành.

Thư mục chứa source lab do người học tạo trên máy host có thể giữ lại để ôn tập; Docker `down` không tự xóa thư mục đó. Nếu thêm heap dump/JFR/volume trong các biến thể lab, chỉ dọn đúng dữ liệu đã kiểm kê và không còn cần.

## 17. Tổng kết các quyết định kỹ thuật

| Quyết định | Lựa chọn ưu tiên trong bài | Điều kiện cần xác minh |
| --- | --- | --- |
| Java build | Temurin 21 JDK | Compiler/build tool/JAR target |
| Java runtime | Temurin 21 JRE | Modules, CA, native libraries, architecture |
| Image layout | Multi-stage, chỉ copy JAR | Artifact, digest, scan và layer cache |
| User | UID/GID 10001 | Filesystem ownership, temporary writes |
| Heap | MaxRAMPercentage 65% **ví dụ** | Cgroup limit, native headroom, tải thực |
| Container memory | `--memory=512m` **ví dụ** | Peak working set, OOM/GC/latency |
| Java process | Exec-form ENTRYPOINT | PID 1 hoặc signal-forwarding init |
| Graceful stop | SIGTERM + shutdown hook | Ngừng accept, drain worker, timeout |
| Docker stop | 15s **ví dụ** | Thời gian job/transaction thực tế |
| Connectivity | Bind `0.0.0.0:8080`, publish loopback host trong lab | Firewall, TLS và service network |
| Compose | `mem_limit` + `stop_grace_period` | Recreate policy, runtime support |

**Kết luận:** Đóng gói dịch vụ Java tốt cần đúng **runtime**, đúng **ngân sách memory cho cả JVM lẫn native**, và một đường **SIGTERM → graceful shutdown → process exit** có thể kiểm thử. Khi ba lớp này được kiểm soát cùng Dockerfile, resource limits và Compose, image mới thực sự là đơn vị triển khai có thể dự đoán và vận hành lâu dài.

## Tài liệu tham khảo

- [Docker Docs — Java language-specific guide](https://docs.docker.com/guides/java/): multi-stage Java builds, Maven/Spring Boot và runtime image.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách builder/runtime và `COPY --from`.
- [Eclipse Temurin official Docker image](https://hub.docker.com/_/eclipse-temurin): JDK/JRE tags, cấu trúc image và custom runtime/jlink.
- [Oracle JDK 21 — The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `UseContainerSupport`, `MaxRAMPercentage`, `Xmx`, `XshowSettings`, `NativeMemoryTracking` và Java flags.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): hard memory limit, CPU constraints và OOM.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): exec/shell ENTRYPOINT, `USER`, `EXPOSE`, `STOPSIGNAL`.
- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, grace timeout và SIGKILL.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--memory`, `--cpus`, `--stop-timeout`, port publishing.
- [Docker Compose Specification — Container](https://docs.docker.com/reference/compose-file/container-spec/): `stop_grace_period`, `stop_signal`, `read_only`, resource limits.
- [Docker Docs — Compose FAQ](https://docs.docker.com/compose/support-and-feedback/faq/): exec-form PID 1 và signal forwarding.
- [Linux kernel documentation — cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): `memory.max`, `memory.current`, `memory.events`.
