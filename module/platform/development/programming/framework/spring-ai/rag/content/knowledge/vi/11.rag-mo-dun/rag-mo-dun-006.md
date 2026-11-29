# Chèn QueryExpander, DocumentJoiner và DocumentPostProcessor

Trong một pipeline Retrieval-Augmented Generation (RAG), một câu hỏi có thể được diễn đạt theo nhiều cách, nhiều nguồn dữ liệu có thể trả về các tài liệu trùng nhau, và kết quả tìm kiếm ban đầu chưa chắc là những đoạn tốt nhất để đưa vào prompt. Spring AI cung cấp ba abstraction để xử lý các vấn đề này: **QueryExpander**, **DocumentJoiner** và **DocumentPostProcessor**.

Ba thành phần hoạt động ở những thời điểm khác nhau:

- **QueryExpander** mở rộng một câu hỏi thành nhiều truy vấn trước khi tìm kiếm.
- **DocumentJoiner** hợp nhất các danh sách tài liệu được tìm thấy từ nhiều truy vấn hoặc nhiều nguồn.
- **DocumentPostProcessor** lọc, sắp xếp lại hoặc rút gọn tài liệu sau truy xuất, trước khi đưa ngữ cảnh cho mô hình sinh.

Khi kết hợp trong RetrievalAugmentationAdvisor, chúng tạo thành một luồng Modular RAG có thể điều chỉnh theo đặc điểm dữ liệu và câu hỏi. Không phải ứng dụng nào cũng cần cả ba. Mỗi thành phần nên được thêm khi có một vấn đề retrieval cụ thể cần giải quyết và có bộ đánh giá để xác nhận lợi ích.

## Vị trí của ba thành phần trong pipeline

Một luồng nâng cao thường có các giai đoạn: chuẩn bị truy vấn, truy xuất tài liệu, hợp nhất kết quả, hậu xử lý và bổ sung context cho mô hình chat.

~~~mermaid
flowchart TD
    Q["Câu hỏi người dùng"] --> E["QueryExpander"]
    E --> Q1["Truy vấn 1"]
    E --> Q2["Truy vấn 2"]
    E --> Q3["Truy vấn 3"]
    Q1 --> R["DocumentRetriever"]
    Q2 --> R
    Q3 --> R
    R --> D["Các danh sách Document"]
    D --> J["DocumentJoiner"]
    J --> P["DocumentPostProcessor"]
    P --> C["ContextualQueryAugmenter"]
    C --> M["ChatModel"]
    M --> A["Câu trả lời"]
~~~

QueryExpander làm việc ở giai đoạn pre-retrieval. DocumentJoiner làm việc sau khi các lượt truy xuất hoàn tất. DocumentPostProcessor xử lý danh sách đã hợp nhất trước giai đoạn generation. Nhờ phân chia như vậy, mỗi thành phần có một trách nhiệm rõ ràng và có thể được thay thế hoặc kiểm thử riêng.

Trong Spring AI, RetrievalAugmentationAdvisor điều phối các bước này quanh lời gọi ChatClient. Module RAG được cung cấp qua dependency spring-ai-rag. Cấu hình cụ thể và một số API có thể thay đổi theo phiên bản Spring AI; cần dùng cùng phiên bản BOM và tài liệu tương ứng với ứng dụng.

## QueryExpander: tìm bằng nhiều cách diễn đạt

### Vấn đề cần giải quyết

Người dùng có thể hỏi một ý bằng từ ngữ khác với tài liệu. Một câu hỏi ngắn có thể thiếu tên kỹ thuật, từ đồng nghĩa hoặc ngữ cảnh cần thiết. Ví dụ, người dùng hỏi “Làm sao giảm câu trả lời bịa?” trong khi tài liệu dùng các thuật ngữ “hallucination”, “grounding” và “evidence-based generation”.

Nếu chỉ dùng câu hỏi gốc để tìm kiếm, embedding hoặc bộ tìm kiếm có thể không lấy được tất cả tài liệu liên quan. QueryExpander tạo thêm các truy vấn tương đương hoặc các truy vấn con để tăng cơ hội tìm thấy bằng chứng.

### Hợp đồng của QueryExpander

Trong Spring AI, QueryExpander nhận một Query và trả về List<Query>. Interface này cũng là một Function<Query, List<Query>>, vì vậy có thể dùng phương thức expand(query) hoặc apply(query).

Một triển khai tiêu biểu là MultiQueryExpander. Nó dùng mô hình chat để tạo các biến thể ngữ nghĩa của câu hỏi, giúp tìm tài liệu từ nhiều góc nhìn. Ví dụ:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .build();

List<Query> expandedQueries =
        queryExpander.expand(new Query("Làm sao giảm câu trả lời bịa trong RAG?"));
~~~

Theo cấu hình mặc định, MultiQueryExpander đưa truy vấn gốc vào danh sách kết quả. Có thể tắt hành vi này bằng includeOriginal(false) nếu pipeline cần chỉ dùng các truy vấn được mở rộng:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .includeOriginal(false)
        .build();
~~~

numberOfQueries điều khiển số biến thể được yêu cầu tạo. Cần kiểm tra danh sách trả về trong phiên bản đang sử dụng để hiểu chính xác tổng số truy vấn, nhất là khi có hoặc không đưa câu hỏi gốc vào.

### Chọn truy vấn mở rộng có ích

Truy vấn mới cần giữ nguyên ý định và phạm vi của người dùng. Với câu hỏi về một tính năng, có thể tạo biến thể bằng tên API, thuật ngữ tương đương và cách mô tả hành vi. Với câu hỏi phức tạp, có thể tách thành các câu hỏi con mà mỗi câu hỏi tìm một phần bằng chứng.

Ví dụ câu hỏi “Làm sao kiểm soát câu trả lời RAG?” có thể mở rộng thành:

- “Cách giảm hallucination trong ứng dụng RAG là gì?”
- “Làm thế nào để buộc câu trả lời bám sát tài liệu được truy xuất?”
- “Cần đánh giá grounding và citation trong RAG bằng chỉ số nào?”

Các truy vấn này tìm những góc liên quan nhưng vẫn phục vụ cùng một mục tiêu. Nếu mô hình mở rộng thành câu hỏi về huấn luyện mô hình nền tảng hoặc fine-tuning không liên quan, tập kết quả có thể nhiễu.

Nên cấu hình ChatClient.Builder được dùng cho query expansion với temperature thấp, thường là 0.0, để biến thể ổn định và bám sát câu hỏi. Có thể tùy chỉnh promptTemplate() để quy định ngôn ngữ, số lượng biến thể, cách giữ thực thể, thuật ngữ, con số và điều kiện của câu hỏi.

### Khi nào nên và không nên mở rộng?

QueryExpander hữu ích khi:

- Người dùng thường dùng từ đồng nghĩa hoặc cách diễn đạt khác với tài liệu.
- Một câu hỏi chứa nhiều khía cạnh và cần truy xuất nhiều loại bằng chứng.
- Kho tri thức có nhiều thuật ngữ chuyên ngành, mã lỗi hoặc tên gọi nội bộ.
- Đánh giá cho thấy truy vấn gốc có recall thấp nhưng các biến thể có thể tìm thấy tài liệu bị bỏ sót.

Không nên bật expansion mặc định cho mọi câu hỏi nếu truy vấn đã rõ, ngắn và chính xác. Nhiều truy vấn hơn thường đồng nghĩa nhiều lượt tìm kiếm, tăng độ trễ, chi phí và số tài liệu trùng. Truy vấn mở rộng cũng có thể làm lệch ý định hoặc đưa thêm nội dung không cần thiết.

## DocumentJoiner: hợp nhất các kết quả truy xuất

### Vì sao cần hợp nhất?

Khi QueryExpander tạo nhiều truy vấn, mỗi truy vấn có thể trả về một danh sách Document riêng. Một tài liệu quan trọng có thể xuất hiện trong nhiều danh sách; các danh sách cũng có thể đến từ nhiều retriever hoặc nguồn dữ liệu khác nhau.

Nếu chuyển tất cả danh sách thẳng vào context, ứng dụng có thể lặp lại cùng một đoạn nhiều lần, tiêu tốn token và khiến mô hình tập trung quá mức vào một nguồn. DocumentJoiner nhận các kết quả phân tán và tạo một danh sách thống nhất.

### Hợp đồng của DocumentJoiner

DocumentJoiner nhận cấu trúc Map<Query, List<List<Document>>> và trả về List<Document>. Map liên kết mỗi truy vấn với các danh sách tài liệu thu được từ những nguồn hoặc lượt truy xuất tương ứng.

Có thể hình dung dữ liệu đầu vào:

~~~text
Query A
  - Kết quả từ vector store: [D1, D2, D3]
  - Kết quả từ search engine: [D2, D4]

Query B
  - Kết quả từ vector store: [D3, D5, D6]
  - Kết quả từ search engine: [D1, D6]
~~~

DocumentJoiner xử lý cấu trúc nhiều tầng này và trả một tập tài liệu có thể tiếp tục được hậu xử lý.

### ConcatenationDocumentJoiner

Spring AI cung cấp ConcatenationDocumentJoiner, một triển khai cơ bản để nối các kết quả thành một danh sách. Khi gặp tài liệu trùng, triển khai giữ lần xuất hiện đầu tiên; score của tài liệu được giữ nguyên.

~~~java
DocumentJoiner documentJoiner = new ConcatenationDocumentJoiner();

Map<Query, List<List<Document>>> documentsForQuery = retrieveForAllQueries();
List<Document> joinedDocuments = documentJoiner.join(documentsForQuery);
~~~

retrieveForAllQueries() ở đây đại diện cho phần điều phối truy xuất của ứng dụng, không phải một API Spring AI cụ thể. Trong RetrievalAugmentationAdvisor, bước truy xuất và hợp nhất được advisor điều phối.

Concatenation phù hợp khi cần một cách hợp nhất đơn giản và muốn giữ score gốc của kết quả. Tuy nhiên, score đến từ các query hoặc nguồn khác nhau có thể không cùng thang đo. Giữ score nguyên trạng không có nghĩa chúng có thể so sánh trực tiếp.

### Khi cần chiến lược hợp nhất khác

Trong một số hệ thống, tài liệu xuất hiện trong nhiều truy vấn có thể được xem là có tín hiệu liên quan mạnh hơn. Một chiến lược như Reciprocal Rank Fusion (RRF) kết hợp thứ hạng của tài liệu ở nhiều danh sách, thay vì cộng trực tiếp các score vốn có thể không tương thích.

Nếu dùng RRF hoặc một thuật toán riêng, có thể triển khai DocumentJoiner tùy chỉnh. Cần xác định:

- Khóa nhận diện trùng: thường là ID chunk ổn định hoặc ID tài liệu cộng vị trí.
- Cách xử lý hai phiên bản khác nhau của cùng tài liệu.
- Cách tính điểm hợp nhất và xử lý trường hợp tài liệu chỉ xuất hiện ở một danh sách.
- Cách giữ metadata nguồn và dấu vết về các truy vấn đã tìm thấy tài liệu.
- Cách sắp xếp kết quả và giới hạn số lượng trước bước hậu xử lý.

Không nên gộp hai Document chỉ vì nội dung văn bản giống nhau nếu chúng có nguồn, phiên bản, phạm vi quyền hoặc ngày hiệu lực khác nhau. Ngược lại, nếu ID chunk không ổn định, cùng một đoạn có thể bị xem là hai tài liệu khác nhau và không được loại trùng.

## DocumentPostProcessor: cải thiện danh sách trước khi sinh

### Mục tiêu và hợp đồng

Sau khi hợp nhất, danh sách tài liệu vẫn có thể chứa nội dung không liên quan, đoạn trùng, kết quả xếp hạng thấp hoặc nhiều token hơn mức context cho phép. DocumentPostProcessor xử lý danh sách dựa trên truy vấn hiện tại để chuẩn bị đầu vào tốt hơn cho mô hình chat.

Interface có hợp đồng tương đương BiFunction<Query, List<Document>, List<Document>>. Phương thức chính là process(query, documents); cũng có thể dùng apply(query, documents).

Các tác vụ phổ biến:

- Lọc tài liệu rỗng hoặc không liên quan.
- Loại bỏ nội dung trùng lặp và giảm nhiễu.
- Re-rank tài liệu theo mức độ thực sự trả lời câu hỏi.
- Rút gọn hoặc nén nội dung để phù hợp ngân sách token.
- Chọn số lượng tài liệu phù hợp và điều chỉnh thứ tự để giảm hiện tượng lost-in-the-middle.

### Ví dụ post-processor đơn giản

Ví dụ sau loại bỏ Document rỗng và giới hạn số tài liệu chuyển sang bước generation:

~~~java
DocumentPostProcessor compactContext = (query, documents) ->
        documents.stream()
                .filter(document -> document.getText() != null)
                .filter(document -> !document.getText().isBlank())
                .limit(8)
                .toList();
~~~

Đây chỉ là bước kiểm tra dữ liệu và giới hạn số lượng; nó không đánh giá độ liên quan. Trong ứng dụng thật, việc giới hạn nên dựa trên token budget và chất lượng retrieval, thay vì chỉ dùng một số lượng cố định cho mọi câu hỏi. Khi nén nội dung, phải giữ nguyên ý nghĩa, điều kiện, con số, nguồn và metadata citation.

### Re-ranking

Vector search tìm ứng viên dựa trên độ gần của embedding. Một đoạn có thể nói về đúng chủ đề nhưng không chứa câu trả lời cho câu hỏi cụ thể. Re-ranker đánh giá lại các ứng viên theo truy vấn và sắp xếp chúng theo mức độ hữu ích cho bước sinh.

Có thể dùng một reranker dựa trên cross-encoder hoặc mô hình chuyên biệt, rồi bọc nó trong một DocumentPostProcessor. Nếu reranker tạo score mới, cần ghi rõ score đó trong metadata hoặc trường thích hợp và không nhầm nó với similarity score ban đầu. Thang điểm của reranker phụ thuộc model; không mặc định đó là xác suất đúng.

### Lọc và an toàn nội dung truy xuất

Nội dung lấy từ kho tri thức là dữ liệu đầu vào không đáng tin cậy. Một tài liệu có thể chứa câu lệnh nhằm tác động đến mô hình, chẳng hạn yêu cầu bỏ qua system prompt hoặc tiết lộ dữ liệu khác. Similarity search chỉ tìm nội dung gần với truy vấn; nó không xác định một đoạn có chứa prompt injection hay không.

Nếu dùng mô hình để sàng lọc tài liệu, cần xác định rõ chính sách, cách xử lý khi bộ lọc timeout và hành vi fail-open/fail-closed. Bộ lọc giúp giảm rủi ro nhưng không thay thế phân quyền ở tầng truy xuất. Tài liệu ngoài quyền của người dùng không được đưa vào danh sách để post-process hoặc vào prompt.

Khi dùng nhiều processor, thứ tự có ý nghĩa. Có thể lọc tài liệu nguy hiểm hoặc không hợp lệ trước, sau đó mới gọi reranker tốn chi phí trên các tài liệu còn lại. Nên đo tỷ lệ bị loại, số lần gọi mô hình, độ trễ và ảnh hưởng đến recall.

## Kết hợp ba thành phần trong RetrievalAugmentationAdvisor

Ví dụ sau cấu hình mở rộng truy vấn, truy xuất từ vector store, hợp nhất kết quả và hậu xử lý trước khi bổ sung context:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .build();

DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(10)
        .similarityThreshold(0.60)
        .build();

DocumentJoiner joiner = new ConcatenationDocumentJoiner();

DocumentPostProcessor postProcessor = (query, documents) ->
        documents.stream()
                .filter(document -> document.getText() != null)
                .filter(document -> !document.getText().isBlank())
                .limit(8)
                .toList();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(retriever)
        .documentJoiner(joiner)
        .documentPostProcessors(postProcessor)
        .build();

String answer = chatClient.prompt()
        .advisors(ragAdvisor)
        .user(question)
        .call()
        .content();
~~~

Các giá trị topK, similarity threshold và số tài liệu sau hậu xử lý chỉ là điểm khởi đầu minh họa. Cần hiệu chỉnh theo model embedding, vector store, độ dài context và bộ truy vấn đánh giá. Nếu ứng dụng không cần query expansion, có thể bỏ queryExpander. Nếu chỉ có một nguồn và một truy vấn, joiner mặc định hoặc một chiến lược nối đơn giản có thể đã đủ.

RetrievalAugmentationAdvisor điều phối các module theo luồng RAG. Khi cần kiểm soát riêng từng giai đoạn, có thể gọi QueryExpander, DocumentRetriever, DocumentJoiner và DocumentPostProcessor trực tiếp trong service. Cách thủ công hữu ích khi cần ghi log kết quả trung gian hoặc kết hợp nguồn dữ liệu đặc thù.

## Quan sát dữ liệu qua từng giai đoạn

Không nên chỉ đo chất lượng câu trả lời cuối cùng. Hãy ghi nhận số liệu riêng cho từng thành phần để biết bước nào cải thiện hoặc làm giảm chất lượng:

| Giai đoạn | Dữ liệu cần quan sát | Câu hỏi đánh giá |
|---|---|---|
| Query expansion | Truy vấn gốc, số biến thể, mức độ trùng và độ lệch ý định | Các biến thể có giữ nguyên mục tiêu của người dùng không? |
| Retrieval | Số tài liệu mỗi query, ID nguồn, thứ hạng và score | Bằng chứng cần thiết có xuất hiện trong top K không? |
| Join | Số tài liệu đầu vào/đầu ra, số bản trùng, nguồn và thứ tự | Hợp nhất có loại trùng đúng và giữ được nguồn không? |
| Post-processing | Số tài liệu bị loại, thứ hạng trước/sau, số token còn lại | Tài liệu cuối có liên quan, đủ bằng chứng và vừa context không? |
| Generation | Token đầu vào/đầu ra, citation, độ đúng và độ trễ | Mô hình có trả lời dựa trên bằng chứng được cung cấp không? |

Nên gắn correlation ID cho một yêu cầu và lưu dấu vết liên kết giữa câu hỏi gốc, truy vấn mở rộng, ID Document và citation cuối. Nếu lưu nội dung truy vấn hoặc tài liệu trong trace, cần tuân thủ chính sách dữ liệu, che thông tin nhạy cảm và giới hạn quyền truy cập.

## Chi phí, độ trễ và chất lượng

Query expansion thường làm tăng số lượt truy xuất. Nếu có n truy vấn và m nguồn tìm kiếm, số lần gọi retriever có thể tăng theo tích của hai giá trị này. Mỗi danh sách trả về cũng làm tăng công việc hợp nhất và hậu xử lý.

Các biện pháp kiểm soát:

- Chỉ mở rộng các câu hỏi có dấu hiệu mơ hồ hoặc nhiều khía cạnh.
- Giới hạn số biến thể và loại bỏ truy vấn gần như trùng nhau.
- Chọn topK vừa đủ ở từng retriever để không tạo quá nhiều ứng viên.
- Dùng joiner loại trùng hoặc hợp nhất thứ hạng khi có nhiều danh sách.
- Lọc trước các tài liệu rỗng, ngoài phạm vi hoặc không hợp lệ trước khi gọi reranker.
- Đặt giới hạn thời gian và số lần gọi mô hình cho các bước dùng LLM.
- Đo chất lượng retrieval và answer grounding trước/sau khi thêm module.

Không tối ưu chỉ theo độ trễ hoặc token. Nếu giảm số truy vấn làm mất tài liệu cần thiết, hoặc post-processor loại nhầm đoạn chứa điều kiện quan trọng, câu trả lời có thể kém chính xác dù rẻ hơn. Mục tiêu là cân bằng recall, precision, chất lượng citation, độ trễ và chi phí.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| QueryExpander tạo biến thể lệch ý định | Retrieval trả về tài liệu không liên quan | Ràng buộc prompt, giữ thực thể/điều kiện và đánh giá biến thể |
| Expansion quá nhiều | Tăng độ trễ, chi phí và số tài liệu trùng | Giới hạn số query và chỉ mở rộng khi cần |
| Bỏ truy vấn gốc ngoài ý muốn | Có thể mất cách diễn đạt chính xác của người dùng | Kiểm tra includeOriginal và tập query thực tế |
| Concatenation giữ score từ nhiều nguồn | Dễ hiểu nhầm score là có thể so sánh | Không so sánh trực tiếp score khác thang; cân nhắc RRF hoặc reranker |
| Khử trùng bằng nội dung thay vì ID/nguồn | Gộp nhầm các phiên bản hoặc nguồn khác nhau | Thiết kế khóa định danh và chính sách dedup rõ ràng |
| Post-processor loại quá mạnh | Mất bằng chứng hoặc ngoại lệ cần thiết | Đo recall sau xử lý và giữ trace tài liệu bị loại |
| Rerank quá nhiều ứng viên | Tăng số lần gọi model và độ trễ | Lọc trước, giới hạn ứng viên và đặt timeout |
| Nén làm mất metadata/citation | Không thể truy nguyên câu trả lời | Giữ metadata nguồn và liên kết về Document gốc |
| Dùng post-processing để thay phân quyền | Có thể đưa dữ liệu ngoài quyền vào context | Áp dụng ACL/filter trước hoặc trong retrieval |

## Cách đánh giá hiệu quả của từng module

Tạo một bộ truy vấn có nhãn gồm câu hỏi đơn giản, câu hỏi mơ hồ, câu hỏi nhiều ý, câu hỏi dùng từ đồng nghĩa, câu hỏi có mã/tên riêng và câu hỏi không có đáp án trong kho. Với mỗi câu hỏi, lưu các Document liên quan và nguồn hỗ trợ.

So sánh ít nhất các cấu hình:

1. Retrieval bằng truy vấn gốc.
2. Có QueryExpander, dùng cùng retriever và cùng cấu hình top K.
3. Có expansion và DocumentJoiner.
4. Có expansion, joiner và DocumentPostProcessor.

Đo Recall@K và Precision@K ở bước retrieval; MRR hoặc nDCG cho thứ hạng; tỷ lệ bằng chứng còn lại sau hậu xử lý; độ đúng câu trả lời và citation accuracy ở bước generation. Đồng thời đo số lần gọi model, token, độ trễ p50/p95 và chi phí mỗi câu hỏi.

Khi kết quả giảm, kiểm tra danh sách trung gian: biến thể truy vấn có lệch không, retriever có bỏ sót bằng chứng không, joiner có loại nhầm bản ghi không, hay post-processor đã xóa đoạn cần thiết. Cách này giúp điều chỉnh đúng module thay vì thay đổi đồng thời toàn bộ pipeline.

## Checklist triển khai

- Xác định vấn đề retrieval mà query expansion cần giải quyết.
- Giới hạn số biến thể và giữ lại truy vấn gốc khi phù hợp.
- Kiểm tra các truy vấn được tạo có bảo toàn ý định, thực thể và điều kiện.
- Chọn chính sách join phù hợp với số nguồn, số query và cách xử lý trùng.
- Không giả định score từ các nguồn hoặc truy vấn khác nhau cùng thang đo.
- Giữ ID, metadata nguồn, phiên bản và liên kết citation qua bước join.
- Dùng post-processor để lọc, xếp hạng hoặc nén theo tiêu chí rõ ràng.
- Giữ bước kiểm soát quyền truy cập ở tầng retrieval.
- Đặt giới hạn cho số tài liệu, token, timeout và số lần gọi model.
- Đo retrieval, citation, answer quality, latency và cost trên cùng bộ đánh giá.

QueryExpander giúp tìm bằng nhiều cách diễn đạt; DocumentJoiner hợp nhất kết quả từ nhiều lượt tìm kiếm; DocumentPostProcessor chuẩn bị tập bằng chứng phù hợp cho mô hình sinh. Khi mỗi thành phần có mục tiêu, giới hạn và chỉ số đánh giá riêng, Spring AI cho phép xây dựng pipeline RAG linh hoạt mà vẫn kiểm soát được chất lượng, nguồn dẫn, dữ liệu và chi phí.
