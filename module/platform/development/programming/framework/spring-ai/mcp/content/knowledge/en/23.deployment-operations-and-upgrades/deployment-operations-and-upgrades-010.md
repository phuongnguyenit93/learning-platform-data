# Rà soát thay đổi package, starter, annotation và transport khi nâng cấp

> **Chương:** Triển khai, vận hành và nâng cấp  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI giúp ứng dụng AI dùng Model Context Protocol (MCP) để truy cập công cụ, tài nguyên và prompt qua một hợp đồng thống nhất. Khi nâng cấp Spring AI, Spring Boot hoặc MCP Java SDK, lỗi không chỉ nằm ở chỗ Java code không biên dịch: tên dependency, package annotations, JSON Schema, auto-configuration, transport và vòng đời MCP Client/Server đều có thể đổi. Một lần nâng cấp cần được kiểm theo **nhiều ranh giới** trước khi cho `ChatClient` gọi công cụ có dữ liệu thật hoặc side effect.

Bài này lấy các thay đổi có tài liệu công khai từ **Spring AI 1.x → 2.0/2.1** và **MCP Java SDK 1.x → 2.x** làm ví dụ, đồng thời giải thích lựa chọn giữa MCP legacy và bản **2026-07-28 (MODERN)**. Không phải mọi ứng dụng đang dùng đúng các phiên bản đó; hãy lập bảng *phiên bản nguồn → phiên bản đích* trước khi sao chép bất cứ lệnh hay cấu hình nào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt việc nâng **Java dependencies**, đổi **source imports**, đổi **annotation scanner** và chuyển **giao thức/transport**.
2. Lập danh mục Spring Boot, Spring AI BOM, MCP Java SDK, module/starter, cấu hình và các client/server liên quan.
3. Rà soát cụ thể các package annotation `org.springaicommunity.mcp.*` chuyển vào `org.springframework.ai.mcp.annotation.*`.
4. Nhận biết dịch chuyển nhóm Maven `mcp-spring-webflux` và `mcp-spring-webmvc` vào Spring AI, đồng thời kiểm các class transport đổi package.
5. Chọn và xác minh các starters cho client chuẩn/WebFlux và server STDIO/WebMVC/WebFlux.
6. Kiểm `@McpTool`, `@McpToolParam`, `@McpResource`, `@McpPrompt`, `@McpComplete`, registration và generated JSON Schema sau nâng cấp.
7. Hiểu khác biệt giữa SSE legacy, Streamable HTTP, stateless transport và MCP 2026-07-28 `MODERN`.
8. Điều chỉnh API customizer và hành vi validation của MCP SDK 2.x mà không làm sai header xác thực hoặc hợp đồng công cụ.
9. Thiết kế bộ contract tests kiểm `tools/list`, `tools/call`, `resources/read`, `prompts/get`, sync/async, ACL và thất bại mạng.
10. Triển khai thử theo canary/blue-green, giám sát kết quả, giữ bí mật và có phương án rollback thực tế.

---

## 1. Nâng cấp không phải chỉ thay một dòng version

Một hệ thống có thể trông như sau:

~~~mermaid
flowchart LR
  A["Spring Boot + Spring AI ChatClient"] --> B["ToolCallbackProvider"]
  B --> C["MCP Client starter / SDK"]
  C --> D["STDIO, SSE hoặc HTTP"]
  D --> E["MCP Server starter / SDK"]
  E --> F["@McpTool / @McpResource / @McpPrompt"]
  F --> G["Domain service / DB / external API"]
~~~

Khi đổi dependency, có ít nhất năm loại thay đổi:

| Loại | Ví dụ | Nếu bỏ sót |
| --- | --- | --- |
| **Build/dependency** | Starter artifact đổi; transitive SDK khác | `ClassNotFoundException`, `NoSuchMethodError` |
| **Source/package/API** | Import annotation và transport đổi | Compile error; callback/bean không chạy |
| **Runtime auto-configuration** | Scanner, `SYNC`/`ASYNC`, capability defaults | Server khởi động nhưng `tools/list` trống |
| **Wire protocol/transport** | SSE → Streamable HTTP; legacy → MODERN | Handshake/endpoint/response không tương thích |
| **Hợp đồng và bảo mật** | `inputSchema`, auth headers, tenant scoping | Tool lỗi, mất quyền kiểm soát, ghi dữ liệu trùng |

**Thành công biên dịch không đồng nghĩa thành công tích hợp.** Một annotation không được scanner đọc có thể để server khởi động bình thường nhưng công cụ biến mất. Một HTTP endpoint trả `200` vẫn có thể chứa `CallToolResult.isError=true`.

### 1.1. Chọn một thay đổi chính cho mỗi đợt

Tránh đồng thời:

- Nâng Spring Boot major.
- Nâng Spring AI major.
- Thay MCP Java SDK qua vài major.
- Đổi WebMVC ↔ WebFlux.
- Chuyển SSE sang Streamable HTTP.
- Chuyển protocol legacy sang `MODERN`.
- Thay authentication và business tool schemas.

Khi tất cả đổi cùng lúc, một lỗi timeout hay mất tool không còn dễ khoanh vùng. Ưu tiên **nâng thư viện cho cùng giao thức đang dùng**, kiểm ổn định; sau đó mới cân nhắc chuyển transport/protocol. Nếu phụ thuộc yêu cầu đổi cùng lúc, phải tách thành các kiểm thử và deployment gates độc lập.

## 2. Preflight: lập inventory trước khi sửa code

Ghi một **baseline manifest** như sau. Giá trị bên dưới là **ví dụ**, không phải phiên bản thực của mọi dự án.

~~~yaml
baseline:
  java: "21"
  springBoot: "3.x"
  springAiBom: "1.1.x"
  mcpJavaSdk: "1.x, resolved from dependency tree"
  mcpProtocol: "legacy"
  appClient:
    starter: "spring-ai-starter-mcp-client-webflux"
    type: "SYNC"
    transport: "streamable-http"
    endpoint: "/mcp"
  mcpServer:
    starter: "spring-ai-starter-mcp-server-webmvc"
    type: "SYNC"
    protocol: "STREAMABLE"
  operations:
    tools: ["get_order_status", "create_return_request"]
    resources: ["kb://policy/{id}"]
    prompts: ["explain-return-policy"]
  authorization: "HTTP principal + per-tool/tenant ACL"
  releaseStrategy: "canary with tested rollback"
~~~

Đối với dự án thật, bổ sung:

- Spring Boot patch và JDK baseline, OS/container base image.
- Spring AI BOM version (và parent/dependencyManagement).
- Phiên bản MCP SDK **được resolve thực**, không chỉ version ghi trong POM.
- Artifact của annotations, MCP transport, model provider và WebFlux/WebMVC.
- Tập clients bên ngoài nào gọi MCP Server (IDE host, agent, app nội bộ).
- Endpoint, reverse proxy, TLS, Origin/CORS, authentication và timeouts.
- Session/reconnect, SSE streaming, progress/logging/notifications/roots/sampling/elicitation.
- Tên tools, URI templates, prompt names và các JSON schemas hiện tại.
- Side effects, idempotency, quyền tenant, quota, audit, metrics.
- Khả năng rollback dữ liệu nếu đã có migration database.

### 2.1. Lấy dependency graph, không chỉ đọc `pom.xml`

Các lệnh **dùng tại dự án của người học**, không được chạy trong bài STEP 4 này:

~~~bash
# Maven, chạy trong project thật
mvn dependency:tree -Dincludes=org.springframework.ai,io.modelcontextprotocol.sdk
mvn help:effective-pom

# Gradle, chạy trong project thật
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
~~~

Trong PowerShell hoặc Windows, dùng `gradlew.bat` nếu phù hợp. Khi một thư viện có version do BOM quản lý, phải đọc **resolved version** từ build output. Không tùy tiện ép MCP SDK mới hơn nếu Spring AI chưa tuyên bố tương thích.

### 2.2. Lập ma trận thay đổi

| Kiểm kê | Baseline | Target | Bằng chứng |
| --- | --- | --- | --- |
| Spring Boot | 3.x | Phiên bản đã chọn | Release notes + build |
| Spring AI BOM | 1.1.x | 2.x | Official upgrade notes |
| MCP Java SDK | 1.x | 2.x | Resolved dependency tree |
| Annotation package | `org.springaicommunity...` | `org.springframework.ai.mcp.annotation...` | Compile + scanner test |
| Transport classes | Package SDK cũ | Package Spring AI mới | Compile + integration |
| MCP protocol | Legacy | Giữ legacy hoặc `MODERN` | Actual wire test |
| Server capability | Tools/resources/prompts | Giữ hợp đồng mong đợi | `tools/list`, `resources/list`, `prompts/list` |
| Security | Filter/ACL hiện có | Chính sách tương đương hoặc chặt hơn | Authz tests |
| Observability | Logs/traces/metrics | Không giảm coverage | Dashboard/smoke test |

Không đóng dấu `READY` khi cột evidence còn trống.

## 3. BOM và dependency compatibility

Spring AI BOM thường giúp quản lý versions của các module Spring AI và dependency liên quan. Với Maven, dùng một nguồn khai version trong `dependencyManagement`:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-bom</artifactId>
      <version>${spring-ai.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
  </dependency>
</dependencies>
~~~

`${spring-ai.version}` là **property do dự án tự chọn**; không thay bằng một version đoán. Khi dùng Gradle:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.ai:spring-ai-bom:${springAiVersion}")
    implementation "org.springframework.ai:spring-ai-starter-mcp-client"
}
~~~

Gradle snippet chỉ mô tả cách quản lý phiên bản; cách khai property `springAiVersion` tùy build. Với các dự án dùng version catalogs hoặc Spring dependency-management plugin, theo cơ chế dự án để tránh khai trùng.

### 3.1. Một lỗi hay gặp: dependency được resolve thành nhiều version không tương thích

Ví dụ: Spring AI BOM đã chọn MCP SDK version A, nhưng một plugin/transport thêm SDK version B. Kết quả có thể là:

~~~text
NoSuchMethodError: ...CallToolResult.builder(...)
ClassNotFoundException: ...McpClientCustomizer
NoClassDefFoundError: ...McpSchema$...
```

Đây chỉ là các **dạng lỗi minh họa**, không khẳng định mọi mismatch đều cho đúng message đó.

Cách chẩn đoán:

1. Xem dependency tree của **runtime**.
2. Tìm duplicates/overrides của `io.modelcontextprotocol.sdk`.
3. Kiểm dependencies được Spring AI BOM quản lý.
4. Kiểm class/package nào thực sự nằm trong JAR target.
5. Đối chiếu compatibility statement của release.
6. Sửa nguyên nhân version skew, không vá bằng cách thêm hàng loạt JAR cũ.

### 3.2. Không trộn Spring Boot và Spring AI theo cảm tính

Spring AI 2.1.x có thể có các yêu cầu Java/Spring Boot khác các dòng 1.x. Một ứng dụng vẫn đang ở Boot 3 không nên chỉ nâng Spring AI major khi chưa kiểm **support matrix** của release. Nếu bắt buộc nâng Boot major, test cả web server, Micrometer/Security và transport, không chỉ MCP tool code.

## 4. Package migration: MCP annotations chuyển vào Spring AI

Một thay đổi rõ trong Spring AI 2.0: thư viện annotation trước đó từ `org.springaicommunity:mcp-annotations` được tích hợp vào module Spring AI.

| Vị trí cũ | Vị trí mới |
| --- | --- |
| `org.springaicommunity.mcp.annotation.*` | `org.springframework.ai.mcp.annotation.*` |
| `org.springaicommunity.mcp.method.*` | `org.springframework.ai.mcp.annotation.method.*` |
| `org.springaicommunity.mcp.provider.*` | `org.springframework.ai.mcp.annotation.provider.*` |

Ví dụ cập nhật imports:

~~~java
// BEFORE: dòng cũ có MCP annotations từ Spring AI Community
import org.springaicommunity.mcp.annotation.McpTool;
import org.springaicommunity.mcp.annotation.McpPrompt;
import org.springaicommunity.mcp.annotation.McpResource;

// AFTER: Spring AI 2.x
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpPrompt;
import org.springframework.ai.mcp.annotation.McpResource;
~~~

Nếu project khai trực tiếp:

~~~xml
<dependency>
  <groupId>org.springaicommunity</groupId>
  <artifactId>mcp-annotations</artifactId>
</dependency>
~~~

thì phải xem xét bỏ khi chuyển sang module `org.springframework.ai:spring-ai-mcp-annotations`, hoặc để MCP Boot starters kéo module mới vào. **Không giữ hai nhóm annotation song song** để “hết lỗi compile”: scanner/registration có thể nhận sai annotation class, và build sẽ khó kiểm soát.

### 4.1. Những lớp cần tìm khi refactor

- `@McpTool`, `@McpToolParam`.
- `@McpResource`, `@McpPrompt`, `@McpComplete`.
- `@McpSampling`, `@McpElicitation`, `@McpLogging`, `@McpProgress`.
- Providers như `SyncMcpToolProvider` và `AsyncMcpPromptProvider`.
- Các special parameters: request context, `McpMeta`, progress token, exchange/transport context.
- Bean registration và any reflection-based/class-name strings trong code.

Đổi imports cần được xem như một **source migration** có kiểm thử, không chỉ replace chuỗi vì tên package mới có thể tương tự nhưng method signature đã thay.

### 4.2. `@McpTool` đúng import vẫn có thể không được đăng ký

Một tool:

~~~java
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderReadTools {

    @McpTool(
        name = "get_order_status",
        description = "Đọc trạng thái đơn theo quyền caller")
    public String getOrderStatus(
        @McpToolParam(
            description = "ID đơn hàng",
            required = true)
        String orderId) {

        // Application-defined domain service sẽ kiểm caller/tenant;
        // return cố định chỉ để minh họa cách khai báo.
        return "STATUS_REQUIRES_DOMAIN_SERVICE";
    }
}
~~~

**Đây là skeleton về annotation, không phải implementation xử lý dữ liệu thật.** Hợp đồng security phải nằm ở service/adapter có verified caller, không tin `orderId` do model tự khai đủ quyền.

Các nguyên nhân scanner không thấy tool sau nâng cấp:

1. Bean không nằm trong component scan.
2. Import annotation cũ còn tồn tại.
3. Scanner bị tắt hoặc không được auto-configure.
4. Server loại `SYNC`/`ASYNC` không phù hợp signature.
5. Bean được đăng ký bằng đường khác và bị duplicate/conflict.
6. Capability `tool` bị vô hiệu hoặc converter/filter bỏ qua.
7. Ứng dụng tự override auto-configuration và làm mất provider.

**Phải gọi MCP `tools/list` trên server thật** để chứng minh tool tồn tại, không chỉ unit-test method Java.

## 5. Các transport module Spring MVC/WebFlux đổi group và package

Spring AI 2.0 chuyển một số transport Spring-specific ra khỏi MCP Java SDK vào Spring AI.

### 5.1. Maven group ID

| Module | Trước (một số dòng cũ) | Sau khi chuyển sang Spring AI 2.x |
| --- | --- | --- |
| `mcp-spring-webflux` | `io.modelcontextprotocol.sdk:mcp-spring-webflux` | `org.springframework.ai:mcp-spring-webflux` |
| `mcp-spring-webmvc` | `io.modelcontextprotocol.sdk:mcp-spring-webmvc` | `org.springframework.ai:mcp-spring-webmvc` |

Đây là thay đổi ở **modules transport Spring-specific**. Không nhầm với việc tất cả MCP Java SDK artifacts chuyển group sang Spring AI; nhiều class SDK cơ sở vẫn thuộc `io.modelcontextprotocol`.

### 5.2. Các class import minh họa

| Class | Package cũ | Package mới |
| --- | --- | --- |
| `WebFluxSseServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webflux.transport` |
| `WebFluxStreamableServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webflux.transport` |
| `WebMvcSseServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webmvc.transport` |
| `WebMvcStreamableServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webmvc.transport` |
| `WebFluxSseClientTransport` | `io.modelcontextprotocol.client.transport` | `org.springframework.ai.mcp.client.webflux.transport` |
| `WebClientStreamableHttpTransport` | `io.modelcontextprotocol.client.transport` | `org.springframework.ai.mcp.client.webflux.transport` |

Bảng này áp cho migration dòng được ghi trong Spring AI upgrade notes; không hứa package không đổi ở mọi minor tương lai. Khi dùng starter auto-configuration hoàn toàn và không import transport class trực tiếp, thường ít phải sửa Java source hơn.

### 5.3. Dạng lỗi do import cũ

~~~text
package io.modelcontextprotocol.server.transport does not exist
cannot find symbol WebFluxStreamableServerTransportProvider
```

Sau khi sửa import, vẫn phải thử:

- Endpoint path đúng.
- Servlet/WebFlux runtime đúng.
- SSE/Streamable HTTP headers và timeouts.
- Request cancellation, buffering, reverse proxy.
- Authentication filter và HTTP origin validation.
- Streaming không bị chuyển sang blocking ngoài dự kiến.

**Sửa import chỉ là bước đầu**, không phải xác minh transport behavior.

## 6. Rà soát Spring AI MCP starters

Tài liệu Spring AI 2.x liệt kê các starters chính:

| Vai trò | Starter | Ghi chú |
| --- | --- | --- |
| MCP Client tiêu chuẩn | `spring-ai-starter-mcp-client` | STDIO, HTTP/SSE, Streamable HTTP; JDK HttpClient cho legacy network |
| MCP Client WebFlux | `spring-ai-starter-mcp-client-webflux` | WebFlux-based network transport cho legacy |
| MCP Server STDIO | `spring-ai-starter-mcp-server` | Bật `spring.ai.mcp.server.stdio=true` |
| MCP Server WebMVC | `spring-ai-starter-mcp-server-webmvc` | SSE/STREAMABLE/STATELESS/MODERN theo version |
| MCP Server WebFlux | `spring-ai-starter-mcp-server-webflux` | Reactive HTTP transport |

Đối với MCP 2026-07-28 modern, **tài liệu Spring AI 2.1** cho biết modern client dùng JDK `HttpClient` transport ở **cả hai** client starters. Không suy rằng chọn `-webflux` mặc định làm modern connection dùng cùng implementation WebFlux như legacy.

### 6.1. Starter names trong các bản cũ

Dòng Spring AI milestones đời trước đã có lần chuẩn hóa tên starter theo quy tắc:

~~~text
spring-ai-mcp-{type}-spring-boot-starter
    ->
spring-ai-starter-mcp-{type}
~~~

**Không áp công thức rename này vào mọi version.** Kiểm thực tế POM/Gradle baseline, vì các dòng GA 1.x có thể đã dùng tên mới. Cũng không thêm cả old và new starter để chờ một cái hoạt động.

### 6.2. WebMVC và WebFlux không được chọn tùy tiện

Nếu dự án có cả `spring-boot-starter-web` và `spring-boot-starter-webflux`, Spring Boot có thể ưu tiên servlet runtime theo classpath/config. Một server viết theo WebFlux nhưng chạy dưới ứng dụng servlet có thể không expose endpoint như mong đợi.

Kiểm:

- Runtime application type được tạo.
- Transport bean của MVC/WebFlux.
- Endpoint thực tế do starter cung cấp.
- Threading/streaming behavior và proxy.
- Không có duplicate auto-configuration làm hai MCP endpoints trùng path.

Đừng chọn `spring-ai-starter-mcp-server-webflux` chỉ vì tool trả `Mono`, khi toàn bộ app đang chạy MVC và chưa có thiết kế reactive phù hợp.

## 7. Tách server type, protocol và transport

Có ba trục khác nhau:

1. **Server type**: `SYNC` hay `ASYNC` để chọn programming model.
2. **Transport**: STDIO, WebMVC/HTTP, WebFlux/HTTP.
3. **Protocol**: legacy `SSE`, `STREAMABLE`, `STATELESS` hoặc 2026-07-28 `MODERN`.

### 7.1. Ví dụ server STDIO legacy

~~~yaml
spring:
  ai:
    mcp:
      server:
        stdio: true
        type: SYNC
~~~

Đi kèm `spring-ai-starter-mcp-server` theo Spring AI 2.x. Với STDIO cần **stdout chỉ chứa thông điệp MCP**, logs ra stderr, process lifecycle và child credentials được giới hạn. Không mở HTTP endpoint chỉ để tiện kiểm tra nếu không cần.

### 7.2. Server WebMVC Streamable HTTP

~~~yaml
spring:
  ai:
    mcp:
      server:
        type: SYNC
        protocol: STREAMABLE
        annotation-scanner:
          enabled: true
~~~

Dùng `spring-ai-starter-mcp-server-webmvc`. Kiểm HTTP endpoint và reverse proxy thực tế; không dựa vào một URL cố định từ tutorial cũ.

### 7.3. Server WebFlux Streamable HTTP

~~~yaml
spring:
  ai:
    mcp:
      server:
        type: ASYNC
        protocol: STREAMABLE
        annotation-scanner:
          enabled: true
~~~

Dùng `spring-ai-starter-mcp-server-webflux` và **kiểm signature asynchronous của annotated methods** theo bản SDK. Các dòng legacy có thể bỏ qua methods không tương thích với server type mà chỉ ghi warning.

### 7.4. Server hiện đại MCP 2026-07-28

~~~yaml
spring:
  ai:
    mcp:
      server:
        protocol: MODERN
        type: SYNC
        modern:
          mcp-endpoint: /mcp
~~~

Đây là cấu hình ví dụ cho WebMVC/WebFlux modern trên Spring AI 2.1, không phải thay thế cho `STREAMABLE` legacy. Bản modern cần **MCP Java SDK dòng 2.2.0 hoặc mới hơn** theo tài liệu Spring AI 2.1; không chỉ sửa property và giữ SDK quá cũ.

### 7.5. `SYNC`/`ASYNC` cũng cần regression tests

Một khác biệt dễ gây nhầm là:

- Một số server annotation scanners legacy chỉ đăng ký methods khớp kiểu sync/async.
- Tài liệu server modern mô tả async server có thể xử lý một số blocking methods thông qua scheduling phù hợp, trong khi sync server vẫn bỏ qua method trả `Mono`/`Publisher` không tương thích.
- `Flux` nhiều phần tử không mặc nhiên là một MCP request trả vô số kết quả; request thường có **một result**. Với modern async, method khai trả `Flux` có thể bị từ chối đăng ký.

Do đó **xem tài liệu theo protocol và version**, rồi kiểm `tools/list`/`resources/list` sau khởi động; đừng kết luận cùng quy tắc registration cho mọi bản.

## 8. Client: STDIO, SSE và Streamable HTTP

Một MCP Client có thể kết nối nhiều server, mỗi kết nối có cấu hình khác nhau. Với Spring AI client starter:

~~~yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        request-timeout: 20s
        stdio:
          connections:
            local-kb:
              command: java
              args:
                - -jar
                - /app/kb-mcp-server.jar
        streamable-http:
          connections:
            orders:
              url: https://mcp-orders.example.test
              endpoint: /mcp
~~~

Đây là **mẫu hợp đồng deployment**. Đường dẫn và hostname chỉ minh họa; trong hệ thống thật không commit secrets vào YAML, xác minh khả năng đọc JAR và sandbox của child process.

### 8.1. SSE legacy không phải Streamable HTTP

Với legacy SSE, một cấu hình client có thể dùng:

~~~yaml
spring:
  ai:
    mcp:
      client:
        sse:
          connections:
            old-orders:
              url: https://legacy-mcp.example.test
              sse-endpoint: /sse
~~~

Với Streamable HTTP:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://mcp-orders.example.test
              endpoint: /mcp
~~~

`/sse` và `/mcp` không chỉ là hai cách gọi cùng endpoint. SSE legacy có đường stream/event và message endpoint riêng; Streamable HTTP dùng endpoint request/response khác, có thể sử dụng HTTP GET/SSE theo giao thức và implementation. Reverse proxy cần cấu hình buffering/timeouts tương ứng.

Trong Spring AI 2.1, server SSE được đánh dấu **deprecated** trong docs và khuyến nghị dùng Streamable HTTP; không có nghĩa mọi client legacy có thể lập tức nói được Streamable HTTP.

### 8.2. Chuyển client transport không có nghĩa đổi tool contract

Dù tên tool không đổi, cần test:

- Handshake/protocol version negotiation.
- `tools/list` hoặc discovery thực tế.
- `tools/call` với JSON Schema đúng.
- Resource URI và prompt messages.
- Error mapping, cancellation, progress và reconnect.
- Authentication và Origin/CORS protections.
- Streaming trong reverse proxy/load balancer.
- Request timeout, retry idempotency và quota.

Đổi transport mà quên proxy buffering có thể khiến request hoàn tất ở backend nhưng client timeout, sau đó **retry tool ghi** ngoài ý muốn.

## 9. MCP 2026-07-28 MODERN là thay đổi giao thức lớn

Spring AI 2.1 có hỗ trợ MCP 2026-07-28 modern. Đây **không chỉ** là đặt `protocol: MODERN` trên server.

| Khía cạnh | Legacy Streamable/STATELESS | MODERN 2026-07-28 |
| --- | --- | --- |
| Khởi tạo | Thường có `initialize`/capabilities handshake | **Không `initialize`**; dùng `server/discover` |
| Trạng thái | Stateful hoặc stateless tùy transport | Stateless theo giao thức |
| HTTP | Streamable HTTP có POST và GET/SSE tùy chức năng | Request POST; có short-lived event stream khi cần |
| Thông tin phiên bản/capabilities | Tùy legacy lifecycle | Mỗi request có `_meta` tương ứng |
| Server notifications | Theo session/transport hỗ trợ | Theo `subscriptions/listen` |
| Elicitation/sampling/roots | Có thể là in-call server→client requests trong một số bản | Multi round-trip với `input_required` |
| Logging | Notifications/log level theo legacy | Deprecation, theo request stream/opt-in |
| Ping | Có thể được hỗ trợ | Không còn ping theo modern model |
| Java types | Legacy `io.modelcontextprotocol.client.*` | Modern `io.modelcontextprotocol.modern.client.*` |

Các đặc điểm cần được xác minh theo SDK/transport thực. **Không áp request/response fixtures của bản 2025 vào modern rồi kết luận server lỗi.**

### 9.1. Client hiện đại theo từng connection

Ví dụ Spring AI 2.1:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.test
              protocol: MODERN
              client-scope: PER_REQUEST
            knowledge:
              url: https://kb.example.test
              protocol: LEGACY
~~~

Tài liệu Spring AI cho biết legacy và modern connections có thể cùng tồn tại trong ứng dụng, nhưng **client objects/transport/metadata khác nhau**. Kiểm nếu provider tổng hợp tools thì tên trùng phải được giải quyết bằng prefix/filter chính sách.

### 9.2. `client-scope` là ranh giới bảo mật

Trong modern client có các chế độ:

| Scope | Dùng khi nào | Nguy cơ |
| --- | --- | --- |
| `PER_REQUEST` | Mỗi request có identity riêng | Chi phí tạo/resolve client và context |
| `SHARED` | Một danh tính service, kết quả không phụ thuộc user | Rò auth/tenant nếu dùng cho multi-user |
| `CUSTOM` | Chính sách chọn client theo request/tenant | Phải tự bảo vệ identity và lifecycle |

Không chuyển từ `PER_REQUEST` sang `SHARED` chỉ để giảm latency nếu tools chứa dữ liệu theo người dùng. Ngay cả khi tool list có thể cache, credential và ACL ở từng invocation vẫn phải đúng.

### 9.3. `request-timeout` khác `modern.call-timeout`

Modern có thể trải qua nhiều exchanges và chờ input. Tài liệu Spring AI phân biệt:

- `spring.ai.mcp.client.request-timeout`: thời gian của **một exchange**.
- `spring.ai.mcp.client.modern.call-timeout`: thời gian của **toàn bộ call** trong modern, kể cả nhiều vòng input.

Không chọn timeout mới chỉ bằng cách copy một giá trị từ client legacy; đánh giá SLA của `ChatClient`, per-exchange, multi-round-trip và backend deadline.

### 9.4. Input-required và idempotency

Ở modern, server có thể yêu cầu thêm dữ liệu qua `InputRequiredResult`. Client gửi lại operation với `inputResponses` và một `requestState` được server bảo vệ.

Nếu operation có side effect:

- Không thực hiện phần ghi trước khi đủ approval/capabilities.
- Xác minh `requestState` không bị giả mạo và có TTL.
- Nếu triển khai nhiều replicas, cấu hình `request-state-secret` nhất quán theo hướng dẫn.
- Có business operation ID/idempotency để chống ghi trùng.
- Test người dùng decline/cancel, timeout, sessionless load balancing.

### 9.5. Điểm cắt chuyển giao thức cần kiểm

Đừng đổi cả client và server 100% trong một đợt nếu còn external consumers:

1. Kiểm capability matrix của từng external client/SDK.
2. Nếu server cần phục vụ cả legacy và modern, triển khai endpoints/versions phù hợp thay vì tự giả định one endpoint hỗ trợ cả hai.
3. Canary một nhóm callers modern trước.
4. Kiểm discovery, tool schemas, resources/prompts và auth scope.
5. Giữ đường legacy đủ lâu cho rollback nếu chính sách cho phép.
6. Chỉ đóng legacy khi mọi consumers đã được xác nhận.

## 10. Annotation scanner và đăng ký tool/resource/prompt

Spring AI 2.x starter có hỗ trợ annotation scanner:

~~~yaml
spring:
  ai:
    mcp:
      server:
        annotation-scanner:
          enabled: true
      client:
        annotation-scanner:
          enabled: true
~~~

Hai thuộc tính client/server áp cho **vai trò khác nhau**. Không nhầm việc bật client scanner với việc server đăng ký `@McpTool`.

### 10.1. Các annotations chính

| Annotation | Chức năng | Hợp đồng cần test |
| --- | --- | --- |
| `@McpTool` | Công bố tool/JSON schema | `tools/list`, `tools/call`, `inputSchema` |
| `@McpToolParam` | Mô tả/required params | Types, required, descriptions |
| `@McpResource` | Resource có URI/template | `resources/list`, `resources/templates/list`, `resources/read` |
| `@McpPrompt` | Prompt template | `prompts/list`, `prompts/get` |
| `@McpComplete` | Completion cho prompt/resource | Capability và completion request |
| `@McpLogging` | Client nhận log khi hỗ trợ | Subscription/notification contract |
| `@McpSampling` | Client sampling khi hỗ trợ | Authorization + capability gating |
| `@McpElicitation` | Thu thập thông tin khi hỗ trợ | User consent/cancel và SDK capabilities |

Không nên giả định annotation names giống nhau đồng nghĩa tất cả lifecycle và method signatures giống nhau. Đặc biệt modern có thay đổi in-call sampling/elicitation/roots.

### 10.2. Đổi request context API phải được kiểm theo phiên bản

Một codebase cũ có thể nhận `McpSyncServerExchange`, `McpTransportContext` hoặc `McpMeta`. Dòng annotation mới cung cấp `McpSyncRequestContext`/`McpAsyncRequestContext` để truy cập request context thống nhất theo tài liệu phù hợp.

Tuy nhiên, modern có `McpModernRequestContext` và những đặc điểm multi-round-trip khác. **Không chỉ thay tên class** nếu method trước đó gửi ping/sampling/elicitation ngay trong một handler.

Checklist:

- Signature sync/async chính xác với server type.
- Special params không vô tình trở thành tool JSON arguments.
- Metadata/identity được đọc từ nguồn đáng tin.
- Không có code giả định mọi context đều có session/exchange.
- Progress/logging chỉ thực hiện khi protocol/client capabilities hỗ trợ.
- Kết quả reactive có đúng **một result** theo contract.

### 10.3. Snapshot structural, không chỉ snapshot raw JSON

Một test nên so semantic fields:

~~~text
tool name
description/title nếu client dùng
inputSchema.type / properties / required / additionalProperties
outputSchema nếu có
annotations readOnly/idempotent hints
requiredCapabilities nếu dùng
resource.uriTemplate / mimeType
prompt name / required args
```

Không phụ thuộc thứ tự JSON properties. Nếu title/description chỉ là text hiển thị, có thể cho thay đổi có chủ đích; nhưng đổi tên tool hoặc bỏ required param là breaking contract cần review.

## 11. MCP SDK 2.x có thay đổi validation và JSON Schema

Theo Spring AI 2.0 upgrade notes, MCP Java SDK nâng từ `1.1.x` lên `2.0.0`, với các thay đổi quan trọng:

1. Server-side tool argument validation theo JSON Schema được bật theo mặc định.
2. Khi validation thất bại, SDK có thể trả `CallToolResult` với `isError=true` thay vì gọi handler.
3. `McpSchema.Tool.inputSchema()` và `outputSchema()` chuyển từ một `JsonSchema` record sang `Map<String,Object>`.
4. Một số builder constructors và HTTP transport customizers đổi API.
5. Một số sealed schema interfaces không còn sealed.

### 11.1. Kiểm schema thật sau nâng cấp

Trước (dòng API cũ):

~~~java
McpSchema.JsonSchema input = tool.inputSchema();
~~~

Sau (MCP SDK 2.x):

~~~java
Map<String, Object> input = tool.inputSchema();
~~~

Cả hai là **snippet phụ thuộc SDK version**, không sử dụng đồng thời trong một source tree. Nếu project thao tác trực tiếp với schema, kiểm generics, type conversion, JSON serialization và `$ref` extensions.

### 11.2. Validation mới có thể làm lộ input không chuẩn

Ví dụ:

~~~json
{
  "name": "quote_shipping",
  "arguments": {
    "postalCode": "01234",
    "weightGrams": "1000"
  }
}
~~~

Nếu `weightGrams` được công bố là JSON integer, giá trị `"1000"` là string và sẽ bị từ chối theo strict schema. Trước đây app có thể đã chấp nhận nhờ coercion.

Cách xử lý đúng:

1. Xác nhận `tools/list.inputSchema` hiện tại.
2. Sửa client arguments cho đúng schema.
3. Sửa schema nếu server đã khai sai hợp đồng.
4. Kiểm handler **không gây side effect** khi input sai.
5. Kiểm `isError=true` được `ChatClient`/tool wrapper xử lý đúng.
6. Không tắt validation chỉ để “đỡ lỗi” mà không có risk review.

Tài liệu SDK có builder option `validateToolInputs(false)` ở một số bản; đây là **ngoại lệ cần đánh giá**, không phải đường nâng cấp mặc định nên sử dụng.

### 11.3. Phân biệt lỗi protocol và lỗi thực thi tool

| Tầng | Ví dụ | Phản ứng |
| --- | --- | --- |
| HTTP | 401/403 do Security Filter | Xử lý auth, không retry mù |
| JSON-RPC method | Method không hỗ trợ | Đúng protocol error, không gọi handler |
| MCP tool | `CallToolResult.isError=true` | Không coi là thành công chỉ vì HTTP 200 |
| Validation | Sai kiểu, thiếu required | Reject trước side effect |
| Domain | Không đủ quyền/không tìm thấy order | Giữ thông điệp an toàn |
| Transport | Timeout/reset sau request | Outcome có thể chưa rõ |
| Model | Model gọi tên tool cũ | Làm mới discovery hoặc sửa prompt/policy |

Khi SDK đổi cách mapping validation lỗi, **không hardcode mọi lỗi thành HTTP 400 hoặc JSON-RPC -32602**. Test chính xác bằng server/version đã khóa và kiểm không có business effect.

## 12. API customizer và header bảo mật cũng đổi

Một thay đổi được ghi trong upgrade notes: `McpSyncClientCustomizer` và `McpAsyncClientCustomizer` được thay bằng generic `McpClientCustomizer<B>`.

Mẫu khai báo theo tài liệu dòng tương ứng:

~~~java
// Legacy style:
McpSyncClientCustomizer oldCustomizer;

// Spring AI 2.x style:
McpClientCustomizer<McpClient.SyncSpec> newCustomizer;
~~~

Đây là **minh họa type migration**, không phải một Java source file có thể biên dịch độc lập. Khi ứng dụng dùng async hoặc transport builder, generic type khác.

### 12.1. Đổi API HTTP customization

Ở một số MCP Java SDK 2.x builders:

~~~java
// Before:
HttpClientSseClientTransport.builder(baseUrl)
    .customizeRequest(request -> request.header(
        "X-Client-Version", "old"))
    .build();

// After:
HttpClientSseClientTransport.builder(baseUrl)
    .httpRequestCustomizer(request -> request.header(
        "X-Client-Version", "new"))
    .build();
~~~

**Không chèn bearer token cố định vào ví dụ production.** Trong ứng dụng đa user, token cần được lấy từ verified caller đúng tại thời điểm request, scope đúng MCP Server audience, có refresh hợp lệ và không bị cache/shared cho người khác.

### 12.2. Một lỗi migration nguy hiểm: bean customizer không còn được gọi

Upgrade notes lưu ý một số bean `McpSyncHttpClientRequestCustomizer`/`McpAsyncHttpClientRequestCustomizer` không còn được auto-configuration transport áp dụng. Project có thể compile nhưng request **không còn header authentication**.

Phải kiểm:

- Header Authorization thực sự xuất hiện ở request cần thiết.
- Token thuộc đúng caller/service identity.
- Không gửi token của tenant A sang server B.
- Origin/CORS/TLS và proxy path đúng.
- Callback đăng ký bean đúng generic type và transport.
- Không gắn secret vào logs/traces.
- Token refresh và request timeout hoạt động.

Đừng chỉ assert bean có trong Spring context. Dùng fake HTTP MCP Server ghi **sự hiện diện và tính đúng đắn của header qua test credential giả**, không log token thật.

### 12.3. HTTP header normalization

Upgrade notes cho WebMVC MCP transport đề cập việc header names gửi tới custom `ServerTransportSecurityValidator` được chuẩn hóa lowercase trong một số bản.

Nếu code cũ:

~~~java
headers.get("Authorization")
~~~

có thể không tìm thấy khi map dùng `authorization`. HTTP header names vốn case-insensitive; custom validator nên truy vấn case-insensitive/theo SDK contract, không lệ thuộc case từ phía transport. **Đây là regression test về bảo mật**, không chỉ việc sửa test string.

## 13. ChatClient integration và thay đổi tool discovery

Một Spring AI app có thể cung cấp discovered MCP tools cho model:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient createChatClient(
        ChatModel model,
        ToolCallbackProvider mcpToolProvider) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpToolProvider)
            .build();
}
~~~

API ví dụ cần được đối chiếu dependency thực tế. Quan trọng hơn là ý nghĩa hợp đồng sau upgrade:

- `ToolCallbackProvider` có thấy đủ MCP tools đúng caller không?
- Tool name/prefix có thay đổi, làm model gọi sai tool?
- Khi hai MCP servers cùng công bố `search`, có được lọc/prefix an toàn?
- `toolcallback.enabled` có vô tình bị đổi?
- `McpToolFilter` có bỏ mất tools hay expose thêm tools?
- Khi server đổi catalog, client refresh tools đúng không?
- Result/structuredContent/error có được model hiểu đúng?
- Các tool ghi dữ liệu có còn guard/approval/idempotency không?

Một thay đổi tool prefix không làm server mất tool, nhưng **có thể phá tool name mà model và client đang gọi**.

### 13.1. Kiểm nhiều client connections

Spring AI MCP client starter có thể tạo một MCP Client cho từng connection và tổng hợp tools. Với modern có nhiều `client-scope` modes; không tự dùng SHARED cho mọi connections nếu tokens và resources theo user.

Cần kiểm ACL ở **server-side**, không chỉ lọc danh sách tools ở client. Tool không xuất hiện trong list của user B không đủ để ngăn user B gửi `tools/call` trực tiếp.

## 14. Security khi nâng transport/server

Tài liệu Spring AI Server Boot Starter nêu rõ HTTP-based MCP endpoints **không tự được authentication/authorization chỉ nhờ starter**. Phải thêm Spring Security hoặc một security boundary tương đương.

### 14.1. Các điểm bắt buộc

1. Xác thực credential và audience cho HTTP MCP Server.
2. Phân quyền từng tool, resource và prompt theo principal/tenant.
3. Kiểm scope/ACL tại mỗi invocation, không dựa vào metadata do model tự khai.
4. Kiểm Origin/DNS rebinding/CORS và giới hạn inbound requests.
5. Chỉ forward headers đã được phép tại reverse proxy.
6. Bảo vệ tokens qua TLS; không chứa trong query string, prompt hay log.
7. Giới hạn JSON body, timeouts, concurrency và rate limits.
8. Không bật public endpoint khi rollout chỉ nhằm thử nhanh.
9. Với STDIO, giữ child process permissions, working directory và stdout sạch.
10. Với modern, test `client-scope` đúng identity và caching private data.

### 14.2. Transport switch có thể tạo lại bề mặt tấn công

STDIO không lộ HTTP listener; khi chuyển sang WebMVC/WebFlux HTTP, bề mặt tấn công thay đổi đáng kể. Một MCP Server chỉ cho localhost cũng có rủi ro từ ứng dụng web mở trong browser, tùy Origin/DNS rebinding policy.

Không chỉ kiểm “curl endpoint trả 200”. Cần test **unauthenticated request bị chặn** và **cross-tenant request không đọc được dữ liệu**.

## 15. Reverse proxy, session và streaming khi nâng

Với các transport legacy, reverse proxy/load balancer có thể ảnh hưởng:

- SSE response buffering.
- Idle timeout và keepalive.
- HTTP POST/GET route rewriting.
- `Mcp-Session-Id` và tính nhất quán session routing.
- TLS termination và Forwarded headers.
- Authentication khi stream reconnect.
- Backpressure và giới hạn connections.
- Restart/drain khi rolling upgrade.

Modern 2026 có thiết kế stateless nhưng **không loại bỏ** tất cả điều kiện hạ tầng: các multi-round-trip `requestState` cần secret/TTL đúng, `subscriptions/listen` có thể có stream lâu, và mỗi request vẫn cần auth.

### 15.1. Không coi reconnect là replay tool

Một SSE/HTTP connection bị ngắt không đồng nghĩa server chưa thực thi tool. Nếu trước đó gọi `refund_payment`, server có thể đã commit trước khi client timeout. Không tự retry tool ghi khi chuyển transport; cần backend idempotency key và reconciliation.

### 15.2. Nâng đồng thời nhiều replicas

Khi rolling upgrade:

1. Một số MCP Server cũ, một số mới cùng nhận request.
2. Client có thể giữ legacy session hoặc modern `requestState`.
3. Load balancer có thể chuyển retry sang replica khác.
4. Cache/discovery có thể giữ tool schemas cũ.
5. Auth policy có thể chưa đồng nhất.

Phải kiểm backward compatibility của **old client → new server**, **new client → old server** và **mixed server pool**. Nếu không tương thích, dùng blue-green endpoint routing và tránh đưa hai protocol versions vào cùng pool.

## 16. Lập kế hoạch nâng cấp theo từng bước

Một runbook ít rủi ro:

~~~mermaid
flowchart TD
  A["Inventory + dependency graph"] --> B["Chọn target BOM/SDK/protocol"]
  B --> C["Lập migration diff / compatibility matrix"]
  C --> D["Sửa dependencies/packages/customizers"]
  D --> E["Compile + unit tests"]
  E --> F["MCP contract tests qua real transport"]
  F --> G["Security/failure tests"]
  G --> H["Canary deployment"]
  H --> I{"SLO và contract PASS?"}
  I -- "Có" --> J["Mở rộng rollout theo giai đoạn"]
  I -- "Không" --> K["Rollback/mitigate theo playbook"]
  J --> L["Theo dõi sau release + dọn legacy"]
~~~

### Giai đoạn A — Baseline (trước thay đổi)

- Lưu inventory và dependency tree.
- Chụp schema/catalog **semantic snapshots** cho tools/resources/prompts.
- Ghi đường đi HTTP/STDIO, endpoint và server type.
- Chạy smoke tests trên bản cũ để có baseline.
- Ghi P50/P95 latency, tool error rate, timeout/reconnect, resource access errors.
- Kiểm có bản deploy/image cũ và credential config rollback được.
- Xác định các data migrations có khả năng không đảo ngược.

### Giai đoạn B — Nâng dependencies và source

- Cập nhật Spring AI BOM theo support matrix.
- Xem MCP SDK được resolve, tránh override không tương thích.
- Thay imports annotation và Spring transport classes.
- Xóa direct dependency annotation/community đã được thay thế.
- Sửa customizer generic types/HTTP request hooks.
- Rà soát `Tool.inputSchema()` và builder signatures.
- Kiểm `SYNC`/`ASYNC` server method registration.
- Giữ nguyên protocol/transport trước khi tạo bước chuyển riêng.

### Giai đoạn C — Test contract và security

- Khởi động MCP Server thật trong test.
- Gọi `tools/list`, `resources/templates/list`, `prompts/list`.
- Gọi known-valid và known-invalid tool requests.
- Kiểm JSON schema, generated hints, ACL/tenant.
- Gửi request trực tiếp, không chỉ qua ChatClient.
- Chạy qua transport mục tiêu với real client.
- Kiểm auth headers, HTTP Origin, session, stream, timeout.
- Kiểm tool ghi không tạo action trùng sau lost response.

### Giai đoạn D — Canary/rollout

- Chọn nhóm callers nhỏ có dữ liệu test/ít rủi ro.
- Canh dashboard: error rate, missing tools, P95, auth denials, reconnect.
- Không mở mọi user hoặc payment tool ngay.
- So sánh result semantics giữa baseline và target.
- Chỉ mở rộng khi có bằng chứng ổn định và rollback vẫn khả thi.

### Giai đoạn E — Sau release

- Theo dõi các lỗi có độ trễ: cache, subscriptions, long-lived sessions.
- Xóa config/dependency legacy có chủ đích, không để duplicate classes.
- Cập nhật runbook, dependency inventory, security controls.
- Ghi thay đổi API và hạn mức tương thích cho lần nâng tiếp.

## 17. OpenRewrite giúp sửa code, không thay được contract test

Spring AI có những OpenRewrite recipes trong upgrade notes để di chuyển annotations/transports/customizers. Sử dụng chúng có thể giúp:

- Đổi nhóm Maven dependencies.
- Đổi Java import packages.
- Chuyển interfaces customizer.
- Chuẩn hóa những cú pháp đã được recipe hỗ trợ.

Nhưng **recipe có thể không sửa**:

- Custom HTTP auth hook phức tạp.
- Dynamic tool names/prefix logic.
- JSON Schema bị đổi semantic.
- Proxy route, CORS/Origin, timeouts.
- Authorization/tenant handling.
- Behavioral differences của modern protocol.
- Database idempotency/rollback.

Một quy trình an toàn khi dùng recipe:

1. Commit/backup và khóa branch migration.
2. Chọn **recipe phù hợp version đích**, không dùng URL branch `main` một cách mù quáng nếu đã thay đổi.
3. Chạy recipe trong môi trường phát triển/test, xem diff.
4. Review từng import/dependency change.
5. Compile và chạy unit/contract/security suites.
6. Đừng merge chỉ vì recipe báo success.

**Bài STEP 4 này không chạy OpenRewrite, Maven, Gradle hay chỉnh bất kỳ file dự án nào ngoài Markdown/YAML được giao.** Những lệnh trong tài liệu là thực hành cho dự án độc lập.

## 18. Golden contract fixtures và test theo từng layer

### 18.1. Một snapshot tool contract có thể lưu như sau

~~~json
{
  "name": "get_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"}
    },
    "required": ["orderId"]
  }
}
~~~

Đây là **fixture rút gọn của ứng dụng**, không phải toàn bộ MCP `tools/list` response. Khi so fixtures, nên:

- So tool name, schema type/properties/required và hints quan trọng.
- Không phụ thuộc thứ tự key JSON.
- Không cứng request IDs, timestamps hay opaque cursors.
- Chấp nhận description/title có chủ đích nếu không phải protocol contract.
- Xác nhận không tool mới nào được expose trái chính sách.
- Phân biệt field optional trong protocol với field bắt buộc do ứng dụng đã cam kết.

### 18.2. Kiểm lỗi SDK 2.x sau khi đổi schema

Mẫu request sai kiểu:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {"orderId": 108}
  }
}
~~~

Nếu `orderId` được công bố string, test phải kiểm rejection theo **SDK/protocol version**, không chỉ kiểm HTTP status. Theo Spring AI 2.0 notes, server-side validation mới có thể trả `CallToolResult.isError=true`; không đưa request xấu vào domain service.

### 18.3. Kiểm tool gọi từ ChatClient

Một integration test dùng **fake ChatModel**:

~~~text
ChatClient + fake model
  -> emits get_order_status(orderId="DH-108")
  -> ToolCallbackProvider resolves MCP tool
  -> MCP Client sends request through target transport
  -> MCP Server validates and authorizes
  -> domain fake returns known status
  -> ChatClient receives tool result and completes
~~~

Không dựa vào LLM thật để kiểm migration vì model có thể thay tool selection. Dùng model thật cho evaluation ở bước khác.

## 19. Contract test matrix khi nâng cấp

| ID | Tình huống | Bằng chứng phải có |
| --- | --- | --- |
| P1 | Spring AI BOM resolved đúng target | Dependency tree |
| P2 | Không có duplicate MCP SDK versions | Dependency conflict check |
| P3 | Annotation community dependency đã được xử lý | Compile + dependency tree |
| P4 | Imports annotation mới | Source compile |
| P5 | Spring WebMVC transport imports đúng | Compile + endpoint test |
| P6 | Spring WebFlux transport imports đúng | Compile + endpoint test |
| P7 | Client customizer generic API đúng | Bean + transport test |
| P8 | Auth header customizer còn hoạt động | Fake authenticated server |
| P9 | SecurityValidator không lệ thuộc header case | Header tests |
| P10 | Tool scanner enabled + đúng component scan | `tools/list` |
| P11 | `@McpToolParam(required=true)` còn required | `tools/list.inputSchema` |
| P12 | Optional/default/null semantics không đổi ngoài ý muốn | Bad arguments tests |
| P13 | SDK 2.x server-side validation | Handler not invoked on invalid input |
| P14 | `Tool.inputSchema()` Map conversion | Compile + schema assertions |
| P15 | Output/structuredContent/result không đổi contract | MCP client parse |
| P16 | `@McpResource` URI/template | `resources/templates/list` + `resources/read` |
| P17 | `@McpPrompt` args/messages | `prompts/list` + `prompts/get` |
| P18 | `@McpComplete` capability | Completion request test |
| P19 | Annotation sync method ở SYNC server | Handler đăng ký |
| P20 | Async method ở ASYNC server | Handler đăng ký/chạy |
| P21 | Method signature không tương thích | Bị cảnh báo/skip đúng, CI phát hiện |
| P22 | Client `toolcallback.enabled` | Callback provider có tools |
| P23 | Tool names/prefix không đổi ngoài dự kiến | ChatClient fake-model test |
| P24 | Multiple servers trùng tool name | Filter/prefix theo policy |
| P25 | STDIO stdout sạch | Protocol framing test |
| P26 | STDIO child restart/exit | Lifecycle and cleanup |
| P27 | SSE legacy endpoint | Handshake + stream |
| P28 | Streamable HTTP endpoint | POST/GET theo protocol |
| P29 | Proxy buffering disabled khi cần | Streaming/TTFB test |
| P30 | Legacy stateful session | Routing/session consistency |
| P31 | Modern `server/discover` | Discovery contract |
| P32 | Modern `_meta` per request | Version/capability fields |
| P33 | Modern `client-scope=PER_REQUEST` | Tenant isolation |
| P34 | Modern `client-scope=SHARED` chỉ khi hợp lệ | No cross-user leakage |
| P35 | Modern input-required/approval | Multi round-trip safety |
| P36 | Modern requestState qua nhiều replicas | Secret/TTL/load balancing |
| P37 | `subscriptions/listen` nếu dùng | Notification/caching behavior |
| P38 | HTTP endpoint không có auth | 401/403 hoặc blocked theo policy |
| P39 | Cross-tenant tool call | Denied + no data leakage |
| P40 | Cross-tenant resource read | Denied + cache isolated |
| P41 | Origin/CORS/DNS rebinding defense | Negative security tests |
| P42 | Client token refresh | Không dùng credential admin bất ngờ |
| P43 | Tool write timeout sau commit | Không duplicate action |
| P44 | HTTP 200 + `isError=true` | Được nhận là tool error |
| P45 | Model gọi unknown old tool | No silent fallback dangerous tool |
| P46 | MCP Server unavailable | Timeout/fallback đúng |
| P47 | SSE disconnect/reconnect | Không replay tool ghi |
| P48 | Retry budgets/circuit breaker | Không retry storm |
| P49 | Metrics/spans/logs sau upgrade | Không mất observability |
| P50 | Raw prompt/token không lộ logs | Sensitive canary test |
| P51 | Legacy client → new server | Explicit compatibility result |
| P52 | New client → legacy server | Explicit compatibility result |
| P53 | Mixed old/new server replicas | Không routing bất tương thích |
| P54 | Rollback image/config | Khả thi, có smoke tests |
| P55 | Non-reversible DB/schema migration | Có mitigation trước release |
| P56 | Canary error/latency SLO | Release gate đạt |

### 19.1. Bằng chứng mạnh hơn “server start thành công”

Một server có thể khởi động nhưng tool đã biến mất. Kiểm:

~~~text
Application context starts
AND resources/list + prompts/list + tools/list match expected contract
AND known-valid tools/calls work
AND invalid tools/calls fail safely
AND user/tenant authorization holds
AND ChatClient receives expected result
AND HTTP/STDIO transport works from real client
```

### 19.2. Test version matrix thay vì test một chiều

Ví dụ bảng kết quả:

| Client | Server | Protocol | Kỳ vọng |
| --- | --- | --- | --- |
| Legacy cũ | Legacy cũ | Legacy | Baseline PASS |
| Legacy cũ | Server mới | Legacy | PASS nếu server vẫn hỗ trợ version |
| Client mới | Legacy cũ | Legacy | PASS nếu negotiated transport tương thích |
| Client modern | Server modern | MODERN | PASS sau discovery và metadata test |
| Client legacy | Server modern-only | Khác contract | Có thể FAIL có kiểm soát, không tự fallback |
| Client modern | Server legacy-only | Khác contract | Không tự cho là compatible |

Không được ghi “PASS” chỉ vì đôi bên có chữ Streamable HTTP. **Giao thức modern và legacy khác message/lifecycle**, cần một test request thật.

## 20. Observability và tiêu chí release gate

Một dashboard nên có:

| Chỉ số | Vì sao quan trọng |
| --- | --- |
| `tools/list` count / missing tools | Phát hiện scanner/registration mất tool |
| `tools/call` success vs `isError` | Tách business và transport outcomes |
| HTTP 401/403 | Phát hiện auth header customizer bị mất |
| P95/P99 tool latency | Phát hiện WebFlux/HTTP/proxy regressions |
| Connect/initialize/discover failures | Phát hiện protocol mismatch |
| SSE disconnects / modern listen errors | Phát hiện streaming/reconnect problems |
| Resource/prompt read failures | Phát hiện URI/template/schema breaks |
| Retry attempts và ambiguous writes | Phát hiện side effect risk |
| Tenant authorization denials | Phát hiện quyền bị đổi |
| Heap/threads/connections | Phát hiện leaks/hanging child processes |

Tên metric cụ thể phụ thuộc Spring AI/SDK/Micrometer instrumentation; những dòng này là **mục tiêu quan sát**, không phải tên meter mặc định.

### 20.1. Ví dụ release gate do ứng dụng tự đặt

~~~yaml
releaseGate:
  contractSuite: PASS
  securitySuite: PASS
  integrationSuite: PASS
  unknownToolRegressions: 0
  duplicateBusinessWrites: 0
  criticalAuthFailures: 0
  p95LatencyRatioVsBaselineMax: 1.20
  rollbackImageVerified: true
~~~

Đây là **schema release policy do tổ chức lựa chọn**, không phải Spring AI properties. Một hệ thống tài chính có thể yêu cầu SLO chặt hơn và manual sign-off.

## 21. Canary, blue-green và rollback

### 21.1. Canary

- Triển khai version mới cho một subset traffic hoặc test tenants.
- Theo dõi tool names, permissions, errors và latency.
- Không bật tool ghi nguy hiểm trước khi test idempotency.
- Dừng mở rộng khi `tools/list` thiếu một capability quan trọng hoặc tool error rate tăng.
- Ghi lại target image digest và config version.

### 21.2. Blue-green

Phù hợp khi legacy và modern không thể phục vụ trên cùng route theo cùng protocol. Giữ hai endpoints có policy/security tương đương, cho clients chuyển theo giai đoạn. Không dùng shared session ID giữa hai môi trường nếu SDK/transport không hỗ trợ.

### 21.3. Rollback chỉ khả thi nếu dữ liệu tương thích

Một rollback cần:

1. Artifacts/container images cũ còn sẵn.
2. Config cũ (endpoint/protocol, secrets, flags) còn triển khai được.
3. Clients được route về endpoint/protocol cũ.
4. Database schema sau upgrade vẫn tương thích hoặc có kế hoạch khôi phục.
5. Idempotency keys và pending jobs được xử lý, không tạo action trùng.
6. External clients có cơ chế chuyển đường cũ.
7. Smoke tests chạy lại sau rollback.

**Không hứa rollback chỉ là đổi image tag** nếu migration đã đổi dữ liệu không thể đảo ngược.

### 21.4. Bảng quyết định khi lỗi canary

| Triệu chứng | Ưu tiên điều tra | Hành động an toàn |
| --- | --- | --- |
| `tools/list` thiếu tool | Annotation package/scanner/type/capability | Không mở rộng rollout |
| HTTP 401 tăng | Auth customizer/credential | Dừng canary, sửa security |
| 403 tăng | ACL/tenant policy | Đối chiếu thay đổi authorization |
| Connection refused | Host/port/proxy/process | Kiểm deployment và network |
| `method not found` | Protocol/version/route | Kiểm legacy vs modern |
| Tool schema violation tăng | SDK input validation mới | Sửa clients/schema, không tắt validation mù |
| SSE disconnect | Proxy buffering/idle timeout | Test stream; giữ legacy nếu cần |
| Response đúng nhưng chậm | Threading, WebFlux, model/tool latency | Kiểm critical path |
| Dữ liệu tenant sai | Client-scope/cache/ACL | **Dừng ngay** và xử lý sự cố |
| Duplicate write | Retry/idempotency | **Dừng tool ghi**, reconcile operations |
| Unknown tool sau rename | Discovery/prefix/tool catalog | Khôi phục contract hoặc version endpoint |

## 22. Những anti-pattern khi nâng cấp

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Nâng BOM xong coi như hoàn thành | Chưa kiểm wire/runtime | Chạy client/server contract tests |
| Giữ cả annotation artifacts cũ mới | Classpath và scanner có thể lệch | Chọn một dependency phù hợp |
| Sửa mọi import bằng replace vô điều kiện | Có thể đổi API semantics | Review từng diff + compile |
| Dùng SDK version riêng không theo BOM | Version skew | Xác minh resolved dependency |
| Chuyển SSE → MODERN chỉ bằng endpoint | Protocol/lifecycle khác | Discovery/metadata test riêng |
| Dùng `client-scope=SHARED` cho multi-tenant | Có thể rò credential/ACL | PER_REQUEST/CUSTOM thích hợp |
| Coi HTTP 200 = tool success | `isError=true` vẫn là lỗi | Kiểm MCP outcome |
| Tắt schema validation để hết test đỏ | Che input sai và nguy cơ | Sửa contract/clients |
| Customizer bean tồn tại nên cho là hoạt động | Header hook có thể không được gọi | Wire-level auth test |
| Bật HTTP MCP starter nhưng quên Security | Endpoint có thể mở không auth | Xây security boundary |
| Retry write tool sau timeout | Commit có thể đã thành công | Idempotency + reconciliation |
| Log raw request để debug | Lộ tokens/PII | Telemetry có redaction |
| Không giữ artifact/config cũ | Rollback không làm được | Kiểm rollback trước release |
| Dùng LLM thật làm contract test | Tool calls không deterministic | Fake ChatModel + MCP Client thật |

## 23. Bài thực hành: chuẩn bị PR nâng Spring AI MCP có kiểm chứng

**Bối cảnh:** Một ứng dụng Spring Boot dùng `ChatClient` và MCP Client để gọi MCP Server quản lý đơn. MCP Server có:

- Tool đọc: `get_order_status(orderId)`.
- Tool ghi: `create_return_request(orderId, reason)`.
- Resource: `kb://policies/{policyId}`.
- Prompt: `explain-return-policy`.
- Client HTTP và một client STDIO nội bộ.

**Yêu cầu:**

1. Ghi baseline Java, Boot, Spring AI BOM, MCP SDK và dependency graph.
2. Chọn target Spring AI 2.x phù hợp support matrix, không tự ép SDK version.
3. Lập bảng package imports cũ/mới cho annotation và transport classes.
4. Thay community annotation dependency bằng module Spring AI hoặc starter phù hợp.
5. Kiểm `McpClientCustomizer<B>` và HTTP auth hooks hoạt động.
6. Chạy compile/unit tests; không chỉ sửa cho build xanh.
7. Khởi động MCP Server legacy với cùng transport, so `tools/list`, `resources/templates/list`, `prompts/list`.
8. Gửi known-valid và wrong-type `tools/call`, kiểm generated JSON Schema và side effects.
9. Kiểm `ChatClient` qua fake ChatModel và `ToolCallbackProvider`.
10. Kiểm tenant A/B không đọc đơn của nhau qua raw MCP Client.
11. Kiểm STDIO stdout không có debug logs, child process cleanup.
12. Kiểm SSE/Streamable HTTP endpoint/proxy/timeouts nếu đang dùng.
13. Nếu chuyển sang `MODERN`, làm bước riêng: `server/discover`, request `_meta`, client scope, `subscriptions/listen` và input-required.
14. Test timeout sau commit và idempotency key cho tool ghi.
15. Tạo test matrix các cặp old/new clients và servers.
16. Thiết lập canary metrics, SLO và rollback image/config.
17. Dùng traffic test không chứa token, đơn hoặc PII thật.
18. Viết migration report: changes, validation evidence, compatibility gaps, risks, rollback.

**Tiêu chí hoàn thành:** dependency graph nhất quán; packages và annotation scanner hoạt động; tools/resources/prompts trên wire vẫn đúng hợp đồng; auth/tenant không suy giảm; protocol/transport đã được kiểm từ client thật; tool ghi không duplicate; rollout/rollback có bằng chứng.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Nâng Spring AI BOM thành công đã chứng minh MCP Server tương thích chưa?  
**Đáp án:** Chưa. Cần compile, chạy transport thực, xem catalog, gọi tool/resource/prompt và kiểm bảo mật.

**Câu 2.** Package mới của `@McpTool` khi chuyển annotation community sang Spring AI 2.x là gì?  
**Đáp án:** `org.springframework.ai.mcp.annotation.McpTool`.

**Câu 3.** `mcp-spring-webflux` đổi thế nào?  
**Đáp án:** Từ nhóm `io.modelcontextprotocol.sdk` sang `org.springframework.ai` ở migration được mô tả; Spring-specific transport classes cũng đổi package.

**Câu 4.** Chọn `spring-ai-starter-mcp-client-webflux` có đảm bảo modern MCP dùng WebFlux transport không?  
**Đáp án:** Không. Tài liệu Spring AI 2.1 nói modern connections dùng JDK HttpClient ở cả hai client starters.

**Câu 5.** `spring.ai.mcp.server.type=ASYNC` và `protocol=MODERN` có cùng ý nghĩa?  
**Đáp án:** Không. Một thuộc tính chọn programming model, thuộc tính kia chọn giao thức.

**Câu 6.** `inputSchema()` có còn luôn trả `McpSchema.JsonSchema` trong SDK 2.x?  
**Đáp án:** Không. Tài liệu nâng cấp ghi chuyển sang `Map<String,Object>`.

**Câu 7.** Vì sao code `@McpTool` compile được nhưng `tools/list` không có tool?  
**Đáp án:** Có thể scanner/bean/capability/type/signature không phù hợp hoặc import/register bị lệch.

**Câu 8.** HTTP 200 có nghĩa tool call thành công?  
**Đáp án:** Không. MCP tool result có thể mang `isError=true`.

**Câu 9.** Khi chuyển từ legacy sang MCP 2026 modern có còn bắt tay `initialize` không?  
**Đáp án:** Theo modern 2026-07-28, không; dùng `server/discover`, mỗi request mang metadata phiên bản/capabilities.

**Câu 10.** Có nên dùng `client-scope=SHARED` cho nhiều users để tiết kiệm client objects?  
**Đáp án:** Chỉ khi có một service identity và không có dữ liệu phụ thuộc user. Với nhiều quyền/tenants, cần PER_REQUEST hoặc CUSTOM theo policy.

**Câu 11.** Có thể tắt SDK validation vì nhiều requests sai kiểu sau upgrade?  
**Đáp án:** Không nên mặc định. Phải sửa schema/clients, kiểm side effects và đánh giá rủi ro trước mọi ngoại lệ.

**Câu 12.** Việc đổi customizer API có liên quan tới security không?  
**Đáp án:** Có. Auth headers có thể bị mất khi bean cũ không còn được apply, dù build vẫn chạy.

**Câu 13.** SSE và Streamable HTTP chỉ khác tên endpoint?  
**Đáp án:** Không. Chúng có luồng/request patterns khác, đòi kiểm handshake, stream, proxy, timeout và reconnect.

**Câu 14.** Retry một tool ghi sau timeout có an toàn nếu log ghi “request failed”?  
**Đáp án:** Chưa. Server có thể đã commit rồi response bị mất; cần idempotency/reconciliation.

**Câu 15.** Khi rollback chỉ cần redeploy image cũ?  
**Đáp án:** Không luôn. Phải xét database/schema, protocol endpoint, pending jobs, session/requestState và client routing.

## 25. Tài liệu đối chiếu theo phiên bản

Các tài liệu sau nên được đọc khi lập migration PR:

- Spring AI — Upgrade Notes (đặc biệt 1.1 → 2.0/2.1): https://docs.spring.io/spring-ai/reference/upgrade-notes.html
- Spring AI — MCP Overview và di chuyển Spring transports: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html
- Spring AI — MCP Client Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI — MCP Server Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI — MCP Annotation Overview: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-overview.html
- Spring AI — Modern MCP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html
- MCP Java SDK: https://java.sdk.modelcontextprotocol.io/
- Model Context Protocol Specification: https://modelcontextprotocol.io/specification/

**Ghi chú học thuật:** các ví dụ về package/group, properties, customizer và modern protocol dựa trên tài liệu Spring AI 2.x, đặc biệt trang Spring AI 2.1.0 được tra cứu trong tháng 11/2026. Khi codebase sử dụng một phiên bản khác, cần xem documentation **đúng version đó** và resolved dependencies; không tự suy rằng mọi tính năng 2.1 đều có trong 1.0/1.1.

## Ghi nhớ

**Nâng cấp Spring AI MCP an toàn cần kiểm bốn lớp độc lập:** **package/import và dependency**, **starter/auto-configuration**, **annotation/schema và client tool discovery**, cuối cùng là **transport/protocol và security**. Spring AI 2.x chuyển annotation community vào `org.springframework.ai.mcp.annotation`, dịch chuyển các transport Spring-specific, thay một số MCP client customizer APIs và đi cùng MCP SDK có validation chặt hơn. SSE, Streamable HTTP và MCP 2026 `MODERN` **không tương đương**; hãy giữ protocol rõ, kiểm discovery/metadata và chỉ chuyển khi clients tương thích. Không được dùng compiler xanh thay cho `tools/list`, `tools/call`, `resources/read`, `prompts/get`, auth tests, error/fault tests và canary. Đặc biệt, **bất kỳ thay đổi nào làm mất auth header, lộ tool trái quyền hoặc lặp hành động ghi sau timeout đều phải chặn release**. Kết thúc một đợt nâng cấp chỉ khi có bằng chứng contract đúng, giám sát tốt và rollback thực sự khả thi.
