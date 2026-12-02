# HyDE như một bước tạo truy vấn trung gian tùy chỉnh

Trong RAG, câu hỏi của người dùng thường ngắn, mang dạng nghi vấn và thiếu thuật ngữ chuyên ngành. Tài liệu trong kho tri thức lại thường được viết thành đoạn mô tả, quy trình, điều khoản hoặc hướng dẫn có cấu trúc. Dù hai nội dung nói về cùng một vấn đề, embedding của câu hỏi ngắn đôi khi chưa nằm gần embedding của đoạn tài liệu có câu trả lời. Hệ thống vì thế có thể bỏ lỡ bằng chứng phù hợp.

HyDE (Hypothetical Document Embeddings) xử lý khoảng cách này bằng cách dùng một mô hình ngôn ngữ tạo ra đoạn tài liệu giả định có thể trả lời câu hỏi. Ứng dụng embedding đoạn giả định đó rồi dùng vector thu được để tìm các tài liệu thật trong vector store. Đoạn giả định đóng vai trò truy vấn trung gian; nó không phải tài liệu thật và không được dùng làm bằng chứng cho câu trả lời cuối.

Trong Spring AI, có thể triển khai HyDE như một QueryTransformer tùy chỉnh. QueryTransformer nhận Query và trả về Query mới; VectorStoreDocumentRetriever tiếp tục dùng nội dung query đã biến đổi để truy xuất Document. Cách này đặt HyDE vào giai đoạn pre-retrieval của RetrievalAugmentationAdvisor, đồng thời giữ câu hỏi ban đầu làm câu hỏi mà Chat Model cần trả lời.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích HyDE và lý do dùng đoạn tài liệu giả định làm truy vấn trung gian.
- Phân biệt hypothetical document với bằng chứng thật được truy xuất.
- Mô tả luồng tạo văn bản giả định, embedding và vector search.
- Triển khai HyDE bằng QueryTransformer tùy chỉnh trong Spring AI.
- Bảo toàn lịch sử và context của Query khi biến đổi.
- Giữ câu hỏi gốc cho bước sinh câu trả lời và citation.
- Kết hợp HyDE với truy vấn gốc, tìm kiếm từ khóa và reranking.
- Kiểm soát hallucination, chi phí, độ trễ và quyền truy cập.
- Đánh giá HyDE bằng Recall@k, MRR, nDCG và chất lượng câu trả lời.

## HyDE giải quyết vấn đề gì?

Giả sử người dùng hỏi:

~~~text
Làm thế nào để ứng dụng Spring Boot lấy lại token khi refresh token hết hạn?
~~~

Kho tri thức có thể chứa một đoạn tài liệu:

~~~text
Khi refresh token hết hạn, hệ thống xác thực từ chối yêu cầu cấp access token mới.
Client phải chuyển người dùng qua quy trình đăng nhập lại, sau đó lưu cặp token mới
và cập nhật phiên đăng nhập theo chính sách bảo mật.
~~~

Câu hỏi và đoạn tài liệu có cùng chủ đề nhưng khác cách diễn đạt. Câu hỏi là một yêu cầu ngắn; tài liệu là một đoạn mô tả quy trình với các thuật ngữ như “cấp access token”, “đăng nhập lại” và “phiên đăng nhập”. Một embedding model có thể biểu diễn hai loại văn bản này ở các vùng khác nhau trong không gian vector, khiến truy xuất bằng câu hỏi gốc chưa đủ tốt.

HyDE yêu cầu Chat Model tạo một đoạn giả định giống nội dung tài liệu có thể trả lời câu hỏi. Đoạn đó có thể diễn đạt bằng thuật ngữ gần với cách kho tri thức được viết hơn. Embedding model chuyển đoạn giả định thành vector, rồi vector store tìm các Document thật gần vector này.

### Luồng xử lý

~~~mermaid
flowchart TD
    Q["Câu hỏi gốc của người dùng"] --> G["Chat Model tạo hypothetical document"]
    G --> H["Đoạn tài liệu giả định"]
    H --> E["Embedding Model"]
    E --> V["Vector truy vấn HyDE"]
    V --> S["VectorStore similarity search"]
    S --> D["Document thật từ kho tri thức"]
    D --> P["Lọc, hợp nhất và xếp hạng"]
    P --> C["Context bằng chứng"]
    Q --> A["Chat Model trả lời câu hỏi gốc"]
    C --> A
    A --> R["Câu trả lời có căn cứ"]
~~~

Có hai luồng dữ liệu riêng:

- Luồng truy xuất dùng đoạn giả định để tạo vector tìm kiếm và lấy Document thật.
- Luồng sinh câu trả lời dùng câu hỏi gốc cùng Document thật đã truy xuất.

Không đưa đoạn giả định vào context như thể nó là một tài liệu đã được xác minh. Nếu đoạn giả định chứa một con số, tên API hoặc quy tắc sai, nội dung đó vẫn chỉ là dự đoán của mô hình.

## HyDE hoạt động như thế nào?

### Bước 1: Tạo hypothetical document

Chat Model nhận câu hỏi và một chỉ dẫn yêu cầu viết đoạn văn có thể xuất hiện trong tài liệu trả lời câu hỏi đó. Đầu ra nên có dạng đoạn mô tả tự nhiên, dùng thuật ngữ và cấu trúc phù hợp với miền tri thức.

Ví dụ với câu hỏi về refresh token, đoạn giả định có thể mô tả:

- Điều kiện refresh token còn hiệu lực.
- Cách server xác thực refresh token.
- Quy trình cấp access token mới.
- Cách xử lý khi refresh token hết hạn hoặc bị thu hồi.

Đây là các chủ đề để định hướng tìm kiếm. Mô hình có thể tạo chi tiết sai hoặc bổ sung quy tắc không có trong hệ thống thực tế.

### Bước 2: Tạo embedding của đoạn giả định

Embedding Model chuyển hypothetical document thành vector:

\[
v_h = E(h)
\]

Trong đó:

- \(h\) là đoạn tài liệu giả định do Chat Model tạo.
- \(E\) là embedding model được dùng trong pipeline.
- \(v_h\) là vector truy vấn HyDE.

Các tài liệu thật đã được embedding trong quá trình ingestion. Vector store so sánh \(v_h\) với vector của các tài liệu đó theo metric mà index hỗ trợ, chẳng hạn cosine similarity hoặc inner product.

Embedding của hypothetical document phải nằm trong cùng không gian vector với embedding của corpus. Trong cấu hình thông thường, hãy dùng cùng embedding model và cùng quy tắc tiền xử lý cho tài liệu lúc ingestion và query lúc retrieval. Nếu model hỗ trợ chế độ riêng cho query và document, cần dùng đúng chế độ mà index đã chọn; không ghép vector từ hai encoder không tương thích chỉ vì chúng có cùng số chiều.

### Bước 3: Truy xuất tài liệu thật

Vector store tìm top-k Document có vector gần \(v_h\):

\[
D_k = TopK_{d \in C}\; Similarity(E(h), E(d))
\]

Trong đó \(C\) là tập tài liệu thật đã được lập chỉ mục. Kết quả trả về là Document từ kho tri thức, không phải hypothetical document.

### Bước 4: Dùng bằng chứng thật để sinh câu trả lời

Sau retrieval, ứng dụng có thể lọc theo similarity threshold, loại trùng, rerank và giới hạn context. Chat Model nhận câu hỏi ban đầu cùng các Document thật để tạo câu trả lời.

HyDE chỉ cải thiện cách tìm ứng viên. Nó không xác minh sự thật, không thay thế quyền truy cập dữ liệu và không bảo đảm mọi kết quả tìm được đều liên quan.

## Khi nào nên dùng HyDE?

HyDE hữu ích khi khoảng cách giữa cách người dùng hỏi và cách tài liệu diễn đạt là đáng kể:

- Câu hỏi ngắn nhưng tài liệu mô tả dài và nhiều thuật ngữ.
- Người dùng không biết từ khóa chuyên ngành trong kho tri thức.
- Câu hỏi mô tả tình huống bằng ngôn ngữ đời thường, còn tài liệu dùng ngôn ngữ kỹ thuật.
- Hệ thống chưa có đủ dữ liệu gán nhãn để huấn luyện retriever chuyên biệt.
- Truy xuất bằng query gốc có Recall@k thấp dù kho tri thức đã chứa bằng chứng.

Ví dụ, người dùng hỏi “Tại sao đơn hàng cứ quay lại bước chờ duyệt?” trong khi tài liệu dùng thuật ngữ “trạng thái pending approval”, “workflow transition” và “approval policy”. Một đoạn giả định có thể kết nối ngôn ngữ của câu hỏi với cách tài liệu mô tả quy trình.

### Trường hợp không phù hợp

| Loại truy vấn | Vấn đề khi dùng HyDE | Hướng xử lý |
| --- | --- | --- |
| Tra cứu mã chính xác như ERR-4017 | Đoạn giả định có thể bỏ hoặc biến đổi mã | Ưu tiên exact match hoặc hybrid search |
| Tìm một số tiền, ngày hoặc ID cụ thể | Mô hình có thể tạo thêm hoặc sửa con số | Giữ query gốc và dùng filter/keyword search |
| Câu hỏi rất ngắn nhưng đã đủ định danh | LLM call làm tăng độ trễ mà không cải thiện retrieval | Dùng query gốc |
| Câu hỏi chứa phủ định hoặc điều kiện chặt | Đoạn giả định có thể làm yếu hoặc đảo điều kiện | Kiểm tra bảo toàn điều kiện, kết hợp query gốc |
| Nguồn có yêu cầu độ chính xác pháp lý hoặc nghiệp vụ cao | Giả định có thể dẫn truy xuất sang chủ đề gần nhưng sai phạm vi | Dùng filter xác định, truy vấn chính xác và kiểm chứng nguồn |
| Kho tri thức không có tài liệu liên quan | HyDE không thể tạo ra bằng chứng thật chưa tồn tại | Báo không tìm thấy bằng chứng phù hợp |

HyDE không phải mặc định bắt buộc cho mọi request. Có thể định tuyến theo loại câu hỏi, độ dài, kết quả truy xuất ban đầu hoặc tín hiệu chất lượng đã đo được.

## HyDE khác gì Rewrite và Multi-Query?

Các kỹ thuật này đều thay đổi cách tìm kiếm, nhưng tạo ra đầu vào khác nhau:

| Kỹ thuật | Đầu ra trung gian | Mục tiêu |
| --- | --- | --- |
| RewriteQueryTransformer | Câu hỏi được viết lại | Làm rõ hoặc rút gọn query để tìm kiếm |
| MultiQueryExpander | Nhiều cách diễn đạt câu hỏi | Tăng độ bao phủ truy xuất từ nhiều góc nhìn |
| HyDE | Đoạn tài liệu giả định có thể trả lời câu hỏi | Đưa embedding query gần cách tài liệu thật được viết |
| TranslationQueryTransformer | Câu hỏi được dịch | Đưa query về ngôn ngữ embedding model hỗ trợ |

Rewrite thường vẫn tạo ra một query dạng câu hỏi. HyDE tạo ra một đoạn mô tả dạng tài liệu. MultiQueryExpander tạo nhiều query độc lập; HyDE cơ bản tạo một đoạn giả định cho một query.

Có thể kết hợp HyDE với query gốc hoặc tìm kiếm từ khóa. Không nên xếp Rewrite rồi HyDE một cách máy móc nếu chưa đo lợi ích: mỗi bước gọi LLM đều làm tăng latency và chi phí, còn đầu ra của bước trước có thể làm sai lệch bước sau.

## Triển khai HyDE như QueryTransformer tùy chỉnh

Spring AI cung cấp interface QueryTransformer trong package:

~~~java
org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer
~~~

Interface này biến đổi một Query thành Query khác thông qua phương thức transform. Spring AI có các transformer dựng sẵn như CompressionQueryTransformer, RewriteQueryTransformer và TranslationQueryTransformer. HyDE có thể được triển khai như một transformer tùy chỉnh bằng cách dùng ChatClient tạo hypothetical document rồi đặt văn bản đó vào Query trả về.

### Cài đặt lớp HydeQueryTransformer

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

public final class HydeQueryTransformer implements QueryTransformer {

    private final ChatClient chatClient;

    public HydeQueryTransformer(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public Query transform(Query query) {
        String hypotheticalDocument = chatClient.prompt()
            .system("""
                Write one concise hypothetical passage that could appear
                in a technical knowledge base and answer the user's question.
                Use relevant domain terminology and explanatory prose.
                Do not add citations, URLs, document identifiers or references.
                Do not claim that the passage is verified source material.
                Preserve important entities, negations and constraints
                from the question.
                Return only the passage.
                """)
            .user(query.text())
            .call()
            .content();

        if (hypotheticalDocument == null
                || hypotheticalDocument.isBlank()) {
            return query;
        }

        return new Query(
            hypotheticalDocument.trim(),
            query.history(),
            query.context()
        );
    }
}
~~~

Ví dụ dùng API Query dạng record với các thành phần text, history và context. Constructor ba tham số giúp giữ lịch sử và context hiện có khi thay nội dung text. Nếu phiên bản Spring AI trong dự án có API khác, hãy đối chiếu Javadoc của đúng phiên bản trước khi triển khai.

Đầu ra hypotheticalDocument chỉ thay text của Query cho giai đoạn retrieval. history và context được giữ nguyên. Điều này quan trọng vì context có thể chứa filter expression theo request; không được để mô hình tạo hoặc thay đổi filter, tenant hay phạm vi phân quyền.

Ví dụ trên gửi query.text() trực tiếp và phù hợp với câu hỏi độc lập. Với câu hỏi tiếp nối, có thể tạo nội dung đầu vào từ một phần lịch sử đã chọn. Trong phương thức transform, thay lời gọi user(query.text()) bằng user(buildHydeInput(query)):

~~~java
String buildHydeInput(Query query) {
    String relevantHistory = formatRelevantHistory(query.history());

    return """
        Relevant conversation history:
        %s

        Current user question:
        %s
        """.formatted(relevantHistory, query.text());
}
~~~

formatRelevantHistory là helper của ứng dụng, chỉ chọn những lượt cần thiết và giới hạn token. Không đưa toàn bộ lịch sử vào prompt nếu có thể chứa thông tin không liên quan hoặc dữ liệu người dùng không cần thiết.

### Tạo ChatClient cho HyDE

Nên dùng ChatClient riêng cho bước tạo hypothetical document để kiểm soát prompt, timeout, giới hạn token và chi phí. Query transformation thường cần đầu ra ổn định; tài liệu Spring AI khuyến nghị cấu hình temperature thấp, ví dụ 0.0, cho ChatClient.Builder dùng trong query transformation.

Ví dụ cấu hình khái quát:

~~~java
ChatClient hydeChatClient = ChatClient.builder(chatModel)
    .build();

QueryTransformer hydeTransformer =
    new HydeQueryTransformer(hydeChatClient);
~~~

Chat Model được cấu hình ở tầng provider với temperature thấp, giới hạn output token và timeout phù hợp. Cú pháp cấu hình model options phụ thuộc provider và phiên bản Spring AI. Không nên dùng một model lớn và đắt cho mọi query nếu một model nhỏ hơn có thể tạo đoạn giả định đủ tốt.

### Giữ lịch sử khi tạo đoạn giả định

Nếu câu hỏi là câu tiếp nối như “Còn khi refresh token bị thu hồi thì sao?”, chỉ dùng query.text() có thể thiếu ngữ cảnh. Khi đó, transformer có thể đưa các lượt hội thoại liên quan trong query.history() vào prompt để tạo hypothetical document chính xác hơn.

Nên giới hạn lịch sử theo token và chọn lượt có liên quan. Không gửi toàn bộ hội thoại dài nếu phần lớn nội dung không ảnh hưởng đến câu hỏi. Khi trả Query mới, tiếp tục giữ query.history() và query.context() như ví dụ trên.

### Xử lý lỗi và fallback

Nếu Chat Model timeout, trả đầu ra rỗng hoặc lỗi định dạng, ứng dụng có thể dùng lại Query gốc để retrieval tiếp tục. Chính sách fallback cần ghi nhận:

- Số lần HyDE được gọi.
- Tỷ lệ timeout và đầu ra rỗng.
- Tỷ lệ fallback về query gốc.
- Thời gian tạo hypothetical document.
- Chất lượng retrieval của request có và không có HyDE.

Không nên nuốt mọi lỗi một cách im lặng. Với lỗi xác thực hoặc cấu hình provider, cần phát hiện và cảnh báo; với lỗi tạm thời, fallback chỉ nên thực hiện khi query gốc hợp lệ và còn thời gian xử lý.

## Kết nối với RetrievalAugmentationAdvisor

Sau khi có QueryTransformer tùy chỉnh, có thể đăng ký nó trong RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(hydeTransformer)
    .documentRetriever(documentRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
~~~

Đây là cách tích hợp theo modular RAG của Spring AI. QueryTransformer chạy ở giai đoạn pre-retrieval; DocumentRetriever nhận Query đã biến đổi để lấy Document. Nội dung user gửi vào ChatClient vẫn là câu hỏi ban đầu, còn context được bổ sung từ các Document thật.

VectorStoreDocumentRetriever dùng nội dung query để thực hiện tìm kiếm ngữ nghĩa, hỗ trợ top-k, similarity threshold và metadata filter. Do đó, khi QueryTransformer trả về hypothetical document, vector store sẽ dùng văn bản đó làm đầu vào tìm kiếm theo cấu hình embedding của VectorStore.

### Bảo toàn metadata filter

Spring AI Query có context map. VectorStoreDocumentRetriever cho phép truyền filter expression theo từng request thông qua context key FILTER_EXPRESSION. Vì vậy, transformer phải giữ query.context() khi tạo Query mới.

Ví dụ Query có filter:

~~~java
Query query = Query.builder()
    .text(question)
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "tenant == 'tenant-a' && visibility == 'INTERNAL'"
    ))
    .build();
~~~

Filter thực tế phải được tạo từ security context đã xác thực và quy tắc server-side. Chuỗi trong ví dụ chỉ minh họa cú pháp. Không nhận tenant hoặc điều kiện quyền từ hypothetical document hay từ nội dung do LLM tạo.

Nếu dùng advisor parameters hoặc filter expression động ở retriever, cần xác minh cách truyền context theo phiên bản Spring AI. Dù chọn cách nào, filter quyền phải được áp dụng cho truy vấn vector store sau khi HyDE biến đổi query.

## Bảo toàn câu hỏi gốc trong bước sinh câu trả lời

Một lỗi thiết kế là dùng hypothetical document làm câu hỏi cuối cùng cho Chat Model. Điều này có thể khiến mô hình trả lời chính đoạn giả định, kể cả khi nó chứa chi tiết sai.

Hãy duy trì hai giá trị:

| Giá trị | Dùng ở đâu | Có phải bằng chứng không? |
| --- | --- | --- |
| Original question | Prompt sinh câu trả lời và xác định ý định người dùng | Là yêu cầu của người dùng, không phải bằng chứng |
| Hypothetical document | Tạo embedding truy vấn cho retrieval | Không |
| Retrieved Documents | Context cho Chat Model và nguồn dẫn chứng | Có, sau khi kiểm tra nguồn và quyền |

Khi tích hợp qua RetrievalAugmentationAdvisor, ứng dụng gọi ChatClient với user(question) như bình thường. Transformer chỉ thay Query mà retriever nhận. Không thay thế nội dung câu hỏi gốc trong lời nhắc sinh câu trả lời.

Nếu tự xây pipeline, hãy lưu originalQuestion riêng và chỉ truyền hypotheticalDocument vào hàm truy xuất. Sau khi nhận Document thật, tạo prompt từ originalQuestion và các Document đã xác minh.

## Kết hợp HyDE với query gốc

HyDE có thể làm mất mã định danh, số liệu, phủ định hoặc ràng buộc cụ thể. Một chiến lược vững hơn là chạy song song:

1. Dense retrieval với query gốc.
2. Dense retrieval với hypothetical document.
3. Keyword hoặc exact search với query gốc nếu câu hỏi có mã hoặc tên chính xác.
4. Hợp nhất kết quả, loại trùng và rerank.

Ví dụ, câu hỏi “Lỗi AUTH-403 xảy ra sau khi refresh token hết hạn” chứa mã lỗi AUTH-403. Hypothetical document có thể tập trung vào quy trình refresh token và bỏ mất mã lỗi. Tìm kiếm bằng query gốc hoặc keyword search giúp giữ kết quả chứa mã chính xác.

### Hợp nhất kết quả

Khi có nhiều danh sách Document, có thể dùng DocumentJoiner để hợp nhất. Reciprocal Rank Fusion (RRF) là một cách kết hợp thứ hạng mà không cần giả định score của các retriever nằm trên cùng thang đo.

Điểm RRF thường có dạng:

\[
RRF(d) = \sum_{r \in R} \frac{1}{k_0 + rank_r(d)}
\]

Trong đó:

- \(R\) là tập danh sách kết quả từ các nhánh truy xuất.
- \(rank_r(d)\) là thứ hạng của Document d trong danh sách r.
- \(k_0\) là hằng số làm giảm ảnh hưởng của các thứ hạng thấp.

Sau hợp nhất, loại Document trùng theo ID hoặc content hash, giữ provenance của từng nguồn và có thể rerank lại theo original question. Không nên so sánh trực tiếp cosine score từ các embedding model hoặc các nguồn có metric khác nhau nếu chưa chuẩn hóa.

### Nhiều hypothetical documents

Một biến thể nâng cao là tạo nhiều đoạn giả định từ các góc nhìn khác nhau. Có thể:

- Tạo nhiều hypothetical documents độc lập.
- Embed và truy xuất từng đoạn riêng.
- Hợp nhất danh sách Document bằng RRF hoặc DocumentJoiner.
- Rerank theo câu hỏi gốc.

Trong nghiên cứu HyDE, nhiều hypothetical documents có thể được embed rồi kết hợp vector. Nếu muốn tính trung bình vector, ứng dụng phải dùng embedding vector và API tìm kiếm vector phù hợp; chỉ nối nhiều đoạn thành một chuỗi rồi embed không tương đương với trung bình các vector riêng.

Với \(m\) giả thuyết, một cách kết hợp là:

\[
v_{hyde} = normalize\left(\frac{1}{m}\sum_{i=1}^{m} E(h_i)\right)
\]

Đây là chiến lược kết hợp vector, không phải hành vi mặc định của QueryTransformer. Cần kiểm tra metric, chuẩn hóa vector và API tìm kiếm vector của backend trước khi áp dụng.

QueryTransformer cơ bản trả về một Query nên phù hợp với một hypothetical document. Để chạy nhiều giả thuyết song song, cần một lớp điều phối hoặc retriever tùy chỉnh; không nên giả định đăng ký nhiều QueryTransformer trong advisor sẽ tự tạo các nhánh độc lập. Các transformer được xếp theo chuỗi biến đổi Query.

## Kiểm soát hallucination và query drift

Hypothetical document được tạo ra mà không có bằng chứng truy xuất. Vì thế, nó có thể chứa:

- Tên class, API hoặc thuật ngữ không tồn tại.
- Phiên bản framework sai.
- Con số, ngưỡng hoặc thời hạn do mô hình tự suy đoán.
- Quan hệ nhân quả hoặc quy tắc nghiệp vụ không có trong tài liệu.
- Một cách diễn giải lệch khỏi ý định ban đầu.

Các biện pháp giảm rủi ro:

1. Yêu cầu đoạn giả định ngắn và tập trung vào chủ đề.
2. Giữ nguyên mã định danh, phủ định, số liệu và điều kiện trong câu hỏi.
3. Không yêu cầu mô hình thêm URL, citation hoặc nguồn tham khảo.
4. Giới hạn output token và thời gian tạo.
5. Giữ query gốc làm nhánh retrieval dự phòng.
6. Dùng metadata filter được tạo từ server.
7. Chỉ dùng Document thật làm context và bằng chứng.
8. Rerank kết quả theo câu hỏi gốc, không chỉ theo hypothetical document.

Không nên tin rằng embedding model luôn lọc bỏ mọi chi tiết sai trong hypothetical document. Dense embedding có thể làm giảm ảnh hưởng của một số chi tiết, nhưng cũng có thể đưa hệ thống đến vùng vector sai nếu đoạn giả định bị lệch chủ đề.

## Ngân sách độ trễ và chi phí

So với retrieval bằng query gốc, HyDE thường thêm ít nhất một lần gọi Chat Model trước khi vector search. Tổng thời gian có thể mô tả:

~~~text
T_total =
  T_hypothesis_generation
  + T_query_embedding
  + T_vector_search
  + T_post_processing
  + T_answer_generation
~~~

Trong đó query embedding có thể nằm bên trong lời gọi VectorStoreDocumentRetriever, tùy cách tích hợp.

Chi phí bổ sung phụ thuộc độ dài prompt, độ dài hypothetical document, model sinh và số lần tạo giả thuyết. Nếu tạo nhiều giả thuyết hoặc chạy thêm query gốc, số lượt retrieval và xử lý hợp nhất cũng tăng.

Để kiểm soát:

- Chỉ bật HyDE cho nhóm query mà retrieval gốc có chất lượng thấp.
- Dùng Chat Model nhỏ hơn nếu chất lượng hypothetical document đủ tốt.
- Giới hạn độ dài đầu ra.
- Đặt timeout riêng và fallback về query gốc.
- Cache kết quả tạo giả thuyết cho query giống nhau khi quyền, dữ liệu và cấu hình không đổi.
- Theo dõi p50, p95, p99 latency và chi phí theo request.
- Giới hạn số nhánh retrieval nếu dùng nhiều giả thuyết.

Cache phải xét tenant, quyền truy cập, phiên bản prompt, model và ngữ cảnh hội thoại. Không dùng một hypothetical document cache chung cho người dùng có quyền hoặc phạm vi dữ liệu khác nhau nếu đầu vào tạo giả thuyết có chứa ngữ cảnh riêng.

## Đánh giá HyDE

Không thể kết luận HyDE tốt hơn chỉ vì nó tạo ra đoạn văn dài và có vẻ chuyên nghiệp. Cần so sánh retrieval và câu trả lời trên cùng một tập câu hỏi có bằng chứng liên quan đã biết.

Thiết lập tối thiểu ba nhánh:

| Nhánh | Cách truy xuất |
| --- | --- |
| Baseline | Query gốc |
| HyDE | Hypothetical document |
| Hybrid | Query gốc + HyDE, hợp nhất kết quả |

Nếu có keyword search, có thể thêm nhánh hybrid dense + lexical.

### Chỉ số retrieval

| Chỉ số | Ý nghĩa |
| --- | --- |
| Recall@k | Tỷ lệ tài liệu liên quan xuất hiện trong top-k |
| Precision@k | Tỷ lệ tài liệu trong top-k thực sự liên quan |
| MRR | Vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Chất lượng thứ hạng có xét mức độ liên quan |
| Duplicate rate | Tỷ lệ kết quả trùng lặp sau khi hợp nhất |
| Filter correctness | Tỷ lệ kết quả tuân thủ đúng metadata filter và phạm vi quyền |

### Chỉ số câu trả lời và vận hành

- Faithfulness: câu trả lời có được các Document thật hỗ trợ không?
- Answer relevance: câu trả lời có đáp ứng câu hỏi gốc không?
- Citation correctness: citation có trỏ đúng Document và vị trí không?
- Hallucination rate: có chi tiết nào chỉ xuất hiện trong hypothetical document nhưng không có trong nguồn thật không?
- Generation latency: thời gian tạo hypothetical document.
- End-to-end latency: thời gian từ nhận câu hỏi đến câu trả lời.
- Fallback rate: tỷ lệ request quay về query gốc.
- Cost per request: chi phí sinh giả thuyết, embedding, retrieval và generation.

Nên đánh giá riêng theo loại truy vấn: câu hỏi khái niệm, mã lỗi, câu hỏi có số liệu, câu hỏi quy trình và câu hỏi nhiều điều kiện. HyDE có thể cải thiện một nhóm nhưng làm giảm chất lượng nhóm khác.

## Ví dụ so sánh trước và sau HyDE

Giả sử kho tri thức có tài liệu mô tả quy trình xử lý token:

~~~text
Khi refresh token bị thu hồi, authorization server từ chối yêu cầu cấp token.
Ứng dụng xóa token cũ khỏi bộ nhớ an toàn và yêu cầu người dùng xác thực lại.
~~~

Query gốc:

~~~text
App báo đăng nhập lại dù tôi vẫn còn phiên, vì sao?
~~~

Hypothetical document có thể là:

~~~text
Ứng dụng cần kiểm tra trạng thái refresh token trước khi xin access token mới.
Nếu refresh token đã hết hạn hoặc bị thu hồi, authorization server từ chối cấp token.
Client phải xóa thông tin xác thực cũ và chuyển người dùng qua luồng đăng nhập lại.
~~~

Đoạn giả định chứa các thuật ngữ gần tài liệu thật như refresh token, access token, authorization server và đăng nhập lại. Vector store có thể tìm được tài liệu phù hợp hơn query gốc.

Tuy nhiên, giả sử hypothetical document nói thêm “refresh token hết hạn sau 30 ngày” nhưng tài liệu thật không quy định thời hạn này. Con số 30 ngày không được đưa vào câu trả lời. Chỉ Document thật có nội dung xác nhận mới được dùng làm bằng chứng.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng hypothetical document làm context trả lời | Mô hình có thể trình bày giả định như sự thật | Chỉ đưa Document thật vào context |
| Không giữ câu hỏi gốc | Câu trả lời lệch khỏi ý định ban đầu | Giữ original question riêng trong prompt sinh |
| Bỏ query gốc hoàn toàn | Mất mã, số liệu và điều kiện cụ thể | Kết hợp nhánh query gốc hoặc keyword search |
| Không giữ Query.context | Mất filter theo tenant hoặc quyền | Trả Query mới với context gốc |
| Để LLM tạo filter metadata | Có thể truy xuất vượt phạm vi được phép | Tạo filter từ server-side security context |
| Tạo đoạn giả định quá dài | Tăng chi phí và làm vector lệch chủ đề | Giới hạn output và giữ đoạn tập trung |
| Tạo nhiều giả thuyết không giới hạn | Tăng latency và số lượt retrieval | Đặt quota và concurrency limit |
| Coi HyDE luôn cải thiện recall | Có thể tăng query drift và giảm precision | Đánh giá A/B theo nhóm truy vấn |
| Dùng embedding model khác không tương thích | Vector không cùng không gian biểu diễn | Dùng encoder tương thích với index tài liệu |
| Không đo fallback hoặc timeout | Không biết HyDE có hoạt động ổn định không | Ghi metric riêng cho bước tạo giả thuyết |

## Checklist triển khai

- [ ] HyDE được triển khai như QueryTransformer tùy chỉnh hoặc một bước pre-retrieval tương đương.
- [ ] Prompt yêu cầu đoạn tài liệu giả định ngắn và đúng chủ đề.
- [ ] Output token, temperature và timeout được cấu hình.
- [ ] Query mới giữ nguyên history và context.
- [ ] Metadata filter và quyền truy cập do server kiểm soát.
- [ ] Hypothetical document chỉ dùng để tạo embedding truy vấn.
- [ ] Chỉ Document thật được đưa vào context trả lời.
- [ ] Original question được giữ cho bước sinh câu trả lời.
- [ ] Có fallback về query gốc khi generation lỗi hoặc rỗng.
- [ ] Embedding model tương thích với vector của corpus.
- [ ] Có nhánh query gốc cho mã, số liệu và từ khóa chính xác.
- [ ] Có giới hạn số giả thuyết và số lượt retrieval.
- [ ] Đánh giá Recall@k, MRR, nDCG, faithfulness và citation correctness.
- [ ] Theo dõi latency, cost, timeout và fallback rate.

## Ghi nhớ

HyDE tạo một đoạn tài liệu giả định từ câu hỏi, embed đoạn đó và dùng vector làm truy vấn tìm kiếm trong kho tài liệu thật. Nó giúp thu hẹp khoảng cách giữa câu hỏi ngắn và cách tài liệu được viết. Đoạn giả định có thể chứa thông tin sai, vì vậy chỉ được dùng để tạo vector truy vấn, không được coi là bằng chứng hay đưa thẳng vào context trả lời.

Trong Spring AI, có thể triển khai HyDE bằng QueryTransformer tùy chỉnh và đăng ký trong RetrievalAugmentationAdvisor. Khi tạo Query mới, giữ history và context để không mất filter; giữ câu hỏi gốc cho Chat Model; chỉ dùng Document thật sau retrieval làm bằng chứng. Hãy so sánh query gốc, HyDE và hybrid trên tập đánh giá thực tế để xác định nhóm truy vấn được lợi, đồng thời kiểm soát chi phí, độ trễ và query drift.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API: QueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI API: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Gao et al. (2022), Precise Zero-Shot Dense Retrieval without Relevance Labels](https://arxiv.org/abs/2212.10496)
