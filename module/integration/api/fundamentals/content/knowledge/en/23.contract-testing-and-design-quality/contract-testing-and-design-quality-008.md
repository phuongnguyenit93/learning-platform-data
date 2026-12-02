# Kiểm thử idempotency, tranh chấp cập nhật và gửi đồng thời

## 1. Hai request cùng lúc có thể tạo lỗi mà kiểm thử tuần tự không thấy

Một hệ thống kho có 5 đơn vị sản phẩm `sku_19` còn có thể giữ chỗ. Nhân viên bấm nút “Giữ 4 sản phẩm để đóng gói”, nhưng kết nối bị gián đoạn; ứng dụng gửi lại yêu cầu. Cùng lúc, một nhân viên khác giữ 3 sản phẩm.

```http
POST /v1/stock-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: reservation-intent-901
Content-Type: application/json

{
  "orderId": "ord_401",
  "sku": "sku_19",
  "quantity": 4
}
```

Nếu hai bản sao **cùng ý định** đều được xử lý, server có thể giữ 8 sản phẩm thay vì 4. Nếu hai ý định **khác nhau** cùng đọc “còn 5” rồi mỗi bên ghi một phép giảm độc lập, tổng số đặt giữ có thể lên 7, vượt 5.

Hai sự cố này khác nhau:

- **Trùng lặp ý định:** hai request cùng `Idempotency-Key` tương ứng **một** lần giữ hàng, không được tạo hai reservation.
- **Tranh chấp tài nguyên:** hai request có **key khác nhau**, đều hợp lệ riêng lẻ, nhưng không được cùng phá ràng buộc lượng hàng có thể đặt giữ.

Một bài kiểm thử gửi POST một lần rồi nhận `201 Created` **không chứng minh** cả hai thuộc tính. Bài test gửi hai POST liên tiếp cũng chưa chứng minh server đúng khi chúng đến **đồng thời**, khi worker crash hoặc khi response đầu bị mất.

**Chất lượng thiết kế API không chỉ được đánh giá qua JSON schema.** Hợp đồng phải nói rõ ý nghĩa của retry, thứ tự commit, kết quả khi xung đột và cách consumer khôi phục sau sự cố mạng.

Bài **“Kiểm thử idempotency, tranh chấp cập nhật và gửi đồng thời”** thuộc chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** trong module `INTEGRATION_API_FUNDAMENTALS`. Module hướng đến thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản và khả năng tương thích, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và cách thiết kế phù hợp nhu cầu tích hợp.

Sau bài học, bạn có thể:

1. Phân biệt idempotency, optimistic concurrency, atomicity, isolation và delivery.
2. Thiết kế/kiểm thử `Idempotency-Key`, fingerprint, retention, replay và request đang chạy.
3. Kiểm tra race cùng key, khác key và cùng resource khác payload.
4. Dùng `ETag`, `If-Match`, `412`, `428`, `409` đúng ý nghĩa.
5. Mô phỏng timeout sau commit, crash, retry, nhiều instance và side effect upstream.
6. Viết contract tests kiểm cả **HTTP response lẫn bất biến nghiệp vụ**.

## 2. Định nghĩa idempotency theo hiệu ứng, không phải byte response

Một thao tác **idempotent** nếu thực hiện nhiều lần cùng yêu cầu về mặt ngữ nghĩa có **cùng intended effect** trên server như thực hiện một lần. Điều đó không yêu cầu mọi byte trong response giống hệt nhau.

Ví dụ đặt giá trị:

```http
PUT /v1/user-preferences/theme HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
```

Gửi lại yêu cầu này có thể giữ `theme = dark`. Trái lại, lệnh “tăng số lượng thêm 1” thường không idempotent:

```json
{"incrementBy": 1}
```

Gửi hai lần có thể tăng hai đơn vị.

| HTTP method | Ngữ nghĩa liên quan | Chú ý kiểm thử |
|---|---|---|
| `GET`, `HEAD`, `OPTIONS` | Safe và idempotent theo semantics HTTP | Không gây thay đổi nghiệp vụ do caller yêu cầu; logs/metrics phụ không phá khái niệm |
| `PUT` | Idempotent về intended effect khi request giống nhau | Response lần đầu/lần sau có thể khác; vẫn cần concurrency control |
| `DELETE` | Idempotent về intended effect | `204` lần đầu, `404` lần sau có thể phù hợp theo contract |
| `POST` | Không mặc định idempotent | Có thể thiết kế idempotency ở cấp API bằng key/intent |
| `PATCH` | Không mặc định idempotent | Tùy thao tác patch, ngữ nghĩa và điều kiện áp dụng |

Cần phân biệt:

- **Idempotent effect:** retry một ý định không nhân đôi hiệu ứng.
- **Response replay:** server có thể trả lại status/body/`Location` đã cam kết; đây là **chính sách bổ sung**.
- **Exactly-once execution/delivery:** không tự được bảo đảm bởi HTTP hoặc chỉ một key; nhiều tầng mạng/queue có thể gửi lặp.

Một API thực tế thường nhắm tới **một hiệu ứng nghiệp vụ cho một ý định định danh được**, thông qua deduplication, transaction, unique constraint và reconciliation.

## 3. Idempotency và tranh chấp cập nhật là hai bài toán

```text
A. Hai request cùng key và cùng payload:
   reserve(ord_401, sku_19, qty=4), key=K
   reserve(ord_401, sku_19, qty=4), key=K
   → Một intent, nhiều lần truyền.

B. Hai request khác key:
   reserve(ord_401, sku_19, qty=4), key=K1
   reserve(ord_402, sku_19, qty=3), key=K2
   → Hai intents độc lập tranh chấp cùng 5 đơn vị tồn kho.
```

Idempotency key giúp tránh **trùng ý định A**; nó không tự ngăn K1 và K2 cùng phá bất biến tồn kho. Muốn giải quyết B cần **atomic conditional write/transaction, version guard, lock hoặc constraint theo invariant**.

Ngược lại, một transaction kho rất chặt vẫn có thể trừ hai lần nếu hai request cùng intent mà server không nhận ra trùng lặp.

| Thuộc tính | Câu hỏi kiểm chứng |
|---|---|
| Deduplication | Một intent gửi N lần có bao nhiêu side effects? |
| Atomic transition | Hai thao tác tranh một resource có phá invariant không? |
| Optimistic concurrency | Update dùng version cũ có bị từ chối? |
| Durability | Crash sau commit có tìm lại kết quả được không? |
| Isolation | Hai tenant có thể va chạm key, đọc kết quả nhau không? |
| Recovery | Client sau timeout có thể tra cứu/reconcile? |
| Availability | Khi ledger/lock/store lỗi, server fail an toàn hay nhân đôi effect? |
| Ordering | Event/request có thứ tự được bảo đảm ở đâu? |

## 4. Thiết kế hợp đồng Idempotency-Key cho POST tạo giữ chỗ

Request:

```http
POST /v1/stock-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: reservation-intent-901
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord_401",
  "sku": "sku_19",
  "quantity": 4
}
```

Nếu tạo thành công:

```http
HTTP/1.1 201 Created
Location: /v1/stock-reservations/res_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "res_901",
  "orderId": "ord_401",
  "sku": "sku_19",
  "quantity": 4,
  "state": "ACTIVE"
}
```

**Header trong ví dụ là một thỏa thuận ở cấp API**: chỉ tên `Idempotency-Key` chưa quy định namespace, retention, fingerprint, cách replay hoặc behavior với in-progress.

Cần công bố:

- Endpoint/command nào bắt buộc key.
- Định dạng, độ dài, cách tạo và scope của key.
- Tiêu chí **hai payload có cùng ý nghĩa**.
- Behavior khi cùng key/cùng payload hoặc cùng key/khác payload.
- Behavior khi intent đầu còn đang xử lý.
- Status/body/headers nào được replay, phần nào được tính lại.
- Outcome nào được giữ (success, business error, 5xx chưa rõ).
- TTL của dedup record và thời điểm bắt đầu TTL.
- Khả năng tra lại outcome theo resource ID/business intent khi response bị mất.

Đừng chỉ ghi “đã hỗ trợ idempotency” rồi để mỗi SDK đoán.

## 5. Phạm vi key phải có ranh giới identity và tenant

Một ledger không nên chỉ lấy:

```text
key = "reservation-intent-901"
```

khi nhiều tenant/client có thể dùng cùng chuỗi. Một namespace nội bộ:

```text
dedupScope = (
  verifiedTenantId,
  verifiedApplicationOrPrincipalScope,
  operationName,
  idempotencyKey
)
```

Phạm vi thực tế phải theo hợp đồng nghiệp vụ: có thể theo tenant, client, principal hoặc business intent. Dùng **danh tính đã xác thực**, không tin `X-Tenant-Id` tự khai.

Ba test cần có:

1. **Cùng tenant, cùng client, cùng key và payload:** một intent.
2. **Khác tenant nhưng cùng chuỗi key:** không replay response lẫn nhau; có thể có hai intents độc lập.
3. **Cùng tenant nhưng app/user khác:** áp đúng phạm vi dedup đã công bố; không ngầm làm lộ result.

Key thường cần đủ khả năng tránh va chạm và **giữ nguyên qua retry cùng intent**. Không dùng raw bearer token làm key hoặc dữ liệu log. **Biết key không phải bằng chứng quyền** đọc reservation đã tạo.

## 6. Fingerprint: cùng key nhưng request có cùng nghĩa không?

```json
{"orderId":"ord_401","sku":"sku_19","quantity":4}
```

và:

```json
{"orderId":"ord_401","sku":"sku_19","quantity":5}
```

khác ý định. Nếu server trả reservation 4 cho request quantity 5, client sẽ hiểu sai; nếu tạo thêm reservation thứ hai với key cũ, dedup thất bại.

Có thể tính fingerprint:

```text
fingerprint = hash(
  operation + normalizedMeaningfulInput + trustedScope
)
```

Những điều cần quyết định:

- Thứ tự JSON properties có ảnh hưởng không?
- `4` và `4.0` có tương đương khi schema là integer không?
- `null` so với missing field có khác nghĩa không?
- Defaults được tính thế nào?
- Currency, locale, filter, headers ảnh hưởng kết quả có nằm trong fingerprint?
- File upload cần digest nào, version object nào?
- Unicode normalization có áp dụng không?

Không có cách normalize duy nhất cho mọi API. Hash **raw bytes** có thể phân biệt hai JSON cùng nghĩa, còn normalize quá mức có thể gộp hai yêu cầu khác nghĩa. Phải chọn policy, công bố và test.

Không log toàn raw body chứa token/PII để debug fingerprint. Log có thể dùng mã match/mismatch và hash/định danh an toàn theo chính sách.

## 7. State machine của idempotency ledger

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Atomic claim key
    IN_PROGRESS --> COMPLETED: Persist outcome
    IN_PROGRESS --> RECOVERING: Crash / uncertain outcome
    RECOVERING --> COMPLETED: Reconcile committed effect
    RECOVERING --> FAILED_FINAL: Verified terminal failure
    IN_PROGRESS --> FAILED_FINAL: Terminal error theo policy
    COMPLETED --> [*]: End retention
    FAILED_FINAL --> [*]: End retention
```

Đây là **mô hình ứng dụng minh họa**, không phải HTTP states. `FAILED_FINAL` không được gán cho mọi HTTP 500 khi chưa biết side effect có commit hay không.

Pseudocode:

```text
authenticate, authorize, validate input
scope = deriveTrustedScope()
fingerprint = normalizeAndHashIntent()

entry = atomicCreateOrRead(scope, key)

if new entry:
    perform recoverable intent
    persist outcome + corresponding ledger result
    return contract response

if entry.fingerprint != fingerprint:
    reject key reuse mismatch

if entry is IN_PROGRESS:
    wait / return 202 status / 409 in-progress theo policy
    NEVER execute duplicate effect

if entry is COMPLETED:
    recheck access and return agreed result/status
```

Nếu ledger và side effects nằm ở nhiều hệ giao dịch khác nhau, cần thêm outbox/inbox/reconciliation; pseudocode không tự bảo đảm tính nguyên tử xuyên hệ thống.

## 8. Response của retry phải có chính sách rõ

| Tình huống | Lựa chọn response ví dụ | Bất biến bắt buộc |
|---|---|---|
| Intent mới thành công | `201` + `Location` + resource body | Tạo một reservation |
| Cùng key/payload sau hoàn tất | Replay `201` hoặc trả `200`/resource tùy contract | Không tạo resource mới |
| Cùng key/payload khi đang chạy | `202` + status URI, `409` in-progress, hoặc wait bounded | Không xử lý effect thứ hai |
| Cùng key/khác payload | `409`/validation error theo contract | Không gộp hai ý định |
| Key thiếu ở endpoint bắt buộc | `400` theo contract | Không lặng lẽ tạo key khác |
| Key đã hết retention | Có thể coi như intent mới | Client biết rủi ro duplicate |
| Outcome chưa xác định sau crash | Processing/reconciling status | Không tuyên bố chắc chắn failed |

Không có một HTTP status code duy nhất cho mọi nhánh duplicate. Mỗi API phải định nghĩa behavior để SDK không đoán.

### Replay không nhất thiết replay mọi header

Một API có thể replay:

```http
HTTP/1.1 201 Created
Location: /v1/stock-reservations/res_901
Content-Type: application/json
Cache-Control: private, no-store

{"id":"res_901","orderId":"ord_401","sku":"sku_19","quantity":4}
```

`201` trên retry là replay outcome đã lưu, **không có nghĩa mới tạo lần nữa**. Header `Date`, trace ID hoặc download URL ngắn hạn có thể khác; định nghĩa phần cố định và phần được tái tính theo contract.

Nếu business resource đổi trạng thái sau lần đầu, cần nói rõ retry trả **snapshot ban đầu** hay **representation hiện tại**; không để client nhầm một bản replay đã lỗi thời với trạng thái hiện hành.

## 9. Hai request cùng key gửi đồng thời: atomic claim trên hạ tầng chung

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API A
    participant B as API B
    participant DB as Shared ledger DB
    C->>A: POST reserve key K
    C->>B: POST reserve key K
    A->>DB: Atomic insert K + fingerprint
    B->>DB: Atomic insert K + fingerprint
    DB-->>A: A thắng unique constraint
    DB-->>B: Key đã tồn tại / IN_PROGRESS
    A->>DB: Commit one reservation
    A-->>C: 201 res_901
    B->>DB: Check K result/status
    B-->>C: Replay hoặc in-progress response
```

Một map in-memory ở từng API instance **không đủ** nếu load balancer chuyển retry sang instance khác. Atomic claim cần đúng phạm vi multi-instance/region mà contract hứa.

Những điều test phải kiểm:

- Một owner có quyền thực hiện effect.
- Cùng key/payload không tạo hai reservations hoặc hai trừ kho.
- Request thứ hai khi request đầu còn chạy không tự thực hiện intent.
- Crash/lease expiry không cho worker cũ và mới cùng commit (fencing/version).
- Authorization không bị bỏ qua khi replay, kể cả key trùng tenant khác.

**Hai POST tuần tự chỉ kiểm replay after completion**, chưa chứng minh atomicity khi cùng lúc tranh key.

## 10. Cùng key nhưng khác payload đến đồng thời

```text
Request A: key=K, quantity=4
Request B: key=K, quantity=5

Yêu cầu:
- Nhiều nhất một intent được nhận.
- Request còn lại nhận mismatch/conflict.
- Không tạo cả reservation 4 và 5 dưới cùng key.
- Fingerprint không bị request thua ghi đè.
```

Lỗi race thường phát sinh khi server làm:

```text
if key not found:
    perform business effect
    insert ledger record
```

Cả hai requests có thể cùng thấy “not found” và thực hiện effect. **Atomic claim** key phải diễn ra trước hoặc gắn chặt với execution/recovery theo thiết kế.

Scheduler không bảo đảm A luôn thắng B. Test có thể chấp nhận **A thắng/B conflict hoặc B thắng/A conflict** miễn bất biến đúng. Nếu cần ép A thắng, điều khiển điểm commit bằng barrier/hook, không dựa vào `sleep(100)`.


## 11. Mất response sau commit: trạng thái không biết khác thất bại

Một request có thể commit thành công, nhưng response `201` bị mất trên đường về. Client chỉ thấy timeout, **không có bằng chứng** server đã rollback.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Reservation API
    participant DB as Business and ledger DB
    C->>API: POST key=K
    API->>DB: Commit res_901 + ledger K
    DB-->>API: Commit success
    API--xC: Response 201 bị mất
    Note over C: Không biết outcome
    C->>API: Retry cùng key K, cùng payload
    API->>DB: Lookup ledger K
    DB-->>API: res_901 đã commit
    API-->>C: Replay res_901 hoặc current status theo contract
```

**Không tạo key mới cho cùng intent chỉ vì HTTP timeout**. Nếu client tạo key mới, server có thể coi đó là reservation thứ hai.

### Phải kiểm những cửa sổ lỗi khác nhau

| Điểm gián đoạn | Điều cần kiểm |
|---|---|
| Trước khi request đến server | Không có effect, retry cùng key có thể thực hiện |
| Sau atomic claim nhưng trước business commit | Recovery phát hiện intent đang/không còn chạy |
| Sau business commit nhưng trước hoàn tất ledger | Không trừ kho lần hai; có đường reconcile |
| Sau ledger completion nhưng trước gửi response | Retry có thể tìm lại kết quả |
| Sau response được gửi nhưng client không nhận | Client vẫn dùng cùng key để tra lại |
| Sau khi ledger key hết retention | Không hứa dedup vô hạn; business identity/lookup có thể còn bảo vệ |

Muốn kiểm “timeout sau commit”, test phải **có hook/failpoint để xác nhận commit đã xảy ra** trước khi cắt response; ngắt request ở thời điểm ngẫu nhiên không chứng minh kịch bản này.

## 12. Retention của dedup key khác vòng đời của tài nguyên

Ví dụ một chính sách:

```text
Reservation resource:
  tồn tại theo nghiệp vụ giữ chỗ và audit policy.

Idempotency record:
  giữ 48 giờ kể từ thời điểm tiếp nhận intent đầu.

Business uniqueness:
  chỉ một active reservation cho
  (tenantId, orderId, sku, purpose), nếu domain yêu cầu.
```

Những khoảng thời gian là **giả định thiết kế**, không phải quy định HTTP. Sau TTL, cùng key có thể được coi là intent mới nếu không có ràng buộc khác.

Các test cần có:

- Retry trước TTL và đúng ranh giới TTL.
- Retry sau TTL với cùng key/payload; outcome có thể khác theo contract.
- Resource đã bị hủy nhưng ledger còn: replay ban đầu hay trạng thái mới?
- Người dùng mất quyền xem resource trước khi retry: không replay dữ liệu nhạy cảm trái quyền.
- Cleanup vật lý ledger trễ so với TTL logic: behavior có thống nhất không?
- Clock skew giữa instances: một key không được hết hạn sớm/chậm tùy node ngoài chính sách đã công bố.

Dùng **fake clock** được kiểm soát, không đợi thật hai ngày hoặc thay clock của môi trường production.

## 13. Tính nguyên tử giữa ledger và business effect

Một lỗi triển khai nguy hiểm:

```text
Transaction 1: ghi ledger K = COMPLETED
Transaction 2: tạo reservation + trừ availableUnits

Crash giữa hai transaction:
ledger báo completed nhưng reservation không tồn tại.
```

Lỗi ngược lại:

```text
Transaction 1: tạo reservation + trừ availableUnits
Transaction 2: ghi ledger K = COMPLETED

Crash giữa hai transaction:
retry có thể tạo reservation lần hai nếu không đối soát.
```

Khi ledger và tồn kho cùng một database transactional phù hợp, có thể gắn **tạo resource, giảm tồn và ghi outcome ledger** trong một transaction:

```text
BEGIN TRANSACTION

  claim idempotency key under unique constraint
  validate stock row and business permissions
  atomically check availableUnits >= quantity
  decrement availableUnits
  insert reservation with unique business intent
  persist committed outcome to ledger

COMMIT
```

Đây là pseudocode mô tả **điểm nguyên tử**, không phải SQL chính xác cho mọi DB engine. Locking, deadlock, isolation, row count và retry transaction cần được thiết kế cho công nghệ thực tế.

Nếu cần ghi trạng thái `IN_PROGRESS` trước transaction dài, có thể tách ledger claim nhưng **phải có state machine recovery** để một crash không làm mất hoặc nhân đôi hiệu ứng.

### Bài test sau khi retry

Không chỉ assert response trả cùng `res_901`. Hãy đối chiếu:

- Một business resource gắn với intent.
- Kho giảm đúng `quantity` một lần.
- Ledger liên kết đúng fingerprint, resource ID và outcome.
- Outbox/event không phát hai hiệu ứng nghiệp vụ.
- Audit phân biệt “hai lần thử HTTP” với “một lần nghiệp vụ”.

## 14. External side effect: một database transaction chưa đủ

Giả sử giữ hàng còn gọi API bên vận chuyển để tạo nhãn:

```text
1. Reserve stock ở database
2. Gọi carrier tạo shipping label
3. Lưu external label ID
4. Trả kết quả
```

Carrier có thể đã tạo nhãn nhưng response bị mất. Nếu hệ thống retry `POST /labels` mù, nó có thể tạo hai nhãn. Ledger của Reservation API chỉ biết reservation được tạo một lần, **không tự dedup ở carrier**.

Các cách kiểm soát:

- Gửi business/idempotency key tới carrier nếu họ hỗ trợ.
- Lưu external intent/correlation ID bền vững.
- Đối soát outcome khi caller nhận timeout, không tự coi chưa tạo.
- Dùng outbox/job recovery có claim và fencing phù hợp.
- Thiết kế compensation hoặc cleanup cho những side effects có thể đảo.
- Công bố trạng thái `PENDING_RECONCILIATION` nếu outcome chưa xác định.

**Không hứa exactly-once trên nhiều hệ thống chỉ bằng một bảng idempotency**. Hãy mô tả phạm vi cam kết: “mỗi intent tạo tối đa một reservation trong database này” có thể kiểm chứng được hơn “toàn quy trình chỉ chạy đúng một lần”.

## 15. Outbox, inbox và webhook lặp

Producer có thể phát:

```json
{
  "id": "evt_901",
  "type": "stock-reservation.created",
  "data": {
    "reservationId": "res_901",
    "sku": "sku_19",
    "quantity": 4
  }
}
```

Sau khi commit reservation, producer crash trước khi gửi event thì notification có thể mất. Nếu đã gửi nhưng ACK mất, event có thể được phát lại.

- **Transactional outbox:** ghi event cần gửi trong cùng transaction với business state khi phù hợp.
- **Inbox/dedup record:** consumer ghi nhận event ID và trạng thái xử lý để không nhân đôi effect.
- **At-least-once delivery:** có thể gửi lặp; client phải xử lý theo idempotency contract.
- **Ordering/sequence:** nếu event cũ đến sau event mới, phải có version/authoritative GET để không ghi đè sai.

Test:

1. Crash sau business commit, trước publish; event vẫn có đường được gửi sau recovery.
2. Publish thành công, ACK mất; gửi lại cùng event không tạo side effect trùng.
3. Hai workers tranh một outbox row; chỉ một claim hợp lệ được commit theo chính sách.
4. Duplicate event ID nhưng payload khác; không âm thầm thay ý nghĩa cũ.
5. Webhook signature không hợp lệ; consumer từ chối trước khi xử lý.

**Event ID giúp dedup, không tự tạo exactly-once delivery**.

## 16. Hai ý định khác key tranh cùng số tồn kho

Có 5 đơn vị `sku_19`, cùng lúc:

```text
A: key=KA, order=ord_401, quantity=4
B: key=KB, order=ord_402, quantity=3

A và B là hai intents khác nhau, đều hợp lệ nếu đứng một mình.
Bất biến: tổng active reservations không vượt stock cho phép.
```

Một lỗi lost-update:

```text
A đọc availableUnits = 5
B đọc availableUnits = 5

A thấy 5 >= 4 → PASS
B thấy 5 >= 3 → PASS

A ghi availableUnits = 1
B ghi availableUnits = 2

Cả hai tạo reservation thành công
→ Tổng reserved 7 mặc dù stock ban đầu 5.
```

Kiểm riêng `availableUnits >= 0` **không phát hiện lỗi này**; số cuối có thể là 2, vẫn không âm dù ledger reservation đã vượt kho.

### Conditional update bằng cơ chế atomic thích hợp

```sql
UPDATE stock
SET available_units = available_units - :requested_quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available_units >= :requested_quantity;
```

Trong cùng transaction, chỉ khi **affected rows = 1** mới tạo reservation; nếu 0, không tạo effect và trả lỗi “không đủ kho” theo contract. Kết quả phụ thuộc DB engine, constraints và isolation thực tế; test phải chạy ở môi trường gần production.

Kỳ vọng cho hai request reserve 4 và 3:

- **Nhiều nhất một** intent thành công với kho chỉ có 5.
- Intent còn lại nhận lỗi nghiệp vụ rõ (`409` hoặc `422` theo contract).
- Tổng lượng đã giữ và còn lại thỏa invariant.
- Retry intent thắng không giữ thêm; retry intent thua không tự sửa thành intent khác.
- Không dùng idempotency key như cách thay thế kiểm tra stock atomicity.

## 17. Lost update, write skew và nhiều loại concurrency bug

Không phải mọi race đều là duplicate POST.

| Hiện tượng | Minh họa | Kiểm soát |
|---|---|---|
| **Lost update** | Hai PUT từ version cũ; request sau ghi đè request trước | Version guard, ETag/If-Match |
| **Double effect** | Retry POST tạo hai reservations | Dedup ledger/business uniqueness |
| **Over-allocation** | Hai intents trừ cùng stock vượt mức | Atomic conditional write/transaction |
| **Write skew** | Hai transactions đổi hai rows khác nhau nhưng phá invariant chung | Isolation/constraints/locks theo invariant |
| **Duplicate event** | Cùng event ID phát lại | Inbox/dedup + idempotent handler |
| **Out-of-order event** | Event cũ cập nhật state sau event mới | Version/sequence + reconciliation |
| **Stale read** | Client đọc replica trễ rồi quyết định | Freshness policy, authority check |
| **ABA/version reuse** | Trạng thái A→B→A, client nghĩ không đổi | Monotonic version/strong validator phù hợp |

Một transaction tự nó không hứa mức isolation cao nhất. Test cần dựa trên **invariant nghiệp vụ**, không chỉ việc mỗi thao tác riêng lẻ commit không lỗi.

### Test write skew

Ví dụ quy định “ít nhất một người trực ca phải ở trạng thái ON_CALL”. Hai nhân viên khác nhau đồng thời chuyển **chính mình** thành OFF_CALL. Mỗi transaction đọc “người kia vẫn ON_CALL” rồi update một row riêng. Nếu isolation không bảo vệ invariant tập hợp, cuối cùng có thể **không còn ai trực**, dù không hề ghi đè cùng một row. Unique constraint đơn giản trên từng row không giải quyết hết mọi invariant liên hàng.

## 18. ETag và If-Match: optimistic concurrency ở giao diện HTTP

Client đọc tài nguyên:

```http
GET /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
ETag: "ord_401-v5"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_401","status":"READY","packingNote":"Đóng hộp thường"}
```

Client cập nhật trên version đã đọc:

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
If-Match: "ord_401-v5"
Content-Type: application/merge-patch+json

{"packingNote":"Dùng hộp chống sốc"}
```

Nếu state vẫn là `v5`:

```http
HTTP/1.1 200 OK
ETag: "ord_401-v6"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_401","status":"READY","packingNote":"Dùng hộp chống sốc"}
```

Nếu đã lên `v6`, precondition sai:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/version-mismatch",
  "title": "Resource version is no longer current",
  "status": 412,
  "code": "ETAG_MISMATCH"
}
```

`code` là extension member theo RFC 9457.

### Lưu ý thiết kế

- `If-Match` dùng **strong comparison** theo HTTP; weak ETag không đáp ứng kiểm tra version mạnh.
- ETag phải gắn đúng selected representation hoặc resource version theo contract.
- Server phải kiểm tra precondition **atomically với update**; check-then-write tách rời vẫn có race.
- `ETag` không phải token authorization; cần check authn/authz trước khi ghi.
- `If-Match: *` yêu cầu điều kiện tài nguyên tồn tại, **không xác nhận đúng version đã đọc**.
- Có thể chọn policy optimistic lock dựa trên version nội bộ, nhưng behavior qua HTTP phải nhất quán với validator công bố.

## 19. Hai cập nhật đồng thời dựa trên cùng ETag cũ

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Orders API
    participant DB as Database
    A->>API: GET order
    B->>API: GET order
    API-->>A: ETag v5
    API-->>B: ETag v5
    A->>API: PATCH If-Match v5
    B->>API: PATCH If-Match v5
    API->>DB: Atomic version check/update for A
    DB-->>API: A thắng, v6
    API-->>A: 200 + ETag v6
    API->>DB: Atomic version check/update for B
    DB-->>API: B phát hiện stale v5
    API-->>B: 412 Precondition Failed
```

Nếu scheduler đổi thứ tự, B có thể thắng và A nhận `412`. Test **không nên hard-code A thắng** trừ khi đã điều khiển thứ tự tại test hook.

Bất biến:

- Với hai updates đối kháng từ cùng `v5`, không được cả hai commit như cùng cập nhật trên v5 khi contract yêu cầu single-version CAS.
- Request thua không ghi đè state thắng hoặc phát event thành công.
- Version sau commit phản ánh update thắng.
- GET sau cùng trả đúng body/ETag phiên bản mới.

Test cần đảm bảo hai requests **thực sự tranh cùng version**; gửi song song không tự bảo đảm chúng cùng đi qua điểm kiểm trước khi một cái kết thúc.

## 20. 409, 412 và 428 không nên bị trộn

| Status | Ngữ nghĩa áp dụng | Client cần làm |
|---|---|---|
| `409 Conflict` | Domain state conflict; ví dụ order đã SHIPPED không cho sửa kho | Đọc lại state, thay ý định hoặc báo user |
| `412 Precondition Failed` | `If-Match`/precondition được gửi nhưng không thỏa | GET current version, quyết định merge/retry |
| `428 Precondition Required` | API bắt buộc precondition nhưng request thiếu | Lấy validator rồi gửi với `If-Match` |

`428` được định nghĩa tại RFC 6585; contract có thể chọn dùng nó khi buộc update phải dựa trên version.

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json

{"packingNote":"Bảo quản khô ráo"}
```

Với endpoint yêu cầu version guard:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "A resource version is required",
  "status": 428,
  "code": "IF_MATCH_REQUIRED"
}
```

Đừng dùng `409` chung cho mọi lỗi concurrency; client cần phân biệt **business conflict** với **precondition không thỏa**, đặc biệt khi tự động retry.


## 21. PATCH, PUT và DELETE: idempotent effect không loại bỏ lost update

Hai client cùng đọc một order rồi muốn sửa:

```text
T0: A đọc {status=READY, packingNote="A"}, version v5
T0: B đọc {status=READY, packingNote="A"}, version v5
T1: A đổi packingNote="Đóng hộp chống sốc"
T2: B đổi status="PACKING"
```

Nếu A/B gửi **PUT toàn representation** từ DTO ở v5, lần ghi sau có thể xóa thay đổi của người trước. Ngay cả khi PUT là idempotent khi gửi cùng payload, **hai payload khác nhau gửi đồng thời vẫn có thể mất cập nhật**.

### 21.1. PATCH không tự tránh mọi race

JSON Merge Patch:

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Content-Type: application/merge-patch+json

{"packingNote":"Đóng hộp chống sốc"}
```

thường chỉ chạm những trường được chỉ ra, giảm rủi ro ghi đè những field độc lập. Nhưng nếu hai client cùng sửa `packingNote` hoặc một rule nghiệp vụ liên quan nhiều fields, vẫn cần conflict policy/version guard.

Một JSON Patch:

```json
[
  {"op":"replace","path":"/quantity","value":4}
]
```

khác với một thao tác `incrementBy`. JSON Patch có các operation cụ thể; tính idempotent phụ thuộc nội dung/điều kiện hiện trạng. `test` operation của JSON Patch có thể hỗ trợ kiểm điều kiện trong patch, nhưng không tự thay thế authorization và write isolation.

### 21.2. DELETE và retry

```http
DELETE /v1/stock-reservations/res_901 HTTP/1.1
Authorization: Bearer <access_token>
```

Nếu contract định nghĩa xóa một reservation đang active sẽ giải phóng đúng 4 sản phẩm, retry DELETE **không được giải phóng thêm 4 lần nữa**. Kết quả lần sau có thể là `204` hoặc `404`, tùy semantics. Nếu operation xóa có side effect ngoài resource như hoàn tiền, vẫn cần business idempotency/reconciliation riêng.

### 21.3. Đánh giá thực tế

Đừng gắn nhãn “safe to retry” chỉ theo HTTP method. Hãy hỏi: request có conditional header? business effect nằm ở đâu? outcome lần đầu có thể chưa rõ không? Có external side effect không? Có version và expiry không?

## 22. Điều kiện tạo tài nguyên: If-None-Match và uniqueness

Một API cho phép caller chọn URI của resource có thể dùng conditional create:

```http
PUT /v1/client-requests/intent_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
If-None-Match: *
Content-Type: application/json

{"orderId":"ord_401","sku":"sku_19","quantity":4}
```

`If-None-Match: *` có thể dùng để yêu cầu chỉ áp dụng khi **chưa có current representation của target resource** theo HTTP precondition semantics. Nếu target đã tồn tại, response thường là `412 Precondition Failed`.

Nhưng cần phân biệt:

- **Conditional create bằng URI có chủ đích:** ngăn ghi đè resource đã tồn tại ở URI đó.
- **Idempotency key trên POST:** nhận diện cùng business intent qua nhiều lần gửi, theo namespace/fingerprint/retention.
- **Unique constraint nghiệp vụ:** chặn nhiều resource cùng identity hoặc duplicate active reservations.
- **Conditional stock update:** bảo vệ bất biến lượng tồn.

Bốn cơ chế này có thể bổ sung nhau; **không tự đồng nhất `If-None-Match: *` với idempotency-key ledger**. Một client tạo hai URI khác nhau vẫn có thể tạo hai business intents nếu không có ràng buộc khác.

### Test quan trọng

Hai PUT đồng thời cùng URI với `If-None-Match: *` không được cùng tạo hai resource tồn tại độc lập ở cùng identity. Một request có thể thắng; request kia nhận precondition failure theo contract. Kiểm tra outcome ở dữ liệu, không chỉ HTTP status.

## 23. Kiểm thử tính đúng đắn không chỉ cần kiểm status code

Một test thường thấy:

```text
send 100 requests concurrently
assert all responses are 2xx
```

Đây có thể là **anti-test** trong tình huống tranh chấp: nếu kho chỉ có 5 đơn vị và 100 intents giữ 4, mọi response `2xx` là dấu hiệu lỗi nghiêm trọng.

Thay vào đó, xác định **invariant** trước khi gửi:

```text
Given stock.totalUnits = 5
Given stock.availableUnits = 5
When 100 independent reservation intents request 1 unit concurrently
Then successful reservations <= 5
And sum(activeReservations.quantity) <= 5
And availableUnits + sum(activeReservations.quantity) = 5
And every rejected intent leaves no side effect
And all business records are queryable/reconcilable
```

### Invariant theo phạm vi

| Cấp | Ví dụ |
|---|---|
| HTTP | Response có đúng status/Location/headers và body schema |
| Resource | Không có hai active reservations cùng business identity nếu hợp đồng cấm |
| Accounting/stock | Available + reserved + committed movements cân bằng |
| Idempotency | Một dedup scope/key/fingerprint liên kết tối đa một business intent |
| Concurrency | Hai writes từ cùng version không cùng ghi đè lẫn nhau |
| Security | Request tenant B không đọc/replay outcome của tenant A |
| Messaging | Duplicate event không gây hai business effects |
| Recovery | Crash/timeout không tạo thêm effect ngoài ý định |

### Đừng chỉ check final count

Nếu một hiệu ứng bị thực hiện hai lần rồi rollback một lần trước khi đọc cuối, final count có thể đúng nhưng đã có hai email/nhãn vận chuyển phát ra. Cần quan sát **business event ledger/upstream mock/correlation ID** để phát hiện duplicate effects.

## 24. Thiết kế kiểm thử đồng thời có thể tái hiện: barrier thay vì sleep

Một phép thử “gửi cùng lúc” bằng `Promise.all`, nhiều threads hoặc nhiều goroutines **có ích cho tải**, nhưng chưa bảo đảm cả hai request đã bước vào cùng critical section trước khi một cái commit.

### 24.1. Test barrier tại điểm tranh chấp

```text
Test setup:
  stock availableUnits = 5
  freeze worker A và worker B
  tại điểm đã đọc state nhưng chưa ghi.

Step 1: start request KA (qty=4)
Step 2: start request KB (qty=3)
Step 3: await both workers reaching barrier
Step 4: release both simultaneously
Step 5: await outcomes and durable state

Assert:
  only one can commit
  total reserved <= 5
  no orphan idempotency/stock records
```

Một **test-only hook** có thể đặt ngay trước atomic update/commit, với giới hạn chỉ dùng trong môi trường test. Không nên triển khai cơ chế pause tùy ý vào public production API vì có thể thành đường gây DoS hoặc lộ nội bộ.

### 24.2. Barrier phải được đặt đúng chỗ

Nếu barrier nằm trước bước **đọc stock**, worker B có thể đọc state mới sau khi A commit và test không ép được race đọc cùng bản. Nếu muốn tái hiện lỗi check-then-write, hook cần nằm **sau khi hai worker đọc/kiểm dữ liệu cũ, trước commit**, hoặc dùng database concurrency schedule có kiểm soát.

### 24.3. Test repeatability và timeouts

- Mọi barrier phải có deadline; nếu một worker không tới, test thất bại rõ chứ không treo CI.
- Kết quả có thể có hai thứ tự thắng; assert invariant thay vì thứ tự tùy ý.
- Reset database/queue/ledger trước mỗi case hoặc dùng namespace cách ly.
- Dùng cùng DB engine/isolation gần production cho ít nhất một tầng kiểm thử.
- Chạy lặp nhiều lần để tìm lỗi scheduling nhưng **không thay thế deterministic failpoint**.

## 25. Mẫu test provider: cùng key trên nhiều HTTP requests

Ví dụ TypeScript/Node.js với một test server cô lập. Đoạn sau minh họa **test flow**, không phải bài kiểm chứng tự đủ cho mọi race: hai request được gửi cạnh nhau, nhưng để ép trùng critical section vẫn cần barrier/hook được mô tả ở mục trước.

```typescript
import assert from "node:assert/strict";
import { test } from "node:test";

const baseUrl = process.env.API_TEST_BASE_URL;
const token = process.env.API_TEST_TOKEN;

test("same idempotency key creates one reservation", async () => {
  assert.ok(baseUrl && token, "Use isolated test environment");

  const idempotencyKey = "fixture-reservation-901";
  const requestBody = JSON.stringify({
    orderId: "ord_test_401",
    sku: "sku_test_19",
    quantity: 4
  });

  async function send() {
    return fetch(baseUrl + "/v1/stock-reservations", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token,
        "Idempotency-Key": idempotencyKey,
        "Content-Type": "application/json"
      },
      body: requestBody
    });
  }

  const [first, second] = await Promise.all([send(), send()]);

  const acceptedStatuses = new Set([200, 201, 202, 409]);
  assert.ok(acceptedStatuses.has(first.status));
  assert.ok(acceptedStatuses.has(second.status));

  // Việc cho phép 409/202 phụ thuộc contract in-progress đã chọn.
  // Quan trọng: tra ledger/business state sau khi xử lý terminal.
  const final = await readReservationByIntentFromTestHarness(idempotencyKey);
  assert.equal(final.reservationCount, 1);
  assert.equal(final.totalReservedUnits, 4);
});
```

`readReservationByIntentFromTestHarness` là **hàm test fixture chưa được triển khai trong snippet**; người học cần thay bằng API truy vấn được cho phép hoặc test helper truy cập test database. Nếu contract chỉ replay `201` thì nên assert đúng `201`, **không giữ tập status rộng để làm test luôn PASS**. Mục đích ở đây là phân biệt test transport và kiểm chứng business invariant.

### Khi in-progress trả 409

Không coi `409` thứ hai là “idempotency thất bại”. Nó có thể là kết quả hợp lệ nếu `code = REQUEST_IN_PROGRESS` và API không tạo effect lặp. Cần retry/GET status đến terminal theo policy rồi xác minh cùng resource.

### Đừng dùng production credentials

Test có POST tác động lên stock; chạy trong sandbox/namespace được cách ly, cleanup bền vững và không ghi token thật vào logs.

## 26. Mẫu kiểm thử deterministic với harness có fault injection

Một DSL/pseudocode kiểm thử rõ hơn cho lỗi cạnh tranh:

```text
scenario "duplicate key across two API instances":
  setup:
    tenant = test_tenant_9
    key = K
    payload = reserve(sku_19, 4)
    stock = 5
    instances = [apiA, apiB]
    barrier = after_idempotency_key_lookup_before_claim

  run:
    launch A(K, payload) and B(K, payload)
    await both reach barrier (bounded timeout)
    release both
    wait until outcome terminal

  assert:
    count(reservations for K) == 1
    total_reserved == 4
    count(business_effect_events for intent K) == 1
    both responses follow documented replay/in-progress policy
    no cross-tenant leakage
```

Đây là **test specification**, không phải code của một framework cụ thể. Trong kiến trúc atomic claim tối ưu, hook `after_lookup_before_claim` có thể chỉ tồn tại ở lớp mô phỏng; có thể thay bằng barrier trước giao dịch atomic tại DB. Test cần chạy nhiều trạng thái và lịch xử lý, không ép đưa một race-prone check-then-write vào production chỉ để có hook.

### Injection tại các điểm commit

| Failpoint | Điều cần kiểm |
|---|---|
| Sau request validation, trước key claim | Không có effect |
| Sau claim, trước business write | Recovery/lease đúng, không khóa intent vĩnh viễn |
| Trong business transaction, trước commit | Rollback đúng phạm vi, retry an toàn |
| Ngay sau commit, trước response | Replay đúng, không tạo thêm effect |
| Sau lưu outbox, trước phát event | Event được gửi sau recovery |
| Sau external call success, trước lưu result | Reconcile upstream, không gọi lặp mù |
| Trong lúc two workers giành ownership | Fencing/unique constraints đúng |
| Trong quá trình xóa key hết TTL | Không có window tạo trùng ngoài policy |

Mỗi failpoint phải có cách xác định “đã đến điểm này” và reset fixture, nếu không kết quả chỉ là timing may rủi.

## 27. Test optimistic concurrency: hai clients cùng phiên bản

Một test kịch bản:

```text
Given order ord_401 with version v5, packingNote="A"
When client A GET -> ETag v5
And  client B GET -> ETag v5

And A PATCH If-Match v5, packingNote="B"
And B PATCH If-Match v5, packingNote="C"
And both updates hit atomic comparison in overlapping schedule

Then exactly one update succeeds
And  the other typically gets 412 Precondition Failed
And  final packingNote equals the winner's value
And  final version is v6 according to versioning contract
And  no event is published for the losing update
```

### Trường hợp phải kiểm bổ sung

- Không gửi `If-Match` khi endpoint yêu cầu: `428` theo contract.
- Gửi weak tag `W/"ord_401-v5"` trong `If-Match`: không thể dùng như strong match; xử lý theo semantics và policy.
- Gửi ETag từ tài nguyên khác: precondition thất bại, không ghi dữ liệu.
- Gửi `If-Match: *`: kiểm tồn tại nhưng không đảm bảo version chống lost update; endpoint có thể có policy chặt hơn.
- Sửa resource đã xóa: lỗi/semantics theo contract; không tự hồi sinh bản ghi.
- Retry PATCH sau response mất: phải tra state/current version hoặc dùng idempotency cho command có side effect phù hợp; không giả định 412 nghĩa request đầu chưa từng commit.

**Đặc biệt:** nếu PATCH lần đầu đã thành công nhưng response mất, client retry cùng `If-Match: v5` có thể nhận `412` vì version giờ là v6. Đó không tự chứng minh update thất bại — phải đối soát current state hoặc dùng request identity phù hợp.

## 28. Matrix test cho nhiều client, nhiều payload, một tài nguyên

Một ma trận theo **hai chiều**: key giống/khác và tài nguyên giống/khác.

| Key | Payload | Resource | Kỳ vọng trọng tâm |
|---|---|---|---|
| Cùng K | Cùng payload | Cùng target | Chỉ một intent; replay/status theo contract |
| Cùng K | Khác payload | Cùng target | Fingerprint mismatch; không nhân đôi hoặc tự sửa intent |
| Cùng K | Cùng payload | Khác tenant | Không trộn ledger/result; scope theo policy |
| Khác K | Cùng payload | Cùng business identity | Business uniqueness theo domain; có thể conflict |
| Khác K | Khác payload | Cùng stock row | Atomic invariant, không oversell |
| Khác K | Khác payload | Hai stock rows độc lập | Có thể cùng thành công, tránh lock quá rộng |
| Không K | Command bắt buộc K | Bất kỳ | Lỗi rõ, không chạy effect |
| Cùng K sau TTL | Cùng payload | Cùng target | Semantics hết retention được công bố |
| Cùng K sau crash | Cùng payload | Cùng target | Recovery không nhân đôi |
| Khác K | Cùng ETag cũ | Cùng order | Chỉ một update thắng CAS nếu đối kháng |
| Khác K | ETags khác version | Cùng order | Cập nhật theo version mới hợp lệ, không lost update |
| Cùng K | Same payload | Hai region | Có atomic owner/global scope phù hợp deployment |

### Cần xét cả authentication và authorization

Nếu hai requests dùng cùng key nhưng một request không có quyền, server không được replay body của người có quyền. Kết quả “200 giống nhau” có thể là **lỗ hổng phân quyền**, không phải bằng chứng idempotency đúng.

## 29. Test retry client: thư viện không được làm xấu đi tình huống

Một SDK có thể tự retry khi:

- Connection reset, timeout, `502`, `503`, `504`.
- `429` kèm `Retry-After`.
- Request chưa nhận được response hoặc response không parse được.

Nhưng caller **không biết request POST đã commit hay chưa**. Contract/SDK cần phân biệt:

| Tình huống | Hướng xử lý |
|---|---|
| GET safe/idempotent với lỗi tạm | Retry có backoff, jitter, budget và deadline |
| POST có idempotency key được hỗ trợ | Retry **cùng key/cùng nghĩa** trong window; đối soát nếu không rõ |
| POST không có dedup/recovery | Không retry tự động một cách mù quáng |
| `409` do business conflict | Không retry ngay như lỗi mạng; cần thay state/intent |
| `412` do ETag cũ | GET lại, merge hoặc user quyết định |
| `428` do thiếu precondition | Bổ sung ETag phù hợp trước request mới |
| `429`/`503` có Retry-After | Tuân thủ theo policy, không cộng dồn retries nhiều tầng |
| Cancel request sau commit | Không giả định cancel thành công, GET status |

### Những lỗi của SDK cần test

- Tạo `Idempotency-Key` mới **mỗi retry**.
- Retry POST sau timeout mà **thay payload**, ví dụ timestamp/default được tính lại.
- Sử dụng raw request body đã hết hạn (signed URL, stream không rewind được).
- Mỗi tầng client/gateway/service đều retry 3 lần làm bùng số attempts.
- Không tuân thủ `Retry-After` hoặc retry không giới hạn.
- Làm mất `If-Match` khi retry PATCH.
- Coi `412` là failure cuối mà không kiểm tra liệu request trước đó đã thành công.
- Thay credential/tenant giữa các retry nhưng vẫn dùng idempotency scope cũ.

## 30. Chứng minh tính đúng bằng lịch sử thao tác, không chỉ một snapshot

Một bài test concurrency nâng cao có thể ghi **history** gồm:

```text
operationId, intentKey, resourceId,
callStart, callEnd, status, businessResult,
beforeVersion, afterVersion, observedEffect,
instanceId, regionId
```

Với kho 5 sản phẩm, sau mọi thao tác đã hoàn tất hãy kiểm:

1. Có tối đa 5 units được giữ active.
2. Mỗi key trong retention kết nối tới một intent đúng fingerprint.
3. Hai intents khác nhau cùng tranh hàng được serial hóa/resolve theo invariant.
4. Các response công bố success phải tương ứng **business outcome đã commit**.
5. Không tồn tại successful reservation không có ID có thể truy vấn.
6. Không có failed request mà vẫn trừ kho trái semantics (trừ trường hợp contract nói rõ trạng thái outcome không xác định và cần reconcile).
7. Không có duplicate downstream effects mà hệ thống đã hứa ngăn.

### Linearizability và những mô hình yếu hơn

**Linearizability** yêu cầu thao tác có thể được giải thích như xảy ra tức thời tại một điểm nằm giữa lời gọi và response, đồng thời tôn trọng thứ tự thực tế của những thao tác không chồng nhau. Đây là mục tiêu có ý nghĩa cho những operation có **strong consistency**.

Tuy nhiên, nhiều API dùng eventual consistency hoặc read replicas. Không nên bắt mọi GET đều linearizable nếu contract không hứa. Hãy xác định:

- **Write authority:** nơi quyết định commit cho reservation.
- **Read consistency:** status/report từ replica có thể trễ bao lâu?
- **Visibility guarantees:** sau khi POST success, GET theo URI có đọc được ngay không?
- **Reconciliation:** client xử lý thế nào khi read chưa thấy write vừa commit?

Một history checker chỉ hữu ích khi đã xác định đúng semantics và mô hình consistency được cam kết. Không gọi một bài test tải thành công là “chứng minh linearizability”.


## 31. Kiểm thử đa instance, đa vùng và khi failover

Một implementation có thể đúng trong unit test một process nhưng lỗi trên môi trường thực:

```text
API instance A → database primary region A
API instance B → database replica region B
Background worker C → queue consumer khác region
```

Nếu idempotency key chỉ lưu tại node A hoặc ghi vào store có replication bất đồng bộ, hai request gửi qua load balancer có thể thấy cùng key là `ABSENT`.

### Bộ kịch bản bắt buộc cân nhắc

- **Cross-instance duplicate:** hai request cùng key đến hai API nodes khác nhau.
- **Cross-region duplicate:** retry chuyển sang region khác sau timeout.
- **Failover after claim:** node sở hữu key chết trước business commit.
- **Failover after commit:** primary chết sau commit nhưng response/replication chưa đồng bộ.
- **Lease expiry:** worker mới nhận xử lý trong khi worker cũ chưa thực sự dừng.
- **Network partition:** hai phía không thể liên lạc với store có thẩm quyền.
- **Clock skew:** TTL và lease không được hiểu sai giữa các machines.
- **Rolling deployment:** version mới và cũ cùng dùng ledger/schema theo hợp đồng.
- **Database read replica lag:** GET/retry có thể chưa thấy effect đã commit ở primary.
- **Gateway retry:** proxy tự phát lại request có side effect mà client không biết.

### Cần xác định phạm vi cam kết

Không phải API nào cũng cung cấp **global strong idempotency across regions**. Nếu chỉ bảo đảm trong một region, phải công bố routing/failover restriction và ảnh hưởng tới retry. Nếu quảng bá **một intent không tạo trùng khi failover toàn hệ thống**, cần test dựa trên hạ tầng commit/quorum/authority thực sự hỗ trợ điều đó.

### Fencing token cho worker cũ

Khi worker A mất lease rồi worker B nhận task, A có thể tỉnh lại và tiếp tục. Một monotonic fencing token/version giúp DB/upstream từ chối ghi của worker A sau khi ownership chuyển cho B, **nếu nơi nhận thao tác thực sự kiểm token**. Chỉ có lock TTL mà không có fencing hoặc cách kiểm ownership phù hợp có thể vẫn để hai worker commit.

## 32. Concurrency test cần kiểm cả quyền và phân tách tenant

Một test có thể tạo hai sessions:

```text
User A thuộc tenant_9, được xem ord_401.
User B thuộc tenant_10, không có quyền xem ord_401.

A gửi POST reservation key=K.
B gửi POST reservation key=K với payload giống nhau.
```

Những kết quả không được phép:

- B nhận body hoặc `Location` dẫn tới reservation của A do dedup key va chạm.
- B được quyền sửa tồn kho tenant_9 chỉ vì gửi cùng resource ID.
- Retry sau khi A mất quyền vẫn trả thông tin nhạy cảm qua ledger cache.
- Event/result của tenant này xuất hiện trong dashboard tenant khác.

### Kiểm tra quyền trước và sau khi đọc ledger

Tùy hệ thống, việc lấy ledger entry có thể diễn ra bên trong đường authorization, nhưng **không được phát nội dung tài nguyên** trước khi xác minh caller còn quyền. Key chưa đủ để cấp quyền. Kết quả “hai người cùng nhận 201/body” có thể là **security failure**, không phải idempotency success.

### Tranh chấp quyền theo thời gian

Một client tạo reservation khi còn quyền; giữa lần gửi đầu và retry, role thay đổi. API phải công bố liệu retry chỉ nhận **metadata tối thiểu**, một response từ chối vì quyền hiện tại, hay đường tra cứu có hạn. Không nên luôn replay raw response đã chứa PII chỉ vì key còn retention.

## 33. Hiệu năng và chống lạm dụng khi gửi đồng thời

Một giải pháp dùng global lock cho mọi request có thể ngăn oversell, nhưng làm giảm throughput và tạo bottleneck nghiêm trọng. Kiểm thử chất lượng thiết kế cần đo cả **đúng** và **đủ nhanh dưới tải phù hợp**.

| Chỉ số | Diễn giải |
|---|---|
| Requests/second theo endpoint/tenant | Khả năng chịu tải và công bằng |
| p50/p95/p99 latency | Tail latency khi tranh key/row |
| Lock wait/transaction duration | Nút nghẽn serialization |
| Duplicate attempts per business intent | Mức retry và lỗi kết nối |
| Unique-key conflicts | Kết quả gửi trùng/collision |
| Precondition failures `412` | Tần suất tranh phiên bản |
| Business conflicts `409` | Tần suất yêu cầu không còn hợp lệ |
| In-progress ledger age | Những intent có nguy cơ kẹt |
| Recovery/compensation backlog | Khả năng hồi phục |
| Outbox retry count và duplicate effects | Delivery so với business effect |
| Redis/DB write contention | Lỗi do hot keys/hot rows |
| Quota/rate limiting | Ngăn bão gửi đồng thời |

### 33.1. Không chọn lock chỉ theo benchmark một người

Một global mutex có thể đạt tốc độ tốt với 1 client nhưng kém nghiêm trọng khi 1.000 clients cập nhật các resource **độc lập**. Test nên so:

1. N requests cùng key/cùng resource (tranh chấp thực).
2. N requests khác key/cùng resource (đòi concurrency control).
3. N requests khác key/khác resource (nên có parallelism).
4. Các tenant khác nhau, áp quota công bằng.
5. Cold start, failover và DB pool saturation.

### 33.2. Rate limit không thay idempotency

`429 Too Many Requests` giúp giảm tải, nhưng **không bảo đảm không có hai requests trùng đã lọt qua trước khi quota áp dụng**. Hệ thống cần cả rate limiting, backoff/jitter, dedup và atomic business write theo yêu cầu.

### 33.3. Tránh retry storm

Nếu gateway, SDK và worker mỗi nơi retry tối đa ba lần, một intent có thể tạo nhiều attempts. Cần retry budget/deadline chung theo thiết kế, chỉ retry lỗi phù hợp và tuân thủ `Retry-After` khi có. Số attempts có thể cao nhưng **business effect không được nhân lên**.

## 34. OpenAPI 3.1 minh họa hợp đồng idempotency và optimistic concurrency

Một đặc tả rút gọn, công bố request bắt buộc có idempotency key, response khi tạo reservation và precondition cho cập nhật order:

```yaml
openapi: 3.1.0
info:
  title: Inventory and Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.example.test
paths:
  /v1/stock-reservations:
    post:
      operationId: createStockReservation
      summary: Tạo một intent giữ hàng với khóa idempotency
      description: >
        A repeated request with the same key, scope and meaningful payload
        must not create an additional reservation.
        Key scope, fingerprint and retention are defined by this API contract.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Stable key for retries of the same business intent
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateReservation"
      responses:
        "201":
          description: Reservation created or replay outcome as defined
          headers:
            Location:
              description: URI of the reservation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Reservation"
        "202":
          description: Intent is accepted or still processing per API policy
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OperationStatus"
        "400":
          description: Invalid input or missing key under this contract
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Authentication required
        "403":
          description: Not authorized for the stock or operation
        "409":
          description: Business conflict or idempotency mismatch/in-progress
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Business validation failure if the API uses 422
        "429":
          description: Too many requests; retry policy must be documented
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read a versioned order
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order representation
          headers:
            ETag:
              description: Strong validator for optimistic concurrency
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401":
          description: Authentication required
        "403":
          description: Not authorized
        "404":
          description: Not found or hidden by privacy policy
    patch:
      operationId: updateOrder
      summary: Update an order with a version precondition
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: false
          description: >
            Required by application policy; absence returns 428.
            Must be a validator acceptable for the selected representation.
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                packingNote:
                  type: string
                  maxLength: 1000
              additionalProperties: false
      responses:
        "200":
          description: Order updated
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Invalid patch
        "401":
          description: Authentication required
        "403":
          description: Not authorized to edit this order
        "404":
          description: Order not found or hidden
        "409":
          description: Business state conflict
        "412":
          description: If-Match precondition failed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "428":
          description: Precondition required by this API
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateReservation:
      type: object
      required: [orderId, sku, quantity]
      properties:
        orderId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
          maximum: 1000
      additionalProperties: false
    Reservation:
      type: object
      required: [id, orderId, sku, quantity, state]
      properties:
        id:
          type: string
        orderId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
        state:
          type: string
          enum: [ACTIVE, RELEASED, EXPIRED]
    OperationStatus:
      type: object
      required: [id, state]
      properties:
        id:
          type: string
        state:
          type: string
          enum: [QUEUED, PROCESSING, SUCCEEDED, FAILED]
    Order:
      type: object
      required: [id, status, packingNote]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [READY, PACKING, SHIPPED]
        packingNote:
          type: string
    Problem:
      type: object
      required: [type, title]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        code:
          type: string
```

Đây là **hợp đồng đào tạo**, chưa bao gồm đầy đủ `/operations/{id}`, refresh/recovery, TTL/dedup ledger, outbox, schema lỗi chi tiết hoặc endpoint tra cứu key. Những thứ đó phải được bổ sung ở hệ thống production.

### 34.1. Chỗ nào schema không nói hết được?

OpenAPI không tự chứng minh:

- Hai request cùng key chạy đồng thời chỉ tạo một reservation.
- Transaction được commit atomically.
- Fingerprint dùng normalize gì.
- Key giữ bao lâu và cách xử lý khi hết hạn.
- `If-Match` được kiểm trong cùng atomic write.
- Mức nhất quán của multi-region.
- Một intent có side effect bên carrier hay không.
- Retry client có giữ key và không nhân đôi effect.

Các nội dung này phải có **diễn giải hành vi, conformance tests và một số bằng chứng vận hành**.

### 34.2. Đừng biến description thành bảo đảm đã được kiểm

Mô tả trong OpenAPI có ích để định nghĩa expectation, nhưng nếu provider test không mô phỏng race/crash thì câu “must not duplicate” chưa được chứng minh. Cần liên kết mỗi cam kết với test ID và môi trường hỗ trợ.

## 35. Ma trận contract tests tổng hợp

Một bộ test đầy đủ nên có cả **dữ liệu, HTTP, quyền, timing, failure và consistency**.

| # | Trường hợp | Kỳ vọng |
|---|---|---|
| 1 | POST mới có key, payload hợp lệ | Một reservation; `201`/`Location` đúng |
| 2 | POST cùng key/payload sau hoàn tất | Replay/status hợp đồng; không tạo effect mới |
| 3 | POST cùng key/payload đồng thời trên một node | Không có hai reservations |
| 4 | POST cùng key/payload trên hai nodes | Shared atomic claim đúng |
| 5 | POST cùng key/payload qua hai regions | Đúng phạm vi cam kết multi-region |
| 6 | POST cùng key nhưng quantity khác | Mismatch/conflict; không nhân đôi |
| 7 | POST key giống nhưng field JSON đổi thứ tự | Fingerprint theo policy normalization |
| 8 | POST `null` vs missing field | Không gộp sai ngữ nghĩa |
| 9 | POST thiếu key bắt buộc | Lỗi input; không side effect |
| 10 | POST key quá dài/sai ký tự | Lỗi theo schema/validation |
| 11 | POST cùng key khác tenant | Không lộ/replay response xuyên tenant |
| 12 | POST cùng key sau quyền bị thu hồi | Authorization hiện tại đúng |
| 13 | Lost response after commit | Retry cùng key tìm lại một intent |
| 14 | Crash trước commit | Không tạo ghost reservation; recovery |
| 15 | Crash sau commit, trước ledger response | Đối soát outcome, không trừ kho lần hai |
| 16 | Retry sau TTL | Behavior theo retention/uniqueness contract |
| 17 | Hai key khác nhau cùng tồn kho 5, yêu cầu 4 và 3 | Tối đa một commit; không oversell |
| 18 | Hai key khác nhau cùng business ID | Unique business constraint theo domain |
| 19 | Hai requests khác SKU | Có thể xử lý song song, không khóa quá rộng |
| 20 | Hai PATCH với cùng `If-Match` | Một thắng, một `412` trong tình huống đối kháng |
| 21 | PATCH thiếu `If-Match` | `428` nếu contract bắt buộc |
| 22 | PATCH gửi weak ETag | Không dùng weak tag như strong match |
| 23 | PATCH stale version sau lost response | Client không tự suy ra effect chưa xảy ra |
| 24 | PATCH field ngoài quyền | Không sửa data; lỗi authorization |
| 25 | PUT từ DTO cũ | Không âm thầm mất fields trái contract |
| 26 | DELETE reservation lặp | Không giải phóng kho hai lần |
| 27 | `If-None-Match: *` khi resource đã tồn tại | Precondition failure đúng ngữ nghĩa |
| 28 | Write skew qua hai hàng liên quan | Invariant tổng vẫn đúng theo isolation policy |
| 29 | Worker lease hết hạn, worker cũ tỉnh lại | Fencing/version chặn commit muộn |
| 30 | Outbox event gửi lặp | Consumer effect không nhân đôi |
| 31 | External provider timeout sau khi commit | Reconciliation, không tạo label/charge thứ hai |
| 32 | `429`/`503` và `Retry-After` | Client backoff theo policy, không retry storm |
| 33 | DB/ledger mất kết nối | Fail an toàn, không fallback chạy duplicate |
| 34 | Read replica lag sau POST success | Visibility/consistency contract được tôn trọng |
| 35 | Thay version trong rolling deploy | Compatibility ledger/schema không tạo trùng |
| 36 | Cache hit khi role thay đổi | Không bỏ kiểm tra quyền |
| 37 | Response error body theo RFC 9457 | Code/status/path đủ, không lộ PII |
| 38 | Concurrent stress với 100/1000 requests | Invariants đúng, latency/quota trong giới hạn |
| 39 | Cleanup/retention race | Key không bị xóa sớm trái contract |
| 40 | Multi-layer retries | Tổng attempts có giới hạn, business effect đúng một lần mỗi intent |

### 35.1. Một test pass cần xác minh side effect ở đâu?

- **Wire-level:** HTTP status, headers, body và schema.
- **Persistence:** reservation rows, stock movement ledger, unique keys và versions.
- **Async:** queue/outbox/inbox records, terminal status.
- **External:** calls tới carrier/payment provider trong test double có correlation ID.
- **Consumer:** kết quả UI/SDK sau timeout, `412` và `409`.
- **Security:** principal, tenant, object permissions trước cache/ledger replay.
- **Reliability:** recovery sau crash và khả năng tra cứu outcome.

Không dùng một assert response `201` làm bằng chứng inventory đúng.

## 36. Ví dụ kịch bản kiểm thử đầy đủ cho hai dòng công việc

Một bộ test nên kết hợp cả idempotency và optimistic concurrency:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Integration API
    participant DB as Authority DB
    A->>API: POST reservation key KA qty 4
    B->>API: POST reservation key KB qty 3
    API->>DB: Atomic stock check and reserve
    DB-->>API: KA thắng hoặc KB thắng
    API-->>A: Success/conflict theo kết quả
    API-->>B: Success/conflict theo kết quả
    Note over API,DB: Chỉ một intent giữ hàng thành công
    A->>API: Retry POST cùng KA sau mất response
    API->>DB: Lookup idempotency outcome KA
    API-->>A: Không tạo reservation mới
```

Kết quả cuối **phải kiểm bằng dữ liệu**:

```text
initialStock = 5
sum(activeReservations.quantity) <= 5
availableUnits >= 0
availableUnits + sum(activeReservations.quantity) = initialStock
reservationIds per committed intent = 1
```

Nếu contract có thể thêm stock movements, release/expiry hoặc điều chỉnh kho, công thức invariant phải mở rộng theo ledger: **đừng ép công thức đơn giản vào domain có các chuyển động khác**.

## 37. Bài tập tình huống: thử phá API giữ hàng và cập nhật đơn

Một hệ thống phục vụ nhiều tenant có những đặc điểm:

- `POST /v1/stock-reservations` có header `Idempotency-Key` và trả `201`.
- `GET /v1/orders/{id}` trả ETag dạng `"order-v7"`.
- `PATCH /v1/orders/{id}` yêu cầu `If-Match` theo tài liệu.
- Mỗi SKU có hàng trăm requests/giây vào thời điểm flash sale.
- Key được lưu trong Redis ở từng region, replication bất đồng bộ.
- Server hiện tại đọc stock rồi update ở hai câu SQL riêng không có transaction.
- SDK tạo UUID mới cho mỗi retry sau timeout.
- Gateway có thể tự retry `503` và không giữ/công bố đầy đủ idempotency semantics.
- Một worker tạo shipping label ở carrier trước khi lưu kết quả.
- Hệ thống dùng queue delivery at-least-once, consumer chưa dedup event.
- Team QA chỉ có 10 unit tests, tất cả chạy tuần tự và assert status 2xx.
- User A và user B cùng tenant có quyền khác nhau; một số kết quả cache theo ID đơn, không xét user.
- Một nhóm muốn dùng `sleep(100)` giữa hai requests để “bảo đảm đồng thời”.

### Câu hỏi

1. Chỉ ra ít nhất **tám rủi ro** về duplicate effect, lost update, authorization và concurrency.
2. Giải thích tại sao `Idempotency-Key` không ngăn oversell khi hai request dùng key khác nhau.
3. Vẽ một state machine cho idempotency ledger, gồm in-progress, completed, recovery và retention.
4. Đề xuất namespace và fingerprint; trường nào từ authentication context phải đưa vào phạm vi?
5. Thiết kế test hai requests cùng key/cùng payload trên hai instances. Barrier đặt ở đâu?
6. Thiết kế test hai requests cùng key/khác quantity. Kết quả hợp lệ bất kể thứ tự thắng là gì?
7. Thiết kế test hai keys khác nhau giữ 4 và 3 khi tồn kho chỉ có 5. Kiểm invariant nào?
8. Với hai PATCH từ cùng ETag `v7`, kết quả HTTP và trạng thái cuối nào chứng minh CAS đúng?
9. Phân biệt `409`, `412` và `428` trong các tình huống trên.
10. Test “timeout sau commit” cần điều khiển failpoint nào để chứng minh intent không lặp?
11. Nếu carrier đã tạo nhãn nhưng response mất, xử lý sao để không tạo hai nhãn?
12. Khi worker cũ tỉnh sau lease expiry, cơ chế nào cản nó commit kết quả trùng?
13. Nếu client retry sau TTL key, contract nên công bố rủi ro gì?
14. Đề xuất ma trận provider/consumer/gateway tests và tối thiểu năm metric vận hành.
15. Vì sao thêm nhiều `sleep` không làm test concurrency đủ tin cậy?

### Hướng giải quyết

- **(1)** Local Redis per region, replica lag, check-then-write, key mới mỗi retry, gateway retry, carrier không có dedup, queue lặp, cache thiếu auth scope và tests tuần tự đều là rủi ro.
- **(2)** Key xử lý trùng **một intent**; hai intents độc lập cần atomic stock invariant.
- **(3)** Atomic claim, in-progress, terminal outcome, recovering và TTL; không coi mọi 500 là failed-final.
- **(4)** Dùng verified tenant/client scope + operation + stable key, fingerprint normalized meaningful payload.
- **(5)** Chạy hai nodes cùng store có thẩm quyền; dùng barrier/fault injection để ép tranh claim.
- **(6)** Chỉ một payload sở hữu key; payload còn lại mismatch/conflict. Không hard-code thứ tự nếu không điều khiển scheduler.
- **(7)** Tối đa một reservation thành công; tổng reserved ≤ 5 và không có phantom side effects.
- **(8)** Nếu cả hai đối kháng cùng dùng v7 trong atomic CAS, một update commit, request thua trả `412` theo contract và không ghi đè.
- **(9)** Domain conflict vs failed precondition vs missing required precondition.
- **(10)** Commit thành công, chặn response, retry cùng key và kiểm ledger/resource.
- **(11)** Upstream idempotency/correlation ID, lookup/reconcile trước khi retry; outbox nếu phù hợp.
- **(12)** Fencing/version/ownership check ở nơi commit, không chỉ lock TTL.
- **(13)** Retention hữu hạn: cùng key sau TTL có thể được coi như mới; business uniqueness/lookup bù đắp khi cần.
- **(14)** Kết hợp schema/HTTP, invariant, authz, fault injection, consumer retry và multi-region tests; đo conflict, duplicates, tail latency, recovery backlog, retry attempts.
- **(15)** `sleep` không bảo đảm hai workers ở cùng critical section và có thể tạo flaky tests.

**Bài tập mở rộng:** Viết pseudocode transactional claim cho ledger và conditional stock update; thêm một test hook deterministic trước atomic write. Chạy 100 cặp request tranh nhau rồi ghi history: thời gian gọi, status, fingerprint, reservation ID, effect ledger và version. Chứng minh hoặc bác bỏ bất biến dưới cùng môi trường DB/isolation thực tế.

## 38. Checklist thiết kế và kiểm thử

- [ ] Phân biệt HTTP method idempotency, business intent idempotency và response replay.
- [ ] Phạm vi key được định nghĩa bằng trusted tenant/client/principal và operation.
- [ ] Fingerprint bao gồm những yếu tố làm đổi ý nghĩa request.
- [ ] Cùng key/khác payload không bị gộp im lặng.
- [ ] Cùng key/cùng payload đồng thời chỉ có một execution owner/effect.
- [ ] Ledger và business effect có transaction/recovery phù hợp.
- [ ] Có xử lý trạng thái in-progress và outcome chưa rõ.
- [ ] Quy định replay status/body/headers, exception và retention.
- [ ] Sau timeout/lost response, client giữ cùng key và có đường tra cứu.
- [ ] Idempotency key không bị dùng như bằng chứng authorization.
- [ ] Khác key nhưng tranh một resource được bảo vệ bằng invariant atomic.
- [ ] Dùng ETag/If-Match/version guard khi cần ngăn lost update.
- [ ] Phân biệt `409`, `412` và `428` theo ngữ nghĩa.
- [ ] PATCH/PUT/DELETE được kiểm về side effects, không chỉ status.
- [ ] Test khi hai updates dùng chung version cũ và khi version mới đã xuất hiện.
- [ ] Test conditional create với `If-None-Match: *` khi áp dụng.
- [ ] Có test write skew/constraints liên hàng nếu domain có invariant đó.
- [ ] Retry SDK giữ key/payload và không tự nhân attempts nhiều tầng.
- [ ] Outbox/inbox/webhook consumers có dedup và recovery.
- [ ] External provider timeout có correlation/reconciliation phù hợp.
- [ ] Worker lease/fencing không cho commit muộn sau khi ownership đổi.
- [ ] Multi-instance/region/failover được thử đúng phạm vi cam kết.
- [ ] Tests dùng barriers/failpoints để ép race, không dựa vào `sleep`.
- [ ] Test cases có deadline và cleanup, không treo CI hoặc chạm production data.
- [ ] Assertions kiểm business ledger, final state và downstream effects.
- [ ] Không coi tất cả 2xx là success khi concurrent intents thực sự xung đột.
- [ ] Cross-tenant, account switch và permission revoke không rò dữ liệu replay.
- [ ] Load/concurrency tests đo p95/p99, locks, backlog và resource pressure.
- [ ] OpenAPI mô tả idempotency key, preconditions, status và lỗi.
- [ ] Docs cung cấp cách consumer phục hồi sau kết quả không xác định.
- [ ] Có contract tests chạy với HTTP implementation/gateway, không chỉ mock.
- [ ] Có giám sát duplicate attempts, conflicts, in-progress age và reconciliation.
- [ ] Chưa đồng nhất kết quả test kỹ thuật với việc đã hoàn thành QA học thuật/hệ thống thật.

## 39. Ghi nhớ

**Idempotency, concurrency và atomicity giải quyết các vấn đề liên quan nhưng không đồng nhất.** Một `Idempotency-Key` giúp server nhận ra **cùng một ý định được gửi lại**; nó không ngăn hai ý định độc lập cùng tranh chấp một tài nguyên. Một transaction/lock tốt giữ tồn kho đúng cũng không tự loại duplicate intent khi client retry bằng key mới.

**Kiểm thử đáng tin phải bắt đầu từ bất biến nghiệp vụ.** Khi kho còn 5, hai intents giữ 4 và 3 không được cùng commit, bất kể request nào đến trước. Khi hai requests dùng cùng key, chỉ một effect được xác lập. Khi hai PATCH dùng cùng ETag cũ, một request không được ghi đè phiên bản mới mà không xử lý precondition. Cần quan sát ledger/resource/event và side effects, không chỉ HTTP `200`/`201`.

**Các cửa sổ lỗi mạng quan trọng như race:** timeout sau commit không có nghĩa chưa tạo; retry phải giữ ý định, có trạng thái bền vững và đường đối soát. Các hệ thống có queue, nhiều region và upstream cần outbox/inbox, fencing, idempotency downstream hoặc compensation trong phạm vi hợp đồng; không hứa exactly-once xuyên hệ thống khi chưa có thiết kế chứng minh được.

**Kỹ thuật kiểm thử quyết định độ tin cậy của kết luận.** Hai requests trong `Promise.all` hoặc hai thread không tự đảm bảo race tại điểm nguy hiểm; hãy dùng barrier/failpoint, fake clock, fault injection, multi-instance tests và các assertions theo business invariant. Cần thử đường bảo mật và quyền khi replay, không dùng cache/key như token phân quyền.

Đó là cách nội dung **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** hỗ trợ mục tiêu của `INTEGRATION_API_FUNDAMENTALS`: hợp đồng API không chỉ đúng schema/HTTP trong một lần gọi bình thường, mà còn đúng về **độ tin cậy, tương thích, bảo mật và hành vi khi thế giới thực gửi lặp, gửi đồng thời hoặc bị ngắt kết nối**.

**Tài liệu tham khảo:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe/idempotent methods, conditional requests, `If-Match`/`If-None-Match`, `409`/`412`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`, `429 Too Many Requests`.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): semantics PATCH và tác động của concurrent updates.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): patch operations, `test` và paths.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): merge patch và ý nghĩa `null`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): body lỗi có cấu trúc và extension members.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả header, request, response và security contract.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object-level authorization và các rủi ro abuse/resource consumption.
