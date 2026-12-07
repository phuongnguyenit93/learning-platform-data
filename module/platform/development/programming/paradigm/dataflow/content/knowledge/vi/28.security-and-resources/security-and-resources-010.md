# Thời hạn giữ dữ liệu, xóa trạng thái và dấu vết truy cập

Một dataflow có thể tạo ra nhiều bản sao của cùng một thông tin: event ở source, record trong queue, state của operator, kết quả window/join, checkpoint, changelog, retry queue, sink, log và trace. Vì vậy, xóa một record khỏi database đích chưa chắc đã xóa dữ liệu khỏi graph. Dữ liệu có thể vẫn tồn tại trong state store, bản sao phục hồi, dead-letter queue hoặc hệ thống quan sát.

Quản lý vòng đời dữ liệu cần trả lời ba câu hỏi: **giữ dữ liệu nào trong bao lâu, xóa những bản sao/trạng thái nào và lưu dấu vết truy cập nào để có thể kiểm tra mà không tạo thêm một kho dữ liệu nhạy cảm**. Ba quyết định này liên quan chặt chẽ: giữ quá lâu làm tăng rủi ro và chi phí; xóa quá sớm có thể phá khả năng phục hồi hoặc kiểm toán; log quá chi tiết có thể làm lộ chính dữ liệu mà pipeline đang bảo vệ.

Bài này thuộc chương **Bảo mật và tài nguyên** của module `DATAFLOW_PROGRAMMING`. Nội dung tập trung vào data retention, TTL, state cleanup, deletion propagation, checkpoint/backup, access audit, trace/log minimization và cách kiểm chứng quy trình xóa trong một graph phân tán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại dữ liệu trong dataflow theo mục đích, độ nhạy và vòng đời.
2. Thiết kế retention policy cho event, state, queue, checkpoint, sink và observability data.
3. Phân biệt TTL theo processing time, event time và thời điểm ingest.
4. Hiểu vì sao hết hạn logic khác với xóa vật lý khỏi storage/backup.
5. Thiết kế deletion workflow có lineage, tombstone, retry và idempotency.
6. Xử lý state, changelog, checkpoint, replica, DLQ và bản sao lưu khi xóa.
7. Ghi access trace đủ để kiểm toán nhưng tránh lưu payload/secret không cần thiết.
8. Tách audit log khỏi debug log, metric và distributed trace.
9. Kiểm thử retention, deletion, access control và phục hồi sau checkpoint.
10. Theo dõi bằng chứng rằng dữ liệu đã hết hạn hoặc được xóa theo policy.

## 1. Bản đồ dữ liệu và bản sao trong một dataflow

Xét graph xử lý sự kiện giao dịch:

```mermaid
flowchart LR
    S["Source event log"] --> Q["Input queue"]
    Q --> V["Validate / normalize"]
    V --> ST["Keyed and window state"]
    ST --> C["Checkpoint / changelog"]
    ST --> K["Sink database"]
    V --> DLQ["Retry / dead-letter"]
    V --> O["Logs / traces / audit"]
    C --> R["Recovery / restore"]
```

Một event có thể được lưu trong nhiều lớp:

| Lớp dữ liệu | Ví dụ | Rủi ro vòng đời |
| --- | --- | --- |
| Source | Broker topic, object file, CDC log | Retention của broker/file có thể dài hơn state của graph. |
| Transport | Queue, buffer, in-flight batch | Record có thể tồn tại khi downstream chậm hoặc retry. |
| Operator state | Keyed state, window, join buffer, cache | State cũ có thể tồn tại sau khi event gốc hết hạn. |
| Recovery data | Checkpoint, snapshot, changelog, savepoint | Restore có thể đưa dữ liệu đã xóa trở lại. |
| Failure path | Retry topic, DLQ, quarantine | Poison record có thể được giữ vô thời hạn nếu không có policy. |
| Sink | Database, search index, data lake, cache | Có thể có replica, materialized view và backup. |
| Observability | Log, trace, profile, diagnostic dump | Payload hoặc identifier nhạy cảm có thể bị sao chép vào log. |
| Access audit | Ai truy cập gì, lúc nào, qua quyền nào | Audit record cần được bảo vệ và có retention riêng. |

### Bốn khái niệm cần phân biệt

- **Retention:** thời gian dữ liệu được phép tồn tại vì mục đích đã xác định.
- **Expiration:** thời điểm dữ liệu không còn hợp lệ để sử dụng theo policy.
- **Logical deletion:** hệ thống đánh dấu dữ liệu là đã xóa/không còn truy cập được qua ứng dụng.
- **Physical deletion:** bytes hoặc bản sao dữ liệu được loại bỏ khỏi storage theo khả năng của hệ thống, bao gồm replica/backup khi đến hạn.

Một TTL hết hạn có thể chỉ làm record không còn được trả về khi đọc; compaction hoặc cleanup vật lý có thể diễn ra sau đó. Cần mô tả rõ guarantee mà mỗi storage engine cung cấp.

## 2. Phân loại dữ liệu trước khi đặt retention

Không nên đặt một TTL duy nhất cho toàn graph. Mỗi loại dữ liệu có mục đích và ràng buộc khác nhau.

| Loại | Mục đích | Chính sách cần xác định |
| --- | --- | --- |
| Raw event | Replay, audit nghiệp vụ, reprocessing | Retention nguồn, partition/time range, quyền replay. |
| Normalized event | Truyền giữa các operator | TTL queue/buffer và thời gian tối đa in-flight. |
| Keyed state | Tích lũy theo entity/key | TTL theo inactivity hoặc business lifecycle, cleanup strategy. |
| Window/join state | Chờ event liên quan | Window duration, allowed lateness, cleanup timer. |
| Cache | Giảm truy vấn lặp | TTL ngắn, eviction và invalidation khi xóa. |
| Checkpoint/changelog | Khôi phục graph | Retention theo recovery objective và deletion propagation. |
| Retry/DLQ | Điều tra và xử lý lỗi | Retry horizon, quarantine expiry, redaction và access. |
| Sink data | Kết quả phục vụ downstream | Business retention, delete API, replica và backup policy. |
| Debug log/trace | Gỡ lỗi hiệu năng | Sampling, redaction, thời hạn ngắn và quyền truy cập hẹp. |
| Security audit | Chứng minh hành động truy cập/thay đổi | Integrity, access separation và retention được phê duyệt. |

### Gắn mục đích và mức nhạy cảm

Mỗi dataset/state nên có metadata tối thiểu: owner, purpose, data classification, source, schema/version, retention rule, deletion method, downstream copies và role được phép truy cập. Phân loại theo nội dung thực tế; một field định danh giả danh vẫn có thể liên kết lại với một cá nhân nếu tồn tại mapping.

Dùng data minimization ngay từ source: chỉ thu field mà graph cần. Nếu operator chỉ cần tính tổng theo nhóm, không giữ nguyên payload định danh trong state sau khi đã hoàn tất bước aggregate.

## 3. Thiết kế retention policy

Một retention policy phải có thể triển khai và kiểm chứng, không chỉ ghi “giữ trong thời gian cần thiết”. Hãy định nghĩa:

1. **Scope:** dataset, topic, state descriptor, keyspace, sink table, log index hay trace store nào bị áp dụng.
2. **Purpose:** vì sao cần giữ dữ liệu và operator nào sử dụng.
3. **Start time:** tính từ event time, ingestion time, processing time, last access hay business state transition.
4. **Duration:** TTL hoặc mốc ngày hết hạn cụ thể.
5. **Action:** expire, compact, delete, anonymize, aggregate hoặc chuyển archive.
6. **Propagation:** bản sao nào, checkpoint/changelog nào, replica và backup nào cần xử lý.
7. **Exception:** hold có căn cứ, retry window hoặc yêu cầu vận hành được phê duyệt.
8. **Verification:** metric, deletion receipt, reconciliation và bằng chứng hoàn tất.

### Ví dụ policy matrix

| Dataset | Mốc tính TTL | Hành động hết hạn | Kiểm chứng |
| --- | --- | --- | --- |
| Input buffer | Từ lúc enqueue | Xử lý/ack hoặc loại theo overflow policy | Queue age và unacked count. |
| Session state | Từ lần hoạt động cuối | Xóa state sau inactivity TTL | State entry count và expiry counter. |
| Window state | Theo watermark/window end | Cleanup sau allowed lateness | Active window count và cleanup lag. |
| Retry/DLQ | Từ lần lỗi đầu tiên | Retry trong budget, sau đó quarantine/expire | DLQ age và unresolved count. |
| Debug trace | Từ lúc tạo | Xóa theo short retention | Trace store expiry/retention report. |
| Security audit | Từ lúc ghi audit event | Archive/delete theo policy được duyệt | Audit integrity và retention job status. |

Các thời hạn trong ví dụ là dạng policy, không phải giá trị khuyến nghị chung. Thời hạn thực tế phải theo mục đích, hợp đồng, yêu cầu tổ chức và nghĩa vụ áp dụng cho dữ liệu đó.

## 4. Chọn clock đúng cho TTL

TTL chỉ đúng khi mốc thời gian phản ánh đúng ý nghĩa của dữ liệu. Trong dataflow có ít nhất ba clock thường gặp:

| Clock | Ý nghĩa | Phù hợp với | Rủi ro |
| --- | --- | --- | --- |
| Event time | Thời điểm sự kiện xảy ra theo payload/domain | Window, session và business event lifecycle | Clock producer sai, event đến muộn, timestamp bị sửa. |
| Ingestion time | Thời điểm source/connector nhận event | Retention dữ liệu ingest, retry horizon và vận hành source | Không phản ánh thời điểm nghiệp vụ; replay tạo ingestion time mới. |
| Processing time | Thời điểm runtime xử lý record | Cache TTL, giới hạn tài nguyên tạm và operational timeout | Phụ thuộc clock của worker; không phù hợp để kết luận event cũ về nghiệp vụ. |

Ví dụ: một event được tạo ngày 1 nhưng tới pipeline ngày 10. Nếu policy là “giữ tối đa 30 ngày từ lúc ingest”, expiry tính từ ngày 10. Nếu policy là “không xử lý event nghiệp vụ cũ hơn 7 ngày”, cần so sánh event time với business cutoff; hai policy không thể dùng thay thế nhau.

### Clock skew và replay

- Đồng bộ clock của host/runtime và theo dõi clock skew giữa producer/worker.
- Validate timestamp trong miền hợp lệ; không tin timestamp từ client mà không kiểm tra.
- Replay không nên tự động gia hạn retention nghiệp vụ nếu policy tính từ event time/original ingest time.
- Lưu `createdAt`, `ingestedAt` và `processedAt` riêng khi cần phân biệt nguồn gốc và thời điểm vận hành.
- Dùng monotonic clock cho duration/timeout trong process; wall clock phù hợp cho mốc lịch và audit timestamp.


### TTL và watermark không giống nhau

Watermark là ước lượng tiến triển event time để quyết định window có thể emit/cleanup; TTL là chính sách hết hạn của dữ liệu/state. Một window có thể được đóng bởi watermark nhưng state vật lý chưa được xóa ngay. Ngược lại, TTL processing-time có thể xóa state trước khi watermark cho biết đã nhận đủ event đến muộn.

Không dùng watermark như cơ chế duy nhất để xóa dữ liệu có retention cố định, và không dùng TTL ngắn để thay thế allowed-lateness policy nếu điều đó làm mất kết quả hợp lệ.

## 5. TTL cho keyed state, window và join state

Stateful operator thường giữ dữ liệu lâu hơn thời gian xử lý một record. Vì vậy, retention phải được thiết kế cùng semantics của state.

### Keyed state

Với state theo key, xác định khi nào key được xem là không còn hoạt động: từ event cuối, lần cập nhật cuối hay business transition như session closed. Nếu dùng inactivity TTL, mỗi update có thể làm mới expiry; nếu dùng absolute TTL, expiry không đổi sau lần tạo đầu tiên.

| Kiểu TTL | Cách tính | Ví dụ sử dụng |
| --- | --- | --- |
| Absolute | `createdAt + duration` | Giữ kết quả tạm tối đa một khoảng cố định. |
| Inactivity/sliding | `lastUpdatedAt + duration` | Session/cache còn hoạt động được giữ lâu hơn. |
| Event-time | `eventTimestamp + duration` hoặc cleanup theo watermark | State gắn với thời gian nghiệp vụ. |
| Lifecycle-based | Theo trạng thái domain | Xóa state khi order/session/device chuyển sang terminal state. |

State TTL nên được áp dụng cả khi đọc và khi cleanup nền. Nếu chỉ đợi background cleanup, operator có thể tiếp tục trả về state đã hết hạn. Nếu chỉ kiểm tra lúc đọc mà không dọn vật lý, storage vẫn tăng theo thời gian.

### Window state

Window state thường được cleanup sau window end cộng allowed lateness hoặc sau khi watermark vượt cleanup boundary. Cần kiểm tra:

- Window đã emit nhưng state còn tồn tại vì cleanup timer chưa chạy chưa?
- Idle partition có làm watermark toàn graph bị giữ lại không?
- Late event sau cleanup được reject, route riêng hay mở lại window?
- State snapshot/checkpoint có còn chứa window đã cleanup không?
- Window có key cardinality cao làm state tăng nhanh không?

### Join và temporal state

Join operator có thể giữ record từ một phía để chờ match từ phía còn lại. Xác định retention theo time bound của join, watermark, allowed lateness và yêu cầu unmatched record. Không giữ unmatched record vô hạn; cần timeout, side output hoặc policy cleanup.

### Ví dụ Java: kiểm tra expiry khi đọc

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

public final class ExpiringValue<T> {
    private final T value;
    private final Instant expiresAt;

    public ExpiringValue(T value, Instant createdAt, Duration ttl) {
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        this.value = value;
        this.expiresAt = createdAt.plus(ttl);
    }

    public Optional<T> readAt(Clock clock) {
        if (!clock.instant().isBefore(expiresAt)) {
            return Optional.empty();
        }
        return Optional.ofNullable(value);
    }

    public Instant expiresAt() {
        return expiresAt;
    }
}
```

Đây là ví dụ về logical expiry tại read path. Storage engine vẫn cần cleanup/compaction riêng để thu hồi bytes. Production cũng cần quyết định null value có hợp lệ không, dùng clock injection để test và lưu expiry metadata bền vững nếu state được khôi phục sau restart.

## 6. Xóa trạng thái trong graph phân tán

Xóa state trong một operator đơn lẻ chưa chắc xóa được toàn bộ bản sao downstream/upstream. Một yêu cầu xóa cần có phạm vi và định danh rõ ràng:

- Subject/key: entity, tenant, session hoặc data subject cần xóa.
- Dataset/state descriptors: các operator, table, index, cache, topic và object store liên quan.
- Time range/version: dữ liệu thuộc khoảng thời gian/schema nào.
- Request ID: định danh duy nhất để retry idempotent.
- Reason/authority: căn cứ nghiệp vụ hoặc yêu cầu đã được phê duyệt.
- Completion state: pending, in progress, partially completed, completed hoặc blocked.

### Deletion propagation graph

```mermaid
flowchart TD
    R["Deletion request"] --> I["Resolve identity and lineage"]
    I --> S["Source / event store"]
    I --> O["Operator keyed/window state"]
    I --> C["Checkpoint / changelog"]
    I --> D["Sink / index / cache"]
    I --> F["Retry / DLQ"]
    I --> A["Logs / traces / audit metadata"]
    S --> V["Verify each target"]
    O --> V
    C --> V
    D --> V
    F --> V
    A --> V
    V --> Z["Deletion receipt"]
```

Lineage phải được biết trước khi chạy deletion. Nếu không biết một sink hoặc cache được tạo từ source nào, hệ thống không thể chứng minh đã xử lý đủ bản sao.

### Tombstone và delete marker

Trong log append-only hoặc compacted key-value topic, thường không thể sửa record cũ tại chỗ. Có thể ghi tombstone/delete marker theo key để downstream biết entity đã bị xóa. Tombstone phải có retention đủ dài để mọi consumer/replica nhận được trước khi marker bị compact/expire.

Tombstone không tự xóa bản sao trong mọi hệ thống. Mỗi consumer cần xử lý marker bằng cách xóa state, sink row, cache và index liên quan; nếu consumer offline lâu hơn retention của marker, cần reconciliation/replay hoặc snapshot deletion registry khi khởi động lại.

### Idempotent deletion

Một request có thể chạy lại do timeout hoặc worker restart. Delete operation nên idempotent: áp dụng nhiều lần vẫn cho cùng trạng thái cuối. Dùng `deletionRequestId`, version/epoch và trạng thái per-target để tránh đánh dấu completed khi một target còn lỗi.

## 7. Checkpoint, changelog, backup và bản sao phục hồi

Checkpoint là ảnh chụp state để phục hồi graph. Nếu xóa key khỏi live state nhưng checkpoint cũ vẫn chứa key đó, restore checkpoint có thể làm dữ liệu xuất hiện trở lại. Đây là một trong những lỗi phổ biến nhất khi thiết kế deletion cho dataflow.

### Những nơi phải xem xét

| Thành phần | Hành động cần xác định |
| --- | --- |
| Live state store | Xóa key/namespace hoặc ghi tombstone; xác minh read path không trả dữ liệu. |
| Changelog/state log | Phát delete marker hoặc compact theo semantics; đảm bảo consumer đã áp dụng. |
| Checkpoint đang hoạt động | Tạo checkpoint mới sau deletion hoặc áp dụng deletion manifest khi restore. |
| Savepoint/snapshot cũ | Hết hạn theo retention; nếu restore được, phải replay deletion ledger trước khi mở traffic. |
| Replica/standby | Propagate delete và kiểm tra replication lag. |
| Backup/archive | Xóa khi tới hạn, hoặc bảo đảm restore workflow tái áp dụng deletion registry. |
| Cache/index/materialized view | Invalidate/delete theo key và chờ xác nhận. |

### Restore phải giữ deletion đã hoàn tất

Có hai chiến lược thường gặp:

1. **Rewrite snapshot:** sau khi deletion được áp dụng, tạo checkpoint/snapshot mới không còn state đã xóa; hết hạn snapshot cũ theo policy.
2. **Deletion ledger:** lưu danh sách deletion marker/version độc lập và replay chúng sau khi restore snapshot cũ nhưng trước khi graph nhận traffic mới.

Dù chọn cách nào, phải xử lý race giữa checkpoint và deletion. Ví dụ checkpoint bắt đầu trước khi xóa và hoàn tất sau khi xóa; nếu không có barrier/version, snapshot đó có thể chứa state cũ nhưng lại được coi là mới nhất.

### Backup immutable

Một số backup không thể sửa từng record. Khi đó, policy cần quy định thời hạn tối đa bản backup tồn tại, ai được restore và quy trình tái áp dụng deletion ledger sau restore. Không tuyên bố physical deletion hoàn tất nếu bản sao immutable vẫn còn trong thời hạn lưu giữ.

### Crypto-erasure

Nếu dữ liệu được mã hóa bằng key riêng theo tenant/dataset, hủy key có thể làm bản sao ciphertext không còn giải mã được. Đây là biện pháp hỗ trợ xóa trong một số kiến trúc, nhưng chỉ hiệu quả khi:

- Mọi bản sao dữ liệu đều được mã hóa bằng key chịu sự kiểm soát đó.
- Không còn plaintext/cache/export hoặc bản sao mã hóa bằng key khác.
- Key backup/escrow và quy trình khôi phục không giữ lại khả năng giải mã.
- Key rotation và key destruction có audit evidence.
- Đánh giá rõ metadata/identifier còn sót lại dù payload đã không giải mã được.

Crypto-erasure không thay thế deletion propagation nếu hệ thống vẫn có plaintext hoặc derived data.

## 8. Quy trình xóa có kiểm soát

Một deletion workflow nên chạy như một quy trình có trạng thái, có thể retry và có bằng chứng cho từng target.

### Các bước

1. **Authenticate request:** xác minh caller, quyền và phạm vi được phép yêu cầu xóa.
2. **Resolve identity:** map subject ID tới key, tenant, partition và dataset liên quan; hạn chế lưu bản mapping nhạy cảm lâu hơn cần thiết.
3. **Build deletion plan:** liệt kê source, operator state, checkpoint, sink, cache, DLQ, log/trace và backup cần xử lý.
4. **Create deletion record:** ghi request ID, version/epoch, timestamp, scope và trạng thái ban đầu vào ledger bảo vệ riêng.
5. **Propagate marker:** gửi tombstone/command tới từng target, có timeout và retry budget.
6. **Apply target deletion:** target xóa state/data, invalidate cache hoặc áp dụng redaction theo policy.
7. **Reconcile:** kiểm tra target đã xử lý đúng request ID/version và không còn dữ liệu truy cập được qua read path.
8. **Handle backup window:** ghi nhận bản backup còn trong retention và quy tắc tái áp dụng deletion khi restore.
9. **Issue receipt:** tổng hợp target completed, pending, exception và bằng chứng xác minh.
10. **Close request:** chỉ đánh dấu completed khi điều kiện hoàn tất theo policy đã đạt; exception phải được nêu rõ.

### Ví dụ Java: deletion command và target result

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record DeletionCommand(
        UUID requestId,
        String subjectRef,
        long deletionEpoch,
        Instant requestedAt) {}

record TargetResult(
        String target,
        boolean completed,
        String detail) {}

interface DeletionTarget {
    String name();
    TargetResult delete(DeletionCommand command);
}

final class DeletionCoordinator {
    private final List<DeletionTarget> targets;

    DeletionCoordinator(List<DeletionTarget> targets) {
        this.targets = List.copyOf(targets);
    }

    List<TargetResult> execute(DeletionCommand command) {
        return targets.stream()
                .map(target -> {
                    try {
                        return target.delete(command);
                    } catch (RuntimeException error) {
                        return new TargetResult(
                                target.name(), false, error.getClass().getSimpleName());
                    }
                })
                .toList();
    }
}
```

Đây là skeleton minh họa orchestration. Production cần persist request/target state trước và sau mỗi bước, retry idempotent theo `requestId`/`deletionEpoch`, bảo vệ `subjectRef`, giới hạn concurrency và phân biệt permanent failure với transient failure. Không giữ toàn bộ subject ID trong log lỗi.

### Race giữa dữ liệu mới và deletion

Nếu event mới của cùng subject đến trong lúc deletion chạy, cần policy rõ:

- Chặn ingestion cho subject trong thời gian xóa; hoặc
- Gán deletion epoch/version và từ chối event có version cũ; hoặc
- Cho phép dữ liệu mới sau mốc deletion nhưng phải phân biệt rõ generation mới với generation cũ.

Nếu không có version/barrier, consumer có thể xử lý event cũ sau tombstone và tạo lại state đã xóa.

## 9. Dấu vết truy cập: audit, log và trace khác nhau

Ba loại dữ liệu quan sát có mục tiêu khác nhau:

| Loại | Câu hỏi chính | Đặc điểm |
| --- | --- | --- |
| Security audit | Ai đã làm hành động gì trên tài nguyên nào, khi nào và kết quả ra sao? | Phải có độ bao phủ theo policy, bảo vệ integrity và không được sampling tùy tiện. |
| Application/debug log | Stage gặp lỗi gì, nhánh xử lý nào được chọn? | Có thể chi tiết hơn nhưng cần redaction, sampling và retention ngắn. |
| Distributed trace | Một event/request đi qua các stage nào và tốn thời gian ở đâu? | Có thể sampling; không dùng làm bằng chứng đầy đủ về mọi lần truy cập. |

Ví dụ: trace cho thấy request đi qua `state-reader`, nhưng không chứng minh được danh tính principal và quyết định authorization tại thời điểm đọc. Audit event cần ghi actor/service identity, action, resource reference và kết quả policy decision.

### Những hành động nên audit

- Đọc/export dữ liệu thuộc classification được bảo vệ.
- Thay đổi retention, TTL, state descriptor hoặc deletion policy.
- Tạo, chạy, hủy hoặc phê duyệt deletion request.
- Restore checkpoint, savepoint hoặc backup có dữ liệu đã hết hạn/xóa.
- Thay đổi ACL, role, service account, secret hoặc encryption key.
- Replay topic, đọc DLQ, tải diagnostic dump hoặc mở rộng phạm vi truy vấn.
- Truy cập dữ liệu production từ môi trường hỗ trợ/debug.

Không nhất thiết audit mọi lần đọc field công khai. Chọn mức chi tiết theo rủi ro, yêu cầu kiểm soát và khả năng vận hành; bảo đảm các hành động đặc quyền và thay đổi policy có thể truy vết.

## 10. Thiết kế access audit event

Một audit event nên ghi đủ thông tin để trả lời ai/what/when/where/outcome, nhưng tránh copy payload nghiệp vụ.

### Schema audit tối thiểu

| Field | Ý nghĩa | Lưu ý bảo mật |
| --- | --- | --- |
| `auditEventId` | ID duy nhất của audit record | Không dùng làm metric label. |
| `occurredAt` | Thời điểm hành động | Đồng bộ clock và giữ timestamp chuẩn UTC. |
| `actor` | User/service principal | Dùng stable subject reference; tránh token/credential. |
| `action` | READ, EXPORT, DELETE, RESTORE, POLICY_CHANGE... | Enum hữu hạn. |
| `resourceType` | Topic, state, checkpoint, table, trace index... | Không nhét raw payload vào tên resource. |
| `resourceRef` | Định danh resource | Mask/pseudonymize nếu có thể liên kết dữ liệu nhạy cảm. |
| `decision` | ALLOW/DENY và policy/rule version | Ghi cả deny để phát hiện probing/abuse. |
| `outcome` | SUCCESS/FAILURE/PARTIAL | Phân biệt authorization decision với kết quả thực thi. |
| `requestId` | Correlation với workflow | Không dùng bearer token làm correlation ID. |
| `reasonCode` | Lý do nghiệp vụ/phê duyệt | Mã hữu hạn, không ghi free-form chứa PII. |
| `sourceContext` | Service, environment hoặc network zone | Chỉ giữ chi tiết cần cho điều tra. |

### Ví dụ audit event

```json
{
  "auditEventId": "aud-71c9",
  "occurredAt": "2026-12-06T08:30:00Z",
  "actor": "service:retention-worker",
  "action": "DELETE_STATE",
  "resourceType": "keyed-state",
  "resourceRef": "tenant-ref:7ac2",
  "decision": "ALLOW",
  "policyVersion": "retention-policy-v4",
  "outcome": "SUCCESS",
  "requestId": "del-9b21",
  "reasonCode": "RETENTION_EXPIRED"
}
```

Ví dụ dùng reference giả danh thay cho subject identifier trực tiếp. Nếu cần map ngược để điều tra, mapping phải nằm trong store riêng với quyền hẹp và retention được kiểm soát.

### Không ghi secret hoặc payload

Tuyệt đối tránh đưa vào audit/debug log:

- Access token, refresh token, API key, private key, password hoặc session cookie.
- Toàn bộ event payload nếu chỉ cần event ID/schema/error code.
- Raw PII, payment data hoặc nội dung tự do không cần cho audit.
- Query string/header có thể chứa credential hoặc personal data.
- Exception message nguyên văn nếu thư viện có thể nhúng payload/secret.

Dùng allowlist field cho audit schema; redaction theo cấu trúc trước khi serialize log. Regex che chuỗi sau khi log đã tạo không đủ an toàn vì secret có thể xuất hiện ở nhiều encoding/format.

## 11. Bảo vệ tính toàn vẹn và quyền truy cập audit trail

Audit trail chỉ hữu ích khi người bị audit không thể âm thầm sửa hoặc xóa dấu vết của chính mình.

### Tách quyền và storage

- Workload ghi audit dùng identity chỉ có quyền append/create; không có quyền update/delete record cũ.
- Người vận hành pipeline không mặc nhiên có quyền xóa audit store.
- Nhóm điều tra có quyền đọc theo phạm vi; quyền export phải được kiểm soát riêng.
- Retention job chạy bằng service identity chuyên biệt và phát audit event cho chính thao tác retention.
- Audit sink nằm ở security boundary riêng hoặc tài khoản/storage riêng để lỗi của graph không xóa được audit history.

### Integrity controls

- Append-only/WORM hoặc storage policy tương đương khi cần chống sửa/xóa.
- Hash chain, signature hoặc checksum để phát hiện chỉnh sửa, nếu threat model yêu cầu.
- Đồng bộ thời gian, sequence/offset và phát hiện gap trong audit stream.
- Replication và backup riêng, có kiểm tra restore.
- Alert khi audit sink ngừng nhận event hoặc retention policy bị thay đổi.

Hash chain không tự đảm bảo chống sửa nếu attacker có thể viết lại toàn bộ chain và thay root hash. Cần bảo vệ signing key/checkpoint độc lập hoặc lưu checkpoint integrity ở hệ thống khác.

### Authorization và least privilege

Mỗi source, operator, sink, retention worker và audit writer nên có service identity riêng. Cấp quyền theo đúng resource/action cần thiết:

- Source reader chỉ đọc topic/partition cần thiết.
- Operator chỉ đọc/ghi state namespace của mình.
- Sink writer chỉ ghi bảng/index đích; không được đọc toàn bộ database nếu không cần.
- Deletion coordinator chỉ phát command; từng deletion target thực thi quyền xóa trong phạm vi được giao.
- Audit writer chỉ append; audit reader chỉ đọc.
- Debug operator không có quyền tải raw production payload theo mặc định.

Dùng secret manager hoặc workload identity để cấp credential ngắn hạn; không nhúng secret vào graph config, source code, environment dump, exception hoặc trace baggage. Rotate credential có kế hoạch và audit việc cấp/thu hồi quyền.

## 12. Trace và log có thể làm lộ dữ liệu

Distributed tracing thường truyền context qua async boundary, message header và operator. Baggage/span attribute có thể bị copy qua nhiều service và được export tới tracing backend.

### Quy tắc an toàn cho trace

- Chỉ đưa correlation ID, stage, operator, partition group và outcome cần thiết vào span.
- Không đưa raw event payload, email, phone, token hoặc full customer ID vào span attribute.
- Dùng opaque reference hoặc keyed hash nếu cần liên kết trace với subject; bảo vệ key dùng để tạo hash.
- Redact URL path/query, HTTP header và exception field trước khi export.
- Giới hạn quyền xem trace và retention của trace store.
- Sampling có thể áp dụng cho debug trace nhưng không được thay thế audit event bắt buộc.

### Logs và DLQ

DLQ thường chứa payload gốc để có thể sửa và replay. Điều này khiến DLQ trở thành nơi tập trung dữ liệu lỗi, đôi khi có cả secret hoặc malformed payload. Hãy giới hạn quyền đọc/export, áp dụng TTL, mã hóa và redaction; khi cần giữ nguyên payload để điều tra, giới hạn người được phép truy cập và thời gian giữ.

Log lỗi nên ghi `errorCode`, `stage`, `schemaVersion`, `eventRef` và `requestId`. Nếu cần payload để tái hiện lỗi, lưu vào secure quarantine store riêng với retention ngắn và audit mọi lần truy cập.

## 13. Mã hóa, phân vùng và cô lập dữ liệu

Retention/deletion chỉ có hiệu quả khi dữ liệu được bảo vệ trong suốt thời gian tồn tại.

### Encryption

- Mã hóa khi truyền giữa source, operator, broker, state store, sink và observability backend.
- Mã hóa khi lưu trên disk, snapshot, backup và DLQ.
- Quản lý key tách khỏi dữ liệu; phân quyền key theo tenant/dataset và rotate có kiểm soát.
- Không log plaintext khi decrypt hoặc dump state; giới hạn debug access tới dữ liệu sau giải mã.
- Kiểm tra bản sao tạm, local spill, swap và crash dump theo threat model.

Encryption không thay thế access control. Một service identity có quyền decrypt và đọc dữ liệu vẫn có thể truy cập payload; cần authorization ở cả resource và key.

### Tenant isolation

Trong multi-tenant dataflow, mọi state key, cache entry, queue message và deletion command phải giữ tenant context đáng tin cậy. Không chỉ dựa vào tenant ID do client gửi; xác thực tenant từ identity/token hoặc trusted ingress metadata.

- Partition state/cache theo tenant hoặc namespace có kiểm tra ownership.
- Kiểm tra tenant boundary ở cả read và write path.
- Không cho deletion request của tenant A xóa key thuộc tenant B do key collision.
- Tách quota, retention policy và audit scope theo tenant khi mục đích/contract khác nhau.
- Kiểm thử cross-tenant read/write/delete và cache key collision.

### Resource limits và retention jobs

Retention cleanup cũng tiêu thụ CPU, I/O, network và storage transaction. Nếu chạy xóa quá mạnh, job có thể làm nghẽn pipeline chính.

- Chạy cleanup theo batch có giới hạn và rate limit.
- Ưu tiên partition/range delete khi storage hỗ trợ thay vì scan toàn bộ dataset.
- Tách executor hoặc resource budget cho cleanup so với processing path.
- Theo dõi deletion backlog, cleanup throughput và storage compaction lag.
- Có pause/resume và retry checkpoint để cleanup tiếp tục sau lỗi.

## 14. Metrics và bằng chứng vòng đời dữ liệu

Cần quan sát cả lượng dữ liệu còn tồn tại lẫn tiến độ cleanup/deletion. Không dùng metric có label là user ID, event ID hoặc raw key.

| Metric | Ý nghĩa | Tín hiệu cần điều tra |
| --- | --- | --- |
| `state_entries{operator}` | Số state entry đang tồn tại | Tăng không giới hạn hoặc không giảm sau expiry. |
| `state_expired_total{operator}` | Số entry hết hạn logic | Không tăng dù state inactivity kéo dài. |
| `state_cleanup_lag_seconds{operator}` | Độ trễ giữa expiry và physical cleanup | Cleanup backlog/compaction chậm. |
| `deletion_requests{status}` | Số yêu cầu theo trạng thái | Pending/partial tăng kéo dài. |
| `deletion_target_failures{target,error_type}` | Lỗi theo target và nhóm lỗi | Một sink/checkpoint/DLQ không nhận delete. |
| `deletion_completion_seconds` | Thời gian từ request đến completion | Vượt deletion SLA nội bộ. |
| `expired_records_in_dlq` | Record DLQ quá retention | DLQ cleanup bị dừng hoặc policy sai. |
| `audit_events_written_total` | Số audit event đã ghi | Audit sink lag hoặc event write failure. |
| `audit_pipeline_lag_seconds` | Độ trễ chuyển audit event vào storage | Audit trail có thể thiếu gần thời gian thực. |

Dùng label hữu hạn như `operator`, `target`, `status`, `error_type`, `environment`. Chi tiết `requestId` và `subjectRef` chỉ nên xuất hiện trong secure log/audit record có access control.

### Deletion receipt

Một deletion receipt có thể chứa request ID và deletion epoch; scope/dataset target đã xử lý; target status, thời điểm hoàn tất và verification method; backup còn trong retention; exception/hold; hash/reference tới bằng chứng, không chứa raw payload.

Receipt là bằng chứng workflow đã chạy theo các target đã biết; nó không tự chứng minh mọi bản sao ngoài lineage đều biến mất. Cần nêu phạm vi và giới hạn xác minh một cách trung thực.

## 15. Kiểm thử retention, deletion và audit

Kiểm thử phải bao gồm cả đường đi bình thường, retry, restart và restore. Unit test một hàm `isExpired()` không đủ để chứng minh dữ liệu biến mất khỏi toàn graph.

### TTL tests

- Entry trước expiry vẫn đọc được; đúng thời điểm expiry bị coi là hết hạn theo boundary convention đã định nghĩa.
- Absolute TTL không bị làm mới bởi update; inactivity TTL được làm mới đúng khi có activity hợp lệ.
- Event-time TTL xử lý late event và watermark theo policy.
- Processing-time TTL không bị ảnh hưởng bởi timestamp trong payload.
- Clock skew, timezone, daylight saving và replay không làm gia hạn TTL ngoài ý muốn.
- Expired state không được trả về trước khi physical cleanup chạy.

### Deletion propagation tests

- Xóa một subject trên tất cả operator state, sink, cache, index, retry/DLQ và replica.
- Gửi cùng `deletionRequestId` nhiều lần; kết quả cuối không thay đổi và không tạo side effect mới.
- Crash sau khi một số target hoàn tất; retry tiếp tục đúng target còn pending.
- Event cũ đến sau tombstone không tái tạo state đã xóa.
- Checkpoint được tạo trước deletion không khôi phục lại state đã xóa.
- Restore backup cũ có replay deletion ledger trước khi graph nhận traffic.
- Cross-tenant deletion bị từ chối.

### Audit tests

- Allow và deny đều tạo audit event theo policy.
- Audit event có actor/action/resource/time/outcome/request ID.
- Token, password, raw payload và PII không xuất hiện trong audit/debug log/trace.
- Sampling trace không làm mất audit event bắt buộc.
- Audit writer không update/delete record cũ; người vận hành graph không có quyền đọc/export audit ngoài scope.
- Audit sink outage tạo alert và có retry/buffer bounded để không âm thầm mất event.

### Recovery tests

- Dừng graph giữa deletion và restart; deletion ledger vẫn tiếp tục.
- Restore checkpoint trước/sau deletion và xác minh kết quả cuối giống nhau.
- Cleanup job bị kill giữa batch; retry không xóa nhầm dữ liệu generation mới.
- Replication lag và compaction delay không làm workflow báo complete quá sớm.

## 16. Ví dụ Java: ghi access audit có cấu trúc

Audit writer nhận event đã được chuẩn hóa và chỉ append. Quyền xác thực/authorization phải được thực hiện trước khi gọi writer; audit ghi lại quyết định và kết quả, không tự quyết định ai được truy cập.

```java
import java.time.Clock;
import java.time.Instant;

record AccessAuditEvent(
        String auditEventId,
        Instant occurredAt,
        String actorRef,
        String action,
        String resourceType,
        String resourceRef,
        String decision,
        String policyVersion,
        String outcome,
        String requestId,
        String reasonCode) {}

interface AuditSink {
    void append(AccessAuditEvent event);
}

final class AuditedStateReader {
    private final AuditSink audit;
    private final Clock clock;

    AuditedStateReader(AuditSink audit, Clock clock) {
        this.audit = audit;
        this.clock = clock;
    }

    void recordReadDecision(
            String auditId,
            String actorRef,
            String stateRef,
            String requestId,
            String policyVersion,
            boolean allowed) {
        audit.append(new AccessAuditEvent(
                auditId,
                clock.instant(),
                actorRef,
                "READ_STATE",
                "keyed-state",
                stateRef,
                allowed ? "ALLOW" : "DENY",
                policyVersion,
                "NOT_EXECUTED",
                requestId,
                allowed ? "POLICY_MATCH" : "INSUFFICIENT_PERMISSION"));
    }
}
```

Ví dụ minh họa schema và vị trí gọi audit. `recordReadDecision` chỉ ghi kết quả authorization nên `outcome` là `NOT_EXECUTED`; nếu cần biết lần đọc sau đó thành công hay thất bại, ghi thêm audit event kết quả gắn cùng `requestId`. Trong production, dùng clock được inject để test; audit sink cần durable append, bounded retry/buffer và alert khi không ghi được. Nếu policy yêu cầu fail-closed, không tiếp tục thao tác nhạy cảm khi không thể ghi audit; nếu cho phép fail-open, phải có quyết định rủi ro được phê duyệt và cơ chế reconcile. Không ghi raw `stateRef` nếu nó chứa identifier trực tiếp.

## 17. Quyền truy cập và secret theo vòng đời

Retention job và deletion worker thường có quyền mạnh. Chúng có thể đọc metadata nhạy cảm và xóa nhiều bản sao; vì vậy cần kiểm soát như workload đặc quyền.

### Service identity

- Mỗi workload có identity riêng; không dùng chung một service account quản trị cho source, sink, audit và deletion.
- Cấp quyền theo action/resource cụ thể; quyền delete không tự động bao gồm quyền export/read toàn bộ payload.
- Tách quyền tạo deletion request, phê duyệt và thực thi khi rủi ro yêu cầu separation of duties.
- Thu hồi quyền khi job/service ngừng hoạt động; định kỳ rà soát identity không còn dùng.

### Secret handling

- Lấy credential từ secret manager/workload identity khi runtime khởi tạo hoặc cần rotate.
- Không lưu token/password trong graph YAML, command line, log, trace, metric hoặc exception.
- Không truyền secret qua event payload hoặc message header trừ khi protocol yêu cầu và có bảo vệ phù hợp.
- Rotate key/credential theo quy trình có thể cập nhật consumer mà không in secret ra log.
- Khi xóa tenant/dataset, kiểm tra key riêng, cache key và bản backup của key theo crypto-erasure policy.

### Debug và break-glass access

Truy cập production payload để debug nên là ngoại lệ có thời hạn: yêu cầu có ticket/reason, người phê duyệt, scope, time limit và audit event. Cấp quyền tạm thời rồi tự động thu hồi; không cấp quyền rộng lâu dài chỉ để tiện điều tra.

## 18. Quy trình vận hành retention và deletion

### Khi policy retention thay đổi

1. Xác định dataset/state/backup và consumer bị ảnh hưởng.
2. Kiểm tra thay đổi duration có làm mất khả năng replay/recovery hoặc vi phạm downstream SLA không.
3. Version hóa policy và ghi audit event cho người thay đổi/phê duyệt.
4. Triển khai theo từng target, quan sát cleanup lag và storage impact.
5. Kiểm tra checkpoint/restore path theo policy mới.
6. Đối chiếu kết quả và giữ lại policy version để giải thích quyết định lịch sử.

### Khi có deletion request

1. Xác thực caller và quyền yêu cầu xóa.
2. Resolve subject/key/tenant và tạo deletion plan từ lineage.
3. Persist request ID, epoch và target list.
4. Chặn hoặc version hóa dữ liệu mới để ngăn state cũ tái sinh.
5. Xóa live state, sink, cache, index, retry/DLQ và replica.
6. Tạo checkpoint mới hoặc cập nhật deletion ledger cho restore.
7. Theo dõi backup theo retention; không báo physical deletion sớm hơn guarantee.
8. Verify từng target và phát receipt có scope/exception rõ ràng.

### Khi audit/trace store gặp sự cố

- Kiểm tra queue/buffer audit, write failure và replication lag.
- Bảo toàn local spool có mã hóa và giới hạn dung lượng nếu kiến trúc hỗ trợ.
- Không tắt audit âm thầm hoặc chuyển sang log thường có quyền rộng hơn.
- Nếu không thể ghi audit, áp dụng fail-open/fail-closed policy đã định nghĩa cho từng action.
- Khi phục hồi, replay audit buffer theo sequence và kiểm tra gap/duplicate.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ đặt TTL ở sink | Operator state/checkpoint vẫn giữ dữ liệu | Có inventory toàn graph và lineage. |
| Nhầm watermark với physical deletion | Window đã đóng nhưng bytes còn trong state/backup | Tách event-time cleanup khỏi storage retention. |
| TTL tính từ replay time | Replay vô tình kéo dài vòng đời dữ liệu cũ | Giữ original event/ingest timestamp theo policy. |
| Xóa live state nhưng bỏ checkpoint | Restore làm dữ liệu đã xóa xuất hiện lại | Snapshot mới hoặc deletion ledger áp dụng sau restore. |
| Tombstone hết hạn trước consumer offline | Consumer cũ không nhận được delete marker | Retention marker theo max consumer outage hoặc reconciliation. |
| Delete request không idempotent | Retry gây lỗi hoặc xóa nhầm generation mới | Request ID, deletion epoch và per-target state. |
| Log toàn bộ payload/exception | Tạo bản sao nhạy cảm ngoài retention plan | Allowlist field, redaction và secure quarantine. |
| Dùng trace sampling làm audit | Thiếu bằng chứng cho các lần truy cập không được sample | Audit event độc lập, không sampling theo policy. |
| Audit store dùng chung quyền admin pipeline | Người vận hành có thể sửa/xóa bằng chứng | Storage/identity tách biệt và append-only. |
| Giữ DLQ vô thời hạn | Poison payload trở thành data store lâu dài | TTL, redaction, access review và unresolved counter. |
| Cleanup scan không giới hạn | Xóa dữ liệu làm nghẽn graph/storage | Batch/rate limit, resource budget và checkpoint job. |
| Báo xóa hoàn tất khi backup vẫn còn | Claim vượt quá guarantee thực tế | Nêu rõ backup retention và restore deletion process. |

## 20. Ngoại lệ retention, hold và kết thúc vòng đời

Có thể có dữ liệu phải giữ lâu hơn TTL thông thường vì incident, điều tra, dispute hoặc yêu cầu được phê duyệt. Ngoại lệ phải được quản lý như một trạng thái riêng, có phạm vi và thời hạn xem xét.

### Retention hold

- Hold phải gắn với dataset/subject/time range cụ thể, người phê duyệt, lý do và thời điểm bắt đầu.
- Tạm dừng deletion chỉ trong phạm vi cần thiết; không vô hiệu hóa TTL của toàn graph.
- Có owner chịu trách nhiệm review và ngày hết hạn/đánh giá lại.
- Ghi audit khi tạo, thay đổi, gia hạn hoặc gỡ hold.
- Khi hold được gỡ, đưa dữ liệu trở lại deletion queue và tính tiến độ từ policy đã định nghĩa.

### Dữ liệu dẫn xuất

Dữ liệu tổng hợp hoặc feature có thể vẫn liên kết tới subject nếu nhóm quá nhỏ hoặc còn mapping/key. Đánh giá khả năng tái nhận diện trước khi xem aggregate là đã anonymize. Nếu deletion policy áp dụng cho derived data, lineage cần chỉ ra aggregate, feature store, index và model input liên quan; cách xử lý có thể là recompute, subtract/retract contribution hoặc expire theo batch.

### Audit data cũng cần retention

Không giữ access audit vô thời hạn chỉ vì nó là audit. Xác định purpose, field tối thiểu, retention duration, archive/deletion mechanism và role được phép truy cập. Khi hết hạn, xóa hoặc anonymize theo policy; nếu cần giữ bằng chứng về thao tác xóa, receipt nên chứa request/target status tối thiểu thay vì giữ lại payload đã xóa.

## 21. Checklist triển khai

**Inventory và policy**

- [ ] Liệt kê source, queue, operator state, checkpoint, changelog, sink, cache, DLQ, backup, log, trace và audit store.
- [ ] Mỗi dataset có owner, purpose, classification, schema/version và retention rule.
- [ ] Xác định clock/mốc bắt đầu TTL; tách event time, ingestion time và processing time.
- [ ] Phân biệt logical expiry, logical deletion và physical deletion guarantee.
- [ ] Có policy cho exception/hold và ngày review.

**State và deletion**

- [ ] Keyed/window/join state có TTL/cleanup phù hợp semantics.
- [ ] Read path không trả state đã hết hạn trong lúc chờ physical cleanup.
- [ ] Deletion lineage bao gồm source, state, checkpoint, changelog, sink, cache, replica, DLQ và derived data.
- [ ] Tombstone có retention đủ cho consumer offline; có reconciliation cho consumer bỏ lỡ marker.
- [ ] Deletion request có ID/epoch, idempotency, per-target state và receipt.
- [ ] Restore checkpoint/backup cũ sẽ tái áp dụng deletion ledger trước khi phục vụ traffic.

**Access traces và bảo vệ**

- [ ] Audit event ghi actor/action/resource/time/decision/outcome/request ID.
- [ ] Audit tách khỏi debug log và distributed trace; trace sampling không thay audit.
- [ ] Payload, credential, token và PII được loại/redact theo allowlist.
- [ ] Audit store append-only, role tách biệt và có kiểm tra integrity.
- [ ] Service identity/secret có least privilege, rotation và revocation.
- [ ] Tenant boundary được kiểm tra ở read/write/delete path.

**Vận hành và kiểm chứng**

- [ ] Cleanup/deletion job có bounded batch, rate limit, retry và pause/resume.
- [ ] Có metric state count, expiry, cleanup lag, deletion backlog/failure và audit pipeline lag.
- [ ] Có TTL, deletion propagation, audit leakage, restart/restore và cross-tenant tests.
- [ ] Backup còn trong retention được thể hiện trung thực trong receipt và restore runbook.
- [ ] Có quy trình xử lý audit sink outage và break-glass access.

## 22. Bài tập tự kiểm tra

**Câu 1.** Vì sao xóa row ở sink chưa đủ để kết luận dữ liệu đã được xóa khỏi dataflow?

**Đáp án:** Dữ liệu có thể còn ở source log, queue, keyed/window state, checkpoint, changelog, cache, DLQ, replica, backup hoặc observability store.

**Câu 2.** TTL tính từ event time khác ingestion time thế nào?

**Đáp án:** Event-time TTL dựa vào thời điểm nghiệp vụ xảy ra; ingestion-time TTL dựa vào lúc pipeline nhận dữ liệu. Replay và event đến muộn làm hai mốc khác nhau.

**Câu 3.** Watermark vượt window end có đồng nghĩa state đã bị xóa vật lý không?

**Đáp án:** Không. Watermark quyết định tiến triển event-time/cleanup eligibility; physical cleanup có thể chạy sau đó và snapshot/backup có thể vẫn chứa state.

**Câu 4.** Vì sao checkpoint cũ có thể làm dữ liệu đã xóa xuất hiện trở lại?

**Đáp án:** Snapshot có thể chứa state trước deletion. Restore cần snapshot mới hoặc replay deletion ledger trước khi graph nhận traffic.

**Câu 5.** Tombstone cần retention tối thiểu theo yếu tố nào?

**Đáp án:** Thời gian consumer có thể offline/lag, thời gian replication và khả năng reconciliation; marker hết hạn trước consumer có thể làm delete bị bỏ lỡ.

**Câu 6.** Deletion request nên có thuộc tính gì để retry an toàn?

**Đáp án:** Request ID duy nhất, deletion epoch/version, per-target status và thao tác idempotent.

**Câu 7.** Vì sao distributed trace không thể thay thế security audit?

**Đáp án:** Trace có thể sampling và tập trung latency/path; audit phải ghi các hành động truy cập/quyền theo coverage policy và actor/resource/outcome.

**Câu 8.** Những trường nào không nên ghi vào audit/debug log?

**Đáp án:** Token, password, private key, session cookie, raw payload và PII không cần thiết; dùng reference/allowlist và redaction.

**Câu 9.** Khi audit sink tạm thời không hoạt động, hệ thống nên làm gì?

**Đáp án:** Theo fail-open/fail-closed policy đã xác định cho từng action; buffer/retry có giới hạn, alert và reconcile gap. Không tắt audit âm thầm.

**Câu 10.** Vì sao audit log cũng phải có retention policy?

**Đáp án:** Audit log có thể chứa metadata nhạy cảm và cũng tạo rủi ro nếu lưu vô thời hạn; cần purpose, field tối thiểu, retention và access control riêng.

## Ghi nhớ

- Dataflow tạo nhiều bản sao: source, queue, operator state, checkpoint, changelog, sink, cache, DLQ, backup, log và trace.
- Retention policy phải xác định scope, purpose, clock, duration, action, propagation, exception và verification.
- Event time, ingestion time và processing time có ý nghĩa khác nhau; replay không nên vô tình gia hạn retention.
- TTL hết hạn logic khác physical cleanup; watermark không đảm bảo bytes đã bị xóa.
- Deletion phải lan tới state, sink, replica, cache, DLQ, checkpoint và backup/restore path.
- Tombstone cần đủ lâu cho consumer; deletion request cần ID/epoch, idempotency và per-target status.
- Audit, debug log và distributed trace phục vụ mục tiêu khác nhau; sampling trace không thay audit.
- Access audit chỉ giữ metadata cần thiết, không lưu credential hoặc payload nhạy cảm; audit store cần append-only và quyền tách biệt.
- Cleanup job cũng cần bounded resource, metrics, retry và kiểm thử restart/restore.
- Deletion receipt phải nêu đúng phạm vi xác minh và các backup/exception còn tồn tại.

Một dataflow quản lý vòng đời tốt khi **biết dữ liệu đang nằm ở đâu, vì sao còn giữ, ai có thể truy cập và cách mọi bản sao được xử lý khi hết hạn hoặc có yêu cầu xóa**. Dấu vết truy cập phải đủ để điều tra hành động đặc quyền nhưng không trở thành một bản sao dữ liệu nhạy cảm không có thời hạn.
