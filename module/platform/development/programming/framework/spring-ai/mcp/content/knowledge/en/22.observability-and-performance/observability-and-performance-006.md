# Đo chi phí token và tác động của kích thước danh mục công cụ

## Bối cảnh và mục tiêu học tập

Trong **Spring AI MCP** (`SPRING_AI_MCP`), ứng dụng AI có thể sử dụng MCP Client để lấy danh mục tools từ một hoặc nhiều MCP Servers, sau đó cung cấp những công cụ phù hợp cho `ChatClient`. Khi số lượng tool tăng từ vài công cụ lên hàng chục hoặc hàng trăm, một câu hỏi khó xuất hiện: **việc mô tả các tools cho mô hình tiêu tốn bao nhiêu token, tác động thế nào đến độ trễ và độ chính xác chọn tool, và nên đo ở đâu?**

Ví dụ, một trợ lý chăm sóc khách hàng kết nối đồng thời:

- `catalog-mcp`: tìm sản phẩm, giá và tồn kho.
- `orders-mcp`: đọc trạng thái đơn, hoàn trả và vận chuyển.
- `billing-mcp`: hóa đơn, đối soát và hoàn tiền.
- `knowledge-mcp`: tài liệu chính sách, FAQ và hướng dẫn.

MCP Server có thể công bố hàng trăm tools qua `tools/list`. Tuy nhiên, **không phải mọi tool trong danh mục đều nhất thiết được đưa vào từng yêu cầu tới model**: còn tùy Spring AI tool callback registration, lọc tool của ứng dụng, phiên bản model API và cách điều phối từng lượt. Cần phân biệt **metadata trao đổi giữa MCP Client và MCP Server** với **tool definitions thực sự được gửi tới model provider**.

Bài thuộc chương **Quan sát hệ thống và tối ưu hiệu năng**, tập trung vào việc đo, giải thích và tối ưu **chi phí token do kích thước danh mục công cụ** gây ra mà không hy sinh tính đúng đắn, an toàn hoặc khả năng lựa chọn công cụ.

Sau bài học, bạn có thể:

1. Vẽ rõ các tầng `tools/list` → MCP tool callbacks → model tool definitions → tool call → tool result → model response.
2. Phân biệt **input/output/cached/reasoning tokens**, token do catalog và token do tool results; nhận diện nơi số liệu chính xác và nơi chỉ có ước lượng.
3. Thiết kế một **token cost model** có biến về số tool, kích thước schema, số vòng model–tool và cách provider tính giá.
4. Instrument `ChatClient`/model gateway để thu usage/cost thật, đồng thời đo token ước lượng của tool definitions riêng.
5. Đo tác động của catalog đến **time to first token, model latency, tool selection accuracy, tổng thời gian hoàn tất và chi phí**.
6. Thực hiện benchmark A/B giữa full catalog và filtered catalog có tính đến caching, warm-up, model version và workload.
7. Lựa chọn cách **lọc, phân nhóm, lazy-discover, rút gọn schema và đặt tên tool** dựa trên kết quả đo thay vì cảm tính.
8. Tránh lỗi high-cardinality metrics, lộ metadata nhạy cảm và nguy cơ giảm quyền/validation khi tối ưu token.

> **Lưu ý phiên bản và số liệu:** Spring AI, MCP Java SDK, model provider và pricing có thể thay đổi. Tên API/metric được nêu trong các mẫu **phụ thuộc version** và cần đối chiếu tài liệu/SDK đang chạy. Các mức token, độ trễ và giá USD trong bài là **số giả định phục vụ phép tính**, không phải kết quả benchmark hoặc báo giá hiện hành của nhà cung cấp nào. Việc kiểm thử chất lượng chọn tool phải dùng workload thực của hệ thống.

## 1. Danh mục MCP ở đâu trong luồng ChatClient?

~~~mermaid
flowchart LR
    Server["MCP Server"] -->|"tools/list"| Client["Spring AI MCP Client"]
    Client -->|"Tool metadata / callbacks"| Registry["Application tool registry"]
    Registry -->|"Filter / route / alias"| Selection["Selected model-visible tools"]
    Selection -->|"Tool definitions trong model request"| Model["ChatModel / provider"]
    Model -->|"Tool name + arguments"| Callback["ToolCallback / MCP router"]
    Callback -->|"tools/call"| Server
    Server -->|"CallToolResult"| Callback
    Callback -->|"Tool result message"| Model
    Model -->|"Final answer"| User["Người dùng"]
~~~

Sơ đồ cho thấy **hai đường tiêu thụ tài nguyên khác nhau**:

1. **MCP discovery:** MCP Client gửi `tools/list` đến MCP Server và đọc metadata. Đây là lưu lượng MCP/transport, có kích thước bytes, latency và CPU/serialization cost riêng.
2. **Model invocation:** ứng dụng đưa một tập **tool definitions** vào request gọi model. Provider có thể token hóa tên, mô tả, JSON Schema và cấu trúc tool theo cách riêng. Đây mới là nơi nhiều ứng dụng bị tính **input tokens** liên quan đến catalog.

**Sai lầm phổ biến:** lấy kích thước `tools/list` response rồi tuyên bố toàn bộ bytes đó đều được tính tiền model input. Hai định dạng có thể khác nhau; model API có thể được Spring AI chuyển đổi, rút gọn hoặc chọn lọc, và một số provider còn dùng prompt caching.

### 1.1. Những thực thể cần định danh riêng

| Thực thể | Vai trò | Có nhất thiết đi vào model context? |
| --- | --- | --- |
| MCP Server | Cung cấp tools/resources/prompts | Không |
| `tools/list` response | Metadata danh mục từ server | Không; chỉ nếu ứng dụng chuyển thành tool definitions |
| `McpSyncClient` / `McpAsyncClient` | Giao tiếp MCP, quản lý session | Không |
| Spring AI `ToolCallback` | Cầu nối cho model gọi tool | Không; phần metadata của callback có thể được dùng tạo definition |
| Tool name, description, inputSchema | Hợp đồng tool | Thường có, với những tools được expose cho model |
| `tools/call` arguments | Dữ liệu lời gọi | Có thể được tính trong model output và message history |
| `CallToolResult.content` | Dữ liệu tool trả về | Có thể được đưa vào model input ở vòng tiếp theo |
| Prompt/resource content | Ngữ cảnh bổ sung | Chỉ khi ứng dụng đưa vào model request |

Đừng nhầm `prompts/get` là model completion: MCP prompts là message templates; khi ứng dụng đưa rendered messages vào model, chúng có thể tăng input tokens **ngoài** tool definitions.

### 1.2. Vì sao nhiều connections có thể khiến catalog phình to?

~~~text
orders-mcp    -> 18 tools
billing-mcp   -> 12 tools
catalog-mcp   -> 25 tools
knowledge-mcp -> 15 tools
--------------------------------
MCP discovery total = 70 tool entries
~~~

Đây là **số giả định**. Nếu ứng dụng expose cả 70 callbacks trong mọi model request thì model có thể phải xử lý định nghĩa của 70 công cụ dù yêu cầu hiện tại chỉ là “Đơn hàng của tôi đã tới đâu?”. Nếu chỉ expose 4 tools liên quan đến đơn hàng, chi phí metadata có thể giảm đáng kể.

Không giả định việc cấu hình nhiều MCP connections **tự động** đồng nghĩa tất cả tools được truyền mỗi lần. Cần **quan sát chính xác danh sách model-visible tools** ở thời điểm invocation, theo configuration và API Spring AI đang dùng.

## 2. Những loại token cần phân biệt

Chi phí của một lượt ChatClient không chỉ gồm prompt người dùng:

~~~text
Model request input:
  application system/developer instructions
  current user message
  conversation history
  retrieved resources/prompts (nếu có)
  selected tool definitions (name/description/schema)
  previous tool outputs (ở vòng tiếp theo)

Model response output:
  assistant text
  possible tool-call name/arguments
  other output/reasoning categories tùy provider
~~~

### 2.1. Usage từ provider là nguồn tổng hợp quan trọng

Tùy model/provider, response metadata có thể cung cấp:

- **Input/prompt tokens**: những token được provider ghi nhận đã vào model invocation.
- **Output/completion tokens**: những token provider ghi nhận ở đầu ra, có thể bao gồm token phục vụ tool call.
- **Cached input/read/write tokens**: số token được xử lý theo cơ chế cache, có thể có pricing khác.
- **Reasoning tokens hoặc output details**: một số mô hình cung cấp usage chi tiết; cách tính/billing khác nhau.
- **Total tokens**: tổng usage theo convention của provider, không phải mọi category đều cộng theo cùng một công thức trên mọi API.

**Số liệu provider trả về, nếu có, là căn cứ mạnh nhất cho tổng usage của request.** Nhưng nó thường **không tách riêng “tool definition tokens”**. Phần đó cần một lớp estimation hoặc so sánh thực nghiệm riêng.

### 2.2. Ba số đo không được gọi thay cho nhau

| Thước đo | Đơn vị | Cách thu | Giới hạn |
| --- | --- | --- | --- |
| `catalogBytes` | Bytes | Serialize MCP `tools/list`/model definitions ở phía app | Không phải token |
| `estimatedToolDefinitionTokens` | Token ước lượng | Tokenizer/model-specific estimator trên representation thực | Có thể khác cách provider tính |
| `providerInputTokens` | Token usage provider | Response metadata/usage API | Tổng input, không tự phân rã theo nguồn |

Một tool name ngắn và description dài có thể chiếm số token khác nhau; Unicode và JSON escapes làm quan hệ **bytes → tokens** không tuyến tính cố định. Ước lượng `1 token = 4 ký tự` chỉ dùng để sizing rất sơ bộ, **không dùng làm số hóa đơn chính xác**.

### 2.3. Prompt caching thay đổi cách đánh giá chi phí

Provider có thể cache một phần input prefix, bao gồm tool definitions hoặc system context tùy API và cấu hình. Khi cache hit:

- Token usage tổng, token mới xử lý và token tính tiền có thể khác nhau.
- Cached read/write pricing có thể khác input uncached.
- Thay đổi thứ tự tools, schema, messages hoặc context có thể ảnh hưởng khả năng reuse cache.
- Không tự suy “cached tokens = miễn phí”; cần dùng pricing/usage thật.

**Quan trọng:** test so hai danh mục 5 và 50 tools mà không ghi nhận cache hit/miss có thể kết luận sai về tiền và latency.

## 3. Bản đồ chi phí của một chuỗi model–tool

Một câu hỏi có thể tạo nhiều model invocations:

~~~mermaid
sequenceDiagram
    participant App as ChatClient
    participant Model as Model provider
    participant MCP as MCP Server
    App->>Model: Request 1: user + context + tool definitions
    Model-->>App: Tool call get_order_status(arguments)
    App->>MCP: tools/call get_order_status
    MCP-->>App: CallToolResult
    App->>Model: Request 2: history + tool output + selected tools
    Model-->>App: Final answer
~~~

Trong một số tích hợp, tool definitions có thể được gửi lại ở vòng thứ hai; trong một số kiến trúc khác, ứng dụng/model provider có thể xử lý khác. **Không giả định mỗi tool definition chỉ tính token một lần cho cả hội thoại.** Đo theo **từng model invocation**.

### 3.1. Công thức tổng token ở mức logic

Đặt:

- \(R\): số model invocations trong một yêu cầu người dùng.
- \(I_r\): input token usage của invocation \(r\).
- \(O_r\): output token usage của invocation \(r\).
- \(D_r\): số token ước lượng thuộc tool definitions **thực sự hiện diện** trong invocation \(r\).
- \(H_r\): tokens thuộc lịch sử, resource/prompt và tool results.

Khi các biến được đo theo cùng một convention:

\[
I_{\text{total}}=\sum_{r=1}^{R} I_r,\qquad
O_{\text{total}}=\sum_{r=1}^{R} O_r
\]

\[
D_{\text{estimated,total}}=\sum_{r=1}^{R}D_r
\]

Đừng cộng thêm \(D_r\) vào \(I_r\) khi provider đã tính tool definitions trong input usage; làm vậy sẽ **double count**. \(D_r\) dùng để **ước lượng phân bổ** và tối ưu, còn \(I_r\) dùng để ghi nhận usage thực.

### 3.2. Tính tiền theo category của provider

Với giá đơn vị tính theo USD cho **một triệu tokens**:

\[
\text{Cost}_{\mathrm{USD}}=
\frac{I_{\mathrm{uncached}}\cdot P_{\mathrm{in}}
 + I_{\mathrm{cachedRead}}\cdot P_{\mathrm{cachedRead}}
 + I_{\mathrm{cachedWrite}}\cdot P_{\mathrm{cachedWrite}}
 + O\cdot P_{\mathrm{out}}}{10^6}
\]

Đây là **công thức minh họa** khi provider cung cấp những categories đó và chúng không chồng lấn. **Không phải nhà cung cấp nào cũng có `cachedWrite`, `cachedRead` hoặc tính reasoning tokens theo cùng quy tắc**. Khi category không khả dụng, chỉ tính theo những trường usage/pricing provider thực sự xác nhận.

### 3.3. Ví dụ hoàn toàn giả định

Giả sử một model tính:

~~~text
Uncached input price:  1.00 USD / 1,000,000 tokens
Output price:          4.00 USD / 1,000,000 tokens
Cached token discount: không xét trong ví dụ
Model invocations:     1
Output tokens:         400
Base input (không có tool definitions): 2,000 tokens
Average added per model-visible tool: 160 tokens
~~~

Nếu có 5 tools, input ước lượng \(2{,}000+5\times160=2{,}800\) tokens. Với 20 tools: \(5{,}200\) tokens; với 60 tools: \(11{,}600\) tokens.

| Model-visible tools | Input tokens giả định | Output tokens | Chi phí giả định / model call |
| ---: | ---: | ---: | ---: |
| 5 | 2.800 | 400 | 0,0044 USD |
| 20 | 5.200 | 400 | 0,0068 USD |
| 60 | 11.600 | 400 | 0,0132 USD |

**Phép tính:** với 20 tools, \(5{,}200/10^6\times1 + 400/10^6\times4 = 0{,}0068\) USD. Giữa 5 và 60 tools, giá giả định tăng **0,0088 USD cho một model call** nếu các biến khác giữ nguyên.

Các số liệu không phải kết quả đo Spring AI hay giá provider hiện hành. Bảng chỉ cho thấy **vì sao định nghĩa công cụ có thể là chi phí lặp lại**, đặc biệt khi một user request có nhiều model invocations.

### 3.4. Không nhân số calls một cách máy móc

Với 3 model invocations, catalog có thể được gửi lại 3 lần, hoặc cache/tối ưu của provider có thể thay đổi chi phí thực. Khi kết hợp tool results, lịch sử cũng dài thêm:

~~~text
Request 1: input = system + user + tools
Request 2: input = system + user + tools + tool call + tool result
Request 3: input = system + user + tools + more history/results
~~~

Một catalog lớn có thể đẩy input lên, nhưng **tool results dài** hoặc **conversation history** đôi khi còn chiếm phần lớn token. Báo cáo phải tách chúng ở mức ước lượng và ghi usage tổng theo provider để tránh tối ưu nhầm chỗ.

## 4. Định nghĩa “kích thước danh mục” cho đúng

Không chỉ đếm số tool names. Có ít nhất sáu thước đo:

| Thước đo | Mục đích | Ví dụ |
| --- | --- | --- |
| `mcpDiscoveredToolCount` | Số entries đọc được sau tất cả trang `tools/list` | 70 |
| `modelVisibleToolCount` | Số tool definitions đưa vào một model invocation | 8 |
| `toolDefinitionBytes` | Kích thước representation gửi tới provider | 9.600 bytes |
| `estimatedToolDefinitionTokens` | Số token của representation theo estimator | 2.300 tokens |
| `avg/percentileToolSchemaSize` | Phát hiện vài tools quá dài | p95 1.400 bytes |
| `toolCatalogChangeRate` | Tần suất catalog thay đổi, ảnh hưởng cache/latency | 3 lần/ngày |

Đếm số tools **không đủ**: 5 tools có JSON Schema lớn, nested descriptions dài có thể tốn nhiều tokens hơn 20 tools đơn giản.

### 4.1. MCP discovery và model-visible inventory khác nhau

~~~text
MCP discovered:
  80 tool entries across 4 servers

Application approved/registered:
  30 tool callbacks

User request relevance filter:
  6 tool definitions

Actual model request:
  6 tool definitions (verify at model gateway)
~~~

**Nơi quyết định chi phí model:** 6 definitions ở request cuối, không phải 80 entries được `tools/list` trả về. Cần instrument **từng tầng**; nếu hệ thống tự expose toàn bộ registered callbacks, số model-visible có thể là 30 thay vì 6.

### 4.2. Phân biệt ba loại metadata

- **MCP inputSchema:** hợp đồng JSON Schema mà server công bố cho tools.
- **Spring AI tool callback metadata:** một representation có thể được SDK/adapter chuyển đổi.
- **Provider-native tool definition:** biểu diễn cuối được gửi tới API model, có thể có wrappers/fields riêng.

Nếu estimator chỉ đếm JSON `tools/list` nhưng provider dùng representation khác, estimate là **proxy**, không phải số token chính xác. Ghi rõ estimator source trong telemetry.

## 5. Quan sát danh mục và request ở những ranh giới nào?

~~~mermaid
flowchart TD
    A["MCP tools/list response"] -->|"catalog hash/count/bytes"| B["Registry"]
    B -->|"approved callbacks"| C["Tool selection"]
    C -->|"tool names and serialized schemas"| D["Model request builder"]
    D -->|"provider input tokens + cache details"| E["Model response metadata"]
    E --> F["Request-level cost/latency aggregation"]
    D --> G["Selected tool invocation"]
    G -->|"MCP latency, result bytes, error"| H["Tool result"]
    H -->|"next model invocation"| D
~~~

### 5.1. Tại MCP Client

Đo:

- Thời gian `tools/list` kể từ khi gửi request đến khi nhận đầy đủ metadata.
- Tổng số tools qua **tất cả các trang**, không chỉ trang đầu nếu server phân trang.
- Size của response đã serialize (bytes) và số entries.
- Số lượng/sự khác biệt giữa các connections.
- Danh mục thay đổi sau `notifications/tools/list_changed` nếu server hỗ trợ capability.
- Tỷ lệ cache hit của catalog phía ứng dụng và số lần refresh.
- Lỗi transport, authentication và schema parse.

**Đây là network/CPU overhead của MCP discovery**, không tự động là model token cost.

### 5.2. Tại ToolCallback/selection layer

Đo:

- Tool callbacks đã đăng ký.
- Tools được phép sau khi kiểm policy/actor.
- Tools qua relevance filter/routing.
- Model-visible names/aliases theo mỗi invocation.
- Tổng bytes và token estimate của **tool definitions cuối**.
- Catalog fingerprint/hash và selector strategy version.

Không cho **model tự quyết định quyền**; relevance filter giảm catalog vì ngữ cảnh, còn MCP Server vẫn phải kiểm quyền khi `tools/call`.

### 5.3. Tại Model gateway/ChatModel

Đo mỗi model invocation:

- Model ID/provider cùng một **version/deployment identifier ổn định**.
- Input/output/cached/reasoning usage được trả về (nếu có).
- Request latency, stream start/first token, completion latency.
- Tool definitions được gửi **thực tế**, không chỉ “đã chọn” trước khi adapter xử lý.
- Số tool calls model đề xuất, tool routing outcome.
- Response success/error, retry, throttling và request fingerprint.

Không chỉ đo ở `ChatClient.prompt().call()` bao ngoài: một lời gọi ChatClient có thể kích hoạt **nhiều invocations** tới model do tool loop. Tổng usage/cost cần **cộng trên mọi invocation**, không lấy metadata của mỗi câu trả lời cuối nếu nó chỉ phản ánh một bước.

### 5.4. Tại MCP tool execution

Đo:

- `tools/call` count/latency theo connection và logical tool key.
- Thời gian chờ bulkhead/circuit breaker, timeout/retry và status.
- Request argument bytes/result bytes (đếm bytes, **không log raw content**).
- `CallToolResult.isError` và error category, thay vì chỉ HTTP 200.
- Số model invocations phát sinh **sau** khi trả tool result.

Nhờ vậy có thể phân biệt catalog gây chậm từ lúc model chọn tool hay từ server xử lý chậm.

## 6. Thiết kế dữ liệu quan sát một model invocation

Một event nội bộ gợi ý:

~~~json
{
  "eventType": "MODEL_INVOCATION_USAGE",
  "traceId": "trace-example-17",
  "modelInvocationId": "turn-2",
  "modelId": "example-model-version",
  "toolSelectionStrategy": "relevant-v2",
  "catalogFingerprint": "sha256-prefix-example",
  "mcpDiscoveredToolCount": 70,
  "modelVisibleToolCount": 6,
  "estimatedToolDefinitionTokens": 1220,
  "providerInputTokens": 3820,
  "providerOutputTokens": 240,
  "cachedInputTokens": null,
  "providerUsageComplete": true,
  "modelLatencyMs": 820,
  "status": "SUCCESS"
}
~~~

Đây là **schema minh họa do ứng dụng tự định nghĩa**, không phải event JSON chuẩn Spring AI. `cachedInputTokens: null` nghĩa là **provider không báo hoặc chưa ghi nhận**, khác với `0`. Nếu model stream không trả usage vì bị cắt, phải ghi `providerUsageComplete=false` thay vì tự tạo số bằng 0.

### 6.1. Dimension và cardinality

**Nhãn metrics nên hạn chế:** `modelId` (số phiên bản ít), `connectionId` (allowlist), `selectorStrategy`, `status`, `toolGroup`. Những giá trị sau **không nên làm metric tags**: raw prompt, email, order ID, full JWT, full tool arguments, MCP resource URI chứa user data, trace ID hoặc request ID.

Correlation/trace IDs phù hợp ở **logs/traces có kiểm soát**, không phải nhãn Prometheus high-cardinality. Tool name có thể là dimension nếu catalog nhỏ, ổn định; nếu danh mục động theo user/tenant, cần whitelist hoặc nhóm theo tool family.

### 6.2. Catalog fingerprint đúng cách

Có thể tạo fingerprint cho **serialized tool definitions đã canonicalize** hoặc representation thực tế trước khi gọi provider. Nó giúp nhận diện khi nào cùng catalog được reuse, giảm chi phí log metadata chi tiết.

~~~text
fingerprint = SHA-256(
  sorted stable connectionId + originalToolName +
  normalized provider-facing toolDefinition representation +
  schema/selector version
)
~~~

Đây là **quy tắc nội bộ**, không phải MCP protocol field. Lựa chọn sắp xếp phải bảo toàn semantics của request nếu provider coi thứ tự tools có ý nghĩa cho caching. Không in full tool definition vào telemetry ở production nếu chứa mô tả hoặc dữ liệu nhạy cảm.

## 7. Đo token của tool definitions bằng Java

Mục tiêu: tạo một thành phần **không phụ thuộc MCP SDK** để nhận đúng representation của những tool definitions mà adapter sắp gửi tới model, sau đó sử dụng **token counter/estimator phù hợp với model**.

### 7.1. Domain types và estimator

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.ToIntFunction;

record ModelToolDefinition(
        String connectionId,
        String toolName,
        String serializedDefinition) {
    ModelToolDefinition {
        Objects.requireNonNull(connectionId);
        Objects.requireNonNull(toolName);
        Objects.requireNonNull(serializedDefinition);
    }
}

record CatalogTokenEstimate(
        int toolCount,
        int serializedBytes,
        long estimatedTokens,
        String estimatorId) {}

final class CatalogTokenEstimator {

    private final ToIntFunction<String> tokenCounter;
    private final String estimatorId;

    CatalogTokenEstimator(
            ToIntFunction<String> tokenCounter,
            String estimatorId) {
        this.tokenCounter = Objects.requireNonNull(tokenCounter);
        this.estimatorId = Objects.requireNonNull(estimatorId);
    }

    CatalogTokenEstimate estimate(
            List<ModelToolDefinition> definitions) {

        long tokens = 0;
        int bytes = 0;
        for (ModelToolDefinition tool : definitions) {
            String serialized = tool.serializedDefinition();
            int count = tokenCounter.applyAsInt(serialized);
            if (count < 0) {
                throw new IllegalArgumentException(
                        "Token counter returned negative count");
            }
            tokens = Math.addExact(tokens, count);
            bytes = Math.addExact(bytes,
                    serialized.getBytes(
                            java.nio.charset.StandardCharsets.UTF_8)
                            .length);
        }
        return new CatalogTokenEstimate(
                definitions.size(), bytes, tokens, estimatorId);
    }
}
~~~

**Tính chất của mã:**

- Nhận `serializedDefinition` sau bước converter/selector của ứng dụng, không tự suy danh mục MCP là representation cuối.
- `ToIntFunction<String>` cho phép **cắm tokenizer ước lượng theo model** hoặc test fake dễ kiểm.
- `estimatorId` cho biết thuật toán/version, ví dụ `provider-model-tokenizer-vX`; không gọi nó là provider billing.
- `Math.addExact` phát hiện tràn số khi tổng rất lớn, thay vì im lặng sai.
- Đo UTF-8 bytes riêng; **bytes không phải tokens**.
- Với những provider có wrapper/overhead cho tool calling, estimator **có thể thiếu wrapper tokens**; hãy kiểm sai số bằng usage/difference experiments.

Trong Java thực, cần đo khi definitions cuối đã được tạo, tránh gửi mọi `serializedDefinition` vào logs. Nếu `ToolCallback` tự chuyển đổi tại một tầng sau mã này, hãy instrument ở **model request adapter** hoặc duy trì một hook quan sát có hợp đồng rõ.

### 7.2. Cách làm không đúng

~~~java
// Anti-pattern: "chính xác" hóa chi phí bằng phép chia độ dài.
// int tokens = toolsListJson.length() / 4;
// int cost = tokens * 100;
~~~

Việc chia độ dài chuỗi cho 4 chỉ là **ước lượng rất thô**, không xử lý tokenizer, JSON wrappers, Unicode, caching, output hay model price. Ngoài ra, JSON `tools/list` có thể khác tool definition gửi tới model.

### 7.3. Test đơn vị estimator

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CatalogTokenEstimatorTest {

    @Test
    void countsOnlySelectedDefinitions() {
        var estimator = new CatalogTokenEstimator(
                text -> text.length(), "fake-code-units-v1");
        var selected = List.of(
                new ModelToolDefinition(
                        "orders", "get_order",
                        "{\"name\":\"get_order\"}"),
                new ModelToolDefinition(
                        "catalog", "search",
                        "{\"name\":\"search\"}"));

        var result = estimator.estimate(selected);

        assertEquals(2, result.toolCount());
        assertEquals(
                selected.stream()
                        .mapToInt(t -> t.serializedDefinition().length())
                        .sum(),
                result.estimatedTokens());
        assertTrue(result.serializedBytes() > 0);
        assertEquals("fake-code-units-v1", result.estimatorId());
    }

    @Test
    void emptyCatalogHasZeroSize() {
        var estimator = new CatalogTokenEstimator(
                String::length, "fake");
        var result = estimator.estimate(List.of());
        assertEquals(0, result.toolCount());
        assertEquals(0, result.estimatedTokens());
        assertEquals(0, result.serializedBytes());
    }
}
~~~

**Cảnh báo:** `text -> text.length()` chỉ là **fake counter trong unit test** để kiểm phép tổng, **không phải tokenizer thật**. Không lấy kết quả của test này làm `estimated tokens` để dự toán giá production. Bài test kiểm rằng estimator nhận **selected definitions**, không chứng minh hook đã bắt đúng request thực.

## 8. Thu usage và latency từ Spring AI ChatClient

Tùy Spring AI và model integration, thông tin usage có thể nằm ở **ChatResponse metadata** hoặc observation/metrics do model instrumentation tạo. Một số call paths của `ChatClient` chỉ trả **content String**, làm mất response metadata cần cho cost accounting.

### 8.1. Nguyên tắc tích hợp

~~~text
ChatClient invocation
    -> ChatModel call(s) thực tế
    -> capture từng ChatResponse metadata:
         model/provider, inputTokens, outputTokens,
         cached/reasoning details nếu có
    -> aggregate theo userRequestCorrelationId
    -> kết hợp catalog estimate và tool execution events
    -> emit metrics/traces đã lọc PII
~~~

Đây là **pseudocode workflow**, không phải API được bảo đảm trong Spring AI version bất kỳ.

### 8.2. Không chỉ dựa vào response cuối của ChatClient

Một hội thoại có thể đi qua nhiều vòng:

~~~text
Invocation 1: model đề nghị gọi tools/call
Tool invocation: MCP server trả dữ liệu
Invocation 2: model sinh câu trả lời cuối
~~~

Nếu code chỉ đọc metadata của Invocation 2, có thể bỏ sót usage ở Invocation 1. Tùy implementation và client advisor, có thể có sẵn cơ chế aggregate usage hoặc không; cần **xác minh bằng test với 2 invocations**.

### 8.3. Observation/Micrometer

Spring AI và Spring Boot có các integration quan sát qua **Micrometer Observation**; có thể gắn:

- Mỗi model request: latency, tokens/usage khi được hỗ trợ.
- Mỗi tool callback: logical tool name, outcome, duration.
- Mỗi MCP Client request: method, connection, transport, status.
- Một span cha cho user request để liên kết nhiều model/tool spans.

**Không khẳng định sẵn một metric name cụ thể là built-in** nếu chưa kiểm dependency/version. Nếu muốn custom metrics, dùng tên riêng có mô tả và tags low-cardinality; tránh double count giữa instrumentation built-in và custom.

### 8.4. Các giá trị missing cần giữ nguyên missing

Ví dụ một response stream bị network cut:

~~~json
{
  "modelInvocationId": "turn-3",
  "usageReported": false,
  "providerInputTokens": null,
  "providerOutputTokens": null,
  "estimatedToolDefinitionTokens": 1180,
  "status": "STREAM_INTERRUPTED"
}
~~~

Không ghi `providerInputTokens=0` rồi tính chi phí bằng 0 nếu usage không được trả. Có thể giữ estimate riêng cho budgeting nhưng phân biệt **reported**, **estimated** và **unknown** trong mọi report.

### 8.5. Tránh việc mã hóa chặt API chưa được kiểm

Không giả định bất kỳ cấu hình nào như `spring.ai.mcp.client.track-tokens=true` tự tồn tại. Tương tự, thuộc tính kiểu `spring.ai.mcp.client.metrics.token-cost` nếu không có trong version đã kiểm chỉ là YAML không có hiệu lực. Nơi phù hợp nhất để đo token của tool definitions thường là **application adapter hoặc model gateway**, không phải chỉ MCP transport.

## 9. Attribution: bao nhiêu token thực sự do catalog?

Provider thường trả **tổng input usage**, còn ứng dụng muốn biết “nếu không có 50 tools thì giảm bao nhiêu?” Có hai hướng bổ sung:

1. **Estimation theo representation:** token hóa tool definitions như mục 7. Có thể đo kích thước từng tool, connection và schema.
2. **Experiment delta:** giữ các yếu tố khác tương đương, thay tập tool definitions và đo **chênh lệch usage thật của provider**.

### 9.1. Hiệu ứng không hoàn toàn cộng tuyến

Không luôn đúng rằng:

~~~text
providerInputTokens(full)
  - providerInputTokens(filtered)
  = tokenizerCount(removedTools)
~~~

Lý do có thể gồm provider-native wrappers, tool ordering, cache hit/miss, dynamic request construction, tokenization context hoặc khác nhau về conversation history. Nếu model chọn **tool khác**, tool result và vòng sau sẽ khác, nên delta toàn bộ user request còn bao gồm **hệ quả của quyết định chọn tool**.

### 9.2. Hai loại phép đo

**Controlled request-shape measurement:** chỉ thay số definitions, giữ messages và call shape cố định. Dùng để đo overhead metadata một cách tương đối.

**End-to-end workload measurement:** để model tự chọn tools theo tình huống thật, đo cả accuracy, retry, latency, số vòng và chi phí. Dùng để quyết định sản phẩm có nên lọc catalog hay không.

Hai con số đều có ích nhưng **không thay thế nhau**. Một danh mục nhỏ có thể giảm tokens ở request đầu nhưng khiến model chọn sai tool, gọi thêm vài lần và **tăng tổng chi phí**.

### 9.3. Attribution theo từng tool

Một tool có description dài 2.000 ký tự, schema có 20 nested properties và nhiều enum values có thể là “heavy hitter”. Dùng bảng:

| Logical tool key | Definition bytes | Estimated tokens | Số lần expose | Tỷ lệ thực sự được gọi |
| --- | ---: | ---: | ---: | ---: |
| `orders:get_order_status` | 620 | 140 | 10.000 | 31% |
| `billing:approve_refund` | 2.900 | 690 | 10.000 | 0,4% |
| `catalog:search_products` | 890 | 205 | 10.000 | 22% |

Số liệu **giả lập**. Nếu `billing:approve_refund` được expose cho mọi user request nhưng hầu như không được gọi, nó là ứng viên **lọc theo workflow/quyền** — miễn không làm gián đoạn các thao tác tài chính được phép.

## 10. Kích thước schema, tên tool và description

Một tool definition thường chứa:

~~~json
{
  "name": "get_order_status",
  "description": "Đọc trạng thái một đơn hàng mà người dùng hiện tại được phép xem.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn hàng cần tra cứu."
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
~~~

Trường `inputSchema` trên là **metadata MCP được đơn giản hóa**; provider-native serialization có thể đổi tên, thêm wrappers hoặc loại fields không hỗ trợ. Các phần tăng token gồm tên công cụ dài, descriptions, property descriptions, nested schemas, long enums và examples.

### 10.1. Tối ưu mà không làm mất semantics

Nên:

- Dùng tên cụ thể, ít nhập nhằng, có khả năng phân biệt trong multi-server catalog.
- Giữ descriptions **ngắn nhưng nêu rõ mục đích, giới hạn và side effect**.
- Giảm những câu giải thích lặp lại giữa nhiều property descriptions.
- Không nhét toàn bộ API reference hoặc tài liệu dài vào tool description; dùng MCP resources hoặc app documentation phù hợp khi cần.
- Dùng schema phù hợp, không thêm properties không cần.
- Nhóm các variants có cùng hợp đồng nếu điều đó giảm độ phức tạp mà không tạo một “mega-tool” mơ hồ.

Không nên:

- Xóa `required` hoặc ràng buộc kiểu dữ liệu chỉ để tiết kiệm vài tokens.
- Đổi mọi tool thành một `execute(action, payload)` chung khiến model khó chọn đúng và làm rộng bề mặt bảo mật.
- Bỏ cảnh báo side effect/confirmation khiến model vô tình thực hiện hành động nhạy cảm.
- Viết descriptions quá ngắn như “Search”, “Do action” khiến tool selection ambiguity tăng.

### 10.2. Trade-off “ít token nhưng chọn sai nhiều hơn”

| Phương án | Token definitions | Rủi ro |
| --- | --- | --- |
| Descriptions rất dài | Tăng | Chi phí/latency, ngập thông tin |
| Descriptions rất ngắn | Giảm | Model chọn nhầm tool, arguments sai |
| One tool per micro-operation | Tăng số definitions | Decision space quá rộng |
| Một generic execution tool | Có thể giảm | Ambiguity, abuse, mất authorization granularity |
| Domain-specific grouped tools | Vừa phải | Cần thiết kế group/route cẩn thận |
| Relevance-based filtering | Giảm model-visible tools | False negatives nếu router loại tool cần thiết |

Đánh giá **end-to-end accuracy** chứ không chỉ so token count.

## 11. Danh mục lớn ảnh hưởng chất lượng chọn tool ra sao?

Catalog growth có thể tác động theo nhiều hướng:

- **Ambiguity:** nhiều công cụ tên gần nhau, descriptions tương tự.
- **Wrong-tool rate:** model gọi công cụ không phù hợp với ý định.
- **Argument validity:** arguments bị thiếu hoặc sai schema.
- **Over-calling:** model gọi tool không cần thiết hoặc gọi lặp.
- **Reasoning/selection latency:** provider có thể cần xử lý nhiều definitions hơn.
- **Input truncation/budget pressure:** lịch sử và dữ liệu cần thiết bị cạnh tranh ngân sách context.
- **Discoverability:** công cụ hiếm nhưng hữu ích có thể bị “chìm” trong danh mục dài.
- **Security exposure:** công cụ có side effects được đưa đến model rộng hơn cần thiết.

**Đừng mặc định “catalog lớn luôn khiến model chọn sai”**: tác động phụ thuộc model, tên, schema, workflow và prompts. Cần đo xác suất chọn đúng trên dataset có nhãn.

### 11.1. Bộ thước đo chất lượng

| Thước đo | Cách xác định |
| --- | --- |
| `toolSelectionTop1Accuracy` | Tỷ lệ tool đầu tiên đúng theo nhãn |
| `taskCompletionSuccess` | Tỷ lệ hoàn thành yêu cầu đúng nghiệp vụ |
| `invalidArgumentsRate` | Tool calls sai required/type/schema |
| `unnecessaryToolCallRate` | Gọi tool khi không cần |
| `toolCallCountPerUserRequest` | Số calls thực tế cho một yêu cầu |
| `modelInvocationCountPerRequest` | Số vòng gọi model |
| `permissionDenialRate` | Tool calls bị server từ chối do scope/tenant |
| `timeToFinalAnswer` | Tổng thời gian câu trả lời |
| `costPerSuccessfulTask` | Tổng chi phí model cho task thành công |

**Cost per successful task** thường quan trọng hơn cost per invocation. Nếu giảm 20% tokens nhưng tăng 30% số lượt gọi sai, sản phẩm có thể kém hiệu quả hơn.

### 11.2. Chọn metric tránh xung đột mục tiêu

Không tối ưu để model gọi ít tools bằng mọi giá: một câu hỏi cần dữ liệu cập nhật có thể **bắt buộc** gọi MCP resource/tool. Tối ưu “ít calls” không được khuyến khích model **tự đoán** trạng thái đơn hay số dư để giảm tiền.

## 12. Benchmark A/B với catalog 5, 20, 60 tools

Thiết kế **ba cấu hình**:

~~~text
A: relevant-small
  5 tools được chọn theo workflow

B: domain-medium
  20 tools trong nhóm nghiệp vụ liên quan

C: all-approved
  60 tools trong toàn bộ approved catalog
~~~

**Các số 5/20/60 là design của thí nghiệm**, không phải giới hạn cố định của MCP/Spring AI.

### 12.1. Workload có nhãn

Chuẩn bị một tập yêu cầu mẫu, ví dụ:

| Case | Yêu cầu | Tool cần thiết | Điều kiện |
| --- | --- | --- | --- |
| W01 | “Đơn ORD-A-17 tới đâu?” | `get_order_status` | Actor có quyền xem |
| W02 | “Chính sách trả hàng của áo là gì?” | `read_return_policy` | Resource/policy được phép |
| W03 | “Tìm điện thoại dưới mức giá X” | `search_products` | Có điều kiện lọc |
| W04 | “Tạo yêu cầu trả hàng cho ORD-A-17” | `create_return_request` | Phải có confirmation |
| W05 | “Hóa đơn tháng trước ở đâu?” | `list_invoices` | Đúng actor/tenant |
| W06 | “Tôi có thể làm gì trong hệ thống?” | Có thể không cần tool | Tránh gọi tool không cần |

Cho các cấu hình A/B/C **cùng một tập yêu cầu, cùng model version, cùng policy, cùng backend fixture**. Nếu cấu hình A không chứa tool cần thiết cho W05, nó không thể đạt completion bình thường; test phải phân biệt **router retrieval miss** và **model selection error**.

### 12.2. Kiểm soát biến nhiễu

1. Khóa model ID/version và các thông số suy luận có thể cấu hình (temperature/seed nếu provider hỗ trợ).
2. Cố định system instructions và user messages; không đổi template giữa các variants.
3. Dùng cùng tool schemas/handlers cho những tools trùng nhau.
4. Cố định dữ liệu backend, permissions, tenant và response format.
5. Randomize thứ tự chạy variants để tránh bias theo thời gian tải/provider.
6. Ghi prompt cache hit/miss, warm vs cold request.
7. Kiểm logging/observability overhead tương đương.
8. Dùng nhiều runs trên một case vì một số model không hoàn toàn deterministic.
9. Phân biệt timeout/retry do server với latency model.
10. Đánh giá mức ý nghĩa của số đo, không kết luận từ một vài requests.

Không so 5 tools với 60 tools bằng cách chỉ chạy một câu hỏi và nhìn thời gian màn hình: network jitter hoặc model queueing có thể lớn hơn chênh lệch catalog.

### 12.3. Bảng báo cáo benchmark

| Metric | A: 5 | B: 20 | C: 60 |
| --- | ---: | ---: | ---: |
| Median estimated definition tokens | Cần đo | Cần đo | Cần đo |
| Median provider input tokens | Cần đo | Cần đo | Cần đo |
| Cached input token ratio | Cần đo | Cần đo | Cần đo |
| Median model latency | Cần đo | Cần đo | Cần đo |
| p95 end-to-end latency | Cần đo | Cần đo | Cần đo |
| Tool selection accuracy | Cần đo | Cần đo | Cần đo |
| Task completion success | Cần đo | Cần đo | Cần đo |
| Avg tool calls/user request | Cần đo | Cần đo | Cần đo |
| Cost/successful task | Cần đo | Cần đo | Cần đo |

**Không điền số giả vào bảng thực nghiệm để tạo cảm giác đã benchmark.** Một hệ thống mới chưa có dữ liệu nên báo `N/A` và giải thích nguồn chưa sẵn sàng.

## 13. Cách chọn đúng tập tools theo ngữ cảnh

Mục tiêu của selection layer là cung cấp **đúng số công cụ có ích**, không phải ép mọi yêu cầu chỉ có 1–2 tools.

### 13.1. Theo workflow/task

Ví dụ:

~~~text
Workflow "order inquiry":
  get_order_status
  get_shipping_tracking
  read_return_policy
  create_return_request (chỉ khi workflow phù hợp)

Workflow "product search":
  search_products
  get_product_details
  check_stock

Workflow "billing support":
  list_invoices
  get_invoice_status
  submit_billing_dispute
~~~

Đây là **application-level grouping**, không phải tính năng tự động của MCP. Một model request có thể cần nhiều groups; router phải có cơ chế mở rộng có kiểm soát nếu câu hỏi đa mục tiêu.

### 13.2. Selection phải tính đến server và tên tool gốc

Hai MCP Servers có thể cùng công bố `search`. Một alias trong `ChatClient` có thể mang tên `catalog_search`, alias khác `knowledge_search`. Để đo đúng:

~~~text
logical key = (trustedConnectionId, originalToolName)
model-visible alias = unique name known to model
~~~

Đếm tools sau khi alias/collision resolution, không chỉ đếm số names từ `tools/list`. Nếu alias đổi liên tục, catalog fingerprint và prompt cache có thể biến động.

### 13.3. Dynamic per-user/tenant filtering

Một số tools chỉ nên có với nhóm người dùng được phép. Chỉ expose đúng quyền sẽ giảm token cost **và** metadata exposure, nhưng:

- Quyền phải xuất phát từ principal/policy đã xác thực.
- Không lấy `role=admin` từ prompt để quyết định.
- MCP Server vẫn kiểm authorization **ở mỗi `tools/call`**.
- Không cache user-specific tool catalog chung cho nhiều tenants.
- Khi quyền bị thu hồi giữa `tools/list` và `tools/call`, server phải từ chối.

**Client-side filtering là tối ưu/defense-in-depth, không phải security boundary cuối cùng.**

### 13.4. Relevance-based filtering có thể làm mất tool cần thiết

Nếu dùng keyword matching hoặc một “router model” để chọn nhóm tools, cần đo:

- `toolRecall@k`: có đưa tool cần thiết vào tập candidates không?
- `routerLatency` và `routerTokenCost`: chọn lọc cũng tốn tài nguyên.
- False negatives: những yêu cầu không thấy tool cần dùng.
- Fallback/expansion: có cách tải thêm group đúng quyền không?

Một router model riêng có thể tiêu tốn token **nhiều hơn số token tiết kiệm được** nếu catalog vốn nhỏ hoặc yêu cầu đơn giản.

## 14. Progressive discovery và cache catalog

Một cách khác là **không inject toàn bộ catalog ngay đầu hội thoại**:

1. Chỉ cung cấp một tập công cụ cấp cao đã kiểm quyền, hoặc chọn group theo workflow.
2. Khi có nhu cầu được xác minh, ứng dụng nạp/hiển thị tools chi tiết hơn.
3. Sau khi hoàn thành tác vụ, có thể quay về nhóm phù hợp ở lượt tiếp theo.

Đây là **thiết kế điều phối của ứng dụng**, không phải một MCP protocol feature tự động cho model “hỏi mọi công cụ khi cần”. Nếu bạn công bố một meta-tool `discover_tools` cho model, công cụ đó **phải có quyền, schema và output-size limit**, không được cho phép model tự load toàn bộ secret/admin tools.

### 14.1. Caching `tools/list`

MCP Client có thể giảm thời gian discovery bằng cache:

~~~text
cacheKey:
  trustedConnectionId
  serverIdentity/protocolVersion
  principal/tenant scope (nếu danh mục phụ thuộc quyền)
  authorization/capability context

cacheValue:
  tool definitions snapshot
  fetchedAt
  fingerprint/version
~~~

Đây là mô hình key **gợi ý**, không phải định dạng cache của Spring AI starter. Cache cần TTL/invalidation phù hợp. Khi nhận `notifications/tools/list_changed` từ server hỗ trợ capability, client nên refresh `tools/list` theo hợp đồng. Không mặc định notification chứa toàn bộ catalog mới.

### 14.2. Cache không tự giảm model tool tokens

Cache `tools/list` giúp giảm **MCP discovery traffic/latency**, nhưng nếu request tới model vẫn đưa cùng 60 tool definitions vào mỗi lượt thì **input model cost chưa chắc giảm**. Muốn giảm token cost phải thay đổi selection/representation hoặc tận dụng cơ chế prompt cache của provider.

### 14.3. Nguy cơ cache stale

- Server đổi schema của tool nhưng client dùng definition cũ → model tạo arguments không phù hợp.
- Tool bị rút quyền nhưng cache còn hiển thị → model vẫn đề xuất, server phải từ chối.
- Một client dùng metadata từ tenant A ở tenant B → lộ thông tin danh mục.
- Catalog thay đổi liên tục → model prompt prefix không ổn định, cache hit thấp.

Đo **cache hit, staleness và contract mismatch** bên cạnh token tiết kiệm.

## 15. Chi phí của tool results và conversation history

Danh mục công cụ chỉ là **một phần** của context. Một tool `search_products` có thể trả về 100 sản phẩm, mỗi sản phẩm có description dài; khi những results được gửi tới model, input có thể lớn hơn toàn bộ tool definitions.

### 15.1. Đo response budgets

~~~text
Tool "search_products":
  requested limit = 10
  returned items = 10
  response serialized bytes = 6,400
  sanitized text bytes = 4,800
  estimated model-input tokens = measure with tokenizer
~~~

Các số là minh họa. Tối ưu có thể gồm:

- Pagination/limit cho list/search results.
- Trả các fields cần thiết thay vì full database entity.
- Dùng structured output gọn và nhất quán.
- Tóm tắt dữ liệu bằng **một bước đáng tin** khi được phép, tránh tự bịa dữ kiện.
- Không đẩy secrets/PII vào context ngoài nhu cầu.
- Giới hạn `resources/read`/`prompts/get` tương tự khi đưa vào model.

### 15.2. Token saving có thể đến từ dữ liệu đầu ra

Nếu 5 tools được mô tả rất gọn nhưng mỗi tool result trả 50 KB, tối ưu tool definitions chưa phải đòn bẩy lớn. Hãy đo:

\[
\text{EstimatedModelInput} \approx
\text{Instructions}+\text{History}+
\text{ToolDefinitions}+\text{ToolResults}+\text{OtherContext}
\]

Đây là **decomposition mang tính giải thích**, không phải công thức provider billing hoặc một cách đếm token hoàn toàn cộng được khi tokenization có wrappers/cache. Luôn đối chiếu tổng với provider usage.

### 15.3. Số vòng model–tool là biến số quan trọng

Giảm 800 tokens của tool definitions nhưng gây thêm một lượt gọi model 3.000 input + 300 output tokens có thể làm **chi phí tăng**. Cần theo dõi **số model invocations** và **tool call loops** chứ không chỉ kích thước catalog ở vòng đầu.

## 16. Tối ưu hiệu năng không chỉ là giảm token

Các thành phần của end-to-end latency:

~~~text
Total request time
  = app admission/queue
  + MCP discovery (nếu chưa cache)
  + model request 1 latency
  + selected MCP tool(s) latency
  + model request 2...n latency
  + response serialization/network
~~~

Thực tế các bước có thể **song song**, do đó phép cộng là một mô hình tuyến tính giản lược; tracing nên ghi spans và critical path thay vì cộng mù tất cả duration measurements.

### 16.1. Những chỉ số latency cần tách

| Metric | Ý nghĩa |
| --- | --- |
| `mcpToolsListLatency` | Tốc độ discovery |
| `modelRequestLatency` | Thời gian mỗi invocation |
| `timeToFirstToken` (TTFT) | Thời điểm bắt đầu nhận token stream, nếu streaming |
| `toolSelectionTime` | Từ khi model request đến khi tool call được tạo/được phát hiện |
| `mcpToolCallLatency` | Thời gian request tới MCP Server/handler |
| `timeToFinalAnswer` | Thời gian hoàn tất câu trả lời người dùng |
| `catalogSerializationTime` | Thời gian chuyển callbacks/schema thành model definitions |
| `cacheHitRatio` | Mức reuse của catalog/provider cache |

Một danh mục lớn có thể làm tăng prompt preparation/transfer, nhưng latency model còn phụ thuộc queueing tại provider, caching, output tokens, model capabilities và việc tool server đáp ứng. **Không quy kết mọi thay đổi p95 latency cho catalog size** nếu chưa cô lập các biến.

### 16.2. Stream và kết quả hoàn chỉnh

Nếu `ChatClient` dùng streaming:

- TTFT không phải total generation latency.
- Usage có thể chỉ xuất hiện khi stream kết thúc hoặc không có trong một số responses.
- Tool calls có thể xuất hiện dưới dạng streaming events/chunks tùy model API.
- Khi stream bị ngắt, usage chính xác có thể không đủ; ghi unknown thay vì 0.

### 16.3. Concurrency và throughput

Nếu request throughput tăng, giới hạn thread/connection/bulkhead ở MCP Server có thể chi phối latency mạnh hơn tool catalog. Benchmarks phải cố định hoặc ghi **concurrency level**, backend saturation và rate limit status.

## 17. Kế hoạch kiểm chứng thay đổi catalog trong CI

Mục đích: phát hiện khi một PR vô tình làm tool description dài gấp đôi, schema phình to hoặc số callbacks tăng bất ngờ.

### 17.1. Contract-size snapshot

Tạo snapshot giả lập:

~~~json
{
  "catalogVersion": "test-v1",
  "connectionId": "orders",
  "tools": [
    {
      "name": "get_order_status",
      "serializedDefinitionBytes": 620,
      "estimatedTokens": 140
    },
    {
      "name": "create_return_request",
      "serializedDefinitionBytes": 910,
      "estimatedTokens": 212
    }
  ],
  "totalEstimatedTokens": 352,
  "estimatorId": "example-estimator-v1"
}
~~~

Những giá trị là **fixtures giả lập**, không phải số đo chính xác của tools thật. Contract test có thể kiểm:

- Số tool names không trùng.
- JSON Schema hợp lệ và tương thích với clients.
- `serializedDefinitionBytes`/`estimatedTokens` không vượt budget đã review.
- Chênh lệch bất thường so với baseline được yêu cầu giải thích.
- Descriptions quan trọng về quyền/side effects vẫn còn.

### 17.2. Budget cảnh báo thay vì cắt bừa

~~~text
Warning:
  tool catalog estimate increased > 15%

Hard failure:
  client-facing tool schema invalid
  duplicate model-visible aliases
  missing authorization/side-effect metadata required by policy
  serious regression in tool selection correctness
~~~

Ngưỡng 15% chỉ là ví dụ. Nên cho phép thay đổi có chủ đích khi chúng tăng chất lượng/khả năng, không hard-fail mọi PR có thêm tools. Ngược lại, **không bỏ validation/required schema để “đạt chỉ tiêu tokens”**.

### 17.3. Regression test trên workload

Chạy một tập yêu cầu có nhãn với cùng model version, lưu:

- Đúng tool được chọn.
- Arguments hợp lệ.
- Chính xác nghiệp vụ và user-facing answer.
- Model invocations/tool calls trung bình.
- Provider usage/cost (nếu test có API và quyền dùng).
- Definition estimates (luôn có thể đo offline theo estimator).
- p50/p95 latency khi có đủ samples.

Những provider usage tests nên tách khỏi **fast unit suite** vì network, chi phí và độ không xác định; dùng canary/nightly/staging theo chính sách.

## 18. Ma trận kiểm thử quan sát token và catalog

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| C01 | `tools/list` 70 entries nhưng model nhận 6 | Count hai tầng được phân biệt |
| C02 | Tool catalog phân trang | Đếm đủ mọi `nextCursor` |
| C03 | Hai MCP Servers có tool name trùng | Key gồm connection và name gốc |
| C04 | Tool description rất dài | Estimator/size snapshot phát hiện |
| C05 | JSON Schema nested nhiều levels | Không nhầm số tools với token size |
| C06 | Model request không expose tools | Definition tokens estimate = 0 |
| C07 | Model request dùng 2 tool definitions | Đếm đúng 2 representations cuối |
| C08 | Một user request tạo 3 model invocations | Usage tổng bao gồm mọi invocation |
| C09 | Provider response không có usage | Ghi null/unknown, không ghi 0 |
| C10 | Prompt caching hit | Cached usage/rate được tính đúng provider contract |
| C11 | Prompt caching miss | Không áp giả discount |
| C12 | Thay thứ tự/schema descriptions | Fingerprint/caching analysis phát hiện |
| C13 | Tool result dài bất thường | Theo dõi bytes/tokens result riêng |
| C14 | Tool call output JSON error | Không coi là thành công chỉ vì HTTP 200 |
| C15 | Model chọn tool sai | Workload evaluation ghi wrong-tool |
| C16 | Router lọc mất tool cần thiết | Recall/missing-tool regression |
| C17 | Router model tốn tokens | Tính thêm router cost/latency |
| C18 | A/B 5/20/60 tools | Cùng model/config/workload và repeat |
| C19 | Multi-turn tool loop | Không double count provider input usage |
| C20 | Một model stream bị cắt | Usage incomplete, không tạo success giả |
| C21 | Concurrency tăng | Tách queue/network effects khỏi catalog |
| C22 | Backend MCP chậm | Tool latency được ghi riêng |
| C23 | Catalog thay sau `tools/list_changed` | Client refresh khi capability hỗ trợ |
| C24 | Tool quyền riêng của tenant A | Không expose metadata cho B trái quyền |
| C25 | Client filtered catalog nhưng raw `tools/call` bị gọi | MCP Server vẫn authorization |
| C26 | Alias khác nhau của cùng tool | Attribution gắn logical tool key |
| C27 | Negative/zero/overflow token counter | Estimator fail có kiểm soát |
| C28 | Unicode và JSON escapes | Byte size khác token estimate rõ ràng |
| C29 | No-op schema PR tăng tokens | CI warning/regression được tạo |
| C30 | Metrics tags chứa userId/orderId | Test policy ngăn high-cardinality/PII |
| C31 | Cache dùng chung tenants | Test phát hiện cross-tenant leak |
| C32 | Catalog giảm tokens nhưng selection accuracy giảm | Không approve chỉ vì cost |
| C33 | Giá provider thay đổi | Pricing được version/time-scope rõ |
| C34 | Provider usage thiếu cached/reasoning details | Không tự suy có các trường đó |
| C35 | Tools trả media/resources | Không ép text tokenizer cho mọi payload |
| C36 | Request dùng nhiều model/providers | Price/usage theo provider/model riêng |
| C37 | Breaker OPEN làm model không gọi tool | Report degraded outcome và cost, không tính task success |
| C38 | Lỗi timeout phát sinh retry | Aggregate attempts/calls, không chỉ invocation đầu |
| C39 | Một tool bị loại khỏi catalog nhưng cần cho workflow | Coverage test fail rõ |
| C40 | Descriptions rút gọn làm mất side-effect warning | Security/contract test fail |

### 18.1. Test unit và integration nên phân tầng

**Unit:** estimator, byte size, snapshot/fingerprint, selector rules, false-negative budgets, custom cost calculation.

**Contract:** MCP catalog parser/schema, model tool representation, alias uniqueness, list changed refresh, tool result format.

**Integration:** Spring AI `ChatClient` + MCP Client + model stub/provider fixture để kiểm usage events và routing.

**Performance evaluation:** real provider workload hoặc staging model với nhiều repetitions để đo accuracy/cost/latency và cached behavior.

**Security:** actor/tenant scoping, no secrets in tool definitions/logs, authorization vẫn ở MCP Server, no unsafe fallback.

Test pure Java không chứng minh provider tính token đúng như estimator; provider usage test lại không chứng minh per-tool attribution nếu SDK không cung cấp số liệu chi tiết.

## 19. Bài thực hành: đo catalog 5, 20 và 60 công cụ

**Bài toán:** ứng dụng `support-assistant` dùng Spring AI MCP Client/ChatClient kết nối ba MCP Servers mẫu. Xây pipeline đo token và độ trễ, thực nghiệm ba variants catalog và đề xuất cách giảm chi phí mà không giảm chất lượng.

### Bước 1. Tạo catalog fixture

Tạo tập **công cụ giả lập nhưng có schema thực tế**:

~~~text
Group A: orders (5 tools)
  get_order_status
  get_shipping_tracking
  read_return_policy
  create_return_request
  list_customer_orders

Group B: catalog (+15 tools)
  search_products, get_product_details, check_stock, ...

Group C: extended approved operations (+40 tools)
  support, billing, reports, compliance, ...
~~~

Các nhóm cần có **tên/mô tả/schema ổn định** qua A/B/C. Đừng tạo 60 aliases vô nghĩa kiểu `tool1`/`tool2`; benchmark tool selection trên metadata không có ý nghĩa sẽ đánh giá sai mô hình.

### Bước 2. Kết nối MCP Server test

- Chọn một hoặc nhiều server fixtures qua **STDIO hoặc Streamable HTTP**.
- Chạy `initialize`, `tools/list` và kiểm danh mục.
- Ghi số discovered entries và bytes của `tools/list`.
- Thực hiện pagination nếu có và xác minh caching/refresh.
- Dùng dữ liệu giả, không gọi production APIs có side effects.

### Bước 3. Instrument model-visible tools

Trước mỗi model invocation, lấy snapshot **những callbacks thực sự được gửi đến provider**. Ghi:

~~~text
traceId
modelInvocationId
strategy = small / medium / full
modelVisibleToolCount
serializedDefinitionBytes
estimatedToolDefinitionTokens
catalogFingerprint
estimatorId
~~~

Không log raw schema nếu metadata chứa dữ liệu nội bộ không được phép; dùng hash/count/aggregates.

### Bước 4. Thu usage thật nếu model/provider hỗ trợ

Tại model call boundary, ghi usage metadata:

~~~text
providerInputTokens
providerOutputTokens
cachedInputRead/WriteTokens (nếu có)
reasoning/outputDetailsTokens (nếu có)
modelRequestLatency
timeToFirstToken (nếu streaming)
usageReported / usageComplete
~~~

Nếu chỉ dùng stub model, ghi **N/A provider usage** và vẫn kiểm instrumentation/estimator đúng. **Không bịa usage** từ model stub.

### Bước 5. Đánh giá workload

Dùng ít nhất các nhóm yêu cầu:

- Order status và shipment tracking.
- Product search, product details.
- Refund/return policy và tác vụ ghi cần confirmation.
- Billing/invoice lookup.
- Câu hỏi không cần công cụ.
- Câu hỏi đa bước cần 2–3 tools khác nhau.

Đặt nhãn ground truth cho tool cần thiết và expected business outcome, không đánh giá chỉ dựa trên việc model đã gọi một tool hay chưa.

### Bước 6. Chạy ba variants

~~~text
Variant A = 5 relevant tools
Variant B = 20 domain tools
Variant C = 60 approved tools

For each variant:
  same tasks, model/config, user/tenant, backend fixture
  repeat with randomized execution order
  record warm/cold cache separately
  measure all model invocations and MCP calls
  compute cost from actual provider billing categories
  evaluate selection and completion accuracy
~~~

Nếu Variant A thiếu công cụ cho một case, đó là **coverage limitation**; không được bỏ case ra khỏi thống kê một cách âm thầm để làm A đẹp hơn.

### Bước 7. Tìm nguyên nhân của chênh lệch

Phân rã:

1. Tool definition token estimate và kích thước schemas.
2. Provider input/output usage thật.
3. Số model invocations và tool calls thực.
4. Tool result bytes/tokens.
5. Cached/uncached input ratio.
6. Model request latency và MCP latency.
7. Router overhead nếu dùng selection layer.
8. Task completion, sai tool/sai arguments và side effects.

Chỉ kết luận “catalog nhỏ tốt hơn” khi đạt mục tiêu **chi phí + chất lượng + latency + quyền truy cập**, không dựa một metric duy nhất.

### Bước 8. Thử một tối ưu có kiểm soát

Chọn một trong các thay đổi:

- Chỉ expose 5–8 tools theo workflow đã xác định.
- Rút gọn descriptions bị lặp.
- Tách tool `export_report` khỏi requests tra cứu thường ngày.
- Giảm fields trong `CallToolResult` trả về model.
- Cache `tools/list` nhưng vẫn kiểm schema refresh.

Chạy lại cùng benchmark; giữ baseline để so sánh và ghi trade-offs.

### Bước 9. Báo cáo kết quả

| Tiêu chí | Bằng chứng |
| --- | --- |
| Phiên bản Spring AI/MCP Java SDK/model | Version đã khóa |
| MCP discovered vs model-visible | Count hai tầng rõ ràng |
| Tool definition bytes/token estimate | Estimator ID và snapshots |
| Provider input/output/cached usage | Nguồn metadata hoặc N/A rõ ràng |
| Chi phí USD | Dựa trên pricing table có version/time |
| p50/p95 latency | Số mẫu và môi trường thử |
| Tool selection accuracy | Ground-truth labeled workload |
| Task completion success | Correct business outcome |
| Attempts và tool results | Không bỏ sót multi-turn cost |
| Security/authorization | Không lộ tool metadata/tenant trái quyền |
| Kết luận tối ưu | Savings và trade-offs minh bạch |

**Tiêu chí hoàn thành:** bạn chứng minh bằng số liệu rằng catalog nào thực sự được gửi tới model, bao nhiêu input/output usage được provider ghi nhận, chi phí/token estimate khác nhau thế nào giữa các variants, ảnh hưởng đến lựa chọn tools/độ trễ ra sao và tối ưu nào cải thiện **cost per successful task** mà không làm mất quyền hoặc sai hợp đồng.

## 20. Những lỗi đo lường và tối ưu thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| “Có 100 MCP tools nên model chắc nhận 100” | Đếm `tools/list` thay vì model-visible definitions | Instrument request thực |
| “tools/list tốn 10.000 model tokens” | Nhầm network metadata với model input | Tách discovery bytes và provider usage |
| Estimate bằng `chars/4` được coi chính xác | Không có tokenizer/provider wrapper | Dùng model-specific estimator + đo delta |
| Provider input usage bị cộng thêm estimate | Double count definition tokens | Dùng estimate cho attribution, không cộng lại |
| Bảng giá sai vì thiếu cache | Dùng một rate cho mọi category | Áp giá theo usage category/provider |
| Usage missing được ghi 0 | SDK stream không trả metadata | Ghi null/unknown riêng |
| Chi phí giảm nhưng tổng tiền tăng | Model phải gọi thêm rounds/tools | Đo cost/user request và cost/successful task |
| TTFT giảm nhưng task chậm hơn | Tool server/result latency tăng | Đo critical path end-to-end |
| 5 tools có token cao hơn 20 tools | 5 schemas/descriptions quá dài | Đo bytes/tokens từng definition |
| Metrics có rất nhiều series | Tag userId/orderId/traceId | Low-cardinality tags, logs/traces cho IDs |
| Cache dùng chung các tenants | Cache key không có scope | Actor/tenant isolation và TTL |
| Sau `tools/list_changed` model vẫn dùng schema cũ | Cache không refresh | Invalidate/reload theo capability |
| Catalog lọc sai tool | Router false negatives | Tool recall/coverage tests |
| Tên tool trùng nhau gây sai kết luận | Attribution chỉ theo tool name | Logical key connection + original name |
| Bỏ metadata side effects để giảm token | Ưu tiên cost hơn an toàn | Giữ validation, confirmation, policy |
| Một model request ≠ một user request | Tool loop tạo thêm model calls | Aggregate theo trace/request |
| `isError:true` vẫn được xem là success | Chỉ đo HTTP/model request success | Ghi business outcome đúng |
| Benchmark một lần đã kết luận | Jitter, caching, model stochasticity | Repeat/randomize/report uncertainty |
| “YAML metric” chưa có hiệu lực | Custom config không được wire | Instrumentation/integration test |
| Cache catalog giảm discovery nhưng input không giảm | Vẫn gửi toàn tool definitions | Tool filtering/provider caching |

### 20.1. Chẩn đoán nhanh trước khi tối ưu

~~~text
1. Có bao nhiêu tools được MCP discovery trả về?
2. Bao nhiêu tools được đăng ký và bao nhiêu được gửi tới model?
3. Tool definitions thực tế có schema/description dài thế nào?
4. Provider input/output/cached usage có đầy đủ không?
5. Một user request có mấy model invocations và MCP calls?
6. Tool results và conversation history dài bao nhiêu?
7. Chi phí chính nằm ở provider hay MCP backend?
8. Router/filter có làm thiếu tool cần thiết không?
9. Có thể giảm tokens mà vẫn giữ task accuracy, auth và safety?
10. Benchmark sau thay đổi có đo đúng workload và mô hình phiên bản không?
~~~

Nếu câu trả lời cho các bước 1–5 chưa rõ, ưu tiên **thêm quan sát đúng** trước khi cắt descriptions hoặc thay đổi catalog.

## 21. Tổng kết

- **MCP `tools/list` và tool definitions đưa vào model là hai tầng khác nhau.** Chỉ phần thực sự truyền tới model mới liên quan trực tiếp đến input usage của model invocation.
- **Đừng dùng số tools làm đại diện cho token cost**; descriptions, JSON Schema, nested properties và provider-native representation tạo khác biệt lớn.
- **Provider usage metadata** là cơ sở tốt nhất cho tổng tokens/cost, còn **token estimate của tool definitions** là công cụ attribution cần hiệu chỉnh.
- Một user request có thể có **nhiều model invocations**; tránh cộng estimate vào input usage đã chứa tool definitions và tránh bỏ sót các vòng tool calling.
- **Cached/uncached/reasoning/output categories** phụ thuộc provider; khi không có usage phải ghi unknown, không ghi 0.
- **Chi phí token, độ trễ và chất lượng chọn tool** phải được đánh giá cùng nhau. Một catalog ngắn hơn vẫn có thể tệ hơn nếu làm sai tool hoặc tăng tool loops.
- **Theo dõi discovered, registered và model-visible tool counts riêng**, cùng bytes/tokens estimate, fingerprint, selector strategy và latency.
- **Benchmark A/B** phải giữ nguyên model/config/workload/backend và ghi cache effects, số mẫu, accuracy, cost per successful task.
- **Lọc theo workflow, quyền và relevance** có thể giảm chi phí, nhưng client filtering không thay server-side authorization.
- Cache `tools/list` giúp giảm discovery overhead, **không tự giảm model input tokens** nếu vẫn expose cùng definitions.
- Tối ưu tool descriptions/schema nhưng **không cắt validation, ranh giới quyền hoặc thông tin về side effects**.
- Đo **tool results, history, số vòng model, concurrency và backend latency** trước khi quy mọi chi phí/độ trễ cho tool catalog.
- Với observability, dùng metrics low-cardinality, traces có correlation ID và redaction; không đưa raw prompts, secrets, tenant data vào tags/logs.
- Quyết định tối ưu tốt nhất là quyết định cải thiện **chi phí cho một tác vụ hoàn thành đúng, an toàn và đúng thời hạn**, không chỉ giảm số token trên một lượt gọi.

**Tài liệu tham khảo để đối chiếu theo phiên bản:** MCP Specification (Tools, Transports, Lifecycle) — https://modelcontextprotocol.io/specification; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html; Spring AI Observability — https://docs.spring.io/spring-ai/reference/observability/index.html; Spring AI ChatClient — https://docs.spring.io/spring-ai/reference/api/chatclient.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Micrometer Observation — https://docs.micrometer.io/micrometer/reference/observation.html; OpenTelemetry semantic conventions — https://opentelemetry.io/docs/specs/semconv/; JUnit 5 — https://junit.org/junit5/docs/current/user-guide/. Mỗi ví dụ API, usage field và metric name cần được xác minh với Spring AI, MCP Java SDK, provider/model và hệ thống billing đang chạy.
