# Bảo toàn nguồn gốc và quyền truy cập sau khi ghép

Trong một ứng dụng Retrieval-Augmented Generation (RAG), kết quả tìm kiếm có thể đến từ nhiều `VectorStore`, nhiều corpus hoặc nhiều nhánh retrieval như vector search, keyword search và reranking. Trước khi đưa các đoạn tìm được vào prompt, ứng dụng thường khử trùng lặp, hợp nhất thứ hạng và chọn một tập context cuối cùng. Các bước ghép này giúp câu trả lời có đủ bằng chứng, nhưng có thể làm mất thông tin quan trọng nếu chỉ giữ phần văn bản và điểm số.

Mỗi đoạn kết quả cần giữ được **nguồn gốc (provenance)**: nó đến từ tài liệu nào, nguồn nào, phiên bản nào, vị trí nào và được tìm thấy bởi nhánh truy xuất nào. Đồng thời, việc người dùng có quyền đọc một kết quả phải được kiểm soát xuyên suốt quá trình truy xuất, ghép, tạo prompt, trả citation và cache. Một chunk có score cao hoặc nội dung hữu ích vẫn không được đưa vào context nếu người dùng không có quyền truy cập.

Trong **SPRING_AI_RAG**, Spring AI cung cấp `Document` với ID, nội dung và metadata; `VectorStore` trả về các document được truy xuất; các thành phần advisor/retriever có thể bổ sung chúng vào pipeline chat. Ứng dụng cần xây dựng quy tắc riêng để chuẩn hóa kết quả, giữ provenance và kiểm tra quyền trên từng nguồn. Bài này trình bày cách thiết kế mô hình kết quả, cách ghép mà không làm mất nguồn, cách áp dụng authorization trước và sau merge, cũng như cách tạo citation và kiểm toán an toàn.

## 1. Vì sao provenance phải tồn tại sau khi merge?

Giả sử câu hỏi yêu cầu giải thích quy trình hoàn trả thiết bị đã kích hoạt. Vector search tìm được một đoạn trong chính sách đổi trả; keyword search tìm được hướng dẫn thao tác của bộ phận hỗ trợ; một kho khác chứa FAQ có câu trả lời gần giống. Khi ghép kết quả, ứng dụng có thể loại hai đoạn trùng nội dung và chỉ giữ một bản.

Nếu kết quả sau dedup chỉ còn `text`, ứng dụng không còn biết đoạn đó đến từ chính sách hay FAQ. Khi tạo câu trả lời, hệ thống có thể dẫn sai nguồn, hiển thị đường dẫn mà người dùng không được phép xem hoặc không thể giải thích tại sao đoạn được chọn. Nếu tài liệu bị thu hồi hoặc quyền truy cập thay đổi, ứng dụng cũng khó xác định chunk nào cần bị loại.

Provenance cần được giữ ít nhất qua các giai đoạn:

1. Nguồn dữ liệu được đăng ký và truy vấn.
2. Tài liệu/chunk được chuẩn hóa thành một cấu trúc kết quả chung.
3. Kết quả được deduplicate, fusion và rerank.
4. Context cuối cùng được chọn cho prompt.
5. Câu trả lời được gắn citation và trả cho người dùng.
6. Log, trace, cache và audit lưu lại quyết định cần thiết.

Provenance không chỉ phục vụ hiển thị nguồn. Nó là cơ sở để kiểm tra quyền, xác minh phiên bản, xử lý mâu thuẫn và tái tạo kết quả khi có sự cố.

## 2. Phân biệt source, document, chunk và retrieval event

Một nguồn có thể chứa nhiều tài liệu; một tài liệu có thể được chia thành nhiều chunk; cùng một chunk có thể xuất hiện trong kết quả của nhiều nhánh retrieval. Vì vậy, không nên dùng một ID duy nhất cho tất cả cấp độ.

| Cấp độ | Định danh gợi ý | Ý nghĩa |
|---|---|---|
| Source | `source_id` | Kho hoặc hệ thống sở hữu dữ liệu, ví dụ `policy-store` |
| Document | `document_id` | Tài liệu gốc trong source, ví dụ `refund-policy-v3` |
| Document version | `document_version` | Phiên bản hoặc revision của tài liệu |
| Chunk | `chunk_id` | Đoạn nội dung được embedding và truy xuất |
| Chunk location | `page`, `section`, `offset` | Vị trí để mở lại đúng đoạn trong tài liệu |
| Retrieval event | `retrieval_run_id`, `query_id` | Lần tìm kiếm đã trả về chunk |
| Retrieval branch | `retrieval_method` | Vector, keyword, hybrid, source adapter hoặc reranker |

Khóa dùng để nhận diện một chunk trong hệ thống hợp nhất nên có namespace, chẳng hạn:

```text
policy-store:refund-policy-v3:chunk-0042
support-kb:refund-policy-v3:chunk-0042
```

Hai nguồn có thể tình cờ dùng cùng `document_id` hoặc `chunk_id`; không được coi chúng là cùng một bản ghi nếu chưa xác minh. Một `source_id` rõ ràng giúp tránh xung đột ID và giữ đúng nơi chịu trách nhiệm về tài liệu.

## 3. Thiết kế mô hình kết quả có provenance

`Document` của Spring AI có ID, text và metadata. Khi lấy kết quả từ nhiều adapter, có thể chuyển mỗi `Document` sang một DTO chuẩn hóa ở tầng ứng dụng. DTO nên chứa cả thông tin nội dung, nguồn, quyền, score và lịch sử truy xuất.

Ví dụ mô hình minh họa:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

record SourceRef(
    String sourceId,
    String sourceType,
    String documentId,
    String documentVersion,
    String chunkId,
    String title,
    String uri,
    Integer pageNumber,
    String section
) {}

record RetrievalEvidence(
    String evidenceId,
    String text,
    SourceRef source,
    Map<String, Object> metadata,
    Double rawScore,
    String scoreType,
    Integer rank,
    List<String> matchedQueryIds,
    List<String> retrievalMethods,
    Instant retrievedAt
) {}
```

Đây là DTO do ứng dụng định nghĩa, không phải kiểu dữ liệu built-in của Spring AI. `SourceRef` giữ thông tin nguồn và vị trí; `RetrievalEvidence` giữ nội dung, score gốc, thứ hạng và các nhánh đã tìm thấy kết quả. `matchedQueryIds` và `retrievalMethods` giúp giải thích tại sao evidence xuất hiện sau khi hợp nhất.

Metadata nên được sao chép theo allowlist các trường cần dùng. Không chuyển toàn bộ metadata tùy ý vào prompt hoặc log, vì metadata có thể chứa thông tin nội bộ, đường dẫn nhạy cảm hoặc trường không được tin cậy. Các trường quan trọng như `tenant_id`, `classification`, `document_version` và trạng thái hiệu lực cần có kiểu và quy ước nhất quán.

## 4. Không làm mất provenance khi deduplicate

Khi cùng một chunk được tìm thấy bởi nhiều nhánh, ứng dụng thường muốn giữ một bản nội dung để tránh lặp trong prompt. Tuy nhiên, dedup không nên xóa mất thông tin về các lần tìm thấy khác.

Ví dụ, vector search và keyword search đều trả về chunk `policy-store:refund-v3:chunk-12`. Thay vì giữ một bản rồi bỏ toàn bộ thông tin còn lại, hãy:

- Giữ một evidence đại diện với nội dung chuẩn.
- Hợp nhất danh sách `matchedQueryIds` và `retrievalMethods`.
- Lưu các rank/score theo từng nhánh, không ghi đè raw score của backend này bằng score backend khác.
- Giữ nguyên `SourceRef` của tài liệu gốc.
- Ghi nhận quy tắc dedup đã áp dụng nếu cần kiểm toán.

Nếu hai chunk có nội dung giống nhau nhưng đến từ hai tài liệu khác nhau, không tự động gộp chúng thành một nguồn. Có thể tạo một nhóm nội dung tương đương nhưng phải giữ danh sách tất cả nguồn thành viên, phiên bản và trạng thái quyền riêng. Một bản sao trong tài liệu công khai không cấp quyền đọc bản tương tự trong tài liệu nội bộ.

### Ví dụ gộp metadata truy xuất

```java
record RetrievalTrace(
    List<String> matchedQueryIds,
    List<String> retrievalMethods,
    Map<String, Integer> rankByMethod,
    Map<String, Double> scoreByMethod
) {}

// Khi cùng evidenceId xuất hiện lần nữa:
// 1. Giữ SourceRef và nội dung đã xác minh.
// 2. Thêm query/method mới vào tập hợp.
// 3. Lưu rank và score theo tên method riêng biệt.
// 4. Không cộng trực tiếp raw score khác metric.
```

Khi dùng Reciprocal Rank Fusion (RRF), điểm fusion có thể được lưu riêng với score gốc. Ví dụ `fusionScore` là kết quả tổng hợp thứ hạng; nó không thay thế cosine similarity hoặc distance do vector store trả về. Phân biệt các trường này giúp điều tra và tái tạo thứ hạng.

## 5. Authorization phải được áp dụng trước khi truy vấn nguồn

Kiểm tra quyền sau merge là chưa đủ. Nếu ứng dụng đã truy xuất dữ liệu mà người dùng không được phép đọc, dữ liệu đó có thể đã xuất hiện trong log, trace, cache hoặc prompt trước khi bị loại.

Trước khi fan-out hoặc gọi một nguồn, server cần:

1. Xác thực người dùng và lấy tenant, vai trò, nhóm cùng quyền tài liệu từ security context đáng tin cậy.
2. Xác định danh sách source mà người dùng được phép truy vấn.
3. Tạo metadata filter hoặc điều kiện truy vấn riêng theo schema của từng source.
4. Chỉ gọi các nguồn được phép, với filter bắt buộc được áp dụng ở backend khi có thể.
5. Giới hạn các trường metadata được trả về từ nguồn theo nhu cầu của ứng dụng.

Ví dụ, một người dùng thuộc `tenant-42` có thể được truy cập kho hướng dẫn sản phẩm nhưng không được truy cập kho hồ sơ nhân sự. Router hoặc LLM không được tự quyết định rằng kho nhân sự có liên quan nên gọi nó. Quyền được xác định trước bởi policy ở server.

Filter cần được tạo từ principal đã xác thực, không lấy từ câu hỏi, query expansion hoặc tham số client có thể sửa. Không nối trực tiếp đầu vào người dùng vào `filterExpression`. Với nhiều backend, mỗi adapter có thể dùng filter grammar khác nhau; cần chuyển policy chung thành điều kiện phù hợp và kiểm tra adapter thực sự áp dụng điều kiện đó.

## 6. Kiểm tra quyền lại sau khi merge

Sau retrieval, kết quả cần được xác minh lần nữa trước khi đi vào context. Đây là lớp phòng vệ bổ sung để phát hiện metadata thiếu, filter sai, lỗi adapter hoặc quyền đã thay đổi trong lúc request đang chạy.

Quy trình hậu kiểm có thể gồm:

- Kiểm tra `sourceId` có nằm trong danh sách nguồn được phép của request không.
- Kiểm tra tenant và classification của evidence phù hợp với principal.
- Kiểm tra tài liệu vẫn ở trạng thái được phép sử dụng, không bị thu hồi hoặc hết hiệu lực.
- Gọi authorization service cho các tài liệu có ACL chi tiết nếu metadata trong vector store không đủ thẩm quyền.
- Loại evidence không xác minh được; ghi lý do ở dạng an toàn.
- Chỉ tạo context từ tập evidence đã qua kiểm tra.

Metadata trong vector store thường là bản sao phục vụ lọc, có thể chậm đồng bộ so với hệ thống ACL chính. Với dữ liệu nhạy cảm, nguồn phân quyền có thẩm quyền phải là hệ thống quản lý danh tính hoặc ACL chính thức. Metadata filter giúp thu hẹp truy vấn, nhưng không nên là bằng chứng duy nhất rằng người dùng được phép đọc tài liệu.

### Pseudocode kiểm tra quyền sau merge

```text
authorizedSources = policy.allowedSources(principal)
rawHits = queryOnly(authorizedSources, trustedFilters)
mergedHits = mergeAndDeduplicate(rawHits)
visibleHits = []

for hit in mergedHits:
    if hit.sourceId not in authorizedSources:
        continue
    if not aclService.canRead(principal, hit.documentId, hit.version):
        continue
    if not documentRegistry.isActive(hit.documentId, hit.version):
        continue
    visibleHits.add(hit)

context = buildContext(visibleHits)
```

Đây là pseudocode mô tả nguyên tắc. Trong triển khai thật, các kiểm tra ACL và trạng thái cần có timeout, cache có kiểm soát và chính sách khi authorization service không khả dụng. Với nguồn yêu cầu kiểm tra quyền bắt buộc, lỗi xác minh phải dẫn tới fail closed: không đưa tài liệu đó vào prompt.

## 7. Quyền truy cập cần được giữ đến tận lúc trả citation

Một lỗi thường gặp là kiểm tra quyền lúc retrieval nhưng tạo citation từ metadata gốc mà không kiểm tra lại. Quyền có thể bị thu hồi trong thời gian xử lý, tài liệu có thể bị chuyển classification hoặc link nguồn có thể trỏ tới tài nguyên không còn được phép xem.

Khi tạo citation:

1. Chỉ dùng evidence đã được authorization.
2. Tạo citation ID ổn định trong phạm vi response, ví dụ `[S1]`.
3. Ánh xạ `[S1]` tới `SourceRef` đã xác minh.
4. Kiểm tra người dùng có quyền mở tiêu đề, URL, trang hoặc đoạn trích được hiển thị.
5. Không tiết lộ source ID nội bộ, đường dẫn file hoặc tên kho nhạy cảm nếu không cần.
6. Nếu quyền thay đổi trước khi người dùng mở liên kết, endpoint tài liệu vẫn phải kiểm tra ACL khi truy cập.

Ví dụ ánh xạ citation:

| Citation | Nguồn hiển thị | Vị trí | Dữ liệu nội bộ được giữ |
|---|---|---|---|
| `[S1]` | Chính sách đổi trả | Mục 4.2 | `source_id`, `document_id`, version, chunk ID |
| `[S2]` | Hướng dẫn hỗ trợ | Trang 7 | `source_id`, `document_id`, version, page number |

LLM có thể được yêu cầu đặt citation marker vào câu trả lời, nhưng ứng dụng phải xác minh marker đó tồn tại trong danh sách evidence hợp lệ. Nếu model tự tạo `[S9]` không có trong map, không được tự biến nó thành một URL hoặc nguồn. Citation phải do ứng dụng ánh xạ và kiểm tra.

## 8. Xử lý khi các nguồn có quyền khác nhau hoặc nội dung trùng nhau

Giả sử hai kho chứa nội dung gần như giống nhau:

- Kho A là tài liệu công khai mà mọi người dùng đều được đọc.
- Kho B là bản hướng dẫn nội bộ chỉ nhóm vận hành được đọc.

Nếu người dùng thông thường truy vấn cả hai kho rồi deduplicate theo nội dung, hệ thống có thể giữ bản từ kho B vì score cao hơn và làm lộ nguồn nội bộ. Hoặc nếu metadata của bản công khai bị ghi đè bởi metadata của bản nội bộ, hệ thống có thể chặn nhầm một bằng chứng công khai hợp lệ.

Do đó, dedup phải giữ danh sách nguồn thành viên và đánh giá quyền trên từng nguồn. Một nhóm nội dung tương đương chỉ được hiển thị nếu có ít nhất một bản thành viên mà người dùng được phép đọc, và citation phải trỏ đúng bản được phép đó. Không được lấy nội dung từ bản hạn chế rồi gắn citation của bản công khai nếu chưa xác minh hai bản thực sự tương đương và chính sách cho phép sử dụng nội dung đó.

Nếu nội dung trùng nhưng phiên bản hoặc ngày hiệu lực khác nhau, không nên gộp thành một evidence không phân biệt. Có thể giữ hai bản và áp dụng quy tắc chọn phiên bản có hiệu lực; nếu không xác định được nguồn chuẩn, nêu mâu thuẫn thay vì tự chọn theo score.

## 9. Bảo toàn provenance khi dùng RRF hoặc reranking

Khi hợp nhất nhiều danh sách retrieval, nên giữ cả thứ hạng gốc và điểm fusion. RRF sử dụng thứ hạng thay vì cộng trực tiếp raw score:

\[
RRF(d) = \sum_{r \in R} \frac{w_r}{k_0 + rank_r(d)}
\]

Trong đó (R) là các danh sách kết quả, (w_r) là trọng số của nhánh retrieval và (rank_r(d)) là thứ hạng của evidence trong danh sách đó. Kết quả fusion nên được lưu riêng với các score gốc.

Một cấu trúc trace có thể gồm:

```java
record RankedEvidence(
    RetrievalEvidence evidence,
    Map<String, Integer> originalRanks,
    Map<String, Double> originalScores,
    Double fusionScore,
    Double rerankerScore
) {}
```

Sau reranking, `rerankerScore` không thay thế `fusionScore` hoặc `rawScore`. Hãy lưu tên model reranker và phiên bản nếu cần tái tạo thứ hạng. Khi một evidence bị loại bởi authorization, không để score fusion hoặc reranker làm nó quay trở lại context.

## 10. Cache phải phân tách theo quyền và phiên bản

Cache retrieval có thể giảm độ trễ và chi phí, nhưng cache key chỉ dựa trên query là không an toàn trong hệ thống nhiều tenant hoặc nhiều mức quyền. Hai người dùng hỏi cùng một câu có thể có tập tài liệu được phép khác nhau.

Cache key nên xét các thành phần phù hợp:

- Query đã chuẩn hóa hoặc query embedding version.
- Tenant và phạm vi principal/permission nếu ảnh hưởng đến kết quả.
- Danh sách source được phép hoặc policy version.
- Filter metadata, ngôn ngữ và phiên bản tài liệu.
- Embedding model, index version và cấu hình retrieval.

Không dùng cache chung để trả evidence của người dùng có quyền cao hơn cho người dùng có quyền thấp hơn. Nếu ACL thay đổi hoặc tài liệu bị thu hồi, cần invalidate cache tương ứng hoặc kiểm tra lại quyền trước khi sử dụng cache hit. Với dữ liệu nhạy cảm, cache có thể cần mã hóa, giới hạn thời gian sống và phân vùng theo tenant.

Cache answer cũng cần cẩn trọng hơn cache retrieval. Câu trả lời có thể chứa nội dung đã được tổng hợp từ nguồn hạn chế; không được chia sẻ chỉ vì query giống nhau. Nếu không thể chứng minh hai request có cùng quyền và context, không tái sử dụng câu trả lời đã cache.

## 11. Thu hồi quyền và thay đổi tài liệu trong lúc vận hành

Quyền đọc có thể thay đổi sau khi tài liệu đã được embedding. Ví dụ, một tài liệu chuyển từ `internal` sang `restricted`, người dùng rời khỏi nhóm được phép, hoặc tài liệu bị thu hồi. Nếu vector store chỉ chứa metadata cũ, filter có thể tiếp tục trả kết quả không còn hợp lệ.

Hệ thống cần có quy trình đồng bộ ACL và trạng thái tài liệu:

1. Nhận sự kiện thay đổi quyền hoặc trạng thái từ hệ thống nguồn.
2. Cập nhật metadata/index hoặc đánh dấu tài liệu không còn được truy xuất.
3. Xóa hoặc vô hiệu hóa cache liên quan.
4. Kiểm tra lại ACL ở tầng service trước khi đưa evidence vào context.
5. Ghi nhận thời điểm đồng bộ cuối cùng và độ trễ cập nhật.

Với tài liệu có yêu cầu thu hồi tức thời, không nên phụ thuộc duy nhất vào một job đồng bộ chạy định kỳ. Cần kiểm tra ACL trực tiếp hoặc dùng cơ chế policy version/revocation phù hợp. Nếu nguồn phân quyền không khả dụng và không thể xác minh quyền hiện thời, không dùng bản cache cũ để tiếp tục trả dữ liệu nhạy cảm.

## 12. Observability và audit sau merge

Để giải thích vì sao một đoạn xuất hiện trong context, cần trace được đường đi từ source đến response. Một record audit có thể lưu:

| Trường | Mục đích |
|---|---|
| `trace_id` | Liên kết các bước trong một request |
| `principal_ref` | Định danh giả danh của người dùng hoặc service principal |
| `source_id` | Nguồn đã truy vấn |
| `document_ref` / `chunk_ref` | Tài liệu và chunk đã chọn, có thể giả danh |
| `retrieval_method` | Vector, keyword, hybrid, reranker |
| `rank` / `fusion_score` | Giải thích thứ tự sau merge |
| `authorization_decision` | Cho phép, từ chối hoặc không xác minh được |
| `citation_id` | Marker được dùng trong câu trả lời |
| `policy_version` | Phiên bản policy dùng để kiểm tra quyền |
| `retrieved_at` | Thời điểm truy xuất |

Không log toàn bộ nội dung tài liệu, query nhạy cảm hoặc thông tin định danh thô nếu không có mục đích và quyền rõ ràng. Audit nên có quyền truy cập hạn chế, thời hạn lưu và cơ chế bảo vệ chống sửa đổi. Chỉ ghi các trường cần thiết để điều tra và chứng minh quyết định.

Metric hữu ích:

- Số evidence trước và sau dedup.
- Số evidence bị loại theo lý do authorization.
- Tỷ lệ metadata thiếu `source_id`, version hoặc location.
- Tỷ lệ citation marker không ánh xạ được.
- Tỷ lệ cache hit bị loại do ACL thay đổi.
- Số request có nguồn bắt buộc không khả dụng.
- Độ trễ của authorization service và bước provenance validation.

## 13. Ví dụ orchestration trong ứng dụng Spring AI

Ví dụ sau minh họa nguyên tắc: truy vấn nguồn được phép, chuyển `Document` sang evidence có provenance, hợp nhất, kiểm tra ACL lại rồi mới trả context cho bước generation. Các interface `SourceRegistry`, `AccessPolicy`, `DocumentAclService`, `EvidenceMerger` và DTO trong ví dụ là thành phần ứng dụng tự định nghĩa, không phải API có sẵn của Spring AI.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

record AuthorizedSource(String sourceId, VectorStore vectorStore) {}

class SecureRetrievalCoordinator {

    private final SourceRegistry sourceRegistry;
    private final AccessPolicy accessPolicy;
    private final DocumentAclService aclService;
    private final EvidenceMerger merger;

    SecureRetrievalCoordinator(
            SourceRegistry sourceRegistry,
            AccessPolicy accessPolicy,
            DocumentAclService aclService,
            EvidenceMerger merger) {
        this.sourceRegistry = sourceRegistry;
        this.accessPolicy = accessPolicy;
        this.aclService = aclService;
        this.merger = merger;
    }

    List<RetrievalEvidence> retrieve(
            Principal principal,
            String query) {

        List<AuthorizedSource> sources = sourceRegistry
            .authorizedSources(principal, accessPolicy);

        List<RetrievalEvidence> raw = sources.stream()
            .flatMap(source -> search(source, query, principal).stream())
            .toList();

        List<RetrievalEvidence> merged = merger.merge(raw);

        return merged.stream()
            .filter(hit -> aclService.canRead(
                principal,
                hit.source().sourceId(),
                hit.source().documentId(),
                hit.source().documentVersion()
            ))
            .toList();
    }

    private List<RetrievalEvidence> search(
            AuthorizedSource source,
            String query,
            Principal principal) {

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .build();

        List<Document> documents = source.vectorStore()
            .similaritySearch(request);

        return mapWithProvenance(source.sourceId(), documents);
    }
}
```

Đây là skeleton để thể hiện ranh giới trách nhiệm, chưa phải implementation hoàn chỉnh. Trong ứng dụng thật, `search(...)` phải áp dụng filter metadata được tạo từ principal đã xác thực và theo grammar của từng backend; `mapWithProvenance(...)` phải kiểm tra metadata bắt buộc; `merger.merge(...)` phải giữ lại tất cả nguồn thành viên và trace; còn `canRead(...)` phải xử lý cả trạng thái thu hồi, version và lỗi authorization. Với nguồn cần quyền nghiêm ngặt, nếu ACL service lỗi thì không được trả evidence đó.

Sau khi coordinator trả về danh sách evidence hợp lệ, service mới dựng context và gọi `ChatClient` hoặc advisor generation. Không truyền `raw` hay `merged` chưa qua kiểm tra vào prompt. Khi tạo citation, dùng chính danh sách evidence đã được phép để tạo map citation ID → `SourceRef`.

## 14. Kiểm thử quyền và provenance

Các kiểm thử cần bao phủ cả đường đi bình thường và tình huống lỗi. Một bộ kiểm thử tối thiểu:

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng chunk xuất hiện từ vector và keyword search | Chỉ một nội dung trong context, nhưng giữ cả hai retrieval method trong trace |
| Hai source có cùng document ID cục bộ | Không va chạm vì ID đã namespace theo source |
| Người dùng không có quyền với một source | Source không được truy vấn hoặc kết quả bị chặn trước context |
| Metadata tenant bị thiếu hoặc không khớp | Không cho phép truy cập theo mặc định |
| ACL bị thu hồi sau khi index | Evidence bị loại trước generation; cache liên quan được invalidated hoặc kiểm tra lại |
| Hai bản tài liệu giống nội dung nhưng khác classification | Quyền được kiểm tra riêng cho từng bản; không mượn citation của bản công khai |
| Citation marker không tồn tại trong evidence map | Không phát hành citation đó |
| Một source timeout | Trạng thái nguồn là timeout, không bị diễn giải thành không có dữ liệu |
| Authorization service không khả dụng | Fail closed với nguồn yêu cầu xác minh quyền |
| Cache được tạo bởi principal khác | Không tái sử dụng nếu phạm vi quyền không tương đương |

Nên có kiểm thử tích hợp với vector store/backend thật để xác nhận filter được áp dụng đúng, đồng thời có unit test cho merge, namespace ID, citation mapping và policy decision. Kiểm thử bảo mật cần xác nhận nội dung bị chặn không xuất hiện trong prompt, log, trace hoặc cache có thể truy cập bởi principal khác.

## 15. Những lỗi thường gặp

- **Chỉ giữ text sau merge:** mất source, version và vị trí để dẫn chứng.
- **Deduplicate bằng nội dung rồi bỏ nguồn phụ:** không thể biết các bản tương đương có quyền và hiệu lực khác nhau.
- **Dùng ID cục bộ giữa nhiều store:** va chạm ID khiến ghép nhầm tài liệu.
- **Chỉ kiểm tra quyền sau khi LLM đã nhận context:** dữ liệu đã vượt qua ranh giới bảo mật.
- **Tin metadata ACL trong vector store là nguồn quyền cuối cùng:** metadata có thể cũ hoặc sai.
- **Tạo citation từ raw metadata không kiểm tra:** có thể làm lộ link hoặc tên nguồn hạn chế.
- **Cộng raw score khác metric:** thứ hạng sai và khó tái tạo quyết định.
- **Cache key chỉ dựa trên query:** người dùng có quyền khác nhau có thể nhận cùng context.
- **Không xử lý revocation:** tài liệu đã thu hồi vẫn xuất hiện từ index hoặc cache cũ.
- **Không phân biệt source empty và source unavailable:** câu trả lời có thể khẳng định thiếu căn cứ rằng không có tài liệu.

## 16. Quy trình áp dụng trong Spring AI RAG

Khi ghép kết quả từ nhiều nhánh hoặc nhiều kho, hãy thực hiện theo trình tự:

1. Xác thực principal và xác định danh sách source được phép trước khi truy vấn.
2. Tạo filter riêng cho từng source từ policy server-side.
3. Truy vấn và chuẩn hóa `Document` thành evidence có source, document, version, chunk và location.
4. Giữ raw score, score type, rank và retrieval method riêng theo từng nhánh.
5. Deduplicate theo định danh có namespace; khi gộp nội dung tương đương, giữ danh sách nguồn thành viên.
6. Hợp nhất thứ hạng bằng RRF hoặc reranking mà không làm mất score gốc.
7. Kiểm tra lại quyền, trạng thái tài liệu và version sau merge.
8. Chỉ dựng context từ evidence đã được xác minh.
9. Tạo citation ID từ evidence hợp lệ và kiểm tra quyền trước khi hiển thị nguồn.
10. Phân vùng cache theo tenant/quyền/policy version và invalidation khi ACL thay đổi.
11. Ghi audit và metrics tối thiểu để tái tạo quyết định mà không làm lộ nội dung nhạy cảm.
12. Kiểm thử các tình huống trùng lặp, quyền bị thu hồi, source timeout, citation sai và cache chéo tenant.

Giữ provenance và quyền truy cập sau merge là điều kiện để một hệ thống RAG nhiều nguồn có thể giải thích và kiểm soát được. Mỗi đoạn đưa vào context phải có nguồn gốc rõ ràng, được phép sử dụng trong request hiện tại và có thể ánh xạ trở lại citation hợp lệ. Khi merge không làm mất thông tin này, ứng dụng Spring AI mới có thể tổng hợp bằng chứng từ nhiều kho mà vẫn bảo vệ dữ liệu và hỗ trợ kiểm toán.

## 17. Tự kiểm tra

1. Vì sao `source_id`, `document_id` và `chunk_id` cần được tách thành các cấp định danh riêng?
2. Khi cùng một chunk xuất hiện ở nhiều nhánh retrieval, cần giữ lại thông tin gì sau dedup?
3. Vì sao authorization phải được kiểm tra cả trước truy vấn lẫn sau merge?
4. Metadata ACL trong vector store có thể lỗi thời như thế nào và nguồn nào nên có thẩm quyền cuối cùng?
5. Vì sao citation phải được tạo từ evidence đã xác minh thay vì tin marker do LLM tự sinh?
6. Cache retrieval cần phân vùng theo những yếu tố nào để tránh rò rỉ chéo quyền?
7. Khi ACL service không khả dụng, vì sao nguồn yêu cầu kiểm tra quyền phải fail closed?
