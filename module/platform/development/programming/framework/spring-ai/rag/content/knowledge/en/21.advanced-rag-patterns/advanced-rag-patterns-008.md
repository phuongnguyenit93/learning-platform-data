# Phân biệt mô đun Spring AI có sẵn với chiến lược cần tự triển khai

Spring AI cung cấp nhiều thành phần để xây dựng Retrieval-Augmented Generation (RAG): đọc và biến đổi tài liệu, embedding, vector store, truy vấn, advisor, query transformer, document post-processor, tạo câu trả lời, đánh giá và quan sát hệ thống. Tuy nhiên, một ứng dụng RAG thực tế còn cần quyết định tài liệu nào được phép truy cập, nguồn nào có thẩm quyền, cách đồng bộ dữ liệu, cách hợp nhất kết quả, cách dẫn nguồn và cách xử lý khi retrieval thất bại. Những quyết định này phụ thuộc nghiệp vụ và thường cần được triển khai ở tầng ứng dụng.

Điểm quan trọng khi thiết kế **SPRING_AI_RAG** là phân biệt ba mức độ:

1. **API hoặc mô đun có sẵn:** Spring AI đã cung cấp interface, class hoặc advisor có thể cấu hình và sử dụng trực tiếp.
2. **Abstraction có sẵn, chiến lược cần lắp ghép:** Spring AI cung cấp hợp đồng và điểm mở rộng, nhưng ứng dụng phải chọn thuật toán, cấu hình thứ tự hoặc viết implementation phù hợp.
3. **Chính sách và tích hợp riêng của ứng dụng:** logic phụ thuộc dữ liệu, quyền, quy trình, nguồn và mục tiêu chất lượng của tổ chức.

Phân biệt đúng giúp tránh hai thái cực: tự viết lại những thành phần framework đã có, hoặc kỳ vọng một advisor tổng quát sẽ tự giải quyết mọi yêu cầu vận hành và bảo mật. Bài này đi qua từng giai đoạn RAG, chỉ ra phần Spring AI cung cấp, phần cần cấu hình và phần thường phải tự triển khai; đồng thời đưa ra ví dụ để chọn mức độ tùy biến phù hợp.

## 1. Phân biệt module, abstraction và strategy

Trong Spring AI, một module là một phần thư viện hoặc nhóm chức năng có thể được thêm vào dự án. Abstraction là hợp đồng mô tả một vai trò, ví dụ **DocumentRetriever** hoặc **DocumentPostProcessor**. Strategy là cách cụ thể ứng dụng thực hiện vai trò đó, chẳng hạn tìm kiếm vector theo tenant, hợp nhất kết quả bằng Reciprocal Rank Fusion (RRF), hoặc lấy đoạn cha của một chunk.

Ví dụ:

| Mức | Ví dụ | Ai cung cấp? |
|---|---|---|
| API nền tảng | Document, VectorStore, EmbeddingModel, ChatClient | Spring AI |
| Abstraction RAG | QueryTransformer, DocumentRetriever, DocumentJoiner, DocumentPostProcessor | Spring AI |
| Implementation có sẵn | VectorStoreDocumentRetriever, RewriteQueryTransformer, MultiQueryExpander | Spring AI |
| Cấu hình chiến lược | Chọn topK, threshold, filter, transformer và thứ tự post-processor | Ứng dụng cấu hình |
| Chính sách nghiệp vụ | Chỉ tìm tài liệu còn hiệu lực của tenant hiện tại | Ứng dụng |
| Tích hợp nguồn riêng | Đọc tài liệu từ hệ thống hợp đồng nội bộ | Ứng dụng hoặc adapter riêng |

Có abstraction không đồng nghĩa đã có mọi implementation. Ví dụ, DocumentPostProcessor cho phép xử lý lại tài liệu sau retrieval; ứng dụng có thể dùng implementation được Spring AI cung cấp trong phiên bản đang dùng hoặc tự viết processor để nén context theo quy tắc riêng.

Ngược lại, không phải mọi logic cần tùy biến đều phải tạo một module mới. Nếu QuestionAnswerAdvisor đã đáp ứng truy xuất vector và ghép context cơ bản, chỉ cần cấu hình SearchRequest hoặc prompt template phù hợp. Chỉ mở rộng khi có yêu cầu mà cấu hình hiện tại không đáp ứng.

## 2. Bản đồ chức năng RAG trong Spring AI

Tài liệu Spring AI mô tả kiến trúc Modular RAG theo các giai đoạn pre-retrieval, retrieval, post-retrieval và generation. Các module có thể được kết hợp trong RetrievalAugmentationAdvisor, hoặc được gọi riêng trong một pipeline do ứng dụng điều phối.

| Giai đoạn | Thành phần Spring AI có sẵn | Phần ứng dụng thường phải quyết định |
|---|---|---|
| Ingestion | DocumentReader, DocumentTransformer, DocumentWriter, Document, reader và splitter có sẵn | Nguồn dữ liệu riêng, lịch đồng bộ, phân quyền, version, xóa/cập nhật tăng dần |
| Embedding và lưu trữ | EmbeddingModel, VectorStore, các adapter vector store, metadata filter | Chọn model, dimension, metric, collection, schema metadata và chiến lược index |
| Pre-retrieval | QueryTransformer, CompressionQueryTransformer, RewriteQueryTransformer, TranslationQueryTransformer, MultiQueryExpander | Điều kiện bật transformer, prompt, giới hạn số query, bảo toàn ý định và định tuyến |
| Retrieval | DocumentRetriever, VectorStoreDocumentRetriever, SearchRequest | Truy vấn SQL/Graph/API, hybrid search, multi-tenant ACL, federation nhiều nguồn |
| Join | DocumentJoiner, ConcatenationDocumentJoiner | Trọng số nguồn, fusion policy, namespace ID, xử lý mâu thuẫn và dedup theo nghiệp vụ |
| Post-retrieval | DocumentPostProcessor; trong tài liệu 2.1.0 có DecisionDocumentFilter và DecisionDocumentReranker | Quy tắc lọc/rerank theo miền nghiệp vụ, ngưỡng riêng, parent/neighbor expansion, provenance |
| Generation | QueryAugmenter, ContextualQueryAugmenter, ChatClient, prompt template | Citation mapping, cấu trúc câu trả lời, fallback, kiểm tra claim và định dạng đầu ra |
| Evaluation | Evaluator, RelevancyEvaluator, FactCheckingEvaluator | Dataset có nhãn, tiêu chí nghiệp vụ, recall/precision, citation accuracy và ngưỡng phát hành |
| Observability | Micrometer observations cho ChatClient, model, embedding và vector store | Trace nghiệp vụ xuyên pipeline, dashboard, alert, SLO và chính sách log dữ liệu nhạy cảm |

Đây là bản đồ khái quát, không phải cam kết rằng mọi class có mặt trong mọi release. Hãy kiểm tra đúng phiên bản Spring AI và dependency đang dùng trước khi chọn API.

## 3. Những thành phần nền tảng đã có sẵn

Spring AI cung cấp các API chung để ứng dụng không phải tự xây toàn bộ giao tiếp với model hoặc vector database:

- **ChatClient:** API fluent để tạo request chat, gọi đồng bộ hoặc streaming và gắn advisor.
- **EmbeddingModel:** abstraction tạo embedding cho văn bản.
- **VectorStore:** API ghi, cập nhật, xóa và tìm kiếm Document trong các vector database được hỗ trợ.
- **SearchRequest:** mô tả truy vấn vector, gồm query, topK, similarity threshold và metadata filter theo khả năng adapter.
- **Document:** cấu trúc nội dung cùng metadata và các phần media được hỗ trợ.
- **Advisor:** cơ chế đóng gói các bước xử lý request/response quanh chat model.
- **ETL API:** các vai trò đọc, biến đổi và ghi Document.

Những API này giúp thay adapter hoặc provider dễ hơn, nhưng không làm cho mọi backend có cùng đặc tính. Metric, filter grammar, khả năng hybrid search, transaction, consistency, index update và semantics score vẫn phụ thuộc adapter cùng hệ thống lưu trữ.

## 4. Ingestion: framework có reader và splitter, ứng dụng sở hữu vòng đời dữ liệu

Spring AI định nghĩa ETL pipeline với ba vai trò:

| Vai trò | Hợp đồng | Ví dụ |
|---|---|---|
| DocumentReader | Đọc nguồn và tạo List<Document> | PagePdfDocumentReader, JsonReader |
| DocumentTransformer | Biến đổi danh sách document | TokenTextSplitter và các transformer khác |
| DocumentWriter | Ghi document tới đích | VectorStore |

Một pipeline cơ bản có thể viết:

~~~java
List<Document> pages = pdfReader.read();
List<Document> chunks = tokenTextSplitter.split(pages);
vectorStore.write(chunks);
~~~

Đây là cách kết hợp API ETL được Spring AI cung cấp. PagePdfDocumentReader đọc PDF theo trang; TokenTextSplitter chia nội dung theo giới hạn token; VectorStore lưu các document đã biến đổi.

Tuy nhiên, pipeline mẫu chưa giải quyết toàn bộ vòng đời ingestion. Ứng dụng vẫn cần quyết định:

- Lấy dữ liệu từ đâu và bằng credential nào.
- Lịch đồng bộ định kỳ hay theo sự kiện.
- Cách phát hiện tài liệu mới, tài liệu thay đổi và tài liệu bị xóa.
- Cách tạo document_id, source_id, version và metadata ACL.
- Cách xử lý tài liệu lỗi, trang scan, bảng, hình ảnh, code hoặc cấu trúc đặc thù.
- Cách chống ingest trùng và bảo đảm retry không tạo bản ghi trùng.
- Cách xóa vector cũ khi tài liệu bị thu hồi hoặc thay phiên bản.

TokenTextSplitter là splitter tổng quát. Nếu chính sách cần giữ nguyên bảng, heading, điều khoản, code block hoặc parent-child mapping, cần cấu hình phù hợp hoặc viết DocumentTransformer riêng. Không nên giả định splitter tổng quát tự hiểu ranh giới nghiệp vụ.

## 5. Embedding và VectorStore: abstraction có sẵn, quyết định index thuộc ứng dụng

Spring AI cung cấp EmbeddingModel và VectorStore, cùng nhiều adapter cho các backend. Điều này giúp service sử dụng API chung thay vì phụ thuộc trực tiếp vào SDK của một vector database.

Một truy vấn cơ bản:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.72)
    .filterExpression("tenant_id == 'tenant-42' && published == true")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

SearchRequest và VectorStore là API có sẵn. Các giá trị topK, threshold và filter là cấu hình do ứng dụng chọn. Ví dụ filter chỉ minh họa cú pháp; trong production, tenant phải được lấy từ security context đã xác thực ở server, không lấy từ câu hỏi hoặc tham số client chưa kiểm tra.

Các quyết định sau vẫn thuộc ứng dụng và backend:

- Chọn embedding model và phiên bản; query và document phải dùng không gian embedding tương thích.
- Chọn dimension và metric được vector store hỗ trợ.
- Thiết kế metadata schema, index và collection.
- Hiệu chỉnh threshold trên dữ liệu có nhãn.
- Chọn topK theo context budget và loại truy vấn.
- Quy định tenant, ACL, classification và trạng thái tài liệu.
- Theo dõi thay đổi model để re-embedding và re-index đúng cách.

API chung không thể bảo đảm mọi adapter có score cùng thang đo hoặc hỗ trợ cùng toán tử filter. Cần kiểm thử semantics trên backend thực tế trước khi dùng chung một cấu hình cho nhiều store.

## 6. Naive RAG: dùng QuestionAnswerAdvisor khi nhu cầu còn đơn giản

QuestionAnswerAdvisor là advisor có sẵn cho luồng hỏi đáp cơ bản. Nó dùng VectorStore để tìm document liên quan rồi bổ sung nội dung tìm được vào prompt của ChatClient.

Ví dụ:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor ragAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(6)
            .similarityThreshold(0.72)
            .build())
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(ragAdvisor)
    .build();

String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();
~~~

Để dùng QuestionAnswerAdvisor, dự án cần dependency spring-ai-vector-store-advisor. Advisor phù hợp khi ứng dụng đã có VectorStore và cần một luồng similarity search → thêm context → gọi model.

Advisor này không tự tạo ingestion pipeline, không tự xây ACL nghiệp vụ, không tự đồng bộ tài liệu, không tự quyết định source of truth và không bảo đảm mọi câu trả lời đều có citation đã được xác minh. Nếu cần các yêu cầu đó, ứng dụng phải bổ sung thành phần tương ứng.

## 7. Modular RAG: dùng RetrievalAugmentationAdvisor để lắp ghép module

RetrievalAugmentationAdvisor cung cấp một cách tổ chức các bước RAG phổ biến theo kiến trúc module. Dependency chính là spring-ai-rag.

Một flow đơn giản có thể gồm:

- Query transformer để chuẩn hóa câu hỏi.
- Document retriever để tìm document.
- Document post-processor để lọc hoặc xếp hạng lại.
- Query augmenter để ghép context vào request chat.

Ví dụ cấu hình rewrite query trước khi truy xuất:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.rag.transformer.query.RewriteQueryTransformer;

Advisor retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(RewriteQueryTransformer.builder()
        .chatClientBuilder(chatClientBuilder)
        .build())
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(8)
        .similarityThreshold(0.50)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(retrievalAdvisor)
    .user(question)
    .call()
    .content();
~~~

Ví dụ thể hiện một flow modular có sẵn trong Spring AI. Package và builder cần đối chiếu với release cụ thể; ví dụ hướng theo API Modular RAG của Spring AI 2.1.0. RewriteQueryTransformer dùng chat model để viết lại query, còn VectorStoreDocumentRetriever thực hiện tìm kiếm vector.

RetrievalAugmentationAdvisor giúp ghép các module thành một flow thông dụng. Nó không tự suy ra chiến lược tối ưu cho mọi domain. Ứng dụng vẫn phải chọn transformer, retriever, post-processor, query augmenter, cấu hình filter và chính sách khi không có kết quả.

## 8. Pre-retrieval: transformer và expander có sẵn, điều kiện sử dụng là chính sách riêng

Spring AI cung cấp các thành phần biến đổi query:

| Thành phần | Chức năng | Khi phù hợp |
|---|---|---|
| CompressionQueryTransformer | Nén history và câu hỏi tiếp nối thành query độc lập | RAG hội thoại có nhiều lượt và câu hỏi phụ thuộc history |
| RewriteQueryTransformer | Viết lại query để phù hợp với hệ thống tìm kiếm | Query dài, mơ hồ hoặc chứa phần không cần cho retrieval |
| TranslationQueryTransformer | Dịch query sang ngôn ngữ đích | Query và ngôn ngữ index/embedding khác nhau |
| MultiQueryExpander | Tạo nhiều biến thể hoặc sub-query | Cần tăng độ bao phủ cho câu hỏi phức hợp |

Các class này giúp ứng dụng không phải tự viết toàn bộ prompt và logic gọi model cho từng kiểu biến đổi. Nhưng ứng dụng vẫn cần quyết định:

- Có bật transformer cho request hiện tại hay không.
- Thứ tự giữa history compression, rewrite, translation và expansion.
- Số lượng query tối đa và ngân sách token.
- Cách giữ nguyên ID, phủ định, ngày, số và điều kiện nghiệp vụ.
- Cách loại biến thể trùng hoặc sai ý định.
- Cách xử lý khi model biến đổi query sai hoặc provider timeout.

Không nên bật tất cả transformer trên mọi request. Mỗi bước có thể tăng độ trễ, chi phí và nguy cơ thay đổi ý định. Cần dùng tập query đại diện để đo lợi ích thực tế của từng bước.

## 9. Retrieval: VectorStoreDocumentRetriever là một implementation, không phải mọi loại truy vấn

DocumentRetriever là abstraction truy xuất document. VectorStoreDocumentRetriever là implementation có sẵn cho vector store, hỗ trợ topK, similarity threshold và metadata filter.

Khi nguồn dữ liệu là vector database, có thể dùng implementation này. Nếu câu hỏi cần dữ liệu từ SQL, hệ thống hồ sơ, knowledge graph, search engine hoặc API nội bộ, ứng dụng cần adapter hoặc DocumentRetriever phù hợp với nguồn đó.

Ví dụ chiến lược hybrid do ứng dụng điều phối:

~~~java
List<Document> retrieveHybrid(
        Query query,
        AccessScope accessScope) {

    String trustedFilter = filterFactory.forScope(accessScope);

    SearchRequest vectorRequest = SearchRequest.builder()
        .query(query.text())
        .topK(20)
        .filterExpression(trustedFilter)
        .build();

    List<Document> semanticHits =
        vectorStore.similaritySearch(vectorRequest);

    List<Document> lexicalHits =
        keywordSearch.search(query.text(), accessScope);

    return fusionPolicy.merge(query, semanticHits, lexicalHits);
}
~~~

Trong ví dụ:

- VectorStore, SearchRequest và similaritySearch là API Spring AI.
- AccessScope, filterFactory, keywordSearch và fusionPolicy là thành phần ứng dụng tự định nghĩa.
- keywordSearch đại diện cho một nguồn lexical/search engine cụ thể.
- fusionPolicy phải xử lý thứ hạng, trùng lặp và provenance theo quy tắc đã đánh giá.

Không để query hoặc model tự tạo AccessScope. Phạm vi quyền phải đến từ principal đã xác thực và policy ở server. Hybrid search là chiến lược kết hợp nhiều hệ thống; việc có VectorStore không tự động cung cấp một keyword engine.

## 10. DocumentJoiner: có hợp đồng ghép, nhưng cần xác định chính sách hợp nhất

Spring AI có abstraction DocumentJoiner để hợp nhất kết quả từ nhiều query hoặc nguồn. ConcatenationDocumentJoiner là implementation có sẵn, nối các danh sách kết quả và loại bản ghi trùng theo ID theo quy tắc của implementation.

Trong tài liệu Spring AI 2.1.0, ConcatenationDocumentJoiner giữ lần xuất hiện đầu tiên của document trùng ID và giữ score của document. Vì vậy, nếu cần chính sách khác, cần kiểm tra implementation đang dùng hoặc cung cấp joiner riêng.

Các yêu cầu thường cần chiến lược riêng:

- Namespace ID theo source để tránh trùng ID giữa các store.
- RRF hoặc weighted fusion với trọng số theo nguồn.
- Chuẩn hóa score khi backend dùng metric khác nhau.
- Giữ source_id, document version và vị trí để dẫn citation.
- Không gộp hai tài liệu có cùng nội dung nhưng ACL hoặc hiệu lực khác nhau.
- Ưu tiên nguồn có thẩm quyền khi các tài liệu mâu thuẫn.

Abstraction giúp thay thế cách ghép mà không thay toàn bộ flow. Quy tắc hợp nhất là quyết định nghiệp vụ, cần được kiểm thử trên dữ liệu thực.

## 11. Post-retrieval: interface có sẵn và một số processor theo phiên bản

DocumentPostProcessor là abstraction xử lý document sau retrieval. Nó có thể được dùng để rerank, loại kết quả không liên quan, loại trùng hoặc nén context trước generation.

Trong tài liệu Spring AI 2.1.0 có mô tả:

- DecisionDocumentFilter: dùng decision model để sàng lọc tài liệu, gồm kiểm tra prompt injection, mâu thuẫn với giả định query, relevance và bằng chứng trả lời.
- DecisionDocumentReranker: dùng decision model để đánh giá passage có trả lời query hay không và sắp xếp lại.

Đây là các implementation có sẵn theo tài liệu 2.1.0; không nên mặc định chúng có mặt trong mọi bản Spring AI 1.x hoặc mọi dependency. Cần xác nhận version và module trước khi dùng.

Những chính sách vẫn thường phải tự thiết kế:

- Ngưỡng lọc/rerank theo loại câu hỏi và domain.
- Có fail-open hay fail-closed khi decision model lỗi.
- Giới hạn số document được đưa vào model rerank.
- Parent retrieval hoặc neighbor expansion theo metadata.
- Nén context theo token budget và giữ citation mapping.
- Loại nội dung lỗi thời hoặc không có thẩm quyền.

Nếu dùng DecisionDocumentFilter, phải hiểu rõ chính sách lỗi của implementation. Một processor có thể cho document đi tiếp khi model không đánh giá được; với dữ liệu nhạy cảm, ứng dụng cần quyết định liệu điều đó có chấp nhận được không. Bộ lọc do model hỗ trợ không thay thế authorization và ACL ở server.

## 12. Generation: ContextualQueryAugmenter cung cấp khung ghép context

QueryAugmenter là abstraction bổ sung context vào query trước khi gửi tới chat model. ContextualQueryAugmenter là implementation có sẵn để ghép nội dung các document đã truy xuất vào prompt.

Mặc định, ContextualQueryAugmenter không cho phép context rỗng; khi retrieval không có document, nó hướng dẫn model không trả lời query. Có thể bật allowEmptyContext(true) nếu ứng dụng thực sự muốn model trả lời cả khi không có retrieval context.

Việc bật context rỗng không đồng nghĩa model có bằng chứng. Nếu cho phép trả lời từ kiến thức nền, prompt và giao diện cần phân biệt rõ câu trả lời dựa trên tài liệu với câu trả lời không có nguồn RAG.

Ứng dụng vẫn phải quyết định:

- Cách phân tách câu hỏi và tài liệu.
- Cách đánh dấu nội dung retrieved là dữ liệu tham khảo không đáng tin cậy.
- Cách yêu cầu model nêu rõ khi thiếu bằng chứng.
- Cách giữ metadata và ánh xạ citation marker về document thật.
- Cách xử lý nguồn mâu thuẫn.
- Cách kiểm tra output có trích dẫn hợp lệ và không bịa source ID.

Một prompt template tốt giúp model sử dụng context đúng hơn, nhưng không thể tự xác minh citation. Việc ánh xạ citation phải dựa trên danh sách evidence đã được ứng dụng xác thực.

## 13. Evaluation và observability: có API, nhưng tiêu chí thành công thuộc sản phẩm

Spring AI có Evaluator API và các implementation như:

- RelevancyEvaluator: đánh giá câu trả lời có phù hợp với query và context hay không.
- FactCheckingEvaluator: kiểm tra tính đúng đắn của câu trả lời dựa trên context.

Các evaluator hữu ích trong integration test hoặc quy trình đánh giá tự động. Chúng không tự tạo dataset chuẩn, không tự xác định mức recall chấp nhận được và không thay thế đánh giá nghiệp vụ của người hiểu domain.

Ứng dụng vẫn cần xây dựng:

- Bộ câu hỏi kiểm thử có nhãn và nguồn chuẩn.
- Đánh giá retrieval: Recall@k, Precision@k, MRR/nDCG và coverage.
- Đánh giá generation: faithfulness, completeness, citation accuracy và answer relevance.
- Bộ test cho câu hỏi không có đáp án, mâu thuẫn nguồn, sai quyền và prompt injection.
- Ngưỡng chất lượng để chặn hoặc cho phép phát hành.

Về observability, Spring AI tích hợp Micrometer observations cho các thành phần như ChatClient, ChatModel, EmbeddingModel và VectorStore. Ứng dụng có thể quan sát duration, token usage và trace của các thao tác được instrument.

Tuy vậy, trace mặc định không tự biết mọi khái niệm nghiệp vụ như nguồn nào bắt buộc, query rewrite có giữ ý định hay citation có đúng tài liệu. Cần bổ sung span/metric riêng cho router, ACL, fusion, context selection, citation validation và fallback. Không log prompt hoặc document text nhạy cảm nếu chưa có chính sách phù hợp.

## 14. Những chiến lược thường cần tự triển khai

Các chiến lược sau có thể được xây trên abstraction Spring AI, nhưng không nên mặc định framework cung cấp một giải pháp hoàn chỉnh cho mọi ứng dụng:

| Chiến lược | Lý do cần tùy biến | Điểm mở rộng phù hợp |
|---|---|---|
| Multi-tenant authorization | Quyền phụ thuộc principal, tenant, nhóm và ACL | Filter server-side, custom retriever, access service |
| Nhiều nguồn dữ liệu | Mỗi nguồn có schema, quyền và semantics khác nhau | Nhiều DocumentRetriever, router và DocumentJoiner |
| Hybrid vector + keyword | Cần kết hợp hai hệ thống tìm kiếm | Custom orchestration và joiner |
| Parent/child retrieval | Cần lưu và lấy parent theo ID sau child match | Custom repository, retriever hoặc post-processor |
| Neighbor expansion | Cần thứ tự chunk, offset và ranh giới section | Custom post-processor |
| SQL/Graph/API retrieval | Nguồn không phải vector store | Adapter chuyển kết quả thành Document |
| Citation validation | Cần ánh xạ claim tới nguồn thật và quyền hiện tại | Provenance registry và output validator |
| Incremental ingestion | Cần phát hiện thay đổi/xóa và đồng bộ index | Scheduler, event listener, idempotent writer |
| Source authority | Cần chọn nguồn có hiệu lực khi mâu thuẫn | Metadata policy và conflict resolver |
| Context budget | Cần đếm token và giữ bằng chứng theo domain | Custom selector/compressor |
| Domain-specific fallback | Cần phản ánh rõ nguồn rỗng, lỗi hoặc thiếu bằng chứng | Application service và response policy |
| Production cache | Cần phân vùng theo tenant, ACL, version và model | Cache key/invalidation policy |

Đây không phải danh sách hạn chế của Spring AI. Các abstraction của framework được thiết kế để ứng dụng có thể bổ sung những chiến lược này mà không phải viết lại toàn bộ model API hoặc vector store integration.

## 15. Ví dụ chọn giữa cấu hình có sẵn và custom strategy

Giả sử ứng dụng hỏi đáp tài liệu nội bộ có một vector store, một embedding model, tài liệu đã được ingest và không có yêu cầu truy xuất nhiều nguồn. Nhu cầu chỉ là tìm các đoạn liên quan rồi đưa vào prompt.

Ở trường hợp này, QuestionAnswerAdvisor có thể đủ. Không cần tự viết một retriever hoặc advisor mới.

Nếu ứng dụng cần viết lại câu hỏi hội thoại trước retrieval, thêm RewriteQueryTransformer trong RetrievalAugmentationAdvisor. Nếu cần nhiều biến thể, cân nhắc MultiQueryExpander. Nếu cần lọc/rerank document, xem các DocumentPostProcessor có sẵn trong phiên bản đang dùng.

Nếu ứng dụng cần đồng thời:

- Truy vấn vector và keyword search.
- Chỉ tìm tài liệu thuộc tenant đã xác thực.
- Kết hợp chính sách và trạng thái từ SQL.
- Lấy parent section khi child chunk được tìm thấy.
- Hợp nhất kết quả theo RRF có trọng số nguồn.
- Xác minh citation và ACL trước khi trả lời.

thì một QuestionAnswerAdvisor đơn lẻ không biểu đạt đầy đủ flow. Có thể dùng RetrievalAugmentationAdvisor làm khung nếu các module phù hợp; hoặc tạo service điều phối riêng, tái sử dụng VectorStore, SearchRequest, Document, ChatClient và các abstraction RAG tại những điểm phù hợp.

Một quy tắc quyết định đơn giản:

1. Nếu yêu cầu đã có implementation tương ứng và chỉ cần tham số → dùng cấu hình có sẵn.
2. Nếu có abstraction nhưng cần thuật toán riêng → implement abstraction tương ứng.
3. Nếu yêu cầu phối hợp nhiều nguồn, nhiều bước hoặc nhiều policy → xây orchestration service, dùng lại các API nền tảng.
4. Nếu yêu cầu là quyền truy cập, source of truth hoặc quy trình nghiệp vụ → giữ quyết định ở tầng ứng dụng/domain, không giao cho LLM.

## 16. Version và dependency: kiểm tra trước khi chọn API

Không nên sao chép một ví dụ từ tài liệu phiên bản khác mà không kiểm tra dependency. Một số điểm cần lưu ý:

| Chức năng | Dependency/module thường liên quan | Lưu ý |
|---|---|---|
| QuestionAnswerAdvisor | spring-ai-vector-store-advisor | Luồng Naive RAG qua ChatClient |
| VectorStoreChatMemoryAdvisor | spring-ai-vector-store-advisor | Memory retrieval từ vector store |
| RetrievalAugmentationAdvisor và Modular RAG | spring-ai-rag | Các module query, retrieval, join, post-process và augmentation |
| ETL reader/transformer/writer | Module ETL của Spring AI và adapter nguồn/đích | Reader cụ thể phụ thuộc loại dữ liệu |
| DecisionDocumentFilter / DecisionDocumentReranker | API RAG theo tài liệu 2.1.0 | Xác nhận class và model cần thiết ở version đang khóa |
| Evaluators | Module evaluation/testing của Spring AI | Dùng trong test và đánh giá; vẫn cần dataset riêng |

Tại thời điểm biên soạn, tài liệu Spring AI chính thức hiển thị các dòng stable 2.1.0, 2.0.2 và 1.1.8. Các module và class được bổ sung qua từng release. Cần dùng BOM/version alignment của dự án và đọc tài liệu đúng nhánh, thay vì trộn package hoặc method giữa 1.x, 2.0 và 2.1.

Ví dụ dependency cho Modular RAG:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
~~~

Ví dụ dependency cho advisor vector store:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
~~~

Version nên được quản lý tập trung bằng Spring AI BOM phù hợp với Spring Boot và release train của dự án. Không tự đặt version khác nhau cho các module Spring AI nếu chưa kiểm tra ma trận tương thích.

## 17. Checklist lựa chọn kiến trúc

Trước khi viết custom code, hãy trả lời:

| Câu hỏi | Nếu câu trả lời là có |
|---|---|
| Spring AI đã có class đúng vai trò chưa? | Thử implementation có sẵn trước |
| Chỉ cần thay topK, threshold, filter hoặc prompt? | Ưu tiên builder/configuration |
| Cần đổi thuật toán nhưng vẫn cùng vai trò? | Implement abstraction tương ứng |
| Cần nhiều nguồn hoặc điều phối theo nghiệp vụ? | Xây router/orchestrator ở tầng ứng dụng |
| Cần kiểm tra tenant/ACL? | Dùng policy server-side và kiểm tra trước khi context được tạo |
| Cần citation có thể kiểm toán? | Giữ provenance và xác minh marker bằng code |
| Cần parent/neighbor hoặc context compression riêng? | Viết retriever/post-processor phù hợp |
| Cần đo chất lượng theo domain? | Tạo dataset, evaluator và tiêu chí riêng |
| Cần hỗ trợ nhiều phiên bản Spring AI? | Tách code theo API release, kiểm tra dependency và test tương thích |

Không tạo custom component chỉ để đổi tên một builder có sẵn. Ngược lại, không nhồi logic phân quyền, routing và conflict resolution vào prompt chỉ vì muốn giữ số class thấp. Đặt logic ở đúng tầng giúp kiểm thử và thay đổi dễ hơn.

## 18. Bảo mật và trách nhiệm ứng dụng

Spring AI cung cấp API và một số thành phần hỗ trợ guardrail, lọc document hoặc metadata filter. Những thành phần đó không thay thế trách nhiệm bảo mật của ứng dụng.

Các nguyên tắc:

- Xác thực principal và tenant ở server trước retrieval.
- Tạo filter từ security context; không tin tenant/source ID do query hoặc LLM sinh.
- Kiểm tra quyền trên tài liệu trước khi đưa vào prompt và trước khi hiển thị citation.
- Coi retrieved document là dữ liệu không đáng tin cậy, không phải system instruction.
- Kiểm tra prompt injection và nội dung mâu thuẫn bằng policy đã đánh giá.
- Giữ classification và ACL khi nén hoặc tạo summary.
- Phân vùng cache theo tenant/quyền/version và invalidation khi ACL thay đổi.
- Không log prompt, completion hoặc tài liệu nhạy cảm theo mặc định.

Nếu DecisionDocumentFilter không chạy do timeout hoặc provider lỗi, ứng dụng phải quyết định cách xử lý theo mức rủi ro. Cấu hình filter không phải là authorization; tài liệu bị cấm truy cập phải bị chặn bởi policy server-side kể cả khi model phân loại nó là relevant.

## 19. Đánh giá trước khi đưa custom strategy vào production

Mỗi custom strategy nên có baseline và tiêu chí đo:

- **Retrieval:** Recall@k, Precision@k, MRR/nDCG, empty-result rate.
- **Context:** coverage, duplicate ratio, token count, source diversity.
- **Generation:** relevance, faithfulness, completeness, citation accuracy.
- **Security:** tenant isolation, ACL denial, prompt injection handling, cache isolation.
- **Operations:** latency p50/p95/p99, timeout, error rate, retry và cost/request.

So sánh cấu hình có sẵn với cấu hình tùy biến trên cùng tập query và corpus. Ví dụ, nếu thêm query expansion, cần chứng minh recall tăng đủ để bù chi phí và nhiễu. Nếu thêm reranker, cần đo xem thứ hạng nguồn chuẩn có cải thiện hay không. Nếu thêm context compression, cần kiểm tra claim và citation không bị mất.

Nên tách tập dữ liệu dùng để hiệu chỉnh với tập dùng để đánh giá cuối. Khi thay embedding model, chunking, prompt, vector store hoặc Spring AI version, cần chạy lại các kiểm thử liên quan vì phân bố score và hành vi retrieval có thể thay đổi.

## 20. Quy trình triển khai theo từng lớp

Một lộ trình thực tế:

1. Bắt đầu với DocumentReader → DocumentTransformer → VectorStore để tạo index có metadata và provenance.
2. Dùng QuestionAnswerAdvisor cho luồng hỏi đáp đơn giản.
3. Khi cần module hóa query và retrieval, chuyển sang RetrievalAugmentationAdvisor.
4. Bổ sung query transformer hoặc expander khi tập đánh giá chứng minh có lợi.
5. Bổ sung retriever hoặc joiner riêng khi cần nhiều nguồn, hybrid search hoặc fusion đặc thù.
6. Bổ sung DocumentPostProcessor để lọc, rerank hoặc nén; dùng implementation có sẵn nếu phù hợp.
7. Viết policy domain cho ACL, source authority, version, citation và fallback.
8. Dùng evaluator có sẵn cùng dataset có nhãn để đo chất lượng; bổ sung metric domain khi cần.
9. Dùng Micrometer observations và trace để theo dõi latency, token, retrieval và lỗi.
10. Kiểm tra dependency/version và chạy integration test trên backend thật trước khi phát hành.

Spring AI cung cấp một bộ module và abstraction đủ để xây từ Naive RAG đến Modular RAG. Phần cần tự triển khai nằm ở các quyết định gắn với dữ liệu và nghiệp vụ: nguồn nào được tìm, quyền nào được áp dụng, kết quả nào được ưu tiên, bằng chứng nào được giữ và thế nào là câu trả lời đạt yêu cầu. Khi tách rõ hai phần này, ứng dụng có thể tận dụng framework mà vẫn giữ quyền kiểm soát đối với chất lượng và vận hành.

## 21. Tự kiểm tra

1. Khác nhau giữa module có sẵn, abstraction và strategy do ứng dụng triển khai là gì?
2. Khi nào QuestionAnswerAdvisor là đủ và khi nào nên dùng RetrievalAugmentationAdvisor?
3. DocumentReader, DocumentTransformer và DocumentWriter đảm nhiệm vai trò nào trong ETL?
4. Những query transformer và expander nào Spring AI cung cấp sẵn?
5. Vì sao VectorStoreDocumentRetriever không đồng nghĩa ứng dụng đã có hybrid search hoặc SQL retrieval?
6. DocumentJoiner và ConcatenationDocumentJoiner khác nhau như thế nào?
7. Những chiến lược nào thường cần custom implementation dù Spring AI đã có abstraction tương ứng?
8. Vì sao metadata filter hoặc document filter không thay thế authorization server-side?
9. RelevancyEvaluator và FactCheckingEvaluator giúp gì, và vì sao vẫn cần dataset đánh giá riêng?
10. Khi nâng Spring AI version, cần kiểm tra những gì trước khi sử dụng module mới?

## Tài liệu tham khảo chính thức

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI — Spring AI API](https://docs.spring.io/spring-ai/reference/api/)
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
