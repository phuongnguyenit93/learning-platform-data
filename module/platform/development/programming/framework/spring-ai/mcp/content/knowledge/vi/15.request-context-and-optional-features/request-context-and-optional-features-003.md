# Liên kết client handler với đúng tên kết nối

> **Chương:** Request context và tính năng MCP tùy chọn  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Khi một ứng dụng Spring AI kết nối **nhiều MCP Servers**, các client-side handlers nhận sự kiện/thao tác từ server phải được gắn vào **đúng kết nối đã đặt tên**. Bài tập trung vào `clients` của các annotation như `@McpElicitation`, `@McpProgress`, `@McpSampling`, `@McpLogging` và các handler báo thay đổi danh mục, đồng thời làm rõ giới hạn theo protocol revision, kiểu SYNC/ASYNC, request context, quyền và kiểm thử.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Xác định **connection name** trong `spring.ai.mcp.client.*.connections` và phân biệt nó với `spring.ai.mcp.client.name`, tên server từ MCP handshake, URL, Spring bean name và tên tool.
2. Dùng thuộc tính `clients` **bắt buộc** của annotation MCP Client để gắn handler vào một hoặc nhiều kết nối chính xác.
3. Biết các loại handler khác nhau xử lý **sampling, elicitation, progress, logging, tool/resource/prompt list changes** như thế nào.
4. Chọn handler đúng **legacy/modern protocol** và **SYNC/ASYNC**; không đăng ký callback không được hỗ trợ.
5. Giải thích vì sao request context/`ToolContext` không mặc nhiên theo handler khi dùng legacy session chung, và cách hiện đại gắn ngữ cảnh theo từng tool call.
6. Phân biệt annotation handlers với `McpClientCustomizer`, `ToolCallbackProvider` và logic trong `ChatClient`.
7. Chẩn đoán handler bị bỏ qua, đăng ký nhầm kết nối, kết nối sai danh tính, event không xuất hiện và dữ liệu bị chuyển nhầm sang tenant khác.
8. Thiết kế integration test có hai MCP connections và chứng minh **chỉ handler được chỉ định** nhận đúng loại sự kiện.

## 1. Bài toán: hai MCP Servers, hai loại nghiệp vụ

Một ứng dụng trợ lý dùng Spring AI có hai kết nối MCP:

- **`billing`**: MCP Server phục vụ tra cứu hóa đơn và đối soát thanh toán; có thể gửi logging/progress trên một kết nối **legacy**.
- **`tickets`**: MCP Server quản lý phiếu hỗ trợ; dùng **modern protocol** và có thể cần yêu cầu người dùng xác nhận thông tin bằng **elicitation**.

Người dùng yêu cầu:

> “Kiểm tra hóa đơn tháng này và tạo yêu cầu hỗ trợ nếu có khoản phí bất thường.”

Trong quá trình xử lý, hai server có thể phát những tương tác khác nhau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as ChatClient / Host
    participant B as MCP Client billing
    participant SB as Billing MCP Server
    participant T as MCP Client tickets
    participant ST as Tickets MCP Server
    H->>B: tools/call(check_invoice)
    B->>SB: MCP request
    SB-->>B: logging / progress
    B->>H: @McpLogging/@McpProgress(clients=billing)
    SB-->>B: CallToolResult
    B-->>H: Kết quả hóa đơn
    H->>T: tools/call(create_ticket)
    T->>ST: MCP request
    ST-->>T: input-required / cần xác nhận
    T->>H: @McpElicitation(clients=tickets)
    H->>U: Hỏi xác nhận
    U-->>H: Chấp thuận / từ chối
    H->>T: Kết quả elicitation
    T->>ST: Tiếp tục lời gọi theo modern protocol
    ST-->>T: Kết quả cuối
    T-->>H: Tool result
```

Nếu handler ghi log hóa đơn bị gắn vào `tickets`, hoặc form xác nhận phiếu hỗ trợ gắn nhầm vào `billing`, ứng dụng có thể không nhận event, hiển thị sai UI, hoặc tệ hơn là chuyển thông tin của một quy trình sang ngữ cảnh khác.

**Quy tắc trọng tâm:** Tên kết nối được xác định bởi **khóa cấu hình** (ví dụ `billing` và `tickets`). Spring AI dùng tên này để quyết định handler nào phục vụ kết nối nào.

## 2. Năm tên dễ nhầm nhưng không tương đương

Giả sử ứng dụng có cấu hình:

```yaml
spring:
  ai:
    mcp:
      client:
        name: support-console-client
        streamable-http:
          connections:
            billing:
              url: http://localhost:8091/mcp
            tickets:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
```

| Tên/định danh | Giá trị ví dụ | Nghĩa | Dùng cho `@McpProgress(clients=...)`? |
|---|---|---|---|
| **Connection name** | `billing` | Khóa dưới `connections` | **Có** |
| **Connection name** | `tickets` | Khóa thứ hai dưới `connections` | **Có** |
| Global MCP client name | `support-console-client` | Định danh ứng dụng MCP Client | **Không** |
| MCP Server advertised name | `billing-service` (server có thể tự công bố) | Danh tính được trao đổi trong giao thức | **Không** |
| HTTP URL/endpoint | `http://localhost:8091/mcp` | Địa chỉ transport | **Không** |
| Spring bean name | `billingHandlers` | Tên bean trong ApplicationContext | **Không** |
| MCP tool name | `check_invoice` | Thao tác gọi qua `tools/call` | **Không** |

Với `@McpElicitation(clients = "tickets")`, Spring AI tìm **connection key `tickets`** trong cấu hình, không tra URL hoặc tên công cụ.

Một thay đổi như đổi YAML key `tickets` thành `helpdesk` là **thay đổi liên kết handler**, dù server URL giữ nguyên. Cần cập nhật annotation, test và các thành phần khác dùng connection name; không chỉ đổi tên để “đẹp” trên dashboard.

### 2.1. Tên kết nối cần được coi là hợp đồng cấu hình

Nên dùng tên ổn định, biểu đạt miền nghiệp vụ:

```text
billing
tickets
policy-docs
local-files
```

Không nên dùng tên tự động thay theo mỗi lần chạy như `server-1` hoặc port số nếu mã nguồn annotation được deploy cố định. Nếu phải đổi key, cần xem đó là một thay đổi có ảnh hưởng tới dependency injection, handler matching, metrics và quyền.

### 2.2. String matching phải chính xác

`"tickets"` khác `"ticket"` hoặc `"Tickets"`. Không trông đợi framework sửa lỗi chính tả, suy đoán từ URL hoặc tự chuyển về chữ thường cho một handler. Dùng integration test/startup kiểm tra mapping thay vì chỉ nhìn annotation trong IDE.

## 3. Cấu hình hai connection với Spring AI MCP Client Starter

Ví dụ dưới đây có một kết nối legacy và một kết nối modern, dùng HTTP transport.

### 3.1. Maven dependency

```xml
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
```

Đây là **đoạn trích Maven**, không phải `pom.xml` đầy đủ. Cần khai báo version Spring AI thật, Spring Boot và Java phù hợp. Spring AI MCP annotations được tích hợp qua starter theo bản hỗ trợ; không tự trộn các dòng MCP Java SDK/annotation modules khác BOM.

Nếu dùng WebFlux transport, chọn `spring-ai-starter-mcp-client-webflux` theo kiến trúc, không đặt cả hai starters tùy tiện khi chưa xác minh auto-configuration.

### 3.2. YAML minh họa

```yaml
spring:
  application:
    name: support-console
  ai:
    mcp:
      client:
        enabled: true
        name: support-console-client
        version: 1.0.0
        type: SYNC
        request-timeout: 5s
        annotation-scanner:
          enabled: true
        streamable-http:
          connections:
            billing:
              url: http://localhost:8091/mcp
            tickets:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
              listen: true
```

Các điểm cần hiểu:

- `billing` và `tickets` là **hai connection names** mà handler `clients` phải tham chiếu.
- `billing` không khai báo `protocol` nên dùng **LEGACY** theo starter/version đang nói tới; URL trong ví dụ đã chỉ rõ endpoint legacy.
- `tickets` dùng **MODERN** theo MCP revision 2026-07-28 và được cấu hình `endpoint` riêng. Với modern, endpoint được nối vào base `url`, nên không viết `url=http://localhost:8092/mcp` đồng thời `endpoint=/mcp` nếu không muốn tạo đường dẫn trùng.
- `type: SYNC` áp dụng cho MCP Client starter ở ứng dụng này; không trộn SYNC và ASYNC clients trong cùng cấu hình starter chỉ vì hai connections khác nhau.
- `client-scope: PER_REQUEST` là cơ chế **modern**; không tự tạo session riêng cho mỗi user của legacy.
- `listen: true` giúp nhận **modern list-changed events** thông qua stream thích hợp; không làm cho sampling/logging legacy xuất hiện trên modern.
- `annotation-scanner.enabled` cho phép quét Spring beans có annotation MCP client handlers; các bản hiện hành có thể đã bật mặc định, nhưng vẫn phải xác minh auto-configuration ở startup.
- `request-timeout` giới hạn **một exchange MCP**, không thay thế timeout tổng của `ChatClient`/backend hoặc thời gian chờ người dùng xác nhận.

**Đối chiếu phiên bản:** Cách nối URL/endpoint và đặc tính modern/legacy có sự khác nhau giữa versions/transports. Hãy khóa BOM và xem startup logs/connection diagnostics trước khi kết luận một endpoint hoạt động.

### 3.3. Cùng cơ chế với stdio và SSE

Nếu một server chạy stdio:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            local-files:
              command: java
              args:
                - -jar
                - /opt/app/local-files-mcp.jar
```

Handler gắn vào **`local-files`**:

```java
@McpProgress(clients = "local-files")
public void onLocalFileProgress(ProgressNotification notification) {
    // ...
}
```

Với SSE hay transport được starter hỗ trợ, nguyên tắc tương tự: **khóa trực tiếp dưới `connections`** là tên nhận diện cho annotation. Lưu ý stdio thông thường chạy cùng quyền OS/process trong một môi trường tin cậy; không suy ra người dùng cuối được tách biệt theo session.

## 4. Handler là gì và không phải là gì?

**Client-side handler** là một method do ứng dụng MCP Client cung cấp để xử lý **server-initiated interactions** hoặc notifications: sampling, elicitation, progress, logging, thông báo danh mục thay đổi.

Nó không giống:

- **`@Tool`**: phương thức công bố **công cụ phía server**.
- **`@McpTool`** hoặc server resource/prompt handlers: đăng ký khả năng **phía MCP Server**.
- **`ToolCallbackProvider`**: cho `ChatClient` thấy những tools mà MCP Client khám phá từ servers.
- **`ChatClient` advisors**: tổ chức luồng model, tool loop và ngữ cảnh.
- **`McpClientCustomizer`**: tùy chỉnh cách tạo từng client/transport; có thể đăng ký handlers nhưng không phải annotation dispatcher.
- **HTTP controller**: endpoint inbound của ứng dụng, không phải cơ chế nhận server notifications.

Mô hình trách nhiệm:

```mermaid
flowchart LR
    C["Spring AI ChatClient"] --> T["ToolCallbackProvider"]
    T --> M["MCP Client / connection: tickets"]
    M <-->|"tools/call"| S["Tickets MCP Server"]
    S -->|"elicitation / progress"| M
    M --> D["@McpElicitation(clients=tickets)<br/>@McpProgress(clients=tickets)"]
    D --> U["UI / Policy service / Audit"]
```

Một MCP Server có thể **không bao giờ** phát yêu cầu elicitation, ngay cả khi client đã đăng ký handler. Việc handler tồn tại chỉ là **khả năng**, không phải một lời gọi sẽ xảy ra tự động.

## 5. Những annotation client handlers được hỗ trợ

Spring AI MCP Client Annotations cung cấp các annotation sau trong những phiên bản hỗ trợ:

| Annotation | Dạng sự kiện/ yêu cầu | Hướng | Gợi ý triển khai |
|---|---|---|---|
| `@McpLogging` | Structured logging từ server | Server → Client | Log đã làm sạch, lọc mức độ, không lộ bí mật |
| `@McpSampling` | Server yêu cầu client thực hiện model sampling | Server → Client → Server | Host kiểm soát model, quota, dữ liệu và quyền |
| `@McpElicitation` | Server cần input/xác nhận từ người dùng | Server ⇄ Client | Form, quyền, xác nhận, có thể decline/cancel |
| `@McpProgress` | Thông báo tiến độ công việc | Server → Client | Correlation theo tool/request, không tự xem là thành công |
| `@McpToolListChanged` | Danh mục tools thay đổi | Server → Client | Làm mới tool catalog/callbacks theo scope |
| `@McpResourceListChanged` | Danh mục resources thay đổi | Server → Client | Invalidate/re-read catalog phù hợp |
| `@McpPromptListChanged` | Danh mục prompts thay đổi | Server → Client | Làm mới UI/template cache đúng scope |

Tất cả client handler annotations trong tài liệu Spring AI hiện hành **cần khai báo `clients`**, ví dụ:

```java
@McpLogging(clients = "billing")
@McpProgress(clients = "billing")
@McpElicitation(clients = "tickets")
@McpToolListChanged(clients = {"billing", "tickets"})
```

Bốn dòng trên chỉ để **minh họa giá trị attribute**, không phải bốn annotation đặt cùng trên một method. Mỗi method phải có chữ ký phù hợp với loại event.

### 5.1. Một handler, một kết nối

```java
@McpLogging(clients = "billing")
public void onBillingLog(LoggingMessageNotification notification) {
    // Chỉ nhận logging từ connection "billing".
}
```

### 5.2. Một handler, nhiều kết nối

```java
@McpToolListChanged(clients = {"billing", "tickets"})
public void onSharedCatalogChange(List<McpSchema.Tool> tools) {
    // Logic thật sự an toàn và phù hợp cho cả hai connections.
}
```

Dùng nhiều tên khi handler có **chính sách giống nhau** và không cần biết riêng nguồn nào vừa gửi event. Nếu logic cần audit theo server hoặc phân quyền/tenant, dùng **hai handler methods** gắn từng connection để tránh xử lý nhầm.

### 5.3. Không coi `clients` là wildcard

Không mặc định `clients = "*"` hoặc bỏ `clients` sẽ tự đăng ký cho tất cả connections. Tài liệu Spring AI yêu cầu chỉ rõ tên kết nối. Khi có kết nối mới, phải chủ đích thêm tên vào annotation hoặc cấu hình handler bằng cơ chế customizer có kiểm soát.

## 6. Code mẫu: gắn handlers riêng cho billing và tickets

Ví dụ Spring beans sau thể hiện **routing theo tên connection**. Imports được lược bớt để tập trung vào cấu trúc; dùng kiểu MCP SDK/annotations theo BOM đã khóa.

### 6.1. Billing: logging và progress

```java
package com.example.support.mcp;

import org.springframework.stereotype.Component;
// Import @McpLogging, @McpProgress và schema types từ phiên bản SDK.

@Component
public class BillingClientHandlers {

    private final BillingEventSink sink;

    public BillingClientHandlers(BillingEventSink sink) {
        this.sink = sink;
    }

    @McpLogging(clients = "billing")
    public void logBilling(LoggingMessageNotification notification) {
        // "data" là nội dung server cung cấp, có thể nhạy cảm.
        sink.recordLevelAndCode(
            notification.level(), notification.logger());
    }

    @McpProgress(clients = "billing")
    public void progressBilling(ProgressNotification notification) {
        sink.updateProgress(
            notification.progressToken(),
            notification.progress(),
            notification.total());
    }
}
```

`BillingEventSink` là abstraction của ứng dụng, chưa phải Spring AI built-in. Hàm `recordLevelAndCode` trong ví dụ cố ý không ghi raw `notification.data()`. Điều kiện an toàn phải được áp thêm ở tầng sink, tùy người dùng/tenant và mức độ nhạy cảm của nghiệp vụ.

Không khẳng định `notification.progress()` luôn là tỉ lệ từ 0 đến 1. Tùy event, `progress` là một giá trị so với `total`; phải tính phần trăm nếu có total hợp lệ, không hiển thị 200% vì hiểu nhầm đơn vị.

### 6.2. Tickets: elicitation và progress

```java
package com.example.support.mcp;

import org.springframework.stereotype.Component;
// Import @McpElicitation, @McpProgress,
// ElicitRequest/ElicitResult, ProgressNotification.

@Component
public class TicketClientHandlers {

    private final TicketConsentService consent;

    public TicketClientHandlers(TicketConsentService consent) {
        this.consent = consent;
    }

    @McpElicitation(clients = "tickets")
    public ElicitResult askTicketConsent(ElicitRequest request) {
        // Trong production cần danh tính và ngữ cảnh lời gọi đã xác thực.
        // Ví dụ bảo thủ: nếu không kiểm chứng được user, luôn từ chối.
        return new ElicitResult(ElicitResult.Action.DECLINE, null);
    }

    @McpProgress(clients = "tickets")
    public void onTicketProgress(ProgressNotification notification) {
        consent.recordNonSensitiveProgress(
            notification.progressToken(), notification.progress());
    }
}
```

Đây là **ví dụ handler registration an toàn tối thiểu**, chưa phải UI duyệt phiếu hoàn chỉnh. Để thực sự hỏi người dùng cần xác định ai đang tương tác, thời hạn chờ, nội dung được hiển thị, thao tác được xác nhận và validation khi nhận input; không tự gán `ACCEPT`.

**Phân biệt:** `@McpElicitation` nhận một yêu cầu lấy input; `@McpProgress` nhận thông báo một chiều, không tự tạo thành công cuối cùng của `tools/call`.

## 7. Tại sao phải dùng đúng connection key, không phải server name?

Một MCP Server có thể công bố metadata:

```json
{
  "serverInfo": {
    "name": "ticket-service",
    "version": "2.0.0"
  }
}
```

Ứng dụng vẫn có thể cấu hình connection key là `tickets`, hoặc nhiều connections trỏ tới **cùng một server product** với authentication khác nhau:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets-staff:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
            tickets-customer:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
```

Hai kết nối này cùng host/endpoint nhưng **không nên mặc định cùng chính sách**:

```java
@McpElicitation(clients = "tickets-staff")
public ElicitResult askStaff(ElicitRequest request) {
    // Quy trình dành cho nhân viên, luôn kiểm tra quyền.
    return new ElicitResult(ElicitResult.Action.DECLINE, null);
}

@McpElicitation(clients = "tickets-customer")
public ElicitResult askCustomer(ElicitRequest request) {
    // Quy trình riêng cho khách, không dùng quyền của nhân viên.
    return new ElicitResult(ElicitResult.Action.DECLINE, null);
}
```

Như vậy **connection name là khóa liên kết cấu hình**, không phải bằng chứng rằng quyền đã được tách. Cần xác minh credential, `client-scope`, request context và server ACL thực sự khác nhau. Cùng transport, cùng token hoặc cùng cache vẫn có thể làm lộ chéo quyền.

## 8. So sánh legacy và modern cho từng handler

Spring AI 2.1 và MCP Java SDK tương ứng hỗ trợ cả **legacy** lẫn **modern MCP 2026-07-28**, nhưng **không phải handler nào cũng chạy ở hai phía**.

| Handler | Legacy connections | Modern connections |
|---|---|---|
| `@McpLogging` | Có thể nhận server logging khi hỗ trợ/đàm phán capability | **Không được gọi**; modern client không hỗ trợ logging |
| `@McpSampling` | Có thể xử lý server-initiated sampling | **Không được gọi**; modern client không hỗ trợ sampling |
| `@McpElicitation` | Server-initiated request trong lifecycle legacy | Được dùng cho per-tool-call input-required/multi-round-trip |
| `@McpProgress` | Nhận progress notifications theo request/progress token | Được dùng cho progress theo từng tool call |
| `@McpToolListChanged` | Thông báo theo capability/lifecycle legacy | Khi kết nối bật `listen=true`, nếu server thông báo |
| `@McpResourceListChanged` | Tương tự theo capability | Khi `listen=true` và server hỗ trợ |
| `@McpPromptListChanged` | Tương tự theo capability | Khi `listen=true` và server hỗ trợ |

**Đây là khác biệt quan trọng:** Gắn `@McpSampling(clients = "tickets")` vào một modern connection không biến modern thành legacy. Spring AI có thể cảnh báo ở startup về handler không thể phục vụ connection đó; đừng “sửa” bằng cách đổi tên khách quan thành server name.

### 8.1. Legacy session có thể được chia sẻ giữa nhiều user

Trong Spring AI legacy client starter, một connection bean thường dùng **một MCP client/session** được tạo lúc startup. Các server-initiated interactions như sampling và elicitation có thể đến qua stream chia sẻ **mà không có attribution người dùng cuối**.

Vì vậy không an toàn khi trong handler làm:

```java
// Anti-pattern: không đảm bảo đúng user trong shared legacy session.
String actor = SecurityContextHolder.getContext()
        .getAuthentication().getName();
approveFor(actor);
```

Đoạn trên có thể chạy ở thread khác, không có request context, hoặc dùng identity không liên quan tới tool call khiến server phát yêu cầu. Nếu cần gắn elicitation/sampling với đúng user/tenant theo legacy, cần **vòng đời client/session tách biệt** hoặc cơ chế correlation đã được thiết kế và kiểm chứng; không xem session chung là per-user boundary.

### 8.2. Modern stateless không có `initialize` session

Trong modern MCP, client có thể được tạo theo từng request/actor và server trả `input-required` khi cần thêm input, sau đó client tiếp tục call với kết quả elicitation. Các handler `@McpElicitation`/`@McpProgress` có thể được đặt **cho từng tool call**, nên dễ gắn `ToolContext` hơn; điều này vẫn đòi identity được truyền và kiểm tra đúng.

## 9. Modern `@McpElicitation` và `ToolContext` theo từng tool call

Spring AI hiện hỗ trợ method handler modern nhận thêm `ToolContext`. Khi `ChatClient` gọi tool qua MCP callback, host có thể cấp context:

```java
// Spring AI host: cấp context cho tool call.
var response = chatClient.prompt()
    .user("Tạo phiếu hỗ trợ cho đơn DH-42")
    .toolContext(java.util.Map.of(
        "user", authenticatedActorId,
        "tenant", tenantId
    ))
    .call()
    .content();
```

Trong handler modern:

```java
@Component
public class TicketConsentHandlers {
    private final ConsentUi ui;

    public TicketConsentHandlers(ConsentUi ui) {
        this.ui = ui;
    }

    @McpElicitation(clients = "tickets")
    public ElicitResult confirm(
            ElicitFormRequest request,
            ToolContext toolContext
    ) {
        if (toolContext == null) {
            return ElicitResult.decline();
        }

        Object actor = toolContext.getContext().get("user");
        if (!(actor instanceof String user) || user.isBlank()) {
            return ElicitResult.decline();
        }

        boolean agreed = ui.askUser(user, request.message());
        return agreed
            ? ElicitResult.accept(
                java.util.Map.of("confirmed", true))
            : ElicitResult.decline();
    }
}
```

Mẫu theo API modern/legacy interop trong tài liệu Spring AI 2.1: `ElicitFormRequest` là request biểu mẫu, handler nhận `ToolContext`. Imports, helper `ConsentUi` và cách kiểm tra actor phải được hiện thực theo release, hạ tầng auth và luồng UI của ứng dụng.

**Hai điểm rất quan trọng:**

1. `ToolContext` có thể **`null`** nếu request **không phải tool call do Spring AI thực hiện**, ví dụ modern client được gọi trực tiếp bằng SDK; với legacy handler cũng không có mapping per-tool-call tương đương.
2. Entries của `ToolContext` có thể được chuyển sang `_meta` của `tools/call` gửi đến MCP Server theo converter mặc định. **Không đặt token, secret hoặc thông tin riêng tư** vào `ToolContext` nếu chưa quyết định server có được thấy không. Có thể cung cấp `ToolContextToMcpMetaConverter.noOp()` hoặc converter tùy biến để giảm dữ liệu gửi đi, nhưng cần kiểm tra rằng các chức năng như progress correlation vẫn hoạt động đúng.

### 9.1. Đừng chỉ tin `toolContext.get("user")` như bằng chứng xác thực

`ToolContext` là **dữ liệu điều phối do host cung cấp**, không mặc nhiên là principal do security framework xác thực. Trong ứng dụng production:

- Xây context từ **authenticated request principal**, không từ đoạn văn của model.
- Gắn request/operation ID để xác nhận đúng luồng.
- Cân nhắc dùng key nội bộ/session ID tới một store được cấp quyền thay vì gửi user/tenant info trực tiếp cho server.
- Tại server, **authorization vẫn phải làm độc lập** theo bearer credentials, actor và resource.
- Handler không tự `ACCEPT` một thao tác ghi chỉ vì đã nhận được user string.

### 9.2. Thread và thời gian thực thi

Trên modern SYNC, elicitation handler có thể chạy ở thread đang thực thi tool, còn progress handler có thể chạy ở thread khác. Không dựa vào ThreadLocal không được propagate, không khóa thread bất tận khi chờ người dùng; cần timeout, cancellation và trạng thái rõ ràng.

## 10. Chữ ký handler khi `type=SYNC` và `type=ASYNC`

Spring AI MCP Client starter yêu cầu chọn `type=SYNC` hoặc `type=ASYNC` nhất quán. Handler cũng phải phù hợp model thực thi:

| Kiểu starter | Elicitation handler | Progress/list-change/logging handler | Ghi chú |
|---|---|---|---|
| `SYNC` | Trả `ElicitResult`/kiểu tương ứng | Thường `void` | Có thể chặn thread; cần deadline |
| `ASYNC` | Trả `Mono<ElicitResult>` hoặc `Mono<StructuredElicitResult<...>>` | `Mono<Void>` | Phải hoàn tất Publisher, không chặn event loop |

Ví dụ async minimal, với server modern:

```java
@Component
public class AsyncTicketHandlers {

    @McpProgress(clients = "tickets")
    public reactor.core.publisher.Mono<Void> progress(
            ProgressNotification notification
    ) {
        return reactor.core.publisher.Mono.fromRunnable(
            () -> recordProgressSafely(notification));
    }

    @McpElicitation(clients = "tickets")
    public reactor.core.publisher.Mono<ElicitResult> confirm(
            ElicitRequest request,
            ToolContext toolContext
    ) {
        return askUserAsync(request, toolContext)
            .timeout(java.time.Duration.ofSeconds(30))
            .onErrorReturn(
                new ElicitResult(ElicitResult.Action.CANCEL, null));
    }
}
```

`recordProgressSafely` và `askUserAsync` là helpers do ứng dụng triển khai. Trong real code, dùng **đúng kiểu request/result mà bản SDK hỗ trợ** (có thể dùng `StructuredElicitResult` cho form). Không tạo cả `AsyncTicketHandlers` và `TicketConsentHandlers` SYNC gắn cùng `tickets` trong một app nếu việc đăng ký trùng làm mơ hồ handler.

### 10.1. Handler ASYNC không tự làm I/O blocking thành non-blocking

Một `Mono.fromCallable(() -> blockingDatabaseCall())` chạy ngay trên event loop vẫn có thể chặn. Nếu buộc gọi thư viện blocking, offload sang scheduler thích hợp, với timeout và kiểm soát tải. Hãy kiểm tra truyền identity/context qua scheduler, đặc biệt khi dùng `ToolContext` và reactive security.

### 10.2. Phân biệt hai loại lỗi

- **Handler không khớp signature/type:** có thể bị scanner bỏ qua hoặc startup cảnh báo; server không được đáp ứng.
- **Handler đã chạy nhưng thất bại:** exception/Mono error dẫn tới lỗi trong MCP flow; cần phân loại và trả fallback an toàn, không tự chuyển lỗi thành xác nhận thành công.

## 11. Sự ưu tiên giữa annotation handlers và client customizers

Spring AI hỗ trợ cấu hình bằng **MCP client annotations** và bằng các bean tùy biến tạo client/transport. Hai hướng này có thể cùng tồn tại, nhưng phải hiểu thứ tự:

1. Với các tool calls của một **modern connection**, handler annotation có `clients` khớp connection **được ưu tiên** so với handler đặt bằng `McpClientCustomizer<McpClient.SyncBuilder>` cho cùng loại callback.
2. Modern `SyncModernMcpToolCallCustomizer` có thể được áp dụng **sau** khi annotated handlers được set cho tool call; customizer theo tool-call **có thể thay thế** handler theo quyết định ứng dụng.
3. Với `type=ASYNC`, có các counterparts như `McpClientCustomizer<McpClient.AsyncBuilder>` và `AsyncModernMcpToolCallCustomizer`.
4. Cần kiểm tra thứ tự customizers, client scope và source code/tài liệu đúng BOM khi có nhiều bean cùng chỉnh một handler.

**Không có nghĩa “annotation luôn thắng mọi customizer trong mọi version”.** Quy tắc trên được mô tả cho đường modern tool-call ở Spring AI 2.1. Với legacy, kiểm tra rõ builder/spec và cơ chế registration theo phiên bản.

### 11.1. Customizer cũng nhận connection name

Ví dụ từ API modern cho timeout theo connection:

```java
@Bean
McpClientCustomizer<HttpClientMcpTransport.Builder>
    connectionTimeouts() {

    return (connectionName, builder) -> {
        if ("billing".equals(connectionName)) {
            builder.connectTimeout(Duration.ofSeconds(2));
        } else if ("tickets".equals(connectionName)) {
            builder.connectTimeout(Duration.ofSeconds(5));
        }
    };
}
```

Đây là **transport customization**, không đăng ký `@McpElicitation`. Tên `connectionName` cũng phải khớp khóa `billing`/`tickets`, minh họa vì sao naming nhất quán có ích trong cả annotations và customizers.

### 11.2. Khi nào nên dùng annotation?

Dùng annotations cho handler ổn định được quản lý bằng Spring bean:

- Logging/cập nhật progress theo chức năng.
- Elicitation theo use case đã xác định.
- List-change handlers theo connection.
- Một handler chung cho nhiều connections có cùng chính sách.

Dùng customizer khi cần tác động sâu hơn tới client/transport, per-request transport context, timeout, hoặc khi handler được quyết định động theo tool/actor. Không dùng customizer để né yêu cầu xác thực và kiểm tra quyền.

## 12. List-change handlers: nhận đúng nguồn và cập nhật cache đúng cách

Các annotation sau thường dùng để nghe thay đổi danh mục:

```java
@McpToolListChanged(clients = "billing")
public void onBillingTools(List<McpSchema.Tool> tools) {
    billingCatalog.markDirtyOrRefresh(tools);
}

@McpResourceListChanged(clients = "policy-docs")
public void onPolicyResources(
        List<McpSchema.Resource> resources) {
    policyCache.invalidateCatalog();
}

@McpPromptListChanged(clients = "tickets")
public void onTicketPrompts(List<McpSchema.Prompt> prompts) {
    ticketPromptCache.markStale();
}
```

`billingCatalog`, `policyCache`, `ticketPromptCache` là abstractions do ứng dụng tự viết; không có sẵn trong Spring AI. `policy-docs` trong ví dụ phải **thực sự được khai báo là connection** mới hợp lệ; nếu ứng dụng chỉ có `billing`/`tickets` thì thay bằng tên có thật hoặc thêm connection tương ứng. Những ví dụ này minh họa tác vụ và isolation, không phải một class có thể chạy ngay.

### 12.1. Đừng nhầm notification với nội dung bản mới

Một thông báo thay đổi danh sách **không bảo đảm** payload luôn chứa nội dung đầy đủ hoặc quyền đã được đồng bộ. Cần:

- Xác minh server/revision hỗ trợ event tương ứng.
- Làm mới `tools/list`, `resources/list` hoặc `prompts/list` nếu contract yêu cầu.
- Áp cache key theo **connection + actor/tenant + capability + version**.
- Không thay đổi catalog của `tickets` khi nhận event từ `billing`.
- Chống race khi event đến sau một refresh mới hơn.
- Đặt timeout cho reactive handler; một `Mono` không hoàn tất có thể chặn việc xử lý các event tiếp theo trên modern listen stream.

### 12.2. Modern cần `listen=true`

Ví dụ:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
              listen: true
```

`listen=true` mở kênh nhận thông báo thay đổi danh sách khi có hỗ trợ; nếu không bật, đừng chờ `@McpToolListChanged(clients="tickets")` tự được gọi chỉ vì server cập nhật tools. Server cũng phải thực sự phát notification theo giao thức. Các modern connections tạo từ cơ chế tùy biến đặc biệt có thể có quy tắc listen khác.

## 13. Logging handler: dữ liệu server có thể không đáng tin

Với connection legacy có logging support:

```java
@McpLogging(clients = "billing")
public void onBillingLog(LoggingMessageNotification notice) {
    audit.recordMcpEvent(
        "billing",
        notice.level(),
        sanitizeCode(notice.logger())
    );
}
```

Những dữ liệu từ `notice.data()`, `notice.logger()` hoặc `notice.message` có thể chứa PII, token, URL nội bộ, stack trace hay text do tool thao tác với dữ liệu không đáng tin tạo ra. Không log raw vào dashboard chung, không đẩy server logging thành **system instructions** cho `ChatClient`.

Không dùng log message “thành công” thay thế `CallToolResult` để xác nhận một giao dịch. Logging là thông tin quan sát, không phải cam kết nghiệp vụ.

**Modern note:** Spring AI modern client **không gọi** `@McpLogging`; nếu muốn audit modern, đo outbound/inbound requests và tool results thông qua observability/transport controls phù hợp, không tạo một annotation logging kỳ vọng sẽ chạy.

## 14. Sampling handler: client kiểm soát model, không phải server

Với legacy protocol, server có thể yêu cầu client hỗ trợ LLM sampling. Một handler:

```java
@McpSampling(clients = "billing")
public CreateMessageResult onSampling(CreateMessageRequest request) {
    // Kiểm tra: server nguồn có được phép yêu cầu sampling không?
    // Kiểm tra: nội dung, mô hình, token budget, user và business policy.
    // Trả kết quả phù hợp hoặc từ chối theo API/contract đang dùng.
    return generateOnlyAfterApproval(request);
}
```

`generateOnlyAfterApproval` là hàm của ứng dụng, không phải API Spring AI có sẵn. Không tự động gọi model với mọi request server gửi tới chỉ vì annotation đã được đăng ký.

Checklist cho sampling:

- Xác minh connection `billing` nằm trong allowlist sampling.
- Giới hạn model và số token, deadline, chi phí.
- Kiểm tra nội dung chứa thông tin nhạy cảm và prompt injection.
- Xác định user/tenant có quyền ủy quyền model request hay không.
- Không để server tuỳ ý đổi policy hoặc sử dụng credential model của client ngoài hạn mức.
- Với legacy session chia sẻ, xử lý vấn đề **không có per-user attribution**; nếu không giải quyết được, từ chối hoặc không công bố sampling.

**Modern note:** Sampling qua `@McpSampling` **không được hỗ trợ** trên modern connection theo tài liệu Spring AI 2.1. Đừng âm thầm dùng handler legacy cho `protocol: MODERN` rồi cho rằng server đã được cấp model access.

## 15. Elicitation handler: đúng người, đúng hành động và xác nhận

Elicitation yêu cầu host/user cung cấp thêm input khi server cần tiếp tục một thao tác. Có hai kiểu tình huống quan trọng:

1. **Form elicitation**: cần vài trường dữ liệu/checkbox xác nhận.
2. **URL elicitation**: yêu cầu người dùng truy cập URL theo flow được giao thức hỗ trợ; đặc biệt phải kiểm tra redirect, phishing và nguồn server.

Với modern, Spring AI có thể đăng ký một handler cho form và một handler cho URL theo **request types phân biệt**. Một handler nhận dạng `ElicitRequest` tổng quát có thể chiếm cả hai trường hợp, nên theo tài liệu modern nó phải là handler elicitation duy nhất cho các connections mà nó gắn.

### 15.1. Chữ ký request cần khớp schema revision

Theo tài liệu Spring AI:

- Một handler dùng kiểu **legacy `McpSchema.ElicitRequest`** có thể phục vụ modern **form**, nhưng có giới hạn với modern **URL elicitation** do khác schema (`elicitationId`).
- Muốn xử lý URL elicitation của modern, nhận kiểu modern `ElicitUrlRequest` hoặc modern `ElicitRequest` tương ứng.
- Nếu handler không thể phục vụ connection đã khai báo, Spring AI có thể cảnh báo ở startup.

Đừng chỉ đổi package import để “chạy được”. Hãy xác định loại elicitation mà server thực sự yêu cầu và viết test với request tương ứng.

### 15.2. Không bao giờ tự ACCEPT nếu chưa xác minh

```java
@McpElicitation(clients = "tickets")
public ElicitResult confirm(ElicitFormRequest request,
                           ToolContext context) {
    if (context == null || !authorizedForPrompt(context, request)) {
        return ElicitResult.decline();
    }
    return askActualUserAndValidateReply(context, request);
}
```

Đây là **pseudo-code về policy**: `authorizedForPrompt` và `askActualUserAndValidateReply` phải do ứng dụng hiện thực. Việc mô hình “muốn” tạo ticket hoặc server “yêu cầu” confirmation **không tương đương** người dùng đã chấp thuận.

### 15.3. Timeout và input lặp

Một modern tool call có thể lặp qua nhiều lần yêu cầu bổ sung input trước khi hoàn tất. Host cần:

- Giới hạn số vòng elicitation, total deadline và payload size.
- Không hỏi lại vô hạn cùng form.
- Phân biệt **ACCEPT**, **DECLINE**, **CANCEL** đúng semantics.
- Kiểm soát quyền ở mỗi lần tiếp tục tool, không chỉ lần đầu.
- Ghi operation ID; với tool ghi, phải xử lý idempotency để tránh tác dụng phụ lặp.

## 16. Progress handler: liên kết đúng yêu cầu đang chạy

Progress không phải chỉ để hiển thị “đã được 80%”. Một host nhiều users cần biết event thuộc **operation nào**.

```text
Connection = billing
  progressToken = R-101 → yêu cầu đối soát hóa đơn của user A
  progressToken = R-102 → yêu cầu hóa đơn của user B

Connection = tickets
  progressToken = R-201 → yêu cầu tạo ticket của user C
```

Một correlation key nên chứa **connection name + progress token + request/operation context**. Dùng chỉ `progressToken` có thể đụng nếu server khác nhau dùng cùng chuỗi hoặc token có vòng đời trùng. Không tạo một global “last active user” rồi gán mọi progress event cho người đó.

Ví dụ policy sink:

```java
record ProgressKey(String connectionName, String token) {}

void acceptBillingProgress(ProgressNotification notification) {
    ProgressKey key = new ProgressKey(
        "billing", notification.progressToken());

    // Lookup operation đã được xác thực/tạo bởi host.
    // Nếu không tồn tại hoặc đã hết hạn, bỏ qua an toàn.
    operationProgressStore.recordIfAuthorized(
        key, notification.progress(), notification.total());
}
```

Tất cả classes/methods `operationProgressStore` là thiết kế của ứng dụng. Không đưa raw progress messages vào prompt như chỉ thị. Với modern, có thể dùng `ToolContext` để correlation per-call khi handler hỗ trợ, nhưng chỉ khi host đã cấp/kiểm tra context đúng.

### 16.1. Khi thiếu total

Không tự chia `progress / total` khi `total` null hoặc bằng 0. Có thể hiển thị “đang xử lý” kèm số bước đã hoàn tất mà không tính phần trăm, hoặc dùng thông điệp được chuẩn hóa sau khi lọc dữ liệu nhạy cảm.

## 17. Spring request context: handler không nhất thiết chạy trong HTTP request thread

Trong Spring Boot, programmer thường dựa vào `SecurityContextHolder`, `RequestContextHolder` hoặc ThreadLocal để đọc user hiện tại. Điều đó **không bảo đảm** khi callback đến từ một MCP Server:

- Legacy server notifications có thể chạy trên shared connection thread/scheduler.
- Modern progress handler có thể chạy trên thread khác với caller.
- ASYNC handler có thể chạy trong Reactor scheduler khi đã đổi ngữ cảnh.
- Session MCP legacy không phải session HTTP của một người dùng cuối.
- Modern `client-scope=PER_REQUEST` tạo client theo request giải quyết tools, nhưng vẫn cần cung cấp identity/context đúng khi thực hiện tool call.

**Sai lầm nghiêm trọng:** dùng danh tính của “request HTTP gần nhất” để xử lý elicitation đang chờ từ một MCP Server. Trong hệ thống nhiều tenants, điều này có thể chuyển câu hỏi xác nhận của user A sang user B.

### 17.1. Cách thiết kế an toàn hơn

1. Xác thực user tại inbound API của host.
2. Chỉ cho phép danh mục MCP tools phù hợp với quyền của request.
3. Gắn metadata/context tối thiểu, không chứa secrets, vào tool call theo API hỗ trợ.
4. Khi handler kích hoạt, tìm đúng operation/user qua context đã xác minh hoặc correlation store.
5. Nếu không thể xác minh scope, **từ chối/không hiển thị** thay vì gán bừa.
6. Tại MCP Server, kiểm tra authorization thực sự cho tài nguyên/thao tác.
7. Có TTL/xóa context khi request hoàn tất/hủy; không giữ user state trong singleton handler bean.

### 17.2. Identity và `client-scope` modern

| Scope hiện đại | Hành vi | Tình huống phù hợp |
|---|---|---|
| `PER_REQUEST` | Mỗi lần giải quyết tools cho request có client riêng | Nhiều người dùng có danh mục/identity khác nhau |
| `SHARED` | Một client dùng chung | Server stateless, single service identity đã kiểm soát |
| `CUSTOM` | Ứng dụng chọn client theo logic riêng | Per-user/per-tenant reuse với chính sách quản lý vòng đời |

Với **legacy**, auto-configured MCP client/session thường chia sẻ giữa mọi người dùng; nếu server stateful hoặc phát sampling/elicitation theo user, có thể phải tự quản lý **client session riêng per-user/per-tenant**. Spring AI không tự biến `McpSyncClient` singleton thành per-user chỉ bằng cách thêm attribute `clients`.

## 18. Phân biệt `@McpToolListChanged` với `ToolCallbackProvider`

Vì `SERVICE_NAME=SPRING_AI_MCP` phục vụ tích hợp `ChatClient`, cần nắm rõ hai luồng:

### 18.1. Luồng tool execution

```text
MCP Server cung cấp tools/list
 → MCP Client khám phá tools
 → ToolCallbackProvider của Spring AI
 → ChatClient đưa tool definition cho LLM
 → LLM chọn tool
 → MCP Client tools/call
 → MCP Server xử lý
```

### 18.2. Luồng thông báo danh mục thay đổi

```text
MCP Server cập nhật danh sách tools
 → thông báo list-changed (nếu server/client hỗ trợ)
 → @McpToolListChanged(clients=connectionName)
 → host điều chỉnh catalog/cache/UI
 → request ChatClient tiếp theo giải quyết danh sách mới
```

`@McpToolListChanged` **không phải** tool handler thực thi `tools/call`; `ToolCallbackProvider` **không phải** callback nghe tiến độ/logging. Trộn hai chức năng sẽ tạo lỗi “model có tool nhưng handler không hoạt động” hoặc “nhận event nhưng ChatClient không thấy công cụ mới”.

Ở modern `PER_REQUEST`, nên gắn **provider** cho `ChatClient`, không lấy một mảng callbacks bằng `getToolCallbacks()` một lần lúc startup rồi tái sử dụng mãi. Mảng đó có thể gắn vào một client/identity snapshot không còn đúng sau thay đổi quyền/danh mục.

### 18.3. Tên tool và tên connection là hai namespace

Có thể server `billing` công bố tool `create_ticket` do cấu hình nhầm; chỉ vì tool name bằng `create_ticket` không có nghĩa event elicitation thuộc connection `tickets`. Routing handler phải dựa trên **client connection gốc**, đồng thời host cần lọc allowlist tool theo nguồn được phê duyệt.

## 19. Xử lý lỗi khi handler không chạy

Các tình huống thường gặp:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
|---|---|---|
| `@McpProgress(clients="ticket")` không chạy | YAML connection là `tickets` | Sửa đúng exact key |
| Handler khai báo `clients="support-console-client"` | Nhầm với global client name | Dùng khóa dưới `connections` |
| Bean method không được phát hiện | `@Component` ngoài component scan hoặc annotation scanner tắt | Kiểm tra Spring bean definitions và startup logs |
| Elicitation handler không được gọi | Server chưa phát elicitation, revision/type không hỗ trợ | Tạo fixture gửi request đúng protocol |
| `@McpSampling` không chạy trên `protocol: MODERN` | Modern không hỗ trợ sampling | Không kỳ vọng callback; xem startup warning |
| `@McpLogging` không chạy trên modern | Modern không hỗ trợ logging | Dùng observability thay thế |
| Modern listChanged không thấy | `listen` chưa bật hoặc server không gửi event | Bật đúng `listen=true`, xác minh stream và capability |
| Legacy listChanged không thấy | Server không công bố/gửi notification | Kiểm tra initialization capabilities và transport |
| SYNC handler trong ASYNC client | Sai return type/execution model | Dùng `Mono` và type tương thích |
| Method modern chỉ nhận legacy URL request | Khác schema/`elicitationId` | Dùng modern request type cho URL elicitation |
| Handler bị customizer thay thế | Thứ tự tool-call customizers | Kiểm tra annotated precedence và final effective callback |
| Sai tenant trong progress | Shared session, dùng global user | Correlation theo operation + connection + identity |
| UI không nhận được event | Handler chạy nhưng sink/cache/UI không wire | Kiểm tra event sink và subscriber riêng |
| ChatClient tools vẫn cũ | Snapshot callbacks tại startup | Dùng provider được resolve theo request |
| Đổi URL nhưng handler vẫn chạy | `clients` theo key, không theo URL | Kiểm tra endpoint/identity; không nhầm đó là bug |
| Đổi YAML key, handler im lặng | Annotation giữ key cũ | Đồng bộ config, code và test |
| Elicitation bị treo | Handler chờ user vô hạn | Timeout/cancel + rõ ràng khi từ chối |
| Log chứa dữ liệu nhạy cảm | Dump raw `notification.data()` | Redact và giới hạn log |

### 19.1. Trình tự chẩn đoán có thể thực hiện được

```text
1. Kiểm tra tên keys dưới *.connections
2. Kiểm tra annotation clients trùng exact name
3. Kiểm tra Spring bean được quét
4. Kiểm tra type=SYNC/ASYNC và handler method signature
5. Kiểm tra LEGACY/MODERN cho từng connection
6. Kiểm tra server có phát loại event/capability tương ứng
7. Với modern listChanged: kiểm tra listen=true
8. Kiểm tra mapping annotation và client customizer precedence
9. Kiểm tra ToolContext/correlation/authorization
10. Dùng fixture gửi event và đo đúng handler được gọi
```

Một connection hoạt động và gọi được `tools/call` **không chứng minh** đã bật/đăng ký đúng sampling, progress hay list-change handler. Phải kiểm tra chính sự kiện cần quan sát.

## 20. Kiểm thử có hai connections và tránh nhận nhầm

Tạo một MCP Server fixture `billing` và một fixture `tickets`, thực hiện các ca tách biệt:

| Ca kiểm thử | Event/điều kiện | Handler được kỳ vọng |
|---|---|---|
| 1 | `billing` gửi logging | Chỉ `@McpLogging(clients="billing")` |
| 2 | `billing` gửi progress token B-17 | Chỉ progress handler của `billing` |
| 3 | `tickets` gửi progress token T-21 | Chỉ progress handler của `tickets` |
| 4 | `tickets` cần elicitation form | Chỉ elicitation handler của `tickets` |
| 5 | `billing` thử yêu cầu ticket-specific form không được phép | Không tự dùng handler của `tickets` |
| 6 | Modern `tickets` gửi tool-list change và `listen=true` | Tool-list handler được gắn `tickets` |
| 7 | Modern `tickets` không bật listen | Không mong đợi change notification tự đến |
| 8 | Modern `tickets` thử sampling | Không gọi `@McpSampling` |
| 9 | Đổi `tickets` → `helpdesk` nhưng giữ annotation cũ | Test fail có chủ đích để phát hiện mapping |
| 10 | Hai progress tokens giống nhau từ hai servers | Không trộn trạng thái |
| 11 | User A/B gọi chung host | Không trộn `ToolContext`/identity |
| 12 | Handler ASYNC chạy cùng Mono lỗi/treo | Có timeout và xử lý error an toàn |

### 20.1. Test startup mapping

Một test cấp Spring context nên:

1. Load cấu hình test với **keys `billing` và `tickets`**.
2. Xác nhận annotated bean `BillingClientHandlers` và `TicketClientHandlers` đã được tạo.
3. Xác minh client annotation scanner đang bật và server kết nối đúng revision/type.
4. Kiểm startup diagnostics cho trường hợp annotation trỏ tới connection không tồn tại.
5. Đảm bảo đúng một handler hữu hiệu cho mỗi event type/connection/elicitation mode theo policy.

Một test chỉ assert bean tồn tại **chưa đủ**; bean có thể được tạo nhưng handler không gắn vào kết nối nào do sai tên.

### 20.2. Mock event sink để chứng minh isolation

```java
@Test
void billingProgressNeverUpdatesTicketSink() {
    BillingEventSink billingSink = mock(BillingEventSink.class);
    TicketConsentService ticketSink = mock(TicketConsentService.class);

    BillingClientHandlers billing =
        new BillingClientHandlers(billingSink);

    ProgressNotification progress =
        sampleProgress("B-17", 20.0, 100.0);

    billing.progressBilling(progress);

    verify(billingSink).updateProgress("B-17", 20.0, 100.0);
    verifyNoInteractions(ticketSink);
}
```

`sampleProgress` là **helper test tự viết**. Test này kiểm tra logic trong Java method, **không chứng minh annotation `clients` đã routing chính xác**. Phải thêm integration test thật qua MCP SDK/transport cho cả hai connections.

### 20.3. Integration test với MCP Server fixtures

Cấu hình mỗi fixture:

- Server legacy `billing` phát progress/logging có token biết trước.
- Server modern `tickets` trả input-required yêu cầu xác nhận, phát progress nếu hỗ trợ.
- Từng server có danh mục tools khác nhau để phân biệt được nguồn.
- Identity test cho hai users/tenants khác nhau, không dùng production token.
- Với listChanged, fixture phát event sau khi host mở listen stream.

Kỳ vọng chính xác: event của một connection **không gây side effects ở sink của connection khác**, và câu hỏi elicitation chỉ hiển thị cho đúng authenticated actor/operation. Khi thất bại, log request/operation IDs và event category, không dump secrets.

## 21. Bài thực hành: kết nối hóa đơn và hỗ trợ khách hàng

**Mục tiêu:** Dùng Spring AI MCP Client Starter tích hợp hai MCP Servers và gắn client handlers đúng tên, có kiểm thử phân biệt.

### Nhiệm vụ A — Cấu hình connections

1. Cấu hình `billing` dùng legacy HTTP/stdio theo server giả lập.
2. Cấu hình `tickets` dùng modern Streamable HTTP với `protocol: MODERN`, `client-scope: PER_REQUEST` và `listen: true`.
3. Đặt `spring.ai.mcp.client.type: SYNC`.
4. Bật annotation scanning, không đặt credential thật trong source.
5. Tạo bean `BillingClientHandlers` cho progress và logging **chỉ `billing`**.
6. Tạo bean `TicketClientHandlers` cho form elicitation và progress **chỉ `tickets`**.

### Nhiệm vụ B — Tạo một handler chung

Thêm:

```java
@McpToolListChanged(clients = {"billing", "tickets"})
public void markToolsDirty(List<McpSchema.Tool> tools) {
    // Ví dụ handler dùng chung chỉ ghi metric đếm,
    // không ghi đè toàn bộ danh mục nhiều tenants.
}
```

Giải thích tại sao **dùng chung** ở đây chỉ hợp lý cho metric không nhạy cảm; nếu mỗi server có catalog/cache riêng, nên tách thành hai methods có route cố định.

### Nhiệm vụ C — Chứng minh correlation và an toàn

1. Dùng authenticated actor test khi gọi `ChatClient`.
2. Truyền `ToolContext` tối thiểu cho modern call, không đưa bearer token vào đó.
3. Handler `tickets` kiểm tra context và hiển thị xác nhận cho đúng actor.
4. Thử `ToolContext=null` hoặc actor không có quyền, handler phải từ chối.
5. Dùng progress tokens trùng tên ở hai servers, bảo đảm không nhầm UI.
6. Gửi logging chứa chuỗi giả token, bảo đảm event sink đã redact.
7. Nếu có server legacy dùng chung user, giải thích vì sao chưa thể gắn elicitation cho đúng người nếu thiếu per-user session/correlation.

### Nhiệm vụ D — Kiểm thử đổi tên và protocol

1. Đổi key `tickets` thành `helpdesk` trong test environment.
2. Giữ annotation `clients="tickets"` và xác nhận test phát hiện mismatch.
3. Sửa annotation thành `helpdesk`, kiểm routing PASS.
4. Tắt `listen` trên modern connection, xác nhận list-change handler không được kỳ vọng chạy.
5. Gắn `@McpSampling(clients="helpdesk")` và kiểm warning/không nhận event ở modern.
6. Chuyển `type=ASYNC` trong môi trường test riêng; dùng `Mono` handlers tương ứng, không trộn SYNC.

### Tiêu chí nghiệm thu

| Hạng mục | PASS khi |
|---|---|
| Connection naming | `clients` khớp chính xác connection keys |
| Isolation | Billing event không chạy Ticket handler và ngược lại |
| Elicitation | Modern ticket form gắn đúng actor, có thể decline/cancel |
| Progress | Correlation per operation, không lẫn user/token |
| Protocol compatibility | Không kỳ vọng sampling/logging ở modern |
| List changed | Chỉ nhận khi server/protocol/listen hỗ trợ |
| Sync/async | Handler signatures tương thích starter type |
| Security | Không có raw token trong ToolContext/log; server vẫn kiểm ACL |
| Tests | Có bean wiring test và MCP integration test hai connections |
| Operations | Có diagnostics cho mismatch tên và handler không được hỗ trợ |

## 22. Checklist triển khai production

- [ ] Tất cả handlers có `clients` và value trùng **đúng key** trong `*.connections`.
- [ ] Không dùng global `spring.ai.mcp.client.name`, remote `serverInfo.name` hay tool name thay connection key.
- [ ] Đã khóa Spring AI BOM/MCP Java SDK và phân biệt legacy/modern cho từng connection.
- [ ] Không kỳ vọng `@McpSampling`/`@McpLogging` hoạt động trên modern.
- [ ] Modern list-change handler có `listen=true` và server thực sự công bố event.
- [ ] `type=SYNC`/`ASYNC` phù hợp return types và execution model của handlers.
- [ ] Không có handler elicitation trùng/mơ hồ giữa general và form/URL-specific signatures.
- [ ] Đã kiểm tra annotation scanner, Spring bean scope, package/component scan.
- [ ] Khi đổi tên connection, cập nhật annotation, customizers, metrics, tests và docs cùng lúc.
- [ ] Đã kiểm tra thứ tự annotation/customizer/tool-call-customizer nếu cùng chỉnh callback.
- [ ] Legacy shared session không được dùng như security boundary per-user.
- [ ] Modern `ToolContext` được gắn từ authenticated actor và kiểm tra khi có thể null.
- [ ] Dữ liệu `ToolContext` chuyển sang MCP `_meta` đã được kiểm tra/redact theo policy.
- [ ] Elicitation không tự ACCEPT thao tác ghi, có timeout/authorization/consent.
- [ ] Sampling legacy có allowlist model, token/cost budget và kiểm soát dữ liệu.
- [ ] Progress có correlation key gồm connection và request/operation ID.
- [ ] Logging không đẩy raw server data/PII/secret vào hệ thống chia sẻ.
- [ ] List-change không cập nhật cache của connection/tenant khác.
- [ ] ChatClient dùng `ToolCallbackProvider` đúng scope, không giữ snapshot stale.
- [ ] Có test integration phát event từ hai servers và chứng minh isolation.
- [ ] Có test mismatch/đổi tên connection, thiếu auth, thiếu ToolContext, event không hỗ trợ.
- [ ] Observability ghi connection name, event type và reason nhưng không lộ payload nhạy cảm.

## 23. Kết luận

Trong `SPRING_AI_MCP`, cấu hình nhiều MCP Client connections giúp một `ChatClient` sử dụng khả năng từ nhiều servers, nhưng những **client-side handlers** cho sampling, elicitation, progress, logging và thông báo danh mục **không tự chọn server theo ý nghĩa nghiệp vụ**. Spring AI dựa vào **thuộc tính `clients` trùng chính xác với tên connection dưới `*.connections`**.

Một hệ thống đúng cần kết hợp ba điều kiện: **(1)** tên connection chính xác; **(2)** event handler tương thích protocol revision và kiểu SYNC/ASYNC; **(3)** request context, quyền và correlation được kiểm chứng cho từng tool call hoặc session. Đặc biệt, legacy shared session không tự tách người dùng, còn modern `ToolContext` cần được cấp đúng và có thể truyền metadata cho server.

Đừng chỉ nhìn Spring bean đã khởi tạo hay `ChatClient` gọi tools thành công để kết luận handler được liên kết đúng. Hãy dùng **MCP Server fixtures** phát các loại event trên hai connections, kiểm tra routing thật, timeout, danh tính và trường hợp bị từ chối.

### Tài liệu tham khảo

- [Spring AI — MCP Client Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-client.html): yêu cầu `clients` bắt buộc, ví dụ annotation handlers và routing theo connection name.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): nhiều named transports, annotation scanner, modern handlers, `ToolContext`, client scope và customizers.
- [Spring AI — MCP Client Configuration](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html#_configuration_properties): thuộc tính `spring.ai.mcp.client.*` theo release.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ToolCallbackProvider`, `toolContext` và vòng đời gọi tools.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): tools/resources/prompts và MCP client/server roles.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): legacy/modern clients và event handlers theo version.
- [MCP Specification 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25): legacy notifications và server-initiated requests.
- [MCP Specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28): modern stateless protocol, tool-call input-required và change notifications.

**Ghi chú phiên bản:** Bài dựa trên cơ chế Spring AI 2.1 và MCP Java SDK hỗ trợ modern MCP 2026-07-28. API builders, kiểu `ElicitRequest`/`ElicitResult`, handler registration và quy tắc transport có thể khác ở Spring AI 1.x/2.0 hoặc protocol revisions khác. Mã minh họa có các interfaces/services giả lập, không phải dự án biên dịch hoàn chỉnh. Trước khi triển khai, khóa BOM và kiểm thử đúng những sự kiện mà server thật phát ra.
