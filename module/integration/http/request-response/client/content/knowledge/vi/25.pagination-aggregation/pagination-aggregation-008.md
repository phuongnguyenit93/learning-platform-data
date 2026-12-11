# Lưu checkpoint để tiếp tục tác vụ dài sau lỗi

## 1. Tình huống: đồng bộ 10 triệu bản ghi nhưng tiến trình chết ở trang 4.807

Một dịch vụ tích hợp lấy danh sách giao dịch từ đối tác qua HTTP API phân trang, biến đổi dữ liệu và lưu vào cơ sở dữ liệu nội bộ. Mỗi trang có 500 giao dịch; toàn bộ tác vụ có thể chạy hàng giờ. Sau khi xử lý xong trang 4.807, container bị kill do deployment hoặc node hết tài nguyên. Khi chạy lại, ứng dụng nên làm gì?

- **Bắt đầu lại từ trang 1:** mất thời gian, lãng phí quota, tăng nguy cơ trùng dữ liệu.
- **Bắt đầu từ trang 4.808 dựa vào bộ đếm trong RAM:** không khả thi vì RAM đã mất; còn có thể bỏ sót nếu dữ liệu trang 4.807 chưa thực sự commit.
- **Đọc checkpoint đã ghi bền vững:** tiếp tục tại vị trí an toàn cuối cùng, chấp nhận phát lại một phần nhỏ khi cần và có cơ chế idempotency ở nơi ghi.

**Checkpoint** là trạng thái tiến độ được lưu **bền vững**, đủ để khởi động lại một tác vụ dài sau timeout, exception, restart process, mất máy hoặc failover sang pod khác, mà vẫn bảo toàn hợp đồng nhất quán và không bỏ sót dữ liệu.

Bài học thuộc chương **Phân trang và tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi module là thiết kế HTTP client tin cậy: URI, header, phương thức, response, xác thực, timeout, retry, kết nối, quan sát và kiểm thử mạng bất thường. Trọng tâm ở đây không phải cách dựng giao diện phân trang, mà là **thiết kế checkpoint để tiếp tục đồng bộ/tổng hợp nhiều trang HTTP sau lỗi**, gồm sự khác biệt giữa cursor/offset/keyset, thứ tự commit, idempotency, resume, giới hạn mạng và kiểm thử sự cố.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **vị trí request tiếp theo**, **trang đang xử lý**, **watermark**, **snapshot** và **checkpoint đã commit**.
2. Chọn checkpoint hợp lý cho **offset/page**, **opaque cursor/continuation token**, **keyset** và **incremental time windows**.
3. Giải thích vì sao lưu checkpoint **trước** dữ liệu sẽ làm mất bản ghi; lưu **sau** dữ liệu có thể tạo replay, cần idempotent sink.
4. Thiết kế transaction để ghi kết quả và advance checkpoint **atomic** khi cùng một database.
5. Xử lý external sinks bằng idempotency key, transactional outbox, reconciliation hoặc per-item ledger.
6. Quản lý token hết hạn, dataset thay đổi khi đang quét, snapshot consistency, pagination loops và phần cuối tác vụ.
7. Cài HTTP paging loop bằng Java 17, Spring RestClient/WebClient, gắn timeout, retry, cancellation và observability.
8. Tổ chức lease/fencing token để tránh hai workers đồng thời ghi cùng checkpoint.
9. Thiết kế bài test kill/restart đúng thời điểm, kiểm **không mất dữ liệu**, duplicate bound và kết quả cuối.
10. Phân biệt checkpoint của application với `ExecutionContext`/`JobRepository` trong Spring Batch.

**Phạm vi phiên bản:** Java 17, Spring Framework 6.x/Boot 3.x, Spring Batch 5.x/6.x tùy dự án, PostgreSQL với các ví dụ SQL, Project Reactor 3.x. Mã minh họa có DTO, repository và adapter do ứng dụng tự định nghĩa; chỉ xem là chương trình hoàn chỉnh sau khi đã tích hợp database/schema, timeouts, dependencies và integration tests. Những host `example.invalid` là địa chỉ ví dụ.

## 2. Checkpoint khác progress log và HTTP cursor ở đâu?

Các giá trị thường bị gọi chung là “checkpoint” nhưng có ý nghĩa khác:

| Thuật ngữ | Ý nghĩa | Có bền vững mặc định? |
|---|---|---|
| **Current page request** | Lời gọi đang xử lý, ví dụ `cursor=abc` | Không |
| **Response next cursor** | Giá trị để fetch trang *sau* trang vừa nhận | Không, thường chỉ nằm trong response |
| **Last processed item** | Item cuối đã được code duyệt qua trong RAM | Không bảo đảm đã commit |
| **Committed checkpoint** | Vị trí tiếp tục đã được durable-store xác nhận | **Có**, theo thiết kế |
| **Watermark** | Mốc dữ liệu đã được đồng bộ, ví dụ `updatedAt + id` | Chỉ khi được commit |
| **Snapshot identifier** | Định danh tập dữ liệu cố định/consistent view của upstream | Phụ thuộc API |
| **Lease/fencing token** | Quyền sở hữu phiên chạy checkpoint | Phải nằm trong coordination store |
| **Progress metric** | “Đã tải 76%” hoặc “4.807/20.000 trang” | Không là nguồn chân lý resume |
| **Job status** | NEW/RUNNING/FAILED/DONE/CANCELLED | Cần lưu nếu ảnh hưởng resume |

**Nguyên tắc:** một dòng log `processed page=4807` không chứng minh trang đó đã ghi bền vững. Khi restart, chỉ dùng **committed checkpoint**, không dựa vào logs/metrics hay biến Java `lastCursor` trong memory.

### 2.1. Một checkpoint không chỉ có số trang

Một resume point an toàn có thể gồm:

```json
{
  "jobId": "sync-2026-12-11-001",
  "tenant": "tenant-A",
  "source": "partner-orders",
  "queryFingerprint": "sha256:...",
  "pagingMode": "CURSOR",
  "nextCursor": "opaque-next-token",
  "snapshotId": "snapshot-7",
  "pageSize": 500,
  "committedPages": 4807,
  "committedItems": 2403500,
  "checkpointVersion": 4807,
  "status": "RUNNING"
}
```

Đây là **sơ đồ ví dụ**, không phải schema bắt buộc. Giá trị `nextCursor` có thể là chuỗi nhạy cảm hoặc token có thời hạn; tránh đưa vào log/URL không cần thiết. `queryFingerprint` dùng để ngăn resume với **bộ filter/sort/page size/API version khác**. `snapshotId` chỉ có ý nghĩa nếu upstream API thực sự cấp snapshot.

### 2.2. Checkpoint là cam kết về công việc đã hoàn tất

Ý nghĩa của checkpoint `C_n` nên được định nghĩa rõ:

> “Tất cả dữ liệu thuộc phạm vi đã đi qua trước `C_n` đã được xử lý và lưu bền vững theo policy, hoặc được ghi vào một outbox/ledger bền vững có khả năng hoàn tất sau restart.”

Không định nghĩa `C_n` là “network request gần nhất đã trả 200” vì HTTP 200 không chứng minh downstream database/external sink đã commit.

## 3. Hai bất biến cơ bản: không bỏ sót và chịu được replay

### Bất biến A — không tiến trước dữ liệu

Nếu checkpoint chỉ sang trang tiếp theo, mọi side effects bắt buộc của trang trước đó phải **durable** hoặc đã được đưa vào hệ thống xử lý bền vững theo contract.

### Bất biến B — trang được phát lại phải an toàn

Nếu process crash sau khi side effect đã commit nhưng trước khi checkpoint kịp ghi, trang vừa xử lý có thể bị fetch/ghi lại. Nơi nhận dữ liệu phải hỗ trợ **idempotent upsert, unique key, dedup ledger, idempotency key hoặc reconciliation** theo nghiệp vụ.

```mermaid
sequenceDiagram
    participant W as Worker
    participant API as Partner HTTP API
    participant DB as Data + checkpoint DB
    W->>DB: Load committed checkpoint C0
    DB-->>W: Next cursor = C0
    W->>API: GET page(cursor=C0)
    API-->>W: Items P1 + next C1
    W->>DB: BEGIN; upsert P1; save C1; COMMIT
    DB-->>W: Committed P1 + C1
    Note over W: Process dies after COMMIT
    W->>DB: Restart, load checkpoint
    DB-->>W: Next cursor = C1
    W->>API: GET page(cursor=C1)
```

Một transaction chung giữ **dữ liệu và checkpoint** là biện pháp mạnh khi cả hai nằm trong cùng database. Nếu sink nằm ở hệ thống ngoài, không thể tự tạo atomicity giữa HTTP side effect và DB checkpoint bằng một câu lệnh `@Transactional`.

### 3.1. Đích đến là “effectively once”, không phải HTTP request exactly once

Một GET phân trang có thể bị thực hiện lại nhiều lần vì timeout/restart. Mục tiêu thường là:

- **At-least-once page fetch/processing:** có thể replay.
- **Exactly-once *durable effects*** khi sink là DB và có atomic transaction/unique constraints phù hợp.
- **Effectively-once business result** khi external sink có idempotency/reconciliation.

Không hứa “exactly one network request” trong thế giới có timeout và response bị mất. Một upstream API GET 200 có thể hoàn tất nhưng client chưa nhận được bytes; retry sẽ phát GET mới.

## 4. Tại sao thứ tự lưu checkpoint quyết định mất dữ liệu hay duplicate?

Giả sử checkpoint cũ là `C0`, response trang P1 trả `next=C1`.

| Thứ tự | Crash point | Điều xảy ra sau restart |
|---|---|---|
| **Checkpoint C1 trước, rồi ghi P1** | Crash sau C1, trước ghi P1 | **MẤT P1**: restart fetch C1, bỏ qua P1 |
| **Ghi P1 trước, rồi checkpoint C1** | Crash sau P1, trước C1 | **PHÁT LẠI P1**: an toàn nếu sink idempotent |
| **Ghi P1 + C1 trong một DB transaction** | Crash trước COMMIT | Cả P1 và C1 rollback → fetch lại P1 |
| **Ghi P1 + C1 trong một DB transaction** | Crash sau COMMIT | Cả P1 và C1 durable → bắt đầu tại C1 |
| **Ghi P1 ra external API, checkpoint C1 ở DB** | Crash giữa hai commits | Outcome bất định → cần external idempotency/ledger |
| **Checkpoint C1 rồi mới ghi async futures của P1** | Worker mất trước futures complete | **MẤT ITEMS** dù logs ghi page complete |

### 4.1. Crash giữa “DB commit thành công” và “nhận ACK COMMIT”

DB có thể đã commit transaction, nhưng JDBC client/worker mất kết nối trước khi nhận kết quả. Caller thấy exception nhưng **không biết transaction đã commit hay chưa**. Sau restart, đọc lại durable checkpoint và unique sink entries từ DB, không ép ghi “FAILED” dựa vào một exception rồi rollback logic ngầm.

### 4.2. Batch checkpoint cũng có thể không atomic với business sink

Nếu framework lưu `ExecutionContext` vào một DataSource khác với dữ liệu nghiệp vụ, hoặc transaction propagation không tương thích, không có đảm bảo atomicity dù cả hai đều là SQL. Cần phân tích transaction manager và **điểm commit thực**, không suy từ annotation.

## 5. Vòng đời checkpoint và state machine

Một state machine khả thi:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNING: acquire lease
    RUNNING --> PAUSING: graceful shutdown / deadline
    PAUSING --> PAUSED: finish current transaction
    RUNNING --> RETRY_WAIT: transient HTTP error
    RETRY_WAIT --> RUNNING: backoff + lease valid
    RUNNING --> FAILED: permanent error / retry exhausted
    RUNNING --> DONE: final page data + checkpoint commit
    RUNNING --> CANCELLED: operator cancels
    PAUSED --> RUNNING: resume after acquire
    FAILED --> RUNNING: operator resume / recoverable
    CANCELLED --> [*]
    DONE --> [*]
```

**Trạng thái và checkpoint phải nhất quán.** Ví dụ đánh dấu DONE chỉ sau khi **toàn bộ trang cuối** đã commit và việc tổng hợp/finalization quan trọng hoàn tất theo contract. Nếu cần post-processing sau last page, có thể dùng `FETCH_DONE` → `FINALIZING` → `DONE`, mỗi pha có checkpoint riêng.

### 5.1. RUNNING không chứng minh worker còn sống

Pod có thể mất điện và row vẫn `RUNNING`. Vì thế state machine cần:

- `lease_owner`, `lease_expires_at`, `fence_token`.
- Heartbeat/renewal có thời hạn.
- Recovery sau lease expiration.
- Conditional updates để ngăn worker cũ tiếp tục commit sau khi worker mới chiếm quyền.

Không đơn giản thấy `RUNNING` rồi từ chối resume mãi mãi; cũng không thấy lease hết hạn là cho hai workers cùng ghi.

### 5.2. Graceful pause khác hard crash

Graceful shutdown có thể dừng **sau một trang**, commit checkpoint rồi release lease. Hard crash không chạy cleanup callbacks; tính an toàn phải đến từ **durable state và transaction**, không chỉ `finally`/`@PreDestroy`.

## 6. Chọn checkpoint theo kiểu phân trang

| Kiểu API | Ví dụ request | Checkpoint thích hợp | Rủi ro chính |
|---|---|---|---|
| Page number | `?page=481&pageSize=500` | Trang **tiếp theo chưa commit** | Inserts/deletes làm dịch trang |
| Offset/limit | `?offset=2403500&limit=500` | Offset tiếp theo | Drift; page count không đồng nghĩa records count |
| Cursor/continuation token | `?cursor=eyJ...` | **Opaque next token** sau page commit | Token expire/đổi query/snapshot |
| Keyset/seek | `?afterId=order-4807` | Last committed **sort key + tie-breaker** | Mutable sort key, ordering/incomplete composite key |
| Updated-at incremental | `?updatedAfter=...` | Watermark thời gian + ID + overlap/snapshot upper bound | Same-timestamp ties, late updates, deletes |
| Server snapshot/export | `?snapshotId=...&cursor=...` | Snapshot ID + cursor + TTL | Snapshot hết hạn, resource retention |
| Hypermedia next link | `Link: <...>; rel="next"` | Validated next URI/opaque token | Redirect/SSRF, signed link expiry |
| Streaming events | SSE/Kafka-like sequence | Event ID/offset sau durable sink ack | Retention/gaps; không luôn là HTTP page |

**Không chuyển** một `nextCursor` opaque thành một số trang hoặc giải mã token để tự suy offset. Nó là **giá trị do API cấp**, có thể phụ thuộc filter, sort, tenant, snapshot và session.

### 6.1. “Page tiếp theo” khác “page vừa xử lý”

Nếu API bắt đầu `page=0` và bạn vừa commit trang 9, checkpoint là **request page=10**, không phải 9. Định nghĩa convention từ đầu: `nextPageIndex` là index để fetch trong lần chạy tiếp, tránh lỗi off-by-one khi restart.

### 6.2. Snapshot ID là phần của resume point

Một cursor chỉ hợp lệ **trong snapshot A** không thể dùng với snapshot B. Khi restart, giữ `snapshotId` tương ứng và tuân thủ TTL; nếu snapshot không còn tồn tại, có thể cần tạo một run mới từ mốc last durable business record, không “đẩy” cursor cũ sang snapshot mới.

## 7. Offset/page checkpoint: đơn giản nhưng dễ sai khi dữ liệu thay đổi

Giả sử API sort theo `createdAt DESC`, trang kích thước 2.

```text
Lần 1, trước insert:
  Page 1: [D, C]
  Page 2: [B, A]

Sau khi xử lý Page 1 và có item E mới:
  Page 1: [E, D]
  Page 2: [C, B]
```

Worker resume `page=2` thì thấy `C` (lặp) và `B`; item A có thể bị đẩy sang page 3, hoặc một delete khác khiến record bị bỏ qua. Cùng page index **không đại diện một tập items bất biến** trên dataset đang biến đổi.

### 7.1. Khi nào offset checkpoint chấp nhận được?

- Dataset được **đóng băng** trong thời gian scan.
- Upstream API bảo đảm **snapshot consistency** với query/filter/sort.
- Batch export được materialize trước rồi page trên một dataset cố định.
- Chấp nhận duplicate/missing trong hợp đồng rất rõ và có vòng reconcile; với dữ liệu kế toán thường không phù hợp.

Chỉ dùng `page++` với data live, sort không xác định là một anti-pattern nếu yêu cầu “không bỏ sót”.

### 7.2. Đừng dựa vào số lượng items để tính offset

API có thể trả ít hơn pageSize dù còn dữ liệu, có server-side filtering hoặc partial pages. Nếu contract dùng next link/hasMore, hãy tin **hợp đồng pagination**, không suy `items.size() < pageSize` là trang cuối. Nếu contract offset bắt buộc `offset += limit`, làm đúng theo spec; nếu offset là số items đã trả, phải dùng semantics riêng của API.

### 7.3. Offset một lần chạy dài vẫn có giới hạn hiệu năng

Nhiều SQL backends phải scan/skip `OFFSET n` bản ghi trước khi trả trang tiếp, gây độ trễ tăng với n. Cursor/keyset thường tốt hơn cho scan dài, nhưng chỉ khi upstream API có ordering/consistency contract phù hợp.

## 8. Cursor/continuation token: lưu nguyên vẹn và ràng buộc với query

Một cursor API giả định:

```http
GET /v1/orders?limit=500&status=SETTLED HTTP/1.1
Host: api.partner.example.invalid
Authorization: Bearer [redacted]
```

Response:

```json
{
  "items": [
    {"id":"o-101","updatedAt":"2026-12-10T12:00:00Z"},
    {"id":"o-102","updatedAt":"2026-12-10T12:00:01Z"}
  ],
  "hasMore": true,
  "nextCursor": "opaque-token-p2",
  "snapshotId": "export-2026-12-10"
}
```

Sau khi **toàn bộ page items đã durable**, lưu:

```json
{
  "nextCursor":"opaque-token-p2",
  "snapshotId":"export-2026-12-10",
  "hasMore":true,
  "status":"RUNNING"
}
```

Khi restart, dùng token như **opaque value** cùng những query parameters/snapshot/identity ban đầu. Không tự sửa token, không decode base64 để thay record ID, không đổi pageSize tùy tiện.

### 8.1. Một trang rỗng chưa chắc là kết thúc

Một số APIs trả:

```json
{"items":[],"hasMore":true,"nextCursor":"opaque-token-p3"}
```

Đây có thể là page rỗng hợp lệ do filters hoặc cách storage scan. Nếu contract cho phép, **vẫn commit chuyển sang token mới** sau khi chấp nhận page rỗng; không dừng chỉ vì `items.isEmpty()`. Nhưng nếu token không tiến và không có items, phải detect pagination loop/hạn chế tổng pages, báo lỗi thay vì chạy vô hạn.

### 8.2. Stop condition thuộc API contract

Có APIs dùng `nextCursor == null` để báo cuối; có APIs dùng `hasMore=false`; một số dùng `nextLink` hoặc response header. Chọn đúng signal chính thức. Ví dụ nếu `hasMore=true` nhưng thiếu token khi token bắt buộc, **fail closed** thay vì đoán trang tiếp.

Đặt `DONE` trong **cùng transaction** commit page cuối; tránh trạng thái “no next token” bị hiểu như “chưa bắt đầu” khi resume. Dùng `status`/`finished` tách biệt, không dùng một giá trị `null` với hai ý nghĩa.

### 8.3. AWS S3 ListObjectsV2 là ví dụ token thực tế

AWS `ListObjectsV2` trả `IsTruncated` và `NextContinuationToken`. Token này là giá trị obfuscated, **không phải S3 object key**, và được dùng trong request `ContinuationToken` tiếp theo. General-purpose buckets trả keys theo lexicographical order, nhưng directory buckets không bảo đảm thứ tự đó; `StartAfter` không được hỗ trợ cho directory buckets.

Không áp quy tắc keyset/sort order của general-purpose S3 bucket lên mọi loại bucket. Nguồn: AWS API ListObjectsV2, https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html.

## 9. Keyset/seek checkpoint: sort key cộng tie-breaker

Khi API hỗ trợ sort theo `(updatedAt ASC, id ASC)` với cursor dạng keyset, một request có thể là:

```http
GET /v1/orders?updatedAfter=2026-12-10T12:00:00Z&afterId=o-102&limit=500
```

Điều kiện khái niệm:

```sql
WHERE
    updated_at > :last_updated_at
    OR (updated_at = :last_updated_at AND id > :last_id)
ORDER BY updated_at ASC, id ASC
LIMIT :limit
```

Checkpoint là **cặp** `(last_updated_at, last_id)` sau phần dữ liệu đã commit, không chỉ timestamp:

```json
{
  "lastUpdatedAt":"2026-12-10T12:00:00Z",
  "lastId":"o-102"
}
```

Nếu chỉ lưu timestamp, nhiều records cùng `updatedAt` có thể bị bỏ sót khi dùng `>`. Nếu chỉ lưu ID nhưng API sort theo timestamp, ID không phản ánh thứ tự.

### 9.1. Điều kiện cần để keyset an toàn

- Thứ tự tổng (`total order`), bao gồm unique tie-breaker ổn định.
- Sort keys **immutable** trong phạm vi scan hoặc có snapshot/change-log semantics rõ.
- Cùng filters/visibility/locale/tenant cho toàn run.
- API server áp đúng phép so sánh lexicographic cho key tuple.
- Time precision/timezone nhất quán; không làm tròn milliseconds thành seconds rồi bỏ records.
- Không dùng `updatedAt DESC` nhưng resume bằng điều kiện `>` của ASC.

### 9.2. Mutable updatedAt: dữ liệu có thể nhảy ngược/nhảy tới

Nếu record cũ được update trong lúc scan, `updatedAt` thay đổi. Nó có thể xuất hiện lại sau watermark hoặc rơi vào phần đã quét; một lần quét theo mutable timestamp **không bảo đảm snapshot** nếu không có protocol hỗ trợ. Dùng change feed/CDC, snapshot upper bound và vòng overlap+dedup hoặc reconcile khi cần tính đầy đủ.

## 10. Incremental sync: watermark không đơn giản là max timestamp

Một tác vụ “lấy những gì thay đổi từ lần trước” cần quan tâm **biên thời gian** và **dữ liệu đến muộn**.

Giả sử checkpoint đã commit:

```text
watermark = 2026-12-10T12:00:00.000Z
id = o-102
```

Nếu lần sau query `updatedAt > watermark`, những thay đổi có **cùng timestamp nhưng ID lớn hơn** có thể bị bỏ qua. Nếu source có indexing delay, một record có timestamp **cũ hơn watermark** mới xuất hiện trong API cũng có thể bị mất.

### 10.1. Hai chiến lược

**Keyset timestamp + ID** khi API có total ordering và source visibility đúng:

```text
(updatedAt > lastTs)
OR (updatedAt = lastTs AND id > lastId)
```

**Overlapping window + dedup** khi source eventual consistency:

```text
next scan start = committedWatermark - safetyOverlap
end = fixed upper bound recorded at run start
dedup = (sourceId, version/eventId) in durable sink
```

Độ dài overlap phải dựa trên **measured max ingestion lag/contract**, không tùy tiện 1 phút. Nếu upstream lag vượt overlap, vẫn có thể bỏ records; cần monitoring, periodic full reconciliation hoặc change feed chuyên dụng.

### 10.2. Dùng upper watermark để đóng khung run

Ở đầu một run, xác định `upperBound=T1` theo API/clock semantics được phê duyệt. Scan `[T0, T1)` thay vì query “đến bây giờ” trên mỗi page; như vậy tập dữ liệu ổn định hơn khi có dữ liệu mới. Nhưng nếu upstream không cung cấp snapshot và ordering strict, fixed time window **chưa bảo đảm** mọi late-arriving record đã hiển thị.

Lưu cả `windowStart`, `windowEnd`, timezone, inclusivity, precision và query fingerprint trong checkpoint. Khi chuyển run mới, chỉ advance global watermark khi **toàn bộ partitions/windows** cần thiết đã durable.

### 10.3. Deletes phải có chiến lược riêng

Một API list chỉ trả records hiện tồn tại không cho biết record nào đã bị xóa. Checkpoint qua tất cả pages thành công **không đồng nghĩa local cache không còn stale deleted records**. Cần tombstones/change feed, versioned snapshots hoặc reconciliation join để xử lý deletions.

## 11. Snapshot, consistency và giới hạn của lời hứa “không bỏ sót”

Có những mức consistency khác nhau:

| Đặc tính upstream | Điều checkpoint thực sự bảo đảm |
|---|---|
| Frozen export/snapshot + stable cursor | Có thể resume trong cùng tập dữ liệu cố định |
| Cursor có server snapshot nhưng TTL giới hạn | An toàn trong TTL, cần kế hoạch hết hạn |
| Keyset immutable sort + fixed upper bound | Giảm drift và có thể scan không skip trong phạm vi đã xác định |
| Cursor live không snapshot | Có thể thấy duplicates/changes trong scan |
| Offset trên danh sách live | Có nguy cơ skip/duplicate khi inserts/deletes |
| Event stream với monotonic sequence và retention | Có thể resume theo event ID nếu còn trong retention |
| API không hứa ordering hay snapshot | Không thể chỉ dựa checkpoint để bảo đảm completeness |

**Checkpoint không tạo ra consistency mà upstream không cung cấp.** Một resume algorithm tốt không thể biến API live-offset không ổn định thành snapshot chỉ bằng tăng số trang. Với yêu cầu kế toán, cần partner cung cấp snapshot export, cursor consistency contract, sequence/change feed hoặc quy trình reconcile.

### 11.1. Token hết hạn và snapshot đã bị xóa

Nếu `GET ?cursor=old` trả một lỗi dạng `410 Gone` hoặc lỗi API “cursor expired” (không phải chuẩn chung), không được:

- Tự đoán cursor tiếp theo.
- Đánh dấu DONE để “bỏ qua”.
- Khởi động từ page hiện tại dựa trên counter mà không kiểm source data.
- Reset về trang 1 rồi ghi external side effects không có idempotency.

Phương án do contract quyết định: tái tạo snapshot/run và **reconcile từ committed business watermark**, dùng overlap/dedup, hoặc **đánh dấu NEEDS_RESTART/FAILED** để operator quyết định. Token expiration không đồng nghĩa “không còn dữ liệu”.

### 11.2. Retry có thể làm lộ snapshot inconsistency

Một page request timeout rồi retry trong cùng cursor/snapshot có thể trả page data khác nếu backend dùng live listing. Nếu sink đã có một phần của lần trước, cần idempotency per-record. Nếu upstream cung cấp ETag/`snapshotId`, kiểm phù hợp trước khi commit; **ETag của một response page** không tự là snapshot toàn dataset.

## 12. Chọn đơn vị checkpoint: page, item, window hay partition?

| Đơn vị | Khi phù hợp | Chi phí | Rủi ro |
|---|---|---|---|
| **Per page** | Page 100–1000 items, ghi DB theo batch | Ít checkpoint writes | Replay tối đa một page sau crash |
| **Per item** | Side effect đắt/khó idempotent, source có record-level resume | Ghi checkpoint rất nhiều | Không dùng được nếu token chỉ advance theo page |
| **Per chunk trong page** | Page lớn, processing chia batches | Trung bình | Cần lưu current page + vị trí item/IDs |
| **Per time window** | Incremental sync theo sự kiện/cập nhật | Một checkpoint/window | Late data/tombstone |
| **Per partition/shard** | Nhiều shards độc lập có order riêng | N trạng thái | Coordinator phải aggregate completion đúng |

### 12.1. Page checkpoint thường là lựa chọn đầu tiên

Nếu 500 items mỗi page, sink dùng batch UPSERT vào DB và process có thể crash ở bất kỳ điểm nào, checkpoint **sau mỗi durable page batch** thường cân bằng giữa số lần transaction và lượng replay.

Nếu mỗi page có 100.000 items và nặng 2 GiB, không giữ toàn page trong RAM hoặc transaction quá lớn. Dùng smaller upstream page size nếu API cho phép; nếu không, cần **subpage manifest/ledger** và chỉ chuyển next cursor khi toàn page được commit.

### 12.2. Subpage resume cần đúng địa chỉ

Một `nextCursor` trả về từ response page N thường chỉ dẫn tới page N+1; nó **không thể** bắt đầu ở item thứ 421 của page N. Nếu cần phục hồi trong page, checkpoint phải lưu:

- Cursor/identifier đã dùng để **fetch current page**.
- Những item/chunk IDs đã durable, hoặc current item index gắn với snapshot stable.
- Query fingerprint/snapshot ID.
- Checksum/page signature nếu upstream guarantee stable page.
- Cách re-fetch current page và bỏ qua **chỉ** những items đã xác nhận đã xử lý.

Nếu page content có thể thay đổi, “skip 420 items theo vị trí” không an toàn; dùng item IDs+versions để idempotent dedup thay vì index đơn thuần.

## 13. Một checkpoint bền vững phải lưu những trường nào?

Đối với một HTTP crawler/synchronizer có khả năng restart, đề xuất chia dữ liệu thành bốn nhóm:

| Nhóm | Trường tiêu biểu | Mục đích |
|---|---|---|
| **Định danh tác vụ** | `jobId, tenantId, partnerId, jobType` | Không trộn trạng thái giữa các runs/users |
| **Định danh truy vấn** | `queryFingerprint, pageSize, sort, filter, API version` | Resume đúng cùng tập dữ liệu |
| **Tiến độ** | `nextCursor / nextOffset / lastKey, snapshotId, upperBound, committedPages, status` | Biết request kế tiếp an toàn |
| **Điều phối và kiểm toán** | `version, leaseOwner, leaseUntil, fencingToken, updatedAt, lastErrorClass` | Chống concurrent writers, điều tra lỗi |

### 13.1. Quyết định kiểu dữ liệu

- **Cursor:** lưu **nguyên bytes/chuỗi có ý nghĩa opaque** theo contract; không trim hoặc parse JSON tùy tiện.
- **Timestamp:** dùng UTC `Instant`/`timestamptz` kèm precision và inclusive/exclusive semantics.
- **Keyset:** lưu **đủ composite sort keys** và loại so sánh; không đơn giản chỉ `lastId`.
- **Progress counts:** phục vụ metrics/audit, không dùng làm page address nếu API có token.
- **Status:** phân biệt initial `null` cursor với finished; có cờ `has_more`/`status` tường minh.
- **Version:** dùng optimistic locking/CAS.
- **Lease + fence:** bảo vệ recovery trong cluster.
- **Query fingerprint:** bảo vệ accidental resume với filter khác.

### 13.2. Tại sao query fingerprint quan trọng?

Giả sử ngày đầu lọc `status=SETTLED` và sort `updatedAt ASC, id ASC`. Sau deploy, code thêm `country=VN` hoặc đổi page size từ 500 sang 200 nhưng vẫn nạp cursor cũ. API có thể trả:

- 400 invalid cursor;
- kết quả lệch hoặc bỏ sót theo filter mới;
- token thuộc snapshot cũ nhưng semantics đã thay đổi;
- hoặc âm thầm trả dữ liệu mà job không còn hiểu.

Fingerprint phải được tính từ một **canonical query specification được server quản lý**: partner endpoint, method, filter, sort, page size, tenant/auth scope (không lưu raw secret), API/schema version, snapshot contract và transform version khi có ảnh hưởng durable effects. **Không** tính hash từ URL string ngẫu nhiên với query order không ổn định rồi cho resume sai; không dùng hash để thay authorization.

### 13.3. Giá trị cursor có thể nhạy cảm

Một continuation token có thể chứa chữ ký, tenant binding hoặc nội dung nội bộ. Không log nguyên token, không đặt raw token vào metric tags. Nếu persistence policy yêu cầu, mã hóa cột token at rest (KMS/envelope encryption), giới hạn quyền DB và retention. Khi token bị thu hồi hoặc hết hạn, cần recovery mode, không tự “giải mã để sửa”.

## 14. PostgreSQL schema tham khảo

Đây là một **mô hình lược giản để học transaction và checkpoint**, không phải migration production hoàn chỉnh. Trong dự án thật cần migration tool, constraints theo API, partitions, encryption và retention.

```sql
CREATE TABLE sync_jobs (
    job_id             uuid PRIMARY KEY,
    tenant_id          text NOT NULL,
    partner_id         text NOT NULL,
    query_fingerprint  char(64) NOT NULL,
    paging_mode        text NOT NULL,
    page_size          integer NOT NULL CHECK (page_size > 0),

    next_cursor        text,
    snapshot_id        text,
    has_more           boolean NOT NULL DEFAULT true,
    status             text NOT NULL DEFAULT 'NEW',

    committed_pages    bigint NOT NULL DEFAULT 0,
    committed_items    bigint NOT NULL DEFAULT 0,
    version            bigint NOT NULL DEFAULT 0,

    lease_owner        text,
    lease_until        timestamptz,
    fencing_token      bigint NOT NULL DEFAULT 0,

    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT sync_status_chk CHECK (
        status IN (
            'NEW', 'RUNNING', 'RETRY_WAIT', 'PAUSED',
            'FAILED', 'DONE', 'CANCELLED'))
);

CREATE INDEX sync_jobs_claim_idx
    ON sync_jobs (status, lease_until);

CREATE TABLE sync_items (
    tenant_id        text NOT NULL,
    partner_id       text NOT NULL,
    remote_id        text NOT NULL,
    remote_version   bigint NOT NULL,
    updated_at       timestamptz NOT NULL,
    payload          jsonb NOT NULL,
    ingested_at      timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (tenant_id, partner_id, remote_id)
);
```

`sync_items` đang mô hình hóa **current state** theo remote record ID, với `remote_version` là **số tăng đơn điệu do upstream bảo đảm**. Nếu upstream không có numeric monotonic version, không tự ép opaque ETag thành bigint; hãy định nghĩa idempotency/ordering theo hợp đồng riêng, hoặc dùng event ledger có key `(tenant, partner, event_id)` để lưu immutable events.

### 14.1. Không để checkpoint và data nằm ở hai transaction managers khác nhau

Nếu `sync_jobs` ở database X nhưng `sync_items` ở database Y, một `@Transactional` JDBC thông thường **không** khiến cả hai commits atomic. Khi có nhiều nguồn lực, dùng outbox, compensating action, idempotency và reconciliation; distributed XA/2PC chỉ dùng khi có lý do/điều kiện rất rõ.

### 14.2. Nên dùng durable DB hơn file local cho cluster

Local file có thể đủ cho một CLI chạy trên một máy với filesystem ổn định, nhưng Kubernetes pod restart/migrate node có thể mất container writable layer. PostgreSQL/Redis durable (với persistence và consistency phù hợp), transactional message store hoặc object storage với conditional writes có thể là checkpoint store tốt hơn khi cần failover.

**Chọn database khi cần atomic dữ liệu + checkpoint**. Redis không tự thay transaction SQL sang PostgreSQL; nếu sink ở Postgres và checkpoint ở Redis, crash giữa hai hệ thống vẫn có window không atomic.

## 15. Atomic commit trong cùng database: upsert records và advance cursor

Giả sử page P1 được fetch qua HTTP **ngoài transaction**. Sau khi parse và validate, thực hiện một database transaction:

```text
BEGIN TRANSACTION

  1. Verify expected job version/fence/lease.
  2. Upsert items của P1 (có unique key và version guard).
  3. Advance checkpoint từ C0 sang C1 bằng compare-and-swap.
  4. Update committed counters/status nếu trang cuối.

COMMIT
```

Khi crash:
- Trước COMMIT: rollback các thay đổi trong transaction → replay page với cursor C0.
- Sau COMMIT: durable items + C1 cùng tồn tại → resume tại C1.
- Trong thời gian không rõ COMMIT ACK: restart đọc DB state → xác định outcome.

### 15.1. Upsert idempotent không được ghi đè phiên bản mới bằng dữ liệu cũ

Ví dụ khi upstream bảo đảm `remote_version` tăng đơn điệu:

```sql
INSERT INTO sync_items (
    tenant_id, partner_id, remote_id, remote_version,
    updated_at, payload)
VALUES (
    :tenant, :partner, :remote_id, :remote_version,
    :updated_at, CAST(:payload_json AS jsonb))
ON CONFLICT (tenant_id, partner_id, remote_id)
DO UPDATE SET
    remote_version = EXCLUDED.remote_version,
    updated_at = EXCLUDED.updated_at,
    payload = EXCLUDED.payload,
    ingested_at = now()
WHERE sync_items.remote_version < EXCLUDED.remote_version;
```

Replay của **cùng remote_version** không làm thêm durable side effect; bản cũ hơn không overwrite bản mới hơn. Nếu version bằng nhau nhưng payload khác, đó là **vi phạm upstream contract** hoặc conflict cần audit, không nên silently overwrite. Nếu giá trị version là timestamp có precision không ổn định, policy cần xem xét tie-breaker/ETag.

### 15.2. Checkpoint CAS bằng version và fencing token

```sql
UPDATE sync_jobs
SET next_cursor     = :next_cursor,
    has_more        = :has_more,
    status          = CASE
                        WHEN :has_more THEN 'RUNNING'
                        ELSE 'DONE'
                      END,
    committed_pages = committed_pages + 1,
    committed_items = committed_items + :item_count,
    version         = version + 1,
    updated_at      = clock_timestamp()
WHERE job_id = :job_id
  AND tenant_id = :tenant_id
  AND status = 'RUNNING'
  AND version = :expected_version
  AND fencing_token = :fence_token
  AND lease_owner = :lease_owner
  AND lease_until > clock_timestamp()
  AND next_cursor IS NOT DISTINCT FROM :request_cursor;
```

Đây là SQL PostgreSQL; `IS NOT DISTINCT FROM` so sánh nullable cursor an toàn. Nếu update ảnh hưởng **0 rows**, phải **throw exception để rollback toàn transaction**; không “best effort” đi tiếp vì có thể worker khác đã advance hoặc lease bị thu hồi.

**Lưu ý:** `status='DONE'` ở đây hợp lệ chỉ khi **page cuối và mọi hậu xử lý bắt buộc** đã được durable. Nếu còn aggregate/finalize cần chạy riêng, thay `DONE` bằng `FETCH_DONE` rồi có checkpoint finalization khác.

### 15.3. Tx không bao HTTP GET

Không làm:

```java
@Transactional
void fetchPageAndCommit() {
    Page p = webClient...block(); // Chờ HTTP khi đang giữ DB tx.
    database.write(p);
    checkpoint.advance();
}
```

Khi network chậm, transaction sẽ giữ connection/locks/snapshot lâu, gây pool starvation và deadlock risk. Tách:
1. Load checkpoint + lease.
2. Fetch page qua HTTP **ngoài DB transaction**.
3. Validate page.
4. Mở **transaction ngắn** ghi items + advance checkpoint.
5. Repeat theo deadline.

Nếu cần lock/fence kiểm trong transaction, làm trong bước 4, không giữ row lock xuyên HTTP call.

## 16. Spring JDBC: ví dụ ghi page và checkpoint bằng một transaction

Các record/DTO do ứng dụng tự định nghĩa:

```java
record RemoteOrder(
    String id,
    long version,
    Instant updatedAt,
    String payloadJson) {}

record PartnerPage(
    List<RemoteOrder> items,
    String nextCursor,
    boolean hasMore,
    String snapshotId) {}

record Checkpoint(
    UUID jobId,
    String tenantId,
    String partnerId,
    String requestCursor,
    String snapshotId,
    String queryFingerprint,
    long version,
    long fenceToken,
    String leaseOwner,
    boolean hasMore,
    String status) {}
```

Một Spring `@Service` riêng, được gọi **qua Spring proxy**, thực hiện transaction trên **cùng DataSource**:

```java
@Service
public class PageCommitService {
    private final JdbcTemplate jdbc;

    public PageCommitService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void commit(
            Checkpoint before, PartnerPage page) {

        // Schema example assumes monotonically increasing versions.
        for (RemoteOrder item : page.items()) {
            jdbc.update("""
                INSERT INTO sync_items (
                  tenant_id, partner_id, remote_id, remote_version,
                  updated_at, payload)
                VALUES (?, ?, ?, ?, ?, CAST(? AS jsonb))
                ON CONFLICT (tenant_id, partner_id, remote_id)
                DO UPDATE SET
                  remote_version = EXCLUDED.remote_version,
                  updated_at = EXCLUDED.updated_at,
                  payload = EXCLUDED.payload,
                  ingested_at = now()
                WHERE sync_items.remote_version
                      < EXCLUDED.remote_version
                """,
                before.tenantId(),
                before.partnerId(),
                item.id(),
                item.version(),
                Timestamp.from(item.updatedAt()),
                item.payloadJson());
        }

        int advanced = jdbc.update("""
            UPDATE sync_jobs SET
                next_cursor=?,
                snapshot_id=COALESCE(snapshot_id, ?),
                has_more=?,
                status=?,
                committed_pages=committed_pages+1,
                committed_items=committed_items+?,
                version=version+1,
                updated_at=clock_timestamp()
            WHERE job_id=?
              AND tenant_id=?
              AND status='RUNNING'
              AND version=?
              AND fencing_token=?
              AND lease_owner=?
              AND lease_until>clock_timestamp()
              AND next_cursor IS NOT DISTINCT FROM ?
              AND (snapshot_id IS NULL
                   OR snapshot_id IS NOT DISTINCT FROM ?)
            """,
            page.hasMore() ? page.nextCursor() : null,
            page.snapshotId(),
            page.hasMore(),
            page.hasMore() ? "RUNNING" : "DONE",
            page.items().size(),
            before.jobId(),
            before.tenantId(),
            before.version(),
            before.fenceToken(),
            before.leaseOwner(),
            before.requestCursor(),
            page.snapshotId());

        if (advanced != 1) {
            throw new IllegalStateException(
                "Checkpoint CAS or lease validation failed");
        }
    }
}
```

Đây là **mẫu minh họa có transaction và CAS** chứ chưa phải production-ready service. Cần thêm:

- Kiểm `page.items()` không null và giới hạn số lượng/kích thước.
- Kiểm `page.snapshotId()` đúng contract; nếu initial snapshot chưa có, xử lý initial assignment rõ (không cho null từ subsequent page âm thầm ghi đè).
- Khi `hasMore=true`, kiểm `nextCursor` hợp lệ và tiến triển.
- Query fingerprint/partner/tenant đã được xác minh trước và trong transaction (nếu cần).
- Check `item.id`/version/updatedAt/payload JSON schema và tenant mapping.
- `@Transactional` phải thực sự đi qua proxy, transaction manager trỏ **cùng JDBC DataSource**.
- Với Spring AOP proxy kiểu CGLIB, **không khai báo `PageCommitService` hoặc method `commit` là `final`**; class/method final không được class-based proxy intercept. Nếu dùng interface-based proxy, cần bảo đảm caller tham chiếu và gọi đúng proxied interface.
- Nếu committed items count là “unique rows mới”, `page.items().size()` chỉ đếm **items processed**, không phải unique persisted records; đặt tên metric chính xác.
- Postgres `version=bigint` có overflow về lý thuyết; set sensible retention.
- `COMMIT` có thể thất bại dù method body xong; caller cần reload checkpoint sau lỗi/unknown ACK.
- Snapshot-id contract cần định nghĩa rõ khi source không có snapshot; `COALESCE` chỉ là illustration.

**Chú ý ordering:** code insert items trước rồi advance cursor trong cùng transaction. Nếu CAS fail, exception rollback cả inserts (assuming no external side effects/nontransactional triggers). Nếu external sink được gọi từ DB trigger hoặc code khác, atomicity không còn đơn giản.

### 16.1. Ngăn stale worker đè dữ liệu bằng fence

Nếu worker cũ vẫn đang chạy sau khi lease hết hạn, data upsert có thể xảy ra **trong transaction**, nhưng CAS fence fail → rollback data. Worker mới có fence token lớn hơn và được quyền commit. Đây là lý do kiểm fence và checkpoint trong **cùng transaction** với sink.

### 16.2. Không catch exception rồi commit nửa chừng

Sai:

```java
@Transactional
void commitPage() {
    try {
        upsertItems();
        advanceCheckpoint();
    } catch (Exception e) {
        log.warn("Ignoring", e);
    }
}
```

Một exception bị swallow có thể khiến transaction commit một phần không như mong muốn, hoặc transaction marked rollback-only rồi ném lỗi sau đó. Thay vào đó để exception propagate và rollback; phân loại transient/permanent **ở coordinator** sau khi transaction kết thúc.

## 17. Lease, heartbeat và fencing khi nhiều pods chạy job

Trong scheduler/cluster, hai instances có thể chạy cùng job nếu một pod chậm, mạng partition hoặc scheduler gửi duplicate execution. Checkpoint phải chịu được tranh chấp.

```text
Worker A acquires lease, fence=41
  -> sends slow HTTP GET

A heartbeat delayed, lease expires
Worker B acquires lease, fence=42
  -> fetches same page and commits P1 + C1

A finally receives old HTTP response
  -> attempts DB transaction with fence=41
  -> CAS rejects, DB rollback
```

Nếu chỉ dựa vào `lease_until` mà không có fence/version CAS, worker A có thể tiếp tục commit sau khi B giành quyền, làm checkpoint lùi hoặc overwrite data.

### 17.1. Claim một job theo DB clock

Ví dụ PostgreSQL conditional acquisition:

```sql
UPDATE sync_jobs
SET lease_owner = :worker_id,
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    fencing_token = fencing_token + 1,
    status = 'RUNNING',
    updated_at = clock_timestamp()
WHERE job_id = :job_id
  AND status IN ('NEW', 'RUNNING', 'RETRY_WAIT', 'PAUSED')
  AND (lease_until IS NULL
       OR lease_until < clock_timestamp())
RETURNING fencing_token, version, next_cursor, snapshot_id;
```

- Trả 1 row: job đã được claim. Trả 0 rows: job đang do người khác giữ hoặc không eligible.
- Không claim `DONE`. `FAILED` chỉ được resume sau operator/policy đổi status phù hợp.
- Mỗi lần claim hợp lệ tăng **fencing_token**.
- Worker phải renew lease trước expiry, giữ owner+fence.
- Dùng DB clock để giảm lệch thời gian giữa pods.
- Lease duration cần lớn hơn typical DB pause, còn network stalls thì heartbeat độc lập.

### 17.2. Renew heartbeat không thay checkpoint

```sql
UPDATE sync_jobs
SET lease_until=clock_timestamp() + INTERVAL '60 seconds',
    updated_at=clock_timestamp()
WHERE job_id=:job_id
  AND lease_owner=:worker_id
  AND fencing_token=:fence_token
  AND lease_until>clock_timestamp()
  AND status='RUNNING';
```

Nếu ảnh hưởng 0 rows, worker đã mất lease và phải dừng những commits tiếp theo. Không được tự tiếp tục và chỉ “hy vọng page không trùng”.

### 17.3. FOR UPDATE SKIP LOCKED cho nhiều jobs, không phải phép màu

Khi một pool workers claim **nhiều job rows**, có thể dùng `SELECT ... FOR UPDATE SKIP LOCKED` trong một transaction ngắn để giảm contention. PostgreSQL cảnh báo `SKIP LOCKED` tạo view không nhất quán nên phù hợp **queue-like tables**, không phải business analytics query nói chung. Không giữ transaction/row lock xuyên network HTTP fetch.

### 17.4. Lease giải quyết concurrency của checkpoint, không phải sink bên ngoài

Fence ở Postgres chỉ ngăn stale worker **commit vào Postgres** khi có kiểm. Nếu worker A đã gọi một external payment/API trước khi mất lease, database fence **không hủy** side effect ở external service. Với external sink phải kèm idempotency/fencing support ở sink hoặc reconciliation/outbox.

## 18. External sinks: tại sao không thể atomic checkpoint với API khác?

Một job đọc partner A rồi gọi partner B để tạo 10.000 invoices. Mỗi item gây `POST /invoices` có side effect. DB checkpoint nằm ở ứng dụng.

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as External sink API
    participant D as Checkpoint DB
    W->>S: POST invoice item-42
    S-->>W: 201 Created
    Note over W: Crash before checkpoint persisted
    W->>D: (no checkpoint commit)
    Note over W: Restart
    W->>S: POST invoice item-42 again
    Note over S: Duplicate unless idempotency
```

Ngay cả khi bạn ghi checkpoint *ngay sau response 201*, crash có thể xảy ra **trước** DB commit. Nếu ghi checkpoint trước POST, crash sẽ làm **mất invoice**. Không có thứ tự hai requests độc lập nào tự tạo exactly-once business effect.

### 18.1. Ba cách xử lý

**1. Idempotency key upstream/sink:**

```http
POST /invoices HTTP/1.1
Idempotency-Key: sync-job-abc:item-42:v3
Content-Type: application/json

{"externalId":"item-42","version":3}
```

Key ổn định qua mọi retries và restarts của **cùng logical item/version**. Sink phải **thực sự** hỗ trợ idempotency theo contract; thêm header vào API không hỗ trợ là vô nghĩa.

**2. Durable outbox:**

- Transaction DB local ghi `sync_items` + `outbox_event(itemId, operationId, payload)` + checkpoint.
- Một worker khác lấy outbox, gọi external sink và cập nhật delivery status.
- Outbox delivery có thể at-least-once; external sink cần idempotency/reconciliation.
- Checkpoint ở reader chỉ bảo đảm **event đã được đưa vào outbox durable**, không phải partner B đã xử lý xong.

**3. Reconciliation/lookup-by-business-key:**

Khi outcome UNKNOWN, query sink theo externalId/operationId; nếu đã tồn tại, đánh dấu delivered; nếu chưa, retry theo contract. Nếu sink không có lookup và không idempotent, cần operator workflow/compensation thay vì tự khẳng định exactly-once.

### 18.2. Idempotency key không phải UUID mới cho mỗi attempt

Một `UUID.randomUUID()` bên trong retry loop biến cùng operation thành các requests khác nhau. Key phải lấy từ **job/item business identity đã durable**. Nếu item có revision/version thay đổi, key phải phân biệt version để không chặn update hợp lệ.

### 18.3. Lưu kết quả side effect có thể audit

Một ledger có thể chứa `(jobId, itemId, remoteVersion, idempotencyKey, deliveryStatus, sinkResponseId, attempts, lastErrorAt)` với unique constraint. Trạng thái `PENDING`/`IN_FLIGHT`/`UNKNOWN`/`DELIVERED` phải có semantics; sau restart không mặc định `IN_FLIGHT` nghĩa request chưa tới partner.

## 19. Trạng thái checksum/version giúp chống replay sai

Không phải mọi page lặp đều có cùng nội dung nếu upstream live:

- Lần đầu P1 có record id=A version=5.
- Sau crash/restart P1 trả record A version=6.
- Data sink cần policy: lưu **latest known version** hoặc lưu immutable change events, không trộn hai models.
- Nếu cần snapshot exactly-once, phải giữ snapshot ID và reject page thuộc snapshot mới.

### 19.1. Không dùng hash toàn page như khóa duy nhất để dedup business record

Hai pages có thể chứa cùng record nhưng order khác hoặc formatting JSON khác, tạo page hash khác dù business effect giống. Dùng stable **remote record ID + version** hoặc event ID để idempotency. Page checksum có thể dùng để phát hiện **snapshot drift**, không thay per-record dedup.

### 19.2. Deterministic transforms quan trọng

Nếu item transform phụ thuộc `now()`, random UUID hoặc external feature flags mới ở mỗi retry, cùng input có thể tạo output khác:

- Với derived fields, lưu transform version và immutable source metadata.
- Đối với fields có timestamp/UUID mới, tạo một lần ở run/item creation và persist trong ledger nếu cần exactly-once effect.
- Không để retry trong WebClient/RestClient làm phát sinh khác semantic payload khi server dedup theo content hash.

## 20. Spring RestClient: fetch một trang theo cursor

Một adapter sử dụng `RestClient` nên cố định base URL/filters ở code/config đã tin cậy. Không lấy `nextLink` từ upstream rồi `.uri(rawLink)` tới host tùy ý mà không validate (SSRF).

```java
public final class PartnerOrdersClient {
    private final RestClient client;

    public PartnerOrdersClient(RestClient client) {
        this.client = client;
    }

    public PartnerPage fetchPage(
            String requestCursor, String snapshotId) {

        PartnerPage page = client.get()
            .uri(builder -> {
                var b = builder.path("/v1/orders")
                    .queryParam("status", "SETTLED")
                    .queryParam("limit", 500);

                if (requestCursor != null) {
                    b.queryParam("cursor", requestCursor);
                }
                if (snapshotId != null) {
                    b.queryParam("snapshotId", snapshotId);
                }
                return b.build();
            })
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(PartnerPage.class);

        if (page == null || page.items() == null) {
            throw new IllegalStateException(
                "Empty or malformed page envelope");
        }

        if (page.hasMore()
                && (page.nextCursor() == null
                    || page.nextCursor().isBlank())) {
            throw new IllegalStateException(
                "Missing continuation token");
        }

        return page;
    }
}
```

**Giả định:** DTO `PartnerPage` từ mục 16 tương ứng với response JSON; cấu hình Jackson/DTO serializers phù hợp. Spring RestClient request factory được cấu hình connect/response timeouts, pooling, TLS, OAuth và proxy riêng.

### 20.1. URI encoding của opaque token

Đừng tự nối `"?cursor=" + requestCursor`. Token có thể chứa `+`, `/`, `=`, `%` hoặc ký tự reserved. `UriBuilder.queryParam` giúp encode theo contract Spring; tuy nhiên nếu upstream cấp token **đã URL-encoded** hoặc full signed link, cần xác định rõ single vs double encoding. Test round-trip với tokens chứa reserved characters, không log raw token.

### 20.2. Paging response có nhiều failure modes ngoài HTTP status

- HTTP 200 nhưng JSON bị truncate, DTO decode lỗi.
- `hasMore=true` thiếu cursor.
- API trả cùng cursor liên tiếp và tạo infinite loop.
- Snapshot ID bất ngờ thay đổi.
- Same record xuất hiện trên nhiều pages.
- Response có `429 Retry-After` hoặc `503`.
- Header `ETag` của page khác với snapshot consistency contract.
- Timeouts khi đang đọc streaming response body.
- Proxy redirect tới endpoint khác/đòi auth.
- Cursor token hết hạn nhưng HTTP status vẫn 200 với error body (bad API contract).

Phân loại validation failures khác transient network errors, không tự retry malformed same page vô hạn.

## 21. Điều phối RestClient: network ngoài transaction, commit page qua bean riêng

Sơ đồ logic:

```java
public final class SyncCoordinator {
    private final PartnerOrdersClient partner;
    private final CheckpointRepository checkpoints;
    private final PageCommitService commits;

    public void run(UUID jobId, Lease lease) {
        while (true) {
            Checkpoint cp = checkpoints.load(jobId);
            checkpoints.assertLease(cp, lease);

            if ("DONE".equals(cp.status())
                    || !cp.hasMore()) {
                return;
            }

            // HTTP I/O ngoài database transaction.
            PartnerPage page = partner.fetchPage(
                cp.requestCursor(), cp.snapshotId());

            validatePageAgainstCheckpoint(page, cp);

            // commit() là method của Spring bean khác,
            // @Transactional có cơ hội được proxy áp.
            commits.commit(cp, page);

            // Lặp: reload durable checkpoint. Không
            // dựa vào một biến cursor RAM chưa được commit.
        }
    }
}
```

`Lease`, `CheckpointRepository`, `validatePageAgainstCheckpoint` và dependency injection là interfaces/helpers **do ứng dụng cài đặt**. Đây là skeleton đúng kiến trúc, không phải file Java tự compile độc lập. Cần thêm retry/backoff, deadline, stop signal, lease renewal, pagination-loop detection và explicit terminal/finalization semantics.

### 21.1. Vì sao reload checkpoint mỗi vòng?

Nếu DB transaction fail sau upsert/advance CAS hoặc response bị mất, biến `nextCursor` trong RAM có thể không phản ánh durable state. Reload state sau mỗi commit (hoặc dùng một result **được bảo đảm chỉ trả khi COMMIT thành công**) giúp coordinator không chạy qua phần chưa durable.

### 21.2. Tránh transaction self-invocation

Nếu `run()` và `commit()` ở **cùng Spring bean**, gọi `this.commit(...)` có thể bypass Spring proxy `@Transactional`. Khi đó sink writes và checkpoint update có thể chạy trong các implicit auto-commit transactions khác nhau, làm hỏng atomicity. Tách `PageCommitService` thành bean riêng/proxy call và có integration test kill/rollback.

### 21.3. Không trộn fetch concurrency với commit ordering

Với một chuỗi cursor mà page N+1 phụ thuộc token từ N, fetch **một page tại một thời điểm** theo contract. Một pipeline cố prefetch page N+2 trước khi đọc response N thường không thể nếu không có independent links. Dù xử lý items trong một page song song, **chỉ advance checkpoint khi tất cả** các items được durable hoặc recorded in outbox.

## 22. JDK HttpClient 17: một vòng GET page không tự có checkpoint

JDK `java.net.http.HttpClient` không có checkpoint manager cho ứng dụng. Nó cung cấp HTTP request/response/timeout, còn loop và durable state thuộc application.

```java
record PageDto(
    List<OrderDto> items,
    String nextCursor,
    boolean hasMore) {}

PageDto fetchJdkPage(
        HttpClient http,
        ObjectMapper mapper,
        URI pageUri)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder(pageUri)
        .header("Accept", "application/json")
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

    HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());

    if (response.statusCode() != 200) {
        throw new IOException(
            "Page HTTP status " + response.statusCode());
    }

    PageDto page =
        mapper.readValue(response.body(), PageDto.class);

    if (page == null || page.items() == null) {
        throw new IOException("Invalid page response");
    }

    return page;
}
```

`OrderDto` là DTO do ứng dụng định nghĩa. `pageUri` phải được xây từ fixed approved origin/query spec; không dùng arbitrary `nextLink` khi chưa kiểm host/scheme/port/IP. `HttpRequest.timeout` giới hạn một request; job nhiều trang cần overall deadlines và retry budget riêng.

### 22.1. Không ghi checkpoint trước HTTP response validation

Chỉ khi body đã decode, schema đủ, snapshot ID đúng, data sink durable, mới advance state. HTTP `200` có thể đi kèm body rỗng, malformed JSON hoặc unexpected next link; không tự checkpoint vì status 2xx.

### 22.2. HttpClient sendAsync và async side effects

`sendAsync` trả `CompletableFuture`; nếu launch page processing futures rồi ghi checkpoint khi future fetch xong, có thể commit progress trước **all item writes**. Dùng `allOf`/structured coordination rồi commit transaction, và không bỏ qua future errors/cancellation. Java 17 CompletableFuture không tự tạo DB transaction; transaction chỉ có hiệu lực trên thread/proxy context thực sự thực thi database writes.

## 23. WebClient reactive: đọc trang, commit tuần tự

`WebClient` tạo request theo `Mono`/`Flux`. Nhưng tính bất đồng bộ **không** thay yêu cầu checkpoint: chỉ được bắt đầu trang tiếp theo từ **cursor đã commit**, không phải từ token đang nằm trong RAM.

### 23.1. HTTP fetch adapter

```java
public final class ReactiveOrdersClient {
    private final WebClient webClient;

    public ReactiveOrdersClient(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<PartnerPage> fetch(
            String cursor, String snapshotId) {

        return webClient.get()
            .uri(b -> {
                var u = b.path("/v1/orders")
                    .queryParam("status", "SETTLED")
                    .queryParam("limit", 500);
                if (cursor != null) {
                    u.queryParam("cursor", cursor);
                }
                if (snapshotId != null) {
                    u.queryParam("snapshotId", snapshotId);
                }
                return u.build();
            })
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(PartnerPage.class)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Missing page body")));
    }
}
```

`PartnerPage` là DTO ở mục 16. `retrieve` mặc định biến HTTP 4xx/5xx thành error signals. Nếu cần kiểm các mã 409/410/429 và `Retry-After`, dùng `onStatus` hoặc `exchangeToMono`, phân loại và consume/release body đúng contract của Spring.

### 23.2. Một trang in-flight, JDBC commit trên boundedElastic

Đây là **skeleton kiến trúc**, các services/repository phải do app triển khai và thêm retry/deadline/stop signal:

```java
Mono<Void> processNext(UUID jobId, Lease lease) {
    return Mono.defer(() ->
        Mono.fromCallable(() -> checkpoints.load(jobId))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMap(cp -> {
                if ("DONE".equals(cp.status())) {
                    return Mono.empty();
                }

                if (!lease.matches(cp)) {
                    return Mono.error(
                        new IllegalStateException("Lease lost"));
                }

                return reactiveOrdersClient.fetch(
                        cp.requestCursor(), cp.snapshotId())
                    .flatMap(page -> {
                        validatePage(page, cp);

                        // Bean riêng; @Transactional được gọi qua proxy.
                        return Mono.fromRunnable(() ->
                                pageCommitService.commit(cp, page))
                            .subscribeOn(
                                Schedulers.boundedElastic())
                            .then(Mono.defer(() ->
                                processNext(jobId, lease)));
                    });
            })
    );
}
```

Không block JDBC/RestClient trên Reactor Netty event-loop. `@Transactional` của `pageCommitService.commit` chạy trên thread mà `fromRunnable` thực thi, với transaction manager trỏ **cùng DataSource**. Với R2DBC, dùng reactive repository và `TransactionalOperator` để bảo toàn một DB transaction; không trộn JDBC/R2DBC rồi kỳ vọng chúng tự share transaction.

Với job rất dài, test memory/subscription/cancellation của recursive publisher hoặc dùng stateful reactive coordinator có kiểm soát. Không đặt `subscribe()` rời rạc trong helper rồi lưu checkpoint trước khi pipeline thật sự hoàn thành.

### 23.3. Tại sao flatMap dễ làm checkpoint đi quá xa?

```java
// Chống mẫu cho một chuỗi pages có thứ tự:
pages.flatMap(page -> writePage(page), 16)
     .then(markJobDone());
```

Page 12 có thể commit trước page 11, đặc biệt khi page 11 có item chậm. Với cursor chain, dùng **sequential barrier**: fetch page N, hoàn tất mọi writes của N, commit N, sau đó đọc committed next cursor để fetch N+1. `concatMap` có thể giữ thứ tự của *writes*, nhưng nếu upstream đã prefetch/fetch pages trước commit hoặc lưu cursor ngoài transaction thì vẫn sai.

`Flux.expand` có thể giúp đọc next links nhưng không mặc nhiên chờ **durable sink commit**. Đặt barrier trong phép quyết định fetch next hoặc dùng coordinator như trên.

### 23.4. Cancellation và thread safety

Khi subscriber cancel:
- HTTP request có thể bị hủy, nhưng server có thể đã xử lý.
- Một JDBC transaction đã bắt đầu trên boundedElastic có thể commit/rollback theo lifecycle riêng; không giả định cancel luôn rollback nó.
- Không advance cursor của page nếu chưa có durable commit.
- Đảm bảo response bodies/DataBuffers được consume/release.
- Lease/heartbeat phải được quản lý bởi job owner, không phụ thuộc duy nhất signal `doFinally`.

## 24. Spring Batch: ExecutionContext và ItemStream

Spring Batch cung cấp mô hình restartable batch jobs:

- **JobInstance**: cùng job name và identifying `JobParameters`.
- **JobExecution**: một lần chạy; một JobInstance có thể có nhiều JobExecutions khi restart.
- **StepExecution**: trạng thái của một step.
- **ExecutionContext**: key/value store được `JobRepository` lưu cho job/step.
- **ItemStream**: giao diện mở, cập nhật và đóng một reader/writer có state.

```java
public interface ItemStream {
    void open(ExecutionContext executionContext)
        throws ItemStreamException;

    void update(ExecutionContext executionContext)
        throws ItemStreamException;

    void close() throws ItemStreamException;
}
```

`ItemStream.update` có mục đích đưa trạng thái reader/writer vào `ExecutionContext` để checkpoint ở commit points. Nhưng API HTTP không tự đưa cursor vào context: một `ItemStreamReader<RemoteOrder>` tùy chỉnh vẫn phải cài logic đọc page, next token, item index và snapshot.

### 24.1. State của một HTTP ItemStreamReader

```text
stepExecutionContext:
  currentPageRequestCursor
  nextCursorFromCurrentPage
  currentPageItemIndex
  snapshotId
  queryFingerprint
  finished
```

Nếu chunk size=100 nhưng API page size=500, một chunk có thể commit giữa page. Reader phải biết làm sao fetch lại current page và tiếp tục các items **đã được commit**. Nếu API trả live pages không ổn định, index 100 trong current page có thể đã trỏ sang record khác khi restart; cần snapshot hoặc per-item ID/version dedup.

### 24.2. JobParameters và restart

Nếu mỗi lần retry/restart đều tạo identifying parameter `runTimestamp=Instant.now()` mới, Spring Batch có thể tạo **JobInstance mới** thay vì tiếp tục JobInstance thất bại. Định nghĩa identifying parameters theo partner/tenant/dataset/snapshot/logical job, rồi restart đúng instance.

### 24.3. Transaction boundary vẫn là trách nhiệm thiết kế

Spring Batch lưu ExecutionContext theo chunk/step lifecycle; nhưng phải xác minh:
- Business sink và JobRepository thực sự dùng transaction coupling nào.
- Reader/writer `saveState` không bị tắt nhầm.
- Async/multithread chunk behavior không làm context đi trước durable writes.
- External sink idempotency, retries và restartability.
- Version Spring Batch cụ thể đã được test crash/rollback.

**Không** kết luận “dùng Spring Batch là exactly-once”. Với nhiều DataSources hoặc external APIs, checkpoint metadata có thể khác transaction với business sink.

Nguồn: https://docs.spring.io/spring-batch/reference/domain.html và https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html.

## 25. HTTP 429, 5xx, retry và resume

Một page GET thường safe/idempotent theo HTTP semantics, nhưng **chỉ retry trong budget** và không advance checkpoint khi attempt thất bại.

| Trạng thái/lỗi | Checkpoint | Xử lý |
|---|---|---|
| 200 + body hợp lệ | Advance sau sink durable | Validate items/hasMore/token/snapshot |
| 200 + JSON malformed/truncated | Giữ nguyên | Parse error, retry có giới hạn nếu transient |
| 204/206 | Không mặc định DONE | Theo API contract, validate page completeness |
| 301/302/307/308 | Không tự follow URL lạ | Redirect/SSRF/TLS/credentials policy |
| 400 invalid cursor | Giữ nguyên | Kiểm fingerprint/query/token |
| 401/403 | Giữ nguyên | Auth refresh có giới hạn/operator |
| 404/410 | Giữ nguyên | Snapshot/endpoint/token expiry policy |
| 409/412 | Giữ nguyên | Conflict/snapshot precondition |
| 429 | Giữ nguyên | `Retry-After` + backoff/jitter |
| 500/502/503/504 | Giữ nguyên | Bounded retry/circuit breaker |
| TCP reset/read timeout | Giữ nguyên | GET retry trong budget |
| DB deadlock/write failure | Giữ nguyên nếu tx rollback | Retry DB tx cùng page nếu đủ điều kiện |
| Lease/fence CAS failed | Không được advance | Stale worker phải dừng |
| Cancellation/shutdown | Chỉ giữ committed checkpoint | Graceful pause/recovery |

### 25.1. Retry-After có thể là HTTP-date

`Retry-After` có thể là **delay-seconds** hoặc **HTTP-date**. Khi parse, giới hạn wait theo remaining deadline, không vượt partner quota, có jitter có kiểm soát và không tạo nhiều lớp retries nhân số attempts.

```text
perPageAttempts <= 3
pageAttemptTimeout = 10s
totalJobExecutionSlice = 30min
backoff = exponential with jitter, max 10s
429 = honor Retry-After where feasible
checkpoint = unchanged on every failed attempt
```

Đây là **ví dụ policy**, không phải giá trị mặc định của Spring/Resilience4j. Nếu `Retry-After` dài hơn cursor TTL hoặc execution slice, đưa job về `RETRY_WAIT`/`PAUSED` với kế hoạch revalidate token; không sleep vượt TTL rồi tự tin resume.

### 25.2. Lỗi ở các giai đoạn HTTP khác nhau

- DNS/connect/TLS: attempt chưa có response, có thể retry nếu transient.
- Response headers thành công nhưng body đọc dở: **chưa có page đầy đủ**, không commit cursor.
- 200 nhưng DTO schema bị thay: failure contract, không retry vô hạn.
- Retry của HTTP GET có thể nhìn snapshot mới nếu API không giữ snapshot nhất quán; do đó sink vẫn phải idempotent.
- Retry của external POST **không giống** retry GET; cần idempotency key/reconciliation.

### 25.3. Bulkhead/CircuitBreaker không tự hoàn thành job

Khi `CircuitBreaker` OPEN hoặc `Bulkhead` đầy, **giữ checkpoint** và chờ theo policy. Đừng đánh dấu DONE vì “không có response”, và không lặp `CallNotPermittedException` liên tục tạo CPU spin.

## 26. Deadlines, lease và xử lý shutdown

Có nhiều đồng hồ độc lập:

| Đồng hồ | Phạm vi |
|---|---|
| DNS/pool acquire/connect/TLS/read timeout | Một network phase |
| Page attempt deadline | HTTP response body + decoding |
| Logical job slice deadline | Một khoảng thời gian execution |
| Lease TTL/heartbeat | Quyền duy nhất của worker |
| Upstream cursor/snapshot TTL | Tính hợp lệ của token |
| Retry budget/retention | Thời gian có thể phục hồi không cần operator |

Một JDK `HttpRequest.timeout(10s)` không giới hạn toàn job 5 giờ. Một lease 60s cũng không đồng nghĩa HTTP page request sẽ mất 60s; heartbeat phải hoạt động kể cả khi network chậm, hoặc worker phải xác nhận lại lease trong DB transaction trước commit.

### 26.1. Graceful shutdown

1. Dừng nhận page mới và signal stop.
2. Cho page transaction đang chạy commit/rollback trong grace period hữu hạn.
3. Chỉ lưu `PAUSED`/release lease nếu còn ownership.
4. Không flush “next cursor trong RAM” của page chưa durable.
5. Nếu process bị kill trước callback, recovery dựa vào last committed checkpoint.

### 26.2. Connection pool không phải checkpoint

HTTP keep-alive/TLS session/cache trong RAM mất khi pod restart. Checkpoint chứa **logical page position**, không serialize TCP socket hoặc WebClient instance. Sau restart, dựng transport từ config/TLS/proxy/secret store đúng, kiểm query fingerprint rồi dùng committed cursor.

### 26.3. Token hết hạn trước khi retry

Nếu upstream cursor chỉ hợp lệ 15 phút nhưng job backoff/suspend 30 phút, phải có policy restart snapshot/rescan bằng committed business watermark hoặc operator intervention. Không “sửa” token và không skip page lỗi.

## 27. Link pagination, redirects và SSRF

Một API có thể trả HTTP Link:

```http
Link: <https://api.partner.example.invalid/v1/orders?cursor=abc>; rel="next"
```

`Link` theo RFC 8288 **khác** `HTTP 3xx Location`. Nếu checkpoint lưu full next URL, phải:

- Parse Link header đúng, không tách chuỗi bằng regex tùy tiện.
- Validate `https`, exact approved host/port, path, query parameters, tenant.
- Enforce IP/DNS policy tại connect boundary, không chỉ validate hostname một lần.
- Không forward `Authorization`/Cookie sang origin khác.
- Có giới hạn redirect hops, chống HTTPS→HTTP.
- Với signed expiring URL, xem token trong query là bearer capability; không log.
- Giữ query fingerprint/snapshot và thời hạn hợp lệ khi resume.

Nếu có thể lưu **opaque cursor** và dựng URL từ fixed base URL, lựa chọn đó thường dễ bảo vệ hơn lưu một URL do response cung cấp. Một nextLink thuộc API partner không mặc nhiên đáng tin tuyệt đối nếu partner bị compromise hoặc response bị sửa.

## 28. Partial failure: một bản ghi lỗi có làm cả page thất bại?

Giả sử page có 500 records, 499 hợp lệ và 1 bản ghi không parse được. Có ba chính sách:

1. **All-or-nothing:** rollback trang, không advance cursor; sửa lỗi rồi xử lý lại.
2. **Durable quarantine:** ghi item lỗi vào quarantine/dead-letter table **trong cùng transaction** với các item hợp lệ và checkpoint; reprocess riêng theo quyền/quy trình.
3. **Partial commit có item ledger:** commit theo chunks/items, giữ danh sách ID/version đã durable và chỉ advance next cursor khi page đã được giải quyết đầy đủ.

Chính sách nào đúng phụ thuộc hợp đồng dữ liệu. **Âm thầm `catch (Exception e) { continue; }` rồi advance cursor** là cách mất dữ liệu khó phát hiện.

### 28.1. Quarantine phải là cam kết bền vững

```sql
CREATE TABLE sync_quarantine (
    job_id          uuid NOT NULL,
    tenant_id       text NOT NULL,
    remote_id       text NOT NULL,
    remote_version  text NOT NULL,
    error_code      text NOT NULL,
    quarantined_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, remote_id, remote_version)
);
```

Quarantine entry nên có status/owner/retry policy để **không** trở thành nghĩa địa dữ liệu. Đối với PII/payload nhạy cảm, chỉ lưu metadata đã redacted hoặc encrypted payload reference; không dump raw bản ghi vào logs.

### 28.2. Data validation trước commit

- Không chấp nhận `items=null` hoặc item thiếu stable ID.
- Kiểm `remoteVersion` và tenant/partner binding.
- Kiểm timestamp precision, order/tie-breaker nếu dùng keyset.
- Kiểm `snapshotId` và pagination meta consistency.
- Kiểm số lượng bytes/records/JSON depth theo hợp đồng.
- Kiểm giá trị tiền tệ, decimal precision và schema.
- Kiểm các records trùng ID trong cùng page: dùng deterministic version ordering hoặc fail.
- Không infer `DONE` từ empty page khi `hasMore=true`.

**HTTP 200 không đồng nghĩa page có thể commit**; cần parse, validate, durably process và advance theo transaction.

## 29. Tổng hợp dữ liệu: replay page có thể đếm đôi

Tác vụ có thể tính tổng doanh thu thay vì lưu từng order:

```java
// Chống mẫu nếu page có thể phát lại:
long count = countSoFar + page.items().size();
BigDecimal total = totalSoFar.add(
    page.items().stream()
        .map(Order::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add));
```

Nếu tổng đã được ghi nhưng cursor chưa commit, restart sẽ cộng lại một trang. Kết quả **trông vẫn hợp lý** nhưng sai.

### 29.1. Phương án A — lưu source rows idempotent rồi aggregate

```sql
SELECT
    tenant_id,
    COUNT(*) AS order_count,
    SUM((payload->>'amount')::numeric)
        AS total_amount
FROM sync_items
WHERE partner_id = :partner_id
GROUP BY tenant_id;
```

Ví dụ giả định JSON `amount` là số hợp lệ và `sync_items` biểu diễn **current state**. Nếu nghiệp vụ đếm lịch sử thay đổi, cần immutable events/ledger thay vì mỗi ID chỉ còn một bản ghi.

### 29.2. Phương án B — durable contribution ledger

```sql
INSERT INTO sync_contributions (
    job_id, event_id, amount)
VALUES (:job_id, :event_id, :amount)
ON CONFLICT (job_id, event_id)
DO NOTHING
RETURNING amount;
```

Chỉ cộng `amount` trả về bởi `RETURNING` vào aggregate **trong cùng transaction** với ledger và checkpoint. Khi replay, duplicate event không trả row → không cộng lần hai.

Nếu item có correction/cancellation, cần reversal contribution hoặc update delta có kiểm old/new version. Không xóa contribution rồi cộng lại không transaction nếu có nhiều workers.

### 29.3. MAX timestamp không bảo đảm completeness

`MAX(updatedAt)` trông idempotent, nhưng nếu một item có timestamp 15:00 được lưu trước khi các items 14:59 hoàn tất, dùng MAX làm global watermark có thể khiến restart bỏ qua 14:59. Chỉ publish watermark khi **toàn bộ dữ liệu trong phạm vi watermark** đã durable; với partitions, tính safe boundary theo tất cả partitions.

### 29.4. Aggregate cuối là một pha cần checkpoint riêng

Một pipeline thường có:

```text
FETCH_AND_STAGE (per-page checkpoint)
   -> RECONCILE (dedup + completeness)
   -> AGGREGATE (deterministic from durable staging)
   -> PUBLISH_RESULT (idempotent artifact)
   -> DONE
```

Nếu cuối cùng cần gửi báo cáo sang object storage/partner API, `FETCH_DONE` chưa đồng nghĩa job hoàn tất. Lưu state/fencing/idempotency riêng cho finalize và publication để crash ở bước cuối không tạo nhiều reports.

## 30. Multi-partition jobs: checkpoint per shard, không dùng một token chung

Một đối tác cho phép phân vùng theo `region=VN/TH/SG` hoặc tenant IDs. Mỗi partition có cursor và trạng thái riêng:

```text
Job sync-orders-2026-12-11:
  VN -> cursor=vn-57, RUNNING
  TH -> cursor=th-63, DONE
  SG -> cursor=sg-41, PAUSED

Global: not DONE
```

### 30.1. Schema tham khảo

```sql
CREATE TABLE sync_partition_checkpoints (
    job_id        uuid NOT NULL,
    partition_id  text NOT NULL,
    next_cursor   text,
    has_more      boolean NOT NULL DEFAULT true,
    status        text NOT NULL,
    version       bigint NOT NULL DEFAULT 0,
    fence_token   bigint NOT NULL DEFAULT 0,
    lease_owner   text,
    lease_until   timestamptz,
    PRIMARY KEY (job_id, partition_id)
);
```

Khi restart SG, không cần fetch lại TH nếu TH đã DONE và snapshot/run contract cho phép. Nếu source yêu cầu một global snapshot consistency, mọi partitions phải cùng snapshot ID/upper bound, và nếu snapshot hết hạn có thể cần restart/reconcile cả run.

### 30.2. Không tính global progress bằng max cursor

Cursors thường opaque và không so sánh được. Tính progress bằng counts/status đã commit và estimate nếu API cho total; báo `estimated` thay vì “80% chính xác” khi total biến động.

Với time-window watermark, global safe watermark thường bị giới hạn bởi **partition chậm nhất** cộng visibility/lag policy, không phải `MAX(local timestamps)`. Không publish kết quả global đầy đủ khi vẫn có partition FAILED/PAUSED.

### 30.3. Parallelism chỉ dùng khi ranh giới độc lập

Các requests trong **một cursor chain** có dependency tuần tự. Parallelism hợp lệ khi:
- API cung cấp independent partition keys/tokens.
- Dữ liệu được phân vùng không overlap, hoặc sink dedup được overlap.
- Mỗi partition có lease/fence/checkpoint và bounded concurrency riêng.
- Aggregation và finalization có barrier trên toàn bộ partitions.

Không cho nhiều threads cùng ghi `sync_jobs.next_cursor` vì “worker pool lớn” khi chưa có partitioning semantics.

## 31. File/object storage checkpoints: giao dịch không còn nằm trong một DB

Một job có thể xuất 40.000 trang ra CSV/Parquet/object storage:

```text
Fetch page N
  -> Write N.tmp
  -> Verify row count/checksum
  -> Flush/sync if required by storage semantics
  -> Publish N.complete / object version
  -> Record manifest/checkpoint
```

### 31.1. Crash sau publish nhưng trước DB checkpoint

File N đã tồn tại, checkpoint còn ở N-1. Khi restart có thể ghi lại N. Dùng **deterministic file/object key** theo `(jobId, snapshotId, pageId)`, kiểm checksum/size và conditional create/versioned writes nếu backend hỗ trợ. Không dùng UUID random mới cho mỗi retry rồi tạo duplicate files.

### 31.2. Crash trước publish

Temp file có thể bị truncate; chỉ xem object/file là durable khi có completion marker hoặc manifest record hợp lệ. Có lifecycle/temp cleanup, quotas và checksums. Với filesystem, một thao tác rename atomic trên cùng filesystem **không tự chứng minh bytes đã fsync xuống storage**, cần hiểu durability semantics của OS; object store có contract riêng.

### 31.3. DB checkpoint và object store không có một transaction chung

Nếu DB checkpoint advance trước khi object publish, crash tạo **missing file**. Nếu object publish trước, crash có thể tạo replay. Thiết kế idempotent object publish, durable manifest/outbox và reconcile theo object key/checksum. Nếu dùng report cuối cùng, chỉ publish **một final manifest** sau khi mọi partitions/pages đã hoàn tất và được verify.

### 31.4. CSV append là bẫy sau crash

Nếu chỉ lưu `lastLineNumber` nhưng file append đã flush nửa dòng hoặc bytes cuối chưa durable, restart sẽ phá CSV. Dùng per-page immutable fragments rồi concatenate/finalize, hoặc lưu byte offset/checksum+durable fsync semantics. Không dựa vào stdout log “appended 500 records” làm checkpoint.

## 32. Bảo mật checkpoint và continuation URL

Checkpoint chứa hơn một số trang:

- Cursor có thể là signed bearer capability hoặc ràng buộc tenant.
- Next links có thể chứa query token và expiry.
- Query fingerprint/filter có thể bao gồm dữ liệu người dùng.
- Outbox/quarantine/aggregate có thể chứa PII.
- Resume cần xác thực lại quyền, partner scopes và secret version.

**Các biện pháp:**

1. Authorize `jobId`/tenant trên mọi resume/operator action.
2. Chỉ cho worker cập nhật job thuộc approved partner/partition.
3. Mã hóa cursor/payload nếu policy yêu cầu, giới hạn DB/backup access.
4. Không log raw cursor/signed next URL/API token vào metrics labels.
5. Validate query fingerprint, schema/API version và snapshot trước mọi resume.
6. Không persist raw `Authorization` hay Cookie; lấy credential mới từ secret manager.
7. Nếu next link là URL, kiểm exact HTTPS host/port/path/query, DNS/IP tại connect boundary, redirects và SSRF.
8. Không biến remote server response thành local filesystem path không được kiểm.
9. Manual reset/rewind checkpoint có audit/approver vì có thể tạo duplicate external effects.
10. Secret rotation/re-auth không được tự đổi tenant hoặc query scope của cursor cũ.
11. Có data retention, erase requests và backup consistency policy.

**Lưu ý:** TLS/mTLS xác minh peer nhưng không bảo đảm body/page đúng tenant/schema; dữ liệu phải được validate. Một token hợp lệ dưới tenant A không tự dùng được dưới tenant B.

## 33. Observability: progress thực khác progress đoán

Tách ba metric groups:

| Nhóm | Metric gợi ý | Ý nghĩa |
|---|---|---|
| Job | `sync.jobs.total{state}` | RUNNING/PAUSED/DONE/FAILED |
| Progress | `sync.pages.committed` | Trang đã commit bền vững |
| Progress | `sync.items.processed` | Items được duyệt, có thể gồm replay |
| Progress | `sync.items.unique_persisted` | Records/items thực có hiệu lực sau dedup |
| Progress | `sync.checkpoint.age_seconds` | Thời gian từ lần checkpoint thành công |
| Network | `sync.http.requests.total{status}` | Actual HTTP attempts, khác logical pages |
| Network | `sync.http.retry.total{reason}` | Các retries do 429/5xx/network |
| Network | `sync.http.page.duration` | Thời gian fetch/deserialize một page |
| DB | `sync.db.page_commit.duration` | Thời gian transaction |
| DB | `sync.checkpoint.cas_failed.total` | Stale version/fence/lease |
| Worker | `sync.lease.renew_failures` | Lost lease |
| Recovery | `sync.resume.total{cause}` | Sau restart/crash/manual |
| Recovery | `sync.replayed.pages.total` | Trang xử lý lại |
| Recovery | `sync.duplicate.items.total` | Item conflicts/dedup |
| Quality | `sync.quarantined.items.total` | Item bị quarantine |
| Quality | `sync.snapshot_mismatch.total` | Snapshot drift |
| Quality | `sync.cursor_expired.total` | Expired continuation token |
| Consistency | `sync.watermark.lag_seconds` | Chậm so với safe window |
| Aggregation | `sync.finalization.pending` | Fetch done nhưng chưa publish |

Đây là **metric names do bài đề xuất**, không tự có sẵn trong Spring/Resilience4j. Dùng bounded labels: `partner=orders`, `status_class=5xx`, `reason=cursor_expired`, `worker_pool=a`. **Không** dùng raw cursor, tenant ID, signed URL hoặc per-item ID làm labels high-cardinality.

### 33.1. Progress 99% không có nghĩa có thể đánh dấu DONE

Upstream totalCount có thể thay đổi, API chỉ biết một snapshot approximation hoặc mất đến vài phút để finalize. Hãy báo riêng:

```text
committedPages: 4807
committedItems: 2_403_500
estimatedTotalPages: 5000
snapshotStatus: VALID
jobState: RUNNING
finalization: NOT_STARTED
```

`estimatedTotalPages` không phải nguồn truth resume. Một DONE chỉ hợp lệ khi last page + all required side effects/finalization đã durable.

### 33.2. Correlation cho điều tra lỗi

Log sanitized có thể chứa `jobId` nội bộ, page ordinal, hash/fingerprint của cursor (không full token), `snapshotId` nếu không nhạy cảm, HTTP request ID của partner, checkpoint version và fence token. Dùng trace IDs để liên kết page fetch với DB commit. Đừng log raw body/PII/Authorization.

## 34. Thiết kế kiểm thử dựa trên crash points, không chỉ HTTP 200

Một kiểm thử tốt cần **HTTP stub thật + durable checkpoint store + sink**. Mock hàm `fetchPage` trả list rồi assert `processed=100` chỉ kiểm business loop, không kiểm network decode, restart, transaction hay connection errors.

### 34.1. Các điểm tiêm lỗi có chủ đích

```mermaid
flowchart TD
    A["Load C0"] --> B["HTTP GET P1"]
    B --> C["Decode + validate P1"]
    C --> D["Begin DB transaction"]
    D --> E["Upsert page items"]
    E --> F["Advance C0 -> C1"]
    F --> G["COMMIT"]
    G --> H["ACK to coordinator"]
    H --> I["GET P2"]
    B -. "Kill/reset" .-> X["Restart from durable state"]
    C -. "Kill/reset" .-> X
    E -. "Kill/rollback" .-> X
    F -. "Kill/rollback" .-> X
    G -. "Crash before ACK" .-> X
```

Test tối thiểu:

1. Crash trước HTTP response hoàn tất → no checkpoint advance.
2. Crash sau HTTP parse, trước DB transaction → reload C0.
3. Throw sau n-1 item UPSERT nhưng trước checkpoint → DB rollback cả page.
4. Throw sau checkpoint UPDATE nhưng trước COMMIT → rollback cả data và cursor.
5. Crash sau COMMIT nhưng trước coordinator nhận ACK → reload C1.
6. Restart đồng thời hai workers → chỉ một fence hợp lệ có thể commit.
7. Client refresh/retry same page → unique keys/version guard ngăn duplicates.
8. Cursor đã expire → FAILED/RECOVERY, không skip.
9. Quarantine one item → audit/ledger commit cùng cursor nếu policy cho phép.
10. Final page crash trước publish report → resume finalization/idempotent output.

### 34.2. Đếm network attempts, không dùng log làm nguồn truth

MockWebServer/WireMock có thể record HTTP requests:

```text
Response page 1: 200 + items [A,B] + next=C1
Response page 2: 200 + items [C,D] + next=C2
Response page 3: 200 + items [E]   + hasMore=false

Crash injection after P2 commit:
  expected durable cursor = C2
  restart first request uses cursor C2
  expected final unique items = A,B,C,D,E
```

Một API source không snapshot có thể trả response khác khi replay; để kiểm chính checkpoint mechanics, dùng **immutable fixture** trước, rồi bổ sung test source drift riêng.

### 34.3. Test concurrency bằng latches/fencing

Không dùng `Thread.sleep` tùy ý để “cố tạo race”. Dùng barrier/latch:

- A claim fence 41 và chờ trước commit.
- Hết lease bằng fake DB clock/test-controlled state.
- B claim fence 42, commit page.
- Release A và assert CAS update affected rows = 0, toàn transaction rollback.
- Assert cursor không lùi, không có duplicate durable records.
- B mất heartbeat → không thể commit page mới nếu fence đổi.

Một số logic dùng DB `clock_timestamp()` không dễ inject fake clock. Với integration test thật có thể điều chỉnh lease TTL ngắn trong test hoặc trực tiếp set lease expiry trong isolated test DB, nhưng cần latches/transaction synchronization để tránh flakes.

### 34.4. Định nghĩa chính xác expected result

`ProcessedCount=6` trên một job 5 unique items có thể hoàn toàn hợp lệ do replay. Kiểm **uniqueness/integrity** và checkpoint correctness, không nhất thiết ép HTTP fetch count bằng số trang trong mọi failure run. Phân biệt `attemptedItems`, `durablyAppliedItems` và `businessCommittedOutcomes`.

## 35. Runbook: một job đã chết, phải tiếp tục như thế nào?

Giả sử hệ thống báo:

```text
job_id: 6bd4-... (example)
tenant: tenant-A
partner: orders-api
state: RUNNING
lease_until: 2026-12-11T09:00:00Z (already expired)
last_committed_cursor: cursor-4807
pages_committed: 4807
last_success_at: 2026-12-11T08:58:12Z
last_error: pod_terminated
```

**Không** cập nhật trực tiếp `next_cursor = cursor-4808` chỉ vì log nói đã fetch page 4808. Thực hiện:

### Bước 1 — Đánh giá ảnh hưởng

- Job thuộc tenant/source/snapshot nào?
- Hệ thống cuối có nhận dữ liệu bằng DB transaction hay external API?
- Có external side effects cần reconciliation không?
- SLA cho phép replay hay phải chờ operator?
- Có job mới hơn đang thay thế job cũ không?

### Bước 2 — Đọc durable checkpoint và ownership

- Đọc `status, query_fingerprint, snapshot_id, next_cursor`.
- Đọc `lease_owner, lease_until, fencing_token, version`.
- Kiểm **job không DONE** và không bị admin CANCELLED.
- Nếu lease chưa hết hạn, không cướp job khi chưa có safe failover decision.
- Nếu lease hết hạn, claim bằng conditional update, tăng fence.

### Bước 3 — Kiểm nguồn/đích có còn phù hợp

- Credentials của partner có còn quyền?
- Cursor/snapshot còn hiệu lực theo API không?
- Query config vẫn có cùng fingerprint?
- API schema/transform version có thay đổi không?
- Bảng đích, unique constraints, permissions và storage capacity đủ không?
- Có sự cố upstream cần chờ `Retry-After` hay giải quyết trước không?

### Bước 4 — Giải quyết mọi UNKNOWN side effects

Nếu job đã POST sang external sink, query external operation ID/ledger; đánh dấu delivered khi đã xác nhận, hoặc dùng same idempotency key để retry theo contract. Không gọi lại side effects bằng UUID mới.

### Bước 5 — Tiếp tục từ committed cursor

Lấy `next_cursor` đúng row đã commit. Fetch một page, validate items/metadata. Không tự thay pageSize/filter/sort. Khi snapshot expired, chuyển sang recovery plan/overlap hoặc restart theo API thay vì đoán token.

### Bước 6 — Quan sát transaction và fence

Mỗi page commit phải kiểm CAS affected rows = 1. Nếu 0 rows, worker stale hoặc state đã thay đổi: **rollback** và dừng instance. Không cho một worker “cứ thử tiếp” sau khi mất ownership.

### Bước 7 — Kiểm tính đầy đủ

- Kiểm items/pages committed và current/upstream counts chỉ trong phạm vi snapshot có nghĩa.
- Kiểm duplicates từ ledger, missing item alerts và quarantine queue.
- Đối chiếu checksum/record version, window boundaries và tombstones khi có.
- Không tuyên bố dữ liệu đầy đủ nếu upstream live-offset không có snapshot guarantee.

### Bước 8 — Finalize đúng một lần theo semantics

Sau trang cuối, hoàn tất aggregate/reconciliation, publish kết quả idempotently và đánh dấu DONE khi mọi required effects đã durable. Nếu finalization thất bại, resume **pha finalization**, không reset pagination về đầu.

### Bước 9 — Audit và giữ bằng chứng

Lưu state transitions, checkpoint version/fence, sanitized HTTP error class, partner request IDs và timestamps. Không lưu raw cursor/Authorization/PII trong logs. Một operator rewind cần có lý do, phạm vi và phê duyệt.

### Bước 10 — Cải tiến sau sự cố

Nếu khối lượng replay quá lớn, giảm page/chunk size hoặc tăng checkpoint frequency. Nếu thường xuyên expired cursor, thương lượng snapshot TTL hoặc thiết kế incremental keyset/change feed. Nếu nhiều pods tranh lease, review scheduler ownership và heartbeat. Nếu backlog tăng, bổ sung quota/bulkhead, đừng chỉ tăng retry.

## 36. Diễn tập phục hồi: ba trang, ba thời điểm crash

Giả sử source snapshot cố định:

```text
P0(cursor=null):    [A:v1, B:v1] -> next=t1
P1(cursor=t1):      [C:v2, D:v1] -> next=t2
P2(cursor=t2):      [E:v1]       -> hasMore=false
```

Sử dụng PostgreSQL `sync_items` với unique `(tenant, partner, remote_id)` và `sync_jobs` checkpoint. Worker có fence 77.

### Diễn tập A — crash sau ghi items nhưng trước COMMIT

```text
BEGIN
  upsert A:v1, B:v1
  UPDATE checkpoint t1
  crash (transaction not committed)

Restart:
  checkpoint still null
  A/B not visible from rolled-back transaction
  fetch P0 again
  commit A/B + t1 atomically
```

**Kỳ vọng:** cuối job có A,B,C,D,E mỗi item một effect durable; P0 có thể fetch hai lần. Nếu A/B tồn tại trước restart trong khi t1 chưa commit, đó là bằng chứng transaction coupling bị sai (hoặc có external side effect).

### Diễn tập B — crash sau COMMIT trước khi nhận ACK

```text
BEGIN
  upsert A:v1, B:v1
  UPDATE checkpoint t1
COMMIT succeeds
network between DB/worker breaks before ACK

Restart:
  load checkpoint = t1
  first next request fetches P1
  A/B already durable
```

**Kỳ vọng:** không có duplicate. Nếu trước khi restart caller thấy exception, **không suy** DB commit đã rollback; đọc lại DB mới xác định outcome.

### Diễn tập C — external sink commit nhưng DB checkpoint chưa advance

```text
Worker -> external POST A with stable key job-42:A:v1
Sink commits A and response is lost
Worker crash before local checkpoint
Restart fetches P0 again
Worker sends POST A with SAME key
Sink returns prior result / deduplicates
Worker advances checkpoint after all effects durable
```

**Kỳ vọng:** external sink thực hiện đúng một business effect cho A. Nếu sink không có idempotency, phải reconcile theo business ID hoặc có workflow xử lý thủ công; test không được tuyên bố exactly-once.

### 36.1. Một integration test có thể assert điều gì?

```java
// Test sketch: harness owns a Postgres test DB and HTTP stub.
// Not a standalone runnable test without fixture classes.

@Test
void restartAfterCommittedPageResumesAtNextCursor() {
    harness.start("job-42");
    harness.failAfterDbCommitOnPage(1);

    assertThrows(
        SimulatedCrash.class,
        () -> harness.runUntilFailure("job-42"));

    assertEquals(
        "t1", harness.loadCommittedCursor("job-42"));

    harness.restart("job-42");
    harness.runToCompletion("job-42");

    assertEquals(
        Set.of("A", "B", "C", "D", "E"),
        harness.loadDurableRemoteIds("job-42"));

    assertEquals(
        "DONE", harness.loadJobStatus("job-42"));

    assertEquals(
        "t1", harness.firstCursorAfterRestart());
}
```

`harness` và `SimulatedCrash` là **test fixtures giả định** để chỉ rõ assertions. Test thật cần cùng code path production (RestClient/WebClient/HTTP client, PageCommitService, database transaction/lease). Đếm upstream requests riêng; không ép `requests == pages` trong mọi crash tests.

## 37. Những hiểu lầm và sự cố cần tránh

1. **“HTTP 200 nghĩa đã xử lý xong trang.”** Không: còn decode, validation và sink commit.
2. **“Đọc xong item cuối trong RAM là có thể save checkpoint.”** Không: effects phải durable.
3. **“Checkpoint trước giúp không đọc trang lại.”** Có thể **mất dữ liệu** nếu crash trước sink write.
4. **“Lưu dữ liệu trước checkpoint là đủ exactly-once.”** Không: crash giữa hai commits có thể replay; cần idempotent sink.
5. **“@Transactional bao được PostgreSQL và external POST.”** Không phải transaction phân tán tự động.
6. **“Giữ DB transaction mở trong lúc HTTP GET an toàn hơn.”** Không: kéo dài locks/connections và không atomic remote HTTP.
7. **“Page index là durable identity của một tập dữ liệu live.”** Không nếu inserts/deletes làm shift offset.
8. **“Offset+=pageSize luôn đúng.”** Chỉ nếu API contract quy định như vậy.
9. **“Items ít hơn limit nghĩa đã hết trang.”** Không phải với mọi cursor APIs.
10. **“Empty page với hasMore=true nghĩa DONE.”** Không: phải theo next token và contract.
11. **“Cursor là ID có thể tự giải mã.”** Không: opaque continuation tokens.
12. **“Cursor có thể dùng cho mọi filter/pageSize/tenant.”** Thường không; lưu query fingerprint.
13. **“Token hết hạn là trang cuối.”** Không: phải có recovery.
14. **“SnapshotId chỉ phục vụ metrics.”** Có thể là phần bắt buộc của resume point.
15. **“ETag của page bảo đảm snapshot của cả dataset.”** Không nếu API không có hợp đồng đó.
16. **“Chỉ lưu updatedAt là đủ.”** Không khi timestamp ties/late data.
17. **“Keyset không bao giờ trùng/bỏ sót.”** Không nếu sort key mutable/ordering không ổn định.
18. **“Max(updatedAt) đã durable nghĩa mọi record trước nó đã durable.”** Không.
19. **“Mọi delete sẽ xuất hiện trong list các records hiện có.”** Không: cần tombstones/reconciliation.
20. **“Trùng page là lỗi HTTP.”** Có thể là replay bình thường; sink cần idempotent.
21. **“Một unique remote_id đủ cho history event count.”** Không: cần event IDs/versions theo model.
22. **“Counter += pageSize có thể replay an toàn.”** Không: tổng bị nhân đôi.
23. **“Job DONE ngay khi không thấy nextCursor.”** Còn validation/finalization/side effects.
24. **“Two pods có cùng cursor nhưng không sao vì upsert idempotent.”** Có thể tranh checkpoint, cost, aggregation, external effects.
25. **“Lease expired thì stale worker chắc chắn đã dừng.”** Không: cần fencing.
26. **“CAS 0 rows là lỗi nhỏ có thể bỏ qua.”** Không: phải rollback.
27. **“SKIP LOCKED là giải pháp consistency cho mọi truy vấn.”** Không: phù hợp queue-like row claims.
28. **“Spring Batch ExecutionContext tự hiểu REST cursor.”** Không: reader phải implement state.
29. **“Thêm runTimestamp mới nghĩa restart cùng JobInstance.”** Có thể tạo JobInstance khác.
30. **“Reactive flatMap giữ thứ tự commit.”** Không với concurrency.
31. **“Mono completed tức durable DB commit trong mọi config.”** Chỉ khi publisher biểu diễn thật transaction lifecycle đúng.
32. **“JDK sendAsync xử lý xong khi HTTP future complete.”** Side effects async khác có thể chưa xong.
33. **“Timeout hủy request chắc chắn làm external side effect rollback.”** Không.
34. **“Connection pool chứa checkpoint.”** Không: connection là tài nguyên tạm.
35. **“Một global cursor cho ba partitions độc lập.”** Không: per-partition checkpoint.
36. **“Global watermark=max(partition watermarks).”** Có thể bỏ phần của partition chậm.
37. **“File rename + Postgres update là một atomic transaction.”** Không.
38. **“Log processed page=4812 là đủ cho restart.”** Không: phải durable checkpoint.
39. **“Mọi 401/403/429 nên retry tức thì.”** Không: phân loại và quota/backoff.
40. **“Raw nextLink từ partner luôn được tin.”** Không: kiểm SSRF/TLS/allowlist.
41. **“Có checkpoint thì không cần dedup.”** Không: lỗi/replay vẫn xảy ra.
42. **“Không phát lại HTTP requests là tiêu chuẩn đúng.”** Mục tiêu là **không mất dữ liệu và không nhân business effect** trong giới hạn hợp đồng.

## 38. Checklist triển khai production

- [ ] Chọn một logical job ID và scope `tenant/partner/dataset` bất biến.
- [ ] Biết chính xác API dùng page/offset/cursor/keyset/time-window/snapshot hay Link.
- [ ] Định nghĩa checkpoint là **next page to fetch after durable work**, không chỉ last page seen.
- [ ] Có query fingerprint gồm filters/sort/page size/API/transform version và identity scope khi cần.
- [ ] Không tự decode/biến đổi opaque cursor.
- [ ] Nếu dùng keyset, có total ordering với unique tie-breaker.
- [ ] Nếu dùng watermark, xử lý timestamp ties, late data, overlap và tombstones.
- [ ] Nếu dùng offset trên live dataset, có snapshot/reconciliation plan.
- [ ] Có snapshot ID, upperBound, TTL và recovery khi snapshot/token expired.
- [ ] Không suy DONE chỉ từ empty items hay page count estimate.
- [ ] Đặt terminal status chỉ sau final page/side effects/aggregation theo contract.
- [ ] Checkpoint ở store bền vững phục vụ restart trên node khác.
- [ ] Schema có status, version, lease owner, lease deadline và fence token.
- [ ] Mọi job claim/heartbeat/commit kiểm ownership/fence.
- [ ] Có transaction chung cho DB items + checkpoint nếu cùng DataSource.
- [ ] Không giữ DB transaction/row lock xuyên HTTP network wait.
- [ ] CAS update 0 rows ném exception và rollback.
- [ ] Upsert/ledger có stable business key/version chống replay.
- [ ] Không ghi đè newer record bằng older replay nếu source có version.
- [ ] Với external sink, có idempotency key/outbox/reconciliation.
- [ ] Quarantine item lỗi được ghi durable hoặc rollback cả page.
- [ ] Counters/aggregates không cộng lặp khi replay.
- [ ] Nếu aggregate cuối, có finalization checkpoint và idempotent publication.
- [ ] Mọi pages/partitions bắt buộc DONE trước global DONE.
- [ ] Multi-partition jobs có checkpoint/lease riêng, global watermark safe.
- [ ] Java HttpClient/RestClient/WebClient có TLS/SSRF/credentials/timeout/pool chính xác.
- [ ] Không follow nextLink/redirect ngoài approved host/port/IP.
- [ ] 429/5xx retry có quota/backoff/Retry-After và bounded attempts.
- [ ] Không retry permanent invalid cursor/schema error mãi.
- [ ] Có overall job deadline và graceful stop sau durable page boundary.
- [ ] Cursor và next links được bảo vệ như token nhạy cảm khi cần.
- [ ] Không log raw Authorization, signed URL, cursor, PII.
- [ ] Metrics phân biệt network attempt, page committed, item unique persisted.
- [ ] Alert checkpoint quá cũ, lease thất bại, cursor expired và mismatch snapshot.
- [ ] Test crash trước/sau database COMMIT và trước ACK.
- [ ] Test transaction rollback cả data và cursor khi một item lỗi.
- [ ] Test two workers/fencing, lease expiry và CAS conflict.
- [ ] Test cursor/offset/empty page/same token/expired token.
- [ ] Test source insert/delete/update giữa pages và snapshot contract.
- [ ] Test rate-limit, Retry-After, timeout, response body truncated và cancellation.
- [ ] Test external sink UNKNOWN outcome và same idempotency key.
- [ ] Test output files/object manifests/checksum và finalization replays.
- [ ] Test resume với query fingerprint mismatch → fail closed.
- [ ] Có operator runbook để pause/resume/reset và reconcile với audit.

## 39. Câu hỏi và bài tập tự kiểm tra

1. Checkpoint khác `lastCursor` trong biến Java thế nào?
2. Vì sao “đã nhận HTTP 200” chưa đủ để advance checkpoint?
3. Kịch bản crash nào khiến checkpoint **trước** sink write làm mất dữ liệu?
4. Vì sao sink write **trước** checkpoint có thể tạo duplicate?
5. Atomic transaction giải quyết cửa sổ crash nào khi data và checkpoint cùng DB?
6. Vì sao database COMMIT ACK bị mất khiến client không biết outcome?
7. Phân biệt at-least-once HTTP fetching và effectively-once durable effects.
8. Opaque cursor có nên decode để suy record offset không?
9. Nên lưu next cursor hay cursor đã dùng cho page vừa xử lý? Trong trường hợp subpage resume thì sao?
10. Nếu page rỗng mà hasMore=true, ứng dụng nên làm gì?
11. Vì sao nextCursor=null phải phân biệt initial vs DONE?
12. Offset bị ảnh hưởng bởi insert/delete giữa các pages ra sao?
13. Keyset cần stable total ordering và tie-breaker nào?
14. Vì sao chỉ checkpoint `updatedAt` bỏ sót records có cùng timestamp?
15. Overlap window + dedup bảo vệ được vấn đề nào và còn giới hạn gì?
16. Snapshot ID/TTL liên quan gì tới cursor checkpoint?
17. Khi cursor expired, vì sao không thể tự đánh dấu DONE?
18. Query fingerprint cần chứa những thành phần nào?
19. Nếu một page có 500 records nhưng DB chỉ commit 499, có thể advance không?
20. Khi nào nên quarantine item lỗi thay vì rollback page?
21. Vì sao một `ON CONFLICT DO UPDATE` không có version check có thể ghi đè dữ liệu mới?
22. Checkpoint CAS 0 affected rows phải xử lý thế nào?
23. Lease khác fencing token ở mục đích bảo vệ gì?
24. Khi worker A hết lease rồi tiếp tục sau khi B claim, fence chặn điều gì?
25. `FOR UPDATE SKIP LOCKED` phù hợp queue claims hay analytical results? Vì sao?
26. Vì sao `@Transactional` không bao được external POST?
27. Outbox có tạo external exactly-once mà không cần idempotency không?
28. Idempotency key phải được tạo theo HTTP attempt hay logical item?
29. Một aggregate `totalAmount += x` cần ledger/derivation nào để replay an toàn?
30. Global watermark khi partitions có tiến độ khác nhau tính thế nào?
31. `Spring Batch ItemStream.update` được dùng làm gì, có tự hiểu cursor không?
32. Tại sao JobParameters sai có thể tạo JobInstance mới thay vì restart?
33. Trong WebClient, vì sao flatMap concurrent nguy hiểm cho checkpoint?
34. Khi dùng JdbcTemplate trong Mono, vì sao cần boundedElastic hoặc architecture khác?
35. Retry-After có thể được biểu diễn theo mấy dạng?
36. Khi HTTP read timeout giữa body, checkpoint có được advance không?
37. Nếu stage file đã được publish nhưng DB cursor chưa advance, recovery nên làm gì?
38. Một full next URL trong Link header cần những kiểm tra bảo mật nào?
39. Đề xuất test crash sau DB COMMIT nhưng trước ACK, nêu expected cursor.
40. Đề xuất test chạy hai workers cùng job, sử dụng fence 41 và 42.
41. Thiết kế workflow snapshot cursor TTL 30 phút nhưng job dài 4 giờ; cần hỗ trợ API gì?
42. Thiết kế backfill 10 triệu rows qua 3 regions, per-partition checkpoint và finalization.
43. Phân biệt “processed 1.000 items” với “1.000 unique durable items” trong metrics.
44. Hãy viết pseudocode transaction có upsert, quarantine và CAS checkpoint chung một DB.
45. Viết runbook xử lý `HTTP 410 cursor expired` sau khi đã commit 4.807 pages.
46. Khi nào nên chọn Spring Batch thay vì custom checkpoint table?
47. Vì sao một cursor có snapshot ID không tự đảm bảo external sink transaction atomic?
48. Hãy giải thích giới hạn “exactly-once” khi có network timeout và external API không idempotent.
49. Đề xuất giải pháp khi source chỉ có live offset pagination nhưng business yêu cầu không thiếu dữ liệu.
50. Lập test plan xác nhận job kết thúc có 5 IDs độc nhất dù P1/P2 có thể fetch lặp khi crash.

## 40. Tài liệu tham khảo chính thức

- **Spring Batch — Domain Language:** `JobInstance`, `JobExecution`, `StepExecution` và `ExecutionContext`. https://docs.spring.io/spring-batch/reference/domain.html
- **Spring Batch — ItemStream:** `open/update/close`, update ExecutionContext tại commit points. https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html
- **Spring Batch — Configuring a Job:** restartability, JobParameters và JobInstance semantics. https://docs.spring.io/spring-batch/reference/job/configuring-job.html
- **Spring Framework — Rest Clients:** RestClient `retrieve`, error handling, request factory, HTTP interface. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient, Exchange:** `exchangeToMono`/`exchangeToFlux` và response body lifecycle. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — Transaction Management:** `@Transactional` và transaction manager boundaries. https://docs.spring.io/spring-framework/reference/data-access/transaction.html
- **Spring Framework — Proxying Mechanisms:** class/method `final` và proxy self-invocation limitations. https://docs.spring.io/spring-framework/reference/core/aop/proxying.html
- **Java SE 17 — HttpClient:** Java HTTP request/response, synchronous/asynchronous send. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — HttpRequest.Builder:** per-request timeout, URI, headers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Project Reactor — Flux API:** `concatMap`, `flatMap`, `expand` và ordering/concurrency semantics. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html
- **Project Reactor — Mono API:** deferred publishers, cancellation/completion và reactive orchestration. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **PostgreSQL — INSERT / ON CONFLICT:** idempotent UPSERT and conflict handling. https://www.postgresql.org/docs/current/sql-insert.html
- **PostgreSQL — UPDATE / RETURNING:** conditional checkpoint CAS. https://www.postgresql.org/docs/current/sql-update.html
- **PostgreSQL — SELECT locking:** `FOR UPDATE` và `SKIP LOCKED` queue-like use cases. https://www.postgresql.org/docs/current/sql-select.html
- **PostgreSQL — Explicit Locking:** row locks, transaction lifetime. https://www.postgresql.org/docs/current/explicit-locking.html
- **PostgreSQL — Transaction Isolation:** isolation levels, retries/serialization semantics. https://www.postgresql.org/docs/current/transaction-iso.html
- **AWS S3 — ListObjectsV2:** `ContinuationToken`, `NextContinuationToken`, `IsTruncated`, directory bucket ordering differences. https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html
- **RFC 8288 — Web Linking:** `Link` relations, ví dụ `rel=next`. https://www.rfc-editor.org/rfc/rfc8288
- **RFC 9110 — HTTP Semantics:** GET, HTTP status codes, `Retry-After`, conditional requests. https://www.rfc-editor.org/rfc/rfc9110
- **Resilience4j — Retry:** bounded retry policies và exception classification trong HTTP clients. https://resilience4j.readme.io/docs/retry
- **OWASP — SSRF Prevention Cheat Sheet:** outbound URL validation khi API trả next links/redirects. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

**Ghi nhớ:** Checkpoint phải mang nghĩa **“mọi dữ liệu trước vị trí này đã durable theo contract”**, không phải “HTTP GET gần nhất thành công”. Với paging theo cursor, lưu **next token opaque cùng query fingerprint/snapshot**, và chỉ advance sau khi **page processing đã commit**. Khi dữ liệu và checkpoint cùng database, đặt **idempotent upsert + checkpoint CAS/fence trong một transaction ngắn**; với external sink dùng **idempotency/outbox/reconciliation** vì không có atomicity tự động. Thiết kế để **chịu replay, không skip**, kiểm snapshot drift/token expiry, bảo vệ lease/fencing và kiểm crash ở mọi thời điểm. Mục tiêu là tiếp tục được sau lỗi **không mất dữ liệu và không nhân side effects**, chứ không phải ngăn mọi HTTP request lặp.
