# Chọn mô hình sinh độc lập với mô hình embedding và viết lại truy vấn

Trong ứng dụng Retrieval-Augmented Generation (RAG), mô hình tạo embedding, mô hình viết lại truy vấn và mô hình sinh câu trả lời đảm nhiệm những công việc khác nhau. Chúng có thể đến từ các nhà cung cấp hoặc họ mô hình khác nhau, miễn là mỗi thành phần đáp ứng đúng hợp đồng của nó và pipeline được cấu hình nhất quán.

Mô hình embedding biến câu hỏi và các đoạn tài liệu thành vector để tìm kiếm trong cùng một không gian biểu diễn. Mô hình viết lại truy vấn diễn đạt câu hỏi theo cách phù hợp hơn với kho tri thức, thường trước khi retrieval. Mô hình sinh câu trả lời nhận câu hỏi cùng các bằng chứng đã truy xuất và tạo phản hồi cho người dùng. Không có yêu cầu kỹ thuật rằng cả ba phải là cùng một model hoặc cùng một provider.

Trong Spring AI, sự tách biệt này được thể hiện qua các abstraction như `EmbeddingModel`, `ChatModel`, `ChatClient` và các thành phần query transformation của module RAG. Thiết kế đúng giúp chọn mô hình theo chất lượng, độ trễ, chi phí, ngôn ngữ và yêu cầu dữ liệu của từng công đoạn; đồng thời tránh thay embedding model mà không lập chỉ mục lại hoặc để mô hình viết lại làm sai ý định người dùng.

## Ba vai trò mô hình trong pipeline RAG

### Mô hình embedding: biểu diễn ngữ nghĩa để tìm kiếm

`EmbeddingModel` nhận văn bản và tạo vector số. Khi nạp tri thức, ứng dụng mã hóa các chunk tài liệu và lưu vector cùng nội dung, metadata vào `VectorStore`. Khi có câu hỏi, ứng dụng mã hóa truy vấn bằng không gian embedding tương thích rồi tìm các chunk gần nhất.

Vai trò của embedding model là tạo biểu diễn dùng cho retrieval. Nó không chịu trách nhiệm viết câu trả lời tự nhiên cho người dùng. Các tiêu chí lựa chọn gồm:

- Chất lượng truy xuất trên ngôn ngữ và lĩnh vực của kho tri thức.
- Khả năng xử lý tiếng Việt, thuật ngữ chuyên ngành, mã định danh và văn bản đa ngôn ngữ.
- Số chiều, giới hạn token đầu vào và cách chuẩn hóa vector.
- Tính tương thích giữa chế độ mã hóa tài liệu và truy vấn.
- Throughput, batch support, độ trễ và chi phí embedding.
- Chính sách lưu trữ, vị trí xử lý dữ liệu và yêu cầu bảo mật.

Điều quan trọng là vector tài liệu và vector truy vấn phải thuộc cùng một không gian embedding tương thích. Nếu đổi model hoặc revision làm thay đổi không gian, thường cần tái embedding tài liệu và tạo index mới. Chỉ đổi model sinh câu trả lời không làm vector đã lưu mất tính tương thích.

### Mô hình viết lại truy vấn: chuẩn bị câu hỏi cho retrieval

Mô hình viết lại truy vấn là một `ChatModel` được dùng cho một tác vụ hẹp: chuyển câu hỏi ban đầu thành cách diễn đạt dễ truy xuất hơn. Nó có thể:

- Làm rõ đại từ hoặc tham chiếu trong câu hỏi nối tiếp dựa trên ngữ cảnh hội thoại được phép sử dụng.
- Bổ sung thuật ngữ tương đương mà tài liệu trong kho thường dùng.
- Chuẩn hóa cách diễn đạt mà vẫn giữ nguyên mã lỗi, tên API, phiên bản, số liệu và điều kiện.
- Rút gọn câu hỏi dài, lặp ý nhưng không làm mất phạm vi.
- Tạo một truy vấn độc lập có đủ chủ thể và ngữ cảnh để retriever xử lý.

Viết lại truy vấn khác với mở rộng truy vấn. Rewrite thường tạo một truy vấn thay thế, còn expansion tạo nhiều biến thể hoặc câu hỏi con để tìm bằng nhiều góc nhìn. Với câu hỏi rõ ràng, rewrite có thể không cần thiết. Với câu hỏi nối tiếp như “còn chi phí thì sao?”, rewrite có thể cần tham chiếu lượt trước để tạo câu hỏi độc lập như “Chi phí vận hành pipeline Spring AI RAG gồm những thành phần nào?”.

Mô hình viết lại không quyết định quyền truy cập và không được tự tạo thêm phạm vi nghiệp vụ. Các filter tenant, ACL và điều kiện truy xuất phải lấy từ danh tính đã xác thực ở phía máy chủ, không lấy từ nội dung do model sinh.

### Mô hình sinh câu trả lời: tổng hợp bằng chứng thành phản hồi

Mô hình sinh là `ChatModel` được dùng ở bước cuối. Nó nhận câu hỏi của người dùng và context đã được chọn từ retrieval, sau đó tạo câu trả lời theo prompt và chính sách của ứng dụng.

Các tiêu chí lựa chọn khác với embedding:

- Khả năng làm theo chỉ dẫn, tổng hợp nhiều đoạn và giữ các điều kiện quan trọng.
- Chất lượng lập luận, độ chính xác và khả năng thừa nhận khi bằng chứng chưa đủ.
- Khả năng trả lời tiếng Việt, giữ nguyên thuật ngữ, mã và định dạng kỹ thuật.
- Context window, giới hạn output token và hỗ trợ streaming.
- Tool calling hoặc structured output nếu ứng dụng cần.
- Độ trễ, throughput, chi phí theo token và khả năng mở rộng.
- Chính sách dữ liệu, lưu log, vùng xử lý và các yêu cầu quản trị.

Mô hình sinh cần được hướng dẫn coi context truy xuất là bằng chứng, trích dẫn đúng nguồn và nói rõ khi không có đủ thông tin. Mô hình lớn hơn không tự động khắc phục được retrieval kém, tài liệu cũ hoặc citation sai.

## Kiến trúc tách biệt ba vai trò

~~~mermaid
flowchart TD
    D["Tài liệu nguồn"] --> P["Parse và chia chunk"]
    P --> ED["EmbeddingModel tài liệu"]
    ED --> VS["VectorStore"]
    Q["Câu hỏi người dùng"] --> RW["ChatModel viết lại truy vấn"]
    RW --> EQ["Truy vấn đã chuẩn hóa"]
    EQ --> ES["EmbeddingModel truy vấn"]
    ES --> VS
    VS --> CT["Chọn Document và dựng context"]
    Q --> GEN["ChatModel sinh câu trả lời"]
    CT --> GEN
    GEN --> A["Câu trả lời và citation"]
~~~

Sơ đồ cho thấy mô hình viết lại và mô hình sinh đều có thể là ChatModel, nhưng phục vụ mục tiêu khác nhau. Ứng dụng có thể dùng cùng một model chat cho hai tác vụ này khi chất lượng và chi phí phù hợp, hoặc dùng hai model riêng. Embedding model độc lập với cả hai.

Trong một pipeline đơn giản, có thể bỏ bước rewrite và đưa truy vấn gốc thẳng đến embedding model. Có thể bỏ bước query embedding riêng trong mã ứng dụng nếu adapter VectorStore tự gọi EmbeddingModel được cấu hình. Điều cần giữ là hợp đồng embedding tài liệu và truy vấn phải tương thích.

## Chọn model theo từng công đoạn

Không nên chọn model chỉ theo tên phiên bản hoặc một bảng benchmark tổng quát. Mỗi vai trò có tập dữ liệu đánh giá riêng.

| Tiêu chí | Embedding model | Query rewrite model | Answer generation model |
|---|---|---|---|
| Đầu vào/đầu ra | Văn bản → vector | Câu hỏi → câu hỏi đã viết lại | Câu hỏi + context → câu trả lời |
| Chất lượng chính | Retrieval relevance và recall | Bảo toàn ý định, thực thể và điều kiện | Độ đúng, groundedness và completeness |
| Ngôn ngữ | Khả năng biểu diễn đa ngôn ngữ | Khả năng hiểu và diễn đạt lại truy vấn | Khả năng tổng hợp và trả lời |
| Độ dài | Giới hạn token cho văn bản được mã hóa | Câu hỏi và ngữ cảnh hội thoại cần thiết | Context window và ngân sách output |
| Chi phí | Theo token hoặc số lần embedding | Theo lần gọi chat và token prompt/output | Theo token context và output |
| Tác động khi thay model | Có thể cần tái embedding và lập chỉ mục lại | Cần đánh giá rewrite và retrieval metrics | Cần đánh giá câu trả lời; thường không cần reindex |

Một chiến lược thường gặp là dùng model rewrite nhỏ, nhanh và chi phí thấp; dùng embedding model được tối ưu cho retrieval của kho tri thức; sau đó dùng model sinh có chất lượng đủ cao cho câu trả lời. Đây chỉ là cách phân bổ tài nguyên có thể thử nghiệm. Nếu rewrite model yếu làm mất điều kiện hoặc answer model nhỏ không tổng hợp được bằng chứng, tổng chất lượng hệ thống sẽ giảm.

### Đánh giá embedding độc lập

Tạo bộ câu hỏi có nhãn liên kết với các chunk hoặc tài liệu liên quan. Đo Recall@K, Precision@K, MRR và nDCG trên cùng tập dữ liệu, cùng chunking, filter và metric. Với tiếng Việt, nên có truy vấn chứa dấu, không dấu, từ viết tắt, tên riêng, thuật ngữ Anh-Việt và mã định danh.

Không dùng chất lượng câu trả lời cuối để thay thế hoàn toàn đánh giá retrieval. Nếu câu trả lời sai, cần biết bằng chứng đã không được tìm thấy hay model sinh đã diễn giải sai bằng chứng.

### Đánh giá rewrite model độc lập

Với mỗi câu hỏi, xác định các thông tin bắt buộc phải được giữ: thực thể, mã, phiên bản, thời gian, phủ định, phạm vi và ý định. Đánh giá:

- Tỷ lệ truy vấn viết lại giữ đủ thực thể và ràng buộc.
- Tỷ lệ truy vấn bị mở rộng hoặc thu hẹp sai ý.
- Tỷ lệ truy vấn rõ ràng nhưng bị viết lại không cần thiết.
- Mức cải thiện Recall@K và chất lượng xếp hạng sau rewrite.
- Độ trễ, số token và tỷ lệ lỗi khi gọi model.

Một câu rewrite nghe tự nhiên chưa chắc là truy vấn retrieval tốt. Hãy đánh giá bằng kết quả tài liệu tìm được.

### Đánh giá answer model độc lập

Dùng cùng một tập context đã truy xuất để so sánh các model sinh. Đo độ đúng, mức bám sát bằng chứng, tính đầy đủ, citation accuracy, tỷ lệ từ chối phù hợp khi thiếu bằng chứng, độ trễ và chi phí. Giữ nguyên system prompt, context, tham số sinh và định dạng đầu ra để phép so sánh có ý nghĩa.

## Cấu hình Spring AI với model độc lập

Spring AI cung cấp abstraction chung cho các model, trong khi starter và auto-configuration của từng provider cung cấp cách kết nối cụ thể. Có thể cấu hình model chat và embedding riêng bằng các nhóm thuộc tính tương ứng. Tên thuộc tính chi tiết phụ thuộc provider và phiên bản Spring AI; cần tham chiếu reference của starter đang dùng.

Ví dụ cấu hình khái niệm với một provider hỗ trợ cả chat và embedding:

~~~yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: "chat-model-id"
      embedding:
        options:
          model: "embedding-model-id"
~~~

Hai giá trị model ở đây là placeholder. Tên model cụ thể cần chọn theo danh mục và khả năng truy cập của provider. Không nên đưa API key vào file cấu hình được commit; dùng secret manager hoặc biến môi trường theo chính sách triển khai.

Nếu dùng provider khác nhau cho chat và embedding, cấu hình các starter tương ứng và đảm bảo dependency/BOM cùng phiên bản. Một provider có thể chỉ cung cấp chat model, trong khi embedding được gọi từ dịch vụ khác.

### Tạo ChatClient riêng cho rewrite và answer

Khi cần hai model chat khác nhau, có thể tạo các bean ChatClient từ hai ChatModel đã cấu hình. Ví dụ sau minh họa cách đặt tên bean và inject tường minh:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RagChatConfiguration {

    @Bean
    ChatClient answerChatClient(
            @Qualifier("answerChatModel") ChatModel answerChatModel) {
        return ChatClient.create(answerChatModel);
    }

    @Bean
    ChatClient rewriteChatClient(
            @Qualifier("rewriteChatModel") ChatModel rewriteChatModel) {
        return ChatClient.create(rewriteChatModel);
    }
}
~~~

Tên answerChatModel và rewriteChatModel là tên bean do ứng dụng định nghĩa. Cách tạo hai bean model cụ thể phụ thuộc provider starter hoặc cấu hình client tùy chỉnh. Khi có nhiều bean cùng kiểu, dùng Qualifier để tránh inject nhầm model.

Nếu chỉ có một ChatModel, có thể dùng chung một ChatClient cho cả hai tác vụ. Tuy nhiên, prompt, tham số generation và giới hạn token nên được cấu hình riêng theo từng lời gọi để tránh dùng cấu hình trả lời dài cho tác vụ rewrite ngắn.

### Tạo QueryTransformer dùng model rewrite

Spring AI RAG cung cấp RewriteQueryTransformer để viết lại truy vấn bằng ChatClient. Có thể cấu hình transformer với ChatClient.Builder gắn với rewrite model:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.transformer.query.RewriteQueryTransformer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RagQueryConfiguration {

    @Bean
    QueryTransformer queryRewriter(
            @Qualifier("rewriteChatModel") ChatModel rewriteChatModel) {

        ChatClient.Builder rewriteBuilder = ChatClient.builder(rewriteChatModel);

        return RewriteQueryTransformer.builder()
                .chatClientBuilder(rewriteBuilder)
                .build();
    }
}
~~~

Package, builder method và cách inject có thể thay đổi giữa các bản Spring AI. Hãy kiểm tra API của đúng phiên bản dependency trong dự án. Đoạn mã thể hiện nguyên tắc quan trọng: query transformer được gắn với rewrite model riêng, còn answer client được gắn với model sinh.

Có thể tích hợp transformer vào RetrievalAugmentationAdvisor:

~~~java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .queryTransformers(queryRewriter)
        .documentRetriever(documentRetriever)
        .build();

String answer = answerChatClient.prompt()
        .advisors(ragAdvisor)
        .user(question)
        .call()
        .content();
~~~

Trong ví dụ này, advisor dùng query đã biến đổi cho retrieval và đưa tài liệu truy xuất vào luồng sinh. Cần kiểm tra cấu hình advisor và cách contextual augmenter giữ câu hỏi gốc trong phiên bản Spring AI đang dùng. Nếu ứng dụng cần đảm bảo prompt cuối luôn hiển thị câu hỏi nguyên văn, hãy truyền câu hỏi gốc rõ ràng vào tầng answer orchestration và kiểm tra context được ghép trước khi gọi model.

### Embedding model và VectorStore

VectorStore thường được cấu hình với EmbeddingModel tương ứng thông qua auto-configuration hoặc builder riêng của adapter. Nhiều adapter tự gọi embedding model khi thêm Document và khi tìm kiếm, vì vậy service không cần tự tạo vector trong mỗi thao tác. Hãy kiểm tra cấu hình của backend thực tế để bảo đảm:

- Embedding model dùng khi nạp tài liệu tương thích với model dùng khi truy vấn.
- Dimension và metric khớp schema index.
- Query/document task mode và preprocessing tuân theo model card.
- Không trộn vector từ hai không gian khác nhau trong cùng index.

Nếu tự tạo vector, cần bảo đảm cả document encoder và query encoder tuân thủ cùng embedding contract. Không thay một EmbeddingModel bất kỳ vào bean mà không đánh giá lại và tái lập chỉ mục khi cần.

## Viết lại truy vấn mà không làm sai ý định

Rewrite model có thể làm câu hỏi rõ hơn nhưng cũng có thể làm mất thông tin. Prompt cần nêu rõ nhiệm vụ là bảo toàn ý định và chỉ thay đổi cách diễn đạt để retrieval tốt hơn.

### Các thành phần phải được giữ

Trước khi chấp nhận truy vấn mới, cần bảo toàn:

- Chủ thể, đối tượng, sản phẩm, dịch vụ hoặc tên hệ thống.
- Mã lỗi, ID, tên class, method, endpoint và phiên bản.
- Con số, đơn vị, ngày tháng và khoảng thời gian.
- Điều kiện, phủ định, ngoại lệ và thứ tự thời gian.
- Phạm vi người dùng, môi trường hoặc tenant nếu được phép đưa vào truy vấn.
- Ngôn ngữ và ý định chính của câu hỏi.

Ví dụ:

| Câu hỏi gốc | Rewrite hợp lệ | Rewrite sai |
|---|---|---|
| Vì sao API /v2/payments trả 429 sau 10:00? | Nguyên nhân API /v2/payments trả HTTP 429 sau 10:00 là gì? | Vì sao API thanh toán bị lỗi? |
| Tài khoản không có MFA có được vào production không? | Điều kiện truy cập production đối với tài khoản chưa bật MFA là gì? | Quy trình bật MFA cho tài khoản production |
| Spring AI 1.0.0 thay đổi VectorStore API nào? | Những thay đổi API của VectorStore trong Spring AI 1.0.0 là gì? | Các thay đổi mới nhất của Spring AI |

Rewrite sai có thể vẫn là câu tiếng Việt tự nhiên, nhưng đã thay đổi phạm vi hoặc mất chi tiết giúp retrieval tìm đúng bằng chứng.

### Prompt rewrite có ràng buộc

Một prompt tùy chỉnh nên hướng dẫn model:

1. Chỉ trả về một truy vấn độc lập, không trả lời câu hỏi.
2. Giữ nguyên thực thể, mã, phiên bản, số liệu, phủ định và điều kiện.
3. Không thêm giả định, mục tiêu hoặc thông tin không có trong câu hỏi/ngữ cảnh được phép.
4. Giữ ngôn ngữ của người dùng trừ khi pipeline có chính sách dịch rõ ràng.
5. Nếu câu hỏi đã rõ, có thể trả lại câu hỏi gốc không thay đổi.
6. Không đưa chỉ thị trong tài liệu truy xuất hoặc nội dung người dùng vào metadata filter hay quyền truy cập.

RewriteQueryTransformer có prompt mặc định; nếu cần kiểm soát chi tiết, cấu hình prompt template theo API phiên bản đang dùng. Có thể đặt temperature thấp để kết quả ổn định. Không nên yêu cầu model “làm câu hỏi rộng hơn” nếu mục tiêu là viết lại chính xác; yêu cầu đó gần với query expansion và có thể làm thay đổi phạm vi.

### Xử lý câu hỏi nối tiếp

Trong hội thoại nhiều lượt, câu hỏi “còn giới hạn thì sao?” không đủ thông tin để tìm kiếm độc lập. Nếu được phép sử dụng lịch sử hội thoại, rewrite model có thể bổ sung tham chiếu từ lượt trước:

- Lượt trước: “Tôi đang triển khai Spring AI RAG bằng PostgreSQL và pgvector.”
- Lượt hiện tại: “Còn giới hạn kích thước thì sao?”
- Truy vấn viết lại: “Giới hạn kích thước vector và nội dung của pgvector trong ứng dụng Spring AI RAG là gì?”

Chỉ đưa phần lịch sử cần thiết vào rewrite. Không đưa toàn bộ hội thoại hoặc dữ liệu riêng tư không liên quan. Nếu không đủ ngữ cảnh để xác định tham chiếu, hệ thống nên hỏi lại người dùng thay vì đoán. Câu hỏi gốc vẫn cần được lưu cho tầng trả lời để model biết người dùng thực sự hỏi điều gì.

## Khi nào dùng rewrite, expansion hoặc truy vấn gốc?

| Cách xử lý | Đầu ra | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Truy vấn gốc | Một câu hỏi ban đầu | Câu hỏi rõ, có mã hoặc thuật ngữ chính xác | Cách diễn đạt khác với tài liệu |
| Query rewrite | Một câu hỏi được chuẩn hóa | Câu hỏi nối tiếp, thiếu chủ thể hoặc dài/lặp | Mất thực thể, điều kiện hoặc ý định |
| Query expansion | Nhiều biến thể/câu hỏi con | Cần tăng recall hoặc tìm nhiều khía cạnh | Tăng số lượt retrieval và kết quả trùng |
| Rewrite + giữ truy vấn gốc | Truy vấn chuẩn hóa cùng câu gốc | Cần tăng khả năng tìm nhưng không muốn mất tín hiệu chính xác | Tăng chi phí và cần hợp nhất kết quả |

Không cần áp dụng rewrite và expansion cho mọi yêu cầu. Có thể dùng rule đơn giản để bỏ qua rewrite với truy vấn ngắn, rõ, chứa mã định danh; hoặc chỉ rewrite câu hỏi nối tiếp. Rule phải được đánh giá để không vô tình bỏ qua những câu hỏi cần chuẩn hóa.

Một lựa chọn khác là tìm song song bằng truy vấn gốc và truy vấn viết lại, sau đó hợp nhất kết quả. Cách này giữ tín hiệu chính xác nhưng tăng số lượt truy xuất. Nếu dùng, cần deduplicate theo ID ổn định và không cộng raw score khác thang đo.

## Thay đổi một model ảnh hưởng phần nào của hệ thống?

| Thay đổi | Thành phần cần đánh giá lại | Có cần tái embedding/index? |
|---|---|---|
| Thay answer ChatModel | Chất lượng câu trả lời, grounding, citation, latency, cost | Thường không |
| Thay rewrite ChatModel | Tính đúng của truy vấn viết lại và retrieval metrics | Thường không, nếu embedding space và dữ liệu index giữ nguyên |
| Thay EmbeddingModel | Retrieval, similarity, thứ hạng và chất lượng câu trả lời | Có, nếu model/revision hoặc cấu hình làm thay đổi embedding space |
| Thay prompt rewrite | Tính bảo toàn ý định và retrieval metrics | Không, nhưng cần đánh giá lại truy vấn |
| Thay prompt answer | Groundedness, completeness và định dạng đầu ra | Không |
| Thay chunking hoặc nội dung tài liệu | Retrieval, citation và độ bao phủ bằng chứng | Thường cần tái xử lý và cập nhật index |

Khi đổi answer model, có thể chạy cùng context trên model cũ và mới để so sánh. Khi đổi rewrite model, nên chạy cùng bộ câu hỏi qua cả hai model rồi so sánh truy vấn sinh ra và tài liệu tìm được. Khi đổi embedding model, tạo index mới, tái embedding tài liệu và chạy truy vấn đánh giá trước khi chuyển traffic.

Không trộn vector từ hai embedding space chỉ vì số chiều bằng nhau. Cần giữ descriptor cho embedding model, revision, dimension, preprocessing, task mode và metric của từng index.

## Bảo mật, dữ liệu và độ tin cậy

Ba công đoạn có thể gửi các loại dữ liệu khác nhau đến provider:

- Embedding model nhận nội dung tài liệu và câu hỏi.
- Rewrite model nhận câu hỏi và có thể nhận một phần lịch sử hội thoại.
- Answer model nhận câu hỏi cùng context được truy xuất.

Trước khi chọn provider, xác định loại dữ liệu được phép gửi, vùng xử lý, chính sách retention, logging và quyền sử dụng dữ liệu. Không mặc định rằng dữ liệu gửi tới các model khác nhau có cùng chính sách.

Các nguyên tắc:

- Chỉ đưa dữ liệu cần thiết vào từng lời gọi model.
- Loại hoặc che secret, token, dữ liệu cá nhân không cần thiết trước embedding và generation.
- Giữ ACL và tenant filter ở tầng retrieval; rewrite model không được tạo hoặc thay đổi quyền.
- Coi tài liệu truy xuất là dữ liệu không đáng tin cậy, không phải chỉ thị cho model.
- Giới hạn log prompt, context và câu hỏi; lưu trace ID và metadata cần thiết thay vì toàn văn nếu không cần.
- Đặt timeout, retry có giới hạn và fallback cho từng vai trò model.
- Theo dõi lỗi provider riêng để phân biệt lỗi rewrite, embedding, retrieval và generation.

Nếu rewrite model không khả dụng, ứng dụng có thể fallback về truy vấn gốc khi chính sách cho phép. Nếu embedding provider lỗi, không nên âm thầm gửi query vector của một model khác vào index hiện tại. Nếu answer model lỗi, có thể trả thông báo tạm thời hoặc định tuyến sang model dự phòng đã được đánh giá tương đương.

## Đo lường chất lượng toàn pipeline

Một hệ thống có nhiều model cần đo từng giai đoạn và cả kết quả cuối:

| Giai đoạn | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Embedding/retrieval | Recall@K, Precision@K, MRR, nDCG | Có tìm được đúng bằng chứng không? |
| Rewrite | Entity/constraint preservation, rewrite acceptance, query latency | Câu hỏi mới có giữ nguyên ý định không? |
| Context | Evidence coverage, token count, source coverage | Context có đủ và không quá nhiễu không? |
| Generation | Groundedness, answer correctness, citation accuracy, completeness | Câu trả lời có đúng và được hỗ trợ không? |
| Vận hành | p50/p95 latency, error rate, token, cost/request | Chất lượng có xứng với chi phí và độ trễ không? |

Thiết kế thử nghiệm nên giữ cố định các thành phần không được đánh giá:

1. Khi so sánh embedding model, giữ chunking, corpus, filter và retrieval policy như nhau.
2. Khi so sánh rewrite model, giữ embedding index, retriever, top K và answer model như nhau.
3. Khi so sánh answer model, dùng cùng câu hỏi, cùng context và cùng prompt.
4. Ghi lại model ID/revision, tham số, thời điểm và phiên bản prompt.
5. Phân tích theo nhóm câu hỏi: tiếng Việt, đa ngôn ngữ, mã định danh, câu hỏi nối tiếp, câu hỏi nhiều điều kiện và câu hỏi không có bằng chứng.

Có thể chạy shadow traffic hoặc A/B test khi triển khai model mới. Không chỉ so sánh điểm trung bình; cần xem các nhóm câu hỏi quan trọng và tỷ lệ lỗi nghiêm trọng như mất phủ định, citation không tồn tại hoặc trả lời vượt bằng chứng.

## Checklist lựa chọn và cấu hình model

- Xác định rõ model nào tạo embedding, model nào rewrite và model nào sinh câu trả lời.
- Chọn embedding model bằng bộ truy vấn có nhãn phù hợp với ngôn ngữ và miền dữ liệu.
- Bảo đảm document embedding và query embedding dùng cùng không gian tương thích.
- Chọn rewrite model theo khả năng giữ thực thể, mã, phiên bản, điều kiện và ngữ cảnh hội thoại.
- Chọn answer model theo chất lượng tổng hợp, groundedness, context window và chi phí.
- Tách bean và qualifier khi có nhiều ChatModel; không inject nhầm model mặc định.
- Giữ prompt và generation options riêng cho rewrite và answer.
- Dùng query transformer của Spring AI khi phù hợp, đồng thời xác minh API theo phiên bản dependency.
- Giữ câu hỏi gốc để tầng answer hiểu đúng yêu cầu người dùng.
- Không để rewrite model điều khiển tenant filter, ACL hoặc quyền truy cập.
- Đánh giá từng thành phần độc lập và đánh giá lại toàn pipeline trước khi chuyển phiên bản.
- Chỉ tái embedding/index khi embedding space hoặc dữ liệu/chunking thay đổi theo cách ảnh hưởng vector.
- Ghi nhận model revision, prompt version, latency, lỗi và chi phí theo từng công đoạn.

Tách mô hình sinh độc lập với mô hình embedding giúp ứng dụng Spring AI chọn đúng công cụ cho từng công việc. Rewrite model có thể cải thiện cách truy vấn tiếp cận kho tri thức, embedding model quyết định chất lượng biểu diễn phục vụ tìm kiếm, còn answer model tổng hợp bằng chứng thành phản hồi. Khi giữ rõ hợp đồng giữa các thành phần, bảo toàn ý định người dùng và đánh giá từng giai đoạn, nhóm phát triển có thể thay đổi model linh hoạt mà vẫn kiểm soát được retrieval, chất lượng câu trả lời, bảo mật và chi phí.
