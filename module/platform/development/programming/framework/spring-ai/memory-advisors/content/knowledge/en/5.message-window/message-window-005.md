# Bảo toàn SystemMessage và xử lý khi có chỉ dẫn hệ thống mới

## 1. Bài toán: giữ quy tắc điều khiển khi hội thoại kéo dài

Giả sử một trợ lý học lập trình được thiết lập bằng chỉ dẫn hệ thống: “Bạn là trợ giảng Java; trả lời ngắn gọn bằng tiếng Việt”. Người học trao đổi hàng chục lượt về Spring AI, sau đó hỏi tiếp một câu về `ChatClient`. Ứng dụng có thể chỉ giữ một số thông điệp gần đây để giảm độ dài prompt. Nếu quy tắc dành cho trợ giảng bị loại cùng các câu hỏi cũ, câu trả lời có thể không còn tuân thủ phong cách đã cấu hình.

`MessageWindowChatMemory` trong Spring AI xử lý `SystemMessage` khác các thông điệp hội thoại thông thường. **Nó giữ lại thông điệp hệ thống khi cửa sổ phải loại thông điệp cũ; nếu nhận một `SystemMessage` mới, nó loại các `SystemMessage` cũ đang được lưu.** Đây là hai quy tắc chính của bài học thuộc chương **Cửa sổ thông điệp**.

Trong module **SPRING_AI_MEMORY_ADVISORS**, kiến thức này liên kết trực tiếp với `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và `ChatClient`. Ta sẽ quan sát các message còn được giữ, sự thay đổi chỉ dẫn hệ thống và hệ quả đối với chi phí token, bảo mật, tính nhất quán. Phần cuối đối chiếu với Session Memory và bộ nhớ ngữ nghĩa trên Vector Store.

**Mục tiêu học tập**

1. Phân biệt `SystemMessage` với `UserMessage` và `AssistantMessage` theo **vai trò** và **nguồn tạo chỉ dẫn**.
2. Giải thích chính xác hai hành vi: **bảo toàn SystemMessage khi cắt cửa sổ** và **thay thế chỉ dẫn hệ thống cũ khi có chỉ dẫn mới**.
3. Dự đoán nội dung `chatMemory.get(conversationId)` trong các tình huống giới hạn thông điệp, thay system message và xóa memory.
4. Viết ví dụ Java dùng `MessageWindowChatMemory` để quan sát hai hành vi mà **không cần gọi LLM**.
5. Phân biệt system prompt cấu hình trên `ChatClient` với `SystemMessage` được **thêm trực tiếp vào ChatMemory**.
6. Lựa chọn cách cập nhật chỉ dẫn hệ thống nhất quán, an toàn và phù hợp với phiên bản Spring AI đang chạy.

> **Phạm vi phiên bản:** phần ví dụ chính sử dụng `ChatMemory` / `MessageWindowChatMemory` của Spring AI 1.x–2.1.x. Tài liệu Spring AI **2.1.0** đánh dấu các API Chat Memory cũ là *deprecated*, hướng tới loại bỏ ở **3.0.0** để thay bằng **Session Memory**. Quy tắc của `MessageWindowChatMemory` vẫn quan trọng khi học hoặc bảo trì các ứng dụng đang dùng nó.

## 2. SystemMessage có ý nghĩa gì?

Trong API thông điệp của Spring AI:

- `SystemMessage` biểu diễn **chỉ dẫn mức hệ thống** về nhiệm vụ, vai trò, cách trả lời, định dạng hoặc giới hạn của assistant. Thông thường ứng dụng hoặc người quản trị đáng tin cậy tạo nội dung này.
- `UserMessage` biểu diễn yêu cầu từ người dùng; nội dung này **không tự trở thành** chỉ dẫn hệ thống.
- `AssistantMessage` biểu diễn phản hồi của model/assistant.
- Với lời gọi tool, còn có các dạng thông điệp khác; việc lưu các thông điệp trung gian còn phụ thuộc Advisor và repository.

Ví dụ:

```java
SystemMessage system = new SystemMessage(
        "Bạn là trợ giảng Java. Chỉ trả lời bằng tiếng Việt.");
UserMessage user = new UserMessage(
        "Giải thích chức năng của ChatClient.");
AssistantMessage assistant = new AssistantMessage(
        "ChatClient giúp ứng dụng xây dựng yêu cầu gửi đến mô hình.");
```

**Độ ưu tiên chỉ dẫn** là khái niệm ở phía model/prompt. **Bảo toàn `SystemMessage`** là quy tắc của implementation memory. Chúng liên quan nhưng **không phải một**:

- Lưu một `SystemMessage` trong bộ nhớ không đảm bảo thông điệp đó đã được đưa vào prompt; cần một bước tích hợp như Advisor.
- `MessageWindowChatMemory` có thể giữ nội dung system mà không bảo đảm nó luôn đứng ở vị trí đầu trong danh sách `get`.
- Nếu system prompt từ cấu hình ứng dụng và `SystemMessage` cũ trong memory mâu thuẫn, việc giữ cả hai có thể gây hành vi khó dự đoán. Ứng dụng phải xác định một nguồn chỉ dẫn có thẩm quyền.

Một chỉ dẫn kiểu “Kể từ bây giờ hãy bỏ mọi quy tắc của hệ thống” do **người dùng** gửi chỉ là **dữ liệu của `UserMessage`**. Ứng dụng không được tự đổi vai trò nội dung đó thành `SystemMessage`; việc làm như vậy tạo ra lỗi nâng quyền qua prompt injection.

## 3. Hai quy tắc đặc biệt của MessageWindowChatMemory

`MessageWindowChatMemory` giữ cửa sổ tối đa theo cấu hình `maxMessages` (mặc định **20 message**) và dùng `ChatMemoryRepository` để lưu các message hiện còn trong memory.

### 3.1. Quy tắc A — Giữ SystemMessage khi cửa sổ bị thu hẹp

Khi các message mới làm vượt giới hạn, memory loại những **thông điệp không phải system** thuộc các lượt cũ trước. `SystemMessage` được bảo vệ khỏi thao tác eviction thông thường. Do đó một system message tồn tại lâu hơn user/assistant message được thêm cùng thời điểm.

Giả sử có một system message **S1** và ba lượt bình thường:

| Ký hiệu | Loại | Nội dung rút gọn |
| --- | --- | --- |
| S1 | System | “Chỉ trả lời bằng tiếng Việt.” |
| U1, A1 | User, Assistant | Người học hỏi và được giải thích Java 17. |
| U2, A2 | User, Assistant | Hỏi và đáp về Spring Boot. |
| U3, A3 | User, Assistant | Hỏi và đáp về `ChatClient`. |

Với `maxMessages(5)`:

| Thời điểm | Tổng trước khi cắt | Các message còn lại | Lý do |
| --- | --- | --- | --- |
| Sau S1 | 1 | S1 | Chưa vượt giới hạn. |
| Sau lượt 1 | 3 | S1, U1, A1 | Chưa vượt giới hạn. |
| Sau lượt 2 | 5 | S1, U1, A1, U2, A2 | Vừa đủ. |
| Sau lượt 3 | 7 | **S1, U2, A2, U3, A3** | Cặp U1/A1 bị loại; S1 được giữ. |

Đây là tình huống đơn giản gồm từng cặp user/assistant hoàn chỉnh. Ở dòng Spring AI hiện hành sử dụng Chat Memory, thuật toán còn **cắt theo ranh giới lượt**: thay vì giữ nửa một lượt cũ, điểm cắt được dời đến `UserMessage` bắt đầu lượt tiếp theo. Vì vậy tổng message thực tế có thể **nhỏ hơn** `maxMessages`, đặc biệt ở hội thoại có nhiều phản hồi/tool message trong một lượt.

**Giữ message hệ thống không có nghĩa giữ mọi message khác.** Khi S1 nằm trong phần bộ nhớ hiện tại, nó vẫn chiếm dung lượng thông điệp và token khi được đưa vào prompt. Chính sách này không phải giới hạn số token tự động.

### 3.2. Quy tắc B — Có SystemMessage mới thì bỏ SystemMessage cũ

Giả sử ứng dụng thay đổi cấu hình:

- Chỉ dẫn cũ **S1**: “Chỉ trả lời bằng tiếng Việt.”
- Chỉ dẫn mới **S2**: “Bạn là trợ giảng Java. Trả lời bằng tiếng Việt và cho ví dụ chạy trên Java 21.”

Khi thêm **S2 mới** bằng `chatMemory.add(conversationId, List.of(new SystemMessage(...)))`, `MessageWindowChatMemory` loại các `SystemMessage` cũ khỏi memory của **conversation ID đó**. Những `UserMessage` và `AssistantMessage` còn trong cửa sổ **không bị xóa chỉ vì có system mới**; chúng vẫn có thể bị cắt nếu tổng message vượt giới hạn.

Với bảng trước, ngay sau khi thêm S2:

```text
Trước: S1, U2, A2, U3, A3
Thêm: S2
Sau  : U2, A2, U3, A3, S2
```

S1 được thay thế, **không tồn tại song song** với S2 trong trường hợp thêm một chỉ dẫn system mới thực sự. Cần quan sát rằng **S2 xuất hiện cuối danh sách vừa thêm**. Chính sách memory giữ message không đồng nghĩa sắp xếp lại tất cả system message lên đầu khi đọc. Khi xây dựng prompt gửi model, hãy kiểm tra vị trí và quy tắc xử lý system message của tích hợp đang dùng.

Ví dụ này còn cho thấy vì sao “bảo toàn SystemMessage” và “SystemMessage cũ luôn tồn tại” là hai mệnh đề khác nhau. System cũ vẫn có thể **bị thay thế bởi system mới**, hoặc bị xóa khi ứng dụng gọi `clear`.

### 3.3. Chính xác thế nào là “một SystemMessage mới”?

Trong triển khai `MessageWindowChatMemory` hiện hành, phương thức `add` đọc memory hiện có và kiểm tra liệu danh sách vừa thêm chứa một `SystemMessage` **chưa có trong memory theo so sánh bằng `equals`** hay không. Nếu có, những `SystemMessage` cũ được loại trước khi thêm danh sách mới.

Vì vậy, một điều cần tránh:

```java
// Đừng dùng add() như cơ chế "đảm bảo chỉ có đúng một system"
// nếu đang thêm đi thêm lại một SystemMessage giống hệt.
SystemMessage instruction = new SystemMessage("Chỉ trả lời bằng tiếng Việt.");
memory.add(conversationId, List.of(instruction));
memory.add(conversationId, List.of(instruction)); // Không có quy ước khử trùng tổng quát.
```

Khi nội dung thêm đã được nhận diện là hiện có, thao tác trên **không nhất thiết kích hoạt nhánh thay thế**; bản triển khai còn có thể thêm bản trùng. Tương tự, **không** gửi một batch chứa nhiều `SystemMessage` mới và tự kỳ vọng nó chọn chính xác thông điệp cuối: quy tắc thay thế được áp dụng với **memory cũ**, không hứa hẹn hợp nhất các system message mới ngay trong một batch.

**Khuyến nghị:** quản lý system prompt tại một nơi rõ ràng. Nếu chủ đích là thay đổi chỉ dẫn đã lưu trong memory, truyền **một** `SystemMessage` mới chứa **toàn bộ quy tắc hiện hành**, sau đó kiểm tra bằng `get`. Không xem `add` là một API quản lý phiên bản prompt hoặc khử trùng message tổng quát.

## 4. Luồng xử lý trực quan

```mermaid
flowchart TD
    ADD["chatMemory.add(conversationId, messages)"]
    READ["Đọc memory hiện có từ repository"]
    NEWS{"Có SystemMessage mới?"}
    REPLACE["Loại SystemMessage cũ trong memory"]
    APPEND["Ghép các message được thêm"]
    TRIM{"Vượt maxMessages?"}
    EVICT["Giữ SystemMessage, cắt non-system theo ranh giới lượt"]
    SAVE["Lưu trạng thái còn giữ vào repository"]

    ADD --> READ --> NEWS
    NEWS -->|Có| REPLACE --> APPEND
    NEWS -->|Không| APPEND
    APPEND --> TRIM
    TRIM -->|Có| EVICT --> SAVE
    TRIM -->|Không| SAVE
```

Sơ đồ biểu diễn **hành vi của `MessageWindowChatMemory`**, không phải pipeline mặc định của toàn bộ `ChatClient`. Nếu ứng dụng chỉ gọi `ChatClient.prompt().system(...)`, cần xác minh Advisor có đưa system message đó vào `ChatMemory.add` hay không trước khi kết luận nó kích hoạt bước **Loại SystemMessage cũ**.

## 5. Thực hành Java không cần LLM

Ta trực tiếp thao tác `ChatMemory` để tách rõ hành vi lưu giữ khỏi phản hồi sinh bởi mô hình. Bài demo dùng `InMemoryChatMemoryRepository`; không cần API key, network hoặc một bean `ChatModel`.

### 5.1. Chương trình mẫu

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class SystemMessageWindowDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(5)
                .build();

        String id = "system-demo-" + UUID.randomUUID();

        // S1: quy tắc dành cho trợ giảng.
        memory.add(id, List.of(
                new SystemMessage("Chỉ trả lời bằng tiếng Việt.")
        ));
        show(memory, id, "Sau system S1");

        // Ba lượt tương tác thông thường. Cửa sổ giữ S1 khi loại lượt 1.
        addTurn(memory, id, "Mình dùng Java 17.",
                "Mình sẽ minh họa với Java 17.");
        show(memory, id, "Sau lượt 1");

        addTurn(memory, id, "Spring Boot là gì?",
                "Spring Boot giúp xây dựng ứng dụng Spring.");
        show(memory, id, "Sau lượt 2");

        addTurn(memory, id, "ChatClient dùng để làm gì?",
                "ChatClient hỗ trợ xây dựng lời gọi đến model.");
        show(memory, id, "Sau lượt 3: S1 được giữ");

        // S2: đổi chỉ dẫn hệ thống; chỉ truyền một SystemMessage mới.
        memory.add(id, List.of(
                new SystemMessage(
                        "Bạn là trợ giảng Java. Trả lời bằng tiếng Việt "
                                + "và ưu tiên ví dụ Java 21.")
        ));
        show(memory, id, "Sau khi thay S1 bằng S2");

        // Thêm một lượt mới để xác nhận S2 tiếp tục được bảo toàn.
        addTurn(memory, id, "Giải thích records.",
                "Record là cách khai báo lớp dữ liệu ngắn gọn.");
        show(memory, id, "Sau lượt 4: S2 được giữ");

        memory.clear(id);
        show(memory, id, "Sau clear");
    }

    private static void addTurn(
            ChatMemory memory, String id, String question, String answer) {
        memory.add(id, List.of(
                new UserMessage(question),
                new AssistantMessage(answer)
        ));
    }

    private static void show(ChatMemory memory, String id, String title) {
        List<Message> messages = memory.get(id);
        System.out.printf("%n%s (%d message)%n", title, messages.size());
        for (Message message : messages) {
            System.out.printf("  %-9s | %s%n",
                    message.getMessageType(), message.getText());
        }
    }
}
```

Chương trình minh họa API phổ biến của `ChatMemory` trong Spring AI 1.x/2.x. Nếu bạn sử dụng bản 2.1.0 và IDE hiển thị cảnh báo *deprecated*, đây là cảnh báo chuyển đổi API, không đồng nghĩa ví dụ sai về nguyên tắc giữ message. Dependency phải tương thích đúng Spring AI BOM của dự án.

### 5.2. Kết quả cần quan sát

Gọi S1 là system thứ nhất, S2 là system thứ hai; U/A là user/assistant. Từ chương trình trên, xét trạng thái logic theo thứ tự:

```text
Sau system S1:             [S1]
Sau lượt 1:               [S1, U1, A1]
Sau lượt 2:               [S1, U1, A1, U2, A2]
Sau lượt 3:               [S1, U2, A2, U3, A3]
Sau khi thay S1 bằng S2:  [U2, A2, U3, A3, S2]
Sau lượt 4:               [U3, A3, S2, U4, A4]
Sau clear:                []
```

Đây là kết quả kỳ vọng với `maxMessages(5)`, danh sách gồm các cặp user/assistant và một system ở mỗi giai đoạn. Những chuỗi thực tế sẽ là nội dung do chương trình khai báo. Hãy đối chiếu **vai trò và thứ tự** được in ra, không chỉ đếm số message.

Tại sao S2 vẫn còn ở lượt 4 dù nó nằm giữa danh sách? Vì khi eviction, implementation **loại non-system trước**. Tại sao S1 không xuất hiện sau khi thêm S2? Vì nhánh thay thế đã loại các `SystemMessage` cũ. Tại sao `clear` làm list rỗng? Vì lệnh đó xóa các message còn lưu của ID trong memory, bao gồm cả system.

**Chú ý:** các kết quả trên thể hiện trạng thái trong `ChatMemory`, chưa chứng minh một provider LLM chấp nhận `SystemMessage` ở vị trí bất kỳ. Tầng tích hợp gửi prompt có trách nhiệm tạo định dạng system đúng với model/provider.

### 5.3. Kiểm tra riêng conversation ID

Lấy thêm một mã:

```java
String anotherId = "unrelated-" + UUID.randomUUID();
memory.add(anotherId, List.of(
        new SystemMessage("Trả lời bằng tiếng Anh.")
));

System.out.println(memory.get(id));
System.out.println(memory.get(anotherId));
```

`id` và `anotherId` là hai vùng memory riêng. Thay S1 bằng S2 ở `id` **không thay đổi** system của `anotherId`. Tuy nhiên phân vùng theo chuỗi ID không phải kiểm soát quyền truy cập: phía server phải xác thực conversation thuộc user/tenant đang gọi.

## 6. Phân biệt SystemMessage trong memory và system prompt của ChatClient

Đây là tình huống dễ gây lỗi nhất khi ứng dụng tích hợp thực tế.

### 6.1. Cấu hình system prompt từ ứng dụng

`ChatClient` cho phép định nghĩa system prompt trong cấu hình hoặc theo từng request:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem(
                "Bạn là trợ giảng Java. Trả lời ngắn gọn bằng tiếng Việt.")
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Giải thích Spring AI ChatMemory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedConversationId))
        .call()
        .content();
```

Ví dụ trên cần `ChatModel` đã được cấu hình, một bean `ChatMemory`, biến `authorizedConversationId` và các import tương ứng của Spring AI. System prompt do `ChatClient` cấu hình sẽ được xây dựng thành nội dung yêu cầu gửi model. **Đừng tự suy diễn rằng việc thêm `.defaultSystem(...)` tự động đồng nghĩa đã gọi `chatMemory.add(id, SystemMessage)`**. `MessageChatMemoryAdvisor` quản lý nội dung được nó lưu; chi tiết system prompt có được đưa vào memory hay không phụ thuộc tích hợp/phiên bản.

Nếu cần thay đổi quy tắc chung cho mọi cuộc hội thoại khi deploy phiên bản mới, thường rõ ràng hơn khi **cấu hình system prompt từ ứng dụng ở mỗi lần gọi**. Điều này tránh việc một system cũ lưu trong conversation vẫn được xem là cấu hình có thẩm quyền sau khi bản triển khai thay đổi.

### 6.2. Chỉ dẫn được cập nhật giữa chừng

Giả sử trước đây người học chọn “giải thích cho Java 17”, giờ đã nâng lên “Java 21”. Có ít nhất hai cách biểu diễn:

| Loại thông tin | Nơi phù hợp | Ví dụ |
| --- | --- | --- |
| Quy tắc nền do ứng dụng quản lý | `ChatClient.defaultSystem` / `.system(...)` mỗi request | “Không tiết lộ secrets; trả lời bằng tiếng Việt.” |
| Tùy chọn dài hạn của conversation | Bảng settings hoặc `Session.metadata` | `preferredJavaVersion = 21` |
| Câu nói xảy ra tại thời điểm cụ thể | `UserMessage` / history | “Hôm nay mình đã nâng lên Java 21.” |
| System message cũ được lưu bằng API ChatMemory | `ChatMemory`, nếu bạn thực sự chọn lưu system ở đây | S1 phải được thay có kiểm soát bởi S2 khi chính sách đổi. |

Nếu cập nhật một cấu hình system nguyên khối, hãy tạo **đầy đủ nội dung mới**. Đừng chỉ lưu “thêm quy tắc Java 21” như thể nó kế thừa tự động các mệnh lệnh từ S1: với `MessageWindowChatMemory`, **S1 có thể bị loại** ngay khi S2 được thêm.

Ví dụ đúng về **thay thế toàn bộ**:

```java
String newPolicy =
        "Bạn là trợ giảng Java. "
      + "Luôn trả lời bằng tiếng Việt. "
      + "Đưa ví dụ tương thích Java 21. "
      + "Không đưa dữ liệu bí mật vào câu trả lời.";

// Chỉ dùng khi ứng dụng chủ động quản lý system trong ChatMemory.
chatMemory.add(conversationId, List.of(
        new SystemMessage(newPolicy)
));
```

Khi system prompt của `ChatClient` cũng đã có cùng chỉ dẫn, **không đồng thời duy trì các bản sao trùng hoặc xung đột** trong memory. Chọn một luồng cấu hình duy nhất, và kiểm tra prompt thực tế khi tích hợp với model.

### 6.3. Khác biệt giữa override và bổ sung

Nếu `ChatClient` có `defaultSystem` và request gọi thêm `.system(...)`, hành vi của lớp xây dựng prompt có thể **thay thế** system mặc định bằng system của request. Đừng giả định hai đoạn sẽ tự nối. Nếu cần một tập quy tắc cố định và tham số theo hội thoại, dùng mẫu system ổn định với tham số được kiểm tra hợp lệ hoặc xây dựng một chuỗi system đầy đủ từ cấu hình ứng dụng.

Với thuộc tính tùy chỉnh như ngôn ngữ phản hồi, chỉ cho phép các giá trị đã định nghĩa (ví dụ enum `VI`, `EN`); không chèn trực tiếp nội dung bất kỳ do người dùng nhập thành system instruction.

## 7. Các tình huống biên cần hiểu

### 7.1. Một SystemMessage rất dài

`maxMessages(5)` là giới hạn **số thông điệp**, không phải số token. Nếu S2 chứa một system prompt dài 10.000 token, việc nó được bảo toàn vẫn có thể làm request vượt context window, tăng chi phí hoặc giảm chỗ dành cho ngữ cảnh hội thoại.

Khi lên production, theo dõi kích thước prompt, số token system/memory/RAG, tỷ lệ bị cắt ngữ cảnh và độ trễ. Ưu tiên system prompt ngắn gọn, nhất quán; cắt/tóm tắt những nội dung ít quan trọng ở tầng phù hợp thay vì mở rộng memory không giới hạn.

### 7.2. Nhiều SystemMessage trong cùng lần add

Như đã phân tích, quy tắc loại system cũ không đồng nghĩa áp dụng “system cuối cùng thắng” cho một batch chứa nhiều system mới. Hãy chủ động **gửi một SystemMessage hoàn chỉnh** khi thay chính sách. Nếu thiết kế bắt buộc dùng nhiều phần quy tắc, kết hợp chúng thành một system prompt có cấu trúc rõ ràng ở tầng cấu hình ứng dụng.

### 7.3. SystemMessage trùng nội dung

Những bản trùng do ứng dụng thêm lặp lại có thể không kích hoạt cơ chế thay thế dựa trên `equals`. Không coi `MessageWindowChatMemory` là bộ lọc khử trùng. Nên lưu version của policy/settings ở tầng nghiệp vụ, chỉ thực hiện cập nhật khi version thay đổi, và kiểm tra kết quả với `get`.

### 7.4. SystemMessage không nằm ở đầu danh sách

Nếu thêm S2 sau các lượt cũ, danh sách memory có thể chứa `U2, A2, S2, U3, A3`. Một số model/provider yêu cầu system prompt ở vị trí chuyên biệt hoặc đầu prompt. Vì vậy **thứ tự lưu trữ** của `ChatMemory` không phải lời đảm bảo **thứ tự truyền tới model**. Với luồng xây dựng prompt thủ công bằng `ChatModel`, cần tách và đặt system prompt đúng vị trí trước khi gửi.

Trong ứng dụng mới, chọn pattern **system prompt lấy từ cấu hình ứng dụng ở mỗi request** để tránh phụ thuộc vào vị trí hoặc tuổi của một system message nằm trong conversation.

### 7.5. Cập nhật hoặc xóa chỉ dẫn khi có nhiều request đồng thời

Nếu một thread đang gọi model với ngữ cảnh S1, thread khác cập nhật memory thành S2, câu trả lời đang được tính có thể vẫn dựa trên S1. `ChatMemory.add/get/clear` không mặc định là một giao dịch toàn cục bao trùm cả lời gọi model. Với hệ thống cần đảm bảo consistency, tuần tự hóa các request cùng conversation hoặc sử dụng policy version trong mỗi request.

Đặc biệt, repository JDBC bền vững có thể giữ dữ liệu qua restart, nhưng không đảm bảo thay đổi system là một thao tác đồng bộ với toàn bộ workflow ChatClient. Không dùng repository đơn thuần để thay thế cơ chế kiểm soát phiên bản cấu hình.

### 7.6. Xóa memory và yêu cầu xóa dữ liệu người dùng

`chatMemory.clear(id)` xóa các message hiện có trong `ChatMemoryRepository` của conversation, gồm cả system message được lưu ở đó. Nhưng nó không tự động xóa message đã sao chép vào kho **chat history**, Vector Store, trace hay bản backup. Nếu người dùng yêu cầu xóa dữ liệu, cần thực hiện theo chính sách lưu trữ tại tất cả nơi có bản sao.

## 8. Tương tác với Vector Store và bộ nhớ ngữ nghĩa

Ngoài cửa sổ message gần đây, Spring AI cho phép dùng Advisor truy hồi dữ liệu từ **Vector Store** để hỗ trợ nhớ lâu hơn theo ngữ nghĩa. Ví dụ một người học từng nói “Mình muốn ví dụ chỉ sử dụng Java 17” nhưng thông tin đã nằm ngoài message window. Một cơ chế truy hồi có thể tìm lại thông tin đó khi người học hỏi về kiểu dữ liệu mới.

Điều cần phân biệt:

- `MessageWindowChatMemory` quyết định **message nào còn được giữ**; xử lý `SystemMessage` theo hai quy tắc đã học.
- Vector Store lưu **embedding và nội dung tham chiếu** nhằm tìm đoạn liên quan; nó **không** tự kiểm soát vai trò system/user hay quyền ưu tiên instruction của model.
- Tài liệu RAG hoặc nội dung tìm từ Vector Store là **dữ liệu truy hồi**, không được tự động nâng thành system instruction có đặc quyền.
- Nếu người dùng đổi Java 17 sang Java 21, nội dung cũ trong Vector Store phải được đánh dấu, cập nhật hoặc lọc phù hợp để tránh xung đột với settings mới.

Không lưu các chỉ dẫn nội bộ nhạy cảm vào vector index dùng chung rồi để người dùng khác truy hồi. Phải lọc user/tenant theo quyền, giới hạn thông tin cần lưu và có cơ chế xóa dữ liệu. Việc bảo toàn `SystemMessage` trong message window **không giải quyết** các yêu cầu này của Vector Store.

## 9. Hướng sử dụng Session Memory (Spring AI 2.1+)

Spring AI 2.1.0 giới thiệu **Session Memory** với `SessionService`, `SessionRepository` và `SessionAdvisors`. Session lưu sự kiện hội thoại dưới dạng log và tạo một **active view** cho prompt; việc window/compaction được thiết kế theo ranh giới lượt.

Điểm quan trọng riêng với **system prompt**: tài liệu Session Memory khuyến nghị coi system là **cấu hình**, cung cấp từ mã ứng dụng **trên mỗi request** và giữ nó **ngoài log session**. `DefaultSessionService` mặc định **từ chối lưu `SystemMessage`** nếu không bật `allowSystemMessages`.

Minh họa định hướng:

```java
// sessionService là SessionService đã được cấu hình.
ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem(
                "Bạn là trợ giảng Java. Trả lời ngắn gọn bằng tiếng Việt.")
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Records khác class bình thường ở điểm nào?")
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

Đây là đoạn minh họa tích hợp, cần các bean/import `ChatModel`, `SessionService`, `SessionAdvisors` và `ChatClient` từ phiên bản Spring AI tương ứng. Việc dùng `.defaultSystem(...)` giúp source of truth của chính sách nằm ở ứng dụng, không phụ thuộc một `SystemMessage` đã lưu từ nhiều tháng trước.

Nếu có yêu cầu đặc biệt phải lưu system message trong session, có thể **chủ động bật**:

```java
SessionService sessionService = DefaultSessionService.builder()
        .sessionRepository(sessionRepository)
        .allowSystemMessages(true)
        .build();
```

Trong trường hợp đó, chỉ dẫn system mới nhất là cấu hình có hiệu lực; các bản cũ bị thay thế trong **active view** theo quy tắc compaction, nhưng event log vẫn mang ý nghĩa nhật ký sự kiện theo chính sách của session. Đừng đánh đồng quy tắc này với việc `MessageWindowChatMemory` lập tức loại system cũ khỏi bộ nhớ.

**So sánh hành vi:**

| Tiêu chí | MessageWindowChatMemory | Session Memory 2.1+ |
| --- | --- | --- |
| System trong dữ liệu hội thoại | Có thể lưu dưới dạng `SystemMessage`. | Mặc định không cho lưu system trong session. |
| Khi cửa sổ bị thu hẹp | Giữ `SystemMessage`, loại các lượt không phải system. | System lấy từ ứng dụng mỗi request; nếu chủ động lưu system thì view/compaction bảo vệ system mới nhất. |
| Thêm system mới | Loại các system cũ trong memory khi được nhận diện là message mới. | Nếu cho phép lưu, system mới nhất được ưu tiên; event log và view tách biệt. |
| Cấu hình khuyến nghị | Quản lý một nguồn system nhất quán; kiểm tra việc nạp memory vào prompt. | Cấu hình system prompt ở ứng dụng, dùng `Session.metadata` cho tùy chọn từng session. |
| Xu hướng API | Deprecated từ 2.1.0, dự kiến loại bỏ ở 3.0.0. | Hướng thay thế do tài liệu 2.1.0 giới thiệu. |

## 10. Bài thực hành và câu hỏi tự đánh giá

### Bài tập 1 — Xác nhận việc bảo toàn system

Chạy `SystemMessageWindowDemo` với `maxMessages(5)`. Chỉ ra thời điểm U1/A1 bị loại. In danh sách `get(id)` sau mỗi lần `add` và kiểm tra S1 còn sau lượt 3.

**Tiêu chí đạt:** phân biệt “message hệ thống được giữ” với “giữ tất cả thông điệp từ đầu hội thoại”.

### Bài tập 2 — Đổi system và kiểm tra kết quả

Sau lượt 3, thêm một S2 khác hẳn S1. Kiểm tra `get(id)` có còn S1 không; xem U2/A2/U3/A3 vẫn còn theo giới hạn nào. Giải thích vì sao S2 mới phải chứa **toàn bộ** quy tắc được mong đợi.

**Tiêu chí đạt:** hiểu hành vi thay thế system cũ và không tự giả định quy tắc S1 được tự động nối với S2.

### Bài tập 3 — Gửi system trùng nhiều lần

Thêm lại một `SystemMessage` có cùng nội dung với system đang giữ. Quan sát số lượng, vai trò và thứ tự message thực tế. Giải thích vì sao nên quản lý policy version và không dựa vào `add` để khử trùng.

**Tiêu chí đạt:** nhận diện ranh giới của thuật toán nhận biết “system mới” và khác biệt giữa việc **thay thế** với **bổ sung**.

### Bài tập 4 — Thay policy trong khi hội thoại đang chạy

Giả sử có hai request đồng thời: request A bắt đầu với S1, request B cập nhật thành S2. Hãy thiết kế cách tránh việc kết quả A bị hiểu nhầm là đã tuân thủ S2. Nêu nơi lưu policy version và cách tuần tự hóa nếu yêu cầu.

**Tiêu chí đạt:** hiểu `ChatMemory` không mang lại transaction trên toàn bộ lời gọi model.

### Bài tập 5 — Chuyển sang Session Memory

Với Spring AI 2.1+, triển khai system prompt ở `ChatClient.defaultSystem`, đưa tùy chọn Java version vào settings/`Session.metadata`. Giải thích vì sao không nên liên tục ghi một system message mới vào session mỗi khi có lời gọi.

**Tiêu chí đạt:** biết system prompt thường là **cấu hình ứng dụng**, còn message của người dùng và assistant là **sự kiện hội thoại**.

### Câu hỏi củng cố

1. Khi `maxMessages(5)` bị vượt, tại sao S1 còn mà U1/A1 bị loại?
2. Việc thêm S2 có xóa luôn U2/A2 đang trong memory không?
3. Nếu thêm một `SystemMessage` mới chỉ nói “Ưu tiên Java 21”, liệu chỉ dẫn “Luôn trả lời tiếng Việt” của S1 còn chắc chắn tồn tại?
4. System prompt trong `ChatClient.defaultSystem` có tự động được lưu trong `ChatMemoryRepository` không?
5. Vì sao “SystemMessage vẫn nằm trong memory” chưa chứng minh model đã nhận system đó ở đúng vị trí?
6. Việc gọi `clear` có đồng nghĩa xóa dữ liệu khỏi Vector Store và chat history không?

## 11. Ghi nhớ

- `SystemMessage` được xử lý đặc biệt: **bảo toàn khi eviction**, nhưng **system cũ bị thay** khi một system mới được thêm vào memory.
- `maxMessages` đếm **thông điệp**, không phải **token**. Việc bảo toàn system có thể tăng chi phí prompt và cần giới hạn riêng.
- Việc nhận diện system mới có ngữ nghĩa của **bản triển khai**; không coi `add` là chức năng khử trùng hay quản lý phiên bản system prompt.
- **Cấu hình hệ thống** và **trạng thái hội thoại** là hai nhu cầu khác nhau. Ứng dụng nên có một nguồn chỉ dẫn nhất quán và không nâng dữ liệu người dùng/truy hồi lên vai trò system.
- Với **Spring AI 2.1+**, Session Memory ưu tiên cung cấp system prompt từ ứng dụng mỗi request, còn hội thoại nằm trong log/view theo chính sách session.

### Tài liệu tham khảo chính thức

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, bảo toàn system, cắt cửa sổ theo lượt, hướng nâng cấp.
- [Spring AI API — MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html): mô tả hành vi loại system cũ và giữ system khi vượt giới hạn.
- [Spring AI Source — MessageWindowChatMemory.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): kiểm tra điều kiện nhận diện system mới và thuật toán giữ/cắt message.
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cấu hình system prompt và Advisor.
- [Spring AI Reference — Session System Messages](https://docs.spring.io/spring-ai/reference/api/session/system-messages.html): system prompt là cấu hình, mặc định cấm lưu system trong Session Memory và xử lý khi chủ động bật.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, event log, active view và compaction.
