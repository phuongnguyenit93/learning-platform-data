# Quản lý lịch cập nhật và mức độ mới của kho tài liệu

Trong ứng dụng **SPRING_AI_RAG**, chất lượng câu trả lời phụ thuộc vào việc kho tri thức có phản ánh đúng trạng thái hiện tại của các nguồn hay không. Một policy vừa được sửa nhưng vector store vẫn giữ revision cũ có thể khiến trợ lý trả lời sai dù retrieval và generation hoạt động bình thường. Tương tự, một tài liệu đã bị thu hồi nhưng chunk vẫn còn trong index có thể tiếp tục xuất hiện trong context.

Quản lý freshness cần phối hợp lịch cập nhật, đồng bộ thay đổi, versioning, xóa dữ liệu cũ và giám sát độ trễ. Lịch chạy chỉ quyết định khi nào hệ thống kiểm tra nguồn; nó không chứng minh dữ liệu đã được cập nhật thành công. Cần lưu checkpoint, xác minh kết quả ghi index và đo khoảng thời gian từ lúc nguồn thay đổi đến lúc revision mới có thể được truy xuất.

## 1. Freshness của kho tri thức là gì?

Freshness mô tả mức độ cập nhật của nội dung trong kho tri thức so với nguồn có thẩm quyền. Một tài liệu có thể đã được ingest thành công từ lâu nhưng không còn mới nếu nguồn thay đổi sau lần đồng bộ gần nhất.

Phân biệt một số mốc thời gian:

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `source_updated_at` | Thời điểm nguồn xác nhận nội dung thay đổi | Policy được sửa lúc 09:00 |
| `change_detected_at` | Thời điểm connector phát hiện thay đổi | Poller thấy revision mới lúc 09:04 |
| `ingest_started_at` | Thời điểm job bắt đầu xử lý | Worker bắt đầu lúc 09:05 |
| `indexed_at` | Thời điểm chunk mới được ghi và xác minh trong index | Vector store sẵn sàng lúc 09:07 |
| `activated_at` | Thời điểm revision được phép dùng trong retrieval | Catalog chuyển active lúc 09:08 |
| `last_successful_sync_at` | Thời điểm lần đồng bộ thành công gần nhất của nguồn | Sync thành công lúc 09:08 |

Không nên dùng một field `updated_at` duy nhất cho tất cả mốc. Nếu source timestamp và indexed timestamp bị trộn lẫn, dashboard có thể báo tài liệu mới dù chunk mới chưa được kích hoạt.

Hai chỉ số hữu ích:

\[
IngestionLag = activated\_at - source\_updated\_at
\]

\[
FreshnessAge = now - source\_updated\_at\_of\_active\_revision
\]

`IngestionLag` đo thời gian hệ thống cần để đưa một thay đổi vào retrieval. `FreshnessAge` đo độ cũ của revision đang phục vụ truy vấn. Nếu nguồn không cung cấp `source_updated_at` đáng tin cậy, phải dùng tín hiệu thay thế như event sequence, revision ID hoặc thời điểm lần kiểm tra nguồn thành công; cần ghi rõ đó là ước lượng.

## 2. Xác định freshness SLO theo từng loại nguồn

Không phải mọi tài liệu đều cần đồng bộ với cùng tần suất. Một policy bảo mật, bảng giá, hướng dẫn vận hành sự cố và tài liệu tham khảo ít thay đổi có mức độ quan trọng và tốc độ thay đổi khác nhau.

Hãy xác định SLO theo ít nhất bốn yếu tố:

- **Volatility**: nguồn thay đổi thường xuyên đến mức nào?
- **Impact**: nếu dữ liệu cũ, hậu quả đối với người dùng hoặc nghiệp vụ lớn đến đâu?
- **Change signal**: nguồn có webhook/event, modified timestamp, revision hoặc API delta không?
- **Sync cost**: đọc, parse, embed và ghi index tốn bao nhiêu thời gian/tài nguyên?

Ví dụ ma trận lịch:

| Nhóm nguồn | Ví dụ | Cơ chế ưu tiên | Freshness SLO minh họa |
| --- | --- | --- | --- |
| Rất quan trọng, thay đổi nhanh | Quy định quyền truy cập, trạng thái sự cố | Event-driven + polling đối soát | 5–15 phút |
| Quan trọng, thay đổi vừa | Policy vận hành, runbook, quy trình nội bộ | Polling định kỳ + webhook nếu có | 1 giờ |
| Tham khảo kỹ thuật | Tài liệu API, hướng dẫn tích hợp | Polling theo lịch | 6–24 giờ |
| Ít thay đổi | Tài liệu nền, glossary, handbook | Lịch thưa + full reconciliation | 7–30 ngày |

Các khoảng thời gian chỉ là ví dụ. Chủ sở hữu dữ liệu và nghiệp vụ phải phê duyệt SLO. Với tài liệu có hiệu lực theo thời điểm, freshness còn phải tính cả `effective_from`, `effective_to` và trạng thái phê duyệt. Một revision mới hơn về thời gian tạo chưa chắc đã có hiệu lực để dùng.

Không đặt lịch quá dày chỉ để dashboard trông mới. Nếu nguồn không thay đổi, polling mỗi phút có thể chỉ tạo request, chi phí và log mà không cải thiện freshness. Ưu tiên webhook/change feed khi nguồn hỗ trợ, sau đó dùng polling làm cơ chế khôi phục event bị mất.

## 3. Chọn giữa event-driven, polling và full reconciliation

Ba cơ chế thường phối hợp với nhau:

| Cơ chế | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Event-driven | Nguồn phát webhook/message khi tài liệu thay đổi | Độ trễ thấp, tránh đọc nguồn không đổi | Có thể mất, trùng hoặc đến sai thứ tự; phụ thuộc khả năng nguồn |
| Scheduled polling | Định kỳ hỏi nguồn về các thay đổi từ checkpoint | Đơn giản, dễ kiểm soát và khôi phục | Có độ trễ ít nhất bằng chu kỳ poll; có thể tốn API quota |
| Full reconciliation | Định kỳ duyệt inventory đầy đủ để so sánh nguồn và index | Phát hiện drift, event bị mất và dữ liệu mồ côi | Tốn thời gian, chi phí và cần snapshot/scan nhất quán |

Một kiến trúc thực tế thường dùng event-driven để cập nhật nhanh, scheduled polling để bắt các thay đổi bị bỏ lỡ và full reconciliation để đối soát định kỳ. Không nên coi webhook là nguồn duy nhất nếu nhà cung cấp không bảo đảm giao nhận ít nhất một lần hoặc không có API truy vấn lại sự kiện.

```mermaid
flowchart TD
    A[Source systems] --> B[Webhook / Change events]
    A --> C[Scheduled poller]
    B --> D[Normalize change event]
    C --> E[Read changes after checkpoint]
    D --> F[Deduplicate + enqueue sync job]
    E --> F
    G[Periodic full reconciliation] --> H[Compare source inventory with catalog]
    H --> F
    F --> I[Ingestion worker]
    I --> J[Read / parse / transform]
    J --> K[Stage chunks and embeddings]
    K --> L[Validate and activate revision]
    L --> M[Freshness metrics + audit]
```

Event và poller nên đưa thay đổi vào cùng một pipeline xử lý chuẩn hóa. Nhờ vậy, hai nguồn kích hoạt cùng một revision không tạo ra hai cách ghi index khác nhau.

## 4. Thiết kế lịch theo source registry

Không nên hard-code một lịch riêng cho từng loại tài liệu trong nhiều class. Hãy lưu cấu hình đồng bộ trong source registry hoặc catalog để có thể thay đổi cadence, bật/tắt nguồn và xem trạng thái vận hành.

Các field thường cần:

| Field | Ý nghĩa |
| --- | --- |
| `source_id` | ID nguồn ổn định |
| `tenant_id` | Phạm vi tenant do backend quản lý |
| `connector_type` | Loại connector: Git, SharePoint, database, HTTP API... |
| `enabled` | Nguồn có được đồng bộ không |
| `sync_mode` | `EVENT`, `POLL`, `HYBRID`, `MANUAL` |
| `poll_interval` | Chu kỳ kiểm tra nguồn |
| `cron_expression` | Lịch theo thời điểm nếu cần |
| `zone_id` | Múi giờ áp dụng cho lịch nghiệp vụ |
| `freshness_slo` | Mức trễ tối đa được chấp nhận |
| `last_successful_sync_at` | Lần sync thành công gần nhất |
| `next_run_at` | Thời điểm đủ điều kiện chạy tiếp |
| `checkpoint` | Cursor/watermark của nguồn |
| `active_revision_id` | Revision đang được retrieval dùng |
| `last_error_code` | Lỗi gần nhất theo mã ổn định |
| `consecutive_failures` | Số lần thất bại liên tiếp |

Không lưu credential trực tiếp trong registry dạng plaintext. Registry chỉ giữ secret reference; connector lấy credential từ secret manager hoặc cơ chế bảo mật tương ứng.

Ví dụ cấu hình lịch theo nhóm nguồn:

```yaml
rag:
  sync:
    zone: UTC
    dispatch-cron: "0 */5 * * * *"
    default-poll-interval: 1h
    reconciliation-cron: "0 30 2 * * *"
    worker:
      concurrency: 4
      batch-size: 100
      max-attempts: 5
      lease-duration: 10m
```

Đây là cấu hình ví dụ của ứng dụng, không phải property chuẩn do Spring AI tự cung cấp. `dispatch-cron` đánh thức bộ lập lịch để tìm nguồn đến hạn; worker concurrency, batch size và lease duration cần được hiệu chỉnh theo API quota và năng lực embedding/vector store.

## 5. Dùng Spring Scheduling để kích hoạt sync

Spring Framework cung cấp `@Scheduled` với `fixedDelay`, `fixedRate`, `initialDelay` và cron expression. Cần bật scheduling bằng `@EnableScheduling`.

Phân biệt:

| Thuộc tính | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `fixedDelay` | Khoảng chờ tính từ lúc lần chạy trước hoàn tất | Muốn tránh kích hoạt quá dày khi tác vụ kéo dài |
| `fixedRate` | Khoảng thời gian giữa các thời điểm bắt đầu | Muốn nhịp kích hoạt đều; cần kiểm soát overlap |
| `initialDelay` | Trì hoãn lần chạy đầu | Chờ ứng dụng khởi động xong hoặc dependency sẵn sàng |
| `cron` | Lịch theo biểu thức thời gian | Chạy vào giờ/ngày cụ thể |
| `zone` | Múi giờ dùng để diễn giải cron | Lịch nghiệp vụ theo giờ địa phương |

Ví dụ dispatcher chỉ đưa nguồn đến hạn vào hàng đợi:

```java
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@EnableScheduling
@Component
public class KnowledgeSyncScheduler {

    private final SourceSyncCoordinator coordinator;

    public KnowledgeSyncScheduler(SourceSyncCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Scheduled(
            cron = "${rag.sync.dispatch-cron:0 */5 * * * *}",
            zone = "${rag.sync.zone:UTC}")
    public void dispatchDueSources() {
        this.coordinator.enqueueDueSources();
    }

    @Scheduled(
            cron = "${rag.sync.reconciliation-cron:0 30 2 * * *}",
            zone = "${rag.sync.zone:UTC}")
    public void enqueueReconciliation() {
        this.coordinator.enqueueReconciliationJobs();
    }
}
```

Không nên thực hiện toàn bộ việc đọc file, embedding và ghi vector trực tiếp trên scheduler thread. Method được lập lịch nên nhanh chóng tìm nguồn đến hạn và enqueue job; worker pool xử lý ingestion với concurrency, retry và checkpoint riêng. Điều này giúp scheduler không bị một nguồn chậm làm nghẽn tất cả nguồn còn lại.

### Cấu hình scheduler pool

Nếu ứng dụng có nhiều scheduled method, có thể cung cấp `TaskScheduler` với pool size phù hợp:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
@EnableScheduling
public class SchedulingConfiguration {

    @Bean
    TaskScheduler taskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(4);
        scheduler.setThreadNamePrefix("rag-scheduler-");
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(30);
        return scheduler;
    }
}
```

Không tạo hai cấu hình `@EnableScheduling`/scheduler trùng nhau nếu ứng dụng đã có cấu hình chung. Pool scheduler chỉ điều khiển việc kích hoạt method; nó không thay thế worker executor cho ingestion.

## 6. Lịch chạy trong môi trường nhiều instance

`@Scheduled` chạy trong từng application instance. Khi triển khai ba replica, cả ba instance có thể cùng kích hoạt một cron. Vì vậy, không được giả định `@Scheduled` tự bảo đảm chỉ có một lần chạy trong toàn cluster.

Có hai lớp kiểm soát thường dùng:

1. **Distributed lease/lock**: một instance giành quyền dispatch hoặc xử lý một source trong một khoảng thời gian; lease có owner token và thời điểm hết hạn.
2. **Idempotency và unique job key**: database/queue từ chối enqueue trùng theo khóa `(source_id, scheduled_window)` hoặc `(source_id, change_id)`.

Lock giúp giảm công việc trùng, nhưng idempotency vẫn cần thiết vì process có thể chết sau khi thực hiện side effect nhưng trước khi release lock. Lease phải có thời hạn để worker chết không khóa nguồn vô hạn. Nếu job dài hơn lease, cần heartbeat/renewal hoặc fencing token để worker cũ không tiếp tục ghi đè sau khi lease đã được cấp cho worker mới.

Có thể dùng Quartz cluster, ShedLock hoặc một lease service dựa trên database/Redis phù hợp với hạ tầng. Nếu không dùng thư viện distributed lock, hãy bảo đảm enqueue có unique constraint và worker claim job bằng thao tác atomic. Không chỉ dùng `synchronized` hoặc local mutex vì chúng không đồng bộ giữa các JVM.

## 7. Chọn cadence và phân tán tải

Nếu mọi nguồn đều chạy vào đầu giờ, hệ thống có thể tạo một đỉnh tải lớn lên source API, embedding provider và vector database. Nên phân tán lịch và giới hạn concurrency.

Một số cách:

- Thêm jitter nhỏ vào `next_run_at` để các nguồn không chạy cùng một thời điểm.
- Ưu tiên nguồn có freshness SLO ngắn hoặc thay đổi có tác động lớn.
- Giới hạn số job đồng thời theo connector/provider, không chỉ giới hạn tổng worker.
- Dùng batch size phù hợp với embedding API và vector store.
- Tôn trọng rate limit của nguồn; không tăng polling khi đang nhận 429.
- Tạm dừng nguồn lỗi liên tục bằng backoff và circuit breaker, nhưng vẫn phát cảnh báo theo SLO.
- Tránh chạy full reconciliation cùng lúc với đợt re-index lớn.

Ví dụ lịch phân nhóm:

| Nhóm | Lịch kiểm tra | Cách phân tải |
| --- | --- | --- |
| Policy quan trọng | Event ngay + poll 5 phút | Ưu tiên cao, concurrency riêng |
| Runbook vận hành | Poll 15 phút | Chia batch theo source ID |
| Tài liệu kỹ thuật | Poll 6 giờ | Chạy theo nhóm connector |
| Handbook ít đổi | Poll hằng ngày | Chạy ngoài giờ cao điểm |
| Reconciliation | Hằng đêm | Giới hạn concurrency, ưu tiên thấp |

Cadence nên được cấu hình theo source registry. Các ví dụ lịch không thay thế SLO và quota thực tế.

## 8. Incremental sync bằng cursor hoặc watermark

Đọc lại toàn bộ nguồn ở mỗi lần chạy thường lãng phí. Nếu connector hỗ trợ change feed, modified timestamp, revision sequence hoặc pagination cursor, hãy dùng incremental sync.

Checkpoint có thể gồm:

```text
source_id
cursor_value
cursor_type
last_successful_sync_at
last_source_updated_at
last_change_id
version
```

Các loại cursor:

- **Opaque cursor**: chuỗi token do source API trả về; chỉ lưu và gửi lại, không tự phân tích.
- **Monotonic sequence**: số thứ tự tăng dần của event/change log.
- **Timestamp watermark**: mốc `updated_at` cuối cùng đã xử lý.
- **Compound cursor**: cặp `(updated_at, source_id)` để phân biệt các record cùng timestamp.

Timestamp watermark dễ gặp lỗi khi nhiều record có cùng thời gian, source clock lệch hoặc event đến muộn. Nếu API chỉ hỗ trợ `updated_since`, hãy đọc lùi một khoảng overlap, ví dụ từ `last_watermark - 5 minutes`, rồi deduplicate bằng source ID + revision/change ID. Khoảng overlap là tham số cần hiệu chỉnh theo độ trễ và độ chính xác timestamp của nguồn.

### Không commit checkpoint trước khi index hoàn tất

Thứ tự an toàn:

1. Đọc trang thay đổi từ checkpoint hiện tại.
2. Chuẩn hóa event và deduplicate theo change ID/revision.
3. Đọc nội dung nguồn, parse và chia chunk.
4. Ghi revision vào staging index hoặc dùng upsert idempotent.
5. Xác minh chunk count, metadata và khả năng truy xuất.
6. Kích hoạt revision mới trong catalog.
7. Chỉ sau khi các thay đổi trong trang đã bền vững, commit cursor tiếp theo.

Nếu cập nhật cursor trước khi ghi vector thành công, lần chạy sau có thể bỏ qua thay đổi bị mất. Nếu ghi vector xong nhưng commit cursor thất bại, trang có thể được đọc lại; stable ID và idempotency giúp xử lý an toàn.

Với batch nhiều trang, có thể commit checkpoint sau từng trang đã hoàn tất thay vì đợi hết toàn bộ nguồn. Manifest phải ghi rõ trang nào đã hoàn tất để restart không bỏ qua phần chưa xử lý.

## 9. Đồng bộ thay đổi theo revision và content hash

Không nên chỉ so `updated_at` của nguồn. Một số hệ thống thay timestamp dù nội dung không đổi; một số hệ thống lại không cập nhật timestamp đúng khi metadata thay đổi.

Có thể tính content hash sau khi chuẩn hóa:

```text
content_hash = SHA-256(normalized_content + relevant_metadata)
```

Hash nên bao gồm các field ảnh hưởng retrieval như nội dung, tiêu đề, section path, ACL metadata hoặc loại tài liệu. Không đưa dữ liệu biến động không liên quan như thời điểm poll vào hash, nếu không mỗi lần poll sẽ tạo revision mới.

Khi nhận thay đổi:

- Nếu revision ID và content hash không đổi, ghi nhận `NO_CHANGE` và cập nhật checkpoint.
- Nếu nội dung đổi, tạo revision mới và chunk IDs mới.
- Nếu chỉ ACL/trạng thái thay đổi, cập nhật metadata/policy và đảm bảo dữ liệu không còn truy xuất ngoài phạm vi.
- Nếu tài liệu bị xóa hoặc thu hồi, tạo tombstone và bắt đầu quy trình delete.
- Nếu parser, splitter hoặc embedding profile thay đổi, xem đó là index generation mới dù nội dung nguồn không đổi.

Content hash giúp tránh embed lại tài liệu không đổi. Tuy nhiên, không được dùng hash thay cho revision/version nghiệp vụ khi nguồn có effective date hoặc approval state.

## 10. Tổ chức ETL của Spring AI trong sync job

Spring AI ETL pipeline tách quá trình nạp thành ba vai trò:

| Thành phần | Contract | Vai trò |
| --- | --- | --- |
| `DocumentReader` | `Supplier<List<Document>>` | Đọc nội dung từ nguồn |
| `DocumentTransformer` | `Function<List<Document>, List<Document>>` | Chuẩn hóa, enrich metadata, chia chunk hoặc biến đổi nội dung |
| `DocumentWriter` | `Consumer<List<Document>>` | Ghi Document vào nơi lưu trữ; `VectorStore` là implementation thường dùng |

Ví dụ cơ bản:

```java
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = documentTransformer.transform(sourceDocuments);
vectorStore.write(chunks);
```

Trong production, sync job cần bổ sung logic quanh ETL: manifest, revision ID, stable chunk ID, checkpoint, batch handling, kiểm tra quyền và trạng thái active. Không nên xem `vectorStore.write(...)` thành toàn bộ quy trình đồng bộ nguồn.

## 11. Thiết kế manifest và trạng thái sync

Mỗi source revision nên có manifest để biết đã tạo những chunk nào và trạng thái của chúng. Một manifest có thể lưu:

| Field | Ý nghĩa |
| --- | --- |
| `source_id`, `tenant_id` | Định danh nguồn và phạm vi |
| `revision_id` | Revision nguồn |
| `content_hash` | Hash nội dung đã chuẩn hóa |
| `parser_version` | Phiên bản extraction |
| `chunker_version` | Phiên bản splitter |
| `embedding_profile` | Model/dimension/task type |
| `expected_chunk_count` | Số chunk dự kiến |
| `chunk_ids` hoặc manifest reference | Danh sách chunk ID đã tạo |
| `state` | Trạng thái ingest/activation |
| `source_updated_at` | Timestamp nguồn |
| `indexed_at` | Thời điểm ghi vector |
| `activated_at` | Thời điểm revision được dùng |
| `last_error` | Mã lỗi gần nhất |

Trạng thái đề xuất:

```text
DISCOVERED -> READING -> TRANSFORMING -> INDEXING -> VALIDATING
    -> ACTIVE -> RETIRING -> DELETED

Any non-terminal stage -> RETRY_WAIT -> previous stage
Any stage -> FAILED (after retry budget exhausted)
```

Chỉ `ACTIVE` được retrieval dùng. `STAGING`, `FAILED` và `RETRY_WAIT` không được đưa vào context. Khi revision mới active, revision cũ có thể được retire và xóa theo retention policy.

## 12. Ghi revision mới và kích hoạt an toàn

Nếu xóa revision cũ trước rồi mới ghi revision mới, retrieval có thể tạm thời không tìm thấy tài liệu. Nếu ghi mới rồi để cả hai revision cùng truy xuất, model có thể nhận nội dung cũ và mới cùng lúc. Dùng staging và active pointer giúp tách quá trình xây index khỏi thời điểm dữ liệu được phép sử dụng.

Quy trình:

1. Tạo revision mới với trạng thái `STAGING`.
2. Đọc, transform, embed và ghi chunk mới bằng ID ổn định.
3. Xác minh số chunk, metadata, tenant, ACL và retrieval smoke test.
4. Cập nhật `active_revision_id` trong catalog bằng transaction hoặc compare-and-set.
5. Retrieval lọc theo active revision.
6. Đánh dấu revision cũ `RETIRED`, sau đó xóa chunk cũ theo ID/metadata filter.

Spring AI `VectorStore.add(List<Document>)` tạo embedding bằng embedding model được cấu hình trong store. Hành vi khi ghi lại cùng ID phụ thuộc provider. Spring AI 2.1.0 có `upsert(List<EmbeddedDocument>)` cho vector đã tính trước; upsert replace-by-ID và phù hợp với job có stable ID, nhưng adapter phải hỗ trợ API này. Không giả định mọi vector store đều triển khai upsert.

Nếu dùng `add`, có thể ghi revision mới với ID khác, xác minh rồi đổi active pointer; khi retry cần dọn staging hoặc có chiến lược duplicate phù hợp backend. Không chỉ dựa vào `chunk_index` nếu splitter có thể thay đổi.

## 13. Xử lý tài liệu bị xóa hoặc thu hồi

Nguồn có thể phát sự kiện delete, chuyển trạng thái sang withdrawn hoặc mất quyền truy cập. Việc xóa phải phản ánh trong retrieval càng sớm càng tốt theo policy.

Một quy trình an toàn:

1. Ghi tombstone trong catalog để chặn retrieval ngay.
2. Ngừng enqueue các update cũ hơn cho cùng source.
3. Xác định mọi revision, chunk ID và bản sao dẫn xuất.
4. Xóa vector theo ID hoặc filter có `tenant_id` + `source_id`.
5. Xóa/invalid cache, full-text index, summary và các bản sao theo retention policy.
6. Xác minh không còn dữ liệu có thể truy xuất.
7. Đánh dấu `DELETED` khi các bước bắt buộc hoàn tất.

Không suy luận tài liệu đã bị xóa chỉ vì nó không xuất hiện trong một trang API hoặc một lần scan bị lỗi. Chỉ đánh dấu delete khi nhận tombstone/change event đáng tin cậy hoặc một full inventory scan đã hoàn tất và được xác nhận đầy đủ.

Với ACL thay đổi, có thể cần cập nhật metadata hoặc tái lập index; trong thời gian xử lý, policy ở catalog/API phải chặn truy cập. Không chờ đến khi vector được xóa xong mới thu hồi quyền đọc.

## 14. Full reconciliation để phát hiện drift

Incremental sync dựa vào event và checkpoint có thể bỏ lỡ thay đổi do webhook mất, cursor hết hạn, lỗi parser hoặc thao tác thủ công trên vector store. Reconciliation định kỳ so sánh trạng thái nguồn, catalog và index.

Các phép đối soát:

- Nguồn có tài liệu nhưng catalog không có manifest.
- Catalog có revision active nhưng vector store thiếu chunk.
- Vector store còn chunk của revision đã retired/deleted.
- Chunk count thực tế khác `expected_chunk_count`.
- Content hash nguồn khác hash của active revision.
- ACL/status/effective date đã đổi nhưng metadata index chưa cập nhật.
- Nguồn không còn tồn tại nhưng manifest vẫn active.
- Embedding/chunker/parser profile của index không khớp generation được cấu hình.

Reconciliation cần chạy theo batch, có cursor riêng, rate limit và trạng thái tiến trình. Với nguồn lớn, chia theo partition hoặc source ID range để tránh scan toàn bộ trong một lần.

### Không xóa theo scan chưa hoàn tất

Một lần full scan bị timeout giữa chừng không chứng minh các tài liệu chưa thấy là đã bị xóa. Chỉ tạo tombstone từ kết quả vắng mặt khi scan có trạng thái `COMPLETE`, cùng snapshot/cursor semantics được nguồn bảo đảm và đã xử lý đủ pagination. Nếu API không có snapshot nhất quán, cần nhiều vòng xác nhận hoặc đối chiếu trực tiếp từng resource trước khi xóa.

## 15. Checkpoint, pagination và thay đổi đến muộn

Khi đọc API theo trang, cursor phải được commit sau khi toàn bộ thay đổi trong trang đã được xử lý bền vững. Với timestamp watermark, nên dùng overlap window và deduplication để tránh bỏ sót record đến muộn.

Ví dụ logic:

```java
public void syncIncrementally(SourceConfig source) {
    SyncCheckpoint checkpoint = checkpointRepository.load(source.id());
    Instant from = checkpoint.watermark() == null
            ? source.initialSyncFrom()
            : checkpoint.watermark().minus(source.overlapWindow());

    ChangePage page = sourceConnector.readChanges(
            source, from, checkpoint.opaqueCursor(), source.pageSize());

    for (SourceChange change : page.changes()) {
        if (changeProcessor.alreadyApplied(source.id(), change.changeId())) {
            continue;
        }

        changeProcessor.process(source, change);
        changeProcessor.markApplied(source.id(), change.changeId());
    }

    // Chỉ commit sau khi tất cả change trong trang đã được xử lý.
    checkpointRepository.advance(
            source.id(), page.nextCursor(), page.nextWatermark());
}
```

`SourceConfig`, `SyncCheckpoint`, `ChangePage`, `SourceChange`, `SourceConnector`, `ChangeProcessor` và repository là abstraction của ứng dụng, không phải class Spring AI. Trong triển khai thật, cập nhật manifest, mark-applied và checkpoint cần có semantics nhất quán; nếu không có transaction chung với vector store, dùng outbox/job state và idempotency để có thể reconcile khi process chết giữa các bước.

Ở lần đồng bộ đầu tiên, `initialSyncFrom()` trả về mốc bắt đầu full/incremental sync do policy của source quy định. Với nguồn dùng opaque cursor, connector phải ưu tiên cursor theo contract của API; không tự diễn giải token thành timestamp. `markApplied` cần được lưu bền vững và `process` phải idempotent vì worker có thể chết sau khi ghi vector nhưng trước khi commit checkpoint.

Nếu nguồn chỉ có `updated_at`, dùng compound cursor `(updated_at, stable_source_id)` khi API hỗ trợ sort ổn định. Nếu timestamp có độ chính xác thấp, overlap window phải đủ để đọc lại các record cùng thời điểm. Không tăng watermark vượt qua một trang có record lỗi chưa được xử lý, trừ khi đã chuyển record đó vào durable retry/DLQ và policy cho phép tiếp tục.

## 16. Retry, backoff và Dead Letter Queue

Lỗi sync có thể đến từ rate limit, timeout, file tạm thời không truy cập được, parser lỗi hoặc metadata không hợp lệ. Cần phân loại:

| Lỗi | Cách xử lý |
| --- | --- |
| HTTP 429 / rate limit | Tôn trọng `Retry-After`, backoff và giới hạn concurrency |
| HTTP 5xx / network timeout | Retry có giới hạn nếu operation idempotent |
| HTTP 401/403 | Dừng retry mù; cảnh báo credential hoặc quyền nguồn |
| HTTP 404 | Xác minh delete/tombstone theo contract nguồn |
| File đang bị khóa hoặc tạm thời unavailable | Retry theo policy, giữ checkpoint |
| Parser không hỗ trợ định dạng | Đưa vào quarantine/DLQ để xử lý; không retry liên tục |
| Metadata/schema không hợp lệ | Đưa vào DLQ và cảnh báo owner |
| Vector store ghi một phần | Đối soát manifest, retry staging batch bằng stable IDs/upsert nếu hỗ trợ |

Job thất bại sau số lần thử tối đa nên chuyển vào DLQ hoặc trạng thái `FAILED` có thể điều tra. Không bỏ qua âm thầm một tài liệu lỗi vì như vậy freshness dashboard có thể báo nguồn đã sync thành công trong khi còn revision chưa cập nhật.

Retry phải giữ nguyên source ID, revision và job idempotency key. Nếu nội dung nguồn thay đổi trong lúc retry, kiểm tra source version trước khi promote để job cũ không ghi đè revision mới hơn.

## 17. Quản lý freshness SLO và cảnh báo

Đo freshness theo source và theo nhóm ưu tiên, không chỉ lấy trung bình toàn kho. Một nguồn policy quan trọng bị trễ 4 giờ không nên bị che bởi hàng nghìn tài liệu tham khảo vừa cập nhật.

Metric gợi ý:

| Metric | Ý nghĩa |
| --- | --- |
| `rag.sync.last_success_timestamp` | Thời điểm sync thành công gần nhất |
| `rag.sync.ingestion_lag` | Thời gian từ source update đến active revision |
| `rag.sync.freshness_age` | Tuổi của active revision so với source update |
| `rag.sync.pending_jobs` | Số job đang chờ |
| `rag.sync.oldest_pending_age` | Tuổi job chờ lâu nhất |
| `rag.sync.failed_jobs` | Số job lỗi theo trạng thái/mã lỗi |
| `rag.sync.reconciliation_drift` | Số khác biệt source/catalog/index |
| `rag.sync.chunk_count_delta` | Chênh lệch chunk count expected/actual |
| `rag.sync.delete_lag` | Thời gian từ tombstone đến khi không còn retrieval được |
| `rag.sync.embedding_cost` | Chi phí embed theo source/revision |

Alert nên dựa trên SLO:

- Freshness age vượt ngưỡng trong một khoảng liên tục.
- Không có lần sync thành công trong nhiều chu kỳ.
- Job pending lâu hơn giới hạn.
- Tỷ lệ lỗi tăng hoặc DLQ tăng.
- Tombstone chưa được áp dụng đúng hạn.
- Reconciliation phát hiện revision active thiếu chunk hoặc có stale chunk.
- Nguồn quan trọng bị disabled hoặc credential hết hạn.

Không dùng `source_id`, `document_id` hoặc raw query làm label metric nếu tạo cardinality lớn. Dùng label theo `connector_type`, `priority`, `tenant_tier` hoặc `error_class`; chi tiết từng source lưu trong log/audit có kiểm soát.

## 18. Bảo đảm quyền truy cập trong lúc đồng bộ

Lịch cập nhật không được làm suy yếu ACL. Tài liệu có thể chuyển tenant, đổi nhóm quyền, bị thu hồi hoặc đổi phân loại dữ liệu.

Nguyên tắc vận hành:

- Mọi chunk đều có `tenant_id`, `source_id`, revision và metadata ACL cần thiết.
- Retrieval áp dụng filter từ principal hiện tại; không tin tenant hoặc role lấy từ nội dung tài liệu.
- Khi quyền bị thu hồi, cập nhật tombstone/ACL catalog trước để chặn retrieval ngay.
- Nếu update vector metadata chưa hoàn tất, authorization layer vẫn phải từ chối truy cập ngoài quyền.
- Connector dùng credential riêng cho từng nguồn với quyền đọc tối thiểu.
- Log sync không ghi nội dung nhạy cảm, token hoặc secret.
- Audit ai thay lịch, ai bật/tắt nguồn, ai yêu cầu full re-index và ai phê duyệt xóa.

Khi nhiều tenant dùng chung vector store, filter delete/update phải có tenant scope. Không xóa theo `source_id` đơn lẻ nếu ID logic có thể trùng giữa các tenant.

## 19. Kiểm soát chi phí và tác động của lịch cập nhật

Mỗi lần đồng bộ có thể phát sinh chi phí đọc nguồn, OCR/parser, embedding, lưu vector, full-text indexing và reconciliation. Cần tối ưu theo thay đổi thực tế:

- Dùng change feed hoặc `updated_since` thay vì tải lại toàn bộ tài liệu.
- So content hash để bỏ qua tài liệu không đổi.
- Chỉ re-embed các chunk bị ảnh hưởng nếu pipeline hỗ trợ ánh xạ ổn định; nếu cấu trúc thay đổi rộng, cân nhắc re-index revision mới.
- Batch embedding theo giới hạn provider và tránh gọi tuần tự từng chunk nếu API hỗ trợ batch.
- Stagger lịch và giới hạn concurrency theo provider quota.
- Tách incremental sync thường xuyên khỏi full reconciliation ít thường xuyên.
- Dùng ưu tiên nguồn theo freshness SLO để phân bổ tài nguyên khi backlog tăng.
- Ghi nhận chi phí theo source, connector, revision và embedding profile.

Không giảm tần suất đồng bộ của nguồn quan trọng chỉ vì chi phí tăng mà không đánh giá ảnh hưởng đến freshness SLO. Nếu cần giảm chi phí, xem lại change detection, batch size, duplicate ingestion, parser và embedding strategy trước.

## 20. Kiểm thử lịch và freshness

Kiểm thử cần xác minh cả lịch kích hoạt, checkpoint, trạng thái index và kết quả retrieval sau cập nhật.

| Ca kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Cron đúng múi giờ | Lịch chạy theo giờ nghiệp vụ | Trigger đúng `ZoneId`, không lệch do timezone server |
| DST | Khu vực có đổi giờ mùa hè | Hành vi tại giờ bị lặp/bỏ qua được định nghĩa |
| Fixed delay | Job dispatcher chạy lâu hơn chu kỳ | Không tạo overlap ngoài dự kiến |
| Nhiều replica | Hai instance cùng trigger cron | Unique job key/lease ngăn xử lý trùng gây side effect |
| Event trùng | Webhook được giao lại | Change ID dedupe, job idempotent |
| Event sai thứ tự | Revision cũ đến sau revision mới | Không promote revision cũ |
| Pagination | Nhiều trang thay đổi | Checkpoint chỉ tiến sau trang đã xử lý bền vững |
| Late-arriving update | Timestamp trùng hoặc event đến muộn | Overlap window + dedupe không bỏ sót |
| Index write lỗi | Một batch vector thất bại | Checkpoint chưa vượt qua thay đổi chưa xử lý |
| Worker restart | Process chết giữa staging và activate | Job có thể resume/reconcile; revision cũ vẫn active |
| Delete event | Nguồn phát tombstone | Retrieval bị chặn và vector/derivative được dọn theo policy |
| Full scan không hoàn tất | API timeout giữa pagination | Không đánh dấu tài liệu vắng mặt là deleted |
| ACL revoke | Quyền bị thu hồi giữa chu kỳ sync | Authorization chặn ngay, không chờ vector cleanup |
| Freshness SLO | Source update không được index đúng hạn | Metric lag tăng và alert phát ra |
| Content không đổi | Poll lại cùng revision/hash | Không embed lại hoặc tạo chunk duplicate |
| Re-index profile | Splitter/embedding model thay đổi | Generation mới được kiểm tra và promote riêng |

### Kiểm thử bằng đồng hồ giả lập

Đối với logic watermark, retry và SLO, inject `Clock` vào service thay vì gọi `Instant.now()` trực tiếp ở mọi nơi. Test có thể tiến thời gian để kiểm tra `next_run_at`, overlap window, stale threshold và lease expiry mà không phải chờ thực tế.

Ví dụ contract:

```java
import java.time.Clock;
import java.time.Instant;

public class FreshnessPolicy {

    private final Clock clock;

    public FreshnessPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isStale(Instant sourceUpdatedAt, java.time.Duration slo) {
        return sourceUpdatedAt.plus(slo).isBefore(this.clock.instant());
    }
}
```

Trong production có thể inject `Clock.systemUTC()`; test dùng `Clock.fixed(...)` hoặc clock giả có thể advance. Đây là logic nghiệp vụ của ứng dụng, độc lập với `@Scheduled`.

## 21. Runbook khi freshness bị trễ

Khi dashboard báo một nguồn vượt SLO, vận hành viên nên đi theo thứ tự:

1. Kiểm tra source registry: nguồn có enabled không, lịch/zone/credential có đúng không.
2. Kiểm tra `last_successful_sync_at`, `next_run_at`, checkpoint và source update timestamp.
3. Xem job đang pending, running, retry hay DLQ; xác định connector, parser, embedding hay vector store gây lỗi.
4. Kiểm tra rate limit, timeout, quota và backlog theo provider.
5. Kiểm tra manifest: revision nào active, expected chunk count và số chunk đã ghi.
6. Chạy lại job theo đúng source/revision với idempotency key; không reset checkpoint tùy tiện.
7. Nếu nghi ngờ drift, enqueue reconciliation cho source hoặc partition có phạm vi giới hạn.
8. Xác minh retrieval chỉ trả active revision và không còn stale chunk.
9. Ghi nguyên nhân, thời gian khôi phục và tác động đến freshness SLO.

Không xóa toàn bộ index hoặc đặt watermark về đầu chỉ để “chạy lại cho chắc”. Những thao tác này có thể gây tải lớn, duplicate và làm mất khả năng truy vết. Nếu cần full re-index, tạo generation mới, xác minh và chuyển active có kiểm soát.

## 22. Quy trình triển khai đề xuất

1. Lập source registry với owner, connector, tenant, cadence, freshness SLO và secret reference.
2. Phân loại nguồn theo volatility, impact, change signal và chi phí đồng bộ.
3. Chọn event-driven, polling hoặc hybrid; quy định lịch full reconciliation.
4. Dùng `@Scheduled` để dispatch nguồn đến hạn; worker xử lý ingestion bất đồng bộ.
5. Bảo đảm multi-instance bằng distributed lease hoặc unique job key cùng idempotency.
6. Đọc thay đổi theo cursor/watermark, pagination và overlap window; deduplicate change ID.
7. Chạy Spring AI ETL: reader, transformer, chunking và vector writer; lưu manifest/version/hash.
8. Ghi staging revision, xác minh chunk và metadata rồi mới cập nhật active pointer.
9. Xử lý tombstone/delete và ACL revoke theo luồng ưu tiên cao.
10. Commit checkpoint sau khi trang thay đổi đã được xử lý bền vững.
11. Retry lỗi tạm thời, đưa lỗi không thể phục hồi vào DLQ và cảnh báo owner.
12. Chạy reconciliation để phát hiện drift, stale chunks và thiếu dữ liệu.
13. Theo dõi freshness age, ingestion lag, backlog, failure, delete lag và chi phí.
14. Kiểm thử timezone, concurrency, event trùng/sai thứ tự, partial failure và retrieval sau update.

Quản lý lịch cập nhật và mức độ mới của kho tài liệu là một phần của vận hành RAG, không chỉ là cấu hình cron. Khi lịch phản ánh mức độ quan trọng của nguồn, thay đổi được xử lý bằng cursor và revision có thể lặp lại, checkpoint chỉ tiến sau khi index đã sẵn sàng, và reconciliation liên tục phát hiện drift, hệ thống có thể giữ bằng chứng trong retrieval gần với trạng thái nguồn mà vẫn kiểm soát được chi phí và tải vận hành.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter`, `VectorStore` và luồng nạp dữ liệu.
- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filter, cập nhật và xóa Document trong vector store.
- [Spring AI 2.1.x API — VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): `add`, `upsert`, `delete` và semantics theo ID/filter.
- [Spring AI 2.1.0 GA — What's New](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): `VectorStore.upsert`, stable IDs và khả năng ghi lại an toàn khi adapter hỗ trợ.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@EnableScheduling`, `@Scheduled`, fixed delay/rate, cron, zone và scheduler pool.
