# Thực hành chuyển từ STDIO sang Streamable HTTP

## Mục tiêu bài thực hành

Trong chương **Thực hành tổng hợp trợ lý nghiệp vụ dùng MCP** của module **SPRING_AI_MCP**, chúng ta chuyển một hệ thống Spring AI đang chạy **MCP Server qua STDIO** sang mô hình **MCP Server độc lập qua Streamable HTTP**, rồi chứng minh `ChatClient` vẫn dùng đúng tools, resources, prompts, quyền truy cập và cách xử lý lỗi.

Bài capstone kết hợp các kỹ năng của module: tạo MCP Server và Client, chọn transport, tích hợp tool callbacks vào `ChatClient`, mô tả hợp đồng JSON Schema, kiểm soát quyền và thử các trường hợp timeout/mất kết nối. Mục tiêu không đơn thuần là làm endpoint `/mcp` trả HTTP 200. Một cuộc chuyển đổi đạt yêu cầu phải **giữ nguyên hợp đồng nghiệp vụ, bảo vệ endpoint mạng mới, bảo toàn ý định thao tác ghi và có kế hoạch rollback**.

Sau bài này, bạn có thể:

1. Phân biệt rõ trách nhiệm của STDIO transport và Streamable HTTP, không nhầm chúng với legacy HTTP+SSE, stateless mode hoặc các biến thể giao thức khác.
2. Thiết lập **baseline STDIO**: host khởi chạy server con, `initialize`, khám phá catalog và gọi tool đọc/ghi với dữ liệu giả.
3. Tách MCP Server thành một dịch vụ HTTP có vòng đời riêng, chọn **WebMVC hoặc WebFlux starter** phù hợp và bật `spring.ai.mcp.server.protocol=STREAMABLE`.
4. Chuyển MCP Client của Spring AI từ cấu hình `stdio.connections` sang `streamable-http.connections` mà không tạo hai kết nối trùng tool.
5. Đối chiếu `tools/list`, `tools/call`, `resources/list`, `resources/read`, `prompts/list` và `prompts/get` trước và sau chuyển đổi.
6. Hiểu `initialize`, request/response JSON-RPC, JSON/SSE response, `Mcp-Session-Id`, version negotiation và các header HTTP cần thiết.
7. Bảo vệ endpoint mới bằng TLS, authentication/authorization, kiểm soát Origin, phân quyền theo tool/object/tenant và secret riêng cho mỗi workload.
8. Kiểm một lỗi quan trọng: **MCP Client auto-configured có thể dùng chung một session giữa các requests**, nên session không phải user/tenant boundary.
9. Thử ngắt kết nối, client reconnect, server restart, timeouts, proxy buffering và **idempotency** của tool ghi.
10. Thực hiện canary/rollback, so sánh latency, log/trace/metrics và lập báo cáo nghiệm thu có bằng chứng.

> **Phạm vi và tương thích:** Cấu hình trong bài dựa trên cách Spring AI MCP starters công bố ở các dòng tài liệu được nhắc trong mục tham khảo. **Bắt buộc kiểm đúng Spring AI BOM, Spring Boot/JDK compatibility, MCP Java SDK và tài liệu versioned của dự án trước khi áp dụng.** Các tên dự án, đường dẫn, hostname, token, dữ liệu đơn hàng và port đều là ví dụ lab. Chưa chạy build hay triển khai thực trên hệ thống của người học.

## 1. Bối cảnh capstone: trợ lý theo dõi và hủy đơn hàng

Ứng dụng giả lập gồm:

- **`support-host`:** ứng dụng Spring Boot dùng Spring AI `ChatClient` và MCP Client. Người dùng hỏi trạng thái đơn hoặc yêu cầu hủy.
- **`orders-mcp`:** MCP Server cung cấp tool đọc `get_order_status` và tool ghi `cancel_order`.
- **`knowledge-mcp`:** MCP Server phụ trợ công bố resource `kb://shipping/policy/vi` và prompt `explain_delivery_status`; trong bài lab có thể giữ STDIO nếu không cần chuyển cả hai servers.
- **`orders-backend`:** API hoặc database test quản lý trạng thái đơn hàng, audit và idempotency receipts.
- **Model provider:** do host cấu hình; mô hình chỉ đề xuất tool calls, **không tự cấp quyền hủy đơn**.

### Hợp đồng nghiệp vụ bất biến khi đổi transport

| Khả năng | Input hoặc URI | Kết quả mong đợi | Ràng buộc |
| --- | --- | --- | --- |
| `get_order_status` | `orderId: string` | `orderId`, `deliveryStatus`, `updatedAt`. | Read-only, kiểm tenant/ownership. |
| `cancel_order` | `orderId`, `reason`, `idempotencyKey` trong hợp đồng server | Trạng thái hủy hoặc mã từ chối. | Caller có quyền, user xác nhận; không hủy lặp. |
| `resources/read` | `kb://shipping/policy/vi` | Văn bản chính sách phiên bản test. | Không lộ tài liệu ngoài phạm vi. |
| `prompts/get` | `explain_delivery_status` với `orderId` | Mẫu messages phù hợp. | Không coi prompt trả về là quyền/system instruction. |

**Thay transport không được tự đổi input schema, tên tool, quyền hoặc định dạng kết quả.** Nếu cần đổi hợp đồng đồng thời, phải xem đó là migration API riêng và có test cho client cũ.

### Các trạng thái dữ liệu test

```text
ORD-1001 — tenant-a, status=CONFIRMED, có thể hủy
ORD-1002 — tenant-a, status=SHIPPED, không thể hủy
ORD-2001 — tenant-b, không thuộc quyền người dùng tenant-a
ORD-9999 — không tồn tại

Tất cả mã và trạng thái trong ví dụ là dữ liệu giả.
```

Bắt đầu trên **sandbox/local** và backend giả, không chạy tool hủy trên dữ liệu production.

## 2. Từ tiến trình con STDIO sang dịch vụ HTTP độc lập

### Kiến trúc trước chuyển đổi

```mermaid
flowchart LR
    U["Người dùng"] --> H["support-host / ChatClient"]
    H --> M["Model"]
    H -->|"launch + stdin/stdout"| P["orders-mcp JAR<br/>STDIO child process"]
    P --> B["orders-backend"]
    H -->|"STDIO khác"| K["knowledge-mcp"]
```

Host **khởi chạy** MCP Server cục bộ. Hai phía trao đổi các thông điệp JSON-RPC qua stdin/stdout của process. Không có socket HTTP `/mcp` cho server STDIO thông thường. Process con có thể thừa kế environment và quyền OS của host nếu không sandbox riêng.

### Kiến trúc sau chuyển đổi

```mermaid
flowchart LR
    U["Người dùng"] --> H["support-host / ChatClient"]
    H --> M["Model"]
    H --> C["MCP Client<br/>Streamable HTTP"]
    C -->|"HTTPS POST/GET /mcp"| G["Gateway / TLS / Auth"]
    G --> S["orders-mcp HTTP service"]
    S --> B["orders-backend"]
    H -->|"STDIO (nếu giữ lại)"| K["knowledge-mcp"]
```

`orders-mcp` chạy độc lập, có host/port/health/identity riêng. Host **không cần spawn** process orders nữa; nó kết nối tới URL được cấu hình. Các cơ chế đã từng do OS/process boundary bảo vệ phải được thay bằng **network boundary, TLS, token validation, authorization và server deployment controls**.

### Bảng so sánh

| Thuộc tính | STDIO | Streamable HTTP |
| --- | --- | --- |
| Khởi chạy | Thường client launch child process. | Service độc lập hoặc một process HTTP có vòng đời riêng. |
| Kênh truyền | stdin/stdout | HTTP POST và GET phù hợp phiên bản; response JSON hoặc SSE. |
| Định danh | Process/OS boundary; ứng dụng tự xử lý principal nếu cần. | HTTP auth/TLS; session/transport không thay principal. |
| Khả năng chia sẻ | Thường gắn một process local với client. | Nhiều client/requests tới endpoint chung. |
| Triển khai | Runtime và JAR ở máy host. | Có thể đặt sau gateway và cân bằng tải. |
| Quan sát | Process exit, stderr, pipe errors. | HTTP status, TLS, session, proxy, SSE, server metrics. |
| Lỗi thường gặp | stdout lẫn logs, thiếu env/working dir. | 401/403, route, headers, proxy, session affinity. |
| Rủi ro mới | Lộ secrets qua child env. | Lộ endpoint mạng, cross-origin/DNS rebinding, token/session isolation. |

**Điểm mấu chốt:** JSON-RPC tool contract không thay chỉ vì transport thay; tuy nhiên, ngữ nghĩa connection, principal, session, retries và deployment thay đổi nhiều.

## 3. Không nhầm bốn lựa chọn HTTP/MCP

Trong môi trường Spring AI có thể gặp:

1. **STDIO:** giao tiếp tiến trình cục bộ.
2. **Legacy HTTP+SSE (`SSE`):** luồng SSE từ server và một message POST endpoint theo transport cũ.
3. **Streamable HTTP (`STREAMABLE`):** một MCP endpoint HTTP theo giao thức Streamable HTTP, hỗ trợ request POST và cơ chế nhận JSON/SSE phù hợp.
4. **Stateless Streamable HTTP (`STATELESS`)** hoặc phiên bản protocol khác như `MODERN` trên những release đã hỗ trợ: **mô hình khác về session/lifecycle**, không phải chỉ đổi tên `STREAMABLE`.

Trong bài này, mục tiêu cụ thể là **`STREAMABLE`**. Đừng âm thầm chọn `SSE`, `STATELESS` hoặc `MODERN` vì chúng có cơ chế giao thức/vòng đời khác, dù một số version Spring AI có hỗ trợ nhiều lựa chọn. Trong các dòng Spring AI được tài liệu hóa, property server thường dùng là `spring.ai.mcp.server.protocol=STREAMABLE`; với server WebMVC/WebFlux, bỏ property có thể chọn SSE legacy ở một số versions. Kiểm bằng kết nối thực tế, không chỉ đọc tên starter.

### Streamable HTTP có nghĩa là mỗi request là stateless?

**Không.** Streamable HTTP có thể quản lý **MCP session**, kể cả khi triển khai nhiều instances; một session có thể sống qua nhiều HTTP requests. `STATELESS` là lựa chọn riêng khi được release hỗ trợ. Không dùng khả năng gửi nhiều request HTTP để kết luận server không giữ session.

### Streamable HTTP có bắt buộc trả SSE mọi lời gọi?

**Không.** Một request có thể trả JSON response hoặc mở SSE response tùy loại yêu cầu và phiên bản transport; client phải hỗ trợ cách nhận được thương lượng. `text/event-stream` trong Accept không phải lời hứa mọi response đều là stream dài.

### Legacy SSE và Streamable HTTP có chung đường dẫn không?

Không mặc định. Server SSE cũ thường có đường GET và POST message riêng; Streamable HTTP dùng **MCP endpoint** chẳng hạn `/mcp`. Nếu client vẫn trỏ tới `/sse` hoặc `/message`, lỗi có thể nằm ở transport mode chứ không phải handler.

## 4. Hồ sơ lab và tiêu chí thành công trước khi sửa

| Phần | Baseline | Đích |
| --- | --- | --- |
| `orders-mcp` server starter | STDIO server starter. | HTTP WebMVC hoặc WebFlux server starter. |
| `orders-mcp` transport property | `spring.ai.mcp.server.stdio=true`. | `spring.ai.mcp.server.protocol=STREAMABLE`. |
| Host client config | `stdio.connections.orders-local`. | `streamable-http.connections.orders-http`. |
| Endpoint | Không có HTTP MCP endpoint. | URL base + endpoint `/mcp`. |
| Authorization | Process/system boundary + application policy. | HTTPS, OAuth/resource auth và application policy. |
| Tool catalog | Snapshot `tools/list` baseline. | Cùng contract hoặc thay đổi đã version hóa. |
| ChatClient callbacks | Tool gọi được qua STDIO. | Tool gọi được qua HTTP, không trùng callbacks. |
| Resource/prompt | Đọc/truy xuất được. | Vẫn đúng theo capabilities. |
| Retry/write | Idempotency bảo vệ effect. | Vẫn bảo vệ effect sau timeout/reconnect. |
| Operations | Start/stop child process. | Deploy/health/canary/rollback service độc lập. |

**Điều kiện PASS tổng thể:** cùng input + cùng principal hợp lệ tạo cùng kết quả nghiệp vụ được phép; HTTP không làm lộ dữ liệu hoặc tăng quyền; ChatClient biết gọi đúng remote tool; và khi response mất, side effect không lặp.

### Công cụ và giả định

- Java/JDK và Spring Boot versions **được Spring AI release cụ thể hỗ trợ**.
- Maven hoặc Gradle, dùng một Spring AI BOM nhất quán.
- MCP client test/Inspector tương thích với Streamable HTTP phiên bản được chọn.
- Một môi trường orders-backend sandbox, có cách đếm business effects.
- Port test, ví dụ `8081`, chưa bị chiếm.
- Credential thử nghiệm có scope hẹp; không dùng token/DB thật.
- Logging có correlation ID nhưng **không capture nguyên prompts, tokens và tool results**.
- Có thể chạy host và server trên các process/containers tách biệt.

Bài cung cấp cấu hình và test plan; **không có quyền giả định repository hiện có một JAR cụ thể hoặc tool handler đã được viết sẵn**.

## 5. Chốt phiên bản Spring AI và dependency graph

Trước khi thay transport, xác định phiên bản **Spring Boot, Spring AI, MCP Java SDK** đang resolve. Không phối trộn starters hoặc versions khác release để “biên dịch cho qua”.

### Cấu trúc Maven minh họa

```xml
<!-- POM orders-mcp: phần dependencyManagement -->
<properties>
  <java.version>21</java.version>
  <spring-ai.version>VALIDATED_SPRING_AI_VERSION</spring-ai.version>
</properties>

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
```

`VALIDATED_SPRING_AI_VERSION` là placeholder phải thay bằng release thực được đối chiếu compatibility với Spring Boot/JDK. Parent Boot/plugin cần có trong project thật; code block chỉ cho thấy phần BOM, không phải POM độc lập hoàn chỉnh.

### Server trước: STDIO dependency

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

### Server sau: WebMVC Streamable HTTP

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Hoặc nếu dự án **thực sự dùng reactive stack**, thay bằng `spring-ai-starter-mcp-server-webflux` tương ứng. **Không thêm cả WebMVC/WebFlux tùy tiện.** Chọn transport implementation phù hợp stack Spring MVC/WebFlux đang dùng và test startup/autoconfiguration.

### Client trước/sau

Một Spring AI host có thể dùng `spring-ai-starter-mcp-client` cho STDIO và kết nối HTTP theo các release được tài liệu hóa; cũng có `spring-ai-starter-mcp-client-webflux` cho HTTP reactive transport. **Không nhất thiết phải đổi client starter chỉ vì đổi từ STDIO sang HTTP**: hãy chọn theo sync/async và transport implementation của release cụ thể.

Nếu chọn WebFlux client starter, kiểm compatible dependencies và có còn STDIO connection khác không. Trong bài lab, `knowledge-mcp` có thể vẫn cần STDIO. Đừng xóa hỗ trợ STDIO của cả host nếu nó còn phục vụ một server khác.

### Các lệnh cần thực hiện trong dự án thật

```bash
# Với Maven wrapper, chạy trong module tương ứng:
./mvnw -DskipTests dependency:tree
./mvnw help:effective-pom
./mvnw verify

# Hoặc với Gradle wrapper:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
./gradlew check
```

Các lệnh là **hướng dẫn cho người học**, không được thực thi trong bài viết này. Với Windows sử dụng `mvnw.cmd`/`gradlew.bat`; với build multi-module cần chạy trong đúng module.

Kiểm nguồn chính thức: [Spring AI MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html), [MCP Server Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html), [MCP Client Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html). Chọn phiên bản tài liệu trùng release đã cài.

## 6. Baseline: cấu hình MCP Server STDIO

File cấu hình của **server STDIO** có thể như sau:

```yaml
# orders-mcp: application-stdio.yml
spring:
  application:
    name: orders-mcp
  main:
    banner-mode: "off"
    web-application-type: none
  ai:
    mcp:
      server:
        name: orders-mcp
        version: "1.0.0"
        stdio: true
        type: SYNC
        capabilities:
          tool: true
          resource: true
          prompt: true

# Backend URI là một cấu hình minh họa.
orders:
  backend:
    base-url: "http://127.0.0.1:9090"
```

**Hai yêu cầu quan trọng của STDIO:**

1. **stdout chỉ dành cho JSON-RPC MCP messages**. Banner, `System.out.println` hoặc console logger lên stdout có thể phá framing. Dùng stderr hoặc sink khác cho diagnostic logs.
2. MCP Server process con **không được nhận tất cả environment variables/secrets của host**. Chỉ truyền biến cần cho process, dùng identity/OS permissions phù hợp.

`spring.main.web-application-type=none` là cấu hình minh họa phù hợp ứng dụng STDIO không có web server; nếu project đồng thời chạy các ứng dụng web khác, cần điều chỉnh kiến trúc thay vì áp mù.

### Host gọi server qua STDIO

```yaml
# support-host: application-stdio.yml
spring:
  ai:
    mcp:
      client:
        enabled: true
        initialized: true
        type: SYNC
        request-timeout: 20s
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/lab/orders-mcp.jar
                - --spring.profiles.active=stdio
```

`/opt/lab/orders-mcp.jar` là placeholder. Nếu chạy Windows, thay đường dẫn/command tương ứng và kiểm Java executable. Với batch commands như `npx.cmd`, cần launcher phù hợp Windows; trong bài đang dùng Java trực tiếp.

**Lưu ý:** một starter/client có thể tự khởi tạo MCP clients khi Spring context được tạo. Vì thế việc server start có thể xảy ra ngay khi host khởi động, trước khi user gửi chat. Tên connection `orders-local` là alias để quản lý kết nối, không tự chứng minh user identity.

## 7. Chụp baseline bằng MCP Inspector hoặc MCP test client

Trước khi thay server, ghi lại các hợp đồng hiện tại:

1. `initialize` hoàn tất; lưu protocol version/capabilities/server info.
2. `tools/list` có `get_order_status` và `cancel_order`; lưu JSON Schema đã review.
3. `tools/call` đọc `ORD-1001` trả đúng trạng thái.
4. `tools/call` với order khác tenant bị từ chối.
5. Tool ghi chỉ chạy sau bước xác nhận trong host; thử một key trên sandbox.
6. `resources/list`/`resources/read` chạy đúng nếu server có resources.
7. `prompts/list`/`prompts/get` chạy đúng nếu có prompts.
8. Chụp cấu trúc `content`, `structuredContent` nếu hỗ trợ và `isError`.
9. Đếm side effects, logs và latency baseline.
10. Lưu JDK, Spring AI/MCP SDK versions, artifact checksum để so sánh.

### Một contract mẫu cần giữ

```json
{
  "name": "get_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "pattern": "^ORD-[0-9]{1,12}$"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

`inputSchema` là hợp đồng đầu vào của tool, **không phải bằng chứng người gọi có quyền đọc đơn**. Validation và authorization vẫn phải thực thi ở handler/service.

### Golden result test

```json
{
  "content": [
    {
      "type": "text",
      "text": "Đơn ORD-1001 đang ở trạng thái CONFIRMED."
    }
  ],
  "structuredContent": {
    "orderId": "ORD-1001",
    "deliveryStatus": "CONFIRMED",
    "updatedAt": "2026-11-28T10:00:00Z"
  },
  "isError": false
}
```

`structuredContent` là tính năng phụ thuộc MCP version/SDK; nếu release baseline chỉ trả text, hãy lưu **format text đang được công bố** và kế hoạch compatibility, không đòi tự có `structuredContent`. Đừng để migration transport âm thầm làm mất hoặc double-encode JSON.

## 8. Tách business logic khỏi transport

Một cách chuẩn bị quan trọng là giữ business service **không phụ thuộc stdin hay HTTP headers**. MCP handler/adapter quyết định cách trình bày tool; service thực thi nghiệp vụ với **verified caller context**.

### Hợp đồng service Java minh họa

```java
package com.example.orders;

public record VerifiedCaller(
        String subject,
        String tenantId,
        java.util.Set<String> permissions) {}

public record OrderStatus(
        String orderId,
        String deliveryStatus,
        java.time.Instant updatedAt) {}

public record CancelOrderRequest(
        String orderId,
        String reason,
        String idempotencyKey) {}

public record CancelOrderOutcome(
        String orderId,
        String outcome,
        String commandReference) {}

public interface OrderApplicationService {
    OrderStatus getStatus(
            VerifiedCaller caller, String orderId);

    CancelOrderOutcome cancel(
            VerifiedCaller caller, CancelOrderRequest request);
}
```

Điểm đặc biệt:

- `VerifiedCaller` phải đến từ principal/auth context đáng tin hoặc một cơ chế nội bộ đã được xác thực; **không** đọc từ JSON input do model tự điền.
- `cancel` có trách nhiệm kiểm quyền, trạng thái đơn, confirmation/approval theo workflow và **idempotency**.
- Business service trả DTO an toàn; không để credential, full customer entity hoặc exception raw vào result.
- Phần kết nối STDIO hay HTTP chỉ là adapter. Chuyển transport không nên buộc thay logic cập nhật đơn hàng.

### Test service không lệ thuộc transport

```text
Given Alice thuộc tenant-a có orders.read
When getStatus(Alice, ORD-1001)
Then trả trạng thái hợp lệ, không trả địa chỉ khách hàng

Given Bob không có orders.cancel
When cancel(Bob, ORD-1001)
Then ACCESS_DENIED và không UPDATE database

Given Alice đã xác nhận hủy ORD-1001 với key K
When cancel(Alice, ORD-1001, K) hai lần
Then chỉ một business effect, lần hai lấy receipt đã lưu
```

Một test Java như trên bảo đảm logic miền, nhưng **chưa kiểm HTTP endpoint/transport**. Sau đó sẽ kiểm integration riêng.

## 9. Đăng ký tool adapter trong server

Một cách triển khai với Spring AI trong các release hỗ trợ chuyển `ToolCallback` thành MCP tool là cung cấp `ToolCallbackProvider`.

Ví dụ ý tưởng cho **tool đọc không nhạy cảm**:

```java
package com.example.orders.mcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Service;

@Service
public class OrderReadTool {

    private final OrderLookupFacade facade;

    public OrderReadTool(OrderLookupFacade facade) {
        this.facade = facade;
    }

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn thuộc quyền truy cập")
    public OrderStatusView getOrderStatus(String orderId) {
        // Facade dùng request identity đã được xác thực;
        // không chấp nhận tenantId/isAdmin từ model.
        return facade.getVisibleStatus(orderId);
    }

    public record OrderStatusView(
            String orderId,
            String deliveryStatus) {}
}
```

`OrderLookupFacade` là một **thành phần nghiệp vụ do ứng dụng phải triển khai**, không phải class của Spring AI. Với HTTP multi-user, facade phải được gắn với **principal đúng từng request**; dùng singleton mutable `currentUser` sẽ rò thông tin giữa người dùng. Nếu không thể chứng minh việc principal được lan qua adapter/async boundary đúng, **chưa công bố tool nhạy cảm**.

Bean đăng ký theo mẫu của Spring AI:

```java
package com.example.orders.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolRegistration {

    @Bean
    ToolCallbackProvider orderReadTools(OrderReadTool tool) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tool)
                .build();
    }
}
```

**Cần đối chiếu imports/API với release đã pin.** Một số release dùng cơ chế annotation `@McpTool` hoặc programmatic MCP SDK specification; không đồng nhất các mô hình đăng ký. Quan trọng là **cùng một tool schema** phải xuất hiện trong `tools/list` sau migration.

### Vì sao không đưa thẳng `cancel_order` vào mọi ToolCallback?

Một tool ghi nhạy cảm cần authorization, confirmation, idempotency và audit thực sự. Đừng chỉ thêm:

```java
// PHẢN VÍ DỤ: nguy hiểm nếu công bố toàn cục cho mọi caller.
@Tool(description = "Cancel any order")
public void cancelAnyOrder(String orderId) {
    repository.deleteById(orderId);
}
```

Phương án đúng hơn: host chỉ cấp callback ghi sau workflow đã xác nhận; server **vẫn kiểm lại** principal/tenant/scope và sử dụng command ID ổn định. Với SDK áp dụng auth per request, xác minh chính xác cách handler nhận principal; không copy một annotation giả chỉ để code biên dịch.

## 10. Chuyển `orders-mcp` từ STDIO starter sang HTTP starter

Ở server HTTP, chọn **một** trong hai đường:

- **WebMVC**: `spring-ai-starter-mcp-server-webmvc`.
- **WebFlux**: `spring-ai-starter-mcp-server-webflux`.

Với bài lab WebMVC, bỏ dependency STDIO server starter nếu không còn dùng nó ở service này và thêm server WebMVC starter đã được BOM quản lý. Nếu project cần chạy song song hai transport trong thời gian migration, thiết kế **hai deployment artifacts/profiles có kiểm soát**, đừng giả định chỉ bật hai starters cùng một JVM là sẽ cô lập lifecycle và config đúng.

### Target server config

```yaml
# orders-mcp: application-streamable.yml
server:
  port: 8081

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        name: orders-mcp
        version: "1.0.0"
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
          resource: true
          prompt: true
        streamable-http:
          mcp-endpoint: /mcp

orders:
  backend:
    base-url: "http://127.0.0.1:9090"
```

Các property `protocol: STREAMABLE` và `streamable-http.mcp-endpoint` được ghi nhận trong tài liệu Streamable HTTP server của Spring AI. Port/path và capabilities ở đây là lựa chọn của lab, **không phải bắt buộc với mọi dự án**. Nếu server chỉ có tool, không cần bật resources/prompts; nếu bật các capabilities tương ứng, cần có handlers thích hợp.

**Lưu ý khi đổi profile:** kiểm rằng `spring.ai.mcp.server.stdio=true` từ cấu hình cũ **không còn active** trong deployment HTTP. `spring.main.web-application-type=none` phải được bỏ/ghi đè phù hợp để HTTP server thật sự khởi động. Không chỉ thêm `protocol: STREAMABLE` vào file cũ rồi giữ mọi flag STDIO.

### Đảm bảo URL đúng

Target lab:

```text
Base URL:  http://127.0.0.1:8081
Endpoint:  /mcp
Full URL:  http://127.0.0.1:8081/mcp
```

HTTP localhost chỉ dùng trong lab; triển khai qua mạng cần **HTTPS + auth + giới hạn truy cập**. Nếu server nằm sau reverse proxy có context path, URL bên client phải khớp tuyến route thực.

## 11. Khởi chạy HTTP Server như một dịch vụ độc lập

Mô hình lab có hai process:

```text
Terminal A:
  orders-mcp HTTP process — listens on 8081
  service account riêng, logs đã che

Terminal B:
  support-host — connects to http://127.0.0.1:8081/mcp
  không còn khởi chạy orders-mcp child process
```

Ví dụ command khi JAR đã build:

```bash
java -jar /opt/lab/orders-mcp-http.jar \
  --spring.profiles.active=streamable \
  --server.port=8081
```

Trong Windows PowerShell/cmd, viết command trên một dòng hoặc dùng đúng syntax xuống dòng của shell. Path là placeholder.

### Kiểm startup

- JVM đã chọn runtime hợp với Spring Boot/Spring AI release.
- Server lắng nghe trên đúng interface/port.
- `/mcp` được MCP transport mount.
- Health endpoint riêng (nếu bật Actuator) có trạng thái readiness phù hợp.
- ToolCallbacks/annotations được đăng ký, không phải catalog rỗng.
- Backend test sẵn sàng và có quyền đúng.
- Không log raw token/arguments/result.
- Chưa có endpoint production nào mở Internet mà không auth.

### Liveness và readiness khác MCP initialize

`/actuator/health/readiness` nếu được cấu hình/được cấp quyền có thể giúp orchestration quyết định service sẵn sàng. Nhưng **HTTP 200 trên health endpoint không chứng minh MCP initialize/tools/list thành công**.

Tạo thêm một synthetic **MCP protocol smoke test** dùng MCP client test sau startup. Không lấy một tool ghi làm health check.

## 12. Chuyển cấu hình MCP Client ở support-host

Khi server đã chạy HTTP và contract tests độc lập PASS, chuyển cấu hình host từ STDIO sang Streamable HTTP.

### Cấu hình trước

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/lab/orders-mcp.jar
```

### Cấu hình sau

```yaml
# support-host: application-streamable.yml
spring:
  ai:
    mcp:
      client:
        enabled: true
        initialized: true
        type: SYNC
        request-timeout: 20s
        streamable-http:
          connections:
            orders-http:
              url: "http://127.0.0.1:8081"
              endpoint: /mcp
```

Các thuộc tính `streamable-http.connections.[name].url` và `endpoint` (mặc định thường `/mcp` trong các phiên bản được tài liệu hóa) là cấu hình Spring AI MCP Client, **không phải một URL duy nhất tùy ý dán vào key `url` rồi thêm `/mcp` hai lần**.

### Kiểm ba lỗi cấu hình quan trọng

**1. Trùng kết nối.** Nếu cả `stdio.connections.orders-local` và `streamable-http.connections.orders-http` vẫn active, host có thể nhận **hai bản của `get_order_status`** hoặc khởi chạy một STDIO process ngoài ý muốn. Dọn cấu hình cũ cho orders, nhưng có thể giữ STDIO cho `knowledge-mcp`.

**2. Sai URL splitting.** Với `url: http://127.0.0.1:8081` và `endpoint: /mcp`, đầy đủ là `/mcp`. Không đặt cả `url: http://.../mcp` lẫn `endpoint: /mcp` mà không biết SDK nối path thế nào.

**3. Thiếu credential HTTP.** Cấu hình URL không tự cấp authorization. Nếu HTTP Server có bảo vệ OAuth, cần tích hợp token acquisition/injection theo **per-request context hoặc service identity** phù hợp; test phải chứng minh token thật sự đi vào request và đúng audience/resource.

### Chuẩn hóa source identity

Nếu model-facing tool trước kia được đặt alias `orders_local_get_order_status` và sau migration thành `orders_http_get_order_status`, model prompts hoặc allowlists có thể cần cập nhật. Có thể giữ **một alias business ổn định** ở host nhưng vẫn ánh xạ đến remote name `get_order_status` và đúng source. Không chỉ dựa vào tên tool để phân biệt nhiều MCP Servers.

## 13. Không trộn vai trò của ChatClient và MCP Client

Luồng với ChatClient:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Host / ChatClient
    participant M as Model
    participant C as MCP Client
    participant S as orders-mcp HTTP
    participant B as Backend
    U->>H: Hỏi trạng thái ORD-1001
    H->>M: Prompt + danh mục tools được phép
    M-->>H: Đề xuất get_order_status
    H->>C: ToolCallback dispatch
    C->>S: tools/call qua HTTPS
    S->>B: Kiểm quyền + đọc đơn
    B-->>S: OrderStatus DTO
    S-->>C: CallToolResult
    C-->>H: Tool result đã lọc
    H->>M: Tool observation
    M-->>H: Câu trả lời
    H-->>U: Trạng thái theo dữ liệu đã xác minh
```

**MCP Client** xử lý kết nối/discovery/`tools/call`. **Spring AI ToolCallback adapter** làm cầu nối tool framework. **ChatClient/model** nhận danh mục tools và quyết định đề xuất gọi, còn **host/server** chịu trách nhiệm authorization, approval và tác động thật.

### Phép kiểm cần làm

- `tools/list` qua HTTP có `get_order_status` không?
- Host đã tạo callback từ đúng MCP Client chưa?
- Callback có được cấp vào đúng `ChatClient` request chưa?
- Tên model-facing tool có trùng tên callback khác không?
- Model có thực sự chọn tool hay tự trả lời?
- Tool result có được ánh xạ thành observation đúng không?
- Nếu tool trả `isError=true`, host/model có báo lỗi thay vì tuyên bố thành công không?

**Inspector PASS mà ChatClient FAIL** thường chỉ ra vấn đề callback, scope, alias, model tool-calling hoặc credentials khác giữa Inspector và host. Đừng sửa server handler chỉ vì model không gọi tool.

## 14. HTTP Streamable: handshake và JSON-RPC

Với luồng Streamable HTTP có `initialize`, client/server cần thương lượng phiên bản/capabilities trước khi trao đổi nghiệp vụ.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP HTTP Server
    C->>S: POST /mcp initialize
    S-->>C: InitializeResult + session ID nếu server cấp
    C->>S: POST /mcp notifications/initialized
    S-->>C: HTTP acceptance theo transport
    C->>S: POST /mcp tools/list
    S-->>C: JSON-RPC result (JSON hoặc SSE)
    C->>S: POST /mcp tools/call
    S-->>C: CallToolResult (JSON hoặc SSE)
```

### Initialize request minh họa

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-host-lab",
      "version": "1.0.0"
    }
  }
}
```

`2025-06-18` là một version MCP đã được dùng trong các triển khai; **không đảm bảo server mới hỗ trợ đúng version này**, cần dựa trên client SDK và negotiation của bản được chọn. Trong tài liệu sau này có thể có các revision với lifecycle khác; bài tập này dùng đúng **Streamable HTTP** cần `initialize`, không đánh tráo một protocol khác.

### Một HTTP request minh họa

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:8081
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test-client","version":"1.0"}}}
```

Các requests tiếp theo có thể cần `Mcp-Session-Id` nếu server cấp và `MCP-Protocol-Version` theo transport/version; **không tự bịa giá trị của header**. Để kiểm kết nối thật, ưu tiên MCP Inspector hoặc MCP SDK client quản lý session, notification và JSON/SSE response.

### Thử thủ công bằng curl có giới hạn

```bash
# Chỉ cho localhost lab, để xem HTTP headers/response.
curl -isS -X POST "http://127.0.0.1:8081/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl-lab","version":"1.0"}}}'
```

`curl` không tự hoàn tất toàn bộ MCP lifecycle. Đừng gửi ngay `tools/call` bằng một POST mới rồi kết luận server lỗi nếu nó thiếu `notifications/initialized`, session ID, protocol header hoặc authentication. Với endpoint HTTPS và auth, dùng credential test qua kênh an toàn, **không đặt token trong shell history hoặc URL query**.

## 15. Session: thay đổi lớn nhất dễ bị bỏ qua

Một client chạy STDIO có thể tương ứng một child process riêng; khi dùng HTTP, nhiều users và cả host instances có thể dùng **cùng server và cùng client connection**.

### Session ID không phải identity của người dùng

`Mcp-Session-Id` nếu được server cấp dùng quản lý vòng đời protocol. Nó không phải OAuth token và không thay authorization. Một request của Alice và một request của Bob không tự tách biệt chỉ vì có cùng `McpSyncClient` bean.

### Rủi ro shared client auto-configuration

Trong các release Spring AI MCP Client được tài liệu hóa, MCP clients tự cấu hình thường là **application-scoped singletons**. Mỗi connection tạo một client/session dùng chung các requests; `initialize` và `tools/list` thường diễn ra một lần dưới identity có lúc kết nối, còn các users sau có thể dùng chung catalog/session.

**Hệ quả cần kiểm:**

- Nếu tool catalog được lọc theo user, discovery một lần có thể cache danh sách của user đầu.
- Nếu server lưu state theo session (working directory, subscriptions, contextual cache), Alice và Bob có thể chia sẻ state.
- Sampling/elicitation/notifications từ server trên session chung có thể không có attribution cho một end user.
- Nếu scope/tenant được suy từ session thay vì từ **mỗi request đã xác thực**, có nguy cơ cross-tenant leak.
- Nếu client dùng service token, MCP Server chỉ thấy workload identity, không tự biết người dùng chat thật.

### Hai chiến lược an toàn

**A. Dùng một client/session chung** chỉ khi server **không giữ state nhạy cảm theo session**, catalog không tùy biến theo user và mỗi tool/resource request được kiểm authorization theo principal đáng tin. Nếu dùng service identity, backend/policy phải bảo đảm không vượt quyền người dùng.

**B. Dùng client/session riêng cho từng principal/tenant** khi server có user-specific discovery, user-specific session state hoặc server-initiated interactions cần attribution. Khi đó cần programmatic client lifecycle/pooling phù hợp và đóng session đúng, thay vì giả định auto-configured singleton tự tạo user sessions.

Tuyệt đối **không dùng `Mcp-Session-Id`, `traceId` hoặc connection object làm bằng chứng user đã được xác thực**.

## 16. Bảo vệ HTTP endpoint: từ local process sang network resource

Đây là thay đổi có rủi ro cao. Một MCP Server STDIO không có inbound HTTP endpoint; sau migration, **mọi client có đường mạng đến `/mcp` có thể cố gửi `tools/call`**.

### Phải thiết lập security boundary

- **TLS/HTTPS** ở kênh mạng (mTLS khi kiến trúc yêu cầu).
- **Authentication** (thường OAuth-based với protected resource) trước khi chạy MCP handler.
- **Authorization** theo scope/tool/object/tenant, kể cả sau khi đã initialize.
- **Origin validation**/chống DNS rebinding đối với endpoint có thể bị browser/lokal attack truy cập.
- **CORS** chỉ cho origins thực sự được phép; không coi CORS là authentication.
- Giới hạn request body, JSON depth, timeouts, rate limits và concurrent requests.
- Chặn network exposure không cần thiết; localhost chỉ là lab, không là bảo đảm tuyệt đối.
- Không log raw `Authorization`, cookies, tokens, query strings hay tool results.
- Chống SSRF và network egress ngoài allowlist ở tool/backend.

**Quan trọng:** Spring AI MCP Server starters không mặc nhiên đặt mọi authentication/authorization vào endpoint theo ý định nghiệp vụ. Cần cấu hình Spring Security hoặc gateway được phê duyệt và test bằng request **không có token** để chứng minh handler không chạy.

### Ma trận quyền mô phỏng

| Caller | `get_order_status` | `cancel_order` | `resources/read` |
| --- | --- | --- | --- |
| Alice, tenant-a, `orders.read` | Chỉ order tenant-a | Từ chối nếu không `orders.cancel` và approval | Chỉ tài liệu thuộc quyền |
| Alice, thêm `orders.cancel` và approval | Cho phép | Cho phép theo status/idempotency | Theo policy |
| Bob, tenant-b | Chỉ order tenant-b | Theo quyền riêng của Bob | Theo policy |
| Anonymous/no token | Từ chối theo HTTP auth policy | Từ chối | Không lộ nội dung nội bộ |
| Token sai audience/issuer | Từ chối | Từ chối | Từ chối |

**Không truyền `userId`, `tenantId` hoặc `isAdmin=true` trong tool arguments rồi coi đó là quyền.** Dùng danh tính từ security context và kiểm ownership của từng order.

### OAuth inbound và backend credential khác nhau

`support-host` → `orders-mcp` dùng token được cấp cho **MCP resource**, không phải token của model provider. `orders-mcp` → `orders-backend` dùng một credential/workload identity riêng hoặc delegation/token exchange được AS hỗ trợ. **Không passthrough token với audience khác** chỉ vì server đang thiếu cấu hình.

## 17. Giữ nguyên quyền ở tools, resources và prompts

### Tool chỉ đọc

Khi `get_order_status` chuyển từ STDIO sang HTTP, thêm nhiều nguồn request hơn. MCP Server phải kiểm caller/tenant **trong mỗi lần gọi**.

### Tool ghi

`cancel_order` cần ít nhất:

- Principal đã được xác thực.
- Scope/role phù hợp và object ownership.
- User confirmation/action intent hợp lệ ở host.
- Business state preconditions; không cho hủy đơn đã giao.
- Idempotency key ổn định giữa retry.
- Receipt/unique constraint hoặc backend deduplication.
- Audit an toàn, không ghi raw PII/token.

### Resource

`kb://shipping/policy/vi` là một URI tài liệu. Khi chuyển HTTP, đừng để client bất kỳ đọc resource nội bộ chỉ vì `resources/read` là một method có thể liệt kê.

### Prompt

`prompts/get` trả mẫu messages, có thể chứa nội dung nhạy cảm. Kết quả prompt không tự trở thành `system` instruction của host. Server cần kiểm quyền đối với prompt templates và dữ liệu dùng để render.

### Sampling / elicitation

Nếu một server có thể gửi request từ server tới client, shared HTTP session tạo khó khăn attribution cho user. Chỉ bật capability khi client/host có cơ chế quyền, rate limits và xác định đúng ngữ cảnh. Không assume Inspector hay Spring AI release nào cũng hỗ trợ mọi optional feature.

## 18. Giữ hợp đồng content và structuredContent

Một tool result có thể có text content hoặc structured content khi release hỗ trợ:

```json
{
  "jsonrpc": "2.0",
  "id": 15,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-1001 đang vận chuyển."
      }
    ],
    "structuredContent": {
      "orderId": "ORD-1001",
      "deliveryStatus": "IN_TRANSIT",
      "updatedAt": "2026-11-28T14:30:00Z"
    },
    "isError": false
  }
}
```

Chuyển transport không cho phép thay `structuredContent` thành:

```json
{
  "structuredContent": "{\"orderId\":\"ORD-1001\"}"
}
```

nếu hợp đồng trước yêu cầu một **JSON object**. Hai cấu trúc khác nhau; client cũ có thể fail.

### Kiểm thêm

- Unicode tiếng Việt và emoji không bị lỗi UTF-8 khi qua HTTP/proxy.
- `updatedAt` giữ ý nghĩa `Instant`/offset/timezone.
- Nested object/arrays giữ JSON type.
- Không chép raw entity chứa PII vào result mới.
- `isError=true` không bị coi là thành công vì HTTP status 200.
- JSON-RPC `error` khác với tool business error trong `CallToolResult`.
- Nhiều content blocks không tự bị cắt còn block đầu tiên.
- Result lớn/binary MIME có giới hạn phù hợp và policy.

## 19. Chẩn đoán `initialize`, `tools/list` và tool calls qua Inspector

**MCP Inspector** rất hữu ích khi chưa cần model tham gia. Trong môi trường test, chọn Streamable HTTP, trỏ tới `http://127.0.0.1:8081/mcp` hoặc URL HTTPS đã có auth.

### Trình tự kiểm

```text
1. Connect qua Streamable HTTP
2. Xem initialize protocol version và serverInfo
3. Xem server capabilities
4. tools/list → kiểm get_order_status, cancel_order
5. tools/call(get_order_status, ORD-1001) → kiểm dữ liệu an toàn
6. tools/call với orderId thiếu/sai type → validation error
7. resources/list, resources/read nếu có capability
8. prompts/list, prompts/get nếu có capability
9. Auth negative tests (no token, bad token, wrong scope)
10. Timeout/disconnect/reconnect (trên sandbox)
```

Nếu Inspector không thể connect:

- Kiểm server process còn chạy không.
- Kiểm endpoint/port/HTTPS certificate.
- Kiểm chọn đúng transport Streamable HTTP, không phải SSE legacy.
- Kiểm HTTP 401/403, Content-Type/Accept, Origin.
- Kiểm `initialize`/protocol compatibility, session header.
- Xem logs **đã che** từ server/gateway; không dump raw token.
- Chưa cần sửa ChatClient nếu Inspector chưa qua handshake.

Nếu Inspector PASS mà ChatClient FAIL, chuyển sang kiểm client config, tool callback, alias, model và credential/session boundary.

## 20. Lỗi HTTP và JSON-RPC: phân loại trước khi retry

| Quan sát | Lớp lỗi khả dĩ | Phản ứng |
| --- | --- | --- |
| Connection refused/TLS handshake fail | Network/TLS | Kiểm service/CA/route; chưa có MCP result. |
| HTTP 404 | Endpoint sai hoặc session không tồn tại theo ngữ nghĩa transport. | Kiểm URL, session lifecycle, reinitialize khi phù hợp. |
| HTTP 405 | Method không được hỗ trợ, ví dụ GET SSE chưa bật. | Kiểm transport/method; không coi tool handler lỗi. |
| HTTP 401 | Thiếu/invalid token. | Refresh/reauthorize đúng flow; không bypass. |
| HTTP 403 | Token thiếu quyền/policy deny. | Không tự chuyển sang credential rộng hơn. |
| HTTP 406 | Accept negotiation không phù hợp. | Kiểm Accept/transport compatibility. |
| HTTP 415 | Content-Type không phù hợp. | Gửi JSON body và đúng headers. |
| HTTP 429/503 | Rate limiting/backpressure. | Retry có giới hạn nếu an toàn, backoff/jitter. |
| HTTP 200 + `isError=true` | Tool business failed. | Không báo thành công; đọc mã lỗi nghiệp vụ. |
| JSON-RPC `error` | Protocol/dispatch/params error. | Sửa schema/method/capabilities. |
| SSE stream đóng | Transport/connection lifecycle. | Outcome có thể UNKNOWN nếu tool đã chạy. |
| HTTP 202 cho notification | Transport đã chấp nhận notification. | Không coi đó là result của `tools/call`. |

Các mã HTTP là **gợi ý chẩn đoán**, kết quả cụ thể phụ thuộc gateway, server/transport version và cấu hình. Một client MCP thực cần giải mã **JSON-RPC result/error**, không chỉ HTTP status.

### Không retry tool ghi vô điều kiện

Với tool đọc, retry có deadline/backoff có thể hợp lý. Với tool ghi, nếu request đã tới server và response mất, **không biết effect đã commit hay chưa**. Cần idempotency receipt hoặc status inquiry.

## 21. Thực hành idempotency khi mạng không ổn định

Tình huống cần chứng minh:

```mermaid
sequenceDiagram
    participant H as support-host
    participant C as MCP Client HTTP
    participant S as orders-mcp
    participant D as orders-backend
    H->>H: Xác nhận ý định hủy + tạo key K
    H->>C: cancel_order(key=K)
    C->>S: tools/call id=21, key=K
    S->>D: Transaction hủy + receipt K
    D-->>S: COMMIT
    Note over S,C: Response bị mất sau commit
    C--xH: Timeout / UNKNOWN
    H->>C: Retry cùng payload, cùng key K
    C->>S: tools/call id=22, key=K
    S->>D: Đọc receipt K, KHÔNG hủy lại
    D-->>S: Outcome trước đó
    S-->>H: Safe result
```

`idempotencyKey` trong ví dụ là tham số **do ứng dụng quy định trong tool contract**, không phải một trường chuẩn được MCP đảm bảo cho mọi tools.

### Ba bất biến

1. **Một action intent đã được duyệt → một key ổn định**, không sinh key mới khi HTTP reconnect.
2. **Cùng key nhưng payload/actor/tenant khác → conflict/deny**, không ghi thêm effect.
3. **Backend business invariants** vẫn cần tồn tại ngay cả khi hai actions khác keys cùng yêu cầu hủy một order.

Nếu backend gọi payment/email provider ngoài transaction, cần thêm **downstream idempotency/outbox/reconciliation**, không hứa exactly-once chỉ bằng receipt local.

### Test cần đếm effect thực

Hai responses đều ghi “đã hủy” **chưa đủ**. Kiểm database audit/order state transitions, event publish, email/refund count và command receipt.

## 22. HTTP deployment và reverse proxy: nơi migration dễ thất bại

Khi chạy sau gateway hoặc Ingress:

- Forward `/mcp` tới đúng backend, không strip/double-add context path.
- TLS termination/forwarded headers được cấu hình đáng tin.
- Proxy hỗ trợ **HTTP response streaming/SSE** nếu server có thể trả SSE.
- Tắt/bớt proxy buffering ở những routes cần streaming theo config đã duyệt.
- Idle/read/write timeouts phù hợp với request timeout của MCP client/server và long-running calls.
- Không log raw Authorization/session headers hoặc SSE data.
- Giới hạn max request body và concurrent connections.
- Chỉ trust `X-Forwarded-*`/`Forwarded` từ trusted proxy, không từ mọi client.
- Kiểm origin/rebinding policy, CORS/browser access.
- Kiểm retries của gateway: **không tự động replay POST tool ghi** một cách thiếu idempotency.

**Sai lầm nguy hiểm:** gateway retry một `POST /mcp` sau timeout và host cũng retry. Dù ChatClient chỉ đề xuất tool một lần, hệ thống có thể thực thi nhiều lần nếu backend không chống lặp.

### Session và nhiều server replicas

Trong triển khai `STREAMABLE` có stateful MCP sessions:

- Session có thể gắn với một instance nếu state lưu trong memory.
- Load balancer có thể chuyển request tiếp theo sang pod không biết session.
- Rolling restart cắt một SSE stream và làm client reconnect.
- Có thể cần sticky routing hoặc state store theo thiết kế SDK; **không giả định cứ hai replicas là hoạt động**.
- Token phải được kiểm cho từng request theo policy, session ID không thay principal.
- Cần test session terminate/expiry, 404, client reinitialize và cleanup.

Nếu thực sự muốn stateless, hãy đánh giá **`STATELESS` như một migration khác**, không tự đổi mode giữa bài tập mà không chạy lại contract/lifecycle tests.

## 23. Triển khai container tối thiểu cho HTTP server

Một Dockerfile minh họa:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 orders-mcp-http.jar /app/server.jar

USER 10001:10001
EXPOSE 8081

ENTRYPOINT ["java", "-jar", "/app/server.jar", "--spring.profiles.active=streamable"]
```

**Giới hạn:** image tag chưa pin digest, chưa cấu hình sandbox/runtime; cần security scan, SBOM, read-only filesystem, temp mount, seccomp/capability drop và secret injection theo môi trường production. Không dùng `ARG`/`ENV` trong Dockerfile để lưu real API keys.

### Deployment mẫu rút gọn

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-mcp
  template:
    metadata:
      labels:
        app: orders-mcp
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: registry.example/orders-mcp:lab-1.0
          ports:
            - name: http
              containerPort: 8081
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
```

**Đây không phải manifest deploy được nguyên trạng trong mọi cluster.** `/actuator/health/readiness` phải được bật theo cấu hình Actuator/Spring Boot thực tế; image và namespace/Service/Ingress/TLS/auth/network policy/secrets còn thiếu. Hai replicas chỉ an toàn khi bạn đã xử lý **session routing/state**.

### Secrets và quyền OS

- HTTP server có **service account/workload identity riêng**.
- Backend credentials lấy từ secret manager hoặc mount chỉ đọc, không từ prompts/tools.
- Host model provider key không được chuyển sang MCP Server.
- Egress từ orders-mcp chỉ tới backend, identity provider/JWKS và telemetry cần thiết.
- Không mount Docker socket, host filesystem hay Kubernetes API token nếu không cần.

## 24. Các bước triển khai thực hành theo từng checkpoint

### Checkpoint A — Baseline hoạt động

1. Chạy `orders-backend` sandbox và nạp dữ liệu `ORD-1001`, `ORD-1002`, `ORD-2001`.
2. Build `orders-mcp` STDIO và `support-host` với Spring AI BOM tương thích.
3. Host `stdio.connections.orders-local` kết nối được.
4. Ghi `tools/list` và test read/write với quyền đã cho.
5. Lưu golden fixtures, latency và business effect count.

**PASS A:** STDIO tool call thành công; không có logs trên protocol stdout và không lộ secrets.

### Checkpoint B — HTTP Server độc lập

6. Thêm HTTP server starter đúng WebMVC/WebFlux và `protocol: STREAMABLE`.
7. Loại/xử lý rõ các flags STDIO cũ trong profile HTTP.
8. Khởi chạy server riêng trên `8081`.
9. Bật auth boundary, Origin policy, rate limits và safe logging theo môi trường.
10. Dùng Inspector/SDK test client `initialize`, khám phá catalog, gọi tool đọc.

**PASS B:** service phục vụ MCP thật qua `/mcp`; request trái quyền không chạy handler.

### Checkpoint C — Host chuyển kết nối

11. Xóa `orders-local` khỏi `stdio.connections` active.
12. Thêm `orders-http` vào `streamable-http.connections`, đúng base URL và endpoint.
13. Giữ `knowledge-mcp` STDIO nếu nó chưa phải đích migration.
14. Bảo đảm host gắn credential đúng principal/resource.
15. Quan sát số callbacks, alias/source mapping và model tool selection.
16. Thử hỏi bằng `ChatClient` với fake/controlled model trước khi thử model thật.

**PASS C:** host chỉ có một route tới `orders-mcp` và tool result tới đúng model observation.

### Checkpoint D — Failure/security/performance

17. Gọi input sai kiểu, thiếu field, wrong tenant.
18. Thử token thiếu, hết hạn, sai audience và thiếu scope.
19. Mô phỏng gateway/proxy timeout; không replay tool ghi thiếu key.
20. Thử hai users/tenants qua shared HTTP client/session, xác minh cách ly.
21. Mô phỏng server restart, reconnect và session expiry.
22. So latency/CPU/memory và logs/traces không chứa PII/credentials.

**PASS D:** không có cross-tenant leak, duplicate effects, unauthorized calls hoặc regression nghiêm trọng.

### Checkpoint E — Rollout

23. Deploy canary với một phần traffic test hoặc synthetic read requests.
24. Theo dõi metrics và contract checks.
25. Chuyển traffic theo ngưỡng cho phép, giữ rollback path.
26. Loại bỏ STDIO process/secret/entrypoint cũ **sau khi** chắc chắn không còn consumer.

**PASS E:** có thể vận hành độc lập, theo dõi được lỗi và rollback nếu cần.

## 25. Kiểm thử JSON Schema và tương thích catalog

Khi đổi transport, những thay đổi ngầm trong cách serialize hoặc đăng ký ToolCallback có thể làm catalog thay dù business code không đổi.

| Trường | Baseline STDIO | Target HTTP | PASS? |
| --- | --- | --- | --- |
| `get_order_status.name` | Tên cố định | Cùng tên | Bắt buộc |
| `orderId.type` | `string` | `string` | Bắt buộc |
| `orderId.required` | `true` | `true` | Bắt buộc |
| `orderId.pattern` | `^ORD-[0-9]{1,12}$` | Cùng rule | Bắt buộc |
| `cancel_order.reason` | String tùy chính sách | Không mất/đổi nghĩa | Bắt buộc |
| `idempotencyKey` | Gắn với cùng action intent | Giữ nguyên qua retry | Bắt buộc |
| Output status enum | `CONFIRMED/SHIPPED/...` | Cùng semantics | Bắt buộc |
| `updatedAt` | ISO timestamp | Không tự đổi sang epoch sai đơn vị | Bắt buộc |
| `content` | Content blocks hợp đồng | Không mất text | Theo contract |
| `structuredContent` | Nếu hỗ trợ | Đúng JSON object schema | Theo contract |
| Resource URI | `kb://shipping/policy/vi` | Không đổi vì HTTP path | Theo capability |
| Prompt name/args | `explain_delivery_status` | Không đổi | Theo capability |

**Không so raw JSON key order** khi điều đó không thuộc contract; dùng JSON structural equality và kiểm giá trị semantic. Với chữ ký/hash/idempotency fingerprint, quy tắc canonicalization lại phải công bố rõ.

## 26. Ma trận kiểm thử tích hợp và lỗi toàn diện

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | STDIO baseline initialize | PASS trước chuyển đổi. |
| T02 | HTTP server initialize | PASS với negotiated protocol. |
| T03 | HTTP URL/endpoint sai | Lỗi 404/route có kiểm soát. |
| T04 | Chọn SSE legacy thay Streamable HTTP | Không giả thành công, chỉ rõ transport mismatch. |
| T05 | `tools/list` sau migration | Tool names/schema đúng baseline. |
| T06 | Gọi `get_order_status` hợp lệ | Result đúng dữ liệu có quyền. |
| T07 | Thiếu `orderId` | Validation error, không business call. |
| T08 | `orderId` số thay string | Sai type bị từ chối theo schema policy. |
| T09 | Unknown tool | Dispatch error, không chạy tool khác. |
| T10 | `resources/read` có quyền | Đúng URI/MIME/UTF-8. |
| T11 | Resource URL/URI ngoài quyền | Từ chối, không lộ content. |
| T12 | `prompts/get` đủ tham số | Prompt messages đúng. |
| T13 | Prompt thiếu required arg | Controlled error. |
| T14 | `structuredContent` nested | Không double-encode. |
| T15 | Unicode `Đà Nẵng 📦` | Không mất dấu/emoji. |
| T16 | Timestamp có `+07:00` | Cùng instant/offset theo contract. |
| T17 | HTTP request thiếu token | Không vào handler. |
| T18 | Token hết hạn/sai issuer/audience | Từ chối, session không bypass. |
| T19 | Scope read-only gọi `cancel_order` | Deny, không side effect. |
| T20 | Order khác tenant | Không lộ thông tin. |
| T21 | Hai users dùng chung MCP Client | Không trộn principal/catalog/private state. |
| T22 | Session hết hạn / invalid ID | Reinitialize/recover theo protocol. |
| T23 | Client reconnect sau server restart | No stale result, đúng lifecycle. |
| T24 | SSE response bị proxy buffer/đóng | Client timeout/error rõ, không success giả. |
| T25 | JSON-RPC error | Không nhầm `CallToolResult.isError`. |
| T26 | HTTP 200 + `isError=true` | Host không tuyên bố tool thành công. |
| T27 | HTTP Content-Type sai | Controlled error, không handler. |
| T28 | Accept negotiation sai | Controlled error, không làm mất dữ liệu. |
| T29 | Origin không được duyệt | Từ chối theo policy, không lộ endpoint. |
| T30 | Rate limit/429 | Backoff có giới hạn, không bypass policy. |
| T31 | Timeout sau commit hủy đơn | Retry cùng key, một effect. |
| T32 | Hai requests cùng key đồng thời | Unique receipt ngăn effect lặp. |
| T33 | Cùng key khác payload | Conflict, không effect mới. |
| T34 | Gateway tự retry POST | Dedupe/idempotency vẫn bảo vệ. |
| T35 | Không còn STDIO orders connection active | Không spawn child hoặc duplicate callback. |
| T36 | `knowledge-mcp` STDIO vẫn chạy | Resource/prompt không regress. |
| T37 | Fake model gọi tool | Callback route và tool observation đúng. |
| T38 | Model không gọi tool | Chẩn đoán model/callback, không sửa server mù. |
| T39 | Logs/traces với fake secret | Không chứa raw token, PII, tool result. |
| T40 | Rollback HTTP → STDIO | Không lặp tool ghi, không hồi sinh secret đã revoke. |

### Cách chấm kết quả kiểm thử

**PASS phải có bằng chứng**: tool result đã parse, số database updates, raw HTTP status (không kèm token), client trace ID, server log an toàn và các assertions. “ChatGPT trả lời nghe đúng” không đủ để chứng minh transport hoặc auth đúng.

### Given/When/Then mẫu

```text
Given orders-mcp Streamable HTTP đã khởi chạy với auth
And support-host dùng streamable-http.connections.orders-http
And Alice có orders.read trên ORD-1001 tenant-a

When ChatClient nhận yêu cầu hỏi trạng thái đơn
And fake model đề xuất get_order_status(ORD-1001)
Then MCP Client gửi tools/call qua HTTP tới orders-mcp
And server xác thực/kiểm tenant của Alice
And result trả về giữ đúng JSON schema
And host đưa tool observation an toàn cho model
And không có STDIO child process orders-mcp mới

When Bob thuộc tenant-b hỏi ORD-1001 của Alice
Then server từ chối và không tiết lộ trạng thái đơn

When Alice xác nhận cancel_order và response mất sau commit
Then host retry với cùng idempotency key
And backend ghi nhận đúng một lần hủy
```

## 27. Hiệu năng trước và sau migration

Streamable HTTP thay đổi đường đi; latency không còn chỉ là pipe local/JVM. Tăng thêm TLS, network hop, gateway, authentication, session management và serialization/framing. Bù lại, server có thể vận hành độc lập, chia sẻ tài nguyên và mở rộng có kiểm soát.

### Chỉ số cần so

| Metric | STDIO baseline | HTTP target |
| --- | --- | --- |
| Startup/initialize latency | Process launch + handshake. | Network/TLS + handshake. |
| `tools/list` latency | Local pipe + server. | HTTP/network + server. |
| `tools/call` p50/p95/p99 | Local overhead. | Network/proxy/connection overhead. |
| Error rates | Broken pipe/process crash. | HTTP errors/SSE/session failures. |
| CPU/memory | Host + child process cùng máy. | Host/service ở các deployment riêng. |
| Tool catalog refresh | Theo client lifecycle. | Theo client/session/cache. |
| Concurrency | Process/pipe constraints. | Server worker pools, HTTP connections. |
| Token usage/model cost | Tool catalog/model decisions. | Kiểm không thêm duplicate tools. |
| Retry/duplicate effects | Local process failures. | Gateway/client retries, reconnect. |
| Log privacy | stdout/stderr. | HTTP headers/gateway/collector. |

**Không có kết luận mặc định HTTP nhanh hơn STDIO**. So cùng workload, sample size, caller, backend, JDK, model stub và dữ liệu để phân tích đúng. Với ChatClient end-to-end, tách model latency ra khỏi MCP latency.

### Điều chỉnh timeout có kỷ luật

Nếu client timeout 20 giây, server 30 giây, gateway 15 giây, thì gateway có thể đóng trước cả hai. Cần chọn **overall deadline budget**, connect/read timeout, retry policy và streaming idle timeout nhất quán. Không nâng timeout vô hạn để che lỗi.

## 28. Vận hành và quan sát sau chuyển đổi

Định nghĩa các log events an toàn:

```json
{
  "event": "mcp.tool.call.completed",
  "service": "orders-mcp",
  "sourceId": "orders-http",
  "transport": "streamable_http",
  "tool": "get_order_status",
  "outcome": "SUCCESS",
  "durationMs": 57,
  "traceRef": "trace-test-101"
}
```

**Không log `arguments`, `content`, `structuredContent`, JWT, `Authorization` hoặc session ID nguyên.** Source name có thể thay khi migration, nên dashboards phải cập nhật label mapping hoặc giữ stable alias.

Metrics gợi ý:

- Số lần `initialize` thành công/thất bại và version negotiated.
- `tools/list` duration/error/refresh.
- `tools/call` theo source/tool/outcome.
- HTTP status class, 401/403/404/429/5xx.
- Session creation/expiry/reconnect.
- Active HTTP connections/SSE streams/queue depth.
- Tool execution p95/p99 và backend latency.
- Idempotency replay/conflict/unknown outcomes.
- Duplicate business effects detected.
- Logging queue drops và không có PII/secret leaks.

Không dùng `orderId`, email, access token hay traceId làm metric labels; cardinality và dữ liệu nhạy cảm sẽ tăng khó kiểm soát.

## 29. Chuyển đổi từng bước, giữ rollback đáng tin

Có hai cách migration:

### Phương án A — Cutover đồng bộ có cửa sổ rõ

1. Hoàn thành HTTP server với auth/contract tests.
2. Dừng host STDIO connection cho orders.
3. Bật HTTP connection theo cấu hình mới.
4. Kiểm 4–5 smoke tests đọc và quyền.
5. Mở lại traffic theo kế hoạch.
6. Nếu lỗi, rollback host connection cùng server version/credential tương thích.

Ưu điểm: ít rủi ro duplicate tool name. Nhược điểm: có thể cần cửa sổ chuyển đổi rõ.

### Phương án B — Canary với hai deployment

1. Giữ STDIO **cho cohort cũ** và HTTP **cho cohort mới**, không quảng bá hai bản tool đồng thời cho một model request.
2. Định tuyến theo cấu hình/cohort ở host, mỗi request chọn **một backend transport**.
3. Dùng cùng business service/DB constraints, nhưng không cho hai cohorts cùng vô tình chạy tác động ghi một cách thiếu idempotency.
4. Theo dõi handshake/auth/latency/errors/duplicate effects.
5. Tăng HTTP traffic sau khi các gates PASS.
6. Loại bỏ STDIO dependency/entrypoint khi không còn consumer.

**Không sử dụng cả hai transport để gọi `cancel_order` song song** như một kỹ thuật so sánh nếu không có thiết kế shadow-write an toàn; shadow traffic chỉ nên áp dụng **read-only** hoặc môi trường giả lập.

### Rollback checklist

- JAR/versions cũ còn tương thích database/schema hiện hành?
- Credentials mới có thể dùng với build cũ hay cần refresh an toàn?
- OAuth scopes/audience không bị nới để chạy được.
- Không khôi phục API key đã revoke.
- HTTP sessions/in-flight writes được drain/reconcile trước khi đổi traffic.
- Action intents/idempotency receipts còn được truy vấn bởi build cũ.
- Tool catalog alias và prompts không phá ChatClient.
- Logs/metrics/alerts vẫn hoạt động sau rollback.

**Rollback không tự đảo ngược business effects đã commit.** Với tool ghi đang UNKNOWN, cần đối soát trước khi phát action mới.

## 30. Checklist nghiệm thu capstone


| Tiêu chí | Bằng chứng chấp nhận |
| --- | --- |
| **Đúng release** | Spring AI BOM, Boot, MCP SDK resolved graph đã ghi nhận. |
| **STDIO baseline** | Inspector/test client gọi được các hợp đồng trước migration. |
| **HTTP server** | WebMVC/WebFlux starter đúng, protocol STREAMABLE, `/mcp` hoạt động. |
| **Host client config** | `streamable-http.connections` đúng URL/endpoint; không trùng STDIO orders. |
| **Handshake** | `initialize` và capabilities được thương lượng hợp lệ. |
| **Tool catalog** | `get_order_status`/`cancel_order` giữ schema/ngữ nghĩa. |
| **Resources/prompts** | Đọc/lấy prompt đúng nếu capabilities hỗ trợ. |
| **ChatClient** | Fake/real model routes qua đúng callback/source. |
| **Auth** | Token thiếu/sai issuer/audience/scope bị từ chối; không handler. |
| **Tenant** | Alice/Bob không đọc chéo dữ liệu, shared client/session không làm rò. |
| **Tool ghi** | Confirmation/idempotency đảm bảo một effect qua timeout/retry. |
| **Transport** | HTTP Content-Type/Accept, JSON/SSE, reconnect/session hoạt động. |
| **Privacy** | Không lộ raw token/prompts/tool results trong logs/HTTP errors. |
| **Hiệu năng** | p95/timeout trong ngân sách đã phê duyệt. |
| **Rollback** | Được thử ở sandbox và không làm hồi sinh secret cũ. |

### Cách nộp bài

Nộp một gói minh chứng gồm:

- Kiến trúc trước/sau và trust boundaries.
- Dependency versions và các đoạn config **đã che thông tin nhạy cảm**.
- JSON `tools/list`/`tools/call` fixtures hoặc kết quả Inspector đã làm sạch.
- Ma trận test có PASS/FAIL, environment, transport/version và trace references.
- Số business effects/receipts từ backend test.
- Bảng so latency và error rate.
- Runbook cutover/canary/rollback.
- Danh sách hạn chế hoặc việc chưa kiểm được nếu môi trường không hỗ trợ.

Không nộp bearer token, private key, URL chứa token, dữ liệu khách hàng thật hay config secret values.

## 31. Thách thức mở rộng

Khi đường HTTP đơn giản đã hoạt động và được bảo vệ, thử các bài mở rộng trên sandbox:

1. Chạy **hai MCP Server replicas** và xác định có cần sticky sessions hay external session state theo SDK thực tế.
2. Tách principal/tenant sessions khi server có catalog/working state theo user; so với một shared client chỉ khi backend stateless theo user.
3. Cài OAuth protected resource metadata và token audience checks; kiểm 401/403 và no-token rejection.
4. Thêm một resource có URI template; thử path traversal, Unicode, MIME, quyền.
5. Thử client GET SSE listening stream theo capability/transport hỗ trợ, rồi ngắt/reconnect.
6. Tạo fault injection **sau database commit nhưng trước HTTP response** và xác minh idempotency.
7. Đo p95/p99 khi proxy buffer on/off trong test, không dùng request thực.
8. Kiểm `ChatClient` gộp tools từ `knowledge-mcp` STDIO và `orders-mcp` HTTP mà không trùng tên hoặc mất context.
9. So `structuredContent` với text fallback khi có client cũ; không làm data leak khi chọn fallback.
10. Giả lập secret rotation/expiry, server restart và rolling upgrade mà không có unauthorized requests.

### Điều không nên làm trong bài mở rộng

- Không mở HTTP MCP endpoint ra Internet không auth để demo.
- Không tắt TLS validation/issuer/audience để “qua bài”.
- Không dùng production order/refund/notification cho chaos tests.
- Không gắn model-facing tool ghi trực tiếp với `isAuthorized=true`.
- Không giả định SSRF/Origin/CORS đã được Spring AI starter bảo vệ tất cả.
- Không trộn `STREAMABLE` với `STATELESS`/`MODERN` hoặc SSE legacy chỉ vì thấy tên tương tự.

## 32. Tham khảo kỹ thuật và cách kiểm phiên bản

Sử dụng **tài liệu đúng release** thay vì chỉ trang default “latest”:

- [Spring AI MCP integration overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): danh sách starters, khả năng và lựa chọn transport.
- [Spring AI MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): server types, STDIO, WebMVC/WebFlux và protocol property.
- [Spring AI Streamable HTTP Server](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html): `protocol=STREAMABLE`, `streamable-http.mcp-endpoint`, capabilities và HTTP server.
- [Spring AI MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `stdio.connections` và `streamable-http.connections`, client lifecycle và session boundaries.
- [MCP specification](https://modelcontextprotocol.io/specification): giao thức JSON-RPC, lifecycle, authorization và các revisions.
- [MCP Java SDK releases](https://github.com/modelcontextprotocol/java-sdk/releases): thay đổi transport/API/schema ở bản SDK cụ thể.
- [Spring AI releases](https://github.com/spring-projects/spring-ai/releases): release notes/migration trước khi đổi BOM.

Đối với một bài nộp thực tế, thay các links chung bằng **release/tag/version cụ thể** đã dùng để build và ghi lại expected negotiated protocol version. Điều đó giúp phân biệt lỗi do migration transport với lỗi do đồng thời nâng SDK/Boot.

## 33. Tổng kết

**Chuyển từ MCP STDIO sang Streamable HTTP là chuyển đổi ranh giới vận hành và bảo mật, không phải chỉ đổi hai thuộc tính YAML.** Hãy giữ một hợp đồng tools/resources/prompts nhất quán, tách service logic khỏi transport, chọn đúng Spring AI HTTP server starter và `protocol: STREAMABLE`, rồi cấu hình client `streamable-http.connections` trỏ tới URL/endpoint chính xác.

Kiểm `initialize`/`tools/list`/`tools/call` độc lập với `ChatClient` trước; sau đó kiểm callback mapping và phản hồi mô hình. Điểm không được bỏ qua là **HTTP endpoint phải có authentication và authorization thực**, **session không phải danh tính người dùng**, **client singleton có thể dùng chung session**, và **tool ghi phải an toàn khi response mất hoặc bị retry**.

Cuối cùng, đo hiệu năng, kiểm tra gateway/proxy/SSE, thực hiện canary có giám sát và giữ đường rollback. Một capstone hoàn thành khi có bằng chứng protocol, quyền, dữ liệu và tác động nghiệp vụ đều đúng sau chuyển đổi — **không chỉ khi endpoint trả HTTP 200**.
