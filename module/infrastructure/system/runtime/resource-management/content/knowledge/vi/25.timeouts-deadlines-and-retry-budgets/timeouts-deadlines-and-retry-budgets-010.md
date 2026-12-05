# Idempotency và điều kiện an toàn khi thực hiện lại

## 1. Vì sao retry có thể tạo side effect trùng?

Trong hệ thống phân tán, caller có thể gửi một yêu cầu nhưng không nhận được kết quả. Kết nối có thể đứt sau khi server đã commit; response có thể bị mất; client timeout trong khi server vẫn xử lý; broker có thể giao lại message khi worker đã tạo side effect nhưng chưa acknowledge.

Caller nhìn thấy lỗi timeout, nhưng không biết operation đã thất bại hay đã thành công mà response bị mất. Nếu gửi lại bằng một request mới, hệ thống có thể thực hiện cùng một ý định hai lần.

Ví dụ:
- Một lệnh thanh toán đã trừ tiền nhưng response bị mất; client retry và bị trừ lần nữa.
- Một worker đã gửi email nhưng crash trước ack; broker giao lại message và email được gửi lần hai.
- Một API tạo đơn hàng đã commit nhưng gateway timeout; client gửi lại và tạo đơn trùng.
- Một job provision máy ảo đã chạy xong nhưng scheduler không ghi nhận completion; lần retry tạo thêm máy mới.

Idempotency là cơ chế giúp nhiều lần gửi cùng một ý định chỉ tạo ra một hiệu ứng nghiệp vụ theo hợp đồng đã định. Nó đặc biệt quan trọng khi kết hợp timeout, deadline, retry budget, queue, executor và các resource có giới hạn.

Trong module RUNTIME_RESOURCE_MANAGEMENT, retry an toàn còn giúp tránh giữ thread, connection, buffer và request context qua nhiều attempt không cần thiết. Bài này trình bày operation identity, idempotency key, request fingerprint, atomic deduplication, kết quả không xác định, side effect bên ngoài, retry eligibility và các phép thử cần có.

## 2. Idempotency nghĩa là gì?

Một operation được xem là idempotent khi lặp lại cùng một ý định không làm hiệu ứng nghiệp vụ tăng thêm sau lần đầu. Hệ thống có thể nhận nhiều request, nhưng trạng thái cuối cùng và side effect được bảo vệ theo contract chỉ xảy ra một lần.

Ví dụ:
- Đặt trạng thái thiết bị thành OFF có thể idempotent: gọi một lần hay nhiều lần vẫn là OFF.
- Đặt địa chỉ giao hàng thành một giá trị cụ thể có thể idempotent nếu cùng một command/version.
- Tạo một payment charge mới thường không tự idempotent: mỗi lần gọi có thể tạo một lần charge.
- Tăng số dư thêm 100 là non-idempotent: thực hiện hai lần sẽ tăng 200.

Có thể hình dung idempotent state transition như đặt giá trị đích:

    set status = 'CANCELLED'

Lặp lại câu lệnh này vẫn để trạng thái ở CANCELLED, nếu không có side effect bổ sung phát sinh mỗi lần.

Ngược lại:

    balance = balance + 100

mỗi lần thực thi đều làm trạng thái thay đổi thêm. Muốn retry an toàn, cần operation ID hoặc idempotency record để nhận ra cùng một lệnh đã được áp dụng.

### 2.1. Idempotency không có nghĩa mọi response phải giống byte-for-byte

Một API có thể trả response đầu tiên là 201 Created và các lần lặp trả lại kết quả đã lưu, hoặc trả 200 với cùng resource ID. Điều quan trọng là cùng logical operation không tạo thêm hiệu ứng. Contract cần định nghĩa response replay, status khi operation đang chạy và cách xử lý payload khác nhau.

### 2.2. Idempotency khác deduplication đơn thuần

Deduplication loại bỏ message/request trùng theo một khóa. Idempotency còn định nghĩa kết quả nghiệp vụ và hành vi khi cùng operation được gọi lại.

Chỉ lưu "đã thấy key" rồi bỏ request tiếp theo có thể chưa đủ: caller cần biết kết quả trước đó, operation đang chạy hay thất bại, và key có được dùng với payload khác không.

## 3. Retry, replay và logical operation

- Retry là gửi lại operation vì attempt trước gặp lỗi hoặc không có kết quả xác nhận.
- Replay là phát lại một request/message đã được lưu hoặc nhận trước đó.
- Logical operation là ý định nghiệp vụ duy nhất mà mọi attempt đều đại diện.

Một logical operation có thể có nhiều transport attempt:

    Operation ID: order-submit-7f...
        Attempt 1 -> timeout, outcome unknown
        Attempt 2 -> response lost, outcome unknown
        Attempt 3 -> returns stored result

Ba attempt phải mang cùng identity. Nếu mỗi attempt tạo idempotency key mới, server không thể biết chúng là cùng một ý định.

### 3.1. Tạo key một lần cho mỗi ý định

Client tạo key khi người dùng hoặc workflow bắt đầu một operation, lưu key cùng trạng thái pending và tái sử dụng cho mọi retry của operation đó.

Không tạo key mới mỗi lần vòng lặp retry chạy. Không dùng timestamp đơn lẻ hoặc random value mới cho từng attempt.

Nếu process client restart trong lúc chờ kết quả, key cần được lưu bền vững đủ lâu để client có thể tiếp tục cùng operation.

### 3.2. Phân biệt request mới với retry

Hai lần thanh toán cùng số tiền có thể là hai ý định khác nhau. Không deduplicate chỉ dựa vào payload như account ID và amount; người dùng có thể thực sự muốn thực hiện hai khoản thanh toán giống nhau.

Idempotency key xác định ý định, còn request fingerprint xác nhận các attempt dùng cùng key có nội dung tương thích.

## 4. Idempotency key: scope, entropy và vòng đời

Một idempotency key là định danh ổn định cho một logical operation. Key thường do client hoặc gateway tạo và gửi trong header/body theo API contract.

Một key nên:
- Khó đoán và có entropy đủ cao, thường dùng UUID hoặc random token.
- Ổn định qua mọi retry của cùng operation.
- Khác nhau giữa hai ý định độc lập.
- Không chứa password, token, email hoặc dữ liệu nhạy cảm.
- Có scope rõ ràng theo tenant, principal, operation type hoặc endpoint.
- Có retention dài hơn retry/redelivery window.

Khóa database thường là tổ hợp:

    (tenant_id, operation_type, idempotency_key)

Không nên dùng key toàn cục không có scope nếu nhiều tenant hoặc nhiều loại operation có thể tình cờ dùng cùng giá trị.

### 4.1. Key không phải credential

Idempotency key không thay thế authentication hoặc authorization. Mọi retry vẫn phải xác thực caller và kiểm tra caller có quyền xem kết quả operation tương ứng hay không.

Không để người khác biết key là có thể đọc response nhạy cảm. Khi replay kết quả, kiểm tra ownership/tenant của record idempotency.

### 4.2. Key retention phải khớp retry horizon

Nếu xóa idempotency record sau 10 phút nhưng client hoặc broker có thể retry sau 24 giờ, request cũ có thể được xử lý lại như operation mới.

Retention nên dài hơn:
- Client retry window.
- API gateway/proxy retry window.
- Broker retention/redelivery window.
- Delayed retry/backoff window.
- Thời gian workflow có thể phục hồi sau outage.
- Khoảng trễ tối đa mà message cũ có thể xuất hiện lại.

Với thao tác tài chính hoặc side effect không thể đảo ngược, có thể cần giữ operation ID hoặc tombstone lâu dài theo yêu cầu audit và nghiệp vụ.

## 5. Request fingerprint: cùng key phải cùng ý định

Server nên lưu fingerprint của request đầu tiên. Fingerprint có thể là hash của biểu diễn canonical của các field nghiệp vụ có ý nghĩa.

Ví dụ fingerprint gồm:
- Tenant/principal scope.
- Operation type và API version.
- Resource/account/order ID.
- Amount/currency hoặc dữ liệu command.
- Các option làm thay đổi side effect.

Không đưa field không ổn định như trace ID, request timestamp, retry count hoặc header truyền tải vào fingerprint nếu chúng không thay đổi ý định nghiệp vụ.

Khi request mới dùng lại key:
- Fingerprint giống: đây có thể là retry hợp lệ; trả kết quả hoặc trạng thái operation hiện tại.
- Fingerprint khác: trả conflict/error theo API contract; không thực hiện side effect mới.

### 5.1. Canonicalization phải xác định

Hai JSON body có thứ tự field khác nhau có thể mang cùng ý nghĩa. Trước khi hash, chuẩn hóa representation: thứ tự field, số thập phân, Unicode, default value và cách biểu diễn null/omitted theo schema.

Không hash raw body nếu API cho phép các representation tương đương nhưng khác byte. Ngược lại, không bỏ field có thể làm thay đổi side effect.

### 5.2. Hash không thay thế validation

Fingerprint chỉ nhận diện nội dung, không xác nhận nội dung hợp lệ. Mỗi request vẫn cần schema validation, authorization, business validation và kiểm tra version/resource state phù hợp.

## 6. Lưu idempotency record cùng side effect trong một transaction

Với side effect nằm trong cùng database, cách mạnh nhất thường là bảo vệ idempotency record và business update trong cùng một transaction.

Một bảng khái niệm:

| Field | Vai trò |
|---|---|
| scope | Tenant/principal/operation namespace |
| idempotency_key | Identity của logical operation |
| request_hash | Fingerprint của payload |
| status | IN_PROGRESS hoặc SUCCEEDED/FAILED terminal |
| result_ref | ID/resource/result đã tạo |
| response_code | Kết quả API cần replay |
| created_at/expires_at | Retention và cleanup |

Đặt unique constraint trên scope và idempotency_key. Transaction thực hiện:
1. Thử insert idempotency record cho key.
2. Nếu key đã tồn tại, đọc record và so fingerprint.
3. Nếu record đã thành công, trả kết quả đã lưu.
4. Nếu request mới được quyền thực hiện, áp dụng business update.
5. Lưu result/resource ID và đánh dấu thành công.
6. Commit record và business update cùng nhau.

Ví dụ khái niệm:

    BEGIN;

    INSERT INTO idempotency_request(
        scope, idempotency_key, request_hash, status
    )
    VALUES (?, ?, ?, 'IN_PROGRESS');

    UPDATE inventory
       SET reserved = reserved + ?
     WHERE sku = ?
       AND available >= ?;

    INSERT INTO reservation(...);

    UPDATE idempotency_request
       SET status = 'SUCCEEDED',
           result_ref = ?
     WHERE scope = ?
       AND idempotency_key = ?;

    COMMIT;

Nếu transaction rollback, cả business update và idempotency record chưa hoàn tất đều rollback. Retry sau đó có thể thử lại. Nếu commit thành công nhưng response bị mất, retry thấy record SUCCEEDED và trả lại result_ref.

Đây là pseudo-SQL; cách xử lý unique conflict, locking và isolation phụ thuộc database.

### 6.1. Unique constraint là hàng rào concurrency

Hai request cùng key có thể đến đồng thời. Cả hai không được cùng vượt qua bước reserve key rồi thực hiện side effect.

Unique constraint hoặc atomic compare-and-set tại storage có thẩm quyền là hàng rào cuối cùng. In-memory map hoặc check-then-insert trong hai bước không đủ khi có nhiều thread/replica.

### 6.2. Không commit trạng thái IN_PROGRESS tách rời một cách tùy tiện

Với operation ngắn nằm trong một transaction DB, có thể insert key, áp dụng side effect và đánh dấu SUCCEEDED trong cùng transaction. Request trùng thường phải chờ transaction đầu commit/rollback hoặc nhận conflict theo database/API.

Nếu commit IN_PROGRESS riêng rồi process crash trước business update, record có thể bị kẹt mãi. Nếu dùng trạng thái IN_PROGRESS bền vững cho workflow dài, phải có lease owner, lease expiry, recovery và fencing token.

## 7. Xử lý request trùng đang chạy

Khi cùng key đến trong lúc operation đầu chưa hoàn tất, API cần quy định hành vi:

- Chờ operation đầu trong một giới hạn ngắn rồi replay kết quả.
- Trả 202 Accepted cùng operation ID và URL/status để caller polling.
- Trả 409 Conflict hoặc response retryable kèm Retry-After.
- Dùng trạng thái IN_PROGRESS và lease để một worker duy nhất sở hữu execution.

Không tạo một operation mới chỉ vì caller thứ hai không muốn chờ.

### 7.1. Không giữ thread/connection chỉ để chờ duplicate

Nếu operation có thể chạy lâu, tránh giữ JDBC connection hoặc worker thread trong lúc chờ kết quả chỉ để phục vụ request trùng. Lưu operation state bền vững, trả operation ID và cho caller polling hoặc nhận callback.

Nếu chờ trong thời gian ngắn, đặt deadline và giới hạn số waiter theo key để tránh duplicate flood tạo thêm tải.

### 7.2. Waiter timeout không hủy operation owner

Caller thứ hai có thể timeout khi đợi kết quả, nhưng operation đầu vẫn tiếp tục. Timeout của waiter không có nghĩa operation đã bị cancel hoặc side effect chưa xảy ra.

## 8. Kết quả không xác định sau timeout

Một lỗi nguy hiểm là timeout ở client không cho biết server đã thực hiện tới đâu.

Có ba tình huống:
1. Request chưa tới server: không có side effect.
2. Server nhận request nhưng transaction rollback: có thể retry theo contract.
3. Server commit xong nhưng response bị mất: retry phải lấy lại kết quả cũ.

Với network error, caller thường không thể tự phân biệt ba trường hợp. Vì vậy, nếu operation có side effect, retry cần dùng cùng idempotency key hoặc có API tra cứu operation status.

### 8.1. Không suy ra thất bại từ việc thiếu response

HTTP timeout, connection reset hoặc client cancellation chỉ mô tả trạng thái quan sát của caller. Server có thể vẫn đang chạy, database có thể đã commit, downstream có thể đã nhận lệnh.

Trước khi tạo operation mới, truy vấn trạng thái bằng operation ID/key hoặc gửi lại cùng key theo contract.

### 8.2. Timeout phía server cũng cần cancellation đúng

Server có thể hết deadline trong khi downstream operation vẫn chạy. Nếu hủy caller task nhưng JDBC query, HTTP request hoặc native I/O chưa dừng, side effect vẫn có thể hoàn tất.

Không đánh dấu idempotency record FAILED chỉ vì caller disconnect. Trạng thái phải phản ánh operation thực tế; nếu outcome chưa xác định, giữ trạng thái reconciliation/pending thay vì cho phép một execution mới tạo side effect trùng.

## 9. Điều kiện để retry an toàn

Một retry thường an toàn khi đáp ứng một trong các điều kiện:
- Operation vốn idempotent theo semantics.
- Operation có idempotency key được lưu và thực thi nguyên tử.
- Downstream service cung cấp deduplication contract được bảo đảm.
- Caller có thể xác minh attempt trước chưa tạo side effect.
- Operation là read-only và retry không tạo side effect nghiệp vụ, dù vẫn cần cân nhắc tải.

Trước retry, hỏi:
1. Lỗi có transient không?
2. Attempt trước có thể đã commit hoặc gửi side effect không?
3. Cùng logical operation có giữ nguyên key không?
4. Request payload có cùng fingerprint không?
5. Deadline và retry budget còn đủ không?
6. Dependency có đang quá tải không?
7. Có thể giải phóng resource trước backoff không?

Nếu không chứng minh được operation an toàn để lặp, không tự động gửi lại một command non-idempotent với key mới. Tra cứu trạng thái hoặc chuyển sang reconciliation.

## 10. HTTP method và idempotency ở API

HTTP semantics có một số method được định nghĩa là idempotent về hiệu ứng dự kiến:
- GET, HEAD, OPTIONS: safe/read-only theo semantics; server vẫn không nên tạo side effect nghiệp vụ.
- PUT: thay thế trạng thái resource bằng representation được gửi; lặp cùng request có thể giữ cùng trạng thái.
- DELETE: xóa resource; lặp lại không làm resource bị xóa thêm lần nữa theo semantics.
- POST: không mặc định idempotent; mỗi lần có thể tạo resource hoặc command mới.
- PATCH: tính idempotent phụ thuộc nội dung patch; phép set field có thể idempotent, phép increment thường không.

Đây là semantics ở tầng HTTP. Implementation có thể vi phạm nếu GET gửi email hoặc PUT tạo side effect phụ mỗi lần. API phải bảo đảm hành vi thực tế phù hợp contract.

### 10.1. POST có thể hỗ trợ idempotency key

Một API tạo payment hoặc order có thể yêu cầu Idempotency-Key. Server lưu key, fingerprint và kết quả; retry cùng key trả cùng operation/resource.

Tài liệu API phải nêu:
- Header/field nào mang key.
- Scope và retention.
- Hành vi khi key đang xử lý.
- Hành vi khi payload khác.
- Response được replay ra sao.
- Status/lookup API cho outcome chưa rõ.

### 10.2. Idempotent PUT không giải quyết mọi race

PUT cùng payload có thể idempotent nhưng hai caller khác nhau vẫn có thể ghi đè nhau. Dùng ETag/If-Match, version hoặc optimistic concurrency để bảo vệ update dựa trên trạng thái đã đọc.

Idempotency ngăn lặp cùng ý định; concurrency control ngăn ghi đè giữa các ý định khác nhau.

## 11. Các operation không tự idempotent

| Operation | Vì sao lặp lại nguy hiểm | Cách bảo vệ |
|---|---|---|
| Charge payment | Mỗi lần tạo một khoản charge | Provider idempotency key + ledger/operation ID |
| Increment counter | Mỗi lần tăng thêm | Deduplicate command ID hoặc ghi delta có unique ID |
| Create order | Tạo nhiều order | Unique business operation ID |
| Send email/SMS | Gửi nhiều lần | Provider dedupe nếu có; outbox + delivery state |
| Provision resource | Tạo nhiều VM/container | Desired-state reconciliation + resource key |
| Append audit/event | Thêm nhiều record | Event ID unique và consumer dedupe |
| Reserve inventory | Giữ nhiều lần | Reservation ID unique + transaction |

### 11.1. Set state thay vì apply delta khi có thể

Nếu ý định là "đặt cấu hình thành 8", một lệnh set-state có thể lặp lại an toàn hơn lệnh "tăng cấu hình thêm 1" được retry không kiểm soát.

Nhưng không phải lúc nào cũng chuyển được delta thành set-state. Khi mỗi delta là một sự kiện riêng, cần event ID duy nhất và ledger để bảo đảm mỗi delta chỉ được áp dụng một lần.

### 11.2. Desired state và reconciliation

Với provisioning, lưu desired state như "resource X phải tồn tại với cấu hình Y". Worker đọc desired state, tìm resource theo stable external ID rồi create/update nếu cần.

Nếu retry sau timeout, worker query provider theo resource ID trước khi tạo lại. Desired-state reconciliation thường phù hợp hơn việc gửi một lệnh create mù nhiều lần.

## 12. External side effect và giới hạn của transaction database

Database transaction không thể tự atomic với email provider, payment gateway, cloud API hoặc message broker nếu chúng không tham gia cùng một distributed transaction protocol.

Ví dụ:
1. DB commit order.
2. Gọi payment gateway thành công.
3. Process crash trước khi ghi payment result.

Khi retry, ứng dụng không biết gateway đã charge hay chưa. Một transaction DB cục bộ không giải quyết được ambiguity ở gateway.

Các lựa chọn:
- Gửi idempotency key ổn định xuống provider.
- Query provider bằng merchant reference/operation ID.
- Dùng outbox để bảo đảm ý định gọi downstream không bị mất.
- Dùng inbox/dedup ở consumer.
- Reconciliation job đối chiếu trạng thái hai hệ thống.
- Saga/compensation khi workflow có nhiều bước.

Nếu provider không hỗ trợ idempotency hoặc lookup, không thể tuyên bố exactly-once cho side effect đó chỉ bằng retry logic ở caller.

## 13. Transactional outbox và inbox

Outbox ghi business update và ý định phát event trong cùng database transaction. Publisher có thể gửi lại event nếu không chắc broker đã nhận; consumer cần idempotent.

Inbox/processed-message table lưu message ID đã xử lý trong cùng transaction với business effect.

Mô hình consumer:
1. Nhận message có event ID.
2. Bắt đầu transaction.
3. Insert event ID vào inbox với unique constraint.
4. Nếu đã tồn tại, bỏ qua business effect và commit.
5. Nếu mới, áp dụng business update.
6. Commit.
7. Ack broker sau commit.

Nếu process crash sau commit nhưng trước ack, broker giao lại; inbox unique constraint ngăn side effect DB chạy lần nữa.

### 13.1. Outbox publisher cũng có thể gửi duplicate

Publisher có thể gửi message thành công rồi crash trước khi đánh dấu outbox row đã gửi. Sau restart, publisher gửi lại. Vì vậy consumer dedup theo event ID.

Outbox bảo đảm không mất ý định publish giữa DB commit và process crash; nó không tự làm broker delivery exactly-once.

### 13.2. External consumer side effect

Nếu consumer gọi email/payment/cloud API, inbox transaction không atomic với API đó. Chuyển event ID thành idempotency key cho downstream, hoặc lưu operation state và reconciliation theo khả năng provider.

## 14. State machine cho idempotency record

Một state machine có thể gồm:

    NEW
      |
      | reserve key
      v
    IN_PROGRESS
      |
      +---- success + durable result ----> SUCCEEDED
      |
      +---- known rollback/transient ----> RETRYABLE
      |
      +---- permanent failure ----------> FAILED
      |
      +---- outcome unknown ------------> RECONCILIATION_REQUIRED

Ý nghĩa:
- NEW: chưa có operation record.
- IN_PROGRESS: một owner đang thực thi.
- SUCCEEDED: side effect đã commit và kết quả có thể replay.
- RETRYABLE: attempt trước chắc chắn không commit side effect; retry được phép theo budget.
- FAILED: lỗi terminal theo contract.
- RECONCILIATION_REQUIRED: chưa xác định side effect đã xảy ra hay chưa.

Không biến outcome unknown thành RETRYABLE một cách tùy tiện. Nếu attempt trước có thể đã thành công, retry phải dùng cùng downstream idempotency key hoặc reconciliation.

### 14.1. Lease và fencing cho operation dài

Với workflow dài, IN_PROGRESS record có thể chứa owner, leaseUntil và generation. Worker gia hạn lease khi còn hoạt động. Khi lease hết hạn, worker mới có thể claim với generation mới.

Worker cũ có thể sống lại sau pause dài. Mọi commit cần kiểm tra fencing token/version để worker cũ không ghi kết quả sau owner mới.

Lease giúp phục hồi liveness; fencing bảo vệ correctness.

## 15. Retry budget, deadline và backoff

Idempotency cho biết có thể lặp cùng operation mà không nhân đôi hiệu ứng; retry budget quyết định có nên tiếp tục attempt hay không.

Một policy nên giới hạn:
- Maximum attempts.
- Tổng thời gian retry.
- End-to-end deadline còn lại.
- Per-dependency retry budget.
- Global retry budget của service.
- Concurrency của retry.
- Exponential backoff và jitter.
- Retry-After nếu dependency cung cấp.

Không retry chỉ vì operation idempotent. Dependency đang quá tải có thể cần circuit breaker hoặc fail-fast để bảo vệ hệ thống.

### 15.1. Exponential backoff có cap

Một công thức minh họa:

    delay = min(baseDelay * 2^attempt, maxDelay)
    delay = applyJitter(delay)

Cần cap attempt trước khi tính lũy thừa để tránh overflow. Jitter giúp các client không đồng loạt retry sau outage.

### 15.2. Không nhân retry qua nhiều tầng

Nếu client retry 3 lần, gateway retry 3 lần và service retry downstream 3 lần, một logical operation có thể tạo tới 27 attempt ở dependency cuối.

Chỉ định tầng sở hữu retry cho từng dependency, truyền deadline/budget còn lại và tránh retry lồng không kiểm soát.

### 15.3. Chỉ retry lỗi phù hợp

Lỗi validation, authorization hoặc business conflict thường không tự hết khi retry. Lỗi rate limit/overload có thể cần chờ Retry-After. Network reset/timeout có outcome không xác định nên chỉ retry với cùng key hoặc sau khi xác minh trạng thái.

Retry policy phải xét cả semantics của operation lẫn loại lỗi.

## 16. Idempotency và resource ownership qua các attempt

Mỗi attempt nên có lifecycle riêng:
- Acquire connection/socket/buffer khi cần.
- Thực hiện một attempt với deadline.
- Ghi nhận outcome.
- Đóng response body, statement, file và trả lease.
- Chỉ sau đó mới backoff hoặc schedule attempt tiếp theo.

Không giữ connection, buffer lease hoặc thread trong suốt khoảng backoff. Delayed retry nên giữ metadata nhỏ: operation ID, key, attempt, next-attempt time và payload reference.

Khi cancel operation:
- Ngừng tạo attempt mới.
- Gửi cancellation tới attempt đang chạy nếu API hỗ trợ.
- Chờ operation thực sự dừng hoặc xác định outcome.
- Không giải phóng resource còn được attempt sử dụng.
- Giữ idempotency record để retry muộn hoặc reconciliation không tạo operation mới.

## 17. Retention, expiration và key reuse

Idempotency record cần retention dài hơn khả năng xuất hiện lại của request cũ. Khi record bị xóa, cùng key có thể được xem như mới.

Cần phân biệt:
- Key hết thời hạn sử dụng cho request mới.
- Result payload có thể được archive/xóa.
- Tombstone giữ bằng chứng operation đã xảy ra.
- Business record/ledger có retention riêng.

Với side effect quan trọng, có thể xóa response body nhưng giữ operation ID, fingerprint và terminal state để từ chối replay nguy hiểm.

### 17.1. Không dùng lại key cho ý định khác

Client không được tái sử dụng key cũ cho operation mới sau khi response thành công. Nếu key đã hết retention ở server, key reuse có thể tạo duplicate khó truy vết.

Tạo key mới cho logical operation mới và lưu quan hệ với business entity/command ID.

### 17.2. Clock và expiry

TTL/expiry nên được đánh giá bằng server/database clock có thẩm quyền. Clock skew giữa client và server không được làm record bị xóa sớm hơn retry window.

Cleanup nên chạy theo batch và không xóa record IN_PROGRESS hoặc RECONCILIATION_REQUIRED khi operation chưa được giải quyết.

## 18. Multi-instance và multi-region

Idempotency chỉ đúng nếu mọi attempt của cùng operation dùng chung một authority để kiểm tra key.

Trong một deployment nhiều replica, local ConcurrentHashMap không đủ: request retry có thể đến replica khác. Cần database/cache/broker store có atomic uniqueness hoặc routing đảm bảo một authority.

Trong multi-region active-active, hai region có thể đồng thời nhận cùng key trước khi replication hoàn tất. Unique constraint cuối cùng ở từng region riêng không ngăn duplicate xuyên region.

Các chiến lược:
- Route operation key về một home region.
- Dùng globally consistent store/unique reservation.
- Partition key theo tenant/operation và bảo đảm một writer.
- Dùng provider idempotency key xuyên các region.
- Có reconciliation khi failover.

Không tuyên bố idempotency toàn cục nếu uniqueness chỉ được bảo đảm trong một region.

## 19. Quan sát idempotency và retry

Metric hữu ích:
- Idempotency request count và unique operation count.
- Duplicate/replay hit rate.
- Same-key/different-payload conflict count.
- IN_PROGRESS age và expired lease count.
- SUCCEEDED replay count.
- RECONCILIATION_REQUIRED count/age.
- Idempotency record storage size và cleanup rate.
- Retry attempts theo dependency/error class.
- Retry success-after-retry rate.
- Retry exhausted và retry budget rejection.
- Ambiguous timeout/network outcome count.
- Downstream duplicate suppression count.
- Outbox/inbox backlog và oldest age.

Log/trace nên liên kết operation ID, attempt number, key hash hoặc redacted key, dependency và outcome. Không log raw secret, payment data hoặc toàn bộ payload nhạy cảm.

### 19.1. Cardinality và privacy

Không dùng idempotency key đầy đủ làm metric label vì mỗi operation có key riêng, gây cardinality bùng nổ. Dùng counter theo endpoint/dependency/status; key hash có thể ghi trong trace/log với retention và access control phù hợp.

## 20. Những lỗi thường gặp

1. Tạo idempotency key mới ở mỗi retry attempt.
2. Dùng payload hash làm key và vô tình gộp hai ý định độc lập.
3. Không scope key theo tenant/operation.
4. Chấp nhận cùng key nhưng payload khác.
5. Check-then-insert không atomic giữa nhiều thread/replica.
6. Commit business effect nhưng không lưu operation result/identity cùng transaction.
7. Lưu IN_PROGRESS riêng rồi để record kẹt sau crash mà không lease/recovery.
8. Đánh dấu FAILED khi outcome thực tế chưa xác định.
9. Retry POST/payment/create với key mới sau timeout.
10. Ack message trước khi business effect commit.
11. Cho rằng outbox tự bảo đảm consumer exactly-once.
12. Không deduplicate ở consumer/inbox.
13. Giữ connection/buffer/thread trong backoff.
14. Retry lỗi permanent hoặc retry không giới hạn.
15. Retry lồng ở nhiều tầng làm attempt nhân lên.
16. Xóa idempotency record trước khi retry/redelivery window kết thúc.
17. Dùng local memory làm authority trong deployment nhiều replica.
18. Không xử lý race khi hai region nhận cùng key.
19. Dùng idempotency thay cho optimistic concurrency giữa hai ý định khác nhau.
20. Không có reconciliation cho side effect bên ngoài provider.

## 21. Kiểm thử điều kiện an toàn khi thực hiện lại

Các test quan trọng:

- Gửi cùng key và cùng payload nhiều lần; chỉ có một business effect.
- Gửi cùng key đồng thời từ nhiều thread/replica; chỉ một owner thực thi.
- Gửi cùng key với payload khác; nhận conflict và không tạo side effect.
- Server commit xong nhưng response bị drop; retry trả cùng result/resource ID.
- Client timeout trước khi server nhận request; retry cùng key thực hiện operation.
- Transaction rollback; retry được phép chạy lại theo policy.
- Process crash giữa commit và response.
- Worker commit DB rồi crash trước ack; redelivery không áp dụng effect lần hai.
- Publisher gửi outbox rồi crash trước mark-delivered; consumer dedup.
- Downstream timeout sau khi provider đã nhận request; retry cùng provider key.
- Lease hết hạn trong khi worker cũ còn chạy; fencing chặn worker cũ commit.
- Idempotency record hết retention rồi message cũ xuất hiện; xác nhận policy bảo vệ phù hợp.
- Multi-region failover và hai request đồng thời cùng key.
- Retry budget hết hoặc deadline hết; không tạo attempt mới.
- Cancel trong lúc operation chạy; resource cleanup sau khi operation dừng.

### 21.1. Đo side effect, không chỉ response

Một test trả HTTP 200 hai lần chưa chứng minh idempotency. Đếm số ledger entry, order, reservation, email provider request hoặc resource thực tế được tạo. Xác nhận một logical operation chỉ tạo số side effect đúng theo contract.

### 21.2. Fault injection tại ranh giới nguy hiểm

Chủ động làm mất response ngay sau commit, kill worker sau side effect trước ack, làm network timeout sau khi downstream nhận request và gây race giữa duplicate requests. Những điểm này mô phỏng đúng tình huống mà retry thường tạo lỗi.

## 22. Checklist thiết kế API và worker

Trước khi bật retry tự động, hãy xác nhận:
- Logical operation có ID ổn định.
- Mọi retry của cùng ý định dùng cùng idempotency key.
- Key có scope, entropy, fingerprint và retention rõ ràng.
- Cùng key nhưng payload khác bị từ chối.
- Unique constraint/atomic reservation bảo vệ concurrency.
- Idempotency record và DB side effect commit cùng transaction khi có thể.
- Request trùng đang chạy có response/status contract rõ.
- Timeout không bị hiểu nhầm là operation chắc chắn thất bại.
- Outcome unknown có lookup/reconciliation hoặc downstream key.
- External side effect dùng provider idempotency hoặc workflow bù trừ phù hợp.
- Outbox/inbox được dùng đúng boundary và consumer deduplicate.
- Retry chỉ áp dụng cho lỗi transient và operation an toàn.
- Retry có attempt/time/global budget, deadline, backoff và jitter.
- Không giữ connection, buffer hoặc thread trong backoff.
- Retention dài hơn mọi retry/redelivery horizon.
- Multi-instance/region dùng chung authority cho key uniqueness.
- Có metric duplicate, conflict, in-progress age, ambiguous outcome và retry exhaustion.
- Test concurrent duplicate, timeout-after-commit, crash-before-ack, expiry và failover.

Retry chỉ an toàn khi hệ thống nhận diện được các attempt thuộc cùng một logical operation và bảo vệ side effect tại nơi có thẩm quyền. Hãy tạo idempotency key một lần, giữ key qua mọi retry, kiểm tra fingerprint, lưu deduplication state nguyên tử với business update khi có thể, và xử lý outcome không xác định bằng lookup hoặc reconciliation. Kết hợp retry budget với deadline, backoff và resource cleanup để một lỗi tạm thời không biến thành duplicate charge, duplicate job hoặc quá tải dây chuyền.

