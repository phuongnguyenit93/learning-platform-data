# Kiểm thử tương thích trước phát hành và chuẩn bị phương án rollback

> **Mục tiêu học tập:** Thiết kế được một **release compatibility gate** cho ứng dụng Spring AI sử dụng Model Context Protocol (MCP); xác minh Client và Server mới/cũ còn **khởi tạo kết nối, thương lượng phiên bản, khám phá tools/resources/prompts, thực thi đúng hợp đồng, xác thực/phân quyền và phục hồi lỗi**. Đồng thời lập được **phương án rollback có thể diễn tập**, xác định điều kiện kích hoạt, cách phục hồi phiên bản STDIO hoặc Streamable HTTP, xử lý session và tác vụ đang chạy, và đối soát các hành động có tác động thay vì chỉ đổi lại JAR/image.

**Ngữ cảnh:** Đây là bài thuộc chương **Triển khai, vận hành và nâng cấp** trong module **SPRING_AI_MCP**. Spring AI tích hợp MCP để ứng dụng AI truy cập **công cụ, tài nguyên và prompt qua hợp đồng thống nhất**; thực hành MCP Server/Client, tích hợp `ChatClient`, lựa chọn transport, bảo vệ quyền truy cập và kiểm thử lỗi gọi công cụ. Một lần nâng cấp Spring AI, MCP Java SDK, Server hoặc hạ tầng có thể làm thay đổi hợp đồng ở nhiều điểm, dù business service vẫn chạy bình thường.

**Quy ước:** Các version `v1.7`, `v1.8`, hostname, số lượng traffic và ngưỡng SLO là **dữ liệu minh họa**. MCP có các protocol version mang dạng ngày (ví dụ `2025-06-18` ở một số release), không dùng `v1.8` như số phiên bản MCP thật. API, starters, cấu hình, cách vận hành session/cancellation và quan sát có thể khác theo Spring AI/MCP SDK version; các kiểu `ReleaseGate`, `ContractSnapshot`, `RollbackPlan` trong bài là **thiết kế ứng dụng**, không phải API sẵn có. Bài trình bày cơ chế có thể triển khai, không khẳng định đã chạy một pipeline thật.

## 1. Vì sao “build xanh” chưa có nghĩa có thể phát hành?

Một nhóm sử dụng:

```text
Spring AI Host / ChatClient
  ├─ Orders MCP Client → Orders MCP Server
  │                      └─ Orders backend
  └─ Policy MCP Client → Policy MCP Server
                         └─ Document search
```

Server Orders hôm nay công bố:

```text
orders_get_status(orderId: string)
orders_cancel_order(orderId: string, reason?: string)
```

Nhóm nâng `orders-mcp-server` từ bản ứng dụng `v1.7` lên `v1.8`; JUnit tests của `OrderService` đều đạt. Tuy nhiên:

- Bản mới đổi `orderId` thành `orderNumber` và đặt `additionalProperties: false`.
- Client cũ vẫn gửi `orderId`, khiến tool bị từ chối.
- HTTP Server mới dùng một chế độ session khác với Client đã triển khai.
- Endpoint OAuth yêu cầu audience/scope khác nhưng Host chưa cấu hình.
- Model ở Host vẫn có danh mục tool cũ trong phiên đang chạy.
- Một request `orders_cancel_order` đã commit trước khi Pod bị thay thế, nhưng Host không nhận kết quả và retry.
- Rollback image về `v1.7` thất bại vì bản mới đã thay schema database không tương thích.

**Build xanh** chỉ nói một tập kiểm tra đã chạy thành công. **Release an toàn** đòi hỏi bằng chứng rằng tổ hợp Client–Server–transport–backend–security–deployment thực tế còn hoạt động và có đường khôi phục.

### 1.1. Hai câu hỏi độc lập

1. **Có tương thích khi triển khai bản mới không?** Các Clients hiện hữu có tiếp tục làm đúng việc với Server mới, kể cả ở đường lỗi và bảo mật?
2. **Có khôi phục an toàn khi bản mới sai không?** Artifact cũ còn chạy được với dữ liệu, secrets, sessions, jobs và trạng thái nghiệp vụ sau khi bản mới đã nhận traffic?

Không thể trả lời câu 2 chỉ bằng câu “chúng ta còn giữ image cũ”.

## 2. Định nghĩa đúng các lớp tương thích

Một thay đổi “nhỏ” có thể tương thích ở một lớp nhưng phá vỡ lớp khác.

| Lớp | Câu hỏi kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| **Runtime/artifact** | JAR/image mới khởi động trên JDK/OS/architecture đích? | `UnsupportedClassVersionError` hoặc thiếu thư viện native. |
| **Protocol** | `initialize` và version/capability negotiation thành công? | Client/Server không chấp nhận phiên bản giao thức chung. |
| **Transport** | STDIO hoặc Streamable HTTP cùng framing/lifecycle? | HTTP client cũ dùng cơ chế SSE không tương đương. |
| **Discovery** | `tools/list`/`resources/list`/`prompts/list` theo capability thực? | Server bỏ tên tool mà Host đang dùng. |
| **Schema** | Input/output có tương thích với Clients cũ? | Thêm `required` mới; đổi kiểu `string` → `object`. |
| **Semantics** | Cùng tên tool vẫn có ý nghĩa/hậu quả như cũ? | `cancel_order` từ chờ duyệt thành hủy ngay. |
| **Authorization** | Identity, scopes, audience, tenant và object permissions còn đúng? | Scope mới làm Client 403 hoặc mở rộng quyền ngoài ý muốn. |
| **Operational** | Session, timeout, retry, cancellation, quotas, metrics còn hợp? | Rolling deployment làm mất state/session. |
| **Data/backend** | Đổi code có tương thích schema dữ liệu và jobs đang tồn tại? | Mã cũ không đọc được records mới. |
| **Rollback** | Có thể phục hồi behavior cũ và đối soát side effects? | Đổi lại Pod nhưng không phục hồi format jobs. |

**Tương thích không phải một biến boolean của Maven.** Cần liệt kê **consumer cụ thể**, các chức năng họ đang dùng và những điều kiện chuyển phiên bản cần hỗ trợ.

### 2.1. “Backward compatibility” phải nói rõ hướng

Trong bài, quy ước:

- **Backward-compatible Server change:** Client cũ được hỗ trợ vẫn gọi Server mới đúng hành vi đã cam kết.
- **Forward-compatible Client change:** Client mới vẫn có thể sử dụng Server cũ trong phạm vi capabilities đã thống nhất, nếu nhóm cam kết hỗ trợ.
- **Mixed-version compatibility:** Trong lúc triển khai cuốn chiếu, các kết nối tới Server cũ/mới hoặc Host cũ/mới đều hợp lệ theo ma trận.
- **Rollback compatibility:** Sau khi Server mới đã xử lý dữ liệu, Server cũ vẫn chạy an toàn hoặc có migration/compensation được phê duyệt.

Không ghi “tương thích ngược” mà không chỉ ra **cũ ở phía nào**.

## 3. Kiểm kê phiên bản và những consumers thật sự

Trước mỗi release candidate, thu thập một **release inventory** từ nguồn quản trị cấu hình/build, không suy đoán từ tên image.

```yaml
# Ví dụ manifest nội bộ do nhóm phát hành quản lý.
releaseCandidate:
  service: orders-mcp
  appVersion: "1.8.0"
  artifactDigest: "sha256:DEMO_DIGEST_REPLACE_WITH_REAL_VALUE"
  jdk: "21"
  springBootVersion: "LOCKED_IN_BUILD"
  springAiVersion: "LOCKED_IN_BUILD"
  mcpSdkVersion: "LOCKED_IN_BUILD"
  advertisedTransports: [streamable-http]
  documentedProtocolVersions: ["FROM_TESTED_SDK"]
  tools:
    - orders_get_status
    - orders_cancel_order
  rollbackCandidate: "orders-mcp:1.7.4@IMMUTABLE_DIGEST"
```

Manifest này là **tài liệu deployment do ứng dụng tự định nghĩa**; các placeholder phải được thay bằng thông tin build/test thật trước khi ra quyết định phát hành. Không tự coi trường `advertisedTransports` là bằng chứng Server thực tế hỗ trợ chúng.

### 3.1. Liệt kê Clients theo nhóm

| Nhóm Client | Transport hiện tại | Hợp đồng quan trọng | Ràng buộc nâng cấp |
| --- | --- | --- | --- |
| Spring AI Host A | Streamable HTTP | `orders_get_status`, `orders_cancel_order` | Nhiều replicas, session/retry. |
| Spring AI Host B | STDIO | `orders_get_status` | Artifact do Host cài đặt; JDK/OS. |
| Desktop Client C | STDIO | `tools/list` và các tool local | Không thể cập nhật mọi máy đồng thời. |
| Batch Client D | HTTP | Export job/status | Job kéo dài qua rollout. |
| Legacy Client E | Legacy HTTP+SSE (nếu có) | Hợp đồng cũ | Cần kế hoạch migration riêng. |

Đây là **danh sách mẫu**, không khẳng định mọi Client đều tương thích với cùng bản MCP Server. Hãy xác định Client versions, dependency, platform, owners, upgrade cadence và thời hạn hỗ trợ.

### 3.2. Đóng băng release candidate

Một test pass đối với `orders-mcp:1.8.0` hôm nay vô nghĩa nếu ngày mai cùng tag trỏ sang image khác. Nên:

- Khóa commit/tag nguồn và dependency versions.
- Ghi checksum/digest của JAR/image.
- Ghi phiên bản runtime/JDK và config profiles.
- Dùng immutable artifact cho staging, canary và rollback.
- Không sửa binary sau test rồi tuyên bố đó là cùng release candidate.

Nếu cấu hình runtime thay đổi sau test, cần xác định phạm vi test phải chạy lại.

## 4. Lập ma trận Client × Server × transport

Một bảng tương thích phải thể hiện **những tổ hợp được cam kết hỗ trợ**, không chỉ latest-to-latest.

| Client | Server v1.7 | Server v1.8 RC | Bộ test cần chạy |
| --- | --- | --- | --- |
| Host A v2.3, HTTP | Đang chạy | **Bắt buộc PASS trước rollout** | initialize, discovery, auth, tool calls, retries, stream. |
| Host A v2.4 RC, HTTP | **PASS nếu cần hỗ trợ rollback** | Bắt buộc PASS | Cả hai phía phiên bản trong rollback window. |
| Host B v1.9, STDIO | Đang chạy | PASS nếu phát hành STDIO artifact mới | Spawn, JSON-RPC stdout, tool semantics, cleanup. |
| Desktop C được hỗ trợ, STDIO | Đang chạy | PASS nếu nhận package mới | OS/JDK paths, permissions, shutdown. |
| Legacy E, SSE | Theo hợp đồng cũ | Không giả định | Test migration hoặc thông báo ngừng hỗ trợ. |

Các ô “PASS” trong bảng là **điều kiện cần đạt trong kế hoạch**, không phải kết quả đã đo ở một hệ thống thật.

### 4.1. Một chiều hay cả hai chiều?

Nếu phát hành **Server trước, Client sau**:

```text
Phase 0: Client old + Server old
Phase 1: Client old + Server new
Phase 2: Client new + Server new
```

Nếu có khả năng rollback Server ở Phase 2, bạn cần thêm tổ hợp:

```text
Client new + Server old
```

Nếu không hỗ trợ tổ hợp này, kế hoạch rollback phải nói rõ **rollback đồng thời Client**, phân luồng traffic hoặc trì hoãn rollout Client; không đơn giản rollback Server một mình.

### 4.2. Chia theo tính năng, không chỉ theo tên phiên bản

Một Client có thể yêu cầu `tools` capability, nhưng không dùng `resources` hoặc `prompts`. Test capability là **điều kiện được thương lượng/advertise thực tế**:

- Khi Server có `tools`, Client phải gọi được danh mục và tool cần thiết.
- Khi Server không hỗ trợ `resources`, Client không được mặc định luôn gọi `resources/list` rồi coi thiếu capability là lỗi của Server.
- Khi một Client thật phụ thuộc `prompts/get`, việc Server mới vô tình bỏ `prompts` phải bị chặn phát hành.
- Khi Client không hỗ trợ một capability mới, Server phải có hành vi compatible hoặc ghi rõ breaking change.

## 5. Protocol handshake là cổng kiểm tra đầu tiên

MCP trao đổi JSON-RPC; Client và Server cần khởi tạo và thống nhất cách tương tác trước khi thực thi tools.

Một request `initialize` minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "spring-ai-host-test",
      "version": "2.4.0-rc"
    }
  }
}
```

Một response hợp lệ minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.8.0"
    }
  }
}
```

Đây là **fixture theo một protocol version ví dụ**, không phải khẳng định mọi release mới nhất dùng đúng version này. `serverInfo.version` là version ứng dụng, **không** phải `protocolVersion`.

### 5.1. Điều cần khẳng định trong test

1. Server trả JSON-RPC response đúng `id`.
2. `protocolVersion` được Client SDK chấp nhận theo **quy tắc thương lượng của version đang test**.
3. `capabilities` có các nhóm mà Client thực sự cần dùng.
4. `serverInfo` hợp lệ về hình dạng và không bị dùng làm chứng cứ authentication.
5. Client hoàn tất lifecycle khởi tạo, thường gồm `notifications/initialized` khi thích hợp.
6. Chỉ sau đó, Client mới khám phá và gọi tool theo capability được phép.
7. Khi không có version chung, Client báo **protocol incompatibility** có thể chẩn đoán, không giả mạo thành success.

Không chấp nhận handshake chỉ vì HTTP status 200 hoặc child process `isAlive() == true`.

### 5.2. Xử lý version mismatch

Server có thể đề nghị một version khác hoặc trả lỗi tùy version/SDK. Client **không được âm thầm làm như đã thương lượng thành công** nếu response không thuộc tập mà nó chấp nhận.

```text
Client requested version X
    → Server responds version Y
    → Client checks supported versions
       ├─ compatible → initialize continues
       └─ incompatible → controlled failure, no tool call
```

Tránh hardcode “mọi version chứa chuỗi `2025` đều tương thích”. Protocol version không phải semantic version kiểu `major.minor.patch`.

## 6. Kiểm thử hợp đồng công cụ: schema và ngữ nghĩa

`tools/list` là contract discovery. Cần lưu **snapshot đã chuẩn hóa** từ Server cũ và Server ứng viên để so sánh, nhưng **snapshot diff chỉ là tín hiệu, không phải quyết định cuối**.

### 6.1. Ví dụ công cụ ở bản cũ

```json
{
  "name": "orders_get_status",
  "description": "Lấy trạng thái đơn hàng",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

### 6.2. Thay đổi có nguy cơ phá Client cũ

```json
{
  "name": "orders_get_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderNumber": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": ["orderNumber"],
    "additionalProperties": false
  }
}
```

Client cũ vẫn gửi `orderId`, nên request giờ có thể **thiếu `orderNumber`** và bị từ chối. Đổi tên field chỉ vì ý nghĩa dễ hiểu hơn cũng là **breaking contract**.

### 6.3. Bảng phân loại thay đổi

| Thay đổi | Đánh giá mặc định | Điều cần kiểm chứng |
| --- | --- | --- |
| Thêm tool mới | Thường không phá client cụ thể chỉ gọi tên cũ. | Host có tự expose tool nhạy cảm hoặc bị collision? |
| Bỏ/đổi tên tool cũ | Breaking nếu Client còn dùng. | Consumer impact, migration/alias. |
| Thêm optional input field có default | Có thể tương thích. | JSON Schema/validation, Client cũ không gửi field vẫn chạy. |
| Thêm `required` field | Thường breaking. | Client cũ có tạo được input mới không? |
| Đổi `string` → `integer` hoặc enum hẹp hơn | Thường breaking. | Values cũ còn hợp lệ? |
| Giảm `maximum`/`maxLength` | Có thể breaking. | Dữ liệu thực cũ có vượt? |
| Thay default value | Có thể breaking về ngữ nghĩa. | Behavioral test, không chỉ schema. |
| Thêm output field | Có thể tương thích nếu consumer bỏ qua unknown. | Strict decoders, typed DTOs, schema constraints. |
| Bỏ output field hoặc đổi kiểu | Thường breaking cho consumers phụ thuộc. | Structured content/response parsing. |
| Thay `isError` hoặc error codes | Có thể breaking. | Host error handling/retry logic. |
| Tool đọc chuyển thành tool ghi | Breaking, nguy hiểm. | Approval/authorization, side effect audit. |

**Không khẳng định mọi thay đổi thêm field đều an toàn.** Nếu Client sử dụng strict parser, strict DTO, giới hạn `additionalProperties` hoặc model tool schema compatibility, output mới cũng có thể làm Client lỗi.

### 6.4. Tool annotations không quyết định cấp phép

`readOnlyHint`, `destructiveHint` hoặc metadata tương tự có thể giúp Host hiểu cách trình bày tool. Chúng là **hints**, không bảo đảm Server không có side effect. Một thay đổi từ tool đọc sang ghi phải được đánh giá bằng **semantics/backend behavior**, không chỉ so sánh annotations.

### 6.5. Description và tác động lên model

Đổi `description` không nhất thiết phá parser nhưng có thể thay đổi **cách model lựa chọn tool**. Test E2E nếu thay mô tả:

- Model có chọn tool phù hợp không?
- Có gọi nhiều lần không cần thiết không?
- Có chọn tool ghi thay cho tool đọc không?
- Có tiếp tục tuân thủ approval/permissions không?

Test deterministic contract vẫn là nền tảng; model behavior testing là lớp bổ sung, không dùng để thay kiểm tra schema.

## 7. Kết quả công cụ: kiểm tra nhiều hơn `HTTP 200`

Một lời gọi:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "orders_get_status",
    "arguments": {
      "orderId": "OD-104"
    }
  }
}
```

Server có thể trả:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn OD-104 đang được giao."
      }
    ],
    "isError": false
  }
}
```

### 7.1. Các kết quả phải được test riêng

**Thành công:** `CallToolResult` có content/structured data đúng contract và không báo tool error.

**Tool error:** Server có thể trả result với `isError: true`. Đây là lỗi ở **nghiệp vụ/tool layer**, không mặc định là HTTP 500.

**JSON-RPC error:** Lỗi protocol/method/handler có cấu trúc `error`. Không phải cùng một dạng với `CallToolResult.isError`.

**HTTP transport error:** 401/403/429/503, TLS hoặc timeout có thể xảy ra **trước khi có MCP JSON-RPC result**.

**Không nhận response:** Kết quả có thể UNKNOWN nếu request gây side effect đã đến backend. Không tự coi mọi timeout là “chưa làm gì”.

### 7.2. Structured content và typed consumers

Khi Server dùng output dạng cấu trúc được hỗ trợ bởi version giao thức/SDK, Client có thể parse vào DTO:

```json
{
  "orderId": "OD-104",
  "status": "IN_TRANSIT",
  "updatedAt": "2026-11-28T10:00:00Z"
}
```

Nếu release mới đổi `status` thành nested object hoặc bỏ `updatedAt`, Client cũ có thể lỗi dù text `content` vẫn hiển thị bình thường. Cần **consumer contract tests thực tế** cho cả content blocks và `structuredContent` khi được dùng.

### 7.3. Pagination và output-size policy

Nếu Server đổi response từ “toàn bộ danh sách” sang phân trang `hasMore/nextCursor`:

- Client cũ có hiểu kết quả chỉ là một trang không?
- Một phần dữ liệu có bị model trình bày là toàn bộ không?
- Cursor có quyền/tenant/expiry phù hợp không?
- Server có tiếp tục hỗ trợ tham số `limit`/filter cũ trong giai đoạn migration không?

Một thay đổi để tối ưu hiệu năng vẫn có thể là **breaking semantic change** nếu Client cũ không hiểu `hasMore`.

## 8. Kiểm thử resources và prompts ngoài tools

Không phải hệ thống nào cũng dùng đủ ba nhóm capability. Nhưng nếu các Clients thực tế đang dùng MCP resources/prompts, đây là một phần của compatibility gate.

### 8.1. Resources

Khi Server công bố `resources` theo capability/version thích hợp, cần test:

- `resources/list`/`resources/read` cho URI còn được hỗ trợ.
- Resource templates và URI format khi được dùng.
- MIME type/encoding/content blocks.
- Access control ở resource và per-tenant isolation.
- Phân trang/notifications khi Server/Client thực sự hỗ trợ.
- Hành vi của resource bị xóa/di chuyển: báo rõ not found/migration.

Ví dụ:

```text
resource URI cũ:
  catalog://products/SKU-101

resource URI mới:
  inventory://items/SKU-101
```

Đổi scheme/prefix mà không có alias hoặc migration có thể phá Client lưu URI cũ.

### 8.2. Prompts

Khi Client sử dụng `prompts/list` và `prompts/get`:

- Giữ tên prompts mà Clients đang gọi.
- Kiểm tra arguments `required`/`optional`.
- Kiểm tra roles/content phù hợp với model/Host hiện tại.
- Không đưa dữ liệu bí mật vào prompt response chỉ vì SDK mới hỗ trợ rich content.
- Khi Server thay template, kiểm thử tác động đến các tool calls và safety behavior.

Ví dụ một prompt cũ yêu cầu `locale` tùy chọn; biến nó thành required sẽ khiến Host cũ không gọi được `prompts/get` nếu chưa bổ sung input.

### 8.3. Capability absence không tự là lỗi

Nếu Server không advertise `prompts`, một Client chỉ dùng tools vẫn có thể hoạt động. Test nên **đánh giá nghĩa vụ của từng consumer**, không buộc mọi MCP Server đều có mọi capability tùy chọn.

## 9. STDIO: kiểm tra artifact và tiến trình con trên môi trường thật

Với STDIO, Client spawn Server qua command/args và giao tiếp bằng `stdin/stdout`. Đây là **process boundary**, không phải HTTP endpoint.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant P as Child MCP Server
    participant L as stderr reader
    H->>P: Spawn java -jar orders-stdio.jar
    P-->>L: Startup diagnostics (stderr)
    H->>P: initialize (stdin)
    P-->>H: JSON-RPC response (stdout)
    H->>P: notifications/initialized (stdin)
    H->>P: tools/list (stdin)
    P-->>H: tools metadata (stdout)
    H->>P: tools/call (stdin)
    P-->>H: tool result (stdout)
    H->>P: close/stdin EOF per lifecycle
    P-->>L: Shutdown diagnostics
```

### 9.1. Checklist tương thích STDIO

| Điều kiện | Test bắt buộc |
| --- | --- |
| JDK/OS/architecture | Child executable chạy trên runtime đích; không thiếu native dependency. |
| Command và args | `java`/JAR path/working directory resolved đúng từ Host. |
| `stdout` | Chỉ MCP JSON-RPC messages hợp lệ, không banner/log. |
| `stderr` | Log riêng, được drain để tránh pipe bị đầy. |
| Encoding | UTF-8 và newline-delimited JSON-RPC đúng trên wire. |
| Handshake | `initialize`/`initialized` và capabilities tương thích. |
| Tool lifecycle | `tools/list`, `tools/call`/errors đúng schema. |
| Concurrent requests | Responses ghép bằng `id` đúng; không đọc stdout bằng nhiều thread cạnh tranh. |
| Shutdown | Đóng pipe và process đúng ownership; không process mồ côi. |
| Timeout/cancel | Hủy đúng request theo khả năng SDK/Server, không kill shared process tùy tiện. |

### 9.2. Không sửa lỗi bằng cách trộn stderr vào stdout

Trong một Host viết Java:

```java
ProcessBuilder builder = new ProcessBuilder(
        javaBinary, "-jar", stdioArtifact);
builder.redirectErrorStream(false);
Process child = builder.start();
```

`redirectErrorStream(true)` sẽ đưa diagnostic log vào protocol channel và có thể làm fail initialize. **Cần async stderr drain riêng**, không merge streams.

### 9.3. Thử đúng phiên bản Host

Không phải chỉ chạy:

```text
java -jar orders-stdio.jar
```

rồi nhìn terminal thấy process sống. Phải dùng **MCP Client/SDK được hỗ trợ**, gửi handshake và chạy tool qua pipes. Với một release có nhiều desktop/CI Hosts, test **các Client versions + OS runtimes** thật sự cần hỗ trợ.

### 9.4. Rollback không phải thay file đang chạy

Với STDIO, mỗi Host có thể đang giữ một child process được spawn từ JAR phiên bản cũ. Khi phát hành mới, thường là:

1. Phân phối artifact mới theo đường dẫn/version bất biến.
2. Cấu hình Host dùng artifact mới cho **những process sẽ được spawn tiếp theo**.
3. Quản lý existing child processes theo lifecycle/timeout.
4. Nếu có lỗi, pin lại artifact cũ và spawn process mới.
5. Không “ghi đè trực tiếp JAR đang chạy” rồi giả định existing processes lập tức trở lại code cũ.

Đánh giá Windows file locks, mounted volumes, launch scripts và biến môi trường trong rollback drill.

## 10. Streamable HTTP: test giao thức qua proxy, auth và session

Với HTTP, một deployment có thể có:

```text
Spring AI MCP Client
   → HTTPS / load balancer / ingress
   → MCP Server replicas
   → backend services
```

### 10.1. Vấn đề cần test

- Endpoint MCP thực tế (ví dụ `/mcp`) và HTTP methods đúng theo SDK.
- Headers `Content-Type`/`Accept` và streaming khi request cần.
- TLS/CA/truststore, auth challenge, bearer token/scope.
- Reverse proxy forwarding/rewrites, idle timeouts và buffering.
- Session management/headers khi transport ở chế độ stateful.
- Reconnect/initialize và behavior khi Pod bị thay đổi.
- Load balancing tới các replicas khác phiên bản trong rolling deployment.
- Max payload, rate/quota, per-tool authorization ở Gateway/Server.

Không kết luận “MCP tương thích” chỉ vì `GET /actuator/health/readiness` trả 200.

### 10.2. Legacy SSE không phải Streamable HTTP

Nếu còn Client dùng legacy SSE transport, **không** mặc định URL có SSE là thay thế cho Streamable HTTP. Chúng khác lifecycle, endpoint shape và methods. Có thể cần:

- Giữ một endpoint/adapter cũ trong migration window nếu policy cho phép;
- Nâng Client trước khi thay Server;
- Chạy song song hai Server versions/transports có routing rõ;
- Công bố thời hạn deprecation và hỗ trợ rollback.

Không tự sửa `spring.ai.mcp.*` property theo trí nhớ rồi xem đã kích hoạt đúng transport; test HTTP wire/SDK Client là nguồn xác nhận.

### 10.3. Stateful session và canary

```text
initialize session S1 → replica A (Server v1.7)
tools/call in session S1 → replica B (Server v1.8)
```

Nếu A giữ session state trong memory mà B không chia sẻ, Client có thể nhận lỗi. Canary 10% theo **từng request** có thể nguy hiểm hơn canary theo **session**.

Chọn một chiến lược đã test:

- Route sticky per session/connection nếu Server stateful cần.
- Shared session store tương thích nếu framework hỗ trợ.
- Stateless mode nếu Server/SDK và use case thực sự hỗ trợ.
- Reinitialize/reconnect rõ khi kết thúc session cũ.
- Drain existing sessions trước khi xóa Pod phiên bản cũ.

Không sử dụng session identifier làm authentication token hoặc metric label unique. Authentication/authorization vẫn độc lập.

### 10.4. Streaming/proxy errors

HTTP 200 không đủ nếu proxy **buffer event stream** tới khi request kết thúc. Test phải đo thời điểm Client nhận từng event hoặc response, phát hiện:

- Mất tiến độ/timeout do buffering.
- Stream bị cắt khi rolling update.
- Header cần thiết bị ingress loại bỏ.
- Client bị lỗi khi nhận response từ Server version khác.
- Cancellation/disconnect không cleanup resource.

## 11. Xác thực và phân quyền là một phần của compatibility gate

Một Server mới khởi động thành công nhưng bắt mọi Client cũ nhận 401/403 là **release thất bại**. Ngược lại, nếu Server mới bỏ kiểm tra audience/tenant và tool call thành công cho tất cả thì “functional tests PASS” lại che một lỗ hổng nghiêm trọng.

### 11.1. Ma trận security

| Test | Kỳ vọng |
| --- | --- |
| Không có credentials khi HTTP yêu cầu auth | Từ chối trước tool business logic. |
| Expired/wrong issuer token | Từ chối. |
| Wrong resource audience token | Từ chối; không chấp nhận token cho MCP Server khác. |
| Hợp lệ nhưng thiếu scope | Không cho gọi tool cần quyền đó. |
| Có scope nhưng không sở hữu đơn/khác tenant | Từ chối object-level authorization. |
| Đúng user/scope/tenant/target | Thực hiện theo nghiệp vụ. |
| Tool ghi chưa có approval nếu policy yêu cầu | Không thực thi trước xác nhận đáng tin. |
| Tool/resource không nằm allowlist Host | Host không tự công bố/gọi ngoài policy. |

Khi thay đổi OAuth Protected Resource Metadata, authorization server discovery hoặc client registration, test với **đúng authentication flow và Client version** đang sử dụng. Không trao quyền ghi quá rộng chỉ để tránh 403 trong rollout.

### 11.2. STDIO security cũng có thể bị regression

STDIO không dùng OAuth transport theo cách HTTP, nhưng child process vẫn có quyền OS, filesystem và backend credentials. Release mới có thể:

- Vô tình chạy process bằng root/admin.
- Truy cập path ngoài workspace được phép.
- Log environment secrets ra stderr.
- Cho model truyền arbitrary shell command/path.
- Dùng service account chung làm lộ dữ liệu giữa tenants.

Test các boundary này ngay cả khi `initialize` và `tools/call` đều thành công.

### 11.3. Không dùng correlation/trace ID như bằng chứng quyền

`conversationId`, `traceId`, `mcpRpcRequestId` giúp điều tra nhưng **không cấp quyền**. Việc rollback thay code không được nới auth để giữ compatibility bằng mọi giá.

## 12. Chia tầng test: nhanh trước, đắt sau

```mermaid
flowchart TD
    A["1. Unit/schema diff"] --> B["2. Consumer-driven contract"]
    B --> C["3. MCP SDK integration"]
    C --> D["4. STDIO / HTTP wire+security tests"]
    D --> E["5. Deployment smoke + multi-version tests"]
    E --> F["6. Fault, load, rollback drills"]
    F --> G["7. ChatClient/model E2E khi cần"]
```

**Mục tiêu:** Loại lỗi schema nhanh trước khi tạo cluster test; sau đó kiểm chứng actual wire, identity, sessions và artifact.

| Tầng | Mô tả | Khi nào chặn release |
| --- | --- | --- |
| Unit/schema | Validate DTO/JSON Schema, diff tool inventory. | Mất required/đổi kiểu trái contract. |
| Consumer-driven contract | Chạy input/output fixtures của Client đang hỗ trợ. | Client cũ không còn parse/gọi được. |
| SDK integration | Test MCP Client thật ↔ MCP Server thật/fake. | Handshake/capability/tool lifecycle lỗi. |
| Transport | Process STDIO, HTTP proxy/TLS/session, timeouts. | Startup/route/stream/protocol framing lỗi. |
| Security | OAuth/tenant/scope/approval, secrets. | Authorization regression. |
| Load/fault | Concurrency, errors, retries, rolling drain. | SLO/side-effect safety không đạt. |
| ChatClient E2E | Model chọn tool và phản hồi khi tool lỗi. | Model safety/UX regression quan trọng. |

Không dùng test gọi trực tiếp `OrderService` để thay một test có spawn process STDIO. Không dùng một câu ChatClient trả lời đúng để chứng minh MCP tool thực sự đã được gọi.

### 12.1. Một release gate cần ghi bằng chứng

Mỗi test case nên có:

```text
testId
clientVersion / serverArtifactDigest
transport + OS/JDK
configProfile / authMode
protocolVersion negotiated
capabilities used
tool/resource/prompt contract revision
result: PASS / FAIL / NOT_APPLICABLE
log/trace link đã lọc nhạy cảm
owner + timestamp
```

**NOT_APPLICABLE phải có lý do**, ví dụ Client không dùng `prompts`; không để trống các tests khó rồi tự động coi là PASS.

## 13. Consumer-driven contract tests cho Client cũ

Một cách hiệu quả là lưu bộ **fixtures từ các Clients đang được hỗ trợ**:

```text
contracts/
  host-a-v2.3/
    initialize-request.json
    expected-capabilities.json
    orders-get-status-input.json
    orders-get-status-output-assertions.json
  host-b-v1.9/
    ...
```

Đây là sơ đồ logic trong dự án tham khảo, **không phải yêu cầu tạo files khác trong bài học này**.

### 13.1. Ví dụ input fixture của Client cũ

```json
{
  "name": "orders_get_status",
  "arguments": {
    "orderId": "OD-104"
  }
}
```

Một Server mới chỉ hỗ trợ `orderNumber` sẽ fail case này. Với contract được bảo đảm, cần giữ alias/adapter tạm thời hoặc thực hiện breaking rollout có kiểm soát.

### 13.2. Test theo behavior, không chỉ snapshot byte-to-byte

Một test có thể assert:

```text
Given: order OD-104 thuộc tenant A, status=IN_TRANSIT
When : Host A v2.3 gọi orders_get_status(orderId=OD-104)
Then : MCP tool result is not error
And  : output structure has orderId:string, status:string
And  : status == IN_TRANSIT
And  : no field belonging to tenant B is returned
```

**Không nên** so sánh toàn bộ JSON text theo thứ tự property nếu contract không yêu cầu thứ tự. JSON object member ordering thường không mang ý nghĩa; typed structural validation và semantic assertions bền vững hơn.

### 13.3. Mẫu JUnit kiểm tra compatibility của JSON Schema

Đoạn Java minh họa một **check đơn giản của bộ test riêng**; nó không thay JSON Schema validator tiêu chuẩn:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import java.util.Set;
import java.util.HashSet;
import static org.junit.jupiter.api.Assertions.*;

class ToolContractCompatibilityTest {
    private final ObjectMapper json = new ObjectMapper();

    @Test
    void previouslyRequiredInputMustStillBeAccepted() throws Exception {
        JsonNode oldInput = json.readTree("""
            {
              "type": "object",
              "properties": {"orderId":{"type":"string"}},
              "required": ["orderId"],
              "additionalProperties": false
            }
            """);
        JsonNode candidateInput = json.readTree("""
            {
              "type": "object",
              "properties": {
                "orderId":{"type":"string"},
                "locale":{"type":"string"}
              },
              "required": ["orderId"],
              "additionalProperties": false
            }
            """);

        Set<String> requiredOld = strings(oldInput.path("required"));
        Set<String> requiredNew = strings(candidateInput.path("required"));

        // Điều kiện cần, CHƯA phải điều kiện đủ về tương thích.
        assertTrue(requiredOld.containsAll(requiredNew),
                "Candidate introduces required fields");
        assertEquals("string", candidateInput.path("properties")
                .path("orderId").path("type").asText());
    }

    static Set<String> strings(JsonNode array) {
        Set<String> out = new HashSet<>();
        if (array.isArray()) {
            array.forEach(node -> out.add(node.asText()));
        }
        return out;
    }
}
```

Ví dụ trên chỉ kiểm tra **không xuất hiện required field mới** và type của `orderId`. Nó **chưa kiểm tra** enum, default, pattern, maxLength, nested schemas, `oneOf`, additionalProperties, semantic side effects, output compatibility hoặc actual MCP Client. Production cần validator đúng JSON Schema dialect, consumer fixtures và protocol integration test. Không dùng một điều kiện subset đơn giản để phát hành tool nhạy cảm.

### 13.4. Test đầu ra có `structuredContent`

Nếu Client đã đọc `structuredContent.orderId`:

```text
Server old: content + structuredContent(orderId, status)
Server new: content + structuredContent(orderNumber, state)
```

Ngay cả khi Client vẫn nhận text dễ hiểu, typed consumer có thể fail. Giữ một bộ **đầu ra giả lập** từ Server cũ cho contract assertions, chạy cả với Server mới và các phiên bản SDK Client cần hỗ trợ.

## 14. Fault injection: phải kiểm thử khi mọi thứ không diễn ra đúng

Một ứng dụng có thể pass initialize, `tools/list` và một lời gọi tool happy path nhưng vẫn thất bại khi upgrade nếu transport bị ngắt đúng lúc đang xử lý.

### 14.1. Chia lỗi theo nơi phát sinh

| Nguồn lỗi | Ví dụ tiêm lỗi | Điều cần kiểm chứng |
| --- | --- | --- |
| **Protocol** | Sai version, response `id` khác request, JSON malformed. | Client báo lỗi chính xác và không nhầm thành tool success. |
| **STDIO** | Process không spawn, banner stdout, stderr flood, EOF. | Bounded timeout, tách pipes, không orphan process. |
| **HTTP** | TLS fail, 401/403, 429, 502/503, proxy buffer stream. | Không retry vô hạn; auth và fallback đúng. |
| **MCP Server** | Tool throw exception, callback timeout, capability thiếu. | Phân biệt tool error/protocol error, cleanup. |
| **Backend** | DB query timeout, conflict/version thay đổi, API 503. | Không vượt giới hạn concurrency và không báo success sai. |
| **Session** | Rolling restart, chuyển Pod, session expired. | Reconnect/reinitialize theo hợp đồng. |
| **Stateful jobs** | Accepted nhưng mất response, worker restart. | Job ID/status có thể tra cứu; không tạo lại job tùy tiện. |
| **Observability** | Trace context mất, logging bị đổi sang stdout. | Vẫn có metric/log đủ điều tra, không leak credential. |

### 14.2. Lỗi có thể phát hiện được và lỗi chưa rõ outcome

Với tool chỉ đọc:

```text
tools/call orders_get_status
   → MCP HTTP 503 trước khi handler nhận
   → request thất bại, có thể retry theo rate/timeout policy
```

Với tool ghi:

```text
tools/call orders_cancel_order
   → Backend commit thành công
   → Server gửi response nhưng kết nối đứt
   → Host chỉ thấy timeout
```

Trong tình huống thứ hai, **Host không biết chắc lệnh đã được thực hiện hay chưa**. Test phải kiểm tra:

1. Không tự gửi một lệnh hủy mới với transaction ID khác.
2. Có `businessOperationId`/idempotency key khi nghiệp vụ yêu cầu.
3. Có đường đọc trạng thái/backend reconciliation.
4. Người dùng nhận thông báo chính xác `UNKNOWN/PENDING` nếu chưa xác minh.
5. Rollback Server không làm mất hồ sơ giao dịch đã commit.

### 14.3. Kiểm thử timeout và cancellation

Nếu MCP SDK/transport hỗ trợ `notifications/cancelled`:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 7,
    "reason": "Release test timeout"
  }
}
```

Notification này nhắm **JSON-RPC request ID 7 trên connection tương ứng**. Nó không yêu cầu response riêng và không chứng minh backend đã dừng. Test cần phân biệt việc Client ngừng chờ, Server nhận cancel, backend hợp tác dừng, và transaction đã thực thi trước đó.

### 14.4. Negative tests phải có cleanup

Khi giả lập Server treo, child process crash hoặc HTTP stream vô hạn:

- Test runner có deadline hữu hạn.
- STDIO child process/reader threads được dọn trong `finally`.
- HTTP connections và response bodies được đóng.
- Không để queues/permits bị leak sau cancel.
- Test data/transaction được reset trong môi trường cô lập.
- Chỉ assert lỗi mà Server thực tế cam kết; không phụ thuộc nguyên văn exception message dễ đổi theo SDK.

## 15. Chạy kiểm thử trên artifact và môi trường thật

Một test trong cùng JVM gọi business service trực tiếp không chứng minh packaging tương thích. Nên có một tầng **artifact validation** sử dụng chính JAR/image đang định phát hành.

### 15.1. STDIO artifact test

```text
Build JAR → Spawn với executable/args/env thật
    → initialize
    → tools/list
    → tools/call với fixture
    → gửi tình huống lỗi
    → shutdown và chờ process exit
```

Các biến thể nên chạy:

- JDK/OS tương ứng desktop Host/CI nếu nằm trong phạm vi hỗ trợ.
- Java command/path có khoảng trắng hoặc launcher wrapper.
- Profile production nhưng dùng backend mock an toàn.
- Startup chậm và không thể khởi động.
- STDERR nhiều logs trong khi stdout chỉ JSON-RPC.
- Tool request có Unicode/JSON escaping.
- Tool call timeout, hủy request, process cleanup.

Nếu thay executable path trong config Client sau khi build nhưng không test launcher path mới, kết quả contract test trên fixture cũ **không đủ**.

### 15.2. HTTP artifact test

```text
Build image → Deploy isolated environment
    → gateway TLS/auth
    → MCP initialize
    → tools/list/resources/list/prompts/list khi có capability
    → tools/call fixture
    → streaming/session/reconnect
    → security + failure injection
    → rollout/drain test
```

Cần test cả **đường qua ingress/proxy thật** lẫn đường trực tiếp tới Server (nếu được phép) để phân biệt lỗi ứng dụng với lỗi network/proxy.

### 15.3. Environmental drift

Local có thể dùng:

```text
HTTP localhost, no proxy, mock identity
```

Production:

```text
HTTPS, ingress, OAuth, 3 replicas, restricted egress
```

Một test local PASS không chứng minh routing/auth/session production. Staging nên mô phỏng **những đặc tính tạo ra lỗi**, đặc biệt TLS/auth, load balancing, session affinity, timeouts, secrets và giới hạn mạng.

## 16. Schema dữ liệu và quy trình expand–migrate–contract

Một nguồn phá rollback thường bị bỏ qua: **Server mới đã thay dữ liệu hoặc database schema** khiến Server cũ không còn chạy được.

### 16.1. Ví dụ migration nguy hiểm

Phiên bản cũ đọc:

```sql
SELECT status FROM orders WHERE id = ?;
```

Phiên bản mới đổi cột:

```sql
ALTER TABLE orders RENAME COLUMN status TO status_code;
```

Nếu rollback ngay về Server cũ sau khi migration đã chạy, query cũ có thể lỗi vì `status` không còn tồn tại.

### 16.2. Triển khai expand–migrate–contract

Đây là chiến lược triển khai dữ liệu thường hữu ích, không phải một feature của MCP:

```mermaid
flowchart LR
    A["Expand<br/>Thêm cấu trúc mới không phá cũ"] --> B["Deploy compatible reader/writer"]
    B --> C["Migrate / backfill dữ liệu"]
    C --> D["Verify dual-read/write behavior"]
    D --> E["Quá thời hạn rollback<br/>và hết Client cũ"]
    E --> F["Contract<br/>Xóa cấu trúc cũ sau"]
```

Một quy trình minh họa:

1. **Expand:** Thêm `status_code`, giữ `status` để Server cũ vẫn đọc được.
2. **Compatible application:** Server mới có thể đọc cũ/mới hoặc được bảo đảm dữ liệu chuyển đổi; nếu cần, dual-write theo thiết kế nhất quán.
3. **Backfill:** Migrate dữ liệu có thể chạy lại an toàn, đo độ đầy đủ và lỗi.
4. **Verify:** Chạy Server cũ và mới trên dữ liệu đã migrate ở staging.
5. **Contract:** Chỉ xóa `status` sau khi rollback window kết thúc và không còn consumer cũ.

**Không bật dual-write bừa bãi:** Nếu viết hai cột trong các transaction khác nhau, có thể tạo dữ liệu bất nhất. Cần quy tắc nguồn sự thật, transaction/CDC/outbox hoặc migration strategy đúng theo hệ DB.

### 16.3. Rollback schema thường khó hơn rollback binary

Một migration có tính phá hủy hoặc thay đổi encoding dữ liệu có thể **không đảo ngược được** bằng một `ALTER TABLE` đơn giản. Backup/restore toàn DB cũng có thể xóa giao dịch hợp lệ xảy ra sau backup.

Vì vậy rollback plan phải ghi:

- Migration version đã chạy.
- Server cũ có đọc/ghi được schema hiện tại không.
- Dữ liệu mới có field/enum mà code cũ không hiểu không.
- Có snapshot/backup và quy trình phục hồi được thử trước chưa.
- Có cần tạm dừng ghi, chuyển traffic hoặc thực hiện compensation không.
- Ai có quyền ra quyết định restore dữ liệu và chấp nhận mất/merge dữ liệu.

Không coi “có backup” là bằng chứng đã có **khả năng rollback an toàn**.

## 17. Tác vụ có side effect và job bất đồng bộ

Đổi lại Server version không tự hoàn tác:

- Email đã gửi.
- Đơn đã hủy.
- Khoản hoàn tiền đã tạo.
- Role đã cấp.
- File đã xóa.
- Background export job đang chạy.

### 17.1. Cần một business operation ledger

Một thiết kế ứng dụng có thể lưu:

```text
businessOperationId
  actionType
  target + tenant/principal (đã bảo vệ)
  idempotencyKey
  requestedAt / committedAt
  status = PENDING | ACCEPTED | SUCCEEDED | FAILED | UNKNOWN
  externalTransactionId / jobId
  serverReleaseVersion
```

Đây là **schema nghiệp vụ minh họa**, không phải dữ liệu chuẩn MCP. Ledger hỗ trợ xác định Server v1.8 đã thực hiện những gì trước khi rollback.

### 17.2. JSON-RPC `id` không phải idempotency key

Một request:

```json
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"orders_cancel_order","arguments":{"orderId":"OD-104"}}}
```

có thể được retry dưới `id=8` sau reconnect. Hai JSON-RPC requests khác nhau **có thể đại diện cùng một hành động nghiệp vụ**. Chống duplicate cần một khóa nghiệp vụ ổn định được backend xác minh, không chỉ so `id`.

### 17.3. Outcome UNKNOWN là trạng thái nghiêm túc

```text
MCP Server v1.8 commit → response bị mất
Host thấy timeout → canary bị rollback
MCP Server v1.7 khởi động lại
```

Không được nói “vì rollback rồi nên giao dịch không tồn tại”. Đối soát theo `businessOperationId`/job ID hoặc trạng thái hệ thống nguồn; chỉ sau khi xác minh mới báo cuối cùng.

### 17.4. Background jobs qua release

Nếu Server trả:

```json
{"jobId":"job-demo-83","status":"ACCEPTED"}
```

thì nghĩa là **đã tiếp nhận**, chưa chắc hoàn tất. Test:

- Worker mới có đọc được jobs tạo bởi Server cũ không?
- Worker cũ có đọc được jobs tạo bởi Server mới khi rollback không?
- Jobs có thể được resume/retry/đối soát mà không duplicate side effects không?
- Cancel MCP request có ảnh hưởng job hay cần tool/API hủy job riêng?
- Job ID/trạng thái có được giữ dù Pod tạo nó bị xóa không?

Không giữ state của tác vụ bền vững chỉ trong memory của Pod nếu yêu cầu khôi phục qua restart.

## 18. Kiểm soát thay đổi cấu hình, secrets và phiên bản Client

Không phải regression nào cũng đến từ code. Một Server mới có thể được deploy với:

```text
wrong MCP path
wrong SPRING_PROFILES_ACTIVE
wrong OAuth resource audience
missing truststore
wrong secret version
too-short proxy idle timeout
tool allowlist changed unintentionally
```

### 18.1. Configuration contract

Định nghĩa những property có ý nghĩa vận hành:

| Nhóm cấu hình | Cần xác minh |
| --- | --- |
| Transport/mode | STDIO không mở HTTP ngoài ý định; HTTP có endpoint đúng. |
| Backend URL | Chỉ tới nguồn đúng môi trường, không trộn prod/staging. |
| Credentials | Secret reference tồn tại, scope tối thiểu, không log raw value. |
| TLS | CA/truststore/hostname verification đúng. |
| Timeout/retry | Phù hợp request deadline và không retry tool ghi mù. |
| Quota/rate/payload | Giữ giới hạn hoặc thay đổi có phê duyệt. |
| Tool exposure | `tools/list` khớp allowlist ở profile. |
| Observability | Log/stderr/traces có đủ thông tin, không lộ PII. |
| Session | Stateful/stateless đúng theo SDK và routing. |

Một property do **ứng dụng tự đặt** như `app.mcp.release.version` chỉ có tác dụng khi code đọc/áp dụng nó. Đừng ngầm khẳng định Spring AI có release switch tiêu chuẩn.

### 18.2. Thay secret không phải rollback artifact

Nếu canary lỗi vì secret/certificate vừa rotate:

- Khôi phục **đúng phiên bản secret được phép** hoặc sửa resource registration theo quy trình, không dùng credential cũ đã thu hồi vì bảo mật.
- Kiểm tra hiệu lực, audience/scope và thời hạn.
- Audit ai đổi cấu hình.
- Đảm bảo bản code cũ không vô tình yêu cầu credential đã bị loại bỏ.

Khi rollback một bản vá bảo mật, **không nên tự động khôi phục phiên bản dễ bị khai thác** mà không đánh giá rủi ro và áp biện pháp cô lập/mitigation.

### 18.3. Đảm bảo client-server registry nhất quán

Nếu Host A pin tool callback catalog tại startup nhưng Server đổi `tools/list` khi rollout, Host có thể dùng metadata cũ. Kiểm thử discovery/refresh behavior của phiên bản Spring AI đang dùng; đừng giả định mọi Host tự refresh danh mục khi Server phát thông báo thay đổi.

## 19. Cổng quyết định phát hành: cần tiêu chuẩn đo được

Một nhóm phát hành nên có **điều kiện từ chối** rõ ràng thay vì chỉ nhận xét “trông có vẻ ổn”.

### 19.1. Release gates theo loại rủi ro

| Gate | Bằng chứng cần có | Fail khi |
| --- | --- | --- |
| **Build/provenance** | Immutable digest, JDK/dependency inventory, SBOM. | Không xác định được binary tested. |
| **Protocol** | Initialize và capability matrix. | Client đang được hỗ trợ không handshake được. |
| **Contract** | Tool/resource/prompt fixtures, semantic assertions. | Breaking change chưa được điều phối. |
| **Transport** | STDIO wire sạch; HTTP proxy/streaming/session hoạt động. | Process/proxy behavior sai. |
| **Security** | Auth/tenant/scope/approval tests. | Quyền bị mở rộng hoặc Client hợp lệ không thể sử dụng. |
| **Resilience** | Timeout, cancellation, fault injection, resource cleanup. | Tool ghi có nguy cơ retry lặp, leak/overload. |
| **Performance** | Latency/error/CPU/memory so với baseline. | Regression vượt ngưỡng đã định. |
| **Rollback readiness** | Artifact cũ, schema compatibility, drill evidence. | Không thể phục hồi an toàn. |

### 19.2. SLO và abort criteria

Ví dụ **ngưỡng dùng trong một bài diễn tập**, không phải tiêu chuẩn Spring AI:

```yaml
# releasePolicy là schema TỰ ĐỊNH NGHĨA của nhóm vận hành.
releasePolicy:
  canary:
    minimumRequests: 200
    maximumToolErrorRate: 0.01
    maximumProtocolHandshakeErrorRate: 0.005
    maximumP95LatencyRegressionPercent: 20
    maximumAuthorizationBypassCount: 0
    maximumDuplicateWriteCount: 0
  abortOn:
    - unauthorized-tool-execution
    - missing-tool-in-supported-client
    - suspected-double-payment
    - unbounded-resource-leak
```

**Cảnh báo quan trọng:**

- Định nghĩa cách tính numerator/denominator cho error rate.
- Tách HTTP transport errors, MCP protocol errors, `isError` tool business errors.
- Khi lượng request ít, tỉ lệ có thể biến động mạnh; cần xem sample size và traffic mix.
- Với hành động có tác động, **một lần bypass authorization hoặc duplicate write có thể đủ để dừng**; không chờ đạt 200 requests.
- Đừng lấy lỗi của baseline infrastructure rồi gán cho canary nếu cả stable và canary cùng bị ảnh hưởng.

### 19.3. Ai có quyền phát hành hoặc rollback?

Runbook nên chỉ định:

```text
Release owner     — người chịu trách nhiệm điều phối
Platform operator — người thay traffic/image và kiểm tra probes
Security owner    — người quyết định khi gặp auth regression/vulnerability
Data owner        — người quyết định migration/reconciliation
Client owners     — người xác nhận các consumers quan trọng
Incident lead     — người chốt rollback/mitigation theo chính sách
```

Vai trò có thể kiêm nhiệm trong một nhóm nhỏ, nhưng **người quyết định, tiêu chuẩn, quyền truy cập và kênh thông báo phải rõ**. Không để một bot tự chạy lệnh rollback phá dữ liệu chỉ vì một metric nhiễu.

## 20. Triển khai cuốn chiếu và canary theo từng giai đoạn

```mermaid
flowchart LR
    P["Preflight PASS"] --> S["Staging contract + rollback drill"]
    S --> C["Canary nhỏ, định tuyến đúng sessions"]
    C --> O{"SLO/security PASS?"}
    O -->|"Có"| W["Tăng traffic theo đợt"]
    W --> O
    O -->|"Không"| R["Stop rollout + rollback/mitigate"]
    W --> F["Rollout hoàn tất + hậu kiểm"]
```

Một ví dụ triển khai HTTP:

```text
Staging:
  100% test traffic, smoke + fault + security tests

Canary:
  1% → 5% → 25% → 50% → 100%
  mỗi bước cần đủ thời gian/dữ liệu cho quyết định
```

Các tỉ lệ chỉ là **mẫu**. Với Server stateful, cần phân phối theo **session/tenant cohorts** có kiểm soát thay vì random mỗi HTTP request; với hệ thống ít traffic, có thể dùng synthetic tests và rollout dựa theo nhóm consumers thay vì dựa vào số lượng requests.

### 20.1. Đo baseline đúng cách

So sánh stable và canary trên:

- Loại tool, input size, result size.
- OAuth/tenant classes và traffic giờ cao điểm.
- Timeouts, retries, MCP protocol versions.
- Số connections/sessions/replicas.
- Startup cold/warm behavior nếu liên quan.
- Backend load và dependency incidents.

Không kết luận code mới chậm khi canary phải tải toàn bộ cold cache còn stable đã warmed up, trừ khi startup là một yêu cầu SLO cần đạt.

### 20.2. Feature flags và gradual exposure

Một thay đổi tool có thể được phát hành theo **expand–enable–deprecate**:

```text
Release N:
  add optional tool capability/new tool
  old tool remains functional

Release N+1:
  enable new tool for explicitly supported Host cohort
  test access/approval/latency

Release N+2:
  migrate remaining clients, measure usage

After deprecation window:
  remove old tool only when contract allows
```

Một feature flag phải được xử lý ở **chính sách Host/Server đáng tin**, không phải boolean do model tự điền vào `tools/call.arguments`. Nếu Server cũ không hiểu flag mới, rollback cần xác định default behavior khi flag biến mất.

### 20.3. Không dùng canary để kiểm thử destructive actions trên người dùng thật

Với hoàn tiền, xóa file, cấp quyền hoặc gửi email:

- Ưu tiên pre-production fixtures và sandbox backend.
- Có test consent/authorization trước commit.
- Nếu có limited production canary, dùng cohort nhỏ được cho phép và giám sát chặt theo chính sách.
- Không gửi lặp cùng giao dịch để đo p95; dùng idempotency/status query.
- Từ chối rollout nếu chưa có reconciliation pathway.

## 21. Chuẩn bị rollback: điều kiện cần trước khi phát hành

**Rollback đáng tin phải được chứng minh trước rollout**, không đợi khi incident xảy ra mới thử đoán lệnh.

### 21.1. Gói rollback tối thiểu

| Hạng mục | Bằng chứng |
| --- | --- |
| **Artifact trước** | JAR/image digest chính xác, có thể tải và chạy. |
| **Config trước** | Profiles, endpoint, flags, secrets references được version hóa. |
| **Client state** | Host/Client versions và connection registry có thể quay về. |
| **Tool contract** | Bản trước tương thích với Clients đã được nâng hoặc có kế hoạch rollback Clients. |
| **Database** | Cũ đọc/ghi được schema hiện tại; migration rollback/expand được test. |
| **Sessions** | Cách drain/reconnect/reinitialize khi đổi Pod/process. |
| **In-flight operations** | Xử lý pending/accepted/unknown và job status. |
| **Security** | Không tái bật credential/phương thức xác thực đã bị thu hồi vì rủi ro. |
| **Traffic** | Có quyền và lệnh/GUI thao tác được kiểm tra trong staging. |
| **Verification** | MCP smoke/authorization/safety tests sau rollback. |
| **Communication** | Incident owner, thông báo Clients và mốc đánh giá. |

### 21.2. Chia loại rollback

**Binary rollback:** Chuyển image/JAR/entrypoint về bản trước.

**Configuration rollback:** Khôi phục routing/feature flag/timeout/auth config tương thích mà không đổi binary.

**Traffic rollback:** Ngừng canary và đưa traffic về stable khi cùng lúc tồn tại hai versions.

**Client rollback:** Hạ một số Host versions nếu Client mới không thể giao tiếp với Server cũ.

**Data repair/compensation:** Thực hiện quy trình nghiệp vụ riêng để khắc phục trạng thái sai. Đây **không đồng nghĩa** binary rollback.

### 21.3. Khi nào không nên rollback mù?

Không tự đổi binary nếu:

- Server cũ có lỗ hổng nghiêm trọng mà release mới đang sửa.
- Migration đã xóa dữ liệu/cột cũ; code cũ sẽ làm lỗi dữ liệu nặng hơn.
- Jobs mới có payload không thể đọc bởi worker cũ.
- Old Server sẽ dùng secret/audience đã bị thu hồi.
- Đã có nhiều operations `UNKNOWN` chưa đối soát; chuyển traffic mà không cô lập có thể nhân đôi side effects.

Trong các trường hợp đó, có thể cần **pause writes, disable affected tool, route sang read-only mode, roll forward hotfix hoặc phối hợp data migration**. Quyết định phải do incident owner/nhóm có thẩm quyền thực hiện dựa trên bằng chứng.

## 22. Runbook rollback cho MCP HTTP Server

Một runbook tốt phải chỉ ra **thứ tự**, không chỉ câu “kubectl rollout undo”.

### 22.1. Trước khi đổi traffic

1. **Xác nhận sự cố:** Ghi affected Client cohorts, Server version/digest, error category, thời điểm và trace references.
2. **Cô lập rủi ro:** Dừng canary; có thể vô hiệu tool ghi/giới hạn traffic nếu cần.
3. **Kiểm tra preconditions:** Old image, config và DB/schema còn compatible.
4. **Xử lý in-flight:** Ngừng nhận requests mới trên canary, drain theo deadline và ghi jobs/operations còn UNKNOWN.
5. **Chọn chiến lược:** Traffic switch stable, rollout undo, config/feature flag rollback hoặc roll forward hotfix.

### 22.2. Thao tác hạ tầng minh họa

Trong Kubernetes, khi đang dùng Deployment/rollout history được quản lý đúng, một operator có thể kiểm tra:

```bash
# Chỉ là lệnh minh họa trong runbook; KHÔNG chạy bởi bài học.
kubectl rollout history deployment/orders-mcp-http -n ai-platform
kubectl rollout status deployment/orders-mcp-http -n ai-platform
```

Nếu chính sách tổ chức cho phép và revision trước còn đúng, có thể có phương án:

```bash
# Điều kiện: revision cũ, schema, config, secrets đã được xác minh.
kubectl rollout undo deployment/orders-mcp-http \
  --to-revision=REVIEWED_REVISION \
  -n ai-platform
```

**Không coi `rollout undo` là hành động phổ quát, an toàn trong mọi trường hợp:** GitOps/Helm/operator có thể lập tức reconcile về version mới nếu source-of-truth không đổi; revision history có thể bị hạn chế; schema/session/data state không được công cụ này phục hồi. Trong hệ dùng GitOps, cần cập nhật nguồn khai báo đúng thủ tục thay vì chỉ chỉnh deployment tạm.

### 22.3. Sau khi đổi traffic

1. Chờ readiness và quan sát Pods không crashloop.
2. Dùng **MCP Client phiên bản thực tế** chạy `initialize` và capability tests qua **ingress**.
3. Kiểm tra `tools/list`/`tools/call` các tools quan trọng.
4. Chạy security negative tests: không token, thiếu scope, khác tenant, approval chưa có.
5. Xác minh routing/stickiness/reconnect của sessions.
6. Kiểm tra backend error rate, latency, resource usage và ngưỡng SLO.
7. Đối soát `UNKNOWN/ACCEPTED` jobs và hành động có side effect.
8. Theo dõi trong một cửa sổ ổn định rồi mới đóng incident.

### 22.4. Lưu ý session khi rollback HTTP

```text
Session S1 tạo ở Server v1.8
  → traffic chuyển về Server v1.7
  → v1.7 có thể không biết session S1
```

Không được giả định Server cũ biết in-memory session của Server mới. Cần:

- Drain sessions và cho Client reconnect/reinitialize khi hỗ trợ.
- Dùng session storage tương thích đã test nếu có.
- Route theo session cho tới khi kết thúc nếu an toàn.
- Thông báo gián đoạn ngắn cho Client/user khi không thể bảo toàn session.

Một session ID hoặc HTTP header có thể chứa thông tin nhạy cảm; không log raw hoặc dùng làm authorization token.

## 23. Runbook rollback cho STDIO Server

STDIO thường được Host quản lý như một **child process**; rollback ở đây không phải chuyển HTTP Service.

### 23.1. Chuẩn bị trước

Giả sử phân phối:

```text
/opt/mcp/releases/orders-stdio-1.7.4.jar
/opt/mcp/releases/orders-stdio-1.8.0.jar
```

Host config có thể pin đường dẫn cụ thể. Cả hai JARs phải có checksum, chữ ký/provenance phù hợp, JDK tương thích và profiles đúng.

### 23.2. Trình tự

1. Xác định Host installations/versions đã chuyển sang artifact mới.
2. Ngừng **spawn thêm process version lỗi** bằng cách đổi launcher/connection config tin cậy.
3. Xử lý các existing child processes đang chạy tool: hoàn tất, yêu cầu hủy hoặc drain theo deadline.
4. Với tool ghi đang UNKNOWN, giữ business operation IDs và đối soát.
5. Pin lại executable path, args và env của artifact cũ.
6. Spawn child process mới bằng config đã kiểm tra.
7. Kiểm tra **stdout chỉ JSON-RPC**, stderr riêng, `initialize`, `tools/list`, `tools/call`, error/cancel.
8. Kiểm tra không còn process mồ côi hoặc process chia sẻ tenant sai.
9. Theo dõi startup errors/JDK/OS compatibility trên các Host cần hỗ trợ.

**Không thay JAR bên dưới process đang chạy rồi nói process đã rollback**. Existing JVM giữ code đã load; khi replace path, process mới mới dùng code khác. Windows có thể khóa file đang mở, cần versioned paths.

### 23.3. Container STDIO

Nếu Host dùng:

```text
docker run --rm -i orders-mcp-stdio:1.8.0
```

thì rollback là pin lại image digest/tag cũ **trong launcher của Host**, không phải cập nhật Kubernetes Service. Giữ `-i`, tránh `-t` pseudo-TTY làm nhiễu framing; kiểm tra STDIO pipes và process cleanup.

### 23.4. Không kill mọi process Java

Chỉ terminate **child process thuộc đúng Host/connection owner** và cân nhắc các requests khác có thể đang dùng chung. Không chạy lệnh kiểu “kill all java” trên máy người dùng; có thể dừng phần mềm không liên quan.

## 24. Diễn tập rollback: phải đo cả thời gian và tính toàn vẹn

Một rollback drill ở staging có thể gồm:

```mermaid
sequenceDiagram
    participant O as Release operator
    participant H as MCP Client/Host
    participant N as Server v1.8 Canary
    participant B as Backend
    participant S as Server v1.7 Stable
    O->>N: Deploy candidate
    H->>N: initialize + tools/call
    N->>B: Read data / controlled test job
    B-->>N: Response
    O->>N: Inject contract/latency fault
    O->>O: Abort rollout; record in-flight IDs
    O->>S: Switch to reviewed stable artifact
    H->>S: Reinitialize/reconnect as required
    H->>S: tools/list + tools/call smoke
    S->>B: Query job/status by operation ID
    B-->>S: Authoritative outcome
    S-->>H: Reconciled status
    O->>O: Verify SLO + no duplicate writes
```

### 24.1. Bài diễn tập nên đo

- **Detection time:** Từ khi lỗi xuất hiện tới khi gate/monitor phát hiện.
- **Decision time:** Từ khi biết lỗi tới khi quyết định rollback/mitigation.
- **Traffic recovery:** Khi Client có thể initialize/gọi tool trở lại.
- **Session disruption:** Số sessions/reconnects và lỗi phát sinh do chuyển phiên bản.
- **Data integrity:** Số duplicate writes, unknown outcomes, jobs mất trạng thái.
- **Resource cleanup:** Child processes, HTTP streams, DB cursors, permits, queues.
- **Security regression:** Có quyền truy cập nào bị mở rộng trong khi phục hồi không.
- **Communication:** Các Client owners có được thông báo và biết tác động không.

Nếu service đã khỏe nhưng còn hoàn tiền UNKNOWN chưa được đối soát, incident **chưa thể coi toàn bộ hoàn tất**.

### 24.2. Kịch bản giả lập cụ thể

**Giả định:**

```text
Baseline Server v1.7:
  orders_get_status(orderId)

Candidate Server v1.8:
  đổi thành orders_get_status(orderNumber)

Host A v2.3:
  vẫn gọi orderId
```

**Diễn biến dự kiến:**

1. Contract test của Host A v2.3 fail trước production.
2. Gate từ chối phát hành v1.8.
3. Nhóm thêm alias/compatibility handling cho `orderId` hoặc lập migration có kiểm soát.
4. Chạy lại Client old + Server new.
5. Chạy cả Client new + Server old nếu cần rollback sau khi nâng Host.
6. Khi tất cả đều pass, canary mới được thực hiện.

**Bài học:** Đây là lỗi có thể và nên chặn trước rollout. Không cần đợi production incident để kiểm chứng một thay đổi JSON Schema.

## 25. Ma trận kiểm thử tương thích và rollback

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Client cũ initialize Server mới. | Negotiated version/capabilities tương thích. |
| T02 | Client mới initialize Server cũ trong rollback window. | PASS hoặc có rollback Client theo kế hoạch. |
| T03 | Không có protocol version chung. | Fail rõ, không dispatch tool. |
| T04 | Server mất `tools` capability Client đang dùng. | Contract gate từ chối. |
| T05 | `tools/list` đổi tên tool. | Consumer-driven test phát hiện. |
| T06 | Input thêm required field. | Client cũ fail; release bị chặn nếu chưa migration. |
| T07 | Input thêm optional field. | Client cũ vẫn thực thi, có default semantics đúng. |
| T08 | Input đổi kiểu/enum/pattern. | Validator và fixtures phát hiện bất tương thích. |
| T09 | Output `structuredContent` bỏ field cũ. | Strict consumer test fail. |
| T10 | Output thêm field mới. | Test typed consumer/unknown property handling. |
| T11 | Tool description thay đổi. | Model selection/approval safety test theo use case. |
| T12 | Tool từ đọc sang ghi. | Chặn/duyệt lại policy; không coi compatible. |
| T13 | `CallToolResult.isError` thay đổi semantics. | Error classification/retry test phát hiện. |
| T14 | Resource URI đổi scheme. | Client dùng URI cũ fail hoặc alias hoạt động. |
| T15 | Prompt thêm required argument. | Client cũ bị kiểm tra tương thích. |
| T16 | Server không hỗ trợ capability tùy chọn. | Client không dùng capability đó vẫn hoạt động. |
| T17 | STDIO JAR chạy trên JDK cũ được hỗ trợ. | Spawn và handshake thành công hoặc chặn release. |
| T18 | STDIO Server in log lên stdout. | Protocol contract FAIL. |
| T19 | STDERR ghi nhiều nhưng Client chưa đọc. | Test bắt deadlock; sửa drain riêng. |
| T20 | STDIO child exit giữa tool call. | Lỗi transport, cleanup; không giả success. |
| T21 | Client dùng STDIO nhưng Server mới chỉ có HTTP. | Migration/compatibility fail rõ. |
| T22 | Legacy SSE Client gọi Streamable HTTP mới. | Không coi tương thích mặc định. |
| T23 | HTTP ingress rewrite path sai. | Handshake qua ingress fail và bị phát hiện. |
| T24 | HTTP proxy buffer event stream. | Streaming latency/timeout test fail. |
| T25 | HTTP TLS/truststore sai. | Client không kết nối; gate chặn release. |
| T26 | HTTP token thiếu/sai issuer/audience. | Server từ chối. |
| T27 | OAuth scope thay đổi ngoài chính sách. | Phân quyền regression test fail. |
| T28 | Token hợp lệ nhưng target khác tenant. | Server từ chối, không lộ dữ liệu. |
| T29 | Tool ghi thiếu user confirmation. | Host/Server gate chặn. |
| T30 | Stateful session chuyển giữa replicas. | Sticky/shared/stateless strategy được kiểm chứng. |
| T31 | Canary mỗi request làm mất session. | Routing test phát hiện, đổi strategy. |
| T32 | Rollback làm mất session mới. | Client reconnect/reinitialize theo policy. |
| T33 | DB migration đổi cột cũ phá Server cũ. | Rollback readiness FAIL trước phát hành. |
| T34 | Backfill chưa hoàn tất nhưng switch sang code mới. | Migration gate chặn. |
| T35 | Server mới ghi enum/data format cũ không đọc được. | Mixed-version test fail. |
| T36 | Tool ghi commit rồi mất response. | Outcome UNKNOWN, idempotency/reconciliation. |
| T37 | Client retry với JSON-RPC ID mới. | Không nhân đôi business operation. |
| T38 | Server mới tạo background job, rollback sang worker cũ. | Job compatibility/status test pass hoặc rollback bị chặn. |
| T39 | Canary vượt latency/error SLO. | Abort theo policy và điều tra nguồn. |
| T40 | Canary làm mở quyền unauthorized tool. | Dừng ngay, không chờ minimum sample. |
| T41 | Stable và canary cùng bị lỗi backend chung. | Phân biệt regression và shared incident. |
| T42 | Rollback image nhưng GitOps reconcile về bản lỗi. | Source-of-truth và actual state được đồng bộ. |
| T43 | Image tag bị thay đổi sau staging test. | Digest/provenance gate phát hiện. |
| T44 | Config production bật tool admin ngoài dự kiến. | `tools/list` + authorization gate fail. |
| T45 | Release thay secret sang version không tương thích. | Credential/config test fail; rollback không khôi phục secret yếu. |
| T46 | Host đa tenant dùng shared STDIO process. | Không lẫn auth/context/data, kiểm thử isolation. |
| T47 | Async export vẫn RUNNING khi Pod bị terminate. | Job status/recovery và graceful drain. |
| T48 | Rollback binary nhưng còn side effects bản mới. | Reconciliation, không tuyên bố rollback nghiệp vụ. |
| T49 | Tracing sampling thấp khiến thiếu span. | Dùng metrics/operation ledger, không suy “tool không chạy”. |
| T50 | Sau rollback health endpoint trả 200 nhưng MCP tool lỗi. | Smoke MCP test fail; incident chưa đóng. |
| T51 | Client không tự refresh `tools/list` sau rollout. | Host catalog/connection strategy được kiểm thử. |
| T52 | Cancel notification gửi tới RPC ID của connection khác. | Registry/identity test chặn. |
| T53 | Liveness probe phụ thuộc backend chập chờn. | Tránh restart storm; readiness/liveness policy rõ. |
| T54 | Load test chỉ đo warm path, bản mới cold start chậm. | Startup metric/test riêng. |
| T55 | Rollback trong khi dữ liệu đang được dual-write. | Transaction consistency và compatibility được kiểm chứng. |
| T56 | CI chỉ kiểm thử newest Client + newest Server. | Matrix gate báo thiếu consumer coverage. |

## 26. Bài thực hành: phát hành Orders MCP v1.8 có đường lui an toàn

**Bối cảnh giả định:** Spring AI `ChatClient` sử dụng `ToolCallbackProvider` để gọi Orders MCP Server. Host A và Host B đang dùng Server v1.7. Server v1.8 thêm trường mới trong output, tối ưu backend query và thay cấu hình Streamable HTTP session. Công cụ:

```text
orders_get_status(orderId: string)         # đọc
orders_prepare_cancellation(orderId)       # chỉ đọc/preflight
orders_cancel_order(orderId, reason)        # ghi, cần approval
orders_get_operation_status(operationId)   # đọc status/đối soát
```

### 26.1. Yêu cầu bài tập

**Bước 1 — Inventory:** Liệt kê Clients đang hỗ trợ: Host A/Host B versions, transport, authentication, tool names, output parser, environments và đường nâng cấp.

**Bước 2 — Khóa artifacts:** Tạo release manifest với Server v1.7 stable digest, v1.8 RC digest, Spring AI/MCP SDK/JDK versions và config revisions.

**Bước 3 — Baseline:** Chạy initialize, tools/list và tools/call với v1.7 theo cả Host A và Host B. Lưu fixtures/status/error behavior.

**Bước 4 — Contract diff:** So sánh tool input/output schema, descriptions, `isError`, structured content, optional fields và authorization requirements của v1.8.

**Bước 5 — Consumer-driven test:** Chạy input cũ `orderId=OD-104` với v1.8. Nếu v1.8 yêu cầu field khác, phải phát hiện và sửa/thiết kế migration.

**Bước 6 — Protocol:** Dùng MCP SDK Client thật của Host A/B để kiểm tra `initialize` và capabilities; không hardcode kết luận từ chuỗi phiên bản.

**Bước 7 — Security:** Test token thiếu/sai audience/scope, khác tenant và `orders_cancel_order` chưa có approval; không cho phép tool ghi chạy.

**Bước 8 — STDIO (nếu Client đó dùng):** Spawn JAR mới với đúng command/args/env/JDK, kiểm tra stdout JSON-RPC sạch và cleanup sau timeout.

**Bước 9 — HTTP:** Deploy staging qua ingress, xác minh TLS, headers, session routing, proxy streaming và kết quả MCP; không chỉ health status.

**Bước 10 — Multi-version:** Test Client old + Server new và Client new + Server old; ghi rõ tổ hợp nào cần hỗ trợ cho rollback window.

**Bước 11 — Backend data migration:** Nếu v1.8 thay status schema, dùng expand–migrate–contract, kiểm tra v1.7 vẫn đọc/ghi được dữ liệu sau expand/backfill.

**Bước 12 — Side effects:** Giả lập `orders_cancel_order` đã commit rồi response mất. Xác minh không retry mù; dùng `operationId` để đối soát.

**Bước 13 — Failure injection:** Cho Server HTTP 503, tool error, Client timeout, Pod restart/session drop, proxy buffering và broken STDIO pipe.

**Bước 14 — Rollback drill:** Chuyển traffic/JAR về v1.7 tại staging trong lúc có session và job đang chạy; khôi phục bằng đúng stable digest.

**Bước 15 — SLO gate:** Dựa vào error rate, p95, auth regressions, duplicate writes và trạng thái job để đưa ra quyết định PASS/FAIL theo ngưỡng đã thỏa thuận.

**Bước 16 — Canary:** Nếu mọi gate pass, triển khai canary theo cohort/session và theo dõi. Mỗi nấc tăng traffic phải có điều kiện dừng.

**Bước 17 — Hậu kiểm:** Sau rollback giả lập hoặc rollout hoàn tất, chạy lại MCP contract + security smoke tests và giải quyết các operations UNKNOWN.

**Bước 18 — Báo cáo phát hành:** Tạo một bằng chứng bao gồm artifacts tested, ma trận, các gaps, regression metrics, kết quả drill, người phê duyệt và thời điểm rollback được phép.

### 26.2. Ví dụ báo cáo release gate (minh họa)

```text
Release: orders-mcp v1.8.0-rc.2
Base:    v1.7.4

Protocol negotiation:       PASS (for supported Client matrix)
Tools contract:             PASS
Resources/Prompts:          NOT_APPLICABLE (Clients do not use them)
STDIO smoke:               PASS (for STDIO artifact)
HTTP staging:              PASS
Auth/tenant isolation:     PASS
Stateful session strategy: PASS
Backend schema rollback:   PASS
Idempotency/reconciliation:PASS
Canary SLO:                NOT_RUN (pre-production gate only)
Rollback drill:            PASS

Decision: READY_FOR_CANARY
```

**Đây là mẫu cấu trúc báo cáo**, không phải kết quả test thực của một sản phẩm. Chỉ điền `PASS` khi có artifact, logs/trace và test evidence tương ứng. Nếu không chạy rollback drill thật, không được báo `PASS`.

### 26.3. Tiêu chí chấm bài

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Ma trận consumers** | Ghi rõ Client old/new × Server old/new × transport. |
| **Protocol** | Thương lượng `initialize`/capabilities bằng SDK thật. |
| **Contract** | Có fixtures kiểm tra tool schema/semantics và output. |
| **Security** | Kiểm thử auth, scope, tenant và approval không bị nới. |
| **Transport** | STDIO sạch stdout/process lifecycle; HTTP proxy/session test. |
| **Data** | Server cũ hoạt động với dữ liệu sau migration trong rollback window. |
| **Side effects** | Có idempotency/operation ledger, đối soát UNKNOWN. |
| **Canary** | Có ngưỡng SLO, sample size, session-aware traffic. |
| **Rollback** | Từng bước có owner, điều kiện và hậu kiểm rõ. |
| **Reproducibility** | Pin immutable artifact/config, không dựa `latest`. |
| **Observability** | Logs/metrics/traces được lọc nhạy cảm và phân loại errors. |
| **Release decision** | PASS/FAIL/NOT_APPLICABLE dựa trên bằng chứng. |

## 27. Câu hỏi tự kiểm tra

**1. “Build thành công” có chứng minh Host cũ dùng Server mới được không?**

Không. Build chỉ xác minh một số điều kiện compile/test. Cần Client–Server compatibility matrix, MCP handshake, tool contracts, transport, auth và runtime integration tests.

**2. Vì sao phải kiểm thử cả Client mới + Server cũ?**

Nếu phát hành Client mới rồi Server mới gặp lỗi, rollback Server có thể đưa Client mới giao tiếp với Server cũ. Nếu tổ hợp đó không hỗ trợ, cần rollback Client hoặc kế hoạch routing khác.

**3. Có thể đánh giá tương thích chỉ bằng `serverInfo.version` không?**

Không. Đó là metadata ứng dụng. Cần test protocol version/capability negotiation và behavior thực tế.

**4. Thêm một tham số `required` trong JSON Schema có thể phá gì?**

Client cũ không biết phải gửi trường mới; `tools/call` sẽ bị từ chối. Nên thêm optional/default trước hoặc có migration contract rõ.

**5. Thêm một output field luôn tương thích ngược?**

Không chắc. Client strict parser/DTO/schema có thể từ chối unknown fields; phải test các consumers thực.

**6. Một tool đổi từ “kiểm tra có thể hủy” thành “hủy ngay” nhưng giữ tên có an toàn không?**

Không. Đó là thay đổi semantic/side-effect nghiêm trọng, cần review authorization/approval và breaking change plan.

**7. Legacy SSE có thể đổi endpoint sang Streamable HTTP mà không test?**

Không. Hai transport không tương đương vô điều kiện; Client/Server phải hỗ trợ cùng giao thức/endpoint/lifecycle.

**8. Nếu readiness trả HTTP 200, có thể bỏ MCP smoke test sau rollback không?**

Không. Health không chứng minh `initialize`, `tools/list`, `tools/call` và auth đều đúng.

**9. Vì sao đổi replica trong rolling update có thể làm MCP session lỗi?**

Server stateful có thể giữ session trong RAM của replica A; replica B không biết state đó. Cần sticky/shared state/stateless behavior hoặc reconnect đã kiểm thử.

**10. Có thể xem HTTP 200 là tool success dù `isError=true` không?**

Không. Transport có thể thành công nhưng tool trả lỗi nghiệp vụ; cần phân biệt HTTP, JSON-RPC và `CallToolResult`.

**11. Rollback image có hoàn tác email/hoàn tiền/đơn đã ghi không?**

Không. Binary rollback không đảo ngược side effects; cần business operation ledger, idempotency và đối soát.

**12. `mcpRpcRequestId` có thay `idempotencyKey` không?**

Không. JSON-RPC ID dùng ghép request–response trong connection, không đại diện một giao dịch nghiệp vụ bền vững qua retry/reconnect.

**13. Nếu Server mới đã rename DB column và Server cũ không đọc được, còn rollback binary an toàn không?**

Không. Cần schema compatibility, expand–migrate–contract hoặc data recovery plan đã diễn tập trước.

**14. Vì sao không dùng restore backup database như thao tác rollback mặc định?**

Vì nó có thể xóa giao dịch hợp lệ sau backup, làm mất dữ liệu hoặc không tương thích service khác. Data recovery cần quyết định riêng và bằng chứng.

**15. Nếu lỗi canary là bypass authorization, có nên chờ đủ 200 requests mới rollback không?**

Không. Lỗi an toàn nghiêm trọng có thể kích hoạt abort ngay theo chính sách, không phụ thuộc sample size thống kê.

**16. Tại sao canary theo request có thể nguy hiểm với stateful HTTP Server?**

Một session có thể bị chuyển qua hai replicas/versions với state không chung. Route theo session hoặc chiến lược compatibility cần được thử.

**17. Với STDIO, rollback có nghĩa ghi đè JAR đang được Host sử dụng không?**

Không nên. Pin versioned artifact, ngừng spawn bản lỗi, drain/đóng child process đúng owner và spawn bản cũ đã kiểm tra.

**18. Nếu test chỉ chạy Client mới nhất với Server mới nhất, lỗ hổng gì còn lại?**

Không chứng minh Clients cũ có thể tiếp tục hoạt động, hoặc Client mới có thể dùng Server cũ sau rollback. Cần ma trận consumer version có chủ đích.

**19. Khi Model trả lời đúng, có chắc MCP tool compatible không?**

Không. Model có thể trả lời mà không gọi tool hoặc dựa vào dữ liệu có sẵn. Cần quan sát lời gọi MCP thật và contract assertions deterministic.

**20. Một release mới có lỗi auth nghiêm trọng nhưng rollback về bản cũ có CVE lớn; nên làm gì?**

Không tự rollback mù. Cô lập tool/traffic, đánh giá threat model, triển khai mitigation hoặc roll-forward hotfix có kiểm chứng theo quyết định incident/security owner.

**21. Test đầu ra chỉ đọc có đủ chứng minh rollback an toàn cho tool ghi không?**

Không. Phải test idempotency, job lifecycle, trạng thái UNKNOWN, migration data và side effects qua rollback.

**22. Sau khi traffic đã về stable, khi nào có thể đóng incident?**

Khi MCP contract/authorization tests đạt, SLO ổn định, sessions/resources được xử lý, và các operations có side effect còn UNKNOWN đã được đối soát theo chính sách — không chỉ khi Pod đã ready.

## 28. Checklist thực hành cho một lần phát hành

Sử dụng checklist này như một **danh sách công việc**, không phải chứng nhận release:

- [ ] Đã pin source revision, dependency versions, artifact digest và config.
- [ ] Đã liệt kê các Client versions, Host owners và transport cần hỗ trợ.
- [ ] Đã chạy `initialize`/protocol capability negotiation trên tổ hợp quan trọng.
- [ ] Đã so sánh `tools/list`, JSON Schema, descriptions và semantics.
- [ ] Đã test `resources`/`prompts` nếu consumer sử dụng.
- [ ] Đã test `CallToolResult`, `isError`, JSON-RPC errors và typed outputs.
- [ ] Đã kiểm chứng STDIO process/stdout/stderr/cleanup trên runtime đích.
- [ ] Đã kiểm chứng HTTP ingress/TLS/auth/streaming/session strategy.
- [ ] Đã test security negative cases và tenant/object-level authorization.
- [ ] Đã test retry/cancellation/timeout và idempotency của tool ghi.
- [ ] Đã test migration tương thích với Server cũ trong rollback window.
- [ ] Đã lưu artifact/config rollback và có quyền truy cập thực tế.
- [ ] Đã diễn tập drain/reconnect cho HTTP hoặc stop/spawn cho STDIO.
- [ ] Đã xác định canary cohorts, SLO, sample size và abort triggers.
- [ ] Đã ghi các bước rollback theo đúng công cụ deployment thực tế.
- [ ] Đã chuẩn bị log/trace/metrics không lộ secret/PII.
- [ ] Đã phân công release/incident/security/data owners.
- [ ] Đã hoàn tất báo cáo PASS/FAIL/NOT_APPLICABLE dựa trên bằng chứng.
- [ ] Đã xác định cách xử lý jobs/operations UNKNOWN và hậu kiểm.

---

**Ghi nhớ:** Kiểm thử tương thích Spring AI MCP không chỉ là chạy `mvn test` hoặc xác nhận Server mới trả HTTP 200. Cần **ma trận Clients cũ/mới × Servers cũ/mới × transport**, thử **`initialize` → capabilities → `tools/list`/`resources`/`prompts` → `tools/call` → lỗi/cancellation**, xác minh **schema và ý nghĩa nghiệp vụ**, authentication/authorization, STDIO pipes, HTTP proxy/streaming/session và dữ liệu backend. Trước khi canary, phải có **rollback plan đã diễn tập**, artifact bất biến, schema tương thích, cơ chế drain/reconnect, ngưỡng SLO và chủ sở hữu quyết định. **Rollback code không rollback giao dịch:** những tool ghi đã commit, jobs đang xử lý và kết quả UNKNOWN luôn cần idempotency, trạng thái nguồn và đối soát riêng. Một bản phát hành chỉ thực sự sẵn sàng khi **cả tiến lên và đường lui** đều có bằng chứng kiểm thử.

