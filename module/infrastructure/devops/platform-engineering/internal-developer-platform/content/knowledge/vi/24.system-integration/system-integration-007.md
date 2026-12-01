# Đồng bộ thông tin khi webhook bị mất, trễ hoặc đến sai thứ tự

Một **Internal Developer Platform (IDP)** nhận tín hiệu từ Git provider, CI/CD, Kubernetes, cloud provider và identity system để cập nhật service catalog, trạng thái deployment, inventory tài nguyên và workflow. Webhook giúp IDP phản ứng nhanh khi có thay đổi. Nhưng webhook không phải lúc nào cũng được giao đúng một lần, đúng thứ tự hay được giao thành công: endpoint có thể tạm ngừng, provider retry rồi bỏ cuộc, mạng có thể timeout, queue có thể backlog và consumer có thể xử lý event mới trước event cũ.

Nếu IDP chỉ dựa vào webhook, service catalog có thể giữ repository đã bị xóa, deployment cũ có thể ghi đè trạng thái mới, resource đã được tạo nhưng portal vẫn báo pending, hoặc team vừa chuyển owner vẫn hiển thị owner cũ. Một webhook báo thành công cũng có thể đến trước khi API đọc trạng thái provider đã nhất quán.

Bài thuộc chương **Tích hợp hệ thống**, mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là thiết kế Internal Developer Platform **như một sản phẩm nội bộ** có service catalog, template, self-service API, policy guardrails, vận hành nền tảng và trải nghiệm developer đáng tin cậy.

**Nguyên tắc cốt lõi:** webhook là tín hiệu báo có thể đã thay đổi; API/change feed/snapshot của hệ thống có thẩm quyền cung cấp trạng thái cần xác minh. IDP phải phát hiện khoảng trống, đọc lại dữ liệu theo cursor/revision, áp cập nhật có điều kiện và chạy reconciliation định kỳ. Cần công bố freshness và completeness để developer biết dữ liệu đang mới đến đâu.

## 1. Vì sao webhook không thể là cơ chế đồng bộ duy nhất?

Giả sử Git provider gửi webhook `repository.renamed` lúc 10:00. Ingress của IDP deploy lỗi từ 09:58 đến 10:20. Provider retry trong 10 phút rồi ngừng. Khi ingress hoạt động lại, IDP không nhận event rename; service catalog vẫn hiển thị tên cũ dù repository đã đổi tên.

Tình huống khác: CI phát `RUNNING` revision 8, sau đó `SUCCEEDED` revision 10. Event revision 10 đến trước; event revision 8 đến trễ. Nếu consumer dùng “last received wins”, trạng thái có thể quay từ SUCCEEDED về RUNNING.

| Sự cố | Nguyên nhân có thể | Hậu quả |
| --- | --- | --- |
| Webhook mất | Retry horizon hết, endpoint lỗi, subscription bị disable | Projection không được cập nhật |
| Webhook trễ | Queue backlog, retry/backoff, network partition | Portal hiển thị trạng thái cũ |
| Webhook đảo thứ tự | Nhiều worker, partition khác nhau, provider async | State regression |
| Webhook trùng | At-least-once delivery, ACK mất | Side effect lặp nếu thiếu idempotency |
| Webhook thiếu field | Payload chỉ là notification hoặc schema version khác | Projection không đủ thông tin |
| Event đến trước read API | Event publish trước khi read model nhất quán | Read-after-notification thấy dữ liệu cũ |
| Event bị poison | Payload hỏng hoặc decoder lỗi | Một partition/consumer bị kẹt |
| Subscription bị mất | Secret hết hạn, endpoint đổi, cấu hình drift | Không còn tín hiệu mới |

Webhook phù hợp cho **low-latency notification**. Nó không tự cung cấp bảo đảm rằng mọi thay đổi đã được giao, không bị mất và luôn đúng thứ tự. Cần một đường đọc trạng thái độc lập để phát hiện và sửa sai lệch.

## 2. Phân biệt notification, event log và authoritative state

Ba khái niệm thường bị trộn lẫn:

| Thành phần | Vai trò | Câu hỏi |
| --- | --- | --- |
| Notification/webhook | Báo có điều gì đó có thể vừa xảy ra | Có aggregate nào cần refresh? |
| Event log/change feed | Liệt kê thay đổi theo sequence/cursor | Đã có những thay đổi nào từ checkpoint? |
| Authoritative state/API | Trạng thái hiện hành do nguồn có thẩm quyền quản lý | Resource hiện thực sự ra sao? |
| IDP projection | Bản sao phục vụ portal/workflow/search | IDP đã xác minh và đồng bộ đến đâu? |

Một webhook `deployment.completed` có thể chỉ chứa deployment ID. IDP dùng nó để đánh thức adapter, rồi gọi provider API đọc trạng thái, revision, resource UID và health. Với provider có change feed, worker có thể lấy mọi thay đổi sau cursor gần nhất thay vì chỉ đọc object được webhook nhắc đến.

**Không coi payload notification là snapshot đầy đủ** trừ khi provider contract nói rõ payload có snapshot/version và semantics đó được bảo đảm. Với thao tác quan trọng, giữ source reference và thời điểm xác minh.

## 3. Chọn nguồn sự thật theo từng loại dữ liệu

Một hệ thống có thể có nhiều nguồn, nhưng mỗi field hoặc domain fact cần authority rõ ràng.

| Dữ liệu | Nguồn có thể làm authority | Vai trò của webhook |
| --- | --- | --- |
| Repository ID, default branch, Git visibility | Git provider | Báo repository thay đổi |
| Service owner theo governance nội bộ | Service catalog/ownership workflow | Tạo tín hiệu drift/proposal |
| Build status và artifact digest | CI provider + artifact registry/provenance | Báo pipeline transition |
| Deployment rollout/replica health | Kubernetes hoặc deployment controller | Đánh thức observer |
| Cloud database state/UID | Cloud control plane | Báo operation/resource transition |
| User/group membership | Identity provider | Báo directory change |
| Approval production | Approval/policy system | Không được suy từ build webhook |
| Desired configuration | IDP catalog/policy hoặc GitOps source đã chọn | Báo revision thay đổi |

Không chọn một authority toàn cục cho mọi field. Ví dụ Git provider có thể là authority của repository metadata nhưng không có quyền quyết định owner team nội bộ. Kubernetes là authority của observed pod state nhưng desired replicas có thể do GitOps controller quản lý.

Khi hai nguồn mâu thuẫn, không tự chọn timestamp mới nhất. Dùng authority matrix, resource identity, revision và policy; nếu không xác định được, ghi drift/NEEDS_REVIEW.

## 4. Mô hình đồng bộ kết hợp: webhook + change feed + reconciliation

Một kiến trúc vững thường kết hợp ba đường:

1. **Webhook nhanh:** đánh thức worker, ghi inbox, gắn aggregate ID và trigger reason.
2. **Incremental change feed/poll:** đọc thay đổi sau cursor/watermark để lấp khoảng trống.
3. **Full reconciliation:** định kỳ so projection với inventory nguồn, phát hiện missing/extra/stale records.

~~~mermaid
flowchart TD
    WH["Provider webhook"] --> IN["Verify + durable inbox"]
    IN --> Q["Refresh queue"]
    FEED["Change feed / polling"] --> Q
    TIMER["Scheduled reconciliation"] --> Q
    Q --> SCH["Fair scheduler + rate limiter"]
    SCH --> READ["Read authoritative API"]
    READ --> NORM["Normalize + validate revision"]
    NORM --> CAS["Conditional projection update"]
    CAS --> CAT[("Catalog / inventory projection")]
    CAT --> PORTAL["Developer portal / workflows"]
    READ --> AUDIT["Sync evidence + audit"]
~~~

Webhook giảm latency; feed/poll giúp catch-up; reconciliation kiểm tra completeness. Các đường có thể cùng kích hoạt refresh một resource, nên upsert/refresh phải idempotent và được điều phối theo aggregate.

## 5. Định danh aggregate và khóa thứ tự

Event ordering chỉ có ý nghĩa trong phạm vi một aggregate, ví dụ một repository, pipeline run, deployment hoặc cloud resource. Không cần ép mọi event trên toàn provider vào một thứ tự toàn cục.

Aggregate key minh họa:

~~~text
aggregateKey = provider + account + resourceType + immutableResourceId
~~~

Dùng immutable provider ID hoặc UID thay vì display name, URL có thể đổi hoặc resource name có thể tái sử dụng. Với event về pipeline, aggregate có thể là project + pipeline + run ID; không gom mọi run thành một aggregate nếu chúng độc lập.

| Aggregate | Khóa ổn định | Ví dụ thay đổi |
| --- | --- | --- |
| Repository | provider installation + repository ID | rename, transfer, archive |
| Pipeline run | project ID + run ID | queued, running, completed |
| Deployment | cluster/account + deployment UID | progressing, available, failed |
| Cloud resource | account + region + provider UID | creating, available, deleting |
| Identity object | directory/tenant + immutable object ID | member added, group changed |

Nếu event không chứa đủ identity, lấy từ integration binding và authoritative lookup. Không ghép resource chỉ theo tên vì hai tenant có thể cùng tên hoặc resource mới có thể tái sử dụng tên cũ.

## 6. Sequence, revision và version: chống state regression

Ưu tiên các tín hiệu thứ tự có ý nghĩa do provider cung cấp:
- Monotonic sequence number trong một stream/aggregate.
- Resource version hoặc generation.
- ETag/version token.
- Change-feed cursor gắn với snapshot.
- Revision của pipeline run/deployment attempt.

Không mặc định mọi provider có sequence liên tục hoặc sequence toàn cục. Một số version chỉ so sánh được trong một resource; một số token opaque không thể tự tăng hoặc so sánh.

Nếu source revision có thứ tự, áp dụng điều kiện kiểu compare-and-set:

~~~sql
UPDATE resource_projection
SET observed_state = :new_state,
    source_revision = :new_revision,
    observed_at = now()
WHERE tenant_id = :tenant_id
  AND provider_resource_id = :resource_id
  AND source_revision < :new_revision;
~~~

Đây là pseudocode SQL. Cần định nghĩa kiểu revision và so sánh đúng contract; không so lexicographic chuỗi nếu revision là số hoặc token opaque. Nếu revision bằng nhau nhưng payload khác, ghi conflict và xác minh lại. Nếu revision không có thứ tự, đọc authoritative state và dùng state machine/precondition thay vì so timestamp tùy tiện.

## 7. Không dùng event timestamp làm thứ tự tuyệt đối

Các thời điểm thường khác nhau:
- `occurredAt`: provider nói event xảy ra khi nào.
- `publishedAt`: provider publish notification lúc nào.
- `receivedAt`: ingress nhận request lúc nào.
- `processedAt`: worker bắt đầu/kết thúc xử lý lúc nào.
- `observedAt`: IDP đọc authoritative API lúc nào.

Clock skew, queue delay, retry và timezone có thể làm timestamp đến sai thứ tự. Event đến sau không nhất thiết mới hơn; `occurredAt` mới hơn cũng không đảm bảo source revision mới hơn nếu đồng hồ nguồn sai.

Dùng timestamp để đo latency/freshness và hỗ trợ điều tra. Dùng source sequence/revision, generation, ETag hoặc authoritative re-read để quyết định state transition. Nếu chỉ có timestamp, áp clock-skew tolerance và kiểm tra state hiện hành.

## 8. Ordering strategy: partition, serialize hoặc reconcile

Có ba cách thường dùng:

| Chiến lược | Cách làm | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Partition by aggregate | Cùng aggregate vào một queue partition | Broker hỗ trợ key ordering | Retry/rebalance vẫn cần version guard |
| Per-aggregate serialization | Distributed lock/lease cho một resource | Mutation cần tuần tự | Giảm throughput của aggregate đó |
| Optimistic concurrency | CAS theo revision/ETag | Provider có version/precondition | Conflict phải re-read/retry |
| State machine | Chỉ cho transition hợp lệ | Pipeline/deployment lifecycle | Cần mô hình transition rõ |
| Latest-state refresh | Event chỉ đánh thức, worker đọc state mới nhất | Webhook notification, không có ordered feed | Có thể bỏ qua intermediate transitions |
| Reconciliation | So nguồn với projection và sửa drift | Catch-up/completeness | Không thay event audit nếu cần từng transition |

Không cần xử lý mọi event trung gian nếu mục tiêu là current-state projection. Ví dụ `RUNNING` đến muộn sau `SUCCEEDED` có thể chỉ cần ghi audit stale rồi bỏ qua cập nhật projection. Nhưng nếu event là financial/audit ledger hoặc mỗi transition có ý nghĩa nghiệp vụ, cần event log/sequence và xử lý đầy đủ theo contract.

## 9. Webhook gap detection: phát hiện khoảng trống giao nhận

Cần phân biệt:
- Provider có delivery ID và retry history.
- Event ID ổn định cho occurrence.
- Stream sequence hoặc change cursor.
- Ingress nhận event và durable inbox commit.
- Consumer xử lý xong projection.

Nếu provider cung cấp sequence liên tục trong cùng scope, IDP có thể phát hiện gap: đã nhận 100, 101, 104 thì có thể thiếu 102–103. Tuy nhiên sequence có thể bị filter, phân vùng hoặc reset; chỉ gọi là gap khi contract bảo đảm continuity trong scope đó.

Khi có gap:
1. Ghi observed sequence/cursor và aggregate scope.
2. Đánh dấu projection/stream DEGRADED hoặc CATCHING_UP.
3. Yêu cầu change feed từ sequence cuối đã commit.
4. Nếu cursor còn hiệu lực, replay các thay đổi thiếu.
5. Nếu cursor hết hạn hoặc sequence không thể khôi phục, mở snapshot/full resync.
6. Không tự tạo event giả để lấp số sequence.
7. Sau catch-up, chạy reconciliation và cập nhật lastVerifiedAt.

Nếu provider không có sequence hoặc retry history, không thể chứng minh webhook nào đã mất chỉ bằng ingress metrics. Dùng periodic list/change feed và inventory comparison để phát hiện chênh lệch.

## 10. Cursor và watermark: tiến độ đồng bộ bền vững

Change feed có thể trả opaque cursor. Cursor là checkpoint do provider cấp; client lưu lại nguyên trạng, không decode hoặc tự tính. Watermark có thể là timestamp/sequence khi provider cho phép semantics rõ.

Checkpoint nên gắn với:
- Provider, integration, tenant, account/project scope.
- Feed name, filter, sort, API version và page size.
- Cursor hoặc watermark.
- Snapshot ID/revision nếu có.
- Scan generation và checkpoint version.
- Last committed event/resource key.
- `lastReceivedAt`, `lastAppliedAt`, `lastVerifiedAt`.
- Trạng thái RUNNING, CAUGHT_UP, EXPIRED, FAILED hoặc PARTIAL.
- Lease/fencing token và retry metadata.

Chỉ advance cursor sau khi toàn bộ records trước cursor đã được ghi bền vững. Nếu consumer crash sau khi ghi records nhưng trước cursor commit, replay lại phải an toàn nhờ upsert/dedup. Nếu cursor commit trước records, có thể bỏ mất thay đổi.

### Cursor expiry

Cursor có thể hết hạn do retention change feed. Khi provider trả cursor expired/invalid:
- Không retry token cũ vô hạn.
- Ghi scan generation cũ là EXPIRED/INCOMPLETE.
- Mở generation mới từ snapshot/full list theo contract.
- Dedup theo immutable resource ID và revision.
- Không trộn dữ liệu hai snapshot mà không lưu generation.
- Sau full scan, reconcile missing/extra và đặt checkpoint mới.

## 11. Snapshot bootstrap không được tạo race với change feed

Khi IDP mới cài integration, cần lấy full inventory ban đầu. Nếu chỉ list snapshot rồi sau đó subscribe change feed, thay đổi xảy ra giữa hai bước có thể bị mất.

Một quy trình tốt nếu provider hỗ trợ snapshot cursor:
1. Mở snapshot hoặc lấy starting cursor `C0`.
2. Đọc toàn bộ snapshot gắn với `C0`.
3. Commit projection và checkpoint snapshot.
4. Replay change feed từ `C0` đến hiện tại.
5. Apply thay đổi theo revision/UID.
6. Reconcile và công bố CAUGHT_UP.

~~~mermaid
sequenceDiagram
    participant I as IDP sync worker
    participant P as Provider
    participant D as Projection DB

    I->>P: Start snapshot / get cursor C0
    P-->>I: Snapshot ID + C0
    loop Pages in snapshot
        I->>P: Read next snapshot page
        P-->>I: Records + next page token
        I->>D: Upsert records + page checkpoint
    end
    I->>P: Read change feed from C0
    P-->>I: Changes C0..Cnow
    I->>D: Apply by revision and commit cursor
    I->>D: Mark initial sync CAUGHT_UP
~~~

Nếu provider không hỗ trợ snapshot cursor:
- Ghi thời điểm bắt đầu scan `T0`.
- List inventory với overlap window từ T0 theo khả năng API.
- Sau scan, đọc changes từ T0 hoặc re-list resources có updatedAt >= T0.
- Dedup và compare revisions.
- Chạy thêm một reconciliation pass.
- Ghi rõ mức bảo đảm best-effort và freshness, không tuyên bố snapshot nhất quán.

## 12. Incremental sync và full reconciliation

| Cơ chế | Phạm vi | Mục đích |
| --- | --- | --- |
| Webhook refresh | Một resource/aggregate được nhắc tới | Latency thấp |
| Incremental feed | Thay đổi kể từ cursor/watermark | Catch-up hiệu quả |
| Targeted poll | Một operation/resource đang chờ | Xác minh tiến độ |
| Periodic full scan | Toàn bộ scope | Phát hiện missing/extra records |
| Repair scan | Scope/record lỗi đã xác định | Khôi phục projection |
| Audit/reconciliation | So state với authority | Phát hiện drift và stale data |

Incremental sync thường rẻ hơn nhưng phụ thuộc cursor retention và event completeness. Full scan tốn quota nhưng giúp phát hiện event bị mất, resource bị xóa hoặc mapping sai. Tần suất dựa trên freshness SLO, chi phí API, mức độ quan trọng và quota; không cần chạy full scan liên tục.

Reconciliation phải dùng rate limiter, concurrency cap, tenant fairness và checkpoint. Một đợt repair không được chiếm hết quota của thao tác deploy/provision foreground.

## 13. Xử lý deletion: tombstone, absence và eventual consistency

Resource không xuất hiện trong một page không có nghĩa đã bị xóa. API có thể filter, phân trang chưa xong, permission bị thu hồi hoặc dữ liệu chưa nhất quán.

Chỉ kết luận deletion khi có evidence:
- Provider gửi explicit delete event với resource UID/revision đáng tin.
- Change feed có tombstone/delete record.
- API trả 404 theo semantics đã xác minh và đủ consistency window.
- Full scan hoàn tất trong đúng scope, quyền truy cập đầy đủ và nguồn bảo đảm list completeness.

Tombstone giúp nhớ resource đã bị xóa:

~~~json
{
  "providerResourceId": "db-71",
  "resourceUid": "uid-71",
  "deletedAt": "2026-12-01T10:15:00Z",
  "sourceRevision": 42,
  "deletionSource": "provider-change-feed",
  "syncGeneration": 9
}
~~~

Giữ tombstone đủ lâu để chặn event cũ làm resource sống lại. Nếu cùng tên được tạo mới với UID khác, đó là resource mới. Không xóa ngay projection chỉ vì một lần read timeout/403/partial scan.

## 14. Webhook refresh queue: coalesce tín hiệu, đọc state mới nhất

Nếu một resource phát sinh 30 webhook trong một phút, IDP không nhất thiết phải tạo 30 lần gọi API. Với current-state projection, có thể coalesce theo aggregate key:
- Ghi từng event/inbox record để audit và dedup.
- Đưa aggregate key vào refresh queue.
- Nếu key đã pending, tăng dirty generation hoặc đánh dấu cần refresh lại.
- Worker đọc authoritative state mới nhất một lần.
- Sau khi commit, kiểm dirty generation; nếu có event mới đến trong lúc đọc, chạy thêm một vòng.

~~~text
onWebhook(event):
    persistInbox(event)
    markAggregateDirty(event.aggregateKey, event.sourceRevision)

refreshWorker(key):
    generation = claimDirtyGeneration(key)
    current = readAuthoritativeState(key)
    applyIfNewer(current)
    if dirtyGeneration(key) > generation:
        enqueue(key)
~~~

Đây là pseudocode. Coalescing giảm request và backlog nhưng chỉ phù hợp khi cần current state. Nếu mỗi event là một transition nghiệp vụ không thể bỏ qua, consumer phải đọc event log theo sequence và áp từng transition.

Không xóa dirty marker trước khi refresh commit. Nếu webhook đến trong lúc worker đang chạy, generation counter hoặc dirty flag version giúp phát hiện và lên lịch vòng tiếp theo.

## 15. Thuật toán incremental change-feed sync

Một vòng incremental sync nên có trình tự rõ:

1. Load checkpoint hiện tại theo integration/account/feed.
2. Xin lease để chỉ một worker sở hữu stream scope.
3. Đọc page từ cursor đã commit.
4. Validate scope, schema, source identity và revision của từng record.
5. Upsert projection hoặc tombstone theo conditional update.
6. Lưu lỗi item/partial state nếu có.
7. Commit record changes và next cursor atomically nếu cùng database.
8. Tiếp tục page kế tiếp đến giới hạn batch/deadline.
9. Đặt trạng thái CAUGHT_UP khi provider báo hết trang.
10. Nếu còn backlog, lưu nextAttemptAt và tiếp tục ở worker run sau.

~~~typescript
async function syncFeed(scope) {
  let checkpoint = await store.loadCheckpoint(scope);

  while (!checkpoint.done) {
    const page = await provider.readChanges({
      scope,
      cursor: checkpoint.cursor,
      limit: 200
    });

    await store.transaction(async tx => {
      for (const change of page.items) {
        await applyChangeConditionally(tx, change);
      }

      await tx.saveCheckpoint({
        scope,
        cursor: page.nextCursor,
        generation: checkpoint.generation,
        status: page.nextCursor ? "RUNNING" : "CAUGHT_UP"
      });
    });

    checkpoint = await store.loadCheckpoint(scope);
  }
}
~~~

Đây là pseudocode; cần bounded pages per invocation, cancellation, rate limiter, retry budget và lease/fencing. Nếu page có record lỗi, checkpoint policy phải ngăn việc bỏ qua record chưa xử lý: giữ item error trong batch state, hoặc commit cursor chỉ khi tất cả records đã được xử lý/quarantine có kiểm soát.

## 16. Polling fallback: khi provider không có webhook hoặc change feed

Một số provider chỉ có list/get API. Khi đó polling là cơ chế đồng bộ chính:
- Poll theo updatedSince/filter nếu semantics đáng tin.
- Dùng overlap window để giảm nguy cơ bỏ sót ở ranh giới thời gian.
- Sắp xếp theo updatedAt + immutable ID nếu API hỗ trợ.
- Dedup theo resource ID + source revision.
- Phân trang đầy đủ và checkpoint.
- Full scan định kỳ để kiểm completeness.
- Lưu lần poll thành công gần nhất và thời điểm quan sát từng resource.

Overlap window minh họa:

~~~text
pollFrom = lastSuccessfulWatermark - overlapDuration
pollTo = providerCurrentTime
~~~

Nếu overlap là 10 phút, mỗi poll đọc lại một phần dữ liệu gần nhất. Con số thực tế dựa trên provider consistency, update frequency, clock skew, quota và latency. Overlap chỉ giảm rủi ro; nó không bảo đảm completeness nếu provider có late updates dài hơn cửa sổ. Full reconciliation vẫn cần thiết.

Không dùng local clock làm watermark duy nhất nếu provider có source timestamp. Khi provider không có updatedSince, cần paginate full list theo lịch và so version/hash; tối ưu bằng targeted polling cho resource đang pending.

## 17. Checkpoint và projection phải commit đúng thứ tự

Với incremental feed, nếu cursor advance trước khi ghi projection, crash có thể làm mất thay đổi vĩnh viễn. Nếu projection commit trước cursor rồi crash, feed replay sẽ áp lại records; vì vậy upsert và conditional revision phải idempotent.

Khi cùng database, ghi projection/tombstone, per-item outcome và checkpoint trong một transaction. Nếu projection và checkpoint ở hai storage khác nhau, cần durable sync journal hoặc replay-safe design.

| Crash point | Hành vi mong đợi |
| --- | --- |
| Trước khi fetch page | Resume từ cursor đã commit |
| Sau fetch, trước transaction | Fetch lại cùng page |
| Giữa transaction | Rollback cả projection và checkpoint |
| Sau commit, trước worker ACK | Replay page; conditional upsert không tạo regression |
| Sau checkpoint nhưng trước event publish | Outbox/journal bảo đảm publish/replay |
| Worker lease hết hạn | Worker mới tiếp quản; fencing chặn worker cũ commit |

Không dùng “exactly once page processing” làm giả định. Thiết kế at-least-once replay, idempotent application và durable checkpoint.

## 18. Reconciliation algorithm: so sánh nguồn và projection

Reconciliation có thể chạy theo từng provider account, tenant, resource type hoặc partition:

1. Tạo scan generation mới, lưu scope/filter/snapshot/time.
2. Đọc toàn bộ authoritative inventory theo pagination.
3. Với mỗi resource, upsert observed state nếu revision mới hơn.
4. Ghi seen generation hoặc lastSeenGeneration.
5. Sau khi scan hoàn tất, tìm projection trong scope nhưng không được nhìn thấy ở generation này.
6. Kiểm tra quyền truy cập, filter, pagination completeness và nguồn consistency.
7. Đánh dấu candidates là MISSING/UNCONFIRMED trước khi xóa.
8. Xác minh lại qua targeted GET hoặc lần scan tiếp theo.
9. Chỉ tombstone/delete projection khi evidence và policy đủ mạnh.
10. Công bố generation, completeness, lastVerifiedAt và số unresolved differences.

Một record không xuất hiện trong scan partial/failed không được coi là deleted. Nếu provider trả 403 cho một project, scope đó là UNKNOWN; không biến UNKNOWN thành absence.

### Reconciliation states

| Trạng thái | Ý nghĩa |
| --- | --- |
| IN_SYNC | Projection khớp nguồn theo revision đã kiểm |
| STALE | Chưa refresh trong freshness window |
| CATCHING_UP | Đang replay cursor/backlog |
| MISSING_CANDIDATE | Không thấy trong một scan hoàn tất, cần xác minh |
| DELETION_CONFIRMED | Có tombstone hoặc authoritative evidence |
| PARTIAL | Scan có item/scope lỗi |
| UNKNOWN | Không đủ quyền hoặc nguồn không sẵn sàng |
| DRIFT | Giá trị khác nhau, cần policy/owner decision |

Giữ trạng thái UNKNOWN riêng với DELETED. Điều này tránh việc sự cố credentials hoặc API outage làm IDP xóa hàng loạt tài nguyên khỏi catalog.

## 19. Tombstone, resurrection và resource identity

Delete event có thể đến trước create event do reorder hoặc do resource ID bị tái sử dụng. Mỗi resource cần immutable UID/generation nếu provider hỗ trợ.

- Tombstone ghi resource UID, source revision, deletion evidence và sync generation.
- Event cũ có revision thấp hơn tombstone không được resurrect projection.
- Resource cùng tên nhưng UID khác là resource mới.
- Nếu provider tái sử dụng cùng ID, cần incarnation/generation hoặc authoritative re-read để phân biệt.
- Tombstone retention phải dài hơn webhook retry, feed replay, DLQ re-drive và disaster recovery window.

Không dùng tên làm identity. Với Kubernetes, UID phân biệt object bị xóa và object mới tạo cùng namespace/name. Với cloud resource, dùng provider resource ID/ARN và account/region scope cùng incarnation khi cần.

## 20. Retry, backoff và circuit breaker trong catch-up

Khi feed API trả 429/503, giữ nguyên cursor và hẹn retry theo Retry-After/backoff policy. Retry phải nằm trong deadline và budget của sync job. Không tạo hàng nghìn poll jobs khi provider đã rate limit.

- Retry read page thường an toàn nếu cursor còn hiệu lực.
- Cursor expired yêu cầu restart/resync theo contract, không retry token vô hạn.
- 401 có thể yêu cầu refresh credential theo policy.
- 403 thường là scope/permission issue; không retry mù.
- 5xx/network timeout có thể transient.
- Parse/schema error cần quarantine/alert, không retry vô hạn.
- Circuit breaker ngăn request vào provider đang lỗi; half-open probe xác minh phục hồi.
- Backpressure giảm admission và concurrency khi queue age tăng.

Wait-for-capacity và retry delay cũng tiêu thụ sync deadline. Khi hết budget, ghi PARTIAL/NEEDS_ATTENTION, giữ checkpoint và tạo repair plan; không đánh dấu CAUGHT_UP.

## 21. Dead-letter và re-drive: giữ khả năng phục hồi có kiểm soát

Poison event hoặc record không parse được có thể làm consumer kẹt. Dead-letter record cần có:
- Source/integration/tenant scope đã resolve.
- Event ID/resource ID, cursor/sequence và payload hash.
- Schema version/decoder version.
- Error category, first/last failure, attempt count.
- Checkpoint/generation và correlation ID.
- Redacted payload hoặc secure reference nếu policy cho phép.
- Re-drive status, operator/action reference và thời điểm.

Re-drive phải:
1. Kiểm nguồn và chữ ký/evidence còn hợp lệ.
2. Kiểm schema/decoder đã được sửa.
3. Kiểm event chưa stale hoặc đã superseded.
4. Kiểm dedup/idempotency state và external side effect.
5. Áp lại trong cùng tenant/account scope.
6. Lưu audit ai re-drive và kết quả.

Không reset checkpoint stream chỉ để bỏ qua một poison record nếu điều đó làm mất thay đổi sau nó. Có thể quarantine item, giữ gap marker và tiếp tục các record độc lập chỉ khi ordering/authority contract cho phép.

## 22. Webhook subscription health: phát hiện đường notification đã hỏng

Một provider có thể disable webhook subscription do secret sai, endpoint timeout, quota hoặc cấu hình bị xóa. IDP cần giám sát cả **subscription** chứ không chỉ request ingress:
- Lưu subscription ID, callback URL reference, event types và provider account.
- Theo dõi expiration/renewal của subscription.
- Định kỳ query provider API xem subscription còn active không.
- Theo dõi last delivery/last successful receipt nếu provider cung cấp.
- Gửi test event hoặc challenge theo cơ chế provider hỗ trợ.
- Alert khi subscription inactive, secret gần hết hạn hoặc delivery failures tăng.
- Recreate/renew subscription bằng workflow có audit và least privilege.

Nếu provider không có API kiểm tra delivery, dựa vào heartbeat/test event và periodic reconciliation. Không coi “không có webhook trong 1 giờ” là sự cố nếu aggregate không phát sinh thay đổi; cần kết hợp subscription state, expected activity và source polling.

## 23. Freshness và completeness là hai SLO khác nhau

Developer cần biết catalog mới đến đâu và đã bao phủ đầy đủ đến đâu.

| Chỉ số | Ý nghĩa | Ví dụ mục tiêu minh họa |
| --- | --- | --- |
| Event-to-observed latency | Từ provider event đến authoritative read | p95 dưới 60 giây |
| Projection freshness | Tuổi của lần xác minh gần nhất | p95 dưới 5 phút |
| Change-feed lag | Khoảng cách cursor/sequence với source head | Dưới 2 phút |
| Reconciliation completeness | Scope đã scan và verify thành công | 99,9% mỗi ngày |
| Unknown scope ratio | Phần inventory chưa xác minh do quyền/outage | Dưới ngưỡng vận hành đã chọn |
| Catch-up recovery time | Thời gian khôi phục sau outage | Theo RTO/SLO của integration |
| Stale regression count | Số lần state bị ghi lùi | Bằng 0 |

Các số trên chỉ là ví dụ, không phải mặc định cho mọi provider. Chọn SLO theo mức criticality, quota và kỳ vọng developer. Không gộp freshness với completeness: dữ liệu vừa được refresh có thể vẫn thiếu resource; scan đầy đủ hôm qua có thể đã stale hôm nay.

Portal có thể hiển thị last verified time, sync status (IN_SYNC/STALE/CATCHING_UP/PARTIAL/UNKNOWN) và source reference để developer hiểu mức tin cậy.

## 24. Multi-tenant fairness và quota khi reconciliation

Full scan nhiều tenant có thể tiêu hết provider quota. Scheduler cần:
- Global provider/account budget.
- Per-tenant concurrency và request budget.
- Reserved capacity cho deploy/provision foreground.
- Fair queueing hoặc round-robin có trọng số.
- Giới hạn pages/items/bytes/duration cho mỗi scan.
- Adaptive schedule dựa trên freshness SLO và queue age.
- Pause/reduce background scans khi 429, circuit open hoặc foreground latency tăng.

Không đặt local rate limiter riêng cho từng worker nếu provider quota dùng chung. Tổng replicas và concurrent scans phải nằm trong quota scope thật. Một tenant lớn không được chiếm toàn bộ capacity của provider integration dùng chung.

## 25. Outbox và CDC ở phía nguồn: tăng độ tin cậy của event publication

Nếu IDP sở hữu hệ thống phát event, transactional outbox có thể tránh dual-write: cập nhật domain state và ghi outbox trong cùng transaction, sau đó relay publish. Nếu nguồn hỗ trợ CDC, có thể đọc log thay đổi database thay vì phụ thuộc webhook best-effort.

Nhưng:
- Outbox relay có thể publish trùng sau ACK loss; consumer vẫn cần dedup.
- CDC cần quản lý log retention, replication slot, schema evolution và offset.
- Database restore/offset rewind có thể phát lại records; idempotency vẫn cần.
- Event log/CDC không thay authoritative re-read khi cần xác minh external resource.
- Nếu provider bên ngoài sở hữu state, IDP không thể tự thêm outbox vào database của provider.

Chọn cơ chế theo quyền kiểm soát nguồn, delivery contract và mục tiêu latency/completeness.

## 26. Tránh vòng lặp đồng bộ và feedback loop

Một thay đổi do IDP ghi vào provider có thể phát webhook quay lại IDP. Nếu consumer coi đó là thay đổi mới và ghi lại, hệ thống có thể tạo loop liên tục.

Dùng:
- Correlation/causation ID cho operation do IDP khởi tạo.
- Desired revision/operation key.
- Actor/source metadata.
- Compare desired vs observed state.
- Conditional update chỉ khi khác biệt có ý nghĩa.
- Provider request ID/resource UID để liên kết callback với command.
- Loop detection/maximum propagation depth nếu event chain có thể quay vòng.

Không bỏ qua tất cả event do service account gửi; chúng có thể chứa drift hoặc mutation ngoài workflow. Kiểm origin và expected operation, sau đó verify state. Chỉ suppress event nếu chứng minh nó phản ánh chính mutation đã áp dụng.

## 27. Ví dụ end-to-end: Git webhook bị mất trong thời gian ingress outage

1. Git provider gửi `repository.renamed`, nhưng ingress không hoạt động.
2. Provider retry hết delivery window; IDP không có inbox record.
3. Ingress phục hồi và subscription health check báo active.
4. Scheduled incremental feed đọc changes từ cursor cuối đã commit.
5. Change feed trả rename event hoặc resource revision mới.
6. Adapter map immutable repository ID tới catalog entity.
7. Projection update có điều kiện theo revision.
8. Reconciliation kiểm tra repository inventory và owner mapping.
9. Portal cập nhật tên, lastVerifiedAt và sync status.
10. Metrics ghi gap duration và recovery time.

Nếu provider không có change feed, full inventory scan phát hiện tên hiện tại khác projection. IDP cập nhật projection từ authoritative GET/list và lưu evidence. Không cần giả lập webhook cũ nếu current-state sync đủ; nếu cần audit transition, ghi rõ nguồn là reconciliation chứ không bịa event source.

## 28. Ví dụ end-to-end: deployment event đến sai thứ tự

CI/controller gửi:
- Attempt 3: RUNNING, revision 8.
- Attempt 3: SUCCEEDED, revision 10.
- Attempt 2: FAILED, revision 7 đến trễ.

IDP:
1. Resolve deployment/pipeline aggregate và attempt ID.
2. Xác minh source revision và authoritative run state.
3. Áp revision 10 nếu attempt 3 còn là desired/current attempt.
4. Event revision 7 được ghi audit STALE; không ghi đè trạng thái.
5. Đọc deployment controller để xác minh rollout/health.
6. Chỉ công bố READY khi deployment state và policy checks đạt.
7. Reconciliation tiếp tục kiểm drift giữa desired và observed.

Build SUCCEEDED không đồng nghĩa deployment READY. Mỗi lifecycle boundary có authority và transition riêng.

## 29. Metrics và audit cho sync correctness

| Metric | Câu hỏi |
| --- | --- |
| webhook_delivery_received_total{source,type} | Ingress nhận được bao nhiêu notification? |
| webhook_delivery_lag_seconds{source} | Event đến trễ bao lâu? |
| webhook_subscription_status{provider} | Subscription còn active? |
| sync_feed_cursor_lag{provider,feed} | Feed còn backlog bao xa? |
| sync_cursor_expired_total{provider,feed} | Cursor expiry tăng? |
| sync_gap_detected_total{provider,scope} | Có sequence gap được xác nhận? |
| sync_reconciliation_scans_total{provider,result} | Scan complete/partial/fail? |
| sync_records_missing_total{provider,type} | Projection thiếu resource? |
| sync_records_extra_total{provider,type} | Projection còn resource không thấy ở nguồn? |
| sync_stale_updates_rejected_total{provider,type} | Bao nhiêu update cũ bị chặn? |
| sync_tombstones_total{provider,type} | Bao nhiêu deletion đã xác minh? |
| sync_checkpoint_age_seconds{provider,feed} | Checkpoint cũ bao lâu? |
| sync_projection_freshness_seconds{provider,type} | Dữ liệu portal cũ bao lâu? |
| sync_catchup_duration_seconds{provider} | Phục hồi backlog mất bao lâu? |
| sync_partial_scopes_total{provider,reason} | Scope nào chưa xác minh? |

Labels phải có cardinality thấp; không đưa raw cursor, resource UID, tenant ID hoặc event ID vào metric labels. Audit/log/trace có kiểm soát lưu scan generation, cursor hash, aggregate ID, source revision, provider request ID, received/observed timestamps, sync outcome và lý do quarantine.

## 30. Runbook: webhook bị mất hoặc subscription ngừng hoạt động

1. Xác định provider, integration/account, event types và khoảng thời gian nghi bị mất.
2. Kiểm subscription status, expiration, endpoint, secret/certificate và provider delivery history.
3. Kiểm ingress health, signature failures, 4xx/5xx, queue lag và durable inbox commit.
4. Kiểm provider có change feed, audit log hoặc API liệt kê changes sau checkpoint không.
5. Nếu cursor còn hiệu lực, chạy incremental catch-up từ cursor đã commit.
6. Nếu cursor hết hạn/không có feed, mở full reconciliation generation.
7. Giới hạn concurrency/rate để không vượt quota và không ảnh hưởng foreground.
8. Upsert theo immutable ID/revision; xử lý tombstone và owner mapping.
9. Verify missing candidates qua targeted GET hoặc scan tiếp theo trước khi xóa.
10. Cập nhật lastVerifiedAt, completeness và sync status; alert nếu scope còn UNKNOWN/PARTIAL.
11. Sửa subscription/secret/endpoint và theo dõi delivery health sau phục hồi.
12. Ghi recovery duration, số records repaired và root cause.

## 31. Runbook: event trễ hoặc state bị ghi lùi

1. Lấy aggregate ID, event ID, source revision/sequence, occurredAt, receivedAt và appliedAt.
2. Kiểm provider contract: revision có thứ tự trong scope này không, có reset hoặc filter không?
3. So revision event với projection revision và authoritative GET.
4. Kiểm attempt/generation/UID để tránh nhầm resource cũ với resource mới.
5. Nếu event stale, ghi audit và không áp state regression.
6. Nếu event có thể phản ánh side effect chưa xác minh, đọc authoritative state.
7. Nếu thiếu sequence/cursor, chạy targeted refresh hoặc incremental feed.
8. Kiểm worker partition/lease và optimistic concurrency conflicts.
9. Reconcile aggregate sau khi xử lý; công bố trạng thái PARTIAL/STALE nếu chưa đủ evidence.
10. Thêm test đảo thứ tự, clock skew và concurrent worker.

## 32. Ma trận fault tests cho synchronization

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Webhook mất trong thời gian ingress outage | Change feed/full scan tìm ra thay đổi |
| Provider retry hết hạn trước khi ingress phục hồi | Reconciliation vẫn catch-up |
| Webhook đến trùng với scheduled poll | Một projection effect idempotent |
| Event revision 10 đến trước revision 8 | Revision 8 không ghi lùi state |
| Event timestamp mới nhưng revision cũ | Không dùng timestamp để override revision |
| Cursor commit trước projection | Test phải fail; transaction ngăn mất records |
| Crash sau projection commit trước cursor commit | Replay an toàn, không regression |
| Cursor hết hạn | Mở generation resync, không loop token cũ |
| Snapshot và feed có thay đổi giao nhau | Bootstrap cursor không bỏ sót change |
| Full scan bị 403 một scope | Scope UNKNOWN/PARTIAL, không xóa resource |
| Resource không xuất hiện ở một page | Không kết luận deleted |
| Explicit tombstone đến rồi event create cũ đến | Không resurrect resource cũ |
| Resource cùng tên nhưng UID mới | Nhận diện resource mới |
| Provider trả 429 trong catch-up | Honor Retry-After, backpressure |
| Poison event trong feed | Quarantine có gap marker/re-drive |
| Worker lease hết hạn và worker cũ tiếp tục | Fencing/CAS chặn stale commit |
| Webhook subscription bị disable | Health monitor phát hiện và cảnh báo |
| IDP update tạo webhook quay lại | Correlation/desired state ngăn feedback loop |
| Multi-tenant full scan đồng thời | Fairness và global quota được giữ |
| Provider API outage trong reconciliation | Không đánh dấu complete/deleted |

## 33. Bài tập tình huống

### Bài 1 — Ingress outage

Webhook repository rename bị mất vì endpoint lỗi 30 phút và provider chỉ retry 10 phút. IDP phục hồi bằng cách nào?

**Gợi ý:** kiểm subscription, dùng change feed từ cursor đã commit; nếu không có thì full inventory reconciliation và authoritative GET. Không giả định provider còn retry.

### Bài 2 — State regression

SUCCEEDED revision 10 đã được áp dụng; RUNNING revision 8 đến sau. Consumer làm gì?

**Gợi ý:** revision guard/state machine từ chối update cũ, ghi audit stale; có thể đọc authoritative state để xác minh.

### Bài 3 — Timestamp mâu thuẫn

Event đến sau có occurredAt lớn hơn nhưng source revision thấp hơn. Chọn tín hiệu nào?

**Gợi ý:** source revision có semantics đáng tin thắng timestamp. Timestamp chủ yếu đo latency; kiểm authority và aggregate scope.

### Bài 4 — Cursor hết hạn

Feed cursor hết hạn sau 7 ngày outage, checkpoint dừng ở page cũ. Phục hồi?

**Gợi ý:** đánh dấu generation cũ incomplete, mở snapshot/full resync mới, dedup theo UID/revision và reconciliation trước khi công bố caught up.

### Bài 5 — Resource biến mất khỏi scan

Repository không có trong scan nhưng một organization trả 403. Có xóa khỏi catalog không?

**Gợi ý:** không. Scope không đọc được là UNKNOWN/PARTIAL, không phải absence/deletion. Khôi phục quyền và scan lại.

### Bài 6 — Snapshot race

Một repository được tạo sau khi snapshot bắt đầu nhưng trước khi snapshot hoàn tất. Cách tránh bỏ sót?

**Gợi ý:** snapshot cursor C0 rồi replay change feed từ C0; nếu không có, overlap window + second pass + full reconciliation và công bố best-effort.

### Bài 7 — Delete rồi recreate cùng tên

Resource cũ UID A bị xóa; resource mới cùng tên UID B được tạo. Projection xử lý ra sao?

**Gợi ý:** tombstone UID A; tạo record mới UID B. Không dùng display name làm identity.

### Bài 8 — Webhook storm

Một repository tạo 100 events trong 20 giây, mỗi event trigger GET. Giảm tải thế nào?

**Gợi ý:** coalesce refresh theo aggregate, dirty generation, latest-state read và rate limiter; vẫn lưu inbox/audit event nếu semantics yêu cầu.

### Bài 9 — Full reconciliation chiếm quota

Background scan làm deploy foreground bị 429. Scheduler cần thay đổi gì?

**Gợi ý:** global provider budget, reserved foreground capacity, tenant fairness, scan budget và adaptive concurrency.

### Bài 10 — Feedback loop

IDP cập nhật metadata rồi provider gửi webhook phản ánh đúng mutation đó. Làm sao tránh loop mà không bỏ qua drift thật?

**Gợi ý:** correlation/causation ID, operation key, desired revision và compare desired/observed; suppress chỉ khi xác minh đúng mutation dự kiến.

## 34. Checklist triển khai sync có khả năng tự phục hồi

1. Xác định authority theo từng field/domain fact.
2. Xem webhook là notification trừ khi contract bảo đảm snapshot semantics.
3. Lưu inbox bền vững và dedup event theo scope.
4. Dùng immutable resource ID/UID và aggregate key.
5. Ưu tiên source sequence/revision/generation/ETag; không dùng receive time làm ordering.
6. Tách occurredAt, publishedAt, receivedAt, processedAt và observedAt.
7. Dùng partition/serialization/CAS/state machine theo yêu cầu ordering.
8. Có change feed/cursor hoặc polling fallback.
9. Lưu checkpoint sau khi projection records đã commit.
10. Thiết kế snapshot bootstrap không có gap với change feed.
11. Có overlap window khi provider chỉ hỗ trợ timestamp polling.
12. Chạy incremental sync và periodic full reconciliation.
13. Phân biệt IN_SYNC, STALE, CATCHING_UP, PARTIAL, UNKNOWN và DELETED.
14. Dùng tombstone để chặn stale event resurrect resource.
15. Chỉ xóa projection khi scan hoàn tất và deletion evidence đủ mạnh.
16. Coalesce webhook refresh khi chỉ cần current-state projection.
17. Có bounded retry, Retry-After, circuit breaker và backpressure.
18. Quản lý poison event, DLQ và controlled re-drive.
19. Giám sát subscription health, secret expiry và delivery history.
20. Công bố freshness/completeness SLO riêng biệt.
21. Dùng fair scheduling và global provider quota cho reconciliation.
22. Ngăn feedback loop bằng correlation và desired-state comparison.
23. Có metrics cho cursor lag, gap, stale update, partial scan và recovery time.
24. Có runbook lost webhook, cursor expiry, state regression và permission gap.
25. Test crash, reorder, replay, delete/recreate, snapshot race và provider outage.
26. Công bố rõ mức bảo đảm khi provider không có sequence/change feed/snapshot.

## Ghi nhớ

**Webhook giúp nhanh, reconciliation giúp đúng và có thể phục hồi.** Notification không phải nguồn sự thật; revision/sequence và authoritative read ngăn state regression; cursor/checkpoint cho phép catch-up; snapshot bootstrap và overlap window giảm race; tombstone bảo vệ deletion; full reconciliation phát hiện thay đổi đã mất; freshness/completeness cho developer biết mức tin cậy của catalog.

Với Internal Developer Platform, hãy **nhận webhook bền vững → đánh thức refresh theo aggregate → đọc authoritative state/change feed → áp revision có điều kiện → commit projection cùng checkpoint → catch-up khi có gap → reconcile định kỳ → xác minh deletion và công bố sync health**. Nhờ vậy Git, CI, Kubernetes, cloud và identity integrations vẫn giữ service catalog và workflow chính xác khi webhook bị mất, trễ, trùng hoặc đến sai thứ tự.
