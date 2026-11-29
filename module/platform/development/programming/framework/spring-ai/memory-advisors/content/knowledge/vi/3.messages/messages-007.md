# Khả năng lưu và khôi phục từng loại thông điệp theo kho lưu trữ

## 1. Mục tiêu và phạm vi

Trong một ứng dụng Spring AI, việc gọi `ChatClient` thành công chưa đủ để tạo ra một cuộc hội thoại nhiều lượt. Ứng dụng còn phải **lưu đúng thông điệp**, **khôi phục đúng loại và thứ tự thông điệp** rồi đưa chúng trở lại prompt phù hợp. Nếu một kho lưu trữ chỉ giữ được văn bản cuối cùng nhưng mất yêu cầu gọi công cụ, dữ liệu media hoặc metadata, câu trả lời tiếp theo có thể thiếu ngữ cảnh dù truy vấn kho vẫn trả về kết quả.

Sau bài học, bạn sẽ:

- Phân biệt `SystemMessage`, `UserMessage`, `AssistantMessage` và `ToolResponseMessage` cùng dữ liệu đặc thù đi kèm.
- Hiểu đường đi của message qua `ChatMemory`, `MessageWindowChatMemory` và `ChatMemoryRepository`.
- Thực hành lưu/đọc lại thông điệp, xác định phần dữ liệu bị cắt bởi cửa sổ và phần bị kho lưu trữ loại bỏ.
- So sánh khả năng lưu tool messages của InMemory, JDBC, Cassandra, MongoDB, Redis và Neo4j.
- Thiết kế phép kiểm chứng *round-trip* khi đổi backend và tránh lộ dữ liệu giữa các `conversationId`.

**Lưu ý phiên bản:** Ví dụ dưới đây minh họa mô hình `ChatMemory` trong Spring AI 1.1.x/2.0.x và vẫn có thể dùng để đọc hiểu API cũ ở 2.1.0. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` bị đánh dấu *deprecated* để nhường chỗ cho **Session Memory**, dự kiến loại bỏ ở 3.0.0. Những tuyên bố về hỗ trợ từng backend được đối chiếu với tài liệu Spring AI 2.1.0; phiên bản dependency cụ thể của ứng dụng cần được xác nhận riêng.

## 2. “Thông điệp” gồm những gì?

Trong Spring AI, `Message` cung cấp `getMessageType()`, `getText()` và `getMetadata()`. Nội dung được phân biệt bằng **vai trò** (`MessageType`), còn thông điệp đa phương thức hoặc gọi công cụ có thể chứa các phần dữ liệu ngoài chuỗi văn bản.

| Loại message | Nguồn / nhiệm vụ | Điều cần giữ khi khôi phục |
| --- | --- | --- |
| `SystemMessage` (`SYSTEM`) | Quy tắc và ngữ cảnh chỉ đạo do ứng dụng tạo | Đúng vai trò, chỉ dẫn hiện hành; không trộn vào nội dung người dùng. |
| `UserMessage` (`USER`) | Câu hỏi hoặc yêu cầu từ người dùng | Text, metadata và tham chiếu/khối media nếu có. |
| `AssistantMessage` (`ASSISTANT`) | Phản hồi của mô hình | Text, metadata và danh sách tool calls nếu mô hình yêu cầu gọi công cụ. Một message vẫn mang vai trò `ASSISTANT` dù có tool calls. |
| `ToolResponseMessage` (`TOOL`) | Kết quả trả về sau khi ứng dụng thực thi công cụ | Liên hệ giữa tool call và tool response, tên công cụ, nội dung kết quả, thứ tự trong lượt. |

Ví dụ một lượt dùng công cụ:

```text
SYSTEM     Bạn hỗ trợ tra cứu đơn hàng.
USER       Đơn #A102 đang ở đâu?
ASSISTANT  [tool call: getOrderStatus("A102"), id=call-01]
TOOL       [call-01 -> "Đang giao, dự kiến ngày mai"]
ASSISTANT  Đơn #A102 đang được giao ...
```

Nếu khôi phục thiếu `TOOL` hoặc mất `call-01`, mô hình sẽ không còn đầy đủ chuỗi tác vụ. Ngược lại, nếu ứng dụng chỉ muốn lưu câu hỏi và câu trả lời cuối cùng để tiếp tục hội thoại thông thường, transcript công cụ có thể không cần thiết. Đây là quyết định thiết kế, không thể suy ra chỉ từ việc “đã bật memory”.

### Không đồng nhất text với toàn bộ message

- **Metadata:** Có thể chứa thời điểm, nhãn nghiệp vụ hoặc thông tin của nhà cung cấp. Không phải repository nào cũng bảo toàn mọi key/value khi tuần tự hóa.
- **Media:** `UserMessage` có thể kèm ảnh, âm thanh hoặc tài liệu. Việc lấy lại `getText()` thành công không chứng tỏ media đã được lưu, cũng không chứng tỏ liên kết media còn truy cập được.
- **Tool calls và các message parts:** Với API mới hơn, một thông điệp còn có danh sách `MessagePart` như `TextPart`, `ToolCallPart`, `ToolResultPart`, `MediaPart`. Khi kiểm thử, phải xác minh dữ liệu cấu trúc, thứ tự phần và mối liên hệ giữa các lời gọi.
- **Role:** Không nên chuyển mọi thông điệp thành `new UserMessage(message.getText())` khi khôi phục: thao tác này làm mất khác biệt giữa chỉ dẫn hệ thống, kết quả công cụ và lời nói của trợ lý.

## 3. Luồng lưu và khôi phục của `ChatMemory`

```mermaid
flowchart TD
  A["Message mới + conversationId"] --> B["ChatMemory.add(id, messages)"]
  B --> C["ChatMemoryRepository.findByConversationId(id)"]
  C --> D["MessageWindowChatMemory xử lý cửa sổ"]
  D --> E["ChatMemoryRepository.saveAll(id, danh sách mới)"]
  E --> F["Kho: RAM / SQL / NoSQL / Redis / Neo4j"]
  F --> G["ChatMemory.get(id)"]
  G --> H["Danh sách Message đã khôi phục"]
  H --> I["MessageChatMemoryAdvisor -> ChatClient / ChatModel"]
```

Chức năng khác nhau ở hai tầng:

1. **`ChatMemory` là chính sách ngữ cảnh.** `MessageWindowChatMemory` quyết định giữ bao nhiêu message và loại nào bị loại khỏi cửa sổ.
2. **`ChatMemoryRepository` là tầng lưu trữ.** Backend quyết định cách tuần tự hóa, tính bền vững, thứ tự truy xuất và loại message nào thật sự lưu được.
3. **Advisor quyết định thông điệp nào được gửi tới memory.** Một repository hỗ trợ tool messages vẫn không lưu được chúng nếu advisor chưa từng nhìn thấy chúng.

Các thao tác cốt lõi:

```java
chatMemory.add(conversationId, message);           // một message
chatMemory.add(conversationId, listOfMessages);    // nhiều message
List<Message> context = chatMemory.get(conversationId);
chatMemory.clear(conversationId);

List<Message> raw = repository.findByConversationId(conversationId);
repository.saveAll(conversationId, raw);           // ghi lại toàn bộ snapshot
repository.deleteByConversationId(conversationId);
```

**Chú ý:** `ChatMemoryRepository.saveAll(id, messages)` có ngữ nghĩa lưu/thay thế toàn bộ danh sách hiện hành của conversation, không phải lệnh `INSERT` để thêm một message mới. Khi dùng `MessageWindowChatMemory.add`, Spring AI thường đọc danh sách hiện tại, tính cửa sổ, rồi gọi `saveAll` với kết quả đã xử lý. Gọi `repository.saveAll` trực tiếp để bổ sung message mà chỉ truyền message mới sẽ làm mất những message trước đó.

### `MessageWindowChatMemory` và ngoại lệ của system message

Với `maxMessages(6)`, giả sử lưu một system message và ba lượt gồm mỗi lượt một user/assistant, tổng cộng có 7 message. Khi cắt cửa sổ, Spring AI giữ `SystemMessage` và ưu tiên loại bỏ **nguyên lượt cũ**, để phần lịch sử còn lại bắt đầu tại một `UserMessage`. Vì vậy kết quả có thể ít hơn giới hạn 6 message; không nên hiểu 6 message là 6 lượt hoặc 6 cặp hỏi–đáp.

Nếu thêm một `SystemMessage` mới khác với bản cũ, `MessageWindowChatMemory` loại bỏ những system message trước đó để dùng chỉ dẫn mới. Các system message được bảo vệ trước cơ chế cắt cửa sổ thông thường; chúng không trở thành bản ghi lịch sử system prompt vĩnh viễn.

Trong ứng dụng dùng `ChatClient.defaultSystem(...)`, hướng dẫn hệ thống thường được dựng thành prompt ở tầng client. Không mặc định kết luận mọi system prompt sẽ được advisor ghi lại trong `ChatMemory`; nếu muốn kiểm tra điều này, hãy quan sát trực tiếp `chatMemory.get(id)`.

## 4. Thực hành lưu và đọc lại theo đúng vai trò

Ví dụ Java thuần sau dùng `InMemoryChatMemoryRepository`, không cần API key hay lệnh gọi mô hình. Hãy sử dụng dependency Spring AI thuộc nhánh cung cấp các lớp `ChatMemory` nêu trong bài.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageRestoreDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(6)
                .build();

        String conversationId = "user-01:course-07";
        String anotherConversation = "user-02:course-07";

        memory.add(conversationId, List.of(
                new SystemMessage("Giải thích Java bằng tiếng Việt."),
                new UserMessage("Tôi đang học Spring AI."),
                new AssistantMessage("Mình sẽ dùng ví dụ Spring AI.")
        ));

        // Khôi phục theo đúng thứ tự và đúng vai trò.
        printMemory("Lần đầu", memory.get(conversationId));

        memory.add(conversationId, List.of(
                new UserMessage("ChatMemory dùng để làm gì?"),
                new AssistantMessage("Nó quản lý ngữ cảnh hội thoại.")
        ));

        // Thêm lượt thứ ba để vượt giới hạn 6 message.
        memory.add(conversationId, List.of(
                new UserMessage("Còn repository?"),
                new AssistantMessage("Repository lưu và đọc message.")
        ));
        printMemory("Sau khi cắt cửa sổ", memory.get(conversationId));

        System.out.println("Số message trong kho: "
                + repository.findByConversationId(conversationId).size());
        System.out.println("Cuộc hội thoại khác ban đầu rỗng: "
                + memory.get(anotherConversation).isEmpty());

        memory.clear(conversationId);
        System.out.println("Sau clear: " + memory.get(conversationId).size());
    }

    private static void printMemory(String label, List<Message> messages) {
        System.out.println("=== " + label + " ===");
        for (Message message : messages) {
            System.out.println(message.getMessageType()
                    + " | " + message.getText());
        }
    }
}
```

Các quan sát cần có:

1. Sau lần lưu đầu, danh sách đọc lại có thứ tự `SYSTEM -> USER -> ASSISTANT`, với nội dung và vai trò tương ứng.
2. Sau lượt thứ ba, system message và các lượt gần đây còn lại; cặp `USER/ASSISTANT` cũ nhất được loại bỏ cùng nhau.
3. `repository.findByConversationId(id)` phản ánh snapshot cửa sổ đang được lưu, không mặc nhiên trả về mọi câu người dùng từng nói.
4. `anotherConversation` chưa được ghi sẽ rỗng. Sau `clear(id)`, conversation đó cũng rỗng.
5. Khi tạo lại `InMemoryChatMemoryRepository` hoặc khởi động lại tiến trình, dữ liệu cũ không còn.

Thử trực tiếp ngữ nghĩa **thay thế snapshot** trên một ID dành riêng, tách khỏi các ID mà `ChatMemory` đang quản lý:

```java
String demoId = "replace-only";
repository.saveAll(demoId, List.of(
        new UserMessage("Thông điệp A"),
        new AssistantMessage("Phản hồi A")
));

repository.saveAll(demoId, List.of(
        new UserMessage("Thông điệp B")
));

// Chỉ còn một message USER: "Thông điệp B".
List<Message> now = repository.findByConversationId(demoId);
```

**Không dùng `saveAll` để tự xây dựng bộ nhớ theo từng message** nếu chưa xử lý đầy đủ lịch sử hiện tại, thứ tự, ranh giới lượt và cạnh tranh ghi đồng thời. Luồng đọc–sửa–ghi cũng cần kiểm soát khi nhiều request cập nhật cùng một `conversationId`.

## 5. Bảng đối chiếu theo kho lưu trữ

Khả năng **lưu và đọc lại** phải được đánh giá theo *loại message*, không chỉ theo tên database. Bảng sau mô tả hỗ trợ được công bố trong Spring AI 2.0/2.1 đối với `ChatMemoryRepository` tích hợp sẵn:

| Repository | `SYSTEM`, `USER`, `ASSISTANT` văn bản | Tool-call trong `ASSISTANT` và `TOOL` | Lưu ý khôi phục |
| --- | --- | --- | --- |
| `InMemoryChatMemoryRepository` | Có | **Có** | Giữ các đối tượng trong RAM, mất khi restart; phù hợp làm mốc so sánh. |
| `JdbcChatMemoryRepository` | Có | **Không** | Message assistant chứa tool calls và `ToolResponseMessage` bị **lọc âm thầm khi ghi**. Có thứ tự qua `sequence_id`, thời điểm tạo qua metadata `CONVERSATION_TS`. |
| `CassandraChatMemoryRepository` | Có | **Không** | Tool messages bị lọc âm thầm; dữ liệu truy xuất theo thời gian, có cấu hình TTL. |
| `MongoChatMemoryRepository` | Có | **Không** | Tool messages bị lọc âm thầm; dữ liệu sắp theo thời gian, có thể đặt TTL. |
| `RedisChatMemoryRepository` | Có | **Có** | Dùng Redis Stack với RedisJSON và Query Engine; hỗ trợ TTL, tra cứu mở rộng theo loại/nội dung/metadata. |
| `Neo4jChatMemoryRepository` | Có | **Có** | Lưu bằng node/relationship; mô hình có node cho tool calls, tool responses, metadata và media. |

**Diễn giải bảng:** “Có” đối với tool messages phản ánh khả năng mô hình hóa và lưu lớp thông điệp đó theo tài liệu, **không đảm bảo** mọi trường phụ, mọi dạng media hay dữ liệu riêng của nhà cung cấp sẽ round-trip nguyên vẹn. Với bất kỳ backend nào, cần chạy phép thử riêng cho payload thực tế của ứng dụng. “Không” nghĩa là phải xem việc mất dữ liệu là **có thể xảy ra mà không có exception**, đặc biệt nguy hiểm nếu chỉ kiểm tra số lượng request thành công.

Các điểm cần lưu ý:

- **JDBC:** Nếu muốn dựng giao diện lịch sử theo thời gian, `JdbcChatMemoryRepository.CONVERSATION_TS` là metadata có kiểu `Instant`. Cột `sequence_id` bảo đảm thứ tự message theo conversation. Khi nâng cấp schema từ phiên bản cũ phải kiểm tra migration.
- **Cassandra:** Có đặc thù lưu theo chuỗi thời gian và TTL, nhưng không tự động biến `ChatMemory.get()` thành truy vấn lịch sử đầy đủ. Cần thiết kế riêng cho yêu cầu audit hoặc tìm kiếm toàn văn.
- **MongoDB:** Tài liệu có cấu hình TTL theo giây; cần cân nhắc việc một số message bị hết hạn và các conversation dài bị khôi phục không đầy đủ.
- **Redis:** Kho Redis cần cơ chế persistence phù hợp và cấu hình thời gian sống nếu muốn sống qua restart. Hỗ trợ `findByType` hay `findByMetadata` là API mở rộng của Redis, không phải phương thức chuẩn của `ChatMemoryRepository`.
- **Neo4j:** Có khả năng biểu diễn quan hệ giữa các message và các thành phần tool/media; đổi cấu trúc serializer hoặc label phải kiểm chứng khả năng đọc dữ liệu đã ghi trước đó.
- **Dữ liệu đa phương thức:** Không đánh đồng “backend hỗ trợ `UserMessage`” với việc đảm bảo mọi ảnh/audio đều được phục hồi nguyên byte. Nên lưu đối tượng lớn ở nơi lưu media chuyên dụng, quản lý quyền truy cập và giữ tham chiếu an toàn khi nghiệp vụ cho phép.

### Repository khác gì `VectorStoreChatMemoryAdvisor`?

`VectorStoreChatMemoryAdvisor` dùng vector store để truy tìm những đoạn hội thoại liên quan về **ngữ nghĩa**. Nó không phải một triển khai `ChatMemoryRepository` thay thế có bảo đảm khôi phục đúng mọi loại message và thứ tự. Hãy dùng memory/repository hoặc Session Memory để giữ cấu trúc cuộc trò chuyện; vector store bổ sung việc tìm lại chi tiết xa hơn cửa sổ hiện tại.

Ví dụ: khi người dùng hỏi “Lần trước tôi thích kiểu trả lời nào?”, vector store có thể tìm lại lời nhắn liên quan từ nhiều tháng trước. Tuy nhiên, một kết quả vector search không thể mặc nhiên tái tạo chuỗi `ASSISTANT(tool call) -> TOOL -> ASSISTANT` cần thiết để replay một lượt gọi công cụ.

## 6. Vì sao kho hỗ trợ tool messages vẫn có thể không lưu tool messages?

`MessageChatMemoryAdvisor` nằm trong chuỗi advisor của `ChatClient`. Trong Spring AI 2.0/2.1, thứ tự mặc định của memory advisor nằm **ngoài** vòng lặp công cụ (`ToolCallingAdvisor`): nó chỉ quan sát câu hỏi user đầu vào và câu trả lời assistant cuối cùng sau toàn bộ vòng gọi tool. Do đó memory lưu cặp hỏi–đáp cuối mà không thấy các `ToolResponseMessage` trung gian, kể cả khi backend là Redis hoặc Neo4j.

```mermaid
flowchart LR
  A["USER: hỏi tình trạng đơn"] --> B["Memory advisor (mặc định)"]
  B --> C["Tool loop"]
  C --> D["ASSISTANT gọi tool"]
  D --> E["TOOL trả dữ liệu"]
  E --> F["ASSISTANT trả lời cuối"]
  F --> B
  B --> G["Chỉ lưu USER + ASSISTANT cuối"]
```

Nếu ứng dụng trên nhánh 2.0.x cần lưu cả transcript công cụ vào `ChatMemoryRepository`, có thể cấu hình memory advisor **bên trong** vòng lặp, với order lớn hơn `ToolCallingAdvisor.DEFAULT_ORDER` và backend thật sự hỗ trợ tool messages. Ví dụ minh họa vị trí:

```java
// Ví dụ cho nhánh Spring AI 2.0.x với backend hỗ trợ tool messages.
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();

String result = client.prompt()
        .user("Đơn A102 đang ở đâu?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Với `ToolCallingAdvisor` tự đăng ký của `ChatClient`, Spring AI 2.0 có cơ chế tránh ghi trùng lịch sử nội bộ khi memory advisor đặt trong vòng lặp. Nếu tự dựng `ToolCallingAdvisor`, cần xem cấu hình `disableInternalConversationHistory()` theo tài liệu. Không áp dụng ví dụ này trực tiếp cho nhánh 1.x vì cơ chế tool loop khác.

Với dự án mới dùng Spring AI 2.1.0+, nên ưu tiên **Session Memory**: nó quản lý log sự kiện theo phiên, có thể lưu đầy đủ tool transcript bằng JDBC session repository và tạo cửa sổ ngữ cảnh riêng trên dữ liệu đó. Đây là lựa chọn phù hợp hơn nếu yêu cầu phục hồi toàn bộ quy trình công cụ.

## 7. Quy trình kiểm tra round-trip khi đổi repository

Để trả lời câu hỏi “lưu được loại thông điệp nào?” một cách có bằng chứng, hãy thực hiện cùng một bộ dữ liệu thử nghiệm trên từng backend được cân nhắc:

| Trường hợp kiểm tra | Dữ liệu ghi | Kỳ vọng sau khi đọc |
| --- | --- | --- |
| Role | Một `SystemMessage`, một `UserMessage`, một `AssistantMessage` | Giữ đúng role, text, thứ tự; kiểm tra system policy nếu đi qua window. |
| Tool transcript | Assistant có tool call, `ToolResponseMessage` tương ứng, assistant final | Tool call ID, tên công cụ, arguments/result và thứ tự vẫn nhất quán; với JDBC/Cassandra/Mongo cũ phải ghi nhận việc lọc. |
| Metadata | Message có metadata nghiệp vụ và kiểu dữ liệu khác nhau | Kiểm tra key, value, kiểu dữ liệu có được tái tạo. |
| Media | User message chứa tham chiếu hoặc dữ liệu ảnh/audio | Nội dung và tham chiếu hợp lệ sau lần đọc; không giả định chỉ text là đủ. |
| Window | Vượt `maxMessages`, có nhiều lượt và system message | Giữ system message, không bắt đầu tại assistant/tool lẻ sau khi cắt lượt. |
| Cách ly và xóa | Hai conversation ID độc lập, xóa một ID | Không lẫn dữ liệu giữa IDs; chỉ ID được xóa biến mất. |
| Bền vững | Ghi dữ liệu, tắt rồi khởi động lại ứng dụng/kho | Chỉ backend được cấu hình persistence mới phải giữ dữ liệu; xác nhận thời gian sống theo TTL. |

Phép thử cần thực hiện ở **hai vị trí**:

1. Gọi trực tiếp `repository.saveAll(id, messages)` rồi `findByConversationId(id)` để thấy giới hạn tuần tự hóa của backend, không phụ thuộc advisor.
2. Gửi request qua `ChatClient` với `MessageChatMemoryAdvisor` rồi kiểm tra `chatMemory.get(id)` để thấy thực tế advisor và window có lưu gì.

Nếu bước 1 lưu được một `ToolResponseMessage` nhưng bước 2 không có message đó, nguyên nhân có thể là **thứ tự advisor**. Nếu bước 1 cũng không khôi phục được, lỗi có thể nằm ở **khả năng repository** hoặc quy tắc serialization. Nếu một message từng tồn tại nhưng bị loại sau lượt mới, cần kiểm tra **window/TTL**, không vội kết luận kho mất dữ liệu.

Khi kiểm tra thông điệp phức tạp, so sánh các thuộc tính có ý nghĩa (`messageType`, text, metadata, tool calls, media, thứ tự) thay vì chỉ so sánh chuỗi JSON hay `toString()`. Các metadata sinh tự động như timestamp có thể thay đổi theo backend; xác định trước trường nào cần giữ nguyên và trường nào có thể chuẩn hóa.

## 8. Lựa chọn triển khai: quyền riêng tư, chi phí và tính nhất quán

**Phân quyền theo conversation:** `conversationId` là khóa truy vấn, không phải chứng nhận quyền truy cập. Sinh hoặc kiểm tra ID theo người dùng/tenant ở phía server. Khi xóa, đọc hoặc liệt kê hội thoại, chỉ thao tác trên conversation mà người gọi được phép sử dụng.

**Dữ liệu nhạy cảm:** Metadata, media và tool results có thể chứa token, PII hoặc thông tin doanh nghiệp. Cần lọc dữ liệu trước khi ghi, hạn chế quyền đọc, mã hóa theo yêu cầu, áp dụng retention/TTL và quy trình xóa cả dữ liệu sao lưu khi chính sách yêu cầu. Không log nguyên transcript trong production theo mặc định.

**Chi phí:** Kho bền vững tăng chi phí I/O và lưu trữ; gửi lại quá nhiều message vào mô hình cũng tăng token/độ trễ. `maxMessages` là số message, không phải ngân sách token. Tool calls, media và metadata có thể khiến chi phí thực tế khác xa số message.

**Tính nhất quán:** `ChatMemory.add` theo mẫu đọc–sửa–ghi có nguy cơ mất lượt khi hai request cùng cập nhật một conversation. Với hệ thống có request song song, cần tuần tự hóa theo conversation, khóa giao dịch hoặc cơ chế lưu có kiểm soát xung đột phù hợp với backend. Kiểm thử cả retry, timeout và ghi trùng.

**Memory khác lịch sử đầy đủ:** `MessageWindowChatMemory` có thể cố ý cắt các lượt cũ; `ChatMemoryRepository` phục vụ ngữ cảnh hiện hành. Nếu ứng dụng cần lịch sử đầy đủ cho khôi phục nghiệp vụ, điều tra sự cố hay kiểm toán, thiết kế một kho event/chat history riêng hoặc dùng cơ chế Session Memory phù hợp. Tránh dùng `ChatMemory.get(id)` như bằng chứng rằng bạn đã lưu mọi sự kiện của cuộc trò chuyện.

## 9. Kết quả thực hành cần đạt

Một triển khai đạt yêu cầu khi bạn có thể chỉ ra bằng dữ liệu đã đọc lại: (1) từng message giữ đúng role; (2) thứ tự theo conversation không đổi; (3) hệ thống phân biệt dữ liệu bị window loại với dữ liệu repository không hỗ trợ; (4) tool messages chỉ được kỳ vọng ở backend và vị trí advisor phù hợp; (5) conversation khác không nhìn thấy dữ liệu của nhau; và (6) restart, TTL, clear và cạnh tranh ghi có hành vi được kiểm soát.

**Bài tập mở rộng:** Dùng cùng một bộ dữ liệu của mục 7 để so sánh InMemory và một backend bền vững, lập bảng kết quả *ghi được / đọc lại được / mất trường nào / mất khi restart hay không*. Sau đó bổ sung lượt có tool call và giải thích vì sao kết quả có thể thay đổi khi đổi thứ tự advisor.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): memory window, conversation ID, các repository và giới hạn tool messages.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `Message`, `MessageType`, metadata, media và message parts.
- [Spring AI — Tool Calling: Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop): advisor bên trong/bên ngoài vòng lặp, tương thích repository.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): kiến trúc phiên và hướng thay thế `ChatMemory` từ Spring AI 2.1.0.
