# Đóng gói SDK riêng và công bố rõ giới hạn nhất quán với độ bền

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **SDK của một kho chuyên dụng** (vector, time-series, search, geospatial...) không nên lộ trực tiếp tới controller và service nghiệp vụ Java.
- Thiết kế **port/adapter** theo từng đường đọc, ghi, truy vấn và xóa; phân biệt **capability thực tế của nhà cung cấp** với điều ứng dụng mong muốn.
- Phân biệt rõ **write acknowledgment**, **durability**, **replica consistency**, **read-your-writes**, **index/search visibility**, **retention** và **restore/recovery**.
- Công bố contract cho dữ liệu có thể trễ hoặc chưa rõ kết quả, thay vì đổi timeout hay `not found` thành khẳng định “dữ liệu không tồn tại”.
- Xây dựng Java DTO, typed result, exception mapping, retry policy, stable operation ID, version, tombstone và checkpoint phù hợp khi SDK có thể retry hoặc request bị phát lại.
- Đánh giá **ANN/vector retrieval**: độ mới của embedding khác với **độ chính xác xấp xỉ (recall)**, nên “không tìm thấy” không nhất thiết là “không có dữ liệu”.
- Tổ chức pipeline **source of truth → outbox/CDC → specialized store**, dùng đối soát và metric để bảo đảm projection cuối cùng hội tụ.
- Kiểm thử fault injection, failover, replica lag, soft delete, TTL, checkpoint, restore và quyền truy cập tenant trên hệ thống phân tán.

## 1. Bài toán: một SDK thuận tiện có thể che giấu nhiều lời hứa sai

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** khảo sát cách ứng dụng Java truy cập MongoDB, Redis, Cassandra, Neo4j và những kho dữ liệu NoSQL khác; đồng thời lựa chọn driver và thiết kế đọc/ghi theo index, nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi.

Ở chương **Kho chuyên dụng**, một dịch vụ có thể tích hợp thêm:

- **Vector database** để tìm tài liệu tương đồng ngữ nghĩa bằng embedding.
- **Time-series database** để đọc điểm đo theo thời gian và tính rollup.
- **Search engine** để full-text search, filter, ranking, faceting.
- **Geospatial hoặc analytical store** cho truy vấn khoảng cách, vùng hoặc phân tích.

Giả sử Java service ghi hồ sơ sản phẩm vào MongoDB (nguồn có thẩm quyền), rồi gọi SDK vector store:

~~~java
var response = vectorSdk.upsert(namespace, id, embedding, metadata);
return ResponseEntity.ok("Saved");
~~~

Code trên có thể **biên dịch được** với một SDK tương ứng, nhưng trả lời được rất ít câu hỏi quan trọng:

1. `upsert` trả thành công nghĩa là request đã tới gateway, được xếp hàng, được ghi trên primary, được replication hay được flush ra lưu trữ bền vững?
2. Một `query` thực hiện ngay sau `upsert` có thấy vector mới không?
3. Việc truy vấn ANN không trả `id` có phải là bằng chứng vector chưa được lưu?
4. Khi socket timeout, server đã áp dụng ghi hay chưa?
5. Khi index bị xóa/restore hoặc embedding model thay đổi, caller biết projection đang thiếu dữ liệu thế nào?
6. Nếu lần cập nhật cũ đến sau lần mới, SDK có từ chối ghi đè không?
7. Khi xóa tài liệu nguồn, việc xóa vector được bảo đảm đến đâu?

**Một lời gọi SDK không tự định nghĩa được hợp đồng nhất quán và độ bền.** Ứng dụng phải thiết kế hợp đồng ở lớp riêng và xác minh giới hạn thực của từng provider/version/topology.

### 1.1. Sai lầm kiến trúc thường gặp

~~~text
REST Controller -> VendorVectorClient.upsert(...)
REST Controller -> VendorVectorClient.search(...)
RecommendationService -> VendorVectorClient.search(...)
DocumentService -> VendorVectorClient.delete(...)
AdminJob -> VendorVectorClient.scroll(...)
~~~

Khi client vendor bị dùng ở mọi tầng:

- `response.success()` dễ bị hiểu thành “đã bền vững và searchable”.
- Mỗi caller tự retry và tự xử lý lỗi khác nhau.
- Có nơi trả 404 khi vector search trả rỗng, nơi khác retry vô hạn.
- Lỗi thông tin tenant, namespace và SDK exception có thể rò vào HTTP API.
- Đổi version/client/provider buộc sửa cả business code.

Mục tiêu không phải chỉ “bọc một method”; cần tạo **boundary biểu đạt đúng semantics**, kể cả những thứ provider không thể bảo đảm.

### 1.2. Kiến trúc mong muốn

~~~mermaid
flowchart TB
    API[REST / gRPC / Batch callers] --> S[Application service]
    S --> P1[VectorIndexPort]
    S --> P2[TimeSeriesPort]
    S --> P3[SearchProjectionPort]
    P1 --> A1[Vector SDK adapter]
    P2 --> A2[Time-series SDK adapter]
    P3 --> A3[Search SDK adapter]
    A1 --> V[(Vector store)]
    A2 --> T[(Time-series store)]
    A3 --> X[(Search engine)]
    SRC[(Authoritative source)] --> O[Outbox / CDC]
    O --> W[Projection workers + retry / reconciliation]
    W --> P1
    W --> P2
    W --> P3
~~~

Ứng dụng dùng các port có ngôn ngữ nghiệp vụ. Adapter dùng SDK thật, ánh xạ lỗi, ghi nhận bằng chứng ACK, giới hạn tài nguyên, không tự ý nâng cấp eventual consistency thành strong consistency.

## 2. Từ vựng chính xác: “nhất quán” và “độ bền” không đồng nghĩa

### 2.1. Sáu khái niệm dễ bị trộn lẫn

| Khái niệm | Câu hỏi đúng | Điều không được suy ra |
| --- | --- | --- |
| **Acknowledgment (ACK)** | Provider đã trả xác nhận cho request ở bước nào? | Mọi replica, index hoặc backup đã theo kịp |
| **Write durability** | Dữ liệu đã qua những cơ chế chống mất mát nào? | Một query bất kỳ thấy dữ liệu ngay |
| **Read consistency** | Read thấy phiên bản nào, từ replica nào? | Dữ liệu đã nằm trên durable media |
| **Read-your-writes** | Một caller có thấy chính ghi vừa ACK không, với điều kiện gì? | Mọi caller/region/index đều thấy |
| **Search visibility** | Tài liệu/vector đã vào tập dữ liệu truy vấn được chưa? | Search xấp xỉ chắc chắn trả đúng item |
| **Recovery / retention** | Sau crash/restore/TTL, dữ liệu nào còn? | Bản sao hiện tại là backup độc lập |

Với một kho dữ liệu, nhiều bảo đảm có thể cùng đúng **ở các phạm vi khác nhau**. Ví dụ: ghi được ACK trên một primary nhưng một read replica vẫn chậm; hoặc dữ liệu đã bền vững nhưng index phục vụ tìm kiếm chưa refresh.

### 2.2. Nhất quán là tập các thuộc tính, không phải một công tắc

Các khái niệm thường gặp:

- **Eventual consistency:** khi ngừng cập nhật và không có lỗi kéo dài, các bản sao/projection được kỳ vọng dần hội tụ theo contract; **không có bound cụ thể** trừ khi provider/SLO công bố.
- **Strong/linearizable read trong một phạm vi:** một lần đọc phù hợp semantics thời gian thực đối với các ghi đã hoàn tất theo mô hình nhà cung cấp; có thể chỉ áp dụng cho từng key, operation, region hoặc API.
- **Read-your-writes:** đọc sau ghi của cùng caller nhìn thấy ghi của mình khi giữ các điều kiện causal/session/routing cần thiết.
- **Monotonic reads:** các lần đọc liên tiếp của cùng observer không lùi về phiên bản cũ hơn, khi hệ thực sự hỗ trợ hoặc ứng dụng giữ version barrier.
- **Causal consistency:** các thao tác có quan hệ nhân quả được quan sát theo trật tự phù hợp; không đồng nghĩa mọi hệ khác nhau cùng transaction.
- **Snapshot consistency:** nhiều read cùng tham chiếu một snapshot nhất quán; không được giả định cho các page hoặc store khác nhau.

Không đặt một enum `STRONG` rồi mặc định tất cả vector query, time-series aggregation và search index có cùng semantics.

### 2.3. Độ bền là câu hỏi về thất bại nào hệ chịu được

Những cơ chế thường được quảng bá:

- Ghi vào **bộ nhớ đệm** trên node.
- Ghi vào **write-ahead log/commit log/translog**.
- Đồng bộ lên **durable media**.
- **Replicate** tới các node/availability zone.
- **Snapshot/backup** ra vùng lưu trữ độc lập.
- **Cross-region replication** hoặc disaster recovery.

Mỗi cơ chế xử lý một nhóm failure mode khác nhau:

~~~text
Process crash
    != node disk loss
    != availability-zone outage
    != region outage
    != accidental delete
    != logical corruption
    != restore từ backup cũ
~~~

Không suy từ “3 replicas” rằng bản ghi vẫn có thể phục hồi sau khi một operator xóa nhầm mọi bản sao và xóa cả snapshot; replication **không tự thay thế** backup/point-in-time recovery.

### 2.4. ACK không đồng nghĩa searchable

~~~mermaid
sequenceDiagram
    participant A as Java adapter
    participant G as Store gateway
    participant W as Write path
    participant I as Index refresh / replica
    A->>G: upsert id=v42
    G->>W: validate / append / enqueue
    W-->>G: write ACK theo provider contract
    G-->>A: response success
    Note over A,G: Chỉ biết bằng chứng ACK ở mức đã công bố
    W->>I: asynchronous index / replication
    I-->>A: sau đó mới có thể read/search visible
~~~

Đây là một mô hình tổng quát. Một số provider hỗ trợ chế độ đồng bộ/flush/wait-for-ready mạnh hơn; provider khác chỉ báo “accepted for processing”. **Chỉ ghi nhận bảo đảm nào đã xác minh từ API, cấu hình và thực nghiệm.**

## 3. Vì sao kho chuyên dụng cần hợp đồng riêng?

### 3.1. Vector store: kết quả truy vấn phụ thuộc nhiều thứ hơn dữ liệu tồn tại

Một truy vấn vector:

~~~text
semanticSearch(
  tenant=factory-a,
  embeddingModel=manual-v3,
  queryVector=...,
  topK=10,
  threshold=0.82
)
~~~

trả rỗng có thể bởi:

1. Không có dữ liệu phù hợp trong namespace.
2. Dữ liệu chưa được index/search-visible.
3. Vector vừa ghi nhưng thuộc model version khác hoặc số chiều khác.
4. Metadata filter loại tất cả candidates.
5. Tìm kiếm **Approximate Nearest Neighbor (ANN)** bỏ sót candidate dù nó tồn tại.
6. Score threshold quá cao.
7. Replica/region đang chậm hoặc shard chưa sẵn sàng.
8. TTL/deletion policy đã loại dữ liệu.

Vì vậy **`topK=[]` không có nghĩa dữ liệu gốc không tồn tại**. ANN **recall** là vấn đề độ chính xác thuật toán truy hồi, tách khỏi consistency giữa bản sao.

### 3.2. Time-series store: điểm đo theo thời gian sự kiện hay thời gian ghi?

Một thiết bị có:

~~~text
eventTime     = 2026-11-29T08:30:00Z
ingestedAt    = 2026-11-29T08:32:12Z
sourceVersion = 117
value         = 43.2
~~~

Một query đọc cửa sổ 08:30 có thể thay đổi sau khi sự kiện đến muộn. Nếu hệ rollup mỗi phút, aggregated value có thể trễ hơn raw events; một lần write ACK không chứng minh mọi rollup đã cập nhật.

Khái niệm cần công bố:

- Raw write ACK và dữ liệu đã vào index/query engine hay chưa.
- Late-arriving data window và out-of-order handling.
- Retention của raw samples vs downsample/rollup.
- Duplicate point semantics: overwrite, merge, append hay reject theo provider.
- Timezone, timestamp precision và series/tag cardinality.
- Replica/cluster failover và phạm vi read consistency thực tế.

### 3.3. Search engine: write ACK, refresh và full-text search

Một `index` thành công có thể không hiện ra trong `_search` cho đến sau refresh. Bulk request có thể **HTTP 200 nhưng một số items status=400/409/429**. `refresh=wait_for` nếu được hỗ trợ chỉ giải quyết một phần **search visibility**, không có nghĩa mọi replica/backup hoàn tất mọi bước.

Adapter search phải phân biệt **request-level failure**, **per-item failure** và **index visibility**, không chỉ trả `boolean success`.

### 3.4. Geospatial/analytical stores: phép đo còn là dữ liệu suy diễn

Một geospatial index có thể dùng cấu trúc cell/tiles và độ chính xác không gian khác nhau. Một analytical store có thể xử lý micro-batch hoặc ingest streaming và trả kết quả theo watermark.

Cần ghi rõ:

- Độ chính xác/tolerance của phép tính hoặc truy vấn.
- Data freshness và checkpoint ingestion.
- Query timeout, max result size và resource quota.
- Sự thay đổi schema, sampling, materialized view, rollup.

Không coi “không có điểm trong vùng” ở một index trễ hoặc thuật toán approximate là chứng minh không có thiết bị thực tại vùng đó.

### 3.5. Tách ba trục chất lượng

| Trục | Ví dụ ở vector store | Ví dụ ở time-series |
| --- | --- | --- |
| **Freshness/consistency** | Vector v42 đã searchable chưa? | Reading lúc 08:30 đã được ingest chưa? |
| **Durability/recoverability** | Sau node loss/restore vector còn không? | Raw points có được restore trong RPO không? |
| **Quality/accuracy** | ANN recall, embedding model | Rollup accuracy, sampling và late events |

Một nhà cung cấp đạt 99,9% recall không tự hứa dữ liệu vừa upsert đã visible; một nhà cung cấp ghi bền vững cũng không tự bảo đảm model embedding trả kết quả chính xác.

## 4. Capability matrix: không đánh đồng các nhà cung cấp

### 4.1. Tạo bảng khả năng trước khi code

Các câu hỏi phải trả lời **cho từng provider, phiên bản và topology**:

| Capability | Câu hỏi cần xác minh |
| --- | --- |
| Primary key lookup | Có đọc chính xác theo ID không, và read consistency là gì? |
| Query/read consistency | Có chế độ strong, session/causal, hoặc chỉ eventual? Phạm vi? |
| Write acknowledgment | Trả success khi enqueue, primary commit, quorum, flush, hay điều kiện khác? |
| Async indexing | Search visibility có delay/watermark hoặc wait-for-visible API không? |
| Conditional mutation | Có version/CAS/compare-and-set không? |
| Idempotency token | Provider có giữ token không; giữ bao lâu và theo scope nào? |
| Bulk errors | Có trả kết quả **từng item** không? Nếu lỗi transport thì sao? |
| Duplicate writes | Upsert trùng ID overwrite, append hay tạo thêm bản ghi? |
| Delete semantics | Delete ACK, tombstone, TTL, backup/restore có khác nhau không? |
| Replica/region | Ghi/đọc đặt ở node/region nào; replication đồng bộ hay bất đồng bộ? |
| Backup and restore | RPO/RTO, frequency và restore test? |
| Ingest/query quotas | Item size, vector dimensions, rate, bytes, concurrency, timeout? |
| Security | Namespace/tenant isolation, RBAC, encryption, network policies? |
| Observability | Có request ID, operation status, lag, cursor/watermark, SDK metrics? |

Một capability chỉ đánh dấu **Supported** sau khi đọc tài liệu nhà cung cấp và **kiểm tra với cấu hình của hệ thống**. Nếu chưa chắc chắn, ghi **Unknown/Not guaranteed**, không tự điền `true`.

### 4.2. Ma trận ví dụ minh họa, không phải bảng tuyên bố sản phẩm thật

| Tên adapter giả định | Primary key lookup | Strong read | Async search | Conditional version | Backup do ai chịu trách nhiệm |
| --- | --- | --- | --- | --- | --- |
| `VectorProviderA` | Có | **Chưa xác minh** | Có | Chưa xác minh | Cần kiểm tra gói/dịch vụ |
| `TelemetryProviderB` | Theo series/time key | Theo contract | Có thể có rollup lag | Theo series semantics | Cần kiểm tra |
| `SearchProviderC` | Có | Không dùng một bảo đảm chung cho mọi API | Có | OCC trên một số thao tác | Cần kiểm tra |

Các nhãn trên là **placeholder kiến trúc**. Không gán bảo đảm thực cho Pinecone, Qdrant, Milvus, Weaviate, Elasticsearch, OpenSearch, InfluxDB hoặc bất kỳ dịch vụ cụ thể nào khi chưa xác nhận version và deployment.

### 4.3. Khi provider thiếu capability

Nếu một vector provider không cung cấp atomic version guard theo document:

- Serialize writes **theo aggregate key** ở một pipeline có ownership rõ.
- Dùng source version trong metadata để nhận diện stale projection.
- Có job đối soát/repair từ nguồn.
- Giới hạn duplicate/reorder trong outbox/consumer.
- Công bố rằng pipeline **không có strict per-document CAS tại sink**.

Không nên viết một lớp Java tên `StronglyConsistentVectorRepository` chỉ vì ứng dụng đã tự retry hoặc tăng thời gian chờ; tên không tạo ra khả năng mà server thiếu.

## 5. Viết hợp đồng người dùng có thể kiểm chứng

### 5.1. Một câu “eventual consistency” quá mơ hồ

So sánh:

> Dữ liệu đồng bộ gần như ngay lập tức và được lưu an toàn.

với:

> Sau khi API lưu hồ sơ nguồn trả thành công, bản ghi MongoDB là có thẩm quyền. Cập nhật vector/search được gửi qua outbox và có thể xuất hiện trễ; chỉ số lag và watermark dùng để quan sát. Tìm kiếm có thể thiếu kết quả mới cho đến khi projection bắt kịp. Hệ thống không dùng kết quả tìm kiếm làm bằng chứng hồ sơ nguồn không tồn tại. Thời gian trễ mục tiêu phải được đo bằng SLO riêng; không được mặc định là bảo đảm của vendor.

Câu thứ hai **kiểm chứng được**, thể hiện đúng phạm vi và cơ chế fallback.

### 5.2. Contract theo từng operation

| Operation | Kết quả phải công bố | Hành vi cần tránh |
| --- | --- | --- |
| `saveSource` | Source commit outcome, version/operation ID | Đồng nhất với searchable |
| `enqueueProjection` | Event đã được durable handoff chưa | Gọi là đã index |
| `upsertVector` | Provider ACK/accepted/unknown, requested version | Gọi là đã replicate/back up đầy đủ khi chưa có bằng chứng |
| `fetchVectorById` | Found, miss observed, unavailable, version khi có | Suy từ miss rằng authoritative entity bị xóa |
| `semanticSearch` | Candidates, model/index version, freshness evidence khi có | Cam kết exact nearest neighbors từ ANN |
| `queryTelemetry` | Window/aggregation/late-data semantics | Ngầm hứa snapshot khi dùng streaming ingestion |
| `deleteProjection` | Delete/tombstone status và SLA xóa khỏi query | Ngầm hứa mọi backup đã xóa |

### 5.3. Các SLO phải tách biệt

Một ví dụ **được đội dự án tự chọn, không phải bảo đảm mặc định của store**:

~~~text
Source commit:
  p99 latency target < 300 ms, measured at authoritative API.

Projection freshness:
  99% ProductChanged events become searchable within 30 seconds.

Outbox reliability:
  No event may be acknowledged as handed off without durable ownership.

Query availability:
  Search endpoint availability target 99.9% monthly.

Recovery:
  RPO <= 15 minutes, RTO <= 2 hours for a specified disaster scenario.

Retrieval quality:
  Recall@10 >= 0.92 on a fixed offline evaluation dataset.
~~~

Những chỉ số này độc lập: đạt RPO không có nghĩa đạt recall; đạt p99 source write không có nghĩa index lag bằng 0.

### 5.4. Định nghĩa rõ điểm bắt đầu/điểm kết thúc của đồng hồ

Với `projection_lag_seconds`:

~~~text
start: timestamp transaction nguồn commit hoặc outbox event createdAt đáng tin
end: thời điểm projection đã qua kiểm tra query visibility tương ứng
~~~

Nếu dùng event timestamp do producer có clock skew làm `start`, số đo có thể âm hoặc phóng đại. Có thể lưu cả `sourceCommittedAt`, `enqueuedAt`, `attemptedAt`, `indexedAckAt`, `visibleAt`, và nêu rõ nguồn đồng hồ.

### 5.5. Không dùng “eventually consistent” để né trách nhiệm

Trong vận hành phải định nghĩa:

- **SLO lag** và cảnh báo khi vượt.
- SLA xử lý DLQ.
- Cách xác định projection còn thiếu dữ liệu.
- Mức độ lỗi có thể trả partial results.
- Fallback khi search store unavailable.
- Quy trình rebuild/restore.
- Ranh giới bảo mật với dữ liệu đã bị thu hồi quyền.

Eventual consistency là mô tả hành vi, không phải lý do để lặng lẽ bỏ qua lỗi đồng bộ.

## 6. Ranh giới SDK trong kiến trúc Java

### 6.1. Các tầng đề xuất

~~~text
domain/
  Product, Device, DocumentId, SourceVersion

application/
  SearchManualUseCase
  ProjectDeviceStateUseCase
  VectorIndexPort
  TimeSeriesPort
  SearchProjectionPort
  ProjectionOutcome

infrastructure/
  vector/ProviderVectorAdapter
  timeseries/ProviderTimeSeriesAdapter
  search/ProviderSearchAdapter
  messaging/OutboxConsumer
  reconciliation/ProjectionRepairJob
~~~

Đây là sơ đồ tổ chức **minh họa**, không yêu cầu tạo các thư mục/tệp trong bài này. Nguyên tắc:

- **Domain/Application** chỉ biết DTO, command và contract đáng tin.
- **Infrastructure adapter** hiểu SDK classes, API keys, query syntax, retry-specific exceptions.
- **Composition root** cấu hình provider, credentials, region/namespace/index, timeout, pool.
- **Observability** ghi bằng chứng và metrics, không thay đổi correctness contract.

### 6.2. Không làm “God Repository” đa năng

Phản ví dụ:

~~~java
interface GenericNoSqlRepository {
    Object execute(Object vendorRequest);
    boolean save(Object value);
    Object query(String stringExpression);
}
~~~

Nó làm mất thông tin loại khóa, lỗi, retry và consistency. Một phương thức `boolean save` không thể cho biết **accepted async**, **ACK có giới hạn**, **unknown outcome** hay **rejected**.

Thiết kế tốt hơn là **port theo use case** và kiểu dữ liệu:

~~~java
interface ManualVectorIndex {
    WriteResult upsert(UpsertManualVector command);
    ReadResult<VectorDocument> fetchById(
            String tenantId, String documentId);
    SearchResult searchSimilar(SemanticQuery query);
}
~~~

Các kiểu sẽ được định nghĩa ở mục tiếp theo. Một số store không hỗ trợ fetch-by-ID hoặc vector indexing theo cùng semantics; adapter phải **từ chối unsupported capability rõ ràng** thay vì cố giả lập bằng full scan.

### 6.3. Khi nào cho phép vendor-specific extension?

Có thể cần tính năng riêng như:

- Vector search với hybrid BM25 + dense embedding.
- Graph traversal đặc thù.
- Time-series downsampling hoặc interpolation.
- Search engine point-in-time cursor.

Không cần ép tất cả vào một interface `search(String)`. Định nghĩa **extension port** riêng theo nhu cầu thật, có capability requirement được test; consumer chỉ phụ thuộc extension khi có feature gate và fallback thích hợp.

### 6.4. Điều không nên bọc kín đến mức không còn thông tin

Đừng chuyển mọi lỗi SDK thành `StorageException("Failed")`. Adapter vẫn cần đưa ra các **khía cạnh quan trọng về contract**:

- Lỗi validation vs authorization vs throttling.
- Retryable hoặc không retryable theo operation.
- Unknown outcome khi write timeout sau khi đã gửi.
- Source/index version, request ID và watermark được phép công bố.
- Khả năng thiếu dữ liệu do replica/index lag.
- Số items thành công/thất bại trong bulk.

Mục đích abstraction là **không rò lớp vendor**, chứ không phải **giấu sự thật phân tán**.

## 7. Mô hình kết quả có kiểu trong Java

### 7.1. Tách outcome ghi khỏi tính bền vững được chứng minh

Ví dụ Java 17:

~~~java
import java.util.Objects;

sealed interface WriteResult
        permits WriteAcknowledged, WriteAcceptedAsync,
                WriteRetrySuggested, WriteRejected,
                WriteIndeterminate {}

record WriteAcknowledged(
        String operationId,
        String providerRequestId,
        long sourceVersion) implements WriteResult {}

record WriteAcceptedAsync(
        String operationId,
        String trackingId) implements WriteResult {}

record WriteRetrySuggested(
        String operationId,
        String errorCategory,
        boolean mayHaveApplied) implements WriteResult {}

record WriteRejected(
        String operationId,
        String errorCategory,
        String safeMessage) implements WriteResult {}

record WriteIndeterminate(
        String operationId,
        String reason) implements WriteResult {}
~~~

**Ý nghĩa:**

- `WriteAcknowledged` = provider đã trả xác nhận theo **hợp đồng ACK đã biết**. **Không tự hàm ý** durable-to-disk/quorum/searchable.
- `WriteAcceptedAsync` = nhận việc để xử lý sau theo provider contract, **chưa hoàn tất projection**.
- `WriteRetrySuggested` = policy đề xuất thử lại khi phù hợp; `mayHaveApplied=true` buộc retry phải replay-safe.
- `WriteRejected` = lỗi được xác định không nên tự retry nguyên payload (schema/permission/invalid input).
- `WriteIndeterminate` = không đủ bằng chứng kết luận outcome; cần đối soát hoặc retry có bảo vệ.

Một `WriteAcknowledged` là **bằng chứng quan sát được**, không phải chứng chỉ “an toàn trước mọi thiên tai”. Điều kiện durability phải ghi trong tài liệu capability và chạy test backup/restore riêng.

### 7.2. Tách read miss, chưa thấy và unavailable

~~~java
sealed interface ReadResult<T>
        permits ReadFound, ReadMissObserved,
                ReadNotReady, ReadUnavailable {}

record ReadFound<T>(
        T value,
        long sourceVersion) implements ReadResult<T> {}

record ReadMissObserved<T>(
        String readScope,
        String evidence) implements ReadResult<T> {}

record ReadNotReady<T>(
        long requiredVersion,
        long observedVersion) implements ReadResult<T> {}

record ReadUnavailable<T>(
        String safeErrorCategory) implements ReadResult<T> {}
~~~

`ReadMissObserved` chỉ nói **lần đọc trong scope đã chọn không trả item**. Nó không mặc định chứng minh authoritative source không có dữ liệu.

`ReadNotReady` chỉ được tạo khi **thực sự có bằng chứng phiên bản/watermark có ý nghĩa** (ví dụ projection đang ở v40 trong khi caller yêu cầu ít nhất v42). Không tự tạo `observedVersion=0` khi provider không trả được version; lúc đó phải báo giới hạn nhận biết.

### 7.3. Cẩn trọng với số phiên bản không cùng nguồn

~~~text
sourceVersion = 42 (thứ tự sự kiện của Product p-01)
providerIndexGeneration = 8 (lần rebuild index)
embeddingModelVersion = 3 (mô hình ML)
storageInternalVersion = 1045 (phiên bản engine)
~~~

Bốn giá trị **không thể so sánh trực tiếp**. Không lấy `max(1045,42)` và nói projection đã bắt kịp; phải dùng **cùng miền phiên bản** và xác định scope (theo document, tenant hay global).

### 7.4. Dùng sealed results để buộc caller xét từng trường hợp

~~~java
String presentForUser(ReadResult<String> result) {
    if (result instanceof ReadFound<?> found) {
        return String.valueOf(found.value());
    }
    if (result instanceof ReadNotReady<String>) {
        return "Dữ liệu đang đồng bộ";
    }
    if (result instanceof ReadMissObserved<String>) {
        return "Chưa tìm thấy trong kho tra cứu hiện tại";
    }
    if (result instanceof ReadUnavailable<String>) {
        return "Kho tra cứu tạm thời không khả dụng";
    }
    throw new IllegalStateException("Unknown read outcome");
}
~~~

Ví dụ chỉ để phân biệt semantics; trong HTTP API thật, status code và disclosure phụ thuộc quy định bảo mật, localization và contract. Với dữ liệu nhạy cảm, không để một read miss lộ sự tồn tại của tài liệu thuộc tenant khác.

### 7.5. Vì sao `Optional<T>` đôi khi không đủ?

`Optional.empty()` có thể phù hợp cho **Get by ID trên một nguồn đáng tin** khi contract thực sự xác nhận not-found. Với một vector index eventual và ANN query, empty có thể có nhiều nguyên nhân như refresh lag, model mismatch, recall và filter. Adapter không nên biến mọi tình huống thành `Optional.empty()` rồi để application hiểu đó là “xóa”.

## 8. Tạo port theo nghiệp vụ, không theo tên thư viện

### 8.1. Command và query bất biến

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

record UpsertManualVector(
        String operationId,
        String tenantId,
        String documentId,
        long sourceVersion,
        String embeddingModel,
        List<Float> embedding,
        Map<String, String> labels) {

    UpsertManualVector {
        if (operationId == null || operationId.isBlank()
                || tenantId == null || tenantId.isBlank()
                || documentId == null || documentId.isBlank()
                || embeddingModel == null || embeddingModel.isBlank()
                || sourceVersion < 1) {
            throw new IllegalArgumentException("Invalid vector command");
        }
        embedding = List.copyOf(embedding);
        labels = Map.copyOf(labels);
        if (embedding.isEmpty()
                || embedding.stream().anyMatch(x ->
                    x == null || !Float.isFinite(x))) {
            throw new IllegalArgumentException(
                "Vector must contain finite numbers");
        }
    }
}

record VectorDocument(
        String tenantId,
        String documentId,
        long sourceVersion,
        String embeddingModel,
        Map<String, String> labels) {}

record SemanticQuery(
        String tenantId,
        String embeddingModel,
        List<Float> queryVector,
        int topK,
        double minScore) {}

record SearchHit(
        String documentId,
        double score,
        long sourceVersion) {}

record SearchResult(
        List<SearchHit> hits,
        String modelVersion,
        String freshnessDescription,
        boolean approximate) {}
~~~

`UpsertManualVector` là command bất biến tương đối (list/map được defensive copy), thích hợp để retry. Trong production phải kiểm tra thêm **embedding dimension**, payload bytes, namespace quota, allowed metadata keys, `operationId` uniqueness và tenant authorization; một generic DTO không tự thay kiểm soát của ứng dụng.

`SemanticQuery` nên có validation tương tự, nhưng ví dụ giữ đơn giản để tập trung vào ranh giới contract. `minScore` không có ý nghĩa tương đương giữa mọi provider/metric; adapter có thể cần chuẩn hóa score hoặc công bố rõ hệ số similarity/distance.

### 8.2. Port vector

~~~java
interface VectorIndexPort {
    WriteResult upsert(UpsertManualVector command);

    ReadResult<VectorDocument> fetchById(
            String trustedTenantId, String documentId);

    SearchResult searchSimilar(SemanticQuery query);
}
~~~

Port này giả định provider được chọn có **lookup theo ID**. Nếu không hỗ trợ, không thực hiện `topK=100000` để mô phỏng lookup một item; nên tách `VectorLookupPort` thành optional capability hoặc chọn provider phù hợp.

### 8.3. Port time-series

~~~java
import java.time.Instant;
import java.util.List;

record TelemetryPoint(
        String tenantId,
        String deviceId,
        String eventId,
        Instant observedAt,
        double temperatureC,
        long sourceSequence) {}

record SeriesWindow(
        String trustedTenantId,
        String deviceId,
        Instant fromInclusive,
        Instant untilExclusive,
        int maxPoints) {}

record TelemetryRead(
        List<TelemetryPoint> points,
        boolean truncated,
        String aggregationPolicy,
        String freshnessEvidence) {}

interface TimeSeriesPort {
    WriteResult append(TelemetryPoint point);
    ReadResult<TelemetryRead> readWindow(SeriesWindow window);
}
~~~

`append` là tên nghiệp vụ, **không cam kết** provider thật chỉ append: có nơi deduplicate theo timestamp/tag, có nơi overwrite, có nơi dùng immutable event ID. Adapter phải áp đúng semantics và mô tả rõ khả năng duplicate/out-of-order. `TelemetryRead` phải công bố **raw vs downsampled** cùng retention, không trả dữ liệu aggregate rồi gọi là raw exact samples.

### 8.4. Port search projection

~~~java
record SearchUpdate(
        String operationId,
        String tenantId,
        String documentId,
        long sourceVersion,
        boolean deleted,
        String canonicalSourceJson) {}

record PerItemWriteOutcome(
        String operationId,
        String documentId,
        WriteResult result) {}

interface SearchProjectionPort {
    List<PerItemWriteOutcome> bulkApply(
            List<SearchUpdate> updates);
}
~~~

Một bulk có thể **thành công một phần**. `bulkApply` không được trả một `boolean` cho cả batch. Lỗi HTTP request không có body có thể khiến outcome của toàn batch là `WriteIndeterminate` theo từng event nếu đã có khả năng request được áp dụng.

### 8.5. Không trộn consistency option không hợp lệ vào mọi port

Phản ví dụ:

~~~java
ReadResult<?> read(
    String id, boolean strongConsistency);
~~~

Với một provider không hỗ trợ strong read, caller `strongConsistency=true` vẫn phải nhận được một kết quả hợp lệ? Không: đó là một yêu cầu **không được hỗ trợ**, cần validation/explicit unsupported response. Cách rõ hơn là **hai method khác contract** hoặc một typed capability request được kiểm tra tại startup.

## 9. Adapter Java: chuyển câu trả lời SDK thành semantics của ứng dụng

### 9.1. Một seam mô phỏng SDK, không phải API của nhà cung cấp thật

Để code độc lập vendor, ví dụ sau dùng `VendorVectorSdk` **là interface tự định nghĩa trong adapter**, không phải class có sẵn của Pinecone/Qdrant/Milvus/Weaviate. Khi tích hợp sản phẩm thật, infrastructure code chuyển request/response SDK tương ứng sang seam này.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;

record VendorVectorPayload(
        String namespace,
        String documentId,
        long sourceVersion,
        List<Float> embedding,
        Map<String, String> metadata) {}

record VendorWriteReply(
        int providerStatus,
        String requestId,
        String operationTrackingId) {}

record VendorReadReply(
        boolean found,
        String namespace,
        String documentId,
        long sourceVersion,
        Map<String, String> metadata) {}

interface VendorVectorSdk {
    VendorWriteReply upsert(
        VendorVectorPayload payload, Duration timeout);

    VendorReadReply fetchById(
        String namespace, String documentId, Duration timeout);
}
~~~

Một adapter thực có thể có các lớp riêng để tạo vector/query. Mục tiêu là **gom thư viện và API có thể thay đổi vào infrastructure**, không dạy một signature SDK giả như API chính thức.

### 9.2. Mapping acknowledgment và lỗi theo bằng chứng

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

final class VendorVectorIndexAdapter {
    private final VendorVectorSdk sdk;
    private final Duration deadline;

    VendorVectorIndexAdapter(
        VendorVectorSdk sdk, Duration deadline) {
        this.sdk = Objects.requireNonNull(sdk);
        this.deadline = Objects.requireNonNull(deadline);
    }

    WriteResult upsert(UpsertManualVector command) {
        String namespace = "manuals/" + command.tenantId()
                + "/" + command.embeddingModel();

        VendorVectorPayload payload = new VendorVectorPayload(
            namespace,
            command.documentId(),
            command.sourceVersion(),
            command.embedding(),
            Map.copyOf(command.labels()));

        try {
            VendorWriteReply reply =
                    sdk.upsert(payload, deadline);
            int status = reply.providerStatus();

            if (status == 200 || status == 201) {
                // ACK ở cấp API đã được kiểm chứng,
                // KHÔNG tự khẳng định mọi replica / backup.
                return new WriteAcknowledged(
                    command.operationId(),
                    reply.requestId(),
                    command.sourceVersion());
            }
            if (status == 202) {
                return new WriteAcceptedAsync(
                    command.operationId(),
                    reply.operationTrackingId());
            }
            if (status == 429 || status == 503) {
                return new WriteRetrySuggested(
                    command.operationId(),
                    "PROVIDER_THROTTLED_OR_UNAVAILABLE",
                    true);
            }
            if (status == 400 || status == 403) {
                return new WriteRejected(
                    command.operationId(),
                    "VALIDATION_OR_AUTHORIZATION",
                    "The document cannot be accepted");
            }
            // Chưa có bằng chứng kết quả và lỗi nào đã áp dụng.
            return new WriteIndeterminate(
                command.operationId(),
                "Unclassified provider response: " + status);

        } catch (RuntimeException failure) {
            // Trong adapter thật: phân loại SDK exceptions.
            // Mọi transport timeout sau khi gửi cần xem là unknown.
            return new WriteIndeterminate(
                command.operationId(),
                "Vendor call did not yield a trusted result");
        }
    }
}
~~~

**Quan trọng:** đoạn mapping status là **ví dụ một protocol trả status dạng HTTP-like**, không phải quy tắc đúng cho mọi SDK. Trên sản phẩm thật, phải kiểm tra ý nghĩa của `200/201/202/429/503` và exception **theo contract riêng**. Nếu SDK exception xảy ra **trước khi gửi request** (ví dụ validation local), có thể map thành `WriteRejected`, không nhất thiết `Indeterminate`. Nếu timeout sau gửi, phải bảo vệ replay; không nói chắc server chưa ghi.

### 9.3. Không che mất lỗi do code nội bộ

Trong production, không nên catch mọi `RuntimeException` như ví dụ minh họa rồi báo `Indeterminate`: lỗi `NullPointerException` do bug Java cũng bị che. Adapter nên:

1. Validate command **trước khi gọi SDK**.
2. Bắt **nhóm exception của chính SDK/transport** đã được kiểm chứng.
3. Map timeout/throttling/conflict/schema/security riêng.
4. Để lỗi lập trình không mong đợi nổi lên và có tracing.
5. Đảm bảo log correlation và không lộ PII/secret.

Đây là điểm cần hoàn thiện khi thay seam giả bằng SDK thật.

### 9.4. Chỉ dùng trạng thái `ReadNotReady` khi có version evidence

Nếu `fetchById` trả miss nhưng source đang ở v42, adapter không được tự bịa rằng “index đã ở v41”. Một dạng đọc:

~~~java
ReadResult<VectorDocument> mapRead(
        VendorReadReply reply,
        String trustedTenantId,
        String requestedDocumentId) {
    if (!reply.found()) {
        return new ReadMissObserved<>(
            "namespace:" + reply.namespace(),
            "No result in this provider lookup");
    }
    if (!requestedDocumentId.equals(reply.documentId())) {
        return new ReadUnavailable<>(
            "PROVIDER_CORRELATION_MISMATCH");
    }
    return new ReadFound<>(
        new VectorDocument(
            trustedTenantId,
            reply.documentId(),
            reply.sourceVersion(),
            "model-version-must-come-from-provider",
            reply.metadata()),
        reply.sourceVersion());
}
~~~

Ví dụ thể hiện mapping read response; `"model-version-must-come-from-provider"` là placeholder để nhắc **không tự tạo model version**. Production phải lấy nó từ namespace schema/projection metadata được kiểm tra, hoặc biểu diễn unknown; không dùng chuỗi placeholder làm giá trị thật.

Không trả `ReadFound` nếu tenant scope hoặc namespace provider không khớp; bảo đảm caller chỉ đọc đúng namespace đã được authorize.

### 9.5. Lifecycle: client dùng lâu, request dùng ngắn

SDK client thường quản lý connection pool, TLS, retry và threads; nên:

- Khởi tạo khi ứng dụng start và validate credentials/config.
- Đóng theo application lifecycle, không mỗi HTTP request.
- Chọn region, namespace/index, tenant prefix qua cấu hình kiểm soát.
- Áp timeout, concurrency cap, memory limit phù hợp.
- Kiểm tra version tương thích và thay đổi API khi nâng SDK.
- Không chia sẻ đối tượng session/cursor nếu SDK quy định không thread-safe.

Không khẳng định **mọi** SDK client thread-safe; phải xem tài liệu của lớp cụ thể.

## 10. Khi read path cần nhiều mức độ tin cậy

### 10.1. Ba nhu cầu không nên dùng cùng method

Trong cùng một ứng dụng:

| Nhu cầu | Read path phù hợp | Contract |
| --- | --- | --- |
| Gợi ý 10 tài liệu tương tự | Vector ANN index | Approximate, có thể stale |
| Hiển thị tiêu đề/metadata mới nhất cho document ID | Source hoặc cache có version | Freshness rõ, không tự tin search projection |
| Quyết định người dùng còn quyền tải tài liệu hay không | Authoritative permission store | Fail closed hoặc strong/conditional path phù hợp |

Không dùng ANN search để trả lời câu hỏi nhị phân “document X tồn tại không?”. Nếu provider có exact fetch theo ID, đó cũng chỉ là read của **projection** nếu nguồn có thẩm quyền nằm ở store khác.

### 10.2. Dùng source version làm barrier khi cần read-your-writes

Luồng:

~~~text
Source write:
  MongoDB commit document version=42.
  API trả sourceVersion=42 cho client.

Client yêu cầu search freshness >= 42:
  Java kiểm lookup/projection version.
  Nếu projection v40, không trả "đã đồng bộ".
  Nếu chưa có version evidence, báo chưa xác minh được.
  Khi deadline hết, trả NotReady/partial theo API contract.
~~~

Nếu một provider hỗ trợ chính thức **watermark/visibility token**, có thể áp dụng barrier tương ứng. Nếu không, có thể đối chiếu document metadata cho lookup theo ID hoặc chờ một trạng thái do pipeline lưu. **Không giả rằng đọc từ replica bất kỳ có thể xác nhận một version global chỉ từ một local result.**

### 10.3. Fallback có giới hạn

~~~mermaid
flowchart TB
    A[User hỏi tài liệu có sẵn?] --> B{Dạng yêu cầu?}
    B -->|Tìm nội dung liên quan| V[Vector/search index]
    B -->|Xác minh ID hoặc quyền| S[Authoritative source]
    V --> C{Có kết quả phù hợp?}
    C -->|Có| D[Hydrate/cross-check quyền tại source khi cần]
    C -->|Không| E[Trả không có gợi ý ở lần tìm này]
    S --> F[Trả trạng thái theo consistency contract nguồn]
~~~

Không auto fallback một semantic search thành **scan toàn bộ MongoDB** để “đảm bảo chắc chắn”, vì có thể khiến một request mất phút và gây tải không kiểm soát.

### 10.4. Partial results và stale data phải có ngôn ngữ riêng

API có thể trả:

~~~json
{
  "hits": [
    { "id": "manual-17", "score": 0.91 }
  ],
  "approximate": true,
  "projectionFreshness": {
    "status": "UNVERIFIED",
    "lastObservedVersion": null
  },
  "hasCompleteCoverage": false
}
~~~

Đây là **envelope minh họa**, không phải schema bắt buộc của provider. `hasCompleteCoverage=false` có thể do ANN approximate, index lag hoặc cả hai; nên mô tả các nguyên nhân khác nhau nếu API cần phục vụ ra quyết định chuyên môn.

## 11. Ghi có retry: ngăn tác động lặp và overwrite cũ

### 11.1. Một lần timeout không chứng minh write chưa thực hiện

~~~mermaid
sequenceDiagram
    participant J as Java service
    participant P as Provider
    J->>P: upsert(docId, version=42)
    P->>P: nhận và áp ghi theo contract
    P--xJ: response bị mất
    Note over J: Outcome unknown
    J->>P: retry cùng docId, version=42
    Note over J,P: Chỉ an toàn nếu replay semantics được bảo vệ
~~~

Retry cùng `_id` với payload giống nhau có thể phù hợp với một **deterministic full-state upsert**, nhưng nếu một writer khác đã ghi v43 giữa hai lần, retry v42 có nguy cơ **overwrite dữ liệu mới hơn** khi sink không có version guard.

### 11.2. Operation ID và document ID khác nhau

~~~text
documentId = "factory-a|manual-17"
operationId = "event-550e8400-..."
sourceVersion = 42
~~~

- `documentId`: định danh entity hiện trạng trong index.
- `operationId`: định danh một lệnh/sự kiện cụ thể cho retry, DLQ, audit.
- `sourceVersion`: thứ tự bản cập nhật của cùng entity.

Không sinh `operationId` mới mỗi lần retry. Không dùng `operationId` làm document ID nếu mục đích là giữ **một** document hiện trạng; khi dùng event-history index thì cách định danh có thể khác.

### 11.3. Các phương án chống stale replay

1. **Native conditional/version write** nếu provider hỗ trợ và contract đã kiểm chứng.
2. **Single in-flight per aggregate key** trong worker, với xử lý retry/ordering.
3. **Source-side generation/tombstone** và sink đọc state authoritative trước sửa.
4. **Reconciliation** định kỳ hoặc khi phát hiện version gap.
5. **Event ledger/operation receipt** bền vững nếu phải bảo đảm mỗi operation chỉ gây hiệu ứng một lần.

Không tuyên bố phương án 2 là tuyệt đối đủ khi có nhiều workers, replay sau crash hoặc migration song song. Nếu không có atomic version guard tại sink, cần công bố giới hạn khả năng chống overwrite và kiểm tra repair.

### 11.4. Non-idempotent operations

Một script hoặc phép tính:

~~~text
increment counter by 1
append point without event dedup
create document with randomly generated ID
~~~

có thể tăng/ghi lặp khi retry. Đối với analytics chính xác, giữ counter/số liệu authoritative ở store có giao dịch/idempotency phù hợp, rồi **index full current value** sang specialized store theo sourceVersion.

### 11.5. Backoff và retry budget

Một retry policy có thể:

~~~text
maxAttempts = 6
baseDelay = 200 ms
maxDelay = 30 seconds
jitter = full jitter
perRequestDeadline = 2 seconds for interactive calls
workerRetryAge = 15 minutes for background projection
~~~

Đây là giá trị **minh họa**, không phải default áp cho mọi vendor. Không retry 400 schema mismatch, 401/403 permission hoặc invalid dimensions như thể đó là overload. Với 429/503/timeout, retry có thể hợp lệ sau khi xác nhận replay-safety, còn nguồn/projection phải có trách nhiệm durable handoff.

### 11.6. Một policy Java không nhân đôi retry SDK

SDK có thể tự retry; application lại retry; queue worker cũng retry:

~~~text
SDK maxAttempts=3
App maxAttempts=4
Queue maxAttempts=5

Worst-case attempts có thể bị nhân rất lớn nếu không có tổng budget.
~~~

Phải thống nhất:

- Lớp nào retry và lớp nào chỉ phân loại.
- Cách ghi lại `attempt` không nhầm SDK attempts với business operations.
- Global deadline, concurrency và circuit breaker.
- Số request/bytes thật sự phát ra khi provider đang lỗi.

Không hạ timeouts đến mức mọi request timeout rồi spam retry, hoặc tăng timeout vô hạn che mất backlog.

## 12. Ghi chéo nhiều kho: outbox, CDC, reconciliation

### 12.1. Không có transaction tự động xuyên MongoDB và vector store

Phản ví dụ:

~~~java
mongoRepository.save(product);
vectorSdk.upsert(vector);
return success();
~~~

Nếu MongoDB commit rồi vector store timeout, hai kho có thể không đồng bộ. Nếu vector đã apply nhưng response mất, retry có thể đè state mới. Nếu đổi thứ tự, vector có thể tồn tại nhưng source rollback.

**Không** đặt lời gọi external SDK trong callback transaction của Neo4j/MongoDB/Cassandra rồi giả rằng rollback sẽ đảo cả tác động external.

### 12.2. Mô hình outbox

~~~mermaid
flowchart LR
    C[Command] --> A[(Authoritative DB transaction)]
    A --> B[Entity version 42 + Outbox event 42]
    B --> Q[CDC / durable queue]
    Q --> W[Java projection worker]
    W --> P[Vector / Search / Time-series adapter]
    P --> R[ACK / Partial / Retry / Unknown]
    R --> X[Durable outcome + checkpoint]
    X --> D[Reconciliation / DLQ metrics]
~~~

Một transaction **ở nguồn** có thể lưu entity và outbox event cùng nhau khi database hỗ trợ mô hình đó. Consumer nhận event có thể bị gọi lại; specialized sink cần xử lý at-least-once.

Nếu **specialized store là nguồn có thẩm quyền** cho một nghiệp vụ cụ thể, outbox/watermark phải được thiết kế theo khả năng ghi của **chính nguồn đó**; không tự áp MongoDB pattern vào mọi provider.

### 12.3. Khi nào được advance checkpoint?

~~~text
Source events:
  offset 101 -> vector success
  offset 102 -> provider 429
  offset 103 -> vector success
~~~

Không ack/commit offset 104 nếu 102 chưa được xử lý hoặc chưa có durable handoff riêng. Với Kafka partition, commit offset phải là **tiến độ liên tục**; nếu có hole, cần chờ hoặc ghi bền vững vào retry queue/DLQ có ownership và khả năng recovery.

Crash có thể xảy ra giữa index ACK, durable handoff và source checkpoint. Do đó **replay phải an toàn**.

### 12.4. Event out-of-order và generation

~~~text
Product v11: active
Product v12: deleted
Product v10: update cũ đến muộn
~~~

Nếu consumer v10 upsert lại sau delete v12, search/vector projection có thể tạo lại tài liệu đã bị xóa (**resurrection**). Bảo vệ bằng:

- Stable per-aggregate source version hoặc generation.
- Conditional write/version guard ở sink nếu có.
- Logical tombstone với metadata tối thiểu khi phù hợp retention/privacy.
- Per-key ordering và reconciliation khi stale event.
- Không bỏ qua version của delete khi backfill index mới.

### 12.5. Chọn nguồn để sửa lệch

Trong mô hình MongoDB là authority:

~~~text
MongoDB says p-01 version=50, deleted=true
Vector index has p-01 version=48, active=true
~~~

Reconciliation phải chọn version 50 ở nguồn, không tự đẩy version 48 của index trở lại MongoDB. Một adapter có thể báo `STALE_PROJECTION` nhưng **không tự cập nhật nguồn có thẩm quyền** ngoài quyền của nó.

### 12.6. Read model khác quyền truy cập

Nếu search/vector index chưa cập nhật khi người dùng bị thu hồi quyền, việc client chỉ kiểm `metadata.allowed=true` trong projection có thể rò rỉ dữ liệu. Với dữ liệu nhạy cảm, hãy:

- Chỉ index các trường được phép.
- Lọc tenant từ security context.
- Kiểm tra authorization authoritative khi hydrate/download.
- Thiết kế SLO/priority riêng cho revoke/delete events.
- Fail closed nếu không thể xác minh quyền theo contract.

Không dùng eventual permission projection làm lớp kiểm soát truy cập duy nhất cho tài nguyên bảo mật cao.

## 13. Durability cần được mô tả theo failure mode cụ thể

### 13.1. Bảng câu hỏi về write ACK và recovery

| Tình huống | Bằng chứng cần có |
| --- | --- |
| Process ghi chết sau ACK | Durable log/storage nào cho phép khôi phục? |
| Một node chết | Replica/erasure coding placement và failover? |
| Một availability zone mất | Số vùng độc lập và write quorum? |
| Region outage | Cross-region copy, RPO/RTO cụ thể? |
| Người vận hành xóa namespace/index nhầm | Backup độc lập và restore quyền/điểm khôi phục? |
| Mapping/schema/embedding model bị nâng sai | Versioned index, rollback và replay source? |
| TTL/retention chạy | Dữ liệu nào bị loại khỏi raw/index/backup? |
| Replica chậm và stale read | Đọc kiểm tra tiến độ/version bằng cách nào? |
| Restore từ snapshot cũ | Các events sau snapshot được replay từ đâu? |

Không dùng một cột `durable: true` chung cho mọi tình huống.

### 13.2. RPO và RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian mà business chấp nhận trong một disaster scenario.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để phục hồi dịch vụ/khả năng hoạt động sau sự cố được định nghĩa.

Ví dụ:

~~~text
RPO = 15 phút
RTO = 2 giờ

Nghĩa là mục tiêu cho kịch bản thảm họa đã nêu,
không phải promise "mọi ACK trước đó chắc chắn vẫn còn".
~~~

Muốn công bố bảo đảm mạnh hơn, cần xác minh replication/backup contract và thử nghiệm khôi phục end-to-end. RPO/RTO **không** đo bằng cách chỉ gọi `healthCheck` trên replica còn sống.

### 13.3. Replication và backup giải quyết các vấn đề khác nhau

~~~text
Replicas: phục vụ tính sẵn sàng / phân tải / chịu lỗi node.
Backups: phục hồi sau mất mát logic, xóa nhầm, corruption
         hoặc một số sự cố vượt replication domain.
~~~

Nếu một lệnh delete sai được replicate tới tất cả node, replica không phải bản sao lịch sử để undo. Với specialized store là **projection có thể rebuild**, nguồn authoritative và outbox retention có thể là cách khôi phục tốt hơn backup index; nhưng phải đo **thời gian rebuild**, throughput nguồn và event log retention trước khi bỏ hẳn backups.

### 13.4. TTL không phải delete có xác nhận trên mọi bản sao

Một document có TTL đến hạn có thể biến mất khỏi query trong một số thời điểm, còn tombstone/compaction/backup retention xử lý sau theo provider. Ngược lại, việc đã `delete` một item trong current index không có nghĩa:

- Đã xóa bản backup.
- Đã xóa logs/DLQ.
- Đã xóa các vector index thế hệ cũ.
- Mọi reader và cache đều đã thấy delete.

Khi có yêu cầu bảo mật/quyền riêng tư, cần data lineage và quy trình deletion toàn hệ, không chỉ gọi `sdk.delete(id)`.

### 13.5. Chứng minh bằng restore drill

Một thử nghiệm:

1. Lưu một tập dữ liệu test có sourceVersion rõ.
2. Xác nhận provider đã trả ACK và projection searchable theo contract.
3. Mô phỏng loss phù hợp môi trường test hoặc restore snapshot vào namespace riêng.
4. So sánh IDs, sourceVersion, deletes và một số checksums.
5. Replay events sau snapshot theo checkpoint.
6. Đo RPO/RTO thực tế và backlog đến khi projection hội tụ.

Chỉ công bố mức độ bền vững mà tổ chức có **bằng chứng vận hành** và hợp đồng provider hỗ trợ.

## 14. Ma trận lỗi SDK: không gom tất cả vào “not found”

### 14.1. Phân loại từ tầng transport đến nghiệp vụ

| Loại | Ví dụ | Ý nghĩa | Xử lý |
| --- | --- | --- | --- |
| **Local validation** | Vector sai số chiều, null ID, timestamp không hợp lệ | Chưa nên gọi SDK | Từ chối command, sửa payload |
| **Provider validation** | 400, invalid filter, unknown collection | Payload/config sai | Sửa schema/index/transform |
| **Authentication** | 401 | Credential sai/hết hạn | Alert, refresh credential theo chính sách |
| **Authorization** | 403 | Principal không đủ quyền | Fail closed, không fallback sang namespace khác |
| **Not found** | 404 cho exact lookup | Vắng item **trong read scope** | Trả `ReadMissObserved`, không suy source deleted |
| **Conflict** | 409/version mismatch | Cạnh tranh/stale write hoặc duplicate | Đối soát ID/version, không retry mù |
| **Throttling** | 429/quota exceeded | Provider quá tải/budget | Backoff, jitter, giảm fan-out |
| **Transient failure** | 502/503/504, shard unavailable | Có thể tạm thời | Retry có điều kiện và deadline |
| **Transport timeout** | Socket reset sau khi gửi | **Write outcome unknown** | Replay-safe retry hoặc reconcile |
| **Client cancellation** | Caller timeout/ngắt kết nối | Không chứng minh server hủy xong | Theo dõi operation outcome riêng |
| **Protocol/correlation error** | Thiếu per-item response | Không thể map kết quả tin cậy | Không ACK source; điều tra |
| **Programming bug** | `NullPointerException` do adapter code | Lỗi implementation | Fail/alert; không che thành timeout |

Không dùng một phương thức:

~~~java
try {
    return sdk.fetch(id);
} catch (Exception any) {
    return Optional.empty();  // Sai: lỗi và vắng mặt khác nhau.
}
~~~

Một lần read timeout **không** phải xác nhận rằng item không tồn tại. Với write timeout, không tự trả `FAILED_NOT_WRITTEN` nếu request có thể đã áp dụng.

### 14.2. Mapping exception phải phụ thuộc SDK cụ thể

Một provider có thể trả `ThrottledException`, provider khác là HTTP 429 trong `ApiException`, hoặc callback `onError`. Đừng dựa trên string match thông báo lỗi:

~~~java
if (exception.getMessage().contains("429")) {
    retry();
}
~~~

Ưu tiên **exception type, status code, structured error code** và document contract; nếu không phân loại được, dùng trạng thái bảo thủ (`unknown`/unavailable) cùng telemetry, không tự hứa retry sẽ an toàn.

### 14.3. Partial failure của bulk

Nếu SDK có bulk:

~~~text
bulk request:
  op A -> success
  op B -> 400 invalid embedding dimensions
  op C -> 429 throttled
  op D -> 409 stale source version
~~~

Không trả một `WriteAcknowledged` duy nhất cho A/B/C/D. Port phải **trả outcome cho từng operation**, giữ mapping theo operation ID/vị trí và chỉ retry **subset phù hợp**. Giao thức bulk có thể khác giữa các provider, nhưng quyết định domain cần thống nhất:

~~~text
A: APPLIED
B: QUARANTINED / schema fix
C: RETRY_PENDING (durable)
D: RECONCILE_OR_SUPERSEDED
~~~

Nếu toàn HTTP response mất, không có bằng chứng để suy ra A/B/C/D riêng; coi là **unknown outcomes** cho các commands có thể đã được gửi.

### 14.4. Retry còn phải xét operation semantics

| Operation | Có thể replay vô điều kiện? | Bảo vệ |
| --- | --- | --- |
| Read by ID | Thường được, nhưng kết quả có thể khác sau mutation | Deadline, freshness label |
| Deterministic upsert | Không nếu stale event có thể overwrite | Source version/conditional write |
| Append telemetry | Tùy duplicate point semantics | Stable event ID/dedup/sequence |
| Increment/accumulate | Thường không | Event ledger hoặc nguồn tính tổng authoritative |
| Delete | Có thể replay khi desired state là absent, nhưng cần xét tombstone | Version/generation/retention |
| Bulk mix nhiều types | Không coi cả batch đồng nhất | Per-item classification |

Đặt `idempotent=true` trên driver (nếu SDK có option) không tự tạo **idempotency nghiệp vụ** cho một phép tăng counter.

## 15. Vector retrieval: consistency, embedding version và ANN recall

### 15.1. Mô hình hai giai đoạn: biến đổi nội dung và lập chỉ mục

~~~mermaid
sequenceDiagram
    participant S as Source MongoDB
    participant E as Embedding service
    participant V as Vector store
    participant A as App search
    S->>E: Document v42
    E-->>S: embedding model manual-v3
    S->>V: upsert embedding v42
    V-->>S: accepted/ACK
    Note over V: index visibility có thể trễ
    A->>V: ANN query topK=10
    V-->>A: candidates / scores
    Note over A: Không có candidate không chứng minh source absent
~~~

Vector store có thể chứa document v42 nhưng query vector được tạo bằng model `manual-v2`. Cùng chiều embedding **không bảo đảm** hai model dùng cùng semantic space. Version mô hình, normalization, distance metric và metadata phải nằm trong contract.

### 15.2. Các kiểm tra ở adapter

- Namespace và tenant scope đúng.
- Vector dimension bằng schema của index/collection.
- Mọi phần tử số hữu hạn (không `NaN`/`Infinity`).
- Embedding model version tương thích index.
- Distance metric (`cosine`, `dot`, `euclidean`...) phù hợp với cách build/query embedding.
- `topK` có cận để tránh payload và latency quá lớn.
- Metadata filter được allowlist và dùng query DSL có tham số an toàn.
- Response score/distance được map đúng chiều (lớn hơn tốt hơn hay nhỏ hơn tốt hơn).
- Nếu provider hỗ trợ exact lookup và read timestamp, ghi lại bằng chứng tương ứng.

### 15.3. ANN recall không phải consistency

Với ground truth có 10 documents gần nhất, ANN chỉ trả 9 đúng documents:

\[
\operatorname{Recall@10} = \frac{9}{10} = 0.9
\]

Đó là một phép đo **retrieval quality** trên một test set với relevance/ground truth rõ. Một lần ANN bỏ sót document trong top 10 **không chứng minh** document chưa được replication hoặc chưa index.

Đồng thời, một document đã index nhưng **không matching filter** sẽ bị loại như thiết kế, không phải lỗi durability.

### 15.4. Mức độ mới của embedding

Một search hit nên mang (nếu schema hỗ trợ):

~~~json
{
  "id": "manual-17",
  "score": 0.91,
  "sourceVersion": 42,
  "embeddingModel": "manual-v3",
  "indexGeneration": "manuals-2026-11",
  "metadata": {
    "tenantId": "factory-a"
  }
}
~~~

`sourceVersion=42` là version của **document nguồn**, không phải cam kết index toàn cầu đã tới offset 42. Nếu người dùng cần document phiên bản 43, ứng dụng có thể **hydrate từ nguồn** hoặc trả đang đồng bộ, thay vì công bố 42 là “hiện tại”.

### 15.5. Không dùng vector index làm authorization database

Search result có thể chứa tài liệu mà quyền đã bị rút ở nguồn nhưng projection chưa bắt kịp. Với dữ liệu nhạy cảm, cần kiểm tra quyền khi trả nội dung/hydrate, cùng SLO xử lý revocation và cơ chế fail closed.

### 15.6. Bài toán nâng cấp embedding model

Khi chuyển `manual-v3` sang `manual-v4`:

1. Tạo collection/index generation riêng.
2. Re-embed tài liệu từ nguồn đã được kiểm duyệt.
3. Kiểm tra dimension, metric, analyzer/filter semantics.
4. Đánh giá Recall@K/quality trên bộ dữ liệu cố định.
5. Reconcile source versions và tombstones.
6. Dùng feature gate/alias chuyển từng phần traffic đọc.
7. Giữ rollback/migration window, không truy vấn model v4 trên vector v3 mà giả tương thích.

Migrate index không đơn giản là một lần SDK upsert thành công; cần **data completeness + freshness + retrieval quality**.

## 16. Time-series: ghi điểm đo, đến muộn, rollup và retention

### 16.1. Khóa điểm đo và duplicate semantics

Một time-series point:

~~~json
{
  "tenantId": "factory-a",
  "deviceId": "pump-07",
  "eventId": "evt-117",
  "observedAt": "2026-11-29T08:30:00Z",
  "temperatureC": 43.2,
  "sourceSequence": 117
}
~~~

Một số time-series engines xác định điểm duy nhất theo **measurement + tags + timestamp**, không tự theo `eventId`; engine khác có document ID hoặc append semantics riêng. Nếu hai events cùng timestamp/tags, một provider có thể merge/overwrite fields thay vì lưu hai rows. Adapter cần có **policy duplicate** và test trên store thật.

### 16.2. Event time khác ingest time

~~~text
observedAt = 08:30:00
ingestedAt = 08:32:12
query at   = 08:31:00
~~~

Ở 08:31, query event-time window có thể chưa thấy điểm dù thiết bị đã đo. Một truy vấn lại lúc 08:33 có thể trả nhiều điểm hơn **cho cùng cửa sổ thời gian**; đây là hệ quả late ingestion, không tự là “database trả kết quả sai”.

### 16.3. Raw samples khác aggregate/rollup

Ví dụ:

~~~text
raw readings:
  08:30:00  43.2
  08:30:05  43.6
  08:30:10  44.1

rollup 1-minute:
  min=43.2, max=44.1, avg=43.633...
~~~

Rollup có thể cập nhật bất đồng bộ hoặc chỉ nhận data trước watermark. Nếu late event 08:30:03=42.0 tới sau lúc rollup tạm tính, `min`/`avg` có thể phải cập nhật lại hoặc hệ công bố không sửa cửa sổ đã đóng.

**Không** trả rollup rồi nói đó là dữ liệu “raw exact” hoặc snapshot của mọi sự kiện đã từng xảy ra nếu retention/lateness policy không cho phép.

### 16.4. Cửa sổ, độ chính xác timestamp và timezone

Adapter phải thống nhất:

- `Instant` (UTC) cho timestamp.
- `[fromInclusive, untilExclusive)` cho range API nếu hợp nghiệp vụ.
- Conversion sang precision của provider: ns/us/ms; tránh truncate không khai báo.
- Downsampling interval/timezone rõ, nhất là lịch theo timezone doanh nghiệp.
- Max range và max points per request để tránh scan hàng tỷ samples.
- Pagination cursor/backpressure khi export dữ liệu lớn.

### 16.5. TTL và retention

~~~text
Raw retention = 7 days
5-minute aggregate retention = 90 days
Hourly aggregate retention = 2 years
~~~

Đây là **ví dụ policy**. Query 30 ngày trước có thể đọc aggregated data nhưng không còn raw points. API cần trường `aggregationPolicy`, `resolution` hoặc route riêng, không âm thầm trả hourly average khi caller yêu cầu raw 1-second readings.

### 16.6. Độ bền của stream chưa chắc là độ bền của archive

Một stream/buffer chịu tải cao có thể ACK trước khi ghi storage dài hạn theo provider contract. Nếu cần mục tiêu RPO nghiêm ngặt, phải kiểm tra durable log, replication, flush, backup và restore. Với điểm đo có giá trị pháp lý hoặc billing, source event log/ledger có thể là authority, còn time-series engine phục vụ truy vấn.

## 17. Capability detection, configuration và fail-fast

### 17.1. Không để môi trường tự đoán “strong read”

Một cấu hình **minh họa**:

~~~yaml
specializedStore:
  provider: vector-provider-a
  namespacePrefix: "manuals"
  consistency:
    readMode: "EVENTUAL"
    supportsStrongRead: false
    supportsReadYourWritesToken: false
  write:
    providerAckInterpretation: "ACCEPTED_FOR_INDEXING"
    supportsConditionalVersion: false
  recovery:
    rebuildFromAuthority: true
    sourceEventRetentionDays: 14
  limits:
    maxTopK: 50
    maxInFlight: 16
    requestDeadlineMillis: 1500
~~~

Đây chỉ là **ví dụ hợp đồng giả định**, không phải cấu hình chung hoặc default có sẵn trong bất kỳ SDK nào. Các giá trị `false` và diễn giải ACK phải được duy trì từ tài liệu/quan sát thực tế của provider, không khai báo tùy tiện để đạt review.

### 17.2. Fail startup khi capability bắt buộc không có

Giả sử nghiệp vụ tài chính yêu cầu `strongReadById` và `atomicCompareAndSet`. Nếu provider không hỗ trợ, startup/feature validation nên **từ chối enable tính năng đó** thay vì cố gắng dùng eventual reads và lập trình “sleep 50 ms”.

Ví dụ model Java:

~~~java
record StoreCapabilities(
        boolean exactLookup,
        boolean strongReadById,
        boolean conditionalVersionWrite,
        boolean bulkPerItemResults,
        boolean visibilityWatermark,
        boolean independentBackup) {}

record RequiredCapabilities(
        boolean strongReadById,
        boolean conditionalVersionWrite) {}

final class CapabilityValidator {
    static void require(
            StoreCapabilities actual,
            RequiredCapabilities required) {
        if (required.strongReadById()
                && !actual.strongReadById()) {
            throw new IllegalStateException(
                "Selected store cannot satisfy strong read contract");
        }
        if (required.conditionalVersionWrite()
                && !actual.conditionalVersionWrite()) {
            throw new IllegalStateException(
                "Selected store cannot satisfy CAS contract");
        }
    }
}
~~~

`StoreCapabilities` cần được lấy từ **khả năng đã xác minh**, không chỉ hardcode `true`. Với SDK/protocol có giới hạn theo collection, namespace, index type hoặc region, cần ánh xạ capability **theo phạm vi**.

### 17.3. Fallback phải được công bố và giới hạn

Nếu vector store offline:

- **Semantic search** có thể trả `DEPENDENCY_UNAVAILABLE` hoặc kết quả cache cũ nếu contract chấp nhận stale.
- **Exact entity lookup** có thể fallback về nguồn authoritative.
- **Những quyết định quyền/bảo mật** phải dùng nguồn đáng tin hoặc fail closed.
- **Export toàn bộ dữ liệu** không nên tự chạy full scan trong request tương tác.

Fallback không được biến một lỗi provider thành **truy vấn quét vô hạn** trên MongoDB/Cassandra/Neo4j.

### 17.4. Contract phải versioned

Khi thay provider hoặc nâng từ `sdk-v1` lên `sdk-v2`:

~~~text
contractVersion=2
  writeOutcome: ACKED_NOT_NECESSARILY_VISIBLE
  missingRead: MISS_OBSERVED
  searchApproximate: true
  supportsVersionGuard: checked
  visibilitySlo: measured
~~~

Thay đổi từ `writeAcknowledged` thành `acceptedAsync` là thay đổi semantics của application API, cần xem là breaking/feature-gated nếu caller đang dựa vào hành vi cũ. Đừng đổi class SDK rồi mặc định business contract giữ nguyên.

## 18. Deadline, backpressure, quota và circuit breaker

### 18.1. Ba ngân sách cần tách

| Ngân sách | Ví dụ | Tại sao cần |
| --- | --- | --- |
| **Per-SDK request timeout** | 1 giây | Không treo một RPC vô hạn |
| **Overall application deadline** | 2 giây | Không thử thêm sau khi caller hết thời gian |
| **Background retry age** | 15 phút | Cho phép projection retry ngoài HTTP lifecycle |

Một SDK có internal retries có thể sử dụng hết deadline khi caller đã ngắt. Timeout sau gửi không chứng minh server đã hủy operation; workflow async phải có cơ chế đối soát.

### 18.2. Bound fan-out

Giả sử một endpoint yêu cầu:

~~~text
10 devices
x 7 days
x 8 time-series shards
= 560 logical reads
~~~

Một lời gọi application API có thể làm **560 requests tới provider**. Dùng futures không giới hạn chỉ chuyển bottleneck từ thread blocking sang I/O/memory/throttling. Hard cap các chiều fan-out trước khi mở SDK calls, queue có giới hạn, semaphore per tenant/provider và backpressure khi overload.

### 18.3. Circuit breaker không thay source reconciliation

Circuit breaker giúp giảm áp lực lên dependency đang lỗi. Khi breaker mở:

- Read có thể fail fast hoặc dùng cached result **được ghi nhãn stale**.
- Write projection có thể lưu durable event và đợi worker sau.
- Không mark index success khi chưa hề gửi request.
- Không mất outbox event chỉ vì circuit breaker từ chối gọi.

Breaker trạng thái CLOSED/HALF_OPEN/OPEN không nói gì về durability của một record; nó là cơ chế điều phối tải và tính sẵn sàng.

### 18.4. Đừng biến 429 thành vòng phản hồi dương

~~~text
Provider 429
  -> app retry ngay
  -> tăng concurrency
  -> provider 429 nhiều hơn
  -> backlog + OOM
~~~

Giải pháp: exponential backoff + jitter, giảm in-flight, giữ queue bounded/durable, quan sát pressure metric và cảnh báo. Tự động tăng số workers khi provider đang reject thường phản tác dụng.

### 18.5. Tăng timeout không tạo consistency

Chờ thêm 200 ms có thể **tăng xác suất** read nhìn thấy một projection eventual, nhưng không tạo bảo đảm `read-your-writes` hay strong read nếu provider không hỗ trợ. Khi cần bảo đảm cụ thể, dùng source-of-truth read hoặc visibility barrier đã được kiểm chứng, có deadline và trường hợp `NotReady`.

## 19. Bảo mật và quản trị dữ liệu trong adapter

### 19.1. Tenant, namespace và index là quyền hạn

Một namespace:

~~~text
manuals/factory-a/manual-v3
~~~

chứa tenant và embedding model. Không lấy nguyên `namespace` hoặc `targetCollection` do caller có thể sửa, rồi dùng một API key có quyền tất cả collections để truy cập. Adapter tạo namespace từ:

1. Tenant đã xác thực.
2. Model/index generation được allowlist.
3. Cấu hình authoritative.
4. Quy tắc encoding không va chạm.

### 19.2. Secret, TLS, region và retention

- Credentials từ secret manager/workload identity; không hardcode.
- TLS với certificate validation; không tắt kiểm tra để vượt staging lỗi.
- Region/data residency được xác định theo tenant và quy định.
- RBAC/permissions giới hạn read/write/delete theo collection/index/namespace khi provider hỗ trợ.
- Encryption in transit và at rest theo contract đã xác minh.
- Log/error payload được scrub và giữ theo retention.
- Backup/DLQ/event log có quyền và retention riêng, không coi delete index là xóa mọi bản sao dữ liệu.

### 19.3. Embedding có thể lộ thông tin

Embedding không mặc nhiên là dữ liệu vô hại. Nó có thể mã hóa dấu vết nội dung nhạy cảm và bị khai thác qua similarity search/inference trong một số tình huống. Thiết kế cần:

- Không index dữ liệu bị cấm hoặc không có quyền xử lý.
- Xem embedding và metadata thuộc phạm vi phân loại dữ liệu phù hợp.
- Cân nhắc masking/PII reduction trước embedding.
- Kiểm soát tenancy và role của vector queries.
- Hỗ trợ xóa và audit cả embedding generation cũ.

### 19.4. Không log raw exceptions khi chứa thông tin nhạy cảm

SDK exception có thể mang raw request payload, URL có token, metadata filter, document ID và tenant. Log:

~~~text
provider=vector-a
operation=upsert
errorCategory=THROTTLED
requestId=req-7f...
attempt=2
schemaGeneration=manual-v3
~~~

nhưng không dùng nguyên embedding hoặc source document làm metric label. Dùng low-cardinality dimensions cho metrics, correlation ID đã bảo vệ cho trace.

## 20. Migration và đổi SDK: dữ liệu không tự chuyển đúng

### 20.1. Khi thay SDK vẫn cùng provider

Các phiên bản SDK có thể thay đổi:

- Retry mặc định, timeout, connection pooling.
- Cách parse HTTP status và exception categories.
- Bulk response ordering/context.
- Cách serialize timestamp/vector floating point.
- Authentication và region routing.
- Pagination/cursor contract.

Cần có **contract tests** chạy trên adapter mới, không chỉ sửa import cho code biên dịch.

### 20.2. Khi thay provider hoặc index generation

Một kế hoạch:

~~~text
Current: VectorStore A, index/manual-v3
Target:  VectorStore B, index/manual-v4

1. Verify capabilities + data residency.
2. Define target schema/metric/model generation.
3. Build target collection and indexing worker.
4. Backfill from authoritative source with checkpoint.
5. Replay source events after checkpoint.
6. Reconcile deletes and source versions.
7. Evaluate ANN recall + filter correctness.
8. Switch a controlled share of query traffic.
9. Check freshness/latency/cost/authorization.
10. Cut over with rollback and retention plan.
~~~

Không dùng “đọc toàn bộ vector từ store A rồi chép sang B” nếu embedding model hoặc metadata mapping thay đổi; khi cần, phải **re-embed từ source**. Cũng không chỉ đếm số upsert ACK để chứng minh index mới có đủ tài liệu.

### 20.3. Khả năng khôi phục phụ thuộc event retention

Nếu source event log chỉ giữ 3 ngày nhưng backfill 7 ngày, events phát trong giai đoạn backfill có thể bị loại khỏi log trước khi consumer xử lý. Phải kiểm tra:

- Checkpoint resume còn hợp lệ.
- Retention dài hơn thời gian backfill + outage dự kiến.
- Có cơ chế snapshot watermark để bắt delta.
- Có reconciliation từ source sau khi cutover.

Một khoản tiết kiệm nhỏ ở event retention có thể làm mất khả năng rebuild projection đáng tin.

### 20.4. Dual-write có cửa sổ lỗi

~~~text
upsert provider A -> ACK
upsert provider B -> TIMEOUT
~~~

Không dùng 2 SDK calls trong một controller rồi tuyên bố atomic. Với migration, dùng source version, durable outbox và theo dõi tiến độ A/B độc lập. Khi B timeout, dùng idempotency/version-aware reconciliation; không tự đánh dấu B fail chắc chắn hoặc phát operation mới vô điều kiện.

### 20.5. Rủi ro khi đổi mô hình dữ liệu giữa runtime

Nếu reader query model-v4 nhưng writer vẫn upsert model-v3, cả hai API có thể trả success nhưng search relevance sụp đổ. Chọn model generation qua versioned namespace/alias và contract rõ; có compatibility gate trước rollout, không dựa vào chung vector dimensions để mặc định hai embeddings tương đương.

## 21. Quan sát hệ thống: chứng minh giới hạn nhất quán và độ bền

### 21.1. Phân biệt telemetry của request và telemetry của dữ liệu

Một SDK có thể báo **latency thấp** trong khi projection **trễ nhiều phút**. Vì vậy:

| Nhóm | Metric | Mục tiêu |
| --- | --- | --- |
| Transport | `sdk_request_latency_seconds` p50/p95/p99 | Độ trễ lời gọi SDK |
| Transport | `sdk_requests_total{outcome}` | ACK, accepted async, rejected, unknown |
| Failure | `sdk_errors_total{category}` | 400/401/403/409/429/5xx/timeout theo class |
| Retry | `sdk_retry_attempts_total` | Phát hiện retry storm |
| Load | `sdk_inflight_requests` | Backpressure/concurrency |
| Load | `sdk_queue_depth` | Backlog worker |
| Data | `projection_lag_seconds` | Thời gian source đến projection |
| Data | `projection_version_gap` | Chênh version có ý nghĩa theo entity |
| Data | `missing_projection_count` | Source có mà index không có trong mẫu đối soát |
| Data | `stale_projection_count` | Index thấp hơn source version |
| Data | `unauthorized_hit_filtered_total` | Hits phải loại sau kiểm tra nguồn/quyền |
| Data | `ann_recall_at_k` | Chất lượng truy hồi trên benchmark |
| Recovery | `backup_restore_duration_seconds` | Thời gian khôi phục thử nghiệm |
| Recovery | `recovered_data_gap_seconds` | Mất mát theo thời gian qua restore drill |
| Lifecycle | `dlq_pending_events` | Events cần sửa trước khi có thể index |

Độ trễ SDK request khác **time-to-search-visible**, và backup thành công khác **restore được**.

### 21.2. Không dùng nhãn cardinality cao

Không gắn raw:

~~~text
tenantId
documentId
embedding contents
timestamp nanoseconds
operationId
access token
~~~

làm metric labels. Thay bằng:

~~~text
provider=vector-a
operation=upsert
collectionType=manuals
errorCategory=THROTTLED
outcome=UNKNOWN
schemaGeneration=manual-v3
~~~

Correlation ID có thể nằm trong trace/log được bảo vệ theo quy định, không làm metric time-series bùng cardinality.

### 21.3. Trace một operation xuyên kho

~~~text
traceId=...
  sourceCommit: MongoDB version=42 committed
  outboxEnqueue: eventId=evt-117
  queueConsume: attempt=1
  adapterUpsert: providerRequestId=req-7f, ACK
  projectionReadback: observedVersion=41 (lag)
  projectionReadback: observedVersion=42 (visible)
  checkpoint: durable outcome persisted
~~~

Đừng log một dòng `indexed=true` trước khi adapter thực sự có bằng chứng phù hợp. **Request ID của provider** giúp điều tra, nhưng không tự là bằng chứng replication hoặc restore.

### 21.4. Định nghĩa cảnh báo có hành động

Ví dụ:

1. `projection_lag_seconds` vượt SLO liên tục: kiểm tra queue/ingest pressure.
2. `WriteIndeterminate` tăng: kiểm network/timeouts và reconciliation.
3. `THROTTLED` tăng: giảm concurrency, đo hot partitions/quotas.
4. `dlq_pending_events` tăng: kiểm schema transform, dimension/model mismatch.
5. `stale_projection_count` tăng: kiểm event ordering, source versions.
6. Backup restore drill không đạt RPO/RTO: chặn khẳng định durability theo mục tiêu.
7. `ann_recall_at_k` giảm sau model/index migration: rollback hoặc thử lại cấu hình.
8. Quyền đã bị thu hồi nhưng search vẫn lộ hits: xử lý như **sự cố bảo mật**, không chỉ eventual lag thông thường.

### 21.5. Đo thời gian trong cùng miền

Một source version chỉ có thể so sánh với version cùng aggregate/version domain. Tương tự, latency đo giữa timestamp các máy lệch đồng hồ có thể âm. Có thể dùng:

- Monotonic clock cho duration trong cùng process.
- Server timestamps có nguồn và uncertainty rõ.
- Event time và ingest time tách biệt.
- End-to-end probe tạo item test và đợi visibility theo bounded policy.

Một SLO không được chứng minh bằng việc chọn những timestamps không cùng ý nghĩa.

## 22. Kiểm thử hợp đồng SDK, tính nhất quán và độ bền

### 22.1. Ba tầng kiểm thử bổ sung cho nhau

| Tầng | Kiểm thử gì | Không chứng minh được |
| --- | --- | --- |
| Unit test với fake SDK | DTO, typed outcome, parsing, retry classification, tenant scope | Replica lag, actual durability/backup |
| Integration test với provider/version thật | SDK interaction, exact read, index visibility, mapping, constraint, error semantics | Disaster recovery toàn region nếu chỉ chạy một node |
| Failure/recovery drill | Node loss, network partition, restore, replay, RPO/RTO, source reconciliation | Không suy ra mọi failure mode sẽ giống một lần thử |

Không coi unit test có `fakeSdk.success=true` là bằng chứng “vector đã durable”.

### 22.2. Unit test cho kết quả ACK

Ví dụ cho `VendorVectorIndexAdapter` ở mục 9 (JUnit 5):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class VendorAdapterTest {
    static final class FakeSdk implements VendorVectorSdk {
        VendorWriteReply reply;
        RuntimeException failure;

        @Override
        public VendorWriteReply upsert(
                VendorVectorPayload payload, Duration timeout) {
            if (failure != null) throw failure;
            return reply;
        }

        @Override
        public VendorReadReply fetchById(
                String namespace, String id, Duration timeout) {
            return new VendorReadReply(
                false, namespace, id, 0, Map.of());
        }
    }

    static UpsertManualVector command() {
        return new UpsertManualVector(
            "evt-117", "factory-a", "manual-17", 42,
            "manual-v3", List.of(0.3f, -0.4f),
            Map.of("kind", "manual"));
    }

    @Test
    void acknowledgementIsNotCalledSearchVisibility() {
        FakeSdk fake = new FakeSdk();
        fake.reply = new VendorWriteReply(
            200, "provider-req-7", null);

        var adapter = new VendorVectorIndexAdapter(
            fake, Duration.ofSeconds(1));

        WriteResult result = adapter.upsert(command());
        assertInstanceOf(WriteAcknowledged.class, result);
        assertEquals(42, ((WriteAcknowledged) result).sourceVersion());
    }

    @Test
    void transportFailureMustNotBecomeNotFoundOrSuccess() {
        FakeSdk fake = new FakeSdk();
        fake.failure = new RuntimeException("socket timeout");

        var adapter = new VendorVectorIndexAdapter(
            fake, Duration.ofSeconds(1));

        assertInstanceOf(
            WriteIndeterminate.class, adapter.upsert(command()));
    }

    @Test
    void validationStatusMustNotBecomeAutomaticRetry() {
        FakeSdk fake = new FakeSdk();
        fake.reply = new VendorWriteReply(400, "r", null);

        var adapter = new VendorVectorIndexAdapter(
            fake, Duration.ofSeconds(1));

        assertInstanceOf(
            WriteRejected.class, adapter.upsert(command()));
    }
}
~~~

Các tests này chỉ xác nhận **contract của adapter minh họa**. Trên SDK thật, phải viết integration tests cho trạng thái response/exceptions và phạm vi `write ACK` đúng của provider.

### 22.3. Ma trận integration tests

| Tình huống | Đầu ra đúng |
| --- | --- |
| Upsert mới với ID ổn định | Trả trạng thái ACK/accepted phù hợp, không hứa visibility quá mức |
| Upsert trả 202 | `WriteAcceptedAsync` và tracking/progress contract |
| Upsert timeout sau gửi | `WriteIndeterminate`, operation ID không đổi |
| SDK báo 429 | Retry có budget/jitter, không spam |
| Vector sai dimension | Rejected/permanent, không infinite retry |
| Exact read từ eventual replica ngay sau write | Miss có thể quan sát; không map source deleted |
| Provider có visibility token | Barrier test đúng namespace/version |
| ANN trả 0 hits dù exact ID lookup có | Không coi là mất durability; kiểm recall/filters |
| Search visibility sau ACK | Đo latency thực, không kiểm tra ngay rồi kết luận failed |
| Time-series late event | Event-time query có thể thay đổi theo policy |
| Hai điểm cùng timestamp/tags | Duplicate/overwrite semantics được xác minh |
| TTL raw hết hạn | API không trả raw giả từ rollup |
| Một bulk item lỗi | Trả per-item outcome, chỉ retry subset |
| Retry stale v41 sau v42 | Không overwrite mới hơn hoặc phát hiện divergence để repair |
| Delete v43 rồi stale upsert v42 | Không resurrect do version/tombstone policy |
| Cross-tenant ID tương tự | Không truy cập data tenant khác |
| SDK upgrade | Contract compatibility tests vẫn PASS |
| Provider không hỗ trợ strong read | Required capability bị từ chối |
| Search quota/topK exceeded | Validation/bounded work theo contract |

### 22.4. Fault injection

Trong môi trường được cấp phép:

~~~text
case A:
  Provider nhận write rồi mất response.
  Java phải trả UNKNOWN/INDETERMINATE, không báo chắc FAILED.

case B:
  Event v42 ghi trước v41, có retry v41.
  Final source projection không được lùi về v41.

case C:
  Projection index bị restore về snapshot cũ.
  Replay events và tombstones từ source checkpoint.

case D:
  Một replica phục vụ read trễ hơn.
  Caller có requiredVersion, phải biết chưa đủ hoặc fallback.

case E:
  Quá tải trả 429.
  Bounded queue/backoff không tạo retry storm.
~~~

Không gây failover/chaos trên production nếu không có kế hoạch vận hành và quyền rõ. Kiểm tra **end state/invariant**, không chỉ tên exception.

### 22.5. Đo restore thực thay vì dựa vào mô tả

Một runbook rehearsal:

1. Chọn namespace/index test và nguồn dữ liệu test có version.
2. Tạo điểm khôi phục/snapshot theo provider.
3. Ghi thêm events sau snapshot, gồm delete và re-create hợp lệ.
4. Restore vào môi trường test riêng; không ghi đè dữ liệu khác.
5. Replay events/CDC sau snapshot trong phạm vi được phép.
6. So sánh entity count, sourceVersion và checksum trên mẫu.
7. Đo time-to-query-ready và source-to-search lag.
8. Đánh giá RPO/RTO và điều kiện dừng rollback.

Một bản snapshot có file tồn tại **không chứng minh** restore được, cũng không chứng minh events xảy ra sau snapshot tự được phục hồi.

### 22.6. Test quyền truy cập với index trễ

1. Một tài liệu thuộc tenant A được index và searchable.
2. Source thu hồi quyền truy cập với user X.
3. Cố ý trì hoãn projection permission event.
4. User X gọi semantic search/hydrate.
5. API **không trả nội dung nhạy cảm** cho X nếu contract yêu cầu kiểm tra nguồn authoritative.

Đây là test bảo mật, không chỉ test consistency; một độ trễ projection hợp lệ về mặt dữ liệu **không được** trở thành chấp nhận được về mặt rò rỉ quyền.

## 23. Case study: trợ lý bảo trì thiết bị dựa trên nhiều kho

### 23.1. Bối cảnh

Một công ty vận hành nhà máy dùng:

| Store | Dữ liệu | Vai trò |
| --- | --- | --- |
| MongoDB | Hồ sơ thiết bị, quyền truy cập, phiên bản tài liệu | **Authoritative** cho metadata/hồ sơ |
| Cassandra | Telemetry raw/đã phân vùng theo thời gian | Lưu sự kiện và truy vấn theo device/time |
| Redis | Cache trạng thái ngắn hạn | Tăng tốc, có thể stale |
| Neo4j | Quan hệ device–site–technician | Graph, có transaction riêng |
| Vector store | Embeddings của sổ tay và hướng dẫn sửa chữa | Semantic search projection |
| Time-series store chuyên dụng | Downsample/rollup nhiệt độ, rung | Analytical projection |
| Java service | Điều phối API, adapter, outbox, authorization | Hợp đồng nghiệp vụ |

Hệ thống muốn trả lời:

> “Máy bơm `pump-07` rung mạnh trong 30 phút gần đây, tìm hướng dẫn sửa phù hợp và kiểm tra ai được phép xem.”

### 23.2. Các yêu cầu có mức tin cậy khác nhau

| Câu hỏi | Đường dữ liệu | Giới hạn phải công bố |
| --- | --- | --- |
| Đọc 30 phút readings | Cassandra/time-series | Có thể có late events; raw vs rollup |
| Tìm 5 manual tương tự | Vector ANN | Có thể thiếu/stale/approximate |
| Kiểm tra thiết bị thuộc site nào | Neo4j hoặc authoritative state tùy thiết kế | Causal/replica và graph projection lag |
| Xác nhận quyền tải manual | MongoDB/authorization authority | Không dựa vào vector metadata cũ |
| Xác nhận manual mới upload đã được searchable | Projection version/watermark hoặc test query visibility | Source commit != vector upsert != visible |

### 23.3. Luồng ghi manual

~~~text
Admin upload manual m-17 (version 42)
  |
  v
Validate metadata/access + MongoDB commit
  |
  v
Outbox ManualChanged(m-17, sourceVersion=42, modelVersion=3)
  |
  v
Embedding generation -> vector command with stable opId
  |
  v
VectorIndexPort.upsert()
  |
  +-- ACK -> ghi nhận stage ở provider
  +-- 202 -> chờ trạng thái async
  +-- 429 -> retry queue bounded
  +-- 400 dimension mismatch -> DLQ + schema fix
  +-- timeout -> UNKNOWN, reconcile/replay-safe
  |
  v
Visibility validation / source-version reconciliation
  |
  v
Projection lags/quality metrics + API freshness status
~~~

Không đánh dấu `manualSearchReady=true` trong MongoDB ngay sau khi gửi SDK call nếu sản phẩm cần **đã searchable**. Cần có một cơ chế xác nhận visibility đáng tin theo khả năng của provider.

### 23.4. Luồng query bảo mật

~~~text
User -> GET /manuals/semantic-search
  |
  v
Authenticated tenant + role
  |
  v
VectorStore ANN search (maxTopK bounded)
  |
  v
Candidate IDs, scores, sourceVersions
  |
  v
Source authoritative fetch/permission filter
  |
  v
Return safe snippets + approximate/freshness label
~~~

Vector metadata filter theo tenant vẫn cần thiết để giảm dữ liệu ngoài scope, nhưng **không đủ** nếu quyền manual vừa thay đổi ở nguồn và vector projection chưa bắt kịp.

### 23.5. Một sự cố điển hình

Giả sử:

~~~text
10:00:00  Manual m-17 v42 uploaded, MongoDB ACK.
10:00:01  Vector upsert accepted, trả 202.
10:00:02  User search, ANN không trả m-17.
10:00:03  Indexer retry từ 429, sau đó ACK.
10:00:05  Index refresh hoàn thành.
10:00:08  User search lại, nhận m-17.
~~~

Không có bằng chứng rằng v42 **chưa từng được lưu** chỉ vì 10:00:02 ANN không trả. Cần phân biệt async accepted, retry outcome, search visibility và retrieval quality.

Nếu một lúc khác vector query trả m-17 v42 nhưng MongoDB đã cập nhật v43 và thu hồi quyền, endpoint vẫn phải kiểm nguồn trước khi công bố nội dung.

### 23.6. Khi index vector mất toàn bộ

Quy trình:

1. Tái tạo collection theo embedding model/schema được quản lý.
2. Lấy danh sách manual hiện hành từ MongoDB với checkpoint.
3. Recompute embedding nếu cần (hoặc dùng embedding snapshot có kiểm chứng).
4. Replay outbox events mới hơn snapshot, gồm deletes.
5. Giữ version guard và generation.
6. Đánh giá completeness, Recall@K, permission filtering.
7. Mở lại traffic theo feature gate khi đủ SLO.

Hệ không nhất thiết mất dữ liệu nghiệp vụ nếu vector store chỉ là projection có thể rebuild, **nhưng vẫn có thể mất khả năng search trong RTO**, phát sinh chi phí tái tính embedding và không đạt RPO của projection nếu event log retention thiếu.

### 23.7. Điều gì thực sự được bảo đảm?

Contract đề xuất:

~~~text
Source metadata:
  MongoDB là authoritative, có operation ID và sourceVersion.

Vector index:
  Best-effort near-real-time projection, ANN approximate.
  Không dùng làm source-of-truth cho quyền/xóa.

Time-series analytics:
  Rollup có late-data window và raw retention riêng.

Cross-store:
  Không có ACID transaction chung.
  Outbox/retry/reconciliation đảm bảo trách nhiệm xử lý event.

Durability:
  Theo hợp đồng và restore drills từng store.
  Không suy mọi ACK đã được backup hoặc visible.
~~~

Đây là **mẫu tuyên bố kiến trúc**; cần thay bằng capability/SLO thực tế đã được xác minh trước khi dùng làm cam kết sản phẩm.

## 24. Bài tập thực hành và đáp án

### 24.1. Phân biệt bốn kết quả ghi

Adapter trả lần lượt:

~~~text
A: WriteAcknowledged(op-1, req-101, version 42)
B: WriteAcceptedAsync(op-2, tracking-11)
C: WriteRetrySuggested(op-3, THROTTLED, mayHaveApplied=true)
D: WriteIndeterminate(op-4, TRANSPORT_TIMEOUT)
~~~

**Hỏi:** Những operations nào chắc chắn đã searchable và bền vững qua region disaster?

**Đáp án:** **Không operation nào** có đủ bằng chứng chỉ từ bốn kết quả trên. A là ACK theo provider contract; B mới accepted async; C/D chưa chắc outcome. Search visibility, durability scope và restore khả năng phải được xác minh riêng.

### 24.2. Vector query trả rỗng

**Hỏi:** `semanticSearch(topK=10)` trả 0 hits có đủ để trả API `404 Manual does not exist` không?

**Đáp án:** Không. Có thể do ANN recall, score threshold, filter, embedding model mismatch, index lag hoặc thật sự chưa có dữ liệu. Với exact ID/existence, dùng authoritative source hoặc exact lookup theo contract.

### 24.3. Timeout sau upsert

**Hỏi:** Có nên tạo `UUID.randomUUID()` mới rồi upsert lại manual m-17 không?

**Đáp án:** Không nếu cùng business operation. Giữ stable operation ID, deterministic document ID, source version và replay-safe write; với provider thiếu version guard, cần serialize per-key và reconciliation.

### 24.4. Dữ liệu mới hơn có thể bị ghi đè

~~~text
Worker 1 gửi document v42.
Worker 2 gửi document v43.
Worker 1 timeout và retry v42 sau v43.
~~~

**Hỏi:** Chỉ dùng `_id` ổn định đã đủ chưa?

**Đáp án:** Chưa. `_id` ổn định tránh tạo document trùng, nhưng ordinary upsert có thể overwrite v43 bằng v42. Cần version guard, ordering, hoặc repair có kiểm chứng và contract thừa nhận giới hạn sink.

### 24.5. Read miss và read unavailable

**Hỏi:** Adapter có được `catch (Exception) { return Optional.empty(); }` không?

**Đáp án:** Không. Phân biệt missing theo scope, not-ready có version evidence, unavailable và unknown outcome. Nếu che timeout thành missing, các caller có thể xóa hoặc tạo trùng dữ liệu.

### 24.6. Two-region durability

**Hỏi:** Provider có ba replicas nên có thể tuyên bố “không mất dữ liệu khi cả region hỏng” không?

**Đáp án:** Không. Cần biết replicas đặt ở đâu, đồng bộ cách nào, ACK ở mức nào, backup/cross-region copy, RPO/RTO và restore drills. Ba replicas trong cùng failure domain không tự bảo vệ region outage.

### 24.7. Time-series late event

**Hỏi:** Vì sao cùng query 08:30–09:00 có thể trả số lượng điểm khác nhau khi chạy lúc 09:01 và 09:10?

**Đáp án:** Sự kiện đo ở 08:35 có thể đến sau vì network/device offline; rollup cũng có watermark/lateness. Cần contract event-time, ingest-time, late-data window và resolution/raw retention.

### 24.8. Vector model migration

**Hỏi:** Vì sao cùng dimension 768 không đủ để dùng query model-v4 trên index model-v3?

**Đáp án:** Hai mô hình có thể tạo các không gian embedding khác nhau dù dimension bằng nhau. Cần generation/version, re-embed và benchmark relevance/recall trước cutover.

### 24.9. Checkpoint source event

~~~text
Offset 101 applied.
Offset 102 retryable 429.
Offset 103 applied.
~~~

**Hỏi:** Có thể commit offset 104 không?

**Đáp án:** Không chỉ vì 101/103 thành công. Phải xử lý 102 hoặc durable handoff sang retry queue có ownership/trách nhiệm rõ, rồi mới checkpoint theo semantics nguồn.

### 24.10. Quyền truy cập bị thu hồi

**Hỏi:** Vector index trả metadata `allowed=true`, source vừa revoke quyền. Có thể tải manual không?

**Đáp án:** Với contract yêu cầu authorization authoritative, **không**. Phải kiểm quyền tại nguồn/authorization service hoặc fail closed; index lag không phải quyền truy cập.

### 24.11. SDK đổi version

**Hỏi:** Nếu client mới tự retry 3 lần nhưng application vẫn retry 5 lần, cần kiểm tra gì?

**Đáp án:** Tổng attempts, deadline và tăng tải khi 429/timeout; phân biệt internal retry với business replay, update config và contract tests.

### 24.12. Restore drill

**Hỏi:** Snapshot được tạo 02:00, crash 02:15, restore 03:00; có thể tuyên bố RPO=0 chỉ vì restore thành công không?

**Đáp án:** Không. Cần đối soát các writes 02:00–02:15 và nguồn event log có thể replay. RPO đo dữ liệu cuối cùng mất/không phục hồi được trong kịch bản cụ thể, không chỉ thời gian snapshot job hoàn tất.

### 24.13. Thiết kế một Java port

**Đề bài:** Hãy thiết kế `DeviceManualSearchPort` trả 10 candidates và ghi rõ model, index generation, approximate flag, freshness evidence. Yêu cầu source authorization check trước khi công bố nội dung.

**Gợi ý:** Trả `SearchResult` chứa `List<SearchHit>`, metadata và trạng thái freshness; service hydrate bằng source authority rồi filter quyền. Không trả vendor SDK response trực tiếp từ controller.

### 24.14. Viết ma trận capability

**Đề bài:** So sánh hai provider ứng viên về exact ID lookup, version guard, read-your-writes, visibility token, 429/timeout semantics, backups và data residency.

**Gợi ý:** Dùng trạng thái `Verified/Unsupported/Unknown`, ghi link tài liệu, ngày kiểm tra, version, deployment. Không điền `true` theo quảng cáo chung thiếu scope.

### 24.15. Bài tập tổng hợp

Thiết kế pipeline:

~~~text
MongoDB source -> outbox -> Java worker
  -> Vector index + Time-series rollup
  -> Search API + authorization
~~~

Yêu cầu:

1. Mỗi event có sourceVersion và operationId ổn định.
2. SDK calls có typed results và error classification.
3. Retry có bound, backoff, queue/durable handoff.
4. Không checkpoint vượt unresolved event.
5. Late update không được ghi đè newer projection.
6. Search kết quả rỗng không thành bằng chứng source absent.
7. Có quy trình delete, tombstone và restore.
8. Có integration/fault tests và SLO riêng cho lag/quality/recovery.

**Tiêu chí đạt:** bản thiết kế phải nêu được **điều gì được bảo đảm, bằng chứng gì, phạm vi nào và xử lý ra sao khi chưa biết kết quả**. Chỉ vẽ `Service -> SDK -> Database` không đáp ứng yêu cầu.

## 25. Checklist review trước khi tích hợp SDK kho chuyên dụng

1. **Source of truth được xác định** cho từng entity và invariant.
2. **Không expose vendor SDK types** trực tiếp lên controller/application domain.
3. **Port được thiết kế theo use case**, không phải `execute(Object)`.
4. **Capability matrix được xác minh** cho đúng provider/version/topology.
5. **Không khai báo strong read nếu provider không hỗ trợ**.
6. **ACK được mô tả đúng bước**: accepted/committed/replicated/visible theo contract.
7. **Durability có phạm vi failure modes và RPO/RTO**, không chỉ `durable=true`.
8. **Replication không bị nhầm là backup**.
9. **Search visibility được tách khỏi write ACK**.
10. **ANN recall được tách khỏi consistency/freshness**.
11. **Vector model, metric, dimension và namespace versioned**.
12. **Time-series raw, rollup, late events, timezone và retention rõ ràng**.
13. **Read miss không che timeout hoặc stale projection**.
14. **Typed outcomes phân biệt success, accepted, retryable, rejected, unknown**.
15. **Operation ID và document ID được định nghĩa đúng vai trò**.
16. **Source version ngăn stale event khi có hỗ trợ**; thiếu guard thì công bố giới hạn.
17. **Retry chỉ lỗi phù hợp, có budget/jitter/deadline**.
18. **Kiểm soát SDK internal retries** để không nhân vô hạn attempts.
19. **Non-idempotent append/increment có dedup hoặc nguồn authoritative**.
20. **Bulk có per-item outcomes**, không chỉ một cờ batch success.
21. **Outbox/CDC checkpoint không vượt events chưa được durable-handled**.
22. **Tombstone/delete và rebuild xử lý out-of-order events**.
23. **API phải báo partial/stale/not-ready khi phù hợp**, không lặng lẽ nói data absent.
24. **Auth, tenant namespace và IAM/RBAC không phụ thuộc input tự do**.
25. **Quyền truy cập nhạy cảm được xác minh tại authority** khi cần.
26. **TLS, credential management, data residency, PII retention được kiểm tra**.
27. **SDK lifecycle, connection pool, timeout và concurrency có cận**.
28. **Fallback không tự mở rộng thành scan/quét tất cả dữ liệu**.
29. **Metrics đo transport, data lag, retrieval quality và recovery riêng**.
30. **Có contract tests, provider integration tests và fault injection**.
31. **Restore drill kiểm chứng RPO/RTO và source replay**.
32. **Migration có versioned schema/index và rollback plan**, không chỉ update SDK dependency.

## 26. Kết luận

**Đóng gói SDK của kho chuyên dụng** không chỉ là che tên lớp của nhà cung cấp sau một interface Java. Giá trị cốt lõi là **biến những hành vi phân tán khó nhìn thành hợp đồng rõ ràng**: một lần ghi có thể đã được chấp nhận nhưng chưa searchable; một read miss có thể là projection trễ; một kết quả ANN có thể bỏ sót ứng viên dù dữ liệu đã tồn tại; một ACK không chứng minh mọi backup hay region đã có dữ liệu. Độ **nhất quán**, **độ bền**, **độ mới** và **chất lượng truy hồi** phải được đánh giá tách biệt.

Port/adapter nên dùng **kiểu kết quả có nghĩa**, source version, operation ID ổn định và error mapping theo từng SDK; retry cần có budget, idempotency và đường đối soát. Khi kết nối MongoDB, Redis, Cassandra, Neo4j với vector/time-series/search store, hãy xác định **nguồn có thẩm quyền**, dùng outbox/CDC, checkpoint an toàn và reconciliation thay vì giả định transaction xuyên kho. Mọi cam kết về read-your-writes, write ACK, replica recovery hay RPO/RTO chỉ nên được công bố khi **provider capability, cấu hình triển khai và kiểm thử khôi phục** đều hỗ trợ. Một lớp Java abstraction tốt không hứa quá mức: nó giúp người dùng và các tầng nghiệp vụ biết **điều gì đã xảy ra, điều gì chưa thể xác minh và cần làm gì tiếp theo**.

## Tài liệu tham khảo và hướng kiểm chứng

- [Apache Cassandra documentation](https://cassandra.apache.org/doc/latest/) — consistency level, replica behavior, durability và repair theo bản phát hành.
- [MongoDB consistency and read/write concerns](https://www.mongodb.com/docs/manual/reference/read-concern/) — read concern, write concern và replica semantics.
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — SDK, Bulk API, index/search và refresh behavior.
- [OpenSearch documentation](https://docs.opensearch.org/latest/) — search/index APIs và cơ chế xử lý lỗi theo bản triển khai.
- [Redis persistence documentation](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF durability và trade-offs.
- [Neo4j Java Driver documentation](https://neo4j.com/docs/java-manual/current/) — transactions, retries, bookmarks và session lifecycle.
- [AWS DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) — phạm vi strong/eventual read theo bảng và chỉ mục.

Các đường dẫn trên là tài liệu nền để kiểm chứng khái niệm tương ứng; **khả năng của vector/time-series provider cụ thể phải được xác minh trực tiếp theo phiên bản, loại deployment, account/region, topology và gói dịch vụ đang sử dụng**, không nội suy từ các kho NoSQL khác.
