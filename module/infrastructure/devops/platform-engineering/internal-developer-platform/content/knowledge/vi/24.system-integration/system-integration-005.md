# Xử lý phân trang, giới hạn tốc độ và lỗi tạm thời của nhà cung cấp

Một **Internal Developer Platform (IDP)** không chỉ gọi một API để tạo dịch vụ. Nó phải đồng bộ hàng nghìn repository vào service catalog, đọc trạng thái pipeline, liệt kê tài nguyên cloud, theo dõi Kubernetes và cấp database qua các provider có giới hạn riêng. Một lần gọi API có thể chỉ trả vài chục bản ghi; một đợt onboarding có thể cần hàng nghìn trang; provider có thể trả HTTP 429 vào giờ cao điểm; một lệnh tạo tài nguyên có thể timeout dù side effect đã xảy ra.

Nếu xử lý những tình huống này bằng vòng lặp gọi API không giới hạn, IDP có thể gây **retry storm**, vượt quota của tenant khác, bỏ sót bản ghi khi phân trang, tạo tài nguyên trùng sau timeout hoặc làm worker backlog tăng không kiểm soát. Một thao tác self-service tưởng đơn giản khi đó lại ảnh hưởng nhiều team và hệ thống dùng chung.

Bài thuộc chương **Tích hợp hệ thống**, mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là thiết kế IDP **như một sản phẩm nội bộ**: service catalog, template, self-service API, policy guardrails, vận hành nền tảng và đo trải nghiệm developer. Adapter phải biết đọc dữ liệu theo trang, tôn trọng rate limits, phân loại lỗi tạm thời, retry trong ngân sách và giữ tiến trình bền vững qua restart.

**Nguyên tắc chính:** pagination kiểm soát lượng dữ liệu mỗi lần đọc; rate limiting kiểm soát tốc độ và mức cạnh tranh; retry xử lý lỗi có khả năng hồi phục. Ba cơ chế phải được thiết kế cùng nhau theo **quota thực tế của provider, mức độ an toàn của thao tác và deadline của workflow**.

## 1. Vì sao pagination, rate limit và transient errors liên quan nhau?

Giả sử IDP cần đồng bộ 12.000 repository từ Git provider:
- API chỉ trả tối đa 100 repository mỗi trang.
- Provider giới hạn 600 request/phút cho một installation.
- Một số trang trả 429 khi các workflow khác cũng gọi API.
- Kết nối timeout ở trang thứ 37.
- Repository mới hoặc bị xóa trong lúc scan.
- Worker restart sau khi đọc một trang nhưng trước khi lưu checkpoint.

Nếu chỉ lặp cho đến khi hết next token, retry tức thì khi gặp lỗi và chỉ lưu kết quả cuối, hệ thống có thể:
- Gửi quá nhiều request và kéo dài outage.
- Đọc trùng hoặc bỏ sót repository do dữ liệu thay đổi giữa các trang.
- Đọc lại từ trang đầu sau restart, tiêu tốn quota.
- Lưu checkpoint trước khi ghi dữ liệu, làm mất một trang.
- Cập nhật catalog bằng snapshot không nhất quán.

| Cơ chế | Câu hỏi giải quyết | Điều không tự bảo đảm |
| --- | --- | --- |
| Pagination | Đọc tập dữ liệu lớn thành phần nhỏ thế nào? | Không tự bảo đảm snapshot nhất quán hoặc không bỏ sót |
| Rate limiting | Gửi bao nhiêu request trong một khoảng thời gian? | Không bảo đảm request thành công hoặc dữ liệu đầy đủ |
| Retry | Khi request lỗi, có nên thử lại và khi nào? | Không làm side effect trở nên idempotent |
| Checkpoint/resume | Restart ở đâu mà không mất tiến trình? | Không sửa được lỗi logic hoặc nguồn thiếu snapshot |
| Reconciliation | Có bỏ sót/đọc lệch so với nguồn thật không? | Không tự cho phép sửa/xóa tài nguyên |

Thiết kế đúng cần kiểm soát **page size, request rate, concurrency, retry budget, deadline, checkpoint và nguồn thẩm quyền** trong cùng một workflow.

## 2. Phân biệt các loại giới hạn của provider

Không phải mọi giới hạn đều là “số request mỗi phút”. Provider có thể áp dụng nhiều tầng:

| Loại giới hạn | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Per user/principal | Mỗi người dùng có quota riêng | Theo subject/credential scope |
| Per application/client | Một OAuth app có giới hạn chung | Token bucket theo client |
| Per installation/organization | Git installation hoặc organization | Bucket theo installation/org |
| Per account/project | Cloud account/project quota | Bucket và concurrency theo account |
| Per endpoint/operation | Create DB có quota khác Describe DB | Bucket theo operation class |
| Per resource | Một repository/database bị giới hạn update | Serialize hoặc per-resource lock |
| Concurrent requests | Tối đa N lệnh đang xử lý | Semaphore/bulkhead |
| Weighted quota | Query nặng tiêu nhiều điểm quota | Token cost theo request weight |
| Daily/monthly quota | Tổng mức dùng theo kỳ | Budget ledger/admission control |
| Data transfer/page cap | Giới hạn số bản ghi hoặc byte | Page size và payload cap |

Một integration có thể đồng thời chịu quota app, tenant, provider account và endpoint. Vì vậy không dùng một biến toàn cục requests/second cho tất cả.

### Phân biệt rate limit, quota và concurrency

- **Rate limit:** giới hạn số lượng hoặc trọng số request trong một cửa sổ thời gian.
- **Quota:** ngân sách tổng theo ngày/tháng, số tài nguyên hoặc mức dùng.
- **Concurrency limit:** giới hạn số request/operation đang hoạt động cùng lúc.
- **Page-size limit:** giới hạn lượng dữ liệu trong một response.
- **Deadline:** thời gian tối đa workflow được phép chờ.

Một request có thể nằm dưới rate limit nhưng vượt concurrency; một lần provision có thể nằm dưới concurrency nhưng vượt quota tài nguyên. Adapter/scheduler cần biết **loại giới hạn nào bị chạm** để trả lỗi đúng và chọn hành động phù hợp.

## 3. Pagination: đừng giả định một API trả toàn bộ tập dữ liệu

Một API list thường trả một phần dữ liệu:

~~~json
{
  "items": [
    {"id":"repo-101","name":"orders-api"},
    {"id":"repo-102","name":"billing-api"}
  ],
  "nextPageToken": "opaque-token-2"
}
~~~

Trang tiếp theo được lấy bằng token:

~~~http
GET /v1/repositories?pageSize=100&pageToken=opaque-token-2
Authorization: Bearer <token>
~~~

Response cuối có thể bỏ nextPageToken hoặc trả token rỗng theo contract của provider. Adapter phải tuân định dạng kết thúc đã document, không tự đoán dựa trên số item nếu API dùng token.

### Nguyên tắc cơ bản

1. Chỉ dùng page token/next link do provider trả; không tự tính token từ số trang nếu contract không cho phép.
2. Giữ nguyên filter, sort và scope giữa các trang.
3. Xác thực next link/host trước khi gửi credential tới URL tiếp theo.
4. Lưu checkpoint sau khi dữ liệu trang đã được ghi bền vững.
5. Xử lý response rỗng nhưng vẫn có next token nếu contract cho phép.
6. Không giả định trang cuối luôn có ít item hơn page size.
7. Giới hạn số trang, tổng bản ghi, tổng byte và deadline của scan.
8. Ghi nhận snapshot/cursor/version nếu provider hỗ trợ.
9. Chống trùng bằng stable resource ID, không dựa vào tên hiển thị.
10. Có resync/reconciliation để phát hiện dữ liệu thay đổi trong lúc scan.

## 4. Offset, page number, cursor và keyset pagination

| Kiểu | Ví dụ | Ưu điểm | Nhược điểm |
| --- | --- | --- | --- |
| Page number | page=4, size=100 | Dễ hiểu, nhảy trang được | Insert/delete có thể dịch chuyển trang |
| Offset/limit | offset=300, limit=100 | Đơn giản với dữ liệu nhỏ | Offset lớn chậm; dễ bỏ/trùng khi dataset đổi |
| Cursor/page token | pageToken=opaque | Provider điều khiển tiến trình | Không nhảy tùy ý; token có thể hết hạn |
| Keyset/seek | afterId=repo-300 | Tốt cho scan lớn theo khóa có thứ tự | Cần sort key ổn định và unique |
| Snapshot cursor | Token gắn snapshot/revision | Có thể đọc tập nhất quán | Cần provider hỗ trợ và có TTL |

### Page number và offset

Ví dụ trang đầu lấy 100 records theo createdAt giảm dần. Trong lúc scan, một record mới được chèn lên đầu. Trang hai tiếp tục dùng offset 100, nên một record cũ có thể bị lặp; hoặc khi có record bị xóa, một record có thể bị bỏ qua.

Offset phù hợp với tập dữ liệu nhỏ/ít thay đổi, hoặc API đảm bảo snapshot semantics. Với catalog sync quy mô lớn, cần kiểm provider có cursor/snapshot hay không.

### Cursor/page token

Cursor thường là opaque token: client không giải mã, chỉnh sửa hoặc tự tăng. Token có thể ràng buộc:
- Filter/sort hiện tại.
- Tenant/account/project.
- Snapshot revision.
- Page size.
- Thời hạn token.

Không tái sử dụng token cho query khác hoặc credential scope khác. Nếu provider trả INVALID_PAGE_TOKEN hoặc cursor expired, làm theo contract: restart scan từ snapshot mới hoặc dùng checkpoint khác; không thử token ngẫu nhiên.

### Keyset pagination

Nếu API hỗ trợ updatedAt và id làm thứ tự ổn định, truy vấn tiếp theo có thể dùng cặp khóa gồm updatedAt và id. Khóa phụ id giúp phân biệt nhiều bản ghi cùng timestamp. Nhưng nếu record có thể đổi updatedAt trong lúc scan, cần snapshot hoặc overlap window để không bỏ sót.

## 5. Pagination khi dữ liệu nguồn thay đổi trong lúc đọc

Một vòng list nhiều trang không nhất thiết là snapshot tại một thời điểm. Ví dụ:
- Trang 1 đọc repository A/B/C.
- Một repository D mới được tạo.
- Repository B bị xóa.
- Repository C được chuyển owner.
- Trang 2 tiếp tục đọc tập dữ liệu đã thay đổi.

Kết quả có thể thiếu, lặp hoặc kết hợp giá trị từ nhiều thời điểm.

| Mức bảo đảm | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Snapshot consistent | Mọi trang thuộc cùng snapshot/revision | Tốt nhất cho full inventory scan |
| Cursor consistent nhưng eventual | Cursor ổn định trong giới hạn provider | Ghi revision và chạy resync |
| Best-effort list | Trang phản ánh trạng thái tại thời điểm riêng | Dedup, overlap scan, reconciliation |
| Change feed | Đọc thay đổi sau checkpoint | Cập nhật incremental projection |
| No ordering guarantee | Không đảm bảo thứ tự/đầy đủ qua pages | Unique IDs và full resync |

Nếu provider có snapshotId hoặc asOfRevision, lưu cùng scan. Nếu không, dùng overlap window (đọc lại khoảng cập nhật gần đây), dedup theo resource ID/version và định kỳ full reconciliation. Không tuyên bố catalog đã đồng bộ tuyệt đối chỉ vì đã đọc hết nextPageToken.

## 6. Lưu checkpoint đúng thứ tự để resume an toàn

Giả sử trang 37 đã nhận thành công. Có hai thao tác:
1. Ghi records trang 37 vào projection/inventory.
2. Lưu nextPageToken của trang 38.

Nếu lưu checkpoint trước khi commit dữ liệu, worker restart có thể bắt đầu trang 38 và **mất toàn bộ trang 37**. Vì vậy dữ liệu trang và checkpoint cần được commit nguyên tử hoặc có cơ chế xử lý lặp an toàn.

~~~mermaid
sequenceDiagram
    participant W as Sync worker
    participant P as Provider API
    participant DB as Projection + checkpoint

    W->>DB: Read current checkpoint
    DB-->>W: pageToken-37
    W->>P: GET page 37
    P-->>W: items + nextPageToken-38
    W->>DB: Transaction: upsert items + checkpoint 38
    DB-->>W: Commit
    Note over W,DB: Crash trước commit thì đọc lại trang 37
    Note over W,DB: Crash sau commit thì tiếp tục trang 38
~~~

Một trang có thể được đọc lại sau crash; điều đó bình thường nếu upsert idempotent. Không cố đảm bảo “mỗi trang chỉ đọc đúng một lần” khi network và database không có transaction chung. Hãy thiết kế **at-least-once page processing + idempotent writes**.

### Checkpoint nên chứa gì?

- Integration/tenant/account scope.
- Filter/sort/page size và contract version.
- Cursor/next token hoặc last key.
- Snapshot ID/revision nếu có.
- Scan ID, start time và deadline.
- Số trang, số item, byte đã đọc.
- Last committed resource key/revision.
- Trạng thái scan: running, completed, expired, failed.
- Checkpoint version/lease/fencing token.
- Lỗi cuối và thời điểm retry.

Không log token nếu token chứa thông tin nhạy cảm; lưu mã hóa hoặc reference phù hợp. Không dùng checkpoint tenant A cho tenant B.

## 7. Ví dụ vòng lặp pagination có giới hạn

Pseudocode:

~~~typescript
async function syncRepositories(scope: Scope, scanId: string) {
  let checkpoint = await store.loadCheckpoint(scanId);

  while (!checkpoint.completed) {
    await limiter.acquire({
      provider: "git-main",
      account: scope.installationId,
      operation: "list-repositories",
      weight: 1,
      deadline: checkpoint.deadlineAt
    });

    const page = await adapter.listRepositories({
      scope,
      pageSize: 100,
      pageToken: checkpoint.nextPageToken
    });

    await store.transaction(async tx => {
      for (const repo of page.items) {
        await tx.upsertRepository({
          tenantId: scope.tenantId,
          providerResourceId: repo.id,
          observedRevision: repo.revision,
          value: normalize(repo)
        });
      }

      await tx.saveCheckpoint({
        scanId,
        nextPageToken: page.nextPageToken ?? null,
        completed: !page.nextPageToken,
        pagesRead: checkpoint.pagesRead + 1
      });
    });

    checkpoint = await store.loadCheckpoint(scanId);
  }
}
~~~

Đây là **mã giả**, cần thêm timeout, token validation, retry policy, cancellation, scan lease và giới hạn tổng số item/byte. Limiter cấp permit trước mỗi request; projection và checkpoint được commit cùng nhau.

### Phát hiện pagination bị kẹt

Nếu provider trả cùng nextPageToken nhiều lần, vòng lặp có thể đọc một trang mãi mãi. Lưu hash một số token gần nhất hoặc kiểm tiến độ cursor/page key; đặt max pages và deadline. Khi token lặp, dừng scan với lỗi PAGINATION_STALLED, giữ checkpoint để điều tra và không đánh dấu hoàn tất.

## 8. Page size: chọn theo provider, payload và độ ổn định

Page size lớn giảm số request nhưng tăng response payload, thời gian parse, memory, nguy cơ timeout và chi phí lặp lại khi trang lỗi. Page size nhỏ tăng số request, quota tiêu thụ, overhead HTTP và thời gian scan.

| Điều kiện | Hướng chọn |
| --- | --- |
| API cho page size cấu hình | Chọn trong min/max provider công bố |
| Response chứa payload lớn | Giảm page size hoặc dùng field projection |
| Rate limit thấp nhưng latency ổn | Có thể tăng page size trong giới hạn |
| Provider hay timeout với page lớn | Giảm page size, giới hạn payload và retry |
| Dữ liệu thay đổi liên tục | Ưu tiên cursor/snapshot hơn tăng page size |
| Scan có deadline | Ước tính pages × latency + retry budget |
| Nhiều tenant cùng sync | Giới hạn tổng page throughput và fairness |

Không gửi pageSize=100000 chỉ vì API không báo lỗi. Provider có thể âm thầm cap về 100 hoặc trả response lớn đến mức worker OOM. Ghi requested page size và effective page size nếu API trả lại.

## 9. Phân trang nhiều tầng và fan-out

Một IDP có thể list organizations, rồi repositories trong mỗi organization, rồi branches/environments cho mỗi repo. Nếu có 200 organizations × 1000 repos, fan-out có thể rất lớn.

Cần:
- Phân trang ở mỗi tầng theo contract riêng.
- Không tạo hàng nghìn workers ngay khi đọc xong organizations.
- Dùng bounded queue và worker pool.
- Có per-organization/account concurrency cap.
- Checkpoint theo từng aggregate để resume cục bộ.
- Fair scheduling để một organization lớn không chiếm hết quota.
- Đặt tổng budget theo scan: pages, items, bytes, duration.
- Khi một child scope bị 403, ghi partial result và phân loại permission issue; không coi scan đầy đủ.

### Full scan và incremental scan

| Loại scan | Dùng khi | Cách bảo đảm |
| --- | --- | --- |
| Full scan | Bootstrap, audit, recovery sau mất cursor | Snapshot nếu có, checkpoint, inventory reconciliation |
| Incremental scan | Đồng bộ thường xuyên | updatedSince/change cursor, overlap window, dedup |
| Targeted refresh | Một service/resource vừa đổi | Stable ID, xác minh owner/version |
| Repair scan | Phát hiện drift hoặc event gap | Đọc authority, sửa projection có điều kiện |

Incremental scan không thay full scan vĩnh viễn nếu change feed có retention/cursor expiry. Lên lịch full reconciliation để phát hiện record bị bỏ lỡ.

## 10. Rate limiting: tôn trọng quota provider và chia sẻ công bằng

Rate limiter kiểm soát tốc độ request. Các thuật toán phổ biến:

| Thuật toán | Đặc điểm | Đánh đổi |
| --- | --- | --- |
| Fixed window | Đếm trong từng cửa sổ | Dễ triển khai, có burst ở ranh giới |
| Sliding window | Đếm trong cửa sổ trượt | Chính xác hơn, tốn state |
| Token bucket | Nạp token theo tốc độ, burst có giới hạn | Linh hoạt, cần atomic state |
| Leaky bucket | Xử lý đều theo tốc độ | Làm phẳng burst, có thể tăng queue delay |
| Semaphore | Giới hạn request đồng thời | Không thay rate limiter |
| Weighted limiter | Request nặng tiêu nhiều token | Cần biết quota cost |

### Token bucket minh họa

Giả sử provider cho trung bình 10 request/giây, burst tối đa 20. Bucket nạp 10 token mỗi giây đến tối đa 20. Request thường tiêu 1 token; query nặng có thể tiêu 5 token nếu quota provider được tính theo điểm.

~~~text
Capacity: 20 tokens
Refill: 10 tokens/second
Normal request: 1 token
Heavy query: 5 tokens

Nếu token không đủ:
- Chờ token nếu còn deadline;
- Hoặc trả WAITING_CAPACITY để scheduler hẹn lại;
- Không bỏ qua limiter.
~~~

Đây là số minh họa, không phải quota chung của Git/cloud provider.

### Rate limit key phải phản ánh quota thật

Một key có thể gồm provider + credential/app + installation/account + endpoint class. Git list repositories và Git create repository có thể dùng chung app quota nhưng endpoint cost khác nhau. Cloud DescribeDatabase và CreateDatabase có thể có quota/concurrency khác. Dùng limiter theo **quota dimensions** provider công bố, cộng tenant fairness ở tầng IDP.

## 11. Rate limiting phân tán: nhiều worker chia sẻ cùng ngân sách

Nếu mỗi worker giữ token bucket trong RAM, 20 workers có thể mỗi worker nghĩ mình được gửi 10 req/s, tạo tổng 200 req/s trong khi quota chỉ 10. Với horizontal scaling, cần limiter phân tán hoặc scheduler trung tâm:
- Redis/DB atomic token bucket có TTL.
- Central rate-limit service.
- Partition queue theo provider/account với số worker giới hạn.
- Distributed semaphore/lease có fencing.
- Quota reservation ở database cho tác vụ có budget tổng.

Thao tác refill/trừ token cần atomic: đọc token/time, refill, trừ và ghi timestamp trong một transaction/script. Không để hai workers cùng đọc một số token rồi cùng cấp permit. Dùng server time hoặc chiến lược thời gian nhất quán, tránh phụ thuộc clock từng container.

Nếu limiter service down, hành vi phụ thuộc risk:
- Provider quota nghiêm: **fail closed/defer** để không vượt giới hạn.
- API nội bộ có thể dùng local conservative fallback nếu tổng worker cap đã được tính.
- Không tự chuyển sang unlimited khi limiter không sẵn sàng.

## 12. Fairness: tenant lớn không được chiếm quota của tenant khác

Một IDP phục vụ nhiều team. Nếu full catalog sync của team A lấy hết Git quota, team B có thể không deploy được. Cần tách:
- **Global provider budget:** bảo vệ quota tổng.
- **Per-tenant budget:** tránh tenant độc chiếm.
- **Per-operation priority:** deploy interactive có thể ưu tiên hơn inventory scan.
- **Background budget:** scan/reconcile trong phần quota được phân bổ.
- **Reserved capacity:** giữ một phần cho operation quan trọng nếu provider quota cho phép.

Scheduler có thể dùng weighted fair queueing hoặc round-robin có trọng số. Không ưu tiên vô hạn thao tác interactive; background scan cũng cần tiến triển để inventory không stale mãi.

Priority chỉ quyết định **khi nào** request được chạy, không thay đổi **có được phép** chạy hay không. Authorization, approval, resource scope và quota vẫn phải được kiểm tra.

## 13. Đọc rate-limit headers và Retry-After

Provider có thể trả:
- Retry-After: thời điểm/độ trễ trước khi thử lại.
- RateLimit-Limit, RateLimit-Remaining, RateLimit-Reset hoặc header tương đương.
- X-RateLimit-* theo quy ước riêng.
- JSON body với quota scope, policy hoặc reset window.

Không giả định mọi provider dùng cùng tên header/đơn vị. Adapter normalize về cấu trúc nội bộ:

~~~typescript
type RateLimitObservation = {
  scopeKey: string;
  limit?: number;
  remaining?: number;
  resetAt?: string;
  retryAfterSeconds?: number;
  quotaKind?: "RATE" | "CONCURRENCY" | "DAILY" | "UNKNOWN";
  sourceHeaderNames?: string[];
};
~~~

### Retry-After có thể là số giây hoặc HTTP-date

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

Hoặc:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 01 Dec 2026 10:15:00 GMT
~~~

Parser phải tuân format được hỗ trợ, tính delay không âm, giới hạn upper bound theo policy và xử lý clock skew. Nếu thời điểm retry lâu hơn deadline operation, không retry sớm hơn để “cố hoàn tất”; chuyển WAITING_CAPACITY/DEADLINE_EXCEEDED theo contract.

**Không bỏ qua Retry-After chỉ vì backoff cục bộ ngắn hơn.** Provider đang chỉ định thời gian chưa nên gửi lại; scheduler phải tôn trọng trừ khi contract có semantics cụ thể khác.

## 14. Phân loại lỗi: retryable không đồng nghĩa mọi 5xx

Error mapper cần xét **HTTP status + provider error code + operation type + khả năng side effect**.

| Tín hiệu | Có thể là | Hành động |
| --- | --- | --- |
| 400/422 | Input/schema không hợp lệ | Không retry; trả lỗi có hành động |
| 401 | Token hết hạn/credential lỗi | Refresh nếu được hỗ trợ theo policy; nếu vẫn lỗi thì dừng |
| 403 | Policy denial hoặc worker thiếu quyền | Không retry mù; phân biệt business denial với platform defect |
| 404 | Resource không tồn tại hoặc eventual consistency | Theo operation/read context; không kết luận ngay sau create |
| 409 | Conflict/version/name collision | Đọc lại và xử lý owner/version; không retry ghi vô điều kiện |
| 408 | Request timeout | Read có thể retry; write cần unknown-outcome verification |
| 425 | Too early hoặc provider-specific transient | Theo contract; không tự giả semantics |
| 429 | Rate/quota limit | Retry-After, limiter và budget |
| 500 | Provider internal error | Có thể transient; xem provider code và side effect |
| 502/503/504 | Gateway/unavailable/timeout | Bounded retry; write cần idempotency/observe |
| TLS/certificate/hostname error | Trust/configuration issue | Không retry liên tục hoặc bỏ verify |
| DNS/connect reset | Có thể transient network | Bounded retry và circuit breaker |
| Parse/schema error | Contract drift hoặc corrupt payload | Quarantine/alert, không retry vô hạn |
| Local validation error | Platform defect/input invalid | Không gọi provider hoặc retry |

Một HTTP 403 do user không có quyền Deploy production là POLICY_DENIED; 403 do worker role thiếu quyền đã được thiết kế là PLATFORM_DEFECT. Hai lỗi không nên cùng hiển thị cho developer như nhau.

### Phân loại theo thao tác

| Operation | Khi retry | Cần bảo vệ |
| --- | --- | --- |
| GET/list page | Thường không side effect | Giữ token/filter/snapshot |
| Create resource | Side effect có thể đã xảy ra | UNKNOWN_OUTCOME → observe trước |
| Update resource | Có thể ghi một phần hoặc stale | ETag/CAS, observe và compare |
| Delete resource | Có thể đã bắt đầu xóa | DELETING → verify UID/finalizer |
| Publish event | Có thể đã publish nhưng mất ACK | Stable event ID/outbox + consumer dedup |
| Rotate secret | Side effect nhạy cảm | Operation tracking; không retry mù |

## 15. Exponential backoff và jitter: giảm retry storm

Retry loop không có delay có thể làm provider đang lỗi càng quá tải. Exponential backoff tăng khoảng cách giữa các lần thử:

~~~text
delay_n = min(cap, base × 2^n)
~~~

Nhưng nếu mọi worker cùng retry sau 1, 2, 4, 8 giây, chúng có thể đồng bộ thành burst. **Jitter** thêm ngẫu nhiên để phân tán tải.

### Full jitter

~~~text
delay_n = random(0, min(cap, base × 2^n))
~~~

Ví dụ base=1s, cap=30s:
- Attempt 1: ngẫu nhiên 0–1s.
- Attempt 2: 0–2s.
- Attempt 3: 0–4s.
- Attempt 4: 0–8s.
- Các attempt tiếp theo tối đa 30s.

Đây là số minh họa; policy cần dựa trên latency, quota, Retry-After và deadline.

### Kết hợp Retry-After với backoff

Nếu provider trả Retry-After, delay không được ngắn hơn chỉ dẫn đó. Có thể thêm positive jitter sau thời điểm cho phép để tránh tất cả clients thức dậy cùng lúc:

~~~text
effectiveDelay = retryAfter + jitter(0, spread)
~~~

Nếu provider không trả header, dùng bounded exponential backoff + jitter. Không dùng jitter âm để gửi request sớm hơn Retry-After.

### Giới hạn attempts và elapsed time

Mỗi operation cần:
- maxAttempts.
- maxElapsedTime hoặc deadline.
- maxRetryBudget theo provider/account/tenant.
- perAttemptTimeout.
- Retry-After upper bound/validity policy.
- Error categories được phép retry.
- Quy tắc escalation khi hết budget.

Nếu deadline hết, job có thể chuyển DEADLINE_EXCEEDED hoặc NEEDS_ATTENTION; giữ resource/operation evidence để điều tra. Không tự xóa resource chỉ vì retry budget đã hết.

## 16. Retry budget nhiều tầng: tránh nhân attempts

Một lỗi phổ biến:
- Workflow retry 3 lần.
- Adapter retry 3 lần.
- HTTP client retry 3 lần.
- Proxy/service mesh retry 2 lần.

Tổng request có thể lên tới 54 cho một logical call. Điều này khuếch đại tải provider.

**Chọn một tầng sở hữu retry policy chính.**
- Workflow/scheduler sở hữu retry bền vững theo deadline, operation state và quota.
- Adapter chuẩn hóa lỗi, trả retryAfter, retryable, provider request ID và evidence.
- HTTP client chỉ retry rất hạn chế lỗi kết nối an toàn nếu được tính vào ngân sách chung.
- Proxy/service mesh không được retry side-effect requests ngoài tầm kiểm soát.

Ghi attemptId và providerCallCount thực tế; đừng chỉ đếm số lần workflow chạy.

Ví dụ workflow deadline 10 phút:
- Provider call timeout tối đa 5 giây.
- Tổng retry budget cho list/read là 8 attempts.
- Create chỉ gửi một logical command; retry sau timeout phải qua verify.
- Rate limiter yêu cầu chờ 60 giây thì thời gian chờ cũng tiêu thụ deadline.

Đây là ngân sách minh họa. Retry, wait-for-capacity và verify đều nằm trong cùng operation deadline.

## 17. Idempotency và unknown outcome: điều kiện retry lệnh ghi an toàn

Retry read thường dễ hơn retry write. Với create/update/delete cần trả lời:
- Provider có idempotency token không?
- Token có scope và TTL bao lâu?
- Cùng token nhưng payload khác trả lỗi gì?
- Resource có logical key ổn định và unique constraint không?
- Có API tra operation/request ID không?
- Có thể đọc resource theo owner, tenant, tag, UID và version không?

Một contract write nên phân biệt:

~~~typescript
type Submission =
  | { kind: "APPLIED"; resourceRef: ResourceRef }
  | { kind: "ACCEPTED"; providerRequestId: string }
  | { kind: "UNKNOWN_OUTCOME"; operationKey: string }
  | { kind: "REJECTED"; code: string; retryable: false };
~~~

Nếu timeout sau Create:
1. Lưu UNKNOWN_OUTCOME và operation key ổn định.
2. Tra provider operation/resource theo request ID hoặc logical key.
3. Kiểm tenant, account, owner, resource UID và effective config.
4. Nếu đã tạo đúng resource, ghi evidence.
5. Nếu chắc chắn chưa tạo và retry được theo contract, thử lại cùng key.
6. Nếu owner/resource không rõ hoặc API chưa nhất quán, tiếp tục verify hoặc chuyển manual.

**Không đổi tên rồi tạo lại để né conflict.** Có thể gây duplicate DB, tăng chi phí và tạo orphan resource.

## 18. Concurrency control: rate limit không thay semaphore

Giả sử API cho 10 requests/second nhưng mỗi request mất 30 giây. Không giới hạn concurrency có thể tạo hàng trăm request mở, chiếm socket, memory và quota outstanding.

Cần kết hợp:
- Rate limiter: request bắt đầu với tốc độ bao nhiêu.
- Semaphore: tối đa bao nhiêu request cùng chạy.
- Per-resource lock: ngăn hai mutation xung đột cùng resource.
- Per-account/tenant pool: cô lập ảnh hưởng.
- Queue: điều tiết khi chưa có permit.
- Deadline: tránh giữ task chờ mãi.

~~~mermaid
flowchart TD
    Q["Provider operation queue"] --> F["Fair scheduler"]
    F --> P{"Policy/quota valid?"}
    P -->|No| D["BLOCKED / WAITING_POLICY"]
    P -->|Yes| R{"Rate token available?"}
    R -->|No| W["WAITING_RATE"]
    R -->|Yes| C{"Concurrency permit available?"}
    C -->|No| W2["WAITING_CAPACITY"]
    C -->|Yes| CALL["Call provider"]
    CALL --> RESULT{"Outcome"}
    RESULT -->|Success| DONE["Persist result"]
    RESULT -->|429| RL["Honor Retry-After"]
    RESULT -->|Transient| RETRY["Bounded backoff"]
    RESULT -->|Unknown write| VERIFY["Verify side effect"]
    RL --> W
    RETRY --> W
    VERIFY --> DONE
~~~

Limiter permit cần được release khi request kết thúc, kể cả lỗi. Khi worker chết, lease/semaphore phải tự hết hạn hoặc có fencing; không để permit rò rỉ vĩnh viễn.

## 19. Circuit breaker, bulkhead và adaptive concurrency

### Circuit breaker

Circuit breaker tạm ngăn request tới provider khi lỗi vượt ngưỡng:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi vượt ngưỡng
    OPEN --> HALF_OPEN: Hết cooldown
    HALF_OPEN --> CLOSED: Probe thành công
    HALF_OPEN --> OPEN: Probe thất bại
~~~

- **Closed:** request được phép qua limiter.
- **Open:** từ chối hoặc hẹn lại ở scheduler; không tiếp tục gọi provider đang lỗi.
- **Half-open:** chỉ một số probe giới hạn để kiểm provider hồi phục chưa.

Không mở circuit chỉ vì POLICY_DENIED hoặc INVALID_INPUT; đó không phải outage. Tính lỗi theo provider/operation class, tránh để một endpoint hỏng mở circuit của mọi API nếu quota và health độc lập.

### Bulkhead

Tách pool cho Git list scan, cloud create và Kubernetes observe để một workload không chiếm hết threads/connections của nhóm khác. Tách theo provider/account hoặc operation nếu blast radius cần thiết.

### Adaptive concurrency

Có thể giảm concurrency khi latency p95/p99 tăng hoặc provider trả 429/503; tăng dần khi ổn định. Cần min/max và quota caps rõ để tránh dao động mạnh. Đây là tối ưu bổ sung; safe limits và backpressure vẫn cần tồn tại.

## 20. Partial failure và batch operations

Một trang list có 100 records; 98 upsert thành công, 2 record lỗi schema. Một batch API có thể trả một phần thành công. Không nên:
- Bỏ cả trang nếu 98 records đã commit nhưng checkpoint chưa rõ.
- Đánh dấu scan hoàn tất khi 2 records chưa xử lý.
- Retry toàn batch gây side effect trùng nếu provider không idempotent.

Cần quyết định theo contract:
- Atomic batch: tất cả thành công hoặc rollback.
- Partial batch: response nêu per-item status.
- Best-effort import: lưu success, quarantine failed records, scan không được coi fully verified.
- Dead-letter item: giữ ID, error, source revision và retry policy.

Checkpoint có thể lưu page token cùng trạng thái item lỗi trong transaction; scan có trạng thái COMPLETED_WITH_ERRORS thay vì COMPLETED. Repair job xử lý failed items theo budget. Không giả vờ full success từ lần scan đầu.

## 21. API pagination kết hợp 429 và transient retry

Một scan có thể gặp 429 ở trang 15. Retry phải giữ nguyên page token và query scope. Không quay về trang 1 trừ khi token hết hạn hoặc provider yêu cầu restart.

~~~typescript
async function fetchPageWithPolicy(scope: Scope, pageToken: string | undefined, deadline: Date) {
  let attempt = 0;
  while (true) {
    await limiter.acquire({
      provider: scope.provider,
      quotaKey: scope.quotaKey,
      operation: "list",
      weight: 1,
      deadline
    });

    try {
      return await provider.list({ scope, pageSize: 100, pageToken, timeoutMs: 5000 });
    } catch (error) {
      const normalized = classifyProviderError(error, {
        operation: "READ",
        hasSideEffect: false
      });

      if (!normalized.retryable || attempt >= 6) throw normalized;

      const delay = computeBackoff({
        attempt,
        retryAfter: normalized.retryAfter,
        baseMs: 500,
        capMs: 30000
      });

      if (Date.now() + delay >= deadline.getTime()) throw new DeadlineExceeded();

      await durableScheduler.deferCurrentStep(delay);
      attempt += 1;
    }
  }
}
~~~

Đây là pseudocode; limiter, provider client và scheduler là minh họa. Workflow production không nên ngủ lâu trong worker; lưu nextAttemptAt/nextVerifyAt bền vững. Mỗi retry giữ cùng filter, cursor và scope. Timeout và deadline phải dùng time source phù hợp.

### Khi page token hết hạn giữa lúc retry

Provider có thể trả INVALID_CURSOR hoặc 410 Gone. Cách xử lý:
1. Kiểm token có thực sự hết hạn theo contract.
2. Nếu có snapshot/change cursor, khôi phục từ snapshot/checkpoint hỗ trợ.
3. Nếu không, mở scan generation mới và full resync có kiểm soát.
4. Dedup theo stable resource ID/revision.
5. Đánh dấu scan cũ EXPIRED/INCOMPLETE; không trộn trang từ hai snapshot mà không lưu generation.
6. Giữ audit và freshness của projection.

## 22. Retry pagination khác retry side effect

| Thao tác | Khi retry | Cần bảo vệ |
| --- | --- | --- |
| GET page với cursor còn hiệu lực | Thường có thể retry | Giữ token/filter/snapshot |
| GET page với cursor expired | Không retry token vô hạn | Restart/resync có generation |
| Upsert projection theo resource ID | Có thể lặp nếu idempotent | Source revision/CAS |
| Publish page-completed event | Có thể phát trùng | Stable event ID/outbox |
| Create cloud resource | Không retry mù | Idempotency key + observe |
| Update resource | Có thể stale | ETag/resourceVersion + compare |
| Delete resource | Có thể đã bắt đầu | DELETING + verify UID/retention |

**Retryability gắn với operation semantics**, không chỉ HTTP status. Cùng HTTP 504: GET list có thể retry; Create database cần unknown-outcome verification.

## 23. Admission control: không nhận việc vượt năng lực xử lý

Nếu provider đang rate limit, IDP vẫn có thể nhận job đến mức queue tăng không kiểm soát. Admission control cần kiểm:
- Provider/account còn budget?
- Tenant còn quota hoạt động?
- Queue age/size đã vượt SLO?
- Operation deadline có khả thi?
- Capacity và concurrency permit dự kiến?
- Đây là foreground developer request hay background full scan?
- Có thể trả 429/503 hoặc 202 WAITING_CAPACITY theo contract?

**202 Accepted** chỉ hợp lý khi job đã ghi bền vững và hệ thống có kế hoạch xử lý. Nếu queue quá tải, có thể từ chối sớm bằng 429/503 kèm retry guidance thay vì nhận thêm job rồi để developer chờ vô thời hạn.

Per-worker cap phải nhân với số replicas. Ví dụ 10 workers × 5 concurrent requests = 50 outstanding. Nếu provider chỉ cho 20, local setting 5 không an toàn khi scale lên. Distributed quota/scheduler cần tính tổng theo provider/account.

## 24. Rate-limit headers và feedback loop

Khi provider trả remaining=0, resetAt hoặc quota headers, adapter có thể cập nhật limiter state nếu dữ liệu đáng tin. Nhưng:
- Header có thể áp cho app token chứ không phải account.
- Một endpoint có thể dùng chung bucket với endpoint khác.
- Header có thể thiếu hoặc sai lệch; không dựa duy nhất vào nó.
- Không cộng remaining từ nhiều responses như thể mỗi response là bucket độc lập.
- resetAt có thể là epoch, HTTP date hoặc đơn vị riêng; adapter normalize.
- Không lưu header chứa credential/dữ liệu nhạy cảm.

Feedback loop: quan sát response → normalize quota scope/reset → cập nhật limiter → scheduler giảm concurrency/hẹn task → metrics theo dõi → reconcile khi provider hồi phục.

## 25. Observability: đo pagination, quota, retry và chất lượng kết quả

| Metric | Câu hỏi |
| --- | --- |
| provider_requests_total{provider,operation,result} | Bao nhiêu request thành công/lỗi? |
| provider_request_duration_seconds{provider,operation} | Latency p95/p99 ra sao? |
| provider_rate_limited_total{provider,scope,operation} | Bucket nào bị 429? |
| provider_retry_attempts_total{provider,reason} | Retry do lỗi gì, tăng bao nhiêu? |
| provider_retry_delay_seconds{provider,reason} | Chờ retry bao lâu? |
| provider_concurrency_inflight{provider,operation} | Có bao nhiêu request đồng thời? |
| provider_circuit_state{provider,operation} | Circuit open/half-open? |
| pagination_pages_total{provider,resource_type} | Bao nhiêu trang đã đọc? |
| pagination_items_total{provider,resource_type} | Bao nhiêu record đã xử lý? |
| pagination_scan_duration_seconds{provider} | Full scan mất bao lâu? |
| pagination_checkpoint_age_seconds{provider} | Checkpoint có bị kẹt? |
| pagination_cursor_expired_total{provider} | Cursor expiry có tăng? |
| pagination_stalled_total{provider} | Token/page không tiến triển? |
| sync_records_failed_total{provider,reason} | Có bao nhiêu item bị quarantine? |
| unknown_write_outcomes_total{provider,operation} | Side effect chưa xác minh? |
| idp_time_to_verified_ready_seconds{template} | Developer chờ kết quả dùng được bao lâu? |

Metric labels phải có cardinality thấp; không đưa raw cursor, repository ID, email, operation ID hoặc resource UID vào label. Log/trace có kiểm soát có thể chứa correlation ID, page number, cursor hash, scan ID, provider request ID và quota scope đã redacted.

### Đừng chỉ đo request success rate

Một scan có thể có 99,9% request thành công nhưng bỏ sót 20% records vì offset pagination. Cần đo:
- Số item đọc so với inventory/reconciliation.
- Scan COMPLETED vs COMPLETED_WITH_ERRORS.
- Cursor expiry và restart count.
- Duplicate/owner mismatch.
- Queue age, retry amplification và time-to-ready.
- Quota background scan so với foreground operations.

## 26. Runbook: provider trả 429 kéo dài

1. Xác định provider, endpoint, quota scope (app/account/tenant/installation) và thời điểm bắt đầu.
2. Đọc Retry-After/rate-limit headers và error body; không giả định một bucket toàn cục.
3. Kiểm request rate, concurrency, page size, SDK retries và service mesh retries để tìm amplification.
4. Giảm concurrency/admission cho scope bị ảnh hưởng; giữ capacity cần thiết theo priority/fairness.
5. Hẹn job bằng durable nextAttemptAt; không giữ worker ngủ hàng phút.
6. Tách read/list khỏi create/delete; ưu tiên read-only verification nếu cần biết side effect.
7. Theo dõi queue age, deadline, reset window và tenant fairness.
8. Khi provider hồi phục, mở circuit bằng half-open probes; tăng tải từ từ.
9. Reconcile scan dở, cursor expired và operation unknown outcome.
10. Ghi root cause: quota mapping sai, page size quá lớn, burst fan-out hay retry storm; cập nhật budget/tests.

Không đổi token/credential liên tục để “né” rate limit; điều đó có thể vi phạm quota app/account và làm sự cố khó điều tra.

## 27. Runbook: pagination scan bị kẹt hoặc thiếu bản ghi

1. Xác định scan ID, provider scope, filter/sort, page size, cursor hash và checkpoint revision.
2. Kiểm page token lặp, hết hạn hay gắn với filter/scope khác.
3. Xác minh checkpoint được commit cùng dữ liệu page; kiểm số records/page và transaction failures.
4. So resource IDs/revisions trong projection với nguồn có thẩm quyền/inventory.
5. Nếu snapshot/cursor còn hợp lệ, resume đúng checkpoint.
6. Nếu token expired, tạo scan generation mới; không nối trang cũ với snapshot mới mà không đánh dấu.
7. Dedup/upsert bằng provider resource ID + source revision; không dedup chỉ bằng display name.
8. Quarantine records có owner/tenant ambiguity; không tự gán team.
9. Khi full scan xong, chạy reconciliation tìm missing/extra resources.
10. Công bố lastVerifiedAt, scan generation và trạng thái partial/complete cho consumer.

Một scan COMPLETED_WITH_ERRORS không nên hiển thị như “catalog đã đồng bộ hoàn toàn”.

## 28. Bài tập tình huống

### Bài 1 — Offset pagination bị bỏ sót

API trả 100 records mỗi trang bằng offset. Trong lúc đọc trang 1 và trang 2, một record ở đầu danh sách bị xóa. Điều gì có thể xảy ra?

**Gợi ý:** offset dịch chuyển, một record có thể lặp hoặc bỏ. Ưu tiên cursor/snapshot hoặc keyset; nếu không có, dedup theo ID, overlap window và periodic full reconciliation.

### Bài 2 — 429 sau trang thứ 15

Scan đã đọc 14 trang, trang 15 trả 429 với Retry-After 45 giây. Worker làm gì?

**Gợi ý:** giữ nguyên page token/filter/scope, hẹn lại ít nhất 45 giây trong deadline, qua limiter và retry budget. Không quay trang đầu hoặc bỏ qua Retry-After.

### Bài 3 — Worker chết sau khi lưu checkpoint

Worker nhận trang 37, ghi checkpoint trang 38 trước khi upsert records rồi crash. Hệ quả?

**Gợi ý:** trang 37 có thể mất. Commit page data và checkpoint trong cùng transaction, hoặc idempotent replay từ checkpoint trước.

### Bài 4 — 20 workers có local limiter

Mỗi worker được cấu hình 10 req/s, provider quota 50 req/s. Scale lên 20 workers có thể xảy ra gì?

**Gợi ý:** tổng tiềm năng 200 req/s. Cần distributed limiter/scheduler chung, quota key đúng scope và concurrency cap.

### Bài 5 — POST Create timeout, provider trả 504

Có được retry CreateDatabase ngay với tên khác?

**Gợi ý:** không. Giữ UNKNOWN_OUTCOME, tra request ID/stable resource key, kiểm owner/account/UID trước retry.

### Bài 6 — 403 khi list repositories

Một organization trả 403 nhưng các organization khác vẫn truy cập được. Có nên fail toàn scan?

**Gợi ý:** phụ thuộc completeness contract. Có thể ghi partial scan, quarantine scope 403 và báo rõ; không đánh dấu complete. Phân biệt user permission với adapter configuration defect.

### Bài 7 — Cursor hết hạn sau 10 giờ

Provider trả INVALID_PAGE_TOKEN; checkpoint ở trang 800. Phục hồi ra sao?

**Gợi ý:** kiểm snapshot/change cursor và provider semantics. Nếu hết hạn, mở scan generation mới/full resync; dedup theo ID/revision và đánh dấu scan cũ incomplete.

### Bài 8 — Retry tầng chồng tầng

Workflow retry 3, adapter retry 3, SDK retry 4. Tối đa bao nhiêu provider requests trong trường hợp mọi retry xảy ra?

**Gợi ý:** 36 (3 × 3 × 4). Chọn retry owner chính, kiểm SDK/proxy retries và ghi provider call count.

### Bài 9 — Circuit breaker mở vì 403

Circuit breaker tính mọi 4xx là provider failure nên mở circuit khi nhiều user bị policy deny.

**Gợi ý:** business errors khác dependency health. 403 policy denial không nên mở circuit; chỉ tính lỗi provider/network phù hợp.

### Bài 10 — Background scan chiếm hết quota

Full inventory scan dùng hết Git API quota khiến developer không tạo repository được.

**Gợi ý:** global budget, reserved foreground capacity, tenant fairness, background concurrency cap, adaptive scan và priority không vượt policy.

## 29. Checklist triển khai adapter chịu được pagination và provider failures

1. Xác định quota dimensions: app, installation, account, endpoint, tenant, operation và concurrency.
2. Chọn pagination strategy theo contract: offset, cursor, keyset, snapshot hoặc change feed.
3. Giữ filter/sort/scope ổn định giữa các trang.
4. Giới hạn page size, total pages, records, bytes và scan deadline.
5. Xử lý snapshot/revision, cursor expiry, duplicate và records thay đổi giữa scan.
6. Commit page data và checkpoint nguyên tử hoặc dùng idempotent replay.
7. Phát hiện cursor lặp/stalled và scan incomplete.
8. Có full scan, incremental scan, targeted refresh và repair scan với mục tiêu riêng.
9. Dùng distributed rate limiter nếu nhiều workers chia sẻ quota.
10. Kết hợp rate token bucket và concurrency semaphore; một cái không thay cái kia.
11. Chia ngân sách global/provider/account/tenant và giữ fairness cho foreground.
12. Parse Retry-After và rate headers theo semantics từng provider.
13. Phân loại lỗi theo status, provider code, read/write semantics và side-effect ambiguity.
14. Exponential backoff có jitter, cap, max attempts, elapsed-time budget và deadline.
15. Chọn một tầng sở hữu retry chính; tính SDK/proxy retries vào ngân sách.
16. Với write timeout, UNKNOWN_OUTCOME → observe trước retry.
17. Dùng stable idempotency key, resource UID, owner và expected version.
18. Áp circuit breaker, bulkhead, backpressure và admission control.
19. Durable scheduler lưu nextAttemptAt/nextVerifyAt; không ngủ lâu trong worker.
20. Partial failures phải được ghi rõ; scan lỗi một phần không được đánh dấu complete.
21. Metrics gồm request, 429, retry delay, concurrency, page progress, cursor expiry, checkpoint age và time-to-ready.
22. Runbook biết resume scan, xử lý 429 và đối soát unknown outcome.
23. Kiểm thử crash/restart, token expiry, offset shift, 429, 503, 403, 504, duplicate và concurrency.
24. Công bố freshness và completeness cho portal/catalog consumers.

## Ghi nhớ

**Pagination, rate limiting và retry là một hệ thống kiểm soát tải và độ tin cậy chung.** Pagination chia tập dữ liệu lớn thành phần có thể xử lý; rate limiter và concurrency control bảo vệ provider/quota cũng như tenant khác; retry có phân loại, backoff, jitter và deadline giúp vượt lỗi tạm thời mà không tạo bão request. Checkpoint bền vững, idempotency và reconciliation bảo đảm tiến trình tiếp tục mà không mất dữ liệu hoặc nhân side effect.

Với Internal Developer Platform, hãy **đọc theo cursor/snapshot phù hợp → commit dữ liệu và checkpoint an toàn → xin permit theo quota/concurrency → phân loại lỗi theo ngữ nghĩa read/write → retry có ngân sách → xác minh side effect không rõ → reconcile inventory và công bố độ mới**. Khi các cơ chế phối hợp, service catalog và golden paths vẫn hoạt động ổn định ngay cả khi Git, CI, Kubernetes hoặc cloud provider chậm, giới hạn tốc độ hay tạm thời không sẵn sàng.
