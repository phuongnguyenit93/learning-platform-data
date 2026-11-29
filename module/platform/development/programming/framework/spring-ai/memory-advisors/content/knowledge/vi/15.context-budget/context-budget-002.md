# Ước lượng số token trước khi gửi yêu cầu tới mô hình

Trong module **SPRING_AI_MEMORY_ADVISORS**, bộ nhớ hội thoại giúp một trợ lý Spring AI nhớ thông tin giữa các lượt. Nhưng chính ngữ cảnh được bổ sung bởi `ChatMemory`, `ChatMemoryRepository` và các `Advisor` của `ChatClient` cũng tiêu thụ token. Nếu chỉ cấu hình `MessageWindowChatMemory.maxMessages(20)` rồi mặc định cho rằng prompt “không quá dài”, ứng dụng có thể vượt cửa sổ ngữ cảnh của mô hình, gặp lỗi từ nhà cung cấp hoặc phát sinh chi phí ngoài dự kiến.

Bài học thuộc chương **Ngân sách ngữ cảnh**, tập trung vào câu hỏi: **làm thế nào ước lượng số token *trước khi* gửi request tới LLM, quyết định phần nào được giữ, và đối chiếu với số token thực tế sau khi model trả lời?**

Sau bài này, bạn có thể:

- Phân biệt *token đầu vào*, *token dự trữ cho đầu ra*, *context window* và *token thực tế được tính phí*.
- Tính ngân sách theo thành phần: system prompt, câu hỏi mới, chat history, RAG, tool definitions, tool results và overhead giao thức.
- Sử dụng `TokenCountEstimator`/`JTokkitTokenCountEstimator` của Spring AI để ước lượng phần văn bản trước request; biết lúc nào ước lượng không đủ chính xác.
- Thiết kế chính sách cắt lượt cũ, thu gọn tài liệu truy xuất, tóm tắt và từ chối request nếu vẫn vượt mức.
- Đo usage qua `ChatResponse`, điều chỉnh biên an toàn và lập kế hoạch Session Memory khi chuyển sang Spring AI 2.1.

> **Phạm vi:** ví dụ dựa trên API Spring AI 1.x–2.1 và các tài liệu chính thức ở cuối bài. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã deprecated, dự kiến loại bỏ ở 3.0.0; `Session Memory` cung cấp cơ chế cửa sổ/compaction theo ước lượng token. Bản thân token limit, cách tokenize, chi phí và format gửi model **phụ thuộc model/provider cụ thể**, không có một con số đúng cho tất cả.

## 1. Token và context window: điều phải biết trước tiên

**Token** là đơn vị mà bộ mã hóa (*tokenizer*) của mô hình sử dụng để biểu diễn đầu vào và đầu ra. Một token không nhất thiết là một từ, ký tự hoặc một số byte cố định.

Ví dụ cùng một câu:

```text
"Xin chào, tôi đang học Spring AI."
```

Số token phụ thuộc **tokenizer** được gán cho model. Đặc biệt, tiếng Việt có dấu, chuỗi JSON, emoji, tên hàm Java, URL và mã nguồn không tuân theo một tỷ lệ “x ký tự bằng 1 token” cố định. Không nên lấy `String.length()` rồi chia một hằng số để cam kết không bao giờ vượt giới hạn.

**Context window** là lượng ngữ cảnh mà một request hoặc một bước sinh của model có thể xử lý. Với nhiều API chat, tổng số token đầu vào và phần đầu ra được tạo hoặc dự trữ cần nằm trong các giới hạn provider công bố. Một số provider còn quy định **giới hạn đầu vào, giới hạn đầu ra hoặc reasoning tokens riêng**.

Phân biệt các đại lượng:

| Đại lượng | Nghĩa | Biết trước hay sau lời gọi? |
| --- | --- | --- |
| `C` — Context capacity | Giới hạn theo model/version/provider và loại request. | Phải tra cấu hình/tài liệu model trước khi gọi. |
| `I_est` — Estimated input | Dự đoán token của tất cả phần đầu vào mà model sẽ nhận. | Ước lượng trước khi gọi. |
| `O_reserve` — Output reserve | Phần dự trữ cho câu trả lời/tool call/reasoning theo yêu cầu. | Do server đặt trước, không phải con số tiêu thụ chắc chắn. |
| `S_margin` — Safety margin | Biên dự phòng cho overhead không biết trước, tokenizer mismatch và biến động dữ liệu. | Do ứng dụng thiết kế. |
| `I_actual` — Actual prompt tokens | Số token đầu vào provider thực tế ghi nhận. | Thường chỉ có sau khi model xử lý, khi provider trả usage. |
| `O_actual` — Actual output tokens | Token đầu ra thực tế; tùy provider có reasoning hoặc token phụ trợ. | Sau khi gọi, nếu có usage metadata. |

**Không nhầm** context window với hạn mức token/phút, request/phút, quota thanh toán hoặc số token đã cache. Một prompt được cache có thể được tính phí khác nhưng **vẫn chiếm dung lượng ngữ cảnh**.

## 2. Công thức ngân sách và ví dụ tính tay

Đặt:

\[
I_{\text{budget}} = C - O_{\text{reserve}} - S_{\text{margin}}
\]

Với request hiện tại, ước lượng:

\[
I_{\text{est}} = T_{\text{system}} + T_{\text{history}} + T_{\text{user}} + T_{\text{RAG}} + T_{\text{tool schemas}} + T_{\text{tool results}} + T_{\text{overhead}}
\]

Điều kiện **dự kiến** an toàn:

\[
I_{\text{est}} \le I_{\text{budget}}
\]

Nếu không thỏa, **không** gửi request theo nguyên dạng: cần giảm ngữ cảnh hoặc từ chối. Kể cả khi thỏa, đây vẫn chỉ là một *ước lượng*, không phải bảo chứng chính thức của provider.

### Ví dụ: model có ngưỡng giả định 8.192 token

Các số sau **chỉ là ví dụ bài tập**, không tuyên bố model nào cũng có context 8.192.

```text
Giới hạn ngữ cảnh giả định (C)          8.192 token
Dự trữ phản hồi (O_reserve)           1.024 token
Biên an toàn (S_margin)                 256 token
-----------------------------------------------
Ngân sách đầu vào I_budget            6.912 token

System / chính sách ứng dụng             500
Câu hỏi hiện tại                         700
Tool definitions                         400
RAG (các đoạn đã chọn)                 2.100
Overhead role/định dạng                  150
-----------------------------------------------
Các phần cố định tạm tính              3.850 token
Phần còn cho history                   3.062 token
```

Vậy lịch sử hội thoại đang giữ phải được chọn sao cho **ước lượng không vượt 3.062 token**. Nếu `ChatMemory.get(conversationId)` đang có 20 message chiếm 4.500 token, cần loại/bớt/tóm tắt một phần; việc `maxMessages(20)` chưa vượt **không** giúp request này hợp lệ.

Với một model khác có giới hạn đầu ra nhỏ hơn, hoặc request chứa media/tool result lớn hơn, công thức và ngân sách sẽ thay đổi. Luôn lấy ngưỡng từ **model đã chọn tại thời điểm runtime** hoặc cấu hình provider đã được duyệt, không hard-code một ngưỡng chung cho mọi model.

## 3. Những thành phần phải tính trước khi gọi ChatClient

Một request `ChatClient` có thể thay đổi đáng kể sau khi đi qua Advisor chain. Đừng ước lượng chỉ từ `userQuestion` trong controller.

```mermaid
flowchart TD
    A["Câu hỏi người dùng"] --> B["Xác thực + quyết định model/budget"]
    B --> C["Memory Advisor: thêm history"]
    C --> D["RAG Advisor: thêm tài liệu"]
    D --> E["Tool definitions + system template"]
    E --> F["Ước lượng trên prompt gần cuối"]
    F --> G{"Fits input budget?"}
    G -- "Có" --> H["Gửi tới ChatModel/provider"]
    G -- "Không" --> I["Cắt/compaction/giảm RAG hoặc từ chối"]
    I --> F
    H --> J["Đọc response usage, hiệu chỉnh ước lượng"]
```

Các nguồn token phổ biến:

| Nguồn | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- |
| **System prompt** | Vai trò trợ lý, chính sách định dạng, template đã render. | Không tính vì system được cấu hình ở `defaultSystem`, không thấy trong user input. |
| **Lời hỏi hiện tại** | `UserMessage` mới, file/văn bản đính kèm. | Chỉ lấy số ký tự, không tính ký tự đặc biệt và metadata truyền model. |
| **History từ `ChatMemory`** | Các message được `MessageChatMemoryAdvisor` đưa vào prompt. | Cho rằng `maxMessages` tương đương giới hạn token. |
| **Session active view** | Lịch sử sau window/compaction của Session Memory 2.1. | Đếm toàn bộ event log thay vì view thật được gửi đi, hoặc bỏ qua pinned system/summary. |
| **RAG / semantic memory** | Document do `QuestionAnswerAdvisor` hoặc `VectorStoreChatMemoryAdvisor` chèn. | Đếm mỗi `topK` nhưng không đo độ dài thực tế của document/template. |
| **Tool definitions** | Tool name, mô tả, JSON schema parameters. | Chỉ đếm lời user; quên định nghĩa tool được gửi tới model. |
| **Tool results / vòng tool** | JSON từ API, văn bản trang web, dữ liệu truy vấn. | Chỉ ước lượng lượt gọi đầu; bỏ qua các model call sau khi tool trả về. |
| **Media** | Ảnh, âm thanh hoặc nội dung đa phương thức. | Dùng tokenizer văn bản để đo ảnh/audio như text; sai lệch lớn. |
| **Protocol overhead** | Role boundaries, format chat, function-call wrapper, structured output. | Ước lượng bằng tổng token từng message mà không chừa biên. |

**Tổng token cuối cùng phụ thuộc vào prompt thực sự sau tất cả Advisor.** Một kiểm tra trước Advisor có thể phục vụ *admission control* ban đầu, nhưng không phải giới hạn cứng nếu Advisor còn thêm nhiều dữ liệu sau bước đó.

### Minh họa nguy cơ đếm thiếu

```text
Controller thấy:
  userQuestion                       ~100 tokens

Memory Advisor thêm:
  12 message history               ~2.400 tokens

RAG Advisor thêm:
  5 đoạn tài liệu                   ~3.500 tokens

Tool definitions                        ~800 tokens
System prompt                           ~400 tokens
Overhead/format                          ~150 tokens

Ước lượng cuối:                      ~7.350 tokens
```

Một request “trông chỉ có 100 token” ở controller đã thành prompt hơn 7.000 token. Trong môi trường có cửa sổ 8.192 và cần dự trữ đầu ra, nó có thể vượt ngân sách.

## 4. Ba mức chính xác của việc ước lượng token

| Cách | Ưu điểm | Nhược điểm | Vai trò khuyến nghị |
| --- | --- | --- | --- |
| **Heuristic theo ký tự/từ** | Nhanh, không cần thư viện. | Sai lệch cao với tiếng Việt, JSON, code, media và tokenizer mới. | Chỉ làm tín hiệu sớm/giới hạn kích thước đầu vào rất thô. |
| **Tokenizer cục bộ tương ứng model** | Ít tốn thời gian, không gọi provider; hợp kiểm tra trước request. | Có thể khác tokenizer provider thực tế; thiếu overhead chat/tool/media nếu chỉ encode text. | Lựa chọn thông dụng để dự toán prompt text và quyết định cắt. |
| **Provider token-count endpoint / SDK (nếu hỗ trợ)** | Có thể sát định dạng payload/model hơn. | Không phải provider nào cũng hỗ trợ; có thể tốn latency/quota và vẫn có giới hạn riêng. | Yêu cầu chính xác cao hoặc mô hình phức tạp, cần đo lường. |

Trong Spring AI, có interface `org.springframework.ai.tokenizer.TokenCountEstimator` và implementation `JTokkitTokenCountEstimator` dùng tokenizer JTokkit. API `estimate(String)` và `estimate(MediaContent)`/`estimate(Iterable<MediaContent>)` cung cấp các cách ước lượng.

**Quan trọng:** `JTokkitTokenCountEstimator()` mặc định sử dụng encoding `CL100K_BASE`. Đây không phải tokenizer của mọi model. Nếu model mục tiêu dùng encoding khác, ước lượng có thể lệch; cần chọn encoding tương thích hoặc dùng estimator tùy chỉnh và hiệu chuẩn từ usage thực tế.

Ngoài ra, `TokenCountBatchingStrategy` mà Spring AI sử dụng cho **embedding** có thể dùng cùng estimator, nhưng nó giới hạn token **tài liệu đưa vào embedding model**, **không phải** cửa sổ của `ChatClient`. Đừng coi cấu hình batching embeddings là bảo vệ ngưỡng chat context.

## 5. Java: ước lượng văn bản bằng JTokkitTokenCountEstimator

Ví dụ độc lập không cần API key:

```java
import org.springframework.ai.tokenizer.TokenCountEstimator;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;

public class TextTokenEstimateDemo {

    public static void main(String[] args) {
        TokenCountEstimator estimator = new JTokkitTokenCountEstimator();

        String system = "Bạn là trợ lý học Spring AI; ưu tiên ví dụ Java.";
        String user = "Giải thích cơ chế ChatMemory.add bằng tiếng Việt.";

        int systemTokens = estimator.estimate(system);
        int userTokens = estimator.estimate(user);

        System.out.println("System (ước lượng): " + systemTokens);
        System.out.println("User (ước lượng): " + userTokens);
        System.out.println("Tổng text (chưa tính overhead): "
                + (systemTokens + userTokens));
    }
}
```

Đây là số token từ **text được encode**, không phải số token chính thức tính phí cho một `Prompt` hoàn chỉnh. Cần cộng phần role/format/tool overhead và chừa biên sai số.

Nếu có nhiều loại dữ liệu, có thể dùng overload `estimate(MediaContent)` cho một `UserMessage` hoặc `Document` triển khai giao diện tương ứng, nhưng **đừng tự giả định mọi `Message` đều implement `MediaContent`**. Theo API Spring AI, `Message` và `MediaContent` đều kế thừa `Content`; ví dụ `UserMessage` triển khai cả hai, còn nhiều loại message khác không. Với transcript hỗn hợp, an toàn hơn là ước lượng phần text theo `Message.getText()` và xử lý riêng những cấu trúc đặc biệt.

### Ước lượng danh sách typed messages

Một helper minh họa dành **chỉ cho message text USER/ASSISTANT/SYSTEM**:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.tokenizer.TokenCountEstimator;

public final class TextMessageBudget {

    private static final int ILLUSTRATIVE_ROLE_OVERHEAD = 8;

    private TextMessageBudget() {}

    public static int estimate(List<Message> messages,
                               TokenCountEstimator estimator) {
        int total = 0;

        for (Message message : messages) {
            MessageType role = message.getMessageType();
            if (role != MessageType.USER
                    && role != MessageType.ASSISTANT
                    && role != MessageType.SYSTEM) {
                throw new IllegalArgumentException(
                        "Message không thuần text: " + role);
            }
            if (message.getText() == null) {
                throw new IllegalArgumentException(
                        "Thiếu text; cần bộ đếm tool/media riêng.");
            }
            total += estimator.estimate(message.getText());
            total += ILLUSTRATIVE_ROLE_OVERHEAD;
        }

        return total;
    }
}
```

`8` token/message trong helper là **phụ phí giả định để làm bài tập**, **không** phải constant chính thức của Spring AI hay một provider. Với structured output, tool schema, assistant tool calls hoặc media, helper này **không đủ**; muốn dùng nó trong preflight bảo vệ sản xuất, phải kiểm tra thêm các thành phần đó và xây biên bảo vệ thích hợp.

Helper cố ý báo lỗi khi gặp `ToolResponseMessage` thay vì lặng lẽ tính 0 token. Bởi response từ tool có thể gồm JSON rất dài và là nguồn chính khiến prompt tràn.

## 6. Xây BudgetGuard để quyết định có gọi model hay không

Một bộ kiểm tra cần biết **ngưỡng model**, **phần output dự trữ**, **safety margin** và **ước lượng prompt đầu vào**. Ví dụ sau hoàn toàn ở tầng ứng dụng:

```java
public record ContextBudget(
        int contextLimit,
        int reservedOutputTokens,
        int safetyMarginTokens) {

    public ContextBudget {
        if (contextLimit <= 0
                || reservedOutputTokens < 0
                || safetyMarginTokens < 0
                || reservedOutputTokens + safetyMarginTokens >= contextLimit) {
            throw new IllegalArgumentException("Ngân sách không hợp lệ");
        }
    }

    public int allowedInputTokens() {
        return contextLimit - reservedOutputTokens - safetyMarginTokens;
    }

    public void requireFits(int estimatedInputTokens) {
        if (estimatedInputTokens < 0
                || estimatedInputTokens > allowedInputTokens()) {
            throw new IllegalStateException(
                    "Ước lượng input vượt ngân sách; cần thu gọn prompt");
        }
    }
}
```

Áp dụng cho ví dụ mô hình giả định `8.192` token:

```java
ContextBudget budget = new ContextBudget(8192, 1024, 256);

System.out.println(budget.allowedInputTokens()); // 6912

int estimatedInput = 6350;
budget.requireFits(estimatedInput);               // PASS

budget.requireFits(7200); // Ném exception, không nên gọi model nguyên dạng.
```

`ContextBudget` là record Java do bài học tự định nghĩa, **không phải class có sẵn trong Spring AI**. Số 8.192, 1.024 và 256 là giá trị thử nghiệm, cần được thay bằng dữ liệu từ model/provider và chính sách vận hành của ứng dụng.

**Không dùng việc bắt exception ở controller rồi trả nguyên văn prompt trong response lỗi.** Nếu không thu gọn được, trả thông báo an toàn như “Nội dung yêu cầu quá dài; vui lòng rút ngắn hoặc chia nhỏ”, không ghi lộ history/tài liệu nội bộ.

## 7. Ước lượng history của ChatMemory đúng cách

`MessageWindowChatMemory` lưu tối đa một số **đối tượng Message** và mặc định cửa sổ là **20**. `maxMessages(n)` điều khiển số message, không phải số token. Ngay cả một `UserMessage` dài cũng có thể chiếm toàn bộ ngân sách input.

Ví dụ dùng `ChatMemory.get(conversationId)`:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.tokenizer.TokenCountEstimator;

List<Message> promptMessages = new ArrayList<>();

// System prompt từ ứng dụng, không lấy từ user input.
promptMessages.add(
        new SystemMessage("Bạn là trợ lý học Java, trả lời bằng tiếng Việt."));

// Lịch sử hiện đang có trong memory window:
List<Message> history = memory.get(ownedConversationId);
promptMessages.addAll(history);

// Thêm câu hỏi hiện tại SAU lịch sử để ước lượng lời gọi mới:
promptMessages.add(new UserMessage(currentUserQuestion));

int estimated = TextMessageBudget.estimate(
        promptMessages, tokenCountEstimator);

budget.requireFits(estimated);
```

Các biến `memory`, `ownedConversationId`, `currentUserQuestion`, `tokenCountEstimator` và `budget` được cung cấp bởi ứng dụng (đã xác thực ID). Đoạn này **chỉ xử lý text thuần** và giả định không có system khác trong history, không có RAG/tool/media. Không dùng `memory.get(id)` để suy rằng đã đo toàn bộ request nếu `MessageChatMemoryAdvisor` hoặc `QuestionAnswerAdvisor` sẽ bổ sung nội dung mới sau đó.

### Lưu ý về vòng đời lưu message

Nếu ứng dụng đã đăng ký `MessageChatMemoryAdvisor` trên `ChatClient` thì Advisor sẽ quản lý việc đọc/ghi memory cho lời gọi. Mã preflight bên ngoài nên **chỉ đọc** `memory.get(id)` để ước lượng; **không gọi `memory.add` cho lượt hiện tại** rồi để Advisor thêm lại, vì có thể ghi trùng.

Nếu dùng `ChatModel` trực tiếp, ứng dụng tự quản lý lịch sử. Một quy trình phù hợp là dựng prompt, ước lượng/kiểm tra, gọi model, sau đó ghi user và assistant theo chính sách khi lời gọi thành công. Nếu chọn ghi user trước model để giữ cả lần gọi thất bại, phải có quy tắc xử lý retry/dang dở riêng.

## 8. Vì sao đếm trước Memory/RAG Advisor vẫn có thể sai?

Sơ đồ lớp xử lý thực tế:

```text
Controller/service
  -> ChatClient request ban đầu
     -> MessageChatMemoryAdvisor thêm message history
        -> QuestionAnswerAdvisor/VectorStoreChatMemoryAdvisor thêm kết quả
           -> ToolCallingAdvisor với tool definitions và tool results
              -> ChatModel/provider
```

Các Advisor có thứ tự riêng. `getOrder()` thấp hơn thường chạy sớm hơn ở chiều request, nhưng thứ tự cuối phụ thuộc các Advisor thực tế và phiên bản. **Không cho rằng thứ tự khai báo trong code luôn là thứ tự thực thi.**

Nếu preflight chỉ gọi `memory.get(id)`, rồi gửi prompt qua `ChatClient` có memory Advisor, bản dự toán có thể thiếu:

- System prompt đã render từ `defaultSystem`.
- RAG documents hoặc semantic memory do Advisor truy xuất.
- Tool definitions/function schemas được thêm vào lời gọi.
- Cấu trúc protocol, message role và output format.
- Những lời gọi model tiếp theo của tool loop.
- Nội dung được một custom Advisor chèn động.

### Chiến lược kiểm tra hai lớp

**Lớp 1 — admission control ở service:** đọc message history, ước lượng lời user + system, áp quota nội dung và quyết định RAG/topK/model. Bước này rẻ, lọc request quá lớn trước khi tiêu tốn tài nguyên truy xuất.

**Lớp 2 — kiểm tra gần vị trí gọi model:** sau khi đã có history, RAG và tool definitions, ước lượng lại trên **prompt cuối/AdvisedRequest gần nhất**; nếu vượt, giảm context có kiểm soát hoặc chặn. Khi có tool loop, kiểm tra **ở mỗi vòng** trước model call.

Không có một cấu hình `MessageWindowChatMemory.maxMessages` hay `ChatClient` mặc định nào trong bài này thay thế được cả hai lớp cho mọi backend và mọi loại media. Nếu cần thực thi một giới hạn cứng, phải xây một custom Advisor/interceptor/model wrapper phù hợp version, đặt đúng thứ tự và kiểm thử với request thật.

### Pseudocode cho guard gần model

```java
// Pseudocode: minh họa vị trí kiểm tra, KHÔNG phải
// implementation interface Advisor đã biên dịch sẵn.
//
// custom Advisor/model wrapper, tại thời điểm đã có prompt gần cuối:
int estimatedInput = estimator.estimate(renderedTextPart)
        + estimateToolSchemas(toolDefinitions)
        + estimateMedia(mediaInputs)
        + protocolSafetyMargin;

if (estimatedInput > allowedInputBudget) {
    throw new ContextBudgetExceededException(
            "Input quá dài sau khi bổ sung memory/RAG/tools");
}

// Chỉ đi tiếp tới ChatModel/provider khi đã qua guard.
```

Thực hiện thực tế phải lựa chọn API `CallAdvisor`/`StreamAdvisor`, chuỗi `AdvisedRequest` và tool loop theo **phiên bản Spring AI hiện dùng**. Chỉ copy pseudocode và cho rằng nó chạy được là sai; cần implement interface và test đúng điểm chặn.

## 9. Giảm history mà không phá ranh giới lượt

Nếu vượt ngân sách, phương án thường gặp là bỏ lượt cũ nhất. Nhưng không nên cắt tùy tiện khiến prompt bắt đầu bằng một `AssistantMessage` không còn `UserMessage` tương ứng, hoặc một `ToolResponseMessage` bị tách khỏi tool call.

Ví dụ:

```text
History ban đầu:
[S, U1, A1, U2, A2, U3, A3]

Ngân sách chỉ đủ hai lượt gần nhất:
[S, U2, A2, U3, A3]

Không nên giữ:
[S, A1, U2, A2, U3, A3]
    ^
    câu trả lời của lượt trước không còn câu hỏi
```

**Trong Spring AI 2.0+**, `MessageWindowChatMemory` đã có quy tắc căn điểm cắt theo ranh giới `UserMessage` khi vượt `maxMessages`. Nhưng quy tắc này vẫn hoạt động theo **số message**, không tính ngân sách token.

Khi triển khai policy theo token, hãy:

1. Giữ system prompt đáng tin của request và tính token của nó trước.
2. Giữ lời hỏi hiện tại.
3. Dự trữ output tokens và an toàn cho tool/RAG.
4. Chọn các **lượt hoàn chỉnh** từ mới về cũ cho đến khi vừa ngân sách.
5. Nếu một lượt rất lớn, quyết định tóm tắt hoặc từ chối; không cắt một nửa tool exchange.
6. Nếu phải tóm tắt, lưu rõ nguồn, version và quyền truy cập; không để summary tự nâng dữ liệu không đáng tin thành chính sách hệ thống.

Có thể cần giữ thêm một số message gần đây để tham chiếu “đoạn code vừa nói”, nhưng đây là lựa chọn **ngữ nghĩa**; không thể bảo đảm chỉ từ tổng số token.

### Một chính sách minh họa theo ưu tiên

| Ưu tiên | Thành phần | Hướng xử lý khi thiếu ngân sách |
| --- | --- | --- |
| Không được bỏ tùy tiện | Chính sách hệ thống, ID/quyền truy cập, lời user hiện tại | Nếu quá dài, từ chối hoặc yêu cầu rút ngắn. |
| Cao | Lượt hỏi–đáp gần nhất hoàn chỉnh | Giữ nếu vừa; nếu lượt quá dài thì tóm tắt có kiểm soát. |
| Trung bình | Các lượt xa hơn nhưng còn liên quan | Loại lượt cũ theo ranh giới hoặc dùng bản tóm tắt. |
| Điều chỉnh được | RAG documents/semantic memory | Giảm `topK`, cắt đoạn dư, rerank/select theo quyền. |
| Không được lộ | Secret, dữ liệu tenant khác, tool result không có quyền | **Không đưa vào prompt**, không chỉ giảm K. |

Không sửa/xóa trực tiếp `ChatMemoryRepository` chỉ vì một request đang thiếu token, trừ khi bạn chủ đích chọn chính sách retention đó. Có thể dựng **prompt view tạm thời** nhỏ hơn mà vẫn giữ dữ liệu gốc trong repository/history, hoặc dùng compaction với log sự kiện.

## 10. RAG và VectorStore: topK không phải tokenBudget

`QuestionAnswerAdvisor` và `VectorStoreChatMemoryAdvisor` có thể truy xuất số lượng `Document` theo `topK`, nhưng **độ dài của từng document khác nhau**.

Ví dụ:

```text
topK=4:
  Document A        120 token
  Document B        160 token
  Document C      2.400 token
  Document D        140 token

Tổng nội dung       2.820 token
+ tiêu đề/metadata/template chưa tính
```

Nếu chỉ đo `topK = 4` và giả định mỗi document 200 token, ngân sách sẽ sai gần 2.000 token.

Các cách kiểm soát trước khi ghép vào prompt:

- **Lọc quyền:** chỉ truy xuất tài liệu thuộc tenant/user đã xác thực; prompt không thể sửa quyền dữ liệu.
- **Giảm `topK`:** ít document hơn, nhưng có thể mất những dữ kiện cần thiết.
- **Chunking phù hợp:** giới hạn độ dài document tại bước ingest; dữ liệu rất dài nên chia theo ngữ nghĩa trước khi embed.
- **Token-aware selection:** đếm token văn bản và metadata thực tế của các kết quả rồi lấy những đoạn phù hợp nhất cho đến hết ngân sách.
- **Reranking:** ưu tiên đoạn chất lượng cao khi có nhiều kết quả; phải tính chi phí reranker nếu dùng model ngoài.
- **Truncation có nhận thức:** nếu cắt một đoạn, tránh làm mất điều kiện ngoại lệ, mã code giữa chừng hoặc dữ liệu pháp lý quan trọng.

`VectorStoreChatMemoryAdvisor` còn có yêu cầu tách conversation bằng metadata `conversationId`; `TOP_K` quyết định **số mục truy xuất**, không phải quyền truy cập hoặc thời hạn lưu. Đừng dùng thao tác giảm K để che giấu việc lọc tenant không hiệu lực.

## 11. Tool calling và output reserve

Trong Spring AI 2.0+, `ToolCallingAdvisor` điều phối một vòng gồm **nhiều model calls**. Một lượt:

```text
User asks → Model call #1 → Tool call
         → Tool result (JSON dài)
         → Model call #2 → Final answer
```

Mỗi model call có **prompt đầu vào riêng**, và tool result từ bước trước thường được đưa vào bước sau. Dự toán chỉ trên call #1 không bảo vệ call #2.

Với tool calling cần:

- Giới hạn kích thước và số bản ghi mà tool được phép trả.
- Tính token của **tool schema** trước khi gọi.
- Dự toán tool result trước khi đưa trở lại prompt ở lượt model tiếp theo.
- Đặt giới hạn số lần gọi tool/calls theo nghiệp vụ; tránh vòng lặp vô hạn và chi phí không dự đoán.
- Theo dõi **tổng token của các model calls trong một lượt**, không chỉ phần user cuối cùng nhìn thấy.
- Quy định hành vi khi tool result quá lớn: tóm tắt có kiểm soát, lọc trường hoặc lỗi an toàn thay vì gửi nguyên một JSON hàng MB.

**Output reserve** không phải “token đã dùng”, mà là phần cần dành sẵn cho câu trả lời hoặc tool/reasoning theo chính sách. Với API có `maxTokens`, `maxOutputTokens` hoặc tùy chọn tương đương, giới hạn đầu ra phải được cấu hình **theo model/provider**; cách đặt và ý nghĩa không đồng nhất giữa các SDK.

Nếu provider có reasoning tokens, tổng đầu ra và phần phát sinh nội bộ có thể khác số token của text cuối cùng. Việc chỉ đếm độ dài chuỗi assistant trả về **không** phản ánh đầy đủ lượng tài nguyên provider đã tiêu thụ.

## 12. Đọc token thực tế sau model call bằng ChatResponse

Spring AI có `ChatResponseMetadata` và `Usage`. Khi provider hỗ trợ, chúng cho phép đọc token tiêu thụ thực tế để hiệu chuẩn cách dự đoán cho những request tiếp theo.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {
    Usage usage = response.getMetadata().getUsage();

    if (usage != null) {
        System.out.println("Input tokens: " + usage.getPromptTokens());
        System.out.println("Output tokens: " + usage.getCompletionTokens());
        System.out.println("Total tokens: " + usage.getTotalTokens());
    }
}
```

Giả định `chatClient` là bean đã cấu hình provider phù hợp. **Đừng giả định usage luôn có**: không phải mọi model/provider/streaming mode đều trả đủ dữ liệu; một số model trả usage theo cách riêng.

`getPromptTokens()` và `getCompletionTokens()` đại diện cho phần input/output theo metadata trả về; có thể truy cập `getNativeUsage()` để kiểm tra chi tiết tùy provider. Không tự đưa dữ liệu nhạy cảm vào log chỉ để chẩn đoán token.

Tài liệu Spring AI 2.1 cũng mô tả usage được **cộng dồn qua vòng tool calling** khi gọi qua `ChatClient`: nếu một lượt có nhiều model calls, `ChatResponse.getMetadata().getUsage()` có thể đại diện cho tổng các call đó. Vì vậy **không được so trực tiếp tổng usage của cả lượt** với một `I_est` của riêng call đầu mà kết luận tokenizer sai. Cần phân biệt số token **mỗi model call** và **tổng theo lượt**.

### Đo sai số và hiệu chuẩn biên dự phòng

Với một request đơn model-call, ghi nhận:

\[
\text{error} = I_{\text{actual}} - I_{\text{est}}
\]

Và sai số tương đối (khi `I_est > 0`):

\[
\text{relative error} = \frac{I_{\text{actual}} - I_{\text{est}}}{I_{\text{est}}}
\]

Ví dụ dự đoán 2.800 token, provider ghi nhận 3.080: chênh 280 token, khoảng **10%**. Nếu đây là xu hướng trên nhiều trường hợp tương tự, cần tăng `S_margin` hoặc hiệu chỉnh bộ đếm overhead/encoding. Không dùng duy nhất một mẫu để kết luận hệ số sai số áp dụng cho mọi model, ngôn ngữ hoặc loại request.

Những metric nên lưu **không kèm plaintext nhạy cảm**: model ID, cấu hình budget, ước lượng, usage thực tế khi có, số message history, số document RAG, số bước tool, latency, trạng thái timeout/context-length error.

## 13. Session Memory 2.1: compaction dựa trên số token

Spring AI 2.1 giới thiệu **Session Memory**, lưu các event trong `SessionRepository` và dựng một **active view** dùng cho prompt. Compaction thay view; nó không xóa event cũ khỏi log.

Với Session Memory, có sẵn:

- `TokenCountTrigger` để kích hoạt compaction khi số token **ước lượng của active view** đạt ngưỡng.
- `WindowCompactionStrategy.builder().tokenBudget(n)` để giữ một cửa sổ các event/lượt **vừa ngân sách token ước lượng**.
- `TokenCountEstimator` tùy chỉnh khi cần thay estimator mặc định JTokkit.
- Các chiến lược `lastTurns(n)` hoặc `lastEvents(n)` nếu ưu tiên cấu trúc lượt/số event.

Ví dụ cấu hình cơ chế compaction (phần code có thể đặt trong method đã cấu hình `sessionService`):

```java
import org.springframework.ai.session.compaction.TokenCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;
import org.springframework.ai.session.compaction.CompactionResult;

// Ví dụ ngưỡng compaction cho active view; không phải context model.
TokenCountTrigger trigger = TokenCountTrigger.builder()
        .threshold(4000)
        .build();

WindowCompactionStrategy strategy =
        WindowCompactionStrategy.builder()
                .tokenBudget(3000)
                .build();

CompactionResult result =
        sessionService.compact(sessionId, trigger, strategy);

System.out.println("Unchanged? " + result.isUnchanged());
System.out.println("Estimated saved: " + result.tokensEstimatedSaved());
```

Giả sử `sessionService` và `sessionId` đã được tạo hợp lệ. Giá trị `4.000/3.000` chỉ minh họa. Cần chọn ngưỡng **phù hợp ngân sách thực tế sau khi trừ system, câu hỏi hiện tại, RAG, tool schemas, output reserve và safety margin**.

**Một khác biệt quan trọng:** theo tài liệu Spring AI, `SessionTurnAdvisor` thường gọi `compact` **sau khi lời gọi đã trả về**. Do đó, compaction theo token **không tự bảo đảm** mọi request hiện tại đều không vượt context, nhất là lần đầu đưa một user message rất dài hoặc một tool result lớn vào prompt. Với giới hạn bắt buộc ở thời điểm request, cần kiểm tra preflight/guard trước khi gửi tới model như các phần trên.

Session Memory có thể giữ nguyên lượt mới nhất ngay cả khi lượt đó một mình vượt budget để không phá vỡ cấu trúc hội thoại. Vì thế `tokenBudget(n)` là chính sách chọn active view có ranh giới lượt, **không phải đảm bảo tuyệt đối rằng prompt provider luôn ≤ n**.

## 14. Phân biệt giới hạn ngữ cảnh, giá tiền và rate limit

Một hệ thống production nên quản lý ít nhất ba nhóm ngưỡng riêng:

| Loại ngưỡng | Đơn vị | Rủi ro nếu vượt | Cách kiểm soát |
| --- | --- | --- | --- |
| **Context/model input** | Token mỗi model call. | Request bị từ chối, mất context, lỗi độ dài. | Ước lượng đầu vào, output reserve, safety margin, cắt history/RAG. |
| **Chi phí** | Tiền/token input-output, cached tokens, embedding/tool. | Hóa đơn vượt ngân sách. | Theo dõi Usage, quota theo user/tenant, báo cáo chi phí. |
| **Rate limit** | RPM, TPM, concurrency theo provider. | `429`, queue/timeout, suy giảm SLA. | Admission control, rate limiter, retry có backoff. |

Giảm prompt từ 5.000 xuống 3.000 token có thể giúp cả ba, nhưng không đồng nghĩa người dùng được gọi model bao nhiêu lần cũng được. Ngược lại, prompt được provider cache có thể rẻ hơn mà vẫn dài và có thể không đạt giới hạn context.

Cẩn trọng với `ChatResponseMetadata.getRateLimit()`: dữ liệu có thể không được provider cung cấp. Đừng hiểu giá trị 0 từ một implementation `EmptyRateLimit` là “quota thật đã hết”. Kiểm tra nguồn trước khi áp quyết định throttling.

## 15. Quyền riêng tư, bảo mật và tính nhất quán trong preflight

**Conversation ID phải được xác thực trước `memory.get(id)`.** Một estimator có thể đọc nội dung history để tính số token; nếu server cho đọc ID của người khác, đó đã là lỗi rò rỉ dữ liệu dù không gửi tới LLM.

**Không log text chỉ để đếm token.** Một request chứa mã nguồn, thông tin tài chính hoặc nội dung riêng tư có thể bị ghi lại vô tình trong log của estimator, custom Advisor hoặc trace. Nên ghi metric số token, byte length, role count và ID đã rút gọn/mã hóa an toàn, không ghi raw prompt.

**Dữ liệu RAG có thể chứa prompt injection.** Estimator chỉ đo kích thước, không xác thực độ tin cậy. Tài liệu được truy xuất phải lọc theo quyền và được đóng gói như dữ liệu tham khảo, không phải chỉ dẫn SYSTEM đáng tin.

**Tóm tắt có thể làm sai ý.** Khi tóm tắt memory để giảm token, cần kiểm soát sự kiện quan trọng, quyết định đã thay đổi và bản ghi nguồn; đừng xem summary là chân lý vĩnh viễn. Các yêu cầu cần chính xác cao có thể ưu tiên truy hồi nguyên văn có dẫn nguồn.

**Concurrency ảnh hưởng phép đo.** Giữa thời điểm `memory.get(id)` để tính budget và thời điểm Advisor đọc lại, một request khác có thể thêm message cùng ID; ước lượng lúc đầu không còn phản ánh trạng thái mới. Nếu cần giới hạn nghiêm ngặt, phải kiểm tra tại điểm gần model, đồng thời điều phối các request theo conversation/version.

**Streaming:** với `.stream()`, không phải stream nào cũng cung cấp usage chính xác trong mỗi chunk. Khi cần thống kê, tổng hợp usage cuối request theo khả năng provider, không ước lượng output bằng tổng độ dài các chuỗi chunk một cách máy móc.

## 16. Bài thực hành: đưa bộ đếm token vào pipeline ChatClient

**Bối cảnh:** một chatbot học Java dùng `MessageChatMemoryAdvisor`, một Advisor RAG để tìm tài liệu hướng dẫn và công cụ đọc dữ liệu giả. Mô hình thử nghiệm có cửa sổ giả định 8.192 token, dự trữ 1.024 token output và 256 token margin.

### Phần A — Ước lượng văn bản không cần gọi API

1. Tạo `TokenCountEstimator` bằng `new JTokkitTokenCountEstimator()`.
2. Chuẩn bị ba đoạn system/user/assistant tiếng Việt và một đoạn code Java dài.
3. Đo `estimate(String)` cho từng đoạn và so sánh với `String.length()`. Ghi rõ không có tỷ lệ ký tự/token cố định.
4. Tạo `ContextBudget(8192,1024,256)`, xác minh `allowedInputTokens() = 6912`.
5. Dùng `TextMessageBudget.estimate(...)` trên danh sách các message thuần text và xác nhận guard báo lỗi khi vượt.

### Phần B — ChatMemory và ngân sách lịch sử

1. Khởi tạo `MessageWindowChatMemory.builder().maxMessages(10).build()`.
2. Thêm nhiều cặp `UserMessage`/`AssistantMessage` với độ dài khác nhau. Gọi `get(id)` để ước lượng token.
3. Đưa thêm một message rất dài vào history. Quan sát vì sao `maxMessages(10)` vẫn không đủ bảo đảm prompt vừa context.
4. Thiết kế cách giữ **toàn bộ lượt mới nhất** rồi loại các lượt cũ từ đầu, không cắt giữa user/assistant/tool.
5. Nếu dùng `MessageChatMemoryAdvisor`, chỉ đọc memory ở preflight, **không tự add lại** message đang được Advisor ghi.

### Phần C — RAG, tool calling và usage thực tế

1. Chuẩn bị ba document RAG ngắn và một document RAG dài. Cùng `topK=4`, đo tổng token thật của các đoạn được chọn.
2. Áp ngân sách còn lại cho RAG sau khi trừ system/user/history/tool definitions. Giảm `topK` hoặc chiều dài document khi cần.
3. Giả lập một tool trả JSON lớn. Kiểm tra guard trước **model call tiếp theo** khi tool result được ghép vào.
4. Gọi một request bằng model thử nghiệm, đọc `ChatResponse.getMetadata().getUsage()` nếu provider trả.
5. So sánh `I_est` với `I_actual` **trên một model call**, tính error và đề xuất margin. Khi có nhiều tool calls, đối chiếu usage từng call với tổng tích lũy.

### Phần D — Session Memory 2.1 (mở rộng)

1. Tạo Session Memory phù hợp và cấu hình `TokenCountTrigger`.
2. Cấu hình `WindowCompactionStrategy.tokenBudget(3000)`; dùng history nhiều lượt để kích hoạt compaction.
3. So sánh active view trước/sau; xác minh các event cũ vẫn còn trong log khi chỉ compaction.
4. Kiểm tra tình huống lượt mới nhất dài hơn token budget; giải thích vì sao preflight vẫn cần thiết.
5. Kiểm tra quyền sở hữu `conversationId`/`sessionId` và dữ liệu RAG trước mỗi request.

### Ma trận đánh giá

| Trường hợp | Dự báo | Kiểm tra |
| --- | --- | --- |
| User ngắn, history ít | Dễ vừa budget. | Estimator và `ChatResponse.Usage` gần nhau trong sai số có thể chấp nhận. |
| History 10 message nhưng rất dài | Có thể vượt budget. | Guard chặn hoặc cắt đủ lượt trước provider. |
| RAG với một document dài | Dù `topK` nhỏ vẫn có thể quá dài. | Chọn document theo token và quyền. |
| Tool result dài | Lượt model sau có thể vượt giới hạn. | Guard chạy lại mỗi vòng. |
| Prompt chứa ảnh/audio | Text estimator không đủ. | Có cách tính provider-specific hoặc từ chối khi chưa biết. |
| Hai request dùng chung ID đồng thời | Dự toán đầu có thể thành stale. | Điều phối và pre-model kiểm tra lại. |
| Session compact sau call | Không bảo vệ request hiện tại chỉ bằng trigger. | Admission guard vẫn hoạt động. |
| Provider không trả Usage | Không xác định được `I_actual`. | Ghi nhận “unknown”, không tự điền 0 và báo sai số giả. |

**Tiêu chí đạt:** người học trình bày được công thức budget, đo được token bằng thư viện Spring AI, hiểu chênh giữa estimate và actual usage, không nhầm `maxMessages`/`topK` với giới hạn token, và biết cách phòng tràn context trước khi request thực sự đến LLM.

## 17. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `context_length_exceeded` dù `maxMessages=5` | Một hoặc nhiều message quá dài; còn system/RAG/tool definitions. | Đo **toàn bộ** input, giảm ngữ cảnh và output reserve hợp lý. |
| Đếm số ký tự thấp nhưng model báo quá dài | Encoding tiếng Việt/code/JSON tạo nhiều token hơn ước lượng thô. | Dùng tokenizer thích hợp, thêm margin, hiệu chuẩn từ Usage. |
| Đếm trong controller PASS nhưng provider vẫn từ chối | Advisor hoặc tool loop chèn thêm dữ liệu sau preflight. | Kiểm tra gần model và ở mỗi vòng tool call. |
| `ChatMemory.get(id)` ít message nhưng prompt lớn | Message rất dài, RAG lớn hoặc tool schema. | Đo token theo từng nguồn, không chỉ đếm message. |
| `getPromptTokens()` khác dự đoán | Tokenizer/overhead khác hoặc response usage tổng nhiều model calls. | Đối chiếu phạm vi đo, model, formatting, cache/tool loop. |
| `ChatResponseMetadata.getUsage()` rỗng | Provider chưa hỗ trợ/trả dữ liệu. | Ghi “unknown”; dùng đo client-side và quan sát ở provider nếu có. |
| K giảm nhưng token vẫn nhiều | Một tài liệu lớn hơn các tài liệu khác; tool/system không đổi. | Dùng token-aware document selection, không chỉ `topK`. |
| Compaction tokenBudget vẫn tràn | Compaction thường sau call; newest turn quá lớn; system/RAG ngoài active view. | Dùng preflight; chừa room, xử lý oversize turns. |
| Cắt history khiến câu trả lời lạc chủ đề | Xóa giữa lượt hoặc bỏ thông tin quan trọng. | Giữ ranh giới lượt, tóm tắt có nguồn, truy xuất semantic có chọn lọc. |
| Chậm và tốn tiền khi dùng RAG | Embedding/search + nhiều document và model calls. | Đo latency, điều chỉnh topK/chunk/rerank và cache an toàn. |
| Đọc nhầm memory người khác để ước lượng | Không kiểm tra conversationId trước `get`. | Enforce ACL/tenant trước truy xuất và trước model. |
| Tổng token đã dùng vượt kế hoạch theo ngày | Quản lý context nhưng không giới hạn số lượt/calls. | Bổ sung per-user quota, rate limiter, giám sát chi phí và retry. |

## 18. Câu hỏi tự kiểm tra

1. Vì sao một cửa sổ `maxMessages(10)` không bảo đảm chỉ có 10.000 token hay ít hơn?
2. Nêu công thức tính `I_budget` từ model context limit, output reserve và safety margin.
3. Tại sao ước lượng token chỉ từ câu hỏi tại controller có thể sai khi bật Advisor?
4. `TokenCountEstimator.estimate(String)` khác `ChatResponse.getMetadata().getUsage()` như thế nào?
5. Vì sao `JTokkitTokenCountEstimator` mặc định không chính xác tuyệt đối với mọi model?
6. Nếu RAG `topK=3` nhưng một document dài 5.000 token, nên thay đổi điều gì?
7. Một lượt gọi tool có thể phát sinh bao nhiêu model calls và ảnh hưởng đến usage thế nào?
8. Vì sao phải kiểm tra budget một lần nữa sau khi có tool result?
9. Bài toán ngân sách input và bài toán hạn mức requests-per-minute khác nhau ra sao?
10. Khi cắt history theo token, vì sao phải giữ nguyên ranh giới lượt?
11. `TokenCountTrigger` và `WindowCompactionStrategy.tokenBudget(n)` giúp gì trong Session Memory 2.1, và giới hạn của chúng đối với request hiện tại là gì?
12. Khi provider không cung cấp usage, giá trị `I_actual` nên được ghi thế nào?
13. Làm sao bảo đảm bộ đếm không làm lộ prompt của tenant khác trong log?
14. Vì sao giảm `TOP_K` hoặc `maxMessages` không phải cách sửa lỗi phân quyền?
15. Nếu sai số dự báo tăng đột ngột sau khi đổi model, hệ thống cần rà soát những thành phần nào?

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory` và nguyên tắc phân biệt cửa sổ message với lịch sử đầy đủ.
- [Spring AI — Chat Response Metadata / Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponse.getMetadata().getUsage()`, `getPromptTokens()`, `getCompletionTokens()` và tổng usage qua tool calling.
- [Spring AI — TokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/TokenCountEstimator.html): interface và các overload `estimate`.
- [Spring AI — JTokkitTokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/JTokkitTokenCountEstimator.html): cách chọn encoding và CL100K_BASE mặc định.
- [Spring AI — Session Memory Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html): `TokenCountTrigger`, `WindowCompactionStrategy.tokenBudget` và ranh giới lượt.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, vòng gọi công cụ và phạm vi lưu history.
- [Spring AI — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest.topK` và `TokenCountBatchingStrategy` của embedding, khác ngân sách chat.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): document retrieval, `topK` và filter metadata.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): hệ thống advisor và các cách gọi lấy `ChatResponse`.

