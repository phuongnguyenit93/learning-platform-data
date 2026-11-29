# Phát hành chỉ mục mới rồi chuyển lưu lượng có kiểm chứng

Trong hệ thống Retrieval-Augmented Generation (RAG), thay đổi embedding model, cách chia chunk, metadata schema hoặc corpus có thể làm thay đổi kết quả truy xuất. Nếu cập nhật trực tiếp index đang phục vụ, ứng dụng có thể gặp trạng thái dữ liệu nửa cũ nửa mới, vector không tương thích hoặc chất lượng retrieval giảm mà không có đường quay lại an toàn.

Một quy trình phát hành có kiểm chứng tạo index mới bên cạnh index hiện tại, nạp và đánh giá dữ liệu trong môi trường độc lập, chạy thử bằng lưu lượng quan sát, rồi mới chuyển dần request sang index mới. Cách triển khai thường được gọi là blue-green index deployment. Index đang phục vụ là blue; index ứng viên là green. Sau khi green đạt điều kiện, ứng dụng chuyển traffic sang green bằng một thay đổi định tuyến có kiểm soát.

Trong module SPRING_AI_RAG, index là một phần của hợp đồng dữ liệu và mô hình: embedding model, dimension, preprocessing, chunking, metadata, tenant/ACL policy và cấu hình retrieval phải tương thích với nhau. Phát hành index vì vậy cần phối hợp ingestion, evaluation, application routing, observability và kế hoạch rollback.

## Mục tiêu và phạm vi phát hành

Một lần phát hành index có thể thay đổi một hoặc nhiều thành phần:

- Corpus tài liệu hoặc phiên bản nguồn.
- Parser, chuẩn hóa văn bản, chunk size và overlap.
- Embedding model, model revision, tokenizer hoặc vector dimension.
- Metadata schema, source identity, tenant ID và ACL fields.
- Vector database collection/index, distance metric hoặc index parameters.
- Retrieval configuration như filter, topK, hybrid search và reranking.

Nên ghi rõ thay đổi nào thuộc release. Nếu cùng lúc thay corpus, embedding, chunking và reranker, kết quả tốt/xấu khó quy về nguyên nhân. Với thay đổi lớn, tách thành các release nhỏ hoặc tạo evaluation baseline cho từng cấu hình.

Một release chỉ được coi là sẵn sàng khi:

1. Index được xây dựng đầy đủ từ một corpus snapshot có thể truy nguyên.
2. Metadata bắt buộc và tenant/ACL filter được xác minh.
3. Retrieval evaluation đạt ngưỡng đã định.
4. End-to-end RAG evaluation không suy giảm ngoài ngưỡng cho phép.
5. Latency, throughput và lỗi nằm trong giới hạn vận hành.
6. Có cơ chế chuyển traffic và rollback đã được thử nghiệm.

## Kiến trúc blue-green cho RAG index

~~~mermaid
flowchart TD
    S["Nguồn tài liệu và change log"] --> B["Build green index"]
    B --> V["Structural validation"]
    V --> E["Retrieval và RAG evaluation"]
    E --> G{"Release gates đạt?"}
    G -->|"Không"| H["Giữ blue, sửa hoặc hủy green"]
    G -->|"Có"| W["Shadow traffic / canary"]
    W --> C{"Runtime metrics đạt?"}
    C -->|"Không"| R["Rollback về blue"]
    C -->|"Có"| A["Atomic traffic cutover"]
    A --> M["Theo dõi green"]
    M --> D{"Có regression?"}
    D -->|"Có"| R
    D -->|"Không"| K["Giữ blue trong rollback window"]
    K --> X["Retire blue sau khi hết thời hạn"]
~~~

Blue và green nên là hai collection/index hoặc hai namespace độc lập. Cả hai có thể dùng chung VectorStore service nhưng phải có định danh index rõ ràng và không ghi đè dữ liệu của nhau trong lúc build.

Một registry hoặc routing configuration xác định index nào đang phục vụ. Ứng dụng phải đọc quyết định này theo cách nhất quán. Nếu nhiều instance giữ cấu hình trong cache, cần cơ chế refresh/version hoặc một routing service trung tâm để tránh một phần traffic dùng blue và phần còn lại dùng green ngoài chủ đích.

Không phải vector database nào cũng có alias hoặc atomic rename giống nhau. Nếu backend hỗ trợ alias switch nguyên tử, có thể dùng alias làm điểm cutover. Nếu không, dùng một index registry/configuration pointer có thao tác cập nhật nguyên tử. Phần API alias, collection management và snapshot là adapter phụ thuộc nhà cung cấp; Spring AI cung cấp abstraction truy xuất vector, không chuẩn hóa toàn bộ vòng đời index của mọi backend.

## Xác định release manifest

Trước khi build, tạo manifest mô tả chính xác index cần phát hành. Đây là metadata do ứng dụng/đội vận hành quản lý, không phải schema bắt buộc của Spring AI.

~~~yaml
releaseId: rag-index-2026-11-28-01
indexName: knowledge-green-2026-11
corpusSnapshot: docs-snapshot-2026-11-28T02-00Z
embedding:
  provider: approved-embedding-provider
  model: embedding-model-v2
  revision: model-revision-17
  dimensions: 1024
preprocessing:
  parserVersion: parser-4
  normalizationVersion: normalize-3
  chunkerVersion: chunker-5
  chunkSize: 800
  chunkOverlap: 120
metadataSchemaVersion: 3
aclPolicyVersion: 5
retrievalConfigVersion: 8
expectedDocuments: 125000
expectedChunks: 642000
~~~

Giá trị trên chỉ minh họa. Trong release thật, ghi đúng provider/model revision, dimension, snapshot ID, thời điểm, parser, chunker và policy version đã sử dụng.

Manifest giúp tái tạo index, phát hiện hai index cùng tên nhưng được build từ cấu hình khác nhau, so sánh evaluation giữa các release và kiểm tra ứng dụng có đang dùng embedding model tương thích với index không. Không lưu credential hoặc dữ liệu nhạy cảm trong manifest. Mỗi index cần một manifest bất biến và có thể truy cập khi audit.

## Bước 1: Chụp corpus snapshot và xác định điểm nhất quán

Index mới phải đại diện cho một trạng thái dữ liệu xác định. Nếu quá trình build kéo dài trong khi tài liệu vẫn được thêm, sửa và xóa, index có thể thiếu thay đổi mới hoặc chứa dữ liệu từ các thời điểm không đồng nhất.

### Snapshot bất biến

Tạo snapshot corpus tại một watermark hoặc thời điểm xác định rồi build green từ snapshot đó. Cách này dễ tái lập và phù hợp khi nguồn dữ liệu có snapshot/version rõ ràng. Sau khi build, xử lý các thay đổi phát sinh kể từ watermark bằng change log hoặc delta ingestion trước khi cutover.

### Snapshot cộng change log

Ghi nhận watermark ban đầu W0, build green từ snapshot tại W0, rồi phát lại các sự kiện tạo/sửa/xóa sau watermark theo thứ tự. Trước cutover, chờ green bắt kịp một watermark mới W1.

~~~mermaid
sequenceDiagram
    participant Source as Document source
    participant Log as Change log
    participant Build as Green index builder
    participant Blue as Blue index
    participant Green as Green index
    Source->>Log: Capture watermark W0
    Log->>Build: Snapshot at W0
    Build->>Green: Bulk ingest snapshot
    Source->>Log: Changes after W0
    Log->>Green: Replay create/update/delete events
    Log->>Blue: Continue normal updates
    Log->>Build: Replay until watermark W1
    Build->>Green: Apply delta through W1
~~~

Change event nên có event ID, source ID, version, operation và sequence/watermark. Consumer cần idempotent để replay không tạo duplicate. Với delete, cần tombstone hoặc thao tác xóa theo identity; nếu chỉ replay upsert, tài liệu đã xóa có thể sống lại trong green.

### Tạm dừng ghi trong cửa sổ cutover

Với hệ thống nhỏ hoặc có thể bảo trì, tạm dừng ingestion ngắn, hoàn tất delta, kiểm tra watermark và chuyển traffic. Cách này đơn giản nhưng cần truyền thông và kiểm soát độ dài maintenance window.

| Chiến lược | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|
| Snapshot bất biến | Dễ tái lập và kiểm tra | Dữ liệu có thể cũ nếu build lâu |
| Snapshot + change log | Giảm độ cũ và hỗ trợ cutover liên tục | Cần event ordering, idempotency, tombstone |
| Tạm dừng ghi | Đơn giản, dễ xác minh nhất quán | Có downtime hoặc ingestion backlog |

Không cutover chỉ dựa vào số document. Cần xác nhận green đã áp dụng đủ thay đổi nguồn tới watermark đã công bố.

## Bước 2: Tạo index green riêng biệt

Tạo collection/index mới bằng API quản trị của vector database. Cấu hình phải khớp manifest, đặc biệt:

- Vector dimension.
- Distance metric.
- Metadata fields và kiểu dữ liệu filter.
- Index parameters và replication.
- Tenant/ACL fields.
- Quyền truy cập database và encryption.

Ví dụ giao diện quản trị do ứng dụng định nghĩa:

~~~java
public record IndexDefinition(
        String indexName,
        int dimensions,
        String distanceMetric,
        int metadataSchemaVersion
) {}

public interface VectorIndexAdmin {

    void create(IndexDefinition definition);

    boolean exists(String indexName);

    void delete(String indexName);

    void validateSchema(IndexDefinition definition);
}
~~~

VectorIndexAdmin là adapter ứng dụng; hiện thực nó bằng API của vector database đang dùng. Không giả định VectorStore có phương thức chuẩn để tạo, đổi tên hoặc xóa collection.

Trước khi ingest, kiểm tra green không phải index đang active và không chứa dữ liệu của release khác. Dùng release ID để đặt tên hoặc tag index, đồng thời ghi manifest gắn với index đó.

## Bước 3: Build dữ liệu và embedding

Quá trình build green cần chạy đúng preprocessing và embedding configuration của manifest:

1. Đọc corpus snapshot.
2. Parse và chuẩn hóa nội dung.
3. Tách tài liệu thành chunk theo phiên bản chunker.
4. Gán metadata source, version, tenant và ACL.
5. Tạo embedding bằng model/revision đã khai báo.
6. Upsert batch vào green index.
7. Replay các thay đổi sau snapshot watermark.
8. Ghi nhận số lượng, lỗi và watermark hoàn tất.

### Kiểm tra tương thích embedding

Vector trong index phải được tạo bởi embedding model và preprocessing tương thích. Không truy vấn index bằng vector của model khác chỉ vì dimension giống nhau. Hai model có thể cùng dimension nhưng vector space khác nhau.

Nếu đổi embedding model:

- Tạo index mới và re-embed toàn bộ corpus.
- Không trộn vector cũ/mới trong cùng index trừ khi backend và thiết kế đã hỗ trợ rõ việc phân vùng model.
- Cập nhật query embedding cùng thời điểm với routing index.
- Ghi model revision và dimension trong manifest.
- Đánh giá Recall@K, MRR, nDCG và latency trước cutover.

### Kiểm tra metadata bảo mật

Mọi chunk phải có metadata bắt buộc trước khi ghi:

- tenantId được gán từ nguồn tin cậy.
- sourceId và source version ổn định.
- Chunk locator hoặc ID có thể truy nguyên.
- ACL/visibility fields hợp lệ.
- Trường ngày hiệu lực/freshness nếu truy vấn có dùng.

Không cho tài liệu tự khai báo tenant hoặc quyền đọc. Nếu metadata thiếu tenant/ACL, đưa record vào quarantine hoặc fail build theo policy; không mặc định tài liệu đó là public.

### Batch, retry và idempotency

Batch ingestion nên có giới hạn theo khả năng embedding provider và vector database. Khi retry, dùng document ID ổn định từ tenant, source, version và chunk locator để upsert cùng một chunk thay vì tạo bản sao mới.

Theo dõi số tài liệu đọc được, số chunk tạo ra, số embedding thành công/thất bại, số record upsert, số record bị quarantine, số sự kiện delta đã áp dụng và watermark cuối cùng. Không đánh dấu green là ready khi có lỗi ingest chưa được giải quyết hoặc khi số lượng sai khác không có giải thích.

## Bước 4: Structural validation

Trước khi chạy quality evaluation, xác nhận index có cấu trúc hợp lệ.

| Kiểm tra | Cách xác minh | Điều kiện đạt |
|---|---|---|
| Index tồn tại | API admin/health check | Có thể truy vấn và đúng release ID |
| Dimension | Schema hoặc metadata backend | Bằng dimension trong manifest |
| Số record | Count theo tenant/source | Khớp expected count hoặc sai lệch có giải thích |
| Metadata bắt buộc | Scan hoặc aggregate | Không thiếu tenant/source/version/ACL fields |
| Tenant isolation | Query kiểm thử theo từng tenant | Không có kết quả chéo tenant |
| ACL | Test principal owner/non-owner | Chỉ trả document được phép |
| Source version | Đối chiếu snapshot | Không có phiên bản ngoài phạm vi |
| Delete/tombstone | Đối chiếu change log | Record đã xóa không còn được truy xuất |
| Embedding errors | Job report | Không có lỗi chưa xử lý vượt ngưỡng |
| Query compatibility | Query embedding smoke test | Không có dimension/model mismatch |

Count không phải bằng chứng duy nhất. Một index có đúng số chunk vẫn có thể thiếu một nguồn quan trọng và chứa duplicate. Nên đối chiếu cả số lượng theo tenant, source, version và các ID mẫu.

## Bước 5: Retrieval evaluation và end-to-end evaluation

### Retrieval evaluation

Dùng một tập query có nhãn và tập tài liệu liên quan đã được xác định. Chạy cùng test set trên blue và green.

Các chỉ số có thể gồm:

- Recall@K: tỷ lệ bằng chứng liên quan được tìm thấy trong top K.
- Precision@K: tỷ lệ candidate trong top K thực sự liên quan.
- MRR: vị trí của kết quả liên quan đầu tiên.
- nDCG@K: chất lượng thứ hạng khi relevance có nhiều mức.
- Filter correctness: số lần trả về tài liệu ngoài tenant/ACL.
- Freshness: khả năng truy xuất phiên bản nguồn mong muốn.

Không chỉ so sánh một điểm trung bình. Tách kết quả theo tenant, loại câu hỏi, nguồn tài liệu, ngôn ngữ và mức độ khó để phát hiện nhóm bị suy giảm.

### End-to-end RAG evaluation

Retrieval tốt chưa chắc tạo câu trả lời tốt. Chạy toàn bộ pipeline với cùng chat model, prompt và generation settings nếu mục tiêu là cô lập ảnh hưởng của index.

Đo correctness và completeness, groundedness/faithfulness, citation accuracy và source coverage, refusal khi không có đủ bằng chứng, tỷ lệ câu trả lời có thông tin cũ, token input/output và cost per successful answer.

Nếu release đồng thời thay embedding và chat model, phải có baseline để tách ảnh hưởng từng thay đổi hoặc ghi rõ đây là release tổng hợp.

### Release gates

Đặt ngưỡng trước khi xem kết quả, ví dụ:

| Gate | Ví dụ điều kiện |
|---|---|
| Structural | Không thiếu metadata bảo mật; dimension đúng; delta tới watermark |
| Security | Không có cross-tenant/ACL violation |
| Retrieval | Recall@10 không giảm quá ngưỡng được duyệt |
| Answer quality | Groundedness và correctness đạt ngưỡng |
| Citation | Không tăng citation sai hoặc nguồn không tồn tại |
| Performance | p95 latency trong SLA |
| Reliability | Error/timeout dưới ngưỡng |

Các con số ngưỡng phải do đội sản phẩm/vận hành xác định theo SLA và rủi ro. Không dùng ví dụ minh họa làm tiêu chuẩn chung cho mọi hệ thống.

## Bước 6: Chạy shadow traffic

Shadow traffic gửi bản sao request tới green để đo hành vi nhưng chỉ trả response từ blue cho người dùng. Cần bảo đảm shadow request không tạo side effect như ghi hội thoại, gọi tool có tác động, gửi email hoặc cập nhật dữ liệu.

Trong shadow mode:

- Chạy cùng query và tenant/ACL principal.
- Dùng cùng corpus policy và các filter bảo mật.
- Chỉ so sánh metadata, ranking, latency và chất lượng theo sampling plan.
- Không ghi raw prompt/context vào log nếu có dữ liệu nhạy cảm.
- Không để shadow response được trả tới client.
- Giới hạn concurrency và quota để tránh làm quá tải provider.

Shadow giúp phát hiện lỗi runtime và khác biệt ranking trên traffic thật. Tuy nhiên, nó không thay thế evaluation có nhãn vì không phải request production nào cũng có ground truth.

## Bước 7: Canary và chuyển traffic

Sau khi shadow đạt yêu cầu, chuyển một tỷ lệ nhỏ request sang green. Có thể route theo phần trăm traffic, tenant allowlist hoặc cohort người dùng. Quy tắc phải xác định rõ và ổn định trong thời gian đo.

| Giai đoạn | Traffic green | Mục tiêu |
|---|---:|---|
| Shadow | 0% response traffic | So sánh runtime, không ảnh hưởng response |
| Canary 1 | 1% | Kiểm tra lỗi nghiêm trọng và policy |
| Canary 2 | 5% | Đo latency và chất lượng ở tải thực |
| Canary 3 | 25% | Kiểm tra capacity và khác biệt theo cohort |
| Broad rollout | 50% | Xác nhận ổn định khi tải tăng |
| Full cutover | 100% | Green trở thành index phục vụ |

Tỷ lệ và thời gian mỗi giai đoạn là ví dụ. Chỉ tăng traffic khi đủ số request và đủ thời gian quan sát để phát hiện lỗi hiếm, theo mùa hoặc theo tenant.

### Không chia traffic theo cách làm sai quyền

Router chỉ chọn index version. Tenant và ACL filter vẫn được xây dựng từ principal đã xác thực, độc lập với index routing. Không route tenant A sang index có dữ liệu tenant B vì một cấu hình canary sai.

Nếu canary theo tenant, chọn tenant cohort từ allowlist được quản lý phía server. Nếu canary theo user/request, dùng hash ổn định để một cohort không nhảy qua lại giữa blue và green trong cùng giai đoạn. Tuy nhiên, mọi request vẫn phải qua cùng authorization policy.

### Routing abstraction trong Spring AI

Spring AI có thể dùng nhiều bean VectorStore được cấu hình cho từng index. Việc chọn bean được đặt trong một resolver của ứng dụng:

~~~java
public enum IndexVersion {
    BLUE,
    GREEN
}

public record IndexRoute(
        IndexVersion version,
        String indexName,
        String releaseId
) {}

public interface ActiveIndexRegistry {
    IndexRoute currentRoute();
}

public interface VersionedVectorStoreResolver {
    org.springframework.ai.vectorstore.VectorStore resolve(
            IndexRoute route);
}
~~~

Resolver ánh xạ route tới VectorStore đã được cấu hình với collection tương ứng. Cách cấu hình collection name phụ thuộc provider starter và backend. Không tự tạo collection bằng cách đổi property nếu provider không hỗ trợ đổi cấu hình runtime.

Một retriever chọn index cho mỗi request:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RoutedRetriever {

    private final ActiveIndexRegistry indexRegistry;
    private final VersionedVectorStoreResolver stores;
    private final CurrentPrincipal currentPrincipal;

    public RoutedRetriever(
            ActiveIndexRegistry indexRegistry,
            VersionedVectorStoreResolver stores,
            CurrentPrincipal currentPrincipal) {
        this.indexRegistry = indexRegistry;
        this.stores = stores;
        this.currentPrincipal = currentPrincipal;
    }

    public List<Document> retrieve(String query, int topK) {
        TenantPrincipal principal = currentPrincipal.require();
        IndexRoute route = indexRegistry.currentRoute();
        VectorStore vectorStore = stores.resolve(route);

        String filter = TenantFilter.forPrincipal(principal);
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .filterExpression(filter)
                .build();

        List<Document> documents = vectorStore.similaritySearch(request);
        TenantFilter.verify(principal, documents);
        return documents;
    }
}
~~~

TenantFilter.forPrincipal và TenantFilter.verify là logic bảo mật của ứng dụng; ví dụ tách riêng để nhấn mạnh rằng đổi index không được bỏ qua tenant/ACL scope. Mỗi request nên chụp một IndexRoute bất biến và dùng nó xuyên suốt retrieval, rerank và citation để tránh đổi index giữa chừng.

### Cutover nguyên tử

Không cập nhật active index bằng nhiều thao tác rời rạc như đổi VectorStore, đổi embedding model và đổi cache key theo thứ tự tùy ý. Tạo một release route chứa tất cả cấu hình tương thích:

~~~java
public record ActiveRagRelease(
        String releaseId,
        String indexName,
        String embeddingModelId,
        int embeddingDimensions,
        String metadataSchemaVersion,
        String retrievalConfigVersion
) {}

public interface RagReleaseRegistry {
    ActiveRagRelease getActive();

    // Thực hiện compare-and-set hoặc cập nhật nguyên tử tại registry.
    boolean activate(
            String expectedReleaseId,
            ActiveRagRelease nextRelease);
}
~~~

Cutover dùng compare-and-set để tránh hai tiến trình release đồng thời ghi đè quyết định của nhau. Nếu registry không hỗ trợ compare-and-set, dùng transaction hoặc cơ chế lock có kiểm soát. Route mới phải trỏ tới index đã validated và embedding model tương thích.

Với nhiều instance ứng dụng, cần đảm bảo chúng nhận cùng release ID. Có thể dùng centralized registry, config store có version hoặc event invalidation. Theo dõi số instance đã nhận route mới trước khi coi rollout hoàn tất.

## Bước 8: Theo dõi sau cutover

Sau khi chuyển traffic, quan sát theo release ID và index version:

| Nhóm | Chỉ số |
|---|---|
| Traffic | Request count theo blue/green, tenant và cohort |
| Retrieval | Candidate count, empty result rate, Recall proxy, top source distribution |
| Security | Cross-tenant/ACL violation, filter missing, authorization rejection |
| Quality | Feedback, groundedness sample, citation accuracy, refusal rate |
| Latency | Retrieval p50/p95/p99, end-to-end latency, embedding latency |
| Reliability | Error, timeout, retry, provider/vector DB availability |
| Cost | Embedding cost, rerank cost, model tokens, storage và compute |
| Freshness | Applied watermark, ingestion lag, stale document count |

Dashboard cần phân biệt release ID, embedding model, corpus snapshot và retrieval config. Nếu chỉ gắn metric với service name, khó xác định regression bắt đầu từ index nào.

Không ghi raw document content hoặc prompt nhạy cảm vào metric label. Dùng low-cardinality labels như release ID, provider, route stage và error category; tenant ID chỉ được ghi theo chính sách observability và cần tránh tạo cardinality quá cao.

## Bước 9: Rollback có kiểm soát

Nếu green gây lỗi nghiêm trọng, chuyển active route về blue. Rollback nên là thao tác đổi pointer/alias đã được chuẩn bị trước, không phải build lại index cũ.

Các bước:

1. Dừng tăng traffic green và xác nhận điều kiện rollback.
2. Giữ lại bằng chứng sự cố: release ID, trace ID, metric và config version.
3. Chuyển active release pointer về blue bằng thao tác nguyên tử.
4. Xác nhận các application instance đã nhận route blue.
5. Kiểm tra truy xuất, ACL, citation và latency trên blue.
6. Tạm dừng hoặc điều chỉnh ingestion delta để hai index không lệch không kiểm soát.
7. Ghi nhận green ở trạng thái quarantined/failed; không xóa ngay.
8. Phân tích nguyên nhân, sửa và phát hành lại bằng release ID mới.

### Giữ blue trong rollback window

Không xóa blue ngay sau khi green nhận 100% traffic. Giữ index cũ đủ lâu để rollback khi lỗi hiếm xuất hiện sau peak traffic, đối chiếu câu trả lời và retrieval result, phục hồi khi phát hiện lỗi dữ liệu hoặc ACL muộn, và xác minh các job downstream đã chuyển sang release mới.

Trong thời gian giữ blue, xác định có tiếp tục đồng bộ delta hay đóng băng blue. Nếu cần rollback về dữ liệu mới nhất, blue phải nhận delta tương ứng; nếu không, rollback sẽ quay về corpus cũ hơn. Nếu blue đóng băng, runbook phải nêu rõ độ cũ tối đa và cách cập nhật sau khi quay lại.

### Tình huống cần rollback ngay

- Phát hiện bất kỳ tài liệu cross-tenant hoặc ACL violation nào.
- Embedding dimension/model mismatch gây lỗi truy vấn.
- Empty result hoặc retrieval error tăng vượt ngưỡng.
- p95/p99 latency vượt SLA kéo dài.
- Citation trỏ tới source/version không tồn tại.
- Ingestion delta bị mất hoặc thứ tự event không thể phục hồi.
- Answer quality giảm rõ rệt trên nhóm câu hỏi quan trọng.

Với sự cố bảo mật, dừng traffic green ngay, ghi security event tối thiểu cần thiết và điều tra phạm vi dữ liệu đã được trả về. Không chờ hết thời gian quan sát canary.

## Bước 10: Retire index cũ

Chỉ retire blue khi rollback window đã kết thúc, green ổn định qua peak load và chu kỳ vận hành cần thiết, không còn ứng dụng/job nào tham chiếu blue, snapshot và manifest của blue đã được lưu theo retention policy, và đã có phê duyệt xóa dữ liệu theo chính sách.

Trước khi xóa, kiểm tra index name/ID từ registry để tránh xóa nhầm active index. API xóa là thao tác phụ thuộc backend; chỉ gọi sau khi đã xác minh index không còn được route. Có thể chuyển blue sang read-only hoặc archive trong một khoảng thời gian trước khi xóa vật lý.

## Runbook phát hành mẫu

| Giai đoạn | Người/nhóm chịu trách nhiệm | Bằng chứng phải lưu |
|---|---|---|
| Đề xuất release | Owner RAG | Release ID, lý do và phạm vi thay đổi |
| Snapshot corpus | Data/ingestion | Snapshot ID và watermark |
| Build green | Platform/AI engineering | Job report, manifest, error count |
| Structural validation | Data/platform | Schema, count, ACL và tenant test |
| Offline evaluation | AI quality | Retrieval và answer evaluation report |
| Shadow/canary | SRE + product | Traffic split, metrics, sampled comparison |
| Cutover | Release owner | Active release ID trước/sau |
| Post-release monitoring | SRE + RAG owner | Dashboard và incident record |
| Rollback/retire | Release owner | Decision log và retention evidence |

### Checklist trước khi chuyển traffic

- [ ] Green được tạo độc lập và không ghi đè blue.
- [ ] Manifest ghi corpus snapshot, model revision, dimension và preprocessing.
- [ ] Ingestion delta đã bắt kịp watermark mục tiêu.
- [ ] Không còn lỗi embedding/upsert chưa được xử lý.
- [ ] Metadata tenant, source, version và ACL fields đầy đủ.
- [ ] Vector dimension và distance metric đúng.
- [ ] Integration test xác nhận tenant isolation và document ACL.
- [ ] Retrieval evaluation đạt release gate.
- [ ] End-to-end RAG evaluation đạt ngưỡng.
- [ ] Shadow traffic không tạo side effect và không gây quá tải.
- [ ] Canary route có thể quan sát và dừng nhanh.
- [ ] Cache key có release/index version phù hợp.
- [ ] Rollback route đã được thử nghiệm.
- [ ] Blue được giữ trong rollback window.

### Checklist sau cutover

- [ ] Tất cả instance đã nhận active release ID mới.
- [ ] Traffic split thực tế khớp cấu hình.
- [ ] Không có security/ACL violation.
- [ ] Error rate, p95/p99 và empty result rate trong ngưỡng.
- [ ] Freshness watermark tiếp tục tiến.
- [ ] Citation và feedback được kiểm tra.
- [ ] Chi phí embedding, retrieval và generation không vượt ngân sách.
- [ ] Quyết định retire blue được ghi lại sau rollback window.

## Lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Rebuild trực tiếp index đang active | Người dùng thấy index thiếu hoặc nửa mới nửa cũ | Build blue-green độc lập |
| Chỉ so sánh số chunk | Bỏ sót metadata sai, duplicate và retrieval regression | Structural validation theo source/tenant/version và evaluation |
| Đổi embedding model nhưng giữ query embedding cũ | Vector space không tương thích | Route index cùng model revision |
| Snapshot không có watermark | Không biết thay đổi nào bị bỏ sót | Snapshot cộng change log hoặc maintenance window |
| Không replay delete event | Tài liệu đã xóa xuất hiện trở lại | Tombstone và idempotent delta processing |
| Chỉ test filter bằng mock | Không chứng minh backend thực thi ACL | Integration test với vector database thật |
| Canary không cố định cohort | So sánh nhiễu, request cùng user đổi index liên tục | Hash ổn định hoặc tenant allowlist |
| Cache không chứa release ID | Kết quả blue có thể lẫn vào request green | Version cache key hoặc invalidate có kiểm soát |
| Cutover từng thành phần riêng lẻ | Index, embedding và config lệch nhau | Activate một release descriptor nguyên tử |
| Xóa blue ngay sau cutover | Không còn đường rollback nhanh | Giữ index cũ theo rollback window |
| Rollback về blue đã quá cũ | Mất các thay đổi mới phát sinh | Đồng bộ delta hoặc ghi rõ freshness trade-off |

## Tổng kết thực hành

Phát hành index RAG an toàn cần một candidate index độc lập, manifest tái lập được, snapshot nhất quán, ingestion có idempotency và tombstone, structural validation, retrieval/end-to-end evaluation, shadow/canary traffic, cutover nguyên tử và rollback đã chuẩn bị. Tenant/ACL filter phải được giữ nguyên ở mọi index version; việc chuyển traffic không được làm thay đổi quyền truy cập.

Khi index, embedding model, metadata schema và retrieval config được quản lý như một release thống nhất, nhóm vận hành có thể nâng cấp corpus hoặc mô hình mà vẫn đo được tác động, giới hạn phạm vi lỗi và quay lại phiên bản đã biết khi cần. Đây là nền tảng để duy trì chất lượng, độ mới dữ liệu và độ tin cậy của ứng dụng Spring AI RAG trong production.
