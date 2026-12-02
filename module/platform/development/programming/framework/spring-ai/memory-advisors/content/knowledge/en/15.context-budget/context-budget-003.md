# Cắt ngắn theo số thông điệp, số token hoặc ranh giới lượt

## 1. Mục tiêu và bài toán

Một trợ lý học Java dùng **Spring AI Memory Advisors** thường phải trả lời theo các lượt trò chuyện trước. Tuy nhiên, mọi lần gọi mô hình đều có giới hạn về **context window**, còn việc gửi lại quá nhiều lịch sử làm tăng token, độ trễ và chi phí.

Ví dụ, học viên có thể trò chuyện 50 lượt về Spring Boot rồi hỏi: “Tóm tắt ba điều tôi vừa quyết định”. Nếu ứng dụng:

- Chỉ giữ một số message gần nhất, có thể bỏ mất câu quyết định quan trọng.
- Cắt văn bản đến đúng một số token nhất định, có thể cắt rời kết quả tool khỏi lời gọi tool.
- Cắt cả lượt hỏi đáp theo ranh giới, thường giữ mạch hội thoại tốt hơn nhưng số message hoặc token còn lại không cố định.

**Không có một giới hạn duy nhất phù hợp cho mọi loại câu hỏi.** Bài này đặt ba chính sách cạnh nhau: **số thông điệp**, **số token** và **ranh giới lượt**, sau đó trình bày cách kết hợp chúng.

Bài thuộc chương **Ngân sách ngữ cảnh** trong module **SPRING_AI_MEMORY_ADVISORS**, gắn với `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `ChatClient` và truy xuất ngữ nghĩa qua Vector Store. Sau khi học, bạn có thể:

1. Phân biệt **message**, **turn**, **request**, **token** và **context window**.
2. Thiết lập `MessageWindowChatMemory.maxMessages(...)` và hiểu giới hạn của nó.
3. Giải thích vì sao cắt giữa một lượt có tool calling có thể làm hỏng ngữ cảnh.
4. Thiết kế ngân sách token có chừa chỗ cho system prompt, tool schema, RAG và output.
5. Lựa chọn chính sách giảm ngữ cảnh không làm lộ dữ liệu, phá vỡ thứ tự hay xóa mất lịch sử cần lưu.
6. Quan sát token thực tế từ `ChatResponse.getMetadata().getUsage()`.
7. Nhận biết khác biệt giữa bộ nhớ ngắn hạn, bản ghi lịch sử đầy đủ và Session Memory.

> **Lưu ý phiên bản:** Ví dụ chính dùng API `ChatMemory`/`MessageWindowChatMemory`/`MessageChatMemoryAdvisor` của Spring AI 1.x và 2.x. Trong tài liệu **Spring AI 2.1.0**, nhóm API Chat Memory truyền thống được đánh dấu *deprecated* để chuyển sang **Session Memory**; `VectorStoreChatMemoryAdvisor` không bị deprecated. Tên API và chính sách cắt lượt cần đối chiếu với phiên bản thực tế khi triển khai.

## 2. Những đại lượng thường bị nhầm lẫn

| Đại lượng | Ý nghĩa | Ví dụ | Điều không nên suy ra |
|---|---|---|---|
| **Message** | Một đối tượng thông điệp như `UserMessage`, `AssistantMessage`, `SystemMessage`, `ToolResponseMessage` | Một câu hỏi user = 1 message | 1 message không đồng nghĩa 1 lượt |
| **Turn (lượt)** | Một đơn vị hội thoại bắt đầu bằng `UserMessage`, có thể bao gồm phản hồi assistant và các bước công cụ cho đến user message kế tiếp | User hỏi → model gọi tool → tool trả lời → model trả lời cuối | Một lượt không bắt buộc chỉ có 2 message |
| **Model request/call** | Một lần trao đổi với mô hình | Một lượt có tool calling có thể gọi model nhiều lần | Một lượt không bằng một model call |
| **Token** | Đơn vị được tokenizer/model dùng để xử lý nội dung | Một đoạn văn ngắn hay dài có số token khác nhau | Không bằng số ký tự hay số từ |
| **Context window** | Giới hạn lượng ngữ cảnh mà model chấp nhận cho lần suy luận theo quy định của nhà cung cấp/model | 8K, 32K, 128K token là những cỡ tham khảo, không phải số cố định của Spring AI | Không phải tất cả token đều được dành cho lịch sử |
| **Output reserve** | Phần ngân sách chừa cho câu trả lời và bước sinh tiếp theo | Dự trù 600 token để model phản hồi | Không nên dùng hết window cho input |
| **Context budget** | Ngân sách ứng dụng cho phép đưa vào prompt sau khi tính các khoản bắt buộc | 2.000 token còn lại cho history/RAG | Không tự đồng nhất với `maxMessages` |

### Ví dụ một lượt với nhiều message

~~~text
UserMessage:      "Thời tiết ở Hà Nội thế nào?"     ─┐
AssistantMessage: tool call: getWeather("Hanoi")       │ 1 turn
ToolResponseMessage: {"temp": 26, "condition":"rain"}   │
AssistantMessage: "Hôm nay khoảng 26 độ, có mưa."   ─┘

UserMessage:      "Có nên mang áo mưa không?"       ─┐ 1 turn khác
AssistantMessage: "Nên mang theo."                  ─┘
~~~

Nếu chỉ tính message, ví dụ có **6 message**; nếu tính turn, chỉ có **2 lượt**. Một luồng triển khai có thể có thêm message trung gian, và không phải repository nào cũng bảo toàn tất cả tool call/message; đó là vấn đề **lưu trữ**, khác với quy tắc **cắt ngữ cảnh**.

## 3. Ngân sách thực tế: không phải toàn bộ window đều dành cho lịch sử

Một lần gọi `ChatClient` có thể gồm system instructions, các message từ `ChatMemory`, user message hiện tại, tài liệu RAG, tool declarations và các phần bao gói do model/provider sử dụng.

Một mô hình ngân sách dễ hiểu là:

~~~text
contextLimit
  >= systemAndPolicyTokens
   + currentUserTokens
   + historyTokens
   + retrievedDocumentsTokens
   + toolDefinitionsAndCallOverheadTokens
   + reservedOutputTokens
   + safetyMarginTokens
~~~

Do đó:

~~~text
historyBudget
  = contextLimit
  - reservedOutputTokens
  - safetyMarginTokens
  - systemAndPolicyTokens
  - currentUserTokens
  - retrievedDocumentsTokens
  - toolDefinitionsAndCallOverheadTokens
~~~

**Đây là công thức lập kế hoạch**, không phải một property Spring AI cung cấp sẵn. Giới hạn context thực, chính sách cộng input/output và cách tính multimodal/tool của mỗi model phải được xác minh theo nhà cung cấp.

Ví dụ một request trên model có **giới hạn 2.048 token** (giá trị giả định):

| Thành phần | Token dự kiến |
|---|---:|
| Lịch sử gồm system và các turn cũ | 830 |
| Prompt/template và tool definitions bổ sung | 160 |
| Nội dung RAG truy xuất | 650 |
| Câu hỏi hiện tại | 120 |
| Chừa cho đầu ra | 400 |
| Dự phòng cho sai số/overhead | 150 |
| **Tổng dự kiến** | **2.310** |

**Vượt ngân sách 262 token**. Chỉ vì history có ít message không có nghĩa request hợp lệ.

Trong bảng này, **830 token đã bao gồm system message 60 token** của ví dụ lịch sử; **160 token** là phần template/tool bổ sung, không bao gồm lại 60 token đó. Khi triển khai công thức tổng quát ở trên, hãy phân loại mỗi thành phần prompt **đúng một lần** để tránh đếm trùng system message hoặc câu hỏi hiện tại.

Một cách giảm là thu gọn RAG từ **650 xuống 350 token**, giảm 300 token, khiến tổng dự kiến còn **2.010 token**. Phần dự phòng 150 token vẫn đã được tính vào con số này. Nếu không thể cắt RAG, ứng dụng phải cân nhắc bỏ **các turn cũ hoàn chỉnh** hoặc tóm tắt lịch sử.

### Vì sao phải dự phòng?

Đếm token có thể khác nhau khi dùng tokenizer không phù hợp model, khi hệ thống thêm role/tool schema, khi lịch sử chứa ảnh/âm thanh, hoặc khi nội dung RAG thay đổi ngay trước lúc gọi. Nếu dùng 100% giới hạn theo ước lượng thiếu chính xác, ứng dụng dễ bị lỗi “context length exceeded”, dù `maxMessages` vẫn hợp lệ.

**Không được giảm bớt chỉ dẫn an toàn hoặc vô hiệu hóa kiểm tra phân quyền để lấy thêm chỗ.** Nếu phần prompt bắt buộc đã chiếm quá ngân sách, hãy chọn model/window lớn hơn, giảm tài liệu không thiết yếu hoặc từ chối request một cách có kiểm soát.

## 4. Chính sách thứ nhất: cắt theo số thông điệp

`MessageWindowChatMemory` là cách tích hợp sẵn của Spring AI để giữ một cửa sổ message trượt. Mặc định nó giữ tối đa **20 message**; có thể cấu hình một giá trị nhỏ hơn hoặc lớn hơn.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(8)
    .build();
~~~

Từ đây, mọi thao tác thêm/đọc bộ nhớ thông qua `chatMemory` sẽ chịu chính sách cửa sổ của implementation này.

**Đặc điểm:**

- Dễ cấu hình, dễ dự đoán **mức trần số Message**.
- Không cần tokenizer để quyết định giới hạn message.
- Trong Spring AI 2.x hiện hành, giữ `SystemMessage` khi cần cắt và cố gắng cắt đúng ranh giới lượt.
- Không trực tiếp giới hạn token: một message rất dài vẫn tính là **một**.
- Dùng repository bền vững không làm các message đã bị eviction tự quay lại.

### 4.1. maxMessages không phải maxTurns

Với hai câu hỏi user và hai câu trả lời assistant, bạn có **4 message nhưng 2 turn**. Nếu có tool calling, chỉ một turn có thể chứa **4, 6 hoặc nhiều message**.

`maxMessages(8)` không đồng nghĩa “giữ 8 lượt gần nhất”. Con số cuối cùng có thể thấp hơn 8 vì thuật toán không giữ nửa lượt.

### 4.2. Khi nào nên chọn giới hạn message?

Ưu tiên khi:

- Bạn cần một chính sách đơn giản để bắt đầu triển khai memory.
- Câu hỏi và câu trả lời có độ dài tương đối đồng đều.
- Chưa có công cụ đo token trước khi gọi model.
- Muốn giới hạn lượng dữ liệu mà repository memory quản lý.

Tuy nhiên, **không nên chỉ dùng `maxMessages` làm biện pháp ngăn tràn context** nếu prompt có nhiều tài liệu dài, tool output lớn hoặc đầu vào đa phương thức.

## 5. Chính sách thứ hai: cắt theo ranh giới lượt

Trong Spring AI 2.0/2.1, tài liệu chính thức mô tả **turn-boundary eviction** cho `MessageWindowChatMemory`:

- Một turn bắt đầu tại một `UserMessage`.
- Turn đó gồm các assistant replies, tool calls, tool responses tiếp theo cho đến trước `UserMessage` mới.
- Khi phải loại bớt, nếu vị trí cắt thô rơi giữa turn (ví dụ ngay trước một tool response), chính sách **dịch điểm cắt tới UserMessage tiếp theo**.
- `SystemMessage` được giữ theo quy tắc của memory.
- Vì vậy `maxMessages` là **giới hạn trên**, còn số message thực còn lại có thể thấp hơn.

### 5.1. Ví dụ đầy đủ: 11 message với maxMessages(8)

Bảng dưới là **dữ liệu minh họa**; số token được giả định để so sánh, không phải kết quả tokenizer thực.

| Vị trí | Loại message | Nội dung rút gọn | Turn | Token giả định |
|---:|---|---|---|---:|
| 1 | SYSTEM | “Bạn là trợ lý dạy Java” | — | 60 |
| 2 | USER | “Giải thích dependency injection” | T1 | 25 |
| 3 | ASSISTANT | “Đó là cách cấp dependency…” | T1 | 45 |
| 4 | USER | “Tạo ví dụ Controller” | T2 | 35 |
| 5 | ASSISTANT | “Đây là ví dụ…” | T2 | 90 |
| 6 | USER | “Chạy kiểm tra mã nguồn này” | T3 | 30 |
| 7 | ASSISTANT | Yêu cầu gọi tool | T3 | 45 |
| 8 | TOOL | Kết quả chạy tool nhiều dòng | T3 | 300 |
| 9 | ASSISTANT | Phân tích kết quả cuối | T3 | 100 |
| 10 | USER | “Tóm tắt lỗi chính” | T4 | 25 |
| 11 | ASSISTANT | “Lỗi nằm ở…” | T4 | 75 |
| **Tổng** | **11 message** | | **4 turn + system** | **830** |

Nếu giữ system message ở vị trí 1, ta còn **7 chỗ** trong giới hạn 8 message cho non-system.

Một phép cắt “giữ 7 non-system cuối cùng” sẽ bắt đầu ở **ASSISTANT của T2** (vị trí 5). Nhưng bắt đầu từ câu trả lời khi thiếu câu hỏi T2 sẽ tạo ngữ cảnh không trọn vẹn.

Chính sách tôn trọng ranh giới turn chuyển điểm bắt đầu sang **USER của T3** (vị trí 6). Kết quả:

~~~text
GIỮ:
  SYSTEM (1)
  USER T3 (6)
  ASSISTANT gọi tool T3 (7)
  TOOL phản hồi T3 (8)
  ASSISTANT cuối T3 (9)
  USER T4 (10)
  ASSISTANT T4 (11)

LOẠI:
  Toàn bộ T1 (2–3)
  Toàn bộ T2 (4–5)

Còn 7 message, không phải 8.
~~~

Lợi ích: không giữ câu trả lời tool mà đánh mất yêu cầu tool hay câu hỏi gốc. Đổi lại, có thể **bỏ thêm một số message** so với cách cắt thuần số lượng.

### 5.2. Nếu một turn quá lớn?

Giả sử một turn gồm một UserMessage, nhiều AssistantMessage gọi tool và nhiều ToolResponseMessage, tổng cộng **12 non-system message**, trong khi `maxMessages=8`.

Không có cách nào giữ **toàn bộ** turn đó mà vẫn thỏa trần 8 message. Tài liệu Spring AI cảnh báo trường hợp này có thể làm **tất cả non-system message bị loại** cho tới khi xuất hiện `UserMessage` tiếp theo.

Phương án xử lý:

1. Chọn `maxMessages` đủ rộng để chứa **ít nhất một turn đại diện** của ứng dụng.
2. Rút gọn tool output trước khi lưu hoặc trước khi đưa lại vào prompt, nhưng không làm mất thông tin cần cho tác vụ.
3. Dùng tóm tắt có nguồn, lưu metadata quan trọng và giữ phần tiếp nối phù hợp.
4. Với các luồng tool calling phức tạp, cân nhắc kiến trúc **Session Memory** lưu đủ event và tạo view context riêng.

**Không tách tool-call request khỏi tool-response một cách tùy tiện**: tùy model/provider, chuỗi message không hợp lệ có thể bị từ chối hoặc khiến kết quả thiếu căn cứ.

## 6. Chính sách thứ ba: cắt theo số token

Đếm token gần với giới hạn thực tế của model hơn đếm message. Tuy nhiên, **Spring AI `MessageWindowChatMemory.maxMessages` không tự chuyển thành giới hạn token** và không nên giả định có một class built-in `TokenWindowChatMemory` với cùng hành vi nếu phiên bản chưa tài liệu hóa.

Một chiến lược token-budget có thể được xây ở **tầng tạo prompt hoặc Advisor tùy biến**:

1. Chọn model và giới hạn context phù hợp.
2. Xác định ngân sách output (ví dụ 400 token) và safety margin.
3. Tính token cho **system instructions, user prompt, tool definitions, RAG và phần nội dung bắt buộc**.
4. Số token còn lại là **ngân sách lịch sử**.
5. Chia history thành các **turn nguyên vẹn** (tách system message ra).
6. Duyệt từ **turn mới nhất về cũ nhất**, thêm nguyên turn nếu không vượt ngân sách.
7. Khi turn kế tiếp quá dài, dừng hoặc áp dụng chính sách tóm tắt/rút gọn đã xác định; không giữ nửa lượt một cách vô tình.
8. Kiểm tra lại toàn bộ prompt sau khi mọi Advisor bổ sung nội dung, trước khi gửi model.
9. Ghi nhận usage thực tế và điều chỉnh ước lượng cho các lần sau.

### 6.1. Pseudocode (không phải API có sẵn trong Spring AI)

~~~text
function selectRecentWholeTurns(
    systemMessages,
    turnsInChronologicalOrder,
    currentUserMessage,
    toolDefinitions,
    retrievedDocuments,
    contextLimit,
    reservedOutput,
    safetyMargin
):
    fixedTokens = estimateForModel(
        systemMessages + currentUserMessage
        + toolDefinitions + retrievedDocuments
    )

    remaining = contextLimit
                - reservedOutput
                - safetyMargin
                - fixedTokens

    if remaining < 0:
        return REJECT_OR_SHRINK_NONESSENTIAL_CONTEXT

    selected = empty deque

    for turn from newest to oldest:
        cost = estimateForModel(turn.messages)

        if cost > remaining:
            break // Giữ một suffix liên tục; không nhảy cóc sang turn cũ hơn.

        selected.addFirst(turn)
        remaining = remaining - cost

    finalPrompt = systemMessages + selected + currentUserMessage
                  + retrievedDocuments + toolDefinitions

    if estimateForModel(finalPrompt) + reservedOutput + safetyMargin
         > contextLimit:
        return RETRY_WITH_SMALLER_CONTEXT_OR_FAIL_SAFELY

    return finalPrompt
~~~

Hàm `estimateForModel(...)` trong pseudocode là **bộ đếm token do ứng dụng cung cấp**, cần phù hợp với model và format tin nhắn. Đây không phải phương thức thực của `ChatMemory`. Với ảnh, âm thanh, structured tool calls, JSON schema và token phụ trợ, việc đếm cần đi theo quy tắc của provider.

### 6.2. Ước lượng token khác đếm ký tự

Không có tỷ lệ cố định “1 token = 4 ký tự” đúng cho mọi ngôn ngữ hoặc mô hình. Tiếng Việt có dấu, Java source code, URL, JSON, UUID hay văn bản nhiều ký tự đặc biệt có phân bố token rất khác nhau.

Các phương pháp ước lượng:

| Phương pháp | Điểm mạnh | Rủi ro |
|---|---|---|
| Tokenizer đúng phiên bản/model | Gần thực tế nhất | Cần cập nhật khi đổi model, vẫn phải tính overhead/tool |
| Bộ đếm do provider cung cấp | Có thể bao quát định dạng request đặc thù | Không phải provider nào cũng có API đếm trước |
| Mô hình ước lượng từ độ dài văn bản | Dễ triển khai làm cảnh báo thô | Sai số lớn, đặc biệt với mã nguồn và đa phương thức |
| Usage sau khi request trả về | Phản ánh token thực do provider tính | Được biết **sau khi** đã gọi; không tự tránh lỗi vượt window |

Vì thế, nếu chưa có tokenizer đáng tin cậy, hãy dùng biên an toàn đủ rộng và **kiểm tra context budget trước khi gọi**, rồi học từ usage thực nhận.

## 7. Kết hợp chính sách: giới hạn message, token và toàn vẹn turn

Trong thực tế, ba tiêu chí có vai trò bổ sung:

~~~mermaid
flowchart TD
    A["Lịch sử thuộc đúng conversationId"] --> B["Tách SystemMessage và các turn"]
    B --> C["Lọc quyền truy cập và nội dung hợp lệ"]
    C --> D["Giới hạn sơ bộ bằng số message / turn"]
    D --> E["Ước lượng token của prompt + RAG + tools"]
    E --> F{"Trong context budget?"}
    F -->|Có| G["Gửi model, theo dõi usage"]
    F -->|Không| H["Giảm RAG / tóm tắt / bỏ turn cũ trọn vẹn"]
    H --> E
    H -->|Không thể rút gọn an toàn| I["Trả lỗi kiểm soát hoặc chọn model khác"]
~~~

Một chính sách phối hợp có thể là:

- **`maxMessages=20`** để giới hạn lượng memory thường trực.
- **Cắt ở ranh giới turn** để giữ chuỗi tool calling đầy đủ.
- **Giới hạn token trước model call** ở tầng prompt khi biết input cuối cùng.
- **RAG top K** có trần và giới hạn kích thước các Document.
- **Chừa output reserve và safety margin**.
- **Ghi transcript vào kho riêng** nếu cần lịch sử đầy đủ; summary hoặc vector memory phục vụ thông tin dài hạn.

**Không nên tạo ba lớp cắt riêng rẽ không biết nhau**. Nếu ChatMemory đã xóa những message cũ, bộ kiểm tra token phía sau không thể lấy lại chúng từ repository. Nếu một RAG Advisor bổ sung tài liệu **sau** khi bạn đo token, phép đo trước đó không còn đại diện cho prompt cuối cùng.

## 8. Tích hợp MessageWindowChatMemory và ChatClient

Ví dụ Spring AI truyền thống:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryBudgetConfiguration {

    @Bean
    ChatMemory boundedChatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient boundedChatClient(ChatModel model, ChatMemory boundedChatMemory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(boundedChatMemory).build()
            )
            .build();
    }
}
~~~

Mỗi request phải cung cấp conversation ID tương ứng:

~~~java
String id = "study-session-001";

String first = chatClient.prompt()
    .user("Tôi chỉ có 35 phút học Java mỗi tối.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .call()
    .content();

String next = chatClient.prompt()
    .user("Nhắc lại thời lượng tôi có thể học mỗi tối.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .call()
    .content();
~~~

Đây là một **cửa sổ theo số message có xử lý ranh giới turn trong phiên bản phù hợp**. Mã **chưa** giới hạn token của toàn prompt. Nếu bạn cần hard limit, phải thêm bước lập ngân sách/trimming có kiểm tra token vào pipeline thích hợp, không chỉ đổi `maxMessages`.

### Khi dùng trực tiếp ChatModel

Ở tầng thấp hơn, bạn có thể lấy `chatMemory.get(id)` và tạo `Prompt` từ các message sau khi áp dụng chính sách token/turn do ứng dụng quản lý. Khi chọn cách này, **đừng gắn thêm MessageChatMemoryAdvisor rồi tự đưa cùng lịch sử vào prompt lần nữa**; nếu không, các message có thể bị lặp khiến token tăng.

## 9. Thử nghiệm ranh giới lượt với ChatMemory

Bạn có thể kiểm tra chính sách message window **mà không cần API key hoặc gọi ChatModel**.

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(5)
    .build();

String id = "demo-window";

memory.add(id, List.of(
    new UserMessage("Q1"),
    new AssistantMessage("A1"),
    new UserMessage("Q2"),
    new AssistantMessage("A2"),
    new UserMessage("Q3"),
    new AssistantMessage("A3")
));

List<Message> kept = memory.get(id);
System.out.println("Số message còn giữ: " + kept.size());
kept.forEach(m -> System.out.println(m.getMessageType()
    + ": " + m.getText()));
~~~

Ở phiên bản có **turn-boundary eviction** như tài liệu Spring AI 2.x hiện hành:

- Dữ liệu đầu vào có 6 message = 3 lượt hoàn chỉnh.
- Nếu cắt 1 message cũ chỉ để còn đúng 5, lịch sử sẽ bắt đầu bằng `AssistantMessage("A1")`, không có câu hỏi tương ứng.
- Vì thế implementation sẽ loại **trọn T1** và giữ `Q2, A2, Q3, A3`: **4 message**.
- Không được mặc định áp dụng kết quả này cho mọi phiên bản cũ của thư viện khi chưa kiểm tra implementation.

Nếu kết quả khác, hãy xác minh phiên bản Spring AI, trạng thái dữ liệu đã có của ID và các quy tắc cắt mà bạn đang dùng. Không nên đưa nhiều turn giả lập vào một repository chung với dữ liệu production.

### Thử riêng SystemMessage

Thêm `SystemMessage` ở đầu dữ liệu và tạo đủ lượt để vượt cửa sổ. Trong phiên bản tài liệu hiện hành, `SystemMessage` được ưu tiên giữ khi eviction. Nhưng **system message vẫn tiêu tốn token**: ứng dụng phải tính nó vào ngân sách đầu vào, không thể coi là miễn phí.

## 10. Theo dõi token thực tế bằng ChatResponse

Spring AI cung cấp metadata usage do model/provider trả về. Trong phiên bản hỗ trợ, bạn có thể lấy `ChatResponse` từ `ChatClient`:

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
    .user("Tóm tắt ba quyết định quan trọng gần đây.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .chatResponse();

if (response != null
        && response.getMetadata() != null
        && response.getMetadata().getUsage() != null) {

    Usage usage = response.getMetadata().getUsage();

    System.out.println("Prompt tokens: " + usage.getPromptTokens());
    System.out.println("Completion tokens: " + usage.getCompletionTokens());
    System.out.println("Total tokens: " + usage.getTotalTokens());
}
~~~

Một số model/provider không gửi đủ trường usage hoặc báo cáo theo cách riêng. Với tool calling, usage của phản hồi `ChatClient` có thể tổng hợp qua nhiều lần gọi model. **Usage đo token đã sử dụng sau request**, không phải bộ kiểm tra token trước khi gửi.

Hãy đo ít nhất:

| Chỉ số | Giá trị của việc quan sát |
|---|---|
| `promptTokens` | Input thực tế tăng bao nhiêu theo số message/RAG |
| `completionTokens` | Phần output đã sinh |
| `totalTokens` | Tổng tiêu thụ liên quan tới chi phí |
| Số message đưa vào prompt | Kiểm tra chính sách cắt đã áp dụng |
| Số turn trọn vẹn còn giữ | Phát hiện ranh giới bị hỏng |
| Số tài liệu RAG và tổng độ dài | Đánh giá phần ngân sách ngoài lịch sử |
| Tỷ lệ request vượt context limit | Phát hiện ước lượng quá lạc quan |
| Độ chính xác các câu hỏi phụ thuộc lịch sử | Chỉ ra tình huống cắt quá mạnh |

### Điều cần tránh khi log

Không in toàn bộ prompt, nội dung message hay tool response vào log tập trung nếu chúng có thể chứa thông tin cá nhân hoặc bí mật. Nên ghi token counts, số lượt bị loại, conversation ID đã được che/băm phù hợp và mã truy vết được kiểm soát.

## 11. Cắt ngữ cảnh khác xóa dữ liệu gốc

Có hai câu hỏi hoàn toàn khác nhau:

1. **Hôm nay model cần thấy gì?** → context view/window của lần gọi.
2. **Ứng dụng cần lưu gì để ngày mai tra cứu, hỗ trợ, kiểm toán hoặc xóa theo yêu cầu?** → chính sách transcript/session repository.

Với `MessageWindowChatMemory`, eviction có thể ghi trạng thái bộ nhớ đã cắt xuống `ChatMemoryRepository`. Nếu repository chỉ còn cửa sổ hiện tại, tăng `maxMessages` về sau **không tự khôi phục được** những message từng bị loại.

Nếu cần cả hai khả năng:

~~~text
        Một cuộc trò chuyện
                |
        +-------+---------+
        |                 |
        v                 v
  Lưu transcript     Chọn context cho LLM
  đầy đủ có quyền    (window/turn/token)
  và retention          |
        |               +--> ChatMemory / Advisor
        |               +--> Summary / RAG
        v
  Kho dữ liệu riêng
~~~

Ở dòng Spring AI **2.1+**, **Session Memory** được thiết kế như log sự kiện append-only, trong đó window/compaction tạo **view** phục vụ prompt mà không nhất thiết xóa toàn bộ lịch sử gốc. Điều này phù hợp với hệ thống phải giữ transcript và muốn quản lý context window linh hoạt.

### Lưu ý Session Memory không giải quyết mọi giới hạn

- Một view vẫn có thể dài hơn context limit nếu không đo token.
- Tóm tắt vẫn có thể bỏ mất chi tiết cần thiết.
- Lưu transcript lâu dài cần chính sách phân quyền, retention và xóa dữ liệu.
- Tool output và các event phức tạp vẫn cần cấu trúc turn được bảo toàn.
- Một câu trả lời luôn phải được đánh giá trên chất lượng thực, không chỉ tổng token.

## 12. Vai trò của tóm tắt và Vector Store

Ba phương án thường phối hợp để vừa tiết kiệm token vừa hạn chế mất thông tin:

| Phương án | Cách chọn nội dung | Phù hợp nhất |
|---|---|---|
| **Recent-window** | Giữ các lượt mới nhất | “Tôi vừa nói gì?” hoặc bước tiếp theo của tác vụ |
| **Summary/compaction** | Rút lịch sử thành các quyết định, yêu cầu, trạng thái | Hội thoại dài cần mạch chính |
| **Vector retrieval** | Tìm đoạn liên quan ngữ nghĩa với câu hỏi hiện tại | Dữ kiện cũ xuất hiện từ nhiều lượt trước |

Ví dụ, trong phiên học Java kéo dài một tháng:

- Cửa sổ gần nhất lưu ba lượt hỏi đáp cuối về Spring Security.
- Summary ghi lại mục tiêu học, tiến độ và những quyết định đang có hiệu lực.
- Vector Store giúp tìm thông tin “người dùng học tối thứ Ba” khi câu hỏi hiện tại liên quan.

**VectorStoreChatMemoryAdvisor** có cơ chế lấy ký ức theo độ tương đồng, không nhất thiết theo ranh giới lượt hay thời gian. Top K của truy xuất vector **không thay cho giới hạn token**: K nhỏ vẫn có thể lấy các đoạn rất dài.

Khi kết hợp nhiều Advisor, phải chú ý **thứ tự xử lý** và đo kích thước của **prompt cuối cùng**. Nếu RAG hoặc bộ nhớ ngữ nghĩa bổ sung dữ liệu sau bước trimming, prompt có thể lại vượt ngân sách.

### Tóm tắt có thể làm mất ngữ nghĩa gì?

Câu gốc: “Tôi rảnh 35 phút mỗi tối, trừ thứ Sáu chỉ có 10 phút.”

Tóm tắt thiếu chính xác: “Người dùng rảnh 35 phút mỗi tối.”

Lỗi này làm mất **ngoại lệ thứ Sáu**, dù số token giảm. Vì vậy cần các bài kiểm thử tóm tắt giữ nguyên ngoại lệ, ràng buộc, số liệu, nguồn và thời điểm hiệu lực.

## 13. Quyền riêng tư, chi phí và tính nhất quán

**Quyền riêng tư.** Chỉ truy xuất memory theo `conversationId` đã được kiểm tra quyền ở phía server. Khi lấy summary, transcript hoặc Vector Store, phải kiểm tra owner/tenant và phạm vi được phép trước khi đưa dữ liệu vào prompt. Thu gọn token **không** biến dữ liệu nhạy cảm thành vô hại; summary và embedding cũng có thể chứa thông tin cần bảo vệ.

**Chi phí.** Gửi nhiều lịch sử hoặc RAG tăng token input; tóm tắt/embedding lại phát sinh chi phí xử lý riêng. Cần đo **tổng chi phí của cả pipeline** thay vì chỉ so promptTokens của một lời gọi. Ví dụ, nếu một phép tóm tắt tốn 2.000 token nhưng chỉ tiết kiệm 50 token ở một lượt đơn lẻ, lợi ích phụ thuộc việc bản tóm tắt còn được tái sử dụng bao nhiêu lần.

**Tính nhất quán.** Hai request cùng conversation ID chạy đồng thời có thể cùng lấy view cũ rồi cập nhật bộ nhớ theo những thứ tự khác nhau. Trimming và `saveAll` ghi thay thế trong repository truyền thống có thể tạo điều kiện mất cập nhật nếu không có chiến lược đồng bộ. Ở hệ nhiều instance, cân nhắc lock/lease, versioning hoặc xử lý tuần tự theo conversation ID.

**An toàn prompt.** Nội dung tool output và tài liệu RAG có thể là dữ liệu không đáng tin cậy. Không vì thiếu token mà xóa các ranh giới chỉ dẫn/dữ liệu hay ghép tool output thành chỉ dẫn system. Giữ phân quyền, nguyên tắc thực thi công cụ và cách biểu diễn role an toàn.

**Retention.** Giới hạn context không phải là chính sách xóa dữ liệu. Khi có yêu cầu xóa hội thoại, xác định và xử lý cả memory repository, transcript, bản tóm tắt, cache, vector embeddings và các bản sao theo chính sách áp dụng.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `maxMessages=10` nhưng model vẫn báo quá dài | Một hoặc vài message dài; RAG, tool schema chiếm nhiều token | Đo budget token cuối cùng, giảm RAG/tool output hoặc chọn model phù hợp |
| Chỉ còn 7 message dù `maxMessages=8` | Cắt tới ranh giới turn tiếp theo | Đây có thể là hành vi đúng; kiểm tra vị trí UserMessage |
| Mô hình không hiểu tool response | Cắt giữa tool call và tool response | Loại cả turn hoặc quản lý context theo cấu trúc tool |
| Một turn quá lớn, bộ nhớ dường như trống | Giới hạn message nhỏ hơn số message của turn | Tăng hợp lý maxMessages, rút gọn tool output, dùng Session Memory |
| ChatMemoryRepository không còn message cũ | Window eviction đã loại chúng | Lưu transcript riêng hoặc dùng kiến trúc session log |
| Đã đo token mà vẫn vượt giới hạn | Đếm trước khi Advisor RAG thêm tài liệu hoặc tokenizer sai | Đo tại thời điểm cuối, có safety margin |
| Mô hình “quên” dữ kiện quan trọng | Dữ kiện đã nằm ngoài recent window | Tóm tắt có kiểm chứng hoặc truy xuất vector theo quyền |
| Tóm tắt trả dữ kiện sai | Lược mất số, ngoại lệ hoặc cập nhật mới | Giữ nguồn và thời điểm, kiểm tra chất lượng summary |
| Request bị lộ dữ liệu của hội thoại khác | Dùng ID sai hoặc chưa xác minh ownership | Kiểm tra quyền trước khi gọi ChatClient/Advisor |
| Usage thấp nhưng chi phí tổng cao | Bỏ qua chi phí embedding/tóm tắt và các model calls do tools | Quan sát toàn pipeline |
| Số message ít hơn UI | Context view khác full transcript | Tách lưu trữ lịch sử và cửa sổ |
| Thứ tự chat sai khi có concurrency | Hai request ghi cùng conversation ID | Đồng bộ hoặc versioning theo ID |

## 15. Bài tập thực hành

### Bài A — Đếm message và turn

Tạo lịch sử gồm 1 system message, 2 lượt hỏi đáp bình thường, 1 lượt có tool calling gồm 4 message và 1 lượt hỏi đáp cuối. Đếm riêng:

- Tổng message.
- Số turn.
- Số token giả định nếu biết kích thước từng message.
- Số lần gọi model có thể xảy ra khi tool calling.

Sau đó đặt `maxMessages(8)` và giải thích vì sao cắt theo ranh giới có thể giữ lại **7 message** thay vì đúng 8 trong ví dụ ở mục 5.

**Tiêu chí đạt:** chỉ ra được `AssistantMessage` đầu tiên của vùng cắt thô không phải điểm bắt đầu một turn.

### Bài B — Thử trực tiếp MessageWindowChatMemory

Dùng code ở mục 9 để thêm 3 lượt vào memory với `maxMessages(5)`. Đọc `memory.get(id)` và xác nhận số message còn lại. Thêm một `SystemMessage`, tạo đủ lượt để cần eviction rồi quan sát việc giữ system message.

**Tiêu chí đạt:** không giả định “mỗi lần thêm đúng một message là một turn”; biết cách kiểm tra ranh giới thực tế.

### Bài C — Thiết kế ngân sách token

Cho contextLimit = 2.048, history = 830, system/tool khác = 160, RAG = 650, user = 120, output reserve = 400 và buffer = 150.

1. Tính tổng token dự kiến.
2. Xác định mức vượt ngân sách.
3. Đề xuất ít nhất **hai phương án**: giảm RAG hoặc loại nguyên turn cũ.
4. Đánh giá chi phí về độ chính xác của từng phương án.
5. Viết pseudocode chọn suffix gồm các turn nguyên vẹn theo budget.

**Tiêu chí đạt:** tổng đúng **2.310 token**, vượt **262 token**, và giải pháp không cắt nửa lượt.

### Bài D — Theo dõi usage của ChatClient

Tạo ChatClient có `MessageChatMemoryAdvisor` và repository test. Dùng conversation ID ổn định, chạy vài request với độ dài user prompt khác nhau và lấy `ChatResponse` cùng `getMetadata().getUsage()`.

Ghi lại: `promptTokens`, `completionTokens`, `totalTokens`, số message đang được giữ, sự xuất hiện của RAG documents và độ trễ. Không lưu toàn văn dữ liệu người dùng vào log.

**Tiêu chí đạt:** thấy rõ `maxMessages` không tạo giới hạn token cứng và usage sau request không thay cho kiểm tra trước request.

### Bài E — Thông tin quan trọng ngoài cửa sổ

Người dùng nói “tối thứ Sáu chỉ có 10 phút” ở một lượt sớm. Trò chuyện nhiều lượt sau đó, yêu cầu mô hình lên kế hoạch cho thứ Sáu. So sánh ba phương án:

1. Recent window thuần túy.
2. Recent window cộng summary giữ ngoại lệ thứ Sáu.
3. Recent window cộng Vector Store retrieval.

**Tiêu chí đạt:** nêu được ưu/nhược điểm về độ chính xác, riêng tư, chi phí và khả năng truy xuất dữ kiện cũ.

### Câu hỏi tự kiểm tra

1. Vì sao `maxMessages(20)` không có nghĩa là 20 lượt hội thoại?
2. Khi tool call tạo thêm nhiều message, cắt ở giữa lượt có rủi ro gì?
3. Theo Spring AI 2.x, eviction của `MessageWindowChatMemory` xử lý `SystemMessage` và turn boundary ra sao?
4. Nếu một turn có nhiều message hơn `maxMessages`, chuyện gì có thể xảy ra?
5. Ngân sách token phải trừ những khoản nào trước khi dành chỗ cho lịch sử?
6. Vì sao một phép đếm token theo ký tự có thể sai trên tiếng Việt/JSON/code?
7. `ChatResponse.getMetadata().getUsage()` giúp đo điều gì, và tại sao nó không đủ để ngăn lỗi trước request?
8. Vector Store top K có thay thế kiểm soát token hoặc bảo toàn thứ tự turn không?
9. Lưu `ChatMemoryRepository` bền vững có chắc chắn giữ toàn bộ transcript không?
10. Session Memory thay đổi quan hệ giữa event log và context view như thế nào?
11. Nếu summary bỏ mất một ngoại lệ thời gian, ứng dụng nên xử lý ra sao?
12. Vì sao trimming không thay thế việc kiểm tra owner/tenant cho conversation ID?

## 16. Tổng kết

**Cắt theo số message** đơn giản và dễ cấu hình bằng `MessageWindowChatMemory.maxMessages(...)`, nhưng **không trực tiếp giới hạn token**. **Cắt theo token** phản ánh sức chứa thực của model hơn, song đòi hỏi tokenizer/ước lượng phù hợp và kiểm tra toàn bộ request, gồm system prompt, tool schemas, RAG, current user, output reserve và safety margin. **Cắt theo ranh giới turn** giữ nguyên mạch câu hỏi–trả lời–công cụ, tránh tạo một lịch sử bắt đầu bằng đoạn phản hồi rời rạc.

Trong Spring AI 2.x, `MessageWindowChatMemory` kết hợp trần số message với turn-boundary eviction và bảo toàn `SystemMessage`; số message cuối cùng có thể **thấp hơn** `maxMessages`. Với hệ thực tế, nên kết hợp **context view có ranh giới lượt + token budget cuối cùng + lựa chọn thông tin phù hợp**, đồng thời lưu transcript/sự kiện riêng nếu nghiệp vụ cần lịch sử đầy đủ.

**Ngân sách ngữ cảnh là quyết định kỹ thuật lẫn sản phẩm**: giảm token phải được cân bằng với độ chính xác, quyền riêng tư, chi phí, độ trễ và tính nhất quán. Ứng dụng mới trên Spring AI 2.1+ nên xem xét **Session Memory** để tách log hội thoại khỏi view của prompt, mà vẫn triển khai kiểm tra token và phân quyền tường minh.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, default 20 message, system message, turn-boundary eviction và Session Memory.
- [Spring AI 2.0 Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): cách cắt toàn lượt, tình huống turn vượt `maxMessages`.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, advisor context, và Memory Advisor.
- [Spring AI Reference — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `Usage.getPromptTokens()`, `getCompletionTokens()` và `getTotalTokens()`.
- [Spring AI API — Usage](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/metadata/Usage.html): contract metadata usage.
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Advisor và bổ sung nội dung từ Vector Store vào prompt.

