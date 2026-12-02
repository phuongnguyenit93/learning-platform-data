# Giới hạn số vòng gọi công cụ và ngân sách một yêu cầu hội thoại

> **Chương:** Tích hợp công cụ MCP với Spring AI ChatClient  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Thiết kế và cưỡng chế **ngân sách tài nguyên cho một yêu cầu hội thoại** khi `ChatClient` gọi các công cụ từ MCP Servers: giới hạn số lần hỏi mô hình, số tool calls, thời gian, token, chi phí, số tác vụ đồng thời và kích thước dữ liệu. Các ví dụ đối chiếu cách quản lý vòng lặp bằng `ToolCallingAdvisor`/`ToolCallingManager` trong Spring AI 2.x với MCP Client timeout và chính sách nghiệp vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **model rounds**, **tool-call count**, **remote attempts**, **turns**, **token usage**, **deadline** và **concurrency** — các đại lượng không thể thay thế nhau.
2. Mô tả vòng lặp `ChatClient → model → ToolCallingAdvisor → MCP ToolCallback → MCP Server → model` và xác định vị trí phải cưỡng chế ngân sách.
3. Dùng giới hạn `max-calls-per-tool` và `max-total-tool-calls` của `ToolCallingManager` theo phiên bản Spring AI hỗ trợ, đồng thời hiểu hai chế độ khi vượt hạn mức.
4. Thiết kế **giới hạn số vòng model**, **wall-clock deadline** và **token/cost budget** bằng lớp điều phối hoặc advisor tùy biến, không dựa vào lời nhắc “đừng gọi quá nhiều”.
5. Phân biệt timeout của từng yêu cầu MCP, thời gian kết nối HTTP, timeout cho toàn lời gọi và thời gian chờ tổng của hội thoại.
6. Kiểm soát thao tác ghi, thực thi song song, retry, cancellation, xác thực và chi phí dữ liệu từ nhiều MCP Servers.
7. Đo lường và kiểm thử một hội thoại nhiều vòng, đặc biệt khi mô hình liên tục đòi gọi tool hoặc backend trả lỗi.

## 1. Vì sao vòng gọi công cụ cần ngân sách?

Xét yêu cầu:

> “Kiểm tra đơn DH-42, nếu hàng đang giao thì giải thích chính sách giao hàng và cho biết tôi cần làm gì.”

Ứng dụng kết nối hai MCP Servers:

- `orders-mcp`: công bố `get_order_status` và `search_orders`.
- `policy-mcp`: công bố `get_shipping_policy` và `search_policy`.

Một lượt trả lời có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as ChatClient
    participant L as LLM
    participant A as ToolCallingAdvisor
    participant M as MCP Server(s)
    U->>H: Trạng thái DH-42 và chính sách giao hàng?
    H->>A: Bắt đầu request
    A->>L: Model round 1 + tool definitions
    L-->>A: tools: get_order_status, get_shipping_policy
    A->>M: MCP tools/call (2 calls)
    M-->>A: Kết quả hai tools
    A->>L: Model round 2 + tool results
    L-->>A: Gọi search_policy lần nữa
    A->>M: MCP tools/call (1 call)
    M-->>A: Đoạn chính sách
    A->>L: Model round 3
    L-->>A: Câu trả lời cuối (không gọi thêm tool)
    A-->>H: Final response
    H-->>U: Trả lời dựa trên dữ liệu
```

Trong ví dụ này có **3 lần gọi mô hình**, **3 tool calls** trong **2 đợt model đề nghị tools** và **1 yêu cầu người dùng**. Nếu model tiếp tục tìm cùng chính sách sau mỗi vòng, số lần gọi và chi phí có thể tăng không kiểm soát.

Không chỉ phí token: một tool có thể đọc cơ sở dữ liệu, sử dụng API tính tiền theo lượt, giữ kết nối mạng, chạy truy vấn chậm hoặc thực hiện thao tác có tác dụng phụ. Vì vậy cần một **ngân sách cưỡng chế ở tầng ứng dụng** trước khi cho phép một yêu cầu mới.

## 2. Định nghĩa chính xác: vòng, lần gọi và lượt hội thoại

| Đại lượng | Đếm điều gì? | Ví dụ | Dễ nhầm với |
|---|---|---|---|
| **User turn** | Một lượt người dùng yêu cầu ứng dụng trả lời | “Kiểm tra DH-42” | Một cuộc hội thoại nhiều lượt |
| **Model round / LLM call** | Một lần request tới model provider | Model cần hỏi lại sau tool result | Một tool call |
| **Tool-call batch** | Một phản hồi model chứa một hoặc nhiều đề nghị gọi tool | Model trả hai tool calls cùng lúc | Số tools trong batch |
| **Logical tool call** | Một tool invocation do model/runtime chấp thuận | `get_order_status(DH-42)` | Số HTTP retry |
| **Remote attempt** | Một lần thực gửi yêu cầu tới MCP Server/backend | Retry cùng tool sau timeout | Logical tool call |
| **Token usage** | Input/output tokens được provider tính hoặc ứng dụng ước lượng | 3.000 input + 500 output | Số ký tự response |
| **Elapsed time** | Thời gian thực từ bắt đầu tới kết thúc request | 12 giây | Tổng thời gian của tất cả calls |
| **Cost** | Chi phí model, MCP tools và dịch vụ phụ trợ | LLM + API tìm kiếm trả phí | Token usage thuần túy |
| **Concurrency** | Số tác vụ/model/tools đang chạy đồng thời | 4 calls in-flight | Tổng số calls đã chạy |

### 2.1. Vì sao một vòng không bằng một tool call?

Một model round có thể trả **0, 1 hoặc nhiều tool calls**. Nếu cấu hình “tối đa 3 vòng” nhưng model phát 5 tools trong một response, chỉ đếm vòng **không ngăn được 5 lời gọi**. Ngược lại, giới hạn tối đa 5 tool calls **không ngăn** model thực hiện thêm các round không có kết quả hữu ích nếu điều phối cho phép.

Ví dụ:

```text
Yêu cầu A:
  round 1 → get_order_status + get_shipping_policy + search_policy
  round 2 → câu trả lời cuối
=> 2 model rounds, 3 logical tool calls, có thể 3 remote attempts.

Yêu cầu B:
  round 1 → search_policy
  round 2 → search_policy
  round 3 → search_policy
  round 4 → câu trả lời cuối
=> 4 model rounds, 3 logical tool calls.

Yêu cầu C:
  round 1 → không tool, trả lời ngay
=> 1 model round, 0 tool calls.
```

Cần phân biệt **giới hạn per-turn** của framework với **ngân sách per-request** của ứng dụng. Một HTTP request có thể bao gồm nhiều model rounds, và một luồng có xác nhận từ người dùng có thể tạm dừng rồi tiếp tục thành request mới. Chính sách phải xác định ngân sách nào được giữ lại qua bước tiếp tục, để không bị reset ngoài ý muốn.

## 3. Bản đồ ngân sách cho một yêu cầu hội thoại

Một thiết kế thực tế có nhiều lớp giới hạn:

```mermaid
flowchart TD
    R["Inbound chat request"] --> B["ConversationBudget<br/>deadline + tokens + cost + rounds"]
    B --> C["ChatClient / ToolCallingAdvisor"]
    C --> L["ChatModel: model calls"]
    L -->|"tool calls"| G["ToolCallingManager<br/>total/per-tool caps"]
    G --> P["Policy gate<br/>identity + confirmation + quota"]
    P --> M["MCP Client<br/>request timeout"]
    M --> S["MCP Server<br/>ACL + backend timeout + rate limit"]
    S --> P
    P --> C
    C --> O["Final response / budget exhausted"]
```

| Tầng | Nên kiểm soát | Cái mà tầng này **không** tự bảo đảm |
|---|---|---|
| Inbound API/gateway | Xác thực, hạn ngạch user, total request deadline, payload size | Số round model bên trong |
| `ChatClient` / `ToolCallingAdvisor` | Số model rounds, history, dừng trước model call tiếp theo | Quyền đọc một bản ghi ở MCP Server |
| `ToolCallingManager` | Tổng số logical tool calls và số lần gọi từng tool trong turn | Token budget hoặc thời gian của cả hội thoại |
| `ToolCallback` / policy wrapper | Allowlist, per-tool timeout, arguments, quota/cost | Kết nối mạng đã được abort thật khi bị cancel |
| MCP Client transport | Request timeout, connect timeout, lifecycle và retry có kiểm soát | Thời gian model/provider hoặc tổng request |
| MCP Server/backend | Authorization, rate limit, transaction, deadline backend | Ngân sách của các model calls ở host |

**Không tồn tại một thuộc tính cấu hình đơn lẻ có thể khống chế tất cả những yếu tố trên.** Một thiết kế tốt thường kết hợp **hard limits ở runtime** và **soft guidance cho model**.

## 4. Ví dụ ngân sách thực hành

Giả sử SLA của `support-assistant` yêu cầu trả lời phần lớn yêu cầu trong 15 giây. Nhóm đặt ngân sách **minh họa**, không phải default của Spring AI:

| Hạng mục | Giới hạn ví dụ | Khi chạm ngưỡng |
|---|---:|---|
| Tổng thời gian mỗi request | 15 giây | Ngừng khởi tạo công việc mới và báo chưa hoàn tất |
| LLM rounds | 3 | Không gửi thêm round tới model |
| Tổng logical tool calls | 5 | Không thực thi tool tiếp theo |
| `search_policy` | 2 calls/turn | Không tìm lại cùng chủ đề quá hai lần |
| `get_order_status` | 1 call/turn | Không đọc lại liên tục trong cùng turn |
| Tool calls đồng thời | 2 | Chờ slot có deadline hoặc từ chối |
| MCP request timeout | 3 giây/lần | Báo lỗi tạm thời hoặc retry có kiểm soát |
| Input + output tokens (ước lượng) | 8.000 | Không gửi thêm prompt vượt budget |
| Tool result đưa vào model | 8 KiB/tool | Rút gọn hoặc từ chối dữ liệu quá lớn |
| Chi phí suy tính | Theo pricing/billing của provider | Không cho phép request tiếp theo nếu vượt quota |

Các số nên được đo và hiệu chỉnh từ sản phẩm thật: p95/p99 latency, độ phức tạp câu hỏi, giá model, số MCP Servers và ngân sách người dùng. Không nên đặt một “ngưỡng mặc định chung” cho mọi loại yêu cầu.

### 4.1. Dành ngân sách cho câu trả lời cuối

Nếu có 15 giây mà một tool bắt đầu lúc đã qua giây thứ 14, rất khó còn đủ thời gian để model diễn giải kết quả. Nên **dành headroom** cho final model round và cho việc trả HTTP response:

```text
totalDeadline = 15s
reservedFinalAnswer = 3s
usableForDiscoveryAndTools <= 12s
```

Đây là chính sách minh họa. Khi thời gian còn lại thấp hơn ngưỡng an toàn, host có thể ngừng cho gọi tool mới và trả thông báo giới hạn, hoặc tạo câu trả lời ngắn từ các dữ liệu đã xác minh nếu còn đủ ngân sách.

## 5. Vòng gọi công cụ của Spring AI khác nhau theo phiên bản

### 5.1. Spring AI 2.x: `ToolCallingAdvisor` điều phối vòng lặp

Trong tài liệu Spring AI 2.0/2.1, `ChatClient` dùng **`ToolCallingAdvisor`**, được đăng ký tự động trong `DefaultChatClient`, để:

1. Gửi prompt + tool definitions tới model.
2. Nhận một model response; xem có tool calls hay không.
3. Giao các calls cho `ToolCallingManager`.
4. Bổ sung tool results vào conversation history.
5. Gửi model round tiếp theo.
6. Dừng khi model trả câu trả lời không có tool calls, có `returnDirect`, có yêu cầu xác nhận, hoặc một chính sách/ngoại lệ kết thúc.

Ví dụ wiring MCP provider:

```java
// Spring AI 2.x: bean provider do MCP Client starter tạo.
// mcpTools có kiểu ToolCallbackProvider phù hợp với starter.
@Bean
ChatClient supportChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpTools
) {
    return builder
            .defaultTools(mcpTools)
            .build();
}
```

**Lưu ý:** Một số phiên bản cũ có API `defaultToolCallbacks(...)` hoặc cách cấp callback khác. Dùng chữ ký đúng BOM thực tế. Việc MCP Client starter tạo `ToolCallbackProvider` không có nghĩa nó tự gắn vào **mọi** `ChatClient`.

### 5.2. Spring AI 1.x: không copy nguyên cú pháp của 2.x

Ở Spring AI 1.x, nhiều model providers thực thi tool loop bên trong `ChatModel` qua `ToolCallingManager`; tùy bản có `ToolCallAdvisor` hoặc cơ chế tự điều khiển. Cờ `internalToolExecutionEnabled` từng tồn tại nhưng **đã bị loại bỏ ở Spring AI 2.0**.

Nếu ứng dụng dựa trên 1.x, phải dùng tài liệu/upgrade notes đúng nhánh, không sao chép `ToolCallingAdvisor`, properties hoặc builder của 2.1 vào project cũ mà chưa nâng cấp.

### 5.3. Khác biệt API không thay đổi yêu cầu an toàn

Dù loop chạy bên trong `ChatModel`, trong `ToolCallingAdvisor` hay trong một orchestrator do bạn viết, vẫn phải cưỡng chế **giới hạn thực thi**, không chỉ thêm câu vào prompt như:

> “Hãy gọi nhiều nhất ba công cụ.”

Câu nhắc đó chỉ là **hướng dẫn mềm**; mô hình có thể không tuân thủ hoặc một client khác có thể gọi MCP Server trực tiếp.

## 6. Giới hạn tool calls có sẵn trong Spring AI 2.1

Tài liệu Spring AI 2.1 giới thiệu **`DefaultToolCallingManager`** với các giới hạn theo **một turn**:

- `maxCallsPerTool`: số lần một tool cụ thể có thể được thực thi.
- `maxTotalToolCalls`: tổng số calls được phép cho tất cả tools.
- `onLimitExceeded`: hành vi khi vượt hạn mức.
- Tùy chọn loại trừ **per-tool limit** cho một tool — cần cân nhắc rất kỹ.

Theo tài liệu Spring AI 2.1, default của manager là **40 calls/tool/turn** và **150 calls tổng/turn**. Đây là **mặc định của nhánh tài liệu đó**, không phải giá trị của MCP protocol, không phải bảo đảm của mọi Spring AI version và **không đồng nghĩa 40 model rounds**.

### 6.1. Cấu hình bằng Spring Boot

Ví dụ chính sách chặt hơn cho ứng dụng hỗ trợ khách hàng:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 3
        max-calls-per-tool:
          search_policy: 2
          get_order_status: 1
        max-total-tool-calls: 5
        on-limit-exceeded: THROW
```

Đây là các properties theo tài liệu **Spring AI 2.1**. Ý nghĩa:

- Mỗi tool chưa có override được gọi tối đa **3 lần** trong một turn.
- `search_policy` tối đa **2 lần**.
- `get_order_status` tối đa **1 lần**.
- Mọi tool cộng lại tối đa **5 calls**.
- `THROW` chọn cơ chế kết thúc khi phát hiện vi phạm thay vì tạo tool error để model tiếp tục.

Không thêm `max-calls-per-tool.*` trong các nhánh Spring AI chưa hỗ trợ rồi mặc định rằng đã có giới hạn. Kiểm chứng việc binding properties và test giới hạn thật.

**Chú ý với các MCP servers:** Tool name có thể bị adapter thêm prefix hoặc alias khi hợp nhất nhiều nguồn. Override phải khớp với **tên callback thực sự gửi cho model**. Nếu tên thực tế là `orders_get_order_status`, cấu hình cho `get_order_status` sẽ không giới hạn tool đó theo kỳ vọng.

### 6.2. Cấu hình qua Java builder

Trong nhánh hỗ trợ API tương ứng:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(3)
        .maxCallsPerTool("search_policy", 2)
        .maxCallsPerTool("get_order_status", 1)
        .maxTotalToolCalls(5)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(toolCallingManager)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(mcpToolCallbackProvider)
        .defaultAdvisors(toolCallingAdvisor)
        .build();
```

Đây là **minh họa Spring AI 2.1**; imports và cách tạo bean trong một Spring Boot auto-configured app cần đối chiếu phiên bản. Khi đăng ký một `ToolCallingAdvisor` tùy chỉnh, **không** đồng thời gắn thêm một tool advisor thứ hai. `DefaultChatClient` của 2.x yêu cầu **chính xác một `ToolAdvisor`** trong chain để tránh gọi tool lặp.

### 6.3. Per-tool và total limit hoạt động đồng thời

Giả sử maxTotal=5, `search_policy`=2, `get_order_status`=1:

```text
1) get_order_status      → đã dùng 1/1
2) search_policy         → đã dùng 1/2
3) search_policy         → đã dùng 2/2
4) get_shipping_policy   → đã dùng 1/3 (default)
5) search_orders         → đã dùng 1/3 (default)
6) search_policy         → VI PHẠM cả per-tool lẫn total
```

Không nên cộng các giới hạn per-tool rồi cho rằng chúng thay thế maxTotal. Tổng budget là một ràng buộc độc lập. Với một batch gồm nhiều tool calls, bộ đếm phải tính **từng tool trong batch**, không đếm cả batch là 1.

### 6.4. Bộ đếm thuộc turn, không phải trạng thái toàn cục của bean

Tài liệu Spring AI 2.1 mô tả limit counting dựa trên `ToolResponseMessage` kể từ `UserMessage` gần nhất. Manager không giữ một bộ đếm mutable dùng chung trên singleton; nó tính từ lịch sử của turn hiện tại. Vì vậy một instance manager có thể được chia sẻ giữa các requests mà không tự trộn counters.

**Hệ quả:** Nếu ứng dụng muốn quota theo **ngày**, **tenant**, **người dùng** hoặc một workflow chạy qua **nhiều turns**, phải bổ sung bộ đếm ở tầng dịch vụ/quota store. Per-turn limits không tự thay cho monthly billing limits.

## 7. Điều gì xảy ra khi vượt giới hạn?

Hai hành vi được Spring AI 2.1 hỗ trợ:

| `onLimitExceeded` | Cơ chế | Khi nên dùng |
|---|---|---|
| `THROW` | Manager phát `ToolCallLimitExceededException`. `ToolCallingAdvisor` bắt và kết thúc loop bằng một response mang finish reason riêng, giữ metadata về các calls đã hoàn tất trong batch. | **Hard stop** cho câu hỏi có budget chặt |
| `RETURN_ERROR_RESPONSE` | Bỏ qua call vượt hạn mức, tạo tool error response đưa lại cho model; model có thể tiếp tục một round khác. | Khi muốn model diễn giải giới hạn và tự chọn lối xử lý, **nhưng** phải có thêm trần model rounds/time |

Trong `THROW`, **không mặc định** ứng dụng phía ngoài luôn nhận một Java exception ném xuyên ra controller. Khi đi qua `ToolCallingAdvisor`, vi phạm được biểu diễn thành **terminal ChatResponse** với `finishReason` đặc biệt; handler nên nhận diện kết quả kết thúc do giới hạn để không coi đó là đáp án nghiệp vụ thành công. Trong đường gọi trực tiếp `ToolCallingManager`, exception có thể được ném cho caller quản lý.

Ở `RETURN_ERROR_RESPONSE`, **không có đảm bảo loop dừng ngay**: model có thể thử tool khác hoặc tiếp tục đề nghị chính tool vừa hết quota. Vì vậy cấu hình này chỉ nên dùng khi còn một giới hạn độc lập cho số model rounds và deadline.

### 7.1. Không làm mất kết quả đã thực hiện

Nếu model yêu cầu một batch:

```text
get_order_status(DH-42)
search_policy("giao trễ")
search_orders(...)
```

và call thứ ba vượt giới hạn, hai call trước có thể đã hoàn thành. Spring AI 2.1 bảo toàn thông tin **partial tool responses** khi kết thúc do `ToolCallLimitExceededException`.

Host không nên:

- Giả vờ toàn bộ batch chưa từng chạy.
- Tự phát lại tất cả calls trong batch.
- Xem các kết quả một phần là đủ để xác nhận một tác vụ chưa chạy.
- Trả “đã cập nhật thành công” nếu lệnh ghi cuối bị chặn.

Hãy ghi trạng thái từng operation/call và truyền cho người dùng **chỉ điều đã được xác minh**.

## 8. Giới hạn số vòng gọi model: một ngân sách độc lập

`maxTotalToolCalls=5` không có nghĩa model chỉ có tối đa 5 lần suy luận/hỏi lại. Đối với yêu cầu “tối đa 3 vòng”, cần một **round counter** đặt ở tầng orchestration hoặc tùy biến `ToolCallingAdvisor`.

Mô hình kiểm soát:

```text
before model round:
  if modelRounds >= maxModelRounds:
      stop(BUDGET_MODEL_ROUNDS)
  if now >= deadline - reservedAnswerTime:
      stop(BUDGET_DEADLINE)
  if estimatedTokensNextRound > remainingTokenBudget:
      stop(BUDGET_TOKENS)
  else:
      increment/reserve model round
      invoke model
      observe usage and tool calls
```

Đây là **pseudocode cho chính sách**; không phải một property Spring Boot có tên `max-model-rounds`. Khi framework không công bố một setter tương ứng, không nên bịa cấu hình YAML rồi tuyên bố đã được cưỡng chế.

### 8.1. Vị trí đặt giới hạn trong Spring AI 2.x

`ToolCallingAdvisor` có các hook tùy biến:

| Hook | Thời điểm | Ứng dụng với ngân sách |
|---|---|---|
| `doInitializeLoop` | Trước round đầu | Tạo state/deadline cho request |
| `doBeforeCall` | Trước mỗi lần gọi model | Kiểm tra modelRounds, deadline và token reservation |
| `doAfterCall` | Sau mỗi lần model trả response | Ghi usage, tăng số round đã thực hiện, ghi nhận tool requests |
| `doFinalizeLoop` | Sau khi vòng lặp kết thúc | Phát metrics, tổng kết lý do dừng |
| `doBeforeStream`/`doAfterStream` | Đường streaming | Tương tự nhưng phải xử lý aggregate/chunks đúng cách |

Trong Spring AI 2.1, custom `ToolAdvisor` có thể kế thừa `ToolCallingAdvisor` và dùng các hook trên. **Chữ ký Java cụ thể, cách truyền state và API metadata** phải tham khảo đúng version; không đặt một bộ đếm `int` trong field của singleton advisor vì mọi người dùng sẽ dùng chung nó.

Một advisor giám sát có `order` nằm **bên trong** vòng lặp (lớn hơn `ToolCallingAdvisor.DEFAULT_ORDER`) có thể quan sát từng model call; để chặn trước model round, dùng hook tùy biến hoặc một orchestration gate cho phép **dừng trước khi gọi model**. Chỉ log sau response không đủ để ngăn overspend.

### 8.2. Điều khiển loop thủ công khi chính sách phức tạp

Nếu cần logic liên lượt, xác nhận ngoài hệ thống hoặc tính phí đặc biệt, có thể tắt auto-registration của `ToolCallingAdvisor` trên một request và điều phối tool loop bằng `ToolCallingManager`.

Trong Spring AI 2.x, cách opt-out ở cấp request (tham khảo API đúng nhánh):

```java
var first = chatClient.prompt()
        .user("Kiểm tra trạng thái đơn DH-42")
        .tools(mcpToolCallbackProvider)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

// Response có thể chứa tool calls nhưng các calls chưa được tự thực thi.
// Orchestrator phải kiểm tra ngân sách và gọi ToolCallingManager
// trước khi gửi lịch sử tool results vào model round tiếp theo.
```

Không gọi lại `chatClient.prompt(...).call()` với cùng tool calls và giữ auto-advisor mặc định, vì có thể **thực thi lặp**. Manual orchestration phải duy trì đúng lịch sử hội thoại và gắn `ToolResponseMessage` tương ứng từng tool call ID.

## 9. Mô hình ngân sách per-request có thể kiểm thử

Một kiến trúc nên dùng **policy bất biến** và **state chỉ sống trong request**:

```java
// Giá trị ví dụ; không phải Spring AI built-in type.
public record ConversationBudgetPolicy(
        int maxModelRounds,
        int maxToolCalls,
        int maxConcurrentToolCalls,
        long maxInputOutputTokens,
        java.time.Duration totalDeadline,
        java.time.Duration reservedFinalAnswer
) {}
```

Các trường hợp lệ cần validation ngay khi cấu hình: round > 0, tool calls >= 0, concurrent > 0, deadline > reserve, tokens > 0. Không cho cấu hình vô hạn ngầm bằng 0 hay số âm nếu policy chưa định nghĩa rõ.

State một request:

```java
// Thiết kế minh họa, cần implement đầy đủ trong ứng dụng.
final class RequestBudgetState {
    final ConversationBudgetPolicy policy;
    final long deadlineNanos;
    final java.util.concurrent.atomic.AtomicInteger modelRounds =
            new java.util.concurrent.atomic.AtomicInteger();
    final java.util.concurrent.atomic.AtomicInteger toolCalls =
            new java.util.concurrent.atomic.AtomicInteger();
    final java.util.concurrent.atomic.AtomicLong tokenUsage =
            new java.util.concurrent.atomic.AtomicLong();

    RequestBudgetState(ConversationBudgetPolicy policy) {
        this.policy = policy;
        this.deadlineNanos = System.nanoTime()
                + policy.totalDeadline().toNanos();
    }
}
```

**Quan trọng:** `System.nanoTime()` là đồng hồ đo thời gian đơn điệu để tính **elapsed duration**; nó không phải Unix timestamp để lưu audit hay truyền giữa process. Đối với deadline dài và môi trường đặc thù, cần xử lý phép cộng/so sánh an toàn khi bị overflow. Khi truyền deadline tới một dịch vụ khác, dùng duration còn lại hoặc timestamp UTC theo hợp đồng rõ ràng.

### 9.1. Reserve số calls trước khi dispatch

Nếu model yêu cầu ba tools song song mà còn đúng hai slots, dùng cách kiểm tra/giảm ngân sách có tính **nguyên tử**, không:

```java
// SAI khi song song: hai thread cùng thấy còn slot.
if (toolCalls.get() < policy.maxToolCalls()) {
    toolCalls.incrementAndGet();
    executeRemoteTool();
}
```

Pseudocode đúng về mặt nguyên tắc:

```text
reserveToolSlots(batch):
  validate each tool name and per-tool quota
  atomically reserve N slots from remainingTotal
  if N > remainingTotal:
      reject/split batch according to explicit policy
  execute only approved slots
  record each call result and any partial success
  release concurrency permits (NOT spent-call quota)
```

Nếu dùng `Semaphore` để hạn chế in-flight, nó chỉ kiểm soát **đồng thời**; quota tổng **không được hoàn trả** sau khi tool kết thúc. Hai counters này giải quyết hai vấn đề khác nhau.

## 10. Giới hạn thời gian: MCP timeout không phải deadline hội thoại

Một yêu cầu đi qua nhiều tầng:

```text
User HTTP request
  └── ChatClient
      ├── LLM round 1
      ├── MCP tool call A
      ├── MCP tool call B
      ├── LLM round 2
      └── LLM round 3 (final answer)
```

Nếu mỗi MCP call được phép chờ 20 giây, một hội thoại có 5 calls tuần tự có thể tốn **hơn một phút** trước khi tính thời gian model. Cần đặt thời gian chờ tổng **tách biệt** khỏi timeout của mỗi call.

Spring AI MCP Client starter hỗ trợ `request-timeout`:

```yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 3s
        toolcallback:
          enabled: true
```

Theo tài liệu MCP Client starter hiện hành, giá trị mặc định của `request-timeout` là **20 giây**, áp dụng cho **một exchange/request với MCP Server**; connect timeout của transport là tham số khác. Với modern protocol, các SDK/starter còn phân biệt timeout của một exchange và **`spring.ai.mcp.client.modern.call-timeout`** cho toàn bộ một call nhiều lượt khi được hỗ trợ.

**Không tự đồng nhất:**

| Timeout | Cái nó giới hạn | Cái nó không giới hạn |
|---|---|---|
| HTTP connect timeout | Thời gian thiết lập kết nối đến MCP Server | Thời gian tool thực thi |
| MCP request timeout | Thời gian chờ một exchange | Tổng model rounds của một hội thoại |
| MCP modern call timeout | Toàn bộ một call, kể cả các lần tương tác bổ sung khi có | Các calls khác cùng yêu cầu |
| Backend DB/REST timeout | Một truy vấn/lời gọi dịch vụ | Model provider/API gateway |
| Chat request deadline | Tổng thời gian xử lý tới client | Tự bảo đảm downstream đã rollback khi cancel |

### 10.1. Tính timeout của bước tiếp theo bằng ngân sách còn lại

Một công thức hữu ích:

```text
remaining = deadline - now
allowedForNextTool =
    min(configuredMcpRequestTimeout,
        remaining - reservedFinalAnswer - safetyMargin)
```

Nếu `allowedForNextTool <= 0`, **đừng bắt đầu call mới**. Công thức chỉ là policy; MCP starter có thể không cho override timeout theo từng request trong mọi release. Có thể cần xây wrapper/transport có timeout động hoặc từ chối call trước khi dispatch.

Không dùng cùng một giá trị `timeout` cho mọi tool: một lệnh đọc cache 200 ms và một báo cáo tổng hợp 10 giây có SLA khác nhau; host phải chọn tool và ngân sách theo use case.

## 11. Token budget: đo, dự trữ và ngăn tăng context

Một lần model gọi tool thường khiến **nội dung tool result được gửi lại** vào round tiếp theo. Vì thế token đầu vào tăng theo:

```text
model round 1:
  system + user + tool definitions

model round 2:
  system + user + tool definitions
  + assistant tool calls + tool results

model round 3:
  system + user + tool definitions
  + history rounds 1–2 + thêm tool results
```

Ngay cả khi một tool chỉ được gọi một lần, nếu nó trả 200 KiB văn bản thì chi phí context, độ trễ và nguy cơ vượt giới hạn model đều tăng.

### 11.1. Token đã dùng khác token dự kiến

Ở Spring AI 2.1, `ChatResponse` cuối của một tool loop có thể mang **`Usage` đã cộng dồn các model calls**:

```java
ChatResponse response = chatClient.prompt()
        .user("Tóm tắt kết quả tra cứu DH-42")
        .call()
        .chatResponse();

// Sau khi request hoàn tất:
var usage = response.getMetadata().getUsage();
int consumed = usage.getTotalTokens(); // Nếu provider/response có usage.
```

Kết quả **sau cùng** giúp đo và đối soát, nhưng **không thể quay ngược thời gian** để ngăn token đã chi. Muốn hard budget, cần kiểm tra **trước mỗi round** bằng ước lượng input, dành chỗ output; **sau mỗi round** cộng usage thực tế từ provider nếu có.

Không phải provider nào cũng trả usage đầy đủ. Nếu thiếu, dùng tokenizer/ước lượng an toàn và ghi trạng thái `estimated`, không khẳng định một con số ước lượng là billable usage chính xác.

### 11.2. Dự trữ token đầu ra

Pseudocode:

```text
beforeRound(prompt):
    estimatedInput = tokenizer.estimate(prompt)
    reservedOutput = maxOutputTokensForThisRound
    if spentTokens + estimatedInput + reservedOutput > limit:
        stop("TOKEN_BUDGET")
    else:
        send model request with provider max-output setting

afterRound(response):
    spentTokens += actualInput + actualOutput, if available
    otherwise add a conservative estimate
```

Nếu cho mỗi round output tối đa 1.000 tokens, điều đó **không** hạn chế tổng output của 10 rounds xuống 1.000. Giới hạn provider cho một response và **conversation token budget** là hai chính sách khác nhau.

### 11.3. Cắt gọn tool results

Thực hành tốt:

- Chỉ đưa trường cần thiết vào tool response; loại token, stack trace, HTML/JSON lặp.
- Dùng pagination/chunking cho `search_orders`, `search_policy`.
- Giới hạn số kết quả mặc định và schema `maxItems`/`pageSize`.
- Rút gọn hoặc trích đoạn dữ liệu dài theo ngữ cảnh, giữ nguồn và mốc cập nhật.
- Không tạo chuỗi Base64 lớn trong prompt text nếu resource là ảnh/PDF; dùng media pipeline phù hợp.
- Giới hạn mỗi MCP tool result và tổng dữ liệu đưa lại model.
- Nếu cần lưu bản đầy đủ, giữ trong storage tin cậy và chuyển **reference** an toàn thay vì toàn bộ nội dung.

**Lưu ý:** Một `ToolCallback` chỉ giới hạn **độ dài đầu ra** không có nghĩa backend đã ngừng truy vấn hoặc tính phí. Đặt cap ngay ở request tới backend (limit/pageSize) khi có thể.

## 12. Cost budget: mô hình và công cụ đều có thể tính phí

Tổng chi phí một hội thoại:

```text
conversationCost =
    modelInputTokens * inputTokenRate
  + modelOutputTokens * outputTokenRate
  + externalToolProviderFees
  + resource/infra costs (nếu tính vào budget)
```

Giá có thể thay đổi theo model, cache input, batch, region, đơn vị tiền tệ và hợp đồng. Không hard-code “1 token = X đồng” khi chưa có pricing hiện hành. Với mỗi request nên ghi:

- `modelId` / provider.
- `inputTokens`, `outputTokens`, cache-read/cache-write token nếu có.
- `toolName`, số logical calls, số remote attempts và chi phí đơn vị có thể áp.
- `estimatedCost` cho quyết định sớm, `billedCost` từ hệ thống đối soát khi có.
- Tenant/user/feature để áp hạn ngạch ở mức cao hơn.

Một số giới hạn khó đảm bảo cứng ở thời gian thực do usage được trả **sau** model call. Vì vậy nên áp **reservation + reconciliation**: giữ ngân sách ước lượng trước call, cập nhật sau có usage, thận trọng khi vượt mức.

## 13. Khống chế concurrency, batch và quota nhiều người dùng

Một `ChatClient` request có thể chứa nhiều tool calls trong **một model response**. Nếu execute song song, thời gian kết thúc có thể ngắn hơn tổng thời gian, nhưng tải lên MCP Servers/backend tăng.

Thiết kế các trần riêng:

| Trần | Phạm vi | Tác dụng |
|---|---|---|
| `maxConcurrentPerRequest` | Một yêu cầu hội thoại | Không gửi 10 calls cùng lúc chỉ vì model yêu cầu |
| `maxConcurrentPerServer` | Một MCP Server | Tránh làm cạn connection pool/thread pool |
| `maxConcurrentPerTenant` | Một nhóm khách hàng | Công bằng tài nguyên |
| `maxTotalToolCalls` | Một turn | Giới hạn lượng công việc được chấp thuận |
| `rateLimitPerMinute` | Theo identity/key | Giảm abuse liên tục qua nhiều turns |

Một `Semaphore` dùng để giới hạn in-flight:

```java
// Pseudo-code Java: đặt semaphore đúng scope, release trong finally.
Semaphore slots = new Semaphore(2);

if (!slots.tryAcquire()) {
    throw new BudgetExceededException("TOOL_CONCURRENCY");
}
try {
    return invokeApprovedMcpTool();
} finally {
    slots.release();
}
```

`BudgetExceededException` và `invokeApprovedMcpTool` là các thành phần ứng dụng cần viết. Để chờ slot thay vì từ chối, dùng `tryAcquire(timeout, unit)` với **thời gian chờ không vượt deadline còn lại**, không `acquire()` vô hạn.

### 13.1. Không để batch vượt budget vì race

Nếu còn 2 tool slots mà model yêu cầu 4 calls, phải quyết định rõ:

1. **Từ chối toàn bộ batch** trước khi có side effects; hoặc
2. **Chọn một tập con** theo policy, giữ lại trạng thái những calls không được chạy; hoặc
3. **Yêu cầu người dùng thu hẹp yêu cầu**.

Không bí mật thực thi 2/4 rồi trả như thể cả 4 thành công. Với batch chứa tool ghi, ưu tiên kiểm tra và reserve quota **trước khi dispatch** để tránh trạng thái một nửa khó đối soát.

### 13.2. Quota per-user không thay thế security per-resource

Đặt 5 calls/user/turn không có nghĩa user được xem mọi đơn hàng. MCP Server vẫn phải kiểm tra scope và quyền theo `orderId`/tenant, không tin userId do model đưa vào arguments. Một tài nguyên có thể đọc nhạy cảm ngay từ **call đầu tiên**.

## 14. Retry, timeout và cancellation: tránh chi phí kép

### 14.1. Một logical call có thể có nhiều remote attempts

```text
Logical tool call: get_order_status("DH-42")
   attempt 1 → timeout
   attempt 2 → success
=> 1 logical tool call, 2 remote attempts, 2 lần phát request
```

Giới hạn `maxTotalToolCalls` của `ToolCallingManager` thường đếm **tool invocations theo turn**, không tự biết mọi retry HTTP/REST nằm bên trong callback. Vì vậy nếu muốn cap chi phí/dung lượng thực tế, cần **remote attempt budget** ở transport/tool wrapper.

### 14.2. Không retry tùy tiện với tool có tác dụng phụ

Tool `request_order_cancellation` hoặc `issue_refund` có thể đã ghi dữ liệu trước lúc client timeout. Nếu retry mà không có idempotency, thao tác có thể bị lặp.

Quy tắc:

- **Read-only + lỗi tạm thời**: có thể retry tối đa số lần cho phép, kèm backoff và deadline.
- **Write + idempotency key được server hỗ trợ**: có thể đối soát rồi retry theo policy.
- **Write không có idempotency**: không tự retry; báo trạng thái chưa xác định và tra cứu operation.
- **401/403, invalid arguments, JSON Schema fail**: không retry cùng payload.
- **429/resource exhausted**: tôn trọng backoff/`Retry-After` nếu có, nhưng không vượt deadline/request quota.

### 14.3. Cancellation không phải rollback

Người dùng đóng trang hoặc một Reactor `Mono.timeout` kích hoạt không bảo đảm MCP Server đã ngừng xử lý. Đặc biệt với database transaction, email, thanh toán hoặc workflow bên thứ ba, side effects có thể đã xảy ra.

Khi kết quả không rõ ràng, ứng dụng phải có **operation ID, idempotency key và truy vấn đối soát** thay vì phát lệnh mới hoặc xác nhận thành công dựa trên suy đoán.

## 15. Streaming và ngân sách

`chatClient.prompt().stream()` không tự giới hạn tổng số tool rounds. `ToolCallingAdvisor` có đường xử lý streaming riêng; model có thể stream **các mảnh JSON arguments** trước khi hoàn tất một tool call.

Không thực thi tool từ một fragment mới có `{"orderId":"DH-`: đó chưa phải JSON hoàn chỉnh. Framework phải nhận tool call đầy đủ rồi mới dispatch.

Các điểm kiểm soát khi streaming:

- Dùng deadline tính từ đầu request, không reset timeout mỗi khi có một chunk mới.
- Giới hạn số events/bytes gửi UI khi có nhiều tool calls.
- Chỉ tăng logical tool counter khi tool call hoàn chỉnh được chấp thuận.
- Khi client disconnect, cố gắng propagate cancellation tới phần việc còn có thể hủy, nhưng **không** giả định side effects đã rollback.
- Với Reactor, subscription và scheduler phải được quản lý; không tự `subscribe()` rồi báo thành công trước khi tool hoàn tất.
- Không gọi blocking MCP Client trong event loop; dùng client async hoặc offload hợp lý.
- Sau khi stream hoàn tất, ghi usage tổng nếu provider cung cấp; muốn chặn sớm cần ước lượng/tracking trong từng round.

Một giới hạn khác là **idle timeout**: nó phát hiện luồng im lặng quá lâu, nhưng không thay thế absolute deadline; một server gửi heartbeat liên tục có thể giữ stream mở mãi nếu chỉ đặt idle timeout.

## 16. `returnDirect`, xác nhận và chọn nhánh dừng sớm

Một số tool trả dữ liệu đủ dùng làm kết quả cuối, không cần thêm model round. Trong Spring AI, tool metadata có `returnDirect=true` giúp trả kết quả trực tiếp cho caller thay vì gửi lại vào model.

```java
// Spring AI tool do ứng dụng sở hữu, minh họa:
@Tool(
    name = "get_public_service_status",
    description = "Lấy trạng thái dịch vụ công khai, chỉ đọc.",
    returnDirect = true
)
public ServiceStatus getPublicServiceStatus() {
    return service.currentPublicStatus();
}
```

**Lưu ý với MCP tools:** `returnDirect` là metadata của **Spring AI ToolCallback** tại host; không phải mọi thuộc tính MCP tool từ server đều tự ánh xạ thành `returnDirect`. Nếu muốn thay đổi cách xử lý cho callback MCP, kiểm tra SDK adapter và cấu hình/bao callback tại phía host.

Nếu model yêu cầu **nhiều tool calls trong cùng một round**, Spring AI chỉ áp return-direct cho batch khi **tất cả các tools đã gọi** đều đánh dấu return-direct, theo nhánh hỗ trợ. Nếu một call cần model diễn giải, loop có thể tiếp tục.

### 16.1. Tác vụ nhạy cảm cần xác nhận

Một công cụ ghi như `request_order_cancellation` có thể cần xác nhận từ người dùng. `requiresConfirmation` trong Spring AI 2.x hỗ trợ tạm dừng trước tool execution ở những dòng hỗ trợ cơ chế confirmation.

Đừng gộp “đợi xác nhận” vào retry hoặc tự động tăng số model rounds đến vô hạn. Khi workflow tạm dừng rồi tiếp tục:

- Gắn `conversationId`, `turnId` và một **budget workflow** phù hợp.
- Không reset toàn bộ budget tool/chi phí chỉ vì người dùng ấn “Tiếp tục”.
- Chỉ tiếp tục những calls đã được xác nhận; kiểm tra quyền lại khi thực thi.
- Có thời hạn hiệu lực của confirmation và cách từ chối.

## 17. Tool definitions cũng tiêu tốn context và ngân sách

Khi một ứng dụng có hàng chục MCP Servers, `ChatClient` có thể nhận **rất nhiều tool definitions**. Metadata `name`, `description` và `inputSchema` đều tiêu tốn input tokens dù model chưa gọi tool nào.

Cách giảm:

- **Allowlist theo use case/role**: chỉ cấp công cụ cần cho chức năng.
- **Lọc theo kết nối**: không gắn mọi MCP Server vào mọi request.
- **Tool discovery động** khi phiên bản hỗ trợ, nhưng kiểm tra cost của một bước tìm kiếm thêm.
- Viết description rõ nhưng không dài vô hạn.
- Tối giản JSON Schema và tool result theo nghiệp vụ.
- Chặn tools có quyền cao khỏi danh sách cho model khi user không đủ quyền.

Spring AI 2.1 có `ToolSearchToolCallingAdvisor` để khám phá dần khi số tools lớn. Cấu hình ví dụ:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
```

Tính năng này có thể giảm context của danh mục tool lớn, **nhưng bản thân việc tìm tool là thêm hoạt động/round** và vẫn cần chịu cùng ngân sách hội thoại. Không tự bật khi chỉ có vài tools và chưa đo lợi ích.

### 17.1. Sự thay đổi danh mục và cache

MCP Client có thể cache danh mục tools, nhất là khi dùng modern protocol và scope theo request. Nếu user A và user B có quyền khác nhau, **không được** chia sẻ tool listing từ A sang B. Cần phân biệt cache của catalog, token budget của một request và quota của tenant.

Mỗi lần model nhìn thấy tool definitions khác nhau cũng ảnh hưởng token usage và tool selection. Theo dõi version/nguồn tool catalog trong trace để giải thích tại sao cùng câu hỏi hai lần khác nhau về số calls.

## 18. Policy khi cạn ngân sách: dừng có ý nghĩa, không bịa đáp án

Một hệ thống cần định nghĩa **kết quả khi chạm trần** trước khi đưa vào production.

| Nguyên nhân dừng | Hành vi host nên làm | Điều phải tránh |
|---|---|---|
| `MODEL_ROUNDS_EXCEEDED` | Dừng round mới, trả nội dung giới hạn hoặc thông báo không thể hoàn tất | Cố gọi model thêm vô hạn để “tự giải thích” |
| `TOOL_CALLS_EXCEEDED` | Không dispatch tool tiếp; ghi nhận calls đã chạy | Báo tất cả tools đã thành công |
| `MCP_TIMEOUT` | Phân biệt chưa có dữ liệu và lỗi nghiệp vụ | Tự đoán trạng thái đơn |
| `TOKEN_BUDGET_EXCEEDED` | Rút gọn context, yêu cầu thu hẹp hoặc kết thúc | Tiếp tục nhét toàn bộ tool results |
| `COST_BUDGET_EXCEEDED` | Dừng gọi model/tool tính phí, hiển thị thông tin phù hợp | Giấu chi phí hoặc retry lặp |
| `CONCURRENCY_LIMIT` | Chờ có giới hạn hoặc trả trạng thái hệ thống bận | Tạo hàng đợi không giới hạn |
| `AUTH_DENIED` | Từ chối an toàn; không gọi server/tool khác để né quyền | Tự sử dụng credential của hệ thống cao quyền |
| `CONFIRMATION_REQUIRED` | Tạm dừng và hỏi người dùng xác nhận | Tự động chấp thuận thao tác ghi |

Một thông điệp từ host có thể là:

> “Mình đã tra cứu được trạng thái đơn hàng nhưng chưa thể hoàn tất phần chính sách trong giới hạn xử lý hiện tại. Bạn có thể yêu cầu tra cứu riêng chính sách giao hàng.”

Đây chỉ là ví dụ khi **đã có kết quả trạng thái thật**. Nếu chưa có bất kỳ kết quả nào, không nên nói “đã tra cứu được”. Không để model tự sáng tác thông tin nền từ các tool calls chưa hoàn tất.

### 18.1. “Graceful degradation” có điều kiện

Nếu còn dữ liệu đã được xác minh và đủ ngân sách cho một final round, host có thể tạo câu trả lời một phần **gắn nguồn và mức độ chắc chắn**. Nếu không đủ thời gian hoặc token cho final round, trả thông báo từ ứng dụng, không khởi động thêm model call.

Hạn chế cấp quyền hoặc validation nghiêm trọng không nên bị chuyển thành “thử cách khác” vô hạn.

## 19. Observability: đếm chính xác từng lớp và từng request

Không đo đúng sẽ khó biết giới hạn có hiệu lực hay không. Cần có `requestId`, `conversationId`/`turnId` và trace context từ inbound API qua `ChatClient`, MCP Client và backend khi các thư viện cho phép.

| Metric / event | Gợi ý dùng |
|---|---|
| `model_rounds_per_request` | Phát hiện vòng lặp dài |
| `logical_tool_calls_per_request` | Kiểm chứng `maxTotalToolCalls` |
| `tool_calls_by_name` | Tìm tool bị gọi lặp |
| `mcp_remote_attempts` | Thấy retry ở transport/backend |
| `mcp_call_duration_ms` | Xác định tool chậm |
| `conversation_wall_time_ms` | SLA từ lúc nhận request tới lúc trả |
| `model_input_tokens` / `model_output_tokens` | Token và chi phí |
| `tool_result_bytes` | Context phình lớn do dữ liệu |
| `budget_stop_reason` | Thống kê các trần thường bị chạm |
| `tool_inflight` / `queue_wait_ms` | Tranh chấp concurrency/pool |
| `user/tenant quota consumption` | Cấp dịch vụ và fairness |

Spring AI có Micrometer observations cho tool calls, thường với tên `spring.ai.tool`, cùng các metrics token usage từ chat model, ví dụ `gen_ai_client_token_usage_total` trong hệ thống observability hiện hành. Không giả định metrics mặc định đã cung cấp **tất cả** các số trên: một số cần custom observations/counters ở policy wrapper hoặc advisor.

### 19.1. Đừng biến observability thành kênh rò dữ liệu

- Không ghi bearer token, session ID, nội dung tool arguments nhạy cảm hoặc raw tool results trong log mặc định.
- Dùng tool name, duration, status category và request ID cho metrics/tracing.
- Có thể log hash/ID rút gọn của operation theo chính sách bảo mật.
- Với dữ liệu cần audit, phân quyền và retention cho audit store riêng.
- Không gắn `conversationId` hoặc `userId` không giới hạn giá trị làm metric labels (cardinality explosion).

### 19.2. Một giới hạn đã cấu hình phải có bằng chứng

Ví dụ cấu hình maxTotalToolCalls=5. Khi test model phát 6 tools, logs/traces cần cho thấy **không hơn 5** calls thực sự được gửi, reason `TOOL_CALL_LIMIT` đúng và những calls đã chạy được bảo toàn; không chỉ đọc property YAML rồi kết luận thành công.

## 20. Kịch bản chi tiết: 3 model rounds, tối đa 5 tool calls

Giả sử:

- Deadline: 15 giây.
- Max model rounds: 3.
- Max total tool calls: 5.
- `get_order_status` tối đa 1 lần.
- `search_policy` tối đa 2 lần.
- Reserved final answer: 3 giây.

Một luồng hợp lệ:

| Thời điểm minh họa | Sự kiện | Round đã dùng | Tool calls đã dùng | Hành động |
|---|---|---:|---:|---|
| 0,0s | Bắt đầu request, kiểm tra quyền/budget | 0 | 0 | Cho phép |
| 0,4s | Model round 1 bắt đầu | 1 | 0 | Gửi prompt + tool definitions |
| 2,0s | Model đề nghị `get_order_status` và `get_shipping_policy` | 1 | 0 | Reserve 2 slots |
| 4,0s | Hai MCP calls trả kết quả | 1 | 2 | Bổ sung kết quả đã xác minh |
| 4,1s | Model round 2 bắt đầu | 2 | 2 | Gửi kết quả và history |
| 5,8s | Model đề nghị `search_policy` | 2 | 2 | Reserve 1 slot |
| 7,0s | MCP call trả đoạn chính sách | 2 | 3 | Còn 2 tool slots |
| 7,1s | Model round 3 bắt đầu | 3 | 3 | Gửi ngữ cảnh còn trong budget |
| 9,5s | Model trả lời không thêm tool | 3 | 3 | Kết thúc thành công |

Thời điểm trên là **ví dụ giả lập để giải thích ngân sách**, không phải benchmark hoặc cam kết độ trễ của MCP. Tổng thời gian 9,5 giây, số calls 3, rounds 3, tất cả dưới trần.

### 20.1. Kịch bản vượt trần calls

Nếu model round 2 đề nghị thêm 4 tools, tổng từ 2 sẽ thành 6 > 5. Chính sách `THROW` phải ngăn calls không được phép, ghi nhận partial responses theo framework, kết thúc thay vì báo rằng đã xử lý đủ.

### 20.2. Kịch bản vượt trần rounds

Nếu model round 3 vẫn đề nghị một tool nữa, có thể còn slots theo maxTotalCalls. Nhưng **không còn model round nào để xử lý kết quả** nếu maxRounds=3 và policy yêu cầu final model round. Tùy thiết kế, host nên **không dispatch** tool cuối không thể sử dụng trong giới hạn, trừ khi ứng dụng chủ động hỗ trợ trả kết quả trực tiếp phù hợp.

### 20.3. Kịch bản hết deadline

Nếu MCP Server mất 10 giây cho một tool và thời gian còn lại chỉ 2 giây, request cần dừng và báo trạng thái chưa hoàn tất; không chỉ tăng `request-timeout` rồi khiến HTTP caller chờ vô hạn.

## 21. Kiểm thử giới hạn bằng model và MCP giả

Một bộ kiểm thử nên có **fake ChatModel** hoặc scripted model responses để quyết định chính xác số tool calls trong từng round, cùng một MCP Server fixture ghi nhận requests.

| Trường hợp | Input model/transport | Điều cần xác nhận |
|---|---|---|
| Không gọi tool | Round 1 trả text cuối | 1 model round, 0 MCP calls |
| Một tool thành công | Round 1 gọi tool, round 2 trả text | 2 model rounds, 1 tool call |
| Nhiều calls cùng round | Round 1 đề nghị 3 tools | Đếm 3 logical calls, không phải 1 batch |
| Lặp cùng tool | 4 calls `search_policy` | Chặn ở per-tool limit=2 |
| Vượt tổng calls | Nhiều tools khác tên, tổng > 5 | Chặn trước remote dispatch vượt quota |
| Vượt max rounds | Model liên tục đề nghị thêm tools | Không gọi model quá 3 lần |
| MCP timeout | Server giả treo hoặc trả chậm | Dừng theo deadline, không bịa dữ liệu |
| Retry read | Attempt 1 fail, attempt 2 success | Đếm 1 logical call, 2 attempts |
| Retry write | Tool ghi đã commit rồi timeout | Không tự gửi lại thiếu idempotency |
| Parallel batch | Hai hoặc ba calls cùng lúc | Không vượt max concurrent và quota |
| Token/result quá lớn | Tool trả 200 KiB | Rút gọn hoặc từ chối trước model round tiếp |
| Identity khác nhau | User A/B cùng ChatClient bean | Không trộn budget, token hoặc tool catalog |
| Stream disconnect | Client ngừng nhận giữa chừng | Giải phóng tài nguyên có thể hủy, không xác nhận rollback giả |
| Limit response | `THROW` hoặc `RETURN_ERROR_RESPONSE` | Phân biệt final stop với tool error và không có vòng lặp vô hạn |

### 21.1. Test per-tool và total riêng

Cấu hình:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 2
        max-total-tool-calls: 3
        on-limit-exceeded: THROW
```

Hai kịch bản kiểm thử khác nhau:

```text
Test A (per-tool):
  search_policy, search_policy, search_policy
  → tool thứ ba bị chặn dù total cap = 3.

Test B (total):
  get_order_status, search_policy, get_shipping_policy, search_orders
  → call thứ tư bị chặn dù mỗi tool mới được gọi một lần.
```

Chúng xác nhận hai loại giới hạn không bị trộn. Với Spring AI 2.1, kiểm tra `finishReason`/metadata do `ToolCallingAdvisor` trả khi vi phạm; nếu ứng dụng gọi manager trực tiếp thì xác nhận exception đúng.

### 21.2. Đếm model rounds bằng fake model

Ở test xác định, scripted model lần lượt trả:

```text
Round 1: tool_calls = [get_order_status]
Round 2: tool_calls = [search_policy]
Round 3: tool_calls = [search_policy]
Round 4: tool_calls = [search_policy]
Round 5: final answer
```

Với maxRounds=3, **Round 4 không được gửi**. Test cần kiểm tra model mock được gọi tối đa ba lần, không chỉ nhìn số MCP calls. Nếu ứng dụng cần trả một câu cuối từ dữ liệu sẵn có, phải có fallback theo thiết kế chứ không lén gọi model round thứ tư.

### 21.3. Test deadline với thời gian giả lập

Tránh `Thread.sleep(15000)` để kiểm thử deadline vì chậm và dễ không ổn định. Với một budget component do ứng dụng tự viết, inject `Clock` hoặc một abstraction monotonic time/ticker để giả lập thời gian. Đối với timeout Reactor/HTTP thực, dùng các công cụ test phù hợp và fixture có thể điều khiển delay.

Xác minh **lúc ngừng tạo request mới** và **lúc đóng response**; không chỉ kiểm tra một exception bị ném ở đâu đó.

## 22. Các lỗi thiết kế dễ mắc

| Cách làm sai | Hậu quả | Thay bằng |
|---|---|---|
| “Nhắc model tối đa 3 lần gọi tool là đủ” | Model có thể không tuân thủ | Runtime hard caps và tests |
| Đồng nhất `maxTotalToolCalls` với max model rounds | Có thể dư rounds hoặc batch quá lớn | Đếm cả rounds lẫn calls |
| Chỉ đặt `request-timeout=20s` | Tổng hội thoại có thể chờ nhiều lần 20s | Deadline toàn request và timeout từng call |
| Chỉ đếm calls thành công | Lỗi/retry tiêu tốn tài nguyên không được tính | Đếm logical calls và remote attempts riêng |
| Mỗi request giữ một bộ đếm static/singleton | User/tenant bị lẫn quota | State per-request, quota store có scope |
| Đặt `RETURN_ERROR_RESPONSE` rồi tin loop sẽ dừng | Model có thể tiếp tục thử | MaxRounds + deadline độc lập |
| Tự retry lệnh ghi khi timeout | Side effects có thể bị lặp | Idempotency/đối soát |
| Cắt result sau khi đã gọi backend vô hạn | Backend vẫn quá tải | Giới hạn input/pageSize và output |
| Đặt token cap sau khi có final response | Đã tiêu token trước lúc chặn | Reserve trước round, reconcile sau |
| Cache tool catalog theo một user cho mọi user | Rò quyền/metadata | Client scope/cache theo identity |
| Không dành headroom cho final answer | Hết giờ sau khi tool trả | Deadline trừ phần dành cho final |
| Đếm mỗi batch là một call | Parallel calls vượt quota | Đếm từng tool invocation |
| Thực thi partial streaming arguments | JSON chưa hoàn chỉnh, side effects sai | Chờ tool call hoàn chỉnh |
| Bật unlimited limits để “sửa lỗi” | Mất bảo vệ loop runaway | Điều chỉnh policy có số liệu |
| Thêm hai `ToolAdvisor` | Có thể lỗi chain hoặc double execution | Một tool advisor duy nhất |

## 23. Bài thực hành tổng hợp

**Đề bài:** Tạo `orders-support-assistant` dùng Spring AI `ChatClient` và một MCP Client nối tới hai servers: `orders-mcp`, `policy-mcp`. Thiết kế ngân sách bảo đảm một câu hỏi không gọi công cụ vô hạn.

**Yêu cầu cấu hình:** Bắt đầu với Spring AI BOM phiên bản hỗ trợ các `spring.ai.tools.limits.*` ở mục 6. Đặt tổng tối đa 5 calls/turn, `get_order_status` tối đa 1, `search_policy` tối đa 2, `on-limit-exceeded=THROW`. Đặt MCP request timeout 3 giây. Với giới hạn 3 model rounds và 15 giây tổng, implement thêm một bộ đếm/deadline tại tầng advisor/orchestrator vì không có một property chung đủ cho mọi ngân sách.

**Các bước:**

1. Cấu hình MCP Client connections và đăng ký đúng `ToolCallbackProvider` cho `ChatClient`.
2. Ghi danh sách tool names thực tế sau alias/prefix; áp per-tool limits theo tên callback cuối cùng.
3. Cài per-turn tool-call caps với `spring.ai.tools.limits.*` theo Spring AI release.
4. Tạo `ConversationBudgetPolicy` và per-request state cho maxRounds, deadline, token estimate.
5. Tại trước model round tiếp theo, kiểm tra số rounds, deadline trừ reservedFinalAnswer và token reservation.
6. Tại trước MCP tool dispatch, kiểm tra allowlist, quyền, slots và concurrency semaphore.
7. Đo tool result size, giới hạn trang/kích thước, thêm metadata nguồn để host không suy luận quá mức.
8. Dùng fake model phát chuỗi tool calls lặp và kiểm tra không có round/call nào vượt giới hạn.
9. Dùng MCP Server fixture giả lập timeout, lỗi, dữ liệu lớn và hai tool calls song song.
10. Thêm ca lệnh ghi timeout sau khi backend đã commit; kiểm tra ứng dụng không tự retry mà không có idempotency.
11. Ghi `modelRounds`, `logicalToolCalls`, `remoteAttempts`, `tokenUsage`, `stopReason` và duration trong trace/metrics.
12. Trả response rõ ràng khi ngân sách bị chạm, chỉ trình bày dữ liệu đã xác minh.

### Đầu ra mong đợi

| Hạng mục | Tiêu chí đạt |
|---|---|
| Tích hợp | `ChatClient` dùng tools qua MCP Client, không gọi REST endpoint công cụ ngoài ý muốn |
| Per-tool limit | `get_order_status` không chạy hơn 1 lần/turn |
| Total call limit | Tổng tool invocations không vượt 5/turn |
| Model round limit | Số model calls không vượt 3/request |
| Deadline | Ngừng tạo công việc mới khi không còn thời gian hợp lệ |
| Token/result budget | Không gửi tool result oversized hoặc prompt vượt budget dự kiến |
| Concurrency | Không quá 2 tools in-flight/request trong ví dụ |
| Error handling | Phân biệt limit, timeout, tool error và auth failure |
| Security | MCP Server vẫn kiểm tra quyền theo từng tài nguyên, không lộ thông tin chéo tenant |
| Observability | Trace chứng minh các giới hạn thực sự có hiệu lực |

## 24. Checklist triển khai production

- [ ] Đã khóa Spring AI BOM/MCP Java SDK và xác định loop framework thuộc nhánh 1.x hay 2.x.
- [ ] Có **hard cap** tổng tool calls và per-tool limit phù hợp với từng nhóm nghiệp vụ.
- [ ] Có **max model rounds** độc lập với số lần tool được gọi.
- [ ] Có total deadline và khoảng dành cho câu trả lời cuối.
- [ ] MCP request timeout, connect timeout và backend timeout đều được xác định; không nhầm với deadline.
- [ ] Tool results được giới hạn kích thước và trường dữ liệu trước khi gửi vào model.
- [ ] Có tracking token thực tế/ước lượng và cost theo model/provider.
- [ ] Với batch song song, slots/quota được reserve an toàn trước khi dispatch.
- [ ] Remote attempts và retry được tính riêng với logical tool calls.
- [ ] Tool ghi cần quyền, xác nhận, idempotency và audit theo policy.
- [ ] Nếu `on-limit-exceeded=RETURN_ERROR_RESPONSE`, vẫn có giới hạn round/time để tránh vòng lặp.
- [ ] Nếu `on-limit-exceeded=THROW`, host nhận biết terminal finish reason đúng cách.
- [ ] Ngân sách per-request và quota theo tenant/user không bị nhầm hoặc chia sẻ sai scope.
- [ ] MCP Client cache và tool callback provider không làm lộ quyền giữa users.
- [ ] Streaming không thực thi arguments chưa hoàn chỉnh và có chiến lược cancellation.
- [ ] Trace/metrics phân biệt model rounds, tool calls, attempts, latency và stop reason.
- [ ] Test có ca nhiều tools một round, loop lặp vô hạn, timeout, partial success, no-tool, auth và concurrency.
- [ ] Các giới hạn được review dựa trên p95/p99 latency và chi phí thực tế, không tùy tiện đặt vô hạn.

## Kết luận

Với `SPRING_AI_MCP`, tích hợp MCP tools vào `ChatClient` không chỉ là khai báo `ToolCallbackProvider`. Khi model có quyền đề nghị gọi công cụ nhiều lần, ứng dụng phải quản lý **vòng lặp**, **số lần thực thi**, **thời gian**, **token**, **chi phí**, **concurrency** và **tác dụng phụ** của toàn bộ yêu cầu.

Trong Spring AI 2.x, `ToolCallingAdvisor` điều phối model/tool loop, còn `ToolCallingManager` hỗ trợ hard caps per-tool và tổng số calls theo turn ở các bản có tính năng này. Để có giới hạn **model rounds, deadline, token và cost theo request**, cần thêm advisor/orchestrator và policy state có scope rõ. MCP Client timeout và MCP Server authorization là **những lớp bảo vệ bổ sung**, không thay thế các giới hạn của host.

Một lời giải tin cậy biết **dừng trước khi vượt ngân sách**, bảo toàn kết quả đã xác minh, nhận diện phần việc chưa hoàn tất và không biến lỗi/timeout thành dữ liệu giả.

### Tài liệu tham khảo

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, `ToolCallingManager`, tool-call limits và policies.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): recursive loop, hooks, user-controlled execution và advisor ordering.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): gắn tool callbacks và tùy chỉnh advisor chain.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): MCP timeout, client type, transport và tool callback providers.
- [Spring AI — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): thông tin token usage và cộng dồn qua tool loop.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics/tracing, token usage và dữ liệu nhạy cảm.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi cách tool calling trong Spring AI 2.x.
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/list`, `tools/call` và `CallToolResult`.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): client lifecycle, sync/async và transport.

**Ghi chú phiên bản:** Các ví dụ `spring.ai.tools.limits.*`, `ToolCallingAdvisor` và hành vi giới hạn được trình bày theo **tài liệu Spring AI 2.1**. Không suy rằng chúng có mặt hoặc giữ nguyên chữ ký ở Spring AI 1.x hay mọi bản 2.0. Trước khi triển khai, khóa BOM, đối chiếu API với release thực tế và thực thi integration tests để kiểm chứng giới hạn **đã cưỡng chế**, không chỉ được khai báo.
