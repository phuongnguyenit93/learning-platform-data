# Tùy biến client bằng customizer theo từng kết nối

Trong chương **Xây dựng MCP Client và quản lý vòng đời** của module **SPRING_AI_MCP**, chúng ta tìm hiểu cách tùy biến **MCP Client riêng cho từng kết nối** thay vì áp dụng một cấu hình giống hệt cho mọi server. Trong kiến trúc Spring AI, một ứng dụng có thể cùng lúc kết nối một MCP Server cục bộ qua `stdio` để đọc tài liệu, một MCP Server từ xa qua Streamable HTTP để truy vấn đơn hàng, và một server nội bộ khác để lấy mẫu prompt. Mỗi server có tốc độ, mức tin cậy, khả năng và rủi ro riêng.

**Customizer** là điểm mở rộng cho phép điều chỉnh đặc tả xây dựng MCP Client, chẳng hạn timeout hoặc một số thiết lập năng lực client, theo **tên kết nối** mà ứng dụng đang tạo. Nó đặc biệt hữu ích khi Spring Boot auto-configuration quản lý nhiều MCP Client. Tuy nhiên, **customizer không thay thế transport configuration, hệ thống xác thực, kiểm tra quyền hay logic nghiệp vụ**. Sử dụng đúng sẽ giúp ứng dụng ổn định khi kết nối nhiều MCP Server, kiểm soát hành vi tool callbacks trong `ChatClient` và chẩn đoán lỗi theo từng nguồn.

> **Lưu ý phiên bản:** Bài trình bày mô hình thường gặp của **Spring AI MCP Client Boot Starter 1.x** với hai điểm mở rộng `McpSyncClientCustomizer` và `McpAsyncClientCustomizer`. Package import, kiểu builder/spec, chữ ký callback, thuộc tính cấu hình và khả năng chỉnh sửa sau khởi tạo có thể khác giữa các phiên bản Spring AI/MCP Java SDK. Các đoạn cấu hình dùng để minh họa cách thiết kế; mã Java customizer ở phần thực hành **cần đối chiếu đúng API của dependency đang cài** trước khi biên dịch. Không đưa metadata hoặc phương thức chưa được phiên bản hỗ trợ vào production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **MCP Client**, **transport**, **client builder/spec**, **customizer** và **ToolCallbackProvider**.
2. Giải thích vòng đời tạo client: đọc cấu hình → tạo transport → áp dụng customizer → xây client → khởi tạo giao thức → khám phá capability → sử dụng → đóng.
3. Cấu hình hai kết nối MCP có tên riêng bằng `stdio` và Streamable HTTP, không ghi bí mật vào source code.
4. Tạo chính sách timeout và năng lực riêng cho từng kết nối qua `McpSyncClientCustomizer` hoặc `McpAsyncClientCustomizer` nếu phiên bản hỗ trợ.
5. Phân biệt cấu hình **lúc tạo client** với dữ liệu thay đổi **theo từng request/người dùng**, nhất là OAuth/access token.
6. Quyết định khi nào cần tự tạo transport/client thay vì cố giải quyết mọi thứ bằng customizer.
7. Tích hợp các client vào `ChatClient` qua tool callbacks mà không vô tình công bố công cụ của server ngoài phạm vi.
8. Kiểm thử thứ tự tùy biến, server lỗi, timeout, reconnect, đổi credential và xung đột tên tool.
9. Thiết kế vận hành, quan sát và an toàn khi một host phải dùng nhiều MCP Server.

## 2. Bối cảnh: một ứng dụng có nhiều MCP Server

Giả sử trợ lý vận hành bán hàng kết nối hai nguồn:

- **`orders-http`**: MCP Server từ xa, cung cấp `lookup_order` và `get_order_history` qua **Streamable HTTP**. Server truy cập hệ thống nghiệp vụ, có thể cần xác thực người dùng/tenant và chịu độ trễ mạng.
- **`policy-local`**: MCP Server cục bộ, cung cấp tài liệu và mẫu prompt qua **stdio**. Server do chính ứng dụng khởi chạy, truy cập kho chính sách đã được đóng gói.

Hai connection có yêu cầu khác nhau. `policy-local` có thể có thời gian phản hồi ngắn và không cần token HTTP. `orders-http` cần timeout phù hợp với mạng, TLS, giới hạn quyền và cơ chế quản lý token. Nếu dùng một bộ giá trị global, dễ xảy ra hai thái cực: server cục bộ chờ quá lâu khi lỗi, còn server từ xa bị ngắt quá sớm khi nghiệp vụ xử lý chậm.

```mermaid
flowchart LR
    U[Người dùng] --> H[Ứng dụng Spring AI Host]
    H --> CC[ChatClient]
    CC <-->|API model| M[ChatModel]
    H --> A[MCP Client: policy-local]
    H --> B[MCP Client: orders-http]
    A -->|stdio| S1[MCP Server tài liệu]
    B -->|HTTPS / Streamable HTTP| S2[MCP Server đơn hàng]
    S1 --> R[Resources / Prompts]
    S2 --> T[Tools]
    H -.-> P[Customizer / Policies per connection]
    P -.-> A
    P -.-> B
```

**Hai loại tùy biến phải tách biệt:**

- **Đặc tính MCP Client:** thời gian chờ một request, metadata client, một số callback/capability mà client công bố hoặc sử dụng, tùy API được hỗ trợ.
- **Đặc tính transport:** lệnh và arguments để tạo tiến trình `stdio`; URL, TLS, proxy, HTTP headers, OAuth, connection pool và session cho Streamable HTTP.

Không phải mọi đặc tính transport đều sửa được từ `McpSyncClientCustomizer`; nhiều thiết lập phải đặt **trước khi** tạo client, tại transport hoặc HTTP client builder.

## 3. Customizer tham gia vòng đời ở bước nào?

Spring AI MCP Client starter thường đọc cấu hình Spring Boot rồi tạo đối tượng MCP Client dựa trên các connection được khai báo. Customizer là một **điểm can thiệp vào spec/builder khi client đang được xây dựng**, không phải một vòng callback tự động chạy trước mọi `tools/call`.

```mermaid
flowchart TD
    A[Spring Boot đọc application.yml và môi trường] --> B[Định danh từng connection]
    B --> C[Khởi tạo transport stdio / HTTP]
    C --> D[Khởi tạo MCP Client builder/spec]
    D --> E{Có customizer phù hợp?}
    E -- Có --> F[Áp dụng chính sách theo connection name]
    E -- Không --> G[Giữ mặc định starter / SDK]
    F --> H[Build MCP Client]
    G --> H
    H --> I[Khởi tạo giao thức nếu phiên bản yêu cầu]
    I --> J[Khám phá tools, resources, prompts]
    J --> K[Client hoạt động: RPC / callbacks]
    K --> L[Ngắt kết nối, cleanup, đóng client]
```

| Thời điểm | Tác vụ | Có phù hợp với customizer? |
|---|---|---|
| Trước khi tạo transport | Chọn URL, command, TLS, credential provider | Chủ yếu ở cấu hình transport riêng |
| Khi xây client spec | Đặt request timeout hoặc cấu hình client-level được hỗ trợ | **Có** |
| Khi handshake MCP | Thương lượng protocol version và capabilities | Spec/cấu hình ảnh hưởng; kết quả phải được kiểm tra |
| Sau handshake | `tools/list`, `resources/list`, `prompts/list` | Dùng MCP Client; không mặc định là nhiệm vụ customizer |
| Mỗi tool request | Định danh user, quyền, tracing, token động | Nên xử lý ở request/transport/security layer |
| Reconnect / shutdown | Đóng session, khởi tạo lại, giải phóng process/connections | Lifecycle manager và SDK đảm trách, customizer có thể ảnh hưởng cấu hình |

**Điểm cốt lõi:** customizer thường chạy **một lần cho mỗi client được tạo**. Nó không thay thế cơ chế token refresh, authorization theo từng người dùng hay cập nhật danh mục tool khi server thay đổi.

### 3.1. Vòng đời ở mức kiến trúc

```mermaid
sequenceDiagram
    participant Boot as Spring Boot Auto-config
    participant Policy as Client Customizer
    participant SDK as MCP Client
    participant Server as MCP Server
    participant Host as ChatClient Host
    Boot->>Boot: Đọc connections
    loop Từng connection
        Boot->>Policy: customize(connectionName, clientSpec)
        Policy-->>Boot: Điều chỉnh timeout/capabilities
        Boot->>SDK: Build client với transport tương ứng
        SDK->>Server: initialize / discovery theo phiên bản
        Server-->>SDK: Capability + metadata
    end
    Host->>SDK: tools/list hoặc tools/call
    SDK->>Server: Request trên connection được chọn
    Server-->>SDK: Result / error
    SDK-->>Host: MCP result
    Boot->>SDK: close() theo lifecycle
```

Sơ đồ mô tả nguyên tắc chung của dòng giao thức có `initialize`. Nếu dùng thế hệ MCP mới có quy trình discovery khác, bước handshake phải thay bằng quy trình tương ứng. **Không tự giả định mọi version đều gọi `initialize` giống nhau.**

## 4. Cấu hình hai connection có tên riêng

### 4.1. Dependency cần cho ứng dụng host

Ứng dụng **host** cần một starter MCP Client phù hợp, và nếu thực sự dùng `ChatClient` thì cần starter cho một model provider. Trích đoạn Maven minh họa:

```xml
<properties>
    <spring-ai.version>REPLACE_WITH_TESTED_VERSION</spring-ai.version>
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

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Đây là **một phần POM**, không phải file dự án đầy đủ. `spring-ai-starter-mcp-client` không có vai trò chạy MCP Server. Với Spring AI phiên bản khác, tên artifact và kiểu client customization có thể thay đổi.

### 4.2. application.yml

Ví dụ cấu hình hai kết nối trong một host, dùng client đồng bộ:

```yaml
spring:
  application:
    name: sales-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            policy-local:
              command: java
              args:
                - -jar
                - ${POLICY_MCP_JAR_PATH}
        streamable-http:
          connections:
            orders-http:
              url: ${ORDERS_MCP_URL}
```

Trong ví dụ:

- `policy-local` và `orders-http` là **tên connection do ứng dụng đặt** để quản trị và áp chính sách.
- `POLICY_MCP_JAR_PATH` phải trỏ tới JAR server thực trên **máy/container chạy host**.
- `ORDERS_MCP_URL` là **endpoint Streamable HTTP đầy đủ**, ví dụ `https://orders-mcp.example.internal/mcp`.
- `OPENAI_API_KEY` là credential của model provider, **không phải token của MCP Server**.
- `AI_CHAT_MODEL` phải là model phù hợp với khả năng tool calling khi hệ thống muốn mô hình gọi MCP tools.

Nếu phiên bản starter chỉ hỗ trợ một loại transport/cấu hình cho một application context, cần chia cấu hình hoặc tạo client thủ công theo API được hỗ trợ. **Không coi mẫu YAML là bảo đảm rằng mọi bản Spring AI tự động tạo đồng thời cả hai transport.** Kiểm tra thực tế số client/connection được khởi tạo.

### 4.3. Không đưa bí mật vào file

Giá trị nên cấp ở môi trường hoặc secret manager:

```text
OPENAI_API_KEY      = <model secret do runtime cấp>
AI_CHAT_MODEL       = <model ID hợp lệ>
POLICY_MCP_JAR_PATH = <đường dẫn JAR trên host>
ORDERS_MCP_URL      = https://orders-mcp.example.internal/mcp
ORDERS_MCP_TOKEN    = <token MCP nếu hạ tầng yêu cầu>
```

`ORDERS_MCP_TOKEN` chỉ là **tên biến đề xuất của ứng dụng**, không phải tự động trở thành header `Authorization` vì đã khai báo. Để sử dụng token cần cấu hình HTTP transport/auth đúng SDK và có quy trình refresh. Không gắn token vào URL, log, command line hoặc prompt.

## 5. Định danh connection: không nhầm ba loại tên

Trong ứng dụng nhiều MCP Server có ít nhất ba tên khác nhau:

| Loại tên | Nguồn | Ví dụ | Công dụng |
|---|---|---|---|
| **Connection name** | Khóa cấu hình Spring Boot hoặc registry host | `orders-http` | Chọn policy, log, quản lý transport/client |
| **Server info name** | Metadata server trả trong handshake/discovery | `commerce-orders-mcp` | Nhận biết server ở mức MCP |
| **Tool name** | Định nghĩa từ `tools/list` | `lookup_order` | Chọn và gọi một tool cụ thể |

**Không giả định chúng luôn trùng nhau.** Một connection `orders-http` có thể nhận server info `commerce-orders-mcp`. Hai MCP Server khác nhau có thể đều công bố tool tên `search`; host phải có chiến lược tránh xung đột khi gộp các tool callbacks.

Trong những phiên bản có interface customizer nhận tham số tên, hãy xác minh tham số đó đang biểu diễn **connection/client name nào** trong auto-config. Không dùng trực tiếp tên này làm bằng chứng định danh bảo mật; server thực cần được xác minh qua TLS, credentials và kênh kết nối.

### 5.1. Chính sách ánh xạ theo tên

Đối với bài thực hành, ta muốn:

| Connection | Request timeout minh họa | Cách sử dụng | Chính sách liên quan |
|---|---:|---|---|
| `policy-local` | 3 giây | Tài liệu/public prompt cục bộ | Chỉ mở quyền file cần thiết, xử lý process exit |
| `orders-http` | 15 giây | Tool đọc dữ liệu nghiệp vụ | HTTPS, OAuth/token, kiểm tra tenant và quota |
| Connection khác | 8 giây | Chỉ khi được cấu hình hợp lệ | Giới hạn mặc định, không tự bật capability nhạy cảm |

Các số trên là **giá trị ví dụ**, không phải ngưỡng được Spring AI hoặc MCP quy định. Khi production cần đo p95/p99, thời gian xử lý backend, độ trễ mạng và ngân sách thời gian toàn request.

## 6. Tách chính sách ra khỏi customizer

Để dễ kiểm thử, nên tạo một thành phần Java thuần chịu trách nhiệm tra cứu policy theo tên. Customizer chỉ lấy policy đó và áp dụng vào spec.

### 6.1. Policy record

```java
package example.client;

import java.time.Duration;

public record McpConnectionPolicy(
    Duration requestTimeout,
    boolean allowSampling,
    boolean allowRoots
) {
    public McpConnectionPolicy {
        if (requestTimeout == null || requestTimeout.isNegative()
                || requestTimeout.isZero()) {
            throw new IllegalArgumentException(
                "requestTimeout phải dương"
            );
        }
    }
}
```

`allowSampling` và `allowRoots` là **cờ chính sách của ứng dụng**, chưa phải thuộc tính tự được SDK bật. Chúng giúp tách quyết định bảo mật khỏi thao tác chỉnh spec; chỉ khi SDK thực sự hỗ trợ cơ chế tương ứng mới đăng ký callback/capability.

### 6.2. Registry theo connection name

```java
package example.client;

import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class McpConnectionPolicies {

    public McpConnectionPolicy forConnection(String connectionName) {
        return switch (connectionName) {
            case "policy-local" ->
                new McpConnectionPolicy(
                    Duration.ofSeconds(3), false, false
                );
            case "orders-http" ->
                new McpConnectionPolicy(
                    Duration.ofSeconds(15), false, false
                );
            default ->
                new McpConnectionPolicy(
                    Duration.ofSeconds(8), false, false
                );
        };
    }
}
```

Bộ chính sách này không phụ thuộc transport hay builder, nên có thể kiểm thử bằng unit test. Nếu ứng dụng cần **chỉ chấp nhận danh sách connection đã phê duyệt**, thay `default` bằng lỗi cấu hình rõ ràng thay vì tự tạo policy cho server không quen biết.

### 6.3. Đưa giá trị ra ngoài mã nguồn

Với dự án cần thay timeout theo môi trường, có thể tạo namespace **do ứng dụng sở hữu**:

```yaml
app:
  mcp:
    policies:
      policy-local:
        request-timeout: 3s
      orders-http:
        request-timeout: 15s
```

`app.mcp.policies` **không phải property built-in của Spring AI**. Nó chỉ hoạt động khi ứng dụng có `@ConfigurationProperties` hoặc cơ chế bind riêng để đọc map và chuyển thành `McpConnectionPolicy`. Không đưa một property tự đặt vào YAML rồi kỳ vọng MCP starter nhận ra.

Nên có validation lúc khởi động: timeout dương, không trùng tên, mọi connection được khai báo có policy hợp lệ, các cấu hình bí mật đến từ nguồn được bảo vệ.

## 7. McpSyncClientCustomizer: tùy biến client đồng bộ

Trong các bản Spring AI MCP Client starter hỗ trợ extension point này, `McpSyncClientCustomizer` cho phép áp dụng cấu hình tới **client spec đồng bộ** trước khi client được build. Một số API trình bày callback theo dạng `(name, syncSpec)`; tên đầy đủ, kiểu spec và các phương thức khả dụng phải kiểm tra trong dependency version thực tế.

### 7.1. Ví dụ customizer theo connection name

```java
package example.client;

import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Import McpSyncClientCustomizer từ package của bản Spring AI đang dùng.
// Chữ ký minh họa: customize(String connectionName, SyncSpec spec).
@Configuration
public class McpClientCustomization {

    @Bean
    McpSyncClientCustomizer mcpSyncClientCustomizer(
            McpConnectionPolicies policies) {

        return (connectionName, spec) -> {
            McpConnectionPolicy policy =
                policies.forConnection(connectionName);

            spec.requestTimeout(policy.requestTimeout());
        };
    }
}
```

**Cách đọc ví dụ:**

- `@Bean` đăng ký customizer cho auto-config của **client đồng bộ**.
- `connectionName` dùng để tìm policy, ví dụ `policy-local` hoặc `orders-http`.
- `spec.requestTimeout(...)` minh họa phương thức được họ SDK MCP client builder hỗ trợ để đặt **timeout của request client**.
- Không sử dụng `policy.allowSampling()` hay `policy.allowRoots()` ở đây vì **mặc định không bật các capability nhạy cảm**. Chỉ bật qua API được kiểm tra khi có yêu cầu cụ thể.

Ví dụ cố ý **không đóng đinh import `McpSyncClientCustomizer`**: package của điểm mở rộng này khác nhau giữa một số phiên bản auto-config Spring AI. Khi triển khai, IDE sẽ định vị đúng interface trong dependency. Nếu API customizer dùng tên kiểu khác hoặc không có `requestTimeout(...)`, cần áp dụng cách builder mà **đúng phiên bản** hỗ trợ; đừng tự thêm một method không tồn tại.

### 7.2. Customizer có thể đặt gì?

Tùy thế hệ MCP Java SDK, client builder có thể hỗ trợ một số nhóm thiết lập như:

- Thời gian chờ RPC (`requestTimeout`).
- Tên và phiên bản của MCP Client ở metadata giao thức (`clientInfo`).
- Callback xử lý logging, progress hoặc notifications.
- Capability phía client, ví dụ roots, sampling hoặc elicitation khi được hỗ trợ và được cấp quyền.
- Các bộ lọc/callback tùy biến khác tại spec của SDK.

**Không phải mọi bản đều có tất cả API hoặc cho phép tùy biến từng thứ từ Spring Boot auto-config.** Chỉ sử dụng các phương thức được IDE/compiler của dependency version xác nhận.

### 7.3. Trường hợp cần thay tên clientInfo

Nếu thư viện hỗ trợ `clientInfo` theo client spec, có thể cần metadata khác nhau cho hai connection để dễ chẩn đoán:

```java
// Minh họa ý tưởng, không phải toàn bộ API chắc chắn ở mọi bản:
if ("orders-http".equals(connectionName)) {
    spec.clientInfo(/* client implementation metadata đã kiểm chứng */);
}
```

Tên/phiên bản client gửi cho MCP Server là **thông tin mô tả**, không phải cơ chế xác thực. Một client tự khai `name="trusted-admin"` không có nghĩa được trao quyền admin.

## 8. McpAsyncClientCustomizer: nguyên tắc với client bất đồng bộ

Nếu ứng dụng chọn `type: ASYNC` ở dòng starter hỗ trợ, cơ chế tương ứng có thể dùng `McpAsyncClientCustomizer`. Đặc tả của async client có khả năng và kiểu callback khác sync client; không phải việc đổi chữ `Sync` thành `Async` luôn làm toàn bộ mã còn lại tương thích.

### 8.1. Ví dụ định hướng

```java
package example.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Import McpAsyncClientCustomizer từ phiên bản Spring AI thực tế.
// Mẫu chỉ minh họa ý tưởng callback theo tên kết nối.
@Configuration
public class AsyncClientCustomization {

    @Bean
    McpAsyncClientCustomizer mcpAsyncClientCustomizer(
            McpConnectionPolicies policies) {

        return (connectionName, spec) -> {
            McpConnectionPolicy policy =
                policies.forConnection(connectionName);

            spec.requestTimeout(policy.requestTimeout());
        };
    }
}
```

Chỉ tạo bean async nếu ứng dụng **thực sự dùng async client auto-config** và dependency hỗ trợ. Khi `spring.ai.mcp.client.type: SYNC`, customizer async có thể không được áp dụng. Ngược lại, customizer sync có thể không tác động đến một async client.

### 8.2. Đồng bộ và bất đồng bộ không phải transport

| Khía cạnh | SYNC | ASYNC |
|---|---|---|
| Cách gọi SDK | Thường chờ kết quả theo API đồng bộ | Thường trả kiểu phản ứng/bất đồng bộ |
| Customizer | `McpSyncClientCustomizer` (nếu hỗ trợ) | `McpAsyncClientCustomizer` (nếu hỗ trợ) |
| Transport | Có thể là stdio hoặc HTTP | Có thể là stdio hoặc HTTP |
| Thích hợp | Logic nghiệp vụ đồng bộ, tích hợp `ChatClient` sync | Pipeline reactive và quản lý concurrency rõ |
| Rủi ro | Blocking quá lâu, thread chờ | Sai context, hủy request và backpressure phức tạp |

**Không chạy logic blocking dài trên Reactor event loop** chỉ vì client/transport hoạt động bất đồng bộ. Mặt khác, nếu handler MCP Server dùng JDBC blocking, async client ở host **không tự làm backend nhanh hơn**.

## 9. Những gì không nên đưa vào client customizer

Đây là phần quyết định khả năng vận hành an toàn.

### 9.1. Xác thực HTTP và token của từng người dùng

Một MCP Client có thể được Spring quản lý dưới dạng bean dùng chung. Nếu customizer chạy lúc tạo bean và lưu token của người dùng A, request của người dùng B có nguy cơ sử dụng **sai principal/tenant**.

**Sai về thiết kế:**

```text
Tạo MCP Client singleton:
    đọc access token từ request người dùng đầu tiên
    giữ token đó trong spec
    tái sử dụng client cho mọi người dùng
```

**Hướng đúng:** tách các mối quan tâm:

1. Client customizer chọn đặc tính client-level ổn định cho từng connection.
2. HTTP transport hoặc lớp bảo mật cấp credential theo danh tính/phiên được xác minh, theo API SDK hỗ trợ.
3. MCP Server kiểm tra quyền ở mỗi `tools/call`, `resources/read` hoặc `prompts/get`.
4. Nếu phải tạo client theo user/tenant, có registry có vòng đời rõ ràng, giới hạn tài nguyên và cleanup; không dùng chung session vô điều kiện.
5. Token refresh phải hoạt động **sau khi client đã được tạo**, không chờ ứng dụng restart để lấy credential mới.

Không giả định `requestTimeout` hoặc `clientInfo` có thể tự giải quyết `Authorization`, TLS hay OAuth. **Transport customization và security customization là lớp khác**.

### 9.2. Cấu hình TLS, proxy và HTTP headers

Các nhu cầu này thuộc lớp kết nối HTTP:

| Nhu cầu | Nơi nên xử lý |
|---|---|
| Chọn MCP Server URL | Connection configuration |
| TLS certificates / truststore / mTLS | HTTP client/transport/security layer |
| Proxy và connection pool | HTTP transport |
| Header `Authorization` | Credential provider/HTTP interceptor bảo mật |
| Xoay vòng OAuth token | Authentication client/token manager |
| Thời gian chờ MCP request | Client spec/customizer nếu SDK hỗ trợ |
| Thời gian chờ kết nối TCP/TLS | HTTP client/transport |
| Chọn command và args cho stdio | Stdio transport configuration |
| Giới hạn OS và sandbox của process | Triển khai/vận hành host và server |

Với custom HTTP client factory, có thể cần tự xây transport và cung cấp cho MCP client. **Không cố dùng một property hoặc callback không tồn tại** chỉ vì customizer có thể thay đổi một số client options.

### 9.3. Tên kết nối không phải danh tính bảo mật

Connection name dễ bị nhầm với server identity. `orders-http` chỉ là nhãn cục bộ; một endpoint độc hại có thể tự nhận serverInfo name giống server thật. Phải xác minh endpoint TLS, credential, hạ tầng tin cậy và giới hạn truy cập mạng.

Không lấy mô tả tool nhận được từ server bên ngoài làm lý do **mặc định cấp thêm quyền** cho client, ví dụ quyền truy cập filesystem roots hay khả năng sampling.

## 10. Tùy biến capabilities có kiểm soát

Ngoài timeout, một client có thể **công bố capabilities** hoặc đăng ký handler tương ứng cho một số yêu cầu từ server. Đây là vùng cần thận trọng hơn việc thay thời gian chờ.

### 10.1. Roots

Trong một số phiên bản MCP, client có thể cung cấp thông tin về **roots** (phạm vi tài nguyên/thư mục mà server được gợi ý quan tâm). Đây **không phải** quyền OS tự động; MCP Server vẫn bị giới hạn bởi quyền process và kiến trúc truy cập.

Nếu host cung cấp root tới một server không đáng tin, có thể làm lộ đường dẫn hoặc cấu trúc nội bộ. Chỉ áp dụng khi có nhu cầu, đã xác minh server và chính sách dữ liệu:

- `policy-local` có thể được phép biết một thư mục tài liệu công khai đã được khoanh vùng.
- `orders-http` không nên được cấp danh sách thư mục nội bộ chỉ để tra cứu đơn hàng.

Việc hỗ trợ `roots` và chữ ký callback khác nhau theo phiên bản. Chỉ áp dụng thông qua API MCP Java SDK được xác nhận và test trên đúng transport.

### 10.2. Sampling

**Sampling** cho phép MCP Server (khi giao thức và client hỗ trợ) yêu cầu client/host thực hiện một tác vụ liên quan tới model. Bật sampling cho một server đồng nghĩa trao một quyền tương tác bổ sung cần kiểm soát.

Rủi ro cần xét:

- Server có thể tạo lời gọi làm tăng chi phí token.
- Nội dung yêu cầu sampling có thể chứa dữ liệu nhạy cảm.
- Prompt của server không được vượt ranh giới chính sách host.
- Cần giới hạn model, quota, mức tin cậy và cơ chế phê duyệt.

Vì vậy, ví dụ policy ở trên đặt `allowSampling = false` cho cả hai kết nối. Chỉ bật khi host thực sự triển khai handler an toàn, SDK hỗ trợ và có yêu cầu sản phẩm rõ ràng.

### 10.3. Elicitation và các yêu cầu hướng ngược

Một số phiên bản MCP hỗ trợ **elicitation**: server yêu cầu người dùng cung cấp thông tin bổ sung thông qua client. Host cần kiểm soát giao diện xác nhận, dữ liệu nhạy cảm, loại yêu cầu và quyền. Không bật chỉ vì server tuyên bố hỗ trợ.

**Nguyên tắc chung:** mỗi capability phía client là một năng lực mà MCP Server có thể khai thác trong phạm vi giao thức. Việc bật phải dựa trên **phạm vi được duyệt của từng kết nối**, không trên một cờ global tiện tay.

## 11. Customizer và thời gian chờ: thiết kế thực tế

Đặt timeout theo connection cần xét cả **thời gian chờ của model**, **thời gian chờ MCP**, **thời gian xử lý tool** và **ngân sách của toàn HTTP request** mà người dùng đang đợi.

Giả sử một lượt `ChatClient` cần gọi model hai lần và MCP tool một lần:

\[
T_{\mathrm{total}}\approx T_{\mathrm{model1}} + T_{\mathrm{MCP}} + T_{\mathrm{tool}} + T_{\mathrm{model2}} + T_{\mathrm{other}}
\]

Ở đây `T_MCP` là phần trao đổi transport/protocol và `T_tool` là thời gian server thực thi nghiệp vụ. Khi thực hành đo, một số SDK tính timeout bao gồm cả thời gian thực thi tool; không cộng chồng một giới hạn hai lần nếu nó đã bao gồm nhau.

### 11.1. Ví dụ lựa chọn timeout minh họa

| Connection | Tính chất | Timeout MCP request minh họa |
|---|---|---:|
| `policy-local` | Tài liệu nhỏ trên máy host | 3 giây |
| `orders-http` | Đọc order service qua mạng nội bộ | 15 giây |
| `analytics-http` | Tác vụ truy vấn có thể chậm hơn | 30 giây, nếu policy cho phép |

**Các giá trị chỉ minh họa.** Hãy dùng SLO, p95/p99, giới hạn proxy và thời gian xử lý backend để điều chỉnh. Không nên tăng timeout thành nhiều phút để che lỗi server, pool hoặc deadlock.

### 11.2. Timeout không bảo đảm hủy thao tác đã chạy

Nếu MCP Client timeout sau khi gửi `tools/call`, backend có thể vẫn đang xử lý. Với tool **chỉ đọc** và idempotent, retry giới hạn có thể phù hợp. Với tool tạo đơn hàng, hủy đơn hoặc thanh toán, timeout **không chứng minh thao tác chưa xảy ra**.

Cần:
- Kiểm tra trạng thái nghiệp vụ trước khi retry.
- Dùng idempotency key khi backend hỗ trợ.
- Đặt giới hạn retry và backoff theo từng tool, không chỉ theo connection.
- Trả trạng thái chưa xác minh nếu không có bằng chứng chắc chắn.

Customizer đặt `requestTimeout` **không thay cho** cơ chế idempotency ở backend.

## 12. Vòng đời khi server lỗi và reconnect

Một MCP Client có thể được tạo thành công nhưng không hoàn tất được handshake do server tắt, sai transport hoặc credential lỗi. Cũng có thể kết nối thành công rồi mất phiên.

### 12.1. Lỗi khi khởi tạo

Các tình huống:
- `policy-local` có JAR sai đường dẫn hoặc tiến trình thiếu quyền thực thi.
- `orders-http` trỏ endpoint không tồn tại, TLS lỗi hoặc gateway từ chối token.
- Client và server dùng phiên bản/transport không tương thích.
- Server không công bố capability như host kỳ vọng.

Với Spring Boot auto-config, tùy cơ chế khởi tạo eager/lazy của phiên bản, **một connection lỗi có thể ảnh hưởng tới khởi động ứng dụng** hoặc chỉ gây lỗi khi được sử dụng. Đừng mặc định mọi phiên bản starter bỏ qua server không sẵn sàng. Kiểm tra hành vi thực trong integration test.

### 12.2. Reconnect

Khi `stdio` process chết, client có thể phải tạo transport/process mới và khởi tạo lại. Với Streamable HTTP, lỗi session hoặc server restart có thể đòi hỏi tạo session mới và khám phá lại capability. Việc reconnect do SDK/lifecycle manager hoặc code ứng dụng đảm trách tùy thiết lập.

**Không giả định** customizer sẽ tự động chạy lại hoặc server capabilities giữ nguyên sau reconnect. Nếu client mới được tạo, policy theo connection phải áp dụng lại. Nếu chỉ nối lại transport, phải kiểm tra hành vi SDK để tránh dùng metadata/tool cache quá hạn.

### 12.3. Caching tool catalog

MCP Client thường khám phá tool definitions qua `tools/list`. Khi server thay đổi danh mục, callback đã cache ở host có thể cũ. Nếu version hỗ trợ notification thay đổi danh mục, dùng cơ chế refresh thích hợp; nếu không, làm mới theo vòng đời/reconnect hoặc policy TTL.

Đặc biệt với `tools/list` có `nextCursor`, phải đọc hết các trang và không tái sử dụng cursor sai server/session. Customizer cho timeout **không tự xử lý** phân trang catalog.

### 12.4. Shutdown đúng cách

Ứng dụng cần đóng MCP Clients, transport HTTP hoặc tiến trình con khi Spring context dừng, tránh rò rỉ connection/process. Khi có client tạo thủ công theo user/tenant, cần explicit ownership và thời điểm cleanup. Không tạo client mới cho mỗi request mà không giới hạn số lượng.

## 13. Tích hợp các MCP Client với ChatClient

Tùy biến kết nối không đồng nghĩa tất cả tools từ mọi server đều phải được đưa cho model. `ChatClient` có thể nhận tool callbacks từ MCP Client integration, nhưng host phải **chọn callback theo nghiệp vụ và quyền**.

### 13.1. Ví dụ tích hợp

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {

        return builder
            .defaultSystem(
                "Chỉ sử dụng công cụ được phép; "
                + "không bịa dữ liệu nếu MCP Server lỗi."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

Đoạn này **giả định** `approvedMcpTools` đã được ứng dụng lựa chọn từ những client/connection hợp lệ, hoặc có qualifier tương ứng. Nếu auto-config tạo nhiều provider, phải tránh inject mơ hồ. Việc lấy **tất cả tool** từ một provider chung có thể không phù hợp nếu người dùng có quyền khác nhau.

### 13.2. Xung đột tên tool

Hai MCP Server có thể cùng công bố `search`. Nếu host gộp callbacks vào một mô hình và chỉ phân biệt theo tên tool, có thể xảy ra xung đột hoặc gọi sai server.

Chính sách cần có:

1. Sử dụng tên công cụ rõ ý nghĩa như `lookup_order`, `search_policy`.
2. Dùng namespace/alias theo cơ chế Spring AI MCP integration **thực sự hỗ trợ**.
3. Lọc tool dựa trên connection nguồn và quyền user.
4. Không đổi tên schema ở host mà quên cập nhật adapter ánh xạ `tools/call` sang tên gốc trên server.
5. Kiểm thử cùng lúc hai connection có tool trùng tên để phát hiện xung đột từ khởi tạo.

Customizer không mặc nhiên có trách nhiệm hoặc khả năng đổi tên tool; việc này thuộc lớp **tool discovery/adapter**.

### 13.3. Resources và prompts đi qua API khác

Một server `policy-local` có thể chỉ công bố resources/prompts, không có tools. Đưa `ToolCallbackProvider` của nó vào `ChatClient` không tự nạp tài liệu hay prompt. Host cần chủ động gọi:

- `resources/list` / `resources/read` để lấy dữ liệu.
- `prompts/list` / `prompts/get` để lấy mẫu prompt.
- `tools/list` / `tools/call` cho công cụ.

Mỗi nhóm có thể cần timeout, cache và quyền riêng; việc đó không thay đổi yêu cầu customizer phải áp dụng đúng connection.

## 14. Bảo mật khi tùy biến nhiều kết nối

### 14.1. Phân tầng kiểm soát

| Tầng | Ví dụ kiểm soát |
|---|---|
| Cấu hình connection | URL/command nằm trong allowlist, không cho model chọn endpoint tùy ý |
| Transport | TLS, certificate, OAuth, proxy, sandbox của `stdio` |
| Client customizer | Timeout và capability phía client theo connection |
| Host | Chọn tools/resources/prompts theo mục đích, quyền người dùng |
| MCP Server | Xác thực, phân quyền tool/resource theo user/tenant, kiểm tra tham số |
| Nghiệp vụ | Idempotency, transaction, audit, validation |
| Logging | Không xuất API key/token, nội dung riêng tư hoặc bí mật |

Tên connection chỉ là **nhãn**. Đừng cấp quyền cao hơn cho một endpoint chỉ vì cấu hình gọi nó là `trusted-server`. Identity cần được xác minh ở lớp kết nối/bảo mật.

### 14.2. Thông tin từ MCP Server là dữ liệu bên ngoài

Mô tả tool, resource hoặc prompt do server cung cấp có thể chứa chỉ dẫn độc hại. Một server mới được thêm vào cấu hình không tự động đáng tin để:
- Yêu cầu host bật sampling hay roots.
- Gửi dữ liệu riêng tư tới một model provider.
- Gọi tool có tác dụng phụ mà người dùng chưa cho phép.
- Tự viết lại system message của `ChatClient`.

Host phải giữ ranh giới tin cậy và chính sách của ứng dụng. **Customizer không phải lớp bảo vệ prompt injection**; nó chỉ điều chỉnh client spec theo API khả dụng.

### 14.3. Quản lý secret theo từng connection

Ví dụ:
- `OPENAI_API_KEY` được cấp cho model provider ở host.
- `ORDERS_MCP_TOKEN` cấp cho remote HTTP MCP Server.
- `POLICY_MCP_JAR_PATH` là đường dẫn executable, không phải secret nhưng cần kiểm soát integrity.
- Nếu local server cần secret riêng, chỉ cấp biến môi trường tối thiểu cho child process.

Không sao chép token remote sang môi trường của `stdio` server nếu nó không cần. Không gắn bí mật vào `clientInfo` hoặc log customizer.

## 15. Kiểm thử customizer theo từng kết nối

### 15.1. Unit test chính sách không cần MCP Server

Vì `McpConnectionPolicies` là Java thuần, có thể kiểm tra với JUnit mà không khởi động cả Spring context:

```java
package example.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class McpConnectionPoliciesTest {

    private final McpConnectionPolicies policies =
        new McpConnectionPolicies();

    @Test
    void localAndRemoteHaveDifferentTimeouts() {
        assertEquals(
            Duration.ofSeconds(3),
            policies.forConnection("policy-local").requestTimeout()
        );
        assertEquals(
            Duration.ofSeconds(15),
            policies.forConnection("orders-http").requestTimeout()
        );
    }

    @Test
    void sensitiveCapabilitiesStayDisabled() {
        var p = policies.forConnection("orders-http");
        assertFalse(p.allowSampling());
        assertFalse(p.allowRoots());
    }
}
```

Unit test này chứng minh **mapping policy** đúng, chưa chứng minh starter đã **gọi customizer với connection name như dự kiến**.

### 15.2. Integration test auto-configuration

Khi chạy ứng dụng test, kiểm tra:

1. Có đúng số connection/client mong muốn.
2. Customizer sync được gọi cho `policy-local` và `orders-http` ở mode SYNC.
3. Mỗi spec nhận timeout khác nhau theo policy.
4. Không có bean customizer async bị áp sai cho sync.
5. Server nhận đúng client metadata/capability nếu các tính năng này được cấu hình.
6. Một connection không tồn tại hoặc lỗi TLS trả lỗi rõ, không lấy dữ liệu từ connection khác.
7. Client có thể `tools/list` / `resources/list` qua đúng transport và tên connection.
8. Nếu server đổi tool danh mục, client refresh đúng theo SDK/flow.
9. Khi Spring context đóng, process `stdio` và HTTP transport được dọn dẹp.
10. Không lộ secret khi log debug cấu hình.

Có thể tạo một **MCP Server giả lập** tại local cho từng loại transport. Không dùng endpoint production để test retry hoặc lỗi mạng.

### 15.3. Ma trận kiểm thử thực tế

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| C01 | Chỉ khai báo `policy-local` | Client lấy policy 3 giây theo chính sách |
| C02 | Chỉ khai báo `orders-http` | Client lấy policy 15 giây theo chính sách |
| C03 | Có cả hai connection | Đúng hai policy, không áp chéo |
| C04 | Dùng `type: SYNC` | Chỉ customizer dành cho sync được áp dụng nếu auto-config thiết kế vậy |
| C05 | Chuyển `type: ASYNC` bằng bản hỗ trợ | Dùng customizer async tương ứng; không bỏ qua callback |
| C06 | Đổi connection name trong YAML | Phát hiện policy bị miss hoặc áp default theo thiết kế |
| C07 | HTTP token hết hạn | Cơ chế auth/transport xử lý; không lộ token |
| C08 | Đặt sai đường dẫn `stdio` JAR | Lỗi khởi tạo được phản ánh rõ |
| C09 | HTTP endpoint trả `401`/`403` | Phân biệt xác thực/quyền với timeout |
| C10 | Remote server phản hồi chậm | Request timeout theo connection; host xử lý lỗi có kiểm soát |
| C11 | Remote MCP Server restart / mất session | Reinitialize/discovery thích hợp, không dùng cache sai |
| C12 | Hai server có cùng tool name | Host phát hiện xung đột và chọn cách ánh xạ đúng |
| C13 | `tools/list` có `nextCursor` | Client duyệt đủ trang |
| C14 | User A/B dùng cùng host | Không lẫn principal/access token/tenant |
| C15 | Tool có tác dụng phụ timeout | Không retry gây thao tác trùng |
| C16 | Server yêu cầu sampling/roots trái chính sách | Host không cấp capability ngoài phạm vi được duyệt |
| C17 | Shutdown application | Process, session, HTTP client được giải phóng |
| C18 | Nâng cấp Spring AI/MCP SDK | Tham số customizer và contract vận hành vẫn phù hợp |

### 15.4. Quan sát thời gian thực

Nên log những thông tin **không chứa bí mật**:
- Connection name logic, transport, model hệ thống (nếu liên quan).
- Thời gian khởi tạo, kết quả discovery, timeout đã chọn.
- Số lần gọi `tools/call`, `resources/read`, `prompts/get` theo connection.
- Độ trễ p50/p95/p99, timeout rate, reconnect count và lỗi protocol.
- Correlation ID để nối câu hỏi người dùng tới các lần gọi model/MCP.

Không ghi token, HTTP Authorization header, password, private resource contents hoặc thông tin người dùng chưa được phép vào log. Một cái tên như `orders-http` có thể ghi log, nhưng với tên connection chứa định danh nhạy cảm vẫn cần chính sách che.

## 16. Những lỗi thiết kế thường gặp

### 16.1. Đặt một timeout cho mọi server

Một giá trị global có thể không phù hợp với cả `stdio` và HTTP. Customizer theo connection giúp đặt giới hạn riêng, nhưng phải dựa trên đo đạc và ngân sách request.

### 16.2. Cố cấu hình HTTP Authorization bằng clientInfo

`clientInfo` là metadata mô tả client, không phải credential. Truyền API key qua metadata hoặc description có thể làm lộ bí mật và **không chứng minh quyền**. Dùng security/transport layer.

### 16.3. Tin rằng tên config luôn bằng serverInfo name

Có thể khác nhau. Trước khi áp một policy, cần biết customizer nhận **connection name từ registry nào**, không so sánh với tên do remote server tự khai và coi là đáng tin.

### 16.4. Bật sampling/roots cho mọi connection

Capability này mở rộng quyền trao đổi của MCP Server với host. Chỉ bật theo connection đã được đánh giá và handler đã được kiểm soát.

### 16.5. Áp customizer sync cho một ứng dụng async

Bean `McpSyncClientCustomizer` có thể không tác động khi đang dùng async client. Kiểm tra `type` thực tế và điều kiện auto-config của phiên bản.

### 16.6. Tạo customizer nhiều nơi không kiểm soát thứ tự

Nếu hai customizer cùng sửa `requestTimeout`, kết quả phụ thuộc quy tắc áp dụng của starter và thứ tự bean. Nên có một đầu mối chính sách hoặc dùng thứ tự được framework hỗ trợ và test rõ ràng. Không dựa vào thứ tự tình cờ của classpath.

### 16.7. Cho rằng request timeout có nghĩa server đã dừng xử lý

Không chắc. Đặc biệt với `tools/call` có tác dụng phụ, timeout có thể xảy ra **sau khi backend hoàn tất**, nên cần idempotency và kiểm tra trạng thái nghiệp vụ.

### 16.8. Biến customizer thành lớp policy theo người dùng

Customizer thường tạo cấu hình **cho client connection**, không phải **cho request user**. Nếu principal/token/tenant thay đổi theo user, phải xử lý bằng lớp bảo mật, context propagation hoặc client registry theo identity; không lưu context một người vào singleton.

## 17. Bài thực hành: chính sách riêng cho ba MCP Server

**Bối cảnh:** một ứng dụng Spring AI dùng `ChatClient` để hỗ trợ doanh nghiệp. Host cần kết nối:

1. `policy-local`: MCP Server `stdio` cung cấp tài liệu công khai, phản hồi nhanh.
2. `orders-http`: MCP Server Streamable HTTP tra cứu đơn hàng, yêu cầu quyền theo user/tenant.
3. `analytics-http`: MCP Server Streamable HTTP trả số liệu tổng hợp, có thể chạy truy vấn chậm hơn.

**Yêu cầu:**

1. Khai báo connection có tên rõ ràng và endpoint/executable từ biến môi trường.
2. Tạo một `McpConnectionPolicies` ánh xạ timeout ví dụ `3s`, `15s` và `30s`, không bật sampling/roots cho các connection chưa phê duyệt.
3. Viết bean `McpSyncClientCustomizer` trong ứng dụng sync; nếu chọn async, dùng `McpAsyncClientCustomizer` tương ứng.
4. Phân biệt những thuộc tính customizer thực sự cấu hình được ở client spec và những thuộc tính phải đặt ở HTTP transport/secret manager.
5. Chạy thử MCP Server local và server remote giả lập; xác nhận mỗi connection được áp timeout đúng.
6. Dùng MCP Client khám phá `tools/list`, `resources/list` hoặc `prompts/list` theo capability server.
7. Cung cấp cho `ChatClient` chỉ những tool callbacks hợp lệ của user; không tự đưa tài liệu/prompt vào model nếu chưa đọc/kiểm tra.
8. Mô phỏng remote server không kết nối, sai token, timeout, mất session, xung đột tên tool và tắt ứng dụng.
9. Thiết kế cơ chế đảm bảo token theo user không bị dùng chéo, và retry tool có tác dụng phụ không tạo thao tác lặp.
10. Lưu báo cáo thử nghiệm: mapping name → policy, độ trễ p95, lỗi, trạng thái cleanup và những khác biệt API phụ thuộc phiên bản SDK.

**Tiêu chí hoàn thành:** từng client nhận policy riêng có thể kiểm chứng; cấu hình giao thức/transport đúng vai trò; không có bí mật trong mã nguồn/log; host không cấp công cụ ngoài quyền; mất kết nối được phản ánh trung thực; vòng đời client/process được giải phóng đúng cách.

## 18. Checklist trước khi triển khai

- [ ] Tên connection ổn định, khác nhau và có mapping policy rõ ràng.
- [ ] Dùng Spring AI MCP Client starter/BOM tương thích với MCP Java SDK.
- [ ] Xác định dùng `SYNC` hay `ASYNC`; đăng ký customizer đúng loại.
- [ ] Xác minh chữ ký và package customizer của **phiên bản thực tế**.
- [ ] Có timeout riêng theo connection và ngưỡng tổng cho người dùng.
- [ ] Phân biệt timeout client với TCP/TLS/proxy timeout ở transport.
- [ ] Không đặt token người dùng trong client singleton hoặc `clientInfo`.
- [ ] Cấu hình HTTPS/stdio executable và quyền process với nguyên tắc quyền tối thiểu.
- [ ] Không bật sampling, roots hoặc elicitation ngoài phạm vi được duyệt.
- [ ] Duyệt đủ trang danh mục MCP, xử lý reconnect/session/cache.
- [ ] Chọn tool callback theo connection và quyền; kiểm tra trùng tên tool.
- [ ] Xử lý lỗi không bịa kết quả, retry có giới hạn, idempotency cho thao tác có tác dụng phụ.
- [ ] Kiểm thử shutdown giải phóng process, session và kết nối.
- [ ] Log correlation ID/metric theo connection nhưng không lộ bí mật.

## 19. Tổng kết

- **MCP Client customizer** cho phép điều chỉnh **client spec tại lúc xây dựng**, với chính sách có thể khác nhau cho từng connection mà Spring AI quản lý.
- `McpSyncClientCustomizer` và `McpAsyncClientCustomizer` là hai hướng mở rộng cần dùng **đúng loại client** và đúng phiên bản starter.
- Tên kết nối trong ứng dụng là khóa hữu ích để tra policy; nó **không phải** danh tính bảo mật của MCP Server và không nhất thiết trùng `serverInfo.name`.
- **Client-level timeout/capabilities** khác với **transport-level TLS/OAuth/proxy/stdio command**. Không cố dùng customizer để thay mọi tầng.
- Customizer thường không chạy mỗi request và không phù hợp để chứa access token hoặc principal riêng của người dùng.
- Khi nhiều MCP Server cùng công bố tools, host phải quản lý **quyền, tên công cụ, cache và lỗi từng kết nối** trước khi đưa callback vào `ChatClient`.
- Đo p95/p99, kiểm thử server lỗi, sai credential, reconnect, timeout và cleanup để chứng minh customizer tạo ra hành vi đúng trong vận hành.

**Câu hỏi tự kiểm tra:** Trong một ứng dụng có `policy-local` và `orders-http`, bạn đặt customizer timeout 3 giây cho `policy-local` và 15 giây cho `orders-http`. Sau đó hai người dùng truy cập `orders-http` nhưng nhận dữ liệu chéo tenant. Có nên sửa timeout customizer để giải quyết? **Không.** Timeout chỉ giới hạn thời gian chờ, không kiểm tra danh tính. Cần xem lại cơ chế xác thực/token theo request, truyền principal tới backend, kiểm tra quyền ở MCP Server và chính sách chia sẻ client/session giữa người dùng.
