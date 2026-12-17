# Kiểm thử retry, timeout, lỗi xác thực và kết quả đến muộn

## 1. Vì sao một phản hồi HTTP về muộn có thể nguy hiểm hơn một lỗi mạng?

Ứng dụng di động **Sổ tay hiện trường** cho người dùng tìm kiếm ghi chú, cập nhật bản nháp và đồng bộ báo cáo trên Android/iOS. Khi người dùng gõ `“điện”` rồi nhanh chóng đổi thành `“nước”`, request tìm `“nước”` có thể về trước request `“điện”`. Nếu màn hình áp kết quả theo thứ tự **nhận phản hồi** thay vì **truy vấn người dùng còn muốn xem**, danh sách sẽ bị quay lại “điện” dù ô tìm kiếm đang ghi “nước”.

Một vấn đề nặng hơn xảy ra khi ứng dụng gửi báo cáo `REPORT-101`, máy chủ đã lưu thành công nhưng phản hồi bị mất. Client nhận `timeout` rồi tự tạo một request POST mới: kết quả là **hai báo cáo**. Nếu tài khoản A vừa đăng xuất và B đăng nhập trong lúc request A còn chạy, callback cũ còn có thể gắn dữ liệu A sang B khi app chỉ dùng biến `currentAccountId` tại thời điểm nhận phản hồi.

Ba lỗi đó bắt nguồn từ cùng một nhầm lẫn: **trạng thái mạng và thời điểm callback không quyết định được tính hợp lệ của một kết quả nghiệp vụ**. Cần biết kết quả thuộc thao tác nào, có thể lặp lại hay không, đã được server xác nhận tới đâu và còn đúng tài khoản/truy vấn/thế hệ giao diện hiện tại không.

Bài thuộc chương **Kiểm thử logic và dữ liệu** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, lưu trữ ngoại tuyến, vòng đời và tác vụ nền; đồng thời đánh giá khi nào dùng giải pháp đa nền tảng. Bài tập trung vào **kiểm thử đúng logic retry, timeout, lỗi xác thực, stale callback và bảo toàn dữ liệu** thay vì chỉ tạo mạng chậm. `SPECIAL_NOTE` được giao rỗng; toàn bộ tài khoản, mã, số và mốc thời gian trong bài là **fixtures đào tạo**.

### 1.1. Mục tiêu cụ thể

Sau bài này, bạn có thể:

1. Phân biệt **một logical operation**, **mỗi network attempt**, **local commit**, **server commit** và **response được client quan sát**.
2. Xây dựng error taxonomy: canceled, DNS/TLS, timeout, 401/403, 409/412, 408, 425, 429, 5xx, invalid response và server business error.
3. Thiết kế retry có **bounded attempt/deadline**, exponential backoff + jitter, tôn trọng `Retry-After`, không busy-loop hoặc retry một side effect không an toàn.
4. Kiểm thử trường hợp **server commit rồi client timeout**, dùng idempotency key/lookup để không tạo duplicate.
5. Kiểm thử **access token hết hạn → refresh single-flight → retry đúng một lần**, và trường hợp refresh fail/invalid_grant/logout/account switch.
6. Ngăn kết quả về trễ ghi đè **query mới**, **bản ghi version mới** hoặc **session tài khoản khác**; biết khi nào hủy network task, khi nào vẫn cần reconcile side effect.
7. Sử dụng **fake clock, scripted transport, deterministic scheduler, repository fixture, local/server snapshot** để kiểm timing và race mà không dùng sleep cứng.
8. Viết unit/contract/integration/device test trên Android Kotlin/coroutines, iOS Swift concurrency/URLSession và backend.
9. Đưa ra test evidence có **attempt count, operation ID, request generation, owner, server record count và state transition** mà không ghi token/bí mật.

### 1.2. Một bộ fixture nhất quán

| Ký hiệu | Ý nghĩa | Bất biến |
|---|---|---|
| `A`, `B` | Hai tài khoản app thử. | Dữ liệu A không xuất hiện trong B. |
| `NOTE-101` | Ghi chú do A sở hữu, local version ban đầu = 3. | Không ghi đè v4 bằng response của v3. |
| `REPORT-101` | Báo cáo tạo bởi A. | Chỉ tạo một record cho một logical create operation. |
| `OP-301` | Logical operation tạo `REPORT-101`, có idempotency key cố định. | Mọi attempt cùng operation dùng cùng key/payload/owner. |
| `Q-401` | Truy vấn tìm kiếm `“điện”`. | Kết quả chỉ áp khi query còn hiện hành. |
| `Q-402` | Truy vấn `“nước”` bắt đầu sau `Q-401`. | Q-401 không được ghi đè Q-402. |
| `AT-A1`, `AT-A2` | Access token thử cũ/mới của A. | Token không đi vào logs. |
| `RT-A1` | Refresh token thử của A. | Không gửi sang account B. |
| `t=0` | Mốc đồng hồ giả/virtual time. | Không phải thời gian thực của OS. |

Backend sandbox giả định có `POST /reports` với idempotency key, `GET /operations/{id}` (account-scoped), `GET /notes/{id}`, API refresh phiên và khả năng cố ý trả lỗi/trễ. Fixtures **không** chứng minh những API ấy có sẵn trong sản phẩm thật; đó là **hợp đồng được đưa vào bài để làm rõ tính đúng đắn**.

### 1.3. Những bất biến không được đánh đổi

~~~text
I1  Exactly one report per logical OP-301 on backend.
I2  No "Synced" until server confirms commit or existing result.
I3  No report A visible/committed in B session.
I4  Q-401 cannot replace visible results of newer Q-402.
I5  Stale version 3 response cannot overwrite confirmed version 4.
I6  A failed refresh never triggers an endless 401 -> refresh loop.
I7  Retry respects deadline/budget, cancellation, auth and Retry-After.
I8  Local unsynced data survives retry/timeout/process restart.
~~~

## 2. Từ một thao tác người dùng đến nhiều lần thử mạng

### 2.1. Không dùng từ “request” cho ba khái niệm khác nhau

| Đối tượng | Ví dụ | Thời hạn/định danh |
|---|---|---|
| **Logical operation** | “Tạo REPORT-101” khi user nhấn Gửi đúng một lần. | `OP-301` bền qua retry và restart. |
| **Network attempt** | Lần POST thứ nhất, thứ hai với cùng `OP-301`. | Attempt index tăng; có timeout riêng. |
| **Server side effect** | Backend lưu record mới. | Xảy ra tối đa một lần theo idempotency contract. |
| **Client observation** | UI nhận response 201/200, 409, timeout. | Có thể không xảy ra dù server đã commit. |

### 2.2. Bốn trạng thái outcome nên tách

- **ConfirmedSuccess:** backend đã xác nhận record; local có đủ dữ liệu/owner để mark Synced.
- **ConfirmedFailure:** lỗi cuối cùng đủ bằng chứng rằng mutation không được chấp nhận (ví dụ validation 422 trước commit theo contract).
- **UnknownOutcome:** timeout, mất ACK, canceled sau khi gửi, process death; backend **có thể đã thực hiện**.
- **RetryScheduled/NeedsReconciliation:** chưa có xác nhận cuối; giữ durable operation, query endpoint hoặc retry an toàn.

`Timeout` là một **kết quả quan sát của client**, không tự bằng `ConfirmedFailure`. Tương tự, một callback đến muộn từ request bị hủy không chứng minh server chưa commit.

### 2.3. Sơ đồ cơ bản

~~~mermaid
sequenceDiagram
    participant U as Người dùng A
    participant APP as App/outbox
    participant API as Backend
    U->>APP: Gửi REPORT-101 một lần
    APP->>APP: Persist OP-301 + idempotency key
    APP->>API: POST /reports (attempt 1, key OP-301)
    API->>API: Commit R-101 atomically
    API--xAPP: ACK lost; client times out
    APP->>APP: UnknownOutcome, giữ OP-301
    APP->>API: GET /operations/OP-301 hoặc retry cùng key
    API-->>APP: Confirm same server record R-101
    APP->>APP: Mark Synced once
~~~

### 2.4. Một attempt thành công về HTTP vẫn có thể thất bại về nghiệp vụ

HTTP 200 có thể chứa payload không đúng schema, account, requested revision hoặc server trả trạng thái `pending`. Unit/contract test phải kiểm **parse, validation, owner, revision và business outcome** chứ không chỉ `statusCode in 200..299`. Ngược lại HTTP 409 có thể là tín hiệu **operation đã tồn tại** theo một API idempotency contract; không mặc nhiên retry vô hạn.

## 3. State machine của một thao tác có retry

### 3.1. Mô hình domain

~~~mermaid
stateDiagram-v2
    [*] --> LocalCommitted
    LocalCommitted --> Eligible: Schedule attempt
    Eligible --> InFlight: Transport started
    InFlight --> Confirmed: Valid server ACK / reconciliation
    InFlight --> WaitingRetry: Retryable error within budget
    InFlight --> NeedsAuth: 401 with recoverable session
    InFlight --> NeedsReconciliation: Timeout after possible commit
    InFlight --> Rejected: Nonretryable business failure
    InFlight --> CanceledByUser: User explicitly cancels
    WaitingRetry --> Eligible: Clock + constraints allow
    NeedsAuth --> Eligible: Refresh single-flight succeeded
    NeedsAuth --> AuthRequired: Refresh invalid/revoked
    NeedsReconciliation --> Confirmed: Server finds operation
    NeedsReconciliation --> Eligible: Safe idempotent retry
    Confirmed --> [*]
    Rejected --> [*]
~~~

`CanceledByUser` không tự chứng minh side effect server bị rollback; nếu transport đã gửi request, durable operation có thể cần reconcile để biết kết quả. Không để state machine “Canceled → không còn gì trên server” nếu chưa có API cancellation được xác minh.

### 3.2. Các trường thông tin có ích

~~~text
PendingOperation:
  operationId: OP-301
  ownerAccountId: A
  operationGeneration: 7
  requestFingerprint: hash of canonical mutation
  idempotencyKey: stable opaque string
  state: LocalCommitted | InFlight | ...
  attemptCount: integer
  firstSubmittedAtUTC: timestamp
  nextEligibleAtUTC: timestamp or null
  maxAttempts: app policy
  deadlineAtUTC: timestamp or null
  lastErrorCategory: redacted enum
  serverRecordRef: optional server-confirmed ID
~~~

Không persist `Authorization` header/access token hoặc nguyên payload nhạy cảm trong logs; nếu operation phải sống qua restart, lưu payload trong app-private storage được bảo vệ, gắn đúng account và retention policy. `operationGeneration` là một guard trong runtime/session, không thay backend authorization.

## 4. Phân loại lỗi theo hành động tiếp theo

| Tình huống | Có thể retry? | Điều kiện |
|---|---|---|
| Offline/DNS/connect reset | Có khi mạng trở lại. | Bounded, giữ mutation key. |
| TLS certificate invalid | Không “sửa” bằng bỏ kiểm TLS. | Xử lý cấu hình/chứng chỉ an toàn. |
| Timeout trước khi kết nối | Có theo request semantics. | Không giả chắn chắn server chưa commit nếu không biết phase. |
| Timeout sau gửi POST | Chỉ khi idempotent/đối soát được. | Giữ outcome unknown. |
| HTTP 408 | Có thể retry theo chính sách/method semantics. | Bounded, kiểm server outcome nếu mutation. |
| HTTP 425 | Theo server/client early-data semantics. | Không tự retry side effect unsafe, không gửi early data sai. |
| HTTP 429 | Có sau `Retry-After`/policy. | Không busy-loop, áp rate-limit scope. |
| HTTP 500/502/503/504 | Thường transient nhưng side effect có thể đã commit. | Retry safe/idempotent với backoff. |
| HTTP 400/422 | Thường không retry cùng payload. | Chỉnh validation/business input. |
| HTTP 401 | Thử refresh có kiểm soát khi session recoverable. | Không lặp vô hạn. |
| HTTP 403 | Không retry như lỗi mạng. | Phải có thay đổi authorization thực. |
| HTTP 409/412 | Conflict/precondition failure. | Fetch version/reconcile; không ghi đè mù. |
| Request canceled | Không tự retry trái ý user. | Side effect vẫn có thể unknown. |
| Payload parse/schema fail | Không biến thành Offline. | Contract/version handling, telemetry. |

Đây là **mặc định thực tiễn**, không phải quy tắc chỉ phụ thuộc status code; mỗi endpoint phải có **hợp đồng retry/idempotency/authorization** riêng. RFC 9110 phân biệt HTTP method có semantics idempotent (GET, PUT, DELETE… theo định nghĩa) và POST thường không idempotent nếu thiếu hợp đồng bổ sung. Không hiểu nhầm idempotent là “tuyệt đối không có side effect log hoặc audit”.

## 5. Đọc đúng timeout: không phải một đồng hồ duy nhất

### 5.1. Bốn loại đồng hồ

| Mốc | Câu hỏi kiểm thử | Ví dụ |
|---|---|---|
| **Connect timeout** | Có lập được kết nối TCP/TLS đúng hạn? | Host unreachable, handshake treo. |
| **Read/inactivity timeout** | Giữa hai lần nhận dữ liệu có đợi quá lâu? | Header về nhưng body ngừng gửi. |
| **Overall call/request deadline** | Toàn bộ operation attempt có hoàn tất trong hạn? | Server stream rất chậm nhưng cứ gửi từng byte. |
| **Logical operation deadline** | Còn đáng tiếp tục retry thao tác này sau nhiều attempts? | User đã chuyển màn/logout; data validity hết. |

Apple `URLSessionConfiguration.timeoutIntervalForRequest` là khoảng chờ **giữa các lần nhận dữ liệu**, có thể được reset khi dữ liệu mới tới; `timeoutIntervalForResource` khống chế khoảng thời gian tài nguyên tổng thể. Android/OkHttp `connectTimeout`, `readTimeout`, `writeTimeout` và `callTimeout` có semantics khác nhau. **Không** viết “timeout 10 giây” khi test không nói rõ đồng hồ nào.

### 5.2. Ví dụ dễ đánh giá sai

Server trả một chunk 1 KiB mỗi 8 giây, client có `readTimeout=10s`. Tổng tải có thể kéo dài 80 giây mà không vi phạm inactivity timeout. Nếu product cần hạn 30 giây cho **toàn call**, phải có independent deadline/call timeout. Ngược lại một request upload 8 MiB trên mạng chậm có thể hợp lệ nếu product cho phép stream/resume dài hơn.

### 5.3. Client timeout không hủy side effect server

Ngay cả khi socket bị đóng, backend có thể đã commit vào DB. Test cần hai nhánh **timeout trước commit** và **timeout sau commit**. Nếu backend không có endpoint đối soát hoặc idempotency, không thể khẳng định retry POST sẽ an toàn chỉ bằng thêm timeout lớn.

### 5.4. Deadline của một logical operation

~~~text
attempt 1:
  start 0ms, timeout at 4_000ms

backoff:
  1_000ms

attempt 2:
  start 5_000ms, timeout at 9_000ms

logical deadline:
  8_000ms
  -> attempt 2 must respect remaining 3_000ms at start,
     not continue beyond total 8_000ms budget.
~~~

Ví dụ chỉ mô tả một policy: một attempt phải được **cắt theo remaining overall deadline** nếu product có deadline cố định. Không cho rằng OS WorkManager/BGTask đảm bảo callback đúng sát mili-giây; fake clock giúp test logic, device test có biên dao động theo scheduler.

### 5.5. Những điểm cắt cần inject

~~~text
TMO-1  Timeout during DNS resolution.
TMO-2  Timeout during TLS handshake.
TMO-3  Headers received; body stalled.
TMO-4  Stream sends data periodically; total deadline expires.
TMO-5  Server commits then ACK lost.
TMO-6  Client cancels during timeout race.
TMO-7  App backgrounded; process killed before callback.
TMO-8  Retry starts, previous response arrives late.
~~~

**Oracle** không chỉ là error enum. Với `TMO-5`, backend record count và idempotency result là bắt buộc; với `TMO-8`, UI revision và owner phải giữ đúng.

## 6. Idempotency: điều kiện để retry mutation an toàn

### 6.1. HTTP method không giải quyết mọi nghiệp vụ

`GET` thường là safe và idempotent theo semantics chuẩn; `PUT` và `DELETE` idempotent về **intended effect**, nhưng server vẫn có thể log mỗi lần thử và endpoint cụ thể có điều kiện về versions. `POST` tạo báo cáo thường **không idempotent mặc định**: hai request giống nhau có thể tạo hai bản ghi nếu backend không có cơ chế đảm bảo. <https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2>

### 6.2. Contract tạo báo cáo

~~~http
POST /reports HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: OP-301
Content-Type: application/json

{"localId":"REPORT-101","body":"Báo cáo thử","version":3}
~~~

Server phải scope `Idempotency-Key` theo **authenticated owner + operation type + endpoint/payload fingerprint**, bảo vệ concurrency bằng unique constraint/transaction và trả lại **cùng result** khi retry hợp lệ. Nếu cùng key nhưng khác payload, trả lỗi conflict/validation theo contract thay vì tạo mutation khác.

### 6.3. Hợp đồng server gợi ý

| Điều kiện | Hành vi |
|---|---|
| First request, key chưa tồn tại | Validate owner/payload; commit record và idempotency record **atomically**. |
| Same key, same owner, same fingerprint, already committed | Trả cùng logical outcome/server record; không tạo mới. |
| Same key, different payload | Reject conflict; không âm thầm sử dụng payload mới. |
| Same key, account B thay account A | Không trả record A cho B; account binding/permission phải được kiểm. |
| Hai requests cùng key đến đồng thời | DB unique/lock/CAS đảm bảo một commit. |
| Request committed, ACK lost | Retry hoặc query status để nhận lại committed outcome. |
| Idempotency record hết TTL | Hợp đồng nêu rõ cách reconcile bằng persistent business key; không giả retry mãi vẫn safe. |

### 6.4. Key phải được tạo ở đâu?

Tạo **một lần** tại lúc người dùng quyết định mutation, ghi bền cùng local outbox, và reuse sau timeout, radio handover, process restart. Không tạo UUID mới trong mỗi retry loop. Khi user cố ý tạo một báo cáo **khác** với nội dung giống hệt, đó là **logical operation mới** với key mới; không dùng hash nội dung đơn thuần như universal idempotency key.

### 6.5. Không có transactional exactly-once qua mạng

Một client không thể ngăn packet replay hoặc kiểm tra remote commit bằng chỉ một Boolean local. “Exactly once” trong trải nghiệm là **kết quả mong muốn được backend enforce bằng at-most-one business mutation và retry/reconciliation**, không phải bảo đảm TCP/HTTP chuyển mỗi packet đúng một lần. Nếu server chỉ idempotent trong 24 giờ, outbox retry sau 25 giờ cần **reconcile by stable business identifier** hoặc policy thay thế, không mặc định key còn hiệu lực.

## 7. Retry bounded, exponential backoff và jitter

### 7.1. Vì sao không lặp vô hạn?

Một lỗi 503 có thể kéo dài hàng giờ; nếu 10.000 thiết bị cùng retry mỗi giây, ứng dụng tạo **retry storm**, vừa đốt pin/data vừa làm server khó phục hồi. `attemptBudget`, `overallDeadline`, exponential backoff và full/equal jitter giúp phân tán tải. Retry còn phải dừng khi user cancel, session invalid, operation superseded hoặc backend thông báo nonretryable.

### 7.2. Công thức gợi ý

Với attempt index `k=0,1,2,…`, base=1 giây, max=32 giây:

\[
cap_k = \min(32\,000,\ 1\,000\cdot 2^k)\ {\rm ms}.
\]

**Full jitter:** `delay_k` được lấy ngẫu nhiên từ **0 đến `cap_k`** (implementation dùng khoảng [0,cap] hoặc [0,cap) tùy library). Bảng cap:

| k | Cap | Khoảng full jitter |
|---|---:|---|
| 0 | 1.000 ms | 0–1.000 ms |
| 1 | 2.000 ms | 0–2.000 ms |
| 2 | 4.000 ms | 0–4.000 ms |
| 3 | 8.000 ms | 0–8.000 ms |
| 4 | 16.000 ms | 0–16.000 ms |
| 5 trở lên | Tối đa 32.000 ms | 0–32.000 ms |

**Không** coi zero jitter delay là lý do gửi request khi server đã có `Retry-After`, deadline đã hết hoặc WorkManager/OS constraints không cho chạy. `Retry-After`/rate limit floor thắng backoff ngắn hơn.

### 7.3. Kotlin pure function để test được

~~~kotlin
import kotlin.math.min
import kotlin.random.Random

fun fullJitterDelayMs(
    retryIndex: Int,
    random: Random
): Long {
    require(retryIndex >= 0)
    val cappedPower = min(retryIndex, 5)
    val cap = min(32_000L, 1_000L shl cappedPower)
    return random.nextLong(0L, cap + 1L)
}
~~~

Code là **phép tính pure** dùng injected random; chưa có scheduler, `Retry-After`, cancellation hay persist. Cap thực tế cần cấu hình theo API/product. Không dùng random global không thể seed trong test, không khiến unit test phụ thuộc đúng một giá trị ngẫu nhiên.

### 7.4. Test thuộc tính thay vì sleep

- Mọi retry delay ≥0 và ≤cap.
- Cap không vượt 32.000 ms và không giảm khi k tăng.
- Attempt count không vượt budget (ví dụ max 3 attempts **tính cả lần đầu**).
- Khi operation expired/canceled, không có thêm attempt dù timer đã phát.
- Một 403/422 không được schedule backoff.
- Một 429 có `Retry-After` phải tôn trọng thời điểm tối thiểu.

### 7.5. WorkManager không thay logic retry nghiệp vụ

Android WorkManager có `Result.retry()` với backoff tối thiểu 10 giây, hỗ trợ `LINEAR` và `EXPONENTIAL`; mặc định exponential với delay 30 giây theo tài liệu. Khi job có retry budget riêng, tránh **hai tầng** backoff không kiểm soát hoặc worker retry mãi. Background scheduling không đảm bảo chạy đúng deadline thực tế. <https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work>

## 8. HTTP 429 và Retry-After: tách thời gian đủ điều kiện với thời gian thực chạy

### 8.1. Header có hai dạng

Theo HTTP semantics, `Retry-After` có thể là:

~~~http
Retry-After: 60
~~~

để chỉ **delay-seconds**, hoặc:

~~~http
Retry-After: Wed, 21 Oct 2015 07:28:00 GMT
~~~

là **HTTP-date**. Header có thể đi kèm 503/redirect trong những tình huống theo contract chứ không chỉ 429. `429 Too Many Requests` được định nghĩa trong RFC 6585; server có thể không gửi `Retry-After`, khi đó áp policy riêng/limits. Không parse HTTP-date bằng locale device hoặc coi “60” là mili-giây.

### 8.2. Timeline fixture

Giả sử fake clock `t=0ms`, response `429 Retry-After: 60`. Lần tiếp theo **không được gửi trước** `t=60.000ms`. Nếu jitter backoff chọn 2 giây, điều kiện hợp lệ là **max(2s, 60s) = 60s**; attempt mới có thể xảy ra **muộn hơn** do scheduler/battery/network, không đòi chạy đúng t=60.000.

### 8.3. Hàm quyết định đủ điều kiện

~~~kotlin
fun nextEligibleElapsedMs(
    currentElapsedMs: Long,
    backoffMs: Long,
    retryAfterMs: Long?
): Long {
    require(currentElapsedMs >= 0)
    require(backoffMs >= 0)
    require(retryAfterMs == null || retryAfterMs >= 0)
    val enforcedDelay = maxOf(backoffMs, retryAfterMs ?: 0)
    require(enforcedDelay <= Long.MAX_VALUE - currentElapsedMs)
    return currentElapsedMs + enforcedDelay
}

check(nextEligibleElapsedMs(0L, 2_000L, 60_000L) == 60_000L)
check(nextEligibleElapsedMs(10_000L, 4_000L, null) == 14_000L)
~~~

Hàm chưa parse HTTP-date, đồng bộ server time, xử lý clock restart, rate limit theo nhóm account/endpoint hoặc persist deadline qua device reboot. Trong production, elapsed monotonic clock tốt cho delay trong một boot; lịch durable sau restart có thể cần wall time + skew safeguards và reconciliation. **Không lưu đơn vị thời gian mơ hồ** như `retryAt=60`.

## 9. HTTP 401: xác thực lại có kiểm soát, không phải retry mạng

### 9.1. Phân biệt 401 và 403

HTTP **401 Unauthorized** nói request thiếu thông tin xác thực hợp lệ cho protected resource, và server thường kèm `WWW-Authenticate` challenge theo HTTP semantics. Ứng dụng có thể thử **refresh access token** khi biết phiên còn phục hồi được. HTTP **403 Forbidden** nói server hiểu request nhưng từ chối, ví dụ thiếu quyền report/role; refresh token không tự cấp quyền. Một số backend dùng mã 419 hay business-specific “session expired”, nhưng **419 không phải mã trạng thái HTTP tiêu chuẩn**: phải có contract rõ trước khi map.

### 9.2. Một vòng xử lý có giới hạn

~~~text
GET /notes/NOTE-101 with AT-A1
  -> HTTP 401, token expired
  -> SessionCoordinator refreshes with RT-A1 once
  -> receives new AT-A2 for account A
  -> validates current owner/generation and retry eligibility
  -> retries original request ONCE with AT-A2
  -> if 200 and correct version, apply result
  -> if 401 again, stop and require reauthentication
~~~

Không chạy `on401 -> refresh -> retry -> on401 -> refresh` vô hạn. Một retry sau refresh phải giữ **method, operation ID, body fingerprint, idempotency key** và đúng owner; với POST có side effect chưa rõ, 401 được xử lý tùy backend contract (ví dụ middleware từ chối **trước commit**) và không tự gửi mutation mới.

### 9.3. Test hai requests đồng thời cùng bị 401

Nếu `GET /notes` và `GET /projects` cùng bị 401 với token AT-A1, một implementation ngây thơ sẽ refresh RT-A1 hai lần. Với refresh token rotation, request refresh thứ hai có thể làm token đầu tiên không hợp lệ hoặc gây logout/race. **Single-flight refresh** đảm bảo hai caller cùng chờ **một công việc refresh** nếu phiên/credential generation tương ứng còn giống.

~~~mermaid
sequenceDiagram
    participant N as GET Notes
    participant P as GET Projects
    participant AUTH as SessionCoordinator
    participant IDP as Auth server
    N-->>AUTH: 401 using AT-A1
    P-->>AUTH: 401 using AT-A1
    AUTH->>AUTH: Check already-refreshed token or lock
    AUTH->>IDP: Refresh RT-A1 once
    IDP-->>AUTH: AT-A2 (+ rotated RT if applicable)
    AUTH-->>N: Retry with AT-A2
    AUTH-->>P: Retry with AT-A2
~~~

**Oracle**: refresh endpoint được gọi đúng một lần cho generation cũ; các requests retry với token mới và **không lộ token** trong telemetry. Nếu logout trước refresh hoàn tất, kết quả refresh phải bị hủy/bỏ qua theo account generation, không mở lại session đã đóng.

### 9.4. Test access token đã được thay trước khi request vào refresh lock

Một caller nhận 401 với `AT-A1`, nhưng caller khác đã refresh sang `AT-A2`. Trước khi refresh tiếp, coordinator kiểm `tokenUsedByFailedRequest != currentToken` và thử lại bằng current token **theo budget**, không cần refresh lần thứ hai. Test race này riêng vì nó khác “hai requests cùng vào mutex”.

### 9.5. Invalid_grant hoặc refresh token revoked

Nếu auth server trả verified `invalid_grant` hoặc thông báo refresh token không hợp lệ, coordinator cần chuyển sang **AuthRequired** theo contract, xóa secrets tương ứng an toàn và chặn các requests cần auth. Không tự retry `invalid_grant` như 503. Với network timeout của **refresh request**, outcome lại có thể unknown (đặc biệt khi rotation), cần recovery policy/IdP contract; đừng tự kết luận refresh token chắc còn dùng được rồi retry vô hạn.

## 10. Trạng thái xác thực: logout, revoke, offline và giới hạn bảo mật

### 10.1. Auth state machine

~~~mermaid
stateDiagram-v2
    [*] --> Authenticated
    Authenticated --> Refreshing: 401 recoverable
    Refreshing --> Authenticated: Verified tokens and same generation
    Refreshing --> AuthRequired: invalid_grant/revoked
    Refreshing --> TemporarilyUnverified: Timeout/IdP outage
    TemporarilyUnverified --> Authenticated: Reconciled same owner
    TemporarilyUnverified --> AuthRequired: Revocation confirmed
    Authenticated --> SignedOut: User logs out
    Refreshing --> SignedOut: User logs out
    SignedOut --> Authenticated: New explicit login
~~~

`TemporarilyUnverified` không đồng nghĩa backend đã chấp nhận request mới. Một app offline-first có thể cho xem/sửa nháp local theo chính sách, nhưng không gửi lại bằng access token đã revoked hoặc kết quả refresh của phiên cũ.

### 10.2. Logout phải vô hiệu hóa mọi kết quả cũ

Giả sử A logout tại `t=2.000ms`, B login tại `t=2.200ms`, refresh của A kết thúc ở `t=2.500ms`. Không được gọi `tokenStore.save(AT-A2)` vào kho hiện tại của B hay set UI sang A từ callback. Refresh operation cần owner A và generation cụ thể; khi generation không còn current, drop result, release secrets theo policy, không tạo requests mới.

### 10.3. Không tự dùng retry để vượt 403

Một request `GET /notes/NOTE-101` với session B nhận 403. Không gửi lại bằng token của A còn nằm trong cache, không tìm backup API không kiểm ownership, không mượn refresh token của account trước. Đây là lỗi authorization, không phải “mạng yếu”. Server vẫn phải enforce ACL—even nếu client UI đã chặn.

### 10.4. Sửa lỗi auth mà không tạo auth storm

Khi IdP outage:

- Giới hạn số refresh attempts và tổng deadline.
- Cho requests cùng phiên chờ một refresh operation, nhưng đừng giữ mutex xuyên network wait nếu có thể tránh.
- Hạn chế retries ở cả client/app/background jobs/API gateway.
- Không show login screen rồi lập tức auto-refresh vô hạn.
- Không log raw bearer/refresh tokens, cookies hoặc toàn bộ `WWW-Authenticate` nếu chứa thông tin nhạy cảm.

### 10.5. Phân biệt session failure với business denial

Một response 403 có thể do role, tenant, feature entitlement, account suspended. UI cần “Bạn không có quyền thực hiện” hoặc điều hướng theo product, không ép người dùng đăng nhập lại nếu auth vẫn hợp lệ. Test cả **401 → refresh succeeded → 403** để đảm bảo không có vòng lặp refresh tiếp và không gắn lỗi authorization cho network.

## 11. Kết quả đến muộn: vì sao cancellation không đủ?

### 11.1. Ví dụ tìm kiếm

~~~text
t=0ms    User enters "điện": start Q-401, generation=11.
t=100ms  User changes to "nước": start Q-402, generation=12.
t=300ms  Q-402 returns "nước" results, apply generation 12.
t=900ms  Q-401 returns "điện" results, MUST DISCARD generation 11.
~~~

Một cách làm là cancel Q-401 khi Q-402 bắt đầu để giảm tài nguyên. **Nhưng cancellation là best effort**: request có thể đã tới server, callback có thể đang queued và một fake transport có thể cố ý trả late result để kiểm guard. Domain phải **so generation/query identity trước khi commit UI state**, không tin cancel chắc chắn ngăn mọi response.

### 11.2. “Latest query wins” khác “latest result wins”

Không dùng `lastResponseTimestamp` để chọn winner; response Q-401 về ở 900ms nhưng request của nó **cũ hơn** ý định của người dùng. Guard phải so request ID, generation hoặc canonical query cùng owner/session snapshot.

~~~kotlin
data class SearchRequest(
    val owner: String,
    val generation: Long,
    val query: String
)

fun mayApplySearch(
    started: SearchRequest,
    current: SearchRequest
): Boolean =
    started.owner == current.owner &&
    started.generation == current.generation &&
    started.query == current.query
~~~

Gắn query string vẫn cần vì generation đôi khi được reset khi Activity mới tạo; production nên dùng **request identity ổn định trong một state-holder** và owner/session generation ở scope cao hơn. Không dùng một atomic counter toàn app rồi để màn A vô tình ngăn màn B độc lập.

### 11.3. Race ở hai tab, hai cửa sổ

Nếu người dùng mở hai tabs tìm kiếm độc lập, mỗi tab có generation riêng. Một request mới ở Tab B **không nên làm kết quả đúng của Tab A bị hủy** trừ khi product muốn shared query. Scope của generation phải là **UI stream/conversation/route**, không chỉ global singleton.

### 11.4. Race của pagination

Danh sách “điện” đang tải trang 2 khi user đổi bộ lọc sang “nước”. Trang 2 của query cũ đến trễ phải bị bỏ; không append vào danh sách mới. Query identity nên bao gồm **keyword, filters, sort, page/cursor, account và dataset revision**; một cursor của query A không dùng cho query B. Khi request trang 1 mới pending, UI có thể giữ old cached results kèm nhãn loading theo UX, nhưng không âm thầm trộn.

### 11.5. Race của validation form

User nhập `email=a@example.invalid`, async validator gọi server; sau đó đổi thành `b@example.invalid`. Validation result cho A đến sau result của B không được đánh dấu ô B là không hợp lệ hoặc bật nút Submit sai. Đây là cùng pattern **result corresponds to input snapshot**.

## 12. Kết quả mutation đến muộn: không phải cứ bỏ là xong

### 12.1. Đọc dữ liệu và ghi dữ liệu có cách xử lý khác

| Loại operation | Late result sau supersession | Lý do |
|---|---|---|
| GET search/query | Discard kết quả UI cũ. | Không có remote side effect cần reconcile. |
| GET detail với version thấp | Không overwrite entity version cao hơn. | Cần version guard. |
| POST tạo report | Không áp UI sang user/màn khác, **nhưng đối soát server commit**. | Có side effect dù callback đến muộn. |
| PATCH ghi note | Reconcile revision/conflict, không overwrite local edit mới. | Response có thể xác nhận v4 hoặc reject stale v3. |
| DELETE/Cancel job | Kiểm backend thực sự xóa/hủy hay chưa. | UI cancel không bảo đảm server rollback. |

### 12.2. Một timeline ghi chú

~~~text
t0  NOTE-101 local v3, user sends PATCH with If-Match: "v3".
t1  Another edit confirmed as server v4.
t2  Old PATCH response v3 arrives late.

Expected:
  - Do not set local note back to v3.
  - If HTTP 412/409, enter Conflict resolution.
  - If the late response says 200 but body version < known v4,
    ignore its stale projection and optionally re-fetch canonical v4.
~~~

Đối với concurrency control, server nên hỗ trợ `ETag` + `If-Match` hoặc revision precondition, và backend phải verify authorization. Client-side `max(version)` không đủ cho dữ liệu phức tạp/vectors; một số system dùng merge hoặc CRDT với semantics riêng. Bài dùng **monotonic revision** cho trường hợp đơn giản.

### 12.3. Dữ liệu đã commit có thể cần cập nhật ngoài UI hiện tại

Q-401 là GET cũ nên discard an toàn. `OP-301` là mutation, backend có thể đã tạo record A sau logout; local outbox cần giữ pending reconciliation theo **owner A**, không được ghi record đó vào B. Nếu user A quay lại, đồng bộ với authenticated A session để đóng operation; nếu policy yêu cầu xóa dữ liệu khi logout, cần giải thích rủi ro unknown remote outcome, không để B inherit outbox A.

### 12.4. Bất biến kiểm thử

~~~text
search:
  displayedQuery == latestUserQuery
  displayedResults.sourceGeneration == currentGeneration

entity update:
  localVersion >= lastConfirmedServerVersion
  conflict handled via protocol, never blind overwrite

mutation:
  1 logical operation -> at most 1 intended server record
  late callback never crosses account owner/generation
~~~

### 12.5. “Đến muộn” có nhiều nghĩa

Request có thể đến server muộn, server response có thể được gửi muộn, coroutine/Task callback có thể schedule muộn trên main thread, hoặc UI state update bị delay sau callback. Test nên inject lỗi ở **tầng cụ thể**. Nếu mọi test chỉ `delay(1000)` trước giả response, sẽ bỏ sót race khi server commit/notification và Activity recreate.

## 13. Account và generation: guard phải có ở mọi ranh giới ghi state

### 13.1. Một owner được chụp lúc bắt đầu

~~~text
OperationContext:
  operationId: OP-301
  ownerAtCreation: A
  sessionGeneration: 17
  uiRequestGeneration: 5
  recordId: REPORT-101
  localDataVersion: 3
~~~

Không truyền `currentAccountId` động vào callback để quyết định “response thuộc ai”. Tài khoản có thể đổi giữa request và callback; `operation.owner` phải bất biến. Kiểm cùng lúc:

1. Owner của operation có đúng với account scope repository/DB đang commit không?
2. Session generation có còn hợp lệ khi định apply vào UI/sensitive cache không?
3. Request generation/query identity có còn là ý định mới nhất không?
4. Entity server revision có ít nhất mới tương đương local confirmed version không?
5. Backend đã kiểm resource ownership/tenant/auth chưa?

### 13.2. Account A logout và B login

~~~mermaid
sequenceDiagram
    participant UI as UI/SessionHolder
    participant NET as Network
    participant REPO as Repository
    UI->>NET: GET NOTE-101 owner A gen=17
    UI->>UI: Logout A; invalidate gen=17
    UI->>UI: Login B; gen=18
    NET-->>UI: A response arrives late
    UI->>UI: Compare owner A != B and gen 17 != 18
    UI-->>REPO: Do not write A data into B cache
    UI-->>UI: Keep B's current UI unchanged
~~~

Nếu app còn giữ A outbox theo chính sách để sync lần sau, storage phải **partition theo account**, khóa mã hóa/auth phù hợp và không để worker B tự gửi mutation A. Do not confuse a “stale UI response” with a valid server mutation outcome requiring later A reconciliation.

### 13.3. Đừng để cancellation được coi là authorization

`task.cancel()` giúp tiết kiệm tài nguyên và signal transport, nhưng không giải quyết account security. Server vẫn kiểm auth/ACL, client vẫn kiểm owner/generation trước lưu hoặc hiển thị dữ liệu. Dù callback chạy sau cancel do race trong test adapter, guard phải chặn.

### 13.4. Optimistic concurrency cho bản ghi

Một note cập nhật từ v3 lên v4 phải có conditional write như:

~~~http
PATCH /notes/NOTE-101 HTTP/1.1
If-Match: "v3"
Idempotency-Key: OP-NOTE-4
Content-Type: application/json

{"title":"Bản sửa mới"}
~~~

Backend kiểm ETag/version, account owner và transaction; nếu server v4 rồi, request dựa v3 thường phải trả `412 Precondition Failed` thay vì ghi đè. Không dùng `If-Match` như bí mật auth; server luôn enforce ACL.

### 13.5. Mẫu hàm guard dễ unit test

~~~kotlin
data class RequestIdentity(
    val owner: String,
    val sessionGeneration: Long,
    val uiGeneration: Long
)

fun isCurrentResult(
    started: RequestIdentity,
    current: RequestIdentity
): Boolean = started == current

check(
    !isCurrentResult(
        RequestIdentity("A", 17, 5),
        RequestIdentity("B", 18, 1)
    )
)
~~~

Đây là guard tối thiểu cho **một UI stream**. Không áp nó thẳng cho server-committed mutation; đã-commit cần ledger/reconciliation riêng, ngay cả khi UI result bị bỏ.

## 14. Android: tổ chức ApiClient, RetryPolicy, AuthCoordinator và Repository

### 14.1. Kiến trúc dễ kiểm thử

~~~mermaid
flowchart TD
    COMPOSE[Compose/Views screen] --> VM[ViewModel, UI request generation]
    VM --> USE[Use cases, domain invariants]
    USE --> REPO[Repository: owner, version, durable outbox]
    REPO --> RETRY[Retry coordinator with clock/budget]
    RETRY --> AUTH[AuthCoordinator: token + single-flight refresh]
    AUTH --> HTTP[OkHttp/Retrofit adapter]
    HTTP --> SERVER[Sandbox backend / fake transport]
    REPO --> DB[(Room / local files)]
~~~

**Không** đặt retry loop ngay trong Composable, HTTP callback hoặc Room DAO. ViewModel giữ request identity để chặn UI stale; Repository giữ logical operation; network layer phân loại lỗi; AuthCoordinator giữ phiên. Các lớp trao đổi **typed results** thay vì ném mọi lỗi thành `IOException`.

### 14.2. Typed outcome

~~~kotlin
sealed interface ApiOutcome<out T> {
    data class Success<T>(
        val value: T,
        val serverVersion: Long?
    ) : ApiOutcome<T>

    data class Retryable(
        val category: String,
        val retryAfterMs: Long? = null
    ) : ApiOutcome<Nothing>

    data object AuthExpired : ApiOutcome<Nothing>
    data object Forbidden : ApiOutcome<Nothing>
    data class Conflict(val latestVersion: Long?) :
        ApiOutcome<Nothing>
    data class Rejected(val reason: String) :
        ApiOutcome<Nothing>
    data object OutcomeUnknown : ApiOutcome<Nothing>
    data object UserCancelled : ApiOutcome<Nothing>
}
~~~

Các variants minh họa **domain mapping**, không phải nguyên enum Retrofit/OkHttp. `category`/`reason` phải được làm sạch để không mang full server error/PII vào logs. Đối với GET timeout có thể `Retryable`, đối với POST possible-commit timeout nên là `OutcomeUnknown`; mapping phải biết method/endpoint semantics.

### 14.3. Kotlin coroutine cancellation

~~~kotlin
suspend fun <T> retryKnownSafeRead(
    attempts: Int,
    call: suspend () -> T,
    shouldRetry: (java.io.IOException) -> Boolean,
    sleep: suspend (Long) -> Unit
): T {
    require(attempts > 0)
    var failures = 0
    while (true) {
        try {
            return call()
        } catch (c: kotlinx.coroutines.CancellationException) {
            throw c
        } catch (failure: java.io.IOException) {
            if (!shouldRetry(failure) || failures >= attempts - 1) {
                throw failure
            }
            failures++
            sleep(1_000L * failures)
        }
    }
}
~~~

Code **chỉ minh họa retry một READ đã biết an toàn**, bắt `IOException` thay vì `Throwable` để không nuốt các lỗi nghiêm trọng như OOM/LinkageError. Implementation thực vẫn phải phân loại riêng HTTP status, có overall deadline, jitter, 429 handling và giới hạn concurrency. Unit tests cần kiểm `CancellationException` được **ném tiếp**, không retry sau user cancel; không đem hàm này áp cho POST tạo báo cáo.

## 15. Android: single-flight refresh với Mutex và guard credential generation

### 15.1. Skeleton Kotlin có thể unit test

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class TokenPair(
    val access: String,
    val refresh: String
)

interface TokenStore {
    suspend fun get(): TokenPair?
    suspend fun replace(pair: TokenPair)
}

interface IdentityServer {
    suspend fun refresh(currentRefreshToken: String): TokenPair
}

class SingleFlightRefresh(
    private val store: TokenStore,
    private val server: IdentityServer
) {
    private val mutex = Mutex()

    suspend fun on401(tokenUsed: String): String? =
        mutex.withLock {
            val current = store.get() ?: return@withLock null
            if (current.access != tokenUsed) {
                return@withLock current.access
            }
            val updated = server.refresh(current.refresh)
            store.replace(updated)
            updated.access
        }
}
~~~

Với **một coordinator instance**, hai callers cùng nhận 401 với `AT-A1` sẽ serialized: caller thứ nhất refresh sang AT-A2, caller thứ hai thấy token hiện tại khác AT-A1 nên dùng lại AT-A2. **Giới hạn rất quan trọng:** mẫu giữ Mutex qua network refresh và **chưa có logout/session-generation coordination**; không dùng nguyên bản trong production. Một phiên bản robust thường dùng in-flight deferred task cho cùng credential generation, không giữ lock qua long network wait, đồng thời hủy/invalidates result nếu account/gen đổi trước khi persist. Test này chứng minh **nguyên lý one refresh**, không chứng minh an toàn cross-account.

### 15.2. Ba tests cần có

1. Hai requests dùng AT-A1 cùng nhận 401 → `IdentityServer.refresh` được gọi **một lần**.
2. Caller đã dùng AT-A1 vào `on401` sau khi store là AT-A2 → không refresh lần nữa.
3. User logout trong khi refresh đang pending → kết quả refresh A **không lưu vào B**. Mẫu trên **sẽ không pass test 3** nếu store hiện tại dùng global slot; yêu cầu thêm immutable owner/session generation/atomic commit guard ở thiết kế production.

### 15.3. Một flow an toàn hơn bằng generation

~~~text
authGeneration = 17, owner = A
start refresh operation R-17 with captured owner/gen
await IdentityServer.refresh
before store replace:
  re-read current owner/gen under session mutation lock
  if owner != A or gen != 17:
      securely discard refresh result and do not retry old calls
  else:
      persist new token pair for A atomically
~~~

Không dùng “cùng accountId A” như guard duy nhất nếu user đã logout rồi login **lại A**: đó là **phiên khác**, refresh cũ có thể vô hiệu hóa refresh token mới. Generation giúp phân biệt phiên A trước/sau.

### 15.4. 401 lần hai

Nếu request retry với AT-A2 vẫn trả 401, stop theo retry budget, chuyển AuthRequired hoặc lỗi xác thực phù hợp. Không gọi refresh một lần nữa trong cùng logical request vô hạn. Nếu endpoint là resource thiếu quyền và server trả 403, không refresh.

## 16. Android: OkHttp/Retrofit, timeouts và test transport

### 16.1. Những timeout khác nhau

OkHttp có `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout`. `callTimeout` bao quát cuộc gọi từ đầu tới kết thúc bao gồm nhiều giai đoạn, còn read timeout thường là inactivity timeout. Cần kiểm semantics theo version đang dùng, vì retry connection và redirects có thể làm tổng thời gian vượt từng phase timeout nếu thiếu call-level deadline.

~~~kotlin
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

val testClient = OkHttpClient.Builder()
    .connectTimeout(3, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .writeTimeout(5, TimeUnit.SECONDS)
    .callTimeout(12, TimeUnit.SECONDS)
    .build()
~~~

Các giá trị **3/5/5/12 giây chỉ là test fixture**, không phải khuyến nghị áp dụng mọi API. Một upload ảnh lớn cần deadline khác GET metadata. Test must inject **request phases** (connection, stalled body, lost ACK), không chỉ “sleep server 12s”.

### 16.2. OkHttp `Authenticator` và vòng lặp

OkHttp `Authenticator` thường chạy đồng bộ để cung cấp request mới khi server trả 401. Nếu implementation tự gọi blocking refresh trong interceptor/authenticator không kiểm soát, có nguy cơ deadlock, loop hoặc refresh storm, đặc biệt khi refresh request dùng **cùng client/authenticator**. Một architecture dễ test là tách IdentityClient không tự áp Authenticator của protected API, có token generation/single-flight và fail bounded. Đừng in `Authorization` headers vào logging interceptor.

### 16.3. MockWebServer

Một test OkHttp/Retrofit có thể dùng **MockWebServer** để enqueue HTTP 401/429/500, headers và response body, kiểm số requests thực đi qua client. Với tình huống “server commit nhưng response lost”, mock server phải có **stateful dispatcher** cập nhật fake DB trước khi cắt response; chỉ trả socket timeout không chứng minh commit.

~~~text
Given:
  First API response = HTTP 401 (AT-A1)
  Refresh endpoint   = success (AT-A2)
  Replayed API       = HTTP 200

Assert:
  refresh requests = 1
  protected requests = 2
  second protected request uses AT-A2
  no third refresh loop
~~~

### 16.4. Testing 401 của POST có side effect

Nếu backend trả 401 **sau** khi đã commit mutation vì middleware/response pipeline sai, client retry có thể duplicate. Contract nên bảo đảm authentication/authorization trước side effect, nhưng integration tests vẫn phải cover lost ACK/uncertain commit. Cùng idempotency key mới giải quyết retry POST đúng.

### 16.5. Android coroutine test

Với `kotlinx.coroutines.test.runTest`, `StandardTestDispatcher` và `TestCoroutineScheduler`, test virtual time mà không sleep thật. Với `advanceTimeBy` cần drain scheduler jobs ở đúng thời điểm (ví dụ `runCurrent()`), và verify cancellation/attempt count. Test dispatchers phải được inject thay vì ViewModel hardcode `Dispatchers.IO` khắp nơi.

## 17. Android: WorkManager và durable retry trong vòng đời ứng dụng

### 17.1. Không nhét toàn bộ API retry vào một Worker

WorkManager phù hợp **deferrable persistent work**: đồng bộ pending operations khi có network/constraints, với backoff retry. Nhưng domain vẫn quyết định:

- Operation có còn đúng owner/session không?
- Attempt còn budget không?
- 403/422 cần terminal failure thay vì `Result.retry()`.
- Timeout POST có cần reconcile không?
- `Retry-After`/server rate-limit có cần trì hoãn tới thời điểm khác không?
- User cancel/log out có được phép tiếp tục không?

### 17.2. Retry WorkManager không đúng mili-giây

`Result.retry()` áp WorkManager backoff; minimum backoff **10 giây** và default exponential **30 giây** theo tài liệu hiện hành. Worker bị OS scheduling/Doze/App Standby chi phối; không nên unit test “chạy lại đúng tại t=10.000ms trên máy thật”. Domain virtual-time test kiểm **eligibility floor**; integration kiểm persisted job và eventually retry khi conditions phù hợp.

### 17.3. Skeleton worker outcome mapping

~~~kotlin
sealed interface SyncDecision {
    data object Completed : SyncDecision
    data object RetryLater : SyncDecision
    data object WaitForLogin : SyncDecision
    data object ConflictNeedsUser : SyncDecision
}

fun workResultFor(
    decision: SyncDecision
): androidx.work.ListenableWorker.Result =
    when (decision) {
        SyncDecision.Completed ->
            androidx.work.ListenableWorker.Result.success()
        SyncDecision.RetryLater ->
            androidx.work.ListenableWorker.Result.retry()
        SyncDecision.WaitForLogin,
        SyncDecision.ConflictNeedsUser ->
            androidx.work.ListenableWorker.Result.success()
    }
~~~

**Chú ý:** returning WorkManager `success` cho `WaitForLogin/Conflict` **chỉ đúng nếu domain đã lưu durable state và một cơ chế khác sẽ schedule lại sau login/user resolution**. Không đánh dấu mutation thật sự Synced; đây chỉ là hoàn tất **lượt chạy worker**. Mẫu chưa chứa dependency injection/constraints/worker constructor, không dùng nguyên bản cho production.

### 17.4. Khi app bị OS kill

Queue/operation key phải được ghi trong Room trước khi enqueue work. Sau process death, worker khởi tạo lại từ DB; không giữ idempotency key chỉ trong một coroutine. `force-stop` khác ordinary process death: không dựa một test `am force-stop` để khẳng định worker sẽ chạy ngay trong nền; cần test lifecycle theo OS đúng.

## 18. iOS: URLSession timeout, HTTP response và Swift cancellation

### 18.1. Timeout request khác resource

Apple `URLSessionConfiguration.timeoutIntervalForRequest` là khoảng đợi **thêm dữ liệu** cho request; timer được reset khi dữ liệu mới tới. `timeoutIntervalForResource` là khoảng tối đa cho **toàn bộ resource transfer**. Với background transfer, `URLSession` có cơ chế retry nội bộ cho những timeout nhất định; cần xem contract và cấu hình trước khi tự xây thêm retry ở ứng dụng. Tham khảo [Apple — timeoutIntervalForRequest](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/timeoutintervalforrequest) và [timeoutIntervalForResource](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/timeoutintervalforresource).

~~~swift
import Foundation

func makeTestSession() -> URLSession {
    let config = URLSessionConfiguration.ephemeral
    config.timeoutIntervalForRequest = 5
    config.timeoutIntervalForResource = 20
    return URLSession(configuration: config)
}
~~~

Các số giây là **test fixture**, chưa gồm product overall deadline. `ephemeral` không tự bảo đảm request hoàn thành nhanh hơn hoặc bảo vệ mọi payload nếu app vẫn log secrets. Background `URLSessionConfiguration.background` có lifecycle riêng, không chạy mọi transport scenario giống ephemeral.

### 18.2. HTTP 401/403/429 không phải URLError

Một `URLSession.data(for:)` hoàn thành **không tự throw** chỉ vì HTTP status 401/403/429/500; code cần cast `HTTPURLResponse` và phân loại status. `URLError.timedOut`/`cannotFindHost`/`notConnectedToInternet` là transport failures; `CancellationError`/`URLError.cancelled` phải đi đường cancel, không retry như mạng.

~~~swift
import Foundation

enum HTTPOutcome {
    case success(Data, Int)
    case refreshRequired
    case forbidden
    case rateLimited(retryAfter: String?)
    case serverFailure(Int)
    case unexpectedStatus(Int)
}

func classify(
    data: Data,
    response: HTTPURLResponse
) -> HTTPOutcome {
    switch response.statusCode {
    case 200...299:
        return .success(data, response.statusCode)
    case 401:
        return .refreshRequired
    case 403:
        return .forbidden
    case 429:
        return .rateLimited(
            retryAfter: response.value(
                forHTTPHeaderField: "Retry-After"
            )
        )
    case 500...599:
        return .serverFailure(response.statusCode)
    default:
        return .unexpectedStatus(response.statusCode)
    }
}
~~~

Mẫu chỉ **classify HTTP response**, chưa parse JSON/status body, chưa xác thực server account/revision, chưa phân biệt 409/412 và chưa xử lý timeout/cancel ở transport call. Test mapper ở pure unit; integration test `URLSession` bằng `URLProtocol`/controlled server.

### 18.3. Task cancellation là cooperative và không rollback server

Swift `Task.cancel()` đánh dấu cancellation; code sử dụng `Task.checkCancellation()` hoặc API async tôn trọng cancel khi có thể. Nhưng nếu POST đã đi tới server thì việc cancel task **không thể bảo đảm** remote DB commit bị rollback. Test `task canceled before send` khác `task canceled after server commit`; mutation vẫn phải được reconciled.

### 18.4. Một ví dụ cancellation pass-through

~~~swift
import Foundation

enum FetchFailure: Error {
    case network
    case decoding
}

func fetchSearchData(
    using session: URLSession,
    request: URLRequest
) async throws -> Data {
    try Task.checkCancellation()
    do {
        let (data, response) = try await session.data(
            for: request
        )
        try Task.checkCancellation()
        guard let http = response as? HTTPURLResponse,
              (200...299).contains(http.statusCode) else {
            throw FetchFailure.network
        }
        return data
    } catch is CancellationError {
        throw CancellationError()
    } catch let url as URLError
        where url.code == .cancelled {
        throw CancellationError()
    }
}
~~~

Code là **skeleton cho một GET**, không áp cho POST. `Task.checkCancellation()` giúp tránh apply kết quả sau cancel, nhưng **không thay guard request generation**. `FetchFailure.network` gom HTTP statuses quá rộng để dùng production; ví dụ chỉ minh họa đường cancel pass-through. Với URLSession, một số cancellation có thể đến qua `URLError.cancelled` nên test cả hai.

## 19. iOS: actor SessionVault và single-flight refresh

### 19.1. Actor giúp loại race dữ liệu, nhưng không loại race nghiệp vụ

Swift `actor` serializes state access, nhưng khi một method `await` network request, actor có thể **reenter** để chạy code khác. Vì vậy hai callers có thể cùng bắt đầu refresh nếu actor chỉ kiểm `refreshing=false` rồi `await` mà không lưu một **in-flight Task** trước await. Khi logout trong lúc refresh, actor reentry còn khiến callback cũ có cơ hội ghi token mới nếu thiếu owner/generation guard.

### 19.2. Cấu trúc đề xuất

~~~swift
import Foundation

struct SessionSnapshot: Sendable {
    let accountId: String
    let generation: UInt64
    let accessToken: String
    let refreshToken: String
}

protocol RefreshTransport: Sendable {
    func refresh(_ token: String) async throws -> (
        access: String,
        refresh: String
    )
}

actor SessionVault {
    private var session: SessionSnapshot?
    private var inFlightRefresh: Task<String, Error>?
    private let transport: RefreshTransport

    init(transport: RefreshTransport) {
        self.transport = transport
    }

    func replaceSession(_ value: SessionSnapshot?) {
        inFlightRefresh?.cancel()
        inFlightRefresh = nil
        session = value
    }

    func accessTokenAfter401(
        tokenUsed: String
    ) async throws -> String? {
        guard let original = session else { return nil }
        if original.accessToken != tokenUsed {
            return original.accessToken
        }

        if let existing = inFlightRefresh {
            return try await existing.value
        }

        let task = Task<String, Error> {
            let updated = try await transport.refresh(
                original.refreshToken
            )
            return updated.access
        }
        inFlightRefresh = task
        defer { inFlightRefresh = nil }

        let refreshedAccess = try await task.value
        guard let now = session,
              now.accountId == original.accountId,
              now.generation == original.generation else {
            return nil
        }
        // Demonstration only; full implementation must
        // persist rotated refresh token as well.
        session = SessionSnapshot(
            accountId: now.accountId,
            generation: now.generation,
            accessToken: refreshedAccess,
            refreshToken: now.refreshToken
        )
        return refreshedAccess
    }
}
~~~

**Quan trọng: mẫu trên chỉ là skeleton để thảo luận, chưa dùng production**. Nó **đánh mất refresh token đã rotate** (Task chỉ trả access), chưa lock/compare task identity khi actor reentry nhiều callers, `defer { inFlightRefresh=nil }` của caller cũ có thể clear task mới sau logout/login, và còn rủi ro một caller chờ in-flight cũ không kiểm generation sau await. Khi triển khai thực phải:

- In-flight task gắn `accountId + generation + token version` và trả **full token pair**.
- Mọi waiter kiểm owner/generation **sau await** trước dùng token.
- Update cả access/refresh token atomically vào Keychain/secure store.
- Chỉ clear inFlight nếu **task identity/generation vẫn khớp**; không xóa task của phiên mới.
- Logout invalidates generation và không cho refresh cũ resurrect session.
- Có upper bound/retry/invalid_grant handling và không lộ tokens trong logs.

Đoạn code minh họa những **vị trí phải unit test race**, không phải lời khẳng định đã giải quyết tất cả concurrency bằng `actor`.

### 19.3. Tests cần riêng cho actor reentrancy

1. Hai callers đồng thời chờ refresh cùng generation → một network refresh.
2. Caller thứ hai vào actor sau khi inFlight task đã được lưu → reuse result.
3. Logout giữa `await` → old completion không ghi token.
4. Logout A rồi login A mới với generation cao hơn → old A refresh không ghi vào phiên A mới.
5. In-flight task cũ fail sau khi session mới bắt đầu → không clear task mới.
6. Refresh rotation trả token pair mới → store access và refresh cùng revision.

Không dùng `Task.sleep(100ms)` để hy vọng ra đúng race; fake transport với **manually controlled continuations/barriers** giúp điều phối chính xác.

## 20. SwiftUI: kết quả search cũ không được cập nhật ViewModel mới

### 20.1. Snapshot identity và @MainActor

~~~swift
import Foundation

struct SearchIdentity: Equatable {
    let accountId: String
    let sessionGeneration: UInt64
    let queryGeneration: UInt64
    let normalizedQuery: String
}

@MainActor
final class SearchState {
    private(set) var identity: SearchIdentity?
    private(set) var results: [String] = []

    func begin(_ request: SearchIdentity) {
        identity = request
    }

    func apply(
        _ items: [String],
        for started: SearchIdentity
    ) {
        guard identity == started else { return }
        results = items
    }
}
~~~

Đây là **state holder tối thiểu**, không phải `ObservableObject` hoàn chỉnh: chưa có `@Published`/Observation, lifecycle của Task, debounce, pagination, error/UI loading states. Sự đúng đắn cần kiểm bằng việc gọi `begin(Q-401)` → `begin(Q-402)` → `apply(Q-402)` → `apply(Q-401)` và so kết quả còn thuộc Q-402.

### 20.2. `.task(id:)` giúp quản lý lifecycle, không thay identity guard

SwiftUI `.task(id: query)` thường cancel task trước khi chạy task của id mới, nhưng cancellation là cooperative và async callbacks có thể hoàn thành cạnh tranh. Hãy kiểm state identity trước apply. Với app đa scenes, ID nên scope theo **view/session owner**. Không dùng một global `latestQuery` cho mọi màn.

### 20.3. Tách lỗi chậm và lỗi mới

Giả sử Q-401 lỗi timeout **sau** khi Q-402 thành công. Nếu app show alert “Không tìm thấy kết quả” cho Q-401, UI đang báo lỗi cho truy vấn người dùng không còn quan tâm. Error state cũng phải mang request identity và guard; không chỉ success responses.

### 20.4. Một lần login mới là generation mới

Nếu A logout rồi login A lại, cùng account ID nhưng token/session mới, response của phiên cũ vẫn phải bị loại. Generation tăng theo **mỗi session incarnation**, không chỉ khi đổi sang một account khác. Cần test với same-account relogin vì nhiều implementation chỉ so username.

## 21. Chọn seam kiểm thử: Scheduler, Clock, Transport, Store và Session

### 21.1. Dependency injection diagram

~~~text
RetryPolicy
  -> Clock.nowMonotonic / Clock.serverAwareWall
  -> RandomSource.nextLong
  -> Scheduler.sleepUntil

ApiClient
  -> Transport.execute
  -> CredentialProvider
  -> StatusMapper

Repository
  -> LocalDatabase
  -> OperationLedger
  -> RemoteApi

UI StateHolder
  -> RequestIdentity / SessionGeneration
  -> CancelToken / Task handle
  -> Result reducer
~~~

Mỗi component cần fake/test double có **hợp đồng đúng tầng**. Một fake `Transport` trả timeout mà không thay đổi backend state không thể chứng minh “server commit then response lost”; một fake `Clock` mà code vẫn gọi `System.currentTimeMillis()` sẽ làm test flake.

### 21.2. Có thể kiểm những gì ở từng tầng?

| Tầng | Ví dụ assert | Không chứng minh |
|---|---|---|
| Pure unit | 429 floor 60s, 403 no retry, request generation guard. | Socket/OS scheduling thật. |
| Component integration | Outbox persist, auth refresh coordinator, DB revision. | Backend atomic idempotency thật nếu server fake. |
| HTTP contract | Authorization header mới, 412/conflict, Retry-After parsing. | Process death hoặc network radio thực. |
| Backend integration | Concurrent same-key POST → một commit; auth ACL. | UI stale result trên iPad. |
| Android device | Rotation/process death/WorkManager constraints. | Every OEM/data plan. |
| iOS device | URLSession cancellation/background/scene/task lifecycle. | Every Apple hardware/thermal profile. |

### 21.3. Test outcome phải có oracle ngoài màn hình

Nếu UI nói “Đã gửi”, cần kiểm server có một bản ghi và outbox đã commit state; nếu UI nói “Bạn phải đăng nhập”, cần kiểm token store không chứa phiên cũ và không có refresh storm; nếu search hiển thị “nước”, kiểm `result.queryIdentity=Q-402`, không chỉ match text. Test suite chỉ dùng screenshot thường không thấy lỗi backend duplicate hoặc ACL.

## 22. Kotlin test harness: runTest, fake clock và transport có kịch bản

### 22.1. Fake scripted transport

~~~kotlin
sealed interface FakeReply {
    data class Http(
        val status: Int,
        val body: String = "",
        val retryAfterSeconds: Long? = null
    ) : FakeReply

    data object TimeoutBeforeCommit : FakeReply
    data object ServerCommittedButAckLost : FakeReply
    data object Canceled : FakeReply
}

class FakeApi(
    replies: List<FakeReply>
) {
    private val script = ArrayDeque(replies)
    val seenOperations = mutableListOf<String>()

    suspend fun send(operationId: String): FakeReply {
        seenOperations += operationId
        return script.removeFirst()
    }
}
~~~

Mẫu chỉ ghi **logical ID** và trả scripted outcome, không có HTTP thực. Với `ServerCommittedButAckLost`, cần thêm fake-server ledger riêng **commit trước khi trả exception**; nếu không nó chỉ là một nhãn giả. Không dùng fake để tuyên bố đã kiểm TLS/DNS/OkHttp socket behavior.

### 22.2. Test retry budget

~~~kotlin
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class RetryPolicyTests {
    @Test
    fun stopsAfterThreeAttempts() = runTest {
        val api = FakeApi(
            listOf(
                FakeReply.Http(503),
                FakeReply.Http(503),
                FakeReply.Http(503)
            )
        )
        repeat(3) { api.send("OP-301") }
        assertEquals(
            listOf("OP-301", "OP-301", "OP-301"),
            api.seenOperations
        )
    }
}
~~~

**Giới hạn:** test này chứng minh fake được gọi ba lần, **chưa test policy dừng ở 3** vì code test tự gọi `repeat(3)`. Trong code production phải đưa `RetryCoordinator` thực vào test rồi assert không có attempt thứ 4 **sau khi advance virtual time**. Sự phân biệt “test chạy script” với “test kiểm chính thuật toán” rất quan trọng để tránh false confidence.

### 22.3. Một assertion policy thực hơn

~~~kotlin
fun mayRetry(
    status: Int?,
    attemptCountIncludingFirst: Int,
    maxAttempts: Int
): Boolean {
    require(maxAttempts > 0)
    if (attemptCountIncludingFirst >= maxAttempts) return false
    return status == 408 ||
        status == 429 ||
        (status != null && status in 500..599)
}

check(mayRetry(503, 1, 3))
check(mayRetry(503, 2, 3))
check(!mayRetry(503, 3, 3))
check(!mayRetry(403, 1, 3))
check(!mayRetry(401, 1, 3)) // 401 uses auth path.
~~~

Hàm chưa kiểm idempotency/timeout/deadline; **chỉ dùng sau khi operation được xác định safe to retry** và status đã map đúng. Với POST, `mayRetry(503)` một mình không cho phép tự retry; phải có durable key/reconciliation. Với 429 còn kiểm `Retry-After`.

### 22.4. Kiểm cancellation

Trong `runTest`, tạo request suspend ở barrier/`CompletableDeferred`, cancel parent Job rồi release fake response; assert **không có update UI và không có attempt tiếp theo**. Nếu fake transport bỏ qua cancellation để cố ý trả response late, guard generation vẫn phải giữ Q-402. Không dùng `Thread.sleep` để định thứ tự response.

### 22.5. Test search gọn

~~~kotlin
data class SearchState(
    val current: SearchRequest,
    val results: List<String>
)

fun applyIfCurrent(
    state: SearchState,
    started: SearchRequest,
    response: List<String>
): SearchState =
    if (mayApplySearch(started, state.current)) {
        state.copy(results = response)
    } else state

val q401 = SearchRequest("A", 11, "điện")
val q402 = SearchRequest("A", 12, "nước")
var state = SearchState(q402, listOf("Nước sạch"))
state = applyIfCurrent(state, q401, listOf("Điện lực"))
check(state.results == listOf("Nước sạch"))
~~~

Đây là **reducer pure**; test device/Compose/ViewModel còn phải kiểm events được dispatch trên đúng coroutine dispatcher và UI state không ghi đè trong quá trình recomposition.

## 23. Swift test harness: clock giả, barriers và version guard

### 23.1. Mô hình outcome

~~~swift
import Foundation

enum SimulatedTransportResult {
    case http(Int)
    case timeout
    case serverCommittedButResponseLost
    case canceled
}

struct TestOperation {
    let id: String
    let account: String
    let generation: UInt64
}

func mayApply(
    _ started: TestOperation,
    current: TestOperation
) -> Bool {
    started.id == current.id &&
    started.account == current.account &&
    started.generation == current.generation
}
~~~

XCTest có thể assert kết quả của pure reducer mà không cần network thực; `SimulatedTransportResult.serverCommittedButResponseLost` còn phải nối tới fake server state nếu test muốn chứng minh exactly one record.

### 23.2. Test owner guard

~~~swift
import XCTest

final class LateResponseTests: XCTestCase {
    func testOldAccountResultCannotApplyToNewAccount() {
        let fromA = TestOperation(
            id: "Q-401",
            account: "A",
            generation: 17
        )
        let currentB = TestOperation(
            id: "Q-402",
            account: "B",
            generation: 18
        )
        XCTAssertFalse(mayApply(fromA, current: currentB))
    }

    func testReloginSameAccountStillNewGeneration() {
        let old = TestOperation(
            id: "Q-401",
            account: "A",
            generation: 17
        )
        let newer = TestOperation(
            id: "Q-401",
            account: "A",
            generation: 18
        )
        XCTAssertFalse(mayApply(old, current: newer))
    }
}
~~~

Hai tests này chưa chứng minh `URLSession` thật đã cancel hoặc backend ACL đã được check; cần actor/session integration tests và fake transport có delayed completion.

### 23.3. Thử thứ tự response bằng controlled continuations

~~~text
ControlledTransport:
  request(Q-401) -> suspend at continuation C401
  request(Q-402) -> suspend at continuation C402

Test:
  begin Q-401
  begin Q-402 (invalidates Q-401 for UI)
  resume C402 with ["Nước sạch"]
  assert UI source == Q-402
  resume C401 with ["Điện lực"]
  assert UI still == Q-402
~~~

Trong Swift, `withCheckedContinuation`/`withCheckedThrowingContinuation` giúp điều khiển completion nhưng **mỗi continuation chỉ được resume đúng một lần**; nếu test cancel, fake transport phải tự định nghĩa behavior release/cancel và không double-resume. Với TestClock/`Clock` abstraction, điều khiển retry timer mà không `Task.sleep` thật.

### 23.4. Test refresh actor reentry bằng barriers

~~~text
T0  Caller C1 invokes refresh for A/gen17, fake IdP blocks.
T1  Caller C2 invokes refresh for A/gen17.
T2  Assert fake IdP request count == 1.
T3  Logout A, login B/gen18.
T4  Release fake IdP with tokens for A.
T5  Assert current session still B/gen18.
T6  Assert no request with A token applied to B.
~~~

**Đây là target behavior của implementation hoàn chỉnh**, không phải khẳng định skeleton `SessionVault` ở phần trước đã pass; nó cố ý nêu những nơi cần sửa để actor reentry và login race an toàn.

### 23.5. Test timeouts đúng semantic

Test `URLSessionConfiguration.timeoutIntervalForRequest` khi body đứng yên sau một chunk; test `timeoutIntervalForResource` khi body cứ gửi chunk đều nhưng kéo dài tổng thời gian. Không chỉ inject một `URLError.timedOut` trong fake rồi tuyên bố đã test URLSession timeout configuration.

### 23.6. iOS app lifecycle

Test user rời màn SwiftUI, scene background, app resume và session switch. `Task.cancel()` chỉ là tín hiệu, state-holder vẫn cần identity guard. Với background URLSession, kiểm callback sau process relaunch và idempotency backend riêng; không dùng một fake foreground session để suy hành vi background.

## 24. Backend contract tests: auth trước commit, idempotency và version guard

### 24.1. Nguồn sự thật ở máy chủ

Backend phải kiểm **session, account owner, resource ACL, request fingerprint và revision precondition**. Client guard chỉ tránh hiển thị sai, không ngăn user tự gọi API. Một request với token B không được sửa `NOTE-101` của A, dù client truyền `accountId=A` trong JSON.

### 24.2. Transactional idempotency: phải branch theo người sở hữu key

~~~text
Authenticated principal = A (never trust accountId from body).
Scope = (A, "create_report", OP-301).
DB has UNIQUE(account_id, operation_kind, idempotency_key).

BEGIN TRANSACTION with suitable isolation/row lock:
  existing = SELECT idempotency row for scope, locked
  if existing exists:
    if fingerprint differs: ROLLBACK and return conflict
    if status == committed: COMMIT and replay stored result
    if status == processing: wait/return pending per contract
    // Critically: do NOT INSERT a second report.
  else:
    INSERT idempotency key with fingerprint as processing
    INSERT report for authenticated owner A
    UPDATE idempotency row as committed with report ID/result
    COMMIT both data and result atomically
    return committed report

On concurrent requests:
  UNIQUE constraint/locking decides one winner;
  loser reads the winner's row/result, never creates report.
~~~

Đây là **pseudocode giao dịch**, không phải SQL copy-paste. Production cần cài đặt đúng transaction isolation, conflict behavior, payload fingerprint, cancellation/rollback, lease/recovery cho abandoned processing rows, status endpoint, retention/TTL và authorization. Quan trọng nhất: câu lệnh kiểu `INSERT ... ON CONFLICT DO NOTHING` **không đủ** nếu code vẫn tiếp tục `INSERT report` ở nhánh conflict—test hai POST đồng thời phải bắt lỗi này.

### 24.3. Bảng contract cases

| Case | Đầu vào | Đáp án server bắt buộc |
|---|---|---|
| B1 | First `OP-301` authenticated A. | Commit một report, lưu fingerprint/result. |
| B2 | Replay same key, same owner, same payload. | Trả same logical result; count vẫn 1. |
| B3 | Replay same key but changed payload. | Reject conflict/fingerprint mismatch. |
| B4 | Account B replays A key/token. | Không tiết lộ report A hoặc cho B lấy result A. |
| B5 | Two concurrent same-key POST. | Exactly one business mutation, competitors reuse committed outcome. |
| B6 | Header response lost after commit. | Lookup/retry phục hồi same server ID. |
| B7 | PATCH v3 khi latest note is v4. | 412/409 theo contract; giữ v4. |
| B8 | Refresh token revoked/invalid_grant. | Không issue new session cho revoked credential. |
| B9 | 401 unauthenticated mutation. | Reject **before side effect**. |
| B10 | Token valid but resource forbidden. | 403; không thay ACL/return private payload. |

### 24.4. SQL race khác client race

Ngay cả khi client single-flight, **hai thiết bị** vẫn có thể gửi cùng logical operation hoặc user bấm từ nhiều cửa sổ. Backend DB uniqueness/transaction isolation phải enforce at-most-one. Client test fake server sequential chỉ là khởi đầu; server integration cần **barrier cho two concurrent inserts** và kiểm count 1.

### 24.5. Reconciliation endpoint

`GET /operations/{id}` phải account scoped và trả `Pending, Committed(serverRecordId), Rejected` (hoặc 404 theo contract khi chưa thấy). Một response 404 ngay sau timeout **chưa chắc** server tuyệt đối không commit nếu hệ thống eventual consistency/queue chưa xong; test contract phải quy định finality/polling/timeout. Không phát một POST khác key chỉ vì lookup tạm chưa thấy record.

## 25. Ma trận kiểm thử 48 ca: retry, timeout, auth và late result

Đây là **kế hoạch expected behavior**, không phải kết quả đã chạy. Mọi `T01–T48` độc lập: reset sandbox server, local outbox, account/session, token fixtures, virtual clock, request generations. Dùng transport fake để tạo thứ tự lỗi xác định; integration test xác nhận HTTP/database thật ở tầng phù hợp.

### 25.1. T01–T12: Retry policy, timeout và backoff

| Ca | Setup/fault | Hành vi phải có |
|---|---|---|
| **T01** | Safe GET bị DNS failure, sau đó 200. | Retry bounded, trả body đã validate. |
| **T02** | TLS certificate invalid. | Không bypass TLS hoặc retry vô hạn. |
| **T03** | GET trả 503 hai lần rồi 200, maxAttempts=3. | Đúng 3 attempts, success, không attempt 4. |
| **T04** | GET trả 503 ba lần, maxAttempts=3. | Dừng ở attempt thứ 3, báo retry exhausted. |
| **T05** | HTTP 403 từ GET protected. | Không schedule network retry hoặc refresh vô hạn. |
| **T06** | HTTP 422 vì input validation. | Không gửi lại payload không đổi. |
| **T07** | HTTP 429 + `Retry-After:60` ở t=0, jitter=2s. | Không attempt trước 60s; có thể muộn hơn. |
| **T08** | HTTP 429 + HTTP-date, client wall clock lệch. | Parse date và xử lý skew; không coi header là ms. |
| **T09** | Server chỉ gửi 1 chunk mỗi 8s, read timeout 10s. | Read inactivity timeout không được nhầm deadline tổng. |
| **T10** | Server gửi bytes đều nhưng call deadline 30s. | Toàn call bị giới hạn theo deadline đã cấu hình. |
| **T11** | User cancel khi attempt đang backoff. | Không có attempt mới; cancellation propagated. |
| **T12** | Overall logical deadline còn 3s nhưng attempt timeout cấu hình 5s. | Attempt respect remaining 3s, không vượt budget. |

### 25.2. T13–T24: Idempotency và dữ liệu khi lỗi mạng

| Ca | Setup/fault | Hành vi phải có |
|---|---|---|
| **T13** | `OP-301` POST chưa tới server, timeout. | Giữ operation pending; retry same key khi hợp lệ. |
| **T14** | Server commit report, response lost. | OutcomeUnknown; reconciliation/same-key retry → one record. |
| **T15** | Timeout xong app tạo key mới cho cùng OP. | Test **FAIL** nếu tạo duplicate; implementation phải reuse key. |
| **T16** | Same key/payload/owner POST 8 lần. | Server count **1**, response replay nhất quán. |
| **T17** | Same key nhưng payload fingerprint khác. | Reject conflict; không ghi payload thứ hai. |
| **T18** | A key bị B claim. | Không cấp B quyền xem/trả result của A. |
| **T19** | Hai concurrent POST cùng key. | DB transaction uniqueness, count 1. |
| **T20** | Idempotency TTL hết, outbox retry sau lâu. | Reconcile by business ID/defined policy, không tạo mù. |
| **T21** | POST server commit, client canceled trước ACK. | Không báo “server chưa tạo”, giữ trạng thái uncertain/reconcile. |
| **T22** | Outbox queued, process killed/restarted. | Còn stable key/owner/payload reference. |
| **T23** | Backend `GET /operations/OP-301` trả Pending sau timeout. | Không tự mark Synced hoặc phát key mới. |
| **T24** | Backend báo Committed R-101, local ACK cũ về sau. | Final state Synced đúng một lần; không duplicate record. |

### 25.3. T25–T36: 401, refresh, 403 và đổi phiên

| Ca | Setup/fault | Hành vi phải có |
|---|---|---|
| **T25** | AT-A1 hết hạn, request 401, refresh AT-A2, retry 200. | Một refresh, đúng token mới, trả success. |
| **T26** | Hai requests dùng AT-A1 cùng bị 401. | **Single-flight**: một refresh cho cùng credential generation. |
| **T27** | Request 401 với AT-A1 sau khi store đã có AT-A2. | Reuse AT-A2, không refresh lần hai. |
| **T28** | Retry bằng AT-A2 vẫn 401. | Stop bounded, AuthRequired; không loop. |
| **T29** | Auth refresh trả `invalid_grant`. | Invalidate session theo policy, không retry như 503. |
| **T30** | Refresh network timeout (rotation outcome unknown). | Không khẳng định success/failure giả; follow IdP recovery policy. |
| **T31** | Request trả 403 khi auth còn valid. | Không refresh để cố vượt forbidden. |
| **T32** | Request 401 → refresh một lần → 403. | Dừng ở 403, không retry thêm. |
| **T33** | Logout A trong khi refresh A pending. | Completion A không lưu token vào session hiện tại. |
| **T34** | Logout A, login **A lại** gen mới, refresh cũ trả. | Old A completion không ghi vào new A session. |
| **T35** | Logout A, login B, callback HTTP của A trả. | Không áp data A vào B UI/cache. |
| **T36** | Refresh operation cũ fail sau khi phiên mới bắt đầu. | Không xóa inFlight task/token phiên mới. |

### 25.4. T37–T48: Kết quả đến muộn và phiên bản dữ liệu

| Ca | Setup/fault | Hành vi phải có |
|---|---|---|
| **T37** | Q-401 “điện” bắt đầu, Q-402 “nước” sau, Q-402 về trước. | Results cuối chỉ là “nước”. |
| **T38** | Q-401 bị cancel nhưng fake trả late success. | Guard generation vẫn discard Q-401. |
| **T39** | Q-401 late timeout/error sau Q-402 success. | Không hiển thị lỗi cho query đã cũ. |
| **T40** | Search tab A gen5, tab B gen6 độc lập. | Tab B không vô hiệu hóa stream A không liên quan. |
| **T41** | Pagination page2 cho filter cũ về sau page1 filter mới. | Không append page2 cũ. |
| **T42** | Async form validation input cũ về sau input mới. | Không sửa validation state của input mới. |
| **T43** | PATCH v3 tới server khi v4 đã current. | Server 412/409, không overwrite v4. |
| **T44** | Stale HTTP 200 chứa revision v3 về sau v4. | Local không hạ xuống v3; query canonical khi cần. |
| **T45** | OP-301 committed A nhưng callback về sau B login. | B UI không đổi, A operation cần reconciliation riêng. |
| **T46** | Q-401 fail trễ khi ViewModel/scene đã bị dispose. | Không update destroyed state holder, không leak. |
| **T47** | Hai different accounts cùng `uiGeneration=5`. | Owner/session generation vẫn chặn cross-account apply. |
| **T48** | Network retry, refresh, Q-new và account switch cùng lúc. | Bất biến: budget, single-flight, owner guard, server count đúng. |

### 25.5. Chứng cứ cho test

| Khu vực | Cần lưu trong test report | Không nên log |
|---|---|---|
| Retry | Case ID, attempt count, categories, virtual elapsed times, eligibleAt. | Raw URLs có secrets, auth headers. |
| Auth | Mã kết quả 401/403/refresh outcome, **token generation** (không giá trị token), refresh count. | Bearer/refresh token, cookies. |
| Mutation | Owner thử A/B dạng fixture, operation ID giả, server record count/fingerprint status. | Nội dung report thật, full body, payment data. |
| Search | Query generation và outcome applied/discarded. | Raw search text người dùng thật. |
| DB | Row count, revision, synthetic checksum, outbox status. | DB dump nguyên bản chứa PII. |

### 25.6. Đánh dấu INCONCLUSIVE khi chưa tạo được fault

Một test “timeout sau server commit” không được PASS nếu chỉ nhìn timeout phía client mà không có server commit evidence. Một test “có hai 401 đồng thời” không PASS nếu scheduler thực ra chạy tuần tự và request thứ hai đã dùng AT-A2. Một test “old response về trễ” không PASS nếu fake không thật sự đảo thứ tự. Ghi **INCONCLUSIVE**, sửa harness/barrier và chạy lại.

## 26. Bài thực hành: truy dấu 18 tình huống độc lập

### 26.1. Điều kiện chung

Ứng dụng có `A/B`, ghi chú `NOTE-101`, báo cáo `REPORT-101` và logical operation `OP-301`. Mỗi ca có một **sandbox server riêng đã reset** với account-scoped idempotency, trạng thái DB/outbox ban đầu được thiết lập trong từng ca. Fake clock dùng **mili-giây monotonic** trừ khi ghi khác; `Retry-After` trong câu hỏi dùng **giây**.

- **Retry budget** giả định `maxAttempts=3` **bao gồm lần gửi đầu tiên**, áp cho **safe GET**. Với POST có side effect, chỉ retry nếu server contract chứng minh idempotent, luôn cùng key.
- **Backoff** chọn sẵn trong ca có số liệu, không yêu cầu random; khi có `Retry-After`, thời điểm eligible không sớm hơn max(backoff, Retry-After).
- `AT-A1` là token cũ, `AT-A2` là token refresh mới; không có giá trị token thật được lưu/log.
- `Session generation` tăng khi logout/login, **kể cả login lại cùng A**.
- `Q-401` tìm “điện”; `Q-402` tìm “nước”, bắt đầu sau Q-401.
- `NOTE-101` version v3/v4 trong các ca riêng; backend có ETag + `If-Match` và user A là owner.
- `OP-301` đã persist ở local outbox cùng owner A và key ổn định, trừ khi ca ghi rõ khác.

**Các ca C1–C18 hoàn toàn độc lập**. Không lấy số lần retry, token mới, clock hoặc kết quả đã tạo của ca C1 sang C2. Mỗi ca yêu cầu nêu **kết luận, bằng chứng, số attempt/record hoặc thời điểm khi có dữ kiện, UI message và loại test**.

### 26.2. Đề bài C1–C18

| Ca | Dữ kiện riêng | Câu hỏi |
|---|---|---|
| **C1 — 503 phục hồi** | Safe GET trả 503, 503, 200; maxAttempts=3. | Có bao nhiêu attempts? Kết quả? |
| **C2 — Hết budget** | Safe GET trả 503 cho mọi attempt; maxAttempts=3. | Có được attempt thứ 4 không? |
| **C3 — Retry-After** | Tại t=0ms, GET trả 429 `Retry-After: 60`; backoff đã chọn 2.000ms. | Earliest eligible time? Được retry ở t=59.999ms không? |
| **C4 — Overall deadline** | t=0 start, attempt 1 timeout sau 4.000ms; backoff 1.000ms; logical deadline t=8.000ms; attempt 2 start t=5.000ms, configured per-attempt timeout 4.000ms. | Attempt 2 còn bao nhiêu ms hợp lệ? |
| **C5 — Timeout semantics** | Read inactivity timeout=10 giây; server gửi thêm chunk mỗi 8 giây; overall deadline=30 giây. | Read timeout có tự nổ ở 10s không? Điều gì giới hạn tổng? |
| **C6 — ACK mất** | POST `OP-301`, server commit `R-101` rồi ACK mất; client timeout. | Có thể nói “chưa có báo cáo” không? Retry bằng key nào? Count cuối? |
| **C7 — Trùng key, khác payload** | A POST `OP-301` với fingerprint F1 đã commit; A retry cùng key nhưng body thành F2. | Server nên làm gì? |
| **C8 — Hai POST cạnh tranh** | Hai requests `OP-301` cùng owner/payload/key đến server cùng lúc. | Ràng buộc nào bảo đảm count 1? |
| **C9 — 401 rồi thành công** | GET với AT-A1 → 401; refresh RT-A1 → AT-A2; replay GET → 200. | Tổng protected attempts/refresh requests? |
| **C10 — Hai 401 đồng thời** | Hai GET đồng thời dùng AT-A1, đều nhận 401; refresh token rotation được bật. | Refresh requests nên là bao nhiêu? |
| **C11 — 401 trễ và token đã mới** | Một request cũ AT-A1 về 401 khi coordinator đã lưu AT-A2 cho A/gen17. | Có cần refresh thêm lần nữa? |
| **C12 — 401 rồi 403** | GET AT-A1 → 401, refresh → AT-A2, GET retry → 403. | Có refresh lại hoặc retry 403 không? |
| **C13 — invalid_grant** | Refresh RT-A1 trả verified `invalid_grant`. | Session/UI/outbox ở trạng thái nào? |
| **C14 — Logout đổi account** | Q-401 thuộc A/gen17, A logout, B login gen18, response Q-401 đến. | Có áp vào UI B không? |
| **C15 — Login lại cùng A** | Refresh A/gen17 bắt đầu; A logout rồi login lại A/gen18; refresh gen17 trả AT-A2. | Có lưu AT-A2 vào phiên mới không? |
| **C16 — Hai kết quả đảo thứ tự** | Q-401 bắt đầu t=0, Q-402 t=100ms; Q-402 về t=300ms, Q-401 về t=900ms. | Results cuối thuộc query nào? |
| **C17 — Version cũ** | `NOTE-101` server đã ở v4, PATCH với `If-Match:"v3"` tới; đồng thời client có một response cũ chứa v3. | Server/client xử lý thế nào? |
| **C18 — Cancel sau commit** | A POST `OP-301`; backend commit R-101; A bấm Cancel rồi logout trước ACK. B login khi ACK A về. | Result UI B? Remote side effect? Reconcile ở đâu? |

### 26.3. Bài nộp

1. Vẽ sơ đồ **intent → operation/outbox → network attempts → server commit → reconciliation → UI**.
2. Lập bảng 18 ca: error category, retry decision, attempt count/earliest retry, current owner/gen, local/outbox final state, server record count và evidence.
3. Phân biệt **C6** và **C18**: cả hai đã commit server; cancellation/logout không làm R-101 biến mất.
4. Với **C3/C4/C5**, tính thời gian rõ đơn vị và kiểm overall deadline không bị per-attempt timeout kéo dài.
5. Với **C9/C10/C11/C12/C13/C15**, đánh dấu các nhánh refresh single-flight, reuse current token, terminal AuthRequired và stale refresh.
6. Với **C14/C16/C17**, dùng request identity và record revision để chặn late results.
7. Viết ít nhất 8 unit/contract tests, trong đó có **server commit + lost ACK**, **two concurrent same-key POST**, **two 401 + token rotation**, **same-account relogin**, **Q-401 late after Q-402**.
8. Đề xuất log schema tối thiểu: `case_id, platform, operation_category, attempt_index, error_class, outcome, elapsed_ms`, không có giá trị access/refresh token hay nội dung note.

### 26.4. Thang đánh giá

| Tiêu chí | Tỷ trọng đề xuất |
|---|---:|
| Phân loại retry/timeout và đúng số attempt/timing | 25% |
| Idempotency/backend exactly-one effect | 25% |
| Refresh single-flight và session guard | 20% |
| Late-result/version/ownership guards | 20% |
| Test evidence, log sạch và giới hạn của fake | 10% |

Đây là thang chấm **mang tính đào tạo**, không phải chuẩn bắt buộc. Nếu một bài làm cho C6/C18 tạo hai báo cáo hoặc C14/C15 đưa token/dữ liệu phiên cũ sang phiên mới, nên coi là **lỗi correctness/security nghiêm trọng** dù cộng điểm phần khác cao.

## 27. Đáp án và giải thích C1–C18

### 27.1. Bảng đáp án tóm tắt

| Ca | Đáp án | Bằng chứng/guard cần có |
|---|---|---|
| **C1** | **3 protected GET attempts**, kết thúc 200. | Fake trả đúng 503,503,200; không attempt 4. |
| **C2** | **3 attempts**, cuối là retry-exhausted; **không** attempt 4. | Count bằng 3 sau advance đủ virtual time. |
| **C3** | Earliest `t=60.000ms`; t=59.999ms **không được gửi**. | `max(2.000, 60.000)=60.000ms`. |
| **C4** | Attempt 2 còn **3.000ms** trước overall deadline, không đủ 4.000ms per-attempt. | Deadline `8.000−5.000=3.000ms`. |
| **C5** | Không có inactivity timeout tại 10s nếu cứ 8s có dữ liệu hợp lệ; tổng bị giới hạn bởi **30s overall deadline**. | Test cả chunk timestamps và call-level timer. |
| **C6** | **UnknownOutcome** từ client, không nói “chưa có”; retry **cùng OP-301**/query status → server count **1**. | Backend đã commit R-101 trước lost ACK. |
| **C7** | Reject fingerprint mismatch, không tạo/update payload F2 từ cùng key. | Same key/F1 đã bound; giữ R-101. |
| **C8** | Server DB unique/transaction/atomic key claim; count **1**. | Concurrent barrier + account-scoped key. |
| **C9** | **2 protected GET attempts**, **1 refresh request**, kết quả 200. | Original AT-A1, retry AT-A2. |
| **C10** | **1 refresh network request** cho cả hai 401 cùng credential generation. | Single-flight + token rotation atomic. |
| **C11** | **Không cần refresh lần nữa**; dùng AT-A2 nếu operation còn hợp lệ và budget cho retry. | So failed token AT-A1 với current AT-A2. |
| **C12** | Sau refresh 1 lần, 403 là terminal authorization outcome; **không** refresh lần hai/retry mù. | 2 protected attempts, 1 refresh. |
| **C13** | Chuyển `AuthRequired`/signed out theo policy; dừng protected requests, bảo vệ pending outbox. | Verified invalid_grant không phải 503. |
| **C14** | **Không** áp Q-401 vào UI B. | Owner A/gen17 khác B/gen18. |
| **C15** | **Không** lưu AT-A2 cũ vào A/gen18. | Generation mismatch dù account ID cùng A. |
| **C16** | Hiển thị **Q-402 “nước”**, bỏ Q-401 đến t=900ms. | Latest request identity quyết định. |
| **C17** | Server không chấp nhận PATCH v3 lên v4 (412/409 theo contract); client không overwrite v4 bằng response v3. | ETag/If-Match + version guard. |
| **C18** | Không áp ACK A vào B; **R-101 vẫn đã commit**; A operation cần reconcile theo owner A. | B UI unchanged, server count 1, A outbox xử lý khi authorized. |

### 27.2. C1/C2: đếm attempts không nhầm retries

`maxAttempts=3` **bao gồm lần đầu**, nên:

~~~text
C1: attempt #1 -> 503
    attempt #2 -> 503
    attempt #3 -> 200
    result -> Success

C2: attempt #1 -> 503
    attempt #2 -> 503
    attempt #3 -> 503
    result -> RetryExhausted, no attempt #4
~~~

Không dùng biến `retryCount==3` để ngầm tạo **4 attempts** trừ khi API định nghĩa rõ “maxRetries” khác “maxAttempts”. Contract/test names nên ghi đơn vị này ngay trong chữ.

### 27.3. C3: Retry-After thắng jitter

\[
\begin{aligned}
t_0 &= 0\ \mathrm{ms},\\
\text{backoff} &= 2\,000\ \mathrm{ms},\\
\text{RetryAfter} &= 60\ \mathrm{s}
                         =60\,000\ \mathrm{ms},\\
t_\text{eligible} &= t_0+\max(2\,000,60\,000)
                         = \boxed{60\,000\ \mathrm{ms}}.
\end{aligned}
\]

`t=59.999ms` vẫn chưa đủ điều kiện; `t≥60.000ms` mới *eligible*, còn OS scheduling/network policy có thể khiến request chạy sau đó. Test bằng fake monotonic clock, không sleep 60 giây.

### 27.4. C4: overall deadline cắt attempt 2

Attempt 1 kết thúc ở t=4.000ms, backoff 1.000ms → attempt 2 bắt đầu **t=5.000ms**. Deadline tổng **t=8.000ms**, vậy:

\[
remaining = 8\,000-5\,000
=\boxed{3\,000\ \mathrm{ms}}.
\]

Nếu attempt 2 được phép chạy đủ 4.000ms riêng, nó kết thúc tới t=9.000ms và vượt deadline tổng. Implementation có deadline 8.000ms phải propagate remaining budget xuống HTTP/Task timeout hoặc cancel theo policy. Mốc deadline có thể tính theo monotonic clock, không bị device wall-clock bị chỉnh.

### 27.5. C5: inactivity timeout khác call deadline

Chunk ở 0s, 8s, 16s, 24s giữ khoảng im lặng dưới 10s, nên **read inactivity timeout 10s chưa tự phát** theo giả định các chunk thật sự đến. Overall deadline 30s vẫn giới hạn request; nếu resource hoàn thành trước 30s thì success, nếu chưa xong thì deadline sẽ dừng. Không kết luận chắc chắn “timeout 30s đã nổ” nếu đề chưa nói resource hoàn thành lúc nào; chỉ nêu **trần tổng**.

### 27.6. C6/C8/C18: backend đã commit, callback có thể vô nghĩa với UI

~~~mermaid
sequenceDiagram
    participant C as App A
    participant API as Sandbox API
    participant B as UI Account B
    C->>API: POST OP-301 key=OP-301
    API->>API: Commit R-101 once
    API--xC: ACK lost / client timeout
    C->>C: Outbox UnknownOutcome
    C->>API: Reconcile OP-301 or same-key retry
    API-->>C: R-101 already committed
    Note over C: Persist result only in owner A scope
    C-->>B: Never apply A result to B
~~~

**C6:** server count 1; client không nói “chưa gửi”. **C8:** hai incoming requests cạnh tranh vẫn count 1 nhờ server unique transaction (không nhờ timing). **C18:** user cancel/logout sau commit không xóa R-101; B không nhận UI result A, A outbox được reconcile về sau theo policy. Nếu sản phẩm hỗ trợ cancel remote side effect, cần API cancel và server-confirmed outcome riêng, không dựa vào `Task.cancel()`.

### 27.7. C7: key trùng mà payload khác

Khi `OP-301/F1` đã commit, replay `OP-301/F2` là **một logical key bị dùng sai**. Server nên trả conflict và **không** tạo record thứ hai hoặc thay record cũ. Nếu user chủ động sửa báo cáo, tạo một **edit operation riêng** với revision precondition, không giả cùng key đại diện payload mới.

### 27.8. C9/C10/C11/C12: bảng auth

| Ca | Protected requests | Refresh requests | Final |
|---|---:|---:|---|
| C9 | 2 | 1 | 200 với AT-A2. |
| C10 | 2 initial GET + tối đa 2 replay GET, tùy fixture | **1** | Cả hai dùng token AT-A2 nếu còn session. |
| C11 | 1 GET cũ đã 401; replay nếu hợp lệ | **0 thêm** | Dùng current AT-A2. |
| C12 | 2 | 1 | 403 terminal, không refresh thêm. |

Tại C10, số protected attempts sau refresh **phụ thuộc cả hai requests còn active/cancel hay không**; đề chỉ bắt buộc một network refresh. Đừng tự ghi “chắc chắn 4 requests” nếu một caller đã bị user hủy giữa chừng.

### 27.9. C13/C15: phiên hợp lệ quan trọng hơn token refresh trả về

**C13:** `invalid_grant` xác nhận RT-A1 không hợp lệ theo IdP → AuthRequired, chặn protected sends, cho login lại; outbox local tiếp tục giữ theo policy nhưng không tự sync bằng credential sai. **C15:** A/gen17 đã logout, A/gen18 là **phiên mới**; dù refresh gen17 thành công với AT-A2, không được persist vào gen18. Backend auth/session logic vẫn là ranh giới bảo vệ cuối.

### 27.10. C14/C16: latest intent và owner guard

**C14:** A/gen17 response phải bị discard khỏi UI B/gen18. **C16:** user mới muốn “nước”; Q-402 về tại 300ms, Q-401 về 900ms, nên vẫn hiển thị “nước”. Không chọn response 900ms là mới nhất chỉ vì timestamp nhận lớn hơn. Error states, pagination và cached data cũng phải giữ cùng request identity.

### 27.11. C17: concurrency control hai phía

Nếu NOTE-101 v4 đã trên server, PATCH `If-Match:"v3"` là stale write → server trả 412/409 theo contract, không giảm version xuống v3. Nếu client sau đó nhận GET 200 chứa v3 cũ, UI/repository vẫn **không** ghi đè v4. Có thể re-fetch v4 hoặc chạy conflict merge theo product policy. Số phiên bản là **revision theo resource**, không cần đồng bộ với UI query generation.

### 27.12. Mẫu thông điệp UX

| Trạng thái | Microcopy phù hợp |
|---|---|
| Đang backoff vì 429 | “Máy chủ đang giới hạn yêu cầu. Ứng dụng sẽ thử lại khi được phép.” |
| POST timeout không rõ commit | “Chưa xác nhận được kết quả gửi. Dữ liệu đã lưu trên thiết bị; đang kiểm tra lại.” |
| Auth refresh recovered | Không cần báo error giả; tiếp tục thao tác hợp lệ. |
| Refresh invalid_grant | “Phiên đăng nhập đã hết hiệu lực. Vui lòng đăng nhập lại để tiếp tục đồng bộ.” |
| 403 | “Tài khoản hiện tại không có quyền thực hiện thao tác này.” |
| 409/412 | “Dữ liệu đã được cập nhật ở nơi khác. Hãy xem thay đổi trước khi lưu.” |
| Search query cũ trả muộn | Không đổi màn, không báo lỗi cho query người dùng không còn chọn. |
| User cancel sau gửi | “Đã dừng theo dõi ở đây; kết quả trước đó có thể cần kiểm tra lại.” nếu đã có side effect unknown. |

Không nói “Đã tạo thành công” trước server ACK/reconciliation và không nói “Chưa hề gửi” khi request có thể đã commit.

## 28. Thiết kế test harness có bằng chứng, không chỉ một loạt fake responses

### 28.1. Test schedule theo thời gian

Một scheduler cho deterministic tests nhận các sự kiện dưới dạng:

~~~text
At 0ms:
  start Q-401 with owner=A, uiGen=11
At 100ms:
  start Q-402 with owner=A, uiGen=12
At 300ms:
  deliver success Q-402
At 900ms:
  deliver success Q-401

Assertions at 900ms:
  latestQuery = Q-402
  visibleResultGeneration = 12
  Q-401 was discarded
  no extra request was triggered by Q-401 completion
~~~

Khi dùng `advanceTimeBy`/virtual clock, cần đảm bảo **flush các jobs đã được schedule ở đúng thời điểm**. Trong Kotlin coroutines.test, các test dispatchers và `TestCoroutineScheduler` phải được inject cùng nguồn; trong Swift dùng clock/test transport/barriers có thể điều khiển. Không hardcode `delay(900)` production chỉ để làm test ra đúng thứ tự.

### 28.2. Fake server có commit ledger

~~~typescript
type ReportRecord = {
  owner: string;
  key: string;
  fingerprint: string;
  serverId: string;
};

class SequentialTestLedger {
  private records = new Map<string, ReportRecord>();

  commit(owner: string, key: string, fingerprint: string) {
    const scopedKey = owner + ":" + key;
    const old = this.records.get(scopedKey);
    if (old) {
      if (old.fingerprint !== fingerprint) {
        return { kind: "conflict" as const };
      }
      return { kind: "existing" as const, record: old };
    }
    const record: ReportRecord = {
      owner, key, fingerprint,
      serverId: "R-" + (this.records.size + 1)
    };
    this.records.set(scopedKey, record);
    return { kind: "created" as const, record };
  }

  count(): number {
    return this.records.size;
  }
}

const ledger = new SequentialTestLedger();
const first = ledger.commit("A", "OP-301", "F1");
// Fake transport loses the first HTTP response after commit.
const replay = ledger.commit("A", "OP-301", "F1");
if (first.kind !== "created" ||
    replay.kind !== "existing" ||
    ledger.count() !== 1) {
  throw new Error("Expected one intended server effect");
}
~~~

**Giới hạn:** `SequentialTestLedger` trong JavaScript chạy từng call tuần tự, chỉ đủ chứng minh **replay**; nó **không** mô phỏng race transaction concurrency thực, TTL, backend auth hoặc cross-process idempotency. Chỉ backend integration test với database/unique constraint + concurrent barrier mới chứng minh B5/T19.

### 28.3. Một backend concurrency test đáng chạy

~~~text
Setup:
  truncate sandbox tables for test owner A
  two independent HTTP clients C1 and C2
  both authenticated as A
  same key OP-301 and same request fingerprint F1

Barrier:
  release C1/C2 at the same logical moment
  backend test hook delays after key claim, before commit

Assert:
  exactly 1 report row
  exactly 1 committed idempotency ledger row
  responses share same server record ID or safe pending/replay
  neither transaction commits an additional report
~~~

Không cần hứa hai threads chạy đúng cùng CPU cycle; **điểm kiểm tra đồng thời là contention ở DB/key claim**. Test phải verify barrier thật sự được kích hoạt. Nếu test chỉ gửi tuần tự, kết quả PASS không chứng minh concurrency.

### 28.4. Biên tỉ lệ thời gian

| Kiểm thử | Clock/đơn vị | Assert |
|---|---|---|
| 429 Retry-After 60s | elapsed ms: 0 → 59.999 → 60.000 | Attempts không tăng trước 60.000ms. |
| Overall deadline | t0=0, deadline t=8.000 | Attempt ở t5.000 không được vượt 3.000ms còn lại. |
| 401 two callers | Barrier IdP refresh | Network refresh count = 1. |
| Search late result | Q-402 at 300ms, Q-401 at 900ms | UI source stays Q-402. |
| Process restart | DB persisted, runtime wiped | Same operation key, no double submit. |

### 28.5. Property-based và state-machine tests

Ngoài các ca cụ thể, tạo nhiều sequence ngẫu nhiên có seed (và ghi seed để reproduce):

- Có thể chèn `429, 503, Timeout, 200, Cancel` ở các vị trí.
- Request GET có thể bắt đầu/hủy/hoàn thành đảo thứ tự.
- Account A/B có thể login/logout giữa các events.
- Server có thể commit trước response loss cho cùng operation.
- Revision v3/v4 có thể đến theo thứ tự đảo.

Sau **mọi bước**, assert invariants I1–I8. Seed phải đủ tái lập bug; test failure cần shrink sequence để chỉ ra đoạn tối thiểu (ví dụ `start Q401, start Q402, deliver Q402, deliver Q401`). Không coi randomized test thay những ca fixed làm baseline, và không đưa random PII/production token vào fixtures.

### 28.6. Observability gọn và an toàn

~~~csv
case_code,platform,operation,attempt_index,event,outcome,elapsed_ms
T07,android,safe_get,1,http429,waiting_retry,0
T14,ios,create_report,1,ack_lost,needs_reconciliation,4000
T26,android,auth_refresh,1,parallel_401,singleflight,220
T34,ios,auth_refresh,1,old_session_result,discarded,180
T38,android,search,1,late_success,ignored,900
T43,ios,note_patch,1,http412,conflict,135
~~~

Số elapsed ở đây là **fixtures**, không phải số đo trên thiết bị thật. Log không chứa access/refresh token, full request body, raw query text, URL có secrets, user email, signed credentials, report contents. Khi cần correlation, dùng **opaque scoped trace ID** có retention/ACL, không đưa `OP-301` giả thành mẫu logging cho data thật không được làm sạch.

### 28.7. Evidence tối thiểu khi báo PASS

Một báo cáo test cần nêu rõ: condition injected, inject layer (unit/transport/device), actual observed error/result, attempt count, clock units, current owner/gen, local outbox revision, backend record count và cleanup status. **INCONCLUSIVE** nếu fake đã phát 503 nhưng code không đi qua RetryCoordinator thật, hoặc nếu chưa xác minh server commit trong case lost ACK.

## 29. Anti-pattern: các cách khiến retry và late result phá dữ liệu

| Sai lầm | Hậu quả | Kiểm thử hoặc sửa |
|---|---|---|
| Gọi `request()` lại vô hạn khi catch mọi lỗi. | Retry storm/battery drain, lỗi 403/422 cũng spam. | Error taxonomy, maxAttempts/deadline. |
| Dùng `attempts=3` nhưng cho **3 retries** sau lần đầu. | Tạo 4 attempts ngoài budget. | Test đếm cả lần đầu. |
| Retry POST tạo report bằng key mới sau timeout. | Hai báo cáo cho một thao tác. | Stable key + backend idempotency. |
| Tin timeout nghĩa server chưa commit. | Lặp side effect hoặc UI báo sai. | Server commit then ACK lost test. |
| Cho client tự nói đã Synced khi HTTP request được gửi. | User tưởng đã lưu cloud. | Chỉ mark Synced từ verified ACK/reconciliation. |
| Chỉ dùng `HTTP 200` làm phép kiểm đúng. | Payload không đúng owner/version/schema vẫn được áp. | Typed validation trước state update. |
| Coi 401 là lỗi Internet và retry backoff. | Không sửa auth, lặp request vô hạn. | Controlled refresh path. |
| Coi 403 là access token hết hạn. | Refresh lặp, cố vượt authorization. | No refresh/retry on 403. |
| Backend trả 419 mà app coi là chuẩn HTTP không cần contract. | Mapping sai, khó debug. | Nêu business-specific status contract. |
| Hai 401 cùng xoay refresh token hai lần. | Token rotation race/logout bất ngờ. | Single-flight test. |
| Refresh xong không kiểm user đã logout. | Old token resurrect session. | Owner + session generation check. |
| Login A lần 2 mà giữ generation cũ. | Refresh session cũ ghi vào phiên A mới. | Generation per login incarnation. |
| AuthCoordinator chỉ có `isRefreshing` Boolean nhưng actor reenters sau await. | Hai refresh cùng chạy. | Store in-flight task before await; reentrancy tests. |
| Refresh task cũ clear `inFlight` của session mới. | Race mất ownership của Task mới. | Compare task identity/generation. |
| Invalid_grant được retry như 503. | Đốt request/không dừng phiên hỏng. | AuthRequired terminal for verified invalid grant. |
| Refresh timeout được coi chắc chắn refresh token chưa rotate. | Replay token cũ/race với IdP. | Model uncertain outcome and IdP contract. |
| Ghi tokens vào logging interceptor/analytics. | Lộ credential. | Redacted header/body tracing. |
| Dùng network reachability làm bằng chứng response thành công. | DNS/TLS/HTTP 5xx vẫn không tới app logic. | Test actual transport/status. |
| Tin `Task.cancel()` làm server rollback POST. | Báo “chưa gửi” sai. | Reconcile mutation. |
| Bắt `CancellationException` rồi biến thành retryable IOException. | Job bị hủy vẫn chạy tiếp. | Propagate cancellation. |
| Dùng `catch(Throwable)` production và retry mọi thứ. | Bắt OOM/LinkageError/hỏng state nghiêm trọng. | Chỉ catch classified failures. |
| Không phân biệt connect/read/call timeout. | Test thành công giả, deadline sai. | Phase-specific transport tests. |
| Dùng inactivity timeout để khống chế tổng upload. | Stream đều có thể kéo dài không hạn. | Overall call/resource deadline. |
| Config deadline tổng 8s nhưng attempt thứ hai chạy 4s từ t=5s. | Vượt budget tới t=9s. | Remaining deadline propagation. |
| Dùng `Thread.sleep`/`Task.sleep` cứng trong unit tests. | Flaky, chậm và timing race không deterministic. | Fake clock/scheduler/barriers. |
| Tạo random jitter nhưng unit test đòi đúng một delay cụ thể. | Test phụ thuộc seed/global random. | Inject random/verify bounds. |
| Jitter 2s thắng `Retry-After:60`. | Vi phạm rate limit. | Earliest=max(backoff, RetryAfter). |
| Parse `Retry-After: 60` thành 60ms. | Retry quá sớm. | Kiểm units + floor. |
| Parse HTTP-date bằng timezone/local date tùy tiện. | Retry lệch ngày/giờ. | HTTP-date parser/server-aware clock. |
| Retry 429 ngay trong WorkManager không tôn trọng schedule. | Busy-loop/ban tài khoản. | Durable eligibility/backoff. |
| Hai tầng retries độc lập không có tổng budget. | Amplification (3×3 requests). | End-to-end attempt budget. |
| Retry thành công nhưng vẫn giữ một task retry pending. | Mutation gửi thêm lần nữa. | Cancel/complete durable scheduler state. |
| GET Q-401 về sau Q-402 nhưng được chọn theo response time. | UI quay lại query cũ. | Latest request identity wins. |
| Cancel Q-401 mà không có guard generation. | Fake late result vẫn update. | Guard cả success/error/pagination. |
| Query generation global cho mọi tab/window. | Tab B làm hỏng Tab A độc lập. | Per-stream generation scoped to owner. |
| Pagination cursor không gắn filter/query. | Trộn trang của hai bộ lọc. | Query identity includes cursor/filter. |
| Async validation cũ thay state input mới. | Form sai quyền submit. | Input snapshot + generation guard. |
| Chỉ kiểm string query mà không kiểm account. | Query giống nhau có thể leak data A sang B. | Owner and session generation. |
| UI response A ghi vào current account B. | Data leak/cross-account write. | Immutable owner from operation creation. |
| Mutation A đến trễ bị bỏ hoàn toàn không reconcile. | Server đã lưu nhưng local A không biết. | Owner-scoped operation ledger. |
| PATCH v3 response đến sau v4 và ghi đè v4. | Lost update. | ETag/If-Match và version guard. |
| Server chỉ tin `If-Match` mà bỏ ACL. | Người không có quyền vẫn có thể ghi. | Auth + authorization trước conditional mutation. |
| Idempotency key chỉ unique trong local app. | Hai devices vẫn tạo duplicate server. | Server DB unique/transaction. |
| `INSERT ON CONFLICT DO NOTHING` rồi luôn INSERT report. | Duplicate khi key đã tồn tại. | Transaction branch/ownership. |
| Fingerprint mismatch nhưng server replay result cũ như same request. | Giao dịch sai dữ liệu bị che. | Reject changed payload under same key. |
| B dùng OP-301 của A và nhận server result A. | Rò dữ liệu người dùng. | Scope keys by authenticated principal. |
| TTL idempotency hết rồi retry vô hạn. | Duplicate sau retention window. | Durable business key/reconciliation. |
| Một fake server tuần tự được coi chứng minh concurrent uniqueness. | Bỏ sót DB race. | Parallel barrier + DB integration test. |
| WorkManager `success()` bị hiểu là report đã Synced. | Outbox marked completed sai. | Distinguish Worker lifecycle and domain state. |
| Dùng force-stop để chứng minh callback background đúng hạn. | Khác OS termination/scheduling thực. | Scenario-specific lifecycle test. |
| Chỉ chụp screenshot mà không kiểm server record count. | Duplicate không phát hiện. | Independent DB/server oracle. |
| Ghi PASS dù không xác minh lỗi được inject. | False confidence. | INCONCLUSIVE + repeat with evidence. |

## 30. Checklist trước khi phát hành: policy, race và dữ liệu

### 30.1. API/client contract

- [ ] Mỗi endpoint được phân loại safe-read, idempotent mutation hoặc non-idempotent mutation.
- [ ] Có trạng thái outcome riêng cho timeout/unknown commit, canceled, confirmed success, rejected.
- [ ] HTTP 401, 403, 409/412, 429, 5xx và transport errors được map đúng.
- [ ] `Retry-After` đọc được delta seconds và HTTP-date nếu API có dùng.
- [ ] Retry budget được định nghĩa là maxAttempts hay maxRetries, không mơ hồ.
- [ ] Có overall logical deadline bên cạnh per-attempt timeout khi cần.
- [ ] Cancellation propagated; không tự retry request user đã hủy.
- [ ] Payload response 2xx được validate schema, owner, revision, business outcome.
- [ ] Không retry TLS error bằng cách tắt certificate verification.
- [ ] Không để logging interceptor ghi authorization headers/payload nhạy cảm.

### 30.2. Retry và network

- [ ] Safe GET có bounded retry với backoff/jitter.
- [ ] 403/422 không retry như lỗi transient.
- [ ] POST side effect chỉ retry với idempotency/reconciliation contract đã verified.
- [ ] Response-lost-after-server-commit được test riêng với evidence phía server.
- [ ] Có policy 429 floor, không chạy sớm dù jitter delay ngắn.
- [ ] Retry budget tính cả network/worker/auth layers, tránh amplification.
- [ ] Mọi retry dùng immutable operation owner/key/payload fingerprint.
- [ ] Retry không chạy tiếp sau logout/operation invalidation.
- [ ] Network/client retry không tự đánh dấu Synced trước server ACK.
- [ ] Có tests false/offline connected và timeouts từng phase trên transport thật.
- [ ] Background scheduling/persisted retry không hứa chạy đúng mili-giây.

### 30.3. Xác thực

- [ ] 401 có refresh budget và replay đúng một lần theo request policy.
- [ ] Hai 401 cùng credential generation dùng single-flight refresh.
- [ ] Caller nhận 401 muộn với old token reuse current token mới nếu phù hợp.
- [ ] Refresh token rotation được cập nhật atomic cả access/refresh.
- [ ] Invalid_grant/revoked chuyển AuthRequired, không retry như 503.
- [ ] Refresh timeout có branch unknown phù hợp IdP contract.
- [ ] 403 không kích hoạt refresh token vô hạn.
- [ ] Logout invalidates mọi in-flight old session results.
- [ ] Same-account relogin tăng session generation.
- [ ] Swift actor reentrancy và Kotlin mutex/coroutine races có tests cụ thể.
- [ ] Credentials không chia sẻ giữa account A/B hoặc scene trái scope.
- [ ] Token store/refresh response không đi vào logs hoặc data analytics.

### 30.4. Kết quả đến muộn

- [ ] Request identity gồm account, session generation, query/operation generation.
- [ ] UI chỉ áp response/errors của request hiện tại.
- [ ] Cancel request cũ không thay generation guard.
- [ ] Pagination/cursor/sort/filter không trộn kết quả khác query.
- [ ] Form async validation không áp kết quả input cũ cho input mới.
- [ ] Note/project response revision cũ không overwrite version mới.
- [ ] Server conditional writes dùng ETag/If-Match hoặc version precondition phù hợp.
- [ ] Operation mutation committed but UI stale vẫn reconcile trong đúng owner scope.
- [ ] Account A logout/B login không apply A response vào B.
- [ ] Login lại A gen mới không nhận kết quả từ gen cũ.
- [ ] iPad/multiwindow streams có generation riêng, không vô hiệu hóa nhau tùy tiện.

### 30.5. Backend và persistence

- [ ] `POST /reports` có server-side idempotency key scoping theo account/action.
- [ ] Cùng key + khác fingerprint bị reject rõ ràng.
- [ ] Concurrent same-key requests được khóa/serialize bằng DB transaction+unique.
- [ ] Server auth/ACL chạy trước side effect; client không tự chọn owner khác.
- [ ] Idempotency/result ledger commit atomic cùng business mutation.
- [ ] Idempotency TTL/retention có reconciliation path cho retries lâu.
- [ ] `GET /operations/{id}` account scoped, không leak result A cho B.
- [ ] Pending outbox/key/payload reference survive process death.
- [ ] Local DB version/confirmed server revision được lưu bền.
- [ ] Offline queue không sync khi chưa đúng tài khoản/credential.
- [ ] Thất bại 401/403 không tự xóa dữ liệu chưa đồng bộ trái policy.

### 30.6. Bằng chứng và chất lượng test

- [ ] Có unit tests fake clock, random source và result reducer.
- [ ] Có transport/contract tests cho HTTP headers, timeouts, 401/403/429.
- [ ] Có backend integration test concurrent same-key POST và version 412.
- [ ] Có auth tests two 401, invalid_grant, late refresh logout, same-account relogin.
- [ ] Có late result tests Q-401/Q-402 success, error, pagination, form validation.
- [ ] Có process restart tests outbox retention/idempotency key.
- [ ] Có server commit then ACK lost với server-side evidence.
- [ ] Có test clear pass/fail/inconclusive, setup/fault confirmed, cleanup.
- [ ] Không sử dụng tài khoản/credentials/data thật làm test fixtures.
- [ ] Log chỉ event category, attempt index, outcome, synthetic IDs và timing.
- [ ] Đã kiểm Android/iOS SDK/HTTP libraries ở versions dự án thật.

## 31. Câu hỏi tự kiểm tra và đáp án gợi ý

### 31.1. Câu hỏi

**Câu 1.** Một logical operation khác một network attempt như thế nào?

**Câu 2.** Vì sao HTTP timeout không được coi ngay là server chưa ghi dữ liệu?

**Câu 3.** Trạng thái `UnknownOutcome` khác `ConfirmedFailure` ở điểm nào?

**Câu 4.** Điều gì làm một request POST có thể retry an toàn dù POST không idempotent mặc định?

**Câu 5.** Idempotency key phải ổn định qua những vòng đời nào?

**Câu 6.** Nếu cùng key có payload fingerprint khác, server nên làm gì?

**Câu 7.** Vì sao `INSERT ... ON CONFLICT DO NOTHING` đơn thuần chưa đủ chống duplicate report?

**Câu 8.** `GET /operations/{id}` giúp giải quyết timeout như thế nào? Khi 404 có thể chưa phải kết luận cuối?

**Câu 9.** Kể tên bốn loại timeout hoặc deadline và ý nghĩa chính.

**Câu 10.** Vì sao các chunks tới mỗi 8 giây có thể không gây read timeout 10 giây dù tổng download 80 giây?

**Câu 11.** Tại t=5.000ms, logical deadline t=8.000ms, còn bao nhiêu ms cho attempt?

**Câu 12.** `maxAttempts=3` có bao gồm request đầu tiên không? Có thể có bao nhiêu retries?

**Câu 13.** Full jitter khác exponential backoff không jitter như thế nào và vì sao có ích?

**Câu 14.** HTTP `Retry-After` có những định dạng nào và đơn vị nào dễ bị sai?

**Câu 15.** 429 với `Retry-After:60` và backoff 2 giây tại t=0 cho retry sớm nhất ở mốc nào?

**Câu 16.** 401 và 403 khác nhau về refresh/retry như thế nào?

**Câu 17.** Vì sao hai requests cùng bị 401 không nên tự refresh RT-A1 song song?

**Câu 18.** Khi request dùng AT-A1 nhận 401 nhưng token store đã có AT-A2, cần làm gì trước khi refresh?

**Câu 19.** Nếu retry bằng AT-A2 vẫn bị 401 hoặc refresh trả `invalid_grant`, tránh vòng lặp thế nào?

**Câu 20.** Actor trong Swift có ngăn mọi race khi method `await` network không?

**Câu 21.** Logout A rồi login lại chính A nhưng generation mới: refresh cũ có hợp lệ để persist không?

**Câu 22.** Khi Q-401 bắt đầu trước Q-402, nhưng Q-401 về sau, tại sao không dùng timestamp response để chọn kết quả?

**Câu 23.** Vì sao `Task.cancel()`/`Job.cancel()` không thể thay request identity guard?

**Câu 24.** Late error từ Q-401 sau khi Q-402 success có được show toast lỗi trên UI Q-402 không?

**Câu 25.** Phân biệt xử lý late GET search và late POST mutation đã server commit.

**Câu 26.** Version v4 đã confirmed, response v3 về sau có được overwrite không? Server nên dùng protocol gì cho PATCH?

**Câu 27.** Điều gì có thể sai nếu retry budget tồn tại độc lập ở HTTP interceptor, use case và WorkManager?

**Câu 28.** `URLSessionConfiguration.timeoutIntervalForRequest` khác `timeoutIntervalForResource` thế nào?

**Câu 29.** Unit test fake server tuần tự có chứng minh backend chống hai request đồng thời không? Cần test gì?

**Câu 30.** Nêu tám trường dữ liệu evidence/test log an toàn và ít nhất bốn giá trị không được log.

### 31.2. Đáp án

1. Logical operation là một ý định nghiệp vụ có ID/key ổn định; network attempts là những lần gửi để hoàn thành ý định ấy, có attempt index và timeout riêng.
2. Client có thể timeout sau khi server commit nhưng ACK bị mất. Không nên tạo request mới với key mới cho cùng mutation.
3. UnknownOutcome nghĩa client chưa có bằng chứng kết quả cuối, server có thể đã làm; ConfirmedFailure là server/contract đã xác nhận không áp mutation hoặc đã reject rõ.
4. Có backend idempotency contract (same owner/key/fingerprint → one intended effect) hoặc cách reconcile chắc chắn trước retry, cùng authentication/authorization.
5. Qua transport retry, HTTP timeout, chuyển mạng, process restart, background job và mọi attempt của cùng operation cho đến final confirmation/retention policy.
6. Reject conflict/fingerprint mismatch, không tạo mutation mới hoặc âm thầm nhận payload khác.
7. Nếu vẫn luôn INSERT report sau nhánh conflict, cả requests duplicate vẫn tạo report. Phải branch theo key claim/transaction owner và unique constraint.
8. Cho client hỏi operation đã Pending, Committed hoặc Rejected khi ACK mất. 404 có thể là trạng thái chưa nhìn thấy của hệ thống eventual consistency nếu contract chưa cam kết finality.
9. Connect timeout (kết nối), read/inactivity timeout (chờ dữ liệu mới), call/resource timeout (toàn request/transfer), logical operation deadline (tổng mọi attempts).
10. Các lần nhận dữ liệu cách nhau dưới 10 giây reset inactivity timer; tổng cần call/resource deadline độc lập.
11. `8.000−5.000=3.000ms`.
12. Có theo định nghĩa ví dụ; tối đa **3 attempts**, tức **2 retries** sau lần đầu nếu tất cả retry-eligible.
13. Exponential backoff tăng cap theo số lần thất bại; jitter lấy delay ngẫu nhiên trong cap để tránh nhiều clients cùng request đồng thời. Vẫn phải tôn trọng Retry-After.
14. Delay-seconds (ví dụ 60 **giây**) hoặc HTTP-date (GMT). Dễ nhầm giây với ms và date với timezone địa phương.
15. `t=60.000ms`, không phải 2.000ms.
16. 401 có thể cần refresh token một lần khi session còn hợp lệ; 403 là forbidden, không retry/refresh để vượt quyền.
17. Có thể gây refresh storm/rotation race: refresh thứ hai dùng RT-A1 đã bị rotate. Single-flight theo credential/session generation.
18. So token đã dùng với token current; nếu khác và session vẫn đúng, có thể retry bằng AT-A2 theo budget mà không refresh lần nữa.
19. Dừng theo auth retry budget, chuyển AuthRequired/relogin và clear secrets theo policy; không lặp refresh mãi.
20. Không. Actor reenters qua `await`; phải lưu in-flight Task trước await và kiểm account/generation sau await, tránh task cũ xóa state mới.
21. Không. Same account ID không đồng nghĩa same login incarnation; generation khác thì drop refresh cũ.
22. Q-402 đại diện intent mới nhất; Q-401 về sau không còn là query đang hiện hành. Dùng request generation/identity.
23. Cancel là cooperative/best effort; callback có thể đã queued, transport có thể hoàn thành muộn và POST có thể đã commit. Guard và reconciliation vẫn cần.
24. Không. Error state cũng phải gắn request identity để không hiện thông báo lỗi của query cũ trên UI mới.
25. Late GET search thường discard khỏi UI; late POST mutation phải reconcile server effect theo owner/operation, dù UI phiên mới không nhận response.
26. Không. Version guard chặn v3; server dùng `ETag/If-Match` hoặc revision precondition và trả 412/409 nếu stale, sau khi kiểm authorization.
27. Retry amplification: ví dụ 3 tầng mỗi tầng 3 attempts có thể gây tới 27 lượt gửi nếu không phối hợp. Cần end-to-end budget và một owner của retry policy.
28. `timeoutIntervalForRequest` là khoảng chờ thêm dữ liệu/inactivity, timer reset khi dữ liệu đến; `timeoutIntervalForResource` giới hạn toàn transfer.
29. Không. Cần backend integration test có concurrency barrier, unique constraint/atomic transaction và assert một report row.
30. Ví dụ log: case ID, platform, build version, operation category, attempt index, error category, elapsed_ms, outcome, request generation/synthetic revision (có scope). Không log bearer/refresh token, raw query text, report contents, cookies, email, signed credentials hay full URL chứa secrets.

## 32. Tài liệu chính thức, giới hạn ví dụ và lưu ý phát hành

### 32.1. HTTP semantics và bảo mật xác thực

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP methods, idempotent semantics (mục 9.2.2), status codes 401/403/408/409/412/503 và `Retry-After`.
- [IETF RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests`, các status codes bổ sung.
- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache semantics cần cân nhắc khi kiểm stale GET/cached response.
- [IETF RFC 6749 — OAuth 2.0](https://www.rfc-editor.org/rfc/rfc6749.html): token endpoint và error `invalid_grant` theo contract OAuth.
- [IETF RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): security considerations, refresh token rotation/sender constraints và replay.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): BOLA/authorization, rate/resource limits và backend API security.

### 32.2. Android, Kotlin coroutines và HTTP testing

- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): `WorkManager Result.retry()`, backoff policy LINEAR/EXPONENTIAL, minimum backoff.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-work): tests/worker builder, WorkManager test helpers.
- [Android Developers — App architecture guide](https://developer.android.com/topic/architecture): responsibilities repository/domain/UI and testability.
- [Android Developers — Test apps on Android](https://developer.android.com/training/testing): local unit, instrumentation, test fixtures.
- [Kotlin coroutines — Coroutine testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, `StandardTestDispatcher`, `TestCoroutineScheduler`, virtual time.
- [Kotlin coroutines — Cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cooperative cancellation, `CancellationException` propagation, `withTimeout`.
- [OkHttp — Overview](https://square.github.io/okhttp/): HTTP client, interceptor/authenticator/timeout behavior.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/testing/): deterministic HTTP responses and request assertions.
- [OkHttp API — OkHttpClient](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/): connection/read/write/call timeout configuration (đối chiếu đúng version đang dùng).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): source of truth, local storage, sync and reliability.

### 32.3. Apple iOS, Swift concurrency và URLSession

- [Apple Developer — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration): session networking configuration, request/resource timeouts and background behavior.
- [Apple Developer — timeoutIntervalForRequest](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/timeoutintervalforrequest): thời gian chờ thêm dữ liệu và timer reset khi dữ liệu đến.
- [Apple Developer — timeoutIntervalForResource](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/timeoutintervalforresource): thời gian tổng cho resource transfer.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): request/response/tasks, upload/download và cancellation.
- [Apple Developer — URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol): custom protocol handling/test interception trong môi trường kiểm soát.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): asynchronous unit tests, expectations, lifecycle và test failures.
- [Apple Developer — Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency): `Task`, actors, cancellation và isolation.
- [Swift.org — The Swift Programming Language](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/): actor isolation, suspension và cooperative concurrency.
- [Apple Developer — Background URLSession](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)): background transfers khác foreground tasks, scheduling và relaunch.

### 32.4. Những giới hạn cần ghi rõ trước khi dùng trong sản phẩm

1. **Chỉ hoàn tất STEP 4 bài Markdown**: chưa biên dịch Kotlin/Swift/TypeScript, chưa chạy `runTest`/XCTest/MockWebServer, chưa dùng backend DB thật, chưa kiểm thử thiết bị và chưa qua vòng Content QA chuyên môn STEP 6.
2. **Fixtures không là chính sách OS:** `maxAttempts=3`, `Retry-After=60s`, timeout 4/5/10/12/30 giây, các mốc t=0/100/300/900ms, owner A/B và IDs `OP-301/Q-401/Q-402` chỉ để minh họa. Các số này không phải giá trị mặc định của OkHttp, URLSession hay WorkManager.
3. **Ngữ nghĩa timeout theo library version**: OkHttp `callTimeout/readTimeout` và Apple `timeoutIntervalForRequest/resource` có contract cụ thể; nếu đổi SDK hoặc wrapper library phải đọc tài liệu và điều chỉnh tests, không suy “mọi timeout giống nhau”.
4. **Không xây idempotency chỉ bằng client**: server cần DB uniqueness/transaction, auth/ACL, payload fingerprint, TTL và result replay/reconciliation. In-memory fake chỉ chứng minh reducer/protocol shape, không chứng minh concurrency thật.
5. **Không bắt mọi Throwable và tự retry**: code snippet Kotlin ở phần 14 minh họa đường `CancellationException` và chỉ catch `IOException`; production phải phân loại HTTP/status/transport cụ thể hơn, thêm budget, deadline và tránh nuốt các lỗi nghiêm trọng.
6. **Swift actor skeleton chưa hoàn chỉnh**: thiếu rotated refresh token atomicity, task identity/generation guard khi reentrant await và secure-store persistence. Mục 19 cố ý chỉ ra các nhánh fail phải được test trước production.
7. **HTTP status không đủ quyết định một mutation**: 200 còn cần schema/owner/revision validation; 401/403 phụ thuộc auth contract; 409 có thể là conflict hoặc existing idempotency result; 429 cần retry floor; timeout POST có thể là unknown commit.
8. **Cancellation không bảo đảm server rollback**: network cancellation/hủy màn/force-stop chỉ ảnh hưởng client lifecycle; nếu remote side effect đã commit thì cần server operation status/reconciliation.
9. **Clock và thời gian**: local monotonic elapsed tốt cho delay trong một boot; HTTP-date cần server-aware wall time/skew handling, persisted retry qua reboot cần chính sách bền. Tránh so sánh wall clock bị user chỉnh để kết luận elapsed timeout.
10. **Tài khoản và dữ liệu**: mọi client guard còn cần backend ACL, account-scoped cache, secure token storage và privacy-safe logging. Không đưa raw access/refresh token, request bodies hay dữ liệu sản xuất vào test reports.
11. **Phương pháp**: unit tests/fake clock giúp determinism; HTTP adapter/DB/device integration kiểm behavior thật. Không đánh dấu PASS cho “server commit then lost ACK” nếu chỉ inject timeout mà thiếu server record evidence.
12. **Phiên bản và vendor behavior**: Android Kotlin/OkHttp/Retrofit/WorkManager, iOS SwiftUI/StoreKit/URLSession, OAuth provider và API gateway có thể bổ sung retry/cache/transparency khác nhau. Khi phát hành cần review *actual versions* để tránh retry hai tầng hoặc xử lý 401 lặp ngoài dự kiến.

## 33. Tổng kết: retry phải giữ nguyên ý định, kết quả muộn phải giữ đúng chủ sở hữu

### 33.1. Bảy quy tắc

1. **Một thao tác nghiệp vụ, nhiều attempts nhưng một intended effect**: dùng durable idempotency key và server-side atomic uniqueness cho mutation.
2. **Timeout không phải confirmed failure**: server có thể đã commit; kiểm operation status hoặc retry an toàn cùng key.
3. **Retry có ngân sách và thời gian tối thiểu**: maxAttempts/deadline, exponential backoff+jitter, `Retry-After`; 403/validation không retry vô hạn.
4. **401 là vấn đề phiên, không phải mất mạng**: refresh single-flight theo credential generation, replay bounded, invalid_grant dừng an toàn.
5. **Cancellation không thay identity guard**: Q-401 có thể về sau Q-402; owner/session/request generation quyết định kết quả nào được áp.
6. **Mutation và read khác nhau**: late GET có thể bỏ UI result, nhưng late POST đã commit phải được reconcile theo owner và version.
7. **Bằng chứng đúng tầng**: pure reducer test đo logic, transport test đo HTTP, DB integration đo exactly-one, device test đo lifecycle; thiếu fault evidence thì INCONCLUSIVE.

### 33.2. Một flow kiểm thử cuối bài

~~~mermaid
flowchart TD
    ACTION[User intent, owner A, operation ID] --> PERSIST[Persist local operation and stable key]
    PERSIST --> SEND[Send attempt with budget and deadline]
    SEND --> CLASSIFY{Outcome?}
    CLASSIFY -->|401| AUTH[Single-flight refresh, same session generation]
    CLASSIFY -->|429 or transient| RETRY[Respect Retry-After/backoff and deadline]
    CLASSIFY -->|Timeout POST, unknown| RECON[Reconcile server operation]
    CLASSIFY -->|200 with valid data| GUARD[Owner, UI generation and version guard]
    CLASSIFY -->|403 or validation| TERMINAL[No blind retry]
    AUTH -->|valid same session| SEND
    RETRY -->|eligible| SEND
    RECON -->|confirmed commit| GUARD
    GUARD -->|current| COMMIT[Update UI and local state for correct owner]
    GUARD -->|stale| DISCARD[Discard stale UI projection, preserve server ledger]
    COMMIT --> EVIDENCE[Assert DB, server count and sanitized traces]
    DISCARD --> EVIDENCE
    TERMINAL --> EVIDENCE
~~~

### 33.3. Checklist một dòng để đánh giá mỗi lỗi

~~~text
Did we know:
  WHAT operation was attempted?
  WHO owned it, and which session generation?
  WHICH attempt/timeout/retry budget was used?
  WHEN was the next attempt eligible?
  WHETHER the server committed or the outcome is unknown?
  WHICH response belongs to current UI/entity revision?
  HOW do we prove no duplicate and no cross-account leak?
  WHAT evidence is safe to retain?
~~~

**Kết luận:** kiểm thử retry, timeout, lỗi xác thực và kết quả đến muộn không dừng ở chuyện giả lập một HTTP 500 rồi xem app có thử lại. Cần kiểm **ý định nghiệp vụ bất biến, số attempts có giới hạn, thời điểm retry hợp lệ, trạng thái xác thực thuộc đúng phiên, khả năng backend đã commit khi client timeout và guard chống response cũ ghi đè dữ liệu mới**. Trên Android, Kotlin coroutines, OkHttp/Retrofit, Room và WorkManager cần được nối bằng repository/outbox có thể kiểm thử; trên iOS, Swift concurrency, URLSession, actor và SwiftUI cần kiểm reentrancy/cancellation/request identity tương đương. Khi fake clock, transport kịch bản, DB/server ledger và thiết bị thật cung cấp bằng chứng độc lập, ứng dụng có thể phục hồi sau lỗi mạng mà **không tạo bản ghi trùng, không sống lại phiên đã logout và không hiển thị kết quả thuộc một yêu cầu đã lỗi thời**.
