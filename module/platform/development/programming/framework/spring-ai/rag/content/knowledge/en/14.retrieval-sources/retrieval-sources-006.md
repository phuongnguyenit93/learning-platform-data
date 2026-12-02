# Kết hợp nhiều kho hoặc nhiều tập tài liệu độc lập

Một ứng dụng Retrieval-Augmented Generation (RAG) thường bắt đầu với một kho tri thức duy nhất. Khi phạm vi nghiệp vụ mở rộng, thông tin có thể nằm ở nhiều nơi: chính sách nội bộ, hướng dẫn kỹ thuật, tài liệu sản phẩm, kho tri thức của từng đơn vị, hoặc dữ liệu được quản lý bởi các nhóm khác nhau. Khi đó, một câu hỏi có thể cần bằng chứng từ nhiều tập tài liệu độc lập. Ví dụ, câu hỏi “Khách hàng có thể đổi thiết bị đã kích hoạt và quy trình xử lý tại chi nhánh là gì?” có thể cần chính sách đổi trả từ một kho, hướng dẫn vận hành từ kho khác và thông tin trạng thái đơn hàng từ dịch vụ nghiệp vụ.

Kết hợp nhiều nguồn giúp mở rộng độ bao phủ, nhưng cũng làm tăng độ phức tạp: mỗi nguồn có thể dùng embedding model, vector dimension, metric, metadata schema, quyền truy cập và chu kỳ cập nhật khác nhau. Nếu truy vấn tất cả nguồn mà không có chiến lược, hệ thống dễ trả kết quả trùng lặp, trộn tài liệu ngoài phạm vi hoặc xếp hạng sai khi score giữa các backend không cùng thang đo.

Trong **SPRING_AI_RAG**, Spring AI cung cấp abstraction `VectorStore` để ứng dụng làm việc với các kho vector, còn `Document` mang nội dung và metadata của tài liệu. Có thể kết hợp nhiều instance `VectorStore`, nhiều tập tài liệu trong một store hoặc nhiều loại nguồn truy xuất thông qua một tầng điều phối do ứng dụng xây dựng. Bài này trình bày cách chọn kiến trúc, định tuyến truy vấn, tìm kiếm song song, hợp nhất kết quả, giữ provenance, bảo vệ quyền truy cập và vận hành nhiều nguồn một cách có thể quan sát.

## 1. Vì sao cần nhiều kho hoặc nhiều tập tài liệu?

Nhiều nguồn xuất hiện khi tri thức có ranh giới quản trị, bảo mật hoặc kỹ thuật khác nhau.

| Lý do | Ví dụ | Điều cần cân nhắc |
|---|---|---|
| Chủ sở hữu khác nhau | Tài liệu HR, pháp chế và kỹ thuật do các nhóm riêng quản lý | Quyền cập nhật và quyền truy cập khác nhau |
| Phân loại dữ liệu | Tài liệu công khai, nội bộ và hạn chế | Không để truy vấn vượt cấp phân loại |
| Tenant hoặc khách hàng | Mỗi tổ chức có kho tri thức riêng | Cách ly dữ liệu và định tuyến theo tenant |
| Ngôn ngữ hoặc embedding model | Tài liệu tiếng Anh và tiếng Việt được index bằng model khác nhau | Query cần được biến đổi hoặc gửi tới nhiều model |
| Vòng đời và độ mới | Tài liệu chính sách cập nhật thường xuyên, tài liệu lưu trữ ít thay đổi | Lập chỉ mục và xóa dữ liệu theo lịch khác nhau |
| Công nghệ lưu trữ | Một nguồn ở vector database, nguồn khác ở PostgreSQL hoặc dịch vụ tìm kiếm | Adapter, filter và score semantics khác nhau |
| Ranh giới miền nghiệp vụ | Hướng dẫn sản phẩm, runbook vận hành và hợp đồng | Có thể cần định tuyến theo ý định hoặc tìm đồng thời |

Không phải cứ có nhiều thư mục hoặc nhiều nhóm tài liệu là phải tạo nhiều vector database. Nếu dữ liệu có cùng mô hình embedding, cùng quyền và cùng vòng đời, một vector store với metadata filter có thể đơn giản hơn. Tách thành nhiều store phù hợp khi có ranh giới quản trị, bảo mật, cấu hình vector hoặc yêu cầu vận hành thực sự khác nhau.

## 2. Phân biệt nhiều corpus trong một store và nhiều VectorStore

Có hai mô hình chính.

### Một VectorStore, nhiều tập tài liệu logic

Các tài liệu được lưu chung trong một backend, nhưng có metadata để phân biệt nguồn, miền nghiệp vụ, tenant, ngôn ngữ hoặc phiên bản. Ví dụ:

```text
VectorStore chung
  ├── source_id = product-guides
  ├── source_id = support-runbooks
  ├── source_id = security-policies
  └── source_id = release-notes
```

Ưu điểm là quản lý kết nối và tìm kiếm đơn giản, dễ truy vấn nhiều corpus cùng lúc. Tuy nhiên, cần bảo đảm metadata filter được áp dụng đúng và backend đủ khả năng quản lý khối lượng dữ liệu, index cùng chính sách phân quyền.

### Nhiều VectorStore độc lập

Mỗi corpus hoặc nhóm corpus có một `VectorStore` riêng. Các store có thể dùng backend, collection, embedding model hoặc schema khác nhau. Ứng dụng điều phối truy vấn đến một hoặc nhiều store rồi hợp nhất kết quả.

Ưu điểm là cách ly dữ liệu, quyền quản trị và vòng đời rõ ràng; mỗi nguồn có thể tối ưu độc lập. Đổi lại, ứng dụng phải quản lý nhiều kết nối, cấu hình, timeout, retry, filter, chuẩn hóa kết quả và hợp nhất thứ hạng.

| Tiêu chí | Một store, nhiều corpus | Nhiều VectorStore |
|---|---|---|
| Vận hành | Ít thành phần hơn | Nhiều kết nối và backend hơn |
| Cách ly | Chủ yếu dựa trên metadata và quyền ở tầng ứng dụng | Có thể cách ly ở collection, database hoặc dịch vụ |
| Embedding | Thường thuận tiện khi dùng chung model và dimension | Có thể dùng model hoặc dimension riêng cho từng nguồn |
| Truy vấn | Một request có thể lọc nhiều corpus | Cần định tuyến hoặc fan-out tới nhiều store |
| Hợp nhất kết quả | Một thứ hạng trong cùng backend | Cần chuẩn hóa và hợp nhất kết quả giữa các nguồn |
| Vòng đời | Thường dùng chung lịch vận hành | Có thể cập nhật, backup và xóa riêng từng nguồn |

Lựa chọn nên dựa trên ranh giới quyền, cấu hình embedding, nhu cầu vận hành và cách dữ liệu được sở hữu. Tránh tách store chỉ vì muốn tổ chức code theo package; metadata và adapter rõ ràng có thể đủ.

## 3. Chọn chiến lược truy vấn: định tuyến hay tìm nhiều nguồn?

Khi có nhiều nguồn, ứng dụng cần quyết định truy vấn nào sẽ được gửi đến đâu.

### Định tuyến theo ý định (routing)

Hệ thống phân tích câu hỏi rồi chọn một hoặc một số nguồn phù hợp. Ví dụ, câu hỏi về quy trình triển khai được chuyển đến kho runbook; câu hỏi về chính sách bảo hành được chuyển đến kho chính sách sản phẩm.

Routing giảm số lần gọi và tránh đưa kết quả từ nguồn không liên quan. Tuy nhiên, bộ định tuyến có thể phân loại sai, đặc biệt với câu hỏi cần thông tin giao thoa giữa nhiều miền.

### Fan-out: truy vấn nhiều nguồn

Ứng dụng gửi cùng câu hỏi hoặc các biến thể phù hợp tới nhiều nguồn, sau đó hợp nhất kết quả. Fan-out hữu ích khi câu hỏi cần đối chiếu hoặc khi chưa thể xác định trước nguồn nào chứa bằng chứng.

Đổi lại, fan-out tăng độ trễ, chi phí embedding/search và số kết quả cần xử lý. Nếu truy vấn mọi nguồn cho mọi câu hỏi, các nguồn ít liên quan có thể làm tăng nhiễu.

### Chiến lược lai

Có thể phân loại ý định để chọn một nhóm nguồn, rồi fan-out trong nhóm đó. Ví dụ, câu hỏi về một yêu cầu hỗ trợ có thể truy vấn đồng thời tài liệu sản phẩm và runbook hỗ trợ; chỉ gọi kho chính sách pháp lý khi câu hỏi đề cập điều khoản hoặc quyền lợi.

```mermaid
flowchart TD
    Q[Câu hỏi] --> I[Phân tích ý định và phạm vi]
    I --> R{Chọn chiến lược}
    R -->|Một miền rõ ràng| A[Router chọn nguồn]
    R -->|Cần đối chiếu| B[Fan-out tới nhiều nguồn]
    R -->|Câu hỏi hỗn hợp| C[Chọn nhóm nguồn rồi fan-out]
    A --> S1[VectorStore / corpus phù hợp]
    B --> S2[Store A, B, C]
    C --> S3[Nhóm store đã chọn]
    S1 --> M[Chuẩn hóa và hợp nhất]
    S2 --> M
    S3 --> M
    M --> V[Kiểm tra quyền, nguồn và độ liên quan]
    V --> L[LLM tạo câu trả lời có dẫn nguồn]
```

Router nên trả về quyết định có cấu trúc như danh sách source ID được phép, lý do định tuyến và độ tin cậy. Dù router dùng LLM hay rule, quyền truy cập vẫn do server xác định; model không được tự thêm nguồn ngoài danh sách được phép.

## 4. Chuẩn hóa hợp đồng của mỗi nguồn

Mỗi nguồn cần có một mô tả thống nhất để tầng điều phối biết cách truy vấn và diễn giải kết quả. Có thể định nghĩa các thuộc tính:

| Thuộc tính | Mục đích |
|---|---|
| `sourceId` | Định danh ổn định, duy nhất trong ứng dụng |
| `displayName` | Tên nguồn có thể hiển thị cho người dùng hoặc log |
| `sourceType` | Vector store, keyword search, SQL/API hoặc loại nguồn khác |
| `language` | Ngôn ngữ tài liệu chính hoặc tập ngôn ngữ hỗ trợ |
| `embeddingModel` | Model dùng khi index và khi tạo embedding query |
| `metric` | Cosine, dot product, L2 hoặc cách đo của backend |
| `filterCapabilities` | Các metadata key và toán tử được hỗ trợ |
| `accessPolicy` | Quyền hoặc phạm vi người dùng được phép truy cập |
| `freshnessPolicy` | Chu kỳ cập nhật và trạng thái hiệu lực |
| `timeout` | Thời gian tối đa cho một lần truy vấn nguồn |
| `required` | Nguồn bắt buộc hay có thể bỏ qua khi lỗi |

Hợp đồng này giúp ứng dụng không phải giả định mọi nguồn đều có cùng filter grammar, cùng score hoặc cùng khả năng truy vấn. Ví dụ, một nguồn có thể hỗ trợ filter theo số nguyên và boolean; nguồn khác chỉ hỗ trợ so khớp chuỗi. Tầng điều phối cần ánh xạ điều kiện chung sang khả năng thực tế của từng adapter.

## 5. Mô hình kết quả chung và provenance

Kết quả từ các nguồn nên được chuyển về một cấu trúc chung trước khi hợp nhất. Cần giữ nguồn gốc của mỗi đoạn để dẫn chứng và xử lý xung đột.

Ví dụ một kết quả chuẩn hóa ở tầng ứng dụng:

```java
import java.util.Map;

record RetrievalHit(
    String sourceId,
    String documentId,
    String chunkId,
    String text,
    Map<String, Object> metadata,
    Integer rank,
    Double rawScore,
    String scoreType
) {}
```

`rawScore` phải đi kèm `scoreType` vì một backend có thể trả similarity, backend khác trả distance. Không được coi các giá trị này có cùng chiều hoặc cùng thang đo. `rank` thể hiện vị trí trong kết quả của chính nguồn đó và thường hữu ích khi hợp nhất theo thứ hạng.

Metadata tối thiểu nên giữ:

- `source_id`: nguồn truy xuất.
- `document_id` hoặc ID tài liệu nguồn.
- `chunk_id`: định danh chunk trong nguồn.
- `title`, `version`, `language` và `effective_at` nếu có.
- `page_number`, `section` hoặc vị trí để mở lại đoạn gốc.
- `retrieved_at` và thông tin phiên bản index nếu cần kiểm toán.

Định danh tài liệu có thể trùng giữa hai store. Vì vậy, khóa dùng trong hệ thống hợp nhất nên có namespace, ví dụ `sourceId + ":" + documentId + ":" + chunkId`. Không loại trùng hai chunk chỉ vì chúng có cùng ID cục bộ.

## 6. Truy vấn nhiều VectorStore trong Spring AI

Spring AI cung cấp interface `VectorStore` để thao tác với các backend vector. Interface này không tự động tạo một truy vấn liên kết (federated query) qua tất cả instance. Nếu ứng dụng có nhiều store, tầng service cần gọi từng store hoặc một nhóm store theo chiến lược routing.

Ví dụ adapter cho một nguồn:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorStoreSource {

    private final String sourceId;
    private final VectorStore vectorStore;
    private final int candidateK;

    VectorStoreSource(
            String sourceId,
            VectorStore vectorStore,
            int candidateK) {
        this.sourceId = sourceId;
        this.vectorStore = vectorStore;
        this.candidateK = candidateK;
    }

    List<RetrievalHit> search(String query, String trustedFilter) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(candidateK)
            .filterExpression(trustedFilter)
            .build();

        List<Document> documents = vectorStore.similaritySearch(request);
        // Chuyển Document thành RetrievalHit và gắn sourceId.
        return mapResults(sourceId, documents);
    }
}
```

`mapResults(...)` trong ví dụ là hàm chuyển đổi do ứng dụng định nghĩa. Cấu hình `trustedFilter` phải được tạo theo filter grammar của backend và từ quyền đã xác thực. Không truyền một chuỗi filter tùy ý từ người dùng vào adapter.

Ứng dụng có thể đăng ký nhiều adapter dưới dạng Spring beans với tên hoặc qualifier riêng, rồi đưa chúng vào `RetrievalCoordinator`. Ví dụ:

```java
@Service
class RetrievalCoordinator {

    private final List<VectorStoreSource> sources;

    RetrievalCoordinator(List<VectorStoreSource> sources) {
        this.sources = List.copyOf(sources);
    }

    List<RetrievalHit> searchSelected(
            String query,
            List<String> allowedSourceIds,
            Map<String, String> filtersBySource) {

        return sources.stream()
            .filter(source -> allowedSourceIds.contains(source.sourceId()))
            .flatMap(source -> source.search(
                query,
                filtersBySource.get(source.sourceId())
            ).stream())
            .toList();
    }
}
```

Đây là kiến trúc minh họa. Trong mã thật, nên định nghĩa interface chung cho mọi nguồn thay vì phụ thuộc trực tiếp vào một class cụ thể; kiểm tra filter có tồn tại trước khi gọi; xử lý timeout và lỗi riêng cho từng nguồn; đồng thời tránh tạo bean với trạng thái mutable dùng chung cho các request đồng thời.

## 7. Tìm kiếm song song và cô lập lỗi nguồn

Khi nhiều nguồn độc lập, gọi tuần tự có thể khiến tổng độ trễ gần bằng tổng thời gian từng nguồn. Nếu nguồn A mất 300 ms, B mất 500 ms và C mất 700 ms, gọi tuần tự có thể cần khoảng 1.500 ms trước khi hợp nhất. Tìm kiếm song song có thể đưa thời gian gần với nguồn chậm nhất, cộng overhead điều phối, nếu hạ tầng và quota cho phép.

Tuy nhiên, không nên tạo số lượng task không giới hạn. Mỗi nguồn cần timeout, concurrency limit và chính sách retry riêng. Có thể dùng bounded executor hoặc cơ chế async phù hợp với nền tảng ứng dụng.

Ví dụ minh họa với `CompletableFuture`:

```java
List<CompletableFuture<SourceSearchOutcome>> futures = selectedSources.stream()
    .map(source -> CompletableFuture.supplyAsync(
        () -> source.search(query, trustedFilterFor(source)),
        retrievalExecutor
    ).completeOnTimeout(
        SourceSearchOutcome.timeout(source.sourceId()),
        source.timeout().toMillis(),
        TimeUnit.MILLISECONDS
    ).exceptionally(error ->
        SourceSearchOutcome.failed(source.sourceId(), error)
    ))
    .toList();

List<SourceSearchOutcome> outcomes = futures.stream()
    .map(CompletableFuture::join)
    .toList();
```

`SourceSearchOutcome`, `retrievalExecutor`, `trustedFilterFor` và `source.timeout()` là các thành phần ứng dụng minh họa, không phải API Spring AI có sẵn. Cần chọn executor có giới hạn, cấu hình timeout thực tế và bảo đảm việc hủy hoặc bỏ qua task chậm không làm rò rỉ tài nguyên.

### Nguồn bắt buộc và nguồn tùy chọn

Không phải mọi nguồn đều có cùng mức độ quan trọng. Có thể phân loại:

- **Required source:** nếu nguồn này không truy cập được, hệ thống không đủ cơ sở để trả lời một nhóm câu hỏi nhất định.
- **Optional source:** có thể bỏ qua khi lỗi, miễn là câu trả lời nêu rõ phạm vi bằng chứng còn thiếu nếu điều đó ảnh hưởng kết luận.

Nếu một nguồn bắt buộc bị timeout, không được diễn giải kết quả từ các nguồn còn lại như thể đã tìm kiếm đầy đủ. Cần trả trạng thái một phần, yêu cầu thử lại hoặc nói rõ nguồn chưa truy cập được. Không báo “không có tài liệu” khi thực tế nguồn chưa phản hồi.

## 8. Hợp nhất kết quả từ nhiều nguồn

Sau khi truy vấn nhiều nguồn, hệ thống cần khử trùng lặp và xếp hạng lại kết quả. Đây là bước quan trọng vì score thô giữa các backend có thể không so sánh trực tiếp được.

### Không cộng trực tiếp raw score nếu khác semantics

Ví dụ:

| Nguồn | Metric | Raw score | Diễn giải |
|---|---|---:|---|
| Store A | Cosine similarity | 0.82 | Cao hơn thường liên quan hơn |
| Store B | Cosine distance | 0.18 | Thấp hơn thường gần hơn |
| Store C | Dot product | 14.2 | Phụ thuộc độ lớn vector và cấu hình |

Không thể kết luận Store C liên quan hơn chỉ vì `14.2` lớn hơn `0.82`. Ngay cả hai nguồn cùng dùng cosine similarity, score distribution vẫn có thể khác do model, dữ liệu, chunking và cấu hình index.

### Hợp nhất theo thứ hạng bằng Reciprocal Rank Fusion

Reciprocal Rank Fusion (RRF) kết hợp các danh sách kết quả dựa trên thứ hạng, thay vì cộng raw score. Công thức phổ biến:

\[
RRF(d) = \sum_{s \in S} \frac{1}{k_0 + rank_s(d)}
\]

Trong đó:

- (d) là một tài liệu hoặc chunk.
- (S) là tập nguồn hoặc danh sách kết quả.
- (rank_s(d)) là thứ hạng của (d) trong kết quả từ nguồn (s).
- (k_0) là hằng số làm giảm chênh lệch giữa các vị trí đầu.

Ví dụ Java đơn giản:

```java
Map<String, Double> rrfScores = new HashMap<>();
int rankConstant = 60;

for (List<RetrievalHit> sourceResults : resultsBySource) {
    for (int index = 0; index < sourceResults.size(); index++) {
        RetrievalHit hit = sourceResults.get(index);
        String key = hit.sourceId() + ":" + hit.documentId() + ":" + hit.chunkId();
        int rank = index + 1;
        rrfScores.merge(
            key,
            1.0 / (rankConstant + rank),
            Double::sum
        );
    }
}
```

Ví dụ chỉ minh họa tính điểm. Ứng dụng cần giữ quan hệ giữa key và `RetrievalHit`, xử lý một chunk xuất hiện nhiều lần trong cùng danh sách, và quyết định có chuẩn hóa trọng số giữa các nguồn hay không. Nếu một nguồn trả nhiều ứng viên hơn hoặc được truy vấn nhiều biến thể hơn, nó có thể có ảnh hưởng lớn hơn; hãy kiểm tra điều này trong đánh giá.

### Khử trùng lặp và hợp nhất chunk

Có thể gặp hai loại trùng:

- Cùng một chunk được trả về bởi nhiều query hoặc nhiều nhánh tìm kiếm.
- Hai chunk khác ID nhưng chứa nội dung giống hoặc gần giống do cùng tài liệu được nạp vào hai nguồn.

Với cùng một chunk chuẩn, dùng namespace ID để loại bản sao. Với nội dung trùng giữa hai nguồn, cần xem nguồn nào là bản chính, phiên bản nào còn hiệu lực và metadata nào đáng tin cậy. Không xóa một bản chỉ vì nội dung giống nhau nếu hai nguồn có quyền sở hữu hoặc ngày hiệu lực khác nhau.

Sau khi hợp nhất, có thể rerank tập ứng viên bằng một model reranker dùng chung, hoặc dùng chính query gốc để xếp hạng lại. Reranker có thể cải thiện thứ tự nhưng cũng tăng latency và chi phí; cần đo trước khi bật cho mọi request.

## 9. Giữ provenance và dẫn nguồn giữa nhiều kho

Khi câu trả lời tổng hợp từ nhiều nguồn, người dùng cần biết mỗi nhận định đến từ đâu. Mỗi `RetrievalHit` phải giữ `sourceId`, tài liệu, phiên bản và vị trí đoạn. Khi hiển thị, có thể tạo citation ID có namespace như:

```text
[policy-store:refund-policy-v3:section-4]
[support-runbook:device-return:step-2]
```

Citation cần dẫn tới tài liệu mà người dùng được phép xem. Không hiển thị URL nội bộ, đường dẫn file, tên tenant khác hoặc metadata nhạy cảm. Nếu nguồn chỉ có thể được truy cập bởi một nhóm cụ thể, kiểm tra quyền ở thời điểm hiển thị citation, không chỉ ở thời điểm retrieval.

Khi nhiều nguồn mâu thuẫn, không nên để mô hình tự chọn một đoạn theo thứ tự xuất hiện. Cần có chính sách ưu tiên theo miền dữ liệu:

- Tài liệu chính sách có hiệu lực là nguồn chuẩn cho quy định.
- Hệ thống giao dịch là nguồn chuẩn cho trạng thái hiện thời.
- Runbook là nguồn hướng dẫn thao tác, nhưng không được ghi đè chính sách.
- Tài liệu lưu trữ hoặc bản nháp không được ưu tiên hơn phiên bản đã phát hành.

Nếu không thể phân định nguồn chuẩn, câu trả lời cần nêu rõ mâu thuẫn, tên nguồn/phiên bản phù hợp và giới hạn kết luận. Không âm thầm ghép hai điều kiện không tương thích thành một quy tắc mới.

## 10. Bảo mật và phân quyền trên từng nguồn

Mỗi nguồn có thể có chính sách truy cập riêng. Việc người dùng được phép đọc corpus A không có nghĩa họ được phép đọc corpus B. Tầng điều phối phải xác định danh sách nguồn được phép trước khi fan-out.

Một luồng an toàn:

1. Xác thực người dùng và lấy tenant, vai trò, nhóm cùng quyền tài liệu từ security context đáng tin cậy.
2. Tạo danh sách `allowedSourceIds` dựa trên policy server-side.
3. Với từng nguồn, chuyển quyền thành filter phù hợp với metadata schema và grammar của backend.
4. Truy vấn từng nguồn trong phạm vi đã được cho phép.
5. Kiểm tra lại quyền và trạng thái tài liệu trước khi đưa nội dung vào prompt hoặc hiển thị citation.
6. Ghi log source ID, kết quả và trạng thái truy cập mà không lưu nội dung nhạy cảm không cần thiết.

Không lấy source ID, tenant ID hoặc filter expression trực tiếp từ query expansion hay nội dung người dùng. Không gọi tất cả store rồi mới yêu cầu LLM loại tài liệu người dùng không được phép đọc. Dữ liệu đã đưa vào prompt có thể ảnh hưởng câu trả lời và không thể được bảo vệ chỉ bằng cách hướng dẫn model bỏ qua.

Với nhiều tenant, cần kiểm tra cả đường fallback, reranking, cache và kết quả đã lưu. Cache key phải bao gồm phạm vi quyền hoặc tenant phù hợp; không chia sẻ cache retrieval giữa người dùng có quyền khác nhau nếu nội dung kết quả không giống nhau.

## 11. Cập nhật, phiên bản và độ mới giữa nhiều nguồn

Các nguồn độc lập thường không cập nhật cùng thời điểm. Một nguồn có thể đã index phiên bản mới, nguồn khác vẫn chứa bản cũ. Khi tổng hợp, cần ghi nhận:

- Thời điểm tài liệu nguồn được cập nhật.
- Thời điểm tài liệu được ingest và embedding.
- Phiên bản nội dung và phiên bản index.
- Trạng thái hiệu lực: draft, published, archived hoặc expired.
- Nguồn chính thức khi có nhiều bản sao.

Với một tài liệu thay đổi, cần cập nhật hoặc xóa chunk cũ trong đúng store chứa nó. Nếu cùng tài liệu được sao chép vào nhiều store, cần có cơ chế đồng bộ và xác nhận tất cả bản sao đã được cập nhật. Nếu một nguồn chưa đồng bộ, kết quả nên thể hiện thời điểm dữ liệu hoặc loại nguồn đang chậm.

Không nên so sánh các tài liệu chỉ dựa trên score để xác định bản mới nhất. Dùng metadata version, effective date và nguồn có thẩm quyền. Với dữ liệu thời gian thực như tồn kho hoặc trạng thái đơn hàng, ưu tiên API nghiệp vụ thay vì chờ vector index đồng bộ.

## 12. Đánh giá chất lượng retrieval đa nguồn

Tập đánh giá cần xác định nguồn chuẩn cho từng câu hỏi, không chỉ một danh sách chunk liên quan chung. Với mỗi câu hỏi, có thể gán:

- Nguồn bắt buộc phải truy vấn.
- Nguồn tùy chọn có thể bổ sung bằng chứng.
- Tài liệu/chunk liên quan trong từng nguồn.
- Nguồn có thẩm quyền nếu thông tin mâu thuẫn.
- Kết quả mong đợi khi một nguồn không khả dụng.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa trong retrieval đa nguồn |
|---|---|
| Recall@k theo nguồn | Nguồn hoặc chunk chuẩn có xuất hiện trong top-k không? |
| Precision@k | Bao nhiêu kết quả thực sự liên quan? |
| Source coverage | Có tìm được tất cả nguồn bắt buộc không? |
| Source diversity | Kết quả có bao phủ các nguồn độc lập cần thiết không? |
| Duplicate ratio | Bao nhiêu kết quả lặp cùng nội dung hoặc cùng chunk? |
| Fusion quality | RRF/reranking có cải thiện thứ hạng nguồn chuẩn không? |
| Citation coverage | Các nhận định quan trọng có citation từ nguồn phù hợp không? |
| Answer faithfulness | Câu trả lời có bám nguồn và xử lý đúng mâu thuẫn không? |
| Partial failure rate | Tỷ lệ request bị thiếu một nguồn do timeout/lỗi |
| Latency và cost | Độ trễ, số query, token embedding và chi phí generation |

So sánh ít nhất ba cấu hình: chỉ nguồn được router chọn; fan-out tới tất cả nguồn; và chiến lược lai. Giữ nguyên tập câu hỏi, embedding model, `topK` theo nguồn và prompt khi so sánh. Nếu thêm reranker hoặc đổi RRF, ghi nhận đó là thay đổi riêng.

## 13. Quan sát và xử lý lỗi từng nguồn

Khi có nhiều store, một lỗi không nên làm mất thông tin về các nguồn còn lại. Mỗi lần truy xuất cần có trace ID và trạng thái theo nguồn.

Metric gợi ý:

| Nhóm | Metric |
|---|---|
| Routing | Số nguồn được chọn, lý do định tuyến, tỷ lệ router chọn sai trên tập kiểm thử |
| Mỗi nguồn | Latency, timeout, lỗi kết nối, số kết quả, score distribution |
| Fusion | Số candidate đầu vào, số kết quả sau dedup, thứ hạng sau RRF/rerank |
| Bảo mật | Số nguồn bị chặn theo quyền, lỗi filter, kết quả bị loại khi kiểm tra lại |
| Chất lượng | Recall theo nguồn, source coverage, citation coverage và answer faithfulness |
| Chi phí | Số lần search, embedding query, reranker call, token context và chi phí mỗi request |

Các trạng thái nguồn có thể là `SUCCESS`, `EMPTY`, `TIMEOUT`, `UNAVAILABLE` hoặc `DENIED`. Phân biệt `EMPTY` với `UNAVAILABLE`: nguồn trả về rỗng sau khi truy vấn thành công khác với nguồn chưa phản hồi. Nếu nguồn bắt buộc không khả dụng, câu trả lời phải phản ánh việc tìm kiếm chưa đầy đủ.

Không ghi toàn bộ nội dung tài liệu vào log. Có thể ghi source ID, document ID đã giả danh, số kết quả, thời gian, trạng thái và mã lỗi. Thiết lập quyền xem trace vì metadata về nguồn cũng có thể tiết lộ cấu trúc nội bộ.

## 14. Những lỗi thường gặp

- **Fan-out tới mọi nguồn cho mọi câu hỏi:** tăng chi phí và nhiễu mà không tăng chất lượng tương ứng.
- **Dùng một threshold chung cho tất cả store:** score có thể có metric, chiều và phân bố khác nhau.
- **Cộng raw score không chuẩn hóa:** xếp hạng giữa các nguồn có thể sai.
- **Không namespace document ID:** loại nhầm hai tài liệu độc lập có cùng ID cục bộ.
- **Không giữ provenance:** không thể dẫn nguồn hoặc điều tra kết quả từ đâu.
- **Bỏ qua lỗi một nguồn:** câu trả lời trông đầy đủ dù nguồn bắt buộc chưa được truy vấn.
- **Đưa kết quả mọi nguồn vào prompt rồi mới phân quyền:** dữ liệu có thể đã bị lộ cho model.
- **Không xử lý phiên bản và độ mới:** tài liệu cũ có thể thắng tài liệu mới vì score cao hơn.
- **Cache không gắn với phạm vi quyền:** người dùng có thể nhận kết quả đã truy xuất trong ngữ cảnh quyền khác.
- **Không đánh giá theo từng nguồn:** chỉ số tổng hợp che giấu một corpus có chất lượng kém.

## 15. Quy trình triển khai trong ứng dụng Spring AI RAG

Khi kết hợp nhiều kho hoặc tập tài liệu độc lập, hãy thực hiện theo trình tự:

1. Xác định ranh giới corpus, chủ sở hữu, quyền truy cập, ngôn ngữ, vòng đời và nguồn dữ liệu có thẩm quyền.
2. Quyết định dùng một `VectorStore` với metadata hay nhiều instance store độc lập.
3. Định nghĩa hợp đồng nguồn: source ID, adapter, model embedding, metric, filter, timeout và chính sách required/optional.
4. Xây dựng router hoặc chiến lược fan-out theo loại câu hỏi; luôn lấy danh sách nguồn được phép từ server.
5. Truy vấn từng nguồn với `SearchRequest` phù hợp; không áp dụng một threshold hoặc filter grammar chung nếu semantics khác nhau.
6. Chuẩn hóa kết quả thành cấu trúc chung và namespace ID.
7. Khử trùng lặp, hợp nhất thứ hạng bằng RRF hoặc reranker; giữ metadata provenance.
8. Kiểm tra quyền, phiên bản, độ mới và tổng token trước khi dựng context.
9. Xử lý timeout/lỗi theo từng nguồn và phản ánh rõ kết quả một phần.
10. Đánh giá source coverage, recall, precision, citation, answer faithfulness, latency và chi phí.
11. Theo dõi drift, đồng bộ phiên bản và hiệu chỉnh lại routing/fusion khi corpus thay đổi.

Kết hợp nhiều nguồn không chỉ là gọi nhiều `VectorStore`. Ứng dụng cần một tầng điều phối biết nguồn nào phù hợp, nguồn nào được phép, cách diễn giải kết quả và cách hợp nhất bằng chứng. Khi provenance, quyền, score semantics và trạng thái từng nguồn được giữ rõ ràng, Spring AI RAG có thể trả lời câu hỏi xuyên nhiều kho tri thức mà vẫn kiểm soát được chất lượng và chi phí.

## 16. Tự kiểm tra

1. Khi nào nên dùng một `VectorStore` với metadata filter và khi nào nên tách nhiều store?
2. Routing khác fan-out ở điểm nào và mỗi cách có đánh đổi gì?
3. Vì sao không nên cộng trực tiếp raw score từ hai backend dùng metric khác nhau?
4. RRF hợp nhất kết quả dựa trên thông tin nào?
5. Vì sao document ID cần được namespace bằng source ID khi hợp nhất nhiều nguồn?
6. Hệ thống cần phân biệt `EMPTY` và `UNAVAILABLE` như thế nào khi một nguồn không trả kết quả?
7. Vì sao quyền truy cập phải được xác định trước khi fan-out thay vì lọc sau khi đã đưa tài liệu vào prompt?
