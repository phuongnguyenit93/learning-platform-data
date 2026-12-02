# Ghi nhận số đoạn ứng viên, đoạn được chọn và trường hợp rỗng

Trong pipeline Retrieval-Augmented Generation (RAG), việc biết vector store đã trả về bao nhiêu đoạn và context assembler đã chọn bao nhiêu đoạn giúp đội phát triển hiểu chất lượng retrieval, phát hiện bộ lọc quá chặt, nhận ra lỗi reranking và điều tra các câu trả lời không có bằng chứng. Một request có thể yêu cầu `topK = 10` nhưng chỉ nhận được hai chunk; cũng có thể nhận 10 chunk rồi loại cả 10 vì không đủ relevance, sai quyền hoặc vượt ngân sách context. Hai tình huống này đều dẫn đến context rỗng hoặc thiếu, nhưng nguyên nhân và cách xử lý khác nhau.

Vì vậy, cần ghi nhận số lượng ở từng ranh giới của pipeline: số kết quả backend trả về, số ứng viên còn hợp lệ sau kiểm tra quyền, số đoạn được chọn sau deduplication/reranking/threshold, và số đoạn thực sự được serialize vào prompt. Khi số lượng bằng 0, hệ thống phải ghi nhận stage và nguyên nhân cụ thể, đồng thời phân biệt kết quả rỗng hợp lệ với lỗi truy xuất.

Spring AI cung cấp observability cho `VectorStore`, `ChatClient`, model và advisor thông qua Micrometer. Các observation có thể ghi thời gian và thuộc tính truy vấn vector, nhưng số đoạn cuối cùng được chọn bởi logic ứng dụng thường cần metric riêng. Bài học này hướng dẫn thiết kế các count metric, empty-result reason, trace và log an toàn cho SPRING_AI_RAG; cách instrument bằng Micrometer; và cách kiểm thử các trường hợp có dữ liệu, không có dữ liệu hoặc bị loại hết.

## 1. Vì sao phải đếm ở nhiều stage?

Một pipeline retrieval thường gồm nhiều bước:

1. Nhận câu hỏi và tạo truy vấn tìm kiếm.
2. Gọi vector store hoặc retriever với `topK`, threshold và metadata filter.
3. Nhận các document/chunk ứng viên.
4. Kiểm tra ACL, tenant, trạng thái và phiên bản.
5. Loại trùng và loại chunk không hợp lệ.
6. Rerank hoặc áp dụng ngưỡng relevance.
7. Chọn số đoạn phù hợp với context budget.
8. Serialize các đoạn đã chọn vào prompt.

Nếu chỉ ghi `retrievedCount`, hệ thống không biết các đoạn bị loại ở bước nào. Nếu chỉ ghi `selectedCount`, hệ thống không biết retriever có tìm thấy dữ liệu nhưng selection đã loại hết hay không.

Ví dụ một request:

| Stage | Số đoạn | Diễn giải |
|---|---:|---|
| Backend trả về | 10 | Vector store trả đủ `topK=10` |
| Ứng viên sau ACL | 7 | Ba đoạn không thuộc phạm vi truy cập bị loại |
| Sau deduplication | 5 | Hai đoạn trùng nội dung/nguồn được gộp |
| Sau reranking/threshold | 3 | Hai đoạn có điểm thấp bị loại |
| Được chọn | 2 | Một đoạn không vừa context budget |
| Thực sự đưa vào prompt | 2 | Hai đoạn được serialize thành công |

Một request khác có thể có kết quả:

| Stage | Số đoạn | Diễn giải |
|---|---:|---|
| Backend trả về | 0 | Không tìm được ứng viên phù hợp |
| Ứng viên sau ACL | 0 | Không có dữ liệu để kiểm tra quyền |
| Được chọn | 0 | Không có context |

Và một request khác:

| Stage | Số đoạn | Diễn giải |
|---|---:|---|
| Backend trả về | 8 | Có kết quả theo similarity |
| Ứng viên sau ACL | 8 | Tất cả đều được phép |
| Sau reranking/threshold | 0 | Không đoạn nào đạt ngưỡng chất lượng |
| Được chọn | 0 | Context rỗng dù retrieval đã có kết quả |

Nếu chỉ nhìn số cuối bằng 0, ba tình huống trên trông giống nhau. Instrument theo stage giúp xác định chính xác điểm cần điều tra.

## 2. Định nghĩa các số lượng cần ghi nhận

Nên thống nhất tên và ý nghĩa trước khi tạo metric. Trong bài này dùng các khái niệm:

| Tên | Định nghĩa | Thời điểm ghi |
|---|---|---|
| `backendReturnedCount` | Số document backend trả về sau các filter đã gửi cho backend | Ngay sau vector/keyword search |
| `candidateCount` | Số ứng viên hợp lệ còn lại sau post-filter ACL và kiểm tra metadata cơ bản | Sau authorization gate |
| `deduplicatedCount` | Số ứng viên sau khi loại trùng | Sau deduplication |
| `rerankedCount` | Số ứng viên đã được reranker xử lý hoặc xếp hạng | Sau reranking |
| `eligibleCount` | Số đoạn vượt threshold/relevance policy | Sau bước lọc chất lượng |
| `selectedCount` | Số đoạn được chọn để dựng context | Sau selection và context budget |
| `promptDocumentCount` | Số đoạn thực sự được serialize vào prompt cuối | Ngay trước generation |

`candidateCount` trong các dashboard chất lượng retrieval nên được định nghĩa rõ. Một cách an toàn là dùng số ứng viên còn lại sau ACL, vì đây là tập dữ liệu mà pipeline được phép xử lý tiếp. `backendReturnedCount` có thể được giữ riêng để phát hiện backend trả về dữ liệu trái quyền hoặc filter sai; số này chỉ dùng trong telemetry nội bộ đã kiểm soát và không hiển thị cho caller.

### 2.1. topK không phải số kết quả thực tế

`topK` là giới hạn trên của số kết quả similarity search, không phải cam kết backend luôn trả đủ số đó. Nếu `topK=10`, kết quả thực tế có thể là 0, 2 hoặc 10 tùy dữ liệu, threshold, filter, trạng thái index và khả năng của backend.

Không được xem `returnedCount < topK` là lỗi mặc định. Chỉ xem đó là tín hiệu cần điều tra khi tỷ lệ hoặc phân bố thay đổi bất thường so với baseline. Ví dụ, một corpus nhỏ có thể thường xuyên trả hai kết quả dù `topK=10`.

### 2.2. Đếm document, chunk và nguồn tài liệu

Một `Document` trong Spring AI thường đại diện cho một chunk đã được ingest. Vì vậy, `candidateCount=8` thường có nghĩa tám chunk, không nhất thiết tám tài liệu gốc.

Nếu cần hiểu độ đa dạng nguồn, ghi thêm:

- Số chunk ứng viên.
- Số `document_id` duy nhất.
- Số section hoặc page khác nhau nếu metadata có.
- Số chunk trùng hoặc bị deduplicate.

Không dùng các số này thay thế nhau. Tám chunk từ một file dài có thể cung cấp ít góc nhìn hơn bốn chunk từ bốn nguồn độc lập.

## 3. Phân biệt empty result với retrieval error

Kết quả rỗng là một kết quả nghiệp vụ hợp lệ của tìm kiếm. Lỗi kết nối, timeout, lỗi embedding hoặc lỗi truy vấn là sự cố kỹ thuật. Không gộp chúng thành một trạng thái `EMPTY`.

| Trạng thái | Ví dụ | Cách ghi nhận |
|---|---|---|
| `NO_CANDIDATES` | Backend trả danh sách rỗng | Empty result ở stage retrieval |
| `ALL_DENIED` | Backend trả document nhưng ACL post-filter loại hết | Empty sau authorization; audit nội bộ |
| `ALL_DUPLICATES_OR_INVALID` | Candidate không còn đoạn hợp lệ sau dedup/validation | Empty sau normalization |
| `BELOW_THRESHOLD` | Tất cả điểm relevance thấp hơn ngưỡng | Empty sau relevance filter |
| `CONTEXT_BUDGET` | Không chunk nào vừa ngân sách context còn lại | Empty sau selection |
| `SERIALIZATION_EMPTY` | Đã chọn đoạn nhưng context builder không tạo được nội dung | Empty trước generation |
| `RETRIEVAL_ERROR` | Vector store timeout hoặc ném exception | Error, không phải empty result |
| `RERANKER_ERROR` | Reranker không khả dụng | Error ở stage rerank |

Các reason trên là enum do ứng dụng định nghĩa, không phải enum mặc định của Spring AI. Có thể điều chỉnh theo pipeline thật, nhưng nên giữ số lượng reason hữu hạn để metric không tạo cardinality cao.

### 3.1. Trường hợp không có kết quả từ backend

Backend trả 0 document có thể do:

- Kho tri thức không có nội dung liên quan.
- Người dùng hỏi ngoài phạm vi dữ liệu đã ingest.
- Metadata filter hoặc tenant scope quá hẹp.
- Similarity threshold quá cao.
- `topK` bằng 0 hoặc cấu hình không hợp lệ.
- Embedding query không phù hợp với embedding đã lưu.
- Index chưa cập nhật hoặc dữ liệu bị thu hồi.
- Query transformation làm thay đổi ý định câu hỏi.

Không thể kết luận nguyên nhân chỉ từ `returnedCount=0`. Cần ghi nhận cấu hình truy vấn và stage outcome ở mức an toàn, sau đó đối chiếu với trace hoặc test dữ liệu.

### 3.2. Trường hợp có ứng viên nhưng không chọn được đoạn nào

Đây là tình huống quan trọng vì retrieval đã tìm được dữ liệu, nhưng pipeline quyết định không dùng. Nguyên nhân có thể là:

- Tất cả chunk bị loại bởi ACL hoặc metadata policy.
- Chunk trùng nhau sau normalization.
- Reranker đánh giá thấp tất cả kết quả.
- Threshold relevance đặt quá cao.
- Chunk không còn hiệu lực hoặc sai phiên bản.
- Context budget còn quá ít để đưa bất kỳ chunk nào vào.
- Context assembler gặp lỗi và bỏ qua toàn bộ đoạn.

Metric cần phân biệt `candidateCount > 0` và `selectedCount = 0`. Nếu không, đội phát triển có thể nhầm lỗi ở selection với lỗi index/retrieval.

### 3.3. Không có kết quả không đồng nghĩa “không có câu trả lời”

Kết quả rỗng chỉ nói rằng pipeline hiện tại không tìm thấy bằng chứng phù hợp trong phạm vi truy vấn và quyền truy cập đã áp dụng. Nó không chứng minh câu trả lời không tồn tại ở mọi nguồn.

Ứng dụng nên phản hồi theo policy:

- Nêu rõ kho tri thức hiện chưa cung cấp đủ bằng chứng.
- Hỏi lại nếu câu hỏi thiếu đối tượng hoặc phạm vi.
- Thử một fallback retrieval được kiểm soát nếu có lý do hợp lý, ví dụ hybrid keyword search.
- Không tự tạo câu trả lời bằng kiến thức tổng quát khi sản phẩm yêu cầu grounded answer.
- Không tiết lộ rằng có tài liệu bị ACL từ chối nếu sự tồn tại của tài liệu là thông tin nhạy cảm.

## 4. Đo candidate count và selected count

Nên ghi nhận số lượng ở cấp từng request. Có thể dùng `DistributionSummary` để quan sát phân bố số đoạn trên mỗi request, và `Counter` để đếm số request rỗng theo stage/reason.

Ví dụ các metric do ứng dụng định nghĩa:

| Metric | Loại gợi ý | Giá trị ghi |
|---|---|---|
| `rag.retrieval.backend.returned.documents` | Distribution summary | Số document backend trả về mỗi request |
| `rag.retrieval.candidate.documents` | Distribution summary | Số candidate sau ACL |
| `rag.retrieval.selected.documents` | Distribution summary | Số đoạn được chọn |
| `rag.retrieval.prompt.documents` | Distribution summary | Số đoạn thực sự vào prompt |
| `rag.retrieval.empty` | Counter | Một lần request kết thúc rỗng tại một stage |
| `rag.retrieval.requests` | Counter | Tổng request retrieval |
| `rag.retrieval.errors` | Counter | Request gặp lỗi theo stage/error class đã chuẩn hóa |
| `rag.retrieval.selection.ratio` | Distribution summary | `selectedCount / candidateCount` khi candidate lớn hơn 0 |
| `rag.retrieval.duration` | Timer | Thời gian retrieval và selection |

Các metric trên là convention của ứng dụng. Spring AI không tự tạo toàn bộ metric candidate/selected theo cách đặt tên này.

### 4.1. Vì sao dùng DistributionSummary cho số lượng theo request?

Nếu mỗi request ghi `candidateCount` vào `DistributionSummary`, dashboard có thể quan sát trung bình, tổng và phân bố số chunk trên một request. Điều này khác với một counter tổng số document.

Ví dụ:

- Request A: 2 candidates.
- Request B: 10 candidates.
- Request C: 0 candidates.

Distribution summary nhận ba sample: 2, 10 và 0. Nếu chỉ tăng counter tổng 12 document, ta không biết đã có ba request và một request rỗng.

Nên ghi sample 0 cho request có kết quả rỗng. Nếu bỏ qua sample 0, phân bố chỉ phản ánh request thành công và làm tỷ lệ rỗng khó quan sát.

### 4.2. Selection ratio

Có thể tính:

\[
\text{selectionRatio} = \frac{\text{selectedCount}}{\text{candidateCount}}
\]

Chỉ tính khi `candidateCount > 0`. Nếu candidate bằng 0, ratio không xác định; không ghi thành 0 vì sẽ nhầm “không tìm thấy ứng viên” với “tìm thấy ứng viên nhưng loại hết”.

Selection ratio thấp có thể do threshold, deduplication, ACL hoặc context budget. Nó không tự chứng minh selector hoạt động kém. Cần xem cùng `emptyReason`, candidate distribution, query class và answer quality.

### 4.3. Empty rate theo stage

Hai tỷ lệ hữu ích:

\[
\text{retrievalEmptyRate} =
\frac{\text{requests có candidateCount = 0}}{\text{tổng retrieval requests}}
\]

\[
\text{selectionEmptyRate} =
\frac{\text{requests có candidateCount > 0 và selectedCount = 0}}
{\text{requests có candidateCount > 0}}
\]

Tách hai tỷ lệ giúp phân biệt vấn đề tìm kiếm với vấn đề lựa chọn. Có thể tính thêm `promptEmptyRate` khi selectedCount lớn hơn 0 nhưng promptDocumentCount bằng 0.

## 5. Metric cardinality và dữ liệu nhạy cảm

Metric label phải có tập giá trị hữu hạn. Không thêm các giá trị thay đổi theo từng request vào label:

- Raw question hoặc query text.
- Request ID, trace ID hoặc session ID.
- User ID, email hoặc tenant ID nếu số lượng tenant không bị giới hạn rõ.
- Document ID, chunk ID hoặc source URI.
- Hash query nếu mỗi câu hỏi tạo hash khác nhau.
- Nội dung lỗi nguyên văn hoặc filter expression chứa dữ liệu riêng tư.

Các giá trị này làm tăng cardinality, chi phí lưu trữ và có thể rò rỉ thông tin. Nếu cần correlation, dùng trace/span hoặc log đã kiểm soát; không dùng metric label.

Những label thường phù hợp hơn:

- `retriever`: `vector`, `hybrid`, `graph`.
- `stage`: `retrieval`, `authorization`, `rerank`, `selection`, `prompt`.
- `reason`: enum hữu hạn như `NO_CANDIDATES`, `BELOW_THRESHOLD`, `CONTEXT_BUDGET`.
- `outcome`: `success`, `empty`, `error`.
- `store`: tên backend hữu hạn như `pgvector`, `neo4j`, `qdrant`.
- `environment`: `dev`, `staging`, `prod`.

Tenant hoặc group có thể cần trong audit hoặc trace nội bộ nếu policy cho phép, nhưng không nên đưa mặc định vào metric label. Tránh ghi nội dung document trong observation hoặc exception.

## 6. Micrometer instrumentation cho candidate và selected counts

Spring Boot Actuator và Micrometer cung cấp `MeterRegistry`, `Counter`, `DistributionSummary` và `Timer`. Có thể tạo meter một lần theo các tag hữu hạn rồi ghi sample ở mỗi request.

Ví dụ component ghi nhận count:

```java
@Component
public class RagRetrievalMetrics {

    private final MeterRegistry registry;

    public RagRetrievalMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCounts(
            String retriever,
            int backendReturnedCount,
            int candidateCount,
            int selectedCount,
            int promptDocumentCount) {

        summary("rag.retrieval.backend.returned.documents", retriever)
            .record(backendReturnedCount);
        summary("rag.retrieval.candidate.documents", retriever)
            .record(candidateCount);
        summary("rag.retrieval.selected.documents", retriever)
            .record(selectedCount);
        summary("rag.retrieval.prompt.documents", retriever)
            .record(promptDocumentCount);

        if (candidateCount > 0) {
            DistributionSummary.builder("rag.retrieval.selection.ratio")
                .tag("retriever", retriever)
                .register(registry)
                .record((double) selectedCount / candidateCount);
        }
    }

    public void recordEmpty(String stage, EmptyReason reason) {
        Counter.builder("rag.retrieval.empty")
            .description("Number of retrieval requests with an empty stage")
            .tag("stage", stage)
            .tag("reason", reason.name())
            .register(registry)
            .increment();
    }

    private DistributionSummary summary(String name, String retriever) {
        return DistributionSummary.builder(name)
            .baseUnit("documents")
            .tag("retriever", retriever)
            .register(registry);
    }
}

public enum EmptyReason {
    NO_CANDIDATES,
    ALL_DENIED,
    ALL_INVALID,
    BELOW_THRESHOLD,
    CONTEXT_BUDGET,
    SERIALIZATION_EMPTY
}
```

Các tên metric, enum và component là quy ước của ứng dụng. `retriever` và `stage` phải lấy từ enum hoặc allowlist, không lấy trực tiếp từ request. `DistributionSummary.record(0)` ghi nhận sample rỗng để phân bố theo request không bị thiên lệch.

Trong production, nên cache reference đến `DistributionSummary` thay vì tạo builder cho mọi request nếu số tổ hợp tag lớn; Micrometer registry sẽ trả meter đã đăng ký cho cùng tên và tag set, nhưng tránh tạo vô hạn tag values. Có thể khởi tạo meter trước với các retriever cố định.

Để xuất meter qua Actuator và Prometheus, ứng dụng thường cần các dependency sau:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Cấu hình ví dụ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

Chỉ expose endpoint metrics trong mạng quản trị hoặc sau lớp xác thực/ủy quyền phù hợp. Không để endpoint actuator nhạy cảm truy cập công khai chỉ vì cần scrape Prometheus.

### 6.1. Ghi nhận kết quả rỗng ở đúng stage

Ví dụ orchestration:

```java
List<Document> backendResults = vectorStore.similaritySearch(searchRequest);
int backendReturnedCount = backendResults.size();

List<Document> authorizedCandidates = authorizationFilter.retainAllowed(
    actor,
    backendResults
);
int candidateCount = authorizedCandidates.size();

if (candidateCount == 0) {
    EmptyReason reason = backendReturnedCount == 0
        ? EmptyReason.NO_CANDIDATES
        : EmptyReason.ALL_DENIED;
    String emptyStage = backendReturnedCount == 0
        ? "retrieval"
        : "authorization";

    metrics.recordCounts(
        "vector", backendReturnedCount, 0, 0, 0
    );
    metrics.recordEmpty(emptyStage, reason);
    return RetrievalOutcome.empty(reason);
}

SelectionResult selection = selector.select(
    userQuestion,
    authorizedCandidates
);
List<Document> selected = selection.documents();
int selectedCount = selected.size();

if (selectedCount == 0) {
    metrics.recordCounts(
        "vector", backendReturnedCount, candidateCount, 0, 0
    );
    metrics.recordEmpty(selection.emptyStage(), selection.emptyReason());
    return RetrievalOutcome.empty(selection.emptyReason());
}

ContextAssemblyResult assembly = contextAssembler.assemble(selected);
String context = assembly.context();
int promptDocumentCount = assembly.includedDocuments().size();

metrics.recordCounts(
    "vector",
    backendReturnedCount,
    candidateCount,
    selectedCount,
    promptDocumentCount
);

if (promptDocumentCount == 0) {
    metrics.recordEmpty("prompt", EmptyReason.SERIALIZATION_EMPTY);
    return RetrievalOutcome.empty(EmptyReason.SERIALIZATION_EMPTY);
}

return RetrievalOutcome.ready(context, selected);
```

`authorizationFilter`, `selector`, `SelectionResult`, `contextAssembler`, `ContextAssemblyResult` và `RetrievalOutcome` là thành phần ứng dụng. `SelectionResult` trả danh sách đã chọn cùng empty reason cụ thể; `ContextAssemblyResult` trả nội dung context và chính danh sách document thực sự được serialize. Nhờ vậy, `promptDocumentCount` không bị tính theo `selected.size()` nếu serializer loại hoặc bỏ một số đoạn. Ví dụ cũng cho thấy `candidateCount` được tính sau ACL, còn `backendReturnedCount` được giữ riêng để kiểm tra filter backend.

### 6.2. Không ghi metric hai lần khi retry

Nếu retrieval retry do lỗi tạm thời, cần quyết định metric phản ánh từng attempt hay một logical request. Có thể ghi:

- `retrieval.attempts`: mỗi lần backend call.
- `retrieval.requests`: một lần hỏi đáp logic.
- `candidate.documents`: count cuối cùng được dùng trong request.
- `retrieval.errors`: số attempt hoặc request lỗi, với tên metric rõ nghĩa.

Không cộng candidate count của các attempt vào count cuối mà không phân biệt. Nếu lần đầu trả 10 và lần retry trả 8, kết quả cuối có thể là 8, không phải 18. Trace có thể chứa các span attempt con để điều tra.

## 7. Spring AI built-in observations cho VectorStore

Spring AI instrument các thao tác vector store thông qua Micrometer Observation. Các operation được quan sát gồm `query`, `add`, `upsert` và `delete`. Observation vector store có tên `db.vector.client.operation` và mang thuộc tính mô tả thao tác, backend và truy vấn.

Các thuộc tính low-cardinality quan trọng gồm:

| Attribute | Ý nghĩa |
|---|---|
| `db.operation.name` | `query`, `add`, `upsert` hoặc `delete` |
| `db.system` | Backend vector store như `pg_vector`, `neo4j`, `qdrant` |
| `spring.ai.kind` | Loại component, ở đây là `vector_store` |

Các thuộc tính high-cardinality có thể có:

- `db.collection.name` và `db.namespace`.
- `db.search.similarity_metric`.
- `db.vector.dimension_count` và `db.vector.field_name`.
- `db.vector.query.content` và `db.vector.query.filter`.
- `db.vector.query.top_k` và `db.vector.query.similarity_threshold`.
- `db.vector.query.response.documents` nếu handler/cấu hình bật nội dung response.

Các key này giúp điều tra request cụ thể trong trace. Không nên đưa high-cardinality attribute vào metric label. Query content, filter expression và response documents có thể chứa dữ liệu nhạy cảm; hãy kiểm soát exporter, sampling và logging. Tài liệu Spring AI nêu response của vector search không được export mặc định vì có thể lớn hoặc chứa dữ liệu riêng tư.

### 7.1. Metric built-in không thay thế candidate/selected metric

Spring AI ghi nhận thời gian và operation của vector store. Nó có thể cung cấp `top_k`, similarity threshold và response documents trong observation context, nhưng không biết ứng dụng đã loại trùng, áp dụng business policy, rerank hoặc chọn bao nhiêu đoạn vào prompt cuối.

Do đó, cần kết hợp:

- Built-in observation để đo backend query duration, operation và store.
- Custom application metrics để đo candidate count sau ACL, selected count và prompt document count.
- Trace correlation để nối vector query với reranker, context assembly và model generation.

Không suy ra `selectedCount` từ `top_k`. Cũng không suy ra candidate count chính xác từ metric tổng thời gian vector query.

### 7.2. Cẩn trọng với log-query-response

Spring AI có property:

```yaml
spring:
  ai:
    vectorstore:
      observations:
        log-query-response: false
```

Mặc định `false` giúp tránh ghi nội dung kết quả similarity search vào log. Chỉ bật trong môi trường kiểm thử hoặc điều tra có kiểm soát, với dữ liệu đã được phép, quyền log chặt và thời gian bật ngắn. Không bật rộng trong production chỉ để đếm số đoạn; hãy dùng count metric không chứa document body.

## 8. Gắn trace cho từng stage của retrieval

Metric cho biết xu hướng tổng thể; trace giúp xem một request cụ thể đã đi qua những bước nào. Một trace có thể có các span:

```mermaid
flowchart TD
    A[rag.request] --> B[rag.query_transform]
    B --> C[db.vector.client.operation]
    C --> D[rag.authorization_filter]
    D --> E[rag.deduplicate]
    E --> F[rag.rerank]
    F --> G[rag.context_selection]
    G --> H[rag.context_assembly]
    H --> I[gen_ai.chat]
```

Không nhất thiết mọi pipeline phải tạo đủ span như trên. Hãy instrument những stage cần điều tra và giữ tên ổn định.

### 8.1. Dùng Observation cho custom stage

Spring Boot/Micrometer hỗ trợ tạo custom observation. Ví dụ:

```java
public <T> T observeSelection(
        ObservationRegistry observationRegistry,
        String retrieverType,
        Supplier<T> operation) {

    return Observation.createNotStarted(
            "rag.context.selection",
            observationRegistry
        )
        .lowCardinalityKeyValue("rag.retriever", retrieverType)
        .observe(operation);
}
```

`Observation`, `ObservationRegistry` và `Supplier` là API Micrometer/Spring; `rag.context.selection` và `rag.retriever` là convention của ứng dụng. `retrieverType` phải lấy từ tập giá trị hữu hạn. Nếu cần request ID, có thể thêm vào trace context hoặc log correlation, không thêm làm metric tag.

### 8.2. Thuộc tính trace nên có

Các thuộc tính hữu ích nhưng cần kiểm soát:

- `request.id` hoặc trace ID để liên kết log.
- `retrieval.strategy`: vector, hybrid hoặc graph.
- `retrieval.top_k` và threshold.
- `retrieval.backend_returned_count`.
- `retrieval.candidate_count` sau ACL.
- `retrieval.selected_count`.
- `retrieval.prompt_document_count`.
- `retrieval.empty_stage` và `retrieval.empty_reason`.
- `retrieval.duration_ms`.
- `retrieval.filter_version` hoặc policy version nếu được phép.

Không ghi raw query, document text, access token hoặc URI riêng tư vào span. Với `tenantId`, `userId` và document IDs, chỉ ghi khi có lý do vận hành, được policy cho phép và exporter có ACL phù hợp. Dùng pseudonymous reference hoặc ID nội bộ khi cần correlation.

### 8.3. Giữ span khi kết quả rỗng

Đừng bỏ trace chỉ vì không có document. Empty result là một outcome cần quan sát. Span nên kết thúc thành công về mặt kỹ thuật với thuộc tính `outcome=empty` hoặc event `empty_result`, nếu backend call thành công.

Nếu vector store timeout, span cần ghi error và exception class đã chuẩn hóa. Không ghi một request timeout thành `NO_CANDIDATES`, vì sẽ làm sai empty rate và che giấu lỗi hạ tầng.

## 9. Log có cấu trúc cho candidate, selected và empty reason

Log hữu ích khi cần điều tra một request mà metric không đủ chi tiết. Một event có thể ghi:

```json
{
  "event": "rag_retrieval_completed",
  "request_id": "req-7f31",
  "retriever": "hybrid",
  "backend_returned_count": 12,
  "candidate_count": 9,
  "deduplicated_count": 7,
  "selected_count": 4,
  "prompt_document_count": 4,
  "empty_stage": null,
  "outcome": "success",
  "duration_ms": 84
}
```

Với request rỗng:

```json
{
  "event": "rag_retrieval_completed",
  "request_id": "req-7f32",
  "retriever": "vector",
  "backend_returned_count": 6,
  "candidate_count": 6,
  "selected_count": 0,
  "prompt_document_count": 0,
  "empty_stage": "selection",
  "empty_reason": "BELOW_THRESHOLD",
  "outcome": "empty",
  "duration_ms": 61
}
```

Đây là JSON log schema minh họa. `request_id` dùng cho correlation, không dùng làm metric label. Không ghi document ID, title hoặc body nếu không cần; count và reason thường đủ để phân loại. Nếu cần audit document cụ thể bị từ chối, ghi một security audit event riêng với reference đã được kiểm soát và ACL log riêng.

### 9.1. Không log candidate content để lấy count

Không cần bật `log-query-response` hoặc ghi toàn bộ `Document` chỉ để biết số lượng. Dùng `list.size()` ở ranh giới stage. Nếu cần debug nội dung, dùng fixture test hoặc snapshot được kiểm soát quyền, không tạo log thường trực trong production.

### 9.2. Không log raw filter expression

Filter có thể chứa tenant ID, group, email hoặc thuộc tính nhạy cảm. Ghi `filter_version`, `filter_type` hoặc số điều kiện thay vì toàn bộ expression. Nếu cần điều tra, lưu policy decision trong audit store có quyền riêng.

## 10. Xử lý trường hợp rỗng trước khi gọi model

Khi `selectedCount=0`, ứng dụng cần quyết định rõ có gọi model hay không. Với RAG yêu cầu grounded answer, thường nên trả một response có trạng thái thiếu bằng chứng mà không gửi prompt rỗng cho model.

Ví dụ:

```java
RetrievalOutcome outcome = retrievalPipeline.retrieve(question, accessScope);

if (outcome.selectedDocuments().isEmpty()) {
    return AnswerResponse.insufficient(
        "Kho tri thức hiện chưa có đủ bằng chứng phù hợp để trả lời câu hỏi."
    );
}

return answerGenerator.generate(question, outcome);
```

`RetrievalOutcome` và `AnswerResponse` là kiểu ứng dụng. Có sản phẩm cần model tạo câu trả lời giải thích lý do thiếu dữ liệu; nếu vậy, phải dùng prompt rõ ràng không có evidence và yêu cầu abstention. Không để model tự bổ sung kiến thức ngoài kho tri thức nếu policy cấm.

### 10.1. Fallback có kiểm soát

Khi vector search rỗng, có thể thử:

- Query transformation để làm rõ follow-up.
- Keyword/full-text search nếu vector search không phù hợp với mã định danh hoặc thuật ngữ chính xác.
- Hybrid retrieval kết hợp lexical và semantic.
- Query expansion với giới hạn số truy vấn.
- Hỏi người dùng làm rõ nếu câu hỏi mơ hồ.

Mỗi fallback phải giữ cùng AccessScope và ghi riêng candidate count, selected count, empty reason theo strategy. Không bỏ filter ACL hoặc nới quyền chỉ để tìm được kết quả.

### 10.2. Không lặp fallback vô hạn

Giới hạn số lần rewrite, số query con, thời gian và số candidate tổng. Nếu tất cả strategy đều rỗng, trả trạng thái thiếu bằng chứng. Nếu một strategy lỗi kỹ thuật, ghi lỗi riêng và áp dụng fallback theo policy; không coi lỗi là kết quả rỗng.

## 11. Đọc metric và dashboard

Một dashboard retrieval nên trả lời được:

- Mỗi request thường nhận bao nhiêu candidate?
- Bao nhiêu candidate được chọn vào context?
- Tỷ lệ request không tìm thấy candidate là bao nhiêu?
- Tỷ lệ request có candidate nhưng selected bằng 0 là bao nhiêu?
- Empty reason nào tăng sau lần deploy gần nhất?
- Candidate/selected count thay đổi theo retriever strategy như thế nào?
- Thời gian vector query, rerank và context assembly có tăng không?
- PromptDocumentCount có khớp với số document thực tế model nhận không?

Các panel gợi ý:

| Panel | Metric/biểu đồ | Điều cần quan sát |
|---|---|---|
| Candidate distribution | Histogram/percentile của candidate count | Retrieval có thường xuyên trả quá ít hoặc quá nhiều không |
| Selected distribution | Histogram/percentile của selected count | Context selector có giữ được lượng dữ liệu phù hợp không |
| Selection ratio | Selected/candidate khi candidate > 0 | Áp lực loại bỏ qua threshold/budget |
| Empty rate | Tỷ lệ request rỗng theo stage | Phân biệt no match và selection empty |
| Empty reason | Counter theo reason | Nguyên nhân rỗng phổ biến |
| Retrieval latency | Timer theo retriever/backend | Backend có chậm hoặc timeout không |
| Context assembly latency | Timer theo stage | Serialize hoặc budget selection có nghẽn không |
| Prompt document count | Distribution summary | Số đoạn thực sự gửi model |

### 11.1. Ví dụ truy vấn Prometheus

Với Counter `rag.retrieval.empty`, có thể xem số lần empty theo stage và reason:

```promql
sum by (stage, reason) (
  rate(rag_retrieval_empty_total[5m])
)
```

Tỷ lệ empty request trên tổng request retrieval:

```promql
sum(rate(rag_retrieval_empty_total{stage="retrieval"}[5m]))
/
sum(rate(rag_retrieval_requests_total[5m]))
```

Tên series Prometheus phụ thuộc meter name và registry naming convention. Hãy kiểm tra `/actuator/prometheus` trên ứng dụng để xác nhận tên cuối cùng. Nếu counter empty có thể tăng nhiều lần trên một request do nhiều stage, cần định nghĩa denominator tương ứng hoặc tạo một counter riêng `rag.retrieval.requests.empty` chỉ tăng một lần cho mỗi logical request rỗng.

### 11.2. Không dùng selection ratio như điểm chất lượng

Selection ratio cao không tự động tốt. Nếu selector giữ tất cả chunk nhiễu, ratio cao nhưng câu trả lời có thể kém. Ratio thấp cũng không luôn xấu nếu reranker loại nhiều chunk không liên quan.

Đọc ratio cùng:

- Recall@K hoặc relevance labels trên tập đánh giá.
- Citation coverage và claim support.
- Answer quality và abstention quality.
- Empty reason.
- Context token count và model latency.

Metric count giúp phát hiện thay đổi và khoanh vùng stage; nó không thay thế đánh giá chất lượng nội dung.

## 12. Cảnh báo và phát hiện thay đổi bất thường

Không đặt alert chỉ vì một request rỗng. Một số câu hỏi ngoài phạm vi kho tri thức là bình thường. Alert nên dựa trên tỷ lệ, baseline và thời gian kéo dài.

Các tín hiệu có thể cảnh báo:

- Retrieval empty rate tăng đột ngột sau deployment.
- Candidate count trung vị giảm mạnh so với baseline.
- Candidate có nhưng selected bằng 0 tăng cao.
- `ALL_DENIED` tăng bất thường, có thể do ACL/filter mismatch.
- `CONTEXT_BUDGET` tăng, có thể do chunk lớn hoặc token budget bị đổi.
- Backend returned count cao nhưng candidate sau ACL rất thấp, có thể filter backend bị lỗi.
- Retrieval latency tăng hoặc vector store error tăng.
- Prompt document count bằng 0 nhưng generation vẫn được gọi ở luồng bắt buộc grounded.

Ví dụ một cảnh báo:

```text
Nếu retrieval empty rate > 35% trong 10 phút
và cao hơn baseline cùng khung giờ ít nhất 2 lần,
phát cảnh báo cho đội RAG.
```

Ngưỡng trên chỉ là ví dụ minh họa. Hãy lấy baseline theo corpus, domain, traffic và loại câu hỏi thực tế. Không đưa tenant ID hoặc user ID vào alert label nếu không có kiểm soát cardinality và quyền truy cập.

## 13. Kiểm thử candidate count, selected count và empty cases

Test cần kiểm tra số lượng ở từng ranh giới và reason được ghi nhận đúng. Không chỉ kiểm tra câu trả lời cuối.

### 13.1. Unit test cho metric recorder

Với `SimpleMeterRegistry`, có thể xác minh sample count và counter:

```java
@Test
void recordsZeroCandidateAndSelectedSamples() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    RagRetrievalMetrics metrics = new RagRetrievalMetrics(registry);

    metrics.recordCounts("vector", 0, 0, 0, 0);
    metrics.recordEmpty("retrieval", EmptyReason.NO_CANDIDATES);

    DistributionSummary candidates = registry.find(
        "rag.retrieval.candidate.documents"
    ).tag("retriever", "vector").summary();

    DistributionSummary selected = registry.find(
        "rag.retrieval.selected.documents"
    ).tag("retriever", "vector").summary();

    assertThat(candidates.count()).isEqualTo(1);
    assertThat(candidates.totalAmount()).isZero();
    assertThat(selected.count()).isEqualTo(1);
    assertThat(selected.totalAmount()).isZero();

    assertThat(registry.get("rag.retrieval.empty")
        .tag("stage", "retrieval")
        .tag("reason", "NO_CANDIDATES")
        .counter().count()).isEqualTo(1.0);
}
```

Test này chứng minh request rỗng vẫn tạo sample count bằng 0. Nếu implementation dùng metric name hoặc base unit khác, điều chỉnh lookup theo meter đã đăng ký.

### 13.2. Test candidate có nhưng selected rỗng

```java
@Test
void recordsSelectionEmptyWhenCandidatesExist() {
    RetrievalOutcome outcome = pipelineWith(
        candidates(5),
        selected(List.of()),
        EmptyReason.BELOW_THRESHOLD
    ).retrieve("question", accessScope);

    assertThat(outcome.isEmpty()).isTrue();
    assertThat(metricsValue("rag.retrieval.candidate.documents"))
        .isEqualTo(5.0);
    assertThat(metricsValue("rag.retrieval.selected.documents"))
        .isZero();
    assertThat(emptyCounter("selection", "BELOW_THRESHOLD"))
        .isEqualTo(1.0);
}
```

`pipelineWith`, `candidates`, `selected`, `metricsValue` và `emptyCounter` là test fixture/helper của ứng dụng. Assertion chính là candidate count vẫn bằng 5 trong khi selected count bằng 0 và empty reason thuộc stage selection.

### 13.3. Test phân biệt empty và exception

Tạo hai test riêng:

- Vector store trả `List.of()`: request có outcome `empty`, tăng empty counter và không tăng retrieval error counter.
- Vector store ném timeout exception: request có outcome `error`, tăng error counter và không tăng `NO_CANDIDATES`.

Không bắt exception rồi chuyển thành danh sách rỗng. Làm vậy sẽ khiến dashboard báo kho tri thức không có dữ liệu khi thực tế backend đang hỏng.

### 13.4. Test ACL và count

Giả sử backend trả 6 document, trong đó 2 document không được phép:

| Count | Giá trị mong đợi |
|---|---:|
| `backendReturnedCount` | 6 |
| `candidateCount` sau ACL | 4 |
| `selectedCount` | Theo selector, ví dụ 3 |
| `promptDocumentCount` | 3 nếu serialize đủ |

Test cần chứng minh document trái quyền không vào selector, reranker, context, prompt hoặc citation allowlist. Count backend có thể được ghi nội bộ để chẩn đoán; không trả số lượng tài liệu bị deny cho người dùng nếu điều đó tiết lộ thông tin.

## 14. Integration test với VectorStore thật

Mock `VectorStore` giúp kiểm tra logic orchestration, nhưng không chứng minh backend áp dụng `topK`, threshold và filter đúng. Integration test nên dùng cùng loại vector store như môi trường triển khai, có thể qua Testcontainers hoặc service test chuyên dụng.

Một bộ test cơ bản:

1. Nạp một nhóm document có nội dung liên quan rõ ràng.
2. Nạp document không liên quan.
3. Nạp document thuộc tenant khác.
4. Query với `topK` cố định và filter tenant.
5. Ghi `backendReturnedCount` và candidate count sau ACL.
6. Thay đổi similarity threshold và quan sát số kết quả.
7. Query từ khóa không có trong corpus và xác nhận empty result.
8. Kiểm tra `selectedCount` sau reranker/context budget.
9. Kiểm tra `promptDocumentCount` khớp số đoạn serialize.
10. Mô phỏng backend timeout và xác nhận outcome là error.

Không assert chính xác thứ tự kết quả nếu backend/model embedding có thể thay đổi thứ hạng. Dùng fixture đủ rõ và assertion theo ID/tập kết quả hoặc ngưỡng có biên an toàn. Test integration cần kiểm tra không có document ngoài tenant, không chỉ kiểm tra có document mong đợi.

### 14.1. Kiểm thử thay đổi threshold

Với cùng query và corpus, tăng threshold thường làm số candidate được chấp nhận giảm hoặc giữ nguyên, nhưng hành vi cụ thể tùy metric và semantics của backend. Test nên xác nhận cấu hình threshold được truyền đúng và ghi nhận số thực tế, không giả định mọi backend dùng cùng chiều score.

### 14.2. Kiểm thử context budget

Tạo chunk có kích thước khác nhau và ngân sách token nhỏ. Xác nhận:

- Candidate count không thay đổi chỉ vì context budget.
- Selected count phản ánh đoạn được chọn theo policy.
- Prompt document count phản ánh đoạn thực sự serialize.
- Nếu không chunk nào vừa budget, empty reason là `CONTEXT_BUDGET`.
- Không cắt bỏ điều kiện hoặc citation metadata mà không ghi nhận.

## 15. Theo dõi query transformation và nhiều retriever

Trong Conversational RAG hoặc hybrid retrieval, một câu hỏi có thể tạo nhiều query con. Nếu chỉ ghi tổng count, khó biết query nào đóng góp kết quả.

Nên ghi:

- Số query con được tạo.
- Candidate count theo strategy hoặc query branch.
- Số candidate duy nhất sau merge.
- Số chunk trùng giữa các branch.
- Selected count cuối.
- Empty reason theo từng branch và kết quả tổng hợp.

Ví dụ:

| Branch | Candidate count | Ghi chú |
|---|---:|---|
| Vector | 6 | Semantic similarity |
| Keyword | 4 | Exact term/full text |
| Graph expansion | 3 | Mở rộng từ entity seed |
| Sau merge/dedup | 9 | Bốn chunk trùng đã được gộp |
| Selected | 5 | Sau rerank và context budget |

Nếu vector branch rỗng nhưng keyword branch có kết quả, overall request không rỗng. Không ghi overall `NO_CANDIDATES` chỉ vì một branch rỗng. Cần lưu trạng thái branch và trạng thái tổng hợp riêng.

### 15.1. Không cộng candidate count các branch như số unique

Tổng 6 + 4 + 3 = 13 là số lượt xuất hiện trên các branch, không phải 13 chunk duy nhất. Sau dedup có thể chỉ còn 9. Tên metric cần thể hiện rõ `branch_candidate_count` và `unique_candidate_count` để tránh dashboard hiểu sai.

### 15.2. Ghi nhận branch rỗng

Một branch rỗng có thể bình thường. Ví dụ query không có mã định danh chính xác nên keyword search rỗng, nhưng vector search vẫn có kết quả. Chỉ alert khi tỷ lệ empty của branch tăng bất thường hoặc làm overall retrieval rỗng.

## 16. Các lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `topK=10` nhưng chỉ có 2 kết quả | Corpus nhỏ, filter hoặc threshold giới hạn | Ghi topK và returned count; không coi thiếu topK là lỗi tự động |
| Candidate có nhưng selected bằng 0 | Threshold, reranker hoặc context budget quá chặt | Ghi empty stage/reason và kiểm tra phân bố score |
| Empty rate tăng sau deploy | Query transformation, filter, embedding hoặc index thay đổi | So sánh trace và metric trước/sau release |
| Backend trả nhiều nhưng candidate sau ACL thấp | Metadata ACL/filter không khớp | Kiểm tra filter factory và post-filter; không nới quyền |
| Prompt rỗng nhưng model vẫn trả lời chắc chắn | Generation được gọi dù không có evidence | Thêm empty gate hoặc prompt abstention rõ ràng |
| Dashboard không thấy request rỗng | Code bỏ qua `record(0)` | Ghi sample 0 cho mọi request |
| Selection ratio chia cho 0 | Candidate count bằng 0 | Không tính ratio khi mẫu số bằng 0 |
| Metric cardinality tăng liên tục | Gắn request/user/document ID làm tag | Chuyển ID sang trace/log có kiểm soát |
| Log chứa document text | Bật query response logging hoặc log object | Tắt response content logging, chỉ ghi count |
| Timeout bị tính là empty | Catch exception rồi trả list rỗng | Tách outcome error và empty |
| Candidate count bị đếm hai lần | Retry hoặc nhiều branch cộng vào count tổng | Phân biệt attempt, branch và logical request |
| Selected count không khớp prompt | Context assembler loại hoặc cắt thêm chunk | Ghi `promptDocumentCount` sau serialization |
| Vector branch rỗng làm request hybrid bị đánh dấu empty | Gộp trạng thái branch và overall | Ghi branch outcome và overall outcome riêng |

## 17. Quy trình triển khai đề xuất cho SPRING_AI_RAG

Khi bổ sung observability cho candidate count, selected count và empty cases, thực hiện theo trình tự:

1. Vẽ lại retrieval pipeline thực tế và đánh dấu các ranh giới đếm.
2. Thống nhất định nghĩa `backendReturnedCount`, `candidateCount`, `selectedCount` và `promptDocumentCount`.
3. Phân biệt empty result với exception/timeout.
4. Xây enum `EmptyReason` hữu hạn theo các stage.
5. Dùng Micrometer `DistributionSummary` để ghi count theo request, kể cả sample 0.
6. Dùng Counter cho empty request/reason và retrieval errors.
7. Tính selection ratio chỉ khi candidate count lớn hơn 0.
8. Dùng Spring AI built-in vector store observations để đo backend operation; thêm custom observation cho selection/context assembly.
9. Giữ metric label ở cardinality thấp; không đưa query, user, tenant hoặc document ID vào label.
10. Ghi log có cấu trúc với count, stage, reason và request correlation ID; không ghi raw document content.
11. Tạo dashboard cho candidate/selected distribution, empty rate, selection ratio và latency.
12. Viết unit test cho zero sample, selection empty, ACL filtering và error distinction.
13. Viết integration test với vector store thật cho threshold, metadata filter và no-match.
14. Đánh giá baseline trước/sau deployment và đặt alert theo tỷ lệ bất thường.

Hãy bắt đầu bằng một retriever và một selector có thể đo được. Sau khi metric ổn định, mở rộng cùng convention cho hybrid, graph hoặc multi-query retrieval. Không tạo nhiều metric gần giống nhau nhưng định nghĩa khác nhau giữa các module.

## 18. Bài tập thực hành

Giả sử một request có `topK=10`, backend trả về 8 chunk. Sau ACL còn 6 chunk. Deduplication còn 5. Reranker giữ 3. Context budget chỉ cho phép đưa 2 chunk vào prompt.

Hãy thực hiện:

1. Xác định `backendReturnedCount`, `candidateCount`, `deduplicatedCount`, `rerankedCount`, `selectedCount` và `promptDocumentCount`.
2. Tạo Micrometer `DistributionSummary` cho candidate và selected count.
3. Ghi sample 0 khi backend trả danh sách rỗng.
4. Tạo `EmptyReason` cho `NO_CANDIDATES`, `ALL_DENIED`, `BELOW_THRESHOLD` và `CONTEXT_BUDGET`.
5. Viết test candidate có 6 nhưng selected bằng 0 do threshold.
6. Viết test backend timeout và chứng minh nó không tăng empty counter.
7. Viết test hybrid có vector branch rỗng nhưng keyword branch có kết quả.
8. Gắn custom observation cho context selection và ghi count vào trace.
9. Kiểm tra metric không có query text, tenant ID hoặc document ID làm tag.
10. Tạo dashboard empty rate và selection ratio.
11. Bổ sung canary trong document và xác nhận log/trace chỉ ghi count, không ghi body.
12. Đặt alert thử nghiệm khi empty rate tăng bất thường sau một thay đổi threshold.

Bài tập đạt yêu cầu khi dashboard phân biệt được backend không tìm thấy candidate với trường hợp candidate có nhưng bị loại hết; request rỗng được ghi nhận bằng sample 0; timeout được ghi là error; và metric/log không tiết lộ nội dung tài liệu hoặc định danh nhạy cảm.

## Kết luận

Quan sát retrieval cần ghi nhận số lượng tại nhiều ranh giới. `backendReturnedCount` cho biết backend trả gì, `candidateCount` cho biết bao nhiêu đoạn còn hợp lệ sau ACL, `selectedCount` cho biết selector giữ lại bao nhiêu và `promptDocumentCount` cho biết bao nhiêu đoạn thực sự đến model. Khi số lượng bằng 0, hãy ghi stage và reason; phân biệt no-match, bị ACL loại hết, dưới threshold, hết context budget và lỗi kỹ thuật. Spring AI cung cấp Micrometer observations cho vector store operation, còn metric candidate/selected cần được instrument ở application layer bằng `DistributionSummary`, `Counter` và custom `Observation`. Ghi sample 0, giữ metric label có cardinality thấp và không log document body giúp SPRING_AI_RAG phát hiện retrieval rỗng, điều tra selection và theo dõi pipeline mà vẫn bảo vệ dữ liệu.

## Tài liệu tham khảo

- [Spring AI Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI Reference: Metrics](https://docs.spring.io/spring-ai/reference/observability/metrics.html)
- [Spring AI Reference: VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Boot Reference: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer Documentation: Distribution Summary](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Micrometer Documentation: Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
