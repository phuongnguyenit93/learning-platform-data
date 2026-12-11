# Tổng hợp nhiều dịch vụ và xác định kết quả đầy đủ, một phần hoặc thất bại

Một màn hình tổng quan đơn hàng cần dữ liệu từ ba hệ thống: **Order API** cung cấp các đơn hàng theo trang, **Inventory API** cho biết mức tồn và **Payment API** cho biết trạng thái thu tiền. Truy vấn đến Order API trả hai trang thành công rồi trang thứ ba timeout; Inventory trả `200 OK` với danh sách rỗng; Payment trả `503 Service Unavailable`. Nếu bộ tổng hợp đơn giản nối những mảng đã nhận, trả `200` cùng 17 bản ghi, người dùng có thể hiểu nhầm **đó là toàn bộ danh sách** và ra quyết định kinh doanh sai.

Chương **Phân trang và tổng hợp** thuộc module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, nơi chúng ta thiết kế HTTP client tin cậy từ URI, header, method, response và xác thực đến timeout, retry, quản lý kết nối và kiểm thử mạng bất thường. Bài này giải quyết câu hỏi: **khi gom dữ liệu từ nhiều HTTP services, bằng chứng nào cho phép đánh dấu kết quả là đầy đủ, một phần hay thất bại?** Từ đó thiết kế contract, chính sách suy giảm dịch vụ, vòng lặp phân trang, điều phối đồng bộ/reactive, retry hữu hạn và bộ kiểm thử các tình huống mạng bất thường.

> **Quy tắc:** “Đã nhận được một số dữ liệu” không đồng nghĩa “đã nhận đầy đủ”; “không có dữ liệu” không đồng nghĩa “không biết có dữ liệu”; và HTTP `206 Partial Content` không phải mã trạng thái dùng chung cho kết quả tổng hợp nhiều dịch vụ bị thiếu.

Trong ví dụ, các domain `*.example`, dữ liệu, thời hạn và tên API là giả định. Giới hạn về số trang, concurrency và timeout phải theo SLA và hợp đồng thực tế từng provider.

## 1. Ba trạng thái ở tầng nghiệp vụ khác gì HTTP status?

Một aggregator có thể gọi ba downstream dependencies nhưng chỉ trả **một HTTP response** cho caller. Cần phân biệt trạng thái từng attempt, từng nguồn dữ liệu và toàn bộ kết quả cuối.

| Cấp độ | Ví dụ trạng thái | Diễn giải |
| --- | --- | --- |
| HTTP attempt | `200`, `404`, `429`, `503`, timeout, TCP reset | Điều gì xảy ra ở **một** request tới downstream |
| Page fetch | Page hợp lệ, page malformed, cursor invalid, page timeout | Một bước trong chuỗi phân trang có được xác nhận không |
| Source outcome | `COMPLETE`, `PARTIAL`, `FAILED` | Từng nguồn đã cung cấp hết phạm vi cần thiết chưa |
| Aggregate outcome | `COMPLETE`, `PARTIAL`, `FAILED` | Contract kết quả đã hứa với caller có thỏa không |
| Data quality | Fresh, stale, inconsistent, unknown, duplicate/conflicted | Độ tin cậy của dữ liệu, **không tự đồng nghĩa** kết quả đầy đủ |

**Tập hợp tất cả HTTP 200 không đủ để khẳng định COMPLETE:** một API có thể trả 200 cho page 1 nhưng còn 20 pages; một page có thể thiếu `nextCursor` hoặc dữ liệu sai schema. Ngược lại, source trả 200 với danh sách rỗng và thông báo đã hết trang là **COMPLETE với 0 records**, không phải FAILED.

### Định nghĩa dùng xuyên suốt bài

- **COMPLETE**: Mọi nguồn/phạm vi *được cam kết* trong response đã được thu thập đến điểm kết thúc xác thực, vượt qua kiểm tra schema/identity/consistency, không có khoảng trống chưa khai báo.
- **PARTIAL**: Có một phần kết quả **hợp lệ và có thể sử dụng theo hợp đồng**, nhưng vẫn còn nguồn, trang hoặc enrichment đã được hứa bị thiếu. Phần thiếu phải được mô tả rõ; caller đã đồng ý xử lý partial.
- **FAILED**: Không thể đưa ra kết quả thỏa **mức tối thiểu bắt buộc**, hoặc tính toàn vẹn/ủy quyền/nhất quán bị vi phạm; không được biến dữ liệu lặt vặt đã lấy được thành kết quả thành công.

Một request có thể có `0 records` mà vẫn COMPLETE (danh sách hợp lệ thực sự rỗng). Một request có `500 records` mà vẫn FAILED (đó là 500 records từ một tập cần đủ để thanh toán và thiếu một nguồn critical).

## 2. "Đầy đủ" phải có phạm vi được định nghĩa trước

Nếu chưa xác định **tập đích cần thu thập**, không thể biết dữ liệu nhận được đã đủ hay chưa. Một lời gọi nghiệp vụ có thể có contract:

```text
Operation: GET /v1/order-overview?shop=42&from=...&to=...
Sources in scope:
  Order       REQUIRED : all pages of the selected snapshot
  Inventory   OPTIONAL : current stock enrichment for each returned SKU
  Payment     REQUIRED : settled payment status for every returned order
Output is usable only if:
  - Order page chain terminates validly
  - Payment data is complete and matches Order IDs
  - No mandatory inconsistency/security error
  - Optional Inventory gaps are surfaced explicitly
Partial response allowed:
  - Yes, ONLY when Inventory is missing and core order/payment is valid
```

Đây là **một policy ví dụ**. Với use case hiển thị dashboard tham khảo, Payment có thể là optional. Với use case xuất báo cáo quyết toán, Payment có thể bắt buộc và partial bị cấm.

### Năm chiều của tính đầy đủ

| Chiều | Câu hỏi phải trả lời | Ví dụ không đủ |
| --- | --- | --- |
| Nguồn (source coverage) | Mọi nguồn bắt buộc có kết quả hợp lệ không? | Payment timeout |
| Phân trang (page coverage) | Mọi trang trong phạm vi/snapshot đã được duyệt chưa? | Order lấy xong page 1/3 |
| Đối tượng (entity coverage) | Mọi ID cần join/enrich đã được kiểm tra chưa? | 50 orders nhưng chỉ nhận payment của 48 |
| Thời điểm/phiên bản (consistency) | Dữ liệu có cùng snapshot hoặc độ lệch cho phép không? | Giá ngày hôm qua trộn tồn kho hôm nay |
| Chất lượng/ủy quyền (validity) | Parser, schema, identity, ACL và quan hệ bản ghi có đúng không? | Record trả về thuộc tenant khác |

Dùng total count từ response headers hoặc payload là **bằng chứng bổ trợ**, không phải điều kiện đủ duy nhất: total count có thể lỗi thời, thay đổi giữa trang, hoặc đếm theo filter/điểm thời gian khác. Cũng không đồng nhất “đã duyệt hết pages” với “đã enrich đủ tất cả IDs”.

### Thành công rỗng và kết quả không rõ phải khác nhau

```json
{
  "source": "inventory",
  "state": "COMPLETE",
  "items": [],
  "pagination": {"hasMore": false},
  "error": null
}
```

Khác hoàn toàn:

```json
{
  "source": "inventory",
  "state": "FAILED",
  "items": [],
  "pagination": {"hasMore": null},
  "error": {"code": "UPSTREAM_TIMEOUT"}
}
```

**Không** thay `null/UNKNOWN` bằng `false` khi không nhận được `hasMore` hoặc thay lỗi đọc source thành `List.of()`. Các giá trị rỗng giả làm mất khả năng phát hiện thiếu dữ liệu.

## 3. Thiết kế policy cho REQUIRED, OPTIONAL và việc cho phép PARTIAL

Không phải mỗi dependency có vai trò như nhau. Khai báo vai trò **từ trước request** trong cấu hình operation, thay vì suy đoán sau khi upstream fail.

| Nguồn | Vai trò ví dụ | Nếu nguồn COMPLETE | Nếu nguồn PARTIAL/FAILED |
| --- | --- | --- | --- |
| Order pages | REQUIRED | Tạo tập IDs gốc | Aggregate FAILED, vì không biết toàn bộ đơn |
| Payment statuses | REQUIRED | Ghép trạng thái thanh toán | Aggregate FAILED, không được kết luận “chưa thanh toán” |
| Inventory enrichment | OPTIONAL nhưng nằm trong response contract | Có stock theo SKU | Aggregate PARTIAL nếu lõi Order+Payment hợp lệ |
| Marketing recommendations | Best effort, **ngoài** completeness contract | Có thể hiển thị | Có thể COMPLETE với `degraded=true` nếu policy định nghĩa recommendations không nằm trong phạm vi cam kết |

**Một trục trạng thái không đủ cho mọi sản phẩm.** Có thể giữ `outcome=COMPLETE|PARTIAL|FAILED` cho phạm vi đã công bố và thêm `degraded=true` hay `freshness=STALE` độc lập. Nếu Marketing không nằm trong phạm vi cam kết, thất bại của nó không nhất thiết khiến outcome=PARTIAL; nhưng phải bảo đảm caller không hiểu nhầm Marketing đã được tính.

### Ma trận quyết định mẫu

Giả sử `Order` và `Payment` là REQUIRED; `Inventory` là OPTIONAL nhưng được công bố trong response; partial được cho phép.

| Order | Payment | Inventory | Aggregate | Lý do |
| --- | --- | --- | --- | --- |
| COMPLETE | COMPLETE | COMPLETE | **COMPLETE** | Đủ dữ liệu/coverage đã hứa |
| COMPLETE (0 đơn) | COMPLETE (0 thanh toán phù hợp) | COMPLETE | **COMPLETE** | Rỗng có chứng cứ |
| COMPLETE | COMPLETE | FAILED | **PARTIAL** | Lõi đủ, thiếu stock và có thể khai báo |
| COMPLETE | COMPLETE | PARTIAL | **PARTIAL** | Stock chỉ đầy đủ cho một số SKUs |
| PARTIAL | COMPLETE | COMPLETE | **FAILED** | Order bắt buộc chưa đủ pages |
| COMPLETE | FAILED | COMPLETE | **FAILED** | Thiếu dữ liệu thanh toán bắt buộc |
| FAILED | FAILED | COMPLETE | **FAILED** | Không có lõi sử dụng được |
| COMPLETE | COMPLETE | FAILED | **FAILED nếu cấm partial** | Operation policy không cho suy giảm |
| COMPLETE | COMPLETE | COMPLETE nhưng cross-tenant | **FAILED** | Vi phạm bảo mật dù HTTP trả 200 |

Một trường hợp Order/Payment đều hoàn tất với 0 items có thể là COMPLETE. Một trường hợp tất cả nguồn timeout và items rỗng là FAILED. Một nguồn optional trả 404 có thể nghĩa là resource không tồn tại hợp lệ, hoặc do API che dữ liệu để bảo mật; **không tự phân loại 404 thành empty** nếu contract chưa định nghĩa.

### State machine ở cấp operation

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> COLLECTING: validate caller + dependency plan
    COLLECTING --> EVALUATING: all sources finished / budgets expired
    EVALUATING --> COMPLETE: all promised coverage verified
    EVALUATING --> PARTIAL: required scope valid; gaps declared; partial allowed
    EVALUATING --> FAILED: mandatory gap / invalid consistency / policy rejects partial
    COMPLETE --> [*]
    PARTIAL --> [*]
    FAILED --> [*]
```

Đừng “nâng” một FAILED thành PARTIAL chỉ vì còn vài records trong memory; cũng không đánh dấu COMPLETE chỉ vì tất cả `CompletableFuture` đã hoàn tất — có thể chúng hoàn tất bằng exception.

## 4. Phân trang quyết định độ đầy đủ của mỗi nguồn

Một HTTP API thường dùng phân trang bằng **offset/limit**, **cursor/token**, hoặc đôi khi next-link. Mỗi kiểu có cách chứng minh đã đến cuối khác nhau.

| Kiểu | Ví dụ | Điều kiện kết thúc thường gặp | Rủi ro |
| --- | --- | --- | --- |
| Offset/limit | `?offset=100&limit=50` | `hasMore=false` hoặc total/count có contract chắc | Chèn/xóa item khi đang duyệt gây trùng/bỏ sót |
| Page number | `?page=3&size=50` | `last=true` hoặc thông tin tổng pages được xác minh | Trang mới sinh giữa requests; total thay đổi |
| Cursor/keyset | `?cursor=eyJ...` | `nextCursor=null` **kèm terminal signal theo contract** | Cursor lặp/hết hạn/đổi snapshot |
| Link-based | `Link: <...>; rel="next"` | Không còn next link | SSRF nếu theo tuyệt đối URL không kiểm tra host |
| Snapshot token | `snapshotId=rev-...` | Tất cả pages cùng snapshot và EOF hợp lệ | Token hết hạn hoặc backend không giữ snapshot |
| Fan-out batch API | `POST /batch statuses` | Tất cả requested IDs có kết quả/terminal status | Response thiếu ID mà client coi là “không có dữ liệu” |

**Một page trả HTTP 200 không có nghĩa source COMPLETE.** Cần kiểm chứng schema, body, số records, `nextCursor` và expected coverage. Nếu page 3 timeout sau hai pages hợp lệ, source thông thường là PARTIAL, không COMPLETE. Aggregate có thể FAILED nếu source này là REQUIRED.

### Phân biệt empty page và hết trang

Một số APIs cho phép `items=[]` nhưng `hasMore=true` do filter hoặc dữ liệu có thể xuất hiện ở page kế tiếp. Với provider đó, **không** dừng chỉ vì page trống. Ngược lại, nếu contract ghi rằng trang rỗng là terminal, hãy áp đúng hợp đồng.

Các điều kiện cần kiểm tra:

- `hasMore=false` nhưng vẫn có `nextCursor`: xem là protocol inconsistency nếu contract không cho phép.
- `hasMore=true` nhưng `nextCursor=null`: không thể tiếp tục → PARTIAL/FAILED.
- `nextCursor` lặp lại hoặc quay về cursor cũ: chặn **cursor loop**.
- `items=null` khi contract yêu cầu array: lỗi schema; **không** coi là mảng rỗng.
- Đã đọc `maxPages` / `maxItems` nhưng upstream vẫn báo có trang: **truncated by policy**, không COMPLETE.
- Server trả nội dung không thuộc account/filter/request: INVALID/FAILED, dù pagination metadata trông hợp lệ.
- Trang cuối trả `hasMore=false` nhưng totalCount khác số records: cần hiểu totalCount semantics và snapshot trước khi kết luận conflict.

### Invariants của vòng lặp cursor

```text
pageSize within [1, configuredMax]
requestedCursor occurs only once in seenCursors
pagesRead <= maxPages
itemsRead <= maxItems
each page: successful HTTP + valid schema + correct account/filter
all pages: same snapshot if contract requires
terminal: explicit end-of-pages signal
on any uncertainty: preserve partial coverage/reason; never silently COMPLETE
```

Đối với offset pagination trên dữ liệu biến động, một chain có thể kết thúc “đúng” nhưng **không đại diện một snapshot nhất quán**. Phải chọn tiêu chí consistency phù hợp, không mặc định `hasMore=false` chứng minh không bỏ sót.

## 5. Snapshot consistency, trùng lặp và join nhiều nguồn

Khi Order, Payment và Inventory được cập nhật độc lập, kết quả có thể có các mức nhất quán khác nhau:

- **Strong snapshot**: cùng revision/snapshot ID đã được provider duy trì; có thể chứng minh coverage theo bản chụp.
- **Bounded staleness**: mỗi nguồn có `asOf` và độ lệch không vượt ngưỡng nghiệp vụ đã thỏa thuận.
- **Best-effort live view**: mỗi nguồn lấy ở thời điểm khác nhau; chỉ phù hợp dashboard tham khảo và **phải công bố** đây không phải báo cáo đối soát nhất quán.
- **Unknown time**: nguồn không có timestamp/version; không được tuyên bố “tất cả tại 10:00” chỉ vì aggregator bắt đầu chạy lúc 10:00.

```text
Order snapshot:    2026-12-11T09:00:00Z (orders 101,102)
Payment snapshot:  2026-12-11T08:58:00Z (payments for 101 only)
Inventory live:    2026-12-11T09:02:00Z (stock changed)
```

Nếu operation yêu cầu ledger-grade consistency, thiếu payment cho 102 có thể có nhiều nguyên nhân: thực sự chưa thanh toán, source bị lag, batch lookup thiếu dữ liệu, hoặc API call timeout. Không được điền `"paymentStatus":"UNPAID"` để che một giá trị **UNKNOWN**.

### Join và record coverage

Giả sử Order API trả 50 order IDs. Sau đó gọi Payment batch API với 50 IDs:

| Payment response | Kết luận an toàn |
| --- | --- |
| Trả 50 kết quả, mỗi ID hợp lệ và đúng account | Batch coverage hoàn tất |
| Trả 48 kết quả, 2 IDs bị thiếu không có trạng thái | Incomplete/UNKNOWN cho 2 IDs |
| Trả 48 kết quả + 2 IDs có explicit `NOT_FOUND` theo contract | Có thể complete *lookup*, nếu NOT_FOUND được phép và có nghĩa rõ |
| Trả 50 kết quả nhưng trùng ID 42, thiếu ID 43 | Incomplete/invalid, không đếm đơn thuần 50 |
| Trả 51 kết quả có ID không yêu cầu, thuộc tenant khác | Security/protocol violation; FAILED |
| Trả 200 body JSON sai schema | FAILED hoặc source invalid, không tính COMPLETE |
| Trả 202 async job chưa xong | PENDING, không tính là dữ liệu cuối |

**Coverage theo ID** cần dùng một `Set<ID>` để kiểm tra tập ID mong đợi và tập ID thực được giải quyết, không chỉ so sánh số lượng. Duplicate handling cũng phải theo contract: có thể idempotent duplicate của event; có thể là lỗi dữ liệu; không được lặng lẽ overwrite.

### Thứ tự/sắp xếp khi merge

- Với phân trang có thứ tự, chọn **sort key ổn định và tie-breaker** (ví dụ `createdAt DESC, orderId DESC`), hoặc dùng cursor do provider cấp.
- Dedupe theo ID chỉ khi IDs thật sự có phạm vi global/account như đã công bố; ID 100 của CRM A không phải ID 100 của CRM B.
- Khi gộp records từ nhiều sources, cần **namespace key** (provider, account, entityType, entityId) và rule xung đột rõ.
- Không để thứ tự hoàn tất HTTP futures quyết định thứ tự xuất dữ liệu; sort/merge deterministically.
- Nếu có eventual consistency, record có thể khác tại các thời điểm; muốn snapshot đúng cần cơ chế provider hỗ trợ, không chỉ retry cho tới khi các mảng “có vẻ đủ”.

Một count trông đúng không thay proof of coverage hoặc snapshot. Nếu business không yêu cầu consistency mạnh, ghi rõ `consistency="BEST_EFFORT"` và `asOf` của từng nguồn để caller hiểu mức độ chắc chắn.


## 6. API contract: biểu diễn COMPLETE, PARTIAL và FAILED mà caller không thể hiểu nhầm

Không nên dùng danh sách `items` là trường duy nhất rồi hy vọng client đoán mức độ đầy đủ. Một contract tổng hợp cần **outcome rõ ràng**, provenance/coverage theo nguồn, lý do phần thiếu và tiêu chí sử dụng.

### Ví dụ COMPLETE

```json
{
  "operationId": "overview-42-20261211-001",
  "outcome": "COMPLETE",
  "usable": true,
  "consistency": {
    "mode": "BOUNDED_STALENESS",
    "maxLagSeconds": 120
  },
  "items": [
    {
      "orderId": "ORD-101",
      "payment": {"state": "SETTLED"},
      "inventory": {"state": "AVAILABLE", "quantity": 12}
    }
  ],
  "coverage": {
    "requiredSourcesComplete": true,
    "sources": [
      {
        "name": "orders",
        "state": "COMPLETE",
        "pagesFetched": 3,
        "terminalReached": true,
        "snapshotId": "orders-r41"
      },
      {
        "name": "payments",
        "state": "COMPLETE",
        "requestedIds": 1,
        "resolvedIds": 1
      },
      {
        "name": "inventory",
        "state": "COMPLETE",
        "requestedIds": 1,
        "resolvedIds": 1
      }
    ],
    "missing": []
  }
}
```

Nếu tất cả sources hoàn tất nhưng không có orders, `items=[]` và `outcome=COMPLETE` là kết quả hợp lệ. Điều quan trọng là có bằng chứng **không có đối tượng thỏa filter**, không phải danh sách rỗng do request lỗi.

### Ví dụ PARTIAL

```json
{
  "operationId": "overview-42-20261211-002",
  "outcome": "PARTIAL",
  "usable": true,
  "items": [
    {
      "orderId": "ORD-101",
      "payment": {"state": "SETTLED"},
      "inventory": {"state": "UNKNOWN", "quantity": null}
    }
  ],
  "coverage": {
    "requiredSourcesComplete": true,
    "sources": [
      {"name": "orders", "state": "COMPLETE", "pagesFetched": 3},
      {"name": "payments", "state": "COMPLETE", "resolvedIds": 1},
      {
        "name": "inventory",
        "state": "FAILED",
        "resolvedIds": 0,
        "errorCode": "UPSTREAM_TIMEOUT",
        "retryable": true
      }
    ],
    "missing": [
      {
        "source": "inventory",
        "kind": "ENRICHMENT",
        "reason": "UPSTREAM_TIMEOUT"
      }
    ]
  }
}
```

`UNKNOWN` là **một trạng thái có chủ đích**, không phải `IN_STOCK=false` hoặc `quantity=0`. Với một số clients, enum `outcome` và `coverage` là bắt buộc; consumer cũ không hiểu partial thì **không được** tự phục vụ partial như một bản đầy đủ.

### Ví dụ FAILED

Nếu Order API không thể xác nhận đã đọc hết pages hoặc Payment API fail (cả hai REQUIRED), contract có thể trả lỗi HTTP với dạng Problem Details:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://errors.example/problems/aggregation-unavailable",
  "title": "Required upstream data could not be completed",
  "status": 504,
  "detail": "The order overview could not be completed within its deadline.",
  "instance": "/operations/overview-42-20261211-003",
  "outcome": "FAILED",
  "failureCode": "REQUIRED_SOURCE_TIMEOUT",
  "failedSources": ["orders"],
  "retryable": true
}
```

RFC 9457 cho phép extension members như `outcome`, `failureCode` và `failedSources`; chúng là **contract ứng dụng**, không phải fields mặc định của RFC. Không ghi response bodies, tokens, private URLs hoặc stack traces của upstream vào `detail`.

Nếu muốn lộ dữ liệu diagnostic đã thu thập ngay cả trong FAILED, phải tách khỏi dữ liệu nghiệp vụ được dùng để quyết định: failure payload không nên chứa “số dư 0” hoặc “không có đơn” như một sự thật chưa được chứng minh.

### Metadata cần thiết khi thiếu trang

Với nguồn phân trang, lưu:

```json
{
  "name": "orders",
  "state": "PARTIAL",
  "pagesFetched": 2,
  "recordsValidated": 100,
  "terminalReached": false,
  "missing": {
    "kind": "REMAINING_PAGES_UNKNOWN",
    "reason": "PAGE_TIMEOUT",
    "pageNumber": 3
  }
}
```

Không công khai raw cursor nếu nó là opaque credential hoặc chứa tenant IDs. Có thể giữ cursor trong checkpoint nội bộ với encryption/TTL, còn API caller chỉ thấy error code, cursor reference được bảo vệ hoặc một operation ID.

## 7. Chọn HTTP status đúng: `206` không phải “partial aggregation”

Các HTTP status có nghĩa **gắn với giao thức**, không thể tự dùng status gần tên nghiệp vụ nhất.

| HTTP status | Nghĩa HTTP tiêu biểu | Sử dụng trong aggregator |
| --- | --- | --- |
| `200 OK` | Request thành công | COMPLETE; có thể PARTIAL **nếu contract công khai cho phép**, body nói rõ outcome và missing |
| `206 Partial Content` | **HTTP Range** được đáp ứng một phần selected representation | **Không dùng** chỉ vì thiếu một downstream service |
| `207 Multi-Status` | Định nghĩa trong WebDAV cho multiple response statuses | Không phải mã HTTP mặc định cho mọi fan-out; chỉ dùng khi API contract cố ý định nghĩa và clients hỗ trợ |
| `202 Accepted` | Yêu cầu được chấp nhận để xử lý, chưa hoàn tất | Khi aggregation chạy nền có status/operation URL; **PENDING**, không phải PARTIAL cuối |
| `400/422` | Caller request không hợp lệ/không thể xử lý | Params/filter/budget vượt hợp đồng, không phải downstream timeout |
| `401/403` | Authentication/authorization caller | Không che lỗi quyền bằng cache hoặc incomplete list |
| `502 Bad Gateway` | Gateway nhận response không hợp lệ từ upstream | Trường hợp downstream payload/protocol lỗi khiến contract không thể hoàn tất |
| `503 Service Unavailable` | Dịch vụ tạm thời không xử lý được | Aggregate không sẵn sàng do overload/bulkhead/dependency policy |
| `504 Gateway Timeout` | Gateway/proxy không kịp nhận upstream response cần thiết | Required upstream vượt deadline khi vai trò gateway phù hợp |
| `500 Internal Server Error` | Lỗi không mong đợi của chính aggregator | Bug/invariant violation nội bộ, không đơn giản “nhập số liệu ít hơn” |

Theo RFC 9110, `206` biểu thị đáp ứng **Range request** kèm `Content-Range`/cơ chế partial representation, không mang nghĩa “2 trong 3 microservices thành công”. `207` bắt nguồn từ RFC 4918 WebDAV; nếu API riêng chọn dùng cần mô tả semantics rõ, không giả định generic HTTP clients hiểu.

### Có nên trả HTTP 200 cho PARTIAL?

Có thể, **nếu API contract và callers đã thiết kế cho phép tiêu thụ dữ liệu suy giảm**, ví dụ dashboard thông tin tham khảo. Khi đó:

- `outcome="PARTIAL"` không được tùy chọn thiếu;
- `coverage.missing` phải giải thích nguồn/trang/fields còn UNKNOWN;
- `usable=true` chỉ nếu đã đạt ngưỡng nghiệp vụ;
- thêm metadata `generatedAt`, `asOf`, consistency level và error codes;
- cân nhắc `Cache-Control: no-store` hoặc policy caching riêng cho partial;
- caller phải hiển thị cảnh báo, không chuyển PARTIAL thành COMPLETE trong một API adapter khác.

Nếu caller cần **all-or-nothing** (thanh toán, quyết toán, cấp quyền), một required source fail phải trả lỗi HTTP phù hợp thay vì 200 partial. Lựa chọn HTTP status của một lỗi tổng hợp là **policy gateway/domain**, không tự suy ra duy nhất từ status bên dưới.

### Pending khác partial

Nếu xử lý lâu, có thể:

```http
HTTP/1.1 202 Accepted
Location: /v1/aggregation-jobs/agg-42
Retry-After: 5
```

Caller truy vấn trạng thái job sau đó. `202` không khẳng định công việc cuối cùng sẽ thành công, và không phải cách giấu timeout dưới dạng “có kết quả một phần”.

## 8. Deadline, fan-out, bulkhead và retry budget

Một aggregation gọi N dịch vụ; nếu mỗi dịch vụ tự retry 5 lần với timeout 10 giây, một request caller có thể chờ rất lâu hoặc tạo traffic bùng nổ. Phải có **ngân sách cho logical operation** ngay từ đầu.

Ví dụ:

```text
End-to-end SLA từ ingress đến trả response: 5.0 s
  - Authorization + input validation: 0.2 s
  - Max usable HTTP fan-out window:   4.3 s
  - Merge/validate/serialize budget:  0.5 s

Per-dependency attempt budgets (chạy song song, không cộng tuần tự):
  - Order:     max 3.2 s total (bao gồm pages + retry)
  - Payment:   max 2.5 s total
  - Inventory: max 1.8 s total (optional)
No source may exceed remaining global deadline.
```

Thời hạn ở đây là ví dụ, phải lấy từ SLO và độ trễ thực tế. Tổng wall-clock không phải phép cộng các dependency chạy song song; vẫn cần chừa thời gian cho merge/serialize.

### Hợp đồng timeout theo lớp

| Ngân sách | Chặn điều gì? |
| --- | --- |
| Pool acquire timeout | Chờ slot connection vô hạn |
| Connect/TLS timeout | Kết nối TCP/SSL bị treo |
| Response headers/first byte | Upstream không phản hồi |
| Read-progress/idle | Body ngừng truyền |
| Body-size/decode cap | Payload lớn/decompression bomb |
| Per-attempt timeout | Một HTTP attempt giữ deadline |
| Source deadline | Tổng trang, retries, backoff của một nguồn |
| **Global operation deadline** | Toàn fan-out, merge và trả response |
| Concurrency/bulkhead | Quá nhiều HTTP calls/threads/buffers đồng thời |

Tất cả retries và backoff phải dùng **remaining time**, không reset thời hạn cho mỗi page. Với Java, có thể dùng `System.nanoTime()` để đo elapsed monotonic ở tầng điều phối (không serialize nanoTime thành timestamp), còn response metadata dùng `Instant`. Không để timeout của tùy chọn Inventory làm kéo dài một request đã có lõi Order+Payment hoàn chỉnh vượt SLA.

### Fan-out có giới hạn, không fire-and-forget vô hạn

```mermaid
flowchart TD
    A["Input validation + tenant authorization"] --> B["Build immutable aggregation plan"]
    B --> C["Global deadline + concurrency limiter"]
    C --> D["Order pages (required)"]
    C --> E["Payment lookup (required)"]
    C --> F["Inventory enrichment (optional)"]
    D --> G["Source reports: coverage, errors, snapshots"]
    E --> G
    F --> G
    G --> H["Check business invariants + reduce outcome"]
    H --> I{"COMPLETE / PARTIAL / FAILED"}
    I --> J["Serialize stable API contract"]
```

Sơ đồ đơn giản hóa dependency order: trong thực tế Payment lookup có thể **phụ thuộc vào IDs trả từ Order**, nên không thể fan-out Payment trước khi biết IDs. Có thể chạy Inventory và Payment **song song sau khi có Order IDs**, hoặc batch theo trang đã được xác nhận nếu business cho phép.

### Retry đúng tình huống

- Thường có thể retry hữu hạn các lỗi transport tạm thời, `429`/`502`/`503`/`504` **nếu** dependency contract và deadline cho phép.
- Không tự retry `400`, `401`, `403`, `invalid_scope`, JSON schema invalid hoặc cursor loop.
- Nếu page fail, retry **đúng page/cursor của cùng snapshot**, không tự chuyển sang page khác để “có thêm records”.
- Với method GET thuần đọc, HTTP thường idempotent, nhưng query có thể làm phát sinh log/chi phí; vẫn cần attempt budget.
- Nếu aggregation gọi POST có side effect để tạo export hoặc charge, **không** retry mù khi response mất; dùng idempotency key/operation lookup trước.
- Nếu optional source đã hết budget, ghi `UPSTREAM_TIMEOUT` và chuyển sang policy PARTIAL khi đủ điều kiện, **không** để future chạy nền vô hạn.

**Cancellation** của publisher/future phải thực sự giải phóng response bodies, pooled buffers và HTTP connections. Nếu một source required thất bại tức thì, tùy policy có thể cancel các source còn lại để tiết kiệm tài nguyên, hoặc chờ chúng để thu diagnostic — nhưng không vượt global budget.

## 9. Quy trình tổng hợp quyết định outcome theo chứng cứ

Một quy trình chặt nên đi qua các bước:

1. **Preflight:** authorize tenant/provider/account, validate filter/page size/sort, chọn policy REQUIRED/OPTIONAL và required consistency.
2. **Plan:** xác định nguồn trong phạm vi, source snapshot/cursor strategy, data contract, maxPages/maxItems/maxBytes, deadline.
3. **Fetch:** gọi từng nguồn với timeout, retry, bulkhead và auth context riêng; giữ page-level metadata thay vì chỉ gom `List<T>`.
4. **Validate:** kiểm tra HTTP status, schema, account scope, bản ghi, cursor, snapshot và expected ID coverage.
5. **Record outcomes:** mỗi nguồn phải có một state cuối, số trang đã chứng thực, terminal evidence, missing reason và retryable flag.
6. **Join:** merge deterministic theo domain key, phát hiện duplicate/conflicting records; không dùng giá trị mặc định để che UNKNOWN.
7. **Reduce:** áp đúng required/optional policy và minimum useful coverage đã khai báo.
8. **Respond:** COMPLETE/PARTIAL/FAILED cùng metadata tương ứng, không lộ raw upstream bodies/tokens/cursors.
9. **Observe:** emit metrics, trace spans, retry counters, quality flags và contract revision.
10. **Cleanup:** cancel timeout tasks, close response, release buffers/permits và xử lý checkpoint/temporary state.

```text
IF any authorization/tenant/integrity violation:
    FAILED
ELSE IF any REQUIRED source lacks verified complete coverage:
    FAILED
ELSE IF fewer sources than minimum successful coverage:
    FAILED
ELSE IF all promised sources completed and consistency policy passed:
    COMPLETE
ELSE IF partial permitted AND gaps explicitly accounted for:
    PARTIAL
ELSE:
    FAILED
```

### Phân loại lỗi theo năng lực xử lý tiếp

| Failure kind | Có thể retry? | Có thể đưa partial? |
| --- | --- | --- |
| Optional inventory timeout | Có, giới hạn | Có nếu lõi bắt buộc đầy đủ |
| Required payment timeout | Có, giới hạn | **Không** theo policy của ví dụ |
| Cursor loop của optional source | Không cho phép retry mù | Có thể PARTIAL nếu lỗi được cô lập, data đã nhận đủ tin cậy |
| JSON schema invalid | Thường không | Chỉ theo policy source optional, không dùng records hỏng |
| Tenant ID mismatch | Không | **Không**; lỗi bảo mật toàn operation |
| 200 có danh sách rỗng và EOF hợp lệ | Không cần retry | COMPLETE cho nguồn đó |
| 404 trên optional lookup | Tùy contract | Có thể COMPLETE nếu là explicit NOT_FOUND hợp lệ; không suy diễn |
| Total count thay đổi giữa pages | Tùy consistency model | Không được COMPLETE nếu phá snapshot invariant |
| Global deadline hết trước các required sources | Không còn thời gian | FAILED |
| All required sources complete, optional data stale ngoài budget | Có thể refresh | PARTIAL/FAILED theo freshness policy đã định trước |

## 10. Bộ phân loại kết quả thuần Java: không phụ thuộc HTTP status

Để tránh logic rải rác trong mỗi HTTP callback, chuẩn hóa **SourceReport** rồi đưa vào một policy reducer. Ví dụ Java 17+ dưới đây tách **completeness** khỏi số lượng records.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

enum Outcome { COMPLETE, PARTIAL, FAILED }

record SourcePolicy(String id, boolean required) {}

record SourceReport(
        String id,
        Outcome state,
        boolean completionProven,
        boolean securityOrIntegrityViolation,
        int completedPages,
        List<String> missingReasonCodes) {

    SourceReport {
        Objects.requireNonNull(id);
        Objects.requireNonNull(state);
        missingReasonCodes = List.copyOf(missingReasonCodes);
        if (completedPages < 0) {
            throw new IllegalArgumentException("Negative page count");
        }
    }
}

record AggregateDecision(
        Outcome outcome,
        List<SourceReport> evidence) {}

final class AggregationReducer {
    static AggregateDecision decide(
            Map<String, SourcePolicy> planned,
            List<SourceReport> reports,
            boolean partialAllowed,
            int minimumCompleteSources) {

        if (planned.isEmpty() || minimumCompleteSources < 1
                || minimumCompleteSources > planned.size()) {
            throw new IllegalArgumentException("Invalid aggregation plan");
        }

        Map<String, SourceReport> observed = new HashMap<>();
        for (SourceReport report : reports) {
            if (!planned.containsKey(report.id())
                    || observed.putIfAbsent(report.id(), report) != null) {
                // Unknown/duplicate source = inconsistent evidence.
                return new AggregateDecision(Outcome.FAILED,
                        List.copyOf(reports));
            }
        }

        if (observed.size() != planned.size()) {
            // Thực tế cần ghi FAILED reports cho những nguồn chưa được gọi.
            return new AggregateDecision(Outcome.FAILED,
                    List.copyOf(reports));
        }

        int complete = 0;
        boolean anyIncomplete = false;

        for (SourcePolicy policy : planned.values()) {
            SourceReport report = observed.get(policy.id());

            if (report.securityOrIntegrityViolation()) {
                return new AggregateDecision(
                        Outcome.FAILED, List.copyOf(reports));
            }

            boolean sourceComplete = report.state() == Outcome.COMPLETE
                    && report.completionProven();

            if (report.state() == Outcome.COMPLETE
                    && !report.completionProven()) {
                // Bản ghi claim COMPLETE mà không có terminal proof.
                return new AggregateDecision(
                        Outcome.FAILED, List.copyOf(reports));
            }

            if (sourceComplete) {
                complete++;
            } else {
                anyIncomplete = true;
                if (policy.required()) {
                    return new AggregateDecision(
                            Outcome.FAILED, List.copyOf(reports));
                }
            }
        }

        if (complete < minimumCompleteSources) {
            return new AggregateDecision(
                    Outcome.FAILED, List.copyOf(reports));
        }
        if (!anyIncomplete) {
            return new AggregateDecision(
                    Outcome.COMPLETE, List.copyOf(reports));
        }
        return new AggregateDecision(
                partialAllowed ? Outcome.PARTIAL : Outcome.FAILED,
                List.copyOf(reports));
    }
}
```

Dùng:

```java
var policy = Map.of(
        "orders", new SourcePolicy("orders", true),
        "payments", new SourcePolicy("payments", true),
        "inventory", new SourcePolicy("inventory", false));

var evidence = List.of(
        new SourceReport("orders", Outcome.COMPLETE,
                true, false, 3, List.of()),
        new SourceReport("payments", Outcome.COMPLETE,
                true, false, 1, List.of()),
        new SourceReport("inventory", Outcome.FAILED,
                false, false, 0, List.of("UPSTREAM_TIMEOUT")));

AggregateDecision result =
        AggregationReducer.decide(policy, evidence, true, 2);

// result.outcome() == Outcome.PARTIAL
```

**Giới hạn mẫu:** `completionProven` là kết quả của tầng fetch/validation, không phải boolean do HTTP client tùy ý đặt sau response 200. Mẫu reducer chưa kiểm tra snapshot lag, requested ID coverage, duplicate domain keys hoặc dữ liệu có thực sự sử dụng được; các điều kiện đó phải được **validate trước** và chuyển thành report FAILED/violation phù hợp. `minimumCompleteSources` là policy của operation (ở đây 2), không phải threshold ngẫu nhiên “quá nửa”.

Với dữ liệu thực, `SourceReport` nên có typed error code, safe trace reference, `pagesFetched`, expected/covered IDs, snapshot/asOf, `nextCursorStoredInternally` và budget consumed. Không log toàn bộ cursor nếu nó chứa thông tin nhạy cảm.


## 11. JDK `HttpClient`: đọc một page có giới hạn, không coi `200` là đủ

Với Java 17+, `HttpClient` cung cấp transport, TLS, HTTP/2, request timeout, connection reuse; việc **kiểm tra schema, cursor và completeness** vẫn thuộc ứng dụng. Ví dụ dùng Jackson 2.x (cần dependency và phiên bản hỗ trợ Java records).

```java
import java.util.List;

record OrderDto(String id, String accountId) {}

record OrdersPage(
        List<OrderDto> items,
        Boolean hasMore,
        String nextCursor,
        String snapshotId) {}
```

Tạo client dùng chung theo approved provider origin, không tạo một client/connection pool mới cho từng page:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

Một page fetcher với **byte cap trước khi materialize JSON**:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

final class JdkOrdersPageFetcher {
    private static final int MAX_JSON_BYTES = 1024 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;

    JdkOrdersPageFetcher(HttpClient http, ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    OrdersPage fetch(String cursor, int pageSize)
            throws IOException, InterruptedException {

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Unsafe page size");
        }

        // Host/path cố định do ứng dụng phê duyệt.
        // Cursor opaque chỉ được đưa vào query parameter đã encode.
        String query = "limit=" + pageSize +
                (cursor == null ? "" : "&cursor=" + URLEncoder.encode(
                        cursor, StandardCharsets.UTF_8));
        URI uri = URI.create(
                "https://orders.partner.example/v1/orders?" + query);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException("Upstream page status: "
                        + response.statusCode());
            }

            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("")
                    .toLowerCase(Locale.ROOT);
            if (!contentType.startsWith("application/json")) {
                throw new IOException("Unexpected page content type");
            }

            String coding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!coding.equalsIgnoreCase("identity")) {
                throw new IOException("Unsupported content encoding");
            }

            long announced = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1L);
            if (announced > MAX_JSON_BYTES) {
                throw new IOException("Page Content-Length too large");
            }

            byte[] boundedBody = readLimited(body, MAX_JSON_BYTES);
            OrdersPage page =
                    json.readValue(boundedBody, OrdersPage.class);

            if (page == null || page.items() == null
                    || page.hasMore() == null) {
                throw new IOException("Invalid pagination schema");
            }
            if (page.hasMore() &&
                    (page.nextCursor() == null
                     || page.nextCursor().isBlank())) {
                throw new IOException("Missing next cursor");
            }
            return page;
        }
    }

    private static byte[] readLimited(InputStream input, int maxBytes)
            throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n > maxBytes - out.size()) {
                throw new IOException("Page body exceeds byte quota");
            }
            out.write(buffer, 0, n);
        }
        return out.toByteArray();
    }
}
```

**Đây mới là một bước lấy page**, chưa phải một nguồn COMPLETE. Tầng trên cần gọi tiếp khi `hasMore=true`, kiểm tra cursor loop/snapshot/account và cuối cùng xác nhận terminal. Một trang JSON lỗi vì schema hoặc account mismatch không nên bị biến thành “page rỗng”. 

Phạm vi timeouts: `HttpRequest.timeout` với `BodyHandlers.ofInputStream()` không được coi là deadline tuyệt đối cho toàn bộ thời gian ứng dụng đọc `InputStream`; tầng điều phối cần deadline/source budget và cơ chế cancel/close đã kiểm thử. Ngoài ra, `Content-Length` chỉ giúp từ chối sớm; `readLimited` mới đếm bytes thực. Một proxy/transport có thể tự giải nén, nên phải xác minh counter đang đo encoded hay decoded bytes.

### Tách status, transport và protocol errors

Một `IOException` từ mạng chập chờn có thể retry ngắn hạn; `IOException` do JSON/schema invalid thì không nên retry như lỗi kết nối. Mẫu trên dùng `IOException` để ngắn gọn, nhưng production nên có các loại lỗi riêng: `UPSTREAM_TRANSPORT`, `UPSTREAM_RATE_LIMITED`, `UPSTREAM_SCHEMA_INVALID`, `PAGINATION_CURSOR_INVALID` và `SOURCE_AUTHORIZATION_DENIED`. Không xây policy chỉ dựa vào message string của exception.

## 12. Spring `RestClient`: thu toàn bộ chuỗi trang và ghi nhận phần thiếu

Với Spring Framework 6.1+ có `RestClient`, có thể tách **fetch page** khỏi **collect pages**. Ví dụ dưới đây chỉ bắt lỗi transport và server tạm thời để tạo source PARTIAL/FAILED; lỗi dữ liệu sai account/snapshot/cursor sẽ là **protocol/security failure** và cần làm aggregate FAILED.

```java
import java.util.List;

record OrdersCollection(
        Outcome state,
        List<OrderDto> verifiedOrders,
        int verifiedPages,
        boolean terminalReached,
        String snapshotId,
        String missingReason) {

    OrdersCollection {
        verifiedOrders = List.copyOf(verifiedOrders);
    }
}
```

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

final class SpringOrdersCollector {
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 10;
    private static final int MAX_ITEMS = 900;

    private final RestClient ordersClient;

    SpringOrdersCollector(RestClient ordersClient) {
        // RestClient có baseUrl cố định, TLS, timeout, pool và token
        // gắn với đúng provider/account. Không nhận absolute URL tùy ý.
        this.ordersClient = ordersClient;
    }

    OrdersCollection collect(String approvedAccountId) {
        List<OrderDto> verified = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        Set<String> requestedCursors = new HashSet<>();
        String cursor = null;
        String snapshot = null;
        int pages = 0;

        for (int i = 0; i < MAX_PAGES; i++) {
            String requestCursor = cursor;

            if (requestCursor != null
                    && !requestedCursors.add(requestCursor)) {
                throw new IllegalStateException(
                        "Pagination cursor loop detected");
            }

            OrdersPage page;
            try {
                page = ordersClient.get()
                        .uri(builder -> {
                            var b = builder.path("/v1/orders")
                                    .queryParam("limit", PAGE_SIZE)
                                    .queryParam("account",
                                            approvedAccountId);
                            if (requestCursor != null) {
                                b.queryParam("cursor", requestCursor);
                            }
                            return b.build();
                        })
                        .retrieve()
                        .body(OrdersPage.class);
            } catch (ResourceAccessException
                    | HttpServerErrorException transientFailure) {

                return new OrdersCollection(
                        pages > 0 ? Outcome.PARTIAL : Outcome.FAILED,
                        verified, pages, false, snapshot,
                        "UPSTREAM_TRANSIENT_ERROR");
            }

            if (page == null || page.items() == null
                    || page.hasMore() == null
                    || page.snapshotId() == null) {
                throw new IllegalStateException(
                        "Invalid upstream page schema");
            }

            if (snapshot == null) {
                snapshot = page.snapshotId();
            } else if (!snapshot.equals(page.snapshotId())) {
                throw new IllegalStateException(
                        "Snapshot changed during pagination");
            }

            if (page.items().size() > MAX_ITEMS - verified.size()) {
                return new OrdersCollection(Outcome.PARTIAL,
                        verified, pages, false, snapshot,
                        "ITEM_BUDGET_EXCEEDED");
            }

            for (OrderDto order : page.items()) {
                if (order == null || order.id() == null
                        || !approvedAccountId.equals(order.accountId())) {
                    throw new SecurityException(
                            "Unexpected account in upstream record");
                }
                if (!ids.add(order.id())) {
                    throw new IllegalStateException(
                            "Duplicate order ID across pages");
                }
                verified.add(order);
            }

            pages++;

            if (!page.hasMore()) {
                if (page.nextCursor() != null
                        && !page.nextCursor().isBlank()) {
                    throw new IllegalStateException(
                            "Contradictory terminal cursor");
                }
                return new OrdersCollection(
                        Outcome.COMPLETE, verified, pages, true,
                        snapshot, null);
            }

            if (page.nextCursor() == null
                    || page.nextCursor().isBlank()) {
                throw new IllegalStateException(
                        "Missing cursor despite hasMore=true");
            }
            cursor = page.nextCursor();
        }

        return new OrdersCollection(
                Outcome.PARTIAL, verified, pages, false, snapshot,
                "PAGE_BUDGET_EXCEEDED");
    }
}
```

**Cách đọc kết quả:** `OrdersCollection.state()==PARTIAL` khi đã có ít nhất một trang hợp lệ nhưng sau đó mạng lỗi hoặc vượt maxPages; nếu Order là REQUIRED thì reducer ở mục 10 sẽ **từ chối toàn aggregation**, chứ không lấy các dòng đã có làm toàn bộ đơn hàng.

Mẫu còn có một điều chỉnh production quan trọng: **maxItems cần kiểm tra trước/giữa quá trình thêm records**, nếu API có thể trả page vượt hạn mức. Ở đây nó trả PARTIAL trước khi thêm trang gây vượt ngân sách. Nếu API còn dữ liệu ở trang tiếp theo, không được tự coi source COMPLETE chỉ vì đã đến maxPages.

### Không bắt mọi exception để "trả dữ liệu được bao nhiêu hay bấy nhiêu"

Code chỉ bắt `ResourceAccessException` và `HttpServerErrorException` nhằm ghi nhận lỗi tạm thời. `401/403`, invalid schema, tenant mismatch, duplicate IDs, cursor loop hoặc snapshot inconsistency **không nên được hạ cấp** thành PARTIAL một cách tự động. Provider có thể quy định `429` là lỗi retryable nhưng phải bắt/classify riêng theo policy và `Retry-After`; ví dụ không cố bao phủ toàn bộ status taxonomy.

Sau bước collect Order IDs mới được gọi Payment batch API. Nếu Payment thiếu bất kỳ required ID nào mà không có explicit terminal state theo contract, `Payment SourceReport` phải là INCOMPLETE/FAILED — không điền `UNPAID`.

### Giới hạn timeout và connection reuse trong Spring

Một `RestClient` cần dùng request factory đúng với JDK/Apache HttpClient transport, cấu hình connect/read/pool timeouts và **absolute source/global deadline**. Đọc nhiều trang tuần tự nghĩa là 10 requests × 3 giây có thể vượt caller SLA nếu không giới hạn tổng; code ví dụ tập trung vào vòng lặp/validator, cần wrap bằng budget/cancellation và retry strategy trong production. Reuse client/pool theo dependency, không tạo RestClient cho mỗi page.

## 13. Spring `WebClient`: chuyển mỗi nguồn thành một outcome trước khi ghép

Với Reactor, `Mono.zip(a, b, c)` **không tự hỗ trợ partial**: nếu một source error, zip thường error và có thể cancel các source khác; nếu một source hoàn tất rỗng (`Mono.empty()`), kết quả zip cũng có thể hoàn tất rỗng. `Mono.zipDelayError` trì hoãn lỗi, nhưng cuối cùng vẫn có thể kết thúc bằng error thay vì trả một `AggregateDecision` có coverage.

Cách an toàn cho aggregation có PARTIAL contract là **materialize mỗi nguồn thành một `Mono<SourceReport>` không rỗng và không biến lỗi dự kiến thành pipeline fatal**, sau đó mới zip/merge. Các lỗi security/integrity bất thường phải được phân loại là **FAILED toàn operation**, không “nuốt” bằng default value.

### Mẫu mã cho một lần fan-out với budgets

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeoutException;

import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

interface SourceService {
    Mono<SourceReport> orders();     // Bao gồm kiểm tra hết trang.
    Mono<SourceReport> payments();   // Bao gồm coverage theo ID.
    Mono<SourceReport> inventory();  // Optional enrichment.
}

final class ReactiveAggregator {
    private final SourceService sources;

    ReactiveAggregator(SourceService sources) {
        this.sources = sources;
    }

    static SourceReport timedOut(String name) {
        return new SourceReport(name, Outcome.FAILED,
                false, false, 0, List.of("UPSTREAM_TIMEOUT"));
    }

    static SourceReport transportFailed(String name) {
        return new SourceReport(name, Outcome.FAILED,
                false, false, 0, List.of("UPSTREAM_TRANSPORT"));
    }

    Mono<AggregateDecision> aggregate() {
        // Những budgets nhỏ hơn global deadline để chừa thời gian merge.
        Mono<SourceReport> order = sources.orders()
                .timeout(Duration.ofMillis(2800))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(timedOut("orders")))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(transportFailed("orders")))
                .defaultIfEmpty(transportFailed("orders"));

        Mono<SourceReport> payment = sources.payments()
                .timeout(Duration.ofMillis(2400))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(timedOut("payments")))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(transportFailed("payments")))
                .defaultIfEmpty(transportFailed("payments"));

        Mono<SourceReport> stock = sources.inventory()
                .timeout(Duration.ofMillis(1800))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(timedOut("inventory")))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(transportFailed("inventory")))
                .defaultIfEmpty(transportFailed("inventory"));

        Map<String, SourcePolicy> plan = Map.of(
                "orders", new SourcePolicy("orders", true),
                "payments", new SourcePolicy("payments", true),
                "inventory", new SourcePolicy("inventory", false));

        return Mono.zip(order, payment, stock)
                .map(tuple -> AggregationReducer.decide(plan,
                        List.of(tuple.getT1(), tuple.getT2(),
                                tuple.getT3()),
                        true, 2))
                // Đây là final guard; nếu global timeout xảy ra trước
                // mọi SourceReport, không được tự phát minh PARTIAL.
                .timeout(Duration.ofSeconds(4));
    }
}
```

**Cảnh báo mô hình phụ thuộc:** Mẫu chỉ minh họa điều phối ba publishers **độc lập**. Nếu Payments/Inventory cần Order IDs, không được gọi cùng lúc trước khi biết IDs. Thay bằng:

```java
// Pseudocode reactive: Order phải được chứng minh đầy đủ trước.
ordersService.fetchComplete()
    .flatMap(orders ->
        Mono.zip(
            paymentService.lookupAll(orders.orderIds()),
            inventoryService.lookupAll(orders.skuIds())
        )
        .map(pair -> evaluateCoverageAndJoin(orders, pair))
    );
```

Đoạn thứ hai là **pseudocode**, không phải Java có đủ declarations. Ý tưởng là fan-out **sau khi** có tập keys chuẩn để kiểm tra coverage. Nếu Order FAIL, không phát Payment/Inventory với IDs không đáng tin.

### Nhiều điểm dễ mắc lỗi Reactor

1. Nếu source thực sự trả `Mono.empty()` vì downstream gửi 204/trống, **không** âm thầm coi source COMPLETE với danh sách rỗng. Chuyển thành một outcome có ý nghĩa theo contract, hoặc FAILED khi body bắt buộc.
2. Nếu sources tự trả `SourceReport.PARTIAL` (đã lấy 2/3 pages), preserve validated prefix và missing reason; đừng overwrite bằng generic timeout report sau đó nếu không có cách phân biệt.
3. Các nguồn có `401/403`, schema invalid hoặc tenant mismatch không được hạ cấp thành optional timeout. Những exceptions không được nhận diện ở ví dụ sẽ tiếp tục làm `Mono.zip` fail, cần error mapper ở boundary để trả một response FAILED an toàn.
4. Nếu global `timeout` xảy ra, Reactor cancel subscribers; mặc định **không có đủ báo cáo** để tự phát PARTIAL. Muốn trả PARTIAL lúc deadline, cần phối hợp thu thập những source outcomes đã hoàn tất theo cơ chế có deadline và xác định minimum coverage, không chỉ thêm `onErrorReturn(PARTIAL)`.
5. `zipDelayError` chỉ giúp nhận các lỗi muộn; không bảo đảm có value khi một source rỗng. Mô hình **typed per-source outcome** đơn giản hơn để giữ evidence.
6. Với danh sách N endpoints, dùng `Flux.fromIterable(sources).flatMap(fetcher, concurrency)` hoặc `concatMap` theo policy; giới hạn concurrency, max items và memory, không tạo `Mono.zip` với hàng chục nghìn requests.
7. Không gọi `block()` trong event-loop; không deserialize/merge JSON rất lớn trực tiếp trên Netty threads.
8. Cần timeouts ở pool acquire/connect/TLS/read và pipeline absolute deadline; chỉ `Mono.timeout` ở lớp ngoài không ngăn một parser CPU-bound đồng bộ vô hạn.

Trong source service, nếu dùng `WebClient.retrieve().bodyToMono(Page.class)`, cần phân loại `WebClientResponseException` và `WebClientRequestException`; đọc error body với byte cap, không log raw header Authorization hoặc body. `exchangeToMono` hữu ích khi cần kiểm soát riêng `200`, `404` hợp lệ, `429` và headers/cursor. Phần còn lại của aggregator chỉ tiêu thụ **typed reports đã được kiểm chứng**, không phụ thuộc transport.

### State và data phải đi cùng nhau trong reactive code

Một code path nguy hiểm:

```java
// SAI: biến lỗi HTTP thành collection rỗng rồi zip thành công.
Mono<List<OrderDto>> orders = callOrders()
        .onErrorReturn(List.of());
```

Nếu upstream không trả dữ liệu, kết quả là UNKNOWN, không phải nguồn có 0 orders. Hãy trả `SourceReport(FAILED, reason=UPSTREAM_TIMEOUT)` hoặc propagated failure, sau đó reducer quyết định.


## 14. Không để aggregation phá ranh giới security, cache và observability

Một aggregator thường giữ nhiều credentials: mỗi downstream có access token, API key, client cert hoặc cookie riêng. Tập dữ liệu tổng hợp lại càng nhạy cảm vì kết hợp thông tin từ nhiều hệ thống.

### Identity và quyền truy cập phải ràng buộc với từng nguồn

| Rủi ro | Phòng vệ |
| --- | --- |
| Caller chọn `tenantId`/`accountId` không thuộc mình | Kiểm tra authorization **trước** khi lập aggregation plan |
| Token Payment gửi sang Inventory host | Chọn provider-specific HTTP client/registration; không có interceptor Bearer toàn cục |
| Follow `next` link tuyệt đối sang host tùy ý | Chỉ chấp nhận approved origin/route; kiểm tra redirects, DNS/SSRF |
| Cursor chứa internal IDs/credentials | Lưu nội bộ có TTL/encryption theo policy; redact khỏi logs/metrics |
| Aggregation ghép ID của accounts khác nhau | Key theo provider/account/entityType/entityId và kiểm tra response identity |
| Cache kết quả PARTIAL dưới key của COMPLETE | Lưu riêng theo outcome, coverage, snapshot và policy hoặc dùng `no-store` |
| PARTIAL response bị chuyển sang client không hiểu coverage | API versioning/feature negotiation; fail closed khi caller yêu cầu strict |
| Upstream error body chứa token/PII | Chặn body size, sanitize error code và log redaction |
| Một tenant mở hàng nghìn fan-out calls | Rate limit, bulkhead, maxPages, maxItems và concurrency quota |

**Không chia sẻ cache của aggregation** chỉ theo URI và query khi response có dữ liệu theo tenant/user. Một kết quả PARTIAL còn có thêm yêu cầu: nó không được dùng để trả lời một request sau vốn yêu cầu **COMPLETE**, dù ETag hoặc TTL chưa hết. Với snapshot reports phục vụ quyết toán, có thể lựa chọn `Cache-Control: no-store` cho cả COMPLETE và PARTIAL theo policy nghiệp vụ.

### Dữ liệu stale là một trục khác với dữ liệu thiếu

```json
{
  "outcome": "COMPLETE",
  "freshness": "STALE",
  "asOf": "2026-12-11T08:00:00Z",
  "consistency": "BEST_EFFORT"
}
```

Ví dụ có thể là **đã thu đủ** toàn bộ items của bản snapshot hôm trước, nhưng không phải dữ liệu “hiện tại”. Ngược lại:

```json
{
  "outcome": "PARTIAL",
  "freshness": "FRESH",
  "consistency": "BOUNDED_STALENESS",
  "coverage": {"missingSources": ["inventory"]}
}
```

Nó mới nhưng thiếu Inventory. Một response vừa thiếu vừa stale phải thể hiện **cả hai**. Không dùng `updatedAt` hoặc `fresh=true` để ngầm tuyên bố hoàn tất.

### Quan sát tập trung vào completeness evidence

| Metric/span attribute | Mục đích |
| --- | --- |
| `aggregation.outcome` | COMPLETE/PARTIAL/FAILED |
| `aggregation.partial_accepted` | Mức caller cho phép partial |
| `aggregation.required_source_missing` | Vì sao không thể phục vụ kết quả bắt buộc |
| `aggregation.source.state` | Trạng thái từng dependency |
| `aggregation.source.pages_fetched` | Số trang xác nhận thành công |
| `aggregation.source.terminal_verified` | Đã thấy/kiểm tra EOF pagination |
| `aggregation.source.records_validated` | Số records hợp lệ |
| `aggregation.source.records_missing` | Coverage theo expected IDs |
| `aggregation.source.snapshot_mismatch` | Phát hiện trộn versions |
| `aggregation.source.cursor_loop` | Phát hiện token lặp |
| `aggregation.deadline_exceeded` | Hết global/per-source budget |
| `aggregation.retry_attempts` | Retry amplification |
| `aggregation.fanout_inflight` | Concurrency/pool pressure |
| `aggregation.merge_conflict` | Duplicate/conflicting IDs |

Đây là **tên minh họa** cho instrumentation nội bộ, không phải bộ metric chuẩn tự động của Spring. Dùng labels có cardinality thấp: tên dependency, operation template, outcome, error category. Không đưa raw cursor, email, access token, IDs nhạy cảm hay signed URLs vào metric labels. Trace có correlation ID cho một logical aggregation và spans cho từng source/page; thu thập timeout nguyên nhân chứ không in raw request body.

### Một lỗi phổ biến ở gateway caching

Nếu aggregator trả `HTTP 200` với `outcome=PARTIAL` nhưng CDN phía trước cache như COMPLETE, caller khác có thể xem dữ liệu thiếu là toàn bộ. Với dữ liệu theo tenant hoặc partial output, nên **tắt shared caching**, hoặc thiết kế contract cache key/authorization/Vary và freshness theo chính sách đủ chặt. `HTTP 200` chỉ nói lớp HTTP đã đáp ứng request theo contract, không khiến PARTIAL tự động có semantics cache an toàn.

## 15. Kiểm thử fault injection: một trang lỗi không được biến thành “đã hết dữ liệu”

Test aggregator phải kiểm tra **trạng thái, dữ liệu, metadata coverage, HTTP contract và cleanup**, không chỉ số lượng records. MockWebServer 4.x có thể trả các trang theo thứ tự và mô phỏng HTTP failure.

### Test chuỗi hai trang kết thúc hợp lệ

Ví dụ Java 17+, JUnit Jupiter, Spring RestClient và MockWebServer:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class OrdersPaginationTest {
    @Test
    void completesOnlyAfterVerifiedTerminalPage()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[{"id":"ORD-101",
                                        "accountId":"account-A"}],
                              "hasMore":true,
                              "nextCursor":"c2",
                              "snapshotId":"orders-r41"
                            }
                            """));

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[],
                              "hasMore":false,
                              "nextCursor":null,
                              "snapshotId":"orders-r41"
                            }
                            """));
            server.start();

            var rest = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            OrdersCollection result =
                    new SpringOrdersCollector(rest).collect("account-A");

            assertEquals(Outcome.COMPLETE, result.state());
            assertTrue(result.terminalReached());
            assertEquals(2, result.verifiedPages());
            assertEquals(1, result.verifiedOrders().size());
            var request1 = server.takeRequest();
            var request2 = server.takeRequest();
            assertNull(request1.getRequestUrl()
                    .queryParameter("cursor"));
            assertEquals("c2", request2.getRequestUrl()
                    .queryParameter("cursor"));
        }
    }
}
```

**Lưu ý kiểm thử:** Mỗi lần gọi `takeRequest()` lấy một request khỏi queue. Lưu từng request vào biến trước khi assert headers/query; không gọi lại `takeRequest()` chỉ để đọc thêm một thuộc tính của request đã lấy.

Việc nhận page 2 có danh sách rỗng và `hasMore=false` **vẫn cho COMPLETE**, vì đó là kết thúc hợp lệ. Không nhầm source empty page với timeout hoặc missing data.

### Test trang kế tiếp trả 503

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class IncompleteOrdersTest {
    @Test
    void thirdPageFailureMeansIncompleteSource()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[{"id":"ORD-101",
                                        "accountId":"account-A"}],
                              "hasMore":true,
                              "nextCursor":"c2",
                              "snapshotId":"orders-r41"
                            }
                            """));

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "items":[{"id":"ORD-102",
                                        "accountId":"account-A"}],
                              "hasMore":true,
                              "nextCursor":"c3",
                              "snapshotId":"orders-r41"
                            }
                            """));

            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "1"));
            server.start();

            var rest = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            OrdersCollection result =
                    new SpringOrdersCollector(rest).collect("account-A");

            assertEquals(Outcome.PARTIAL, result.state());
            assertEquals(2, result.verifiedPages());
            assertEquals(2, result.verifiedOrders().size());

            // Nếu Order là REQUIRED, reducer phải quyết định FAILED
            // cho toàn aggregate, không xuất hai orders như toàn bộ.
        }
    }
}
```

Bài test thứ hai kiểm tra source-level PARTIAL; cần thêm test reducer xác nhận **Aggregate FAILED** khi Order là required. Nếu Operation "preview" cho phép missing pages, có thể xây policy khác cho phép PARTIAL với cảnh báo `remainingPagesUnknown=true` và không cung cấp tổng đếm chính xác.

### Test reducer: optional source fail nhưng lõi đầy đủ

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class AggregationReducerTest {
    @Test
    void optionalFailureCanBePartial() {
        var plan = Map.of(
                "orders", new SourcePolicy("orders", true),
                "payments", new SourcePolicy("payments", true),
                "inventory", new SourcePolicy("inventory", false));
        var reports = List.of(
                new SourceReport("orders", Outcome.COMPLETE,
                        true, false, 2, List.of()),
                new SourceReport("payments", Outcome.COMPLETE,
                        true, false, 1, List.of()),
                new SourceReport("inventory", Outcome.FAILED,
                        false, false, 0, List.of("UPSTREAM_TIMEOUT")));

        var decision = AggregationReducer.decide(plan, reports, true, 2);

        assertEquals(Outcome.PARTIAL, decision.outcome());
        assertEquals(Outcome.FAILED,
                AggregationReducer.decide(plan, reports, false, 2)
                        .outcome());
    }
}
```

### Ma trận bắt buộc để tránh false COMPLETE

| Tình huống | Kết quả test cần chứng minh |
| --- | --- |
| Hai pages thành công, trang 2 terminal | Source COMPLETE |
| Page đầu hợp lệ nhưng `hasMore=true` và trang sau timeout | Source PARTIAL, aggregate tùy REQUIRED/OPTIONAL |
| Trả `hasMore=false`, items=[] hợp lệ | COMPLETE empty |
| Page không có `hasMore` theo schema bắt buộc | Invalid/FAILED, không mặc định false |
| `nextCursor` lặp lại | Detect cursor loop, không call vô hạn |
| `hasMore=true` nhưng nextCursor thiếu | Không đánh dấu COMPLETE |
| Chạm maxPages/maxItems còn pages | Truncated/partial, không COMPLETE |
| Snapshot ID đổi ở page 2 | FAILED/integrity violation |
| Cùng order ID lặp giữa pages | Reject hoặc domain-approved dedupe; không tăng count sai |
| Return 200 với user/account khác | Security failure, không trả partial |
| Payment trả 200 nhưng thiếu 2 trong 50 IDs | Unknown IDs; core failed nếu Payment required |
| Payment trả explicit NOT_FOUND theo contract | Coverage hợp lệ, outcome theo business meaning |
| Inventory optional timeout, core complete | PARTIAL nếu contract cho phép |
| Payment required timeout, Inventory healthy | FAILED |
| Không có records do mọi HTTP calls timeout | FAILED, không gọi COMPLETE empty |
| Required sources complete nhưng 0 orders | COMPLETE empty nếu domain coverage hợp lệ |
| 401/403 cho caller hoặc upstream | Không trả success bằng cache/partial mù |
| 429/503 và Retry-After | Backoff hữu hạn, giới hạn source/global deadline |
| Slow trickle response body | Total deadline hủy, giải phóng pool resources |
| HTTP response body vượt cap/JSON malformed | Không dùng records của page đó |
| Nhiều fan-out requests vượt quota | Bulkhead, giới hạn pending/acquire, không memory leak |
| Tắt app giữa page 2 và page 3 | Resume đúng snapshot/cursor hoặc restart sạch |
| Hai async calls hoàn tất out of order | Merge deterministic, không thay sort policy |
| Mono.empty source trong Reactor zip | Không tạo aggregate rỗng coi là thành công |
| Global timeout khi có một số source reports | Không tự phát minh các reports còn thiếu là COMPLETE |
| Partial HTTP 200 được cached bởi intermediary | Không serve như COMPLETE; cache policy phù hợp |
| Missing source report do scheduling failure | Reducer FAILED, không bỏ qua nguồn |

### Test thời gian, concurrency và tài nguyên

Dùng fake clock/virtual time nơi thích hợp; với HTTP network test, dùng MockWebServer throttling/delay và timeouts nhỏ ổn định thay vì sleep dài. Theo dõi active connections/pending acquires, bộ nhớ buffer, thread count và số futures/subscriptions còn chạy sau cancel. Mỗi fault test nên kết thúc bằng một request hợp lệ mới để chứng minh connection pool không kẹt.

## 16. Tình huống thực hành: dashboard và báo cáo đối soát khác policy

Một hệ thống bán hàng lấy 10.000 đơn theo cursor (100 items/page), trạng thái thanh toán theo batch và tồn kho theo SKU. Trong ca trực:

- Order API trả `200` cho 40 pages đầu rồi timeout ở page 41.
- Payment API đã trả đủ trạng thái cho 4.000 order IDs được biết tại thời điểm đó.
- Inventory API trả `503` ở region thứ hai.
- Một dashboard muốn hiển thị **số liệu sơ bộ**; một hệ thống quyết toán muốn tính doanh thu toàn bộ ngày.

### Nếu nghiệp vụ là quyết toán

Order không có terminal evidence, Payment chỉ có coverage cho 4.000 IDs đã biết (không chứng minh là tất cả). Aggregate phải **FAILED** hoặc chuyển sang job PENDING để xử lý tiếp, tuyệt đối không công bố “4.000 đơn/ngày” hoặc doanh thu cuối cùng.

Phải ghi rõ:

```json
{
  "outcome": "FAILED",
  "failureCode": "REQUIRED_PAGE_CHAIN_INCOMPLETE",
  "sources": {
    "orders": {"state": "PARTIAL", "pagesFetched": 40},
    "payments": {"state": "PARTIAL", "coveredKnownIds": 4000},
    "inventory": {"state": "FAILED"}
  }
}
```

Đoạn JSON là **diagnostics nội bộ minh họa**, không nhất thiết được trả trực tiếp trong 5xx response. Quan trọng là không dùng 4.000 records để khẳng định tổng đơn hàng hoặc final revenue.

### Nếu nghiệp vụ là dashboard chấp nhận dữ liệu sơ bộ

Có thể thiết kế **một contract riêng** `GET /v1/order-preview` với outcome PARTIAL được cho phép khi Order pages bị ngắt, điều kiện có validated prefix và hiển thị rõ:

- `countObserved=4000` (không đặt tên `totalOrders=4000`).
- `hasMore=UNKNOWN` hoặc `remainingPagesUnknown=true`.
- `aggregateRevenue=null` nếu không đủ căn cứ.
- `paymentCoverage="KNOWN_PREFIX_ONLY"`.
- `missingSources=["inventory"]`.
- `asOf/snapshotId` và thời điểm kết thúc attempt.
- Trình bày **"Dữ liệu sơ bộ; chưa đủ trang"**, không gửi kết quả sang hệ thống quyết toán.

**Không** chỉ đổi cờ `required=false` ở runtime mà giữ tên API cũ; nên version/định nghĩa rõ preview contract để caller không vô tình nhận semantics mới.

### Các bước xử lý sau sự cố

1. Xác định Order source có snapshot/cursor vẫn hợp lệ để tiếp tục không; nếu cursor hết hạn, restart theo snapshot policy.
2. Phân loại timeout/503 từ network, rate limiting hoặc server; không retry mọi pages từ đầu ngay khi một page lỗi.
3. Bảo vệ quota: max pages/items/bytes, concurrency và retry budget; giới hạn thời gian job.
4. Kiểm tra việc Payment lookup dựa trên **đúng** order IDs đã được xác nhận, không trộn IDs từ versions khác nhau.
5. Nếu cần dữ liệu quyết toán cuối, sử dụng export/job snapshot bất biến do provider hỗ trợ thay vì quét live pages không nhất quán.
6. Quan sát page coverage, missing IDs, cursor errors, retries, timeouts và số lần partial/failed; lưu evidence để audit.
7. Tách API policy dashboard (preview có giới hạn) với API policy quyết toán (strict all-or-nothing).

### Bài tập vận dụng

Giả sử một dashboard chỉ có một required source Orders và một optional source Recommendations. Orders trả complete-empty (0 records, `hasMore=false`), Recommendations timeout. Nếu hợp đồng cho phép partial và recommendations được hứa trong response, **kết quả là PARTIAL với 0 items**, không phải FAILED. Vì nguồn critical đã chứng minh rỗng hợp lệ, không có vấn đề thiếu orders; thiếu phần recommendations phải được ghi rõ. Nếu recommendations vốn nằm ngoài completeness scope, có thể COMPLETE với `degraded=true`, tùy contract đã công bố trước.

## 17. Câu hỏi tự kiểm tra

1. Vì sao ba HTTP 200 từ ba services không tự chứng minh aggregate COMPLETE?
2. Một API trả `items=[]`, `hasMore=false` hợp lệ là EMPTY COMPLETE hay FAILED?
3. Nếu trang 1 thành công nhưng trang 2 timeout, có được trả danh sách trang 1 như toàn bộ không?
4. Khác nhau giữa trạng thái một HTTP attempt, một page và cả source là gì?
5. Cần ít nhất những chiều coverage nào để tổng hợp order, payment và inventory?
6. Khi Payment API thiếu 2 trong 50 requested IDs, có thể tự gán 2 đơn `UNPAID` không?
7. Vì sao 50 response items không chứng minh cover đủ 50 IDs?
8. Nếu cursor lặp lại, tại sao không thể tiếp tục cho đến maxPages rồi đánh dấu complete?
9. Offset pagination trên dữ liệu đang thay đổi có thể gây gap/duplicate như thế nào?
10. Snapshot ID đổi giữa hai pages có còn chứng minh cùng dataset không?
11. Lỗi optional Inventory với Order+Payment complete dẫn đến outcome gì nếu partial được phép?
12. Required Payment timeout dẫn đến outcome gì theo policy quyết toán?
13. Tại sao HTTP `206 Partial Content` không phù hợp để mô tả 2 trong 3 services đã đáp ứng?
14. Nếu API contract trả HTTP `200` với `outcome=PARTIAL`, caller phải làm gì?
15. `202 Accepted` khác PARTIAL đã hoàn tất như thế nào?
16. Tại sao `Mono.zip` không tự trả đầy đủ reports khi một nguồn `Mono.empty()` hoặc error?
17. Cách biểu diễn nguồn timeout trong reactive flow mà không thay nó bằng mảng rỗng?
18. Global timeout xảy ra trước khi mọi source báo kết quả có cho phép suy đoán sources còn lại COMPLETE không?
19. Khi nào nên chọn job/export snapshot thay vì quét live pagination?
20. Vì sao không nên cache một PARTIAL dưới cùng key với COMPLETE?
21. Vì sao `freshness=STALE` và `outcome=PARTIAL` là hai thuộc tính riêng?
22. Tại sao cursor, ETag hoặc token của nguồn không nên làm high-cardinality metric label?
23. Khi GET page được retry, các giá trị nào cần giữ cố định?
24. Nếu response có accountId khác tenant được ủy quyền, có được degrade thành partial không?
25. Cần kiểm thử gì ngoài status để xác nhận các connections/futures không leak sau cancel?

**Gợi ý trả lời:** (1) Chưa chứng minh đã duyệt hết pages hoặc join coverage. (2) COMPLETE empty. (3) Không, trừ preview contract công bố PARTIAL. (4) Attempt mô tả một request, page chứng minh một segment, source chứng minh cả phạm vi. (5) Source, pages, IDs, snapshot và validity. (6) Không, UNKNOWN. (7) Có thể trùng ID và thiếu ID khác. (8) Cursor loop là invalid protocol. (9) Chèn/xóa giữa trang thay vị trí offsets. (10) Không. (11) PARTIAL nếu nằm trong promised coverage. (12) FAILED. (13) 206 dùng cho Range. (14) Tôn trọng coverage/missing, không xử lý như complete. (15) Pending xử lý chưa xong. (16) Zip cần values; errors/cancellation không tạo outcome tự động. (17) SourceReport FAILED với typed reason. (18) Không. (19) Khi cần snapshot/consistency mạnh hoặc dataset rất lớn. (20) Dữ liệu thiếu có thể bị hiểu nhầm là đầy đủ. (21) Độ cũ và độ đầy đủ độc lập. (22) Rò dữ liệu/cardinatility. (23) Identity, cursor/snapshot, filter, deadline budget. (24) Không, security FAILED. (25) Kiểm tra pool slots, active streams, thread/buffer/file cleanup và request lành sau lỗi.

## 18. Checklist triển khai và tài liệu tham khảo

### Checklist trước khi phát hành aggregator

- [ ] Công bố rõ **scope**: nguồn cần gọi, trang cần duyệt, entity IDs phải join và consistency mode.
- [ ] Mỗi nguồn có trạng thái `COMPLETE/PARTIAL/FAILED` riêng; không chỉ trả List/items.
- [ ] Phân biệt `COMPLETE empty` với `FAILED unknown`; không biến timeout thành `List.of()`.
- [ ] REQUIRED/OPTIONAL, minimum usable coverage và partial policy được chọn **trước HTTP calls**.
- [ ] Source COMPLETE có bằng chứng terminal pagination/ID coverage hợp lệ; không suy ra từ HTTP 200.
- [ ] Với cursor pagination, chặn loops, missing next, inconsistent hasMore, maxPages/maxItems và snapshot mismatch.
- [ ] Với offset pagination, đánh giá khả năng bỏ/trùng records khi dataset biến động.
- [ ] Định nghĩa sort/dedupe/join keys và phát hiện missing/extra/duplicate IDs theo provider/account.
- [ ] Không thay UNKNOWN payment/stock bằng số 0 hoặc false; không dùng default values che lỗi.
- [ ] Kiểm tra tenant/authorization/response identity trước khi merge; security violation → FAILED.
- [ ] Ghi outcome, source coverage, missing reason, consistency và freshness metadata trong response contract.
- [ ] Chỉ dùng HTTP 200 cho PARTIAL khi callers hỗ trợ contract; **không lạm dụng 206**.
- [ ] Với FAILED, chọn 502/503/504/4xx theo semantics; có thể dùng RFC 9457 Problem Details.
- [ ] Không dùng 202 để giả định job đã hoàn tất; có operation/status URL nếu chạy nền.
- [ ] Áp global deadline với budget per-source/page/attempt/retry/backoff, chừa thời gian merge.
- [ ] Có connection pool limits, bulkhead, bounded fan-out, max items/bytes và cancellation cleanup.
- [ ] Không retry lỗi dữ liệu/ủy quyền/cursor loop như lỗi mạng tạm; giữ snapshot/cursor đúng khi retry.
- [ ] Tách per-source HTTP adapters với source report validation, rồi mới chạy policy reducer.
- [ ] Với Reactor, materialize expected errors thành typed outcomes **trước khi zip**; kiểm soát Mono.empty và unexpected fatal errors.
- [ ] Không cache PARTIAL như COMPLETE; bảo vệ auth/cookies, quota và cache partition theo tenant.
- [ ] Ghi metrics outcomes, source timeouts, pages completed, missing IDs, version mismatch, pool usage mà không lộ tokens/cursors.
- [ ] Test empty-vs-unknown, required-vs-optional, cursor loop, trang cuối, maxPages, 401/403, 429/503, snapshot, duplicate IDs và partial contract.
- [ ] Kiểm tra cancel/timeout giải phóng HTTP connections, DataBuffers, futures và resource permits.
- [ ] Tách preview policy (có thể partial) với quyết toán/all-or-nothing policy (must complete).

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — GET, 200/202/206, 502/503/504 và HTTP request semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — machine-readable error responses và extension fields.
- [RFC 4918 — HTTP Extensions for Web Distributed Authoring and Versioning](https://www.rfc-editor.org/rfc/rfc4918) — ngữ cảnh gốc của HTTP 207 Multi-Status.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache validation, reuse và các ràng buộc shared/private response.
- [Java SE — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP/2, timeout, connection reuse, request execution.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — bounded streaming và lifetime của response bodies.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, error handling và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP response, status mapping, body decoding.
- [Reactor Core — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html) — zip, zipDelayError, timeout, onErrorResume và Mono.empty.
- [Reactor Core — FAQ](https://projectreactor.io/docs/core/release/reference/faq.html) — cách zip xử lý nguồn empty và các lỗi thường gặp.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — timeouts, pooling và giới hạn concurrency.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — giả lập HTTP errors, slow responses và các trang giả để kiểm thử.
- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — hạn chế follow URLs/cursors và kiểm soát outbound destinations.
