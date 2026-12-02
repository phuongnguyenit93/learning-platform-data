# Ranh giới lượt hội thoại và sự khác biệt hành vi giữa các phiên bản

Khi xây dựng chatbot với Spring AI, giới hạn `MessageWindowChatMemory.maxMessages` giúp kiểm soát lượng lịch sử được đưa vào `ChatClient`. Tuy nhiên, **giữ đúng số thông điệp gần nhất chưa chắc đã giữ đúng một lượt hội thoại**: hệ thống có thể chỉ còn câu trả lời của trợ lý, không còn câu hỏi tạo ra câu trả lời đó. Với luồng gọi công cụ (tool calling), nguy cơ còn rõ hơn khi một lượt bao gồm nhiều thông điệp trung gian.

Bài học thuộc chương **Cửa sổ thông điệp** của module **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là hiểu ranh giới lượt (*turn boundary*), thuật toán loại bỏ lịch sử của `MessageWindowChatMemory`, khác biệt giữa Spring AI 1.x, 2.0 và 2.1, cùng cách kiểm tra khi dùng `ChatMemory`, `ChatMemoryRepository` và memory `Advisor`. Những nguyên tắc này cũng giúp lựa chọn bộ nhớ ngữ nghĩa bằng `VectorStore`, kiểm soát chi phí, tính nhất quán và quyền riêng tư.

> **Mốc phiên bản quan trọng:** Spring AI **2.0.0-RC1** (công bố ngày 06/06/2026) bổ sung cơ chế đẩy điểm cắt sang ranh giới `UserMessage`. Spring AI **2.1.0** (phát hành ngày 20/11/2026) vẫn hỗ trợ API cũ nhưng đã đánh dấu `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là *deprecated*, dự kiến loại bỏ trong 3.0.0; dự án mới được khuyến nghị dùng **Session Memory**. Khi triển khai hoặc nâng cấp, hãy đối chiếu đúng phiên bản dependency thực tế.

## 1. Phân biệt thông điệp, lượt hội thoại và phiên

Ba khái niệm thường bị gọi chung là “một lượt chat” nhưng có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Message** | Một đơn vị thông điệp có vai trò và nội dung; trong Spring AI là đối tượng `Message`. | `UserMessage`, `AssistantMessage`, `SystemMessage`, `ToolResponseMessage`. |
| **Turn (lượt)** | Một chuỗi bắt đầu từ `UserMessage`, bao gồm các thông điệp trợ lý, lời gọi công cụ và kết quả công cụ liên quan, kết thúc ngay trước `UserMessage` tiếp theo. | Hỏi thời tiết → trợ lý gọi công cụ → công cụ trả dữ liệu → trợ lý trả lời. |
| **Conversation/session** | Không gian chứa nhiều lượt gắn với cùng định danh hội thoại và chủ sở hữu. | Người dùng A có các cuộc hội thoại `chat-1` và `chat-2` độc lập. |

Trong cách xác định ranh giới mà `MessageWindowChatMemory` của Spring AI 2.0+ sử dụng, **`UserMessage` đánh dấu điểm bắt đầu của một lượt mới**. Ranh giới này được xác định theo loại thông điệp chứ không dựa vào khoảng thời gian chờ hay dấu chấm kết thúc câu trả lời.

Ký hiệu sử dụng trong bài:

- `S`: system message, chứa hướng dẫn tin cậy của ứng dụng.
- `U1`, `U2`: user message của lượt 1, lượt 2.
- `A1`, `A2`: assistant message.
- `T1`: tool response; `A1-call`: assistant message yêu cầu gọi tool.

Ví dụ một cuộc hội thoại không có công cụ:

```text
Conversation C
Turn 1           Turn 2           Turn 3
[U1, A1]         [U2, A2]         [U3, A3]
^ ranh giới      ^ ranh giới      ^ ranh giới
```

Ví dụ một lượt có hai vòng tương tác với công cụ:

```text
Turn 1
[U1, A1-call, T1, A1-call-2, T2, A1-final]
 ^
 chỉ có một UserMessage mở đầu toàn bộ lượt
```

Không nên suy luận rằng một lượt luôn có đúng hai message. Số lần gọi tool, streaming, phản hồi nhiều phần hoặc lỗi giữa chừng có thể khiến số thông điệp thay đổi đáng kể.

**Lưu ý:** trong chế độ mặc định của `MessageChatMemoryAdvisor`, các message công cụ trung gian có thể không được lưu vào `ChatMemory`. Khi đó, transcript mà memory thực sự nhìn thấy thường chỉ là `UserMessage` và `AssistantMessage` cuối cùng. Tính khả dụng của các ví dụ chứa `T1` phụ thuộc cách tổ chức advisor và khả năng lưu định dạng message của repository.

## 2. Vì sao cắt theo số message dễ làm hỏng ngữ cảnh?

Giả sử bộ nhớ chứa bốn message:

```text
[U1, A1, U2, A2]
```

Nếu giới hạn `maxMessages = 3` và chỉ chọn ba message cuối, kết quả sẽ là:

```text
[A1, U2, A2]    <- bắt đầu bằng câu trả lời của lượt 1
```

Về mặt số lượng, bộ nhớ đã tuân thủ giới hạn ba message. Về mặt ngữ nghĩa, `A1` không còn câu hỏi `U1` để giải thích vì sao nó được tạo ra. Mô hình ở lượt sau có thể hiểu nhầm lời trợ lý cũ như một phát biểu độc lập, hoặc thấy các công cụ trả dữ liệu mà không biết công cụ đã được gọi để làm gì.

**Cắt theo ranh giới lượt** thay đổi nguyên tắc: nếu điểm cắt rơi vào giữa một lượt, thay vì để phần đuôi của lượt đó, chuyển điểm cắt về phía trước đến `UserMessage` kế tiếp.

```text
Đầu vào:
[U1, A1, U2, A2]
      ^ điểm cắt thô để giữ 3 message

Điểm cắt mới:
[U1, A1 | U2, A2]
          ^
          UserMessage bắt đầu lượt hoàn chỉnh

Bộ nhớ còn lại:
[U2, A2]        <- 2 message, không có câu trả lời "mồ côi"
```

Như vậy **`maxMessages` là giới hạn số lượng tối đa dự kiến, không phải cam kết luôn có đúng `N` message**. Khi phải điều chỉnh đến ranh giới, kết quả có thể ít hơn `N` để bảo toàn mạch hội thoại.

Điều này không có nghĩa là hệ thống sẽ tạo bản tóm tắt cho phần bị loại. `MessageWindowChatMemory` chỉ chọn lịch sử được giữ lại; **không tự tóm tắt, không tự lưu toàn bộ transcript và không tự chuyển message cũ sang Vector Store**.

## 3. Cơ chế MessageWindowChatMemory ở nhánh 2.0+

`MessageWindowChatMemory` là implementation `ChatMemory` lưu một cửa sổ gần đây thông qua `ChatMemoryRepository`. Cửa sổ mặc định có kích thước **20 message**, và có thể thay bằng `maxMessages(int)`. Trước khi áp dụng điểm cắt, implementation phải ghép lịch sử đang lưu với message vừa thêm.

Luồng thao tác rút gọn:

```mermaid
flowchart TD
    A["add(conversationId, messages)"] --> B["Đọc history từ ChatMemoryRepository"]
    B --> C["Ghép messages mới; xử lý SystemMessage"]
    C --> D{"Số message > maxMessages?"}
    D -- "Không" --> H["Lưu danh sách đã xử lý"]
    D -- "Có" --> E["Liệt kê các message không phải SystemMessage"]
    E --> F["Tính điểm cắt thô theo số lượng"]
    F --> G["Đẩy điểm cắt đến USER tiếp theo"]
    G --> I["Loại phần cũ trước điểm cắt; giữ SystemMessage"]
    I --> H
    H --> J["ChatMemoryRepository.saveAll"]
```

Để hiểu tại sao kết quả có thể ngắn hơn `maxMessages`, ta có thể diễn giải thuật toán ở cấp khái niệm:

1. Lấy lịch sử của `conversationId` bằng `ChatMemoryRepository.findByConversationId`.
2. Nếu một `SystemMessage` *mới* được đưa vào, bỏ các system message cũ trước khi ghép; các message khác giữ nguyên thứ tự.
3. Ghép các message mới vào cuối. Nếu tổng số message không vượt `maxMessages`, lưu luôn.
4. Nếu vượt giới hạn, lập danh sách **vị trí các message không thuộc `SystemMessage`**.
5. Tính số message cần loại ban đầu bằng `totalMessages - maxMessages`. Đây là chỉ số điểm cắt thô trong danh sách message không phải system.
6. Nếu tại điểm cắt là `AssistantMessage` hoặc `ToolResponseMessage`, dịch điểm cắt sang phải cho đến `UserMessage` tiếp theo.
7. Loại các message không phải system nằm trước điểm cắt mới; giữ lại toàn bộ `SystemMessage`, rồi gọi `saveAll`.

**Điều kiện quan trọng:** cơ chế tìm điểm cắt này **chỉ chạy khi bộ nhớ vượt giới hạn**. Nếu ứng dụng nạp trực tiếp một lịch sử lỗi bắt đầu bằng assistant hoặc tool message nhưng chưa vượt giới hạn, implementation không tự động sửa cấu trúc lượt đó. Vì vậy việc nạp dữ liệu đúng vai trò/thứ tự vẫn là trách nhiệm của ứng dụng.

### Vai trò đặc biệt của SystemMessage

`SystemMessage` không được tính như một message thông thường có thể cắt bỏ. Theo implementation:

- Khi có một system message mới thay thế cấu hình cũ, các system message cũ được loại trước khi lưu.
- Khi vượt giới hạn, ưu tiên giữ system message và loại các message khác.
- Với dữ liệu bất thường có nhiều system message được thêm cùng lúc, việc giữ tất cả system message có thể khiến tổng số phần tử vượt `maxMessages`. Không nên xem giới hạn thông điệp là một quota cứng cho mọi loại nội dung.

Chỉ mã nguồn tin cậy của ứng dụng mới được tạo hoặc thay `SystemMessage`. Tuyệt đối không biến một chuỗi do người dùng tự nhập hoặc tài liệu RAG cung cấp thành system instruction chỉ để “không bị cắt”.

## 4. Ví dụ so sánh kết quả cắt cửa sổ

Bảng sau biểu diễn **kết quả quan sát kỳ vọng của thuật toán** trong những trường hợp điển hình, không phải kết quả từ một câu trả lời do LLM tự sinh:

| Lịch sử trước khi cắt | `maxMessages` | Cắt thô theo message (kiểu cũ) | Cắt theo ranh giới lượt (2.0+) |
| --- | ---: | --- | --- |
| `[U1,A1,U2,A2]` | 3 | `[A1,U2,A2]` | `[U2,A2]` |
| `[U1,A1,U2,A2,U3,A3]` | 4 | `[U2,A2,U3,A3]` | `[U2,A2,U3,A3]` |
| `[S,U1,A1,U2,A2]` | 4 | `[S,A1,U2,A2]` | `[S,U2,A2]` |
| `[U1,A1-call,T1,A1-final,U2,A2]` | 4 | `[T1,A1-final,U2,A2]` | `[U2,A2]` |
| `[U1,A1-call,T1,A1-final]` | 3 | `[A1-call,T1,A1-final]` | `[]` |

Cột “kiểu cũ” biểu diễn cơ chế **loại message theo số lượng mà chưa căn ranh giới lượt**, vốn có nguy cơ giữ phần đuôi của một lượt. Cột 2.0+ biểu diễn thuật toán `MessageWindowChatMemory` có căn ranh giới `USER` theo tài liệu và mã nguồn mới. Đối với dữ liệu có tool message, việc chúng có thực sự được lưu phụ thuộc vào cấu hình Advisor/repository.

### Trường hợp kết quả rỗng khi một lượt quá dài

Dòng cuối bảng đáng chú ý. Một lượt có bốn message nhưng giới hạn chỉ ba. Điểm cắt thô rơi vào `A1-call`; từ đó đến cuối không có `UserMessage` mới. Thuật toán đi tiếp đến hết danh sách không phải system rồi bỏ toàn bộ phần này.

Kết quả là **bộ nhớ có thể chỉ còn system message hoặc rỗng**, dù vừa thêm một lượt hợp lệ. Đây là hệ quả đã được tài liệu Spring AI cảnh báo khi cửa sổ nhỏ hơn kích thước một lượt gọi công cụ. Chọn `maxMessages` đủ lớn để chứa ít nhất một lượt đại diện; với workflow dùng nhiều tool, cần ngân sách rộng hơn hoặc sử dụng Session Memory với chính sách compaction phù hợp.

### Khi nào hai thuật toán cho cùng kết quả?

Nếu điểm cắt thô **đã trùng một `UserMessage`**, không cần đẩy thêm. Ví dụ sáu message `[U1,A1,U2,A2,U3,A3]` với giới hạn bốn cho kết quả `[U2,A2,U3,A3]` ở cả hai cách. Vì thế, một bài kiểm tra chỉ dùng các cặp hỏi–đáp có số lượng chia hết cho hai có thể **bỏ sót** sự khác biệt phiên bản.

## 5. Demo Java kiểm tra ranh giới với hai overload add

Ví dụ dưới đây không gọi LLM và không yêu cầu API key: ta chủ động đưa các đối tượng `Message` vào `MessageWindowChatMemory`, sau đó đọc kết quả bằng `get`.

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class TurnBoundaryDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .maxMessages(3)
                .build(); // Dùng in-memory repository mặc định.

        String id = "learner-42:turn-boundary";

        // Một add với List<Message> để nạp hai lượt trọn vẹn.
        memory.add(id, List.<Message>of(
                new UserMessage("U1: Tôi muốn tìm hiểu ChatMemory."),
                new AssistantMessage("A1: ChatMemory lưu ngữ cảnh hội thoại."),
                new UserMessage("U2: maxMessages có nghĩa là gì?"),
                new AssistantMessage("A2: Giới hạn cửa sổ theo số message.")
        ));

        List<Message> saved = memory.get(id);

        System.out.println("Số message: " + saved.size());
        for (Message message : saved) {
            System.out.println(message.getMessageType());
        }

        // Với implementation có turn-boundary eviction (2.0+):
        // Số message: 2
        // USER
        // ASSISTANT
        //
        // Với code cũ chỉ cắt theo số lượng, có thể thấy:
        // Số message: 3
        // ASSISTANT
        // USER
        // ASSISTANT
    }
}
```

Lưu ý: kết quả trên chỉ có giá trị cho **implementation và version tương ứng**, không thể suy ra chính xác các chi tiết nếu dự án tự viết `ChatMemory` khác, có policy hoặc repository tùy chỉnh. Các phiên bản 2.1 có thể phát cảnh báo biên dịch deprecated nhưng API vẫn hoạt động theo hợp đồng cho đến khi bị loại bỏ.

Có thể tăng mức quan sát bằng cách ghi chính xác **vai trò và ID message** vào log thử nghiệm. Với production, tránh log nguyên văn nội dung hội thoại.

### Demo bổ sung: giữ SystemMessage và lượt mới

```java
import org.springframework.ai.chat.messages.SystemMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(4)
        .build();

String id = "learner-42:system-example";

memory.add(id, List.<Message>of(
        new SystemMessage("Luôn trả lời bằng tiếng Việt."),
        new UserMessage("U1: Giải thích về memory."),
        new AssistantMessage("A1: Đây là bộ nhớ hội thoại."),
        new UserMessage("U2: Cửa sổ ngữ cảnh là gì?"),
        new AssistantMessage("A2: Nó giới hạn lịch sử gần đây.")
));

List<Message> saved = memory.get(id);
// Với 2.0+: [SYSTEM, USER(U2), ASSISTANT(A2)]
// Dù maxMessages = 4, chỉ giữ 3 message để không tách U1/A1.
```

Đoạn thứ hai là phần minh họa để đặt trong một method, sử dụng các kiểu đã import ở ví dụ trên cùng `SystemMessage`. Nó cho thấy message hệ thống được bảo toàn và giới hạn có thể không được sử dụng hết. Không đưa khóa truy cập, token hoặc thông tin cá nhân vào nội dung system hoặc các message thử nghiệm.

## 6. Khác biệt theo phiên bản Spring AI

Cần phân biệt **thay đổi thuật toán cắt**, **cách vòng gọi công cụ tương tác với Advisor**, và **việc thay đổi API**. Chúng không xảy ra cùng một thời điểm.

| Dòng phiên bản | Cắt cửa sổ | Luồng tool calling và Advisor | Trạng thái API |
| --- | --- | --- | --- |
| **1.0.x, 1.1.x** | Giới hạn `maxMessages`, giữ `SystemMessage`; cơ chế cắt cũ có thể để lại phần đuôi của lượt. | Vòng tool calling chủ yếu do từng `ChatModel` xử lý; memory Advisor thường chỉ thấy lượt người dùng và câu trả lời cuối. | `ChatMemory` là API chính. |
| **2.0.0-RC1 và nhánh 2.0 chính thức** | Có **turn-boundary snapping**: nếu điểm cắt rơi vào non-USER thì đẩy đến USER tiếp theo. | `ToolCallingAdvisor` đưa vòng tool calling vào Advisor chain; thứ tự các Advisor quyết định có lưu message tool trung gian không. | Vẫn dùng `ChatMemory`/`MessageChatMemoryAdvisor`. |
| **2.1.0** | Cơ chế cắt theo ranh giới lượt tiếp tục hoạt động trong `MessageWindowChatMemory` cũ. | Có thể dùng memory Advisor cũ nhưng tài liệu giới thiệu `SessionAdvisors` để quản lý turn/event hoàn chỉnh. | `ChatMemory`, repository và `MessageChatMemoryAdvisor` **deprecated**, dự kiến bỏ ở **3.0.0**; **Session Memory** được khuyến nghị cho triển khai mới. |

Nguồn cho mốc cải tiến là thông báo chính thức [Spring AI 2.0.0-RC1, ngày 06/06/2026](https://spring.io/blog/2026/06/06/spring-ai-2-0-0-RC1-available-now/). Thông báo mô tả điểm cắt mới đi đến `USER` gần nhất ở phía sau để tránh chia tách một lượt. Tài liệu [Chat Memory nhánh 1.0](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html) và [nhánh 2.0](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html) giúp đối chiếu cách mô tả tính năng qua các đời.

**Không suy phiên bản từ ví dụ trên internet:** dự án có thể dùng patch release khác nhau, dependency bị chốt phiên bản cũ hoặc tự triển khai memory. Khi cập nhật production, cần xác nhận đúng artifact/version trong build và chạy bài kiểm tra hành vi trên chính dependency đó. Nếu đang dùng nhánh 1.x, không lấy một kết quả của 2.x làm điều hiển nhiên.

### Cửa sổ message khác cửa sổ lượt

Một lỗi thường gặp khi chuyển phiên bản là cho rằng `maxMessages(10)` tương đương “lưu 10 lượt hội thoại”. Đây là **10 đối tượng message**, chỉ được điều chỉnh để không mở đầu một phần lượt đã bị cắt; không phải một `maxTurns(10)`.

Với 10 lượt đơn giản (mỗi lượt 2 message), giới hạn 10 message thường chỉ giữ khoảng 5 lượt. Với 10 lượt có gọi nhiều công cụ, số lượt giữ lại có thể còn thấp hơn. Muốn chính xác “giữ N lượt”, nên dùng chính sách hướng lượt rõ ràng, ví dụ `WindowCompactionStrategy.lastTurns` trong Session Memory.

## 7. Memory Advisor và ToolCallingAdvisor trong Spring AI 2.0+

**Ranh giới lượt trong transcript không đồng nghĩa với việc repository đang chứa toàn bộ transcript.** Để biết algorithm cắt có gặp `ToolResponseMessage` không, phải xem nơi `MessageChatMemoryAdvisor` đứng trong Advisor chain.

Trong Spring AI 2.0+, `ToolCallingAdvisor` điều phối việc gọi tool. Theo cách cấu hình mặc định:

1. `MessageChatMemoryAdvisor` bao ngoài vòng gọi công cụ.
2. Nó đọc lịch sử trước khi vòng bắt đầu.
3. Nó lưu thông điệp người dùng và lời đáp cuối cùng sau khi vòng kết thúc.
4. Nó **không** thấy các message gọi công cụ/trả kết quả trung gian.

Vì vậy memory thường có cấu trúc gần với `[U1,A1,U2,A2,...]`. Đây là lựa chọn tương thích với nhiều implementation `ChatMemoryRepository` chưa hỗ trợ serialization của tool message.

Nếu chủ động đặt memory Advisor **bên trong** vòng gọi công cụ, nó có thể nhìn thấy chuỗi như:

```text
U1  -> Assistant(tool call) -> ToolResponse(T1) -> Assistant(final)
```

Khi đó việc cắt theo ranh giới lượt giúp tránh giữ `T1` mà đã mất `U1`. Tuy nhiên cần thêm hai điều kiện: repository phải hỗ trợ các loại tool message, và cơ chế lưu lịch sử trung gian của ToolCallingAdvisor phải được phối hợp để không ghi trùng.

### Minh họa cấu hình Advisor

Ví dụ dùng API cũ của Spring AI 2.0/2.1, giả sử đã có `chatModel` và `chatMemory`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String conversationId = "user-42:conversation-7";
String answer = client.prompt()
        .user("Giải thích ranh giới lượt hội thoại.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Đây là **cấu hình memory bên ngoài tool loop theo thứ tự mặc định**. Để lưu các vòng tool trung gian, cần thay đổi thứ tự Advisor và kiểm tra tương thích repository dựa theo [tài liệu Tool Calling của đúng nhánh Spring AI](https://docs.spring.io/spring-ai/reference/api/tools.html). Ở Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` là khóa mới được giới thiệu thay cho tên hằng cũ (giá trị context tương thích).

**Không nên tự ý đổi thứ tự Advisor chỉ để “ghi được nhiều hơn”.** Một số repository, đặc biệt khi lưu qua JDBC phiên bản cũ, không hỗ trợ đầy đủ `ToolResponseMessage`. Trong trường hợp muốn một session lưu toàn bộ chuỗi công cụ và vẫn có cửa sổ gọn, Session Memory là phương án được tài liệu 2.1 hướng dẫn.

## 8. Session Memory 2.1: lượt và cửa sổ được quản lý thế nào?

Spring AI 2.1 đưa **Session Memory** vào làm hướng thiết kế thay thế API chat memory. Thay vì repository chỉ giữ một danh sách message đang hoạt động, session giữ một **log sự kiện append-only**. Lúc tạo prompt, ứng dụng chọn một *active view* của log; khi quá lớn, một chính sách *compaction* thu gọn view nhưng không xóa các event gốc khỏi log.

```mermaid
flowchart TD
    U["ChatClient + SessionAdvisors"] --> S["SessionService"]
    S --> E[("Session event log append-only")]
    E --> V["Active view cho lượt hiện tại"]
    V --> P["Prompt gửi LLM"]
    V --> T{"Vượt ngưỡng compaction?"}
    T -- "Không" --> N["Tiếp tục giữ view"]
    T -- "Có" --> C["Compaction trên ranh giới lượt"]
    C --> B["Ghi boundary event, tạo view mới"]
    B --> E
```

Khác biệt cốt lõi:

| ChatMemory window | Session Memory |
| --- | --- |
| `ChatMemoryRepository` lưu danh sách message mà cửa sổ giữ lại; message bị loại có thể mất khỏi kho này. | `SessionRepository` giữ log event; compaction tạo boundary xác định active view mà không sửa/xóa log gốc. |
| `maxMessages(N)` là giới hạn message và căn điểm cắt khi tràn. | Có thể chọn cửa sổ theo event, **số lượt** hoặc ngân sách token ước tính bằng các filter/compaction. |
| Tool message phụ thuộc thứ tự và khả năng serialization của memory Advisor/repository. | `SessionAdvisors` được thiết kế để phối hợp với tool calling và lưu sự kiện của các vòng trong một lượt. |
| Muốn có toàn bộ lịch sử cần kho riêng. | Event log giữ nguồn lịch sử; vẫn cần chính sách retention, phân quyền, backup và xóa phù hợp. |

Mẫu tích hợp Spring AI 2.1 theo hướng session (giả sử ứng dụng đã cấu hình `ChatModel` và `SessionService`):

```java
@Bean
ChatClient chatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessionService)
                            .compaction(
                                    new TurnCountTrigger(20),
                                    WindowCompactionStrategy.builder()
                                            .lastTurns(10)
                                            .build())
                            .build())
            .build();
}

// Khi gọi ở một phương thức xử lý request đã xác thực:
String answer = chatClient.prompt()
        .user("Tóm tắt quyết định ở lượt trước.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

Các tên class trong ví dụ gồm `SessionService`, `SessionAdvisors`, `TurnCountTrigger` và `WindowCompactionStrategy` thuộc nhóm API Session Memory 2.1; cần khai báo dependency session advisor/starter phù hợp và import theo phiên bản dự án. Ví dụ minh họa **nguyên tắc cấu hình**, không phải class hoàn chỉnh có đủ các import và bean của ứng dụng.

Ở đây, `TurnCountTrigger(20)` là điều kiện kích hoạt compaction theo số lượt trong active view; `lastTurns(10)` là chiến lược giữ **10 lượt gần đây**, thay vì giữ 10 message. Ngưỡng và số lượt phải được chọn theo kích thước prompt, số vòng tool và giới hạn model.

Một điểm quan trọng khi nâng cấp: kho JDBC của Chat Memory và kho JDBC của Session Memory **không dùng chung bảng lưu lịch sử**. Dữ liệu cũ trong `SPRING_AI_CHAT_MEMORY` sẽ không tự xuất hiện trong session mới; cần kế hoạch migration nếu muốn tiếp tục hội thoại trước khi nâng cấp.

## 9. Đánh đổi: bảo toàn lượt, chi phí và độ dài prompt

Việc giữ nguyên ranh giới lượt cải thiện mạch hội thoại, nhưng không miễn phí. Cần cân đối theo các chiều sau:

**Mất chi tiết:** nếu một lượt dài hơn cửa sổ thì toàn bộ phần không phải system của lượt đó có thể bị loại. Với chatbot hỗ trợ agent nhiều công cụ, giới hạn `maxMessages` quá thấp có thể khiến mô hình “quên” ngay bước vừa thực hiện. Tăng `maxMessages` hoặc chuyển sang Session Memory với cửa sổ theo lượt, token và tóm tắt.

**Tốn token:** thông điệp rất dài hoặc chuỗi tool result lớn có thể vượt ngân sách model dù số message không vượt `maxMessages`. Giới hạn theo message chỉ là một phần của kiểm soát chi phí; nên đo token, độ trễ, giá truy vấn và dung lượng context thực tế.

**Độ bền dữ liệu:** việc tràn cửa sổ trong `MessageWindowChatMemory` dẫn tới cập nhật danh sách được lưu bởi repository. Có JDBC không đồng nghĩa là mọi message cũ còn nằm trong memory. Nếu cần audit log đầy đủ, phải có nguồn lưu lịch sử độc lập hoặc chiến lược session phù hợp.

**Bộ nhớ ngữ nghĩa:** `VectorStore` có thể truy xuất dữ kiện từ nhiều phiên, nhưng không tự được cập nhật bởi `MessageWindowChatMemory`. Nếu muốn giữ “quyết định quan trọng” khi cửa sổ loại bớt lượt cũ, cần thiết kế pipeline xác nhận/chắt lọc dữ kiện, quyền lưu, cập nhật hoặc xóa, và truy xuất có lọc theo người dùng/tenant.

**Tính nhất quán:** `MessageWindowChatMemory.add` thường thực hiện chu trình đọc danh sách → ghép → cắt → ghi lại. Hai request đồng thời cho cùng `conversationId` có nguy cơ tranh chấp và làm mất cập nhật nếu backend không hỗ trợ điều phối. Với ứng dụng nhiều node, cần ràng buộc thứ tự theo cuộc hội thoại hoặc cơ chế transaction/version phù hợp.

**Quyền riêng tư:** memory và event log có thể chứa thông tin cá nhân. ID cuộc hội thoại phải thuộc người dùng đã xác thực; chỉ truy xuất dữ liệu đúng chủ sở hữu, cấu hình retention, mã hóa lưu trữ, xóa, kiểm soát tracing/log. Dữ liệu được truy xuất từ RAG và tool result không được nâng lên thành system instruction.

## 10. Bài thực hành: phát hiện thay đổi hành vi qua phiên bản

Hãy làm bài lab **không dùng API key** với `InMemoryChatMemoryRepository` và `MessageWindowChatMemory`. Chạy trên hai phiên bản bạn muốn so sánh, mỗi lần dùng dependency nhất quán trong build. Nếu chỉ có Spring AI 2.1, vẫn có thể quan sát thuật toán mới.

### Trường hợp A: ranh giới với số message lẻ

1. Tạo memory với `maxMessages(3)`.
2. Thêm `[U1,A1,U2,A2]` trong một lần `add`, đọc `get(id)`.
3. Ghi lại số lượng và vai trò: phiên bản có turn-boundary snapping kỳ vọng `[U2,A2]`, trong khi cơ chế cắt thuần message là `[A1,U2,A2]`.
4. Giải thích vì sao `A1` khi không có `U1` là một phần lượt không hoàn chỉnh.

### Trường hợp B: cửa sổ vừa đủ

1. Khởi tạo memory mới với `maxMessages(4)`.
2. Thêm `[U1,A1,U2,A2,U3,A3]`.
3. Kết quả kỳ vọng theo cả hai cách: `[U2,A2,U3,A3]`.
4. Giải thích vì sao chỉ kiểm thử trường hợp này sẽ không phát hiện thuật toán cắt ranh giới.

### Trường hợp C: SystemMessage và lượt dài

1. Chạy trường hợp `[S,U1,A1,U2,A2]` với `maxMessages(4)`, quan sát system được bảo toàn và lượt cũ có thể bị loại trọn.
2. Xây luồng khái niệm `[U1,A1-call,T1,A1-final]` với `maxMessages(3)`; dự đoán trường hợp **không còn non-system message**.
3. Nếu dùng tool calling thật, xác nhận thứ tự Advisor và repository có lưu được tool message trước khi thử. Đừng kết luận “tool không được ghi” chỉ từ một lần `get` rỗng.

### Trường hợp D: nâng cấp từ ChatMemory sang Session Memory

1. Tạo một session thử với `SessionService` theo Spring AI 2.1.
2. Cấu hình `SessionAdvisors` và compaction: ngưỡng trên 20 lượt, giữ 10 lượt.
3. Tạo nhiều lượt, kiểm tra active view vẫn bắt đầu theo ranh giới hợp lệ và các event cũ còn có trong log.
4. Kiểm tra repository, quyền truy cập và cách xóa session; không giả định session đọc trực tiếp các bảng của `ChatMemoryRepository`.

### Tiêu chí quan sát

| Tiêu chí | Cách đo |
| --- | --- |
| Đúng ranh giới | Message không phải system đầu tiên sau khi **cắt** là `USER` (hoặc không còn message nào). |
| Đúng số lượng | Tổng message giữ lại có thể **nhỏ hơn `maxMessages`** vì làm tròn đến đầu lượt. |
| Đúng dữ liệu | Không nhầm conversation giữa hai user/tenant. |
| Đúng tool flow | Biết Advisor lưu chỉ `User`/`Assistant` cuối hay cả chuỗi tool. |
| Phù hợp chi phí | Theo dõi prompt tokens, độ trễ, dung lượng context, quota. |
| Nâng cấp an toàn | Ghi rõ version, dự đoán trước dữ liệu bị cắt và kiểm tra lại sau khi đổi dependency. |

## 11. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `get` trả về ít hơn `maxMessages` | Cắt đến ranh giới `USER`, không giữ phần đuôi lượt cũ. | Kiểm tra chuỗi message đầu vào, vị trí cắt thô và `maxMessages`. |
| Memory rỗng ngay sau khi thêm tool-heavy turn | Một lượt có số message lớn hơn giới hạn, không còn `USER` kế tiếp. | Tăng giới hạn phù hợp hoặc dùng Session Memory/compaction theo lượt. |
| Khi đổi version, assistant message cũ biến mất | Version mới loại trọn lượt thay vì cắt giữa lượt. | So sánh dependency và kết quả bài lab A; xác nhận không phải lỗi repository. |
| Không thấy tool message trong memory | Advisor mặc định nằm ngoài ToolCallingAdvisor; hoặc repository không hỗ trợ tool messages. | Kiểm tra thứ tự Advisor và khả năng serialize của store. |
| Prompt quá dài dù bộ nhớ chỉ có ít message | Một message/tool result lớn, không có giới hạn token riêng. | Đặt ngân sách token, cắt/chắt lọc tool output, đo usage. |
| Chat mới đọc được ký ức của người khác | Dùng chung hoặc không xác thực `conversationId`. | Cấp ID theo chủ sở hữu, kiểm tra quyền trước mỗi thao tác. |
| Dữ liệu trong JDBC không còn sau cắt | `ChatMemory` đã ghi lại cửa sổ được giữ; JDBC chỉ lưu phần đó. | Dùng kho lịch sử đầy đủ hoặc Session Memory theo nhu cầu. |
| Đổi sang Session Memory nhưng hội thoại cũ trống | Chat Memory và Session Memory dùng schema/store khác nhau. | Thiết kế import/migration rõ ràng nếu cần giữ dữ liệu cũ. |
| Mất lượt khi gửi đồng thời hai request | Đọc-sửa-ghi thiếu phối hợp. | Bảo đảm xử lý tuần tự hoặc cơ chế concurrency control theo conversation. |

## 12. Câu hỏi tự kiểm tra

1. Ranh giới lượt được xác định bằng `UserMessage` hay bằng cặp `UserMessage`–`AssistantMessage` cố định?
2. Vì sao `maxMessages(3)` có thể chỉ trả về hai message sau khi thêm bốn message?
3. Nếu cửa sổ tràn và không còn `UserMessage` nào nằm phía sau điểm cắt thô, điều gì xảy ra?
4. Vì sao một `SystemMessage` thường được giữ lại dù các lượt cũ đã bị loại?
5. Bản phát hành nào công bố cơ chế *turn-boundary snapping* của `MessageWindowChatMemory`?
6. Vì sao kết quả của bài thử `maxMessages(4)` với ba cặp hỏi–đáp có thể giống nhau ở cả hai thuật toán?
7. `MessageChatMemoryAdvisor` nằm ngoài tool loop thì thường lưu những thông điệp nào?
8. Session Memory khác `ChatMemoryRepository` dạng cửa sổ ở điểm nào về vòng đời dữ liệu đã bị loại khỏi prompt?
9. Nếu cần giữ 10 **lượt** thay vì 10 **message**, bạn nên chọn loại cấu hình nào?
10. Có thể dùng `VectorStore` như một giải pháp tự động sao lưu mọi message bị cửa sổ loại không? Vì sao?

## Tài liệu tham khảo và kiểm tra phiên bản

- [Spring AI 2.0.0-RC1 release notes (06/06/2026)](https://spring.io/blog/2026/06/06/spring-ai-2-0-0-RC1-available-now/): mốc công bố *turn-boundary snapping*, thay đổi tool calling và Advisor.
- [Spring AI 1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html): tài liệu nhánh 1.x về `MessageWindowChatMemory`, giới hạn cửa sổ và repository.
- [Spring AI 2.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): mô tả chính thức về điểm cắt theo ranh giới lượt.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): thuật toán cửa sổ, cách xử lý `SystemMessage` và thông báo deprecated.
- [Spring AI — MessageWindowChatMemory.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): tham khảo implementation mới; khi cần kiểm chứng bản cụ thể, chuyển sang đúng Git tag của bản đó.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): thứ tự `MessageChatMemoryAdvisor` với `ToolCallingAdvisor` và khả năng lưu tool message.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): log sự kiện, active view, lượt và compaction.
- [Spring AI — Upgrade Notes (2.1)](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): ghi chú chuyển sang Session Memory, đường dẫn tới hướng dẫn migration và các thay đổi liên quan.

