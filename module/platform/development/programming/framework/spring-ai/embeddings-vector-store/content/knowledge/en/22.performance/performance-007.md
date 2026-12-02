# Bộ nhớ đệm kết quả truy xuất gắn với bộ lọc, quyền truy cập và phiên bản dữ liệu

Trong ứng dụng Spring AI, một yêu cầu truy xuất thường đi qua nhiều bước: chuẩn hóa câu hỏi, tạo embedding, áp dụng bộ lọc metadata, tìm kiếm trong VectorStore, xếp hạng kết quả và có thể chạy thêm reranker. Bộ nhớ đệm kết quả truy xuất giúp giảm thời gian phản hồi và tải lên embedding model hoặc kho vector khi các yêu cầu tương đương xuất hiện nhiều lần.

Tuy nhiên, kết quả truy xuất phụ thuộc vào nhiều yếu tố hơn câu hỏi. Hai người dùng gửi cùng một câu hỏi có thể được phép đọc những tài liệu khác nhau. Cùng một người dùng nhưng thay bộ lọc, tenant, nhóm quyền, phiên bản index hoặc cấu hình tìm kiếm cũng có thể nhận tập kết quả khác. Nếu cache key chỉ dựa trên văn bản truy vấn, cache có thể trả dữ liệu sai phạm vi hoặc làm lộ nội dung giữa người dùng.

Bài học này thuộc module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**. Module tập trung vào việc tạo embedding, lưu vector và tìm kiếm theo mức tương đồng ngữ nghĩa bằng EmbeddingModel và VectorStore; đồng thời xử lý tài liệu, chunking, metadata/filter, tích hợp PGvector, đánh giá chất lượng truy xuất và tối ưu chi phí tìm kiếm. Trong bối cảnh đó, cache phải phản ánh đầy đủ ngữ cảnh truy xuất và vòng đời dữ liệu để vừa tăng hiệu năng vừa giữ đúng kết quả theo bộ lọc và quyền truy cập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cache embedding với cache kết quả truy xuất.
- Xác định các thành phần bắt buộc của cache key cho một yêu cầu tìm kiếm vector.
- Gắn cache key với tenant, bộ lọc hiệu lực, phạm vi quyền, phiên bản dữ liệu và cấu hình retrieval.
- Thiết kế cơ chế kiểm tra quyền lại khi đọc cache và xử lý thu hồi quyền.
- Vô hiệu hóa cache khi tài liệu, metadata, ACL hoặc index thay đổi.
- Kiểm soát thời hạn lưu, cache stampede, dữ liệu nhạy cảm và khả năng quan sát.
- Viết unit test và integration test để phát hiện cache key thiếu ngữ cảnh hoặc trả kết quả cũ.

## Phân biệt cache embedding và cache kết quả truy xuất

Hai loại cache này nằm ở hai vị trí khác nhau trong pipeline và có điều kiện hợp lệ khác nhau.

| Loại cache | Dữ liệu lưu | Khóa thường cần phản ánh | Điều cần bảo vệ |
|---|---|---|---|
| Embedding cache | Vector của một đoạn văn hoặc câu truy vấn | Văn bản chuẩn hóa, model/profile, phiên bản model, cấu hình tiền xử lý | Không dùng nhầm vector của model khác; hạn chế lưu văn bản nhạy cảm |
| Retrieval result cache | Danh sách chunk/tài liệu tìm được, điểm số và metadata cần thiết | Query, tenant, filter, quyền hiệu lực, data/index version, cấu hình tìm kiếm | Không trả kết quả sai tenant, sai quyền, sai filter hoặc cũ |
| Reranking cache | Thứ tự hoặc điểm rerank của tập ứng viên | Query, danh sách ứng viên có phiên bản, reranker và cấu hình | Không tái sử dụng thứ hạng cho tập ứng viên hoặc model khác |

Embedding cache có thể tái sử dụng vector khi nội dung và cấu hình embedding giống nhau. Retrieval result cache phụ thuộc cả trạng thái của kho dữ liệu và ngữ cảnh truy cập tại thời điểm truy xuất. Vì vậy, cache một vector không đồng nghĩa với cache một kết quả tìm kiếm.

Ví dụ, câu hỏi “quy trình hoàn tiền là gì?” có thể tạo ra cùng một query embedding cho hai người dùng. Nhưng một người chỉ được đọc chính sách nội bộ của đơn vị A, còn người kia được đọc tài liệu đơn vị B. Vector truy vấn giống nhau không làm cho danh sách kết quả giống nhau.

## Một cache key phải đại diện cho toàn bộ ngữ cảnh truy xuất

Cache key là định danh cho một phép tính có kết quả có thể tái sử dụng. Nếu hai request có cùng key nhưng khác bất kỳ yếu tố nào có thể làm thay đổi kết quả, cache có nguy cơ trả dữ liệu sai. Hãy thiết kế key từ một Retrieval Context đã được xác thực và chuẩn hóa.

Một key cho cache kết quả truy xuất thường bao gồm các nhóm thông tin sau:

| Thành phần | Ví dụ | Lý do cần có |
|---|---|---|
| Tenant hoặc workspace | tenant-42 | Cô lập dữ liệu giữa khách hàng hoặc không gian làm việc |
| Phạm vi chủ thể/quyền | user scope fingerprint, entitlement version | Phản ánh tài liệu mà principal hiện tại được phép đọc |
| Bộ lọc hiệu lực | loại tài liệu, trạng thái, thời gian, nhãn | Cùng query nhưng filter khác có thể trả kết quả khác |
| Query fingerprint | hash của câu hỏi đã chuẩn hóa | Phân biệt nội dung truy vấn |
| Corpus/index generation | generation-2026-11-29 | Tránh dùng kết quả từ tập dữ liệu hoặc index cũ |
| Embedding profile | model, version, dimensions, preprocessing | Vector query và không gian vector phải tương thích |
| Search profile | topK, threshold, metric, hybrid weights | Thay đổi thuật toán hoặc tham số có thể đổi kết quả |
| Reranker profile | model/version, prompt/configuration | Thứ hạng cuối phụ thuộc reranker |
| Cache schema/key version | retrieval-v3 | Cho phép đổi cấu trúc key và dữ liệu cache có kiểm soát |

Không phải ứng dụng nào cũng cần mọi trường. Hãy đưa vào key tất cả thông số thực sự có thể ảnh hưởng đến kết quả, và bỏ những trường không liên quan để tránh làm cache phân mảnh quá mức.

### Tenant và phạm vi quyền truy cập

Tenant ID là ranh giới tối thiểu khi dữ liệu được phân vùng theo khách hàng. Không được lấy tenant từ một trường request tùy ý rồi dùng trực tiếp làm phạm vi bảo mật. Tenant phải được xác thực từ danh tính hoặc context đáng tin cậy phía máy chủ.

Quyền truy cập có thể phụ thuộc vào user ID, nhóm, vai trò, dự án, ACL trên từng tài liệu, thời hạn chia sẻ hoặc quan hệ sở hữu. Chỉ đưa tên role như ADMIN hoặc MEMBER vào key thường không đủ. Hai người có cùng role vẫn có thể có quyền đọc hai tập tài liệu khác nhau.

Có hai cách phổ biến để mô tả phạm vi quyền:

- **Key theo principal:** đưa định danh người dùng đã xác thực và phiên bản quyền vào key. Cách này dễ hiểu, an toàn hơn khi quyền phụ thuộc mạnh vào từng cá nhân, nhưng có thể giảm tỷ lệ cache hit.
- **Key theo authorization scope fingerprint:** máy chủ tính fingerprint từ tập quyền hiệu lực đã chuẩn hóa, tenant và phiên bản chính sách. Những người có cùng phạm vi quyền có thể dùng chung cache nếu hệ thống chứng minh phạm vi đó tương đương.

Fingerprint phải được tạo từ dữ liệu quyền có thẩm quyền. Không nhận một chuỗi scope do client tự gửi. Nếu hệ thống có quyền ở cấp tài liệu, membership động hoặc quyền chia sẻ có thời hạn, fingerprint cần phản ánh các thay đổi đó hoặc phải có bước kiểm tra quyền hiện tại trên từng tài liệu trước khi trả kết quả.

Một thiết kế thận trọng là kết hợp tenant, principal hoặc scope fingerprint, và authorization epoch. Khi quyền của principal hoặc chính sách tenant thay đổi, epoch được tăng để các cache key mới không trỏ vào kết quả được tạo dưới quyền cũ.

### Bộ lọc phải là bộ lọc hiệu lực ở phía máy chủ

Trong Spring AI, VectorStore có thể nhận filter expression để giới hạn tìm kiếm theo metadata. Ví dụ, ứng dụng lọc theo tenant, loại tài liệu, trạng thái xuất bản hoặc khoảng thời gian. Bộ lọc có thể được tạo từ nhiều nguồn:

- Ràng buộc bảo mật do máy chủ bắt buộc, như tenant ID và ACL.
- Bộ lọc nghiệp vụ do API cho phép, như loại tài liệu hoặc ngày phát hành.
- Điều kiện bổ sung do người dùng chọn, trong giới hạn quyền được phép.

Hãy tạo một effective filter sau khi xác thực và kết hợp các nguồn này. Cache key phải chứa fingerprint của effective filter, không chỉ filter do client gửi. Nếu client không gửi filter, server vẫn có thể thêm tenant và ACL; hai request có phần filter người dùng giống nhau vẫn không được chia sẻ cache khi effective scope khác nhau.

Không nên chuẩn hóa filter bằng cách xóa khoảng trắng hoặc sắp xếp chuỗi tùy tiện. Cách làm đó có thể tạo ra cùng fingerprint cho hai biểu thức khác nghĩa. Hãy chuẩn hóa cấu trúc biểu thức hoặc một object filter có kiểu dữ liệu: sắp xếp key của map, chuẩn hóa kiểu và biểu diễn giá trị, giữ nguyên nhóm AND/OR và toán tử. Chỉ sắp xếp các nhánh khi phép toán thực sự giao hoán theo ngữ nghĩa của filter.

Nếu sử dụng chuỗi filter expression, không nối trực tiếp giá trị do người dùng nhập vào biểu thức. Dùng builder hoặc cơ chế bind/escape phù hợp với adapter. Cache key không thay thế việc xây filter an toàn.

### Phiên bản dữ liệu và index

Kết quả tìm kiếm thay đổi khi tài liệu được thêm, sửa, xóa, chia chunk lại, cập nhật metadata, thay đổi ACL hoặc tái tạo index. Nếu cache key không phản ánh thay đổi đó, cache có thể tiếp tục trả về tài liệu đã xóa hoặc bỏ sót tài liệu mới.

Một cách dễ vận hành là gắn mỗi tenant hoặc collection với một generation/version. Cache key chứa generation hiện hành. Khi một thay đổi làm ảnh hưởng đến kết quả truy xuất, hệ thống tăng generation; các request tiếp theo tự động sử dụng namespace cache mới.

Generation nên được quản lý ở nơi có tính nhất quán và được cập nhật cùng với quy trình thay đổi dữ liệu. Với pipeline ingestion bất đồng bộ, có thể dùng transactional outbox hoặc một sự kiện bền vững để phát tín hiệu tăng version sau khi thay đổi được ghi nhận. Không tăng version trước khi dữ liệu mới thực sự có thể truy xuất, nếu không request có thể dùng key mới nhưng đọc index cũ.

Khi triển khai index generation mới, nên có bước xây dựng, kiểm tra và chuyển alias hoặc route truy vấn sang generation mới. Chỉ công bố generation mới sau khi index sẵn sàng. Cache key dùng generation đã công bố giúp tránh trộn kết quả từ hai index trong cùng một cache namespace.

Nếu chỉ tăng một version toàn tenant mỗi lần cập nhật, tính đúng đắn khá đơn giản nhưng có thể làm cache miss nhiều. Hệ thống lớn có thể chia version theo collection, corpus, loại tài liệu hoặc partition. Cần bảo đảm mọi yếu tố ảnh hưởng đến truy xuất đều nằm trong phạm vi version được cập nhật.

### Cấu hình retrieval và reranker

Cùng query, filter và dữ liệu nhưng thay đổi topK, similarity threshold, metric, hybrid search weight, search mode hoặc reranker có thể làm danh sách và thứ tự kết quả thay đổi. Các tham số đó cần được đưa vào search profile fingerprint.

Ví dụ, cache của topK=5 không thể dùng để trả cho topK=20 nếu chỉ lưu năm kết quả. Có thể thiết kế cache lưu tập ứng viên lớn hơn rồi cắt theo topK, nhưng chỉ khi quy tắc lọc, xếp hạng, ngưỡng và reranking cho phép tái sử dụng một cách chính xác. Đây là tối ưu riêng cần được đo lường, không phải giả định mặc định.

Khi thay model embedding, tokenizer, preprocessing, dimension hoặc model rerank, hãy đổi profile version. Hai model cùng tên thương mại nhưng khác phiên bản hoặc cấu hình vẫn có thể tạo ra vector và thứ hạng khác nhau.

## Tạo cache key ổn định và không để lộ dữ liệu truy vấn

Không nên đưa nguyên văn câu hỏi, filter chứa dữ liệu nhạy cảm hoặc danh sách tài liệu vào tên key của Redis hay hệ thống cache. Key thường xuất hiện trong công cụ quản trị, log, metric và trace. Thay vào đó, tạo một biểu diễn canonical của Retrieval Context rồi băm hoặc HMAC biểu diễn đó.

Một key có thể có cấu trúc logic như sau:

~~~text
retrieval:v3:
  tenantFingerprint:
  authorizationFingerprint:
  effectiveFilterFingerprint:
  queryFingerprint:
  corpusGeneration:
  embeddingProfile:
  searchProfile:
  rerankerProfile
~~~

Đây chỉ là cách mô tả thành phần. Trong triển khai, nên tạo một canonical payload có thứ tự field và encoding xác định, sau đó tính SHA-256 hoặc HMAC-SHA-256. HMAC phù hợp hơn khi muốn hạn chế khả năng đoán query từ hash trong trường hợp input có entropy thấp. Secret dùng cho HMAC phải được quản lý và luân chuyển; key version cần được thể hiện trong namespace.

Ví dụ Java dưới đây minh họa một model dữ liệu cho cache key. Canonical serializer được tách riêng để bảo đảm thứ tự field, chuẩn hóa filter và biểu diễn số nhất quán.

~~~java
public record RetrievalCacheContext(
    String tenantFingerprint,
    String authorizationFingerprint,
    String effectiveFilterFingerprint,
    String queryFingerprint,
    String corpusGeneration,
    String embeddingProfile,
    String searchProfile,
    String rerankerProfile,
    int keyVersion
) {
}
~~~

Factory có thể chuyển context thành key bằng HMAC. Phần canonical serialization và HMAC secret provider là dependency riêng, tránh tự nối chuỗi tùy tiện trong nhiều service.

~~~java
public final class RetrievalCacheKeyFactory {

    private final CanonicalSerializer serializer;
    private final HmacService hmacService;

    public RetrievalCacheKeyFactory(
            CanonicalSerializer serializer,
            HmacService hmacService) {
        this.serializer = serializer;
        this.hmacService = hmacService;
    }

    public String create(RetrievalCacheContext context) {
        byte[] canonical = serializer.serialize(context);
        String digest = hmacService.sha256(context.keyVersion(), canonical);
        return "retrieval:v" + context.keyVersion() + ":" + digest;
    }
}
~~~

Trong triển khai thực tế, canonical serializer phải bảo đảm:

- Field luôn được ghi theo thứ tự xác định.
- Giá trị null, chuỗi rỗng và field vắng mặt có biểu diễn khác nhau nếu ngữ nghĩa khác nhau.
- Số nguyên, số thực, ngày giờ và Unicode được chuẩn hóa nhất quán.
- Danh sách được sắp xếp chỉ khi thứ tự không ảnh hưởng kết quả.
- Effective filter đã được xây dựng và xác thực ở server.
- Không đưa secret, access token hoặc dữ liệu nhạy cảm trực tiếp vào key.

Không dùng Java object hashCode() làm cache key bền vững. hashCode không phải định dạng serialization ổn định giữa phiên bản ứng dụng hoặc process. Cũng không dùng hash của một map mà thứ tự phần tử phụ thuộc implementation.

## Luồng cache-aside an toàn cho truy xuất

Một luồng cache-aside điển hình có thể thực hiện theo các bước:

1. Xác thực principal và xác định tenant từ security context.
2. Tính phạm vi quyền hiệu lực hoặc authorization fingerprint.
3. Xây effective filter từ ràng buộc bảo mật phía máy chủ và filter nghiệp vụ hợp lệ.
4. Đọc corpus generation và các profile version đang hoạt động.
5. Chuẩn hóa query và tạo RetrievalCacheContext.
6. Tạo cache key từ canonical context.
7. Đọc cache. Nếu có dữ liệu, kiểm tra quyền hiện tại trên các tài liệu trước khi trả kết quả.
8. Nếu cache miss, gọi VectorStore bằng SearchRequest có filter hiệu lực, chuyển kết quả thành DTO cần thiết, xác minh quyền và ghi cache.
9. Trả danh sách kết quả đã được kiểm tra quyền và giới hạn theo topK.

Sơ đồ luồng:

~~~mermaid
flowchart TD
    A[Request truy xuất] --> B[Xác thực principal và tenant]
    B --> C[Tính scope và effective filter]
    C --> D[Đọc corpus generation và search profile]
    D --> E[Tạo canonical context và cache key]
    E --> F{Cache hit?}
    F -- Có --> G[Kiểm tra quyền hiện tại trên từng tài liệu]
    F -- Không --> H[VectorStore search với filter hiệu lực]
    H --> I[Chuyển thành retrieval DTO]
    I --> J[Kiểm tra quyền và lưu cache]
    J --> G
    G --> K[Giới hạn topK và trả kết quả]
~~~

Điểm quan trọng là cache hit vẫn phải đi qua bước kiểm tra quyền. Cache key có scope fingerprint làm giảm khả năng trộn kết quả giữa các scope; việc kiểm tra lại bảo vệ trước thu hồi quyền, thay đổi ACL hoặc lỗi đồng bộ version. Với dữ liệu ít nhạy cảm và hệ thống có cơ chế version hóa ACL mạnh, có thể chọn mức kiểm tra phù hợp, nhưng phải chứng minh được độ trễ đồng bộ và hành vi khi sự kiện bị mất.

### Ví dụ service theo hướng cache-aside

Đoạn mã sau thể hiện cấu trúc xử lý. Các interface như AuthorizationService, RetrievalContextFactory và RetrievalResultCache là abstraction của ứng dụng; chúng cần được triển khai theo mô hình bảo mật và cache backend thực tế.

~~~java
public final class CachedRetrievalService {

    private final AuthorizationService authorizationService;
    private final RetrievalContextFactory contextFactory;
    private final RetrievalResultCache cache;
    private final VectorSearchGateway vectorSearchGateway;

    public CachedRetrievalService(
            AuthorizationService authorizationService,
            RetrievalContextFactory contextFactory,
            RetrievalResultCache cache,
            VectorSearchGateway vectorSearchGateway) {
        this.authorizationService = authorizationService;
        this.contextFactory = contextFactory;
        this.cache = cache;
        this.vectorSearchGateway = vectorSearchGateway;
    }

    public List<RetrievedChunk> search(
            AuthenticatedPrincipal principal,
            RetrievalCommand command) {

        AuthorizedScope scope =
            authorizationService.resolveScope(principal, command);

        RetrievalPlan plan = contextFactory.create(command, scope);

        List<RetrievedChunk> candidates = cache.get(plan.cacheKey())
            .orElseGet(() -> {
                List<RetrievedChunk> found =
                    vectorSearchGateway.search(plan);
                List<RetrievedChunk> authorized = found.stream()
                    .filter(chunk -> authorizationService.canRead(
                        principal, scope, chunk.documentId()))
                    .toList();
                cache.put(plan.cacheKey(), authorized, plan.cacheTtl());
                return authorized;
            });

        // Quyền có thể đã thay đổi kể từ lúc dữ liệu được cache.
        return candidates.stream()
            .filter(chunk -> authorizationService.canRead(
                principal, scope, chunk.documentId()))
            .limit(plan.topK())
            .toList();
    }
}
~~~

Đây là ví dụ kiến trúc, không phải một lớp có thể copy nguyên trạng vào mọi ứng dụng. Trong một số hệ thống, việc lọc quyền sau cache có thể làm danh sách còn ít hơn topK. Khi đó, service có thể truy vấn bổ sung theo cursor hoặc tăng candidateK có giới hạn, nhưng phải giữ nguyên effective filter và kiểm tra quyền cho từng kết quả. Không được bỏ qua kiểm tra quyền để lấp đủ topK.

Nếu cache lưu danh sách đã lọc theo một scope cụ thể, key phải phản ánh scope và filter đó. Nếu cache lưu candidate set rộng hơn để tái sử dụng giữa nhiều người dùng, candidate set không được trả trực tiếp ra ngoài; mỗi request phải áp dụng lại toàn bộ tenant, ACL và filter hiện tại. Cách thứ hai phức tạp hơn và dễ tạo lỗ hổng, vì vậy chỉ nên dùng khi có mô hình kiểm soát rõ ràng.

### Gắn filter với VectorStore

Ở tầng truy xuất, ứng dụng chuyển effective filter thành filter expression mà adapter hỗ trợ. Ví dụ minh họa dưới đây giả định ứng dụng đã xây filter an toàn từ tenant và điều kiện nghiệp vụ đã xác thực.

~~~java
SearchRequest request = SearchRequest.builder()
    .query(plan.query())
    .topK(plan.candidateK())
    .similarityThreshold(plan.similarityThreshold())
    .filterExpression(plan.vectorStoreFilter())
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Tên API và khả năng filter có thể khác giữa các phiên bản Spring AI và từng VectorStore adapter. Hãy kiểm tra adapter đang sử dụng để xác nhận cách truyền Filter.Expression, hỗ trợ metadata, giới hạn topK và thứ tự similarity. Không giả định mọi backend thực thi cùng một tập toán tử hoặc cùng một ngữ nghĩa null.

Filter bảo mật cần được áp dụng ở tầng truy vấn của backend nếu adapter hỗ trợ và đồng thời được xác minh tại service trước khi trả nội dung. Nếu backend không thể thực thi điều kiện ACL cần thiết, ứng dụng phải có chiến lược lấy candidate, lọc quyền và truy vấn bù an toàn. Chỉ lọc sau khi lấy một số ít kết quả có thể khiến người dùng không nhận đủ kết quả hợp lệ; chỉ lọc ở backend mà không kiểm tra ranh giới ứng dụng có thể dựa quá nhiều vào metadata không đáng tin cậy.

## Quản lý cache khi dữ liệu hoặc quyền thay đổi

Cache result là một bản sao có thời hạn của kết quả tìm kiếm. Hệ thống cần quy định sự kiện nào làm bản sao đó mất hiệu lực.

| Sự kiện | Thành phần có thể đổi | Hành động đề xuất |
|---|---|---|
| Thêm tài liệu/chunk | Candidate set, ranking | Tăng corpus generation hoặc invalidation theo partition |
| Sửa nội dung | Embedding, chunk, điểm và thứ hạng | Cập nhật data version; xóa cache liên quan |
| Xóa tài liệu | Nội dung và kết quả | Tombstone/xóa bản ghi, tăng version và loại khỏi cache |
| Sửa metadata/filter field | Tập kết quả | Tăng version hoặc invalidation theo document/partition |
| Thu hồi quyền | Tập tài liệu được phép | Tăng authorization epoch, phát invalidation và recheck khi hit |
| Thêm quyền | Tập kết quả có thể mở rộng | Tăng authorization epoch để không giữ cache thiếu tài liệu |
| Đổi embedding model/index | Không gian vector và kết quả | Đổi embedding profile hoặc corpus generation |
| Đổi topK/threshold/reranker | Danh sách hoặc thứ hạng | Đổi search/reranker profile trong key |

### Version hóa thường dễ kiểm soát hơn xóa từng key

Xóa từng cache key có thể khó vì một tài liệu xuất hiện trong nhiều truy vấn khác nhau, nhiều filter và nhiều scope. Hệ thống có thể không biết hết các key phụ thuộc vào tài liệu đó. Version hóa tạo namespace mới và làm các key cũ không còn được sử dụng.

Ví dụ, một cache key có namespace theo tenant và generation:

~~~text
retrieval:v3:tenant-42:generation-108:<digest>
~~~

Khi ingestion hoàn tất và generation tăng từ 108 lên 109, request mới chỉ đọc namespace generation 109. Các key cũ hết hiệu lực về mặt logic và được xóa vật lý theo TTL hoặc chính sách eviction.

Version hóa cần tránh race condition. Nếu generation được tăng trước khi vector và metadata mới có thể truy vấn, cache miss sẽ gọi VectorStore nhưng vẫn nhận dữ liệu cũ rồi lưu dưới generation mới. Hãy xác định rõ thời điểm commit dữ liệu, thời điểm index sẵn sàng và thời điểm công bố generation. Với quy trình index blue/green, công bố generation cùng alias hoặc routing target sau khi kiểm tra hoàn tất.

### Thu hồi quyền cần ưu tiên tính đúng đắn

Khi ACL bị thu hồi, việc chờ TTL hết hạn có thể khiến người dùng tiếp tục thấy nội dung họ không còn quyền truy cập. Với dữ liệu nhạy cảm, TTL ngắn không phải biện pháp duy nhất.

Một quy trình thu hồi nên:

1. Ghi thay đổi ACL vào nguồn dữ liệu có thẩm quyền.
2. Tăng authorization epoch hoặc version phù hợp.
3. Phát sự kiện invalidation bền vững để xóa các entry liên quan khi có thể.
4. Trên cache hit, kiểm tra quyền hiện tại trước khi trả nội dung.
5. Theo dõi độ trễ từ lúc ACL commit đến lúc mọi thành phần dùng version mới.

Nếu sự kiện invalidation bị trễ hoặc mất, việc kiểm tra quyền hiện tại vẫn ngăn nội dung bị trả cho principal đã mất quyền. Khi quyền mới được cấp, version mới cũng tránh giữ kết quả cũ vốn thiếu các tài liệu mới được phép xem.

### TTL là lớp bảo vệ bổ sung

TTL giúp giới hạn thời gian tồn tại của cache entry và thu hồi dung lượng. Tuy nhiên, TTL không thể thay thế versioning và authorization checks. Một entry có TTL 30 giây vẫn có thể gây lộ dữ liệu trong 29 giây sau khi quyền bị thu hồi nếu hệ thống không kiểm tra quyền khi đọc.

Có thể đặt TTL khác nhau theo loại dữ liệu:

- Query phổ biến trên corpus ổn định có thể có TTL dài hơn.
- Kết quả phụ thuộc metadata thay đổi thường xuyên nên có TTL ngắn.
- Nội dung nhạy cảm hoặc quyền thay đổi nhanh có thể không được cache, hoặc chỉ cache trong phạm vi principal với kiểm tra quyền mỗi lần đọc.
- Kết quả rỗng có thể cache trong thời gian ngắn nếu key đã bao gồm đầy đủ filter, scope và generation.

Thêm jitter ngẫu nhiên nhỏ vào TTL để tránh nhiều key hết hạn cùng lúc. Jitter không thay đổi yêu cầu versioning; nó chỉ phân tán tải khi cache refresh.

## Tránh cache stampede và bảo vệ VectorStore

Khi một key phổ biến hết hạn, nhiều request có thể đồng thời gọi embedding model và VectorStore. Hiện tượng này làm mất lợi ích cache và có thể gây quá tải.

Các kỹ thuật thường dùng:

- **Single-flight theo key:** chỉ một request thực hiện truy xuất; các request còn lại chờ kết quả hoặc đọc cache sau khi được điền.
- **Distributed lock có lease:** dùng khi nhiều instance cần phối hợp; lock phải có thời hạn, token sở hữu và cơ chế xử lý instance chết.
- **TTL jitter:** phân tán thời điểm hết hạn.
- **Refresh ahead:** làm mới trước khi hết hạn đối với key phổ biến, nhưng phải dùng context/version hiện hành.
- **Giới hạn tải:** semaphore, bulkhead hoặc rate limit cho luồng cache miss.
- **Negative caching có giới hạn:** cache kết quả rỗng ngắn hạn để tránh lặp truy vấn vô ích, nhưng không cache lỗi kỹ thuật như timeout hoặc lỗi kết nối như thể đó là kết quả rỗng.

Stale-while-revalidate có thể hữu ích cho dữ liệu ít thay đổi, nhưng phải đánh giá riêng rủi ro bảo mật. Không phục vụ stale result sau khi authorization epoch hoặc corpus generation đã đổi. Nếu không thể xác nhận version hiện hành, hãy coi entry là miss.

Lock key cũng phải có cùng phạm vi cô lập tenant và request context cần thiết. Một distributed lock chỉ dựa vào query có thể khiến các request của tenant khác chờ nhau; nghiêm trọng hơn, nếu kết quả chia sẻ sai scope, lock không sửa được lỗi bảo mật của cache key.

## Bảo vệ nội dung và metadata trong cache

Retrieval result có thể chứa nguyên văn chunk, tên tài liệu, đường dẫn, owner, nhãn phân loại hoặc thông tin cá nhân. Vì vậy, cache backend là một nơi lưu trữ dữ liệu ứng dụng và cần được bảo vệ tương đương với VectorStore.

Một số nguyên tắc:

- Chỉ lưu các trường cần cho bước tiếp theo; không serialize toàn bộ object hoặc credential.
- Không ghi query, nội dung chunk, filter nhạy cảm hoặc cache key đầy đủ vào log.
- Dùng TLS cho kết nối đến Redis hoặc cache service, xác thực riêng cho ứng dụng và quyền truy cập tối thiểu.
- Giới hạn network access, namespace và key prefix theo môi trường/tenant nếu kiến trúc yêu cầu.
- Đặt TTL và chính sách eviction; theo dõi memory usage và kích thước entry.
- Không dùng Java native serialization cho object không tin cậy. Ưu tiên DTO và serializer có schema rõ ràng.
- Mã hóa dữ liệu khi lưu nếu yêu cầu bảo vệ dữ liệu của hệ thống đòi hỏi; quản lý khóa và rotation riêng.
- Có quy trình xóa cache khi người dùng yêu cầu xóa dữ liệu hoặc khi retention policy hết hạn.

Không lưu access token, API key hoặc đối tượng security context vào cache retrieval. Lưu principal ID hoặc fingerprint đã được thiết kế cho mục đích định danh cache, và chỉ khi cần thiết.

Nếu dùng cache dùng chung cho nhiều tenant, phân vùng bằng key namespace và kiểm soát quyền trên cache backend. Prefix không phải ranh giới bảo mật duy nhất: service vẫn phải tạo key từ tenant đã xác thực và không cho client chọn namespace tùy ý.

## Chọn chiến lược lưu kết quả

Cache có thể lưu toàn bộ danh sách kết quả hoặc chỉ lưu tham chiếu đến tài liệu.

| Kiểu lưu | Ưu điểm | Hạn chế |
|---|---|---|
| Lưu toàn bộ chunk và metadata cần dùng | Cache hit nhanh, ít đọc lại VectorStore | Dữ liệu nhạy cảm tồn tại thêm một bản sao; cần invalidation chặt |
| Lưu document/chunk ID và version | Payload nhỏ hơn; có thể đọc nội dung mới từ nguồn chính | Cache hit vẫn cần đọc backend và xác minh version |
| Lưu candidate IDs cùng score | Giữ thứ hạng ứng viên; có thể áp dụng quyền hiện tại | Cần hydrate nội dung và xử lý khi document đã xóa |
| Lưu kết quả rerank cuối | Tiết kiệm chi phí reranker | Phải gắn chặt với query, candidate set, model và config |

Với tài liệu nhạy cảm, lưu ID và version thường giúp giảm số bản sao nội dung. Tuy nhiên, nếu hydrate theo ID mà không kiểm tra quyền và version, hệ thống vẫn có thể trả dữ liệu cũ hoặc sai quyền. Cache toàn bộ chunk chỉ phù hợp khi có kiểm soát retention, invalidation và authorization rõ ràng.

Đừng lưu một danh sách topK rồi dùng nó cho request có topK lớn hơn. Nếu muốn lưu candidate set rộng hơn, phải xác định candidateK tối đa, metric, filter và reranker. Sau đó kiểm thử rằng việc cắt danh sách cho từng topK cho kết quả tương đương với truy vấn trực tiếp trong giới hạn đã cam kết.

## Kiểm thử cache key và hành vi bảo mật

Các test quan trọng cần chứng minh rằng hai request chỉ dùng chung cache khi ngữ cảnh thực sự tương đương.

| Tình huống | Kỳ vọng |
|---|---|
| Cùng tenant, principal/scope, query, filter, generation và profile | Có thể cache hit |
| Khác tenant | Cache miss, không trả kết quả tenant khác |
| Cùng role nhưng khác user có ACL riêng | Không dùng chung nếu effective scope khác |
| Khác effective filter | Cache miss |
| Client gửi filter giống nhau nhưng server thêm ACL khác | Cache key khác |
| Authorization epoch thay đổi | Cache key khác và quyền được kiểm tra lại |
| Corpus generation thay đổi | Cache key khác |
| Embedding profile hoặc reranker version thay đổi | Cache key khác |
| topK hoặc threshold thay đổi | Cache key khác nếu ảnh hưởng kết quả |
| Một tài liệu bị xóa hoặc thu hồi quyền | Không còn được trả từ cache |
| Cache backend timeout | Có fallback hoặc lỗi theo chính sách; không coi là kết quả rỗng |
| Hai request đồng thời cache miss | Chỉ số lần gọi backend nằm trong giới hạn thiết kế |

### Ví dụ unit test cho key isolation

Ví dụ sau tập trung vào nguyên tắc: mỗi trường có khả năng làm thay đổi kết quả phải ảnh hưởng đến digest. Canonical serializer và HMAC service được giả lập để test factory; trong integration test cần kiểm tra thêm serializer thực.

~~~java
class RetrievalCacheKeyFactoryTest {

    @Test
    void differentAuthorizationScopeProducesDifferentKey() {
        RetrievalCacheContext first = context(
            "tenant-A", "scope-user-1", "filter-7",
            "query-abc", "generation-12", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        RetrievalCacheContext second = context(
            "tenant-A", "scope-user-2", "filter-7",
            "query-abc", "generation-12", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        assertNotEquals(keyFactory.create(first), keyFactory.create(second));
    }

    @Test
    void differentCorpusGenerationProducesDifferentKey() {
        RetrievalCacheContext first = context(
            "tenant-A", "scope-1", "filter-7",
            "query-abc", "generation-12", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        RetrievalCacheContext second = context(
            "tenant-A", "scope-1", "filter-7",
            "query-abc", "generation-13", "embed-v2",
            "search-top5", "reranker-v1", 3
        );

        assertNotEquals(keyFactory.create(first), keyFactory.create(second));
    }
}
~~~

Đây là đoạn test minh họa; helper context và keyFactory được khởi tạo trong fixture của test. Nên bổ sung test tương tự cho tenant, filter, query, embedding profile, search profile, reranker profile và key version.

### Integration test cho thu hồi quyền

Một kịch bản integration test hữu ích:

1. Tạo tenant A và hai principal A1, A2.
2. Tạo tài liệu D1 thuộc tenant A và cấp quyền đọc cho A1.
3. Gửi query bằng A1, xác minh VectorStore được gọi và kết quả được cache.
4. Thu hồi quyền đọc D1 của A1, cập nhật ACL/authorization epoch.
5. Gửi lại cùng query bằng A1.
6. Xác minh cache key mới hoặc bước reauthorization loại D1 khỏi kết quả.
7. Gửi query bằng principal thuộc tenant B và xác minh không thể đọc D1.
8. Kiểm tra log/trace không chứa nội dung D1 hoặc query nhạy cảm.

Test này cần kiểm tra cả cache hit path và cache miss path. Chỉ test miss path sẽ bỏ sót lỗi thường gặp nhất: dữ liệu được trả trực tiếp từ cache mà không kiểm tra quyền hiện tại.

## Quan sát hiệu quả và lỗi cache

Một cache có tỷ lệ hit cao chưa chắc đang hoạt động đúng. Cần quan sát cả hiệu năng, tính mới của dữ liệu và ranh giới bảo mật.

Các metric có ích:

- Cache hit, miss, bypass và eviction theo cache namespace hoặc loại truy vấn.
- Latency p50/p95/p99 của cache read, VectorStore search và toàn bộ retrieval.
- Số lần gọi EmbeddingModel và VectorStore tránh được nhờ cache.
- Số lần cache entry bị loại vì generation hoặc authorization epoch không khớp.
- Số kết quả bị loại sau khi kiểm tra quyền trên cache hit.
- Cache stampede, lock wait, lock timeout và số lần refresh đồng thời.
- Kích thước entry, memory usage, eviction pressure và lỗi backend.
- Độ trễ từ lúc tài liệu/ACL thay đổi đến khi version mới được dùng.

Tránh gắn tenant ID, user ID, query hoặc document ID làm label metric có cardinality cao. Dùng nhãn giới hạn như cache name, result status, adapter type hoặc search profile. ID chi tiết có thể được ghi vào audit log đã kiểm soát nếu cần điều tra, nhưng phải tránh lưu nội dung truy vấn và chunk.

Log nên ghi correlation ID, cache hit/miss, version/profile đã dùng và thời gian xử lý. Không log raw key nếu digest có thể liên kết tới dữ liệu nhạy cảm; cũng không log secret HMAC. Khi cần debug, log fingerprint rút gọn có chính sách retention và quyền đọc rõ ràng.

## Quy trình triển khai trong ứng dụng Spring AI

Có thể áp dụng theo các bước sau:

1. Xác định cache đang nằm trước hay sau VectorStore, và liệu reranker có nằm trong pipeline.
2. Liệt kê các tham số làm thay đổi kết quả: tenant, ACL, effective filter, query, generation, embedding profile, search profile và reranker.
3. Tạo context truy xuất từ dữ liệu đã xác thực ở server.
4. Chuẩn hóa filter thành cấu trúc có kiểu; tạo fingerprint ổn định.
5. Tạo cache key từ canonical payload bằng hash/HMAC; version hóa schema key.
6. Xây cache-aside service và bảo đảm cache hit vẫn kiểm tra quyền hiện tại.
7. Xác định TTL, invalidation, generation publication và xử lý sự kiện lỗi.
8. Giới hạn cache miss đồng thời để bảo vệ EmbeddingModel và VectorStore.
9. Viết unit test cho key isolation và integration test cho ACL, data update, deletion, index switch.
10. Theo dõi hit rate cùng latency, invalidation lag, stale result và các kết quả bị loại vì quyền.

Không nên bật cache result cho toàn bộ endpoint ngay khi mới thêm Redis hoặc Spring Cache. Trước tiên hãy chọn một luồng có filter và quyền rõ ràng, xác định chính xác ngữ cảnh cache, rồi kiểm tra các kịch bản thay đổi dữ liệu và ACL. Sau khi có số đo, mở rộng theo từng loại truy vấn.

## Những lỗi thiết kế thường gặp

**Chỉ dùng query làm key.** Cùng câu hỏi có thể thuộc tenant, user, filter hoặc data generation khác. Đây là lỗi có thể dẫn đến trả sai kết quả và lộ dữ liệu.

**Dùng role name thay cho quyền hiệu lực.** Role không phản ánh đầy đủ membership, ownership, document ACL và quyền chia sẻ. Hãy dùng principal hoặc scope fingerprint có version.

**Tin filter do client gửi.** Client có thể bỏ filter tenant hoặc tự thêm điều kiện nhằm đọc dữ liệu khác. Server phải xây effective filter từ context tin cậy và đưa fingerprint của filter đó vào key.

**Chỉ dựa vào TTL để thu hồi quyền.** TTL giới hạn thời gian tồn tại nhưng không bảo đảm quyền bị thu hồi có hiệu lực ngay. Tăng authorization epoch và recheck quyền trước khi trả cache.

**Quên corpus generation.** Cache có thể trả chunk đã xóa hoặc thứ hạng cũ sau ingestion/reindex. Version dữ liệu phải gắn với key và được công bố đúng thời điểm.

**Không đưa topK hoặc reranker vào search profile.** Cache của cấu hình cũ có thể trả số lượng hoặc thứ tự kết quả sai. Fingerprint cấu hình phải đại diện cho toàn bộ pipeline có ảnh hưởng.

**Cache lỗi như kết quả rỗng.** Timeout, circuit breaker hoặc lỗi kết nối không có nghĩa là không tìm thấy tài liệu. Chỉ cache kết quả nghiệp vụ hợp lệ; phân biệt empty result với retrieval failure.

**Lọc quyền sau khi đã trả một phần kết quả.** Không stream hoặc gửi nội dung trước khi kiểm tra quyền cho toàn bộ phần dữ liệu sắp trả. Với dữ liệu nhạy cảm, kiểm tra quyền phải hoàn tất trước khi serialize response.

**Dùng cache chung nhưng bỏ qua tenant namespace.** HMAC query không tự tạo ranh giới tenant. Tenant và scope vẫn phải là thành phần của context.

**Không kiểm tra serializer ổn định.** Nếu thứ tự map hoặc cách biểu diễn số thay đổi giữa các phiên bản, key có thể thay đổi ngoài dự kiến hoặc hai context khác nhau bị trùng. Canonical serialization cần có test riêng và key schema version.

## Checklist trước khi đưa cache truy xuất vào production

- [ ] Tenant được lấy từ danh tính đã xác thực.
- [ ] Effective filter bao gồm ràng buộc bảo mật do server áp dụng.
- [ ] Cache key có principal hoặc authorization scope fingerprint và version.
- [ ] Query, filter, corpus generation, embedding/search/reranker profile đều được phản ánh khi chúng ảnh hưởng kết quả.
- [ ] Canonical serialization ổn định; key dùng hash/HMAC thay cho raw query.
- [ ] Cache hit vẫn xác minh quyền hiện tại trước khi trả nội dung.
- [ ] ACL revoke, document update/delete và index switch có cơ chế version/invalidation.
- [ ] TTL và eviction được chọn theo độ nhạy dữ liệu và mức thay đổi.
- [ ] Cache miss đồng thời được giới hạn; lỗi cache được xử lý khác với kết quả rỗng.
- [ ] Cache DTO chỉ chứa trường cần thiết và được bảo vệ khi truyền/lưu.
- [ ] Unit test chứng minh key isolation; integration test chứng minh không rò dữ liệu qua cache hit.
- [ ] Metrics theo dõi latency, hit/miss, invalidation lag và kết quả bị loại vì quyền mà không tạo cardinality cao.

## Kết luận

Cache kết quả truy xuất chỉ an toàn khi cache key đại diện cho đầy đủ ngữ cảnh làm thay đổi kết quả. Tenant, quyền hiệu lực, effective filter, query, phiên bản corpus/index và cấu hình retrieval cần được chuẩn hóa thành một context có thể kiểm tra và version hóa. Cache hit vẫn phải tôn trọng quyền hiện tại; thay đổi ACL, tài liệu và index phải làm cache cũ mất hiệu lực theo cơ chế có thể quan sát. Khi thiết kế đúng các ranh giới này, cache giúp giảm độ trễ và tải cho EmbeddingModel, VectorStore mà vẫn giữ kết quả phù hợp với dữ liệu và người đang truy cập.

