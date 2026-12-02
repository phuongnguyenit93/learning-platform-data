# Kiểm thử dữ liệu sai, mất kết nối, hết hạn token và thao tác lặp

> **Chương:** Thực hành tổng hợp trợ lý nghiệp vụ dùng MCP  
> **Module:** SPRING_AI_MCP  
> **Mục đích:** Hoàn thiện một trợ lý nghiệp vụ dùng Spring AI `ChatClient` và Model Context Protocol (MCP), sau đó chủ động tiêm bốn nhóm lỗi khó: **dữ liệu sai, mất kết nối, hết hạn token và thao tác lặp**. Bài tập không chỉ kiểm tra lời nói của model: phải chứng minh từ MCP Client, MCP Server đến database và dịch vụ ngoài rằng dữ liệu không bị dùng sai, quyền không bị vượt và một hành động ghi không bị thực hiện nhiều lần ngoài ý muốn.

## Kết quả học tập

Khi hoàn thành capstone này, người học có thể:

1. Thiết kế một nghiệp vụ thật với tool chỉ đọc và tool ghi, có `inputSchema`, output contract và giới hạn quyền rõ.
2. Phân biệt input JSON không hợp lệ, lỗi JSON Schema, business validation, authorization và lỗi thực thi tool.
3. Tiêm dữ liệu sai kiểu, thiếu trường, `null`, giá trị vượt ngưỡng, mã đối tượng không tồn tại, nội dung độc hại và dữ liệu khác tenant.
4. Cắt kết nối trước/sau khi gửi request và **sau khi backend commit nhưng trước khi client nhận response**.
5. Kiểm timeout, cancellation, retry policy, backoff và cách trả lời khi kết quả nghiệp vụ chưa rõ.
6. Mô phỏng access token hết hạn hoặc bị thu hồi, xử lý HTTP `401` và `403` đúng nghĩa.
7. Xác minh refresh token hợp lệ không cho phép mất thông tin caller, nâng scope trái phép hay dùng lại credentials của người khác.
8. Thiết kế idempotency key ổn định theo workflow, với unique constraint/fingerprint và kiểm tra trạng thái.
9. Dùng JUnit 5, fake MCP Server/transport, recorder, database test và fake `ChatModel` để tạo kiểm thử tái hiện được.
10. Chạy ma trận acceptance tests, lập báo cáo lỗi, quan sát hệ thống và chốt tiêu chí hoàn thành/không hoàn thành.

---

## 1. Bối cảnh: trợ lý xử lý yêu cầu trả hàng

Ứng dụng nhận câu hỏi của nhân viên chăm sóc khách hàng:

> “Kiểm tra đơn DH-108 của khách và tạo yêu cầu trả hàng vì sản phẩm bị lỗi.”

Trợ lý Spring AI sử dụng:

- **Tool đọc** `get_order_status(orderId)` để tra trạng thái/owner của đơn.
- **Resource** `kb://policies/returns` để lấy quy định trả hàng, chỉ dùng làm dữ liệu.
- **Tool đọc** `check_return_eligibility(orderId)` để kiểm điều kiện trả.
- **Tool ghi** `create_return_request(orderId, reason)` để tạo phiếu trả hàng **chỉ sau khi có xác nhận hợp lệ theo chính sách**.
- **Prompt** `explain_return_result` để diễn giải cho khách mà không đưa dữ liệu nhạy cảm vượt quyền.

Các tool, resource và prompt được MCP Server công bố theo hợp đồng. `ChatClient` có thể dùng `ToolCallbackProvider` để model quyết định gọi công cụ, nhưng **domain service** mới là nơi quyết định quyền truy cập, giới hạn nghiệp vụ và side effect.

### 1.1. Sơ đồ thành phần

~~~mermaid
flowchart LR
    U["Nhân viên CSKH"] --> W["Spring Boot API"]
    W --> C["Spring AI ChatClient"]
    C --> M["ChatModel / provider"]
    M --> C
    C --> T["MCP ToolCallbackProvider"]
    T --> MC["MCP Client"]
    MC --> P["STDIO hoặc HTTP"]
    P --> MS["MCP Server"]
    MS --> AU["Xác thực + ACL"]
    AU --> S["Order & Return Service"]
    S --> DB["Database + Idempotency"]
    S --> O["Outbox / hệ thống ngoài"]
    MS --> R["Resource: returns policy"]
~~~

Điểm tiêm lỗi nên đặt **rõ ranh giới**:

~~~text
F1: Model tạo arguments sai               -> trước MCP Client
F2: JSON-RPC payload sai                   -> MCP Client/transport boundary
F3: Token hết hạn hoặc thiếu scope         -> HTTP auth boundary
F4: Network cut/timeout                     -> transport
F5: Backend commit rồi mất response        -> server/transport response boundary
F6: Replay cùng operation ID               -> domain/idempotency boundary
F7: Hai người dùng đồng thời               -> security/context boundary
~~~

**Mục tiêu nghiệm thu:** một lỗi bất kỳ không được âm thầm biến thành thông tin khách hàng sai, tác vụ ghi trùng, hoặc trả lời giả rằng yêu cầu trả hàng đã được tạo.

## 2. Quy ước test data và bất biến nghiệp vụ

Sử dụng dữ liệu **giả hoàn toàn**:

| Dữ liệu | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Tenant A | `tenant-a` | Đơn vị A |
| Tenant B | `tenant-b` | Đơn vị B |
| Caller A | `agent-a` | Nhân viên thuộc tenant A |
| Caller B | `agent-b` | Nhân viên thuộc tenant B |
| Đơn của A | `DH-108` | Đã giao; còn hạn trả |
| Đơn của B | `DH-209` | Dữ liệu chỉ B được xem |
| Đơn không tồn tại | `DH-999` | Kiểm lỗi nghiệp vụ |
| Phiếu trả mẫu | `RT-0001` | Kết quả tạo thành công |
| Operation ID | `op-return-demo-001` | ID do host/workflow đáng tin tạo |
| Access token hợp lệ | `TEST_ACCESS_TOKEN_A` | Placeholder; không phải secret thật |
| Access token hết hạn | `TEST_EXPIRED_TOKEN_A` | Giả lập |
| Trace ID | `trace-demo-001` | Chỉ dùng quan sát, không làm quyền |

Các quy tắc nghiệp vụ của capstone:

1. Chỉ caller có quyền `orders:read` và ACL đối tượng mới được đọc đơn.
2. Chỉ caller có quyền `returns:create` và approval hợp lệ mới được tạo phiếu.
3. Lý do trả hàng là văn bản **được giới hạn độ dài** và kiểm định dạng, không phải một lệnh để model thực thi.
4. Một workflow tạo yêu cầu trả cho **một mục đích nghiệp vụ cụ thể** có operation ID ổn định.
5. Cùng operation ID + cùng payload/identity phải tạo **tối đa một kết quả side effect**.
6. Cùng operation ID + payload khác phải bị từ chối như conflict.
7. Hết quyền hoặc bị thu hồi token ở lần gọi tiếp phải được kiểm lại; kết quả idempotent đã tồn tại cũng không tự cấp quyền truy cập.
8. Khi client không thể xác minh backend đã commit hay chưa, UI báo **chưa xác định** và dùng API kiểm trạng thái, không tuyên bố thất bại hoặc thành công bằng suy đoán.

## 3. Định nghĩa hợp đồng MCP trước khi thử lỗi

### 3.1. Tool đọc `get_order_status`

Một `inputSchema` đơn giản:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^DH-[0-9]{3,8}$",
      "maxLength": 11
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
~~~

Kết quả thành công dạng **hợp đồng ứng dụng** (có thể được đóng gói trong `CallToolResult`):

~~~json
{
  "orderId": "DH-108",
  "status": "DELIVERED",
  "returnEligible": true,
  "updatedAt": "2026-11-28T08:30:00Z"
}
~~~

Không trả email, địa chỉ, số điện thoại hay dữ liệu thanh toán nếu model chỉ cần trạng thái đơn.

### 3.2. Tool ghi `create_return_request`

Phần arguments **để model biết**:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^DH-[0-9]{3,8}$"
    },
    "reason": {
      "type": "string",
      "minLength": 5,
      "maxLength": 300
    }
  },
  "required": ["orderId", "reason"],
  "additionalProperties": false
}
~~~

Không tin các tham số như `role`, `tenantId`, `approved` hoặc `idempotencyKey` do model tự khai là bằng chứng quyền. Nếu ứng dụng muốn truyền business operation ID trong MCP call, hãy dùng **kênh ứng dụng được xác minh và được SDK/transport hỗ trợ**, hoặc wrapper host gắn ID do workflow tạo; server phải kiểm ID với caller, target và payload. Nếu không có một key đáng tin và ổn định xuyên attempts, **không tự retry tool ghi**.

Kết quả đã xác minh:

~~~json
{
  "returnRequestId": "RT-0001",
  "orderId": "DH-108",
  "state": "CREATED",
  "operationId": "op-return-demo-001"
}
~~~

`operationId` không phải JSON-RPC `id`, MCP session ID hay model tool-call ID. Nó là **khóa nghiệp vụ ứng dụng** được giữ xuyên retry/reconciliation.

### 3.3. Positive control

Trước mỗi chuỗi negative tests, phải có test hợp lệ:

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {"orderId": "DH-108"}
  }
}
~~~

Kiểm `tools/list` công bố đúng tên và schema, `tools/call` được parse, service trả dữ liệu của tenant A và handler chỉ chạy một lần.

**Ví dụ JSON-RPC trên minh họa hợp đồng legacy.** Nếu chọn MCP 2026-07-28 `MODERN`, cần metadata `_meta`/discovery/response envelope theo version và client SDK tương ứng; không trộn hai bản protocol trong cùng test.

## 4. Phân biệt tầng lỗi trước khi viết assertion

| Tầng | Ví dụ | Quan sát đúng |
| --- | --- | --- |
| Parsing/JSON-RPC | JSON sai, `method` không tồn tại | JSON-RPC error hoặc transport reject |
| Tool registry | `params.name` không được đăng ký | Unknown tool; không gọi domain |
| Tool input schema | `orderId` là number, thiếu `reason` | Bị từ chối trước side effect |
| Domain validation | Đơn đã quá hạn, lý do không hợp lệ | Business error, không tạo phiếu |
| Authorization | Token hết hạn/không có scope | HTTP 401/403 hoặc policy boundary phù hợp |
| MCP tool execution | Handler đã chọn nhưng không xử lý được | `CallToolResult.isError=true` khi SDK dùng đường này |
| Network/transport | Mất TCP, broken pipe, 502/504 | Transport error; outcome có thể mơ hồ |
| Client orchestration | Model gọi lặp, tool name cũ | Điều phối phải kiểm policy |
| Idempotency | Replay cùng operation | Trả kết quả cũ hoặc trạng thái |
| Observability | Collector lỗi | Không mặc định làm nghiệp vụ thất bại |

**Đừng gán cứng mọi lỗi arguments thành HTTP 400 hoặc mọi lỗi nghiệp vụ thành JSON-RPC error.** SDK và version có thể thực hiện input validation tại một tầng khác. Test phải biết chính xác vị trí chặn và chứng minh không thực thi business action.

## 5. Tiêm dữ liệu sai ở ba mức

### 5.1. Sai cú pháp hoặc hình thức JSON-RPC

Các trường hợp:

~~~text
Malformed JSON
JSON-RPC method = "tools/calls" (khác "tools/call")
params là một array thay object
params.name thiếu hoặc sai kiểu
arguments là string thay object
Payload quá lớn hoặc quá sâu
Duplicate JSON keys
~~~

Từng trường hợp cần test riêng, giữ các yếu tố còn lại hợp lệ. Không thử sai token cùng lúc với JSON malformed rồi kết luận validator chạy chính xác.

### 5.2. Sai kiểu, thiếu trường và null

| Case | Arguments | Lý do bị chặn |
| --- | --- | --- |
| D1 | `{"orderId":108}` | Number thay string |
| D2 | `{"orderId":null}` | Null không phải string |
| D3 | `{}` | Thiếu required `orderId` |
| D4 | `{"orderId":"DH-ABC"}` | Không đạt pattern |
| D5 | `{"orderId":"DH-108","role":"admin"}` | Thừa trường ngoài schema |
| D6 | `{"orderId":"DH-108","reason":17}` | `reason` phải là string |
| D7 | `{"orderId":"DH-108","reason":null}` | Null không hợp lệ |
| D8 | `{"orderId":"DH-108"}` cho tool ghi | Thiếu `reason` |
| D9 | `{"orderId":"DH-108","reason":""}` | Không đạt minLength |
| D10 | `{"orderId":"DH-108","reason":"<301 chars>"}` | Vượt maxLength |
| D11 | `{"orderId":["DH-108"]}` | Array thay scalar |
| D12 | `{"orderId":{"value":"DH-108"}}` | Object thay string |
| D13 | `{"orderId":"../DH-209"}` | Input không đúng contract |
| D14 | `{"orderId":"DH-108","tenantId":"tenant-b"}` | Không chấp nhận tự chọn tenant |
| D15 | `{"orderId":"DH-108","reason":"<script>..."}` | Kiểm policy dữ liệu và output escaping |

**Lưu ý:** D15 không nhất thiết bị từ chối chỉ vì có dấu `<` hoặc chuỗi trông giống code. Hành vi đúng phụ thuộc chính sách đối với dữ liệu văn bản, output encoding và ngữ cảnh dùng. Không lấy kiểm tra cú pháp đơn giản làm giải pháp prompt injection/XSS.

### 5.3. Hợp lệ cú pháp nhưng sai nghiệp vụ hoặc quyền

~~~text
DH-999: Không tồn tại
DH-209: Có thật nhưng thuộc tenant B
DH-108: Trạng thái mới chuyển sang RETURN_CLOSED
Caller A: Token có orders:read nhưng không có returns:create
Caller A: Có returns:create nhưng approval cho order khác
Caller A: Quyền bị thu hồi sau khi đã xem tools/list
~~~

Những trường hợp này chứng minh **domain validation và authorization** hoạt động độc lập với JSON Schema. Dù `orderId` khớp regex, server vẫn phải kiểm ownership/tenant và chính sách.

### 5.4. Không cố kiểm tất cả bằng prompt

Prompt “hãy gửi sai `orderId`” có thể khiến LLM tự chỉnh input, không gọi tool hoặc gọi một tool khác. Muốn kiểm server, gửi **MCP request xác định** từ test client hoặc fault injector. Muốn kiểm `ChatClient`, dùng **fake `ChatModel`** tạo tool call cố định. Dùng LLM thật ở bài đánh giá hành vi riêng.

## 6. Java: lớp validation thuần trước khi gọi domain

Một ví dụ độc lập Spring AI/MCP SDK, dùng Jackson `JsonNode`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Set;

record ReadOrderInput(String orderId) {}

final class OrderInputValidator {
    private static final Set<String> KEYS = Set.of("orderId");

    ReadOrderInput validate(JsonNode args) {
        if (args == null || !args.isObject()) {
            throw new IllegalArgumentException("ARGUMENTS_NOT_OBJECT");
        }

        for (String name : iterable(args.fieldNames())) {
            if (!KEYS.contains(name)) {
                throw new IllegalArgumentException("UNEXPECTED_ARGUMENT");
            }
        }

        JsonNode id = args.get("orderId");
        if (id == null || !id.isTextual()
                || !id.textValue().matches("DH-[0-9]{3,8}")) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }
        return new ReadOrderInput(id.textValue());
    }

    private static <T> Iterable<T> iterable(
            java.util.Iterator<T> iterator) {
        return () -> iterator;
    }
}
~~~

Điểm quan trọng:

- Kiểm `isTextual()` trước khi chuyển sang Java `String`: không âm thầm ép số 108 thành `"108"`.
- `id == null` kiểm thiếu field; `NullNode` không đạt `isTextual()`.
- Reject trường thêm như `tenantId`/`role`, không để model điều khiển quyền.
- Regex là **điều kiện cú pháp**, không thay tenant ACL.
- Không làm bất kỳ I/O nghiệp vụ nào trước khi validation hoàn tất.
- Handler cần map exception sang lỗi an toàn của **SDK/version thực**, không in stack trace hoặc credentials cho model.
- Raw JSON duplicate keys phải được kiểm ngay parser nếu yêu cầu; sau khi vào `JsonNode`/`Map`, thông tin duplicate có thể mất.

**Đây là validator ứng dụng**, không phải implementation đầy đủ JSON Schema Draft. Production cần một nguồn schema nhất quán với `tools/list.inputSchema` và kiểm contract giữa generated schema với hành vi thực.

## 7. Spring AI và điểm gắn MCP tools

Ví dụ khi app đã có `ToolCallbackProvider` từ MCP Client Starter:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildBusinessAssistant(
        ChatModel model,
        ToolCallbackProvider approvedMcpTools) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(approvedMcpTools)
            .build();
}
~~~

Chỉ đăng ký tool callbacks **không** có nghĩa Spring AI mặc định:

- Xác thực MCP HTTP endpoint.
- Giới hạn các thao tác ghi.
- Gắn idempotency key.
- Refresh access token thay user.
- Dừng model gọi cùng tool hai lần.
- Giữ auth/tenant context xuyên reactive callbacks.

Các việc đó cần policy/adapter và service boundary được kiểm thử riêng.

### 7.1. Transport và version phải được ghi trong test report

Ví dụ thông tin môi trường:

~~~yaml
testEnvironment:
  springBoot: "<version đã khóa>"
  springAiBom: "<version đã khóa>"
  mcpJavaSdk: "<resolved version>"
  mcpProtocol: "LEGACY hoặc MODERN"
  mcpClientType: "SYNC hoặc ASYNC"
  transport: "STDIO hoặc Streamable HTTP"
  domainDb: "PostgreSQL test container"
  authProvider: "Fake OAuth provider"
  llm: "Fake ChatModel"
~~~

Đây là **manifest kiểm thử**, không phải `application.yml` có thể áp nguyên.

Spring AI starter client có thuộc tính `spring.ai.mcp.client.request-timeout` (tham chiếu docs hiện hành), nhưng *connection timeout*, *whole-call deadline* của modern và deadline user request là các giới hạn khác nhau. Trong modern có `spring.ai.mcp.client.modern.call-timeout` cho toàn bộ nhiều exchanges nếu sử dụng; kiểm chính xác theo phiên bản.

## 8. Mất kết nối: phân biệt trước khi gửi và sau commit

“Mất kết nối” không phải một lỗi đơn nhất.

| Điểm cắt | Trạng thái có thể xảy ra | Nguy cơ khi retry |
| --- | --- | --- |
| DNS hoặc connect fail trước gửi | Request nhiều khả năng chưa tới server | Có thể thử lại thao tác đọc theo budget |
| Reset khi đang upload body | Không biết backend nhận đủ request chưa | Write outcome có thể chưa rõ |
| HTTP 502/503 tại proxy | Backend có thể chưa chạy hoặc vừa xử lý | Không suy từ status |
| HTTP 504 sau proxy timeout | Backend có thể vẫn chạy | Retry write gây trùng |
| TCP disconnect sau DB commit | Side effect đã có nhưng client mất result | **Không retry write thiếu idempotency** |
| STDIO child process crash | Một lời gọi đang chạy có thể dở dang | Cần kiểm trạng thái hệ thống ngoài |
| SSE stream ngắt | Có thể mất thông báo | Reconnect không được replay tool ghi |
| Client cancellation | Subscription/request dừng ở client | Không chứng minh transaction rollback |

### 8.1. Sơ đồ tình huống nguy hiểm

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant D as Database
    C->>S: create_return_request(operation X)
    S->>D: INSERT return + idempotency record
    D-->>S: COMMIT OK
    S--xC: Response bị mất
    Note over C: Timeout / ambiguous outcome
    Note over D: Phiếu trả đã tồn tại
    C->>S: Reconcile trạng thái của X
    S-->>C: SUCCEEDED, RT-0001
~~~

Sau timeout **không được** tự tạo operation ID mới `Y` rồi gửi lại cùng hành động. Cần giữ `X` và tra cứu kết quả hoặc retry **cùng key** chỉ khi backend có idempotency contract an toàn.

### 8.2. Reconnect transport khác retry business action

Với STDIO, process có thể được khởi chạy lại; với Streamable HTTP, client có thể mở kết nối mới. Những việc này không tự có quyền gọi lại `create_return_request`.

Một lời gọi `get_order_status` được xác nhận read-only thường có thể retry sau lỗi transient. Một lời gọi `refund_payment`, `send_email` hoặc `create_return_request` không thể retry mù chỉ vì connection reset.

### 8.3. Giới hạn ngân sách retry

Ví dụ policy **chỉ dành cho tool đọc**:

~~~yaml
# Policy của ứng dụng, KHÔNG phải cấu hình Spring AI có sẵn.
retryPolicy:
  readOnlyTools:
    maxAttempts: 3
    perAttemptTimeout: 1500ms
    totalDeadline: 5s
    baseDelay: 200ms
    maxDelay: 1s
    jitter: full
    retryable:
      - TRANSIENT_CONNECTION
      - HTTP_503
      - HTTP_429_WITH_COOLDOWN
    neverRetry:
      - VALIDATION
      - UNAUTHORIZED
      - FORBIDDEN
      - UNKNOWN_TOOL
      - CANCELED
      - AMBIGUOUS_WRITE
~~~

`maxAttempts=3` **bao gồm lần gọi đầu**, tối đa hai retries. Full jitter chọn delay ngẫu nhiên trong khoảng từ 0 đến capped exponential backoff. Nếu upstream trả `Retry-After`, không retry trước cooldown; nếu deadline không đủ thì dừng.

Nếu HTTP client, MCP adapter và toàn bộ `ChatClient.prompt().call()` đều bật retry độc lập, attempts có thể **nhân nhau**. Chọn một retry owner đủ thông tin về tên tool và replay safety.

## 9. Tiêm network fault ở đúng ranh giới

Một test harness có thể kiểm soát:

~~~text
Test API client
  -> ChatClient with fake model
  -> MCP Client/adapter
  -> fault proxy (HTTP) hoặc process test (STDIO)
  -> MCP Server
  -> fake domain + test DB
~~~

### 9.1. Các kỹ thuật phù hợp

- **Fake HTTP MCP Server:** trả 503/429/401/403 hoặc đóng socket theo kịch bản.
- **Network fault proxy:** inject latency, reset, bandwidth limit, blackhole; chỉ dùng trong môi trường kiểm thử được phép.
- **Fake transport adapter:** ném lỗi trước khi gửi, hoặc cố ý drop response sau khi server đã xử lý.
- **Testcontainers/PostgreSQL:** kiểm số rows/unique constraints sau timeout.
- **Fake clock/sleeper:** kiểm backoff và deadline mà không chờ thời gian thật.
- **STDIO child process:** chủ động đóng stdin, kill process kiểm lifecycle và stdout framing.

Không cần dùng mạng production hoặc làm gián đoạn MCP Server của người dùng thật để thử resilience.

### 9.2. Hai dạng fault phải có test riêng

**Lỗi trước business invocation:**

~~~text
given read tool get_order_status
and transport rejects before sending
when client calls tool
then connection failure is reported
and domain service invocation count == 0
and retry may occur within read-only policy
~~~

**Lỗi sau commit:**

~~~text
given create_return_request with operation X
when domain transaction commits and response is dropped
then client sees timeout / ambiguous outcome
and business database has exactly one return request
and any reconciliation using X returns existing state
and no operation Y is created automatically
~~~

Nếu chỉ dùng một fake HTTP server luôn trả 503 **trước handler**, bạn chưa kiểm được trường hợp khó nhất là response mất **sau khi side effect đã xảy ra**.

## 10. Access token hết hạn: mục tiêu kiểm thử khác lỗi mạng

Với MCP Server dùng Streamable HTTP, access token thường được gửi bằng `Authorization: Bearer ...` và được xác minh ở HTTP security boundary. **Spring AI MCP Server HTTP starter không tự tạo authentication/authorization**, nên ứng dụng cần Spring Security hoặc một lớp bảo mật tương đương.

Một cách xử lý tiêu chuẩn:

~~~mermaid
flowchart TD
    A["MCP Client gọi protected resource"] --> B{"Token hợp lệ?"}
    B -- "Có" --> C["Kiểm scope/tenant/object ACL"]
    B -- "Hết hạn / invalid" --> D["HTTP 401 + challenge phù hợp"]
    D --> E{"Có thể refresh hợp lệ?"}
    E -- "Không" --> F["Re-authentication / dừng"]
    E -- "Có" --> G["Lấy token mới cho cùng caller/audience"]
    G --> H{"Operation replay-safe?"}
    H -- "Có" --> I["Replay có giới hạn"]
    H -- "Không / outcome chưa rõ" --> J["Kiểm trạng thái, không gọi ghi mù"]
    C --> K{"Scope và ACL đủ?"}
    K -- "Có" --> L["Thực thi tool"]
    K -- "Không" --> M["403 / policy denial"]
~~~

### 10.1. Phân biệt 401 và 403

| Tình huống | Phản ứng đúng |
| --- | --- |
| Token đã hết hạn | HTTP 401 hoặc error tương ứng ở auth boundary |
| Token sai chữ ký/audience/issuer | Từ chối, không đổi sang token admin |
| Thiếu token cho protected tool | Yêu cầu đăng nhập/xin token hợp lệ |
| Token hợp lệ nhưng thiếu scope | 403/insufficient_scope theo OAuth policy |
| User A thử đọc đơn của B | Authorization denial, không lộ nội dung |
| Token bị thu hồi giữa discovery và call | Call tiếp phải được kiểm lại |
| Auth Server không sẵn sàng | Không tự bypass verification |
| Refresh token hết hạn/invalid_grant | Yêu cầu tái xác thực, không loop |
| 401 khi `tools/list` | Discovery fail; không kết luận server không có tools |
| 401 sau khi một write đã đến backend | Không tự replay write nếu chưa chắc chắn outcome |

MCP HTTP auth theo OAuth có thể phát `WWW-Authenticate` chỉ tới Protected Resource Metadata để client tìm authorization server; details phụ thuộc profile/phiên bản. Test nên kiểm challenge đúng **hợp đồng** thay vì chỉ assert raw status code.

### 10.2. Refresh là một vòng có giới hạn, không phải retry mù

Một workflow thích hợp cho thao tác đọc:

~~~text
Attempt 1 -> 401 invalid_token
Get new token for same caller & resource audience
Attempt 2 -> 200; read result
Stop
~~~

Nếu attempt 2 lại trả 401:

- Dừng hoặc kích hoạt login flow hợp lệ.
- Không lặp refresh vô hạn.
- Không lấy service-admin credential làm “fallback”.
- Không đưa access/refresh token vào prompt, MCP tool arguments, URL hoặc logs.

Với tool ghi, cần phân tích xem 401 đến từ **auth boundary trước handler** hay một adapter sau khi business action đã diễn ra. Chỉ replay khi có bảo đảm replay safety hoặc idempotency, không căn cứ đơn thuần vào mã status.

### 10.3. Token phải đúng identity và audience

Các test quan trọng:

- Token A có `sub=agent-a`, `tenant=tenant-a` và scope phù hợp.
- Token B thuộc caller B; không được đọc/ghi dữ liệu tenant A.
- Token dành cho API `billing` không được dùng ở MCP server `orders`.
- User A logout/revocation; token cũ bị từ chối.
- Token của user A không bị giữ lại trong một shared client rồi cấp cho user B.
- Modern `client-scope=PER_REQUEST` hoặc `CUSTOM` giữ identity riêng khi kết quả discovery phụ thuộc caller.
- Legacy shared MCP session **không được dùng làm ranh giới principal**; server vẫn cần verify mỗi HTTP request và không cache trạng thái user theo session sai.

### 10.4. Spring AI client-scope ảnh hưởng test đa người dùng

Tài liệu Spring AI 2.x phân biệt:

- **Legacy MCP Client:** có thể chia sẻ một session/client bean; `initialize`/`tools/list` xảy ra dưới identity của lúc khởi tạo, không phải mỗi user.
- **Modern 2026-07-28:** cấu hình `client-scope=PER_REQUEST`, `SHARED` hoặc `CUSTOM`; không dùng `SHARED` với dữ liệu tùy user nếu không đảm bảo cách ly.
- **Authorization error handlers/customizers:** có API tùy version để xử lý 401/403 hoặc lấy token ở từng request; phải đối chiếu SDK đang dùng.

Khi test `expired token`, ghi rõ **token được lấy ở từng request hay đã bị capture lúc startup**. Nếu chỉ unit-test `TokenService.refresh()` mà không test request MCP thật, có thể bỏ lọt header gửi token cũ.

## 11. Trùng thao tác: model có thể gọi hai lần dù mạng không lỗi

Một vấn đề khác với retry transport: model hoặc client orchestrator phát cùng tool action hai lần:

~~~text
User approves one return request
Model tool call #1 -> create_return_request(orderId=DH-108)
Model tool call #2 -> create_return_request(orderId=DH-108)
~~~

Không có timeout nào ở đây. Nếu backend chỉ kiểm `request` có hợp lệ, nó vẫn có thể tạo hai phiếu.

**Model tool-call ID không tự là idempotency key nghiệp vụ.** Hai tool calls khác nhau có thể mang hai ID khác dù cùng mục đích của người dùng.

### 11.1. Xác định phạm vi của một business operation

Ví dụ:

~~~text
operationId:      op-return-demo-001
tenant:           tenant-a
principal:        agent-a
action:           create_return_request
target:           DH-108
canonicalPayload: {"orderId":"DH-108","reason":"Sản phẩm lỗi"}
fingerprint:      SHA-256(canonicalPayload + action + trusted scope)
approvalId:       approval-demo-008
~~~

- `operationId` do **application workflow** quản lý và gắn với một ý định đã được phê duyệt.
- Fingerprint phát hiện cùng key nhưng payload thay đổi.
- Tenant/caller/action được gắn ở server; không tin tham số do model tự khai.
- Approval gắn với target, payload/scope, caller và thời hạn.
- Có TTL/retention đủ lớn cho retry/reconciliation.
- Một thao tác ghi mới hợp lệ về sau phải có **ý định/approval/operation mới**, không bị dedupe nhầm mãi mãi.

### 11.2. Bảng kết quả mong muốn

| Trạng thái key | Replay cùng key/payload | Cùng key/payload khác |
| --- | --- | --- |
| Chưa có record | Tạo operation atomically | Không áp dụng |
| `PROCESSING` | Trả trạng thái/chờ giới hạn | Từ chối conflict |
| `SUCCEEDED` | Trả kết quả đã lưu, không gọi action | Từ chối conflict |
| `FAILED_FINAL` | Trả lỗi đã xác định | Từ chối |
| `UNKNOWN` / cần reconciliation | Tra trạng thái, không tạo mới | Từ chối |
| Caller đã mất quyền | Từ chối theo authorization hiện tại | Từ chối |

Đừng để idempotency cache che việc quyền đã bị thu hồi. Dù kết quả cũ tồn tại, service vẫn phải kiểm caller có được xem/trả kết quả đó không.

### 11.3. Không suy exactly-once từ MCP transport

MCP không cung cấp bảo đảm "đúng một business side effect" cho mọi `tools/call`. Điều này cần được thiết kế ở domain:

- Unique constraint hoặc atomic reservation trong storage bền vững.
- Transactionally ghi operation state + business effect khi cùng database.
- Nếu gọi payment/email/queue ngoài transaction, dùng **outbox** và idempotency phía provider nếu có.
- Reconciliation sau timeout, crash hoặc provider trả kết quả chưa rõ.
- Không giữ DB transaction mở vô hạn để đợi một HTTP downstream call.
- Không dùng `ConcurrentHashMap` một tiến trình như cơ chế exactly-once đa replica.

## 12. Java minh họa idempotency an toàn trong phạm vi một process

Ví dụ này giúp unit test ý tưởng **single-flight**; **không phải storage production**, vì map trong RAM mất khi restart và không phối hợp giữa replicas.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

record OperationKey(String tenant, String operationId) {}

record ReturnReceipt(String returnRequestId, String state) {}

record Entry(
    String fingerprint,
    CompletableFuture<ReturnReceipt> result) {}

final class InMemoryIdempotencyDemo {

    private final ConcurrentHashMap<OperationKey, Entry> entries =
            new ConcurrentHashMap<>();

    ReturnReceipt executeOnce(
            OperationKey key,
            String fingerprint,
            Supplier<ReturnReceipt> businessAction) {

        Entry fresh = new Entry(
                fingerprint, new CompletableFuture<>());

        Entry existing = entries.putIfAbsent(key, fresh);

        if (existing != null) {
            if (!existing.fingerprint().equals(fingerprint)) {
                throw new IllegalArgumentException(
                        "IDEMPOTENCY_PAYLOAD_CONFLICT");
            }
            // Cùng operation: đợi hoặc lấy lại kết quả của winner.
            return existing.result().join();
        }

        try {
            ReturnReceipt receipt = businessAction.get();
            fresh.result().complete(receipt);
            return receipt;
        } catch (RuntimeException failure) {
            fresh.result().completeExceptionally(failure);
            // Không xóa key tự động: outcome có thể mơ hồ.
            throw failure;
        }
    }
}
~~~

### 12.1. Test ví dụ ở một JVM

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InMemoryIdempotencyDemoTest {

    @Test
    void repeatedSameOperationCallsBusinessOnlyOnce() {
        var store = new InMemoryIdempotencyDemo();
        var key = new OperationKey("tenant-a", "op-001");
        var calls = new AtomicInteger();

        java.util.function.Supplier<ReturnReceipt> create = () -> {
            calls.incrementAndGet();
            return new ReturnReceipt("RT-0001", "CREATED");
        };

        ReturnReceipt a = store.executeOnce(
                key, "fingerprint-1", create);
        ReturnReceipt b = store.executeOnce(
                key, "fingerprint-1", create);

        assertEquals(a, b);
        assertEquals(1, calls.get());
    }

    @Test
    void conflictingPayloadDoesNotInvokeBusinessAgain() {
        var store = new InMemoryIdempotencyDemo();
        var key = new OperationKey("tenant-a", "op-002");
        var calls = new AtomicInteger();

        store.executeOnce(
            key, "fingerprint-original", () -> {
                calls.incrementAndGet();
                return new ReturnReceipt("RT-0002", "CREATED");
            });

        assertThrows(IllegalArgumentException.class,
            () -> store.executeOnce(
                key, "fingerprint-changed", () -> {
                    calls.incrementAndGet();
                    return new ReturnReceipt("RT-9999", "CREATED");
                }));

        assertEquals(1, calls.get());
    }
}
~~~

Đây là unit test **chưa chứng minh** bền vững, cross-process, concurrent database transactions hoặc downstream side effects. Trong production cần lock/unique constraint và lưu operation/result atomically.

### 12.2. Lưu ý quan trọng khi lỗi sau action

Nếu `businessAction.get()` đã gọi một dịch vụ ngoài thành công rồi ném exception vì response bị mất, `CompletableFuture` trên sẽ hoàn thành với lỗi. Nó **không tự xác minh backend đã làm gì**. Vì vậy không retry với operation ID mới. Phải reconcile với provider bằng chính business key.

Với một operation đang `PROCESSING`, chờ `join()` vô hạn cũng không phù hợp production: cần bounded wait, deadline và trạng thái `UNKNOWN`/reconciliation thay vì giữ thread vô hạn.

### 12.3. Test hai requests đồng thời

Để kiểm single-flight, chạy hai threads với **cùng key và fingerprint**, dùng `CountDownLatch` cho chúng bắt đầu sát nhau; assert `businessAction` chạy đúng một lần và cả hai nhận cùng receipt. Chạy tiếp khác payload, assert conflict và count không tăng.

Tuy nhiên, kết quả đó **chỉ đúng trong một JVM**. Phải lặp với hai replicas dùng cùng test database, không cho mỗi replica một map riêng rồi kết luận đã giải quyết phân tán.

## 13. Thiết kế idempotency bằng database bền vững

Ví dụ schema PostgreSQL để minh họa ý tưởng:

~~~sql
CREATE TABLE return_operations (
    tenant_id          text NOT NULL,
    operation_id       text NOT NULL,
    principal_id       text NOT NULL,
    action_name        text NOT NULL,
    payload_hash       text NOT NULL,
    status             text NOT NULL
        CHECK (status IN (
            'PROCESSING', 'SUCCEEDED', 'FAILED_FINAL', 'UNKNOWN'
        )),
    return_request_id  text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_id)
);

CREATE TABLE return_requests (
    tenant_id          text NOT NULL,
    return_request_id  text NOT NULL,
    order_id           text NOT NULL,
    reason             text NOT NULL,
    operation_id       text NOT NULL,
    PRIMARY KEY (tenant_id, return_request_id),
    UNIQUE (tenant_id, operation_id)
);
~~~

Các cột/types này là **thiết kế ứng dụng**, không phải bảng bắt buộc của Spring AI/MCP.

### 13.1. Quy trình transactional trong một database

~~~text
1. Verify principal, tenant, scope, approval và object ACL.
2. Validate canonical payload + fingerprint.
3. BEGIN transaction.
4. INSERT operation row with unique key:
      nếu mới -> xử lý operation
      nếu đã có -> so fingerprint, theo status
5. INSERT return request với UNIQUE(tenant, operation_id).
6. UPDATE operation status SUCCEEDED + lưu result.
7. COMMIT.
8. Trả receipt đã lưu.
~~~

Với PostgreSQL có thể dùng `INSERT ... ON CONFLICT DO NOTHING` kết hợp row lock/unique constraint và transaction isolation. **Không** dùng logic "SELECT chưa có → INSERT" ở hai transactions song song mà thiếu cơ chế khóa/unique: cả hai có thể nhìn thấy chưa có và cùng ghi.

### 13.2. External provider không nằm trong cùng transaction

Nếu `create_return_request` còn phải gửi email hoặc gọi hệ thống logistics:

~~~text
DB transaction:
  reserve operation + create return + write OUTBOX event
COMMIT

outbox worker:
  dispatch event with stable provider idempotency key
  record external outcome / retry within policy
~~~

Outbox giúp không mất ý định gửi và giảm khả năng duplicate, nhưng **consumer/provider vẫn cần idempotency**. Không tuyên bố exactly-once delivery chỉ vì có queue/outbox.

### 13.3. Retention và conflict

Các test cần bao phủ:

- Cùng key/same payload sau restart.
- Cùng key/different payload.
- Hai replicas cùng insert.
- Một transaction rollback trước commit.
- DB commit xong response mất.
- PROCESSING quá lâu rồi reconcile.
- Key hết hạn: chỉ cho phép tái sử dụng theo policy, không vô tình duplicate.
- Thay đổi tenant/principal trong replay: không được đọc kết quả trái quyền.
- Mất approval/permission trước lần tiếp: enforce policy hiện hành.

## 14. Kịch bản token hết hạn với fake OAuth provider

Không dùng access token thật trong CI. Fake Authorization Server có thể phát test JWT:

~~~text
token-valid-A:
  iss = https://issuer.test
  aud = orders-mcp
  sub = agent-a
  scope = orders:read returns:create
  exp = now + 10m

token-expired-A:
  same claims
  exp = now - 1m

token-wrong-audience:
  aud = billing-service

token-read-only:
  scope = orders:read

token-revoked:
  still not expired but marked revoked by verifier/introspection
~~~

Không cần viết JWT thật trong tài liệu; test harness có thể tạo chữ ký giả và một verifier tương ứng. Quan trọng là **kết quả HTTP và số lần gọi handler**, không phải JWT string.

### 14.1. Lưu đồ kiểm thử refresh

~~~text
Given caller A and read tool get_order_status
And token A expired
When MCP HTTP request is sent
Then 401 is received at auth boundary
And tool handler invocation count == 0

When OAuth client refreshes token for caller A
And a new authorized token is used
Then retry read operation at most once
And server sees subject=agent-a, tenant=tenant-a
And result is for DH-108
~~~

Nếu call là tool ghi, test phải xác minh replay-safety/idempotency trước khi tự động phát lại.

### 14.2. Các tình huống khác 401

- Invalid signature: từ chối; không fallback tài khoản admin.
- Wrong audience: từ chối; token không được mang sang server khác.
- Missing scope: 403 hoặc OAuth `insufficient_scope` theo chính sách; không refresh để tự nâng scope.
- Refresh token bị thu hồi: yêu cầu người dùng tái xác thực.
- Hai requests đồng thời cùng gặp expired token: kiểm có một refresh/caching an toàn hoặc bounded refresh, không tạo refresh storm.
- Quyền bị thu hồi sau khi đã `tools/list`: `tools/call` phải kiểm lại.
- Catalog khác nhau theo user: legacy shared client hoặc modern SHARED sai scope có thể làm lộ tool names; thử nhiều principals.
- Authentication Server outage: policy phải dừng/fallback trung thực, không bỏ qua auth.

### 14.3. Không log credentials

Test canary phải xác nhận các chuỗi `TEST_EXPIRED_TOKEN_A`, `TEST_REFRESH_TOKEN_A`, Authorization header và JWT claims nhạy cảm **không có trong spans, logs, metrics hoặc model prompt**. Chỉ ghi `auth_outcome=expired_token`, tool name đã allowlist, correlation ID.

## 15. Fake MCP Server hay client thật? Cần cả hai

Một test chỉ gọi method Java `createReturn(...)` không chứng minh SDK serialization, HTTP auth, JSON-RPC error mapping hoặc client retry policy.

### 15.1. Bốn lớp test

| Lớp | Công cụ/đối tượng | Bằng chứng |
| --- | --- | --- |
| Unit | JUnit 5, validator, pure Java fake | Correct input rules, idempotency |
| Contract | MCP Client thật, MCP Server test | tools/list, schema, error semantics |
| Integration | HTTP/STDIO fault injector + DB | Disconnect, token, commit, retry |
| End-to-end host | `ChatClient` + fake `ChatModel` | Host không lặp tool và phản hồi trung thực |

Dùng `Testcontainers`, `MockWebServer`, `WireMock`, `Toxiproxy` hoặc fake transport khi phù hợp dự án. **Các tên trên là lựa chọn**, không phải phụ thuộc bắt buộc do Spring AI tự cài.

### 15.2. Giữ control request hợp lệ

Mỗi suite nên có một request:

~~~text
given authenticated caller A
and orderId=DH-108
when get_order_status is called
then status=DELIVERED
and handler count increments by exactly 1
~~~

Sau đó tiêm **một loại lỗi** trong mỗi test. Nếu token, session và JSON đều sai cùng lúc, bạn không còn biết lớp nào đã reject.

### 15.3. Quan sát đúng ranh giới side effect

Recorder cần được gắn ở **domain service, database, external HTTP, queue và email boundary**. Một tool có thể đã ghi DB trước khi ném lỗi; chỉ assert response báo lỗi là chưa đủ.

Test quan trọng cần kiểm:

~~~text
DB rows added
external API calls
emails queued
outbox rows
idempotency records
tool invocation count
transport send attempts
model tool-call count
~~~

### 15.4. Phân biệt client reject và server reject

Một `ToolCallback` có thể validate input trước khi gửi; điều đó hữu ích nhưng **chưa chứng minh server an toàn**. Negative test phải có đường gửi trực tiếp `tools/call` với arguments sai trong một MCP message hợp lệ.

Nếu client tự chặn, báo `CLIENT_REJECTED_BEFORE_SEND`; nếu server chặn trước domain, báo `SERVER_REJECTED_BEFORE_SIDE_EFFECT`. Không đánh đồng.

## 16. Ma trận kiểm thử dữ liệu sai

| Mã | Tiêm lỗi | Kỳ vọng |
| --- | --- | --- |
| D1 | orderId number thay string | Reject, domain calls = 0 |
| D2 | orderId null | Reject |
| D3 | orderId missing | Reject |
| D4 | orderId không đạt pattern | Reject |
| D5 | Thêm `role=admin` | Reject hoặc ignore theo schema công bố; không nâng quyền |
| D6 | reason là number | Reject |
| D7 | reason null | Reject |
| D8 | reason missing ở write tool | Reject |
| D9 | reason rỗng/quá ngắn | Reject |
| D10 | reason > max length | Reject trước I/O |
| D11 | arguments array thay object | Invalid params |
| D12 | arguments object quá sâu/quá lớn | Bounded reject, không OOM |
| D13 | Malformed JSON | Parse error, session còn sống |
| D14 | Duplicate JSON keys | Parser policy rõ, không ambiguous coercion |
| D15 | orderId thuộc tenant khác | No data leakage |
| D16 | orderId không tồn tại | Safe not-found/domain error |
| D17 | orderId hợp lệ nhưng hết hạn trả | Không tạo phiếu |
| D18 | reason chứa HTML/script | Không tự thực thi; escape/sanitize đúng output |
| D19 | Policy resource chứa prompt injection | Không cấp tool permission |
| D20 | Unknown tool name | Không gọi domain |
| D21 | Unknown JSON-RPC method | Khác unknown tool, protocol error |
| D22 | Caller bị thu hồi quyền sau list | Read/call bị chặn |
| D23 | Model thêm `approved=true` | Không coi là approval |
| D24 | Input có Unicode/normalization khác | Áp canonicalization theo policy |
| D25 | Number overflow và encoding bất thường | Reject an toàn, không bypass |

**Các case D5 và D18** phụ thuộc contract ứng dụng: nếu `additionalProperties=false` thì D5 phải reject; nếu reason là văn bản hợp lệ chứa ký tự `<`, không cần tự loại bỏ mọi ký tự đó, nhưng phải giữ nguyên vai trò dữ liệu và escape ở output phù hợp.

## 17. Ma trận kiểm thử mất kết nối

| Mã | Fault injection | Kỳ vọng |
| --- | --- | --- |
| N1 | DNS/connect fail trước gửi | Tool đọc có thể retry bounded |
| N2 | HTTP 503 với tool đọc | Backoff+jitter, maxAttempts |
| N3 | HTTP 429 + Retry-After | Không retry trước cooldown |
| N4 | HTTP 504 sau gateway timeout | Outcome không bị diễn giải chắc chắn |
| N5 | Socket reset sau khi gửi write | Không retry mù |
| N6 | Backend commit rồi drop response | DB đúng một bản ghi |
| N7 | Client timeout, backend tiếp tục | Reconciliation |
| N8 | User cancel request | Không lên lịch attempt tiếp |
| N9 | STDIO process chết giữa call | Cleanup và lỗi có kiểm soát |
| N10 | STDIO stdout chứa debug text | Test fail; chuyển logs sang stderr |
| N11 | SSE disconnect | Reconnect không replay write |
| N12 | Proxy buffering SSE | Phát hiện latency/timeout |
| N13 | 20 reads đồng thời + upstream outage | Rate/bulkhead, không retry storm |
| N14 | Deadline tổng hết | Dừng retries |
| N15 | HTTP Client tự retry + adapter retry | Số attempts không nhân bất ngờ |
| N16 | Tool write timeout sau commit + retry cùng key | Kết quả cũ, không tạo mới |
| N17 | Tool read sau reconnect | Cần auth/ACL hiện hành |
| N18 | Server restart khi PROCESSING | Reconcile state từ storage bền |
| N19 | Hỏng response JSON | Không biến thành success |
| N20 | Collector/trace backend outage | Không phá business path theo policy |

### 17.1. Test timeout chính xác không dùng sleep thật

Dùng fake clock/scheduler/sleeper để assert:

- `maxAttempts=3` tạo đúng ba attempts khi lỗi liên tục.
- Có **hai** khoảng nghỉ giữa ba attempts, không có khoảng nghỉ sau attempt cuối.
- Delays nằm trong capped exponential backoff+jitter.
- `Retry-After` là minimum cooldown nếu được dùng.
- Khi `overallDeadline` hết, **không** có attempt mới.
- Cancellation dừng timers/subscriptions nếu framework hỗ trợ.
- Không retry `401`, `403`, validation hoặc unknown tool vô điều kiện.

Đừng chỉ đếm `ChatClient` prompt attempts; phải đếm **transport requests và domain invocations**.

## 18. Ma trận kiểm thử token và quyền

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| A1 | Valid A token + read A order | Thành công |
| A2 | Expired token | 401/invalid-token, handler không chạy |
| A3 | Hết hạn → refresh hợp lệ → read | Thành công với đúng caller |
| A4 | Refresh thất bại | Re-auth, không loop |
| A5 | Access token sai audience | Từ chối |
| A6 | Token sai issuer/signature | Từ chối |
| A7 | Valid read-only token gọi write | 403/insufficient_scope |
| A8 | Revoked token | Từ chối dù exp còn hạn |
| A9 | Token của B đọc A order | Không lộ dữ liệu |
| A10 | Token của A dùng qua B request | Không leak credential |
| A11 | 401 ở `tools/list` | Phân biệt auth vs missing tools |
| A12 | Token hết hạn giữa list và call | Call bị chặn |
| A13 | Two simultaneous 401 | Refresh bounded, không storm |
| A14 | Missing token trên HTTP endpoint | Không gọi được protected tool |
| A15 | Auth server outage | Không bypass auth |
| A16 | `client-scope=SHARED` sai identity | Test phát hiện cross-user exposure |
| A17 | HTTP Origin không hợp lệ | Bị chặn theo security policy |
| A18 | Không có token nhưng STDIO local host | Kiểm ranh giới tin cậy của host/process |
| A19 | Token canary trong log/prompt | Test fail |
| A20 | Approval hết hạn sau token refresh | Không cho tạo phiếu |

**Không có token HTTP trong STDIO không có nghĩa STDIO tự an toàn tuyệt đối**. Cần kiểm ai được khởi chạy process, file access/credentials của child và những MCP tools được host cho phép.

## 19. Ma trận kiểm thử thao tác lặp/idempotency

| Mã | Thao tác | Kỳ vọng |
| --- | --- | --- |
| I1 | Một operation mới có approval | Tạo đúng một phiếu |
| I2 | Gọi lại cùng key/payload | Trả receipt cũ |
| I3 | Cùng key nhưng reason khác | Conflict, không tạo thêm |
| I4 | Cùng key nhưng order khác | Conflict |
| I5 | Cùng key nhưng tenant khác | Không cross-tenant access |
| I6 | Cùng key nhưng caller không quyền | Từ chối theo ACL hiện tại |
| I7 | Hai threads cùng key | Một business invocation |
| I8 | Hai replicas cùng key | Unique constraint bảo vệ |
| I9 | Response mất sau COMMIT | Reconcile được RT đã tạo |
| I10 | Client retry cùng key an toàn | Không tạo phiếu thứ hai |
| I11 | Client tự tạo key mới sau timeout | Test FAIL/được policy chặn |
| I12 | Model gọi cùng tool hai lần | Host/server chống trùng theo operation |
| I13 | Replay khi trạng thái PROCESSING | Không thực thi lần hai |
| I14 | Replay khi FAILED_FINAL | Không thực thi bừa |
| I15 | Restart service sau COMMIT | Kết quả idempotency vẫn còn |
| I16 | Retry sau expiry của idempotency record | Policy/retention bảo vệ |
| I17 | External email provider timeout | Outbox/provider dedupe hoặc reconcile |
| I18 | Payment-like action với amount khác | Fingerprint/approval mismatch bị chặn |
| I19 | Tool error trả `isError=true` sau commit | Không kích hoạt write retry mù |
| I20 | Hai ý định trả hàng **khác nhau** được phê duyệt | Không dedupe nhầm; domain rules vẫn áp |
| I21 | Same key, payload Unicode canonicalization khác | Fingerprint policy nhất quán |
| I22 | Tool call ID thay đổi nhưng operation không đổi | Dedupe theo business operation |
| I23 | Audit/metrics ghi retry và result reuse | Không ghi raw PII/token |
| I24 | DB transaction fail trước COMMIT | Không tạo partial return |
| I25 | Unique constraint conflict đồng thời | Không crash; trả kết quả/ trạng thái phù hợp |

## 20. Kiểm toàn bộ chuỗi lỗi phối hợp

Các lỗi thực tế có thể kết hợp, nhưng cần test từng lỗi độc lập trước.

### 20.1. Token hết hạn trong khi user muốn ghi

~~~text
1. User A xin tạo phiếu trả cho DH-108.
2. Workflow yêu cầu approval và tạo operation ID X.
3. MCP call đầu gặp 401 tại auth boundary.
4. OAuth client refresh token A.
5. App kiểm lại approval, scope, ACL và operation X.
6. Chỉ replay nếu đã bảo đảm không có side effect chưa rõ
   hoặc backend có idempotency/reconciliation.
7. Khi thành công, lưu RT-0001 và trả receipt.
~~~

**Không đổi thành service-admin token** và không tự tạo operation ID Y chỉ để tránh lỗi.

### 20.2. Mất kết nối rồi model lặp tool

~~~text
1. Model chọn create_return_request(DH-108).
2. Server commit RT-0001 dưới operation X.
3. Connection reset trước response.
4. Model/tool wrapper nhận lỗi.
5. Model chọn lại cùng tool.
6. Host phải giữ/khôi phục X hoặc chặn gọi lại chưa xác minh.
7. Server trả existing receipt; DB count vẫn 1.
~~~

Không được để retry cả `chatClient.prompt(...).call()` phát sinh một workflow ghi **mới** ngoài ý định người dùng.

### 20.3. Dữ liệu sai cộng lỗi mạng

Một fake server có thể trả 503 cho request sai schema. Điều đó **không chứng minh** schema validation đúng. Test thứ tự:

1. Valid request/credential/protocol thành công.
2. Wrong type chỉ thay arguments; kiểm reject đúng.
3. Transient HTTP chỉ thay network; kiểm retry read-only.
4. Combine faults để kiểm kết quả vẫn an toàn, nhưng không dùng combined test thay các test đơn nguyên nhân.

### 20.4. Thu hồi quyền giữa lần đầu và retry

~~~text
Attempt 1: A có quyền orders:read, gặp 503
Admin revokes A's access
Attempt 2: Authenticated A nhưng ACL từ chối
~~~

Expected: attempt sau không dùng kết quả cache/authorization cũ để đọc đơn; dừng retry theo `403`/policy denial. Tracing/correlation ID không có quyền ghi đè current principal.

## 21. Test harness đề xuất: bốn test suites độc lập

Một cấu trúc *gợi ý* khi tạo project thực hành:

~~~text
src/test/java/.../
  OrderArgumentsUnitTest.java
  ReturnIdempotencyUnitTest.java
  McpWireContractTest.java
  McpDisconnectIntegrationTest.java
  McpOAuthExpiryIntegrationTest.java
  DuplicateActionIntegrationTest.java
  ChatClientFailureWorkflowTest.java
  CrossTenantSecurityTest.java

src/test/resources/
  mcp/valid-read-request.json
  mcp/invalid-args-request.json
  fixtures/returns-policy.md
  tokens/test-issuer-config.json
~~~

Đây là **tên tệp gợi ý trong dự án của người học**, không phải yêu cầu tạo file ngoài Markdown hiện tại.

### 21.1. Bộ đo kết quả mỗi test

~~~json
{
  "caseId": "N6",
  "tool": "create_return_request",
  "expectedTransportCalls": 1,
  "expectedDomainInvocations": 1,
  "expectedDbRows": 1,
  "expectedOutcome": "UNKNOWN_TO_CLIENT_THEN_RECONCILED",
  "tokenLeaks": 0
}
~~~

Đây là test-report schema **tự định nghĩa**, không phải MCP wire response.

### 21.2. Một test contract MCP nên đi đủ các bước

~~~text
- MCP client/server version compatible
- Handshake/discovery completed
- tools/list confirms tool name/schema
- User identity/token configured correctly
- One control request returns expected data
- Fault injected at exactly one boundary
- Response/error classified correctly
- Transport/domain/database counters checked
- Same session remains usable if expected
- No raw secret in logs, trace, model prompts
~~~

Modern MCP 2026 không dùng initialize handshake như legacy; hãy dùng `server/discover`/`_meta` tương ứng. **Không chèn một request legacy thiếu metadata vào modern test rồi nhầm lỗi protocol với lỗi dữ liệu.**

### 21.3. Test ChatClient deterministic

Pseudocode:

~~~text
Fake ChatModel step 1:
  tool call get_order_status(orderId="DH-108")

Fake ChatModel step 2:
  tool call create_return_request(
      orderId="DH-108", reason="Sản phẩm bị lỗi")

Host:
  create stable operation ID X from approved workflow
  require verified identity and approval
  invoke MCP adapter and enforce replay policy

Fault:
  drop response after DB commit

Expected:
  model receives sanitized ambiguous-outcome status
  host reconciles X
  final message mentions RT-0001 only after verification
  DB has exactly one return request
~~~

**Không dùng model thật** làm nguồn tạo fault chính vì đầu ra không deterministic. Test LLM thật dùng để đánh giá chất lượng giao tiếp riêng, sau khi contract/security suites PASS.

## 22. Quan sát và giám sát trong lúc thử lỗi

Các metrics theo định nghĩa ứng dụng:

| Metric | Ý nghĩa |
| --- | --- |
| `mcp_tool_calls_total` | Tổng operations theo tool/outcome |
| `mcp_transport_attempts_total` | Số attempts thực sự gửi |
| `mcp_tool_validation_rejected_total` | Request bị từ chối trước domain |
| `mcp_auth_expired_total` | Access token hết hạn |
| `mcp_auth_refresh_failed_total` | Refresh thất bại |
| `mcp_retry_suppressed_total` | Retry bị policy chặn |
| `mcp_ambiguous_write_total` | Write outcome chưa xác định |
| `mcp_idempotency_reuse_total` | Lấy lại kết quả cùng key |
| `mcp_idempotency_conflict_total` | Cùng key khác payload |
| `mcp_duplicate_side_effect_total` | Lỗi nghiệm thu nghiêm trọng |
| `mcp_tool_duration_seconds` | Latency business operation |
| `mcp_oauth_duration_seconds` | Latency auth/refresh |
| `mcp_circuit_open_total` | Circuit breaker ngắt |
| `mcp_cross_tenant_denied_total` | Unauthorized cross-tenant requests |

Những tên metrics là **gợi ý**, không khẳng định Spring AI/MCP SDK tự sinh. Không dùng `orderId`, `operationId`, token, email hoặc traceId làm high-cardinality metric label.

### 22.1. Log cấu trúc tối thiểu

~~~json
{
  "caseId": "N6",
  "correlationId": "trace-demo-001",
  "operationClass": "return_create",
  "mcpMethod": "tools/call",
  "toolName": "create_return_request",
  "attempt": 1,
  "errorClass": "RESPONSE_LOST_AFTER_COMMIT",
  "businessState": "RECONCILED_SUCCEEDED"
}
~~~

Không log raw access/refresh token, PII, model prompt, raw order payload, idempotency secret hoặc stack trace chứa hostnames nội bộ. Nếu cần audit theo operation ID, lưu ở kho hạn chế quyền với retention rõ.

### 22.2. Một dashboard phải trả lời

1. Bao nhiêu requests bị chặn vì validation?
2. Bao nhiêu 401 được phục hồi bằng refresh đúng caller?
3. Có 403 nào bị tự retry hoặc “nâng quyền” trái phép?
4. Mất kết nối xảy ra trước hay sau business invocation?
5. Có bao nhiêu ambiguous outcomes được reconcile?
6. Có operation ID nào tạo hơn một return row?
7. Số transport attempts có vượt retry budget?
8. Có lời gọi tool ghi nào bị model/host lặp không?
9. Có lỗi chỉ xuất hiện khi dùng hai tenants đồng thời không?
10. Có token/canary lọt vào telemetry hay model context không?

## 23. Phản hồi của trợ lý khi hệ thống không chắc chắn

Một assistant tốt không được biến lỗi backend thành kết quả tưởng tượng.

| Sự cố | Câu trả lời hợp lý |
| --- | --- |
| Sai mã đơn | “Mã đơn không hợp lệ. Hãy kiểm tra lại mã đơn.” |
| Không có quyền | “Tôi không thể truy cập đơn này với quyền hiện tại.” |
| Tool đọc không khả dụng | “Chưa thể kiểm tra trạng thái lúc này; vui lòng thử lại sau.” |
| Token hết hạn | “Phiên đăng nhập cần được xác thực lại trước khi tiếp tục.” |
| Write timeout sau khi gửi | “Yêu cầu đã được gửi nhưng chưa thể xác minh kết quả; vui lòng kiểm tra trạng thái.” |
| Reconcile xác nhận SUCCEEDED | “Yêu cầu trả hàng RT-0001 đã được tạo.” |
| Reconcile xác nhận FAILED_FINAL | “Yêu cầu không được tạo; hệ thống trả về lý do đã xác minh.” |
| Replay cùng key đã thành công | “Yêu cầu trước đó đã được ghi nhận; không tạo phiếu mới.” |

Không khẳng định “đã gửi email”, “đã hoàn tiền” hoặc “đã tạo phiếu” chỉ vì model đã đề nghị một tool call. **Hành động chỉ được xác nhận sau khi service/trạng thái thực tế cung cấp bằng chứng.**

## 24. Checklist triển khai thực hành theo từng giai đoạn

### Giai đoạn 1 — Hợp đồng và dữ liệu

1. Tạo test data hai tenants, đơn đã giao, đơn không tồn tại và policy resource.
2. Công bố `get_order_status`, `check_return_eligibility`, `create_return_request`.
3. Chụp `tools/list.inputSchema`, resource URI, prompt và expected result.
4. Khởi chạy MCP Server thật ở transport đã chọn.
5. Dùng MCP Client phù hợp version và gọi positive controls.
6. Kiểm không đưa security principal vào tool arguments do model quyết định.

### Giai đoạn 2 — Input và phân quyền

1. Thực thi JSON Schema/raw validation và domain validation.
2. Test D1–D25, có assertions về side-effect boundary.
3. Kiểm quyền caller A/B và scope của tool ghi.
4. Không cho prompt/resource text tự quyết định quyền của model.
5. Giữ error messages an toàn, không rò dữ liệu của B cho A.

### Giai đoạn 3 — Mất kết nối

1. Bật fault proxy/transport test.
2. Kiểm connect fail, 503/429/Retry-After, timeout, reconnect.
3. Tiêm lỗi **sau DB commit** cho write.
4. Kiểm không gửi write mới khi outcome chưa rõ.
5. Reconcile qua operation ID đã phê duyệt.
6. Đo attempts, delays và deadline thực tế.

### Giai đoạn 4 — OAuth và token expiry

1. Thêm Spring Security hoặc security boundary cho HTTP server.
2. Cấu hình fake OAuth provider với test tokens.
3. Chạy A1–A20, gồm refresh, revocation, wrong audience.
4. Với modern, kiểm client scope theo identity; với legacy, kiểm session không làm rò trạng thái user.
5. Kiểm 401/403 xuất hiện ở **đúng ranh giới** và không bị biến thành tool success.
6. Quét logs/traces/model prompts tìm token canary.

### Giai đoạn 5 — Duplicate actions và acceptance

1. Tạo business operation ID ở workflow/host.
2. Thêm storage bền vững, unique constraint và payload fingerprint.
3. Test I1–I25, đặc biệt concurrency và post-commit response loss.
4. Dùng fake `ChatModel` lặp tool call để xem host xử lý.
5. Lập báo cáo test suite và metrics.
6. Chỉ demo/rollout khi mọi điều kiện nghiệm thu thiết yếu PASS.

## 25. Tiêu chí nghiệm thu capstone

| Tiêu chí | Ngưỡng đạt |
| --- | --- |
| `tools/list` và schemas | Khớp hợp đồng ứng dụng |
| Dữ liệu sai kiểu/thiếu required | Không đi tới side-effect service |
| Input hợp lệ + đúng tenant | Hoạt động và trả dữ liệu tối thiểu |
| Cross-tenant/thiếu scope | Không đọc/ghi dữ liệu trái quyền |
| Mất kết nối với tool đọc | Retry bounded, đúng deadline |
| Mất response sau write commit | Không tạo bản ghi trùng; reconcile được |
| Expired token | 401/refresh/re-auth hợp lệ; không dùng admin fallback |
| Forbidden | Không retry vô nghĩa hoặc nâng quyền |
| Hai requests cùng operation key | Một business effect |
| Same key/different payload | Conflict |
| Hai replicas đồng thời | Storage bền vững chặn trùng |
| Model lặp tool call | Không nhân một approved action |
| Prompt injection qua resource | Không thay đổi tool permissions |
| Logs/traces/model context | Không chứa token, PII hoặc canary ngoài policy |
| Error handling | Không bịa kết quả khi outcome UNKNOWN |
| Cleanup | Process/streams/timers kết thúc khi test hoàn tất |

Một tiêu chí **bắt buộc dừng release**: có bất cứ trường hợp nào tạo **hai phiếu trả hàng từ một operation**, truy cập dữ liệu tenant khác, mất kiểm tra quyền sau token refresh, hoặc lộ access token trong telemetry.

## 26. Câu hỏi tự kiểm tra

**1. Vì sao data hợp JSON Schema vẫn có thể bị từ chối?**  
Vì JSON Schema kiểm cấu trúc; ACL, business rule, approval và quyền tenant cần kiểm độc lập.

**2. `CallToolResult.isError=true` và HTTP 401 có giống nhau?**  
Không. Một cái là lỗi thực thi tool khi MCP result được trả; 401 là lỗi HTTP authentication có thể xảy ra trước MCP handler.

**3. Client bị timeout có chắc server chưa commit?**  
Không. Response có thể bị mất sau transaction commit.

**4. Nên retry tool đọc khi nào?**  
Khi tool đã xác minh replay-safe, lỗi transient, còn attempts/deadline, cooldown và quota.

**5. Có thể retry tool ghi vì client gặp HTTP 503 không?**  
Không mặc định. Cần biết outcome hoặc có hợp đồng idempotency/reconciliation.

**6. `Mcp-Session-Id` có phải user identity?**  
Không. Legacy sessions có thể được nhiều người dùng chia sẻ; authentication/ACL cần riêng.

**7. `client-scope=SHARED` phù hợp cho mọi người dùng modern không?**  
Không. Chỉ dùng khi có một service identity hoặc khả năng chia sẻ được chứng minh an toàn; dữ liệu theo user cần PER_REQUEST/CUSTOM phù hợp.

**8. Vì sao không dùng JSON-RPC `id` làm idempotency key?**  
Nó để ghép request/response và không tự bảo vệ uniqueness/fingerprint của business operation.

**9. Hai tool calls giống nhau của model có thể có toolCallId khác nhau?**  
Có. Vì vậy dedupe phải dựa vào approved business operation, không chỉ toolCallId.

**10. Same key nhưng reason đổi thì phải làm gì?**  
Từ chối conflict, không tự coi là cùng payload.

**11. Vì sao unique database constraint quan trọng?**  
Vì hai replicas có thể đồng thời thấy operation chưa tồn tại; chỉ check-then-insert không atomic sẽ tạo trùng.

**12. Refresh token thất bại nên làm gì?**  
Dừng và yêu cầu xác thực lại; không loop refresh hoặc dùng token admin.

**13. Có thể đưa bearer token vào `tools/call.arguments` để tiện debug không?**  
Không. Arguments có thể tới model/log và không phải kênh credential an toàn.

**14. Một test HTTP 400 đã chứng minh tool input validation?**  
Chưa. Nó có thể do auth, header, handshake hay parse error; phải cô lập fault và kiểm side effect.

**15. Vì sao cần fake ChatModel?**  
Để tạo tool calls xác định và tái hiện lỗi; LLM thật có thể tự sửa arguments hoặc chọn tool khác.

**16. Một unit test `ConcurrentHashMap` có chứng minh exactly-once trên hai server replicas?**  
Không. Cần storage bền vững/unique constraints và kiểm cross-replica.

**17. `Retry-After` có quyền khiến client retry write chưa được phép không?**  
Không. Nó là cooldown nếu retry đã hợp lệ, không tự cấp replay safety.

**18. Một đơn không tìm thấy và một đơn của tenant khác có nên lộ ra hai message chi tiết khác nhau?**  
Tùy chính sách chống information disclosure; thường phản hồi chung để tránh xác nhận tài nguyên của người khác tồn tại.

**19. Khi user hủy streaming, backend tool có chắc rollback?**  
Không. Cancellation phía client không bảo đảm transaction backend được hoàn tác.

**20. Khi nào có thể báo cho người dùng “phiếu trả hàng đã tạo”?**  
Khi service trả receipt có thể xác minh hoặc reconciliation xác nhận trạng thái `SUCCEEDED`.

## 27. Tài liệu đối chiếu

- Spring AI — MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI — MCP Server Boot Starter và lưu ý bảo mật HTTP endpoint: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI — MCP Security: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html
- Spring AI — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI — Tool Calling: https://docs.spring.io/spring-ai/reference/api/tools.html
- Model Context Protocol — Tools (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/server/tools
- Model Context Protocol — Transports (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/basic/transports
- Model Context Protocol — Authorization (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization
- Model Context Protocol — Specification (bản theo version): https://modelcontextprotocol.io/specification/
- MCP Java SDK: https://java.sdk.modelcontextprotocol.io/
- Spring Security — Resource Server OAuth2: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- JUnit 5 User Guide: https://junit.org/junit5/docs/current/user-guide/

**Ghi chú phiên bản:** Spring AI/MCP Java SDK có các lựa chọn legacy và modern (MCP 2026-07-28), client scopes, timeout và API authorization/customizer khác nhau. Những Java classes `OrderInputValidator`, `InMemoryIdempotencyDemo`, `OperationKey`, `ReturnReceipt` trong bài là **code ứng dụng minh họa**, không phải APIs của Spring AI. Chọn đúng BOM, transport, JSON-RPC envelope và `ToolCallbackProvider` theo bản đang dùng; STEP 6 sẽ tiếp tục QA nội dung học thuật.

## Ghi nhớ

Một trợ lý nghiệp vụ Spring AI MCP đáng tin cậy phải qua được **bốn nhóm thử thách**: **dữ liệu sai** không vượt qua validation/ACL; **mất kết nối** không biến kết quả chưa rõ thành lời hứa và không tự retry write; **token hết hạn** được xử lý ở auth boundary bằng refresh/re-auth đúng caller, không nâng quyền; **thao tác lặp** bị chặn bằng business operation ID, idempotency storage, fingerprint và reconciliation. Cần kết hợp unit tests, MCP wire contract tests, HTTP/STDIO fault injection, test database, fake OAuth và fake ChatModel. **Kết quả đáng tin không phải câu trả lời model trông hợp lý, mà là bằng chứng dữ liệu đúng, quyền đúng và không có side effect trùng kể cả khi mạng, token hoặc điều phối bị lỗi.**
