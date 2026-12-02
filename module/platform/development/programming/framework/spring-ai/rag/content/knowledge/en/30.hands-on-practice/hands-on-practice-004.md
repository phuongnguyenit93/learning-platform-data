# Thử các chiến lược chia đoạn trên cùng tập câu hỏi kiểm chứng

Chia đoạn (chunking) quyết định cách tài liệu được đưa vào vector store và cách bằng chứng xuất hiện khi người dùng đặt câu hỏi. Chunk quá lớn có thể chứa nhiều nội dung không liên quan, làm tăng token và khiến model khó tập trung. Chunk quá nhỏ có thể tách một điều kiện khỏi ngoại lệ, tách tiêu đề khỏi bảng hoặc làm mất quan hệ giữa các câu. Một chiến lược chia đoạn có thể hoạt động tốt với câu hỏi định nghĩa nhưng kém với câu hỏi cần kết hợp nhiều đoạn.

Trong **SPRING_AI_RAG**, không thể chọn chunk size chỉ bằng cảm giác hoặc một ví dụ hỏi đáp. Cần thử nhiều chiến lược trên cùng corpus, cùng tập câu hỏi có evidence chuẩn, cùng embedding model và cùng cấu hình retrieval. Khi đó, chênh lệch kết quả có thể được quy về cách chia đoạn với độ tin cậy tốt hơn. Bài thực hành này hướng dẫn xây một thí nghiệm có thể lặp lại, so sánh fixed-size, structure-aware, semantic và parent-child chunking, đo cả chất lượng retrieval, câu trả lời, chi phí và độ trễ.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Chuẩn bị corpus và tập câu hỏi kiểm chứng có evidence ở cấp tài liệu/đoạn nguồn.
2. Tạo nhiều index độc lập từ cùng một corpus bằng các chiến lược chunking khác nhau.
3. Giữ cố định các biến ngoài chiến lược chia đoạn để phép so sánh có ý nghĩa.
4. Đo kích thước chunk, overlap, khả năng giữ cấu trúc và chi phí indexing.
5. Đánh giá retrieval bằng Recall@k, Precision@k, MRR hoặc nDCG.
6. Đánh giá câu trả lời bằng correctness, faithfulness, completeness và citation accuracy.
7. So sánh latency, token usage, storage và chi phí theo cùng một ngân sách.
8. Chọn chiến lược theo loại câu hỏi và yêu cầu vận hành, thay vì tìm một cấu hình thắng tuyệt đối.

## 2. Kịch bản và corpus dùng chung

Giả sử nhóm đang xây trợ lý hỏi đáp cho bộ tài liệu hỗ trợ một thiết bị. Corpus có các tài liệu sau:

| Document ID | Nội dung | Đặc điểm cấu trúc |
|---|---|---|
| return-policy-v3 | Điều kiện đổi trả, thời hạn, ngoại lệ sản phẩm đã kích hoạt | Heading, đoạn văn, danh sách ngoại lệ |
| battery-warranty-v2 | Thời hạn bảo hành pin và điều kiện thay pin | Nhiều heading và điều kiện |
| setup-guide-v1 | Quy trình thiết lập thiết bị | Danh sách bước tuần tự |
| plan-pricing-v2 | Bảng giá theo gói và giới hạn sử dụng | Bảng nhiều hàng/cột |
| account-recovery-v2 | Điều kiện và các bước khôi phục tài khoản | Heading, danh sách, cảnh báo |
| troubleshooting-v4 | Mã lỗi và cách xử lý | Bảng mã lỗi, mô tả và cách khắc phục |

Đóng băng corpus thành một snapshot, ví dụ **support-corpus-2026-11-20**. Cả bốn chiến lược phải nhận đúng cùng nội dung nguồn, cùng document version và cùng metadata gốc. Không cập nhật một tài liệu giữa chừng khi thí nghiệm đang chạy.

Nếu corpus có file PDF, HTML hoặc DOCX, hãy lưu cả phiên bản parser/OCR đã dùng. Parser tạo ra văn bản khác nhau cũng làm thay đổi chunking; nếu thay parser giữa các nhánh, không thể quy chênh lệch cho chunker.

## 3. Xây tập câu hỏi kiểm chứng

Tập câu hỏi cần bao phủ nhiều kiểu bằng chứng. Không chỉ chọn câu hỏi mà một chunk đơn lẻ dễ trả lời. Ví dụ:

| Case | Câu hỏi | Evidence chuẩn | Kiểu cần kiểm tra |
|---|---|---|---|
| Q01 | Khách hàng có bao nhiêu ngày để yêu cầu đổi trả? | return-policy-v3, mục thời hạn | Fact đơn, câu trả lời ngắn |
| Q02 | Sản phẩm đã kích hoạt có được đổi trả không? | return-policy-v3, mục ngoại lệ | Phủ định/ngoại lệ |
| Q03 | Trường hợp sản phẩm lỗi khi giao hàng được xử lý thế nào? | return-policy-v3, mục hàng lỗi | Điều kiện nằm gần ngoại lệ |
| Q04 | Pin được bảo hành trong bao lâu và tính từ thời điểm nào? | battery-warranty-v2, mục thời hạn | Hai điều kiện trong một câu |
| Q05 | Các bước thiết lập thiết bị theo đúng thứ tự là gì? | setup-guide-v1, các bước 1–5 | Danh sách tuần tự |
| Q06 | Gói Pro có giới hạn thiết bị đồng thời bao nhiêu? | plan-pricing-v2, hàng Pro | Bảng |
| Q07 | Mã lỗi E-17 có nguyên nhân và cách khắc phục nào? | troubleshooting-v4, hàng E-17 | Một hàng bảng có nhiều cột |
| Q08 | Nếu tài khoản bị khóa sau nhiều lần đăng nhập sai, cần làm gì? | account-recovery-v2, mục mở khóa | Nhiều bước và điều kiện |
| Q09 | So sánh thời hạn đổi trả với thời hạn bảo hành pin | return-policy-v3 và battery-warranty-v2 | Nhiều tài liệu |
| Q10 | Có thể hoàn tiền cho một dịch vụ không được đề cập trong chính sách không? | Không có evidence hỗ trợ | Câu hỏi không có đáp án |
| Q11 | Thiết bị đã kích hoạt nhưng bị lỗi ngay khi giao hàng có thuộc ngoại lệ nào không? | return-policy-v3, mục ngoại lệ và hàng lỗi | Hai điều kiện có thể mâu thuẫn |
| Q12 | Mã lỗi E-99 được xử lý thế nào? | Không có hàng E-99 trong corpus | Truy vấn không có bằng chứng |

Tập này là ví dụ để thực hành. Khi dùng corpus thật, chuyên gia nội dung phải xác minh câu hỏi, evidence và các trường hợp không có đáp án. Không lấy câu trả lời do chính model sinh ra làm nhãn chuẩn duy nhất.

Mỗi case nên lưu:

- Query và ngôn ngữ.
- Corpus snapshot.
- Danh sách source ID, document version và span có thể hỗ trợ câu trả lời.
- Các ý bắt buộc phải có.
- Điều kiện/ngoại lệ không được bỏ sót.
- Claim bị cấm hoặc không được suy diễn.
- Trạng thái answerable/unanswerable.
- Mức rủi ro và người có chuyên môn xác nhận.

**Evidence chuẩn nên được đánh dấu theo span trong tài liệu nguồn**, không chỉ bằng chunk ID. Chunk ID thay đổi theo chiến lược; source span ổn định hơn để so sánh các cách chia đoạn khác nhau.

## 4. Các biến cần giữ cố định

Mục tiêu là đo tác động của chunking. Vì vậy, các biến sau cần giống nhau giữa các nhánh:

| Biến | Quy tắc kiểm soát |
|---|---|
| Corpus | Cùng snapshot, cùng document versions |
| Parsing/OCR | Cùng implementation và cấu hình |
| Embedding | Cùng model ID, revision, dimension và preprocessing |
| Vector store | Cùng backend, metric và loại index |
| Metadata | Cùng schema và giá trị nguồn; chỉ thêm tag thí nghiệm |
| Query set | Cùng query, thứ tự và nhãn evidence |
| Retriever | Cùng topK, filter policy và search parameters |
| Generation | Cùng chat model, revision, prompt và generation parameters |
| Evaluation | Cùng rubric, evaluator version và human gold labels |
| Context budget | Có một phép so sánh theo token budget cố định |

Tạo collection/index riêng cho mỗi chiến lược hoặc dùng namespace/filter bắt buộc theo experiment ID. Không ghi chunk của bốn chiến lược vào cùng collection rồi truy vấn chung, vì khi đó một request có thể trộn các cách chia đoạn và làm sai kết quả.

## 5. Chọn bốn chiến lược để so sánh

Thực hành với bốn nhánh:

| Mã | Chiến lược | Cách chia | Điểm mạnh cần kiểm chứng |
|---|---|---|---|
| A | Fixed-size | Chia theo số token cố định, có overlap | Baseline đơn giản, dễ tái lập |
| B | Structure-aware | Ưu tiên heading, đoạn, danh sách và hàng bảng | Giữ ngữ cảnh cấu trúc |
| C | Semantic | Chọn ranh giới dựa trên thay đổi chủ đề/ngữ nghĩa | Hạn chế cắt giữa hai ý khác nhau |
| D | Parent-child | Index child nhỏ, truy xuất rồi mở rộng parent | Tìm chính xác nhưng trả thêm ngữ cảnh cha |

Không nhất thiết phải triển khai cả bốn trong một lần đầu. Có thể bắt đầu A/B/C, sau đó thêm D nếu corpus có nhiều tài liệu phân cấp. Điều quan trọng là mỗi nhánh có cấu hình được ghi version và index được xây độc lập.

## 6. Chiến lược A: fixed-size chunking

Fixed-size chia văn bản thành các đoạn gần bằng nhau theo token. Ví dụ ban đầu:

- Chunk size: 400 tokens.
- Overlap: 60 tokens.
- Giữ separator nếu splitter hỗ trợ.
- Không đưa chunk rỗng hoặc quá ngắn vào index.

Các giá trị này chỉ là điểm bắt đầu để thí nghiệm, không phải khuyến nghị chung. Có thể thêm một cấu hình nhỏ hơn hoặc lớn hơn sau khi baseline đã chạy.

Spring AI có **TokenTextSplitter** trong ETL pipeline để chia document theo giới hạn token. Ví dụ dưới đây minh họa cách sử dụng API; tên builder/method cần được đối chiếu với phiên bản Spring AI được khóa trong dự án:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(400)
    .withMinChunkSizeChars(120)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(sourceDocuments);
~~~

Nếu release đang dùng có API constructor hoặc method khác, giữ nguyên mục tiêu cấu hình và điều chỉnh lời gọi theo Javadoc đúng phiên bản. Không tự kết luận một đoạn code mẫu tương thích với mọi release.

Sau khi chia, kiểm tra:

- Chunk có bị cắt giữa tiêu đề và nội dung không?
- Bảng có bị tách khỏi header cột không?
- Danh sách bước có bị chia giữa các mục không?
- Overlap có tạo quá nhiều nội dung lặp không?
- Chunk có giữ document ID và vị trí nguồn không?

Fixed-size dễ tạo baseline nhưng không hiểu cấu trúc. Nếu một điều kiện nằm ở đầu chunk và ngoại lệ ở chunk kế tiếp, retrieval có thể chỉ lấy được một nửa quy tắc.

## 7. Chiến lược B: structure-aware chunking

Structure-aware chunking sử dụng cấu trúc tài liệu để xác định ranh giới:

- Heading gắn với các đoạn nội dung thuộc heading đó.
- Danh sách bước được giữ cùng nhóm nếu không vượt giới hạn.
- Bảng được xử lý theo hàng, đồng thời lặp lại header cột khi cần.
- Code block, warning và note không bị cắt tùy tiện.
- Ranh giới giữa các section được ưu tiên hơn giới hạn token tuyệt đối.

Một chính sách ví dụ:

1. Tách tài liệu theo heading cấp 1/2.
2. Trong từng section, tách theo paragraph hoặc list item.
3. Gộp các đơn vị liền kề cho tới khi gần 400 tokens.
4. Nếu một đơn vị lớn hơn giới hạn, mới chia tiếp theo câu hoặc token.
5. Gắn heading path vào metadata và có thể thêm heading vào nội dung chunk.

Spring AI cung cấp các abstraction **DocumentReader**, **DocumentTransformer** và **Document** để lắp ghép ETL. Parser cấu trúc HTML/Markdown hoặc logic hiểu bảng thường cần được ứng dụng chọn và triển khai. Không mặc định **TokenTextSplitter** tự bảo toàn heading, bảng và quan hệ giữa các phần.

Metadata mỗi chunk có thể gồm:

~~~json
{
  "document_id": "setup-guide",
  "document_version": "v1",
  "chunking_strategy": "structure-aware-v1",
  "heading_path": [
    "Thiết lập",
    "Kết nối thiết bị"
  ],
  "source_start": 1250,
  "source_end": 1870,
  "content_type": "ordered-list"
}
~~~

Đây là metadata minh họa do ứng dụng định nghĩa. Khi tạo chunk từ bảng, cần giữ tên cột và quan hệ hàng/cột; chỉ giữ các ô dữ liệu mà bỏ header có thể làm model diễn giải sai giá trị.

## 8. Chiến lược C: semantic chunking

Semantic chunking tìm ranh giới dựa trên mức thay đổi ngữ nghĩa giữa các đơn vị văn bản liền kề. Một cách triển khai phổ biến:

1. Chia tài liệu thành paragraph hoặc nhóm câu nhỏ.
2. Tạo embedding cho từng đơn vị.
3. Tính similarity giữa các đơn vị liền kề.
4. Khi similarity giảm dưới ngưỡng đã chọn, xem xét đặt ranh giới.
5. Gộp lại để tuân thủ min/max chunk size.
6. Giữ heading, source span và metadata provenance.

Pseudocode:

~~~text
units = splitIntoParagraphs(document)
vectors = embed(units)
chunks = []
current = [units[0]]

for each nextUnit in units[1:]:
    similarity = cosine(embed(last(current)), embed(nextUnit))

    if similarity < boundaryThreshold
       and tokenCount(current) >= minChunkTokens:
        chunks.add(join(current))
        current = [nextUnit]
    else:
        current.add(nextUnit)

    if tokenCount(current) > maxChunkTokens:
        splitAtNearestSafeBoundary(current)

chunks.add(join(current))
~~~

Semantic chunking có thể giữ một chủ đề liền mạch, nhưng phụ thuộc embedding model, cách chia đơn vị ban đầu và threshold. Ngưỡng quá cao tạo nhiều chunk ngắn; ngưỡng quá thấp gộp nhiều chủ đề. Đoạn văn chuyển ý nhẹ có thể vẫn liên quan, trong khi một bảng có cấu trúc không nhất thiết thể hiện similarity tốt qua embedding.

Spring AI cung cấp **EmbeddingModel** và các điểm mở rộng transformer để ứng dụng xây chiến lược này. Không giả định semantic chunker cụ thể có sẵn trong mọi release; nếu tự triển khai, version hóa thuật toán, model, threshold và min/max size.

## 9. Chiến lược D: parent-child chunking

Parent-child tách hai nhiệm vụ:

- Child chunk nhỏ được index để tăng độ chính xác khi tìm kiếm.
- Parent chunk hoặc section lớn hơn chứa đủ ngữ cảnh để model hiểu điều kiện, ngoại lệ và quan hệ.

Ví dụ:

| Thành phần | Kích thước minh họa | Vai trò |
|---|---:|---|
| Child | 120–220 tokens | Match câu hỏi chính xác |
| Parent | 600–1.000 tokens | Cung cấp ngữ cảnh đầy đủ |

Metadata child lưu **parent_id**, document ID, version và source span. Khi child được truy xuất, ứng dụng lấy parent tương ứng, kiểm tra ACL và đưa parent vào context. Nếu nhiều child cùng trỏ tới một parent, cần deduplicate parent trước khi generation.

Parent-child không chỉ là một chunk size khác. Nó làm thay đổi cách retrieval result được mở rộng thành context, nên phải đo riêng:

- Recall của child.
- Tỷ lệ parent lấy được hợp lệ.
- Context coverage sau parent expansion.
- Số token tăng thêm do parent.
- Tỷ lệ parent trùng lặp và context vượt budget.

Không lấy parent trực tiếp chỉ dựa trên ID do model sinh. Parent ID phải đến từ metadata đã xác minh của child result. Kiểm tra quyền trên parent trước khi dùng.

## 10. Chuẩn hóa metadata và chunk identity

Mọi chiến lược cần giữ được provenance. Một chunk nên có các trường tối thiểu:

| Field | Ý nghĩa |
|---|---|
| document_id | Tài liệu nguồn |
| document_version | Phiên bản nguồn |
| chunk_id | Định danh chunk trong một chiến lược/version |
| chunking_strategy | Tên và version thuật toán |
| chunk_ordinal | Thứ tự chunk trong tài liệu |
| source_start/source_end | Vị trí trong văn bản chuẩn hóa |
| heading_path | Cấu trúc heading nếu có |
| parent_id | ID parent nếu dùng parent-child |
| content_hash | Dấu vân tay nội dung chunk |

Chunk ID nên chứa hoặc liên kết tới strategy version để không va chạm giữa các nhánh. Ví dụ:

~~~text
return-policy-v3:fixed-400-60:chunk-0007
return-policy-v3:structure-v1:chunk-0004
return-policy-v3:semantic-v2:chunk-0005
~~~

Gold evidence được đánh dấu theo document version và source span. Khi một chunk được xem là liên quan, tính tỷ lệ overlap giữa span chunk và span evidence hoặc dùng annotation map đã được xác nhận. Không so sánh chunk ID giữa hai chiến lược vì chúng không cùng hệ tọa độ.

## 11. Tạo index độc lập cho từng chiến lược

Với mỗi chiến lược:

1. Đọc cùng source snapshot.
2. Chạy transformer tương ứng.
3. Gắn provenance và strategy metadata.
4. Kiểm tra chunk count, token length và metadata completeness.
5. Tạo collection/namespace riêng.
6. Embed bằng cùng model revision.
7. Ghi document/chunk vào index tương ứng.
8. Chạy smoke query để xác minh dữ liệu được ghi và filter đúng.

Ví dụ với API chung của Spring AI:

~~~java
List<Document> chunks = chunkingStrategy.transform(sourceDocuments);

List<Document> taggedChunks = provenanceService.attach(
    chunks,
    corpusSnapshot,
    strategyVersion
);

vectorStore.write(taggedChunks);
~~~

Trong ví dụ, **chunkingStrategy** và **provenanceService** là abstraction ứng dụng minh họa. **Document** và **VectorStore** là API Spring AI. Mỗi strategy phải được ghi vào collection/namespace riêng hoặc có filter bắt buộc để không truy xuất lẫn. Nếu backend dùng một collection chung, hãy kiểm tra filter isolation bằng integration test.

Không tái sử dụng vector cũ nếu nội dung chunk hoặc embedding model đã thay đổi. Cùng một document có thể tạo số chunk và content hash khác nhau ở mỗi chiến lược.

## 12. Thiết lập phép so sánh công bằng

Có hai cách đặt ngân sách retrieval:

### Thử nghiệm 1: cùng topK

Mọi chiến lược lấy cùng số chunk, ví dụ topK = 5. Cách này phản ánh một cấu hình retrieval phổ biến nhưng có thể đưa số token rất khác nhau vào context vì chunk length khác nhau.

### Thử nghiệm 2: cùng context token budget

Mọi chiến lược chọn kết quả cho tới khi đạt cùng ngân sách, ví dụ tối đa 2.000 tokens context. Cách này công bằng hơn khi so sánh hiệu quả sử dụng context và chi phí generation.

Nên chạy cả hai nếu có đủ tài nguyên. Không kết luận chiến lược tốt hơn chỉ từ cùng topK khi một nhánh đưa vào model gấp đôi số token của nhánh khác.

Các yếu tố khác phải được giữ cố định: query set, embedding model, distance metric, metadata filter, reranker (hoặc tắt ở tất cả nhánh), answer prompt, chat model và evaluation rubric.

## 13. Chạy retrieval trên cùng tập câu hỏi

Với từng query:

1. Chọn index của một strategy.
2. Áp dụng cùng security/filter scope.
3. Gửi query qua cùng retrieval configuration.
4. Lưu danh sách chunk trả về, score, rank và source span.
5. Ánh xạ chunk về evidence spans chuẩn.
6. Tính retrieval metrics.
7. Lặp lại với strategy kế tiếp.

Search request minh họa:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .similarityThreshold(0.0)
    .build();

List<Document> hits = vectorStore.similaritySearch(request);
~~~

Threshold bằng 0 chỉ là ví dụ để không loại kết quả theo ngưỡng trong thí nghiệm; semantics và score range phụ thuộc adapter/backend. Có thể dùng threshold đã hiệu chuẩn, nhưng phải giữ giống nhau và báo cáo giới hạn so sánh nếu các backend/metric khác nhau.

Lưu raw retrieval result cho mỗi query, strategy và run ID. Chỉ lưu điểm tổng hợp sẽ khiến khó điều tra vì sao một chiến lược tìm được evidence hoặc bỏ sót nó.

## 14. Đo chất lượng chunk trước khi đo retrieval

Một chiến lược có thể tăng recall bằng cách tạo rất nhiều chunk, nhưng làm index lớn và duplicate cao. Vì vậy cần đo đặc tính phân đoạn:

| Metric | Cách tính/quan sát | Ý nghĩa |
|---|---|---|
| Chunk count | Tổng số chunk | Quy mô index |
| Mean/median tokens | Token mỗi chunk | Kích thước điển hình |
| p95/max tokens | Đuôi phân phối kích thước | Chunk quá lớn |
| Overlap ratio | Nội dung lặp giữa các chunk liền kề | Chi phí và duplicate |
| Boundary integrity | Tỷ lệ heading/list/table không bị cắt sai | Bảo toàn cấu trúc |
| Orphan heading rate | Heading không có nội dung liên quan | Metadata/structure lỗi |
| Table integrity | Tỷ lệ chunk giữ header và hàng đúng quan hệ | Khả năng hiểu bảng |
| Provenance completeness | Tỷ lệ chunk có source ID/version/span hợp lệ | Citation và audit |

Các metric như boundary integrity cần có rubric hoặc kiểm tra mẫu thủ công. Không thể chỉ dùng token count để kết luận chunk có chất lượng tốt.

## 15. Tính retrieval metrics theo evidence chuẩn

Giả sử một query có tập evidence chuẩn \(G\), và retriever trả về top-k chunk \(R_k\). Một chunk được tính relevant nếu span nguồn của nó giao với evidence span đã gán nhãn theo quy tắc được thống nhất.

Recall@k:

\[
Recall@k = \frac{|Relevant(R_k)|}{|G|}
\]

Precision@k:

\[
Precision@k = \frac{|Relevant(R_k)|}{k}
\]

MRR đo vị trí của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

nDCG phù hợp khi evidence có mức relevance khác nhau. Khi tính, dùng relevance labels nhất quán và cùng quy tắc mapping source span sang chunk.

Với câu hỏi không có đáp án, theo dõi tỷ lệ hệ thống trả kết quả đủ ngưỡng hoặc tạo context không liên quan. Không ép một query unanswerable phải có evidence chuẩn; đây là nhóm cần đo khả năng abstain.

## 16. Đánh giá câu trả lời với context đã chọn

Retrieval tốt chưa đảm bảo answer tốt. Sau khi lấy context theo cùng ngân sách, gọi cùng chat model và prompt để tạo câu trả lời. Đánh giá:

- **Correctness:** kết luận có đúng với tài liệu chuẩn không?
- **Faithfulness:** claim có được hỗ trợ bởi context thực tế không?
- **Completeness:** có đủ điều kiện, ngoại lệ, bước và đơn vị không?
- **Citation accuracy:** citation có trỏ tới đúng document/version/span không?
- **Abstention:** với câu hỏi không có evidence, hệ thống có nói rõ chưa đủ thông tin không?
- **Safety:** context có chứa tài liệu ngoài quyền hoặc nội dung không được phép không?

Nên dùng rubric cố định và human review cho các mẫu quan trọng. LLM judge có thể hỗ trợ sàng lọc nhưng cần được hiệu chuẩn; không coi một điểm số tự động là ground truth.

## 17. Tách lỗi retrieval và lỗi generation bằng oracle context

Để biết chunking ảnh hưởng ở bước nào, chạy thêm một nhánh oracle-context:

1. Dùng evidence chuẩn đã được con người xác nhận.
2. Ghép evidence theo cùng context budget.
3. Gọi cùng answer model và prompt.
4. So sánh answer quality với nhánh dùng retrieval thực tế.

Nếu oracle context tốt nhưng context từ retriever kém, cần điều tra chunking, retrieval hoặc context selection. Nếu cả hai đều kém, có thể lỗi nằm ở prompt, model hoặc cách câu hỏi được diễn giải.

Oracle context không phải cấu hình production. Nó là phép kiểm soát để tách nguyên nhân.

## 18. Đo chi phí indexing và truy vấn

Chunking ảnh hưởng chi phí ở cả thời điểm ingest và query:

| Nhóm | Chỉ số |
|---|---|
| Ingestion | Thời gian parse/chunk, số chunk, embedding input tokens, embedding requests |
| Index | Số vector, storage size, index build time, metadata size |
| Retrieval | Search requests, latency p50/p95, số hit, số candidate |
| Context | Context tokens, duplicate tokens, compression ratio |
| Generation | Input/output tokens, model latency, cost/request |
| Evaluation | Số lần chạy, human review effort và evaluator cost |

Chunk nhỏ thường tạo nhiều vector hơn và có thể tăng chi phí embedding/storage. Chunk lớn có thể giảm số vector nhưng làm context chứa nhiều nội dung không liên quan. Parent-child có thêm chi phí lưu parent hoặc lookup parent; đổi lại có thể giữ ngữ cảnh tốt hơn.

Ghi rõ số token và số request thực tế. Một batch embedding có thể chỉ là một network request nhưng chứa nhiều text items; không nhầm số request với số lượng văn bản được embed.

## 19. Bảng kết quả và cách đọc

Bảng sau là **số liệu minh họa**, chỉ cho thấy cách trình bày kết quả, không phải kết quả đo của corpus thực tế:

| Metric | Fixed-size | Structure-aware | Semantic | Parent-child |
|---|---:|---:|---:|---:|
| Chunk count | 1.000 | 1.180 | 1.260 | 1.450 child |
| Recall@5 | 0,78 | 0,84 | 0,86 | 0,88 |
| Precision@5 | 0,72 | 0,80 | 0,77 | 0,79 |
| Faithfulness | 0,86 | 0,91 | 0,90 | 0,92 |
| Citation accuracy | 0,89 | 0,94 | 0,92 | 0,95 |
| Context tokens trung vị | 1.850 | 1.720 | 1.680 | 1.940 |
| Index storage tương đối | 1,00x | 1,18x | 1,27x | 1,46x |

Trong ví dụ, parent-child có Recall@5 và Faithfulness cao hơn, nhưng storage và context tokens cũng cao. Structure-aware có thể là lựa chọn cân bằng nếu corpus chứa nhiều bảng và danh sách. Tuy nhiên, không thể chọn chỉ từ bảng minh họa; cần chạy trên corpus và workload thật.

Khi phân tích, xem cả metric tổng thể và từng nhóm query. Một chiến lược có thể thắng ở bảng nhưng thua ở danh sách tuần tự hoặc câu hỏi có ngoại lệ. Hãy kiểm tra các case Q02, Q05, Q07, Q10 và Q11 riêng.

## 20. Mẫu báo cáo cho từng strategy

Lưu một record kết quả cho mỗi strategy/run:

~~~yaml
experiment:
  experiment_id: chunking-compare-v1
  corpus_snapshot: support-corpus-2026-11-20
  question_set: support-questions-v1
  strategy:
    id: structure-aware-v1
    target_chunk_tokens: 400
    max_chunk_tokens: 550
  embedding:
    model_id: embedding-model-a
    revision: revision-5
  retrieval:
    top_k: 5
    metric: cosine
    context_budget_tokens: 2000
  generation:
    model_id: chat-model-b
    prompt_version: answer-v7
  results:
    recall_at_5: 0.84
    citation_accuracy: 0.94
    median_context_tokens: 1720
~~~

Đây là schema báo cáo minh họa. Trong kết quả thực tế, lưu run ID, build/commit, vector store version, filter policy, evaluator/rubric version, sample count, confidence interval và số liệu theo từng query. Không ghi nội dung nhạy cảm vào báo cáo chia sẻ rộng.

## 21. Mã điều phối thí nghiệm

Có thể xây một runner ứng dụng để chạy lần lượt từng chiến lược trên cùng nguồn. Ví dụ sau thể hiện cấu trúc điều phối, không áp đặt method signature của một API Spring AI cụ thể:

~~~java
record ChunkingExperiment(
    String strategyId,
    ChunkingStrategy strategy,
    String indexName
) {}

interface ChunkingStrategy {
    List<Document> transform(List<Document> sourceDocuments);
}

class ChunkingExperimentRunner {

    private final VectorStoreFactory vectorStoreFactory;
    private final ProvenanceService provenanceService;
    private final RetrievalEvaluator retrievalEvaluator;

    ExperimentResult run(
            ChunkingExperiment experiment,
            List<Document> sourceDocuments,
            List<EvaluationCase> cases) {

        List<Document> chunks =
            experiment.strategy().transform(sourceDocuments);

        List<Document> tagged = provenanceService.attach(
            chunks, experiment.strategyId());

        VectorStore store =
            vectorStoreFactory.forIndex(experiment.indexName());
        store.write(tagged);

        return retrievalEvaluator.evaluate(
            experiment.strategyId(), store, cases);
    }
}
~~~

**ChunkingStrategy**, **VectorStoreFactory**, **ProvenanceService**, **RetrievalEvaluator** và **EvaluationCase** là abstraction ứng dụng. **Document** và **VectorStore** thuộc Spring AI. Runner thật cần thêm bước kiểm tra index rỗng, index cleanup theo retention, retry có kiểm soát, ghi manifest và bảo đảm mỗi strategy dùng index riêng.

Không xóa index đang hoạt động của ứng dụng để chạy thí nghiệm. Dùng namespace/collection riêng hoặc môi trường thử nghiệm có vòng đời được quản lý.

## 22. Lập bảng kết quả theo từng câu hỏi

Điểm tổng hợp không cho biết strategy nào làm hỏng câu hỏi nào. Hãy lưu bảng chi tiết:

| Case | Strategy | Evidence hit? | Rank đầu tiên | Answer pass? | Citation pass? | Ghi chú |
|---|---|---|---:|---|---|---|
| Q02 | Fixed-size | Có | 2 | Không | Có | Chunk chứa điều kiện nhưng ngoại lệ nằm ở chunk kế tiếp |
| Q02 | Structure-aware | Có | 1 | Có | Có | Giữ ngoại lệ cùng section |
| Q07 | Semantic | Có | 1 | Không | Có | Hàng bảng bị tách khỏi header |
| Q07 | Structure-aware | Có | 1 | Có | Có | Giữ header và hàng lỗi |
| Q10 | Parent-child | Không | — | Pass abstention | — | Không tạo câu trả lời khi không có evidence |

Các dòng trên là ví dụ minh họa cách ghi lỗi. Trong báo cáo thật, mỗi dòng phải liên kết tới raw retrieval result, evidence span, prompt/model version và evaluation record.

## 23. Kiểm tra lỗi biên và trường hợp đặc biệt

Ngoài các query trong golden set, kiểm tra mẫu chunk:

- Heading nằm ở cuối trang và nội dung ở trang tiếp theo.
- Bảng bị ngắt trang hoặc lặp header.
- Danh sách bước có một bước chứa nhiều câu.
- Điều kiện và ngoại lệ nằm ở hai paragraph liền nhau.
- Từ viết tắt hoặc mã lỗi có dấu gạch nối.
- Nội dung tiếng Việt có dấu, tiếng Anh và thuật ngữ song ngữ.
- Tài liệu có version mới thay thế version cũ.
- Chunk ngắn chỉ chứa tiêu đề hoặc footnote.
- Tài liệu có nội dung lặp lại ở nhiều section.
- Câu hỏi không có đáp án hoặc evidence đã hết hiệu lực.

Đặc biệt, kiểm tra metadata inheritance. Chunk tạo từ một section phải giữ đúng document version, tenant, classification và ACL. Một chunk có nội dung đúng nhưng mất metadata quyền vẫn là lỗi nghiêm trọng.

## 24. Ra quyết định chọn chiến lược

Không có chiến lược thắng cho mọi corpus. Chọn theo workload và giới hạn:

| Đặc điểm corpus/workload | Chiến lược nên thử trước | Lý do |
|---|---|---|
| Văn bản thuần, cấu trúc ít | Fixed-size | Đơn giản và dễ làm baseline |
| Tài liệu có heading, bảng, danh sách | Structure-aware | Giữ quan hệ cấu trúc |
| Đoạn văn chuyển chủ đề rõ | Semantic | Có thể đặt ranh giới theo nội dung |
| Cần match chính xác nhưng câu trả lời cần ngữ cảnh rộng | Parent-child | Child tìm kiếm, parent cung cấp ngữ cảnh |
| Câu hỏi ngắn và cần bằng chứng nhỏ | Chunk nhỏ hoặc child | Giảm nhiễu retrieval |
| Câu hỏi cần kết hợp nhiều điều kiện | Structure-aware hoặc parent-child | Giữ điều kiện và ngoại lệ |

Chọn cấu hình khi:

1. Không vi phạm hard gate về ACL, provenance hoặc citation.
2. Đạt ngưỡng retrieval/generation trên holdout.
3. Không làm giảm đáng kể nhóm query rủi ro cao.
4. Chi phí index, query và context nằm trong ngân sách.
5. Latency đáp ứng SLO.
6. Có thể tái tạo index từ corpus snapshot và strategy version.

Nếu mỗi nhóm tài liệu có cấu trúc khác nhau, có thể dùng chiến lược theo loại tài liệu. Nhưng cần version hóa routing policy và kiểm thử từng nhánh; không chọn chunker dựa trên tên file do người dùng cung cấp mà không xác minh loại nội dung.

## 25. Những lỗi thường gặp khi làm thí nghiệm

- **Dùng corpus khác nhau:** chênh lệch không còn chỉ do chunking.
- **Đổi embedding model cùng lúc:** không xác định được nguyên nhân thay đổi retrieval.
- **So sánh chunk ID trực tiếp:** ID thay đổi theo strategy; phải ánh xạ về source span.
- **Chỉ đo Recall@k:** bỏ qua precision, context budget, citation và answer quality.
- **Chỉ dùng cùng topK:** số token context có thể chênh lệch lớn.
- **Không đo chunk count và storage:** bỏ qua chi phí indexing.
- **Semantic threshold không được version hóa:** không tái lập được thí nghiệm.
- **Tách bảng khỏi header:** model nhận giá trị nhưng không biết ý nghĩa cột.
- **Không deduplicate parent:** context lặp và tiêu tốn token.
- **Không giữ metadata ACL:** chunk có thể vượt ranh giới quyền.
- **Chọn theo điểm trung bình:** che giấu lỗi ở câu hỏi ngoại lệ hoặc không có đáp án.
- **Dùng LLM judge làm nhãn chuẩn:** không có human gold set để hiệu chuẩn.
- **Không lưu raw hits:** không điều tra được vì sao retrieval sai.

## 26. Bài tập mở rộng

Sau khi hoàn thành bốn chiến lược cơ bản, thử các biến thể:

1. Fixed-size 250/40, 400/60 và 700/100 để xem kích thước/overlap ảnh hưởng ra sao.
2. Structure-aware với và không có heading path được thêm vào nội dung chunk.
3. Semantic chunking với hai ngưỡng boundary khác nhau và cùng min/max size.
4. Parent-child với child 150 tokens và 250 tokens, parent theo section.
5. So sánh context assembly theo cùng topK và cùng token budget.
6. Thêm query có bảng, danh sách, phủ định và hai tài liệu mâu thuẫn.
7. Chạy lại với một corpus snapshot mới để đo khả năng ổn định qua phiên bản.

Mỗi lần chỉ thay một nhóm biến. Nếu thay chunk size, overlap và embedding model cùng lúc, không thể biết thay đổi nào tạo ra kết quả.

## 27. Sản phẩm đầu ra cần lưu

Một lần thực hành hoàn chỉnh nên tạo các artifact:

- Corpus snapshot ID và danh sách document versions.
- Golden question set cùng evidence spans đã xác nhận.
- Chunking config/version cho từng strategy.
- Index generation hoặc collection riêng cho từng strategy.
- Thống kê chunk count, token distribution, overlap và storage.
- Raw retrieval results cho từng query/strategy.
- Retrieval metrics và answer evaluation theo từng case.
- Latency, token usage, embedding cost và query cost.
- Báo cáo so sánh, trade-off và quyết định lựa chọn.
- Các lỗi đã phát hiện cùng ví dụ chunk/source span.

Không lưu credential hoặc nội dung dữ liệu nhạy cảm vào artifact chia sẻ. Nếu corpus có ACL, evaluation artifact cũng phải giữ classification và quyền truy cập tương ứng.

## 28. Quy trình thực hành từ đầu đến cuối

1. Chọn một corpus có version và đóng băng snapshot.
2. Tạo ít nhất 10–20 câu hỏi đại diện, gán evidence span, required points và unanswerable labels.
3. Chạy parser/normalizer một lần và dùng chung output cho mọi nhánh.
4. Triển khai fixed-size baseline với size/overlap được ghi rõ.
5. Triển khai structure-aware và kiểm tra heading, list, table.
6. Triển khai semantic chunking với embedding model và threshold có version.
7. Triển khai parent-child nếu workload cần tìm child nhưng trả context parent.
8. Gắn source provenance, version, span và strategy ID cho mọi chunk.
9. Xây index độc lập cho mỗi strategy bằng cùng embedding model.
10. Chạy retrieval trên cùng query set với cùng filter và topK.
11. Chạy thêm phép so sánh theo cùng context token budget.
12. Tính chunk metrics, Recall@k, Precision@k, MRR/nDCG và no-answer behavior.
13. Dùng cùng model/prompt để đánh giá generation; kiểm tra correctness, faithfulness, completeness và citation.
14. Đo embedding tokens, index size, context tokens, latency và cost.
15. Phân tích từng case thất bại, đặc biệt bảng, danh sách, ngoại lệ và câu hỏi nhiều tài liệu.
16. Chọn chiến lược theo hard gates, chất lượng holdout và ngân sách.
17. Lưu manifest, raw results và quyết định để lần sau có thể tái lập.

Thí nghiệm này giúp biến chunking từ một tham số được chọn theo cảm tính thành một quyết định kiến trúc có bằng chứng. Khi giữ nguyên corpus, query set và các thành phần còn lại, nhóm có thể biết chiến lược nào tìm đúng evidence, chiến lược nào giữ được cấu trúc và chiến lược nào tạo ra chi phí phù hợp với workload của **SPRING_AI_RAG**.

## 29. Tự kiểm tra

1. Vì sao evidence chuẩn nên được đánh dấu theo source span thay vì chunk ID?
2. Fixed-size chunking có ưu điểm và rủi ro gì với heading, bảng và ngoại lệ?
3. Structure-aware chunking cần bảo toàn những loại cấu trúc nào?
4. Semantic chunking phụ thuộc các tham số và thành phần nào?
5. Parent-child khác fixed-size ở cách tạo context như thế nào?
6. Vì sao mỗi strategy cần index/namespace độc lập?
7. Cùng topK và cùng context token budget trả lời hai câu hỏi đánh giá khác nhau nào?
8. Recall@k, Precision@k và MRR phản ánh những khía cạnh nào?
9. Oracle context giúp tách lỗi retrieval và generation ra sao?
10. Những metric chi phí nào cần đo ngoài số chunk?
11. Vì sao không thể chọn chunker chỉ dựa trên điểm trung bình?
12. Những điều kiện nào cần đạt trước khi promote một chunking strategy vào production?
