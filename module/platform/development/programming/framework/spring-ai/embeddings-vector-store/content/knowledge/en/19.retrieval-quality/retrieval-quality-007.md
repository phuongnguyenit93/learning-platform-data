# Phân tích kết quả sai do nguồn dữ liệu, chia đoạn, mô hình hoặc bộ lọc

Khi một câu hỏi trả về tài liệu sai, thiếu tài liệu đúng hoặc không có kết quả, nguyên nhân thường nằm ở một trong nhiều tầng của retrieval pipeline. Tài liệu nguồn có thể chưa được ingest hoặc đã lỗi thời; parser có thể làm mất nội dung; chunking có thể tách rời điều kiện khỏi câu trả lời; embedding model có thể biểu diễn kém thuật ngữ chuyên ngành; metadata filter có thể loại nhầm tài liệu; hoặc approximate nearest neighbor index có thể bỏ lỡ ứng viên phù hợp.

Nếu thay nhiều cấu hình cùng lúc, nhóm phát triển khó biết thay đổi nào đã sửa lỗi. Cách xử lý đáng tin cậy là bắt đầu từ một truy vấn có kết quả sai đã được xác nhận, lần theo từng tầng bằng dữ liệu và phép kiểm tra độc lập, rồi thay đổi một biến trong mỗi thử nghiệm. Với Spring AI, `EmbeddingModel` và `VectorStore` cung cấp các abstraction chính; ứng dụng cần bổ sung khả năng truy vết nguồn, chunk, model, filter và cấu hình index để giải thích vì sao một kết quả được trả về hoặc bị bỏ sót.

Bài này đưa ra quy trình chẩn đoán có bằng chứng, giúp phân biệt lỗi nguồn dữ liệu, lỗi parse/chunking, lỗi embedding model, lỗi filter và lỗi index/ranking. Mục tiêu là sửa đúng nguyên nhân và xác nhận kết quả bằng một truy vấn tái lập được.

## 1. Xác định chính xác lỗi retrieval

Trước khi điều tra, cần mô tả lỗi bằng một trường hợp cụ thể. Câu “search không tốt” chưa đủ để chẩn đoán. Hãy ghi lại:

- Query nguyên văn mà hệ thống nhận được.
- Người dùng, tenant, quyền truy cập và thời điểm truy vấn (dùng định danh đã được bảo vệ phù hợp).
- Bộ lọc metadata, `topK`, similarity threshold và các tham số retrieval.
- Corpus snapshot hoặc generation đang được truy vấn.
- Embedding model ID/revision dùng cho document và query.
- Danh sách document/chunk trả về theo thứ hạng.
- Tài liệu hoặc bằng chứng mà chuyên gia xác nhận lẽ ra phải xuất hiện.
- Kỳ vọng cụ thể: thiếu tài liệu đúng, trả tài liệu sai, sai phiên bản, sai tenant hay thứ hạng không phù hợp.

Phân loại biểu hiện trước khi tìm nguyên nhân:

| Biểu hiện | Câu hỏi chẩn đoán đầu tiên |
|---|---|
| Không có kết quả | Corpus có tài liệu phù hợp không? Filter hoặc threshold có loại hết kết quả không? |
| Có kết quả nhưng thiếu tài liệu đúng | Tài liệu đã được ingest và chunk đúng chưa? Model/index có tìm được nó không? |
| Tài liệu đúng có trong topK nhưng xếp quá thấp | Ranking/model/chunk context có vấn đề không? |
| Tài liệu cũ được ưu tiên | Nguồn, version, status hoặc effective date có được cập nhật không? |
| Tài liệu của tenant khác xuất hiện | Filter và authorization boundary có bị thiếu hoặc áp dụng sai không? |
| Câu trả lời RAG sai dù retrieval có vẻ đúng | Context có đủ, thứ tự và nội dung chunk có bị cắt hoặc mâu thuẫn không? |

Phân biệt retrieval error với generation error. Nếu tài liệu đúng đã được trả về đầy đủ nhưng mô hình sinh bỏ qua hoặc diễn giải sai, cần điều tra bước prompt/context/generation. Bài này tập trung vào phần tìm và xếp hạng tài liệu trước khi chúng được đưa vào context.

## 2. Mô hình hóa pipeline để khoanh vùng

Một luồng retrieval điển hình có thể chia thành các tầng:

```mermaid
flowchart TD
    A["Nguồn tài liệu"] --> B["Đọc, parse, OCR và chuẩn hóa"]
    B --> C["Chunking và gắn metadata"]
    C --> D["EmbeddingModel tạo document vectors"]
    D --> E["VectorStore và vector index"]
    Q["Query người dùng"] --> Q1["Chuẩn hóa / query rewrite nếu có"]
    Q1 --> Q2["EmbeddingModel tạo query vector"]
    Q2 --> F["Search + metadata filter"]
    E --> F
    F --> G["Ranking / reranking / post-processing"]
    G --> H["Context cho RAG"]
```

Lỗi ở một tầng có thể tạo ra triệu chứng giống tầng khác. Ví dụ, không tìm thấy tài liệu có thể do tài liệu chưa được ingest, do filter sai, do threshold quá cao hoặc do model không xếp tài liệu đó vào topK. Vì vậy, hãy kiểm tra từ dữ liệu nguồn tiến dần tới kết quả search; không bắt đầu bằng cách đổi model ngay.

Một nguyên tắc hữu ích là phân biệt hai câu hỏi:

1. **Tài liệu có tồn tại trong tập dữ liệu mà request được phép tìm không?** Đây là câu hỏi về nguồn, ingest, version và quyền.
2. **Nếu tồn tại và được phép tìm, retrieval có đưa nó vào candidate set và xếp hạng đủ cao không?** Đây là câu hỏi về chunk, embedding, filter, index và ranking.

## 3. Thu thập bằng chứng trước khi thay cấu hình

Mỗi lần điều tra nên có một diagnostic record. Ví dụ:

| Thuộc tính | Giá trị minh họa |
|---|---|
| `queryId` | `q-credential-rotation-01` |
| Query | “Dịch vụ không kết nối database sau khi đổi mật khẩu, cần làm gì?” |
| Corpus generation | `knowledge-v12` |
| Model | `embedding-model-a@revision-3` |
| Chunking config | `chunk-v4` |
| Filter | `tenantId=tenant-a AND status=PUBLISHED` |
| `topK` | 10 |
| Threshold | 0.70 |
| Expected document | `doc-credential-rotation` |
| Observed result | `doc-postgresql-installation`, `doc-connection-pool` |

Các giá trị chỉ minh họa. Khi ghi query và metadata thật, cần tuân thủ chính sách bảo vệ dữ liệu; có thể lưu query đã giả danh hóa hoặc dùng `queryId` để tham chiếu tới dữ liệu được bảo vệ.

Giữ nguyên cấu hình và corpus snapshot ban đầu để tạo baseline. Mỗi lần thử chỉ thay một yếu tố, ví dụ bỏ threshold trong một lần chạy chẩn đoán, rồi bật lại và thử thay `topK` trong một lần khác. Không đồng thời đổi chunk size, model, filter và index vì sẽ mất khả năng quy kết nguyên nhân.

## 4. Kiểm tra nguồn dữ liệu trước tiên

Nếu tài liệu đúng không có trong kết quả, hãy xác minh nó có trong corpus trước khi điều tra embedding.

### 4.1. Xác minh tài liệu đã được ingest

Kiểm tra bằng ID nguồn hoặc ID document ổn định:

- Nguồn có được phát hiện bởi ingestion job không?
- Job có hoàn tất hay đang ở `PENDING`, `FAILED` hoặc `DEAD_LETTER`?
- Document có được ghi vào đúng vector store, schema, collection và generation không?
- Bản ghi có bị xóa, archive hoặc đánh dấu inactive không?
- Ingestion có ghi vào tenant hoặc namespace khác với nơi query đang tìm không?

Đừng chỉ dựa vào log “ingestion completed” ở cấp job. Cần xác nhận bản ghi hoặc chunk thực sự tồn tại trong backend và thuộc đúng generation.

### 4.2. Kiểm tra phiên bản và độ mới

Một nguồn có thể tồn tại nhưng vector store vẫn giữ nội dung cũ. Đối chiếu:

- `sourceVersion` hoặc revision từ hệ thống nguồn.
- `documentVersion`/`chunkVersion` được lưu cùng record.
- `contentHash` hoặc fingerprint của text đã embed.
- `ingestedAt`, `publishedAt`, `effectiveFrom` và `effectiveTo` nếu nghiệp vụ có thời hạn.
- Trạng thái xóa hoặc thu hồi của nguồn.

Ví dụ, tài liệu hướng dẫn phiên bản 3.2 đã thay bằng 3.3. Nếu cả hai cùng được index và query không lọc version, kết quả cũ có thể đứng trên kết quả mới. Đây là lỗi quản lý dữ liệu hoặc filter, không nhất thiết là lỗi embedding model.

### 4.3. Kiểm tra nội dung trích xuất

Đọc text sau parser/OCR, không chỉ mở file nguồn. Parser có thể:

- Bỏ mất nội dung trong bảng, header/footer hoặc hình ảnh.
- Đảo thứ tự cột và dòng.
- Ghép các đoạn không liên quan.
- Làm mất dấu tiếng Việt hoặc ký tự đặc biệt.
- Cắt code block, số hiệu phiên bản hoặc mã lỗi.
- Đưa watermark, số trang hoặc navigation text vào nội dung.

Nếu câu trả lời không xuất hiện trong extracted text, embedding model không thể tìm thấy bằng chứng đã bị mất trước đó. Sửa parser hoặc nguồn rồi ingest lại phần bị ảnh hưởng.

## 5. Kiểm tra chất lượng parse và chuẩn hóa

Tạo một bản kiểm tra gồm ba phiên bản:

1. Nội dung nguồn (file hoặc record ban đầu).
2. Text sau parse/OCR.
3. Text cuối cùng được đưa vào chunker/embedding.

So sánh chúng để tìm nội dung bị mất, lặp hoặc biến dạng. Có thể kiểm tra hash, số ký tự, số trang, số bảng, số heading và các marker quan trọng như mã lỗi hoặc version.

Ví dụ một bảng nguồn:

| Phiên bản | Trạng thái | Ngày hiệu lực |
|---|---|---|
| 3.2 | Archived | 2025-01-01 |
| 3.3 | Published | 2025-09-01 |

Nếu parser chỉ trích xuất “3.2 3.3 Archived Published” mà không giữ quan hệ cột/dòng, chunk có thể không còn biểu diễn được phiên bản nào đang hiệu lực. Cần chuyển bảng thành văn bản có cấu trúc rõ ràng trước khi chunk.

Chuẩn hóa cũng cần thận trọng. Xóa toàn bộ dấu câu có thể làm hỏng code, version hoặc mã lỗi; chuyển tất cả về chữ thường có thể không phù hợp với identifier phân biệt hoa/thường. Chỉ chuẩn hóa theo quy tắc đã kiểm thử cho loại dữ liệu đó.

## 6. Kiểm tra metadata của tài liệu

Metadata thường quyết định tài liệu có nằm trong phạm vi tìm kiếm hay không. Với mỗi tài liệu kỳ vọng, kiểm tra các trường:

- `sourceId`, `documentId`, `chunkId`.
- `tenantId`, `visibility`, `accessScope`.
- `status`, `publishedAt`, `effectiveFrom`, `effectiveTo`.
- `language`, `category`, `product`, `version`.
- `generationId` hoặc index namespace.

Đối chiếu metadata ở ba vị trí: nguồn có thẩm quyền, trạng thái ingestion và record thực tế trong vector store. Một lỗi mapping kiểu dữ liệu có thể khiến filter `status=PUBLISHED` không khớp nếu database lưu giá trị khác kiểu hoặc khác cách viết.

Không sửa metadata phân quyền chỉ để làm query trả về kết quả. Quyền truy cập phải lấy từ nguồn có thẩm quyền và luôn được giữ đúng trong mọi thử nghiệm. Khi kiểm tra filter, chỉ dùng tài khoản và tenant được phép xem dữ liệu đó.

## 7. Chẩn đoán lỗi chunking

Chunking quyết định đơn vị ngữ cảnh được embedding và trả về. Một chunk có thể chứa đúng từ khóa nhưng thiếu điều kiện làm thay đổi ý nghĩa.

Ví dụ nguồn:

```text
Đối với PostgreSQL 16, dùng connection pool HikariCP.
Sau khi thay đổi mật khẩu database, cập nhật secret và tạo lại connection pool.
Không áp dụng bước tạo lại pool nếu ứng dụng dùng cơ chế refresh credential động.
```

Nếu chunker tách câu cuối khỏi hai câu đầu, hệ thống có thể trả hướng dẫn “tạo lại pool” mà không kèm ngoại lệ. Nếu chunk quá nhỏ, câu trả lời và điều kiện có thể nằm ở hai chunk khác nhau.

### 7.1. Kiểm tra ranh giới chunk

Với mỗi query sai, xem các chunk liên quan và hỏi:

- Chunk có chứa đủ chủ ngữ, đối tượng và điều kiện không?
- Heading hoặc section title có được giữ cùng nội dung không?
- Bảng có bị chia giữa header và row không?
- Code block có bị cắt giữa câu lệnh và phần giải thích không?
- Các câu phủ định, ngoại lệ hoặc điều kiện áp dụng có bị tách khỏi hướng dẫn chính không?
- Overlap có đủ để giữ ngữ cảnh qua ranh giới không?

### 7.2. Kiểm tra kích thước và overlap

Chunk quá nhỏ thường làm mất ngữ cảnh; chunk quá lớn có thể trộn nhiều chủ đề và làm giảm độ chính xác của vector. Overlap quá thấp có thể cắt đứt tham chiếu; overlap quá cao tạo nhiều chunk gần giống nhau và làm kết quả topK bị lặp.

Đừng thay chunk size theo cảm giác. Tạo một nhóm query đại diện, lưu chunk hiện tại, thử cấu hình mới trên cùng corpus snapshot và so sánh:

- Recall@k của tài liệu/chunk cần tìm.
- Precision@k và tỷ lệ chunk trùng lặp.
- Mức độ đầy đủ của ngữ cảnh được trả về.
- Số token đưa vào context.
- Latency và chi phí embedding/indexing.

### 7.3. Kiểm tra parent-child và mapping về tài liệu gốc

Một số hệ thống embed chunk nhỏ nhưng khi retrieval cần lấy thêm parent section hoặc các chunk lân cận. Nếu mapping `chunkId → parentDocumentId/sectionId` sai, hệ thống có thể trả nội dung không thuộc tài liệu gốc hoặc không lấy được ngữ cảnh bổ sung.

Kiểm tra ID, `chunkIndex`, section path, parent ID và document version. Đảm bảo chunk được lấy thêm thuộc cùng tài liệu, cùng version và cùng quyền truy cập.

## 8. Kiểm tra embedding model và không gian vector

Nếu tài liệu đã parse và chunk đúng nhưng vẫn không xuất hiện trong candidate set, cần kiểm tra embedding.

### 8.1. Model dùng cho document và query có tương thích không?

Document vectors và query vectors phải được tạo trong không gian embedding tương thích. Kiểm tra:

- Provider, model ID và revision.
- Dimension của vector.
- Task type hoặc prefix dành cho document/query nếu model yêu cầu.
- Quy tắc normalization và preprocessing.
- Ngôn ngữ và giới hạn token.
- Model có thay đổi trong lúc index mà không re-embed corpus không.

Dimension giống nhau không có nghĩa hai model tạo ra vector có thể so sánh trực tiếp. Nếu document được embed bằng model A nhưng query bằng model B, similarity score có thể không còn ý nghĩa.

### 8.2. Kiểm tra model có hiểu ngôn ngữ và thuật ngữ không

Với corpus kỹ thuật, query có thể chứa tên API, class Java, mã lỗi, version, từ viết tắt hoặc thuật ngữ tiếng Anh trong câu tiếng Việt. Một model tổng quát có thể hiểu ý nghĩa câu nhưng không phân biệt chính xác identifier hoặc ký hiệu.

Tạo nhóm truy vấn kiểm tra riêng:

- Câu hỏi tiếng Việt về tài liệu tiếng Việt.
- Câu hỏi tiếng Việt về tài liệu tiếng Anh.
- Query pha trộn tiếng Việt và identifier.
- Tên class, method, property và package chính xác.
- Mã lỗi, version, model ID hoặc tên index.
- Từ đồng nghĩa và cách diễn đạt của người dùng.

Nếu model yếu ở identifier, có thể kết hợp keyword/full-text retrieval hoặc exact-match signal thay vì kỳ vọng semantic embedding xử lý tốt mọi loại chuỗi.

### 8.3. Kiểm tra truncation và input cuối cùng

Nếu chunk vượt giới hạn input của model, provider hoặc adapter có thể từ chối, cắt ngắn hoặc yêu cầu xử lý khác tùy implementation. Hãy ghi nhận số token đầu vào và xác minh nội dung thực tế đã được embed. Đừng chỉ xem text trước khi gọi model.

Kiểm tra prefix, title hoặc metadata có được ghép vào input không. Nếu query path và document path dùng template không tương thích, chất lượng có thể giảm dù cùng model ID.

## 9. Kiểm tra filter metadata độc lập với semantic search

Filter sai có thể loại bỏ tài liệu đúng trước khi kết quả được trả về. Để chẩn đoán, cần tách khả năng tìm kiếm nội dung khỏi điều kiện metadata, nhưng mọi thử nghiệm phải giữ nguyên authorization boundary.

Với một query và một tài khoản được phép truy cập:

1. Xác minh document kỳ vọng tồn tại trong đúng tenant/generation.
2. Kiểm tra từng filter field và kiểu dữ liệu của nó.
3. Đối chiếu biểu thức filter với metadata thực tế.
4. Kiểm tra toán tử AND/OR, null, giá trị enum và ngày hiệu lực.
5. Kiểm tra filter có được áp dụng ở tất cả query path, kể cả reranker/fallback không.

Ví dụ lỗi thường gặp:

| Metadata thực tế | Filter mong muốn | Vấn đề có thể xảy ra |
|---|---|---|
| `status="PUBLISHED"` | `status = 'published'` | Khác chữ hoa/thường nếu so sánh phân biệt case |
| `tenantId` lưu kiểu string | Filter truyền UUID hoặc kiểu khác | Không khớp kiểu dữ liệu |
| `publishedAt` lưu timestamp | Filter so sánh chuỗi | So sánh sai hoặc adapter từ chối |
| `isActive=false` | Filter kiểm tra field tồn tại | Bản ghi vẫn có thể được chọn |
| `generationId=gen-12` | Query không giới hạn generation | Kết quả từ generation cũ xuất hiện |

Không tắt filter tenant hoặc ACL trong môi trường production để “thử xem có kết quả không”. Nếu cần kiểm tra dữ liệu không filter, thực hiện trong môi trường cô lập với corpus thử nghiệm và quyền được phê duyệt.

## 10. Phân biệt filter lỗi với threshold quá cao

`topK` và similarity threshold có thể tạo ra triệu chứng không có kết quả dù candidate tồn tại.

- `topK` nhỏ có thể khiến tài liệu đúng nằm ngoài danh sách trả về.
- Threshold quá cao có thể loại tài liệu đúng có score thấp hơn ngưỡng.
- Filter quá hẹp có thể loại toàn bộ candidate trước hoặc sau bước vector search, tùy backend.

Thực hiện các phép thử có kiểm soát:

1. Giữ filter và tăng `topK` để kiểm tra tài liệu đúng có nằm sâu hơn không.
2. Giữ `topK`, tạm bỏ threshold trong môi trường chẩn đoán an toàn để xem candidate score/rank.
3. Kiểm tra từng filter clause bằng dữ liệu thử nghiệm có kiểm soát.
4. Khôi phục cấu hình chính sách và xác nhận kết quả cuối cùng vẫn tuân thủ quyền truy cập.

Nếu tài liệu xuất hiện khi bỏ threshold nhưng không xuất hiện với threshold hiện tại, nguyên nhân có thể là ngưỡng được hiệu chỉnh không phù hợp. Nếu tài liệu không xuất hiện ngay cả khi tăng `topK` và threshold không giới hạn, tiếp tục điều tra corpus, model, filter hoặc index.

## 11. Kiểm tra approximate nearest neighbor index

Một vector index như HNSW hoặc IVFFlat có thể đánh đổi recall lấy latency. Nếu tài liệu đúng tồn tại và vector tương thích nhưng không xuất hiện trong kết quả ANN, cần xác định index có bỏ lỡ ứng viên hay không.

Với backend hỗ trợ exact search hoặc chế độ scan chính xác, so sánh kết quả exact với ANN trên cùng query, corpus, filter và metric. Nếu exact search tìm thấy tài liệu nhưng ANN không tìm thấy, nguyên nhân có thể nằm ở index type, build parameters, query-time search effort hoặc tương tác giữa filter và ANN.

Với PGvector, có thể dùng các thiết lập query-time như `hnsw.ef_search` hoặc `ivfflat.probes` để thay đổi mức độ tìm kiếm. Tăng search effort thường cải thiện recall nhưng làm tăng latency. Tên tham số và cách áp dụng phải phù hợp với index type và phiên bản pgvector đang chạy.

Đừng kết luận index lỗi chỉ vì planner chọn sequential scan trên bảng nhỏ. Cần kiểm tra `EXPLAIN`, kích thước corpus, operator class, metric, statistics và query thực tế. Nếu exact/ANN khác biệt, đo recall trên evaluation set trước khi thay đổi tham số.

## 12. Kiểm tra ranking và kết quả trùng lặp

Khi tài liệu đúng có trong candidate set nhưng xếp hạng thấp, cần xem xét:

- Các chunk cạnh tranh có chứa từ ngữ trùng query nhiều hơn nhưng không trả lời đúng không?
- Chunk đúng có quá dài và trộn nhiều chủ đề không?
- Nhiều chunk gần giống nhau của cùng tài liệu chiếm hết topK không?
- Score giữa các model/index có bị so sánh sai không?
- Reranker có nhận đủ nội dung và metadata cần thiết không?
- Post-processing có loại nhầm chunk theo ID, version hoặc deduplication key không?

Có thể dùng deduplication theo `documentId` hoặc giới hạn số chunk mỗi tài liệu nếu nghiệp vụ phù hợp. Tuy nhiên, không loại các chunk khác nhau nhưng cùng tài liệu một cách máy móc; đôi khi nhiều đoạn là cần thiết để trả lời query phức tạp.

Nếu dùng reranker, lưu candidate list trước và sau reranking. Điều đó giúp xác định tài liệu đã bị bỏ sót ở vector retrieval hay bị xếp thấp ở reranking.

## 13. Dùng Spring AI để tái lập truy vấn

Hãy tạo một diagnostic harness gọi cùng `VectorStore` với query, `topK` và filter đã ghi lại. Ví dụ cơ bản không filter:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class RetrievalDiagnostic {

    private final VectorStore vectorStore;

    RetrievalDiagnostic(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Đây là ví dụ tái lập vector search ở mức abstraction. API cụ thể của `SearchRequest` và filter builder có thể thay đổi theo release Spring AI. Khi cần thử filter, tạo request bằng biểu thức được adapter hỗ trợ và ghi rõ filter đó trong diagnostic record.

Sau khi nhận `List<Document>`, ghi lại ID, metadata đã được phép hiển thị, thứ hạng và thông tin score nếu adapter cung cấp. Không giả định mọi `VectorStore` đều đặt score trong cùng một metadata key hoặc trả cùng định dạng score.

Nếu cần kiểm tra query embedding riêng, có thể gọi `EmbeddingModel` trong một công cụ chẩn đoán được kiểm soát. Không log vector đầy đủ theo mặc định; vector thường không hữu ích cho log vận hành và có thể làm tăng dung lượng telemetry.

## 14. So sánh các cấu hình bằng controlled experiment

Một lần thử tốt giữ nguyên các yếu tố không liên quan và thay đổi đúng một biến.

| Thử nghiệm | Giữ nguyên | Thay đổi | Kết luận có thể rút ra |
|---|---|---|---|
| Source check | Query và cấu hình retrieval | Sửa/đồng bộ nguồn | Xác định lỗi ingest hoặc version |
| Parser check | Nguồn, model, filter | Parser/normalization | Xác định mất hoặc biến dạng nội dung |
| Chunking check | Corpus text, model, filter | Chunk size/overlap/boundary | Xác định lỗi ngữ cảnh chunk |
| Model check | Corpus/chunk/filter/index policy | Embedding model/revision | So sánh chất lượng biểu diễn |
| Filter check | Query/model/index | Một filter clause | Xác định điều kiện loại candidate |
| ANN check | Vector, query, filter, metric | Exact vs ANN hoặc search effort | Xác định recall của index |
| Ranking check | Candidate pool | Reranker/dedup policy | Xác định lỗi xếp hạng/hậu xử lý |

Mỗi thử nghiệm cần lưu run ID, corpus snapshot, model/config fingerprint và kết quả. Nếu thay model, phải tạo lại document embeddings tương ứng; không so query vector từ model mới với document vectors của model cũ.

## 15. Ví dụ chẩn đoán một query không tìm thấy runbook đúng

Giả sử query là:

```text
Dịch vụ không kết nối PostgreSQL sau khi nhóm vận hành đổi mật khẩu. Cần làm gì?
```

Tài liệu kỳ vọng `doc-credential-rotation-v3` chứa hướng dẫn cập nhật secret và refresh connection pool. Kết quả chỉ trả `doc-postgresql-installation` và `doc-db-monitoring`.

Điều tra theo thứ tự:

1. **Nguồn:** kiểm tra `doc-credential-rotation-v3` có trong generation đang active không. Nếu chỉ có version cũ, sửa ingestion/version selection.
2. **Extracted text:** xác nhận đoạn “sau khi đổi mật khẩu” và bước cập nhật secret còn nguyên sau parser.
3. **Chunk:** kiểm tra hướng dẫn cập nhật secret có cùng chunk với heading và điều kiện áp dụng không.
4. **Metadata:** kiểm tra `tenantId`, `status`, `language`, `version` và `generationId` của chunk có khớp request không.
5. **Filter:** xác nhận filter không yêu cầu nhầm category hoặc trạng thái.
6. **Embedding:** kiểm tra document và query dùng cùng model revision; thử query diễn đạt khác và identifier liên quan.
7. **ANN/index:** so exact với ANN nếu backend hỗ trợ; xem tài liệu đúng có xuất hiện khi tăng search effort không.
8. **Ranking:** nếu tài liệu đúng đã nằm trong candidate set, kiểm tra reranker, dedup và `topK`.

Giả sử bước 1 phát hiện tài liệu đúng chưa được ingest vì event cập nhật nguồn bị dead-letter. Khi đó nguyên nhân gốc là ingestion/source lifecycle. Tăng `topK`, đổi model hoặc tăng `ef_search` sẽ không sửa được dữ liệu đang thiếu.

## 16. Diagnostic matrix theo triệu chứng

| Triệu chứng | Nguồn/ingest | Chunking | Model | Filter/index |
|---|---|---|---|---|
| Không có tài liệu đúng | Kiểm tra tồn tại/version trước | Kiểm tra text có bị mất | Kiểm tra model chỉ sau khi corpus đúng | Kiểm tra filter, threshold, ANN |
| Có tài liệu nhưng thiếu đoạn trả lời | Kiểm tra extracted text | Ưu tiên kiểm tra boundary/size | Kiểm tra embedding input | Kiểm tra topK/ranking |
| Trả tài liệu cũ | Kiểm tra version và trạng thái | Thường không phải nguyên nhân đầu tiên | Không nhất thiết | Kiểm tra effective date/generation filter |
| Tài liệu tenant khác | Kiểm tra metadata nguồn | Kiểm tra metadata được copy sang chunk | Không phải nguyên nhân chính | Kiểm tra ACL/filter ở mọi path |
| Query tiếng Việt, tài liệu tiếng Anh không tìm thấy | Xác nhận corpus có nội dung | Kiểm tra ngữ cảnh song ngữ | Kiểm tra multilingual capability | So sánh keyword/hybrid baseline |
| Mã lỗi hoặc class name tìm sai | Xác nhận identifier được parse nguyên vẹn | Tránh tách identifier | Đánh giá exact-match capability | Bổ sung keyword retrieval nếu cần |
| Exact search đúng, ANN sai | Xác nhận vector/corpus giống nhau | Không đổi chunk trước | Không đổi model trước | Tập trung index/search parameters |
| Candidate đúng nhưng xếp hạng thấp | Xác nhận version/authority | Kiểm tra chunk trùng và context | So score/model | Kiểm tra reranker/dedup/topK |

Matrix giúp chọn điểm bắt đầu; không thay thế bằng chứng thực tế. Một lỗi có thể có nhiều nguyên nhân liên quan, nhưng cần xác định nguyên nhân đầu tiên khiến tài liệu đúng biến mất khỏi pipeline.

## 17. Đo chất lượng trước và sau khi sửa

Một query đơn lẻ giúp tái hiện lỗi nhưng chưa đủ chứng minh thay đổi cải thiện hệ thống nói chung. Dùng evaluation set có query và relevance judgments để đo:

- **Recall@k:** tài liệu liên quan có xuất hiện trong top k không.
- **Precision@k:** bao nhiêu kết quả đầu là liên quan.
- **MRR:** thứ hạng của kết quả liên quan đầu tiên.
- **nDCG@k:** chất lượng thứ hạng khi có nhiều mức relevance.
- **Empty-result rate:** tỷ lệ query không có kết quả.
- **Stale-result rate:** tỷ lệ kết quả đã hết hiệu lực.
- **Cross-tenant leakage:** số kết quả không thuộc phạm vi được phép; mục tiêu phải là zero.

Đo theo từng nhóm query như câu hỏi tự nhiên, identifier, đa ngôn ngữ, version-specific và query cần filter. Điểm trung bình toàn tập có thể che giấu một nhóm quan trọng đang giảm chất lượng.

Khi thay parser hoặc chunking, chạy lại các query bị ảnh hưởng và toàn bộ regression set liên quan. Khi thay model, tạo embedding mới trên cùng corpus snapshot trước khi so sánh. Khi thay filter/ACL, kiểm tra cả chất lượng retrieval lẫn không rò rỉ dữ liệu.

## 18. Quan sát pipeline để điều tra trong production

Để rút ngắn thời gian điều tra, nên ghi nhận telemetry theo từng tầng:

| Tầng | Thuộc tính vận hành nên theo dõi |
|---|---|
| Ingestion/source | source version, ingest status, content hash, generation |
| Parse/chunk | parser version, chunking config, số chunk, token count, chunk IDs |
| Embedding | model alias/revision, dimension, latency, provider error category |
| Vector store | backend, index generation, operation latency, result count |
| Filter | filter profile/version, số candidate trước/sau filter nếu backend cung cấp |
| Ranking | topK, threshold, reranker version, candidate/result count |

Liên kết các bước bằng trace ID hoặc run ID. Không dùng query text, document content, token, user ID hoặc chunk ID có cardinality cao làm metric tags. Không ghi nội dung nhạy cảm vào trace/log nếu chưa có chính sách và kiểm soát truy cập phù hợp.

Nếu backend không cung cấp số candidate trước filter hoặc ANN internals, có thể cần một diagnostic query riêng trong môi trường kiểm soát. Không suy ra số candidate đã bị loại chỉ từ danh sách cuối cùng.

## 19. Những lỗi điều tra thường gặp

- **Đổi embedding model đầu tiên:** có thể che lấp lỗi nguồn hoặc filter và làm tăng chi phí re-embedding.
- **Tăng `topK` vô hạn:** tăng context và latency nhưng không sửa tài liệu bị thiếu hoặc filter sai.
- **Tắt filter để kiểm tra trong production:** có nguy cơ làm lộ dữ liệu ngoài phạm vi quyền.
- **Đổi chunk size và model cùng lúc:** không biết yếu tố nào tạo ra cải thiện.
- **Chỉ xem tiêu đề/snippet:** không xác định được parser hoặc chunk có giữ đủ bằng chứng không.
- **Không cố định corpus snapshot:** so sánh hai run trên dữ liệu khác nhau.
- **Nhầm score giữa các model:** similarity score không nhất thiết cùng thang đo.
- **Đổ lỗi cho ANN khi tài liệu chưa được ingest:** index không thể tìm bản ghi không tồn tại.
- **Không kiểm tra query path sau reranking:** tài liệu có thể bị loại ở bước hậu xử lý.
- **Không kiểm tra quyền ở fallback path:** query phụ có thể bỏ sót filter bảo mật.

## 20. Checklist chẩn đoán có bằng chứng

- [ ] Đã lưu query, query ID, thời điểm, tenant/scope và cấu hình retrieval.
- [ ] Đã xác định tài liệu đúng hoặc relevance judgment làm chuẩn đối chiếu.
- [ ] Đã cố định corpus generation và model/config fingerprint.
- [ ] Đã xác nhận document và chunk tồn tại trong đúng vector store.
- [ ] Đã kiểm tra version, status và effective date của nguồn.
- [ ] Đã so sánh file nguồn, extracted text và embedding input.
- [ ] Đã kiểm tra chunk boundary, heading, table, code và overlap.
- [ ] Đã xác nhận document/query dùng embedding space tương thích.
- [ ] Đã kiểm tra dimension, truncation, prefix và ngôn ngữ.
- [ ] Đã kiểm tra metadata field, kiểu dữ liệu và filter expression.
- [ ] Đã kiểm tra `topK`, threshold và điều kiện generation.
- [ ] Đã so exact với ANN nếu backend hỗ trợ.
- [ ] Đã kiểm tra candidate trước/sau reranking hoặc dedup.
- [ ] Mỗi thử nghiệm chỉ thay một biến và có run ID.
- [ ] Đã chạy evaluation/regression set sau khi sửa.
- [ ] Đã xác nhận quyền truy cập và không có cross-tenant leakage.
- [ ] Đã lưu nguyên nhân gốc, bằng chứng và thay đổi được áp dụng.

## 21. Quy trình xử lý một retrieval error

1. Tái hiện query sai trên corpus generation và cấu hình đã ghi nhận.
2. Xác định tài liệu/chunk đúng bằng nguồn có thẩm quyền hoặc relevance judgment.
3. Kiểm tra tài liệu đã được ingest vào đúng generation và còn hiệu lực.
4. So sánh nội dung nguồn, extracted text và chunk thực tế.
5. Xác minh metadata, tenant, version và filter expression.
6. Kiểm tra model/revision, dimension, preprocessing và query/document embedding compatibility.
7. So sánh exact search với ANN hoặc tăng search effort trong môi trường kiểm soát.
8. Kiểm tra ranking, threshold, reranker và post-processing.
9. Thay đổi một yếu tố, chạy lại query và evaluation set.
10. Ghi nguyên nhân gốc, bằng chứng, tác động và cách phòng ngừa regression.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Stanford Information Retrieval Book – Evaluation in Information Retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [pgvector – Indexing and Query Options](https://github.com/pgvector/pgvector)
- [BEIR – A Heterogeneous Benchmark for Information Retrieval](https://github.com/beir-cellar/beir)
