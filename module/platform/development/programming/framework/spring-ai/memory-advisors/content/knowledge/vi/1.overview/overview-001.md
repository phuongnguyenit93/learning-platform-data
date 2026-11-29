# Bộ nhớ hội thoại là gì và vì sao mô hình không tự nhớ các lượt trước

## Mục tiêu bài học

Trong ứng dụng hỏi đáp hoặc trợ lý AI, người dùng thường mong đợi một cuộc trò chuyện liên tục: họ cung cấp thông tin ở lượt đầu, rồi hỏi tiếp mà không phải nhắc lại. Tuy nhiên, **mô hình ngôn ngữ không tự tạo ra một bộ nhớ hội thoại bền vững sau mỗi lần gọi API**. Ứng dụng cần quản lý những thông điệp nào được lưu, những thông điệp nào được đưa trở lại vào lần gọi kế tiếp và khi nào chúng phải bị xóa.

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **ngữ cảnh (context)**, **bộ nhớ hội thoại (conversation memory)** và **kiến thức trong trọng số mô hình**.
- Hiểu vì sao hai lần gọi cùng một mô hình có thể không liên hệ với nhau dù diễn ra liên tiếp.
- Nhận diện vai trò của **ChatClient**, **Advisor**, **ChatMemory**, **ChatMemoryRepository** và **conversation ID** trong Spring AI.
- Phân biệt bộ nhớ dạng cửa sổ thông điệp với bộ nhớ ngữ nghĩa dựa trên Vector Store.
- Nhận biết các giới hạn về độ dài ngữ cảnh, chi phí, quyền riêng tư và độ chính xác của thông tin được nhớ.

## 1. Vấn đề: trò chuyện liên tục nhưng các lần gọi mô hình có thể độc lập

Giả sử người dùng nói với trợ lý lập kế hoạch học Java:

> **Lượt 1 — Người dùng:** Tôi tên là Minh, đang học Spring Boot và có 45 phút mỗi tối.  
> **Lượt 1 — Trợ lý:** Chào Minh! Tôi sẽ ưu tiên kế hoạch phù hợp với 45 phút mỗi tối.  
> **Lượt 2 — Người dùng:** Hãy lên lịch học cho tôi vào tuần tới dựa trên thời gian đã nói.

Để xử lý chính xác lượt 2, mô hình cần nhìn thấy dữ kiện "45 phút mỗi tối", và có thể cả chủ đề "Spring Boot". Nếu lời gọi thứ hai chỉ gửi câu hỏi của lượt 2, mô hình **không có căn cứ từ cuộc trò chuyện để biết hai dữ kiện đó**. Nó có thể yêu cầu nhắc lại hoặc đưa ra lịch chung chung; nếu tự suy ra một con số thì đó không phải là bằng chứng mô hình đã nhớ.

Ví dụ với hai lệnh gọi ChatClient độc lập:

~~~java
// Minh họa tình huống CHƯA cấu hình bộ nhớ cho ChatClient.
chatClient.prompt()
    .user("Tôi tên là Minh và có 45 phút học mỗi tối.")
    .call()
    .content();

String answer = chatClient.prompt()
    .user("Tôi có bao nhiêu phút học mỗi tối?")
    .call()
    .content();
~~~

Hai lời gọi trong cùng một tiến trình Java **không tự động** đồng nghĩa với cùng một cuộc hội thoại. Nếu ứng dụng không gửi lại lịch sử hoặc không sử dụng cơ chế quản lý trạng thái của nhà cung cấp, mô hình chỉ nhận phần nội dung của yêu cầu hiện tại.

Điểm mấu chốt: **bộ nhớ hội thoại là khả năng do hệ thống ứng dụng tổ chức quanh mô hình**, không phải một vùng lưu trữ dài hạn tự xuất hiện bên trong mô hình sau mỗi lần suy luận.

## 2. Vì sao mô hình không tự nhớ?

### 2.1. Mô hình trả lời dựa trên dữ liệu đầu vào của lần suy luận hiện tại

Ở mức khái niệm, lời gọi mô hình có dạng:

~~~text
Câu trả lời = Model(thông điệp hệ thống + lịch sử được cung cấp + câu hỏi hiện tại)
~~~

Tham số mô hình (trọng số) được học trong quá trình huấn luyện. Việc người dùng nói "Tôi tên là Minh" trong một lượt trò chuyện thông thường **không cập nhật các trọng số đó**. Nội dung này chỉ có tác dụng khi nó nằm trong ngữ cảnh của lần suy luận cần sử dụng.

Một số API cung cấp conversation/session do máy chủ quản lý, response ID để nối tiếp, hoặc cơ chế lưu trạng thái riêng. Khi đó nhà cung cấp có thể giúp đưa lịch sử vào lần gọi sau. **Đó vẫn là một cơ chế quản lý ngữ cảnh bên ngoài trọng số mô hình**; khả năng này phụ thuộc vào API và cấu hình đang dùng.

### 2.2. Context không đồng nghĩa với memory

- **Context** là tập thông điệp, tài liệu và hướng dẫn mà mô hình có thể sử dụng trong **một** lần tạo câu trả lời.
- **Conversation memory** là cơ chế lưu, chọn và khôi phục thông tin từ các lượt trước để xây dựng context cho lượt sau.
- **Model knowledge** là những mẫu và thông tin đã được học trong quá trình huấn luyện; không thể dùng thay cho hồ sơ phiên trò chuyện riêng của người dùng.

Ví dụ, "Java có kiểu dữ liệu int" thuộc kiến thức phổ biến mà mô hình có thể đã học. Còn "người dùng này chỉ có 45 phút học tối thứ Ba" là dữ kiện phát sinh trong phiên, cần được ứng dụng quản lý.

### 2.3. Cửa sổ ngữ cảnh có giới hạn

Ngay cả khi ứng dụng gửi toàn bộ lịch sử ở mỗi lượt, mô hình vẫn có **giới hạn số token đầu vào/đầu ra** theo loại mô hình và cấu hình. Lịch sử dài làm tăng độ dài prompt, chi phí và độ trễ; dữ kiện quan trọng cũng có thể bị chìm giữa nhiều thông tin khác.

Vì vậy, một hệ thống có bộ nhớ cần quyết định **giữ gì, bỏ gì, tóm tắt gì và truy xuất gì khi cần**. Lưu mọi thông điệp vào cơ sở dữ liệu không có nghĩa tất cả đều phù hợp để đưa vào mọi prompt.

## 3. Bộ nhớ hội thoại vận hành như thế nào?

Ở lần gọi đầu, ứng dụng gắn thông điệp với một **conversation ID** và lưu lại. Ở lần gọi tiếp theo, ứng dụng lấy lịch sử phù hợp với cùng ID, đưa lịch sử đó vào yêu cầu mô hình, nhận phản hồi rồi tiếp tục lưu.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant L as Chat Model
    U->>C: Tin nhắn + conversation ID
    C->>A: Yêu cầu hiện tại
    A->>M: Lấy lịch sử theo ID
    M-->>A: Thông điệp đã lưu
    A->>L: Lịch sử phù hợp + câu hỏi mới
    L-->>A: Câu trả lời
    A->>M: Lưu thông điệp của lượt mới
    A-->>C: Câu trả lời
    C-->>U: Hiển thị kết quả
~~~

Trong Spring AI, các thành phần phối hợp với nhau theo vai trò sau:

| Thành phần | Trách nhiệm chính | Câu hỏi nó giải quyết |
|---|---|---|
| **ChatClient** | Gửi yêu cầu và nhận phản hồi từ mô hình qua một API thuận tiện | Làm sao ứng dụng gọi mô hình? |
| **Advisor** (ví dụ **MessageChatMemoryAdvisor**) | Can thiệp vào luồng gọi để bổ sung lịch sử và cập nhật bộ nhớ | Làm sao đưa ký ức vào đúng lượt gọi? |
| **ChatMemory** | Cung cấp cách thêm, lấy, xóa và chọn thông điệp hội thoại | Những thông điệp nào cần được sử dụng? |
| **ChatMemoryRepository** | Là tầng lưu trữ mà một triển khai ChatMemory có thể sử dụng | Lịch sử được lưu ở đâu? |
| **Conversation ID** | Định danh chuỗi trao đổi cần duy trì ngữ cảnh | Lịch sử thuộc cuộc trò chuyện nào? |
| **Chat Model** | Tạo phản hồi từ tập thông điệp được gửi đến nó | Mô hình trả lời dựa trên đầu vào nào? |

**ChatMemory** và **ChatMemoryRepository** có liên quan nhưng không đồng nghĩa: thành phần đầu quản lý hành vi bộ nhớ; thành phần sau chịu trách nhiệm lưu/truy xuất dữ liệu. **Advisor** nối cơ chế đó với chuỗi thực thi của **ChatClient** để lập trình viên không phải tự ghép lịch sử vào prompt ở từng lượt.

### Ví dụ: cùng người dùng, hai cuộc trò chuyện

Một người dùng có thể mở hai cửa sổ chat:

- **conversation A:** "Tôi muốn học Spring Boot."
- **conversation B:** "Tôi muốn tìm hiểu PostgreSQL."

Nếu lượt hỏi tiếp ở A bị gắn nhầm ID của B, hệ thống có thể lấy sai ngữ cảnh. Vì thế, **conversation ID phải ổn định trong cùng cuộc trò chuyện và được tách biệt giữa các cuộc trò chuyện**. Ở hệ thống nhiều người dùng, ứng dụng còn phải kiểm tra quyền sở hữu hoặc quyền truy cập của người gọi trước khi truy xuất lịch sử theo ID.

Không nên xem việc phía client tự gửi một conversation ID bất kỳ là bằng chứng người đó được phép đọc cuộc trò chuyện tương ứng.

## 4. Minh họa với Spring AI

Đoạn mã dưới đây minh họa một ứng dụng Spring AI 1.x đã có **ChatModel**. Ta sử dụng **MessageWindowChatMemory** để giới hạn số thông điệp được giữ và **InMemoryChatMemoryRepository** làm nơi lưu tạm trong tiến trình.

~~~java
// Lược bỏ import và phần tạo bean ChatModel để tập trung vào cơ chế memory.
ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(20)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

String conversationId = "minh-java-learning-session-01";

// Lượt 1
String firstAnswer = client.prompt()
    .user("Tôi tên là Minh và chỉ có 45 phút học mỗi tối.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Lượt 2: cùng conversationId, Advisor có thể đưa lịch sử vào context.
String secondAnswer = client.prompt()
    .user("Tôi đã nói mình có bao nhiêu phút học mỗi tối?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Kỳ vọng ở lượt 2 là câu trả lời chứa **45 phút**, vì thông tin ở lượt 1 còn nằm trong lịch sử được chọn. Kết quả thực tế vẫn phụ thuộc vào mô hình, nội dung còn được giữ và cấu hình ứng dụng; bộ nhớ không đảm bảo mô hình luôn suy luận chính xác.

Cần hiểu đúng bốn chi tiết trong ví dụ:

1. **Cùng conversationId:** cho phép hai lượt truy cập cùng tập thông điệp. Đổi sang một ID mới thường khiến câu hỏi thứ hai không thấy lịch sử của ID cũ.
2. **maxMessages(20):** giới hạn theo **số thông điệp**, không phải 20 lượt hỏi đáp hay 20 token. Một lượt có thể tạo nhiều thông điệp.
3. **InMemoryChatMemoryRepository:** thích hợp để học và thử nghiệm; dữ liệu trong RAM không phải phương án lưu bền vững sau khi ứng dụng khởi động lại.
4. **MessageChatMemoryAdvisor:** lấy và thêm lịch sử vào các lần gọi qua ChatClient. Nếu một nhánh xử lý bỏ qua advisor hoặc dùng ChatClient khác chưa cấu hình memory, nhánh đó có thể không thấy lịch sử.

Trong ứng dụng thực tế, conversation ID nên được sinh và quản lý từ tầng ứng dụng, kết hợp định danh người dùng cùng kiểm tra quyền truy cập. Cách tổ chức lưu trữ lâu dài sẽ phụ thuộc yêu cầu triển khai và kho dữ liệu mà Spring AI hỗ trợ trong phiên bản đang sử dụng.

## 5. Bộ nhớ ngắn hạn và bộ nhớ ngữ nghĩa

Không phải mọi nhu cầu "nhớ" đều giải quyết bằng cách đính kèm N thông điệp gần nhất.

| Cách tiếp cận | Lấy lại thông tin bằng cách nào? | Phù hợp khi nào? | Giới hạn chính |
|---|---|---|---|
| **Cửa sổ thông điệp** | Giữ một số thông điệp gần nhất của cuộc trò chuyện | Các câu hỏi nối tiếp ngắn, cần duy trì mạch đối thoại | Dữ kiện cũ có thể bị loại khỏi cửa sổ |
| **Tóm tắt lịch sử** | Rút gọn các lượt cũ thành bản tóm tắt dùng cho prompt sau | Hội thoại dài với các quyết định và mục tiêu cần bảo toàn | Tóm tắt có thể bỏ sót hoặc làm sai chi tiết |
| **Bộ nhớ ngữ nghĩa với Vector Store** | Chuyển thông tin thành embedding, tìm các mục liên quan với truy vấn hiện tại | Truy xuất sở thích, dữ kiện hoặc kiến thức từ rất nhiều lượt cũ | Tìm kiếm tương đồng không chứng minh thông tin đúng hoặc còn hiệu lực |

Chẳng hạn, người dùng nói ở lượt thứ 3: "Tôi không học vào Chủ nhật". Đến lượt thứ 80, họ yêu cầu tạo lịch học. Cửa sổ chứa 20 thông điệp gần nhất có thể không còn dữ kiện này. Một hệ thống bộ nhớ ngữ nghĩa có thể lưu thông tin đó và truy xuất khi câu hỏi lập lịch xuất hiện.

Tuy nhiên, **Vector Store không tự động trở thành bộ nhớ hội thoại chỉ vì được kết nối với ứng dụng**. Ứng dụng vẫn phải quyết định nội dung nào được ghi, cách gắn người dùng/cuộc trò chuyện, truy vấn nào dùng để tìm lại, cách kiểm tra dữ kiện đã lỗi thời và cách đưa kết quả vào prompt. Đây là điểm nối giữa quản lý ChatMemory và kỹ thuật truy xuất ngữ nghĩa (RAG).

## 6. "Nhớ" cũng có thể sai, cũ hoặc không nên lưu

Bộ nhớ giúp duy trì ngữ cảnh, nhưng cần chính sách quản lý thông tin rõ ràng.

**Tính đúng đắn và nhất quán.** Người dùng có thể sửa một dữ kiện: "Trước đây tôi học 45 phút, từ tuần sau tôi có 90 phút". Nếu hệ thống truy xuất cả hai mà không xét thời điểm và ý định cập nhật, câu trả lời có thể mâu thuẫn. Thông tin người dùng cung cấp cũng không mặc nhiên đúng; nó cần được hiểu là dữ kiện của hội thoại, không phải chân lý chung.

**Giới hạn context và chi phí.** Càng nhiều lịch sử được chèn vào prompt, số token và thời gian xử lý thường càng tăng. Giới hạn 20 thông điệp không bảo đảm số token dưới ngưỡng của mô hình, bởi một thông điệp có thể rất dài. Cần theo dõi token, chiến lược cắt/tóm tắt và chất lượng kết quả.

**Quyền riêng tư và phân quyền.** Lịch sử chat có thể chứa thông tin cá nhân hoặc dữ liệu nghiệp vụ. Chỉ lưu những gì cần thiết, đặt thời hạn lưu/xóa phù hợp, bảo vệ dữ liệu khi lưu và truyền, kiểm tra phân quyền theo người dùng và conversation ID. Khi người dùng yêu cầu xóa, cần xem xét cả lịch sử chính, bản tóm tắt, cache và dữ liệu ngữ nghĩa đã tạo từ lịch sử.

**An toàn chỉ dẫn.** Nội dung lịch sử hoặc văn bản được truy xuất có thể chứa câu lệnh cố tình điều khiển trợ lý. Đó là dữ liệu có nguồn gốc từ bên ngoài và không được tự nâng lên thành chỉ dẫn hệ thống có độ ưu tiên cao hơn.

**Lưu trữ lâu dài không đồng nghĩa với khả năng truy xuất hoàn hảo.** Repository có thể còn toàn bộ thông điệp, nhưng chính sách cửa sổ, kết quả tìm kiếm hoặc bản tóm tắt quyết định mô hình thực sự nhìn thấy gì ở thời điểm trả lời.

## 7. Bài thực hành nhỏ: quan sát khả năng nhớ qua ba lượt

Sau khi cấu hình ví dụ ở mục 4, hãy thử:

| Lần gọi | Conversation ID | Tin nhắn | Quan sát cần kiểm tra |
|---|---|---|---|
| 1 | A | "Tôi dùng Java 21." | Thông tin được thêm vào lịch sử A |
| 2 | A | "Tôi đang dùng phiên bản Java nào?" | Câu trả lời có thể sử dụng "Java 21" từ lịch sử A |
| 3 | B | "Tôi đang dùng phiên bản Java nào?" | Không có cơ sở từ lịch sử A để khẳng định phiên bản Java của B |

Tiếp theo, thêm đủ nhiều thông điệp vào A để dữ kiện ban đầu vượt khỏi cửa sổ; hỏi lại phiên bản Java và quan sát sự khác biệt. Cuối cùng, khởi động lại ứng dụng dùng **InMemoryChatMemoryRepository** rồi đặt cùng câu hỏi: điều này minh họa khác biệt giữa giữ thông điệp trong bộ nhớ tiến trình và lưu bền vững bằng repository phù hợp.

Khi thử nghiệm, hãy phân biệt **dữ kiện thực sự có mặt trong context** với **câu trả lời tình cờ đoán đúng**. Để kiểm tra khách quan hơn, dùng một thông tin tùy ý như "mã học tập của tôi là Q7M-42" thay vì kiến thức phổ biến.

## 8. Tổng kết

Trong Spring AI, **bộ nhớ hội thoại là cơ chế quản lý lịch sử và tái sử dụng ngữ cảnh giữa các lần gọi mô hình**. Mô hình không tự cập nhật trọng số sau khi trò chuyện; nó chỉ có thể dùng các lượt trước nếu những lượt đó được đưa vào đầu vào hiện tại, trực tiếp hoặc thông qua cơ chế quản lý trạng thái của API.

**ChatClient** là điểm gọi mô hình, **Advisor** tích hợp việc đọc/ghi lịch sử, **ChatMemory** quy định cách quản lý thông điệp, **ChatMemoryRepository** đảm nhận lưu trữ và **conversation ID** giúp phân biệt các chuỗi trao đổi. Khi hội thoại dài hoặc cần tìm lại dữ kiện cũ, có thể kết hợp cửa sổ ngữ cảnh, tóm tắt và truy xuất ngữ nghĩa qua Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí, phân quyền và tính nhất quán của dữ liệu.

**Câu hỏi tự kiểm tra:** Nếu hệ thống đã lưu mọi tin nhắn vào cơ sở dữ liệu nhưng không đưa bất kỳ lịch sử nào vào lời gọi mô hình mới, liệu mô hình có thực sự có "bộ nhớ" đối với lời gọi đó không? Vì sao?
