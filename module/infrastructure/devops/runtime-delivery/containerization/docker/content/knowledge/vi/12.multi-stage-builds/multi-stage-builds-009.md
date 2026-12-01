# Ví dụ đóng gói ứng dụng Java với bộ công cụ biên dịch và môi trường chạy riêng

Khi triển khai một ứng dụng Java bằng Docker, bạn cần **JDK** để chạy `javac`, `jar` và các công cụ biên dịch/kiểm thử. Nhưng khi ứng dụng đã được đóng gói thành file `.jar`, tiến trình phục vụ người dùng thường chỉ cần **môi trường chạy Java (JRE/JVM)** và những thư viện runtime phù hợp. Đưa toàn bộ JDK, compiler, mã nguồn và cache build vào image phát hành thường làm image cồng kềnh hơn, mở rộng bề mặt tấn công và khiến việc quản lý artifact khó khăn.

**Multi-stage build (build đa giai đoạn)** giải quyết vấn đề đó bằng cách dùng **một stage có bộ công cụ biên dịch** để tạo và kiểm tra artifact, sau đó **một stage runtime riêng** chỉ nhận những file cần chạy. Đây là kỹ thuật cốt lõi trong chương **Build đa giai đoạn** của module Docker về Docker Engine, image/layer, Dockerfile, BuildKit và Compose. Bài học sẽ hướng dẫn một ứng dụng Java 21 hoàn chỉnh, trình bày cách build, kiểm chứng, đo kích thước, quản lý cache, cấu hình tài nguyên, bảo mật và chẩn đoán lỗi khi triển khai.

## 1. Vì sao cần tách JDK và JRE?

**JDK (Java Development Kit)** cung cấp những công cụ phục vụ phát triển như `javac`, `jar`, `javadoc` và các công cụ chẩn đoán/biên dịch khác, bên cạnh khả năng chạy ứng dụng Java. **JRE (Java Runtime Environment)** tập trung vào JVM và các thành phần cần để thực thi mã Java đã biên dịch. Tùy bản phân phối, phiên bản và image, những công cụ cụ thể đi kèm có thể khác nhau.

Với một ứng dụng chỉ triển khai file JAR:

| Nhu cầu | Trong stage build dùng JDK | Trong stage runtime dùng JRE |
|---|---|---|
| Biên dịch `.java` thành `.class` | **Có** — dùng `javac` hoặc Maven/Gradle | Không cần |
| Đóng gói `.class` thành `.jar` | **Có** — dùng `jar` hay plugin build | Không cần |
| Chạy kiểm tra trong lúc build | Có thể chạy bằng JDK/test framework | Thường không bắt buộc |
| Chạy `java -jar app.jar` | Có thể | **Có** — đây là mục tiêu của runtime |
| Mang theo mã nguồn và compiler | Cần cho tác vụ build | **Không cần** nếu chỉ chạy JAR |
| Mang theo thư viện phục vụ runtime | Phụ thuộc app | **Bắt buộc** đối với phần mà app thực sự cần |
| Tài nguyên và bản vá bảo mật | Phải kiểm soát JDK, build tools | Phải kiểm soát JRE, OS packages và dependency runtime |

**Không nên suy rằng JRE luôn nhỏ hơn JDK cùng một tỷ lệ cố định**. Dung lượng phụ thuộc nhà cung cấp, nền Linux, kiến trúc CPU và các module Java có trong image. Multi-stage build chủ yếu cho phép **kiểm soát chính xác những gì đi sang image cuối**, chứ không bảo đảm mọi trường hợp image sẽ nhỏ nhất có thể.

### 1.1. Nếu chỉ dùng một stage thì sao?

Một Dockerfile đơn giản có thể là:

~~~dockerfile
FROM eclipse-temurin:21-jdk
WORKDIR /app
COPY src ./src
RUN mkdir -p classes \
    && javac --release 21 -d classes src/main/java/org/example/App.java \
    && jar --create --file app.jar --main-class org.example.App -C classes .
CMD ["java", "-jar", "app.jar"]
~~~

Image này chạy được nếu file nguồn và ứng dụng đúng, nhưng **stage cuối cũng là stage dùng JDK**: image có thể giữ compiler, công cụ phát triển và phần source đã `COPY`. Nếu sau đó thêm `RUN rm -rf src classes`, nội dung source ở layer trước vẫn có thể tồn tại trong lịch sử image. Dọn ở layer sau **không tự loại bỏ layer cũ**.

Với multi-stage, stage cuối bắt đầu từ một `FROM` **hoàn toàn khác** và chỉ copy artifact cần thiết:

~~~mermaid
flowchart LR
    SRC["Mã nguồn Java"] --> JDK["Stage build<br/>JDK 21, javac, jar"]
    JDK --> JAR["app.jar đã biên dịch"]
    JAR --> TEST["Stage test<br/>kiểm tra artifact"]
    TEST --> RUNTIME["Stage runtime<br/>JRE 21 + app.jar"]
    RUNTIME --> CONTAINER["Container production<br/>java -jar app.jar"]
    JDK -.->|"Không copy"| OMIT["Source / compiler / cache build<br/>không đi sang runtime"]
~~~

Chỉ những file **được copy có chủ đích** và nội dung từ image nền runtime trở thành filesystem của image cuối. BuildKit vẫn có thể lưu các kết quả stage trung gian trong **build cache** để lần build tiếp theo nhanh hơn; đó là vùng cache của builder, **không đồng nghĩa chúng nằm trong runtime image**.

## 2. Kiến trúc multi-stage và các chỉ thị cần hiểu

Một Dockerfile có thể chứa nhiều chỉ thị `FROM`. Mỗi `FROM` bắt đầu một **stage** với filesystem và môi trường riêng.

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
# Compile source, tạo file JAR

FROM build AS test
# Kiểm tra artifact đã build

FROM eclipse-temurin:21-jre AS runtime
# Chỉ COPY JAR, chạy bằng java
~~~

Trong ví dụ:

- `AS build` đặt **tên cho stage**, cho phép tham chiếu bằng `COPY --from=build`.
- `FROM build AS test` tạo một stage kế thừa kết quả của stage `build`, để chạy kiểm tra.
- `FROM eclipse-temurin:21-jre AS runtime` bắt đầu lại từ image JRE, **không tự kế thừa filesystem của stage build/test**.
- `COPY --from=test /work/app.jar /app/app.jar` lấy **đúng artifact** từ filesystem của stage `test` sang runtime.
- `WORKDIR`, `ENV`, `USER`, `CMD` và `ENTRYPOINT` cần được xác định ở **stage runtime** nếu chúng phải có hiệu lực trong container cuối.

### 2.1. Vì sao nên đặt tên stage?

Docker cũng cho phép `COPY --from=0`, tham chiếu stage theo chỉ số từ 0. Nhưng khi thêm hoặc sắp xếp lại `FROM`, chỉ số có thể thay đổi và trở nên khó đọc. Tên như `build`, `test`, `runtime` diễn đạt mục đích và an toàn hơn khi duy trì Dockerfile.

### 2.2. Stage cuối có ý nghĩa gì?

Với `docker build -t java-demo:runtime .` không truyền `--target`, builder thường xuất **stage cuối** làm image kết quả — trong Dockerfile của bài này là `runtime`. Khi dùng `--target build`, bạn chủ động chọn image của stage build để kiểm tra hoặc debug.

BuildKit chỉ cần thực thi những stage nằm trong **đồ thị phụ thuộc** của target đang build. Nếu runtime copy artifact từ stage `test`, việc build runtime phải xử lý dependency chain `build → test → runtime`. Nhờ vậy, có thể thiết kế một bài kiểm tra bắt buộc trước khi copy artifact vào image phát hành.

### 2.3. Copy từ stage khác không phải mount volume

`COPY --from=test` thực hiện trong **lúc build** để đưa dữ liệu vào layer của image kết quả. Nó khác:

- `docker run -v ...`: mount volume/bind mount **lúc chạy** container.
- `RUN --mount=type=cache`: vùng cache tạm **trong bước build** để tăng tốc công cụ.
- `RUN --mount=type=secret`: cấp bí mật tạm cho một bước build mà không tự đưa secret vào layer.
- `docker cp`: copy file đến hoặc từ **container đang tồn tại**, không định nghĩa image artifact.

Nhầm các cơ chế này dẫn tới lỗi “runtime image không thấy file” hoặc vô tình đưa dữ liệu không cần thiết vào image cuối.

## 3. Chuẩn bị ứng dụng Java 21 tự chứa

Để tập trung vào ranh giới JDK/JRE, ví dụ chính dùng **Java chuẩn, không có dependency bên ngoài và không cần Maven/Gradle**. Ứng dụng cung cấp endpoint HTTP `/`, endpoint `/health`, đồng thời có chế độ `--self-test` phục vụ một stage kiểm thử độc lập.

Chương trình dùng module `jdk.httpserver`, có trong bộ runtime Java 21 đầy đủ của những image Temurin tương ứng. Khi sử dụng runtime đã được thu gọn riêng bằng `jlink` hoặc image Java tùy biến, phải bảo đảm module này vẫn hiện diện.

Tạo thư mục thực hành trống:

~~~text
java-multistage-lab/
├── Dockerfile
├── .dockerignore
├── compose.yaml              # Tạo ở mục 8
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

Thư mục này là **dự án thực hành độc lập**. Các tên image, container, cổng và file đều dùng cho bài học; không áp dụng lệnh xóa/làm sạch lên hệ thống khác khi chưa xác nhận phạm vi.

### 3.1. Nội dung `App.java`

~~~java
package org.example;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class App {
    private App() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--self-test".equals(args[0])) {
            if (!"21".equals(System.getProperty("java.specification.version"))) {
                throw new IllegalStateException("Java 21 required");
            }
            System.out.println("self-test=PASS");
            return;
        }

        String message = System.getenv()
                .getOrDefault("APP_MESSAGE", "hello-from-java");

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", 8080), 0);

        server.createContext("/", exchange -> {
            String body = "/health".equals(exchange.getRequestURI().getPath())
                    ? "ok\n" : message + "\n";
            byte[] data = body.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, data.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(data);
            }
        });

        CountDownLatch stopped = new CountDownLatch(1);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            System.out.println("shutdown-requested");
            server.stop(1);
            stopped.countDown();
        }));

        server.start();
        System.out.println("server-ready port=8080");
        stopped.await();
    }
}
~~~

Điều cần hiểu:

- `HttpServer` là công cụ HTTP đơn giản để minh họa build/deploy; **không phải framework production**, không thay thế TLS, giới hạn request, auth, timeout, metrics hay một server đã được kiểm thử tải.
- `--self-test` kiểm tra tính sẵn sàng của artifact về mặt khởi chạy/phiên bản Java và thoát. Đây chỉ là **smoke test tối thiểu**, không thay thế unit/integration tests.
- `APP_MESSAGE` là biến môi trường **không nhạy cảm** được đọc ở **lúc chạy container**, không cần rebuild image khi chỉ đổi nội dung thông báo.
- `0.0.0.0:8080` cho phép ứng dụng nhận kết nối ở interface bên trong container. Cần dùng `-p` hoặc cấu hình Compose nếu muốn publish ra host.
- Shutdown hook chạy khi JVM xử lý yêu cầu kết thúc có trật tự; `CountDownLatch` giữ main thread sống đến khi tiến trình shutdown. Khi Docker gửi `SIGTERM` và JVM xử lý bình thường, log có thể xuất hiện `shutdown-requested`. `SIGKILL` không cho ứng dụng cơ hội chạy hook.

**Tách compiler khỏi runtime không tự đảm bảo graceful shutdown**. Điều đó vẫn phụ thuộc ứng dụng và cách ENTRYPOINT/CMD/PID 1 được cấu hình.

### 3.2. `.dockerignore`

Tạo file:

~~~text
.git
.gitignore
.idea/
.vscode/
target/
build/
out/
classes/
*.class
*.jar
.env
.env.*
logs/
.DS_Store
~~~

File `.dockerignore` loại bỏ output build cũ, metadata của editor/Git và dữ liệu không cần thiết khỏi **build context**. Như vậy các thay đổi ngoài mã nguồn không gây invalidation không đáng có, và giảm rủi ro `COPY` nhầm file nhạy cảm.

Vì bài lab chỉ `COPY` đúng file `App.java`, không cần gửi nguyên repository vào stage build. Không coi `.dockerignore` là secret manager: nếu đã commit credential vào Git, chỉ thêm dòng ignore không xóa nó khỏi lịch sử.

## 4. Dockerfile hoàn chỉnh: JDK → test → JRE

Tạo `Dockerfile` ở thư mục gốc của lab:

~~~dockerfile
# syntax=docker/dockerfile:1

# Stage 1: Có JDK để biên dịch và đóng gói.
FROM eclipse-temurin:21-jdk AS build
WORKDIR /work

COPY src/main/java/org/example/App.java \
     src/main/java/org/example/App.java

RUN mkdir -p classes \
    && javac --release 21 --add-modules jdk.httpserver \
       -encoding UTF-8 \
       -d classes src/main/java/org/example/App.java \
    && jar --create --file app.jar \
       --main-class org.example.App -C classes .

# Stage 2: Kiểm tra artifact trên môi trường JDK.
FROM build AS test
RUN java --add-modules jdk.httpserver -jar /work/app.jar --self-test

# Stage 3: Image phát hành chỉ dùng môi trường chạy Java.
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

COPY --from=test --chown=10001:10001 /work/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "--add-modules", "jdk.httpserver", "-jar", "/app/app.jar"]
~~~

Dockerfile này có **ba stage với hai loại image nền**:

| Stage | Image nền | Việc làm | Có mặt trong image runtime cuối? |
|---|---|---|---|
| `build` | `eclipse-temurin:21-jdk` | Copy source, chạy `javac` và `jar` | Chỉ file JAR được chọn để copy |
| `test` | Kế thừa `build` | Thực thi `java -jar ... --self-test`; lỗi nếu exit khác 0 | Không mang theo JDK/source; chỉ làm nguồn lấy JAR |
| `runtime` | `eclipse-temurin:21-jre` | Nhận `app.jar`, cấu hình user/cổng/ENTRYPOINT | **Có — đây là image được chạy** |

**Vì sao `COPY --from=test` thay vì `--from=build`?** Để runtime phụ thuộc stage `test`. Khi build target `runtime`, BuildKit phải tạo được output stage `test` (hoặc tái sử dụng cache kết quả kiểm thử đã hợp lệ), giúp tránh bỏ qua bước smoke test theo cấu trúc Dockerfile. Đây không phải sự thay thế cho pipeline test chuyên nghiệp; khi source/test thay đổi, cần có quy trình kiểm thử phù hợp.

### 4.1. Giải thích các chỉ thị quan trọng

**`FROM ... AS build`**: khởi tạo stage có JDK. Tên stage giúp `COPY --from` dễ đọc và không phụ thuộc thứ tự số.

**`WORKDIR /work`**: xác định thư mục làm việc khi copy/compile. Đường dẫn source dùng trong `COPY` là tương đối với **build context**; đường dẫn đích tương đối với `WORKDIR`. Đường dẫn trong `RUN` cũng dựa trên `WORKDIR` nếu không chỉ định tuyệt đối.

**`javac --release 21`**: biên dịch mã phù hợp Java 21. `--add-modules jdk.httpserver` cho compiler biết module cần dùng. File `.class` được đặt ở `/work/classes` theo tên package `org.example`.

**`jar --create --main-class org.example.App`**: tạo JAR có manifest chứa main class, để `java -jar` biết entrypoint của ứng dụng. Nếu thiếu main class hoặc JAR bị lỗi, runtime có thể báo `no main manifest attribute` hoặc `Could not find or load main class`.

**`FROM ... AS runtime`**: khởi tạo filesystem từ image JRE, **không kế thừa compiler và source** chỉ vì chúng xuất hiện ở các stage trên.

**`COPY --from=test --chown=10001:10001`**: copy artifact và đặt owner phù hợp với user runtime. File JAR thường vẫn đọc được bằng chế độ mặc định; `--chown` giúp quyền sở hữu rõ ràng khi đổi chính sách filesystem.

**`USER 10001:10001`**: chạy ứng dụng bằng UID/GID không phải root. Người dùng số này không nhất thiết có tên trong `/etc/passwd`; Java có thể cần thư mục ghi tạm hoặc HOME phù hợp tùy ứng dụng. Đừng dùng `USER root` mặc định trong runtime chỉ để tránh lỗi quyền.

**`EXPOSE 8080`**: khai báo ý định ứng dụng nghe cổng 8080 bên trong container; **không tự mở cổng trên host**.

**`ENTRYPOINT ["java", ...]`**: dùng **exec form**, tránh shell wrapper thừa; Java làm tiến trình chính/PID 1 trong cấu hình Docker thông thường khi không chèn init. JVM vẫn cần shutdown logic phù hợp khi nhận SIGTERM.

### 4.2. Vì sao dùng cùng Java major version?

Stage build dùng **Java 21**, runtime cũng dùng **Java 21**. Nếu compile cho Java 21 nhưng chạy trên Java 17, JVM có thể báo lỗi:

~~~text
UnsupportedClassVersionError: ... has been compiled by a more recent version
~~~

`javac --release 21` xác định mức ngôn ngữ/API đầu ra, không “biến” Java 17 thành runtime tương thích. Về nguyên tắc, class được biên dịch nhắm Java cũ hơn có thể chạy trên runtime Java mới hơn trong phạm vi tương thích; nhưng với ứng dụng production cần kiểm thử và quản lý phiên bản runtime rõ ràng.

Với JAR có **native libraries/JNI**, còn phải tương thích hệ điều hành, kiến trúc CPU và libc của runtime. Multi-stage **không tự bảo đảm** rằng một binary được compile ở môi trường bất kỳ sẽ chạy trên nền Linux khác.

### 4.3. Không copy nguyên thư mục build

Những lệnh sau **không phù hợp** với mục tiêu tách công cụ:

~~~dockerfile
# Không nên: copy cả mã nguồn, output tạm, cache vào runtime
COPY --from=build /work /app

# Không nên: đưa nguyên JDK sang image JRE
COPY --from=build /opt/java /opt/java
~~~

Thay vào đó chỉ copy `app.jar`, file cấu hình công khai, thư viện native thật sự cần và những resource runtime đã được xác minh. **Không copy secret, file .env, cache package, chứng chỉ riêng hoặc token build vào image**.

## 5. Build và kiểm chứng từng stage

Đứng trong thư mục `java-multistage-lab` chứa Dockerfile và `src`.

### 5.1. Xây image runtime

~~~bash
docker build --progress=plain -t java-multistage:lab .
~~~

BuildKit sẽ xử lý stage `build`, stage `test` theo dependency, rồi stage `runtime`. Lần build đầu có thể cần tải image JDK/JRE nền; các lần sau có thể tận dụng layer/cache nếu đầu vào chưa đổi.

Nếu hệ điều hành người học dùng PowerShell, lệnh Docker một dòng này vẫn chạy được khi Docker Desktop/Linux Engine đã sẵn sàng.

Dấu hiệu thành công: trong output của stage test xuất hiện:

~~~text
self-test=PASS
~~~

Nếu bước test được phục hồi từ cache, dòng log có thể hiển thị `CACHED` thay vì in lại `self-test=PASS`; không được xem đây là bằng chứng test vừa được thực thi. Khi cần chạy kiểm tra thật trên CI, cần có chiến lược invalidation cache hoặc bước test riêng ngoài build.

### 5.2. Build stage compile để quan sát khác biệt

~~~bash
docker build --target build -t java-multistage:builder .
docker image ls java-multistage
docker image inspect java-multistage:lab --format 'id={{.Id}} size={{.Size}}'
docker image inspect java-multistage:builder --format 'id={{.Id}} size={{.Size}}'
~~~

Bạn sẽ thấy hai image **khác nhau**:

- `java-multistage:builder` chứa nội dung stage `build`: JDK, source và output compile.
- `java-multistage:lab` là stage `runtime`: JRE và file JAR đã copy.

Thông thường runtime nhỏ hơn builder trong bài lab này, nhưng **dung lượng hiển thị** không phải số byte ổ đĩa tăng thêm. Các image có thể chia sẻ layer/cache với các image đã tồn tại. Số liệu tuyệt đối thay đổi theo phiên bản image nền và backend lưu trữ.

**Nếu dùng `docker build --target test -t java-multistage:test .`**, bạn sẽ nhận một image có nội dung stage kiểm thử, không phải image runtime phát hành. Tùy `--target` mà Docker xuất target khác nhau; đừng push nhầm tag của stage build/test lên registry production.

### 5.3. Kiểm tra runtime có Java, không cần compiler

~~~bash
docker run --rm --entrypoint java java-multistage:lab -version
docker run --rm --entrypoint sh java-multistage:lab \
  -c 'command -v javac >/dev/null && echo compiler-found || echo compiler-not-in-runtime'
~~~

Lệnh thứ hai dùng shell có trong image Temurin được chọn và kiểm tra `javac` qua `PATH`. Kết quả mong đợi là `compiler-not-in-runtime`. Với image distroless/tối giản không có `sh`, cần dùng phương án kiểm tra khác, không suy luận image lỗi chỉ vì shell vắng mặt.

Việc không có `javac` cho thấy mục tiêu tách công cụ đã đạt ở mức ví dụ; **không phải bằng chứng image không còn lỗ hổng bảo mật**. Phải kiểm tra JRE, thư viện OS, dependency và artifact.

### 5.4. Kiểm tra filesystem và image history

~~~bash
docker image history --no-trunc java-multistage:lab
docker image inspect java-multistage:lab --format '{{json .Config.Entrypoint}}'
docker image inspect java-multistage:lab --format '{{json .Config.User}}'
docker image inspect java-multistage:lab --format '{{json .Config.ExposedPorts}}'
~~~

Đọc history và image config giúp biết image runtime được định nghĩa thế nào. Chỉ từ `history` không thể chứng minh tuyệt đối rằng image không chứa file nhạy cảm; cần xem cả nội dung các layer, những gì được `COPY` và cách ứng dụng tạo artifact.

## 6. Chạy container Java từ image JRE

### 6.1. Chạy API và kiểm tra HTTP

~~~bash
docker run -d \
  --name java-multistage-app \
  -p 127.0.0.1:8080:8080 \
  -e APP_MESSAGE=hello-from-docker \
  java-multistage:lab
~~~

Trong PowerShell, có thể nhập toàn bộ lệnh `docker run -d --name java-multistage-app -p 127.0.0.1:8080:8080 -e APP_MESSAGE=hello-from-docker java-multistage:lab` trên một dòng.

Kiểm tra:

~~~bash
docker ps --filter name=java-multistage-app
docker logs --tail 30 java-multistage-app
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Với PowerShell, dùng `curl.exe` để tránh khác biệt alias trên một số phiên bản. Kết quả mong đợi lần lượt:

~~~text
hello-from-docker
ok
~~~

`docker run -e APP_MESSAGE=...` thay đổi hành vi ứng dụng khi chạy **mà không cần biên dịch lại JAR**. Đây là lợi ích của việc tách **artifact bất biến** khỏi **cấu hình không nhạy cảm theo môi trường**.

### 6.2. Kiểm tra PID 1, stop signal và graceful shutdown

~~~bash
docker top java-multistage-app
docker stop -t 15 java-multistage-app
docker logs --tail 30 java-multistage-app
docker inspect java-multistage-app --format 'exit={{.State.ExitCode}}'
~~~

Dấu hiệu mong đợi khi JVM nhận và xử lý SIGTERM bình thường là log `shutdown-requested` rồi container kết thúc. Nếu ứng dụng không dừng trong thời gian chờ, Docker có thể dùng SIGKILL, lúc đó shutdown hook không bảo đảm chạy.

Trong production, cần đo thời gian dừng thực tế của API, request đang xử lý, kết nối database/queue, khả năng flush dữ liệu và readiness; lab chỉ có HTTP server đơn giản.

Dọn container lab:

~~~bash
docker rm java-multistage-app
~~~

Nếu container vẫn chạy do sai khác môi trường, xác định nguyên nhân qua `docker ps -a` và log trước khi dùng `docker rm -f`.

### 6.3. Phân biệt stop/start với triển khai image mới

Sửa `App.java`, build lại `java-multistage:lab` rồi `docker restart` container **đã tạo** sẽ không làm container đó tự chuyển sang image ID mới. Quy trình triển khai phải **tạo container mới** từ image đã build và kiểm tra ứng dụng.

Đừng dùng `docker restart` như một cơ chế phát hành bản mới. Với Docker Compose, `docker compose up -d --build` hỗ trợ build và tái tạo service khi image/cấu hình thay đổi.

## 7. Dung lượng, layer và cache trong multi-stage build

### 7.1. Vì sao runtime có thể gọn hơn?

Image runtime bắt đầu ở `eclipse-temurin:21-jre` và chỉ copy `app.jar`. Nó không cần chứa:

- `javac`, `jar` và các công cụ dành cho phát triển ở JDK.
- File `App.java`, thư mục `classes` và output compile tạm.
- Bộ công cụ Maven/Gradle và phần lớn cache dependency build, nếu dự án có dùng chúng.
- Source/test/resources chỉ phục vụ quá trình build mà không cần khi chạy.

Nhưng cần hiểu **builder image và build cache có thể vẫn chiếm dung lượng trong Docker Engine**. Multi-stage giúp image phát hành gọn hơn; nó **không tự dọn sạch toàn bộ cache** của máy đang build.

Kiểm tra:

~~~bash
docker image ls java-multistage
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` hiển thị cache theo builder được chọn nếu Buildx hỗ trợ. `docker system df` thống kê những phần Docker quản lý, không đồng nhất với phép đo trực tiếp file VHDX của Docker Desktop hoặc mọi filesystem của host.

### 7.2. Build cache và package-manager cache là khác nhau

Với Dockerfile chính sử dụng `javac`, BuildKit có thể reuse kết quả `COPY`/`RUN` khi file nguồn và các input liên quan không đổi. Nếu sửa `App.java`, bước biên dịch và các bước phụ thuộc cần chạy lại.

Với dự án Maven/Gradle, còn có **package-manager cache** (ví dụ Maven repository `~/.m2` hoặc Gradle cache `~/.gradle`). BuildKit cache mount có thể giúp giữ dependency tải về khi một bước cài/build bị invalidated, nhưng:

- `RUN` được **build cache hit** thì không có Maven/Gradle thực thi; package cache không được truy cập.
- `RUN` cần chạy lại thì cache của Maven/Gradle có thể giảm việc tải dependency, nếu mount còn dữ liệu hợp lệ.
- Nội dung cache mount không tự đi vào runtime image; chỉ những artifact được `COPY --from` sang runtime được đưa qua.
- Cache là **tối ưu**, không phải nơi lưu artifact nguồn chân lý hay credential dài hạn; build phải thành công khi cache rỗng.

### 7.3. Đặt thứ tự COPY để tránh invalidation không cần thiết

Trong ứng dụng Maven thật, `pom.xml` và lock/dependency metadata thường thay ít hơn source Java. Tách chúng ra trước `COPY src` giúp BuildKit reuse kết quả chuẩn bị dependency tốt hơn.

Với lab không có dependency ngoài, việc `COPY` đúng một file source đã đủ minh họa. Đừng copy cả repository vào build trước khi cần, vì thay README/test output có thể làm mất cache bước biên dịch không cần thiết.

## 8. Docker Compose: vận hành runtime image như một service

Tạo file `compose.yaml` trong thư mục lab:

~~~yaml
services:
  java-app:
    build:
      context: .
      target: runtime
    image: java-multistage:lab
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      APP_MESSAGE: "hello-from-compose"
    init: true
    stop_grace_period: 20s
    restart: unless-stopped
    mem_limit: 256m
    read_only: true
    tmpfs:
      - /tmp
~~~

Ý nghĩa các thành phần:

- `build.target: runtime` yêu cầu Compose xuất **đúng stage runtime**, tránh dùng nhầm stage build/test.
- `image` đặt tag cho image phát hành cục bộ.
- `ports` publish dịch vụ trên **loopback host**, phù hợp lab khi không cần mở cho mạng bên ngoài.
- `environment` là cấu hình khi tạo container, **không phải bí mật**. Với password/token cần secret manager hoặc mount runtime phù hợp.
- `init: true` cho Docker dùng init nhỏ để chuyển tiếp tín hiệu và thu gom tiến trình mồ côi; Java không còn trực tiếp là PID 1 trong trường hợp này.
- `stop_grace_period` cho ứng dụng thời gian dừng mềm.
- `restart: unless-stopped` quản lý hành vi restart khi container kết thúc; không tự build image mới.
- `mem_limit` minh họa giới hạn bộ nhớ container; cần đo heap/native memory của JVM và tài nguyên thật thay vì chọn 256 MiB cho mọi ứng dụng.
- `read_only: true` làm root filesystem của container chỉ đọc; `tmpfs: /tmp` cho phép ghi dữ liệu tạm khi cần. Ứng dụng có đường dẫn ghi khác cần mount thích hợp.

Chạy:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 java-app
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/
~~~

Dự kiến endpoint `/health` trả `ok`; endpoint `/` trả `hello-from-compose`.

Thử stop/dọn:

~~~bash
docker compose stop
docker compose logs --tail 30 java-app
docker compose down
~~~

`docker compose down` xóa các container/network do dự án quản lý theo phạm vi lệnh, **không mặc nhiên xóa named volume** nếu sau này dự án bổ sung volume. Không thêm `--volumes` chỉ để dọn bài lab khi chưa kiểm tra dữ liệu cần lưu.

### 8.1. Khi đổi mã nguồn và redeploy

Sửa `App.java` rồi chạy `docker compose up -d --build` để build lại image, đồng bộ service và tái tạo container nếu image/cấu hình thay đổi. Dùng:

~~~bash
docker compose ps
docker compose logs --tail 30 java-app
docker compose images
~~~

Cần phân biệt **image build mới** với **container cũ**. Việc thay Dockerfile không thay config của container đang chạy chỉ bằng restart.

## 9. Biến thể thực tế: dự án Java dùng Maven hoặc Gradle

Nhiều dự án Java dùng Maven/Gradle để giải quyết dependency, biên dịch, chạy test và đóng gói artifact. Multi-stage vẫn giữ nguyên ý tưởng: **builder có build tool + JDK**, còn **runtime chỉ có JRE và artifact**.

### 9.1. Ví dụ Maven với BuildKit cache mount

Giả sử một dự án Maven đã có `pom.xml`, mã nguồn `src`, các bài test và cấu hình tạo **file JAR có tên chính xác `app.jar`**, có manifest `Main-Class` hoặc bootable JAR phù hợp. Một Dockerfile minh họa:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN --mount=type=cache,id=java-m2-cache,target=/root/.m2 \
    mvn -B -ntp dependency:go-offline

COPY src ./src
RUN --mount=type=cache,id=java-m2-cache,target=/root/.m2 \
    mvn -B -ntp verify

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Đây là biến thể cho dự án Maven thực tế, không phải Dockerfile của lab `javac` ở mục 4.** Muốn chạy nguyên mẫu Maven này, dự án phải có POM tạo đúng file `target/app.jar` và JAR có thể khởi chạy bằng `java -jar`. Với Maven thông thường, chỉ tạo JAR bằng plugin mặc định chưa chắc đã tạo manifest Main-Class hoặc đóng gói thư viện bên thứ ba.

Nếu ứng dụng có dependency ngoài và JAR không phải **fat/uber/bootable JAR**, copy duy nhất file JAR có thể chưa đủ; cần đóng gói dependency đúng cách, hoặc copy runtime libraries theo cấu trúc classpath được thiết kế rõ ràng. Không nên copy nguyên `~/.m2` sang image runtime chỉ để “đủ thư viện”.

**`mvn verify`** trong Dockerfile mẫu chạy vòng đời build/test theo cấu hình POM, khác với `mvn package -DskipTests`. Các kiểm tra nào thực sự được chạy phụ thuộc plugin và dự án; pipeline CI vẫn cần test phù hợp, kiểm soát network, flaky tests, chất lượng artifact và bảo mật dependency.

### 9.2. Gradle cũng cùng nguyên tắc

Với Gradle, thường dùng image builder có JDK + Gradle hoặc dùng Gradle Wrapper từ repository:

~~~dockerfile
# Ví dụ khái niệm, không thay thế cấu hình dự án thật
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY gradlew settings.gradle.kts build.gradle.kts ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
COPY src ./src
RUN --mount=type=cache,target=/root/.gradle \
    ./gradlew --no-daemon build
~~~

Stage cuối của một dự án Gradle vẫn sẽ bắt đầu `FROM eclipse-temurin:21-jre`, sau đó `COPY --from=build` **đúng JAR có khả năng chạy**. Nếu dùng Spring Boot Gradle plugin, tên và nội dung boot JAR có thể khác JAR thông thường. Phải cấu hình tên artifact hoặc copy theo đường dẫn đã xác minh, không dựa vào wildcard có thể khớp nhiều JAR (ví dụ cả plain JAR lẫn boot JAR).

Với **Gradle Wrapper**, tập tin `gradle/wrapper/gradle-wrapper.jar` là phần của wrapper phải được quản lý và xác minh nguồn tin cậy; không tự bỏ nó khỏi context rồi kỳ vọng `./gradlew` tải/build đúng.

### 9.3. Tối ưu đúng mục tiêu

| Mục tiêu | Thực hành |
|---|---|
| Không cài dependency lại khi chỉ sửa Java source | Tách `COPY pom.xml`/metadata trước `COPY src` khi phù hợp |
| Tái sử dụng dependency khi bước Maven/Gradle chạy lại | BuildKit `RUN --mount=type=cache` đúng đường dẫn/user |
| Không đưa compiler/build tool vào runtime | `FROM JRE AS runtime` và `COPY --from=build` chỉ artifact cần chạy |
| Giữ runtime image dễ chạy | Tạo bootable JAR hoặc cấu trúc classpath đầy đủ |
| Chạy test trước phát hành | Stage/test task phụ thuộc vào build runtime, đồng thời có test CI rõ ràng |
| Build đa kiến trúc | Kiểm tra bytecode, native libraries, platform và digest theo kiến trúc |
| Kiểm soát chuỗi cung ứng | Pin image/dependency, dùng SBOM/scanner, build secrets, xác minh artifact |

## 10. Bảo mật image runtime và chuỗi cung ứng

Multi-stage build tạo một **ranh giới artifact**, nhưng bản thân nó không phải công cụ bảo mật tuyệt đối.

### 10.1. Giữ runtime image tối thiểu và đúng quyền

- Chỉ copy **JAR và runtime resources** cần thiết; tránh copy source, test data, output build thừa hoặc các công cụ tải package.
- Dùng `USER` không phải root và mở những quyền/mount thực sự cần; `EXPOSE` không phải cơ chế firewall.
- Hạn chế ghi vào filesystem container; dùng volume cho dữ liệu bền vững và tmpfs hoặc vùng tạm phù hợp khi cần.
- Kiểm tra JRE image có những OS libraries/JVM modules nào; runtime càng gọn không đồng nghĩa không có lỗ hổng.
- Sử dụng cấu hình CPU/RAM/PID phù hợp. JVM có heap, native memory, thread stack, metaspace, JIT code cache; **giới hạn memory của container không bằng giới hạn heap JVM**.

### 10.2. Đừng đưa bí mật vào layer build rồi tin rằng runtime đã an toàn

Multi-stage build giúp runtime không tự kế thừa các file ở builder, nhưng:

- Nếu token đã đi vào image layer hoặc cache của **stage build**, nó vẫn có thể xuất hiện trong build cache, artifact trung gian hoặc logs của CI dù không được copy sang runtime.
- Nếu artifact được copy chứa token hoặc file cấu hình nhạy cảm, token vẫn đến runtime.
- `ARG` và `ENV` không phải cơ chế cấp bí mật an toàn cho build.
- Dùng **BuildKit secret mount** cho dependency private và SSH mount đúng trường hợp, kết hợp kiểm soát quyền, log, cache và builder.
- Với secret mà ứng dụng **cần lúc chạy**, dùng cơ chế runtime secret riêng; không bake nó vào JAR hoặc Dockerfile.

Ví dụ một bước Maven cần file cấu hình riêng có thể dùng ý tưởng sau (không áp dụng trực tiếp nếu chưa có file hợp lệ):

~~~dockerfile
RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml,required=true \
    --mount=type=cache,id=java-m2-private,target=/root/.m2/repository \
    mvn -B -ntp verify
~~~

Secret mount không tự commit file settings vào image; cache mount giữ dependency tải về. Nhưng nếu build script ghi secret vào file kết quả/log, hoặc cache repository bị chia sẻ không đúng quyền, vẫn có nguy cơ lộ thông tin. Chỉ cấp secret cho các stage/bước thực sự cần.

### 10.3. Pin image và tái build có kiểm soát

Tag như `eclipse-temurin:21-jdk` hoặc `eclipse-temurin:21-jre` hữu ích trong lab, nhưng **tag có thể cập nhật**. Với production, nên xác minh và pin digest của image nền theo nền tảng/chu kỳ phát hành, quản lý lockfile và có lịch nâng cấp JDK/JRE để nhận bản vá.

Không pin hai stage vào các runtime không tương thích; cần biết phiên bản Java, package/native compatibility và image architecture. Nếu sử dụng registry private, kiểm tra provenance, SBOM, vulnerability scanning và quyền đọc image.

### 10.4. Multi-stage không thay thế kiểm thử ứng dụng

Stage test với `--self-test` chỉ khẳng định JVM chạy được một nhánh đơn giản. Một pipeline phát hành còn có thể cần:

1. Unit tests và integration tests phù hợp.
2. Kiểm tra API/healthcheck sau khi tạo container từ runtime image.
3. Phân tích dependency/SBOM và quét lỗ hổng image.
4. Kiểm tra quyền của user, mount, network và cấu hình secrets.
5. Kiểm tra graceful shutdown, tài nguyên JVM và rollback.
6. Tạo image theo digest/version xác minh được và lưu thông tin phục vụ truy xuất.

## 11. Những lỗi thường gặp khi chuyển sang multi-stage build

| Triệu chứng | Nguyên nhân thường gặp | Cách chẩn đoán/khắc phục |
|---|---|---|
| `COPY --from=build ...` báo không tìm thấy file | Đường dẫn output của `javac`, `jar`, Maven/Gradle sai; stage name sai | Xác minh `WORKDIR`, output path, stage được đặt tên và artifact thật |
| `no main manifest attribute` | JAR thiếu `Main-Class` | Dùng `jar --main-class` hoặc cấu hình plugin tạo bootable/executable JAR |
| `ClassNotFoundException`/`NoClassDefFoundError` | Copy thiếu dependency runtime hoặc sai main class/classpath | Đóng gói bootable JAR hoặc đầy đủ lib/classpath tương ứng |
| `UnsupportedClassVersionError` | Builder dùng Java mới hơn runtime | Đồng bộ major version hoặc compile đúng `--release` và kiểm thử runtime |
| `Module jdk.httpserver not found` | Runtime `jlink`/JRE tùy biến thiếu module | Bổ sung module hoặc chọn runtime Java có module đó |
| Image runtime vẫn có `javac` | Stage cuối vẫn là image JDK; hoặc copy nhầm toàn bộ JDK | Xem `FROM` cuối, `docker image inspect`, `docker run --entrypoint ...` |
| Docker build qua stage test nhưng không in lại `self-test=PASS` | BuildKit reuse kết quả stage test từ cache | Xem `CACHED`; cần test thực thi thật thì chạy test CI hoặc invalidate có kiểm soát |
| Container không nghe cổng host | Thiếu `-p`, app chỉ bind loopback trong container, sai port hoặc không chạy | `docker ps`, `docker logs`, `curl` đúng địa chỉ/cổng |
| Chạy image bằng UID 10001 bị `permission denied` | File copy có quyền sai hoặc app ghi vào thư mục không được phép | `COPY --chown`, mount/permission phù hợp, tránh chuyển sang root vô cớ |
| Runtime chỉ đọc làm app lỗi | JVM/app ghi cache/temp/log vào đường dẫn trên root filesystem | Cấp `tmpfs` hoặc writable volume đúng chỗ, cấu hình temp path và log stdout |
| `docker compose restart` vẫn chạy mã cũ | Container cũ được tạo từ image trước; restart không recreate | `docker compose up -d --build` và kiểm tra container/image ID |
| Runtime image lớn hơn dự kiến | Base JRE lớn, dependency đóng gói thừa, artifact không tối ưu | `docker image ls`/`history`, multi-stage copy chọn lọc, phân tích package |
| Builder cache đầy đĩa dù image runtime nhỏ | BuildKit giữ intermediate snapshots/dependency cache | `docker system df`, `docker buildx du` và garbage collection có kiểm soát |
| Build trên amd64 nhưng runtime arm64 lỗi | Native artifact không phù hợp platform; tham chiếu base sai kiến trúc | Kiểm tra `--platform`, native libs/JNI, multi-arch manifest và builder |
| Build cần secret private repo nhưng token bị lộ | Đưa token qua `ARG`/`COPY` hoặc lệnh in log | Dùng BuildKit secret mount và xác minh output/cache; thu hồi token đã lộ |

### 11.1. Trình tự điều tra khi image cuối không chạy

1. **Build có tạo ra JAR không?** Chọn `--target build`, kiểm tra exit code và output của bước `jar`/Maven.
2. **JAR có main class và bytecode tương thích không?** Kiểm tra manifest và phiên bản Java; nếu thiếu dependency, xử lý packaging.
3. **Stage runtime copy đúng đường dẫn không?** Xem tên stage và `COPY --from=...`; kiểm tra file artifact thực sự tồn tại.
4. **ENTRYPOINT có đúng không?** Dùng `docker image inspect ... .Config.Entrypoint` và logs.
5. **Có lỗi quyền/user không?** Kiểm tra owner, permission, read-only rootfs và đường dẫn cần ghi.
6. **Đúng cổng và network không?** Phân biệt `EXPOSE` với `ports`/`-p`, quan sát log và HTTP health.
7. **Có đang chạy image/container cũ không?** Đối chiếu image ID và cách Compose tạo container.
8. **Tài nguyên JVM có đủ không?** Xem memory, CPU, số thread, lỗi OOM và exit code; đừng chỉ tăng heap theo cảm tính.

## 12. Bài tập tổng hợp và tiêu chí hoàn thành

**Tình huống:** một nhóm có ứng dụng Java 21 chạy trên Docker Compose. Dockerfile hiện dùng JDK để compile và chạy luôn trong image; runtime chứa source và tools không cần thiết. Sau khi chuyển sang JRE, ứng dụng gặp lỗi vì copy nhầm đường dẫn JAR, và pipeline không kiểm tra việc khởi động thật sự của image.

Hãy hoàn thành các bước sau:

| Bước | Minh chứng | Cần giải thích |
|---|---|---|
| 1 | Vẽ các stage `build`, `test`, `runtime` | Vì sao stage runtime không tự kế thừa filesystem của builder? |
| 2 | Build image Java theo Dockerfile ở mục 4 | `javac` và `jar` chạy ở đâu, JAR đi qua stage bằng lệnh nào? |
| 3 | Build `--target build` và image runtime | Vì sao hai target có nội dung và kích thước khác nhau? |
| 4 | Kiểm tra stage test cho `self-test=PASS` | Vì sao test stage phụ thuộc build, và cache hit có ý nghĩa gì? |
| 5 | Chạy runtime container, kiểm tra `/` và `/health` | `EXPOSE`, `-p`, ứng dụng bind interface khác nhau thế nào? |
| 6 | Dừng container và kiểm tra log shutdown | ENTRYPOINT, PID 1 và graceful stop ảnh hưởng gì đến vận hành? |
| 7 | Chạy ứng dụng bằng Compose với `init: true`, read-only root | Vì sao cần cấu hình quyền, tmpfs và giới hạn RAM/JVM? |
| 8 | Đổi mã, build lại và recreate container | Vì sao restart container cũ không tự áp dụng JAR mới? |
| 9 | Phác thảo biến thể Maven/Gradle và cache mount | Cách chỉ copy JAR chạy được, không đưa Maven/Gradle vào runtime? |
| 10 | Review bảo mật artifact và image | Secrets, SBOM, digest, dependency, user không root và quyền truy cập được kiểm soát ra sao? |

**Câu hỏi tự đánh giá:**

- **Có cần JDK trong runtime image chỉ để chạy JAR thông thường không?** Thường không; JRE phù hợp có thể đủ, trừ khi ứng dụng cần công cụ/module JDK bổ sung trong lúc chạy.
- **`COPY --from=build` thực hiện lúc build hay lúc chạy container?** Lúc build; nó tạo nội dung trong image kết quả, không phải mount volume runtime.
- **Vì sao `RUN rm -rf src` ở layer cuối của image một stage không tương đương multi-stage?** Source có thể vẫn còn trong layer lịch sử; runtime bắt đầu từ một `FROM` riêng mới tránh tự mang theo layer builder.
- **Nếu image runtime chỉ copy `app.jar` nhưng thiếu thư viện bên ngoài thì sao?** Phải tạo JAR tự chứa dependency hoặc copy đúng runtime libraries/classpath, không chỉ sửa ENTRYPOINT.
- **Tại sao compiler Java 21 và runtime Java 17 có thể không tương thích?** Bytecode/API yêu cầu JVM phù hợp; target Java phải được xác định và kiểm tra.
- **Build test stage có bảo đảm test đã chạy lại trong lần build hiện tại không?** Không nhất thiết, builder có thể tái sử dụng cache của bước kiểm tra.
- **Image runtime gọn có nghĩa Docker host không còn build cache?** Không. Build cache và intermediate stages có thể được lưu riêng trong builder.
- **Tại sao dùng UID không phải root?** Để giảm quyền của tiến trình trong container; vẫn cần kiểm soát mount, capability, network và secrets.
- **Đổi `APP_MESSAGE` có cần rebuild image không?** Không. Đây là cấu hình runtime có thể cấp khi tạo container.
- **Khi nào phải tạo lại container?** Khi muốn áp dụng image/JAR mới hoặc các cấu hình tạo container thay đổi, thay vì chỉ start/restart container cũ.

Từ ví dụ này, bạn có thể ghi nhớ nguyên tắc **“build bằng bộ công cụ đủ mạnh, phát hành bằng môi trường chạy đủ dùng”**. Multi-stage build phân định rõ JDK/compiler/tests với JRE và artifact chạy; BuildKit giúp tái sử dụng cache, còn Docker Compose và Docker Engine cung cấp cách cấu hình, giám sát và thay container khi triển khai. Khi kết hợp với kiểm thử, cấp secret đúng pha, quản lý tài nguyên JVM và xác minh image, bạn sẽ có một quy trình đóng gói Java gọn hơn, dễ dự đoán hơn và an toàn hơn cho môi trường vận hành.
