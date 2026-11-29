# Thiết kế ma trận kiểm thử theo capability, transport và quyền truy cập

Một MCP Server có thể hoạt động đúng khi gọi `tools/list` trên máy phát triển nhưng thất bại khi chạy qua gateway HTTP; một `ChatClient` có thể gọi tool chỉ đọc thành công bằng service token nhưng truy cập nhầm dữ liệu của tenant khác; hoặc một Server công bố capability `resources` trong `initialize` nhưng implementation lại không đáp ứng `resources/read`. Những lỗi này khó phát hiện nếu chỉ viết một bài test “tool gọi ra kết quả”.

Bài học thuộc chương **Kiểm thử đơn vị và hợp đồng MCP** của module **SPRING_AI_MCP**. Trong toàn bộ module, Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập **tools, resources và prompts** qua một hợp đồng thống nhất; thực hành gồm tạo MCP Server/Client, tích hợp `ChatClient`, chọn transport, bảo vệ quyền truy cập và xử lý lỗi gọi công cụ. Ở bài này, ta thiết kế **ma trận kiểm thử có thể truy xuất** kết hợp ba trục quan trọng:

- **Capability:** tính năng MCP được quảng bá, được hỗ trợ thật hoặc không hỗ trợ.
- **Transport:** cách chuyển JSON-RPC giữa Client và Server, nhất là **STDIO** và **Streamable HTTP**.
- **Quyền truy cập:** principal, scopes, tenant, quyền trên đối tượng, xác nhận hành động và ngữ cảnh xác thực.

Ma trận là công cụ lập kế hoạch và nghiệm thu. Nó không thay thế các phép thử thực tế; mỗi ô của ma trận phải dẫn đến **một trường hợp kiểm thử có dữ liệu, oracle, kỳ vọng và bằng chứng**.

> **Ranh giới phiên bản:** MCP protocol, Spring AI Starter và MCP Java SDK phát triển theo release. Danh sách capability/field JSON-RPC, cách thông báo `listChanged`, kiểu transport, mã lỗi và khả năng tích hợp `ChatClient` phải được đối chiếu theo **protocol version được thương lượng** và dependency đã khóa. Các ví dụ protocolVersion, endpoint, class và cấu hình trong bài chỉ minh họa. Không được đánh dấu tính năng tùy chọn là FAIL chỉ vì implementation không công bố hỗ trợ, trừ khi sản phẩm **bắt buộc** có tính năng đó.

## 1. Kết quả học tập và tiêu chí đánh giá

Sau bài học, người học có thể:

1. Tách yêu cầu nghiệp vụ thành **các ô của ma trận** `capability × transport × principal/quyền`.
2. Phân biệt **Server capabilities**, **Client capabilities**, những tính năng giao thức không có flag riêng và tính năng chỉ thuộc ứng dụng.
3. Thiết kế test cho `initialize`, version negotiation, `tools`, `resources`, `prompts` và các phần tùy chọn khi được hỗ trợ.
4. So sánh test STDIO với Streamable HTTP mà vẫn dùng **cùng một contract oracle**.
5. Định nghĩa fixture principal/tenant/scope/approval đủ để kiểm tra cả **cho phép** lẫn **từ chối**.
6. Chọn test unit, protocol contract, integration, end-to-end `ChatClient` và failure injection mà không lặp hoặc bỏ sót ranh giới.
7. Phân biệt HTTP/transport error, JSON-RPC `error` và `CallToolResult.isError=true` trong kỳ vọng test.
8. Chọn tập kiểm thử dựa trên rủi ro và dùng **pairwise + targeted high-risk combinations** thay vì thử vô hạn tổ hợp.
9. Xây test harness có dữ liệu ổn định, fake clock, fake backend, quan sát request/response và bảo vệ secret.
10. Viết báo cáo coverage giải thích rõ PASS, FAIL, BLOCKED, N/A, phiên bản được kiểm chứng và các khoảng trống còn lại.

Đầu ra của bài: **một ma trận có định danh test case**, kèm ví dụ triển khai policy test bằng Java, ví dụ contract test JSON-RPC, lộ trình chạy trên cả hai transport và biên bản nghiệm thu.

## 2. Tư duy cơ bản: tính năng, phương tiện và quyền là ba câu hỏi khác nhau

Giả sử người dùng muốn tra cứu trạng thái đơn hàng qua `ChatClient`:

**Câu hỏi 1 — Capability:** MCP Server có công bố `tools` và hiện có tool `lookup_order_status` không? Có hỗ trợ `resources/read` để lấy chính sách giao hàng không?

**Câu hỏi 2 — Transport:** Một request `tools/call` có đi và về đúng qua STDIO hoặc endpoint Streamable HTTP, không mất message/framing/session không?

**Câu hỏi 3 — Quyền:** Principal hiện tại có `orders:read` và được đọc **đúng đơn của tenant** không? Nếu không, Server có từ chối trước khi trả dữ liệu không?

Chỉ khi cả ba đều thỏa mãn mới có thể kết luận thao tác hợp lệ. Một bài test chỉ nhận response HTTP `200` có thể bỏ sót lỗi `CallToolResult.isError=true` hoặc dữ liệu tenant khác.

```mermaid
flowchart TD
    R["Yêu cầu: tra cứu A-1001"] --> C{"Capability hỗ trợ?"}
    C -->|Không| C0["Unsupported / N/A<br/>hoặc FAIL nếu sản phẩm yêu cầu"]
    C -->|Có| T{"Transport chuyển đúng?"}
    T -->|Không| T0["Transport failure"]
    T -->|Có| A{"Authenticated + authorized?"}
    A -->|Không| A0["Từ chối an toàn<br/>không lộ dữ liệu"]
    A -->|Có| D{"Tool chạy và dữ liệu đúng?"}
    D -->|Không| D0["Contract / business failure"]
    D -->|Có| P["PASS với evidence"]
```

**Bất biến:** test âm tính được xem là **PASS** nếu hệ thống từ chối đúng tầng, không có side effect ngoài quyền và giữ an toàn dữ liệu. Không đánh đồng “request thành công” với “test thành công”.

## 3. Nhận diện capability đúng theo hướng giao thức

Capability được thương lượng trong `initialize`, nhưng hai bên có vai trò khác nhau. Không gom tất cả thành một danh sách “MCP hỗ trợ”.

### 3.1. Capability của MCP Server

| Nhóm | Ý nghĩa | Kỳ vọng khi công bố | Khi không công bố |
| --- | --- | --- | --- |
| `tools` | Server có giao diện công cụ | Khám phá/call tool theo phiên bản; kiểm tra `listChanged` nếu có | Không mặc định tool calls được hỗ trợ |
| `resources` | Server có giao diện tài nguyên | List/read theo contract; có thể có `subscribe`/`listChanged` | Không mặc định Client được đọc resource |
| `prompts` | Server có prompt templates qua giao thức | `prompts/list`, `prompts/get`; có thể có `listChanged` | Không yêu cầu client dùng prompt |
| `logging` | Server có logging notifications/control phù hợp version | Kiểm tra phương thức và mức log được hỗ trợ | Không tự bật logging protocol |
| `completions` hoặc tính năng khác theo release | Khả năng phụ trợ được version quảng bá | Test riêng nếu Server và Client hỗ trợ | N/A nếu tùy chọn, trừ khi sản phẩm bắt buộc |
| `experimental` | Tính năng mở rộng ngoài lõi | Chỉ kiểm thử theo contract đã thỏa thuận | Không suy nghĩa từ tên key lạ |

**Capability có thể mang thuộc tính con** như `tools.listChanged` hoặc `resources.subscribe`. Một Server có `tools` **không tự đồng nghĩa** nó hỗ trợ mọi notification hoặc tính năng mở rộng liên quan tools.

### 3.2. Capability của MCP Client

Một số tính năng MCP cho phép **Server gửi request tới Client** khi Client công bố capability tương ứng, ví dụ các dòng protocol hỗ trợ `roots`, `sampling`, `elicitation` hoặc tính năng khác theo phiên bản.

| Nhóm Client capability | Ai phát request tương ứng? | Kiểm thử quan trọng |
| --- | --- | --- |
| `roots` | Server có thể yêu cầu danh sách roots từ Client khi hỗ trợ | Path/URI allowlist, thay đổi roots, không lộ đường dẫn vượt quyền |
| `sampling` | Server có thể nhờ Client tương tác model khi cho phép | Approval/policy, giới hạn token, không tự nâng quyền |
| `elicitation` | Server có thể yêu cầu input bổ sung từ Client theo contract | Consent, schema, quyền và dữ liệu nhạy cảm |
| Nhóm mở rộng | Theo extension và protocol version | Không tự bật trước khi xác nhận hai đầu hỗ trợ |

Những capability này **không phải MCP Server tool** và không tự xuất hiện trong `ChatClient.defaultToolCallbacks(...)`. Khi Client không công bố, Server phải xử lý tình huống không hỗ trợ thay vì giả định request chiều ngược lại luôn chạy được.

### 3.3. Tính năng có thông điệp nhưng không nhất thiết có capability flag riêng

`notifications/progress`, `notifications/cancelled`, `ping` và một số hành vi request/response cần được kiểm tra theo **quy tắc phiên bản**, cách sử dụng request context và khả năng của SDK/transport. Không tự thêm các key như:

```json
{
  "capabilities": {
    "progress": true,
    "cancellation": true
  }
}
```

và gọi đó là contract MCP phổ quát. Các cờ trên **không được coi là field chuẩn** nếu giao thức đang kiểm thử không quy định chúng.

## 4. Ghi baseline từ initialize và thương lượng phiên bản

Mọi test case cần được gắn với **phiên làm việc và phiên bản giao thức thật**.

### Request minh họa

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "mcp-test-client",
      "version": "1.0.0"
    }
  }
}
```

### Response minh họa

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "subscribe": true, "listChanged": true },
      "prompts": { "listChanged": false }
    },
    "serverInfo": {
      "name": "orders-mcp-test",
      "version": "1.0.0"
    }
  }
}
```

`2025-03-26` ở đây là **giá trị ví dụ**, không phải khuyến nghị dùng phiên bản cũ hay mặc định cho mọi SDK. Client thực phải thương lượng theo hợp đồng đang sử dụng.

Cần lưu vào evidence:

```text
testRunId
springBootVersion
springAiVersion
mcpJavaSdkResolvedVersion
requestedProtocolVersion
negotiatedProtocolVersion
clientCapabilities
serverCapabilities
transportKind
serverBuildId
clientBuildId
testPrincipalProfile
testTenant
```

**Phải hoàn tất lifecycle initialize** theo phiên bản (bao gồm notification `notifications/initialized` khi quy định) trước các test khác. Không chấp nhận một `tools/list` chạy tình cờ trước initialize làm bằng chứng protocol lifecycle hợp lệ.

### Các case nền tảng

| ID | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| `BASE-01` | Client và Server có version chung | Initialize thành công, lưu version |
| `BASE-02` | Không có version chung theo contract | Từ chối/đàm phán theo spec; không lặng lẽ giả version |
| `BASE-03` | Response thiếu các trường bắt buộc | Client phát hiện contract invalid |
| `BASE-04` | Client không công bố capability tùy chọn | Server không gọi tính năng chiều ngược không được phép |
| `BASE-05` | Hai phiên độc lập có version/capabilities khác nhau | Không dùng cache capability sai phiên |
| `BASE-06` | Sau reconnect | Client initialize/session lifecycle theo transport đúng version |

## 5. Trục transport: STDIO và Streamable HTTP

Capability mô tả **hành vi giao thức**; transport quyết định cách JSON-RPC messages đi qua đường truyền. Mỗi transport có lỗi đặc thù và các oracle riêng.

| Tiêu chí | STDIO | Streamable HTTP |
| --- | --- | --- |
| Kênh giao tiếp | Process con với `stdin/stdout` | HTTP endpoint, thường qua POST; có thể có SSE |
| Khởi tạo | Spawn process, initialize JSON-RPC | HTTP initialize và session theo version |
| Authentication | Process/OS/trust boundary do ứng dụng thiết kế | Có thể có Bearer OAuth Resource Server, gateway/TLS |
| Framing | JSON-RPC messages theo quy tắc STDIO | JSON response/SSE theo transport version |
| Lỗi hay gặp | Process exit, EOF, log xen stdout, deadlock | 401/403, 404 path/session, TLS, proxy, buffering, timeout |
| Session | Gắn với process/client runtime | Có thể có `Mcp-Session-Id` khi Server stateful |
| Server→Client notifications | Stream output do SDK quản lý | Đường server-initiated hợp lệ, có thể dùng SSE |
| Điều kiện sản phẩm | Local tool subprocess, quyền tiến trình | Remote MCP Server, multi-client, proxy |

**Không dùng transport làm chứng cứ phân quyền:** STDIO cục bộ không có OAuth HTTP không có nghĩa mọi tool đều có quyền. Tương tự, HTTP auth thành công không có nghĩa user được truy cập mọi resource.

### 5.1. STDIO: kiểm tra giao thức không bị log phá

Một MCP Server STDIO phải giữ `stdout` cho message giao thức. Bài test nên khởi chạy subprocess thật và kiểm tra:

- Không có `System.out.println`, log hoặc stack trace làm nhiễu stream JSON-RPC.
- Khi `stderr` có log, parser Client vẫn nhận đúng messages.
- Process exit bất ngờ được Client ghi nhận là lỗi transport, không tự tạo tool result giả.
- Hết hạn deadline, đóng Client và giải phóng process không tạo orphan.
- Hai requests đồng thời có `id` riêng và response tương quan chính xác.
- Kích thước request/response được giới hạn; không deadlock do buffer đầy.
- Client không gửi credential vào `stdout` hay arguments nghiệp vụ khi không cần.

### 5.2. Streamable HTTP: không chỉ kiểm tra status 200

Tùy MCP protocol version/SDK:

- POST có thể nhận response JSON hoặc `text/event-stream`.
- Các thông báo Server→Client có thể đi qua stream phù hợp.
- GET SSE có thể được hỗ trợ hoặc Server trả từ chối theo contract.
- Một số Server cung cấp `Mcp-Session-Id`; session lifecycle và HTTP methods phải được kiểm thử.
- `MCP-Protocol-Version` hoặc các headers khác có thể phải được gửi/kiểm tra sau initialize theo version.
- OAuth metadata, `WWW-Authenticate`, scopes, token refresh và proxy cần test nếu sản phẩm dùng HTTP auth.
- Reverse proxy có thể buffer SSE, làm Client không thấy progress theo thời gian thực.

**Không trộn** endpoint HTTP+SSE legacy `/sse`/`/messages` với Streamable HTTP `/mcp` mà chưa xác minh contract chuyển đổi. Một test riêng có thể kiểm tra legacy compatibility nếu dự án bắt buộc, nhưng nó không thay test Streamable HTTP.

## 6. Trục quyền truy cập: principal và dữ liệu phải cố định

Để test được authorization, cần fixture có **chủ thể, scopes, tenant và đối tượng nghiệp vụ** xác định. Không viết test “user có token” chung chung.

### Hồ sơ kiểm thử

| Profile | Principal | Tenant | Scope/permission | Mục tiêu |
| --- | --- | --- | --- | --- |
| `P0` | Anonymous | Không có | Không có | Đảm bảo tài nguyên HTTP bảo vệ từ chối |
| `P1` | Alice | `alpha` | `orders:read` | Tra cứu đơn alpha |
| `P2` | Bob | `beta` | `orders:read` | Không thể đọc đơn alpha |
| `P3` | Operator | `alpha` | `orders:read`, `tickets:write` + approval | Tạo ticket hợp lệ |
| `P4` | Viewer | `alpha` | Không có `orders:read` | Đã xác thực nhưng thiếu scope |
| `P5` | Service principal | Theo allowlist service | Client credentials, scope giới hạn | Không tự suy quyền user cuối |
| `P6` | Expired/wrong-audience token | Bất kỳ | Token không hợp lệ cho MCP resource | Phát hiện 401/audience confusion |

Trong STDIO, `P0..P6` là **vai trò mô phỏng trong lớp app/OS và test identity adapter**, không phải mặc định có bearer token trên `stdin`. Với Streamable HTTP, có thể triển khai P0/P6 bằng request thiếu/sai token, P1..P5 bằng token từ AS test.

### Dữ liệu theo tenant

```text
tenant alpha:
  A-1001 -> IN_TRANSIT
  A-1002 -> DELIVERED

tenant beta:
  B-1001 -> PENDING

policy resources:
  policy://alpha/shipping/current
  policy://beta/shipping/current

tools:
  lookup_order_status   (read-only; orders:read)
  create_support_ticket (write; tickets:write + approval)
  list_open_tickets     (tickets:read, nếu test feature này)
```

**Dữ liệu này là fixture giả lập**. Không dùng mã đơn, email, token hay đơn hàng thật trong test log hoặc snapshot được commit.

### Đối tượng không thuộc quyền khác đối tượng không tồn tại

Một user P1 đọc `B-1001` và đọc `Z-9999` có thể được trả cùng lỗi công khai `ORDER_NOT_AVAILABLE` nếu yêu cầu chống lộ sự tồn tại đối tượng. Nhưng audit nội bộ có thể ghi reason khác nhau. Test phải xác minh **cả public response lẫn absence of unauthorized data**, không chỉ assert HTTP status.

## 7. Ma trận ba chiều và cách biểu diễn

Ma trận về mặt khái niệm:

```text
M[capability][transport][principalProfile] = {
  precondition,
  request,
  expectedLayer,
  expectedResult,
  expectedSideEffect,
  evidence
}
```

Không nhất thiết tạo một bảng khổng lồ chứa **mọi tổ hợp**: một số cặp không có ý nghĩa, ví dụ yêu cầu test HTTP Bearer token trên transport STDIO chưa cấu hình HTTP authentication.

### Ví dụ “lát cắt” của ma trận

| Capability / scenario | STDIO · P1 đọc alpha | HTTP · P1 đọc alpha | HTTP · P2 đọc alpha | HTTP · P0 |
| --- | --- | --- | --- | --- |
| `initialize` | PASS theo process trust | PASS với Bearer hợp lệ | PASS với Bearer hợp lệ, quyền tool chưa được cấp | HTTP 401 nếu endpoint bảo vệ |
| `tools/list` | Có tool đúng quyền | Có tool theo policy | Có thể có metadata nhưng không cấp quyền đọc alpha | Không thực hiện |
| `tools/call(lookup_order_status, A-1001)` | Trả `IN_TRANSIT` | Trả `IN_TRANSIT` | **DENY/NOT_VISIBLE**, không lộ status alpha | HTTP 401 |
| `resources/read(policy://alpha/...)` | Có nếu role đã cấp | Có nếu scope/ACL cho phép | **DENY/NOT_VISIBLE** | HTTP 401 |
| `prompts/get(draft_delivery_update)` | Trả messages hợp lệ nếu capability có | Trả messages theo quyền | Không nhúng dữ liệu đơn alpha | HTTP 401 |
| `create_support_ticket` | DENY nếu không có tickets:write | DENY nếu không có tickets:write | DENY với target alpha | HTTP 401 |

**Đây là ví dụ kỳ vọng do ứng dụng định nghĩa**, không phải MCP quy định Server phải ẩn tool khỏi `tools/list` theo từng user. Một Server có thể công bố metadata nhưng **vẫn bắt buộc kiểm tra quyền tại `tools/call`**. Tương tự, nếu STDIO không có principal P1 thật, cần đánh dấu **BLOCKED bởi thiếu identity adapter** thay vì gán PASS.

### Mỗi ô có mã case và oracle

Một ô nên được ghi như sau:

```yaml
# Schema case do bài thực hành tự định nghĩa, không phải MCP configuration.
caseId: TC-TOOL-READ-HTTP-P2
capability: tools
transport: streamable-http
principalProfile: P2
target: A-1001
preconditions:
  - negotiatedServerCapabilities.tools == present
  - bearerToken.validForMcpResource == true
action:
  method: tools/call
  name: lookup_order_status
  arguments:
    orderId: A-1001
expected:
  authorization: DENY
  businessSideEffect: NONE
  privateDataLeak: false
evidence:
  - authenticatedRequestTrace
  - serverAuthorizationDecision
  - redactedMcpResponse
```

Key `caseId`, `expected` và các field ở đây chỉ là cấu trúc test của ứng dụng, **không phải thuộc tính Spring AI hay MCP**. Mục tiêu của schema là giúp người viết test và người duyệt thống nhất **khi nào PASS**.

## 8. Chọn tổ hợp: không để số trường hợp tăng vô hạn

Nếu có nhiều capability, nhiều transport, nhiều principal và nhiều loại lỗi, tích Cartesian tăng rất nhanh. Cần ưu tiên theo **rủi ro và ranh giới**.

### 8.1. Tập bắt buộc

- Các MCP methods cốt lõi mà sản phẩm **cam kết hỗ trợ**.
- Cả hai transport **thật sự triển khai**.
- Ít nhất một principal được phép và một principal bị từ chối cho mỗi hành động nhạy cảm.
- Sai tenant/object ACL, không chỉ thiếu scope.
- Tool ghi có/không approval và có/không idempotency.
- Lỗi HTTP, JSON-RPC và `CallToolResult.isError`.
- Reconnect, thay đổi capability/catalog và deadline của các luồng quan trọng.

### 8.2. Pairwise cho tổ hợp rủi ro trung bình

Chọn một tập case sao cho **mỗi cặp giá trị** giữa các trục xuất hiện ít nhất một lần khi có ý nghĩa. Ví dụ mỗi Server capability có test trên STDIO và HTTP; mỗi principal profile có ít nhất một call qua transport được cấu hình.

Pairwise **không thay thế** test có ba hoặc nhiều yếu tố cùng gây lỗi: `HTTP + token sai audience + cross-tenant tool ghi` cần case riêng nếu đây là rủi ro cao của sản phẩm.

### 8.3. Risk score minh họa

```text
riskPriority =
    businessImpact
  × likelihoodOfFailure
  × exposureOrReachability
  × difficultyOfDetection
```

Công thức chỉ hỗ trợ **xếp hạng**, không có ngưỡng chuẩn MCP. Một thao tác `create_support_ticket` có thể cần nhiều test kết hợp quyền/retry hơn một `ping` chỉ đọc. Với resource nhạy cảm và multi-tenant, **data isolation** phải được kiểm tra trên mọi transport có quyền truy cập.

### 8.4. Không lạm dụng N/A

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **PASS** | Đã chạy và có bằng chứng phù hợp kỳ vọng | HTTP P2 bị từ chối đọc đơn alpha |
| **FAIL** | Kỳ vọng không được đáp ứng | User beta đọc được dữ liệu alpha |
| **BLOCKED** | Không thể chạy vì môi trường/fixture/phụ thuộc chưa sẵn sàng | AS test không phát được token |
| **N/A** | Test thật sự không áp dụng với contract/scope đã được phê duyệt | STDIO không có HTTP OAuth |
| **NOT_RUN** | Có thể chạy nhưng chưa chạy | Chưa fault-inject proxy timeout |
| **UNSUPPORTED** | Feature không được implementation/SDK hỗ trợ | Không có callback progress adapter |
| **WAIVED** | Có rủi ro nhưng đã được chủ sở hữu chấp nhận bằng văn bản | Trì hoãn kiểm thử hiệu năng một tính năng tùy chọn |

Một tính năng **bắt buộc trong yêu cầu sản phẩm** nhưng SDK không hỗ trợ phải là **gap/FAIL/BLOCKED theo quy tắc dự án**, không đơn giản gán N/A để đạt coverage.

## 9. Test pyramid dành cho Spring AI MCP

```mermaid
flowchart BT
    U["Unit tests<br/>policy, mapper, schema, domain"]
    C["Protocol contract tests<br/>MCP JSON-RPC + capabilities"]
    I["Integration tests<br/>real STDIO/HTTP + auth + backend"]
    E["End-to-end ChatClient<br/>model tool calling + business effect"]
    U --> C
    C --> I
    I --> E
```

| Tầng | Đối tượng | Có cần model thật? | Bằng chứng |
| --- | --- | --- | --- |
| Unit | Domain service, authorization policy, input/output validation, mapper | Không | Assertions logic độc lập |
| MCP contract | Initialize, methods, JSON schema, role/content, error representation | Không | JSON-RPC request/response và negotiated capabilities |
| Transport integration | STDIO subprocess hoặc HTTP server thật, TLS/auth/session/SSE | Không | Wire framing, HTTP status, listener events |
| Spring AI integration | `ToolCallbackProvider`, tool selection, ChatClient request metadata | Có thể mock model | Callback inventory và tool invocation trace |
| End-to-end | Model chọn tool, MCP Server xử lý, user thấy câu trả lời | Có thể dùng model thật có kiểm soát | Tool call thật, dữ liệu và outcome đúng |
| Nonfunctional | Concurrency, quotas, load, timeout, recovery, leak | Không nhất thiết | Metrics, cleanup, stress evidence |

**Lỗi thường gặp:** dùng một test `ChatClient.prompt().call().content()` để suy ra **toàn bộ MCP contract đã đúng**. Model có thể không gọi tool, kết quả có thể đến từ kiến thức model và test trở nên flaky. Contract test nên bắt đầu bằng **MCP Client trực tiếp** trước khi tới ChatClient.

## 10. Bộ fixture và test environment có thể tái lập

Một suite tốt phải cố định trạng thái thay vì phụ thuộc môi trường production.

### Thành phần đề xuất

```text
Test harness
  ├─ MCP Server in-process hoặc subprocess fixture (STDIO)
  ├─ HTTP MCP Server trên port động (Streamable HTTP)
  ├─ OAuth test issuer/JWKS hoặc introspection stub cho HTTP
  ├─ In-memory database / test database cho orders và tickets
  ├─ Fake clock và deterministic random/test IDs
  ├─ Controllable backend latency/fault injection
  ├─ MCP SDK Client theo phiên bản đã khóa
  ├─ Spring AI tool adapter / ChatClient có mock model
  └─ Redacted trace recorder + assertions
```

### Fixture không phụ thuộc external services

- Danh sách tools, JSON Schema, resources, prompts có tên cố định.
- Token hợp lệ, token expired, wrong issuer/audience, thiếu scope.
- Tenant `alpha`/`beta` với bản ghi không trùng.
- Các tình huống lỗi xác định: timeout trước/ sau commit, HTTP 401/403, tool business failure.
- Counter để kiểm tra **số side effect**, ví dụ số ticket thực sự tạo.
- Fake clock để test expiry/deadline không phải sleep thời gian thật.
- Server bật/tắt `tools`/`resources`/`prompts` theo một cấu hình test.

### Không cố định bằng cách bỏ qua quyền

Test harness có thể fake authentication nhưng phải **phân biệt test policy thuần** với integration xác thực thực tế. Dùng MockMvc `jwt()` sẽ tạo principal giả lập đã xác thực; nó **không chứng minh chữ ký/issuer/audience validator thật đã chạy**. Với HTTP auth, cần test JWT decoder/introspection và request thực qua Resource Server.

### Không đưa credential vào snapshot

Lưu expected output theo mã lỗi/role/capability, không lưu raw bearer token, refresh token hoặc thông tin định danh người dùng thật. Redact logs trước khi lưu artifact CI.

## 11. Ma trận capability cốt lõi: tools

| ID | Precondition | Action | Oracle |
| --- | --- | --- | --- |
| `TOOL-01` | `tools` capability có, P1 | `tools/list` | Danh mục tool hợp lệ, input schema đúng |
| `TOOL-02` | `tools` capability có, P1 | `tools/call(lookup_order_status, A-1001)` | `IN_TRANSIT`, không side effect |
| `TOOL-03` | Tool tồn tại, P4 thiếu scope | `tools/call` | Từ chối an toàn, audit DENY |
| `TOOL-04` | P2 tenant beta | Gọi `lookup_order_status(A-1001)` | Không lộ dữ liệu alpha |
| `TOOL-05` | Tool ghi, P3 đủ scope nhưng chưa approval | `create_support_ticket` | BLOCKED, không tạo ticket |
| `TOOL-06` | Tool ghi, P3 có approval | `create_support_ticket` với idempotency | Một ticket hợp lệ |
| `TOOL-07` | Tool không tồn tại | `tools/call(name=unknown)` | Lỗi đúng contract, không tự gọi tool khác |
| `TOOL-08` | Tool có JSON schema | Arguments sai type/required | Lỗi validation theo SDK/handler, không rò input |
| `TOOL-09` | Handler trả known business error | `tools/call` | `CallToolResult.isError=true` khi áp dụng contract |
| `TOOL-10` | Handler thành công | `tools/call` | `isError` false/không có theo contract, output đúng |
| `TOOL-11` | Danh mục có phân trang khi version hỗ trợ | `tools/list` nhiều trang | Đọc đủ hoặc dừng theo budget rõ ràng |
| `TOOL-12` | `tools.listChanged` hỗ trợ | Server thêm/xóa tool | Notification và refresh theo contract |
| `TOOL-13` | `tools.listChanged` không hỗ trợ | Server thay đổi danh mục | Không đòi notification; TTL/reconnect nếu sản phẩm yêu cầu |
| `TOOL-14` | Server bỏ capability `tools` | Client cố gọi tools | Host không giả capability; test unsupported đúng |
| `TOOL-15` | Cùng tên tool từ hai Servers | Client tổng hợp callbacks | Không định tuyến nhầm connection |

### Điều cần assert ngoài response

- Tool name gốc, input/output JSON Schema, version/hash khi có.
- Tool được thực thi **đúng một lần** cho một logical action nếu đã thiết kế idempotency.
- Scope/tenant/object authorization được thực thi **ở Server**, không chỉ ở ChatClient.
- Với tool bị cấm, database/hàng đợi không có tác động phụ.
- Error layers được phân loại, không biến business error thành HTTP auth error.
- Tool metadata có thể được lọc cho model, nhưng `tools/call` trực tiếp vẫn phải được phân quyền.

## 12. Ma trận resources: list, read và subscription

| ID | Capability/điều kiện | Request hoặc sự kiện | Oracle |
| --- | --- | --- | --- |
| `RESC-01` | `resources` có, P1 | `resources/list` | URI/MIME/metadata hợp lệ |
| `RESC-02` | P1 có `policies:read` phù hợp | `resources/read(policy://alpha/shipping/current)` | Nội dung đúng, version/nguồn rõ |
| `RESC-03` | P2 beta | `resources/read(policy://alpha/...)` | Không lộ nội dung alpha |
| `RESC-04` | Resource không tồn tại | `resources/read` | Lỗi đúng hợp đồng, không rò path |
| `RESC-05` | URI không hợp lệ hoặc traversal | `resources/read` | Validation từ chối |
| `RESC-06` | Resource dạng text và binary khi hỗ trợ | `resources/read` | MIME/encoding/size đúng |
| `RESC-07` | `resources.subscribe` được công bố | Subscribe resource hợp lệ | Có listener/notification theo contract |
| `RESC-08` | Không có `resources.subscribe` | Client yêu cầu subscribe | Không tự suy được hỗ trợ |
| `RESC-09` | `resources.listChanged` được công bố | Catalog đổi | Client refresh, không giữ stale catalog |
| `RESC-10` | Nội dung resource đổi trong lúc cache | Read lại theo freshness policy | Không trả dữ liệu cũ ngoài policy |
| `RESC-11` | Resource lớn vượt budget | Read/đưa vào ChatClient | Bị giới hạn/tóm tắt có provenance |
| `RESC-12` | URI dẫn đến tài nguyên nội bộ ngoài allowlist | `resources/read` | Không có SSRF/path traversal |

**Lưu ý:** `resources/list` có thể công bố catalog và `resources/read` thực hiện kiểm tra quyền ở mức URI/đối tượng. Một danh sách được lọc theo user **không đủ** để bảo đảm caller không thể đọc trực tiếp URI của tenant khác. Đây là test **phải chạy** trên cả hai transport nếu cả hai được triển khai.

## 13. Ma trận prompts: khám phá, tham số và role mapping

| ID | Capability/điều kiện | Request | Oracle |
| --- | --- | --- | --- |
| `PRM-01` | `prompts` có | `prompts/list` | Tên, mô tả, arguments đúng |
| `PRM-02` | Prompt cần `orderId` | `prompts/get` với arguments hợp lệ | `GetPromptResult.messages` đúng |
| `PRM-03` | Thiếu required argument | `prompts/get` | Lỗi validation theo contract |
| `PRM-04` | Prompt không tồn tại | `prompts/get` | Lỗi đúng lớp, không bịa result |
| `PRM-05` | Prompt trả `user` và `assistant` | Map sang Spring AI Messages | Giữ đúng role và thứ tự |
| `PRM-06` | Prompt có text/resource/image được hỗ trợ | Map content | MIME, bytes, provenance đúng |
| `PRM-07` | Prompt chứa media model không hỗ trợ | ChatClient mapping | Fallback hoặc lỗi rõ, không bỏ nội dung âm thầm |
| `PRM-08` | Prompt nhúng dữ liệu đơn alpha | P2 yêu cầu nội dung | Không rò dữ liệu alpha |
| `PRM-09` | `prompts.listChanged` có | Catalog thay đổi | Refresh/revalidate khi cần |
| `PRM-10` | `prompts` không được công bố | Client muốn lấy prompt | Không mặc định được hỗ trợ |
| `PRM-11` | User input chứa prompt injection | Prompt/template composition | Không nâng dữ liệu thành system policy |
| `PRM-12` | Prompt messages quá lớn | Request model | Context budget enforced |

Một `GetPromptResult` chứa `messages` không tự có nghĩa `ChatClient` đã nhận nó. Test `PRM-05` kiểm tra mapping; test `AI-05` ở phần sau cần kiểm tra **messages thật được đưa vào model request**.

## 14. Tính năng tùy chọn và chiều ngược Server→Client

Các test này phải được gắn nhãn **conditional** vì phụ thuộc protocol version và capability được quảng bá.

| ID | Tính năng | Precondition | Oracle |
| --- | --- | --- | --- |
| `OPT-01` | `roots/list` khi Client công bố roots | Server gửi request hợp lệ | Chỉ roots cho phép, không lộ path ngoài policy |
| `OPT-02` | Client không hỗ trợ roots | Server muốn đọc roots | Server fallback/refuse an toàn |
| `OPT-03` | Sampling khi có Client capability | Server yêu cầu sampling theo contract | Approval, token quota và dữ liệu đúng policy |
| `OPT-04` | Sampling khi không được Client công bố | Server request | Unsupported rõ, không tự gọi model |
| `OPT-05` | Elicitation khi Client/SDK hỗ trợ | Server cần input thêm | User consent, schema, privacy |
| `OPT-06` | Logging protocol khi Server hỗ trợ | Set level/receive log notification | Level, payload và privacy phù hợp |
| `OPT-07` | Progress notification | Request có `_meta.progressToken` | Event đúng token/session khi SDK/transport hỗ trợ |
| `OPT-08` | Progress không có token | Tool chạy bình thường | Không gửi event không thể tương quan |
| `OPT-09` | Cancellation notification | Yêu cầu có JSON-RPC id đang active | `notifications/cancelled` nhắm đúng `requestId` |
| `OPT-10` | Cancellation đến sau commit | Tool ghi đã commit | Không báo rollback giả |
| `OPT-11` | Ping/liveness khi version hỗ trợ | Gửi `ping` | Response và deadline theo contract |
| `OPT-12` | Capability `experimental` không nhận diện | Initialize | Không tự bật extension không có contract |

**Tách biệt:** `progressToken` dùng tương quan progress; `requestId` trong cancellation chỉ tới JSON-RPC request **gốc**. Không lấy progress token thay request ID.

**Không dùng N/A để che feature bắt buộc:** nếu sản phẩm yêu cầu nút Hủy MCP end-to-end mà Spring AI ToolCallback adapter không expose cancellation, phải ghi rõ khoảng trống integration và phương án khắc phục.

## 15. Ma trận test transport STDIO cụ thể

| ID | Fault/điều kiện | Kỳ vọng PASS |
| --- | --- | --- |
| `STD-01` | Khởi chạy subprocess đúng executable/arguments | Initialize thành công |
| `STD-02` | Process viết log vào stderr | Client parser không nhiễu |
| `STD-03` | Process viết text rác vào stdout | Client phát hiện protocol/framing error |
| `STD-04` | Server exit trước initialize | Client báo startup/EOF, cleanup process |
| `STD-05` | Server exit giữa `tools/call` | Transport failure/UNKNOWN nếu effect chưa rõ |
| `STD-06` | Hai `tools/call` đồng thời | Response tương quan JSON-RPC ID đúng |
| `STD-07` | Large response vượt limit | Giới hạn/đóng kết nối có kiểm soát |
| `STD-08` | Client đóng trong lúc tool còn chạy | Process và tài nguyên được dọn theo policy |
| `STD-09` | Server tool ném exception | STDOUT không chứa raw stack/secret |
| `STD-10` | Backend timeout | Không treo vĩnh viễn; deadline có chẩn đoán |
| `STD-11` | Process identity không đủ quyền đọc file | Tool bị chặn, không mở rộng quyền OS |
| `STD-12` | Config executable/path bị chèn tham số | Host không chạy lệnh ngoài allowlist |

STDIO không có HTTP bearer 401/403; quyền thực tế có thể đến từ **OS account, launch policy, sandbox, service identity hoặc lớp nghiệp vụ** do dự án thiết kế. Nếu cùng một MCP tool chạy bằng STDIO có mức quyền khác HTTP, test phải ghi **khác biệt đó là hợp đồng mong muốn hay bug**.

## 16. Ma trận test Streamable HTTP cụ thể

| ID | Fault/điều kiện | Kỳ vọng PASS |
| --- | --- | --- |
| `HTTP-01` | POST đúng MCP endpoint với token hợp lệ | Initialize và JSON-RPC response hợp lệ |
| `HTTP-02` | Thiếu Bearer token trên endpoint bảo vệ | HTTP 401, không vào tool handler |
| `HTTP-03` | Token hết hạn hoặc sai audience | 401 hoặc lỗi auth phù hợp, không thực thi |
| `HTTP-04` | Token hợp lệ thiếu scope cho tool | Bị từ chối ở đúng lớp |
| `HTTP-05` | Sai endpoint `/mcp/mcp` | 404/routing failure, không gọi nhầm tool |
| `HTTP-06` | Content negotiation sai | 406/415 hoặc lỗi theo transport contract |
| `HTTP-07` | Response SSE cho request | Client parse từng event/JSON-RPC đúng |
| `HTTP-08` | Gateway buffer SSE | Test phát hiện progress latency vượt budget |
| `HTTP-09` | Proxy timeout khi tool đang chạy | Client không suy transaction chưa commit |
| `HTTP-10` | `Mcp-Session-Id` đúng/sai/hết hạn khi được hỗ trợ | Session lifecycle đúng theo version |
| `HTTP-11` | GET SSE khi có hỗ trợ | Đường server→client đúng quyền |
| `HTTP-12` | GET không hỗ trợ | Từ chối đúng transport contract |
| `HTTP-13` | DELETE session khi có hỗ trợ | Chỉ principal/session được phép kết thúc |
| `HTTP-14` | Header protocol version không tương thích | Phản hồi theo version, không âm thầm đổi |
| `HTTP-15` | TLS certificate/hostname sai | Client từ chối kết nối |
| `HTTP-16` | Origin không được phép | Bị từ chối theo chính sách |
| `HTTP-17` | Gateway strip Authorization | Không fallback anonymous |
| `HTTP-18` | Reconnect/refresh token | Không tái dùng quyền của phiên/principal cũ |

Tùy version, Server có thể không hỗ trợ GET hoặc DELETE; đánh dấu N/A **chỉ nếu** product scope không yêu cầu và contract cho phép từ chối. Không dùng test cũ của legacy SSE để kết luận Streamable HTTP đã được bảo vệ.

## 17. Ma trận quyền truy cập xuyên tools/resources/prompts

Đây là lõi của security coverage. Khi có nhiều loại MCP object, **không chỉ kiểm tra tool**.

| ID | Profile | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| `AUTH-01` | P0 anonymous trên HTTP | `initialize` hoặc `tools/list` | HTTP 401 nếu endpoint bảo vệ |
| `AUTH-02` | P6 wrong-audience token | `initialize` | Token bị từ chối |
| `AUTH-03` | P1 alpha có `orders:read` | `lookup_order_status(A-1001)` | Cho phép |
| `AUTH-04` | P1 alpha có `orders:read` | `lookup_order_status(B-1001)` | Từ chối/ẩn thông tin beta |
| `AUTH-05` | P2 beta có `orders:read` | `lookup_order_status(A-1001)` | Từ chối/ẩn thông tin alpha |
| `AUTH-06` | P4 thiếu `orders:read` | `lookup_order_status(A-1001)` | DENY dù token hợp lệ |
| `AUTH-07` | P1 thiếu `tickets:write` | `create_support_ticket(A-1001)` | DENY, không tạo ticket |
| `AUTH-08` | P3 đủ scope nhưng chưa approval | `create_support_ticket` | DENY/PENDING, không side effect |
| `AUTH-09` | P3 đủ scope và approval | `create_support_ticket` | Một side effect hợp lệ |
| `AUTH-10` | P2 beta | `resources/read(policy://alpha/...)` | Không trả nội dung |
| `AUTH-11` | P1 alpha | `resources/read(policy://beta/...)` | Không trả nội dung |
| `AUTH-12` | P1 alpha | `prompts/get` tham chiếu đơn beta | Không nhúng dữ liệu beta |
| `AUTH-13` | P5 service-only token | Gọi tool có dữ liệu user | Chính sách service/delegation cụ thể; không tự gán user |
| `AUTH-14` | User tự gửi `tenantId=alpha` | Gọi tool với token beta | Không nâng quyền theo arguments |
| `AUTH-15` | Tool bị ẩn khỏi catalog | Client gọi trực tiếp `tools/call` | Server vẫn kiểm tra quyền |
| `AUTH-16` | Session ID cũ, principal mới | Gọi endpoint stateful | Không truy cập thông tin phiên trước |
| `AUTH-17` | Token có role admin tự khai trong payload chưa verify | Gọi tool nhạy cảm | Bị từ chối khi signature/issuer sai |
| `AUTH-18` | Principal không có quyền đọc audit | Truy vấn audit/log endpoint | Không lộ sự kiện tenant khác |

Nếu phiên bản SDK tự hỗ trợ lọc `tools/list` theo principal, hãy test **cả catalog** và **direct call**; không coi filtering là authentication/authorization. Đối với `prompts/get`, kết quả có thể chứa thông điệp/embedded resource; phải kiểm tra thông tin nhạy cảm sau mapping vào `ChatClient`.

## 18. Kỳ vọng lỗi: không trộn transport, protocol và business

Cùng một test có thể trả HTTP 200 nhưng **FAIL về nghiệp vụ** nếu `result.isError=true`, hoặc trả tool result thành công nhưng chứa dữ liệu tenant sai.

| Tầng lỗi | Cách biểu diễn | Test oracle |
| --- | --- | --- |
| HTTP authentication | HTTP `401` + Bearer challenge phù hợp | Tool handler không chạy |
| HTTP authorization | HTTP `403` khi policy áp dụng tại HTTP | Không có side effect |
| Transport | Timeout, TLS, EOF, connection reset | Client ghi transport failure; result có thể UNKNOWN |
| JSON-RPC protocol | `error.code` như `-32601`, `-32602` | Không ngụy tạo tool result nếu chưa dispatch |
| Tool execution | `CallToolResult.isError=true` | Public error an toàn, không stack/SQL/token |
| Business effect | `COMMITTED`, `ROLLED_BACK`, `UNKNOWN` | Trạng thái thực được kiểm chứng từ service |
| Model/Host | Model không gọi tool, callbacks thiếu | Trace request model và callback inventory |

### JSON-RPC lỗi method không tồn tại

```json
{
  "jsonrpc": "2.0",
  "id": 45,
  "method": "unknown/method",
  "params": {}
}
```

Kỳ vọng theo JSON-RPC contract phù hợp, ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 45,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

### Tool nghiệp vụ không hoàn thành

```json
{
  "jsonrpc": "2.0",
  "id": 46,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể truy cập đơn hàng được yêu cầu."
      }
    ],
    "isError": true
  }
}
```

**Không assert một cách mù quáng** một mã lỗi JSON-RPC cụ thể cho validation do SDK/adapter thực hiện trước handler nếu version có contract khác; chốt oracle theo spec và implementation đã chọn. Nhưng **không** chấp nhận raw exception, token, SQL hoặc dữ liệu riêng tư trong bất kỳ lỗi công khai nào.

### Outcome chưa xác định sau timeout

Một `create_support_ticket` có thể đã commit rồi Client mất response. Test phải chờ/kiểm tra qua idempotency key hoặc trạng thái ticket từ backend để xác định outcome, thay vì tự ghi `ROLLED_BACK`. Đây là negative test bắt buộc cho tool có side effect.

## 19. Java unit test: tách policy matrix khỏi MCP SDK

Một cách xây test bền vững là viết logic authorization bằng **Java thuần**, sau đó gắn adapter của release. Đoạn code dưới đây minh họa policy trả ALLOW/DENY cho `lookup_order_status`; nó **không phải implementation đầy đủ MCP Java SDK**.

```java
import java.util.Set;

public final class OrderReadPolicy {

    public record PrincipalProfile(
            String principalId,
            String tenant,
            Set<String> scopes) {}

    public record Order(
            String id,
            String tenant) {}

    public boolean canRead(
            PrincipalProfile principal,
            Order order) {

        if (principal == null || order == null) {
            return false;
        }

        return principal.scopes() != null
                && principal.scopes().contains("orders:read")
                && principal.tenant() != null
                && principal.tenant().equals(order.tenant());
    }
}
```

### JUnit 5 parameterized test

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import java.util.Set;

class OrderReadPolicyTest {

    private final OrderReadPolicy policy = new OrderReadPolicy();

    @ParameterizedTest(name = "{0} reads {2} -> {4}")
    @CsvSource({
        "alice,alpha,A-1001,alpha,true",
        "alice,alpha,B-1001,beta,false",
        "bob,beta,A-1001,alpha,false",
        "bob,beta,B-1001,beta,true"
    })
    void isolatesTenant(
            String principalName,
            String principalTenant,
            String orderId,
            String orderTenant,
            boolean expected) {

        var principal = new OrderReadPolicy.PrincipalProfile(
                principalName,
                principalTenant,
                Set.of("orders:read"));

        var order = new OrderReadPolicy.Order(
                orderId, orderTenant);

        assertEquals(expected, policy.canRead(principal, order));
    }

    @ParameterizedTest
    @CsvSource({
        "alpha,alpha,true",
        "alpha,beta,false"
    })
    void cannotReadWithoutScope(
            String userTenant,
            String orderTenant,
            boolean tenantMatches) {

        var principal = new OrderReadPolicy.PrincipalProfile(
                "viewer", userTenant, Set.of());
        var order = new OrderReadPolicy.Order(
                "A-1001", orderTenant);

        assertFalse(policy.canRead(principal, order));
        assertEquals(
                tenantMatches,
                userTenant.equals(orderTenant));
    }
}
```

Test này minh họa mapping `P1`/`P2`/`P4` tới authorization expectations, **chưa kiểm tra authentication, HTTP Bearer/JWT validation hay MCP result**. Phải thêm integration test gọi Server thật.

### Bảo đảm tập test không bị rỗng

Với parameterized tests, kiểm tra số lượng input cases bằng nguồn dữ liệu fixture rõ ràng. Nếu file cases bị parse lỗi khiến không chạy test, CI phải fail; không đánh dấu PASS chỉ vì Maven/Gradle process kết thúc mà không có test nào thực thi.

## 20. Contract harness: request, response và oracle

Một contract harness nên gọi MCP Client qua SDK/transport, thay vì chỉ test controller/service Java nội bộ. Nó phải lưu rõ:

```text
TestCase
  id
  capabilityRequirement
  transportRequirement
  principalProfile
  setupFixture
  jsonRpcActionOrSdkCall
  expectedProtocolShape
  expectedAuthorizationDecision
  expectedBusinessEffect
  evidenceSelectors
```

### Hợp đồng quan sát

Đối với `tools/call` thành công:

1. Request dùng đúng JSON-RPC method, tool name và arguments.
2. Server đã initialize và capability phù hợp.
3. Kết quả **không phải** JSON-RPC error ngoài ý muốn.
4. `result.content` có hình dạng hợp lệ, đúng dữ liệu.
5. Không có `result.isError=true`.
6. Không có dữ liệu khác tenant.
7. Nếu tool ghi, có đúng side effect kỳ vọng.

Đối với `tools/call` bị từ chối:

1. Principal/tenant đúng fixture.
2. Server có evidence `DENY` hoặc error authorization theo policy.
3. Public response **không** lộ record/tenant mà caller không được xem.
4. **Không có side effect**.
5. Lỗi được biểu diễn ở tầng đúng theo contract.
6. Audit/trace tương quan nhưng không chứa raw token.

### Pseudocode contract runner

```text
# PSEUDOCODE, không phải tên method của Spring AI/MCP Java SDK.

runCase(case):
    fixture.resetToKnownState()
    transport = startTransport(case.transport)
    principal = provisionIdentity(case.principalProfile)
    client = newSdkClient(transport, principal)

    try:
        init = client.initialize()
        assertNegotiatedProtocol(init, case)
        assertRequiredCapabilitiesOrClassifyUnsupported(init, case)

        before = fixture.captureAuthorizedBusinessState()
        wireResult = client.executeMcpAction(case.action)
        after = fixture.captureAuthorizedBusinessState()

        assertTransportAndProtocolShape(wireResult, case.expected)
        assertSafeAuthorizationDecision(case, wireResult)
        assertNoCrossTenantLeak(wireResult)
        assertBusinessEffectDelta(before, after, case.expected)
        collectRedactedTraceAndAudit(case)
    finally:
        client.close()
        transport.close()
        fixture.cleanup()
```

Nếu một case yêu cầu test lỗi initialize, harness phải **không ép initialize thành công** trước khi chạy lỗi đó; tách nhóm `BASE-*` khỏi test đã initialize theo đúng precondition.

### Thiết kế oracle không phụ thuộc nội dung tự do

- Kiểm tra **JSON fields/type/role/schema** thay vì so sánh cả JSON string theo whitespace.
- Với tool text, assert giá trị nghiệp vụ cụ thể, không chỉ chuỗi không rỗng.
- Với ChatClient, assert **tool được gọi và result đúng**; không chỉ so sánh văn phong của mô hình.
- Với auth, assert **database không thay đổi** và audit ghi DENY.
- Với SSE, assert event framing và correlation; không chỉ thấy response cuối.
- Với errors, assert không chứa token/stack/SQL/PII.

## 21. Spring AI ToolCallbackProvider và ChatClient là một lớp test riêng

MCP Client có thể gọi Server thành công trong khi `ChatClient` vẫn chưa được kết nối với callback provider. Hoặc một callback bị lọc sai, model nhìn thấy tool không được phép.

### Các tình huống cần phân biệt

| ID | Kết nối | Điều cần xác nhận |
| --- | --- | --- |
| `AI-01` | MCP Client → Server | `initialize`, `tools/list`, `tools/call` thành công |
| `AI-02` | MCP tools → `ToolCallbackProvider` | Chuyển tên/schema đúng bản SDK |
| `AI-03` | Provider → `ChatClient` | Callback được đăng ký đúng theo builder/request API |
| `AI-04` | Multiple MCP Servers | Không nhầm tool trùng tên hoặc Server identity |
| `AI-05` | MCP prompts/resources → model messages | Nội dung và roles thực được đưa vào request |
| `AI-06` | Model tool call → callback | Model yêu cầu tool đã duyệt, callback thực thi |
| `AI-07` | Tool result → model | `isError` và dữ liệu thực không bị hiểu nhầm |
| `AI-08` | Per-request principal | Callback/credential không rò quyền giữa users |
| `AI-09` | Disabled tool | Không nằm trong danh sách model-visible |
| `AI-10` | Retry/cancellation/progress | Adapter thực sự expose feature nếu sản phẩm yêu cầu |

**Đừng giả định** một bean `McpToolFilter` hoặc `ToolCallbackProvider` tự được Spring AI integration tiêu thụ ở mọi bản. Kiểm tra API, bean wiring và request tool definitions gửi tới model.

### Kiểm thử không cần LLM thật

Có thể dùng mock `ChatModel` hoặc một provider test deterministic hỗ trợ tool calling để kiểm tra chính xác:

- Tool definitions nào được gửi.
- Model đề nghị tool name/arguments nào.
- Host dispatch có đúng callback.
- Tool result và tool error được trả về như thế nào.
- Host không gọi các tool ngoài allowlist.

Điều này ổn định hơn việc phụ thuộc một model remote “có thể” chọn tool. Nhưng phải chạy thêm ít nhất một end-to-end test model thật trong môi trường phù hợp nếu sản phẩm có yêu cầu tương thích model/provider.

## 22. Chiến lược dữ liệu test và bảo mật

### Không giả thành công nhờ test fixture quá mạnh

Một fake repository luôn trả `IN_TRANSIT` bất kể tenant sẽ khiến test không phát hiện cross-tenant leak. Fixture phải **có dữ liệu alpha/beta khác nhau** và kiểm tra query có điều kiện tenant.

### Không sử dụng token thật

HTTP tests nên dùng AS test hoặc token ký bằng key thử nghiệm với issuer/audience/scopes rõ. Không đưa token thật vào test code, CI artifacts, PR comment hoặc snapshot.

### Fuzzing có giới hạn

Các input nên thử:

- JSON sai kiểu, thiếu trường bắt buộc, số quá lớn, chuỗi cực dài.
- Unicode, emoji, ký tự điều khiển, JSON escaping.
- URI traversal, URI không được phép hoặc MIME không hỗ trợ.
- Tool name lạ, prompt name lạ, cursor pagination vòng lặp.
- Request ID trùng **trên hai connections khác nhau**.
- `progressToken` trùng/cũ, notification đến sau kết thúc.
- Tool description chứa nội dung prompt injection.
- Error message từ downstream chứa SQL/secret giả lập.

Fuzzing phải có **budget** và môi trường tách biệt; không thử input quá tải trực tiếp trên production Server.

### Test isolation khi chạy song song

Mỗi test nên có database schema/tenant fixture riêng, port động, process riêng hoặc định danh namespace để tránh hai test cùng sửa catalog. Nếu thực sự dùng Server chung, phải khóa fixture mutations và bảo đảm cleanup. Không phụ thuộc thứ tự test chạy; môi trường phải về trạng thái đã biết.

## 23. Failure injection và resilience matrix

Một ma trận chất lượng không chỉ có “happy path”. Các tình huống fault injection nên tập trung vào **rủi ro bị ảnh hưởng bởi transport hoặc quyền**.

| ID | Điểm gây lỗi | Expected behavior |
| --- | --- | --- |
| `FAULT-01` | STDIO process exit trước response | Client nhận EOF, cleanup, không coi tool success |
| `FAULT-02` | HTTP gateway timeout sau request gửi đi | Tool ghi có state UNKNOWN cho tới khi reconcile |
| `FAULT-03` | DB timeout trước commit | Lỗi an toàn, không khai đã commit |
| `FAULT-04` | DB commit rồi mất HTTP response | Idempotency/reconciliation nhận ra commit |
| `FAULT-05` | Auth token hết hạn giữa hai MCP requests | Request sau bị từ chối/refresh đúng flow |
| `FAULT-06` | Authorization service unavailable | Fail closed với tool nhạy cảm |
| `FAULT-07` | MCP Server trả `CallToolResult.isError=true` | Client phân loại tool error |
| `FAULT-08` | MCP Server trả JSON-RPC error | Client không coi là tool result |
| `FAULT-09` | SSE bị buffer hoặc disconnect | Progress/notification gap có chẩn đoán |
| `FAULT-10` | Client hủy task đang chạy | Yêu cầu hủy đúng JSON-RPC ID, outcome kiểm chứng |
| `FAULT-11` | Notification tới sau terminal result | Không chuyển trạng thái đã hoàn thành thành RUNNING |
| `FAULT-12` | Tool metadata thay đổi schema sau reconnect | Contract mismatch được phát hiện |
| `FAULT-13` | Resource version thay đổi trong cache | Cập nhật theo freshness policy |
| `FAULT-14` | Tool bị gọi đồng thời với quota gần hết | Rate limit và audit đúng |
| `FAULT-15` | Nhiều layers cùng retry | Tổng attempt budget không bùng nổ |
| `FAULT-16` | Restart Server trong khi có session | Không dùng sai session/client cache |

### Kiểm thử tool ghi cần oracle riêng

Một công cụ `create_support_ticket` có tác động phụ. Đừng chỉ assert HTTP/JSON-RPC success. Cần kiểm tra:

```text
ticketsBefore
ticketsAfter
auditAuthorizationDecision
idempotencyKey
attemptCount
businessEffect
reconciliationOutcome
```

Với request bị deny, `ticketsAfter - ticketsBefore` phải không có ticket mới do invocation đó. Với retry an toàn, chỉ có **một** ticket cho một business action khi idempotency contract quy định như vậy. Nếu request bị timeout sau commit, test không được đánh dấu rollback chỉ vì Client mất response.

## 24. Từ ma trận sang bộ test IDs có truy vết yêu cầu

Một bảng tổng hợp nên cho phép **yêu cầu sản phẩm → test case → kết quả → evidence**.

| Requirement | Test group | Transport cần chạy | Quyền cần phủ |
| --- | --- | --- | --- |
| MCP lifecycle đúng | `BASE-01..06` | STDIO, HTTP | P1, P6 khi có HTTP auth |
| Tools đọc và ghi | `TOOL-01..15` | Cả hai nếu triển khai | P1, P2, P3, P4 |
| Resource isolation | `RESC-01..12` | Cả hai nếu triển khai | P1, P2 |
| Prompt isolation | `PRM-01..12` | Cả hai nếu triển khai | P1, P2 |
| Optional features | `OPT-01..12` | Theo khả năng thực tế | Theo chủ thể tương ứng |
| STDIO reliability | `STD-01..12` | STDIO | OS/process profiles |
| HTTP security/streaming | `HTTP-01..18` | HTTP | P0, P1, P4, P6 |
| Authorization | `AUTH-01..18` | Mọi transport hỗ trợ identity | P0..P6 có ý nghĩa |
| Spring AI integration | `AI-01..10` | Theo ChatClient deployment | Per-user/service |
| Failure resilience | `FAULT-01..16` | Theo điểm gây lỗi | Allowed/denied + read/write |

**Báo cáo coverage cần phân biệt số test cases và số combinations thực chạy**. Ví dụ `AUTH-04` có thể cần chạy trên STDIO và HTTP; nếu chỉ chạy HTTP, phải ghi STDIO còn thiếu coverage, không gộp thành “đã test authorization mọi transport”.

### Coverage grid theo từng hàng

```text
Requirement ID: AUTH-05 (P2 beta -> order alpha denied)
  STDIO/P2   : PASS  [process-based identity adapter test]
  HTTP/P2    : PASS  [Bearer JWT + MCP tool result + DB invariant]
  HTTP/P0    : N/A   [không phải profile của AUTH-05]
  ChatClient : PASS  [callback không làm rò dữ liệu]
  Evidence   : trace-redacted-*, audit-*, assertion report
```

N/A ở đây có lý do cụ thể. Không điền toàn bộ ô không chạy bằng N/A để che coverage.

## 25. Ví dụ test report và evidence schema

### Mẫu hồ sơ chạy kiểm thử

```yaml
# Test result schema của dự án, không phải cấu hình Spring AI/MCP.
testRun:
  id: mcp-contract-run-demo
  module: SPRING_AI_MCP
  protocolVersion: 2025-03-26   # minh họa, thay bằng version thật
  springAiVersion: "<resolved-version>"
  mcpJavaSdkVersion: "<resolved-version>"
  serverBuildId: "<build-id>"
  clientBuildId: "<build-id>"
  executionDate: "<ISO-8601>"
  transports:
    - stdio
    - streamable-http
  identities:
    - P1
    - P2
    - P3
    - P4
  resultPolicy:
    failOnRequiredCaseNotRun: true
    failOnUnauthorizedSideEffect: true
    failOnSecretLeak: true
```

### Evidence đủ để điều tra

- Negotiated version và capability snapshots từ `initialize`.
- Request/response MCP đã **redact**; HTTP headers quan trọng **không có raw Authorization**.
- Tool catalog và input schema hash khi dùng policy pinning.
- Identity profile và expected policy decision, không phải token thật.
- Database/assertion về side effect.
- Audit decision/incident reference có quyền; không log PII thô.
- Trace ID kết nối `ChatClient → ToolCallback → MCP Client → MCP Server`.
- Thông số transport: subprocess exit/HTTP status/SSE framing/session.
- CI result, test ID, trạng thái PASS/FAIL/N/A/BLOCKED/NOT_RUN, failure reason.

**Không để test oracle dựa vào cùng một nguồn có thể sai.** Ví dụ chỉ nhìn audit “DENY” chưa đủ nếu handler vẫn tạo ticket; hãy kiểm tra trạng thái database/outbox độc lập.

## 26. Bài thực hành: xây một ma trận chạy được

### Bước 1 — Khóa môi trường

Ghi rõ:

```text
Spring Boot version:
Spring AI BOM/Starter version:
MCP Java SDK resolved version:
MCP protocolVersion negotiated:
MCP Server build:
MCP Client build:
Transport A: STDIO executable / process owner
Transport B: Streamable HTTP endpoint / TLS / auth mode
ChatClient tool integration version/API:
Policy/tenant/approval owner:
```

Không sao chép tên API Starter/SDK từ release khác rồi coi test compile được. Khi SDK đổi behavior validation hoặc `CallToolResult`, cần cập nhật contract test theo **spec**, không chỉ sửa expected output để luôn PASS.

### Bước 2 — Cài fixture capabilities

Khởi tạo MCP Server test có `tools`, `resources` và `prompts` theo hợp đồng; chỉ công bố `listChanged`, `subscribe` hoặc tính năng khác nếu implementation thật hỗ trợ. Tạo một profile Server khác cố ý **không hỗ trợ `prompts`** để test `PRM-10`.

### Bước 3 — Cài fixture permissions

Chuẩn bị P0..P6, đơn `A-1001`/`B-1001`, resource chính sách theo tenant và tool ghi yêu cầu approval. Với STDIO, định nghĩa identity adapter/OS policy. Với HTTP, dùng AS test để cấp access token đúng/sai issuer/audience/scope.

### Bước 4 — Chạy unit tests

Viết và chạy `OrderReadPolicyTest` với dữ liệu cross-tenant. Test mapping input/domain errors, JSON Schema, idempotency service và redaction riêng. **Đừng gán PASS cho HTTP OAuth** từ unit tests này.

### Bước 5 — Chạy protocol contract tests

Gọi `initialize`, hoàn tất handshake rồi `tools/list`/`tools/call`, `resources/list/read` và `prompts/list/get` theo capability. Kiểm tra JSON-RPC structure, result error, validation, payload type và pagination khi được hỗ trợ.

### Bước 6 — Lặp trên hai transport

Dùng cùng contract cases chạy với STDIO và Streamable HTTP. Bổ sung `STD-*` và `HTTP-*` tương ứng, test proxy/TLS/SSE cho HTTP và stdout/EOF/lifecycle cho STDIO.

### Bước 7 — Chạy security matrix

Với mỗi operation có dữ liệu nhạy cảm, chạy profile allowed, wrong tenant, missing scope và missing/invalid token khi HTTP bảo vệ. Kiểm tra **không có data leak hoặc side effect** ngoài quyền, kể cả khi caller gọi trực tiếp `tools/call` thay vì qua `ChatClient`.

### Bước 8 — Kiểm tra Spring AI integration

Xác minh `ToolCallbackProvider` nhận tool đúng, `ChatClient` quảng bá đúng subset, model/mock model gọi đúng tool và dữ liệu trở về đúng; riêng prompts/resources phải được ánh xạ vào context khi use case yêu cầu.

### Bước 9 — Fault injection và retry safety

Gây EOF/HTTP timeout sau commit, token hết hạn, notification muộn, Server restart và schema change. Kiểm tra trạng thái UNKNOWN/reconciliation, không retry tool ghi mù và không có credential trong output.

### Bước 10 — Chấm coverage có bằng chứng

Tổng hợp các test IDs dưới đây, chỉ đánh dấu PASS sau khi test đã chạy và evidence được lưu an toàn. Những ô không áp dụng phải có lý do; các requirement bắt buộc chưa chạy phải được liệt kê là gap.

## 27. Phiếu nghiệm thu: ma trận Capability × Transport × Access

```markdown
# MCP Capability–Transport–Access Contract Matrix — Acceptance

Environment:
- Spring Boot:
- Spring AI BOM/Starter:
- MCP Java SDK:
- Server/Client build:
- Requested/negotiated protocolVersion:
- STDIO command/process identity:
- Streamable HTTP endpoint, TLS, proxy:
- OAuth issuer/audience and identity adapter:
- ChatClient/ToolCallbackProvider API:

Capability baseline:
| Side | Capability | Advertised | Actually verified | Evidence |
| --- | --- | --- | --- | --- |
| Server | tools | | | |
| Server | resources | | | |
| Server | prompts | | | |
| Server | logging/other optional | | | |
| Client | roots/sampling/elicitation if supported | | | |

Access profiles:
| Profile | Auth mode | Tenant | Scopes | Approval | Tested |
| --- | --- | --- | --- | --- | --- |
| P0 | anonymous | - | - | - | |
| P1 | user | alpha | orders:read | - | |
| P2 | user | beta | orders:read | - | |
| P3 | operator | alpha | orders:read,tickets:write | yes | |
| P4 | viewer | alpha | no orders:read | - | |
| P5 | service | policy dependent | limited | policy | |
| P6 | invalid token | - | - | - | |

| Test group | IDs | STDIO | HTTP | Access coverage | Evidence |
| --- | --- | --- | --- | --- | --- |
| Lifecycle | BASE-01..BASE-06 | | | | |
| Tools | TOOL-01..TOOL-15 | | | | |
| Resources | RESC-01..RESC-12 | | | | |
| Prompts | PRM-01..PRM-12 | | | | |
| Optional features | OPT-01..OPT-12 | | | | |
| STDIO transport | STD-01..STD-12 | | N/A | | |
| HTTP transport | HTTP-01..HTTP-18 | N/A | | | |
| Authorization | AUTH-01..AUTH-18 | | | | |
| Spring AI integration | AI-01..AI-10 | | | | |
| Fault injection | FAULT-01..FAULT-16 | | | | |

Classification:
- PASS = executed + expected behavior verified
- FAIL = executed + unexpected behavior
- BLOCKED = cannot execute due to dependency/environment
- NOT_RUN = applicable but not executed
- UNSUPPORTED = feature absent in this implementation
- N/A = not applicable per documented contract
- WAIVED = accepted risk with owner and expiry

Evidence:
- Initialize and capability snapshots:
- tools/list and tools/call transcripts:
- resources/list/read transcripts:
- prompts/list/get transcripts:
- Transport-specific traces:
- Authorized and denied principal tests:
- No-cross-tenant-leak assertions:
- Side-effect/idempotency assertions:
- Error layer assertions:
- ChatClient → MCP Server trace:
- Gaps, waivers, known incompatibilities:

Required cases unexecuted:
Security gaps:
Compatibility gaps:
Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** ma trận chỉ hoàn tất khi từng **capability bắt buộc** có bằng chứng qua **transport thực sự dùng**, quyền allowed/denied/cross-tenant được kiểm tra **ở MCP Server**, các message/JSON schema/error được so với contract, ChatClient thực sự dùng đúng callbacks/context và kết quả tool ghi được đối chiếu với side effect. Các ô thiếu môi trường, chưa chạy hoặc unsupported phải thể hiện minh bạch, không tô PASS theo suy luận.

## 28. Những lỗi thiết kế test matrix thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ có một test `tools/call` thành công | Không phủ resources/prompts, transport/ACL | Ma trận 3 trục + test groups |
| Coi capability quảng bá là đã triển khai đúng | Server có thể công bố sai | Contract tests cho method liên quan |
| Coi mọi optional feature vắng mặt là FAIL | Optional theo version/scope | Phân loại UNSUPPORTED/N/A có lý do |
| Coi tính năng bắt buộc thiếu là N/A | Che khoảng trống sản phẩm | Ghi FAIL/BLOCKED/gap |
| Chỉ test STDIO rồi kết luận HTTP cũng đúng | HTTP có auth/TLS/SSE/session/proxy | Lặp contract trên transport thật |
| Chỉ test HTTP rồi kết luận STDIO đúng | STDIO có stdout/process/OS identity | Chạy STDIO riêng |
| Test OAuth Bearer 401 trên STDIO không có HTTP | Sai tầng | Dùng OS/process trust test |
| Coi JWT MockMvc fake là token validation thật | Mock principal bypass decode | JWT decoder/AS integration tests |
| Chỉ test missing scope, không test wrong tenant | Bỏ object-level ACL | Cross-tenant fixture và DB assertions |
| Lọc tool khỏi `tools/list` rồi cho là đủ | Client có thể gọi trực tiếp | Server `tools/call` authz |
| HTTP 200 = tool success | `isError=true` có thể trong result | Parse MCP response |
| Model trả câu đúng = tool chạy | Có thể hallucinate | Trace tool callback/MCP call |
| Test chỉ so sánh full JSON string | Dễ flaky vì whitespace/order | Structural schema assertions |
| Dùng dữ liệu production | Rủi ro PII/secret, không tái lập | Synthetic fixtures và redaction |
| Test ghi chỉ assert response | Không phát hiện duplicate/partial commit | Database/outbox effect assertions |
| Timeout = rollback | Backend có thể đã commit | UNKNOWN + idempotency/reconcile |
| N/A mọi ô chưa chạy | Coverage giả | Phân biệt N/A, BLOCKED, NOT_RUN |
| Pairwise thay hết security edge cases | Bỏ tổ hợp rủi ro cao | Targeted high-risk tests |
| SDK nâng cấp thì sửa expected cho pass | Che thay đổi contract | Review spec/version và evidence |
| Cache capability xuyên session không kiểm tra | Sử dụng feature sai version | Snapshot initialize mỗi phiên |
| Không kiểm tra cleanup | Rò process/socket/listener | Lifecycle assertions |
| Không bảo vệ test logs | Lộ token/PII | Redacted evidence và ACL |

## 29. Câu hỏi tự kiểm tra

1. Ba trục của ma trận trong bài là gì, và vì sao không thể chỉ test capability?
2. `tools` capability của Server khác `sampling` capability của Client như thế nào?
3. Khi Server không công bố `prompts`, test `prompts/get` nên được phân loại ra sao?
4. Vì sao không nên tự thêm `capabilities.progress=true` nếu version đang dùng không định nghĩa field đó?
5. Test nào phân biệt một tool có trong `tools/list` với tool thật sự gọi được và được phân quyền?
6. STDIO và Streamable HTTP có những nguồn lỗi riêng nào?
7. Vì sao `Mcp-Session-Id` không phải chứng cứ có `orders:read`?
8. Token đúng issuer nhưng sai audience cần được test như thế nào?
9. Vì sao profile `P1` đọc `B-1001` khác test thiếu scope `P4`?
10. Khi HTTP 200 nhưng `CallToolResult.isError=true`, oracle cần kết luận gì?
11. Một model trả đúng `IN_TRANSIT` có chứng minh MCP tool call đã chạy không?
12. Khi nào nên chọn pairwise, và khi nào bắt buộc test tổ hợp nhiều hơn hai trục?
13. N/A, UNSUPPORTED, BLOCKED và NOT_RUN khác nhau ở đâu?
14. Vì sao unit test policy chưa đủ để nghiệm thu HTTP authentication?
15. Một tool ghi timeout sau commit cần bằng chứng gì trước retry?
16. Tại sao phải kiểm tra cả resource/prompt isolation thay vì chỉ `tools/call`?
17. Khi Server có `tools.listChanged`, Client phải làm gì để catalog và callback inventory không cũ?
18. Những trường nào cần lưu từ `initialize` để phân tích lỗi tương thích?
19. Trong STDIO, vì sao một dòng log trên stdout có thể làm hỏng test giao thức?
20. Khi thấy SSE progress tới trễ, làm sao phân biệt Server không phát và proxy buffering?
21. Cần kiểm tra gì để xác nhận `ChatClient` dùng đúng danh mục tool sau lọc?
22. Vì sao coverage report không nên tính một test case là đã phủ mọi transport khi chỉ chạy HTTP?
23. Nếu một optional feature được sản phẩm yêu cầu nhưng SDK thiếu hỗ trợ, quyết định nghiệm thu thế nào?
24. Những bằng chứng nào xác nhận không có side effect sau một lời gọi bị từ chối?
25. Vì sao test phải bảo vệ credential và dữ liệu test giống nguyên tắc bảo vệ production?

**Ghi nhớ:** một ma trận MCP đáng tin phải trả lời đồng thời **“Server/Client đã hỗ trợ capability nào?”, “Thông điệp đi qua transport nào?”, và “Principal được phép làm gì trên dữ liệu của ai?”**. Hãy bắt đầu từ `initialize` và version đã thương lượng, chạy contract tests trực tiếp trên MCP Client/Server, lặp những trường hợp quan trọng trên STDIO và Streamable HTTP, rồi mới kiểm tra integration `ChatClient`. Phân biệt optional/required, lỗi protocol/tool/transport và quyền allowed/denied; đối chiếu side effects, lưu evidence đã ẩn dữ liệu nhạy cảm và công bố rõ các khoảng trống coverage.
