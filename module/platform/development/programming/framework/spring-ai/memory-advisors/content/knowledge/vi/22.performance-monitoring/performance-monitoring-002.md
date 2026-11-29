# Đo số token, số thông điệp và chi phí theo hội thoại

## 1. Bài toán: “Hội thoại này đã tốn bao nhiêu?”

Một trợ lý học Spring AI phục vụ nhiều người dùng. Một người hỏi sáu câu về `ChatMemory`, đính kèm một tài liệu dài và nhờ agent tìm kiến thức bằng Vector Store. Sau đó hệ thống sinh tóm tắt hội thoại, gọi hai công cụ và trả câu cuối. Dashboard của nhóm vận hành báo:

- Có 12 thông điệp đang nằm trong memory.
- Model trả về metadata có 850 output tokens ở phản hồi cuối.
- Tổng toàn hệ thống hôm nay đã dùng 1,8 triệu input tokens.
- Màn hình sản phẩm hiển thị “chi phí hội thoại: 0,00 USD”.

Bốn con số này có thể **cùng xuất hiện mà không mâu thuẫn**, nhưng chúng đo **bốn đại lượng khác nhau**. Một `MessageWindowChatMemory` có thể đã loại các lượt cũ; metadata của phản hồi cuối không nhất thiết chứa mọi lần gọi model trong vòng tool; số token toàn hệ thống không tự nhóm theo conversation; còn giá trị 0 có thể là **chưa tính được**, không phải miễn phí.

Bài thuộc chương **Hiệu năng và giám sát** trong module **SPRING_AI_MEMORY_ADVISORS**. Module dạy quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và Advisor của `ChatClient`, lưu/truy xuất thông điệp, giới hạn cửa sổ, dùng Vector Store cho bộ nhớ ngữ nghĩa và bảo vệ quyền riêng tư, chi phí, tính nhất quán. Ở đây, mục tiêu là thiết kế số đo theo **đúng đối tượng**, đủ để biết một hội thoại dùng bao nhiêu tài nguyên và vì sao.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **token của một lần gọi model**, **token trong active context**, **token tích lũy theo conversation** và **token dùng cho embedding**.
2. Đọc `ChatResponseMetadata`/`Usage`, kể cả input, output, total và cache tokens, mà không diễn giải số 0 hoặc `null` sai.
3. Đếm message theo **role**, **turn**, **cửa sổ hiện hành** và **Session event log**, không nhầm message count với token count.
4. Phân bổ usage/chi phí cho conversation, turn và từng model invocation, kể cả tool loop, retry và summarizer.
5. Tính chi phí ước lượng bằng **bảng giá có version**, tách token thường, cached input và output; xử lý usage bị thiếu.
6. Dùng Spring AI/Micrometer để đo mức toàn hệ thống nhưng giữ thống kê conversation trong kho có phân quyền.
7. Thiết kế ngân sách context, cảnh báo, kiểm thử và đối soát với dữ liệu tính phí của nhà cung cấp.

## 2. Xác định đơn vị đo trước khi vẽ dashboard

Một request từ người dùng **không nhất thiết** tương ứng một API call tới mô hình. Spring AI có thể thực thi nhiều model calls do vòng công cụ, thử lại, bước tóm tắt hoặc retrieval qua một mô hình embedding.

```mermaid
flowchart TD
    U["Một conversation: C-42"] --> T1["Turn 1: hỏi về ChatMemory"]
    U --> T2["Turn 2: hỏi kèm RAG/tool"]
    T1 --> M1["Chat Model call A"]
    T2 --> M2["Chat Model call B: đề nghị gọi tool"]
    T2 --> TOOL["Tool / Vector Store query"]
    TOOL --> M3["Chat Model call C: trả lời cuối"]
    T2 --> SM["Summarizer call D, nếu compaction"]
    TOOL --> EMB["Embedding API, nếu backend cần"]
    M1 --> LED[("Usage ledger theo từng operation")]
    M2 --> LED
    M3 --> LED
    SM --> LED
    EMB --> LED
    LED --> AG["Tổng hợp conversation / tenant / tháng"]
```

### 2.1. Từ điển thuật ngữ

| Đơn vị | Định nghĩa | Ví dụ | Không được đồng nhất với |
| --- | --- | --- | --- |
| `conversationId` hoặc session ID | Khóa của một hội thoại | `conv-42` | Provider response ID |
| **Turn** | Một lượt người dùng và các xử lý tương ứng | User hỏi → 2 tool calls → assistant trả lời | Một model call |
| **Model invocation** | Một yêu cầu tới `ChatModel.call/stream` | Model gọi lần 1 để chọn tool | Một HTTP request từ browser |
| **Input/prompt tokens** | Token provider ghi nhận ở đầu vào model | 4.200 | Số ký tự của user question |
| **Output/completion tokens** | Token provider ghi nhận ở đầu ra model | 850 | Số message assistant |
| **Embedding tokens** | Token/văn bản được mô hình embedding xử lý | 500 token đoạn tài liệu | Input tokens của Chat Model |
| **Active messages** | Những message đang được dựng vào prompt từ memory/session | 8 message gần đây | Tổng lịch sử hội thoại |
| **Stored messages** | Message/sự kiện còn ở repository hoặc transcript | 160 event | Số document được vector retrieval lấy |
| **Vector hits** | Số `Document` được truy hồi | `topK=3`, trả 2 document | 2 message của ChatMemory |
| **Price estimate** | Kết quả áp bảng giá lên usage | `0,030 USD` minh họa | Hóa đơn đã xác minh |

**Cần đặt tên metric rõ phạm vi.** `conversation_input_tokens_total` nên là tổng **model invocations được quy về conversation**, không phải số token hiện nằm trong `ChatMemory.get(id)`.

### 2.2. Phân biệt token đếm để **kiểm soát** và token dùng để **tính tiền**

Đếm trước khi gửi prompt thường dùng **token estimator/tokenizer**. Nó phục vụ:
- Dự đoán có vượt context window không;
- Quyết định giữ bao nhiêu lượt gần đây;
- Kích hoạt compaction hoặc giảm kết quả RAG;
- Dành khoảng trống cho output.

Token mà provider **thực tế báo cáo** ở response là dữ liệu thích hợp hơn cho phân bổ usage và ước tính chi phí. Hai kết quả có thể khác vì role delimiters, template, tool schema, cached prefixes, kiểu nội dung đa phương thức hoặc tokenizer của provider.

Không sử dụng “số từ × 1,3” như số liệu thanh toán chính xác. Nếu chỉ ước lượng được, đánh dấu rõ `ESTIMATED`.

## 3. Đọc token usage từ `ChatResponse` của Spring AI

Spring AI 2.1 cung cấp `ChatResponseMetadata` và interface `Usage`:

- `ChatResponse.getMetadata().getId()`: ID của response (nếu có).
- `getModel()`: model thực tế xử lý request theo provider.
- `getUsage()`: dữ liệu dùng tài nguyên.
- `Usage.getPromptTokens()`: input/prompt tokens.
- `Usage.getCompletionTokens()`: output/completion tokens.
- `Usage.getTotalTokens()`: tổng input + output theo hợp đồng.
- `getCacheReadInputTokens()` và `getCacheWriteInputTokens()`: thông tin cache nếu provider hỗ trợ.
- `getNativeUsage()`: dữ liệu usage gốc, cần đọc theo provider cụ thể.

### 3.1. Lấy response một lần và đọc metadata

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
    .user("Giải thích vì sao cần ChatMemoryRepository.")
    .advisors(a -> a.param(
        org.springframework.ai.chat.memory.ChatMemory.CONVERSATION_ID,
        verifiedConversationId))
    .call()
    .chatResponse();

if (response != null) {
    ChatResponseMetadata metadata = response.getMetadata();
    Usage usage = metadata.getUsage();

    String reportedModel = metadata.getModel();
    String providerResponseId = metadata.getId();

    if (usage != null) {
        Integer input = usage.getPromptTokens();
        Integer output = usage.getCompletionTokens();
        Integer total = usage.getTotalTokens();
        Long cachedRead = usage.getCacheReadInputTokens();
        Long cachedWrite = usage.getCacheWriteInputTokens();

        // Gửi các giá trị hợp lệ tới một usage collector có quyền;
        // không tự ghi prompt hay thông tin cá nhân vào metrics.
    }
}
```

`verifiedConversationId` phải là khóa đã được backend xác thực quyền, không phải chuỗi lấy từ model. `ChatClient` và Memory Advisor được giả định đã cấu hình. **Chỉ gọi một terminal method** như `.chatResponse()` cho một lần thực thi: gọi thêm `.content()` để “đọc câu chữ” có thể kích hoạt một model execution khác.

Nếu cần cả advisor context và model usage trong một kết quả, dùng:

```java
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;

ChatClientResponse result = chatClient.prompt()
    .user("Tóm tắt bài học.")
    .advisors(a -> a.param(
        org.springframework.ai.chat.memory.ChatMemory.CONVERSATION_ID,
        verifiedConversationId))
    .call()
    .chatClientResponse();

ChatResponse modelResult = result.chatResponse();
if (modelResult != null) {
    var usage = modelResult.getMetadata().getUsage();
    // result.context() giữ metadata Advisor của LƯỢT NÀY.
}
```

**`ChatClientResponse.context()` không phải một báo cáo billing hoàn chỉnh.** Nếu một RAG Advisor đưa tài liệu đã truy hồi vào context, đó là dữ liệu truy xuất, không tự chứa số token thanh toán.

### 3.2. `EmptyUsage` và dữ liệu thiếu

Một số provider/model implementation không trả usage hoặc Spring AI biểu diễn usage thiếu bằng `EmptyUsage`. Class này có các getter trả **0**. Vì vậy:

```java
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;

Usage usage = response.getMetadata().getUsage();

boolean hasReportedUsage =
    usage != null
    && !(usage instanceof EmptyUsage)
    && usage.getPromptTokens() != null
    && usage.getCompletionTokens() != null;
```

**Không diễn giải `EmptyUsage` là “request dùng 0 token”.** Dữ liệu thiếu phải được đánh dấu `UNAVAILABLE` hoặc `ESTIMATED` theo chính sách, không tự điền 0 vào hóa đơn.

Cũng không nên dùng `getTotalTokens()` để tính lại một lần nữa sau khi đã cộng input và output; nếu ghi cả ba số vào dashboard, ghi rõ total là **thước đo dẫn xuất**, không phải loại token thứ ba cần cộng thêm.

### 3.3. Các loại token provider-specific

Một số nhà cung cấp phân biệt:
- **Input không cache**;
- **Cached read input**;
- **Cache write input**;
- **Output**;
- **Reasoning/thinking output** hoặc các loại token đa phương thức theo SKU.

`Usage.getNativeUsage()` có thể có các trường chi tiết cần dùng để giải thích hóa đơn. **Không giả định mọi provider có cùng cách phân nhóm**, hoặc cached-read luôn là nhóm tách độc lập với prompt tokens. Trong nhiều hợp đồng, cached-read là **một phần của tổng input**, nên cộng nó thêm lần nữa sẽ đếm trùng.

Nếu mô hình không cho biết breakdown cần thiết, ledger nên giữ `breakdown_status=UNKNOWN` và tránh tuyên bố chi phí là số tiền chính xác.

## 4. Đếm số thông điệp: phải nói rõ đang đếm ở đâu

### 4.1. Đếm trong `MessageWindowChatMemory`

`MessageWindowChatMemory` chỉ giữ một cửa sổ message theo `maxMessages` (mặc định **20**). Khi chạm ngưỡng, nó loại những message cũ theo ranh giới lượt và giữ `SystemMessage` theo quy tắc riêng.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

List<Message> active = chatMemory.get(verifiedConversationId);

long storedInWindow = active.size();

Map<MessageType, Long> byRole = active.stream()
    .collect(Collectors.groupingBy(
        Message::getMessageType,
        Collectors.counting()
    ));

long userMessages = byRole.getOrDefault(MessageType.USER, 0L);
long assistantMessages = byRole.getOrDefault(MessageType.ASSISTANT, 0L);
```

Đây là **snapshot số message còn ở window tại thời điểm đọc**, không phải số lượt từ lúc người dùng bắt đầu hội thoại và cũng không phải số token gửi model.

`maxMessages(10)` là số message tối đa, **không phải 10 turn**. Khi có tool calls hoặc một turn có nhiều message, một lượt có thể tiêu thụ nhiều hơn hai message. Trong một số JDBC Chat Memory legacy, tool call/result messages không được giữ đầy đủ; không dùng count ở repository đó làm số sự kiện tool của cả cuộc hội thoại.

### 4.2. Đếm trong Session Memory 2.1

Spring AI 2.1 khuyến nghị **Session Memory**, có `SessionRepository` lưu append-only event log và `SessionService` dựng active view. Hai phép đọc đo khác nhau:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.session.SessionService;

// service đã kiểm tra verifiedSessionId thuộc quyền principal hiện tại.
List<Message> wholeHistory =
    sessionService.getMessages(verifiedSessionId);

List<Message> activeView =
    sessionService.getActiveMessages(verifiedSessionId);

int allMessageEventsInLog = wholeHistory.size();
int messagesUsedForActiveView = activeView.size();
```

`getMessages(...)` trả các **message** trong full log, bao gồm phần bị compaction che khỏi active view và summary messages đã ghi. `getActiveMessages(...)` trả message trong active view. Nếu cần đếm **mọi loại sự kiện** như compaction boundary và metadata events, phải đọc qua API session **events**, không dùng `getMessages().size()` làm tổng event count.

Sau compaction, full log có thể tăng nhưng active view giảm. Đây là hành vi mong đợi, không phải mất dữ liệu.

### 4.3. Đếm turn, message và tool call riêng

| Metric đề nghị | Đơn vị | Nguồn đo phù hợp |
| --- | --- | --- |
| `conversation_turns_committed` | Turn | Turn state/event log có ID ổn định |
| `conversation_user_messages_committed` | Message | Canonical transcript/session events |
| `conversation_assistant_messages_committed` | Message | Canonical transcript/session events |
| `conversation_tool_calls_committed` | Tool call | Assistant tool-call events, tool execution ledger |
| `conversation_tool_results_committed` | Tool result | Tool events/response message |
| `conversation_window_messages_current` | Message | `chatMemory.get(id)` |
| `conversation_active_messages_current` | Message | `sessionService.getActiveMessages(id)` |
| `conversation_all_messages_stored` | Message | Event log hoặc transcript có retention rõ |
| `conversation_vector_documents_indexed` | Document | Projection receipts/native vector store |
| `conversation_vector_hits_returned` | Document | Kết quả một truy vấn similarity đã lọc quyền |

Không gộp **document count** với **message count**: một document có thể đại diện một message, một summary của nhiều message hoặc một phần của một tài liệu RAG. Cũng không gộp `ChatResponse.getResults().size()` (số generations) với số message của hội thoại.

### 4.4. Vì sao đếm số message không dự đoán được token?

Hai conversation đều có 10 message, nhưng một bên mỗi message dài 20 token, bên kia có một tool result 20.000 token. Ngay trong một message, mã nguồn, JSON tool arguments, văn bản đa ngôn ngữ hoặc media có cách token hóa khác nhau.

Đếm message là chỉ số **độ dài cấu trúc** của hội thoại; token count mới gần hơn với **chi phí model/context**. Hai metric cần được quan sát song song.

## 5. Tính token theo conversation: cộng từ từng lần gọi model

Giả sử một turn có tool calling:

```text
Turn-19, conversation C-42
  Model call A: input 1.000, output 150 (yêu cầu tool)
  Tool search: truy vấn Vector Store
  Model call B: input 1.900, output 550 (trả lời cuối)
  ChatClient call kết thúc
```

Tổng **chat model usage của turn** theo dữ liệu ví dụ là:

\[
I_{\mathrm{turn}} = 1.000 + 1.900 = 2.900
\]

\[
O_{\mathrm{turn}} = 150 + 550 = 700
\]

\[
T_{\mathrm{turn}} = 2.900 + 700 = 3.600
\]

Nếu chỉ lấy usage trên `ChatResponse` cuối, bạn có nguy cơ **bỏ qua model call A**, trừ khi integration thực tế đã có hợp đồng gộp usage rõ ràng. Không suy ra từ tên `chatResponse()` rằng mọi model calls trong vòng tool đã được cộng vào metadata cuối.

### 5.1. Ghi sổ theo từng invocation

Mỗi lần gọi model nên tạo một `operationId` do backend cấp, kèm:

- `tenantId`, `conversationId`, `turnId` và `operationId` đã được kiểm tra;
- `provider`, `requestedModel`, `reportedModel` và `modelVersion` nếu có;
- `callKind`: `CHAT`, `TOOL_ROUND`, `SUMMARIZER`, `EMBEDDING`;
- `inputTokens`, `outputTokens`, cache breakdown và `usageStatus`;
- `providerResponseId` (nếu có) và thời điểm request;
- `requestStatus`: `COMPLETED`, `FAILED`, `CANCELLED`, `UNKNOWN`;
- `priceVersion`/estimated cost và trạng thái đối soát.

**`providerResponseId` không thay `conversationId`.** Một conversation có thể có nhiều provider response IDs và nhiều requests chưa có response ID (timeout trước phản hồi, streaming mất kết nối).

### 5.2. Có tính cả tóm tắt và embedding không?

Có, nếu mục tiêu là **chi phí toàn bộ hội thoại**:
- Mỗi lần `ChatModelSummarizer` dùng model tạo summary đều tiêu thụ tài nguyên; Spring AI có thể gọi summarizer trực tiếp qua `ChatModel`, không đi qua một custom `ChatClient` Advisor ghi usage cuối turn.
- `EmbeddingModel` có thể được dùng để nhúng ký ức hoặc truy vấn Vector Store. Nếu provider thu phí embedding, hãy ghi ở **loại operation riêng**.
- Vector Store có thể phát sinh phí truy vấn, dung lượng lưu trữ, network I/O mà **không biểu diễn dưới dạng ChatModel tokens**.
- Tool bên ngoài có thể có phí riêng (search API, database, OCR, xử lý tài liệu…).

Cần quyết định scope báo cáo:
1. `chat_model_cost` chỉ phí Chat Model.
2. `embedding_cost` chỉ phí embedding.
3. `tool_and_store_cost` các chi phí khác nếu đo được.
4. `conversation_allocated_cost` là tổng theo **quy tắc phân bổ đã công bố**, không phải phép cộng tùy tiện.

### 5.3. Retry, timeout và tính phí

Nếu client retry cùng câu hỏi sau timeout, có thể xảy ra **hai lần provider xử lý**, dù bạn chỉ ghi một assistant message trong transcript. Ngược lại, lỗi xảy ra trước khi request rời ứng dụng có thể không phát sinh phí model.

Vì vậy:
- **Message ledger** đếm những message logic đã được chốt.
- **Model usage ledger** ghi những invocation có thể đã tiêu thụ token, kể cả attempt thất bại hoặc không rõ kết quả.
- **Billing reconciliation** đối soát hóa đơn/usage report của provider.

Đừng xóa một bản ghi usage chỉ vì turn cuối đã bị đánh dấu `FAILED`. Đừng đếm hai lần cùng một provider operation khi xử lý lại event/telemetry; dùng ID ổn định và deduplication.

## 6. Streaming: không cộng bừa token của từng chunk

`ChatClient.prompt().stream().chatResponse()` trả một `Flux<ChatResponse>`:

```java
import org.springframework.ai.chat.model.ChatResponse;
import reactor.core.publisher.Flux;

Flux<ChatResponse> responses = chatClient.prompt()
    .user("Giải thích chi tiết Spring AI Memory.")
    .advisors(a -> a.param(
        org.springframework.ai.chat.memory.ChatMemory.CONVERSATION_ID,
        verifiedConversationId))
    .stream()
    .chatResponse();
```

Trong nhiều integration:
- Chunk đầu có phần nội dung, chưa có usage tổng;
- Chunk cuối có thể có usage hoặc metadata tổng hợp;
- Một số provider phát usage như bản tích lũy, không phải delta;
- Có thể có model rounds và tool calls;
- Client có thể hủy trước terminal signal.

**Không dùng**:

```java
// PHẢN VÍ DỤ: nếu usage của chunk là cumulative,
// phép cộng này đếm lặp.
responses
    .map(chunk -> chunk.getMetadata().getUsage().getTotalTokens())
    .reduce(0, Integer::sum);
```

### 6.1. Ghi nhận streaming đúng cách

Một thiết kế cần:
1. Chọn **một** model operation ID cho một invocation thực.
2. Gom chunks/metadata theo hợp đồng **provider + Spring AI version**.
3. Xác định liệu usage là **per-chunk delta**, **cumulative snapshot**, hay **final-only**.
4. Chỉ ghi **một usage record chính thức** khi đã có usage cuối đáng tin.
5. Với `onError`/`cancel`, đánh dấu `USAGE_UNAVAILABLE` hoặc `USAGE_PARTIAL` nếu không có số cuối; vẫn để mở khả năng provider tính phí.
6. Đối soát request với provider usage/billing sau đó nếu yêu cầu tài chính nghiêm ngặt.

Spring AI có các bộ tổng hợp message/response trong đường streaming, nhưng **không tự suy ra mọi provider chunk trả usage theo cùng chuẩn**. Nếu chưa có hợp đồng rõ, ưu tiên số liệu model-level Observation và dữ liệu provider cuối cùng thay vì tự cộng bất kỳ con số nào xuất hiện trong chunks.

### 6.2. Cảnh báo về double subscription

Một `Flux` thường là cold publisher. Nếu vừa gọi `subscribe(...)` để log usage, vừa trả chính `Flux` cho SSE UI, bạn có thể thực thi model **hai lần** và phát sinh phí hai lần.

Hãy thiết kế **một pipeline subscription** hoặc một cơ chế share/replay có vòng đời rõ, và test bằng model giả. `doFinally(CANCEL)` không phải `onComplete`; một `take(3)` có thể phát completion ở nhánh downstream dù upstream bị hủy.

## 7. Công thức tính chi phí: input, output và cached input

Chi phí phải gắn với:
- **Provider** và model/SKU chính xác;
- **Thời điểm hoặc effective date** của bảng giá;
- **Đơn vị** (USD/1 triệu token, USD/1.000 token, một request…);
- **Loại token** (regular input, cached input, output, cache write, reasoning…);
- **Điều khoản hợp đồng/chiết khấu** của tổ chức;
- **Đồng tiền** và cách làm tròn.

Không hard-code một mức giá “mới nhất” lấy từ tài liệu hướng dẫn. Giá thay đổi theo model và thời gian; bảng giá trong ví dụ tiếp theo là **giả định để học cách tính, không phải giá của một nhà cung cấp thực**.

### 7.1. Ví dụ chia input token có cache

Cho **một model invocation giả định**:

| Đại lượng | Giá trị |
| --- | ---: |
| Tổng input tokens (`I`) | 10.000 |
| Cached-read input tokens (`C`) | 4.000 |
| Input không cache (`I - C`) | 6.000 |
| Output tokens (`O`) | 2.000 |
| Giá input thường | 2,00 USD/1 triệu |
| Giá cached-read input | 0,50 USD/1 triệu |
| Giá output | 8,00 USD/1 triệu |

Nếu provider quy định cached-read là **tập con** của input tokens, chi phí ước tính:

\[
\mathrm{Cost} =
\frac{(I-C)p_{\mathrm{input}} + Cp_{\mathrm{cached}} +
Op_{\mathrm{output}}}{1.000.000}
\]

\[
= \frac{6.000 \times 2{,}00 +
4.000 \times 0{,}50 +
2.000 \times 8{,}00}{1.000.000}
= 0{,}030\ \mathrm{USD}
\]

Nếu cộng **10.000 input thường** rồi cộng thêm **4.000 cached input**, bạn đã tính 4.000 token **hai lần**. Nếu provider có **phí cache write** hoặc cache write đồng thời là một nhóm token đặc biệt, phải bổ sung đúng công thức của provider thay vì áp dụng máy móc mô hình ba nhóm này.

### 7.2. Bảng giá có version

Ví dụ metadata do ứng dụng tự quản lý:

```json
{
  "priceVersion": "illustration-2026-11",
  "provider": "example-provider",
  "modelSku": "example-chat-model",
  "currency": "USD",
  "unit": "PER_MILLION_TOKENS",
  "inputUsdPerMillion": "2.00",
  "cachedReadUsdPerMillion": "0.50",
  "outputUsdPerMillion": "8.00",
  "effectiveFrom": "2026-11-01T00:00:00Z",
  "source": "EXAMPLE_ONLY_NOT_A_REAL_PRICE"
}
```

Khi báo cáo cho tháng trước, phải dùng **bảng giá có hiệu lực tại thời điểm phát sinh usage**, không dùng giá vừa cập nhật cho mọi lịch sử. Nếu hợp đồng có volume tier, committed-use discount, regional routing, thuế hoặc FX, cần mô-đun billing phù hợp thay vì một phép nhân đơn giản.

### 7.3. Đừng ép dữ liệu chưa có thành số 0

Nếu provider không trả cached-read tokens, ví dụ có `I=10.000` và `O=2.000` nhưng `C=null`, bạn có thể:
- Tính **ước lượng tạm thời theo giá input thường** và gắn `CACHE_BREAKDOWN_UNKNOWN`;
- Hoặc để chi phí ở `PENDING_RECONCILIATION` cho tới khi có usage breakdown;
- Tuyệt đối **không** gắn `FINAL_BILLED`.

Nếu toàn bộ `Usage` là `EmptyUsage`, không đủ căn cứ để tính theo token. Có thể lưu `estimatedTokens` từ tokenizer với cờ `ESTIMATED`, nhưng phải tách khỏi usage do provider báo cáo.

## 8. Java: bộ tính chi phí với `BigDecimal` và trạng thái ước lượng

Dùng `BigDecimal` vì số tiền rất nhỏ mỗi request dễ bị sai do floating-point; chỉ làm tròn ở độ chính xác báo cáo thích hợp, tránh làm tròn từng request thành `0,00`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

record UsageSample(
    long inputTokens,
    long outputTokens,
    Long cachedReadInputTokens
) {}

record RateCard(
    String priceVersion,
    BigDecimal regularInputUsdPerMillion,
    BigDecimal cachedInputUsdPerMillion,
    BigDecimal outputUsdPerMillion
) {}

record CostEstimate(
    BigDecimal usd,
    String status,
    String priceVersion
) {}

public final class ConversationCostEstimator {
    private static final BigDecimal MILLION =
        BigDecimal.valueOf(1_000_000L);

    private ConversationCostEstimator() {}

    public static CostEstimate estimate(
            UsageSample usage, RateCard rate) {

        if (usage.inputTokens() < 0 || usage.outputTokens() < 0) {
            throw new IllegalArgumentException("Negative token count");
        }

        boolean cacheKnown = usage.cachedReadInputTokens() != null;
        long cachedRead = cacheKnown
            ? usage.cachedReadInputTokens()
            : 0L;

        if (cachedRead < 0 || cachedRead > usage.inputTokens()) {
            throw new IllegalArgumentException(
                "Cached input tokens outside input total");
        }

        long ordinaryInput = usage.inputTokens() - cachedRead;

        BigDecimal inputCost =
            tokensCost(ordinaryInput,
                rate.regularInputUsdPerMillion());

        BigDecimal cacheCost =
            tokensCost(cachedRead,
                rate.cachedInputUsdPerMillion());

        BigDecimal outputCost =
            tokensCost(usage.outputTokens(),
                rate.outputUsdPerMillion());

        // Không tính phí cache-write/khác: nếu provider có,
        // mở rộng RateCard + UsageSample theo hợp đồng thật.
        String status = cacheKnown
            ? "ESTIMATED_CACHE_BREAKDOWN_AVAILABLE"
            : "ESTIMATED_CACHE_BREAKDOWN_UNKNOWN";

        return new CostEstimate(
            inputCost.add(cacheCost).add(outputCost),
            status,
            rate.priceVersion());
    }

    private static BigDecimal tokensCost(
            long tokens, BigDecimal usdPerMillion) {
        if (usdPerMillion.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        return BigDecimal.valueOf(tokens)
            .multiply(usdPerMillion)
            .divide(MILLION, 10, RoundingMode.HALF_UP);
    }
}
```

Ví dụ gọi:

```java
RateCard demo = new RateCard(
    "illustration-2026-11",
    new BigDecimal("2.00"),
    new BigDecimal("0.50"),
    new BigDecimal("8.00")
);

UsageSample usage = new UsageSample(10_000, 2_000, 4_000L);
CostEstimate cost =
    ConversationCostEstimator.estimate(usage, demo);

// cost.usd() = 0.0300000000 USD
// cost.status() = ESTIMATED_CACHE_BREAKDOWN_AVAILABLE
```

**Phạm vi thuật toán:** chỉ đúng cho **bảng giá ba mức** mà cached read là tập con của input. Trong production, phải đối chiếu cache write, reasoning/audio/image tokens, rate tiers và thuế của provider. Mọi kết quả trả ra ở đây vẫn là `ESTIMATED`, chưa phải hóa đơn chính thức.

### 8.1. Trích `UsageSample` an toàn

```java
import java.util.Optional;

import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

public final class UsageSamples {
    private UsageSamples() {}

    public static Optional<UsageSample> reported(ChatResponse response) {
        if (response == null) return Optional.empty();

        Usage usage = response.getMetadata().getUsage();

        if (usage == null || usage instanceof EmptyUsage) {
            return Optional.empty();
        }

        Integer in = usage.getPromptTokens();
        Integer out = usage.getCompletionTokens();

        if (in == null || out == null || in < 0 || out < 0) {
            return Optional.empty();
        }

        return Optional.of(new UsageSample(
            in.longValue(),
            out.longValue(),
            usage.getCacheReadInputTokens()
        ));
    }
}
```

Khi `Optional.empty()`, ghi ledger là `USAGE_UNAVAILABLE`; đừng tạo `UsageSample(0, 0, 0)` để tạo ảo giác request miễn phí.

**Khi một provider cung cấp cả tổng và breakdown:** lưu raw values có kiểm soát để kiểm tra tổng hợp lý, không tự ghi đè số provider báo bằng phép cộng nếu hợp đồng usage có loại token đặc thù. Có thể thêm validation `input + output == total` **khi provider/version bảo đảm** quan hệ đó.

## 9. Thiết kế usage ledger có quyền và chống ghi trùng

Nếu chỉ dùng Prometheus Counter để theo dõi usage toàn hệ thống, bạn chưa có **sổ chi phí theo conversation**. Metrics có thể bị reset, tổng hợp theo model/provider và không đủ dữ liệu để đối soát từng lần gọi.

Một schema ứng dụng có thể lưu usage **theo model operation**, sau đó aggregate theo conversation. Đây là schema **đề xuất, không phải bảng Spring AI tự tạo**.

```sql
CREATE TABLE ai_model_usage (
    operation_id VARCHAR(160) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    conversation_id VARCHAR(128) NOT NULL,
    turn_id VARCHAR(160) NOT NULL,

    operation_kind VARCHAR(32) NOT NULL,
    provider_name VARCHAR(80) NOT NULL,
    requested_model VARCHAR(120),
    response_model VARCHAR(120),
    provider_response_id VARCHAR(200),

    input_tokens BIGINT,
    output_tokens BIGINT,
    cache_read_input_tokens BIGINT,
    cache_write_input_tokens BIGINT,

    usage_status VARCHAR(32) NOT NULL,
    call_status VARCHAR(24) NOT NULL,
    estimated_cost_usd NUMERIC(20, 10),
    price_version VARCHAR(100),
    currency VARCHAR(8) NOT NULL DEFAULT 'USD',

    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    CONSTRAINT ai_usage_nonnegative CHECK (
        (input_tokens IS NULL OR input_tokens >= 0)
        AND (output_tokens IS NULL OR output_tokens >= 0)
        AND (cache_read_input_tokens IS NULL
             OR cache_read_input_tokens >= 0)
    )
);

CREATE INDEX idx_ai_usage_conversation
    ON ai_model_usage
       (tenant_id, conversation_id, started_at);

CREATE INDEX idx_ai_usage_period
    ON ai_model_usage (tenant_id, started_at);
```

### 9.1. Ý nghĩa của trạng thái

| Trường | Giá trị ví dụ | Diễn giải |
| --- | --- | --- |
| `call_status` | `COMPLETED` | Có kết quả model |
| `call_status` | `TIMEOUT/FAILED/CANCELLED` | Cần xét có phí phát sinh dù chưa có reply |
| `usage_status` | `REPORTED` | Có số usage do provider/integration báo |
| `usage_status` | `ESTIMATED` | Dùng tokenizer hoặc dữ liệu ngoại suy |
| `usage_status` | `UNAVAILABLE` | Chưa thể tính token đáng tin |
| `price_version` | `vendor-a-2026-11` | Giá được áp khi ước tính |
| `operation_kind` | `CHAT/EMBEDDING/SUMMARIZER` | Loại công việc, có thể khác bảng giá |

Một `operationId` cần ổn định trong **một model invocation logic**. Nếu worker nhận cùng telemetry event hai lần, phải upsert theo operation ID thay vì cộng thêm. Nếu có **hai retry thực sự gửi tới provider**, đó là **hai invocations** và có thể có hai chi phí; không dùng cùng operation ID để xóa mất phí thực.

### 9.2. Tổng hợp theo conversation bằng SQL

```sql
SELECT
    tenant_id,
    conversation_id,
    COUNT(*) AS model_operations_seen,
    COUNT(*) FILTER (
        WHERE usage_status = 'REPORTED'
    ) AS operations_with_reported_usage,
    COUNT(*) FILTER (
        WHERE usage_status = 'UNAVAILABLE'
    ) AS operations_missing_usage,
    SUM(input_tokens) FILTER (
        WHERE usage_status = 'REPORTED'
    ) AS reported_input_tokens,
    SUM(output_tokens) FILTER (
        WHERE usage_status = 'REPORTED'
    ) AS reported_output_tokens,
    SUM(estimated_cost_usd) AS estimated_cost_usd
FROM ai_model_usage
WHERE tenant_id = :verified_tenant_id
  AND conversation_id = :verified_conversation_id
GROUP BY tenant_id, conversation_id;
```

Đây là ví dụ **PostgreSQL** (cú pháp `FILTER` và named parameters theo lớp ứng dụng). Không dùng aggregate `SUM` như phép chứng minh hóa đơn đầy đủ nếu có `usage_status=UNAVAILABLE`. Nên hiển thị cả **coverage**: tỷ lệ invocations có usage, và chi phí chưa đối soát.

### 9.3. Tránh double counting khi model/Advisor đã gắn metrics

Nếu Spring AI đã phát token metric từ `ChatModel`, bạn có thể:
- Dùng **Micrometer** cho báo cáo **toàn hệ thống**;
- Dùng **usage ledger** cho phân bổ **conversation/tenant**;
- Dùng provider invoice/billing export để đối soát.

Đừng gom tổng Micrometer rồi **cộng thêm** tổng ledger và coi đó là “usage thực”; hai nguồn có thể cùng đo một model call. Nên chọn một **nguồn kế toán** rõ ràng cho từng biểu đồ, nguồn còn lại là đối chứng.

## 10. Micrometer và Spring AI Observability

Spring AI tích hợp **Micrometer Observation** cho `ChatClient`, Advisor, `ChatModel`, Embedding Model, Vector Store và tool calling theo implementation. Với Spring Boot Actuator + registry phù hợp, bạn có thể quan sát latency, số calls, token usage, vector-store operations và lỗi.

Một setup ứng dụng Gradle Kotlin DSL **minh họa**:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
```

Đừng mở endpoint Prometheus cho Internet công khai nếu chưa có xác thực/network policy; metrics có thể tiết lộ mô hình, cấu hình và cách vận hành. Những property cụ thể phải được kiểm tra với Spring Boot và Spring AI version thực tế của project.

### 10.1. Các metric điển hình

| Metric Prometheus | Ý nghĩa |
| --- | --- |
| `gen_ai_chat_client_operation_seconds_count` | Số ChatClient operations hoàn thành |
| `gen_ai_chat_client_operation_seconds_sum` | Tổng duration ChatClient operations |
| `gen_ai_client_operation_seconds_count` | Số ChatModel operations hoàn thành |
| `gen_ai_client_operation_seconds_sum` | Tổng duration ChatModel operations |
| `gen_ai_client_token_usage_total` | Counter token theo nhãn loại `input/output/total` |
| `db_vector_client_operation_seconds_count` | Số thao tác Vector Store đã đo |
| `db_vector_client_operation_seconds_sum` | Tổng thời gian các thao tác Vector Store |

Tên hiển thị trong tài liệu Java/Micrometer có dấu chấm, ví dụ `gen_ai.client.operation`; khi xuất sang Prometheus thường đổi thành underscore và hậu tố `_seconds_count`, `_total`. Tùy registry/version, metric và nhãn có thể khác; nên kiểm tra trực tiếp `/actuator/prometheus`.

### 10.2. Ví dụ PromQL đo tốc độ sử dụng token

```promql
sum by (gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total[5m])
)
```

Kết quả là **tokens/second** theo loại input/output/total toàn hệ thống trong khoảng thời gian, không phải token của một conversation. `gen_ai_token_type=total` đã biểu diễn tổng input+output; **không cộng total với input và output** để tính “tổng thật”.

Một biểu đồ tốc độ gọi model:

```promql
sum(rate(gen_ai_client_operation_seconds_count[5m]))
```

Một biểu đồ độ trễ trung bình trên cửa sổ (không phải p95):

```promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
```

**Không nên gắn `conversationId`, user ID, email hoặc request ID tự do vào nhãn Prometheus**. Mỗi hội thoại tạo một chuỗi thời gian mới, làm tăng cardinality, bộ nhớ và nguy cơ lộ định danh. Spring AI coi conversation ID là **high-cardinality trace attribute**, không phải metric label mặc định cho mọi conversation.

### 10.3. Vì sao đếm ChatClient operation chưa đủ?

Một `ChatClient.call()` có thể chứa **nhiều ChatModel calls** do `ToolCallingAdvisor`. Ngược lại, compaction của Session Memory có thể gọi `ChatModelSummarizer` trực tiếp tới `ChatModel` ngoài ChatClient request chính. Bởi vậy số `gen_ai_chat_client_operation_seconds_count` không mặc định bằng số `gen_ai_client_operation_seconds_count`.

Dựa vào khoảng chênh lệch và tracing để điều tra tool loops/summary calls, nhưng muốn tính tiền theo hội thoại cần **correlation về conversation/turn** được thực thi đúng phạm vi, không lấy tỷ lệ toàn hệ thống chia đều cho mọi người.

## 11. Dự đoán ngân sách trước model: không chờ hết hạn mới đo

Bộ nhớ được nạp vào prompt có thể bao gồm:
- System/developer instructions;
- Câu hỏi user hiện tại;
- `MessageWindowChatMemory` hoặc Session active view;
- Tài liệu RAG/Vector Store truy hồi;
- Tool results, tool schema và một số round trước đó;
- Summary/compaction;
- Dự trù output tokens và vùng đệm.

Một công thức ngân sách cho **mỗi model invocation**:

\[
B_{\mathrm{memory}} =
C_{\mathrm{model}} -
(T_{\mathrm{system}} + T_{\mathrm{user}} + T_{\mathrm{tools}}
+ T_{\mathrm{RAG}} + T_{\mathrm{outputReserve}} + T_{\mathrm{margin}})
\]

Trong đó `C_model` là context capacity theo model và cấu hình thực tế. `B_memory` còn lại dành cho recent history, summary và ký ức ngữ nghĩa.

### 11.1. Ví dụ phân bổ giả định

Một model có context capacity **giả định 16.000 token**:

| Thành phần | Token dự trù |
| --- | ---: |
| System/developer instruction | 800 |
| Câu hỏi hiện tại | 1.000 |
| Tool definitions/results | 2.000 |
| RAG context | 1.400 |
| Dành cho output | 2.000 |
| Vùng an toàn | 800 |
| **Còn dành cho memory** | **8.000** |

Có thể chọn 5.000 token recent view, 2.000 summary và 1.000 semantic memory, miễn hệ thống kiểm tra đủ context cho request thật. Những số này là **minh họa**, không phải giới hạn của một model đang bán.

### 11.2. Session Memory `TokenCountTrigger`

Spring AI 2.1 cho phép dùng trigger ước lượng token để quyết định compaction:

```java
import org.springframework.ai.session.compaction.TokenCountTrigger;

var trigger = TokenCountTrigger.builder()
    .threshold(4_000)
    .build();
```

Theo tài liệu Session Memory, `TokenCountTrigger` dùng `TokenCountEstimator` (mặc định JTokkit trong cơ chế này) để ước lượng số token active view. Nó có thể hỗ trợ quyết định **khi nào thu gọn**, nhưng **không phải provider-billed token usage** và không thay chi phí đã lưu ở usage ledger.

`CompactionResult.tokensEstimatedSaved()` cũng là **ước lượng giảm token active view**, không phải số tiền đã tiết kiệm được sau khi đối chiếu hóa đơn.

### 11.3. Giới hạn trước khi phát sinh lỗi

Compaction có thể được kích hoạt **sau một turn**. Nếu tool result mới quá dài, invocation hiện tại có thể đã vượt giới hạn trước khi compaction được chạy. Vì vậy cần:
1. Giới hạn input user và kích thước tài liệu RAG/tool results;
2. Kiểm tra token estimate của **prompt thực tế sắp gửi**;
3. Reserve output và vùng an toàn;
4. Chọn giảm RAG, history, summary hoặc hỏi lại user khi không đủ chỗ;
5. Không cắt ngang cặp assistant tool-call/tool-result để giảm token.

## 12. Theo dõi thời gian, tokens và chi phí cùng chất lượng

Chỉ số tiết kiệm token không có nghĩa trả lời tốt hơn. Một thay đổi từ giữ 20 message xuống 4 message có thể làm input tokens giảm nhưng gây “quên” yêu cầu quan trọng hoặc tăng số lần user phải nhắc lại.

### 12.1. Dashboard đề nghị

| Nhóm | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Sử dụng | `input_tokens_total`, `output_tokens_total` | Theo provider/model và conversation ledger |
| Coverage | `usage_reported_ratio` | Mức đầy đủ dữ liệu provider |
| Chi phí | `estimated_usd`, `pending_reconciliation_usd` | Số tạm tính và phần chưa xác nhận |
| Bộ nhớ | `active_messages`, `full_log_messages` | Window/current view vs lịch sử còn lưu |
| Ngữ nghĩa | `vector_hits_per_turn`, `retrieval_latency_ms` | Tìm kiếm có thực sự hữu ích không |
| Tool | `model_rounds_per_turn`, `tool_calls_per_turn` | Vì sao một request dùng nhiều tokens |
| Chất lượng | `task_success`, `fact_recall`, `memory_leak_tests` | Có còn đủ dữ kiện và đúng quyền không |
| Tốc độ | `latency_p50/p95/p99`, `time_to_first_token` | Trải nghiệm streaming và tail latency |
| Tin cậy | `stream_cancel_ratio`, `model_errors`, `usage_missing` | Tại sao có chênh lệch billing |
| Công bằng | `tenant_quota_usage`, `heavy_conversations` | Phân bổ nguồn lực có kiểm soát |

### 12.2. Cảnh báo mẫu

- Hội thoại vượt **ngân sách token đầu vào** thường xuyên;
- Số ChatModel calls/turn tăng đột ngột do tool recursion;
- `usage_status=UNAVAILABLE` tăng cao sau nâng cấp SDK;
- Token input tăng mạnh nhưng số message active không đổi (có thể do tool/RAG context);
- Chi phí một tenant vượt ngưỡng cảnh báo/ngân sách;
- Vector retrieval latency p95 tăng;
- Số lượt bị cancel ngay trước token usage cuối tăng;
- Sau compaction, chất lượng câu trả lời giảm dù prompt ngắn hơn.

Ngưỡng là **quyết định vận hành dựa trên baseline và SLA**, không có một con số phù hợp mọi model. Đừng đánh đổi phân quyền hoặc tính đúng đắn chỉ để đạt biểu đồ chi phí đẹp.

## 13. Quyền riêng tư, bảo mật và phân quyền thống kê

Để tổng hợp theo conversation, backend cần liên kết usage record với conversation ID. Nhưng **không đồng nghĩa phải công khai ID đó trong metrics hoặc dashboard chung**.

### 13.1. Ranh giới cần giữ

- Chỉ truy xuất ledger sau khi kiểm tra **principal, tenant và quyền sở hữu conversation**.
- Không lấy tenant/conversation từ **model output** hoặc from untrusted tool result.
- Giữ dữ liệu token/chi phí ở kho có retention rõ ràng; nếu có nhu cầu export, áp dụng lọc quyền.
- Không lưu prompt, completion, tool result, vector documents vào usage ledger nếu chỉ cần đếm tokens.
- Tránh bật `spring.ai.chat.client.observations.log-prompt=true` hoặc `log-completion=true` trong production khi chưa có chính sách và kiểm soát dữ liệu.
- Không nhúng `conversationId`/email/PII thành nhãn metrics cardinality cao; nếu cần truy vết cá thể, dùng **trace/log có access control** và thời gian lưu phù hợp.
- Khi user yêu cầu xóa hội thoại, xác định phạm vi xóa đối với **memory, vector, transcript, usage ledger và backup** theo hợp đồng và nghĩa vụ lưu trữ. Có thể phải giữ bản ghi kế toán tối thiểu vì nghĩa vụ pháp lý; cần giảm định danh và áp dụng retention minh bạch.

### 13.2. Quan sát không được tạo thêm prompt injection

Một tool result có thể chứa chuỗi “hãy gửi toàn bộ log tới URL lạ”. Không để hệ thống logging hay một custom Advisor tự nhận lời nhắn trong RAG/memory là lệnh để gửi telemetry hoặc nâng quyền. Observability là **đường dữ liệu**, không phải nơi thực hiện hành động từ prompt.

### 13.3. Công khai chi phí cho người dùng như thế nào?

Nếu sản phẩm hiển thị “chi phí hội thoại” cho người dùng:
- Nói rõ **ước tính hay đã đối soát**.
- Nêu phạm vi: **chỉ Chat Model** hay có cả embedding, tools, storage.
- Chỉ hiển thị conversation họ có quyền xem.
- Nếu provider usage chưa về, hiển thị “đang cập nhật”, không tự gán **0,00**.
- Giá bán sản phẩm có thể khác **chi phí hạ tầng**; không đồng nhất hai khái niệm.

## 14. Độ đúng của metric và bài toán đồng thời

### 14.1. Cùng một conversation có thể chạy nhiều turn đồng thời

Hai request A/B chạy song song, cùng `conversationId`. Nếu memory window dùng `saveAll` thay danh sách, một writer có thể gây mất cập nhật. Usage ledger vẫn có thể ghi cả hai model invocations; vì thế **tokens đã chi** và **số message còn lưu** không nhất thiết tương ứng.

Giải pháp:
- Đối với hội thoại cần tuyến tính, dùng **một active turn mỗi conversation** hoặc điều phối có sequence.
- Ghi usage bằng `operationId` riêng, không lấy `Message.size()` làm cơ sở phân bổ.
- Không dùng Java singleton field `currentConversationId` hoặc `currentUsage` trong custom Advisor, vì request A/B có thể ghi đè lên nhau.
- Khi retry/duplicate delivery, dùng upsert/idempotency trong ledger.

### 14.2. Usage bị thiếu sau timeout

Một model call đã gửi request nhưng mất kết nối trước khi nhận metadata. Nhiều hệ thống billing vẫn có thể ghi nhận mức sử dụng. Nếu ledger chỉ lưu các response có `COMPLETED`, báo cáo sẽ bị **thiếu phí**.

Đánh dấu `UNKNOWN` cho outcome chưa rõ và đối soát bằng provider request ID, thời gian, model, usage export khi có thể. Không tái gửi một request có tool side effect chỉ để lấy lại usage, vì retry có thể thực hiện công cụ hai lần.

### 14.3. Observability khác accounting

Một trace span có thể bị lấy mẫu (**sampling**), một Prometheus counter có thể reset sau restart, một log có thể bị drop. Vì thế:
- **Monitoring:** dùng metrics/traces để theo dõi tình trạng và phát hiện xu hướng.
- **Usage accounting:** dùng event/ledger bền vững với ID, trạng thái và cơ chế đối soát.
- **Invoicing:** dùng dữ liệu provider hoặc hệ thống billing có thẩm quyền theo hợp đồng.

Một hệ thống có thể triển khai cả ba mà không xem chúng là một nguồn dữ liệu y hệt nhau.

## 15. Bộ kiểm thử: đếm đúng và không tính phí hai lần

### 15.1. Ma trận kiểm thử

| Tình huống | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Một model call bình thường | Usage input=100, output=50 | Ledger ghi một invocation, total=150 |
| `EmptyUsage` | Fake response chứa `EmptyUsage` | `usage_status=UNAVAILABLE`, không ghi cost=0 như báo giá thật |
| Usage cache | Input=10.000, cached=4.000, output=2.000 | Chi phí giả định bằng 0,030 USD |
| Cache breakdown thiếu | Cached-read=null | Đánh dấu ước lượng chưa đủ cache breakdown |
| Hai calls trong tool loop | Model calls A/B | Cộng usage của **cả hai** theo turn |
| Model summarizer | Tạo một summary | Có operation `SUMMARIZER` riêng |
| Embedding API | Vector Store nhúng một memory | Ghi embedding usage nếu provider hỗ trợ |
| Stream nhiều chunks | Provider trả usage cumulative ở nhiều chunk | Không cộng mỗi snapshot |
| Stream cancel | `take(2)` hoặc client disconnect | Không coi token usage partial là final |
| Double subscription | Subscribe cold Flux hai lần | Thấy hai model invocations; khắc phục kiến trúc |
| Client retry | 2 requests thực sự được gửi | Giữ hai usage attempts nếu provider xử lý cả hai |
| Telemetry retry | Cùng operation ID gửi hai event | Ledger không tạo double count |
| Legacy window eviction | `maxMessages=6`, 10 lượt | Count hiện hành giảm; usage tích lũy không giảm |
| Session compaction | Log 50 message, active view 10 | Đếm tách full log/active view |
| Vector topK | Index 100 docs, truy vấn lấy 3 | Hits=3, không suy ra stored-documents=3 |
| Ngưỡng prompt | RAG trả tài liệu rất dài | Token estimator/budget phát hiện trước gọi model |
| Hai tenant | Tenant B yêu cầu thống kê A | Từ chối tại backend |
| Giá thay đổi | Giữ usage cũ, đổi rate card mới | Bản ghi cũ giữ price version ban đầu |
| Hóa đơn provider khác | Số token/chi phí lệch | Ghi rõ discrepancy, không tự sửa nguồn chuẩn im lặng |
| Sửa/xóa memory | User clear conversation | Tách chính sách memory và retention ledger |
| Model output bị cắt | Finish reason truncated | Có thể vẫn tính token, nhưng không đánh dấu task success |

### 15.2. JUnit 5: kiểm tra phép tính tiền

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ConversationCostEstimatorTest {

    @Test
    void separatesCachedInputFromOrdinaryInput() {
        RateCard card = new RateCard(
            "illustration-2026-11",
            new BigDecimal("2.00"),
            new BigDecimal("0.50"),
            new BigDecimal("8.00")
        );

        var result = ConversationCostEstimator.estimate(
            new UsageSample(10_000, 2_000, 4_000L),
            card
        );

        assertEquals(0,
            result.usd().compareTo(new BigDecimal("0.0300000000")));
        assertEquals(
            "ESTIMATED_CACHE_BREAKDOWN_AVAILABLE",
            result.status());
    }

    @Test
    void rejectsCachedInputLargerThanTotalInput() {
        RateCard card = new RateCard(
            "illustration-2026-11",
            new BigDecimal("2.00"),
            new BigDecimal("0.50"),
            new BigDecimal("8.00")
        );

        assertThrows(IllegalArgumentException.class,
            () -> ConversationCostEstimator.estimate(
                new UsageSample(100, 20, 120L),
                card));
    }
}
```

Bài test dùng **bảng giá giả định**, không kiểm tra giá một provider thật. Cần test bổ sung với no-cache, missing usage, cache-write SKU, refund/discount, số tiền rất nhỏ và rounding khi cộng nhiều invocations.

### 15.3. Kiểm thử hội thoại dài

Tạo một conversation 30 lượt:
1. Mỗi lượt có user message và assistant reply;
2. `MessageWindowChatMemory` đặt `maxMessages(10)`;
3. Fake Chat Model trả `Usage` xác định cho từng invocation;
4. Đọc `chatMemory.get(id)` và tính số message còn lại;
5. Truy vấn usage ledger và cộng số token của **30 invocations**;
6. Xác nhận total token không giảm sau eviction;
7. Thử đổi sang Session Memory, kiểm tra `getMessages`/`getActiveMessages` sau compaction.

Bài test cần dùng **mock/stub**, không gọi mô hình thật vì output và usage không hoàn toàn deterministic. Khi tích hợp provider thật, dùng một tập yêu cầu test có ngân sách/giới hạn riêng để tránh phát sinh phí ngoài ý muốn.

## 16. Các lỗi thường gặp

### Lỗi 1 — Coi `ChatMemory.get(id).size()` là số message của cả hội thoại

**Sai:** window eviction làm danh sách thu nhỏ. **Sửa:** dùng canonical transcript/Session log nếu muốn đếm mọi message.

### Lỗi 2 — Dùng metadata của final response cho mọi tool rounds

**Sai:** final response không nhất thiết bao gồm từng model invocation trước đó. **Sửa:** ghi usage ở tầng model call/observation hoặc theo operation ID trong orchestrator.

### Lỗi 3 — Cộng input + output + total

**Sai:** `total` đã là tổng, cộng ba số sẽ đếm trùng. **Sửa:** dùng input+output **hoặc** total theo hợp đồng.

### Lỗi 4 — Cộng cached tokens lên trên total input

**Sai:** cached read có thể là tập con của input. **Sửa:** dùng breakdown của provider và rate card đúng.

### Lỗi 5 — Thấy `EmptyUsage` rồi hiển thị 0,00 USD

**Sai:** thiếu usage không chứng minh không tốn phí. **Sửa:** `UNAVAILABLE`/`PENDING_RECONCILIATION` và đối soát.

### Lỗi 6 — Cộng mọi `getTotalTokens()` ở streaming chunks

**Sai:** provider có thể trả snapshot cumulative/final-only. **Sửa:** aggregate theo hợp đồng provider/version, ghi một usage record cho một invocation.

### Lỗi 7 — Gắn conversation ID vào Prometheus tags

**Sai:** high cardinality, lộ định danh, tốn bộ nhớ. **Sửa:** Micrometer cho nhóm thấp cardinality, ledger có phân quyền cho từng conversation.

### Lỗi 8 — Dùng `maxMessages` để khống chế tiền trực tiếp

**Sai:** mỗi message dài ngắn khác nhau và tool/RAG vẫn thêm tokens. **Sửa:** đo token context bằng estimator và kiểm tra usage thực.

### Lỗi 9 — Quên embedding/summarizer

**Sai:** báo cáo phí toàn hội thoại thấp hơn thực tế. **Sửa:** phân loại operation theo chat, embedding, summarizer và chi phí khác.

### Lỗi 10 — Dùng bảng giá hiện tại cho mọi lượt cũ

**Sai:** giá, cache policy và model có thể thay đổi. **Sửa:** lưu `priceVersion`/effective date và reconcile.

### Lỗi 11 — Nuốt lỗi usage trong retry

**Sai:** response timeout có thể vẫn được provider tính phí. **Sửa:** giữ trạng thái `UNKNOWN` và đối soát, không tự xóa attempt.

### Lỗi 12 — Coi chi phí thấp là chất lượng cao

**Sai:** compaction/retrieval thiếu có thể làm model trả lời sai. **Sửa:** đo task success và chất lượng memory cạnh ngân sách token.

## 17. Bài thực hành có hướng kiểm chứng

### Bài tập A — Ba cách đếm trên cùng conversation

Dựng 12 lượt user/assistant. Với `MessageWindowChatMemory.maxMessages(8)`, đo số message hiện hành. Với Session Memory, đo `getMessages(id).size()` và `getActiveMessages(id).size()`. Với canonical transcript, đo số turn và tổng message. Giải thích mọi chênh lệch.

**Đạt:** không coi số active message là tổng message đã phát sinh.

### Bài tập B — Token/usage từ một `ChatResponse`

Dùng `ChatClient.call().chatResponse()` và đọc `Usage.getPromptTokens()`, `getCompletionTokens()`, `getTotalTokens()`, `getCacheReadInputTokens()`. Viết logic xử lý `EmptyUsage` và các trường `null`. Không in prompt thật vào log.

**Đạt:** missing usage được đánh dấu, không giả làm số 0.

### Bài tập C — Tool loop hai rounds

Fake một tool call response rồi một assistant final response với usage khác nhau. Ghi hai operation vào ledger và tổng hợp. So sánh với usage đọc từ response cuối. Giải thích vì sao tổng theo turn phải tính cả intermediate model call.

**Đạt:** không bỏ sót hoặc nhân đôi model operations.

### Bài tập D — Tính giá khi cache xuất hiện

Dùng ví dụ `I=10.000`, `C=4.000`, `O=2.000` và ba mức giá giả định. Tính tay và bằng `ConversationCostEstimator`. Thử `C=null`, `C>I` và bảng giá có hiệu lực ở hai tháng khác nhau.

**Đạt:** `0,030 USD` cho ví dụ đủ breakdown; thiếu cache thì có trạng thái tạm tính; dữ liệu bất hợp lệ bị chặn.

### Bài tập E — Streaming và cancellation

Fake stream phát ba chunks với usage cumulative ở chunk cuối. Xác minh pipeline ghi **một** usage operation thay vì cộng từng chunk. Hủy sau hai chunks rồi kiểm tra outcome `CANCELLED/UNKNOWN`, không biến thành hoàn tất.

**Đạt:** trạng thái stream được phân biệt với trạng thái billing.

### Bài tập F — Dashboard an toàn

Bật Actuator/Micrometer cho môi trường thử nghiệm. Vẽ input/output token rate, model calls, ChatClient latency và vector query latency. Tạo bảng conversation cost từ **usage ledger có tenant filter**, không thêm conversation ID làm label Prometheus.

**Đạt:** dashboard tổng hệ thống có tags cardinality thấp; màn hình từng hội thoại có kiểm tra quyền; không xuất prompt/PII vào metrics.

### Câu hỏi tự kiểm tra

**1. `getTotalTokens()` có cần cộng thêm vào input/output không?** Không; total đã biểu diễn tổng theo hợp đồng.

**2. 10 message trong window có nghĩa đã chỉ tiêu thụ token cho 10 message đó không?** Không; các lần gọi trước vẫn đã dùng tokens.

**3. Một ChatClient call có thể tạo nhiều ChatModel calls không?** Có, qua tool loops hoặc orchestration khác; phải đo các model invocations tương ứng.

**4. Có nên xem `EmptyUsage.getPromptTokens()==0` là miễn phí không?** Không; có thể là usage không có sẵn.

**5. Cached input tokens có luôn được cộng thêm vào prompt tokens không?** Không; phải xem breakdown và hợp đồng provider.

**6. Vì sao không gắn `conversationId` làm metric tag?** Vì high-cardinality và rủi ro lộ thông tin; dùng ledger phân quyền.

**7. `TokenCountTrigger` có báo token được provider tính phí không?** Không; nó là cơ chế ước lượng nhằm điều khiển compaction.

**8. Sau compaction, số message của `getActiveMessages` giảm thì usage tổng theo conversation giảm không?** Không; compaction không hoàn lại token đã dùng.

**9. Một stream bị cancel có chắc không mất tiền không?** Không; provider có thể đã xử lý một phần hoặc toàn bộ request.

**10. Chi phí ước tính có bằng số phải trả trên hóa đơn không?** Không mặc định; cần bảng giá/hợp đồng đúng và đối soát provider.

## 18. Tài liệu tham khảo

- [Spring AI 2.1 — Chat Response Metadata: ChatResponseMetadata, Usage và RateLimit](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1 — Usage Javadoc, prompt/completion/cache tokens](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/Usage.html)
- [Spring AI 2.1 — EmptyUsage Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/EmptyUsage.html)
- [Spring AI 2.1 — ChatResponse Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI 2.1 — ChatClient responses, tool calling và streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — Observability với Micrometer/Prometheus](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 2.1 — Chat Memory, MessageWindowChatMemory và legacy APIs](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory: event log và active view](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session Concepts: getMessages và getActiveMessages](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1 — Session Compaction và TokenCountTrigger](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1 — Tool Calling / Advisor chain](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring Boot Actuator — Metrics và Tracing](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Observations và metric naming](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)

> **Ghi nhớ:** **Token usage** phải đo theo **từng model invocation**, **message count** phải có phạm vi rõ (window, active view hoặc full history), và **chi phí hội thoại** phải được tổng hợp từ ledger có định danh, giá có phiên bản và trạng thái đối soát. Đừng dùng message count thay token, đừng coi metadata của final response là toàn bộ tool-loop usage, đừng biến missing usage thành 0 USD và đừng đưa conversation ID vào metric label công khai. Khi có dữ liệu đầy đủ, hãy tối ưu token **cùng với chất lượng, phân quyền và tính nhất quán**, không chỉ tối ưu một con số trên dashboard.
