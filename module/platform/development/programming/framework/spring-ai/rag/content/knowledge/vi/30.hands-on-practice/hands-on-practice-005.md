# Kết hợp rewrite, multi-query và reranker rồi đo tác động

Một truy vấn RAG có thể chứa nhiều câu chuyện phụ, từ viết tắt, tên gọi không thống nhất hoặc cách mô tả khác với ngôn ngữ trong tài liệu. Vector search chỉ nhìn thấy biểu diễn embedding của truy vấn và các đoạn tài liệu. Vì vậy, một câu hỏi dài dòng có thể không tìm được đoạn đúng dù knowledge base đã có thông tin cần thiết.

Bài thực hành này xây dựng pipeline nâng cao theo ba bước. **Rewrite** làm rõ câu hỏi để phục vụ tìm kiếm. **Multi-query** tạo nhiều cách diễn đạt để mở rộng vùng ứng viên. **Reranker** đánh giá từng ứng viên theo câu hỏi và sắp xếp lại theo mức độ có thể trả lời. Sau đó, chúng ta đo riêng tác động của từng bước bằng tập câu hỏi có đáp án tài liệu chuẩn.

Bài học thuộc module SPRING_AI_RAG, nơi pipeline kết hợp nạp tài liệu, embedding, vector store, retrieval, bổ sung ngữ cảnh và đánh giá câu trả lời. Kết quả cần chứng minh được chất lượng tăng ở đâu, chi phí và độ trễ tăng bao nhiêu, và cấu hình nào phù hợp với workload.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Chuẩn bị corpus nhỏ và tập truy vấn có gold document IDs.
- Thiết lập baseline retrieval bằng một câu hỏi gốc.
- Dùng `RewriteQueryTransformer` để chuẩn hóa câu hỏi trước retrieval.
- Dùng `MultiQueryExpander` để sinh nhiều biến thể ngữ nghĩa.
- Hợp nhất kết quả retrieval và loại trùng theo document ID.
- Dùng `DecisionDocumentReranker` hoặc `DocumentPostProcessor` tương đương để xếp hạng lại.
- Kết hợp các thành phần trong `RetrievalAugmentationAdvisor` của Spring AI.
- Đo Recall@k, Precision@k, MRR, nDCG, chất lượng câu trả lời, latency và chi phí.
- Thực hiện ablation để biết thành phần nào tạo ra cải thiện.
- Chọn cấu hình dựa trên dữ liệu và SLA.

Pipeline mục tiêu:

~~~mermaid
flowchart TD
    A["Câu hỏi gốc"] --> B["RewriteQueryTransformer"]
    B --> C["MultiQueryExpander"]
    C --> D["Nhiều truy vấn"]
    D --> E["VectorStoreDocumentRetriever"]
    E --> F["DocumentJoiner"]
    F --> G["Candidate documents"]
    G --> H["DecisionDocumentReranker"]
    H --> I["Top documents"]
    I --> J["ContextualQueryAugmenter"]
    J --> K["Chat model tạo câu trả lời"]
    K --> L["Đánh giá chất lượng và chi phí"]
~~~

Rewrite và multi-query hoạt động trước retrieval. Reranker hoạt động sau khi đã có danh sách ứng viên. Ba thành phần giải quyết ba vấn đề khác nhau; không nên gộp kết quả đánh giá của chúng thành một con số duy nhất.

## 2. Kịch bản và dữ liệu thử nghiệm

Ta xây dựng knowledge base hỗ trợ kỹ thuật cho một ứng dụng RAG. Người dùng thường mô tả vấn đề theo ngôn ngữ tự nhiên, trong khi tài liệu dùng thuật ngữ kỹ thuật.

Tạo các tài liệu synthetic sau. Mỗi tài liệu cần có ID ổn định để đánh giá retrieval.

| ID | Chủ đề | Nội dung chính |
|---|---|---|
| D001 | Query rewriting | Viết lại câu hỏi dài, bỏ phần dẫn chuyện nhưng giữ tên riêng, mã, ngày và điều kiện |
| D002 | Multi-query | Sinh các cách diễn đạt khác nhau để tìm cùng một ý, giữ câu hỏi đầu vào trong danh sách mặc định |
| D003 | Vector retrieval | topK, similarity threshold và metadata filter |
| D004 | Reranking | Xếp hạng ứng viên theo khả năng chứa bằng chứng trả lời, không chỉ theo độ gần embedding |
| D005 | Retrieval evaluation | Recall@k, Precision@k, MRR, nDCG và gold document set |
| D006 | Latency và cost | Số lần gọi rewrite, expansion, embedding, reranker và generation |
| D007 | Tenant filter | Gắn tenant metadata khi ingest và áp filter lấy từ identity server-side khi query |
| D008 | Source citation | Lưu source ID, tiêu đề, trang và chunk ID để trích dẫn |

Ví dụ tạo Document trong Spring AI:

~~~java
static Document doc(String id, String text, String topic) {
    return Document.builder()
        .id(id)
        .text(text)
        .metadata(Map.of(
            "doc_id", id,
            "topic", topic,
            "tenant", "training"
        ))
        .build();
}

List<Document> corpus = List.of(
    doc("D001",
        "Query rewriting chuyển câu hỏi dài hoặc mơ hồ thành câu tìm kiếm rõ ràng. "
        + "Transformer cần giữ nguyên mã, tên riêng, ngày tháng, điều kiện phủ định "
        + "và các ràng buộc của người hỏi.",
        "query-rewrite"),
    doc("D002",
        "Multi-query expansion tạo nhiều cách diễn đạt có góc nhìn khác nhau. "
        + "Các truy vấn cùng tìm một ý nhưng có thể dùng từ đồng nghĩa, thuật ngữ "
        + "chuyên ngành hoặc cách mô tả theo triệu chứng.",
        "multi-query"),
    doc("D003",
        "Vector retrieval dùng embedding để tìm các chunk gần truy vấn. topK giới hạn "
        + "số ứng viên, similarity threshold lọc theo điểm, metadata filter giới hạn "
        + "phạm vi tài liệu được phép tìm.",
        "retrieval"),
    doc("D004",
        "Reranker nhận câu hỏi và từng passage, đánh giá passage có chứa bằng chứng "
        + "để trả lời hay không, rồi sắp xếp ứng viên. Đoạn cùng chủ đề nhưng không "
        + "có thông tin trả lời có thể bị đẩy xuống.",
        "reranking"),
    doc("D005",
        "Recall@k đo tỷ lệ tài liệu liên quan xuất hiện trong top k. Precision@k đo "
        + "tỷ lệ tài liệu liên quan trong top k. MRR đo vị trí tài liệu liên quan đầu "
        + "tiên. nDCG đánh giá thứ tự xếp hạng với mức độ liên quan.",
        "evaluation"),
    doc("D006",
        "Rewrite và expansion thêm các lần gọi chat model. Multi-query tạo nhiều "
        + "lượt embedding và retrieval. Reranker thường gọi decision model cho từng "
        + "ứng viên, vì vậy số ứng viên và concurrency ảnh hưởng latency, token và cost.",
        "cost"),
    doc("D007",
        "Tài liệu phải được gắn tenant metadata khi ingest. Khi query, ứng dụng lấy "
        + "tenant từ identity đã xác minh phía server và áp filter ở retriever. Không "
        + "dùng tenant do client tự gửi làm quyền truy cập.",
        "tenant-security"),
    doc("D008",
        "Citation cần giữ source ID, tiêu đề, trang và chunk ID. Khi tạo câu trả lời, "
        + "chỉ dẫn nguồn đã có trong retrieved context và xác minh citation trỏ về "
        + "tài liệu thật.",
        "citations")
);

vectorStore.add(corpus);
~~~

Đoạn code dùng một tenant training để minh họa. Trong ứng dụng thật, metadata tenant và filter phải được lấy từ danh tính đã xác minh ở server. Không dùng dữ liệu thật của khách hàng trong bộ benchmark công khai.

### Tập câu hỏi có gold documents

Bắt đầu với tám câu hỏi sau. Với mỗi câu, ghi tập ID tài liệu đủ liên quan để trả lời. Một câu có thể có nhiều gold documents.

| Query ID | Câu hỏi gốc | Gold document IDs |
|---|---|---|
| Q01 | Mình đã nạp tài liệu rồi mà hỏi dài dòng một chút là kết quả cứ lạc đề. Có cách nào làm rõ câu tìm kiếm và tìm theo nhiều cách diễn đạt không? | D001, D002 |
| Q02 | Rewrite với multi-query có phải cùng một kỹ thuật không, nên đặt chúng ở bước nào? | D001, D002 |
| Q03 | Nếu vector search lấy 10 đoạn thì làm sao chọn 5 đoạn thật sự trả lời được câu hỏi? | D003, D004 |
| Q04 | Làm sao biết top 5 có tìm được đúng tài liệu, thay vì chỉ thấy vài đoạn gần chủ đề? | D005 |
| Q05 | Thêm rewrite, sinh nhiều query và rerank thì chi phí tăng ở những lần gọi nào? | D006 |
| Q06 | Người dùng tenant A tìm kiếm thì làm sao tránh lấy chunk của tenant B? | D007 |
| Q07 | Làm thế nào để câu trả lời dẫn lại đúng tài liệu và số trang đã truy xuất? | D008 |
| Q08 | Tài liệu có cùng chủ đề nhưng không chứa câu trả lời thì xử lý ra sao? | D004, D005 |

Tám câu hỏi đủ để chạy thử pipeline, nhưng chưa đủ để kết luận cho production. Hãy mở rộng lên ít nhất 30–50 câu, bao gồm câu hỏi ngắn, câu hỏi dài, từ viết tắt, mã định danh, câu hỏi phủ định, câu hỏi nhiều ý và trường hợp không có tài liệu trả lời.

Gold set phải được người hiểu corpus xác nhận. Đừng lấy kết quả của chính pipeline đang thử làm đáp án chuẩn.

## 3. Chuẩn bị môi trường Spring AI

Ví dụ API trong bài dựa trên Spring AI 2.1.0. Cần dùng Spring AI BOM và starter tương thích với phiên bản Spring Boot của dự án.

Thêm module RAG:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
~~~

Ứng dụng cũng cần starter của chat model, embedding model và vector store đang sử dụng. Nếu muốn thử `DecisionDocumentReranker` bằng decision model Ollama, thêm starter Ollama:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
~~~

Với Ollama, cài phiên bản 0.40.4 trở lên và tải decision model mặc định:

~~~bash
ollama pull d1-omni:600m
~~~

Starter Ollama có thể tự cấu hình bean `DecisionModel`. Nếu dùng OpenAI Decision Model hoặc System One, cấu hình provider tương ứng theo Spring AI Decision Models. `DecisionDocumentReranker` cần một `DecisionModel`; một chat model thông thường không tự động thay thế interface này.

Nếu môi trường chưa có decision model, có thể thay bằng một `DocumentPostProcessor` dùng cross-encoder hoặc reranker service sẵn có. Giữ contract nhận `Query` và danh sách `Document`, trả danh sách đã sắp xếp.

## 4. Thiết lập baseline: chỉ dùng truy vấn gốc

Trước khi thêm thành phần mới, cần có baseline có thể lặp lại.

~~~java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(10)
    .build();

Query originalQuery = new Query(
    "Mình đã nạp tài liệu rồi mà hỏi dài dòng một chút "
    + "là kết quả cứ lạc đề. Có cách nào cải thiện không?"
);

List<Document> baselineDocuments =
    retriever.retrieve(originalQuery);
~~~

Lưu kết quả theo query ID:

- Danh sách document ID theo thứ tự.
- Similarity score nếu vector store trả về.
- Số lượng kết quả.
- Thời gian retrieval.
- Index version và embedding profile.
- Metadata filter đã áp dụng.

Không thay topK, threshold, embedding model, corpus hoặc filter giữa các lần thử. Nếu đổi một trong các biến này, ghi thành experiment khác.

Baseline trả lời hai câu hỏi: retrieval hiện tại tìm được bao nhiêu gold documents và tài liệu liên quan xuất hiện ở vị trí nào?

## 5. Thêm rewrite với RewriteQueryTransformer

Rewrite biến câu hỏi tự nhiên thành câu truy vấn rõ nghĩa hơn cho search engine. Ví dụ câu hỏi gốc có thể chứa lời dẫn chuyện, cảm xúc hoặc bối cảnh không cần thiết. Transformer cần giữ lại điều kiện có ý nghĩa tìm kiếm.

Cấu hình `RewriteQueryTransformer`:

~~~java
ChatClient queryChatClient =
    ChatClient.builder(queryChatModel).build();

QueryTransformer rewriteTransformer =
    RewriteQueryTransformer.builder()
        .chatClientBuilder(queryChatClient.mutate())
        .build();
~~~

Spring AI khuyến nghị dùng temperature thấp, ví dụ 0.0, cho query transformer để kết quả ổn định hơn. Cấu hình temperature theo chat model provider của ứng dụng.

Chạy rewrite:

~~~java
Query rewrittenQuery =
    rewriteTransformer.transform(originalQuery);

List<Document> rewriteDocuments =
    retriever.retrieve(rewrittenQuery);
~~~

Trong lúc thử nghiệm, quan sát query đã rewrite bằng bộ dữ liệu synthetic. Ví dụ:

~~~text
Câu hỏi gốc:
Mình đã nạp tài liệu rồi mà hỏi dài dòng một chút là kết quả cứ lạc đề.
Có cách nào cải thiện không?

Truy vấn rewrite kỳ vọng:
Cách cải thiện chất lượng vector retrieval khi truy vấn dài hoặc mơ hồ
và tài liệu liên quan không xuất hiện trong kết quả.
~~~

Không yêu cầu rewrite tự đoán nguyên nhân mà người dùng chưa cung cấp. Transformer phải bảo toàn tên riêng, mã hợp đồng, phiên bản, ngày tháng, số lượng, điều kiện phủ định và giới hạn phạm vi. Một rewrite ngắn hơn nhưng làm mất mã hoặc điều kiện có thể khiến retrieval tệ hơn.

### So sánh rewrite với câu gốc

Với từng query, lưu:

- Original query ID.
- Rewritten query text trong môi trường benchmark được phép.
- Có giữ đủ thực thể và ràng buộc hay không.
- Recall@k và MRR trước/sau rewrite.
- Rewrite latency và token usage.

Nếu production có câu hỏi nhạy cảm, không ghi raw query vào log/trace. Dùng dữ liệu synthetic cho lab, và dùng request reference cùng telemetry đã làm sạch khi vận hành.

## 6. Thêm multi-query với MultiQueryExpander

Một rewrite thường tạo ra một cách diễn đạt tốt. Multi-query tạo nhiều cách diễn đạt có góc nhìn khác nhau để tăng cơ hội tìm thấy tài liệu dùng thuật ngữ khác.

Ví dụ với câu hỏi về retrieval lạc đề, các biến thể có thể là:

- Tối ưu query embedding khi người dùng diễn đạt dài dòng.
- Cải thiện recall của vector search với câu hỏi mơ hồ.
- Chuẩn hóa truy vấn trước khi tìm kiếm tài liệu RAG.
- Vì sao semantic search trả về chunk không chứa bằng chứng trả lời?

Cấu hình:

~~~java
QueryExpander multiQueryExpander =
    MultiQueryExpander.builder()
        .chatClientBuilder(queryChatClient.mutate())
        .numberOfQueries(3)
        .build();

List<Query> expandedQueries =
    multiQueryExpander.expand(rewrittenQuery);
~~~

`MultiQueryExpander` mặc định đưa truy vấn đầu vào vào danh sách kết quả. Có thể tắt bằng `.includeOriginal(false)`. Khi đo số lượt retrieval, hãy ghi số phần tử thực tế trả về bởi phiên bản đang chạy, vì số query ảnh hưởng trực tiếp đến số lần embedding và truy vấn vector store.

Không chỉ sinh ba câu đồng nghĩa. Hãy hướng expansion bao phủ các cách dùng thuật ngữ, tên kỹ thuật, triệu chứng, cách hỏi theo mục tiêu và các khía cạnh của câu hỏi nhiều phần. Tránh biến một câu hỏi thành các sub-query không còn cùng ý định.

### Chạy retrieval cho từng query

Spring AI có thể chạy retrieval cho các query đã mở rộng song song trong `RetrievalAugmentationAdvisor`. Khi muốn xem từng nhánh trong bài đánh giá, có thể gọi retriever trực tiếp:

~~~java
DocumentRetriever multiQueryRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(3)
        .build();

Map<Query, List<List<Document>>> documentsForQuery =
    new LinkedHashMap<>();

for (Query query : expandedQueries) {
    List<Document> documents = multiQueryRetriever.retrieve(query);
    documentsForQuery.put(query, List.of(documents));
}
~~~

Retriever baseline ở phần trước lấy top 10 cho một query. Trong multi-query, giảm topK mỗi nhánh xuống 3 để tổng candidate không tăng quá nhanh; đánh giá lại giá trị này trên gold set.

`DocumentJoiner` nhận map query và kết quả theo từng nguồn retrieval. Ở lab này mỗi query chỉ có một vector retriever nên mỗi giá trị map chứa một danh sách Document.

## 7. Hợp nhất kết quả multi-query

Một tài liệu có thể xuất hiện ở nhiều nhánh. Cần hợp nhất để không đưa cùng một chunk nhiều lần vào context.

Dùng `ConcatenationDocumentJoiner`:

~~~java
DocumentJoiner documentJoiner =
    new ConcatenationDocumentJoiner();

List<Document> candidates =
    documentJoiner.join(documentsForQuery);
~~~

`ConcatenationDocumentJoiner` loại trùng theo document ID, giữ lần xuất hiện đầu tiên và giữ score của document. Đây là lựa chọn đơn giản để bắt đầu.

Điểm cần chú ý: score từ các query khác nhau có thể không được hiệu chỉnh trên cùng một phân bố. Nếu ứng dụng cần hợp nhất thứ hạng từ nhiều nhánh một cách ổn định, hãy đánh giá một `DocumentJoiner` tùy chỉnh dùng Reciprocal Rank Fusion (RRF).

Một dạng RRF thường dùng:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k_0 + rank_q(d)}
\]

Trong đó `rank_q(d)` là thứ hạng của document `d` trong kết quả của query `q`, còn `k0` là hằng số làm giảm ảnh hưởng của các vị trí đầu. Giá trị `k0` cần được thử nghiệm trên gold set. RRF hợp nhất theo thứ hạng thay vì cộng trực tiếp similarity score khác phân bố.

Spring AI cung cấp interface `DocumentJoiner` để thay thế cách join mặc định. Không giả định `ConcatenationDocumentJoiner` đang thực hiện RRF.

Ghi nhận sau bước join:

- Tổng số candidate trước khi loại trùng.
- Số document ID duy nhất.
- Số query có đóng góp kết quả.
- Số gold document tìm được.
- Rank/score của mỗi document theo từng nhánh nếu cần phân tích.

## 8. Thêm reranker

Vector search được dùng để lấy một tập ứng viên rộng. Reranker đọc câu hỏi và từng passage để xác định passage nào thực sự có thể trả lời. Một đoạn đúng chủ đề nhưng không chứa bằng chứng có thể đứng cao theo embedding score; reranker giúp giảm trường hợp này.

Với Spring AI 2.1.0, có thể dùng `DecisionDocumentReranker`:

~~~java
DocumentPostProcessor reranker =
    DecisionDocumentReranker.builder(decisionModel)
        .topK(5)
        .concurrency(4)
        .build();
~~~

Chạy trên tập candidate đã join:

~~~java
List<Document> rerankedDocuments =
    reranker.process(originalQuery, candidates);
~~~

Trong pipeline modular RAG, post-processor đánh giá theo câu hỏi người dùng gốc. Rewrite được dùng để cải thiện tìm kiếm; nó không thay đổi ý định mà câu trả lời cuối phải đáp ứng.

`DecisionDocumentReranker` đánh giá từng document bằng decision model. Nếu đưa 20 candidate vào, reranker có thể thực hiện 20 lần đánh giá, chạy đồng thời theo giới hạn concurrency. Trong lab, lấy khoảng 10 candidate và giữ top 5 để kiểm soát chi phí.

Các document không được đánh giá do timeout, lỗi hoặc refusal vẫn được giữ ở phía sau các document đã chấm điểm; chúng không bị coi như có score bằng 0. Theo dõi warning và tỷ lệ candidate không được rerank để biết kết quả có đầy đủ hay không.

### Điều chỉnh câu hỏi rerank theo domain

Câu hỏi mặc định là passage có thể trả lời query không. Với một miền nghiệp vụ cụ thể, có thể yêu cầu reranker đánh giá chặt hơn, ví dụ:

- Passage có chứa điều kiện chính sách được hỏi không?
- Passage có mô tả bước khắc phục lỗi này không?
- Passage có chứa bằng chứng cho kết luận, hay chỉ nhắc đến cùng chủ đề?

Câu hỏi rerank phải tập trung vào bằng chứng trong passage. Không yêu cầu decision model tự tìm kiến thức ngoài passage.

### Kiểm tra rerank score

`DecisionDocumentReranker` ghi điểm vào metadata theo key `DecisionDocumentReranker.SCORE_METADATA_KEY` (tên key là `decision.rerank.score` trong tài liệu). Có thể ghi document ID và score trong benchmark để phân tích thứ tự. Không log toàn bộ document content.

## 9. Kết hợp ba thành phần trong RetrievalAugmentationAdvisor

Khi đã hiểu từng stage, ghép chúng thành một advisor cho pipeline RAG.

~~~java
@Bean
Advisor advancedRagAdvisor(
        VectorStore vectorStore,
        ChatModel queryChatModel,
        DecisionModel decisionModel,
        TaskExecutor retrievalTaskExecutor) {

    ChatClient queryChatClient =
        ChatClient.builder(queryChatModel).build();

    QueryTransformer rewrite =
        RewriteQueryTransformer.builder()
            .chatClientBuilder(queryChatClient.mutate())
            .build();

    QueryExpander expander =
        MultiQueryExpander.builder()
            .chatClientBuilder(queryChatClient.mutate())
            .numberOfQueries(3)
            .build();

    DocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(3)
            .build();

    DocumentPostProcessor reranker =
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .concurrency(4)
            .build();

    return RetrievalAugmentationAdvisor.builder()
        .queryTransformers(rewrite)
        .queryExpander(expander)
        .documentRetriever(retriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .documentPostProcessors(reranker)
        .taskExecutor(retrievalTaskExecutor)
        .build();
}
~~~

Trong ví dụ, `queryChatModel` được dùng cho rewrite và expansion. Hãy cấu hình model này với temperature thấp. Model tạo câu trả lời có thể là bean khác, được dùng trong ChatClient của endpoint.

`topK(3)` là số ứng viên lấy cho mỗi query expansion. Nếu expander trả về bốn query, số candidate thô tối đa là 12 trước khi join loại trùng. `DecisionDocumentReranker.topK(5)` là số document giữ lại sau khi đánh giá và sắp xếp; nó không giới hạn số candidate được gửi đi đánh giá. Vì vậy, cần giới hạn topK của từng nhánh và theo dõi candidate count để kiểm soát decision calls.

Tạo executor có giới hạn để điều khiển các nhánh retrieval chạy song song:

~~~java
@Bean
ThreadPoolTaskExecutor retrievalTaskExecutor() {
    ThreadPoolTaskExecutor executor =
        new ThreadPoolTaskExecutor();

    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    executor.setThreadNamePrefix("rag-retrieval-");
    return executor;
}
~~~

Spring quản lý lifecycle của `ThreadPoolTaskExecutor` khi bean được khởi tạo. Các giá trị worker và queue ở trên là cấu hình lab; production phải chọn theo quota vector store, latency, số tenant và tải đồng thời.

Dùng advisor trong ChatClient:

~~~java
String answer = ChatClient.builder(answerChatModel)
    .build()
    .prompt()
    .advisors(advancedRagAdvisor)
    .user(question)
    .call()
    .content();
~~~

Mặc định, `ContextualQueryAugmenter` không cho model trả lời khi retrieved context rỗng; hành vi này giúp tránh bịa câu trả lời khi không có bằng chứng. Chỉ bật `allowEmptyContext(true)` nếu ứng dụng có policy riêng cho trường hợp đó.

Nếu retriever dùng tenant filter, filter phải lấy tenant từ security context phía server. Không lấy tenant từ câu hỏi, prompt hoặc biến client gửi lên.

## 10. Quan sát pipeline theo từng stage

Để đo tác động, cần thu thập telemetry ở từng stage. Không chỉ ghi tổng thời gian của endpoint.

| Stage | Trường nên ghi |
|---|---|
| Rewrite | Duration, token usage, outcome, rewrite version |
| Expansion | Duration, số query sinh ra, outcome |
| Retrieval | Query count, duration mỗi nhánh, candidate count |
| Join | Input count, unique document count |
| Rerank | Candidate count, scored count, timeout/failure count, duration |
| Generation | Input/output tokens, duration, outcome |
| End-to-end | Total latency, request ID, config version |

Với dữ liệu người dùng thật, không ghi raw question, rewritten query, prompt, completion hoặc document text vào log/trace. Có thể dùng query ID trong bộ benchmark synthetic để ghép kết quả.

Các metric hữu ích:

- `rag_rewrite_latency`
- `rag_expansion_latency`
- `rag_expanded_query_count`
- `rag_retrieval_latency`
- `rag_retrieval_candidate_count`
- `rag_join_unique_count`
- `rag_rerank_latency`
- `rag_rerank_candidate_count`
- `rag_rerank_unscored_count`
- `rag_generation_latency`
- `rag_total_latency`
- `rag_input_tokens`
- `rag_output_tokens`
- `rag_estimated_cost`

Dùng histogram cho latency, counter cho lỗi và retry, gauge cho queue/concurrency. Tránh đưa user ID, raw query hoặc document ID làm metric label có cardinality cao.

## 11. Đánh giá retrieval bằng gold document IDs

Một câu trả lời tốt bắt đầu từ việc tìm được bằng chứng phù hợp. Dùng gold document set để đánh giá retrieval độc lập với generation.

Với query `q`, gọi:

- `Gq`: tập document ID liên quan được người đánh giá xác nhận.
- `Rk`: danh sách document ID hệ thống trả về ở top k.
- `rank(d)`: vị trí đầu tiên của document liên quan trong danh sách, bắt đầu từ 1.

### Recall@k

\[
Recall@k = \frac{|G_q \cap R_k|}{|G_q|}
\]

Recall đo tỷ lệ tài liệu liên quan được tìm thấy. Multi-query thường được thêm để tăng cơ hội tìm đủ bằng chứng.

### Precision@k

\[
Precision@k = \frac{|G_q \cap R_k|}{k}
\]

Precision đo tỷ lệ kết quả trong top k thật sự liên quan. Reranker thường được kỳ vọng cải thiện precision ở đầu danh sách.

### Mean Reciprocal Rank (MRR)

\[
RR_q = \frac{1}{rank(\text{relevant first document})}
\]

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR_q
\]

MRR phản ánh vị trí của tài liệu liên quan đầu tiên. Nếu không có tài liệu liên quan, reciprocal rank bằng 0.

### nDCG@k

Với relevance nhị phân, DCG có thể tính:

\[
DCG@k = \sum_{i=1}^{k}
\frac{rel_i}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

nDCG đánh giá thứ tự xếp hạng và cho điểm cao hơn khi tài liệu liên quan xuất hiện ở đầu danh sách. Nếu tài liệu có nhiều mức relevance, dùng graded relevance thay cho nhị phân.

### Chọn metric đúng mục tiêu

| Mục tiêu | Metric chính |
|---|---|
| Tìm đủ bằng chứng cho câu hỏi nhiều phần | Recall@k |
| Giữ top context ít nhiễu | Precision@k |
| Có ít nhất một bằng chứng tốt ở đầu | MRR |
| Đánh giá thứ tự nhiều tài liệu liên quan | nDCG@k |
| Đo có tìm thấy ít nhất một gold doc không | HitRate@k |

Không kết luận chỉ từ một metric. Ví dụ, recall có thể tăng nhưng precision giảm mạnh nếu expansion trả về nhiều ứng viên không liên quan.

## 12. Mã tính Recall@k, Precision@k, MRR và nDCG

Đoạn code sau là evaluator đơn giản cho tập synthetic. Nó nhận danh sách Document đã được sắp xếp và gold IDs.

~~~java
public record RetrievalMetrics(
    double recallAtK,
    double precisionAtK,
    double reciprocalRank,
    double ndcgAtK
) {}

public RetrievalMetrics evaluate(
        List<Document> rankedDocuments,
        Set<String> goldDocumentIds,
        int k) {

    if (goldDocumentIds.isEmpty() || k <= 0) {
        throw new IllegalArgumentException(
            "Gold set and k must be valid"
        );
    }

    List<Document> topK = rankedDocuments.stream()
        .limit(k)
        .toList();

    long hits = topK.stream()
        .filter(document -> goldDocumentIds.contains(document.getId()))
        .count();

    double recall = hits / (double) goldDocumentIds.size();
    double precision = hits / (double) k;

    double reciprocalRank = 0.0;
    double dcg = 0.0;

    for (int i = 0; i < topK.size(); i++) {
        String documentId = topK.get(i).getId();
        boolean relevant = goldDocumentIds.contains(documentId);

        if (relevant && reciprocalRank == 0.0) {
            reciprocalRank = 1.0 / (i + 1);
        }

        if (relevant) {
            dcg += 1.0 / (Math.log(i + 2) / Math.log(2));
        }
    }

    int idealRelevant = Math.min(k, goldDocumentIds.size());
    double idcg = 0.0;

    for (int i = 0; i < idealRelevant; i++) {
        idcg += 1.0 / (Math.log(i + 2) / Math.log(2));
    }

    double ndcg = idcg == 0.0 ? 0.0 : dcg / idcg;

    return new RetrievalMetrics(
        recall,
        precision,
        reciprocalRank,
        ndcg
    );
}
~~~

Đây là evaluator nhị phân: document có trong gold set nhận relevance 1, còn lại nhận 0. Với benchmark có mức độ liên quan, hãy thay `Set<String>` bằng map document ID sang relevance grade.

Khi chạy toàn bộ gold set, tính metric từng query rồi lấy trung bình macro. Giữ cả kết quả từng query để phát hiện trường hợp một nhóm câu hỏi được cải thiện nhưng nhóm khác suy giảm.

Evaluator trên dành cho query có tài liệu liên quan. Tạo một tập riêng cho câu hỏi không có bằng chứng trong corpus; đánh giá tỷ lệ hệ thống abstain đúng, tỷ lệ trả lời không có căn cứ và số lần truy xuất nhầm tài liệu. Không đưa query có gold set rỗng vào phép chia Recall@k.

## 13. Thực hiện ablation: tách tác động từng thành phần

Chạy bốn cấu hình trên cùng corpus và gold set.

| Experiment | Rewrite | Multi-query | Reranker | Mục đích |
|---|---:|---:|---:|---|
| A — Baseline | Không | Không | Không | Mốc so sánh |
| B — Rewrite | Có | Không | Không | Đo tác động chuẩn hóa query |
| C — Expand | Có | Có | Không | Đo tác động tăng candidate recall |
| D — Full pipeline | Có | Có | Có | Đo tác động reranking sau join |

Với mỗi experiment, giữ các biến sau giống nhau:

- Corpus snapshot và source version.
- Embedding model/revision.
- Vector index, metric và metadata filter.
- Retriever topK.
- Query set và gold labels.
- Answer model, prompt và generation settings.
- Thời gian chạy và hạ tầng benchmark.
- Quy tắc loại trùng và cách tính metric.

Khi so sánh C với D, dùng đúng candidate set của C rồi chỉ thay bước rerank. Như vậy, phần chênh lệch phản ánh tác động của reranker thay vì thay đổi retrieval.

### Bảng kết quả mẫu

| Experiment | Recall@10 | Precision@5 | MRR | nDCG@5 | p95 latency | Cost/query |
|---|---:|---:|---:|---:|---:|---:|
| A — Baseline | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| B — Rewrite | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| C — Expand | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| D — Full pipeline | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả | Ghi kết quả |

Không điền số liệu giả định vào báo cáo. Chỉ đưa kết quả thực đo, số lần chạy và khoảng biến động nếu có.

## 14. Đo chất lượng câu trả lời sau retrieval

Retrieval metrics chưa đủ để chứng minh câu trả lời tốt hơn. Sau mỗi cấu hình, chạy generation với cùng answer model và cùng prompt. Đánh giá:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Correctness | Câu trả lời có đúng theo tài liệu chuẩn không? |
| Faithfulness | Mỗi nhận định có được hỗ trợ bởi retrieved context không? |
| Completeness | Có bỏ sót ý quan trọng hoặc điều kiện nào không? |
| Citation accuracy | Citation có trỏ đến đúng source và đúng đoạn hỗ trợ không? |
| Abstention | Khi không có bằng chứng, hệ thống có nói rõ chưa đủ thông tin không? |

Có thể dùng thang điểm 0–2:

- `0`: Sai, không có bằng chứng hoặc citation không đúng.
- `1`: Đúng một phần, còn thiếu ý hoặc dẫn nguồn chưa đầy đủ.
- `2`: Đúng, đủ ý và có bằng chứng/citation phù hợp.

Người đánh giá nên xem câu hỏi, gold answer, retrieved document IDs, nội dung context và câu trả lời. Nếu dùng LLM-as-a-judge, cần kiểm tra mẫu bằng người và dùng cùng rubric giữa các experiment.

Đặc biệt kiểm tra câu hỏi không có gold document. Một pipeline tốt phải biết từ chối trả lời khi context không đủ, không chỉ tối đa hóa số tài liệu trả về.

## 15. Đo latency và cost

Ba thành phần làm tăng số lần gọi model và retrieval. Cần đo chi phí theo stage để biết phần nào tạo ra overhead.

| Thành phần | Công việc bổ sung | Chi phí có thể tăng |
|---|---|---|
| Rewrite | Một lần gọi chat model để viết lại query | Input/output tokens và latency |
| Multi-query | Một lần gọi chat model để sinh biến thể | Tokens của expansion |
| Retrieval | Một lần embedding/search cho mỗi query được mở rộng | Embedding requests, vector DB load |
| Join | Hợp nhất và loại trùng | CPU và memory |
| Reranker | Đánh giá từng candidate | Decision calls, concurrency và latency |
| Generation | Tạo câu trả lời với context cuối | Chat tokens |

Một mô hình ước lượng:

\[
Cost_{query} =
Cost_{rewrite} +
Cost_{expansion} +
Cost_{embedding} +
Cost_{vectorSearch} +
Cost_{rerank} +
Cost_{generation}
\]

Số query thực tế phụ thuộc danh sách do expander trả về. Reranker đánh giá từng candidate, vì vậy nếu có 12 candidate thì có thể phát sinh 12 decision calls. Hạn chế candidate count trước reranker và đặt concurrency/timeout rõ ràng.

### Đo latency

Ghi riêng:

- Rewrite latency.
- Expansion latency.
- Retrieval latency của từng nhánh.
- Join latency.
- Rerank latency.
- Generation latency.
- End-to-end latency.

Các nhánh retrieval có thể chạy song song, vì vậy tổng retrieval stage gần với thời gian nhánh chậm nhất cộng queue/scheduling overhead, không nhất thiết bằng tổng latency của mọi nhánh. Reranker có concurrency giới hạn nên latency phụ thuộc số candidate và thời gian mỗi decision call.

Báo cáo p50, p95 và p99. Một giá trị trung bình thấp có thể che giấu request rất chậm khi provider throttling hoặc decision model quá tải.

## 16. Kiểm soát độ lặp lại của benchmark

LLM có thể sinh query khác nhau giữa các lần chạy. Reranker cũng là model nên kết quả có thể dao động.

Để benchmark công bằng:

1. Cấu hình temperature thấp cho rewrite và expansion.
2. Pin model/revision và prompt template.
3. Lưu kết quả rewritten query và expanded query trong bộ dữ liệu benchmark synthetic.
4. Dùng cùng query list cho các lần retrieval so sánh.
5. Dùng cùng corpus snapshot và index version.
6. Chạy ít nhất vài lần khi có tính ngẫu nhiên đáng kể.
7. Báo cáo trung bình và độ phân tán, không chỉ kết quả tốt nhất.
8. Nếu cache output của rewrite/expansion, áp dụng cùng quy tắc cache cho mọi lần chạy liên quan.

Tách hai loại thí nghiệm:

- **Retrieval replay:** cố định rewritten/expanded queries để đo retriever, joiner và reranker.
- **End-to-end:** để model tự rewrite/expand trong từng request nhằm đo chất lượng và chi phí thực tế của cả pipeline.

Nếu không tách hai loại này, khó biết chất lượng thay đổi do model sinh query hay do vector retrieval.

## 17. Kiểm soát rủi ro trong query rewriting và expansion

Query transformer có thể vô tình làm sai ý người dùng. Multi-query có thể tạo biến thể mang nghĩa rộng hơn hoặc hẹp hơn câu gốc.

Các kiểm tra cần có:

- Giữ nguyên tên người, mã sản phẩm, số hợp đồng, phiên bản và mốc thời gian.
- Giữ điều kiện phủ định, điều kiện loại trừ và ràng buộc số lượng.
- Không biến câu hỏi thành khẳng định.
- Không tự thêm nguyên nhân chưa có bằng chứng.
- Không bỏ điều kiện tenant, quyền hoặc phạm vi tài liệu.
- Giới hạn số query expansion để kiểm soát chi phí.
- Loại query trùng hoặc quá giống nhau nếu có custom expander.
- Không đưa raw query nhạy cảm vào log/trace.

Trong production, metadata filter phải được áp dụng ở retriever theo tenant/ACL đã xác minh. Mọi nhánh multi-query phải sử dụng cùng filter. Không để một nhánh query mở rộng bỏ qua filter và truy cập tài liệu ngoài phạm vi.

## 18. Chọn joiner phù hợp

`ConcatenationDocumentJoiner` là điểm bắt đầu tốt vì dễ hiểu và loại trùng theo ID. Nhưng score của các nhánh không nhất thiết được hiệu chỉnh giống nhau.

Dùng concatenation khi:

- Retriever score có cùng semantics.
- Chỉ cần loại trùng và giữ thứ tự đơn giản.
- Corpus nhỏ và kết quả được kiểm tra thủ công.

Cân nhắc RRF hoặc joiner tùy chỉnh khi:

- Mỗi query tìm ra nhóm tài liệu khác nhau.
- Score giữa các nhánh không so sánh trực tiếp được.
- Một tài liệu xuất hiện ở nhiều nhánh và cần được ưu tiên theo mức đồng thuận thứ hạng.
- Cần kết hợp vector search với keyword/BM25 hoặc nhiều nguồn.

Đánh giá joiner trên cùng danh sách query và cùng retrieved results. Không đổi joiner cùng lúc với reranker nếu muốn đo tác động riêng của reranking.

## 19. Thiết lập tiêu chí chọn cấu hình

Không nhất thiết full pipeline luôn là cấu hình tốt nhất. Chọn dựa trên SLA và mục tiêu chất lượng.

Ví dụ tiêu chí:

- Recall@10 không thấp hơn baseline.
- nDCG@5 hoặc MRR tăng trên nhóm query khó.
- Citation accuracy không suy giảm.
- p95 latency nằm trong SLA.
- Cost/query nằm trong ngân sách.
- Tỷ lệ rewrite sai thực thể dưới ngưỡng đã định.
- Tỷ lệ rerank timeout/failure thấp.
- Không có truy cập chéo tenant.
- Có fallback về retrieval baseline khi một thành phần phụ trợ lỗi.

Có thể chọn cấu hình theo loại truy vấn. Query ngắn, rõ ràng có thể dùng baseline; query dài, nhiều thuật ngữ hoặc nhiều ý mới chạy rewrite và multi-query; reranker chỉ chạy khi candidate count và độ khó cần thiết. Điều kiện routing cần được benchmark để tránh thêm độ phức tạp mà không có lợi ích.

## 20. Bài thực hành theo từng bước

Thực hiện theo trình tự sau trong môi trường thử nghiệm.

### Phần A — Chuẩn bị

1. Cấu hình Spring AI 2.1.0 và `spring-ai-rag`.
2. Cấu hình ChatModel cho rewrite/expansion và model tạo câu trả lời.
3. Cấu hình VectorStore và EmbeddingModel.
4. Cấu hình DecisionModel cho reranker.
5. Nạp tám tài liệu synthetic D001–D008.
6. Tạo gold query set Q01–Q08.
7. Xác minh mỗi document có ID ổn định và metadata cần thiết.
8. Ghi lại model, embedding profile, index version và topK.

### Phần B — Baseline và rewrite

9. Chạy baseline bằng câu hỏi gốc.
10. Lưu top 10 document IDs và score.
11. Chạy `RewriteQueryTransformer`.
12. Kiểm tra rewrite có bảo toàn ý định, mã và ràng buộc.
13. Retrieval bằng rewritten query.
14. Tính Recall@10, MRR và nDCG@10.
15. So sánh với baseline trên từng query.

### Phần C — Multi-query và join

16. Cấu hình `MultiQueryExpander` với `numberOfQueries(3)`.
17. Lưu danh sách query thực tế được sinh ra.
18. Chạy retriever cho từng query.
19. Hợp nhất kết quả bằng `ConcatenationDocumentJoiner`.
20. Ghi candidate count trước và sau loại trùng.
21. Tính Recall@10 trên tập ứng viên đã join.
22. Kiểm tra query nào tạo ra gold document mới.
23. Ghi thêm retrieval latency và embedding usage.

### Phần D — Rerank và generation

24. Cấu hình `DecisionDocumentReranker` với topK 5.
25. Rerank cùng candidate set của phần C.
26. Ghi thứ tự trước/sau rerank và decision score.
27. Tính Precision@5, MRR và nDCG@5.
28. Chạy generation với top 5 context.
29. Đánh giá correctness, faithfulness, completeness và citation accuracy.
30. Kiểm tra trường hợp context rỗng hoặc không có gold evidence.

### Phần E — Báo cáo

31. Chạy bốn experiment A/B/C/D trên toàn bộ gold set.
32. Tính metric trung bình và theo từng query.
33. Đo p50/p95 latency và cost/query.
34. Ghi số query expansion, candidate count và reranker calls.
35. Xác định nhóm query được cải thiện và nhóm bị giảm chất lượng.
36. Chọn cấu hình đạt mục tiêu chất lượng, SLA và ngân sách.
37. Viết lại cấu hình đã chọn cùng bằng chứng đo lường.
38. Chạy lại benchmark sau khi thay đổi prompt, model hoặc index.

## 21. Mẫu báo cáo kết quả

Sử dụng mẫu sau để ghi kết quả. Các ô cần được điền bằng số liệu đo thực tế.

~~~text
Experiment:
Corpus snapshot:
Gold set version:
Spring AI version:
Chat model + revision:
Embedding model + revision:
Decision model + revision:
Vector index version:
Retriever topK:
Expanded query count:
Joined candidate count:
Reranker topK:

Retrieval metrics:
  Recall@10:
  Precision@5:
  MRR:
  nDCG@5:

Answer metrics:
  Correctness:
  Faithfulness:
  Completeness:
  Citation accuracy:
  Abstention quality:

Performance:
  Rewrite p95:
  Expansion p95:
  Retrieval p95:
  Rerank p95:
  Generation p95:
  End-to-end p95:

Cost:
  Rewrite tokens:
  Expansion tokens:
  Embedding usage:
  Reranker calls:
  Generation tokens:
  Estimated cost/query:

Decision:
  Chọn cấu hình:
  Lý do:
  Trade-off:
  Nhóm query cần theo dõi:
~~~

Khi so sánh, nêu cả thay đổi tuyệt đối và tương đối. Ví dụ Recall@10 tăng bao nhiêu điểm phần trăm, p95 latency tăng bao nhiêu mili giây và cost/query thay đổi bao nhiêu. Không dùng phần trăm tương đối nếu baseline bằng 0.

## 22. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Rewrite làm mất mã hoặc tên riêng | Prompt rewrite quá tự do | Ràng buộc bảo toàn thực thể và test query có mã |
| Multi-query trả nhiều câu gần giống nhau | Prompt expansion thiếu đa dạng | Yêu cầu các góc nhìn khác nhau và deduplicate |
| Recall tăng nhưng precision giảm | Candidate pool quá rộng | Điều chỉnh topK, threshold và reranker |
| Reranker chậm | Quá nhiều candidate hoặc concurrency thấp | Giảm candidate trước rerank, tune concurrency |
| Reranker không có score ở một số doc | Timeout, refusal hoặc lỗi decision model | Ghi unscored count, xem warning và retry policy |
| Kết quả khác nhau giữa các lần chạy | Model stochastic hoặc alias thay đổi | Temperature thấp, pin revision, lưu expanded query |
| Câu trả lời không tốt dù retrieval metric tăng | Context quá dài hoặc prompt yếu | Đánh giá context cuối, token budget và generation |
| Multi-query trả về tài liệu tenant khác | Filter không được áp dụng ở mọi nhánh | Dùng filter server-side trong retriever |
| Joiner làm mất tài liệu quan trọng | Dedup ID hoặc score không phù hợp | Kiểm tra ID, dùng custom joiner/RRF |
| Cost tăng nhưng chất lượng không tăng | Expansion/rerank chạy cho query dễ | Routing theo độ khó và đo cost theo nhóm |

## 23. Các biến thể mở rộng

Sau khi hoàn thành pipeline cơ bản, thử từng biến thể độc lập:

- So sánh rewrite trước expansion với expansion trên query gốc.
- So sánh 2, 3 và 5 query variants.
- So sánh concatenation với custom RRF joiner.
- So sánh decision reranker với cross-encoder reranker.
- So sánh topK retrieval 5, 10 và 20 trước reranking.
- So sánh rerank top 3, 5 và 8.
- Thử chạy rewrite/expansion trên model nhỏ và model lớn.
- Thử routing chỉ kích hoạt multi-query cho query dài hoặc query có nhiều thực thể.
- Đo riêng chất lượng tiếng Việt và câu hỏi pha tiếng Anh/thuật ngữ.
- Đánh giá tác động của query rewriting lên mã định danh và từ khóa exact-match.

Mỗi biến thể chỉ thay một nhóm tham số. Nếu thay đồng thời model, topK, joiner và prompt, không thể xác định nguyên nhân của thay đổi.

## 24. Checklist hoàn thành lab

- [ ] Có corpus synthetic với document IDs ổn định.
- [ ] Có gold query set và người xác nhận nhãn.
- [ ] Có baseline retrieval được lưu lại.
- [ ] Rewrite dùng temperature thấp và giữ nguyên thực thể/ràng buộc.
- [ ] Multi-query tạo nhiều cách diễn đạt có ý nghĩa khác nhau.
- [ ] Đã ghi số query thực tế do expander trả về.
- [ ] Mọi query branch dùng cùng tenant/ACL filter.
- [ ] DocumentJoiner loại trùng đúng theo document ID.
- [ ] Đã kiểm tra score semantics khi hợp nhất nhiều nhánh.
- [ ] Reranker đánh giá candidate theo câu hỏi gốc.
- [ ] Candidate count và reranker concurrency có giới hạn.
- [ ] Đã ghi unscored count và reranker failure.
- [ ] Có kết quả Recall@k, Precision@k, MRR và nDCG.
- [ ] Có đánh giá correctness, faithfulness và citation accuracy.
- [ ] Đã đo p50/p95 latency theo stage.
- [ ] Đã ước lượng cost/query và số lần gọi model.
- [ ] Có ablation baseline, rewrite, multi-query và full pipeline.
- [ ] Có báo cáo trade-off chất lượng, latency và cost.
- [ ] Đã kiểm thử query không có tài liệu trả lời.
- [ ] Không ghi dữ liệu nhạy cảm vào log/trace.
- [ ] Có tiêu chí chọn cấu hình và fallback khi thành phần phụ trợ lỗi.

Kết thúc lab khi có thể giải thích bằng số liệu phần nào làm tăng recall, phần nào cải thiện thứ hạng đầu, và phần nào làm tăng latency/cost. Một pipeline nâng cao chỉ nên được đưa vào SPRING_AI_RAG khi cải thiện đúng nhóm truy vấn mục tiêu, vẫn giữ an toàn dữ liệu và đáp ứng SLA.

## 25. Tài liệu tham khảo

- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference — Decision Models: https://docs.spring.io/spring-ai/reference/api/decision.html
- Spring AI Reference — Vector Databases: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI API — RetrievalAugmentationAdvisor.Builder: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.Builder.html
- Spring AI API — MultiQueryExpander: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html
- Spring AI API — RewriteQueryTransformer: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.html
- Spring AI API — DocumentPostProcessor: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html
- Spring Blog — Spring AI Modular RAG and TypeSafe Jev: Retrieve More, Keep Only What Answers: https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/

