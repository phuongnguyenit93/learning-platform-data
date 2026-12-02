# Bộ nhớ hội thoại và giới hạn của ChatClient không lưu trạng thái

`ChatClient` là API thuận tiện để xây dựng và gửi request đến chat model, nhưng bản thân một instance `ChatClient` không tự ghi nhớ các câu hỏi và câu trả lời của người dùng giữa những lần gọi. Mỗi request chỉ có ngữ cảnh mà ứng dụng đưa vào prompt hoặc bổ sung qua advisor. Muốn hội thoại nhiều lượt, ứng dụng phải lưu lịch sử, xác định đúng cuộc hội thoại và nạp các message cần thiết vào request tiếp theo.

Spring AI cung cấp abstraction `ChatMemory` cùng các thành phần như `MessageWindowChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` để tổ chức lịch sử hội thoại. Chúng giúp quản lý message và chèn lịch sử vào lời gọi `ChatClient`; chúng không thay thế trạng thái nghiệp vụ, authorization, quản lý phiên người dùng hoặc chính sách lưu trữ của ứng dụng.

## 1. Vì sao ChatClient không tự nhớ hội thoại?

Một lần gọi `ChatClient` tạo request từ các message, options và advisors hiện có. Khi request hoàn tất, client không tự động gắn câu trả lời vào một cuộc hội thoại dùng chung cho lần gọi sau. Nếu lượt tiếp theo chỉ gửi câu hỏi mới, model không có căn cứ để biết các tham chiếu như “điều đó”, “ví dụ vừa rồi” hoặc “tiếp tục phần trước” nói đến nội dung nào.

Ví dụ hai request độc lập:

```java
String first = chatClient.prompt()
        .user("Interface trong Java là gì?")
        .call()
        .content();

String second = chatClient.prompt()
        .user("Cho tôi một ví dụ thực tế về nó.")
        .call()
        .content();
```

Request thứ hai không tự nhận được câu hỏi và câu trả lời thứ nhất. Việc dùng cùng một biến `chatClient` không làm nó trở thành một bộ nhớ hội thoại. Nếu muốn giữ ngữ cảnh, ứng dụng cần gửi lịch sử tường minh hoặc cấu hình một cơ chế memory/advisor.

Đây là một đặc tính có ích cho khả năng mở rộng: client có thể được dùng lại giữa nhiều request mà không trộn lịch sử của các người dùng. Trạng thái hội thoại cần được định danh và lưu trữ có chủ đích ở tầng ứng dụng.

## 2. Phân biệt ChatClient, ChatModel, ChatMemory và trạng thái nghiệp vụ

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Có tự lưu lịch sử qua các lần gọi không? |
|---|---|---|
| `ChatModel` | Gửi `Prompt` đến model và nhận `ChatResponse` | Không |
| `ChatClient` | API fluent để dựng prompt, options, advisors và gọi model | Không, nếu không cấu hình cơ chế memory |
| `ChatMemory` | Đọc, thêm và xóa message theo conversation ID | Có, tùy repository được cấu hình |
| `ChatMemoryRepository` | Lưu/đọc message của từng conversation | Có, theo implementation |
| `MessageChatMemoryAdvisor` | Đưa lịch sử từ `ChatMemory` vào request và cập nhật memory theo luồng advisor | Dùng memory được cung cấp |
| Application database/domain service | Lưu user, phiên, quyền, trạng thái đơn hàng, workflow và dữ liệu nghiệp vụ | Có, theo thiết kế ứng dụng |

`ChatMemory` chỉ giải quyết phần lịch sử hội thoại cần gửi lại cho model. Nó không phải database tổng quát để lưu giỏ hàng, quyền truy cập, trạng thái thanh toán, kết quả phê duyệt hoặc mọi dữ kiện nghiệp vụ. Những dữ liệu đó phải được lưu và kiểm tra bằng service/repository nghiệp vụ riêng.

## 3. Vòng đời của một lượt hội thoại có memory

Một request nhiều lượt thường đi qua các bước:

1. Client gửi `conversationId` cùng message mới.
2. Backend xác thực người dùng và kiểm tra họ có quyền truy cập conversation đó.
3. Ứng dụng lấy lịch sử tương ứng từ memory repository.
4. Advisor hoặc service đưa lịch sử cùng message mới vào prompt.
5. `ChatClient` gọi chat model.
6. Sau khi nhận phản hồi hợp lệ, lịch sử được cập nhật theo cơ chế memory.
7. Ứng dụng trả kết quả và metadata cần thiết cho client.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Spring Boot API
    participant Auth as Authorization
    participant Mem as ChatMemory
    participant AI as ChatClient / ChatModel
    U->>API: conversationId + message
    API->>Auth: Kiểm tra quyền conversation
    Auth-->>API: Cho phép
    API->>Mem: get(conversationId)
    Mem-->>API: Lịch sử liên quan
    API->>AI: Prompt + history + message mới
    AI-->>API: Assistant response
    API->>Mem: add(user message, assistant message)
    API-->>U: Câu trả lời
```

Khi dùng advisor, một số bước đọc và cập nhật memory được advisor thực hiện tự động. Tuy vậy, backend vẫn phải kiểm tra conversation ID và quyền truy cập trước khi gọi `ChatClient`.

## 4. ChatMemory và ChatMemoryRepository

`ChatMemory` là abstraction thao tác với message theo conversation ID. Các thao tác cơ bản thường gồm:

- `get(conversationId)`: lấy các message được lưu cho cuộc hội thoại.
- `add(conversationId, messages)`: thêm một hoặc nhiều message vào lịch sử.
- `clear(conversationId)`: xóa lịch sử của cuộc hội thoại.

`ChatMemoryRepository` là abstraction lưu trữ bên dưới. Tùy phiên bản Spring AI, repository có thể cung cấp các thao tác tìm, lưu và xóa message theo conversation ID. Implementation có thể lưu trong bộ nhớ tiến trình, JDBC hoặc một hệ thống lưu trữ khác được hỗ trợ.

Không nên đồng nhất hai abstraction này: `ChatMemory` định nghĩa cách ứng dụng làm việc với lịch sử, còn repository quyết định lịch sử được lưu ở đâu và tồn tại qua vòng đời nào.

## 5. Cấu hình MessageWindowChatMemory

`MessageWindowChatMemory` là implementation quản lý một cửa sổ message có giới hạn. Khi lịch sử dài hơn cấu hình, các message cũ có thể bị loại khỏi cửa sổ theo chính sách của implementation để giới hạn context gửi đến model.

Ví dụ cấu hình memory trong bộ nhớ:

```java
@Configuration
class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }
}
```

Ví dụ dùng `InMemoryChatMemoryRepository` phù hợp cho demo hoặc test đơn giản. Dữ liệu trong bộ nhớ tiến trình có thể mất khi ứng dụng khởi động lại và không tự chia sẻ giữa nhiều instance. `maxMessages(20)` là giới hạn theo số message, không phải số cặp lượt hay token. Cần kiểm tra chính sách xử lý system message và cách cắt cửa sổ của phiên bản đang sử dụng.

Một cửa sổ theo số message giúp giới hạn lịch sử nhưng không đảm bảo prompt luôn nằm trong context window: một message đơn lẻ vẫn có thể rất dài. Ứng dụng cần thêm giới hạn độ dài, chọn lọc context hoặc ước lượng token khi yêu cầu đó quan trọng.

## 6. Dùng MessageChatMemoryAdvisor với ChatClient

`MessageChatMemoryAdvisor` giúp kết nối `ChatMemory` với lời gọi `ChatClient`. Advisor lấy lịch sử theo conversation ID, thêm message liên quan vào prompt và cập nhật memory theo luồng xử lý.

Ví dụ cấu hình:

```java
@Configuration
class ChatClientConfiguration {

    @Bean
    ChatClient conversationChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Khi gọi, truyền conversation ID qua advisor parameter:

```java
String answer = conversationChatClient.prompt()
        .user("Giải thích thêm bằng một ví dụ.")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Tên class, builder và cách truyền parameter cần được đối chiếu với phiên bản Spring AI của dự án. `ChatMemory.CONVERSATION_ID` là khóa chuẩn thường dùng để advisor xác định lịch sử nào cần đọc/ghi. Nếu không truyền đúng conversation ID, advisor có thể dùng giá trị mặc định hoặc không tìm được lịch sử mong muốn tùy cấu hình.

### 6.1. Đừng dùng một conversation ID cố định cho mọi người

Nếu mọi request đều dùng cùng một ID, message của các người dùng có thể bị trộn vào cùng lịch sử. Conversation ID phải được xác định theo cuộc hội thoại thực và được backend ràng buộc với user/tenant. Không lấy một ID do client gửi lên rồi tin rằng ID đó chứng minh quyền sở hữu.

### 6.2. Advisor không thay thế authorization

Advisor tập trung vào việc xử lý prompt và memory. Nó không tự xác minh người gửi có quyền đọc conversation hay không. Hãy kiểm tra quyền trước khi gọi client; nếu cần, dùng một service facade để mọi request đều đi qua bước kiểm tra này.

## 7. Quản lý conversation ID an toàn

Conversation ID là khóa định danh lịch sử, không phải credential. Một ID khó đoán vẫn không thay thế authorization.

Backend nên:

- Tạo conversation ID hoặc xác minh ID được tạo hợp lệ.
- Lưu quan hệ giữa conversation, user và tenant.
- Kiểm tra quyền ở mỗi request, kể cả khi người dùng đã từng truy cập conversation.
- Không cho phép đọc lịch sử của tenant khác.
- Giới hạn số conversation và thời gian tồn tại theo policy.
- Không đưa ID nhạy cảm vào log hoặc metric label nếu không cần.

Ví dụ kiểm tra trước khi gọi model:

```java
Conversation conversation = conversationRepository
        .findByIdAndOwnerId(conversationId, currentUserId)
        .orElseThrow(() -> new AccessDeniedException("Không có quyền truy cập hội thoại"));

String answer = conversationChatClient.prompt()
        .user(message)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversation.getId()))
        .call()
        .content();
```

`Conversation`, `conversationRepository` và `currentUserId` là thành phần do ứng dụng định nghĩa. Ví dụ cho thấy ID dùng trong memory phải đến từ conversation đã được backend xác minh.

## 8. Memory trong bộ nhớ và memory bền vững

Lựa chọn repository ảnh hưởng trực tiếp đến độ bền dữ liệu và khả năng mở rộng:

| Loại lưu trữ | Ưu điểm | Giới hạn |
|---|---|---|
| In-memory repository | Dễ cấu hình, phù hợp demo/unit test | Mất khi process dừng; không chia sẻ giữa instance |
| JDBC/database | Bền vững, có thể truy vấn và backup theo hệ thống | Cần schema, migration, index và quản lý transaction |
| Repository tùy chỉnh | Có thể tích hợp storage hiện có hoặc chính sách riêng | Phải tự đảm bảo thứ tự, concurrency, retention và khả năng phục hồi |

Với môi trường nhiều instance, memory lưu trong heap của một instance có thể khiến request kế tiếp đến instance khác không thấy lịch sử. Dùng repository dùng chung hoặc định tuyến session nhất quán nếu kiến trúc yêu cầu. Không dựa vào sticky session như cơ chế lưu trữ bền vững duy nhất.

Nếu dùng JDBC repository, cấu hình datasource, schema và migration theo hướng dẫn của starter/version. Không tự giả định tên bảng hoặc cột giống nhau giữa các phiên bản. Chỉ lưu message cần thiết; media lớn nên được lưu ở object storage và message giữ tham chiếu đã kiểm soát.

## 9. Quản lý lịch sử tường minh thay vì advisor

Có thể dùng `ChatMemory` trực tiếp nếu muốn kiểm soát từng bước:

```java
String send(String conversationId, String text) {
    List<Message> history = chatMemory.get(conversationId);

    List<Message> promptMessages = new ArrayList<>(history);
    UserMessage userMessage = new UserMessage(text);
    promptMessages.add(userMessage);

    ChatResponse response = chatModel.call(new Prompt(promptMessages));
    AssistantMessage assistantMessage = response.getResult().getOutput();

    chatMemory.add(conversationId, List.of(userMessage, assistantMessage));
    return assistantMessage.getText();
}
```

Ví dụ lược bỏ validation, authorization, system instruction, xử lý response thiếu và transaction. Trong ứng dụng thật, cần bổ sung system message do server quản lý và chỉ cập nhật memory sau khi có phản hồi hợp lệ. Nếu lời gọi model lỗi, không ghi một assistant message giả hoặc coi lượt đó là hoàn tất.

Quản lý tường minh phù hợp khi cần:

- Chọn message cụ thể thay vì đưa toàn bộ lịch sử vào prompt.
- Kết hợp summary, dữ liệu truy xuất và lịch sử gần nhất.
- Ghi nhận trạng thái từng lượt hoặc audit riêng.
- Áp dụng chính sách lưu trữ khác nhau theo loại message.
- Kiểm soát chính xác thời điểm commit lịch sử.

Advisor phù hợp khi muốn tích hợp memory vào `ChatClient` với ít code lặp hơn. Hai cách có thể cùng tồn tại trong ứng dụng, nhưng một luồng nên có nguồn lịch sử rõ ràng để tránh thêm message trùng hai lần.

## 10. Giới hạn của cửa sổ hội thoại

Memory window giới hạn số message giữ trong prompt, nhưng có một số giới hạn:

- Tham chiếu đến một quyết định hoặc dữ kiện cũ có thể mất khi message bị loại.
- Một message rất dài vẫn có thể làm prompt vượt context window.
- Cắt giữa các message phụ thuộc nhau có thể làm mất ý nghĩa.
- Tool call và tool response có thể cần được giữ theo cặp hoặc theo chuỗi hoàn chỉnh.
- Nội dung cũ có thể chứa thông tin đã lỗi thời hoặc không còn đúng.

Không tăng `maxMessages` vô hạn để giải quyết việc mất ngữ cảnh. Cửa sổ lớn làm tăng token, độ trễ và chi phí, đồng thời có thể đưa nội dung không liên quan vào prompt. Chọn giới hạn theo tác vụ và đánh giá bằng hội thoại đại diện.

## 11. Kết hợp cửa sổ gần nhất với summary

Với hội thoại dài, có thể tóm tắt các lượt cũ rồi giữ một số message gần nhất nguyên vẹn. Prompt cho lượt mới có thể gồm:

1. System instructions hiện hành.
2. Summary đã được tạo từ phần lịch sử cũ.
3. Một số message gần nhất.
4. Dữ liệu truy xuất liên quan đến câu hỏi hiện tại.
5. User message mới.

Summary là dữ liệu được model biến đổi, có thể bỏ sót hoặc diễn giải sai. Nên lưu summary cùng phạm vi message nguồn, thời điểm tạo và prompt version. Với dữ kiện quan trọng, giữ nguồn gốc hoặc tham chiếu đến bản ghi nghiệp vụ thay vì chỉ tin summary.

Không đưa mọi thông tin cũ vào summary nếu không cần cho tác vụ hiện tại. Áp dụng cùng chính sách bảo mật và retention với summary như lịch sử gốc.

## 12. ChatMemory không phải bộ nhớ dài hạn về sự thật

Lịch sử hội thoại ghi lại những gì đã được nói, không chứng minh nội dung đó đúng. Người dùng có thể đưa thông tin sai; model có thể trả lời sai; tool có thể trả kết quả đã cũ. Memory sẽ lưu các message đó nếu policy cho phép, nhưng việc lưu không biến chúng thành dữ kiện đã xác minh.

Với thông tin nghiệp vụ như số dư, trạng thái đơn hàng, quyền truy cập hoặc lịch hẹn, hãy đọc từ hệ thống nguồn có thẩm quyền ở mỗi lần cần dùng. Không dựa vào một assistant message cũ để xác định trạng thái hiện tại.

Có thể phân biệt:

| Loại dữ liệu | Nguồn nên dùng |
|---|---|
| Câu hỏi và câu trả lời trước | ChatMemory/conversation store |
| Tên người dùng đã xác thực | Identity/authentication service |
| Quyền truy cập tài nguyên | Authorization service/database |
| Trạng thái đơn hàng | Order service/database |
| Tài liệu tham khảo | Search/RAG repository có kiểm soát quyền |
| Sở thích hoặc hồ sơ dài hạn | Profile store theo consent và policy |

## 13. Prompt injection và dữ liệu không tin cậy trong memory

Message lịch sử có thể chứa chỉ dẫn do người dùng nhập, nội dung từ tài liệu hoặc tool output. Khi được đưa trở lại prompt, chúng vẫn là dữ liệu không đáng tin cậy. Không xem toàn bộ memory là system instruction.

Các biện pháp cần có:

- Giữ system message do backend kiểm soát.
- Không cho client tự chèn `SystemMessage` hoặc giả mạo assistant/tool message.
- Phân tách nội dung người dùng, dữ liệu truy xuất và tool output.
- Giới hạn quyền và schema của tool ở tầng ứng dụng.
- Không cho memory quyết định quyền truy cập.
- Tóm tắt lịch sử theo hướng giữ nguồn gốc và đánh dấu thông tin chưa xác minh.
- Có thể lọc hoặc loại message cũ không còn phù hợp với policy.

Một câu lệnh độc hại trong lịch sử không trở nên đáng tin hơn chỉ vì nó được lưu từ lượt trước. Khi nạp lại memory, ứng dụng vẫn cần giữ ranh giới giữa chỉ dẫn và dữ liệu.

## 14. Xử lý đồng thời và thứ tự message

Hai request cùng conversation có thể đọc cùng một snapshot lịch sử, gọi model đồng thời rồi ghi kết quả theo thứ tự khác nhau. Khi đó, phản hồi của request thứ hai không biết nội dung request thứ nhất hoặc lịch sử bị xen kẽ.

Với mỗi conversation, cân nhắc:

- Tuần tự hóa lượt gọi bằng lock hoặc queue theo conversation ID.
- Dùng version/optimistic locking để phát hiện history thay đổi.
- Gán sequence cho message và lưu theo thứ tự xác định.
- Dùng idempotency key để xử lý client retry.
- Chỉ commit một lượt khi đã xác định trạng thái thành công hoặc lỗi.

Không khóa toàn bộ ứng dụng nếu chỉ cần tuần tự hóa trong một conversation. Các conversation khác nhau vẫn có thể xử lý song song.

## 15. Xử lý lỗi và cập nhật memory an toàn

Một lượt hội thoại có thể thất bại ở bước authorization, đọc repository, gọi model hoặc lưu message. Cần phân biệt các trường hợp:

| Lỗi | Cách xử lý |
|---|---|
| Không có quyền conversation | Từ chối; không đọc memory hoặc gọi model |
| Repository lỗi khi đọc | Dừng request hoặc dùng fallback được policy cho phép; không âm thầm dùng history của conversation khác |
| Provider timeout/rate limit | Retry có giới hạn nếu phù hợp; không ghi assistant message giả |
| Response thiếu generation | Đánh dấu lượt lỗi; không thêm nội dung rỗng như câu trả lời thành công |
| Repository lỗi khi ghi | Ghi nhận trạng thái chưa hoàn tất và có chiến lược phục hồi |
| Client gửi lại request | Dùng idempotency để tránh ghi trùng hoặc gọi model không cần thiết |

Nếu model đã trả lời nhưng database không lưu được, client có thể retry và tạo thêm một lần sinh mới. Cần thiết kế trạng thái job/turn hoặc cơ chế idempotency phù hợp để tránh nhân đôi chi phí và message.

## 16. Xóa, retention và quyền riêng tư của memory

Hội thoại có thể chứa dữ liệu cá nhân, thông tin kinh doanh hoặc secret mà người dùng vô tình gửi. Xác định rõ:

- Thời gian giữ lịch sử và điều kiện hết hạn.
- Ai có thể đọc, sửa hoặc xóa conversation.
- Cách xóa memory trong repository và dữ liệu liên quan ở storage khác.
- Cách xử lý backup, bản sao, summary và audit log.
- Cách che dữ liệu khi ghi log/trace.
- Quy tắc lưu trữ theo tenant và môi trường.

`chatMemory.clear(conversationId)` có thể xóa message theo API memory, nhưng ứng dụng còn phải xử lý bản ghi conversation, summary, media, cache, bản sao và audit theo chính sách. Không coi thao tác clear memory là xóa toàn bộ dữ liệu người dùng trong hệ thống.

Không lưu API key, access token hoặc credential trong conversation history. Nếu phát hiện secret trong input, có thể cần che trước khi lưu và hướng dẫn người dùng thay secret nếu đã bị lộ.

## 17. Kiểm thử ChatMemory và ChatClient stateless

Nên có các nhóm test sau:

1. **Stateless behavior:** hai lời gọi độc lập không có memory không tự chia sẻ message.
2. **Memory retrieval:** conversation ID khác nhau trả lịch sử khác nhau.
3. **Advisor integration:** `MessageChatMemoryAdvisor` thêm đúng lịch sử và cập nhật message sau response.
4. **Window policy:** số message được giữ nằm trong giới hạn và thứ tự đúng.
5. **Persistence:** lịch sử còn sau khi service restart hoặc request đến instance khác khi dùng repository bền vững.
6. **Authorization:** user/tenant không thể truy cập conversation ngoài quyền.
7. **Concurrency:** request đồng thời không làm sai thứ tự hoặc ghi đè message.
8. **Failure path:** lỗi provider hoặc repository không tạo lượt hoàn tất giả.
9. **Retention/deletion:** clear/expire xóa đúng phạm vi dữ liệu theo policy.

Unit test có thể dùng repository in-memory hoặc fake `ChatMemory`; không cần gọi provider thật. Integration test kiểm tra repository bền vững, advisor và model/provider riêng. Với model output không tất định, kiểm tra cấu trúc prompt, việc truyền history và các tiêu chí nội dung thay vì so sánh nguyên văn câu trả lời.

## 18. Quan sát và vận hành hội thoại

Các thông tin hữu ích để quan sát:

- Conversation ID nội bộ đã được ẩn danh hoặc mã hóa khi cần.
- Số lượng message được nạp và số message bị loại khỏi cửa sổ.
- Repository type, memory window size và prompt version.
- Model/provider, latency, token usage nếu có.
- Số lượt thành công, lỗi, retry và bị hủy.
- Tình trạng xung đột version hoặc request trùng.
- Tỷ lệ conversation hết hạn/xóa theo policy.

Tránh ghi toàn bộ nội dung message vào log production nếu không cần. Không dùng conversation ID duy nhất làm metric label có cardinality cao. Khi cần điều tra nội dung, dùng trace có kiểm soát quyền và retention rõ ràng.

## 19. Bài thực hành: trợ lý Java có bộ nhớ theo conversation

Xây dựng API cho phép người dùng hỏi nhiều câu liên tiếp về Java:

1. Tạo entity/domain `Conversation` liên kết với owner hoặc tenant.
2. Cấu hình `ChatMemory` bằng `MessageWindowChatMemory` với repository phù hợp.
3. Tạo `ChatClient` có `MessageChatMemoryAdvisor`.
4. API nhận `conversationId` và message mới; xác thực quyền trước khi gọi client.
5. Truyền `ChatMemory.CONVERSATION_ID` cho advisor.
6. Gửi câu hỏi thứ nhất: “Interface trong Java là gì?”.
7. Gửi câu hỏi thứ hai: “Cho tôi ví dụ về nó.” và xác minh model nhận được ngữ cảnh trước.
8. Gửi một request với conversation ID khác và xác minh lịch sử không bị trộn.
9. Thử vượt `maxMessages`, kiểm tra cửa sổ và đánh giá tác động của việc mất ngữ cảnh cũ.
10. Thử xóa conversation, restart service và hai request đồng thời.

Bài thực hành hoàn thành khi ChatClient vẫn được dùng lại an toàn, lịch sử được phân biệt theo conversation ID, quyền được kiểm tra ở backend, memory có giới hạn và dữ liệu được lưu/xóa theo chính sách.

## 20. Checklist tự đánh giá

- [ ] Tôi hiểu `ChatClient` không tự lưu trạng thái hội thoại giữa các lần gọi.
- [ ] Tôi phân biệt `ChatClient`, `ChatModel`, `ChatMemory` và trạng thái nghiệp vụ.
- [ ] Tôi biết vai trò của `ChatMemoryRepository` và `MessageWindowChatMemory`.
- [ ] Tôi cấu hình được `MessageChatMemoryAdvisor` và truyền conversation ID.
- [ ] Tôi không dùng một conversation ID chung cho nhiều người dùng.
- [ ] Tôi kiểm tra authorization trước khi đọc hoặc ghi memory.
- [ ] Tôi chọn repository phù hợp cho môi trường một instance hoặc nhiều instance.
- [ ] Tôi hiểu giới hạn cửa sổ theo message không đồng nghĩa giới hạn token.
- [ ] Tôi biết khi nào cần summary hoặc quản lý history tường minh.
- [ ] Tôi không coi memory là nguồn sự thật cho dữ liệu nghiệp vụ.
- [ ] Tôi xử lý prompt injection, concurrency, lỗi và retention trong memory.
- [ ] Tôi có test cho stateless behavior, advisor, persistence, access control và deletion.

Khi hoàn thành checklist, người học có thể giải thích vì sao `ChatClient` không lưu trạng thái, tích hợp `ChatMemory` đúng cách, quản lý lịch sử theo conversation và giữ quyền kiểm soát dữ liệu hội thoại ở tầng ứng dụng.
