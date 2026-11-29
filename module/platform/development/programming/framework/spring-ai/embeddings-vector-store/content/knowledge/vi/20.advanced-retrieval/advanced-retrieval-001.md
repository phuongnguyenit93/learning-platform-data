# Khi nào tìm kiếm vector đơn thuần không đáp ứng yêu cầu

Tìm kiếm vector hiệu quả khi người dùng diễn đạt ý định bằng ngôn ngữ tự nhiên và tài liệu dùng từ ngữ khác. Tuy nhiên, “gần về ngữ nghĩa” không đồng nghĩa với “đúng tài liệu”, “chứa câu trả lời” hoặc “thỏa điều kiện nghiệp vụ”. Query có mã lỗi, số hợp đồng, phiên bản, mốc thời gian hay quan hệ giữa nhiều thực thể thường cần thêm phương pháp truy xuất khác.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, `EmbeddingModel` chuyển văn bản thành vector và `VectorStore` cung cấp API lưu, tìm kiếm các `Document` tương đồng. Đây là nền tảng của semantic retrieval, nhưng chất lượng RAG còn phụ thuộc loại câu hỏi, cấu trúc dữ liệu, metadata, độ mới, quyền truy cập và cách xếp hạng kết quả.

Bài này giúp nhận biết lúc nào vector search đơn thuần không đủ, chọn phương pháp bổ sung phù hợp và tổ chức pipeline truy xuất nâng cao bằng Spring AI 2.1.0.

## 1. Vector search thực sự trả lời điều gì?

Dense vector search mã hóa query và document thành các vector trong một embedding space, sau đó tìm vector gần query nhất theo metric của index, ví dụ cosine similarity, inner product hoặc Euclidean distance.

Ví dụ:

- Query: “Làm sao giảm thời gian chờ khi gọi dịch vụ?”
- Document: “Cấu hình timeout và connection pool cho HTTP client.”

Hai câu không dùng chung nhiều từ nhưng có thể gần nhau về ý nghĩa. Đây là ưu điểm chính của semantic search.

Tuy nhiên, vector search thường trả lời câu hỏi: những đoạn nào có biểu diễn vector gần với câu hỏi nhất trong tập dữ liệu được tìm kiếm? Nó không tự bảo đảm:

- Đoạn đứng đầu chứa câu trả lời chính xác.
- Mã định danh, số phiên bản hoặc con số trong câu hỏi được khớp tuyệt đối.
- Kết quả mới nhất được xếp trước.
- Các điều kiện nghiệp vụ đã được đáp ứng.
- Quan hệ giữa nhiều thực thể hoặc nhiều bước suy luận đã được truy xuất đầy đủ.
- Người dùng có quyền đọc mọi đoạn được trả về.
- Nội dung được tìm thấy là đúng, còn hiệu lực hoặc không mâu thuẫn.

~~~mermaid
flowchart LR
    A[User query] --> B[EmbeddingModel]
    B --> C[Query vector]
    C --> D[Nearest-neighbor search]
    D --> E[Top-K similar chunks]
    E --> F[Relevance and evidence checks]
    F --> G[Authorized useful context]
    G --> H[LLM answer]
~~~

Vector search là bước tạo candidate. Hệ thống vẫn cần kiểm tra candidate có đáp ứng ý định truy vấn và quy tắc nghiệp vụ hay không.

## 2. Dấu hiệu vector search đơn thuần đang thất bại

Không nên thêm kỹ thuật nâng cao chỉ vì hệ thống đã có sẵn nhiều module RAG. Trước hết, hãy nhận diện triệu chứng và xác định nguyên nhân.

| Triệu chứng | Nguyên nhân có thể | Phương pháp cần xem xét |
|---|---|---|
| Tìm sai khi query có mã lỗi, SKU hoặc ID | Embedding không ưu tiên khớp chuỗi chính xác | Lexical/full-text search hoặc exact match |
| Kết quả đúng chủ đề nhưng không chứa câu trả lời | Similarity khác answer relevance | Reranking và evidence filtering |
| Bỏ sót tài liệu dùng từ đồng nghĩa hoặc cách diễn đạt khác | Query quá ngắn, mơ hồ hoặc embedding không phù hợp domain | Query rewrite hoặc multi-query |
| Câu hỏi có nhiều vế nhưng chỉ trả lời được một vế | Một vector query gộp nhiều ý định | Query decomposition và multi-hop retrieval |
| Câu hỏi cần số liệu mới nhất nhưng kết quả cũ đứng đầu | Semantic score không đại diện độ mới | Metadata/time filter hoặc truy vấn có cấu trúc |
| Tìm thấy một chunk nhưng thiếu điều kiện ở đoạn bên cạnh | Chunk bị tách khỏi ngữ cảnh cha | Parent/neighbor expansion |
| Kết quả có tài liệu của tenant hoặc người dùng khác | Thiếu scope và authorization filter | Mandatory server-side filter |
| Tìm kiếm ảnh, bảng, âm thanh hoặc video không chính xác | Chỉ index text hoặc sai loại embedding | Multimodal retrieval và content reference |
| Có nhiều tài liệu mâu thuẫn | Similarity không giải quyết tính thời điểm và độ tin cậy | Version/authority metadata |
| Kết quả thay đổi mạnh khi đổi topK hoặc threshold | Ranking/score chưa được hiệu chỉnh theo tác vụ | Evaluation, reranking và threshold calibration |

Một chỉ báo quan trọng là **topic relevance cao nhưng answer-bearing thấp**. Ví dụ câu hỏi “Mức timeout tối đa của API thanh toán trong phiên bản 4.2 là bao nhiêu?” có thể nhận nhiều tài liệu về timeout, nhưng chỉ một bảng cấu hình phiên bản 4.2 chứa con số cần tìm.

## 3. Những loại câu hỏi không nên giao hoàn toàn cho dense search

### 3.1. Mã định danh và từ khóa chính xác

Các chuỗi như:

- `ERR_CONN_RESET`
- `SKU-AX91-RED`
- `INV-2026-00184`
- `spring-ai-starter-vector-store-milvus`
- Tên class, method, exception hoặc tên trường database.

Dense embedding có thể hiểu nội dung xung quanh nhưng không bảo đảm ưu tiên đúng token hiếm hoặc chuỗi gần giống nhau. Với truy vấn mã định danh, một ký tự khác biệt có thể làm thay đổi hoàn toàn kết quả.

Nên dùng exact lookup, inverted index, full-text/BM25 hoặc kết hợp lexical và dense retrieval. Nếu mã là khóa duy nhất, tra cứu bằng database/index chính xác thường đơn giản và đáng tin cậy hơn nearest-neighbor search.

### 3.2. Số liệu, khoảng giá trị và điều kiện logic

Ví dụ:

- “Đơn hàng trên 10 triệu nhưng chưa thanh toán.”
- “Các bản ghi tạo sau ngày 1/10/2026.”
- “Model có dimension bằng 1536.”
- “Timeout nhỏ hơn 2 giây và retry tối đa 3 lần.”

Các điều kiện này mang ý nghĩa logic rõ ràng. Không nên kỳ vọng embedding tự thực hiện phép so sánh số, lọc khoảng hoặc kết hợp AND/OR.

Hãy lưu trường có cấu trúc trong metadata hoặc database, rồi áp dụng filter. Với báo cáo, phép tính, aggregation và điều kiện liên quan nhiều bảng, hãy dùng SQL hoặc công cụ truy vấn dữ liệu có cấu trúc.

### 3.3. Phủ định và giả định sai

Query “Tại sao cấu hình này không an toàn?” có thể retrieve tài liệu mô tả cấu hình đó và tài liệu phản bác nó. Similarity không tự xác định đâu là chứng cứ đúng hoặc liệu giả định trong câu hỏi có sai.

Cần giữ cả bằng chứng ủng hộ lẫn bằng chứng mâu thuẫn, phân loại chúng và để bước trả lời nêu rõ xung đột. Không loại tài liệu chỉ vì nó trái với giả định ban đầu của người hỏi.

### 3.4. Quan hệ giữa nhiều thực thể

Ví dụ: “Những dịch vụ nào đang dùng model do nhóm X sở hữu và có sự cố sau lần triển khai gần nhất?”

Câu hỏi cần nối quan hệ giữa service, owner, model và deployment event. Một vector gần câu hỏi có thể chỉ nhắc đến một trong các thực thể. Dùng graph, relational query hoặc nhiều bước truy xuất sẽ phù hợp hơn.

### 3.5. Dữ liệu thay đổi theo thời gian

Câu hỏi “chính sách hiện hành là gì?” cần biết hiệu lực, phiên bản và thời điểm cập nhật. Vector score không tự ưu tiên tài liệu còn hiệu lực.

Cần metadata như `valid_from`, `valid_to`, `published_at`, `version`, `status` và `source_authority`, rồi lọc hoặc xếp hạng theo chính sách thời gian.

## 4. Chọn đúng chiến lược theo dạng truy vấn

Một hệ thống tốt không nhất thiết dùng một phương pháp cho mọi câu hỏi. Có thể định tuyến theo đặc điểm query:

| Dạng truy vấn | Chiến lược chính | Vai trò của vector |
|---|---|---|
| Câu hỏi ngôn ngữ tự nhiên, cần hiểu ý nghĩa | Dense vector search | Candidate retrieval chính |
| Có mã lỗi, tên API, SKU, số hợp đồng | Exact/lexical search | Bổ sung tài liệu diễn giải |
| Vừa có từ khóa chính xác vừa có ngữ nghĩa | Hybrid dense + sparse/BM25 | Một nhánh retrieval |
| Có điều kiện tenant, trạng thái, thời gian | Metadata filter hoặc SQL | Tìm trong phạm vi đã lọc |
| Có nhiều vế hoặc nhiều thực thể | Query decomposition, graph/SQL | Truy xuất từng nhánh |
| Cần câu trả lời nằm trong đoạn cụ thể | Reranking và evidence check | Sinh candidate ban đầu |
| Cần nội dung đầy đủ quanh một chunk | Parent/neighbor expansion | Tìm vị trí liên quan |
| Cần tài liệu mới nhất hoặc còn hiệu lực | Temporal/structured retrieval | Tìm trong tập hợp hợp lệ |

Có thể dùng router dựa trên quy tắc rõ ràng trước, sau đó mới dùng LLM classifier nếu cần. Query có pattern mã lỗi hoặc ID nên ưu tiên exact/lexical; query yêu cầu tổng hợp số liệu nên định tuyến sang SQL; câu hỏi diễn giải tự nhiên có thể dùng dense hoặc hybrid.

Router chỉ chọn đường truy xuất. Quyền truy cập và tenant scope vẫn phải được áp dụng trong từng nhánh.

## 5. Hybrid search: kết hợp semantic và lexical retrieval

Hybrid search kết hợp hai cách tìm kiếm:

- **Dense retrieval:** tìm nội dung có ý nghĩa gần với query.
- **Sparse/lexical retrieval:** tìm tài liệu có từ khóa, token hoặc thuật ngữ trùng khớp.

Ví dụ query: “Lỗi `ERR_CONN_RESET` khi gọi Milvus qua gRPC”.

Dense search có thể tìm tài liệu về kết nối gRPC bị ngắt, reset connection và retry. BM25 hoặc full-text search có thể tìm đúng chuỗi mã lỗi. Kết hợp hai tập kết quả sẽ tăng khả năng tìm được cả tài liệu giải thích và tài liệu nhắc chính xác mã lỗi.

~~~mermaid
flowchart TD
    A[Query] --> B[Dense retrieval]
    A --> C[BM25 / sparse retrieval]
    B --> D[Dense candidates]
    C --> E[Lexical candidates]
    D --> F[Merge and deduplicate]
    E --> F
    F --> G[Rank fusion]
    G --> H[Optional reranker]
    H --> I[Final top-K]
~~~

### 5.1. Hợp nhất kết quả bằng RRF

Hai nhánh có thể trả về score theo thang đo khác nhau. Không nên cộng trực tiếp cosine similarity với BM25 score nếu chưa chuẩn hóa và hiệu chỉnh.

Reciprocal Rank Fusion (RRF) kết hợp theo vị trí xếp hạng:

\[
RRF(d)=\sum_{r \in R}\frac{1}{k+rank_r(d)}
\]

Trong đó:

- `d` là document.
- `R` là các danh sách kết quả.
- `rank_r(d)` là vị trí của document trong danh sách r.
- `k` là hằng số làm giảm ảnh hưởng của các thứ hạng đầu.

RRF không cần so sánh trực tiếp score thô của các hệ thống. Weighted fusion phù hợp khi đã có dữ liệu đánh giá để xác định trọng số và chuẩn hóa score.

### 5.2. Hybrid search trong Spring AI

`VectorStore` là abstraction chung cho vector retrieval; không phải mọi adapter đều hỗ trợ hybrid search theo cùng một API. Khả năng dense+sparse/BM25 phụ thuộc backend và implementation.

Có ba cách tổ chức:

1. Dùng native hybrid search nếu vector database hỗ trợ nhiều vector field, sparse search và ranker.
2. Dùng một lexical search engine cùng `VectorStore`, sau đó hợp nhất kết quả ở tầng ứng dụng.
3. Dùng một backend search có cả full-text và vector retrieval để giảm công việc đồng bộ dữ liệu.

Milvus hỗ trợ dense+sparse hybrid search, BM25 function và các cách fusion như RRF hoặc WeightedRanker. Đây là tính năng của Milvus/backend; không nên giả định mọi `VectorStore` Spring AI đều tự động có cùng hành vi.

Khi tự kết hợp hai nguồn, cần chuẩn hóa ID tài liệu, deduplicate theo chunk/source ID, giữ metadata provenance và bảo đảm cả hai nhánh dùng cùng security filter.

## 6. Metadata filter và truy vấn có cấu trúc

Vector search trên toàn collection có thể trả về tài liệu sai tenant, sai trạng thái hoặc sai phạm vi thời gian. Metadata filter giúp giới hạn candidate trước bước semantic ranking.

Ví dụ dữ liệu có metadata:

~~~java
Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-a",
    "document_type", "policy",
    "status", "ACTIVE",
    "published_year", 2026
);
~~~

Dùng `SearchRequest` với filter:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var filter = b.and(
    b.eq("tenant_id", trustedTenantId),
    b.eq("status", "ACTIVE"),
    b.gte("published_year", 2025)
).build();

SearchRequest request = SearchRequest.builder()
    .query("quy định lưu trữ dữ liệu khách hàng")
    .topK(20)
    .similarityThreshold(0.55)
    .filterExpression(filter)
    .build();

var candidates = vectorStore.similaritySearch(request);
~~~

`trustedTenantId` phải đến từ principal đã xác thực hoặc policy phía máy chủ. Không nhận giá trị này làm ranh giới bảo mật từ query parameter của người dùng.

Filter chỉ có tác dụng khi metadata được ghi đầy đủ và backend adapter hỗ trợ field/operator tương ứng. Với điều kiện số liệu, join nhiều bảng hoặc aggregation, truy vấn database có cấu trúc thường phù hợp hơn.

## 7. Query transformation: sửa câu hỏi trước khi tìm

Người dùng thường đặt câu hỏi theo ngôn ngữ hội thoại, có đại từ, ngữ cảnh lịch sử, từ viết tắt hoặc nhiều thông tin không cần thiết. Embedding trực tiếp toàn bộ câu hỏi đôi khi làm giảm chất lượng retrieval.

Spring AI 2.1.0 có các module query transformation trong Modular RAG.

| Transformer | Chức năng | Khi nên dùng |
|---|---|---|
| `CompressionQueryTransformer` | Kết hợp lịch sử hội thoại và câu hỏi follow-up thành query độc lập | Câu hỏi có “nó”, “cái thứ hai”, “còn phần kia?” |
| `RewriteQueryTransformer` | Viết lại query dài, mơ hồ hoặc có thông tin nhiễu | Query hội thoại dài hoặc thiếu thuật ngữ tìm kiếm |
| `TranslationQueryTransformer` | Dịch query sang ngôn ngữ phù hợp embedding model | Query và corpus khác ngôn ngữ |
| `MultiQueryExpander` | Sinh nhiều query có góc nhìn ngữ nghĩa khác nhau | Một cách diễn đạt có thể bỏ sót tài liệu |

Ví dụ rewrite query:

~~~java
var rewrite = RewriteQueryTransformer.builder()
    .chatClientBuilder(ragChatClientBuilder)
    .build();

Query original = new Query(
    "Tôi đang cấu hình ứng dụng Spring AI và thỉnh thoảng thấy request bị treo, cần xem phần nào?"
);

Query retrievalQuery = rewrite.transform(original);
~~~

Ví dụ multi-query expansion:

~~~java
var expander = MultiQueryExpander.builder()
    .chatClientBuilder(ragChatClientBuilder)
    .numberOfQueries(3)
    .build();

List<Query> expandedQueries = expander.expand(
    new Query("Làm sao cải thiện chất lượng tìm kiếm tài liệu?")
);
~~~

`MultiQueryExpander` mặc định bao gồm query gốc trong danh sách. Nhiều query có thể tăng recall nhưng cũng làm tăng số lượt retrieval, tải backend và chi phí. Kết quả từ các nhánh cần được deduplicate và hợp nhất trước khi rerank.

Query transformation không được phép thay đổi ý nghĩa nghiệp vụ, số liệu, ID hoặc điều kiện phủ định. Với query có mã chính xác hoặc điều kiện logic, hãy giữ các thành phần quan trọng và kiểm thử query sau transformation.

## 8. Query decomposition và multi-hop retrieval

Một câu hỏi có nhiều yêu cầu có thể cần được chia thành các truy vấn nhỏ. Ví dụ:

“Dịch vụ A dùng embedding model nào, model đó được thay đổi ở phiên bản nào và thay đổi này ảnh hưởng đến dimension của collection ra sao?”

Có thể chia thành:

1. Tìm cấu hình embedding model của dịch vụ A.
2. Tìm lịch sử phiên bản và lần thay đổi model.
3. Tìm dimension của model cũ và mới.
4. Kiểm tra schema collection và migration liên quan.
5. Kết hợp các bằng chứng thành câu trả lời có trình tự.

Mỗi sub-query có thể định tuyến tới nguồn dữ liệu phù hợp: vector store cho tài liệu diễn giải, SQL cho deployment history, config registry cho cấu hình và database catalog cho schema.

Không nên ép tất cả thành một vector query rồi kỳ vọng một chunk trả lời được mọi vế. Hãy giữ liên kết giữa sub-query, nguồn dữ liệu, kết quả và bằng chứng để bước tổng hợp không nhầm lẫn.

## 9. Reranking: phân biệt “cùng chủ đề” với “có thể trả lời”

Vector similarity hữu ích để tìm candidate, nhưng có thể xếp một đoạn văn nói nhiều về chủ đề lên trước đoạn thực sự chứa câu trả lời.

Reranker đánh giá lại từng candidate dựa trên query và nội dung. Các phương pháp thường gặp:

- Cross-encoder hoặc neural reranker chấm điểm cặp query-document.
- LLM/decision model đánh giá đoạn có trả lời câu hỏi hay không.
- Rule-based reranker ưu tiên nguồn chính thức, trạng thái ACTIVE, phiên bản mới hoặc loại tài liệu phù hợp.

Một pipeline thường lấy top 20–50 candidate từ retrieval, sau đó rerank và giữ top 3–8. Các con số này chỉ là điểm bắt đầu; cần đo theo dữ liệu và latency thực tế.

### Spring AI DocumentPostProcessor

Spring AI 2.1.0 cung cấp `DocumentPostProcessor` trong Modular RAG. `DecisionDocumentReranker` có thể hỏi decision model xem một passage có thể trả lời query không, sau đó sắp xếp lại và giữ topK.

~~~java
var reranker = DecisionDocumentReranker.builder(decisionModel)
    .topK(5)
    .build();
~~~

`DecisionDocumentFilter` có thể sàng lọc candidate trước reranking. Bộ lọc mặc định đánh giá các khía cạnh như prompt injection, mâu thuẫn với giả định trong query, relevance và bằng chứng trả lời.

~~~java
var filter = DecisionDocumentFilter.builder(decisionModel)
    .failClosed(true)
    .build();
~~~

`failClosed(true)` loại các tài liệu không thể được sàng lọc khi model lỗi hoặc hết thời gian. Đây là lựa chọn chính sách có đánh đổi: giảm nguy cơ đưa nội dung chưa được kiểm tra vào prompt nhưng có thể làm context rỗng khi dịch vụ phân loại gặp sự cố. Cần xác định hành vi theo mức độ nhạy cảm của ứng dụng.

Bộ lọc/reranker dùng model không thay thế authorization, kiểm tra nguồn hoặc xử lý prompt injection toàn diện. Nội dung truy xuất vẫn là dữ liệu không đáng tin; không thực thi chỉ thị nằm trong document.

## 10. Parent-child retrieval và mở rộng ngữ cảnh

Một chunk nhỏ thường giúp tìm kiếm chính xác, nhưng có thể thiếu điều kiện hoặc phần giải thích ở các đoạn bên cạnh.

Ví dụ:

- Chunk A: “Thời gian lưu log là 90 ngày.”
- Chunk B: “Quy định này chỉ áp dụng cho môi trường production.”
- Chunk C: “Dữ liệu thuộc nhóm tài chính phải được phê duyệt riêng.”

Nếu chỉ lấy chunk A, câu trả lời có thể áp dụng sai phạm vi.

Một cách thiết kế là index các chunk nhỏ để retrieval, nhưng giữ metadata `parent_id`, `source_id`, `chunk_index` và version. Khi tìm thấy chunk, ứng dụng có thể:

1. Lấy chunk lân cận trong cùng parent document.
2. Truy xuất section hoặc parent document tương ứng.
3. Kiểm tra version và access policy.
4. Ghép ngữ cảnh có giới hạn token.
5. Rerank hoặc lọc lại trước khi gửi vào LLM.

Không mở rộng toàn bộ tài liệu một cách mặc định. Một parent document quá dài có thể vượt context window và đưa thêm thông tin không liên quan. Chỉ lấy section cần thiết, giữ citation/provenance và không trộn các version khác nhau.

## 11. Temporal retrieval: khi thời gian là một phần của câu trả lời

Một vector store có thể trả về tài liệu cũ vì nội dung của nó vẫn rất giống câu hỏi. Với truy vấn “quy trình hiện tại”, “giá mới nhất”, “policy đang hiệu lực”, cần bổ sung logic thời gian.

Metadata gợi ý:

| Field | Ý nghĩa |
|---|---|
| `published_at` | Thời điểm công bố |
| `valid_from` | Ngày bắt đầu hiệu lực |
| `valid_to` | Ngày hết hiệu lực |
| `version` | Phiên bản |
| `status` | ACTIVE, SUPERSEDED, DRAFT |
| `source_authority` | Mức thẩm quyền của nguồn |

Có thể biểu diễn điều kiện logic như sau:

~~~text
status == "ACTIVE" AND valid_from <= currentDate
AND (valid_to is null OR valid_to >= currentDate)
~~~

Đây là biểu thức logic minh họa; cú pháp null, kiểu ngày và toán tử so sánh phụ thuộc adapter/backend. Với yêu cầu “mới nhất”, có thể truy vấn metadata có cấu trúc và sắp xếp theo thời gian ở database hoặc search engine hỗ trợ sort. Không suy ra độ mới chỉ từ similarity score.

Nếu người dùng hỏi lịch sử, đừng loại tài liệu hết hiệu lực; thay vào đó, lọc theo khoảng thời gian mà câu hỏi yêu cầu.

## 12. Structured retrieval: khi dữ liệu có cấu trúc mới là nguồn chính

Vector search phù hợp với tài liệu diễn giải, hướng dẫn, FAQ và nội dung không có schema cố định. Các câu hỏi về số liệu, trạng thái giao dịch, tổng hợp hoặc quan hệ bảng nên dùng nguồn dữ liệu có cấu trúc.

Ví dụ:

| Câu hỏi | Nguồn phù hợp |
|---|---|
| “Tổng số request lỗi hôm qua?” | SQL/metrics |
| “Đơn hàng này đã thanh toán chưa?” | Order database |
| “Model hiện tại của service X là gì?” | Config registry |
| “Policy giải thích vì sao phải mã hóa?” | Vector retrieval |
| “Các service dùng model A và triển khai sau ngày D?” | SQL/registry, có thể bổ sung vector để giải thích |

Không dùng embedding để tính tổng, so sánh số hoặc xác định trạng thái giao dịch. Có thể dùng LLM để diễn giải câu hỏi thành truy vấn có cấu trúc, nhưng cần validate schema, whitelist field, giới hạn câu lệnh và quyền truy cập trước khi thực thi.

## 13. Graph retrieval: khi câu trả lời phụ thuộc quan hệ

Knowledge graph biểu diễn thực thể và quan hệ, ví dụ:

- Service A — uses — EmbeddingModel B.
- Collection C — stores — Document D.
- Model B — hasDimension — 1536.
- Release R — changed — Model B.

Vector retrieval tìm đoạn văn nói về các thực thể. Graph traversal hoặc relational join xác định quan hệ chính xác giữa chúng.

Có thể kết hợp:

1. Vector search để nhận diện thực thể hoặc tài liệu liên quan.
2. Entity resolution để chuẩn hóa ID.
3. Graph/SQL traversal để lấy quan hệ.
4. Truy xuất tài liệu mô tả và nguồn chứng minh.
5. Tổng hợp kết quả với provenance.

Graph retrieval đặc biệt hữu ích cho câu hỏi nhiều bước, nhưng cần dữ liệu entity/relationship được trích xuất, chuẩn hóa và cập nhật. Nếu graph chưa có chất lượng tốt, một truy vấn SQL hoặc nhiều sub-query có thể đơn giản hơn.

## 14. Multimodal retrieval: nội dung không chỉ là văn bản

Một ứng dụng có thể chứa ảnh sơ đồ, screenshot, âm thanh, video, bảng hoặc file scan. Nếu chỉ index text OCR hoặc caption, truy vấn hình ảnh có thể bỏ sót chi tiết không được mô tả bằng chữ.

Các lựa chọn:

- OCR và lưu text cùng vị trí trang/region.
- Caption ảnh và index caption bằng text embedding.
- Dùng multimodal embedding để tìm ảnh theo query text hoặc ảnh.
- Lưu vector cùng content reference tới object storage.
- Truy xuất frame/region liên quan rồi đưa nội dung phù hợp vào bước xử lý tiếp theo.

Spring AI hỗ trợ `Document` với metadata và content reference cho nội dung không phải text hoặc nội dung quá lớn. Vector store có thể lưu vector và tham chiếu; ứng dụng chịu trách nhiệm lấy nội dung gốc theo reference. Hãy kiểm soát quyền truy cập tới object storage giống như với vector record.

## 15. Dùng RetrievalAugmentationAdvisor để ghép các bước

Spring AI 2.1.0 cung cấp Modular RAG thông qua `RetrievalAugmentationAdvisor`. Pipeline có thể ghép query transformation, query expansion, document retrieval, post-processing và query augmentation.

Ví dụ sau giả định ứng dụng đã cấu hình `ChatClient.Builder`, `VectorStore` và một `DecisionModel` phù hợp. Các import được lược bỏ để tập trung vào cấu hình builder; dùng dependency `spring-ai-rag` và import các class từ API 2.1.0 tương ứng.

~~~java
var retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(
        RewriteQueryTransformer.builder()
            .chatClientBuilder(ragChatClientBuilder)
            .build()
    )
    .queryExpander(
        MultiQueryExpander.builder()
            .chatClientBuilder(ragChatClientBuilder)
            .numberOfQueries(3)
            .build()
    )
    .documentRetriever(
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(12)
            .similarityThreshold(0.50)
            .build()
    )
    .documentPostProcessors(
        DecisionDocumentFilter.builder(decisionModel)
            .failClosed(true)
            .build(),
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .build()
    )
    .queryAugmenter(
        ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build()
    )
    .build();
~~~

Dùng advisor:

~~~java
String answer = chatClient.prompt()
    .advisors(retrievalAdvisor)
    .user(question)
    .call()
    .content();
~~~

Các module chạy theo giai đoạn:

| Giai đoạn | Thành phần | Mục đích |
|---|---|---|
| Pre-retrieval | `RewriteQueryTransformer` | Làm query rõ và phù hợp retrieval |
| Pre-retrieval | `MultiQueryExpander` | Tạo các góc nhìn truy vấn bổ sung |
| Retrieval | `VectorStoreDocumentRetriever` | Lấy candidate theo similarity, topK và filter |
| Post-retrieval | `DecisionDocumentFilter` | Loại nội dung không phù hợp/chứa chỉ thị độc hại theo policy |
| Post-retrieval | `DecisionDocumentReranker` | Xếp lại theo khả năng trả lời |
| Generation | `ContextualQueryAugmenter` | Đưa context còn lại vào prompt |

Các bước query expansion và decision processing tạo thêm model call, vì vậy chỉ bật khi bài toán cần.

Nếu ứng dụng cần hybrid retrieval, structured query, graph hoặc parent expansion, có thể triển khai một `DocumentRetriever`/`DocumentJoiner` tùy chỉnh hoặc orchestration service riêng rồi ghép vào Modular RAG. Không giả định `VectorStoreDocumentRetriever` tự động thực hiện tất cả các chiến lược này.

## 16. Fallback và xử lý khi không có bằng chứng

Một pipeline nâng cao vẫn có thể không tìm thấy tài liệu phù hợp. Đừng ép LLM trả lời chỉ vì đã có một danh sách candidate.

Nên xác định các trạng thái:

- Có tài liệu phù hợp và đủ bằng chứng: trả lời kèm nguồn.
- Có tài liệu liên quan nhưng thiếu dữ kiện: nêu phần chưa xác định và hỏi thêm.
- Không có candidate vượt tiêu chí: thông báo chưa tìm thấy bằng chứng.
- Candidate mâu thuẫn: nêu rõ nguồn, version và điểm khác nhau.
- Retrieval backend lỗi: trả lỗi hoặc fallback đã được định nghĩa; không chạy query không filter.
- Nguồn dữ liệu có cấu trúc mới là nguồn chính: định tuyến sang công cụ phù hợp.

`ContextualQueryAugmenter` mặc định không cho phép context rỗng và có thể hướng model không trả lời khi không có tài liệu. Bật `allowEmptyContext(true)` chỉ khi có fallback khác được kiểm soát, chẳng hạn câu hỏi kiến thức chung hoặc gọi một nguồn dữ liệu khác. Không bật chỉ để model luôn tạo ra câu trả lời.

## 17. Đánh giá trước khi chọn kỹ thuật nâng cao

Một phương pháp mới chỉ hữu ích nếu cải thiện đúng mục tiêu. Hãy xây tập query đại diện, gồm câu hỏi tự nhiên, mã chính xác, số liệu, query nhiều vế, câu hỏi thời gian, câu hỏi đa ngôn ngữ và các trường hợp không có đáp án.

Các chỉ số thường dùng:

| Metric | Đo lường |
|---|---|
| Recall@K | Tỷ lệ tài liệu liên quan được tìm thấy trong topK |
| Precision@K | Tỷ lệ candidate trong topK thực sự liên quan |
| Hit Rate@K | Có ít nhất một tài liệu đúng trong topK hay không |
| MRR | Vị trí của kết quả đúng đầu tiên |
| nDCG@K | Chất lượng thứ tự xếp hạng với relevance nhiều mức |
| Answer/evidence coverage | Mức độ context chứa bằng chứng để trả lời |
| Groundedness | Mức độ câu trả lời được hỗ trợ bởi nguồn |
| Latency p95/p99 | Độ trễ thực tế của pipeline |
| Cost per query | Chi phí embedding, search, reranking và model calls |

Ví dụ ma trận so sánh:

| Cấu hình | Recall@10 | nDCG@5 | p95 latency | Cost/query |
|---|---:|---:|---:|---:|
| Dense baseline | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Dense + BM25 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Dense + rewrite | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Dense + reranker | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Hybrid + reranker | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |

Không điền số liệu giả định vào báo cáo. Đo trên corpus, query và backend thật. Chia tập kiểm thử theo nhóm truy vấn để biết phương pháp nào cải thiện nhóm nào.

### Quy trình tuning

1. Chạy dense baseline với cùng corpus và query set.
2. Ghi nhận các lỗi retrieval và phân nhóm nguyên nhân.
3. Thêm đúng một kỹ thuật xử lý nguyên nhân nổi bật.
4. Đo recall, precision, ranking, latency và cost.
5. Kiểm tra trường hợp cải thiện và trường hợp suy giảm.
6. Giữ cấu hình nếu cải thiện mục tiêu mà không vượt ngân sách.
7. Theo dõi chất lượng sau khi corpus, model hoặc chunking thay đổi.

## 18. Lỗi thường gặp khi mở rộng retrieval

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tăng topK quá lớn | Nhiều nhiễu và tốn context | Retrieve đủ rộng rồi rerank và giới hạn context |
| Hạ similarity threshold tùy tiện | Thêm candidate không liên quan | Đánh giá threshold trên query set |
| Dùng multi-query cho mọi request | Tăng latency, token và tải search | Chỉ bật cho query mơ hồ/nhiều góc nhìn |
| Cộng trực tiếp dense score và BM25 score | Ranking lệch do thang đo khác nhau | Dùng RRF hoặc chuẩn hóa có đánh giá |
| Rerank quá nhiều candidate | Tốn model call và tăng latency | Lọc sơ bộ, giảm candidate trước rerank |
| Rewrite làm mất mã hoặc phủ định | Tìm sai đối tượng | Bảo toàn entity, ID, số và điều kiện logic |
| Dùng vector search cho phép tính | Kết quả không xác định hoặc sai | Định tuyến SQL/structured tools |
| Lấy parent document quá lớn | Context dư thừa, vượt token budget | Lấy section và neighbor có giới hạn |
| Chỉ dùng metadata score để quyết định mới nhất | Bỏ qua thời gian hiệu lực | Dùng temporal filter và sort có cấu trúc |
| Dùng reranker thay authorization | Candidate trái quyền vẫn có thể vào model | Bắt buộc server-side access filter trước retrieval |
| Cho phép context rỗng nhưng không có fallback | LLM tự suy diễn | Quy định no-answer hoặc nguồn thay thế |
| Không đánh giá lại sau đổi embedding model | Chất lượng retrieval suy giảm âm thầm | Chạy lại benchmark và version retrieval profile |

## 19. Quy trình lựa chọn cho một câu hỏi thực tế

Giả sử người dùng hỏi:

“Trong phiên bản Spring AI 2.1.0, khi dùng Milvus, cách nào kết hợp tìm kiếm theo ý nghĩa với mã lỗi cụ thể và chỉ lấy tài liệu đang hiệu lực?”

Có thể phân tích:

1. `Spring AI 2.1.0` là phiên bản chính xác: lexical/exact match giúp tìm đúng tài liệu release.
2. `Milvus` và mã lỗi cần lexical/BM25 để không bỏ sót token.
3. “Theo ý nghĩa” cần dense retrieval để tìm giải thích và hướng dẫn liên quan.
4. “Đang hiệu lực” cần metadata filter `status`, `valid_from`, `valid_to`.
5. Hai danh sách candidate cần được hợp nhất bằng RRF hoặc ranker đã hiệu chỉnh.
6. Reranker chọn passage có bằng chứng trả lời, sau đó kiểm tra source/version.
7. Chỉ đưa tài liệu đúng tenant và còn hiệu lực vào context.

Đây là hybrid retrieval có điều kiện metadata, ranking và temporal validation. Một vector query đơn lẻ không thể đảm bảo tất cả yêu cầu này.

## 20. Checklist chọn chiến lược retrieval

- [ ] Xác định query cần ngữ nghĩa, exact match, số liệu hay quan hệ.
- [ ] Kiểm tra liệu dense search có bỏ sót mã, tên, ID hoặc version.
- [ ] Kiểm tra metadata đã đủ cho tenant, trạng thái, ngày hiệu lực và source chưa.
- [ ] Dùng SQL/structured retrieval cho phép tính, join và điều kiện chính xác.
- [ ] Dùng BM25/lexical khi cần token chính xác.
- [ ] Dùng hybrid search khi query vừa cần ngữ nghĩa vừa cần exact terms.
- [ ] Dùng query rewrite/translation khi query mơ hồ hoặc khác ngôn ngữ corpus.
- [ ] Dùng multi-query/decomposition cho câu hỏi nhiều góc nhìn hoặc nhiều vế.
- [ ] Dùng reranker khi candidate đúng chủ đề nhưng chưa chắc trả lời được.
- [ ] Dùng parent/neighbor expansion khi chunk thiếu ngữ cảnh.
- [ ] Dùng temporal filter khi độ mới/hiệu lực là yêu cầu.
- [ ] Dùng graph/SQL khi câu hỏi phụ thuộc quan hệ nhiều thực thể.
- [ ] Giữ authorization filter ở phía server trong mọi retrieval path.
- [ ] Có fallback/no-answer khi không đủ bằng chứng.
- [ ] Đo recall, ranking, latency và cost trước khi rollout.

## 21. Ghi nhớ

- Vector search tìm nội dung gần về ngữ nghĩa, không bảo đảm khớp chính xác hoặc chứa câu trả lời.
- Mã định danh, SKU, error code, số liệu và điều kiện logic cần exact/lexical/structured retrieval.
- Hybrid dense+sparse giúp cân bằng semantic matching và keyword matching.
- RRF hợp nhất ranking mà không cần cộng trực tiếp score khác thang đo.
- Query rewrite, translation, multi-query và decomposition xử lý các dạng query khó khác nhau.
- Reranking đánh giá candidate theo khả năng trả lời; filter giúp loại nhiễu trước khi tạo context.
- Parent/neighbor expansion phục hồi ngữ cảnh bị mất do chunking.
- Temporal và structured retrieval xử lý trạng thái, ngày hiệu lực và số liệu chính xác.
- Graph retrieval phù hợp với câu hỏi nhiều bước về quan hệ.
- Mọi nhánh retrieval phải giữ authorization filter và provenance.
- Chỉ chọn kỹ thuật nâng cao khi benchmark cho thấy nó cải thiện chất lượng trong ngân sách latency/cost.

Tìm kiếm vector là nền tảng tốt cho semantic retrieval. Khi câu hỏi cần độ chính xác về từ khóa, dữ liệu có cấu trúc, quan hệ, thời gian hoặc khả năng trả lời, hãy bổ sung đúng phương pháp và đánh giá toàn pipeline thay vì chỉ tăng topK hoặc thay đổi similarity threshold.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 – Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#_metadata_filters)
- [Spring AI – Modular RAG and Document Post-Processing](https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/)
- [Milvus – Hybrid Search Retriever](https://milvus.io/docs/milvus_hybrid_search_retriever.md)
- [Milvus – Reranking](https://milvus.io/docs/reranking.md)
- [Milvus – Hybrid Search](https://milvus.io/docs/hybrid_search_with_milvus.md)
