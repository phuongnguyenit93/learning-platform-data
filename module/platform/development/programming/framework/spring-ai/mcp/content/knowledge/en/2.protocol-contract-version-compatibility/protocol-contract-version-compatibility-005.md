# Đọc ma trận hỗ trợ giữa Spring AI, MCP Java SDK và đặc tả MCP

> **Chương:** Hợp đồng giao thức và tương thích phiên bản  
> **Phạm vi:** SPRING_AI_MCP — cách ứng dụng Spring AI dùng Model Context Protocol (MCP) để làm việc với tools, resources và prompts qua MCP Server/Client, kết nối với `ChatClient`, lựa chọn transport, kiểm soát quyền và xử lý lỗi.  
> **Mốc tham chiếu:** 28/11/2026. Những phiên bản nêu đích danh bên dưới là các mốc có tài liệu công khai xác nhận tại thời điểm này; khi triển khai, luôn kiểm tra BOM và tài liệu của **đúng bản đang chạy**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **phiên bản Spring AI**, **phiên bản MCP Java SDK** và **phiên bản đặc tả MCP**; không đánh đồng chúng.
- Đọc một ma trận hỗ trợ và nhận biết ý nghĩa của các trạng thái: hỗ trợ, hỗ trợ có điều kiện, không hỗ trợ, chưa xác minh.
- Xác định xem MCP Client và MCP Server có nói cùng **thế hệ giao thức (legacy/modern)**, dùng transport tương thích và cùng cung cấp tính năng mong muốn hay không.
- Giải thích khác biệt giữa thương lượng phiên bản của MCP legacy và cơ chế phiên bản trên từng yêu cầu của MCP modern.
- Kiểm tra dependency thực tế, cấu hình Spring AI, tool discovery, `ChatClient`, phân quyền và các lỗi khi nâng cấp MCP.

## 1. Vì sao chỉ xem một số phiên bản là chưa đủ?

Một nhóm xây ứng dụng Spring AI với trợ lý hỗ trợ khách hàng. Họ có MCP Server công bố ba khả năng:

- `tools/list`, `tools/call` để tra cứu đơn hàng;
- `resources/list`, `resources/read` để lấy chính sách đổi trả;
- `prompts/list`, `prompts/get` để lấy mẫu prompt tư vấn.

Nhóm muốn nâng cấp Spring AI vì đã thấy thông báo hỗ trợ MCP mới. Họ có thể gặp một trong các tình huống:

1. Ứng dụng build thành công nhưng client dùng chế độ **legacy**, còn server chỉ nói giao thức **modern**.
2. Đặc tả và Java SDK đều hỗ trợ một chức năng, nhưng Spring AI starter đang dùng **không expose** chức năng ấy qua transport được chọn.
3. Client kết nối và lấy được tools nhưng không hỗ trợ cách server yêu cầu **elicitation** hoặc thông báo thay đổi danh sách.
4. BOM của Spring AI quản lý phiên bản SDK, nhưng một dependency khai báo tay kéo vào **SDK khác dòng**, gây lỗi lớp/phương thức ở runtime.
5. Tool hoạt động nhưng không được đăng ký hoặc công bố cho `ChatClient`, nên mô hình không thể yêu cầu dùng tool.

Đó là lý do cần đọc ma trận ở nhiều chiều; nhãn “MCP supported” chỉ là điểm khởi đầu.

## 2. Ba trục phiên bản phải phân biệt

| Trục | Ví dụ | Ai phát hành? | Câu hỏi cần trả lời |
|---|---|---|---|
| **Spring AI release** | `1.1.8`, `2.0.x`, `2.1.0` | Spring AI | Starter nào, lớp tích hợp và auto-configuration nào có mặt? |
| **MCP Java SDK release** | `0.18.3`, `1.0.x`, `2.2.0` | Dự án MCP Java SDK | Thư viện Java biết những protocol revisions, API và transport nào? |
| **MCP protocol revision** | `2025-06-18`, `2025-11-25`, `2026-07-28` | Đặc tả Model Context Protocol | Client/server trao đổi những thông điệp, metadata, vòng đời và phương thức nào? |

**Quy tắc:** `2.2.0` là SemVer của **Java SDK**, còn `2026-07-28` là ngày định danh một **bản sửa đổi đặc tả giao thức**. Hai con số này không có quan hệ tăng cùng nhau. Tương tự, Spring AI `2.1.0` không có nghĩa “MCP protocol 2.1”.

Thêm hai yếu tố thường xuất hiện bên cạnh ma trận:

- **Spring Boot / Java runtime:** phiên bản nền tảng để Spring AI starter có thể nạp và hoạt động. Chẳng hạn, Spring AI 2.1.0 phát hành cùng nền Spring Boot 4.2; Java SDK hiện đại yêu cầu môi trường Java phù hợp với dòng SDK.
- **Transport và capability:** cùng phiên bản SDK vẫn có thể có nhiều lộ trình kết nối (stdio, SSE, Streamable HTTP, stateless HTTP), trong khi mỗi lộ trình không nhất thiết hỗ trợ mọi kiểu protocol và chức năng.

Một ma trận hữu ích ghi đủ thông tin **release line, resolved dependency, protocol revision, transport, API/client type, capability, ghi chú giới hạn**.

## 3. Đọc một ma trận phiên bản thực tế (mốc 28/11/2026)

Bảng dưới tổng hợp những mốc **có căn cứ trực tiếp trong tài liệu hoặc release note**, không phải cam kết rằng mọi bản vá trong cùng release line đều có dependency giống nhau.

| Dòng Spring AI / mốc | Quan hệ với MCP Java SDK | MCP protocol và phạm vi được xác nhận | Điều cần hiểu đúng |
|---|---|---|---|
| **Spring AI 1.1.8** | Release note nêu nâng lên **MCP Java SDK 0.18.3** | Dòng tích hợp MCP trước Spring AI 2.x | Không suy ra hỗ trợ bản MCP `2026-07-28`; phải đối chiếu thêm SDK và transport cụ thể. |
| **Spring AI 2.0.x** | Theo hướng dẫn chuyển sang 2.0, yêu cầu SDK **1.0.0 RC1 trở lên**; phiên bản resolved thực tế do BOM và bản vá quyết định | Dòng MCP legacy, có các lựa chọn HTTP/stdio và starter | Chuyển package của Spring transport từ SDK sang Spring AI; con số tối thiểu **không có nghĩa** mọi SDK cao hơn đều an toàn để override. |
| **Spring AI 2.1.0 GA** | Bản phát hành công bố tích hợp **MCP Java SDK 2.2.0** | Hỗ trợ **MCP 2026-07-28 (modern)** cả client và server, bên cạnh các tích hợp legacy | Chế độ modern cần **cấu hình đúng**, không tự bật cho mọi kết nối cũ; khả năng transport giữa client/server có khác biệt. |

Nguồn gốc cần đối chiếu:

- [Thông báo Spring AI 2.1.0 GA (20/11/2026)](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/) — xác nhận Spring AI 2.1, MCP Java SDK 2.2.0, MCP `2026-07-28`.
- [Spring AI MCP reference](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html) — danh sách starter, transport và yêu cầu/migration SDK ở dòng 2.x.
- [Spring AI GitHub releases](https://github.com/spring-projects/spring-ai/releases) — xem release notes của đúng bản vá; ví dụ dòng 1.1.8 có mục nâng MCP SDK 0.18.3.
- [MCP Java SDK releases](https://github.com/modelcontextprotocol/java-sdk/releases) — theo dõi thay đổi SDK, gồm việc bổ sung giao thức modern ở `2.2.0`.

### Ma trận phiên bản thư viện không phải ma trận kết nối

Ngay cả khi cặp Spring AI 2.1.0 + MCP SDK 2.2.0 là một kết hợp được phát hành, bạn vẫn phải xác định **cặp client/server** muốn dùng:

| Spring AI client | MCP Server đối tác | Khả năng hoạt động | Điều kiện/giới hạn |
|---|---|---|---|
| 2.1.0, Streamable HTTP, `protocol=MODERN` | Server modern `2026-07-28` | **Có, theo tài liệu** | Đúng endpoint, xác thực, capabilities và method; Java SDK modern tương thích. |
| 2.1.0, Streamable HTTP, không khai báo `protocol` | Server **chỉ modern** | **Không theo cấu hình mặc định** | Mặc định client dùng legacy; phải chọn modern. |
| 2.1.0, legacy client | Server legacy với revision chung | **Có điều kiện** | Legacy client/server thương lượng được revision; transport và quyền hợp lệ. |
| 2.1.0, modern client | Server **chỉ legacy** | **Không theo cấu hình modern cố định** | Không mặc định chuyển hệ giao thức; cần cấu hình kết nối legacy phù hợp. |
| 2.0.x, legacy | Server **chỉ modern** | **Không được bảo đảm** | Không suy diễn hỗ trợ modern chỉ từ tên “Streamable HTTP”; cần năng lực modern của Spring AI/SDK. |

**Không xem “chung HTTP” hoặc “chung tên tool” là bằng chứng tương thích giao thức.** Một endpoint trả HTTP 200 nhưng trả JSON không đúng hợp đồng MCP cũng không được tính là kết nối thành công.

## 4. Trục protocol: legacy và modern là hai thế hệ khác nhau

Đặc tả MCP từ `2025-11-25` trở về trước thuộc nhóm **legacy/handshake**. Bản sửa đổi `2026-07-28` thay đổi đáng kể mô hình tương tác, thường gọi là **modern/stateless**.

| Đặc điểm | Legacy: `2025-11-25` và trước đó | Modern: `2026-07-28` |
|---|---|---|
| Mở đầu trao đổi | `initialize`, rồi `notifications/initialized` | Không có `initialize` handshake |
| Chọn revision | Thương lượng trong khởi tạo một lần cho kết nối | Khai báo phiên bản **trên từng request** |
| Capabilities | Trao đổi lúc khởi tạo | Metadata capabilities của client đi theo request |
| Khám phá thông tin server | Kết quả `initialize` và các phương thức `*/list` | `server/discover` công bố thông tin server, phiên bản |
| Trạng thái phiên | Có thể duy trì session; HTTP có các quy tắc phiên riêng | Không phụ thuộc session; xử lý mỗi request độc lập |
| Server cần yêu cầu tương tác ngược | Cơ chế server→client trong phiên | Cơ chế nhiều lượt yêu cầu/phản hồi (MRTR) cho các chức năng phù hợp |
| Thông báo thay đổi | Phương thức notification/subscription theo legacy | `subscriptions/listen` cho luồng đăng ký |
| Hợp đồng HTTP | Tùy transport legacy, gồm SSE hoặc Streamable HTTP | Mô hình HTTP POST của modern; xử lý riêng tiến trình/transport nếu hỗ trợ |
| Mặc định của Spring AI 2.1 client nếu không chọn modern | Legacy | **Phải chỉ định** `MODERN` cho cấu hình Streamable HTTP |

### 4.1. Legacy: thương lượng revision trong `initialize`

Bản legacy dùng bước khởi tạo để đối chiếu phiên bản/capability trước khi chạy các nghiệp vụ như `tools/list` hoặc `tools/call`. Ví dụ giản lược thể hiện hình dạng khởi tạo thường gặp:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-assistant",
      "version": "1.0.0"
    }
  }
}
```

Server trả `protocolVersion` đã chọn cùng `capabilities` và `serverInfo`. Client phải xác nhận rằng revision trả về được hỗ trợ và tiếp tục theo đúng quy tắc handshake. **Không nên tự giả định** hai phía sẽ lấy bản lớn nhất theo thứ tự ngày hay tự hạ cấp được mọi extension.

Tài liệu MCP Java SDK mô tả legacy client có thể lấy kết quả phiên bản sau khi khởi tạo:

```java
// Minh họa API cho MCP Java SDK legacy; transport phải được tạo trước.
McpSyncClient client = McpClient.sync(transport).build();
InitializeResult initialized = client.initialize();

String negotiatedProtocolRevision = initialized.protocolVersion();
System.out.println("Negotiated MCP revision: " + negotiatedProtocolRevision);
```

Ví dụ trên dùng lớp legacy theo tài liệu SDK; khi code thực tế, đối chiếu tên import, kiểu `InitializeResult` và các builder với bản đã khóa. Tài liệu SDK hiện ghi nhận các revision legacy `2024-11-05`, `2025-03-26`, `2025-06-18` và `2025-11-25` trong bộ transport legacy tương ứng. **Khả năng giao thức cụ thể thuộc bản SDK đó**, không mặc định áp dụng hồi tố cho mọi SDK cũ.

### 4.2. Modern: phiên bản trên từng request, không có handshake

Ở revision `2026-07-28`, request có metadata chỉ ra protocol revision và năng lực của client; trong HTTP còn có header `MCP-Protocol-Version`. Client có thể dùng `server/discover` để xem server hỗ trợ gì hoặc nhận lỗi phiên bản khi gửi request không được hỗ trợ.

```mermaid
sequenceDiagram
    participant C as MCP Client (modern)
    participant S as MCP Server (modern)
    C->>S: server/discover (tìm revision và capabilities)
    S-->>C: Khả năng server và revisions hỗ trợ
    C->>S: tools/list + _meta(protocolVersion, capabilities)
    S-->>C: Tools hợp lệ
    C->>S: tools/call + _meta(protocolVersion, capabilities)
    S-->>C: Kết quả tool hoặc lỗi hợp đồng
```

Đối với một revision không được hỗ trợ, đặc tả modern định nghĩa lỗi `UnsupportedProtocolVersionError` với danh sách phiên bản server chấp nhận. Một client có thể chọn phiên bản giao nhau và thử lại **nếu cơ chế và phiên bản SDK cho phép**. Việc đổi từ legacy sang modern là thay đổi mô hình wire lớn, vì thế **không kỳ vọng tự fallback qua hai thế hệ giao thức** trừ khi implementation xác nhận rõ.

Nguồn đặc tả: [MCP 2026-07-28 — Versioning and Compatibility](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/versioning.mdx).

### 4.3. Những từ trông giống nhau nhưng khác nghĩa

- **“Stateless Streamable HTTP” legacy** là một cách triển khai không giữ session trong dòng legacy; **không đồng nhất** với đặc tả modern `2026-07-28`.
- **“Streamable HTTP”** là tên một loại transport; dùng được transport đó **không chứng minh** SDK đã hỗ trợ modern wire format.
- **“Protocol revision”** khác **“version của MCP Server ứng dụng”** trong trường `serverInfo.version`; server có thể có phiên bản phần mềm `4.5.1` mà vẫn nói `2025-11-25`.
- **“Capabilities hỗ trợ”** khác **“capabilities đang được phép với người dùng hiện tại”**; quyền truy cập phải được thực thi ở server/backend.

## 5. Đọc ma trận ở lớp Spring AI starter và transport

Từ tài liệu Spring AI 2.1.0, cần đọc ít nhất hai chiều: **client hay server** và **transport nào**.

### 5.1. MCP Server starters

| Nơi chạy MCP Server | Starter Spring AI | Lựa chọn chế độ |
|---|---|---|
| Tiến trình stdio | `spring-ai-starter-mcp-server` | `spring.ai.mcp.server.stdio=true`; thêm `spring.ai.mcp.server.protocol=MODERN` nếu chạy modern |
| WebMVC | `spring-ai-starter-mcp-server-webmvc` | `spring.ai.mcp.server.protocol=SSE`, `STREAMABLE`, `STATELESS` hoặc `MODERN` tùy mục tiêu |
| WebFlux | `spring-ai-starter-mcp-server-webflux` | Tương tự: `SSE`, `STREAMABLE`, `STATELESS` hoặc `MODERN` |

Mã cấu hình modern server ở dạng tối thiểu:

```yaml
spring:
  ai:
    mcp:
      server:
        name: order-mcp-server
        version: 1.0.0
        protocol: MODERN
```

Với WebMVC/WebFlux, việc công bố HTTP endpoint còn phụ thuộc starter, security và cấu hình network tương ứng. Với stdio, ngoài `protocol=MODERN` còn cần `spring.ai.mcp.server.stdio=true`. Ví dụ này không tự cung cấp các tool nghiệp vụ: ứng dụng vẫn cần khai báo công cụ, resource hoặc prompt.

### 5.2. MCP Client starters và cấu hình modern

| Client starter | Các kênh legacy | Modern `2026-07-28` được tài liệu 2.1.0 xác nhận |
|---|---|---|
| `spring-ai-starter-mcp-client` | stdio, SSE, Streamable HTTP | Cấu hình Streamable HTTP qua JDK `HttpClient` với `protocol=MODERN` |
| `spring-ai-starter-mcp-client-webflux` | SSE và Streamable HTTP qua WebFlux | Cấu hình kết nối modern vẫn dùng **JDK `HttpClient`**; không suy rằng modern WebFlux transport có mặt |
| Custom client transport | Tùy `McpClientTransport` | Có thể tích hợp modern stdio qua `NamedModernClientMcpTransport` theo tài liệu, cần cấu hình bằng mã |

Ví dụ đặt **một kết nối** modern bên cạnh **một kết nối** legacy trong Spring AI 2.1.0:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders-modern:
              url: http://localhost:8081
              protocol: MODERN
            billing-legacy:
              url: http://localhost:8082
              # Không đặt protocol: mặc định LEGACY
```

Đối với modern, `url` là base URL và `endpoint` (mặc định `/mcp`) được ghép vào cuối. Ví dụ `http://localhost:8081` dẫn tới `http://localhost:8081/mcp`. Với legacy, quy tắc ghép endpoint có thể khác; sao chép cấu hình URL của legacy sang modern có thể tạo đường dẫn sai như `/mcp/mcp`. Vì vậy kiểm tra cả **địa chỉ gửi thực tế**, không chỉ giá trị `url` trên YAML.

Trong tài liệu Spring AI 2.1.0, kết nối modern khai báo thuộc tính `protocol=MODERN`; các kết nối không khai báo vẫn dùng legacy. Đây là lựa chọn **theo từng connection**. Việc ứng dụng có cả hai loại connection không làm một server chỉ-legacy bỗng hiểu hiện đại.

Nguồn: [MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html) và [MCP Modern Server](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html).

## 6. Đọc tiếp ma trận capability: “kết nối được” vẫn chưa chắc “dùng được”

Protocol và transport khớp mới là điều kiện nền. Spring AI hỗ trợ MCP để ứng dụng AI sử dụng **tools, resources, prompts**, nhưng phải xác minh từng khả năng trong cấu hình thực tế.

| Khả năng nghiệp vụ | Cách kiểm chứng ở MCP | Điều dễ bị bỏ sót |
|---|---|---|
| Gọi công cụ tra cứu đơn | Tool có trong `tools/list`, schema đầu vào hợp lệ; `tools/call` trả kết quả đúng | Tool callback cần được đăng ký với `ChatClient`, mô hình có thể không chọn tool |
| Đọc quy định đổi trả | Server công bố resource, `resources/list` và `resources/read` hoạt động | Không phải resource nào cũng được tự động đưa vào prompt |
| Lấy prompt mẫu | `prompts/list` và `prompts/get` với tham số hợp lệ | Prompt MCP là khả năng riêng, không mặc định là tool calling |
| Thông báo thay đổi tools/resources | Phương thức notification/listen phù hợp protocol; client xử lý cache | Legacy và modern dùng cơ chế khác nhau, không thể thay một method bằng tên gần giống |
| Yêu cầu người dùng nhập thêm | Server/client và host hỗ trợ flow elicitation của đúng revision | Modern có cơ chế nhiều lượt; server không thể tùy ý gọi API legacy trong phiên modern |
| Dùng nhiều MCP Server trong `ChatClient` | Client kết nối từng server, tool provider trả đúng danh sách | Có thể trùng tên tool, thiếu quyền hoặc gọi sai server |

**Không suy ra mọi feature từ khả năng của đặc tả.** Một feature có thể được đặc tả định nghĩa nhưng không được SDK hiện tại triển khai, không được Spring AI adapter expose, không được server công bố hoặc bị giới hạn bởi cấu hình/người dùng.

Ví dụ trong Spring AI 2.1.0: tài liệu client modern phân biệt các handler được hỗ trợ (như elicitation, progress) với một số handler legacy (như sampling/logging) chưa dùng cho modern client theo cách tương ứng. Vì vậy không đánh dấu một ô “đầy đủ” chỉ vì SDK có tên feature.

### MCP Client → tool calling của `ChatClient`

MCP Client có thể khám phá tools, nhưng **đăng ký tool với mô hình là bước riêng**. Trong Spring AI, MCP tool provider cung cấp các `ToolCallback`/`ToolCallbackProvider` có thể gắn vào `ChatClient`. Tài liệu Spring AI 2.1.0 ghi rõ MCP provider không mặc nhiên được auto-register vào mọi `ChatClient`.

```java
// Sơ đồ wiring giản lược: cấu hình MCP client đã tạo provider bean.
@Bean
ChatClient assistant(ChatClient.Builder builder,
                     SyncMcpToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

Khi giao diện tool phù hợp, Spring AI điều phối yêu cầu mô hình và gửi lệnh thực thi đến MCP Client. Nếu `tools/list` thành công nhưng mô hình không thấy tool, hãy kiểm tra **provider và thời điểm lấy tool callbacks** trước khi đổ lỗi cho protocol revision. Tên bean, class và cấu hình `SYNC/ASYNC` cần đối chiếu API của bản Spring AI đang dùng.

## 7. BOM, dependency và thay đổi package: phần mà wire protocol không giúp được

Có ít nhất ba loại “tương thích” cần tách:

1. **Binary/API:** Spring AI starter có chạy với class/method thực tế của MCP Java SDK trên classpath không?
2. **Protocol/wire:** MCP Client và Server có truyền hiểu cùng revision và serialization không?
3. **Tính năng/nghiệp vụ:** Transport, capability, schema và quyền truy cập có cho phép thao tác cần làm không?

Một thư viện không nhất thiết giữ tương thích binary chỉ vì client/server vẫn nói được một revision MCP cũ.

### 7.1. Ưu tiên BOM được kiểm chứng

Khi dùng Spring AI starter, hãy để BOM của Spring AI quản lý các dependency liên quan:

```xml
<!-- Ví dụ minh họa cho Spring AI 2.1.0; phù hợp với Spring Boot baseline của dòng này. -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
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

Đây là **phần khai báo phụ thuộc**, không phải `pom.xml` hoàn chỉnh. Spring Boot parent/BOM, plugin và Java phải được cấu hình nhất quán. Không khai báo đè `mcp-core`, `mcp-bom` hoặc `mcp-spring-webflux` theo một hướng dẫn của dòng cũ mà chưa kiểm tra phiên bản đã được giải quyết thực tế.

### 7.2. Spring AI 2.0 đổi nơi sở hữu Spring transports

Từ Spring AI 2.0, các module Spring-specific transport như `mcp-spring-webflux`, `mcp-spring-webmvc` đã chuyển khỏi group của MCP Java SDK sang group của Spring AI. Vì thế, hướng dẫn Maven/Gradle và import Java ở dự án cũ có thể không còn đúng.

| Thành phần | Trước khi chuyển (dòng cũ) | Sau khi chuyển (Spring AI 2.0+) |
|---|---|---|
| Maven group cho Spring MCP WebFlux transport | `io.modelcontextprotocol.sdk` | `org.springframework.ai` |
| Maven group cho Spring MCP WebMVC transport | `io.modelcontextprotocol.sdk` | `org.springframework.ai` |
| Package class WebFlux transport | `io.modelcontextprotocol.*` | `org.springframework.ai.mcp.*` |
| Cách hạn chế xung đột | Kiểm soát thủ công/đúng BOM cũ | Dùng Spring AI BOM và starter đúng phiên bản |

**Lỗi ở lớp này** thường là `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError` hoặc cấu hình bean/auto-configuration không nạp được; khác với lỗi `UnsupportedProtocolVersion` mà MCP Server gửi khi hai phía không hiểu chung revision.

### 7.3. Lấy bằng chứng từ dependency đã resolve

Với dự án thật, ma trận phải ghi phiên bản **đang được build tool resolve**, không chỉ phiên bản mong muốn trong tài liệu:

- Maven: `mvn dependency:tree`, sau đó lọc các artifact `spring-ai-*` và `io.modelcontextprotocol.sdk:*`.
- Gradle: `./gradlew dependencyInsight --dependency mcp-core --configuration runtimeClasspath`, hoặc xem `dependencies` trên cấu hình runtime liên quan.
- So sánh `spring-ai-bom`, phiên bản thực của `mcp-core` và các transport module; xác định có dependency nào tự ghi đè phiên bản hay không.
- Đối chiếu release notes của **bản vá** đang chạy, tránh suy ra một Maven coordinate chỉ từ release line.

Các lệnh trên dành cho người học khi thao tác dự án thực; bài này không cần chạy build để hiểu cách đọc ma trận.

## 8. Quy trình xác minh tương thích cho một kết nối Spring AI MCP

```mermaid
flowchart TD
    A["Xác định mục tiêu: tool/resource/prompt"] --> B["Chốt Spring AI + Spring Boot"]
    B --> C["Lấy version MCP Java SDK thực tế từ BOM/dependency tree"]
    C --> D{"Legacy hay modern?"}
    D -->|"Legacy"| E["Kiểm tra initialize / revision chung"]
    D -->|"Modern"| F["Kiểm tra 2026-07-28, server/discover, per-request metadata"]
    E --> G["Kiểm tra transport + endpoint + auth"]
    F --> G
    G --> H["Kiểm tra capability, schema, tên tool"]
    H --> I["Gắn MCP tool provider vào ChatClient khi cần"]
    I --> J["Chạy kiểm thử lỗi và nghiệp vụ"]
```

Một **phiếu xác minh kết nối** nên chứa các trường dưới đây:

| Trường cần ghi | Ví dụ điền |
|---|---|
| Ứng dụng / vai trò | `support-assistant` / MCP Client |
| Spring AI, Spring Boot | `2.1.0` / `4.2` |
| MCP Java SDK resolved | `2.2.0` (xác nhận từ dependency tree) |
| MCP Server | `order-mcp-server`, phần mềm `1.0.0` |
| Protocol revision / mode | `2026-07-28` / `MODERN` |
| Transport | Streamable HTTP (modern), `/mcp` |
| Auth | Bearer token theo request, phân quyền theo user |
| Capability cần dùng | `tools/list` và `tools/call`, cụ thể `getOrder` |
| Kiểm thử | Discovery thành công; tool call thành công; tham số lỗi/quyền lỗi được từ chối |
| Ghi chú | Nếu chuyển sang stdio modern client, cần cấu hình adapter riêng theo hướng dẫn 2.1.0 |

Ma trận phát hành cho biết *có thể* dùng kết hợp nào; phiếu trên ghi lại *kết nối cụ thể đã hoạt động ra sao*.

## 9. Năm kịch bản chẩn đoán tương thích

### Kịch bản A — Bản SDK đủ mới nhưng client vẫn gửi legacy

- **Hiện tượng:** Spring AI `2.1.0`, SDK `2.2.0`, server chỉ hỗ trợ modern; client kết nối lỗi.
- **Nguyên nhân có thể:** Kết nối Streamable HTTP thiếu `protocol: MODERN`; default là `LEGACY`.
- **Hướng xử lý:** Đối chiếu cấu hình client/server, transport và URL endpoint; bật modern cho **đúng connection**; kiểm tra lại discovery và tool call.

### Kịch bản B — Cùng legacy nhưng thiếu revision chung

- **Hiện tượng:** Server từ chối ngay `initialize`.
- **Nguyên nhân có thể:** Client và server không có giao điểm revision (hoặc phiên bản SDK/transport không còn hỗ trợ revision mà phía kia yêu cầu).
- **Hướng xử lý:** Ghi lại các revision hai bên công bố/hỗ trợ, đối chiếu thông điệp lỗi và nâng cấp có kiểm soát một phía; không cố sửa payload tool vì tool chưa được gọi.

### Kịch bản C — Vẫn build nhưng lỗi class transport khi chạy

- **Hiện tượng:** `ClassNotFoundException` khi nâng từ Spring AI 1.x lên 2.x.
- **Nguyên nhân có thể:** Dependency/import trỏ vào `mcp-spring-webflux` hoặc `mcp-spring-webmvc` thuộc group/package cũ.
- **Hướng xử lý:** Dùng starter/BOM đúng dòng, sửa package import và xem resolved dependencies trước khi kiểm tra protocol.

### Kịch bản D — Kết nối thành công nhưng không thấy `getOrder` trong chatbot

- **Hiện tượng:** MCP Client liệt kê được tool, nhưng mô hình không gọi được.
- **Nguyên nhân có thể:** `SyncMcpToolCallbackProvider` chưa gắn vào `ChatClient`; tên tool bị lọc, trùng hoặc bị hạn chế theo quyền.
- **Hướng xử lý:** So sánh kết quả `tools/list` với tool definitions gửi tới mô hình; xác minh wiring và access policy.

### Kịch bản E — Tool discovery hoạt động, elicitation hoặc change notification hỏng

- **Hiện tượng:** Tool có thể gọi nhưng luồng tương tác bổ sung hoặc cập nhật danh sách không hoạt động.
- **Nguyên nhân có thể:** Host/SDK chỉ hỗ trợ tập con của capability, hoặc sử dụng cơ chế legacy khi server là modern.
- **Hướng xử lý:** Đối chiếu ô capability của cả server lẫn client, kiểm tra handler thực sự được đăng ký và áp dụng phương thức tương ứng với revision.

Đối với cả năm kịch bản, lưu log có mã tương quan, thời gian request, protocol mode, transport và mã lỗi; **không ghi token truy cập hoặc dữ liệu nhạy cảm** vào log debug.

## 10. Bộ kiểm thử tối thiểu cho ma trận hỗ trợ

Đừng đánh dấu “PASS” chỉ từ việc Spring Boot khởi động. Một cặp client/server có thể vượt qua startup nhưng lỗi khi xử lý request đầu tiên.

| Ca kiểm thử | Điều cần xác minh | Điều kiện PASS |
|---|---|---|
| Build và nạp class | BOM + Spring Boot + MCP SDK + transport | Không có lỗi xung đột class/bean/API |
| Kết nối legacy | `initialize`, protocol revision negotiated | Cả hai đồng ý revision, hoàn tất init |
| Kết nối modern | `server/discover` hoặc request có metadata phiên bản | Server chấp nhận revision và phản hồi đúng schema |
| Sai revision | Gửi một revision không hỗ trợ (trong môi trường thử nghiệm) | Trả lỗi đúng chuẩn, không tự thực thi tool |
| Sai transport/endpoint | Đổi `/mcp` thành endpoint không tồn tại | Lỗi được phát hiện rõ, không bị coi là tool result |
| Tool discovery | `tools/list` | Có tool cần thiết, schema và tên chính xác |
| Tool calling | Gọi `getOrder` với tham số hợp lệ | Kết quả nghiệp vụ đúng, quyền truy cập được áp dụng |
| Schema sai | Thiếu `orderId` hoặc sai kiểu | Lỗi validation rõ ràng, không chạy nghiệp vụ |
| Authorization | User không được phép đọc đơn khác | Trả lỗi truy cập, không lộ dữ liệu |
| MCP Server mất kết nối | Timeout/network failure | Ứng dụng thông báo không có kết quả, không bịa trạng thái đơn |
| Tool trong ChatClient | Prompt cần `getOrder` | Quan sát được tool callback, kết quả đi vào model turn |
| Thông báo thay đổi | Thêm/bỏ tool ở server, thử cache/stream | Client xử lý theo cơ chế và cấu hình revision đó |

Với các tính năng nâng cao (resources, prompts, roots, sampling, elicitation, completion, progress), thêm ca thử riêng cho từng tính năng thực sự sử dụng. Không giả định một cuộc kiểm thử `tools/call` đã bao phủ tất cả MCP.

## 11. Chiến lược nâng cấp khi thay đổi đặc tả hoặc SDK

### Giữ ổn định những điều đã biết

Lưu một bản ghi phiên bản và ma trận cho từng môi trường (dev/staging/prod). Ghi cả Spring Boot, Spring AI BOM, MCP SDK resolved, server version, protocol mode, transport, schema và các capability đang dùng. Cách này giúp so sánh trước/sau nâng cấp và khoanh vùng lỗi.

### Nâng cấp theo lớp

1. Xác nhận Spring Boot/Java baseline phù hợp Spring AI mục tiêu.
2. Cập nhật Spring AI BOM/starter; kiểm tra thay đổi package và dependency.
3. Đọc release notes của MCP Java SDK tương ứng; xác định protocol revisions mới/cũ cùng breaking changes.
4. Cấu hình mode/transport/endpoint của từng MCP connection và tính năng cần thiết.
5. Chạy thử cặp client/server với các bài test bản thường và bản lỗi; đo thời gian phản hồi, quan sát luồng tool calling.
6. Khi cần phục vụ cả client cũ và mới, dùng các endpoint/server hoặc chiến lược tương thích được tài liệu của **đúng phiên bản** xác nhận. Không giả định một server tự trả lời được cả hai thế hệ giao thức.

Nếu chuyển **legacy → modern**, không chỉ sửa chuỗi `protocolVersion`. Cần kiểm tra việc bỏ handshake/session, metadata theo request, quy tắc authentication và phân tách người dùng, phát hiện thay đổi danh sách, cơ chế tương tác nhiều lượt, cách gắn tools vào `ChatClient`.

### Giữ nguyên kiểm soát quyền qua mọi bản nâng cấp

MCP xác định hợp đồng tương tác, **không thay thế** authorization. Khi legacy MCP Client của Spring AI dùng bean dùng chung, một phiên có thể được tái sử dụng qua nhiều request của người dùng; không coi một session là danh tính user. Modern không dùng session; danh tính và quyền vẫn cần được truyền/xác minh trên từng request và trong backend. Đặc biệt, việc `tools/list` trả một công cụ không đồng nghĩa user được quyền đọc mọi đơn hàng mà tool có thể truy cập.

## 12. Sai lầm thường gặp khi đọc ma trận

**“Spring AI hỗ trợ MCP nên hỗ trợ mọi revision.”** Sai. Hỗ trợ MCP là khả năng tích hợp chung; từng revision cần SDK, adapter, transport và chế độ tương ứng.

**“SDK 2.2.0 đồng nghĩa protocol 2.2.0.”** Sai. SDK dùng SemVer; MCP spec dùng nhãn ngày như `2026-07-28`.

**“MCP HTTP nào cũng là modern.”** Sai. Legacy có SSE, Streamable HTTP và cấu hình stateless riêng. `MODERN` là một lựa chọn giao thức, không phải chỉ thay URL từ SSE sang HTTP.

**“Có cùng protocol revision thì mọi thao tác đều dùng được.”** Sai. Phải kiểm tra capabilities, policy, schema và ứng dụng host có tích hợp được tính năng hay không.

**“Đã lấy được tools từ MCP thì ChatClient tự dùng.”** Chưa chắc. Cần đảm bảo `ToolCallbackProvider` được gắn vào `ChatClient` và runtime thực thi tool call.

**“Mọi bản Spring AI 2.0.x chắc chắn dùng đúng một SDK.”** Sai. Patch release/BOM có thể quản lý dependency khác nhau; phải xem dependency tree của build cụ thể.

**“Chỉ kiểm thử happy path là đủ.”** Sai. Lỗi phiên bản, endpoint, quyền, schema và mạng thường xuất hiện khi thay client/server độc lập hoặc triển khai đa môi trường.

## 13. Bài tập tự đánh giá

Cho hệ thống sau:

- Ứng dụng `support-assistant` chạy Spring AI `2.1.0`, Spring Boot `4.2`, SDK MCP resolved `2.2.0`.
- MCP Server chỉ nhận protocol `2026-07-28` ở `http://orders:8080/mcp`, công bố `getOrder(orderId)`.
- Ứng dụng cấu hình `spring.ai.mcp.client.streamable-http.connections.orders.url=http://orders:8080` nhưng **không có** trường `protocol`.
- Log Spring Boot cho thấy ứng dụng đã khởi động; chatbot trả “Tôi không có dữ liệu đơn hàng”.

**Câu hỏi 1:** Có thể kết luận SDK không hỗ trợ `2026-07-28` không?  
**Gợi ý trả lời:** Không. SDK `2.2.0` đã có modern, nhưng connection mặc định ở legacy.

**Câu hỏi 2:** Thay đổi cấu hình nào cần làm trước?  
**Gợi ý trả lời:** Thêm `protocol: MODERN` trong kết nối `orders`; kiểm tra endpoint thực được ghép thành `http://orders:8080/mcp`.

**Câu hỏi 3:** Sau khi kết nối modern thành công, chatbot vẫn không gọi `getOrder`. Nên kiểm tra gì?  
**Gợi ý trả lời:** Kết quả `tools/list`, tên/schema tool, `ToolCallbackProvider` gắn với `ChatClient`, lựa chọn tool của mô hình và quyền của user.

**Câu hỏi 4:** Có thể đổi thành `protocolVersion: 2025-11-25` để server modern chạy tạm không?  
**Gợi ý trả lời:** Không thể tự tin áp dụng. Server chỉ modern và hai thế hệ dùng hợp đồng khác nhau. Cần kết nối đúng mode hoặc một lớp chuyển đổi/triển khai dual-era có tài liệu xác nhận.

## 14. Checklist đọc một ma trận trong dự án thật

- [ ] Tôi đã ghi tách biệt **Spring AI version**, **MCP Java SDK version** và **MCP protocol revision**.
- [ ] Tôi đã xác nhận dependency được resolve từ BOM/build, không chỉ suy đoán từ hướng dẫn.
- [ ] Tôi đã biết client/server dùng **legacy hay modern** và cấu hình đúng mode cho từng kết nối.
- [ ] Tôi đã kiểm tra transport, endpoint, xác thực và giới hạn mạng.
- [ ] Tôi đã kiểm tra khả năng MCP **thực sự cần**: tools, resources, prompts và các tính năng bổ sung.
- [ ] Tôi đã kiểm tra tool discovery, wiring vào `ChatClient` và quyền thực thi.
- [ ] Tôi đã thử bản đúng, bản sai revision, schema sai, thiếu quyền, timeout và đổi capability.
- [ ] Tôi đã ghi nguồn tài liệu của đúng release và kết quả thử nghiệm để lần nâng cấp sau có thể đối chiếu.

## Nguồn tham khảo chính thức

1. [Spring AI 2.1.0 GA — announcement, 20/11/2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/).
2. [Spring AI — Model Context Protocol overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html).
3. [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html).
4. [Spring AI — Modern MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html).
5. [MCP Java SDK — client protocol negotiation (legacy)](https://java.sdk.modelcontextprotocol.io/latest/client/).
6. [MCP Java SDK — v2.2.0 quickstart](https://java.sdk.modelcontextprotocol.io/2.2.0/quickstart/).
7. [MCP specification `2026-07-28` — versioning and compatibility](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/versioning.mdx).
8. [MCP Java SDK — versioning policy](https://github.com/modelcontextprotocol/java-sdk/blob/main/VERSIONING.md).

Tài liệu ngoài có thể được cập nhật sau ngày ghi mốc. Khi lập ma trận đưa vào vận hành, ghi **ngày kiểm chứng, phiên bản tài liệu và phiên bản binary thực tế** để những kết luận hỗ trợ có thể được tái kiểm tra.
