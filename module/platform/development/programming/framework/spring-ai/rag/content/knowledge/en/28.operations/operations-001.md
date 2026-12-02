# Tách tiến trình nạp dữ liệu khỏi đường phục vụ câu hỏi

Một hệ thống RAG thường có hai loại công việc với đặc tính tải rất khác nhau. Nạp tài liệu cần đọc file, parse/OCR, chuẩn hóa, chia chunk, tạo embedding và ghi vector store. Phục vụ câu hỏi cần xác thực người dùng, truy xuất nhanh, dựng context và gọi chat model trong thời gian ngắn. Nếu thực hiện ingestion ngay trong request của người dùng, một file PDF lớn hoặc một đợt đồng bộ hàng nghìn tài liệu có thể chiếm CPU, bộ nhớ, kết nối database và hạn mức embedding, làm chậm cả những câu hỏi bình thường.

Trong vận hành production, hãy tách ingestion thành tiến trình nền có hàng đợi và trạng thái công việc riêng; query-serving tiếp tục phục vụ từ một index generation đã được công bố. Hai tiến trình có thể dùng chung vector store hoặc kho metadata, nhưng có vòng đời, quyền hạn, khả năng scale và chính sách lỗi riêng. Ranh giới này giúp kiểm soát tải, retry và triển khai index mới mà không làm gián đoạn đường phục vụ câu hỏi.

## 1. Mục tiêu và kết quả cần đạt

Sau bài học, bạn có thể thiết kế hệ thống Spring AI RAG trong đó:

- API nhận tài liệu chỉ xác thực yêu cầu, lưu nguồn và tạo ingestion job.
- Worker nền đọc, parse, chia chunk, embedding và ghi dữ liệu vào vùng index chưa được công bố.
- Job có trạng thái, retry, idempotency key và dead-letter handling.
- Index chỉ được phục vụ sau khi hoàn tất và vượt qua kiểm tra chất lượng tối thiểu.
- Query-serving đọc một generation đang hoạt động, áp tenant/ACL filter và không phụ thuộc ingestion worker đang chạy.
- Cập nhật hoặc thu hồi tài liệu không để lại khoảng thời gian người dùng tiếp tục đọc nội dung đã mất quyền.

Mục tiêu vận hành là giữ thời gian phản hồi của query path ổn định khi ingestion tăng tải, đồng thời bảo đảm dữ liệu mới được công bố theo một quy trình có thể quan sát và khôi phục.

## 2. Nhìn vào hai đường xử lý

**Ingestion path** xử lý dữ liệu đầu vào và có thể kéo dài từ vài giây đến nhiều phút. Công việc này phù hợp với queue, worker pool và retry có kiểm soát.

**Query-serving path** xử lý request tương tác và cần latency thấp. Nó chỉ đọc nguồn đã được index và công bố, không parse file hoặc chờ embedding cho tài liệu mới.

```mermaid
flowchart LR
    subgraph Ingestion["Ingestion path - tiến trình nền"]
        A[Upload / Connector / CDC] --> B[API xác thực nguồn]
        B --> C[(Source metadata + Outbox)]
        C --> D[Message broker]
        D --> E[Ingestion worker]
        E --> F[Reader / Parser / OCR]
        F --> G[Normalize / Chunk]
        G --> H[Embedding]
        H --> I[(Staging vector index)]
        I --> J[Validate / Publish generation]
        J --> K[(Active index pointer)]
    end
    subgraph Serving["Query-serving path - tiến trình tương tác"]
        L[Question API] --> M[Authenticate / Authorize]
        M --> N[Resolve active generation]
        N --> O[Retriever + ACL filter]
        O --> P[Context + Chat model]
        P --> Q[Answer + Citation]
    end
    K --> N
    I -. chỉ đọc sau publish .-> O
```

Hai path có thể dùng chung một cluster vector database, nhưng phải phân biệt dữ liệu staging với dữ liệu đã publish bằng collection/namespace hoặc generation metadata. Không để query-serving tìm thấy chunk đang ghi dở.

## 3. Vì sao không chạy ingestion trong request hỏi đáp?

Giả sử một API vừa nhận câu hỏi vừa kiểm tra xem có tài liệu mới, rồi parse, chunk và embed tài liệu trước khi truy xuất. Request đó sẽ phải chờ các bước I/O và model embedding, đồng thời cạnh tranh tài nguyên với những request khác.

| Công việc | Đặc tính tải | Tác động nếu đặt trên query path |
|---|---|---|
| Parse PDF/DOCX/HTML | CPU và memory có thể tăng đột biến | Tăng GC, thread contention và latency |
| OCR | CPU/GPU, thời gian không ổn định | Giữ request mở lâu |
| Chunking | CPU và cấp phát object | Tranh chấp tài nguyên với request |
| Embedding batch | Network, provider quota và chi phí | Cạn connection hoặc rate limit |
| Ghi vector store | I/O và index maintenance | Tranh chấp read/write, giảm throughput |
| Reindex toàn bộ corpus | Tải kéo dài, có thể rất lớn | Làm query chậm hoặc index không ổn định |

Tách tiến trình cho phép scale worker theo backlog và scale query service theo lưu lượng câu hỏi. Khi embedding provider bị rate limit, worker có thể giảm concurrency và retry; query-serving vẫn phục vụ từ generation hiện hành.

## 4. Phân định trách nhiệm giữa các thành phần

| Thành phần | Trách nhiệm chính | Không nên đảm nhiệm |
|---|---|---|
| Document API | Xác thực uploader, kiểm tra metadata, lưu source record, tạo job | Parse/OCR và chờ embedding hoàn tất |
| Outbox relay | Chuyển event đã commit sang broker | Quyết định nội dung nào được truy xuất |
| Message broker | Lưu và phân phối job, điều tiết consumer | Thay thế source of truth hoặc ACL service |
| Ingestion worker | Đọc nguồn, parse, chunk, embed, ghi staging index | Phục vụ câu hỏi tương tác |
| Index publisher | Kiểm tra generation và chuyển active pointer | Cho phép publish khi dữ liệu chưa hoàn chỉnh |
| Query-serving API | Xác thực, truy xuất generation active, dựng context, gọi model | Parse file hoặc đợi ingestion |
| Metadata/authorization service | Quản lý tenant, owner, version, ACL và trạng thái nguồn | Tin metadata do client hoặc nội dung tài liệu tự khai báo |

Có thể triển khai các thành phần thành hai ứng dụng Spring Boot độc lập hoặc hai deployment profile có process riêng. Dù cách đóng gói nào, ingestion và serving cần có resource limit, health check và quyền service account riêng.

## 5. Thiết kế hợp đồng ingestion job

Message nên mô tả một công việc có thể lặp lại và tái xử lý. Không cần gửi toàn bộ nội dung file qua broker; thường chỉ gửi định danh nguồn và version để worker tải dữ liệu từ kho nguồn có quyền.

Ví dụ event:

```json
{
  "eventId": "evt-7f91",
  "eventType": "DOCUMENT_VERSION_READY",
  "tenantId": "tenant-a",
  "sourceId": "runbook-deployment",
  "sourceVersion": "v12",
  "contentHash": "sha256:example-hash",
  "storageRef": "object://knowledge/tenant-a/runbook-deployment/v12",
  "requestedAt": "2026-11-28T10:00:00Z",
  "schemaVersion": 1
}
```

Các trường cần được xác minh:

- `eventId` định danh event để consumer nhận diện delivery trùng.
- `tenantId`, `sourceId` và `sourceVersion` được tạo từ metadata đã xác thực.
- `contentHash` xác nhận nội dung worker tải về đúng với version đã yêu cầu.
- `storageRef` là tham chiếu nội bộ, không phải URL tùy ý do người dùng cung cấp.
- `schemaVersion` cho phép nâng cấp hợp đồng message có kiểm soát.

Không đưa credential, access token, nội dung nhạy cảm hoặc toàn bộ tài liệu vào message nếu không cần thiết. Worker lấy file bằng service identity có quyền đọc đúng nguồn/tenant và kiểm tra hash trước khi xử lý.

## 6. Tránh mất event bằng transactional outbox

Một lỗi phổ biến xảy ra khi API lưu source record vào database rồi gửi message đến broker bằng hai thao tác độc lập. Nếu database commit thành công nhưng publish thất bại, tài liệu tồn tại nhưng không bao giờ được ingest. Nếu publish thành công rồi transaction database rollback, worker có thể nhận event trỏ đến source không tồn tại.

Transactional outbox ghi source state và outbox event trong cùng một database transaction. Một relay riêng đọc các outbox row đã commit và publish lên broker. Relay có thể publish trùng nếu chết sau khi broker nhận message nhưng trước khi đánh dấu row đã gửi; vì vậy consumer vẫn phải idempotent.

```java
@Service
class DocumentRegistrationService {

    private final SourceRepository sources;
    private final OutboxRepository outbox;

    DocumentRegistrationService(
            SourceRepository sources,
            OutboxRepository outbox) {
        this.sources = sources;
        this.outbox = outbox;
    }

    @Transactional
    SourceVersion register(
            AuthenticatedPrincipal principal,
            UploadCommand command) {

        AuthorizedUpload upload =
            validateAndAuthorize(principal, command);

        SourceVersion version = sources.saveNewVersion(
            upload.tenantId(),
            upload.sourceId(),
            upload.storageRef(),
            upload.contentHash()
        );

        outbox.append(
            DocumentVersionReady.from(version)
        );

        return version;
    }
}
```

`SourceRepository`, `OutboxRepository`, `AuthenticatedPrincipal` và `DocumentVersionReady` là abstraction của ứng dụng. Ví dụ chỉ minh họa ranh giới transaction: source version và event outbox cùng commit hoặc cùng rollback. Việc upload object storage thường không nằm trong transaction database; cần upload vào vùng tạm, xác minh hash rồi mới đăng ký version hoặc có quy trình dọn object mồ côi.

Relay nên đánh dấu event đã publish sau khi broker xác nhận. Theo dõi tuổi của outbox row chưa publish để phát hiện relay bị dừng hoặc broker không nhận message.

## 7. Xây dựng ingestion worker theo các bước độc lập

Worker thực hiện pipeline:

1. Nhận event và kiểm tra schema, tenant, source version.
2. Đọc job state để xác định version đã xử lý hay chưa.
3. Tải nội dung từ storage bằng service identity.
4. Xác minh content hash và loại file.
5. Dùng Spring AI `DocumentReader`/ETL pipeline để parse thành `Document`.
6. Chuẩn hóa nội dung và gắn provenance/ACL metadata do server xác thực.
7. Dùng `TokenTextSplitter` hoặc transformer phù hợp để chia chunk.
8. Tạo embedding theo batch và ghi vào staging vector index.
9. Kiểm tra số lượng chunk, metadata, lỗi embedding và khả năng truy xuất.
10. Publish generation hoặc source version khi mọi kiểm tra bắt buộc thành công.
11. Ghi trạng thái job hoàn tất và acknowledge message.

Một service xử lý minh họa:

```java
@Component
class DocumentIngestionWorker {

    private final SourceLoader sourceLoader;
    private final DocumentPipeline documentPipeline;
    private final StagingIndexWriter stagingIndex;
    private final IngestionJobRepository jobs;
    private final IndexPublisher publisher;

    void process(DocumentVersionReady event) {
        if (!jobs.claimIfNotCompleted(event.eventId())) {
            return; // Event đã được xử lý hoặc đang có worker khác giữ.
        }

        try {
            SourcePayload payload = sourceLoader.load(
                event.tenantId(),
                event.storageRef()
            );
            verifyHash(payload, event.contentHash());

            List<Document> documents =
                documentPipeline.readNormalizeAndChunk(payload);

            List<Document> versionedChunks =
                attachTrustedMetadata(documents, event);

            stagingIndex.write(
                event.tenantId(),
                event.sourceId(),
                event.sourceVersion(),
                versionedChunks
            );

            validateStagedVersion(event, versionedChunks);
            publisher.publishSourceVersion(event);
            jobs.markCompleted(event.eventId());
        }
        catch (RetryableIngestionException ex) {
            jobs.markRetryableFailure(event.eventId(), ex);
            throw ex;
        }
        catch (Exception ex) {
            jobs.markFailed(event.eventId(), ex);
            throw ex;
        }
    }
}
```

Đây là skeleton kiến trúc; các repository, loader, writer và publisher là thành phần của ứng dụng. Cần triển khai transaction/job lease để hai consumer không cùng xử lý một event, và phân biệt lỗi tạm thời với lỗi dữ liệu không thể khắc phục. Chỉ đánh dấu job completed sau khi publish đã được xác nhận.

## 8. Sử dụng Spring AI trong ingestion pipeline

Spring AI cung cấp các abstraction để đọc, chuyển đổi và ghi tài liệu:

| Abstraction | Vai trò trong worker |
|---|---|
| `DocumentReader` | Đọc nguồn và tạo danh sách `Document` |
| `DocumentTransformer` | Chuẩn hóa, lọc, bổ sung metadata hoặc chia nhỏ |
| `TokenTextSplitter` | Chia văn bản thành chunk theo giới hạn token/kích thước |
| `EmbeddingModel` | Tạo vector cho nội dung chunk |
| `VectorStore` | Ghi và truy xuất vector cùng metadata |
| ETL pipeline | Kết nối reader, transformer và writer thành luồng xử lý |

Ví dụ về ý tưởng nối reader, splitter và vector store:

```java
List<Document> sourceDocuments = documentReader.get();

List<Document> chunks = tokenTextSplitter.apply(sourceDocuments);

List<Document> trustedChunks = chunks.stream()
    .map(chunk -> withVerifiedMetadata(
        chunk,
        tenantId,
        sourceId,
        sourceVersion,
        contentHash
    ))
    .toList();

stagingVectorStore.add(trustedChunks);
```

Đoạn code thể hiện thứ tự xử lý; `documentReader`, `tokenTextSplitter` và `stagingVectorStore` được cấu hình trong ingestion worker. Metadata tenant/source/version phải được lấy từ event đã xác minh và registry, không lấy từ text hoặc metadata do file upload tự khai báo.

`VectorStore.add(...)` là thao tác ghi tài liệu phổ biến trong Spring AI. Cách đặt collection, namespace, upsert, delete và filter khác nhau theo vector store adapter. Không giả định mọi backend hỗ trợ transaction hoặc alias swap giống nhau; hãy đóng gói khác biệt đó trong `StagingIndexWriter` và `IndexPublisher`.

## 9. Idempotency: xử lý lại không nhân đôi dữ liệu

Message broker thường cung cấp at-least-once delivery. Consumer có thể nhận lại một event khi acknowledgement thất bại, worker restart hoặc broker redeliver. Vì vậy, pipeline cần idempotent.

Một chunk ID có thể được tạo ổn định từ:

`tenantId + sourceId + sourceVersion + chunkOrdinal + chunkContentHash + chunkerVersion`.

Với cùng input và cùng pipeline version, worker tạo cùng chunk IDs. Nếu retry, writer ghi lại cùng IDs theo semantics upsert của backend hoặc kiểm tra tồn tại trước khi ghi. Không tạo UUID ngẫu nhiên mới cho mỗi lần retry nếu việc đó khiến chunk bị nhân đôi.

| Thành phần | Cơ chế idempotency |
|---|---|
| Event consumer | Unique constraint trên `eventId` hoặc job key |
| Source version | Unique `(tenantId, sourceId, sourceVersion)` |
| Chunk | Deterministic ID theo source/version/chunk/pipeline |
| Embedding | Cache/fingerprint theo content và embedding model version |
| Publish | Compare-and-set active generation hoặc source version |
| Cleanup | Delete theo source/version/generation có thể chạy lặp |

Không chỉ dựa vào cờ `processed=true` trong memory của worker. Job state cần lưu bền vững và có lease/heartbeat để worker khác có thể tiếp quản khi process chết.

## 10. Ghi staging index và publish nguyên tử

Nếu ghi trực tiếp vào index đang phục vụ, query có thể thấy một phần tài liệu mới trong khi các chunk còn lại chưa được ghi. Với cập nhật tài liệu, query còn có thể trộn chunk của version cũ và mới.

Một cách an toàn là dùng generation:

1. Worker ghi toàn bộ chunk của source version vào staging namespace hoặc generation mới.
2. Kiểm tra số chunk, metadata, vector dimensions và một số truy vấn smoke test.
3. Ghi trạng thái version là `READY`.
4. Publisher cập nhật active pointer trong metadata database bằng compare-and-set.
5. Query-serving lấy active generation và filter retrieval theo generation đó.
6. Generation cũ được giữ trong thời gian rollback/retention rồi mới cleanup.

```mermaid
flowchart TD
    A[Active generation G41] --> Q[Query-serving đọc G41]
    B[Worker ghi G42 staging] --> C[Validate G42]
    C --> D{Validation pass?}
    D -->|Không| E[Giữ G41, đánh dấu G42 failed]
    D -->|Có| F[Atomic switch active pointer sang G42]
    F --> R[Query-serving request mới đọc G42]
    R --> G[Giữ G41 trong thời gian rollback]
    G --> H[Cleanup G41 khi hết retention]
```

Nếu vector store hỗ trợ collection alias hoặc namespace swap, có thể dùng cơ chế đó. Nếu không, active pointer trong metadata database là nguồn quyết định generation nào được query. Cần bảo đảm pointer update là atomic và query request đọc pointer một lần rồi dùng nhất quán cho toàn bộ truy vấn.

Không publish chỉ vì worker đã ghi xong một batch. Generation chỉ sẵn sàng khi toàn bộ manifest dự kiến đã hoàn thành và các kiểm tra bắt buộc đều đạt.

## 11. Cập nhật từng tài liệu và thu hồi tài liệu

Với corpus lớn, không phải lần cập nhật nào cũng cần rebuild toàn bộ index. Có thể version hóa từng source:

- Tạo source version mới và index các chunk vào vùng version mới.
- Validate rồi đổi `activeSourceVersion` cho source đó.
- Query filter chỉ nhận version active của từng source.
- Cleanup version cũ sau thời gian rollback.

Tuy nhiên, nếu query cần một snapshot nhất quán toàn corpus, generation theo collection sẽ dễ kiểm soát hơn. Chọn chiến lược theo yêu cầu freshness và quy mô dữ liệu.

Khi tài liệu bị thu hồi hoặc ACL bị giảm, quyền truy cập phải bị chặn ngay ở metadata/authorization layer. Không chờ worker xóa hết vector cũ rồi mới thu hồi quyền. Query-serving cần áp trạng thái source và ACL hiện tại vào filter hoặc kiểm tra authorization trước khi hydrate context. Sau đó worker chạy cleanup bất đồng bộ để xóa chunk/vector không còn dùng.

Đối với tài liệu bị xóa, có thể ghi tombstone/deny record trong control plane ngay khi yêu cầu xóa được chấp nhận. Query path phải loại source bị tombstone kể cả khi vector store chưa hoàn tất xóa vật lý.

## 12. Query-serving path chỉ đọc index đã publish

Query-serving API không cần biết worker đang parse tài liệu nào. Nó cần:

1. Xác thực principal và tenant.
2. Lấy active generation/source version từ control plane.
3. Dựng filter tenant, ACL, trạng thái và generation ở server.
4. Truy xuất topK candidate từ vector store.
5. Kiểm tra lại quyền và trạng thái source trước khi đưa nội dung vào context.
6. Gọi chat model và tạo citation từ source reference đã xác minh.

Ví dụ:

```java
public List<Document> retrieveForQuestion(
        AuthenticatedPrincipal principal,
        String query) {

    ServingSnapshot snapshot =
        indexCatalog.currentSnapshot(principal.tenantId());

    Filter.Expression filter = authorizationPolicy
        .buildRetrievalFilter(principal, snapshot);

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(8)
        .filterExpression(filter)
        .build();

    List<Document> candidates =
        servingVectorStore.similaritySearch(request);

    return sourceAuthorizer.retainReadableCurrentVersions(
        principal,
        snapshot,
        candidates
    );
}
```

`IndexCatalog`, `ServingSnapshot`, `AuthorizationPolicy` và `SourceAuthorizer` là abstraction của ứng dụng. Filter phải bao gồm generation/version đang active cùng quyền tenant/ACL. `SourceAuthorizer` là lớp kiểm tra cuối để loại source bị revoke hoặc tombstone trước khi context được tạo.

Nếu active pointer thay đổi giữa hai request, request đang chạy vẫn dùng snapshot đã đọc lúc bắt đầu. Điều này tạo hành vi nhất quán trong phạm vi một request. Nếu policy yêu cầu thu hồi khẩn cấp có hiệu lực ngay cả với request đang chạy, cần kiểm tra trạng thái lần cuối trước khi trả dữ liệu.

## 13. Retry, backoff và dead-letter queue

Không phải lỗi ingestion nào cũng nên retry. Phân loại lỗi giúp worker tránh lặp vô hạn:

| Nhóm lỗi | Ví dụ | Xử lý |
|---|---|---|
| Tạm thời | Timeout object storage, HTTP 429, vector store unavailable | Retry với exponential backoff và jitter |
| Có thể khắc phục bằng cấu hình | Embedding model sai tên, schema chưa sẵn sàng | Dừng job, cảnh báo và sửa cấu hình |
| Dữ liệu không hợp lệ | File hỏng, MIME không hỗ trợ, hash không khớp | Đánh dấu rejected/failed, không retry liên tục |
| Vượt giới hạn | File quá lớn, archive expansion bất thường | Từ chối hoặc chuyển xử lý chuyên biệt |
| Lỗi code/serialization | Bug parser hoặc schema event không tương thích | DLQ, giữ payload và trace để điều tra |

Retry nên có số lần tối đa, exponential backoff, jitter và phân biệt HTTP 429/5xx với lỗi 4xx không thể khắc phục. Khi hết retry, chuyển message vào dead-letter queue (DLQ) cùng reason code và event ID. Không ghi toàn bộ nội dung tài liệu nhạy cảm vào DLQ log.

DLQ cần có quy trình vận hành: xem reason, sửa dữ liệu/cấu hình, xác định source version còn hợp lệ rồi replay bằng event/job ID có kiểm soát. Replay phải giữ idempotency để không nhân đôi chunk.

## 14. Backpressure và điều tiết tải ingestion

Queue hấp thụ burst nhưng không làm tăng vô hạn năng lực xử lý. Nếu tốc độ nhận job lớn hơn tốc độ worker hoàn thành, backlog sẽ tăng và dữ liệu mới ngày càng trễ.

Các nút điều tiết:

- Giới hạn số worker và concurrency của mỗi worker.
- Giới hạn batch size gửi embedding provider.
- Dùng rate limiter theo provider/model và tenant quota.
- Giới hạn file size, số trang, số chunk và tổng token.
- Pause hoặc giảm consumer concurrency khi vector store quá tải.
- Ưu tiên job theo loại nguồn hoặc SLA nhưng tránh starvation.
- Dùng queue riêng cho OCR/reindex nặng nếu tài nguyên khác biệt.

Một số chỉ số nên theo dõi là queue depth, oldest message age, ingestion throughput, embedding rate-limit count, worker utilization, retry rate và thời gian từ source update đến publish. Chỉ tăng worker khi bottleneck nằm ở worker; nếu provider đã rate limit, tăng concurrency chỉ làm lỗi nhiều hơn.

## 15. Scale và triển khai độc lập

Ingestion worker và query-serving có profile tài nguyên khác nhau:

| Thuộc tính | Ingestion worker | Query-serving |
|---|---|---|
| Scaling signal | Queue lag, job throughput | Request rate, p95/p99 latency |
| CPU/memory | Parse/OCR/chunk có thể nặng | Thường ưu tiên latency và connection |
| Network | Object storage, embedding API, vector write | Vector read, chat model API |
| Failure tolerance | Có thể retry và xử lý chậm | Cần timeout và trả lỗi nhanh |
| Deployment | Rolling worker pool, job schema compatibility | Rolling API instances, backward-compatible index reads |
| Credential | Read source, write staging index, publish theo quyền | Read active index, đọc ACL, gọi chat model |

Dùng service account tối thiểu. Worker cần quyền đọc nguồn và ghi staging; chỉ publisher hoặc role được ủy quyền mới được đổi active pointer. Query-serving chỉ cần đọc index active và metadata quyền. Không cấp cho query-serving quyền ghi/xóa vector nếu không có nghiệp vụ cần thiết.

Readiness của query-serving nên dựa trên khả năng phục vụ từ index active và dependency cần thiết. Không đánh dấu query API unhealthy chỉ vì ingestion queue đang có backlog; nếu generation active vẫn tốt, câu hỏi có thể tiếp tục được phục vụ trong khi dữ liệu mới đang chờ.

## 16. Consistency và thời gian dữ liệu mới xuất hiện

Tách ingestion tạo ra độ trễ giữa lúc tài liệu được đăng ký và lúc query có thể tìm thấy nó. Đây là eventual consistency có chủ đích; cần công bố trạng thái rõ ràng.

Một trạng thái job có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| `RECEIVED` | API đã nhận yêu cầu |
| `QUEUED` | Event đã được ghi outbox và chờ broker/worker |
| `PROCESSING` | Worker đang đọc, parse hoặc embedding |
| `STAGED` | Chunk đã ghi vào vùng staging |
| `VALIDATING` | Đang kiểm tra generation/source version |
| `PUBLISHED` | Query-serving có thể truy xuất version mới |
| `RETRYING` | Lỗi tạm thời, đang chờ retry |
| `FAILED` | Job dừng do lỗi không tự phục hồi |
| `REJECTED` | Dữ liệu không đạt policy hoặc validation |

API upload có thể trả `202 Accepted` cùng job ID. Client theo dõi trạng thái qua endpoint riêng. Không thông báo “đã sẵn sàng tìm kiếm” khi mới chỉ upload xong hoặc ghi staging.

Nếu nghiệp vụ cần read-your-write, API có thể chờ trạng thái `PUBLISHED` trong một thời hạn ngắn rồi trả kết quả; nếu quá hạn, trả trạng thái đang xử lý để client poll tiếp. Không giữ HTTP request mở suốt quá trình OCR/embedding.

## 17. Bảo mật ranh giới ingestion và serving

Tách process giúp giới hạn quyền nhưng không tự bảo đảm an toàn. Cần bảo vệ:

- Xác minh uploader và tenant ở API trước khi tạo source record.
- Worker tải file qua storage reference nội bộ; không fetch URL tùy ý trong event.
- Parser/OCR chạy sandbox, giới hạn CPU, memory, thời gian và network egress.
- Kiểm tra MIME, file signature, archive expansion, content hash và kích thước.
- Gắn tenant, ACL, source version và trạng thái từ metadata đã xác minh vào mọi chunk.
- Query-serving luôn dựng filter quyền từ principal hiện tại.
- Không tin metadata trong tài liệu như `tenant_id`, `approved` hoặc `is_public`.
- Chặn source bị quarantine/tombstone trước khi hydrate context.
- Không log raw document, token hoặc credential trong job event và trace.

Worker có thể xử lý nội dung độc hại hoặc prompt injection trong tài liệu. Việc scan và phân loại nội dung cần xảy ra trước publish; tài liệu được index vẫn phải được xem là dữ liệu không tin cậy khi đưa vào prompt.

## 18. Kiểm thử vận hành

Tạo integration test với broker giả lập hoặc container test, database và vector store test. Các kịch bản cần bao phủ:

| Kịch bản | Kết quả cần xác minh |
|---|---|
| API commit source và outbox | Có đúng một event logic được relay |
| Broker publish trùng | Consumer không tạo chunk trùng |
| Worker chết sau khi ghi một phần chunk | Retry tiếp tục cùng version và deterministic IDs |
| Embedding provider trả 429 | Backoff, giảm concurrency, không mất job |
| File hỏng hoặc hash sai | Job rejected/failed, không publish |
| Worker ghi staging thành công nhưng validation fail | Active generation vẫn giữ nguyên |
| Publish pointer thất bại | Query vẫn đọc generation cũ |
| Publish thành công | Request mới dùng generation mới |
| ACL bị thu hồi khi cleanup chưa xong | Query filter/authorization chặn source ngay |
| Query chạy trong lúc ingestion backlog tăng | Latency serving không bị parse/OCR chi phối |
| DLQ replay | Job có thể chạy lại mà không nhân đôi dữ liệu |
| Broker hoặc worker dừng | Outbox/backlog được quan sát và xử lý sau phục hồi |

### Kiểm tra idempotency

Gửi cùng event hai lần và xác minh số chunk trong staging không tăng sau lần xử lý thứ hai. Nếu dùng vector store không có upsert, kiểm tra writer có cách phát hiện và bỏ qua deterministic IDs đã tồn tại hoặc xóa version staging trước khi ghi lại.

### Kiểm tra isolation giữa hai path

Tạo tải ingestion lớn trong môi trường test và gửi query đồng thời. So sánh p95/p99 latency, error rate và connection pool của query-serving với baseline. Query API không được gọi reader, splitter hoặc embedding model cho tài liệu mới trong request path.

## 19. Quan sát và cảnh báo

Theo dõi từng giai đoạn để biết backlog nằm ở đâu:

| Metric | Mục đích |
|---|---|
| `ingestion_queue_depth` | Số job đang chờ |
| `ingestion_oldest_message_age` | Tuổi message cũ nhất |
| `ingestion_jobs_received_total` | Tốc độ nhận job |
| `ingestion_jobs_published_total` | Throughput publish thành công |
| `ingestion_job_duration` | Thời gian xử lý theo loại file/source |
| `ingestion_retry_total` | Tỷ lệ retry |
| `ingestion_dlq_total` | Số job vào DLQ |
| `embedding_rate_limit_total` | Mức độ bị provider throttling |
| `staging_validation_failure_total` | Generation/source version không đạt kiểm tra |
| `index_publish_lag` | Thời gian từ source registration đến publish |
| `active_index_generation` | Generation hiện đang phục vụ |
| `query_serving_latency` | p50/p95/p99 của query path |
| `query_serving_error_rate` | Tỷ lệ lỗi của đường phục vụ |

Tách dashboard ingestion và serving nhưng liên kết bằng trace/job ID có kiểm soát. Không dùng tenant ID, source title hoặc raw query làm metric label có cardinality cao. Alert nên tập trung vào oldest message age, DLQ tăng, publish lag vượt SLA, active generation không sẵn sàng và query latency tăng.

## 20. Những lỗi kiến trúc thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Parse/embedding trong request hỏi đáp | Latency khó dự đoán, request timeout | Đẩy ingestion sang worker nền |
| Gửi event trước khi source transaction commit | Worker đọc source chưa tồn tại | Transactional outbox |
| Consumer giả định message chỉ đến một lần | Chunk/vector bị nhân đôi | Idempotency key và deterministic chunk ID |
| Ghi thẳng vào active index | Query thấy dữ liệu cập nhật dở | Staging generation và publish pointer |
| Publish khi mới ghi một batch | Generation thiếu chunk | Manifest và validation trước publish |
| Chờ vector delete mới thu hồi quyền | Nội dung đã revoke vẫn truy xuất được | Tombstone/ACL filter có hiệu lực tức thì |
| Worker và serving dùng chung quyền rộng | Một lỗi có thể ghi/xóa dữ liệu đang phục vụ | Service account và least privilege riêng |
| Tăng worker khi provider rate limit | Retry và chi phí tăng | Rate limiter, backoff và concurrency control |
| Không có trạng thái job | Người dùng không biết tài liệu đã sẵn sàng chưa | Job state machine và status API |
| Không có DLQ/replay | Lỗi dữ liệu làm kẹt queue hoặc mất job | DLQ, reason code và quy trình replay |
| Query readiness phụ thuộc ingestion queue | Serving bị đánh dấu unhealthy không cần thiết | Health check theo active index và dependency serving |

## 21. Quy trình triển khai từng bước

1. Xác định source of truth, tenant, owner, source version và trạng thái tài liệu.
2. Thiết kế ingestion event chỉ chứa metadata/reference cần thiết.
3. Ghi source version và outbox event trong cùng transaction.
4. Cấu hình broker, retry, DLQ và consumer concurrency.
5. Xây worker với reader, parser/OCR, normalization, chunker, embedding và staging writer.
6. Tạo deterministic chunk IDs và job state bền vững để xử lý at-least-once.
7. Xây validation và manifest để xác nhận generation/source version đầy đủ.
8. Publish bằng atomic pointer hoặc cơ chế alias/namespace được backend hỗ trợ.
9. Cập nhật query-serving để chỉ đọc generation active và áp ACL filter phía server.
10. Xây tombstone/deny path để thu hồi quyền ngay cả khi vector cleanup chưa hoàn tất.
11. Tách deployment, resource limit, service account và scaling signal của hai path.
12. Kiểm thử duplicate delivery, worker crash, provider throttling, publish failure và query dưới tải ingestion.
13. Thiết lập dashboard cho queue lag, job duration, publish lag, DLQ và query latency.

## 22. Checklist trước production

- [ ] Query-serving không parse file, chạy OCR hoặc tạo embedding cho tài liệu mới.
- [ ] Source record và outbox event được commit nguyên tử.
- [ ] Event có schema version, source version, content hash và reference đã xác minh.
- [ ] Worker xử lý at-least-once một cách idempotent.
- [ ] Job state có lease/heartbeat và hỗ trợ tiếp quản khi worker chết.
- [ ] Parser/OCR có sandbox và resource limit.
- [ ] Mọi chunk giữ tenant, ACL, source ID/version và provenance.
- [ ] Dữ liệu ghi vào staging trước khi publish.
- [ ] Chỉ generation đã validate mới trở thành active.
- [ ] Query-serving dùng active generation nhất quán trong một request.
- [ ] ACL revoke/tombstone có hiệu lực trước khi vector cleanup hoàn tất.
- [ ] Retry có backoff/jitter, có giới hạn và có DLQ/replay.
- [ ] Worker và serving có quyền, resource limit và scaling policy riêng.
- [ ] Có job status API và SLA cho thời gian publish.
- [ ] Dashboard/alert bao phủ queue lag, publish lag, DLQ và serving latency.
- [ ] Có test duplicate event, partial write, worker crash và serving dưới tải ingestion.

Tách ingestion khỏi query-serving tạo ra ranh giới vận hành rõ ràng: worker có thể xử lý chậm, retry hoặc scale theo backlog; query API tiếp tục đọc generation đã publish với quyền hiện hành. Kết hợp outbox, idempotency, staging, atomic publish và kiểm tra ACL giúp dữ liệu được cập nhật có kiểm soát mà không biến quá trình nạp tài liệu thành điểm nghẽn của trải nghiệm hỏi đáp.

## Tài liệu tham khảo

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference — Document Readers and Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [AWS Prescriptive Guidance — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
