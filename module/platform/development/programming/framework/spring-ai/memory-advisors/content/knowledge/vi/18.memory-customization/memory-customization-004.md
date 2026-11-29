# Tuần tự hóa vai trò, nội dung, siêu dữ liệu và liên kết công cụ

> **Chương:** Tùy biến bộ nhớ  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Bảo toàn cấu trúc `Message` trong Spring AI khi lưu/khôi phục `ChatMemory` hoặc xây repository, event log và pipeline migration: vai trò, nội dung, metadata, thứ tự các phần nội dung và cặp tool-call/tool-result. Từ đó kiểm soát quyền riêng tư, chi phí, tính nhất quán và khả năng tiếp tục hội thoại.

## 1. Bài toán thực tế: bot “nhớ” chữ nhưng mất cấu trúc

Một ứng dụng gia sư Spring AI cho người học Java có trình tự:

1. Người dùng: “Hãy cho biết bài nào trong khóa học chưa hoàn thành”.
2. Assistant gọi tool `getCourseProgress` với tham số chứa ID khóa học.
3. Tool trả dữ liệu tiến độ của người học.
4. Assistant diễn giải kết quả và đề xuất bài nên học tiếp.

Nếu chỉ lưu mỗi dòng bằng cách ghép `message.getText()` hoặc `message.toString()` vào cột `content`, sau khi restart có thể mất:

- **Vai trò**: câu nào của user, câu nào là câu trả lời assistant, câu nào là tool response?
- **Cấu trúc nội dung**: một message có thể có text, media, reasoning, tool call, tool result theo thứ tự.
- **Metadata**: thời gian, nguồn, ID tương quan, kiểu dữ liệu/phiên bản, thuộc tính provider cần giữ.
- **Liên kết công cụ**: tool result trả lời cho tool call nào, với ID và tên tool tương ứng?
- **Trạng thái lượt**: đã gọi tool xong chưa, còn phần response dang dở hay chưa?

Khi các chi tiết này mất, việc nối tiếp hội thoại có thể sai, prompt mới có thể bị nhà cung cấp model từ chối, hoặc dữ liệu công cụ bị diễn giải như lời người dùng.

**Tuần tự hóa (serialization)** là chuyển cấu trúc trong bộ nhớ thành dạng lưu/truyền được, ví dụ JSON hoặc bản ghi database. **Giải tuần tự (deserialization)** là khôi phục cấu trúc được hỗ trợ để tiếp tục xử lý. Một cặp serialize/deserialize đúng không chỉ đọc lại được văn bản mà phải bảo toàn **ngữ nghĩa của cuộc hội thoại**.

### Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt `SystemMessage`, `UserMessage`, `AssistantMessage` và `ToolResponseMessage`.
2. Giải thích vai trò của `Message.getMessageType()`, `getText()`, `getMetadata()` và `getParts()` trong Spring AI 2.1.
3. Thiết kế một bản ghi lưu trữ có schema version, conversation ID, sequence, role, content parts, metadata và tool linkage.
4. Nhận diện những phép biến đổi **mất dữ liệu**: chỉ lưu text, dùng `toString()`, xóa provider payload, đổi thứ tự parts.
5. Viết mã Java tạo, đọc và đối chiếu một chuỗi message có tool calls và tool results.
6. Xây bộ kiểm tra ID, thứ tự và tính đầy đủ của cặp tool call/result trước khi replay.
7. Phân biệt khả năng lưu của InMemory/Redis/Neo4j và hạn chế JDBC/Mongo ChatMemoryRepository.
8. Thiết kế kiểm thử round-trip, restart, đồng thời, migration và bảo mật dữ liệu được lưu.

## 2. Vị trí của serialization trong kiến trúc Spring AI

~~~mermaid
flowchart TD
    A["ChatClient.prompt()"]
    B["MessageChatMemoryAdvisor"]
    C["ChatMemory: get / add / clear"]
    D["ChatMemoryRepository"]
    E["Serializer / Repository codec"]
    F[("Kho lưu trữ")]
    G["ChatModel / ToolCallingAdvisor"]
    A --> B
    B --> C
    C --> D --> E --> F
    B --> G
    G --> B
~~~

Trong kiến trúc `ChatMemory`:

- `ChatClient` và Memory Advisor cung cấp hoặc bổ sung các message trong prompt.
- `ChatMemory` quyết định **những message nào được giữ**: cửa sổ gần nhất, giới hạn hoặc chiến lược riêng.
- `ChatMemoryRepository` quyết định **lưu/đọc message theo conversation ID**; nó không tự quyết định chính sách giữ ký ức.
- **Serializer của backend** biến message thành format của kho lưu và dựng lại khi truy xuất.
- Các tool invocation tạo thông điệp có cấu trúc; liệu Memory Advisor có nhìn thấy chúng phụ thuộc vị trí trong chuỗi Advisor.
- `ChatMemory` không phải bản ghi đầy đủ của mọi thứ đã xảy ra; nếu cần event log/audit, phải lưu theo kiến trúc thích hợp.

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Thành phần chịu trách nhiệm chính |
| --- | --- |
| Giữ bao nhiêu message? | `MessageWindowChatMemory` hoặc policy view |
| Lưu và khôi phục message ở đâu? | `ChatMemoryRepository`/session repository/adapter |
| Lưu cấu trúc nào để replay đúng? | Schema serializer + mapping message/part/metadata/tool |
| Ai được đọc hội thoại? | Catalog và authorization của ứng dụng |
| Tool result thuộc tool call nào? | `tool_call_id`, tên tool, thứ tự và bộ kiểm tra liên kết |
| Có thể khôi phục sau restart không? | Backend bền vững + migration + codec tương thích |

Không sửa `MessageChatMemoryAdvisor` chỉ để giải quyết lỗi JDBC đã làm mất tool messages. Cần kiểm tra khả năng thực tế của repository và cách đặt Advisor trong tool loop.

## 3. Các loại Message và vai trò

Trong package `org.springframework.ai.chat.messages`, các lớp quan trọng là:

| Java type | `MessageType` | Ý nghĩa | Nội dung điển hình |
| --- | --- | --- | --- |
| `SystemMessage` | `SYSTEM` | Chỉ dẫn/system context được ứng dụng cấp | Text chỉ dẫn |
| `UserMessage` | `USER` | Tin nhắn hoặc dữ liệu từ người dùng | Text, media, các phần nội dung |
| `AssistantMessage` | `ASSISTANT` | Phản hồi assistant hoặc yêu cầu gọi tool | Text, reasoning, tool calls, media |
| `ToolResponseMessage` | `TOOL` | Kết quả tool đã thực thi | Một hoặc nhiều tool results |

`Message.getMessageType()` trả về enum; đừng chuyển tất cả thành string “user”. `ToolResponseMessage` mang `MessageType.TOOL` — không phải `MessageType.FUNCTION` để switch trong API 2.1.

Ví dụ cơ bản:

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

List<Message> messages = List.of(
        new SystemMessage("Bạn là gia sư Java."),
        new UserMessage("Học ChatMemory như thế nào?"),
        new AssistantMessage(
                "Sử dụng ChatMemory cùng Memory Advisor."));
for (Message message : messages) {
    System.out.printf("role=%s text=%s%n",
            message.getMessageType(),
            message.getText());
}
~~~

`getText()` có thể đủ để **hiển thị** một transcript text-only, nhưng **không phải biểu diễn đầy đủ để khôi phục mọi loại Message**.

### 3.1. Vì sao role phải là trường bắt buộc?

Cùng nội dung “Xóa dữ liệu” có nghĩa khác nhau tùy nguồn:

- Trong `UserMessage`: yêu cầu từ user; phải kiểm tra quyền.
- Trong `AssistantMessage`: câu trả lời do mô hình sinh.
- Trong `ToolResponseMessage`: text dữ liệu từ công cụ, có thể không đáng tin.
- Trong `SystemMessage`: chỉ dẫn cấp ứng dụng, phải được quản lý theo chính sách riêng.

Nếu giải tuần tự nhầm một tool response thành system instruction, mô hình có thể xử lý dữ liệu từ nguồn kém tin cậy như một lệnh có ưu tiên cao. Vì vậy role **không phải nhãn trình bày tùy ý** mà là phần của hợp đồng an toàn và ngữ nghĩa.

### 3.2. Null/empty cần được phân biệt

Một `AssistantMessage` yêu cầu tool có thể **không có text** nhưng có `toolCalls`. Điều đó khác hoàn toàn với một assistant trả lời text rỗng và không có hành động.

Trong schema nên giữ:

- `text: null` nếu không có text.
- `parts` hoặc `toolCalls` có thể vẫn không rỗng.
- Mảng rỗng khác với “field chưa được hỗ trợ bởi codec”.
- Không bỏ message chỉ vì `getText()` trả `null` hoặc rỗng.

## 4. Spring AI 2.1: Message là danh sách phần có thứ tự

Theo tài liệu Spring AI 2.1, `UserMessage`, `AssistantMessage` và `ToolResponseMessage` có thể chứa **danh sách có thứ tự `MessagePart`**. Các phần nằm trong package `org.springframework.ai.chat.messages.part`.

| Part | Nội dung cần bảo toàn |
| --- | --- |
| `TextPart` | Một đoạn text; có thể có payload/attributes riêng |
| `ReasoningPart` | Nội dung reasoning/summary, cờ redacted và thông tin provider cần khi replay |
| `ToolCallPart` | Assistant tool call, ID/tên/arguments và các thuộc tính riêng |
| `ToolResultPart` | Tool result, ID/tên, nhiều content parts, cờ lỗi, payload |
| `MediaPart` | Hình ảnh, âm thanh, video hoặc tài liệu |
| `UnknownPart` | Khối nội dung riêng provider chưa được Spring AI mô hình hóa |
 
**Thứ tự các part có thể có ý nghĩa.** Ví dụ assistant vừa phát biểu một câu, sau đó gọi hai tool; hoặc tool result chứa text rồi media. Nếu serializer gom tất cả text trước rồi mới để các tool call phía sau, nó đã biến đổi thông điệp.

~~~text
AssistantMessage
  parts[0] = TextPart("Tôi sẽ kiểm tra bài học...")
  parts[1] = ToolCallPart(id="call_a", name="courseProgress")
  parts[2] = ToolCallPart(id="call_b", name="courseCatalog")

ToolResponseMessage
  parts[0] = ToolResultPart(id="call_a", name="courseProgress",
                            content=[TextPart(...), MediaPart(...)])
  parts[1] = ToolResultPart(id="call_b", name="courseCatalog",
                            content=[TextPart(...)])
~~~

Đoạn này minh họa **mô hình dữ liệu**, không phải cú pháp constructor Java hoàn chỉnh.

### 4.1. API view thường làm mất bớt thông tin

| API | Hữu ích cho | Điều có thể mất khi chỉ lưu kết quả của API |
| --- | --- | --- |
| `getText()` | Nội dung text hiển thị | Vai trò, thứ tự xen kẽ, media, reasoning, tool linkage |
| `AssistantMessage.getToolCalls()` | Lấy danh sách tool call đầy đủ ở dạng legacy record | Vị trí xen kẽ với text/media và chi tiết provider-specific |
| `ToolResponseMessage.getResponses()` | Xem các kết quả text-only dạng legacy | Nested media, error flag, payload, rich parts |
| `getMetadata()` | Xem metadata message | Không thay thế `getParts()` |
| `getParts()` | Các thành phần nội dung có thứ tự | Phải có codec cho từng part được hỗ trợ |

Với tool response đa phương thức, `getResponses()` chỉ là view trên text của `ToolResultPart`; dùng nó để lưu là **lossy**. Cần dùng `getResults()` và kiểm tra nested content khi muốn giữ đầy đủ.

### 4.2. Opaque provider payload không được tùy tiện bỏ

Một provider có thể yêu cầu chữ ký hoặc payload đặc thù trong tool calls, reasoning, media hoặc unknown parts để tiếp tục một chuỗi tool đúng cách.

Ví dụ endpoint tương thích OpenAI có thể trả thuộc tính bổ sung như `thought_signature`. Spring AI có thể giữ chúng trong `OpaquePayload` của `ToolCallPart` để phát lại theo đúng provider. **Xóa payload hoặc chuyển đổi sang text tùy ý** có thể khiến request tiếp theo bị từ chối.

Thiết kế serializer cần lưu:

- `kind` của part.
- Các field cần tái tạo part.
- `attributes` có kiểu và giới hạn.
- `payload` kèm provider/kind/data nếu thuộc chính sách cho phép lưu.
- Chính sách unknown parts: lưu dạng có kiểm soát, hoặc **từ chối replay**; không tự coi là text.

**Đừng nhầm hỗ trợ phần dữ liệu với cho phép lưu mọi dữ liệu.** Một số reasoning/provider payload có thể nhạy cảm hoặc bị điều khoản provider giới hạn lưu trữ. Kiểm tra chính sách trước khi ghi, mã hóa, đặt retention và phân quyền thích hợp.

## 5. Các phép tuần tự hóa dễ sai

~~~java
// Không đủ để phục hồi đúng một cuộc hội thoại có tool:
String saved = messages.stream()
        .map(Message::getText)
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.joining("\n"));
~~~

Cách trên làm mất mọi ranh giới và role; với assistant chỉ có tool call nhưng không có text, message có thể biến mất hoàn toàn.

~~~java
// Không coi toString() là định dạng lưu dài hạn:
String saved = message.toString();
~~~

`toString()` dành cho debug, không cam kết là JSON ổn định, không đảm bảo parse lại đúng kiểu và có thể đưa thông tin nhạy cảm vào log.

~~~java
// Không dùng giải tuần tự polymorphic tùy ý từ input không tin:
Object arbitrary = objectMapper.readValue(json, Object.class);
// Không kích hoạt default typing rộng để tự dựng tên lớp Java
// từ một field @class do bên ngoài cung cấp.
~~~

Một bộ codec an toàn hơn cần **schema rõ, allowlist loại dữ liệu, version, giới hạn payload và kiểm tra trước khi dựng Message**.

## 6. Đề xuất định dạng lưu: envelope có version

Không nên chỉ lưu một mảng string. Một bản ghi hội thoại có thể gồm:

~~~json
{
  "schemaVersion": 2,
  "conversationId": "t:T1:c:C42",
  "snapshotVersion": 7,
  "messages": [
    {
      "messageId": "m100",
      "sequence": 1,
      "turnId": "turn-9",
      "role": "USER",
      "parts": [
        { "kind": "text", "text": "Kiểm tra tiến độ bài học của tôi" }
      ],
      "metadata": {
        "source": "chat-ui",
        "createdAt": "2026-11-28T09:00:00Z"
      }
    },
    {
      "messageId": "m101",
      "sequence": 2,
      "turnId": "turn-9",
      "role": "ASSISTANT",
      "parts": [
        {
          "kind": "tool_call",
          "id": "call_abc",
          "toolType": "function",
          "name": "getCourseProgress",
          "arguments": "{\"courseId\":\"spring-ai\"}"
        }
      ],
      "metadata": { "model": "selected-model" }
    },
    {
      "messageId": "m102",
      "sequence": 3,
      "turnId": "turn-9",
      "role": "TOOL",
      "parts": [
        {
          "kind": "tool_result",
          "id": "call_abc",
          "name": "getCourseProgress",
          "isError": false,
          "content": [
            { "kind": "text", "text": "{\"completed\":7,\"total\":10}" }
          ]
        }
      ],
      "metadata": { "source": "tool-execution" }
    },
    {
      "messageId": "m103",
      "sequence": 4,
      "turnId": "turn-9",
      "role": "ASSISTANT",
      "parts": [
        { "kind": "text", "text": "Bạn đã hoàn thành 7 trên 10 bài." }
      ],
      "metadata": { "finishReason": "completed" }
    }
  ]
}
~~~

**Đây là schema tùy chỉnh minh họa**, không phải JSON output mặc định của Spring AI hoặc cấu trúc SQL của `JdbcChatMemoryRepository`. Các trường `messageId`, `turnId`, `snapshotVersion` và `schemaVersion` do ứng dụng tự quản lý.

### 6.1. Phân biệt các loại ID

| ID | Phạm vi | Khi dùng |
| --- | --- | --- |
| `conversationId` | Một chuỗi hội thoại | Chọn repository và kiểm tra owner/tenant |
| `messageId` | Một message duy nhất | Dedup, audit, idempotency |
| `turnId` | Một lượt người dùng và các bước tool liên quan | Compaction theo lượt |
| `sequence` | Vị trí tăng trong hội thoại | Khôi phục đúng thứ tự |
| `tool_call.id` | Một yêu cầu gọi tool của assistant | Liên kết sang tool result |
| `snapshotVersion` | Một phiên bản snapshot lưu | Phát hiện ghi đè cạnh tranh |
| `schemaVersion` | Phiên bản định dạng serialize | Migration codec |

Không tạo tool call ID mới khi deserialize. Đó là ID liên kết tới phản hồi cũ; đổi ID làm mất tương ứng giữa request và result.

### 6.2. Schema nên có các bất biến

- Role chỉ thuộc các giá trị được hỗ trợ.
- Sequence xác định thứ tự; không chỉ tin vào timestamp vì timestamp có thể trùng.
- Message ID duy nhất; turn ID giúp giữ các bước của một lượt cạnh nhau.
- Mọi `tool_result.id` phải khớp một `tool_call.id` trước đó, trừ khi hợp đồng cho phép trạng thái bất toàn với cách xử lý riêng.
- Mọi metadata key/type có trong allowlist; timestamp sử dụng UTC ISO-8601 khi xuất JSON.
- `schemaVersion` được kiểm tra trước khi deserialize; unknown major version phải **fail closed** hoặc chuyển qua migrator.
- Bản ghi không chứa dữ liệu không có quyền; schema không tự thay thế security/ACL.

### 6.3. Dữ liệu cần và không cần lưu

| Nên lưu khi nghiệp vụ cần | Nên tránh hoặc xử lý riêng |
| --- | --- |
| Role, parts, tool linkage, order | Mọi field trong object Java bằng reflection không giới hạn |
| Conversation/user/tenant ID nội bộ và ACL | Credential, refresh token, API key |
| Timestamp, schema version, source/version | Log prompt/trả lời nguyên văn không kiểm soát |
| Tool error status và result có quyền | Output tool chứa dữ liệu cá nhân không cần lưu |
| Media reference có scope/TTL phù hợp | URL ký tạm thời hết hạn hoặc base64 khổng lồ không hạn mức |
| Provider payload được phép replay | Reasoning nhạy cảm không được phép lưu |

## 7. Metadata: giữ đúng kiểu, nguồn và vòng đời

`Message.getMetadata()` trả một `Map<String,Object>`. Vì value là `Object`, việc lưu nguyên map bằng JSON mà không kiểm soát kiểu dễ gây lỗi âm thầm:

- `Instant` có thể quay lại thành string, không còn là `Instant`.
- Số nguyên/long có thể đổi kiểu khi đọc với parser khác.
- Metadata thuộc provider có thể chứa cấu trúc không giống JSON scalar.
- Có thể xuất hiện resource, lazy object hoặc dữ liệu không serialize được.
- Không phải mọi metadata đều được phép lưu lâu dài.

**Không giải quyết bằng cách kích hoạt Java polymorphic default typing cho dữ liệu không tin cậy.** Nên thiết kế codec cụ thể cho các key hợp lệ.

### 7.1. Ba nhóm metadata

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Nghiệp vụ ổn định | `sourceId`, `turnId`, `documentVersion` | Định nghĩa schema và kiểu cố định |
| Kỹ thuật vận hành | `traceId`, `createdAt`, `sequence` | Giới hạn vòng đời, privacy, kiểu dữ liệu |
| Provider/model | payload, response metadata, reasoning signature | Chỉ lưu nếu được phép và cần để replay; versioned codec |
| Dữ liệu nhạy cảm | token, credential, PII không cần | Không ghi hoặc mã hóa/giảm dữ liệu theo chính sách |

Cần phân biệt **metadata của `Message`**, **metadata trong `ChatClientRequest.context()`** và **metadata của `Document` trong Vector Store**. Chúng có vòng đời khác nhau; thêm một key vào Advisor context không bảo đảm nó được lưu trong ChatMemoryRepository.

### 7.2. Ví dụ metadata có timestamp

Trong JDBC ChatMemoryRepository của Spring AI, mỗi message có creation time; khi đọc có thể tìm ở:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

List<Message> saved = memory.get(verifiedConversationId);

for (Message message : saved) {
    Object rawTime = message.getMetadata()
            .get(JdbcChatMemoryRepository.CONVERSATION_TS);

    if (rawTime instanceof Instant createdAt) {
        System.out.println(createdAt);
    }
}
~~~

`memory` và `verifiedConversationId` là các biến đã có trong ngữ cảnh Java của ứng dụng. Theo tài liệu JDBC, message đọc ra được xếp theo `sequence_id`, và timestamp trong metadata là `Instant`, được giữ qua các lần lưu lại.

Nếu xây JSON snapshot tùy chỉnh, có thể dùng:

~~~json
{
  "metadata": {
    "createdAt": {
      "type": "instant",
      "value": "2026-11-28T09:00:00Z"
    },
    "sourceId": {
      "type": "string",
      "value": "lesson-42"
    }
  }
}
~~~

Đây là định dạng **đề xuất của ứng dụng**, không phải JSON mà Spring AI JDBC repository bắt buộc sử dụng. Khi đọc, chỉ cho phép các `type` đã biết và kiểm tra giới hạn nội dung.

### 7.3. Allowlist thay vì serialize mọi thứ

Ví dụ chọn chỉ một số metadata dạng chuỗi để ghi vào DTO:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;

public final class SafeMetadata {

    private static final List<String> ALLOWED =
            List.of("app.sourceId", "app.turnId");

    private SafeMetadata() {
    }

    public static Map<String, String> encodeTags(Message message) {
        Map<String, String> tags = new LinkedHashMap<>();

        for (String key : ALLOWED) {
            Object raw = message.getMetadata().get(key);

            if (raw == null) {
                continue;
            }
            if (!(raw instanceof String text) || text.length() > 200) {
                throw new IllegalArgumentException(
                        "Unexpected metadata value for " + key);
            }
            tags.put(key, text);
        }

        return Map.copyOf(tags);
    }
}
~~~

Đây chỉ là **codec của hai tag thuộc namespace ứng dụng**, không thay thế codec đầy đủ. Những metadata cần replay (ví dụ provider payload) phải có mapping chuyên biệt; không được im lặng bỏ qua dữ liệu được đánh dấu là bắt buộc.

## 8. Liên kết tool call với tool result

Một vòng tool calling cơ bản:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Assistant / Model
    participant T as Tool
    participant S as Serializer
    U->>A: "Kiểm tra tiến độ của tôi"
    A->>S: AssistantMessage(toolCall id=call_17)
    A->>T: getCourseProgress(args)
    T-->>S: ToolResponseMessage(result id=call_17)
    T-->>A: Kết quả tool
    A->>S: AssistantMessage(final answer)
    A-->>U: "Bạn còn 3 bài chưa học"
~~~

### 8.1. Tool call được nhận diện bằng gì?

Spring AI cung cấp `AssistantMessage.ToolCall` với các thành phần:

~~~java
import org.springframework.ai.chat.messages.AssistantMessage;

AssistantMessage.ToolCall call =
        new AssistantMessage.ToolCall(
                "call_17",
                "function",
                "getCourseProgress",
                "{\"courseId\":\"spring-ai\"}");

System.out.println(call.id());
System.out.println(call.type());
System.out.println(call.name());
System.out.println(call.arguments());
~~~

Không nên phân tích `arguments` chỉ bằng nối chuỗi hoặc tự sửa JSON; nó là dữ liệu có cấu trúc cho tool và cần giữ nguyên khi replay, trừ khi có migration rõ ràng. Nếu muốn kiểm tra JSON hợp lệ, parse bằng thư viện JSON với hạn mức độ dài và depth.

### 8.2. Tool result tham chiếu cùng ID

~~~java
import org.springframework.ai.chat.messages.ToolResponseMessage;

ToolResponseMessage.ToolResponse result =
        new ToolResponseMessage.ToolResponse(
                "call_17",
                "getCourseProgress",
                "{\"completed\":7,\"total\":10}");
~~~

`result.id()` liên kết về `call.id()`; `result.name()` cần tương ứng với tool name. Khi có hai tool call cùng tên trong một lượt, **tên tool không đủ để phân biệt**, vì vậy không dùng name làm khóa duy nhất.

### 8.3. Thứ tự hợp lệ khi replay

~~~text
USER    "Tìm tiến độ và danh sách bài"
ASSISTANT [tool_call id=a, name=getCourseProgress]
          [tool_call id=b, name=getLessons]
TOOL    [tool_result id=a, name=getCourseProgress]
        [tool_result id=b, name=getLessons]
ASSISTANT "Bạn hoàn thành 7/10 bài..."
~~~

Nếu chỉ lưu text của tool result nhưng bỏ `call.id`, model có thể không gắn được dữ liệu vào request ban đầu. Nếu xáo trộn thứ tự và cho kết quả công cụ xuất hiện trước call, một số provider sẽ từ chối hoặc tái diễn giải sai.

**Trường hợp lỗi cũng cần có cấu trúc:** `ToolResultPart.isError()` phân biệt result lỗi với result thành công. Không âm thầm biến kết quả lỗi thành một dòng text thường rồi để assistant cho rằng tool đã hoàn tất.

### 8.4. Trường hợp thiếu ID

Theo Javadoc 2.1, `ToolResultPart.id()` có thể `null` nếu provider không trả ID (ví dụ một số cách dùng Ollama). **Không tự phát minh một tool_call_id ngẫu nhiên khi khôi phục.** Tùy provider, cần mapping dựa trên thứ tự/contract cụ thể hoặc từ chối replay đầy đủ nếu không thể tương quan an toàn.

Bộ kiểm tra chặt trong phần tiếp theo **giả định provider/tool execution có ID không rỗng**. Với provider không đáp ứng điều kiện, đó là lỗi hợp đồng của codec demo, không chứng minh provider luôn sai.

## 9. Java: kiểm tra liên kết tool trước khi lưu hoặc replay

Ví dụ dưới đây dùng đúng các lớp Spring AI 2.1. Nó xác minh rằng các tool results của một **transcript hoàn chỉnh** tham chiếu về tool calls đã xuất hiện.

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

public final class ToolLinkValidator {

    private ToolLinkValidator() {
    }

    public static void requireCompleteTranscript(
            List<Message> ordered) {

        Map<String, String> pending = new HashMap<>();
        Set<String> usedIds = new HashSet<>();

        for (Message message : ordered) {

            if (message instanceof UserMessage) {
                if (!pending.isEmpty()) {
                    throw new IllegalStateException(
                            "Previous turn has unfinished tool calls");
                }
                // Tool IDs must be unique within a turn.
                usedIds.clear();
            }

            if (message instanceof AssistantMessage assistant) {
                for (AssistantMessage.ToolCall call :
                        assistant.getToolCalls()) {

                    if (call.id() == null || call.id().isBlank()
                            || call.name() == null
                            || call.name().isBlank()) {
                        throw new IllegalStateException(
                                "Tool call is missing ID or name");
                    }

                    if (!usedIds.add(call.id())) {
                        throw new IllegalStateException(
                                "Duplicate tool call id: " + call.id());
                    }

                    pending.put(call.id(), call.name());
                }

                if (assistant.getToolCalls().isEmpty()
                        && !pending.isEmpty()) {
                    throw new IllegalStateException(
                            "Assistant answered before tools completed");
                }
            }

            if (message instanceof ToolResponseMessage toolMessage) {
                for (ToolResponseMessage.ToolResponse response :
                        toolMessage.getResponses()) {

                    if (response.id() == null
                            || response.id().isBlank()) {
                        throw new IllegalStateException(
                                "Tool result has no call ID");
                    }

                    String expectedName =
                            pending.remove(response.id());

                    if (expectedName == null
                            || !expectedName.equals(response.name())) {
                        throw new IllegalStateException(
                                "Orphan or mismatched tool result");
                    }
                }
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                    "Unfinished tool calls: " + pending.keySet());
        }
    }
}
~~~

**Phạm vi chính xác của validator:**

- Hợp cho transcript **đã hoàn tất**, ID không rỗng, tool result dạng text legacy view.
- Không tự đủ để kiểm tra mọi subtype `MessagePart` hoặc nested media.
- Không thay thế kiểm tra `ToolResultPart.isError()`, provider payload, partial stream và quyền công cụ.
- Nếu hệ thống có trạng thái “chờ xác nhận tool” hoặc tool đã gọi nhưng chưa trả kết quả, cần schema trạng thái `PENDING` rõ ràng thay vì gọi validator hoàn chỉnh rồi lưu sai.
- Nên xác minh thứ tự `sequence`, message ID, turn ID và phiên bản snapshot ở lớp repository trước khi dùng validator.

### 9.1. Thử bằng chuỗi message có hai tool calls

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

List<Message> transcript = List.of(
        new UserMessage("Kiểm tra tiến độ và danh sách bài"),
        AssistantMessage.builder()
                .toolCalls(List.of(
                        new AssistantMessage.ToolCall(
                                "a", "function",
                                "getCourseProgress",
                                "{\"courseId\":\"spring-ai\"}"),
                        new AssistantMessage.ToolCall(
                                "b", "function",
                                "getLessons",
                                "{\"courseId\":\"spring-ai\"}")))
                .build(),
        ToolResponseMessage.builder()
                .responses(List.of(
                        new ToolResponseMessage.ToolResponse(
                                "a", "getCourseProgress",
                                "{\"completed\":7,\"total\":10}"),
                        new ToolResponseMessage.ToolResponse(
                                "b", "getLessons",
                                "[\"Memory\",\"RAG\"]")))
                .build(),
        new AssistantMessage("Bạn hoàn thành 7/10 bài.")
);

ToolLinkValidator.requireCompleteTranscript(transcript);
~~~

Nếu đổi ID của result `b` thành `c`, validator phải ném lỗi. Nếu xóa ToolResponseMessage, trạng thái pending phải bị phát hiện. Nếu chỉ đổi tên tool nhưng giữ ID, phải bị phát hiện mismatch.

Lưu ý: đoạn này kiểm tra logic ở bộ nhớ Java. Nó **không có nghĩa mọi `ChatMemoryRepository` có thể lưu nguyên chuỗi tool messages**; xem phần tương thích backend bên dưới.

## 10. Java: codec JSON có phạm vi hỗ trợ được công bố rõ

Đối với một bài thực hành, có thể bắt đầu bằng codec cho **văn bản thông thường và cặp tool call/result dạng text**. Tính đúng đắn quan trọng hơn giả vờ hỗ trợ mọi loại part.

Định nghĩa DTO độc lập với class Java bên trong thư viện:

~~~java
import java.util.List;
import java.util.Map;

public record StoredToolCall(
        String id,
        String type,
        String name,
        String arguments) {
}

public record StoredToolResult(
        String id,
        String name,
        String responseData) {
}

public record StoredTextToolMessage(
        String role,
        String text,
        Map<String, String> tags,
        List<StoredToolCall> calls,
        List<StoredToolResult> results) {
}

public record StoredTextToolTranscript(
        int schemaVersion,
        String conversationId,
        List<StoredTextToolMessage> messages) {
}
~~~

Đây là **schema tập con**: có role, text, hai danh sách tool và metadata tags dạng string. Nó **không đủ** để serialize `MediaPart`, `ReasoningPart`, `UnknownPart`, thứ tự parts xen kẽ hay `OpaquePayload`. Vì thế khi gặp dữ liệu ngoài phạm vi phải **từ chối encode**, không drop field.

### 10.1. Kiểm tra part nào được codec demo hỗ trợ

~~~java
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.part.MessagePart;
import org.springframework.ai.chat.messages.part.TextPart;
import org.springframework.ai.chat.messages.part.ToolCallPart;
import org.springframework.ai.chat.messages.part.ToolResultPart;

public final class DemoPartPolicy {

    private DemoPartPolicy() {
    }

    public static void requireSupported(Message message) {

        int textParts = 0;
        boolean hasNonText = false;

        for (MessagePart part : message.getParts()) {

            if (part instanceof TextPart text) {
                if (text.payload() != null
                        || !text.attributes().isEmpty()
                        || hasNonText) {
                    throw new IllegalArgumentException(
                            "Text order/payload unsupported");
                }
                textParts++;
                continue;
            }

            if (part instanceof ToolCallPart toolCall
                    && message instanceof AssistantMessage) {
                if (toolCall.payload() != null
                        || !toolCall.attributes().isEmpty()) {
                    throw new IllegalArgumentException(
                            "Rich tool call unsupported");
                }
                hasNonText = true;
                continue;
            }

            if (part instanceof ToolResultPart result
                    && message instanceof ToolResponseMessage) {

                if (result.isError()
                        || result.payload() != null
                        || !result.attributes().isEmpty()
                        || result.content().size() > 1) {
                    throw new IllegalArgumentException(
                            "Rich/error tool result unsupported");
                }
                for (MessagePart child : result.content()) {
                    if (!(child instanceof TextPart text)
                            || text.payload() != null
                            || !text.attributes().isEmpty()) {
                        throw new IllegalArgumentException(
                                "Non-text tool result unsupported");
                    }
                }
                hasNonText = true;
                continue;
            }

            // Media, reasoning, unknown part, or wrong role.
            throw new IllegalArgumentException(
                    "Unsupported part type: "
                            + part.getClass().getSimpleName());
        }

        if (textParts > 1) {
            throw new IllegalArgumentException(
                    "Multiple text parts unsupported");
        }
    }
}
~~~

Nội dung trên có chủ ý **fail closed**: codec demo chỉ nhận tối đa một `TextPart` đứng trước các phần tool, không có payload/attributes đặc thù; tool result chỉ là tối đa một phần text và không đánh dấu lỗi. Nó tránh lỗi phổ biến là đọc `getResponses()` rồi vô tình làm mất media hoặc cờ lỗi.

Muốn hỗ trợ sản phẩm thật, mở rộng codec cho từng `MessagePart` với dữ liệu đầy đủ, giữ thứ tự và version. **Không loại bỏ kiểm tra này để cho chạy được trên dữ liệu không được hỗ trợ.**

### 10.2. Từ Message sang DTO

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public final class TextToolMapper {

    private TextToolMapper() {
    }

    public static StoredTextToolMessage encode(Message message) {

        DemoPartPolicy.requireSupported(message);

        List<StoredToolCall> calls = List.of();
        List<StoredToolResult> results = List.of();

        if (message instanceof AssistantMessage assistant) {
            calls = assistant.getToolCalls().stream()
                    .map(c -> new StoredToolCall(
                            c.id(), c.type(),
                            c.name(), c.arguments()))
                    .toList();
        }

        if (message instanceof ToolResponseMessage tool) {
            results = tool.getResponses().stream()
                    .map(r -> new StoredToolResult(
                            r.id(), r.name(),
                            r.responseData()))
                    .toList();
        }

        return new StoredTextToolMessage(
                message.getMessageType().name(),
                message instanceof ToolResponseMessage
                        ? null : message.getText(),
                SafeMetadata.encodeTags(message),
                calls,
                results);
    }
}
~~~

Đây là bước **mã hóa một message trong phạm vi text/tool**. Schema envelope ngoài cần thêm conversation ID, version, sequence/turn ID và các trường kiểm soát transaction. Nếu metadata bắt buộc không có trong `SafeMetadata.ALLOWED`, ứng dụng phải mở rộng DTO có kiểu thay vì bỏ qua rồi coi là round-trip đầy đủ.

### 10.3. Từ DTO trở lại Message

Cần khôi phục **đúng subtype** theo role, từ chối các field không phù hợp. Ví dụ một TOOL message không được chứa một danh sách assistant tool calls.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextToolDecoder {

    private TextToolDecoder() {
    }

    public static Message decode(StoredTextToolMessage row) {

        Objects.requireNonNull(row);
        Objects.requireNonNull(row.role());
        Objects.requireNonNull(row.tags());
        Objects.requireNonNull(row.calls());
        Objects.requireNonNull(row.results());

        Map<String, Object> metadata =
                new LinkedHashMap<>(row.tags());

        return switch (row.role()) {
            case "SYSTEM" -> {
                requireNoTools(row);
                yield SystemMessage.builder()
                        .text(Objects.requireNonNull(row.text()))
                        .metadata(metadata)
                        .build();
            }
            case "USER" -> {
                requireNoTools(row);
                yield UserMessage.builder()
                        .text(Objects.requireNonNull(row.text()))
                        .metadata(metadata)
                        .build();
            }
            case "ASSISTANT" -> {
                if (!row.results().isEmpty()) {
                    throw new IllegalArgumentException(
                            "Assistant cannot contain tool results");
                }

                List<AssistantMessage.ToolCall> calls =
                        row.calls().stream()
                                .map(c -> new AssistantMessage.ToolCall(
                                        c.id(), c.type(),
                                        c.name(), c.arguments()))
                                .toList();

                yield AssistantMessage.builder()
                        .content(row.text())
                        .properties(metadata)
                        .toolCalls(calls)
                        .build();
            }
            case "TOOL" -> {
                if (!row.calls().isEmpty()
                        || row.text() != null
                        && !row.text().isEmpty()) {
                    throw new IllegalArgumentException(
                            "Tool message has invalid fields");
                }

                List<ToolResponseMessage.ToolResponse> results =
                        row.results().stream()
                                .map(r ->
                                        new ToolResponseMessage.ToolResponse(
                                                r.id(), r.name(),
                                                r.responseData()))
                                .toList();

                yield ToolResponseMessage.builder()
                        .metadata(metadata)
                        .responses(results)
                        .build();
            }
            default -> throw new IllegalArgumentException(
                    "Unsupported role: " + row.role());
        };
    }

    private static void requireNoTools(
            StoredTextToolMessage row) {
        if (!row.calls().isEmpty() || !row.results().isEmpty()) {
            throw new IllegalArgumentException(
                    "System/user message has tool fields");
        }
    }
}
~~~

**Các giả định cần công bố:**

- Cấu trúc DTO đã được validate về kích thước, số message, field bắt buộc và namespace.
- Chỉ hỗ trợ **tối đa một text part** theo DemoPartPolicy, tool call dạng legacy, tool result dạng text không lỗi; không hỗ trợ metadata phức tạp.
- Không khôi phục timestamps typed, source provider payload, media/reasoning hay thứ tự xen kẽ; nếu những dữ liệu này tồn tại, phải **từ chối codec demo** và dùng full-parts codec.
- Không thực thi tool khi đọc JSON. Decode chỉ dựng Message để tái sử dụng trong prompt hoặc kiểm tra lịch sử; tool execution là bước riêng với authorization.
- Các record DTO là **data contract do ứng dụng sở hữu**, không phải class của Spring AI.

### 10.4. Encode/decode JSON bằng Jackson

Spring Boot thường đã dùng Jackson. Với một mapper cấu hình rõ (không bật polymorphic default typing rộng), có thể:

~~~java
import java.util.List;

import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.ai.chat.messages.Message;

ObjectMapper mapper = new ObjectMapper();

List<StoredTextToolMessage> rows =
        transcript.stream()
                .map(TextToolMapper::encode)
                .toList();

StoredTextToolTranscript persisted =
        new StoredTextToolTranscript(
                1, verifiedConversationId, rows);

String json = mapper.writeValueAsString(persisted);

// Giả sử đây là JSON đã đọc từ kho sở hữu bởi ứng dụng:
StoredTextToolTranscript restoredDto =
        mapper.readValue(json, StoredTextToolTranscript.class);

if (restoredDto.schemaVersion() != 1
        || !verifiedConversationId.equals(
                restoredDto.conversationId())
        || restoredDto.messages() == null) {
    throw new IllegalStateException(
            "Invalid transcript envelope");
}

List<Message> restored =
        restoredDto.messages().stream()
                .map(TextToolDecoder::decode)
                .toList();

ToolLinkValidator.requireCompleteTranscript(restored);
~~~

**Quan trọng:** đây là ví dụ round-trip cho tập con dữ liệu đã nói rõ. Trong hệ thống thật cần giới hạn số bytes, message count, JSON nesting depth, text length, media refs, item count, và xác thực owner/tenant bằng catalog trước khi tải JSON. Nếu sử dụng metadata thời gian phức tạp, thiết kế DTO typed và cấu hình module JSON phù hợp.

### 10.5. Khi nào nên viết full-parts codec?

Nếu ứng dụng sử dụng:

- Ảnh, âm thanh hoặc file trong một `UserMessage`.
- Tool result có nested media.
- `ReasoningPart` hoặc `UnknownPart`.
- Provider `OpaquePayload` cần replay.
- Nội dung đa phần interleaved và thứ tự có ý nghĩa.
- Lịch sử tool có cờ lỗi, streaming states hoặc metadata typed.

Thì codec `StoredTextToolMessage` phía trên **không phù hợp**. Cần một schema part-level có discriminator `kind` và các field của từng subtype. Tại bước deserialization, dùng `switch(kind)` trên **allowlist** và dựng part tương ứng. Unknown kind được đưa vào dạng lưu có kiểm soát để migration hoặc từ chối replay; không tự bỏ qua.

## 11. Bảo toàn thứ tự parts, metadata và provider payload trong codec đầy đủ

Một schema part-level có thể có dạng:

~~~json
{
  "role": "ASSISTANT",
  "parts": [
    {
      "kind": "text",
      "text": "Đang kiểm tra tiến độ",
      "attributes": {},
      "providerPayload": null
    },
    {
      "kind": "tool_call",
      "id": "call_17",
      "name": "getCourseProgress",
      "type": "function",
      "arguments": "{\"courseId\":\"spring-ai\"}",
      "attributes": {},
      "providerPayload": {
        "provider": "provider-x",
        "kind": "call-signature",
        "data": "opaque-data"
      }
    }
  ]
}
~~~

Đây là **định dạng thiết kế minh họa**. `providerPayload` trong Spring AI được biểu diễn bởi `OpaquePayload` và có thể chứa dữ liệu phải phát lại nguyên vẹn. Không coi dữ liệu này là do ứng dụng tự suy diễn, không xóa khi không hiểu và cũng không tự ý gửi nó sang provider khác.

### 11.1. Part-level adapter: một interface codec cho từng kind

~~~java
// Pseudo-contract ứng dụng, không phải interface Spring AI:
public interface PartCodec {
    String kind();

    // Chuyển MessagePart thành DTO có schema version.
    StoredPart encode(Object springAiPart);

    // Tạo đúng subtype MessagePart từ DTO đã kiểm tra.
    Object decode(StoredPart stored);
}
~~~

Các type `StoredPart` và adapter tương ứng do ứng dụng tự định nghĩa. Chữ ký dùng `Object` để minh họa ý tưởng, **không phải API khuyến nghị trong mã thật**; nên thay bằng kiểu `MessagePart` và một sealed hierarchy DTO.

Trong production, hướng triển khai thích hợp là:

1. Ánh xạ `TextPart` cùng text, attributes, payload.
2. Ánh xạ `ToolCallPart` cùng `AssistantMessage.ToolCall`, attributes, payload.
3. Ánh xạ `ToolResultPart` cùng ID, name, `isError`, danh sách content parts lồng nhau, attributes, payload.
4. Ánh xạ `MediaPart` cùng MIME type, metadata và reference tới object store có kiểm soát; không nhúng dữ liệu vô hạn.
5. Ánh xạ `ReasoningPart` theo chính sách lưu trữ và replay được phép.
6. Ánh xạ `UnknownPart` bằng format opaque có schema mà provider đã xác định.
7. Giữ **đúng thứ tự part**, không sắp xếp theo kind hoặc gộp text tùy tiện.
8. Tạo bài test round-trip cho từng subtype trên đúng phiên bản Spring AI.

### 11.2. Cẩn trọng với các legacy setters khi mutate

Trong Spring AI 2.1, `AssistantMessage.Builder` và `UserMessage.Builder` hỗ trợ `parts(...)`, nhưng các legacy setters `content(...)`, `toolCalls(...)`, `media(...)` hoặc `text(...)` **có thể thay thế những part cùng kiểu** khi `build()`.

Ví dụ về rủi ro:

~~~java
// Ý tưởng sai: thêm parts vào builder rồi gọi một legacy setter,
// nhưng lại kỳ vọng nội dung part trước đó vẫn không thay đổi.
var changed = originalAssistant.mutate()
        .content("Đoạn text mới")
        .build();
~~~

Lời gọi trên chủ động **thay thế text parts**, không chỉ thêm một text part ở cuối. Muốn giữ nguyên thứ tự và append một part text, dùng API part-level tương ứng theo phiên bản, ví dụ `part(TextPart.of(...))` khi builder hỗ trợ.

Vì vậy, codec full-parts nên dựng message từ **danh sách parts theo thứ tự**, tránh gọi nhiều legacy setters xen kẽ rồi giả định thứ tự được giữ y nguyên.

### 11.3. Streaming chunks không phải persisted messages hoàn chỉnh

Trong streaming, model có thể trả các mảnh `ToolCallPart` chưa đủ ID, name, arguments hoặc các token reasoning rời rạc. Một mảnh có thể chứa JSON arguments **chưa hợp lệ** và phải được aggregator ghép với các mảnh tiếp theo.

Spring AI có `MessageAggregator`/`StreamingParts` để dựng response hoàn chỉnh; các partial tool-call fragments không phải tool calls có thể thực thi ngay.

**Đừng lưu mỗi chunk stream như một message hoàn chỉnh**. Nên xác định state:

| Trạng thái | Có thể lưu? | Có được replay trực tiếp như message hoàn chỉnh? |
| --- | --- | --- |
| `RECEIVING` | Có thể ghi tạm trong event log | Không |
| `TOOL_CALL_PARTIAL` | Có thể theo dõi tiến trình có giới hạn | Không |
| `TOOL_CALL_COMPLETE` | Đủ ID/name/arguments theo provider | Chỉ sau khi kiểm tra hợp đồng |
| `TOOL_RESULT_COMPLETE` | Có kết quả tương quan | Có nếu policy cho phép và schema hỗ trợ |
| `ASSISTANT_COMPLETE` | Response đầy đủ | Có nếu không bị hủy/sai dữ liệu |
| `CANCELLED/FAILED` | Lưu trạng thái thực tế | Không giả vờ hoàn thành |

Nếu user đóng trình duyệt giữa stream, không được nối một message rỗng hoặc JSON tool call còn dở vào history rồi cho model tiếp tục như đã xử lý xong.

## 12. Khả năng hỗ trợ tool messages của từng ChatMemoryRepository

Không phải mọi backend cùng khả năng round-trip, ngay cả khi cùng triển khai interface `ChatMemoryRepository`.

Theo tài liệu Spring AI 2.1:

| Backend ChatMemoryRepository | Tool-call messages | Ghi chú |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Có hỗ trợ full message set theo tài liệu | Không bền vững khi restart; vẫn cần kiểm tra các part/provider đặc thù |
| `RedisChatMemoryRepository` | Có hỗ trợ full message set theo tài liệu | Kiểm thử format, TTL, metadata và restart |
| `Neo4jChatMemoryRepository` | Có hỗ trợ full message set theo tài liệu | Kiểm tra mapping provider parts theo phiên bản |
| `JdbcChatMemoryRepository` | **Không** hỗ trợ tool call messages | **Âm thầm lọc bỏ** assistant messages chứa tool calls và `ToolResponseMessage` khi save |
| `MongoChatMemoryRepository` | **Không** hỗ trợ tool call messages | **Âm thầm lọc bỏ** tương tự khi save |
| Backend khác/custom | Phải kiểm chứng | Không suy ra từ việc implements interface |

Đây là khác biệt **ngữ nghĩa**: JDBC hoặc Mongo có thể lưu các lượt user/assistant văn bản, nhưng **không thể coi chúng là kho giữ đầy đủ tool exchange** trong API ChatMemory 2.1.

### 12.1. Kịch bản mất dữ liệu khi lưu qua JDBC

~~~text
Input transcript:
  U: "Tìm tiến độ"
  A: tool_call(id=call_17, name=getCourseProgress)
  TOOL: result(id=call_17, ...)
  A: "Bạn đã hoàn thành 7/10 bài"

Sau khi dùng JdbcChatMemoryRepository:
  U: "Tìm tiến độ"
  A: "Bạn đã hoàn thành 7/10 bài"

=> Phản hồi cuối còn, cặp tool call/result đã bị lọc.
~~~

Với nhiều ứng dụng chat đơn giản, việc Memory Advisor ở ngoài vòng tool (mặc định) chính là cách tránh đưa tool messages không tương thích vào repository.

Nhưng nếu sản phẩm cần **replay tool exchanges, kiểm toán hành động hoặc tiếp tục tác vụ sau pause**, không thể giải quyết chỉ bằng việc thay đổi cách JSON serialize ở application trong khi vẫn dùng JDBC ChatMemoryRepository như cũ.

### 12.2. Khi cần JDBC + tool history đầy đủ

Spring AI hiện khuyến nghị **Session Memory với JDBC SessionRepository** thay vì cố lưu tool messages bằng JDBC ChatMemoryRepository cũ. Session Memory dùng **append-only event log**, lưu đầy đủ các loại message được hỗ trợ và tạo view prompt theo chính sách compact.

~~~mermaid
flowchart TD
    API["ChatClient / Session Advisors"]
    LOG["Session append-only events"]
    VIEW["Active message view"]
    DB[("JDBC SessionRepository")]
    API --> LOG --> DB
    DB --> VIEW --> API
~~~

Một lợi ích quan trọng: cắt/compact view không tự xóa event log gốc; nhờ đó có thể giữ lịch sử công cụ cho mục đích tiếp nối/audit theo chính sách.

**Lưu ý phiên bản:** `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các cấu hình liên quan được đánh dấu **deprecated từ Spring AI 2.1.0**, dự kiến loại bỏ ở 3.0.0. `VectorStoreChatMemoryAdvisor` không nằm trong cùng nhóm deprecated đó.

## 13. MessageWindowChatMemory và ranh giới một lượt tool

`MessageWindowChatMemory` quản lý cửa sổ theo **số message**, không phải số token. Tài liệu Spring AI hiện hành nêu logic loại bỏ ở **ranh giới lượt**:

- Một lượt bắt đầu từ `UserMessage`.
- Các assistant replies, tool calls và tool results tiếp theo thuộc cùng lượt cho đến `UserMessage` mới.
- Khi cần eviction, bộ nhớ ưu tiên cắt ở đầu một lượt hoàn chỉnh.
- `SystemMessage` được giữ theo chính sách hệ thống của cửa sổ.
- Nếu `maxMessages` quá nhỏ để chứa một lượt đầy đủ, những message không phải system có thể bị loại hết.

~~~text
Một lượt (turn) gồm:
  U: "Tìm tiến độ"
  A: call tool-1
  TOOL: result tool-1
  A: call tool-2
  TOOL: result tool-2
  A: trả lời cuối

Không nên chọn view:
  TOOL: result tool-1
  A: call tool-2
  TOOL: result tool-2
  A: trả lời cuối
(vì thiếu UserMessage và tool_call trước đó)
~~~

Cách cắt đúng ranh giới lượt **không bảo đảm repository có khả năng serialize mọi message**. Hai vấn đề độc lập:

1. Chọn **phần nào của lịch sử** được giữ.
2. Lưu **đúng cấu trúc** của phần đã chọn.

Nếu cần một cửa sổ prompt ngắn mà vẫn giữ lịch sử hoàn chỉnh để audit, hãy tách **event log chuẩn** khỏi **view prompt**.

## 14. Vị trí Memory Advisor so với vòng tool calling

Spring AI 2.1 có `ToolCallingAdvisor`, thường được ChatClient tự cấu hình để quản lý vòng model → tool → model. Thứ tự Advisor ảnh hưởng trực tiếp tới những message mà memory nhìn thấy.

Theo tài liệu Spring AI 2.1:

| Vị trí | Order mặc định tương đối | Memory nhìn thấy |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` **ngoài** tool loop | `HIGHEST_PRECEDENCE + 200`, chạy trước tool advisor | Đọc history một lần, lưu user và assistant cuối |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Các vòng gọi model/tool bên trong |
| Memory Advisor **trong** tool loop (chủ động đổi order) | Sau tool advisor, ví dụ `HIGHEST_PRECEDENCE + 400` | Có thể nhìn thấy các message tool nếu repository hỗ trợ |

**Mặc định ở ngoài vòng** là lựa chọn an toàn với các ChatMemoryRepository không lưu đầy đủ tool messages, chẳng hạn JDBC/Mongo. Không nên chuyển memory vào trong loop chỉ để “ghi thêm lịch sử” mà chưa xác nhận khả năng của backend.

### 14.1. Ví dụ cấu hình khi backend hỗ trợ tool messages

Theo tài liệu upgrade Spring AI, có thể tạo tool advisor với internal history tắt khi muốn Memory Advisor bên trong chịu trách nhiệm lịch sử:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.core.Ordered;

// Chỉ sử dụng sau khi đã chọn repository tương thích.
ToolCallingAdvisor toolAdvisor =
        ToolCallingAdvisor.builder()
                .disableInternalConversationHistory()
                .build();

MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .advisorOrder(
                        Ordered.HIGHEST_PRECEDENCE + 400)
                .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor, memoryAdvisor)
        .build();
~~~

`chatMemory` và `chatModel` được cấu hình sẵn. **Không dùng nguyên cấu hình này với JdbcChatMemoryRepository cũ** nếu cần lưu tool exchanges đầy đủ: repository đó sẽ lọc mất phần tool message.

Phần cấu hình thủ công cần kiểm tra có bị ChatClient tự đăng ký thêm một tool advisor hoặc memory advisor khác hay không. Đặt nhiều Advisor cùng chức năng có thể gây lặp, lệch thứ tự hoặc tăng số lần ghi.

### 14.2. Điều gì được lưu và điều gì chỉ đi qua model?

~~~text
Default (memory ngoài vòng):
  Memory đọc U0/A0...
  -> Model yêu cầu tool
  -> Tool trả result
  -> Model trả A-final
  -> Memory thường lưu U-current/A-final

Memory trong vòng (repository tương thích):
  Memory có thể quan sát từng bước tool,
  nhưng phải giữ đúng thứ tự U -> A(tool call) -> TOOL -> A(final).
~~~

Một hệ audit cần xem xét cả những trường hợp tool chạy thất bại, request streaming bị hủy, hoặc hành động đã xảy ra nhưng model chưa kịp sinh câu trả lời cuối. Không nên diễn giải “đã có final assistant text” là bằng chứng duy nhất của mọi hành động tool đã hoàn thành.

## 15. Thiết kế kho sự kiện riêng khi cần serialization đầy đủ

Nếu nghiệp vụ yêu cầu transcript đầy đủ trong JDBC, có thể xây **bảng ứng dụng riêng** hoặc dùng Session Memory. Một schema ứng dụng minh họa:

~~~sql
CREATE TABLE app_conversation_event (
    message_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL,
    turn_id UUID NOT NULL,
    sequence_no BIGINT NOT NULL,
    schema_version INTEGER NOT NULL,
    role VARCHAR(16) NOT NULL,
    content_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (role IN ('SYSTEM', 'USER', 'ASSISTANT', 'TOOL')),
    UNIQUE (tenant_id, conversation_id, sequence_no)
);

CREATE INDEX idx_conversation_event_order
    ON app_conversation_event (
        tenant_id, conversation_id, sequence_no);
~~~

Đây **không phải** schema mặc định của `JdbcChatMemoryRepository` hay `SessionRepository`. Nó chỉ minh họa các trường cần cho một kho event do ứng dụng tự quản lý. Khi thực hiện phải có authorization, transaction, idempotency, migration và các quyết định dữ liệu cụ thể.

### 15.1. Tách dữ liệu danh tính và payload

- `tenant_id` và `conversation_id` giúp lọc/chọn đúng hội thoại.
- `message_id` dùng để ngăn insert trùng từ retry.
- `turn_id` nhóm các phần của một lượt.
- `sequence_no` bảo toàn thứ tự, thay vì dựa vào timestamp có thể trùng độ chính xác.
- `schema_version` chọn decoder và migration đúng.
- `role` giúp query/validate và dựng subtype.
- `content_json` chứa parts/metadata được phép lưu, **không mặc nhiên chứa mọi secret**.
- `created_at` có thể dùng làm metadata, nhưng không thay thế sequence.
 
Nên giới hạn kích thước JSON và depth, đồng thời tránh index tất cả metadata payload nếu không có nhu cầu. Các file/media lớn nên dùng object store có quyền truy cập và reference ổn định, không ghi base64 quá lớn vào một row vô hạn.

### 15.2. Quy trình ghi event theo lượt

~~~mermaid
sequenceDiagram
    participant API as Conversation Service
    participant ACL as Authorization
    participant TX as Transaction / Event Store
    participant SER as Serializer
    API->>ACL: Kiểm tra conversation/user/tenant
    ACL-->>API: Quyền và key hợp lệ
    API->>SER: Kiểm tra role/parts/tool linkage
    SER-->>API: Versioned payload hợp lệ
    API->>TX: Append với messageId/sequence
    TX-->>API: Committed + version
~~~

Không đưa một bản ghi vào prompt **trước khi** nó đã qua giải mã, xác minh scope và phù hợp hợp đồng model. Khi schema không tương thích, nên báo lỗi/migration có kiểm soát chứ không đọc chuỗi JSON thô vào system prompt.

## 16. Tính nhất quán: saveAll và lost update

Theo hợp đồng `ChatMemoryRepository`, `saveAll(conversationId, messages)` lưu **danh sách được cung cấp thay cho danh sách cũ** của hội thoại đó, không phải một thao tác append nguyên tử.

Ví dụ hai request song song:

~~~text
Request A đọc [U1,A1]
Request B đọc [U1,A1]

A tạo [U1,A1,U2,A2]
B tạo [U1,A1,U3,A3]

A saveAll(A-snapshot)
B saveAll(B-snapshot)

Snapshot sau cùng có thể thiếu U2/A2.
~~~

Một serializer hoàn hảo **không thể tự sửa lỗi lost update**. Trước khi triển khai nhiều instance cần quyết định:

1. Tuần tự hóa thao tác theo conversation ID; trong hệ phân tán cần lock/queue phối hợp chung.
2. Versioning/CAS hoặc optimistic locking trong repository custom.
3. Append-only event log kèm constraint unique cho message/sequence.
4. Idempotency key cho retry để không tạo tool call/result lặp.
5. Chính sách nhất quán khi user xóa hoặc archive trong lúc tool đang chạy.

### 16.1. Không cắt một lượt tool ở giữa

~~~text
Sequence 10: USER "Đọc tiến độ"
Sequence 11: ASSISTANT tool_call id=a
Sequence 12: TOOL result id=a
Sequence 13: ASSISTANT trả lời

=> Một đơn vị logic. Không compact thành:
   Sequence 12 + 13 nhưng bỏ 10 + 11.
~~~

Với ChatMemory cửa sổ theo lượt, logic eviction giúp tránh cắt giữa một turn. Với codec hoặc event store do bạn tự tạo, **phải triển khai quy tắc đó rõ ràng**. Với nhiều tool calls song song hoặc nhiều tool results trong cùng message, cần quản lý thứ tự và thời điểm hoàn thành.

### 16.2. Thời gian và thứ tự

JDBC ChatMemoryRepository có `sequence_id` để trả message từ cũ đến mới, tránh lệ thuộc độ chính xác timestamp khác nhau giữa database. Creation timestamp được đưa vào metadata dưới key `JdbcChatMemoryRepository.CONVERSATION_TS`.

Trong schema ứng dụng riêng, đặt constraint unique trên `(tenant, conversation, sequence)` và cấp sequence trong transaction. Không dùng `System.currentTimeMillis()` như một khóa thứ tự chắc chắn duy nhất khi hai request đồng thời.

## 17. Bảo mật và quyền riêng tư trong serialization

Một transcript có cấu trúc thường chứa nhiều dữ liệu nhạy cảm hơn một câu trả lời ngắn:

- Nội dung user trao đổi và thông tin cá nhân.
- Tool arguments (có thể chứa ID tài khoản hoặc đường dẫn file).
- Tool results với dữ liệu đọc từ hệ thống nội bộ.
- Media references, tài liệu đính kèm, transcription.
- Provider payload/reasoning theo giới hạn sử dụng.
- Conversation metadata, timestamps, định danh tenant.

### 17.1. Các quy tắc bắt buộc

| Rủi ro | Biện pháp |
| --- | --- |
| Đọc message của user khác | Tra catalog/ACL trước khi load/replay; tách tenant |
| Token/API key lẫn vào tool argument/result | Redact hoặc không lưu; không đưa secret vào prompt |
| Bị lộ do log `toString()` | Chỉ log event ID, role, byte size, trạng thái, hash ID |
| JSON không tin cậy tạo đối tượng tùy ý | DTO allowlist, không dùng polymorphic default typing rộng |
| Payload quá lớn/JSON sâu | Giới hạn bytes, depth, số phần, số message, timeout |
| Media URL hết hạn hoặc có quyền quá rộng | Lưu object reference an toàn, xác thực lại khi đọc |
| Prompt injection từ tool result | Coi như dữ liệu, không nâng thành system policy |
| Tool result sai quyền nhưng đã được lưu | Phân quyền trước khi thực thi và khi replay dữ liệu nhạy cảm |
| Dữ liệu lưu quá lâu | Retention, xóa theo hội thoại/tenant, chính sách backup |
| Payload provider không được phép lưu | Kiểm tra yêu cầu provider, bỏ tính năng hoặc dùng cơ chế lưu được phép |

Khi cần mã hóa at rest, dùng hạ tầng bảo mật/kho khóa chuyên dụng và kiểm soát quyền truy cập theo service, thay vì tự phát minh mã hóa JSON. Nếu dữ liệu không được phép lưu, **mã hóa không biến thao tác lưu thành được phép**.

### 17.2. Xóa hội thoại gồm những đâu?

`ChatMemory.clear(id)` có thể xóa snapshot ChatMemory, nhưng không tự xóa:

- Event store hoặc bảng lịch sử tùy chỉnh.
- Vector Store đã index các nội dung tương tự.
- File/media trong object storage.
- Cache, bản tóm tắt, embedding phái sinh.
- Log/backup và dữ liệu đã xuất sang dịch vụ khác.

Một workflow an toàn: đánh dấu hội thoại đang xóa, chặn ghi mới, xóa dữ liệu liên quan theo quyền, ghi nhận trạng thái và retry những bước phân tán thất bại.

## 18. Migration schema và nâng cấp Spring AI

Có hai loại migration **không được nhầm**:

1. **Migration ứng dụng:** đổi format JSON từ `schemaVersion=1` sang `2`, thêm fields/parts và kiểm tra dữ liệu cũ.
2. **Migration thư viện:** đổi Spring AI API hoặc repository, ví dụ ChatMemory sang Session Memory.

### 18.1. Đổi format mà không mất dữ liệu

Một quy trình nâng cấp an toàn:

1. Inventory các role, metadata keys, content parts và tool payload hiện đang tồn tại.
2. Thiết kế codec mới với schema version, backward reader cho bản cũ.
3. Chạy migration trên **bản sao** dataset, không sửa dữ liệu thật ngay.
4. Với mỗi transcript, kiểm tra `sequence`, role và tool-link invariants.
5. Với bản ghi có part lạ, chuyển sang hàng chờ xử lý hoặc **fail closed**; không drop lặng lẽ.
6. So sánh checksum/semantic round-trip của các field được hỗ trợ.
7. Giữ khả năng rollback phù hợp với retention và data policy.
8. Theo dõi tỷ lệ decode errors và payload unsupported sau rollout.

**Không được lẳng lặng biến tất cả ToolResponseMessage thành UserMessage** để “compatibility”. Điều đó làm sai thứ bậc vai trò và có thể tạo prompt injection.

### 18.2. Từ ChatMemory 2.1 sang Session Memory

Spring AI 2.1 đưa vào **Session Memory** với append-only log và view prompt. Những trường hợp nên cân nhắc chuyển:

- Cần lưu tool calls/results đầy đủ trên JDBC.
- Cần khôi phục/replay sau restart với thứ tự và tool linkage được bảo vệ.
- Cần compact lịch sử mà không xóa events gốc.
- Cần gắn metadata, timestamp, lifecycle event và kiểm soát luồng công cụ trong session.
- ChatMemoryRepository hiện tại không giữ những message parts quan trọng.

**Không giả định chỉ thay dependency là xong**. Cần xác định cách ánh xạ conversation ID, event schema, các message đã bị repository cũ lọc mất (không thể khôi phục từ dữ liệu chưa từng lưu), ACL, migration và tool replay semantics.

## 19. Kiểm thử round-trip và liên kết công cụ

Một codec tốt phải được kiểm tra theo phương trình:

\[
\operatorname{decode}(\operatorname{encode}(m)) \approx m
\]

Dấu `≈` ở đây có ý nghĩa **tương đương theo các thuộc tính mà codec cam kết giữ**. Nếu codec chỉ hỗ trợ text/tool dạng đơn giản, không được tuyên bố nó bảo toàn mọi provider payload hoặc media.

### 19.1. JUnit: chuỗi tool đầy đủ có thể round-trip

Ví dụ JUnit 5 dùng codec text/tool đã xây ở phần trước. Đây là bài kiểm tra cho **tập con mà codec công bố hỗ trợ**, không phải full-parts test.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import java.util.List;
import java.util.stream.Collectors;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class TextToolRoundTripTest {

    @Test
    void keepsRolesAndToolLinks() throws Exception {

        List<Message> original = List.of(
                new UserMessage("Tìm tiến độ"),
                AssistantMessage.builder()
                        .toolCalls(List.of(
                                new AssistantMessage.ToolCall(
                                        "call-1",
                                        "function",
                                        "getProgress",
                                        "{\"courseId\":\"spring-ai\"}")))
                        .build(),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "call-1",
                                        "getProgress",
                                        "{\"completed\":7}")))
                        .build(),
                new AssistantMessage("Bạn đã hoàn thành 7 bài.")
        );

        ToolLinkValidator.requireCompleteTranscript(original);

        List<StoredTextToolMessage> rows =
                original.stream()
                        .map(TextToolMapper::encode)
                        .toList();

        StoredTextToolTranscript envelope =
                new StoredTextToolTranscript(
                        1, "tenant-1:conversation-1", rows);

        ObjectMapper json = new ObjectMapper();
        String serialized = json.writeValueAsString(envelope);

        StoredTextToolTranscript loaded =
                json.readValue(
                        serialized,
                        StoredTextToolTranscript.class);

        assertEquals(1, loaded.schemaVersion());
        assertEquals(
                "tenant-1:conversation-1",
                loaded.conversationId());

        List<Message> restored =
                loaded.messages().stream()
                        .map(TextToolDecoder::decode)
                        .toList();

        assertDoesNotThrow(
                () -> ToolLinkValidator
                        .requireCompleteTranscript(restored));

        assertEquals(
                List.of(
                        MessageType.USER,
                        MessageType.ASSISTANT,
                        MessageType.TOOL,
                        MessageType.ASSISTANT),
                restored.stream()
                        .map(Message::getMessageType)
                        .toList());

        AssistantMessage request =
                (AssistantMessage) restored.get(1);

        ToolResponseMessage result =
                (ToolResponseMessage) restored.get(2);

        assertEquals(
                request.getToolCalls().get(0).id(),
                result.getResponses().get(0).id());

        assertFalse(serialized.isBlank());
    }
}
~~~

**Lưu ý:** đây là đoạn mã minh họa về codec được định nghĩa ở các phần trước, không phải dependency hoặc module Spring AI có sẵn. Cần đặt các record/lớp trong package hợp lệ, thêm test dependencies và BOM phù hợp để chạy. Theo hướng dẫn workflow của bài học, việc biên soạn không đồng nghĩa đã chạy build/test thực tế.

### 19.2. JUnit: phát hiện result không có call

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolLinkValidatorTest {

    @Test
    void rejectsOrphanResult() {

        List<Message> broken = List.of(
                new UserMessage("Tìm tiến độ"),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "missing-call",
                                        "getProgress",
                                        "{\"completed\":7}")))
                        .build()
        );

        assertThrows(
                IllegalStateException.class,
                () -> ToolLinkValidator
                        .requireCompleteTranscript(broken));
    }
}
~~~

Tạo thêm test thay `getProgress` bằng tên tool khác nhưng giữ ID, hai result cùng ID, thiếu result và tool ID trống. Những trường hợp này phải bị từ chối theo contract strict của validator.

### 19.3. Kiểm thử full-parts cần thêm gì?

| Trường hợp | Điều phải kiểm chứng |
| --- | --- |
| Assistant có text + two tool calls | Giữ đủ ID, type, name, arguments và thứ tự |
| Tool response chứa media | Không bị chuyển thành text-only |
| Tool result `isError=true` | Không bị đổi thành kết quả thành công |
| ReasoningPart có redacted/provider signature | Giữ/không lưu đúng chính sách và có thể replay khi được phép |
| ToolCallPart có `OpaquePayload` | Không xóa payload có ý nghĩa đối với provider |
| UnknownPart xuất hiện | Fail/migrate có kiểm soát, không drop |
| Media reference hết hạn | Bắt lỗi hoặc cấp lại quyền, không để đường dẫn hỏng được replay âm thầm |
| Null text + toolCalls | Assistant tool-call-only vẫn hiện diện |
| Nhiều TextPart xen kẽ | Thứ tự không bị gom lại |
| Metadata `Instant` | Đọc lại đúng kiểu khi schema cam kết |
| JSON có kind/role không hợp lệ | Codec từ chối |
| JSON quá lớn/độ sâu vượt ngưỡng | Từ chối trước khi cấp phát bộ nhớ lớn |
| Đổi thứ tự sequence | Validator/DB phát hiện sai |
| Transcript chỉ có partial tool call | Không được replay như completed turn |

### 19.4. Kiểm thử backend riêng với cùng fixture

Các ca kiểm tra cần chạy trên chính backend được triển khai:

1. Tạo transcript có user, assistant gọi tool, tool response và câu trả lời cuối.
2. Ghi bằng repository mục tiêu.
3. Đọc lại theo conversation ID.
4. So sánh số message, role, sequence, metadata, tool links, parts và payload quan trọng.
5. Restart tiến trình nếu dùng backend bền vững.
6. Thử concurrent writes, retry và một snapshot có nhiều turn.
7. Thử migration schema, message parts mới và dữ liệu phiên bản cũ.
8. Test xóa và quyền truy cập cross-tenant.

**Với JdbcChatMemoryRepository/MongoChatMemoryRepository cũ**, không viết test kỳ vọng cả tool call/result sống sót trong `ChatMemoryRepository.saveAll` — tài liệu hiện hành nói chúng bị lọc. Hãy dùng test này để xác minh giới hạn, rồi chuyển sang Session Memory/JDBC session repository khi cần tính năng đó.

## 20. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Sau restart chỉ còn câu trả lời, mất tool calls | JDBC/Mongo ChatMemoryRepository lọc tool messages | Dùng Session Memory nếu cần log tool đầy đủ |
| Tool result không khớp request | Bỏ `tool_call.id` hoặc tạo lại ID | Giữ nguyên ID và kiểm tra trước replay |
| Model từ chối history khi tiếp tục tool | Mất payload provider, tool result mồ côi hoặc sai thứ tự | Lưu full parts hoặc fail closed |
| Assistant tool-call-only biến mất | Codec bỏ message khi `getText()` null | Kiểm tra `getToolCalls()` và parts |
| Rich tool result mất ảnh/cờ lỗi | Chỉ lưu `getResponses()` | Dùng `getResults()` và codec nested parts |
| Transcript xen kẽ bị đổi thứ tự | Serializer gom các part theo kind | Giữ ordered list, không tự sắp lại |
| Metadata timestamp thành Map/string | Giải mã `Map<String,Object>` không có typed mapping | Dùng schema typed và `Instant` adapter |
| Hibernate/Jackson không dựng lại subtype | Chỉ lưu JSON không có role/discriminator | Explicit DTO và role mapping |
| Lộ mật khẩu trong log | Log `message.toString()` hoặc raw tool results | Redact/log metadata tối thiểu |
| Một user thấy dữ liệu user khác | Thiếu ACL với conversation ID | Kiểm tra tenant/owner trước repository |
| Memory có rất ít message dù model gọi nhiều tool | Memory Advisor mặc định ngoài tool loop | Thiết kế riêng khi cần tool transcript |
| Ghi chồng làm mất lượt | `saveAll` thay snapshot và request đồng thời | Tuần tự hóa/versioning/event log |
| Window cắt mất một phần trao đổi tool | Policy không nhận biết turn hoặc cửa sổ quá nhỏ | Cắt theo lượt hoàn chỉnh |
| Schema v2 đọc nhầm bằng codec v1 | Không kiểm tra `schemaVersion` | Migration có kiểm chứng, unknown version fail |
| Dữ liệu vector vẫn còn sau `clear(id)` | Vector Store là kho riêng | Thêm workflow xóa có phạm vi |
| Media không còn truy cập được | Lưu URL ký tạm thời thay vì object ID | Lưu reference và kiểm tra quyền khi đọc |

### Checklist chẩn đoán

~~~text
[1] Đúng conversation ID/tenant đã xác thực chưa?
[2] Repository đang dùng có hỗ trợ TOOL message không?
[3] Message type và parts được ghi có đủ không?
[4] Sequence/turn boundary có nguyên vẹn?
[5] ToolCall.id có khớp ToolResult.id và name?
[6] Metadata có được khôi phục đúng kiểu?
[7] Có payload/provider fields bị codec làm mất?
[8] Có stream chưa hoàn tất hoặc message lỗi?
[9] Có concurrent saveAll gây mất snapshot?
[10] Có dữ liệu bị lọc bởi window/retention?
[11] Có test restart bằng backend bền vững chưa?
[12] Có lộ dữ liệu nhạy cảm trong JSON/log không?
~~~

## 21. Bài thực hành tổng hợp

**Bối cảnh:** xây dựng một kho lịch sử hội thoại cho gia sư Spring AI có gọi công cụ tiến độ học tập. Sản phẩm phải biết lúc nào có thể khôi phục một lượt hoàn chỉnh, và lúc nào phải từ chối vì thiếu tool metadata.

### Phần A — Phân tích cấu trúc

1. Tạo `UserMessage`, `AssistantMessage` gọi hai tool, `ToolResponseMessage` có hai results và `AssistantMessage` final.
2. In **chỉ các thông tin không nhạy cảm**: role, loại part, message order, tool call IDs và count.
3. Chứng minh `getText()` không đại diện cho toàn bộ nội dung của assistant tool-call-only.
4. Xác định schema cần có để lưu `messageId`, `turnId`, `sequence`, `schemaVersion`, role, parts, metadata.

### Phần B — Text/tool codec

5. Định nghĩa các record DTO ở mục 10.
6. Dùng `DemoPartPolicy` để từ chối media, reasoning, payload và rich tool result trong codec demo.
7. Encode/decode bằng Jackson rồi chạy `ToolLinkValidator.requireCompleteTranscript`.
8. Viết JUnit cho ID mồ côi, mismatch tool name, duplicate ID và missing result.
9. Tạo metadata tag `app.sourceId`; kiểm tra round-trip đúng giá trị.
10. Chứng minh một metadata `Instant` cần codec typed riêng, không được coi như String mà không có quy ước.

### Phần C — Lưu trữ và vận hành

11. Lưu transcript text/tool vào một kho có hỗ trợ bằng bài kiểm thử tích hợp.
12. Với JDBC ChatMemoryRepository cũ, quan sát giới hạn tool message đã được tài liệu mô tả.
13. Thiết kế đường Session Memory/JDBC event log khi cần replay toàn bộ tool history.
14. Mô phỏng hai request cùng ID ghi song song, nêu cách tránh lost update.
15. Mô phỏng người dùng khác biết conversation ID; backend phải chặn trước khi đọc.
16. Đề xuất cơ chế xóa dữ liệu ở repository, event log, Vector Store và file attachments.
17. Tạo bản ghi `schemaVersion=99` và chứng minh codec từ chối hoặc chuyển vào workflow migration, không tự đọc.
18. Với full-parts mở rộng, thêm `ToolResultPart.isError()` và provider payload rồi kiểm chứng không bị mất.

### Tiêu chí hoàn thành

- Đọc/ghi được role và text/tool linkage trong phạm vi codec đã công bố.
- Không âm thầm làm mất loại part không được hỗ trợ.
- Biết khi nào JDBC/Mongo ChatMemoryRepository không đáp ứng yêu cầu.
- Có test round-trip, test lỗi và test restart nếu dùng kho bền vững.
- Bảo vệ conversation/tenant và dữ liệu nhạy cảm.
- Bảo đảm event order, turn boundary, migration và xử lý concurrent writes.
- Phân biệt message memory với log đầy đủ của hệ thống.

## 22. Câu hỏi tự kiểm tra

**1. Vì sao không dùng `getText()` làm format lưu duy nhất?**

Vì nó không biểu diễn đầy đủ role, metadata, media, reasoning và tool calls/results; một assistant chỉ gọi tool có thể không có text.

**2. `MessageType.TOOL` ứng với loại message nào?**

`ToolResponseMessage`. Nó chứa kết quả do công cụ trả, không phải UserMessage.

**3. Có thể dựa vào tên tool để ghép result với request không?**

Không đủ. Hai lần gọi cùng một tool có thể xảy ra trong cùng lượt; cần ID call tương ứng, tên/role/order cũng phải được kiểm tra.

**4. Vì sao không tạo tool call ID mới khi deserialize?**

Vì result đã lưu tham chiếu ID cũ. Đổi ID phá liên kết giữa request và result.

**5. `ToolResponseMessage.getResponses()` có luôn đầy đủ mọi thông tin tool result không?**

Không. Với Spring AI 2.1, nó là view text-only; rich result có nested parts, error flag và provider payload cần `getResults()`.

**6. Khi có `MediaPart` hoặc `UnknownPart`, codec demo nên làm gì?**

Từ chối hoặc chuyển sang codec full-parts có kiểm chứng. Không tự bỏ đi rồi cho rằng đã round-trip.

**7. Vì sao metadata Map không được deserialize tùy tiện?**

Vì giá trị có kiểu phức tạp, dữ liệu nhạy cảm và rủi ro polymorphic deserialization. Cần allowlist/typed DTO và giới hạn kích thước.

**8. Timestamp có thay thế sequence number được không?**

Không đáng tin cậy; timestamp có thể trùng hoặc khác độ chính xác giữa backend. Sequence là hợp đồng thứ tự riêng.

**9. JdbcChatMemoryRepository có lưu tool messages đầy đủ ở Spring AI 2.1 không?**

Không. Tài liệu nói assistant messages chứa tool calls và `ToolResponseMessage` được lọc bỏ khi lưu.

**10. Những repository ChatMemory nào được tài liệu ghi nhận hỗ trợ full tool message set?**

`InMemoryChatMemoryRepository`, `RedisChatMemoryRepository` và `Neo4jChatMemoryRepository`. Cần kiểm thử riêng các part/provider payload cụ thể.

**11. Vị trí Memory Advisor trong tool loop có ảnh hưởng gì?**

Ngoài vòng (mặc định) nó chỉ lưu user và final assistant; trong vòng có thể quan sát tool messages nếu repository hỗ trợ.

**12. `maxMessages=10` có chắc chắn giữ đủ 10 message không?**

Không. Eviction có thể cắt ở ranh giới lượt; nếu một lượt vượt cửa sổ, số message giữ lại có thể thấp hơn.

**13. Vì sao `saveAll` có thể làm mất lịch sử khi hai request song song?**

Vì nó lưu danh sách snapshot thay thế; hai request đọc cùng bản cũ rồi ghi hai bản khác nhau có thể làm mất update trước.

**14. Vì sao codec cần `schemaVersion`?**

Để chọn decoder/migration đúng; thay đổi cấu trúc message qua các phiên bản không được xử lý bằng phỏng đoán.

**15. Session Memory hữu ích như thế nào?**

Nó cung cấp log sự kiện append-only cùng view prompt, hữu ích cho tool history, compaction theo lượt và JDBC persistence.

## 23. Tổng kết

**Tuần tự hóa bộ nhớ hội thoại không phải chỉ lưu văn bản.** Một transcript có thể chứa nhiều role, nội dung có thứ tự, metadata typed, provider payload và chuỗi tool calls/results được liên kết bởi ID.

Khi xây bộ nhớ cho `SPRING_AI_MEMORY_ADVISORS`, hãy giữ các nguyên tắc:

1. **Đúng kiểu và đúng thứ tự:** không đổi ToolResponseMessage thành user text, không xáo part/turn.
2. **Không làm mất dữ liệu âm thầm:** codec chỉ hỗ trợ gì phải công bố rõ, gặp kiểu mới cần fail/migrate.
3. **Tool link nguyên vẹn:** ID, name, arguments, results, error state và provider payload khi cần.
4. **Phù hợp repository:** JDBC/Mongo ChatMemory cũ không lưu tool messages đầy đủ; cân nhắc Session Memory.
5. **An toàn và nhất quán:** kiểm tra owner/tenant, metadata, retention, concurrent writes, schema migration và quyền riêng tư.
6. **Kiểm thử trước khi replay:** round-trip, restart, negative tests và kiểm tra dữ liệu từ nhà cung cấp/model thực tế.

Tư duy này cũng hữu ích khi kết hợp `ChatMemoryRepository`, `VectorStore` và các Advisor trong `ChatClient`: **lưu đúng cấu trúc, chọn đúng phạm vi, rồi mới tối ưu cửa sổ ngữ cảnh và chi phí**.

### Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`/repository, turn-boundary eviction, JDBC/Mongo tool limitations, timestamps, deprecation.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí Memory Advisor, ToolCallingAdvisor, repository compatibility và các vòng gọi công cụ.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `Message`, `MessagePart` và các subtype từ Spring AI 2.1.
- [Spring AI — AssistantMessage.ToolCall Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html): `id`, `type`, `name`, `arguments`.
- [Spring AI — ToolResponseMessage Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html): `getResults()`, `getResponses()` và builder.
- [Spring AI — ToolResultPart Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/part/ToolResultPart.html): ID/name, nested content, `isError` và `OpaquePayload`.
- [Spring AI — ToolCallPart Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/part/ToolCallPart.html): tool call và provider payload.
- [Spring AI — Upgrade to 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): part-level builders, streaming deltas, migration.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log, prompt view, compaction theo lượt, JDBC session repository.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): ChatClient, MessageChatMemoryAdvisor và cấu hình tích hợp.



