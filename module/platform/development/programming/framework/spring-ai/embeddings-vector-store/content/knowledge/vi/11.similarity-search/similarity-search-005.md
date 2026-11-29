# Đọc điểm truy xuất, thứ tự kết quả và nguồn của từng đoạn

Khi gọi tìm kiếm tương đồng trong Spring AI, ứng dụng thường nhận về một danh sách `Document`. Để sử dụng kết quả đúng cách, cần đọc được ba thông tin: **điểm truy xuất** cho biết mức độ liên quan theo cách tính của backend, **thứ tự** cho biết thứ hạng mà bộ tìm kiếm trả về, và **metadata nguồn** cho biết mỗi chunk đến từ tài liệu, phiên bản, trang hoặc mục nào.

Ba thông tin này có liên hệ nhưng không thay thế nhau. Score không phải xác suất câu trả lời đúng; thứ tự kết quả không tự giải thích nguồn; và `Document.id` thường là ID của chunk trong vector store chứ không nhất thiết là ID của tài liệu nghiệp vụ. Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần giữ được các thông tin này từ lúc ingestion để query pipeline có thể xếp hạng, kiểm tra quyền và hiển thị citation đáng tin cậy.

## 1. Kết quả similarity search gồm những gì?

Trong Spring AI, `VectorStoreRetriever` cung cấp API truy xuất; `VectorStore` mở rộng nó với các thao tác ghi và xóa. Một truy vấn bằng văn bản thường được thực hiện qua `similaritySearch(SearchRequest)` và trả về `List<Document>`.

Mỗi `Document` trong danh sách có thể mang:

| Thành phần | Ý nghĩa | Dùng trong query pipeline |
|---|---|---|
| `id` | Định danh của document/chunk trong vector store. | Deduplicate, mở đúng chunk hoặc quản lý index. |
| `text` | Nội dung chunk được lập chỉ mục. | Làm context cho ứng dụng hoặc LLM. |
| `metadata` | Thông tin nguồn và thuộc tính đi kèm chunk. | Lấy `sourceId`, trang, heading, tenant, revision và filter. |
| `score` | Điểm liên quan/tương đồng được adapter trả về nếu có. | Hiển thị mức liên quan hoặc phân tích chất lượng retrieval. |

Ví dụ gọi tìm kiếm:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;

public class SearchService {

    private final VectorStoreRetriever retriever;

    public SearchService(VectorStoreRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return retriever.similaritySearch(request);
    }
}
```

Danh sách trả về là các ứng viên phù hợp với truy vấn theo thuật toán và cấu hình của vector store. Không nên giả định mọi backend đều trả cùng số lượng kết quả, cùng score scale hoặc cùng cách xử lý tie.

## 2. Đọc score từ Document

`Document` của Spring AI có thể mang score do quá trình truy xuất cung cấp. Có thể đọc score bằng `getScore()`:

```java
List<Document> results = retriever.similaritySearch(request);

for (Document document : results) {
    System.out.println("Chunk ID: " + document.getId());
    System.out.println("Score: " + document.getScore());
    System.out.println("Text: " + document.getText());
}
```

Score có thể không có giá trị trong một số implementation hoặc đường truy xuất. Vì vậy, ứng dụng nên xử lý trường hợp `null` thay vì mặc định mọi kết quả đều có score:

```java
Double score = document.getScore();

if (score == null) {
    // Giữ thứ tự kết quả do retriever trả về; không tự gán score giả.
} else {
    // Có thể ghi nhận score để phân tích hoặc hiển thị theo chính sách UI.
}
```

Score là thông tin định lượng do retriever/backend cung cấp. Nó không chứng minh đoạn văn chứa câu trả lời, không phải xác suất đúng và không nên được diễn giải như confidence của LLM.

## 3. Phân biệt similarity score và distance

Vector database thường xếp hạng bằng một metric hoặc toán tử khoảng cách. Một số metric biểu diễn độ tương đồng, trong khi metric khác biểu diễn khoảng cách:

| Metric/đại lượng | Cách diễn giải thường gặp | Hướng tốt hơn |
|---|---|---|
| Cosine similarity | Độ tương đồng góc giữa hai vector. | Giá trị lớn hơn. |
| Cosine distance | Khoảng cách suy ra từ cosine similarity. | Giá trị nhỏ hơn. |
| Euclidean/L2 distance | Khoảng cách hình học giữa hai vector. | Giá trị nhỏ hơn. |
| Inner product/dot product | Tích vô hướng của hai vector. | Thường lớn hơn nếu backend dùng nó làm similarity; cách chuẩn hóa phụ thuộc hệ thống. |

Không nên nhìn một con số rồi tự kết luận rằng nó là cosine similarity hoặc cosine distance. Ví dụ, toán tử PGvector `<=>` trả cosine distance; `<->` trả L2 distance; `<#>` trả negative inner product. Adapter có thể chuyển kết quả native thành score của `Document`, nên cần kiểm tra implementation và metric đang cấu hình để hiểu ý nghĩa chính xác của con số ứng dụng nhận được.

Một score `0.82` ở backend này không nhất thiết có cùng ý nghĩa với `0.82` ở backend khác. Ngay cả cùng metric, việc chuẩn hóa vector, model embedding, dữ liệu và cấu hình index cũng ảnh hưởng đến phân bố score.

## 4. Score không phải xác suất câu trả lời đúng

Score thể hiện mức độ gần nhau giữa vector truy vấn và vector chunk theo metric đã chọn. Nó không trực tiếp cho biết:

- Chunk có chứa câu trả lời đầy đủ hay không.
- Nội dung trong nguồn còn mới hay đã bị thay thế.
- Người dùng có quyền xem tài liệu hay không.
- LLM sẽ sử dụng chunk chính xác hay suy luận sai từ chunk.
- Kết quả có đủ căn cứ để đưa ra một kết luận nghiệp vụ hay không.

Một đoạn có score cao có thể chứa từ khóa hoặc chủ đề gần câu hỏi nhưng không chứa điều kiện quan trọng. Một đoạn có score thấp hơn có thể chứa chính xác con số hoặc ngoại lệ mà người dùng cần. Vì vậy, cần kết hợp score với nội dung, nguồn, trạng thái và chính sách truy cập.

Nếu muốn hiển thị score cho người dùng cuối, hãy cân nhắc chuyển thành nhãn như “mức liên quan” sau khi đánh giá và hiệu chỉnh trên dữ liệu thật. Không nên hiển thị “82% chính xác” chỉ vì score bằng `0.82`.

## 5. Đọc thứ tự kết quả và thứ hạng

`similaritySearch` trả về danh sách theo thứ tự liên quan do vector store/retriever cung cấp. Phần tử đầu tiên thường là ứng viên được xếp hạng cao nhất trong kết quả đó. Ứng dụng có thể tạo `rank` dựa trên vị trí trong danh sách:

```java
List<Document> results = retriever.similaritySearch(request);

for (int index = 0; index < results.size(); index++) {
    Document document = results.get(index);
    int rank = index + 1;

    System.out.printf(
        "rank=%d, id=%s, score=%s%n",
        rank,
        document.getId(),
        document.getScore()
    );
}
```

`rank` là thứ tự trong lần truy vấn cụ thể, không phải thuộc tính cố định của chunk. Nó có thể thay đổi khi query, model, dữ liệu, filter, index hoặc tham số tìm kiếm thay đổi.

Không nên sắp xếp lại danh sách theo score một cách mù quáng nếu chưa xác nhận semantics của score. Nếu backend đã trả về thứ tự đúng nhưng score là distance (thấp hơn tốt hơn), sort giảm dần sẽ đảo ngược kết quả. Nếu score không được trả về, giữ thứ tự retriever là lựa chọn an toàn hơn.

Khi có bước reranking sau vector search, cần phân biệt thứ hạng ban đầu (`retrievalRank`) với thứ hạng sau reranker (`rerankRank`). Không ghi đè một giá trị bằng giá trị kia nếu cần phân tích chất lượng từng giai đoạn.

## 6. topK và similarityThreshold ảnh hưởng thế nào?

`SearchRequest` cho phép điều chỉnh số kết quả tối đa và ngưỡng tương đồng:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .build();
```

- `topK` đặt số lượng ứng viên tối đa muốn lấy. Nó không bảo đảm luôn có đủ số lượng đó; nếu không có đủ bản ghi phù hợp hoặc filter loại bỏ kết quả, danh sách có thể ngắn hơn.
- `similarityThreshold` đặt ngưỡng để loại kết quả có mức liên quan thấp theo semantics của adapter. Giá trị và cách áp dụng phải được hiểu theo score mà backend sử dụng.
- `filterExpression` giới hạn phạm vi metadata trước hoặc trong truy vấn tùy backend.

Ví dụ, `topK(8)` cùng threshold có thể trả về 3 kết quả nếu chỉ có 3 chunk vượt ngưỡng. Nếu đặt threshold quá cao, query có thể không trả kết quả dù trong kho vẫn có nội dung liên quan. Nếu quá thấp, danh sách có thể chứa nhiều chunk nhiễu.

Hãy chọn top K và threshold bằng bộ truy vấn đánh giá có nhãn. Đo recall, precision và latency theo từng nhóm truy vấn thay vì chọn ngưỡng dựa trên một ví dụ đơn lẻ.

## 7. Metadata nguồn: nối chunk với tài liệu gốc

Khi ingestion tạo chunk, nên lưu metadata đủ để truy ngược nội dung về tài liệu nguồn. Một schema tham khảo:

| Metadata | Ví dụ | Vai trò |
|---|---|---|
| `sourceId` | `security-guide-42` | ID tài liệu nghiệp vụ hoặc nguồn chuẩn. |
| `sourceName` | `Hướng dẫn bảo mật` | Tên hiển thị của nguồn. |
| `sourceUri` | `/documents/security-guide-42` | Định danh/đường dẫn mở nguồn qua ứng dụng. |
| `sourceRevision` | `7` | Phiên bản tài liệu tại lúc indexing. |
| `page` | `12` | Trang trong PDF hoặc tài liệu phân trang. |
| `headingPath` | `Bảo mật > Mã hóa > Quản lý khóa` | Vị trí logic trong tài liệu. |
| `chunkIndex` | `3` | Thứ tự chunk trong tài liệu/revision. |
| `startOffset`, `endOffset` | `1200`, `1850` | Vị trí trong văn bản chuẩn hóa nếu pipeline quản lý offset. |
| `tenantId` | `tenant-a` | Phạm vi tenant để lọc và kiểm tra quyền. |
| `chunkerVersion` | `semantic-v2` | Phiên bản chiến lược chunking. |
| `embeddingModelVersion` | `model-revision-1` | Model dùng để tạo vector. |

Metadata không phải nơi lưu mọi thông tin nghiệp vụ. Chỉ đưa vào những field cần cho truy xuất, filter, truy vết hoặc hiển thị. Với dữ liệu nhạy cảm, tránh lưu đường dẫn nội bộ, token, secret hoặc thông tin cá nhân không cần thiết. `sourceUri` nên là định danh hoặc route do ứng dụng kiểm soát, không nhất thiết là đường dẫn file vật lý.

## 8. Phân biệt Document ID, sourceId và chunkIndex

Một tài liệu nguồn thường được chia thành nhiều chunk. Vì vậy, cần phân biệt:

- **`Document.id`:** ID của một document/chunk được lưu trong vector store.
- **`sourceId`:** ID của tài liệu hoặc entity nguồn mà chunk thuộc về.
- **`chunkIndex`:** vị trí của chunk trong phiên bản nguồn.

Ví dụ:

```text
sourceId = handbook-08
sourceRevision = 4

Document 1:
  id = handbook-08:v4:chunk-001
  chunkIndex = 1

Document 2:
  id = handbook-08:v4:chunk-002
  chunkIndex = 2

Document 3:
  id = handbook-08:v4:chunk-003
  chunkIndex = 3
```

Khi search trả về `Document 2`, ứng dụng biết đoạn đó thuộc `handbook-08`, revision 4, vị trí thứ hai. Nếu chỉ lưu `Document.id` mà không có `sourceId` và vị trí, giao diện khó tạo citation hữu ích và hệ thống khó mở lại đúng nguồn.

ID chunk nên ổn định theo nguồn, revision và chiến lược chunking. Khi nội dung hoặc chunker thay đổi, ID mới hoặc revision mới giúp tránh nhầm một chunk cũ với chunk mới có cùng vị trí.

## 9. Tạo DTO kết quả có score, rank và citation

Không nên trả trực tiếp `Document` nội bộ ra API nếu giao diện chỉ cần một tập field cụ thể. Có thể ánh xạ sang DTO:

```java
public record SearchHit(
    String chunkId,
    String sourceId,
    String sourceName,
    String sourceUri,
    String text,
    Double score,
    int rank,
    Integer page,
    String headingPath,
    String sourceRevision
) {}
```

Hàm ánh xạ nên đọc metadata theo kiểu an toàn:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

import org.springframework.ai.document.Document;

public List<SearchHit> toSearchHits(List<Document> documents) {
    return IntStream.range(0, documents.size())
        .mapToObj(index -> {
            Document document = documents.get(index);
            Map<String, Object> metadata = document.getMetadata();

            return new SearchHit(
                document.getId(),
                stringValue(metadata, "sourceId"),
                stringValue(metadata, "sourceName"),
                stringValue(metadata, "sourceUri"),
                document.getText(),
                document.getScore(),
                index + 1,
                integerValue(metadata, "page"),
                stringValue(metadata, "headingPath"),
                stringValue(metadata, "sourceRevision")
            );
        })
        .toList();
}

private String stringValue(Map<String, Object> metadata, String key) {
    Object value = metadata.get(key);
    return value == null ? null : value.toString();
}

private Integer integerValue(Map<String, Object> metadata, String key) {
    Object value = metadata.get(key);
    if (value instanceof Number number) {
        return number.intValue();
    }
    return null;
}
```

Đây là DTO minh họa. Trong ứng dụng thực tế, hãy xác định rõ kiểu dữ liệu metadata ngay từ ingestion để tránh phải chuyển đổi tùy tiện. Ví dụ, `sourceRevision` có thể là số nguyên; nếu DTO cần số, hãy dùng `Long` thay vì chuyển mọi giá trị thành chuỗi.

## 10. Lọc theo tenant và quyền truy cập

Metadata thường được dùng để giới hạn kết quả theo tenant, trạng thái hoặc phạm vi chia sẻ. Ví dụ:

```java
FilterExpressionBuilder filters = new FilterExpressionBuilder();
var accessFilter = filters.and(
    filters.eq("tenantId", authenticatedUser.tenantId()),
    filters.eq("visibility", "INTERNAL")
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(accessFilter)
    .build();
```

`authenticatedUser` phải được xây dựng từ principal/session đã xác thực ở server. Không nhận `tenantId`, role hoặc filter expression tùy ý từ client. Cú pháp và khả năng filter phụ thuộc backend.

Filter metadata chỉ giúp thu hẹp tập ứng viên. Sau retrieval, ứng dụng vẫn cần đọc lại nguồn chuẩn hoặc gọi authorization policy để xác nhận người dùng còn quyền đọc tài liệu. Điều này đặc biệt quan trọng khi quyền vừa bị thu hồi nhưng vector store chưa được đồng bộ xong.

Nếu một kết quả bị loại vì quyền, không đưa nội dung của nó vào prompt LLM trước khi kiểm tra. Việc ẩn citation trên UI sau khi đã gửi nội dung cho model là quá muộn.

## 11. Xử lý nhiều chunk cùng một nguồn

Một truy vấn có thể trả về nhiều chunk từ cùng `sourceId`. Điều này thường xảy ra khi một tài liệu có nhiều mục liên quan đến câu hỏi.

Ví dụ:

| Rank | Chunk ID | Source ID | Score minh họa |
|---:|---|---|---:|
| 1 | `guide-42:v7:chunk-008` | `guide-42` | 0.89 |
| 2 | `guide-42:v7:chunk-009` | `guide-42` | 0.86 |
| 3 | `faq-11:v2:chunk-002` | `faq-11` | 0.82 |
| 4 | `guide-42:v7:chunk-003` | `guide-42` | 0.79 |

Không nên tự động loại hết các chunk trùng nguồn trước khi xem mục tiêu truy vấn:

- Nếu RAG cần nhiều đoạn làm context, các chunk cùng nguồn có thể bổ sung các ý khác nhau.
- Nếu UI cần danh sách tài liệu, có thể nhóm theo `sourceId` và chọn chunk đại diện có rank cao nhất.
- Nếu cần tránh một tài liệu chiếm toàn bộ Top K, có thể áp dụng giới hạn số chunk trên mỗi nguồn hoặc reranking/diversification sau bước candidate retrieval.

Khi nhóm theo nguồn, hãy giữ danh sách chunk và citation bên trong nhóm. Đừng gộp nội dung thành một đoạn mới rồi bỏ mất ID và vị trí nguồn của từng chunk.

## 12. Khi có reranking, giữ riêng điểm và thứ hạng từng giai đoạn

Một hệ thống retrieval có thể thực hiện hai giai đoạn:

1. Vector search lấy một tập candidate tương đối rộng.
2. Reranker đánh giá lại cặp query và nội dung candidate, rồi sắp xếp lại.

Điểm từ vector search và điểm từ reranker được tạo bởi hai mô hình/cách tính khác nhau. Không so sánh trực tiếp hoặc gộp chúng thành một score nếu chưa có phương pháp hiệu chỉnh.

Nên lưu riêng:

| Field | Ý nghĩa |
|---|---|
| `retrievalRank` | Thứ tự từ vector store trước reranking. |
| `retrievalScore` | Score từ vector search nếu backend cung cấp. |
| `rerankRank` | Thứ tự sau reranking. |
| `rerankScore` | Score do reranker trả về. |
| `sourceId` / `chunkId` | Khóa truy ngược về nội dung gốc. |

Ví dụ, một chunk có retrieval rank 4 nhưng rerank rank 1. Điều đó có nghĩa reranker ưu tiên chunk này sau khi đọc nội dung sâu hơn; không có nghĩa vector score ban đầu đã thay đổi.

## 13. Thiết kế citation cho kết quả tìm kiếm

Citation cần cho người dùng biết nội dung đến từ đâu và giúp ứng dụng mở lại nguồn. Một citation hữu ích thường có:

- Tên tài liệu hoặc tên nguồn.
- Trang, heading hoặc vị trí đoạn.
- Định danh nguồn ổn định.
- Phiên bản nguồn nếu nội dung có thể thay đổi.
- Liên kết do ứng dụng tạo và kiểm tra quyền trước khi mở.

Ví dụ hiển thị:

```text
Hướng dẫn PostgreSQL
  Mục: PGvector > Truy vấn tương đồng
  Trang: 12
  Đoạn: 3
  Liên kết: /documents/database-guide#page=12
```

Không nên hiển thị đường dẫn vật lý như `C:\data\private\...` hoặc URL nội bộ chứa token. Dùng `sourceId` để gọi document service tạo URL hợp lệ theo người dùng hiện tại. Khi nguồn đã bị xóa hoặc không còn quyền truy cập, citation phải được xử lý như một liên kết không còn khả dụng.

Nếu chunk được tạo từ PDF, giữ page number và nếu có thể là bounding box/offset do parser cung cấp. Nếu từ HTML/Markdown, giữ heading path và anchor ổn định. Nếu từ code, giữ file path tương đối, symbol/class/method và line range khi parser hỗ trợ.

## 14. Đánh giá score, ranking và source attribution

Không nên chỉ xem vài score rồi quyết định threshold. Hãy tạo tập truy vấn đánh giá với các chunk liên quan đã được gán nhãn và đo:

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@K | Trong Top K, tỷ lệ chunk được đánh giá là liên quan. |
| Recall@K | Trong các chunk liên quan đã biết, hệ thống tìm được bao nhiêu trong Top K. |
| MRR | Thứ hạng của kết quả liên quan đầu tiên qua nhiều truy vấn. |
| nDCG@K | Chất lượng xếp hạng khi relevance có nhiều mức. |
| Empty-result rate | Tỷ lệ truy vấn không có kết quả sau threshold/filter. |
| Source attribution completeness | Tỷ lệ kết quả có đủ metadata để mở lại nguồn. |
| Stale-source rate | Tỷ lệ chunk trỏ đến revision đã cũ hoặc nguồn không còn hiệu lực. |

Score distribution có thể giúp chọn threshold, nhưng phải phân tích theo loại truy vấn, tenant, ngôn ngữ và model. Nếu score chỉ có ở một số backend, dùng rank-based metrics để so sánh chất lượng retrieval giữa các hệ thống.

Kiểm tra thủ công các kết quả ở rank 1, giữa danh sách và cuối Top K. Xác nhận chunk thực sự hỗ trợ câu hỏi, citation mở đúng nguồn và quyền truy cập được áp dụng.

## 15. Các lỗi thường gặp

- **Coi score là xác suất đúng:** score chỉ phản ánh mức liên quan theo metric/adapter. Không hiển thị thành phần trăm chính xác.
- **Giả định score có cùng thang đo giữa backend:** metric và cách adapter chuyển distance thành score có thể khác. Đánh giá riêng từng cấu hình.
- **Sort score theo chiều tăng/giảm mà không kiểm tra semantics:** có thể đảo ngược ranking nếu score là distance. Ưu tiên thứ tự retriever trả về.
- **Giả định mọi Document đều có score:** một số implementation có thể không cung cấp. Xử lý `null`.
- **Dùng Document ID làm source ID:** một tài liệu có nhiều chunk. Lưu riêng `sourceId` và `chunkIndex`.
- **Không lưu metadata nguồn khi indexing:** không thể tạo citation hoặc đọc lại tài liệu. Thiết kế metadata từ đầu.
- **Tin citation cũ vẫn hợp lệ:** nguồn có thể đã thay đổi hoặc bị xóa. Đọc lại revision và kiểm tra quyền trước khi mở.
- **Gộp chunk cùng nguồn quá sớm:** có thể làm mất các đoạn bổ sung và vị trí citation. Giữ mapping từng chunk.
- **Trộn retrieval score với rerank score:** hai thang đo khác nhau. Lưu riêng score và rank theo giai đoạn.
- **Đưa nội dung vào LLM trước khi kiểm tra quyền:** có thể làm lộ dữ liệu dù UI không hiển thị citation. Kiểm tra authorization trước khi dùng context.

## 16. Checklist triển khai

- [ ] Đọc `Document.getScore()` và xử lý trường hợp score không có giá trị.
- [ ] Hiểu metric đang dùng là similarity hay distance và hướng tốt hơn.
- [ ] Giữ nguyên thứ tự retriever trả về nếu chưa xác minh cách score được diễn giải.
- [ ] Đặt `topK` và `similarityThreshold` dựa trên tập truy vấn đánh giá.
- [ ] Phân biệt `Document.id`, `sourceId`, `sourceRevision` và `chunkIndex`.
- [ ] Lưu metadata đủ để truy ngược tài liệu, trang, heading hoặc vị trí nguồn.
- [ ] Tạo filter từ tenant/ACL server-side và kiểm tra quyền sau retrieval.
- [ ] Giữ retrieval rank/score riêng với rerank rank/score.
- [ ] Nhóm chunk cùng nguồn mà vẫn giữ citation của từng chunk.
- [ ] Tạo citation bằng document service và URL được kiểm soát.
- [ ] Đo Precision@K, Recall@K, MRR/nDCG, empty-result và stale-source rate.
- [ ] Kiểm thử score/ranking/source mapping trên backend thực tế.

Khi giữ được score, thứ hạng và metadata nguồn như ba phần thông tin riêng biệt, ứng dụng có thể giải thích vì sao một chunk được chọn, truy ngược đúng tài liệu và kiểm tra tính hợp lệ trước khi dùng kết quả cho RAG hoặc hiển thị cho người dùng.
