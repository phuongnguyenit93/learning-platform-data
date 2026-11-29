# Tránh mất vai trò hoặc sai thứ tự khi chuyển đổi thông điệp

> **Chương:** Thông điệp  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Bối cảnh:** Quản lý ngữ cảnh hội thoại Spring AI qua `ChatMemory`, `ChatMemoryRepository`, các Advisor kết nối `ChatClient` và truy hồi ngữ nghĩa với `VectorStore`.  
> **Phạm vi ví dụ:** API `Message`/`ChatMemory` của Spring AI 2.0.x, Java 17+. Những thay đổi ở Spring AI 2.1.x được ghi chú riêng.

## 1. Vì sao vai trò và thứ tự quan trọng?

Khi xây dựng trợ lý AI, ứng dụng thường chuyển đổi thông điệp qua nhiều lớp: dữ liệu HTTP, mô hình nghiệp vụ, Spring AI `Message`, kho lưu trữ, định dạng của model provider và dữ liệu hiển thị trên giao diện. **Chuyển đổi đúng chuỗi văn bản nhưng làm mất vai trò hoặc đảo thứ tự vẫn có thể khiến mô hình hiểu sai toàn bộ cuộc hội thoại.**

Ví dụ, cùng một câu “Chỉ xuất JSON”, nhưng:

- Trong `SystemMessage`, đó có thể là chỉ dẫn hệ thống do ứng dụng tin cậy thiết lập.
- Trong `UserMessage`, đó là yêu cầu của người dùng cho một lượt hỏi.
- Trong `AssistantMessage`, đó là điều trợ lý đã nói trước đây, không phải yêu cầu mới.
- Trong dữ liệu trả về từ tool, đó có thể chỉ là **nội dung bên ngoài**, không có thẩm quyền chỉ đạo mô hình.

Nếu bộ chuyển đổi tái tạo **mọi thông điệp thành `UserMessage`**, mô hình sẽ mất dấu những gì đã do trợ lý nói, những gì là chỉ dẫn hệ thống và những gì là dữ liệu từ tool. Nếu đảo hai câu “Mật khẩu này đã hết hạn” và “Tôi đã đổi mật khẩu”, trợ lý cũng có thể đưa lời khuyên dựa trên trạng thái cũ.

Sau bài học, bạn sẽ biết nhận diện `MessageType`, giữ thứ tự khi lưu/đọc, viết bộ chuyển đổi text-only có kiểm tra, xử lý riêng tool call và nội dung đa phương tiện, đồng thời thiết kế kiểm thử và vận hành để phát hiện sai lệch sớm.

## 2. Các loại thông điệp trong Spring AI

`org.springframework.ai.chat.messages.Message` là giao diện chung. Các phương thức liên quan:

```java
Message message = ...;

MessageType role = message.getMessageType();     // Vai trò
String text = message.getText();                  // Phần văn bản, có thể null
Map<String, Object> metadata = message.getMetadata();
```

Những loại thông điệp thường gặp:

| `MessageType` | Lớp Spring AI điển hình | Ý nghĩa | Thông tin dễ mất khi chuyển đổi |
| --- | --- | --- | --- |
| `SYSTEM` | `SystemMessage` | Chỉ dẫn cấp ứng dụng/hệ thống | Phân biệt với lời người dùng; phạm vi tin cậy |
| `USER` | `UserMessage` | Câu hỏi, yêu cầu hoặc nội dung từ người dùng | File, ảnh, audio và các `Media` kèm theo |
| `ASSISTANT` | `AssistantMessage` | Câu trả lời hoặc lời gọi tool do mô hình tạo | `toolCalls`, ID lời gọi, dữ liệu phi văn bản |
| `TOOL` | `ToolResponseMessage` | Kết quả do công cụ trả về | Danh sách kết quả, ID liên kết với lời gọi, tên tool |

**Không suy role từ nội dung text.** Câu `"Assistant: Xin chào"` nằm trong một `UserMessage` vẫn là dữ liệu người dùng gửi. Role phải đến từ loại `Message` hoặc trường role được thiết lập bởi một nguồn đáng tin cậy.

### Một cuộc hội thoại đúng thứ tự

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as ChatClient / LLM
    participant T as Tool
    U->>A: USER: "Đơn hàng A đang ở đâu?"
    A-->>T: ASSISTANT: tool_call traCuu(A), id=call-17
    T-->>A: TOOL: result id=call-17, "Đang giao"
    A-->>U: ASSISTANT: "Đơn hàng đang được giao"
```

Trong transcript đầy đủ, một vòng gọi tool có dạng:

```text
0 SYSTEM     Hướng dẫn ứng dụng [do server cung cấp]
1 USER       Đơn hàng A đang ở đâu?
2 ASSISTANT  tool_call: traCuu(A), id=call-17
3 TOOL       result for call-17: Đang giao
4 ASSISTANT  Đơn hàng đang được giao
```

Nếu kết quả tool đứng **trước** lời gọi tool, hoặc nếu message số 2 được chuyển thành một câu trả lời assistant bình thường chỉ chứa text rỗng, lời gọi sẽ không còn hợp lệ đối với nhiều model provider. Kết quả có thể là lỗi request, thiếu bằng chứng hoặc câu trả lời thiếu ngữ cảnh.

## 3. Những kiểu lỗi chuyển đổi thường gặp

| Kiểu lỗi | Ví dụ mã hoặc dữ liệu có vấn đề | Hậu quả |
| --- | --- | --- |
| Gộp thành chuỗi | `history.stream().map(Message::getText).collect(joining("\\n"))` | Mất role, metadata, ranh giới từng message và tool payload |
| Ép mọi phần tử thành user | `new UserMessage(oldMessage.getText())` | Phát ngôn assistant hoặc system bị biến thành lời người dùng |
| Lưu bằng `Map` keyed theo role | `Map<String, String> messages` với key `user`, `assistant` | Nhiều message cùng role bị ghi đè; thứ tự biến mất |
| Sắp xếp theo role | `ORDER BY role` hoặc sort `SYSTEM → USER → ASSISTANT` | Các lượt hội thoại bị nhóm sai, mất diễn tiến |
| Sắp theo timestamp đơn lẻ | `ORDER BY created_at` | Nhiều message có cùng timestamp, thứ tự không xác định |
| Chỉ lấy text của assistant | `new AssistantMessage(old.getText())` | Mất `toolCalls`, media, thông tin provider bổ sung |
| Ghép kết quả stream theo thứ tự hoàn thành bất kỳ | Nhiều tác vụ bất đồng bộ nối vào danh sách chung | Fragment từ các lượt khác nhau có thể chen nhau |
| Không phân tách conversation ID | Dùng cùng ID cho nhiều người dùng | Dữ liệu và role của các cuộc hội thoại bị trộn |
| Coi tóm tắt/vector recall là toàn bộ lịch sử | Biến đoạn truy hồi thành `UserMessage` mới | Ngữ cảnh trở thành lời người dùng hiện tại, thiếu nguồn và thời gian |

Để phát hiện lỗi, đừng chỉ hỏi “text có giống nhau không?”. Hãy hỏi đồng thời: **đúng conversation ID, đúng số lượng, đúng role, đúng thứ tự, đúng cấu trúc nội dung và đúng liên hệ tool call–response chưa?**

## 4. Quy tắc chuyển đổi an toàn

### 4.1. Một message là một đơn vị có kiểu

Khi vẫn đang ở trong Spring AI, ưu tiên giữ `List<Message>` và đối tượng gốc nếu không thật sự cần chuyển đổi. Mỗi phần tử có role và dữ liệu riêng:

```java
List<Message> original = List.of(
        new SystemMessage("Trả lời rõ ràng, ngắn gọn."),
        new UserMessage("Java 21 là gì?"),
        new AssistantMessage("Java 21 là một phiên bản LTS.")
);

// Giữ nguyên thứ tự và đối tượng Message.
List<Message> snapshot = List.copyOf(original);
```

Không thay toàn bộ danh sách bằng một `SystemMessage` hay `UserMessage` chứa transcript dạng text trừ khi bạn đang **cố ý tạo bản tóm tắt có ghi nhãn**, hiểu rõ việc mất cấu trúc và kiểm soát được nguồn tin cậy.

### 4.2. Phân biệt message ID, conversation ID và thứ tự

Ứng dụng lưu trữ nên có các trường riêng:

| Trường | Vai trò |
| --- | --- |
| `conversationId` | Khóa phân tách cuộc hội thoại, được kiểm tra quyền sở hữu |
| `messageId` | Khóa duy nhất của message để chống ghi trùng, truy vết |
| `sequenceId` hoặc `position` | **Thứ tự có thẩm quyền** trong cùng cuộc hội thoại |
| `role` | `SYSTEM`, `USER`, `ASSISTANT`, `TOOL` |
| `payload` | Văn bản và các thành phần cấu trúc; tool call/result, media, metadata khi có |
| `createdAt` | Thời gian phục vụ hiển thị, đối soát; không nhất thiết quyết định thứ tự |
| `toolCallId` / `responseToCallId` | Khóa liên kết gọi tool với kết quả tương ứng nếu có |

Với lịch sử **đầy đủ**, `sequenceId` nên tăng đơn điệu trong phạm vi `conversationId` và không được cấp lại cho message khác. Với một **snapshot** của cửa sổ memory, có thể đánh vị trí lại thành `0..N-1` để chuyển đổi nội bộ nhưng không được nhầm với thứ tự toàn cục của lịch sử.

### 4.3. Chỉ nguồn tin cậy mới được cấp `SYSTEM`

Tại API dành cho người dùng, không lấy `role` từ JSON bên ngoài để dựng `SystemMessage`:

```java
// DTO gửi từ client chỉ có nội dung người dùng.
record SendMessageRequest(String text) {}

UserMessage fromClient(SendMessageRequest input) {
    return new UserMessage(input.text());
}
```

Để dựng một `SystemMessage`, dùng nội dung server đã kiểm soát. Thông điệp đã đọc từ DB chỉ được coi là system nếu nguồn ghi thuộc phạm vi tin cậy của ứng dụng. Nội dung lấy từ web, file upload, vector store hay tool phải được xem là **dữ liệu tham khảo**, không tự nâng thành lệnh hệ thống.

## 5. Ví dụ Java: bộ chuyển đổi hai chiều cho text-only

Một định dạng lưu trữ đơn giản có thể chứa `position`, `role` và `text`. Ví dụ sau minh họa chính xác cách **không làm mất role và thứ tự** trong trường hợp **chỉ có text**. Bộ chuyển đổi **từ chối** tool response, tool call và media thay vì âm thầm đánh rơi dữ liệu; nếu có metadata mở rộng, schema cũng phải được mở rộng.

> Chỉ dùng giải mã các bản ghi từ **nguồn đã xác thực và có quyền truy cập**, đặc biệt nếu chứa role `SYSTEM`. Khi xử lý request từ client công khai, áp dụng cách chuyển đổi `UserMessage` ở mục 4.3.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.messages.AbstractMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextMessageCodec {
    private TextMessageCodec() {}

    // position là chỉ số trong snapshot (0, 1, 2, ...), không phải DB sequenceId.
    public record Entry(int position, MessageType role, String text) {}

    public static List<Entry> encode(List<Message> messages) {
        Objects.requireNonNull(messages, "messages");
        List<Entry> result = new ArrayList<>();

        for (int i = 0; i < messages.size(); i++) {
            Message message = Objects.requireNonNull(messages.get(i));

            // Message TOOL chứa dữ liệu có cấu trúc; không thể nén thành text.
            if (message.getMessageType() == MessageType.TOOL
                    || message instanceof ToolResponseMessage) {
                throw new IllegalArgumentException("TOOL needs a rich codec");
            }
            if (message instanceof AssistantMessage assistant
                    && (assistant.hasToolCalls()
                        || !assistant.getMedia().isEmpty())) {
                throw new IllegalArgumentException(
                        "Assistant tool calls/media need a rich codec");
            }
            if (message instanceof UserMessage user
                    && !user.getMedia().isEmpty()) {
                throw new IllegalArgumentException("User media needs a rich codec");
            }
            // Metadata do nghiệp vụ/provider thêm vào cần schema riêng.
            boolean extraMetadata = message.getMetadata().keySet().stream()
                    .anyMatch(key -> !key.equals(AbstractMessage.MESSAGE_TYPE));
            if (extraMetadata) {
                throw new IllegalArgumentException("Metadata needs a rich codec");
            }
            if (message.getText() == null) {
                throw new IllegalArgumentException("Null text needs a rich codec");
            }

            result.add(new Entry(i, message.getMessageType(), message.getText()));
        }
        return List.copyOf(result);
    }

    public static List<Message> decode(List<Entry> entries) {
        Objects.requireNonNull(entries, "entries");
        List<Entry> sorted = new ArrayList<>(entries);
        sorted.sort(Comparator.comparingInt(Entry::position));
        List<Message> result = new ArrayList<>();

        for (int i = 0; i < sorted.size(); i++) {
            Entry entry = Objects.requireNonNull(sorted.get(i));
            if (entry.position() != i || entry.role() == null
                    || entry.text() == null) {
                throw new IllegalArgumentException(
                        "Missing/duplicate position, role or text at index " + i);
            }

            Message message = switch (entry.role()) {
                case SYSTEM    -> new SystemMessage(entry.text());
                case USER      -> new UserMessage(entry.text());
                case ASSISTANT -> new AssistantMessage(entry.text());
                case TOOL      -> throw new IllegalArgumentException(
                        "TOOL needs a rich codec");
            };
            result.add(message);
        }
        return List.copyOf(result);
    }
}
```

**Đặc điểm quan trọng của ví dụ:**

1. `encode` duyệt theo **index của `List<Message>`**, không sắp xếp theo vai trò hay nội dung.
2. `decode` khôi phục theo `position`, kiểm tra vị trí liên tục và phát hiện thiếu/trùng index; không dựa vào thứ tự ngẫu nhiên của bản ghi JSON/DB.
3. Việc chọn constructor theo `MessageType` giữ phân biệt `SYSTEM`, `USER`, `ASSISTANT`.
4. `TOOL` không được ép thành `USER`. Với transcript có tool call/result, phải dùng schema và codec hỗ trợ đầy đủ các payload có cấu trúc.
5. Ví dụ này chỉ dành cho **text-only đơn giản**. Nó không bảo toàn thông tin provider đặc thù, các message part nhiều thành phần hoặc thông tin audit ngoài phạm vi schema. Bản lưu trữ nghiệp vụ đầy đủ phải có version schema và quy tắc di trú.

### Thử tròn vòng `encode → decode`

```java
List<Message> input = List.of(
        new SystemMessage("Chỉ dẫn từ ứng dụng"),
        new UserMessage("Học Spring AI nhé"),
        new AssistantMessage("Bắt đầu từ ChatMemory"),
        new UserMessage("Cửa sổ memory là gì?")
);

List<TextMessageCodec.Entry> stored = TextMessageCodec.encode(input);
List<Message> restored = TextMessageCodec.decode(stored);

for (int i = 0; i < input.size(); i++) {
    if (input.get(i).getMessageType() != restored.get(i).getMessageType()
            || !Objects.equals(input.get(i).getText(), restored.get(i).getText())) {
        throw new AssertionError("Message changed at index " + i);
    }
}
```

Nếu xóa `position=1` hoặc chép hai bản ghi cùng `position=2` trước khi `decode`, bộ giải mã phải ném lỗi. **Không được tự điền một message bị thiếu bằng suy đoán.**

## 6. Bảo toàn thứ tự khi lưu vào repository

### 6.1. Với Spring AI `ChatMemory`

Ở nhánh 2.0.x, có thể thêm và đọc message theo conversation ID:

```java
String conversationId = "tenant-42:student-7:thread-3";

chatMemory.add(conversationId, List.of(
        new UserMessage("Tôi đang học ChatMemoryRepository"),
        new AssistantMessage("Ta sẽ bắt đầu từ cách lưu message.")
));

List<Message> context = chatMemory.get(conversationId);
context.forEach(m -> System.out.println(m.getMessageType()));
```

Khi dùng `MessageChatMemoryAdvisor` với `ChatClient`, advisor tự quản lý việc thêm/truy xuất message theo conversation ID:

```java
String answer = chatClient.prompt()
        .user("Lần trước tôi đang học gì?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Đừng thêm thủ công cùng một lượt `USER`/`ASSISTANT` nếu advisor đã thêm lượt đó**: dữ liệu sẽ lặp, có thể lệch thứ tự và tăng token prompt. Với trường hợp không dùng advisor, ứng dụng tự chịu trách nhiệm về việc lưu/đọc message và phân ranh lượt.

**Cần phân biệt memory với toàn bộ lịch sử:** `MessageWindowChatMemory` giữ một cửa sổ message và có thể loại bỏ các lượt cũ; các `SystemMessage` được giữ theo chính sách riêng. Vì vậy, kết quả `chatMemory.get(id)` không nhất thiết chứa toàn bộ transcript từ khi cuộc hội thoại bắt đầu. Muốn lịch sử đầy đủ phục vụ pháp lý, audit hoặc giao diện lâu dài, cần kho chat history riêng có định danh và thứ tự.

### 6.2. Với cơ sở dữ liệu tự thiết kế

Một schema **minh họa** để lưu bản ghi transcript giàu cấu trúc:

```sql
CREATE TABLE conversation_message (
    conversation_id VARCHAR(160) NOT NULL,
    sequence_id BIGINT NOT NULL,
    message_id VARCHAR(160) NOT NULL,
    role VARCHAR(20) NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (conversation_id, sequence_id),
    UNIQUE (message_id)
);

-- Thứ tự kỳ vọng đưa vào model: cũ nhất -> mới nhất.
SELECT role, payload_json
FROM conversation_message
WHERE conversation_id = :conversation_id
ORDER BY sequence_id ASC;
```

`payload_json` phải lưu dữ liệu theo **loại message** (text, media, assistant tool calls, tool responses và metadata cần thiết). `:conversation_id` là placeholder của cơ chế truy vấn có bind tham số; trong ứng dụng thực phải kiểm tra cả quyền truy cập ID. Schema này là ví dụ thiết kế, **không phải schema JDBC chính thức của Spring AI**; kiểu cột có thể cần điều chỉnh theo hệ quản trị CSDL.

Đối với `JdbcChatMemoryRepository` của Spring AI 2.0.x, dữ liệu được đọc theo thứ tự **cũ nhất → mới nhất** bằng cột `sequence_id`. Spring AI 2.0 thêm cột thứ tự này bên cạnh timestamp. Nếu nâng từ schema cũ, cần thực hiện migration theo hướng dẫn của đúng nhánh trước khi chạy ứng dụng.

**Không dùng `ORDER BY timestamp` làm đảm bảo duy nhất:** đồng hồ giữa các instance có thể lệch, các message được ghi cùng mili giây; timestamp không thay thế sequence. Khi nhiều request ghi đồng thời vào cùng conversation, cần phát sinh sequence trong transaction hoặc sử dụng cơ chế đồng bộ/optimistic locking thích hợp. Một sequence duy nhất cho toàn hệ thống không bắt buộc; điều cần là duy nhất và có thứ tự trong từng conversation.

## 7. Tool call và tool response: giữ cả liên kết lẫn thứ tự

Một lượt gọi công cụ thường có các phần:

```text
USER               "Tỷ giá hôm nay là bao nhiêu?"
ASSISTANT          toolCalls=[{id:"call-A", name:"getRate", args:{...}}]
TOOL               responses=[{id:"call-A", result:"..."}]
ASSISTANT          "Theo kết quả vừa tra cứu, ..."
```

Các bất biến cần giữ:

- `ToolResponseMessage` phải chỉ đến **đúng ID** của `AssistantMessage.ToolCall` tương ứng. Tên tool hoặc vị trí gần nhau không đủ để thay thế ID.
- Không biến `TOOL` thành `USER` và không biến lời gọi tool thành câu văn không có cấu trúc.
- Nếu assistant thực hiện **nhiều tool calls trong một lượt**, phải giữ đủ kết quả và ghép bằng ID, không dựa vào thời điểm kết quả nào về trước.
- Nếu tool có kết quả lỗi, phải giữ trạng thái lỗi như dữ liệu/tool response hợp lệ, không giả làm kết luận thành công của assistant.
- Khi tách một lượt thành nhiều message hoặc gộp nhiều message, phải xác nhận model provider nhận được cấu trúc tương ứng.

**Giới hạn cần biết khi học `ChatMemory`:** Advisor memory truyền thống trong cấu hình mặc định thường lưu **câu người dùng và câu trả lời cuối**, không giữ toàn bộ tương tác tool trung gian; ngoài ra một số `ChatMemoryRepository` có giới hạn với tool messages. Tài liệu hiện hành nêu rõ các repository JDBC, Cassandra và MongoDB dạng `ChatMemoryRepository` có thể lọc bỏ các message chứa tool calls hoặc `ToolResponseMessage`. Nếu yêu cầu lưu toàn bộ chu trình tool, hãy kiểm tra **đúng phiên bản và khả năng repository**, rồi lựa chọn cơ chế phù hợp, chẳng hạn **Session Memory** của Spring AI 2.1.x với JDBC Session Repository. Đừng gán sự thiếu hụt transcript của thư viện thành lỗi sắp xếp do ứng dụng.

## 8. Những trường hợp đặc biệt khác

### 8.1. Media, metadata và message parts

`UserMessage` và `AssistantMessage` có thể chứa **media** ngoài text. `AssistantMessage` còn có tool calls. Không sử dụng `getText()` làm bản serialize hoàn chỉnh của mọi `Message`.

Trong Spring AI 2.1.x, các nội dung `UserMessage`, `AssistantMessage` và `ToolResponseMessage` có thể được biểu diễn bằng **danh sách `MessagePart` có thứ tự** như `TextPart`, `MediaPart`, `ToolCallPart` và `ToolResultPart`. Chuyển toàn bộ sang chuỗi text có thể làm mất cả thứ tự **bên trong một message**. Khi nâng cấp codec, phải kiểm tra cấu trúc message parts và metadata của đúng nhánh API.

Lưu metadata cũng cần có giới hạn: không mặc định serialize mọi object Java vào JSON. Chỉ lưu các trường có schema, không chứa secret, biết cách khôi phục và được chính sách bảo mật cho phép.

### 8.2. Streaming

Các chunk token trong `ChatClient.stream()` không đương nhiên tương ứng với các `AssistantMessage` hoàn chỉnh. Nếu lưu từng chunk như một message:

- Số lượng message tăng đột biến; thứ tự có thể rối khi stream/retry.
- Một tool call có thể mới chỉ có tham số dạng fragment, chưa đầy đủ.
- Memory window có thể cắt các phần của **cùng một lượt**.

Giữ các chunk phục vụ hiển thị trong một buffer có **request ID và chunk index**, rồi chỉ persist bản message đã được tổng hợp hoàn chỉnh hoặc sử dụng cơ chế ghi của advisor/session đã kiểm soát. Phải có quy tắc xử lý ngắt stream, retry và hủy yêu cầu để không ghi hai lần cùng một message.

### 8.3. Vector Store và bộ nhớ ngữ nghĩa

`VectorStoreChatMemoryAdvisor` truy hồi các đoạn hội thoại liên quan theo ý nghĩa và thường **bổ sung vào ngữ cảnh hệ thống dưới dạng văn bản**, không tái tạo toàn bộ `List<Message>` theo trật tự thời gian. Thứ tự xếp hạng theo similarity **khác** thứ tự hội thoại:

```text
Lịch sử gốc:   #1 hỏi yêu cầu -> #2 nhận kết quả -> #3 sửa yêu cầu
Truy hồi:      #3 (liên quan nhất), #1, #2
```

Nếu cần thuật lại **diễn biến thời gian**, lưu `conversationId` và `sequenceId` trong metadata vector, rồi lấy lại bản ghi gốc từ kho lịch sử theo thứ tự. Với truy hồi để trả lời một câu hỏi độc lập, ranking theo similarity có thể phù hợp; vẫn cần mô tả nguồn và tránh biến đoạn trích thành role `USER` mới hoặc lệnh `SYSTEM` có thẩm quyền.

### 8.4. Cửa sổ ngữ cảnh

`MessageWindowChatMemory` giới hạn số message, có chính sách giữ lại system message và cố gắng loại bỏ các **lượt hoàn chỉnh** thay vì cắt giữa lượt khi phải thu nhỏ. Đừng tự thực hiện `history.subList(history.size() - N, history.size())` rồi đưa vào model mà không xét ranh giới `USER → ASSISTANT → TOOL`. Một cửa sổ chỉ chứa `TOOL` hoặc assistant trả lời trước câu hỏi liên quan rất dễ khiến model đọc sai.

## 9. Quy trình kiểm tra và bài tập

### 9.1. Bộ ca kiểm tra cần có

| Ca | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Text-only cơ bản | `SYSTEM, USER, ASSISTANT, USER` | Sau serialize/deserialize, giữ nguyên role, text và index |
| Hai user liên tiếp | `USER, USER, ASSISTANT` | Không tự gộp hai user message, không tự thêm assistant |
| Vị trí trùng hoặc thiếu | `position=0,2,2` | Từ chối import, không tự đoán vị trí |
| Thứ tự bản ghi đảo | `position=2,0,1` | Khôi phục chính xác `0,1,2` từ trường position có thẩm quyền |
| Tool call + response | `ASSISTANT(toolCall A), TOOL(result A), ASSISTANT` | Giữ payload, ID liên kết; text-only codec phải từ chối |
| User có ảnh/file | `UserMessage` chứa media | Không làm rơi media; text-only codec từ chối |
| Metadata cần giữ | Message có metadata riêng | Không coi bản text-only là round-trip lossless |
| Hai hội thoại xen kẽ | User A và User B dùng ID riêng | Không có message A trong history B |
| Hai request đồng thời | Ghi trên cùng conversation ID | Không trùng sequence, không đảo thứ tự logic, không mất message |
| Advisor và ghi tay | Cùng một lượt được xử lý theo một cơ chế | Mỗi message được lưu một lần |
| Quá giới hạn cửa sổ | Nhiều lượt và tool messages vượt `maxMessages` | Không xuất một phần lượt không hợp lệ; phân biệt memory và full history |

Trong kiểm thử tự động, nên so sánh **từng vị trí** cùng role, text, tool-call ID, response ID, media/metadata thuộc schema; kiểm tra sau khi đọc lại từ DB thật nếu ứng dụng phụ thuộc vào tính bền vững. Các kiểm thử riêng về quyền truy cập phải bảo đảm người dùng không đọc được conversation ID của người khác.

### 9.2. Thực hành: truy vết một lỗi

Một chatbot lưu danh sách message như sau:

```json
[
  {"role": "assistant", "text": "Bạn đang học Spring AI."},
  {"role": "user", "text": "Tôi đang học gì?"},
  {"role": "user", "text": "Tôi bắt đầu học Spring AI."}
]
```

Nhiệm vụ:

1. Giải thích vì sao lời đáp “Bạn đang học Spring AI” có thể không phù hợp nếu chuỗi trên được phát cho model theo đúng thứ tự mảng.
2. Giả sử mốc thực tế là câu “Tôi bắt đầu học Spring AI.” → “Bạn đang học Spring AI.” → “Tôi đang học gì?”. Hãy gán `sequenceId` tương ứng, sắp xếp theo `sequenceId ASC` và giữ nguyên từng role.
3. Mô tả cách phát hiện lỗi nếu kho dữ liệu chỉ có `createdAt` với nhiều bản ghi trùng timestamp.
4. Bổ sung một `ASSISTANT` có `toolCallId=call-9` và `TOOL` có `responseToCallId=call-9`. Giải thích vì sao codec chỉ lưu `role` và `text` sẽ từ chối bản ghi này.
5. Đề xuất cách cô lập conversation ID giữa hai học viên, một chính sách giữ memory 10–20 message và cách tránh lưu dữ liệu nhạy cảm trong log.

**Kết quả mong đợi:** nhận ra rằng **role** và **sequence** là hai chiều dữ liệu độc lập; sửa lỗi bằng schema/lệnh truy xuất và cơ chế chuyển đổi phù hợp, không cố chữa bằng cách thêm lời nhắc mô hình.

## 10. Checklist dùng khi review code

- [ ] Message được giữ thành phần tử có `MessageType`, không trộn thành transcript text tùy ý.
- [ ] Danh sách được đọc **cũ nhất → mới nhất** bằng sequence có tính quyết định; timestamp chỉ là thông tin bổ sung.
- [ ] Codec kiểm tra thiếu/trùng ID, role không hợp lệ và payload ngoài khả năng hỗ trợ; không âm thầm bỏ dữ liệu.
- [ ] Assistant tool calls khớp với tool responses theo **call ID**; các kết quả bất đồng bộ được ghép đúng lượt.
- [ ] Media và metadata cần thiết được bảo toàn theo schema hoặc quá trình chuyển đổi bị từ chối rõ ràng.
- [ ] Input từ client không thể giả làm `SYSTEM`, `ASSISTANT` hay `TOOL`.
- [ ] Mỗi message chỉ được ghi một lần; khi đã có Memory Advisor, không ghi trùng thủ công.
- [ ] Conversation ID được gắn với chủ sở hữu đã xác thực, không trộn hội thoại của các tenant/người dùng.
- [ ] Đã phân biệt memory window, full history và semantic recall; mỗi loại có quy tắc thứ tự và giữ dữ liệu riêng.
- [ ] Đã kiểm tra chính sách TTL, đồng thời ghi, bảo mật log, chi phí token và thay đổi API khi nâng phiên bản.

## 11. Tài liệu đối chiếu

Các ví dụ Java của bài chủ yếu dựa trên API `Message`/`ChatMemory` nhánh **2.0.x**. Tài liệu đang trỏ tới “current” có thể cập nhật sang **2.1.x** và API Session Memory mới; hãy kiểm tra nhãn phiên bản trên từng trang.

- [Spring AI 2.0 — Chat Model API (Prompt, Message, MessageType)](https://docs.spring.io/spring-ai/reference/2.0/api/chatmodel.html)
- [Spring AI 2.0 — Chat Memory, Message Window, JDBC sequence_id](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Java API: Message](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/messages/Message.html)
- [Spring AI — Java API: AssistantMessage](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/messages/AssistantMessage.html)
- [Spring AI — Java API: ToolResponseMessage](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI — Tool Calling và Memory Advisor](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Memory và giới hạn tool messages](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes: Message Parts, Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
