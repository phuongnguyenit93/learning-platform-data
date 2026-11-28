# Công bố giới hạn, phân trang, retry, idempotency và khả năng tương thích

Một doanh nghiệp tích hợp API đơn hàng với hệ thống ERP. Trong môi trường thử nghiệm, họ đọc được `GET /orders` và tạo được đơn qua `POST /orders`. Đặc tả có đủ schema JSON nên nhóm phát triển tin rằng tích hợp đã hoàn tất. Nhưng khi vận hành thật, những sự cố sau lần lượt xuất hiện:

- Một tác vụ đồng bộ bỏ sót đơn vì tài liệu không cho biết **thứ tự phân trang và hiệu lực cursor**.
- Đối tác thấy `429` rồi retry ngay, tạo thêm tải khi quota đã hết.
- Request tạo thanh toán timeout sau khi server đã commit, client gửi request mới và có nguy cơ **ghi nhận hai giao dịch**.
- API thay đổi trường tiền hoặc giá trị enum nhưng không thông báo trước, khiến ứng dụng cũ **vẫn parse được JSON nhưng hiểu sai**.
- Giới hạn body tại gateway là 64 KiB, trong khi trang tài liệu ghi 128 KiB.

Vấn đề ở đây không phải thiếu ví dụ payload mà là **thiếu hợp đồng vận hành và phục hồi**. Một API được tài liệu hóa tốt phải trả lời: *gọi được bao nhiêu, một yêu cầu có thể lớn tới đâu, đi hết dữ liệu như thế nào, khi nào nên retry, làm sao tránh hiệu ứng trùng và cần chuẩn bị gì khi hợp đồng thay đổi?*

Bài này thuộc chương **Đặc tả và tài liệu phục vụ tích hợp** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu module là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ HTTP request-response và định dạng dữ liệu tới lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Chúng ta tập trung vào việc **công bố** năm nhóm quy tắc quan trọng — giới hạn, phân trang, retry, idempotency và tương thích — để người gọi có thể lập trình đúng và kiểm thử được.

**Các endpoint, giá trị quota, TTL và mã lỗi ứng dụng trong bài đều là chính sách minh họa của một API giả định**, không phải giới hạn bắt buộc trong HTTP. Trước khi phát hành thực tế, cần hiệu chỉnh dựa trên SLO, năng lực hệ thống, quyền riêng tư và cam kết với người tích hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **OpenAPI/reference**, **hướng dẫn developer** và **chính sách vận hành/vòng đời**; biết thông tin nào phải xuất hiện ở đâu.
- Viết bảng giới hạn với **đơn vị, phạm vi, default/max, cách tính quota và phản hồi khi vượt ngưỡng**.
- Công bố **offset/cursor pagination**, thứ tự ổn định, tính nhất quán và vòng đời cursor.
- Mô tả **retry policy** theo HTTP status, loại thao tác, `Retry-After`, backoff, jitter và deadline.
- Công bố **Idempotency-Key**: scope, fingerprint, replay, conflict, in-progress, TTL và đường đối soát.
- Viết chính sách **compatibility/versioning/deprecation** có thể áp dụng cho client cũ.
- Liên kết lời hứa trong tài liệu với **contract tests, ví dụ HTTP, telemetry và quy trình release**.

## 2. Tài liệu API không chỉ là danh sách request/response

Mô tả đơn giản:

```http
GET /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"ord_2048"}]}
```

Response này chưa đủ cho một consumer production. Họ còn cần:

| Câu hỏi của client | Điều hợp đồng phải công bố |
|---|---|
| Một lần GET được lấy bao nhiêu đơn? | `limit` default/max và response-size limit |
| Có thứ tự bảo đảm không? | Sort, tie-breaker, NULL ordering |
| Có còn dữ liệu không? | `nextCursor`, `hasNextPage` hoặc next link |
| Cursor có thể lưu bao lâu? | Scope, expiry và error code |
| Khi có dữ liệu mới giữa hai trang? | Snapshot/keyset semantics, giới hạn bảo đảm |
| Gặp `429` có được gọi lại ngay không? | Quota, `Retry-After` và retry strategy |
| Timeout POST nghĩa là không tạo đơn? | Không chắc; cần idempotency/status lookup |
| Tạo lại cùng request có bị xử lý hai lần? | Idempotency key và business uniqueness |
| API thêm enum mới có an toàn không? | Compatibility policy và consumer fallback |
| Khi nào bản v1 bị ngừng? | Deprecation/sunset, migration guide |

**Tài liệu là lời hứa có thể quan sát được**, không phải ảnh chụp implementation. Nếu handler xử lý `limit=100` mà gateway chặn ở 50, tài liệu vẫn sai.

## 3. Ba tầng tài liệu bổ trợ

```mermaid
flowchart TD
  A["Hợp đồng tích hợp"] --> B["Đặc tả máy đọc được<br/>OpenAPI / JSON Schema"]
  A --> C["Developer guide<br/>quickstart / recipes / failure modes"]
  A --> D["Chính sách vòng đời<br/>limits / versions / changelog / support"]
  B --> E["Validator, codegen, reference"]
  C --> F["Luồng tích hợp và recovery"]
  D --> G["Quy trình vận hành/migration"]
  E --> H["Contract tests"]
  F --> H
  G --> H
```

**Đặc tả** diễn đạt paths, methods, parameters, schemas, status và headers. **Developer guide** hướng dẫn chuỗi tương tác và điều kiện xử lý lỗi. **Chính sách vận hành** công bố quota, timeout, lịch hỗ trợ phiên bản, SLO và những ngoại lệ đã thỏa thuận.

Không nên chỉ lưu chính sách retry trong mã SDK hoặc email trao đổi với một khách hàng. Nên có **nguồn chính thức, version, owner, ngày cập nhật và tests tương ứng**.

## 4. Hệ thống minh họa: Orders API v1

Các endpoint xuyên suốt bài:

| Operation | Endpoint | Đặc tính |
|---|---|---|
| Liệt kê đơn | `GET /v1/orders` | Cursor pagination, theo quyền tenant |
| Đọc đơn | `GET /v1/orders/{orderId}` | Có thể có ETag |
| Tạo đơn | `POST /v1/orders` | Có side effect, hỗ trợ Idempotency-Key |
| Xem operation | `GET /v1/operations/{operationId}` | Đối soát kết quả chưa chắc chắn |
| Tạo export job | `POST /v1/order-export-jobs` | Công việc dài, async |
| Xem export job | `GET /v1/order-export-jobs/{jobId}` | Poll status và artifact |

Thông tin chung (ví dụ):

```text
Base URL: https://api.example.test
Authentication: OAuth 2.0 Bearer token
Representation: JSON UTF-8
Timestamps: RFC 3339 with explicit UTC offset
Authorization: per-tenant + per-resource + per-field
Errors: application/problem+json with stable machine code
```

Thông tin sản phẩm có thể ghi rõ sandbox vs production credentials, scopes và environment. Không công bố internal database host, token thật hoặc khóa ký webhook.

## 5. “Giới hạn API” gồm nhiều ranh giới

| Nhóm | Ví dụ chính sách | Scope/đơn vị |
|---|---|---|
| HTTP rate | 120 requests/phút | Mỗi client application và tenant |
| Business actions | 100 tạo đơn/phút | Tổng các phiên bản trong một tenant |
| Work cost | 1.000 work units/phút | Theo cost ước lượng |
| Concurrency | 8 requests đang xử lý | Theo tenant/client, có global cap |
| Page size | `limit` 1–100 | Một lần đọc collection |
| Batch size | 50 IDs | Một request batch |
| Request body | Tối đa 128 KiB | Bytes theo chính sách gateway |
| Response body | Tối đa 2 MiB | Sau field selection/expand |
| Query complexity | Tối đa 2 expansions | Theo query |
| Request deadline | 5 giây | Một synchronous operation |
| Idempotency retention | Tối thiểu 24 giờ | Theo key/operation scope |
| Async jobs | Tối đa 2 jobs đang chạy | Per tenant |
| Job artifact retention | 48 giờ sau khi hoàn tất | Theo job result |

**Bảng chỉ để minh họa.** Provider phải định nghĩa các con số có ổn định hay thay đổi theo gói dịch vụ, có default hay tùy endpoint, tính trên cửa sổ thời gian nào và cách người dùng kiểm tra được.

### Một con số “100” không đủ

Nếu tài liệu nói “100 requests/minute”, vẫn thiếu:

- 100 được tính theo **user, token, client ID hay tenant**?
- Window là fixed, rolling hay token bucket?
- Có burst capacity riêng không?
- Request lỗi, retries và pagination calls có tính quota không?
- `/v1` và `/v2` dùng chung quota không?
- Batch chứa 50 items tính 1 request hay 50 work units?
- Có thay đổi động khi quá tải không?

Đây là **những thành phần của hợp đồng**, không chỉ chi tiết nội bộ.

## 6. Giới hạn từng request khác quota theo thời gian

Giả sử `limit` tối đa là 100:

```http
GET /v1/orders?limit=500 HTTP/1.1
```

`limit=500` **sai về ràng buộc của request**. Đợi một phút không làm nó hợp lệ. Ngược lại `limit=50` có thể hợp lệ nhưng bị từ chối vì đã dùng hết quota.

| Tình huống | Phản hồi ví dụ | Hành động đúng |
|---|---|---|
| Page size vượt max | `422 PAGE_SIZE_LIMIT_EXCEEDED` | Giảm `limit` |
| JSON body vượt 128 KiB | `413 REQUEST_TOO_LARGE` | Giảm/chia request |
| URI quá dài | `414 URI_TOO_LONG` | Thiết kế query/endpoint khác |
| Filter/expand quá phức tạp | `422 QUERY_COMPLEXITY_LIMIT` | Đơn giản query |
| Hết quota caller | `429 REQUEST_RATE_LIMITED` | Backoff, `Retry-After` |
| Hết slot job | `429 JOB_CONCURRENCY_LIMIT` | Poll job và chờ |
| Hết capacity hệ thống | `503 SERVICE_OVERLOADED` | Fail fast/retry có giới hạn |

**HTTP không quy định mọi giới hạn nghiệp vụ phải dùng đúng một status duy nhất.** Điều cần công bố ổn định là **mã HTTP + machine code + lý do + hành động khắc phục**.

### Giới hạn hard, cost, runtime cùng cần thiết

Một request có 50 ID nhưng mỗi ID đòi expand hàng nghìn dòng vẫn có thể quá đắt. Ngoài hard limit số items, hệ thống còn cần weighted cost, output bytes, concurrent operations, deadlines và backpressure.

## 7. Bảng giới hạn công khai dùng được

| Nhóm endpoint | Chính sách ví dụ | Lỗi | Ghi chú |
|---|---|---|---|
| `GET /v1/orders` | `limit` default 20/max 100 | `422 PAGE_SIZE_LIMIT_EXCEEDED` | Cursor scope theo filter/sort |
| `POST /v1/orders` | 100 tạo đơn/phút/tenant | `429 ORDER_WRITE_QUOTA` | Retry phải có cùng key |
| GET resources | 120 reads/phút/client-tenant | `429 REQUEST_RATE_LIMITED` | Các API versions chia sẻ budget |
| Query expands | Max 2 relations/request | `422 QUERY_COMPLEXITY_LIMIT` | Giới hạn nested data riêng |
| Request body | 128 KiB | `413 REQUEST_TOO_LARGE` | Không phải 128.000 ký tự JSON |
| Export jobs | 2 jobs đồng thời/tenant | `429 JOB_CONCURRENCY_LIMIT` | Status endpoint vẫn hoạt động |
| Quá tải chung | Theo capacity | `503 SERVICE_OVERLOADED` | Có thể có Retry-After |

Bảng nên nêu **khi chính sách theo tier/plan**, cách xin quota hợp pháp và thông báo trước khi thay giới hạn đã cam kết. Không phải công bố server pool size hoặc chi tiết bí mật hạ tầng.

## 8. 429 và Retry-After: ví dụ có thể triển khai

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/request-rate-limited",
  "title":"Too many requests",
  "status":429,
  "code":"REQUEST_RATE_LIMITED"
}
```

Tài liệu phải giải thích:

- `429` nói về **quota theo một scope đã công bố**, không đồng nghĩa JSON sai.
- `Retry-After: 30` cho biết khoảng chờ khoảng **30 giây** trước khi thử lại.
- Header có thể dùng **delta-seconds** hoặc một **HTTP-date**.
- Chờ không bảo đảm lần sau thành công.
- Nếu deadline request đang mở chỉ còn 2 giây, **không retry ngay để kịp deadline**.
- Khi nhiều client bị 429, áp dụng jitter/fairness để không cùng tỉnh dậy một lúc.
- Nếu header thiếu, dùng backoff fallback theo chính sách, không retry nóng.

Ví dụ HTTP-date:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Sat, 28 Nov 2026 08:00:00 GMT
```

Đó là **thời điểm tuyệt đối**, không phải số giây. Khi parse cần dùng HTTP-date và tính đến lệch đồng hồ.

### Các header quota khác

Có các quy ước `RateLimit-*` và `X-RateLimit-*` ở nhiều API, nhưng **tên/đơn vị không thống nhất tự động cho mọi hệ thống**. Nếu API phát các header này, cần công bố từng header, scope quota, reset semantics, điều gì xảy ra khi nhiều giới hạn cùng áp dụng và thứ tự xử lý khi `Retry-After` cùng xuất hiện. Một giá trị `remaining` chỉ là thông tin, **không phải token giữ trước capacity**.

## 9. Quota theo số request và chi phí thực

Ví dụ tính weighted work cost:

```text
Cost fixed cho request = 1
Mỗi order read đơn giản = 1
Mỗi order có expand     = 5

Batch 40 expanded orders:
  1 + 40 × 5 = 201 work units
```

Nếu request cap là 200 work units, batch bị từ chối dù chỉ là **một HTTP POST**. Tài liệu có thể cung cấp cost dimensions và ví dụ mà không cần tiết lộ mọi trọng số nội bộ. Client vẫn phải biết cách giảm work: bỏ expands, giảm batch size, chia thành jobs hoặc thay query.

### Fairness và bảo mật

Một caller không được tạo thêm quota bằng cách đổi API version hoặc đổi key. Rate/weighted quota nên gắn với actor/tenant đã xác thực; authorization tài nguyên vẫn thực hiện độc lập. Error response không được tiết lộ tài nguyên hoặc trạng thái quota của tenant khác.

## 10. Tại sao pagination contract quan trọng?

Một collection có thể chứa hàng triệu đơn. Trả tất cả trong một response gây rủi ro bandwidth, timeout, memory và DB saturation. Nhưng chỉ thêm `limit` chưa đủ.

Tài liệu phải trả lời:

1. Offset/page-number hay cursor/keyset?
2. `limit` mặc định/tối đa?
3. **Thứ tự ổn định** là gì, có tie-breaker không?
4. `nextCursor` hoặc `hasNextPage` được đọc ra sao?
5. Scope của cursor gồm filter/sort/tenant/quyền nào?
6. Cursor hết hạn khi nào và lỗi ra sao?
7. Khi dữ liệu thêm/xóa giữa pages, bảo đảm gì?
8. Có `totalCount` chính xác hay ước lượng?
9. Cursor có thể làm checkpoint đồng bộ dài hạn không?
10. Client xử lý lỗi mạng hoặc duplicate giữa pages thế nào?

**Không được hứa snapshot toàn collection** nếu hệ thống chỉ cung cấp pagination trên dữ liệu đang thay đổi.

## 11. Offset pagination: mẫu và giới hạn

```http
GET /v1/orders?page=3&pageSize=20 HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "items":[{"id":"ord_041"},{"id":"ord_042"}],
  "page":3,
  "pageSize":20,
  "hasNextPage":true
}
```

Tài liệu cần nói `page` bắt đầu từ 0 hay 1, sort mặc định, cách tính totalCount và giới hạn offset lớn.

**Rủi ro dữ liệu thay đổi:** nếu sắp xếp `createdAt DESC`, sau khi client đọc trang đầu một đơn mới xuất hiện ở đầu danh sách. Offset của trang tiếp theo dịch chuyển, làm một item có thể được đọc lại hoặc một item có thể bị bỏ sót. Muốn snapshot phải có cơ chế riêng.

## 12. Cursor pagination: ví dụ đầy đủ

```http
GET /v1/orders?limit=3&status=confirmed HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items":[
    {"id":"ord_2048","status":"confirmed","createdAt":"2026-11-27T08:00:00Z"},
    {"id":"ord_2047","status":"confirmed","createdAt":"2026-11-27T07:55:00Z"},
    {"id":"ord_2046","status":"confirmed","createdAt":"2026-11-27T07:50:00Z"}
  ],
  "pageInfo":{
    "limit":3,
    "nextCursor":"opaque_cursor_v1_abcd",
    "hasNextPage":true
  }
}
```

Trang tiếp:

```http
GET /v1/orders?limit=3&status=confirmed&cursor=opaque_cursor_v1_abcd HTTP/1.1
Authorization: Bearer <access-token>
```

**Cursor là opaque token**: client lưu/gửi lại nguyên văn, không tự giải mã, chỉnh sửa hoặc dùng như resource ID. Một hợp đồng có thể công bố:

| Thuộc tính | Ví dụ |
|---|---|
| Page size | Integer 1–100, default 20 |
| Sort | `createdAt DESC, id DESC` |
| Page end | `nextCursor: null` |
| Cursor scope | Tenant, filter, sort và authorization context |
| Lifetime | 24 giờ trong ví dụ |
| Invalid cursor | `400 INVALID_CURSOR` |
| Expired cursor | `410 CURSOR_EXPIRED` |
| Dataset changes | Keyset traversal, **không hứa snapshot nếu không có** |

`410` cho cursor hết hạn là **quy ước ví dụ**, không phải mã HTTP bắt buộc của mọi cursor API.

## 13. Stable ordering và tie-breaker

Hai đơn có thể có cùng `createdAt`; sort chỉ theo timestamp khiến ranh giới trang bất định. Hợp đồng nên định nghĩa:

```text
ORDER BY createdAt DESC, id DESC
```

SQL keyset minh họa:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND status = :status
  AND (
    created_at < :cursor_created_at
    OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

Đây là SQL minh họa, không phải mẫu portable cho mọi database/collation/null ordering. Cursor phải gắn với scope và được xác minh (hoặc lưu server-side); không cho caller sửa tenant hoặc filter tùy ý.

**Kết luận phần phân trang:** thứ tự, scope, expiry và mức nhất quán phải được công bố cùng schema `nextCursor`, không đặt mặc định trong code rồi để consumer đoán.

## 14. Filter, sort, quyền và cursor phải đi cùng nhau

Giả sử client lấy cursor với `status=confirmed`, rồi dùng nó cho `status=shipped`. API không được âm thầm đổi nghĩa cursor:

```http
GET /v1/orders?limit=20&status=shipped&cursor=cursor_for_confirmed HTTP/1.1
Authorization: Bearer <access-token>
```

Phản hồi ví dụ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/invalid-cursor",
  "title":"Invalid cursor for this query",
  "status":400,
  "code":"INVALID_CURSOR"
}
```

Cursor nên ràng buộc **tenant, filter, sort, thời điểm cấp và ngữ cảnh phân quyền**. Nếu quyền caller bị thu hồi giữa hai trang, server phải kiểm tra lại authorization, không coi cursor cũ là bằng chứng cấp quyền.

### Cursor hết hạn: tài liệu cần có recovery path

- Retry lại cùng cursor nếu lỗi mạng tạm và token **vẫn còn hạn**.
- Khi `CURSOR_EXPIRED`, **không chỉnh sửa timestamp, ID hay signature của cursor**.
- Với UI thông thường, khởi động traversal mới; có thể dedupe resource IDs phía client.
- Với đồng bộ dữ liệu lớn cần resume đáng tin, xem xét **change feed/since token**, checkpoint và retention độc lập thay vì dùng cursor list vô thời hạn.
- Nếu cần snapshot cố định, API phải công bố snapshot token, tính nhất quán và thời gian giữ snapshot.

**Keyset pagination giúp giảm một số sai lệch so với offset, nhưng không tự tạo snapshot toàn collection.** Item bị xóa hoặc đổi filter giữa pages vẫn có thể ảnh hưởng kết quả.

## 15. Total count và metadata trang phải đúng nghĩa

Nếu API trả `totalCount`, cần định nghĩa:

| Thuộc tính | Câu hỏi |
|---|---|
| Exact/estimated | Số lượng chính xác hay ước lượng? |
| Authorization scope | Count đã áp tenant/resource permissions chưa? |
| Thời điểm | Count thuộc thời điểm nào, có thay giữa pages không? |
| Cost | Có trả count với mọi filter hay chỉ query rẻ? |
| End-of-list | `nextCursor = null` hay `hasNextPage=false` mới là dấu kết thúc? |

Với collection lớn, exact count có thể gây DB scan rất đắt. Hệ thống có thể chỉ trả `hasNextPage`, hoặc count ước lượng có gắn metadata. **Không được trả count về resource ngoài quyền** hoặc cho client suy sự tồn tại của dữ liệu tenant khác.

### Ví dụ client đi theo cursor

```typescript
type Page = {
  items: Array<{ id: string; status: string }>;
  pageInfo: { nextCursor: string | null; hasNextPage: boolean };
};

// Pseudocode: apiListOrders chịu auth, deadline và retry GET theo policy.
async function synchronizeOrders(): Promise<void> {
  let cursor: string | null = null;
  const seen = new Set<string>();

  do {
    const page: Page = await apiListOrders({
      limit: 50,
      status: "confirmed",
      cursor
    });

    for (const order of page.items) {
      if (!seen.has(order.id)) {
        seen.add(order.id);
        await processOrderIdempotently(order);
      }
    }
    cursor = page.pageInfo.nextCursor;
  } while (cursor !== null);
}
```

Ví dụ xử lý từng item, không gom hàng triệu bản ghi trong RAM. `seen` chỉ dedupe cục bộ trong phiên chạy, **không bảo đảm đồng bộ chính xác khi dữ liệu cập nhật đồng thời**. Dữ liệu quan trọng cần persisted checkpoint và change-feed/snapshot contract.

## 16. Retry cần được tài liệu hóa theo thao tác

Một trang policy chỉ ghi “retry failed requests” là không đủ. Để retry an toàn cần ba điều kiện:

1. Lỗi có khả năng **tạm thời**.
2. Operation **an toàn khi replay**, theo HTTP semantics hoặc một hợp đồng idempotency riêng.
3. Còn **deadline, retry budget, quota và downstream capacity**.

`GET` đọc đơn và `POST` thu tiền không nên chia sẻ một vòng retry mặc định. Timeout **không chứng minh** server chưa thực hiện side effect.

### Ma trận theo lỗi và hành động

| Quan sát | Retry? | Điều kiện |
|---|---|---|
| GET mất kết nối tạm | Có thể | Còn budget/deadline |
| `502 Bad Gateway` | Có thể | Lỗi transient và thao tác an toàn |
| `503 Service Unavailable` | Có thể | Tôn trọng `Retry-After`/load shedding |
| `504 Gateway Timeout` | Cẩn trọng | Write outcome có thể đã commit |
| `429 Too Many Requests` | Không retry ngay | Chờ quota/`Retry-After` |
| `408 Request Timeout` | Theo contract | Không suy từ status rằng chưa có effect |
| `500 Internal Server Error` | Không mặc định retry mọi 500 | Có thể là bug ổn định |
| `400/422` validation | Không | Sửa request |
| `401 Unauthorized` | Không retry nguyên request mù quáng | Xử lý token/auth |
| `403 Forbidden` | Không | Thiếu quyền |
| `404 Not Found` | Thường không | Trừ eventual-consistency polling công bố |
| `409 Conflict` | Tùy `code` | `IN_PROGRESS` khác business conflict |
| `412 Precondition Failed` | Không replay write cũ | Đọc resource mới, xây request khác |
| DNS/TLS/certificate error | Thường không retry nóng | Có thể là cấu hình hỏng |
| POST timeout sau khi gửi body | **UNKNOWN** | Cần key/đối soát |

Bảng là **gợi ý**, không phải cách HTTP tự quyết định an toàn cho từng nghiệp vụ. Hãy công bố mã lỗi máy đọc được khi `409` có nhiều nghĩa.

## 17. Retry owner: tránh khuếch đại lưu lượng qua nhiều tầng

Một operation đi qua client → gateway → service → downstream. Nếu ba tầng đầu đều cho **3 attempts**, cận trên những attempts tới tầng cuối trong mô hình lồng có thể là:

```text
3 × 3 × 3 = 27 attempts
```

Dù mỗi tầng nghĩ “tôi chỉ retry hai lần sau lần đầu”, downstream đang lỗi có thể bị nhân tải rất lớn. API provider nên phối hợp retry policy nội bộ và công bố rõ **phần nào do caller tự retry**.

Một ví dụ:

```text
Read GET:
  Client owns retries, total 3 attempts including first
  Total deadline 2 seconds
  Exponential backoff with jitter
  Honor Retry-After
  Do not retry when caller cancels or deadline is insufficient

Write POST:
  Retries only under documented idempotency contract
  Same logical key/body/operation identity on retry

Gateway/SDK:
  No independent nested retries unless sharing total budget
```

**Retry budget giới hạn tổng attempts; jitter chỉ phân tán thời điểm.** Không nên dựa vào jitter để giải quyết số attempts nhân cấp số nhân.

## 18. Exponential backoff, full jitter và deadline

Một công thức minh họa:

\[
d_n=\min(d_{\mathrm{max}},d_{\mathrm{base}}\cdot 2^{n-1})
\]

Với full jitter:

\[
d_n^{\mathrm{jitter}}\sim\operatorname{Uniform}(0,d_n)
\]

`n` là **thứ tự lần retry**, bắt đầu từ 1, không tính attempt đầu. Ví dụ `base=100 ms`, `cap=1.000 ms`:

| Retry số | Trần delay | Delay có jitter |
|---|---:|---|
| 1 | 100 ms | Ngẫu nhiên 0–100 ms |
| 2 | 200 ms | Ngẫu nhiên 0–200 ms |
| 3 | 400 ms | Ngẫu nhiên 0–400 ms |
| 4 | 800 ms | Ngẫu nhiên 0–800 ms |

Nếu server yêu cầu `Retry-After: 30`, client **không thêm jitter có thể làm thời gian chờ ngắn hơn 30 giây**. Nếu deadline chỉ còn 2 giây, dừng operation hoặc lên lịch retry nền (nếu use case cho phép).

### Per-attempt timeout khác total deadline

Ví dụ:

```text
Total operation deadline: 2.0s
Attempt 1 timeout:        0.6s
Backoff:                  0.1s
Attempt 2 timeout:        0.6s
Backoff:                  0.2s
Remaining time:           0.5s
```

Client không phải dùng hết attempts khi còn quá ít thời gian cho lần tiếp theo. Cần truyền **remaining deadline** và cancellation xuống các dịch vụ phù hợp, vì request đã bị caller bỏ cuộc vẫn có thể đang chiếm DB connection.

## 19. TypeScript: retry GET minh họa

```typescript
type Policy = {
  maxAttempts: number;       // Bao gồm attempt đầu.
  totalDeadlineMs: number;
  baseDelayMs: number;
  maxDelayMs: number;
};

function jitter(attempt: number, base: number, cap: number): number {
  const ceiling = Math.min(cap, base * Math.pow(2, attempt - 1));
  return Math.floor(Math.random() * ceiling);
}

async function fetchReadOnlyWithRetry(
  url: string,
  headers: HeadersInit,
  policy: Policy
): Promise<Response> {
  const deadline = performance.now() + policy.totalDeadlineMs;
  let lastError: unknown;

  for (let attempt = 1; attempt <= policy.maxAttempts; attempt++) {
    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), remaining);

    try {
      const response = await fetch(url, {
        method: "GET", headers, signal: controller.signal
      });
      clearTimeout(timer);

      if (![502, 503, 504].includes(response.status)) return response;
      lastError = new Error("Transient upstream error");
      await response.body?.cancel();
    } catch (err) {
      clearTimeout(timer);
      lastError = err;
      // Production phải phân loại TLS/DNS và caller cancellation.
    }

    if (attempt === policy.maxAttempts) break;

    const delay = jitter(
      attempt, policy.baseDelayMs, policy.maxDelayMs
    );
    if (delay + 50 >= deadline - performance.now()) break;
    await new Promise<void>(resolve => setTimeout(resolve, delay));
  }

  throw lastError ?? new Error("Deadline or retry budget exhausted");
}
```

**Đây là pseudocode minh họa**, chưa hỗ trợ đầy đủ `429`, `Retry-After`, per-attempt timeout riêng, cancellation của caller khi đang delay, phân loại network errors, circuit breaker, body reuse hoặc retry token budget toàn service. Không copy nguyên vào production và **không áp dụng cho POST có side effect** nếu thiếu idempotency.

Một tài liệu SDK tốt nên có **mẫu code đã được kiểm thử** cho runtime thực tế, cùng lưu ý giới hạn của mẫu đó.

## 20. Timeout sau khi commit: trạng thái phải được coi là chưa chắc chắn

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as Database
  C->>A: POST /orders + Idempotency-Key K
  A->>D: Commit order
  D-->>A: Commit success
  A--xC: Response 201 bị mất
  Note over C: Timeout = UNKNOWN outcome
  C->>A: Retry same K hoặc GET status
  A-->>C: Trả kết quả đã lưu; không tạo đơn thứ hai
```

Nếu tài liệu chỉ dặn “retry POST khi timeout” thì vẫn thiếu điều quan trọng nhất: **có thể server đã xử lý rồi**. Cần công bố một hoặc nhiều con đường:

- Retry **cùng Idempotency-Key** theo contract.
- GET trạng thái operation bằng ID đã biết.
- Tra cứu business resource bằng key ổn định.
- Đối soát với external provider khi kết quả ngoài hệ thống chưa rõ.

Không thể khẳng định **timeout = FAILED** khi chưa có bằng chứng.

## 21. Idempotency-Key: những thuộc tính phải công bố

Idempotency ở API giúp **gửi lại cùng một logical operation mà không tạo thêm hiệu ứng trái ý định**, trong phạm vi hợp đồng đã nêu.

| Thuộc tính | Contract ví dụ |
|---|---|
| Endpoints | `POST /v1/orders` và `POST /v1/payments` |
| Header | `Idempotency-Key` |
| Bắt buộc? | Có, cho các endpoint ví dụ |
| Ai tạo? | Caller tạo key đủ entropy, không chứa PII |
| Scope | `tenant + client + operation/endpoint + key` |
| Giữ key khi retry | **Bắt buộc giữ nguyên** cho cùng logical operation |
| Request fingerprint | So method, target operation và request semantics |
| Cùng key/cùng logical request | Replay kết quả hoặc trả status cùng operation |
| Cùng key/khác payload | Từ chối với machine code rõ |
| Request đầu chưa xong | `IN_PROGRESS`/status URL hoặc response policy riêng |
| Retention | Tối thiểu 24 giờ trong ví dụ |
| Hết retention | Không bảo đảm request-level replay |
| Quyền | Recheck actor/tenant khi trả kết quả cũ |
| Xuyên API versions | Không mặc định cùng key đủ chống double effect |
| Outcome chưa chắc chắn | Status lookup/reconciliation |

**`Idempotency-Key` không phải quyền truy cập**, và không thay thế business uniqueness. Với domain thanh toán, cần transaction identity và đối soát riêng.

## 22. Ví dụ cùng request và cùng key qua retry

Lần đầu:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-order-cart-71-intent-1

{
  "cartId":"cart_71",
  "deliveryOption":"standard"
}
```

Kết quả đã được ghi:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

Nếu response mất, client retry **cùng key, body semantics và endpoint**. Trong hợp đồng ví dụ, server có thể **replay 201** và response tương tự; một sản phẩm khác có thể chọn `200` hoặc `202` + operation status. **HTTP không tự áp đặt response replay**: provider phải công bố chính xác.

### Không phát key mới mỗi lần thử

Key phải được tạo **một lần cho một ý định nghiệp vụ**, không phải mỗi HTTP attempt. Nếu client sinh key mới sau timeout, server có thể coi đó là một operation mới và tạo đơn/thanh toán trùng.

## 23. Cùng key nhưng payload khác: conflict phải có machine code

Request sau giữ key cũ nhưng đổi `deliveryOption` sang express:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-cart-71-intent-1
Content-Type: application/json

{"cartId":"cart_71","deliveryOption":"express"}
```

Trong ví dụ, server trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/idempotency-key-reused",
  "title":"Idempotency key already belongs to another request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST"
}
```

Đây là **chính sách mẫu**, không phải HTTP bắt buộc trả 409. Quan trọng:

- Không ghi đè fingerprint trước đó.
- Không coi request khác như replay hợp lệ.
- Không lộ request body/PII của caller khác.
- Fingerprint phải phản ánh **semantics** cần phân biệt; không chỉ so raw JSON bytes nếu whitespace/key order không quan trọng.
- Tài liệu phải giải thích cách xử lý conflict: **dừng, kiểm tra application logic**, không retry nóng.

## 24. In-progress và hai requests đồng thời

Khi hai request cùng key vào hai API instances:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API instance 1
  participant B as API instance 2
  participant S as Shared idempotency store
  C->>A: POST key K
  C->>B: POST key K (retry)
  A->>S: Atomic claim key K
  S-->>A: Acquired
  B->>S: Atomic claim key K
  S-->>B: Already IN_PROGRESS
  B-->>C: In-progress response / status URL
  A->>A: Commit business effect once
  A->>S: Save result
  A-->>C: Final result (có thể mất)
```

Một API có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://api.example.test/problems/operation-in-progress",
  "title":"Operation is still in progress",
  "status":409,
  "code":"IDEMPOTENT_OPERATION_IN_PROGRESS",
  "operationId":"op_2048"
}
```

Hoặc có thể trả `202 Accepted` + status URI; lựa chọn phụ thuộc contract. Nếu chỉ check tồn tại rồi thực thi trước khi lưu key, **hai instances có thể cùng tạo effect**. Cần atomic claim/unique constraint và transaction boundary thích hợp.

**Không retry mọi 409**: `ORDER_NOT_CANCELLABLE` là business conflict, không giống `IDEMPOTENT_OPERATION_IN_PROGRESS`.

## 25. Retention và hết hạn Idempotency-Key

Giả sử API lưu request-level idempotency **tối thiểu 24 giờ**. Sau ba ngày, việc retry cùng key có thể không còn được replay. Tài liệu cần nói:

- TTL tính từ lúc **nhận key/claim**, lúc hoàn thành, hay từ thời điểm nào?
- Bảo đảm tối thiểu hay khoảng hết hạn chính xác?
- Sau TTL, key có được coi là mới không?
- Có status/resource lookup nào để đối soát operation cũ?
- Business uniqueness còn bảo vệ effect xuyên thời gian không?
- External provider có idempotency/reconciliation scope khác API không?

**Đừng chỉ nói “24h retention” mà không giải thích hậu quả với client retry sau 24h.** Trong domain tài chính, business dedupe và ledger invariant cần tồn tại độc lập với cache idempotency request.

## 26. Business identity khác Idempotency-Key

| Định danh | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| `Idempotency-Key` | Đây có phải retry của cùng một request intent? | `k_checkout_2048` |
| `orderId` | Tài nguyên đơn nào? | `ord_2048` |
| `paymentIntentId` | Ý định thu tiền nào? | `pi_2048` |
| `captureOperationId` | Lần capture nghiệp vụ hợp lệ nào? | `cap_2048_1` |
| `requestId` | HTTP attempt nào dùng để trace? | `req_921` |
| `eventId` | Event occurrence nào? | `evt_71` |

Hai Idempotency-Keys khác nhau vẫn có thể cùng nhắm một payment capture; chỉ request-level dedupe là chưa đủ. Domain phải có **unique business operation constraint** phù hợp và reconciliation.

Nếu domain hỗ trợ nhiều partial captures, không được đặt uniqueness theo paymentIntent một cách quá đơn giản; cần phân biệt mỗi capture operation hợp lệ.

## 27. Kết quả chưa chắc chắn: công bố state cho đối soát

| Outcome | Ý nghĩa | Client action |
|---|---|---|
| `SUCCEEDED` | Hiệu ứng đã hoàn tất theo contract | Không tạo operation khác |
| `FAILED` | Đã biết không thể/không được thực hiện | Xử lý mã lỗi |
| `IN_PROGRESS` | Đang thực hiện | Poll/chờ, không gửi intent mới |
| `UNKNOWN` | Chưa rõ effect ngoài đã commit chưa | Reconcile, không retry mù |
| `NOT_ATTEMPTED` | Chắc chắn chưa bắt đầu | Submit theo policy |

Một API không nhất thiết expose đủ mọi state, nhưng **phải có đường recovery cho trạng thái không chắc chắn** khi có external side effects. Không được để client tự kết luận “không thấy 2xx = FAILED”.

## 28. Async jobs và webhook: tài liệu retry còn rộng hơn HTTP

Một export job lớn có thể được tạo:

```http
POST /v1/order-export-jobs HTTP/1.1
Idempotency-Key: export-orders-2026-11-a
Authorization: Bearer <access-token>
Content-Type: application/json

{"from":"2026-11-01","to":"2026-12-01","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/order-export-jobs/job_71
Content-Type: application/json

{"id":"job_71","status":"queued"}
```

Tài liệu cần phân biệt:

- `202 Accepted`: request đã được nhận xử lý; **chưa chứng minh job completed**.
- `GET /jobs/{id}`: trạng thái queued/running/completed/failed/cancelled.
- Poll interval, `Retry-After`, quota và resource retention.
- Cancel có chấm dứt việc đã commit không? Thường không hoàn tác.
- Retry create job có tạo job thứ hai không? Cần idempotency.
- Webhook completion event: event ID giữ ổn định qua delivery retry; delivery ID riêng, HMAC/signature, ACK và DLQ.
- Khi webhook không tới, GET job status để đối soát.

**Job ID**, **event ID** và **delivery attempt ID** là những danh tính khác nhau. Đừng lấy một ID để thay thế tất cả.

**Kết luận phần độ tin cậy:** tài liệu retry/idempotency phải cho client biết cả thao tác **được phép thử lại** lẫn cách **tránh tạo hiệu ứng nghiệp vụ trùng khi kết quả chưa rõ**.

## 29. Tương thích: ba lớp cần xuất hiện trong chính sách

Một API có thể vẫn trả JSON hợp lệ nhưng phá consumer. Chính sách compatibility cần phân biệt:

| Lớp | Câu hỏi | Ví dụ breaking change |
|---|---|---|
| **Cú pháp** | Client còn parse/validate được không? | `amount` integer → object |
| **Ngữ nghĩa** | Client còn hiểu đúng không? | `amount` vẫn integer nhưng gross → net |
| **Hành vi** | Chuỗi gọi/side effect còn như cũ không? | POST `201` → `202` + job |
| **Lỗi và phục hồi** | Client còn phân loại đúng không? | `ORDER_LOCKED` đổi mã; retry TTL giảm |
| **Quyền và riêng tư** | Scope/visibility còn an toàn không? | Cross-tenant read do cache |
| **Giới hạn và hiệu năng** | Workload hợp lệ còn được đáp ứng không? | Max batch 50 → 10, timeout giảm mạnh |

**Schema diff chỉ là một phần bằng chứng.** Nó không tự phát hiện ý nghĩa số tiền, thứ tự sort, idempotency, auth scopes hoặc hành vi retry.

### Hướng request và response không đối xứng

- Thêm **required request field** có thể làm client cũ không gửi đủ dữ liệu.
- Thêm **optional response field** thường có thể tương thích, nhưng strict decoder có thể từ chối unknown field.
- Thêm enum value có thể phá exhaustive switch, ngay cả khi kiểu vẫn là string.
- Đổi missing thành null có thể làm client khác branch hoặc bị null dereference.
- Đổi pagination default/sort có thể gây mất hoặc trùng item dù response shape không đổi.

**Không công bố “non-breaking” nếu không nói rõ client cũ nào và hành vi nào đã được kiểm thử.**

## 30. Versioning và khả năng chạy song song phiên bản

API có thể chọn:

| Kiểu versioning | Ví dụ | Điều cần công bố |
|---|---|---|
| URI | `/v1/orders`, `/v2/orders` | Route, thời gian hỗ trợ, redirect policy |
| Header riêng | `API-Version: 2027-01-15` | Default/unsupported version và cache key |
| Accept media type | `Accept: application/vnd.example.order.v2+json` | Content negotiation và `Vary: Accept` |
| Date-based contract | `2027-01-15` | Changelog, lifecycle và compatibility windows |

Header `API-Version` ở đây là **quy ước ví dụ**, không phải header chung của mọi HTTP API.

### Một hợp đồng cũ vẫn phải đúng khi v2 ra đời

V1:

```json
{"id":"ord_2048","totalAmount":250000,"currency":"VND"}
```

V2:

```json
{
  "id":"ord_2048",
  "pricing":{
    "subtotalMinor":280000,
    "discountMinor":30000,
    "payableMinor":250000,
    "currency":"VND"
  }
}
```

Trong v1, `totalAmount` phải tiếp tục nghĩa là **số tiền cuối cùng phải trả**. Không được thay nghĩa v1 thành subtotal chỉ vì v2 có price breakdown. Khi dùng chung domain, adapters phải serialize theo hợp đồng phiên bản yêu cầu.

### Không downgrade âm thầm

Nếu client yêu cầu version không hỗ trợ, server nên có **error policy rõ**, không im lặng trả bản cũ mà client không hiểu. Với version theo `Accept`, `406 Not Acceptable` có thể phù hợp; với header riêng, mã lỗi phụ thuộc contract. Cache phải xét version và quyền.

## 31. Changelog phải trả lời “consumer sửa gì?”

Một changelog có ích:

```text
Release ví dụ: 2027-01-15
Endpoint: GET /v1/orders
Change: thêm optional field shippingEta
Compatibility:
  Tolerant decoders: dự kiến tương thích
  Strict decoders: phải chạy tests
Client action:
  Bỏ qua unknown fields hoặc nâng schema reader
Validation:
  Old SDK contract tests, tenant authorization, response size
Rollout:
  Sandbox trước production, canary theo consumer phù hợp
```

Với thay đổi phá vỡ:

```text
Version: v2
Changes:
  /v1/orders totalAmount -> /v2/orders pricing.payableMinor
  Offset pagination -> cursor pagination
  Create order synchronous -> optional asynchronous job
Client action:
  Sửa mapping giá; duyệt cursor; implement job polling
Compatibility:
  V1 tiếp tục theo chính sách deprecation đã công bố
```

**Không chỉ ghi “breaking changes” rồi để đối tác tự suy cách sửa.** Migration guide nên có before/after HTTP requests, machine errors, null/default/enum differences, auth và SDK requirements.

## 32. Deprecation, sunset và thông báo cho phía gọi

Một version có thể ở các trạng thái:

```mermaid
flowchart LR
  A["Supported"] --> B["Deprecated but supported"]
  B --> C["Retired / sunset theo chính sách"]
  A --> D["New version available"]
  D --> E["Consumer opt-in / migrate"]
  E --> C
```

**Deprecated không đồng nghĩa ngừng phục vụ ngay**. Đối tác ERP có batch cuối tháng; mobile app có thể không cập nhật đồng loạt; webhook subscriber có thể xử lý lại lịch sử.

Một thông báo vòng đời cần có:

1. Version/endpoint/field nào bị ảnh hưởng.
2. Tại sao cần thay, nghĩa cũ và nghĩa mới.
3. Ngày công bố, thời hạn chuyển đổi, ngày sunset nếu đã được phê duyệt.
4. Migration guide, sample SDK và sandbox.
5. Người liên hệ/đường hỗ trợ.
6. Cách xử lý request sau retirement, gồm lỗi và migration link.
7. Nghĩa vụ với jobs, cursors, webhooks và artifacts đã tạo từ phiên bản cũ.

HTTP có thể dùng `Deprecation`, `Sunset` và `Link` headers phù hợp, nhưng **không được xem việc phát header như đã hoàn tất trách nhiệm thông báo**. Cần portal, changelog, contact đối tác và contract tests.

### Không dùng 426 tùy tiện

`426 Upgrade Required` có ngữ nghĩa liên quan **nâng cấp giao thức HTTP**. Không nên mặc định dùng `426` chỉ để nói client phải chuyển từ REST v1 sang v2. Chọn status và response phù hợp theo chính sách retirement, không phá semantics HTTP.

## 33. Một trang reference hoàn chỉnh nên có gì?

Ví dụ outline cho `GET /v1/orders`:

| Thuộc tính | Nội dung nên có |
|---|---|
| Mục đích | Liệt kê đơn caller được phép thấy |
| Auth | Bearer + `orders:read`; check tenant/resource |
| Parameters | `limit` integer 1–100, `status` enum, `cursor` opaque |
| Order | `createdAt DESC, id DESC` |
| Pagination | `items[]`, `pageInfo.nextCursor`, `hasNextPage` |
| Consistency | Không hứa snapshot xuyên pages |
| Errors | `400 INVALID_CURSOR`, `410 CURSOR_EXPIRED`, `429`, `503` |
| Rate | Ví dụ 120 reads/phút/client-tenant |
| Retry | GET transient `502/503/504`, deadline/budget |
| Cache | Ví dụ `private, no-store` |
| Version | URI v1; link tới v2 migration |
| Examples | Request đầu, trang sau, hết trang, cursor lỗi |

Phần reference có thể link sang policy chung, nhưng phải mô tả **ngoại lệ theo endpoint**, ví dụ `POST /payments` đòi quy trình idempotency riêng.

## 34. OpenAPI 3.1 cho GET collection

Một ví dụ OpenAPI 3.1.0 mô tả **phần có thể máy kiểm tra**:

```yaml
openapi: 3.1.0
info:
  title: Example Orders API
  version: 1.0.0
  description: >
    This is an example contract. See the developer guide for
    limits, pagination consistency, retry and idempotency.
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    get:
      operationId: listOrdersV1
      summary: List orders visible to the caller
      description: >
        Ordered by createdAt DESC, id DESC.
        The cursor is opaque and bound to the query scope.
      security:
        - bearerAuth: []
      parameters:
        - in: query
          name: limit
          description: Items per page
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: status
          schema:
            type: string
            enum: [draft, confirmed, shipped, cancelled]
        - in: query
          name: cursor
          description: Opaque token from the previous page
          schema:
            type: string
            minLength: 1
      responses:
        '200':
          description: Page of visible orders
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid cursor or query
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '410':
          description: Cursor expired according to API policy
        '429':
          description: Caller exceeded quota
          headers:
            Retry-After:
              description: Optional delay in HTTP Retry-After format
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '503':
          description: Service temporarily unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Order'
        pageInfo:
          type: object
          required: [limit, hasNextPage, nextCursor]
          properties:
            limit: {type: integer}
            hasNextPage: {type: boolean}
            nextCursor:
              type: [string, 'null']
    Order:
      type: object
      required: [id, status, createdAt]
      properties:
        id: {type: string}
        status: {type: string}
        createdAt:
          type: string
          format: date-time
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
```

Đây là **mẫu đặc tả tối giản**, không phải mô tả đầy đủ mọi endpoint, OAuth scopes, examples và security semantics. `Retry-After` trong OpenAPI mô tả kiểu string vì thực tế có thể là delta-seconds hoặc HTTP-date; client cần parse đúng theo HTTP.

OpenAPI không tự chứng minh cursor tồn tại 24 giờ, 429 được cấp đúng quota, hay GET có snapshot. Phần này phải được ghi trong **hướng dẫn và contract tests**.

## 35. Khai Idempotency-Key trong OpenAPI

Trích đoạn này có thể được đưa vào `paths` của một tài liệu OpenAPI đầy đủ:

```yaml
paths:
  /v1/orders:
    post:
      operationId: createOrderV1
      summary: Create an order
      description: >
        Requires Idempotency-Key. Repeat the same logical request
        with the same key for retries within the documented retention.
        See the idempotency policy for replay, conflict and in-progress.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Client-generated stable key for one logical operation.
            Do not generate a new key for a retry.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [cartId]
              properties:
                cartId: {type: string}
                deliveryOption: {type: string}
      responses:
        '201':
          description: Created or replayed stored result
          headers:
            Location:
              schema: {type: string}
        '409':
          description: Key mismatch or in-progress state (see code)
        '422':
          description: Invalid business input
```

**Header string không đủ làm idempotency contract.** Tài liệu phải bổ sung scope key, canonical fingerprint, retention, lỗi mismatch, concurrency, response replay, authorization và đối soát khi outcome unknown.

## 36. Error catalog dùng mã máy đọc được

| HTTP | Machine code ví dụ | Ý nghĩa | Client xử lý |
|---|---|---|---|
| 400 | `INVALID_CURSOR` | Cursor sai scope/filter | Khởi động traversal theo policy |
| 410 | `CURSOR_EXPIRED` | Cursor vượt retention | Lấy cursor mới |
| 401 | `UNAUTHENTICATED` | Token thiếu/hết hạn | Xử lý authentication |
| 403 | `FORBIDDEN` | Không có quyền | Không retry mù |
| 404 | `RESOURCE_UNAVAILABLE` | Không tìm thấy/không được tiết lộ | Tránh enumeration |
| 409 | `IDEMPOTENT_OPERATION_IN_PROGRESS` | Key đang xử lý | Poll hoặc đợi |
| 409 | `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` | Key trùng payload khác | Dừng và sửa client |
| 409 | `ORDER_NOT_CANCELLABLE` | Business conflict | Không retry nguyên request |
| 412 | `STALE_RESOURCE_VERSION` | If-Match không khớp | GET, reconcile |
| 413 | `REQUEST_TOO_LARGE` | Body quá lớn | Chia/giảm request |
| 422 | `PAGE_SIZE_LIMIT_EXCEEDED` | `limit` vượt cap | Hạ page size |
| 422 | `QUERY_COMPLEXITY_LIMIT` | Query quá đắt | Giảm expand/filter |
| 429 | `REQUEST_RATE_LIMITED` | Hết quota | Retry-After/backoff |
| 429 | `JOB_CONCURRENCY_LIMIT` | Hết slot jobs | Đợi hoặc poll jobs |
| 503 | `SERVICE_OVERLOADED` | Thiếu capacity | Fail fast/retry có budget |
| 504 | `GATEWAY_TIMEOUT` | Upstream timeout | Write outcome có thể unknown |

Đây là **catalog minh họa**, không là danh sách HTTP bắt buộc. `title` và `detail` có thể dịch; client nên branch theo **`code`/`type` và HTTP status**, không parse câu mô tả.

Một code chỉ có ích khi được định nghĩa **ổn định theo phiên bản**; không đổi `ORDER_NOT_CANCELLABLE` thành `INVALID_STATE` âm thầm rồi nghĩ response vẫn tương thích vì đều là 409.

## 37. Quickstart phải hướng dẫn cả happy path và recovery

```mermaid
flowchart TD
    A["Lấy sandbox token/scopes"] --> B["GET một resource"]
    B --> C["GET collection và nextCursor"]
    C --> D["Giả lập 429 + Retry-After"]
    D --> E["POST create cùng Idempotency-Key"]
    E --> F["Giả lập response loss, retry cùng key"]
    F --> G["GET operation status nếu UNKNOWN"]
    G --> H["Kiểm tra version/changelog/migration"]
```

Một quickstart hữu ích có:

- Method/path, headers/body và response **đủ để copy**.
- Authentication scopes, tenant/test dataset, prerequisites.
- Mã lỗi thường gặp cùng hướng khắc phục.
- Giới hạn, retry và idempotency chính xác cho endpoint.
- Link tới OpenAPI, error catalog, version policy.
- Cảnh báo không dùng token/PII thật trong ví dụ, source code hoặc support tickets.

Dùng `api.example.test` và ID giả trong tài liệu; không nhúng live secrets. Với cURL và SDK nên có mã mẫu dùng môi trường sandbox.

## 38. Công bố cả những điều API không bảo đảm

Một tài liệu đáng tin cậy nên nói thẳng:

- Cursor list **không phải checkpoint vô thời hạn**.
- Keyset pagination **không tự bảo đảm snapshot**.
- `Retry-After` **không bảo đảm** request sau sẽ thành công.
- Retry GET cũng chiếm tài nguyên/quota; không được retry vô hạn.
- Timeout POST **không chứng minh** chưa có business effect.
- Idempotency request-level **không thay** business uniqueness.
- `202 Accepted` **không có nghĩa** job đã hoàn tất.
- Webhook có thể duplicate/out-of-order nếu delivery contract nói at-least-once.
- `200` cho batch **không mặc định mọi item đều thành công**.
- Server có thể thêm optional field theo policy đã công bố; strict clients cần chiến lược tương thích.
- Quota và concurrency có thể có lớp bảo vệ global safety capacity.
- Một số error codes có thể có message đa ngôn ngữ; đừng parse message.

**Công bố giới hạn bảo đảm giúp consumer không phụ thuộc vào một behavior tình cờ** rồi gặp sự cố khi hệ thống nâng cấp.

## 39. Consumer không có cùng chu kỳ triển khai

| Consumer | Rủi ro | Tài liệu cần thêm |
|---|---|---|
| Web client | JS cache và nhiều release | Feature flags, tolerant response parsing |
| Mobile | App cũ tồn tại nhiều tháng | Support matrix và overlap |
| ERP/partner | Batch cuối tháng/quý | Migration notices, sandbox, owner |
| SDK users | Strict decoders/codegen | SDK–API compatibility matrix |
| Webhook subscribers | Replay/duplicates | Event schema versions, signature, retries |
| Warehouse/data ingest | Đọc lịch sử lâu dài | Retention, schema evolution, change feed |
| Background workers | Job sống qua deployment | Status/artifact compatibility |

**Không được ngừng v1 chỉ vì một tuần không có traffic** nếu consumer có workflow ít chạy hoặc mobile offline. Cần bằng chứng từ owner, telemetry theo use case và điều khoản hỗ trợ.

## 40. Những đổi thay dễ làm tài liệu drift

Ngay cả khi không đổi mã handler, hệ thống có thể phá contract do:

- Gateway giảm max body từ 128 KiB xuống 64 KiB.
- Rate limiter đổi window hoặc scope.
- SDK mới tự bật retries cho POST.
- Proxy thay default timeout.
- CDN cache response theo URL nhưng version nằm ở header.
- Query plan/DB chậm làm cursor traversal hết deadline.
- Feature flag đổi schema/error code cho một nhóm consumer.
- Webhook relay đổi retry schedule hoặc cấp event ID mới.
- Khóa auth/permission mapping thay nhưng docs không cập nhật.

**Test qua gateway và đường production-like**, không chỉ unit test bên trong service. Đồng thời lưu nguồn cấu hình quota, version tài liệu và người sở hữu thay đổi rõ ràng.

## 41. Ma trận kiểm thử lời hứa tài liệu

| Cam kết | Test |
|---|---|
| Page `limit` max 100 | 100 được chấp nhận, 101 bị chặn đúng code |
| Cursor ràng filter/tenant | Cross-filter/tenant cursor không hoạt động |
| Sort tie-breaker | Hai records cùng timestamp có thứ tự ổn định |
| Cursor TTL | Expired token trả đúng code, không rò dữ liệu |
| Quota | `429` và `Retry-After` theo scope/time policy |
| Body bytes cap | `413` trước khi tiêu tốn resource quá mức |
| GET retry owner | Không vượt max attempts và deadline |
| Retry-After | SDK không retry sớm |
| POST same key/same intent | Một business effect, replay đúng |
| Same key/different body | Conflict đúng code, không có effect mới |
| Concurrent same key | Atomic claim, không double create |
| Commit-before-response-loss | Retry/lookup không tạo effect trùng |
| Idempotency TTL expiry | Recovery semantics đúng docs |
| V1 contract | Field meaning/status/error giữ đúng |
| V2 migration | Old/new consumer matrix |
| Webhook retry | Same event ID, consumer dedupe |
| Tenant isolation | Cursor, cache, batch và result không rò |
| Job retention | Status/result còn truy cập đúng hạn |

Kiểm thử nên gồm **schema validation**, **semantic fixtures**, **integration/fault injection**, **consumer-driven contracts** và monitoring sau rollout. Không chỉ kiểm tra request thành công trong môi trường không lỗi.

**Kết luận phần đặc tả:** OpenAPI mô tả máy đọc được, nhưng **điều kiện được phép gọi, hành vi khi sự cố và trách nhiệm chuyển đổi** cần được diễn giải bằng tài liệu vận hành và kiểm thử xuyên hệ thống.

## 42. Monitoring: biết consumer có hiểu đúng tài liệu hay không

| Metric gợi ý | Câu hỏi |
|---|---|
| `requests_by_api_version` | Consumer còn dùng v1 hay đã chuyển v2? |
| `rate_limit_rejections_total` | Có quá nhiều client chạm quota? |
| `invalid_cursor_total` | Client có dùng cursor sai scope? |
| `cursor_expired_total` | TTL có phù hợp workload thực tế? |
| `page_size_rejections_total` | SDK có default vượt cap không? |
| `retry_attempts_total` | Có retry amplification không? |
| `retry_budget_exhausted_total` | Client có dừng đúng deadline không? |
| `idempotency_replay_total` | Có bao nhiêu request được replay? |
| `idempotency_conflicts_total` | Client dùng lại key cho payload khác? |
| `idempotency_in_progress_total` | Có nhiều attempts đồng thời không? |
| `unknown_outcomes_total` | Có nhiều operation chờ đối soát không? |
| `business_effects_committed_total` | Bao nhiêu effect nghiệp vụ thực? |
| `unsupported_version_total` | Client gọi phiên bản không được hỗ trợ? |
| `consumer_decode_errors_total` | Có schema/enum mới phá consumer cũ? |
| `webhook_redeliveries_total` | Delivery duplicate tăng không? |
| `job_status_poll_rate` | Client có poll job quá dày không? |

Tên metric chỉ là **ví dụ**, không phải tiêu chuẩn bắt buộc. Không đưa `Idempotency-Key`, cursor, order ID, user ID hay token vào **metric label** vì cardinality và nguy cơ lộ dữ liệu. Chi tiết truy vết cần được giữ trong log/trace có quyền truy cập và retention phù hợp.

### Những kết luận sai từ dashboard

- Ít ticket hỗ trợ **không chứng minh tài liệu tốt**: client có thể âm thầm bỏ sót dữ liệu.
- HTTP request count giảm sau batch **không chứng minh DB work giảm**.
- V2 traffic tăng **không chứng minh đã migrate toàn bộ use case**.
- Không có v1 traffic trong tuần **không chứng minh không còn batch cuối tháng**.
- Nhiều `429` có thể do quota quá thấp hoặc client retry sai, cần xem theo context.

Kết hợp telemetry với **data correctness, reconciliation incidents, partner feedback và contract tests**.

## 43. Quy trình review khi thay đổi contract hoặc policy

Một thay đổi tới quota, pagination hay idempotency có thể gây breaking change dù OpenAPI schema không đổi.

```mermaid
flowchart TD
  A["Đề xuất thay đổi"] --> B["Liệt kê consumer/use case/version"]
  B --> C["Xác định tác động syntax/semantics/behavior"]
  C --> D["Update OpenAPI + developer guide + policies"]
  D --> E["Contract tests qua gateway/SDK"]
  E --> F{"Tương thích client còn hỗ trợ?"}
  F -->|Có| G["Canary + metrics + changelog"]
  F -->|Không| H["Opt-in/version mới hoặc expand-migrate-contract"]
  H --> I["Migration guide + partner notice"]
  I --> G
```

Các câu hỏi trong review:

1. Thay đổi có nằm ở **handler, gateway, CDN, quota service hay SDK**?
2. Request cũ từng hợp lệ có bắt đầu lỗi không?
3. Response/error/headers có còn semantics cũ không?
4. Có thay đổi **retry window, timeout, cursor lifetime, rate limit** đã công bố?
5. Thay đổi tác động bảo mật, tenant isolation hoặc dữ liệu cá nhân không?
6. Có thể rollback traffic mà không làm dữ liệu đã ghi trở nên không tương thích không?
7. Ai sở hữu docs, tests, thông báo đối tác và lịch hỗ trợ?

Không để người triển khai gateway thay limit production trước khi cập nhật tài liệu và kiểm thử tương thích theo phạm vi thích hợp.

## 44. Một checklist cho đối tác trước khi đưa client vào production

Đối tác có thể tự kiểm tra:

- Có biết chính xác API version đang dùng không?
- Có giới hạn tổng request/concurrency và không tự retry vô hạn không?
- Có xử lý `429` cùng `Retry-After` (delta-seconds hoặc HTTP-date) không?
- Có giảm page size khi vi phạm max, thay vì retry request không hợp lệ không?
- Có giữ nguyên cursor, sort/filter và tenant scope giữa pages không?
- Có xử lý cursor hết hạn, restart/resume theo policy không?
- Có hiểu snapshot/consistency guarantee thực tế không?
- Có dùng stable `Idempotency-Key` cho cùng logical POST và lưu đủ lâu qua retry không?
- Có phân biệt response mất với business effect thất bại không?
- Có đọc machine error code thay vì parse localized `detail` không?
- Có thử same-key retry, conflict, in-progress và network timeout trong sandbox không?
- Có cơ chế đối soát job/payment khi outcome unknown không?
- Có theo dõi changelog, SDK/API compatibility và deprecation notices không?

**Checklist phía client** bổ sung cho kiểm tra phía provider: ngay cả tài liệu đúng, consumer vẫn có thể viết retry loop gây quá tải hoặc tạo key mới mỗi attempt.

## 45. Anti-patterns khi công bố hợp đồng

| Anti-pattern | Hậu quả | Thay bằng |
|---|---|---|
| Chỉ đăng OpenAPI và bỏ guides | Consumer không biết recovery | Hướng dẫn vận hành/endpoint recipes |
| Ghi “limit 100” không có đơn vị | Client tính quota sai | Scope, window, max/default |
| Giấu batch work cost | Một HTTP request gây overload | Cost/concurrency budget |
| `429` chỉ trả “try later” | Retry storm | Retry-After/backoff/deadline |
| “Retry 3 lần” không rõ attempts | SDK hiểu khác nhau | Tổng attempts bao gồm lần đầu |
| Retry mọi `5xx` cho mọi POST | Double effects | Idempotency/reconciliation |
| Key mới cho mỗi retry | Server tạo operation mới | Stable logical-operation key |
| Không nói TTL idempotency | Retry muộn không an toàn | Retention + after-expiry behavior |
| Không có in-progress policy | Client retry 409 mãi | Status URL/machine code |
| Cursor thiếu sort | Miss/duplicate qua pages | Stable tie-breaker |
| Dạy client giải mã cursor | Đổi encoding làm hỏng client | Opaque token |
| Giữ cursor như checkpoint vô hạn | Cursor hết hạn gây mất sync | TTL và change-feed policy |
| `totalCount` không rõ | UI hiểu sai | Exact/estimated semantics |
| Chỉ có HTTP status, không error code | Client parse message | Machine-readable stable code |
| `202` không mô tả job | Client tưởng đã hoàn tất | Polling/status/result lifecycle |
| Tuyên bố compatible chỉ từ schema diff | Bỏ sót đổi nghĩa tiền và behavior | Semantic/behavior tests |
| Đăng v2 rồi đổi nghĩa v1 | Client v1 vẫn bị phá | Version-specific adapters |
| Không version docs | Partner đọc nhầm tài liệu hiện tại | Docs per API version |
| Gateway limit khác portal | Production lỗi bất ngờ | End-to-end contract validation |
| Example chứa credential thật | Rò secret | Test data/placeholders |
| Error lộ ID/quota tenant khác | Rò dữ liệu | Scope và sanitization |

## 46. Bài tập tình huống

Giả sử Orders API có hợp đồng ví dụ: `GET /v1/orders` dùng cursor, sort `createdAt DESC, id DESC`, `limit` default 20/max 100, cursor theo tenant/filter và hết hạn sau 24 giờ. Reads quota 120 requests/phút/client-tenant, body max 128 KiB. `POST /v1/orders` cần Idempotency-Key với retention ít nhất 24 giờ. Những con số này chỉ dành cho bài tập.

**Câu 1.** Client gọi `GET /v1/orders?limit=500`, nhận `422 PAGE_SIZE_LIMIT_EXCEEDED`. Có nên chờ 30 giây rồi gọi lại nguyên URL không?

**Câu 2.** Nhận `429 Retry-After: 30` nhưng deadline của request hiện tại còn 2 giây. Client nên làm gì?

**Câu 3.** Tài liệu chỉ ghi “120 requests/phút”. Những thông tin gì còn thiếu để consumer tự điều phối?

**Câu 4.** Request có 40 expanded items, mỗi item 5 work units, fixed overhead 1; cap 200 units/request. Có vượt limit không?

**Câu 5.** Client giải mã một cursor để tự sửa ID và nhảy tới trang mong muốn. Có đúng hợp đồng không?

**Câu 6.** Cursor tạo khi `status=confirmed` được dùng với `status=shipped`. API nên xử lý sao?

**Câu 7.** Hai đơn có cùng `createdAt`; sort thiếu tie-breaker. Điều gì xảy ra ở ranh giới trang?

**Câu 8.** Sau page đầu, một order mới được tạo ở đầu danh sách. Keyset pagination tự bảo đảm snapshot không?

**Câu 9.** Cursor hết hạn sau 24 giờ nhưng consumer làm reconciliation theo quý. Có nên tự sửa timestamp của token?

**Câu 10.** API trả `totalCount=100000`. Có thể mặc nhiên hiểu đây là số chính xác, cố định xuyên pages và đã áp quyền không?

**Câu 11.** Client, gateway và service đều retry tối đa ba attempts. Trong mô hình lồng, tầng sâu có thể nhận bao nhiêu attempts từ một root operation?

**Câu 12.** `POST /orders` đã commit nhưng response mất. Có nên tạo key mới rồi gửi lại?

**Câu 13.** Retry cùng key nhưng đổi delivery option từ standard sang express. Server nên làm gì?

**Câu 14.** Hai instances nhận cùng Idempotency-Key đồng thời. `if (!found) process()` có đủ không?

**Câu 15.** Client retry sau ba ngày, key retention chỉ 24 giờ. Có còn được bảo đảm replay không?

**Câu 16.** Hai keys khác nhau hướng tới cùng một capture. Idempotency-Key có đủ ngăn double charge?

**Câu 17.** API trả `202 Accepted` và job URL. Điều này có nghĩa công việc đã hoàn tất chưa?

**Câu 18.** Provider thêm enum `status=on_hold`; field vẫn là string. Vì sao client cũ có thể hỏng?

**Câu 19.** Provider giữ integer nhưng đổi `totalAmount` từ payable thành subtotal. Schema diff sẽ phát hiện đầy đủ vấn đề không?

**Câu 20.** API v2 đổi offset sang cursor. Migration guide phải nói gì?

**Câu 21.** Gateway giới hạn body 64 KiB, portal ghi 128 KiB. Ai cần xử lý và bằng chứng nào?

**Câu 22.** Consumer nhận `409`. Có nên retry mọi 409 không?

**Câu 23.** Cursor có chữ ký hợp lệ nhưng được tạo cho tenant A rồi dùng từ tenant B. Chữ ký đủ bảo vệ không?

**Câu 24.** Đối tác không gọi v1 trong hai tuần nhưng có job cuối tháng. Có nên sunset v1 ngay không?

**Câu 25.** Webhook `eventId=evt_71` retry ba lần. Có cần tạo ba event IDs để tracing không?

**Câu 26.** Một batch endpoint trả `HTTP 200` nhưng có hai `results[].status=404`. Có được hiểu mọi item thành công không?

**Câu 27.** SDK mới tự bật retry cho mọi POST sau timeout nhưng server chưa có idempotency. Đây là thay đổi cú pháp hay hành vi?

**Câu 28.** Cùng một HTTP `429` được trả cho một tenant quá quota và khi service toàn cầu quá tải. Vì sao cần thêm machine code/scope?

### Đáp án và giải thích

1. **Không.** `limit` vi phạm hard limit, phải giảm về khoảng 1–100; chờ không làm request đúng.
2. **Không retry trong request đang mở**. Tôn trọng Retry-After; báo lỗi tạm hoặc lên lịch nền khi use case cho phép.
3. **Quota scope, window, burst, retries/failed requests/batches có bị tính không, reset policy và mức theo gói dịch vụ**.
4. `1 + 40×5 = 201` > 200, **vượt cost cap**; chia batch hoặc giảm expands.
5. **Không.** Cursor opaque, không tự sửa/giải mã làm điều kiện nghiệp vụ.
6. **Từ chối invalid cursor theo contract**, vì query/filter scope khác.
7. Thứ tự bất định có thể khiến item bị trùng hoặc bỏ sót; dùng tie-breaker duy nhất.
8. **Không.** Keyset không tự tạo snapshot; cần snapshot/change-feed protocol nếu yêu cầu.
9. **Không.** Bắt đầu traversal mới hoặc dùng durable checkpoint/change feed có retention phù hợp.
10. **Không.** Tài liệu cần nói exact/estimated, thời điểm và authorization scope.
11. `3×3×3=27` attempts ở tầng sâu nhất theo mô hình lồng; cần retry owner/shared budget.
12. **Không.** Retry cùng logical key/request hoặc tra operation status; tạo key mới có thể tạo hiệu ứng trùng.
13. **Từ chối key trùng khác fingerprint** với code ổn định, không xử lý như replay.
14. **Không.** Có race giữa các instances; cần atomic claim/unique constraint.
15. **Không bảo đảm** nếu TTL đã hết; cần business dedupe và reconciliation.
16. **Không.** Business operation ID/unique effect phải chống trùng khi keys khác nhau.
17. **Chưa.** `202` nói đã nhận xử lý, cần GET job status hoặc webhook.
18. Strict decoder/exhaustive switch có thể lỗi hoặc hành động sai; cần enum policy.
19. **Không.** Đây là breaking semantic change, có thể dẫn tới thu tiền sai.
20. Cần mapping request/response, cursor loop, sort/consistency, error handling, TTL, SDK và rollout.
21. Đây là **documentation drift**; owner gateway/docs cần thống nhất và chạy test qua đường thực.
22. **Không.** `IN_PROGRESS` có thể chờ/poll; business conflict thường không retry.
23. **Không.** Chữ ký chứng minh token không bị sửa, còn phải kiểm tra tenant/filter/authorization/expiry.
24. **Không đủ căn cứ.** Cần xét workflow theo tháng, offline clients, owner confirmation và sunset policy.
25. **Không.** Giữ event ID cho occurrence, dùng delivery attempt ID riêng.
26. **Không.** HTTP 200 mô tả envelope batch theo contract; phải đọc từng per-item result.
27. **Breaking behavioral change/độ tin cậy**, có thể tạo double effects dù schema không đổi.
28. Machine code và quota/capacity scope giúp client chọn hành động đúng, tránh retry storm và hiểu nhầm lỗi.

## 47. Checklist dành cho provider trước khi công bố API

- [ ] Mỗi endpoint có method, path, content type, auth, request/response, status/header và examples.
- [ ] Limits có **scope, đơn vị, cửa sổ, max/default, cách tính, lỗi và recovery action**.
- [ ] Phân biệt page/batch/body caps, rate quota, weighted work units, concurrency và deadline.
- [ ] `429/503` có policy `Retry-After`; client biết parse số giây và HTTP-date.
- [ ] Thông tin quota headers được công bố đúng tên/đơn vị; không coi chúng là bảo đảm giữ slot.
- [ ] Pagination có sort, tie-breaker, filter, cursor, pageInfo, expiry và end-of-list.
- [ ] Cursor opaque, scope theo tenant/quyền, không dùng như bearer token.
- [ ] Consistency giữa pages được công bố trung thực, không hứa snapshot nếu không có.
- [ ] Retry phân biệt GET, side-effecting POST, validation/auth errors và unknown outcomes.
- [ ] Có retry owner, max total attempts, deadline, backoff/jitter và cancellation.
- [ ] Idempotency-Key có scope, bắt buộc/optional, fingerprint, replay, mismatch và in-progress semantics.
- [ ] Idempotency TTL và hành vi sau expiry được công bố; domain có business uniqueness độc lập.
- [ ] Có status lookup/reconciliation khi write timeout sau khi đã gửi.
- [ ] Async jobs/webhooks có lifecycle, status URL, retention, delivery retry và signature policy.
- [ ] Error catalog dùng stable machine code; không buộc client parse thông báo được dịch.
- [ ] Compatibility policy xét syntax, semantics, behavior, error, auth, quotas và pagination.
- [ ] Có API version support matrix, changelog, deprecation/sunset và migration guide.
- [ ] OpenAPI khớp implementation; guides có request/response examples validate được.
- [ ] Quickstart dùng sandbox/test IDs, không chứa token, secret hay PII thật.
- [ ] Contract tests qua gateway đo size/quota/cursor/retry/idempotency và tenant isolation.
- [ ] Có telemetry và tài liệu owner để phát hiện drift/khó khăn tích hợp.
- [ ] Không đưa vào tài liệu những bảo đảm mà implementation chưa chứng minh được.

## 48. Checklist dành cho consumer trước khi tích hợp production

- [ ] Biết version, scopes, limits và quota scope đang áp dụng.
- [ ] Không dùng page/batch/body size vượt giới hạn; biết giảm request khi lỗi validation.
- [ ] Duyệt collection qua cursor theo đúng filter/sort/tenant, không giải mã token.
- [ ] Có recovery khi cursor hết hạn và không giả định snapshot nếu không được hứa.
- [ ] Tôn trọng `429/503`, `Retry-After` và total deadline.
- [ ] Retry có cap, exponential backoff, jitter, không lồng nhiều tầng độc lập.
- [ ] Không retry POST side effect nếu không có hợp đồng idempotency.
- [ ] Key ổn định cho một logical operation, có policy lưu key và xử lý TTL.
- [ ] Phân biệt `IN_PROGRESS/UNKNOWN` với `FAILED`, biết tra operation status.
- [ ] Dùng machine error code để quyết định recovery, không parse message.
- [ ] Có test network timeout, duplicate, same-key/different-body và 429 storm.
- [ ] Theo dõi changelog/deprecation và duy trì SDK–API compatibility.
- [ ] Không đặt token, cursor hoặc key nhạy cảm vào logs công khai.
- [ ] Có giám sát business effect/đối soát ngoài HTTP success rates.

**Kết luận:** **Một API có OpenAPI đúng vẫn có thể khiến consumer tích hợp sai nếu thiếu các quy tắc vận hành.** Giới hạn phải có đơn vị, phạm vi và cách tính; phân trang cần thứ tự, cursor và mức nhất quán; retry cần điều kiện, budget, deadline và `Retry-After`; idempotency cần key scope, fingerprint, retention, in-progress và đường đối soát; tương thích cần version policy, changelog và lộ trình migration. Khi kết hợp **đặc tả máy đọc được, hướng dẫn developer, catalog lỗi, ví dụ thất bại và contract tests**, provider biến những lời hứa thành hợp đồng có thể kiểm tra, còn consumer có cơ sở để xây dựng tích hợp đúng, bảo mật và đáng tin cậy.
