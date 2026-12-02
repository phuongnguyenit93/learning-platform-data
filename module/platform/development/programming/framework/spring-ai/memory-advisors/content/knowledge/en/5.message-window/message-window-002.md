# Cấu hình maxMessages và phân biệt số thông điệp với số lượt

## 1. Mục tiêu và bối cảnh

Trong một cuộc trò chuyện dài với AI, mỗi câu hỏi mới có thể cần thông tin từ những câu hỏi và câu trả lời trước. Tuy nhiên, đưa toàn bộ lịch sử vào mọi lần gọi mô hình sẽ khiến prompt ngày càng dài, tăng chi phí, độ trễ và nguy cơ chạm giới hạn cửa sổ ngữ cảnh.

Spring AI cung cấp **MessageWindowChatMemory** để quản lý lịch sử theo một **cửa sổ thông điệp**. Cấu hình quan trọng nhất là **maxMessages**: số thông điệp tối đa mà bộ nhớ dạng cửa sổ cố gắng duy trì cho từng cuộc trò chuyện.

Sau bài học, bạn có thể:

- Cấu hình **maxMessages** bằng **MessageWindowChatMemory** và sử dụng bộ nhớ đó qua **ChatClient Advisor**.
- Phân biệt chính xác **message (thông điệp)**, **turn (lượt trao đổi)**, **request (lần gọi mô hình)** và **token**.
- Dự đoán thông điệp nào còn trong cửa sổ khi lịch sử vượt giới hạn, kể cả trường hợp một lượt bị chia đôi.
- Thực hành kiểm tra lịch sử bằng **ChatMemory.get(conversationId)**.
- Chọn kích thước cửa sổ phù hợp với yêu cầu về ngữ cảnh, hiệu năng, quyền riêng tư và tính nhất quán.

Bài này thuộc chủ đề **SPRING_AI_MEMORY_ADVISORS**: quản lý ngữ cảnh hội thoại trong Spring AI bằng ChatMemory, ChatMemoryRepository và Advisor gắn với ChatClient.

## 2. maxMessages thực sự giới hạn cái gì?

**maxMessages là giới hạn theo số phần tử thông điệp (Message) của bộ nhớ cửa sổ, không phải số lần người dùng đặt câu hỏi.**

Một hội thoại đơn giản thường có dạng:

~~~text
UserMessage("Chào bạn")             ← 1 thông điệp
AssistantMessage("Chào bạn!")       ← 1 thông điệp
UserMessage("Bạn nhớ tôi không?")   ← 1 thông điệp
AssistantMessage("...")             ← 1 thông điệp
~~~

Đoạn hội thoại có **4 thông điệp**, tương ứng **2 lượt hỏi đáp hoàn chỉnh** nếu định nghĩa một lượt là một cặp hỏi và trả lời.

| Khái niệm | Đơn vị đếm | Ví dụ |
|---|---|---|
| **Thông điệp (message)** | Một đối tượng thông điệp, thường có vai trò user, assistant hoặc system | Một câu hỏi của người dùng hoặc một phản hồi của trợ lý |
| **Lượt hỏi đáp (turn)** | Một vòng trao đổi giữa người dùng và trợ lý theo cách ứng dụng định nghĩa | User hỏi một câu, assistant trả lời một câu |
| **Lần gọi mô hình (request)** | Một lời gọi tới model/API | Một lượt có thể dẫn đến nhiều lời gọi khi ứng dụng dùng công cụ hoặc chạy nhiều bước |
| **Token** | Đơn vị văn bản/multimodal mà mô hình xử lý | Hai thông điệp có thể có độ dài từ vài token tới hàng nghìn token |

**Không có phép đổi cố định từ maxMessages sang số lượt.** Quy tắc “2 thông điệp = 1 lượt” chỉ gần đúng cho tình huống lý tưởng: mỗi lượt được lưu đúng một UserMessage và một AssistantMessage.

Trong các luồng nâng cao, lịch sử có thể còn chứa thông điệp system, tool hoặc những loại thông điệp khác tùy cách ứng dụng và Advisor ghi bộ nhớ. Một lượt cũng có thể bắt đầu bằng câu hỏi của người dùng nhưng chưa có phản hồi. Vì vậy, không thể dựa vào số lượt trong giao diện để khẳng định chính xác số Message được lưu.

### Ví dụ đếm cơ bản

Giả sử cấu hình **maxMessages = 6** và mỗi lượt hoàn chỉnh có đúng hai thông điệp:

- Lượt 1: User 1 + Assistant 1 → tổng cộng 2 message.
- Lượt 2: User 2 + Assistant 2 → tổng cộng 4 message.
- Lượt 3: User 3 + Assistant 3 → tổng cộng 6 message.
- Lượt 4: User 4 + Assistant 4 → tổng cộng 8 message trước khi áp dụng giới hạn; cửa sổ sẽ loại các thông điệp cũ để chỉ còn tối đa 6 thông điệp.

Khi chỉ có các cặp User/Assistant và việc cắt được thực hiện sau mỗi cặp, kết quả cuối thường còn ba lượt gần nhất. Tuy nhiên, **maxMessages = 6 không có nghĩa Spring AI cam kết lưu chính xác ba lượt** trong mọi tình huống.

## 3. Cấu hình MessageWindowChatMemory

Trong Spring AI 1.x, có thể tạo bộ nhớ dạng cửa sổ như sau:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(6)
    .build();
~~~

Các thành phần có trách nhiệm khác nhau:

- **MessageWindowChatMemory** quyết định cách giới hạn số thông điệp của một cuộc trò chuyện.
- **maxMessages(6)** thiết lập độ dài cửa sổ. Đây là giới hạn theo **message**.
- **InMemoryChatMemoryRepository** là kho lưu trữ trong bộ nhớ tiến trình để thực hành; ứng dụng khởi động lại thì không thể dựa vào kho này để khôi phục lịch sử cũ.
- **ChatMemory** là giao diện cho các thao tác thêm, đọc và xóa thông điệp theo conversation ID.

Khi ứng dụng cần lưu bền vững, có thể chọn một triển khai ChatMemoryRepository phù hợp với hệ quản trị dữ liệu đang sử dụng. **Chuyển repository không làm maxMessages trở thành giới hạn theo số lượt hoặc số token.**

Nên khai báo maxMessages một cách tường minh trong các ví dụ, bài thực hành và cấu hình sản phẩm để tránh phụ thuộc vào giá trị mặc định của thư viện hoặc khác biệt giữa các phiên bản.

## 4. Mô phỏng một cửa sổ có kích thước lẻ

Hãy dùng **maxMessages = 5** để thấy rõ vì sao thông điệp và lượt là hai đơn vị khác nhau.

Ký hiệu:

- **U1**: thông điệp người dùng của lượt 1.
- **A1**: thông điệp trợ lý của lượt 1.
- Các số tiếp theo tương ứng các lượt 2, 3 và 4.

Giả sử mỗi lượt ghi hai thông điệp, không có system/tool message, và lịch sử được đọc sau khi cặp thông điệp của lượt đó đã được thêm.

| Thời điểm kiểm tra | Lịch sử vừa phát sinh | Cửa sổ tối đa 5 message | Nhận xét |
|---|---|---|---|
| Sau lượt 1 | U1, A1 | **U1, A1** | 2 message |
| Sau lượt 2 | U2, A2 | **U1, A1, U2, A2** | 4 message |
| Sau lượt 3 | U3, A3 | **A1, U2, A2, U3, A3** | Loại U1; chỉ còn phản hồi A1 của lượt 1 |
| Sau lượt 4 | U4, A4 | **A2, U3, A3, U4, A4** | Lượt 2 cũng chỉ còn A2 |

Đây là mô hình minh họa quy tắc loại thông điệp cũ theo thứ tự thời gian. Khi có thông điệp system hoặc cơ chế lưu đặc biệt, kết quả thực tế có thể khác và cần kiểm tra triển khai đang dùng.

~~~text
Sau lượt 3, giới hạn 5 thông điệp:

Đã bị loại                 Còn trong cửa sổ
┌─────┐                   ┌─────┬─────┬─────┬─────┬─────┐
│ U1  │                   │ A1  │ U2  │ A2  │ U3  │ A3  │
└─────┘                   └─────┴─────┴─────┴─────┴─────┘
                            ↑
                            Mất câu hỏi U1 nhưng còn câu trả lời A1
~~~

**Hệ quả:** cắt cửa sổ theo message có thể giữ một nửa lượt hội thoại. Điều này thường không nghiêm trọng nếu câu trả lời có đủ ngữ cảnh, nhưng cũng có thể khiến mô hình hiểu sai nguồn gốc của một câu trả lời.

Dùng maxMessages chẵn có thể giúp các cặp User/Assistant khớp nhau **trong ví dụ đơn giản**, nhưng không bảo đảm mọi lịch sử đều tròn lượt. Một lượt chưa hoàn tất, message system, lời gọi công cụ hoặc thao tác thêm thông điệp thủ công đều có thể làm thay đổi số lượng.

## 5. Thực hành: thêm thông điệp và đọc cửa sổ

Để quan sát hành vi của bộ nhớ mà không phụ thuộc vào độ ngẫu nhiên của phản hồi mô hình, ta tạo trực tiếp một ChatMemory và thêm ba cặp thông điệp:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

// Đặt đoạn mã trong một phương thức Java của ứng dụng.
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(5)
    .build();

String conversationId = "java-learning-chat-001";

memory.add(conversationId, List.of(
    new UserMessage("U1: Tôi đang học Spring Boot."),
    new AssistantMessage("A1: Tôi sẽ giúp bạn học Spring Boot.")
));

memory.add(conversationId, List.of(
    new UserMessage("U2: Tôi có 30 phút mỗi ngày."),
    new AssistantMessage("A2: Tôi đã ghi nhận 30 phút mỗi ngày.")
));

memory.add(conversationId, List.of(
    new UserMessage("U3: Hãy bắt đầu với dependency injection."),
    new AssistantMessage("A3: Ta sẽ tìm hiểu về dependency injection.")
));

List<Message> recentMessages = memory.get(conversationId);

System.out.println("Số thông điệp: " + recentMessages.size());
recentMessages.forEach(
    message -> System.out.println(message.getMessageType())
);
~~~

Ở trường hợp chỉ có UserMessage và AssistantMessage, kỳ vọng sau lần thêm cuối là:

~~~text
Số thông điệp: 5
ASSISTANT
USER
ASSISTANT
USER
ASSISTANT
~~~

Trình tự còn lại tương ứng **A1, U2, A2, U3, A3**. Trình tự đã được quản lý theo danh sách thông điệp, không theo một danh sách “lượt” riêng biệt.

**Thử thêm:** đổi maxMessages thành 4, chạy lại thao tác từ trạng thái bộ nhớ rỗng. Với cùng ba cặp thông điệp, kết quả kỳ vọng là **U2, A2, U3, A3**.

Lưu ý rằng kết quả quan sát trực tiếp bằng get(conversationId) cho biết **lịch sử mà ChatMemory hiện trả về**. Nó không thay thế việc kiểm tra toàn bộ prompt thực sự gửi tới mô hình, vì ChatClient còn có thể thêm system prompt, tài liệu truy xuất, lời gọi công cụ hoặc dữ liệu khác.

## 6. Kết nối cửa sổ thông điệp với ChatClient qua Advisor

Khi cần bộ nhớ trong các lượt chat thực tế, ta gắn ChatMemory với **MessageChatMemoryAdvisor**. Advisor có nhiệm vụ phối hợp giữa yêu cầu ChatClient và lịch sử trong ChatMemory.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

// Giả sử chatModel đã được Spring cấu hình và cung cấp cho lớp này.
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(6)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

String conversationId = "session-minh-01";

// Lượt 1
String response1 = client.prompt()
    .user("Tôi học Java mỗi tối thứ Hai và thứ Tư.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Lượt 2, dùng cùng conversationId
String response2 = client.prompt()
    .user("Tôi học vào những ngày nào?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Trong ví dụ này:

1. **ChatClient** thực hiện các lời gọi mô hình.
2. **Advisor** đọc lịch sử liên quan tới conversationId, bổ sung vào ngữ cảnh và phối hợp cập nhật lịch sử sau khi xử lý.
3. **ChatMemory** áp dụng chính sách cửa sổ khi quản lý các thông điệp đã lưu.
4. Hai lượt dùng **cùng conversationId**, vì vậy lượt 2 có thể sử dụng thông tin "thứ Hai và thứ Tư" của lượt 1 khi thông điệp đó còn được giữ.

Nếu đổi ID ở lượt 2 thành một cuộc trò chuyện khác, lịch sử ở lượt 1 không được dùng làm bộ nhớ của cuộc trò chuyện mới.

**Một điểm dễ nhầm:** maxMessages giới hạn lịch sử do ChatMemory quản lý; nó **không giới hạn số lượng tất cả thông điệp trong prompt cuối cùng**. Ví dụ, system prompt được cấu hình riêng trong ChatClient và các tài liệu RAG bổ sung qua Advisor khác vẫn có thể làm tăng độ dài đầu vào mô hình.

## 7. Những trường hợp cần cẩn trọng khi đếm message

### 7.1. Thông điệp hệ thống

SystemMessage mang chỉ dẫn có vai trò riêng trong quá trình xử lý. Một số triển khai bộ nhớ cửa sổ dành quy tắc ưu tiên hoặc thay thế cho system message, thay vì áp dụng y hệt cách loại UserMessage/AssistantMessage. Vì thế, **không suy ra hành vi cắt system message chỉ từ bảng ví dụ User/Assistant**.

Ngoài ra, system prompt do ứng dụng cấu hình trong ChatClient không nhất thiết được lưu như một thông điệp trong ChatMemoryRepository. Cần phân biệt “đang có trong prompt gửi mô hình” với “đang có trong repository”.

### 7.2. Lời gọi công cụ và xử lý nhiều bước

Một câu hỏi có thể khiến ứng dụng gọi mô hình, gọi công cụ, rồi gọi mô hình lần nữa. Tùy cách Advisor và logic ứng dụng lưu các sự kiện đó, lịch sử có thể bao gồm nhiều đối tượng Message hoặc chỉ các thông điệp người dùng và trợ lý cuối cùng.

Do đó, không tính maxMessages bằng số request HTTP, số lần gọi model hay số lần gọi tool. **Hãy quan sát danh sách ChatMemory.get(conversationId) trên chính phiên bản và luồng xử lý đang dùng.**

### 7.3. Hội thoại đang dở

Khi chỉ có câu hỏi của người dùng mà chưa ghi phản hồi trợ lý, tổng số thông điệp có thể là số lẻ. Khi tiếp tục ghi phản hồi, một thông điệp cũ có thể bị loại. Nếu ứng dụng tự thêm từng message trong các bước tách biệt, thời điểm cắt cửa sổ cũng ảnh hưởng đến nội dung được đọc.

### 7.4. Hai cuộc trò chuyện và nhiều người dùng

Giới hạn cửa sổ được áp dụng đối với lịch sử của một conversation ID, không phải “tất cả thông điệp của tất cả người dùng cộng lại chỉ còn maxMessages”.

~~~text
Conversation A — maxMessages = 4:  [U5, A5, U6, A6]
Conversation B — maxMessages = 4:  [U1, A1]
~~~

Bảo đảm conversation ID không bị gán chéo giữa các phiên. Trong ứng dụng nhiều người dùng, phải kiểm tra người dùng có quyền truy cập vào conversation ID trước khi đọc/ghi lịch sử; chỉ biết một ID không đồng nghĩa có quyền xem nội dung.

## 8. maxMessages không phải giới hạn token

Hai lịch sử cùng có 6 message có thể khác nhau rất lớn về kích thước:

~~~text
Lịch sử A: 6 thông điệp ngắn, mỗi thông điệp khoảng 20 token
Lịch sử B: 6 thông điệp dài, mỗi thông điệp khoảng 2.000 token
~~~

Tổng lượng dữ liệu khác nhau hàng chục lần dù cả hai cùng thỏa maxMessages = 6. Nếu có prompt hệ thống, kết quả truy xuất Vector Store, tài liệu đính kèm hoặc thông điệp công cụ, token thực tế của yêu cầu có thể còn lớn hơn.

Khi tối ưu chi phí và giới hạn mô hình, cần đánh giá đồng thời:

| Yếu tố | maxMessages có tự giải quyết không? | Hướng xử lý |
|---|---|---|
| Số thông điệp lịch sử | **Có**, theo chính sách cửa sổ | Chọn số message phù hợp |
| Tổng token lịch sử | **Không** | Theo dõi token, hạn chế thông điệp quá dài, tóm tắt khi cần |
| Dữ kiện đã bị đẩy ra khỏi cửa sổ | **Không** | Tóm tắt hoặc truy xuất bộ nhớ ngữ nghĩa phù hợp |
| Chi phí và độ trễ | **Chỉ hỗ trợ gián tiếp** | Đo token, độ trễ và chất lượng câu trả lời thực tế |
| Độ nhất quán của thông tin cũ | **Không** | Cập nhật dữ kiện, quản lý phiên bản/thời điểm và độ tin cậy |
| Quyền riêng tư khi lưu trữ | **Không** | Phân quyền, chính sách lưu/xóa và bảo vệ dữ liệu |

Đối với nhu cầu nhớ lại thông tin rất cũ, có thể phối hợp cửa sổ message với **Vector Store** để tìm dữ kiện liên quan. Nhưng kết quả tìm kiếm ngữ nghĩa phải được kiểm tra về tính liên quan, thời điểm và quyền truy cập; việc truy xuất một đoạn văn không tự chứng minh nó luôn đúng.

## 9. Chọn maxMessages như thế nào?

Không tồn tại một con số dùng tốt cho mọi trợ lý. Giá trị phù hợp phụ thuộc vào độ dài câu hỏi, số bước xử lý, độ dài câu trả lời, thời gian cần duy trì mạch hội thoại và giới hạn token của mô hình.

Một cách làm thực tế:

1. **Xác định ngữ cảnh cần nhớ gần nhất.** Ví dụ, trợ lý giải đáp nhanh thường chỉ cần vài trao đổi; trợ lý lên kế hoạch có thể cần ghi nhớ nhiều quyết định hơn.
2. **Bắt đầu bằng một giới hạn message rõ ràng.** Chọn giá trị thực nghiệm theo cấu trúc thông điệp của ứng dụng; không coi nó là số lượt.
3. **Chạy các kịch bản hội thoại dài.** Đặc biệt kiểm tra thông tin xuất hiện ở đầu phiên, câu trả lời phụ thuộc câu hỏi cũ và những lượt có sử dụng công cụ.
4. **Đo tác động.** Ghi nhận số Message, số token đầu vào, độ trễ, chi phí và tỷ lệ câu trả lời sử dụng đúng dữ kiện.
5. **Điều chỉnh hoặc bổ sung chiến lược khác.** Nếu cần lưu dữ kiện xa hơn cửa sổ, kết hợp tóm tắt, lưu cấu trúc hoặc truy xuất từ Vector Store phù hợp thay vì chỉ tăng maxMessages vô hạn.

Không nên dùng maxMessages quá nhỏ nếu các câu hỏi thường phụ thuộc chặt vào nhiều lượt trước; cũng không nên mặc định tăng thật lớn khi nhiều thông điệp cũ đã hết giá trị.

## 10. Bài tập thực hành có kiểm chứng

Hãy thiết lập ba cấu hình khác nhau cho cùng kịch bản gồm bốn cặp User/Assistant: **maxMessages = 3**, **maxMessages = 4** và **maxMessages = 8**. Tạo ChatMemory riêng cho từng cấu hình hoặc xóa lịch sử giữa các lần chạy, tránh dữ liệu còn sót làm sai phép so sánh.

| Giá trị | Số message mới tạo | Số message tối đa còn lại | Điều cần kiểm tra |
|---|---:|---:|---|
| 3 | 8 | 3 | Có khả năng chỉ còn một nửa của một lượt cũ |
| 4 | 8 | 4 | Trong ví dụ thuần cặp hỏi đáp, thường còn hai lượt hoàn chỉnh |
| 8 | 8 | 8 | Giữ đủ cả bốn lượt nếu không có message bổ sung |

Sau đó thử một thông điệp rất dài để quan sát rằng số message vẫn không đổi theo chiều dài văn bản. Nếu có sử dụng ChatClient, lặp lại một câu hỏi yêu cầu dữ kiện ở lượt 1 và so sánh kết quả khi dữ kiện còn hoặc đã rời cửa sổ. Hãy kiểm tra bộ nhớ trực tiếp để tránh nhầm một câu trả lời đoán đúng với khả năng thực sự nhớ thông tin.

**Câu hỏi tự kiểm tra**

1. Vì sao maxMessages = 10 không luôn tương đương 5 lượt?
2. Nếu maxMessages = 5, ba lượt đầy đủ chỉ gồm UserMessage và AssistantMessage thì những message nào còn lại sau lượt thứ ba?
3. Vì sao tăng maxMessages từ 5 lên 10 không bảo đảm prompt nằm trong giới hạn token của mô hình?
4. Nếu muốn giữ sở thích người dùng từ vài tháng trước, khi nào bạn sẽ dùng bộ nhớ ngữ nghĩa thay vì tiếp tục tăng cửa sổ message?
5. Trong hệ thống nhiều người dùng, điều gì phải được kiểm tra trước khi đọc lịch sử theo conversation ID?

## 11. Ghi nhớ

**maxMessages giới hạn số thông điệp được MessageWindowChatMemory quản lý trong cửa sổ lịch sử của từng cuộc trò chuyện.** Nó không biểu thị số lượt hỏi đáp, số lần gọi model hay số token. Trong ví dụ đơn giản, một lượt thường có hai message, nhưng lượt có thể bị chia đôi khi cửa sổ cắt theo message, và nhiều luồng thực tế không tuân theo mô hình một cặp User/Assistant.

Kết hợp **ChatMemory**, **ChatMemoryRepository** và **MessageChatMemoryAdvisor** giúp ChatClient tái sử dụng ngữ cảnh theo conversation ID. Để duy trì chất lượng trong hội thoại dài, hãy đo token, kiểm tra các message thực sự được lưu, cân nhắc tóm tắt/truy xuất ngữ nghĩa qua Vector Store và bảo vệ dữ liệu hội thoại bằng phân quyền cùng chính sách lưu trữ phù hợp.
