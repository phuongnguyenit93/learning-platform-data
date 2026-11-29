# Lỗi chuỗi công cụ do thiếu thông điệp trung gian

> **Chương:** Chẩn đoán lỗi  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Điều tra và khắc phục việc thiếu, sai thứ tự hoặc không tương quan các thông điệp `AssistantMessage` chứa tool call và `ToolResponseMessage` trong Spring AI. Kết hợp `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, `ToolCallingAdvisor`, Session Memory và các đường streaming, nhằm bảo toàn ngữ cảnh, kiểm soát chi phí, quyền riêng tư và tính nhất quán.

## 1. Tình huống: mô hình báo lỗi dù công cụ đã chạy

Một gia sư Spring AI được hỏi:

> “Kiểm tra tiến độ của tôi rồi gợi ý bài Java tiếp theo.”

Ứng dụng cần gọi `getCourseProgress`, nhận kết quả và chuyển kết quả ấy lại cho model. Trên lần gọi đầu, người dùng nhận được đáp án đúng. Nhưng khi tiếp tục hội thoại hoặc khôi phục history sau restart, provider trả lỗi về cấu trúc tool messages, hoặc bot hành xử như chưa gọi công cụ.

Lý do có thể không nằm ở tool business logic. Chuỗi thông điệp model cần nhìn thấy là:

~~~text
1. USER       "Kiểm tra tiến độ của tôi"
2. ASSISTANT  tool_call(id=call_17, name=getCourseProgress, args={...})
3. TOOL       tool_result(id=call_17, data={"completed":7,"total":10})
4. ASSISTANT  "Bạn đã hoàn thành 7/10 bài..."
~~~

Nếu trong history chỉ còn:

~~~text
1. USER       "Kiểm tra tiến độ của tôi"
2. ASSISTANT  tool_call(id=call_17, name=getCourseProgress, args={...})
3. ASSISTANT  "Bạn đã hoàn thành 7/10 bài..."
~~~

thì **tool result bị mất**; model thấy một request công cụ chưa được trả lời. Một số provider kiểm tra nghiêm ngặt và từ chối prompt. Trường hợp ngược lại cũng hỏng: chỉ còn `TOOL result` mà không có `ASSISTANT tool_call` trước đó.

**Tuy nhiên, cần phân biệt:** history chỉ gồm `USER` và `ASSISTANT final` (không có cả cặp tool-call/tool-result) **có thể hoàn toàn hợp lệ**. Spring AI mặc định không lưu các thông điệp trung gian vào `ChatMemoryRepository` cũ. Điều này làm giảm khả năng nhớ lại chi tiết công cụ, nhưng tự nó **không đồng nghĩa prompt sai cấu trúc**.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tool call, tool result, câu trả lời cuối và nội dung streaming chưa hoàn tất.
2. Nhận diện lỗi chuỗi công cụ do thiếu message trung gian, mất ID, sai role hoặc sai thứ tự.
3. Phân biệt **history nội bộ của ToolCallingAdvisor trong một lượt** với **ChatMemoryRepository lưu giữa các lượt**.
4. Xác định tác động của thứ tự Advisor và chế độ internal conversation history.
5. Kiểm tra khả năng serialize tool messages của JDBC, Mongo, InMemory, Redis, Neo4j và Session Memory.
6. Phân tích các ca thiếu dữ liệu sau window eviction, compaction, metadata filter và migration.
7. Viết test Java để tìm call mồ côi, result mồ côi, trùng ID và lượt chưa hoàn tất.
8. Tổ chức kiểm thử round-trip với mock model, repository thật và nhiều lượt ChatClient.
9. Xử lý resume sau confirmation, tool returnDirect, streaming cancellation và tool lỗi.
10. Phục hồi an toàn khi history đã hỏng mà **không tự chạy lại công cụ có side effect**.
11. Giảm việc ghi log nội dung nhạy cảm, kiểm soát token và concurrency theo conversation ID.

## 2. Hai khái niệm “thiếu” có mức độ nghiêm trọng khác nhau

| Trường hợp | Ví dụ history đã lưu | Hệ quả |
| --- | --- | --- |
| **Không lưu intermediate theo thiết kế** | `USER → ASSISTANT final` | Có thể tiếp tục chat bình thường; không replay được tool exchange cũ |
| **Thiếu result nhưng còn call** | `ASSISTANT call(a) → ASSISTANT final` | Prompt thường không hợp lệ; provider có thể từ chối |
| **Thiếu call nhưng còn result** | `TOOL result(a)` | Tool response bị mồ côi; thường không hợp lệ |
| **Sai ID** | `call(a) → result(b)` | Không khớp correlation |
| **Thiếu một trong nhiều results** | `call(a,b) → result(a)` | Một call không được trả lời |
| **Sai thứ tự** | `TOOL result(a) → ASSISTANT call(a)` | Không đúng thứ tự nhân quả |
| **Lặp message sau retry** | `call(a) → result(a) → result(a)` | Dư tool result hoặc trùng lần thực thi |
| **Cắt cửa sổ ở giữa một lượt** | View bắt đầu từ `TOOL result(a)` | Hỏng prompt chỉ vì truncation |
| **Đang chờ confirmation** | `ASSISTANT call(a)` chưa có result | Có thể là **trạng thái chờ hợp lệ trong event log**, không nên replay như một lượt tool hoàn tất |

**Chẩn đoán phải bắt đầu bằng việc kiểm tra prompt thực sự gửi tới model**, không chỉ nhìn các row trong database. Một repository có thể lưu nhiều sự kiện, nhưng một prompt view lọc/compact chúng trước khi gửi.

### 2.1. Ví dụ lỗi provider thường gặp

Thông báo phụ thuộc nhà cung cấp và phiên bản, có thể có nghĩa tương tự:

~~~text
HTTP 400 / invalid request
tool message has no preceding assistant tool call

HTTP 400 / invalid messages
assistant tool_calls must be followed by tool responses
for each tool_call_id

Invalid role sequence / orphan tool result
~~~

Các dòng trên chỉ là **diễn giải các nhóm lỗi thường gặp**, không phải chuỗi thông báo bảo đảm nguyên văn từ một provider. Khi triage, kiểm tra HTTP status/error category, số message/role và ID tương quan trước khi giả định model “không hỗ trợ tool”.

### 2.2. Lỗi business logic khác lỗi chuỗi thông điệp

Nếu tool thực thi và trả `{"status":"not_found"}` với cấu trúc result hợp lệ, đây là kết quả nghiệp vụ cần model xử lý. Nếu tool ném exception trước khi framework có result, đó là **lỗi execution**, có thể dẫn tới một tool call chưa được kết thúc tùy cách ứng dụng xử lý. Nếu result đã lưu nhưng ID bị đổi trong quá trình serialize, đó là **lỗi message integrity**.

Không “sửa” một lỗi tool message bằng cách tắt mọi kiểm tra quyền hoặc chuyển `TOOL` thành `USER` để provider chấp nhận prompt. Làm như vậy vừa sai ngữ nghĩa vừa có nguy cơ nâng dữ liệu công cụ thành nội dung điều khiển mô hình.

## 3. Luồng tool calling đúng trong Spring AI

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người học
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as ChatModel
    participant T as ToolCallback
    U->>C: Câu hỏi
    C->>A: Request + history
    A->>M: USER + tool definitions
    M-->>A: ASSISTANT tool_call(id=a)
    A->>T: Thực thi getCourseProgress(args)
    T-->>A: Tool result(id=a)
    A->>M: USER, ASSISTANT call(a), TOOL result(a)
    M-->>A: ASSISTANT final answer
    A-->>C: Final response
    C-->>U: Câu trả lời
~~~

`ToolCallingAdvisor` quản lý một vòng model → tool → model. Mỗi lần model đưa ra tool call, tầng ứng dụng/tool manager thực hiện `ToolCallback` và chuyển kết quả trở lại model. **LLM không tự gọi API của tool trực tiếp**: đó là phần trách nhiệm của application Spring AI.

Trong đường mặc định của Spring AI 2.1, `ToolCallingAdvisor` duy trì intermediate conversation history **bên trong vòng lặp của lượt hiện tại**. Memory Advisor ở bên ngoài chỉ thấy kết quả cuối, không phải mọi bước.

### 3.1. Cấu trúc message tối thiểu

| Java type | `MessageType` | Nội dung cần bảo toàn |
| --- | --- | --- |
| `UserMessage` | `USER` | Lời user và media/metadata theo phạm vi |
| `AssistantMessage` có `toolCalls` | `ASSISTANT` | `tool_call.id`, `type`, `name`, `arguments` |
| `ToolResponseMessage` | `TOOL` | ID liên kết với call, tên tool, result |
| `AssistantMessage` final | `ASSISTANT` | Lời giải cuối cùng hoặc trạng thái được thiết kế |

**Không bắt buộc một tool call phải có text assistant.** Một `AssistantMessage` chỉ có tool calls và `getText()` null/rỗng vẫn là message có ý nghĩa và **không được drop chỉ vì không có text**.

### 3.2. Một lượt có nhiều tool calls

~~~text
USER "Tìm tiến độ và lịch học"
ASSISTANT tool_calls:
    id=a, name=getCourseProgress
    id=b, name=getStudySchedule
TOOL results:
    id=a, name=getCourseProgress
    id=b, name=getStudySchedule
ASSISTANT final "Bạn hoàn thành 7/10 bài. Lịch học tiếp..."
~~~

`name` không đủ để tương quan vì một tool có thể được gọi nhiều lần với tham số khác nhau. Khi provider có ID, **dùng ID của tool call làm khóa tương quan**. Nếu provider không trả ID, cần contract riêng và kiểm tra với implementation thực tế; không tự bịa ID lúc replay mà không cập nhật toàn bộ chuỗi theo chính sách đã kiểm chứng.

## 4. Vai trò của MessageChatMemoryAdvisor và ToolCallingAdvisor

Đây là nguồn nhầm lẫn lớn khi debug. Trong Spring AI 2.1:

- `MessageChatMemoryAdvisor` mặc định có order tương đương `Ordered.HIGHEST_PRECEDENCE + 200`.
- `ToolCallingAdvisor` mặc định ở `HIGHEST_PRECEDENCE + 300`.
- Order số nhỏ chạy **ngoài**; order số lớn nằm **bên trong** vòng tool.
- Với cấu hình mặc định, Memory Advisor đọc history một lần và lưu `USER`/`ASSISTANT final` sau vòng tool.
- `ToolCallingAdvisor` tự giữ các bước `ASSISTANT tool_call → TOOL result` trong lượt để model tiếp tục có đủ context.

~~~mermaid
flowchart TD
    CLIENT["ChatClient"]
    OUTER["MessageChatMemoryAdvisor (+200)"]
    LOOP["ToolCallingAdvisor (+300)"]
    MODEL["ChatModel"]
    TOOL["ToolCallback"]
    STORE[("ChatMemoryRepository")]
    CLIENT --> OUTER
    OUTER -->|Đọc history đầu lượt| STORE
    OUTER --> LOOP
    LOOP --> MODEL
    MODEL -->|Tool call| LOOP
    LOOP --> TOOL
    TOOL -->|Tool result| LOOP
    LOOP -->|Lượt model kế tiếp| MODEL
    LOOP -->|Final answer| OUTER
    OUTER -->|Lưu USER + final ASSISTANT| STORE
~~~

### 4.1. Mặc định không lưu intermediate có phải bug?

**Không nhất thiết.** Đường mặc định được thiết kế tương thích với nhiều backend `ChatMemoryRepository` chỉ hỗ trợ message user/assistant đơn giản. Miễn `ToolCallingAdvisor` chuyển đúng tool results trong **lượt đang chạy**, model vẫn có thể sử dụng công cụ thành công.

**Mất chức năng** xảy ra khi yêu cầu nghiệp vụ là:

- Audit chính xác công cụ đã được gọi ở lượt trước.
- Tiếp tục workflow bị tạm dừng chờ confirmation.
- Đọc kết quả tool cũ để tránh gọi lại một hành động có phí.
- Debug từng bước tool sau restart.
- Cung cấp full tool transcript cho model ở những lượt tiếp theo.

Trong những trường hợp ấy, mặc định chỉ lưu final message không đáp ứng yêu cầu và cần thay kiến trúc lưu/session, **không đơn giản tăng `maxMessages`**.

### 4.2. Cấu hình mặc định an toàn cho ChatMemory cũ

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .build())
        .build();
~~~

`chatModel` và `chatMemory` đã được tạo bởi ứng dụng. `ChatClient` tự đăng ký một `ToolCallingAdvisor` trong phiên bản Spring AI 2.1 khi không bị tắt bằng cấu hình. **Không tự thêm advisor thứ hai** nếu không có lý do và cơ chế đăng ký rõ ràng.

Mỗi lời gọi sử dụng memory cần truyền ID có quyền:

~~~java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = chatClient.prompt()
        .user("Kiểm tra tiến độ khóa Spring AI")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedConversationId))
        .call()
        .content();
~~~

`verifiedConversationId` là khóa đã được backend kiểm tra owner/tenant, không phải ID mà người dùng được tự do chọn để truy cập history của người khác.

## 5. Repository không hỗ trợ tool messages: dữ liệu biến mất ở bước lưu

Mọi `ChatMemoryRepository` cùng interface nhưng không cùng khả năng tuần tự hóa.

Theo tài liệu Spring AI 2.1:

| Repository | Lưu đầy đủ tool call và tool response? | Khuyến nghị |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Được tài liệu liệt kê có hỗ trợ | Dùng test/demo; không bền qua restart |
| `RedisChatMemoryRepository` | Được tài liệu liệt kê có hỗ trợ | Kiểm thử format, TTL, phiên bản |
| `Neo4jChatMemoryRepository` | Được tài liệu liệt kê có hỗ trợ | Kiểm thử mapping/provider parts |
| `JdbcChatMemoryRepository` | **Không**; lọc tool messages khi save | Chỉ dùng ngoài tool loop hoặc chuyển Session Memory/JDBC |
| `MongoChatMemoryRepository` | **Không**; lọc tương tự | Không kỳ vọng round-trip tool history |
| `CassandraChatMemoryRepository` | **Không** theo tài liệu | Không đặt memory trong tool loop nếu cần tool transcript |
| Repository tự viết | Phải tự chứng minh | Round-trip tất cả role, parts, metadata |

Đặc biệt với JDBC/Mongo/Cassandra, `AssistantMessage` chứa tool calls và `ToolResponseMessage` có thể bị **lọc âm thầm** khi lưu. Vì vậy:

~~~text
Trước repository.saveAll:
  USER
  ASSISTANT [tool_call id=a]
  TOOL      [result id=a]
  ASSISTANT [final answer]

Sau repository.findByConversationId (JDBC/Mongo/Cassandra):
  USER
  ASSISTANT [final answer]
~~~

Điều này không tạo orphan tool result, vì **cả call và result đều bị bỏ**, nhưng làm mất khả năng replay/audit. Nếu pipeline dùng serializer tùy chỉnh chỉ lọc một bên, mới sinh ra chuỗi **không hợp lệ**.

### 5.1. Đừng cho rằng save thành công nghĩa là dữ liệu trọn vẹn

Một lệnh `chatMemory.add(id, messages)` hoặc `repository.saveAll(id, messages)` không phải bằng chứng mọi subtype đã được giữ. Cần **đọc lại chính backend** và kiểm tra số message theo role/tool link.

Trong JDBC, `sequence_id` đảm bảo thứ tự của những message **được giữ**, không thể giúp khôi phục các tool messages đã bị lọc.

### 5.2. Thử nhanh mà không gọi LLM

Tạo một chuỗi `Message` có `UserMessage`, `AssistantMessage` tool-call, `ToolResponseMessage` và final assistant. Lưu bằng repository mục tiêu, sau đó gọi `findByConversationId` hoặc `ChatMemory.get(id)` và kiểm tra:

- Số message có giữ đủ không?
- Có `ASSISTANT` với `getToolCalls()` không?
- Có `TOOL` với ID khớp không?
- Có mất metadata hoặc thay text không?
- Có thay đổi thứ tự do window eviction không?

**Cần phân biệt test repository trực tiếp với test qua `MessageWindowChatMemory`** vì window có thể loại bớt message; nếu không tách ra sẽ nhầm lỗi eviction với lỗi serializer.

## 6. Thất lạc khi cắt history, compaction hoặc lọc loại message

Một kho lưu tool messages đầy đủ vẫn có thể tạo **prompt view lỗi** nếu cắt giữa một lượt.

~~~text
Toàn bộ log:
  U1 -> A(call a) -> TOOL(result a) -> A(final)
  U2 -> A(final)

View sai do cắt theo "4 message gần nhất":
  TOOL(result a) -> A(final) -> U2 -> A(final)
~~~

View bắt đầu ở `TOOL result` mồ côi. Nếu cố giữ assistant call nhưng filter xóa mọi `MessageType.TOOL`, lại tạo call không có result.

### 6.1. Quy tắc cắt hợp lý

- Cắt theo **ranh giới lượt**, không cắt tùy ý ở phần giữa cặp call/result.
- Nếu một lượt dài hơn giới hạn context, cần **tóm tắt một lượt đã hoàn tất** hoặc bỏ cả lượt, không chỉ giữ tool result.
- Giữ một map các ID call chưa có result; không coi số lượng call bằng số lượng result là đủ.
- Giữ metadata nguồn và sự khác biệt giữa result thành công, result lỗi và result chưa có.
- Không nâng một đoạn summary từ tool thành `SystemMessage` có ưu tiên cao.

`MessageWindowChatMemory` và Session Memory có chính sách cửa sổ/compaction theo lượt ở những phiên bản hỗ trợ; khi tự tạo `ChatMemory` hoặc dùng `subList(...)` thủ công, phải triển khai invariant này.

### 6.2. Vì sao topK vector/RAG không sửa được?

`VectorStoreChatMemoryAdvisor` truy hồi văn bản tương tự và đưa nội dung vào prompt, chủ yếu như ngữ cảnh trong system text. Nó **không** đảm bảo dựng lại vai trò `ASSISTANT tool_call` hoặc `TOOL result` với ID chính xác.

Vì vậy, **đừng dùng Vector Store như bản sao đầy đủ của transcript tool** chỉ vì nó tìm được đoạn “tool trả kết quả 7/10”. Bộ nhớ ngữ nghĩa và lịch sử công cụ là hai loại dữ liệu khác nhau; mỗi loại có chi phí, retention và phân quyền riêng.

### 6.3. Không tự giải quyết bằng cách tăng maxMessages

Nếu repository đã loại `TOOL` khi lưu, tăng `maxMessages(10)` lên `maxMessages(50)` chỉ giữ nhiều message được hỗ trợ hơn; **không thể lấy lại messages chưa từng được lưu**. Nếu lỗi là filter view cắt sai, việc tăng window có thể tình cờ che lỗi ở case nhỏ nhưng vẫn hỏng khi hội thoại dài.

## 7. Chẩn đoán theo luồng dữ liệu, không theo cảm giác

Một quy trình kiểm tra hữu ích:

~~~mermaid
flowchart TD
    ERR["Model/provider báo lỗi tool messages"]
    A["Kiểm tra conversation ID + ACL"]
    P["Lấy trace cấu trúc prompt được phép"]
    DEC{"Thiếu pair trong prompt?"}
    NO["Xem tool execution/provider khác"]
    S["So sánh trước và sau repository"]
    REPO{"Mất khi lưu?"}
    B["Đổi repository/Session Memory"]
    ADV["Kiểm tra Advisor order, loop, filter"]
    CUT["Kiểm tra window/stream/confirmation"]
    FIX["Đặt test round-trip + contract"]
    ERR --> A --> P --> DEC
    DEC -->|Không| NO
    DEC -->|Có| S --> REPO
    REPO -->|Có| B --> FIX
    REPO -->|Không| ADV --> CUT --> FIX
~~~

Thứ tự đọc evidence:

1. **Request đang bị lỗi là lượt nào?** Có tool calls ở cùng lượt hay chỉ replay history cũ?
2. **Lỗi đến từ đâu?** HTTP provider validation, tool callback exception, ChatMemoryRepository hay ứng dụng?
3. **Input prompt thật** có `ASSISTANT call`/`TOOL result` đúng thứ tự không?
4. **Memory snapshot trước request** có đúng pair không?
5. **Dữ liệu ngay trước khi lưu** có pair không?
6. **Dữ liệu sau khi đọc lại từ repository** có pair không?
7. **Advisor order** và internal history có đúng mô hình mong muốn không?
8. **Filter/compaction/window** có bỏ một bên?
9. **Stream/confirmation/retry** có tạo incomplete turn không?
10. **Thao tác đồng thời** có ghi đè history snapshot bằng `saveAll` cũ không?

**Không log nguyên tool arguments/results hoặc toàn bộ prompt production** để điều tra. Nên log tối thiểu số message, role, ID đã làm mờ, số call/result, trạng thái kết thúc, order và loại lỗi, có phân quyền truy cập trace.

## 8. Java: kiểm tra cấu trúc history không tiết lộ nội dung

Một chẩn đoán nên **đếm cấu trúc**, không phải in toàn bộ message.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public final class ToolTranscriptDiagnostics {

    private ToolTranscriptDiagnostics() {
    }

    public static void printStructure(List<Message> history) {

        for (int index = 0; index < history.size(); index++) {
            Message message = history.get(index);

            int callCount = 0;
            int resultCount = 0;

            if (message instanceof AssistantMessage assistant) {
                callCount = assistant.getToolCalls().size();
            }

            if (message instanceof ToolResponseMessage tool) {
                resultCount = tool.getResponses().size();
            }

            System.out.printf(
                    "index=%d role=%s callCount=%d resultCount=%d%n",
                    index,
                    message.getMessageType(),
                    callCount,
                    resultCount);
        }
    }
}
~~~

Ví dụ output có thể cho thấy:

~~~text
index=0 role=USER callCount=0 resultCount=0
index=1 role=ASSISTANT callCount=2 resultCount=0
index=2 role=TOOL callCount=0 resultCount=1
index=3 role=ASSISTANT callCount=0 resultCount=0
~~~

Một call đang thiếu result. Nhưng đừng chỉ kết luận bằng count: nếu số call/result đều bằng 2 mà ID khác nhau thì history vẫn sai.

### 8.1. Đọc memory sau khi đã xác thực quyền

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class MemoryInspectionService {

    private final ChatMemory memory;
    private final ConversationAccessService access;

    public MemoryInspectionService(
            ChatMemory memory,
            ConversationAccessService access) {
        this.memory = memory;
        this.access = access;
    }

    public void inspect(
            AuthenticatedActor actor,
            String requestedConversationId) {

        String verifiedId =
                access.requireReadAccess(
                        actor,
                        requestedConversationId);

        List<Message> stored = memory.get(verifiedId);
        ToolTranscriptDiagnostics.printStructure(stored);
    }
}

// Interfaces/records do ứng dụng định nghĩa:
record AuthenticatedActor(
        String tenantId, String userId) {
}

interface ConversationAccessService {
    String requireReadAccess(
            AuthenticatedActor actor,
            String requestedConversationId);
}
~~~

`MemoryInspectionService` minh họa **một lớp chẩn đoán của ứng dụng**. Nó không tự lấy được prompt của từng iteration trong `ToolCallingAdvisor`; để xem prompt đó cần observability/hook có quyền và được làm mờ. Nếu chỉ đọc `memory.get(...)` ở đường mặc định, bạn sẽ thấy user/final assistant chứ không thấy các intermediate messages theo thiết kế.

### 8.2. Bốn ranh giới cần đo riêng

| Ranh giới | Câu hỏi kiểm tra |
| --- | --- |
| Model response đầu tiên | Model có yêu cầu tool với ID, name, arguments không? |
| Tool manager | Tool đã được gọi? Có result ID, trạng thái lỗi hay returnDirect? |
| Prompt model iteration tiếp theo | Tool request và result có cùng hiện diện, đúng thứ tự? |
| Storage / prompt view lượt kế tiếp | Repository giữ gì? View có cắt mất một nửa không? |

Nếu lỗi xuất hiện **ngay trong cùng một lượt**, thường nên xem tool loop hoặc custom Advisor trước khi đổ lỗi cho `ChatMemoryRepository`, vì default ToolCallingAdvisor đã quản lý intermediate history nội bộ trong lượt đó.

## 9. Java: validator phát hiện tool call/result không khớp

Một validator cấp transcript giúp phát hiện dữ liệu sai **trước khi** đưa lại cho model. Mẫu sau yêu cầu tool call ID không rỗng, một result cho mỗi ID, name khớp, response đến sau call; đây là **chính sách strict cho transcript hoàn tất**.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class ToolTranscriptValidator {

    private ToolTranscriptValidator() {
    }

    public static void requireComplete(List<Message> ordered) {

        Map<String, String> pending = new HashMap<>();
        Set<String> seenIdsInTurn = new HashSet<>();

        for (int index = 0; index < ordered.size(); index++) {
            Message m = ordered.get(index);

            if (m instanceof UserMessage) {
                if (!pending.isEmpty()) {
                    throw new IllegalStateException(
                            "New turn started with pending tool calls");
                }
                seenIdsInTurn.clear();
            }

            if (m instanceof AssistantMessage assistant) {

                List<AssistantMessage.ToolCall> calls =
                        assistant.getToolCalls();

                if (!pending.isEmpty()) {
                    throw new IllegalStateException(
                            "Assistant arrived before tool results");
                }

                for (AssistantMessage.ToolCall call : calls) {

                    if (call.id() == null || call.id().isBlank()
                            || call.name() == null
                            || call.name().isBlank()) {
                        throw new IllegalStateException(
                                "Tool call missing id/name");
                    }

                    if (!seenIdsInTurn.add(call.id())) {
                        throw new IllegalStateException(
                                "Duplicate tool-call id in turn");
                    }

                    pending.put(call.id(), call.name());
                }
            }

            if (m instanceof ToolResponseMessage toolResponse) {

                for (ToolResponseMessage.ToolResponse result :
                        toolResponse.getResponses()) {

                    if (result.id() == null
                            || result.id().isBlank()) {
                        throw new IllegalStateException(
                                "Tool result missing id");
                    }

                    String expectedName =
                            pending.remove(result.id());

                    if (expectedName == null
                            || !expectedName.equals(result.name())) {
                        throw new IllegalStateException(
                                "Orphan or mismatched tool result");
                    }
                }
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                    "Unanswered tool calls: " + pending.size());
        }
    }
}
~~~

### 9.1. Giới hạn của validator mẫu

- Phù hợp transcript **hoàn tất** với tool call/result dạng legacy text view và ID hợp lệ.
- Một lời gọi đang **tạm dừng chờ approval** có pending call là trạng thái chờ, không nên chạy validator strict như thể đã hoàn tất.
- Một số provider có thể không cung cấp ID theo cùng cách; lúc đó cần policy đối chiếu riêng, không tự đặt ID ngẫu nhiên khi khôi phục.
- `ToolResponseMessage.getResponses()` là text-oriented legacy view; với rich `ToolResultPart`, media, `isError` hoặc `OpaquePayload`, cần kiểm tra `getParts()/getResults()` và codec part-level.
- Validator không kiểm tra quyền gọi tool, không chứng minh tool thực thi thành công, không kiểm soát side effect.
- Cần test thứ tự và tính đầy đủ của **phần history thực sự được gửi cho model**, không chỉ data ở storage.

### 9.2. Đừng sửa transcript bị hỏng bằng cách bịa result

Đoạn mã sau là một ví dụ **không an toàn**:

~~~java
// KHÔNG KHUYẾN NGHỊ:
// Nếu thiếu result, tự thêm ToolResponseMessage("success")
// để provider ngừng báo lỗi.
~~~

Một result giả “thành công” có thể khiến model tin rằng đã cập nhật tài khoản, gửi email hoặc xóa file khi không có chứng cứ. Biện pháp phục hồi hợp lý hơn là cách ly lượt không hoàn chỉnh hoặc ghi trạng thái “không có kết quả được lưu” một cách **tường minh và có nguồn**, không tự tạo số liệu nghiệp vụ.

## 10. Kiểm thử validator bằng JUnit 5

Các test không gọi provider và không phụ thuộc embedding. Đầu tiên tạo transcript nhỏ có hai tool calls.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class ToolTranscriptFixtures {

    private ToolTranscriptFixtures() {
    }

    public static List<Message> validTurn() {

        return List.of(
                new UserMessage("Kiểm tra tiến độ và lịch học"),
                AssistantMessage.builder()
                        .toolCalls(List.of(
                                new AssistantMessage.ToolCall(
                                        "call-a", "function",
                                        "getProgress",
                                        "{\"courseId\":\"spring-ai\"}"),
                                new AssistantMessage.ToolCall(
                                        "call-b", "function",
                                        "getSchedule",
                                        "{\"courseId\":\"spring-ai\"}")))
                        .build(),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "call-a",
                                        "getProgress",
                                        "{\"completed\":7,\"total\":10}"),
                                new ToolResponseMessage.ToolResponse(
                                        "call-b",
                                        "getSchedule",
                                        "{\"next\":\"JDBC\"}")))
                        .build(),
                new AssistantMessage(
                        "Bạn đã hoàn thành 7/10 bài.")
        );
    }
}
~~~

### 10.1. Test lượt hợp lệ

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import org.junit.jupiter.api.Test;

class ToolTranscriptValidatorValidTest {

    @Test
    void acceptsPairedToolMessages() {

        assertDoesNotThrow(() ->
                ToolTranscriptValidator.requireComplete(
                        ToolTranscriptFixtures.validTurn()));
    }
}
~~~

### 10.2. Test thiếu một result

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolTranscriptValidatorMissingResultTest {

    @Test
    void rejectsOneOfTwoMissingResults() {

        List<Message> broken = List.of(
                new UserMessage("Tìm hai nguồn"),
                AssistantMessage.builder()
                        .toolCalls(List.of(
                                new AssistantMessage.ToolCall(
                                        "a", "function", "first", "{}"),
                                new AssistantMessage.ToolCall(
                                        "b", "function", "second", "{}")))
                        .build(),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "a", "first", "ok")))
                        .build(),
                new AssistantMessage("Đã xong"));

        assertThrows(
                IllegalStateException.class,
                () -> ToolTranscriptValidator
                        .requireComplete(broken));
    }
}
~~~

### 10.3. Test result mồ côi

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolTranscriptValidatorOrphanTest {

    @Test
    void rejectsResultWithoutRequest() {
        List<Message> broken = List.of(
                new UserMessage("Kiểm tra tiến độ"),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "missing-call",
                                        "getProgress",
                                        "{\"completed\":7}")))
                        .build());

        assertThrows(
                IllegalStateException.class,
                () -> ToolTranscriptValidator
                        .requireComplete(broken));
    }
}
~~~

Nên bổ sung các test sai name, trùng ID, tool response trước request, gọi tool liên tiếp khi kết quả cũ còn pending, và two-turn transcript chỉ chứa user/final assistant. **Đừng chỉ test trường hợp dễ** mà không tái tạo được lỗi production.

## 11. Cách cấu hình khi muốn lưu tool transcript đầy đủ

Nếu memory cần thấy các bước tool **trong vòng lặp** và repository hỗ trợ đầy đủ, đặt order sau `ToolCallingAdvisor`. Trong Spring AI 2.1, auto-registered ToolCallingAdvisor có thể tự xử lý internal history khi phát hiện một Memory Advisor bên trong loop; nếu xây tool advisor thủ công, phải đảm bảo không giữ **hai bản history** độc lập.

### 11.1. Memory Advisor bên trong tool loop

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

MessageChatMemoryAdvisor insideLoop =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(
                        Ordered.HIGHEST_PRECEDENCE + 400)
                .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(insideLoop)
        .build();
~~~

Ở đây:

- `chatMemory` phải dùng repository tương thích, ví dụ InMemory/Redis/Neo4j như tài liệu liệt kê.
- Chỉ có **một** đường quản lý history của tool loop; không thêm một custom Advisor thứ hai làm ghi trùng.
- `ChatClient` quản lý một `ToolCallingAdvisor` tự đăng ký trừ khi bị tắt. Không tự đăng ký thêm rồi gây lỗi single-`ToolAdvisor`.
- Ví dụ sử dụng `.order(...)` theo Javadoc `MessageChatMemoryAdvisor.Builder` 2.1; một số trang upgrade notes có minh họa tên method cũ. Cần đối chiếu BOM/Javadoc của phiên bản thực tế.
- `advisorOrder` quyết định nơi Advisor chạy; nó không nâng cấp khả năng tuần tự hóa của repository.

### 11.2. Khi tự cấu hình ToolCallingAdvisor

~~~java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

ToolCallingAdvisor toolAdvisor =
        ToolCallingAdvisor.builder()
                .disableInternalConversationHistory()
                .build();
~~~

**Chỉ sử dụng trong cấu hình thay thế tool advisor mặc định**, không vô ý đăng ký thêm một bản song song. Lý do: khi Memory Advisor bên trong loop đã lưu/rebuild intermediate messages, `ToolCallingAdvisor` không nên tự gắn thêm toàn bộ internal history lần nữa.

Ở các phiên bản mới, `DefaultChatClient` bảo đảm một `ToolAdvisor` trong chain; nếu bạn đăng ký trùng, có thể nhận lỗi cấu hình rõ ràng thay vì hai vòng chạy bí mật. Nên ưu tiên auto-registration mặc định khi không có nhu cầu đặc biệt.

### 11.3. Vì sao không dùng JDBC ChatMemoryRepository cho trường hợp này?

Khi memory ở trong loop, từng iteration có thể gửi `ASSISTANT tool_call` và `TOOL result` đến repository. `JdbcChatMemoryRepository` cũ **lọc cả hai loại message**, nên lượt kế tiếp chỉ còn đoạn cuối, không đạt mục tiêu full transcript dù order đúng.

**Hướng thay thế JDBC đúng:** `Session Memory` với `JdbcSessionRepository`, hoặc một event store tự xây bảo đảm đủ role, ordered parts, metadata và link ID.

## 12. Session Memory: giải pháp cho log công cụ đầy đủ

Spring AI 2.1 đưa vào **Session Memory** thay cho API ChatMemory cũ. Khác với snapshot message dạng phẳng, session quản lý **append-only event log** và một **prompt view** riêng. Việc compaction/cửa sổ thay đổi view chứ không xóa event log gốc ngay.

Hai Advisor phối hợp:

| Thành phần | Vị trí mặc định | Vai trò |
| --- | --- | --- |
| `SessionTurnAdvisor` | Ngoài vòng tool, order +200 | Quản lý cả lượt, xử lý trường hợp tool loop kết thúc đặc biệt và compaction |
| `ToolCallingAdvisor` | Order +300 | Thực thi vòng model/tool |
| `SessionMemoryAdvisor` | Trong vòng tool, order +1000 | Lấy prompt view và lưu tool call/results, model replies theo từng round |

### 12.1. Cấu hình SessionAdvisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .build())
        .build();

String answer = client.prompt()
        .user("Kiểm tra tiến độ Java")
        .advisors(
                SessionAdvisors.session(verifiedSessionId))
        .call()
        .content();
~~~

`sessionService` được cấu hình bằng InMemorySessionRepository cho test hoặc JdbcSessionRepository cho production, tùy nhu cầu và các starter Spring AI phù hợp. Đoạn trên minh họa API 2.1; cần bảo đảm imports bằng BOM thực tế khi triển khai. Có thể thay lời gọi `SessionAdvisors.session(...)` bằng context key `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` tương ứng.

### 12.2. Session Memory còn phải xử lý prompt view bị hỏng

Theo tài liệu Session ChatClient Integration 2.1:

- **Cửa sổ theo lượt:** view không cắt giữa tool call và result của cùng lượt.
- **Read guard:** phát hiện assistant tool call thiếu result hoặc tool result không có call; loại đoạn không nhất quán khỏi **prompt view** và cảnh báo nguyên nhân.
- **Write side:** tool call và result phải được lưu như những message có cấu trúc trong log.
- **Unanswered calls:** một lượt có thể tạm dừng chờ confirmation hoặc lỗi giữa chừng; SessionTurnAdvisor có cơ chế đánh dấu call thiếu result cho lượt tiếp theo.
- **Concurrency:** tài liệu cảnh báo không chạy hai call đồng thời trên cùng session khi chúng có thể xen kẽ events; ứng dụng nên tuần tự hóa yêu cầu theo session.

**Read guard không chữa lại dữ liệu nguồn đã mất.** Nó giúp không gửi prompt sai cho model. Một công cụ đã thực thi nhưng result không được lưu vẫn cần investigation; không tự kết luận tool chưa từng chạy.

### 12.3. Khi migration không thể lấy lại lịch sử

Nếu JDBC ChatMemoryRepository cũ đã lọc tool messages qua nhiều tháng, chuyển sang Session Memory **không thể khôi phục** những tool calls/results chưa từng được ghi. Migration phải xác định:

1. Dữ liệu nào còn đầy đủ.
2. Những lượt có final text nhưng thiếu tool transcript chỉ còn là history rút gọn.
3. Những lượt không hoàn tất phải có trạng thái rõ ràng.
4. Các side effects đã xảy ra phải đối chiếu từ hệ thống nghiệp vụ hoặc audit log được phép.
5. Lịch sử mới sau migration được ghi bằng Session Memory với schema và ID/ACL thích hợp.

## 13. Streaming: fragment không phải tool call hoàn chỉnh

Streaming làm lỗi “thiếu thông điệp trung gian” khó phát hiện hơn. Provider có thể phát từng mảnh arguments của tool call, ví dụ:

~~~text
Chunk 1: ToolCallPart PARTIAL, id=a, name=getProgress, args="{\"course"
Chunk 2: ToolCallPart PARTIAL, id=a, name=getProgress, args="Id\":\"spring"
Chunk 3: ToolCallPart PARTIAL, id=a, name=getProgress, args="-ai\"}"
Chunk cuối: ToolCallPart COMPLETE, id=a, name=getProgress,
            args="{\"courseId\":\"spring-ai\"}"
~~~

Từng fragment thường **chưa phải JSON hợp lệ** và **chưa được phép thực thi như một tool call độc lập**. Spring AI 2.1 có `ToolCallPart` và `StreamingParts`; partial tool call được nhận diện riêng, và các legacy view `AssistantMessage.getToolCalls()`/`hasToolCalls()` không coi nó là complete tool call.

### 13.1. Vì sao chỉ nhìn stream().content() không đủ?

`ChatClient.prompt().stream().content()` trả các **text deltas**. Tool-call argument fragments không nhất thiết mang text để hiển thị, nên không thể dùng số chunk text như số tool calls.

Khi cần quan sát loại part, hãy kiểm tra ở `.stream().chatResponse()` và các `Generation`/`MessagePart`; phân biệt phần partial và phần complete theo API đúng phiên bản.

**Không ghi từng arguments fragment vào ChatMemoryRepository như một `AssistantMessage` có tool call đã hoàn chỉnh.** Nếu stream bị hủy sau chunk 2, một bản ghi arguments JSON dở dang không nên được replay để thực thi tool.

### 13.2. Lỗi do tự aggregate sai

Một pipeline tự xây có thể gây lỗi:

~~~text
Model emits partial call(a)
  -> custom StreamAdvisor stores it as complete call(a)
  -> model stream is cancelled
  -> no ToolResponseMessage(a)
  -> next request replays orphan call(a)
  -> provider rejects prompt
~~~

Spring AI 2.1 đã thay đổi cơ chế partial streaming để tránh một nhánh sai trước đây. Tài liệu upgrade notes nêu cấu hình `streamToolCallResponses(...)` đã **bị loại bỏ**, bởi việc stream intermediate tool-call response xuống downstream trước đây có thể làm Memory Advisor lưu request công cụ mà không nhận được tool response đi kèm.

Không tái hiện phương pháp cũ bằng cách đăng ký một StreamAdvisor tự ghi partial chunks. Hãy quan sát progress phục vụ UI **riêng** với bản ghi transcript dùng để replay.

### 13.3. Test ba kết thúc

| Kịch bản | Điều phải xác minh |
| --- | --- |
| Model complete, tool có result | Chỉ lưu/replay complete tool call + result hợp lệ |
| Model error sau partial arguments | Không biến partial thành complete tool call |
| Subscriber cancel sau partial | Không ghi lời gọi chưa đủ vào history |
| Tool đã chạy nhưng stream hủy trước final | Lưu trạng thái tool thật ở event log, không giả định rollback |
| Retry sau lỗi | Không thực thi tool lần nữa nếu action cần idempotency |

`StepVerifier.thenCancel()` kiểm tra cancellation ở Reactor, nhưng **không chứng minh provider hoặc tool ngoài process đã dừng**. Khi cần audit, kết hợp test Flux với event store và fake tool để kiểm tra state sau khi hủy.

## 14. Tool confirmation: dừng có chủ đích khác hỏng lịch sử

Một số tool không được tự động chạy ngay, ví dụ gửi email, xóa file hoặc thực hiện thanh toán. Spring AI 2.1 có chức năng **tool call confirmation**: vòng tool dừng để người dùng chấp nhận hoặc từ chối.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient
    participant M as Model
    participant T as Tool
    U->>C: "Gửi báo cáo cho giáo viên"
    C->>M: Prompt + tool definitions
    M-->>C: ASSISTANT call(id=a, sendReport)
    C-->>U: Chờ xác nhận
    Note over C: Chưa có ToolResponseMessage(a)
    U->>C: Chấp thuận a
    C->>T: Thực thi sendReport
    T-->>C: TOOL result(id=a)
    C->>M: Tiếp tục với call+result
    M-->>U: Final answer
~~~

Một event log ở thời điểm “chờ xác nhận” có thể **cố ý chứa assistant tool call chưa được trả lời**. Nếu bạn chạy validator dành cho **transcript đã hoàn tất** lên trạng thái này, nó sẽ báo lỗi mặc dù workflow đang chờ hợp lệ.

### 14.1. Cần trạng thái rõ ràng

| Trạng thái nghiệp vụ | Lưu gì? | Có được đưa nguyên làm prompt hoàn chỉnh? |
| --- | --- | --- |
| `WAITING_CONFIRMATION` | Pending assistant call và identity của yêu cầu xác nhận | Chỉ theo protocol resume được thiết kế |
| `APPROVED` | Quyết định và danh sách calls được phép chạy | Không coi là tool result nghiệp vụ |
| `DENIED` | Kết quả từ chối theo hợp đồng | Phải phản ánh tool chưa chạy |
| `TOOL_RUNNING` | Event dispatch/idempotency key | Không tạo result “success” giả |
| `TOOL_COMPLETED` | Result thực, cùng ID | Có thể replay nếu full turn hợp lệ |
| `TOOL_FAILED` | Error result hoặc trạng thái lỗi có cấu trúc | Không tự chuyển thành thành công |
| `ABANDONED` | Call chưa được giải quyết, lý do và thời gian | Read guard/repair theo policy |

**Không suy ra “thiếu result = tool chưa chạy”.** Một request có thể đã thực thi side effect rồi crash trước khi ghi result. Muốn biết thực tế, phải đối chiếu idempotency/event log/hệ thống đích.

### 14.2. Người dùng gửi câu hỏi mới khi vẫn đang chờ xác nhận

Theo tài liệu Session Memory 2.1, một lượt mới có thể đóng một pending confirmation cũ bằng result placeholder biểu thị **không có kết quả được ghi nhận**, để prompt không còn call mồ côi. Đây là cơ chế giữ prompt hợp lệ, không phải bằng chứng tool chắc chắn chưa thực thi.

Nếu người dùng sau đó cố xác nhận lại pending call cũ, có nguy cơ tạo **result thứ hai cho cùng ID**. Ứng dụng nên từ chối resume một confirmation đã bị abandoned/closed.

### 14.3. Resume phải dùng lịch sử đã xác thực

Không để client gửi nguyên JSON `AssistantMessage` và `ToolResponseMessage` tùy ý rồi coi đó là dữ liệu đáng tin. Backend phải lưu request/decision state, đối chiếu ID/tenant/owner, xác thực quyền và tạo result từ quá trình thực thi thật.

Nếu phải đưa kết quả đã có vào một lượt ChatClient mới, **không đưa lại cả đoạn history vốn đã được Memory Advisor nạp** rồi tạo duplicate. Theo tài liệu tool confirmation, cách tiếp tục khác nhau tùy memory ngoài/inside loop và dạng result; cần tuân theo protocol của phiên bản triển khai và test prompt cuối.

## 15. returnDirect, giới hạn tool calls và vòng kết thúc đặc biệt

Không phải lượt tool nào cũng có dạng `assistant tool_call → TOOL result → assistant final`:

- Với `returnDirect=true`, công cụ có thể trả kết quả trực tiếp cho caller, **không gọi model thêm một round để diễn giải**.
- Nếu vượt giới hạn tool call của `ToolCallingAdvisor`, một số tool trong batch có thể đã chạy trước khi lỗi giới hạn xuất hiện.
- Khi một tool cần confirmation, vòng có thể tạm dừng trước khi thực thi.
- Lỗi network hoặc timeout có thể để lại trạng thái mơ hồ sau khi tool đã có side effect.

### 15.1. Vì sao trả thẳng kết quả cần attention đặc biệt?

~~~text
USER "Tra trạng thái đăng ký"
ASSISTANT tool_call(id=x)
TOOL result(id=x, returnDirect=true)
[Không có ASSISTANT final mới từ model]
~~~

Nếu một Advisor chỉ ghi ở bước “model trả câu trả lời cuối”, phần result của `returnDirect` có thể không được lưu theo cách cần thiết. SessionTurnAdvisor của Spring AI 2.1 được thiết kế ghi tool results khi tool loop kết thúc mà **không có model round tiếp theo**, ví dụ `returnDirect` hoặc breach giới hạn tool.

Ở một hệ cũ hoặc pipeline tùy chỉnh, hãy test rõ path này. Không tự tạo thêm assistant final message giả chỉ để hoàn tất UI nếu không có hợp đồng nghiệp vụ.

### 15.2. Tool-call limit không có nghĩa các tool trước đó chưa chạy

Khi một batch có nhiều calls, hệ thống có thể chạm giới hạn sau khi một số tool đã hoàn tất. Không được retry toàn batch từ đầu chỉ vì final response báo lỗi giới hạn.

Spring AI 2.1 có metadata để ghi nhận một số partial tool responses khi giới hạn bị vi phạm. Khi debug, hãy giữ quan sát **ID/call count/outcome**, không log arguments chứa thông tin cá nhân.

### 15.3. Retry đúng hơn là “gọi lại tất cả”

Một policy an toàn:

1. Tìm kết quả đã commit cho `turnId + toolCallId`.
2. Nếu tool action idempotent, có thể dùng response cũ.
3. Nếu tool chưa chạy, xác thực quyền và dispatch một lần.
4. Nếu trạng thái `UNKNOWN`, đối soát hệ thống đích trước khi retry.
5. Không gọi tool phá hủy, gửi email hoặc thanh toán lặp lại chỉ để lấp chỗ trống của transcript.
6. Chỉ lưu `ToolResponseMessage` thật/được xác nhận theo cùng ID và sau call tương ứng.

## 16. Hai lượt đồng thời trên cùng conversation làm rối chuỗi

Giả sử người dùng bấm gửi hai câu hỏi liên tiếp khi C1 đang xử lý tool:

~~~text
R1: USER "Gửi báo cáo"
R1: ASSISTANT call(a)
R2: USER "Kết quả thế nào?"
R2: ASSISTANT final("Đang xem")
R1: TOOL result(a)
R1: ASSISTANT final("Đã gửi")
~~~

Nếu một repository hoặc event log cho phép message xen kẽ như trên, prompt view theo thứ tự đơn thuần có thể thấy **USER mới trước khi tool response của lượt cũ tới**.

### 16.1. Cần điều phối theo conversation/session

Lựa chọn:

| Cách | Ưu điểm | Điều phải kiểm chứng |
| --- | --- | --- |
| Chỉ một active turn/conversation | Không xen call/result giữa lượt | Queue/lease đa instance |
| Optimistic revision/compare-and-swap | Phát hiện write dựa trên snapshot cũ | Xử lý retry/chuyển state |
| Append-only log theo turn ID | Có event đầy đủ | Prompt view xây theo ranh giới lượt |
| Fencing token khi lease hết hạn | Loại writer cũ | Mọi writer tuân thủ tại commit |
| Application-level queue per session | Dễ biểu đạt thứ tự | Không bỏ sót khi crash/restart |

**Một `synchronized` trong JVM không giải quyết hệ nhiều instance.** Đừng giữ database row lock trong suốt lời gọi model/tool chậm; nên dùng trạng thái/lease và transaction ngắn ở các điểm cập nhật.

### 16.2. ChatMemoryRepository.saveAll có thể mất lượt

`ChatMemoryRepository.saveAll(id, messages)` thay thế snapshot của hội thoại. Nếu R1/R2 cùng đọc phiên bản cũ rồi ghi hai snapshot khác nhau, lượt ghi cuối có thể **đè** lượt kia. Khi một bên có tool pair, việc mất một phần/lượt có thể gây lệch nhận thức lịch sử.

Không chỉ kiểm tra thứ tự message, cần kiểm tra **version của snapshot và idempotency**. Với Session Memory, docs cũng yêu cầu app không chạy hai calls đồng thời trên cùng session vì session log không tự biết lượt nào đang còn active.

## 17. Serialization: role, parts, error và opaque payload

Một serializer chỉ lưu `getText()` là không đủ cho transcript tool. Trong Spring AI 2.1, `Message` có thể chứa ordered `MessagePart`:

- `TextPart`: nội dung văn bản.
- `ToolCallPart`: ID/name/arguments và attributes/payload.
- `ToolResultPart`: ID/name, nested contents, `isError` và payload.
- `MediaPart`: ảnh, âm thanh hoặc dữ liệu media.
- `ReasoningPart`: phần reasoning theo cơ chế provider.
- `UnknownPart`: phần payload đặc thù chưa mô hình hóa đầy đủ.

### 17.1. Những phép chuyển đổi mất dữ liệu

~~~java
// MẤT CẤU TRÚC: chỉ để minh họa anti-pattern.
String serialized = history.stream()
        .map(message -> message.getText() == null
                ? "" : message.getText())
        .collect(java.util.stream.Collectors.joining("\n"));
~~~

Khi deserialize, chuỗi trên không còn role, ID tool call, result name, thứ tự parts hay metadata. Một assistant chỉ chứa tool call có thể biến thành dòng rỗng. Không có cách khôi phục chính xác từ một chuỗi text đã làm mất thông tin.

### 17.2. JSON envelope có phiên bản

~~~json
{
  "schemaVersion": 2,
  "conversationId": "t:T1:c:C42",
  "turnId": "turn-9",
  "sequence": 12,
  "role": "ASSISTANT",
  "parts": [
    {
      "kind": "tool_call",
      "id": "call_abc",
      "type": "function",
      "name": "getCourseProgress",
      "arguments": "{\"courseId\":\"spring-ai\"}"
    }
  ],
  "metadata": {
    "source": "chat-model",
    "createdAt": "2026-11-28T09:00:00Z"
  }
}
~~~

Đây là **schema nghiệp vụ minh họa**, không phải JSON mặc định của Spring AI. Với tool result tương ứng, cần `role=TOOL`, `parts.kind=tool_result`, `id=call_abc` và dữ liệu có cấu trúc của result.

### 17.3. Bảo toàn opaque payload khi provider yêu cầu

Một số provider cần dữ liệu đặc thù từ response trước (ví dụ signature của tool call/reasoning) để tiếp tục một lượt. `OpaquePayload` có thể chứa thông tin không thể tự tái tạo từ text.

Nếu serializer bỏ payload mà provider yêu cầu, prompt có thể bị từ chối dù ID/tool name/result đều còn. **Không tự xóa, diễn giải hoặc gửi opaque payload sang provider khác** khi không biết contract; cần versioned codec, policy bảo mật và kiểm thử đúng provider.

### 17.4. Fallback cho unknown parts

Nếu codec gặp `UnknownPart` hoặc nested media mà không hỗ trợ, nên:

- Chặn replay có thông báo và đưa event vào hàng chờ migration, hoặc
- Lưu dạng opaque theo schema provider được phép và có version, hoặc
- Dùng cơ chế lưu mặc định đã được kiểm thử hỗ trợ full parts.

Không bỏ qua part lạ rồi tuyên bố round-trip thành công. Với dữ liệu không thể lưu theo chính sách quyền riêng tư, giảm tính năng replay một cách **minh bạch**, không đánh tráo bằng việc tạo message giả.

## 18. Quy trình phục hồi khi history đã hỏng

Phục hồi cần phân biệt **prompt view** (những gì model nhận) với **source of truth** (event log và kết quả tool thực sự đã xảy ra).

### 18.1. Khoanh vùng trước khi sửa

1. Đánh dấu conversation/turn đang lỗi, hạn chế tự động replay.
2. Chụp snapshot kỹ thuật được phép, có retention ngắn; không ghi nguyên tool arguments/results ra log.
3. Xác minh owner/tenant trước khi đọc history.
4. Chạy `ToolTranscriptValidator` trên **view hoàn tất** được đưa vào model.
5. So sánh với repository trước/sau save và event log độc lập.
6. Đối chiếu trạng thái tool từ hệ đích, nhất là hành động có side effect.
7. Không tự retry tool đang ở trạng thái không rõ đã thực thi hay chưa.

### 18.2. Chọn cách sửa theo dữ liệu còn lại

| Dữ liệu còn lại | Cách sửa |
| --- | --- |
| Event log đủ cả call/result, prompt view bị lọc sai | Sửa filter/compaction và dựng view mới |
| Có cả pair nhưng sai thứ tự | Phục hồi sequence theo turn ID với migration có audit |
| Call pending chờ confirmation | Giữ trạng thái pending và dùng protocol resume |
| Call không có result, tool được xác nhận chưa thực thi | Ghi trạng thái chưa chạy hoặc dispatch sau khi được duyệt |
| Không rõ tool đã thực thi hay chưa | Đối soát idempotency/audit/hệ đích trước mọi retry |
| Tool đã chạy, result còn đáng tin ở hệ đích | Khôi phục result với ID gốc sau khi kiểm tra quyền |
| Tool đã chạy, result không thể tìm lại | Đánh dấu kết quả không rõ, tránh đưa call mồ côi vào view |
| Chỉ còn USER + ASSISTANT final | Giữ transcript rút gọn, không bịa intermediate messages |
| Chỉ có arguments fragment chưa hoàn tất | Không biến fragment thành complete tool call |
| Repository không hỗ trợ tool role | Chuyển sang Session Memory/full-message store |

**Không chèn một `ToolResponseMessage("success")` giả.** Cách ấy khiến model tin rằng hệ thống đã cập nhật dữ liệu hoặc gửi email dù không có bằng chứng.

### 18.3. Kiểm tra sau sửa

- Tool call/result trong prompt view đúng ID, role, name và thứ tự.
- Không có result mồ côi, call chưa trả lời trong **lượt được đánh dấu hoàn tất**.
- Metadata và opaque payload cần thiết được giữ trong trường hợp replay.
- Migration/repair được ghi nhận, không ghi đè source of truth không phục hồi được.
- Tái chạy test fake model/provider sandbox không còn schema errors.
- Không chạy lại tool có side effect khi kiểm tra.
- Không tăng phạm vi đọc ngoài ACL.
- Restart/retry không tái tạo lỗi.

Nếu production chưa thể chuyển lưu trữ ngay, có thể trả Memory Advisor về **ngoài vòng tool** mặc định, để ToolCallingAdvisor tự giữ history trong lượt và chỉ lưu user/final assistant ở kho cũ. Đây là biện pháp giảm thiểu để prompt không hỏng, **không khôi phục lịch sử công cụ đầy đủ**.

## 19. Kiểm thử round-trip repository

Dùng fixture `ToolTranscriptFixtures.validTurn()` từ mục 10 để xác định mất dữ liệu xảy ra ở nơi lưu hay do prompt view.

### 19.1. InMemoryChatMemoryRepository

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

class InMemoryToolTranscriptRoundTripTest {

    @Test
    void keepsToolCallsAndResults() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        String id = "tool-fixture-1";
        List<Message> original =
                ToolTranscriptFixtures.validTurn();

        repository.saveAll(id, original);

        List<Message> restored =
                repository.findByConversationId(id);

        assertEquals(original.size(), restored.size());
        assertDoesNotThrow(() ->
                ToolTranscriptValidator
                        .requireComplete(restored));
    }
}
~~~

Test trực tiếp repository tránh nhầm serialization với chính sách cửa sổ của `MessageWindowChatMemory`. Nếu cấu hình `maxMessages` quá nhỏ, một lượt có thể bị loại ngay cả khi repository có khả năng lưu đầy đủ.

### 19.2. Characterization test cho JDBC, Mongo và Cassandra

Theo giới hạn đã được tài liệu Spring AI mô tả:

~~~text
Input:
  USER
  ASSISTANT [tool_call(id=a)]
  TOOL      [result(id=a)]
  ASSISTANT [final]

Readback từ ChatMemoryRepository JDBC/Mongo/Cassandra:
  USER
  ASSISTANT [final]
~~~

Đừng kết luận Spring AI đang hỏng chỉ vì test này không giữ tool pair; các backend ấy không đáp ứng yêu cầu full transcript. Nếu cần JDBC bền vững, chuyển sang `JdbcSessionRepository` và kiểm tra lại toàn bộ role/parts/tool links bằng integration test.

### 19.3. Test prompt view tách khỏi test lưu dữ liệu

Ngay cả khi event log giữ đủ pair, một event filter chỉ chọn `USER/ASSISTANT` vẫn có thể làm view thiếu `TOOL`. Vì thế phải có hai test khác nhau:

1. **Storage test:** role, parts, IDs, thứ tự và metadata có được đọc lại từ backend đúng không?
2. **Prompt view test:** model có thật sự nhận một lượt hoàn chỉnh và hợp lệ không?

Trong Session Memory, read guard có thể loại đoạn không hợp lệ khỏi prompt, nhưng cần kiểm tra WARN và nguyên nhân vì nội dung có thể không còn xuất hiện trong ngữ cảnh.

### 19.4. Test bền vững qua restart

Một bộ test tích hợp nên:

1. Tạo DB/SessionRepository trong môi trường test cô lập.
2. Ghi một lượt có hai tool calls và results.
3. Đọc lại và chạy validator.
4. Khởi tạo một instance/service khác dùng cùng kho.
5. Đọc lại lần nữa, xác minh role/sequence/ID không mất.
6. Compact/window rồi xác minh prompt view không cắt giữa lượt.
7. Gửi thêm một câu hỏi, kiểm tra response model dùng đúng lịch sử.
8. Lặp với failed/pending/returnDirect turn.

## 20. Kiểm thử ChatClient qua hai vòng model

Một fake ChatModel có thể cung cấp hai phản hồi định trước:

- **Model round 1:** trả `AssistantMessage` yêu cầu tool `a`.
- **ToolCallback giả:** trả result cho tool `a`.
- **Model round 2:** trả `AssistantMessage` final.

Test cần thu lại `Prompt` của từng lần model được gọi, không chỉ nhìn chuỗi final. Kỳ vọng:

~~~text
First model invocation:
  USER "Kiểm tra tiến độ" + tool definition

Second model invocation:
  USER "Kiểm tra tiến độ"
  ASSISTANT tool_call(id=a)
  TOOL result(id=a)
  (tool call/result không bị lặp)

Final answer:
  ASSISTANT text "Bạn hoàn thành 7/10 bài"
~~~

### 20.1. Ma trận cấu hình cần chạy

| Cấu hình | Lịch sử sau một lượt | Kết luận |
| --- | --- | --- |
| Memory ngoài loop, tool tự giữ history | USER + final ASSISTANT | Đúng mặc định |
| Memory trong loop, InMemory/Redis/Neo4j | Intermediate messages được hỗ trợ | Cần round-trip test |
| Memory trong loop, JDBC ChatMemory cũ | Mất tool messages | Không dùng cho full transcript |
| SessionAdvisors + JDBC SessionRepository | Event log đầy đủ, view theo lượt | Đề xuất khi cần JDBC/tool history |
| Custom tool loop | Tùy implementation | Phải kiểm tra từng model prompt |

### 20.2. Negative tests không thể thiếu

| Ca | Kỳ vọng |
| --- | --- |
| Một trong hai tool results bị mất | Validator phát hiện |
| Result đến trước call | Validator từ chối |
| Result name sai dù ID đúng | Validator từ chối |
| Retry tạo result thứ hai | Không replay như hai kết quả hợp lệ |
| Tool throw trước result | Không bịa success; status được ghi |
| ReturnDirect không có model round cuối | Tool result vẫn được quản lý theo hợp đồng |
| Confirmation chờ | Được coi là pending, không ép validator complete |
| Confirmation đã abandoned | Không resume tạo result thứ hai |
| Streaming hủy sau partial arguments | Không lưu partial như call hoàn chỉnh |
| Hai lượt cùng session | Không xen messages hoặc lost update |
| Sai tenant biết conversation ID | Không được đọc/tool/replay |
| Xóa khi tool đang chạy | Không ghi muộn sau deletion barrier |

## 21. Observability: đủ dữ liệu để chẩn đoán, không làm lộ tool payload

Lỗi tool transcript thường khó nhìn thấy nếu log chỉ có câu trả lời cuối. Cần theo dõi **cấu trúc thông điệp**, không mặc định lưu nội dung nhạy cảm.

| Trường cần theo dõi | Cách ghi an toàn |
| --- | --- |
| Turn/attempt ID | Correlation ID không chứa thông tin cá nhân |
| Conversation ID | Tham chiếu đã băm/ẩn hoặc trace có ACL, không đưa raw ID vào metrics |
| Advisor order | Tên Advisor và giá trị `getOrder()` |
| Tool-call count | Số calls trong lượt, không in arguments |
| Tool-result count | Tách success/error/pending |
| Missing pair count | Số call chưa được trả lời ở **lượt đã hoàn tất** |
| Orphan result count | Số result không có call tương ứng |
| Role sequence | Vai trò và vị trí, không cần text |
| Repository kind | Loại backend, phiên bản |
| Stream outcome | `complete/error/cancel/timeout` |
| Compaction/window | Số turns bị cắt, số events trong view |
| Provider validation failure | HTTP status và error category |
| Tool execution state | `NOT_RUN/RUNNING/SUCCEEDED/FAILED/UNKNOWN` |
| Revision/fence conflicts | Số lần từ chối ghi snapshot cũ |

### 21.1. Metric Micrometer dùng nhãn cardinality thấp

~~~java
import io.micrometer.core.instrument.MeterRegistry;

public final class ToolTranscriptMetrics {

    private final MeterRegistry registry;

    public ToolTranscriptMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordMismatch(
            String backendKind,
            String mismatchKind) {

        // Chỉ truyền giá trị từ enum/allowlist.
        registry.counter(
                "app.tool.transcript.mismatch",
                "backend", backendKind,
                "kind", mismatchKind)
                .increment();
    }
}
~~~

**Không dùng** raw user ID, conversation ID, full tool name không được kiểm soát, exception message hoặc tool arguments làm labels của metrics; các giá trị nhiều và nhạy cảm gây cardinality explosion và rò rỉ dữ liệu.

### 21.2. Trace tối thiểu có thể hỗ trợ chẩn đoán

~~~json
{
  "turnRef": "opaque-correlation-key",
  "advisorOrders": [200, 300, 1000],
  "roles": ["USER", "ASSISTANT", "TOOL", "ASSISTANT"],
  "toolCalls": 1,
  "toolResults": 1,
  "orphanResults": 0,
  "pendingCalls": 0,
  "outcome": "complete",
  "backendKind": "session-jdbc"
}
~~~

Đây là **schema ghi log ứng dụng minh họa**, không phải output mặc định của Spring AI. Nếu cần forensic với nội dung thật, phải có quyền truy cập riêng, retention ngắn và kiểm tra nghĩa vụ bảo vệ dữ liệu.

### 21.3. Cảnh báo nên thiết lập

- Provider báo prompt tool invalid tăng đột ngột sau deploy.
- Truy vấn session bị read guard drop nhiều thông điệp.
- Complete turns có số tool calls và results không khớp.
- Nhiều retry của tool có side effect.
- Stream cancel nhưng hệ thống vẫn ghi final response không đúng policy.
- Hai request trên cùng conversation làm revision/sequence conflict.
- Kích thước prompt tăng mạnh sau khi đổi order/internal history.
- Tỷ lệ lỗi serialization/unknown part tăng sau nâng Spring AI hoặc provider.

Không kết luận “số tool calls luôn bằng số tool results ở mọi thời điểm”: pending confirmation là trạng thái chờ hợp lệ. Metric lỗi phải lọc những **turn đã kết thúc** và xét loại terminal state.

## 22. An toàn dữ liệu, phân quyền và quản lý chi phí

Tool arguments/results có thể chứa mã sinh viên, lịch học, email, dữ liệu tài chính hoặc đường dẫn nội bộ. Một history có cấu trúc đầy đủ thường chứa **nhiều dữ liệu nhạy cảm hơn** transcript text-only.

### 22.1. Quy tắc an toàn

1. Kiểm tra owner/tenant trước khi đọc `ChatMemory` hoặc Session log.
2. Tool tự kiểm tra quyền tại thời điểm thực thi, không tin nội dung prompt là credential.
3. Không nâng `ToolResponseMessage` lên `SystemMessage` để đi vòng role validation.
4. Không dùng một đoạn RAG làm bằng chứng hệ thống đã thực thi tool.
5. Không ghi raw prompt/tool payload trong production để debug theo mặc định.
6. Giữ provider opaque payload chỉ khi được phép và cần cho replay.
7. Đặt retention, encryption at rest, ACL và quy trình xóa cho từng loại dữ liệu.
8. Dùng idempotency key khi tool có side effect.
9. Khi xóa conversation, ngăn writer cũ bằng tombstone/epoch tại commit.
10. Khi khôi phục history, không tăng quyền truy cập cho người chỉ biết conversation ID.

### 22.2. Xóa một cuộc hội thoại không tự xóa mọi nơi

`ChatMemory.clear(id)` có thể xóa dữ liệu của repository cũ nhưng không tự xóa:

- Session event log thuộc kho khác.
- Vector Store chứa semantic memory.
- Cache/file/tool result attachments.
- Traces hoặc backup có retention riêng.
- Email hoặc hành động đã commit tại hệ ngoài.

Không hứa rằng mọi side effect đã được hoàn tác chỉ vì một hàm clear đã trả về.

### 22.3. Tối ưu context không được bỏ một nửa tool pair

Giữ đầy đủ tool calls/results có thể tăng input tokens và độ trễ model. Khi vượt context budget:

- Chỉ giữ các lượt gần và có giá trị, với ranh giới trọn vẹn.
- Tóm tắt **lượt hoàn tất** kèm nguồn nếu policy cho phép.
- Không đưa JSON result quá lớn khi có thể trả các field đã được duyệt.
- Đừng bỏ riêng ToolResponseMessage để tiết kiệm tokens.
- Tránh lưu nguyên tool result vào Vector Store nếu chỉ cần vài facts có consent.
- Đo prompt tokens, retries, số model rounds và chi phí thật theo provider.

`maxMessages`, `topK` và số tool calls không phải trần token. Một tool response JSON dài có thể vượt context dù chỉ là một message.

## 23. Bảng chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân nên kiểm tra | Bước xử lý |
| --- | --- | --- |
| Provider từ chối assistant tool_calls thiếu result | Tool result bị drop hoặc sai order | Kiểm tra prompt view, ID và terminal state |
| Provider báo tool result không có call | Call bị filter/eviction hoặc serializer làm mất | Kiểm tra repository, view và builder |
| Tool hoạt động ở lượt đầu, bot quên ở lượt sau | Memory ngoài loop chỉ lưu final | Đúng default; chuyển Session Memory nếu cần replay |
| JDBC save thành công nhưng tool pair biến mất | Repository lọc unsupported message types | Dùng Session JDBC khi cần full transcript |
| Mongo/Cassandra tool history mất | Giới hạn repository | Đổi kiến trúc hoặc chỉ lưu final |
| Có tool pair trong DB, prompt vẫn thiếu | Event filter/window/compaction sai | So sánh storage với prompt view |
| Chỉ thấy assistant call mà không có result trong stream | Partial arguments/cancel/error | Không replay partial như complete |
| Tool name đúng nhưng vẫn mismatch | Tool call IDs không khớp | Giữ ID khi serialize/resume |
| Cùng tool chạy hai lần | Retry/duplicate subscription/confirmation resume | Idempotency và audit |
| Hai results cùng ID | Retry hoặc tool result được chèn hai lần | Kiểm tra turn ID và loại duplicate theo policy |
| Một trong hai parallel tool results mất | Aggregator/serializer hoặc tool error | Kiểm tra đủ ID và trạng thái lỗi |
| Sau tăng `maxMessages` vẫn thiếu tool messages | Backend không hỗ trợ subtype | Đổi repository/session, không tăng window vô hạn |
| Khi bật Memory trong loop thì prompt dài/lặp | Internal history cũng đang bật hoặc duplicate Advisor | Một nơi quản lý history, kiểm tra order |
| ToolCallingAdvisor bị đăng ký trùng | Cấu hình thủ công + auto-registration | Giữ đúng một ToolAdvisor |
| Error xuất hiện sau upgrade | API/order/streaming semantics thay đổi | Đối chiếu release notes, chạy characterization tests |
| Model báo lỗi sau restart | Serializer hoặc migration mất role/parts | Test round-trip qua restart |
| Bot vẫn gọi tool dù vừa chạy | Final text không có audit fact hoặc tool log không được lưu | Thiết kế session/event store, idempotency |
| Confirmation resume thất bại | Pending call đã đóng hoặc kết quả đến muộn | Không gửi result thứ hai, kiểm tra decision state |
| returnDirect không có assistant final | Hợp đồng returnDirect | Không bịa final; dùng SessionTurnAdvisor theo flow |
| Model nhận ToolResponse như user text | Mapping role sai | Giữ đúng MessageType.TOOL |
| Stream cancel nhưng tool gửi email | Side effect ngoài Reactor | Xác minh hệ đích; compensation nếu có |
| Người dùng khác thấy tool result | Sai ACL hoặc conversation ID | Chặn tại backend trước retrieval/tool execution |
| Kết quả câu trả lời sai nhưng prompt hợp lệ | Tool data/business logic sai, không phải message schema | Debug tool/provider riêng |

## 24. Bài thực hành: điều tra một hội thoại bị lỗi

**Bối cảnh:** xây trợ lý Spring AI cho người học Java, dùng ChatClient và công cụ `getCourseProgress`, đồng thời hỗ trợ lưu history, restart, streaming và approval trước khi gửi email.

### Phần A — Tạo và nhận diện lỗi

1. Tạo `UserMessage` yêu cầu tiến độ.
2. Tạo `AssistantMessage` có hai tool calls với ID khác nhau.
3. Tạo `ToolResponseMessage` có hai results đúng ID.
4. Thêm `AssistantMessage` cuối trả lời người học.
5. Chạy `ToolTranscriptValidator.requireComplete`, xác nhận hợp lệ.
6. Lần lượt xóa một result, đổi ID, đổi name và đảo thứ tự messages.
7. Chứng minh validator phát hiện từng loại.
8. Tạo một assistant chỉ có tool calls, `getText()` rỗng/null; không để nó biến mất khi encode.
9. Tạo cặp call/result với một tool trả error, ghi trạng thái rõ ràng.

### Phần B — Repository và Advisor

10. Lưu/đọc fixture bằng InMemoryChatMemoryRepository, so sánh role và tool links.
11. Tạo test riêng với JdbcChatMemoryRepository, quan sát giới hạn mất tool messages.
12. Tạo ChatClient có MessageChatMemoryAdvisor **ngoài loop**; sau hai lượt xem memory chứa gì.
13. Đưa memory vào loop với backend tương thích; xác minh history có tool steps.
14. Đọc/kiểm tra `getOrder()` của các Advisor và xác minh chỉ một ToolAdvisor.
15. Tạo cấu hình SessionAdvisors với InMemorySessionRepository, xem log/view của một lượt.
16. Thiết kế migration sang JdbcSessionRepository nếu cần giữ lịch sử công cụ qua restart.

### Phần C — Các nhánh hiếm

17. Mô phỏng stream phát partial tool arguments rồi bị cancel; không ghi thành complete call.
18. Mô phỏng confirmation đang chờ, sau đó user gửi lượt mới; không tạo result thứ hai nếu confirmation cũ bị đóng.
19. Mô phỏng `returnDirect`: không có model final round nhưng tool result được xử lý theo contract.
20. Mô phỏng tool lỗi rồi retry; sử dụng idempotency key, tránh side effect lặp.
21. Gửi hai request đồng thời trên cùng conversation; kiểm tra thứ tự lượt và revision conflict.
22. Xóa conversation khi tool còn chạy; xác minh writer muộn bị chặn.
23. Truy cập conversation khác tenant; backend phải chặn trước khi xem tool details.
24. Ghi metric số call/result/mismatch với labels cardinality thấp, không log payload.

### Tiêu chí hoàn thành

- Không nhầm memory mặc định ngoài loop với lỗi prompt thật.
- Các cặp tool call/result được so khớp đúng role, ID và thứ tự.
- Biết backend nào không giữ được full transcript và có giải pháp JDBC phù hợp.
- Một pending call không bị xử lý như final answer thành công.
- Không tái thực thi tool nhạy cảm khi chỉ cần sửa lịch sử.
- Có kiểm thử qua restart, stream cancel, concurrent turns và authorization.
- Có kế hoạch lưu/xóa/retention và kiểm soát chi phí context.

## 25. Câu hỏi tự kiểm tra

**1. Vì sao ChatMemoryRepository không có tool messages chưa chắc là lỗi?**

Vì Memory Advisor mặc định nằm ngoài vòng tool, chỉ lưu user và final assistant. ToolCallingAdvisor vẫn có thể quản lý intermediate history trong cùng lượt.

**2. Khi nào prompt tool thật sự sai?**

Khi model nhận assistant tool call thiếu tool result, tool result không có call, ID/name không khớp, hoặc thứ tự/role không hợp lệ theo provider.

**3. Vì sao hai tool calls cùng tên phải có ID riêng?**

Vì tool name không định danh một lần gọi cụ thể. ID phân biệt các lần gọi và tương quan đúng result.

**4. JDBC ChatMemoryRepository có giữ đầy đủ tool transcript trong Spring AI 2.1 không?**

Không. Nó lọc các AssistantMessage chứa tool calls và ToolResponseMessage. Khi cần JDBC full history, xem Session Memory/JdbcSessionRepository.

**5. Tăng maxMessages có sửa được việc backend lọc tool response khi save không?**

Không. Những messages chưa từng được lưu không thể xuất hiện khi mở rộng cửa sổ.

**6. Memory Advisor trong loop cần lưu ý gì?**

Repository phải hỗ trợ tool messages và không để ToolCallingAdvisor tự gắn thêm toàn bộ internal history, tránh duplicate. Kiểm tra order và tool advisor count.

**7. Nếu một lượt có hai calls nhưng chỉ một result, có được coi complete không?**

Không nếu contract yêu cầu cả hai trả kết quả. Cần kiểm tra ID và trạng thái lỗi/pending thay vì chỉ đếm calls.

**8. Partial ToolCallPart trong streaming có được thực thi ngay không?**

Không. Arguments fragment có thể chưa hợp lệ; chờ complete tool call theo contract.

**9. Một pending call chờ confirmation có luôn là corrupted history?**

Không. Đó có thể là trạng thái tạm dừng hợp lệ. Cần protocol resume và state rõ.

**10. Nếu user bỏ qua confirmation rồi gửi câu hỏi mới, có nên chấp thuận confirmation cũ sau đó không?**

Không tùy tiện. Nếu lượt chờ đã bị đóng/abandoned, resume có thể tạo result thứ hai cho cùng call.

**11. returnDirect khác tool round thông thường thế nào?**

Tool result có thể đi thẳng về caller, không có model round cuối. SessionTurnAdvisor xử lý trường hợp lưu result này.

**12. Có thể sửa lỗi bằng cách đổi ToolResponseMessage thành UserMessage không?**

Không. Sai role và ranh giới trust, có thể tạo prompt injection và làm mất correlation.

**13. Nếu tool side effect đã chạy nhưng result không được lưu, có nên chạy lại tool ngay?**

Không. Phải đối soát idempotency/audit/hệ thống đích trước. Không tự giả định tool chưa chạy.

**14. Session Memory có giúp gì?**

Log append-only và prompt view theo lượt, giữ tool calls/results; read guard kiểm tra đoạn bất toàn, nhưng không phục hồi được dữ liệu trước đây chưa từng lưu.

**15. Vì sao không chạy hai calls song song trên cùng session nếu không có điều phối?**

Chúng có thể xen messages/turns, gây result mồ côi hoặc khiến bước kiểm tra orphan nhầm giữa các lượt.

**16. Có thể dùng VectorStoreChatMemoryAdvisor thay event log cho tool replay không?**

Không. Bộ nhớ ngữ nghĩa chứa văn bản tìm theo similarity, không bảo toàn role/ordered tool IDs như transcript.

**17. Có thể log full prompt/tool response để debug production không?**

Chỉ khi có chính sách/quyền phù hợp và giới hạn chặt. Nên mặc định log cấu trúc, counts và correlation metadata an toàn.

**18. Test final answer đúng có chứng minh prompt tool hợp lệ không?**

Không. Fake model có thể sinh final text giống kỳ vọng mà không dùng tool. Phải kiểm tra các `Prompt`/events ở từng iteration.

## 26. Tổng kết và tài liệu tham khảo

**Chẩn đoán lỗi chuỗi công cụ phải kiểm tra cả ba lớp: những gì tool thực hiện, những gì framework đưa vào prompt và những gì bộ nhớ thật sự lưu lại.**

Quy trình phù hợp:

1. Kiểm tra role và ID của `ASSISTANT tool_call` với `TOOL result`.
2. Xác định đang thiếu **cả cặp theo thiết kế** hay thiếu **một nửa cặp do lỗi**.
3. Phân biệt runtime history bên trong ToolCallingAdvisor với ChatMemoryRepository giữa các lượt.
4. Kiểm tra repository compatibility, Advisor order, event filter, window/compaction, streaming và confirmation.
5. Phục hồi từ nguồn đáng tin, không bịa result hoặc chạy lại tool có side effect.
6. Nếu cần đầy đủ lịch sử tool trên JDBC, chọn Session Memory/JdbcSessionRepository.
7. Tạo unit/integration tests cho cả completion, error, cancel, restart và concurrency.
8. Bảo vệ quyền riêng tư, session ID, token budget và retention.

Theo Spring AI **2.1.0**, `MessageChatMemoryAdvisor` và nhóm ChatMemory API cũ đã được đánh dấu deprecated, hướng thay thế là **Session Memory**. Sự thay đổi API không làm biến mất trách nhiệm của ứng dụng trong việc kiểm tra quyền, kiểm soát trạng thái tool và quản lý đồng thời.

### Tài liệu tham khảo chính thức

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vòng tool, Memory Advisor trong/ngoài loop, partial streaming và backend compatibility.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): order, history behavior, giới hạn và cấu hình.
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): chờ duyệt và tiếp tục tool calls.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MessageChatMemoryAdvisor, JDBC/Mongo/Cassandra filtering, window và repository.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only events, view, compaction, repository.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): SessionAdvisors, tool-call integrity, read guard, concurrency.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping ChatMemory sang session APIs.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi order, internal history, streaming tool-call responses, yêu cầu conversation ID.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): ChatClient, per-request Advisor context, call và stream.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): chain, order, StreamAdvisor và CallAdvisor.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): khi dùng semantic memory, không thay thế tool transcript.
