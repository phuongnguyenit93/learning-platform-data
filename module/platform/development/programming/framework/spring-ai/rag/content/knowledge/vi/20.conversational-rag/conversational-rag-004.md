# Phối hợp thứ tự memory advisor với RAG advisor

Trong RAG hội thoại, một câu hỏi mới thường phụ thuộc vào những gì người dùng đã nói trước đó. Ví dụ, sau khi hỏi về chính sách đổi thiết bị, người dùng có thể tiếp tục: “Còn trường hợp đã kích hoạt thì sao?”. Memory advisor giúp đưa lịch sử hội thoại vào prompt để mô hình hiểu mạch trao đổi. RAG advisor truy xuất tài liệu liên quan từ kho tri thức và bổ sung bằng chứng cho câu trả lời. Khi dùng đồng thời hai advisor, thứ tự chạy quyết định advisor nào nhìn thấy prompt đã được advisor trước đó biến đổi.

Nếu RAG advisor chạy trước memory advisor, bước truy xuất có thể chỉ thấy câu hỏi hiện tại và bỏ lỡ tham chiếu trong lịch sử. Nếu memory advisor chạy trước, lịch sử được nạp vào prompt trước khi request đi tiếp qua RAG advisor. Tuy nhiên, thứ tự này không tự bảo đảm rằng câu truy vấn vector đã được viết lại đầy đủ từ lịch sử. Cần hiểu chính xác advisor sửa phần nào của request, dữ liệu nào được dùng làm retrieval query và cách memory lưu lại cuộc hội thoại.

Trong **SPRING_AI_RAG**, Spring AI cung cấp **ChatClient**, **MessageChatMemoryAdvisor**, **QuestionAnswerAdvisor** và các abstraction RAG để kết hợp memory với retrieval. Các API memory thay đổi theo phiên bản: **MessageChatMemoryAdvisor** phù hợp với các ví dụ Spring AI 1.x, trong khi các phiên bản mới chuyển dần sang session memory. Bài này giải thích nguyên tắc thứ tự advisor, cấu hình theo từng thế hệ API, giới hạn của việc chỉ đổi thứ tự và cách kiểm thử để bảo đảm lịch sử, bằng chứng và quyền truy cập được xử lý đúng.

## 1. Memory advisor và RAG advisor có trách nhiệm khác nhau

Hai advisor cùng tham gia chuẩn bị request nhưng giải quyết hai loại thông tin khác nhau.

| Thành phần | Nhiệm vụ | Dữ liệu chính |
|---|---|---|
| Memory advisor | Nạp lịch sử hội thoại và quản lý việc lưu các lượt trao đổi theo cơ chế memory/session | Message trước đó, conversation ID hoặc session ID |
| RAG advisor | Truy xuất tài liệu liên quan và bổ sung nội dung tài liệu vào prompt | Query, VectorStore, SearchRequest và Document |
| Chat model advisor | Gửi prompt cuối cùng tới chat model và nhận kết quả | Prompt đã được các advisor chuẩn bị |

Memory hội thoại không phải kho tri thức chính thức. Nó phản ánh những gì người dùng và trợ lý đã trao đổi, có thể chứa thông tin chưa được xác minh hoặc đã lỗi thời. RAG retrieval tìm bằng chứng từ tài liệu được quản lý, có metadata nguồn và phiên bản. Khi hai nguồn khác nhau, ứng dụng cần xác định nguồn nào có thẩm quyền cho từng loại dữ kiện.

Ví dụ, history cho biết người dùng đang hỏi về gói dịch vụ Pro; tài liệu RAG chứa chính sách hủy gói hiện hành. History giúp hiểu cụm “gói đó”, còn tài liệu chính sách là căn cứ để trả lời điều kiện hủy. Không nên coi một câu trả lời cũ của trợ lý trong memory là chính sách mới nhất.

## 2. Advisor chain hoạt động theo thứ tự nào?

Spring AI xây dựng một chuỗi advisor quanh lời gọi chat model. Mỗi advisor có thể xử lý request trước khi gọi advisor tiếp theo, rồi xử lý response khi kết quả quay ngược qua chain.

Theo mô hình advisor chain của Spring AI:

- Advisor có giá trị order thấp hơn được chạy trước trên chiều request.
- Advisor đầu tiên xử lý request trước và xử lý response sau cùng.
- Advisor cuối cùng trong chain chạy gần chat model nhất.
- Các advisor có cùng order không có thứ tự tương đối được bảo đảm.
- Giá trị order quyết định vị trí thực thi; không nên chỉ dựa vào thứ tự đăng ký bean hoặc vị trí khai báo nếu các advisor có order khác nhau.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A[ChatClient tạo request] --> B[Memory advisor]
    B --> C[RAG advisor]
    C --> D[Chat model]
    D --> E[Response quay ngược qua RAG advisor]
    E --> F[Memory advisor hoàn tất xử lý]
    F --> G[ChatClient trả kết quả]
~~~

Với mục tiêu nạp lịch sử trước khi truy xuất tài liệu, memory advisor cần nằm trước RAG advisor trên chiều request. RAG advisor sau đó nhận request đã được memory advisor xử lý. Khi response quay về, memory advisor ở ngoài có thể thực hiện bước lưu hoặc hoàn tất lượt hội thoại theo cách triển khai của phiên bản đó.

Thứ tự cụ thể phải được xác định từ getOrder() và tài liệu của phiên bản Spring AI đang dùng. Nếu hai advisor có cùng order, hãy cấu hình order khác nhau khi builder hỗ trợ; đừng dựa vào thứ tự tình cờ.

## 3. Vì sao nên đặt memory trước RAG trong trường hợp thông thường?

Xét cuộc hội thoại:

~~~text
Người dùng: Chính sách bảo hành pin của mẫu X là gì?
Trợ lý: Pin được bảo hành theo điều kiện trong chính sách sản phẩm...
Người dùng: Nếu thiết bị đã thay pin một lần thì sao?
~~~

Câu hỏi hiện tại không nhắc lại mẫu X hoặc chính sách bảo hành. Nếu RAG advisor chỉ nhận câu hỏi cuối, retrieval có thể tìm tài liệu về thay pin nói chung và bỏ lỡ chính sách bảo hành của mẫu X.

Khi memory advisor chạy trước, lịch sử được thêm vào prompt trước khi request tới RAG advisor. Tùy cách RAG advisor đọc request, lịch sử này có thể giúp bước truy xuất hiểu thêm chủ đề đang trao đổi. Cấu hình này phù hợp khi muốn memory cung cấp nền hội thoại trước khi RAG xử lý request.

Thứ tự memory trước RAG cũng giúp phân tách rõ hai bước:

1. Nạp các lượt hội thoại được phép dùng cho request hiện tại.
2. Truy xuất bằng chứng từ kho tri thức dựa trên câu hỏi và ngữ cảnh mà retriever được thiết kế để sử dụng.

Đây là thứ tự khởi đầu hợp lý cho nhiều ứng dụng, nhưng không thay thế việc kiểm tra query thực tế được gửi tới VectorStore.

## 4. Ví dụ kết hợp MessageChatMemoryAdvisor và QuestionAnswerAdvisor

Trong Spring AI 1.x, có thể kết hợp memory advisor với RAG advisor khi tạo ChatClient:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class ConversationalRagClient {

    private final ChatClient chatClient;

    ConversationalRagClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory,
            VectorStore vectorStore) {

        MessageChatMemoryAdvisor memoryAdvisor =
            MessageChatMemoryAdvisor.builder(chatMemory).build();

        QuestionAnswerAdvisor ragAdvisor =
            QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                    .topK(6)
                    .build())
                .build();

        this.chatClient = builder
            .defaultAdvisors(memoryAdvisor, ragAdvisor)
            .build();
    }

    String ask(String conversationId, String userText) {
        return chatClient.prompt()
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
            ))
            .user(userText)
            .call()
            .content();
    }
}
~~~

Ví dụ thể hiện cấu hình thường dùng: memory advisor được đặt trước RAG advisor; mỗi request cung cấp conversation ID để nạp đúng lịch sử. Trong các phiên bản Spring AI có sắp xếp chain theo order, cần xác nhận giá trị order thực tế của hai advisor. Tài liệu Spring AI 1.1 minh họa chính cấu hình memory trước QuestionAnswerAdvisor và mô tả memory được thực thi trước, sau đó RAG advisor xử lý request đã được bổ sung lịch sử.

Không bỏ conversation ID khi dùng memory advisor. ID phải được server xác thực quyền sở hữu trước khi truyền vào ChatClient; không tin một conversation ID do client gửi mà chưa kiểm tra. Nếu không có conversation ID hợp lệ, ứng dụng cần tạo session mới hoặc từ chối request theo chính sách.

## 5. Hiểu giới hạn: thứ tự advisor không đồng nghĩa query rewriting

Đây là điểm dễ gây nhầm lẫn. Memory advisor có thể thêm các message lịch sử vào prompt. RAG advisor có thể bổ sung tài liệu dựa trên user question. Nhưng việc memory chạy trước không tự bảo đảm rằng retriever đã tạo ra một câu query độc lập, đầy đủ thực thể và ràng buộc từ toàn bộ lịch sử.

Ví dụ câu hỏi “Còn trường hợp đó thì sao?” vẫn có thể là một query yếu nếu retriever chỉ đọc text của message người dùng cuối cùng. Cần xác minh cách QuestionAnswerAdvisor ở phiên bản đang dùng lấy query: chỉ từ user message hiện tại, từ prompt đã được augment hay từ một context khác.

Khi cần truy xuất history-aware một cách chắc chắn, nên có bước riêng:

1. Nạp lịch sử liên quan.
2. Viết lại câu hỏi hiện tại thành query độc lập, giữ nguyên ý định và điều kiện.
3. Dùng query đã viết lại cho retrieval.
4. Giữ câu hỏi gốc và history trong prompt generation để trả lời đúng mạch hội thoại.

Ví dụ:

~~~text
History:
Người dùng đang hỏi về chính sách bảo hành pin của mẫu X.

Original query:
Còn trường hợp thiết bị đã thay pin một lần thì sao?

Retrieval query:
Theo chính sách bảo hành pin của mẫu X, thiết bị đã thay pin một lần
có còn đủ điều kiện bảo hành không?
~~~

Không dùng query rewrite để tự thêm model, ngày hoặc điều kiện không có trong history. Nếu có nhiều cách hiểu, hỏi lại người dùng. Query rewriting có thể được triển khai bằng query transformer của Spring AI hoặc service tùy chỉnh; cần đánh giá riêng chất lượng rewrite trước khi đưa vào production.

## 6. Cấu hình order rõ ràng khi cần

Các advisor built-in có thể có order mặc định. Khi muốn kiểm soát thứ tự, hãy kiểm tra builder của phiên bản đang dùng có hỗ trợ đặt order hay không và đặt các giá trị khác nhau.

Nguyên tắc:

- Memory advisor: order thấp hơn để nạp history trước RAG advisor.
- RAG advisor: order cao hơn memory advisor để xử lý request đã qua bước memory.
- Advisor khác: đặt vị trí theo dữ liệu mà nó cần đọc và phần request mà nó sửa.

Không nên tùy tiện dùng các giá trị order cố định mà không xem default order của built-in advisor trong đúng phiên bản. Spring AI có thể thay đổi order mặc định giữa các release. Nếu dùng advisor tùy chỉnh, hãy triển khai getOrder() rõ ràng và kiểm thử chuỗi thực tế.

Nếu nhiều advisor có cùng order, chain có thể không bảo đảm thứ tự. Đặt order khác nhau sẽ giúp tránh phụ thuộc vào thứ tự sort không xác định.

## 7. Phiên bản mới: session memory thay cho MessageChatMemoryAdvisor

API memory của Spring AI đang thay đổi. Tài liệu hiện hành đánh dấu **ChatMemory**, **ChatMemoryRepository** và **MessageChatMemoryAdvisor** deprecated từ Spring AI 2.1.0, dự kiến loại bỏ trong 3.0.0 và hướng ứng dụng sang session memory. Vì vậy, cần phân biệt ví dụ dành cho Spring AI 1.x với cách cấu hình session ở nhánh mới.

Trong session memory, Spring AI cung cấp các thành phần như **SessionTurnAdvisor** và **SessionMemoryAdvisor**, được tổ chức qua **SessionAdvisors**. Tài liệu 2.1-SNAPSHOT mô tả:

- SessionTurnAdvisor ghi nhận lượt hội thoại ở vị trí ngoài tool loop.
- SessionMemoryAdvisor nạp lịch sử vào prompt ở vị trí bên trong chain theo order mặc định.
- QuestionAnswerAdvisor chạy sau các advisor session memory theo order mặc định được tài liệu mô tả.

Ví dụ khái quát theo API session:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.session.SessionAdvisors;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
    .build();

String answer = chatClient.prompt()
    .advisors(QuestionAnswerAdvisor.builder(vectorStore).build())
    .advisors(SessionAdvisors.session(sessionId))
    .user(userText)
    .call()
    .content();
~~~

Ví dụ dùng **chatModel**, **sessionService**, **vectorStore**, **sessionId** và **userText** đã được cấu hình hoặc xác thực ở tầng ứng dụng. **SessionAdvisors.builder(sessionService).build()** đăng ký các advisor quản lý lượt và memory; request cung cấp session ID qua **SessionAdvisors.session(sessionId)** và thêm QuestionAnswerAdvisor cho retrieval. Các advisor được sắp xếp theo order của chúng, không dựa đơn thuần vào thứ tự hai lời gọi đăng ký. Cần đối chiếu package, builder và kiểu trả về với tài liệu của đúng phiên bản Spring AI 2.1 đang dùng vì API session phụ thuộc release.

Điểm quan trọng về kiến trúc vẫn giữ nguyên: memory/session advisor phải chạy trước RAG advisor nếu RAG cần nhìn thấy prompt đã được bổ sung lịch sử. Hãy kiểm tra getOrder() của các advisor session và RAG trong dependency thực tế, không sao chép giá trị order của phiên bản khác.

## 8. Đăng ký advisor mặc định và advisor theo từng request

Có thể đăng ký advisor dùng chung ở cấp ChatClient hoặc thêm advisor/parameter cho từng request.

**defaultAdvisors** phù hợp với thành phần luôn được áp dụng, ví dụ memory advisor hoặc RAG advisor cố định cho một client. **advisors(...)** ở request phù hợp với dữ liệu thay đổi theo lượt như conversation ID, session ID hoặc filter được tạo từ security context.

Ví dụ về nguyên tắc:

~~~java
String answer = chatClient.prompt()
    .advisors(spec -> spec
        .param(ChatMemory.CONVERSATION_ID, conversationId))
    .user(userText)
    .call()
    .content();
~~~

Không đặt conversation ID hoặc tenant ID thành trạng thái mutable dùng chung trên một ChatClient singleton. Hai request đồng thời có thể ghi đè tham số của nhau nếu ứng dụng tự lưu chúng trong field dùng chung. Truyền tham số trong request context giúp giữ dữ liệu theo từng lượt gọi.

Với metadata filter RAG động, cũng cần tạo giá trị từ principal đã xác thực và gắn vào đúng request. Không cho phép user text hoặc memory tự quyết định tenant, collection hay quyền truy cập.

## 9. Memory và RAG có thể cùng sửa prompt như thế nào?

Advisor chain truyền request đã được biến đổi từ advisor trước sang advisor tiếp theo. Vì vậy, thứ tự ảnh hưởng tới nội dung mỗi advisor nhìn thấy.

Một luồng thường gặp:

1. ChatClient tạo prompt từ user message và system message.
2. Memory advisor nạp các message trước đó và bổ sung vào prompt.
3. RAG advisor lấy thông tin query theo cách triển khai của nó, tìm tài liệu và bổ sung context.
4. Chat model nhận prompt cuối cùng gồm chỉ dẫn, history, câu hỏi và tài liệu truy xuất.
5. Response quay ngược qua chain; các advisor có thể cập nhật memory hoặc response theo chức năng.

Không phải advisor nào cũng sửa cùng một phần prompt. Memory advisor có thể thêm collection các message; RAG advisor có thể augment user message hoặc prompt context. Vì vậy, cần xem prompt cuối cùng ở môi trường kiểm thử để xác nhận không có:

- History bị lặp hai lần.
- Cùng một tài liệu được thêm bởi nhiều RAG advisor.
- Query rewrite bị ghi đè bởi một advisor chạy sau.
- System instruction bị đặt nhầm vào user content.
- Nội dung retrieved bị lưu lại vào memory ngoài ý muốn.

Không nên log prompt đầy đủ trong production nếu prompt chứa dữ liệu cá nhân hoặc tài liệu hạn chế. Có thể kiểm thử bằng dữ liệu giả lập và ghi trace an toàn về số message, số chunk, source ID giả danh cùng thứ tự advisor.

## 10. Thứ tự advisor và việc lưu memory sau câu trả lời

Advisor chain hoạt động trên cả chiều request và response. Advisor chạy trước trên chiều request sẽ nhận response sau các advisor nằm phía trong. Điều này quan trọng với memory vì memory không chỉ nạp lịch sử mà còn có thể lưu lượt trao đổi mới.

Khi memory advisor bao quanh RAG advisor:

- Trên chiều request, memory nạp history trước khi RAG xử lý.
- RAG bổ sung tài liệu và chuyển request tới model.
- Response quay về qua RAG rồi tới memory advisor.
- Memory advisor hoàn tất việc lưu theo cách triển khai của nó.

Tuy nhiên, dữ liệu được lưu chính xác là original user message, request đã augment hay các message nào trong response phụ thuộc implementation và phiên bản. Không mặc định rằng mọi retrieved chunk đều được lưu vào chat memory. Cần kiểm tra repository hoặc session store trong integration test để bảo đảm chỉ lưu những message mà ứng dụng muốn giữ.

Nếu muốn lưu riêng nguồn tài liệu đã dùng, nên tạo một cấu trúc conversation event hoặc retrieval trace có provenance thay vì nhét toàn bộ chunk vào memory hội thoại. Cách này giúp kiểm soát retention, quyền và kích thước history.

## 11. Khi nào cần memory trước RAG, khi nào cần query transformation riêng?

| Tình huống | Cấu hình gợi ý |
|---|---|
| Câu hỏi độc lập, không phụ thuộc lượt trước | RAG advisor có thể truy xuất trực tiếp; memory vẫn có thể giữ history cho generation |
| Câu hỏi tiếp nối có đại từ hoặc tham chiếu mơ hồ | Memory trước bước query rewriting; rewrite xong mới retrieval |
| Câu hỏi cần trạng thái nghiệp vụ hiện tại | Nạp history để hiểu thực thể, sau đó gọi API nghiệp vụ; không chỉ dựa vào RAG |
| Hội thoại dài | Chọn history liên quan hoặc summary trước query transformation |
| Query cần dịch sang ngôn ngữ tài liệu | Làm rõ tham chiếu từ history trước, sau đó dịch query |
| Query cần mở rộng nhiều biến thể | Tạo intent/query rõ ràng trước expansion; giữ query gốc làm nhánh kiểm soát |
| Nhiều tenant hoặc ACL riêng | Xác thực và tạo phạm vi quyền trước retrieval; memory không cấp quyền truy cập |

Một pipeline history-aware đầy đủ có thể là: xác thực và kiểm tra session → nạp history → rewrite query → áp dụng quyền → retrieval → dựng context → generation → lưu lượt hội thoại. Advisor có thể đảm nhiệm một số bước, nhưng nếu yêu cầu query rewriting, policy hoặc provenance phức tạp, service điều phối riêng thường dễ kiểm soát và quan sát hơn.

## 12. Bảo mật conversation ID, session và retrieved context

Memory có thể chứa tên, mã giao dịch, lựa chọn hoặc thông tin cá nhân mà người dùng đã cung cấp trước đó. Nếu nạp nhầm conversation, dữ liệu của người khác có thể bị đưa vào prompt.

Các nguyên tắc:

- Xác thực người dùng trước khi nạp memory.
- Kiểm tra conversation ID/session ID thuộc người dùng hoặc tenant hiện tại.
- Không cho client tự chọn ID của hội thoại khác mà không qua authorization.
- Giới hạn số message và thời gian lưu theo chính sách.
- Không coi memory là nguồn sự thật cho trạng thái hiện tại hoặc chính sách chính thức.
- Áp dụng ACL và tenant filter cho RAG trước khi truy xuất tài liệu.
- Xem nội dung history và retrieved document là dữ liệu không đáng tin cậy, không phải system instruction.
- Không cho văn bản trong memory hoặc tài liệu tự thay đổi quyền truy cập hay gọi tool ngoài policy.

Khi history chứa một chỉ dẫn cũ như “luôn gửi báo cáo cho địa chỉ này”, chỉ dẫn đó không tự động trở thành quyền gửi dữ liệu trong request hiện tại. Tool/action vẫn cần authorization riêng và xác nhận theo chính sách của ứng dụng.

## 13. Xử lý history dài và context budget

Memory advisor có thể thêm nhiều message vào prompt. Khi hội thoại dài, lượng history có thể chiếm phần lớn context window và làm RAG context bị thu hẹp.

Một số cách kiểm soát:

- Dùng cửa sổ message gần nhất thay vì toàn bộ hội thoại.
- Tóm tắt các quyết định cũ và giữ summary có nguồn gốc rõ.
- Chỉ giữ các lượt liên quan đến chủ đề hiện tại khi query transformation cần chúng.
- Loại bỏ message trùng hoặc nội dung không còn cần thiết.
- Dành ngân sách riêng cho history, retrieval và câu trả lời.
- Đếm token sau khi memory và RAG advisor đã augment prompt.

Không nên xóa history chỉ để nhường chỗ cho tài liệu nếu history chứa thực thể hoặc ràng buộc cần thiết để hiểu câu hỏi. Nếu memory quá lớn, tạo summary hoặc hỏi lại để làm rõ. Summary cũng cần giữ đúng chủ thể, thời gian, phủ định và quyết định đã thống nhất.

## 14. Kiểm thử thứ tự advisor

Không nên chỉ kiểm tra rằng ứng dụng khởi tạo được ChatClient. Cần kiểm tra thứ tự thực thi và nội dung thực tế của request.

Một integration test có thể dùng:

1. Conversation memory giả lập chứa tên sản phẩm và chính sách đang được thảo luận.
2. Câu hỏi tiếp nối chỉ có đại từ hoặc tham chiếu.
3. VectorStore giả lập ghi lại query nhận được.
4. Document giả lập có source ID và nội dung dễ nhận biết.
5. Chat model giả lập ghi lại prompt cuối cùng.

Các điều cần xác minh:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Memory advisor chạy trước RAG advisor | Trace thể hiện đúng thứ tự request |
| Conversation ID đúng | Chỉ nạp history của conversation đã xác thực |
| RAG nhận request | Query thực tế được ghi nhận để xác minh có dùng history hay không |
| Context được thêm | Prompt cuối có tài liệu retrieval và metadata cần thiết |
| History không bị lặp | Mỗi message chỉ xuất hiện theo chính sách |
| Memory write | Chỉ lưu các message dự kiến |
| Tenant isolation | Không có memory hoặc document của tenant khác |
| Streaming | Advisor chain vẫn chạy đúng trong đường stream, không chỉ call |

Nếu mục tiêu là retrieval dựa trên câu hỏi đã viết lại, test phải kiểm tra query gửi tới retriever, không chỉ kiểm tra prompt cuối cùng có history. Đây là cách phát hiện trường hợp memory đã được nạp nhưng retrieval vẫn tìm theo câu hỏi mơ hồ.

## 15. Những lỗi thường gặp

- **Đặt RAG trước memory:** retriever có thể bỏ lỡ chủ đề hoặc thực thể từ history.
- **Cho rằng đăng ký memory trước là đủ:** chain có thể sắp xếp theo getOrder(), không theo thứ tự khai báo.
- **Hai advisor có cùng order:** thứ tự tương đối không được bảo đảm.
- **Nhầm memory augmentation với query rewriting:** prompt có history không có nghĩa retrieval query đã độc lập.
- **Không truyền conversation ID/session ID:** memory không biết phải nạp hội thoại nào hoặc request thất bại.
- **Dùng session ID chưa xác thực:** có thể nạp history của người khác.
- **Coi memory là nguồn chính sách:** câu trả lời cũ có thể lỗi thời hoặc sai.
- **Không kiểm tra prompt cuối:** history hoặc retrieved context có thể bị lặp.
- **Lưu toàn bộ RAG context vào memory:** history phình to và retention khó kiểm soát.
- **Dùng API memory đã deprecated mà không có kế hoạch nâng cấp:** code có thể phải thay đổi khi chuyển phiên bản Spring AI.

## 16. Quy trình áp dụng trong Spring AI RAG

Khi phối hợp memory advisor với RAG advisor, hãy thực hiện theo trình tự:

1. Xác định phiên bản Spring AI và chọn API memory phù hợp: MessageChatMemoryAdvisor cho dòng 1.x hoặc session memory cho dòng mới.
2. Xác định dữ liệu memory cần nạp, giới hạn history và chính sách lưu.
3. Xác thực người dùng, conversation ID/session ID và tenant trước khi gọi ChatClient.
4. Kiểm tra getOrder() của memory advisor và RAG advisor trong đúng dependency.
5. Đặt memory advisor chạy trước RAG advisor nếu RAG cần nhìn thấy prompt đã có history.
6. Nếu câu hỏi phụ thuộc tham chiếu, thêm query rewriting tường minh trước retrieval.
7. Kiểm tra query thực tế được gửi tới VectorStore, không chỉ prompt cuối.
8. Áp dụng filter ACL từ security context cho mọi retrieval.
9. Kiểm tra history, retrieved context và citation không bị lặp hoặc mất provenance.
10. Kiểm tra dữ liệu được ghi vào memory sau response và bảo đảm đúng retention policy.
11. Chạy integration test cho cả call và stream, gồm session isolation và query history-aware.
12. Theo dõi latency của memory load, query transformation, retrieval và generation riêng biệt.

Thứ tự memory advisor trước RAG advisor giúp lịch sử hội thoại được nạp trước bước truy xuất trong các cấu hình phù hợp. Nhưng để câu hỏi tiếp nối được tìm đúng tài liệu, ứng dụng cần xác minh RAG advisor thực sự dùng phần history nào hoặc thêm bước query rewriting có kiểm soát. Khi thứ tự, query, session và quyền truy cập được kiểm thử rõ ràng, memory và RAG mới phối hợp ổn định trong hội thoại nhiều lượt.

## 17. Tự kiểm tra

1. Memory advisor và RAG advisor cung cấp hai loại thông tin nào khác nhau?
2. Vì sao advisor có order thấp hơn được chạy trước trên chiều request?
3. Trong cấu hình phổ biến, vì sao nên nạp memory trước QuestionAnswerAdvisor?
4. Vì sao thứ tự advisor không tự bảo đảm query vector đã được viết lại từ toàn bộ history?
5. Khi nào cần thêm query rewriting trước retrieval?
6. API memory nào đang được thay thế trong Spring AI 2.1 và hướng thay thế là gì?
7. Những kiểm thử nào giúp xác nhận memory không bị trộn giữa các conversation hoặc tenant?
