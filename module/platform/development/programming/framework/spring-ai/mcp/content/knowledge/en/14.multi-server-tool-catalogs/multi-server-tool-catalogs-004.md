# Xử lý trùng tên qua McpToolNamePrefixGenerator

Trong chương **Kết nối nhiều server và quản lý danh mục công cụ** của module **SPRING_AI_MCP**, bài này tập trung vào một tình huống rất dễ gặp: **nhiều MCP Server cùng công bố tool có một tên giống nhau**, chẳng hạn `search`. Khi Spring AI tập hợp các công cụ từ nhiều MCP Client để cung cấp cho `ChatClient`, mô hình cần nhìn thấy các định danh **không mơ hồ** để chọn đúng công cụ. `McpToolNamePrefixGenerator` là điểm mở rộng của Spring AI giúp giải quyết xung đột tên trong danh mục công cụ MCP.

Spring AI tích hợp **Model Context Protocol (MCP)** để ứng dụng AI sử dụng **tools, resources và prompts** theo một hợp đồng chung, bất kể MCP Server chạy qua `stdio` hay Streamable HTTP. Nhưng chính vì nhiều server có thể cùng cung cấp khả năng tương tự, host phải giải quyết các vấn đề về **tên công cụ, lựa chọn server, nguồn gốc schema, quyền truy cập và khả năng gọi đúng tool**. Trùng tên không chỉ làm model nhầm lẫn; trong những luồng gọi công cụ tự xây, nó có thể dẫn đến việc **gọi nhầm công cụ trên server khác**.

Bài này giải thích hành vi mặc định của `DefaultMcpToolNamePrefixGenerator`, cách tùy biến `McpToolNamePrefixGenerator`, ý nghĩa của tiền tố, cách phối hợp với `McpToolFilter` và `ChatClient`, cùng những trường hợp mà prefix **không đủ để đảm bảo an toàn**.

> **Phạm vi phiên bản:** Các API `org.springframework.ai.mcp.McpToolNamePrefixGenerator`, `DefaultMcpToolNamePrefixGenerator`, `McpConnectionInfo` và `McpToolFilter` được minh họa dựa trên tài liệu Spring AI **1.1.x/2.x dành cho MCP Client truyền thống (legacy)**. Với kết nối dùng giao thức **MCP 2026-07-28 (modern)** trong dòng Spring AI mới, điểm mở rộng là **`McpModernToolNamePrefixGenerator`**, không phải interface legacy. Vì vậy cần kiểm tra Spring AI BOM, MCP Java SDK và loại kết nối trước khi áp dụng. Những mã server, URI và nội dung tool dùng trong bài là dữ liệu giả lập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao MCP Server khác nhau có thể cùng công bố `search` hoặc `get_status` mà không vi phạm hợp đồng riêng của từng server.
2. Phân biệt **tên công cụ gốc trong MCP Server** và **tên callback mà host cung cấp cho model**.
3. Mô tả hành vi tự khử trùng của `DefaultMcpToolNamePrefixGenerator`: chuẩn hóa tên, phát hiện trùng và gán alias như `alt_1_search`.
4. Hiểu chữ ký `prefixedToolName(McpConnectionInfo, Tool)` và những metadata có thể sử dụng khi tùy biến.
5. Đăng ký bean `McpToolNamePrefixGenerator` để dùng prefix dễ hiểu, ổn định theo chính sách ứng dụng.
6. Đánh giá rủi ro của `McpToolNamePrefixGenerator.noPrefix()` và các trường hợp trùng tên giữa **MCP tools** và **`@Tool` cục bộ**.
7. Dùng `McpToolFilter` để kiểm soát những công cụ được xuất, không coi prefix là cơ chế phân quyền.
8. Kết nối danh mục nhiều server vào `ChatClient` và kiểm tra đường ánh xạ **alias → callback → MCP Server gốc**.
9. Thiết kế kiểm thử cho tên dài, ký tự đặc biệt, server restart, thay đổi thứ tự discovery, công cụ mới và xung đột xuyên phiên bản.
10. Phân biệt tên của **legacy** và **modern MCP connections** khi nâng cấp Spring AI.

## 2. Tình huống: hai server cùng có tool search

Giả sử hệ thống trợ lý doanh nghiệp kết nối hai MCP Server:

- **`orders-mcp`:** server nghiệp vụ, tool `search` tìm đơn hàng và `lookup_order` xem trạng thái đơn.
- **`knowledge-mcp`:** server tài liệu, tool `search` tìm bài hướng dẫn và `read_article` mở tài liệu.

Mỗi MCP Server có danh mục riêng. Khi một MCP Client hỏi `tools/list`, cả hai server đều có quyền dùng tên `search` **trong phạm vi của chính mình**.

```json
{
  "tools": [
    {
      "name": "search",
      "description": "Tìm đơn hàng theo từ khóa",
      "inputSchema": {
        "type": "object",
        "properties": {
          "query": {"type": "string"}
        },
        "required": ["query"]
      }
    }
  ]
}
```

Tài liệu server cũng có:

```json
{
  "tools": [
    {
      "name": "search",
      "description": "Tìm tài liệu hỗ trợ theo từ khóa",
      "inputSchema": {
        "type": "object",
        "properties": {
          "query": {"type": "string"}
        },
        "required": ["query"]
      }
    }
  ]
}
```

Hai đoạn trên là **phần `result` rút gọn** của phản hồi `tools/list`, không phải toàn bộ JSON-RPC response.

Vấn đề xuất hiện khi host dùng một `ChatClient` và muốn đưa **cả hai** tool vào cùng danh mục cho mô hình. Nếu danh mục có hai định nghĩa cùng tên `search`, model và hệ thống gọi tool khó xác định chính xác callback nào cần thực thi.

```mermaid
flowchart LR
    A[MCP Server đơn hàng] -->|search| C[Spring AI MCP Client A]
    B[MCP Server tài liệu] -->|search| D[Spring AI MCP Client B]
    C --> P[Tool Callback Provider]
    D --> P
    P -->|Đổi tên, lọc, gom catalog| H[ChatClient / ChatModel]
    H -->|Tên alias duy nhất| P
```

Một chiến lược đặt tên dễ hiểu là:

| Nguồn | Tên công cụ gốc | Tên model nhìn thấy |
|---|---|---|
| orders-mcp | `search` | `orders_search` |
| knowledge-mcp | `search` | `knowledge_search` |
| orders-mcp | `lookup_order` | `orders_lookup_order` |
| knowledge-mcp | `read_article` | `knowledge_read_article` |

Đây là **đề xuất prefix tùy biến**. Hành vi **mặc định** của Spring AI có thể cho các tên như `search`, `alt_1_search`, chứ **không mặc nhiên dùng `orders_` hay `knowledge_`**.

## 3. Ba lớp tên không nên nhầm

Trong một ứng dụng có nhiều server, những giá trị sau đóng vai trò khác nhau:

| Lớp tên | Ví dụ | Do ai xác định? | Dùng để làm gì? |
|---|---|---|---|
| Connection name | `orders-http` | Cấu hình Spring Boot MCP Client | Quản lý kết nối, transport, timeout |
| MCP server name | `orders-mcp` | Server gửi trong `serverInfo` của khởi tạo | Metadata mô tả server |
| MCP tool name | `search` | Server công bố qua `tools/list` | Tên gửi tới `tools/call` của server đó |
| Host tool callback name | `orders_search` | Spring AI prefix generator/tool adapter | Tên mà ChatModel nhìn thấy và gọi |
| Local Java tool name | `search` hoặc `audit_search` | `@Tool`/ToolDefinition ở host | Công cụ chạy tại host, không thuộc MCP catalog |

**MCP Server không cần đổi `tools/list` để host đặt prefix.** Prefix thường được thêm khi MCP Client integration tạo **ToolCallback ở phía host**. Lời gọi tới server gốc vẫn phải dùng tên `search` mà server đã công bố.

### 3.1. Tên alias không phải danh tính bảo mật

Một endpoint độc hại có thể khai `serverInfo.name = "orders-mcp"`. Vì vậy không được dùng tên server tự khai để **cấp quyền**. Danh tính thực phải được kiểm tra qua transport, TLS, identity, endpoint allowlist và chính sách hạ tầng.

Prefix giúp **phân biệt định danh công cụ trong host**; nó không chứng minh server đáng tin, không giới hạn quyền truy cập và không thay thế lọc danh mục.

### 3.2. Cùng tên nhưng không cùng ý nghĩa

Hai tool `search` có thể có schema giống nhau nhưng kết quả thuộc hai miền khác nhau. Việc đổi tên phải đi kèm mô tả rõ, ví dụ:

- `orders_search`: “Tìm đơn hàng thuộc phạm vi quyền của caller”.
- `knowledge_search`: “Tìm tài liệu hướng dẫn đã được duyệt”.

Nếu chỉ đặt tên khác mà `description` vẫn chung chung, model vẫn có thể chọn nhầm. **Tên và mô tả bổ trợ cho nhau**; phân quyền nghiệp vụ vẫn được server kiểm tra.

## 4. McpToolNamePrefixGenerator hoạt động ở đâu?

Trong Spring AI MCP Client integration, các client được tự động tạo từ cấu hình nhiều connection. Khi danh mục công cụ được khám phá, một provider có thể sinh các `ToolCallback` tương ứng. `McpToolNamePrefixGenerator` tham gia vào bước **xác định tên callback được xuất ra**.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant P as MCP ToolCallbackProvider
    participant A as orders-mcp
    participant B as knowledge-mcp
    participant N as McpToolNamePrefixGenerator
    participant M as ChatModel

    H->>P: Yêu cầu tool callbacks
    P->>A: tools/list
    A-->>P: search, lookup_order
    P->>B: tools/list
    B-->>P: search, read_article
    P->>N: prefixedToolName(connectionInfo, tool)
    N-->>P: Alias duy nhất cho host
    P-->>H: ToolCallbacks với tên đã xử lý
    H->>M: Prompt và tool definitions
    M-->>H: Gọi orders_search(query)
    H->>P: Execute callback theo alias
    P->>A: tools/call(name=search, arguments=query)
    A-->>P: Tool result
    P-->>H: Kết quả công cụ
```

Sơ đồ minh họa một triển khai **custom prefix**. Thứ tự discovery và cách cache có thể khác giữa các phiên bản starter.

**Ranh giới quan trọng:** `McpToolNamePrefixGenerator` **không đổi trực tiếp hợp đồng trên MCP Server**. Nó đổi tên callback được dùng trong host, còn cơ chế adapter nhớ thông tin client/server/tool để gửi `tools/call` tới đúng nguồn và đúng tên gốc.

Nếu một ứng dụng tự xây tool router ngoài Spring AI adapter, ứng dụng phải tự bảo đảm cả hai phép ánh xạ:

1. Alias của model → callback/connection được phép.
2. Callback/connection → tên tool gốc và `arguments` đúng `inputSchema`.

## 5. Hành vi mặc định của DefaultMcpToolNamePrefixGenerator

Theo tài liệu Spring AI MCP Client Boot Starter, nếu **không cung cấp bean `McpToolNamePrefixGenerator` tùy chỉnh**, starter sử dụng `DefaultMcpToolNamePrefixGenerator` để tránh xung đột giữa các MCP client connections.

### 5.1. Những việc generator mặc định thực hiện

1. Thu thập và theo dõi tên công cụ đã sử dụng trong tập connection mà provider quản lý.
2. Chuẩn hóa ký tự không hợp lệ theo quy tắc phiên bản, ví dụ `my-special-tool` thành `my_special_tool`.
3. Nếu tên chưa có xung đột, giữ tên gọn, ví dụ `search`.
4. Nếu có tên trùng từ connection khác, dùng tiền tố đánh số như `alt_1_search`, `alt_2_search`.
5. Bảo đảm tính thread-safe và tính lặp lại đối với **cùng tổ hợp (client, server, tool)** trong vòng đời generator.
6. Giữ tên cuối trong giới hạn **64 ký tự** theo cách chuẩn hóa/rút gọn của implementation.

Bảng hành vi minh họa:

| Tình huống | Tên gốc | Tên host có thể thấy |
|---|---|---|
| Tool đầu tiên không trùng | `search` | `search` |
| Tool `search` thứ hai | `search` | `alt_1_search` |
| Tool `search` thứ ba | `search` | `alt_2_search` |
| Tool có dấu gạch nối | `my-special-tool` | `my_special_tool` |
| Tool tên rất dài | Chuỗi dài trên 64 ký tự | Được xử lý để phù hợp giới hạn theo bản SDK |

Các giá trị `alt_1`/`alt_2` là ví dụ về **hành vi khử trùng mặc định**, không phải nhãn nghiệp vụ ổn định có ý nghĩa “đơn hàng” hay “tài liệu”.

### 5.2. Tính idempotent không đồng nghĩa tên ổn định giữa mọi lần triển khai

Generator mặc định đảm bảo cùng tổ hợp connection/server/tool nhận lại tên đã gán trong phạm vi cơ chế của nó. Tuy nhiên, khi **thứ tự server khởi tạo/khám phá thay đổi** hoặc catalog thay đổi sau restart, server nào có `search` không tiền tố có thể khác lần trước.

Ví dụ:

- Lần A: orders-mcp được khám phá trước → `search`; knowledge-mcp → `alt_1_search`.
- Lần B: knowledge-mcp được khám phá trước → `search`; orders-mcp → `alt_1_search`.

Đây là **rủi ro về tên alias dựa trên thứ tự phát hiện**, không phải khẳng định chắc chắn về thứ tự auto-configuration của mọi phiên bản.

Nếu prompt lưu sẵn, workflow tự động hoặc test dùng một tên **phải ổn định xuyên deployment**, hãy cân nhắc generator tùy chỉnh với prefix có ý nghĩa và kiểm thử tương thích.

### 5.3. Chuẩn hóa cũng có thể tạo va chạm

Hai tên ban đầu khác nhau có thể giống nhau sau chuẩn hóa:

```text
my-special-tool  -> my_special_tool
my_special_tool  -> my_special_tool
```

Generator cần xử lý xung đột **sau** bước chuẩn hóa. Không chỉ so sánh raw name. Với custom generator, cần có unit test cho cùng tình huống và cho trường hợp hai URI/server khác nhau tạo cùng prefix.

### 5.4. Giới hạn 64 ký tự

Nhiều model provider giới hạn độ dài và tập ký tự của tool name. Spring AI default generator bảo đảm không quá 64 ký tự theo quy tắc được tài liệu mô tả; cách rút gọn cụ thể có thể thay đổi theo bản phát hành.

Khi tự viết generator, không được giả định framework sẽ tự sửa mọi chuỗi tùy chỉnh. Hãy:

- Tính cả độ dài prefix, dấu phân cách và tool name.
- Kiểm tra tên sau chuẩn hóa **không rỗng**.
- Đảm bảo không tạo hai tên giống nhau khi rút gọn.
- Dùng một hash ổn định hoặc cơ chế fail-fast nếu cần.
- Có regression test về độ dài và ký tự theo **model provider thực**.

**Không tự cắt đầu/cuối chuỗi một cách thiếu kiểm tra**, vì hai tool tên dài có thể biến thành một tên giống nhau.

## 6. McpToolNamePrefixGenerator: interface và dữ liệu đầu vào

Trong API legacy của Spring AI, interface ở package:

```java
import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
```

Phương thức chính có chữ ký:

```java
String prefixedToolName(
    McpConnectionInfo connectionInfo,
    io.modelcontextprotocol.spec.McpSchema.Tool tool
);
```

`McpConnectionInfo` mang metadata liên quan tới kết nối, thường gồm:

| Thuộc tính | Nội dung | Lưu ý sử dụng |
|---|---|---|
| `clientCapabilities` | Khả năng MCP Client đã khai | Không phải server identity |
| `clientInfo` | Tên, phiên bản client | Không nhất thiết là tên connection trong YAML |
| `initializeResult` | Kết quả khởi tạo, có `serverInfo` | Có thể lấy tên/phiên bản server |
| `serverInfo().name()` | Tên do server khai báo | Không dùng như chứng cứ xác thực |
| `serverInfo().version()` | Phiên bản do server công bố | Không tự đảm bảo đổi phiên bản là đổi quyền |
| `tool.name()` | Tên tool gốc từ `tools/list` | Dùng để tạo alias, cần giữ ánh xạ gọi server |

**Quan trọng:** chữ ký trên **không có tham số `connectionName` độc lập**. Không tự viết ví dụ dựa vào `connectionInfo.connectionName()` khi chưa kiểm tra phiên bản có cung cấp thuộc tính đó. Connection name trong YAML, client info và server info là ba đối tượng có thể khác nhau.

### 6.1. Ba chiến lược prefix thường dùng

| Chiến lược | Ví dụ kết quả | Khi phù hợp | Hạn chế |
|---|---|---|---|
| **Mặc định, tránh trùng** | `search`, `alt_1_search` | Ứng dụng nhỏ, không phụ thuộc alias cố định | Alias thứ tự có thể khó đọc |
| **Theo nhóm nghiệp vụ** | `orders_search`, `knowledge_search` | Nhiều server, cần tên ổn định dễ hiểu | Phải quản lý mapping và tránh trùng |
| **Theo tên + phiên bản server** | `orders_v1_2_search` | Muốn phân biệt các thế hệ API song song | Tên dài, thay version dễ phá workflow |

Đối với ứng dụng production có prompt, cache hoặc workflow tham chiếu tên tool, **prefix theo miền nghiệp vụ được quản lý** thường dễ kiểm soát hơn tiền tố đếm thứ tự. Nhưng cần nhớ server-supplied name không tự đáng tin và có thể không duy nhất.

## 7. Chuẩn bị Spring AI host với nhiều MCP connections

Phần này xây dựng ứng dụng Spring Boot đóng vai **MCP Client** và host `ChatClient`. MCP Server không nhất thiết chạy model.

### 7.1. Maven dependency

Ví dụ trích đoạn POM sử dụng Spring AI BOM phù hợp phiên bản:

```xml
<properties>
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-ai.version>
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

- `spring-ai-starter-mcp-client` tạo MCP Clients và hỗ trợ tool callback integration ở các phiên bản phù hợp.
- `spring-ai-starter-model-openai` chỉ là **một ví dụ model provider** để `ChatClient` có thể sử dụng tool calling.
- Với transport WebFlux, có thể chọn `spring-ai-starter-mcp-client-webflux` thay cho client starter chuẩn khi yêu cầu.
- Không tự trộn các bản Spring AI, Spring Boot và MCP Java SDK không tương thích.

### 7.2. application.yml: HTTP + stdio

```yaml
spring:
  application:
    name: support-host
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
    mcp:
      client:
        type: SYNC
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            orders-http:
              url: ${ORDERS_MCP_BASE_URL}
              endpoint: /mcp
        stdio:
          connections:
            knowledge-local:
              command: java
              args:
                - -jar
                - ${KNOWLEDGE_MCP_JAR}
```

Ở cấu hình Spring AI 1.1.x/2.1:

- `orders-http` và `knowledge-local` là **connection names** do host quy định.
- Với Streamable HTTP, `url` là **base URL**, còn `endpoint` là đường dẫn suffix, mặc định thường là `/mcp`. Tránh nối `/mcp` hai lần.
- `stdio` khởi chạy executable trên máy/container của host.
- `type: SYNC` chọn các MCP Client đồng bộ; không trộn sync/async trong cùng auto-config nếu starter phiên bản đó không hỗ trợ.
- `toolcallback.enabled` bật tích hợp callback nhưng không tự cấp mọi công cụ cho mọi `ChatClient`.

Biến môi trường ví dụ:

```text
ORDERS_MCP_BASE_URL=https://orders-mcp.example.internal
KNOWLEDGE_MCP_JAR=/opt/mcp/knowledge-server.jar
AI_CHAT_MODEL=<model ID có tool calling>
OPENAI_API_KEY=<secret từ secret manager>
```

**Không đặt access token MCP trong prompt hoặc tool name.** Cấu hình xác thực HTTP/mTLS và quyền process `stdio` ở lớp transport/security thích hợp.

### 7.3. Trình tự discovery và tập hợp catalog

Ứng dụng có thể khởi tạo nhiều MCP Client, mỗi client kết nối một server. Khi provider được dùng, nó khám phá tools trên từng connection, áp dụng filter/prefix, rồi tạo callbacks.

```mermaid
flowchart TB
    C1[Client orders-http] --> L1[tools/list: search, lookup_order]
    C2[Client knowledge-local] --> L2[tools/list: search, read_article]
    L1 --> F[McpToolFilter]
    L2 --> F
    F --> N[McpToolNamePrefixGenerator]
    N --> P[SyncMcpToolCallbackProvider]
    P --> H[ChatClient]
    H --> M[ChatModel]
```

Sơ đồ thể hiện **luồng logic**. Vị trí thực tế khi filter/prefix được áp dụng có thể tùy implementation, nhưng kết quả cuối phải là một tập callback có tên không trùng và chỉ gồm những tool được phép.

## 8. Cách đơn giản nhất: giữ generator mặc định

Nếu hai server chỉ có một vài công cụ và ứng dụng không dựa vào alias cố định, hãy **không khai báo bean custom generator**. Starter sẽ dùng `DefaultMcpToolNamePrefixGenerator` theo hành vi mặc định.

Ưu điểm:
- Ít mã tùy biến phải bảo trì.
- Có cơ chế xử lý trùng tên giữa các MCP connection.
- Có sẵn chuẩn hóa và giới hạn độ dài theo SDK.
- Được tích hợp vào cả provider đồng bộ và bất đồng bộ khi bản starter hỗ trợ.

Nhược điểm:
- `alt_1_search` không cho biết nó tìm đơn hay tìm tài liệu.
- Tên alias không thuận tiện để đặt trong prompt mẫu, workflow hoặc audit.
- Nếu thêm server mới, thứ tự discovery có thể ảnh hưởng alias được cấp.
- Cơ chế này **không biết tất cả tool Java `@Tool` cục bộ của host**.

Một ứng dụng không nên hardcode “`alt_1_search` luôn là server tài liệu” nếu điều đó chưa được cố định bằng cấu hình/test và dữ liệu của phiên bản SDK. Khi yêu cầu có tên ổn định, hãy chọn prefix tường minh.

## 9. Tạo custom McpToolNamePrefixGenerator

Ví dụ dưới đây dùng **mapping giữa tên server đã được ứng dụng cho phép và alias nghiệp vụ**. Khi gặp server không nằm trong danh sách, generator **từ chối** thay vì tạo tên tùy ý.

### 9.1. Implementation với @Bean

```java
package example.support;

import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpNamingConfiguration {

    @Bean
    McpToolNamePrefixGenerator stableBusinessToolNames() {
        return (connectionInfo, tool) -> {
            String reportedServerName = connectionInfo
                .initializeResult()
                .serverInfo()
                .name();

            String prefix = switch (reportedServerName) {
                case "orders-mcp" -> "orders";
                case "knowledge-mcp" -> "knowledge";
                default -> throw new IllegalStateException(
                    "MCP server chưa được cấu hình tên tool: "
                    + reportedServerName
                );
            };

            String originalName = tool.name();

            if (!originalName.matches("[A-Za-z][A-Za-z0-9_]{0,39}")) {
                throw new IllegalArgumentException(
                    "Tool name không phù hợp chính sách: "
                    + originalName
                );
            }

            String exposedName = prefix + "_" + originalName;

            if (exposedName.length() > 64) {
                throw new IllegalArgumentException(
                    "Tool name vượt giới hạn: " + exposedName
                );
            }

            return exposedName;
        };
    }
}
```

**Ví dụ này dành cho API legacy** có `prefixedToolName(McpConnectionInfo, Tool)`. Nó dùng Java switch expression và regex để giới hạn danh mục công cụ phù hợp hệ thống demo.

Kết quả:

| `serverInfo.name` | Tên MCP tool | Tên callback |
|---|---|---|
| `orders-mcp` | `search` | `orders_search` |
| `knowledge-mcp` | `search` | `knowledge_search` |
| `orders-mcp` | `lookup_order` | `orders_lookup_order` |
| `knowledge-mcp` | `read_article` | `knowledge_read_article` |

Một số lựa chọn thiết kế **có chủ ý**:

1. **Prefix ngắn, theo miền nghiệp vụ:** giúp model và người vận hành nhận biết nguồn.
2. **Tên ổn định:** không phụ thuộc bộ đếm `alt_1`.
3. **Không tự nhận server lạ:** trường hợp không rõ sẽ báo lỗi; ứng dụng phải xem xét việc bổ sung nguồn mới.
4. **Giới hạn ký tự và chiều dài:** không tạo định danh không hợp lệ cho model/provider.
5. **Không biến metadata thành quyền:** chỉ dùng tên server để **đặt alias**, không cấp quyền truy cập.
6. **Không tự cắt tên:** bản demo từ chối tên không hợp lệ để tránh collision sau truncation.

### 9.2. Hạn chế quan trọng: serverInfo.name có thể trùng hoặc bị giả mạo

`serverInfo.name` là giá trị **do MCP Server báo cáo**. Nếu hai connection tới hai server cùng khai `orders-mcp` và cùng tool `search`, generator trên tạo **cùng alias `orders_search`**; cần kiểm tra trùng toàn catalog và fail-fast.

Vì thế nên:
- Ghim endpoint, certificate/identity và danh sách server được phép kết nối.
- Kiểm tra alias thực tế sau khi tất cả công cụ đã được khám phá.
- Không dùng tên server tự khai làm cơ chế phân quyền.
- Khi hai connection hợp lệ có `serverInfo.name` giống nhau, dùng cơ chế ánh xạ danh tính connection riêng của ứng dụng hoặc lựa chọn alias/adapter phù hợp phiên bản, không cố suy ra connection name từ `McpConnectionInfo` nếu API không cung cấp.

### 9.3. Đừng tự biến tên phiên bản thành quyền

Tài liệu Spring AI đưa ra cách ghép tên server và version, ví dụ `serverName + "_v" + serverVersion + "_" + toolName`. Phương án này có ích khi chạy nhiều phiên bản công cụ song song, nhưng vẫn cần:
- Chuẩn hóa dấu chấm, dấu gạch nối và ký tự không hợp lệ.
- Kiểm tra độ dài tối đa 64 ký tự.
- Kiểm tra tên phiên bản do server báo có đáng tin trong hệ thống triển khai không.
- Quản lý **breaking change** khi server nâng phiên bản, khiến tên tool đổi và prompt/tool cache cũ không còn tương thích.

Không tự xem server version là version của giao thức MCP.

## 10. Đăng ký noPrefix: chỉ dùng khi thực sự cần

Spring AI có factory:

```java
McpToolNamePrefixGenerator.noPrefix()
```

Để bỏ hoàn toàn tiền tố trong bản starter hỗ trợ bean này:

```java
package example.support;

import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NoPrefixMcpConfiguration {

    @Bean
    McpToolNamePrefixGenerator mcpToolNamePrefixGenerator() {
        return McpToolNamePrefixGenerator.noPrefix();
    }
}
```

**Không đăng ký đồng thời bean trên và `stableBusinessToolNames()` của mục trước.** Chọn **một** chiến lược naming cho cùng ứng dụng/context. Nếu đã cung cấp nhiều bean cùng loại mà không có quy tắc lựa chọn rõ, auto-config có thể không biết sử dụng bean nào.

### 10.1. Vì sao noPrefix rủi ro?

Khi hai MCP Server đều xuất tool `search`, noPrefix khiến host gặp **hai callback cùng tên**. Theo tài liệu Spring AI, tổ hợp này có thể dẫn đến `IllegalStateException` khi resolve danh mục/callback; không nên mong framework luôn tự chọn đúng một cái.

```text
orders-mcp:     search
knowledge-mcp:  search
                 ↓
noPrefix() → tên callback trùng "search"
                 ↓
xung đột, lỗi giải quyết tools
```

Vì vậy:
- Chỉ cân nhắc `noPrefix()` khi **đảm bảo tập công cụ không trùng tên** và có regression test.
- Không tắt prefix chỉ vì muốn giữ prompt cũ ngắn.
- Nếu cần một tên legacy duy nhất, có thể lọc bỏ hoặc đổi tên các công cụ khác.
- Không dùng noPrefix như cách “giữ quyền ưu tiên” cho server tin cậy.

**Bảo mật:** lỗi trùng tên cần được phát hiện trước khi model được gọi, thay vì để hệ thống tự quyết định ngầm và có nguy cơ chạy tool khác.

## 11. Phân biệt trùng giữa MCP servers và trùng với @Tool cục bộ

Đây là khác biệt quan trọng. `DefaultMcpToolNamePrefixGenerator` **chỉ nhìn thấy công cụ mà MCP callback provider đang gom**, không nắm toàn bộ các phương thức `@Tool` cục bộ đã đăng ký riêng ở host.

Giả sử:

- MCP Server `orders-mcp` có tool `search`.
- Host Java có một `@Tool(name = "search")` để tìm trong dữ liệu cục bộ.

Generator MCP có thể giữ tên MCP là `search`, vì trong tập **MCP** không có trùng. Nhưng khi host đưa cả tool local và remote cho `ChatClient`, hai cái vẫn trùng.

| Tình huống | DefaultMcpToolNamePrefixGenerator xử lý? | Cần làm thêm |
|---|---|---|
| Hai MCP Server cùng `search` | **Có**, trong phạm vi provider MCP | Xác minh alias và quyền |
| MCP Server `search`, local `@Tool(name="search")` | **Không tự xử lý trọn vẹn** | Đổi tên local/remote hoặc lọc |
| Hai local `@Tool` cùng tên | Không phải nhiệm vụ của MCP generator | Quản lý tên trong tool registry local |
| Một MCP server phát hai tool raw name trùng | Catalog server không hợp lệ/mơ hồ | Sửa server hoặc fail-fast |
| Legacy MCP và modern MCP có alias trùng | Phụ thuộc cơ chế hai loại connection | Cần kiểm tra toàn bộ tập callbacks |
| Tên trùng sau chuẩn hóa `-` → `_` | Phải kiểm tra sau normalization | Kiểm thử alias cuối cùng |

### 11.1. Hành vi bảo vệ của ChatClient

Trong dòng Spring AI hiện hành, `ChatClient` khi dùng `.tools(...)` hoặc `.defaultTools(...)` thực hiện kiểm tra tập callbacks được ghép, và có thể **ném `IllegalStateException` nếu có tên trùng**. Điều này giúp tránh gọi nhầm.

Tuy nhiên, nếu ứng dụng dùng `ChatModel.call()` trực tiếp hoặc một **tool-calling loop tự xây** rồi tự gắn `ToolCallingChatOptions`, kiểm tra tương tự **không nhất thiết được chạy**. Trong một số đường gọi, khi hai callback cùng tên, hệ thống resolve theo tên và **callback đứng trước có thể được chọn âm thầm**.

**Kết luận thực tế:** khi trộn local + MCP tools ngoài `ChatClient`, ứng dụng phải **tự xác minh tính duy nhất của tên** hoặc dùng API validation chính thức như `ToolCallingChatOptions.validateToolCallbacks(...)` nếu phiên bản đang dùng cung cấp.

### 11.2. Cách tránh xung đột local/remote

- Đặt tên local có namespace rõ: `local_search_docs`.
- Cấu hình MCP custom generator để luôn sinh `orders_search`, `knowledge_search`.
- Dùng `McpToolFilter` bỏ một MCP tool nếu không cần xuất cho host.
- Tạo **bảng catalog cuối cùng** gồm local, legacy MCP, modern MCP và các adapter khác.
- Fail-fast nếu sau khi hợp nhất vẫn còn tên trùng.

Không dùng `SystemMessage` bảo model “ưu tiên tool này” làm cơ chế giải quyết định danh kỹ thuật. Model không thể bảo đảm dùng callback đúng khi registry chứa tên mơ hồ.

## 12. Kết hợp McpToolFilter với prefix

**Prefix giải quyết tên; filter quyết định công cụ nào được đưa vào danh mục.** Hai bước có mục đích riêng.

### 12.1. Vì sao cần filter?

Một server có thể công bố:
- `search`: chỉ đọc, phù hợp với trợ lý.
- `lookup_order`: chỉ đọc nhưng cần kiểm tra quyền.
- `delete_order`: thao tác có tác dụng phụ.
- `admin_dump`: chức năng quản trị không nên để model thấy.

Dù custom generator đổi thành `orders_admin_dump` thì nó vẫn là **một công cụ nhạy cảm**. Prefix không tự động loại bỏ nó. Cần filter theo chính sách và xác thực tại server.

### 12.2. McpToolFilter ví dụ

```java
package example.support;

import java.util.Set;
import org.springframework.ai.mcp.McpToolFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolFilterConfiguration {

    @Bean
    McpToolFilter approvedMcpTools() {
        Set<String> orderTools =
            Set.of("search", "lookup_order");
        Set<String> knowledgeTools =
            Set.of("search", "read_article");

        return (connectionInfo, tool) -> {
            String serverName = connectionInfo
                .initializeResult()
                .serverInfo()
                .name();

            return switch (serverName) {
                case "orders-mcp" ->
                    orderTools.contains(tool.name());
                case "knowledge-mcp" ->
                    knowledgeTools.contains(tool.name());
                default -> false;
            };
        };
    }
}
```

Đây là **catalog allowlist**, không phải authorization. Bởi server name đến từ metadata do server báo, cần xác minh identity của endpoint ở transport/security riêng. Hãy kiểm tra thêm tên connection/endpoint đã phê duyệt trong kiến trúc ứng dụng.

Không dùng mô tả do server công bố như một bảo đảm công cụ chỉ đọc. `description` và các tool hints có thể không phản ánh đầy đủ side effects. Các hành động có tác dụng phụ cần chính sách xác nhận, quyền và idempotency ở backend.

### 12.3. Thứ tự chính sách và tính duy nhất

Một quy trình hợp lý:

1. Chỉ kết nối server/endpoint được phê duyệt.
2. Khám phá danh mục `tools/list` của từng server.
3. Lọc theo tool allowlist phù hợp.
4. Tạo alias theo `McpToolNamePrefixGenerator`.
5. Kiểm tra trùng sau normalization/truncation.
6. Hợp nhất với local `@Tool`, các tool adapter và modern MCP.
7. Kiểm tra tập tool cuối cùng trước khi cấp cho model.
8. Gắn quyền thực thi và kiểm tra phía server khi lời gọi thật xảy ra.

Không tin rằng thứ tự chi tiết của framework luôn y như trên; đây là **mô hình kiểm tra đầu ra** mà ứng dụng cần đảm bảo. Khi đã xác minh theo API thật, log số công cụ được lọc và số alias trùng theo nguồn mà không ghi nội dung nhạy cảm.

## 13. Dùng tool callbacks trong ChatClient

Khi callback provider đã áp dụng filter/prefix, host cần **cấp tập callback đã được duyệt cho `ChatClient`**, không để model tự chọn từ mọi server.

### 13.1. Ví dụ theo Spring AI 2.x

Trong các bản Spring AI có `SyncMcpToolCallbackProvider` và `ChatClient.Builder.defaultTools(...)`:

```java
package example.support;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportChatConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            SyncMcpToolCallbackProvider mcpTools) {

        return builder
            .defaultSystem(
                "Chỉ dùng công cụ có trong danh mục được phép. "
                + "Nếu tool lỗi, hãy nêu rõ không xác minh được."
            )
            .defaultTools(mcpTools)
            .build();
    }
}
```

Trong một số dòng Spring AI 1.x, cách cấu hình tương đương là `.defaultToolCallbacks(provider)`. **Không dùng lẫn API theo bản khác**; kiểm tra chữ ký `ChatClient.Builder` của phiên bản đã khóa.

Cần hiểu:
- `SyncMcpToolCallbackProvider` tạo callback **phía host** từ danh mục MCP.
- `McpToolNamePrefixGenerator` chỉ định **tên host nhìn thấy** khi callbacks được tạo.
- Khi model gọi `orders_search`, callback phải gửi `tools/call` với `name="search"` tới MCP Server đơn hàng.
- `ChatClient` không tự nạp MCP resources hoặc prompts chỉ vì đã được cấp tools.

### 13.2. Cấp tools theo từng lượt gọi

Khi quyền user khác nhau, có thể thích hợp hơn nếu ứng dụng lựa chọn tools **per request** thay vì đặt mọi tool làm mặc định. API cụ thể tùy phiên bản, ví dụ `.tools(mcpTools)` trong Spring AI 2.x.

Tuy nhiên, **cấu hình một `McpToolFilter` bean thường là chính sách ở mức provider/application**, không tự đọc principal riêng của từng request. Với ứng dụng nhiều người dùng, cần lớp lựa chọn tool theo user được thiết kế riêng, và server vẫn kiểm tra authorization cho mỗi `tools/call`.

### 13.3. Bộ tên alias ảnh hưởng chất lượng tool selection

Một tên như `orders_search` thường gợi ngữ nghĩa rõ hơn `alt_1_search`. Nhưng một model chỉ chọn đúng tool nếu:
- Description giải thích rõ phạm vi dữ liệu.
- Schema đầu vào dễ điền, tham số bắt buộc chính xác.
- Không có tool quá giống nhau gây mơ hồ.
- Host không vượt giới hạn số lượng công cụ/token của provider.
- Prompt không bảo mô hình gọi một tên alias đã bị thay đổi sau deploy.

**Prefix là quyết định thiết kế catalog**, không chỉ là xử lý một exception kỹ thuật.

## 14. Kiểm tra luồng gọi: alias khác tên trên wire

Một sai lầm phổ biến là đổi tên host callback rồi gửi luôn alias đó sang MCP Server.

### 14.1. Định nghĩa gốc

MCP Server `orders-mcp` công bố:

```json
{
  "name": "search",
  "description": "Tìm đơn hàng theo từ khóa",
  "inputSchema": {
    "type": "object",
    "properties": {
      "query": {"type": "string"}
    },
    "required": ["query"]
  }
}
```

Ở host, generator đặt alias `orders_search`. ChatModel có thể trả:

```json
{
  "name": "orders_search",
  "arguments": {
    "query": "DH-1001"
  }
}
```

Đây là **lời gọi tool trong giao diện model/host**, không phải JSON-RPC `tools/call` trên kết nối đến MCP Server.

### 14.2. Request gửi tới MCP Server

Callback phải chuyển alias sang **tên gốc `search`** rồi gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 27,
  "method": "tools/call",
  "params": {
    "name": "search",
    "arguments": {
      "query": "DH-1001"
    }
  }
}
```

Nếu gửi `"name": "orders_search"` vào `tools/call` mà server chỉ có `search`, server có thể trả lỗi tool không tồn tại. Việc khôi phục alias → original name là trách nhiệm adapter/registry, không nên làm bằng cách yêu cầu LLM tự “bỏ prefix” trong câu trả lời.

### 14.3. Nên kiểm tra những gì trong integration test?

- `tools/list` thực từ orders-mcp vẫn có `search`.
- ToolCallback trong host có tên `orders_search`.
- Model được cấp đúng `orders_search` và schema tương ứng.
- Khi gọi callback đó, **server orders-mcp** nhận `tools/call(name="search")`.
- Khi gọi `knowledge_search`, **server knowledge-mcp** nhận `tools/call(name="search")`.
- Server không nhận nhầm `orders_search`/`knowledge_search` làm raw name trừ khi chính nó công bố tên đó.
- Cả hai server kiểm tra quyền nghiệp vụ của caller.

## 15. Những tình huống khó hơn việc trùng tên đơn giản

### 15.1. Hai server cùng tên serverInfo

Nếu hai server cùng báo `serverInfo.name = "orders-mcp"`, một generator gắn prefix theo server name có thể tạo alias trùng. Cần có một registry ánh xạ **connection identity đã xác minh → alias** thay vì suy từ tên do server tự khai, hoặc cho phép fail-fast để người vận hành sửa cấu hình.

### 15.2. Server thay đổi tên tool sau nâng cấp

Một server đổi `search` thành `search_orders` làm alias `orders_search` thành `orders_search_orders` với generator ghép tên. Prompt hoặc workflow dùng alias cũ sẽ lỗi dù transport vẫn hoạt động. Cần versioning, migration và test so sánh tool catalogs trước/sau deploy.

### 15.3. Nhiều server có tool tên tương tự nhưng khác schema

Một `search` nhận `{"query":"..."}`, server khác nhận `{"customerId":"..."}`. Hai callback phải giữ **đúng `inputSchema` của nguồn**. Đổi tên không được lắp schema của server này vào handler của server kia.

### 15.4. Tool mới xuất hiện khi client đang chạy

Nếu server phát `notifications/tools/list_changed` trong phiên bản hỗ trợ, MCP Client có thể cần làm mới catalog. Sau khi refresh:
- Một tool mới có thể tạo xung đột với alias đã cấp.
- Model/tool cache có thể còn giữ schema cũ.
- Prefix generator có thể cần duy trì mapping ổn định hoặc quy trình rebuild có kiểm soát.

Không mặc định `McpToolNamePrefixGenerator` tự gửi notification hay tự thay thế catalog đang dùng của `ChatClient`. Đây là trách nhiệm của lớp lifecycle/discovery.

### 15.5. Tool names từ nguồn không tin cậy

Tên như `"admin-delete-all"` hoặc một chuỗi dài kỳ lạ có thể vượt quy tắc model provider. Dùng filter/normalization và test. **Không dùng tên tool mô tả hành động để tự kết luận tool an toàn**. Xác minh nội dung và quyền bằng chính sách độc lập.

### 15.6. Số lượng tool lớn

Nếu mỗi server có hàng trăm tools, việc đưa tất cả vào `ChatClient` khiến prompt/tool catalog dài, giảm khả năng lựa chọn đúng và có thể vượt giới hạn API model. Ưu tiên filter theo use case, chọn công cụ cần thiết trong một lượt tương tác và tránh đổi tên động một cách khó dự đoán.

## 16. Modern MCP: McpModernToolNamePrefixGenerator khác legacy

Dòng Spring AI mới hỗ trợ kết nối dùng giao thức **MCP 2026-07-28** (thường được gọi là **modern**). Đường prefix cho modern **không dùng cùng interface** với legacy.

| Khía cạnh | Legacy connections | Modern connections |
|---|---|---|
| Điểm mở rộng | `McpToolNamePrefixGenerator` | `McpModernToolNamePrefixGenerator` |
| Mặc định thường thấy | Giữ tên đầu tiên, `alt_1_...` khi trùng | `<connection>_<tool>` |
| Ví dụ | `search`, `alt_1_search` | `orders_search`, `knowledge_search` |
| Filter liên quan | `McpToolFilter` | `McpModernToolFilter` |
| Tên sau prefix | Kiểm tra ràng buộc theo implementation | Giữ connection prefix, xử lý giới hạn/chuỗi dài theo modern |
| Xử lý khi dùng cả hai | Kiểm tra tên callback giữa các nguồn | Không dùng một bean legacy làm cấu hình modern |

Tài liệu Spring AI 2.1.0 nêu **modern tool names mặc định** ghép `connection name` và `tool name`, ví dụ `tickets_search`. Với tên dài, implementation dùng rút gọn ổn định và một hậu tố phân biệt để giảm va chạm. Customizer riêng có thể được khai báo bằng bean `McpModernToolNamePrefixGenerator`.

### 16.1. Không nhầm hai interface

```java
// Chỉ minh họa các kiểu khác nhau.
// Legacy:
McpToolNamePrefixGenerator legacyNames;

// Modern:
McpModernToolNamePrefixGenerator modernNames;
```

Đây là **khai báo type minh họa**, chưa phải đoạn cấu hình chạy độc lập. Khi host có modern connections, một bean `McpToolNamePrefixGenerator` tùy chỉnh **không tự áp dụng** cho chúng. Cần sử dụng `McpModernToolNamePrefixGenerator` theo API phiên bản đang cài.

Tương tự, `McpToolFilter` legacy không thay thế `McpModernToolFilter` modern. Ở dòng Spring AI 2.1.0, một ứng dụng có modern connections và cấu hình custom legacy filter phải đối chiếu yêu cầu khai báo modern filter riêng để tránh lỗi khởi động.

### 16.2. Dùng lẫn legacy và modern

Khi ứng dụng nhận tools từ cả hai thế hệ, phải kiểm tra **tính duy nhất của tên cuối cùng** sau khi hợp nhất. Spring AI có cơ chế phát hiện trùng giữa legacy và modern tools ở các đường tích hợp được hỗ trợ, nhưng không nên mặc định hệ thống custom callback hoặc local tools đã được xét đầy đủ.

Nếu dự án chỉ hỗ trợ Spring AI 1.x/legacy, không cần thêm modern bean “cho chắc”. Chỉ bổ sung khi nâng cấp SDK và có modern connections thực.

## 17. Kiểm thử và giám sát danh mục công cụ

Việc trùng tên là lỗi **hợp đồng và định tuyến**, vì vậy test phải xác nhận tên, nguồn và khả năng thực thi, không chỉ kiểm tra ứng dụng có khởi động hay không.

### 17.1. Ma trận kiểm thử

| Mã | Trường hợp | Kết quả mong đợi |
|---|---|---|
| N01 | Một server có `search` | Default generator trả tên hợp lệ |
| N02 | Hai MCP Servers có `search` | Callback names khác nhau |
| N03 | Ba servers có `search` | Không trùng, ví dụ có `alt_1`/`alt_2` |
| N04 | Generator custom với hai server khác nhau | `orders_search` và `knowledge_search` |
| N05 | Hai server cùng `serverInfo.name` | Phát hiện/xử lý alias trùng |
| N06 | Tên `my-special-tool` và `my_special_tool` | Không tạo cùng alias sau chuẩn hóa |
| N07 | Tool name dài trên 64 ký tự | Có chính sách rút gọn an toàn hoặc fail-fast |
| N08 | Tool name ký tự không hỗ trợ | Từ chối hoặc chuẩn hóa theo policy |
| N09 | Bean `noPrefix()` và hai tool cùng tên | Phát hiện trùng, không chạy sai tool |
| N10 | Một MCP tool và một local `@Tool` cùng tên | Kiểm tra merged callbacks, xử lý riêng |
| N11 | Đổi thứ tự client discovery | Kiểm tra tên alias ổn định theo yêu cầu |
| N12 | Server đổi `search` thành `search_orders` | Phát hiện breaking change |
| N13 | Tool schema thay đổi | Callback dùng schema của đúng server |
| N14 | Filter loại `admin_dump` | Tool không xuất cho model |
| N15 | Server mới không được duyệt | Fail-fast hoặc không đưa vào catalog |
| N16 | Model chọn `orders_search` | Server orders-mcp nhận raw `search` |
| N17 | Model chọn `knowledge_search` | Server knowledge-mcp nhận raw `search` |
| N18 | Server HTTP mất kết nối, stdio chết | Không fallback ngầm sang tool cùng tên server khác |
| N19 | Duyệt `tools/list` có `nextCursor` | Nhận đủ các tool trước kiểm tra collision |
| N20 | Client sync và async | Generator/adapter phù hợp với loại client |
| N21 | Legacy và modern cùng có alias | Phát hiện trùng sau khi hợp nhất |
| N22 | Request user không có quyền | Server từ chối dù tool alias hợp lệ |
| N23 | Tool có tác dụng phụ bị gọi lại sau timeout | Không tạo thao tác trùng |
| N24 | Upgrade Spring AI/MCP SDK | Snapshot tool catalog và routing vẫn đúng |

### 17.2. Kiểm tra tên callbacks bằng code

Một phép thử có thể lấy callbacks từ provider và kiểm tra tính duy nhất:

```java
package example.support;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

class ToolCatalogContractTest {

    @Test
    void namesAreUniqueAndWithinLimit(
            ToolCallbackProvider approvedMcpTools) {

        List<String> names = Arrays.stream(
                approvedMcpTools.getToolCallbacks())
            .map(ToolCallback::getToolDefinition)
            .map(definition -> definition.name())
            .toList();

        assertEquals(names.size(), names.stream().distinct().count());
        assertTrue(names.stream().allMatch(
            name -> !name.isBlank() && name.length() <= 64
        ));
    }
}
```

**Đây là code khung minh họa về logic assertions**, không phải JUnit test runnable độc lập: JUnit thông thường không tự inject `ToolCallbackProvider` vào tham số `@Test` nếu không có Spring TestContext hoặc ParameterResolver phù hợp. Trong dự án thật, đặt phép kiểm trong `@SpringBootTest` và inject provider qua constructor/field, hoặc gọi helper thuần Java từ integration test có bean phù hợp.

### 17.3. Integration test định tuyến

Giả lập hai MCP Servers có thể ghi nhận request:
- `orders-mcp` xuất `search` với response `"ORDER_RESULT"`.
- `knowledge-mcp` xuất `search` với response `"DOC_RESULT"`.

Sau khi khởi tạo, gọi callback `orders_search` và `knowledge_search` (theo chính sách custom). Kiểm tra server tương ứng nhận `tools/call.params.name = "search"`, nhận đúng `arguments` và chỉ có **một** lần thực thi.

Nếu alias bị gọi nhầm server, test phải fail ngay cả khi schema giống nhau và cả hai server đều trả HTTP 200. Mục tiêu là **đúng nguồn** chứ không chỉ “có phản hồi”.

### 17.4. Snapshot catalog trước và sau deployment

Lưu một bản manifest **không chứa dữ liệu nhạy cảm**:

```json
[
  {
    "connection": "orders-http",
    "server": "orders-mcp",
    "originalName": "search",
    "exposedName": "orders_search",
    "schemaVersion": "v1"
  },
  {
    "connection": "knowledge-local",
    "server": "knowledge-mcp",
    "originalName": "search",
    "exposedName": "knowledge_search",
    "schemaVersion": "v1"
  }
]
```

`schemaVersion` trong ví dụ là **metadata test do ứng dụng tự quy ước**, không phải field bắt buộc trong MCP tool definition. Manifest cần dựa trên dữ liệu thu thập thật và có thể bao gồm fingerprint schema/description cùng server ID đã được kiểm tra.

So sánh manifest giúp phát hiện:
- Alias bị đổi sau restart.
- Một tool đã bị loại bởi filter.
- Server thay tên hoặc schema.
- Trùng tên mới xuất hiện.
- Không còn đúng mapping connection → tool.

### 17.5. Quan sát khi chạy production

Theo dõi:
- Số kết nối MCP đang hoạt động và số tools khám phá được.
- Số tool bị filter, số alias bị đổi tên và số lần phát hiện collision.
- Latency/timeout `tools/list` và `tools/call` theo connection.
- Tool invocation count, error count và trace ID theo tên host alias lẫn raw tool name.
- Sự thay đổi danh mục sau reconnect/server upgrade.

Không log access token, toàn bộ arguments nhạy cảm hay payload dữ liệu cá nhân. Việc ghi tên tool và connection không nên biến thành cơ chế lộ thông tin doanh nghiệp nếu tên có chứa dữ liệu nhạy cảm.

## 18. Bảo mật và ranh giới tin cậy

### 18.1. Prefix không phải cơ chế cấp quyền

Một tool `orders_delete_order` được đổi tên rõ ràng hơn `delete_order`, nhưng **vẫn nguy hiểm** nếu model có thể gọi nó mà không có kiểm tra quyền. Cần:
1. Chỉ kết nối MCP Servers đã được phê duyệt.
2. Lọc catalog ở host theo khả năng cần thiết.
3. Chỉ đưa tool được phép cho model.
4. Tại MCP Server, xác thực principal và kiểm tra quyền ở mỗi `tools/call`.
5. Với thao tác có tác dụng phụ, áp dụng xác nhận/idempotency và kiểm tra trạng thái nghiệp vụ.

Một server có thể tự khai `readOnlyHint=true` nhưng vẫn chạy side effects. Đừng trao quyền dựa trên tên, description hoặc hints do server báo.

### 18.2. Tránh tool confusion và shadowing

**Tool shadowing** xảy ra khi một công cụ từ nguồn không tin cậy có tên/alias trùng với công cụ đáng tin. Nếu router thực thi callback “đứng trước”, model có thể tưởng đã gọi công cụ chính thống nhưng thực tế gọi tool khác.

Đặc biệt với một loop dùng `ChatModel.call()` trực tiếp, đừng dựa vào việc `ChatClient` sẽ tự phát hiện trùng cho bạn. Phải kiểm tra **tên cuối cùng sau khi hợp nhất** hoặc dùng namespace ổn định.

### 18.3. Không gửi credential qua tool name

Không đưa token, user ID, email, số điện thoại hay tenant secret vào prefix. Tên tool có thể xuất hiện trong log, prompt gửi nhà cung cấp model và công cụ quan sát.

Không dùng `serverInfo.name`, `McpConnectionInfo.clientInfo()` hoặc connection label như một credential. Chúng là thông tin định danh/mô tả; bảo mật cần lớp riêng.

### 18.4. Resources và prompts vẫn độc lập

`McpToolNamePrefixGenerator` chỉ xử lý **tools** ở phía MCP tool callback integration. Nó không tự đổi URI của `resources/list` hoặc tên `prompts/list`. Nếu host kết nối nhiều MCP Servers cùng công bố resource URI hoặc prompt name giống nhau, cần thiết kế định danh/selection riêng.

Không coi một tool alias `knowledge_search` là cách bảo đảm rằng mọi tài liệu lấy từ MCP resources đều đáng tin. Khi sử dụng `ChatClient`, host vẫn cần đánh giá nội dung resource/prompt để tránh prompt injection.

## 19. Bài thực hành: xử lý catalog trùng tên cho trợ lý bán hàng

**Bối cảnh:** ứng dụng Spring AI có một `ChatClient` kết nối ba nguồn:

1. `orders-http` — MCP Server `orders-mcp` cung cấp `search` và `lookup_order`.
2. `knowledge-local` — MCP Server `knowledge-mcp` cung cấp `search` và `read_article`.
3. Java local tool `@Tool(name = "search")` vốn được dùng trong một tính năng cũ.

**Yêu cầu:**

1. Cấu hình hai MCP connections qua Streamable HTTP và `stdio`; dùng biến môi trường cho URL và executable.
2. Khởi động với `DefaultMcpToolNamePrefixGenerator`; ghi lại tên callback thực của mỗi server.
3. Thử thay `McpToolNamePrefixGenerator.noPrefix()` và quan sát xung đột, **không đem cấu hình này lên production**.
4. Tạo bean custom generator đặt `orders_` và `knowledge_` như ở mục 9.
5. Giữ `McpToolFilter` chỉ cho phép bốn tool trong phạm vi bài học.
6. Đổi tên local tool thành `local_search` hoặc có cơ chế filter để không đụng tên remote.
7. Dùng `ChatClient` cấp các callback đã duyệt, hỏi: “Tìm đơn DH-1001” và “Tìm hướng dẫn đổi trả”.
8. Dùng MCP test server xác minh alias model chọn ánh xạ về đúng **originalName = "search"** trên đúng connection.
9. Thử xáo trộn thứ tự discovery và nâng phiên bản server; kiểm tra alias custom vẫn phù hợp.
10. Thử tool tên `my-special-tool`, tên dài, nhiều tool có tên sau chuẩn hóa giống nhau.
11. Thử ghép legacy và modern MCP tool callbacks nếu dependency hiện tại hỗ trợ cả hai, xác nhận không trùng tên cuối.
12. Kiểm thử request không đủ quyền và tool có tác dụng phụ; đảm bảo prefix không vượt qua authz.
13. Lưu manifest tên công cụ, connection, schema fingerprint và kết quả integration tests làm baseline deployment.

**Tiêu chí đạt:** danh mục cuối không có tên trùng; mỗi alias ánh xạ tới đúng server/tool gốc; local `@Tool` không bị shadow; filter loại tool nhạy cảm không cần thiết; xử lý lỗi có kiểm soát và kết quả test chứng minh đúng nguồn.

## 20. Tổng kết

- **`McpToolNamePrefixGenerator`** là điểm mở rộng trong Spring AI MCP Client giúp đặt tên callback khi gom tools từ nhiều MCP Servers.
- `DefaultMcpToolNamePrefixGenerator` mặc định có khả năng **chuẩn hóa tên, khử trùng bằng `alt_1_...`, xử lý đồng thời và giữ giới hạn độ dài** trong phạm vi kết nối MCP.
- **Tên host callback khác tên tool gốc**: model có thể gọi `orders_search`, nhưng MCP Client phải gửi `tools/call(name="search")` tới server đơn hàng.
- Khi tên alias cần ổn định và dễ hiểu, tạo bean custom `McpToolNamePrefixGenerator` với `prefixedToolName(McpConnectionInfo, Tool)`, kiểm tra phạm vi tên, tính duy nhất và identity của endpoint.
- **`McpToolNamePrefixGenerator.noPrefix()` có rủi ro** nếu nhiều MCP Servers có cùng tên tool; tránh tắt tiền tố mà không có test.
- Default generator xử lý trong tập **MCP tools**, **không tự biết local `@Tool`** hoặc mọi callback khác của host. Hãy kiểm tra tên sau khi gộp toàn bộ.
- **`McpToolFilter` và prefix giải quyết hai việc khác nhau:** filter chọn tool có thể xuất; prefix tạo định danh duy nhất. Cả hai **không thay thế authorization phía server**.
- **Modern MCP connections** có điểm mở rộng `McpModernToolNamePrefixGenerator` riêng và thường dùng tên dạng `<connection>_<tool>`. Không áp dụng nhầm bean legacy cho modern.
- Kiểm thử phải xác minh **alias → connection → original tool → đúng kết quả**, cùng những trường hợp xung đột do normalization, tên dài, thứ tự discovery và nâng cấp SDK.

**Câu hỏi tự kiểm tra:** Một ứng dụng có hai MCP Servers đều công bố `search` và một local `@Tool(name="search")`. Bạn đã bật `DefaultMcpToolNamePrefixGenerator`, vậy mọi xung đột đã được giải quyết chưa? **Chưa.** Generator mặc định xử lý trùng tên **giữa các MCP connections**. Nó không tự nắm toàn bộ local tools. Cần đổi tên/filter local/remote và kiểm tra tập callbacks cuối cùng trước khi model được cấp công cụ. Việc này ngăn gọi nhầm tool, nhưng server vẫn phải xác thực và kiểm tra quyền nghiệp vụ.

## 21. Tài liệu đối chiếu phiên bản

- [Spring AI 1.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/1.1/api/mcp/mcp-client-boot-starter-docs.html): `McpToolFilter`, `McpToolNamePrefixGenerator`, generator mặc định, `noPrefix()` và cách auto-configuration.
- [Spring AI — MCP Client Boot Starter 2.1](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): cấu hình connections, prefix generator và sự khác biệt modern/legacy.
- [Spring AI — McpToolNamePrefixGenerator Java API](https://docs.spring.io/spring-ai/docs/2.0.0-SNAPSHOT/api/org/springframework/ai/mcp/McpToolNamePrefixGenerator.html): chữ ký `prefixedToolName(McpConnectionInfo, Tool)` và `noPrefix()`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): cấp MCP tools cho `ChatClient`, tool cục bộ và xung đột local/remote.
- [Spring AI — Modern MCP Connections](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/mcp/client/modern.html): `McpModernToolNamePrefixGenerator` và `McpModernToolFilter`.

Khi nâng cấp, hãy xác minh cả **Spring AI BOM, phiên bản MCP Java SDK, protocol version, transport và danh mục callback thực**. Những ví dụ trong bài dùng để giải thích đúng kiến trúc và thực hành; bước đánh giá QA học thuật chuyên sâu của module được thực hiện theo quy trình riêng sau khi viết.
