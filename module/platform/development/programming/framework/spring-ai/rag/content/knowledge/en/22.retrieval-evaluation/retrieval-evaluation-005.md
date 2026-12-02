# So sánh splitter, embedding, topK và ngưỡng trên cùng tập câu hỏi

Trong ứng dụng **SPRING_AI_RAG**, chất lượng truy xuất chịu ảnh hưởng đồng thời của cách chia tài liệu, mô hình embedding, số lượng kết quả lấy về và ngưỡng tương đồng. Một splitter tốt có thể giữ trọn đoạn bằng chứng nhưng tạo quá nhiều chunk; một embedding model có thể hiểu ngữ nghĩa tiếng Việt tốt nhưng chi phí cao; topK lớn có thể tăng recall nhưng đưa thêm nhiễu vào context; threshold cao có thể loại kết quả yếu nhưng cũng làm mất bằng chứng cần thiết.

Muốn chọn cấu hình phù hợp, cần chạy các phương án trên **cùng một snapshot dữ liệu và cùng một tập câu hỏi có nhãn**, thay đổi có kiểm soát từng yếu tố, ghi lại chất lượng lẫn chi phí. Không thể kết luận một cấu hình tốt hơn chỉ vì vài câu hỏi thử nghiệm cho kết quả có vẻ thuyết phục. Bài này xây dựng quy trình benchmark retrieval có thể lặp lại với Spring AI, từ chuẩn bị gold set, thiết kế ma trận thí nghiệm, cấu hình `TokenTextSplitter`, `EmbeddingModel`, `SearchRequest` đến phân tích metric và lựa chọn cấu hình cuối.

## 1. Mục tiêu và phạm vi đánh giá

Thí nghiệm cần trả lời bốn nhóm câu hỏi:

1. **Splitter**: chia theo cấu trúc, đoạn, câu hay token; chunk size và overlap nào giữ được bằng chứng tốt mà không làm index phình quá lớn?
2. **Embedding**: model nào tìm đúng tài liệu nhất trên ngôn ngữ và miền dữ liệu thực tế; chất lượng tăng thêm có xứng với latency, giới hạn token và chi phí không?
3. **TopK**: cần lấy bao nhiêu chunk để tìm đủ bằng chứng và vẫn giữ context gọn?
4. **Similarity threshold**: mức lọc nào loại được kết quả yếu mà không làm mất những đoạn cần thiết?

Đây là benchmark cho **retrieval**. Nếu đánh giá cả câu trả lời cuối, cần giữ cố định chat model, system prompt, query augmenter, reranker và ngân sách context để không nhầm tác động của generation với tác động của retrieval.

```mermaid
flowchart TD
    A[Corpus snapshot + metadata] --> B[Splitter variants]
    B --> C[Chunk sets + source offsets]
    C --> D[Embedding model variants]
    D --> E[Separate vector indexes]
    Q[Fixed evaluation query set + gold evidence] --> F[Same query runner]
    E --> F
    F --> G[TopK × threshold grid]
    G --> H[Recall / Precision / MRR / nDCG]
    H --> I[Latency / cost / index size]
    I --> J[Compare per-query and aggregate results]
    J --> K[Select on validation; confirm on holdout]
```

## 2. Thiết kế tập câu hỏi đánh giá cố định

Tập câu hỏi là điểm tựa của toàn bộ phép so sánh. Mọi cấu hình phải chạy trên cùng query set, cùng metadata filter và cùng định nghĩa bằng chứng đúng. Nếu mỗi cấu hình dùng một bộ câu hỏi khác nhau, chênh lệch metric có thể đến từ độ khó của câu hỏi chứ không phải chất lượng splitter hay embedding.

### Thành phần của một evaluation set

Mỗi câu hỏi nên có tối thiểu:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `query_id` | ID ổn định của câu hỏi | `q-00042` |
| `question` | Câu hỏi nguyên văn | “Khi API trả HTTP 429, client cần chờ bao lâu?” |
| `relevant_sources` | Tài liệu có bằng chứng | `RUNBOOK-API-04` |
| `gold_spans` | Vị trí đoạn bằng chứng trong tài liệu gốc | offset ký tự hoặc đoạn/page/section |
| `expected_claims` | Mệnh đề cần được bằng chứng hỗ trợ | “Tôn trọng giá trị Retry-After” |
| `scope` | Tenant, sản phẩm, môi trường, thời điểm | `production`, `tenant-42` |
| `query_type` | Nhóm câu hỏi | factual, multi-hop, procedural, comparison |
| `difficulty` | Mức độ khó đã gán nhãn | easy, medium, hard |

Ví dụ một bản ghi JSONL:

```json
{
  "query_id": "q-00042",
  "question": "Khi API trả HTTP 429, client cần chờ bao lâu trước khi thử lại?",
  "gold_spans": [
    {
      "document_id": "RUNBOOK-API-04",
      "revision_id": "v3",
      "start_char": 1840,
      "end_char": 2135,
      "relevance": 3
    }
  ],
  "expected_claims": [
    "Nếu response có Retry-After, client phải chờ theo giá trị header trước khi retry."
  ],
  "scope": {
    "environment": "production",
    "tenant_id": "tenant-42"
  },
  "query_type": "procedural",
  "difficulty": "medium"
}
```

`start_char` và `end_char` là offset trong bản text chuẩn hóa của revision. Nếu nguồn là PDF, có thể lưu page, section path và offset trong trang thay cho offset toàn tài liệu. Điều quan trọng là mọi splitter đều có thể ánh xạ chunk về cùng vị trí nguồn.

### Phân bố câu hỏi

Không nên chỉ dùng câu hỏi đơn giản được viết lại từ heading. Hãy lấy mẫu từ truy vấn thực tế đã ẩn danh và bổ sung câu hỏi do chuyên gia tạo, gồm:

- Hỏi một sự kiện hoặc định nghĩa cụ thể.
- Hỏi quy trình có nhiều bước hoặc nhiều điều kiện.
- Hỏi con số, thời hạn, phiên bản hoặc mã lỗi.
- So sánh hai khái niệm hoặc hai cấu hình.
- Câu hỏi tiếng Việt có thuật ngữ tiếng Anh, tên API hoặc code.
- Câu hỏi cần kết hợp bằng chứng từ nhiều đoạn hoặc nhiều tài liệu.
- Câu hỏi không có bằng chứng trong corpus để kiểm tra khả năng abstain.
- Câu hỏi có phạm vi tenant, môi trường hoặc thời điểm hiệu lực.

Chia tập theo nhóm truy vấn để báo cáo metric riêng. Một embedding model có thể tốt trên câu hỏi tiếng Anh nhưng yếu với câu hỏi tiếng Việt có dấu; điểm trung bình toàn bộ sẽ che khuất khác biệt này.

### Tránh leakage và bias từ câu hỏi tổng hợp

Có thể dùng LLM tạo câu hỏi từ tài liệu để mở rộng evaluation set, nhưng câu hỏi sinh từ chính chunk thường dùng lại từ ngữ của chunk, khiến retrieval dễ hơn truy vấn thực tế. Cần chuyên gia review, loại câu hỏi trùng, thêm câu hỏi từ log thực tế đã ẩn danh và giữ một tập holdout không dùng để tuning.

Nên tách:

- **Development set**: dùng kiểm tra pipeline và sửa lỗi dữ liệu.
- **Validation set**: dùng so sánh splitter, embedding, topK và threshold để chọn cấu hình.
- **Holdout test set**: chỉ chạy sau khi đã chọn cấu hình, nhằm ước lượng chất lượng trên câu hỏi chưa dùng để tuning.

## 3. Gắn nhãn bằng chứng theo nguồn, không theo chunk ID

Đây là nguyên tắc quan trọng nhất khi so sánh splitter. Mỗi splitter tạo ra chunk ID và ranh giới khác nhau. Nếu gold set chỉ lưu `chunk_id`, cấu hình splitter mới sẽ không có cùng ID để so sánh; hoặc một splitter tạo ba chunk nhỏ quanh bằng chứng sẽ bị tính ba lần trong khi splitter khác chỉ tạo một chunk lớn.

Hãy lưu gold evidence ở cấp **source document + revision + span**. Mỗi chunk khi ingest cần giữ metadata cho phép ánh xạ về vùng nguồn:

```text
source_document_id = RUNBOOK-API-04
source_revision_id = v3
source_start_char = 1600
source_end_char = 2300
chunk_id = RUNBOOK-API-04:v3:chunk-0012
```

Khi đánh giá một chunk, kiểm tra nó có chứa hoặc bao phủ vùng bằng chứng được gán nhãn hay không. Với chunk bị chia ở ranh giới, có thể tính coverage bằng hợp các khoảng nguồn của những chunk đã retrieve, thay vì yêu cầu một chunk đơn lẻ phải chứa toàn bộ span. Quy tắc overlap tối thiểu hoặc coverage threshold phải được định nghĩa trước khi chạy benchmark.

Ví dụ, gold span `[1000, 1200)` có thể được bao phủ bởi hai chunk `[900, 1100)` và `[1080, 1300)`. Nếu cả hai chunk xuất hiện trong context, hợp khoảng của chúng bao phủ toàn bộ bằng chứng. Nhưng nếu chỉ có chunk đầu, context mới bao phủ 100/200 ký tự; chưa thể xem là đã tìm đủ span.

Các offset này là dữ liệu benchmark cần được giữ trong quá trình transform. Không giả định `TokenTextSplitter` tự sinh `source_start_char` và `source_end_char`; nếu cần đánh giá theo span, hãy dùng transformer có theo dõi vị trí nguồn hoặc bổ sung bước ánh xạ chunk về tài liệu gốc.

### Đo reachability trước retrieval

Với mỗi splitter, kiểm tra toàn bộ chunk set có chunk hoặc hợp chunk nào bao phủ gold span hay không. Nếu bằng chứng đã bị parser loại bỏ, bị cắt ở bước chunking hoặc không còn ánh xạ được, truy vấn đó là **unreachable** đối với splitter đó. Không được tính lỗi này như một miss do embedding hoặc topK.

Báo cáo `Reachability` riêng:

\[
Reachability = \frac{\text{số gold span có thể được bao phủ bởi chunk set}}{\text{tổng số gold span}}
\]

Reachability thấp chỉ ra vấn đề ở extraction/splitting. Retrieval metric chỉ có ý nghĩa khi bằng chứng tồn tại trong index.

## 4. Cố định các yếu tố ngoài thí nghiệm

Trước khi chạy, chụp snapshot và ghi lại các điều kiện phải giữ nguyên:

| Yếu tố | Cách cố định |
| --- | --- |
| Corpus | Cùng danh sách tài liệu, revision, trạng thái và checksum |
| Reader/parser | Cùng parser, OCR, chuẩn hóa Unicode, xử lý bảng và code |
| Metadata | Cùng source ID, revision, tenant, ACL, page và heading path |
| Query set | Cùng `query_id`, câu hỏi và scope |
| Gold labels | Cùng source spans và relevance grade |
| Retrieval filter | Cùng tenant/ACL/status/effective-time policy |
| Vector database | Cùng loại backend, version, index algorithm và cấu hình ANN |
| Distance metric | Cùng metric trong nhóm thí nghiệm; ghi rõ khi không thể dùng chung |
| Query rewriting | Tắt hoặc cố định transformer/expander và prompt |
| Reranker | Tắt trong retrieval-only benchmark hoặc cố định model/version |
| Generation | Cố định chat model, prompt và context budget nếu đánh giá end-to-end |

Không thay parser, splitter và embedding cùng lúc rồi kết luận yếu tố nào làm kết quả tăng. Cần có baseline và các lượt thí nghiệm tách biến.

## 5. So sánh splitter

Splitter quyết định đơn vị nội dung được embed và retrieve. Chunk quá nhỏ có thể mất định nghĩa hoặc điều kiện; chunk quá lớn có thể chứa nhiều chủ đề và làm giảm độ chính xác; overlap có thể giữ trọn câu ở ranh giới nhưng làm tăng số chunk và chi phí lưu trữ.

### Các nhóm splitter nên thử

| Chiến lược | Cách chia | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| Fixed token | Cắt theo số token | Dễ kiểm soát kích thước và context | Có thể cắt ngang câu, bảng hoặc bước quy trình |
| Token + punctuation | Cắt theo token, tìm ranh giới dấu câu phù hợp | Giữ câu tự nhiên tốt hơn trong nhiều văn bản | Không hiểu cấu trúc heading hoặc ngữ nghĩa tài liệu |
| Sentence-based | Gom số câu vào mỗi chunk | Giữ câu trọn vẹn | Câu rất dài hoặc tài liệu dạng bảng/code khó xử lý |
| Paragraph-based | Dùng đoạn văn làm đơn vị | Giữ mạch trình bày | Đoạn quá dài hoặc quá ngắn không đồng đều |
| Structure-aware | Chia theo heading, section, bảng, method hoặc block | Bảo toàn cấu trúc và heading path | Cần parser và logic riêng theo loại tài liệu |
| Semantic splitting | Chia khi chủ đề/ngữ nghĩa thay đổi | Có thể giữ các ý liên quan trong cùng chunk | Tốn bước phân tích, kết quả có thể khó lặp lại |

Spring AI cung cấp `TextSplitter` và `TokenTextSplitter` trong ETL pipeline. Các chiến lược sentence, paragraph, structure-aware hoặc semantic có thể được triển khai như `DocumentTransformer` tùy theo nguồn dữ liệu; không nên mặc định rằng mọi chiến lược trong bảng đều là class dựng sẵn của Spring AI. [Spring AI ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)

### TokenTextSplitter trong Spring AI

`TokenTextSplitter` chia văn bản theo token và có thể điều chỉnh chunk size, overlap, minimum chunk length và punctuation marks. Trong Spring AI 2.1.0, các giá trị mặc định được tài liệu hóa gồm chunk size 800 token, overlap 0, minimum chunk size 350 ký tự, minimum chunk length to embed 5, maximum 10.000 chunk, giữ separator và dùng `CL100K_BASE` làm encoding mặc định.

Ví dụ cấu hình:

```java
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(600)
        .withChunkOverlap(80)
        .withMinChunkSizeChars(200)
        .withMinChunkLengthToEmbed(10)
        .withKeepSeparator(true)
        .build();

List<Document> chunks = splitter.apply(sourceDocuments);
```

Overlap phải nhỏ hơn chunk size. Nó được tính vào kích thước chunk, làm cho các token ở cuối chunk trước lặp lại ở đầu chunk sau. Điều này giúp giữ câu hoặc điều kiện gần ranh giới, nhưng nội dung lặp cũng được embed và lưu nhiều lần, làm tăng dung lượng index và chi phí. [Spring AI TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)

### Ma trận thử splitter

Nên thử nhiều kích thước và overlap, ví dụ:

| Nhóm | Chunk size | Overlap | Mục đích |
| --- | ---: | ---: | --- |
| S1 | 300 | 0 | Chunk nhỏ, tăng độ tập trung |
| S2 | 500 | 0 | Chunk trung bình, không overlap |
| S3 | 800 | 0 | Baseline theo mặc định Spring AI |
| S4 | 500 | 50 | Đo lợi ích overlap vừa phải |
| S5 | 800 | 100 | Đo overlap trên chunk lớn |
| S6 | Theo section | 0 hoặc theo ranh giới | Baseline structure-aware |

Các số trên là cấu hình thử nghiệm, không phải khuyến nghị cố định. Nếu dữ liệu chủ yếu là code, bảng hoặc policy có heading, hãy thêm splitter chuyên biệt và giữ nguyên cách parse nguồn giữa các cấu hình.

### Chỉ số riêng cho splitter

Ngoài Recall@K và Precision@K, cần ghi:

- Reachability của gold spans.
- Số chunk trên mỗi tài liệu và tổng số chunk.
- Phân phối token/character của chunk: p50, p90, p95, min và max.
- Tỷ lệ chunk quá ngắn, rỗng hoặc bị loại.
- Tỷ lệ chunk chứa nhiều heading/chủ đề không liên quan.
- Số chunk trùng nội dung do overlap.
- Tổng token phải embed, thời gian ingest và kích thước index.

Một splitter tăng Recall@10 một chút nhưng làm số chunk tăng gấp đôi có thể không phải lựa chọn tốt nếu chi phí embedding, lưu trữ và truy vấn vượt ngân sách.

## 6. So sánh embedding model

Embedding model chuyển query và nội dung chunk thành vector để so sánh trong không gian ngữ nghĩa. Khi thay model, cần re-embed toàn bộ chunk set của cấu hình splitter tương ứng và dùng cùng model/không gian embedding ở phía query.

### Những thuộc tính phải ghi lại

| Thuộc tính | Vì sao quan trọng |
| --- | --- |
| Provider và model ID | Model cùng tên gần giống có thể là revision khác |
| Model version hoặc deployment revision | Đảm bảo lần chạy có thể lặp lại |
| Vector dimension | Phải khớp schema index |
| Similarity/distance metric | Score và thứ tự có thể thay đổi theo metric |
| Ngôn ngữ hỗ trợ | Cần đo riêng tiếng Việt, tiếng Anh và câu trộn thuật ngữ |
| Query/document task type | Một số provider có cấu hình đầu vào riêng cho query và document |
| Prefix/instruction | Prefix khác nhau có thể tạo embedding khác nhau |
| Token limit và truncation | Chunk quá dài có thể bị từ chối hoặc cắt ngầm |
| Latency, batch size, rate limit | Ảnh hưởng thời gian ingest và chi phí vận hành |
| Dimension reduction | Có thể giảm lưu trữ nhưng ảnh hưởng chất lượng |

`EmbeddingModel` của Spring AI cung cấp `embed(...)`, `embed(Document)` và `dimensions()`. Mỗi model tạo ra vector space riêng; hai model có cùng số chiều vẫn không có nghĩa vector của chúng tương thích. Nếu ghi chunk bằng model A nhưng embed query bằng model B, kết quả có thể trông hợp lệ nhưng vô nghĩa về ngữ nghĩa. Tạo index riêng cho từng model/configuration và không trộn vector giữa các model. [Spring AI Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html) · [Spring AI Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

### Query embedding và document embedding

Một số model có task type hoặc instruction khác nhau cho document và query. Ví dụ, tài liệu có thể được embed với task `RETRIEVAL_DOCUMENT`, còn câu hỏi dùng `RETRIEVAL_QUERY`. Cần dùng đúng cặp cấu hình theo hướng dẫn provider; không tự ý dùng cùng một prefix cho cả hai phía nếu model yêu cầu tách biệt.

Với mỗi embedding candidate, hãy ghi:

- model và revision;
- dimension thực tế;
- task type/document instruction;
- query instruction;
- normalization và distance metric;
- giới hạn token và chính sách truncation.

Không so sánh raw similarity score giữa các model như thể chúng cùng thang đo. So sánh kết quả xếp hạng và metric trên gold set; threshold phải được hiệu chuẩn riêng cho từng model.

## 7. So sánh topK và similarity threshold

Spring AI `SearchRequest` cung cấp `topK` và `similarityThreshold`. `topK` là số kết quả gần nhất tối đa cần lấy; `similarityThreshold` là ngưỡng điểm tương đồng tối thiểu để giữ kết quả. `SearchRequest` mặc định dùng `topK = 4` và threshold `0.0`; threshold 0 chấp nhận mọi score, còn 1.0 yêu cầu match chính xác theo thang similarity của API.

Ví dụ:

```java
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

VectorStoreDocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(10)
        .similarityThreshold(0.65)
        .build();

List<Document> results = retriever.retrieve(new Query(question));
```

`VectorStoreDocumentRetriever` hỗ trợ topK, threshold và metadata filter. Ngưỡng trong Spring AI `SearchRequest.Builder` được mô tả là bước lọc hậu xử lý phía client; do đó, nếu backend trả về K ứng viên rồi threshold loại một số ứng viên, kết quả cuối có thể ít hơn K. Không giả định hệ thống tự tìm bù ứng viên ở hạng K+1. Hãy xác minh semantics của adapter/backend đang dùng và ghi lại số kết quả thực tế. [VectorStoreDocumentRetriever API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html) · [SearchRequest.Builder API](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)

### TopK ảnh hưởng thế nào?

- K nhỏ: context gọn và ít nhiễu, nhưng có thể bỏ lỡ bằng chứng nằm sâu hơn.
- K lớn: tăng cơ hội tìm đủ bằng chứng, nhưng có thể thêm chunk trùng hoặc không liên quan, tăng token và latency.
- K nên được đánh giá theo nhiều giá trị, không chọn chỉ dựa trên một câu hỏi.

### Threshold ảnh hưởng thế nào?

- Threshold thấp: giữ nhiều ứng viên, tăng recall tiềm năng nhưng precision có thể giảm.
- Threshold cao: loại kết quả yếu, có thể tăng precision nhưng giảm recall và làm underfill.
- Threshold có ý nghĩa khác nhau theo embedding model, metric, backend và adapter; không dùng chung một giá trị cho tất cả cấu hình.

### Ma trận thử topK và threshold

Ví dụ grid:

| Tham số | Giá trị thử |
| --- | --- |
| `topK` | 3, 5, 8, 10, 15, 20 |
| `similarityThreshold` | 0.0, 0.50, 0.60, 0.70, 0.80, 0.90 |

Chạy mọi cặp trong grid trên cùng query set cho từng cặp splitter–embedding đã chọn. Ghi số lượng kết quả trả về, số kết quả bị threshold loại và tỷ lệ truy vấn trả ít hơn K. Nếu cần tách tác động threshold khỏi topK một cách rõ ràng, có thể lấy candidate depth cố định lớn hơn K, áp dụng threshold, sau đó cắt còn K trong evaluation harness; đồng thời vẫn chạy một lượt bằng đúng semantics production để kiểm tra kết quả triển khai thực tế.

## 8. Thiết kế thí nghiệm theo từng giai đoạn

Nếu chạy mọi tổ hợp ngay từ đầu, số index và lượt embedding có thể tăng rất nhanh. Nên dùng quy trình nhiều giai đoạn.

### Giai đoạn A — Baseline

Chọn một splitter đơn giản, một embedding model hiện tại, topK và threshold hiện tại. Chạy toàn bộ query set, lưu ranked results, metrics, latency, số chunk và chi phí. Đây là mốc so sánh.

### Giai đoạn B — Splitter sweep

Giữ embedding model, vector backend, metric, query set, topK và threshold cố định. Tạo index riêng cho từng splitter và so sánh reachability, Recall@K, Precision@K, MRR, nDCG, chunk count và ingest cost.

### Giai đoạn C — Embedding sweep

Giữ splitter được chọn, thay embedding model. Re-embed toàn bộ chunk set cho từng model, dùng index riêng và query embedding tương ứng. So sánh metric, chi phí embedding, latency, dimension và hiệu năng theo ngôn ngữ/query type.

### Giai đoạn D — TopK/threshold sweep

Với từng cặp splitter–embedding có tiềm năng, chạy ma trận topK × threshold. So sánh chất lượng và độ dài context cuối, đặc biệt là tỷ lệ underfill và empty retrieval.

### Giai đoạn E — Interaction check

Các yếu tố có thể tương tác: splitter tốt với model A chưa chắc tốt với model B; threshold tốt ở topK=5 chưa chắc tốt ở topK=20. Lấy một số tổ hợp hàng đầu và chạy factorial nhỏ để xác nhận tương tác trước khi chốt.

```mermaid
flowchart TD
    A[Baseline] --> B[Splitter sweep: giữ embedding cố định]
    B --> C[Chọn 2–3 splitter tốt]
    C --> D[Embedding sweep: re-embed riêng từng model]
    D --> E[Chọn cặp splitter–embedding]
    E --> F[Grid topK × threshold]
    F --> G[Interaction check]
    G --> H[Holdout confirmation]
```

## 9. Ví dụ ma trận cấu hình benchmark

Một cấu hình thí nghiệm nên có ID và các tham số rõ ràng:

| Config ID | Splitter | Embedding | topK | Threshold |
| --- | --- | --- | ---: | ---: |
| `base-01` | token-800-0 | model-A-v1 | 4 | 0.00 |
| `split-01` | token-300-0 | model-A-v1 | 4 | 0.00 |
| `split-02` | token-500-50 | model-A-v1 | 4 | 0.00 |
| `split-03` | structure-aware-v1 | model-A-v1 | 4 | 0.00 |
| `embed-01` | token-500-50 | model-B-v2 | 4 | 0.00 |
| `search-01` | token-500-50 | model-B-v2 | 5 | 0.60 |
| `search-02` | token-500-50 | model-B-v2 | 10 | 0.60 |
| `search-03` | token-500-50 | model-B-v2 | 10 | 0.75 |

Mỗi lần chạy cần lưu thêm `corpus_snapshot`, `query_set_version`, `gold_label_version`, `vector_store_version`, `distance_metric`, `index_parameters`, `embedding_dimensions`, `timestamp` và mã nguồn benchmark.

## 10. Chạy cùng query set bằng Spring AI

Ví dụ dưới đây minh họa cách tạo chunk set và cấu hình retriever cho một trường hợp. Benchmark harness sẽ lặp lại quy trình cho từng splitter, embedding index, topK và threshold.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;

// 1. Chia cùng một snapshot tài liệu bằng cấu hình splitter hiện tại.
TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(500)
        .withChunkOverlap(50)
        .build();

List<Document> chunks = splitter.apply(sourceDocuments);

// 2. Ghi chunk vào index được cấu hình với đúng embedding model của thí nghiệm.
// Mỗi embedding model / splitter configuration dùng một index riêng.
vectorStore.add(chunks);

// 3. Chạy một cấu hình retrieval.
VectorStoreDocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(10)
        .similarityThreshold(0.65)
        .build();

for (EvaluationQuestion evaluationQuestion : evaluationQuestions) {
    long startedAt = System.nanoTime();
    List<Document> retrieved = retriever.retrieve(
            new Query(evaluationQuestion.question()));
    long elapsedNanos = System.nanoTime() - startedAt;

    // Ghi query_id, config_id, rank, document_id, source offsets,
    // score, latency và kết quả đối chiếu gold spans.
    resultSink.record(evaluationQuestion, retrieved,
            java.time.Duration.ofNanos(elapsedNanos));
}
```

Các tham số `sourceDocuments`, `vectorStore`, `evaluationQuestions` và `resultSink` là dependency của harness. Một contract tối thiểu cho dữ liệu câu hỏi và nơi ghi kết quả có thể khai báo như sau:

```java
import java.util.List;
import java.time.Duration;

import org.springframework.ai.document.Document;

record EvaluationQuestion(String queryId, String question) { }

@FunctionalInterface
interface RetrievalResultSink {
    void record(EvaluationQuestion question, List<Document> retrieved, Duration latency);
}
```

`vectorStore` trong ví dụ phải được cấu hình với đúng `EmbeddingModel` và dimension của index. Khi thay embedding model, hãy tạo store/index mới hoặc namespace tách biệt có schema phù hợp; không ghi vector model mới vào index cũ chỉ vì số chiều tình cờ giống nhau.

### Ghi lại cấu hình thay vì dựa vào default

Luôn đặt `topK` và `similarityThreshold` tường minh trong benchmark. Default `topK = 4` và threshold `0.0` hữu ích để bắt đầu, nhưng không phải cấu hình tối ưu cho mọi corpus.

## 11. Định nghĩa metric retrieval

Gọi `Rel(q)` là tập gold evidence targets của câu hỏi `q`; `TopK(q)` là K kết quả đầu tiên sau khi áp dụng cấu hình retrieval.

### Recall@K

Tỷ lệ bằng chứng đúng được tìm thấy trong top K:

\[
Recall@K(q) = \frac{|CoveredGoldSpans(TopK(q))|}{|GoldSpans(q)|}
\]

`CoveredGoldSpans(TopK(q))` là tập các gold span khác nhau được hợp các source offsets của chunk trong top K bao phủ theo quy tắc đã định nghĩa. Một gold span chỉ được tính một lần dù nhiều chunk overlap lên nó. Recall phù hợp khi bỏ sót bằng chứng là rủi ro lớn, ví dụ policy, vận hành và câu hỏi nhiều điều kiện.

### Precision@K

Tỷ lệ kết quả trong top K có liên quan:

\[
Precision@K(q) = \frac{\text{số kết quả liên quan trong top K}}{K}
\]

Nếu threshold khiến số kết quả trả về nhỏ hơn K, cần ghi rõ cách tính. Có thể dùng mẫu số K để phản ánh các vị trí bị thiếu như không có kết quả, đồng thời báo thêm `Precision@Returned` với mẫu số là số kết quả thực tế. Không thay đổi quy ước giữa các cấu hình.

### Hit Rate@K

Tỷ lệ câu hỏi có ít nhất một bằng chứng liên quan trong top K:

\[
HitRate@K = \frac{1}{|Q|}\sum_{q \in Q} I(|CoveredGoldSpans(TopK(q))| > 0)
\]

Hit Rate dễ đọc cho smoke test nhưng không cho biết hệ thống tìm được bao nhiêu bằng chứng nếu một câu hỏi cần nhiều đoạn.

### Mean Reciprocal Rank (MRR)

MRR đo vị trí của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

Nếu không có kết quả liên quan, reciprocal rank của câu hỏi bằng 0. MRR phù hợp khi chunk đầu tiên có ảnh hưởng lớn đến generation.

### nDCG@K

nDCG đo chất lượng thứ hạng với relevance grade có mức độ, ví dụ 0 = không liên quan, 1 = liên quan nhẹ, 2 = hỗ trợ một phần, 3 = bằng chứng trực tiếp. DCG:

\[
DCG@K = \sum_{i=1}^{K}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

nDCG hữu ích khi thứ hạng quan trọng và nhóm đánh giá có thể gán relevance grade thay vì chỉ nhãn đúng/sai.

### Metric bổ sung

| Metric | Ý nghĩa |
| --- | --- |
| Reachability | Gold evidence có còn tồn tại trong chunk set sau splitting không |
| Empty result rate | Tỷ lệ query không trả kết quả sau threshold |
| Underfill rate | Tỷ lệ query trả ít hơn K kết quả |
| Duplicate ratio | Tỷ lệ kết quả trùng hoặc gần trùng trong top K |
| Context recall | Mức bao phủ các bằng chứng cần thiết trong context cuối |
| Context precision | Tỷ lệ context thực sự liên quan đến câu hỏi |
| Latency p50/p95 | Thời gian truy xuất điển hình và ở đuôi phân phối |
| Index size | Dung lượng index và số vector |
| Embedding cost | Chi phí hoặc thời gian tạo embedding cho corpus |

Không dùng một metric duy nhất để chọn cấu hình. Recall cao nhưng precision rất thấp có thể tạo context nhiều nhiễu; Precision cao nhưng reachability thấp có thể bỏ mất tài liệu do splitter.

## 12. So sánh công bằng giữa các cấu hình

Với từng query, chạy mọi cấu hình và lưu metric theo `query_id`. Đây là so sánh paired: cùng một câu hỏi được chạy qua các cấu hình khác nhau. Sau đó tính trung bình macro theo query và phân tích các nhóm câu hỏi.

Ví dụ bảng kết quả:

| Config | Reachability | Recall@5 | Recall@10 | Precision@5 | MRR | nDCG@10 | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `base-01` | 0.98 | 0.71 | 0.83 | 0.78 | 0.69 | 0.76 | 120 |
| `split-02` | 1.00 | 0.76 | 0.88 | 0.74 | 0.73 | 0.79 | 128 |
| `embed-01` | 1.00 | 0.81 | 0.91 | 0.80 | 0.78 | 0.85 | 145 |
| `search-03` | 1.00 | 0.77 | 0.86 | 0.89 | 0.79 | 0.87 | 139 |

Các con số trên chỉ minh họa cách trình bày, không phải kết quả đo của một dự án. Báo cáo thật phải đi kèm số lượng câu hỏi, version dữ liệu, khoảng tin cậy và điều kiện chạy.

### Phân tích theo nhóm câu hỏi

Ngoài metric tổng, hãy tách theo:

- tiếng Việt thuần, tiếng Anh và câu trộn ngôn ngữ;
- câu hỏi factual, procedural, multi-hop, comparison;
- câu hỏi có mã lỗi/API/version;
- tài liệu PDF, Markdown, HTML, code hoặc bảng;
- câu hỏi có nhiều gold spans và câu hỏi chỉ có một span;
- câu hỏi có/không có bằng chứng.

Một cấu hình có thể tăng điểm trung bình nhưng giảm mạnh trên nhóm câu hỏi hiếm và quan trọng. Cần xem failure cases và không để nhóm câu hỏi nhiều trong dataset lấn át nhóm ít nhưng có rủi ro cao.

### Khoảng tin cậy và độ ổn định

Vì các cấu hình chạy trên cùng query set, hãy tính chênh lệch theo từng query. Có thể dùng paired bootstrap trên query IDs để ước lượng khoảng tin cậy của chênh lệch Recall@K hoặc nDCG. Nếu ANN index có tính ngẫu nhiên, cố định seed nếu backend hỗ trợ hoặc chạy lặp vài lần và báo độ biến thiên. Không kết luận cấu hình tốt hơn chỉ từ một chênh lệch nhỏ không ổn định.

## 13. Ví dụ tính metric trên một câu hỏi

Giả sử một câu hỏi có bốn gold evidence targets: `A`, `B`, `C`, `D`. Top 5 kết quả của cấu hình X có nhãn:

| Rank | Kết quả | Gold target được bao phủ | Relevance grade |
| ---: | --- | --- | ---: |
| 1 | Chunk 17 | A | 3 |
| 2 | Chunk 42 | Không | 0 |
| 3 | Chunk 43 | B | 2 |
| 4 | Chunk 71 | Không | 0 |
| 5 | Chunk 90 | C | 3 |

Khi đó:

- Recall@5 = 3/4 = 0.75.
- Precision@5 = 3/5 = 0.60.
- HitRate@5 = 1.
- Reciprocal rank = 1/1 = 1 vì kết quả liên quan đầu tiên ở rank 1.
- nDCG@5 dùng grade `[3, 0, 2, 0, 3]` và IDCG của bốn target để đo thứ hạng.

Nếu splitter khác chia target `B` thành hai chunk nhưng hai chunk cùng chứa một phần của cùng evidence span, không được tính thành hai target đúng. Hãy dùng source-span coverage để so sánh trên cùng đơn vị bằng chứng.

## 14. Đánh giá embedding mà không nhầm lẫn với dimension

Embedding model có dimension lớn hơn không tự động tốt hơn. Chất lượng phụ thuộc cách model học ngữ nghĩa, dữ liệu huấn luyện, ngôn ngữ, domain, task type và cách chuẩn hóa vector. Dimension ảnh hưởng bộ nhớ, dung lượng index và tốc độ; nó không phải metric chất lượng.

Khi so sánh hai model:

1. Dùng cùng chunk set và metadata.
2. Tạo index riêng cho mỗi model.
3. Embed document và query bằng cấu hình tương thích của cùng model.
4. Dùng cùng query set, filter, backend, ANN settings và topK ban đầu.
5. Hiệu chuẩn threshold riêng cho từng model.
6. So sánh retrieval metrics, latency, chi phí ingest và chi phí query.
7. Kiểm tra dimension và vector-space compatibility trước khi ghi dữ liệu.

Trong Spring AI, `VectorStore.add(...)` sử dụng embedding model được cấu hình với store để tạo vector từ Document. Nếu ứng dụng tự tạo embedding và dùng `upsert` hoặc query-vector search, phải bảo đảm vector document và query nằm trong cùng embedding space. Tài liệu Spring AI cảnh báo vector có cùng width nhưng đến từ embedding space khác vẫn có thể cho kết quả có vẻ hợp lệ nhưng không có ý nghĩa. [Spring AI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings.html) · [Spring AI Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

## 15. Đánh giá threshold theo score distribution

Threshold không nên được chọn bằng cách nhìn một vài score cao. Với từng embedding model và backend, thu thập phân phối score của:

- cặp query–chunk có bằng chứng trực tiếp;
- cặp query–chunk liên quan một phần;
- cặp query–chunk không liên quan;
- nhóm câu hỏi khác ngôn ngữ hoặc domain.

Vẽ histogram hoặc percentile của từng nhóm, sau đó chọn các threshold ứng viên và đo precision/recall trên validation set. Nếu score của positive và negative chồng lấn nhiều, threshold đơn lẻ không thể phân tách tốt; hãy xem xét reranker, hybrid search hoặc query expansion.

Trong Spring AI, `similarityThreshold` có miền [0,1] và là lower bound theo similarity score; threshold 0 chấp nhận mọi kết quả. Nhưng không được so sánh threshold 0.7 của model A với 0.7 của model B như một mức confidence giống nhau. Cần hiệu chuẩn từng cấu hình và kiểm tra cách adapter ánh xạ metric backend.

Do threshold có thể lọc sau khi backend trả về candidate topK, hãy ghi:

- `requested_top_k`;
- `returned_count` sau threshold;
- `filtered_count` nếu adapter hoặc harness cung cấp;
- `threshold`;
- `empty_result` và `underfill`.

Nếu production cần luôn có đủ K kết quả, hãy cân nhắc chiến lược candidate depth lớn hơn K rồi threshold và cắt context ở bước sau. Nhưng không nên tự động hạ threshold khi thiếu kết quả nếu điều đó có thể đưa chunk không liên quan vào context hoặc phá vỡ chính sách abstention.

## 16. Tách retrieval evaluation khỏi answer evaluation

Một retriever có thể tìm đúng bằng chứng nhưng mô hình vẫn trả lời sai vì bỏ qua context, hiểu sai điều kiện hoặc tạo thêm claim. Ngược lại, câu trả lời có vẻ đúng nhờ kiến thức sẵn có của model dù retriever không tìm được nguồn. Vì vậy cần đo hai lớp riêng:

| Lớp | Đánh giá | Công cụ/metric |
| --- | --- | --- |
| Retrieval | Bằng chứng đúng có xuất hiện trong ranked results không? | Recall@K, Precision@K, HitRate, MRR, nDCG, reachability |
| Context assembly | Context cuối có đủ và ít nhiễu không? | Context recall/precision, token count, duplicate ratio |
| Generation | Response có liên quan, trung thực với context và có citation đúng không? | Relevancy, faithfulness, fact checking, citation correctness |

Spring AI có `RelevancyEvaluator` để đánh giá response theo query và context, cùng `FactCheckingEvaluator` để kiểm tra claim với tài liệu. Chúng hữu ích cho answer evaluation/integration tests, nhưng không thay thế Recall@K hoặc MRR của retrieval benchmark. [Spring AI Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)

Nếu chạy end-to-end:

- Dùng cùng chat model và version.
- Dùng cùng system prompt và output format.
- Dùng cùng context token budget.
- Cố định temperature và các generation options.
- Chỉ thay retrieval configuration đang được đánh giá.
- Giữ riêng kết quả retrieval và response để biết lỗi xuất hiện ở tầng nào.

## 17. Tối ưu chi phí và hiệu năng

Chất lượng retrieval cần được xem cùng chi phí toàn vòng đời:

| Chi phí | Điều gì làm tăng | Cách theo dõi |
| --- | --- | --- |
| Ingestion | Nhiều chunk, overlap lớn, embedding model đắt | Tổng chunk, token embed, số request, build time, chi phí |
| Storage | Dimension cao, chunk dư thừa, nhiều index | Vector count, dimension, index size |
| Query embedding | Model latency và số request | p50/p95, token/query, provider cost |
| Vector search | topK/candidate depth, ANN config, filter | Search latency, CPU, QPS, p95 |
| Context/generation | topK lớn, chunk dài, overlap duplicate | Context tokens, input tokens, answer latency |
| Evaluation | Nhiều cấu hình, nhiều lần chạy, LLM judge | Số query/config, model calls, evaluator cost |

Không chỉ so chi phí trên mỗi query. Một splitter overlap lớn có thể tăng chi phí ingest và storage nhưng không làm query cost tăng đáng kể; một embedding model đắt có thể tăng chi phí cả ingest lẫn query. Báo cáo nên có cả chi phí một lần khi xây index và chi phí vận hành theo 1.000 query.

## 18. Tiêu chí chọn cấu hình cuối

Trước khi chạy benchmark, định nghĩa mục tiêu và ràng buộc:

- Mức Recall@K tối thiểu cho nhóm câu hỏi quan trọng.
- Precision@K hoặc Context Precision tối thiểu để giữ context sạch.
- p95 latency tối đa.
- Ngân sách embedding và storage.
- Tỷ lệ empty result/underfill tối đa.
- Ngưỡng tenant/ACL isolation và provenance phải đạt tuyệt đối.

Có thể chọn cấu hình theo quy trình:

1. Loại các cấu hình có reachability thấp vì splitter làm mất bằng chứng.
2. Loại cấu hình không đạt recall tối thiểu trên nhóm truy vấn quan trọng.
3. Trong các cấu hình còn lại, so sánh precision, nDCG và context token count.
4. Loại cấu hình vượt p95 latency hoặc ngân sách.
5. Chọn cấu hình có chi phí thấp nhất trong nhóm đạt chất lượng mục tiêu, hoặc dùng Pareto frontier để nhìn trade-off.
6. Chạy lại cấu hình thắng trên holdout set và xác nhận bằng kiểm thử end-to-end.

Đừng chọn cấu hình chỉ vì một điểm tổng hợp duy nhất. Nếu cần score tổng hợp, hãy công bố trọng số và lý do nghiệp vụ; vẫn giữ bảng metric thành phần để người review thấy đánh đổi.

## 19. Failure analysis: đọc các trường hợp miss

Mỗi query không tìm được gold evidence cần được phân loại nguyên nhân:

| Failure type | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| `UNREACHABLE` | Gold span không được chunk set nào bao phủ | Sửa parser/splitter hoặc mapping source offsets |
| `NOT_INDEXED` | Chunk đúng tồn tại nhưng thiếu trong index | Kiểm tra ingest, batch failure và revision |
| `EMBEDDING_MISS` | Chunk đúng có trong index nhưng rank thấp | Thử embedding model, metadata-in-text, query/document instruction |
| `TOPK_CUTOFF` | Gold chunk xuất hiện ngay sau vị trí K | Tăng K hoặc cải thiện ranking |
| `THRESHOLD_FILTERED` | Gold chunk nằm trong candidate nhưng bị threshold loại | Hiệu chuẩn threshold theo model/backend |
| `FILTER_MISMATCH` | Metadata filter loại tài liệu đúng | Kiểm tra tenant/status/version/scope |
| `ANN_RECALL_LOSS` | Exact search tìm thấy nhưng ANN search không thấy | Kiểm tra index parameters và candidate depth |
| `GOLD_LABEL_ERROR` | Nhãn bằng chứng sai hoặc thiếu | Review và sửa gold set |

Phân loại failure giúp chọn đúng biến cần thay. Tăng topK không giải quyết được `UNREACHABLE`; đổi embedding model không sửa được filter sai; giảm threshold không phục hồi chunk chưa được ingest.

## 20. Checklist để benchmark có thể lặp lại

Trước khi chạy:

- [ ] Corpus snapshot và revision được cố định.
- [ ] Parser, normalization và metadata schema được ghi version.
- [ ] Query set có ID, scope và nhóm câu hỏi.
- [ ] Gold labels dựa trên source spans/documents, không dựa riêng chunk IDs.
- [ ] Có validation set và holdout test set.
- [ ] Mỗi splitter tạo chunk set riêng, giữ source offsets.
- [ ] Mỗi embedding model có index riêng và query/document vector cùng embedding space.
- [ ] Backend, distance metric và ANN parameters được cố định.
- [ ] `topK` và `similarityThreshold` được cấu hình tường minh.
- [ ] Query expansion/reranker/generation được tắt hoặc cố định.

Sau khi chạy:

- [ ] Báo cáo Reachability, Recall@K, Precision@K, HitRate, MRR và nDCG.
- [ ] Báo cáo empty result, underfill, duplicate ratio và failure categories.
- [ ] Báo cáo p50/p95 latency, index size, build time và embedding cost.
- [ ] Phân tích riêng tiếng Việt, câu hỏi nhiều bước, code/API và các nhóm rủi ro cao.
- [ ] So sánh paired trên cùng query IDs và có khoảng tin cậy.
- [ ] Chạy cấu hình thắng trên holdout set.
- [ ] Lưu cấu hình, model version, index version và raw result để tái lập.

## 21. Quy trình triển khai trong Spring AI RAG

1. Chuẩn hóa corpus và tạo gold set có source spans cùng query IDs.
2. Chọn baseline splitter và embedding model, tạo index baseline.
3. Chạy splitter sweep với embedding và retrieval settings cố định.
4. Kiểm tra reachability, chọn splitter candidates và re-index.
5. Chạy embedding sweep; mỗi model dùng index riêng, đúng dimension và query/document configuration.
6. Chạy topK × threshold grid trên cùng query set.
7. Tính retrieval metrics ở cấp query, tổng hợp theo nhóm và phân tích failure cases.
8. Đo latency, chi phí ingest, storage và query.
9. Chọn cấu hình trên validation set theo các mục tiêu đã định nghĩa.
10. Xác nhận trên holdout set và chạy answer evaluation nếu cần.
11. Ghi lại cấu hình được chọn để triển khai và theo dõi drift sau này.

So sánh splitter, embedding, topK và threshold trên cùng tập câu hỏi giúp nhóm phát triển biết chính xác cấu hình nào cải thiện khả năng tìm bằng chứng, cấu hình nào chỉ làm tăng số chunk hoặc chi phí, và lỗi đang xuất hiện ở bước nào. Khi gold labels được neo vào nguồn gốc, mỗi embedding model có index riêng, các tham số retrieval được sweep có kiểm soát và kết quả được xác nhận trên holdout set, quyết định cấu hình RAG sẽ dựa trên bằng chứng đo được thay vì cảm nhận từ một vài lần thử.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `TokenTextSplitter`, chunk size và overlap.
- [Spring AI 2.1.0 — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embed`, `dimensions` và nội dung được embed từ Document.
- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, topK, similarity threshold, vector store và metadata filter.
- [Spring AI 2.1.x API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html): cấu hình retriever bằng vector store, threshold, topK và filter.
- [Spring AI 2.1.x API — SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html): default topK và similarity threshold.
- [Spring AI 2.1.0-M1 API — SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html): threshold là lower bound và bước post-processing phía client; kiểm tra lại adapter/version khi triển khai.
- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `RelevancyEvaluator`, `FactCheckingEvaluator` và đánh giá response theo context.
- [RAG Retrieval Evaluation Harness](https://github.com/nkrimmel/rag-retrieval-eval): ví dụ offline benchmark chunker/retriever trên cùng query set với Recall@K, MRR, nDCG, reachability và failure analysis.
