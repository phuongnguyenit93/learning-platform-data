# Xây dựng ChatMemory theo chính sách giữ thông điệp riêng trong Spring AI

## 1. Bài toán: “Ghi nhớ ba lượt” khác “ghi nhớ sáu thông điệp”

Một ứng dụng hỗ trợ học Spring AI đang dùng `MessageWindowChatMemory` với giới hạn sáu message. Người dùng hỏi:

```text
Lượt 1
User:      Tôi đang thiết kế chatbot hỗ trợ đăng ký học phần.
Assistant: Nên định nghĩa conversationId cho từng cuộc trò chuyện.

Lượt 2
User:      Tôi dùng JDBC để lưu lịch sử có được không?
Assistant: Có thể chọn repository JDBC nếu phiên bản hỗ trợ.

Lượt 3
User:      Tra cứu danh sách lớp giúp tôi.
Assistant: [gọi công cụ tìm lớp]
Tool:      [trả về ba lớp phù hợp]
Assistant: Đây là những lớp còn chỗ.

Lượt 4
User:      Nhắc lại đề xuất ban đầu.
```

Nếu một lượt có thêm tool calls hoặc tool results, số message không còn tỷ lệ cố định với số lượt. **Giữ sáu message** không nhất thiết tương đương **giữ ba lượt gần nhất**. Một nhóm phát triển có thể muốn một chính sách riêng: giữ tối đa ba lượt theo ranh giới `UserMessage`, bảo toàn các message thuộc mỗi lượt, đồng thời chỉ giữ `SystemMessage` mới nhất.

Trường hợp khác: chatbot cần **lưu toàn bộ transcript để kiểm toán** nhưng chỉ muốn **gửi vài lượt gần đây cho mô hình**. Nếu dùng một policy ghi đè repository để loại lượt cũ, hệ thống có thể mất cả bản ghi gốc, không chỉ giảm ngữ cảnh gửi đi.

Đây là nội dung chương **Tùy biến bộ nhớ**, bài **“Xây dựng ChatMemory theo chính sách giữ thông điệp riêng”** của module **SPRING_AI_MEMORY_ADVISORS**. Module nghiên cứu quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository`, Memory Advisor gắn với `ChatClient`, giới hạn cửa sổ ngữ cảnh, kết hợp truy hồi ngữ nghĩa từ Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm của `ChatMemory` với `ChatMemoryRepository` và với kho transcript đầy đủ.
2. Quyết định khi nào nên dùng `MessageWindowChatMemory` và khi nào cần chính sách giữ thông điệp riêng.
3. Viết implementation `ChatMemory` dùng API `add`, `get`, `clear`, có ràng buộc rõ với `conversationId`.
4. Xây dựng chính sách **giữ N lượt gần nhất** thay vì cắt đúng N message, bảo toàn thứ tự và vai trò.
5. Xử lý riêng `SystemMessage`, message không có user mở lượt, tool calls và những lượt chưa kết thúc.
6. Tích hợp custom memory với `MessageChatMemoryAdvisor` và `ChatClient` mà không ghi history hai lần.
7. Kiểm thử bảo mật, điều kiện đồng thời, cửa sổ quá nhỏ, restart, lỗi ghi và chính sách xóa.
8. Hiểu tác động vòng đời API Spring AI 2.1 và định hướng chuyển sang Session Memory khi phù hợp.

## 2. ChatMemory không phải ChatMemoryRepository

Spring AI cố ý tách **chính sách giữ dữ liệu** khỏi **cơ chế lưu trữ**:

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| `ChatClient` | Tạo lời gọi model, đưa yêu cầu qua Advisor chain | `.prompt().user(...).call()` |
| `MessageChatMemoryAdvisor` | Kết nối memory với request/response của ChatClient | Nạp lịch sử, ghi lượt theo logic Advisor |
| **`ChatMemory`** | Định nghĩa cách nhận, đọc, xóa và giữ lại message cho từng hội thoại | Cửa sổ theo message, theo lượt hoặc một quy tắc tự xây |
| **`ChatMemoryRepository`** | Lưu/truy xuất trạng thái message theo conversation ID | In-memory, JDBC, Redis, MongoDB, backend khác |
| Transcript archive | Lưu bản ghi đầy đủ phục vụ audit/khôi phục nghiệp vụ | Append-only log riêng có retention |
| Vector Store | Tìm thông tin liên quan theo embedding | Semantic long-term memory |

```mermaid
flowchart TD
    U[User request] --> C[ChatClient]
    C --> A[MessageChatMemoryAdvisor]
    A --> M[Custom ChatMemory]
    M --> P[Chính sách giữ message riêng]
    P --> R[ChatMemoryRepository]
    R <--> DB[(Kho dữ liệu)]
    A --> L[ChatModel]
    L --> A
    A --> C
    C --> U
    A -. "Pipeline độc lập nếu cần" .-> H[(Transcript archive)]
    A -. "Truy hồi ngữ nghĩa riêng" .-> V[(Vector Store)]
```

Một `ChatMemoryRepository` lưu bền vững **không tự giữ toàn bộ lịch sử** nếu `ChatMemory` sử dụng `saveAll` để thay thế trạng thái bằng một cửa sổ ngắn. Ngược lại, một policy `ChatMemory` rất thông minh cũng không khiến repository in-memory tự sống sót sau khi JVM restart.

## 3. Hợp đồng ChatMemory của Spring AI

Ở API `ChatMemory` legacy, các thao tác cơ bản có dạng:

```java
public interface ChatMemory {

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
```

Đoạn trên **minh họa chữ ký phần chính**, không sao chép mọi method/default field của interface. Hằng `ChatMemory.CONVERSATION_ID` được dùng để truyền conversation ID cho Advisor ở các dòng API tương ứng.

Ý nghĩa nghiệp vụ:

- `add(id, messages)`: nhận message mới cho đúng hội thoại, áp dụng chính sách và lưu trạng thái.
- `get(id)`: trả các message hiện đang thuộc bộ nhớ hội thoại đó.
- `clear(id)`: xóa trạng thái memory của hội thoại theo phạm vi implementation.

Một custom implementation có thể dùng `ChatMemoryRepository`:

```java
List<Message> stored =
        repository.findByConversationId(conversationId);

repository.saveAll(conversationId, selectedMessages);

repository.deleteByConversationId(conversationId);
```

**Chú ý `saveAll`:** đây là thao tác **lưu thay thế danh sách của conversation**, không phải một append-only log tự bảo toàn mọi message cũ. Đặc tính thay thế này đặc biệt quan trọng khi thiết kế eviction và xử lý ghi đồng thời.

## 4. Trước khi tự xây: có những tính năng gì sẵn?

`MessageWindowChatMemory` là implementation tích hợp thông dụng, với mặc định 20 message trong tài liệu Spring AI. Nó có thể được cấu hình:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Tài liệu hiện hành mô tả việc **bảo toàn `SystemMessage`** và khi phải evict thì cắt tại **ranh giới lượt**, không cố giữ một phần tool call giữa lượt. Chi tiết chính xác có thể khác giữa các dòng phiên bản; luôn đối chiếu với bản đang dùng.

| Yêu cầu | Có thể dùng `MessageWindowChatMemory`? | Có cần chính sách riêng? |
| --- | --- | --- |
| Giữ tối đa khoảng N message | Có, dùng `maxMessages` | Thường không |
| Giữ các ranh giới lượt khi loại message | Tài liệu các bản hiện hành đã mô tả cơ chế này | Không nên tự viết lại chỉ để có chức năng đã có |
| Giữ **đúng N lượt** bất kể một lượt có bao nhiêu message | `maxMessages` không biểu diễn trực tiếp số lượt | Có thể cần custom policy |
| Chỉ giữ message không quá 24 giờ | Không phải contract của `maxMessages` | Cần chính sách thời gian/TTL phù hợp |
| Giữ theo ngân sách token thật của model | `maxMessages` không giới hạn token | Cần tokenizer và policy bổ sung |
| Giữ toàn bộ transcript nhưng chỉ gửi phần chọn lọc | Không nên coi window memory là archive | Cần thiết kế tách storage gốc và prompt-time view |
| Cần lưu đầy đủ tool calls cho audit | Tùy Advisor/repository/version | Có thể cần Session Memory hoặc event store |
| Áp dụng phân quyền theo tenant | Không phải trách nhiệm của `maxMessages` | Bắt buộc kiểm tra quyền ở tầng ứng dụng |

**Câu hỏi đầu tiên trước khi code:** bạn đang thiếu một **policy thật sự**, hay chỉ chưa cấu hình đúng khả năng có sẵn của phiên bản Spring AI đang chạy?

## 5. Thiết kế chính sách mẫu: giữ ba lượt gần nhất

Bài sẽ xây class `RecentTurnsChatMemory` do ứng dụng định nghĩa. Nó sử dụng `ChatMemoryRepository` để lưu trạng thái nhưng thay cách chọn message của `MessageWindowChatMemory`.

### Hợp đồng của policy mẫu

1. Mỗi **lượt** bắt đầu bằng một `UserMessage`.
2. Mọi message **không phải `SystemMessage`** từ `UserMessage` đó đến trước `UserMessage` kế tiếp thuộc cùng lượt.
3. Giữ **N lượt mới nhất**, bất kể mỗi lượt gồm hai hay nhiều message.
4. Giữ tối đa một `SystemMessage`, là **system message xuất hiện mới nhất** trong chuỗi cập nhật; đặt nó lên đầu bộ nhớ được trả về.
5. Giữ nguyên thứ tự các message trong từng lượt, không biến tool response thành user message.
6. Nếu có message phi-system trước `UserMessage` đầu tiên, **từ chối dữ liệu không hợp lệ** thay vì âm thầm tạo một lượt giả.
7. `add` áp dụng chính sách rồi ghi trạng thái mới bằng `repository.saveAll`.
8. `get` chỉ đọc dữ liệu đã được lưu; `clear` xóa đúng conversation ID.

Đây là **chính sách được lựa chọn để học**, không phải một bộ quy tắc phổ quát cho mọi ứng dụng. Nó không có giới hạn token, TTL, cơ chế đồng bộ đa instance hay kiểm chứng đầy đủ chuỗi tool call.

### Vì sao chọn lượt làm đơn vị?

```text
Lượt 1:
  U1, A1

Lượt 2:
  U2, AssistantToolCall, ToolResponse, A2

Lượt 3:
  U3, A3

Lượt 4:
  U4, A4

N = 3

Ký ức sau khi cắt:
  U2, AssistantToolCall, ToolResponse, A2,
  U3, A3,
  U4, A4
```

Lượt 2 có bốn message, nhưng chúng vẫn được giữ cùng nhau. Điều này phù hợp hơn với yêu cầu **giữ số lượt**, không phải cố cắt đến một tổng message cố định.

## 6. Xác định rõ ranh giới của lượt

Trong ví dụ, một lượt được neo bởi `UserMessage`. Đây là cách xác định dễ hiểu cho chat tuần tự:

```text
[U1, A1, U2, A2, U3, A3]
 ^       ^       ^
 start   start   start
```

Với tool calling:

```text
[U1, Assistant(tool call), ToolResponse, Assistant(final),
 U2, Assistant(final)]
 ^                                            ^
 start                                        start
```

Tuy nhiên, đời thực có nhiều tình huống cần thiết kế thêm:

- **Lượt đang dở:** `UserMessage` đã được lưu nhưng `AssistantMessage` chưa đến do model đang stream hoặc vừa timeout.
- **Tool call chưa có tool result:** lưu/replay thiếu cặp liên kết có thể khiến provider từ chối prompt.
- **Assistant-only message:** một lệnh cập nhật chỉ chứa assistant có thể hợp lệ nếu memory đã có user mở lượt trước đó; không hợp lệ khi conversation chưa có user.
- **SystemMessage giữa lịch sử:** policy mẫu kéo system mới nhất lên đầu; đây là **quy tắc rõ ràng**, không phải thứ tự nguyên gốc của message hệ thống.
- **Dữ liệu legacy/migration:** một repository cũ có thể chứa những message không thỏa invariant; cần chuyển đổi/kiểm tra trước khi bật policy mới.

**Phân biệt “giữ nguyên ranh giới lượt” với “bảo đảm lượt đã hoàn tất”.** Chính sách theo `UserMessage` giữ các message hiện có cùng một lượt, nhưng không thể tự biết tool call đang chờ kết quả hay provider đã kết thúc đúng hay chưa.

## 7. Implementation Java: RecentTurnsChatMemory

Ví dụ sau minh họa một **class do ứng dụng tự viết**, sử dụng API `ChatMemory` và `ChatMemoryRepository` của dòng Spring AI legacy phù hợp. Không nhầm nó với một class built-in.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class RecentTurnsChatMemory implements ChatMemory {

    private final ChatMemoryRepository repository;
    private final int maxTurns;

    public RecentTurnsChatMemory(
            ChatMemoryRepository repository,
            int maxTurns) {

        this.repository = Objects.requireNonNull(repository, "repository");
        if (maxTurns < 1) {
            throw new IllegalArgumentException("maxTurns must be positive");
        }
        this.maxTurns = maxTurns;
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        requireConversationId(conversationId);
        Objects.requireNonNull(messages, "messages");

        if (messages.isEmpty()) {
            return;
        }

        List<Message> combined = new ArrayList<>(
                repository.findByConversationId(conversationId));

        for (Message message : messages) {
            combined.add(Objects.requireNonNull(
                    message, "messages must not contain null"));
        }

        List<Message> retained = retainRecentTurns(combined);
        repository.saveAll(conversationId, retained);
    }

    @Override
    public List<Message> get(String conversationId) {
        requireConversationId(conversationId);

        // Trả snapshot độc lập để caller không sửa list của repository.
        return List.copyOf(
                repository.findByConversationId(conversationId));
    }

    @Override
    public void clear(String conversationId) {
        requireConversationId(conversationId);
        repository.deleteByConversationId(conversationId);
    }

    private List<Message> retainRecentTurns(List<Message> source) {
        SystemMessage latestSystem = null;
        List<Message> chronological = new ArrayList<>();

        // Giữ system instruction gần nhất, không đổi role các message khác.
        for (Message message : source) {
            if (message instanceof SystemMessage system) {
                latestSystem = system;
            }
            else {
                chronological.add(message);
            }
        }

        if (chronological.isEmpty()) {
            return latestSystem == null
                    ? List.of()
                    : List.of(latestSystem);
        }

        // Dữ liệu không thuộc một lượt: từ chối thay vì hợp thức hóa.
        if (!(chronological.get(0) instanceof UserMessage)) {
            throw new IllegalArgumentException(
                    "Non-system history must start with UserMessage");
        }

        // Duyệt từ cuối về đầu, tìm UserMessage mở lượt thứ maxTurns.
        int turnsSeen = 0;
        int fromIndex = 0;

        for (int i = chronological.size() - 1; i >= 0; i--) {
            if (chronological.get(i) instanceof UserMessage) {
                turnsSeen++;
                if (turnsSeen == maxTurns) {
                    fromIndex = i;
                    break;
                }
            }
        }

        List<Message> retained = new ArrayList<>();
        if (latestSystem != null) {
            retained.add(latestSystem);
        }
        retained.addAll(chronological.subList(
                fromIndex, chronological.size()));

        return List.copyOf(retained);
    }

    private static void requireConversationId(String conversationId) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId must not be blank");
        }
    }
}
```

### 7.1. Những quyết định đã mã hóa trong class

| Dòng logic | Ý nghĩa |
| --- | --- |
| `maxTurns < 1` | Không cho cấu hình một cửa sổ vô nghĩa |
| `findByConversationId` | Lấy trạng thái memory hiện lưu, không phải full transcript |
| `combined.addAll` theo thứ tự đầu vào | Bảo toàn trình tự message mới trong mỗi lượt |
| `SystemMessage latestSystem` | Chọn system message mới nhất theo thứ tự nhập |
| Kiểm tra message đầu là `UserMessage` | Không cho history phi-system mở đầu bằng assistant/tool lẻ |
| Quét từ cuối tìm `UserMessage` thứ N | Giữ tối đa N lượt theo ranh giới user |
| `List.copyOf` | Trả list không thể bị caller chỉnh sửa trực tiếp |
| `saveAll` | Ghi thay thế trạng thái đã áp policy |
| `clear` | Xóa trạng thái của một conversation tại repository |

Không có thao tác nào tự tạo embedding hay ghi Vector Store. Đây chỉ là implementation **ChatMemory**, không phải semantic memory.

### 7.2. Vì sao không gọi `saveAll` ở `get`?

`get` thường xảy ra trước mỗi lời gọi model. Nếu `get` cũng âm thầm cắt và ghi repository, một phép đọc có thể gây mutation khó quan sát, phát sinh race và latency. Mẫu này chọn policy **khi thêm message**, còn `get` trả đúng trạng thái đã lưu.

Đánh đổi: nếu repository đang có dữ liệu từ implementation cũ chưa đáp ứng policy, một lần `get` ban đầu có thể trả quá số lượt. Trước khi chuyển production sang policy mới, phải có quy trình migration/normalization có kiểm soát; không trông chờ `get` tự sửa dữ liệu cũ.

### 7.3. Cảnh báo quan trọng: class chưa giải quyết concurrency

Đoạn `findByConversationId → saveAll` là **read–modify–write**. Hai request đồng thời có thể đọc cùng lịch sử rồi ghi chồng lên nhau. Ví dụ hoàn chỉnh về thuật toán giữ N lượt **không đồng nghĩa** implementation đã an toàn cho nhiều replica.

Với yêu cầu cập nhật đồng thời nghiêm ngặt, cần bổ sung queue/lock theo conversation ID hoặc version/optimistic concurrency ở tầng repository. Chi tiết sẽ được phân tích ở mục riêng.

## 8. Đi qua một ví dụ gồm bốn lượt

Giả sử cấu hình `maxTurns=3`. Ban đầu repository rỗng.

### Bước 1: thêm U1, A1

```text
Input add:
  U1, A1

Stored:
  U1, A1

Turns:
  [U1, A1]
```

### Bước 2: thêm U2 và kết quả xử lý

```text
Input add:
  U2, Assistant(tool call), ToolResponse, A2

Stored:
  U1, A1,
  U2, Assistant(tool call), ToolResponse, A2

Turns:
  [U1, A1]
  [U2, Assistant(tool call), ToolResponse, A2]
```

### Bước 3: thêm U3, A3

```text
Stored:
  U1, A1,
  U2, Assistant(tool call), ToolResponse, A2,
  U3, A3

Turns = 3
```

### Bước 4: thêm U4, A4

```text
Before retention:
  U1, A1,
  U2, Assistant(tool call), ToolResponse, A2,
  U3, A3,
  U4, A4

After retention:
  U2, Assistant(tool call), ToolResponse, A2,
  U3, A3,
  U4, A4

Turns = 3
```

Toàn bộ lượt 1 bị loại. Lượt 2 vẫn giữ các message cùng một lượt, không vì độ dài mà cắt đúng một AssistantMessage hoặc tool result.

**Quan trọng:** ví dụ tool call chỉ để minh họa ranh giới. Một số repository legacy **không lưu được đầy đủ** `ToolResponseMessage` và tool calls. Khi thử nghiệm thực tế, cần chọn repository có hỗ trợ hoặc dùng Session Memory phù hợp; thuật toán giữ lượt **không tự bổ sung năng lực serializer** của backend.

## 9. SystemMessage mới nhất và nguồn tin cậy

Policy mẫu giữ `SystemMessage` cuối cùng nếu có:

```text
add [System("Chính sách V1"), U1, A1]
  -> Stored:
     System("Chính sách V1"), U1, A1

add [System("Chính sách V2"), U2, A2]
  -> Stored:
     System("Chính sách V2"), U1, A1, U2, A2
```

Điều này giúp một chính sách ứng dụng mới thay thế chính sách cũ trong memory. Nhưng có ba giới hạn phải hiểu:

1. **System instruction do ứng dụng kiểm soát** mới nên là `SystemMessage`; văn bản user hoặc tài liệu RAG không được “nâng cấp” thành role hệ thống.
2. Khi `ChatClient.defaultSystem(...)` đã cấu hình system instruction, không được mặc định Advisor cũng sẽ lưu nội dung đó vào `ChatMemoryRepository`. Tầng prompt và tầng storage khác nhau.
3. Policy đặt một SystemMessage ở đầu memory; nếu ứng dụng có nhiều system messages với thứ tự ưu tiên đặc biệt, quy tắc “chỉ mới nhất” có thể **không phù hợp**.

Với phần lớn ứng dụng, system instruction có thể được quản lý tập trung ở cấu hình client thay vì lưu lặp lại vào lịch sử người dùng. Quyết định này phải dựa trên chính sách bảo mật và phiên bản Advisor.

## 10. Kiểm tra message không có User mở lượt

Ví dụ:

```java
memory.add("thread-blank", List.of(
        new AssistantMessage("Xin chào từ assistant")
));
```

Với một conversation rỗng, ví dụ sẽ ném `IllegalArgumentException` vì lịch sử non-system không bắt đầu bằng `UserMessage`. Đây là quyết định **fail fast** nhằm tránh history thiếu ngữ cảnh và không có căn cứ phân nhóm.

Nhưng nếu conversation đã có `UserMessage`:

```java
memory.add("thread-42", List.of(
        new UserMessage("Giải thích bộ nhớ.")
));
memory.add("thread-42", List.of(
        new AssistantMessage("Bộ nhớ quản lý ngữ cảnh.")
));
```

thì hai message trở thành một lượt có cùng điểm bắt đầu. Đây là tình huống thường gặp khi một pipeline ghi user trước, assistant sau.

### Trường hợp đặc biệt: tool-call result sau lỗi

Nếu đã lưu một tool-call message mà chưa có tool result, policy theo lượt có thể giữ một chuỗi **chưa hoàn chỉnh**. Lần sau đưa nguyên lịch sử đó vào provider có thể gây lỗi, vì provider có thể yêu cầu assistant tool calls phải được kết cặp với tool result.

Để xử lý nghiêm ngặt, có thể:

- Chỉ commit một **completed turn** khi model/tool loop hoàn tất.
- Lưu event trạng thái `IN_PROGRESS`/`FAILED` ở kho riêng và chỉ expose những phần hợp lệ cho prompt.
- Có bước xác minh tool call ID ↔ tool result, loại phần không hợp lệ trước model.
- Chuyển sang cơ chế Session Memory có log sự kiện và xử lý lượt theo API chính thức khi phù hợp.

Không giả vờ rằng cứ thấy `UserMessage` là mọi tool sequence phía sau đã hoàn chỉnh.

## 11. Tích hợp với Spring AI ChatClient và MessageChatMemoryAdvisor

Sau khi có custom `ChatMemory`, cách gắn với `ChatClient` tương tự dùng memory có sẵn:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CustomMemoryConfiguration {

    @Bean
    ChatMemory recentTurnsMemory(ChatMemoryRepository repository) {
        return new RecentTurnsChatMemory(repository, 3);
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            ChatMemory recentTurnsMemory) {

        return builder
                .defaultSystem("""
                        Bạn là trợ lý học Java và Spring AI.
                        Trả lời bằng tiếng Việt, không tiết lộ bí mật.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                recentTurnsMemory).build()
                )
                .build();
    }
}
```

Giả định dự án có `ChatClient.Builder` từ cấu hình chat model và **chính xác một** bean `ChatMemoryRepository` muốn sử dụng. `@Bean` tự khai báo có thể cùng tồn tại hoặc xung đột với bean memory tự cấu hình của Spring AI tùy version; cần kiểm tra dependency injection để client thực sự nhận **custom memory**.

### Lời gọi với conversation ID cụ thể

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

class StudyAssistant {

    private final ChatClient chatClient;

    StudyAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String answer(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            throw new IllegalArgumentException("Missing conversationId");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` là khóa ngữ cảnh Advisor trong API tương ứng. Nó **không tự xác thực quyền sở hữu hội thoại**. Tầng service/controller phải thực sự xác minh người gọi có quyền truy cập ID trước khi chạy Memory Advisor.

### Không ghi message hai lần

Nếu `MessageChatMemoryAdvisor` đang quản lý `add` cho lượt hiện tại, controller không nên tự `chatMemory.add(id, new UserMessage(question))` trước khi gọi `ChatClient` rồi lại cho Advisor xử lý cùng câu hỏi. Làm vậy có thể gây trùng message, sai số lượt hoặc lưu kết quả vào thời điểm ngoài dự kiến.

## 12. Kiểm thử đơn vị: chính sách theo lượt

Một bộ test cần dùng **conversation ID chỉ dành cho test** và repository test; không xóa dữ liệu thật.

### 12.1. Kiểm thử giữ đúng N lượt

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class RecentTurnsMemoryProbe {

    void retainsTwoRecentTurns() {
        ChatMemory memory = new RecentTurnsChatMemory(
                new InMemoryChatMemoryRepository(), 2);
        String id = "probe-two-turns";

        memory.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        memory.add(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));

        memory.add(id, List.of(
                new UserMessage("U3"),
                new AssistantMessage("A3")
        ));

        List<Message> stored = memory.get(id);

        if (stored.size() != 4
                || !stored.get(0).getText().equals("U2")
                || !stored.get(1).getText().equals("A2")
                || !stored.get(2).getText().equals("U3")
                || !stored.get(3).getText().equals("A3")) {
            throw new AssertionError("Wrong turn retention");
        }
    }
}
```

Bài test kiểm tra policy trực tiếp mà không cần ChatModel hoặc API key. Nó không chứng minh repository nào cũng có cùng cách serializer, đặc biệt với tool messages hoặc media.

### 12.2. Thử một lượt nhiều message

Tạo dữ liệu gồm U1,A1; U2,Assistant tool call,ToolResponse,A2; U3,A3. Cấu hình `maxTurns=2`. Kỳ vọng **giữ toàn bộ lượt U2** và lượt U3, nếu backend hỗ trợ round-trip các kiểu message. Không xác nhận bằng riêng số lượng: phải kiểm tra **role**, **thứ tự**, **ID tool call** và nội dung sau đọc lại.

Với bài test thuần policy, có thể dùng các `AssistantMessage` bổ sung để mô phỏng số message khác nhau nếu repository test chưa hỗ trợ `ToolResponseMessage`:

```text
Input:
  U1, A1,
  U2, A2-part-1, A2-part-2, A2-final,
  U3, A3

maxTurns = 2

Expected:
  U2, A2-part-1, A2-part-2, A2-final,
  U3, A3
```

### 12.3. Thử thay SystemMessage

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class SystemPolicyProbe {

    void keepsLatestSystemMessage() {
        ChatMemory memory = new RecentTurnsChatMemory(
                new InMemoryChatMemoryRepository(), 2);
        String id = "probe-system";

        memory.add(id, List.of(
                new SystemMessage("Policy version 1"),
                new UserMessage("Câu hỏi đầu")
        ));
        memory.add(id, List.of(
                new SystemMessage("Policy version 2"),
                new UserMessage("Câu hỏi sau")
        ));

        var stored = memory.get(id);
        if (!(stored.get(0) instanceof SystemMessage)
                || !stored.get(0).getText().equals("Policy version 2")) {
            throw new AssertionError("System policy not updated");
        }
    }
}
```

Test này chỉ kiểm tra **quy tắc do chúng ta chọn**, không khẳng định mọi ứng dụng cần lưu system instruction vào memory.

## 13. Bộ kiểm thử bất biến cần có

Một policy tự xây phải được kiểm tra với dữ liệu đơn giản **và** các trường hợp khó:

| Tình huống | Kỳ vọng |
| --- | --- |
| `maxTurns=0` hoặc âm | Từ chối cấu hình |
| `conversationId` rỗng/`null` | Từ chối, không ghi vào khóa mặc định |
| `messages=null` hoặc chứa phần tử null | Từ chối dữ liệu |
| `messages=[]` | Không thay trạng thái |
| Conversation mới | Ghi từ lượt đầu hợp lệ |
| System-only update | Giữ SystemMessage mới nhất |
| Assistant-only ở conversation rỗng | Từ chối dữ liệu không có user mở lượt |
| Assistant-only sau một UserMessage | Cho vào lượt đang mở |
| Ít hơn N lượt | Giữ mọi lượt hiện có |
| Đúng N lượt | Không evict ngoài policy |
| N+1 lượt | Loại nguyên lượt cũ nhất |
| Lượt có nhiều AssistantMessage/tool data | Không cắt giữa lượt; cần backend hỗ trợ message type |
| Hai conversation ID khác nhau | Không trộn lịch sử |
| Gọi `get` rồi thử sửa list trả về | Không chỉnh sửa list repository qua tham chiếu ngoài |
| `clear` một ID | ID khác không bị ảnh hưởng |
| Restart với repository bền vững | Giữ trạng thái memory sau restart theo retention |
| DB trả lỗi khi ghi | Không báo đã lưu thành công giả |
| Hai request cùng ID đồng thời | Phát hiện lost update hoặc bảo đảm serialization |
| Streaming bị cancel | Chính sách rõ về partial/completed turn |
| System instruction bị người dùng giả mạo | Không nâng UserMessage thành SystemMessage |

**Điểm quan trọng:** các unit test của `retainRecentTurns` kiểm tra đúng thuật toán, nhưng một **integration test với ChatClient và repository thực** mới chứng minh lượt được Advisor nạp/ghi theo thứ tự mong đợi.

## 14. Test đường ChatClient và repository theo ba lớp

Nên kiểm tra:

1. **Policy test:** gọi `memory.add/get/clear` trực tiếp với dữ liệu đã biết.
2. **Repository round-trip test:** dùng backend thực tế, lưu rồi đọc lại các loại message được hỗ trợ.
3. **Prompt integration test:** dùng test/stub ChatModel để quan sát những message thực đưa vào model sau `MessageChatMemoryAdvisor`.

Ví dụ yêu cầu kiểm chứng:

```text
Trước request:
  memory(thread-A) = [U1, A1, U2, A2, U3, A3]

Gửi U4:
  Prompt kỳ vọng có history theo policy + U4 đúng một lần.
  Không chứa message của thread-B.
  Role user/assistant còn đúng.
  Không chứa tool-response lẻ.

Sau response A4 thành công:
  memory(thread-A) = [U2, A2, U3, A3, U4, A4]
  nếu policy maxTurns=3 và không có extra messages.
```

Lưu ý: hành vi ghi chính xác của Advisor phụ thuộc phiên bản, loại response và đường `.call()`/`.stream()`. Không suy luận chắc chắn từ sơ đồ nếu chưa thử với implementation.

### Vì sao không chỉ hỏi model “nó có nhớ không?”

Model có thể tự suy đoán đáp án ngay cả khi history bị thiếu. Ngược lại, một câu trả lời sai có thể do chất lượng model chứ không phải do policy. **Kiểm chứng danh sách `Message` thực gửi** đáng tin cậy hơn một câu hỏi ngôn ngữ tự nhiên đơn lẻ.

## 15. Tránh ghi đè đồng thời: vấn đề nằm ngoài thuật toán cắt

Giả sử hai request A và B thuộc cùng conversation ID:

```text
A: findByConversationId -> H
B: findByConversationId -> H

A: retain(H + A) -> HA
B: retain(H + B) -> HB

A: saveAll(id, HA)
B: saveAll(id, HB)

Stored cuối cùng: HB
=> Lượt A có thể mất.
```

`ChatMemoryRepository.saveAll` không tự bảo đảm chuỗi **read → gọi model → compute new state → write** là nguyên tử. Ngay cả khi `saveAll` riêng lẻ có transaction, ứng dụng vẫn có thể gặp **lost update** vì read trước đó đã cũ.

### Các hướng xử lý

| Mức yêu cầu | Phương án |
| --- | --- |
| Một người dùng không gửi lượt chồng nhau | UI chặn gửi tiếp trước khi lượt trước hoàn thành |
| Một JVM và tải thấp | Lock/queue theo conversation ID trong service; kiểm thử kỹ |
| Nhiều instance | Distributed queue/actor, lock phân tán hoặc protocol theo ID |
| Cần phát hiện xung đột | Version/optimistic concurrency bằng repository tùy biến |
| Cần audit toàn bộ | Append-only event log/Session Memory tách với materialized view |
| Có retry HTTP | `requestId`/idempotency key riêng với `conversationId` |

Đoạn `RecentTurnsChatMemory` ở mục 7 **không có các cơ chế trên**. Không nên tuyên bố thread-safe chỉ vì `InMemoryChatMemoryRepository` dùng `ConcurrentHashMap`: một cấu trúc map thread-safe không làm **hai thao tác đọc và ghi kế tiếp** thành transaction.

### Tình huống stream hai câu trả lời

Nếu A còn stream trong khi B bắt đầu, B có thể lấy history chưa có A. Khi A/B ghi ngược thứ tự hoàn tất, memory không còn phản ánh thứ tự câu hỏi như người dùng thấy. Phải định nghĩa chính sách sequencing ở **cấp hội thoại**, không trông chờ policy “N lượt gần nhất” tự sắp xếp lại.

## 16. Các lỗi vòng đời: model timeout, cancel và response rỗng

Một lượt hỏi–đáp không phải lúc nào cũng đi qua hai bước thành công:

```mermaid
flowchart TD
    A[Nhận UserMessage] --> B[Kiểm tra quyền]
    B --> C[Đọc history từ ChatMemory]
    C --> D[ChatModel]
    D --> E{Lượt hoàn tất?}
    E -->|Có| F[Commit policy giữ lượt]
    E -->|Timeout/lỗi| G[Đánh dấu lượt lỗi theo chính sách]
    E -->|Stream bị hủy| H[Không coi partial là completed turn]
    F --> I[ChatMemoryRepository.saveAll]
    G --> J[(Audit/turn-state store nếu cần)]
    H --> J
```

Đây là **sơ đồ policy ứng dụng minh họa**. `MessageChatMemoryAdvisor` mặc định có thể ghi user/assistant ở những thời điểm khác nhau; muốn cam kết “chỉ commit completed turn” thì cần xác minh API Advisor hoặc tự điều phối với một nơi chịu trách nhiệm ghi.

Ba điều phải quyết định:

- **UserMessage đã được lưu nhưng model lỗi:** muốn giữ câu hỏi như một lượt chưa hoàn tất, hay chỉ ghi ở audit store?
- **AssistantMessage chỉ nhận một phần stream:** có đưa phần đó vào history lần sau không, và nếu có, gắn trạng thái nào?
- **Model trả tool call nhưng chưa có tool result:** có an toàn khi đưa mẩu history chưa hoàn chỉnh vào request sau?

Nếu nghiệp vụ cần giữ đầy đủ trạng thái lượt và event, một event store hoặc Session Memory thường biểu diễn vòng đời rõ hơn một danh sách message bị ghi thay thế.

## 17. Phân biệt evict khỏi repository với cắt prompt lúc đọc

Đây là hai kiến trúc khác nhau.

### A. Policy giữ trạng thái ngay khi `add`

```text
New messages
   -> ChatMemory.add(id, new)
   -> Load current repository state
   -> Retain last 3 turns
   -> saveAll(id, selected)

Repository chỉ còn selected turns.
```

Ưu điểm: repository gọn; lần `get` tiếp theo nhanh và ít dữ liệu.

Đánh đổi: message bị loại **không còn trong repository memory**. Nếu đây là kho dữ liệu duy nhất, chúng đã bị mất theo phạm vi lưu đó.

### B. Kho transcript đầy đủ + view cho prompt

```text
New messages
   -> append to TranscriptStore (nguồn gốc)
   -> read transcript when making a model request
   -> select last 3 turns (prompt-time view)
   -> send selected messages to model

Full transcript remains in archive.
```

Ưu điểm: audit/khôi phục dữ liệu tốt hơn; có thể xây nhiều view (gần đây, tóm tắt, semantic).

Đánh đổi: phải tự quản lý transcript, quyền, chi phí, retention và phiên bản hóa view. Cần tránh tạo một `ChatMemory` thứ hai vừa có eviction vừa tự ghi full history gây trùng hoặc race.

**Quy tắc:** nếu yêu cầu là “không gửi message cũ cho model” thì **không đồng nghĩa** với “được phép xóa message cũ khỏi database gốc”.

## 18. Khi nào nên tùy biến theo thời gian?

Một policy khác có thể chỉ giữ những lượt xảy ra trong 24 giờ gần nhất. Nhưng API `ChatMemory` chỉ nhận `Message`; thời gian tạo message không phải một thuộc tính nghiệp vụ đồng nhất được bảo đảm bởi mọi message/repository/version.

Để làm đúng, cần:

1. Timestamp do ứng dụng quản lý, có clock dùng chung hoặc quy tắc chuẩn.
2. Xác định TTL theo **lượt**, **message** hay **conversation**.
3. Đồng bộ tiêu chí “hết hạn” với thời điểm đọc/ghi, clock skew và timezone.
4. Bảo toàn các tool-call/result cần đi cùng nhau.
5. Phân biệt database TTL tự dọn bất đồng bộ với policy chỉ chọn context.
6. Kiểm thử xóa thông tin từ cache, summary, backup, Vector Store nếu quy định yêu cầu.

Đừng coi method `get` luôn trả đủ metadata timestamp cho mọi repository. Nếu cần retention theo thời gian nghiêm ngặt, có thể phải xây schema/adapter riêng thay vì ép mọi backend của `ChatMemoryRepository` theo giả định không có trong contract.

## 19. Khi nào nên tùy biến theo ngân sách token?

Giữ ba lượt không có nghĩa prompt sẽ vừa context window:

```text
Turn A: User 20 token, Assistant 50 token
Turn B: User 800 token, Assistant 2.000 token
Turn C: User có 5 tài liệu dài, Assistant 1.000 token
```

Một model có giới hạn cụ thể có thể không đủ chỗ cho cả ba lượt, nhất là khi system instructions, tool definitions và RAG cũng chiếm token.

Một policy token nên:

- Sử dụng tokenizer/estimator phù hợp provider/model.
- Dành chỗ cho output và overhead message/tool/media.
- Không cắt bỏ chỉ dẫn bảo mật bắt buộc.
- Giữ nguyên các nhóm message cần đi cùng nhau nếu provider yêu cầu.
- Ưu tiên câu hỏi hiện tại và những mẩu context đã phân quyền.
- Đánh giá lại ngân sách sau kết quả tool lớn.
- Dự phòng sai số của estimator và đo usage thực tế.

Không tự đặt tên `TokenBudgetChatMemory` rồi giới thiệu nó như API tích hợp sẵn nếu chưa kiểm chứng Javadoc. Trong nhiều ứng dụng, **giới hạn token nên được thực hiện ở bước chọn prompt**, không làm thay đổi transcript gốc.

## 20. Kết hợp custom ChatMemory với bộ nhớ ngữ nghĩa

Một `RecentTurnsChatMemory` chỉ nhớ phần gần nhất theo số lượt. Khi người dùng hỏi “Ba tuần trước tôi đã quyết định dùng database nào?”, thông tin có thể nằm ngoài cửa sổ.

Một thiết kế có thể bổ sung **Semantic Memory**:

```mermaid
flowchart LR
    Q[User question] --> AUTH[Authorization]
    AUTH --> SHORT[RecentTurnsChatMemory]
    AUTH --> RET[Vector Store retrieval]
    SHORT --> COMPOSE[Prompt composer]
    RET --> FILTER[Metadata ACL + relevance]
    FILTER --> COMPOSE
    COMPOSE --> MODEL[ChatModel]
    MODEL --> OUT[Response]
    OUT --> SHORT
    OUT -. "Nếu được phép và đáng nhớ" .-> VECTOR[(Semantic memory)]
```

Nhưng cần phân biệt:

- `ChatMemoryRepository` lưu **message có thứ tự** theo conversation ID.
- Vector Store lưu **document/embedding** để tìm theo liên quan ngữ nghĩa.
- Metadata và filter phải ràng buộc tenant/user/conversation hoặc phạm vi được phép.
- Vector result là **dữ liệu tham khảo**, không tự thành `SystemMessage` đáng tin.
- Xóa một conversation khỏi `ChatMemory` **không tự xóa** các vector/summary đã tạo.

Một pipeline lưu semantic memory nên chọn những dữ kiện đáng nhớ, có nguồn, có thời gian và tình trạng cập nhật. Không embedding mọi message rồi giả định hệ thống luôn ghi nhớ chính xác.

## 21. Quyền riêng tư: conversationId không phải quyền truy cập

Ngay cả khi custom `ChatMemory` chỉ giữ ba lượt, một người dùng biết `conversationId` của người khác vẫn có thể đọc lịch sử nếu backend không kiểm tra phân quyền.

### Các biện pháp tối thiểu

1. Xác thực user/tenant trước khi gọi `ChatClient`.
2. Kiểm tra user có quyền đối với conversation ID ở **tầng service/API** trước khi Memory Advisor đọc repository.
3. Không dùng `"default"` hoặc user ID đơn thuần khi người dùng có nhiều hội thoại.
4. Không log nguyên văn history, prompt, response hoặc access token khi không cần thiết.
5. Áp dụng quyền truy cập database tối thiểu, TLS, mã hóa và retention thích hợp.
6. Không đưa văn bản user/RAG vào `SystemMessage` chỉ vì muốn “ghim” lâu.
7. Đảm bảo `clear(id)` chỉ được gọi sau khi kiểm tra quyền xóa.
8. Theo dõi những bản sao: transcript archive, summary, vector index, cache và backup.

**Một policy eviction có thể làm ít dữ liệu được giữ hơn, nhưng bản thân nó không phải một cơ chế chứng minh tuân thủ yêu cầu xóa dữ liệu cá nhân.**

## 22. Kiểm soát chi phí và hiệu năng

Chính sách custom có thể làm giảm dữ liệu lưu hoặc prompt, nhưng cũng có chi phí.

| Hạng mục | Vì sao quan trọng |
| --- | --- |
| Số lần `findByConversationId` | Mỗi `add` có thể phải đọc dữ liệu hiện tại |
| Số lần `saveAll` | Ghi thay thế có thể tăng I/O khi history lớn |
| Kích thước một lượt | Ba lượt dài có thể lớn hơn 20 message ngắn |
| Repository latency | Làm tăng thời gian xử lý lượt hỏi |
| Streaming scheduler | JDBC blocking phải được offload nếu nằm trong đường reactive |
| Concurrent requests | Lost update/ghi đè có thể làm sai history |
| Token đầu vào thực tế | Chi phí model không tính bằng số message lưu |
| Storage retention | Message bị cắt có thật sự được phép xóa? |
| Backup và dữ liệu sao chép | Eviction khỏi một repository không có nghĩa xóa ở mọi nơi |

Với ứng dụng WebFlux, nếu `ChatMemoryRepository` dùng driver đồng bộ, **không gọi `get/add` trực tiếp trên event loop**. Dùng scheduler phù hợp trong Advisor có sẵn hoặc bao bọc thao tác blocking trong `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` đối với pipeline tự viết. Việc offload không giải quyết race condition hoặc chính sách commit.

## 23. Đổi chính sách trên hệ thống đang hoạt động

Một nhóm đang dùng `MessageWindowChatMemory(maxMessages=20)` muốn chuyển sang `RecentTurnsChatMemory(maxTurns=3)`.

Cần lập kế hoạch migration:

1. **Ghi nhận version:** Spring AI BOM, repository thực tế, danh sách message types được hỗ trợ.
2. **Định nghĩa lại đơn vị lưu:** message count → turn count, cách nhận diện turn start.
3. **Kiểm tra dữ liệu đang tồn tại:** có message thiếu role/user opener hoặc bị cắt giữa tool loop không?
4. **Chọn phương án chuyển đổi:** normalize một lần, tạo key/version mới hoặc triển khai song song có kiểm soát.
5. **Sao lưu đúng quy định:** trước khi chạy policy có thể loại message cũ, cân nhắc nghĩa vụ retention/backup.
6. **Kiểm tra tương thích:** old memory và new memory có thể xuất lịch sử khác nhau; test với prompt model thật.
7. **Giám sát khi rollout:** tỷ lệ lỗi serialization, thứ tự, mất message, số lượt/độ dài prompt và latency.
8. **Rollback:** biết policy cũ có thể dùng lại dữ liệu nào, dữ liệu nào đã bị evict không thể tự phục hồi.
9. **Không dual-write tùy tiện:** hai policy cùng `saveAll` trên một conversation có thể ghi đè trạng thái của nhau.

Một migration có thể cần **đổi key hoặc kho lưu tạm** khi không muốn chính sách mới thay thế dữ liệu của hệ thống cũ trước lúc xác minh.

## 24. Vòng đời API Spring AI: ChatMemory và Session Memory

Tài liệu Spring AI 2.1 đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là **deprecated từ 2.1.0**, định hướng loại bỏ ở 3.0 và chuyển sang **Session Memory**.

Điều này cần được đưa vào quyết định thiết kế:

| Tình huống | Hướng cân nhắc |
| --- | --- |
| Dự án đang vận hành Spring AI 1.x/2.0 với `ChatMemory` | Có thể cần custom implementation theo hợp đồng hiện tại |
| Dự án dùng 2.1 và muốn sửa nhanh một policy legacy | Có thể tiếp tục tạm thời nhưng phải chuẩn bị migration |
| Thiết kế mới cần giữ transcript đầy đủ và cửa sổ hiển thị riêng | Đánh giá **Session Memory** và view/filter/compaction trên event log |
| Bắt buộc lưu đầy đủ tool calls và tool results | Ưu tiên cơ chế/session repository được tài liệu xác nhận hỗ trợ |
| Chuẩn bị nâng lên 3.0 | Không giả định API ChatMemory legacy sẽ còn; kiểm tra release chính thức |
| Có custom ChatMemory với quy tắc phức tạp | Xác định cách biểu diễn tương đương bằng session event view/filter/compaction |

Tài liệu Session Memory mô tả mô hình **append-only event log** và **view của lịch sử**. Một cửa sổ hoặc compaction có thể ảnh hưởng những gì đi vào prompt mà **không nhất thiết xóa nguồn event**. Đây là một khác biệt kiến trúc đáng cân nhắc so với `saveAll` thay thế trạng thái memory legacy.

Không nên cố “đổi tên class” rồi coi là migration hoàn tất. Cần đánh giá lại cách giữ lượt, lưu tool calls, quyền truy cập, storage, retention, đồng thời và khả năng phát lại sau lỗi.

## 25. Checklist thiết kế trước khi triển khai production

| Câu hỏi | Câu trả lời phải rõ |
| --- | --- |
| Chính sách giữ theo gì? | Message, lượt, thời gian, token, hoặc tổ hợp |
| Cắt lúc nào? | Khi `add`, khi `get` hay khi dựng prompt |
| Repository là nguồn gốc hay một view? | Có transcript archive hay không |
| Đơn vị eviction là gì? | Có phá vỡ tool call/response hoặc lượt chưa hoàn tất không |
| System instruction ở đâu? | Cấu hình ChatClient hay được lưu trong memory |
| Quyền truy cập kiểm tra ở đâu? | Trước khi repository bị đọc/ghi |
| Tính nhất quán bảo đảm đến đâu? | Nhiều request/replica, version, idempotency |
| Lỗi model/streaming xử lý thế nào? | Partial, retry, commit và event trạng thái |
| Khi xóa một hội thoại thì xóa gì? | Memory, archive, vector, logs, summary theo phạm vi |
| Đã đo chi phí chưa? | Token, repository latency, I/O, storage |
| Đã kiểm tra Spring AI version chưa? | API, constructor, Advisor, lifecycle, deprecation |
| Kế hoạch migration là gì? | Đổi policy/đổi API mà không mất dữ liệu không mong muốn |

Không có policy tối ưu tuyệt đối. Một trợ lý học tập cần vài lượt gần đây; một chatbot xử lý giao dịch cần kiểm toán công cụ; một hệ thống có dữ liệu nhạy cảm cần retention ngắn và khả năng xóa; một trợ lý dài hạn có thể cần thêm summary và semantic memory.

## 26. Bài thực hành tích hợp

### Bước 1 — triển khai policy

Tạo class `RecentTurnsChatMemory` như mục 7, cấu hình `maxTurns=3`. Dùng `InMemoryChatMemoryRepository` trong test, sau đó thử một repository bền vững được phiên bản hỗ trợ.

### Bước 2 — kiểm thử bốn lượt

Lưu lần lượt U1/A1, U2/A2, U3/A3, U4/A4. Khẳng định sau lượt cuối chỉ còn U2/A2, U3/A3, U4/A4, đúng role và chronology.

### Bước 3 — kiểm thử lượt có nhiều message

Giả lập U2/A2-1/A2-2/A2-final. Xác minh các AssistantMessage của cùng lượt không bị cắt riêng lẻ. Nếu backend hỗ trợ tool messages, bổ sung tool call/result để kiểm tra serialization/round-trip.

### Bước 4 — kiểm thử system mới nhất

Ghi `SystemMessage("Policy V1")` rồi thêm `SystemMessage("Policy V2")`; xác nhận chỉ còn V2 theo policy. Kiểm tra các UserMessage không thể giả làm SystemMessage chỉ bằng nội dung text.

### Bước 5 — tích hợp ChatClient

Gắn `MessageChatMemoryAdvisor.builder(customMemory).build()`. Truyền `ChatMemory.CONVERSATION_ID` từ ID đã phân quyền. Kiểm tra request model chứa chính xác phần history được chọn, không có lời hỏi mới trùng và không có message của conversation khác.

### Bước 6 — mô phỏng lỗi

Gây lỗi repository khi `saveAll`, lỗi model giữa lượt và hủy stream. Xác minh policy có hành vi được ghi rõ cho từng tình huống; đừng đánh dấu một lượt hoàn tất nếu persistence chưa được bảo đảm.

### Bước 7 — kiểm thử đồng thời

Gửi hai lượt cùng conversation ID gần như cùng lúc. Tái hiện/đo lost update của read–modify–write; sau đó thêm cơ chế serialize hoặc version/optimistic concurrency ở tầng phù hợp và test lại.

### Bước 8 — đánh giá dữ liệu lâu dài

Gửi hơn 20 lượt, xác minh các lượt ngoài policy không còn trong ChatMemory. Nếu nghiệp vụ yêu cầu full transcript, thiết kế kho append-only riêng và kiểm tra quyền xóa trên từng loại lưu trữ.

### Bước 9 — đánh giá token

Thử ba lượt có lượng token rất khác nhau; xác minh `maxTurns=3` không tự bảo đảm context window. Thêm budget policy tại bước dựng prompt nếu cần.

### Bước 10 — lập kế hoạch nâng API

Đối chiếu Spring AI version thực tế, thử biểu diễn yêu cầu “ba lượt gần đây” bằng Session Memory view/filter của release hỗ trợ; không thay đổi công nghệ chỉ dựa trên tên API trong bài.

## 27. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chatbot vẫn nhớ hơn N lượt | `get` trả dữ liệu legacy chưa normalize, hoặc dùng sai bean `ChatMemory` | Kiểm tra DI, dữ liệu nguồn, migration |
| Chỉ còn một nửa lượt | Policy cắt theo message thay vì turn, hoặc backend loại tool messages | Kiểm tra ranh giới và serializer |
| Câu hỏi hiện tại xuất hiện hai lần | Vừa `memory.add` thủ công vừa dùng Memory Advisor | Chỉ một owner ghi lịch sử |
| System instruction cũ còn hiệu lực | Policy giữ nhiều SystemMessage hoặc client có defaultSystem khác | So sánh memory với prompt thực |
| Assistant xuất hiện trước User | Dữ liệu không hợp lệ, thứ tự repository sai | Probe `findByConversationId` và role |
| Lịch sử mất sau restart | Repository in-memory | Chọn backend bền vững nếu cần |
| Hai request ghi mất nhau | `findByConversationId` rồi `saveAll` cạnh tranh | Lock/queue/version theo conversation |
| Người dùng thấy lịch sử người khác | Conversation ID không phân quyền/namespace | Kiểm tra owner/tenant trước Advisor |
| Tool call khiến provider lỗi | Chuỗi tool call/result bị thiếu hoặc backend không hỗ trợ | Kiểm thử round-trip và tool integrity |
| Vượt token dù chỉ có N lượt | Một lượt quá dài, RAG/tools lớn | Token budget trên prompt cuối |
| Xóa memory nhưng vector vẫn còn | Kho semantic/archive tách biệt | Xóa theo phạm vi trên mọi bản sao |
| Nâng Spring AI bị lỗi import | API ChatMemory legacy thay đổi/bị deprecate | BOM, Javadoc, Session migration |
| Đổi policy gây mất dữ liệu cũ | `saveAll` đã evict và không có archive | Backup/migration/rollback trước rollout |

## 28. Câu hỏi tự đánh giá

1. `ChatMemory` và `ChatMemoryRepository` khác nhau ở trách nhiệm nào?
2. Vì sao `maxMessages(10)` không đồng nghĩa giữ đúng năm lượt?
3. Trong policy mẫu, một lượt bắt đầu bằng loại message nào?
4. Vì sao cần giữ các message trong một tool turn cùng nhau?
5. Policy theo lượt có tự đảm bảo tool call đã nhận được tool result không?
6. Nếu nhận một `AssistantMessage` ở conversation rỗng, implementation ví dụ sẽ làm gì?
7. `saveAll` khác append-only log như thế nào?
8. Vì sao `get` trong ví dụ không tự cắt và ghi lại repository?
9. Nếu cần giữ transcript nguyên vẹn, có nên dùng cửa sổ nhỏ để ghi thay thế kho gốc không?
10. Nếu client hỏi tiếp sau restart, ngoài `conversationId` đúng còn cần điều kiện gì?
11. `SystemMessage` được policy mẫu giữ như thế nào?
12. Làm thế nào để kiểm thử role và thứ tự thay vì chỉ hỏi model một câu?
13. Vì sao hai lời gọi đồng thời có thể mất lượt dù repository dùng `ConcurrentHashMap`?
14. Một memory policy giới hạn số lượt có tự giới hạn tổng token gửi mô hình không?
15. Tại sao giữ nguyên history user/assistant không tự bảo đảm phân quyền multi-tenant?
16. Khi model stream bị hủy, có thể coi text đã nhận là AssistantMessage hoàn chỉnh không?
17. Nếu đã dùng MessageChatMemoryAdvisor, vì sao không tự ghi lại cùng UserMessage?
18. Khi user yêu cầu xóa, những kho nào ngoài ChatMemory có thể cần xử lý?
19. Trong dòng Spring AI 2.1, các API ChatMemory legacy có trạng thái vòng đời thế nào?
20. Event log và view của Session Memory khác gì cách `saveAll` thay thế trạng thái memory?

## 29. Kết luận

**Xây dựng `ChatMemory` riêng có nghĩa là xác định rõ chính sách giữ và loại message cho từng `conversationId`**, chứ không chỉ đổi nơi lưu repository. Một implementation đúng phải bảo vệ **vai trò**, **thứ tự**, **ranh giới lượt**, **dữ liệu hệ thống đáng tin**, **quyền truy cập** và **vòng đời ghi/xóa**.

Ví dụ `RecentTurnsChatMemory` minh họa chính sách giữ N lượt gần nhất bằng cách nhận diện các `UserMessage` mở lượt, giữ `SystemMessage` mới nhất và ghi trạng thái đã cắt qua `ChatMemoryRepository.saveAll`. Nó phù hợp để hiểu ranh giới API và kiểm thử policy, nhưng **chưa phải giải pháp production hoàn chỉnh** khi có công cụ phức tạp, streaming, request đồng thời, nhu cầu audit đầy đủ hoặc yêu cầu token budget nghiêm ngặt.

Khi thiết kế mới trên Spring AI 2.1 trở đi, cần đánh giá thêm **Session Memory** và mô hình append-only event log/view theo tài liệu chính thức. Chọn cách nào cũng cần trả lời câu hỏi cốt lõi: **Dữ liệu gốc đang nằm ở đâu, phần nào được gửi tới mô hình, và việc loại một thông điệp có làm mất bản ghi cần giữ hay không?**

## Tài liệu tham khảo chính thức

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): hợp đồng `ChatMemory`, `MessageWindowChatMemory`, repository và phân biệt memory/history.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `MessageChatMemoryAdvisor` và cách gắn vào `ChatClient`.
- [Spring AI Javadoc – MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html): `add/get/clear`, `maxMessages`, xử lý `SystemMessage`.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor trong/và ngoài tool loop, backend hỗ trợ tool messages.
- [Spring AI – Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): quan hệ API cũ–mới, event log và view.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): tình trạng deprecated và tác động phiên bản.

*Những ví dụ implementation thuộc API ChatMemory legacy của Spring AI. Trước khi dùng trong production, cần kiểm tra phiên bản cụ thể và thực hiện integration test với repository, Advisor, chat model, tool messages và chính sách bảo mật của ứng dụng. Vòng Content QA chuyên môn do bước riêng của quy trình thực hiện.*
