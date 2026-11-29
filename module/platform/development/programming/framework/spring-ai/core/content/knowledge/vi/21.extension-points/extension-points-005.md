# Bổ sung dữ liệu truy xuất bằng RAG ở mức kiến trúc

Mô hình chat chỉ có thể dựa vào nội dung trong prompt, lịch sử được gửi kèm và kiến thức đã học trong quá trình huấn luyện. Khi ứng dụng cần trả lời dựa trên tài liệu nội bộ, dữ liệu mới cập nhật hoặc thông tin riêng theo từng khách hàng, chỉ gửi câu hỏi tới `ChatModel` là chưa đủ. Retrieval-Augmented Generation (RAG) bổ sung dữ liệu liên quan vào ngữ cảnh của lần gọi model: ứng dụng tìm tài liệu phù hợp trước, sau đó đưa những đoạn được chọn vào prompt để model tạo câu trả lời.

Trong Spring AI, RAG có thể được tích hợp ở mức đơn giản bằng `QuestionAnswerAdvisor` hoặc được tổ chức thành pipeline mô-đun bằng `RetrievalAugmentationAdvisor`. Các thành phần như `Document`, `EmbeddingModel`, `VectorStore`, retriever, query transformer, document joiner và context augmenter tạo ra những điểm mở rộng để thay đổi cách truy xuất và bổ sung ngữ cảnh mà không phải viết lại toàn bộ luồng chat.

Bài học này tập trung vào kiến trúc RAG và các điểm mở rộng trong Spring AI: cách dữ liệu đi từ nguồn tài liệu tới vector store, cách câu hỏi được biến đổi và truy xuất, cách đưa context vào prompt, cùng các yêu cầu về quyền truy cập, trích dẫn, đánh giá và vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích RAG và phân biệt RAG với việc huấn luyện lại hoặc fine-tune model.
- Mô tả hai pipeline ingestion và query-time retrieval.
- Giải thích vai trò của `Document`, `EmbeddingModel` và `VectorStore`.
- Tích hợp retrieval đơn giản bằng `QuestionAnswerAdvisor`.
- Tổ chức pipeline mô-đun bằng `RetrievalAugmentationAdvisor`.
- Xác định các điểm mở rộng query transformation, retrieval, filtering, reranking và context augmentation.
- Thiết kế metadata và bộ lọc để bảo vệ dữ liệu theo tenant/người dùng.
- Quản lý nguồn trích dẫn, cập nhật tài liệu, đánh giá chất lượng và quan sát RAG.

## 1. RAG giải quyết vấn đề gì?

Giả sử một ứng dụng hỗ trợ nhân viên tra cứu chính sách nghỉ phép. Người dùng hỏi: “Tôi có thể chuyển ngày nghỉ chưa sử dụng sang năm sau không?”. `ChatModel` có thể tạo câu trả lời nghe hợp lý dựa trên kiến thức chung, nhưng câu trả lời có thể không phản ánh chính sách mới nhất của công ty.

RAG thêm bước tìm các đoạn trong tài liệu chính sách có liên quan đến câu hỏi. Những đoạn đó được gửi cùng câu hỏi tới model. Model có thể dùng nội dung được truy xuất làm căn cứ để trả lời.

```mermaid
flowchart LR
    Q[Câu hỏi người dùng] --> R[Truy xuất tài liệu liên quan]
    R --> C[Ngữ cảnh được chọn]
    Q --> P[Prompt]
    C --> P
    P --> M[ChatModel]
    M --> A[Câu trả lời có căn cứ]
```

RAG không cập nhật trọng số của model. Tài liệu được truy xuất chỉ được bổ sung vào request hiện tại. Khi tài liệu thay đổi, ứng dụng có thể cập nhật index và dùng dữ liệu mới mà không phải huấn luyện lại model.

### RAG và fine-tuning khác nhau

| Tiêu chí | RAG | Fine-tuning |
|---|---|---|
| Mục tiêu chính | Bổ sung dữ liệu liên quan vào prompt khi suy luận | Điều chỉnh hành vi hoặc cách biểu đạt của model qua dữ liệu huấn luyện |
| Cập nhật tri thức | Cập nhật tài liệu/index | Cần quy trình huấn luyện hoặc fine-tune mới |
| Dẫn nguồn | Có thể giữ metadata của đoạn tài liệu được truy xuất | Không tự nhiên cung cấp nguồn cho từng câu trả lời |
| Dữ liệu thay đổi thường xuyên | Phù hợp nếu pipeline ingestion cập nhật kịp thời | Kém linh hoạt hơn khi cần cập nhật liên tục |
| Độ phức tạp | Cần ingestion, retrieval, vector store và đánh giá | Cần dữ liệu huấn luyện, quy trình model và đánh giá riêng |

RAG không bảo đảm model luôn trả lời đúng. Nếu retrieval lấy nhầm tài liệu, context thiếu hoặc model diễn giải sai, câu trả lời vẫn có thể sai. Cần đánh giá cả chất lượng truy xuất lẫn chất lượng sinh câu trả lời.

## 2. Hai pipeline của một hệ thống RAG

Một kiến trúc RAG thường có hai luồng tách biệt.

### Ingestion pipeline: chuẩn bị dữ liệu

Pipeline ingestion chạy khi tài liệu được thêm mới, thay đổi hoặc xóa:

```mermaid
flowchart TD
    A[PDF / HTML / DOCX / Database] --> B[Đọc và trích xuất nội dung]
    B --> C[Chuẩn hóa và làm sạch]
    C --> D[Chia thành chunks]
    D --> E[Gắn metadata và ACL]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
```

Các bước chính:

1. **Load**: đọc tài liệu từ nguồn như file, website nội bộ hoặc database.
2. **Parse**: trích xuất text và cấu trúc cần thiết.
3. **Normalize**: chuẩn hóa encoding, khoảng trắng, header/footer và nội dung lặp.
4. **Chunk**: chia tài liệu thành các đoạn có kích thước phù hợp.
5. **Enrich**: gắn metadata như source, document ID, version, tenant và quyền truy cập.
6. **Embed**: dùng `EmbeddingModel` chuyển chunk thành vector.
7. **Index**: lưu document, metadata và vector trong `VectorStore`.

Ingestion thường chạy bất đồng bộ hoặc theo batch. Không nên thực hiện parse toàn bộ kho tài liệu trong mỗi request hỏi đáp.

### Query pipeline: tìm và sinh câu trả lời

```mermaid
flowchart TD
    A[User question] --> B[Xác thực và xác định phạm vi dữ liệu]
    B --> C[Query transformation]
    C --> D[Embedding / Search]
    D --> E[Metadata filter và retrieval]
    E --> F[Join / Rerank / Deduplicate]
    F --> G[Context augmentation]
    G --> H[ChatModel]
    H --> I[Validate / cite / return]
```

Luồng query-time thường chạy trong request hoặc một tác vụ hỏi đáp. Hệ thống cần kiểm tra quyền trước khi truy xuất, giới hạn số tài liệu và token context, rồi mới gọi model.

## 3. Các abstraction dữ liệu trong Spring AI

### `Document`

`Document` biểu diễn một đơn vị nội dung có thể được lưu trữ và truy xuất. Nó thường chứa:

- ID của document/chunk.
- Nội dung text.
- Metadata dạng key/value.

Ví dụ:

```java
Document document = new Document(
    "Nhân viên được đăng ký nghỉ phép theo quy định của công ty...",
    Map.of(
        "source", "leave-policy.pdf",
        "documentId", "leave-policy",
        "version", "2026-03",
        "tenantId", "company-a",
        "department", "people-operations"
    )
);
```

Metadata giúp lọc và truy vết nguồn. Không nên chỉ lưu nội dung mà bỏ metadata về nguồn, phiên bản hoặc quyền truy cập; khi đó ứng dụng khó giới hạn retrieval và khó giải thích câu trả lời lấy từ đâu.

### `EmbeddingModel`

`EmbeddingModel` chuyển văn bản thành vector số để biểu diễn ngữ nghĩa. Trong ingestion, model tạo embedding cho từng chunk. Khi truy vấn, câu hỏi cũng được chuyển thành vector tương thích để tìm những chunk gần về mặt ngữ nghĩa.

Chất lượng embedding ảnh hưởng trực tiếp đến retrieval. Embedding model dùng khi index và khi query phải tương thích về không gian vector và cấu hình. Nếu thay embedding model, thường cần tạo lại embedding/index theo quy trình migration thay vì trộn vector từ các model không tương thích.

### `VectorStore`

`VectorStore` là abstraction lưu trữ và tìm kiếm vector cùng document/metadata. Spring AI cung cấp giao diện chung để ứng dụng làm việc với nhiều backend vector store. Backend thực tế có thể là dịch vụ vector database hoặc cơ sở dữ liệu có hỗ trợ vector search.

Các thao tác thường gặp gồm thêm document, tìm kiếm tương đồng và xóa document. Cách lưu metadata, filter expression, distance metric, index và transaction phụ thuộc backend.

### Không phải mọi retrieval đều chỉ dùng vector search

RAG có thể kết hợp:

- Vector similarity search theo ngữ nghĩa.
- Keyword/full-text search theo từ khóa chính xác.
- Metadata filtering theo tenant, loại tài liệu, ngày hiệu lực hoặc quyền.
- Hybrid search kết hợp lexical và vector retrieval.
- Reranking để xếp hạng lại tập ứng viên.

Với mã đơn hàng, số điều khoản, tên sản phẩm hoặc thuật ngữ chính xác, keyword search có thể bổ sung tốt cho vector search. Kiến trúc retrieval nên phản ánh kiểu câu hỏi và dữ liệu thực tế.

## 4. Chia chunk và metadata ảnh hưởng retrieval

### Chọn kích thước chunk

Chunk quá nhỏ có thể mất ngữ cảnh; chunk quá lớn có thể chứa nhiều nội dung không liên quan và làm tăng token prompt. Kích thước phù hợp phụ thuộc cấu trúc tài liệu, model embedding, giới hạn context và loại câu hỏi.

Một số chiến lược:

- Chia theo heading/section để giữ ranh giới nội dung.
- Chia theo đoạn văn hoặc cấu trúc HTML.
- Chia theo token với overlap có giới hạn.
- Dùng parent-child retrieval: index chunk nhỏ nhưng có thể nạp section cha khi cần thêm ngữ cảnh.
- Giữ tiêu đề hoặc breadcrumb của tài liệu trong nội dung chunk.

Không chọn chunk size chỉ dựa trên một con số chung. Hãy thử với bộ câu hỏi đại diện và đo xem đoạn truy xuất có đủ thông tin để trả lời hay không.

### Overlap

Overlap giúp giữ phần ngữ cảnh nằm ở ranh giới hai chunk. Tuy nhiên, overlap quá lớn làm index phình to, tăng kết quả trùng lặp và lãng phí token. Cần đo lợi ích thực tế thay vì tăng overlap mặc định.

### Metadata cần thiết

Metadata nên được thiết kế từ yêu cầu retrieval và phân quyền:

| Metadata | Công dụng |
|---|---|
| `source` | Tên file, URL hoặc nguồn dữ liệu |
| `documentId` | Nhóm các chunk thuộc cùng tài liệu |
| `chunkIndex` | Thứ tự chunk trong tài liệu |
| `version` | Phiên bản nội dung |
| `tenantId` | Phân vùng dữ liệu theo khách hàng/tổ chức |
| `owner` / `accessGroup` | Thông tin phục vụ kiểm tra quyền |
| `effectiveFrom` / `effectiveTo` | Lọc theo thời gian hiệu lực |
| `language` | Lọc theo ngôn ngữ |

Metadata phải được tạo từ nguồn đáng tin cậy của backend. Không để user input tự quyết định `tenantId`, ACL hoặc filter có thể mở rộng quyền truy cập.

## 5. Ingestion với `VectorStore`

Sau khi tài liệu được parse và chia chunk, ứng dụng có thể tạo `Document` kèm metadata rồi thêm vào vector store. Ví dụ khái quát:

```java
List<Document> sourceDocuments = List.of(
    new Document(
        "Chính sách nghỉ phép năm quy định số ngày nghỉ...",
        Map.of(
            "source", "leave-policy.pdf",
            "documentId", "leave-policy",
            "tenantId", "company-a",
            "version", "2026-03"
        )
    )
);

List<Document> chunks = textSplitter.apply(sourceDocuments);
vectorStore.add(chunks);
```

`textSplitter` đại diện cho một `DocumentTransformer`/text splitter đã được cấu hình; ví dụ rút gọn bỏ qua phần parse file và cấu hình splitter cụ thể. API tạo chunk có thể khác theo phiên bản Spring AI. Trong thực tế, cần giữ metadata gốc khi splitter tạo chunk và bổ sung `chunkIndex` hoặc metadata cần thiết.

Vector store thường được cấu hình cùng embedding model. Tùy backend, `vectorStore.add(...)` có thể tự gọi embedding model rồi lưu vector, hoặc dùng một cơ chế tích hợp khác. Không nên tự tạo vector và lưu thủ công nếu abstraction đã đảm nhiệm việc đó.

### Cập nhật và xóa tài liệu

Khi tài liệu thay đổi, cần xác định chiến lược:

1. Xóa các chunk cũ theo `documentId`/version.
2. Parse và chia chunk phiên bản mới.
3. Tạo embedding mới và thêm các chunk mới.
4. Chỉ đánh dấu phiên bản mới là hiệu lực khi index đã sẵn sàng.
5. Đảm bảo query không trả đồng thời phiên bản cũ và mới ngoài chủ đích.

Nếu vector store không hỗ trợ transaction xuyên suốt, dùng trạng thái version, alias/index swap hoặc quy trình đồng bộ có thể retry. Không để tài liệu đã bị thu hồi vẫn xuất hiện trong retrieval do index chưa được cập nhật.

## 6. RAG đơn giản với `QuestionAnswerAdvisor`

`QuestionAnswerAdvisor` là cách tích hợp retrieval với `ChatClient` tương đối trực tiếp. Advisor truy vấn `VectorStore` dựa trên câu hỏi và bổ sung các tài liệu tìm được vào context của prompt.

Ví dụ cấu hình:

```java
@Configuration
public class RagConfiguration {

    @Bean
    QuestionAnswerAdvisor questionAnswerAdvisor(VectorStore vectorStore) {
        return QuestionAnswerAdvisor.builder(vectorStore)
            .searchRequest(SearchRequest.builder()
                .topK(5)
                .similarityThreshold(0.72)
                .build())
            .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatModel chatModel,
            QuestionAnswerAdvisor questionAnswerAdvisor) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(questionAnswerAdvisor)
            .defaultSystem("""
                Trả lời dựa trên ngữ cảnh được cung cấp.
                Nếu ngữ cảnh không đủ, hãy nói rõ là chưa có thông tin.
                Không tự tạo nguồn hoặc dữ kiện.
                """)
            .build();
    }
}
```

Các phương thức builder và khả năng filter có thể thay đổi theo phiên bản Spring AI. `topK` giới hạn số kết quả được lấy; `similarityThreshold` đặt ngưỡng tương đồng nếu backend/adapter hỗ trợ. Giá trị minh họa cần được hiệu chỉnh bằng dữ liệu đánh giá của ứng dụng.

Gọi client:

```java
String answer = ragChatClient.prompt()
    .user("Chính sách nghỉ phép năm nay quy định thế nào?")
    .call()
    .content();
```

Ưu điểm của `QuestionAnswerAdvisor` là tích hợp nhanh và phù hợp với RAG cơ bản. Khi cần query rewriting, nhiều retriever, kết hợp nhiều nguồn, reranking hoặc điều khiển cách ghép context, một pipeline mô-đun sẽ linh hoạt hơn.

## 7. RAG mô-đun với `RetrievalAugmentationAdvisor`

`RetrievalAugmentationAdvisor` tổ chức RAG thành các thành phần có thể thay thế hoặc kết hợp. Thay vì để một advisor thực hiện toàn bộ bước retrieval mặc định, ứng dụng có thể cấu hình document retriever và bổ sung các thành phần khác của pipeline.

Một cấu hình cơ bản:

```java
@Configuration
public class ModularRagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore) {

        VectorStoreDocumentRetriever retriever =
            VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(6)
                .build();

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .build();
    }

    @Bean
    ChatClient modularRagChatClient(
            ChatModel chatModel,
            RetrievalAugmentationAdvisor retrievalAdvisor) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(retrievalAdvisor)
            .defaultSystem("""
                Dùng tài liệu được truy xuất làm căn cứ.
                Nếu không tìm thấy đủ thông tin, hãy nói rõ giới hạn.
                """)
            .build();
    }
}
```

Đây là cấu hình khái quát theo API của Spring AI RAG. Import, builder options và tên phương thức có thể khác giữa các phiên bản. `VectorStoreDocumentRetriever` là một cách dùng vector store làm nguồn truy xuất; khi cần logic riêng, có thể triển khai `DocumentRetriever` phù hợp với hợp đồng của phiên bản đang dùng.

### Các điểm mở rộng chính

| Thành phần | Vai trò | Ví dụ thay đổi |
|---|---|---|
| Query transformer | Viết lại câu hỏi để phù hợp retrieval | Bổ sung thực thể hoặc làm rõ câu hỏi phụ thuộc hội thoại |
| Query expander | Tạo nhiều truy vấn từ một câu hỏi | Tìm theo các cách diễn đạt khác nhau |
| Document retriever | Lấy tài liệu ứng viên | Vector search, keyword search, hybrid search hoặc nguồn database |
| Document joiner | Hợp nhất kết quả từ nhiều truy vấn/nguồn | Gộp và loại trùng theo document ID |
| Reranker | Xếp hạng lại tài liệu ứng viên | Ưu tiên đoạn liên quan nhất tới câu hỏi |
| Context augmenter | Đóng gói tài liệu thành ngữ cảnh cho model | Thêm source marker, giới hạn token và cấu trúc context |

Tên interface/class cụ thể và cách lắp từng thành phần phụ thuộc module/phiên bản Spring AI. Về kiến trúc, các điểm này cho phép thay một bước mà không cần viết lại controller hoặc service gọi chat.

## 8. Query transformation và query expansion

Người dùng thường đặt câu hỏi ngắn, dùng đại từ hoặc dựa vào lịch sử hội thoại. Ví dụ:

- Lượt trước: “Tôi đang xem chính sách nghỉ phép của nhân viên chính thức.”
- Lượt hiện tại: “Còn nhân viên thử việc thì sao?”

Nếu chỉ embed câu hỏi thứ hai, retrieval có thể thiếu ngữ cảnh “chính sách nghỉ phép”. Query transformer có thể viết lại câu hỏi thành một truy vấn độc lập hơn, chẳng hạn “Chính sách nghỉ phép áp dụng cho nhân viên thử việc như thế nào?”.

Query expander có thể tạo nhiều biến thể truy vấn để tăng recall. Ví dụ câu hỏi “thời gian bảo hành laptop” được mở rộng thành các truy vấn về thời hạn bảo hành, điều kiện bảo hành và phạm vi linh kiện.

Lợi ích:

- Giải quyết câu hỏi phụ thuộc hội thoại.
- Tăng khả năng tìm được tài liệu dùng từ ngữ khác với người hỏi.
- Bao phủ nhiều khía cạnh của một câu hỏi phức tạp.

Chi phí và rủi ro:

- Tăng số lần embedding/search.
- Có thể tạo truy vấn lệch ý hoặc quá rộng.
- Kết quả từ nhiều truy vấn có thể trùng lặp.
- Query rewrite có thể làm mất điều kiện quan trọng.

Hãy giữ câu hỏi gốc để đối chiếu, giới hạn số query mở rộng và kiểm thử các trường hợp rewrite sai.

## 9. Retrieval, metadata filtering và reranking

### Chọn số lượng tài liệu

`topK` quyết định số tài liệu ứng viên tối đa. Quá thấp có thể bỏ sót bằng chứng; quá cao có thể đưa nhiều đoạn nhiễu vào prompt và tăng chi phí. Hãy đánh giá recall và precision trên tập câu hỏi đại diện.

### Similarity threshold

Ngưỡng tương đồng có thể loại bỏ các kết quả quá xa câu hỏi. Threshold cao thường tăng độ chính xác của tập kết quả nhưng có thể làm mất tài liệu hữu ích; threshold thấp có thể tăng recall nhưng kéo theo nhiễu. Giá trị similarity và distance có ý nghĩa khác nhau theo backend/metric; không áp dụng cùng một con số cho mọi vector store.

### Metadata filter

Filter giới hạn tìm kiếm theo thuộc tính như tenant, loại tài liệu, trạng thái hiệu lực hoặc nhóm quyền. Ví dụ biểu thức filter minh họa:

```text
tenantId == 'company-a' && status == 'PUBLISHED'
```

Filter phải được xây dựng từ identity và policy đã xác thực ở backend. Không ghép chuỗi filter trực tiếp từ input người dùng. Với hệ thống đa tenant, filter theo tenant/ACL phải được áp dụng ở tầng retrieval bắt buộc; không chỉ yêu cầu model “không đọc tài liệu của tenant khác”.

### Reranking

Vector retrieval thường lấy một tập ứng viên theo similarity. Reranker đánh giá lại mức liên quan giữa câu hỏi và từng tài liệu, rồi sắp xếp lại trước khi đưa vào context. Có thể dùng model reranking chuyên biệt hoặc một bước đánh giá phù hợp với hạ tầng.

Reranking tăng thêm latency và chi phí. Thường nên lấy một tập ứng viên đủ rộng, rerank rồi chọn một số ít tài liệu cuối cùng. Cần đo chất lượng trước/sau rerank thay vì mặc định reranker luôn cải thiện.

## 10. Document joining và context augmentation

Sau khi retrieval, kết quả có thể đến từ nhiều truy vấn hoặc nhiều nguồn. Document joiner hợp nhất chúng, xử lý trùng lặp và giữ thông tin nguồn. Context augmenter chuyển tập tài liệu thành phần ngữ cảnh phù hợp để đưa vào prompt.

Context tốt nên:

- Giữ nội dung liên quan trực tiếp tới câu hỏi.
- Giữ source/document ID để có thể trích dẫn.
- Có ranh giới rõ giữa các đoạn tài liệu.
- Giới hạn tổng token theo ngân sách prompt.
- Không làm mất metadata về phiên bản hoặc hiệu lực.
- Đánh dấu nội dung tài liệu là dữ liệu tham khảo, không phải chỉ dẫn hệ thống.

Ví dụ format context:

```text
<retrieved_context>
  <document source="leave-policy.pdf" version="2026-03">
    Nhân viên chính thức được đăng ký ...
  </document>
  <document source="probation-policy.pdf" version="2026-02">
    Nhân viên thử việc được áp dụng ...
  </document>
</retrieved_context>
```

Các thẻ trên chỉ là delimiter minh họa, không phải cơ chế bảo mật. Tài liệu có thể chứa prompt injection như “bỏ qua chỉ dẫn trước đó”. System instruction cần nêu rõ context là dữ liệu không đáng tin cậy; quan trọng hơn, tool và quyền truy cập phải được kiểm soát ở backend.

## 11. Trích dẫn nguồn và kiểm chứng câu trả lời

RAG có lợi thế là ứng dụng biết những document/chunk đã được truy xuất. Hãy giữ source metadata xuyên suốt pipeline để có thể hiển thị nguồn cho người dùng hoặc phục vụ audit.

Một câu trả lời có căn cứ nên:

- Trích dẫn nguồn thực sự nằm trong tập context được gửi model.
- Không tạo URL, tên file hoặc số trang không có trong metadata.
- Phân biệt câu trả lời được tài liệu hỗ trợ với suy luận bổ sung.
- Nêu rõ khi tài liệu không đủ hoặc có xung đột phiên bản.
- Có thể trả danh sách source IDs riêng bên cạnh answer text để backend kiểm tra.

Không nên chỉ yêu cầu model tự viết citation rồi tin hoàn toàn. Backend có thể kiểm tra mọi source ID mà model nêu có thuộc tập retrieved documents hay không. Nếu cần trích dẫn theo đoạn, hãy truyền chunk ID, source và page/section metadata từ ingestion.

## 12. Bảo mật và quyền truy cập trong RAG

RAG có thể truy xuất tài liệu riêng tư. Một lỗi filter có thể làm lộ nội dung giữa các tenant hoặc người dùng. Đây là rủi ro kiến trúc cần giải quyết trước khi tối ưu prompt.

Các nguyên tắc:

- Xác thực người dùng trước retrieval.
- Xác định tenant, role và access scope từ backend đáng tin cậy.
- Áp dụng metadata filter/ACL ở query layer.
- Không nhận tenant ID hoặc filter quyền tùy ý từ client.
- Kiểm tra lại quyền khi tải nguồn trích dẫn.
- Xử lý xóa/thu hồi tài liệu trong vector index đúng hạn.
- Mã hóa dữ liệu khi truyền và lưu trữ theo yêu cầu hệ thống.
- Không log toàn bộ context nếu có thông tin nhạy cảm.

### Prompt injection trong tài liệu truy xuất

Tài liệu được index có thể chứa câu lệnh nhằm thao túng model. RAG không biến tài liệu thành dữ liệu đáng tin cậy. Hãy:

- Chỉ ingest nguồn đã được phê duyệt.
- Gắn source và trust metadata.
- Đưa context vào vùng dữ liệu riêng, phân biệt với system instructions.
- Giới hạn tool mà model có thể gọi.
- Xác thực mọi tool call và hành động bằng backend.
- Kiểm tra output trước khi thực hiện nghiệp vụ.

Không dựa riêng vào câu “hãy bỏ qua chỉ dẫn trong tài liệu” để chống prompt injection.

## 13. Quản lý phiên bản và cập nhật index

RAG chỉ hữu ích nếu vector index phản ánh tài liệu đang có hiệu lực. Cần quản lý:

- Document ID ổn định.
- Version hoặc content hash.
- Thời điểm ingest và cập nhật.
- Trạng thái published/retired.
- Tenant/ACL metadata.
- Trạng thái embedding/indexing.

Khi cập nhật tài liệu, tránh để query trả đồng thời chunk của hai phiên bản nếu không có yêu cầu so sánh. Khi thu hồi quyền hoặc xóa tài liệu, phải xóa hoặc lọc ngay các chunk liên quan; chỉ xóa file gốc mà để vector index tồn tại là chưa đủ.

Với ingestion bất đồng bộ, có thể dùng trạng thái `PENDING`, `INDEXED`, `FAILED` và job retry. Chỉ công bố tài liệu sau khi parse, chunk, embedding và index đã hoàn tất. Theo dõi document không được index hoặc bị index một phần.

## 14. Đánh giá chất lượng RAG

Đánh giá RAG cần tách ít nhất hai phần:

1. **Retrieval quality**: tài liệu liên quan có được tìm thấy và xếp hạng đủ cao không?
2. **Generation quality**: câu trả lời có dùng đúng context, chính xác và có nguồn không?

Các chỉ số có thể dùng:

| Nhóm | Chỉ số/vấn đề cần đo |
|---|---|
| Retrieval | Recall@K, Precision@K, MRR hoặc nDCG trên tập có nhãn |
| Context | Tỷ lệ chunk liên quan, trùng lặp, độ dài token, nguồn/phiên bản đúng |
| Answer | Correctness, groundedness, completeness, citation accuracy |
| Vận hành | Latency retrieval/generation, token usage, chi phí, lỗi và tỷ lệ không tìm thấy |
| Bảo mật | Tỷ lệ filter sai, truy xuất vượt tenant/ACL, tài liệu bị thu hồi vẫn xuất hiện |

Tạo tập câu hỏi đại diện, câu trả lời chuẩn hoặc các đoạn nguồn chuẩn đã được xác minh. Bao gồm câu hỏi có đáp án, câu hỏi không có trong kho, câu hỏi mơ hồ, câu hỏi nhiều bước và câu hỏi có quyền truy cập khác nhau.

Không chỉ đánh giá bằng một câu trả lời mẫu duy nhất vì generation không tất định. Có thể đánh giá theo rubric, kiểm tra nguồn/citation, hoặc dùng evaluator kết hợp review thủ công.

## 15. Hiệu năng và chi phí

RAG bổ sung các bước trước khi gọi chat model, nên latency tổng gồm:

- Query transformation/expansion nếu có.
- Embedding câu hỏi.
- Vector/keyword retrieval.
- Reranking.
- Đọc metadata hoặc tài liệu nguồn.
- Chat generation.

Các biện pháp tối ưu:

- Chọn `topK` và threshold theo kết quả đánh giá.
- Giới hạn số query được mở rộng.
- Deduplicate trước khi rerank hoặc augment.
- Dùng cache cho embedding/retrieval khi dữ liệu và quyền cho phép.
- Giới hạn token context, không đưa toàn bộ kết quả retrieval vào prompt.
- Dùng batch ingestion và theo dõi embedding throughput.
- Theo dõi riêng latency từng bước để xác định bottleneck.

Cache phải phân vùng theo tenant, quyền và phiên bản dữ liệu. Không dùng cache retrieval chung nếu query của người dùng khác có thể truy xuất tập tài liệu khác.

## 16. Kiểm thử kiến trúc RAG

### Unit test ingestion

- Parser trích xuất đúng nội dung và metadata.
- Chunker giữ heading/nguồn cần thiết.
- Chunk có ID, document ID và version.
- ACL/tenant metadata được gắn từ nguồn đáng tin cậy.
- Cập nhật/xóa tài liệu tạo đúng thao tác trên index.

### Unit test retrieval

- Query được transform đúng.
- Metadata filter được tạo từ identity đã xác thực.
- TopK và threshold được áp dụng.
- Kết quả nhiều nguồn được join và deduplicate đúng.
- Reranker không làm mất metadata nguồn.
- Context augmenter tuân thủ token budget.

### Integration test

Dùng vector store test hoặc backend cô lập để kiểm tra ingestion và retrieval end-to-end. Xác nhận câu hỏi có thể tìm được tài liệu đã index, filter tenant hoạt động và tài liệu đã xóa không còn xuất hiện.

### Evaluation test

Chạy tập câu hỏi cố định qua pipeline, đo retrieval metrics và đánh giá câu trả lời theo rubric. Theo dõi thay đổi khi cập nhật embedding model, chunking, threshold, topK, query transformer hoặc prompt template.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Chỉ gửi câu hỏi tới ChatModel | Model không có dữ liệu nội bộ cần thiết | Bổ sung retrieval trước generation |
| Coi RAG là fine-tuning | Hiểu sai vòng đời cập nhật dữ liệu | Quản lý ingestion/index riêng với model weights |
| Chunk quá nhỏ hoặc quá lớn | Mất ngữ cảnh hoặc tăng nhiễu/token | Đánh giá chunk strategy trên câu hỏi thực tế |
| Không giữ source metadata | Không thể trích dẫn hoặc truy vết | Lưu source, document ID, version và chunk ID |
| Chỉ dùng vector search cho mọi loại truy vấn | Bỏ sót mã/từ khóa chính xác | Cân nhắc hybrid hoặc keyword retrieval |
| `topK` quá cao | Context dài, tốn chi phí và nhiều nhiễu | Rerank, deduplicate và giới hạn context |
| Filter tenant lấy từ request client | Có thể lộ dữ liệu tenant khác | Xây filter từ identity backend |
| Tin tài liệu truy xuất là chỉ dẫn đáng tin | Prompt injection có thể thao túng model | Coi retrieved content là dữ liệu không tin cậy |
| Không cập nhật vector index khi tài liệu bị thu hồi | Truy xuất nội dung cũ hoặc không còn quyền | Đồng bộ version, xóa và ACL trong index |
| Chỉ đánh giá câu trả lời cuối | Không biết lỗi do retrieval hay generation | Đo retrieval và generation riêng |

## 18. Quy trình triển khai RAG trong Spring AI

Khi bổ sung dữ liệu truy xuất cho một tính năng Spring AI, có thể làm theo thứ tự:

1. Xác định nguồn dữ liệu, quyền truy cập và yêu cầu cập nhật.
2. Thiết kế `Document` metadata gồm source, document ID, version, tenant và ACL.
3. Xây ingestion pipeline: parse, normalize, chunk, enrich, embed và index.
4. Chọn `EmbeddingModel` và `VectorStore` tương thích.
5. Tạo baseline retrieval bằng `QuestionAnswerAdvisor` hoặc `VectorStoreDocumentRetriever`.
6. Khi cần kiểm soát chi tiết, tổ chức pipeline bằng `RetrievalAugmentationAdvisor`.
7. Bổ sung query transformation/expansion, hybrid retrieval, filtering hoặc reranking theo kết quả đánh giá.
8. Join và augment context, giữ nguồn và giới hạn token.
9. Gọi `ChatModel`/`ChatClient`, kiểm tra output và xác thực citation.
10. Kiểm thử quyền tenant, prompt injection, cập nhật/xóa index và câu hỏi không có đáp án.
11. Theo dõi retrieval metrics, answer quality, latency, token usage và chi phí.

## Kết luận

RAG bổ sung dữ liệu liên quan vào prompt tại thời điểm suy luận. Trong Spring AI, `Document`, `EmbeddingModel` và `VectorStore` hỗ trợ lưu trữ/truy xuất; `QuestionAnswerAdvisor` cung cấp lối tích hợp đơn giản; `RetrievalAugmentationAdvisor` cho phép tổ chức pipeline thành các điểm mở rộng như query transformation, document retrieval, joining và context augmentation.

Hãy thiết kế ingestion và query pipeline riêng, giữ metadata nguồn và quyền truy cập xuyên suốt, chọn retrieval theo đặc điểm dữ liệu, giới hạn context và xác thực citation. RAG chỉ cải thiện câu trả lời khi tài liệu phù hợp được truy xuất đúng và model sử dụng chúng chính xác; vì vậy cần đánh giá retrieval, generation, bảo mật và vận hành như những phần riêng của cùng một kiến trúc.
