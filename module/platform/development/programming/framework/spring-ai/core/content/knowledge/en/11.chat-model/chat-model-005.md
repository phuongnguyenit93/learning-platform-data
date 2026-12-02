# Thực hiện hội thoại nhiều lượt bằng thông điệp tường minh

Một lần gọi `ChatModel` thường nhận một `Prompt` và trả về một `ChatResponse`. Để tạo hội thoại nhiều lượt, ứng dụng cần gửi lại phần lịch sử có liên quan trong những lần gọi tiếp theo. Cách làm tường minh là tự quản lý danh sách `Message`, thêm user message mới, gọi model, rồi lưu assistant message nhận được để dùng cho lượt sau.

Điểm cốt lõi là mỗi request phải chứa đúng ngữ cảnh mà model cần. `ChatModel` không tự biết các lượt trước chỉ vì ứng dụng gọi cùng một bean nhiều lần. Lịch sử phải được giữ và đưa vào `Prompt` theo cách mà ứng dụng kiểm soát. Bài này trình bày cấu trúc message, quy trình nhiều lượt, lưu trữ hội thoại, giới hạn context, xử lý đồng thời, kiểm thử và bảo vệ dữ liệu.

## 1. ChatModel và trạng thái hội thoại

`ChatModel` là abstraction để gửi prompt đến mô hình và nhận phản hồi. Mỗi lần gọi có thể được xem như một request độc lập: model xử lý các message được cung cấp trong `Prompt` của request đó. Nếu lượt mới cần biết nội dung trước đây, ứng dụng phải gửi lại những message cần thiết hoặc dùng một cơ chế memory được cấu hình riêng.

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant App as Spring Boot Service
    participant Model as ChatModel
    User->>App: Lượt 1: Câu hỏi A
    App->>Model: Prompt(system, user A)
    Model-->>App: Assistant A
    App->>App: Lưu user A và assistant A
    User->>App: Lượt 2: Câu hỏi B
    App->>App: Nạp lịch sử liên quan
    App->>Model: Prompt(system, user A, assistant A, user B)
    Model-->>App: Assistant B
    App->>App: Lưu user B và assistant B
    App-->>User: Trả lời lượt 2
```

Một lần gọi riêng lẻ không tự mang theo trạng thái hội thoại của lần gọi trước. Nếu ứng dụng chỉ gửi câu hỏi B mà không gửi lịch sử, model có thể không hiểu các đại từ hoặc tham chiếu như “điều đó”, “ví dụ vừa rồi” hay “tiếp tục phần trước”.

## 2. Các message trong một lượt hội thoại

Spring AI dùng các kiểu message để biểu diễn vai trò và nội dung:

| Message | Vai trò trong hội thoại nhiều lượt |
|---|---|
| `SystemMessage` | Chỉ dẫn ổn định do ứng dụng kiểm soát; thường được thêm vào đầu mỗi prompt |
| `UserMessage` | Câu hỏi hoặc dữ liệu người dùng gửi ở một lượt |
| `AssistantMessage` | Phản hồi do model tạo ra ở lượt trước |
| Tool response message | Kết quả công cụ do ứng dụng thực thi và đưa lại vào lịch sử khi có tool calling |

Một chuỗi hội thoại văn bản đơn giản thường có thứ tự:

```text
SystemMessage: Quy tắc và vai trò của trợ lý
UserMessage: Câu hỏi thứ nhất
AssistantMessage: Câu trả lời thứ nhất
UserMessage: Câu hỏi thứ hai
AssistantMessage: Câu trả lời thứ hai
...
```

Ứng dụng cần giữ đúng thứ tự. Không thay một câu trả lời assistant bằng user message, không để client tự gửi message system tùy ý và không thêm tool response nếu ứng dụng chưa thực thi công cụ tương ứng.

## 3. Gọi ChatModel nhiều lượt bằng danh sách Message

Ví dụ tối giản dưới đây minh họa hai lượt. Ở lượt đầu, prompt có system message và user message. Sau khi nhận phản hồi, ứng dụng giữ cả hai message cùng assistant response. Ở lượt sau, ứng dụng gửi lại lịch sử đó cùng user message mới.

```java
List<Message> history = new ArrayList<>();

SystemMessage system = new SystemMessage(
        "Bạn là trợ lý Java. Trả lời bằng tiếng Việt và giữ ngữ cảnh các câu hỏi trước."
);

// Lượt 1
UserMessage firstUser = new UserMessage("Interface trong Java là gì?");
Prompt firstPrompt = new Prompt(List.of(system, firstUser));
ChatResponse firstResponse = chatModel.call(firstPrompt);
AssistantMessage firstAssistant = firstResponse.getResult().getOutput();

history.add(firstUser);
history.add(firstAssistant);

// Lượt 2
UserMessage secondUser = new UserMessage("Cho tôi một ví dụ thực tế về nó.");
List<Message> secondMessages = new ArrayList<>();
secondMessages.add(system);
secondMessages.addAll(history);
secondMessages.add(secondUser);

ChatResponse secondResponse = chatModel.call(new Prompt(secondMessages));
AssistantMessage secondAssistant = secondResponse.getResult().getOutput();

history.add(secondUser);
history.add(secondAssistant);
```

Các import được lược bỏ. Đoạn code minh họa cách tổ chức lịch sử trong bộ nhớ của một luồng xử lý. Trong ứng dụng thật, lịch sử thường được lưu theo conversation ID trong repository hoặc kho dữ liệu phù hợp. Cũng cần kiểm tra trường hợp response không có generation như mong đợi và xử lý exception trước khi ghi lượt hội thoại hoàn chỉnh.

Điều quan trọng là `history` chỉ chứa các message đã được xác nhận thuộc cuộc hội thoại. System instruction được tạo từ cấu hình phía server; không lấy từ danh sách message do client gửi lên.

## 4. Tổ chức một service cho hội thoại nhiều lượt

Không nên để controller tự ghép message và gọi model. Hãy đặt logic hội thoại trong service để có thể kiểm soát quyền truy cập, thứ tự, giới hạn lịch sử và lưu trữ.

Ví dụ về cấu trúc xử lý:

```java
@Service
class ConversationService {
    private final ChatModel chatModel;
    private final ConversationRepository repository;

    ConversationService(ChatModel chatModel, ConversationRepository repository) {
        this.chatModel = chatModel;
        this.repository = repository;
    }

    String sendMessage(String conversationId, String userId, String text) {
        Conversation conversation = repository.findOwned(conversationId, userId)
                .orElseThrow(() -> new AccessDeniedException("Không có quyền truy cập hội thoại"));

        validateUserText(text);

        List<Message> messages = new ArrayList<>();
        messages.add(buildSystemMessage());
        messages.addAll(conversation.getHistory());
        messages.add(new UserMessage(text));

        ChatResponse response = chatModel.call(new Prompt(messages));
        AssistantMessage answer = response.getResult().getOutput();

        repository.appendTurn(conversationId, text, answer);
        return answer.getText();
    }

    private void validateUserText(String text) {
        if (text == null || text.isBlank() || text.length() > 8_000) {
            throw new IllegalArgumentException("Nội dung tin nhắn không hợp lệ");
        }
    }

    private SystemMessage buildSystemMessage() {
        return new SystemMessage("Bạn là trợ lý hỗ trợ Spring Boot. Trả lời rõ ràng bằng tiếng Việt.");
    }
}
```

`Conversation`, `ConversationRepository`, `findOwned()` và `appendTurn()` là các thành phần minh họa do ứng dụng định nghĩa. Ví dụ cho thấy các trách nhiệm chính: xác thực quyền sở hữu hội thoại, kiểm tra user input, nạp lịch sử, dựng prompt, gọi model và lưu lượt mới. Cần bổ sung xử lý lỗi, transaction và giới hạn context theo yêu cầu hệ thống.

### 4.1. Chỉ lưu lượt hoàn chỉnh khi có phản hồi

Một lựa chọn đơn giản là chỉ thêm cặp user/assistant vào lịch sử chính thức sau khi model trả về thành công. Nếu lời gọi thất bại, không để lịch sử chứa một lượt dở dang mà các request sau có thể hiểu nhầm là hội thoại đã hoàn tất.

Nếu sản phẩm cần hiển thị trạng thái đang xử lý hoặc giữ lại câu hỏi khi model lỗi, hãy lưu trạng thái lượt riêng như `PENDING`, `COMPLETED` hoặc `FAILED`. Không coi một lượt `FAILED` là assistant response. Dùng transaction hoặc cơ chế ghi nhận idempotent để tránh lưu trùng khi client gửi lại request.

### 4.2. Không tin message history từ client

Client thường chỉ cần gửi `conversationId` và nội dung message mới. Server tự nạp lịch sử đã lưu. Nếu client được phép gửi cả danh sách message, họ có thể giả mạo system/assistant message, sửa lịch sử hoặc chèn tool response giả. Chỉ chấp nhận các trường dữ liệu mà API công khai cho phép và tự tạo role ở backend.

## 5. Lưu trữ lịch sử và định danh hội thoại

Hội thoại nhiều lượt thường tồn tại lâu hơn vòng đời một HTTP request hoặc một instance ứng dụng. Không nên chỉ giữ lịch sử trong biến cục bộ hoặc static collection nếu cần hỗ trợ nhiều người dùng, nhiều instance hoặc khởi động lại dịch vụ.

Một bản ghi message có thể chứa:

| Trường | Mục đích |
|---|---|
| `conversationId` | Nhóm các lượt thuộc cùng hội thoại |
| `messageId` | Định danh duy nhất của message |
| `sequence` hoặc `createdAt` | Giữ thứ tự message |
| `role` | Phân biệt system, user, assistant và tool |
| `content` | Nội dung text hoặc tham chiếu media đã được quản lý |
| `status` | Trạng thái ghi nhận nếu hỗ trợ lượt đang xử lý/thất bại |
| `modelId`/`promptVersion` | Truy vết cấu hình đã tạo phản hồi, nếu cần |

Thiết kế lưu trữ phải hỗ trợ truy vấn theo conversation ID và thứ tự ổn định. Khi tải lịch sử, chỉ lấy message thuộc đúng người dùng/tenant và đúng hội thoại. Kiểm tra quyền truy cập trước khi đưa bất kỳ nội dung cũ nào vào prompt.

Không nhất thiết lưu mọi metadata từ provider. Chọn trường thực sự phục vụ nghiệp vụ, truy vết hoặc đánh giá. Tránh lưu API key, access token và dữ liệu nhạy cảm không cần thiết cùng message.

## 6. Quản lý thứ tự và các request đồng thời

Hai request có thể đến gần như cùng lúc cho một conversation. Nếu cả hai cùng đọc một lịch sử cũ, rồi gọi model và ghi kết quả độc lập, thứ tự hội thoại có thể sai:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Conversation Store
    participant AI as ChatModel
    A->>DB: Đọc history phiên bản 5
    B->>DB: Đọc history phiên bản 5
    A->>AI: History 5 + câu hỏi A
    B->>AI: History 5 + câu hỏi B
    AI-->>A: Trả lời A
    AI-->>B: Trả lời B
    A->>DB: Ghi lượt A
    B->>DB: Ghi lượt B
```

Trong trường hợp này, câu trả lời B không biết câu hỏi và câu trả lời A dù A được ghi trước B. Tùy nghiệp vụ, có thể:

- Tuần tự hóa các lượt theo conversation ID bằng lock hoặc hàng đợi.
- Dùng optimistic locking/version để phát hiện lịch sử đã thay đổi và yêu cầu client thử lại.
- Gán sequence cho từng lượt và từ chối ghi kết quả vào vị trí sai thứ tự.
- Quy định một conversation chỉ có một lượt đang xử lý tại một thời điểm.

Không dùng một lock toàn cục cho mọi hội thoại nếu không cần thiết. Đồng bộ theo conversation ID giúp các người dùng khác nhau vẫn có thể xử lý song song.

## 7. Giới hạn context và chọn phần lịch sử cần gửi

Nếu gửi toàn bộ lịch sử mãi mãi, prompt sẽ lớn dần, tăng chi phí và có thể vượt context window. Ứng dụng cần chính sách chọn lọc lịch sử.

Các chiến lược phổ biến:

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Giới hạn số lượt gần nhất | Chỉ gửi N cặp user/assistant mới nhất | Chat hỗ trợ thông thường, ngữ cảnh cũ ít quan trọng |
| Giới hạn theo token/ngân sách | Chọn message cho đến khi gần ngân sách đầu vào | Khi model có context limit rõ và request có độ dài biến động |
| Tóm tắt lịch sử | Tạo summary từ các lượt cũ, giữ các lượt mới nguyên vẹn | Hội thoại dài cần duy trì thông tin nền |
| Chọn lọc theo chủ đề | Lấy các message liên quan đến câu hỏi hiện tại | Hội thoại có nhiều chủ đề độc lập |

Một cách kết hợp thường dùng là giữ system message, summary đã được kiểm tra, một số lượt gần nhất và context truy xuất có liên quan. Không cắt lịch sử tùy tiện ở giữa một cặp tool call/tool response hoặc giữa các message phụ thuộc nhau.

### 7.1. Ước lượng token

Đếm ký tự không tương đương đếm token. Cách token hóa thay đổi theo model và ngôn ngữ. Nếu provider hoặc tokenizer tương ứng có công cụ ước lượng, hãy dùng nó. Nếu không, đặt giới hạn ký tự bảo thủ và kiểm tra lỗi vượt context khi integration test.

Ngân sách đầu vào cần chừa chỗ cho system instructions, user input, lịch sử, tài liệu truy xuất, media và output reserve. Giới hạn output cũng cần được tính đến khi chọn phần history.

### 7.2. Tóm tắt lịch sử

Summary giúp giảm độ dài, nhưng bản tóm tắt do model tạo ra có thể bỏ sót hoặc diễn giải sai. Hãy coi summary là dữ liệu đã biến đổi cần kiểm tra. Có thể lưu summary cùng thời điểm/phạm vi message nguồn và prompt version đã dùng. Giữ khả năng nạp lại message gốc khi cần điều tra hoặc khi summary không đủ.

Không đưa dữ liệu nhạy cảm vào summary nếu các lượt tiếp theo không cần. Áp dụng cùng chính sách retention và quyền truy cập như lịch sử gốc.

## 8. Phân biệt lịch sử tường minh và ChatMemory

Quản lý `List<Message>` trực tiếp là cách tường minh: ứng dụng quyết định message nào được lưu, message nào được đưa vào prompt và cách cắt gọn. Cách này phù hợp khi cần kiểm soát chính xác thứ tự, chính sách lưu trữ hoặc luồng nghiệp vụ.

Spring AI cũng có các abstraction về chat memory và cơ chế advisor có thể tự thêm lịch sử vào lời gọi `ChatClient`. Đây là lựa chọn khác giúp giảm code quản lý history thủ công. Khi dùng cơ chế memory, vẫn cần cấu hình conversation ID, giới hạn context, kho lưu trữ, quyền truy cập và chính sách dữ liệu. Memory advisor không làm biến mất các yêu cầu về bảo mật hoặc kiểm soát độ dài.

Không nên trộn hai cơ chế một cách vô tình, ví dụ vừa tự thêm toàn bộ history vào `Prompt`, vừa bật advisor tự chèn cùng history. Điều đó có thể làm message bị lặp và tăng token. Chọn một nguồn sự thật cho lịch sử của mỗi luồng.

## 9. Xử lý lỗi trong một lượt hội thoại

Một lượt hội thoại có thể thất bại ở nhiều điểm:

- Không tìm thấy conversation hoặc người dùng không có quyền truy cập.
- User message rỗng hoặc vượt giới hạn.
- Lịch sử không hợp lệ, sai thứ tự hoặc vượt context.
- Provider trả lỗi xác thực, rate limit, timeout hoặc lỗi tạm thời.
- Response thiếu generation hoặc nội dung không hợp lệ.
- Lưu kết quả thất bại sau khi model đã trả lời.

Phân biệt lỗi trước khi retry. Lỗi quyền truy cập và input không hợp lệ không nên retry. Lỗi tạm thời có thể retry có giới hạn với backoff, nhưng cần kiểm soát idempotency để tránh gọi model và ghi message trùng. Nếu model đã tạo phản hồi nhưng ghi database thất bại, cần có chiến lược phục hồi hoặc trạng thái pending thay vì giả định request có thể chạy lại an toàn.

Khi trả lỗi cho client, không làm lộ credential, payload nội bộ hoặc thông tin hội thoại của người khác. Có thể trả mã lỗi ổn định và thông báo phù hợp để client biết có nên thử lại hay cần sửa input.

## 10. Bảo mật và quyền riêng tư của lịch sử

Lịch sử hội thoại có thể chứa thông tin cá nhân, dữ liệu kinh doanh và nội dung nhạy cảm. Cần áp dụng các nguyên tắc:

- Xác thực người dùng và kiểm tra quyền sở hữu conversation ID ở mỗi request.
- Tách dữ liệu theo tenant hoặc phạm vi truy cập.
- Chỉ đưa vào prompt những message cần thiết cho lượt hiện tại.
- Không cho client sửa role hoặc chèn system instruction tùy ý.
- Không lưu secret trong message, metadata hoặc log.
- Áp dụng mã hóa, retention và xóa dữ liệu theo yêu cầu của hệ thống.
- Xem nội dung cũ, tài liệu và tool response là dữ liệu không đáng tin; có thể chứa prompt injection.
- Validate response trước khi lưu hoặc dùng để thay đổi dữ liệu nghiệp vụ.

System message giúp định hướng model nhưng không thay thế authorization ở backend. Model không được tự quyết định người dùng có quyền xem lịch sử, file hoặc tài nguyên nội bộ.

## 11. Kiểm thử hội thoại nhiều lượt

Kiểm thử nên bao gồm cả cách dựng lịch sử và hành vi của model:

1. **Unit test history assembly:** xác minh system message ở đúng vị trí, message có đúng role và thứ tự, lượt mới được đặt cuối prompt.
2. **Unit test access control:** người dùng không thể nạp conversation của người khác hoặc tenant khác.
3. **Unit test context policy:** xác minh số lượt, giới hạn độ dài, summary và thứ tự cắt gọn.
4. **Test persistence:** kiểm tra append turn, sequence, trạng thái lỗi và idempotency.
5. **Concurrency test:** hai request cùng conversation không làm sai thứ tự hoặc ghi đè lịch sử.
6. **Integration test:** gọi provider thật để xác nhận model hiểu tham chiếu giữa các lượt, ví dụ câu hỏi “cho ví dụ về nó”.
7. **Evaluation test:** đánh giá khả năng duy trì dữ kiện, không nhầm chủ đề và không đưa thông tin từ conversation khác.

Unit test có thể dùng fake/mock `ChatModel` để kiểm tra prompt được gửi. Không cần API key hoặc mạng cho các test này. Integration test với provider thật nên chạy riêng, có quota và dùng dữ liệu giả lập.

Đầu ra model không tất định. Không yêu cầu câu trả lời phải giống hệt một chuỗi cố định; hãy đánh giá liệu model có dùng đúng ngữ cảnh trước đó, trả lời đúng chủ đề và không bịa thông tin ngoài history hay không.

## 12. Quan sát và truy vết hội thoại

Khi điều tra một câu trả lời sai, cần biết model đã nhận những message nào và lịch sử được chọn ra sao. Có thể ghi nhận metadata đã làm sạch:

- Conversation ID nội bộ hoặc ID đã mã hóa/ẩn danh.
- Số lượng message theo role và sequence range.
- Prompt version, provider và model ID.
- Kích thước hoặc số token ước lượng của history.
- Số message bị loại bỏ hoặc summary được dùng.
- Thời gian gọi model, trạng thái và request/correlation ID.
- Usage metadata nếu provider cung cấp.

Tránh log toàn bộ text của lịch sử trong production nếu không cần thiết. Không dùng conversation ID nhạy cảm làm metric label có cardinality cao. Khi cần lưu trace nội dung, áp dụng kiểm soát truy cập, che dữ liệu và retention phù hợp.

## 13. Bài thực hành: xây dựng trợ lý Java nhiều lượt

Xây dựng service cho phép người dùng hỏi nhiều câu liên tiếp về Java:

1. Tạo endpoint nhận `conversationId` và `message`.
2. Kiểm tra quyền sở hữu hội thoại và xác thực nội dung message.
3. Nạp history theo thứ tự sequence từ repository.
4. Tạo system message cố định do server quản lý.
5. Ghép system message, history và user message mới thành `Prompt`.
6. Gọi `ChatModel`, lấy `AssistantMessage` từ `ChatResponse`.
7. Lưu user/assistant turn với sequence và trạng thái phù hợp.
8. Giới hạn history theo ngân sách context; thử chính sách giữ N lượt gần nhất.
9. Kiểm thử câu hỏi tiếp nối như “cho ví dụ về khái niệm đó” và kiểm tra model có dùng đúng lượt trước.
10. Mô phỏng timeout, lỗi lưu trữ, request trùng và hai request đồng thời trên cùng conversation.

Bài thực hành hoàn thành khi hội thoại giữ đúng thứ tự, lượt sau nhận được ngữ cảnh cần thiết, người dùng không thể truy cập lịch sử ngoài quyền và hệ thống xử lý được lỗi hoặc request đồng thời mà không làm hỏng conversation.

## 14. Checklist tự đánh giá

- [ ] Tôi hiểu mỗi lần gọi `ChatModel` cần nhận prompt chứa history liên quan.
- [ ] Tôi phân biệt system, user, assistant và tool response message.
- [ ] Tôi ghép message theo đúng thứ tự và chỉ lưu message có nguồn gốc xác thực.
- [ ] Tôi biết tạo prompt nhiều lượt bằng `List<Message>`.
- [ ] Tôi quản lý conversation ID và lưu lịch sử ngoài vòng đời HTTP request.
- [ ] Tôi kiểm tra quyền truy cập trước khi nạp history.
- [ ] Tôi có chính sách giới hạn context, cắt gọn hoặc tóm tắt lịch sử.
- [ ] Tôi xử lý request đồng thời và tránh ghi lượt sai thứ tự.
- [ ] Tôi phân biệt quản lý history tường minh với ChatMemory/Advisor.
- [ ] Tôi kiểm thử persistence, access control, context policy và integration.
- [ ] Tôi quan sát được model, prompt version và trạng thái mà không làm lộ nội dung nhạy cảm.

Khi hoàn thành checklist, người học có thể triển khai hội thoại nhiều lượt bằng message tường minh, duy trì ngữ cảnh theo conversation, giới hạn lịch sử hợp lý và kiểm soát quyền truy cập cùng tính nhất quán của dữ liệu.
