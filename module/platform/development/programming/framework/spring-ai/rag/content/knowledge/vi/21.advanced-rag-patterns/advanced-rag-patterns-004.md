# Định tuyến câu hỏi tới nguồn dữ liệu phù hợp

## Vì sao RAG cần định tuyến nguồn dữ liệu?

Một ứng dụng Retrieval-Augmented Generation (RAG) có thể truy cập nhiều loại nguồn: kho vector chứa tài liệu, chỉ mục tìm kiếm từ khóa, cơ sở dữ liệu nghiệp vụ, kho mã nguồn hoặc API nội bộ. Mỗi nguồn phù hợp với một kiểu câu hỏi và có cách truy xuất, yêu cầu quyền truy cập, độ mới dữ liệu và chi phí khác nhau.

Nếu mọi câu hỏi đều được gửi đến cùng một vector store, hệ thống có thể tìm được đoạn văn gần về ngữ nghĩa nhưng không trả lời được yêu cầu. Câu hỏi “Đơn hàng 8472 đang ở trạng thái nào?” cần dữ liệu giao dịch mới nhất từ hệ thống đơn hàng; một tài liệu hướng dẫn về vòng đời đơn hàng không thể thay thế bản ghi giao dịch. Ngược lại, câu hỏi “Quy trình hủy đơn hàng gồm những bước nào?” cần tài liệu chính sách hoặc hướng dẫn, không nhất thiết cần truy vấn từng bản ghi đơn hàng.

**Định tuyến câu hỏi (query routing)** là bước xác định nguồn hoặc nhóm nguồn phù hợp trước khi thực hiện retrieval. Router xem xét ý định, thực thể, loại dữ liệu cần trả lời và phạm vi quyền của người dùng, sau đó chuyển truy vấn đến adapter tương ứng.

Trong module **SPRING_AI_RAG**, định tuyến là một mẫu RAG nâng cao giúp kết hợp nhiều nguồn dữ liệu. Nó ảnh hưởng đến khả năng tìm đúng bằng chứng, độ mới của thông tin, citation, quyền truy cập, độ trễ và chi phí. Router tốt cần chọn đúng nguồn theo ý định và chính sách; nó không thay thế retrieval, reranking hoặc kiểm soát quyền ở tầng dữ liệu.

## Phân biệt định tuyến, truy xuất và phân quyền

Ba trách nhiệm này liên quan nhưng không thể thay thế nhau:

- **Định tuyến:** chọn nguồn nào có khả năng trả lời câu hỏi, ví dụ tài liệu chính sách, API reference hay dữ liệu đơn hàng.
- **Truy xuất:** thực hiện tìm kiếm trong nguồn đã chọn và trả về các Document hoặc bản ghi phù hợp.
- **Phân quyền:** xác định người dùng được phép truy cập nguồn và dữ liệu nào. Quyền phải được kiểm tra độc lập với quyết định định tuyến.

Ví dụ, router nhận câu hỏi về thông tin hợp đồng và đề xuất nguồn `CONTRACT_RECORDS`. Điều đó không có nghĩa người dùng được phép xem mọi hợp đồng. Adapter nguồn phải áp dụng tenant, quyền sở hữu, vai trò hoặc phạm vi dữ liệu được cấp trước khi trả nội dung.

Không để mô hình ngôn ngữ quyết định quyền. Một route proposal do model tạo ra chỉ là gợi ý về nguồn; server phải kiểm tra nó với allowlist và authorization policy. Nếu người dùng không có quyền truy cập nguồn cần thiết, không được bỏ filter hoặc chuyển sang truy vấn rộng hơn để cố trả lời.

## Các loại nguồn và câu hỏi phù hợp

| Nguồn | Câu hỏi phù hợp | Cách truy xuất thường dùng |
|---|---|---|
| Tài liệu chính sách, hướng dẫn | “Quy trình phê duyệt truy cập gồm bước nào?” | Vector search hoặc hybrid search |
| API reference, mã nguồn | “Method `refreshToken` nhận tham số gì?” | Keyword/BM25, symbol search, kết hợp vector |
| Cơ sở dữ liệu nghiệp vụ | “Đơn hàng 8472 đang ở trạng thái nào?” | Query qua repository/service có kiểm soát |
| Kho tri thức vận hành | “Sự cố timeout dịch vụ X cần xử lý ra sao?” | Vector search theo tài liệu vận hành |
| Dữ liệu quan hệ hoặc đồ thị | “Dịch vụ nào phụ thuộc vào hệ thống thanh toán?” | Truy vấn quan hệ/graph theo schema cho phép |
| API nội bộ | “Tỷ giá hoặc tồn kho hiện tại là bao nhiêu?” | Connector/API đã đăng ký và xác thực |

Không phải mọi nguồn đều cần trả về cùng kiểu dữ liệu ban đầu. Database có thể trả một DTO nghiệp vụ; API trả JSON; search index trả Document. Ứng dụng có thể chuyển các kết quả phù hợp thành một dạng evidence thống nhất để đưa vào bước tổng hợp, nhưng phải giữ provenance, thời điểm truy xuất và kiểu dữ liệu gốc cần thiết.

Chọn nguồn theo tính chất câu hỏi:

- Câu hỏi về **quy tắc hoặc giải thích** thường cần tài liệu có thẩm quyền.
- Câu hỏi về **trạng thái hiện tại** cần nguồn dữ liệu cập nhật và có tính nhất quán phù hợp.
- Câu hỏi về **tên symbol, mã lỗi hoặc chuỗi chính xác** thường cần tìm kiếm từ khóa.
- Câu hỏi **nhiều khía cạnh** có thể cần truy xuất nhiều nguồn rồi tổng hợp.
- Câu hỏi **mơ hồ** có thể cần hỏi lại trước khi truy vấn hoặc dùng một route an toàn có phạm vi hẹp.

## Pipeline định tuyến nhiều nguồn

Một pipeline cơ bản gồm các bước:

1. Xác thực người dùng và tạo retrieval scope từ security context.
2. Phân tích câu hỏi để nhận diện ý định, thực thể và loại thông tin cần lấy.
3. Tạo route proposal từ quy tắc, classifier hoặc LLM.
4. Kiểm tra nguồn được đề xuất với source registry và quyền của người dùng.
5. Chọn chế độ truy xuất: một nguồn, nhiều nguồn song song, truy xuất tuần tự hoặc tách câu hỏi thành truy vấn con.
6. Gọi adapter của nguồn với query và scope đã được xác minh.
7. Chuẩn hóa kết quả, giữ metadata nguồn, hợp nhất và rerank nếu cần.
8. Tạo context và sinh câu trả lời có citation.

~~~mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> A[Xác thực và tạo retrieval scope]
    A --> I[Phân tích ý định và thực thể]
    I --> R[Route proposal]
    R --> P[Kiểm tra source registry và policy]
    P --> M{Chế độ truy xuất}
    M -->|Một nguồn| S1[Source adapter]
    M -->|Nhiều nguồn| S2[Adapters song song]
    M -->|Truy vấn phức hợp| S3[Query decomposition]
    S1 --> N[Chuẩn hóa evidence]
    S2 --> N
    S3 --> N
    N --> J[Merge, deduplicate và rerank]
    J --> C[Context và citation mapping]
    C --> G[ChatModel]
    G --> O[Câu trả lời]
~~~

Router không nhất thiết phải là một lần gọi LLM. Với các ý định rõ ràng và quy tắc ổn định, định tuyến bằng rule có thể nhanh, dễ kiểm thử và ít tốn chi phí hơn. LLM hữu ích khi câu hỏi tự nhiên có nhiều cách diễn đạt hoặc cần phân tích ngữ cảnh, nhưng kết quả của nó phải được xác thực trước khi thực thi.

## Source registry mô tả năng lực của từng nguồn

Không nên rải các điều kiện chọn nguồn khắp controller hoặc service. Một source registry giúp mô tả nguồn nào tồn tại, hỗ trợ loại truy vấn nào và có những giới hạn gì.

Một descriptor có thể gồm:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| Source ID | `POLICY_KNOWLEDGE` | Định danh ổn định trong ứng dụng |
| Data type | `DOCUMENT`, `TRANSACTION`, `CODE` | Loại dữ liệu |
| Supported intents | `EXPLAIN_POLICY`, `LOOKUP_STATUS` | Ý định có thể xử lý |
| Search modes | `VECTOR`, `KEYWORD`, `SQL` | Cách truy xuất |
| Freshness | realtime, hourly, daily | Độ mới dự kiến |
| Authority | approved, reference, user-generated | Mức độ tin cậy nguồn |
| Access policy | tenant-scoped, owner-scoped | Cách kiểm soát quyền |
| Cost/latency tier | low, medium, high | Thông tin phục vụ lựa chọn |
| Availability | enabled/disabled | Trạng thái được phép sử dụng |

Source registry là cấu hình phía server. Không để LLM tạo tên endpoint hoặc tên database tùy ý. Model chỉ chọn từ danh sách Source ID đã khai báo; server kiểm tra ID đó tồn tại, đang được bật và được phép dùng trong request.

Một registry có thể được biểu diễn bằng enum và cấu hình:

~~~java
public enum SourceId {
    POLICY_KNOWLEDGE,
    API_REFERENCE,
    OPERATIONS_GUIDES,
    ORDER_RECORDS,
    SERVICE_CATALOG
}

public enum QueryIntent {
    EXPLAIN_POLICY,
    LOOKUP_API,
    LOOKUP_OPERATION,
    LOOKUP_TRANSACTION,
    EXPLAIN_DEPENDENCY,
    MULTI_PART
}

public record SourceDescriptor(
        SourceId id,
        java.util.Set<QueryIntent> supportedIntents,
        String dataType,
        String freshness,
        boolean enabled) {
}
~~~

Các kiểu này do ứng dụng định nghĩa. Với hệ thống lớn, descriptor có thể được nạp từ cấu hình có kiểm soát và được validate khi khởi động. Nếu một nguồn bị tắt hoặc chưa cấu hình, router phải loại nó khỏi tập ứng viên thay vì gọi một endpoint không tồn tại.

## Phân tích câu hỏi để chọn nguồn

Một route decision thường cần biết:

- **Ý định:** người dùng muốn giải thích chính sách, tra trạng thái, tìm symbol hay so sánh?
- **Thực thể:** mã đơn hàng, tên dịch vụ, API, phiên bản hoặc loại tài liệu.
- **Kiểu dữ liệu cần thiết:** văn bản, bản ghi có cấu trúc, quan hệ hoặc dữ liệu thời gian thực.
- **Phạm vi:** tenant, dự án, môi trường, khoảng thời gian và quyền đã xác thực.
- **Số nguồn:** một nguồn có đủ hay cần kết hợp nhiều nguồn?
- **Yêu cầu mới nhất:** có cần dữ liệu realtime hoặc phiên bản đang hiệu lực không?

Có thể bắt đầu bằng quy tắc đơn giản:

| Dấu hiệu trong câu hỏi | Route đề xuất | Lý do |
|---|---|---|
| “quy trình”, “chính sách”, “điều kiện” | `POLICY_KNOWLEDGE` | Cần tài liệu giải thích có thẩm quyền |
| Tên method, class, endpoint, mã lỗi | `API_REFERENCE` | Cần tìm identifier chính xác |
| “đơn hàng”, “giao dịch”, “trạng thái hiện tại” kèm ID | `ORDER_RECORDS` | Cần dữ liệu nghiệp vụ cập nhật |
| “sự cố”, “runbook”, “khắc phục” | `OPERATIONS_GUIDES` | Cần hướng dẫn vận hành |
| “dịch vụ nào phụ thuộc vào…” | `SERVICE_CATALOG` | Cần quan hệ giữa các thành phần |
| Kết hợp trạng thái thực tế và quy trình | Nhiều nguồn | Cần dữ liệu giao dịch và tài liệu chính sách |

Quy tắc từ khóa chỉ là điểm bắt đầu. Ví dụ, từ “đơn hàng” có thể xuất hiện trong câu hỏi về quy trình hủy đơn và không nhất thiết cần truy cập bản ghi đơn hàng. Cần phân tích ý định và ngữ cảnh, không chỉ match từ khóa.

## Kết hợp rule-based routing và LLM routing

### Rule-based routing

Rule-based routing phù hợp khi miền nghiệp vụ có quy tắc rõ, identifier có cấu trúc hoặc yêu cầu về độ trễ nghiêm ngặt. Ví dụ, một mã đơn hàng hợp lệ kết hợp ý định “tra trạng thái” có thể route trực tiếp đến order service. Quy tắc có thể chạy trước để loại các nguồn không liên quan và giảm số lựa chọn cho classifier.

Ưu điểm là dễ giải thích, ít tốn chi phí và có kết quả ổn định. Hạn chế là khó bao quát cách diễn đạt tự nhiên, câu hỏi đa ý hoặc các trường hợp chưa được quy tắc dự liệu.

### LLM-based routing

LLM có thể phân loại ý định và đề xuất source ID từ câu hỏi. Đầu ra nên có schema giới hạn, không cho model tạo endpoint hoặc câu SQL tự do.

Ví dụ kiểu kết quả:

~~~java
import java.util.List;

public record RouteProposal(
        QueryIntent intent,
        List<SourceId> candidateSources,
        boolean requiresClarification,
        String clarificationQuestion) {
}
~~~

Một lời gọi ChatClient có thể yêu cầu kết quả có cấu trúc:

~~~java
RouteProposal proposal = routingChatClient.prompt()
        .system("""
            Phân loại ý định và chọn nguồn từ danh sách được cung cấp.
            Chỉ chọn Source ID hợp lệ.
            Không quyết định quyền truy cập của người dùng.
            Nếu thiếu thực thể bắt buộc, đánh dấu cần làm rõ.
            Không tạo SQL, URL hoặc endpoint.
            """)
        .user(user -> user.text("""
            Nguồn được phép xem xét:
            {sourceCatalog}

            Câu hỏi:
            {question}
            """)
            .param("sourceCatalog", sourceCatalogDescription)
            .param("question", question))
        .call()
        .entity(RouteProposal.class);
~~~

Ví dụ giả định model và provider adapter hỗ trợ structured output để ánh xạ sang record. Cần xác minh cấu hình converter và API theo phiên bản Spring AI đang dùng. Dù output parse thành công, server vẫn phải kiểm tra enum, source ID, ý định, trạng thái nguồn và authorization.

Không nên coi `requiresClarification=false` do model trả về là quyết định cuối. Server có thể buộc hỏi lại khi thiếu mã định danh, nguồn không sẵn sàng hoặc nhiều cách hiểu có rủi ro khác nhau.

### Kết hợp hai cách

Một chiến lược thực tế là:

1. Dùng rule để nhận diện các trường hợp xác định rõ như mã đơn hàng, mã ticket hoặc tên API.
2. Nếu rule không đủ, dùng LLM để phân loại ý định và đề xuất một số nguồn trong registry.
3. Kiểm tra đề xuất với policy và khả năng nguồn.
4. Nếu route vẫn mơ hồ, hỏi người dùng làm rõ hoặc dùng một nhóm nguồn an toàn đã định nghĩa.

Cách này giảm số lần gọi LLM, đồng thời vẫn xử lý được ngôn ngữ tự nhiên đa dạng. Không dùng confidence tự khai báo của LLM như xác suất đã hiệu chỉnh. Nếu cần threshold, hãy hiệu chỉnh trên tập đánh giá route có nhãn và theo dõi tỷ lệ route sai.

## Thiết kế interface cho các nguồn dữ liệu

Mỗi nguồn nên được đóng gói sau một adapter có hợp đồng chung. Ví dụ, ứng dụng có thể định nghĩa interface riêng trả về Document của Spring AI để pipeline phía sau chuẩn hóa context.

~~~java
import java.util.List;
import org.springframework.ai.document.Document;

public interface KnowledgeSource {

    SourceId id();

    List<Document> search(
            String query,
            RetrievalScope scope,
            int limit);
}
~~~

`RetrievalScope` là đối tượng nội bộ được tạo từ danh tính đã xác thực:

~~~java
import java.util.Set;

public record RetrievalScope(
        String tenantId,
        String subjectId,
        Set<SourceId> permittedSources) {
}
~~~

Adapter của vector store có thể sử dụng Spring AI `VectorStore`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class PolicyVectorSource implements KnowledgeSource {

    private final VectorStore vectorStore;
    private final SearchRequestFactory requestFactory;

    public PolicyVectorSource(
            VectorStore vectorStore,
            SearchRequestFactory requestFactory) {
        this.vectorStore = vectorStore;
        this.requestFactory = requestFactory;
    }

    @Override
    public SourceId id() {
        return SourceId.POLICY_KNOWLEDGE;
    }

    @Override
    public List<Document> search(
            String query,
            RetrievalScope scope,
            int limit) {

        SearchRequest request =
                requestFactory.create(query, limit, scope);

        return vectorStore.similaritySearch(request);
    }
}
~~~

`SearchRequestFactory` là thành phần do ứng dụng định nghĩa. Nó tạo request và áp dụng filter metadata từ `scope` theo API được vector store adapter hỗ trợ. Không bỏ filter tenant hoặc quyền nếu factory không thể tạo biểu thức hợp lệ; khi đó request phải thất bại an toàn.

Một nguồn dữ liệu quan hệ có thể dùng repository hoặc service nghiệp vụ đã có:

~~~java
public class OrderRecordSource implements KnowledgeSource {

    private final OrderQueryService orderQueryService;
    private final OrderDocumentMapper documentMapper;

    @Override
    public SourceId id() {
        return SourceId.ORDER_RECORDS;
    }

    @Override
    public List<Document> search(
            String query,
            RetrievalScope scope,
            int limit) {

        OrderLookup lookup = orderQueryService.parseLookup(query);
        var records = orderQueryService.findVisibleOrders(
                lookup,
                scope.tenantId(),
                scope.subjectId(),
                limit);

        return documentMapper.toDocuments(records);
    }
}
~~~

Các kiểu `OrderQueryService`, `OrderLookup` và `OrderDocumentMapper` thuộc ứng dụng. Ví dụ thể hiện nguyên tắc quan trọng: nguồn nghiệp vụ phải truy vấn qua service/repository có kiểm soát quyền và tham số hóa. Không chuyển câu hỏi tự do của người dùng thành SQL tùy ý do LLM tạo rồi thực thi trực tiếp.

Nguồn API nội bộ cũng cần adapter riêng, endpoint allowlist, xác thực service-to-service, timeout và giới hạn response. Không cho model tự tạo URL để server gọi vì điều đó có thể mở ra rủi ro truy cập mạng nội bộ ngoài ý muốn.

## Thực thi route: một nguồn, nhiều nguồn hoặc theo thứ tự

### Single-source routing

Dùng khi một nguồn có thẩm quyền và đủ dữ liệu. Ví dụ, câu hỏi về trạng thái đơn hàng có mã định danh rõ ràng nên được gửi đến order service. Truy vấn một nguồn giảm độ trễ, chi phí và khả năng nhận các nguồn mâu thuẫn.

### Parallel multi-source routing

Dùng khi câu hỏi cần bằng chứng từ nhiều nguồn độc lập. Ví dụ “Đơn hàng đã giao chưa và chính sách hoàn tiền áp dụng thế nào?” cần trạng thái đơn hàng cùng tài liệu chính sách hoàn tiền. Có thể gọi hai adapter song song trong giới hạn concurrency, sau đó chuẩn hóa và hợp nhất kết quả.

### Sequential/cascade routing

Dùng khi có một nguồn ưu tiên và chỉ cần thử nguồn dự phòng khi kết quả không đủ. Ví dụ tìm chính xác API trong code index trước; nếu không có, thử API reference đã xuất bản. Cần định nghĩa rõ điều kiện chuyển bước như no results, confidence thấp hoặc nguồn unavailable.

### Query decomposition

Dùng khi câu hỏi có nhiều phần cần nguồn hoặc cách truy xuất khác nhau. Ví dụ “Dịch vụ thanh toán đang dùng phiên bản nào và phiên bản đó có yêu cầu TLS tối thiểu gì?” có thể tách thành truy vấn tra cấu hình dịch vụ và truy vấn tìm tài liệu yêu cầu TLS. Sau đó hệ thống tổng hợp hai tập bằng chứng.

Không tách mọi câu hỏi thành nhiều truy vấn. Decomposition làm tăng số lần truy xuất và có thể tạo các phần không cần thiết. Chỉ dùng khi các thành phần câu hỏi thực sự độc lập hoặc cần loại nguồn khác nhau.

## Orchestrator định tuyến và thực hiện retrieval

Một orchestrator nhận route proposal, kiểm tra quyền, tìm adapter và điều phối truy xuất. Đoạn mã sau minh họa single-source và multi-source theo cách tuần tự để dễ theo dõi:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class RoutedRetrievalService {

    private final RouteClassifier routeClassifier;
    private final RoutingPolicy routingPolicy;
    private final Map<SourceId, KnowledgeSource> sources;
    private final EvidenceMerger evidenceMerger;

    public RoutedRetrievalService(
            RouteClassifier routeClassifier,
            RoutingPolicy routingPolicy,
            Map<SourceId, KnowledgeSource> sources,
            EvidenceMerger evidenceMerger) {
        this.routeClassifier = routeClassifier;
        this.routingPolicy = routingPolicy;
        this.sources = Map.copyOf(sources);
        this.evidenceMerger = evidenceMerger;
    }

    public List<Document> retrieve(
            String question,
            RetrievalScope scope) {

        RouteProposal proposal = routeClassifier.classify(question);

        if (proposal.requiresClarification()) {
            throw new ClarificationRequiredException(
                    proposal.clarificationQuestion());
        }

        List<SourceId> selected =
                routingPolicy.authorizeAndSelect(
                        proposal.candidateSources(), scope);

        if (selected.isEmpty()) {
            throw new NoPermittedSourceException();
        }

        List<Document> results = new ArrayList<>();

        for (SourceId sourceId : selected) {
            KnowledgeSource source = sources.get(sourceId);

            if (source == null) {
                throw new IllegalStateException(
                        "Source chưa được đăng ký: " + sourceId);
            }

            results.addAll(source.search(question, scope, 8));
        }

        return evidenceMerger.mergeAndRank(question, results);
    }
}
~~~

Các kiểu `RouteClassifier`, `RoutingPolicy`, `EvidenceMerger`, `ClarificationRequiredException` và `NoPermittedSourceException` là thành phần do ứng dụng định nghĩa. Trong triển khai thật, `RoutingPolicy` phải kiểm tra source ID nằm trong registry, được bật và thuộc `scope.permittedSources()`. Không được chỉ dựa vào danh sách model trả về.

Ví dụ dùng vòng lặp tuần tự để thể hiện luồng. Với nguồn độc lập và có ngân sách, có thể chạy song song bằng executor được quản lý, giới hạn số tác vụ đồng thời, timeout và hủy công việc khi request hết hạn. Không tạo thread tùy tiện cho mỗi request.

Nếu một nguồn trong route đa nguồn bị lỗi nhưng nguồn khác thành công, ứng dụng cần quyết định có thể trả lời một phần hay phải báo lỗi toàn bộ. Quyết định dựa trên việc nguồn lỗi có bắt buộc để trả lời câu hỏi hay không. Không âm thầm coi nguồn unavailable là nguồn không có dữ liệu.

## Hợp nhất kết quả và giữ provenance

Khi nhiều nguồn trả về Document, cần chuẩn hóa kết quả nhưng không làm mất nguồn gốc. Mỗi Document nên giữ source ID, source URI/route, version, thời điểm truy xuất và vị trí chunk nếu có. Nếu chuyển DTO nghiệp vụ thành Document, mapper cần ghi metadata có cấu trúc và không đưa dữ liệu nhạy cảm không cần thiết vào prompt.

Các bước thường gồm:

1. Loại bỏ kết quả trùng theo định danh ổn định khi các nguồn cùng trả một chunk.
2. Giữ provenance của tất cả nguồn nếu một nội dung xuất hiện qua nhiều nhánh.
3. Chuẩn hóa hoặc tách biệt score theo từng nguồn.
4. Rerank theo câu hỏi nếu cần so sánh mức liên quan giữa các loại evidence.
5. Giới hạn số Document và token context.
6. Gán citation reference cho tập cuối cùng được đưa vào prompt.

Không so sánh trực tiếp score của vector store, BM25 và API nghiệp vụ nếu chúng có thang đo khác nhau. Có thể dùng rank fusion hoặc reranker chung để xếp hạng, nhưng cần đánh giá bằng dữ liệu có nhãn. Một bản ghi database có thể có độ chính xác và độ mới cao hơn tài liệu diễn giải; policy tổng hợp cần giữ khác biệt đó thay vì coi mọi Document tương đương.

## Xử lý route mơ hồ, không có kết quả và nguồn lỗi

Một router cần có chính sách rõ cho các tình huống không lý tưởng:

| Tình huống | Xử lý gợi ý |
|---|---|
| Câu hỏi thiếu mã định danh bắt buộc | Hỏi người dùng bổ sung mã hoặc phạm vi |
| Nhiều nguồn có thể phù hợp | Chọn nhóm nhỏ nguồn được phép hoặc hỏi rõ ý định |
| Route proposal chứa source ID lạ | Từ chối proposal và ghi nhận lỗi classifier |
| Nguồn bị tắt hoặc không đăng ký | Dùng nguồn thay thế đã phê duyệt hoặc báo không khả dụng |
| Truy vấn thành công nhưng không có kết quả | Trả trạng thái thiếu bằng chứng hoặc thử route dự phòng đã định nghĩa |
| Nguồn timeout | Phân loại dependency unavailable; không ghi nhận như no results |
| Nhiều nguồn trả thông tin mâu thuẫn | Giữ nguồn và phiên bản, áp dụng policy ưu tiên hoặc nêu mâu thuẫn |
| Không có nguồn nào được phép | Không truy xuất; trả thông báo phù hợp với chính sách quyền |

Fallback phải được thiết kế trước. Nếu nguồn chính bị lỗi, không tự động chuyển sang một nguồn rộng hơn hoặc ít kiểm soát hơn. Đặc biệt, lỗi tạo tenant filter không được fallback sang truy vấn không filter.

Khi câu hỏi mơ hồ, có thể hỏi một câu làm rõ. Ví dụ “Tôi muốn kiểm tra trạng thái” cần biết trạng thái của đơn hàng, ticket hay dịch vụ. Nếu route sai có thể tiết lộ dữ liệu, yêu cầu làm rõ an toàn hơn việc thử tất cả nguồn.

## Bảo mật trong định tuyến đa nguồn

Routing mở rộng bề mặt truy cập vì một câu hỏi có thể được chuyển đến nhiều hệ thống. Cần bảo đảm:

- Source registry và endpoint được quản lý ở server, không nhận endpoint từ LLM hoặc client.
- Authorization được kiểm tra trước khi gọi từng nguồn.
- Tenant, owner và classification filter được áp dụng trong adapter hoặc tầng dữ liệu.
- SQL và API request dùng tham số hóa, schema allowlist và service account có quyền tối thiểu.
- Dữ liệu gửi đến model chỉ gồm nội dung cần thiết; không gửi credential hoặc metadata quyền.
- Log route và trace không lưu nguyên văn thông tin nhạy cảm nếu không cần.
- Cache kết quả được phân vùng theo tenant, subject, quyền và phiên bản nguồn khi các yếu tố này ảnh hưởng kết quả.
- Tool calling và API connector phải xác thực quyền ở server trước khi thực thi hành động.

LLM router có thể bị prompt injection qua câu hỏi hoặc lịch sử hội thoại. Hãy coi route proposal là dữ liệu không đáng tin cậy. Nó không được phép tự mở rộng danh sách nguồn, thay đổi security scope, gọi công cụ ngoài registry hoặc tạo truy vấn SQL tùy ý.

Định tuyến và phân quyền phải tách rời. Một model có thể nhận diện đúng rằng câu hỏi cần dữ liệu hợp đồng, nhưng server vẫn phải kiểm tra người dùng được xem hợp đồng nào.

## Đánh giá chất lượng định tuyến

Cần đánh giá router riêng với retrieval và answer generation. Một câu trả lời sai có thể bắt nguồn từ route sai dù retriever và model hoạt động đúng.

Tập đánh giá nên có các ví dụ bao gồm:

- Câu hỏi chỉ cần một nguồn.
- Câu hỏi cần kết hợp hai hoặc nhiều nguồn.
- Câu hỏi mơ hồ cần làm rõ.
- Câu hỏi có identifier chính xác.
- Câu hỏi về dữ liệu hiện tại và dữ liệu lịch sử.
- Người dùng có quyền khác nhau trên cùng loại nguồn.
- Nguồn chính không khả dụng hoặc trả kết quả rỗng.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Route accuracy | Tỷ lệ chọn đúng nguồn hoặc nhóm nguồn |
| Source recall | Tỷ lệ nguồn cần thiết được chọn |
| Unauthorized route rate | Tỷ lệ đề xuất hoặc thực thi nguồn ngoài quyền |
| Clarification precision | Tỷ lệ hỏi lại đúng lúc khi câu hỏi chưa đủ rõ |
| Retrieval recall@K | Bằng chứng đúng có xuất hiện trong kết quả nguồn đã chọn |
| Answer groundedness | Câu trả lời có được bằng chứng từ các nguồn hỗ trợ |
| Citation validity | Citation trỏ đến nguồn thực sự được truy xuất |
| Latency/cost per route | Độ trễ và chi phí trung bình của một quyết định định tuyến |

Có thể dùng confusion matrix theo intent để thấy các nhầm lẫn như câu hỏi chính sách bị route sang dữ liệu giao dịch hoặc câu hỏi trạng thái bị gửi đến vector store. Đánh giá source recall quan trọng với multi-source routing: router có thể chọn một nguồn đúng nhưng bỏ sót nguồn thứ hai cần thiết.

## Quan sát và tối ưu vận hành

Theo dõi từng giai đoạn thay vì chỉ đo tổng thời gian trả lời:

- Thời gian phân loại và chọn route.
- Source ID được chọn và chế độ single/parallel/cascade.
- Số nguồn được gọi và số nguồn thành công.
- Số Document trả về từ từng nguồn.
- Tỷ lệ no results, timeout và lỗi phân quyền.
- Thời gian merge/rerank và số token context cuối.
- Model, provider, usage và chi phí nếu có.
- Tỷ lệ route bị override bởi policy hoặc fallback.

Dùng trace ID để liên kết các bước. Tránh dùng câu hỏi, tenant ID, mã giao dịch hoặc source URI riêng lẻ làm label metric có cardinality cao. Nếu cần lưu route decision để audit, hãy áp dụng kiểm soát truy cập, che dữ liệu và thời hạn lưu giữ.

Một số cách tối ưu:

- Dùng rule cho route đơn giản, LLM cho trường hợp mơ hồ.
- Giới hạn số nguồn tối đa cho một request.
- Chạy song song chỉ khi nguồn độc lập và ngân sách độ trễ cho phép.
- Dùng cascade khi nguồn ưu tiên thường đủ trả lời.
- Cache source catalog và cấu hình đã được phê duyệt.
- Cache kết quả chỉ khi key bao gồm phạm vi quyền và version cần thiết.
- Dừng gọi nguồn còn lại khi đã có đủ bằng chứng theo policy, nhưng không dừng nếu câu hỏi yêu cầu nhiều nguồn bắt buộc.
- Giới hạn timeout, concurrency, response size và token context cho từng nguồn.

Không tối ưu chỉ theo tốc độ. Nếu route nhanh hơn nhưng bỏ qua nguồn có thẩm quyền hoặc dữ liệu mới nhất, chất lượng và độ tin cậy sẽ giảm.

## Những lỗi thường gặp

**Gửi mọi câu hỏi đến một vector store.** Câu hỏi về trạng thái hiện tại hoặc dữ liệu có cấu trúc có thể cần nguồn khác. Xác định loại thông tin cần trả lời trước khi truy xuất.

**Dùng từ khóa đơn giản làm router duy nhất.** Một từ có thể xuất hiện trong nhiều ý định. Kết hợp thực thể, ngữ cảnh và policy; đánh giá các trường hợp mơ hồ.

**Để LLM chọn endpoint hoặc tạo SQL tự do.** Có thể dẫn đến truy cập ngoài allowlist hoặc truy vấn không an toàn. Chỉ cho model chọn Source ID đã đăng ký và dùng adapter có kiểm soát.

**Coi route proposal là quyền truy cập.** Chọn đúng nguồn không có nghĩa người dùng được xem dữ liệu. Áp dụng authorization trong từng adapter.

**Gọi quá nhiều nguồn cho một câu hỏi.** Fan-out làm tăng chi phí, độ trễ và nhiễu. Giới hạn nguồn và chọn chế độ thực thi theo ý định.

**Gộp score của mọi nguồn trực tiếp.** Điểm vector, BM25 và nguồn cấu trúc có semantics khác nhau. Dùng rank fusion hoặc reranker đã được đánh giá.

**Fallback sang nguồn rộng hơn khi lỗi quyền.** Có thể làm lộ dữ liệu. Lỗi authorization hoặc filter phải dừng an toàn; fallback chỉ dùng nguồn tương đương đã phê duyệt.

**Coi timeout là không có dữ liệu.** Nguồn chưa trả lời không phải kết quả rỗng. Theo dõi dependency error riêng.

**Mất provenance khi chuyển DTO thành Document.** Citation không còn xác định được nguồn. Bảo toàn source ID, version, vị trí và thời điểm truy xuất.

## Ghi nhớ

Định tuyến câu hỏi chọn nguồn dữ liệu phù hợp dựa trên ý định, thực thể, loại dữ liệu, độ mới và chính sách ứng dụng. Có thể kết hợp rule-based routing với LLM classifier, nhưng server chỉ thực thi Source ID đã đăng ký, đang hoạt động và được phép theo retrieval scope đã xác thực. Sau khi chọn nguồn, adapter thực hiện truy xuất với filter riêng, kết quả được chuẩn hóa và giữ provenance trước khi merge, rerank và tạo context. Hãy đánh giá route accuracy, source recall, unauthorized route rate, groundedness, citation, độ trễ và chi phí; đồng thời phân biệt no results với lỗi nguồn để fallback an toàn và không tạo câu trả lời như thể mọi nguồn đã được truy vấn thành công.
