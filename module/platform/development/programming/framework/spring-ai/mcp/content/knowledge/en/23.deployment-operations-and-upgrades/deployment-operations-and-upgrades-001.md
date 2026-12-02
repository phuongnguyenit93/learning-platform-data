# Đóng gói server STDIO và server HTTP theo môi trường chạy

> **Mục tiêu học tập:** Biết chọn và đóng gói **Spring AI MCP Server chạy STDIO** dưới dạng chương trình con do Host khởi động, và **MCP Server chạy Streamable HTTP** dưới dạng dịch vụ mạng có thể triển khai bằng JAR hoặc container. Sau bài học, người học thiết kế được cấu hình local/test/staging/production, cô lập kênh `stdout`, xây artifact có thể tái lập, quản lý secrets và quyền, cấu hình reverse proxy/health checks, xử lý shutdown, kiểm thử tương thích Client–Server, lập kế hoạch phát hành và rollback.

**Ngữ cảnh:** Bài thuộc chương **Triển khai, vận hành và nâng cấp** của module **SPRING_AI_MCP**. Trong module này, Spring AI ứng dụng Model Context Protocol (MCP) để AI có thể truy cập **tools, resources và prompts** qua hợp đồng thống nhất; thực hành tạo Server/Client, tích hợp `ChatClient`, chọn transport, kiểm soát quyền truy cập và kiểm thử lỗi khi gọi công cụ. Trọng tâm ở đây là đưa **MCP Server** từ mã nguồn lên môi trường chạy đúng cách. Việc một Server có tool hoạt động khi chạy trong IDE chưa chứng minh nó đã sẵn sàng phân phối tới desktop, CI hoặc Kubernetes.

**Quy ước về phiên bản:** Hệ sinh thái Spring AI/MCP Java SDK và tên các starter/properties có thể thay đổi. Các cấu hình đánh dấu **do ứng dụng tự định nghĩa** không phải property chính thức; những ví dụ phụ thuộc starter phải được đối chiếu với **phiên bản dependency đang khóa** và integration test thực tế. Các image names, URL, path, namespace và số liệu tài nguyên trong bài đều là **giả định để học**, không phải cấu hình production được bảo đảm phù hợp mọi dự án.

## 1. Cùng một danh mục tool, hai kiểu triển khai rất khác

Giả sử ứng dụng cung cấp các công cụ:

```text
catalog_find_product(query, limit)
catalog_get_stock(sku)
orders_get_status(orderId)
```

Về hợp đồng MCP, Host có thể muốn nhìn thấy cùng một danh sách tool. Nhưng có hai đường vận hành:

```mermaid
flowchart TD
    H["Spring AI Host / MCP Client"] --> D{"Chọn transport"}
    D -->|"STDIO"| P["Khởi tạo child process<br/>java -jar mcp-stdio.jar"]
    P -->|"stdin / stdout"| S1["MCP Server local<br/>process lifecycle"]
    D -->|"Streamable HTTP"| G["HTTPS / gateway / load balancer"]
    G --> S2["MCP Server HTTP<br/>Spring Boot application"]
    S2 --> B["Backend API / database"]
    S1 --> B
```

**STDIO:** Host mở một process và trao đổi thông điệp JSON-RPC qua pipes. Không cần mở cổng mạng để Client–Server nói chuyện. Artifact phải có entrypoint chạy như một chương trình con; `stdout` là kênh giao thức.

**Streamable HTTP:** Server tiếp nhận HTTP requests tại endpoint MCP. Artifact thường chạy như một ứng dụng Spring Boot web hoặc container service; cần quản lý cổng, TLS, auth, proxy, routing, readiness và scaling.

**Không phải hai chế độ chỉ khác một URL.** Chúng khác **process ownership, security boundary, failure modes, observability và cách dừng/khởi động lại**.

### 1.1. Bảng quyết định nhanh

| Tiêu chí | STDIO Server | Streamable HTTP Server |
| --- | --- | --- |
| Địa điểm thực thi | Thường cùng máy hoặc runtime với Host. | Có thể ở server/container/cluster từ xa. |
| Kết nối | `stdin/stdout` của child process. | HTTP(S) request và response/stream. |
| Ai khởi động? | MCP Client/Host hoặc launcher mà Host điều khiển. | Service manager, container runtime, Kubernetes, hệ triển khai. |
| Discovery | Client initialize và `tools/list` qua pipe. | Client initialize và `tools/list` qua HTTP transport. |
| Đường log | **stderr**, tránh stdout nhiễu. | stdout/stderr container logs có thể dùng bình thường vì MCP đi qua HTTP. |
| Authentication MCP transport | Thường dựa vào OS/process trust; auth downstream riêng nếu có. | OAuth/bearer và network security theo profile Server, khi được cấu hình. |
| Scaling | Quản lý số process/Host instance; giới hạn lifecycle. | Replicas, load balancing, session strategy, backend capacity. |
| Health/readiness | Spawn + initialize + kiểm tra process/protocol. | Health endpoint + MCP contract smoke test. |
| Failure | Process exit, EOF, broken pipe, stdout noise. | 401/403, 429, 502/503, TLS, proxy, network partition, stream timeout. |
| Đóng gói điển hình | Executable JAR, native binary hoặc container chạy `-i` không TTY. | Executable JAR, OCI image và service deployment. |

### 1.2. Ví dụ chọn môi trường

- **IDE/desktop cá nhân:** STDIO thường thuận tiện khi Server cần công cụ cục bộ và Host có quyền chạy child process.
- **Dịch vụ nội bộ dùng chung giữa nhiều Hosts:** Streamable HTTP phù hợp để tập trung quản lý, bảo vệ cổng truy cập và scale theo traffic.
- **Môi trường không cho Host spawn process:** HTTP thường dễ triển khai hơn; không ép STDIO qua hạ tầng không hỗ trợ quản lý pipe.
- **Hệ thống dữ liệu có phân quyền theo người dùng/tenant:** Cả hai kiểu đều cần thiết kế danh tính/ủy quyền đúng. HTTP không tự an toàn hơn nếu phơi lộ công cụ nhạy cảm; STDIO không tự an toàn chỉ vì chạy local.

## 2. Những quyết định phải chốt trước khi build

Trước khi viết `Dockerfile` hoặc `application.yml`, xác định:

1. **Hợp đồng chức năng:** Danh sách tools/resources/prompts, schemas, error semantics, side effects.
2. **Bộ dependency:** Spring Boot, Spring AI, MCP Java SDK, JDK, transitive dependencies và version protocol hỗ trợ.
3. **Transport:** STDIO, Streamable HTTP, hay một legacy transport cần giai đoạn chuyển tiếp.
4. **Identity:** Process identity, user/session context, service account, OAuth issuer/audience/scope, tenant isolation.
5. **Môi trường nguồn:** Local filesystem, backend API, database, message queue hoặc tool executable.
6. **Runtime:** Java fat JAR, native executable (nếu hỗ trợ), container runtime, VM hoặc Kubernetes.
7. **Vòng đời:** Ai start/stop, shutdown deadline, cách phục hồi crash, session strategy.
8. **Capacity:** CPU/RAM, số requests/processes, concurrency, rate/quota, input/output limits.
9. **Vận hành:** Logs, metrics, traces, readiness, alerting, patch/rollback.
10. **Khả năng tương thích:** Version MCP Client hiện có và cách nâng cấp dần.

Không nên đóng gói ngay một JAR “chứa tất cả” rồi mới phát hiện một profile **vô tình bật cả HTTP endpoint và STDIO**, khiến một tool vốn chỉ định chạy nội bộ xuất hiện trên mạng.

### 2.1. Deployment manifest do nhóm ứng dụng kiểm soát

Ví dụ **bản mô tả thiết kế**, không phải manifest chuẩn MCP:

```yaml
service: catalog-mcp
artifactVersion: 1.8.0
javaRuntime: "21"
protocolTransports:
  - stdio
  - streamable-http
tools:
  - catalog_find_product
  - catalog_get_stock
runtimeProfiles:
  dev: stdio
  integration-test: stdio
  staging: streamable-http
  prod: streamable-http
security:
  httpAuthenticationRequired: true
  leastPrivilegeBackends: true
operational:
  gracefulShutdown: true
  contractSmokeTests: true
```

Các giá trị là **quyết định của ví dụ**. Bạn có thể chọn STDIO ở production hoặc HTTP ở local nếu use case yêu cầu. Không có quy tắc “STDIO chỉ dùng dev” trong MCP.

## 3. Tổ chức mã nguồn để không nhân đôi business logic

Hai transport có thể chia sẻ hợp đồng tool và dịch vụ nghiệp vụ:

```text
catalog-domain/
  ProductCatalogService
  ProductRecord
  BusinessAuthorization

catalog-mcp-contract/
  ToolNames + input/output contract
  JSON Schema validation policy

catalog-mcp-stdio-app/
  Spring Boot / MCP STDIO entrypoint
  stdout-safe logging configuration

catalog-mcp-http-app/
  Spring Boot / MCP Streamable HTTP entrypoint
  HTTP security + web/server runtime
```

Sơ đồ trên mô tả **module logic**, không yêu cầu mọi dự án phải dùng bốn Maven/Gradle modules thật. Một monorepo có thể dùng modules, source sets hoặc hai application artifacts. Điều quan trọng là:

- Business service không phụ thuộc trực tiếp vào `System.in`/`System.out` hoặc HTTP controller.
- Mỗi transport có entrypoint/lifecycle và logging rõ ràng.
- Tool contracts được test giống nhau trên cả hai adapters.
- Không đăng ký nhầm tool có side effect vào transport hoặc profile ngoài dự kiến.
- Transport startup failure không được âm thầm fallback sang transport khác làm thay đổi boundary bảo mật.

### 3.1. Một codebase – hai binaries hay một binary – nhiều profiles?

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Hai artifacts riêng** (STDIO JAR, HTTP JAR) | Bề mặt chạy/khả năng exposed tường minh, dependency footprint riêng. | Cần quản lý version contract chung, build pipeline nhiều artifact. |
| **Một artifact, hai profiles không chồng lấn** | Dễ chia sẻ business code, một artifact để ký và phân phối. | Nhầm profile có thể khởi động sai transport hoặc expose HTTP port. |
| **Một process bật cả STDIO và HTTP** | Có thể phục vụ use case đặc thù. | Phức tạp lifecycle/auth, stdout/logging, isolation, nguy cơ expose không chủ ý. |

Với tool nhạy cảm, thường ưu tiên **hai artifacts** hoặc một binary có **mode validation fail-fast** để đảm bảo chỉ bật đúng transport được dự kiến.

### 3.2. Không tự động biến `@Tool` thành endpoint không được duyệt

Spring AI có những cơ chế khai báo tool bằng annotation/provider và các starter MCP Server có khả năng expose tool theo cấu hình phiên bản. Tuy nhiên, một Java method được đánh dấu như một tool **không đồng nghĩa** mọi profile được phép công bố method đó.

Hãy thiết kế allowlist rõ ràng:

```text
STDIO catalog tool set:
  catalog_find_product
  catalog_get_stock

HTTP catalog tool set:
  catalog_find_product
  catalog_get_stock

Privileged admin tools:
  NOT exposed by default
```

Khi thay đổi môi trường, kiểm tra **`tools/list` thực tế** chứ không chỉ nhìn tên method trong mã nguồn.

## 4. Artifact Java: executable JAR và runtime

Spring Boot thường hỗ trợ tạo executable JAR chứa application classes và dependencies nhờ build plugin. Một pipeline phát hành có thể:

```text
Source commit
    → resolve locked dependencies
    → unit + contract tests
    → build executable JAR
    → verify JAR content/manifest
    → spawn or run HTTP smoke tests
    → checksum/sign/SBOM
    → publish artifact registry
```

### 4.1. Tại sao không phân phối “cả thư mục build”?

Một JAR chỉ có compiled classes nhưng **không đóng gói các runtime dependencies** có thể chạy trong IDE mà fail trên máy người khác:

```text
Error: Could not find or load main class ...
NoClassDefFoundError: ...
```

Với Spring Boot executable JAR, cần đảm bảo đúng plugin/packaging, đúng main class và runtime JDK. Không giả định `java -jar` chạy được với mọi JAR chỉ vì có đuôi `.jar`.

### 4.2. Ví dụ Maven (minh họa phạm vi build plugin)

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

Đoạn này chỉ minh họa **plugin đóng gói Spring Boot**. Dự án thực cần parent/BOM, repositories và dependency declarations phù hợp; từ đây không suy ra artifact Spring AI MCP starter nào được chọn. Khi dùng Gradle, capability tương ứng thường đến từ Spring Boot plugin và tác vụ `bootJar`.

### 4.3. Nhất quán JDK

Ví dụ:

```text
Compile with Java 21
Run with Java 21-compatible runtime
```

Nếu build với bytecode version mới nhưng deployment dùng runtime cũ:

```text
UnsupportedClassVersionError
```

Test phải chạy **trên runtime JDK giống môi trường nhận artifact**, không chỉ JDK của developer. Ghi rõ architecture `amd64`/`arm64` nếu có native libraries hoặc image được build riêng.

### 4.4. Native executable: chọn có kiểm chứng

Spring Boot/Spring AI có thể hỗ trợ hướng AOT/native tùy dependency và phiên bản, nhưng **không mặc định mọi MCP transport, reflection/serialization path và thư viện native đều chạy không chỉnh sửa**. Khi muốn dùng GraalVM native image:

1. Kiểm tra hỗ trợ AOT của Spring Boot, Spring AI, MCP SDK và adapters.
2. Test JSON-RPC serialization/deserialization, tool discovery, reflection và resource loading.
3. Test SSL/truststore/crypto, STDIO UTF-8 và HTTP streaming.
4. Đánh giá startup time, memory, binary size, build complexity và platform support.
5. Giữ đường rollback về JVM artifact nếu native path lỗi.

Không biến native build thành điều kiện mặc định của bài; executable JAR là baseline dễ kiểm thử.

## 5. Đóng gói MCP Server STDIO: process là sản phẩm

Một MCP Server STDIO phải khởi động đúng khi Host chạy executable và cần đáp ứng ba điều kiện:

1. **Đọc JSON-RPC từ stdin**.
2. **Chỉ ghi JSON-RPC lên stdout**.
3. **Dùng stderr cho log và chẩn đoán**.

```mermaid
flowchart LR
    H["MCP Client / Host"] -->|"write stdin"| P["java -jar catalog-mcp-stdio.jar"]
    P -->|"write stdout: JSON-RPC"| H
    P -->|"write stderr: logs"| L["Log collector / Host stderr drain"]
    P -->|"backend access"| B["Catalog API"]
```

`stdout` ở đây là **protocol channel**, không phải application console. Chỉ một banner `Starting Spring Boot...` trên stdout cũng có thể phá handshake.

### 5.1. Profile cho STDIO

Ví dụ `application-stdio.yml`:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: off

# Cấu hình MCP server transport cụ thể phải theo
# starter + MCP Java SDK version mà dự án đã khóa.
# KHÔNG suy ra web-application-type: none tự bật MCP STDIO.
```

`web-application-type: none` tránh khởi động web application context khi chương trình chỉ chạy STDIO. `banner-mode: off` loại một nguồn stdout noise phổ biến; nó **không tự điều chỉnh mọi logger**.

Nếu muốn có hai launcher riêng, một launcher có thể cưỡng chế chế độ không web:

```java
// Entry point dành cho ứng dụng chỉ chạy STDIO.
// MCP Server beans/transport wiring vẫn phải được cung cấp
// bởi starter hoặc cấu hình phù hợp với version cụ thể.
import org.springframework.boot.Banner;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.SpringApplication;

public final class StdioCatalogApplication {
    public static void main(String[] args) {
        SpringApplication app =
                new SpringApplication(StdioCatalogConfiguration.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setBannerMode(Banner.Mode.OFF);
        app.run(args);
    }
}
```

`StdioCatalogConfiguration` là lớp cấu hình do ứng dụng cung cấp. Ví dụ này **không phải một MCP Server hoàn chỉnh**: cần thêm beans/tool callbacks, MCP STDIO transport và lifecycle wiring theo dependency thật. Điểm minh họa là **entrypoint kiểm soát runtime**, thay vì để một profile vô tình mở web server.

### 5.2. Logback phải ra stderr

Ví dụ cấu hình Logback tương đương với `logback-spring.xml`:

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

Đây là một **đoạn cấu hình tham khảo** trong bài học, không phải yêu cầu tạo file phụ. Với các logger khác như Log4j2/JUL, phải cấu hình handler/appender tương ứng.

**Những thứ không được in lên stdout:**

- Spring Boot banner hoặc startup log.
- `System.out.println("MCP ready")`.
- Dòng `DEBUG handled tools/list`.
- Stack trace/CLI progress được in bởi thư viện.
- Đầu ra build tool nếu launcher dùng `gradle bootRun`/`mvn spring-boot:run`.
- Bất kỳ text nào khác ngoài MCP JSON-RPC frames hợp lệ.

### 5.3. Không merge stderr vào stdout

Trong Java launcher:

```java
ProcessBuilder builder = new ProcessBuilder(
        javaBinary, "-jar", stdioServerJar);
builder.redirectErrorStream(false);  // Giữ stderr riêng.
Process child = builder.start();
```

Không gọi `redirectErrorStream(true)` để “đọc log dễ hơn” vì nó trộn các log hợp lệ trên stderr vào stdout và gây **giao thức hỏng**.

### 5.4. Không dùng TTY cho protocol stream

Khi chạy STDIO Server trong container hoặc qua process manager:

- Dùng pipes thông thường, không cấp pseudo-TTY nếu không cần.
- TTY có thể echo, thêm ký tự điều khiển, chuyển đổi line endings hoặc merge kênh.
- Một client tương tác bằng terminal để thử có thể hoạt động khác với MCP Client thực tế.

Để test chuẩn, dùng **MCP Client STDIO thật** hoặc test harness có `stdin/stdout/stderr` riêng, không chỉ tự gõ lệnh trong terminal rồi quan sát banner.

## 6. Host khởi động STDIO Server: command, args và environment

Phần cấu hình ở **MCP Client/Host** quyết định executable nào được spawn. Một pattern cấu hình thường thấy ở Spring AI các phiên bản hỗ trợ `stdio.connections`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            catalog-local:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/catalog-mcp-stdio.jar"
              env:
                SPRING_PROFILES_ACTIVE: stdio
                CATALOG_API_BASE_URL: https://catalog.example.internal
```

**Lưu ý tương thích:** Cấu trúc `spring.ai.mcp.client.stdio.connections` có thể thay đổi theo Spring AI release và loại starter; **phải kiểm tra version và xác minh Host thật sự spawn đúng process**. Đây là cấu hình Client cho STDIO, không phải cấu hình lắng nghe endpoint HTTP của Server.

### 6.1. `command` là đường executable, không phải shell script tự do

Một số thư viện thực thi process dùng `ProcessBuilder` theo command và danh sách arguments. Đúng:

```text
command = java
args = ["-jar", "/opt/mcp/catalog-mcp-stdio.jar"]
```

Dễ sai:

```text
command = "java -jar /opt/mcp/catalog-mcp-stdio.jar"
args = []
```

Vì chuỗi thứ hai có thể được hiểu là **tên một executable duy nhất**. Nếu cần launcher wrapper, dùng executable/script đã kiểm soát, log chỉ lên stderr và không lấy command/args từ lời model hay dữ liệu chưa được duyệt.

### 6.2. Working directory và relative paths

`java -jar catalog.jar` có thể chạy khi bạn đang đứng trong thư mục chứa JAR nhưng thất bại khi Host được khởi động ở folder khác.

Chọn:

- Đường dẫn artifact tuyệt đối hoặc resolved từ một thư mục cài đặt đáng tin;
- Working directory tường minh nếu tool cần đọc relative paths;
- Cấu hình các file tài nguyên theo path/URI đã được validate;
- Không để model tự cung cấp đường dẫn JAR hoặc executable;
- Không dựa vào thư mục home developer làm default production.

### 6.3. Secrets và môi trường child process

Biến môi trường có thể mang endpoint/config hoặc secrets, nhưng cần hạn chế:

- Chỉ truyền **những biến cần thiết**, không copy toàn bộ môi trường Host nếu chứa secrets không liên quan.
- Không log `ProcessBuilder.environment()`, command-line args chứa mật khẩu hoặc access token.
- Nếu Server gọi downstream API bằng identity riêng, cấp secret tối thiểu hoặc cơ chế workload identity phù hợp.
- Không đưa secret vào `tools/call.arguments` để model quản lý.
- Process con chạy với OS user/permissions tối thiểu; bảo vệ file và thư mục nó truy cập.

Đặc biệt với Host đa tenant, **một STDIO process chia sẻ giữa tenants** có thể dùng cùng service account và cache. Cần thiết kế isolation theo identity thật, không chỉ theo `conversationId` hay process command.

## 7. Khởi chạy STDIO bằng container: không nhầm `-i` với `-it`

Bạn có thể đóng gói Server STDIO thành OCI image khi môi trường Host có container runtime. Cần nối stdin/stdout giữa Host và container **mà không cấp TTY**.

### 7.1. Dockerfile minh họa

```dockerfile
# Image minh họa; dùng digest/version pin theo release policy.
FROM eclipse-temurin:21-jre
WORKDIR /app

# target/catalog-mcp-stdio.jar là output build được kiểm chứng.
COPY target/catalog-mcp-stdio.jar /app/catalog-mcp-stdio.jar

# Chạy UID không phải root; cần bảo đảm file/mount cho phép đọc.
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/catalog-mcp-stdio.jar"]
```

Dockerfile này chỉ **đóng gói artifact có sẵn**; nó không build Maven hoặc cài dependencies. Image phải thực sự chứa một **MCP STDIO entrypoint** đã được cấu hình stdout sạch.

### 7.2. Lệnh khởi chạy

```bash
# Không dùng -t; giữ stdin/stdout như pipes.
docker run --rm -i \
  --network none \
  --read-only \
  catalog-mcp-stdio:1.8.0
```

`--network none` phù hợp **chỉ nếu Server không cần downstream network**. Nếu Server gọi Catalog API, phải cấp network egress có kiểm soát thay vì dùng cấu hình này rồi kỳ vọng API vẫn truy cập được.

`--read-only` chỉ phù hợp nếu process không cần ghi filesystem; nếu có temp files, cần mount vùng ghi hạn chế hoặc thay đổi thiết kế. `USER 10001` có thể ảnh hưởng quyền đối với mounted volumes; kiểm thử đúng runtime thực.

**Chống ví dụ:**

```bash
docker run --rm -it catalog-mcp-stdio:1.8.0
```

`-t` cấp pseudo-TTY và có thể làm nhiễu/merge stream hoặc thay đổi framing. Với MCP STDIO, **không dùng TTY** trừ khi có kiến trúc đặc thù đã kiểm thử đầy đủ.

### 7.3. STDIO container không đồng nghĩa Kubernetes Service

Nếu bạn chạy STDIO trong một container tách khỏi Host container, **đường stdin/stdout không tự kết nối giữa hai containers** chỉ vì chúng nằm trong cùng một Kubernetes Pod. Sidecar có pipe/fifo/Unix socket bridge riêng sẽ cần thiết kế lifecycle, permissions và contract; nó không phải tính năng mặc định của Kubernetes Service.

Khi cần một Server dùng chung giữa nhiều Pods/Hosts, **Streamable HTTP thường đơn giản hơn** là cố biến STDIO thành network service qua một bridge tự viết.

## 8. Đóng gói MCP Server HTTP: một dịch vụ web có hợp đồng MCP

Với Streamable HTTP, MCP Server thường chạy trong một Spring Boot web runtime có routing tới MCP endpoint:

```text
Spring AI Host / MCP Client
     │
     └── HTTPS request, e.g. POST /mcp
              │
        Ingress / gateway
              │
        Spring Boot MCP HTTP Server
              ├── auth/resource policy
              ├── MCP request routing
              └── tool handlers → backend
```

**Đường dẫn `/mcp` chỉ là ví dụ**: endpoint thực, protocol setting và routing phụ thuộc MCP server starter/SDK version. Streamable HTTP **không tự đồng nghĩa** với một Spring MVC `@PostMapping("/mcp")` tự viết.

### 8.1. Chọn đúng starter/server transport

Các dòng Spring AI có các starter MCP Server khác nhau cho STDIO hoặc Spring WebMVC/WebFlux. Khi chọn HTTP:

1. Kiểm tra artifact/version cung cấp **Streamable HTTP** đúng profile.
2. Kiểm tra Spring WebMVC hay WebFlux stack và compatibility với Boot version.
3. Bật protocol/transport theo documented property/API.
4. Kiểm tra endpoint thực tế và HTTP methods được hỗ trợ.
5. Không nhầm SSE legacy transport với Streamable HTTP.
6. Không lắp hai MCP transports vào một endpoint mà Client không biết cách thương lượng.

**Không có một property Spring AI duy nhất được bảo đảm đúng mọi version**. Đừng sao chép một property không kiểm chứng rồi đánh dấu triển khai thành công chỉ vì Spring Boot mở cổng 8080.

### 8.2. Ví dụ application HTTP profile

```yaml
# application-http.yml: web/runtime cơ bản.
# MCP HTTP starter + protocol/endpoint settings phải bổ sung
# từ tài liệu của đúng Spring AI/MCP SDK version.
spring:
  main:
    web-application-type: servlet

server:
  port: 8080
  address: 0.0.0.0

management:
  endpoint:
    health:
      probes:
        enabled: true

# app.mcp.deployment.* là property ỨNG DỤNG TỰ ĐỊNH NGHĨA.
app:
  mcp:
    deployment:
      expected-transport: streamable-http
      external-base-uri: https://catalog-mcp.example.internal/mcp
```

`web-application-type: servlet` áp dụng cho Spring MVC; nếu dùng WebFlux, chọn stack/runtime tương ứng. `server.address: 0.0.0.0` cho phép bind các interfaces trong container, nhưng **không nên dùng để mở một local developer Server trên mạng ngoài**. Ở local, nên bind `127.0.0.1` nếu không có nhu cầu truy cập từ xa.

Một HTTP service phải được xác minh **vừa nhận MCP initialize vừa thực thi tool**, không chỉ đáp HTTP `200` trên `/actuator/health`.

### 8.3. HTTP response, streaming và proxy

Streamable HTTP có thể dùng HTTP responses dạng JSON hoặc event stream tùy request/transport. Những điểm cần test:

- Gateway không vô tình **buffer vô hạn** event streams.
- Read/idle timeouts đủ cho use case và có deadline phía application.
- Không phá `Content-Type`, `Accept` hoặc headers giao thức.
- Client/Server hỗ trợ cùng protocol version.
- Session headers/connection lifecycle được chuyển tiếp đúng khi có.
- Hủy request/đóng kết nối không làm các tool khác trên shared session bị hỏng.
- Không suy ra HTTP `200` là `tools/call` thành công nếu `CallToolResult.isError=true`.

### 8.4. Bản đồ ingress

```mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS"| I["Ingress / reverse proxy"]
    I -->|"HTTP trong private network<br/>hoặc TLS end-to-end"| S["MCP HTTP Server"]
    S --> A["Authorization / tool policy"]
    A --> B["Backend services"]
    S --> O["Readiness / metrics / logs"]
```

**TLS termination** tại ingress không tự loại bỏ yêu cầu network isolation/auth giữa proxy và Server. Chọn TLS end-to-end, mTLS, private network hoặc service mesh theo policy.

## 9. Đóng gói HTTP bằng OCI image

Ví dụ Dockerfile build từ executable JAR đã được kiểm tra:

```dockerfile
# Minh họa: pin digest và cập nhật CVE theo release policy.
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY target/catalog-mcp-http.jar /app/server.jar

USER 10001:10001
EXPOSE 8080

ENV SPRING_PROFILES_ACTIVE=http
ENTRYPOINT ["java", "-jar", "/app/server.jar"]
```

**Các điều cần hiểu:**

- `EXPOSE 8080` chỉ là thông tin image, không tự mở firewall/Service.
- `USER 10001` hạn chế chạy root nhưng phải có quyền đọc JAR và thư mục ghi nếu cần.
- Image chỉ chứa artifact; tool cần binary bên ngoài, CA certificates, fonts hay filesystem resources thì cần đóng gói có kiểm soát.
- Container health không tự chứng minh MCP tool contract.
- Tránh đưa secrets vào Dockerfile `ENV` cố định hoặc layer chứa `.env`.

### 9.1. Multi-stage build

Một pipeline có thể dùng build stage Maven/Gradle rồi copy JAR sang JRE image nhỏ. Tuy nhiên:

- Pin builder image/JDK/dependencies, không dựa vào tag `latest`.
- Sử dụng cache dependency có kiểm soát và build reproducibility.
- Kiểm tra SHA-256/artifact signature và SBOM.
- Không copy Maven local repository, tests, source code hoặc secrets vào runtime layer.
- Dùng scanner để kiểm tra image/base OS và các thư viện Java.

Ví dụ dùng `COPY target/...` minh họa rõ ràng rằng **JAR đã được build trước**. Không mô tả một Dockerfile này như một pipeline hoàn chỉnh có thể chạy trên mọi môi trường.

### 9.2. CPU/memory và Java container ergonomics

Khi chạy container:

- Định nghĩa CPU/memory requests/limits phù hợp.
- Kiểm tra JVM nhận biết giới hạn cgroup của runtime/JDK.
- Cân nhắc heap, direct buffers, threads và JVM overhead; đừng cấp `-Xmx` bằng toàn bộ memory limit.
- Dùng timeouts, concurrency limits và output size limits cho tool calls.
- Quan sát OOMKilled, GC pause, thread pool saturation và connection pool.

HTTP MCP Server có thể cần giữ kết nối streaming lâu; số open connections và memory buffers cũng phải được giới hạn.

## 10. Phân tầng cấu hình theo môi trường

Không nên copy một `application.yml` chứa production endpoint/client secret rồi sửa thủ công cho local.

Một mô hình cấu hình:

```text
application.yml                # những default không nhạy cảm
application-stdio.yml          # runtime STDIO
application-http.yml           # runtime HTTP
application-dev.yml            # mock API, debug đã lọc
application-integration.yml    # fixture endpoints, timeouts ngắn
application-staging.yml        # pre-prod backend, credentials riêng
application-prod.yml           # quotas/timeouts/logging production
```

Đây là một **cách tổ chức config**, không phải yêu cầu tên profile bắt buộc. Khi nhiều profiles cùng hoạt động, kiểm tra ưu tiên nguồn property và việc profile nào override profile nào.

### 10.1. Ma trận triển khai

| Môi trường | STDIO | HTTP | Dữ liệu/credential | Kiểm chứng tối thiểu |
| --- | --- | --- | --- | --- |
| **Local dev** | Child JAR từ máy dev, stderr log. | HTTP bind localhost nếu dùng. | Mock/dev secrets, không có production data. | Handshake, tool echo, stdout clean. |
| **Integration CI** | Spawn artifact thật bằng test harness. | Fake/mock HTTP Server hoặc container. | Fixture data, deterministic secrets. | Contract tests, process cleanup, auth error. |
| **Staging** | Bản phân phối gần production nếu có Host local. | Image + ingress gần production. | Staging-only endpoints/identities. | TLS/auth, streaming, probes, load/smoke tests. |
| **Production** | Package ký/pin version do Host quản lý. | Signed image, replicas, proxy, secrets manager. | Least privilege, prod secrets, monitoring. | Health + real MCP contract, rollback readiness. |

**Không mặc định** staging và production dùng chung database hoặc OAuth client registration. Mỗi môi trường nên có resource/audience/scope và secrets riêng để ngăn dữ liệu test chảy vào production.

### 10.2. Biến cấu hình nào được override?

**Cho phép cấu hình theo môi trường:**

- Backend base URL, timeout, pool/concurrency, log level, feature flags.
- HTTP bind address/port, MCP endpoint và ingress host.
- Credential reference, CA truststore/tracing exporter.
- Policy quota/approval theo môi trường nhưng không được “vô tình mở hết” ở production.

**Không nên thay đổi vô kiểm soát:**

- Tool semantic/schema khi cùng một artifact version.
- Tên tool và ý nghĩa quyền của tool.
- Authentication mode nếu làm thay đổi trust boundary.
- Protocol version không có compatibility test.
- Bật tool admin chỉ bằng một biến môi trường do người dùng cuối kiểm soát.

### 10.3. Fail-fast theo transport

Nếu một artifact chứa hai runtime modes, có thể đặt một **property riêng của ứng dụng**:

```yaml
app:
  mcp:
    deployment:
      mode: stdio   # or http
```

Đây là **cấu hình tự viết**, không phải Spring AI property chuẩn. Application startup validation nên từ chối:

```text
mode=stdio nhưng Web server đang bind cổng
mode=http nhưng StdIO protocol reader đang chiếm stdin
mode=http nhưng chỉ có một tool endpoint HTTP khác dự kiến
mode không được hỗ trợ hoặc cấu hình trống
```

Fail-fast có kiểm chứng tốt hơn âm thầm chuyển transport hoặc bỏ qua configuration error.

## 11. Security boundary theo transport

| Câu hỏi | STDIO | Streamable HTTP |
| --- | --- | --- |
| Ai được kết nối? | Ai có quyền start/connect process qua OS/Host. | Ai có thể reach endpoint; Server còn kiểm tra auth. |
| Secret nằm ở đâu? | Host/process env/secret store hoặc downstream credential provider. | Runtime/secret store, OAuth client/RS policy. |
| Quyền filesystem? | OS user của child process; volume mounts. | OS user/container, mounted volumes và backend roles. |
| Phân quyền theo user? | Host cần truyền context đáng tin hoặc cô lập process per user. | OAuth token/validated principal + tenant policy. |
| Bảo vệ mạng? | Không cần cổng cho STDIO, nhưng downstream egress vẫn tồn tại. | TLS, ingress policy, auth, rate, CSRF/CORS/Origin khi phù hợp. |
| Rủi ro đặc thù | Host spawn command tùy ý, stdout noise, process takeover. | Exposed endpoint, token audience, SSRF, cross-origin, proxy/session issues. |

### 11.1. Local không mặc định là trusted

Một MCP Server STDIO có thể được khởi chạy từ package của bên thứ ba. Nó chạy với OS permissions của tài khoản hiện tại và có thể đọc files/call network nếu được cấp quyền. Host cần:

- Kiểm soát nguồn artifact (signature/checksum).
- Không chấp nhận executable path hoặc command từ prompt.
- Chạy least privilege hoặc sandbox/process isolation khi cần.
- Kiểm soát working directory và mounted paths.
- Chỉ cấp environment variables cần thiết.
- Không coi MCP `roots` hoặc tool annotations là filesystem sandbox.

### 11.2. HTTP không được public chỉ vì đã có Docker image

Khi chọn production HTTP:

- Mặc định private network; chỉ mở ingress theo nhu cầu.
- Dùng HTTPS và kiểm tra certificate chain/hostname.
- Dùng OAuth/RS authentication đúng profile, issuer/audience/scope và policy.
- Không truyền bearer của Server A cho Server B.
- Áp rate/quota/payload limits và per-tool authorization.
- Kiểm tra Origin/DNS rebinding đối với local MCP HTTP khi phù hợp.
- Không đưa access token/refresh token vào URL, tool arguments, prompts hoặc logs.

**MCP HTTP Server có HTTP status 200 chưa chắc caller có quyền thao tác**. Tool handler/backend vẫn kiểm tra ownership, tenant và đối tượng.

## 12. Reverse proxy và mạng HTTP: những gì cần giữ nguyên

Một MCP Client có thể gửi request:

```http
POST /mcp HTTP/1.1
Host: catalog-mcp.example.internal
Authorization: Bearer REDACTED_ACCESS_TOKEN
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":12,"method":"tools/list","params":{}}
```

Đây là ví dụ gửi `tools/list` qua HTTP. **Endpoint chính xác và session flow phụ thuộc transport implementation/version**. Không dùng HTTP response `200` trên `/mcp` làm bằng chứng đủ nếu body không phải MCP JSON-RPC hợp lệ.

### 12.1. Reverse proxy phải kiểm chứng những gì?

1. Không bỏ `Authorization` hoặc các header auth được cấu hình.
2. Forward path/query đúng, không rewrite `/mcp` thành endpoint sai.
3. Truyền `Accept`, `Content-Type` và headers giao thức phù hợp.
4. Hỗ trợ response streaming/SSE theo profile; không buffer vô hạn.
5. Có keepalive/idle timeout phù hợp với workload, nhưng không giữ kết nối vô hạn.
6. Giới hạn max request body/response bytes và concurrency.
7. Bảo vệ thông tin ở access logs (không ghi bearer/token).
8. Không follow redirect sang host không tin hoặc làm rò credential.
9. Có tracing headers nếu tổ chức sử dụng W3C Trace Context.
10. Cho phép health endpoints riêng nhưng không expose toàn bộ actuator/admin endpoints.

### 12.2. Proxy buffering là vấn đề hiệu năng và tính đúng đắn

Nếu Server stream events nhưng proxy giữ mọi bytes cho tới khi response đóng, Client có thể:

- Không nhận tiến độ trong thời gian dài;
- Timeout dù Server vẫn đang xử lý;
- Thất bại cancellation hoặc reconnect theo logic ứng dụng;
- Tích lũy memory ở proxy;
- Nhận nhiều dữ liệu dồn một lần.

Tùy proxy, cần cấu hình buffering/flush/idle timeouts phù hợp. Không có **một bộ directives universal** cho Nginx, Envoy, HAProxy, ingress controller và cloud load balancer.

### 12.3. HTTP session và load balancer

Một số Streamable HTTP implementations có **session state** và có thể dùng `Mcp-Session-Id`. Một số thiết kế hỗ trợ stateless hoặc khả năng phục hồi/session storage khác nhau.

Nếu Server lưu state trong memory của replica A:

```text
initialize → replica A
tools/call → replica B
```

thì request sau có thể không tìm thấy session. Cần quyết định rõ:

- Dùng **sticky routing** nếu phù hợp và kiểm thử đúng;
- Hoặc thiết kế session persistence/sharing tương thích SDK;
- Hoặc chọn chế độ stateless khi Server/SDK thực sự hỗ trợ và use case phù hợp;
- Thực hiện session drain/cleanup khi scaling hoặc rolling update.

**Không giả định** cứ tăng `replicas: 3` là mọi MCP session tự hoạt động. Đồng thời không ép stickiness nếu server stateless và không cần.

## 13. Kubernetes cho MCP HTTP: Deployment, Service và probes

Kubernetes có thể quản lý HTTP Server replicas. Ví dụ **khung deployment**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-mcp-http
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-mcp-http
  template:
    metadata:
      labels:
        app: catalog-mcp-http
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: mcp
          image: registry.example.internal/catalog-mcp-http:1.8.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: http,prod
            - name: CATALOG_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: catalog-mcp-credentials
                  key: api-token
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-mcp-http
spec:
  selector:
    app: catalog-mcp-http
  ports:
    - port: 80
      targetPort: http
  type: ClusterIP
```

**Đây là mẫu học tập**, chưa có Ingress, NetworkPolicy, PodDisruptionBudget, ServiceAccount, RBAC, CA/TLS, autoscaling, volume mount, security policy và session affinity. Dự án phải bổ sung chúng theo hạ tầng thật. Các số CPU/memory/replica và probe timings cần đo thực tế.

### 13.1. Health endpoint và MCP handshake là hai bài test khác

`GET /actuator/health/readiness` có thể cho biết Spring Boot app đã sẵn sàng nhận traffic, nếu Actuator và health probes được cấu hình đúng. Nó **không chứng minh**:

- MCP Streamable HTTP endpoint đã đăng ký đúng.
- Client phiên bản hiện tại initialize được.
- Tool discovery schema tương thích.
- Một downstream dependency trả dữ liệu có quyền.

Do đó cần **cả readiness probe** lẫn **MCP smoke/contract test** trong pipeline hoặc synthetic monitoring.

### 13.2. Liveness không nên phụ thuộc một backend luôn bất ổn

Nếu liveness phụ thuộc trực tiếp vào mỗi lần DB query, một sự cố DB tạm thời có thể khiến Kubernetes restart mọi Pod liên tục, làm tình hình tệ hơn. Liveness thường phản ánh process không bị kẹt; readiness phản ánh khả năng nhận request theo policy. Kiểm tra kiến trúc health indicators với từng backend, không dùng một endpoint “all dependencies must be up” cho mọi probe.

### 13.3. Graceful shutdown và session drain

Khi rolling update:

1. Pod cần ngừng nhận traffic mới trước khi termination nếu có thể.
2. Cho các tool calls đang chạy hoàn thành hoặc được hủy theo deadline.
3. Đối soát trạng thái của tool ghi có side effect.
4. Đóng HTTP streams/sessions, giải phóng permit/cursor/backend connections.
5. Không phát hành lại cùng một tác vụ ghi dưới ID mới nếu outcome không rõ.
6. Kiểm tra behavior của proxy/client khi kết nối bị đóng.

`terminationGracePeriodSeconds: 30` là **ví dụ**, không đảm bảo 30 giây đủ. Cần SLA/timeout/tool duration phù hợp, hoặc job queue bền vững cho tác vụ dài.

### 13.4. STDIO không được biến thành Deployment/Service theo suy đoán

Một Deployment khởi chạy STDIO process nhưng không nối stdin của MCP Client tới Server **không tạo ra một MCP endpoint trên mạng**. Nếu cần HTTP, chọn artifact/runtime HTTP thật; nếu cần STDIO, Host phải sở hữu pipe/process hoặc bridge đã được thiết kế rõ.

## 14. Vận hành STDIO: lifecycle, quota và cleanup

Một MCP Host có thể spawn Server STDIO **một lần cho mỗi connection**, sau đó dùng connection đó cho nhiều tool calls. Cũng có triển khai process per Host, per tenant hoặc per request. Phải biết rõ chính sách thực tế.

### 14.1. Không spawn process vô hạn

Ví dụ Host có 500 hội thoại đồng thời mà mỗi hội thoại spawn một JVM riêng:

```text
500 conversations × 1 child JVM
    → startup CPU spike + heap/thread overhead
    → process/file descriptor limits
    → nguy cơ OOM và mất tính sẵn sàng
```

Giải pháp tùy mức cô lập:

- Reuse child process theo một **connection owner** đáng tin, nếu không vi phạm tenant isolation.
- Dùng process pool bounded có lifecycle và health checks.
- Chọn HTTP service khi nhiều Hosts cần dùng chung Server.
- Giới hạn process count, tool concurrency, memory, startup timeout.
- Không chia một process có secrets của tenant A cho tenant B nếu chưa có cơ chế phân quyền đáng tin.

### 14.2. Process shutdown

Một trình tự kết thúc:

```text
Host đóng MCP Client
  → ngừng dispatch tool calls mới
  → yêu cầu hủy/đợi đúng các requests đang chạy
  → đóng stdin theo lifecycle transport
  → chờ child tự exit trong hạn
  → terminate nếu vẫn sống
  → force kill như biện pháp cuối
  → đóng stderr reader, ghi exit code/log đã lọc
```

Không có một `close()` duy nhất được bảo đảm tự dọn cả **process tree** do Server spawn thêm. Cần test trên Windows và Linux/container, nhất là khi tool thực thi subprocesses.

### 14.3. stdout/stderr không được gây deadlock

Nếu stderr ghi nhiều nhưng Host không đọc, OS pipe stderr có thể đầy làm Server bị block, rồi Host chờ stdout vô hạn. Cần consumer riêng cho stderr và **giới hạn log buffer**.

Không in stack trace ra stdout để “nhìn thấy lỗi” trong terminal. STDIO cần bảo đảm **mọi dòng stdout là JSON-RPC hợp lệ** kể cả khi initialize thất bại hoặc tool throw exception.

### 14.4. Cancellation không phải rollback

Nếu người dùng dừng một tool đọc đang quét file, Server có thể kiểm tra cancellation token và dừng. Nhưng nếu một tool ghi đã commit, đóng child process **không đảo ngược giao dịch**. Cần idempotency, job status/reconciliation và thông báo outcome chưa rõ khi cần.

## 15. Quy trình đóng gói và phát hành theo pipeline

Một artifact hoạt động trong IDE là **đầu vào**, không phải bằng chứng đã sẵn sàng phát hành. Nên có pipeline tự động:

```mermaid
flowchart TD
    S["Source commit + locked dependencies"] --> Q["Static checks + unit tests"]
    Q --> J["Build Spring Boot executable JAR"]
    J --> C["STDIO/HTTP contract tests"]
    C --> I["Build OCI image (nếu dùng)"]
    I --> V["Security scan + SBOM + checksum/signature"]
    V --> T["Deploy staging + smoke/load/security tests"]
    T --> A{"Release gate PASS?"}
    A -->|"Không"| F["Reject / fix / rebuild"]
    A -->|"Có"| R["Publish immutable artifact"]
    R --> P["Controlled production rollout"]
    P --> M["Observe SLO + error rate + session health"]
    M --> D{"Regression?"}
    D -->|"Có"| B["Rollback / drain safely"]
    D -->|"Không"| O["Complete rollout"]
```

### 15.1. Cùng source revision, khác artifact purpose

Nếu build hai JARs:

```text
catalog-mcp-stdio-1.8.0.jar
catalog-mcp-http-1.8.0.jar
```

hãy ghi rõ:

- Commit SHA/tag tạo artifact.
- JDK/target platform.
- Spring Boot, Spring AI, MCP SDK version thực sự đi vào binary.
- Tool contract version hoặc compatibility notes.
- SHA-256 checksum và artifact registry location.
- Environment configuration **không chứa secret**.
- SBOM/dependency vulnerability scan status.

Không gắn đuôi cùng version rồi giả định hai JARs có chính xác cùng schema. Cần chạy **contract comparison** để bắt nhầm cấu hình/tool allowlist.

### 15.2. Image tags phải bất biến hoặc pin digest

Nếu cùng tag `catalog-mcp-http:prod` được đẩy lại ở những thời điểm khác nhau, hai Pod có thể chạy image khác nhau dù deployment YAML không đổi.

Trong production, một hướng là pin **image digest** hoặc dùng immutable release tags theo chính sách registry; rollout ghi rõ artifact đã phát hành. Đừng dựa vào `latest` khi cần tái hiện lỗi và rollback.

### 15.3. Quét không đồng nghĩa không còn rủi ro

SBOM/scanner có thể nhận diện CVEs đã biết nhưng không thay:

- Đánh giá permission của tool.
- Test timeout/malformed JSON/authorization.
- Kiểm chứng secrets không vào image layer/log.
- Review dependency provenance và license.
- Test tương thích với actual MCP Clients.

Với Server có thể chạy code/đọc filesystem, cần threat model riêng cho tool capabilities; một image không có CVE đã biết vẫn có thể chứa tool nguy hiểm.

## 16. Kiểm thử artifact STDIO sau khi build

Đừng chỉ kiểm tra service bean; hãy để một **MCP Client/test harness** spawn artifact đúng như Host production.

### 16.1. Trình tự smoke test

1. Xác nhận file executable JAR tồn tại và Java runtime tương thích.
2. Chạy launcher với command/args/env/workdir dự kiến.
3. Đọc `stdout` và `stderr` **bằng hai consumer riêng**.
4. Gửi MCP `initialize` qua `stdin`.
5. Nhận JSON-RPC response hợp lệ, thương lượng protocol version.
6. Gửi `notifications/initialized` theo lifecycle của Client/SDK.
7. Gửi `tools/list`; đối chiếu exact names và `inputSchema`.
8. Gửi `tools/call` tới tool chỉ đọc/echo bằng dữ liệu fixture.
9. Kiểm tra response/call result, `isError` và JSON serialization.
10. Đóng Client/`stdin` đúng cách, chờ process exit có timeout.
11. Đảm bảo không còn child process, pipe hoặc log reader treo.
12. Với lỗi, giữ một **stderr tail có giới hạn** để chẩn đoán, không lưu secrets.

### 16.2. Bộ phát hiện stdout pollution

Harness không được tự bỏ qua banner:

```text
stdout:
  INFO Spring Boot started                # FAIL
  {"jsonrpc":"2.0","id":1,...}             # request có thể chạy sau đó,
                                           # nhưng transport vẫn FAIL
```

Không đủ nếu parser tìm được dòng JSON đầu tiên sau khi bỏ qua text. Nguyên tắc test: **mọi message/frame stdout đều phải hợp MCP JSON-RPC**, kể cả startup, tool execution, exception và shutdown.

### 16.3. Test UTF-8, dòng dài và stderr flood

Một tool echo có thể trả:

```json
{"content":[{"type":"text","text":"Đơn hàng đã được tìm thấy"}]}
```

Test đảm bảo Unicode đi qua pipes đúng. Thêm negative tests:

- Line JSON bị cắt hoặc malformed.
- Nội dung string có newline escaped.
- Response vượt max byte/message.
- Child ghi nhiều stderr, Host vẫn đọc stdout được.
- Child không flush response khiến Client timeout.
- Child exit giữa `tools/call`.
- Process tree không được cleanup khi Host đóng đột ngột.

### 16.4. Không dùng “exit code 0” thay protocol test

Một Server có thể exit code 0 trước khi gửi `initialize` response. Đây vẫn là lỗi **MCP connection/handshake**, không phải test thành công.

## 17. Kiểm thử artifact HTTP sau khi deploy

HTTP deployment cần ít nhất ba lớp kiểm chứng độc lập:

| Lớp | Test | Mục đích |
| --- | --- | --- |
| **Container/process** | JAR start, listen port, health readiness. | Runtime lắng nghe và sẵn sàng cơ bản. |
| **HTTP/transport** | TLS, auth, route, headers, streaming, session. | Kết nối MCP qua network hoạt động đúng. |
| **MCP/business** | `initialize`, `tools/list`, `tools/call`, permissions. | Contract/tool behavior đúng và an toàn. |

### 17.1. Không nhầm HTTP `200` với MCP success

Ví dụ kiểm tra HTTP route:

```text
GET /actuator/health/readiness → HTTP 200
POST /mcp                 → HTTP 200 + JSON-RPC error
```

App có thể **healthy** nhưng MCP operation vẫn lỗi; hoặc HTTP response thành công về mặt transport nhưng `CallToolResult.isError=true` báo tool thất bại. Cần test cả status, JSON-RPC result và business result.

### 17.2. Test auth trước và sau khi cấu hình gateway

Kịch bản:

1. Không gửi token khi MCP resource yêu cầu → request bị từ chối hợp lệ.
2. Gửi token hết hạn/sai issuer/sai audience → không được vào tool handler.
3. Token hợp lệ nhưng thiếu scope → `403` hoặc lỗi quyền phù hợp.
4. Token đúng scope nhưng user/tenant không có quyền đối tượng → bị từ chối.
5. Token hợp lệ, đúng policy → initialize/tool được xử lý.

Đường đi của `Authorization` qua proxy phải được kiểm chứng bằng test; không chỉ vì Host nhận được token mà Server đã nhận đúng.

### 17.3. Test streaming và client disconnect

Cho Server giả lập một request trả event stream:

```text
Client connects
    → Server starts streaming
    → Gateway forwards each event without undue buffering
    → Client disconnects
    → Server/transport handles cancellation/cleanup if supported
```

Kiểm tra giới hạn stream duration, concurrent streams, buffering và memory leak. Khi request có side effect, disconnect không phải bằng chứng rollback.

### 17.4. Test stateful session khi có nhiều replicas

Nếu Server dùng session state:

- Initialize qua replica A, tiếp tục qua replica B.
- Kiểm tra Server nhận diện session hoặc trả lỗi documented nếu không thể.
- Kiểm tra sticky routing/session persistence nếu đó là thiết kế.
- Test restart replica giữa request, session drain và reconnect.
- Không tự copy session ID như bearer token để vượt xác thực.

## 18. Theo dõi khả năng vận hành qua metrics, logs và tracing

STDIO và HTTP có các tín hiệu khác nhau nhưng cùng cần correlation IDs:

```text
conversationId / turnId           # do Host quản lý
toolExecutionId                    # Host callback execution
mcpConnectionId                    # nguồn server
mcpRpcRequestId                    # JSON-RPC request trong connection
traceId / spanId                   # distributed tracing nếu được instrument
businessOperationId                # tool ghi/job nghiệp vụ
```

### 18.1. Metrics gợi ý

| Signal | STDIO | HTTP |
| --- | --- | --- |
| Initialization success/failure | Per process spawn/version. | Per connection/session/version. |
| Startup latency | Spawn JVM → initialize hoàn tất. | Boot readiness, TLS/connect, MCP initialize. |
| Tool latency | MCP Client roundtrip, Server processing. | Network+proxy+Server processing. |
| In-flight calls | Per child process/connection. | Per Pod/tenant/tool/Server. |
| Error category | Process exit, EOF, stdout invalid, tool error. | 401/403, 429, 502/503, timeout, tool error. |
| Resource usage | Child CPU/RAM, process count, file descriptors. | Pod CPU/RAM, streams, threads, connections. |
| Shutdown | Orphan processes, stuck child. | Drain time, connections/sessions lost. |

Các metric names, labels và exporters là **thiết kế ứng dụng**, không phải các metric chính thức mặc định của Spring AI.

### 18.2. HTTP có thể truyền W3C trace context; STDIO không có HTTP headers

Với HTTP, `traceparent`/`tracestate` có thể qua gateway và được instrument ở MCP Server nếu transport/version hỗ trợ hooks thực tế. Với STDIO, **không có HTTP headers**; cần bridge tương thích hoặc mapping Host logs theo connection + JSON-RPC ID. Không tự nhét `traceId` vào tool arguments và gọi đó là trusted tracing.

### 18.3. Log chính xác mà không rò dữ liệu

Nên log:

```json
{
  "event": "mcp.tool.completed",
  "transport": "streamable_http",
  "connection": "catalog-prod",
  "tool": "catalog_get_stock",
  "durationMs": 87,
  "outcome": "success",
  "requestRef": "req-demo-17"
}
```

Không log:

- `Authorization: Bearer ...`, refresh tokens, API keys, client secrets.
- Toàn bộ prompt, tool arguments/result chứa PII.
- Mọi user/orderId dưới dạng metric labels cardinality cao.
- URL có credentials, query strings nhạy cảm.
- Toàn bộ process environment khi debug STDIO.

### 18.4. Theo dõi migration theo transport

Khi chuyển Client từ STDIO sang HTTP, dashboard cần phân biệt:

```text
transport=stdio
transport=streamable_http
```

So sánh initialization success, tool error rate, p95 latency, timeout, payload sizes và số tác vụ đang chạy. Đừng kết luận HTTP “chậm hơn” chỉ từ latency khi HTTP được dùng cho backend từ xa còn STDIO gọi API local; cần điều kiện so sánh tương đương.

## 19. Nâng cấp dependency và MCP protocol: hợp đồng quan trọng hơn phiên bản JAR

Một release Spring AI/MCP Java SDK mới có thể thay:

- Transport initialization API, naming hoặc cấu hình starter.
- Protocol versions/capabilities được Client–Server thương lượng.
- Hình dạng tool schema và kết quả structured content.
- Session semantics và Streamable HTTP behavior.
- Mapping errors/cancellation/progress notifications.
- Auth discovery/transport behavior theo profile.
- Tracing/metrics hooks hoặc auto-configuration.

**Không chỉ test chương trình khởi động.** Cần có **compatibility matrix** giữa Server mới và các Clients thật sự đang triển khai.

### 19.1. Bảng tương thích mẫu

| Client | Transport | Server v1.7 | Server v1.8 | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Spring AI Host A (version đã khóa) | STDIO | PASS | PASS | Khởi tạo, liệt kê tool và gọi được. |
| Desktop Host B (version đã khóa) | STDIO | PASS | CẦN TEST | Không tự giả định hỗ trợ capabilities mới. |
| Backend Host C | Streamable HTTP | PASS | PASS | Auth/session/streaming tương thích. |
| Legacy Client D | HTTP+SSE cũ | PASS | CẦN MIGRATE | Không tự coi như Streamable HTTP. |

Bảng là **mẫu theo dõi**, không phải kết quả tương thích có thật. Ký hiệu PASS phải đến từ bài test thực sự trên artifacts thật.

### 19.2. Schema tiến hóa an toàn

Ví dụ tool:

```json
{
  "name": "catalog_find_product",
  "arguments": {
    "query": "router",
    "limit": 10
  }
}
```

Nếu Server mới thêm tham số tùy chọn `locale` với default hợp lý, clients cũ có thể tiếp tục hoạt động khi schema tương thích. Nhưng đổi `limit` từ số nguyên sang object, đổi tool name hoặc bỏ field bắt buộc có thể phá Clients.

Nguyên tắc:

1. Ưu tiên bổ sung tính năng không phá vỡ contract.
2. Không thay ý nghĩa nghiệp vụ của cùng tên tool một cách âm thầm.
3. Review thay đổi `required`, `enum`, `type`, schema output, error semantics.
4. Ghi deprecation window và migration guide.
5. Test với Clients pinned cũ, không chỉ Client phiên bản mới.

### 19.3. Version negotiation không phải permission

Một Client nói hỗ trợ protocol version X không có nghĩa nó có quyền gọi mọi tool Server công bố. OAuth, principal, tenant, object-level authorization và approval cho hành động có tác động **vẫn phải thực thi độc lập**.

## 20. Rolling update, canary, blue/green và rollback

Với HTTP, có thể triển khai nhiều replicas và chuyển traffic dần:

```mermaid
flowchart TD
    C["MCP Clients"] --> G["Ingress / traffic split"]
    G -->|"90%"| O["Stable HTTP Server v1.7"]
    G -->|"10%"| N["Canary HTTP Server v1.8"]
    O --> B["Backends"]
    N --> B
    N --> M["Monitor: errors, latency,<br/>session continuity, tools"]
    M --> D{"SLO + contract PASS?"}
    D -->|"Có"| F["Increase rollout"]
    D -->|"Không"| R["Drain and rollback"]
```

### 20.1. Với stateless HTTP

Nếu thực sự stateless, request mới có thể được phân phối tới bất kỳ replica tương thích. Tuy nhiên vẫn cần:

- Stable schema/tool names trong rollout window;
- Auth và downstream compatibility;
- Retry-safe behavior;
- Endpoint/data compatibility;
- Readiness/drain để tránh gửi request tới Pod đang dừng.

### 20.2. Với stateful HTTP sessions

Rolling update phức tạp hơn:

```text
Client session S1 → replica A (v1.7)
Replica A draining
Client tiếp tục S1 → replica B (v1.8)
```

Replica B có thể không biết session S1. Cần một trong các chiến lược đã thiết kế/test:

- Sticky routing giữ session trên A tới khi hết hạn/drain;
- Session persistence/sharing tương thích;
- Client reconnect/reinitialize có hướng dẫn;
- Chấp nhận gián đoạn có kiểm soát nếu use case cho phép và người dùng được báo đúng.

**Không tự di chuyển stateful sessions** chỉ bằng thay `replicas` hoặc bật cookie stickiness nếu protocol/session mapping không tương thích.

### 20.3. Rollback không đảo ngược side effects

Nếu Server v1.8 đã gọi tool tạo đơn hàng trước khi rollback sang v1.7, việc đổi image lại **không xóa đơn đã tạo**. Cần:

- Business idempotency và audit.
- Transactional migration/compatibility với backend.
- Theo dõi thao tác đang chạy khi drain.
- Reconciliation cho requests có outcome chưa rõ.
- Khả năng chạy cùng schema dữ liệu trong rollback window.

### 20.4. STDIO rollout khác HTTP

Với STDIO, Host thường điều khiển executable version được cài trong máy/container Host:

1. Phát hành binary/JAR đã ký và checksum.
2. Cập nhật cấu hình Client chỉ tới path/version artifact mới.
3. Ngừng spawn version cũ khi an toàn; không thay file đang chạy giữa chừng.
4. Cho existing child processes hoàn tất hoặc dừng có kiểm soát.
5. Khi lỗi, chuyển lại path/package version trước và tạo child mới.

Không nên overwrite một JAR đang được nhiều Hosts sử dụng khi chưa biết cách các process đang chạy và file locks của OS xử lý.

## 21. Runbook khi khởi động/thực thi thất bại

### 21.1. Sự cố STDIO

| Triệu chứng | Khả năng | Hành động kiểm tra |
| --- | --- | --- |
| Không spawn được | Sai executable, path, cwd, permissions/JDK. | Verify command/args, executable JAR, process startup error. |
| Exit ngay lập tức | Exception startup, thiếu env/dependency. | Đọc stderr và exit code, tránh logging secrets. |
| `initialize` parse fail | Banner/log/stack trace trên stdout. | Inspect stdout frames, chuyển log sang stderr. |
| `initialize` timeout | Server không flush/đọc stdin hoặc process treo. | Bounded timeout, handshake test, stderr drain. |
| `tools/list` rỗng | Không có tool registration/capability. | Kiểm tra Server tool callbacks/beans/config. |
| Một request làm Host treo | Blocking callback, không hủy/timeout. | Timeout tool, concurrency limit, cancellation, cleanup. |
| Nhiều process mồ côi | Host không đóng child và descendants. | Test shutdown, process owner, kill escalation có giới hạn. |
| Chỉ fail trên Windows | Paths, JDK, encoding, file permissions. | Test `java.exe`, Unicode/CRLF, process lifecycle. |

### 21.2. Sự cố HTTP

| Triệu chứng | Khả năng | Hành động kiểm tra |
| --- | --- | --- |
| Readiness 200 nhưng initialize fail | MCP endpoint/config sai. | Chạy MCP handshake thật, xem path/protocol. |
| 404 tại `/mcp` | Route không đăng ký hoặc proxy rewrite sai. | Kiểm tra SDK endpoint, Ingress/Service mapping. |
| 401 | Token thiếu/hết hạn/sai issuer/audience. | Inspect auth challenge, token manager/Resource Server policy. |
| 403 | Thiếu scope/ownership/tenant policy. | Kiểm tra quyền nghiệp vụ, không tự nâng quyền. |
| 413 | Payload vượt giới hạn. | Giảm/phan trang request, giới hạn bytes thực. |
| 429 | Rate/quota policy. | Tôn trọng `Retry-After` và tổng retry budget. |
| 502/503 | Proxy/Pod chưa ready/crash/overload. | Pod events, readiness, connection pools, rollout trạng thái. |
| Event stream bị trễ | Proxy buffering, idle timeout, slow consumer. | Test streaming end-to-end, backpressure, proxy settings. |
| Session bị mất giữa requests | Stateful route qua replica khác. | Xem session strategy, sticky routing/shared state. |
| CPU/RAM tăng sau disconnect | Task/backend chưa cleanup. | Cancellation, permit/stream cleanup, async jobs. |

### 21.3. Chẩn đoán đúng tầng

```mermaid
flowchart TD
    E["MCP operation thất bại"] --> D{"STDIO hay HTTP?"}
    D -->|"STDIO"| P{"Spawn thành công?"}
    P -->|"Không"| PC["Executable/path/JDK/permission"]
    P -->|"Có"| F{"stdout JSON-RPC sạch?"}
    F -->|"Không"| LO["Banner/logger/encoding/framing"]
    F -->|"Có"| I["Initialize/tool lifecycle + stderr"]
    D -->|"HTTP"| N{"HTTP route reachable?"}
    N -->|"Không"| NET["DNS/TLS/proxy/Service/Pod"]
    N -->|"Có"| AUTH{"Auth/protocol hợp lệ?"}
    AUTH -->|"Không"| SEC["401/403/handshake/version"]
    AUTH -->|"Có"| TO["tools/list → tools/call → backend"]
```

Đừng sửa business tool khi Server chưa trả `initialize`, và đừng sửa proxy khi thực tế lỗi là OAuth `403` ở chính Server.

## 22. Kiểm thử tự động toàn chuỗi từ artifact đến Host

Một kế hoạch kiểm thử phát hành cần kiểm tra **cả hai kiểu transport** nhưng không bắt buộc Client dùng LLM thật.

### 22.1. Contract test không cần model

Với một **fake MCP Client hoặc MCP SDK Client**:

```text
initialize
  → check server capabilities/version
tools/list
  → assert exact tool names + inputSchema
tools/call for read-only fixture
  → assert content/isError/output validation
close
  → assert resources/process/session drained
```

Các request này xác minh MCP contract trực tiếp. Khi cần test `ChatClient`, thêm model/provider ở tầng E2E riêng; không dùng một câu trả lời AI đúng làm bằng chứng tool đã thực sự được gọi.

### 22.2. Test lỗi sớm trong pipeline

Để build fail khi:

- STDIO Server in bất kỳ non-JSON-RPC content lên stdout.
- HTTP Server không thực sự hỗ trợ endpoint/protocol mà Client cần.
- Tool schema thay đổi không tương thích và chưa khai báo breaking change.
- Artifact JAR không chạy với JDK đích.
- Image chứa secrets hoặc chạy sai user/permission policy.
- Readiness báo healthy nhưng synthetic MCP initialization fails.
- HTTP OAuth không kiểm tra sai audience/scope.
- Server không dừng request dài/cleanup khi Host disconnect theo chính sách.
- Rollback image không tương thích schema backend.

### 22.3. Tiêu chí chống flaky

- Không chỉ `Thread.sleep(2000)` rồi kết luận process ready.
- Chờ **protocol response** với deadline hữu hạn.
- Giữ stderr drain song song, không merge pipes.
- Dùng fake backend/dữ liệu cố định, không gọi production.
- Không dùng port cứng bị tranh chấp trong parallel CI nếu có thể cấu hình.
- Tắt các tool side-effect thật hoặc cô lập test transaction.
- Dọn mọi process/container/temp files trong `finally`/test teardown.
- Chạy tối thiểu một vòng trên runtime/OS đích.

## 23. Ma trận test hai kiểu đóng gói

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | STDIO JAR chạy với JDK được hỗ trợ. | Child spawn và MCP initialize thành công. |
| T02 | STDIO JAR thiếu dependency/runtime. | Fail startup rõ ràng, không chờ vô hạn. |
| T03 | Launcher STDERR log bình thường. | stdout vẫn chỉ có JSON-RPC. |
| T04 | Banner/log bị in stdout. | Contract test FAIL, không bỏ qua dòng lỗi. |
| T05 | STDIO Server không flush response. | Timeout hữu hạn và cleanup process. |
| T06 | STDIO Server exit giữa tools/call. | Client nhận transport error, không báo tool success. |
| T07 | STDIO Host đóng stdin. | Child exit theo policy, không mồ côi. |
| T08 | STDIO chạy trong container với `-i`, không TTY. | JSON-RPC frames sạch, không có terminal echo. |
| T09 | STDIO container bật `-t`. | Test phát hiện nếu framing/log streams bị nhiễu. |
| T10 | STDIO process không có network egress. | Tool chỉ đọc local hoạt động; downstream API cần network thì fail có chẩn đoán. |
| T11 | Host tự cung cấp `command` từ model. | Security policy chặn executable không duyệt. |
| T12 | Host đa tenant dùng chung child process. | Không lộ secret/data/identity giữa tenants. |
| T13 | HTTP image khởi động với đúng profile. | Web server + MCP endpoint đúng, health ready. |
| T14 | HTTP health 200 nhưng MCP route sai. | Smoke test protocol phát hiện lỗi. |
| T15 | HTTP request không Bearer khi cần auth. | Bị từ chối, tool handler không chạy. |
| T16 | Token sai issuer/audience/scope. | Server bảo vệ quyền theo chính sách. |
| T17 | HTTP Ingress rewrite `/mcp` sai. | Test 404/route mismatch cảnh báo release. |
| T18 | Proxy buffer event stream quá lâu. | Streaming latency test phát hiện. |
| T19 | Proxy cắt HTTP session headers. | Session lifecycle test phát hiện. |
| T20 | Hai replicas dùng local in-memory session. | Test xác định sticky/shared/stateless strategy. |
| T21 | Rolling restart có tool call đang chạy. | Drain/timeout/cancellation phù hợp, outcome rõ. |
| T22 | Tool ghi đã commit trước Pod crash. | Idempotency/reconciliation, không retry mù. |
| T23 | Secret nằm trong image ENV/Docker layer. | Supply-chain/security gate từ chối. |
| T24 | Artifact bị thay đổi nhưng dùng cùng version mutable. | Digest/checksum/release policy phát hiện. |
| T25 | Nâng Spring AI/MCP SDK nhưng tool schema đổi. | Compatibility matrix/test chặn release. |
| T26 | Legacy SSE Client gọi Streamable HTTP Server. | Báo incompatibility hoặc migration path, không giả định tương đương. |
| T27 | Rollback HTTP image sau schema migration. | Backend compatibility/rollback test có kết quả rõ. |
| T28 | STDIO JAR cũ và mới cùng tồn tại. | Host dùng đúng pin version, không lẫn process. |
| T29 | Local HTTP bind `0.0.0.0` ngoài ý định. | Policy/security test chặn phơi lộ mạng. |
| T30 | Container memory thấp hơn JVM heap+overhead. | Load test phát hiện OOM và chỉnh policy. |
| T31 | Container chạy root ngoài chính sách. | Deployment/security lint FAIL. |
| T32 | Server có tool admin chỉ ở profile test. | Production `tools/list` không công bố tool admin. |
| T33 | Web HTTP app được cấu hình cả STDIO reader. | Mode validation fail-fast. |
| T34 | STDIO child in stderr quá nhiều. | Separate drain không deadlock và giới hạn log buffer. |
| T35 | Phát hành lên staging gọi nhầm production backend. | Env/secret isolation test fail. |
| T36 | Health liveness phụ thuộc DB chập chờn. | Khả năng restart storm được phát hiện và sửa. |
| T37 | HTTP stream disconnect trong tool đọc. | Cleanup permits/buffers, không leak. |
| T38 | MCP client gửi JSON-RPC error/tool isError. | Host phân loại đúng; không gộp success. |
| T39 | Model đã biết câu trả lời và không gọi MCP. | E2E không dùng answer text làm bằng chứng MCP. |
| T40 | Các Clients version cũ gọi server mới. | Handshake/tool contract đúng theo compatibility matrix. |

## 24. Thực hành: cùng Catalog tool chạy STDIO local và HTTP staging

**Bối cảnh:** Một nhóm phát triển có Spring AI Host và một MCP Server catalog dùng chung `CatalogService`, cung cấp hai tools:

```text
catalog_find_product(query, limit)
catalog_get_stock(sku)
```

Yêu cầu phân phối:

```text
Local developer:
  Spring AI Host → STDIO child JAR → Mock Catalog API

Staging:
  Spring AI Host → HTTPS → Ingress
      → MCP HTTP container → Staging Catalog API
```

### 24.1. Các bước triển khai

**Bước 1 — Kiểm tra hợp đồng chung:** Định nghĩa `inputSchema`, output/error semantics của hai tools. Tool đọc phải có giới hạn query, `limit` và timeout.

**Bước 2 — Tách transport:** Đảm bảo Server STDIO khởi động `WebApplicationType.NONE` và không mở HTTP port. Server HTTP có Web MVC/WebFlux runtime và MCP endpoint đúng version.

**Bước 3 — Đóng gói JAR:** Tạo executable JAR, ghi artifact hash, JDK/version. Không dựa vào `bootRun`/IDE launch command làm phương thức phân phối.

**Bước 4 — Kiểm tra STDIO stdout:** Tắt banner, cấu hình stderr logging, chạy harness child process. Nếu một dòng log lên stdout, test phải fail.

**Bước 5 — Cấu hình Host local:** Khai báo `stdio.connections` với command/args/path rõ ràng. Đặt environment chỉ gồm dữ liệu test cần thiết.

**Bước 6 — Chạy MCP handshake:** Dùng MCP SDK Client thật, gọi `initialize`, `tools/list`, `tools/call catalog_get_stock` với SKU giả.

**Bước 7 — Negative test STDIO:** Làm Server in `Starting...` vào stdout và xác nhận test phát hiện; thử JAR không tồn tại, crash, timeout và process cleanup.

**Bước 8 — Đóng gói HTTP image:** Đóng gói JAR HTTP trong runtime image không root, dùng immutable release tag/digest. Không ghi staging/prod secret trong layer.

**Bước 9 — Triển khai staging:** Dùng container/Kubernetes, readiness/liveness riêng, ingress TLS và private network. Điều chỉnh resource limits phù hợp.

**Bước 10 — Cấu hình auth:** Staging MCP HTTP Server xác minh credential/scope/tenant theo use case. Không có token → bị từ chối; token hợp lệ → tiếp tục handshake.

**Bước 11 — Smoke HTTP:** Chạy Client qua proxy, verify `initialize`/`tools/list`/`tools/call` và streaming/session behavior nếu có.

**Bước 12 — Multi-replica test:** Tăng từ một lên hai replicas, kiểm tra session state, connection behavior và rolling update.

**Bước 13 — Load và fault test:** Đo latency, queue, CPU/RAM, tool errors, ngắt kết nối, Pod kill, retry/rollback. Không dùng tool ghi thật trong test vô kiểm soát.

**Bước 14 — Compatibility:** Dùng Clients pinned cũ/mới test cùng tool contract. Nếu thêm optional field, kiểm tra Clients cũ không lỗi.

**Bước 15 — Canary:** Triển khai một phần traffic lên Server version mới; quan sát startup, MCP handshake errors, tool p95, session resets, authorization errors.

**Bước 16 — Rollback drill:** Khôi phục image/JAR version trước và kiểm tra trạng thái các jobs/requests có side effect nếu có.

**Bước 17 — Vận hành:** Lập dashboard/alert cho process exits, HTTP 5xx, in-flight calls, stream duration, memory, error category và protocol compatibility.

### 24.2. Tiêu chí hoàn thành

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Hợp đồng thống nhất | Hai transports công bố tools/schemas tương thích đúng chủ đích. |
| STDIO executable | Spawn được bằng đúng java/args, không phụ thuộc IDE. |
| stdout sạch | 100% stdout frames hợp MCP, log chỉ trên stderr. |
| Runtime ownership | Không leak child processes, pipes hoặc shared resources. |
| HTTP runtime | Đúng MCP endpoint/transport, TLS/proxy routing và readiness. |
| Security | Least privilege, secret isolation, auth đúng principal/scope/tool. |
| Container | Không root, resource limits hợp lý, artifact không có secret. |
| Multi-instance | Session/canary/rolling strategy được test. |
| Upgrade | Compatibility matrix, pin versions, release notes, rollback plan. |
| Tác vụ có side effect | Không retry mù và có reconciliation khi outcome chưa rõ. |
| Quan sát | Có logs, metrics, traces/correlation và alerting. |
| Bằng chứng | Tests chạy với **artifact/process/image thật**, không chỉ mock business methods. |

## 25. Những sai lầm hay gặp khi chuyển từ demo sang production

**Sai lầm 1: Chỉ dùng `spring.main.banner-mode=off` để kết luận stdout STDIO sạch.**

Banner không phải nguồn log duy nhất. Logger, launch script, exception hoặc thư viện phụ vẫn có thể in `System.out`. Cần contract test toàn bộ protocol channel.

**Sai lầm 2: Dùng `docker run -it` cho STDIO vì trông giống chạy terminal.**

Pseudo-TTY có thể làm thay đổi framing, echo và trộn streams. Khi Client cần pipes, ưu tiên `-i`, không `-t`.

**Sai lầm 3: Đưa một STDIO JAR lên Kubernetes Deployment rồi tự gọi đó là MCP Server HTTP.**

STDIO không tự lắng nghe HTTP. Cần thực sự cấu hình/đóng gói transport HTTP, hoặc có bridge chủ động (không mặc định).

**Sai lầm 4: Có Spring Boot web server nên `/mcp` chắc chắn hoạt động.**

Web runtime không tự tạo MCP endpoint. Cần đúng MCP starter/transport config/version và handshake test.

**Sai lầm 5: Chỉ kiểm tra HTTP health 200.**

Health chứng minh một lớp sẵn sàng; không đủ cho MCP initialize, capability negotiation, tool call và auth.

**Sai lầm 6: Gộp STDIO và HTTP trong một profile để đỡ tốn artifact.**

Điều này có thể vô tình phơi công cụ nội bộ ra mạng. Chỉ bật đồng thời nếu security/lifecycle được thiết kế và test rõ.

**Sai lầm 7: Đưa access token vào image hoặc log Dockerfile.**

Secret có thể tồn tại trong registry layers, build cache và CI logs. Dùng secret manager/env injection có quyền tối thiểu, không lưu raw secret trong artifact.

**Sai lầm 8: Tăng replicas HTTP và bỏ qua session semantics.**

Với Server stateful, những request tiếp theo có thể đi sang replica khác. Phải test state strategy và rolling drain.

**Sai lầm 9: Nâng server JAR nhưng không kiểm tra Client đang chạy.**

Tool names, schemas, result types và MCP protocol/capabilities có thể đổi. Cần compatibility tests đúng phiên bản Clients hiện hữu.

**Sai lầm 10: Retry mọi tool khi rollout làm mất kết nối.**

Một tool ghi có thể đã commit. Cần phân biệt read-only và side-effecting, idempotency và đối soát outcome.

## 26. Câu hỏi tự kiểm tra

**1. Khác biệt nền tảng giữa đóng gói STDIO và HTTP MCP Server là gì?**

STDIO là chương trình được Host khởi chạy và nói chuyện qua `stdin/stdout`; HTTP là service lắng nghe HTTP(S) endpoint, cần gateway/network/auth/session/health/scaling. Hai transport có cùng mục tiêu MCP nhưng khác runtime và failure modes.

**2. Vì sao STDIO Server không được dùng stdout để in log?**

Vì stdout là protocol channel JSON-RPC. Bất kỳ dòng không thuộc MCP cũng có thể phá framing/handshake. Dùng stderr/collector riêng cho logs.

**3. Tắt Spring Boot banner đã đủ đảm bảo stdout sạch chưa?**

Chưa. Logger, launch script và thư viện có thể vẫn ghi stdout. Cần test protocol toàn luồng.

**4. Có thể dùng `docker run -it` để chạy MCP STDIO ổn định không?**

Không nên mặc định. TTY có thể echo/merge streams và thay đổi framing. Nếu Host dùng STDIO pipes, thường dùng `-i` không `-t`.

**5. Nếu đặt STDIO container trong Pod, Kubernetes Service có tự kết nối stdin/stdout tới Client Pod khác?**

Không. Kubernetes Service định tuyến network connections; STDIO pipes thuộc process. Cần Host sở hữu pipe hoặc một bridge tự thiết kế, không có cơ chế tự động.

**6. Một Spring Boot application chạy cổng 8080 có chắc hỗ trợ MCP Streamable HTTP?**

Không. Cần đúng adapter/starter, endpoint và protocol config rồi test `initialize`/`tools/list`/`tools/call` qua HTTP.

**7. Vì sao phải kiểm tra `tools/list` sau khi đổi profile?**

Vì profile/bean selection có thể làm một tool bị ẩn, thiếu hoặc vô tình công bố tool admin. Danh sách tools thật là bằng chứng contract/runtime.

**8. Một HTTP readiness probe trả 200 có đủ kết luận tool hoạt động không?**

Không. Nó không chứng minh MCP handshake, authentication, schema hay business service. Cần MCP smoke tests riêng.

**9. Vì sao tăng số replicas có thể làm MCP HTTP Client bị lỗi?**

Nếu Server giữ session state trong memory của từng replica, request sau có thể đi tới replica khác. Cần session strategy/affinity hoặc stateless support được kiểm thử.

**10. Khi triển khai HTTP qua reverse proxy, những điều gì cần kiểm tra?**

TLS, authentication headers, MCP route, content/accept headers, streaming/buffering, timeouts, session headers, request size, log redaction, shutdown/drain và trace context nếu dùng.

**11. Một access token hợp lệ có cấp quyền cho mọi tool không?**

Không. Server cần issuer/audience/scope, tenant và object-level authorization; thao tác có tác động có thể cần user confirmation riêng.

**12. Vì sao không dùng `latest` làm hình ảnh production duy nhất?**

Tag mutable khiến rollout khó tái hiện; các Pod có thể có image khác nhau. Pin immutable version/digest/checksum giúp kiểm tra và rollback.

**13. Nâng Spring AI/MCP SDK chỉ cần test Server khởi động?**

Không. Phải test negotiated MCP protocol version, tool schemas, transport/session semantics, error behavior, auth và tương thích Client cũ.

**14. Rollback HTTP image có tự hoàn tác đơn hàng đã được tạo?**

Không. Deployment rollback chỉ đổi code đang chạy; side effects cần business idempotency, audit và reconciliation.

**15. Khi STDIO Client đóng một tool request, có nên kill shared process ngay?**

Không nếu process đang phục vụ calls khác. Hủy đúng execution theo lifecycle khi được hỗ trợ; process termination là bước escalation có đánh giá ownership.

**16. Tại sao secrets cho dev/staging/prod phải tách?**

Để tránh test tác động production, giảm phạm vi lộ credential và áp least privilege/rotation theo từng môi trường.

**17. Native executable có luôn tốt hơn JAR cho Spring AI MCP?**

Không. Startup/memory có thể tốt nhưng cần kiểm chứng AOT, reflection, SSL/serialization, STDIO/HTTP transports và compatibility. JAR có thể là baseline dễ vận hành hơn.

**18. Khi Spring AI `ChatClient` trả lời đúng, có chứng minh MCP Server đã được đóng gói đúng?**

Không. Model có thể trả lời từ kiến thức hoặc cache mà không gọi tool. Cần test protocol và thực thi tool trên artifact thật.

**19. Vì sao không dùng cùng một config transport cho mọi môi trường mà không validate?**

Vì local, CI, staging, prod khác security/network/lifecycle. Misconfiguration có thể bật HTTP ngoài ý muốn, trỏ sai backend hoặc đưa secrets vào image.

**20. Khi Server nhận request ghi và kết nối mất giữa rollout, hành vi nào an toàn?**

Không tự retry bằng giao dịch mới. Ghi trạng thái chưa rõ, đối soát bằng business operation ID/idempotency key và chỉ báo hoàn tất khi có bằng chứng.

---

**Ghi nhớ:** Triển khai Spring AI MCP Server thành công không chỉ là build JAR hoặc chạy Docker. **STDIO** là **child process do Host sở hữu**, phải giữ **stdout chỉ có JSON-RPC, stderr dành cho logs**, kiểm tra command/args/env, process isolation và cleanup. **Streamable HTTP** là **dịch vụ mạng**, cần đúng starter/endpoint, TLS/auth, reverse proxy, streaming, readiness, session strategy, resource limits và rolling drain. Dùng **profiles và artifacts bất biến** để tách môi trường, không để transport/profile expose nhầm tool, test **`initialize` → `tools/list` → `tools/call`** trên artifact thật, đo observability, pin dependency/protocol compatibility và tập dượt canary/rollback. Với tools có side effect, **rollback hạ tầng không phải rollback nghiệp vụ**: luôn giữ authorization, idempotency và trạng thái đối soát.
