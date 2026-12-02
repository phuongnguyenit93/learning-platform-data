# Lab viết Dockerfile multi-stage cho ứng dụng Java và chạy bằng user không root

Trong chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng**, bài lab này xây dựng image Java bằng Dockerfile multi-stage, sau đó chạy ứng dụng trong runtime image bằng một user không có quyền root. Người học đi qua toàn bộ luồng từ cấu trúc project, Maven build, phân tách build stage và runtime stage, thiết lập quyền filesystem, chạy container, kiểm tra process identity và xác minh ứng dụng hoạt động.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, mục tiêu là hiểu image đóng gói artifact và dependency, runtime tạo tiến trình được cô lập, còn user/group cùng quyền filesystem quyết định tiến trình có thể làm gì bên trong container. Multi-stage build giúp tách JDK, Maven và source/build tool khỏi image chạy thật. Chạy bằng UID/GID không phải root giúp giảm tác động nếu ứng dụng bị khai thác hoặc có lỗi. Bài lab dùng một ứng dụng Java nhỏ chạy HTTP server để có thể kiểm tra bằng request thực tế; các bước tương tự áp dụng cho ứng dụng Spring Boot hoặc Java service hiện có.

## 1. Kết quả cần đạt

Sau bài lab, người học có thể:

- Giải thích sự khác nhau giữa build stage và runtime stage.
- Viết Dockerfile có ít nhất hai stage với tên rõ ràng.
- Dùng JDK/Maven để biên dịch và đóng gói ứng dụng Java.
- Chỉ copy artifact cần thiết từ build stage sang runtime stage.
- Chọn runtime image có JRE phù hợp với ứng dụng.
- Tạo user/group với UID/GID cố định và không phải root.
- Cấp quyền chỉ cho những thư mục ứng dụng cần sử dụng.
- Chạy Java process bằng user đã tạo thông qua chỉ thị USER.
- Kiểm tra user hiệu lực, log, port và endpoint.
- Giới hạn quyền runtime bằng read-only root filesystem, tmpfs và bỏ Linux capabilities khi phù hợp.
- Chẩn đoán lỗi sai đường dẫn JAR, permission denied, thiếu runtime dependency hoặc ứng dụng chỉ bind vào localhost.

## 2. Kiến trúc của bài lab

Dockerfile sẽ tạo hai stage:

1. **build:** dùng Maven và JDK để tải dependency, biên dịch source, chạy kiểm thử và tạo JAR.
2. **runtime:** dùng JRE để chạy JAR. Stage này tạo user/group ứng dụng, chuẩn bị thư mục cần ghi và đặt USER sang UID/GID không phải root.

~~~mermaid
flowchart TD
    A["Source code + pom.xml"] --> B["Build stage: Maven + JDK"]
    B --> C["Resolve dependencies"]
    C --> D["Compile, test, package"]
    D --> E["target/app.jar"]
    E --> F["Runtime stage: JRE"]
    F --> G["Create app group/user UID 10001"]
    G --> H["Copy JAR with ownership"]
    H --> I["USER 10001:10001"]
    I --> J["ENTRYPOINT java -jar"]
    J --> K["Container process runs non-root"]
~~~

Image cuối chỉ chứa runtime filesystem và JAR được copy từ build stage. Source code, Maven, compiler và Maven local repository không được đưa vào runtime stage, trừ khi Dockerfile chủ động copy chúng.

### 2.1. Vì sao dùng multi-stage?

Nếu dùng một stage duy nhất dựa trên Maven/JDK, image chạy cuối có thể mang theo:

- Maven và plugin build.
- JDK compiler, debugger và công cụ phát triển.
- Source code và test source.
- Maven local repository.
- File trung gian trong target.
- Package chỉ cần trong lúc build.

Multi-stage cho phép build trong một stage rồi copy đúng artifact sang stage cuối. Lợi ích thường thấy là runtime image gọn hơn, ít công cụ hơn và giảm bề mặt tấn công. Kích thước thực tế phụ thuộc base image, dependency và artifact; multi-stage không tự động bảo đảm image nhỏ nếu runtime stage vẫn cài nhiều package không cần thiết.

### 2.2. Vì sao chạy bằng user không phải root?

Mặc định, nếu image không khai báo USER khác, tiến trình trong container thường chạy với user root trong user namespace của container. User này không nhất thiết là root trên host theo mọi cấu hình, nhưng vẫn có quyền cao bên trong namespace và filesystem mà container được cấp.

Chạy bằng UID/GID riêng giúp:

- Hạn chế khả năng sửa các file thuộc root trong image.
- Giảm tác động của lỗ hổng ứng dụng.
- Hạn chế quyền ghi vào filesystem.
- Làm rõ quyền sở hữu file và volume.
- Hỗ trợ chính sách runtime yêu cầu non-root.

Non-root không thay thế các biện pháp khác như giới hạn capability, seccomp, read-only root filesystem, network policy và resource limits.

## 3. Chuẩn bị môi trường và cấu trúc project

Bài lab giả định có Docker Engine hoặc Docker Desktop, Docker CLI, Maven image có JDK và quyền build/run image. Các lệnh được viết theo cú pháp Docker CLI; nếu dùng PowerShell, có thể chạy từng lệnh riêng hoặc dùng cú pháp xuống dòng phù hợp với shell.

Tạo một thư mục mới, ví dụ:

~~~text
java-nonroot-lab/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── Application.java
~~~

Project mẫu dùng Java 21 và Maven. Ứng dụng mở cổng 8080, trả nội dung đơn giản để kiểm tra container đang chạy. Nếu người học đã có ứng dụng Java, có thể giữ source và build configuration hiện tại, chỉ cần bảo đảm artifact được tạo đúng đường dẫn mà Dockerfile copy.

### 3.1. Kiểm tra Docker daemon

~~~bash
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker context show
~~~

Xác nhận Docker CLI kết nối đúng daemon. Trên Docker Desktop, Linux container thường chạy trong Linux VM; image và container được quản lý bởi daemon tương ứng với context hiện tại.

### 3.2. Kiểm tra Java/Maven của project (tùy chọn)

Nếu có Maven cài trên máy phát triển:

~~~bash
mvn -version
~~~

Lệnh này chỉ giúp hiểu toolchain local. Bài lab vẫn build trong Docker build stage, nên máy phát triển không bắt buộc phải cài JDK/Maven nếu Docker daemon có thể pull các build image cần thiết.

## 4. Tạo ứng dụng Java mẫu

Tạo file src/main/java/com/example/Application.java:

~~~java
package com.example;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class Application {
    private Application() {
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));

        try (ServerSocket server = new ServerSocket()) {
            server.setReuseAddress(true);
            server.bind(new InetSocketAddress("0.0.0.0", port));
            System.out.println("Listening on 0.0.0.0:" + port);

            while (true) {
                try (Socket client = server.accept();
                     BufferedWriter writer = new BufferedWriter(
                         new OutputStreamWriter(
                             client.getOutputStream(),
                             StandardCharsets.UTF_8
                         )
                     )) {
                    byte[] body = "OK\n".getBytes(StandardCharsets.UTF_8);
                    writer.write("HTTP/1.1 200 OK\r\n");
                    writer.write("Content-Type: text/plain; charset=utf-8\r\n");
                    writer.write("Content-Length: " + body.length + "\r\n");
                    writer.write("Connection: close\r\n");
                    writer.write("\r\n");
                    writer.write("OK\n");
                    writer.flush();
                } catch (IOException exception) {
                    System.err.println("Request handling failed: " + exception.getMessage());
                }
            }
        }
    }
}
~~~

Ứng dụng dùng ServerSocket của Java để lắng nghe HTTP đơn giản trên 0.0.0.0:8080. Bind vào 0.0.0.0 cho phép kết nối tới cổng container thông qua port mapping. Nếu bind vào 127.0.0.1, ứng dụng chỉ lắng nghe loopback bên trong network namespace của container và kết nối từ host thường không tới được.

Ứng dụng này chỉ phục vụ mục đích lab, xử lý tuần tự và không phải HTTP server production. Với ứng dụng thật, dùng framework/server phù hợp và cấu hình graceful shutdown, timeout, concurrency và observability.

## 5. Tạo Maven pom.xml

Tạo file pom.xml ở thư mục gốc:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>java-nonroot-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <finalName>app</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>com.example.Application</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Các điểm quan trọng:

- maven.compiler.release chọn Java API/language level 21.
- finalName đặt tên artifact thành app.jar.
- maven-jar-plugin ghi Main-Class vào manifest để có thể chạy bằng java -jar.
- target/app.jar là đường dẫn mà Dockerfile sẽ copy sang runtime stage.

Nếu dùng Spring Boot, cấu hình spring-boot-maven-plugin và dependency tương ứng để tạo executable JAR. Khi đó cần xác nhận packaging/repackage goal đã tạo đúng file target/app.jar. Không giả định mọi JAR do Maven tạo đều có Main-Class hoặc có thể chạy bằng java -jar.

Với project multi-module, cần copy parent POM và POM của các module cần thiết trước bước resolve dependency. Dockerfile mẫu ở bài này dành cho project Maven đơn module.

## 6. Tạo .dockerignore

Tạo .dockerignore:

~~~text
.git
.idea
.vscode
*.iml
target/
build/
*.log
.env
.env.*
docker-inventory/
~~~

.dockerignore loại các file không cần thiết khỏi build context. Điều này giúp:

- Giảm dữ liệu gửi tới Docker daemon/builder.
- Tránh copy artifact cũ từ máy phát triển.
- Giảm khả năng cache bị vô hiệu hóa bởi file không liên quan.
- Hạn chế đưa file môi trường hoặc log nhạy cảm vào build context.

Nếu project cần một file cấu hình mẫu để build/test, chỉ loại các file secret thực tế, không loại nhầm tài nguyên cần thiết. Không dùng Dockerfile COPY để đưa secret vào image. Với build cần credential tải dependency riêng tư, dùng BuildKit secret mount và không lưu credential trong ARG, ENV hoặc layer.

## 7. Viết Dockerfile multi-stage

Tạo Dockerfile ở thư mục gốc:

~~~dockerfile
# syntax=docker/dockerfile:1

# Stage 1: build artifact bằng Maven và JDK
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /workspace

# Copy pom trước để tận dụng cache dependency
COPY pom.xml ./

RUN --mount=type=cache,target=/root/.m2 \
    mvn -B dependency:go-offline

# Copy source sau khi dependency metadata đã ổn định
COPY src ./src

# Compile, test và package
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B clean verify

# Stage 2: runtime chỉ cần JRE
FROM eclipse-temurin:21-jre AS runtime

WORKDIR /app

# Tạo group/user có UID/GID cố định và chuẩn bị thư mục ghi
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home \
       --home-dir /nonexistent \
       --shell /usr/sbin/nologin \
       app \
    && mkdir -p /app /tmp/app \
    && chown 10001:10001 /app /tmp/app

# Chỉ copy artifact cần chạy từ build stage
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar

ENV PORT=8080
ENV JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/app"

# Từ đây tiến trình mặc định chạy với UID/GID không phải root
USER 10001:10001

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

### 7.1. Phân tích build stage

FROM maven:3.9-eclipse-temurin-21 AS build dùng image có Maven và JDK 21. Alias build giúp stage sau tham chiếu artifact qua COPY --from=build.

Copy POM riêng trước source giúp layer resolve dependency được tái sử dụng khi chỉ thay đổi mã nguồn:

~~~dockerfile
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 mvn -B dependency:go-offline
~~~

Cache mount /root/.m2 giữ Maven repository trong BuildKit cache; nó không được copy vào runtime image.

Sau đó source được copy và build:

~~~dockerfile
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 mvn -B clean verify
~~~

verify chạy các phase trước đó trong Maven lifecycle, bao gồm test nếu project có test được cấu hình. Nếu test thất bại, build stage dừng và Docker không tạo image cuối thành công.

### 7.2. Phân tích runtime stage

FROM eclipse-temurin:21-jre AS runtime dùng JRE thay vì JDK/Maven. Ứng dụng Java cần JVM để chạy nhưng không cần compiler trong môi trường production thông thường.

Tạo group và user với ID cố định:

~~~dockerfile
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home \
       --home-dir /nonexistent \
       --shell /usr/sbin/nologin \
       app
~~~

Numeric UID/GID giúp quyền file dễ dự đoán hơn khi làm việc với volume hoặc hệ thống orchestration. Tên user là app; tiến trình được chạy bằng UID/GID 10001.

Chuẩn bị thư mục và ownership:

~~~dockerfile
mkdir -p /app /tmp/app \
&& chown 10001:10001 /app /tmp/app
~~~

Thư mục /app cần quyền đọc JAR; /tmp/app là nơi JVM có thể ghi file tạm theo cấu hình.

Chỉ copy JAR đã đóng gói từ build stage:

~~~dockerfile
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar
~~~

Tùy chọn --chown đặt owner của file thành UID/GID runtime. Không copy Maven, JDK, source hoặc toàn bộ workspace.

Chỉ thị USER áp dụng cho user mặc định khi container chạy. Vì ENTRYPOINT nằm sau USER, Java process mặc định chạy với UID/GID 10001.

### 7.3. Vì sao dùng exec form cho ENTRYPOINT?

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Exec form khởi chạy Java trực tiếp thay vì thêm shell làm lớp trung gian. Điều này giúp Java trở thành tiến trình chính của container và nhận signal từ runtime trực tiếp hơn. Khi nhận SIGTERM, ứng dụng cần xử lý shutdown đúng cách; Docker sẽ gửi SIGKILL sau thời gian grace period nếu tiến trình không dừng.

Nếu cần wrapper script, script nên kết thúc bằng exec java ... để thay thế shell bằng ứng dụng.

### 7.4. Vai trò của EXPOSE

EXPOSE 8080 là metadata mô tả cổng ứng dụng dự kiến lắng nghe. Nó không tự publish cổng ra host. Khi chạy cần port mapping như -p 8080:8080, hoặc cấu hình network/orchestrator tương ứng.

## 8. Hiểu UID/GID và quyền filesystem

Linux kernel kiểm tra quyền truy cập dựa trên UID, GID, supplementary groups, mode bits, ACL, mount option và các policy bảo mật khác. Tên user chỉ là nhãn trong user/group database; kernel chủ yếu dùng numeric ID.

### 8.1. UID/GID cố định

Trong bài lab:

~~~text
app user:  UID 10001
app group: GID 10001
~~~

Cần tránh chọn UID/GID đã được dùng bởi user khác trong image hoặc hệ thống mount có quy ước riêng. Với nền tảng có user namespace remapping, UID bên trong container có thể được ánh xạ sang UID khác trên host.

### 8.2. USER phải được đặt sau các thao tác cần quyền root

Các thao tác như cài package, tạo user/group, đổi owner thường cần quyền root trong build. Dockerfile thực hiện các thao tác này trước USER.

Sau USER, lệnh RUN tiếp theo cũng chạy bằng user đã chọn trừ khi chỉ định USER khác. Vì vậy, sắp xếp chỉ thị hợp lý để không phải quay lại root không cần thiết.

### 8.3. Chỉ cấp quyền ghi ở nơi cần thiết

Ứng dụng mẫu chỉ cần:

- Đọc /app/app.jar.
- Ghi vào /tmp/app nếu JVM cần temporary file.
- Ghi vào volume cụ thể nếu nghiệp vụ có lưu dữ liệu.

Không cần cấp quyền ghi toàn bộ /app, /etc hoặc root filesystem. Nếu ứng dụng cần ghi upload/data, tạo thư mục riêng, mount volume vào đúng path và đặt UID/GID/permission phù hợp.

### 8.4. COPY --chown và chown trong RUN

Có thể thay đổi owner lúc copy:

~~~dockerfile
COPY --from=build --chown=10001:10001 /workspace/target/app.jar /app/app.jar
~~~

Cách này tránh thêm một layer chỉ để chown file sau khi copy. Nếu dùng COPY mặc định, file thường thuộc root; user 10001 vẫn có thể đọc nếu mode cho phép, nhưng cần kiểm tra quyền thực tế.

Với thư mục đã tồn tại, có thể dùng chown trong RUN. Tránh chmod -R 777; nó cấp quyền quá rộng và che khuất thiết kế ownership.

## 9. Build image

Từ thư mục chứa Dockerfile, chạy:

~~~bash
docker build --progress=plain -t java-nonroot:1.0 .
~~~

--progress=plain hiển thị log build rõ hơn để quan sát dependency resolution, compile, test và package.

BuildKit được dùng cho cú pháp cache mount trong Dockerfile. Docker hiện đại thường bật BuildKit mặc định; nếu môi trường không hỗ trợ syntax hoặc cache mount, kiểm tra Docker Engine/Buildx và cấu hình builder.

### 9.1. Quan sát các stage

Trong output, tìm:

- Stage build dùng Maven/JDK.
- Bước dependency:go-offline.
- Bước copy source.
- Bước mvn clean verify.
- Stage runtime dùng JRE.
- Bước tạo user/group.
- Bước copy JAR từ stage build.

Nếu build thất bại ở dependency:go-offline, kiểm tra POM, network, registry/mirror Maven và quyền truy cập dependency. Nếu thất bại ở verify, đọc test/compiler output trước khi sửa Dockerfile.

### 9.2. Kiểm tra image vừa tạo

~~~bash
docker image ls java-nonroot
docker image inspect java-nonroot:1.0
~~~

Xem user và command:

~~~bash
docker image inspect --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' java-nonroot:1.0
~~~

Kết quả User=10001:10001 xác nhận image khai báo user runtime không phải root. Đây là cấu hình image; vẫn nên xác minh process khi container thực sự chạy và kiểm tra xem lệnh runtime có override user hay không.

### 9.3. So sánh build stage và runtime image

~~~bash
docker image ls
docker history java-nonroot:1.0
~~~

Không nên chỉ dựa vào một con số size để kết luận multi-stage đã tối ưu. Hãy kiểm tra layer/history và xác nhận runtime image không chứa Maven, compiler, source hay build cache.

## 10. Chạy container bằng user không root

Chạy container:

~~~bash
docker run -d \
  --name java-nonroot \
  -p 8080:8080 \
  --memory=512m \
  --cpus=1 \
  java-nonroot:1.0
~~~

Các tham số:

- -d: chạy container ở chế độ nền.
- --name: đặt tên dễ nhận diện.
- -p 8080:8080: ánh xạ cổng host 8080 tới cổng container 8080.
- --memory=512m: đặt memory limit cho bài lab.
- --cpus=1: giới hạn CPU tương đương một core theo cơ chế Docker.
- Image reference: image vừa build.

Giới hạn tài nguyên chỉ là giá trị thực hành; workload thật cần sizing dựa trên đo đạc và yêu cầu dịch vụ. Nếu host đã dùng cổng 8080, chọn cổng host khác, ví dụ -p 18080:8080.

### 10.1. Kiểm tra trạng thái và log

~~~bash
docker ps --filter name=java-nonroot
docker logs --tail 100 java-nonroot
~~~

Log dự kiến có thông điệp:

~~~text
Listening on 0.0.0.0:8080
~~~

Nếu container chuyển sang Exited, xem:

~~~bash
docker ps -a --filter name=java-nonroot
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}}' java-nonroot
docker logs java-nonroot
~~~

Không kết luận lỗi do non-root chỉ từ việc container thoát. Kiểm tra command, JAR path, port, exception và permission trong log.

### 10.2. Gửi HTTP request

Trên Linux/macOS:

~~~bash
curl -i http://localhost:8080/
~~~

Trên Windows PowerShell có thể gọi curl.exe:

~~~powershell
curl.exe -i http://localhost:8080/
~~~

Kết quả mong đợi là HTTP 200 và body OK. Nếu request thất bại, kiểm tra container có Running không, log có thông báo bind port không, port mapping có đúng không và host port có bị chiếm không.

### 10.3. Kiểm tra process user

Xem user được cấu hình:

~~~bash
docker inspect --format 'ConfiguredUser={{.Config.User}}' java-nonroot
~~~

Xem process:

~~~bash
docker top java-nonroot
~~~

Tùy hệ điều hành và runtime, cột USER trong docker top có thể hiển thị tên hoặc numeric ID. Có thể kiểm tra bên trong container nếu image có lệnh id:

~~~bash
docker exec java-nonroot id
docker exec java-nonroot id -u
docker exec java-nonroot id -g
~~~

Kết quả mong đợi là UID 10001 và GID 10001. Nếu image tối giản không có id, dùng metadata và process listing từ host thay vì thêm công cụ debug vào runtime image.

### 10.4. Kiểm tra quyền ghi

Thử ghi vào thư mục ứng dụng:

~~~bash
docker exec java-nonroot touch /app/should-not-write
~~~

Lệnh này được kỳ vọng thất bại do /app không được cấp quyền ghi cho user sau khi artifact đã được copy. Đây là kiểm tra quyền, không phải lỗi của image.

Thử ghi vào thư mục tạm:

~~~bash
docker exec java-nonroot touch /tmp/app/write-test
docker exec java-nonroot rm /tmp/app/write-test
~~~

Lệnh ghi tạm được kỳ vọng thành công vì thư mục đã được tạo và ownership chuyển cho UID/GID 10001.

Nếu image không có touch hoặc rm, có thể dùng một công cụ Java nhỏ hoặc kiểm tra bằng ứng dụng; không cần cài package vào runtime chỉ để thực hiện một phép thử.

## 11. Chạy với read-only root filesystem

Sau khi container chạy đúng bằng non-root, có thể tăng cường bằng cách khóa root filesystem ở chế độ chỉ đọc và chỉ cấp một vùng ghi tạm.

~~~bash
docker run -d \
  --name java-nonroot-ro \
  -p 18080:8080 \
  --read-only \
  --tmpfs /tmp/app:rw,noexec,nosuid,size=64m,uid=10001,gid=10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=512m \
  --cpus=1 \
  java-nonroot:1.0
~~~

Giải thích:

- --read-only: root filesystem của container chỉ đọc.
- --tmpfs: tạo vùng filesystem tạm trong memory cho /tmp/app.
- uid=10001,gid=10001: gán ownership cho user runtime.
- noexec,nosuid: hạn chế thực thi file và setuid trong tmpfs.
- --cap-drop=ALL: bỏ Linux capabilities mặc định được cấp thêm cho container.
- no-new-privileges:true: ngăn tiến trình có được quyền cao hơn thông qua cơ chế như setuid.
- --pids-limit: giới hạn số process/task.
- --memory và --cpus: giới hạn tài nguyên cho lab.

Ứng dụng mẫu chỉ cần đọc JAR và mở socket ở cổng cao hơn 1024, nên không cần Linux capability đặc biệt. JVM dùng /tmp/app theo JAVA_TOOL_OPTIONS. Với ứng dụng thực tế, kiểm tra tất cả đường dẫn ghi, thư mục log, cache, file upload, PID và socket trước khi bật read-only.

### 11.1. Kiểm tra container read-only

~~~bash
docker ps --filter name=java-nonroot-ro
docker logs java-nonroot-ro
curl.exe -i http://localhost:18080/
docker inspect --format 'User={{.Config.User}} Readonly={{.HostConfig.ReadonlyRootfs}}' java-nonroot-ro
~~~

Nếu container thoát, xem log để xác định ứng dụng có cố ghi vào đường dẫn không được mount hay không. Không bỏ --read-only ngay lập tức mà chưa xác định đường dẫn cần ghi.

### 11.2. Khi nào cần volume thay cho tmpfs?

tmpfs phù hợp dữ liệu tạm thời không cần tồn tại sau khi container dừng. Dữ liệu nghiệp vụ cần tồn tại qua recreate phải dùng volume hoặc external storage phù hợp.

Ví dụ nếu ứng dụng ghi file upload vào /var/lib/app/uploads, tạo thư mục và cấp ownership cho UID 10001 trong image, sau đó mount volume đúng đường dẫn. Không dùng tmpfs cho dữ liệu cần lưu bền vững.

## 12. Dockerfile cho ứng dụng Java hiện có

Project thực tế có thể khác project mẫu. Trước khi áp dụng, xác định:

- Build tool: Maven hay Gradle.
- Java release/bytecode version.
- Đường dẫn và tên artifact.
- Executable JAR hay thin JAR cần dependency ngoài.
- Runtime JRE/JDK cần thiết.
- Native library hoặc JNI dependency.
- User hiện tại và thư mục cần ghi.
- Port và health endpoint.
- Config/secret được cung cấp khi chạy.

### 12.1. Maven project tạo Spring Boot executable JAR

Nếu project dùng Spring Boot Maven Plugin, build stage vẫn có thể dùng Maven/JDK. Cần bảo đảm plugin tạo executable JAR và finalName khớp đường dẫn copy.

~~~xml
<build>
    <finalName>app</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Đoạn trên giả định phiên bản plugin được quản lý bởi Spring Boot parent hoặc dependency management. Nếu không, khai báo phiên bản plugin theo BOM/parent của project.

Sau build, xác minh:

~~~bash
ls -l target/
jar tf target/app.jar
~~~

Trên Windows có thể dùng Get-ChildItem target để xem artifact. Kiểm tra JAR chứa launcher/dependency theo packaging mode đã chọn.

### 12.2. Nếu artifact không phải target/app.jar

Không đổi Dockerfile bằng wildcard mơ hồ nếu thư mục target có nhiều JAR. Xác định chính xác file output và copy rõ ràng:

~~~dockerfile
COPY --from=build --chown=10001:10001 \
    /workspace/target/catalog-service-2.4.0.jar /app/app.jar
~~~

Một tên cố định thông qua finalName thường giúp Dockerfile dễ bảo trì hơn.

### 12.3. Project Gradle

Với Gradle, build stage có thể dùng image JDK và chạy Gradle Wrapper:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY gradlew settings.gradle build.gradle ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
COPY src ./src
RUN ./gradlew --no-daemon clean test bootJar
~~~

Runtime stage vẫn dùng JRE và user non-root:

~~~dockerfile
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --no-create-home \
       --home-dir /nonexistent --shell /usr/sbin/nologin app \
    && mkdir -p /app /tmp/app \
    && chown 10001:10001 /app /tmp/app
COPY --from=build --chown=10001:10001 \
    /workspace/build/libs/app.jar /app/app.jar
ENV JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/app"
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Điều chỉnh tên file JAR theo task Gradle thực tế. Với multi-module Gradle, cần copy wrapper, settings, build scripts và module source phù hợp để dependency resolution hoạt động.

## 13. Tối ưu cache và kích thước image

### 13.1. Sắp xếp COPY theo mức độ thay đổi

Copy POM trước source giúp cache dependency layer được giữ khi chỉ thay Java code. Nếu copy toàn bộ source trước rồi mới resolve dependency, mỗi thay đổi source có thể làm bước dependency chạy lại.

### 13.2. Dùng BuildKit cache mount

RUN --mount=type=cache,target=/root/.m2 giữ Maven repository giữa các lần build theo builder/cache policy. Cache mount không được đưa vào runtime image.

Cache có thể không được chia sẻ giữa các builder hoặc pipeline nếu cấu hình khác nhau. Cache chỉ là tối ưu hiệu năng; build phải vẫn có thể hoàn tất khi cache trống.

### 13.3. Không copy build tool vào runtime

Dùng COPY --from=build cho artifact cần thiết. Tránh COPY --from=build /workspace /workspace vì cách đó có thể mang theo source, target trung gian và file không cần thiết.

### 13.4. Chọn JRE phù hợp

JRE thường đủ cho ứng dụng chạy Java. Nếu ứng dụng cần công cụ hoặc module đặc biệt, xác định dependency cụ thể trước khi chọn JDK runtime.

Có thể dùng base image nhỏ hơn, nhưng phải kiểm tra CA certificates, timezone, locale, libc và native dependency. Image nhỏ nhưng thiếu runtime file sẽ làm container lỗi khi chạy.

### 13.5. Ghim base image có kiểm soát

Tag như eclipse-temurin:21-jre dễ đọc nhưng có thể được cập nhật. Với quy trình production, cân nhắc pin digest và cập nhật có chủ đích để vừa tái lập build vừa nhận bản vá bảo mật.

Không pin digest rồi bỏ quên cập nhật. Cần quy trình định kỳ theo dõi base image mới, rebuild và test.

## 14. Xử lý cấu hình và secret lúc runtime

Không đưa config theo môi trường hoặc secret vào image nếu chúng cần thay đổi giữa dev, staging và production.

Có thể truyền biến môi trường:

~~~bash
docker run -d \
  --name java-nonroot-config \
  -p 8080:8080 \
  -e PORT=8080 \
  java-nonroot:1.0
~~~

Với secret, dùng cơ chế secret của nền tảng hoặc file mount có quyền phù hợp. Không đưa password/token vào Dockerfile ARG, ENV, command line hoặc build log.

Nếu config file được mount vào container, kiểm tra user 10001 có quyền đọc. Với file secret, giới hạn quyền truy cập và tránh in nội dung ra logs.

## 15. Troubleshooting

### 15.1. Build không tìm thấy target/app.jar

Nguyên nhân thường gặp:

- Maven build thất bại trước package.
- POM chưa cấu hình finalName.
- Project dùng Spring Boot plugin nhưng chưa tạo executable JAR.
- Artifact nằm trong module con.
- Dockerfile copy sai đường dẫn.

Kiểm tra build log và danh sách artifact sau build. Chỉnh đúng output path thay vì copy một wildcard có thể match nhiều file.

### 15.2. mvn dependency:go-offline thất bại

Kiểm tra:

- POM có hợp lệ không.
- Maven Central/mirror có truy cập được không.
- Proxy/certificate có được cấu hình không.
- Dependency riêng tư có cần credential không.
- Multi-module project có thiếu parent/module POM trong build context không.

Với credential private repository, dùng BuildKit secret mount theo hướng dẫn của Maven/repository; không bake credential vào layer.

### 15.3. Container thoát ngay

~~~bash
docker ps -a --filter name=java-nonroot
docker inspect --format 'Exit={{.State.ExitCode}} Error={{.State.Error}}' java-nonroot
docker logs java-nonroot
~~~

Kiểm tra JAR, Java version, exception lúc startup, port đã dùng và biến môi trường bắt buộc. Container chạy một tiến trình chính; nếu Java process kết thúc, container chuyển sang Exited.

### 15.4. Permission denied

Các nguyên nhân thường gặp:

- JAR hoặc thư mục cha không cho UID 10001 đọc.
- Thư mục temp chưa được tạo hoặc ownership sai.
- Volume được mount với owner/group không phù hợp.
- Host bind mount có UID/GID khác.
- Read-only root filesystem nhưng ứng dụng ghi vào đường dẫn chưa được mount.

Kiểm tra COPY --chown, chown, mount và đường dẫn ghi. Chỉ cấp quyền cho thư mục cần thiết; không dùng chmod 777 để bỏ qua việc xác định owner.

### 15.5. Ứng dụng chạy nhưng host không truy cập được

Kiểm tra:

- App bind vào 0.0.0.0, không chỉ 127.0.0.1.
- Docker run có -p hostPort:containerPort.
- Cổng container và cổng host đúng.
- Host port không bị process khác chiếm.
- Firewall hoặc network policy không chặn kết nối.
- Ứng dụng thực sự đang lắng nghe.

EXPOSE không tự publish port.

### 15.6. JVM không ghi được file tạm

Kiểm tra java.io.tmpdir, ownership của thư mục và mount. Bài lab đặt JAVA_TOOL_OPTIONS để JVM dùng /tmp/app. Nếu bật read-only root filesystem, phải mount tmpfs hoặc volume vào đúng đường dẫn đó.

### 15.7. Volume không cho user non-root ghi

Named volume mới có thể được tạo với ownership mặc định không phù hợp. Bind mount còn phụ thuộc owner/mode của host filesystem và user namespace mapping.

Cần chọn chiến lược ownership rõ ràng: chuẩn bị volume bằng init step có kiểm soát, dùng driver hỗ trợ UID/GID, hoặc cấu hình host path phù hợp. Không giả định chown trong Dockerfile sẽ thay đổi ownership của volume được mount lúc runtime; mount sẽ che thư mục image tại destination.

### 15.8. Image chạy trên môi trường này nhưng lỗi ở môi trường khác

Kiểm tra platform, Java runtime version, libc, architecture, native dependency và base image digest. Với image đa kiến trúc, xác minh manifest platform được chọn. Nếu dùng native module, build/test cho từng platform.

## 16. Đánh giá mức độ hardening

| Biện pháp | Cách áp dụng | Điều cần xác minh |
|---|---|---|
| Non-root | USER 10001:10001 | Process thực tế không chạy UID 0 |
| Runtime image tối giản | Chỉ dùng JRE và artifact | Không có Maven/JDK/source không cần thiết |
| Read-only rootfs | --read-only | Ứng dụng không ghi vào root filesystem |
| Writable temp riêng | tmpfs tại /tmp/app | UID/GID runtime ghi được |
| Drop capabilities | --cap-drop=ALL | Ứng dụng vẫn hoạt động không cần capability |
| No new privileges | no-new-privileges:true | Không có yêu cầu setuid/escalation |
| Resource limits | CPU, memory, PIDs | Không quá thấp làm workload lỗi |
| Secret runtime | Secret mount/platform secret | Không xuất hiện trong image/layer/log |
| Image provenance | Digest, SBOM, scan | Có thể truy xuất artifact đã triển khai |

Không bật mọi tùy chọn mà không kiểm tra workload. Một ứng dụng có thể cần ghi vào thư mục cụ thể hoặc cần capability đặc biệt theo thiết kế; hãy xác định nhu cầu, cấp tối thiểu và ghi lại lý do.

## 17. Bài tập mở rộng

### Bài tập A: chứng minh Maven/JDK không nằm trong runtime image

- Build image bằng Dockerfile multi-stage.
- Kiểm tra image history và filesystem.
- Xác minh lệnh mvn không có trong runtime stage.
- So sánh kích thước với image một stage dùng Maven/JDK.
- Ghi nhận khác biệt và giải thích phần nào đến từ base image, dependency và layer.

### Bài tập B: chạy với UID/GID khác

Thử đổi UID/GID thành 12001 trong Dockerfile. Cập nhật ownership của /app và /tmp/app, build lại và kiểm tra process user. Quan sát lỗi nếu quên đổi ownership.

### Bài tập C: bật read-only root filesystem

Chạy với --read-only nhưng bỏ tmpfs. Quan sát JVM/app có cần ghi file tạm hay không. Sau đó thêm tmpfs đúng path và kiểm tra lại. Ghi rõ sự khác nhau giữa lỗi do quyền và lỗi do filesystem chỉ đọc.

### Bài tập D: mount volume

Tạo volume lab riêng, mount vào /var/lib/app và sửa ứng dụng ghi dữ liệu thử nghiệm vào đó. Kiểm tra quyền UID 10001. Sau khi recreate container, xác minh dữ liệu còn tồn tại.

### Bài tập E: giảm runtime dependency

Thử chuyển sang một JRE base image khác hoặc image tối giản hơn. Kiểm tra CA certificates, timezone, native library và startup. Không đánh đổi tính tương thích chỉ để giảm vài MB.

### Bài tập F: kiểm tra shutdown signal

Gửi lệnh stop và đo thời gian ứng dụng dừng. Với ứng dụng framework, triển khai shutdown hook/graceful shutdown và xác minh request đang xử lý được kết thúc theo chính sách.

## 18. Dọn dẹp tài nguyên lab

Sau khi hoàn tất và lưu kết quả, dừng và xóa đúng container do bài lab tạo:

~~~bash
docker stop java-nonroot java-nonroot-ro
docker rm java-nonroot java-nonroot-ro
~~~

Nếu container không tồn tại hoặc đã được xóa, Docker có thể báo lỗi cho tên tương ứng; kiểm tra docker ps -a trước khi chạy lại.

Xóa image lab khi không cần nữa:

~~~bash
docker image rm java-nonroot:1.0
~~~

Chỉ xóa image và container có đúng tên lab. Không dùng docker system prune để dọn toàn bộ daemon. Nếu đã tạo volume trong bài tập mở rộng, chỉ xóa volume lab sau khi xác nhận không còn dữ liệu cần giữ.

## 19. Tiêu chí hoàn thành bài lab

| Tiêu chí | Bằng chứng |
|---|---|
| Multi-stage build | Dockerfile có build và runtime stage riêng |
| Build thành công | docker build hoàn tất và mvn verify thành công |
| Artifact đúng | target/app.jar được copy từ build stage |
| Runtime dùng JRE | Stage cuối dựa trên JRE phù hợp |
| User không root | Image Config.User là 10001:10001 và process xác minh tương ứng |
| Quyền filesystem | JAR đọc được, /app không ghi tùy tiện, /tmp/app ghi được |
| Container hoạt động | Trạng thái Running và log cho biết server lắng nghe |
| HTTP kiểm tra được | Request tới host port trả HTTP 200 |
| Hardening tùy chọn | Read-only, tmpfs, drop capabilities và no-new-privileges được kiểm thử |
| Dọn lab đúng phạm vi | Chỉ xóa tài nguyên mang tên lab |

Nếu một tiêu chí chưa đạt, ghi lại lệnh, output liên quan, nguyên nhân dự kiến và cách kiểm tra tiếp. Không đánh dấu hoàn thành chỉ vì image build thành công; cần xác minh container thực sự chạy bằng user không root và phục vụ request.

## 20. Mẫu báo cáo kết quả

~~~text
JAVA MULTI-STAGE NON-ROOT LAB

Environment:
- Docker context:
- Docker Engine:
- OS/architecture:
- Buildx builder:

Application:
- Java release:
- Build tool:
- Artifact path:
- Image tag:
- Image digest:

Dockerfile:
- Build stage:
- Runtime stage:
- Runtime base image:
- USER:
- UID/GID:
- Writable paths:

Build:
- Build command:
- Maven verify:
- Build result:
- Image size:

Runtime:
- Container ID:
- Container status:
- Configured user:
- Observed process user:
- Port mapping:
- HTTP test:
- Logs:

Hardening:
- Read-only rootfs:
- tmpfs:
- Capabilities:
- no-new-privileges:
- CPU/memory/PIDs limits:

Findings:
- Issues:
- Root cause:
- Fix:
- Evidence:

Cleanup:
- Containers removed:
- Image removed:
- Lab volumes/networks:
~~~

Không đưa secret, token hoặc thông tin môi trường nhạy cảm vào báo cáo. Nếu một mục không áp dụng, ghi N/A thay vì suy đoán.

## 21. Lỗi thiết kế cần tránh

**Dùng một stage Maven/JDK cho production.** Runtime image mang theo compiler và build tool không cần thiết. Tách build và runtime stage.

**Copy toàn bộ workspace sang runtime.** Điều này có thể mang source, cache và file trung gian vào image cuối. Chỉ copy artifact và runtime asset cần thiết.

**Đặt USER trước khi tạo thư mục và copy artifact.** Build step có thể thiếu quyền thực hiện thao tác cần thiết. Chuẩn bị filesystem, ownership rồi chuyển USER.

**Tạo user nhưng không đổi ownership.** Java process chạy non-root nhưng không đọc được JAR hoặc không ghi được thư mục cần thiết. Kiểm tra UID/GID và mode thực tế.

**Chạy bằng tên user nhưng không hiểu UID/GID.** Volume hoặc user namespace dựa trên numeric ID. Ghi rõ UID/GID và mapping khi cần.

**Dùng chmod 777.** Quyền quá rộng làm mất lợi ích của non-root. Chỉ cấp quyền cần thiết cho đúng thư mục.

**Dùng shell form cho tiến trình chính mà không kiểm tra signal.** Shell có thể trở thành PID 1 và không chuyển tiếp signal như mong muốn. Dùng exec form hoặc wrapper có exec.

**Cho rằng EXPOSE mở port.** EXPOSE chỉ là metadata. Cần publish port hoặc cấu hình network tương ứng.

**Bind ứng dụng vào localhost trong container.** Host không truy cập được qua port mapping. Bind vào interface phù hợp như 0.0.0.0.

**Đưa secret vào build ARG/ENV.** Giá trị có thể xuất hiện trong metadata hoặc layer. Dùng secret mount và inject secret lúc runtime.

**Giả định mọi ứng dụng chỉ ghi vào /tmp.** Framework có thể ghi log, cache, upload hoặc file pid ở đường dẫn khác. Kiểm tra hành vi thực tế trước khi bật read-only rootfs.

**Giả định non-root tự động bảo vệ volume.** Quyền volume phụ thuộc owner, mode, driver và user namespace. Kiểm tra trên mount thực tế.

## 22. Checklist cuối bài

- [ ] Project có cấu trúc Maven và artifact name xác định.
- [ ] .dockerignore loại file không cần thiết và secret local.
- [ ] Dockerfile có build stage và runtime stage riêng.
- [ ] Build stage dùng JDK/Maven tương thích.
- [ ] Dependency được resolve trước khi copy source để tận dụng cache.
- [ ] mvn clean verify hoàn tất.
- [ ] Runtime stage dùng JRE phù hợp.
- [ ] Chỉ copy JAR và runtime asset cần thiết.
- [ ] User/group được tạo với UID/GID xác định.
- [ ] Thư mục cần thiết có ownership phù hợp.
- [ ] Dockerfile đặt USER trước ENTRYPOINT.
- [ ] ENTRYPOINT dùng exec form.
- [ ] Java process thực tế không chạy UID 0.
- [ ] Ứng dụng bind đúng interface và cổng.
- [ ] Container Running, logs rõ ràng và HTTP test thành công.
- [ ] Quyền ghi /app và /tmp/app đã được kiểm tra.
- [ ] Read-only rootfs và tmpfs được thử nếu phù hợp.
- [ ] CPU, memory và PIDs limit được đặt theo workload.
- [ ] Secret không bị bake vào image hoặc log.
- [ ] Đã lưu digest/config để có thể truy xuất image đã build.
- [ ] Chỉ dọn đúng container/image/volume/network của lab.

## 23. Kết luận

Dockerfile multi-stage tách công cụ build khỏi môi trường chạy: Maven và JDK thực hiện resolve dependency, compile, test và package; runtime stage chỉ nhận JRE cùng artifact cần thiết. Cách tổ chức này giảm thành phần không cần thiết trong image cuối và làm rõ ranh giới giữa build-time dependency với runtime dependency.

Chạy ứng dụng bằng user không phải root yêu cầu tạo UID/GID, chuẩn bị ownership cho file và thư mục cần dùng, rồi đặt USER trước ENTRYPOINT. Cấu hình đó chỉ có ý nghĩa khi process thực tế chạy đúng user và filesystem không cấp quyền ghi rộng hơn nhu cầu. Sau khi build, hãy xác minh image metadata, process identity, logs, port và request thực tế; tiếp đó thử read-only root filesystem, tmpfs, drop capabilities và resource limits theo yêu cầu ứng dụng. Khi hoàn thành cả build, runtime và kiểm tra quyền, người học có một quy trình có thể áp dụng cho Java service trong môi trường phát triển và triển khai container.
