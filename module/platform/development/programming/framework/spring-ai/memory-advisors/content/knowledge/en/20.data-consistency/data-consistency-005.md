# Thời điểm ghi câu hỏi và câu trả lời khi gọi mô hình thất bại trong Spring AI

## 1. Bài toán: người dùng đã hỏi nhưng trợ lý chưa trả lời

Một ứng dụng sử dụng `ChatClient` và `MessageChatMemoryAdvisor` để nhớ hội thoại:

```text
U1: Tôi muốn thiết kế chatbot học Java.
A1: Bạn có thể bắt đầu từ ChatClient.

U2: Tôi định lưu lịch sử bằng PostgreSQL.
A2: Bạn có thể dùng repository JDBC.

U3: Cấu hình JDBC chi tiết như thế nào?
    (Nhà cung cấp model timeout, không có câu trả lời hoàn chỉnh)
```

Người dùng thấy lỗi “Không thể trả lời lúc này” rồi thử hỏi lại. Trong database, có thể đã xuất hiện `U3` nhưng **chưa có `A3`**. Đó không nhất thiết là bug serializer: **câu hỏi và câu trả lời được ghi ở hai thời điểm khác nhau** trong một số implementation Memory Advisor.

Nếu ứng dụng ghi nhận sai trạng thái, ba vấn đề xuất hiện:

1. **Trí nhớ thiếu cặp:** lượt kế tiếp chứa một `UserMessage` chưa được trả lời.
2. **Retry trùng câu hỏi:** gửi lại U3 có thể tạo hai `UserMessage` tương tự.
3. **Mất tính nhất quán giữa UI và DB:** có trường hợp model đã trả lời nhưng repository ghi lỗi, nên UI thấy A3 còn memory không thấy.

Bài thuộc chương **Nhất quán dữ liệu** của module **SPRING_AI_MEMORY_ADVISORS**, tập trung vào đề mục **“Thời điểm ghi câu hỏi và câu trả lời khi gọi mô hình thất bại”**. Module học quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`, lưu/truy xuất thông điệp, giới hạn cửa sổ, mở rộng trí nhớ ngữ nghĩa bằng Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

**Mục tiêu trung tâm:** phân biệt **lúc hệ thống nhận câu hỏi**, **lúc model được gọi**, **lúc model trả kết quả** và **lúc memory thực sự commit**; từ đó chọn chính sách ghi phù hợp khi một trong các bước thất bại.

### Sau bài này, bạn có thể

- Giải thích vòng đời `before`/`after` của `MessageChatMemoryAdvisor` trong những dòng Spring AI sử dụng `ChatMemory` legacy.
- Xác định trạng thái memory theo từng điểm lỗi: đọc history, ghi user, gọi model, nhận response, ghi assistant.
- Phân biệt lỗi chắc chắn chưa xử lý và **kết quả model không xác định** sau timeout.
- Thiết kế chính sách **ghi ngay câu hỏi** hoặc **chỉ commit lượt hoàn chỉnh** có nêu rõ đánh đổi.
- Dùng `requestId`/idempotency, status của lượt và transaction cho dữ liệu nghiệp vụ.
- Xử lý streaming cancellation, tool calling, retry, short-circuit Advisor và tình trạng hai request đồng thời.
- Viết kiểm thử xác minh dữ liệu thực trong repository thay vì chỉ nhìn nội dung model trả lời.
- Nhận biết khác biệt với `VectorStoreChatMemoryAdvisor` và hướng Session Memory theo phiên bản.

## 2. Bốn khái niệm không được đánh đồng

| Sự kiện | Nghĩa chính xác | Chưa chứng minh điều gì? |
| --- | --- | --- |
| **Request được nhận** | API/controller đã nhận yêu cầu của người dùng | Model đã chạy hoặc câu hỏi đã commit vào memory |
| **UserMessage được thêm** | Memory write cho U3 đã thành công theo contract repository | Model đã xử lý U3 hoặc có A3 |
| **Model hoàn tất** | Downstream trả một response hợp lệ theo contract đang dùng | AssistantMessage đã được ghi bền vững |
| **Response được gửi đến client** | UI đã thấy một phần/toàn bộ câu trả lời | Bộ nhớ hoặc transcript đã commit đúng |

Cần tách thêm:

- **`ChatMemory`**: trạng thái ngữ cảnh còn giữ theo chính sách, có thể cắt cửa sổ.
- **`ChatMemoryRepository`**: nơi lưu trạng thái memory; `saveAll` thường thay thế danh sách của conversation.
- **Transcript/turn ledger**: dữ liệu nghiệp vụ do ứng dụng tự thiết kế để ghi lại lượt nhận, tiến trình và kết quả.
- **Vector Store**: các document/embedding dùng cho semantic memory; không tự được cập nhật cùng transaction với ChatMemory.

**Một HTTP 200 không phải bằng chứng đã commit memory; một HTTP 500 cũng không phải bằng chứng model chưa chạy.**

## 3. Vì sao không thể có một transaction cơ sở dữ liệu bao trùm mọi thứ?

Một lượt chat có thể gồm:

```text
Database: read ChatMemory
Database: write UserMessage
External API: invoke LLM (network + provider)
Database: write AssistantMessage
Network: deliver HTTP/SSE response
```

Trong đa số kiến trúc, lời gọi LLM bên ngoài **không tham gia vào transaction ACID** của database ứng dụng. Nếu bạn đặt `@Transactional` bao quanh cả thao tác network:

- Transaction giữ connection/lock trong lúc chờ model.
- Nhà cung cấp model có thể thực hiện công việc dù ứng dụng rollback.
- Khi timeout, không rõ provider đã xử lý xong hay chưa.
- Gửi response tới browser không rollback được sau khi đã phát dữ liệu.
- Tool có side effect (gửi email, tạo booking) có thể đã hoàn tất.

```mermaid
flowchart LR
    A[HTTP request] --> B[DB: lưu trạng thái nhận]
    B --> C[LLM qua network]
    C --> D[DB: lưu kết quả]
    D --> E[Trả response]
    C -. "Timeout / mất kết nối" .-> U[Không rõ model đã xử lý chưa]
    D -. "DB lỗi" .-> V[Model xong nhưng memory chưa commit]
```

Do đó chính sách nên định nghĩa **ranh giới commit** và **cách phục hồi**, chứ không hứa “mọi việc đã nguyên tử” chỉ vì có annotation transaction.

## 4. Hành vi cần biết của MessageChatMemoryAdvisor

Trong mã nguồn `MessageChatMemoryAdvisor` ở các dòng API legacy được Spring AI duy trì, đường gọi thông thường sử dụng hai pha:

**Pha trước model (`before`):**

1. Xác định `conversationId` từ Advisor context.
2. Đọc history qua `chatMemory.get(conversationId)`.
3. Ghép history và request hiện tại vào prompt.
4. Lấy message user/tool-response hiện tại.
5. Gọi `chatMemory.add(conversationId, currentMessage)`.
6. Cho request đi đến Advisor/model tiếp theo.

**Pha sau model (`after`):**

1. Nhận `ChatClientResponse` từ downstream.
2. Trích xuất assistant outputs từ `ChatResponse` khi có.
3. Gọi `chatMemory.add(conversationId, assistantMessages)`.
4. Trả response cho `ChatClient`.

Ở luồng thông thường, **câu hỏi được ghi trước khi model hoàn tất**, còn assistant được ghi sau khi có kết quả. Đó là chi tiết triển khai có ảnh hưởng trực tiếp đến trạng thái memory khi lỗi.

```mermaid
sequenceDiagram
    autonumber
    participant U as User/API
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel
    U->>A: U3, conversationId
    A->>M: get(conversationId)
    M->>R: findByConversationId
    R-->>M: [U1,A1,U2,A2]
    M-->>A: Lịch sử
    A->>M: add(conversationId, U3)
    M->>R: saveAll / write U3
    R-->>M: Write success
    A->>L: Prompt chứa history và U3
    alt Model thành công
        L-->>A: A3
        A->>M: add(conversationId, A3)
        M->>R: write A3
        R-->>M: Write success
        A-->>U: A3
    else Model lỗi trước response
        L--xA: Exception
        Note over M,R: U3 có thể đã được lưu; A3 chưa có
        A--xU: Exception
    end
```

**Phạm vi của khẳng định:** sơ đồ mô tả luồng `MessageChatMemoryAdvisor` legacy với `before`/`after` theo mã nguồn/Javadoc kiểm tra. Không áp đặt nó cho **mọi Memory Advisor**, mọi release, mọi streaming path hoặc mọi cấu hình tool loop. Khi nghiệp vụ phụ thuộc chính xác thời điểm ghi, bắt buộc kiểm thử implementation/JAR thực đang chạy.

### Một điểm dễ nhầm khi đọc tài liệu

Câu “Advisor lưu user và assistant sau một lượt hoàn thành” có thể được dùng để mô tả **loại dữ liệu cuối cùng được lưu**, không phải cam kết rằng **hai message chỉ được ghi cùng nhau sau model**. Phải phân biệt **“lưu những gì”** với **“lưu vào thời điểm nào”**.

## 5. Diễn biến thành công của một lượt

Với memory rỗng và một user message đơn giản:

```text
t0: API nhận U1
t1: MemoryAdvisor.get(id)                 => []
t2: MemoryAdvisor.add(id, U1)             => [U1]
t3: ChatModel xử lý request
t4: ChatModel trả A1
t5: MemoryAdvisor.add(id, A1)             => [U1, A1]
t6: ChatClient trả response cho controller
t7: Controller gửi nội dung cho user
```

Nếu `MessageWindowChatMemory` đang giới hạn số message, `get` sau lượt hoàn thành có thể trả **phần history còn giữ**, không nhất thiết nguyên danh sách từ lúc tạo thread. Trong bài này, để nhìn rõ trạng thái, giả sử cửa sổ đủ lớn và không có eviction.

Không nên dùng thời điểm `t7` làm bằng chứng duy nhất về `t5` nếu ứng dụng còn bước gửi response, caching, retry hoặc một persistence adapter khác.

## 6. Bản đồ lỗi: thời điểm nào đã có U, thời điểm nào đã có A?

Bảng dùng cho đường gọi thông thường của `MessageChatMemoryAdvisor` khi không có các Advisor khác sửa vòng đời. Các kết quả chỉ mô tả **những thay đổi đã có cơ hội xảy ra**, không bảo đảm atomicity bên trong database nếu write thất bại một phần.

| Điểm lỗi | UserMessage mới | AssistantMessage mới | Điều có thể thấy |
| --- | --- | --- | --- |
| Chưa tới Advisor, xác thực thất bại | Chưa ghi | Chưa ghi | Không có lượt mới trong memory |
| `get(id)` thất bại | Chưa ghi | Chưa ghi | Không ghép được history |
| `add(id,U)` thất bại trước model | Không xác định nếu write dở | Chưa ghi | Model có thể chưa được gọi |
| Sau khi `add(id,U)` thành công, model timeout | **Đã có U** | Chưa có A từ pha `after` | History có user chưa được trả lời |
| Model ném exception | **Đã có U** | Chưa có A từ pha `after` | Lỗi truyền ra; câu hỏi vẫn tồn tại |
| Model trả response, `add(id,A)` lỗi | **Đã có U** | Không xác định commit A | Có thể model thành công nhưng caller thấy lỗi |
| Cả hai write thành công, gửi HTTP response lỗi | **Đã có U** | **Đã có A** | DB đầy đủ, client có thể không biết |
| Client retry sau timeout | Có thể có U trùng | Có thể có A trùng nếu retry xử lý | Phải nhận diện lượt bằng request ID |

### Khi “write thất bại” có nghĩa là gì?

Nếu repository ném exception, không được tự kết luận dữ liệu **chắc chắn chưa ghi**. Ví dụ network timeout ở bước commit có thể xảy ra sau khi database đã áp dụng thay đổi. Với repository lưu thay thế danh sách, một retry không kiểm tra version có thể ghi đè message từ request khác.

Cần phân biệt **kết quả đã xác nhận** với **trạng thái cần đối chiếu**.

## 7. Lỗi model không nhất thiết là “model chưa chạy”

Các loại failure nên tách:

| Failure | Có biết provider đã xử lý request không? | Ứng xử đề xuất |
| --- | --- | --- |
| Validation lỗi trước network | Thường biết chưa gửi đến provider | Trả lỗi cho client, policy cho U đã lưu phải rõ |
| Authentication/API key sai | Thường provider từ chối trước inference | Không giả tạo A; kiểm tra lỗi và trạng thái U |
| Rate limit được xác nhận | Provider từ chối request | Retry có kiểm soát theo chính sách |
| Connection không tạo được | Có thể chưa đến provider nhưng cần kiểm chứng tầng network | Phân loại như lỗi transport |
| Read timeout sau khi gửi request | **Không chắc** provider đã hoàn thành hay chưa | Trạng thái `UNKNOWN`, không tự gọi lại vô điều kiện |
| Kết nối đứt sau một phần stream | Provider đã tạo ít nhất một phần output | Định nghĩa policy partial/cancel rõ ràng |
| Process crash lúc nhận response | Có thể đã sinh A nhưng chưa commit | Reconcile/kiểm tra turn ledger |
| Output bị content-filter/finish reason đặc biệt | Có response nhưng không nhất thiết là đáp án hợp lệ | Phân loại outcome, đừng chỉ kiểm tra non-null |

Khi request timeout, **không biết model đã sinh output hay chưa** khác với **biết model không được gọi**. Đây là lý do thực tế không thể khẳng định exactly-once model invocation chỉ bằng database transaction ở client.

## 8. UserMessage lẻ có phải dữ liệu “sai” không?

Không phải lúc nào cũng sai. Một `UserMessage` có thể được lưu trước khi trợ lý trả lời để:

- Ghi nhận ý định hỏi thật của người dùng.
- Hiển thị câu hỏi đã gửi dù model lỗi.
- Cho phép người dùng tiếp tục hoặc yêu cầu làm lại.
- Làm dữ liệu chẩn đoán trạng thái.

Nhưng nếu memory đưa ngay `U3` lẻ vào prompt tiếp theo mà không có status, mô hình có thể hiểu nó như một câu hỏi đang chờ, hoặc lặp lại câu trả lời cho U3 trước khi xử lý U4.

```text
Memory sau lỗi:
  U1, A1, U2, A2, U3

User gửi:
  U4: "Được rồi, trả lời câu tiếp theo."

Prompt:
  U1, A1, U2, A2, U3, U4
```

Đây là thứ tự có thể hợp lệ về mặt cấu trúc nhưng **không giống** lịch sử đã hoàn tất. Ứng dụng phải quyết định muốn:

1. Giữ U3 lẻ như một phần đối thoại.
2. Gắn trạng thái `FAILED/UNKNOWN` trong kho nghiệp vụ.
3. Giữ U3 trong transcript nhưng **không đưa vào view cho model** cho đến khi xử lý.
4. Cho người dùng bấm retry U3 với cùng request ID.
5. Hỏi người dùng có muốn tiếp tục từ U3 hay bỏ qua.

**Đừng tự thêm một `AssistantMessage("Model lỗi")` vào memory rồi coi như model đã trả lời** nếu đó chỉ là thông báo từ hạ tầng. Nếu UI cần hiển thị lỗi, có thể biểu diễn nó ở một sự kiện trạng thái riêng.

## 9. Ba chính sách lưu thường gặp

### Chính sách A — ghi ngay câu hỏi, ghi câu trả lời khi thành công

```text
RECEIVED
  -> save U
  -> invoke model
  -> save A
  -> COMPLETED
```

Đây là mô hình gần với vòng đời `before`/`after` của `MessageChatMemoryAdvisor` legacy.

**Ưu điểm:** không mất dấu câu hỏi đã nhận nếu model lỗi sau khi U được commit; phù hợp ứng dụng muốn hiển thị request đã gửi.

**Nhược điểm:** có thể để lại U không có A, phải có phương án recovery hoặc phân biệt trạng thái.

### Chính sách B — chỉ ghi cặp U/A sau model thành công

```text
RECEIVED (turn ledger)
  -> invoke model
  -> obtain A
  -> atomic commit [U,A] to canonical transcript
  -> COMPLETED
```

**Ưu điểm:** history phục vụ model chỉ có những lượt được coi là hoàn chỉnh theo quy tắc ứng dụng.

**Nhược điểm:** nếu không có turn ledger, request có thể biến mất khi model lỗi; khi model đã xong nhưng DB commit thất bại, cần cơ chế phục hồi.

### Chính sách C — ghi sự kiện theo trạng thái và dựng history view riêng

```text
TurnEvent:
  USER_SUBMITTED
  MODEL_REQUESTED
  MODEL_OUTPUT_READY / MODEL_FAILED / MODEL_RESULT_UNKNOWN
  TURN_COMMITTED
  TURN_CANCELLED

Prompt view:
  Chỉ những message thỏa chính sách (ví dụ completed turns).
```

**Ưu điểm:** thích hợp khi cần audit, recovery, retry, tool loop và stream; trạng thái rõ ràng.

**Nhược điểm:** cần schema, transaction, index, cơ chế lọc view và orchestration riêng. Không phải bật một flag của `MessageWindowChatMemory` là có.

| Yêu cầu | Chính sách cân nhắc |
| --- | --- |
| Chatbot đơn giản, chấp nhận U lẻ | A |
| Chỉ đưa lượt đã hoàn thành vào prompt | B hoặc C |
| Cần audit/resume/phân biệt timeout | C |
| Cần giữ toàn bộ transcript | B/C với transcript source of truth |
| Chỉ muốn giới hạn ngữ cảnh | View/compaction; không nhất thiết xóa event gốc |
| Có tool side effects | C cộng idempotency/outbox cho side effects |

Không có chính sách duy nhất đúng cho tất cả ứng dụng.

## 10. Phân biệt “ghi memory” với “commit lượt”

`ChatMemory.add(conversationId, messages)` có thể được gọi nhiều lần cho một lượt. Còn **commit lượt** là khái niệm do ứng dụng định nghĩa, ví dụ:

> “Một lượt được coi là hoàn tất khi câu hỏi, phản hồi hợp lệ và metadata được lưu nhất quán trong kho nguồn.”

Hai điều khác nhau:

```text
chatMemory.add(id, U)            -> Memory đã thấy U
chatMemory.add(id, A)            -> Memory đã thấy U,A

turnLedger.commit(id, requestId) -> Trạng thái nghiệp vụ xác nhận lượt
```

`ChatMemoryRepository` không tự có các field `status=COMMITTED`, `requestId` hay `modelCallId` theo một hợp đồng chung. Muốn có phải thiết kế tầng nghiệp vụ hoặc dùng Session Memory với dữ liệu sự kiện thích hợp.

### Source of truth phải rõ

Nếu chỉ có `MessageWindowChatMemory` với `maxMessages=10`, message cũ có thể bị evict khỏi repository khi add. Một bộ nhớ có eviction **không nên** được sử dụng làm bản transcript đầy đủ phải giữ cho audit.

Để xử lý failure có thể cần:

- **Turn ledger**: lưu trạng thái từng request.
- **Canonical transcript**: lưu các message đã commit theo thứ tự.
- **Prompt view**: chọn các message thích hợp từ transcript.
- **ChatMemory**: bộ nhớ làm việc nếu còn dùng Advisor legacy.
- **Vector Store**: ký ức ngữ nghĩa độc lập, có cập nhật và xóa riêng.

## 11. Cấu hình chuẩn với MessageChatMemoryAdvisor: biết rõ giới hạn của nó

Ví dụ theo API `ChatMemory` legacy trong Spring AI 1.x/2.x:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý học Spring AI. Trả lời tiếng Việt.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Ở mỗi lần gọi:

```java
String result = chatClient.prompt()
        .user("Cấu hình ChatMemoryRepository như thế nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
```

**Lưu ý:**

- `authorizedConversationId` phải đã được server xác thực/phân quyền, không chỉ là chuỗi user tự khai.
- Không tự gọi `chatMemory.add(...)` trước hoặc sau cùng lượt này, nếu Advisor đã quản lý vòng đời tương ứng.
- Không tự suy rằng U/A được ghi cùng một transaction.
- `maxMessages(20)` giới hạn message, không bảo đảm đủ chỗ cho cặp U/A nếu window nhỏ và tool messages nhiều.
- Khi chuyển sang Spring AI 2.1+, kiểm tra API memory deprecated và hướng Session Memory; ví dụ trên minh họa legacy.

## 12. Kiểm tra trạng thái memory sau khi model thất bại

Một bài lab nên dùng **ChatModel giả lập ném exception** và repository in-memory, không cần API key production.

Kịch bản thử:

```text
Given:
  conversationId = "failure-test-A"
  memory = []
  ChatClient có MessageChatMemoryAdvisor(memory)
  ChatModel stub sẽ ném exception khi call()

When:
  client.prompt().user("U1").advisors(id).call()

Then:
  client call ném exception.
  memory.get("failure-test-A") được kiểm tra.

Expected theo implementation before/after đang khảo sát:
  Có UserMessage("U1") nếu before.add thành công.
  Không có AssistantMessage do after không nhận response.
```

Kịch bản là **hợp đồng kiểm thử một implementation/phiên bản**, không phải khẳng định cho mọi Spring AI release. Nếu test không khớp, hãy kiểm tra class/JAR, thứ tự Advisor, có cache/guard và kiểu lỗi trước khi “sửa” memory.

### Kiểm thử hai lần gọi

```text
Lần 1: U1 -> model failure
Memory có thể là [U1]

Lần 2: U1 (retry) -> model success -> A1
Memory có thể là [U1, U1, A1]
```

Ứng dụng cần quyết định có chấp nhận lặp như vậy không. `MessageChatMemoryAdvisor` legacy không cung cấp **idempotency key theo request nghiệp vụ** trong hợp đồng `ChatMemory` cơ bản.

## 13. Khi lỗi xảy ra lúc ghi UserMessage, model có chạy không?

Trong flow `before`, thao tác `chatMemory.add(conversationId, U)` diễn ra **trước** `chain.nextCall(...)`. Nếu `add` ném exception, request thường không tiến tới model qua chain đó.

Nhưng một exception từ repository **không luôn cho biết write đã commit hay chưa**. Ví dụ:

```text
DB đã ghi U vào server
  -> network mất trước khi ACK về ứng dụng
  -> repository adapter báo timeout
  -> Memory Advisor không gọi model
```

Lúc này repository có thể chứa U dù model chưa được gọi. Cách xử lý:

1. Ghi `requestId`/turn state trước hoặc cùng đường lưu có kiểm soát nếu nghiệp vụ cần.
2. Truy vấn đối chiếu sau lỗi thay vì khẳng định “write thất bại nghĩa là không có dữ liệu”.
3. Tránh retry `saveAll` mù khi có request khác cùng conversation ID.
4. Có cơ chế optimistic concurrency hoặc queue nếu nhiều request đồng thời.

**Không nên tự chạy model bằng một đường khác sau khi `before` lỗi** chỉ để “cứu kết quả”; làm vậy bỏ qua logic memory/security của chain.

## 14. Khi model thành công nhưng ghi AssistantMessage thất bại

Đây là một failure window thường bị bỏ qua:

```text
t0: U3 đã được lưu.
t1: Model sinh A3 hợp lệ.
t2: Advisor after gọi ChatMemory.add(A3).
t3: Repository báo lỗi ghi.
t4: Caller có thể nhận exception.
```

Có ít nhất ba kết quả thực tế:

1. **A3 chưa được ghi**: history chứa U3 lẻ.
2. **A3 đã được ghi nhưng ACK thất lạc**: history có U3/A3, caller vẫn thấy lỗi.
3. **Trạng thái ghi chồng**: request khác cập nhật cùng conversation và các message bị ghi đè/xáo trộn.

Nếu muốn retry, không nên gọi lại model ngay. Trước hết kiểm tra **turn status/response đã được lưu chưa**. Nếu đã có A3 hợp lệ từ lần đầu, chỉ cần sửa bước persistence/reconciliation phù hợp, không tạo một A3 mới tốn thêm token.

### Dữ liệu quan trọng cần giữ

- `requestId`/turn ID.
- `conversationId` đã phân quyền.
- Dữ liệu U và A hợp lệ (ở nơi đã được phép lưu).
- Thời điểm model bắt đầu/kết thúc.
- Trạng thái commit.
- Lý do lỗi có phân loại, không ghi secret.
- Provider request ID/usage nếu có và được phép giữ.

Một cache response tạm trong RAM có thể giúp retry ngắn nhưng không bảo đảm tồn tại sau crash. Với yêu cầu nghiêm ngặt, cần một kho kết quả bền vững hoặc event/outbox.

## 15. Khi response đã đến UI nhưng chưa có trong memory

Đường streaming làm tình huống này rõ nhất, nhưng HTTP đồng bộ cũng có thể gặp khi ứng dụng tự viết code gửi response trước persistence.

```text
Browser: đã thấy "Bạn dùng JdbcChatMemoryRepository..."
Database: chỉ có câu hỏi.
Browser gửi câu tiếp: "Giải thích ví dụ đó".
Model: không có A trước trong memory.
```

Để tránh hiểu nhầm giữa **trả lời** và **đã lưu**, có thể dùng status riêng:

```text
MODEL_COMPLETED  -> model đã có câu trả lời
PERSISTING       -> đang ghi canonical transcript/memory
COMMITTED        -> dữ liệu đã commit theo policy
DELIVERED        -> client đã được phát dữ liệu (không đồng nghĩa đã đọc)
```

Đây là các trạng thái **do ứng dụng tự thiết kế**, không phải enum chuẩn Spring AI.

Nếu UX phải bảo đảm memory đã lưu trước khi hiển thị kết quả cuối, cần điều phối commit trước khi phát tín hiệu `DONE` hoặc dùng non-streaming response sau commit. Không thể biến SSE đã gửi nhiều chunk thành một HTTP response đồng bộ chưa trả dữ liệu.

## 16. Một turn state machine rõ ràng

Thay vì dùng riêng số message trong ChatMemory để suy trạng thái, hãy thiết kế **turn ledger**:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> MODEL_RUNNING: Lời gọi bắt đầu
    MODEL_RUNNING --> MODEL_READY: Nhận response hợp lệ
    MODEL_RUNNING --> FAILED: Lỗi xác định, không có response
    MODEL_RUNNING --> UNKNOWN: Timeout/mất ACK, kết quả không chắc
    MODEL_RUNNING --> CANCELLED: Hủy theo chính sách
    MODEL_READY --> COMMITTED: Lưu U+A thành công
    MODEL_READY --> PERSIST_PENDING: Repository lỗi/mất ACK
    PERSIST_PENDING --> COMMITTED: Reconcile thành công
    PERSIST_PENDING --> UNKNOWN: Không xác định commit
    UNKNOWN --> COMMITTED: Có bằng chứng kết quả đã lưu
    FAILED --> [*]
    CANCELLED --> [*]
    COMMITTED --> [*]
```

### Vì sao cần trạng thái UNKNOWN?

Một request gửi đi rồi mất kết nối không cho biết provider đã tạo output hay chưa. Nếu đánh dấu `FAILED` và retry tự động, hệ thống có thể tạo thêm lời gọi model hoặc side effect không mong muốn. `UNKNOWN` buộc quy trình recovery kiểm tra bằng chứng đã biết trước khi quyết định có gọi lại.

### Trạng thái phải có quy tắc chuyển tiếp

| State | Được làm gì? | Không được giả định |
| --- | --- | --- |
| `RECEIVED` | Xác thực, kiểm tra request, chuẩn bị history | Model đã được gọi |
| `MODEL_RUNNING` | Theo dõi timeout, chờ kết quả | Sẽ luôn có response |
| `MODEL_READY` | Commit U/A hoặc ghi outbox | U/A đã bền vững |
| `PERSIST_PENDING` | Retry persistence với idempotency | Cần gọi lại model |
| `FAILED` | Cho người dùng biết lỗi xác định, chọn retry policy | Có AssistantMessage |
| `UNKNOWN` | Đối chiếu, timeout policy, quyết định thủ công/tự động có giới hạn | Provider chắc chắn chưa xử lý |
| `COMMITTED` | Lấy response đã lưu, tiếp tục hội thoại | Client chắc chắn đã nhận |
| `CANCELLED` | Ghi trạng thái cancel, xử lý partial | Mọi upstream công việc đã hoàn toàn dừng |

## 17. Thiết kế schema turn ledger tối thiểu

Ví dụ các trường do ứng dụng quản lý:

```text
conversation_turn
  tenant_id
  conversation_id
  turn_id
  client_request_id
  input_hash
  status
  user_text_ref / encrypted_user_payload
  assistant_text_ref / encrypted_assistant_payload
  model_profile
  model_request_id
  error_category
  created_at
  updated_at
  committed_at
  version
```

**Điều kiện dữ liệu nên có:**

- Unique key phù hợp, ví dụ `(tenant_id, conversation_id, client_request_id)`.
- User/tenant lấy từ context đã xác thực, không tin body của client.
- `input_hash` giúp phát hiện cùng request ID nhưng payload khác.
- `version` hỗ trợ optimistic concurrency/state transition.
- Chỉ các turn hợp lệ theo policy mới vào **committed transcript view**.
- Retention và mã hóa phù hợp với mức nhạy cảm của dữ liệu.
- Tách trạng thái `MODEL_READY` với `COMMITTED`.

### Cẩn trọng với unique key

Nếu client dùng lại cùng `requestId` cho một nội dung khác, không trả câu trả lời cũ một cách im lặng. Cần so sánh hash/thông tin request và trả conflict phù hợp. Chỉ `conversationId` thôi không phân biệt hai lượt khác nhau.

## 18. Ví dụ Java: gọi model trước, commit cặp U/A sau bằng TurnStore riêng

Để minh họa chính sách **chỉ đưa các lượt đã commit vào history**, ta dùng `ChatModel` trực tiếp, không gắn thêm `MessageChatMemoryAdvisor` cho đường gọi này. Các interface bên dưới thuộc **tầng ứng dụng tự xây**, không phải Spring AI core.

### 18.1. Hợp đồng lưu lượt

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

interface TurnStore {

    // Phải atomic + unique theo conversation/requestId.
    TurnReservation reserve(String conversationId, String requestId,
                            String inputHash);

    // Chỉ trả lịch sử đã commit và được user hiện tại phép đọc.
    List<Message> committedHistory(String conversationId);

    // Trong MỘT DB transaction nghiệp vụ:
    // thêm U/A vào canonical transcript + đánh dấu COMMITTED.
    void commitTurn(String conversationId, String requestId,
                    UserMessage user, AssistantMessage assistant);

    // Lưu lỗi/UNKNOWN bằng status update có kiểm tra version.
    void markUnknown(String conversationId, String requestId,
                     String errorCategory);
}

record TurnReservation(boolean newlyReserved,
                       boolean alreadyCommitted,
                       String committedAnswer) {}
```

**Lưu ý:** đây là interface minh họa, phải có implementation database thật mới có tính bền vững. Không dùng method stub rỗng rồi coi là đã có idempotency. `reserve(...)` phải kiểm tra quyền ở bên ngoài hoặc trong transaction, kiểm tra unique key, lock/version và phân loại request đang xử lý so với đã commit.

### 18.2. Service điều phối theo lượt

```java
import java.util.ArrayList;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

final class AtomicTurnChatService {

    private final ChatModel chatModel;
    private final TurnStore turnStore;
    private final ConversationAccessGuard accessGuard;

    AtomicTurnChatService(ChatModel chatModel,
                          TurnStore turnStore,
                          ConversationAccessGuard accessGuard) {
        this.chatModel = chatModel;
        this.turnStore = turnStore;
        this.accessGuard = accessGuard;
    }

    String reply(String authenticatedUserId,
                 String conversationId,
                 String requestId,
                 String question,
                 String inputHash) {

        // Không được đọc history trước khi xác minh quyền.
        accessGuard.verifyCanWrite(
                authenticatedUserId, conversationId);

        TurnReservation reservation =
                turnStore.reserve(conversationId, requestId, inputHash);

        if (reservation.alreadyCommitted()) {
            return reservation.committedAnswer();
        }
        if (!reservation.newlyReserved()) {
            // Một request cùng ID đang xử lý/UNKNOWN.
            throw new IllegalStateException(
                    "Request is in progress or needs reconciliation");
        }

        var messages = new ArrayList<Message>();
        messages.add(new SystemMessage(
                "Bạn là trợ lý học Spring AI. Trả lời bằng tiếng Việt."));
        messages.addAll(turnStore.committedHistory(conversationId));
        UserMessage user = new UserMessage(question);
        messages.add(user);

        ChatResponse response;
        try {
            response = chatModel.call(new Prompt(messages));
        }
        catch (RuntimeException modelError) {
            // Sau timeout có thể KHÔNG biết provider đã xử lý hay chưa.
            // Không tự retry model ở đây.
            try {
                turnStore.markUnknown(conversationId, requestId,
                        modelError.getClass().getSimpleName());
            }
            catch (RuntimeException stateError) {
                modelError.addSuppressed(stateError);
            }
            throw modelError;
        }

        if (response == null || response.getResult() == null) {
            turnStore.markUnknown(conversationId, requestId,
                    "EMPTY_MODEL_RESULT");
            throw new IllegalStateException("Missing model result");
        }

        AssistantMessage assistant = response.getResult().getOutput();

        if (assistant == null || assistant.getText() == null) {
            turnStore.markUnknown(conversationId, requestId,
                    "NON_TEXT_RESPONSE");
            throw new IllegalStateException(
                    "Expected text-only assistant response");
        }

        // Nếu commit thất bại, KHÔNG gọi lại model tự động.
        // Reconcile bằng requestId/turn status trước lần thử tiếp.
        turnStore.commitTurn(conversationId, requestId, user, assistant);

        return assistant.getText();
    }
}

interface ConversationAccessGuard {
    void verifyCanWrite(String authenticatedUserId, String conversationId);
}
```

Đoạn này minh họa **lối điều phối độc lập với Memory Advisor legacy**, dành cho chat text-only không có tool calls. Nó chưa phải solution hoàn chỉnh cho multi-replica hoặc stream. Trong production, `TurnStore` phải bảo đảm thứ tự theo conversation, transaction commit và mapping request ID; class `ConversationAccessGuard` phải có implementation phân quyền thật. `inputHash` phải được tính trên canonical payload có xác thực, không nhận tùy ý từ client.

**Không kết hợp thêm `MessageChatMemoryAdvisor` trong cùng lời gọi** nếu nó cũng tự nạp/ghi U/A; làm thế sẽ có hai owner của history và làm hỏng chính sách “commit cặp cùng lúc”.

### Vì sao không dùng @Transactional quanh chatModel.call?

`commitTurn` mới là transaction DB cần atomic: append U/A + đổi `status=COMMITTED`. Việc gọi model qua network nên nằm **ngoài** transaction database dài. `reserve` và `commitTurn` mỗi thao tác có transaction ngắn, còn thời gian giữa chúng được quản lý bằng trạng thái lượt.

## 19. Giới hạn của ví dụ commit-sau-model

Ngay cả khi `commitTurn` atomic, nhiều vấn đề vẫn còn:

1. **Model đã trả response nhưng JVM crash trước commit:** A có thể mất nếu không được lưu ở nơi khác.
2. **DB commit thành công nhưng ACK về service mất:** caller có thể ném exception dù dữ liệu đã commit.
3. **Hai turn cùng ID chạy song song:** cả hai có thể dựng prompt từ cùng history snapshot.
4. **Model trả tool calls:** `getText()` có thể rỗng trong một tool round; ví dụ text-only phải từ chối/đi theo tool execution flow.
5. **Client retry cùng ID:** `reserve` phải phân biệt committed, in-progress, unknown và payload mismatch.
6. **Dữ liệu response nhạy cảm:** cần retention, encryption, ACL, không log toàn văn.
7. **Có thể không nhận được provider usage:** chi phí/counter không được mặc định bằng 0.
8. **Window compaction:** nếu history source là canonical transcript, phải chọn một view hữu hạn trước khi dựng Prompt.

Vì vậy “chỉ ghi sau model” giải quyết **một quyết định về thời điểm**, chứ không tự giải quyết toàn bộ consistency của hệ phân tán.

## 20. Bảo toàn response khi commit thất bại: outbox hoặc trạng thái pending

Một kiến trúc mạnh hơn có thể thêm bước lưu `MODEL_READY` vào kho bền vững trước khi đưa dữ liệu sang projection:

```text
ChatModel trả A
  -> DB transaction: lưu A vào turn result + status MODEL_READY
  -> DB transaction: append U/A vào canonical transcript, COMMITTED
  -> outbox event "TURN_COMMITTED"
  -> worker cập nhật ChatMemory view / Vector Store
```

Nếu database của turn ledger và canonical transcript là **cùng hệ quản trị** với transaction phù hợp, một transaction có thể bao trùm cả việc append message và đánh dấu committed. Nếu ChatMemoryRepository hoặc Vector Store ở hệ lưu trữ **khác**, không thể mặc định một transaction SQL bao trùm tất cả.

### Transactional outbox

Khi cần cập nhật Vector Store sau commit, đặt một **outbox event** trong cùng transaction DB với dữ liệu nguồn:

```text
Transaction:
  INSERT committed U/A
  UPDATE turn status
  INSERT outbox event
COMMIT

Worker:
  READ outbox
  UPSERT semantic memory (idempotent)
  MARK event processed
```

Nếu worker crash sau khi upsert nhưng trước khi xác nhận outbox, sự kiện có thể được xử lý lại. Do đó cần **document ID ổn định/idempotent upsert**, không hy vọng queue luôn exactly once.

### Không tạo semantic memory từ request thất bại một cách vô điều kiện

Nếu model chưa trả lời, vẫn có thể có dữ kiện do người dùng xác nhận trong U. Nhưng việc embedding/lưu chúng dài hạn phải theo **chính sách nội dung và quyền riêng tư**, không chỉ theo sự kiện U đã được ghi. Một prompt lỗi chứa secret không nên bị tự động lưu vĩnh viễn vào Vector Store.

## 21. Idempotency: khác conversationId và khác retry count

Cần ba khóa mang ý nghĩa khác nhau:

| Khóa | Phạm vi | Dùng làm gì? |
| --- | --- | --- |
| `conversationId` | Toàn thread | Chọn lịch sử và chính sách |
| `requestId`/idempotency key | Một ý định gửi cụ thể | Nhận diện retry của **cùng lượt** |
| `attemptId` | Một lần thử thực thi | Chẩn đoán model/provider/db attempt |

Ví dụ:

```text
conversationId = "thread-A"
requestId      = "request-U3"
attemptId      = "try-1"

Client timeout -> retry
conversationId = "thread-A"
requestId      = "request-U3"   <-- giữ nguyên
attemptId      = "try-2"       <-- có thể khác
```

Nếu lần đầu đã commit A3, retry cùng `requestId` phải trả kết quả đã lưu theo quyền hiện tại, **không gọi model thêm lần nữa**. Nếu lần đầu đang `UNKNOWN`, không nên tự gọi lại ngay mà không có chính sách xác minh/cho phép.

**Chỉ gửi lại giống văn bản không đủ để xác định là cùng lượt.** Người dùng có thể cố ý đặt cùng một câu hai lần. Bởi vậy hash nội dung chỉ là dữ kiện hỗ trợ; request ID là khóa nghiệp vụ mà client/server thống nhất.

## 22. Chính sách retry theo từng điểm lỗi

| Tình huống | Retry điều gì? | Cần tránh |
| --- | --- | --- |
| Model chưa được gọi vì validation | Sửa input/cấu hình | Retry vô hạn cùng dữ liệu sai |
| Provider 429 có chỉ dẫn chờ | Retry call theo quota/backoff | Retry đồng loạt tạo tải lớn |
| Model timeout, outcome không rõ | Reconcile trước; có thể thử lại theo lựa chọn nghiệp vụ | Tuyên bố chắc chắn chưa xử lý |
| Model có A nhưng DB ghi lỗi | **Retry persistence** với idempotency | Gọi model lại chỉ để lấy A mới |
| DB trả timeout sau commit | Query theo request ID/status | Insert U/A lần nữa |
| HTTP response gửi lỗi sau commit | Trả lại kết quả đã commit khi retry | Tạo turn mới vì UI chưa nhận |
| Vector upsert lỗi | Retry outbox/idempotent projection | Commit lại canonical transcript |
| Tool gây side effect rồi request timeout | Kiểm tra tool idempotency/trạng thái | Gọi tool lại mù quáng |

Một HTTP retry policy không tự bảo đảm exactly once của side effect. Với thao tác như đặt vé hoặc gửi email, cần idempotency ở **chính dịch vụ công cụ** nếu có thể, không chỉ ở memory.

## 23. Xử lý đồng thời hai lượt cùng conversationId

Giả sử A và B cùng conversation:

```text
A: read H
B: read H
A: save U_A
B: save U_B
A: model -> A_A
B: model -> A_B
B: save A_B
A: save A_A
```

Memory có thể thành:

```text
[H, U_A, U_B, A_B, A_A]
```

Thứ tự này không phản ánh các cặp U/A theo một mạch tuần tự; với repository dùng read–modify–write, một trong hai lượt có thể còn bị mất.

**Scheduler hoặc thứ tự Advisor không tạo lock toàn hội thoại.** Để có consistency:

- Serialize lượt theo conversation ID bằng queue/actor/lock phù hợp phạm vi triển khai.
- Dùng version/optimistic concurrency cho mỗi commit và retry ở mức commit khi an toàn.
- Gắn `turn sequence` được cấp phát bởi server, không chỉ dựa vào timestamp.
- Không cho lượt B đọc `MODEL_RUNNING` của A như thể đó là history đã hoàn tất nếu policy yêu cầu completed turns.
- Xác định thứ tự hiển thị cho UI và thứ tự commit, nhất là khi có streaming.

Trong nhiều replica, `synchronized` trong một JVM không phải khóa toàn cluster. Nếu một conversation cần strict ordering, cần cơ chế điều phối chung.

## 24. Streaming: hiển thị token không phải commit AssistantMessage

Với `ChatClient.stream().content()`, model phát nhiều mẩu văn bản:

```text
U3 đã nhận.
Model phát:
  chunk 1: "Bạn"
  chunk 2: " có thể"
  chunk 3: " dùng JDBC..."
Client nhận chunk 1, 2.
Mạng bị ngắt trước chunk 3.
```

Các câu hỏi cần đặt:

1. Advisor có lưu user trước khi mở stream không?
2. Phần assistant được tổng hợp/lưu khi publisher **complete** hay sau một callback khác?
3. Nếu subscriber **cancel**, callback lưu cuối có được thực thi không?
4. Nếu model ném `onError`, memory giữ trạng thái nào?
5. Nếu stream đã phát chunk nhưng bước lưu cuối lỗi, UI thể hiện như thế nào?
6. Nếu provider kết thúc vì content filter/tool call, đó có phải response “hoàn chỉnh” theo nghiệp vụ không?

Mã nguồn `MessageChatMemoryAdvisor` dùng cơ chế tổng hợp response stream cho nhánh `after` ở những dòng hiện hành; nhưng thời điểm ghi thực tế dưới **cancel/error/empty stream** phải được thử ở đúng phiên bản. Không giả định `doFinally` luôn đủ điều kiện để gọi `chatMemory.add` với một AssistantMessage hợp lệ.

### Chính sách mẫu cho streaming

```text
Stream started       -> Turn status STREAMING
Chunk sent           -> UI hiển thị; không ghi DB cho mỗi chunk
Stream complete      -> Validate final response
Response valid       -> Commit U/A hoặc mark MODEL_READY
Commit success       -> Phát event DONE/COMMITTED
Stream cancel/error  -> Mark CANCELLED/UNKNOWN theo contract
```

Đây là giao thức do ứng dụng tự thiết kế. Nếu chọn lưu partial response, phải đánh dấu rõ ở transcript/audit store, **không ngụy trang partial như câu trả lời AssistantMessage cuối cùng**.

## 25. Vì sao không ghi assistant mỗi chunk?

Phản mẫu:

```java
return modelText.doOnNext(chunk ->
        chatMemory.add(conversationId,
                new AssistantMessage(chunk)));
```

Nó có thể tạo:

- Hàng trăm lệnh ghi database đồng bộ trên reactive signal thread.
- Nhiều `AssistantMessage` rời cho một lượt.
- Cửa sổ `MessageWindowChatMemory` bị evict liên tục.
- Lỗi giữa stream để lại dữ liệu partial khó phục hồi.
- Retry/cancel làm lặp thông điệp.
- Chi phí I/O và contention không cần thiết.

Thực hành phù hợp hơn là gom các chunk theo **một lượt** trong bộ nhớ tạm có giới hạn, rồi ghi tại mốc hoàn tất đã định nghĩa. Với tool calls, media hoặc assistant messages có nhiều generation, không chỉ nối `Flux<String>` rồi tuyên bố đã tái tạo toàn bộ response.

## 26. Chặn I/O đồng bộ trong đường reactive

Khi tự điều phối đọc/ghi `ChatMemoryRepository` trong WebFlux, việc gọi API đồng bộ trên event-loop có thể gây nghẽn.

Mẫu offload:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<List<Message>> loadHistory(String conversationId) {
    return Mono.fromCallable(() -> chatMemory.get(conversationId))
            .subscribeOn(Schedulers.boundedElastic());
}

Mono<Void> persistTurn(String conversationId,
                       List<Message> completedTurn) {
    return Mono.fromRunnable(() ->
                    chatMemory.add(conversationId, completedTurn))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
```

Đây là mã minh họa một service **tự điều phối**, không phải hướng dẫn tự thêm `chatMemory.add` quanh một `MessageChatMemoryAdvisor` đang tự quản lý lượt. Nếu dùng Advisor tích hợp đã có scheduler, cần xác minh đường call/stream và scheduler thực trước khi bọc thêm.

**Không dùng `Mono.just(chatMemory.get(id))` để “chuyển sang reactive”**: lời gọi `get` đã chạy ngay trước khi tạo Mono. Và đừng tự `subscribe()` cho write rồi báo client đã commit; cần nối publisher vào vòng đời có kiểm soát hoặc dùng outbox/job bền vững.

## 27. Tool calling: một câu hỏi có thể có nhiều vòng model

Với tool calling:

```text
User U3
  -> Model: Assistant tool call
  -> Tool: result
  -> Model: Assistant final answer A3
```

Nếu tool lỗi sau khi đã ghi vào hệ ngoài, Memory Advisor có thể không có A3 cuối. Nhưng một side effect (ví dụ tạo booking) **có thể đã xảy ra**. Chính sách chỉ lưu cặp U/A không đủ mô tả toàn bộ nghiệp vụ.

Tài liệu Spring AI 2.1 mô tả thứ tự mặc định của `MessageChatMemoryAdvisor` ở bên ngoài `ToolCallingAdvisor`; mặc định nó đọc history một lần và lưu **user cùng phản hồi assistant cuối**, không tự lưu các message tool trung gian. Nếu cấu hình Advisor bên trong loop để bắt tool messages, backend repository phải hỗ trợ type tương ứng và cần kiểm thử riêng.

### Khi tool thành công nhưng model cuối thất bại

```text
U3: "Tạo lịch nhắc học"
Tool: Đã tạo lịch trong calendar
Model final call: TIMEOUT
Memory: có thể chỉ có U3
Business side effect: LỊCH ĐÃ ĐƯỢC TẠO
```

Không retry toàn bộ tool loop mù. Cần idempotency của tool, sự kiện riêng trong turn ledger và quy trình reconciliation. Một thông báo lỗi từ ChatClient không đủ để kết luận lịch chưa được tạo.

## 28. Advisor short-circuit và tác động lên memory

Một guard, quota hoặc cache Advisor có thể trả sớm mà không gọi model.

```text
AuthorizationGuard -> MessageChatMemoryAdvisor -> ChatModel
```

Nếu Guard chặn trước khi gọi `nextCall`:

- Memory Advisor phía sau không chạy.
- Không có `before.add(U)` của Memory Advisor phía sau.
- Model không được gọi qua nhánh ấy.

Ngược lại:

```text
MessageChatMemoryAdvisor -> CacheAdvisor -> ChatModel
```

Nếu CacheAdvisor trả response sớm, Memory Advisor đã có thể ghi U ở `before`, rồi `after` có thể ghi assistant từ cache nếu response hợp lệ. **Không thể suy ra memory chỉ được ghi khi model chạy.**

| Chain | Kết quả | Cần kiểm tra |
| --- | --- | --- |
| Guard → Memory → Model | Guard từ chối | Không đọc/ghi memory |
| Memory → Guard → Model | Guard ném exception | U có thể đã ghi |
| Cache → Memory → Model | Cache hit | Memory phía sau không thấy lượt |
| Memory → Cache → Model | Cache hit | Memory phía trước có thể lưu U/A từ cache |
| Memory → Model | Model lỗi | Có thể U lẻ |
| Memory → Model | Model thành công, after write lỗi | A có thể chưa commit |

**Vị trí của Advisor là một phần của chính sách consistency và privacy.** Kiểm tra quyền ở service/API trước khi Memory Advisor đụng vào repository, không chỉ đặt một guard trễ gần model.

## 29. VectorStoreChatMemoryAdvisor có semantics lưu khác

`VectorStoreChatMemoryAdvisor` lấy ký ức bằng similarity search và ghi document vào `VectorStore`, không dùng `ChatMemoryRepository` như `MessageChatMemoryAdvisor`.

Tài liệu Spring AI 2.1 mô tả đại ý:

1. Tìm những ký ức cùng conversation ID liên quan đến câu hỏi.
2. Ghép ký ức vào system prompt.
3. Ghi **UserMessage** vào Vector Store.
4. Khi downstream trả response, ghi **AssistantMessage**.

Vậy khi model lỗi, vẫn có khả năng **document user đã được embedding/lưu**, còn document assistant chưa có. Nhưng lỗi có thể đến từ embedding service, vector write, metadata filter hoặc index, không chỉ ChatModel.

### Hậu quả đặc biệt của Vector Store

- Không có bảo đảm atomic giữa hai `Document`.
- ANN index có thể cập nhật trễ, nên query ngay sau write chưa thấy record.
- Metadata `conversationId` cần được lọc ở backend, nhưng đó **không phải authorization**.
- Retry cùng câu có thể tạo document trùng nếu không dùng ID/idempotent upsert phù hợp.
- Xóa `ChatMemory.clear(id)` không tự xóa vector đã ghi.
- Nội dung user lỗi vẫn có thể thành dữ liệu truy hồi lâu dài; cần retention/privacy policy rõ.

Nếu chính sách là “chỉ ghi ký ức dài hạn sau lượt hoàn chỉnh”, không được mặc định bật VectorStore Chat Memory là đủ; phải xây pipeline quyết định nội dung/điểm commit hoặc kiểm tra implementation cụ thể.

## 30. Quyền riêng tư khi lưu câu hỏi trước model

Có những nội dung không nên được giữ lâu, ngay cả khi model lỗi:

```text
U3: "Mật khẩu tạm thời của tôi là ..."
Model call: thất bại
Memory: có thể còn U3.
```

Rủi ro:

1. Dữ liệu nhạy cảm được ghi trước khi hệ thống kiểm tra policy lưu trữ.
2. Model không xử lý nhưng DB vẫn giữ thông tin.
3. Log lỗi chứa toàn bộ nội dung U3.
4. Một semantic memory writer lấy U3 và tạo embedding kéo dài retention.
5. Tài khoản khác đoán được conversation ID và đọc lịch sử nếu thiếu phân quyền.

### Biện pháp

- Phân quyền **trước** khi Memory Advisor đọc/ghi.
- Quy định trước những loại message được phép lưu; mask/redact khi phù hợp.
- Giới hạn retention cho câu hỏi thất bại và dữ liệu pending.
- Đảm bảo request status/ledger không chứa secret trong error message.
- Có quy trình xóa trên ChatMemory, canonical transcript, Vector Store, summary, cache, logs và bản sao thuộc phạm vi.
- Dùng mã hóa/ACL/backup policy theo mức nhạy cảm thực tế.

**Ghi sớm tăng khả năng audit nhưng cũng tăng trách nhiệm bảo vệ dữ liệu**, kể cả khi model chưa hề trả lời.

## 31. Quan sát đúng các mốc thời gian

Nên có metric theo từng pha, nhưng không log full prompt:

```text
request.id                  = ...
conversation.id.masked      = ...
turn.status                 = MODEL_RUNNING / COMMITTED / UNKNOWN
memory.read.started         = ...
memory.read.finished        = ...
user.write.confirmed        = true/false/unknown
model.invocation.started    = ...
model.invocation.finished   = ...
model.finish.reason         = ... (nếu provider có)
assistant.write.confirmed   = true/false/unknown
response.delivered          = true/false/unknown
model.input.tokens          = ... (nếu provider có)
model.output.tokens         = ... (nếu provider có)
```

Những field trên là **schema quan sát do ứng dụng tự thiết kế**, không phải tên property chính thức của Spring AI.

### Điều nên kiểm tra khi có sự cố

- Stack trace và loại exception, nhưng không log bí mật.
- Mốc trước/sau mỗi repository call.
- `requestId` và tên kho/lần write.
- Provider request ID nếu có.
- Conversation version/turn sequence.
- Có retry tự động ở HTTP client, model SDK hay Advisor khác không?
- Có guard/cache chạy trước hay sau Memory Advisor không?
- Có tool side effects xảy ra trước lỗi không?
- Stream đã phát chunk nào và có cancel signal không?

Không dùng số lần gửi HTTP để đo chính xác số model invocation nếu có retries hoặc tool loop.

## 32. Ma trận kiểm thử failure windows

| Case | Điểm gây lỗi | Điều cần xác minh |
| --- | --- | --- |
| F1 | Controller từ chối trước ChatClient | Không đọc/ghi memory |
| F2 | `ChatMemory.get` ném exception | Không gọi model, không lưu U sai |
| F3 | `ChatMemory.add(U)` ném exception | Kiểm tra DB thực, model downstream chưa gọi |
| F4 | ChatModel ném exception | Với Advisor legacy, U có thể còn; không có A từ after |
| F5 | ChatModel trả response bình thường | U/A hợp lệ, đúng thứ tự |
| F6 | `ChatMemory.add(A)` ném exception | Không gọi lại model tự động |
| F7 | DB ghi thành công nhưng ACK timeout | Reconcile theo ID, không ghi trùng |
| F8 | Client retry cùng request ID | Không tạo thêm turn nếu đã commit |
| F9 | Client retry ID cũ nhưng đổi payload | Từ chối conflict |
| F10 | Hai request cùng conversation ID | Không lost update theo SLA |
| F11 | Stream phát vài chunk rồi lỗi | Không đánh dấu A hoàn chỉnh |
| F12 | Stream bị subscriber cancel | Policy partial/cancel được áp dụng |
| F13 | Cache hit trước Memory Advisor | Không có write qua Advisor phía sau |
| F14 | Cache hit sau Memory Advisor | Kiểm tra U/A được lưu theo implementation |
| F15 | Guard chặn sau Memory Advisor | Có thể đã ghi U; phải test và sửa order |
| F16 | Tool tạo side effect rồi final model lỗi | Không lặp tool khi retry mù |
| F17 | Vector Store add user xong, assistant lỗi | Không coi hai document atomic |
| F18 | Model trả content-filter/empty output | Outcome không bị coi là assistant hợp lệ |
| F19 | Process crash sau model, trước commit | Có đường recovery hoặc chấp nhận mất kết quả |
| F20 | Thay Spring AI version | Regression tests đối chiếu thời điểm ghi |

Mỗi case cần quan sát **repository content, số lần model/tool gọi, error/response state, request status và quyền truy cập**, không chỉ assert “đã ném exception”.

## 33. Cách dựng test với model giả và memory thật

Một integration test phù hợp dùng:

- `InMemoryChatMemoryRepository` để tránh ảnh hưởng database production.
- `MessageWindowChatMemory` với window đủ lớn.
- `MessageChatMemoryAdvisor` đúng phiên bản.
- `ChatModel` test/double hoặc Mockito để lần lượt trả A và ném exception.
- `conversationId` tách riêng theo test.
- Spy/wrapper cho `ChatMemory` hoặc repository để ghi thứ tự `get/add`.

Ví dụ test-case theo ngôn ngữ gần mã:

```text
Arrange:
  repo = InMemoryChatMemoryRepository
  memory = MessageWindowChatMemory(maxMessages=20)
  chatModel = mock
  client = ChatClient.with(MessageChatMemoryAdvisor(memory))
  chatModel.call(prompt) throws RuntimeException("provider error")

Act:
  invoke client with U1, conversationId=test-A

Assert:
  model called once
  exception propagated
  readback contains U1 when before write committed
  readback does not contain A1
  no cross-talk to test-B
```

### Vì sao cần spy repository?

Chỉ nhìn `memory.get(id)` sau lỗi không cho biết:

- `add(U)` đã được gọi đúng một lần hay nhiều lần.
- Một write đã rollback/timeout ở đâu.
- Advisor nào chạy trước/sau.
- Có eviction làm mất message cũ không.

Spy/recording repository hoặc test database có fault injection giúp kiểm tra **thời điểm** lẫn **kết quả lưu**.

### Một test thuần ChatMemory để xác nhận dữ liệu

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

void checkUnpairedUser(ChatMemory memory, String testConversationId) {
    memory.clear(testConversationId); // Chỉ dùng ID thuộc fixture test.

    memory.add(testConversationId,
            List.of(new UserMessage("U1")));

    List<Message> history = memory.get(testConversationId);

    if (history.size() != 1
            || !(history.get(0) instanceof UserMessage)) {
        throw new AssertionError("Expected a pending user message");
    }

    // Chỉ trong nhánh thử nghiệm thành công:
    memory.add(testConversationId,
            List.of(new AssistantMessage("A1")));
}
```

Test này chứng minh ChatMemory **có thể chứa U lẻ**, không chứng minh Advisor ở một version cụ thể ghi U trước model. Để chứng minh Advisor, phải chạy integration test của chính nó.

## 34. Test chính sách commit-sau-model

Với service `AtomicTurnChatService`:

**Kịch bản 1 — model lỗi**

```text
Given:
  TurnStore bắt đầu trạng thái MODEL_RUNNING
  ChatModel.call() ném exception

Expected:
  canonical transcript không append U/A hoàn chỉnh
  turn status được phân loại UNKNOWN/FAILED theo policy
  exception được truyền ra
  không có attempt gọi model lần thứ hai tự động
```

**Kịch bản 2 — model thành công, commit lỗi**

```text
Given:
  model trả A1
  TurnStore.commitTurn() ném lỗi

Expected:
  không gọi lại model
  status commit cần reconciliation
  client không được báo chắc chắn đã lưu
  retry theo requestId phải kiểm tra kho trước
```

**Kịch bản 3 — retry sau commit thành công**

```text
Given:
  requestId=K đã COMMITTED với A1

When:
  client gửi lại cùng requestId=K và nội dung y hệt

Expected:
  trả A1 đã lưu
  ChatModel.call() không được gọi lại
  transcript không có U1/A1 trùng
```

**Kịch bản 4 — retry với payload khác**

```text
Given:
  requestId=K thuộc inputHash=H1

When:
  client gửi K với inputHash=H2

Expected:
  trả conflict
  không chạy model và không ghi thêm
```

Không thể test được những điều trên chỉ với `ChatMemory` legacy; cần test TurnStore và transaction thực để xác nhận unique constraint/optimistic concurrency.

## 35. Xử lý HTTP API và thông báo lỗi cho người dùng

Một REST endpoint có thể trả về thông tin trạng thái lượt:

```json
{
  "conversationId": "thread-example",
  "requestId": "request-example",
  "status": "UNKNOWN",
  "message": "Chưa xác nhận được kết quả; vui lòng kiểm tra trạng thái trước khi gửi lại."
}
```

Đây là **định dạng API do ứng dụng đề xuất**, không phải response mặc định của Spring AI.

| Tình huống | Chiến lược HTTP/UX gợi ý |
| --- | --- |
| Xác thực hoặc ownership thất bại | 401/403 theo cấu hình, trước memory |
| Input không hợp lệ | 400, không gọi model |
| Cùng request ID nhưng payload khác | 409 Conflict |
| Request vẫn đang xử lý | 202/409 theo API và polling/status |
| Model provider không khả dụng | 502/503 hoặc trạng thái lỗi nghiệp vụ phù hợp |
| Outcome không xác định | Status UNKNOWN để client query |
| Turn đã commit | 200 với response đã lưu |
| DB commit thất bại | Thông báo chưa xác nhận lưu; có cách kiểm tra trạng thái |

Mã HTTP cụ thể phụ thuộc API contract. Đừng “sửa” một lỗi model bằng cách trả HTTP 200 và chuỗi assistant giả nếu nó khiến các hệ thống phía sau tin rằng lượt đã thành công.

## 36. Recovery và reconcile sau sự cố

Một job phục hồi theo `requestId` hoặc `turnId` có thể xem các lượt còn ở `MODEL_RUNNING`, `UNKNOWN` hoặc `PERSIST_PENDING` quá lâu.

Quy trình gợi ý:

1. Lấy turn theo tenant/conversation/request ID.
2. Xác minh quyền của tác vụ hệ thống và retention policy.
3. Kiểm tra canonical transcript đã có U/A với turn ID chưa.
4. Nếu đã commit: cập nhật status nếu cần, **không gọi model lại**.
5. Nếu có response được lưu bền vững ở `MODEL_READY`: thử commit lại với idempotency/version.
6. Nếu kết quả model không rõ và không có bằng chứng: áp dụng policy timeout/đòi người dùng xác nhận retry.
7. Nếu tool có side effect: đối chiếu trạng thái nghiệp vụ với tool service trước khi làm lại.
8. Ghi audit trail tối thiểu, không chứa dữ liệu nhạy cảm không cần thiết.
9. Đánh dấu lỗi không tự phục hồi được để người vận hành hoặc UI xử lý.

**Không nên có job “mọi turn quá 30 giây đều gọi lại model”** mà không xét outcome UNKNOWN, provider/tool side effects và quota. Nó có thể nhân đôi chi phí hoặc tác động ngoài ý muốn.

## 37. Spring AI 2.1 và Session Memory: chuyển đổi không tự sửa mọi failure

Tài liệu Spring AI 2.1 đánh dấu các API legacy `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là **deprecated từ 2.1.0**, định hướng loại bỏ ở 3.0. Ứng dụng mới nên đánh giá **Session Memory**.

Session Memory sử dụng:

- `SessionRepository` làm kho event.
- `SessionEvent` có ID, timestamp và metadata.
- `SessionMemoryAdvisor` nạp view và ghi các request/tool messages cùng model response.
- `SessionTurnAdvisor` theo dõi lượt ở ngoài tool loop, có thể compaction sau lượt.
- View/compaction giữ ranh giới lượt mà không cần xóa nguồn append-only log.

Tài liệu chính thức cũng mô tả `SessionMemoryAdvisor` có thể **ghi message request trước khi model phản hồi**, rồi ghi response sau. Vì vậy **chuyển sang Session Memory không có nghĩa mọi U/A đột nhiên được ghi nguyên tử**.

### Khác biệt quan trọng

| Câu hỏi | ChatMemory legacy | Session Memory |
| --- | --- | --- |
| Dữ liệu nguồn | Danh sách message theo ID, có thể `saveAll` thay thế | Event log append-only + view |
| Cửa sổ | `MessageWindowChatMemory` có thể evict | View/filter/compaction theo session |
| Message metadata | Tùy repository/type | `SessionEvent` có ID và metadata |
| Tool message | Tùy vị trí Advisor và repository; mặc định ngoài loop chỉ cuối | Session Advisor xử lý tool rounds chi tiết hơn |
| Request được ghi trước response? | Có trong flow `before` của Advisor legacy đã khảo sát | Có trong flow Session Memory được tài liệu mô tả |
| U/A hoàn toàn atomic qua model? | Không tự có | Không tự có |
| Retry/idempotency nghiệp vụ | Ứng dụng quản lý | Vẫn cần ứng dụng điều phối |

Đừng coi chữ “session” là một transaction xuyên ChatModel, tool và database. Vẫn phải thiết kế các trạng thái lỗi, thứ tự request, quyền truy cập và idempotency.

## 38. Bảo đảm nào thực sự có thể tuyên bố?

Nên diễn đạt guarantee theo phạm vi thay vì dùng từ “chắc chắn” quá rộng:

| Guarantee | Có thể đạt bằng cách nào? | Giới hạn |
| --- | --- | --- |
| U được ghi trước khi model chạy | Advisor `before` + repository write thành công | Phải kiểm tra implementation và lỗi write |
| A được ghi khi model trả | Advisor `after` + repository write thành công | Có thể lỗi sau model, stream khác |
| U/A commit cùng transaction DB | Custom turn store trên **một** DB với transaction | Không bao trùm model/provider/tool |
| Retry cùng request ID không append trùng | Unique key + idempotent turn state | Không loại mọi duplicate do provider/tool bên ngoài |
| Không đọc memory trái quyền | Authorization trước memory + repository isolation | Phải kiểm tra mọi endpoint và thread |
| Không mất lượt khi hai request đồng thời | Serialize per conversation + version | Phải triển khai ở phạm vi phân tán thực tế |
| Chỉ gửi completed turns vào prompt | Canonical transcript + prompt view | Cần tự viết/filter, không phải mặc định legacy |
| Không mất toàn bộ hội thoại sau restart | Repository bền vững, backup | Retention/eviction vẫn có thể xóa message |
| Semantic memory khớp transcript | Outbox + idempotent projection + reconciliation | Có thể eventual consistency |
| Exactly once end-to-end | Thường không thể khẳng định khi gồm provider/tool ngoài transaction | Có thể chỉ đạt hiệu ứng gần exactly once theo nghiệp vụ |

Cách ghi rõ guarantee giúp người học không nhầm “đã dùng transaction/JDBC” với “không thể mất hoặc lặp dữ liệu”.

## 39. Bài thực hành từ đơn giản đến hoàn chỉnh

### Bước 1 — Xác nhận phiên bản

Ghi lại Spring AI BOM, loại Memory Advisor, `ChatMemoryRepository`, model/provider, có streaming/tool loop hay không. Kiểm tra Javadoc/mã nguồn về `before`/`after` của chính phiên bản.

### Bước 2 — Kiểm tra đường thành công

Tạo conversation test mới. Gửi U1 và model trả A1. Đọc `memory.get(id)`; xác minh role và thứ tự U1/A1.

### Bước 3 — Gây lỗi tại model

Dùng stub ChatModel ném exception. Kiểm tra liệu U2 đã nằm trong memory trong khi A2 chưa có, cùng số lần `add` ở repository spy.

### Bước 4 — Gây lỗi ghi U

Dùng repository wrapper test ném exception ở write user. Xác minh model không được gọi qua chain thông thường và không tự kết luận write đã rollback nếu adapter giả lập mất ACK.

### Bước 5 — Gây lỗi ghi A

Cho model trả A3 rồi làm repository ném exception lúc lưu assistant. Xác minh response đã được model tạo nhưng memory có thể chưa commit A3.

### Bước 6 — Thử retry

Gửi lại request ID của lượt lỗi. Dựng TurnStore test để tránh ghi trùng U/A nếu lượt đã commit. Thử payload thay đổi nhưng giữ ID: phải báo conflict.

### Bước 7 — Thêm hai request đồng thời

Cùng conversation ID, điều phối hai model responses lệch thời gian. Quan sát race và sửa bằng queue/lock/version phù hợp.

### Bước 8 — Thử streaming

Cho model phát ba chunk rồi cancel sau chunk thứ hai. Xác minh status, memory readback và không lưu một AssistantMessage “đầy đủ” giả.

### Bước 9 — Thử tool side effect

Tạo tool giả ghi một đơn hàng test. Cho final model call timeout; khi retry, xác minh đơn hàng không được tạo lần hai nhờ idempotency ở tool layer.

### Bước 10 — Thử short-circuit

Đặt guard trước và sau Memory Advisor. Kiểm tra khác biệt U có được ghi trước khi guard từ chối hay không.

### Bước 11 — Thêm Vector Store

Chỉ lập index cho memory đã được phép lưu theo chính sách của ứng dụng. Cho vector write fail và quan sát outbox/reconciliation, không rollback kết quả ChatModel một cách giả tạo.

### Bước 12 — Viết tài liệu vận hành

Mô tả rõ từng status, điểm commit, trạng thái UNKNOWN, retry policy, timeout, retention/privacy, cách sửa U lẻ và các guarantee thật sự đạt được.

## 40. Các lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Sau model lỗi vẫn thấy câu hỏi mới | Advisor ghi U ở before | Đọc implementation và repository sau lỗi |
| Không có A dù UI đã thấy câu trả lời | After write fail, stream cancel hoặc delivery trước commit | Trace model result và DB write |
| Hai câu hỏi giống nhau liên tiếp | Client retry nhưng không có request idempotency | Kiểm tra request ID và turn status |
| Không có bất kỳ memory nào sau lỗi | Lỗi trước before.add, repository rollback hoặc window eviction | Trace get/add/order |
| Model được gọi dù DB write U lỗi | Một đường gọi khác bỏ qua Advisor hoặc code đặc biệt | Inspect chain và call count |
| Lượt trước lặp trong prompt | Tự add history + Memory Advisor cùng nạp | Chỉ giữ một owner |
| Câu hỏi lẻ làm model nhầm | Prompt view không phân loại pending turn | Filter completed turns hoặc xử lý U lẻ |
| Câu trả lời khác sau retry | Model nondeterminism, context thay đổi | Không coi retry là replay y hệt |
| Tool chạy hai lần | Retry toàn bộ loop thiếu idempotency | Audit tool request ID |
| Memory mất sau restart | Repository in-memory hoặc dữ liệu đã bị evict | Xác minh backend và retention |
| U/A bị đảo thứ tự | Hai request concurrent | Turn sequencing/version |
| Lộ thông tin người khác | Đọc memory trước authorization | Kiểm tra Advisor order, ACL |
| Semantic memory chứa câu lỗi nhạy cảm | Vector writer ghi U trước khi được phép | Chặn/biên tập nội dung và retention |
| DB commit nhưng caller thấy lỗi | ACK timeout sau commit | Reconcile theo turn ID |
| Log ghi “0 token” khi stream cancel | Usage không được trả, bị hiểu là zero | Phân biệt missing với zero |
| Spring AI nâng version đổi hành vi | Lifecycle/API khác hoặc tool loop mới | Regression test failure windows |

## 41. Câu hỏi tự đánh giá

1. Vì sao U có thể đã tồn tại trong `ChatMemory` dù ChatModel ném exception?
2. Trong luồng `MessageChatMemoryAdvisor` legacy, `before` và `after` thường làm những việc gì?
3. Nếu `add(U)` thất bại, có chắc DB chưa ghi U không? Vì sao?
4. Nếu model timeout, có thể nói chắc provider chưa chạy không?
5. Khi model đã trả A nhưng `add(A)` lỗi, vì sao không nên gọi lại model ngay?
6. `ChatMemoryRepository.saveAll` có phải append-only log không?
7. `conversationId` khác `requestId` và `attemptId` thế nào?
8. Lưu câu hỏi trước model có ưu điểm gì, rủi ro gì?
9. Vì sao một `AssistantMessage("Lỗi hệ thống")` có thể làm sai bộ nhớ?
10. Khi client đã nhận SSE chunk, có thể nói assistant đã được persist không?
11. Vì sao `doFinally` không phù hợp để ghi AssistantMessage hoàn chỉnh bất kể tín hiệu?
12. Khi guard short-circuit nằm sau Memory Advisor, U có thể đã được lưu chưa?
13. Cache hit trước Memory Advisor có ghi memory qua Advisor đó không?
14. Nếu hai request cùng conversation ID, vì sao có thể lost update?
15. `@Transactional` quanh lời gọi network model có đảm bảo atomic U/A/model không?
16. Tại sao cần trạng thái `UNKNOWN` thay vì gán mọi timeout thành `FAILED`?
17. Khi nào có thể chỉ retry persistence mà không retry model?
18. Làm sao để retry cùng request ID không ghi trùng?
19. Vì sao uniqueness theo `conversationId` là không đủ?
20. Vector Store có commit cùng ChatMemoryRepository mặc định không?
21. Vì sao xóa `ChatMemory` không tự xóa semantic memory?
22. Tool đã tạo booking trước khi model lỗi; nên xử lý retry như thế nào?
23. Session Memory có tự giải quyết atomicity qua model và DB không?
24. Cần những phép đo nào để phân biệt model failure với memory write failure?
25. Vì sao giữ toàn bộ transcript và giữ memory window là hai nhu cầu khác nhau?

## 42. Những nguyên tắc cần nhớ

**Thời điểm ghi câu hỏi và câu trả lời là một quyết định về tính nhất quán, không phải chi tiết phụ.** Với `MessageChatMemoryAdvisor` legacy ở flow `before`/`after` được khảo sát, câu hỏi có thể được ghi **trước** khi ChatModel chạy, còn câu trả lời được ghi **sau** khi có response. Vì thế một lỗi model có thể để lại `UserMessage` lẻ; lỗi ghi assistant có thể xảy ra sau khi model đã hoàn tất.

Muốn bảo đảm mạnh hơn, hãy định nghĩa **turn ledger**, **request ID/idempotency**, trạng thái **UNKNOWN**, nơi lưu transcript chuẩn và chính sách **chỉ commit lượt hoàn chỉnh** khi nghiệp vụ cần. Không cố biến một lời gọi LLM bên ngoài thành transaction database, không retry mù tool side effects, không ghi assistant giả và không đồng nhất token đã hiển thị với message đã lưu.

Trên Spring AI 2.1+, **Session Memory** cải thiện cấu trúc sự kiện và view nhưng không xóa đi bài toán failure windows. Dù dùng ChatMemory hay Session Memory, cần kiểm thử đúng phiên bản, bảo vệ `conversationId` trước khi đọc history, đối chiếu dữ liệu sau lỗi và theo dõi những gì thực sự đã commit. Đó là nền tảng để bộ nhớ hội thoại **đúng mạch, có thể phục hồi, không ghi trùng và không rò dữ liệu**.

## Tài liệu chính thức

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repository, `MessageChatMemoryAdvisor` và vòng đời API.
- [Spring AI – Tool Calling and Memory](https://docs.spring.io/spring-ai/reference/api/tools.html): Advisor bên trong/ngoài tool loop, thông điệp được lưu.
- [Spring AI – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, compaction và sự khác biệt với ChatMemory.
- [Spring AI – Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): request message lưu trước response, session events, tool rounds và streaming.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `before`/`after`, `CallAdvisor`/`StreamAdvisor`, cách short-circuit.
- [Spring AI source – MessageChatMemoryAdvisor](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): luồng `before` ghi user/tool response và `after` ghi assistant; mã nhánh chính có thể khác bản phát hành.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecation của memory legacy và quá trình chuyển sang Session Memory.
- [Project Reactor – Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onError`, `onComplete` và semantics pipeline khi streaming.

*Các đoạn code được đánh dấu rõ là ví dụ theo API legacy hoặc abstraction ứng dụng, không phải cam kết về mọi Spring AI version. Bài mô tả vòng đời lưu và cơ chế phục hồi; việc biên dịch/integration test và Content QA chuyên môn thuộc STEP 6 của quy trình.*
