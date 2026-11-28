# Thiết kế quy trình xuất dữ liệu dài với tiến độ và kết quả tải xuống

## 1. Tình huống: xuất hàng triệu giao dịch nhưng HTTP không thể chờ vô hạn

Một nền tảng thương mại điện tử cung cấp API cho các nhà bán hàng tải lịch sử đơn hàng để đối soát với ERP. Một nhà bán hàng có **15 triệu đơn** cần xuất file CSV theo khoảng thời gian và trạng thái. Nếu làm tất cả trong một request:

```http
GET /v1/orders/export?from=2026-01-01&to=2026-12-01 HTTP/1.1
Authorization: Bearer <access-token>
```

server có thể phải quét nhiều partitions, join dữ liệu và tạo file hàng gigabyte. Reverse proxy, client, load balancer, database và HTTP socket đều có **thời gian chờ hữu hạn**. Một lần mất kết nối không có nghĩa công việc phía server chưa thực hiện; retry có thể gây thêm một lần quét tốn kém.

Đề xuất tốt hơn là coi **export như một công việc bất đồng bộ có vòng đời**, sau đó tạo **artifact có thể tải**:

```text
POST tạo export job     → 202 Accepted + job/operation ID
GET theo dõi trạng thái → queued / running / succeeded / failed / cancelled
GET metadata artifact   → kích thước, định dạng, checksum, thời hạn
GET download endpoint   → tệp bytes hoặc redirect đến URL tải có hạn
DELETE/cancel (nếu có)  → yêu cầu hủy trước khi hoàn tất
```

Không nên hiểu `202 Accepted` là “file đã sẵn sàng”. Một API trả `202` nhưng không có cách truy xuất trạng thái hoặc kết quả sẽ bắt consumer đoán thời điểm hoàn tất và rất khó xử lý khi có lỗi.

Bài này thuộc chương **Tình huống tổng hợp và rà soát hợp đồng API** trong module `INTEGRATION_API_FUNDAMENTALS`, hướng đến thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: request-response, dữ liệu trao đổi, HTTP statuses, lỗi, versioning và compatibility, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và nhu cầu tích hợp. Các endpoint, identifiers và thời gian trong ví dụ là **giả định phục vụ học tập**, không phải đặc tả của một dịch vụ thật.

**Mục tiêu thiết kế:** consumer có thể **yêu cầu một export duy nhất, biết chính xác trạng thái, phát hiện thất bại, tải artifact đúng quyền, khôi phục khi bị ngắt và kiểm chứng dữ liệu có đầy đủ hay không**, kể cả khi xử lý kéo dài hơn lifetime của một kết nối HTTP.

## 2. Thu thập yêu cầu trước khi chọn endpoint

Một bài review phải nêu **business requirements và non-functional requirements** thay vì bắt đầu bằng tên phương thức HTTP:

| Nhóm | Câu hỏi cần làm rõ | Quyết định minh họa |
| --- | --- | --- |
| **Đối tượng xuất** | Orders, invoices hay events? Tenant nào? | Orders của chính merchant đã xác thực. |
| **Filter** | Khoảng thời gian, trạng thái, trường dữ liệu, timezone? | `createdAt` theo UTC instant, khoảng [from, to). |
| **Định dạng** | CSV, NDJSON, Parquet, ZIP? | CSV UTF-8 mặc định; NDJSON opt-in nếu được hỗ trợ. |
| **Khối lượng** | Bao nhiêu rows/bytes, p95/p99 thời gian? | Tối đa theo chính sách quota/cost đã công bố. |
| **Tính nhất quán** | Snapshot cố định, watermark hay dữ liệu “live”? | Snapshot tại mốc nhận job nếu storage hỗ trợ. |
| **Tiến độ** | Có biết chính xác tổng số bản ghi? | Phase + counters; percentage chỉ khi mẫu số đáng tin. |
| **Bảo mật** | Ai được tạo, xem, hủy và tải? | Principal/tenant/resource-level authorization. |
| **Độ tin cậy** | Client timeout, worker crash, storage outage? | Idempotent submit + durable job + retry/recovery. |
| **Tải xuống** | Browser, server-to-server, file lớn, resume? | HTTPS, streaming, kiểm Range/HEAD nếu được hỗ trợ. |
| **Thời hạn** | Job metadata và file còn bao lâu? | Có `expiresAt`/retention policy và trạng thái expired. |
| **Quan sát** | Người dùng/support biết lỗi ở đâu? | Operation ID, progress phase, stable error code. |
| **Chi phí** | Có giới hạn jobs/tenant, concurrent downloads? | Quota/rate/concurrency/storage controls. |

### 2.1. Phải phân biệt loại export

Một báo cáo tài chính chính thức có thể đòi **snapshot, totals, checksum và reconciliation**. Một bản xuất tạm để phân tích dữ liệu có thể chấp nhận eventual consistency, estimated count và không cần chứng minh exactly-once record inclusion. Không được dùng một cụm từ “export thành công” cho các mức cam kết rất khác nhau.

### 2.2. Định nghĩa “hoàn thành” trước khi viết code

Với bài này, `succeeded` nghĩa:

1. Quy trình đọc dữ liệu theo scope và consistency policy đã kết thúc.
2. File đã được ghi và **finalize bền vững** ở storage.
3. Có metadata artifact có thẩm quyền (key, size, digest, format, timestamps).
4. Download mechanism đã sẵn sàng theo policy cho caller có quyền.

Nếu chỉ xử lý xong database query nhưng upload file mới được 80%, **job chưa succeeded**. Nếu download link có thể hết hạn sau thành công, job vẫn có thể thành công nhưng **quyền truy cập artifact/retention** là trạng thái khác.

## 3. Phân rã thành ba tài nguyên: export job, progress và artifact

Không nhất thiết tạo ba endpoints tách biệt cho mọi trường, nhưng khái niệm cần rõ:

| Khái niệm | Ví dụ ID | Trách nhiệm | Lifetime |
| --- | --- | --- | --- |
| **Export job / operation** | `exp_01J...` | Ý định đã nhận, owner, filter, status, lỗi, tiến độ. | Từ accepted đến khi metadata hết retention. |
| **Artifact / export result** | `art_01J...` | Manifest/tệp hoàn chỉnh: format, checksum, size, row count. | Chỉ tồn tại sau finalize; hết hạn theo policy. |
| **Download authorization** | Token ngắn hạn hoặc session bearer | Cho phép đọc artifact trong điều kiện cụ thể. | Thường ngắn hơn lifetime metadata/file. |

**Sai lầm:** coi `jobId` là một mật khẩu. ID không thay object-level authorization. Ngay cả khi IDs khó đoán, server phải ràng buộc job/artifact với principal, tenant và permissions.

### 3.1. Kiến trúc tham khảo

```mermaid
flowchart LR
    C["Consumer / ERP / UI"] --> A["Authenticated Export API"]
    A --> DB["Job & idempotency store"]
    DB --> Q["Durable queue / outbox"]
    Q --> W["Export workers"]
    W --> R["Snapshot/query source"]
    W --> S["Private object storage"]
    W --> DB
    A --> S
    A --> C
    S --> D["Authorized download path"]
    D --> C
```

Trong triển khai thực tế, download path có thể là **API stream proxy** hoặc **presigned URL** tới private object storage/CDN được kiểm soát. Sơ đồ không ám chỉ export API được quyền công khai bucket hoặc tin request URL do client tự cung cấp.

### 3.2. Hợp đồng trách nhiệm giữa các tầng

```text
API:
  validate input & permissions, create durable job, expose state,
  authorize and issue download access

Job store:
  durable state, idempotency binding, leases/fencing, audit timestamps

Worker:
  read scoped dataset, enforce consistency policy, serialize,
  publish progress, finalize artifact, record outcome

Object storage:
  private bytes, integrity/size, lifecycle retention

Consumer:
  keep job ID, poll/backoff, distinguish terminal states,
  download bytes, validate/checkpoint, handle expiry
```

## 4. Tạo job: dùng POST với request thể hiện ý định bất biến

Ví dụ:

```http
POST /v1/export-jobs HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: erp-closeout-2026-11

{
  "resource": "orders",
  "format": "csv",
  "filter": {
    "createdFrom": "2026-11-01T00:00:00Z",
    "createdBefore": "2026-12-01T00:00:00Z",
    "statuses": ["confirmed", "shipped"]
  },
  "columns": [
    "id", "externalOrderId", "createdAt",
    "status", "totalMinor", "currency"
  ]
}
```

### 4.1. Vì sao POST thay vì GET tạo công việc?

`GET` theo HTTP semantics là **safe method**, không nên tạo một tác vụ dài tốn tài nguyên với side effect như một ý định mới không được caller biết. `POST` phù hợp để yêu cầu tạo job. Sau đó `GET` đọc job và tải file.

Không có nghĩa mọi `GET` đều không tiêu tài nguyên; đọc dữ liệu vẫn có chi phí. Điều quan trọng là **không lạm dụng GET để “submit” một công việc**, làm proxy/pre-fetcher/crawler có thể vô tình khởi chạy.

### 4.2. Filter cần được chuẩn hóa theo contract, không thay ý định

- `createdFrom` inclusive, `createdBefore` exclusive: [from, before). Hai bounds là **UTC instants**, không dùng local date mơ hồ.
- `statuses` chỉ nhận những giá trị allowlist; empty list nghĩa gì phải công bố, không tự đổi thành “mọi trạng thái”.
- `columns` là allowlist trường public, quyền có thể khác giữa merchant/admin; tuyệt đối không nhận SQL expression làm column.
- Nếu `format="csv"`, thống nhất encoding, delimiter, header, quoting, line endings và escaping.
- Không nhận `tenantId` trong body làm nguồn xác thực; dataset scope lấy từ principal.
- Request nên được lưu thành **immutable normalized export specification** để worker không chạy query khác khi settings mặc định thay đổi.

### 4.3. Không nhận arbitrary SQL hoặc URL

```json
{"resource":"orders","query":"SELECT * FROM users","callbackUrl":"http://127.0.0.1"}
```

Một thiết kế “linh hoạt” cho client gửi SQL raw hoặc địa chỉ bất kỳ thường tạo rủi ro injection, SSRF, data exfiltration và chi phí không giới hạn. Nếu cần một ngôn ngữ filter nâng cao, phải có parser, allowlist, cost estimation và authorization cho từng trường/operation.

## 5. `202 Accepted`: response của việc nhận job, chưa phải result

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/export-jobs/exp_01JABC
Retry-After: 5
Cache-Control: no-store
X-Request-ID: req-8fd

{
  "id": "exp_01JABC",
  "resource": "orders",
  "status": "queued",
  "createdAt": "2026-11-27T09:00:00Z",
  "statusUrl": "/v1/export-jobs/exp_01JABC"
}
```

**Điều provider cam kết khi trả `202`:** yêu cầu đã được tiếp nhận theo policy và có cách kiểm tra tiếp. `202` là **noncommittal**: HTTP không tự gửi một status mới khi công việc kết thúc. Nếu job chỉ tồn tại trong RAM và có thể mất ngay khi process restart, cần xem lại mức durability đã hứa.

### 5.1. `Location` nên trỏ tới đâu?

Ở ví dụ, `Location` trỏ tới **job resource**, không trỏ tới file chưa có. Không có nghĩa `Location` trong mọi `202` buộc phải có hoặc luôn là monitor URL; đây là **lựa chọn contract của API** và cần tài liệu. Có thể trả `statusUrl` trong body để SDK dễ dùng, nhưng nếu trả cả hai phải nhất quán.

### 5.2. Vai trò của `Retry-After`

Header `Retry-After: 5` ở ví dụ là một **gợi ý client đợi tối thiểu theo policy** trước khi kiểm lại; nó không có nghĩa job chắc chắn thành công sau 5 giây. Với responses khác, `Retry-After` có thể là HTTP-date; client cần parse đúng dạng nếu sử dụng.

### 5.3. `201 Created` có dùng được không?

Một số API chọn `201` khi **job resource đã được tạo ngay**; nếu contract phân biệt job creation và processing, điều này có thể phù hợp. Tuy nhiên `201` có thể khiến client nhầm business export đã hoàn tất. Bài này **chủ động chọn `202`** để nhấn mạnh async execution; việc chọn status phải dựa trên semantics được công bố và nhất quán với consumers.

## 6. Mô hình vòng đời: state machine rõ, không chỉ một boolean `done`

Một state machine gợi ý:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: worker claims job
    queued --> cancelling: cancel requested
    running --> cancelling: cancel requested
    running --> succeeded: artifact finalized
    running --> failed: terminal processing failure
    cancelling --> cancelled: cancellation acknowledged
    cancelling --> succeeded: completion won race
    queued --> failed: terminal admission/worker failure
    succeeded --> expired: artifact retention elapsed
    failed --> expired: metadata retention elapsed
    cancelled --> expired: metadata retention elapsed
```

Đây là **một state model minh họa**, không phải tập trạng thái bắt buộc do HTTP quy định. Provider có thể dùng `cancel_requested` và phân biệt `expired` của artifact với job metadata; quan trọng là định nghĩa rõ mọi observable transitions và guards.

### 6.1. State invariants

- `queued`: job đã được ghi bền nhưng chưa xử lý dữ liệu.
- `running`: worker đang tạo artifact; file tạm/chưa finalize **không được public**.
- `cancelling`: provider đã nhận yêu cầu hủy, nhưng kết quả cuối **chưa chắc cancelled**.
- `succeeded`: artifact đã finalize, có manifest hợp lệ và được phép download nếu chưa hết retention.
- `failed`: một lỗi terminal được ghi lại với error code an toàn; không có “success file” giả.
- `cancelled`: không còn xử lý business job theo policy; cleanup temporary artifacts theo lịch.
- `expired`: quyền truy cập theo retention đã chấm dứt; không nên cấp link mới.

### 6.2. Không ghi `succeeded` trước khi file bền vững

Một bug nghiêm trọng:

```text
Worker: set job.status = succeeded
Worker: start uploading file
Worker: upload crashes
Client: GET job → succeeded
Client: GET download → 404
```

Trật tự đúng là **write temporary object → finalize/make durable → verify manifest → commit succeeded reference**, với recovery/compensation nếu không thể transaction atomically giữa database và object storage.

### 6.3. Terminal khác retryable worker attempt

Worker có thể gặp timeout rồi retry attempt; job chưa chắc `failed` ngay. API có thể giữ `running` và báo retrying phase, hoặc trở lại `queued` theo contract. Chỉ khi retry budget/deadline/policy thất bại mới kết thúc `failed`; client không nên thấy status nhấp nháy tùy ngẫu nhiên từng attempt.

## 7. Tiến độ: định nghĩa rõ “đã làm bao nhiêu” và mức độ chắc chắn

Một thiết kế dễ sai là luôn hiển thị “75%” dù provider **không biết tổng dữ liệu cần quét**.

### 7.1. Những phase có thể quan sát

```text
queued
planning           (validate scope, snapshot/cost)
extracting         (query và serialize rows)
uploading          (finalize bytes trong object storage)
verifying          (digest/manifest/permissions)
succeeded
```

Các phase là **metadata vận hành**, không nên ép business domain phải có đúng ngần ấy states. Consumer có thể hiển thị mô tả thay vì tính toán mỗi phase thành một phần trăm tùy tiện.

### 7.2. Tiến độ theo rows

```json
{
  "phase": "extracting",
  "units": "rows",
  "completed": 325000,
  "total": 1000000,
  "totalAccuracy": "estimated",
  "percent": null
}
```

Trong ví dụ, `total` chỉ là **ước lượng**; nếu có late-arriving rows, filter thay đổi hoặc count theo hệ ngoài, 325000/1000000 có thể không phản ánh đúng completion percentage. Trả `percent:null` khi không đủ cơ sở là **trung thực hơn** một con số chính xác giả.

### 7.3. Tiến độ theo bytes

```json
{
  "phase": "uploading",
  "units": "bytes",
  "completed": 104857600,
  "total": 209715200,
  "totalAccuracy": "exact",
  "percent": 50
}
```

Ở đây `percent` chỉ đúng cho **phase upload**, không phải toàn bộ job. Nếu client hiển thị “export 50%” mà không nói “upload 50%”, người dùng có thể hiểu sai khi còn bước verify hoặc query phía sau.

### 7.4. Quy tắc progress API nên công bố

1. `completed` không âm; trong một phase/attempt, nên tăng hoặc có cách giải thích reset.
2. `total` có thể `null` khi không xác định; `totalAccuracy` là `exact/estimated/unknown`.
3. Nếu total exact và cùng scope, `completed ≤ total`; counters cho retry attempts phải phân biệt rows processed và rows published.
4. Không dùng progress của attempts cộng dồn thành row count của artifact khi có replay.
5. Phần trăm nếu có phải có **mẫu số** và ý nghĩa rõ; không cố tạo 100% trước khi finalize.
6. `lastUpdatedAt` để client biết tiến độ stale, nhưng stale không tự chứng minh job chết.
7. `status` terminal có thẩm quyền hơn `percent`: một job failed ở 99% vẫn là failed.

## 8. `GET /export-jobs/{id}`: representation vừa cho máy vừa cho người

```http
GET /v1/export-jobs/exp_01JABC HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "exp_01JABC-v9"
Cache-Control: private, no-store

{
  "id": "exp_01JABC",
  "status": "running",
  "phase": "extracting",
  "createdAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:10Z",
  "updatedAt": "2026-11-27T09:02:15Z",
  "progress": {
    "units": "rows",
    "completed": 325000,
    "total": 1000000,
    "totalAccuracy": "estimated",
    "percent": null
  },
  "result": null,
  "error": null
}
```

### 8.1. `200` ở monitor không nghĩa business success

`GET` thành công trong việc trả **job representation**, ngay cả khi `status:"failed"`. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "exp_01JABC",
  "status": "failed",
  "phase": "extracting",
  "completedAt": "2026-11-27T09:05:00Z",
  "progress": null,
  "result": null,
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Không thể hoàn tất bản xuất",
    "retryable": true
  }
}
```

`error.retryable:true` ở đây nghĩa **một lần gửi yêu cầu export mới có thể hợp lý**, không khẳng định retry lại job ID cũ sẽ tự chạy lại, và không có nghĩa nên retry ngay không giới hạn. API phải tài liệu hóa `retryable` là gợi ý cho consumer, và quyền quyết định nằm ở policy/quota/reconciliation.

### 8.2. Không cho client sửa progress

`GET` chỉ đọc; caller không được `PATCH job.progress=100` hoặc `status=succeeded`. Các status writes thuộc worker/operation manager có identity riêng. Tách job representation public khỏi DB record còn chứa internal storage key, worker lease và tenant secrets.

## 9. Polling: interval, conditional GET, backoff và deadline

Consumer có thể poll:

```text
POST export → 202 + id exp_01JABC
wait 5 seconds
GET export-job → queued
wait 5 seconds
GET export-job → running, progress updated
wait 10 seconds
GET export-job → succeeded
GET result/download metadata → download
```

Một client đúng cần tránh:

- Gửi GET mỗi 50 ms cho hàng ngàn jobs gây thundering herd.
- Dừng sau một lần `503` rồi coi job thất bại business.
- Gọi lại `POST` mỗi lần chờ vì không lưu job ID.
- Chờ vô hạn mà không có deadline/cancellation.
- Retry `401/403` như transient resource errors.
- Dùng `percentage===100` thay cho `status==="succeeded"`.

### 9.1. Conditional GET và ETag

Nếu provider hỗ trợ validator/revalidation:

```http
GET /v1/export-jobs/exp_01JABC HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "exp_01JABC-v9"
```

Theo HTTP conditional request semantics, khi representation phù hợp vẫn chưa đổi, provider có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "exp_01JABC-v9"
Cache-Control: private, no-store
```

**`304` không chứa body job mới**, không tương đương `status:"queued"` hay `items:[]`. Nếu dùng `Cache-Control: no-store` như ví dụ, client không nên dựa vào một cache HTTP thông thường để dùng lại representation; ứng dụng có thể có logic lưu state cũ ở memory theo contract, nhưng cần phối hợp **policy caching thực tế**. Một thiết kế tối ưu network hơn có thể dùng `Cache-Control: private, no-cache`, cho phép lưu nhưng yêu cầu revalidate, sau khi đã đánh giá quyền và privacy. Không quảng bá ETag như tối ưu nếu chính policy không cho client lưu state có ích.

### 9.2. Poll frequency phải có giới hạn

Kết hợp gợi ý server (`Retry-After` hoặc `pollAfterSeconds` nếu contract có), exponential backoff có jitter, max interval, max attempts/total deadline, và rate quota. `429` từ monitor phải được xử lý riêng, không nên kích hoạt nhiều client retry đồng loạt ngay.

### 9.3. Từ trạng thái client sang UX

| Job status | UI/consumer nên làm gì? |
| --- | --- |
| `queued` | Hiển thị “Đang chờ xử lý”, có thể hủy. |
| `running` | Hiển thị phase, rows/bytes đã xử lý nếu có ý nghĩa. |
| `cancelling` | Hiển thị “Đang yêu cầu hủy”, không hứa hủy chắc chắn. |
| `succeeded` | Đọc manifest và bắt đầu tải theo quyền. |
| `failed` | Cho biết lỗi và hướng gửi lại/sửa request theo code. |
| `cancelled` | Thông báo không còn export; không giả có file. |
| `expired` | Hết hạn, đề nghị tạo job mới nếu người dùng có quyền. |

## 10. Manifest của kết quả: một file tải được phải có bằng chứng

Sau khi `succeeded`:

```http
GET /v1/export-jobs/exp_01JABC HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "id": "exp_01JABC",
  "status": "succeeded",
  "phase": "complete",
  "completedAt": "2026-11-27T09:04:00Z",
  "progress": {
    "units": "rows",
    "completed": 1000000,
    "total": 1000000,
    "totalAccuracy": "exact",
    "percent": 100
  },
  "result": {
    "artifactId": "art_01JDEF",
    "format": "csv",
    "mediaType": "text/csv",
    "fileName": "orders-2026-11.csv",
    "sizeBytes": 2147483648,
    "rowCount": 1000000,
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "downloadUrl": "/v1/export-jobs/exp_01JABC/download",
    "expiresAt": "2026-12-04T09:04:00Z"
  },
  "error": null
}
```

`sha256` trong ví dụ là **chuỗi hex 64 ký tự minh họa hình dạng**, không phải SHA-256 thật của file hai gigabyte. Một API production phải trả digest tính từ chính bytes artifact hoặc loại bỏ field nếu không tính/không cam kết; không coi chuỗi trong example là bằng chứng integrity.

### 10.1. Metadata phải giải thích được cho consumer

- `artifactId` là ID của một kết quả cụ thể; không đồng nhất với job ID.
- `sizeBytes` là kích thước **bytes artifact hoàn chỉnh**, không phải memory estimate lúc job chạy.
- `rowCount` là số **data records**; CSV header row có được tính hay không phải công bố (ví dụ không tính).
- `sha256` là digest của **toàn bộ byte stream có thể tải** (compressed hay uncompressed? định nghĩa rõ). Nếu file được ZIP/gzip, phải nêu digest của representation nào.
- `expiresAt` là thời gian kết quả bị thu hồi theo retention, **khác** thời hạn presigned URL.
- `fileName` chỉ là gợi ý trình bày, không phải storage key và không được dùng để kiểm quyền.

### 10.2. Không cam kết row count exact nếu nguồn chưa có snapshot

Nếu query nguồn luôn thay đổi, `rowCount` có thể chính xác cho **artifact đã tạo** nhưng không phản ánh “mọi order tồn tại ở thời điểm consumer tải”. Phải phân biệt **count trong file** với **tính đầy đủ của tập dữ liệu theo snapshot/watermark**.

### 10.3. Tải thất bại không nhất thiết làm job failed

Job `succeeded` và artifact bền vững có thể vẫn thành công khi **một client** đang tải bị ngắt mạng. Consumer có thể tải lại/range resume. Không chuyển job về `failed` chỉ vì một download attempt từ một client thất bại. Nếu file bị mất hoặc digest mismatch tại storage, đó lại là sự cố server cần đánh dấu artifact unavailable/corrupt theo policy và cảnh báo.

## 11. Hai chiến lược download: qua API hay chuyển đến object storage

Một artifact lớn có thể được phân phối theo hai mô hình cơ bản:

| Mô hình | Cách hoạt động | Lợi thế | Chi phí/rủi ro |
| --- | --- | --- | --- |
| **Authenticated API streaming** | Client `GET /export-jobs/{id}/download` kèm bearer; API kiểm quyền và stream bytes từ object storage. | Cùng origin/auth, policy tập trung, audit rõ; dễ thu hồi quyền trước mỗi request. | API proxy chịu bandwidth, open connections, memory/CPU và network egress. |
| **Short-lived presigned URL** | API kiểm quyền rồi cấp/redirect đến URL giới hạn thời gian để client tải trực tiếp từ private storage/CDN. | Giảm bandwidth qua API, storage có thể tối ưu Range/large objects. | URL là bearer capability tạm thời; nguy cơ leak qua logs/referrer, cache/proxy/CORS, khó thu hồi ngay. |

Có thể kết hợp: job status chứa **download endpoint thuộc API**; endpoint này kiểm quyền khi gọi rồi trả `303 See Other` tới presigned object URL hoặc JSON chứa URL cấp mới. Nhờ vậy không lưu URL ký sẵn dài hạn trong job manifest.

### 11.1. Phương án API streaming

```http
GET /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-2026-11.csv"
Content-Length: 2147483648
Accept-Ranges: bytes
Cache-Control: private, no-store
```

Sau headers là **bytes CSV**, không phải JSON. `Content-Length` là kích thước payload đúng của selected representation nếu được biết. Nếu server stream bằng transfer coding khác hoặc nén theo content negotiation, các headers phải phản ánh **representation thật** và các trường `Content-Encoding`/`Vary` liên quan.

**Lưu ý:** `Accept-Ranges: bytes` là một lời thông báo hỗ trợ HTTP Range. Chỉ trả header này nếu endpoint thật sự xử lý Range đúng; đừng viết nó trong mock rồi để implementation luôn trả `200` với toàn bộ bytes.

### 11.2. Phương án redirect tới signed URL

```http
GET /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 303 See Other
Location: https://download.storage.example/exports/object-XYZ?signature=...
Cache-Control: no-store
Referrer-Policy: no-referrer
```

URL trên là **minh họa**, không phải URL sử dụng được. `303` cho client tải tài nguyên khác bằng `GET`; cũng có thể thiết kế endpoint trả JSON `{url,expiresAt}` nếu consumer muốn kiểm download target. Không có requirement HTTP chung buộc một API phải dùng `303`.

### 11.3. Chọn theo consumer

Đối tác server-to-server muốn tải 20 GiB có thể hưởng lợi từ presigned URL + Range và kiểm digest. Browser UI nhỏ thường dễ dùng API download cùng origin với token/session và tránh lộ URL. Nếu yêu cầu **thu hồi quyền ngay trước mọi chunk**, presigned URL sống vài phút có thể không đáp ứng; API proxy hoặc storage-specific revocation policy phải được đánh giá.

## 12. Signed URL không phải “link công khai vô hại”

Một presigned URL là **bearer capability**: ai có URL trong thời hạn và scope phù hợp có thể tải theo chính sách chữ ký. Tính bảo mật của đường dẫn không nằm ở việc URL có vẻ ngẫu nhiên.

### 12.1. Quy tắc cấp URL

1. API xác thực principal và kiểm quyền đọc **job/artifact cụ thể** trong tenant tương ứng.
2. Kiểm job ở trạng thái đủ để tải, artifact còn retention, storage object tồn tại và manifest hợp lệ.
3. Cấp URL với **TTL ngắn phù hợp workload**, HTTP method, object key và các restrictions mà storage hỗ trợ.
4. Không cho client chọn arbitrary bucket/key/object path trong request.
5. Không log nguyên signature/query string; bảo vệ telemetry, browser history, referrers và support tickets.
6. Với download lâu, consumer có thể **xin URL mới qua authenticated API** khi URL cũ hết hạn; không yêu cầu tạo lại job.
7. Không forward API bearer token sang host object storage khác origin nếu không có lý do và policy bảo mật rõ.

### 12.2. Job retention và URL TTL là hai đồng hồ khác nhau

```text
Job completed: 2026-11-27 09:04 UTC
Artifact expires: 2026-12-04 09:04 UTC  (7 ngày; ví dụ)
Issued presigned URL expires: 2026-11-27 09:19 UTC (15 phút; ví dụ)
```

URL hết hạn sau 15 phút **không có nghĩa job thất bại** hoặc file bị xóa. Client gọi lại download endpoint sau khi xác thực để lấy URL mới nếu artifact vẫn còn và quyền chưa bị thu hồi.

### 12.3. Chữ ký URL không thay object-level authorization khi cấp

Nếu API cấp signed URL cho bất kỳ `jobId` mà không kiểm tenant, attacker có thể lấy file của người khác. URL là **cơ chế phân phối** được cấp sau authorization, không thay việc kiểm quyền khi cấp. Cũng không đưa `storageKey` hoặc private bucket name vào public response nếu không cần.

### 12.4. CORS, redirect và truyền credential

Browser có thể cần CORS phù hợp để đọc bytes trực tiếp từ storage/CDN. Khi dùng `fetch` với redirect, kiểm HTTP client thực tế không gửi `Authorization` của API sang host không tin cậy; thiết kế an toàn là **tách request lấy link (có API credential) khỏi request tải bytes (chỉ dùng presigned URL)**. Không dùng URL từ response của hệ ngoài làm đích gửi access token một cách mù quáng.

### 12.5. Công bố một URL không phải bảo đảm có thể resume

Presigned URL có thể hết hạn giữa download, hoặc object storage/CDN không hỗ trợ resume như client kỳ vọng. Cần kiểm Range support thực tế, thời hạn request, byte offset và validator; khi cần link mới, client phải xác minh **đó vẫn là cùng immutable artifact** trước khi ghép bytes.

## 13. HTTP download bytes, HEAD, Range, ETag và resume

Với artifact bất biến, một cơ chế resume hỗ trợ byte ranges có thể hoạt động:

```http
HEAD /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Length: 2147483648
ETag: "art-01JDEF-rev1"
Accept-Ranges: bytes
Cache-Control: private, no-store
```

`HEAD` là HTTP method để lấy metadata tương ứng với `GET` mà không có response content; implementation có thể không cung cấp tất cả fields như GET trong một số trường hợp, và phải xét authorization tương tự. Cần nói rõ nếu download endpoint không hỗ trợ HEAD.

### 13.1. Tải phần tiếp theo

Client đã lưu 1.048.576 bytes:

```http
GET /v1/export-jobs/exp_01JABC/download HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=1048576-
If-Range: "art-01JDEF-rev1"
```

Nếu validator còn phù hợp và server hỗ trợ range, response có thể:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/csv; charset=utf-8
Content-Range: bytes 1048576-2147483647/2147483648
Content-Length: 2146435072
ETag: "art-01JDEF-rev1"
Accept-Ranges: bytes
```

**`206 Partial Content` trong trường hợp này là HTTP byte-range response**, không phải “page dữ liệu thứ 2” của endpoint JSON. Nếu `Range` bị bỏ qua, server có thể trả `200` với **toàn bộ file**; client không được ghép 200 bytes vào phần đã lưu như thể đó là 206, vì sẽ tạo file trùng đầu.

### 13.2. Các trường hợp phải kiểm

- `206` có `Content-Range` chính xác và body khớp offset.
- `200` sau khi gửi `Range` nghĩa client nên xem xét tải lại từ đầu.
- `416 Range Not Satisfiable` khi range không hợp lệ với selected representation, có thể kèm `Content-Range: bytes */<length>` theo semantics HTTP.
- `If-Range` đảm bảo chỉ resume khi representation validator khớp; nếu không khớp, server thường trả toàn bộ representation, không ghép sai.
- `ETag` dùng để so selected representation; **weak ETag** không thích hợp cho `If-Range` theo semantics validator mạnh.
- Download URL mới không được dẫn sang artifact khác khi client resume.
- Compression/content coding làm **byte offsets thay đổi**; cần quyết định resume trên representation nào, điều khiển `Accept-Encoding`/content negotiation đúng.
- Cuối download, so `sizeBytes` và digest trong manifest; nếu mismatch, không nhập dữ liệu như file hợp lệ.

### 13.3. Tệp immutable làm resume dễ hơn

Đừng ghi nối vào object public sau khi công bố `succeeded`. Artifact nên immutable trong lifetime; nếu buộc tạo lại, cấp artifact ID/ETag/digest mới và bắt consumer bắt đầu lại hoặc đối chiếu có quy tắc. Một `ETag` object store không nhất thiết luôn là SHA-256 checksum của nội dung; không đánh đồng hai trường nếu provider storage không cam kết.

## 14. Bảo mật và quyền riêng tư của export: rủi ro cao hơn GET từng bản ghi

Một job có thể gom **hàng triệu bản ghi nhạy cảm** thành một tệp duy nhất. Điều đó khuếch đại hậu quả khi cấp quyền sai.

### 14.1. Bốn điểm cần authorization

1. **Khi tạo job:** caller có quyền export loại resource/filter/columns đó không?
2. **Khi worker đọc dữ liệu:** job bị ràng buộc với tenant/scope/permissions nào; data access có chống cross-tenant leak không?
3. **Khi GET status/metadata:** caller có được xem tên file, row count, lỗi và progress của job đó không?
4. **Khi download hoặc cấp URL:** caller hiện có quyền lấy artifact không, và artifact chưa hết hạn/chưa bị thu hồi?

Phải quyết định chính sách đối với **quyền bị thu hồi giữa lúc chạy**. Ví dụ: nếu merchant bị khóa sau khi submit, worker có tiếp tục export hay hủy? Nếu URL đã ký còn sống, có cần giải pháp thu hồi tức thời không? Không nên bỏ mặc câu hỏi này cho object storage tự quyết.

### 14.2. Tenant isolation không lấy từ payload

```json
{"resource":"orders","tenantId":"other-tenant","columns":["id","email"]}
```

Server không được cho caller chọn dataset của tenant khác bằng body/query. Tenant lấy từ **trusted authentication context**, người dùng muốn export PII phải có field-level permissions. Query trong worker phải mang scope đáng tin, không chạy `SELECT *` rồi lọc rows ở client.

### 14.3. Hạn chế lộ dữ liệu qua metadata

`rowCount`, tên file, filters và `error.detail` có thể tiết lộ thông tin về tài khoản. Nếu GET status được phép cho người không có quyền export, một total count vẫn có thể là side channel. Dùng object-level auth và chính sách redaction ngay cả với job metadata, không chỉ download bytes.

### 14.4. Mã hóa và lưu trữ

Thực hành thường cần HTTPS/TLS, private storage, encryption at rest, giới hạn IAM service roles, scoped object prefixes, audit downloads, retention lifecycle và tránh bản sao tạm lưu quá lâu trên worker disks. Đừng coi presigned URL tự mã hóa file; nó chỉ kiểm khả năng truy cập theo signature/policy.

### 14.5. CSV formula injection

Nếu CSV có text do người dùng nhập, các giá trị bắt đầu bằng những ký tự như `=`, `+`, `-` hoặc `@` có thể được ứng dụng bảng tính hiểu là công thức khi mở file. CSV quoting **không nhất thiết vô hiệu hóa** diễn giải công thức. Cần chính sách export CSV an toàn phù hợp ứng dụng mở file (ví dụ encode/prefix theo hướng dẫn bảo mật, nhưng phải đánh giá tác động lên dữ liệu gốc); không trộn các giá trị bị biến đổi với dữ liệu authoritative trong kế toán mà không công bố.

### 14.6. ZIP và path traversal

Nếu export thành ZIP nhiều files, tên file bên trong archive không được nhận nguyên từ caller như `../../secret`. Sanitization/allowlist path names, giới hạn kích thước nén/giải nén, số entries và bảo vệ ZIP-slip/ZIP-bomb trong consumers là phần của threat model. Không tùy tiện nhét file của tenant khác vào cùng ZIP.

## 15. Snapshot consistency: file hoàn chỉnh chưa chắc đúng tập dữ liệu

Giả sử export lấy đơn theo `createdAt` giữa hai mốc. Trong 30 phút chạy, có đơn mới, đơn bị hủy, trạng thái thay đổi và dữ liệu đến muộn. Hai câu hỏi khác nhau:

- **Artifact integrity:** tệp đã ghi đủ bytes/rows mà worker định xuất chưa?
- **Dataset correctness:** các rows đó có đúng **tập dữ liệu theo mốc/tiêu chuẩn đã hứa** không?

Một file đúng checksum vẫn có thể **thiếu đơn** nếu worker dùng offset pagination trên collection đang bị insert/delete.

### 15.1. Mô hình dữ liệu lựa chọn

| Mô hình | Ý nghĩa | Rủi ro/chi phí |
| --- | --- | --- |
| **Live best-effort** | Đọc dữ liệu hiện tại qua nhiều requests, có biến động. | Có thể lặp/bỏ rows; chỉ phù hợp khi contract cho phép. |
| **Database snapshot/MVCC** | Tập dữ liệu tại snapshot được giữ nhất quán. | Giữ snapshot lâu có thể tốn storage/version retention hoặc timeout. |
| **As-of/versioned materialization** | Export query trên snapshot/checkpoint có định danh riêng. | Cần storage và pipeline chuẩn bị tập ổn định. |
| **Watermark + immutable sequence** | Quét các records/events đến một mốc sequence rõ. | Phải xử lý late events/corrections và retention. |
| **Change feed export** | Xuất thay đổi từ checkpoint A đến B, gồm tombstones. | Phù hợp incremental sync, khác full snapshot. |

### 15.2. Định nghĩa “as of” chính xác

```json
{
  "snapshot": {
    "consistency": "as_of_sequence",
    "watermark": "order-event-seq-8910023",
    "capturedAt": "2026-11-27T09:00:15Z"
  }
}
```

Ở đây watermark có thể đại diện **sequence đã được hệ nguồn commit**, không phải toàn bộ events từng xảy ra ngoài đời trước thời điểm đó. Nếu dữ liệu đến muộn, `capturedAt` chỉ nói thời điểm chọn checkpoint; nó không chứng minh mọi sự kiện thực tế đã được ingest. Hợp đồng phải nêu **authority của sequence**, phạm vi, deletion/tombstone và xử lý corrections.

### 15.3. Một bài toán nhiều nguồn

Export Orders + Payments có thể phải join hai services không cùng transaction. Nếu snapshot orders tại 09:00 và payments tại 09:05, một số payments mới có thể không khớp order snapshot. Không hứa “global consistent snapshot” chỉ vì mỗi service có timestamp riêng; cần application-level watermark, event log, materialized read model hoặc đối soát phù hợp.

## 16. Đọc tập dữ liệu lớn: keyset, checkpoints và bounded memory

### 16.1. Tránh OFFSET sâu nếu collection có thể biến động

```sql
SELECT id, created_at, total_minor
FROM orders
WHERE tenant_id = :trusted_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 1000 OFFSET :offset;
```

Nếu insert/delete xảy ra giữa các pages, offsets thay đổi khiến worker có thể bỏ/lặp orders. Offset sâu còn có thể tốn chi phí trên một số query plans. Ngay cả khi có `ORDER BY`, offset **không tự cung cấp snapshot**.

### 16.2. Keyset với total ordering

```sql
SELECT id, created_at, total_minor
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND created_at >= :from_inclusive
  AND created_at < :before_exclusive
  AND (
    :has_cursor = FALSE
    OR created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :batch_size;
```

Đây là mẫu **giảm dần** cho `createdAt, id`, cần index phù hợp và kiểm filter/status/auth đầy đủ. Với trạng thái `status` có thể thay đổi trong lúc chạy, keyset không giữ bất biến membership của filter. Nếu cần export đúng tập, phải dùng snapshot/versioned dataset; nếu best-effort thì công bố giới hạn và đối soát.

### 16.3. Snapshot lâu không miễn phí

Giữ một database transaction sống 45 phút để xuất file có thể làm tăng MVCC version retention, ảnh hưởng vacuum/garbage collection, tăng load và nguy cơ timeout. Cân nhắc materialize danh sách IDs, snapshot replica, partitioned read models hoặc export service chuyên dụng. Chi phí và bảo đảm phụ thuộc database/nguồn dữ liệu thật.

### 16.4. Checkpoint phải tương ứng với bytes đã commit

```text
Checkpoint = (snapshotId, lastSortKey, committedPartIds, rowsWritten)
```

Nếu worker ghi 100.000 rows vào file tạm rồi crash **trước khi commit multipart upload part**, việc lưu `rowsWritten=100000` có thể khiến recovery **bỏ qua** rows mà bytes chưa bền. Cần ràng buộc checkpoint với chunk đã upload/được xác nhận, và phát hiện duplicate chunks/rows khi retry.

### 16.5. Count trước không chứng minh dataset đầy đủ

`total=1,000,000` ở lúc bắt đầu không chứng minh worker đã xuất đúng một triệu record theo chính sách snapshot. Nếu filtering thay đổi hoặc có late updates, count và rows có thể lệch. `rowCount` sau finalize nên tính trên records thực ghi; muốn bảo đảm completeness cần consistency model và reconciliation.

## 17. Idempotency cho submit: retry không khởi chạy hai jobs tốn kém

Client có thể timeout **sau khi API đã ghi job** nhưng trước khi nhận `202`:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Export API
    participant D as Job Store
    C->>A: POST export + Idempotency-Key K
    A->>D: Commit job exp_01JABC + fingerprint
    D-->>A: Committed
    A--xC: 202 response lost
    C->>A: Retry same key K and same logical request
    A->>D: Lookup K
    D-->>A: Existing exp_01JABC
    A-->>C: Existing job reference under contract
```

### 17.1. Khóa có scope và fingerprint

```text
(tenantId, principal/scope policy, operation="create-export", key K)
  → canonicalRequestFingerprint, jobId, response semantics
```

Fingerprint cần canonicalize các fields **theo định nghĩa contract** (ví dụ thứ tự columns có ý nghĩa trong CSV, còn thứ tự statuses nếu biểu thị tập có thể không). Không tự đổi `columns` order khi nội dung file phải theo thứ tự người dùng yêu cầu. Cùng key/payload khác phải báo conflict; không âm thầm tạo job mới.

### 17.2. Response replay

Provider có thể replay `202` với cùng `Location` hoặc trả `200` của existing job theo contract đã chọn. Đừng để SDK phải suy từ body tình cờ. TTL idempotency có thể khác artifact retention; công bố điều xảy ra khi key hết hạn.

### 17.3. Hai keys khác nhau, cùng filters

Có thể là **hai jobs độc lập** do user chủ đích tạo; không nên tự gộp nếu snapshot, quyền, data freshness hoặc billing khác. Nếu muốn dedup/cache export theo fingerprint, phải xác minh identity/tenant/authorization, scope, snapshot version, TTL và audit rõ. Không trả artifact của tenant A cho tenant B vì có request JSON trùng.

## 18. Job store, queue và transactional outbox

Một thao tác nguy hiểm:

```text
API ghi job vào DB → trả 202 → publish message lên queue
                          process crashes trước publish
Job mãi queued, không worker nào được đánh thức.
```

Nếu job DB và message queue là hai writes không atomic, có thể dùng **Transactional Outbox**:

```text
DB transaction:
  INSERT export_job(...)
  INSERT outbox_event(type="ExportRequested", jobId=...)
  COMMIT

Dispatcher:
  đọc outbox và publish queue với retry
  ghi nhận trạng thái đã gửi theo chính sách
```

Queue có thể phát lại message khi ACK bị mất; worker phải idempotent và bảo vệ ownership bằng lock/lease/version. Outbox xử lý một số lỗi dual-write nhưng không tự bảo đảm exactly-once end-to-end.

### 18.1. Schema job và idempotency minh họa

```sql
CREATE TABLE export_jobs (
  job_id             VARCHAR(80) PRIMARY KEY,
  tenant_id          VARCHAR(80) NOT NULL,
  requested_by       VARCHAR(80) NOT NULL,
  request_hash       VARCHAR(128) NOT NULL,
  request_spec       JSON NOT NULL,
  status             VARCHAR(32) NOT NULL,
  phase              VARCHAR(32),
  progress_units     VARCHAR(16),
  progress_done      BIGINT,
  progress_total     BIGINT,
  progress_accuracy  VARCHAR(16),
  artifact_id        VARCHAR(80),
  error_code         VARCHAR(120),
  version            BIGINT NOT NULL DEFAULT 0,
  created_at         TIMESTAMP NOT NULL,
  updated_at         TIMESTAMP NOT NULL,
  completed_at       TIMESTAMP,
  expires_at         TIMESTAMP
);

CREATE TABLE export_idempotency (
  tenant_id         VARCHAR(80) NOT NULL,
  operation_name    VARCHAR(80) NOT NULL,
  idempotency_key   VARCHAR(200) NOT NULL,
  request_hash      VARCHAR(128) NOT NULL,
  job_id            VARCHAR(80) NOT NULL,
  expires_at        TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
```

Đây là **schema khái niệm**, không chạy nguyên xi trên mọi DB dialect; thiếu outbox/attempt tables, foreign keys, indexes, constraints, migration/UTC choices và retention. `JSON`/`TIMESTAMP`/lock semantics khác theo database. Các trường progress cần rule về monotonicity và attempts.

### 18.2. Atomicity của idempotency + job

Ghi key trước nhưng crash chưa ghi job → key treo; ghi job trước nhưng chưa ghi key → retry tạo job khác. Dùng transaction/unique constraint hoặc recovery state machine để một logical request có thể lookup cùng một job.

### 18.3. Reconciliation cho jobs bị kẹt

Khi dispatcher/worker chết, queue có thể không còn owner nhưng job vẫn `running`. Cần monitor lease expiry, heartbeat, worker attempt IDs, requeue có giới hạn và dead-letter/recovery. Đừng để job không đổi status mãi đến khi khách hàng mở ticket.

## 19. Worker claiming, leases, fencing và artifact finalization

Một queue message có thể được giao lại; hai workers có thể tin mình sở hữu job:

```text
Worker A claims version 7
Worker A chậm, lease hết hạn
Worker B claims version 8
Worker B hoàn tất và commit artifact B
Worker A tỉnh lại và cố publish artifact A
```

### 19.1. Guard bằng version/lease token

```sql
UPDATE export_jobs
SET status = 'running',
    version = version + 1,
    updated_at = :now
WHERE job_id = :job_id
  AND status IN ('queued', 'running')
  AND version = :expected_version;
```

Đây chỉ là **CAS minh họa**, chưa có lease expiry, owner, fencing token hoặc guards trên các writes sau đó. Production cần tránh stale worker update progress/final state và xóa/ghi đè object của worker mới. Một phương án là **mỗi attempt ghi object key riêng**, chỉ worker thắng conditional commit được liên kết final artifact ID.

### 19.2. Progress nên gắn attempt hoặc committed chunks

Nếu worker B restart từ đầu, không giữ `completed=900000` từ A như thể đã có 900000 rows trong artifact cuối, trừ khi các chunks/checkpoints đủ bền được tái sử dụng. Có thể báo phase retrying/attempt number, reset counters có giải thích hoặc dựa trên bytes/chunks đã commit.

### 19.3. Thứ tự finalize an toàn

```text
Write temporary immutable attempt object
→ complete multipart upload
→ verify size/digest/rowCount/manifest
→ conditional commit job succeeded + artifact reference
→ asynchronously clean abandoned objects
```

Nếu upload xong nhưng DB commit thất bại, có thể còn **orphan object** cần reconciliation/cleanup; không nên báo succeeded khi job state vẫn running. Nếu digest mismatch, không cho download artifact lỗi dù metadata “đẹp”.

## 20. Cancellation: yêu cầu hủy khác hủy thực sự

Một API có thể chọn:

```http
POST /v1/export-jobs/exp_01JABC/cancellation HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"user_requested"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/exp_01JABC
Content-Type: application/json

{"id":"exp_01JABC","status":"cancelling"}
```

Một lựa chọn khác là `DELETE /export-jobs/{id}` cho một action được định nghĩa rõ; **không có quy tắc chung** mọi cancel phải dùng POST hay DELETE. Cần phân biệt **hủy job đang chạy**, **xóa metadata** và **thu hồi artifact đã thành công**.

### 20.1. Cancellation race

```text
T1: Client yêu cầu cancel
T2: Worker đang finalize artifact
T3: Commit succeeded hoặc cancelled
```

Nếu completion “thắng race” trước cancel, có thể job kết thúc `succeeded` theo policy. Đừng trả `cancelled` ngay khi nhận HTTP cancel mà worker vẫn publish file. Client phải poll đến terminal state.

### 20.2. Worker phải quan sát cancellation

Worker cần kiểm cancel state giữa các batches, trước finalize, propagate abort cho DB/storage khi an toàn, cleanup temp objects, release resources. Nếu query không thể hủy ngay, `cancelling` có thể kéo dài trong giới hạn đã công bố và có operational alerts.

### 20.3. Hủy sau thành công

Nếu `succeeded` rồi, API có thể trả `409 EXPORT_ALREADY_COMPLETED` cho request cancellation, hoặc cung cấp operation thu hồi artifact riêng. Không âm thầm xóa file đã chia sẻ mà không có quyền, audit, sự khác nhau giữa job result và download capability.

## 21. Error contract: lỗi request khác lỗi job và lỗi download

Ba lớp lỗi không nên bị gom thành “export failed”:

1. **Submit/monitor HTTP error:** request không hợp lệ, thiếu quyền, vượt quota, resource không tồn tại.
2. **Business job terminal failure:** `GET /export-jobs/{id}` có thể trả `200` kèm `status:"failed"` và mã lỗi.
3. **Download attempt error:** một lần lấy bytes có thể `401/403/404/410/416/429/503` hoặc connection reset; job/artifact vẫn có thể succeeded.

### 21.1. Bảng mapping gợi ý

| Tình huống | Endpoint | HTTP status gợi ý | Client action |
| --- | --- | --- | --- |
| JSON sai cú pháp | `POST /export-jobs` | `400 Bad Request` | Sửa JSON. |
| Unsupported format | `POST` | `422 Unprocessable Content` theo contract | Chọn định dạng hỗ trợ. |
| Unsupported Content-Type | `POST` | `415 Unsupported Media Type` | Gửi đúng Content-Type. |
| Missing/invalid credential | Mọi protected endpoint | `401 Unauthorized` | Auth recovery, không retry vô hạn. |
| Không có permission export field | `POST` | `403 Forbidden` | Không cố đoán quyền bằng cách đổi filter. |
| Không được biết job khác tenant tồn tại | `GET job` | `404` hoặc `403` theo privacy policy | Không leak state/job existence. |
| Filter quá rộng / policy limit | `POST` | `422` hoặc `413` tùy chính sách và ý nghĩa | Thu hẹp phạm vi hoặc chuyển workflow được hỗ trợ. |
| Cùng idempotency key, payload khác | `POST` | `409 Conflict` | Tạo logical operation mới với key khác khi chủ ý. |
| Job đã terminal và không cho cancel | `POST cancellation` | `409` | Đọc current state. |
| Vượt rate/quota | Submit/monitor/download | `429 Too Many Requests` | Backoff theo `Retry-After` nếu có. |
| Worker queue/storage tạm unavailable | Submit hoặc download | `503 Service Unavailable` | Retry phù hợp, giữ idempotency key. |
| Artifact hết retention | Download | `410 Gone` nếu công bố và có cơ sở | Tạo export mới hoặc báo hết hạn. |
| Job ID không tồn tại | Monitor | `404 Not Found` | Không đoán ID. |
| Range ngoài giới hạn | Download | `416 Range Not Satisfiable` | Kiểm size/ETag rồi resume/restart. |
| Job đang queued/running | Download | `409 EXPORT_NOT_READY` theo contract | Poll monitor, không đoán file. |

`413 Content Too Large` chủ yếu liên quan request content; nếu server từ chối một **filter gây dataset quá lớn** dù HTTP body nhỏ, `422` hoặc một mã theo resource policy thường diễn đạt rõ hơn. Không dùng `413` chỉ vì export output lớn mà không giải thích semantics.

### 21.2. Problem Details cho lỗi HTTP

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-22bd

{
  "type": "https://api.shop.example/problems/export-not-ready",
  "title": "Kết quả xuất chưa sẵn sàng",
  "status": 409,
  "code": "EXPORT_NOT_READY",
  "jobId": "exp_01JABC"
}
```

`type`, `title`, `status` là members theo **RFC 9457**; `code` và `jobId` là application-specific extensions. Không dùng thông điệp `title/detail` đã localize làm machine identifier; client phân nhánh theo HTTP status cùng `type`/`code` ổn định.

### 21.3. Lỗi job nên đủ để khôi phục nhưng không lộ nội bộ

```json
{
  "status": "failed",
  "error": {
    "code": "EXPORT_DATA_SOURCE_UNAVAILABLE",
    "message": "Bản xuất không thể hoàn tất",
    "retryable": true,
    "supportReference": "req-22bd"
  }
}
```

Không đưa raw SQL, bucket key, connection string, stack trace hoặc danh sách record IDs bị lỗi của tenant khác. `retryable` là policy hint: client còn phải xét idempotency, quota, backoff, consistency và mức độ quan trọng của job.

### 21.4. Ranh giới auth vs job state

Đừng trả `"failed"` với `error:"invalid token"` trong job body cho caller chưa được xác thực; đó là request authentication failure `401`. Ngược lại, job được tạo hợp lệ rồi gặp storage outage thì `GET job` có thể `200 + status:"failed"`; không dùng `500` cho mọi lần GET về một job failed.

## 22. Quota, admission control và fairness giữa các tenants

Export có thể ngốn database I/O, CPU serialization, worker slots, object storage và outbound bandwidth. Hệ thống có thể cần giới hạn:

- **Số job đồng thời** mỗi tenant và toàn cluster.
- **Tần suất tạo job** theo principal/tenant/account tier.
- **Khoảng thời gian tối đa** của filter.
- **Số rows/bytes dự kiến hoặc thực tế**, query cost và export format.
- **Thời gian chạy tối đa** và per-phase deadlines.
- **Số download đồng thời**, bandwidth/connections và egress budget.
- **Storage footprint** của artifact + temp parts + failed attempts.
- **Số lần tạo lại** sau expired/failed để ngăn abuse.

### 22.1. Reject sớm hay queue?

| Điều kiện | Hành vi hợp lý |
| --- | --- |
| Filter không hợp lệ/không được phép | `400/422/403`, không tạo job. |
| Đã vượt hard concurrent-job quota | `429` hoặc `409/422` theo contract policy. |
| Hợp lệ nhưng worker bận | `202 queued` với queue position/estimate nếu có cơ sở. |
| Hệ thống không thể ghi job bền vững | `503` thay vì trả `202` giả. |
| Job đang running vượt resource policy | Retryable failure/cancellation theo chính sách, audit rõ. |

`Retry-After` có thể được dùng khi provider có thời điểm hợp lý để thử lại; không hứa quota được giải phóng đúng một giây. **Queue fairness** cần tránh một tenant tạo 10.000 jobs chiếm mọi worker slots, làm tenants nhỏ không bao giờ được xử lý.

### 22.2. “Estimated finish time” cần độ tin cậy

`estimatedCompletionAt` có thể giúp UI, nhưng nên ghi rõ **ước lượng** và có thể thay khi tải hệ thống tăng. Không coi ETA là SLA trừ khi contract thực sự hứa deadline/guarantee và đã có capacity planning.

### 22.3. Cost authorization riêng với data authorization

Một user được xem 100 triệu rows không có nghĩa được tự do tạo 100 exports cùng lúc. Permission “read orders” khác permission “export bulk data”, và quotas có thể phụ thuộc account plan/roles. Đừng chỉ dùng một scope `orders:read` để bypass bulk-export limits.

## 23. Định dạng artifact: CSV, NDJSON, Parquet, ZIP và hợp đồng dữ liệu

Không đủ để ghi `format:"csv"`; consumer cần biết bytes thực tế và nghĩa các cột.

### 23.1. CSV

Một contract có thể công bố:

```text
Encoding: UTF-8
Header row: yes
Delimiter: comma (,)
Quote: double quote (")
Escape quote: doubled double quote ("")
Line endings: CRLF (hoặc LF được công bố)
Column order: đúng theo columns[] yêu cầu, sau allowlist
Null representation: empty field hay sentinel đã định nghĩa
Money: totalMinor integer, currency riêng
Time: RFC 3339 instants, timezone/precision công bố
Row order: sort key/tie-breaker theo spec
```

Nếu text có dấu phẩy, dấu ngoặc kép, xuống dòng, ký tự Unicode hoặc công thức bảng tính, serializer phải áp quy tắc escaping/CSV injection policy. **CSV không tự mang schema types**: `"000017"` dễ bị spreadsheet tự đọc thành 17; consumer cần import kiểu string cho IDs, hoặc dùng NDJSON/Parquet nếu bài toán đòi giữ kiểu chặt.

### 23.2. NDJSON

`application/x-ndjson` có thể biểu diễn mỗi record bằng một JSON document trên một dòng:

```text
{"id":"ORD-42","totalMinor":125000,"currency":"VND"}
{"id":"ORD-43","totalMinor":250000,"currency":"VND"}
```

NDJSON phù hợp streaming parser, nhưng cần chính sách một record lỗi, encoding/newlines, schema version, item ordering và cách phát hiện truncated file; đừng xem một file có thể parse vài dòng đầu là hoàn chỉnh.

### 23.3. Parquet/ZIP

Parquet hữu ích cho analytics columnar, nhưng đòi consumer có runtime/codec tương thích và quản lý schema evolution. ZIP giúp gom nhiều files/manifest nhưng phải chống zip-slip, zip-bomb, kiểm checksums theo từng entry khi cần. Với report tài chính, định dạng tiện mở bằng spreadsheet không tự bảo đảm business data correctness.

### 23.4. Manifest là “hợp đồng kiểm chứng”

Một manifest có thể chứa:

```json
{
  "format": "csv",
  "schemaVersion": "orders-export.v1",
  "encoding": "UTF-8",
  "rowCount": 1000000,
  "fileSizeBytes": 2147483648,
  "digestAlgorithm": "sha256",
  "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "sourceConsistency": "snapshot",
  "generatedAt": "2026-11-27T09:04:00Z"
}
```

Digest ở đây chỉ là ví dụ có **độ dài/cú pháp hex đúng**, không khớp file thật; production phải tính digest sau khi finalize bytes. `sourceConsistency:"snapshot"` chỉ được công bố nếu snapshot được thực thi thật, không vì manifest có field đó.

## 24. Retention: hết hạn là một phần của hợp đồng, không phải garbage collection bí mật

Một export hoàn tất hôm nay có thể bị tự xóa sau bảy ngày. Consumer cần biết từ lúc nhận job, chứ không chỉ biết khi `GET download` trả `404`.

### 24.1. Các mốc thời gian khác nhau

```text
requestedAt  → Job được tạo
startedAt    → Worker bắt đầu attempt
completedAt  → File hoàn chỉnh và job succeeded
downloadLinkExpiresAt → Hết hạn một presigned URL được cấp
artifactExpiresAt     → Hết thời hạn giữ nội dung tệp
metadataExpiresAt     → Hết thời hạn giữ thông tin job/audit public
```

Thời hạn của **signed URL** thường ngắn; **artifact retention** dài hơn; **audit logs** có policy riêng. Không dùng một field `expiresAt` mơ hồ để chỉ cả ba.

### 24.2. Hết hạn được biểu diễn thế nào?

Có vài lựa chọn hợp lệ:

- Giữ `GET job` trả `200 + status:"expired"` trong metadata retention; download trả `410 Gone`.
- Nếu job metadata cũng bị xóa, `GET job` trả `404` theo privacy/retention policy.
- Với URL đã hết hạn nhưng artifact còn sống, storage có thể trả lỗi chữ ký hết hạn (thường `403`); client cần **xin URL mới qua API**, không tạo job mới.

Không có HTTP status mặc định bắt buộc cho mọi tình huống expired; chọn một policy nhất quán và viết trong contract/SDK.

### 24.3. Cleanup phải được giám sát

Xóa artifact bytes, temporary multipart uploads, abandoned attempts, stale output chunks, object indexes và public metadata theo lifecycle policy. Nếu chỉ xóa DB job mà bỏ bucket object, dữ liệu nhạy cảm vẫn lưu. Nếu xóa bytes trước khi hết promised retention do clock skew/queue delay, consumer có thể mất file. Cần kiểm giữa database records và storage inventory.

### 24.4. Delete theo yêu cầu người dùng

Một API có thể cho người dùng yêu cầu xóa artifact sớm, nhưng phải phân biệt với cancel job đang chạy, kiểm quyền, audit, xử lý presigned URLs đã cấp và storage/CDN caches. Không promise “xóa ngay lập tức” nếu signed capabilities chưa thực sự bị thu hồi và storage lifecycle có độ trễ.

## 25. Observability: đo job outcomes chứ không chỉ HTTP 2xx

Metrics `POST /export-jobs` trả nhiều `202` và `GET monitor` nhiều `200` **không chứng minh exports đã thành công**. Cần metrics có nghĩa ở application layer:

| Metric | Ý nghĩa |
| --- | --- |
| `export_jobs_submitted_total` | Số logical jobs được nhận, không tính idempotent replay như job mới. |
| `export_jobs_succeeded_total` | Số jobs đã finalize artifact. |
| `export_jobs_failed_total{code}` | Số jobs terminal failed theo category ổn định. |
| `export_job_duration_seconds` | Phân phối thời gian từ submitted/started đến terminal, nêu điểm đo. |
| `export_queue_wait_seconds` | Thời gian queued, phát hiện backlog/fairness. |
| `export_progress_stale_seconds` | Độ lâu không có heartbeat/progress khi running. |
| `export_artifact_bytes_total` | Bytes output hoàn chỉnh; hữu ích cost/egress. |
| `export_download_attempts_total{outcome}` | Download thành công, timeout, resume, access denied. |
| `export_idempotency_replays_total` | Submit retries đã nối lại đúng job. |
| `export_worker_lease_conflicts_total` | Cảnh báo attempts/fencing races. |
| `export_orphan_artifacts_total` | Objects thiếu link job/manifest, cần cleanup. |

Không gắn `tenantId`, `jobId` hay external IDs raw vào **metric labels** có cardinality không giới hạn. Dùng logs/traces có kiểm soát cho correlation có cardinality lớn.

### 25.1. Structured audit

```text
timestamp=...
requestId=req-8fd
traceId=...
tenantScopeHash=...
jobId=exp_01JABC
action=export.created|export.completed|download.authorized
actorRole=merchant-analyst
result=allowed|denied|failed
policyVersion=bulk-export-v3
artifactId=art_01JDEF
```

Không log raw bearer, presigned URLs, user PII, whole CSV rows hoặc secret storage keys. Audit có retention và access policy phù hợp; customer support nên dùng request/job reference đã được phân quyền để tra cứu.

### 25.2. SLO có ngưỡng/điều kiện rõ

Ví dụ nội bộ (không phải benchmark chung): “95% exports 100.000 rows ở giờ bình thường hoàn tất trong 5 phút, nếu request nằm trong quota và nguồn dữ liệu sẵn sàng”. Một SLO thực phải phân biệt queue wait, run time, dataset size, format và dependent storage; không hứa cùng deadline cho 100.000 và 100 triệu rows.

### 25.3. Cảnh báo vận hành

Cần xem xét alerts cho jobs queued quá lâu, chạy quá deadline, retry nhiều lần, completion không có artifact, checksum mismatch, download 5xx tăng, orphan storage growth, unauthorized download bursts và retention cleanup failures. Một monitor `HTTP 200` xanh không đủ phát hiện pipeline hỏng.

## 26. Push progress: webhook/SSE bổ sung polling, không thay vòng đời

Đối tác tích hợp có thể không muốn poll hàng nghìn jobs. Các lựa chọn:

- **Polling:** đơn giản, client kiểm khi muốn; cần backoff/rate limit.
- **Webhook:** provider gửi event `export.succeeded`/`export.failed` tới endpoint đã đăng ký; cần auth/signature/retry/dedup.
- **Server-Sent Events (SSE):** streaming progress trên một HTTP connection; tiện UI nhưng reconnect/retention/infra limits cần xét.
- **WebSocket:** hữu ích khi app có realtime infra, nhưng tăng vận hành; không cần thiết cho mọi export.

### 26.1. Webhook minh họa

```json
{
  "eventId": "evt_exp_77",
  "eventType": "export.succeeded",
  "occurredAt": "2026-11-27T09:04:00Z",
  "jobId": "exp_01JABC",
  "artifactId": "art_01JDEF",
  "status": "succeeded"
}
```

Webhook nên là **tín hiệu**; consumer có thể dùng job ID gọi API để xác minh state hiện tại với authorization. Không đưa bearer download URL sống lâu vào payload event nếu không thực sự cần; tách cấp quyền download.

### 26.2. Delivery semantics

Webhook có thể được gửi lại khi provider không nhận ACK, có thể đến trễ/out of order. Consumer cần dedup theo `eventId` và so job state/version. HMAC/signature cần gắn raw payload, timestamp/replay window và key rotation đúng thiết kế; chỉ kiểm sender IP không đủ ở nhiều kiến trúc.

### 26.3. SSE reconnect

Nếu event stream không hỗ trợ replay với `Last-Event-ID` hay equivalent sequence, client có thể mất cập nhật khi đứt mạng. Nhưng **GET job status vẫn phải là nguồn có thẩm quyền**; push là tối ưu UX, không nên là đường duy nhất biết kết quả.

## 27. Bảng hợp đồng endpoints tổng thể

| Method & path | Khi nào gọi | Thành công | Lỗi/điểm chú ý |
| --- | --- | --- | --- |
| `POST /v1/export-jobs` | Tạo logical export job. | `202` + `Location` + job representation. | `400/401/403/409/422/429/503`; Idempotency-Key. |
| `GET /v1/export-jobs/{id}` | Poll trạng thái hoặc đọc manifest. | `200` + state/phase/progress/result/error. | `401/403/404`, optional `304` nếu conditional policy. |
| `POST /v1/export-jobs/{id}/cancellation` | Yêu cầu hủy. | `202` + cancelling, hoặc terminal status theo contract. | `403/404/409`, cancellation race. |
| `GET /v1/export-jobs/{id}/download` | Lấy file hoặc URL tải. | `200` stream bytes hoặc `303` tới presigned URL. | `403/404/409/410/429/503`; không trả JSON cho success bytes. |
| `HEAD /v1/export-jobs/{id}/download` | Lấy metadata file/validator nếu hỗ trợ. | `200` headers, không body. | HEAD phải có authorization; optional feature. |
| `GET .../download` + `Range` | Resume file. | `206` + `Content-Range` nếu range hợp lệ/hỗ trợ. | `200` full file nếu Range không được áp; `416` khi range không thỏa. |

### 27.1. Không bắt buộc dùng thêm endpoint `/result`

Nếu `GET job` đã trả manifest của file, một `GET /export-jobs/{id}/result` riêng có thể là thừa. Tuy vậy, tách result resource hữu ích khi có **nhiều artifacts, nhiều định dạng, partitioned outputs hoặc policy metadata riêng**. Quyết định dựa vào product nhu cầu chứ không theo mẫu URI cố định.

### 27.2. Canonical URI và link relationships

`Location`, `statusUrl` và `downloadUrl` nếu cùng xuất hiện phải thống nhất; nếu sử dụng `Link` header (`rel="monitor"` hoặc relation phù hợp), tài liệu cần định nghĩa semantics và kiểm client không tự forward credentials ra host khác. `Link` relations không thay authorization.

## 28. Đặc tả OpenAPI 3.1 minh họa quy trình export

Đặc tả sau tập trung vào **hợp đồng công khai** và mô tả một nhóm HTTP interactions tối thiểu. Nó không bao gồm toàn bộ response errors/headers/format variants cho sản xuất; các rules như tenant scope, snapshot, cancellation race và concurrency vẫn cần implementation/tests ngoài schema.

```yaml
openapi: 3.1.0
info:
  title: Bulk Orders Export API
  version: 1.0.0
  description: >
    Bulk export có job lifecycle, tiến độ và artifact tải xuống.
    HTTP 202 nghĩa job được chấp nhận, không phải hoàn thành.
servers:
  - url: https://api.shop.example/v1
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ExportFilter:
      type: object
      additionalProperties: false
      required: [createdFrom, createdBefore]
      properties:
        createdFrom:
          type: string
          format: date-time
          description: Inclusive UTC instant bound.
        createdBefore:
          type: string
          format: date-time
          description: Exclusive UTC instant bound.
        statuses:
          type: array
          items:
            type: string
            enum: [confirmed, shipped, cancelled]
          uniqueItems: true
    CreateExportRequest:
      type: object
      additionalProperties: false
      required: [resource, format, filter, columns]
      properties:
        resource:
          type: string
          enum: [orders]
        format:
          type: string
          enum: [csv, ndjson]
        filter:
          $ref: "#/components/schemas/ExportFilter"
        columns:
          type: array
          minItems: 1
          maxItems: 25
          uniqueItems: true
          items:
            type: string
            enum:
              - id
              - externalOrderId
              - createdAt
              - status
              - totalMinor
              - currency
          description: >
            Column order matters in CSV. Column authorization is enforced
            by the server using trusted principal/tenant context.
    ExportProgress:
      type: object
      required: [units, completed, total, totalAccuracy, percent]
      properties:
        units:
          type: string
          enum: [rows, bytes]
        completed:
          type: integer
          minimum: 0
        total:
          type: [integer, "null"]
          minimum: 0
        totalAccuracy:
          type: string
          enum: [exact, estimated, unknown]
        percent:
          type: [number, "null"]
          minimum: 0
          maximum: 100
          description: >
            Phase-specific only. Null when no meaningful percentage.
    ExportError:
      type: object
      required: [code, message, retryable]
      properties:
        code:
          type: string
        message:
          type: string
        retryable:
          type: boolean
    ExportArtifact:
      type: object
      required:
        - artifactId
        - format
        - mediaType
        - fileName
        - sizeBytes
        - rowCount
        - sha256
        - downloadUrl
        - expiresAt
      properties:
        artifactId:
          type: string
        format:
          type: string
          enum: [csv, ndjson]
        mediaType:
          type: string
        fileName:
          type: string
        sizeBytes:
          type: integer
          minimum: 0
        rowCount:
          type: integer
          minimum: 0
        sha256:
          type: string
          pattern: "^[0-9a-f]{64}$"
          description: SHA-256 of exact downloadable representation bytes.
        downloadUrl:
          type: string
          description: Relative authorized API download endpoint.
        expiresAt:
          type: string
          format: date-time
    ExportJob:
      type: object
      required: [id, status, createdAt, progress, result, error]
      properties:
        id:
          type: string
        status:
          type: string
          enum:
            - queued
            - running
            - cancelling
            - succeeded
            - failed
            - cancelled
            - expired
        phase:
          type: [string, "null"]
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
        progress:
          oneOf:
            - $ref: "#/components/schemas/ExportProgress"
            - type: "null"
        result:
          oneOf:
            - $ref: "#/components/schemas/ExportArtifact"
            - type: "null"
        error:
          oneOf:
            - $ref: "#/components/schemas/ExportError"
            - type: "null"
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Stable application extension.
paths:
  /export-jobs:
    post:
      operationId: createExport
      summary: Submit a bulk export
      description: >
        Creation is idempotent within tenant/operation/key and TTL.
        Data scope and allowed columns are derived from authorization.
        Creation returns a durable job resource, not a file.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 200
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateExportRequest"
      responses:
        "202":
          description: Job accepted, result not yet available
          headers:
            Location:
              description: Relative job monitor URL
              schema:
                type: string
            Retry-After:
              description: Optional client polling guidance
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ExportJob"
        "400":
          description: Malformed request
        "401":
          description: Unauthenticated
        "403":
          description: Export not permitted
        "409":
          description: Idempotency-key reuse with mismatched request
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Invalid filter, unsupported format or columns
        "429":
          description: Rate or concurrent export quota exceeded
        "503":
          description: Service cannot accept a durable new job
  /export-jobs/{jobId}:
    get:
      operationId: getExportJob
      summary: Read export job status and manifest
      parameters:
        - name: jobId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Job representation including failed or cancelled
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ExportJob"
        "304":
          description: Not modified when conditional GET is supported
        "401":
          description: Unauthenticated
        "403":
          description: Job not permitted, per privacy policy
        "404":
          description: Job not found or concealed
  /export-jobs/{jobId}/cancellation:
    post:
      operationId: requestExportCancellation
      summary: Ask the worker to cancel an active export
      parameters:
        - name: jobId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Cancellation requested, outcome not yet guaranteed
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ExportJob"
        "401":
          description: Unauthenticated
        "403":
          description: Cancellation not permitted
        "404":
          description: Job not found or concealed
        "409":
          description: Job already terminal and not cancellable
  /export-jobs/{jobId}/download:
    get:
      operationId: downloadExport
      summary: Download finalized bytes or get redirect to signed URL
      description: >
        A successful 200 returns file bytes, not JSON. A 303 may redirect
        to an authorized time-limited object URL. Resume support is
        implementation-specific and must match Range/ETag semantics.
      parameters:
        - name: jobId
          in: path
          required: true
          schema:
            type: string
        - name: Range
          in: header
          required: false
          schema:
            type: string
          description: HTTP bytes range, if enabled
        - name: If-Range
          in: header
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Full file bytes
          headers:
            Content-Disposition:
              schema:
                type: string
            ETag:
              schema:
                type: string
          content:
            text/csv:
              schema:
                type: string
                format: binary
            application/x-ndjson:
              schema:
                type: string
                format: binary
        "206":
          description: Selected byte range returned
          headers:
            Content-Range:
              required: true
              schema:
                type: string
          content:
            text/csv:
              schema:
                type: string
                format: binary
            application/x-ndjson:
              schema:
                type: string
                format: binary
        "303":
          description: See Other; fetch presigned Location
          headers:
            Location:
              required: true
              schema:
                type: string
        "401":
          description: Unauthenticated
        "403":
          description: Access denied
        "404":
          description: Job/artifact not found or concealed
        "409":
          description: Export not yet ready
        "410":
          description: Artifact retention expired
        "416":
          description: Requested byte range unsatisfiable
        "429":
          description: Download request quota exceeded
        "503":
          description: Temporarily unavailable
```

### 28.1. Những điều schema không tự bảo đảm

OpenAPI mô tả status/fields, nhưng **không tự thực thi** job transaction, idempotency, worker lease, snapshot read, token authorization, presigned URL scope, Range support, checksum hay retention cleanup. Một generator SDK từ file này cũng không thể tự suy toàn bộ retry/polling/cancellation/reconciliation policy.

### 28.2. OpenAPI 3.1 và nullable

`progress`, `result` và `error` sử dụng `oneOf` giữa schema object và `type:"null"` để cho phép giá trị null khi chưa có; `type:[integer,"null"]` cho `total`. Generator/OAS dialect support khác nhau theo tool version. Khi build SDK, kiểm serializers/deserializers xử lý **field required nhưng null** khác với **field vắng mặt**.

### 28.3. Điều còn thiếu trong bản demo

Đặc tả rút gọn chưa thể hiện đầy đủ provider policy về ranges/HEAD/polling caching, cutoff date comparisons, enum extension strategy, request examples/operation links, authorization scopes/field-level permissions, per-tenant quotas, CSV serialization contract, checksum content codings và 5xx error envelopes. Production specification cần hoàn thiện, kèm tests và SDK examples đúng môi trường.

## 29. Pseudocode phía provider: nhận job và xử lý an toàn

Đây là code **minh họa thuật toán**, không phải SDK/framework có các APIs `jobStore`, `storage`, `lease` có sẵn. Những operations được mô tả là atomic/conditional **chỉ có tính chất đó khi implementation thực sự bảo đảm**.

### 29.1. API submit

```typescript
async function submitExport(
  rawBody: unknown,
  trustedPrincipal: AuthenticatedPrincipal,
  idempotencyKey: string
): Promise<HttpResponse> {
  // 1) Parse / validate JSON + schema / size limits at boundary.
  const request = validateCreateExportRequest(rawBody);

  // 2) Không đọc tenantId từ JSON body.
  const tenantId = trustedPrincipal.tenantId;
  await policies.requireBulkExportPermission(
    trustedPrincipal, request.resource, request.columns
  );
  await quotas.requireCanCreateJob(tenantId);

  // 3) Canonicalize theo các semantics đã công bố.
  // Column order được bảo toàn vì ảnh hưởng CSV output.
  const normalized = normalizeExportRequest(request);
  const fingerprint = sha256(canonicalEncode(normalized));

  // 4) Atomic transaction: idempotency + durable job + outbox.
  const outcome = await jobStore.createOrFindByKey({
    tenantId,
    principalId: trustedPrincipal.id,
    key: idempotencyKey,
    fingerprint,
    immutableRequestSpec: normalized
  });

  if (outcome.kind === "key-conflict") {
    return problemResponse(409, "IDEMPOTENCY_KEY_REUSED");
  }

  // 5) Publish không phụ thuộc immediate queue success,
  // vì outbox dispatcher sẽ gửi durable event.
  const job = outcome.job;
  return {
    status: 202, // Contract demo chọn replay 202 với cùng job.
    headers: {
      Location: "/v1/export-jobs/" + encodeURIComponent(job.id),
      "Retry-After": "5",
      "Content-Type": "application/json",
      "Cache-Control": "no-store"
    },
    body: toPublicJobDto(job)
  };
}
```

Quan trọng: nếu authorization bị thu hồi sau khi tạo job, cần policy rõ cho jobs cũ; tạo/lookup idempotency **không được bypass authorization**. `createOrFindByKey` phải kiểm key scope và fingerprint trong một critical section/transaction có ràng buộc duy nhất, không phải find-then-insert không khóa.

### 29.2. Worker tạo artifact

```typescript
async function processExport(jobId: string) {
  const lease = await jobStore.acquireLeaseWithFencing(jobId);
  if (!lease) return; // Another worker owns it.

  // Mỗi attempt sử dụng object tạm riêng, không ghi đè final artifact.
  const upload = await storage.beginPrivateMultipartUpload({
    attemptObjectKey: lease.uniqueAttemptKey
  });

  let committedRows = 0;
  const digest = createSha256Stream();

  try {
    const spec = await jobStore.getImmutableSpec(jobId, lease);
    const source = await snapshotReader.openAuthorizedSource(spec);

    for await (const batch of source.readBatches()) {
      await jobStore.assertLeaseAndNotCancelled(jobId, lease);
      const bytes = serializeBatchSafely(batch, spec.format, spec.columns);

      // Việc upload có backpressure và durable acknowledgments.
      await upload.write(bytes);
      digest.update(bytes);
      committedRows += batch.length;

      // Progress là observation, không phải kết quả cuối.
      await jobStore.publishProgressIfLeaseCurrent(jobId, lease, {
        phase: "extracting",
        completed: committedRows,
        units: "rows"
      });
    }

    await jobStore.assertLeaseAndNotCancelled(jobId, lease);
    const object = await upload.completeAndVerify();
    const manifest = {
      objectKey: object.privateKey,
      sizeBytes: object.sizeBytes,
      sha256: digest.finalizeHex(),
      rowCount: committedRows,
      snapshot: source.snapshotDescriptor
    };

    // Conditional commit: only current owner can mark success.
    const committed = await jobStore.commitSuccessIfLeaseCurrent(
      jobId, lease, manifest
    );
    if (!committed) {
      // Artifact là orphan candidate, scheduled for cleanup.
      await cleanupQueue.schedule(object.privateKey);
    }
  } catch (err) {
    await upload.abortIfIncomplete();
    await jobStore.recordAttemptFailureOrRetry(
      jobId, lease, classifyExportFailure(err)
    );
  } finally {
    await jobStore.releaseLeaseIfCurrent(jobId, lease);
  }
}
```

**Giới hạn của pseudocode:** thực tế cần kiểm source cursor, snapshot retention, multipart part acknowledgments, progress checkpoint durability, checksum **đúng byte representation**, JSON/CSV newline/quoting, authorization lifecycle, cancellation race, transient vs terminal errors và cleanup idempotency. `committedRows` trong code tăng sau `upload.write`; implementation có buffer thì có thể **chưa thực sự bền**, do đó đừng dùng biến này làm durable restart checkpoint nếu chưa có xác nhận object parts.

### 29.3. Không thực hiện job trong request thread

Ngay cả khi worker được gọi qua một queue, nếu API submit chờ worker làm 40 phút trước khi trả `202` thì thiết kế async mất tác dụng. API nên chỉ chờ **validation, authorization, quota và durable job creation**; work dài chạy độc lập. Thời gian chờ submit vẫn cần SLO và timeout riêng.

## 30. Consumer pseudocode: submit một lần, theo dõi và tải có kiểm chứng

Ví dụ sử dụng cú pháp TypeScript gần thực tế; nó **minh họa flow**, chưa phải SDK production hoàn chỉnh. Các operations lưu file, kiểm SHA-256 và quản lý credential cần implementation riêng cho Node/browser/mobile.

### 30.1. Lưu logical intent trước khi submit

```typescript
type ExportIntent = {
  stableKey: string;    // Persisted trước attempt đầu.
  request: {
    resource: "orders";
    format: "csv";
    filter: {
      createdFrom: string;
      createdBefore: string;
    };
    columns: string[];
  };
  jobId?: string;
};

async function submitOnce(
  intent: ExportIntent,
  accessToken: string
): Promise<string> {
  const response = await fetch("https://api.shop.example/v1/export-jobs", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": intent.stableKey
    },
    body: JSON.stringify(intent.request),
    redirect: "error"
  });

  if (response.status !== 202) {
    throw await toSafeExportError(response);
  }
  const job = await response.json();
  if (typeof job.id !== "string" || !job.id) {
    throw new Error("Missing export job id");
  }
  await localJobStore.persistJobLink(intent.stableKey, job.id);
  return job.id;
}
```

`localJobStore` và `toSafeExportError` là **abstract adapter APIs** do ứng dụng triển khai. Khi submit timeout, caller phải **retry cùng `stableKey` và cùng payload** thay vì tạo key mới; sau `202`, lưu `jobId` bền trước khi dựa vào một session UI có thể bị đóng.

### 30.2. Poll với stop conditions

```typescript
type JobStatus =
  | "queued" | "running" | "cancelling"
  | "succeeded" | "failed" | "cancelled" | "expired";

async function waitForExport(
  jobId: string,
  token: string,
  maxPolls = 200
): Promise<any> {
  const apiOrigin = "https://api.shop.example";
  const target = new URL(
    "/v1/export-jobs/" + encodeURIComponent(jobId),
    apiOrigin
  );
  let delayMs = 5000;

  for (let poll = 0; poll < maxPolls; poll++) {
    const response = await fetch(target, {
      headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      redirect: "error"
    });

    if (response.status === 429 || response.status === 503) {
      // Production parser phải hỗ trợ Retry-After delta-seconds/HTTP-date,
      // có total deadline, random jitter, bounds và cancellation.
      await boundedSleep(delayMs);
      delayMs = Math.min(30000, delayMs * 2);
      continue;
    }
    if (response.status !== 200) throw await toSafeExportError(response);

    const job = await response.json();
    const status: JobStatus = job.status;
    if (status === "succeeded") {
      if (!job.result?.artifactId || !job.result?.downloadUrl) {
        throw new Error("Completed job missing artifact manifest");
      }
      return job;
    }
    if (status === "failed" ||
        status === "cancelled" ||
        status === "expired") {
      throw new Error("Terminal export outcome: " + status);
    }
    if (!["queued", "running", "cancelling"].includes(status)) {
      throw new Error("Unsupported export job status");
    }

    await boundedSleep(delayMs);
    delayMs = Math.min(30000, Math.round(delayMs * 1.5));
  }
  throw new Error("Polling budget exhausted; persist job for later");
}
```

`boundedSleep` là helper ứng dụng (không phải browser timer được định nghĩa trong ví dụ). Production cần **wall-clock deadline**, `AbortSignal`, jitter, `Retry-After` parser, handle `304` nếu bật conditional GET, token refresh và foreground/background workflow. Khi hết polling budget, job **vẫn có thể đang chạy**; không được tự tạo job mới hoặc ghi job failed.

### 30.3. Download theo API cùng origin

```typescript
async function openDownload(
  job: { id: string; result: { artifactId: string; downloadUrl: string } },
  token: string
) {
  const apiOrigin = "https://api.shop.example";
  const target = new URL(job.result.downloadUrl, apiOrigin);

  // Không forward bearer token tới URL ngoài API origin.
  if (target.protocol !== "https:" || target.origin !== apiOrigin) {
    throw new Error("Untrusted download target");
  }
  const response = await fetch(target, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "text/csv"
    },
    redirect: "manual"
  });

  if (response.status === 200 || response.status === 206) {
    // Production: stream response.body to file sink with backpressure,
    // validate Content-Range/ETag/length/digest and abort on mismatch.
    return response;
  }
  if (response.status === 303) {
    // Need trusted Location validation and separate request with NO
    // API Authorization header; browser manual redirects may be opaque.
    throw new Error("Use signed URL handoff flow for this client runtime");
  }
  throw await toSafeExportError(response);
}
```

**Đặc biệt:** một số browser Fetch manual redirect responses có `opaqueredirect`, không cho JavaScript đọc `Location`. Nếu cần tải trực tiếp từ browser qua signed URL, cân nhắc API endpoint **trả JSON gồm URL cấp mới** (được authorize) hoặc một flow chuyển hướng mà trình duyệt tự xử lý đúng yêu cầu UX; không viết code dựa vào khả năng đọc header mà runtime không cung cấp. Khi fetch signed URL riêng, **không gửi API bearer token** sang storage origin.

### 30.4. Không thể so SHA-256 chỉ bằng “file đã tải về”

Client cần tính digest **trên đúng representation bytes đã cam kết**, không phải trên string CSV sau khi parser normalize newline hay convert encoding. Với Range resume, phải ghép các byte ranges chính xác, dùng strong validator/cùng artifact ID và so final size/digest sau khi hoàn tất. Nếu hash sai, không nhập dữ liệu; báo lỗi và hỗ trợ download lại/đối soát.

## 31. Contract testing: kiểm consumer và provider tại các ranh giới

### 31.1. Consumer-facing contract scenarios

| Scenario | Provider state | Expected interaction |
| --- | --- | --- |
| Submit hợp lệ | Tenant authorized, quota còn | `POST` → `202` + `Location`/ID. |
| Retry cùng key/payload | Job đã tồn tại | Cùng job ID, replay semantics đúng. |
| Retry cùng key khác payload | Key đã bound fingerprint | `409` stable code. |
| Poll khi queued | Job chưa được claim | `200 status:queued`. |
| Poll khi running | Worker phase extracting | `200 status:running` + progress structure. |
| Poll khi failed | Job terminal error | `200 status:failed` + error code, no artifact. |
| Poll khi succeeded | Artifact finalized | `200 status:succeeded` + manifest/download endpoint. |
| Poll khi cancelled | Cancel hoàn tất | `200 status:cancelled`, không có file. |
| Download khi running | Artifact chưa có | `409 EXPORT_NOT_READY` theo contract. |
| Download khi succeeded | Authorized + artifact alive | `200` file bytes hoặc `303` redirect. |
| Download hết hạn artifact | Artifact retention elapsed | `410` hoặc policy khác được công bố. |
| Download expired signed link | Artifact vẫn còn | Lấy URL mới qua authenticated API, không submit job mới. |
| Range download | File immutable + Range supported | `206` valid Content-Range, hoặc `200` full. |
| Invalid Range | Range ngoài bounds | `416`, client recompute/restart. |
| Unauthorized job | Other tenant credential | Không tiết lộ job/manifest/bytes. |
| Quota exceeded | Tenant vượt quota | `429`/`Retry-After` nếu có. |
| Gateway lỗi | Edge proxy unavailable | Consumer không assume JSON Problem Details. |

### 31.2. CDC trên mock khác server thật

Một mock có thể trả `202`, `running`, `succeeded` theo scripts và file giả đúng schema. Nó giúp UI/SDK phát triển sớm, **không chứng minh** queue/job durability, snapshot correctness, worker fencing, object storage authorization, checksum, download resume hay retry sau commit. Provider verification nên chạy các interactions chính trên implementation thật với provider states xác định, sau đó integration/fault/security tests bao phủ phần không thể test qua static mock.

### 31.3. OpenAPI không tự xác minh tiến độ

`progress.completed` integer và `percent` trong khoảng 0–100 vẫn có thể sai: backend đếm rows thử rồi retry, phần trăm giảm ngược, job `succeeded` trước upload finalize, hoặc rowCount khác file thực. Cần property/state-machine tests và đối soát manifest.

## 32. Kiểm thử concurrency, dữ liệu lớn và fault injection

Các trường hợp sau nhắm vào **sự thật của hệ thống**, không chỉ response shape:

| Kịch bản | Cách kích hoạt | Bất biến cần giữ |
| --- | --- | --- |
| **Submit lost response** | Commit job rồi cắt kết nối trước `202`. | Retry cùng key nhận cùng job, không nhân jobs. |
| **Double-submit đồng thời** | 20 `POST` cùng key/payload. | Một logical job; response replay/conflict đúng. |
| **Key reuse với payload khác** | 2 request khác columns nhưng cùng key. | Không ghép sai intents; `409` theo contract. |
| **DB commit + queue publisher crash** | Dừng process giữa outbox và publish. | Job vẫn được pickup/reconcile, không kẹt vĩnh viễn. |
| **Queue redelivery** | Gửi cùng `ExportRequested` nhiều lần. | Không tạo nhiều artifact public đối nghịch. |
| **Worker lease expires** | Worker A pause, worker B claim. | Worker A không overwrite job/artifact của B. |
| **Upload incomplete** | Cắt storage network giữa multipart parts. | Không công bố `succeeded`, temp parts được dọn. |
| **Object uploaded, DB commit fails** | Fail transaction sau finalize. | Không lộ artifact orphan; cleanup/recovery. |
| **Database snapshot expired** | Kéo dài job qua retention của source snapshot. | Fail/retry theo policy, không lén đổi dataset. |
| **Concurrent inserts/deletes** | Chỉnh tập orders khi worker quét. | Snapshot mode không duplicate/miss so với tập đã chốt. |
| **Filter mutation** | Orders đổi status trong lúc xuất. | Dataset membership đúng semantics snapshot/watermark. |
| **Cancel vs finalize** | Gửi cancel ngay trước commit success. | Một terminal outcome hợp lệ, không hai outcomes. |
| **Progress attempt reset** | Retry worker sau progress 90%. | Không báo nhầm 99–100% nếu bytes chưa bền. |
| **Download interrupted** | Mất kết nối khi đã tải 1 MiB. | Resume đúng 206/etag hoặc tải lại, digest cuối đúng. |
| **Range ignored** | Server trả `200` cho request Range. | Client không nối full file vào phần đã có. |
| **Artifact changed** | ETag/object ID mới giữa downloads. | Client không ghép hai versions, kiểm digest. |
| **Signed URL expired** | Đợi quá TTL 15 phút. | Xin URL mới sau authorization, không tạo job mới. |
| **Permission revoked** | Thu hồi bulk-export role trước download. | Không cấp URL mới; policy với URL còn sống rõ. |
| **Other tenant** | Token B gọi job/artifact A. | Không thấy job metadata, count, file bytes ngoài quyền. |
| **CSV injection** | Field text bắt đầu bằng `=HYPERLINK(...)`. | Serializer bảo vệ phù hợp policy, data semantics rõ. |
| **Large IDs/precision** | `externalOrderId:"000017"`, integer lớn. | Không mất leading zeros hoặc numeric precision. |
| **Source service outage** | Upstream timeout giữa export. | Retryable/terminal outcome đúng, không báo hoàn tất giả. |
| **Worker disk full** | Bật quota ở temp filesystem. | Fail/retry có kiểm soát, không corrupt output public. |
| **Storage quota pressure** | Không còn dung lượng object storage. | Không công bố succeeded trước durable finalization. |
| **Cleanup/race** | Expire artifact khi client đang tải. | Contract tải/retention rõ; không cấp mới sau expiry. |
| **Telemetry** | Lỗi xuất nhiều ở tenant A. | Metrics không chứa high-cardinality raw IDs/PII. |

### 32.1. Test với dataset có thể đối soát

Cho một snapshot cố định gồm 1.003 orders: 10 orders trùng `createdAt`, 2 orders có mã `"00017"` khác tenant, 1 record có CSV quote/newline và 1 record chứa formula-like text. Chạy export với batch size 100, so **tập IDs, row count, column values/units và digest** sau khi parse. Đừng chỉ assert “file có 1.003 dòng” nếu header count, newline inside quoted field và duplicate IDs có thể làm kết quả đánh lừa.

### 32.2. Chạy provider tests theo quyền thật

Nếu test harness cho mọi worker quyền đọc toàn bộ tenants, một test export đúng format chưa kiểm isolation. Cần test credentials/authorization path đúng, thêm negative tests và filters ở storage layer. Seed source data rõ ràng; không dùng production PII trong fixtures.

### 32.3. Tránh flaky bằng state setup riêng

Chạy nhiều jobs/test tenants song song có thể trùng file names, idempotency keys và row counts. Sử dụng unique namespace/IDs cho mỗi test run, stable test clock, isolated object prefix và explicit teardown. Một test hỏng vì storage test fixture bị xóa bởi job khác phải được phân loại **harness failure**, không biến thành proof rằng provider compatibility sai.

## 33. Non-functional design: throughput, latency, chi phí và recovery

Một API export “đúng chức năng” nhưng làm database production nghẽn 40 phút có thể vẫn là **thiết kế không đạt yêu cầu**.

### 33.1. Đánh giá công suất theo resources thật

```text
job CPU = serialize rows + encode/escape/compress
job I/O = DB reads + network + storage writes
download I/O = storage reads + egress bandwidth
total cost = query + compute + temporary parts + artifact retention
             + download retries + observability
```

Một export 2 GiB có thể làm tải network >2 GiB do multipart retries, bản sao tạm, replication và số lần download; không tính đơn giản size của một file để suy toàn bộ tài nguyên.

### 33.2. Cần backpressure

```text
DB scan (fast) → CSV encoding (medium) → Object upload (slow)
```

Nếu worker đọc nhanh hơn storage upload, bộ đệm sẽ tăng. Worker cần **bounded buffers**, streaming-aware serializers, flow control khi write chậm, cancellation và per-worker memory budget. `await write(bytes)` trong pseudocode chỉ hữu ích nếu underlying upload implementation thật sự giới hạn outstanding bytes.

### 33.3. Tách queue theo workload khi cần

Một file 50 GiB không nên chiếm hết workers của các exports nhỏ. Có thể phân lớp theo estimated cost, ưu tiên nhỏ/lớn, fair scheduling theo tenant, batch sizing, worker pools riêng, query resource group trên DB và preemption khi phù hợp. Nhưng “ước lượng cost” có thể sai, nên có runtime caps/alerts.

### 33.4. SLO cần có định nghĩa đo lường

Ví dụ tiêu chí nội bộ:

| SLI/SLO ví dụ | Scope | Lưu ý |
| --- | --- | --- |
| 99% submissions trong 2 giây | POST trong quota, store healthy | Chỉ submit, không bao gồm tạo file. |
| 95% jobs 100k rows hoàn tất trong 5 phút | CSV, giờ bình thường | Không áp cho mọi dataset size. |
| 99.9% succeeded artifacts tải được trong retention | Đúng quyền, storage available | Có test probe bảo vệ privacy. |
| 100% jobs terminal có manifest hoặc error code | Metadata consistency | Không phải bảo đảm không bug. |
| Orphan objects được cleanup theo policy | Storage reconciliation | Cần đo backlog và age. |

Đây là **giá trị minh họa**, không phải chuẩn ngành; đội sản phẩm phải đo baseline và thương lượng SLO với consumers. Không áp SLO vô điều kiện cho data source đang outage hoặc mọi loại export không cùng cost.

### 33.5. Recovery phải được thiết kế từ đầu

Một operator cần có khả năng xem job state/history/attempts, xác định stuck lease, retry có kiểm soát, gỡ dead-letter, dọn orphan objects và vô hiệu signed access khi sự cố quyền truy cập. Không để người vận hành phải sửa thủ công `status='succeeded'` chỉ để “có file”, vì như vậy làm sai state invariants.

## 34. Design review: so sánh bốn phương án kiến trúc

| Phương án | Khi phù hợp | Lợi ích | Giới hạn lớn |
| --- | --- | --- | --- |
| **A. Sync GET streaming** | File nhỏ, tính toán ngắn, client chịu stream, không cần job state. | API đơn giản, không cần queue/retention. | Timeout khó phục hồi, ngắt giữa file, resource coupling. |
| **B. Async job + API proxy** | Cần auth tập trung, files vừa/lớn, dễ thu hồi quyền theo request. | Job state/progress rõ, stream qua cùng API. | Bandwidth/cost và API connection limits. |
| **C. Async job + presigned storage download** | Files rất lớn, server-to-server/batch, storage hỗ trợ Range. | Scale egress tốt hơn, giảm tải API. | Signed URL security/TTL/cors/redirect/retention. |
| **D. Snapshot/export dataset service chuyên dụng** | Quy mô rất lớn, nhiều queries, compliance/reconciliation chặt. | Read replicas/materialized outputs, isolation workload. | Đầu tư vận hành/storage/consistency phức tạp hơn. |

### 34.1. Decision record cho case study

**Lựa chọn minh họa:** C, với API status/resource có auth, object storage private và signed URL ngắn hạn, kèm khả năng API proxy đối với consumers không hỗ trợ redirect. Lý do: file có thể nhiều gigabyte, cần chịu timeout, tải tiếp, và tránh API gateway phải chở toàn bộ bytes.

**Điều kiện tiên quyết:** có object-level auth lúc cấp URL, không lộ URL trong logs, size/digest/immutable artifacts, Range + ETag kiểm chứng, policy thu hồi quyền, TTL và retention rõ, source consistency được thiết kế.

**Rủi ro còn lại:** signed URLs sống sau khi permission bị thu hồi, storage outage, worker costs, snapshot lag. Các rủi ro này phải có mitigations và mức chấp nhận business, không bị xóa chỉ vì chọn một ô trong bảng.

### 34.2. Khi A có thể tốt hơn C?

Nếu chỉ xuất tối đa 5.000 records, response thường xong trong 1–2 giây, không cần lưu artifact, và consumer chỉ có nhu cầu UI tải tức thì, một sync GET có streaming an toàn có thể đủ. Đừng ép mọi API nhỏ vào queue/job store phức tạp mà không có yêu cầu.

### 34.3. Quyết định phải xem cả phương án không làm

Nếu nhóm không thể đảm bảo snapshot consistent cho báo cáo tài chính, công bố rõ giới hạn hoặc dừng feature cho tới khi có pipeline phù hợp; không ra mắt một file “đẹp” nhưng thiếu business records. Nếu signed URLs không thể đáp ứng thu hồi quyền ngay, dùng API proxy hoặc giải pháp khác thay vì giả rằng TTL ngắn giải quyết mọi security requirement.

## 35. Case study tổng hợp: export 15 triệu đơn cho đối tác ERP

### 35.1. Tình huống ban đầu

Merchant A cần xuất tất cả đơn đã xác nhận trong tháng 11 để đối soát tổng doanh thu. Consumer là batch worker ERP, có thể bị restart bất kỳ lúc nào. Hệ nguồn tiếp tục có cập nhật trạng thái, đơn mới và hoạt động của nhiều tenants khác.

Thiết kế v0:

```text
GET /orders/export?month=2026-11
  → Controller chạy COUNT rồi SELECT toàn bộ
  → ORM load tất cả Order entities vào RAM
  → Convert CSV trong một HTTP request
  → Trả 200 + bytes sau 20–45 phút nếu còn kết nối
```

Trong production, có các sự cố:

1. Gateway timeout ở phút thứ 2 trong khi backend tiếp tục query.
2. ERP retry GET; nhiều queries lớn chạy song song, tăng DB CPU.
3. Query sử dụng offset paging và `ORDER BY updatedAt DESC`; một số đơn bị lặp hoặc bỏ khi status thay đổi.
4. Container thiếu RAM vì materialize triệu records trước serialization.
5. Controller trả một phần file rồi connection reset, ERP tưởng đó là file đủ vì parse được những dòng đầu.
6. File CSV có `externalOrderId:"000017"` nhưng spreadsheet importer chuyển thành số 17, làm đối soát không khớp.
7. Đôi lúc download từ bucket tạm được đặt public để “dễ truy cập”; vô tình tạo rủi ro lộ dữ liệu toàn tenant.
8. Support chỉ thấy nhiều `HTTP 504`, không biết job có hoàn tất hay không.

Chỉ thêm timeout của gateway lên 1 giờ sẽ **không giải quyết** các lỗi dữ liệu, privacy, retry và resource coupling.

### 35.2. Thiết kế v1 được đề xuất

**Hợp đồng submit:** `POST /v1/export-jobs` + `Idempotency-Key` ổn định, filter tháng 11, columns allowlist. Server xác thực tenant A, giới hạn quota, tạo job bền và trả `202` cùng `Location` trong thời gian ngắn.

**Hợp đồng monitor:** `GET /v1/export-jobs/{jobId}` trả state/phase/progress. `GET` có thể trả `200` dù job `failed`; consumer phân biệt theo body.

**Hợp đồng snapshot:** chọn một source watermark có thẩm quyền, hoặc materialize snapshot theo cơ chế hỗ trợ. Không dùng updatedAt offset trên live result set nếu hứa completeness.

**Hợp đồng artifact:** chỉ `succeeded` sau finalize; manifest có `rowCount`, `sizeBytes`, `sha256`, `artifactId` và `artifactExpiresAt`; file immutable trong lifetime.

**Hợp đồng download:** authenticated download endpoint cấp short-lived signed URL cho private object; hỗ trợ Range/ETag nếu storage và client được test; không gửi API bearer tới storage host.

**Hợp đồng phục hồi:** retries submit dùng cùng key; job failures có stable codes; downloads có thể resume/restart, kiểm digest; artifact retention/URL TTL khác nhau.

### 35.3. Timeline thành công

```mermaid
sequenceDiagram
    participant E as ERP Worker
    participant A as Export API
    participant DB as Job Store
    participant W as Export Worker
    participant S as Private Storage
    E->>A: POST /export-jobs + key K
    A->>DB: Commit job + idempotency + outbox
    DB-->>A: exp_01JABC
    A-->>E: 202 Location /export-jobs/exp_01JABC
    W->>DB: Claim job (lease/fencing)
    W->>W: Read snapshot + serialize batches
    W->>S: Upload temporary artifact
    S-->>W: Verified durable object
    W->>DB: Conditional succeeded + manifest
    E->>A: GET /export-jobs/exp_01JABC
    A-->>E: 200 succeeded + artifact metadata
    E->>A: GET /export-jobs/exp_01JABC/download
    A->>A: Authorize tenant + artifact retention
    A-->>E: 303 short-lived signed URL
    E->>S: GET signed URL, no API bearer header
    S-->>E: 200/206 file bytes
    E->>E: Verify size, digest, rows, source watermark
```

Đây là **một nhánh thành công**; production cần xử lý lỗi tại bất kỳ bước nào. Đặc biệt, `303` ở API path không bảo đảm mọi HTTP client tự làm đúng redirect/signed-URL flow; cần test runtime của ERP.

### 35.4. Timeline lỗi mất phản hồi submit

```text
09:00:00 ERP gửi POST key K, request fingerprint F
09:00:01 API commit exp_01JABC + outbox
09:00:02 Network drops before ERP gets 202
09:00:05 ERP retry POST key K, fingerprint F
09:00:05 API lookup existing exp_01JABC
09:00:05 API trả 202 + same Location
09:00:06 ERP lưu jobId, bắt đầu poll
```

Nếu ERP tạo key K2 vì nghĩ request đầu chưa nhận, sẽ có nguy cơ job thứ hai; vì thế contract, SDK và consumer persistence đều phải hỗ trợ stable logical key.

### 35.5. Timeline worker crash sau upload

```text
09:04:00 Worker A hoàn tất upload object attempt-A
09:04:01 Worker A crash trước DB commit succeeded
09:04:15 Lease hết hạn
09:04:16 Worker B claim với fencing token mới
09:04:18 Worker B kiểm checkpoint/resume/restart theo policy
09:05:00 Worker B finalize attempt-B và commit manifest
09:05:01 Cleanup queue xóa attempt-A nếu là orphan
```

Trong giai đoạn giữa, consumer có thể vẫn thấy `running`/retrying. Không bao giờ trả artifact attempt-A cho consumer chỉ vì object bytes đã tồn tại. Worker A không được phép sau đó overwrite manifest hoặc xóa attempt-B.

### 35.6. Timeline download bị ngắt

```text
ERP GET signed URL và tải 1048576 bytes
Connection reset
ERP lưu artifactId + ETag + bytes offset
Signed URL hết hạn
ERP GET authorized /download để lấy link mới
ERP xác minh artifactId/ETag không đổi
ERP GET new URL với Range: bytes=1048576-
Storage trả 206 + Content-Range hợp lệ
ERP ghép bytes, tính SHA-256 toàn file
ERP so size/sha256/rowCount và mới bắt đầu import
```

Nếu response lại `200` full file, ERP phải **tải lại từ đầu hoặc xử lý theo một strategy rõ**, không nối bừa bytes mới vào phần cũ. Nếu artifact ID/ETag thay, không resume xuyên hai objects.

### 35.7. Một điểm cần review sâu: “đủ dữ liệu” nghĩa gì?

Giả sử report tài chính cần trạng thái đơn *as of* cuối tháng; export đọc trạng thái hiện tại vào ngày 27/11 không thể tự biết trạng thái ngày 30/11 trong tương lai. Nếu xuất tháng 11 vào cuối tháng, cần chọn **cutoff cụ thể** (ví dụ 2026-12-01T00:00:00Z) và nguồn hỗ trợ as-of snapshot; nếu đang chạy trước cutoff, contract phải cho biết dataset chưa phải báo cáo khóa sổ. Không lấy timestamp hiện tại rồi tự gọi “month-end snapshot”.

Khi report phải kết hợp Orders và Payments, cần thiết kế một watermark/canonical ledger hoặc reconciliation đủ tin cậy giữa hai hệ; **checksum file không chứng minh số tiền thu đã được đối soát đúng**.

### 35.8. Acceptance criteria

Một nhóm có thể chấp nhận v1 khi:

- Submit đúng quyền trả `202` nhanh và job tồn tại sau restart API.
- Hai submit cùng key/payload (kể cả concurrent) quy về một job có thẩm quyền.
- Worker restart, lease expiry và queue duplicate không sinh hai published artifacts cùng job.
- Trạng thái `succeeded` chỉ xuất hiện với manifest/file đã verify.
- Snapshot mode cho đúng tập records so với test dataset cố định, không duplicate/missing.
- Tiến độ phản ánh phases/counters có nghĩa, không “100%” trước finalize.
- Tenant B không thấy job A, progress, row count, metadata hoặc bytes.
- Presigned URL không bị log/forward bearer; quyền cấp link được kiểm.
- Download Range/HEAD/ETag, lỗi `200` full, `206` partial, `416` invalid đều xử lý đúng.
- Client kiểm size, checksum, total records và có đường phục hồi nếu link hết hạn.
- TTL/retention cleanup xóa cả temp và final objects đúng policy.
- Canary/monitor có alerts cho stuck jobs, failed finalization, orphan objects và exports bất thường.

### 35.9. Quyết định sau review

**Go** khi business semantics của snapshot, quyền dữ liệu, state machine, durability, retry, file integrity và giới hạn tải đã được triển khai/kiểm chứng; **No-go** khi chỉ có `202` và mock progress nhưng chưa có cách tạo artifact đúng, hoặc khi không thể chống cross-tenant leak. Một đề xuất cải tiến HTTP status không chữa được sai sót ở source data consistency.

## 36. Bài tập vận dụng và tự kiểm tra thiết kế

**Bài 1 — Chọn HTTP method.** Vì sao tạo export job mới qua `POST` thường phù hợp hơn `GET /export?start=true`? Điều này có đồng nghĩa GET luôn rẻ không?

**Bài 2 — `202`.** Provider trả `202 + Location` nhưng worker chưa chạy. Client có được hiển thị “Tải file ngay” không? Điều gì mới chứng minh artifact ready?

**Bài 3 — `201` hay `202`.** Có trường hợp tạo job trả `201` hợp lý không? Vì sao bài học chọn `202`?

**Bài 4 — Status.** `GET /export-jobs/exp-1` trả `HTTP 200 {"status":"failed"}`. Request GET thành công hay export thành công?

**Bài 5 — Progress estimate.** Worker xử lý 325.000 rows, total dự báo một triệu. Có nên cam kết progress 32,5% tổng job không?

**Bài 6 — Phase percentage.** Upload 50% bytes nhưng còn verify checksum. Có nên dùng 50% này như phần trăm toàn bộ export?

**Bài 7 — Terminal state.** Worker ghi `succeeded` trước rồi mới upload file. Bug gì có thể xảy ra?

**Bài 8 — Idempotency.** API đã ghi job nhưng response `202` bị mất. Consumer nên retry với cùng `Idempotency-Key` hay key mới?

**Bài 9 — Fingerprint.** Hai submits cùng key nhưng khác thứ tự `columns`, trong CSV thứ tự cột có ý nghĩa. Có nên coi requests là giống nhau?

**Bài 10 — Queue gap.** API tạo job và trả `202` nhưng crash trước publish queue. Cơ chế nào giúp tránh job kẹt?

**Bài 11 — Double worker.** Worker A mất lease, B hoàn tất, A tỉnh lại và cố overwrite file. Chỉ kiểm `status=running` đã đủ chưa?

**Bài 12 — Progress crash.** Worker báo 900.000 rows processed nhưng mới upload bền 600.000. Restart có nên resume từ row 900.001 không?

**Bài 13 — Cancel race.** User yêu cầu hủy khi worker gần finalize. Có thể outcome cuối vẫn `succeeded` không?

**Bài 14 — Job vs artifact.** Client tải file bị ngắt do Wi-Fi. Có phải job đã `failed`?

**Bài 15 — Private download.** Một URL ký sẵn bị gửi nhầm qua chat. Vì sao vẫn là sự cố bảo mật dù không có bearer token?

**Bài 16 — Link TTL.** Presigned URL 15 phút hết hạn nhưng artifact retention còn 7 ngày. Client có nên tạo job mới?

**Bài 17 — BOLA.** Tenant B đoán `jobId` của tenant A và gọi download endpoint. Backend phải kiểm gì?

**Bài 18 — `206`.** Client gửi `Range: bytes=1048576-` và server trả `200` toàn file. Nếu client nối response vào phần đã tải sẽ ra sao?

**Bài 19 — `416`.** Client yêu cầu bytes từ offset lớn hơn file size. Vì sao `416` khác lỗi business export?

**Bài 20 — ETag và digest.** Có nên mặc định ETag từ object storage chính là SHA-256 của file không?

**Bài 21 — Metadata.** `rowCount=1,000,000` trong manifest có chứng minh export đủ mọi record của snapshot chưa?

**Bài 22 — Snapshot.** Export dùng `ORDER BY createdAt DESC` và `OFFSET` qua các pages khi dữ liệu bị insert ở đầu. Điều gì có thể xảy ra?

**Bài 23 — Watermark.** Một event xảy ra lúc 08:00 nhưng đến hệ nguồn lúc 09:10; snapshot chọn “đã ingest trước 09:00”. Event đó có được bao gồm không?

**Bài 24 — Cross-service.** Report join Orders snapshot 09:00 với Payments snapshot 09:05. Có thể tuyên bố global snapshot nhất quán không?

**Bài 25 — CSV.** Đối tác mở CSV bằng bảng tính và `externalOrderId:"000017"` biến thành 17. Vấn đề thuộc contract nào?

**Bài 26 — CSV injection.** Field tự do bắt đầu bằng công thức spreadsheet. Dùng CSV quotes có luôn vô hiệu hóa không?

**Bài 27 — Quota.** Một tenant gửi 10.000 jobs và chiếm worker slots. Vì sao rate-limit POST chưa chắc bảo vệ fairness?

**Bài 28 — Signed URL revoke.** Một user bị thu hồi permission khi signed URL còn 10 phút. Hệ thống có bảo đảm không tải được nữa ngay không?

**Bài 29 — Polling.** Client poll job 20 lần/giây, hàng ngàn clients cùng chạy. Hệ quả gì và policy tốt hơn?

**Bài 30 — `304`.** Server trả `304` cho GET job. Nó có nghĩa job thành công hay không đổi? Client cần gì để đọc trạng thái?

**Bài 31 — Webhook.** Provider gửi `export.succeeded` hai lần do ACK mất. Consumer cần gì để tránh xử lý lặp?

**Bài 32 — Lỗi job.** Job status `failed` do source unavailable. Có nên mọi `GET job` trả `503` đến khi job retry được không?

**Bài 33 — Retention.** Bucket lifecycle xóa file nhưng DB job vẫn `succeeded` và `expiresAt` chưa tới. Vì sao đây là contract violation?

**Bài 34 — SLO.** “Mọi export xong trong 2 phút” có thể hợp lý cho cả 1000 rows và 100 triệu rows không?

**Bài 35 — Thiết kế vừa đủ.** Với file 100 KB tạo trong 200 ms, lúc nào sync GET streaming có thể hợp lý hơn async job?

**Bài 36 — Test acceptance.** Vì sao test HTTP 202/200 và JSON schemas không đủ để chứng minh file xuất đúng dữ liệu?

<details>
<summary>Gợi ý đáp án</summary>

1. `POST` diễn đạt ý định tạo một job có side effect/tốn chi phí; `GET` là safe method không nên âm thầm khởi tạo công việc. GET vẫn có thể tốn CPU/DB, không phải free.
2. Chưa. `202` chỉ accepted. Cần job `succeeded` với manifest/file đã finalize và quyền tải hợp lệ.
3. Có, nếu trả `201` khi job resource được tạo và contract phân biệt rõ việc tạo job với hoàn thành export. Bài chọn `202` để nhấn mạnh xử lý async.
4. GET thành công khi đọc job representation; business export failed theo body. Không đồng nhất HTTP status của monitor với job outcome.
5. Không nếu total estimated và chưa đo cả phases; có thể báo rows đã xử lý, total estimated, `percent:null`.
6. Không. Đây là upload-phase percent, còn verify/công bố artifact chưa xong.
7. Client thấy succeeded nhưng download 404/corrupt; state không phản ánh durability. Phải finalize/verify artifact trước conditional success commit.
8. Cùng key và cùng normalized logical request; lookup/replay job cũ theo idempotency contract.
9. Không nếu column order quyết định thứ tự CSV; fingerprint phải bảo toàn nghĩa đó và trả conflict cho same key/different intent.
10. Atomic DB transaction ghi job + outbox event, dispatcher/reconciliation phát lại event bền vững.
11. Chưa. Cần fencing token/lease version checks trên các writes và immutable per-attempt object keys, không chỉ status.
12. Không. Checkpoint phải tương ứng với bytes/chunks đã commit bền; restart từ 900001 làm mất rows chưa upload.
13. Có nếu success commit thắng race theo contract; `cancelling` không hứa cancelled chắc chắn.
14. Không. Client download attempt failed; job/artifact có thể vẫn succeeded, cần tải lại/resume đúng.
15. Signed URL là bearer capability trong TTL; người nhận có thể truy cập file nếu không bị hạn chế thêm. Cần bảo vệ URL/redact logs và TTL/policy.
16. Không. Xin link mới qua authenticated download endpoint nếu artifact còn retention và caller có quyền.
17. Object-level authorization trên job/artifact, trusted tenant/principal, permissions, retention; ID khó đoán không thay bảo mật.
18. File bị lặp bytes đầu và digest sai; `200` là full representation, phải tải lại hoặc xử lý đúng kế hoạch, không ghép như `206`.
19. `416` phản ánh Range request không thỏa trên representation; job business có thể vẫn succeeded, client cần kiểm size/ETag/offset.
20. Không. ETag không luôn là cryptographic digest; phải có `sha256` độc lập được tính trên bytes cam kết.
21. Chưa. Đó là số rows trong artifact; completeness còn phụ thuộc đúng snapshot/watermark/filter, missing/duplicate detection và reconciliation.
22. Inserts/deletes dịch offset, có thể lặp hoặc bỏ rows. Stable ordering không tạo snapshot consistency.
23. Không nếu watermark định nghĩa theo commit/ingest sequence trước 09:00; event đến muộn phải có reconciliation/change feed riêng.
24. Không tự động. Hai snapshots khác thời điểm không tạo global consistent cut; cần protocol/ledger/watermark liên hệ.
25. Định nghĩa opaque ID và export format/consumer import behavior; cần bảo toàn string, có thể chọn typed format hoặc hướng dẫn import đúng.
26. Không. CSV quoting có thể vẫn bị spreadsheet diễn giải công thức; phải có policy xuất text an toàn và công bố khi biến đổi dữ liệu.
27. Rate limit tạo jobs không quản trị jobs tồn tại/concurrent workers/storage/DB cost. Cần per-tenant quotas, scheduling fairness và resource caps.
28. Không mặc định. URL đã cấp có thể còn hoạt động; cần TTL đủ ngắn, revocation/storage policy hoặc API proxy nếu yêu cầu thu hồi tức thì.
29. Gây thundering herd, quota exhaustion và DB pressure. Dùng server hints, jitter/backoff, polling bounds, optional webhook/SSE.
30. `304` nghĩa representation chưa thay đổi theo validator; client cần state đã cache phù hợp hoặc policy ứng dụng để tái sử dụng, không suy terminal status.
31. Dedup theo `eventId` và kiểm job state/version; xử lý side effects idempotently.
32. Không. `GET job` vẫn có thể trả `200 + status:"failed"`. `503` áp cho request monitor không thể phục vụ, không thay business outcome.
33. Metadata hứa artifact còn hạn nhưng bytes đã mất; phải đồng bộ lifecycle policy hoặc báo artifact unavailable/corrupt rõ và khắc phục.
34. Không nên hứa chung; SLO cần scope theo dataset size, format, resource quota, queue wait, source availability và workload.
35. Khi size/time nhỏ, không cần durability/progress/retry dài hạn, client/infra hỗ trợ streaming và chi phí vận hành async lớn hơn lợi ích.
36. Mock/schema chỉ kiểm shape và statuses; cần test snapshot/rows/IDs/units, artifact digest/size, idempotency, auth, concurrency, resume và dữ liệu biến động.

</details>

## 37. Checklist rà soát hợp đồng API export trước release

1. **Business purpose:** export phục vụ đối soát, backup, báo cáo hay phân tích? Mức độ nhất quán được định nghĩa rõ?
2. **Resource modeling:** job/operation và artifact/download capability có tách vòng đời và IDs không?
3. **Submit method:** `POST` thực sự chỉ nhận việc và trả kết quả kịp thời, không giữ request vài chục phút?
4. **`202` semantics:** consumer hiểu accepted khác succeeded; `Location`/`statusUrl` có thể dùng được?
5. **Durability:** job + idempotency record + queue/outbox có recovery khi API process crash?
6. **Immutable spec:** request filter, columns, format, snapshot policy có được lưu cùng job và không đổi lặng lẽ?
7. **Request validation:** body size, filter range, timestamp bounds, allowed statuses/fields/formats được kiểm?
8. **Authorization submit:** principal/tenant/scope và field-level export permissions có nguồn đáng tin?
9. **Idempotency:** key scope/fingerprint/TTL/replay semantics xử lý concurrent requests và lost responses?
10. **Quota admission:** jobs/tenant, size/time cost, concurrency, storage/egress có limits và fairness?
11. **Job statuses:** queued/running/cancelling/succeeded/failed/cancelled/expired có transitions/terminal rules?
12. **Progress:** counters/units/totalAccuracy/phase/percent có nghĩa; unknown total dùng null thay vì đoán?
13. **Polling:** client có interval hints, backoff/jitter, max polls/deadline, recovery khi app restart?
14. **Conditional GET:** `ETag`/`304` và `Cache-Control` có phù hợp nhau và scope auth?
15. **Source consistency:** live/snapshot/watermark/materialized data được định nghĩa chính xác?
16. **Time boundary:** `createdFrom` inclusive, `createdBefore` exclusive và UTC/timezone semantics được nói rõ?
17. **Dataset correctness:** source versions, late events, deletes/tombstones, cross-service joins có được xử lý?
18. **Stable ordering:** keyset comparator, tie-breaker, nullable sort fields và scoped query có test?
19. **Worker claims:** lease/heartbeat/fencing, duplicate delivery và attempt object names tránh stale writes?
20. **Checkpoints:** stored progress tương ứng bytes/chunks đã bền, không mất/lặp rows sau restart?
21. **Cancellation:** request accepted khác terminal; race với completion và cleanup được test?
22. **Finalize:** chỉ `succeeded` khi object durable và manifest/size/digest đã verify?
23. **Partial failure:** một download timeout không làm job failed; corruption được báo/khắc phục đúng?
24. **Manifest:** artifact ID, bytes, rowCount, digest, format, schema version, snapshot scope và TTL rõ?
25. **Result availability:** job succeeded có download endpoint authorized, không lộ internal object key?
26. **Download mode:** API proxy hay presigned URL được chọn theo runtime/cost/revocation/UX?
27. **Signed URL:** TTL/method/object scope, logs/referrer redaction, source authorization và quyền thu hồi có policy?
28. **Cross-origin:** bearer token không bị forward sang storage, browser CORS/redirect phù hợp?
29. **HTTP bytes:** Content-Type/Disposition/Length/Encoding, `HEAD`/`Range`/`If-Range`/`206`/`416` nếu hứa?
30. **Resume:** client kiểm artifact ID/strong ETag, đúng offsets, không nối sai `200` vào file dở?
31. **Integrity:** SHA-256 theo đúng bytes selected representation; khi mismatch không import?
32. **CSV/NDJSON:** encoding, delimiters/quotes/newlines/nulls, numeric precision, IDs leading zeros, formula injection rõ?
33. **Privacy:** tenant/object/field-level auth ở submit, worker read, monitor và download; metadata không leak?
34. **Retention:** URL TTL, artifact expiry và job/audit retention khác nhau, lifecycle cleanup/reconciliation được giám sát?
35. **Error contract:** HTTP submit/monitor/download errors khác job terminal error, Problem Details code ổn định?
36. **Webhook/push:** nếu có events, signature/dedup/out-of-order/reconnect và GET status source of truth?
37. **Observability:** job states, progress age, queue wait, error codes, orphan objects, download outcomes và audit?
38. **SLO/limits:** submission latency, job completion by size/tier, download availability, storage/egress budgets?
39. **Tests:** provider CDC, concurrency, fault injection, snapshot completeness, checksum, range/resume, auth revocation?
40. **Compatibility:** job/format/status/error schema, SDK generator, unknown enum strategy và version migration được kiểm?
41. **Supportability:** job ID/request ID và error code giúp truy vết mà không lộ PII/secrets?
42. **Release decision:** có evidence xác nhận business dataset correctness, security và recovery hay chỉ nhìn HTTP 2xx?

## 38. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `202 Accepted`, `200/201/204/206/303`, `304`, `409/410/416`, Range/Content-Range, conditional requests, `Retry-After` và nguyên tắc an toàn/idempotency của methods.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): validators, private/no-store/no-cache, `Vary` và hành vi cache khi phản hồi chứa dữ liệu nhạy cảm.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error objects `application/problem+json`, `type`/`status`/`title` và extension codes.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` và `428 Precondition Required`.
- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): metadata gợi ý tên tệp khi download và yêu cầu an toàn với filenames.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288): mô tả liên kết HTTP theo quan hệ, hữu ích khi API trả monitor/download links.
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339): timestamps và offsets để biểu diễn các mốc created/started/completed/expires.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả request bodies, response statuses, schemas, binary content và security schemes.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): validation schemas và kiểu nullable/union trong OAS 3.1.
- [Chris Richardson — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): dual-write, durable event publication và yêu cầu consumer idempotency.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization, unrestricted resource consumption, unsafe API consumption và bảo mật dữ liệu.
- [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection): rủi ro text được xử lý như formula trong spreadsheet khi xuất CSV.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): resource authorization, secrets, input validation, error handling và logging.
- [CloudEvents Specification](https://github.com/cloudevents/spec): một cách biểu diễn event metadata nếu dùng push notifications; không bắt buộc mọi webhook export phải theo CloudEvents.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): đọc mở rộng về snapshots, concurrency, logs, durability, distributed failures và recovery.

**Điểm ghi nhớ:** Export dữ liệu dài không phải một `GET` chạy lâu hơn. Đó là **một giao thức có vòng đời**: `POST` tạo job bền và trả `202`, client theo dõi status/progress có ngữ nghĩa, worker tạo artifact theo scope và consistency được cam kết, `succeeded` chỉ khi file đã finalize và có manifest, sau đó client tải bytes theo quyền với cơ chế resume/integrity phù hợp. **Job success, file availability, quyền tải và một lần download thành công là bốn điều khác nhau.**

Một bản thiết kế đáng tin phải trả lời được khi **POST response mất, worker bị giao việc trùng, snapshot không nhất quán, user yêu cầu hủy đúng lúc file hoàn thành, presigned URL hết hạn, download bị cắt giữa chừng hoặc quyền tenant bị thu hồi**. Không nên che những tình huống đó dưới một `status:"done"` hay “HTTP 200/202 vẫn xanh”. Hãy giữ rõ state machines, idempotency, security, consistency, artifact integrity, retry/retention và observability trong hợp đồng, rồi xác minh bằng consumer/provider tests, fault injection và đối soát dữ liệu thực.
